# Implementation Plan: Standalone Pipeline

**Branch**: `001-standalone-pipeline` | **Date**: 2026-12-30 | **Spec**: [spec.md](./spec.md)

## Summary

Turn pipeline v2.6.0 into a Python package that works without its repository, with one public
function: name and URL in, Datasheet and evidence out. The stages, prompts and settings do not
change. The equivalence with v2.6.0 is proved by replaying a recorded extraction on both versions.
Decisions and their reasons are in [research.md](./research.md).

## Technical Context

**Language/Version**: Python 3.11+ (3.13 is the version in the development environment)

**Primary Dependencies**: those of v2.6.0 (anthropic, beautifulsoup4, markdownify, playwright,
jsonschema, pyyaml, python-dotenv), now with exact versions in a constraints file, plus `tldextract`

**Storage**: files in a working folder given by the caller

**Testing**: pytest, with recorded pages and model responses

**Target Platform**: Linux (service) and Windows (development)

**Project Type**: Python library with a command line

**Performance Goals**: same duration as v2.6.0

**Constraints**: prompts and schemas identical byte for byte; no paid call in the tests

**Scale/Scope**: one extraction per process; several processes at the same time

## Constitution Check

| Principle | Result |
|-----------|--------|
| I. Versioned dependency | Pass. The change is made and tagged (`v2.6.1`) in the pipeline repository. |
| II. Specification before code | Pass. Both pull requests link to each other. |
| III. Tests never spend money | Pass. The two paid extractions are run by hand, with approval. |
| IV. Drafts with evidence | Pass. The result carries evidence, conflicts, errors and failed calls. |
| V. Contract first | Pass. See [contracts/python-api.md](./contracts/python-api.md). |
| VI. Secrets and spending | Pass. Key per extraction, spending limit and filtered network access. |
| VII. Simplicity | One new component, the filtering proxy. Justified below. |

Checked again after the design: same result.

## Project Structure

### Documentation (this repository)

```text
specs/001-standalone-pipeline/
├── spec.md
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/python-api.md
└── tasks.md             # next step
```

### Source Code (`API-TaskForce/AMINT4API`, branch `feat/standalone-package` from tag `v2.6.0`)

```text
src/amint4api/
├── __init__.py          # CHANGED: version 2.6.1, public names
├── api.py               # NEW: extract_datasheet(), input checks and result
├── errors.py            # NEW: the errors of the contract
├── control.py           # NEW: API key, spending limit, cancellation and progress of one extraction
├── safe_network.py      # NEW: local proxy that refuses private addresses
├── domains.py           # NEW: official domain from a URL
├── prompts/             # MOVED from /prompts, same bytes
├── schemas/             # MOVED from /schemas, same bytes
├── config.py            # CHANGED: paths inside the package, and `control` next to the model settings
├── runlog.py            # CHANGED: base version; Git only from a source checkout
├── llm.py               # CHANGED: asks `control` before each request
├── pipeline.py          # CHANGED: optional working folder
├── crawl.py             # CHANGED: optional proxy
├── snapshot.py          # CHANGED: optional proxy
├── discovery.py, routing.py, extraction.py, merge.py, generation.py   # unchanged
└── cli.py               # CHANGED: new command `datasheet`

constraints.txt          # NEW: exact dependency versions
tests/
├── equivalence/         # NEW: recorder, replayer and recorded cases
├── test_api.py, test_control.py, test_safe_network.py, test_domains.py, test_package.py   # NEW
└── (existing tests)     # unchanged, except paths if a test names the moved folders
.github/workflows/tests.yml   # NEW: tests on Linux and Windows, and install outside the repository
```

**Structure Decision**: the experiment code and `evaluation/` stay where they are and keep working.
The wheel does not include `evaluation/`.

## Implementation Order

1. **Baseline**: branch, constraints, tests in GitHub Actions. No behaviour change.
2. **Recorder and replayer**, tested against the unmodified v2.6.0 with a synthetic case.
3. **Paid extraction 1** (needs approval): record Geocodify with v2.6.0.
4. **Package**: move prompts and schemas, working folder, Git record. Replay must stay identical.
5. **Public function**: domain, input checks, errors and result.
6. **Control**: key, progress, limit and cancellation.
7. **Safe network**.
8. **Paid extraction 2** (needs approval): an API outside the experiment, on a clean installation.
9. Tag `v2.6.1`.

The replay test runs after every step from 4 on. If it fails, the step is not finished.

## Risks

- **Dependencies**: v2.6.0 did not fix their versions, and the runs did not record them. The
  constraints use the ones installed in the development environment, which are probably, but not
  certainly, those of the runs.
- **Proxy**: a browser behind a proxy can be treated differently by some sites. Paid extraction 2
  checks it on one API only.
- **Network with a mandatory proxy** (possible at the university): not covered here. It is studied
  in specification 004, when the server is known.
- **Location**: some providers show other prices depending on the country, as Xweather does. A server
  outside Spain can give another Datasheet.

## Complexity Tracking

| Violation | Why Needed | Simpler Alternative Rejected Because |
|-----------|------------|-------------------------------------|
| Filtering proxy (new component) | URLs come from users, and pages and sitemaps can redirect to internal addresses | Checking the URL before the visit does not cover redirects, resources loaded by the browser or a name that changes its address after the check |
