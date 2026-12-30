"""Extractions: who pays, turns, and the worker with a pipeline that costs nothing (US1 and US4)."""

import logging
import subprocess
import sys
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from pydantic import SecretStr
from samples import SMALL
from sqlalchemy import func, select, text, update

from amint4api_service import worker as module
from amint4api_service.encryption import encrypt
from amint4api_service.models import Extraction, Fact, ProviderKey, User, Version
from amint4api_service.settings import get_settings

URL = "https://pigeon.example.com/pricing"
OWN, SERVICE = "sk-ant-own-key-of-a-user-0001", "sk-ant-key-of-the-service-0002"


def codes(response):
    return response.status_code, response.json()["code"]


def ask(browser, name="Good", **fields):
    response = browser.post("/extractions", json={"name": name, "url": URL, **fields})
    assert response.status_code == 202, response.text
    return response.json()["id"]


def state(browser, id):
    return browser.get(f"/extractions/{id}").json()


@pytest.fixture
def with_key(login, db):
    def new(username, **fields):
        browser = login(username, **fields)
        user = db.scalar(select(User.id).where(User.username == username))
        secret = encrypt(OWN, f"{user}:anthropic")
        db.add(
            ProviderKey(
                user_id=user, provider="anthropic", ciphertext=secret, last4="0001", checked_at=datetime.now(UTC)
            )
        )
        db.commit()
        return browser

    return new


@pytest.fixture
def ana(with_key):
    return with_key("ana")


@pytest.fixture
def service_key(monkeypatch, app, db):
    monkeypatch.setattr(get_settings(), "service_anthropic_key", SecretStr(SERVICE))
    db.execute(text("update service_settings set total_budget_usd = 100"))
    db.commit()


@pytest.fixture
def worker(app, monkeypatch, tmp_path):
    monkeypatch.setattr(get_settings(), "work_dir", tmp_path / "work")
    monkeypatch.setattr(module, "RUNNER", [sys.executable, str(Path(__file__).parents[1] / "fake_runner.py")])
    found = module.Worker()
    yield found
    for job in found.jobs:
        job.kill()
        job.process.wait()


def run(worker, until, seconds=30):
    limit = time.monotonic() + seconds
    while not until():
        assert time.monotonic() < limit, "it did not get there"
        worker.tick()
        time.sleep(0.03)


def finish(worker, browser, id):
    run(worker, lambda: state(browser, id)["state"] not in ("waiting", "running"))
    return state(browser, id)


# ---------------------------------------------------------------- from the request to the Datasheet


def test_an_extraction_from_start_to_end(ana, visitor, worker):
    id = ask(ana)
    waiting = state(ana, id)
    assert (waiting["state"], waiting["position"], waiting["paidBy"]) == ("waiting", 1, "own_key")
    assert (waiting["costUsd"], waiting["limitUsd"], waiting["datasheetId"]) == (0, 1.5, None)

    got = finish(worker, ana, id)
    assert (got["state"], got["costUsd"], got["error"], got["version"]) == ("completed", 0.25, None, 1)
    assert got["startedAt"] and got["finishedAt"] and got["position"] is None and got["failures"] == []
    datasheet = ana.get(f"/datasheets/{got['datasheetId']}").json()
    assert (datasheet["name"], datasheet["visibility"], datasheet["origin"]) == ("Good", "private", "generated")
    assert (datasheet["url"], datasheet["currency"], datasheet["planCount"]) == (URL, "USD", 2)
    version = ana.get(f"/datasheets/{got['datasheetId']}/versions/1").json()
    assert version["producedBy"] == {"package": "2.6.1", "baseVersion": "2.6.0", "model": "claude-haiku-5-5"}
    assert [f["code"] for f in version["conflicts"]] == ["F002", "F003"]
    assert (version["valid"], version["warnings"]) == (True, ["a warning"])
    facts = ana.get(f"/datasheets/{got['datasheetId']}/versions/1/facts").json()
    assert len(facts) == 3 and facts[0]["evidence"] == [{"url": URL, "quote": "100 emails"}]
    assert ana.get(f"/datasheets/{got['datasheetId']}/versions/1/yaml").text == SMALL
    assert visitor.get(f"/datasheets/{got['datasheetId']}").status_code == 404
    assert list(worker.folder.iterdir()) == []  # its files are not needed any more


def test_a_new_version_of_a_datasheet(ana, worker, login):
    first = finish(worker, ana, ask(ana))["datasheetId"]
    got = finish(worker, ana, ask(ana, datasheetId=first))
    assert (got["datasheetId"], got["version"]) == (first, 2)
    assert finish(worker, ana, ask(ana))["datasheetId"] != first  # without saying it, it is another one
    assert {d["name"] for d in ana.get("/datasheets").json()["items"]} == {"Good", "Good (2)"}

    other = login("eva")
    foreign = other.post("/datasheets", json={"yaml": SMALL}).json()["id"]
    other.patch(f"/datasheets/{foreign}", json={"visibility": "public"})
    response = ana.post("/extractions", json={"name": "a", "url": URL, "datasheetId": foreign})
    assert codes(response) == (404, "not_found")


def test_a_datasheet_deleted_meanwhile_does_not_lose_the_result(ana, worker):
    first = finish(worker, ana, ask(ana))["datasheetId"]
    id = ask(ana, datasheetId=first)
    ana.delete(f"/datasheets/{first}")
    got = finish(worker, ana, id)
    assert (got["state"], got["version"]) == ("completed", 1) and got["datasheetId"] != first


def test_an_incomplete_and_invalid_one(ana, worker, db):
    got = finish(worker, ana, ask(ana, "Partial"))
    assert got["state"] == "completed"
    reason = "bad\ufffd ***"  # without the key, and without what PostgreSQL refuses
    assert got["failures"] == [{"kind": "call", "stage": "extraction", "url": "https://a.example", "reason": reason}]
    version = ana.get(f"/datasheets/{got['datasheetId']}/versions/1").json()
    assert (version["valid"], version["incomplete"], version["errors"]) == (False, True, ["an error"])


@pytest.mark.parametrize(
    "name,code,cost",
    [
        ("Empty", "no_sources", 0.1),
        ("Refused", "invalid_credential", 0.1),
        ("Provider", "provider_error", 0.1),
        ("Fault", "internal", 0.1),
        ("Expensive", "limit_reached", 1.6),
    ],
)
def test_failures(ana, worker, name, code, cost):
    id = ask(ana, name)
    got = finish(worker, ana, id)
    assert (got["state"], got["error"]["code"], got["costUsd"]) == ("failed", code, cost)
    assert got["datasheetId"] is None and OWN not in str(got) and "RuntimeError" not in str(got)
    assert got["stage"] == "extraction" and [f["reason"] for f in got["failures"]] == (
        ["HTTP 403"] if name == "Empty" else []
    )
    folder = worker.folder / id
    assert "noise of a library" in (folder / "log.txt").read_text()  # kept, to know why


def test_the_key_is_in_no_file_or_argument(ana, worker, caplog):
    caplog.set_level(logging.DEBUG)
    for name in ("Refused", "Fault"):
        finish(worker, ana, ask(ana, name))
    id = ask(ana, "Slow")
    run(worker, lambda: state(ana, id)["costUsd"])
    assert OWN not in str(worker.jobs[0].process.args) and OWN not in caplog.text
    for file in (f for f in worker.folder.rglob("*") if f.is_file()):
        assert OWN.encode() not in file.read_bytes()


# ---------------------------------------------------------------- cancel, time and restart


def test_progress_and_cancel(ana, worker):
    id = ask(ana, "Slow")
    run(worker, lambda: state(ana, id)["costUsd"] > 0)
    got = state(ana, id)
    assert (got["state"], got["stage"], got["costUsd"]) == ("running", "extraction", 0.1)
    assert ana.post(f"/extractions/{id}/cancel").status_code == 202
    assert ana.post(f"/extractions/{id}/cancel").status_code == 202  # twice is the same
    got = finish(worker, ana, id)
    assert (got["state"], got["costUsd"], got["error"]) == ("cancelled", 0.1, None)
    assert codes(ana.post(f"/extractions/{id}/cancel")) == (409, "already_finished")


def test_cancel_one_that_waits(ana, worker):
    id = ask(ana)
    assert ana.post(f"/extractions/{id}/cancel").json()["state"] == "cancelled"
    worker.tick()
    assert worker.jobs == [] and state(ana, id)["costUsd"] == 0


def test_one_that_does_not_obey_is_killed(ana, worker, monkeypatch):
    monkeypatch.setattr(module, "GRACE", 0.3)
    id = ask(ana, "Deaf")
    run(worker, lambda: state(ana, id)["costUsd"])
    ana.post(f"/extractions/{id}/cancel")
    got = finish(worker, ana, id)
    assert (got["state"], got["costUsd"]) == ("cancelled", 0.1)


def test_maximum_time(ana, worker):
    id = ask(ana, "Slow")
    run(worker, lambda: state(ana, id)["costUsd"])
    worker.jobs[0].deadline = 0
    got = finish(worker, ana, id)
    assert (got["state"], got["error"]["code"], got["costUsd"]) == ("failed", "timeout", 0.1)


def test_a_process_that_dies(ana, worker):
    id = ask(ana, "Slow")
    run(worker, lambda: state(ana, id)["costUsd"])
    worker.jobs[0].kill()
    got = finish(worker, ana, id)
    assert (got["state"], got["error"]["code"], got["costUsd"]) == ("failed", "internal", 0.1)


def test_the_service_stops(ana, worker):
    id = ask(ana, "Slow")
    run(worker, lambda: state(ana, id)["costUsd"])
    worker.shut_down()
    got = state(ana, id)
    assert (got["state"], got["costUsd"], got["error"]) == ("interrupted", 0.1, None)


def test_after_a_worker_that_died(ana, worker, db):
    dead, waiting = ask(ana, "Dead"), ask(ana)
    long_ago = datetime.now(UTC) - timedelta(minutes=5)
    row = update(Extraction).where(Extraction.id == uuid.UUID(dead))
    db.execute(row.values(state="running", started_at=long_ago, heartbeat_at=long_ago, cost_usd=0.4))
    db.commit()
    assert finish(worker, ana, waiting)["state"] == "completed"  # nothing that waited is lost
    got = state(ana, dead)
    assert (got["state"], got["costUsd"]) == ("interrupted", 0.4)


def test_without_its_worker_the_process_stops_by_itself(worker, ana):
    """If nobody listens to it, it must not go on spending."""
    id = ask(ana, "Slow")
    run(worker, lambda: state(ana, id)["costUsd"])
    process = worker.jobs[0].process
    process.stdin.close()
    process.wait(timeout=10)
    assert process.returncode == 0


def test_the_real_runner_starts(tmp_path):
    """The real pipeline refuses this input before any request."""
    job = '{"name": "", "url": "", "domains": null, "workdir": "x", "result": "y", "api_key": "k-1", '
    job += '"max_cost_usd": 1}\n'
    done = subprocess.run(
        module.RUNNER, input=job, capture_output=True, text=True, cwd=tmp_path, timeout=60, check=False
    )
    assert '"end": "internal"' in done.stdout, done.stderr


# ---------------------------------------------------------------- requests and turns


def test_wrong_requests(ana, visitor):
    for change in (
        {"url": "http://localhost/pricing"},
        {"url": "http://10.0.0.1/"},
        {"url": "file:///etc/passwd"},
        {"url": "https://user:pass@example.com"},
        {"name": " "},
        {"domains": []},
        {"domains": ["localhost"]},
        {"payWith": "nobody"},
        {"limitUsd": 100},
    ):
        response = ana.post("/extractions", json={"name": "a", "url": URL, **change})
        assert codes(response) == (422, "invalid_input"), change
    assert codes(visitor.post("/extractions", json={"name": "a", "url": URL})) == (401, "login_required")


def test_the_same_request_twice_is_one(ana, with_key):
    with ThreadPoolExecutor(8) as pool:
        ids = set(pool.map(lambda _: ask(ana), range(8)))
    assert len(ids) == 1
    assert ask(ana, "GOOD") in ids
    assert ask(ana, "Other") not in ids
    assert ask(with_key("eva")) not in ids
    ana.post(f"/extractions/{next(iter(ids))}/cancel")
    assert ask(ana) not in ids


def test_nobody_fills_the_queue(ana, with_key, worker, db):
    eva = with_key("eva")
    first = [ask(ana, f"Slow {i}") for i in range(3)]
    late = ask(eva, "Slow late")
    assert [state(ana, i)["position"] for i in first] == [1, 3, 4] and state(eva, late)["position"] == 2
    worker.tick()
    assert len(worker.jobs) == 1  # one at a time
    assert state(ana, first[0])["state"] == "running"
    assert state(eva, late)["position"] == 1 and state(ana, first[1])["position"] == 2
    db.execute(text("update service_settings set concurrent_extractions = 2"))
    db.commit()
    worker.tick()
    assert state(eva, late)["state"] == "running" and len(worker.jobs) == 2


def test_list(ana):
    a, b = ask(ana, "A"), ask(ana, "B")
    ana.post(f"/extractions/{a}/cancel")
    got = ana.get("/extractions").json()
    assert got["total"] == 2 and [i["id"] for i in got["items"]] == [b, a]
    assert [i["id"] for i in ana.get("/extractions", params={"state": "cancelled"}).json()["items"]] == [a]


# ---------------------------------------------------------------- who pays


def test_who_pays(login, with_key, service_key):
    request = {"name": "a", "url": URL}
    nobody = login("nobody")
    assert codes(nobody.post("/extractions", json=request)) == (402, "no_provider_key")
    assert codes(nobody.post("/extractions", json=request | {"payWith": "service"})) == (402, "not_sponsored")
    sponsored = login("sponsored", sponsored=True, budget_usd=2)
    assert sponsored.get("/me").json()["canExtractWith"] == ["service"]
    assert codes(sponsored.post("/extractions", json=request | {"payWith": "own_key"})) == (402, "no_provider_key")
    assert sponsored.post("/extractions", json=request).json()["paidBy"] == "service"
    both = with_key("both", sponsored=True, budget_usd=2)
    assert codes(both.post("/extractions", json=request)) == (422, "choose_who_pays")
    assert both.post("/extractions", json=request | {"payWith": "own_key"}).json()["paidBy"] == "own_key"


def test_sponsored_without_a_key_of_the_service(login):
    ana = login("ana", sponsored=True, budget_usd=10)
    assert ana.get("/me").json()["canExtractWith"] == []
    assert codes(ana.post("/extractions", json={"name": "a", "url": URL})) == (402, "no_provider_key")


def test_reserve_and_cost(login, service_key, worker, admin):
    ana = login("ana", sponsored=True, budget_usd=2)
    id = ask(ana)
    assert ana.get("/me").json()["budget"] == {
        "totalUsd": 2,
        "spentUsd": 0,
        "reservedUsd": 1.5,
        "availableUsd": 0.5,
    }
    response = ana.post("/extractions", json={"name": "Other", "url": URL})
    assert codes(response) == (402, "budget_exceeded") and "0.50 are left" in response.json()["detail"]
    finish(worker, ana, id)
    assert ana.get("/me").json()["budget"]["availableUsd"] == 1.75  # the real cost
    user = admin.get("/admin/users", params={"q": "ana"}).json()["items"][0]
    assert (user["spentUsd"], user["reservedUsd"]) == (0.25, 0)
    settings = admin.get("/admin/settings").json()
    assert (settings["serviceKeyConfigured"], settings["spentUsd"], settings["reservedUsd"]) == (True, 0.25, 0)
    assert SERVICE not in str(settings)


def test_the_own_key_does_not_use_the_budget(with_key, service_key, worker):
    ana = with_key("ana", sponsored=True, budget_usd=2)
    finish(worker, ana, ask(ana, payWith="own_key"))
    assert ana.get("/me").json()["budget"]["availableUsd"] == 2


def test_many_requests_at_once_do_not_pass_the_total_budget(login, service_key, db):
    db.execute(text("update service_settings set total_budget_usd = 4"))
    db.commit()
    people = [login(f"user{i}", sponsored=True, budget_usd=100) for i in range(6)]
    with ThreadPoolExecutor(6) as pool:
        got = list(pool.map(lambda p: p.post("/extractions", json={"name": "a", "url": URL}).status_code, people))
    assert sorted(got) == [202, 202, 402, 402, 402, 402]


def test_a_key_deleted_while_it_waits(ana, worker):
    id = ask(ana)
    ana.delete("/me/provider-keys/anthropic")
    got = finish(worker, ana, id)
    assert (got["state"], got["error"]["code"], got["costUsd"]) == ("failed", "invalid_credential", 0)


# ---------------------------------------------------------------- accounts that end


@pytest.mark.parametrize("change", [{"active": False}, {"sponsored": False}])
def test_an_account_that_cannot_go_on(login, admin, service_key, worker, db, change):
    ana = login("ana", sponsored=True, budget_usd=10)
    running, waiting = ask(ana, "Slow"), ask(ana)
    run(worker, lambda: state(ana, running)["costUsd"])
    user = admin.get("/admin/users", params={"q": "ana"}).json()["items"][0]["id"]
    assert admin.patch(f"/admin/users/{user}", json=change).status_code == 200
    run(worker, lambda: not worker.jobs)
    states = dict(db.execute(select(Extraction.name, Extraction.state)).all())
    assert states == {"Slow": "cancelled", "Good": "cancelled"} and running != waiting


def test_a_deleted_account_leaves_only_the_money(with_key, admin, service_key, worker, db):
    ana = with_key("ana", sponsored=True, budget_usd=10)
    finish(worker, ana, ask(ana, payWith="service"))
    finish(worker, ana, ask(ana, "Mine", payWith="own_key"))
    ask(ana, "Slow", payWith="service")
    run(worker, lambda: worker.jobs and worker.jobs[0].cost)
    ask(ana, "Waits", payWith="service")
    assert ana.delete("/me").status_code == 204
    run(worker, lambda: not worker.jobs)
    rows = db.execute(select(Extraction.user_id, Extraction.name, Extraction.url, Extraction.state)).all()
    assert sorted(rows, key=str) == [(None, "", "", "cancelled"), (None, "", "", "completed")]
    assert admin.get("/admin/settings").json()["spentUsd"] == pytest.approx(0.35)
    for table in (Version, Fact, ProviderKey):
        assert db.scalar(select(func.count()).select_from(table)) == 0


def test_a_deleted_account_stops_the_one_with_its_own_key(ana, worker, db):
    ask(ana, "Slow")
    run(worker, lambda: worker.jobs and worker.jobs[0].cost)
    ana.delete("/me")
    run(worker, lambda: not worker.jobs)
    assert db.scalar(select(func.count()).select_from(Extraction)) == 0


def test_old_folders_are_deleted(worker):
    import os

    for name, days in (("old", 8), ("new", 1)):
        (worker.folder / name).mkdir()
        when = time.time() - days * 86400
        os.utime(worker.folder / name, (when, when))
    worker.tick()
    assert [f.name for f in worker.folder.iterdir()] == ["new"]
