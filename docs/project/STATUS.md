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

- [T-001](TASKS.md#t-001) — documentation set and decisions. Review round 1 requested
  changes ([record](reviews/T-001.md)); corrections await the focused re-review.
- [T-002](TASKS.md#t-002) — baseline build and test record.

## Blocked

- [T-003](TASKS.md#t-003) — needs `podman-compose` installed on the development
  workstation by the maintainer.

## Next

1. Focused re-review of the T-001 corrections, after private vulnerability reporting is
   enabled on the repository.
2. Finish T-002, then T-003 once unblocked.
3. T-004 upstream triage and T-005 CI replacement.
4. Phase 1 (NEKO-002) starts with T-006.

## Current risks

- **Server-side request forgery** through URL uploads exists in production today
  (upstream #792; `SECURITY.md`). Mitigated only by trusted accounts and the access
  proxy until NEKO-002.
- **Server secret strength is unverified.** It protects media URLs and password hashes
  (`SECURITY.md`); the maintainer will check it later.
- **Automatic migrations** at container start make any schema change a production change
  on deploy.
- **PostgreSQL 11** in production is past end of life.
- **Upstream workflows publish images** if Actions were enabled before T-005.
