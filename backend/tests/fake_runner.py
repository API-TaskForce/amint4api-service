"""The runner, with a pipeline that costs nothing. What it does depends on the name of the API."""

import json
import os
import sys
import time
from pathlib import Path
from types import SimpleNamespace

import amint4api
from amint4api.control import CancelStop, Control, LimitStop
from amint4api.llm import LLMClient
from samples import SMALL


def result(cost, **changes):
    evidence = [
        {"page_id": "S01", "url": "https://pigeon.example.com/pricing", "quote": "100 emails", "extractor": "x"}
    ]
    fact = {"kind": "quota", "plan": "free", "endpoint": None, "context": None, "metric": "emails", "period": None}
    fact |= {"values": [{"value": 100, "pages": ["S01"]}], "conflict": False, "evidence": evidence}
    fields = {
        "datasheet": SMALL,
        "valid": True,
        "errors": [],
        "warnings": ["a warning"],
        "facts": [
            fact | {"id": "F001"},
            fact | {"id": "F002", "conflict": True},
            fact | {"id": "F003", "window_conflict": ["a", "b"]},
        ],
        "conflicts": [],
        "incomplete": False,
        "failed_calls": [],
        "failed_pages": [],
        "cost_usd": cost,
        "seconds": 1.0,
        "package_version": "2.6.1",
        "base_version": "2.6.0",
        "model": "claude-haiku-5-5",
    }
    return amint4api.ExtractionResult(**fields | changes)


def write_files(workdir):
    (workdir / "snapshots/slow").mkdir(parents=True)
    pages = [{"id": f"S0{n}", "url": f"https://pigeon.example.com/{n}"} for n in (1, 2)]
    (workdir / "snapshots/slow/index.json").write_text(json.dumps({"pages": pages}))
    (workdir / "routing.json").write_text(json.dumps({"extractors": {"pricing": ["S01", "S02"]}}))


def fake(name, url, workdir, *, domains, api_key, max_cost_usd, on_progress, cancel):
    assert not any(k.startswith("A4A_") for k in os.environ), "secrets of the service"
    control = Control(api_key=api_key, max_cost_usd=max_cost_usd, on_progress=on_progress, cancel=cancel)
    print("noise of a library")
    control.report("discovery", "started")
    control.spend(0.1)
    control.report("discovery", "finished")
    control.report("extraction", "started")
    kind = name.split()[0]
    if kind == "Empty":
        raise amint4api.NoSourcesFound("Nothing", [{"url": "https://a.example", "reason": "HTTP 403"}], 0.1)
    if kind == "Refused":
        raise amint4api.InvalidCredential(f"The key {api_key} is refused")
    if kind == "Provider":
        raise amint4api.ProviderError("Down", 0.1)
    if kind == "Fault":
        raise RuntimeError("fault")
    if kind == "Deaf":  # it does not obey
        time.sleep(600)
    if kind == "Slow":  # one of the two pages with prices was read
        write_files(Path(workdir))
        LLMClient.call(None, "", stage="S3", agent="route:S01", prompt_version="")
        LLMClient.call(None, "", stage="S4", agent="pricing:S01", prompt_version="")
    try:
        while kind == "Slow":
            control.check()
            time.sleep(0.05)
        while kind == "Expensive":
            control.spend(0.25)
            control.check()
    except CancelStop:
        raise amint4api.Cancelled("Cancelled", control.spent) from None
    except LimitStop:
        raise amint4api.LimitReached("Limit", control.spent) from None
    if kind == "Pruned":  # as the pipeline does when it removes something
        Path(workdir).mkdir(parents=True)
        (Path(workdir) / "validation.json").write_text('{"chosen": 2}')
        (Path(workdir) / "datasheet.c2.yaml").write_text(SMALL.replace("price: 0", "price: 0  # F001"))
    if kind == "Partial":
        calls = [{"stage": "S4", "url": "https://a.example", "reason": f"bad\x00 {api_key}"}]
        text = SMALL + "# \x00 \ud800\n"
        return result(0.3, valid=False, errors=["an error"], incomplete=True, failed_calls=calls, datasheet=text)
    return result(0.25)


if __name__ == "__main__":
    amint4api.extract_datasheet = fake
    LLMClient.call = lambda *_, **__: SimpleNamespace(text='{"facts": [{"quote": "a"}, {"quote": "b"}]}')
    from amint4api_service.extractions import runner

    sys.exit(runner.main())
