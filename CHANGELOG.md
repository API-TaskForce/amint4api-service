# Changelog

The version of the service is not the one of the pipeline. `GET /info` says both.

## 0.1.0 (2026-12-30)

First version, with only the API. Pipeline: `amint4api` 2.6.1 (base version 2.6.0).

- Accounts, with registration that can be closed, and administration.
- Extractions from a name and a URL, with a queue, progress, cancellation, spending limit and maximum time.
- Each user pays with their own Anthropic key, stored encrypted. The administrator can sponsor accounts with a budget.
- Catalogue: Datasheets with versions and evidence, generated or uploaded, and collections. Public or private.
- Exploring, searching and downloading what is public, without an account.
- Access keys for other programs.
