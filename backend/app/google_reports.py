"""Local desktop OAuth flow. The only delivery target is the Google account owner."""

import json
import os
import threading

import httpx
from fastapi import APIRouter, BackgroundTasks, UploadFile

from .db import HOME, Session, record
from .dependencies import DB
from .profile import current
from .reports import SCOPES, TOKEN

router = APIRouter(prefix="/api")
CLIENT = HOME / "data/gmail-client.json"
connecting = threading.Lock()
message = ""


def status():
    return {
        "desktop": os.getenv("DESKTOP_OAUTH", "true").lower() == "true",
        "has_client": CLIENT.is_file(),
        "waiting": connecting.locked(),
        "message": message,
    }


def desktop_client(raw):
    try:
        app = json.loads(raw)["installed"]
        identifier = app["client_id"]
        secret = app["client_secret"]
        if (
            not isinstance(identifier, str)
            or not identifier.endswith(".apps.googleusercontent.com")
            or not isinstance(secret, str)
            or not secret.strip()
        ):
            raise ValueError
    except (KeyError, TypeError, ValueError):
        raise ValueError(
            "Choose the Google Desktop OAuth client JSON, not a token or service account."
        ) from None
    return {
        "installed": {
            "client_id": identifier,
            "client_secret": secret,
            "auth_uri": "https://accounts.google.com/o/oauth2/v2/auth",
            "token_uri": "https://oauth2.googleapis.com/token",
            "redirect_uris": ["http://localhost"],
        }
    }


def authorize(config, expected):
    from google_auth_oauthlib.flow import InstalledAppFlow

    flow = InstalledAppFlow.from_client_config(
        config, SCOPES, autogenerate_code_verifier=True
    )
    credentials = flow.run_local_server(
        host="127.0.0.1",
        port=0,
        authorization_prompt_message=None,
        timeout_seconds=180,
        prompt="consent",
        access_type="offline",
        login_hint=expected,
        success_message="Return to ApplyPilot Integrations to check the result. You may close this tab.",
    )
    if not credentials.refresh_token:
        raise ValueError("No offline permission")
    user = (
        httpx.get(
            "https://openidconnect.googleapis.com/v1/userinfo",
            headers={"Authorization": "Bearer " + credentials.token},
            timeout=15,
        )
        .raise_for_status()
        .json()
    )
    if (
        user.get("email_verified") is not True
        or user.get("email", "").casefold() != expected.casefold()
    ):
        raise ValueError("Account mismatch")
    return {"mailbox": user["email"], "credentials": json.loads(credentials.to_json())}


def save_grant(data):
    temp = TOKEN.with_suffix(".new")
    temp.write_text(json.dumps(data), encoding="utf-8")
    temp.chmod(0o600)
    temp.replace(TOKEN)


def finish(config, address):
    global message
    try:
        result = authorize(config, address)
        with Session.begin() as s:
            profile = current(s)
            if not profile.verified or profile.email.casefold() != address.casefold():
                raise ValueError("Profile changed")
            save_grant(result)
            record(s, "Gmail authorized", "Daily reports to verified mailbox only")
        message = "Google mailbox verified for personal reports."
    except ImportError:
        message = "Install backend/optional.txt to enable Google sign-in."
    except Exception:
        message = "Google sign-in incomplete. Check the Gmail API, desktop OAuth client, consent and verified address. Try again."
    finally:
        connecting.release()


@router.get("/reports/google")
def connection():
    return status()


@router.post("/reports/google")
def connect(s: DB, tasks: BackgroundTasks, file: UploadFile | None = None):
    global message
    if not status()["desktop"]:
        raise ValueError("Use desktop sign-in on a trusted computer. See the private host guide.")
    profile = current(s)
    if not profile.verified or not profile.email:
        raise ValueError("Verify your email in Candidate Profile first.")
    if file:
        raw = file.file.read(16385)
        if len(raw) > 16384:
            raise ValueError("Choose the small Google Desktop OAuth JSON file.")
    elif CLIENT.is_file():
        raw = CLIENT.read_bytes()
    else:
        raise ValueError("Choose a Google Desktop OAuth client JSON file.")
    config = desktop_client(raw)
    if not connecting.acquire(blocking=False):
        raise ValueError("A Google sign-in is already open.")
    message = "Finish Google sign-in in the browser on this computer within three minutes."
    tasks.add_task(finish, config, profile.email)
    return {"message": message}
