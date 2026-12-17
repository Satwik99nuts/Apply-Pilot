import re
from datetime import date

from sqlalchemy import select

from .db import Application, History, Job, Match, now
from .profile import current, normalize, prefs, skills
from .schemas import JobInput
from .similarity import cosine, terms

INDIA = r"\b(india|bengaluru|bangalore|hyderabad|chennai|pune|noida|gurugram|gurgaon|delhi|mumbai|kolkata|ahmedabad|kochi|jaipur|chandigarh|indore|coimbatore|thiruvananthapuram)\b"


def extract(d):
    text = d.title + "\n" + d.description
    if d.arrangement:
        mode = re.sub("[ -]", "", d.arrangement).lower()
        d.arrangement = {
            "onsite": "Onsite",
            "remote": "Remote",
            "hybrid": "Hybrid",
            "inperson": "Onsite",
        }.get(mode, "")
    # A board may describe hours as FullTime even when the role is an internship.
    if re.search(r"\bintern(?:ship)?\b", d.title, re.I):
        d.employment = "Internship"
    else:
        d.employment = {"fulltime": "Full-time", "parttime": "Part-time"}.get(
            d.employment.lower(), d.employment
        )
    d.skills = list(
        {
            normalize(k).casefold(): normalize(k)
            for k in [*d.skills, *skills(text)]
            if k.strip()
        }.values()
    )
    if not d.employment:
        m = re.search(
            r"\b(intern(?:ship)?|full[ -]time|part[ -]time|contract|trainee)\b",
            text,
            re.I,
        )
        if m:
            d.employment = m[1].title()
    if not d.arrangement:
        m = re.search(r"\b(hybrid|remote|on[ -]?site)\b", d.location + " " + text, re.I)
        if m:
            d.arrangement = re.sub("[ -]", "", m[0]).title()
    if d.experience is None:
        m = re.search(
            r"\b(\d{1,2}(?:\.\d)?)\s*(?:\+|(?:to|[-–])\s*\d+\+?)?\s*(?:years?|yrs?)\b(?:\s+of)?(?:\s+\w+){0,3}\s+experience|\b(\d{1,2})\s*[-–]\s*\d+\s*(?:years?|yrs?)\b|experience\s*[:\-]\s*(\d+)|\b(\d{1,2})\s*\+\s*(?:years?|yrs?)\b\s+(?:of|in|building|developing|working|managing|designing|writing|using|supporting|with)\b",
            text,
            re.I,
        )
        if not m:
            # A standalone requirement, e.g. "3+ years, strong Python", can omit
            # the noun "experience". Avoid company ages and product milestones.
            m = re.search(
                r"(?:^|[.:;\n•])\s*(?:minimum\s+|at least\s+)?(\d{1,2})\s*\+\s*(?:years?|yrs?)\b(?=\s*[,;:])",
                text,
                re.I,
            )
        if m:
            d.experience = float(next(x for x in m.groups() if x))
        elif re.search(
            r"\bfreshers?\b(?!\s+(?:roles?|salaries|compensation))|no experience required",
            text,
            re.I,
        ):
            d.experience = 0
    if not d.graduation:
        years = []
        for line in re.split(r"[.\n;]", text):
            if re.search(r"batch|graduat\w*|pass(?:ed)?[ -]?out|class of", line, re.I):
                if re.search(
                    r"or (?:earlier|later|before|after)|on or (?:before|after)|before 20|after 20",
                    line,
                    re.I,
                ):
                    continue
                years += re.findall(r"\b20[2-4]\d\b", line)
                for first, last in re.findall(
                    r"\b(20[2-4]\d)\s*(?:[-–]|to)\s*(20[2-4]\d)\b", line
                ):
                    years.extend(map(str, range(int(first), int(last) + 1)))
        d.graduation = sorted(set(map(int, years)))
    if not d.deadline:
        m = re.search(
            r"(?:deadline|apply by|last date)\s*:?\s*(20\d\d-\d\d-\d\d)", text, re.I
        )
        if m:
            try:
                d.deadline = date.fromisoformat(m[1])
            except ValueError:
                pass
    money = d.compensation or text
    interval = re.search(
        r"(?:(?:₹|INR|Rs\.?)\s*)?(\d[\d,]*(?:\.\d+)?)\s*[-–]\s*(?:(?:₹|INR|Rs\.?)\s*)?(\d[\d,]*(?:\.\d+)?)\s*(LPA|/month|per month|per annum|/year)\b",
        money,
        re.I,
    )
    if interval and (
        "lpa" in interval[0].lower() or re.search(r"₹|INR|Rs\.", interval[0], re.I)
    ):
        d.compensation = interval[0]
        money = "INR " + interval[1] + " " + interval[3]
    amount = re.search(
        r"(?:₹|INR|Rs\.?)\s*([\d,]+(?:\.\d+)?)\s*(k|lpa|lakh[s]?)?\s*(?:/|per |a )?(month(?:ly)?|mo\b|annum|year(?:ly)?)?|\b(\d+(?:\.\d+)?)\s*(LPA)\b",
        money,
        re.I,
    )
    if (
        internship(d)
        and re.search(r"\bunpaid\b|no stipend", money, re.I)
        and not re.search(r"not unpaid|unpaid leave", money, re.I)
    ):
        d.compensation = "Unpaid"
        d.amount = 0
    elif amount:
        d.compensation = d.compensation or amount[0].strip()
        scale = (amount[2] or amount[5] or "").lower()
        period = (amount[3] or "").lower()
        if d.amount is None and (period or scale == "lpa"):
            value = float((amount[1] or amount[4]).replace(",", "")) * (
                {"k": 1000, "lakh": 100000, "lakhs": 100000, "lpa": 100000}.get(scale, 1)
            )
            monthly = period.startswith("mo")
            if internship(d) != monthly:
                value = value / 12 if internship(d) else value * 12
            d.amount = round(value)
    return d


def internship(d):
    return bool(re.search(r"\bintern(?:ship)?\b", d.employment + " " + d.title, re.I))


def assess(d, p, c, closed=False, today=None):
    today = today or now().date()
    reject = []
    review = []
    unknown = []
    reasons = []
    text = (d.title + " " + d.description).lower()
    if closed or d.deadline and d.deadline < today:
        reject.append("Listing expired or removed")
    if not p.verified:
        review.append("Verify your candidate profile")
    if d.graduation:
        if not p.graduation:
            review.append("Confirm graduation year")
        elif p.graduation not in d.graduation:
            reject.append("Graduation year outside stated batches")
        else:
            reasons.append("Graduation batch matches")
    else:
        unknown.append("Graduation restrictions")
        if re.search(
            r"(?:graduat\w*|batch|class of).{0,60}20\d\d|20\d\d.{0,40}(?:graduat\w*|batch)",
            text,
        ):
            review.append("Check exact graduation window")
    if re.search(r"\b(?:employment|service|training) bond\b|\bbond (?:of|for|\d)", text):
        review.append("Check employment bond")
    if re.search(
        r"\b(cgpa|gpa|backlogs?|work authorization|visa sponsorship|security clearance)\b",
        text,
    ):
        review.append("Verify academic or work authorization requirements")
    if re.search(
        r"\b(?:b\.?\s?tech|bachelor|undergraduate|b\.e\.)\b", text
    ) and not re.search(
        r"b\.?\s?tech|bachelor|undergraduate|b\.e\.", " ".join(p.education), re.I
    ):
        review.append("Confirm undergraduate qualification")
    if re.search(
        r"(?:master'?s|ph\.?d|postgraduate|m\.?tech).{0,20}(?:mandatory|required|only)",
        text,
    ):
        review.append("Check advanced degree requirement")
    if d.experience is None:
        unknown.append("Experience minimum")
        if re.search(
            r"\b(?:extensive|substantial|seasoned)\b.{0,40}\bexperience\b|\bmentor (?:junior|\w+ i) engineers\b",
            text,
        ):
            review.append("Check required professional experience")
        if re.search(
            r"\b(senior|lead|staff|principal|director|manager|sr\.?)\b", d.title, re.I
        ):
            review.append("Check seniority")
    elif d.experience > c.max_experience:
        reject.append(f"Requires {d.experience:g} years of experience")
    elif d.experience == 0:
        reasons.append("No minimum experience")
    elif p.years is None:
        review.append("Confirm years of experience")
    elif p.years < d.experience:
        reject.append("Insufficient verified experience")
    else:
        reasons.append("Experience requirement met")
    intern = internship(d)
    minimum = c.stipend if intern else c.salary
    if d.amount is None:
        unknown.append("Comparable compensation")
        pay = "Unknown" if not d.compensation else "Check currency or pay period"
    elif intern and d.compensation == "Unpaid" and not c.exclude_unpaid:
        pay = "Unpaid allowed"
    elif d.amount < minimum or d.compensation == "Unpaid" and c.exclude_unpaid:
        pay = "Below preference"
        interval = re.search(
            r"\d\s*[-–]\s*(?:₹|INR)?\s*([\d,]+(?:\.\d+)?)\s*(LPA|/month|per month|per annum|/year)",
            d.compensation,
            re.I,
        )
        if interval:
            ceiling = float(interval[1].replace(",", "")) * (
                100000 if interval[2].lower() == "lpa" else 1
            )
            if intern != ("month" in interval[2].lower()):
                ceiling = ceiling / 12 if intern else ceiling * 12
            if ceiling >= minimum:
                pay = "Range crosses minimum"
                review.append("Check compensation range")
            else:
                reject.append(pay)
        else:
            reject.append(pay)
    else:
        pay = "Meets minimum"
        reasons.append(pay)
    loc = d.location.lower()
    remote = d.arrangement.lower() == "remote" or "remote" in loc
    allowed = any(
        (re.search(r"(?<!\w)" + re.escape(x.lower()) + r"(?!\w)", loc) and x.strip())
        or x.lower() == "india"
        and re.search(INDIA, loc)
        for x in c.locations
    )
    if (
        remote
        and c.remote_worldwide
        and re.search(r"\b(worldwide|anywhere|global|india)\b", loc)
    ):
        allowed = True
    if remote and re.search(
        r"(?:exclu(?:des?|ding)|except|not (?:in|available in))\s+india\b",
        loc + " " + text,
    ):
        reject.append("Remote role excludes India")
    elif not loc or loc == "remote":
        unknown.append("Location eligibility")
        review.append("Check India eligibility")
    elif not allowed and c.locations:
        if (
            remote
            and c.remote_worldwide
            and not re.search(r"\bonly\b|must (?:be|reside)", loc)
        ):
            review.append("Confirm remote hiring in India")
        else:
            reject.append("Outside target locations")
    else:
        reasons.append("Preferred location")
    if d.arrangement and d.arrangement not in c.modes:
        reject.append("Work mode excluded")
    if not d.arrangement:
        unknown.append("Work arrangement")
    if not d.posted:
        unknown.append("Posting date")
    if not d.description:
        review.append("Add a job description")
    title = terms(
        re.sub(
            r"\bsde\b",
            "software development engineer",
            re.sub(r"\bswe\b", "software engineer", d.title.lower()),
        ).replace("fullstack", "full stack")
    )
    generic = {
        "engineer",
        "engineering",
        "developer",
        "intern",
        "internship",
        "associate",
        "trainee",
        "graduate",
    }

    def relevant_role(role):
        words = terms(role)
        if not words:
            return False
        if words <= title:
            return True
        specific = words - generic
        if not specific or not specific <= title:
            return False
        if words & {"engineer", "engineering", "developer"}:
            return bool(
                title
                & {
                    "engineer",
                    "engineering",
                    "developer",
                    "programmer",
                    "intern",
                    "internship",
                }
            )
        return True

    if c.roles and not any(relevant_role(r) for r in c.roles):
        review.append("Check relevance to target roles")
    known = {normalize(k).lower() for k in p.skills + p.frameworks + p.languages}
    found = [k for k in d.skills if normalize(k).lower() in known]
    missing = [k for k in d.skills if k not in found]
    if not d.skills:
        unknown.append("Required skills")
    if found:
        reasons.append(f"{len(found)} matching skills")
    # Prioritize actual role requirements, before company boilerplate fills the model window.
    parts_text = re.split(
        r"(?im)^\s*(?:what you['’]ll (?:need|do)|required qualifications|requirements|responsibilities|what we['’]re looking for)\b",
        d.description,
        maxsplit=1,
    )
    jobtext = " ".join([d.title, *d.skills, parts_text[-1][:1200]])
    projects = (
        sorted([(cosine(k, jobtext), k) for k in p.projects], reverse=True)
        if p.verified
        else []
    )
    relevant = [k for v, k in projects if v >= 0.18 or set(skills(k)) & set(found)][:3]
    if relevant:
        reasons.append("Relevant project experience")
    age = max(0, (today - d.posted).days) if d.posted else None
    values = dict(
        skills=len(found) / max(1, len(d.skills)),
        projects=projects[0][0] if projects else 0,
        experience=1.0
        if d.experience == 0
        else 0.5
        if d.experience is None or p.years is None
        else float(p.years >= d.experience and d.experience <= c.max_experience),
        semantic=cosine(
            " ".join(
                [
                    *p.skills,
                    *p.languages,
                    *p.frameworks,
                    *relevant,
                    *p.experience,
                    *p.internships,
                    *p.coursework,
                ]
            ),
            jobtext,
        )
        if p.verified
        else 0,
        location=0.0
        if any("location" in v or "excludes India" in v or "Work mode" in v for v in reject)
        else 1.0
        if allowed or (loc and not c.locations)
        else 0.5,
        compensation=0.5
        if d.amount is None or pay == "Range crosses minimum"
        else float(d.amount >= minimum),
        freshness=max(0, 1 - age / 30) if age is not None else 0.5,
    )
    parts = {k: round(v * c.weights[k], 2) for k, v in values.items()}
    score = round(sum(parts.values())) if p.verified else None
    category = next(
        (
            label
            for cut, label in [
                (90, "Excellent match"),
                (80, "Strong match"),
                (70, "Good match"),
                (60, "Review"),
                (0, "Low priority"),
            ]
            if score is not None and score >= cut
        ),
        "Unscored",
    )
    return dict(
        score=score,
        category=category,
        matched=found,
        missing=missing,
        projects=relevant,
        eligibility="Ineligible" if reject else "Review" if review else "Eligible",
        reasons=reasons,
        reject=reject,
        review=review,
        unknown=unknown,
        pay=pay,
        parts=parts,
        confidence="Low"
        if len(unknown) >= 4 or not p.verified
        else "Medium"
        if review or unknown
        else "High",
    )


def rescore(s, force=True):
    p, c = current(s), prefs(s)
    day = now().date().isoformat()
    q = (
        select(Job, Match, Application)
        .join(Application, Application.job_id == Job.id)
        .outerjoin(Match, Match.job_id == Job.id)
    )
    if not force:
        q = q.where((Match.id.is_(None)) | (Match.day != day))
    for j, m, a in s.execute(q).all():
        data = JobInput(**{k: v for k, v in j.data.items() if k in JobInput.model_fields})
        result = assess(data, p, c, j.closed)
        if j.data["source"] == "HN Hiring" and result["eligibility"] != "Ineligible":
            result["review"].append(
                "Check the poster, role and location in the original hiring thread"
            )
            result["eligibility"] = "Review"
            result["confidence"] = "Low" if result["confidence"] == "Low" else "Medium"
        if not m:
            m = Match(job_id=j.id)
            s.add(m)
        m.result, m.score, m.day = result, result["score"], day
        expired = "Listing expired or removed" in result["reject"]
        if (
            expired
            and not a.submitted
            and a.status
            in [
                "Discovered",
                "Shortlisted",
                "Ready to Apply",
                "Preparing",
                "Needs Review",
            ]
        ) or (not expired and a.status == "Expired"):
            a.status = "Expired" if expired else "Discovered"
            a.approval = ""
            s.add(
                History(
                    application_id=a.id,
                    status=a.status,
                    note="Listing availability changed",
                )
            )
    s.flush()
