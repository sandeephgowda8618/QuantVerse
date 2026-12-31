"""Tests run against real Postgres in a throwaway database holding only the shipped sample."""
import os
from uuid import uuid4

import psycopg
import pytest

from quantverse import db, ingest
from quantverse.config import settings
from quantverse.ingest import sample

NAME = f"quantverse_test_{os.getpid()}"


@pytest.fixture(scope="session", autouse=True)
def sample_database(tmp_path_factory):
    main = settings.database_url
    base = main.rsplit("/", 1)[0]
    with psycopg.connect(main, autocommit=True) as conn:
        conn.execute(f"CREATE DATABASE {NAME}")
    settings.database_url, settings.data_dir = f"{base}/{NAME}", tmp_path_factory.mktemp("data")
    try:
        ingest.prepare()
        sample.load()
        yield
    finally:
        db.pool().close()
        db.pool.cache_clear()
        with psycopg.connect(main, autocommit=True) as conn:
            conn.execute(f"DROP DATABASE {NAME} WITH (FORCE)")


@pytest.fixture(autouse=True)
def no_ollama(monkeypatch):
    """Tests never depend on a local model. Those that need one supply their own."""
    monkeypatch.setattr(settings, "ollama_url", "http://127.0.0.1:9")


@pytest.fixture(scope="session")
def signed_in():
    """Signs a test client in as a new user."""
    def go(client, name="Test"):
        r = client.post("/v1/auth/signup", json={"email": f"{uuid4().hex}@example.com", "name": name, "password": "correct horse"})
        assert r.status_code == 200, r.text
        return client
    return go
