"""What an extraction is doing at this moment, so that whoever waits sees that it goes on.

The pipeline only tells when a stage starts and ends, and one can last ten minutes. This listens to its calls from
outside: the pipeline is not changed, and its version is fixed. Nothing here is invented, and if something fails the
extraction goes on without telling it.
"""

import functools
import json
import logging
import threading
from collections.abc import Callable
from pathlib import Path

from amint4api import snapshot
from amint4api.config import Settings
from amint4api.llm import LLMClient

log = logging.getLogger(__name__)

# By stage and agent of the pipeline. The web has a sentence for each one.
ACTIONS = {
    ("S1", "core"): "search_plans",
    ("S1", "rate_limits"): "search_limits",
    ("S1", "endpoints"): "search_endpoints",
    ("S1", "crawl"): "explore_site",
    ("S3", "route"): "choose_page",
    ("S4", "pricing"): "find_prices",
    ("S4", "quotas"): "find_quotas",
    ("S4", "rate_limits"): "find_rates",
    ("S4", "endpoints"): "find_endpoints",
    ("S5", "canonicalize"): "join_facts",
    ("S6", "generate"): "write_datasheet",
    ("S6", "fix"): "correct_datasheet",
}


class Activity:
    def __init__(self, workdir: Path, send: Callable[[dict], None]):
        self.workdir, self.send = workdir, send
        self.lock = threading.Lock()
        self.stage: str | None = None
        self.done, self.total, self.facts = 0, None, 0
        self.urls: dict[str, str] = {}

    def follow(self) -> None:
        call, read, render = LLMClient.call, snapshot._page, snapshot.apply_render

        @functools.wraps(call)
        def followed_call(client, prompt, *, stage, agent, **more):
            name, _, detail = agent.partition(":")
            action, page = ACTIONS.get((stage, name)), detail.partition(":")[0]
            self._tell(stage, action, page)
            result = call(client, prompt, stage=stage, agent=agent, **more)
            repeated = detail.endswith("repair") or detail == "compact" or name == "fix"
            facts = result.text.count('"quote"') if stage == "S4" and not repeated else 0
            self._tell(stage, action, page, done=not repeated, facts=facts)
            return result

        @functools.wraps(read)
        def followed_read(source, *more):
            self._tell("S2", "read_page", url=source["url"])
            page = read(source, *more)
            self._tell("S2", "read_page", url=source["url"], done=True)
            return page

        @functools.wraps(render)
        def followed_render(entry, *more):
            self._tell("S2 browser", "open_page", url=entry["url"], done=True)
            return render(entry, *more)

        LLMClient.call, snapshot._page, snapshot.apply_render = followed_call, followed_read, followed_render

    def _tell(self, stage, action, page="", url=None, done=False, facts=0) -> None:
        if action is None:
            return
        try:
            with self.lock:
                if stage != self.stage:
                    self.stage, self.done, self.total = stage, 0, self._total(stage)
                self.done += done
                self.facts += facts
                now = {
                    "action": action,
                    "url": url or self.urls.get(page),
                    "done": self.done,
                    "total": self.total,
                    "facts": self.facts if stage in ("S4", "S5") else None,
                }
            self.send(now)
        except Exception:
            log.exception("What the extraction does could not be told")

    def _total(self, stage: str) -> int | None:
        """How many things the stage has to do, from the files that the stages before it wrote."""
        if stage in ("S2", "S2 browser"):
            return len(self._read("sourcemap.json")["sources"])
        if stage == "S3":
            index = next(self.workdir.glob("snapshots/**/index.json"))
            pages = json.loads(index.read_text(encoding="utf-8"))["pages"]
            self.urls = {p["id"]: p["url"] for p in pages}
            return sum("error" not in p for p in pages)
        if stage == "S4":
            return sum(map(len, self._read("routing.json")["extractors"].values()))
        return Settings().generation.candidates if stage == "S6" else None

    def _read(self, name: str) -> dict:
        return json.loads((self.workdir / name).read_text(encoding="utf-8"))
