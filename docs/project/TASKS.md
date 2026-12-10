# TASKS.md — Nekomaru

**Purpose:** Unfinished work: ready, active, blocked or in review.
**Owner:** Planner (definitions); Implementer and Researcher (status of their own tasks)
**Last updated:** 2026-12-10
**Update when:** A task is added, starts, is blocked, changes scope, or closes.

Closed tasks move to [COMPLETED_TASKS](COMPLETED_TASKS.md) in the same update that closes
them. Statuses: Proposed · Ready · In Progress · Blocked · In
Review · Complete · Cancelled. Review policy: [TESTING §7](TESTING.md#review-policy).

---

## Phase 1 — URL import repair (NEKO-002)

<a id="t-015"></a>

## T-015 — Implement the Gelbooru resolver

**Status:** Implemented; on hold by the maintainer's decision (2026-12-10). Server-side
Gelbooru import is deferred. Its end-to-end import would need a Gelbooru account's API key
and user ID. Gelbooru's terms of service, read on 2026-12-10, forbid using "any automated
process to retrieve or index any portion of the site", except public search engines. That
needs a decision before a key is configured. Until one is configured, Gelbooru links are
refused with an error that says so.
**Owner:** Implementer
**Phase:** 1
**Depends on:** T-017
**Relevant context:** REQ-029 to REQ-031; REQ-021 to REQ-028 as they apply to Gelbooru;
the API key and user ID Gelbooru may require are instance configuration, never committed

### Acceptance criteria

From [ARC-001](DECISIONS.md#arc-001) as amended and [ARCHITECTURE §6a](ARCHITECTURE.md#arch-url-import-design):

- The Gelbooru resolver joins the registry: the post request and the tag-type requests carry the configured key, bound to the API origin; tag types are fetched in requests of at most 100 names within a URL length limit, checked for completeness, and a failed or partial lookup imports the rest with `null` types and reports it; without a configured key the link fails with an error that says so; the response format and type codes are verified against the live API with an account.
- Offline tests with synthetic answers cover the exact hosts and post route, the ID
  grammar and an invalid ID on the post route, look-alikes, an omitted original, a
  refused, rate-limited, slow and malformed answer, an API redirect, and a checksum
  mismatch where a checksum applies.
- With synthetic markers as configured values, no marker reaches a media request, log,
  error, exception or response.
- Every Gelbooru API request counts in the limiter, and a 429 starts the shared cooldown.
- A Gelbooru post imports end to end in the development instance with its tags under the
  tag rules, and importing it again is refused as a duplicate.

### Implementation record — 2026-12-10

`server/szurubooru/func/sources/gelbooru.py` joins the registry. `gelbooru.com`
`/index.php` with exactly one each of `page=post`, `s=view` and `id=<id>` is a post URL;
a missing or repeated selector or an invalid ID there is an error. Without
`url_import.sites.gelbooru.user_id` and `api_key`, a link fails with "Importing from
Gelbooru needs settings this instance does not have." before any request, and Gelbooru
is not listed in `importSites`. With them, the post request and the tag-type requests (at
most 100 names and about 1,800 characters of names each) carry the key in the query
string, as Gelbooru documents, to the API origin only, with no redirects; neither the key
nor the user ID appears in an error, a log or a media request. Type codes 0, 1, 3, 4 and
5 map to general, artist, copyright, character and meta; a name a type request did not
answer gets no type, and the preview then says `typesIncomplete`, which the upload page
shows. `md5` is checked.

Tests: `tests/func/test_sources_gelbooru_zerochan.py`, with synthetic answers shaped
after Gelbooru's documentation. In the development instance an unconfigured Gelbooru link
is refused with that error.

**Not verified:** the live response format and type codes, and an end-to-end import, both
of which need the account values in the development instance's configuration.

---

<a id="t-016"></a>

## T-016 — Implement the Zerochan resolver

**Status:** Implemented; the end-to-end import awaits a Zerochan username from the
maintainer; review deferred to the combined review
**Owner:** Implementer
**Phase:** 1
**Depends on:** T-017
**Relevant context:** REQ-029 to REQ-031; REQ-021 to REQ-028 as they apply to Zerochan;
the User-Agent with a Zerochan username that its API requires is instance configuration,
never committed

### Acceptance criteria

From [ARC-001](DECISIONS.md#arc-001) as amended and [ARCHITECTURE §6a](ARCHITECTURE.md#arch-url-import-design):

- The Zerochan resolver joins the registry: requests carry the User-Agent Zerochan requires, built from the configured username and bound to the API origin; without a configured username the link fails with an error that says so; tags arrive with `null` types and normalized names; the meaning of `hash` and the answer for a missing entry are established against the live API, and `hash` is used as a checksum only if it is the file's MD5.
- Offline tests with synthetic answers cover the exact hosts and post route, the ID
  grammar and an invalid ID on the post route, look-alikes, an omitted original, a
  refused, rate-limited, slow and malformed answer, an API redirect, and a checksum
  mismatch where a checksum applies.
- With synthetic markers as configured values, no marker reaches a media request, log,
  error, exception or response.
- Every Zerochan API request counts in the limiter, and a 429 starts the shared cooldown.
- A Zerochan post imports end to end in the development instance with its tags under the
  tag rules, and importing it again is refused as a duplicate.

### Implementation record — 2026-12-10

`server/szurubooru/func/sources/zerochan.py` joins the registry. `www.zerochan.net` and
`zerochan.net` `/<id>` are post URLs (other single segments are tag pages and are not
recognized); a malformed ID there is an error. The API is asked at `www.zerochan.net`,
because `zerochan.net` only redirects there. Without `url_import.sites.zerochan.username`,
a link fails with "Importing from Zerochan needs settings this instance does not have."
before any request; with it, the API request carries the User-Agent
`Nekomaru - <username>` that Zerochan's rules require, and media requests carry the
general User-Agent. Tags arrive without types and are normalized by the tag rules; the
upload page lists them under "no type".

**Established on 2026-12-10:** `hash` is the MD5 of the full file (it matched a downloaded
file), so it is checked; a missing entry is HTTP 404 with an empty JSON object.

Tests: `tests/func/test_sources_gelbooru_zerochan.py`. In the development instance an
unconfigured Zerochan link is refused with that error.

**Not verified:** an end-to-end import, which needs the username in the development
instance's configuration.

---

<a id="t-022"></a>

## T-022 — Close the High findings the combined review left open

**Status:** In Review
**Owner:** Implementer
**Phase:** 1 (follow-up to the combined review; not a Phase 1 deliverable)
**Depends on:** T-008, T-017
**Relevant context:** [T-008-F003 and T-008-F005](reviews/T-008.md#round-2),
[T-017-F001](reviews/T-017.md#round-2); SEC-001; ARCHITECTURE §6a
**Risk:** Medium — sandbox availability, the outbound address policy and tag
categorization
**Required checks:** server suite, lint on changed files; independent review

### Scope

The three High findings round 2 of the combined review left open below the final-round
threshold, under the maintainer's delegation.

### Acceptance criteria

- A sandbox run that ends at its time limit before the relay's start marker is a failed
  start: after a passed probe it disables yt-dlp until the next probe is due.
- A library scan counts as complete only when `ldd` listed every library, and only a
  complete scan is kept. A failure of the scan is told apart from the errors musl's `ldd`
  prints after listing everything.
- The deprecated IPv6 site-local range (`fec0::/10`) is refused without configuration.
- When normalization and alias merging both apply, a tag takes the known type whose name
  came first in the submitted list.
- Each correction has a test that fails without it.

### Implementation record — 2026-12-10

- **T-008-F003, start timeouts.** `_kill` returns what the sandbox wrote to stderr. A run
  that times out without the start marker raises `_StartFailed`, so `extract_url`
  invalidates availability as it does for a start without the marker. A timeout after
  the marker stays an extraction error.
- **T-008-F003, library scans.** In the server image, musl's `ldd` exits 127 for 167 of
  the 174 files scanned, after listing every library: run on its own, a Python extension
  module lacks the interpreter's symbols. Scanned on its own, a library that a wheel
  bundles (the Pillow AVIF and HEIF plugins) cannot find the bundled libraries beside it
  either. `_shared_libraries` accepts exactly these two errors, the second only when the
  library is in the same directory, which is bound whole. Any other error, a failure that
  prints nothing, or a library listed as `not found` returns None. `_runtime_binds` then
  keeps nothing, as before.
- **T-008-F005.** `fec0::/10` is in `_ALWAYS_REFUSED`, which the guarded fetch and the
  proxy share.
- **T-017-F001.** `Plan.type_positions` records where in the submitted list each known
  type's name was, also when a later spelling's type fills an earlier untyped one.
  `apply` merges aliases by the smallest position, not by the order of `Plan.typed`.

**Tests:**
- `tests/func/test_video_downloader.py`:
  - a fake bubblewrap that hangs before the marker (a failed start), and one that hangs
    after it (an extraction error);
  - a start that runs out of time after a passed probe, which disables the downloader;
  - `ldd` answers: relocation errors only (complete); a missing library, an unreadable
    file, glibc's `not found` and an unexplained failure (each incomplete); a bundled
    library beside the one needing it (complete);
  - an incomplete scan is not kept;
  - this image's real scan is complete and kept.
- `tests/func/test_fetch.py`: `fec0::1` and `feff:ffff::1` refused.
- `tests/api/test_post_tag_import.py`, through the post edit handler:
  - an untyped first spelling, an alias typed `artist`, then a later spelling typed
    `character`: the tag goes to `artist`;
  - the same with the spelling's type first: the tag goes to `character`.

**Mutation check:** against the previous source, 9 of the 15 new tests fail. The 6 that
pass on both are guards: the timeout after the marker, the accepted `ldd` output, the
scan not kept, the real scan and the second tag order.

**Checks:** the full server suite offline in a fresh testing image: 1629 passed, 10
skipped (network tests), 1 xfailed. The real-sandbox tests ran there. black, isort and
flake8 are clean on the changed files.

**Development instance,** rebuilt at `62372910`: `/api/info` reports `videoDownloader`
true and the smoke test passes 15 of 15. Inside the server container the probe passed in
0.2 s, the library scan was complete and kept (44 binds), and yt-dlp found an archive.org
sample video's MP4 through the sandbox in 1.9 s.

### Review round 1 correction — 2026-12-10

[T-022-F001](reviews/T-022.md#round-1): the missing-library exception accepted any file
of that name beside the library needing it, including a library bound on its own outside
the directories bound whole. The sibling was then absent from the sandbox, and the scan
was kept.

- `_runtime_binds` computes the covered files before scanning: the files it scans from
  the directories bound whole whose real path, after symbolic links, is also inside one
  of them. Such a file is in the sandbox at the same path, and its own scan lists its
  libraries.
- `_shared_libraries` accepts musl's missing-library error only when the sibling's path
  is a covered file. Any other sibling makes the scan incomplete, so nothing is kept.

**Tests** (`tests/func/test_video_downloader.py`):
- the sibling check alone: a covered sibling (complete), and an existing sibling that is
  not covered (incomplete);
- through `_runtime_binds` over a synthetic runtime:
  - a bundled library in a directory bound whole keeps the scan;
  - a bundled sibling that is a symbolic link to a file outside that directory is not
    kept;
  - a library outside the directories bound whole, whose existing sibling ldd cannot
    load, is not kept.

The fake-ldd test that ignored its arguments now accepts the second one.

**Mutation check:** against `62372910`, 4 of the 6 new or changed tests fail. The covered
sibling test fails only because the old function takes one argument. The two that pass
on both are guards: the bundled library in a directory bound whole, and the incomplete
scan not kept.

**Checks:**
- The full server suite offline in a fresh testing image: 1633 passed, 10 skipped
  (network tests), 1 xfailed. This image's real scan is still complete and kept.
- black, isort and flake8 are clean on the changed files.
- This image has no symbolic links in its Python directories.

**Development instance,** rebuilt at `7a446633`: `/api/info` reports `videoDownloader`
true and the smoke test passes 15 of 15. Inside the server container the library scan
was complete and kept (44 binds, 0.2 s), the probe passed, and `extract_url` returned the
same archive.org sample's MP4 in 13.2 s, including its probe from a fresh process.

### Review round 2 correction — 2026-12-10

[T-022-F001](reviews/T-022.md#round-2) stayed open for two path cases that still let an
incomplete bind list be kept:
- a covered sibling whose final target was inside a directory bound whole, reached
  through a link outside it;
- a needing library that musl named by its run-path spelling. Read lexically, a link
  followed by `..` pointed at a different directory.

The listed libraries had the same weakness: `_shared_libraries` normalized every path
ldd gave. In the testing image, 6 of the 51 distinct paths ldd lists are spelled with
`..`, from `$ORIGIN/../…` run paths and `/usr/lib/../lib`.

- **Covered files** are the scanned files with no symbolic link anywhere in their path:
  not a link, and their real path equal to their path.
- **The sibling exception** applies only when ldd names the needing library by a
  normalized path, without `.`, `..` or doubled separators. The sibling beside it
  must be covered. Nothing is normalized before the comparison.
- **Every library path ldd lists** is kept as spelled. `_runtime_binds` builds the
  bind list, then checks each spelling with `_opens_alike`, which follows it part by
  part:
  - Each directory it passes through, including one it leaves by `..`, must be a real
    directory here, not a link. It must also be present in the sandbox: a directory
    bound whole, inside one, or a parent of a bind destination.
  - A file inside a directory bound whole must be a regular file.
  - Any other file must be bound on its own. Only such a file may be a link here,
    because bubblewrap resolves the link when it binds it.
  - A file under a later mount (`/etc/ssl/certs`, `/dev`, `/tmp`, the sandbox's own
    directory) does not count.
  - Any spelling that fails leaves the scan unkept.

In the testing image every directory in a listed path is a real directory, and all 10
missing-library errors name the needing library by a normalized path.

**Tests** (`tests/func/test_video_downloader.py`). The round 1 tests through
`_runtime_binds` are replaced by a synthetic runtime whose ldd listing uses the loader's
spellings (`…/pkg/../pkg.libs/…` and `…/lib/../lib/…`):
- the wheel layout keeps the scan and binds the outside library;
- seven layouts leave it unkept:
  - a sibling linked outside;
  - a sibling linked through a link outside (round 2's first case);
  - a needing library spelled through a link and `..` (round 2's second case);
  - a listed library spelled through a link and `..`;
  - a listed library spelled through a directory the sandbox lacks;
  - a library under a later mount;
  - a library bound on its own with an unbound sibling;
- the sibling check alone rejects a needing library spelled with `..`.

**Mutation check:** against `7a446633`, with the test copy tolerating that the old
module has no `_MOUNTED_AFTER`, 6 of the 9 new tests fail. The 3 that pass on both are
guards: the wheel layout, the sibling linked outside and the unbound sibling, which
round 1 already fixed.

**Checks:**
- The full server suite offline in a fresh testing image: 1639 passed, 10 skipped
  (network tests), 1 xfailed. The real scan, which includes musl's `..` spellings, is
  still complete and kept.

**Development instance,** rebuilt at `96d5205b`: `/api/info` reports `videoDownloader`
true and the smoke test passes 15 of 15. Inside the server container, `extract_url` from
a fresh process returned the archive.org sample's MP4 in 2.3 s, probe included. The scan
was complete and kept with 44 binds, and a second scan took 0.2 s.

### Review round 3 correction — 2026-12-10

[T-022-F001](reviews/T-022.md#round-3) stayed open because the later mounts were
applied only to a path's final file:
- a directory a later mount covers could still be traversed and left by `..`;
- a covered sibling under a later mount could still qualify for the exception.

- `_hidden(path)` says whether a mount made after the runtime's binds covers a path.
  `_MOUNTED_AFTER` also names `/etc/ssl/cert.pem`, the CA link `_bwrap_command`
  makes.
- `_opens_alike` rejects a spelling that passes through a hidden directory, as well
  as one that ends at a hidden file.
- Covered files exclude hidden ones.
- A scan whose bind list has a hidden destination is not kept.

**Tests** (`tests/func/test_video_downloader.py`):
- Two more unkept layouts:
  - a listed library spelled through a hidden directory and out of it by `..`;
  - a covered sibling under a later mount.
- A directory bound whole under a later mount leaves the scan unkept even when no path
  ldd gives leads there.
- Every mount `_bwrap_command` adds after the runtime binds is covered by `_hidden`.
  An option the test does not classify fails it.

**Mutation check:** against `96d5205b`, all 4 new tests fail. The later-mount case from
round 2 passes on both.

**Checks:**
- The full server suite offline in a fresh testing image: 1643 passed, 10 skipped
  (network tests), 1 xfailed. The real scan is still complete and kept.
- black, isort and flake8 are clean on the changed files.

**Development instance,** rebuilt at `90151b71`: `/api/info` reports `videoDownloader`
true and the smoke test passes 15 of 15. Inside the server container, `extract_url` from
a fresh process returned the archive.org sample's MP4 in 6.0 s, probe included. The scan
was complete and kept with 44 binds.
- black, isort and flake8 are clean on the changed files.

<a id="t-010"></a>

## T-010 — Prevent duplicate posts from concurrent uploads

**Status:** Proposed
**Owner:** Implementer
**Phase:** 1 (carried in from the upstream triage; not a Phase 1 deliverable)
**Depends on:** a read-only count of duplicate checksums in the production database,
written by the agent and run by the maintainer (AGENTS §7)
**Relevant context:** upstream #539, PR #731 and #498; REQ-003; triage proposal P-1 in
[UPSTREAM](../UPSTREAM.md#proposed-tasks)
**Risk:** Medium to high — a schema change, applied automatically when the container
starts

### Scope

Make lookups by checksum tolerate duplicates that already exist; add a unique index on
`post.checksum` through an Alembic migration whose pre-check reports existing duplicates;
report a constraint violation as the existing "already uploaded" error. The same race in
tag creation (#498) is out of scope.

### Acceptance criteria

- An automated test shows two concurrent uploads of one file producing one post and one
  "already uploaded" error.
- Upload and exact reverse search no longer fail with a server error when duplicates
  already exist.
- The migration stops with a clear message while duplicates exist, and is tested against a
  copy of a production database before any deployment (REQ-003); copying that data needs a
  recorded maintainer decision.

---

## Phase 5 — Release and deployment

<a id="t-012"></a>

## T-012 — Plan and rehearse a PostgreSQL major-version upgrade

**Status:** Proposed
**Owner:** Implementer; the maintainer performs every production step
**Phase:** 5
**Depends on:** the Phase 5 backup and rollback procedure; a recorded maintainer decision
before production data is copied for the rehearsal (AGENTS §7)
**Relevant context:** upstream #612; NFR-005; triage proposal P-3 in
[UPSTREAM](../UPSTREAM.md#proposed-tasks)
**Risk:** High — production data

### Scope

Choose the target PostgreSQL version; write a dump-and-restore upgrade with a verified
backup and a rollback; rehearse it on a restored copy using the development instance; and
record the result in the Phase 5 operations documentation.

### Acceptance criteria

- The upgrade and rollback procedure is documented and has been rehearsed end to end on a
  restored copy, with the rehearsal's results recorded.
- The server test suite passes against the target version.
- The production upgrade happens only as a maintainer action.
