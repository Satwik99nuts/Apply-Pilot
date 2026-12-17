"""Evidence-backed, local email drafts. These functions never contact an employer."""

import re
from email import policy
from email.message import EmailMessage

from fastapi import APIRouter, Response
from pydantic import Field
from sqlalchemy import select

from .db import HOME, Application, Candidate, Job, Match, Resume, record, stamp
from .dependencies import DB, get
from .matching import rescore
from .materials import change, job_signature
from .profile import current, prefs
from .schemas import Model

router = APIRouter(prefix="/api")
ADDRESS = re.compile(
    r"(?<![\w.+%-])([a-z0-9_+%-][a-z0-9._+%-]{0,63}@(?:[a-z0-9-]+\.)+[a-z]{2,24})(?![\w-])",
    re.I,
)
EXCLUDE = re.compile(
    r"\b(?:accommodations?|accessibility|adjustments?|disabilit\w*|complaints?|helpdesk|privacy|fraud|scams?|phishing|technical support|support team|grievance|equal opportunity|dpo|security issue|unsubscribe|queries only|questions only)\b"
    r"|(?:do not|don't|never|cannot|no|not accepting|will not accept)\s+(?:\w+\s+){0,4}(?:send|email|accept|submit|apply|applications?|resumes?|cv)\b"
    r"|(?:only apply|apply only|applications? only) (?:via|through|on) (?:the |our )?(?:portal|website|form|link)"
    r"|(?:not|won't be) (?:be )?(?:accepted|considered|reviewed)|(?:fee|payment|deposit) required",
    re.I,
)
NO_EMAIL = re.compile(
    r"\b(?:do not|don['’]t|never|please avoid)\s+(?:e-?mail|send|submit)\s+(?:(?:us|your|any|a)\s+)?(?:applications?|resumes?|cv|by e-?mail)\b"
    r"|\b(?:e-?mail(?:ed)? applications?|applications? (?:by|via) e-?mail)\s+(?:(?:are|will)\s+)?not (?:be )?(?:accepted|considered)"
    r"|\b(?:apply only|only apply|applications? only) (?:via|through|on) (?:the |our )?(?:portal|website|form|link)",
    re.I,
)
INVITE = re.compile(
    r"\b(?:send|submit|share|forward|mail|e-?mail|drop)\b.{0,95}\b(?:cv|résumé|resume|portfolio|applications?|profiles?|curriculum vitae)s?\b"
    r"|\b(?:e-?mail|reach out to|contact) (?:me|us|our hiring team|our recruiters?) (?:directly )?(?:at|via)\s*[:\-]?\s*$"
    r"|\b(?:apply|applications?|applicants|interested candidates)\b.{0,65}\b(?:to|at|via|by|send|e-?mail|write|mail)\b"
    r"|\b(?:to apply|how to apply|application email|apply here)\s*[:\-]?\s*$",
    re.I,
)
RECRUITING = re.compile(
    r"^(?:hr|jobs?|careers?|hiring|talent|recruit(?:er|ment|ing)?|apply)(?:[._+-]|$)", re.I
)


def contacts(description):
    """Require a local instruction or a hiring mailbox. Never infer a domain or address."""
    found = {}
    text = " ".join(description.split())
    if NO_EMAIL.search(text):
        return []
    for m in ADDRESS.finditer(text):
        addr = m[1]
        local = addr.split("@")[0]
        if re.search(
            r"no[._-]?reply|privacy|abuse|support|accommodat|accessib|fraud|security|helpdesk|grievance",
            local,
            re.I,
        ):
            continue
        before = re.split(r"(?<=[.!?])\s+|[;|]", text[max(0, m.start() - 180) : m.start()])[
            -1
        ]
        after = re.split(r"(?<=[.!?])\s+|[;|]", text[m.end() : m.end() + 125])[0]
        evidence = (before + addr + after).strip()
        if EXCLUDE.search(evidence) or addr.casefold() in found:
            continue
        # Never associate a second address with an earlier address's instructions.
        instruction = ADDRESS.split(before)[-1]
        explicit = bool(
            INVITE.search(instruction)
            or re.match(
                r"\s*(?:with|to submit|to send)\s+(?:your |a )?(?:resume|cv|application|portfolio)\b",
                after,
                re.I,
            )
        )
        if not explicit and not RECRUITING.match(local):
            continue
        if len(found) < 5:
            found[addr.casefold()] = dict(email=addr, evidence=evidence, explicit=explicit)
    return sorted(found.values(), key=lambda c: not c["explicit"])


def draft_for(j, a, match, profile, mode):
    if (
        not profile.verified
        or mode == "Manual"
        or j.closed
        or a.attempted
        or a.submitted
        or a.status in ("Expired", "Withdrawn")
        or match["eligibility"] == "Ineligible"
        or "Check seniority" in match["review"]
        or "Check required professional experience" in match["review"]
        or "Check relevance to target roles" in match["review"]
        or re.search(
            r"\b(?:senior|sr|staff|principal|lead|manager|director|multiple roles)\b",
            j.title,
            re.I,
        )
        or len(j.title) > 125
        or re.search(
            r"(?:engineer|developer|analyst)\s*(?:,|\+|/|\band\b).{0,50}(?:engineer|developer|analyst|designer)",
            j.title,
            re.I,
        )
    ):
        return None
    addresses = [
        c
        for c in contacts(j.data["description"])
        if c["email"].casefold() != profile.email.casefold()
    ]
    if not addresses:
        return None
    title = " ".join(j.title.split())
    company = " ".join(j.data["company"].split())
    name = " ".join(profile.name.split())
    invited = any(c["explicit"] for c in addresses)
    intro = (
        f"I’m interested in the {title} position at {company}."
        if invited
        else f"Could you let me know the preferred way to apply for the {title} position at {company}?"
    )
    description = j.data["description"]
    if profile.location and re.search(
        r"where you(?:'re| are) based|your (?:current )?location", description, re.I
    ):
        intro += " I’m based in " + " ".join(profile.location.split()) + "."
    matched = match["matched"][:4]
    if matched:
        intro += " My skills include " + ", ".join(matched) + "."
    parts = [f"Dear {company} hiring team,", intro]
    if match["projects"]:
        project = match["projects"][0].split(" • ")[0].split(" | ")[0].strip()
        if project:
            parts.append(f"One project I’d be glad to discuss is {project}.")
    parts += [
        "I’d welcome the chance to discuss how I could contribute to your team. Thank you for your time.",
        "Best regards,\n" + name,
    ]
    subject = ("Application for " if invited else "Enquiry about ") + f"{title} – {name}"
    reference = re.search(
        r"\b(?:quoting|quote|reference code)\s*[:#]?\s*([A-Z0-9]+[-/][A-Z0-9-]{2,24})\b",
        description,
    )
    if reference:
        subject = f"[{reference[1]}] " + subject
    return dict(
        contacts=addresses,
        subject=subject,
        body="\n\n".join(parts),
    )


def active_draft(s, key):
    rescore(s, False)
    j = get(s, Job, key)
    a = s.scalar(select(Application).filter_by(job_id=key))
    m = s.scalar(select(Match).filter_by(job_id=key))
    draft = draft_for(j, a, m.result, current(s), prefs(s).mode)
    if not draft:
        raise ValueError("This application has no current hiring email draft")
    return j, a, draft


class Export(Model):
    recipient: str = Field(max_length=255)
    subject: str = Field(min_length=1, max_length=998)
    body: str = Field(min_length=1, max_length=20000)
    resume: int | None = None


@router.post("/jobs/{key}/email-draft")
def export(key: int, body: Export, s: DB):
    j, a, draft = active_draft(s, key)
    if body.recipient not in [c["email"] for c in draft["contacts"]] or re.search(
        r"[\r\n]", body.subject
    ):
        raise ValueError("Check the current posting and subject")
    msg = EmailMessage(policy=policy.SMTP)
    msg["X-Unsent"] = "1"
    msg["To"] = body.recipient
    msg["Subject"] = body.subject
    msg.set_content(body.body)
    if body.resume is not None:
        r = get(s, Resume, body.resume)
        path = HOME / r.path
        if (
            r.job_id != j.id
            or a.resume_id != r.id
            or not path.is_file()
            or r.revision != s.get(Candidate, 1).revision
            or r.details.get("job_signature") != job_signature(j)
        ):
            raise ValueError("Prepare a fresh tailored resume before attaching")
        msg.add_attachment(
            path.read_bytes(), maintype="application", subtype="pdf", filename="Resume.pdf"
        )
    record(s, "Email draft exported", f"Job {key} · nothing sent")
    return Response(
        msg.as_bytes(),
        media_type="message/rfc822",
        headers={"Content-Disposition": f'attachment; filename="draft-{key}.eml"'},
    )


class EmailRecord(Model):
    recipient: str
    reference: str = Field(min_length=4, max_length=250)


@router.post("/jobs/{key}/record-email")
def record_email(key: int, body: EmailRecord, s: DB):
    """A sent-folder reference is evidence of an attempt, never of employer receipt."""
    _, a, draft = active_draft(s, key)
    if body.recipient not in [c["email"] for c in draft["contacts"]]:
        raise ValueError("Recheck the published address")
    from sqlalchemy import update

    result = s.execute(
        update(Application)
        .where(
            Application.id == a.id, Application.attempted == "", Application.submitted == ""
        )
        .values(attempted=stamp(), approval="")
    )
    if result.rowcount != 1:
        raise ValueError("Already recorded")
    change(
        s,
        a,
        "Needs Review",
        f"Email marked sent by candidate to {body.recipient} · {body.reference}. Awaiting employer confirmation.",
    )
    record(s, "Email marked sent by candidate", f"Job {key} · receipt pending")
    return {"message": "Email attempt recorded. Awaiting employer confirmation."}
