from datetime import date, timedelta

import pytest


@pytest.mark.parametrize("action,days", [("clear", 0), ("tomorrow", 1), ("week", 7)])
def test_reminder_actions(candidate, job, action, days):
    assert candidate.post("/api/jobs", json=job).is_success

    def state():
        return candidate.get("/api/state").json()

    initial = state()
    today = date.fromisoformat(initial["today"])
    key = initial["jobs"][0]["application"]["id"]
    path = f"/api/applications/{key}"
    due = (today - timedelta(days=30)).isoformat()
    tracking = dict(status="Needs Review", notes="Keep this note", follow_up=due)
    assert candidate.put(path, json=tracking).is_success
    before = state()["jobs"][0]["application"]
    payload = dict(due=due, action=action)
    assert candidate.post(path + "/reminder", json=payload).is_success
    assert candidate.post(path + "/reminder", json=payload).status_code == 409
    expected = (today + timedelta(days=days)).isoformat() if days else ""
    assert state()["jobs"][0]["application"] == {**before, "follow_up": expected}
    history = candidate.get(path + "/history").json()
    assert due in history[0]["note"]
    assert sum("Reminder" in event["note"] for event in history) == 1


def test_future_reminder_and_invalid_action(client, job):
    assert client.post("/api/jobs", json=job).is_success
    state = client.get("/api/state").json()
    key = state["jobs"][0]["application"]["id"]
    path = f"/api/applications/{key}"
    due = (date.fromisoformat(state["today"]) + timedelta(days=2)).isoformat()
    assert client.put(path, json=dict(status="Discovered", follow_up=due)).is_success
    assert (
        client.post(path + "/reminder", json=dict(due=due, action="clear")).status_code == 409
    )
    assert client.post(path + "/reminder", json=dict(due=due, action="send")).is_client_error
    assert client.get("/api/state").json()["jobs"][0]["application"]["follow_up"] == due
