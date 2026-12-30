# Feature Specification: Datasheet Catalogue and Extraction

**Feature Branch**: `002-extraction-service`

**Created**: 2026-12-30

**Status**: Draft

**Input**: User description: "A service that extracts the Datasheet of an API from its URL and name. Users
have a profile with Datasheets, generated or uploaded, alone or in collections, public or private.
Everybody, also without an account, can explore the public ones, as in SPHERE. The accounts I choose use
my Anthropic key; the rest put their own in their settings."

## User Scenarios & Testing *(mandatory)*

Four actors: a **visitor** without an account, a **user**, an **administrator**, and a **client service** that
uses the API in the name of a user, such as SPHERE in the future.

### User Story 1 - Extract the Datasheet of an API (Priority: P1)

A user gives the name and the URL of an API, follows the extraction and gets a Datasheet in their profile,
with its evidence.

**Why this priority**: it is the reason for the service.

**Independent Test**: with recorded pages and answers, start an extraction, follow it to the end and read
its Datasheet and evidence.

**Acceptance Scenarios**:

1. **Given** a user who can extract, **When** they send a valid name and URL, **Then** they get the
   identifier of the extraction at once, without waiting for it to finish.
2. **Given** an extraction in progress, **When** its owner asks for it, **Then** they see its stage and its
   cost so far.
3. **Given** a finished extraction, **When** its owner opens the Datasheet, **Then** it is private, marked as
   generated, and shows its validation errors, its conflicts, what could not be read, and the page and
   quote of each fact.
4. **Given** an extraction in progress, **When** its owner cancels it, **Then** it stops and shows what it
   cost.
5. **Given** more extractions than the service can run at once, **When** a new one arrives, **Then** it waits
   its turn and its owner sees that it is waiting.
6. **Given** a Datasheet that the user already has, **When** they extract that API again from it, **Then** the
   result is a new version of the same Datasheet, and the previous ones stay.

---

### User Story 2 - A profile with Datasheets and collections (Priority: P1)

A user keeps their Datasheets, uploads others, groups them in collections and decides who sees each one.

**Why this priority**: it is what makes the service a catalogue and not only an extractor.

**Independent Test**: without any extraction, upload three Datasheets, put two in a collection, make one
public and check what the owner, another user and a visitor see.

**Acceptance Scenarios**:

1. **Given** a valid ACM2YAML file, **When** the user uploads it, **Then** it is in their profile, marked as
   uploaded.
2. **Given** a file that is not a valid Datasheet, **When** the user uploads it, **Then** it is refused with the
   list of errors.
3. **Given** Datasheets in the profile, **When** the user creates a collection and adds them, **Then** they are
   listed inside it. A Datasheet can be in several collections, or in none.
4. **Given** a private Datasheet or collection, **When** its owner makes it public, **Then** everybody can see
   it, and the owner can make it private again.
5. **Given** a public collection with a private Datasheet inside, **When** another person opens it, **Then**
   they see neither the private Datasheet nor how many are hidden.
6. **Given** a private Datasheet or collection, **When** another person asks for it, **Then** the answer is the
   same as if it did not exist.
7. **Given** a Datasheet, **When** its owner deletes it, **Then** it disappears with its versions and evidence.
   Deleting a collection, or removing a Datasheet from it, does not delete any Datasheet.

---

### User Story 3 - Explore what is public (Priority: P1)

Anyone, with or without an account, finds the public Datasheets and collections of every user.

**Why this priority**: it is how the reviewers and the community see the results, without an account or
cost.

**Independent Test**: with public and private data of two users, explore without logging in.

**Acceptance Scenarios**:

1. **Given** a visitor, **When** they explore, **Then** they have two sections, Datasheets and Collections, only
   with public content.
2. **Given** either list, **When** the visitor searches by the name of an API or of a collection, **Then** they
   get the ones that match.
3. **Given** a user with public content, **When** a visitor opens their profile, **Then** they see their public
   Datasheets and collections.
4. **Given** a public Datasheet, **When** a visitor opens it, **Then** they see its versions, its origin, its
   evidence if it has it, and can download it.
5. **Given** a public collection, **When** a visitor downloads it, **Then** they get its public Datasheets in one
   file.
6. **Given** a visitor, **When** they try to extract, upload or change something, **Then** they are asked to log
   in.

---

### User Story 4 - Accounts and who pays (Priority: P1)

Anyone can register. To extract, a user needs their own key of the model provider, unless the
administrator lets them use the key of the service.

**Why this priority**: each extraction costs money, and the service is open.

**Independent Test**: register an account, check that it cannot extract, add a key and extract.

**Acceptance Scenarios**:

1. **Given** a visitor, **When** they register, **Then** they can log in, upload and organise Datasheets.
2. **Given** a user without a key, **When** they want to extract, **Then** they are told that they need one and
   where to add it.
3. **Given** a user, **When** they save their key in their settings, **Then** it is checked for free, and from then
   on only its last four characters are shown. They can replace or delete it.
4. **Given** the list of providers in the settings, **When** the user opens it, **Then** Anthropic with Claude Haiku
   5.5 is available, and the others are marked as coming soon.
5. **Given** an account that the administrator has sponsored, **When** it extracts, **Then** the key of the service
   is used, within the budget of that account and the total one.
6. **Given** a sponsored account without enough budget, **When** it asks for an extraction, **Then** it is refused
   before spending, with the reason. It can go on with its own key.
7. **Given** an administrator, **When** they create, sponsor, disable or reset the password of an account, **Then** it
   takes effect at once.
8. **Given** a public Datasheet or collection that should not be there, **When** the administrator hides it,
   **Then** only its owner sees it.

---

### User Story 5 - Use it from another service (Priority: P2)

A client service does all of the above through the API.

**Why this priority**: it allows the integration in SPHERE, but the service is useful before.

**Independent Test**: from a script with an access key, extract, wait and download, using only the published
contract.

**Acceptance Scenarios**:

1. **Given** a user, **When** they create an access key, **Then** they see it only once, and a client service can act
   as them with it until they revoke it.
2. **Given** only the published contract, **When** a developer writes a client, **Then** they can complete an
   extraction without reading the code.

---

### Edge Cases

- **The same extraction sent twice by mistake** (double click, retry of the network): only one is paid.
- **Private or invalid URL**: refused at once, without cost.
- **The service restarts during an extraction**: it appears as interrupted, with its cost, and is not
  repeated by itself.
- **Failure of the model provider, or key without credit**: the extraction fails with its reason and cost.
- **Extraction that never ends**: it is stopped after a maximum time.
- **Cost above the limit**: requests in progress when the limit is reached are paid. The real cost is
  recorded.
- **The key is deleted or changed during an extraction**: that extraction ends with the key it started with.
- **Two Datasheets or collections with the same name in one profile**: refused. Different users can repeat
  names.
- **Very large or malicious file**: refused by size or structure, without executing anything in it.
- **Many failed logins or registrations**: slowed down.
- **Deleted account**: its content disappears.

## Requirements *(mandatory)*

### Functional Requirements

**Extraction**

- **FR-001**: The service MUST accept an extraction with a name, a URL and optional official domains, and answer
  with its identifier without waiting for the result.
- **FR-002**: It MUST show its owner the state, stage, position if it waits, cost and error of each extraction, and
  allow cancelling it.
- **FR-003**: It MUST run a limited number of extractions at once, set by the administrator, and keep the rest
  waiting in order. One user MUST NOT fill the whole queue.
- **FR-004**: Every extraction MUST have a spending limit and a maximum time.

**Catalogue**

- **FR-005**: A Datasheet MUST have an owner, a name, a visibility and one or more versions. Each version is
  numbered by the service, and keeps its text, date, origin and, if it was generated, its evidence, conflicts,
  errors, failures, cost, pipeline version and model.
- **FR-006**: The origin MUST be one of generated, uploaded or reference, and always be shown. Only the
  administrator can mark a Datasheet as reference.
- **FR-007**: Users MUST be able to upload a Datasheet or a new version of it, valid against ACM2YAML 0.3.
- **FR-008**: Users MUST be able to create, rename, describe and delete collections, and add and remove their
  Datasheets. A Datasheet can be in several collections at once: it is the same one, not a copy.
- **FR-009**: Datasheets and collections MUST be private when they are created, and public only if their owner
  decides it.
- **FR-010**: What a person cannot see MUST NOT appear in lists, searches, counts, downloads or error messages.
- **FR-011**: Visitors MUST be able to list, search, open and download everything that is public.
- **FR-012**: A Datasheet MUST be downloaded with the same text that was generated or uploaded. The cost of an
  extraction is only shown to its owner.

**Accounts, keys and money**

- **FR-013**: Anyone MUST be able to register with a user name, an email and a password. The administrator MUST be
  able to close the registration.
- **FR-014**: Users MUST be able to save, check, replace and delete their key of the model provider. It MUST be
  stored encrypted, and never shown, written in a log or used for anything but their extractions.
- **FR-015**: The administrator MUST be able to sponsor accounts, each with a budget, under a total budget. An
  extraction paid by the service MUST NOT start if the money it can spend is not available.
- **FR-016**: The owner of an extraction MUST know who pays before it starts: the service or their own key.
- **FR-017**: The administrator MUST be able to create, disable and delete accounts, reset passwords and hide
  public content.
- **FR-018**: Users MUST be able to create and revoke access keys for client services.

**Service**

- **FR-019**: The contract of the API MUST be published by the service itself, and versioned.
- **FR-020**: The service MUST keep its data when it restarts, and work without its frontend and without SPHERE.
- **FR-021**: It MUST have a public check of its state that says nothing about its data.

### Key Entities

- **User**: user name, email, role (user or administrator), sponsored or not, budget, active or not. Has a
  profile.
- **Provider key**: belongs to a user. Provider, encrypted key, last four characters.
- **Datasheet**: belongs to a user. Name of the API, visibility. It can be in several collections of its owner.
- **Version**: belongs to a Datasheet. Number, date, origin, ACM2YAML text, validity and how it was produced.
- **Fact**: belongs to a generated version, with its pages and quotes.
- **Collection**: belongs to a user. Name, description, visibility.
- **Extraction**: belongs to a user. Input, state, stage, cost, who pays, error, and the version it produced.
- **Access key**: belongs to a user. Name, last use. Only a fingerprint is stored.

```text
User 1--* Datasheet 1--* Version 1--* Fact
User 1--* Collection *--* Datasheet
User 1--* Extraction 1--0..1 Version
User 1--0..1 Provider key          User 1--* Access key
```

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: A user with a key goes from the URL to the Datasheet with only the name and the URL.
- **SC-002**: A visitor reaches a public Datasheet without registering.
- **SC-003**: In every operation of the contract, no person sees private data of another.
- **SC-004**: No finished Datasheet is lost after a restart.
- **SC-005**: The money spent with the key of the service never passes the total budget by more than the requests
  in progress when it is reached.
- **SC-006**: No key of the model provider appears in an answer, a log, or in clear in the database.
- **SC-007**: A developer completes an extraction from a script using only the published contract.
- **SC-008**: Each pull request is tested automatically, with no cost.

## Assumptions

- The pipeline is `amint4api` 2.6.1 (specification 001), used through its contract. It only works with Claude
  Haiku 5.5, the model of every stage. Another model is another version of the pipeline, and must be measured.
- The first version of the service is 0.1.0. Continuous integration is its first task.
- "As in SPHERE" refers to its model: owner, collections, versions, and public or private. SPHERE has
  organisations, and here the owner is always a user. SPHERE allows one collection per pricing, and here a
  Datasheet can be in several. SPHERE does not accept ACM2YAML today.
- The email is not verified and there is no recovery by email at first: the administrator resets passwords.
- An extraction can take 20 minutes and cost 0.90 USD in an API with much documentation (IPGeolocation.io), or
  0.25 USD in a small one (Geocodify). The limits by default must let the first one finish.
- Small use: tens of users and few extractions at once, on one server.
- The key of the service belongs to its own workspace at Anthropic, with a monthly limit there. It is a second
  barrier, outside the service.
- The image for the reviewers carries no key. Its account sees the preloaded data. To extract with the key of
  the service, reviewers use the deployed service.

## Out of Scope

- Frontend and drawing of the Datasheets (specification 003).
- Images for the reviewers, preloaded data and deployment (specification 004).
- Organisations, sharing with specific people, favourites, followers and comments.
- Collections inside collections.
- Editing a Datasheet in the service, and comparing versions.
- Other model providers. Log in with SPHERE and publication in SPHERE.
