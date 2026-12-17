import json
from datetime import datetime

import httpx
import pytest
from app.db import HOME, now
from app.integrations import classify
from app.schemas import SCHEDULE
from app.workers import run_task, tick


def test_report_recovery(client, monkeypatch):
    monkeypatch.setattr("app.workers.now", lambda *args: datetime(2026, 12, 17, 22, 5))
    settings = {"enabled": True}
    client.put("/api/preferences", json=settings)
    dispatched = []

    def collect(*args):
        dispatched.append(args)

    tick(collect)
    settings.update(recover_reports=True, enabled=False)
    client.put("/api/preferences", json=settings)
    tick(collect)
    assert not dispatched
    settings.update(enabled=True)
    client.put("/api/preferences", json=settings)
    tick(collect)
    assert dispatched == [("report", "2026-12-17-report")]
    assert "Completed" in run_task(*dispatched[0])
    tick(collect)
    assert len(dispatched) == 1


def test_headless_connection(client, monkeypatch):
    monkeypatch.setenv("DESKTOP_OAUTH", "false")
    assert client.get("/api/reports/google").json()["desktop"] is False
    assert "desktop" in client.post("/api/reports/google").json()["detail"]


def test_scheduler(candidate, job):
    c = candidate
    c.post("/api/jobs", json=job)
    schedule = dict(SCHEDULE)
    schedule["shortlist"] = now().strftime("%H:%M")
    for k, v in schedule.items():
        if k != "shortlist" and v == schedule["shortlist"]:
            schedule[k] = "01:01" if v != "01:01" else "01:02"
    c.put(
        "/api/preferences",
        json={"enabled": True, "schedule": schedule, "threshold": 60},
    )
    tick()
    tick()
    state = c.get("/api/state").json()
    assert (
        len(state["tasks"]) == 1
        and state["jobs"][0]["application"]["status"] == "Shortlisted"
    )
    for task in ["prepare", "queue", "report"]:
        assert "Completed" in c.post("/api/tasks/" + task).json()["message"]
    state = c.get("/api/state").json()
    assert state["jobs"][0]["application"]["status"] == "Needs Review"
    assert "Applications submitted · 0" in state["notifications"][0]["details"]
    assert list((HOME / "generated/reports").glob("*.txt"))
    assert "Failed" in run_task("discover")
    c.put("/api/preferences", json={"enabled": False})
    assert run_task("report", "paused") == "Paused"


def test_inbox(client):
    assert classify("Unfortunately we cannot proceed") == "Rejected"
    for _ in range(2):
        assert client.post(
            "/api/inbox",
            files={"file": ("note.eml", b"Subject: Interview invitation\n\nSelect a time.")},
        ).is_success
    notes = client.get("/api/state").json()["notifications"]
    assert len(notes) == 1 and notes[0]["kind"] == "Interview Scheduled"
    assert client.post("/api/notifications/1").is_success


def test_dry_run(candidate, job, monkeypatch):
    def forbid(*args, **kwargs):
        raise AssertionError("No network")

    monkeypatch.setattr("app.assistance.httpx.post", forbid)
    c = candidate
    c.post("/api/jobs", json=job)
    c.post("/api/jobs/1/prepare", json={})
    assert c.get("/api/applications/1/packet").json()["form"]["name"] == "Test Candidate"
    preview = c.get("/api/applications/1/packet").json()
    assert (
        c.post(
            "/api/applications/1/approve", json={"preview_hash": preview["preview_hash"]}
        ).status_code
        == 422
    )
    assert c.post("/api/applications/1/dry-run").is_success
    assert not c.get("/api/state").json()["jobs"][0]["application"]["submitted"]
    c.put("/api/profile", json={"name": "Changed"})
    assert c.get("/api/applications/1/packet").status_code == 422


@pytest.mark.parametrize("receipt", [True, False])
def test_mock_receipt(candidate, monkeypatch, receipt):
    c = candidate
    jobs = [
        dict(
            text="Python Developer",
            id=str(i),
            hostedUrl="https://example.invalid/" + str(i),
            descriptionPlain="Python SQL fresher 2027 batch",
            categories={"location": "India"},
        )
        for i in (1, 2)
    ]
    calls = []
    monkeypatch.setattr("app.discovery.fetch", lambda *args: json.dumps(jobs).encode())

    def mock_post(*args, **kwargs):
        calls.append(args)
        return httpx.Response(
            200,
            json={"ok": True, "applicationId": "mock-id"} if receipt else {"ok": True},
        )

    monkeypatch.setattr("app.assistance.httpx.post", mock_post)
    for k, v in {
        "LEVER_API_KEY": "fixture",
        "LEVER_APPROVED_BOARD": "mock",
        "LEVER_BASIC_FORM_CONFIRMED": "true",
        "DRY_RUN": "false",
    }.items():
        monkeypatch.setenv(k, v)
    c.post("/api/boards", json={"kind": "Lever", "token": "mock", "company": "Mock"})
    c.post("/api/boards/1/sync")
    c.put("/api/preferences", json={"limit": 1, "mode": "Automatic"})
    for i in ["1", "2"]:
        assert c.post("/api/jobs/" + i + "/prepare", json={}).is_success
        path = "/api/applications/" + i
        preview = c.get(path + "/packet").json()
        assert c.post(
            path + "/approve", json={"preview_hash": preview["preview_hash"]}
        ).is_success
    for _ in range(2):
        run_task("queue")
    assert len(calls) == 1
    state = c.get("/api/state").json()
    assert sum(bool(j["application"]["submitted"]) for j in state["jobs"]) == int(receipt)
