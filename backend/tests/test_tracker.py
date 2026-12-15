from io import BytesIO

from docx import Document
from pypdf import PdfReader


def test_materials(candidate, job):
    c = candidate
    job["required"] = ["Can you relocate?"]
    c.post("/api/jobs", json=job)
    assert c.post("/api/jobs/1/prepare", json={}).is_success
    state = c.get("/api/state").json()
    assert state["jobs"][0]["application"]["status"] == "Needs Review"
    assert not state["letters"][0]["answers"]["Can you relocate?"]
    assert len(PdfReader(BytesIO(c.get("/api/resumes/1/pdf").content)).pages) == 1
    assert (
        "Test Candidate"
        in Document(BytesIO(c.get("/api/resumes/1/docx").content)).paragraphs[0].text
    )
    assert c.get("/api/letters/1/pdf").content.startswith(b"%PDF")
    c.put("/api/answers", json={"question": "Can you relocate?", "answer": "Test answer"})
    c.post("/api/jobs/1/prepare", json={"template": "Backend"})
    state = c.get("/api/state").json()
    assert state["jobs"][0]["application"]["status"] == "Ready to Apply"
    assert state["letters"][0]["answers"]["Can you relocate?"] == "Test answer"
    assert len(state["resumes"]) == 2


def test_tracking(candidate, job):
    c = candidate
    c.post("/api/jobs", json=job)
    assert c.put("/api/applications/1", json={"status": "Applied"}).status_code == 422
    assert c.put(
        "/api/applications/1",
        json={"status": "Applied", "confirmation": "fixture-receipt"},
    ).is_success
    assert c.put(
        "/api/applications/1",
        json={
            "status": "Interview Scheduled",
            "interview": "2027-02-02T14:00",
            "notes": "=test",
        },
    ).is_success
    assert c.get("/api/state").json()["interviews"]
    assert len(c.get("/api/applications/1/history").json()) >= 3
    assert "'=test" in c.get("/api/export").text
    assert c.post("/api/jobs/1/prepare", json={}).status_code == 422
