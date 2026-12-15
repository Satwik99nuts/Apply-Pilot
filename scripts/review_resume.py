"""Run an explicit private test with a local PDF. Discard the isolated database on exit."""

import os
import subprocess
import tempfile
from pathlib import Path

root = Path(__file__).resolve().parents[1]
source = Path(os.environ.get("APPLYPILOT_REVIEW_RESUME") or root / "documents/resume.pdf")
if not source.is_file() or source.suffix.lower() != ".pdf":
    raise SystemExit("Set APPLYPILOT_REVIEW_RESUME to the absolute path of your resume PDF.")
data = root / "data"
data.mkdir(exist_ok=True)
with tempfile.TemporaryDirectory(dir=data, prefix="applypilot-e2e-") as home:
    env = dict(
        os.environ,
        APPLYPILOT_REVIEW_RESUME=str(source.resolve()),
        APPLYPILOT_REVIEW_HOME=home,
        NEXT_TELEMETRY_DISABLED="1",
    )
    if env.get("APPLYPILOT_REVIEW_EXPORT") == "yes":
        folder = root / "generated/review"
        folder.mkdir(parents=True, exist_ok=True)
        env["APPLYPILOT_REVIEW_OUTPUT"] = tempfile.mkdtemp(dir=folder, prefix="packet-")
        print("Saving the reviewed downloads to", env["APPLYPILOT_REVIEW_OUTPUT"])
    result = subprocess.run(
        ["node", "node_modules/@playwright/test/cli.js", "test", "personal.spec.ts"],
        env=env,
        cwd=root / "frontend",
        check=False,
    )
    raise SystemExit(result.returncode)
