# Contract: Python API of `amint4api` 2.6.1

```python
from amint4api import extract_datasheet

result = extract_datasheet(
    name="Example API",
    url="https://www.example.com/pricing",
    workdir="/data/jobs/42",
    domains=None,          # list[str] | None
    api_key=None,          # str | None
    max_cost_usd=1.0,      # float | None
    on_progress=None,      # Callable[[Progress], None] | None
    cancel=None,           # threading.Event | None
)
```

- It blocks until the extraction ends. It cannot be called from an `asyncio` loop, because of the
  browser. Services run each extraction in its own process.
- `result` has the fields of [data-model.md](../data-model.md).
- `Progress` has `stage`, `state` (`started` or `finished`) and `cost_usd`. An error inside
  `on_progress` does not stop the extraction.

## Errors

All derive from `ExtractionError` and carry `cost_usd`.

| Error | When | Cost |
|-------|------|------|
| `InvalidInput` | Name, URL, domains, limit or folder not valid | 0 |
| `InvalidCredential` | The key is missing or refused | 0 |
| `NoSourcesFound` | No useful page; lists the pages that failed | Partial |
| `ProviderError` | The model provider fails and there is no result to return | Partial |
| `LimitReached` | The spending limit is reached | At least the limit |
| `Cancelled` | `cancel` was set | Partial |

`cancel` and the limit are checked before each request to the model and each stage, so the download of
pages, which can take some minutes, finishes first.

A Datasheet that is not valid, or that is incomplete, is a result, not an error.

Any other exception is a fault of the installation or of the code, such as a browser that is not
installed or a call from an `asyncio` loop (`RuntimeError`).

## Command line

```text
amint4api datasheet --name NAME --url URL --workdir DIR [--domain D]... [--max-cost USD]
```

It prints the progress and writes the files in `DIR`. Exit code 0 with a valid Datasheet, 2 with an
invalid one and 1 with an error. The key is only read from the environment.

## Compatibility

From 2.6.1 on, removing or changing these names or fields is a MAJOR version.
