import hashlib
import re
from io import BytesIO

from pypdf import PdfReader
from sqlalchemy import delete, select

from .db import DETAILS, HOME, Application, Candidate, Preference, Resume, record
from .schemas import Preferences, Profile

LANG = "Python|JavaScript|TypeScript|Java|C++|C#|Go|Rust|Kotlin|Swift|Ruby|PHP|Scala|R|SQL|Dart|Bash".split(
    "|"
)
FRAME = "React|Next.js|Node.js|Express|Django|Flask|FastAPI|Spring Boot|Angular|Vue|Tailwind CSS|TensorFlow|PyTorch|scikit-learn|LangChain|LangGraph|Spark|Flutter".split(
    "|"
)
OTHER = "HTML|CSS|REST|GraphQL|Git|GitHub|Linux|Docker|Kubernetes|AWS|Azure|GCP|PostgreSQL|MySQL|MongoDB|Redis|SQLite|Kafka|Hadoop|Airflow|Snowflake|Databricks|Pandas|NumPy|Tableau|Power BI|Excel|ETL|Data Structures|Algorithms|Machine Learning|Deep Learning|NLP|Generative AI|LLM|RAG|Computer Vision|AI|CI/CD|Microservices|Terraform|Jenkins|Selenium|Playwright|Figma|OOP|DBMS|Data Analysis|Data Engineering|Vector Databases|Hugging Face".split(
    "|"
)
ALIASES = {
    "js": "JavaScript",
    "ts": "TypeScript",
    "reactjs": "React",
    "react.js": "React",
    "nodejs": "Node.js",
    "nextjs": "Next.js",
    "golang": "Go",
    "ml": "Machine Learning",
    "genai": "Generative AI",
    "gen ai": "Generative AI",
    "k8s": "Kubernetes",
    "postgres": "PostgreSQL",
    "sklearn": "scikit-learn",
    "llms": "LLM",
    "restful": "REST",
    "natural language processing": "NLP",
    "artificial intelligence": "AI",
    "google cloud": "GCP",
    "amazon web services": "AWS",
    "tailwind": "Tailwind CSS",
    "retrieval augmented generation": "RAG",
    "large language models": "LLM",
}
LANG.append("C")
FRAME.extend(["Streamlit", "Framer Motion", "OpenCV", "Celery", "Express.js"])
OTHER.extend(
    [
        "Sass",
        "SQL Server",
        "Data Modeling",
        "Supabase",
        "ChromaDB",
        "FAISS",
        "YOLO",
        "Prompt Engineering",
        "Postman",
        "VS Code",
        "Operating Systems",
        "Computer Networks",
        "Wireframing",
        "Gemini",
        "SSMS",
        "BM25",
        "OpenAI",
        "LiteLLM",
        "Vercel",
    ]
)
ALIASES.update(
    {
        "ms sql server": "SQL Server",
        "mssql": "SQL Server",
        "expressjs": "Express.js",
        "react js": "React",
        "node js": "Node.js",
        "next js": "Next.js",
        "github actions": "GitHub Actions",
    }
)
LOOKUP = {**{v.lower(): v for v in LANG + FRAME + OTHER}, **ALIASES}
PATTERN = re.compile(
    r"(?<![\w#+])(?:"
    + "|".join(map(re.escape, sorted(LOOKUP, key=len, reverse=True)))
    + r")(?![\w#+])",
    re.I,
)


def normalize(x):
    return LOOKUP.get(x.lower().strip(), x.strip())


def skills(text):
    # Avoid treating funding rounds, executive titles and company names as languages.
    text = re.sub(
        r"\b(?:series|class|grade|category|level)\s+C\b|\bC[- ](?:suite|level)\b|\bR\s*&\s*D\b|\bGo(?:-to-market| to market)\b",
        " ",
        text,
        flags=re.I,
    )
    return list(
        dict.fromkeys(
            normalize(m[0])
            for m in PATTERN.finditer(text)
            if m[0].lower() not in {"go", "r", "rest", "ts", "js", "c"}
            or m[0] in {"Go", "R", "REST", "TS", "JS", "C"}
        )
    )


SECTIONS = {
    "combined": r"(?:certifications?|certificates?)\s*(?:&|and|/)\s*(?:achievements?|awards?)",
    "education": "education|educational qualifications|academics|academic background",
    "experience": "(?:professional |work |relevant )?experience|employment(?: history)?",
    "internships": "internships?|internship experience",
    "projects": "(?:academic |personal |selected |technical |key )?projects?",
    "certifications": "certifications?|certificates?|licenses and certifications",
    "achievements": "(?:awards and )?achievements?|awards|honors",
    "coursework": "(?:relevant )?coursework|courses",
    "skills": "(?:technical )?skills|technologies|programming languages|frameworks",
    "skip": "summary|objective|interests|profile|languages|activities|leadership|publications|references|contact",
}


BULLET = re.compile(r"^(?:[•●▪◦]|\- )\s*")
DATED = re.compile(
    r"\b(?:19|20)\d{2}\s*(?:[-–—]\s*(?:\w+\.?\s*)?(?:(?:19|20)\d{2}|present|current))?\s*$",
    re.I,
)


def entries(lines):
    """Preserve the heading, supporting lines and bullets as one editable record."""
    if not lines:
        return []
    if not any(BULLET.match(line) for line in lines):
        return lines
    blocks = []
    current = []
    for line in lines:
        bullet = BULLET.match(line)
        if (
            not bullet
            and current
            and (
                DATED.search(line)
                or (
                    len(current) > 1
                    and current[-1].endswith((".", "!"))
                    and len(line) < 95
                    and line[0].isupper()
                )
            )
        ):
            blocks.append(" • ".join(current))
            current = []
        if bullet or not current:
            current.append(BULLET.sub("", line))
        elif len(current) == 1:
            current[0] += " | " + line
        else:
            current[-1] += " " + line
    if current:
        blocks.append(" • ".join(current))
    return blocks


def bullet_items(lines):
    items = []
    for line in lines:
        if not items or BULLET.match(line):
            items.append(BULLET.sub("", line))
        else:
            items[-1] += " " + line
    return items


def parse(text):
    text = re.sub(r"(?<=[a-z])-\s*\n\s*(?=[a-z])", "", text)
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    if not lines:
        raise ValueError("No selectable text found. Upload a text-based PDF.")
    data = Profile().model_dump()
    name = lines[0]
    if re.fullmatch(r"[\w .'-]{2,70}", name) and not re.search(
        r"\d|resume|curriculum vitae", name, re.I
    ):
        data["name"] = name
    for key, pattern in {
        "email": r"[\w.+-]+@[\w.-]+\.[a-zA-Z]{2,}",
        "phone": r"(?<!\d)(?:\+?\d{1,3}[- .]?)?(?:\(?\d{3}\)?[ -]?\d{3}[ -]?\d{4}|\d{5}[ -]?\d{5})(?!\d)",
        "location": r"(?im)^location\s*:\s*([^\n|]+)",
    }.items():
        m = re.search(pattern, text)
        if m:
            data[key] = m.group(m.lastindex or 0).strip()
    section = "skip"
    groups = {k: [] for k in SECTIONS}
    for line in lines:
        for key, pattern in SECTIONS.items():
            m = re.fullmatch("(?:" + pattern + r")\s*(?::\s*(.*))?", line, re.I)
            if m:
                if (
                    section == "skills"
                    and key == "skip"
                    and re.match(r"^languages\s*:", line, re.I)
                ):
                    key = "skills"
                section = key
                line = m[1] or ""
                break
        if line:
            groups[section].append(line)
    for key in ("projects", "experience", "internships"):
        data[key] = entries(groups[key])
    for entry in list(data["experience"]):
        if re.search(r"\bintern(?:ship)?\b", entry.split(" • ")[0], re.I):
            data["internships"].append(entry)
            data["experience"].remove(entry)
    data["education"] = [BULLET.sub("", line) for line in groups["education"]]
    data["coursework"] = [
        x.strip() for x in re.split("[,;•]", " ".join(groups["coursework"])) if x.strip()
    ]
    for key in ("certifications", "achievements"):
        items = groups[key]
        data[key] = bullet_items(items) if any(BULLET.match(x) for x in items) else items
    for item in bullet_items(groups["combined"]):
        for detail in re.split(r";\s*", item):
            kind = (
                "achievements"
                if re.search(r"ranked|shortlist|hackathon|winner|award|star\b", detail, re.I)
                else "certifications"
            )
            if detail:
                data[kind].append(detail)
    years = re.findall(r"\b20[0-9]{2}\b", " ".join(data["education"]))
    if years:
        data["graduation"] = int(max(years))
    data["skills"] = list(dict.fromkeys(skills(" ".join(groups["skills"])) + skills(text)))
    data["languages"] = [x for x in data["skills"] if x in LANG]
    data["frameworks"] = [x for x in data["skills"] if x in FRAME]
    return Profile(**data)


def bootstrap(s):
    if not s.get(Preference, 1):
        s.add(Preference(id=1, values=Preferences().model_dump()))
    if not s.get(Candidate, 1):
        s.add(Candidate(id=1, contact={}, sources={}))
    s.flush()
    path = HOME / "documents/resume.pdf"
    if path.exists() and not s.scalar(select(Resume.id).where(Resume.job_id.is_(None))):
        try:
            upload(s, path.read_bytes())
        except ValueError as e:
            record(s, "Resume requires attention", str(e), "error")


def prefs(s):
    return Preferences(**s.get(Preference, 1).values)


def current(s):
    c = s.get(Candidate, 1)
    data = {**c.contact, "verified": c.verified}
    for k, model in DETAILS.items():
        data[k] = list(
            s.scalars(select(model.value).where(model.candidate_id == 1).order_by(model.id))
        )
    return Profile(**data)


def save_profile(s, p, source="Candidate"):
    c = s.get(Candidate, 1)
    old = current(s).model_dump()
    origins = {}
    data = p.model_dump(exclude={"verified"})
    for k, v in data.items():
        values = v if isinstance(v, list) else [v]
        origins[k] = {
            str(item): c.sources.get(k, {}).get(str(item), source)
            if source == "Candidate"
            else source
            for item in values
            if item != "" and item is not None
        }
    for k, model in DETAILS.items():
        s.execute(delete(model).where(model.candidate_id == 1))
        s.add_all(
            [model(candidate_id=1, value=x, source=origins[k][x]) for x in data.pop(k) if x]
        )
    c.contact, c.verified, c.sources = data, p.verified, origins
    if p.model_dump() != old or source != "Candidate":
        c.revision += 1
        for a in s.scalars(
            select(Application).where(
                (Application.approval != "") | (Application.status == "Ready to Apply")
            )
        ):
            a.approval = ""
            if a.status == "Ready to Apply" and a.resume_id:
                from .materials import change

                change(
                    s, a, "Needs Review", "Profile changed. Regenerate application materials."
                )
    record(s, "Profile verified" if p.verified else "Profile updated", source)
    s.flush()


def upload(s, raw):
    if len(raw) > 10 * 1024 * 1024:
        raise ValueError("Maximum upload size is 10 MB")
    try:
        doc = PdfReader(BytesIO(raw))
        if doc.is_encrypted or len(doc.pages) > 30:
            raise ValueError()
        text = "\n".join(page.extract_text() for page in doc.pages)
    except Exception:
        raise ValueError("Use an unlocked PDF with at most 30 pages") from None
    p = parse(text)
    digest = hashlib.sha256(raw).hexdigest()
    path = f"documents/{digest}.pdf"
    if not (HOME / path).exists():
        (HOME / path).write_bytes(raw)
    r = Resume(
        candidate_id=1,
        name="Original resume",
        revision=s.get(Candidate, 1).revision + 1,
        path=path,
        content=text,
        details=p.model_dump(),
    )
    s.add(r)
    s.flush()
    save_profile(s, p, f"PDF v{r.id}")
    return r.id
