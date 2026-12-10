# Project Status — Nekomaru

**Current phase:** Phase 0 — Repository and environment setup
**Overall state:** Setup in progress; no functional change from upstream
**Last updated:** 2026-12-09
**Last verified against repository:** 2026-12-09 (baseline `2c4686b8`)
**Owner:** Planner; task owners update their own entries

## Baseline

- Fork `kottmans/nekomaru` of `rr-/szurubooru`, public, Actions and Issues disabled.
- `main` started at `2c4686b8`, the commit both production images were built from; the
  production database is at the matching migration head `5b5c940b4e78`
  ([DEC-002](DECISIONS.md#dec-002)).

## In progress

Nothing in progress.

## Completed

- [T-001](COMPLETED_TASKS.md#t-001) — documentation convention adopted and fork baseline
  recorded; independent review approved on round 3 ([record](reviews/T-001.md)).
- [T-002](COMPLETED_TASKS.md#t-002) — baseline recorded: server suite passes (1257 passed),
  both images build; upstream's lint configuration does not run as written and its tree
  has existing lint findings (TESTING §9).
- [T-003](COMPLETED_TASKS.md#t-003) — isolated development instance (`dev/nekomaru-dev`),
  approved after five review rounds ([record](reviews/T-003.md)).
- [T-004](COMPLETED_TASKS.md#t-004) — all 149 open upstream issues and 51 pull requests in
  the [register](../UPSTREAM.md#register); three tasks chosen (T-010 to T-012); seven
  [configuration checks](../UPSTREAM.md#configuration-checks) for the maintainer. Three
  review rounds ([record](reviews/T-004.md)); the last finding's correction was accepted
  under the maintainer's delegation.
- [T-013](COMPLETED_TASKS.md#t-013) — secret rotation: a tool that never overwrites a file
  and a procedure rehearsed on the development instance
  ([OPERATIONS](../OPERATIONS.md#rotate-secret)). Eight review rounds
  ([record](reviews/T-013.md)); the last correction was accepted under the maintainer's
  delegation.

## Next

1. The maintainer rotates the production secret with the procedure in
   [OPERATIONS](../OPERATIONS.md#rotate-secret), and confirms the access proxy's route
   coverage.
2. T-005 CI replacement, the last task of Phase 0.
3. Phase 1 (NEKO-002) starts with T-006; T-010 and T-011 are carried in from the triage.

## Current risks

- **Server-side request forgery** through URL uploads exists in the code production runs
  (upstream #792; `SECURITY.md`): every route that fetches a `…Url` parameter, under its
  own privilege. Temporary uploads and custom post thumbnails keep fetched bytes
  unchecked, so an account allowed to use either that can reach `/data/` can read the
  fetched data back, including local files the server can read.
  Mitigated only by trusted accounts and the access proxy, whose route coverage is
  unverified, until NEKO-002.
- **Server secret.** Until it is rotated with the rehearsed procedure (T-013), its
  protection of media URLs and password hashes cannot be relied on (`SECURITY.md`); the
  access proxy is then the only barrier in front of `/data/`. The maintainer answered the
  other configuration checks on 2026-12-09, apart from the proxy's route coverage.
- **Automatic migrations** at container start make any schema change a production change
  on deploy.
- **PostgreSQL 11** in production is past end of life (upgrade planned as
  [T-012](TASKS.md#t-012)).
- **Upstream workflows publish images** if Actions were enabled before T-005.
