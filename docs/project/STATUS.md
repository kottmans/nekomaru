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

- [T-004](TASKS.md#t-004) — upstream triage, in review: all 149 open issues and 51 open
  pull requests are in the [register](../UPSTREAM.md#register), with three proposed tasks
  and seven configuration checks awaiting the maintainer. Round 1 requested changes
  ([record](reviews/T-004.md)); the corrections await a focused re-review.

## Completed

- [T-001](COMPLETED_TASKS.md#t-001) — documentation convention adopted and fork baseline
  recorded; independent review approved on round 3 ([record](reviews/T-001.md)).
- [T-002](COMPLETED_TASKS.md#t-002) — baseline recorded: server suite passes (1257 passed),
  both images build; upstream's lint configuration does not run as written and its tree
  has existing lint findings (TESTING §9).
- [T-003](COMPLETED_TASKS.md#t-003) — isolated development instance (`dev/nekomaru-dev`),
  approved after five review rounds ([record](reviews/T-003.md)).

## Next

1. Review of T-004; the maintainer's decisions on proposals P-1 to P-3 and the
   [configuration checks](../UPSTREAM.md#configuration-checks).
2. T-005 CI replacement.
3. Phase 1 (NEKO-002) starts with T-006.

## Current risks

- **Server-side request forgery** through URL uploads exists in the code production runs
  (upstream #792; `SECURITY.md`): every route that fetches a `…Url` parameter, under its
  own privilege. Temporary uploads and custom post thumbnails keep fetched bytes
  unchecked, so an account allowed to use either that can reach `/data/` can read the
  fetched data back, including local files the server can read.
  Mitigated only by trusted accounts and the access proxy, whose route coverage is
  unverified, until NEKO-002.
- **Server secret strength is unverified.** It protects media URLs and password hashes
  (`SECURITY.md`); the maintainer will check it with the other
  [configuration checks](../UPSTREAM.md#configuration-checks).
- **Automatic migrations** at container start make any schema change a production change
  on deploy.
- **PostgreSQL 11** in production is past end of life (upgrade proposed as
  [P-3](../UPSTREAM.md#proposed-tasks)).
- **Upstream workflows publish images** if Actions were enabled before T-005.
