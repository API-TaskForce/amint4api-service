import pytest
from sqlalchemy.exc import OperationalError

from amint4api_service import service


def test_health(visitor, monkeypatch):
    assert visitor.get("/health").json() == {"status": "ok"}

    def broken():
        raise OperationalError("", {}, Exception())

    monkeypatch.setattr(service, "new_session", broken)
    response = visitor.get("/health")
    assert (response.status_code, response.json()) == (503, {"status": "degraded"})


def test_info(visitor):
    assert visitor.get("/info").json() == {
        "serviceVersion": "0.2.0",
        "pipelineVersion": "2.6.1",
        "model": "claude-haiku-5-5",
        "registrationOpen": True,
        "extractionLimitUsd": 1.5,
    }


def test_errors_have_one_format(visitor, monkeypatch):
    for response, status, code in (
        (visitor.get("/nothing"), 404, "not_found"),
        (visitor.post("/health"), 405, "method_not_allowed"),
        (visitor.post("/auth/login", content="{"), 422, "invalid_input"),
        (visitor.get("/me"), 401, "login_required"),
    ):
        assert response.headers["content-type"] == "application/problem+json"
        assert (response.status_code, response.json()["status"], response.json()["code"]) == (status, status, code)


def test_a_fault_says_nothing_about_the_inside(visitor, monkeypatch):
    def fault(db):
        raise RuntimeError("secret detail")

    monkeypatch.setattr(service, "current_settings", fault)
    response = visitor.get("/info")
    assert response.status_code == 500 and response.json()["code"] == "internal" and "secret" not in response.text


@pytest.mark.parametrize("key", ["", "short", "not base64 !", "AAAA"])
def test_a_wrong_secret_is_refused(key):
    from pydantic import ValidationError

    from amint4api_service.settings import Settings

    with pytest.raises(ValidationError):
        Settings(secret_key=key)
