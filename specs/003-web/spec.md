# Feature Specification: Web

**Feature Branch**: `003-web`

**Created**: 2026-12-30

**Status**: Draft

**Input**: User description: "A web for the service: explore the public Datasheets and collections as in SPHERE, a
profile, extractions, settings, and our own drawing of the Datasheets, with our own style inspired by the one of SPHERE."

## What was seen in SPHERE

SPHERE was visited on 2026-12-30, as a visitor and with Daniel's account, and part of its code was read.

| What | Decision here |
|------|---------------|
| Pricings and Collections as two lists, with a search, the number of results and pages | Same |
| Card with owner, collection, name and main numbers | Same, with the origin of the Datasheet |
| Page of a pricing: path, version, main numbers and tabs | Same |
| Collection with its numbers, download and permanent link | Same |
| Table with one coloured column per plan. The fifth plan is cut, and the headers are lost when scrolling | One card per plan, and the endpoints below |
| Currency after the number, invented plurals (`99.9 %s`) and rewritten names (`Saml`) | The text of the Datasheet is not changed |
| "Show details" makes the table narrower, to show the YAML at its side | The YAML has its own tab |
| Profile with its numbers, and tabs for pricings and collections with their own search | Same |
| "View as visitor" in the own profile | Same: it is the best way to know what others see |
| A new pricing is public by default | Private by default (specification 002) |
| Low contrast in some links of the footer and buttons | WCAG 2.2 AA |

The 86 Datasheets of the experiment have between 1 and 63 plans and up to 86 endpoints. Columns per plan cannot
show them, because they are cut. In 47 of the 86, all the plans have the same endpoints, so repeating them in each plan hides what changes.

SPHERE has its own "Datasheet", in beta: a Markdown document that a person writes for a pricing of an API product. It is not
ACM2YAML, and it has no plans, evidence or validation. The two can live together, but the name is the same: the web says
"API Datasheet" and names the language.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Read a Datasheet and trust it (Priority: P1)

A person opens a Datasheet and understands what each plan costs, what it allows and what each endpoint consumes, and
can check where each value comes from.

**Why this priority**: it is what is different from a YAML file, and what the reviewers will look at.

**Independent Test**: open the Datasheets of Weatherbit (5 plans), SerpApi (63 plans) and Xweather (64 endpoints).

**Acceptance Scenarios**:

1. **Given** a Datasheet, **When** it is opened, **Then** its plans are compared by price, quotas and rates, in the
   currency and units of the Datasheet.
2. **Given** a plan, **When** it is chosen, **Then** its endpoints are shown with their consumption and with the limits
   that are different from the ones of the plan.
3. **Given** a generated Datasheet, **When** a person opens a value, **Then** they see its facts, with the quote and the link
   to the page. A value without evidence says so.
4. **Given** conflicts, validation errors, warnings or an incomplete extraction, **When** the Datasheet is opened, **Then**
   there is a notice at the top that leads to them.
5. **Given** any Datasheet, **When** it is shown, also in a list, **Then** it says if it is generated, uploaded or a reference.
   A generated one is called a draft.
6. **Given** a part of the Datasheet that the web does not know how to draw, **When** it is opened, **Then** it is shown as
   it is written, and never left out.
7. **Given** five or more plans with the same name except for a number (`Cloud 1M` to `Cloud 54M`), **When** they are shown,
   **Then** they are one card with a slider that goes through all of them.
8. **Given** 63 plans or 86 endpoints, **When** they are shown, **Then** the page can still be used, also on a phone.
9. **Given** a Datasheet, **When** the person wants its text, **Then** they can see, copy and download the exact YAML of each
   version.

---

### User Story 2 - Explore without an account (Priority: P1)

A visitor finds public Datasheets and collections.

**Independent Test**: with public and private data, use the whole web without logging in.

**Acceptance Scenarios**:

1. **Given** a visitor, **When** they enter, **Then** they reach a public Datasheet in two clicks or less.
2. **Given** the lists of Datasheets and collections, **When** the visitor searches or filters, **Then** the address of the
   page keeps the search, so that it can be shared.
3. **Given** a collection, **When** it is opened, **Then** its Datasheets are listed and can be downloaded together.
4. **Given** a user name, **When** it is opened, **Then** their public Datasheets and collections are shown.
5. **Given** something private or that does not exist, **When** its address is opened, **Then** the page is the same in both
   cases.

---

### User Story 3 - Extract an API (Priority: P1)

A user asks for a Datasheet and follows it to the end.

**Independent Test**: with the pipeline of the tests, extract, cancel and fail.

**Acceptance Scenarios**:

1. **Given** a user who can extract, **When** they write a name and a URL, **Then** before starting they see who pays and
   what most APIs cost. The limits are not shown there: they are in the administration.
2. **Given** an extraction, **When** it is open, **Then** its place in the queue, stage and cost are updated without
   reloading. Closing the page does not stop it.
3. **Given** a completed one, **When** it ends, **Then** there is a link to its Datasheet.
4. **Given** a failed one, **When** it ends, **Then** the reason is explained, with its cost and what the user can do.
5. **Given** a user without a key, **When** they want to extract, **Then** they are taken to where it is added.
6. **Given** a visitor in the first page, **When** they paste a pricing page and continue, **Then** they reach the form with
   the name and the address filled in, after logging in if it is needed, and nothing is spent until they start it.

---

### User Story 4 - Own profile (Priority: P1)

A user organises their Datasheets and collections.

**Independent Test**: upload, publish, group and delete, and look at the result as a visitor.

**Acceptance Scenarios**:

1. **Given** a user, **When** they open their profile, **Then** they see everything they have, and what is private is marked.
2. **Given** a YAML file, **When** it is uploaded and it is not valid, **Then** all its errors are listed.
3. **Given** a Datasheet, **When** the user chooses its collections, **Then** it can be in several.
4. **Given** a Datasheet or collection, **When** it is made public or deleted, **Then** the web asks for confirmation and says
   what will happen.
5. **Given** the own profile, **When** the user chooses to see it as a visitor, **Then** they see exactly what a visitor sees.

---

### User Story 5 - Settings and administration (Priority: P2)

A user manages their account and keys, and the administrator the service.

**Acceptance Scenarios**:

1. **Given** the settings, **When** they are opened, **Then** Anthropic with Claude Haiku 5.5 is available and the other
   providers are marked as coming soon.
2. **Given** a provider key or an access key, **When** it is saved or created, **Then** it is never shown again.
3. **Given** an administrator, **When** they enter, **Then** they manage accounts, budgets, limits and registration.
4. **Given** hidden content, **When** the administrator looks for it, **Then** there is a list, and it can be shown again.

### Edge Cases

- The session ends while the user writes: they log in and do not lose what they wrote.
- The API does not answer: the web says it, and does not show an empty list.
- Text of a Datasheet with HTML or scripts: it is shown as text. Links only open `http` and `https`.
- An uploaded reference has comments with sources (`[S01]`) and no facts: the comment is shown.
- A generated Datasheet that is not valid YAML: its text is shown, with the error.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The web MUST use only the public contract of the API.
- **FR-002**: Reading a Datasheet and drawing it MUST be separate, so that the style can change without touching how it is
  read (constitution, VII).
- **FR-003**: Prices, numbers, units and names MUST be the ones of the Datasheet. The web MUST NOT calculate prices or fill
  what is missing: an unknown value is shown as unknown, and never as zero, unlimited or included.
- **FR-004**: Each value of a generated Datasheet MUST lead to its evidence.
- **FR-005**: All the parts of a Datasheet MUST be reachable: plans, quotas, rates, overage, endpoints, conflicts, extensions and
  unknown blocks.
- **FR-006**: Every page of public content MUST have a permanent address, that works without an account.
- **FR-007**: The web MUST work with keyboard and on a phone, in light and dark mode, and follow WCAG 2.2 AA.
- **FR-008**: The web MUST have its own name and style. It MUST NOT use the logo or the images of SPHERE.
- **FR-009**: The administrator MUST be able to list what is hidden. The API needs one more operation.
- **FR-010**: The API MUST limit how many Datasheets an account can keep, with the limit set by the administrator.
- **FR-011**: The web MUST NOT load anything from other servers, so that it also works in the image for the reviewers without
  a connection.
- **FR-012**: The navigation MUST stay visible while the page moves, and lead to extracting also without an account.
- **FR-013**: Extractions and extracted Datasheets MUST show what they cost. The cost of a Datasheet includes the search of its
  pages. A cost that is not known is not shown, and never as zero.
- **FR-014**: An extraction in progress MUST say what it is doing at that moment (the page, what it looks for, and what it has
  found) and for how long. What it says comes from the pipeline: nothing is invented to fill the time.

### Key Entities

The ones of specification 002. The web stores nothing of its own, except the preference of light or dark mode.

## Success Criteria *(mandatory)*

- **SC-001**: The 86 Datasheets of the experiment are drawn without errors, and no value of them is lost.
- **SC-002**: A person who does not know ACM2YAML can say the price, the quota and the rate of a plan in less than one minute.
- **SC-003**: From any value of a generated Datasheet, its quote is one click away.
- **SC-004**: The whole path of a reviewer (enter, find a collection, open a Datasheet, check a value) works without an
  account.
- **SC-005**: No automatic accessibility error in any page.

## Assumptions

- The language of the web is English, as the paper.
- One same address for the web and the API.
- Reading on a computer is the main use. On a phone it must work, without being optimised for it.

## Out of Scope

- Editing a Datasheet in the web, comparing Datasheets or versions, and analytics.
- Calculators of cost or capacity, as in PRIME4API.
- Preloaded data and deployment (specification 004).
- Organisations, comments, favourites and other model providers.
