import base64
from types import SimpleNamespace

import httpx
import pytest
from app import integrations
from app.alerts import alert_links
from app.db import HOME, Session

ALERT = b"""Subject: Job alert
Content-Type: text/html; charset=utf-8

<a href="https://www.linkedin.com/comm/jobs/view/1234567890?trackingId=secret">Developer</a>
<a href="https://in.linkedin.com/jobs/view/developer-at-example-1234567890/">Same</a>
<a href="https://in.indeed.com/rc/clk?jk=0123456789abcdef&amp;from=email">Python</a>
<a href="https://www.naukri.com/job-listings-python-dev-123456789012?src=a">Intern</a>
<a href="https://www.linkedin.com.evil.invalid/jobs/view/987654321">Fake</a>
"""


def test_review_before_import(client, job):
    for _ in range(2):
        assert client.post("/api/inbox", files={"file": ("jobs.eml", ALERT)}).is_success
    state = client.get("/api/state").json()
    assert state["jobs"] == []
    [notice] = state["notifications"]
    assert [v["source"] for v in notice["links"]] == ["LinkedIn", "Indeed", "Naukri"]
    assert notice["links"][0]["label"] == "Developer"
    for link in notice["links"]:
        assert "secret" not in link["url"]
        assert client.post(
            "/api/jobs", json={**job, "url": link["url"], "title": link["source"]}
        ).is_success
    client.post(
        "/api/jobs",
        json={**job, "url": "https://www.linkedin.com/jobs/view/dev-1234567890?ref=abc"},
    )
    jobs = client.get("/api/state").json()["jobs"]
    assert len(jobs) == 3
    assert {j["source"] for j in jobs} == {"LinkedIn", "Indeed", "Naukri"}


def test_plain_alert_boundaries():
    assert not alert_links("https://www.linkedin.com@fake.invalid/jobs/view/123456789")
    assert not alert_links("https://www.indeed.com/viewjob?jk=x")
    assert not alert_links("http://www.linkedin.com/jobs/view/123456789")
    assert not alert_links("https://[bad.link/jobs/view/123456789")
    assert (
        len(
            alert_links(
                " ".join(f"https://linkedin.com/jobs/view/{100000 + i}" for i in range(40))
            )
        )
        == 25
    )


@pytest.mark.parametrize("opt_in", [False, True])
def test_inbox_alert_permission(client, monkeypatch, opt_in):
    credentials = pytest.importorskip("google.oauth2.credentials")
    (HOME / "data/gmail-token.json").write_text("{}")
    monkeypatch.setenv("GMAIL_ENABLED", "true")
    monkeypatch.setattr(
        credentials.Credentials,
        "from_authorized_user_file",
        lambda *a: SimpleNamespace(valid=True, token="test-only"),
    )
    client.put("/api/preferences", json={"gmail_alert_links": opt_in})
    reads = []

    def get(self, url, params):
        if url.endswith("messages"):
            result = {"messages": [{"id": "one"}]}
        elif params["format"] == "metadata":
            result = {
                "payload": {"headers": [{"name": "Subject", "value": "Job alert"}]},
                "snippet": "Preview",
                "sizeEstimate": len(ALERT),
            }
        else:
            reads.append(url)
            result = {"raw": base64.urlsafe_b64encode(ALERT).decode()}
        return httpx.Response(
            200, json=result, request=httpx.Request("GET", "https://example.invalid")
        )

    monkeypatch.setattr(httpx.Client, "get", get)
    with Session.begin() as s:
        assert integrations.inbox(s) == 1
    [notice] = client.get("/api/state").json()["notifications"]
    assert notice["details"] == "Preview"
    assert bool(notice["links"]) == bool(reads) == opt_in
