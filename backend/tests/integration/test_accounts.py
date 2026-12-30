"""Accounts (US4, first part)."""

from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta

import pytest
from conftest import PASSWORD
from sqlalchemy import select, update

from amint4api_service.models import User, UserSession

ANA = {"username": "Ana", "email": "ana@example.com", "password": PASSWORD}


def codes(response):
    return response.status_code, response.json()["code"]


# ---------------------------------------------------------------- register and log in


def test_register_and_use_the_account(visitor):
    response = visitor.post("/auth/register", json=ANA)
    assert response.status_code == 201
    assert response.json() == {
        "username": "Ana",
        "email": "ana@example.com",
        "role": "user",
        "canExtractWith": [],
        "budget": None,
    }
    assert visitor.get("/me").json()["username"] == "Ana"
    cookie = response.headers["set-cookie"].lower()
    assert all(part in cookie for part in ("httponly", "secure", "samesite=lax", "path=/"))


def test_what_is_answered_is_already_saved(visitor, client, db):
    """The transaction ends before the answer, and not after it."""
    visitor.post("/auth/register", json=ANA)
    assert db.scalar(select(User.username)) == "Ana"


@pytest.mark.parametrize(
    "change,field",
    [
        ({"username": "ab"}, "username"),
        ({"username": "ana maria"}, "username"),
        ({"username": "a@b.c"}, "username"),
        ({"email": "nothing"}, "email"),
        ({"password": "short"}, "password"),
        ({"password": "x" * 201}, "password"),
        ({"role": "admin"}, "role"),
        ({"sponsored": True}, "sponsored"),
    ],
)
def test_invalid_registration(visitor, change, field):
    response = visitor.post("/auth/register", json=ANA | change)
    assert codes(response) == (422, "invalid_input") and response.json()["errors"][0].startswith(field)
    assert "short" not in response.text


@pytest.mark.parametrize(
    "change,code",
    [
        ({"email": "other@example.com", "username": "ANA"}, "username_taken"),
        ({"username": "other", "email": "ANA@example.com"}, "email_taken"),
    ],
)
def test_names_and_emails_are_unique_without_capitals(visitor, client, change, code):
    visitor.post("/auth/register", json=ANA)
    assert codes(client().post("/auth/register", json=ANA | change)) == (409, code)


def test_registration_can_be_closed(admin, visitor):
    assert admin.patch("/admin/settings", json={"registrationOpen": False}).status_code == 200
    assert codes(visitor.post("/auth/register", json=ANA)) == (403, "registration_closed")
    assert visitor.get("/info").json()["registrationOpen"] is False


@pytest.mark.parametrize("name", ["ana", "ANA", "ana@example.com", " Ana@Example.com "])
def test_log_in_by_name_or_email(login, client, name):
    login("ana")
    assert client().post("/auth/login", json={"username": name, "password": PASSWORD}).status_code == 200


def test_the_error_does_not_say_if_the_account_exists(login, visitor):
    login("ana")
    answers = [visitor.post("/auth/login", json={"username": u, "password": "wrong password"}) for u in ("ana", "bob")]
    assert answers[0].json() == answers[1].json() and codes(answers[0]) == (401, "wrong_credentials")


def test_log_out(login, client):
    ana = login("ana")
    token = ana.cookies["a4a_session"]
    assert ana.post("/auth/logout").status_code == 204
    thief = client()
    thief.cookies.set("a4a_session", token)
    assert thief.get("/me").status_code == ana.get("/me").status_code == 401


def test_the_token_is_not_stored(login, db):
    ana = login("ana")
    assert ana.cookies["a4a_session"] not in str(db.execute(select(UserSession.__table__)).all())


def test_sessions_expire(login, db):
    ana = login("ana")
    db.execute(update(UserSession).values(expires_at=datetime.now(UTC) - timedelta(seconds=1)))
    db.commit()
    assert ana.get("/me").status_code == 401


def test_used_sessions_last_longer(login, db):
    ana = login("ana")
    old = datetime.now(UTC) - timedelta(hours=2)
    db.execute(update(UserSession).values(last_used_at=old, expires_at=old + timedelta(days=1)))
    db.commit()
    ana.get("/me")
    assert db.scalar(select(UserSession.expires_at)) > datetime.now(UTC) + timedelta(days=29)


def test_repeated_log_ins_are_slowed_down(login, visitor, client):
    login("ana"), login("bob")
    wrong = {"username": "ana", "password": "wrong password"}
    assert [visitor.post("/auth/login", json=wrong).status_code for _ in range(10)] == [401] * 10
    assert codes(visitor.post("/auth/login", json={"username": "ANA", "password": PASSWORD})) == (
        429,
        "too_many_attempts",
    )
    assert client().post("/auth/login", json={"username": "bob", "password": PASSWORD}).status_code == 200


# ---------------------------------------------------------------- origin of the requests


@pytest.mark.parametrize(
    "origin,status",
    [
        ("https://evil.test", 403),
        ("null", 403),
        ("http://service.test", 403),
        ("https://service.test", 204),
        (None, 204),
    ],
)
def test_other_sites_cannot_act_for_the_user(login, origin, status):
    response = login("ana").post("/auth/logout", headers={"origin": origin} if origin else {})
    assert response.status_code == status


# ---------------------------------------------------------------- own account


def test_change_the_password(login, client):
    ana, other = login("ana"), client()
    other.post("/auth/login", json={"username": "ana", "password": PASSWORD})
    assert codes(ana.patch("/me", json={"currentPassword": "wrong password", "newPassword": "another password"})) == (
        401,
        "wrong_credentials",
    )
    assert ana.patch("/me", json={"currentPassword": PASSWORD, "newPassword": "another password"}).status_code == 200
    assert ana.get("/me").status_code == 200 and other.get("/me").status_code == 401  # the others are closed
    assert client().post("/auth/login", json={"username": "ana", "password": PASSWORD}).status_code == 401
    assert client().post("/auth/login", json={"username": "ana", "password": "another password"}).status_code == 200


def test_change_the_email(login):
    login("bob")
    ana = login("ana")
    assert (
        ana.patch("/me", json={"currentPassword": PASSWORD, "email": "new@example.com"}).json()["email"]
        == "new@example.com"
    )
    assert codes(ana.patch("/me", json={"currentPassword": PASSWORD, "email": "bob@example.com"})) == (
        409,
        "email_taken",
    )
    assert codes(ana.patch("/me", json={"currentPassword": PASSWORD, "email": None})) == (422, "invalid_input")
    assert ana.get("/me").json()["email"] == "new@example.com"


def test_delete_the_account(login, client, db):
    ana = login("ana")
    assert ana.delete("/me").status_code == 204 and ana.get("/me").status_code == 401
    assert db.scalar(select(User)) is None and db.scalar(select(UserSession)) is None


# ---------------------------------------------------------------- administration

ADMIN = [
    ("GET", "/admin/users"),
    ("POST", "/admin/users"),
    ("GET", "/admin/settings"),
    ("PATCH", "/admin/settings"),
    ("PATCH", "/admin/users/00000000-0000-0000-0000-000000000000"),
    ("DELETE", "/admin/users/00000000-0000-0000-0000-000000000000"),
]


@pytest.mark.parametrize("method,path", ADMIN)
def test_only_for_the_administrator(login, visitor, method, path):
    assert codes(visitor.request(method, path, json={})) == (401, "login_required")
    assert codes(login("ana").request(method, path, json={})) == (403, "not_allowed")


def test_create_and_list_accounts(admin, client):
    new = {"username": "reviewer", "email": "r@example.com", "password": PASSWORD, "sponsored": True, "budgetUsd": 10}
    created = admin.post("/admin/users", json=new)
    assert created.status_code == 201 and created.json()["budgetUsd"] == 10 and "password" not in created.text.lower()
    reviewer = client()
    me = reviewer.post("/auth/login", json={"username": "reviewer", "password": PASSWORD}).json()
    assert me["budget"] == {"totalUsd": 10, "spentUsd": 0, "reservedUsd": 0, "availableUsd": 10}
    listed = admin.get("/admin/users").json()
    assert [u["username"] for u in listed["items"]] == ["reviewer", "root"] and listed["total"] == 2
    assert [u["username"] for u in admin.get("/admin/users?q=R@EX").json()["items"]] == ["reviewer"]
    assert admin.get("/admin/users?q=%25").json()["total"] == 0  # % is a letter, not a pattern
    page = admin.get("/admin/users?limit=1&offset=1").json()
    assert [u["username"] for u in page["items"]] == ["root"] and page["total"] == 2
    assert codes(admin.post("/admin/users", json=new | {"email": "x@example.com"})) == (409, "username_taken")


def user_id(admin, name):
    return admin.get(f"/admin/users?q={name}").json()["items"][0]["id"]


def test_disable_an_account_takes_effect_at_once(admin, login, client):
    ana = login("ana")
    path = f"/admin/users/{user_id(admin, 'ana')}"
    assert admin.patch(path, json={"active": False}).json()["active"] is False
    assert ana.get("/me").status_code == 401
    assert client().post("/auth/login", json={"username": "ana", "password": PASSWORD}).status_code == 401
    admin.patch(path, json={"active": True})
    assert ana.get("/me").status_code == 401  # the old session does not come back
    assert client().post("/auth/login", json={"username": "ana", "password": PASSWORD}).status_code == 200


def test_reset_a_password(admin, login, client):
    ana = login("ana")
    admin.patch(f"/admin/users/{user_id(admin, 'ana')}", json={"password": "given by the admin"})
    assert ana.get("/me").status_code == 401
    assert client().post("/auth/login", json={"username": "ana", "password": "given by the admin"}).status_code == 200


def test_delete_an_account(admin, login):
    ana = login("ana")
    path = f"/admin/users/{user_id(admin, 'ana')}"
    assert admin.delete(path).status_code == 204 and ana.get("/me").status_code == 401
    assert codes(admin.delete(path)) == (404, "not_found")


def test_there_is_always_an_administrator(admin):
    path = f"/admin/users/{user_id(admin, 'root')}"
    for response in (
        admin.patch(path, json={"role": "user"}),
        admin.patch(path, json={"active": False}),
        admin.delete(path),
        admin.delete("/me"),
    ):
        assert codes(response) == (409, "last_admin")


def test_two_administrators_leaving_at_the_same_time(admin, login):
    with ThreadPoolExecutor(2) as pool:
        answers = list(pool.map(lambda c: c.delete("/me").status_code, [admin, login("other", role="admin")]))
    assert sorted(answers) == [204, 409]


def test_settings(admin):
    assert admin.get("/admin/settings").json() == {
        "registrationOpen": True,
        "totalBudgetUsd": 0,
        "extractionLimitUsd": 1.5,
        "extractionMaxMinutes": 45,
        "concurrentExtractions": 1,
        "maxDatasheetsPerUser": 200,
        "serviceKeyConfigured": False,
        "spentUsd": 0,
        "reservedUsd": 0,
    }
    assert admin.patch("/admin/settings", json={"totalBudgetUsd": 50}).json()["totalBudgetUsd"] == 50
    for bad in ({"totalBudgetUsd": -1}, {"extractionLimitUsd": 0}, {"concurrentExtractions": 0}, {"other": 1}):
        assert codes(admin.patch("/admin/settings", json=bad)) == (422, "invalid_input")


# ---------------------------------------------------------------- command


def test_command_to_create_the_administrator(app, client, monkeypatch, capsys):
    from amint4api_service import cli

    monkeypatch.setenv("A4A_ADMIN_PASSWORD", PASSWORD)
    arguments = ["create-admin", "--username", "root", "--email", "root@example.com"]
    cli.main(arguments)
    assert client().post("/auth/login", json={"username": "root", "password": PASSWORD}).json()["role"] == "admin"
    with pytest.raises(SystemExit, match="already in use"):
        cli.main(arguments)
    monkeypatch.setenv("A4A_ADMIN_PASSWORD", "short")
    with pytest.raises(SystemExit, match="password"):
        cli.main(["create-admin", "--username", "other", "--email", "o@example.com"])
    assert "short" not in capsys.readouterr().out
