"""Puts runs of the pipeline that were done before, such as the ones of the paper, in the catalogue of a user.

    amint4api-service import-runs FOLDER --owner jcis2027 [--pipeline 2.6.0] [--collections FILE] [--public]

The runs of one API are the versions of one Datasheet, by date. Each one keeps its facts and the version of the pipeline
that made it, and its cost. What is already there is not repeated, so it can be done again.
"""

import json
import sys
from dataclasses import asdict
from datetime import datetime
from pathlib import Path

from amint4api.api import _result  # the same reading as the one of a new extraction; the version is fixed
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from . import acm2yaml
from .catalogue.service import by_username, free_name
from .db import new_session
from .extractions.runner import annotated
from .extractions.store import add_generated_version
from .models import Collection, CollectionDatasheet, Datasheet, User, Version

RUN = Version.produced_by["run"].astext  # where a version says which run it is


def _runs(folder: Path, pipelines: list[str]) -> dict[str, list[Path]]:
    """By API, with the oldest first. Folders: version of the pipeline, API and run."""
    found: dict[str, list[Path]] = {}
    for file in (f for name in pipelines or ["*"] for f in folder.glob(f"{name}/*/*/run.json")):
        if (file.parent / "datasheet.yaml").exists() and (file.parent / "registry.json").exists():
            found.setdefault(file.parent.parent.name, []).append(file.parent)
    return {api: sorted(runs, key=lambda r: r.name) for api, runs in sorted(found.items())}


def _searches(folder: Path, api: str, made: dict) -> list[float | None]:
    """What cost the searches of pages that were done before, in other runs, and that this run used."""
    found: list[float | None] = []
    for run in filter(None, (made.get("discovery_reused_from") or "").split(",")):
        file = next(folder.glob(f"*/{api}/{run}/run.json"), None)
        calls = json.loads(file.read_text(encoding="utf-8"))["calls"] if file else []
        found.append(sum(c.get("cost_usd") or 0 for c in calls if c["stage"] == "S1") if file else None)
    return found


def import_runs(
    folder: Path, owner: str, collections: Path | None = None, public: bool = False, pipelines: list[str] = ()
) -> None:
    runs = _runs(folder, pipelines)
    if not runs:
        sys.exit(f"There are no runs in {folder}.")
    visibility = "public" if public else "private"
    with new_session() as db:
        user = db.scalar(select(User).where(by_username(owner)))
        if user is None:
            sys.exit(f"The user {owner} does not exist.")
        items = {api: _datasheet(db, user, folder, api, folders) for api, folders in runs.items()}
        for item in items.values():
            item.visibility = visibility
        for data in json.loads(collections.read_text(encoding="utf-8")) if collections else []:
            _collection(db, user, data, [items[a] for a in data["apis"] if a in items], visibility)
        db.commit()
    print(f"{len(items)} Datasheets with {sum(map(len, runs.values()))} versions in the catalogue of {owner}.")


def _datasheet(db: Session, user: User, root: Path, api: str, folders: list[Path]) -> Datasheet:
    known = dict(
        db.execute(
            select(RUN, Version.datasheet_id)
            .join(Datasheet, Datasheet.id == Version.datasheet_id)
            .where(Datasheet.owner_id == user.id, RUN.startswith(f"{api}/", autoescape=True))
        ).all()
    )
    item = db.get_one(Datasheet, next(iter(known.values()))) if known else None
    for folder in folders:
        run = f"{api}/{folder.name}"
        if run in known:
            continue
        result, made = _result(folder), json.loads((folder / "run.json").read_text(encoding="utf-8"))
        searches = _searches(root, api, made)
        if item is None:
            header = acm2yaml.parse(result.datasheet)
            item = Datasheet(owner_id=user.id, name=free_name(db, user.id, header.name or api), url=header.url)
            db.add(item)
            db.flush()
        package = made["pipeline_version"]
        fields = asdict(result) | {
            "package_version": package,
            "base_version": made.get("base_version") or package.split(".dev")[0],
            "annotated": annotated(folder, result),
            # Without one of its searches the cost would be lower than the real one.
            "cost_usd": None if None in searches else result.cost_usd + sum(searches),
        }
        version = add_generated_version(db, item, fields, created_at=datetime.fromisoformat(made["started_utc"]))
        version.produced_by = version.produced_by | {"run": run}
        db.flush()
    return item


def _collection(db: Session, user: User, data: dict, items: list[Datasheet], visibility: str) -> None:
    query = select(Collection).where(
        Collection.owner_id == user.id, func.lower(Collection.name) == data["name"].lower()
    )
    found = db.scalar(query) or Collection(owner_id=user.id, name=data["name"])
    found.description, found.icon, found.visibility = data.get("description"), data.get("icon", "folder"), visibility
    db.add(found)
    db.flush()
    inside = set(
        db.scalars(select(CollectionDatasheet.datasheet_id).where(CollectionDatasheet.collection_id == found.id))
    )
    db.add_all(CollectionDatasheet(collection_id=found.id, datasheet_id=i.id) for i in items if i.id not in inside)
