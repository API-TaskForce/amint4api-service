# A-MINT4API Service

Web service that generates API Datasheets (ACM2YAML) from public documentation, with
[A-MINT4API](https://github.com/API-TaskForce/AMINT4API), and keeps them in a catalogue: public or private, alone or in
collections.

**Under construction.** What works today is the API: accounts, extractions, catalogue (upload, versions, collections,
public or private), exploring, administration and access keys. The web is next. The plan is in `specs/002-extraction-service/`.

## Try it

With Docker:

```
docker compose up --build
docker compose exec api amint4api-service create-admin --username admin --email you@example.com
```

Then open http://localhost:8080/docs. The values of `compose.yaml` are only for development.

### Extract

An extraction costs money: about 0.25 USD for a small API and 0.90 USD for a large one. Its limit is 1.50 USD by default.
There are two ways to pay it:

- **Own key**: each user saves their Anthropic key with `PUT /me/provider-keys/anthropic`. It is stored encrypted.
- **Key of the service**, only for the accounts that the administrator sponsors. Copy `.env.example` to `.env`, write the
  key there and restart. Then set the total budget (`PATCH /admin/settings`) and the one of each account
  (`PATCH /admin/users/{userId}`).

Then `POST /extractions` with a name and a URL, and `GET /extractions/{extractionId}` to follow it.

### Use it from another program

Create an access key with `POST /me/access-keys` and send it in `Authorization: Bearer ...`. The program acts as you, except
for your account, your keys and the administration, which need you to log in. `examples/extract.py` is a complete client:

```
A4A_ACCESS_KEY=a4a_... python examples/extract.py "Geocodify" https://geocodify.com/pricing > geocodify.yaml
```

## Develop

With [uv](https://docs.astral.sh/uv/) and Docker:

```
docker compose up -d db
cd backend
uv run pytest
uv run ruff format . && uv run ruff check .
```

The tests never call the model provider, so they are free.

## How it is made

The project follows Spec-Driven Development: each feature has its specification, plan and tasks in `specs/`, and the
rules of the project are in `.specify/memory/constitution.md`. The contract of the API is
`specs/002-extraction-service/contracts/openapi.yaml`, and a test checks that the code follows it.
