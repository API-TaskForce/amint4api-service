# Research: Datasheet Catalogue and Extraction

## R1. Queue

- **Decision**: a table in PostgreSQL. The worker takes the next extraction with `FOR UPDATE SKIP LOCKED`.
- **Why**: extractions are few and long, and state, budget and queue change in one transaction. They survive
  a restart, which A-MINT loses because it keeps its tasks in memory.
- **Order**: by date, but at most one extraction of the same user runs while others wait (FR-003).
- **Alternatives**: Redis with Celery or RQ. Another service to run, with no requirement that needs it.

## R2. How an extraction runs

- **Decision**: the worker starts one process per extraction, as the contract of `amint4api` asks. The process
  sends its progress to the worker, and the worker writes it in the database.
- A process can be killed if it passes the maximum time or does not obey a cancellation, and its memory is
  freed at the end.
- The provider key goes to the process through its input, never in its arguments or environment, where other
  processes could read it.
- The pipeline tells its cost only at the end of each stage, and one can last ten minutes. The process adds the cost of each
  request to its messages, so that the cost is known if it has to be killed.
- If the worker dies, its processes notice it and stop before their next request.
- **Restart**: the worker leaves a sign of life in each extraction. The ones without it are marked as
  interrupted. They are not repeated, because that costs money.
- The working folder is deleted after storing the result. If the extraction fails, it is kept for 7 days.

## R3. Limits by default

- 1.50 USD and 45 minutes per extraction. The measured cases are 0.25 USD (Geocodify) and 0.89 USD and 20 minutes
  (IPGeolocation.io). The administrator can change both.

## R4. Budget

- **Decision**: when an extraction paid by the service is accepted, its limit is reserved in the budget of the
  account and in the total one, in one transaction. At the end, the reserve becomes the real cost.
- **Why**: without it, several extractions at once could pass the budget together.
- The real cost can pass the limit by the requests in progress (specification 001, R3). It is recorded.
- With their own key, users have the limit per extraction but no budget.

## R5. Sessions

- **Decision**: random tokens, stored as a fingerprint in the database. The browser gets them in a cookie that
  scripts cannot read; client services use access keys in `Authorization: Bearer`.
- **Why**: disabling an account or revoking a key works at once (US4, US5). A signed token (JWT) stays valid until it
  expires.
- Requests with the cookie that change something must come from the site itself (`SameSite` and `Origin`).
- An access key cannot change the account, its keys or the administration: that needs a session. If it is stolen, who has
  it cannot keep the account or create other keys. A wrong one is an error, and never a visitor.
- Passwords with Argon2id.

## R6. Provider keys

- **Decision**: encrypted with AES-256-GCM, with a secret that is only in the environment of the service. Only the
  last four characters are kept in clear. SPHERE keeps the keys of its users in the same way.
- They are checked with a free request that asks for the model.
- The key is read when the extraction starts. If it was deleted while it waited, the extraction fails and says it.
- Only `anthropic` is accepted. The list of providers of the API includes the others as not available, so that
  the frontend can show them as coming soon.

## R7. Who pays

- The user chooses it in each extraction, between what they have: `own_key` or `service`. If there is only one, it is
  that one. The answer says which one was used.

## R8. Visibility

- **Decision**: one function gives the condition that every query of Datasheets, versions, facts and collections
  must use. What cannot be seen answers 404, never 403.
- A Datasheet has one visibility for all its versions. A public collection only shows its public Datasheets, and its
  count only includes them. Its owner sees both numbers.
- The administrator does not see private content. They can hide public content, which then only its owner sees.
- The cost and the failures of an extraction belong to its owner. That the version is incomplete is public, because
  who reads it must know it.

## R9. Validation of uploaded Datasheets

- **Finding**: no reusable validator of ACM2YAML was found. The one of the pipeline needs the facts of an extraction,
  and none was seen in PRIME4API or in the SPHERE of API-TaskForce.
- **Decision**: a validator in the service, with the structural rules of the pipeline: header, types, units
  declared, periods, and references between plans and limits. It accepts unknown blocks and warns about them.
- It must accept the 86 Datasheets of the experiment (63 runs and 23 references). If one is refused, the rule is
  wrong.
- **Finding**: some of those Datasheets use YAML anchors, so they cannot be forbidden. An alias can also be used to
  make a small file grow without end. The limits are 1 MB and 200,000 elements once expanded.

## R10. Versions

- The service numbers them 1, 2, 3... `syntax_version` is the version of the language, not of the Datasheet: SPHERE
  confuses them today.

## R11. Repeated requests

- **Decision**: if the user already has an extraction of the same name and URL waiting or in progress, the service
  returns that one and does not create another.

## R12. Search

- By part of the name of the API, the collection or the user, without accents or capitals. PostgreSQL is enough.

## R13. Continuous integration and deployment

- Tests, style (Ruff), migrations from zero, contract and build of the image in each pull request.
- **To confirm by Daniel**: deploy only the versions with a tag, instead of each merge to `main`. The deployed service
  is the one the reviewers use, and it must not change during the review (4 February to 19 March). It changes the
  constitution, so it is proposed there as version 1.1.0.
