# Data Model: Datasheet Catalogue and Extraction

Every table has `id` (UUID) and `created_at`. Money is in USD with 6 decimals.

## user

| Field | Rules |
|-------|-------|
| `username` | 3 to 30 characters, letters, numbers, `-` and `_`. Unique without capitals. Part of the public profile |
| `email` | Unique without capitals. Only its owner and the administrator see it |
| `password_hash` | Argon2id. The password has 10 characters or more |
| `role` | `user` or `admin` |
| `active` | A disabled account cannot log in, and its public content is not shown |
| `sponsored`, `budget_usd` | Whether it can use the key of the service, and how much |

Spent and reserved money are calculated from its extractions, not stored.

## session and access_key

`user_id`, `token_hash` (unique), `last_used_at`. A session has `expires_at` (30 days without use). An access key has
`name` and `last4`. Revoking it deletes it.

## provider_key

`user_id`, `provider` (`anthropic`), `ciphertext`, `last4`, `checked_at`. One per user and provider.

## datasheet

| Field | Rules |
|-------|-------|
| `owner_id` | |
| `name` | 1 to 200 characters. Unique per owner, without capitals |
| `url` | Page of the API. Optional in an uploaded one |
| `visibility` | `private` (default) or `public` |
| `hidden_at` | Set by the administrator. Its owner cannot undo it |
| `updated_at` | Last change of its name, visibility or versions. The lists are in this order |

## version

| Field | Rules |
|-------|-------|
| `datasheet_id`, `number` | 1, 2, 3... Unique together. Never changes or is used again |
| `origin` | `generated`, `uploaded` or `reference` |
| `yaml` | The same text that was generated or uploaded |
| `valid`, `errors`, `warnings` | An uploaded one is always valid |
| `datasheet_date`, `currency`, `plan_count` | Read from the text, for the lists |
| `extraction_id` | Only if it was generated here |
| `produced_by` | Package, base version and model |
| `incomplete` | Public |

## fact

`version_id`, `code` (`F001`), `kind`, `conflict` (its sources disagree), `data` (the fact as `amint4api` gives it, with its evidence).

## collection and collection_datasheet

`owner_id`, `name` (unique per owner), `description`, `visibility`, `hidden_at`, `updated_at`. The second table joins a collection and a
Datasheet of the same owner, once.

## extraction

| Field | Rules |
|-------|-------|
| `user_id`, `name`, `url`, `domains` | What was asked |
| `datasheet_id` | Set if the result is a new version of an existing Datasheet |
| `paid_by` | `own_key` or `service` |
| `limit_usd`, `cost_usd` | |
| `state`, `stage` | See below |
| `error_code`, `error_message`, `failures` | Failed calls and pages |
| `cancel_requested_at`, `started_at`, `finished_at`, `heartbeat_at` | |

```text
waiting -> running -> completed
   |          |-----> failed        (no sources, provider, credential, limit, time, internal)
   |          |-----> cancelled
   |          |-----> interrupted   (the service stopped)
   |-> cancelled
```

An extraction that is `waiting` or `running` and paid by the service reserves `limit_usd`. In the other states, what
counts is `cost_usd`.

A completed extraction creates the Datasheet (private) and its version 1, or a new version. If the name is taken by
another Datasheet of the user, a number is added to it.

## service_settings

One row: registration open, total budget, limit and maximum time per extraction, extractions at once.

## Deletion

- Datasheet: its versions, facts and places in collections. The extraction stays, for the money, without its content.
- Collection: only the collection.
- User: everything, except that the cost of the extractions paid by the service stays, without the user, the name or the
  URL. The ones in progress are cancelled. The same happens if the account is disabled or stops being sponsored.
