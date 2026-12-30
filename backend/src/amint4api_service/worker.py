"""Runs the extractions that wait, each one in its own process (research.md, R2).

The process does the work and says its stage and cost. The worker writes them in the database, looks for
cancellations, stops what lasts too long, and saves the result.
"""

import json
import logging
import os
import queue
import shutil
import signal
import subprocess
import sys
import threading
import time
import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path

from sqlalchemy import func, select, update
from sqlalchemy.exc import OperationalError

from .accounts.provider_keys import read_key
from .db import new_session
from .encryption import CannotDecrypt
from .extractions import store
from .extractions.service import turns
from .models import Extraction
from .service import current_settings
from .settings import get_settings

log = logging.getLogger(__name__)
RUNNER = [sys.executable, "-m", "amint4api_service.extractions.runner"]
TICK = 1.0  # seconds between two looks
HEARTBEAT = 10.0
WITHOUT_LIFE = timedelta(seconds=90)
GRACE = 60.0  # for the requests in progress, after asking a process to stop
GRACE_AT_THE_END = 20.0  # the same when the service stops. Docker waits 30 (compose.yaml)
KEEP_FAILED = timedelta(days=7)


@dataclass
class Job:
    id: uuid.UUID
    process: subprocess.Popen
    folder: Path
    deadline: float
    messages: queue.Queue = field(default_factory=queue.Queue)
    reader: threading.Thread | None = None
    stage: str | None = None
    cost: float = 0.0
    activity: dict | None = None
    end: dict | None = None
    stopping: str | None = None  # cancelled, timeout or shutdown
    kill_at: float = float("inf")
    written: tuple = ()
    written_at: float = float("-inf")

    def read(self) -> None:
        for line in self.process.stdout:
            try:
                self.messages.put(json.loads(line))
            except ValueError:
                log.warning("Extraction %s: a message cannot be read", self.id)

    def update(self) -> None:
        while not self.messages.empty():
            message = self.messages.get()
            if message.get("stage", self.stage) != self.stage:
                self.stage, self.activity = message["stage"], None
            self.activity = message.get("activity", self.activity)
            self.cost = max(self.cost, message.get("cost", 0.0))
            if "end" in message:
                self.end = message

    def stop(self, reason: str, grace: float) -> None:
        if self.stopping is None:
            self.stopping, self.kill_at = reason, time.monotonic() + grace
            try:
                self.process.stdin.write("cancel\n")
                self.process.stdin.flush()
            except OSError:
                pass  # it has just finished

    def kill(self) -> None:
        """With the browser that it opened."""
        try:
            if hasattr(os, "killpg"):
                os.killpg(self.process.pid, signal.SIGKILL)
            else:
                self.process.kill()
        except ProcessLookupError:
            pass

    def finished(self) -> bool:
        if self.process.poll() is None:
            return False
        self.reader.join(timeout=5)
        self.update()
        return True


def _environment() -> dict[str, str]:
    """The secrets of the service are not for the process that reads pages of others."""
    return {k: v for k, v in os.environ.items() if not k.startswith(("A4A_", "ANTHROPIC_"))}


class Worker:
    def __init__(self):
        self.jobs: list[Job] = []
        self.folder = get_settings().work_dir
        self.folder.mkdir(parents=True, exist_ok=True)
        self.cleaned_at = float("-inf")

    def tick(self) -> None:
        for job in list(self.jobs):
            if job.finished():
                self._save(job)
                self.jobs.remove(job)
            else:
                self._follow(job)
        self._mark_interrupted()
        while self._start_next():
            pass
        self._clean()

    # ------------------------------------------------------------ start

    def _start_next(self) -> bool:
        """True if there can be another one to start."""
        with new_session() as db:
            settings = current_settings(db, lock=True)
            running = db.scalar(select(func.count()).where(Extraction.state == "running"))
            if running >= settings.concurrent_extractions:
                return False
            ranked = turns().subquery()
            first = db.scalar(select(ranked.c.id).order_by(ranked.c.place).limit(1))
            row = first and db.scalar(select(Extraction).where(Extraction.id == first).with_for_update())
            if row is None or row.state != "waiting":  # none, or cancelled in this moment
                return False
            try:
                own = row.paid_by == "own_key"
                key, problem = read_key(db, row.user_id) if own else get_settings().service_key, "was deleted"
            except CannotDecrypt:
                key, problem = None, "cannot be read any more. Save it again"
            row.started_at = row.heartbeat_at = datetime.now(UTC)
            if not key:
                store.finish(row, "failed", 0, "invalid_credential", f"The key of the provider {problem}.")
                db.commit()
                return True
            row.state = "running"
            job = {
                "name": row.name,
                "url": row.url,
                "domains": row.domains,
                "max_cost_usd": float(row.limit_usd),
            }
            minutes = settings.extraction_max_minutes
            db.commit()
        try:
            self.jobs.append(self._launch(row.id, job, key, minutes))
            log.info("Extraction %s started", row.id)
        except OSError:
            log.exception("Extraction %s could not start", row.id)
            self._end(row.id, "failed", 0, "internal", "The extraction could not start.")
        return True

    def _launch(self, id: uuid.UUID, data: dict, key: str, minutes: int) -> Job:
        folder = self.folder / str(id)
        folder.mkdir(mode=0o700)
        data |= {"workdir": str(folder / "run"), "result": str(folder / "result.json"), "api_key": key}
        with (folder / "log.txt").open("wb") as output:
            process = subprocess.Popen(  # noqa: S603  a fixed command
                RUNNER,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=output,
                text=True,
                encoding="utf-8",
                env=_environment(),
                start_new_session=True,
            )
        job = Job(id, process, folder, deadline=time.monotonic() + minutes * 60)
        job.reader = threading.Thread(target=job.read, daemon=True)
        job.reader.start()
        try:
            process.stdin.write(json.dumps(data) + "\n")
            process.stdin.flush()
        except OSError:
            pass  # it died at once, and it is seen in the next look
        return job

    # ------------------------------------------------------------ follow

    def _follow(self, job: Job) -> None:
        now = time.monotonic()
        job.update()
        with new_session() as db:
            row = select(Extraction.cancel_requested_at).where(Extraction.id == job.id, Extraction.state == "running")
            found = db.execute(row).one_or_none()
            if found and (job.written != (job.stage, job.cost, job.activity) or now - job.written_at > HEARTBEAT):
                values = {
                    "stage": job.stage,
                    "activity": store.clean(job.activity),
                    "cost_usd": Decimal(str(job.cost)),
                    "heartbeat_at": datetime.now(UTC),
                }
                db.execute(
                    update(Extraction).where(Extraction.id == job.id, Extraction.state == "running").values(**values)
                )
                db.commit()
                job.written, job.written_at = (job.stage, job.cost, job.activity), now
        if found is None:  # its account was deleted
            job.kill()
        elif found.cancel_requested_at:
            job.stop("cancelled", GRACE)
        elif now > job.deadline:
            job.stop("timeout", GRACE)
        if now > job.kill_at:
            job.kill()

    def _mark_interrupted(self) -> None:
        """The ones of a worker that died. They are not repeated, because that costs money."""
        late = datetime.now(UTC) - WITHOUT_LIFE
        with new_session() as db:
            rows = db.scalars(
                select(Extraction)
                .where(Extraction.state == "running", Extraction.heartbeat_at < late)
                .with_for_update(skip_locked=True)
            )
            for row in rows:
                store.finish(row, "interrupted", float(row.cost_usd))
                log.warning("Extraction %s was interrupted", row.id)
            db.commit()

    # ------------------------------------------------------------ end

    def _save(self, job: Job) -> None:
        end = job.end or {}
        code, message = end.get("end"), end.get("message")
        if code == "result":
            if self._save_result(job):
                shutil.rmtree(job.folder, ignore_errors=True)
                return
            state, code, message = "failed", "internal", "The result could not be saved."
        elif code in (None, "cancelled") and job.stopping:
            state = {"cancelled": "cancelled", "timeout": "failed", "shutdown": "interrupted"}[job.stopping]
            code = "timeout" if job.stopping == "timeout" else None
            message = "The extraction passed the maximum time." if code else None
        else:
            state = "failed"
            if code in (None, "cancelled", "internal"):
                log.error("Extraction %s failed. See %s", job.id, job.folder / "log.txt")
                code, message = "internal", "The extraction failed inside the service."
        self._end(job.id, state, job.cost, code, message, store.failures([], end.get("failed_pages", [])), job.stage)
        log.info("Extraction %s: %s %s", job.id, state, code or "")

    def _end(self, id: uuid.UUID, *how) -> None:
        with new_session() as db:
            row = self._running(db, id)
            if row is not None:
                store.finish(row, *how)
                db.commit()

    def _save_result(self, job: Job) -> bool:
        try:
            result = json.loads((job.folder / "result.json").read_text(encoding="utf-8"))
            with new_session() as db:
                row = self._running(db, job.id)
                if row is not None:
                    store.save_result(db, row, result)
                    db.commit()
        except OperationalError:
            raise  # without the database it is tried again
        except Exception:
            log.exception("The result of the extraction %s could not be saved. It is in %s", job.id, job.folder)
            return False
        log.info("Extraction %s completed", job.id)
        return True

    @staticmethod
    def _running(db, id: uuid.UUID) -> Extraction | None:
        query = select(Extraction).where(Extraction.id == id, Extraction.state == "running")
        return db.scalar(query.with_for_update())

    def _clean(self) -> None:
        """The folders of the ones that failed are kept for some days, to know why."""
        if time.monotonic() - self.cleaned_at < 3600:
            return
        self.cleaned_at = time.monotonic()
        late = time.time() - KEEP_FAILED.total_seconds()
        for folder in self.folder.iterdir():
            if folder.stat().st_mtime < late and folder.name not in {str(j.id) for j in self.jobs}:
                shutil.rmtree(folder, ignore_errors=True)

    def shut_down(self) -> None:
        for job in self.jobs:
            job.stop("shutdown", GRACE_AT_THE_END)
        while self.jobs:
            for job in list(self.jobs):
                if time.monotonic() > job.kill_at:
                    job.kill()
                if job.finished():
                    self._save(job)
                    self.jobs.remove(job)
            time.sleep(0.1)


def run() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    stop = threading.Event()
    for name in ("SIGTERM", "SIGINT"):
        signal.signal(getattr(signal, name), lambda *_: stop.set())
    worker = Worker()
    log.info("Worker ready")
    while not stop.is_set():
        try:
            worker.tick()
        except OperationalError:
            log.warning("The database does not answer")
        stop.wait(TICK)
    log.info("Stopping")
    worker.shut_down()
