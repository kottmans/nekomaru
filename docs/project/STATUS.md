# Project Status — Nekomaru

**Current phase:** Phase 5 — Release and deployment: exit criteria met on 2026-12-14. The
maintainer performed the first production deployment of release 1.0.0 with DEPLOYMENT,
and its checks passed. Post-launch changes follow (T-046 to T-049), for release 1.1.0
**Overall state:** Phase 1 is complete and on GitHub (`ed3b60a6`, 2026-12-10, CI passing):
Danbooru and yande.re post URLs import end to end with their typed tags behind the fetch
protections. Gelbooru and Zerochan moved to Phase 4 by the maintainer's decision.
Zerochan imports end to end with the maintainer's username; Gelbooru is extension-only,
and its resolver is retired by T-033. Phase 4's server work is complete: implied tags on
every path, Safebooru through Danbooru, Konachan and Zerochan, and Gelbooru and Pixiv
links refused with a pointer to the extension.
**Last updated:** 2026-12-14
**Release:** 1.2.0, tagged on `322a23c3` (2026-12-14), published by the release workflow
(run 49377848501) with both images checked by digest: version 1.2.0, commit `322a23c3`,
`linux/amd64`. Its GitHub release lists the digests to deploy. Production runs it since
2026-12-14, updated from 1.1.0 by the maintainer with DEPLOYMENT's update procedure. The
packages are public ([OPS-003](DECISIONS.md#ops-003)).
**Last verified against repository:** 2026-12-14 (`origin/main` at `322a23c3`; CI passing)
**Owner:** Planner; task owners update their own entries

## Baseline

- Fork `kottmans/nekomaru` of `rr-/szurubooru`, public; Issues disabled; Actions enabled
  for the tests-only workflow, with only GitHub-owned actions allowed and commit pinning
  required.
- `main` started at `2c4686b8`, the commit the old production images were built from;
  the production database was at the matching migration head `5b5c940b4e78`
  ([DEC-002](DECISIONS.md#dec-002)) until the first deployment. Since 2026-12-14 it is at
  release 1.0.0's head, `9c3f6a1e2d47`.

## In progress

- **Production runs Nekomaru 1.2.0** since 2026-12-14, on PostgreSQL 19.0, in containers
  named `nekomaru`, `nekomaru-api` and `nekomaru-db`. 1.0.0 was
  deployed that night with DEPLOYMENT (server secret rotated, both migrations applied),
  and the maintainer updated it to 1.1.0 the same day with DEPLOYMENT's update
  procedure, its first use; every check passed and the way back was not needed. The
  instance has no other accounts, so the rotation's step 16 (other users' passwords) has
  nothing to do. DEPLOYMENT step 10 is done (maintainer, 2026-12-14): the old instance's
  containers and images, the closed window's two containers, the old media and database
  directories, the window's backup folder and the tools folder are removed. The live
  instance is now the only full copy of the collection; it has no backup of its own
  yet.
- Release 1.1.0, from the maintainer's requests after launch, all approved and closed:
  - [T-046](COMPLETED_TASKS.md#t-046): the navigation shows the wordmark alone.
  - [T-047](COMPLETED_TASKS.md#t-047): the featured artwork keeps its own shape and
    links to its post for viewers with `posts:view` itself.
  - [T-048](COMPLETED_TASKS.md#t-048): the first deployment's lessons in DEPLOYMENT and
    OPERATIONS, and the update procedure, approved in round 4 under the maintainer's
    decision, with two Medium limits accepted and recorded in DEPLOYMENT.
- [T-050](COMPLETED_TASKS.md#t-050), complete (review round 4 approved under
  [OPS-004's amendment](DECISIONS.md#ops-004-exclusive-database)): the containers named
  `nekomaru`, `nekomaru-api` and `nekomaru-db` with Nekomaru's icon in Unraid, and an
  update that replaces all three containers, the database first and alone. Release
  1.2.0 is next. [T-051](TASKS.md#t-051), ready, low priority, holds its two
  non-blocking items.
- [T-052](COMPLETED_TASKS.md#t-052), complete (review round 3 approved): the wordmark
  sits inside the Home pill, clear of its outline at every font size, and the bar takes
  no more room than before. A focused item's ring draws above its neighbours. It ships
  in the next release.
- [T-049](TASKS.md#t-049), ready, medium priority: a signed-in homepage sometimes gets
  the anonymous `/api/info` and shows no featured post until a reload. First seen in
  headless Firefox, then in production after the update.
- [T-010](TASKS.md#t-010) and [T-012](TASKS.md#t-012): their production steps ran in the
  window on 2026-12-14 (T-010's migration on the restored copy, checked before
  acceptance; T-012's upgrade to PostgreSQL 19.0). Their closing records are still to be
  written.
- [T-045](TASKS.md#t-045), deferred until after the first deployment (maintainer,
  2026-12-13): after an interrupted deployment block, confirm that Docker's outstanding
  work has ended, or stop, before resuming.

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
- [T-015](COMPLETED_TASKS.md#t-015) — the Gelbooru resolver, implemented and pushed, then
  cancelled: the maintainer made Gelbooru extension-only (2026-12-10), and T-033 retires
  the resolver. The Zerochan resolver ([T-016](TASKS.md#t-016)) stays in Phase 4.
- [T-014](COMPLETED_TASKS.md#t-014) — yande.re post URLs import end to end with their typed
  tags, through Moebooru's visibility filter (T-019); pushed.
- [T-017](COMPLETED_TASKS.md#t-017) — tags with their types, and the upload page's tag
  review and source field, checked end to end in the development instance and headless
  Chrome; pushed.
- [T-009](COMPLETED_TASKS.md#t-009) — Danbooru post URLs import their original file end to
  end in the development instance, with duplicates detected; pushed.
- [T-008](COMPLETED_TASKS.md#t-008) — every server-side download guarded, yt-dlp sandboxed,
  and no fetch URL saved as a source, with per-upload staging tokens; verified in the
  development instance; pushed.
- [T-011](COMPLETED_TASKS.md#t-011) — negated string filters include posts without a value,
  so `-source:*` works; pushed.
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
  pushed.
- [T-018](COMPLETED_TASKS.md#t-018), [T-019](COMPLETED_TASKS.md#t-019) and
  [T-020](COMPLETED_TASKS.md#t-020) — the design review's accepted limits followed up:
  offline fetch checks against redacted errors, yande.re's visibility filter, and tag
  import serialized with default-category changes; pushed.
- [T-022](COMPLETED_TASKS.md#t-022) — the three High findings round 2 of the combined
  review left open are closed. A sandbox start that runs out of time disables yt-dlp. A
  library scan is kept only when every library path opens alike in the sandbox.
  `fec0::/10` is refused, and aliases take the first known type. Approved in round 4, the
  final pass, with one accepted Medium limit; pushed.
- [T-023](COMPLETED_TASKS.md#t-023) to [T-025](COMPLETED_TASKS.md#t-025) — WEB_SPEC
  (WCAG 2.2 AA, measured rendered pairs and focus indicators), the Sticker theme and brand
  assets in every view, and the new homepage. Approved with follow-ups in round 3, the
  final pass, with three accepted Medium limits (T-026 to T-028). Pushed with the
  maintainer's approval (`7d8bd616`).
- [T-026](COMPLETED_TASKS.md#t-026) to [T-028](COMPLETED_TASKS.md#t-028) — the Phase 3
  follow-ups:
  - the post list's safety toggles are named buttons with `aria-pressed`, a 3:1 outline
    and a check mark, and the header wraps;
  - non-opaque category colours fall back to the link colour;
  - the feature action reads the saved post past both caches, and a tag must leave
    visible text.
  - The final-pass review approved T-027. The corrections to T-026 and T-028 were checked
    in Chrome and Firefox and accepted under the maintainer's delegation.
  - Pushed with the maintainer's approval (`d32641dd`).
- [T-035](COMPLETED_TASKS.md#t-035) — the video downloader's proxy reads CONNECT targets
  with the guarded parser, refuses malformed plain requests, and sends only the checked
  host and the declared body; approved in round 3. Pushed with the maintainer's approval
  (`3be34159`).
- [T-034](COMPLETED_TASKS.md#t-034) — a post's changed files get names of their own,
  with a random version token, so no media file is replaced in place; the replaced
  files go only once the database confirms the change committed, and the new ones only
  once it confirms it did not ([ARC-003](DECISIONS.md#arc-003)). Needs PostgreSQL 13 or
  later, which the Phase 5 window provides before the new images start. Approved in
  round 7 ([record](reviews/T-034.md)). Pushed with the maintainer's approval
  (`3be34159`).
- [T-041](COMPLETED_TASKS.md#t-041), [DEPLOYMENT](../DEPLOYMENT.md) — the deployment,
  backup and rollback procedure: the window works on fresh copies proven apart from the
  old stores, the new database and API run without network until the handover, only
  recorded and checked containers start or are stopped by a rollback, and accepting is
  starting the production database. Rehearsed eight times with podman. Approved in
  round 7 ([record](reviews/T-041.md)), with T-044 as its follow-up. Pushed with the
  maintainer's approval (`2ae9e381`).
- [T-044](COMPLETED_TASKS.md#t-044) — step 9 reopens only after a verified handover:
  - the stop check requires each inspection to succeed;
  - the handover records the containers it started with, and only once `verify` reports
    what the rotation's step 13 did;
  - the client starts only with that record and the handed-over backends running;
  - the rollback withdraws the record;
  - after an interrupted block, `settled` waits for Docker's outstanding work;
  - approved in round 3, the final pass ([record](reviews/T-044.md)), with one Medium
    accepted and followed up by T-045. Pushed with the maintainer's approval (`2ae9e381`).
- [T-043](COMPLETED_TASKS.md#t-043) — the administrator's check before tagging names the
  protecting ruleset by ID and requires an empty bypass list, and the tag is made only
  after it passes; approved in round 2 ([record](reviews/T-043.md)). Pushed with the
  maintainer's approval (`2ae9e381`).
- [T-040](COMPLETED_TASKS.md#t-040) — release images pinned by digest and version, rebuilt
  identically, and published by a release workflow only for a release tag
  ([OPS-002](DECISIONS.md#ops-002)), only while a ruleset nobody may bypass protects
  release tags, each image after its tag and the registry are checked at its push;
  approved in round 3, the final pass ([record](reviews/T-040.md)), with one Medium
  accepted and followed up by T-043. Pushed with the maintainer's approval (`2ae9e381`).
- [T-042](COMPLETED_TASKS.md#t-042) — the rotation tool's `verify` and `sample` name
  posts' files with their version token on Nekomaru's server, and still work on the
  baseline's; approved in round 1 ([record](reviews/T-042.md)). Pushed with the maintainer's
  approval (`2ae9e381`).
- [T-038](COMPLETED_TASKS.md#t-038) — votes stay private in post searches: a search is
  checked before the cache is read, each thread keeps its own user, a personal vote
  search matches only the account's own votes by its ID, and personal searches are never
  cached; approved in round 2 ([record](reviews/T-038.md)). Pushed with the maintainer's
  approval (`0aa1ecbb`).
- [T-039](COMPLETED_TASKS.md#t-039) — the result cache keeps one table under a lock, and
  its callers read it in one step; approved in round 1 ([record](reviews/T-039.md)).
  Pushed with the maintainer's approval (`0aa1ecbb`).
- [T-037](COMPLETED_TASKS.md#t-037) — the search cache keeps only counts and IDs, and a
  cached search loads its results in the current request's session; approved in round 1
  ([record](reviews/T-037.md)). Pushed with the maintainer's approval (`0aa1ecbb`).
- [T-036](COMPLETED_TASKS.md#t-036) — the result cache is cleared between tests, so a
  search cannot get another test's results; approved in round 1. Pushed with the
  maintainer's approval (`3be34159`).
- [T-016](COMPLETED_TASKS.md#t-016), [T-029](COMPLETED_TASKS.md#t-029) to
  [T-031](COMPLETED_TASKS.md#t-031) and [T-033](COMPLETED_TASKS.md#t-033) — Phase 4:
  - the server adds the tags implied by the tags an upload or edit adds, on every path;
  - Safebooru links import through Danbooru's API, for posts Safebooru shows;
  - Konachan imports through yande.re's code, and Zerochan with the maintainer's
    username, end to end;
  - Gelbooru and Pixiv links are refused before any request, at every destination of a
    link import, and the Gelbooru resolver is retired.
  - Approved by the independent review: T-029 to T-031 in round 1, T-016 and T-033 in
    round 2. T-033's open Medium limit is T-035.
  - Pushed with the maintainer's approval (`7d0d44c5`).
- **Phase 4 exit criteria met** (2026-12-11): REQ-033 to REQ-037 verified end to end in
  the development instance, and the work approved by the independent review.
- **Phase 3 exit criteria met** (2026-12-10):
  - REQ-040 to REQ-046, with the three accepted limits tracked as T-026 to T-028;
  - the WEB_SPEC §9 browser matrix passes in Chrome and Firefox;
  - signed-out visitors see only what the anonymous rank's privileges already allow;
  - the independent review approved the work. The favicon is a draft mark the maintainer
    may replace.
- **Phase 1 exit criteria met** (2026-12-10, with Gelbooru and Zerochan moved to Phase 4):
  - REQ-020 to REQ-028 and REQ-030 to REQ-032 verified for Danbooru (T-008, T-009, T-017);
  - REQ-029 for yande.re (T-014, T-019);
  - direct-media and yt-dlp uploads still work (the smoke test and T-022's development
    check);
  - duplicate detection is unchanged (T-009's end-to-end import);
  - the combined review and T-022's review closed with no open blocking finding.

## Next

1. A backup of the instance: the host's nightly backup covers its appdata, and the
   instance lives outside it, in its own directory on the array.
2. For the next release: T-052, complete (the wordmark kept inside the Home pill);
   T-049 (the homepage that sometimes shows no featured post); and T-051.
3. T-045 (deferred until after the first deployment); the importer's signed release
   (its Phase 5).

## Current risks

- **Resolved in production on 2026-12-14** by deploying 1.0.0: private votes through the
  search cache (T-038), server-side request forgery through URL uploads (upstream #792,
  T-008), the example server secret (rotated, T-013), and PostgreSQL 11 (now 19.0, T-012).
  The maintainer reports that the access proxy requires sign-in on every path, `/data/`
  included.
- **Automatic migrations** at container start make any schema change a production change
  on deploy; T-048's update procedure takes a database backup first.
- **The video downloader is off in production**: Docker's default seccomp profile refuses
  the sandbox it starts. Links that need it are refused with a clear message; allowing it
  (a profile that permits user namespaces) widens what the container may do and is a
  separate decision ([SEC-001](DECISIONS.md#sec-001)).
- **The first deployment's old instance and window records** stay on the host, stopped,
  until the maintainer removes them (DEPLOYMENT step 10).
