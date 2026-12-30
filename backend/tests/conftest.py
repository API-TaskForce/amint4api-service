"""Tests with a real PostgreSQL. A4A_TEST_DATABASE_URL points to a server where databases can be created."""

import base64
import os
import sys
import uuid
from pathlib import Path

import psycopg
import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import make_url, text

SERVER = make_url(
    os.environ.get("A4A_TEST_DATABASE_URL", "postgresql+psycopg://amint4api:amint4api@localhost:15432/postgres")
)
PASSWORD = "a long password"
SERVICE_KEY = "sk-ant-key-of-the-service-0002"


def _connect(url):
    return psycopg.connect(url.set(drivername="postgresql").render_as_string(hide_password=False), autocommit=True)


@pytest.fixture(scope="session")
def empty_database():
    """Creates databases, and deletes them at the end."""
    names = []

    def create():
        names.append(f"test_{uuid.uuid4().hex}")
        with _connect(SERVER) as connection:
            connection.execute(f'create database "{names[-1]}"')
        return SERVER.set(database=names[-1]).render_as_string(hide_password=False)

    yield create
    with _connect(SERVER) as connection:
        for name in names:
            connection.execute(f'drop database "{name}" with (force)')


@pytest.fixture(scope="session")
def app(empty_database):
    os.environ |= {"A4A_DATABASE_URL": empty_database(), "A4A_SECRET_KEY": base64.b64encode(os.urandom(32)).decode()}
    from argon2 import PasswordHasher

    from amint4api_service import cli, security
    from amint4api_service.main import create_app

    security._hasher = PasswordHasher(time_cost=1, memory_cost=8, parallelism=1)  # weak, and so the tests are fast
    cli.migrate()
    return create_app()


@pytest.fixture
def db(app):
    from amint4api_service.db import new_session

    with new_session() as session:
        yield session


@pytest.fixture(autouse=True)
def clean(request):
    """Every test starts without accounts and with the settings by default."""
    if "app" not in request.fixturenames and "client" not in request.fixturenames:
        yield
        return
    yield
    from amint4api_service.db import new_session

    with new_session() as session:
        session.execute(text("truncate app_user, login_attempt, service_settings cascade"))
        session.execute(text("insert into service_settings (id) values (1)"))
        session.commit()


@pytest.fixture
def client(app):
    """Creates clients. Each one is a browser, with its own session."""

    def new():
        # https, because the session cookie only travels by it
        return TestClient(app, base_url="https://service.test/api/v1", raise_server_exceptions=False)

    return new


@pytest.fixture
def visitor(client):
    return client()


@pytest.fixture
def login(client, db):
    """`login("ana")` is a client with a new account; `login("eva", role="admin")`, an administrator."""

    def new(username, **fields):
        from amint4api_service.models import User
        from amint4api_service.security import hash_password

        db.add(
            User(username=username, email=f"{username}@example.com", password_hash=hash_password(PASSWORD), **fields)
        )
        db.commit()
        browser = client()
        assert browser.post("/auth/login", json={"username": username, "password": PASSWORD}).status_code == 200
        return browser

    return new


@pytest.fixture
def admin(login):
    return login("root", role="admin")


@pytest.fixture
def service_key(monkeypatch, app, db):
    """The service can pay the extractions of the sponsored accounts."""
    from amint4api_service.settings import get_settings

    monkeypatch.setattr(get_settings(), "service_anthropic_key", SecretStr(SERVICE_KEY))
    db.execute(text("update service_settings set total_budget_usd = 100"))
    db.commit()


@pytest.fixture
def worker(app, monkeypatch, tmp_path):
    """With a pipeline that costs nothing (fake_runner.py)."""
    from amint4api_service import worker as module
    from amint4api_service.settings import get_settings

    monkeypatch.setattr(get_settings(), "work_dir", tmp_path / "work")
    monkeypatch.setattr(module, "RUNNER", [sys.executable, str(Path(__file__).parent / "fake_runner.py")])
    found = module.Worker()
    yield found
    for job in found.jobs:
        job.kill()
        job.process.wait()
