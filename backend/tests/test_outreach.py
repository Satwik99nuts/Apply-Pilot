"""Local fixtures and mocked transports only. No delivery to external services."""

import base64
import json
from email import message_from_bytes, policy

import httpx
import pytest
from app import discovery, google_reports, reports
from app.db import HOME, now
from app.outreach import contacts
from app.schemas import SCHEDULE
from app.workers import tick


def state(c):
    return c.get("/api/state").json()


def test_link_gmail(candidate, monkeypatch, tmp_path):
    token = tmp_path / "report.json"
    monkeypatch.setattr(google_reports, "TOKEN", token)
    monkeypatch.setattr(reports, "TOKEN", token)
    monkeypatch.setattr(google_reports, "message", "")
    config = {
        "installed": {
            "client_id": "fixture.apps.googleusercontent.com",
            "client_secret": "local-example",
        }
    }

    def link(options, email):
        assert email == "candidate@example.invalid"
        assert options["installed"]["token_uri"] == "https://oauth2.googleapis.com/token"
        return dict(mailbox=email, credentials={"refresh_token": "local-example"})

    monkeypatch.setattr(google_reports, "authorize", link)
    c = candidate
    assert (
        c.post("/api/reports/google", files={"file": ("fixture.json", b"{}")}).status_code
        == 422
    )
    assert c.post(
        "/api/reports/google", files={"file": ("fixture.json", json.dumps(config).encode())}
    ).is_success
    result = c.get("/api/reports/google").json()
    assert not result["waiting"] and "verified" in result["message"]
    s = state(c)
    assert s["report_channel"] == "Gmail" and not s["preferences"]["email_reports"]
    assert "local-example" not in json.dumps(s)


def test_google_identity_check(monkeypatch):
    flow_mod = pytest.importorskip("google_auth_oauthlib.flow")
    from types import SimpleNamespace

    def local_authorization(self, **kwargs):
        assert kwargs["host"] == "127.0.0.1" and kwargs["port"] == 0
        assert "https://www.googleapis.com/auth/gmail.send" in self.oauth2session.scope
        assert (
            "https://www.googleapis.com/auth/gmail.readonly" not in self.oauth2session.scope
        )
        return SimpleNamespace(token="fixture", refresh_token="fixture", to_json=lambda: "{}")

    monkeypatch.setattr(flow_mod.InstalledAppFlow, "run_local_server", local_authorization)

    def account(url, **kwargs):
        return httpx.Response(
            200,
            json={"email": "test@example.invalid", "email_verified": True},
            request=httpx.Request("GET", url),
        )

    monkeypatch.setattr(google_reports.httpx, "get", account)
    cfg = google_reports.desktop_client(
        b'{"installed":{"client_id":"fake.apps.googleusercontent.com","client_secret":"fixture"}}'
    )
    with pytest.raises(ValueError, match="Account mismatch"):
        google_reports.authorize(cfg, "other@example.invalid")
    assert (
        google_reports.authorize(cfg, "test@example.invalid")["mailbox"]
        == "test@example.invalid"
    )


@pytest.fixture
def listed(candidate, job):
    job["description"] += ". Apply by email to team@example.invalid with your resume."
    assert candidate.post("/api/jobs", json=job).is_success
    return candidate


@pytest.mark.parametrize(
    "sentence",
    [
        "Accommodations only, email hr@example.invalid.",
        "For technical support contact jobs@example.invalid.",
        "Do not send applications to careers@example.invalid.",
        "Please send your CV to no-reply@example.invalid.",
        "For more information, see info@example.invalid.",
        "Email addresses are in the format firstname.lastname@example.invalid.",
        "Apply via our portal. Contact privacy@example.invalid with questions.",
        "For fraud complaints write to recruitment@example.invalid.",
        "Apply only through our portal. Contact hr@example.invalid with questions.",
    ],
)
def test_bad_suggestions(sentence):
    assert not contacts(sentence)


def test_role_specificity(candidate, job):
    for i, title in enumerate(
        [
            "AI Evaluator for Real Estate",
            "AI-Driven Learning Analyst",
            "Junior Machine Learning Engineer",
        ]
    ):
        candidate.post("/api/jobs", json={**job, "title": title, "url": job["url"] + str(i)})
    by_title = {j["title"]: j["match"]["eligibility"] for j in state(candidate)["jobs"]}
    assert by_title == {
        "AI Evaluator for Real Estate": "Review",
        "AI-Driven Learning Analyst": "Review",
        "Junior Machine Learning Engineer": "Eligible",
    }


def test_contact_evidence():
    text = discovery.plain(
        '<p>Apply by email to <a href="mailto:team%40example.invalid?subject=intern">this address</a>.</p>'
        "<p>Careers@example.invalid for recruitment. Send your resume to TEAM@example.invalid.</p>"
    )
    result = contacts(text)
    assert [r["email"] for r in result] == ["team@example.invalid", "Careers@example.invalid"]
    assert result[0]["explicit"] and not result[1]["explicit"]
    assert "Apply by email" in result[0]["evidence"]
    assert "jobs@example.invalid" in discovery.description_text(
        "Send a resume", "Send a resume to <a href='mailto:jobs@example.invalid'>us</a>"
    )


def test_draft_instructions(candidate, job):
    p = state(candidate)["profile"]
    candidate.put("/api/profile", json={**p, "location": "India"})
    candidate.post(
        "/api/jobs",
        json={
            **job,
            "description": "Python. Apply by email to hiring@example.invalid with your location, quoting A01-IN.",
        },
    )
    draft = state(candidate)["jobs"][0]["draft"]
    assert draft["subject"].startswith("[A01-IN]") and "based in India" in draft["body"]


def test_generated_email_export_and_receipt(listed):
    c = listed
    j = state(c)["jobs"][0]
    d = j["draft"]
    assert d["contacts"][0]["email"] == "team@example.invalid"
    assert "Python" in d["subject"] and "Test Candidate" in d["body"]
    assert c.post("/api/jobs/1/prepare", json={}).is_success
    a = state(c)["jobs"][0]["application"]
    data = dict(
        recipient="team@example.invalid",
        subject=d["subject"],
        body="Edited text",
        resume=a["resume_id"],
    )
    path = "/api/jobs/1/email-draft"
    assert (
        c.post(path, json={**data, "recipient": "someone@example.invalid"}).status_code == 422
    )
    assert (
        c.post(path, json={**data, "subject": "Hi\nCc: someone@example.invalid"}).status_code
        == 422
    )
    r = c.post(path, json=data)
    msg = message_from_bytes(r.content, policy=policy.default)
    assert msg["X-Unsent"] == "1" and msg["To"] == data["recipient"]
    assert next(msg.iter_attachments()).get_payload(decode=True).startswith(b"%PDF")
    assert msg.get_body().get_content().strip() == "Edited text"
    assert state(c)["jobs"][0]["application"]["attempted"] == ""
    rec = {"recipient": data["recipient"], "reference": "test-ref"}
    assert c.post("/api/jobs/1/record-email", json=rec).is_success
    assert c.post("/api/jobs/1/record-email", json=rec).status_code == 422
    assert c.post(path, json=data).status_code == 422
    job = state(c)["jobs"][0]
    assert (
        job["application"]["attempted"]
        and not job["application"]["submitted"]
        and not job["draft"]
    )
    assert c.put("/api/applications/1", json={"status": "Applied"}).status_code == 422
    assert c.put(
        "/api/applications/1", json={"status": "Applied", "confirmation": "fixture-receipt"}
    ).is_success
    assert state(c)["jobs"][0]["application"]["submitted"]


def test_invalidated_packet(listed):
    c = listed
    assert c.post("/api/jobs/1/prepare", json={}).is_success
    s = state(c)
    assert c.put("/api/profile", json={**s["profile"], "name": "Revised"}).is_success
    data = dict(
        recipient="team@example.invalid",
        subject="Test",
        body="First",
        resume=s["jobs"][0]["application"]["resume_id"],
    )
    assert c.post("/api/jobs/1/email-draft", json=data).status_code == 422
    assert "Revised" in state(c)["jobs"][0]["draft"]["body"]
    assert c.put("/api/profile", json={**s["profile"], "verified": False}).is_success
    assert state(c)["jobs"][0]["draft"] is None


def test_skips_irrelevant_and_closed(candidate, job):
    for i, fields in enumerate(
        [
            dict(title="Senior Python Developer"),
            dict(deadline="2020-01-01"),
            dict(experience=5),
            dict(title="Senior Accountant"),
            dict(title="Backend Engineer, Frontend Developer"),
        ]
    ):
        data = {
            **job,
            **fields,
            "url": job["url"] + str(i),
            "description": "Python SQL fresher. Apply by email to hr@example.invalid.",
        }
        assert candidate.post("/api/jobs", json=data).is_success
    assert not any(j["draft"] for j in state(candidate)["jobs"])


def test_discovery_rolling_search(candidate, monkeypatch):
    c = candidate
    calls = []
    item = dict(
        title="Python Developer Intern",
        description="Python fresher",
        employmentType="Intern",
        companyName="Example",
        locationRestrictions=["India"],
        guid="job-1",
        applicationLink="https://himalayas.app/jobs/1?utm_source=api",
        expiryDate=4102444800,
    )
    results = [
        item,
        {**item, "guid": "old", "expiryDate": 1},
        {**item, "guid": "UK", "locationRestrictions": ["UK"]},
    ]

    def read(url, params):
        calls.append(params)
        return json.dumps({"jobs": results}).encode()

    monkeypatch.setattr(discovery, "fetch", read)
    assert c.post(
        "/api/boards", json=dict(company="Global", kind="Himalayas", token="IN")
    ).is_success
    for _ in range(2):
        assert "Completed" in c.post("/api/tasks/discover").json()["message"]
    assert len(calls) == 12 and all(q["country"] == "IN" for q in calls)
    assert any(q.get("employment_type") == "Intern" for q in calls)
    assert len(state(c)["jobs"]) == 1
    j = state(c)["jobs"][0]
    assert j["company"] == item["companyName"] and j["url"] == item["applicationLink"]
    assert j["posted"] is None
    results.clear()
    c.post("/api/tasks/refresh")
    assert state(c)["jobs"][0]["application"]["status"] == "Discovered"


def test_hiring_thread_and_expiry(candidate, monkeypatch):
    c = candidate
    post = dict(
        id=78,
        text="Example | Python Developer | REMOTE (India)<p>Send your CV to team@example.invalid.",
        author="fixture",
        type="comment",
    )
    children = [post, {**post, "id": 79, "text": "SEEKING WORK | Python Developer | Remote"}]

    def fetch(url, params=None):
        if params:
            return json.dumps(
                {"hits": [{"title": "Ask HN: Who is hiring? (Fixture)", "objectID": "21"}]}
            ).encode()
        return json.dumps({"author": "whoishiring", "children": children}).encode()

    monkeypatch.setattr(discovery, "fetch", fetch)
    c.post("/api/boards", json=dict(company="Thread", kind="HN Hiring", token="whoishiring"))
    for _ in range(2):
        assert "Completed" in c.post("/api/tasks/discover").json()["message"]
    assert len(state(c)["jobs"]) == 1
    j = state(c)["jobs"][0]
    assert j["draft"] and j["match"]["eligibility"] == "Review" and j["url"].endswith("id=78")
    post["text"] += " Applications closed."
    c.post("/api/tasks/refresh")
    j = state(c)["jobs"][0]
    assert not j["draft"] and j["application"]["status"] == "Expired"


def test_local_report_without_mail(listed, monkeypatch):
    def fail(*args, **kwargs):
        pytest.fail("should never send email")

    monkeypatch.setattr(reports.httpx, "post", fail)
    monkeypatch.setattr(reports.smtplib, "SMTP_SSL", fail)
    assert listed.put("/api/preferences", json={"email_reports": True}).status_code == 422
    assert "Completed" in listed.post("/api/tasks/report").json()["message"]
    text = state(listed)["notifications"][0]["details"]
    assert (
        "Test Only" in text
        and "team@example.invalid" in text
        and "Applications submitted · 0" in text
    )


@pytest.mark.parametrize("timeout", [False, True])
def test_one_daily_gmail_to_self_only(listed, monkeypatch, tmp_path, timeout):
    c = listed
    token = tmp_path / "gmail-reports.json"
    monkeypatch.setattr(reports, "TOKEN", token)
    monkeypatch.setattr(reports, "gmail_token", lambda _: "local-fixture")
    sent = []

    def fake(url, **kwargs):
        sent.append(
            message_from_bytes(
                base64.urlsafe_b64decode(kwargs["json"]["raw"]), policy=policy.default
            )
        )
        if timeout:
            raise httpx.ReadTimeout("test")
        return httpx.Response(200, json={"id": "test-id"}, request=httpx.Request("POST", url))

    monkeypatch.setattr(reports.httpx, "post", fake)

    def bind(email):
        token.write_text(
            json.dumps(dict(mailbox=email, credentials=dict(refresh_token="test")))
        )

    bind("another@example.invalid")
    assert c.put("/api/preferences", json={"email_reports": True}).status_code == 422
    bind("candidate@example.invalid")
    minute = now().strftime("%H:%M")
    schedule = {k: ("02:12" if minute != "02:12" else "02:13") for k in SCHEDULE}
    schedule["report"] = minute
    settings = dict(email_reports=True, enabled=True, schedule=schedule)
    assert c.put("/api/preferences", json=settings).is_success
    tick()
    tick()
    assert len(sent) == 1
    c.post("/api/tasks/report")
    assert (
        len(sent) == 1
        and sent[0]["To"] == "candidate@example.invalid"
        and not sent[0]["Cc"]
        and not sent[0]["Bcc"]
    )
    assert (
        "team@example.invalid" in sent[0].get_content()
        and "Python Developer" in sent[0].get_content()
    )
    s = state(c)
    log = next(t for t in s["tasks"] if t["name"] == "delivery")
    assert log["status"] == ("Unconfirmed" if timeout else "Accepted")
    if not timeout:
        assert "test-id" in log["message"]
    assert not s["jobs"][0]["application"]["attempted"] and s["config"]["dry"]
    assert (HOME / "generated/reports" / (s["today"] + ".txt")).exists()


def test_no_private_data_in_legacy_alerts(listed, monkeypatch):
    from app import workers

    alerts = []
    monkeypatch.setattr(workers, "notify", lambda counts, **kwargs: alerts.append(counts))
    listed.post("/api/tasks/report")
    assert len(alerts) == 1 and "Applications submitted" in alerts[0]
    assert "@" not in alerts[0] and "Test Candidate" not in alerts[0]


def test_profile_change_blocks_report_delivery(listed, monkeypatch, tmp_path):
    token = tmp_path / "test-token.json"
    token.write_text(
        json.dumps(
            dict(
                mailbox="candidate@example.invalid", credentials=dict(refresh_token="fixture")
            )
        )
    )
    monkeypatch.setattr(reports, "TOKEN", token)
    monkeypatch.setattr(
        reports, "gmail_token", lambda _: pytest.fail("Tried to use wrong address")
    )
    assert listed.put("/api/preferences", json={"email_reports": True}).is_success
    assert listed.put(
        "/api/profile", json={**state(listed)["profile"], "email": "another@example.invalid"}
    ).is_success
    result = listed.post("/api/tasks/report").json()["message"]
    assert "Failed" in result and "Connect your verified mailbox" in result
    assert state(listed)["notifications"][0]["kind"] == "Daily report"


def test_smtp_self_only(listed, monkeypatch):
    c = listed
    sent = []

    class SMTP:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def login(self, *args):
            pass

        def send_message(self, msg, from_addr, to_addrs):
            sent.append((msg, from_addr, to_addrs))
            return {}

    monkeypatch.setattr(reports.smtplib, "SMTP_SSL", SMTP)
    for k, v in dict(
        SMTP_HOST="example.invalid",
        SMTP_PORT="465",
        SMTP_PASSWORD="fixture",
        PERSONAL_REPORTS_SMTP="true",
        SMTP_USER="candidate@example.invalid",
        REPORT_TO="other@example.invalid",
    ).items():
        monkeypatch.setenv(k, v)
    assert c.put("/api/preferences", json={"email_reports": True}).status_code == 422
    monkeypatch.setenv("REPORT_TO", "candidate@example.invalid")
    assert c.put("/api/preferences", json={"email_reports": True}).is_success
    c.post("/api/tasks/report")
    c.post("/api/tasks/report")
    assert (
        len(sent) == 1
        and sent[0][2] == ["candidate@example.invalid"]
        and sent[0][0]["To"] == "candidate@example.invalid"
    )
