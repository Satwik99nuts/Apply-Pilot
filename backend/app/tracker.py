import csv
import io
import re
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, HTTPException, Response
from fastapi.responses import FileResponse
from pydantic import Field
from sqlalchemy import select
from sqlalchemy import update as sql_update

from .db import HOME, Answer, Application, Interview, Job, Letter, Resume, now, record, stamp
from .dependencies import DB, get
from .matching import rescore
from .materials import change, prepare
from .schemas import STATES, Model

router = APIRouter(prefix="/api")


class Options(Model):
    one_page: bool = True
    template: str = "Auto"


@router.post("/jobs/{key}/prepare")
def generate(key: int, s: DB, opts: Options):
    rescore(s, False)
    r = prepare(s, get(s, Job, key), opts.one_page, opts.template)
    return {"message": f"Prepared resume v{r.id}, letter and draft answers"}


class ReminderAction(Model):
    due: date
    action: Literal["clear", "tomorrow", "week"]


@router.post("/applications/{key}/reminder")
def manage_reminder(key: int, s: DB, body: ReminderAction):
    today = now().date()
    if body.due > today:
        raise HTTPException(409, "Reminder is not due yet.")
    if body.action == "clear":
        follow_up = ""
        message = "Reminder cleared"
    else:
        days = 1 if body.action == "tomorrow" else 7
        follow_up = (today + timedelta(days=days)).isoformat()
        message = f"Reminder snoozed until {follow_up}"
    application = s.scalar(
        sql_update(Application)
        .where(Application.id == key, Application.follow_up == body.due.isoformat())
        .values(follow_up=follow_up)
        .returning(Application)
    )
    if application is None:
        raise HTTPException(409, "Reminder changed. Refresh and try again.")
    change(s, application, application.status, f"{message} (was due {body.due})")
    return {"message": message}


class Update(Model):
    status: str
    notes: str = ""
    follow_up: date | None = None
    confirmation: str = ""
    interview: datetime | None = None
    interview_notes: str = ""


@router.put("/applications/{key}")
def update(key: int, s: DB, body: Update):
    a = get(s, Application, key)
    job = get(s, Job, a.job_id)
    if (
        job.closed or job.data["deadline"] and job.data["deadline"] < stamp()[:10]
    ) and body.status in STATES[:5]:
        raise ValueError("Closed listings cannot be returned to the active queue")
    if body.status not in STATES:
        raise ValueError("Unknown status")
    if body.status in STATES[5:12] and not a.submitted:
        if len(body.confirmation) < 4:
            raise ValueError("Enter the actual employer confirmation or receipt first")
        a.confirmation = body.confirmation
        a.submitted = stamp()
        change(s, a, "Applied", "Manually confirmed by candidate")
    if a.submitted and body.status in STATES[:5] + ["Expired"]:
        raise ValueError("Confirmed submissions cannot return to preparation")
    if body.interview:
        if body.status != "Interview Scheduled":
            raise ValueError("Set Interview Scheduled to add a calendar event")
        start = body.interview.isoformat(timespec="minutes")
        event = s.scalar(select(Interview).filter_by(application_id=a.id, start=start))
        if event:
            event.notes = body.interview_notes
        else:
            s.add(Interview(application_id=a.id, start=start, notes=body.interview_notes))
    if body.status == "Interview Scheduled" and not s.scalar(
        select(Interview).filter_by(application_id=a.id)
    ):
        raise ValueError("Add an interview date and time")
    follow = body.follow_up.isoformat() if body.follow_up else ""
    if (
        a.status != body.status
        or body.notes != a.notes
        or follow != a.follow_up
        or body.interview
    ):
        change(
            s,
            a,
            body.status,
            "Candidate update" + (" · " + body.notes if body.notes else ""),
        )
    a.notes = body.notes
    a.follow_up = follow
    return {"message": "Tracking updated"}


@router.get("/export")
def export(s: DB):
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "Company",
            "Title",
            "Status",
            "Source",
            "URL",
            "Resume version",
            "Submitted",
            "Follow-up",
            "Notes",
            "Confirmation",
        ]
    )
    for j, a in s.execute(select(Job, Application).join(Application)):
        values = [
            j.company.name,
            j.title,
            a.status,
            j.data["source"],
            j.data["url"],
            a.resume_id,
            a.submitted,
            a.follow_up,
            a.notes,
            a.confirmation,
        ]
        writer.writerow(
            ["'" + str(x) if re.match(r"^\s*[=+\-@]", str(x)) else x for x in values]
        )
    return Response(
        "\ufeff" + buf.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=applications.csv"},
    )


class Bank(Model):
    question: str = Field(min_length=1, max_length=500)
    answer: str = Field(min_length=1, max_length=10000)


@router.put("/answers")
def bank(s: DB, body: Bank):
    item = s.scalar(select(Answer).filter_by(question=body.question))
    if item:
        item.answer = body.answer
    else:
        s.add(Answer(**body.model_dump()))
    record(s, "Answer bank updated")
    return {"message": "Answer saved. Regenerate materials to include it."}


@router.get("/letters/{key}/{fmt}")
def letter(key: int, fmt: str, s: DB):
    if fmt not in ("pdf", "docx"):
        raise ValueError("Unknown format")
    r = get(s, Resume, get(s, Letter, key).resume_id)
    path = (HOME / "generated/cover_letters" / Path(r.path).name).with_suffix("." + fmt)
    if not path.is_file():
        raise HTTPException(404, "Letter file unavailable. Prepare a new version.")
    return FileResponse(
        path,
        filename=f"Cover-letter-v{r.id}.{fmt}",
    )
