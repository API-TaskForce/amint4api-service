"""Access keys and client services (US5)."""

import os
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest
import uvicorn
from contract.test_contract import EXPECTED
from samples import SMALL
from sqlalchemy import select, update

from amint4api_service.models import AccessKey, User


def codes(response):
    return response.status_code, response.json()["code"]


@pytest.fixture
def ana(login):
    return login("ana")


@pytest.fixture
def program(client, ana):
    """A client service of Ana."""
    browser = client()
    browser.headers["Authorization"] = f"Bearer {ana.post('/me/access-keys', json={'name': 'SPHERE'}).json()['key']}"
    return browser


def test_it_is_shown_only_once(ana, db):
    created = ana.post("/me/access-keys", json={"name": " SPHERE "}).json()
    key = created.pop("key")
    assert key.startswith("a4a_") and len(key) > 40 and created["last4"] == key[-4:]
    listed = ana.get("/me/access-keys")
    assert listed.json() == [created] and created["name"] == "SPHERE" and created["lastUsedAt"] is None
    assert key not in listed.text and key not in db.scalar(select(AccessKey.token_hash))
    for name in ("", " ", "a\nb", "x" * 101):
        assert ana.post("/me/access-keys", json={"name": name}).status_code == 422


def test_it_acts_as_the_user(ana, program, visitor):
    id = program.post("/datasheets", json={"yaml": SMALL}).json()["id"]
    assert program.get("/me").json()["username"] == "ana"
    assert program.get(f"/datasheets/{id}").json() == ana.get(f"/datasheets/{id}").json()
    assert visitor.get(f"/datasheets/{id}").status_code == 404
    assert ana.get("/me/access-keys").json()[0]["lastUsedAt"]


def test_revoke(ana, program, login):
    id = ana.get("/me/access-keys").json()[0]["id"]
    assert codes(login("eva").delete(f"/me/access-keys/{id}")) == (404, "not_found")
    assert ana.delete(f"/me/access-keys/{id}").status_code == 204
    assert codes(program.get("/me")) == (401, "wrong_access_key")
    assert ana.get("/me/access-keys").json() == []


def test_a_disabled_account(program, db):
    db.execute(update(User).values(active=False))
    db.commit()
    assert codes(program.get("/me")) == (401, "wrong_access_key")


@pytest.mark.parametrize("header", ["Bearer a4a_wrong", "Bearer", "Basic YTpi", "", "a4a_x"])
def test_a_wrong_key_is_never_a_visitor(visitor, ana, header):
    for browser in (visitor, ana):  # nor the session that comes with it
        response = browser.get("/datasheets", headers={"Authorization": header})
        assert codes(response) == (401, "wrong_access_key")


# With a stolen key nobody can keep the account, get money or create other keys.
ONLY_WITH_A_SESSION = sorted(
    name
    for name, (path, method, _) in EXPECTED.items()
    if path.startswith("/admin") or path == "/auth/logout" or (path.startswith("/me") and method != "get")
)


@pytest.mark.parametrize("name", ONLY_WITH_A_SESSION)
def test_what_an_access_key_cannot_do(login, client, name):
    root = login("root", role="admin")
    key = root.post("/me/access-keys", json={"name": "x"}).json()["key"]
    path, method, _ = EXPECTED[name]
    nothing = "00000000-0000-0000-0000-000000000000"
    path = path.format(
        userId=nothing, accessKeyId=nothing, datasheetId=nothing, collectionId=nothing, number=1, provider="anthropic"
    )
    bodies = {
        "createAccessKey": {"name": "other"},
        "saveProviderKey": {"key": "sk-ant-other"},
        "updateMe": {"currentPassword": "a long password", "newPassword": "another password"},
        "adminCreateUser": {"username": "other", "email": "o@example.com", "password": "another password"},
        "adminModerateDatasheet": {"hidden": True},
        "adminModerateCollection": {"hidden": True},
        "adminMarkReference": {"reference": True},
        "adminUpdateUser": {},
        "adminUpdateSettings": {},
    }
    body = {"json": bodies[name]} if name in bodies else {}
    response = client().request(method, path, headers={"Authorization": f"Bearer {key}"}, **body)
    assert codes(response) == (403, "session_needed")


def test_the_example_extracts_with_only_the_contract(app, program, service_key, worker, db, tmp_path):
    db.execute(update(User).values(sponsored=True, budget_usd=5))
    db.commit()
    server = uvicorn.Server(uvicorn.Config(app, port=0, log_level="error"))
    threading.Thread(target=server.run, daemon=True).start()
    while not server.started:
        time.sleep(0.02)
    port = server.servers[0].sockets[0].getsockname()[1]
    environment = {k: v for k, v in os.environ.items() if "proxy" not in k.lower()} | {
        "A4A_URL": f"http://127.0.0.1:{port}",
        "A4A_ACCESS_KEY": program.headers["Authorization"].removeprefix("Bearer "),
        "A4A_WAIT": "0.1",
    }
    script = Path(__file__).parents[3] / "examples/extract.py"

    def extract(name):
        process = subprocess.Popen(
            [sys.executable, str(script), name, "https://example.com/pricing"],
            env=environment,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        limit = time.monotonic() + 30
        while process.poll() is None:
            assert time.monotonic() < limit
            worker.tick()
            time.sleep(0.05)
        output, errors = process.communicate()
        return process.returncode, output, errors.decode()

    code, output, errors = extract("Good")
    assert code == 0, errors
    assert output == SMALL.encode()
    code, output, errors = extract("Empty")
    assert code == 1 and "failed: Nothing" in errors
    server.should_exit = True
