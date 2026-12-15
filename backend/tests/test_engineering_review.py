"""Regressions for issues found during the full workflow review. No personal data."""

import json
from datetime import date
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest
from app.db import HOME, Session, now
from app.discovery import link_key
from app.integrations import classify
from app.matching import assess, extract
from app.profile import parse, skills
from app.schemas import SCHEDULE, JobInput, Preferences, Profile
from app.workers import run_task, tick
from docx import Document
from pypdf import PdfReader
from sqlalchemy import text


def test_structural_pdf_text():
    p = parse("""Fixture Name
fixture@example.invalid
Experience
Backend Intern May 2025 – July 2025
Example Team
• Built a test
dashboard for teams.
• Wrote documentation.
Data Intern 2026
Example B
• Prepared reports.
Projects
Web App 2025
React, SQL
• Built a local
interface.
Pipeline 2026
Python
• Tested files.
Technical Skills
Languages: C, C++, Python
Web: React, Streamlit
Education
B.Tech 2023 – 2027
Relevant Coursework: Algorithms, Computer Net-
works
Certifications & Achievements
• Placed in a hackathon; Ranked 1st
• Example Cloud Certificate
""")
    assert len(p.projects) == 2 and len(p.internships) == 2
    assert "Built a test dashboard" in p.internships[0]
    assert "Example B" not in p.internships[0]
    assert p.coursework == ["Algorithms", "Computer Networks"]
    assert len(p.certifications) == 1 and len(p.achievements) == 2
    assert set(p.languages) >= {"C", "C++", "Python"}
    assert p.graduation == 2027 and not p.verified


def test_no_false_languages():
    assert skills("funded Series C. Report to the C-suite on R&D.") == []
    assert skills("C, C++, C# and JavaScript") == ["C", "C++", "C#", "JavaScript"]


def test_pdf_docx_parity(candidate, job):
    profile = candidate.get("/api/state").json()["profile"]
    profile["projects"] = ["Data tool | Python • Built a report. • Tested data."]
    candidate.put("/api/profile", json=profile)
    candidate.post("/api/jobs", json=job)
    assert candidate.post("/api/jobs/1/prepare", json={}).is_success
    pdf = PdfReader(BytesIO(candidate.get("/api/resumes/1/pdf").content))
    doc = Document(BytesIO(candidate.get("/api/resumes/1/docx").content))
    raw = pdf.pages[0].extract_text()
    assert len(pdf.pages) == 1 and "\x7f" not in raw
    assert raw.split() == " ".join(p.text for p in doc.paragraphs).split()


def test_conflicting_type_and_score_components():
    d = extract(
        JobInput(
            title="Frontend Engineer - Internship",
            employment="FullTime",
            company="Fixture",
            location="India",
            description="ReactJS and React. No experience required. Backed by Series C investors.",
            posted="2026-04-01",
        )
    )
    p = Profile(verified=True, skills=["React"])
    r = assess(d, p, Preferences(), today=date(2026, 4, 1))
    assert d.employment == "Internship" and r["eligibility"] == "Eligible"
    assert d.skills == ["React"]
    assert r["parts"]["experience"] == 15 and r["parts"]["freshness"] == 5
    assert r["parts"]["compensation"] == 2.5 and r["parts"]["skills"] == 30
    assert r["score"] == round(sum(r["parts"].values()))
    assert assess(d, Profile(), Preferences())["score"] is None


def test_experience_and_remote_exclusions():
    p = Profile(verified=True, years=3)
    d = extract(
        JobInput(
            title="Python Developer",
            company="Fixture",
            location="Remote worldwide",
            description="3 years of experience. Remote except India.",
        )
    )
    r = assess(d, p, Preferences())
    assert (
        r["eligibility"] == "Ineligible"
        and r["parts"]["experience"] == r["parts"]["location"] == 0
    )
    d = extract(
        JobInput(
            title="Software Development Engineer",
            company="Test",
            location="India",
            description="Extensive Playwright experience",
        )
    )
    assert assess(d, p, Preferences())["eligibility"] == "Review"


def test_link_normalization():
    assert link_key("https://jobs.ashbyhq.com/board/id/application?utm=alpha") == link_key(
        "https://jobs.ashbyhq.com/board/id"
    )
    assert link_key("https://jobs.lever.co/board/id/apply?ref=a") == link_key(
        "https://jobs.lever.co/board/id"
    )
    assert link_key("https://boards.greenhouse.io/test/jobs/1") == link_key(
        "https://job-boards.greenhouse.io/test/jobs/1"
    )
    assert link_key("https://example.invalid/jobs?q=1") != link_key(
        "https://example.invalid/jobs?q=2"
    )


def test_tracker_repeated_saves_and_history(candidate, job):
    c = candidate
    c.post("/api/jobs", json=job)
    body = {
        "status": "Interview Scheduled",
        "interview": "2027-06-01T09:30",
        "confirmation": "fixture receipt",
    }
    for _ in range(2):
        assert c.put("/api/applications/1", json=body).is_success
    for status in ("Interview Completed", "Offer Received", "Withdrawn"):
        assert c.put("/api/applications/1", json={"status": status}).is_success
    state = c.get("/api/state").json()
    assert len(state["interviews"]) == 1
    a = state["jobs"][0]["application"]
    assert a["submitted"] and {"Applied", "Interview Completed", "Offer Received"} <= set(
        a["stages"]
    )
    assert c.put("/api/applications/1", json={"status": "Discovered"}).status_code == 422
    assert c.post("/api/applications/1/dry-run").status_code == 422


def test_profile_invalidation(candidate, job):
    candidate.post("/api/jobs", json=job)
    candidate.post("/api/jobs/1/prepare", json={})
    p = candidate.get("/api/state").json()["profile"]
    candidate.put("/api/profile", json={**p, "skills": ["Python"]})
    assert (
        candidate.get("/api/state").json()["jobs"][0]["application"]["status"]
        == "Needs Review"
    )
    assert candidate.post("/api/applications/1/dry-run").status_code == 422


@pytest.mark.parametrize(
    "template", ["AI/ML", "Backend", "Full-stack", "Data engineering", "Software engineering"]
)
def test_artifacts_and_missing_files(candidate, job, template):
    c = candidate
    c.post("/api/jobs", json=job)
    assert c.post("/api/jobs/1/prepare", json={"template": template}).is_success
    state = c.get("/api/state").json()
    version = state["resumes"][0]
    assert version["details"]["template"] == template
    for kind in ["resumes", "letters"]:
        pdf = PdfReader(BytesIO(c.get(f"/api/{kind}/1/pdf").content))
        assert len(pdf.pages) == 1 and "Test Candidate" in pdf.pages[0].extract_text()
        doc = Document(BytesIO(c.get(f"/api/{kind}/1/docx").content))
        assert "Test Candidate" in " ".join(x.text for x in doc.paragraphs)
    # Only the fixture's private temporary home is used.
    for folder in ["resumes", "cover_letters"]:
        file = HOME / "generated" / folder / Path(version["path"]).name
        file.rename(file.with_suffix(".moved"))
    assert c.get("/api/resumes/1/pdf").status_code == 404
    assert c.get("/api/letters/1/pdf").status_code == 404
    assert c.post("/api/applications/1/dry-run").status_code == 422
    assert "Completed" in run_task("queue")
    assert c.get("/api/state").json()["jobs"][0]["application"]["status"] == "Needs Review"


def test_changed_posting_requires_regeneration(candidate, monkeypatch):
    c = candidate
    data = {
        "jobs": [
            {
                "id": "alpha",
                "jobUrl": "https://jobs.ashbyhq.com/fixture/alpha",
                "title": "Python Developer",
                "descriptionPlain": "Python",
                "location": "India",
            }
        ]
    }
    monkeypatch.setattr("app.discovery.fetch", lambda *a: json.dumps(data).encode())
    c.post("/api/boards", json={"kind": "Ashby", "token": "fixture", "company": "Fixture"})
    c.post("/api/boards/1/sync")
    c.post("/api/jobs/1/prepare", json={})
    assert c.post("/api/applications/1/dry-run").is_success
    data["jobs"][0]["descriptionPlain"] = "Changed requirements for Python and SQL"
    c.post("/api/boards/1/sync")
    assert c.post("/api/applications/1/dry-run").status_code == 422
    assert c.post("/api/jobs/1/prepare", json={}).is_success
    assert c.post("/api/applications/1/dry-run").is_success
    assert len(c.get("/api/state").json()["jobs"]) == 1


def test_scheduler_reserved_once_and_paused(client):
    c = client
    minute = now().strftime("%H:%M")
    schedule = {name: minute for name in SCHEDULE}
    c.put("/api/preferences", json={"enabled": True, "schedule": schedule})
    todo = []
    tick(lambda *args: todo.append(args))
    assert len(todo) == 6
    name, key = next(pair for pair in todo if pair[0] == "report")
    assert "Completed" in run_task(name, key)
    assert run_task(name, key) == "Already executed"
    c.put("/api/preferences", json={"enabled": False})
    assert run_task("refresh", "disabled") == "Paused"
    state = c.get("/api/state").json()
    assert "Awaiting profile verification" in state["notifications"][0]["details"]
    with Session() as s:
        assert s.execute(text("pragma integrity_check")).scalar() == "ok"
        assert not s.execute(text("pragma foreign_key_check")).all()


def test_no_broken_csv_after_error(client):
    c = client
    assert (
        c.post(
            "/api/csv", files={"file": ("x.csv", b"title,company\nA,B\nC,D,broken")}
        ).status_code
        == 422
    )
    assert not c.get("/api/state").json()["jobs"]
    assert c.post(
        "/api/csv", files={"file": ("x.csv", b"title,company\nA,B\nA,B")}
    ).is_success
    assert len(c.get("/api/state").json()["jobs"]) == 1


def test_email_priority_and_bad_message(client):
    assert classify("Job alert: prepare for your interview") == "Job alert"
    assert (
        classify("Interview invitation. Unfortunately we need to reschedule.")
        == "Interview Scheduled"
    )
    assert (
        client.post(
            "/api/inbox",
            files={
                "file": ("note.eml", b"Content-Type: text/plain; charset=bogus-codec\n\nTest")
            },
        ).status_code
        == 422
    )


def test_optional_adapters_use_no_network(client, monkeypatch):
    from app import integrations

    calls = []

    def local(url, **kw):
        calls.append(url)
        return httpx.Response(
            200,
            json={"ok": True, "response": "suggestion"},
            request=httpx.Request("POST", url),
        )

    class LocalSMTP:
        def __init__(self, *args, **kw):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def login(self, *args):
            pass

        def send_message(self, msg):
            calls.append(msg["To"])

    monkeypatch.setattr(integrations.httpx, "post", local)
    monkeypatch.setattr(integrations.smtplib, "SMTP_SSL", LocalSMTP)
    for k in [
        "TELEGRAM_BOT_TOKEN",
        "TELEGRAM_CHAT_ID",
        "SMTP_HOST",
        "SMTP_USER",
        "SMTP_PASSWORD",
        "REPORT_TO",
        "OLLAMA_MODEL",
    ]:
        monkeypatch.setenv(k, "fixture@example.invalid")
    monkeypatch.setenv("ALLOW_NOTIFICATIONS", "true")
    integrations.notify("dry run")
    assert calls == []
    monkeypatch.setenv("DRY_RUN", "false")
    integrations.notify("fake counts only")
    assert len(calls) == 2
    assert integrations.ollama("test only") == "suggestion"


def test_mock_oauth_gmail(client, monkeypatch):
    from app import integrations

    credentials = pytest.importorskip("google.oauth2.credentials")
    (HOME / "data/gmail-token.json").write_text("{}")
    monkeypatch.setenv("GMAIL_ENABLED", "true")
    monkeypatch.setattr(
        credentials.Credentials,
        "from_authorized_user_file",
        lambda *a: SimpleNamespace(valid=True, token="test-only"),
    )

    def get(self, url, **kwargs):
        value = (
            {"messages": [{"id": "one"}]}
            if url.endswith("messages")
            else {
                "payload": {
                    "headers": [{"name": "Subject", "value": "Interview invitation"}]
                },
                "snippet": "Book a slot.",
            }
        )
        return httpx.Response(
            200, json=value, request=httpx.Request("GET", "https://example.invalid")
        )

    monkeypatch.setattr(httpx.Client, "get", get)
    with Session.begin() as s:
        assert integrations.inbox(s) == 1
        assert integrations.inbox(s) == 0
