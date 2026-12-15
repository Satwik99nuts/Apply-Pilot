"""Explicit one-time local OAuth authorization. Run manually, never from tests."""

from pathlib import Path

from google_auth_oauthlib.flow import InstalledAppFlow

data = Path(__file__).resolve().parents[1] / "data"
flow = InstalledAppFlow.from_client_secrets_file(
    str(data / "gmail-client.json"), ["https://www.googleapis.com/auth/gmail.readonly"]
)
creds = flow.run_local_server(host="127.0.0.1", port=0)
(data / "gmail-token.json").write_text(creds.to_json(), encoding="utf-8")
print("Gmail authorized for local read-only use.")
