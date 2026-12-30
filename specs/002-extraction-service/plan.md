# Implementation Plan: Datasheet Catalogue and Extraction

**Branch**: `002-extraction-service` | **Date**: 2026-12-30 | **Spec**: [spec.md](./spec.md)

## Summary

An HTTP API with PostgreSQL that keeps users, Datasheets, collections and extractions, and a worker that
runs the extractions with `amint4api` 2.6.1. Both come from the same code and the same image. The queue is
a table of the database. Decisions and their reasons are in [research.md](./research.md).

## Technical Context

**Language/Version**: Python 3.13

**Primary Dependencies**: FastAPI, SQLAlchemy 2, Alembic, psycopg 3, argon2-cffi, cryptography, PyYAML,
`amint4api` 2.6.1 (wheel of its release). Managed with uv and its lock file

**Storage**: PostgreSQL 18

**Testing**: pytest with a real PostgreSQL. The pipeline is replaced by recorded results

**Target Platform**: Linux containers. Development on Windows with Docker Desktop

**Project Type**: web service (backend). The frontend is specification 003

**Performance Goals**: a new extraction answers in less than 2 seconds; lists and searches in less than 1

**Constraints**: no paid call in the tests; no key in answers, logs or in clear in the database

**Scale/Scope**: tens of users, thousands of Datasheets, 1 or 2 extractions at once on 8 GB of memory

## Constitution Check

| Principle | Result |
|-----------|--------|
| I. Versioned dependency | Pass. The wheel of `v2.6.1`, with its hash in the lock file. Each version stores what produced it. |
| II. Specification before code | Pass. |
| III. Tests never spend money | Pass. A fake pipeline with the contract of the real one; one real extraction by hand before 0.1.0. |
| IV. Drafts with evidence | Pass. Origin always present; facts, conflicts and failures stored. |
| V. Contract first | Pass. [contracts/openapi.yaml](./contracts/openapi.yaml) is written first, and a test compares it with the code. |
| VI. Secrets and spending | Pass. Encrypted keys, budgets reserved before starting, a limit in every extraction. |
| VII. Simplicity | Pass. Two processes and a database: no Redis, no Celery, no object storage. |

Checked again after the design: same result.

## Project Structure

### Documentation

```text
specs/002-extraction-service/
├── spec.md
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/openapi.yaml
└── tasks.md             # next step
```

### Source Code

```text
backend/
├── pyproject.toml, uv.lock, alembic.ini
├── src/amint4api_service/
│   ├── main.py              # the application and its error format
│   ├── settings.py          # configuration from the environment
│   ├── db.py, models.py     # tables
│   ├── security.py          # passwords, sessions, access keys, encryption of provider keys
│   ├── visibility.py        # who can see what: the only place that decides it
│   ├── acm2yaml.py          # validation of a Datasheet
│   ├── accounts/            # register, log in, settings, keys
│   ├── catalogue/           # Datasheets, versions, collections, explore, profiles
│   ├── extractions/         # requests, budget, queue
│   ├── admin/
│   └── worker.py            # takes extractions from the queue and runs each one in its own process
├── migrations/
└── tests/{unit,integration,contract}/
compose.yaml                 # PostgreSQL, API and worker for development
Dockerfile
.github/workflows/tests.yml
```

**Structure Decision**: `backend/` now, and `frontend/` next to it in specification 003.

## Implementation Order

1. **Base**: project, continuous integration, database, migrations, error format, health check.
2. **Accounts** (US4, first part): register, log in, administrator.
3. **Catalogue** (US2): upload, versions, collections, visibility.
4. **Explore** (US3): public lists, search, profiles, downloads.
5. **Extraction** (US1): queue, worker, progress, cancellation, restart.
6. **Keys and money** (US4, second part): provider keys, sponsored accounts, budgets.
7. **Access keys** (US5).
8. **Release**: complete run in Docker, one real extraction (needs approval), version 0.1.0.

The catalogue goes before the extraction: with it, the dataset of the paper can already be shown, which is
the part that the reviewers need for sure.

## Risks

- **Private data that escapes**: the most serious fault here. All reads go through `visibility.py`, and a test
  goes through every operation of the contract as visitor, other user, owner and administrator.
- **Memory**: each extraction opens a browser. One at a time by default.
- **Loss of the encryption secret**: the stored provider keys cannot be read, and users must write them again.
  Nothing else is lost.
- **Time**: the submission is on 4 February. If it is late, access keys (US5) wait for 0.2.0.

## Complexity Tracking

No exceptions.
