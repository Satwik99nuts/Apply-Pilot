import threading
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

from apscheduler.schedulers.background import BackgroundScheduler
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from .assistance import process
from .db import (
    HOME,
    Application,
    Board,
    Interview,
    Job,
    Log,
    Match,
    Notice,
    Resume,
    Session,
    Task,
    now,
    record,
    stamp,
)
from .discovery import sync
from .integrations import configured, inbox, notify
from .matching import rescore
from .materials import change, prepare
from .profile import current, prefs
from .reports import activity, send_once
from .schemas import SCHEDULE

task_lock = threading.Lock()


def summary(s):
    today = now().date()
    day = today.isoformat()
    rows = s.execute(
        select(Job, Application, Match)
        .join(Application, Application.job_id == Job.id)
        .join(Match, Match.job_id == Job.id)
    ).all()
    new = [m for j, a, m in rows if j.created.startswith(day)]
    eligible = [m for m in new if m.result["eligibility"] == "Eligible"]

    def count(cls, *conditions):
        return s.scalar(
            select(func.count(cls.id)).where(cls.created.startswith(day), *conditions)
        )

    profile, config = current(s), prefs(s)
    verified = profile.verified
    values = {
        "Jobs discovered": len(new),
        "Eligible opportunities": len(eligible)
        if verified
        else "Awaiting profile verification",
        "Strong matches": sum((m.score or 0) >= 80 for m in eligible)
        if verified
        else "Awaiting profile verification",
        "Applications prepared": s.scalar(
            select(func.count(func.distinct(Resume.job_id))).where(
                Resume.created.startswith(day)
            )
        ),
        "Attempts logged": sum(a.attempted.startswith(day) for j, a, m in rows),
        "Open internships": sum(
            "intern" in j.data["employment"].lower()
            and not j.closed
            and not a.submitted
            and a.status not in ("Expired", "Withdrawn")
            for j, a, _ in rows
        ),
        "Applications submitted": sum(a.submitted.startswith(day) for j, a, m in rows),
        "Attempted, receipt pending": sum(
            bool(a.attempted) and not a.submitted for j, a, m in rows
        ),
        "Pending reviews": sum(a.status == "Needs Review" for j, a, m in rows),
        "Deadlines within 7 days": sum(
            day <= (j.data["deadline"] or "") <= (today + timedelta(days=7)).isoformat()
            and not a.submitted
            and not j.closed
            for j, a, m in rows
        ),
        "Interviews scheduled": count(Interview),
        "Interview invitations by email": count(Notice, Notice.kind == "Interview Scheduled"),
        "Failed integrations": count(Log, Log.level == "error", Log.event != "Task failed"),
    }
    text = (
        "ApplyPilot daily report · "
        + day
        + "\n\n"
        + "\n".join(f"{k} · {v}" for k, v in values.items())
    )
    counts = text
    text += "\n" + activity(s, rows, day, profile, config)
    (HOME / f"generated/reports/{day}.txt").write_text(text, encoding="utf-8")
    n = s.scalar(select(Notice).filter_by(external_id="daily-" + day))
    if n:
        n.details = text
        n.dismissed = False
    else:
        s.add(
            Notice(external_id="daily-" + day, title=day, kind="Daily report", details=text)
        )
    s.commit()
    result = f"Report saved · {day}"
    if config.email_reports:
        result += " · " + send_once(s, day, text, profile)
    # Existing shared notification channels must never receive profile details or drafts.
    notify(counts, include_smtp=not config.email_reports)
    return result


def perform(s, name):
    c = prefs(s)
    rescore(s, False)
    if name in ("discover", "refresh"):
        boards = s.scalars(select(Board).where(Board.enabled.is_(True))).all()
        if not boards:
            raise ValueError("Add or enable a job board first")
        failures = []
        for b in boards:
            if not sync(s, b):
                failures.append(b.company)
            s.commit()
        if failures:
            raise ValueError("Check integrations for " + ", ".join(failures))
        return f"Synced {len(boards)} boards"
    if name == "report":
        return summary(s)
    if name == "inbox":
        return f"{inbox(s)} new email suggestions"
    if name == "queue":
        result = process(s)
        if configured()["gmail"]:
            inbox(s)
        return result
    if name not in ("shortlist", "prepare"):
        raise ValueError("Unknown task")
    if name == "prepare" and c.mode == "Manual":
        return "Manual mode · skipped"
    if name == "shortlist":
        rescore(s)
    expected = "Discovered" if name == "shortlist" else "Shortlisted"
    rows = s.execute(
        select(Job, Application, Match)
        .join(Application, Application.job_id == Job.id)
        .join(Match, Match.job_id == Job.id)
        .where(Application.status == expected, Match.score >= c.threshold)
        .order_by(Match.score.desc())
    ).all()
    n = 0
    for j, a, m in rows:
        if m.result["eligibility"] != "Eligible":
            continue
        if name == "shortlist":
            change(s, a, "Shortlisted", "Automatic shortlist")
        else:
            prepare(s, j)
        n += 1
        if n >= c.limit:
            break
    return f"{n} jobs " + ("shortlisted" if name == "shortlist" else "prepared")


def run_task(name, key=None):
    if name not in [*SCHEDULE, "inbox"]:
        raise ValueError("Unknown task")
    with task_lock, Session() as s:
        if key and not prefs(s).enabled:
            return "Paused"
        task = Task(name=name, key=key or uuid.uuid4().hex)
        s.add(task)
        try:
            s.commit()
        except IntegrityError:
            s.rollback()
            return "Already executed"
        try:
            result = perform(s, name)
            task.status = "Completed"
            task.message = result
            record(s, "Task completed", name + " · " + result)
        except Exception as e:
            s.rollback()
            task.status = "Failed"
            task.message = (
                str(e)[:240]
                if type(e) is ValueError
                else type(e).__name__ + " · check configuration and connectivity"
            )
            record(s, "Task failed", name + " · " + task.message, "error")
        task.finished = stamp()
        s.commit()
        return task.status + " · " + task.message


def tick(dispatch=None):
    with Session() as s:
        c = prefs(s)
        if not c.enabled:
            return
        local = now(c.zone)
        clock = local.strftime("%H:%M")
        due = [name for name, at in c.schedule.items() if at == clock]
        if c.recover_reports and clock > c.schedule["report"]:
            # Only recover today's missed report. Never replay a queue run or failed task.
            key = f"{local.date()}-report"
            if not s.scalar(select(Task.id).where(Task.key == key)):
                due.append("report")
    for name in due:
        (dispatch or run_task)(name, f"{local.date()}-{name}")


def start():
    # Keep the minute check responsive when a previous feed refresh is slow.
    from apscheduler.events import EVENT_SCHEDULER_SHUTDOWN

    pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="applypilot")
    scheduler = BackgroundScheduler(timezone="Asia/Kolkata")
    scheduler.add_listener(
        lambda _: pool.shutdown(wait=False, cancel_futures=True), EVENT_SCHEDULER_SHUTDOWN
    )
    scheduler.add_job(
        tick,
        "cron",
        kwargs={"dispatch": lambda name, key: pool.submit(run_task, name, key)},
        second=0,
        max_instances=1,
        coalesce=True,
        misfire_grace_time=45,
    )
    scheduler.start()
    return scheduler
