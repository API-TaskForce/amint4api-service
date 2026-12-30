# Tasks: Standalone Pipeline

**Input**: Design documents from `/specs/001-standalone-pipeline/`

**Tests**: required by the constitution. In each phase the tests are written first and must fail
before the code exists.

**Where**: all paths are in `API-TaskForce/AMINT4API`, branch `feat/standalone-package`, created from
tag `v2.6.0`. Work happens in a separate clone, `C:\repos\AMINT4API`, so that the folder of the
experiment is not touched.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: can be done in parallel (different files, no pending dependency)
- **[Story]**: user story of the specification
- **APPROVAL**: costs money. Daniel approves it before it runs

US2 goes before US1, although both are P1: the recording of v2.6.0 must exist before anything
changes.

---

## Phase 1: Setup

- [x] T001 Clone the repository in `C:\repos\AMINT4API` without `evaluation/snapshots` and
  `evaluation/runs`, and create the branch from `v2.6.0`
- [x] T002 Add `constraints.txt` with the versions of research R9 and check that the 88 tests pass
- [x] T003 Add `.github/workflows/tests.yml`: tests on Linux and Windows with the constraints

**Checkpoint**: the unmodified v2.6.0 passes its tests in GitHub Actions.

---

## Phase 2: User Story 2 - Same behaviour as the paper (P1)

**Goal**: a tool that detects any difference with v2.6.0.

**Independent Test**: it passes on v2.6.0 and fails if one character of a prompt changes.

- [x] T004 [US2] Write the recorder and the replayer in `tests/equivalence/recording.py`: model client,
  page download, browser and date (research R6). Known secrets are never stored
- [x] T005 [US2] Write a synthetic case in `tests/equivalence/cases/synthetic/`, with invented pages and
  answers, that covers a JSON repair, a failed call, a conflict and a corrected Datasheet
- [x] T006 [US2] Write `tests/equivalence/test_equivalence.py`: same requests, same files and same
  Datasheet. Check that it fails when a prompt changes
- [x] T007 [US2] **APPROVAL** Record Geocodify with the unmodified v2.6.0 in
  `tests/equivalence/cases/geocodify/`, and write down its cost and date
  - Done on 2026-12-30 on Windows: 42 calls, 18 searches, 0.2466 USD, 17 pages, valid Datasheet. It
    replays on Linux without differences
- [x] T008 [P] [US2] Write `tests/test_package.py`: hashes of the prompts, schemas and settings of
  v2.6.0

**Checkpoint**: both cases replay on v2.6.0 without network. From here on, T006 runs after each task.

---

## Phase 3: User Story 1 - Datasheet from a name and a URL (P1)

**Goal**: the pipeline works installed, outside its repository, for any API.

**Independent Test**: install the wheel in an empty environment and replay the synthetic case.

### Tests

- [x] T009 [P] [US1] `tests/test_domains.py`: the 21 APIs of the paper, shared domains, IP addresses and
  `localhost`
- [x] T010 [P] [US1] `tests/test_api.py`: input checks, result, errors, incomplete result, working folder
  and two extractions of the same API at the same time
- [x] T011 [P] [US1] `tests/test_safe_network.py`: private addresses given directly, by redirect, by
  `robots.txt`, by a resource of the page and by a name that changes its address

### Implementation

- [x] T012 [US1] Move `prompts/` and `schemas/` into `src/amint4api/`, declare them in `pyproject.toml` and
  update the paths in `config.py`, `CLAUDE.md` and `docs/architecture.md`
- [x] T013 [US1] Record the base version, and Git data only from the source checkout, in `runlog.py`
- [x] T014 [US1] Accept a working folder in `pipeline.py`. The commands of the experiment keep theirs
- [x] T015 [P] [US1] Write `src/amint4api/domains.py` and add `tldextract`
- [x] T016 [US1] Write `src/amint4api/control.py` with the API key, and give it to the client used by
  `discovery.py`, `routing.py`, `extraction.py`, `merge.py` and `generation.py`
- [x] T017 [US1] Write `src/amint4api/api.py`: `extract_datasheet()`, its result and its errors, following
  `contracts/python-api.md`. Check the key and the model before starting
- [x] T018 [US1] Write `src/amint4api/safe_network.py` and use it in `crawl.py` and `snapshot.py` only when
  called from `extract_datasheet()`
- [x] T019 [US1] Add the command `datasheet` to `cli.py`
- [x] T020 [US1] In GitHub Actions, install the wheel in a clean environment outside the repository, use
  the real browser on a local test page and replay the synthetic case

**Checkpoint**: a Datasheet from a name and a URL, with the same behaviour as v2.6.0.

---

## Phase 4: User Story 3 - Follow and limit an extraction (P2)

**Goal**: progress, spending limit and cancellation.

**Independent Test**: replay the synthetic case with a limit below its cost.

- [x] T021 [US3] `tests/test_control.py`: progress by stage, limit, cancellation, requests in progress and
  an error inside `on_progress`
- [x] T022 [US3] Add the limit, the cancellation and the stop signal to `control.py`, and check them before
  each request in `llm.py` (research R3)
- [x] T023 [US3] Report the start and the end of each stage from `pipeline.py`, and connect everything to
  `extract_datasheet()` and to the command

**Checkpoint**: the three stories work.

---

## Phase 5: Release

- [x] T024 Follow `quickstart.md` from start to end, without the paid step
- [x] T025 **APPROVAL** Real extraction of an API outside the experiment, from a clean installation, with
  a limit of 1 USD. Write down its cost, duration and result
  - Done on 2026-12-30 with IPGeolocation.io: 0.894 USD, 20 minutes, 295 calls without errors, 82 pages,
    297 facts, 19 conflicts, valid Datasheet. The price, quota and overage of the six plans with a published
    price are those of the pricing page. The endpoints were not checked one by one
- [x] T026 Look for the API key in every file written by T007 and T025: it is in none
- [x] T027 Update `README.md`, `CHANGELOG.md` and `docs/architecture.md` (new decision), and set version
  `2.6.1`
- [x] T028 Open the pull request in `AMINT4API`, linked to the one of the specification. Daniel reviews it
  and creates the tag `v2.6.1` and its release, with the wheel attached. Installing from the repository
  would also download the experiment

---

## Dependencies

- Phase 1 -> Phase 2 -> Phase 3 -> Phase 4 -> Phase 5.
- T004 -> T005 -> T006 -> T007. T012 needs T006 and T008.
- T017 needs T013 to T016. T018 needs T017. T020 needs T012, T018 and T019.
- T009, T010 and T011 can be written at the same time. T015 only needs T009.

## Where the first version ends

After Phase 3 the service could already use the pipeline. Phase 4 is needed before other people use
it, because without it there is no spending limit.

## Coverage

| Requirement | Tasks |
|-------------|-------|
| FR-001, FR-005 | T010, T017 |
| FR-002 | T009, T015 |
| FR-003 | T012, T020 |
| FR-004 | T010, T014 |
| FR-006 | T006, T008, T012 |
| FR-007 | T010, T013 |
| FR-008, FR-009 | T021, T022, T023 |
| FR-010 | T010, T017, T022 |
| FR-011 | T011, T018 |
| FR-012 | T010, T016, T026 |
| FR-013 | T006, T014 |
