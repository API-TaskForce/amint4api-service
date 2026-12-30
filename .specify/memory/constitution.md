# A-MINT4API Service Constitution

A-MINT4API Service receives the name and the URL of an API and returns its Datasheet (ACM2YAML),
with the evidence behind each value. It runs on its own and other tools can integrate it.

## Core Principles

### I. The pipeline is a versioned dependency

- The service MUST use the pipeline through a fixed, tagged version. It MUST NOT copy or modify its
  prompts or extraction code.
- Every Datasheet MUST record the pipeline version and the model that produced it.
- A change in prompts or extraction logic is made and measured in the pipeline repository. Tests in
  this repository do not decide extraction quality.

Rationale: the results of the JCIS 2027 paper belong to pipeline v2.6.0. The service must be able to
say which version produced each Datasheet.

### II. Specification before code

- Every feature MUST have an approved specification and plan before its code is written.
- A change of behaviour in a feature that is already approved MAY be made together with its
  specification, in the same pull request. A new feature, or anything that affects security, private
  data or how money is spent, still needs both approved before.
- Every acceptance scenario MUST be covered by at least one automated test, or by a manual check
  written down in the plan when it cannot be automated.
- When code and specification disagree, one of them MUST be corrected before merging. If the code is
  in another repository, the pull requests MUST link to each other.

### III. Automated tests never spend money

- Automated tests MUST NOT call the model provider or depend on live websites. They use recorded
  responses and pages.
- A pull request MUST NOT be merged while a test fails.
- A real extraction MUST be run by hand before each release, and its cost and result recorded.

Rationale: live calls cost money and give different answers each time.

### IV. Generated Datasheets are drafts with evidence

- A generated Datasheet MUST be shown as generated, never as verified, until a person reviews it.
- Values MUST keep the link to their source: the quoted text and the URL of the page.
- Conflicts, validation errors and missing information MUST be shown, not hidden.

Rationale: the mean F1 of v2.6.0 on the evaluation APIs is 0.64.

### V. Contract first and independent

- The HTTP contract MUST be written before the code that implements it, and it is versioned.
- The API MUST be usable without the frontend.
- The service MUST NOT depend on SPHERE or any other consumer. Integrations use the public contract.

### VI. Secrets and spending are controlled

- Secrets MUST NOT be in the repository, the images, the logs or the API responses.
- Clients MUST NOT be able to choose where the service sends its credentials.
- URLs given by users are untrusted: the service MUST NOT reach private or internal addresses.
- Every extraction MUST have a spending limit, and its real cost MUST be recorded.

### VII. Simplicity

- A new component (queue, cache, service) MUST be justified in the plan by a requirement that the
  current ones cannot meet.
- Data interpretation and visual style MUST be separate in the frontend, so that the design can
  change without touching how a Datasheet is read.

## Technical Constraints

- Backend: Python 3.11+ and FastAPI. Database: PostgreSQL. Frontend: React and TypeScript.
- Two images, API and web. Another service can use the API image alone.
- The whole system MUST start on a clean computer with Docker Compose.
- Code, specifications and API are written in English.

## Development Workflow

- Work happens in branches and reaches `main` through a pull request.
- Specification 002 sets up continuous integration before any other code of the service. From then
  on, each pull request runs the tests, the style checks and the build of the existing images.
- Once the images exist, each merge to `main` publishes them for testing. It does not deploy them.
- Only a `vX.Y.Z` tag, created by Daniel, is deployed. The deployed service is the one the reviewers of
  the paper use, so it changes only when he decides it.
- Each `vX.Y.Z` tag publishes images that are never overwritten. The images for the reviewers of the
  paper are one of these releases and are cited by digest.
- Commits follow Conventional Commits.
- Daniel reviews and commits specifications and plans. That commit is their approval.
- A coding agent MAY commit code in a feature branch, one commit per task with its tests. It MUST NOT
  commit to `main` or merge a pull request.
- Daniel reviews every pull request before merging it.

## Governance

- This constitution prevails over any other practice in the repository.
- Changes are made by pull request, with the reason and the effect on existing specifications.
- It follows semantic versioning: MAJOR removes or redefines a principle, MINOR adds one, PATCH
  clarifies the text.
- Each plan MUST check its compliance with these principles and justify any exception.

**Version**: 1.2.0 | **Ratified**: 2026-12-30 | **Last Amended**: 2026-12-30
