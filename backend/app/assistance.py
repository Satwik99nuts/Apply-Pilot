"""Explicit per-packet approval. No browser access or automatic retries on unclear delivery."""

import hashlib
import json
import os
import re
import time

import httpx
from sqlalchemy import func, or_, select, update

from . import ashby
from .db import (
    HOME,
    Application,
    Board,
    Candidate,
    History,
    Job,
    Letter,
    Listing,
    Match,
    Resume,
    now,
    record,
    stamp,
)
from .integrations import configured, dry
from .materials import change, job_signature
from .profile import current, prefs


def packet(s, a):
    j = s.get(Job, a.job_id)
    r = s.get(Resume, a.resume_id) if a.resume_id else None
    p = current(s)
    if a.attempted or a.submitted or j.closed or a.status in ("Expired", "Withdrawn"):
        raise ValueError("Application already processed or closed")
    if not p.verified or not r or r.revision != s.get(Candidate, 1).revision:
        raise ValueError("Prepare a packet with your current verified profile")
    if r.job_id != j.id or r.details.get("job_signature") != job_signature(j):
        raise ValueError("Listing changed. Prepare a new packet first.")
    letter = s.scalar(select(Letter).filter_by(resume_id=r.id))
    if not letter or not (HOME / r.path).is_file():
        raise ValueError("Missing packet files. Prepare a new version.")
    form = dict(name=p.name, email=p.email, phone=p.phone, comments=letter.body)
    missing = [k for k in ["name", "email"] if not form[k]]
    from .db import Answer

    bank = {v.question: v.answer for v in s.scalars(select(Answer))}
    missing += [
        q
        for q in j.data["required"]
        if not bank.get(q) or bank.get(q) != letter.answers.get(q)
    ]
    boards = s.execute(
        select(Board, Listing)
        .join(Listing)
        .where(
            Listing.job_id == j.id,
            Listing.active.is_(True),
            Board.enabled.is_(True),
            Board.kind.in_(("Lever", "Ashby")),
            Board.kind == j.data["source"],
        )
    ).all()
    board = boards[0] if len(boards) == 1 else None
    provider = board[0].kind if board else ""
    allowed = bool(
        board
        and board[0].token == os.getenv(provider.upper() + "_APPROVED_BOARD")
        and re.fullmatch(r"[\w-]+", board[1].external_id)
        and not j.data["required"]
        and configured()[provider.lower()]
        and (provider == "Lever" or ashby.approved_posting(board[1].external_id))
    )
    if provider == "Ashby" and allowed:
        form = {"name": p.name, "email": p.email}
    return dict(
        provider=provider,
        form=form,
        questions={q: letter.answers.get(q, "") for q in j.data["required"]},
        missing=missing,
        permitted=allowed,
        board=board[0].token if board else "",
        external_id=board[1].external_id if board else "",
        resume=r.id,
        file_hash=hashlib.sha256((HOME / r.path).read_bytes()).hexdigest(),
        letter=letter.id,
    )


def sign(payload):
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()


def approve(s, a, preview_hash):
    from .matching import rescore

    rescore(s, False)
    data = packet(s, a)
    if dry() or not data["permitted"] or prefs(s).mode != "Automatic":
        raise ValueError("Live automation is disabled or this board is unsupported")
    if preview_hash != sign(data):
        raise ValueError("Packet changed. Preview the current version before approving.")
    if data["missing"] or a.attempted or a.submitted or a.status != "Ready to Apply":
        raise ValueError("Review application first")
    if s.scalar(select(Match).filter_by(job_id=a.job_id)).result["eligibility"] != "Eligible":
        raise ValueError("Review eligibility")
    a.approval = sign(data)
    s.add(
        History(
            application_id=a.id,
            status=a.status,
            note=f"Approved {data['provider']} submission for resume v{a.resume_id}",
        )
    )
    record(s, "Packet approved", f"Application {a.id}")


def process(s):
    config = prefs(s)
    day = now().date().isoformat()
    used = s.scalar(
        select(func.count(Application.id)).where(
            or_(
                Application.attempted.startswith(day),
                Application.submitted.startswith(day),
            )
        )
    )
    submitted = 0
    reviewed = 0
    for a in s.scalars(
        select(Application).where(
            Application.status == "Ready to Apply",
            Application.attempted == "",
            Application.submitted == "",
        )
    ).all():
        s.flush()
        s.refresh(a)
        if a.attempted or a.submitted or a.status != "Ready to Apply":
            continue
        s.expire_all()
        config = prefs(s)
        if config.mode == "Manual":
            break
        try:
            data = packet(s, a)
        except (ValueError, OSError):
            change(s, a, "Needs Review", "Packet unavailable or stale. Regenerate materials.")
            reviewed += 1
            continue
        if data["missing"] or not data["permitted"] or config.mode != "Automatic":
            change(s, a, "Needs Review", "Complete on the original application page")
            reviewed += 1
            continue
        if dry() or not a.approval or used >= config.limit:
            continue
        if (
            s.scalar(select(Match).filter_by(job_id=a.job_id)).result["eligibility"]
            != "Eligible"
            or sign(data) != a.approval
        ):
            change(s, a, "Needs Review", "Reconfirm eligibility and packet")
            reviewed += 1
            continue
        raw = (HOME / s.get(Resume, a.resume_id).path).read_bytes()
        if hashlib.sha256(raw).hexdigest() != data["file_hash"]:
            change(s, a, "Needs Review", "The attachment changed. Regenerate the packet.")
            reviewed += 1
            continue
        if data["provider"] == "Ashby":
            try:
                ashby.check_form(data["external_id"])
            except Exception:
                change(
                    s, a, "Needs Review", "Ashby form could not be verified. No submission."
                )
                reviewed += 1
                continue
        # Reserve only if the preview is still approved after any remote form check.
        reserved = s.scalar(
            update(Application)
            .where(
                Application.id == a.id,
                Application.approval == sign(data),
                Application.status == "Ready to Apply",
                Application.attempted == "",
                Application.submitted == "",
            )
            .values(attempted=stamp())
            .returning(Application.id)
        )
        if reserved is None:
            continue
        change(
            s,
            a,
            "Needs Review",
            "Submission reserved. Check receipt before any further action.",
        )
        s.commit()
        used += 1
        try:
            time.sleep(0.6)
            if data["provider"] == "Ashby":
                a.confirmation = ashby.submit(data, raw)
            else:
                a.confirmation = submit_lever(data, raw)
            a.submitted = stamp()
            change(s, a, "Applied", f"{data['provider']} confirmed receipt")
            submitted += 1
        except Exception:
            change(
                s,
                a,
                "Needs Review",
                "No confirmed receipt. Inspect original site. Automatic retry blocked.",
            )
            record(s, "Submission unconfirmed", f"Application {a.id}", "error")
            reviewed += 1
        s.commit()
    return f"{submitted} confirmed · {reviewed} queued for manual review"


def submit_lever(data, raw):
    response = httpx.post(
        f"https://api.lever.co/v0/postings/{data['board']}/{data['external_id']}",
        params={"key": os.environ["LEVER_API_KEY"]},
        data=data["form"],
        files={"resume": ("resume.pdf", raw, "application/pdf")},
        timeout=20,
        follow_redirects=False,
    )
    result = response.json()
    if (
        response.status_code != 200
        or result.get("ok") is not True
        or not result.get("applicationId")
    ):
        raise ValueError("Unconfirmed")
    return str(result["applicationId"])
