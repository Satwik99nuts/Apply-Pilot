import os
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from dotenv import load_dotenv
from sqlalchemy import (
    JSON,
    ForeignKey,
    String,
    Text,
    UniqueConstraint,
    create_engine,
    event,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, relationship, sessionmaker
from sqlalchemy.orm import mapped_column as col

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env")
HOME = Path(os.getenv("APPLYPILOT_HOME", ROOT)).resolve()
for folder in [
    "data",
    "documents",
    "generated/resumes",
    "generated/cover_letters",
    "generated/reports",
]:
    (HOME / folder).mkdir(parents=True, exist_ok=True)


def now(zone="Asia/Kolkata"):
    return datetime.now(ZoneInfo(zone))


def stamp():
    return now().isoformat(timespec="seconds")


url = os.getenv("DATABASE_URL") or f"sqlite:///{HOME / 'data/applypilot.db'}"
if os.name == "nt" and url.startswith("postgresql+psycopg:"):
    # Prefer the installed PostgreSQL client where the bundled native wrapper is unavailable.
    pg_bin = Path(
        os.environ.get("PGBIN") or Path(os.environ["ProgramFiles"]) / "PostgreSQL/18/bin"
    )
    if pg_bin.is_absolute() and (pg_bin / "libpq.dll").is_file():
        os.environ.setdefault("PSYCOPG_IMPL", "python")
        os.environ["PATH"] = str(pg_bin) + os.pathsep + os.environ["PATH"]
engine = create_engine(
    url,
    connect_args={"check_same_thread": False, "timeout": 30}
    if url.startswith("sqlite")
    else {},
    hide_parameters=True,
)
if url.startswith("sqlite"):

    @event.listens_for(engine, "connect")
    def sqlite_settings(conn, _):
        conn.execute("PRAGMA foreign_keys=ON")
        conn.execute("PRAGMA journal_mode=WAL")


Session = sessionmaker(engine, expire_on_commit=False)


class Row(DeclarativeBase):
    id: Mapped[int] = col(primary_key=True)
    created: Mapped[str] = col(default=stamp, index=True)


class Candidate(Row):
    __tablename__ = "candidates"
    contact: Mapped[dict] = col(JSON, default=dict)
    verified: Mapped[bool] = col(default=False)
    sources: Mapped[dict] = col(JSON, default=dict)
    revision: Mapped[int] = col(default=0)


class Detail:
    candidate_id: Mapped[int] = col(ForeignKey("candidates.id"), index=True)
    value: Mapped[str] = col(Text)
    source: Mapped[str]


class Skill(Detail, Row):
    __tablename__ = "skills"


class Education(Detail, Row):
    __tablename__ = "education"


class Experience(Detail, Row):
    __tablename__ = "experience"


class Project(Detail, Row):
    __tablename__ = "projects"


DETAILS = {
    "skills": Skill,
    "education": Education,
    "experience": Experience,
    "projects": Project,
}


class Preference(Row):
    __tablename__ = "preferences"
    values: Mapped[dict] = col(JSON)


class Board(Row):
    __tablename__ = "sources"
    kind: Mapped[str]
    token: Mapped[str]
    company: Mapped[str]
    enabled: Mapped[bool] = col(default=True)
    checked: Mapped[str] = col(default="")
    health: Mapped[str] = col(default="Not synced")
    __table_args__ = (UniqueConstraint("kind", "token"),)


class Company(Row):
    __tablename__ = "companies"
    name: Mapped[str] = col(unique=True)


class Job(Row):
    __tablename__ = "jobs"
    company_id: Mapped[int] = col(ForeignKey("companies.id"), index=True)
    company: Mapped[Company] = relationship(lazy="joined")
    fingerprint: Mapped[str] = col(String(64), index=True)
    link_key: Mapped[str | None] = col(String(64), unique=True)
    title: Mapped[str] = col(index=True)
    data: Mapped[dict] = col(JSON)
    closed: Mapped[bool] = col(default=False)
    saved: Mapped[bool] = col(default=False, index=True)
    updated: Mapped[str] = col(default=stamp)


class Listing(Row):
    __tablename__ = "listings"
    board_id: Mapped[int] = col(ForeignKey("sources.id"), index=True)
    external_id: Mapped[str]
    job_id: Mapped[int] = col(ForeignKey("jobs.id"), index=True)
    active: Mapped[bool] = col(default=True)
    __table_args__ = (UniqueConstraint("board_id", "external_id"),)


class Match(Row):
    __tablename__ = "matches"
    job_id: Mapped[int] = col(ForeignKey("jobs.id"), unique=True)
    score: Mapped[int | None] = col(index=True)
    result: Mapped[dict] = col(JSON)
    day: Mapped[str]


class Resume(Row):
    __tablename__ = "resumes"
    candidate_id: Mapped[int] = col(ForeignKey("candidates.id"))
    job_id: Mapped[int | None] = col(ForeignKey("jobs.id"), index=True)
    name: Mapped[str]
    revision: Mapped[int]
    content: Mapped[str] = col(Text)
    path: Mapped[str]
    details: Mapped[dict] = col(JSON)


class Letter(Row):
    __tablename__ = "letters"
    resume_id: Mapped[int] = col(ForeignKey("resumes.id"), unique=True)
    body: Mapped[str] = col(Text)
    answers: Mapped[dict] = col(JSON)


class Answer(Row):
    __tablename__ = "answers"
    question: Mapped[str] = col(unique=True)
    answer: Mapped[str] = col(Text)


class Application(Row):
    __tablename__ = "applications"
    job_id: Mapped[int] = col(ForeignKey("jobs.id"), unique=True)
    status: Mapped[str] = col(default="Discovered", index=True)
    notes: Mapped[str] = col(Text, default="")
    follow_up: Mapped[str] = col(default="")
    resume_id: Mapped[int | None] = col(ForeignKey("resumes.id"))
    confirmation: Mapped[str] = col(default="")
    submitted: Mapped[str] = col(default="", index=True)
    attempted: Mapped[str] = col(default="")
    approval: Mapped[str] = col(default="")


class History(Row):
    __tablename__ = "history"
    application_id: Mapped[int] = col(ForeignKey("applications.id"), index=True)
    status: Mapped[str]
    note: Mapped[str]


class Interview(Row):
    __tablename__ = "interviews"
    application_id: Mapped[int] = col(ForeignKey("applications.id"), index=True)
    start: Mapped[str] = col(index=True)
    notes: Mapped[str]


class Notice(Row):
    __tablename__ = "notifications"
    links: Mapped[list] = col(JSON, default=list, server_default="[]")
    external_id: Mapped[str] = col(unique=True)
    kind: Mapped[str]
    title: Mapped[str]
    details: Mapped[str] = col(Text)
    dismissed: Mapped[bool] = col(default=False)


class Task(Row):
    __tablename__ = "tasks"
    key: Mapped[str] = col(unique=True)
    name: Mapped[str]
    status: Mapped[str] = col(default="Running")
    message: Mapped[str] = col(default="")
    finished: Mapped[str] = col(default="")


class Log(Row):
    __tablename__ = "logs"
    event: Mapped[str]
    detail: Mapped[str]
    level: Mapped[str] = col(default="info")


def record(s, event, detail="", level="info"):
    import json

    print(
        json.dumps(dict(timestamp=stamp(), event=event, detail=detail, level=level)),
        flush=True,
    )
    s.add(Log(event=event, detail=detail, level=level))


def fields(row):
    return {c.name: getattr(row, c.name) for c in row.__table__.columns}
