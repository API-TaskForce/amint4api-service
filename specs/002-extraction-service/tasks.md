# Tasks: Datasheet Catalogue and Extraction

**Input**: Design documents from `/specs/002-extraction-service/`

**Tests**: required by the constitution. They use a real PostgreSQL and never the model provider.

**Where**: `backend/`, unless a path says otherwise.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: can be done in parallel
- **APPROVAL**: costs money. Daniel approves it before it runs

Stories follow the order of the plan and not their number: the public catalogue goes before the extraction.

---

## Phase 1: Base

- [x] T001 Create the project with uv: `pyproject.toml`, `uv.lock`, Ruff and pytest. `amint4api` 2.6.1 from its release
- [x] T002 Add `.github/workflows/tests.yml`: style, tests with PostgreSQL and build of the image
- [x] T003 Write `settings.py`, `db.py`, `errors.py` (RFC 9457) and `main.py`
- [x] T004 Set up Alembic, with a test that goes up from zero, down and up again
- [x] T005 Write `tests/contract/test_contract.py`: the code and `contracts/openapi.yaml` have the same operations, inputs,
  outputs and errors. What is still to do is in a list that can only get shorter
- [x] T006 Add `/health` and `/info`
- [x] T007 Write `Dockerfile` and `compose.yaml`

**Checkpoint**: an empty service that starts with Docker and is tested in each pull request.

---

## Phase 2: Accounts (US4, first part)

- [x] T008 Tables `user`, `session`, `login_attempt` and `service_settings`
- [x] T009 Write `security.py`: passwords, session tokens and origin of the requests
- [x] T010 [US4] Register, log in, log out and own account, with limits for repeated attempts
- [x] T011 [US4] Administration of accounts and settings. There is always one administrator
- [x] T012 [US4] Command to create the first administrator

**Checkpoint**: accounts work, and disabling one takes effect at once.

---

## Phase 3: Catalogue (US2)

- [x] T013 Tables `datasheet`, `version`, `fact`, `collection` and `collection_datasheet`
- [x] T014 [US2] Write `acm2yaml.py` and its limits. Check it with the 86 Datasheets of the experiment
- [x] T015 [US2] Write `visibility.py`, with the test that goes through every operation as visitor, other user, owner and
  administrator
- [x] T016 [US2] Upload, versions, rename, publish and delete Datasheets
- [x] T017 [US2] Collections: create, change, delete, add and take out

**Checkpoint**: a user has a catalogue, without any extraction.

---

## Phase 4: Explore (US3)

- [x] T018 [US3] Public lists of Datasheets and collections, with search, filters and pages
- [x] T019 [US3] Public profile, download of a version, of its facts and of a collection
- [x] T020 [US3] Hide public content and mark references (administrator)

**Checkpoint**: the dataset of the paper could already be shown.

---

## Phase 5: Extraction (US1)

- [x] T021 Table `extraction` and link with `version`
- [x] T022 [US1] Ask for, list, see and cancel extractions. A repeated request returns the one in progress
- [x] T023 [US1] Write `worker.py`: queue, one process per extraction, progress, maximum time and sign of life
- [x] T024 [US1] Store the result: Datasheet or new version, facts, failures and cost
- [x] T025 [US1] Restart: interrupted extractions and working folders. Add the worker to `compose.yaml`

**Checkpoint**: from a name and a URL to a stored Datasheet, with a recorded pipeline.

---

## Phase 6: Keys and money (US4, second part)

- [x] T026 [US4] Provider keys: encrypt, check, replace and delete. List of providers
- [x] T027 [US4] Who pays, sponsored accounts, reserve of the budget and total budget, also with requests at the same time
- [x] T028 Look for the keys in answers, logs, errors and database

**Checkpoint**: the service can be opened to other people.

---

## Phase 7: Access keys (US5)

- [x] T029 [US5] Create, list and revoke access keys, and accept them in every operation, except in the account, its keys
  and the administration (research.md, R5)
- [x] T030 [US5] Example script that extracts using only the contract

---

## Phase 8: Release

- [x] T031 Follow `quickstart.md`. Done in Windows with Docker Desktop; the clean computer is the one of the continuous
  integration, that builds the image and starts the service in each pull request
- [x] T032 **APPROVAL** One real extraction in the service, about 0.25 USD. Geocodify, 2026-12-30: completed, 0.2476 USD,
  3 min 38 s, one page not found
- [x] T033 Update `README.md`, add `CHANGELOG.md` and open the pull request. Daniel creates the tag `v0.1.0`

## Dependencies

- Phase 1 -> 2 -> 3 -> 4, and 3 -> 5 -> 6 -> 7. Phase 4 and phase 5 can be done in any order.
- Each phase ends with the contract test without its operations in the pending list.

## Coverage

| Requirement | Tasks |
|-------------|-------|
| FR-001 to FR-004 | T022, T023, T024 |
| FR-005 to FR-007 | T013, T014, T016, T020 |
| FR-008 | T017 |
| FR-009, FR-010 | T015, T016, T017 |
| FR-011, FR-012 | T018, T019 |
| FR-013, FR-017 | T010, T011, T020 |
| FR-014, FR-015, FR-016 | T026, T027, T028 |
| FR-018 | T029 |
| FR-019 | T005 |
| FR-020, FR-021 | T006, T007, T025 |
