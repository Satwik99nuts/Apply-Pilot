import json
from datetime import date

import pytest
from app.matching import assess, extract
from app.schemas import JobInput, Preferences, Profile


@pytest.mark.parametrize(
    "text,expected",
    [
        ("Internship with stipend INR 9,000/month", "Ineligible"),
        ("Internship with stipend ₹10,000/month", "Eligible"),
        ("Salary 3.5 LPA", "Ineligible"),
        ("Salary 4 LPA", "Eligible"),
        ("Salary 3–6 LPA", "Review"),
        ("Salary 2–3 LPA", "Ineligible"),
        ("3+ years building backend systems", "Ineligible"),
        ("Requirements: 3+ years, strong Python and SQL", "Ineligible"),
        ("Our product has been live for 3+ years, serving teams", "Eligible"),
        ("2+ years of backend work", "Ineligible"),
        ("Batch of 2026 only", "Ineligible"),
        ("2026-2028 graduates", "Eligible"),
        ("Requires 2+ years of experience", "Ineligible"),
        ("Minimum CGPA 8.5", "Review"),
        ("Service bond of 2 years", "Review"),
        ("Graduating in 2027 or later", "Review"),
        ("Application deadline: 2020-05-01", "Ineligible"),
        ("0-1 years of experience", "Eligible"),
    ],
)
def test_eligibility(text, expected):
    p = Profile(verified=True, skills=["Python"], graduation=2027, years=0)
    d = extract(
        JobInput(title="Python Developer", company="Test", location="India", description=text)
    )
    assert assess(d, p, Preferences(), today=date(2026, 1, 1))["eligibility"] == expected


def test_remote():
    p = Profile(verified=True)
    for loc, value in [
        ("Remote worldwide", "Eligible"),
        ("Remote US only", "Ineligible"),
        ("Remote", "Review"),
        ("Bengaluru", "Eligible"),
        ("Indiana", "Ineligible"),
    ]:
        j = extract(
            JobInput(
                title="Python Developer",
                company="Test",
                location=loc,
                description="Python",
            )
        )
        result = assess(j, p, Preferences())
        assert result["eligibility"] == value
        assert result["pay"] == "Unknown"


def test_ashby_link(client, monkeypatch):
    listing = {
        "jobs": [
            {
                "id": "abc",
                "title": "Test",
                "location": "India",
                "descriptionPlain": "First",
                "jobUrl": "https://jobs.ashbyhq.com/test/abc",
            }
        ]
    }
    monkeypatch.setattr("app.discovery.fetch", lambda *args: json.dumps(listing).encode())
    link = {"url": listing["jobs"][0]["jobUrl"] + "/application", "company": "Test"}
    assert client.post("/api/import-link", json=link).is_success
    assert (
        client.post(
            "/api/import-link", json={**link, "url": "https://example.invalid/test/abc"}
        ).status_code
        == 422
    )
    assert client.get("/api/state").json()["jobs"][0]["description"] == "First"


def test_rollback_and_failed_feed(client, monkeypatch):
    assert (
        client.post(
            "/api/csv",
            files={
                "file": (
                    "bad.csv",
                    b"title,company,posted\nA,B,2025-01-01\nC,D,invalid",
                )
            },
        ).status_code
        == 422
    )
    assert not client.get("/api/state").json()["jobs"]
    client.post("/api/boards", json={"kind": "Ashby", "token": "fixture", "company": "test"})
    monkeypatch.setattr(
        "app.discovery.fetch",
        lambda *args: b'{"jobs":[{"title":"Test","jobUrl":"https://example.invalid/test"}]}',
    )
    client.post("/api/boards/1/sync")
    monkeypatch.setattr("app.discovery.fetch", lambda *args: b'{"error":"retry later"}')
    client.post("/api/boards/1/sync")
    assert client.get("/api/state").json()["jobs"][0]["application"]["status"] == "Discovered"
    assert "Error" in client.get("/api/state").json()["boards"][0]["health"]


def test_mandatory_questions(candidate, monkeypatch):
    def public_get(url, params):
        if params.get("questions"):
            return json.dumps(
                {
                    "questions": [
                        {"label": "Email", "required": True, "fields": [{"name": "email"}]},
                        {
                            "label": "Can you relocate?",
                            "required": True,
                            "fields": [{"name": "question_1"}],
                        },
                    ],
                    "data_compliance": [{"requires_consent": True}],
                }
            ).encode()
        return json.dumps(
            {
                "jobs": [
                    {
                        "title": "Python Developer",
                        "id": 1,
                        "absolute_url": "https://example.invalid/job",
                        "location": {"name": "India"},
                        "content": "Python",
                    }
                ]
            }
        ).encode()

    monkeypatch.setattr("app.discovery.fetch", public_get)
    c = candidate
    c.post("/api/boards", json={"kind": "Greenhouse", "company": "Example", "token": "test"})
    c.post("/api/boards/1/sync")
    assert c.post("/api/jobs/1/questions").is_success
    c.post("/api/boards/1/sync")
    c.post("/api/jobs/1/prepare", json={})
    packet = c.get("/api/applications/1/packet").json()
    assert "Can you relocate?" in packet["missing"] and len(packet["missing"]) == 2
    assert c.post("/api/applications/1/dry-run").status_code == 422


def test_retry_and_pagination(monkeypatch):
    from types import SimpleNamespace

    import httpx
    from app.discovery import fetch, rows

    calls = []

    def mock(*args, **kwargs):
        from contextlib import nullcontext

        calls.append(args)
        return nullcontext(
            httpx.Response(
                429 if len(calls) == 1 else 200,
                content=b"OK",
                request=httpx.Request("GET", "https://example.invalid"),
            )
        )

    monkeypatch.setattr("app.discovery.httpx.stream", mock)
    monkeypatch.setattr("app.discovery.time.sleep", lambda v: None)
    assert fetch("https://example.invalid") == b"OK" and len(calls) == 2

    def lever(url, params):
        return json.dumps(
            [
                {"id": i, "text": "Role", "hostedUrl": "https://example.invalid"}
                for i in range(100 if params["skip"] == 0 else 1)
            ]
        ).encode()

    monkeypatch.setattr("app.discovery.fetch", lever)
    assert len(list(rows(SimpleNamespace(kind="Lever", token="test")))) == 101
