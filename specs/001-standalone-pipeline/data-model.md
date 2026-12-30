# Data Model: Standalone Pipeline

## Extraction request

| Field | Type | Rules |
|-------|------|-------|
| `name` | text | Required, 1 to 200 characters, not blank |
| `url` | text | Required, HTTP(S), with a public domain |
| `workdir` | folder | Required, new or empty |
| `domains` | list of text | Optional. Default: the domain of `url`. If given, used as it is |
| `api_key` | secret | Optional. Default: `ANTHROPIC_API_KEY`. Never written |
| `max_cost_usd` | number | Optional, greater than 0. Default: no limit |

## Extraction result

| Field | Content |
|-------|---------|
| `datasheet` | ACM2YAML text, as generated |
| `valid`, `errors`, `warnings` | Result of the validation |
| `facts` | List of facts |
| `conflicts` | Facts whose sources give different values |
| `incomplete`, `failed_calls`, `failed_pages` | What could not be read, with the page and the reason |
| `cost_usd`, `seconds` | Cost and duration |
| `package_version`, `base_version`, `model` | What produced it |

## Fact

| Field | Content |
|-------|---------|
| `id` | `F001`..., the identifier used in the comments of the Datasheet |
| `kind`, `plan`, `endpoint`, `metric`, `values`, `period` | What it says |
| `conflict` | Whether its sources disagree |
| `evidence` | List of page URL and quote |

Only facts with a verified quote reach this list, as in v2.6.0.

## States

```text
running: discovery -> snapshot -> routing -> extraction -> merge -> generation
   |-> completed (valid or invalid, complete or incomplete)
   |-> failed    (invalid input, invalid credential, no sources, provider error)
   |-> stopped   (limit reached, cancelled)
```

The files written before a failure or a stop stay in the working folder, with the cost in `run.json`.
