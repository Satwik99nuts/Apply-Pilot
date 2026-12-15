import hashlib
import json
import re
from pathlib import Path
from uuid import uuid4

from docx import Document
from docx.shared import Mm, Pt
from jinja2 import Template
from reportlab.lib.pagesizes import A4
from reportlab.lib.utils import simpleSplit
from reportlab.pdfgen.canvas import Canvas
from sqlalchemy import select

from .db import (
    HOME,
    Answer,
    Application,
    Candidate,
    History,
    Letter,
    Match,
    Resume,
    record,
)
from .profile import current, normalize, prefs
from .similarity import terms

TEMPLATES = {
    "AI/ML": (
        "machine learning|ai\\b|ml\\b|artificial intelligence|generative",
        "Python|PyTorch|TensorFlow|NLP|Machine Learning|LLM|RAG|Pandas",
    ),
    "Full-stack": (
        "full[ -]?stack|front[ -]?end",
        "React|Next.js|Node.js|TypeScript|JavaScript|CSS|HTML",
    ),
    "Data engineering": (
        "data|analytics",
        "SQL|Python|Pandas|ETL|Spark|Airflow|Snowflake|Kafka",
    ),
    "Backend": (
        "backend|back-end|python",
        "Python|Java|FastAPI|Django|Node.js|PostgreSQL|REST|Docker",
    ),
    "Software engineering": (".*", "Java|Python|C++|Data Structures|Algorithms|Git"),
}


def render(path, text, one_page=False):
    doc = Document()
    section = doc.sections[0]
    section.page_width = Mm(210)
    section.page_height = Mm(297)
    section.top_margin = section.bottom_margin = Mm(16)
    section.left_margin = section.right_margin = Mm(17)
    style = doc.styles["Normal"]
    style.font.name = "Arial"
    style.font.size = Pt(10)
    style.paragraph_format.space_after = Pt(4)
    style.paragraph_format.line_spacing = 1.08
    pdf = Canvas(str(path.with_suffix(".pdf")), pagesize=A4)
    pdf.setTitle(text.splitlines()[0][:100])
    y = 797
    rows = text.splitlines()
    for idx, line in enumerate(rows):
        heading = line.isupper() and len(line) < 35 and not line.startswith("-")
        subheading = (
            " | " in line
            and idx > 1
            and not line.startswith("-")
            and idx + 1 < len(rows)
            and rows[idx + 1].startswith("- ")
        )
        size = 17 if idx == 0 else 11 if heading else 10
        font = "Helvetica-Bold" if idx == 0 or heading or subheading else "Helvetica"
        if heading:
            y -= 4
        para = doc.add_paragraph()
        run = para.add_run(line)
        run.bold = idx == 0 or heading or subheading
        run.font.size = Pt(size)
        for part in simpleSplit(line, font, size, 496) or [""]:
            if y < 46:
                if one_page:
                    raise ValueError("Use a shorter profile or select the full resume layout")
                pdf.showPage()
                y = 797
            pdf.setFont(font, size)
            pdf.drawString(49, y, part)
            y -= size + 3
        y -= 4
    pdf.save()
    doc.save(str(path.with_suffix(".docx")))


def change(s, a, status, note):
    if a.status != status:
        a.approval = ""
    a.status = status
    s.add(History(application_id=a.id, status=status, note=note))
    record(s, "Application updated", f"Job {a.job_id} · {status}")


def concise(entry, target, limit=1):
    """Keep evidence attached to its employer or project when reducing to one page."""
    head, *bullets = entry.split(" • ")
    bullets.sort(key=lambda line: -len(terms(line) & target))
    return " • ".join([head, *bullets[:limit]])


def drafts(p, j, selected, projects):
    focus = ", ".join(selected[:4])
    opening = "I am applying for the " + j.title + " position at " + j.company.name + "."
    skills = ("My technical skills include " + focus + ".") if focus else ""
    evidence = (
        projects[0]
        if projects
        else next(iter(p.experience + p.internships + p.education), "")
    )
    evidence = concise(evidence, terms(j.title + " " + j.data["description"]))
    label, separator, details = evidence.partition(" • ")
    example = label.split(" | ")[0] if separator else ""
    reason = f"I would like to contribute to {j.company.name} in the {j.title} role."
    if focus:
        reason += f" The opportunity to use {focus} is especially appealing to me."
    letter = Template("""Dear {{ company }} hiring team,

{{ opening }} {{ skills }}
{% if evidence %}
{% if example and projects %}In my {{ example }} project, I {{ details }}{% else %}{{ evidence }}{% endif %}
{% endif %}
I would welcome a conversation about your team's priorities for this position and where I could contribute. Thank you for considering my application.

Best regards,
{{ name }}
{{ contact }}""").render(
        company=j.company.name,
        opening=opening,
        skills=skills,
        evidence=evidence,
        example=re.sub(r"\s+20\d\d$", "", example)
        if re.match(
            r"^(Built|Developed|Designed|Managed|Created|Integrated|Architected|Implemented|Engineered|Led|Modeled)\b",
            details,
        )
        else "",
        details=details[:1].lower() + details[1:],
        projects=projects,
        focus=focus,
        name=p.name,
        contact=" · ".join(filter(None, [p.email, p.phone])),
    )
    answers = {
        "Tell us about yourself.": " ".join(
            filter(None, [f"My name is {p.name}.", skills, *p.education[:1]])
        ),
        "Why do you want to join us?": reason,
        "Why should we hire you?": " ".join(filter(None, [skills, evidence])),
        "Describe a relevant project.": evidence if projects else "",
        "What makes you suitable for this role?": " ".join(filter(None, [skills, evidence])),
        "When can you join?": "",
    }
    return letter, answers


def job_signature(job):
    return hashlib.sha256(json.dumps(job.data, sort_keys=True).encode()).hexdigest()


def prepare(s, j, one_page=True, template="Auto"):
    p = current(s)
    if not p.verified or not p.name:
        raise ValueError("Verify your profile first")
    if prefs(s).mode == "Manual":
        raise ValueError("Switch to Assisted or Automatic for preparation")
    a = s.scalar(select(Application).filter_by(job_id=j.id))
    if a.submitted or a.attempted or a.status in ("Withdrawn", "Expired") or j.closed:
        raise ValueError("Application closed or already processed")
    m = s.scalar(select(Match).filter_by(job_id=j.id)).result
    if template == "Auto":
        template = next(
            k for k, (pat, _) in TEMPLATES.items() if re.search(pat, j.title, re.I)
        )
    if template not in TEMPLATES:
        raise ValueError("Invalid template")
    priorities = TEMPLATES[template][1].lower().split("|")
    matched = {normalize(x).lower() for x in m["matched"]}
    skills = sorted(
        dict.fromkeys(p.skills + p.languages + p.frameworks),
        key=lambda x: (
            normalize(x).lower() not in matched,
            normalize(x).lower() not in priorities,
        ),
    )
    relevant = [x for x in skills if normalize(x).lower() in matched]
    target = terms(j.title + " " + j.data["description"])

    def rank(xs):
        return sorted(xs, key=lambda x: -len(terms(x) & target))

    projects = list(dict.fromkeys(m["projects"] + rank(p.projects)))
    work = rank(p.experience + p.internships)
    if one_page:
        projects = [concise(x, target) for x in projects]
        work = [concise(x, target) for x in work]
    summary = f"Applicant for {j.title} at {j.company.name}."
    if relevant:
        summary += " Relevant skills include " + ", ".join(relevant[:5]) + "."
    info = " | ".join(filter(None, [p.email, p.phone, p.location]))
    lines = [p.name, info, summary]
    sections = {
        "Technical skills": [", ".join(skills[:18] if one_page else skills)]
        if skills
        else [],
        "Education": p.education,
        "Projects": projects,
        "Experience": work,
        "Certifications": p.certifications,
        "Achievements": p.achievements,
        "Coursework": p.coursework,
    }
    if template in ("Backend", "Software engineering"):
        sections = {
            "Technical skills": sections.pop("Technical skills"),
            "Experience": sections.pop("Experience"),
            **sections,
        }
    omitted = ["Technical skills"] if one_page and len(skills) > 18 else []
    for heading, items in sections.items():
        selected = []
        for i, value in enumerate(items):
            # Use separate ASCII bullets. Some PDF readers extract WinAnsi bullets as DEL.
            if " • " in value and heading in ("Experience", "Projects"):
                block = value.split(" • ")
                chunk = [block[0], *["- " + line for line in block[1:]]]
            else:
                chunk = [
                    ("- " if heading in ("Projects", "Experience", "Achievements") else "")
                    + value
                ]
            if one_page and (
                i >= 3
                or sum(
                    len(simpleSplit(x, "Helvetica", 10, 485)) or 1
                    for x in lines + selected + [heading, *chunk]
                )
                > 37
            ):
                omitted.append(heading)
                continue
            selected.extend(chunk)
        if selected:
            lines += [heading.upper(), *selected]
    text = "\n".join(filter(None, lines)).replace("•", "-")
    tag = uuid4().hex
    path = Path("generated/resumes") / (tag + ".pdf")
    render(HOME / path, text, one_page)
    letter, answers = drafts(p, j, relevant, projects)
    bank = {x.question: x.answer for x in s.scalars(select(Answer))}
    for q in set(j.data["required"]) | set(answers):
        answers[q] = bank.get(q, answers.get(q, ""))
    render(HOME / "generated/cover_letters" / path.name, letter)
    changes = [
        "Targeted the summary to " + j.title + ".",
        "Ordered verified skills by listing overlap and the " + template + " template.",
        "Prioritized relevant projects and experience without changing their claims.",
    ]
    if omitted:
        changes.append("Omitted for space: " + ", ".join(sorted(set(omitted))) + ".")
    r = Resume(
        candidate_id=1,
        job_id=j.id,
        revision=s.get(Candidate, 1).revision,
        name=j.title + " · " + j.company.name,
        path=path.as_posix(),
        content=text,
        details=dict(
            template=template,
            changes=changes,
            one_page=one_page,
            job_signature=job_signature(j),
        ),
    )
    s.add(r)
    s.flush()
    s.add(Letter(resume_id=r.id, body=letter, answers=answers))
    a.resume_id = r.id
    a.approval = ""
    missing = [q for q in j.data["required"] if not bank.get(q)]
    change(
        s,
        a,
        "Ready to Apply"
        if m["eligibility"] == "Eligible" and p.email and not missing
        else "Needs Review",
        f"Prepared resume v{r.id} · {template}",
    )
    s.flush()
    return r
