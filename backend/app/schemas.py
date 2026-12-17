import re
from datetime import date
from typing import Literal
from zoneinfo import ZoneInfo

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    HttpUrl,
    field_validator,
    model_validator,
)

STATES = [
    "Discovered",
    "Shortlisted",
    "Preparing",
    "Ready to Apply",
    "Needs Review",
    "Applied",
    "Assessment",
    "Interview Scheduled",
    "Interview Completed",
    "Rejected",
    "Offer Received",
    "Accepted",
    "Withdrawn",
    "Expired",
]
WEIGHTS = {
    "skills": 30,
    "projects": 20,
    "experience": 15,
    "semantic": 15,
    "location": 10,
    "compensation": 5,
    "freshness": 5,
}
SCHEDULE = {
    "discover": "08:00",
    "shortlist": "09:00",
    "prepare": "10:00",
    "refresh": "14:00",
    "queue": "18:00",
    "report": "21:00",
}
ROLES = "Generative AI Engineer,AI Engineer,AI/ML Intern,Machine Learning Engineer,Python Developer,Backend Developer,Software Development Engineer,Software Engineer Intern,Full Stack Developer,Data Engineer,Cloud Data Engineer,Data Analyst,Graduate Engineer Trainee,Associate Software Engineer,Frontend Developer,Engineering Intern".split(
    ","
)


class Model(BaseModel):
    model_config = ConfigDict(
        extra="forbid", str_strip_whitespace=True, str_max_length=100000
    )


class PacketApproval(Model):
    preview_hash: str = Field(pattern="^[a-f0-9]{64}$")


class Preferences(Model):
    roles: list[str] = ROLES
    locations: list[str] = ["India"]
    remote_worldwide: bool = True
    modes: list[Literal["Remote", "Hybrid", "Onsite"]] = ["Remote", "Hybrid", "Onsite"]
    salary: int = Field(400000, ge=0)
    stipend: int = Field(10000, ge=0)
    max_experience: float = Field(1, ge=0, le=60)
    exclude_unpaid: bool = True
    limit: int = Field(100, ge=1, le=100)
    threshold: int = Field(80, ge=0, le=100)
    weights: dict[str, int] = WEIGHTS
    mode: Literal["Manual", "Assisted", "Automatic"] = "Assisted"
    enabled: bool = False
    email_reports: bool = False
    gmail_alert_links: bool = False
    recover_reports: bool = False
    zone: str = "Asia/Kolkata"
    schedule: dict[str, str] = SCHEDULE

    @model_validator(mode="after")
    def validate_config(self):
        if (
            self.weights.keys() != WEIGHTS.keys()
            or sum(self.weights.values()) != 100
            or min(self.weights.values()) < 0
        ):
            raise ValueError("Scoring weights must be nonnegative and total 100")
        if self.schedule.keys() != SCHEDULE.keys() or not all(
            re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", v) for v in self.schedule.values()
        ):
            raise ValueError("Enter all six times as HH:MM")
        try:
            ZoneInfo(self.zone)
        except Exception:
            raise ValueError("Invalid IANA time zone") from None
        return self


class Profile(Model):
    name: str = ""
    phone: str = ""
    email: str = ""
    location: str = ""
    graduation: int | None = Field(None, ge=1950, le=2100)
    years: float | None = Field(None, ge=0, le=80)
    education: list[str] = []
    skills: list[str] = []
    languages: list[str] = []
    frameworks: list[str] = []
    experience: list[str] = []
    internships: list[str] = []
    projects: list[str] = []
    certifications: list[str] = []
    achievements: list[str] = []
    coursework: list[str] = []
    verified: bool = False

    @field_validator("email")
    @classmethod
    def valid_email(cls, v):
        if v and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", v):
            raise ValueError("Check email")
        return v


def valid_link(v):
    if v:
        link = HttpUrl(v)
        if link.username or link.password:
            raise ValueError("Credentials in links are unsupported")
    return v


class JobInput(Model):
    title: str = Field(min_length=1, max_length=350)
    company: str = Field(min_length=1, max_length=250)
    description: str = ""
    location: str = ""
    employment: str = ""
    arrangement: str = ""
    skills: list[str] = []
    experience: float | None = Field(None, ge=0, le=80)
    graduation: list[int] = []
    compensation: str = ""
    amount: int | None = Field(None, ge=0)
    deadline: date | None = None
    posted: date | None = None
    url: str = Field("", max_length=2048)
    external_id: str = Field("", max_length=500)
    required: list[str] = []
    _link = field_validator("url")(valid_link)


class Source(Model):
    kind: Literal["Greenhouse", "Lever", "Ashby", "RSS", "Himalayas", "HN Hiring"]
    token: str = Field(min_length=1, max_length=1000)
    company: str = Field(min_length=1, max_length=200)

    @model_validator(mode="after")
    def check(self):
        if self.kind == "RSS":
            valid_link(self.token)
            if not self.token.startswith("https://"):
                raise ValueError("Use HTTPS feeds")
        elif self.kind == "HN Hiring":
            if self.token != "whoishiring":
                raise ValueError("Use the public monthly hiring thread")
            self.company = "Who is hiring?"
        elif self.kind == "Himalayas":
            if self.token != "IN":
                raise ValueError("Use IN for the India and worldwide search")
            self.company = "India and worldwide"
        elif not re.fullmatch("[a-zA-Z0-9_-]+", self.token):
            raise ValueError("Use a board slug")
        return self
