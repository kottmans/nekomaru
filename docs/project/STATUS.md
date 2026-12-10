# Project Status — Nekomaru

**Current phase:** Phase 1 — URL import repair (NEKO-002)
**Overall state:** Phase 1 implemented and verified in the development instance except the
Gelbooru and Zerochan end-to-end imports; the combined review approved every reviewed task
(round 2, the last correction round), with three High findings open that do not block;
nothing pushed since the baseline
**Last updated:** 2026-12-10
**Last verified against repository:** 2026-12-10 (`main` at `96d5205b`, local)
**Owner:** Planner; task owners update their own entries

## Baseline

- Fork `kottmans/nekomaru` of `rr-/szurubooru`, public; Issues disabled; Actions enabled
  for the tests-only workflow, with only GitHub-owned actions allowed and commit pinning
  required.
- `main` started at `2c4686b8`, the commit both production images were built from; the
  production database is at the matching migration head `5b5c940b4e78`
  ([DEC-002](DECISIONS.md#dec-002)).

## In progress

- [T-022](TASKS.md#t-022) — the three High findings round 2 of the combined review left
  open, closed: a sandbox start that runs out of time before its marker disables yt-dlp,
  only a complete library scan is kept, `fec0::/10` is refused, and aliases take the
  first known type in submission order. Review round 1 left one finding,
  [T-022-F001](reviews/T-022.md#round-1): the library scan could be kept with a sibling
  library the sandbox lacks. Round 2 found two path cases still open. Corrected:
  every library path ldd gives must open the same file in the sandbox. Awaiting
  re-review, not pushed. Round 3 found later mounts applied only to the final file.
  Corrected: they now apply to traversed directories, covered siblings and binds.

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
- [T-005](COMPLETED_TASKS.md#t-005) — tests-only CI; the first run on the fork passed
  (server suite 1257 passed). Phase 0 is complete.
- [T-015](TASKS.md#t-015) and [T-016](TASKS.md#t-016) — Gelbooru and Zerochan resolvers
  implemented and tested offline; their end-to-end imports wait for a Gelbooru API key and
  user ID and a Zerochan username. Not pushed.
- [T-014](COMPLETED_TASKS.md#t-014) — yande.re post URLs import end to end with their typed
  tags, through Moebooru's visibility filter (T-019); not pushed.
- [T-017](COMPLETED_TASKS.md#t-017) — tags with their types, and the upload page's tag
  review and source field, checked end to end in the development instance and headless
  Chrome; not pushed.
- [T-009](COMPLETED_TASKS.md#t-009) — Danbooru post URLs import their original file end to
  end in the development instance, with duplicates detected; not pushed.
- [T-008](COMPLETED_TASKS.md#t-008) — every server-side download guarded, yt-dlp sandboxed,
  and no fetch URL saved as a source, with per-upload staging tokens; verified in the
  development instance; not pushed.
- [T-011](COMPLETED_TASKS.md#t-011) — negated string filters include posts without a value,
  so `-source:*` works; not pushed.
- [T-006](COMPLETED_TASKS.md#t-006) — the URL download path characterized in the
  development instance, with 14 offline tests; approved in the combined review.
- [T-007](COMPLETED_TASKS.md#t-007) — URL import designed
  ([ARCHITECTURE §6a](ARCHITECTURE.md#arch-url-import-design)) and decided under the
  maintainer's delegation ([ARC-001](DECISIONS.md#arc-001),
  [SEC-001](DECISIONS.md#sec-001)). Combined review round 1 approved T-006 and found two
  Critical and five High findings in the design. Round 2 resolved or accepted the rest
  (follow-ups T-018 to T-020) and kept F001 and F002 Critical. Three verification passes
  resolved both in design; the design stands approved with no open finding.
- [T-021](COMPLETED_TASKS.md#t-021) — API route parameters decoded once, so names holding
  a percent escape or an encoded slash work from both clients (raised by importer T-009);
  not pushed.
- [T-018](COMPLETED_TASKS.md#t-018), [T-019](COMPLETED_TASKS.md#t-019) and
  [T-020](COMPLETED_TASKS.md#t-020) — the design review's accepted limits followed up:
  offline fetch checks against redacted errors, yande.re's visibility filter, and tag
  import serialized with default-category changes; not pushed.

## Next

1. A push of `main` up to the last approved commit, after the maintainer's approval. The
   combined review ([index](REVIEWS.md)) approved T-009, T-011, T-014 and T-019 in round 1
   and T-008, T-017, T-018, T-020 and T-021 in round 2, the last correction round, after
   which only Critical findings block.
2. The re-review of [T-022](TASKS.md#t-022)'s round 3 correction. T-022 closes the three
   High findings round 2 left open, none of them blocking. It is not part of the push in
   item 1.
3. T-015 and T-016 are blocked on a maintainer decision: their end-to-end imports need a
   Gelbooru API key and user ID and a Zerochan username in the development instance's
   configuration, or revised acceptance criteria.
4. T-010 is carried in from the triage and starts with a read-only duplicate count on
   production.

## Current risks

- **Server-side request forgery** through URL uploads exists in the code production runs
  (upstream #792; `SECURITY.md`): every route that fetches a `…Url` parameter, under its
  own privilege. Temporary uploads and custom post thumbnails keep fetched bytes
  unchecked, so an account allowed to use either that can reach `/data/` can read the
  fetched data back, including local files the server can read.
  Mitigated only by trusted accounts and the access proxy, whose route coverage is
  unverified. Fixed in the fork by T-008; production keeps the risk until the Phase 5
  deployment.
- **Server secret.** On 2026-12-09 the maintainer deferred the rotation (T-013) to the
  Phase 5 deployment window, to avoid a separate manual session. Until then the secret's
  protection of media URLs and password hashes cannot be relied on (`SECURITY.md`), so
  the access proxy is the only barrier in front of `/data/`, and whether it covers that
  path is unconfirmed.
- **Automatic migrations** at container start make any schema change a production change
  on deploy.
- **PostgreSQL 11** in production is past end of life (upgrade planned as
  [T-012](TASKS.md#t-012)).
