import csv
import hashlib
import html
import io
import ipaddress
import re
import socket
import threading
import time
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from urllib.parse import parse_qsl, unquote, urlencode, urlsplit

import httpx
from bs4 import BeautifulSoup
from defusedxml import ElementTree as XML
from sqlalchemy import func, select

from .alerts import posting
from .db import Application, Company, History, Job, Listing, Match, now, record, stamp
from .matching import INDIA, extract, rescore
from .schemas import JobInput


def plain(value):
    doc = BeautifulSoup(html.unescape(value or ""), "html.parser")
    for a in doc.find_all("a", href=True):
        href = a["href"]
        if href.lower().startswith("mailto:"):
            address = unquote(href[7:].split("?")[0]).strip()
            if re.fullmatch(r"[^@\s,;]+@[^@\s,;]+", address) and address not in a.get_text():
                a.append(" " + address)
    return doc.get_text(" ", strip=True)[:85000]


def description_text(text, rich):
    # A plaintext version often loses an address behind a "send CV" mailto link.
    if rich and "mailto:" in rich.lower():
        return plain(rich)
    return text or plain(rich)


def parse_date(v):
    if v:
        try:
            return datetime.fromisoformat(str(v)).date()
        except ValueError:
            try:
                return parsedate_to_datetime(v).date()
            except Exception:
                return None


gate = threading.Lock()
last_request = {}


def fetch(url, params=None):
    host = urlsplit(url).hostname
    for i in range(3):
        with gate:
            time.sleep(max(0, last_request.get(host, 0) + 1 - time.monotonic()))
            last_request[host] = time.monotonic()
        try:
            with httpx.stream(
                "GET",
                url,
                params=params,
                timeout=18,
                follow_redirects=False,
                headers={"User-Agent": "ApplyPilot/1.0 (personal job reader)"},
            ) as r:
                if r.status_code in (429, 500, 502, 503, 504) and i < 2:
                    delay = int(r.headers.get("retry-after", 2**i))
                    if delay > 30:
                        r.raise_for_status()
                    time.sleep(delay)
                    continue
                r.raise_for_status()
                body = bytearray()
                for chunk in r.iter_bytes():
                    body.extend(chunk)
                    if len(body) > 25_000_000:
                        raise ValueError("Board too large")
                return bytes(body)
        except httpx.TransportError:
            if i == 2:
                raise
            time.sleep(2**i)


def feed_rows(raw):
    root = XML.fromstring(raw)
    for el in root.iter():
        el.tag = el.tag.split("}")[-1]
    for item in root.findall(".//item") + root.findall(".//entry"):

        def get(key, item=item):
            return item.findtext(key) or ""

        link = item.find("link")
        url = get("link") or (link.get("href") if link is not None else "")
        yield dict(
            title=get("title"),
            url=url or "",
            external_id=get("guid") or get("id") or url,
            description=plain(get("description") or get("summary") or get("content")),
            posted=parse_date(get("pubDate") or get("published")),
            location=get("location"),
        )


def remote_search():
    """Read a bounded, rolling sample. Never send profile fields to a search service."""
    import json

    today = now()
    topics = ("python", "data", "machine learning", "backend", "frontend", "cloud")
    offset = (today.toordinal() * 2 + int(today.hour >= 12)) % len(topics)
    queries = [
        *[{"employment_type": "Intern", "page": page} for page in (1, 2, 3)],
        *[
            {"seniority": "Entry-level", "q": q, "page": 1}
            for q in ("software", "developer", topics[offset])
        ],
    ]
    seen = set()
    for query in queries:
        result = json.loads(
            fetch(
                "https://himalayas.app/jobs/api/search",
                {**query, "country": "IN", "sort": "recent"},
            )
        )
        for x in result["jobs"]:
            guid = x["guid"]
            if guid in seen:
                continue
            seen.add(guid)
            if not re.search(
                r"\b(?:software|developer|programmer|front[ -]?end|back[ -]?end|full[ -]?stack|machine learning|ai|ml|devops|cloud|qa|sde|python|web|data (?:sci\w+|analyst|engineer\w*|analytics)|engineering intern)\b",
                x["title"],
                re.I,
            ):
                continue
            expiry = x.get("expiryDate")
            if expiry and expiry <= today.timestamp():
                continue
            places = x.get("locationRestrictions") or []
            if places and not any(country.lower() in ("india", "in") for country in places):
                continue
            salary = x.get("minSalary")
            period = x.get("salaryPeriod") or "annual"
            yield dict(
                external_id=guid,
                url=x["applicationLink"],
                company=x["companyName"],
                title=x["title"],
                description=plain(x.get("description") or x.get("excerpt")),
                employment=x.get("employmentType") or "",
                arrangement="Remote",
                location="India" if places else "Worldwide",
                compensation=f"{x.get('currency') or ''} {salary} {period}" if salary else "",
                deadline=datetime.fromtimestamp(expiry, UTC).astimezone(today.tzinfo).date()
                if expiry
                else None,
                # pubDate is the provider's last update, not the original posting date.
            )


def hiring_thread():
    """Read only top-level employer postings in the latest monthly Who is hiring thread."""
    import json

    base = "https://hn.algolia.com/api/v1/"
    hits = json.loads(fetch(base + "search_by_date", {"tags": "story,author_whoishiring"}))[
        "hits"
    ]
    thread = next((x for x in hits if x["title"].startswith("Ask HN: Who is hiring?")), None)
    if not thread or not str(thread["objectID"]).isdecimal():
        raise ValueError("No hiring thread available")
    story = json.loads(fetch(base + "items/" + str(thread["objectID"])))
    if story.get("author") != "whoishiring" or not story.get("children"):
        raise ValueError("Incomplete hiring thread")
    for post in story["children"]:
        raw = post.get("text") or ""
        if not raw or post.get("type") != "comment" or not post.get("author"):
            continue
        heading = plain(re.split(r"<p\b|<br\b", raw, flags=re.I)[0]).splitlines()
        description = plain(raw)
        if not heading or re.search(
            r"applications? (?:are )?closed|no longer (?:hiring|accepting)|position (?:is )?filled|seeking work",
            description,
            re.I,
        ):
            continue
        header = heading[0]
        columns = [x.strip() for x in header.split("|")]
        company = re.split(r"\s+[\[(]?\s*https?://", columns[0])[0].strip()
        title = next(
            (
                x
                for x in columns[1:]
                if re.search(
                    r"\b(?:engineers?|engineering|developers?|data (?:analyst|scientist)|interns?|internships?|sde|full[ -]?stack|backend|frontend|software)\b",
                    x,
                    re.I,
                )
                and not x.startswith("http")
            ),
            "",
        )
        if (
            not title
            or not company
            or len(company) > 160
            or len(title) > 300
            or "@" in title + company
        ):
            continue
        india = re.search(INDIA, header, re.I)
        remote = re.search(r"\bremote\b", header, re.I)
        if not india and (
            not remote
            or re.search(
                r"\b(?:onsite|hybrid|in person|usa?|canada|uk|eu|europe|latam|australia|germany|only)\b",
                header,
                re.I,
            )
        ):
            continue
        location = india[0] if india else "Remote"
        if (
            remote
            and not india
            and re.search(r"\b(?:worldwide|global|anywhere)\b", header, re.I)
        ):
            location = "Worldwide"
        yield dict(
            company=company,
            title=title,
            location=location,
            description=description,
            arrangement="Remote"
            if remote and not re.search(r"hybrid|onsite", header, re.I)
            else "",
            posted=parse_date(post.get("created_at")),
            external_id=str(post["id"]),
            url=f"https://news.ycombinator.com/item?id={post['id']}",
        )


def rows(b):
    import json

    if b.kind == "HN Hiring":
        yield from hiring_thread()
    elif b.kind == "Himalayas":
        yield from remote_search()
    elif b.kind == "RSS":
        url = urlsplit(b.token)
        if (
            url.scheme != "https"
            or url.port not in (443, None)
            or not all(
                ipaddress.ip_address(a[4][0]).is_global
                for a in socket.getaddrinfo(url.hostname, 443)
            )
        ):
            raise ValueError("Use a public HTTPS feed")
        yield from feed_rows(fetch(b.token))
    elif b.kind == "Greenhouse":
        payload = json.loads(
            fetch(
                f"https://boards-api.greenhouse.io/v1/boards/{b.token}/jobs",
                {"content": "true"},
            )
        )
        for x in payload["jobs"]:
            yield dict(
                title=x["title"],
                external_id=str(x["id"]),
                url=x["absolute_url"],
                description=plain(x.get("content")),
                location=(x.get("location") or {}).get("name") or "",
                posted=parse_date(x.get("first_published")),
            )
    elif b.kind == "Ashby":
        payload = json.loads(
            fetch(
                f"https://api.ashbyhq.com/posting-api/job-board/{b.token}",
                {"includeCompensation": "true"},
            )
        )
        for x in payload["jobs"]:
            if not x.get("isListed", True):
                continue
            url = x.get("applyUrl") or x["jobUrl"]
            yield dict(
                title=x["title"],
                url=url,
                external_id=x.get("id") or x["jobUrl"].rstrip("/").split("/")[-1],
                location=x.get("location") or "",
                employment=x.get("employmentType") or "",
                description=description_text(
                    x.get("descriptionPlain"), x.get("descriptionHtml")
                ),
                arrangement=x.get("workplaceType") or ("Remote" if x.get("isRemote") else ""),
                posted=parse_date(x.get("publishedAt")),
                compensation=(x.get("compensation") or {}).get("compensationTierSummary")
                or "",
            )
    else:
        for skip in range(0, 5000, 100):
            batch = json.loads(
                fetch(
                    f"https://api.lever.co/v0/postings/{b.token}",
                    {"mode": "json", "limit": 100, "skip": skip},
                )
            )
            if not isinstance(batch, list):
                raise ValueError("Unexpected response")
            for x in batch:
                categories = x.get("categories", {})
                salary = x.get("salaryRange") or {}
                pay = " ".join(
                    str(salary.get(k, "")) for k in ["currency", "min", "interval"]
                ).strip()
                desc = [
                    description_text(x.get("descriptionPlain"), x.get("description")),
                    *[plain(v.get("content")) for v in x.get("lists", [])],
                    description_text(x.get("additionalPlain"), x.get("additional")),
                ]
                mode = x.get("workplaceType", "").replace("-", "").title()
                yield dict(
                    title=x["text"],
                    url=x.get("applyUrl") or x["hostedUrl"],
                    external_id=str(x["id"]),
                    location=categories.get("location") or "",
                    employment=categories.get("commitment") or "",
                    description="\n".join(filter(None, desc)),
                    arrangement=mode if mode in ["Remote", "Hybrid", "Onsite"] else "",
                    compensation=pay,
                )
            if len(batch) < 100:
                break
        else:
            raise ValueError("Board pagination limit reached")


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def link_key(url):
    if not url:
        return None
    if item := posting(url):
        url = item[1]
    parts = urlsplit(url)
    host = parts.netloc.lower()
    path = parts.path.rstrip("/")
    if host in (
        "jobs.ashbyhq.com",
        "jobs.lever.co",
        "job-boards.greenhouse.io",
        "boards.greenhouse.io",
    ):
        # The public detail and application pages share one posting ID.
        if host == "boards.greenhouse.io":
            host = "job-boards.greenhouse.io"
        return digest(host + path.removesuffix("/application").removesuffix("/apply") + "?")
    q = sorted(
        (k, v)
        for k, v in parse_qsl(parts.query)
        if not k.lower().startswith("utm_")
        and k.lower() not in ("ref", "source", "gh_src", "lever-source")
    )
    return digest(
        parts.netloc.lower()
        + parts.path.rstrip("/").removesuffix("/apply")
        + "?"
        + urlencode(q)
    )


def upsert(s, d, b=None, source="Manual"):
    if not b and (item := posting(d.url)):
        source, url = item
        d = d.model_copy(update={"url": url})
    d = extract(d)
    key = link_key(d.url)
    fp = digest(re.sub(r"[\W_]+", " ", f"{d.company}|{d.title}|{d.location}".lower()).strip())
    old = (
        s.scalar(
            select(Listing).where(
                Listing.board_id == b.id, Listing.external_id == d.external_id
            )
        )
        if b
        else None
    )
    j = (
        s.get(Job, old.job_id)
        if old
        else s.scalar(select(Job).where(Job.link_key == key))
        if key
        else None
    )
    if not j and not old and key:
        # Backfill equivalence for links stored before ATS URL normalization.
        for other in s.scalars(select(Job).where(Job.fingerprint == fp)):
            if link_key(other.data["url"]) == key:
                j = other
                break
    if not j:
        for other in s.scalars(select(Job).where(Job.fingerprint == fp)):
            if (
                not key
                or not other.link_key
                or (
                    d.description
                    and d.description == other.data["description"]
                    and other.data["source"] != (b.kind if b else source)
                )
            ):
                j = other
                break
    new = j is None
    data = {**d.model_dump(mode="json"), "source": b.kind if b else source}
    if old and b.kind == "Greenhouse":
        data["required"] = j.data.get("required", [])
    if new:
        company = s.scalar(
            select(Company).where(func.lower(Company.name) == d.company.lower())
        )
        if not company:
            company = Company(name=d.company)
            s.add(company)
        j = Job(title=d.title, company=company, data=data, fingerprint=fp, link_key=key)
        s.add(j)
        s.flush()
        a = Application(job_id=j.id)
        s.add(a)
        s.flush()
        s.add(History(application_id=a.id, status="Discovered", note=data["source"]))
    elif (
        old
        or b
        and j.data["source"] in ("CSV", "Manual")
        or (not j.link_key and key and j.data["source"] in ("CSV", "Manual"))
    ) and data != j.data:
        j.data, j.link_key, j.title, j.fingerprint, j.updated = (
            data,
            key,
            d.title,
            fp,
            stamp(),
        )
        a = s.scalar(select(Application).where(Application.job_id == j.id))
        a.approval = ""
        if not a.submitted and a.resume_id and a.status != "Withdrawn":
            a.status = "Needs Review"
            s.add(History(application_id=a.id, status=a.status, note="Listing changed"))
        invalidate(s, j)
    if b:
        if not old:
            s.add(Listing(board_id=b.id, external_id=d.external_id, job_id=j.id))
        else:
            old.active = True
        if j.closed:
            j.closed = False
            invalidate(s, j)
    return j.id, new


def invalidate(s, j):
    m = s.scalar(select(Match).where(Match.job_id == j.id))
    if m:
        m.day = ""


def sync(s, b):
    added = 0
    try:
        items = [JobInput(**{"company": b.company, **item}) for item in rows(b)]
        ids = {d.external_id for d in items}
        if None in ids or "" in ids or len(items) != len(ids):
            raise ValueError("Invalid board identifiers")
        with s.begin_nested():
            for d in items:
                added += int(upsert(s, d, b)[1])
            if b.kind not in ("RSS", "Himalayas"):
                for listing in s.scalars(
                    select(Listing).where(Listing.board_id == b.id, Listing.active.is_(True))
                ).all():
                    if listing.external_id in ids:
                        continue
                    listing.active = False
                    if not s.scalar(
                        select(Listing.id).where(
                            Listing.job_id == listing.job_id, Listing.active.is_(True)
                        )
                    ):
                        job = s.get(Job, listing.job_id)
                        job.closed = True
                        invalidate(s, job)
            rescore(s, False)
        label = "found" if b.kind == "Himalayas" else "active"
        b.health = f"{len(items)} {label} · {added} new"
        record(s, "Board synced", f"{b.company} · {b.health}")
        ok = True
    except Exception as e:
        code = (
            str(e.response.status_code)
            if isinstance(e, httpx.HTTPStatusError)
            else type(e).__name__
        )
        b.health = f"Error · {code}"
        record(s, "Discovery failed", f"{b.company} · {b.health}", "error")
        ok = False
    b.checked = stamp()
    return ok


def greenhouse_questions(s, job):
    import json

    from .db import Board

    row = s.execute(
        select(Board, Listing)
        .join(Listing)
        .where(Listing.job_id == job.id, Listing.active.is_(True), Board.kind == "Greenhouse")
    ).first()
    if not row or not row[1].external_id.isdecimal():
        raise ValueError("A current Greenhouse posting is required")
    try:
        payload = json.loads(
            fetch(
                f"https://boards-api.greenhouse.io/v1/boards/{row[0].token}/jobs/{row[1].external_id}",
                {"questions": "true"},
            )
        )
        questions = []
        for q in payload["questions"] + payload.get("location_questions", []):
            if not q.get("required"):
                continue
            names = {f["name"] for f in q["fields"]}
            if names.intersection(
                {"resume", "resume_text", "email", "cover_letter", "cover_letter_text"}
            ):
                continue
            questions.append(plain(q["label"]))
        if any(
            any(
                value is True for key, value in consent.items() if key.startswith("requires_")
            )
            for consent in payload.get("data_compliance", [])
        ):
            questions.append("Review data consent on the employer website")
    except Exception:
        raise ValueError(
            "Question metadata unavailable. Check the original listing."
        ) from None
    data = {**job.data, "required": list(dict.fromkeys(questions))}
    if data != job.data:
        job.data = data
        app = s.scalar(select(Application).filter_by(job_id=job.id))
        app.approval = ""
        if app.resume_id and not app.submitted and app.status not in ("Expired", "Withdrawn"):
            from .materials import change

            change(
                s, app, "Needs Review", "Required questions changed. Regenerate materials."
            )
    record(s, "Form checked", f"Greenhouse job {job.id}")
    return {
        "message": f"{len(questions)} additional required fields. Confirm on the original form."
    }


def resolve_link(s, link, company):
    from .db import Board
    from .schemas import Source

    parsed = urlsplit(link)
    hosts = {
        "job-boards.greenhouse.io": "Greenhouse",
        "boards.greenhouse.io": "Greenhouse",
        "jobs.lever.co": "Lever",
        "jobs.ashbyhq.com": "Ashby",
    }
    kind = hosts.get(parsed.hostname)
    parts = parsed.path.strip("/").split("/")
    if parsed.scheme != "https" or not kind or len(parts) < 2:
        raise ValueError(
            "Use a public Greenhouse, Lever or Ashby posting link or paste the description manually"
        )
    slug = parts[0]
    key = (
        parts[2]
        if kind == "Greenhouse" and len(parts) >= 3 and parts[1] == "jobs"
        else parts[1]
    )
    src = Source(kind=kind, token=slug, company=company)
    existing = s.scalar(select(Board).filter_by(kind=kind, token=slug))
    board = existing or Board(**src.model_dump(), enabled=False)
    try:
        item = next((v for v in rows(board) if v["external_id"] == key), None)
    except Exception:
        raise ValueError(
            "Could not read the public board. Check the URL and try again."
        ) from None
    if not item:
        raise ValueError("Listing not found on this board")
    if not existing:
        s.add(board)
        s.flush()
    job_id, new = upsert(s, JobInput(**item, company=board.company), board)
    rescore(s, False)
    record(s, "Posting link imported", kind)
    return {"id": job_id, "message": "Job imported" if new else "Already tracked"}


def csv_import(s, raw):
    reader = csv.DictReader(io.StringIO(raw.decode("utf-8-sig")))
    count = 0
    if not {"title", "company"} <= set(reader.fieldnames or []):
        raise ValueError("CSV needs title and company columns")
    for n, row in enumerate(reader, 2):
        if n > 1001:
            raise ValueError("Use at most 1000 jobs per import")
        if None in row:
            raise ValueError(
                f"Extra CSV fields in row {n}. Quote values that contain commas."
            )
        values = {k: v for k, v in row.items() if v}
        for k in ["skills", "graduation", "required"]:
            if k in values:
                values[k] = [v.strip() for v in values[k].split("|")]
        try:
            d = JobInput(**values)
        except ValueError:
            raise ValueError(f"Check CSV row {n} and column names") from None
        count += int(upsert(s, d, source="CSV")[1])
    rescore(s, False)
    record(s, "CSV imported", f"{count} new jobs")
    return count
