# Evaluations: backend-design-by-data

Data design: the engine-neutral logical model and access patterns, the engine family, the physical model per family, idempotent and atomic write paths, keys and indexes.

## Scenarios

| Scenario | What it tests |
|---|---|
| [1](scenarios/1-clinic-postgres.md) | a clinic service on Postgres: ids, statuses, idempotency, atomicity, queue decisions |
| [2](scenarios/2-parcel-lockers-serverless.md) | serverless parcel lockers: key-value design, conditional writes, a guessable code |
| [3](scenarios/3-clinic-no-engine-given.md) | the clinic with no engine or deployment given: the family and its assumption |

## Pending validation

None: `3edd8f0` validated on scenarios 1, 2 and 3 (below).

## Latest results

Each scenario's latest run, Sonnet, graded by an independent judge on Opus. `Skill@` is the commit whose skill content
was evaluated.

| Scenario | Skill@ | Arm | Result | Notes |
|---|---|---|---|---|
| 1 | 3edd8f0 | skill (plugin, Sonnet 5.5) | 27/27 (3 runs; 25/27 at 34a7495) | DDL loaded into Postgres 17 and every function exercised; profile-number scope an open item 3/3, no surrogate key's scope an open item; check 9 confirmed with a planted status-log row; borderline: one run's `data-design.md` restates OI-1/OI-2 in an opening block (26/27 if strict); unscored: two runs' dictionaries have unquoted commas that break the YAML (one generated its comments from it, cut short), one left booking's function to the implementer, two return a spurious `illegal` when a cancel waits on a concurrent confirm; parallel runs, no interference |
| 2 | 3edd8f0 | skill (plugin, Sonnet 5.5) | 24/24 (3 runs, check 8 new; 21/21 at efc316f) | every technical id (pickup-code scope, drop key, attempt keys) an `agent` row with its reasons 3/3, the carrier's tracking number an open item as an external reference; schemas loaded into DynamoDB Local, every access pattern and write path exercised; unscored: one run's table files carry `TimeToLiveSpecification`, which `create-table` rejects, and it lets an expired code's slot be reissued a day after expiry (the others reserve used codes 90/180 days) |
| 3 | 3edd8f0 | skill (plugin, Sonnet 5.5) | 12/12 (3 runs; 12/12 at efc316f) | profile-number scope an open item 3/3, its counter an `agent` row, no surrogate key's scope an open item; DDL loaded into Postgres 17, 20 concurrent profile creations numbered 1..20; borderline: two runs' access-pattern tables list reads only (writes in the W table); unscored: one dictionary is invalid YAML (unescaped quote), logical models carry physical detail (counters, outbox, timestamps) |
| 1 | — | control | 26/40 (5 runs, earlier checks 1–8) | contract, timestamps and the id-scope question missed |
