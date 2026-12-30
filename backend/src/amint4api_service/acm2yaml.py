"""Validation of a Datasheet written in ACM2YAML 0.3 (research.md, R9).

It checks the structure: header, units, periods, and references between plans and limits. What it does not
know is a warning and not an error. The text can come from anybody, so its size is measured before building it.
"""

import datetime as dt
import math
import re
from dataclasses import dataclass, field

import yaml

from .errors import ApiError

MAX_BYTES = 1_000_000
MAX_ELEMENTS = 200_000  # with the aliases expanded: a small file could grow without end
MAX_DEPTH = 50
MAX_ERRORS = 100
LANGUAGE = "0.3"
HEADER = ("associated_saas", "type", "url", "syntax_version", "date", "currency", "consumption_units")
BLOCKS = {*HEADER, "capacity", "max_power", "plans", "conflicts", "extensions", "metadata"}
TYPES = ("api_first", "full_saas", "partial_saas")
PERIODS = {"SECOND", "MIN", "MINUTE", "HOUR", "DAY", "WEEK", "MONTH", "YEAR"}
WINDOWS = ("rolling", "fixed_utc_midnight", "fixed_billing_cycle")
_Loader = getattr(yaml, "CSafeLoader", yaml.SafeLoader)
_LONG_NUMBER = re.compile(r"[-+0-9._:a-fA-Fx]{100,}")


@dataclass
class Parsed:
    name: str = ""
    url: str | None = None
    date: dt.date | None = None
    currency: str | None = None
    plan_count: int = 0
    endpoint_count: int = 0
    conflict_count: int = 0
    min_price: float | None = None
    max_price: float | None = None
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def check(text: str) -> Parsed:
    """Raises an error of the API if it is not a valid Datasheet."""
    if len(text.encode()) > MAX_BYTES:
        raise ApiError(413, "too_large", "A Datasheet can have up to 1 MB.")
    parsed = parse(text)
    if parsed.errors:
        shown = parsed.errors[:MAX_ERRORS]
        if len(parsed.errors) > MAX_ERRORS:
            shown.append(f"and {len(parsed.errors) - MAX_ERRORS} more")
        raise ApiError(422, "invalid_datasheet", f"It is not a valid Datasheet of ACM2YAML {LANGUAGE}.", shown)
    return parsed


def parse(text: str) -> Parsed:
    try:
        _measure(text)
        document = yaml.load(text, Loader=_Loader)  # noqa: S506  it is a safe loader
    except yaml.MarkedYAMLError as exc:
        place = f" (line {exc.problem_mark.line + 1})" if exc.problem_mark else ""
        return Parsed(errors=[f"the YAML cannot be read: {exc.problem or exc.context}{place}"])
    except (yaml.YAMLError, ValueError, OverflowError) as exc:
        return Parsed(errors=[f"the YAML cannot be read: {str(exc).splitlines()[0][:200]}"])
    if not isinstance(document, dict):
        return Parsed(errors=["the document must have fields, and it is a list, a text or empty"])
    return _Check(document).result


def _measure(text: str) -> None:
    """Goes through the text without building anything."""
    total, open_nodes, anchors, documents = 0, [], {}, 0

    def close(anchor, size):
        if anchor:
            anchors[anchor] = size
        if open_nodes:
            open_nodes[-1][1] += size

    for event in yaml.parse(text, Loader=_Loader):
        size = 0
        if isinstance(event, yaml.DocumentStartEvent):
            documents += 1
            if documents > 1:
                raise ValueError("there is more than one document")
        elif isinstance(event, yaml.AliasEvent):
            if event.anchor not in anchors:
                raise ValueError(f"the alias `{event.anchor[:50]}` is not defined before, or contains itself")
            size = anchors[event.anchor]
            close(None, size)
        elif isinstance(event, yaml.ScalarEvent):
            if event.implicit[0] and _LONG_NUMBER.fullmatch(event.value):
                raise ValueError("there is a number with more than 100 digits")
            size = 1
            close(event.anchor, size)
        elif isinstance(event, yaml.CollectionStartEvent):
            anchors.pop(event.anchor, None)
            open_nodes.append([event.anchor, 1])
            size = 1
            if len(open_nodes) > MAX_DEPTH:
                raise ValueError(f"there are more than {MAX_DEPTH} levels")
        elif isinstance(event, yaml.CollectionEndEvent):
            close(*open_nodes.pop())
        total += size
        if total > MAX_ELEMENTS:
            raise ValueError(f"there are more than {MAX_ELEMENTS:,} elements")


def _show(value) -> str:
    if isinstance(value, (dict, list)):
        return "a block" if isinstance(value, dict) else "a list"
    text = str(value)
    return f"`{text[:60]}…`" if len(text) > 60 else f"`{text}`"


def _is_text(value) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _is_number(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


class _Check:
    def __init__(self, document: dict):
        self.document = document
        self.result = Parsed()
        self.error = self.result.errors.append
        self.header()
        self.limits = {
            "quota": self.limit_block("capacity"),
            "rate": self.limit_block("max_power"),
        }
        self.plans()
        self.numbers()
        for block in document.keys() - BLOCKS:
            self.result.warnings.append(f"unknown block {_show(block)}")
        self.result.warnings.sort()

    def header(self) -> None:
        d, r = self.document, self.result
        for name in HEADER:
            if d.get(name) is None:
                self.error(f"the field `{name}` is missing")
        for name in ("associated_saas", "url", "currency"):
            if d.get(name) is not None and not _is_text(d[name]):
                self.error(f"`{name}` must be a text")
        if _is_text(d.get("url")) and not re.match(r"https?://[^\s/]", d["url"].strip()):
            self.error("`url` must start with http:// or https://")  # somebody will click on it
        if d.get("type") is not None and d["type"] not in TYPES:
            self.error(f"`type` must be one of: {', '.join(TYPES)}")
        if d.get("syntax_version") is not None and str(d["syntax_version"]) != LANGUAGE:
            self.error(f"`syntax_version` must be {LANGUAGE}")
        date = d.get("date")
        if isinstance(date, str):
            try:
                date = dt.date.fromisoformat(date)
            except ValueError:
                date = "wrong"
        if isinstance(date, dt.datetime):
            date = date.date()
        if date is not None and not isinstance(date, dt.date):
            self.error("`date` must be a date, such as 2026-12-31")
        units = d.get("consumption_units")
        if units is not None and not (isinstance(units, list) and all(_is_text(u) for u in units)):
            self.error("`consumption_units` must be a list of texts")
            units = None
        self.units = set(units or [])
        if not r.errors:
            r.name, r.url, r.date, r.currency = d["associated_saas"].strip(), d["url"].strip(), date, d["currency"]

    def block(self, name: str) -> dict:
        value = self.document.get(name)
        if value is None:
            return {}
        if not isinstance(value, dict):
            self.error(f"`{name}` must have a name for each element")
            return {}
        return value

    def unit(self, where: str, unit) -> None:
        if not isinstance(unit, str) or unit not in self.units:
            self.error(f"{where}: the unit {_show(unit)} is not in `consumption_units`")

    def limit_block(self, name: str) -> set:
        limits = self.block(name)
        for key, limit in limits.items():
            where = f"{name} {_show(key)}"
            if not isinstance(limit, dict):
                self.error(f"{where}: it must have a value, a unit and a period")
                continue
            if not _is_number(limit.get("value")) and not _is_text(limit.get("value")):
                self.error(f"{where}: `value` must be a number or a text")
            self.unit(where, limit.get("unit"))
            period = limit.get("period")
            if not isinstance(period, dict) or str(period.get("unit")).upper() not in PERIODS:
                self.error(f"{where}: `period` needs a value and one of these units: {', '.join(sorted(PERIODS))}")
            elif not _is_number(period.get("value")):
                self.error(f"{where}: the value of `period` must be a number")
            if limit.get("window_type") is not None and limit["window_type"] not in WINDOWS:
                self.error(f"{where}: `window_type` must be one of: {', '.join(WINDOWS)}")
        return set(limits)

    def references(self, where: str, node: dict) -> None:
        for kind, block in (("quota", "capacity"), ("rate", "max_power")):
            names = node.get(kind)
            if names is None:
                continue
            for name in names if isinstance(names, list) else [names]:
                if isinstance(name, (dict, list)) or name not in self.limits[kind]:
                    self.error(f"{where}: the {kind} {_show(name)} is not in `{block}`")

    def plans(self) -> None:
        if self.document.get("plans") is None:
            self.error("the block `plans` is missing")
        plans = self.block("plans")
        self.result.plan_count = len(plans)
        for name, plan in plans.items():
            where = f"plan {_show(name)}"
            if not isinstance(plan, dict):
                self.error(f"{where}: it must have a price")
                continue
            if not _is_number(plan.get("price")) and not _is_text(plan.get("price")):
                self.error(f"{where}: `price` must be a number or a text, such as custom")
            self.references(where, plan)
            endpoints = plan.get("endpoints")
            if endpoints is not None and not isinstance(endpoints, dict):
                self.error(f"{where}: `endpoints` must have a name for each one")
                continue
            for path, endpoint in (endpoints or {}).items():
                self.endpoint(f"{where}, endpoint {_show(path)}", endpoint)

    def numbers(self) -> None:
        """What the cards of the lists show."""
        plans = [p for p in self.block("plans").values() if isinstance(p, dict)]
        endpoints = [p["endpoints"] for p in plans if isinstance(p.get("endpoints"), dict)]
        prices = [p["price"] for p in plans if _is_number(p.get("price")) and math.isfinite(p["price"])]
        conflicts = self.document.get("conflicts")
        self.result.endpoint_count = len({path for paths in endpoints for path in paths})
        self.result.conflict_count = len(conflicts) if isinstance(conflicts, (list, dict)) else 0
        if prices:
            self.result.min_price, self.result.max_price = min(prices), max(prices)

    def endpoint(self, where: str, endpoint) -> None:
        if endpoint is None:
            return
        if not isinstance(endpoint, dict):
            self.error(f"{where}: it must have a quota, a rate or a workload")
            return
        self.references(where, endpoint)
        workload = endpoint.get("workload")
        if isinstance(workload, dict):
            self.unit(where, workload.get("unit"))
        elif workload is not None:
            self.error(f"{where}: `workload` must have a unit")
        for alias, inside in endpoint.items():
            if alias not in ("quota", "rate", "workload") and isinstance(inside, dict):
                self.references(f"{where}, {_show(alias)}", inside)


# ---------------------------------------------------------------- evidence

_CODE = re.compile(r"\bF\d{3,}\b")


def _pointer(*path) -> str:
    """JSON Pointer (RFC 6901)."""
    return "".join("/" + str(p).replace("~", "~0").replace("/", "~1") for p in path)


def evidence(text: str) -> dict[str, list[str]]:
    """The facts behind each value of a generated Datasheet, by the place of the value. The pipeline writes them in
    the comments of its lines."""
    try:
        _measure(text)
        root = yaml.compose(text, Loader=_Loader)
    except (yaml.YAMLError, ValueError):
        return {}
    lines, found = text.splitlines(), {}

    def children(node):
        pairs = node.value if isinstance(node, yaml.MappingNode) else []
        return [(k.value, k, v) for k, v in pairs if isinstance(k, yaml.ScalarNode)]

    def add(path, key, value) -> None:
        first, end = key.start_mark.line, value.end_mark
        # A block ends where the next one starts, so that line is not of this one.
        last = end.line if end.line > first and end.column <= key.start_mark.column else end.line + 1
        codes = _CODE.findall("\n".join(lines[first:last]))
        if codes:
            found[_pointer(*path)] = list(dict.fromkeys(codes))

    for block, _, content in children(root):
        if block in ("capacity", "max_power"):
            for name, key, value in children(content):
                add((block, name), key, value)
        elif block == "plans":
            for plan, plan_key, fields in children(content):
                add(("plans", plan, "price"), plan_key, plan_key)
                for name, key, value in children(fields):
                    if name == "endpoints":
                        for path, k, v in children(value):
                            add(("plans", plan, "endpoints", path), k, v)
                    elif name == "price":
                        add(("plans", plan, "price"), key, value)
    return found
