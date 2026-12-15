"""Manage only the two local ApplyPilot processes launched from this checkout."""

import json
import os
import socket
import subprocess
import sys
import time
from pathlib import Path
from urllib.request import urlopen

import psutil

root = Path(__file__).resolve().parents[1]
data = root / "data"
data.mkdir(exist_ok=True)
pidfile = data / "servers.json"
os.environ.update(NEXT_TELEMETRY_DISABLED="1", PYTHONPATH=str(root / "backend"))
flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0


def stop():
    if pidfile.exists():
        for pid, started in json.loads(pidfile.read_text()):
            try:
                p = psutil.Process(pid)
                if p.create_time() != started:
                    continue
                children = p.children(recursive=True)
                for proc in children + [p]:
                    try:
                        proc.terminate()
                    except psutil.NoSuchProcess:
                        pass
                psutil.wait_procs(children + [p], timeout=5)
            except psutil.NoSuchProcess:
                pass
        pidfile.write_text("[]")
    print("ApplyPilot stopped")


def start():
    for port in [3000, 8000]:
        with socket.socket() as sock:
            if sock.connect_ex(("127.0.0.1", port)) == 0:
                sys.exit(f"Port {port} already in use")
    if not (root / "frontend/.next/BUILD_ID").exists():
        subprocess.run(
            ["npm.cmd" if os.name == "nt" else "npm", "run", "build"],
            cwd=root / "frontend",
            check=True,
        )
    pids = []
    for name, cwd, cmd in [
        (
            "api",
            root,
            [
                sys.executable,
                "-m",
                "uvicorn",
                "app.main:app",
                "--host",
                "127.0.0.1",
                "--port",
                "8000",
            ],
        ),
        (
            "ui",
            root / "frontend",
            [
                "node",
                "node_modules/next/dist/bin/next",
                "start",
                "-H",
                "127.0.0.1",
                "-p",
                "3000",
            ],
        ),
    ]:
        with open(data / f"{name}.log", "w") as log:
            process = subprocess.Popen(
                cmd,
                cwd=cwd,
                stdin=subprocess.DEVNULL,
                stdout=log,
                stderr=log,
                creationflags=flags,
            )
        pids.append([process.pid, psutil.Process(process.pid).create_time()])
        pidfile.write_text(json.dumps(pids))
    for _ in range(40):
        time.sleep(1)
        try:
            if json.load(urlopen("http://127.0.0.1:3000/api/health", timeout=3))["ok"]:
                print("ApplyPilot ready at http://127.0.0.1:3000")
                return
        except Exception:
            pass
    stop()
    sys.exit("Check data/api.log and data/ui.log")


if __name__ == "__main__":
    if sys.argv[1:] == ["stop"]:
        stop()
    elif sys.argv[1:] == ["start"]:
        start()
    else:
        sys.exit("Use start or stop")
