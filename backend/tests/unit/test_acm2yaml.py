"""Validation of the Datasheets (T014)."""

import os
from pathlib import Path

import pytest
from samples import SMALL

from amint4api_service import acm2yaml
from amint4api_service.errors import ApiError


def errors(text):
    return acm2yaml.parse(text).errors


def test_a_valid_datasheet():
    found = acm2yaml.check(SMALL)
    assert (found.errors, found.warnings) == ([], [])
    assert (found.name, found.url) == ("Pigeon Mail", "https://pigeon.example/pricing")
    assert (str(found.date), found.currency, found.plan_count) == ("2026-12-01", "USD", 2)


@pytest.mark.parametrize(
    "old,new,expected",
    [
        ("type: api_first\n", "", "`type` is missing"),
        ("api_first", "library", "`type` must be one of"),
        ("api_first", "[api_first]", "`type` must be one of"),
        ("syntax_version: 0.3", "syntax_version: 3.1", "`syntax_version` must be 0.3"),
        ("2026-12-01", "yesterday", "`date` must be a date"),
        ("Pigeon Mail", "12", "`associated_saas` must be a text"),
        ("https://pigeon.example/pricing", "javascript:alert(1)", "`url` must start with"),
        ("[requests, emails]", "requests", "must be a list of texts"),
        ("[requests, emails]", "[requests]", "capacity `quota_emails_free`: the unit `emails` is not in"),
        ("unit: MONTH", "unit: MOON", "`period` needs a value"),
        ("period: {value: 1, unit: MONTH}", "period: MONTH", "`period` needs a value"),
        ("value: 100", "value: [100]", "`value` must be a number or a text"),
        ("fixed_billing_cycle", "sometimes", "`window_type` must be one of"),
        ("quota: quota_emails_free", "quota: quota_other", "plan `free`: the quota `quota_other` is not in `capacity`"),
        ("[rate_requests_free]", "[{a: 1}]", "the rate a block is not in `max_power`"),
        ("{rate: rate_requests_free}", "{rate: rate_no}", "endpoint `/search`, `alias_polling`: the rate `rate_no`"),
        ("{unit: emails,", "{unit: letters,", "endpoint `/send`: the unit `letters`"),
        ("    price: custom", "    other: 1", "plan `enterprise`: `price` must be"),
        ("price: 0", "price: true", "plan `free`: `price` must be"),
        ("plans:", "plan:", "`plans` is missing"),
    ],
)
def test_each_rule(old, new, expected):
    assert old in SMALL
    assert any(expected in e for e in errors(SMALL.replace(old, new, 1))), errors(SMALL.replace(old, new, 1))


@pytest.mark.parametrize("block", ["capacity", "max_power", "plans", "consumption_units", "date", "url"])
@pytest.mark.parametrize("value", ["text", "1", "[1, [2]]", "{a: [1]}", "{a: {b: {c: 1}}}", "null", "{1: {2: 3}}"])
def test_any_shape_is_an_error_and_not_a_fault(block, value):
    lines, kept, inside = SMALL.splitlines(), [], False
    for line in lines:
        inside = line.startswith(block) or (inside and line.startswith(" "))
        kept += [] if inside else [line]
    assert errors("\n".join([*kept, f"{block}: {value}"])) or value == "null"


def test_what_is_not_known_is_a_warning():
    found = acm2yaml.check(SMALL + "scoring: {a: 1}\n")
    assert found.warnings == ["unknown block `scoring`"]


BOMB = "a: &a [x, x, x, x, x, x, x, x, x, x]\n" + "".join(
    f"{b}: &{b} [{', '.join([f'*{a}'] * 10)}]\n" for a, b in zip("abcdefgh", "bcdefghi", strict=True)
)


@pytest.mark.parametrize(
    "text",
    [
        "",
        "just a text",
        "- a list",
        "a: [",
        "a: 1\n---\nb: 2",
        "a: !!python/object/apply:os.system [ls]",
        "a: &a [*a]",
        "a: *nothing",
        "? [a]\n: 1",
        "date: 2026-13-45",
        'a: "\x00"',
        BOMB,
        "[" * 100_000,
        "{a: " * 100_000,
        "a: " + "9" * 500_000,
        "a: 1" + ":1" * 300_000,
        "a: [1" + ", 1" * 300_000 + "]",
    ],
    ids=range(17),
)
def test_malicious_or_broken_files(text):
    with pytest.raises(ApiError) as refused:
        acm2yaml.check(text)
    assert refused.value.status == 422 and refused.value.errors


def test_maximum_size():
    with pytest.raises(ApiError) as refused:
        acm2yaml.check(SMALL + "# ñ" * 300_000)
    assert refused.value.status == 413


def test_the_list_of_errors_has_an_end():
    with pytest.raises(ApiError) as refused:
        acm2yaml.check(SMALL + "capacity:\n" + "".join(f"  quota_{i}: 1\n" for i in range(500)))
    assert len(refused.value.errors) == acm2yaml.MAX_ERRORS + 1


@pytest.mark.skipif("A4A_DATASHEETS" not in os.environ, reason="A4A_DATASHEETS: folder with real Datasheets")
def test_real_datasheets():
    """The ones of the experiment, that are not in this repository. If one is refused, the rule is wrong."""
    files = sorted(Path(os.environ["A4A_DATASHEETS"]).glob("**/*.yaml"))
    assert files
    refused = {f.name: e for f in files if (e := errors(f.read_text(encoding="utf-8")))}
    assert refused == {}
