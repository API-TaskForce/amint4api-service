"""Keys of the model provider (US4, FR-014)."""

import anthropic
import httpx
import pytest
from sqlalchemy import select, text

from amint4api_service.accounts import provider_keys
from amint4api_service.encryption import CannotDecrypt, decrypt, encrypt
from amint4api_service.models import ProviderKey, User

KEY = "sk-ant-api03-this-is-not-a-real-key-WXYZ"
PATH = "/me/provider-keys/anthropic"


def codes(response):
    return response.status_code, response.json()["code"]


@pytest.fixture
def provider(monkeypatch):
    """Instead of Anthropic. `provider.append(error)` makes it fail."""
    errors = []

    class Models:
        def retrieve(self, model):
            if errors:
                raise errors[-1]

    class Client:
        def __init__(self, **options):
            self.models = Models()

    monkeypatch.setattr(anthropic, "Anthropic", Client)
    return errors


def failure(kind, status):
    response = httpx.Response(status, request=httpx.Request("GET", "https://api.anthropic.com"))
    return kind("no", response=response, body=None)


def test_save_replace_and_delete(login, provider, db):
    ana = login("ana")
    assert ana.get("/me/provider-keys").json() == []
    response = ana.put(PATH, json={"key": f" {KEY}\n"})
    assert response.status_code == 200
    assert (response.json()["provider"], response.json()["last4"]) == ("anthropic", "WXYZ")
    assert ana.get("/me").json()["canExtractWith"] == ["own_key"]
    assert ana.put(PATH, json={"key": KEY[:-4] + "1234"}).json()["last4"] == "1234"
    listed = ana.get("/me/provider-keys")
    assert [k["last4"] for k in listed.json()] == ["1234"] and KEY[:-4] not in listed.text
    assert ana.delete(PATH).status_code == 204
    assert codes(ana.delete(PATH)) == (404, "not_found")
    assert ana.get("/me").json()["canExtractWith"] == []


def test_it_is_encrypted_and_only_for_its_owner(login, provider, db):
    login("ana").put(PATH, json={"key": KEY})
    row = db.scalar(select(ProviderKey))
    assert KEY.encode() not in row.ciphertext and b"sk-ant" not in row.ciphertext
    assert KEY not in str(db.execute(text("select provider_key::text from provider_key")).all())
    ana = db.scalar(select(User.id))
    assert provider_keys.read_key(db, ana) == KEY
    with pytest.raises(CannotDecrypt):  # copied to another account
        decrypt(row.ciphertext, "other:anthropic")
    assert encrypt("a", "b") != encrypt("a", "b")


@pytest.mark.parametrize(
    "error,expected",
    [
        (failure(anthropic.AuthenticationError, 401), (422, "invalid_provider_key")),
        (failure(anthropic.PermissionDeniedError, 403), (422, "invalid_provider_key")),
        (failure(anthropic.InternalServerError, 500), (503, "provider_unavailable")),
        (anthropic.APIConnectionError(request=httpx.Request("GET", "https://a")), (503, "provider_unavailable")),
    ],
)
def test_a_wrong_key_is_not_saved(login, provider, error, expected):
    ana = login("ana")
    ana.put(PATH, json={"key": KEY})
    provider.append(error)
    response = ana.put(PATH, json={"key": KEY[:-4] + "9999"})
    assert codes(response) == expected and KEY[:-4] not in response.text
    assert ana.get("/me/provider-keys").json()[0]["last4"] == "WXYZ"  # the previous one stays


def test_strange_keys_and_providers(login, provider):
    ana = login("ana")
    for key in ("", "short", KEY + "\r\nX-Other: 1", KEY + "ñ", "x" * 501):
        response = ana.put(PATH, json={"key": key})
        assert response.status_code == 422 and KEY not in response.text
    assert codes(ana.put("/me/provider-keys/openai", json={"key": KEY})) == (404, "not_found")


def test_nobody_tries_many_keys(login, provider):
    ana = login("ana")
    provider.append(failure(anthropic.AuthenticationError, 401))
    got = [ana.put(PATH, json={"key": KEY}).status_code for _ in range(21)]
    assert got == [422] * 20 + [429]


def test_providers(visitor):
    got = {p["id"]: (p["available"], p["models"]) for p in visitor.get("/providers").json()}
    assert got["anthropic"] == (True, ["claude-haiku-5-5"])
    assert [i for i, (available, _) in got.items() if available] == ["anthropic"]
