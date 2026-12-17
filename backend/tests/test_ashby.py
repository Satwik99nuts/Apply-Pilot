import json

import httpx
import pytest
from app.workers import run_task

POSTING = "00000000-0000-4000-8000-000000000001"
RECEIPT = "00000000-0000-4000-8000-000000000002"


@pytest.mark.parametrize(
    "case", ["success", "blocked", "missing", "custom", "revoke", "wrong_posting", "dry"]
)
def test_ashby_checks(candidate, monkeypatch, case):
    c = candidate
    job = dict(
        id=POSTING,
        jobUrl=f"https://jobs.ashbyhq.com/mock/{POSTING}",
        title="Python Developer",
        location="India",
        descriptionPlain="Python SQL fresher 2027 batch",
    )
    monkeypatch.setattr(
        "app.discovery.fetch", lambda *a: json.dumps({"jobs": [job]}).encode()
    )
    for key, value in {
        "ASHBY_API_KEY": "test-only",
        "ASHBY_APPROVED_BOARD": "mock",
        "ASHBY_APPROVED_POSTING": RECEIPT if case == "wrong_posting" else POSTING,
        "ASHBY_BASIC_FORM_CONFIRMED": "true",
        "DRY_RUN": "true" if case == "dry" else "false",
    }.items():
        monkeypatch.setenv(key, value)
    calls = []

    def post(url, **kwargs):
        calls.append(url.split("/")[-1])
        assert kwargs["auth"] == ("test-only", "")
        if url.endswith("jobPosting.info"):
            assert kwargs["json"] == {
                "jobPostingId": POSTING,
                "includeUnpublishedJobPostings": False,
            }
            fields = [
                {"field": {"path": "_systemfield_" + name, "type": kind}}
                for name, kind in [("name", "String"), ("email", "Email"), ("resume", "File")]
            ]
            if case == "custom":
                fields.append({"field": {"path": "consent", "type": "Boolean"}})
            result = {
                "id": POSTING,
                "applicationFormDefinition": {"sections": [{"fields": fields}]},
            }
        else:
            assert url == "https://api.ashbyhq.com/applicationForm.submit"
            assert kwargs["files"]["resume_1"][1].startswith(b"%PDF")
            assert kwargs["data"]["allowSubmissionForUnpublishedJobPosting"] == "false"
            assert kwargs["data"]["jobPostingId"] == POSTING
            assert json.loads(kwargs["data"]["applicationForm"])["fieldSubmissions"] == [
                {"path": "_systemfield_name", "value": "Test Candidate"},
                {"path": "_systemfield_email", "value": "candidate@example.invalid"},
                {"path": "_systemfield_resume", "value": "resume_1"},
            ]
            result = {
                "submittedFormInstance": {} if case == "missing" else {"id": RECEIPT},
                "formMessages": {"blocked": case == "blocked"},
            }
        return httpx.Response(200, json={"success": True, "results": result})

    monkeypatch.setattr("app.ashby.httpx.post", post)
    assert c.post(
        "/api/boards", json={"kind": "Ashby", "token": "mock", "company": "Example"}
    ).is_success
    assert c.post("/api/boards/1/sync").is_success
    assert c.put("/api/preferences", json={"mode": "Automatic"}).is_success
    assert c.post("/api/jobs/1/prepare", json={}).is_success
    path = "/api/applications/1"
    preview = c.get(path + "/packet").json()
    assert c.post(path + "/approve", json={"preview_hash": "f" * 64}).status_code == 422
    assert c.post(
        path + "/approve", json={"preview_hash": preview["preview_hash"]}
    ).is_success == (case not in {"wrong_posting", "dry"})
    if case == "revoke":
        assert c.post(path + "/revoke").is_success
    for _ in range(2):
        assert "Completed" in run_task("queue")
    app = c.get("/api/state").json()["jobs"][0]["application"]
    assert bool(app["submitted"]) == (case == "success")
    assert app["confirmation"] == (RECEIPT if case == "success" else "")
    attempted = case in {"success", "blocked", "missing"}
    assert bool(app["attempted"]) == attempted
    assert calls == (
        ["jobPosting.info", "applicationForm.submit"]
        if attempted
        else ["jobPosting.info"]
        if case == "custom"
        else []
    )
