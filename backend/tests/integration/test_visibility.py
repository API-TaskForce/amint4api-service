"""Nobody sees the private content of another, in any operation of the contract (T015, SC-003).

The operations come from the contract. A new one that needs an input has to be added here, or the test fails.
"""

import re
import uuid
from datetime import UTC, datetime

import pytest
from contract.test_contract import DONE, EXPECTED
from samples import SMALL, named
from sqlalchemy import select

from amint4api_service.models import Extraction, ProviderKey, User

NOW = datetime.now(UTC)
SECRET = "Zanzibar"  # it is in everything private
BODIES = {
    "updateDatasheet": {"name": "Other"},
    "uploadVersion": {"yaml": SMALL},
    "updateCollection": {"name": "Other"},
    "adminModerateDatasheet": {"hidden": True},
    "adminModerateCollection": {"hidden": True},
    "adminMarkReference": {"reference": True},
    "createExtraction": {"name": "Api", "url": "https://example.com"},
}
WITH_ID = [n for n in DONE if re.search("datasheetId|collectionId|extractionId", EXPECTED[n][0])]
READS = [n for n in DONE if EXPECTED[n][1] == "get"]


@pytest.fixture
def world(login, visitor, db):
    """Ana has one private Datasheet and one private collection, also inside and outside of public ones."""
    ana, people = login("ana"), {"visitor": visitor, "eva": login("eva"), "root": login("root", role="admin")}

    def new(path, body):
        response = ana.post(path, json=body)
        assert response.status_code == 201, response.text
        return response.json()["id"]

    ids = {
        "private_datasheet": new("/datasheets", {"yaml": named(f"{SECRET} API")}),
        "public_datasheet": new("/datasheets", {"yaml": named("Open API")}),
        "private_collection": new("/collections", {"name": f"{SECRET} collection", "description": SECRET}),
        "public_collection": new("/collections", {"name": "Open collection", "visibility": "public"}),
    }
    ana.patch(f"/datasheets/{ids['public_datasheet']}", json={"visibility": "public"})
    for c in ("private_collection", "public_collection"):
        for d in ("private_datasheet", "public_datasheet"):
            assert ana.put(f"/collections/{ids[c]}/datasheets/{ids[d]}").status_code == 204
    owner = db.scalar(select(User.id).where(User.username == "ana"))
    extraction = Extraction(user_id=owner, name=SECRET, url="https://a.example", paid_by="own_key", limit_usd=1)
    db.add_all(
        [extraction, ProviderKey(user_id=owner, provider="anthropic", ciphertext=b"", last4="Zanz", checked_at=NOW)]
    )
    db.commit()
    ids["extraction"] = str(extraction.id)
    return ana, people, ids


def call(browser, name, datasheet, collection, extraction=None):
    path, method, operation = EXPECTED[name]
    values = {"datasheetId": datasheet, "collectionId": collection, "extractionId": extraction or uuid.uuid4()}
    path = path.format(**values, number=1, username="ana", userId=uuid.uuid4())
    body = {"json": BODIES[name]} if "requestBody" in operation else {}
    return browser.request(method, path, **body)


@pytest.mark.parametrize("name", WITH_ID)
def test_what_is_private_is_as_if_it_did_not_exist(world, name):
    ana, people, ids = world
    nothing = uuid.uuid4()
    for who, browser in people.items():
        got = call(browser, name, ids["private_datasheet"], ids["private_collection"], ids["extraction"])
        expected = call(browser, name, nothing, nothing)
        assert got.status_code in (401, 403, 404), who
        assert (got.status_code, got.content) == (expected.status_code, expected.content), who
    assert ana.get(f"/datasheets/{ids['private_datasheet']}").json()["name"] == f"{SECRET} API"
    assert ana.get(f"/collections/{ids['private_collection']}").json()["datasheetCount"] == 2
    assert ana.get(f"/extractions/{ids['extraction']}").json()["state"] == "waiting"


@pytest.mark.parametrize("name", READS)
def test_no_answer_mentions_what_is_private(world, name):
    _, people, ids = world
    for who, browser in people.items():
        got = call(browser, name, ids["public_datasheet"], ids["public_collection"])
        assert got.status_code in (200, 401, 403, 404), who
        for hidden in (SECRET, "Zanz", ids["extraction"], ids["private_datasheet"], ids["private_collection"]):
            assert hidden.encode() not in got.content, who


@pytest.mark.parametrize("name", [n for n in WITH_ID if EXPECTED[n][1] != "get" and not n.startswith("admin")])
def test_what_is_public_is_only_changed_by_its_owner(world, name):
    ana, people, ids = world
    for who, browser in people.items():
        got = call(browser, name, ids["public_datasheet"], ids["public_collection"])
        assert got.status_code == (401 if who == "visitor" else 404), who
    assert ana.get(f"/collections/{ids['public_collection']}").json()["datasheetCount"] == 2


def test_counts_and_searches(world):
    ana, people, ids = world
    for browser in people.values():
        assert browser.get(f"/collections/{ids['public_collection']}").json()["datasheetCount"] == 1
        assert browser.get("/collections").json()["items"][0]["datasheetCount"] == 1
        assert browser.get("/users/ana").json()["publicDatasheets"] == 1
        for path in ("/datasheets", "/collections"):
            assert browser.get(path).json()["total"] == 1
            assert browser.get(path, params={"q": SECRET}).json() == {"items": [], "total": 0}
        # Asking for a private collection does not say that it exists.
        params = {"collection": ids["private_collection"]}
        assert browser.get("/datasheets", params=params).json() == {"items": [], "total": 0}
    assert ana.get("/collections").json()["total"] == ana.get("/datasheets").json()["total"] == 2
