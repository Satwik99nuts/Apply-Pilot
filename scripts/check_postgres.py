"""Windows integration check. Starts a new temporary loopback-only PostgreSQL cluster."""

import os
import secrets
import socket
import subprocess
import sys
import tempfile
from pathlib import Path


def check(home, port, password):
    os.environ.update(
        APPLYPILOT_HOME=str(home),
        DATABASE_URL=f"postgresql+psycopg://review:{password}@127.0.0.1:{port}/postgres",
        DRY_RUN="true",
        ALLOW_NOTIFICATIONS="false",
        GMAIL_ENABLED="false",
        EMBEDDING_MODEL=str(home / "disabled"),
    )
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
    from alembic import command
    from alembic.config import Config
    from app.db import ROOT, Session, engine
    from app.main import app
    from fastapi.testclient import TestClient
    from sqlalchemy import text

    with TestClient(app) as c:
        assert c.get("/api/state").json()["jobs"] == []
        c.put(
            "/api/profile",
            json={
                "verified": True,
                "name": "Fixture",
                "email": "fixture@example.invalid",
                "skills": ["Python"],
            },
        ).raise_for_status()
        data = {
            "title": "Python Developer",
            "company": "Example",
            "description": "Python",
            "location": "India",
            "url": "https://example.invalid/1",
        }
        for _ in range(2):
            c.post("/api/jobs", json=data).raise_for_status()
        jobs = c.get("/api/state").json()["jobs"]
        assert len(jobs) == 1
        c.post(f"/api/jobs/{jobs[0]['id']}/prepare", json={}).raise_for_status()
        key = jobs[0]["application"]["id"]
        c.post(f"/api/applications/{key}/dry-run").raise_for_status()
        assert "Completed" in c.post("/api/tasks/report").json()["message"]
        bad = c.post(
            "/api/csv",
            files={
                "file": (
                    "bad.csv",
                    b"title,company,deadline\nTest,Rollback,2027-01-01\nOther,Rollback,invalid",
                )
            },
        )
        assert bad.status_code == 422
    with TestClient(app) as c:
        state = c.get("/api/state").json()
        assert len(state["jobs"]) == 1 and len(state["letters"]) == 1
        assert not state["jobs"][0]["application"]["submitted"]
    with Session() as s:
        print("PostgreSQL", s.scalar(text("show server_version")))
    command.check(Config(str(ROOT / "backend/alembic.ini")))
    engine.dispose()
    print(
        "PostgreSQL startup, deduplication, packet, dry run, rollback and second startup passed"
    )


def main():
    bindir = Path(os.environ.get("PGBIN", r"C:\Program Files\PostgreSQL\18\bin"))
    root = Path(__file__).resolve().parents[1] / "data"
    root.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="review-db-", dir=root) as work:
        home = Path(work)
        cluster = home / "pg"
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        password = secrets.token_hex(24)
        pw = home / "initial-password"
        pw.write_text(password + "\n", encoding="ascii")

        def run(tool, *args):
            subprocess.run(
                [str(bindir / (tool + ".exe")), "-D", str(cluster), *args],
                check=True,
                creationflags=subprocess.CREATE_NO_WINDOW,
                cwd=home,
            )

        run(
            "initdb",
            "-U",
            "review",
            "--pwfile=" + str(pw),
            "-A",
            "scram-sha-256",
            "-E",
            "UTF8",
            "--locale=C",
            "--no-sync",
        )
        pw.unlink()
        run(
            "pg_ctl",
            "-l",
            str(home / "postgres.log"),
            "-o",
            f"-h 127.0.0.1 -p {port}",
            "-w",
            "start",
        )
        try:
            check(home, port, password)
        finally:
            run("pg_ctl", "-m", "fast", "-w", "stop")


if __name__ == "__main__":
    main()
