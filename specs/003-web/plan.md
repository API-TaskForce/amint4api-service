# Implementation Plan: Web

**Branch**: `003-web` | **Date**: 2026-12-30 | **Spec**: [spec.md](./spec.md)

Written together with the code, after Daniel approved a prototype with real data and asked to build it. His review of the
pull request approves it.

## Summary

A React application that only uses the public contract, served by its own image, which also passes `/api` to the API. So the
web and the API have one address, and the session cookie works without exceptions.

## Technical Context

React 19 and TypeScript, Vite, Tailwind 4, Motion, React Router and TanStack Query. SPHERE is made with React, Tailwind and
Framer Motion too. Vitest and Playwright for the tests, with axe for accessibility, and Biome for the style. nginx without
privileges in the image.

## Decisions

- **Types from the contract**: `npm run contract` writes them, and the pull request fails if they are not the ones of
  `openapi.yaml`.
- **Reading and drawing are separate** (constitution, VII): `src/datasheet/` reads the text and knows nothing about the page.
  All the style is in `src/styles.css`.
- **Evidence**: the pipeline writes the facts of each value in comments. The API reads them and gives a map from the place of
  the value to its facts, so that the web does not have to understand comments. In 12 of the 63 runs of the experiment the
  pipeline removed something and wrote the text again without comments: the API takes them from the candidate that it came
  from. The pipeline is not touched.
- **View as visitor** asks the API without the cookie. Nothing is imitated in the web.
- **Icons** belong to collections. A Datasheet has the one of its first collection that can be seen, or its first letter.
- **No external files**: letters and pictures are in the image, with a security policy that forbids the rest. The page of
  `/docs` is of FastAPI and does load external files.
- **Cost**: the one of a version is what making it from the beginning costs, as in the paper: its run and the search of its pages.
  Collections do not show a total: with several versions of each API, it did not match the sum of its cards.
- **Activity**: the pipeline only tells when a stage starts and ends. The service listens to its calls from outside
  (`extractions/activity.py`), without changing it. Two functions that it listens to are private, so a test fails if a new
  version of the pipeline moves them. Without the activity, the extraction works the same.
- **`import-runs`** puts the runs of the paper in the catalogue of a user. It belongs to specification 004, but without real
  data the web cannot be judged.

## Changes in the contract (0.2.0)

All of them add something, so a client of 0.1.0 still works.

- Lists: number of endpoints and conflicts, lowest and highest price, icon, names in a collection, and order.
- Datasheets and versions: `costUsd`. Extractions: `activity`.
- Version: `evidence`. Info: limit of each extraction. Settings: maximum of Datasheets for each account.
- `GET /admin/hidden`. `409` when an account is full, also in `POST /extractions`.

## Constitution Check

Pass in all the principles. Two images, as it says. No new service: nginx is inside the image of the web.
