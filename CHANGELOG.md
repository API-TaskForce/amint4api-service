# Changelog

The version of the service is not the one of the pipeline. `GET /info` says both.

## 0.2.0 (unreleased)

- The web: explore, collections, profiles, extractions, settings and administration. It has its own image.
- Datasheets are drawn with their plans, limits and endpoints. Each generated value leads to the quote it comes from.
- Contract: numbers for the cards, evidence of each value, icons, order, list of what is hidden and maximum of Datasheets
  for each account. Nothing was removed.
- The cost of each extracted version.
- An extraction says what it is doing at each moment: the page it reads, what it looks for and the facts it has found.
- Command `import-runs`, for the runs that were done before the service.
- The API is not open by itself in `compose.yaml` any more: the web passes it, in the same address.

## 0.1.0 (2026-12-30)

First version, with only the API. Pipeline: `amint4api` 2.6.1 (base version 2.6.0).

- Accounts, with registration that can be closed, and administration.
- Extractions from a name and a URL, with a queue, progress, cancellation, spending limit and maximum time.
- Each user pays with their own Anthropic key, stored encrypted. The administrator can sponsor accounts with a budget.
- Catalogue: Datasheets with versions and evidence, generated or uploaded, and collections. Public or private.
- Exploring, searching and downloading what is public, without an account.
- Access keys for other programs.
