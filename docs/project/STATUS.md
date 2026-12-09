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

- [T-003](TASKS.md#t-003) — isolated development instance. Review round 3 requested
  changes ([record](reviews/T-003.md)); corrections await a fourth focused pass.

## Completed

- [T-001](COMPLETED_TASKS.md#t-001) — documentation convention adopted and fork baseline
  recorded; independent review approved on round 3 ([record](reviews/T-001.md)).
- [T-002](COMPLETED_TASKS.md#t-002) — baseline recorded: server suite passes (1257 passed),
  both images build; upstream's lint configuration does not run as written and its tree
  has existing lint findings (TESTING §9).

## Next

1. Fourth review pass of T-003 (F001, F008; F006 needs the maintainer's authorization).
   OPS-001 (release images, podman directly) was accepted by the maintainer.
2. T-004 upstream triage and T-005 CI replacement.
3. Phase 1 (NEKO-002) starts with T-006.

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
