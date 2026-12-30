"""The runs that were done before the service, such as the ones of the paper."""

import json
import shutil
from pathlib import Path

import pytest

from amint4api_service.import_runs import import_runs

RUNS = Path(__file__).parents[3] / "frontend/e2e/fixtures/runs"


@pytest.fixture
def collections(tmp_path):
    file = tmp_path / "collections.json"
    file.write_text(json.dumps([{"name": "Mail", "icon": "mail", "apis": ["pigeon", "other"]}]))
    return file


def test_import(login, visitor, collections):
    paper = login("jcis2027")
    import_runs(RUNS, "JCIS2027", collections, public=True)
    [found] = visitor.get("/datasheets").json()["items"]
    assert (found["name"], found["owner"], found["origin"], found["icon"]) == (
        "Pigeon Mail",
        "jcis2027",
        "generated",
        "mail",
    )
    version = visitor.get(f"/datasheets/{found['id']}/versions/1").json()
    assert version["producedBy"] == {"package": "2.6.0", "baseVersion": "2.6.0", "model": "claude-haiku-5-5"}
    assert version["createdAt"].startswith("2026-12-01") and [c["code"] for c in version["conflicts"]] == ["F001"]
    assert version["evidence"]["/plans/cloud_1m/price"] == ["F002"]
    assert paper.get("/extractions").json()["total"] == 0  # they are not extractions of the service


def test_again_repeats_nothing(login, visitor, collections):
    login("jcis2027")
    import_runs(RUNS, "jcis2027", collections, public=True)
    import_runs(RUNS, "jcis2027", collections)  # and now private
    assert visitor.get("/datasheets").json()["total"] == visitor.get("/collections").json()["total"] == 0
    import_runs(RUNS, "jcis2027", public=True)
    [found] = visitor.get("/datasheets").json()["items"]
    assert found["latestVersion"] == 1


def test_cost(login, visitor, tmp_path):
    """The search of pages of these runs was done before, in others: it is part of their cost."""
    login("jcis2027")
    for run in ("20261201T100000Z-run", "20261201T110000Z-run", "20261201T120000Z-run"):
        folder = tmp_path / "2.6.0/pigeon" / run
        shutil.copytree(RUNS / "2.6.0/pigeon/20261201T100000Z-run", folder)
        made = json.loads((folder / "run.json").read_text())
        # Nobody knows what the search of the last one cost.
        made["discovery_reused_from"] = "lost" if "T12" in run else "search"
        (folder / "run.json").write_text(json.dumps(made))
    search = tmp_path / "2.4.0/pigeon/search"
    search.mkdir(parents=True)
    calls = [{"stage": "S1", "cost_usd": 0.2}, {"stage": "S1", "cost_usd": 0.3}, {"stage": "S4", "cost_usd": 9}]
    (search / "run.json").write_text(json.dumps({"calls": calls}))
    import_runs(tmp_path, "jcis2027", None, True, ["2.6.0"])
    [item] = visitor.get("/datasheets").json()["items"]
    assert item["costUsd"] is None
    versions = visitor.get(f"/datasheets/{item['id']}").json()["versions"]
    assert [v["costUsd"] for v in versions] == [None, 0.6, 0.6]


def test_only_a_version_of_the_pipeline(login):
    login("jcis2027")
    with pytest.raises(SystemExit, match="no runs"):
        import_runs(RUNS, "jcis2027", pipelines=["2.5.0"])


def test_mistakes(app, tmp_path):
    with pytest.raises(SystemExit, match="no runs"):
        import_runs(tmp_path, "nobody")
    with pytest.raises(SystemExit, match="does not exist"):
        import_runs(RUNS, "nobody")
