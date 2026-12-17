"""Private daily digest. Public board content is data, never a delivery destination."""

import base64
import json
import os
import re
import smtplib
import ssl
from email.message import EmailMessage
from email.utils import make_msgid

import httpx
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from .db import HOME, History, Log, Task, record, stamp
from .integrations import configured, enabled
from .outreach import draft_for

TOKEN = HOME / "data/gmail-reports.json"
SCOPES = [
    "openid",
    "https://www.googleapis.com/auth/userinfo.email",
    "https://www.googleapis.com/auth/gmail.send",
]


def report_channel(profile):
    """Require a single address independently configured outside profile editing."""
    address = profile.email
    if not profile.verified or not re.fullmatch(
        r"[\w.+%-]+@[\w.-]+\.[a-zA-Z]{2,}", address, re.ASCII
    ):
        return ""
    if TOKEN.is_file():
        try:
            link = json.loads(TOKEN.read_text(encoding="utf-8"))
            if link["mailbox"].casefold() == address.casefold() and link["credentials"].get(
                "refresh_token"
            ):
                return "Gmail"
        except (OSError, ValueError, KeyError, AttributeError, TypeError):
            pass
    if (
        enabled("PERSONAL_REPORTS_SMTP")
        and configured()["smtp"]
        and address.casefold() == os.environ["REPORT_TO"].casefold()
        and address.casefold() == os.environ["SMTP_USER"].casefold()
    ):
        return "SMTP"
    return ""


def one_line(text):
    return " ".join(text.split())


def activity(s, rows, day, profile, config):
    lines = ["", "Sources checked today"]
    logs = s.scalars(
        select(Log)
        .where(
            Log.created.startswith(day),
            Log.event.in_(
                [
                    "Board synced",
                    "Discovery failed",
                    "CSV imported",
                    "Posting link imported",
                    "Job imported",
                ]
            ),
        )
        .order_by(Log.id)
    ).all()
    lines += [f"{v.created[11:16]}  {v.event} · {one_line(v.detail)}" for v in logs] or [
        "No imports or board checks today."
    ]
    tasks = s.scalars(
        select(Task)
        .where(Task.created.startswith(day), Task.finished != "")
        .order_by(Task.id)
    ).all()
    lines += ["", "Completed runs and failures"]
    lines += [
        f"{t.created[11:16]}  {t.name} · {t.status} · {one_line(t.message)}" for t in tasks
    ] or ["No prior task runs today."]
    events = {}
    for h in s.scalars(
        select(History).where(History.created.startswith(day)).order_by(History.id)
    ):
        if h.status == "Discovered" and h.note != "Listing availability changed":
            continue
        label = h.status
        if h.note.startswith("Email marked sent"):
            label = "Email marked sent manually"
        elif h.note.startswith("Dry run"):
            label = "Dry run only"
        elif h.note == "Manually confirmed by candidate":
            label = "Manually confirmed by candidate"
        elif h.note in {"Lever confirmed receipt", "Ashby confirmed receipt"}:
            label = h.note
        events.setdefault(h.application_id, []).append(h.created[11:16] + " " + label)

    lines += ["", "Job activity · India time"]
    actions, suggested, drafts = [], [], []
    for j, a, m in sorted(rows, key=lambda r: r[2].score or 0, reverse=True):
        title = f"{one_line(j.data['company'])} · {one_line(j.title)} · {one_line(j.data.get('location', '')) or 'Location unknown'}"
        source = j.data["source"]
        if source == "Himalayas":
            source += " (https://himalayas.app)"
        details = f"{title}\n{source} · {m.result['eligibility']} · " + (
            f"{m.score}/100" if m.score is not None else "unscored"
        )
        if j.data.get("deadline") and not j.closed and a.status != "Expired":
            details += " · Deadline " + j.data["deadline"]
        if j.data.get("url") and not j.closed and a.status != "Expired":
            details += "\n" + j.data["url"]
        if (
            j.created.startswith(day)
            or a.id in events
            or a.attempted.startswith(day)
            or a.submitted.startswith(day)
        ):
            timeline = events.get(a.id, [])
            if j.created.startswith(day):
                timeline = [j.created[11:16] + " Found", *timeline]
            if a.attempted.startswith(day) and not any(
                "Email marked sent manually" in v for v in timeline
            ):
                timeline.append("Attempt recorded")
            if a.submitted.startswith(day):
                timeline.append("Receipt recorded · " + one_line(a.confirmation)[:140])
            actions.append(
                details + "\n" + " → ".join(timeline) + f" · Current stage {a.status}"
            )
        if a.submitted or a.attempted or a.status in ("Withdrawn", "Expired") or j.closed:
            continue
        if m.result["eligibility"] == "Eligible" and len(suggested) < 10:
            reason = (
                "Below automatic shortlist threshold"
                if m.score < config.threshold
                else a.status
            )
            suggested.append(details + "\n" + reason)
        draft = draft_for(j, a, m.result, profile, config.mode)
        if draft:
            recipients = "\n".join(
                (
                    "Applications invited"
                    if c["explicit"]
                    else "Hiring contact only, verify before applying"
                )
                + " · "
                + c["email"]
                + "\nFrom the listing · "
                + c["evidence"]
                for c in draft["contacts"]
            )
            checks = " · ".join(m.result["review"])
            drafts.append(
                f"{details}\n{checks}\n{recipients}\nSubject · {draft['subject']}\n{draft['body']}"
            )
    lines = [
        "",
        "Top open matches",
        "\n\n".join(suggested) or "No eligible open matches.",
        "",
        f"Hiring email drafts · {len(drafts)} open · drafts only",
        "Check each posting, address and required attachments before using a draft.",
        "\n\n".join(drafts) or "No suitable listing publishes a hiring email.",
        *lines,
        "\n\n".join(actions) or "No new jobs or application activity today.",
    ]
    return "\n".join(lines)


def gmail_token(address):
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials

    data = json.loads(TOKEN.read_text(encoding="utf-8"))
    if data["mailbox"].casefold() != address.casefold():
        raise ValueError("Reconnect Gmail for this profile")
    creds = Credentials.from_authorized_user_info(data["credentials"], SCOPES)
    if not creds.valid:
        creds.refresh(Request())
        data["credentials"] = json.loads(creds.to_json())
        temp = TOKEN.with_suffix(".tmp")
        temp.write_text(json.dumps(data), encoding="utf-8")
        temp.chmod(0o600)
        temp.replace(TOKEN)
    return creds.token


def send_once(s, day, text, profile):
    key = f"personal-report-{day}"
    if s.scalar(select(Task).filter_by(key=key)):
        return "Email already attempted today. Check the delivery log."
    channel = report_channel(profile)
    if not channel:
        raise ValueError(
            "Report saved locally. Connect your verified mailbox in Integrations."
        )
    recipient = profile.email
    msg = EmailMessage()
    msg["Subject"] = f"ApplyPilot · Daily job search · {day}"
    msg["From"] = msg["To"] = recipient
    msg["Message-ID"] = make_msgid(domain="applypilot.local")
    msg.set_content(text)
    try:
        token = gmail_token(recipient) if channel == "Gmail" else None
    except Exception:
        raise ValueError(
            "Report saved locally. Reauthorize Gmail for reports and retry."
        ) from None

    # Reserve before sending. Even a crash or ambiguous network failure must not cause replay.
    task = Task(
        key=key,
        name="delivery",
        status="Unconfirmed",
        message=f"{channel} · check sent mail before any further action",
    )
    s.add(task)
    try:
        s.commit()
    except IntegrityError:
        s.rollback()
        return "Email already reserved today"
    try:
        if channel == "Gmail":
            reply = (
                httpx.post(
                    "https://gmail.googleapis.com/gmail/v1/users/me/messages/send",
                    headers={"Authorization": "Bearer " + token},
                    json={"raw": base64.urlsafe_b64encode(msg.as_bytes()).decode("ascii")},
                    timeout=25,
                    follow_redirects=False,
                )
                .raise_for_status()
                .json()
            )
            receipt = reply["id"]
            if not receipt:
                raise ValueError("No message ID")
        else:
            with smtplib.SMTP_SSL(
                os.environ["SMTP_HOST"],
                int(os.getenv("SMTP_PORT", "465")),
                timeout=20,
                context=ssl.create_default_context(),
            ) as smtp:
                smtp.login(os.environ["SMTP_USER"], os.environ["SMTP_PASSWORD"])
                if smtp.send_message(msg, from_addr=recipient, to_addrs=[recipient]):
                    raise ValueError("Recipient refused")
            receipt = str(msg["Message-ID"])
    except Exception:
        task.finished = stamp()
        record(s, "Report email unconfirmed", channel, "error")
        s.commit()
        raise ValueError(
            "Report saved locally. Email unconfirmed. Check sent mail. Repeat delivery blocked for today."
        ) from None
    task.status = "Accepted"
    task.finished = stamp()
    task.message = f"{channel} accepted report · Message ID {receipt}"
    record(s, "Personal report accepted", task.message)
    s.commit()
    return task.message
