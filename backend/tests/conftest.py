import os
import tempfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

temp = tempfile.TemporaryDirectory()
os.environ.update(
    APPLYPILOT_HOME=temp.name,
    DATABASE_URL="",
    DRY_RUN="true",
    ALLOW_NOTIFICATIONS="false",
    PERSONAL_REPORTS_SMTP="false",
    GMAIL_ENABLED="false",
    ASHBY_API_KEY="",
    LEVER_API_KEY="",
    EMBEDDING_MODEL=str(Path(temp.name) / "empty"),
)
from app.db import Row, engine
from app.main import app


@pytest.fixture
def client():
    with engine.begin() as conn:
        for table in reversed(Row.metadata.sorted_tables):
            if engine.dialect.has_table(conn, table.name):
                conn.execute(table.delete())
    with TestClient(app) as c:
        yield c
    engine.dispose()


@pytest.fixture
def candidate(client):
    data = {
        "name": "Test Candidate",
        "graduation": 2027,
        "email": "candidate@example.invalid",
        "education": ["B.Tech CS"],
        "years": 0,
        "skills": ["Python", "SQL"],
        "projects": ["Python data pipeline"],
        "verified": True,
    }
    assert client.put("/api/profile", json=data).is_success
    return client


@pytest.fixture
def job():
    return dict(
        title="Python Developer",
        company="Test Only",
        description="Python SQL fresher 2027 batch",
        location="India",
        amount=500000,
        url="https://example.invalid/job",
    )
