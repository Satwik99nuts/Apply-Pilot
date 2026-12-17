from contextlib import asynccontextmanager
from threading import RLock
from urllib.parse import urlsplit

from alembic import command
from alembic.config import Config
from fastapi import FastAPI, HTTPException, Request, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from starlette.middleware.trustedhost import TrustedHostMiddleware

from . import google_reports, outreach, tracker
from .assistance import approve, packet, sign
from .db import (
    HOME,
    ROOT,
    Answer,
    Application,
    Board,
    Candidate,
    History,
    Interview,
    Job,
    Letter,
    Log,
    Match,
    Notice,
    Preference,
    Resume,
    Session,
    Task,
    fields,
    now,
    record,
)
from .dependencies import DB, get
from .discovery import csv_import, resolve_link, sync, upsert
from .integrations import configured, import_email, ollama
from .matching import rescore
from .profile import bootstrap, current, prefs, save_profile, upload
from .reports import report_channel
from .schemas import STATES, JobInput, PacketApproval, Preferences, Profile, Source
from .similarity import encoder
from .workers import run_task, start

lock = RLock()


def startup():
    command.upgrade(Config(str(ROOT / "backend/alembic.ini")), "head")
    with Session.begin() as s:
        bootstrap(s)
        rescore(s, False)
        for t in s.scalars(select(Task).where(Task.status == "Running")):
            t.status = "Failed"
            t.message = "Service interrupted. Inspect before retry."


@asynccontextmanager
async def lifespan(app):
    startup()
    scheduler = start()
    try:
        yield
    finally:
        scheduler.shutdown(wait=False)


app = FastAPI(title="ApplyPilot", lifespan=lifespan)
app.add_middleware(
    TrustedHostMiddleware,
    allowed_hosts=["127.0.0.1", "localhost", "testserver", "backend"],
)


@app.middleware("http")
async def local_only(request: Request, call_next):
    origin = request.headers.get("origin")
    if origin and urlsplit(origin).hostname not in (
        "localhost",
        "127.0.0.1",
        "testserver",
    ):
        return JSONResponse({"detail": "Use the local dashboard"}, 403)
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    return response


@app.exception_handler(RequestValidationError)
def invalid(request, e):
    first = e.errors()[0]
    return JSONResponse(
        {"detail": " · ".join(map(str, first["loc"][1:])) + " " + first["msg"]}, 422
    )


@app.exception_handler(ValueError)
def bad(request, e):
    return JSONResponse({"detail": str(e)[:200]}, 422)


@app.exception_handler(IntegrityError)
def duplicate(request, e):
    return JSONResponse({"detail": "Duplicate record or conflicting update"}, 409)


@app.get("/api/health")
def health():
    return {"ok": True}


@app.get("/api/state")
def state(s: DB):
    rescore(s, False)

    def allrows(cls, limit=None):
        return [
            fields(r) for r in s.scalars(select(cls).order_by(cls.id.desc()).limit(limit))
        ]

    jobs = []
    candidate = current(s)
    config = prefs(s)
    milestones = {}
    for key, status in s.execute(select(History.application_id, History.status).distinct()):
        milestones.setdefault(key, set()).add(status)
    for j, m, a in s.execute(
        select(Job, Match, Application)
        .join(Match, Match.job_id == Job.id)
        .join(Application, Application.job_id == Job.id)
        .order_by(Job.id.desc())
    ):
        jobs.append(
            {
                **j.data,
                "id": j.id,
                "created": j.created,
                "updated": j.updated,
                "saved": j.saved,
                "match": m.result,
                "draft": outreach.draft_for(j, a, m.result, candidate, config.mode),
                "application": {
                    **fields(a),
                    "stages": sorted(milestones.get(a.id, set()) | {a.status}),
                },
            }
        )
    c = s.get(Candidate, 1)
    return dict(
        today=now().date(),
        profile=candidate,
        report_channel=report_channel(candidate),
        google_reports=google_reports.status(),
        sources=c.sources,
        revision=c.revision,
        preferences=config,
        states=STATES,
        jobs=jobs,
        boards=allrows(Board),
        resumes=allrows(Resume),
        logs=allrows(Log, 200),
        tasks=allrows(Task, 100),
        answers=allrows(Answer),
        letters=allrows(Letter),
        interviews=allrows(Interview),
        notifications=allrows(Notice, 100),
        engine="MiniLM" if encoder() else "Keyword cosine",
        config=configured(),
    )


@app.put("/api/profile")
def profile(body: Profile, s: DB):
    if body.verified and not (body.name and (body.skills or body.projects or body.education)):
        raise ValueError("Add your name and at least one skill, project or qualification")
    save_profile(s, body)
    rescore(s)
    return {"message": "Profile saved"}


@app.post("/api/resumes")
def read_resume(file: UploadFile, s: DB):
    upload(s, file.file.read(10485761))
    rescore(s)
    return {"message": "Resume parsed. Check the profile before verifying."}


@app.get("/api/resumes/{key}/{fmt}")
def file_for(key: int, fmt: str, s: DB):
    r = get(s, Resume, key)
    if fmt not in (["pdf", "docx"] if r.job_id else ["pdf"]):
        raise HTTPException(404)
    path = (HOME / r.path).with_suffix("." + fmt)
    if not path.is_file():
        raise HTTPException(404, "Resume file unavailable. Upload or generate a new version.")
    return FileResponse(path, filename=f"Resume-v{key}.{fmt}")


@app.put("/api/preferences")
def settings(body: Preferences, s: DB):
    if body.email_reports and not prefs(s).email_reports and not report_channel(current(s)):
        raise ValueError("Connect your verified mailbox in Integrations first")
    if body.mode != "Automatic" or not body.enabled:
        for a in s.scalars(select(Application).where(Application.approval != "")):
            a.approval = ""
    s.get(Preference, 1).values = body.model_dump()
    rescore(s)
    record(s, "Settings updated", body.mode)
    return {"message": "Preferences saved"}


@app.post("/api/jobs")
def job(body: JobInput, s: DB):
    key, new = upsert(s, body)
    rescore(s, False)
    if new:
        record(s, "Job imported", body.title)
    return {"id": key, "message": "Job imported" if new else "Already tracked"}


@app.post("/api/csv")
def import_csv(file: UploadFile, s: DB):
    raw = file.file.read(5000001)
    if len(raw) > 5000000:
        raise ValueError("Use a CSV under 5 MB")
    return {"message": f"{csv_import(s, raw)} new jobs imported"}


@app.post("/api/import-link")
def import_link(body: dict[str, str], s: DB):
    return resolve_link(s, body.get("url", ""), body.get("company", ""))


@app.post("/api/jobs/{key}/save")
def save(key: int, s: DB):
    j = get(s, Job, key)
    j.saved = not j.saved
    return {"message": "Job saved" if j.saved else "Removed from saved jobs"}


@app.post("/api/jobs/{key}/questions")
def form_fields(key: int, s: DB):
    from .discovery import greenhouse_questions

    return greenhouse_questions(s, get(s, Job, key))


@app.post("/api/boards")
def board(body: Source, s: DB):
    s.add(Board(**body.model_dump()))
    record(s, "Board added", body.company)
    return {"message": "Source added"}


@app.post("/api/boards/{key}/toggle")
def toggle(key: int, s: DB):
    b = get(s, Board, key)
    b.enabled = not b.enabled
    return {"message": "Source updated"}


@app.post("/api/boards/{key}/sync")
def refresh(key: int, s: DB):
    with lock:
        b = get(s, Board, key)
        if not b.enabled:
            raise ValueError("Enable the board first")
        sync(s, b)
        return {"message": b.health}


@app.get("/api/applications/{key}/history")
def history(key: int, s: DB):
    return [
        fields(r)
        for r in s.scalars(
            select(History).where(History.application_id == key).order_by(History.id.desc())
        )
    ]


app.include_router(tracker.router)
app.include_router(outreach.router)
app.include_router(google_reports.router)


@app.post("/api/tasks/{name}")
def execute(name: str):
    return {"message": run_task(name)}


@app.post("/api/inbox")
def eml(file: UploadFile, s: DB):
    count = import_email(s, file.file.read(3000001))
    return {
        "message": "Suggestion added to notifications"
        if count
        else "Duplicate or unclassified message"
    }


@app.post("/api/notifications/{key}")
def dismiss(key: int, s: DB):
    get(s, Notice, key).dismissed = True
    return {"message": "Dismissed"}


@app.get("/api/applications/{key}/packet")
def preview(key: int, s: DB):
    rescore(s, False)
    data = packet(s, get(s, Application, key))
    return {**data, "preview_hash": sign(data)}


@app.post("/api/applications/{key}/approve")
def allow(key: int, s: DB, body: PacketApproval):
    approve(s, get(s, Application, key), body.preview_hash)
    return {"message": "Approved for next queue run"}


@app.post("/api/applications/{key}/revoke")
def revoke(key: int, s: DB):
    a = get(s, Application, key)
    a.approval = ""
    record(s, "Approval revoked", f"Application {key}")
    return {"message": "Approval revoked"}


@app.post("/api/applications/{key}/dry-run")
def simulate(key: int, s: DB):
    rescore(s, False)
    a = get(s, Application, key)
    data = packet(s, a)
    if data["missing"]:
        raise ValueError("Missing required answers")
    record(s, "Local form validated", f"Application {a.id} · no submission")
    s.add(History(application_id=a.id, status=a.status, note="Dry run only · nothing sent"))
    return {"message": "Dry run complete. Nothing sent."}


@app.post("/api/letters/{key}/suggest")
def editorial(key: int, s: DB):
    try:
        return {"suggestion": ollama(get(s, Letter, key).body)}
    except Exception:
        raise ValueError("Check local Ollama configuration") from None
