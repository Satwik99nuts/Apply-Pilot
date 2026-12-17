"""Explicit one-time local OAuth authorization. Run manually, never from tests."""

import argparse
import sys
from pathlib import Path

from google_auth_oauthlib.flow import InstalledAppFlow


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--reports",
        action="store_true",
        help="Authorize daily reports to your own Google mailbox",
    )
    args = parser.parse_args()
    data = Path(__file__).resolve().parents[1] / "data"
    client = data / "gmail-client.json"
    if not client.is_file():
        raise SystemExit(
            "Save a Google desktop OAuth client as data/gmail-client.json first. See docs/integrations.md."
        )
    scopes = ["https://www.googleapis.com/auth/gmail.readonly"]
    if args.reports:
        sys.path.insert(0, str(data.parent / "backend"))
        from app.db import Session
        from app.google_reports import authorize, desktop_client, save_grant
        from app.profile import current

        with Session() as s:
            profile = current(s)
        if not profile.verified or not profile.email:
            raise SystemExit("Verify your Google email in Candidate Profile first.")
        try:
            save_grant(authorize(desktop_client(client.read_bytes()), profile.email))
        except Exception:
            raise SystemExit(
                "Check your Google account, desktop client and Gmail API consent."
            ) from None
        print("Reload Integrations and enable daily email for your verified profile.")
        return
    flow = InstalledAppFlow.from_client_secrets_file(str(client), scopes)
    creds = flow.run_local_server(
        host="127.0.0.1", port=0, prompt="consent", access_type="offline"
    )
    if not creds.refresh_token:
        raise SystemExit("No offline authorization granted. Reconnect and grant access.")
    target = data / "gmail-token.json"
    target.write_text(creds.to_json(), encoding="utf-8")
    target.chmod(0o600)
    print("Gmail authorized for local read-only use.")


if __name__ == "__main__":
    main()
