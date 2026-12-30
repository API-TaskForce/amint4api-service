# Feature Specification: Standalone Pipeline

**Feature Branch**: `001-standalone-pipeline`

**Created**: 2026-12-30

**Status**: Draft

**Input**: User description: "Package the pipeline of the JCIS 2027 paper (v2.6.0) so that it works
outside its repository, only with the name and the URL of an API, without changing what it extracts."

**Scope note**: the specification lives here because the service needs it. The code changes are made
in the pipeline repository (`API-TaskForce/AMINT4API`), in a branch that starts at tag `v2.6.0`.

## User Scenarios & Testing *(mandatory)*

The user of this feature is the developer of a service that embeds the pipeline.

### User Story 1 - Generate a Datasheet from a name and a URL (Priority: P1)

The developer gives the name of an API and the URL of its pricing page, and gets its Datasheet and
the evidence. The API does not have to be registered in any list.

**Why this priority**: without it there is no service. Today the pipeline only accepts APIs listed in
the experiment and writes inside the experiment folders.

**Independent Test**: install the pipeline on a clean computer, without a copy of its repository, and
generate the Datasheet of an API that is not in the experiment.

**Acceptance Scenarios**:

1. **Given** a clean installation, **When** the developer gives a valid name and URL, **Then** they
   get a Datasheet, its validation result and the facts that support it.
2. **Given** a working folder chosen by the developer, **When** an extraction ends, **Then** every
   file it wrote is inside that folder.
3. **Given** `https://www.example.com/pricing`, **When** no official domains are given, **Then** the
   extraction uses `example.com` as the official domain.
4. **Given** an API with documentation in a second domain, **When** the developer gives both domains,
   **Then** the extraction uses exactly those two.

---

### User Story 2 - Same behaviour as the paper (Priority: P1)

The developer can show that the packaged pipeline behaves as the one evaluated in the paper.

**Why this priority**: the reviewers will use this version. If it behaves differently, the results of
the paper do not describe it.

**Independent Test**: run the original v2.6.0 and the packaged version on the same recorded pages and
model responses, and compare the outputs.

**Acceptance Scenarios**:

1. **Given** the same recorded pages, model responses and date, **When** both versions run, **Then** they
   send the same requests to the model and produce the same Datasheet.
2. **Given** both versions, **When** their prompts, output schemas and extraction settings are
   compared, **Then** they are identical.
3. **Given** the existing tests of v2.6.0, **When** they run on the packaged version, **Then** they
   all pass.
4. **Given** a finished extraction, **When** the developer reads its record, **Then** it shows the
   packaged version, the pipeline version it comes from and the model.

---

### User Story 3 - Follow and limit an extraction (Priority: P2)

The developer knows which stage an extraction is in and how much it has cost, and can set a limit.

**Why this priority**: an extraction takes minutes and costs money. The service needs this to show
progress and to protect the budget, but a Datasheet can be generated without it.

**Independent Test**: run an extraction with recorded responses and a limit below its cost, and check
that it stops and says why.

**Acceptance Scenarios**:

1. **Given** an extraction in progress, **When** it changes stage, **Then** the developer receives
   the stage and the cost so far.
2. **Given** a spending limit, **When** the recorded cost reaches it, **Then** no new request is sent
   to the model and the extraction ends with a "limit reached" error.
3. **Given** an extraction in progress, **When** the developer cancels it, **Then** no new request is
   sent and the extraction ends as cancelled.

---

### Edge Cases

- **Page not reachable, or it blocks automated access**: the extraction ends with an error that
  identifies the page, unless other sources were found.
- **No useful sources found**: it ends with a clear error, not with an empty Datasheet.
- **Some requests to the model fail**: the extraction goes on, as in v2.6.0, but the result is marked
  as incomplete and lists what could not be read.
- **Datasheet still invalid after the corrections**: it is returned, marked as invalid, with its
  errors.
- **URL that is not HTTP(S), or that leads to a private or internal address, directly or through a
  redirect**: that address is not visited.
- **URL of a shared domain** (`myapi.github.io`, `api.example.co.uk`): the official domain is
  `myapi.github.io` and `example.co.uk`, never `github.io` or `co.uk`.
- **Two extractions of the same API at the same time**: they do not share or overwrite files.
- **Missing or invalid model credential**: it fails before downloading any page.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The pipeline MUST generate a Datasheet from the name and the URL of an API, without
  previous registration.
- **FR-002**: It MUST accept an optional list of official domains and, without it, derive the domain
  from the URL.
- **FR-003**: It MUST work when installed without its repository, its experiment data or its version
  control history.
- **FR-004**: It MUST write only inside the working folder of each extraction.
- **FR-005**: It MUST return the Datasheet, the validation result, the conflicts, the facts with
  their quote and source URL, the failed requests and
  pages, the cost and the duration.
- **FR-006**: It MUST NOT change the prompts, output schemas, model or extraction settings of v2.6.0.
- **FR-007**: It MUST record the packaged version, the pipeline version it comes from and the model.
- **FR-008**: It MUST report each change of stage and the cost so far.
- **FR-009**: It MUST accept a spending limit and a cancellation request, and stop sending requests
  to the model when either applies.
- **FR-010**: It MUST distinguish these failures: invalid input, invalid credential, no sources
  found, provider error, limit reached and cancelled.
- **FR-011**: It MUST NOT visit private or internal addresses.
- **FR-012**: It MUST NOT write the model credential in any file, message or result.
- **FR-013**: The commands used for the experiment MUST keep working.

### Key Entities

- **Extraction request**: name, URL, optional official domains, optional spending limit and working
  folder.
- **Extraction result**: Datasheet, validation result, conflicts, evidence, cost, duration and
  versions.
- **Fact**: a value found in a page, with its quote, its source URL and whether the quote was
  verified.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: On a clean computer, a developer generates the Datasheet of an API outside the
  experiment by giving only its name and its URL.
- **SC-002**: With the same recorded inputs, the Datasheets of v2.6.0 and of the packaged version are
  identical in 100% of the recorded cases.
- **SC-003**: For the 21 APIs of the paper, the domain derived from the URL is the one used in the
  experiment.
- **SC-004**: No file is written outside the working folder.
- **SC-005**: Once the spending limit is reached, no new request is sent. Only requests already in
  progress may exceed it.
- **SC-006**: All tests of v2.6.0 pass, and the automated tests cost 0 USD.

## Assumptions

- The base is tag `v2.6.0`, not the development version `2.8.0.dev0`.
- "Same behaviour" means the same with the same inputs. Two live extractions of one API can differ,
  because the websites and the model responses change.
- The existing runs do not keep the full model responses. The recordings come from at least one new
  live extraction with the original v2.6.0. SC-001 needs a second one, with the packaged version.
  Daniel approves each one before it runs, because they cost money.
- The runs of the paper reused three separate discovery passes and a saved pool of pages. The service
  uses the complete flow that v2.6.0 already has: three passes and a new download in one extraction.
  The stages and settings are the same, but not every step runs in the same way.
- The packaged version gets its own version number and tag in the pipeline repository. The paper
  keeps citing v2.6.0.
- Known limitations of v2.6.0 (missed pages, long pages cut at 80,000 characters) are kept.

## Out of Scope

- HTTP API, database, users and frontend (specification 002 and 003).
- Images and preloaded data for the reviewers (specification 004).
- Any improvement of the extraction quality.
