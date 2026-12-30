"""One extraction, in its own process: `python -m amint4api_service.extractions.runner`.

Its input is one line of JSON with the job and the key of the provider: other processes can read the arguments
and the environment of this one, but not its input. Then it listens: `cancel`, or the end of the input because
the worker died, stops the extraction before its next request.

It writes one line of JSON for each change of stage, cost or activity, and at the end `{"end": "result"}`, with the
result in a file, or `{"end": <code of the error>}`.
"""

import json
import os
import re
import sys
import threading
from dataclasses import asdict
from pathlib import Path

import amint4api
from amint4api.control import Control

from .activity import Activity

ERRORS = {
    amint4api.NoSourcesFound: "no_sources",
    amint4api.ProviderError: "provider_error",
    amint4api.InvalidCredential: "invalid_credential",
    amint4api.LimitReached: "limit_reached",
    amint4api.Cancelled: "cancelled",
}


def annotated(workdir: Path, result: amint4api.ExtractionResult) -> str | None:
    """When the pipeline removes something from the Datasheet, it writes it again without its comments, which say the
    facts of each value. The candidate it comes from still has them."""
    if re.search(r"#.*\bF\d{3,}\b", result.datasheet):
        return None
    try:
        chosen = json.loads((workdir / "validation.json").read_text(encoding="utf-8"))["chosen"]
        return (workdir / f"datasheet.c{chosen}.yaml").read_text(encoding="utf-8")
    except (OSError, ValueError, KeyError):
        return None  # a Datasheet without links to its facts is still a Datasheet


def main() -> None:
    # What the libraries print goes to the log, and only the messages go to the worker.
    messages = os.fdopen(os.dup(1), "w", encoding="utf-8", buffering=1)
    os.dup2(2, 1)
    sys.stdout.reconfigure(line_buffering=True)  # or it is lost if the process is killed
    job = json.loads(sys.stdin.readline())
    key = job.pop("api_key")
    cancel, lock = threading.Event(), threading.Lock()

    def send(**message) -> None:
        with lock:
            try:
                messages.write(json.dumps(message).replace(key, "***") + "\n")
            except OSError:  # the worker died
                cancel.set()

    def listen() -> None:
        sys.stdin.readline()
        cancel.set()

    # The pipeline tells the cost only at the end of each stage, and one can last ten minutes.
    count = Control.spend

    def spend(self: Control, cost_usd: float) -> None:
        count(self, cost_usd)
        send(cost=round(self.spent, 6))

    Control.spend = spend
    Activity(Path(job["workdir"]), lambda now: send(activity=now)).follow()
    threading.Thread(target=listen, daemon=True).start()
    try:
        result = amint4api.extract_datasheet(
            job["name"],
            job["url"],
            job["workdir"],
            domains=job["domains"],
            api_key=key,
            max_cost_usd=job["max_cost_usd"],
            on_progress=lambda p: send(stage=p.stage, cost=p.cost_usd),
            cancel=cancel,
        )
    except amint4api.ExtractionError as exc:
        pages = [{"url": p["url"], "reason": p["reason"]} for p in getattr(exc, "failed_pages", [])]
        send(end=ERRORS.get(type(exc), "internal"), message=str(exc), cost=exc.cost_usd, failed_pages=pages)
    else:
        found = asdict(result) | {"annotated": annotated(Path(job["workdir"]), result)}
        Path(job["result"]).write_text(json.dumps(found).replace(key, "***"), encoding="utf-8")
        send(end="result", cost=result.cost_usd)
    messages.flush()
    os._exit(0)  # without waiting for the thread that listens


if __name__ == "__main__":
    main()
