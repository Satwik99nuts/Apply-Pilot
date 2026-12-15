import json
from io import BytesIO

from app.discovery import feed_rows
from app.matching import assess, extract
from app.schemas import JobInput, Preferences, Profile
from reportlab.pdfgen.canvas import Canvas


def test_resume(client):
    buf = BytesIO()
    canvas = Canvas(buf)
    for i, line in enumerate(
        [
            "Test Candidate",
            "test@example.invalid",
            "Education",
            "B.Tech 2023 - 2027",
            "Projects",
            "ReactJS Java Python",
            "Internships",
            "Research",
        ]
    ):
        canvas.drawString(50, 700 - 25 * i, line)
    canvas.save()
    for _ in range(2):
        assert (
            client.post(
                "/api/resumes", files={"file": ("test.pdf", buf.getvalue())}
            ).status_code
            == 200
        )
    r = client.get("/api/state").json()
    assert len(r["resumes"]) == 2 and r["profile"]["graduation"] == 2027
    assert r["profile"]["frameworks"] == ["React"] and not r["profile"]["verified"]
    assert r["sources"]["name"]["Test Candidate"] == "PDF v2"
    assert client.post("/api/resumes", files={"file": ("bad.pdf", b"bad")}).status_code == 422


def test_match():
    p = Profile(verified=True, years=0, graduation=2027, skills=["JavaScript"])
    d = extract(
        JobInput(
            title="Engineering Intern",
            company="Test",
            location="Mumbai",
            description="JS, 2026 batch, unpaid, service bond, 2+ years of experience",
        )
    )
    r = assess(d, p, Preferences())
    assert len(r["reject"]) == 3 and r["review"] and r["matched"] == ["JavaScript"]
    assert r["eligibility"] == "Ineligible"
    assert (
        extract(JobInput(title="SDE", company="Test", description="5 LPA")).amount == 500000
    )
    assert (
        extract(
            JobInput(title="Intern", company="Test", description="INR 10,000/month")
        ).amount
        == 10000
    )


def test_api(candidate, job):
    c = candidate
    assert c.post("/api/jobs", json=job).json()["id"] == 1
    assert (
        "Already"
        in c.post("/api/jobs", json={**job, "url": job["url"] + "?utm_source=test"}).json()[
            "message"
        ]
    )
    item = c.get("/api/state").json()["jobs"][0]
    assert item["match"]["eligibility"] == "Eligible" and item["match"]["score"] > 60
    assert c.post("/api/jobs", json={**job, "url": "javascript:bad"}).status_code == 422
    assert c.put("/api/preferences", json={"weights": {"skills": 100}}).status_code == 422
    assert c.post(
        "/api/csv",
        files={"file": ("x.csv", b"title,company,deadline\nIntern,Test,2020-01-01")},
    ).is_success
    assert c.get("/api/state").json()["jobs"][0]["application"]["status"] == "Expired"


def test_connector(client, monkeypatch):
    data = {
        "jobs": [
            {
                "title": "Intern",
                "id": 34,
                "absolute_url": "https://example.invalid/apply",
                "content": "&lt;p&gt;Python&lt;/p&gt;",
            }
        ]
    }
    monkeypatch.setattr("app.discovery.fetch", lambda *a: json.dumps(data).encode())
    assert client.post(
        "/api/boards", json={"kind": "Greenhouse", "token": "mock", "company": "Test"}
    ).is_success
    for _ in range(2):
        assert client.post("/api/boards/1/sync").is_success
    jobs = client.get("/api/state").json()["jobs"]
    assert len(jobs) == 1 and jobs[0]["description"] == "Python"
    data["jobs"] = []
    client.post("/api/boards/1/sync")
    assert client.get("/api/state").json()["jobs"][0]["application"]["status"] == "Expired"
    assert (
        list(
            feed_rows(
                b"<rss><channel><item><title>Title</title><guid>x</guid></item></channel></rss>"
            )
        )[0]["title"]
        == "Title"
    )
