"""Datasheets, versions and collections of a user, and their exploration (US2 and US3)."""

import io
import uuid
import zipfile
from concurrent.futures import ThreadPoolExecutor

import pytest
from samples import SMALL, named
from sqlalchemy import func, select, update

from amint4api_service.models import CollectionDatasheet, Datasheet, Fact, User, Version


def codes(response):
    return response.status_code, response.json()["code"]


def upload(browser, name="Pigeon Mail", public=False):
    response = browser.post("/datasheets", json={"yaml": named(name)})
    assert response.status_code == 201, response.text
    if public:
        browser.patch(f"/datasheets/{response.json()['id']}", json={"visibility": "public"})
    return response.json()["id"]


def collect(browser, name, *datasheets, public=False):
    response = browser.post("/collections", json={"name": name, "visibility": "public" if public else "private"})
    assert response.status_code == 201, response.text
    for d in datasheets:
        assert browser.put(f"/collections/{response.json()['id']}/datasheets/{d}").status_code == 204
    return response.json()["id"]


def names(response):
    assert response.status_code == 200, response.text
    assert response.json()["total"] >= len(response.json()["items"])
    return [i["name"] for i in response.json()["items"]]


@pytest.fixture
def ana(login):
    return login("ana")


# ---------------------------------------------------------------- Datasheets


def test_upload(ana):
    response = ana.post("/datasheets", json={"yaml": SMALL})
    assert response.status_code == 201
    got = response.json()
    version = got["versions"][0]
    assert {k: got[k] for k in got.keys() - {"id", "updatedAt", "versions"}} == {
        "name": "Pigeon Mail",
        "owner": "ana",
        "visibility": "private",
        "url": "https://pigeon.example/pricing",
        "origin": "uploaded",
        "latestVersion": 1,
        "currency": "USD",
        "planCount": 2,
        "endpointCount": 2,
        "conflictCount": 0,
        "minPrice": 0,
        "maxPrice": 0,
        "costUsd": None,
        "icon": None,
        "collections": [],
    }
    assert (version["number"], version["valid"], version["incomplete"]) == (1, True, False)
    assert version["datasheetDate"] == "2026-12-01"
    assert ana.get(f"/datasheets/{got['id']}").json() == got


def test_an_invalid_one_is_refused_with_its_errors(ana):
    response = ana.post("/datasheets", json={"yaml": SMALL.replace("api_first", "x").replace("USD", "[1]")})
    assert codes(response) == (422, "invalid_datasheet") and len(response.json()["errors"]) == 2
    assert names(ana.get("/datasheets")) == []


def test_sizes(ana):
    assert codes(ana.post("/datasheets", json={"yaml": "#" * 1_000_001})) == (413, "too_large")
    assert codes(ana.post("/datasheets", json={"yaml": "#" * 8_000_001})) == (413, "too_large")
    in_pieces = ana.post("/datasheets", content=(b"#" * 1_000_000 for _ in range(10)))  # without its size
    assert codes(in_pieces) == (413, "too_large")


@pytest.mark.parametrize("end", ["\n", "\r\n", "\r"])
def test_the_text_is_not_touched(ana, end):
    text = ("\ufeff" + named("Señal ☎")).replace("\n", end) + end * 3
    id = ana.post("/datasheets", json={"yaml": text}).json()["id"]
    response = ana.get(f"/datasheets/{id}/versions/1/yaml")
    assert response.content == text.encode()
    assert response.headers["content-type"].startswith("application/yaml")
    assert response.headers["content-disposition"] == 'attachment; filename="senal-v1.yaml"'


def test_names(ana, login):
    first = upload(ana)
    assert codes(ana.post("/datasheets", json={"yaml": named("PIGEON mail")})) == (409, "name_taken")
    second = ana.post("/datasheets", json={"yaml": SMALL, "name": "Other"}).json()["id"]
    assert codes(ana.patch(f"/datasheets/{second}", json={"name": "pigeon MAIL"})) == (409, "name_taken")
    assert ana.patch(f"/datasheets/{first}", json={"name": " PIGEON "}).json()["name"] == "PIGEON"
    for wrong in ("", "  ", "a\nb", "x" * 201, None):
        assert ana.patch(f"/datasheets/{first}", json={"name": wrong}).status_code == 422
    upload(login("eva"))  # another user can repeat it


def test_versions(ana):
    id = upload(ana)
    changed = SMALL.replace("USD", "EUR").replace("/pricing", "/new")
    response = ana.post(f"/datasheets/{id}/versions", json={"yaml": changed + "scoring: 1\n"})
    assert response.status_code == 201
    assert response.json() | {"createdAt": ""} == {
        "number": 2,
        "origin": "uploaded",
        "valid": True,
        "incomplete": False,
        "datasheetDate": "2026-12-01",
        "costUsd": None,
        "createdAt": "",
        "errors": [],
        "warnings": ["unknown block `scoring`"],
        "conflicts": [],
        "evidence": {},
        "producedBy": None,
    }
    got = ana.get(f"/datasheets/{id}").json()
    assert (got["latestVersion"], got["currency"], got["url"]) == (2, "EUR", "https://pigeon.example/new")
    assert [v["number"] for v in got["versions"]] == [2, 1]
    assert ana.get(f"/datasheets/{id}/versions/1/yaml").text == SMALL
    assert ana.post(f"/datasheets/{id}/versions", json={"yaml": "a: 1"}).status_code == 422
    assert codes(ana.get(f"/datasheets/{id}/versions/3")) == (404, "not_found")
    assert len(names(ana.get("/datasheets"))) == 1  # once, and not once per version


def test_two_versions_at_once_have_different_numbers(ana):
    id = upload(ana)
    with ThreadPoolExecutor(6) as pool:
        got = list(pool.map(lambda _: ana.post(f"/datasheets/{id}/versions", json={"yaml": SMALL}), range(6)))
    assert sorted(r.json()["number"] for r in got) == [2, 3, 4, 5, 6, 7]


def add_facts(db, datasheet_id):
    version = db.scalar(select(Version).where(Version.datasheet_id == uuid.UUID(datasheet_id)))
    version.origin = "generated"
    version.produced_by = {"package": "2.6.1", "base_version": "2.6.0", "model": "claude-haiku-5-5"}
    evidence = [{"page_id": "S01", "url": "https://pigeon.example/pricing", "quote": "100 emails", "extractor": "x"}]
    for code, conflict in (("F1000", False), ("F002", True), ("F001", False)):
        data = {"id": code, "plan": "free", "metric": "emails", "values": [{"value": 100}], "evidence": evidence}
        db.add(Fact(version_id=version.id, code=code, kind="quota", conflict=conflict, data=data))
    db.commit()


def test_facts_and_conflicts(ana, visitor, db):
    id = upload(ana, public=True)
    assert ana.get(f"/datasheets/{id}/versions/1/facts").json() == []
    add_facts(db, id)
    facts = visitor.get(f"/datasheets/{id}/versions/1/facts").json()
    assert [f["code"] for f in facts] == ["F001", "F002", "F1000"]
    assert facts[0] == {
        "code": "F001",
        "kind": "quota",
        "plan": "free",
        "endpoint": None,
        "context": None,
        "metric": "emails",
        "values": [{"value": 100}],
        "conflict": False,
        "evidence": [{"url": "https://pigeon.example/pricing", "quote": "100 emails"}],
    }
    version = visitor.get(f"/datasheets/{id}/versions/1").json()
    assert version["conflicts"] == [facts[1]]
    assert version["producedBy"] == {"package": "2.6.1", "baseVersion": "2.6.0", "model": "claude-haiku-5-5"}


def test_delete_a_datasheet_and_nothing_else(ana, db):
    first, second = upload(ana), upload(ana, "Second")
    collection = collect(ana, "Both", first, second)
    add_facts(db, first)
    assert ana.delete(f"/datasheets/{first}").status_code == 204
    assert ana.get(f"/datasheets/{first}").status_code == 404
    assert [d["name"] for d in ana.get(f"/collections/{collection}").json()["datasheets"]] == ["Second"]
    assert db.scalar(select(func.count()).select_from(Fact)) == 0
    assert db.scalar(select(func.count()).select_from(Version)) == 1


def test_a_deleted_account_takes_its_content(ana, visitor, db):
    collect(ana, "Mine", upload(ana, public=True), public=True)
    assert ana.delete("/me").status_code == 204
    for table in (Datasheet, Version, CollectionDatasheet):
        assert db.scalar(select(func.count()).select_from(table)) == 0
    assert visitor.get("/users/ana").status_code == 404


# ---------------------------------------------------------------- collections


def test_a_datasheet_in_several_collections(ana):
    one, two = upload(ana, "One"), upload(ana, "Two")
    a, b = collect(ana, "A", one, two), collect(ana, "B", one)
    assert ana.put(f"/collections/{a}/datasheets/{one}").status_code == 204  # again: nothing changes
    got = ana.get(f"/collections/{a}").json()
    assert got["datasheetCount"] == 2 and [d["name"] for d in got["datasheets"]] == ["One", "Two"]
    assert ana.get(f"/datasheets/{one}").json()["collections"] == [{"id": a, "name": "A"}, {"id": b, "name": "B"}]
    assert names(ana.get("/datasheets", params={"collection": b})) == ["One"]

    assert ana.delete(f"/collections/{a}/datasheets/{one}").status_code == 204
    assert ana.delete(f"/collections/{a}/datasheets/{one}").status_code == 404
    assert ana.delete(f"/collections/{b}").status_code == 204
    assert ana.get(f"/collections/{b}").status_code == 404
    assert sorted(names(ana.get("/datasheets"))) == ["One", "Two"]


def test_change_a_collection(ana):
    id = collect(ana, "First")
    collect(ana, "Second")
    assert ana.get(f"/collections/{id}").json()["description"] is None
    changes = {"name": "New", "description": "Two\nlines", "visibility": "public"}
    got = ana.patch(f"/collections/{id}", json=changes).json()
    assert {k: got[k] for k in changes} == changes
    assert ana.patch(f"/collections/{id}", json={"description": ""}).json()["description"] is None
    assert codes(ana.patch(f"/collections/{id}", json={"name": "SECOND"})) == (409, "name_taken")
    assert codes(ana.post("/collections", json={"name": "second"})) == (409, "name_taken")


def test_only_own_datasheets_go_in_a_collection(ana, login):
    eva = login("eva")
    public = upload(eva, public=True)
    assert codes(ana.put(f"/collections/{collect(ana, 'A')}/datasheets/{public}")) == (404, "not_found")
    assert codes(eva.put(f"/collections/{collect(ana, 'B', public=True)}/datasheets/{public}")) == (404, "not_found")


def test_download_a_collection(ana, visitor):
    ids = [upload(ana, n, public=n != "Hidden one") for n in ("Señal", "Senal", "Hidden one")]
    id = collect(ana, "For everybody", *ids, public=True)

    def files(browser):
        response = browser.get(f"/collections/{id}/download")
        assert response.headers["content-type"] == "application/zip"
        assert response.headers["content-disposition"] == 'attachment; filename="for-everybody.zip"'
        with zipfile.ZipFile(io.BytesIO(response.content)) as archive:
            return {n: archive.read(n).decode() for n in archive.namelist()}

    assert set(files(ana)) == {"senal.yaml", "senal-2.yaml", "hidden-one.yaml"}
    assert set(files(visitor)) == {"senal.yaml", "senal-2.yaml"}
    assert set(files(visitor).values()) == {named("Señal"), named("Senal")}


# ---------------------------------------------------------------- explore


def test_search_and_filters(ana, login, visitor):
    eva = login("eva")
    upload(ana, "Télephone API", public=True)
    upload(ana, "Private phone")
    upload(eva, "100% Maps", public=True)
    collect(eva, "Mapping tools", public=True)

    def search(browser=visitor, **params):
        return sorted(names(browser.get("/datasheets", params=params)))

    assert search() == ["100% Maps", "Télephone API"]
    assert search(q="TELÉPH") == search(q="teleph ") == ["Télephone API"]
    assert search(q="%") == ["100% Maps"] and search(q="_") == []  # they are not wildcards
    assert search(q="phone") == ["Télephone API"]
    assert search(ana, q="phone") == ["Private phone", "Télephone API"]
    assert search(q="eva") == ["100% Maps"] == search(owner="EVA")
    assert search(owner="nobody") == [] == search(owner="ana", q="maps")
    assert search(origin="uploaded") == search() and search(origin="generated") == []
    assert names(visitor.get("/collections", params={"q": "mapping"})) == ["Mapping tools"]
    assert names(visitor.get("/collections", params={"owner": "ana"})) == []


def test_pages(ana, visitor):
    for i in range(5):
        upload(ana, f"Api {i}", public=True)
    found = [names(visitor.get("/datasheets", params={"limit": 2, "offset": o})) for o in (0, 2, 4, 6)]
    assert found == [["Api 4", "Api 3"], ["Api 2", "Api 1"], ["Api 0"], []]
    assert visitor.get("/datasheets", params={"limit": 2, "offset": 6}).json()["total"] == 5


def test_profile(ana, login, visitor):
    collect(ana, "Private")
    collect(ana, "Public", upload(ana, "One", public=True), upload(ana, "Two"), public=True)
    got = visitor.get("/users/ANA").json()
    assert got.pop("createdAt") and got == {"username": "ana", "publicDatasheets": 1, "publicCollections": 1}
    assert ana.get("/users/ana").json()["publicDatasheets"] == 1
    assert codes(visitor.get("/users/nobody")) == (404, "not_found")


# ---------------------------------------------------------------- administrator


def test_hide_and_show_again(ana, admin, visitor):
    datasheet = upload(ana, public=True)
    collection = collect(ana, "All", datasheet, public=True)
    for path in (f"/datasheets/{datasheet}", f"/collections/{collection}"):
        assert admin.patch("/admin" + path, json={"hidden": True}).status_code == 204
        assert visitor.get(path).status_code == admin.get(path).status_code == 404
        assert ana.get(path).status_code == 200
        ana.patch(path, json={"visibility": "private"})
        ana.patch(path, json={"visibility": "public"})  # its owner cannot undo it
        assert visitor.get(path).status_code == 404
        assert admin.patch("/admin" + path, json={"hidden": False}).status_code == 204
        assert visitor.get(path).status_code == 200


def test_references(admin, ana, db):
    id = upload(admin)
    path = f"/admin/datasheets/{id}/versions/1"
    assert admin.patch(path, json={"reference": True}).json()["origin"] == "reference"
    assert names(admin.get("/datasheets", params={"origin": "reference"})) == ["Pigeon Mail"]
    assert admin.patch(path, json={"reference": False}).json()["origin"] == "uploaded"
    add_facts(db, id)
    assert codes(admin.patch(path, json={"reference": True})) == (409, "generated_version")
    other = upload(ana, public=True)
    assert codes(admin.patch(f"/admin/datasheets/{other}/versions/1", json={"reference": True})) == (404, "not_found")
    assert codes(ana.patch(path, json={"reference": True})) == (403, "not_allowed")


# ---------------------------------------------------------------- strange values


def test_values_that_the_database_refuses(ana, visitor):
    for response in (
        visitor.get("/datasheets", params={"q": "a\x00b"}),
        visitor.get("/datasheets", params={"owner": "a\x00b"}),
        visitor.get("/datasheets", params={"offset": 10**30}),
        visitor.get("/users/a%00b"),
        visitor.post("/auth/login", json={"username": "a\x00b", "password": "x"}),
        ana.post("/collections", json={"name": "a", "description": "a\x00b"}),
        ana.post("/collections", content=b'{"name": "a", "description": "\\ud800"}'),
        ana.post("/datasheets", content=b'{"yaml": "\\ud800"}'),
    ):
        assert codes(response) == (422, "invalid_input"), response.request.url
    assert ana.get(f"/datasheets/{upload(ana)}/versions/{10**30}").status_code in (404, 422)


def test_a_disabled_account_disappears(ana, visitor, db):
    id = upload(ana, public=True)
    db.scalar(select(User)).active = False
    db.commit()
    assert names(visitor.get("/datasheets")) == []
    for path in (f"/datasheets/{id}", f"/datasheets/{id}/versions/1/yaml", "/users/ana"):
        assert visitor.get(path).status_code == 404


# ---------------------------------------------------------------- what the web shows


def test_the_facts_of_each_value(ana, db):
    text = SMALL.replace("price: 0", "price: 0  # F001").replace("max: 10}", "max: 10}  # F002, F1003")
    id = ana.post("/datasheets", json={"yaml": text}).json()["id"]
    assert ana.get(f"/datasheets/{id}/versions/1").json()["evidence"] == {}  # an uploaded one has no facts
    add_facts(db, id)
    evidence = ana.get(f"/datasheets/{id}/versions/1").json()["evidence"]
    assert evidence == {"/plans/free/price": ["F001"], "/plans/free/endpoints/~1send": ["F002", "F1003"]}


def test_icons_and_names_of_a_collection(ana, visitor):
    ids = [upload(ana, f"Api {i}", public=i != 1) for i in range(6)]
    first = ana.post("/collections", json={"name": "Mail", "icon": "mail", "visibility": "public"}).json()["id"]
    second = collect(ana, "Other", ids[0], public=True)
    third = ana.post("/collections", json={"name": "Maps", "icon": "map", "visibility": "public"}).json()["id"]
    ana.put(f"/collections/{third}/datasheets/{ids[2]}")
    for i in ids:
        ana.put(f"/collections/{first}/datasheets/{i}")
    assert ana.post("/collections", json={"name": "x", "icon": "skull"}).status_code == 422
    seen = {c["id"]: c for c in visitor.get("/collections").json()["items"]}
    assert (seen[first]["icon"], seen[second]["icon"]) == ("mail", "folder")
    assert seen[first]["datasheetNames"] == ["Api 0", "Api 2", "Api 3", "Api 4"]  # not the private one
    icons = {d["name"]: d["icon"] for d in visitor.get("/datasheets").json()["items"]}
    assert (icons["Api 0"], icons["Api 2"]) == ("mail", "map")  # the first one that is not a folder
    ana.patch(f"/collections/{first}", json={"visibility": "private"})
    assert visitor.get(f"/datasheets/{ids[3]}").json()["icon"] is None


def test_order(ana):
    for name in ("Beta", "alpha", "Gamma"):
        upload(ana, name)
        collect(ana, name)
    for path in ("/datasheets", "/collections"):
        assert names(ana.get(path)) == ["Gamma", "alpha", "Beta"]
        assert names(ana.get(path, params={"order": "name"})) == ["alpha", "Beta", "Gamma"]


def test_maximum_of_datasheets(ana, admin, db):
    admin.patch("/admin/settings", json={"maxDatasheetsPerUser": 1})
    id = upload(ana)
    assert codes(ana.post("/datasheets", json={"yaml": named("Second")})) == (409, "too_many_datasheets")
    request = {"name": "Second", "url": "https://example.com"}
    assert codes(ana.post("/extractions", json=request)) == (409, "too_many_datasheets")
    assert codes(ana.post("/extractions", json=request | {"datasheetId": id})) == (402, "no_provider_key")
    assert ana.post(f"/datasheets/{id}/versions", json={"yaml": SMALL}).status_code == 201


def test_list_of_what_is_hidden(ana, admin):
    datasheet, private = upload(ana, public=True), upload(ana, "Private")
    collection = collect(ana, "All", public=True)
    admin.patch(f"/admin/datasheets/{datasheet}", json={"hidden": True})
    admin.patch(f"/admin/collections/{collection}", json={"hidden": True})
    hidden = admin.get("/admin/hidden").json()
    assert [(h["kind"], h["id"], h["name"], h["owner"]) for h in hidden] == [
        ("collection", collection, "All", "ana"),
        ("datasheet", datasheet, "Pigeon Mail", "ana"),
    ]
    assert private not in str(hidden) and codes(ana.get("/admin/hidden")) == (403, "not_allowed")


def test_versions_saved_before_the_web(ana, db):
    from amint4api_service import cli

    id = upload(ana)
    db.execute(update(Version).values(endpoint_count=None, min_price=None, max_price=None))
    db.commit()
    assert ana.get(f"/datasheets/{id}").json()["endpointCount"] == 0
    cli.migrate()
    assert ana.get(f"/datasheets/{id}").json()["endpointCount"] == 2
