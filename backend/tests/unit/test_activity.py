"""What is told of an extraction while it runs. The pipeline is the real one: only the model and the pages are not."""

import json
from types import SimpleNamespace

import pytest
from amint4api import extraction, routing, snapshot
from amint4api.llm import LLMClient

from amint4api_service.extractions.activity import Activity


@pytest.fixture
def said(tmp_path, monkeypatch):
    for owner, name in ((LLMClient, "call"), (snapshot, "_page"), (snapshot, "apply_render")):
        monkeypatch.setattr(owner, name, getattr(owner, name))  # so that it is restored at the end
    found = []
    monkeypatch.setattr(LLMClient, "call", lambda *_, **__: SimpleNamespace(text='{"quote": "x"}', record=None))
    monkeypatch.setattr(snapshot, "_page", lambda source, folder: {**source, "ok": True})
    Activity(tmp_path, found.append).follow()
    return found


def call(stage, agent):
    LLMClient.call(None, "", stage=stage, agent=agent, prompt_version="x")


def test_the_pages_of_the_real_pipeline(said, tmp_path):
    sources = [{"id": f"S0{n}", "url": f"https://a.example/{n}"} for n in (1, 2)]
    (tmp_path / "sourcemap.json").write_text(json.dumps({"sources": sources}))
    snapshot.snapshot({"sources": sources}, "a", base=tmp_path / "snapshots", render=False)
    assert said[0] == {"action": "read_page", "url": said[0]["url"], "done": 0, "total": 2, "facts": None}
    assert (said[-1]["done"], len(said)) == (2, 4)

    call("S3", "route:S02")
    assert said[-1] == {"action": "choose_page", "url": "https://a.example/2", "done": 1, "total": 2, "facts": None}

    (tmp_path / "routing.json").write_text(json.dumps({"extractors": {"pricing": ["S01"], "quotas": ["S01", "S02"]}}))
    call("S4", "pricing:S01")
    call("S4", "quotas:S02")
    call("S4", "quotas:S02:repair")  # the same page again
    assert said[-1] == {"action": "find_quotas", "url": "https://a.example/2", "done": 2, "total": 3, "facts": 2}
    call("S5", "canonicalize")
    assert (said[-1]["action"], said[-1]["facts"]) == ("join_facts", 2)


def test_drafts(said):
    call("S6", "generate")
    call("S6", "fix:1")
    assert (said[-1]["action"], said[-1]["done"], said[-1]["total"]) == ("correct_datasheet", 1, 3)


def test_a_problem_does_not_stop_the_extraction(said):
    call("S4", "pricing:S01")  # without the file that says how many pages there are
    call("S9", "something new")
    assert said == []


def test_the_stages_use_what_is_followed():
    """If a new version of the pipeline changes this, the activity would stop being told without any error."""
    assert extraction.LLMClient is routing.LLMClient is LLMClient
    assert "apply_render" in snapshot.render_pages.__code__.co_names
