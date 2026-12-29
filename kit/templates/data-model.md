# Data model

The one data model of this project (SPEC-0075 rule 2, ADR-0677, ADR-1086). After the stack is accepted the steward
drafts the first two sections with `data_model_view.py draft --print` and asks the person the business choices. The
architect agent writes the other three in the `contract` brief's pull request, beside `contracts/openapi.json`, and a
fresh reviewer agent reviews them. Where a store runs is in `## Data stores` of `docs/architecture.md`, never here. The
rows below are invented examples (example.com); replace them with the product's own.

## Business view

Each entity is named as `docs/domain/entities.md` names it, and its data class is the one `docs/domain/data.md` gives:
`personal`, `health`, `payment`, `confidential` or `public`. A class not settled yet is `open`, never guessed.

| Entity | Keys | Personal data | Kept for | Who may see it |
|--------|------|---------------|----------|----------------|
| Studio | `id` | public | while the studio is listed | everyone |
| Booking | `id`; `studio_id` refers to Studio | personal | 12 months after `starts_at` | the person who booked and the studio's staff |

The person is asked one plain question for each business choice, with a recommendation: which data is kept, for how
long, and who may see it. The rest of this record is an engineering matter, settled in review (SPEC-0062 rule 9).

Approved by the person: (date and the words of the yes)

## Logical model

The entities and their relations. Each relation cites the business rule of `docs/domain/` it serves.

```mermaid
erDiagram
    Booking }o--|| Studio : "BR-1"
```

## Physical model

One subsection per store of `## Data stores`, in the form of its engine's profile (`config/data-engines/`). Each
constraint cites the `BR-<n>` it enforces or `engineering`; each index cites the main query it serves.

### bookings-db

| Table | Column | Type | Null | Default | Constraint |
|-------|--------|------|------|---------|------------|
| studio | `id` | `uuid` | no | generated | primary key (engineering) |
| studio | `name` | `text` | no | none | none |
| booking | `id` | `uuid` | no | generated | primary key (engineering) |
| booking | `studio_id` | `uuid` | no | none | foreign key to studio, delete refused (BR-1) |
| booking | `starts_at` | `timestamptz`, in UTC | no | none | unique with `studio_id` (BR-1) |
| booking | `email` | `text` | no | none | none |
| booking | `price` | `numeric(12,2)` | no | none | zero or more (engineering) |
| booking | `currency` | `char(3)` | no | none | none |

| Index | Columns | Serves |
|-------|---------|--------|
| `booking_studio_start` | `studio_id`, `starts_at` | Q-1 |

## Main queries

The reads and writes that matter, each with its volume from `## Needs` of `docs/architecture.md`.

| Query | What it does | Expected volume | Served by |
|-------|--------------|-----------------|-----------|
| Q-1 | the bookings of one studio on one day | 200 in the busiest hour | `booking_studio_start` |

## Lifecycle

- Tenancy: one shared schema; every booking carries its `studio_id`.
- Audit and history: each change to a booking is appended to a log with its time and who made it.
- Deletion and retention, `personal`: `email` is anonymised 12 months after `starts_at`.
- Deletion and retention, `public`: a studio's row is deleted when the studio is no longer listed.
- Backup and restore: one backup a day, restored within the `Recovery time:` of `## Needs`.
- Migrations: under `migrations/`, each with a down file as its way back.
