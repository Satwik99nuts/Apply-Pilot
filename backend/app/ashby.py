"""Employer-authorized basic application forms only."""

import json
import os
from uuid import UUID

import httpx

FIELDS = {
    "_systemfield_name": "String",
    "_systemfield_email": "Email",
    "_systemfield_resume": "File",
}


def approved_posting(key):
    try:
        return str(UUID(key)) == key == os.getenv("ASHBY_APPROVED_POSTING")
    except ValueError:
        return False


def request(endpoint, **kwargs):
    response = httpx.post(
        "https://api.ashbyhq.com/" + endpoint,
        auth=(os.environ["ASHBY_API_KEY"], ""),
        follow_redirects=False,
        timeout=20,
        **kwargs,
    )
    payload = response.json()
    if (
        response.status_code != 200
        or payload.get("success") is not True
        or payload.get("errors")
    ):
        raise ValueError("Unconfirmed Ashby response")
    return payload["results"]


def check_form(key):
    info = request(
        "jobPosting.info",
        json={"jobPostingId": key, "includeUnpublishedJobPostings": False},
    )
    if (
        info["id"] != key
        or info.get("isListed") is False
        or info.get("surveyFormDefinitions")
        or info.get("isPublished") is False
    ):
        raise ValueError("Posting unavailable or needs review")
    definition = info["applicationFormDefinition"]
    sections = definition.get("sections", [definition])
    fields = [item["field"] for section in sections for item in section["fields"]]
    if len(fields) != len(FIELDS) or {f["path"]: f["type"] for f in fields} != FIELDS:
        raise ValueError("Complete this form manually")


def submit(data, raw):
    fields = [
        {"path": "_systemfield_name", "value": data["form"]["name"]},
        {"path": "_systemfield_email", "value": data["form"]["email"]},
        {"path": "_systemfield_resume", "value": "resume_1"},
    ]
    result = request(
        "applicationForm.submit",
        data={
            "jobPostingId": data["external_id"],
            "allowSubmissionForUnpublishedJobPosting": "false",
            "applicationForm": json.dumps({"fieldSubmissions": fields}),
        },
        files={"resume_1": ("resume.pdf", raw, "application/pdf")},
    )
    if result["formMessages"].get("blocked") is not False or result.get("errors"):
        raise ValueError("Unconfirmed submission")
    receipt = UUID(result["submittedFormInstance"]["id"])
    if not receipt.int:
        raise ValueError("Missing receipt")
    return str(receipt)
