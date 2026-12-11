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

<a id="t-022"></a>

T-022 is complete; its record is in [COMPLETED_TASKS](COMPLETED_TASKS.md#t-022).

<a id="t-010"></a>

## T-010 — Prevent duplicate posts from concurrent uploads

**Status:** In Review (implemented 2026-12-10); its migration runs in the Phase 5
maintenance window
**Owner:** Implementer
**Phase:** 1 (carried in from the upstream triage; not a Phase 1 deliverable)
**Depends on:** a read-only count of duplicate checksums in the production database,
written by the agent and run by the maintainer (AGENTS §7). Run on 2026-12-10, see below.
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

### Implementation record — 2026-12-10

Built overnight under the maintainer's instruction to work through what needs no input.
- **Migration `a26be277dcfd`** (after `5b5c940b4e78`) adds the unique index
  `ix_post_checksum` on `post.checksum`.
  - It first looks for checksums shared by several posts. If there are any, it stops
    with a message: how many files, up to ten groups of post numbers, and "Merge or
    delete the extra posts, then start the server again". Nothing is changed.
  - The container's start script runs with `set -e`, so the server does not start
    until that is resolved.
  - The downgrade drops the index. The model declares the same index, so the test
    schema has it too.
- **`func/posts.py`:**
  - `update_post_content` now looks for another post with the file before it changes the
    post, ordered by ID and without autoflush. A duplicate stored before the index
    existed no longer makes it fail with a server error, and nothing is flushed first.
  - `try_get_post_by_checksum` returns the oldest match, and `search_by_image_exact` uses
    it.
  - `duplicates_stored_concurrently` catches a refusal by `ix_post_checksum` (by
    constraint name). It reads the checksum from PostgreSQL's detail, rolls the session
    back, and raises `PostAlreadyUploadedError` for the stored post. Any other integrity
    error passes through unchanged.
- **`api/post_api.py`:** `create_post` and `update_post` run their unchanged bodies
  inside it, as thin wrappers, so upstream's code is not re-indented. Merging needs no
  wrapper: it deletes the source post before giving its file to the target, in one
  transaction.
- **Tests:** the test post factory gives each post its own placeholder checksum, because
  the old shared `...` would now break the index. No test used that value.

**Checks:**
- **Server suite:** 1651 passed, 10 skipped, 1 xfailed, on PostgreSQL 19 and on the
  image's own PostgreSQL 17.
- black, isort and flake8 are clean on the changed and new files. The model file was
  formatted only where it changed, because its upstream lines are not black-formatted.
- **New tests** (`tests/func/test_post_checksums.py`,
  `tests/api/test_post_creating_concurrently.py`):
  - duplicates stored without the index resolve to the oldest post, through lookup,
    exact search and content update;
  - the duplicate check leaves the post unchanged;
  - a refusal by the index becomes `PostAlreadyUploadedError` for the stored post;
    other integrity errors and other exceptions pass through.
  - **Race:** two threads each upload the same file through `create_post`, each on its
    own connection in a schema of its own, with real commits. A barrier holds both
    until each has passed the duplicate check. One post is created, and the other
    upload gets "already uploaded" naming it.
  - **Negative control:** the same race test on a build without the index failed, with
    two posts created (#1 and #2).
- **Migration**, on a scratch PostgreSQL 19 database restored from the development dump,
  at `5b5c940b4e78`, with one duplicate post added (#185 of #1):
  - the upgrade refused, naming #1 and #185, and left the schema version and indexes
    unchanged;
  - after deleting #185 the upgrade applied, the downgrade dropped the index, and the
    upgrade applied again.
- **Development instance:** the server applied the migration at start (`Running upgrade
  5b5c940b4e78 -> a26be277dcfd`), and the index exists.
  - Twenty rounds of two simultaneous uploads of one new file went through the real
    server, with four threads.
  - Every round gave exactly one post and one "already uploaded" (HTTP 400). There was no
    server error and no second post. The test posts were deleted.
- **Not yet done:** the migration on a restored copy of the production database. That
  waits for the Phase 5 rehearsal and the maintainer's permission to copy production
  data.

### Production count — 2026-12-10

The maintainer ran the read-only count, then a read-only listing. Production has three
pairs of posts that share a checksum.
- Each pair has consecutive IDs and was created within one second. That is the race this
  task prevents.
- In each pair the two posts have the same type, safety, tag count and source flag. None
  has comments, favourites, notes, pools, relations or a feature.
- The maintainer deleted the extra copy of each pair on 2026-12-10, through the
  application. A read-only recount the same day found no duplicates, and the post total
  had dropped by exactly three.
- The test against a production copy is planned with the Phase 5 rehearsal, which needs
  the same copy.

### Deployment plan — 2026-12-10

Agreed with the maintainer. The unique index is added by migration, as scoped above; an
advisory lock was considered and set aside, because it protects only the paths that take
it. T-010 ships in the Phase 5 maintenance window together with the PostgreSQL upgrade
(T-012) and the secret rotation (T-013), as separate steps in this order:
1. back up the PostgreSQL 11 database;
2. restore it into the new version, and check that the counts match (T-012);
3. start the new Nekomaru images, which add this task's index automatically;
4. rotate the server secret;
5. run the final checks.

The rehearsal on a copy of the production database covers the same sequence. The
maintainer is adding no posts until the development work is done.

---

## Phase 3 — Visual identity and homepage (NEKO-001)

<a id="t-023"></a>
<a id="t-024"></a>
<a id="t-025"></a>

T-023 to T-025 are complete; their records are in [COMPLETED_TASKS](COMPLETED_TASKS.md#t-023).
Their follow-ups, T-026 to T-028, are complete too.

<a id="t-026"></a>
<a id="t-027"></a>
<a id="t-028"></a>

T-026 to T-028 are complete; their records are in [COMPLETED_TASKS](COMPLETED_TASKS.md#t-026).

---

## Phase 4 — Enhanced importing

<a id="t-015"></a>

## T-015 — Implement the Gelbooru resolver

**Status:** Blocked; to be cancelled by [T-033](#t-033). The maintainer decided on
2026-12-10 that Gelbooru stays extension-only ([DEC-006](DECISIONS.md#dec-006), REQ-036).
Gelbooru's terms of service, read that day, forbid using "any automated process to
retrieve or index any portion of the site", except public search engines. The resolver is
implemented and refuses links, since no account is configured. T-033 retires it. Its
review ([round 1](reviews/T-015.md#round-1)) stays blocked and will not be completed.
**Owner:** Implementer
**Phase:** 4 (moved from Phase 1 by the maintainer, 2026-12-10)
**Depends on:** T-017
**Relevant context:** REQUIREMENTS §4 future scope (deferred from REQ-029); REQ-030,
REQ-031; REQ-021 to REQ-028 as they apply to Gelbooru;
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

**Status:** Ready for the rest of its review. In Phase 4's scope since 2026-12-10
([DEC-006](DECISIONS.md#dec-006), REQ-035). The maintainer gave a Zerochan username the
same day, and the end-to-end import its review ([round 1](reviews/T-016.md#round-1))
was waiting for now passes; see the record below. The username is instance configuration
and is never committed.
**Owner:** Implementer
**Phase:** 4 (moved from Phase 1 by the maintainer, 2026-12-10)
**Depends on:** T-017
**Relevant context:** REQUIREMENTS §4 future scope (deferred from REQ-029); REQ-030,
REQ-031; REQ-021 to REQ-028 as they apply to Zerochan;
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

### End-to-end import — 2026-12-10

The maintainer's Zerochan username was set as `url_import.sites.zerochan.username` in the
development instance's local configuration only, which git ignores. Then, through the
upload page in headless Chrome, signed in as a regular user:

- **Preview:** a public Zerochan entry showed 27 tags, all under "no type", all ticked.
- **Upload:** it succeeded with "Posts uploaded. Imported tags: 25 created, 27 left in
  the default category."
  - The post is a 2976 × 4055 image of 5,707,035 bytes.
  - Its source is the entry's `www.zerochan.net` URL.
  - The file's MD5 was checked against Zerochan's `hash` field.
  - Two of the 27 tags already existed. All 27 are in the default category, as REQ-030
    requires for tags without a type.
- **Again:** importing the same link was refused with "Post already uploaded", and only
  one post has that source.
- The test post was deleted afterwards. The 25 tags it created remain in the development
  data.
- The server and web logs do not contain the username.

For production, the same key is set in the instance's configuration at deployment.

<a id="t-029"></a>

## T-029 — Apply tag implications on the server

**Status:** Ready
**Owner:** Implementer
**Phase:** 4
**Depends on:** T-017
**Relevant context:** REQ-037; [DEC-006](DECISIONS.md#dec-006); upstream #556 and #664;
`server/szurubooru/func/tags.py`, `server/szurubooru/func/posts.py`,
`server/szurubooru/func/tag_import.py`; the web client's tag input, which adds implied
tags itself today
**Risk:** Medium — changes what every post create and update stores

Only the web client's tag input adds implied tags today. Uploads from the extension, URL
imports and direct API calls get none.

### Acceptance criteria

- When tags are added to a post through the API, the server also adds every tag they
  imply, following implications of implications, and stops safely on a cycle.
- This holds for post creation and update, for URL import with tag import on, and for the
  companion extension, each shown by a test.
- Removing a tag does not remove tags it implied, as in the web client today.
- The web client shows the same result as before: no tag is added twice, and its preview
  of implied tags still matches what is saved.
- Bulk operations and tag merges keep their current behaviour, or the difference is
  stated.

<a id="t-030"></a>

## T-030 — Import Safebooru links through Danbooru's API

**Status:** In Review (implemented 2026-12-10)
**Owner:** Implementer
**Phase:** 4
**Depends on:** T-009
**Relevant context:** REQ-033; `server/szurubooru/func/sources/danbooru.py`; T-009's
record, which found that Safebooru's own API refuses anonymous requests (HTTP 403)
**Risk:** Low — one resolver's choice of API origin

Safebooru links are recognized today but asked at Safebooru's own API, which refuses them.

### Acceptance criteria

- A `safebooru.donmai.us` post URL imports the same post as its Danbooru URL, end to end
  in the development instance.
- Only a post Safebooru itself shows is imported. A post it filters out is refused with a
  message that says so. What Safebooru shows is checked against its current behaviour and
  recorded.
- Errors still name Safebooru for a Safebooru link. Danbooru links are unchanged.
- REQ-021 and REQ-023 to REQ-028 hold, with offline tests for success, a filtered post and
  a missing post.

### Implementation record — 2026-12-10

Built overnight under the maintainer's instruction to work through what needs no input.

**What Safebooru shows, as found on 2026-12-10:**
- `safebooru.donmai.us` answers programs only with a browser challenge ("Just a
  moment… Enable JavaScript and cookies", HTTP 403), so its behaviour cannot be read
  directly. The import does not try to get past that (REQ-025).
- Danbooru's `help:safe_mode` page, read through Danbooru's API, says: "Safe mode is a
  version of Danbooru that shows only rating:general posts. rating:sensitive,
  rating:questionable, and rating:explicit posts are completely hidden from view. Safe
  mode is accessible at https://donmai.moe or https://safebooru.donmai.us."
- REQ-033 now names `donmai.moe` as well, and the rule above.

**Changes:**
- `func/sources/danbooru.py`:
  - `safebooru.donmai.us` and `donmai.moe` post links are recognized with
    Danbooru's API as their origin, and the submitted link as their page.
  - The resolver refuses a safe-mode link whose post is not rated `g`, before any media
    request, with the new `PostNotShownError`: "Safebooru does not show post N; it shows
    only posts rated general."
  - Danbooru links are unchanged.
  - Errors for a Safebooru link still name Safebooru.
- ARCHITECTURE §6a and an [ARC-001 amendment](DECISIONS.md#arc-001-safebooru) record
  the change from "asked at the submitted host".

**Checks:**
- **Offline tests** (`tests/func/test_sources.py`):
  - both hosts, with and without query, fragment or trailing slash, are recognized;
    look-alikes and other ports are not;
  - a general post imports through `danbooru.donmai.us`;
  - posts rated `s`, `q`, `e`, missing, `G` or empty are refused, with no media request;
  - Danbooru links import whatever the rating;
  - a missing post and a refusal name Safebooru.
- The resolver, import-preview and source-rule tests pass: 188 passed.
- **Server suite:** 1670 passed, 10 skipped, 1 xfailed, on PostgreSQL 19 and on the
  image's own PostgreSQL. black, isort and flake8 are clean.
- **End to end** in the development instance, against the live sites, with a regular
  account:
  - a general-rated Danbooru post's `safebooru.donmai.us` and `donmai.moe` links both
    previewed as Safebooru with its 22 tags;
  - importing it through `donmai.moe` created a post with that link as its source;
  - the same post through `safebooru.donmai.us` was then "already uploaded";
  - Danbooru post 1, rated sensitive, was refused through its Safebooru link with the
    message above, in the preview and on upload.
  - The test post was deleted.

<a id="t-031"></a>

## T-031 — Implement the Konachan resolver

**Status:** Ready
**Owner:** Implementer
**Phase:** 4
**Depends on:** T-014, T-019
**Relevant context:** REQ-034; ARC-001; `server/szurubooru/func/sources/yandere.py`
(Moebooru); REQ-021 to REQ-028 and REQ-030 to REQ-032
**Risk:** Low to medium — a second site on an engine already supported

### Acceptance criteria

- Konachan's terms and API rules are read first and recorded with their date. If they
  forbid automated retrieval, the task stops and reports.
- Post page URLs on Konachan's exact host names resolve through its API to the original
  file, with tags and their types, sharing yande.re's Moebooru code where it applies.
- Its visibility filter, rate limit and errors are handled as for yande.re (T-019).
- Offline tests cover success, failure, malformed responses and the security rules. One
  import is verified end to end in the development instance.

<a id="t-032"></a>

T-032 was cancelled before it started: [its record](COMPLETED_TASKS.md#t-032).

<a id="t-033"></a>

## T-033 — Refuse unsupported page links clearly and retire the Gelbooru resolver

**Status:** Ready
**Owner:** Implementer
**Phase:** 4
**Depends on:** T-015 (the code it retires)
**Relevant context:** REQ-036; [DEC-006](DECISIONS.md#dec-006);
`server/szurubooru/func/sources/`, `server/config.yaml.dist`; the upload page's error
display
**Risk:** Low — removes one unused resolver and adds refusals

### Acceptance criteria

- A Gelbooru or Pixiv post page link submitted for import is refused before any request
  is made to that site. The message names the site and points to the companion extension.
- A page link that no resolver handles and that is neither direct media nor a yt-dlp
  source ends in a clear message, not the generic download error. The message says that
  page links from that site are not supported, and suggests the direct image link, file
  upload or the companion extension ([DEC-006 amendment](DECISIONS.md#dec-006-gallery-dl)).
- Twitter/X links and direct media URLs keep today's behaviour (REQ-022).
- The Gelbooru resolver, its configuration keys and its tests are removed. T-015 moves to
  COMPLETED_TASKS as Cancelled, with this reason.
- Exact host names are matched. Tests cover both sites and a look-alike host.

---

## Phase 5 — Release and deployment

<a id="t-012"></a>

## T-012 — Plan and rehearse a PostgreSQL major-version upgrade

**Status:** Preparation in review (2026-12-10); the rehearsal and upgrade wait for Phase 5
**Owner:** Implementer; the maintainer performs every production step
**Phase:** 5, with its preparation brought forward (maintainer, 2026-12-10)
**Depends on:** for the rehearsal, the Phase 5 backup and rollback procedure and a
recorded maintainer decision before production data is copied (AGENTS §7)
**Relevant context:** upstream #612; NFR-005; triage proposal P-3 in
[UPSTREAM](../UPSTREAM.md#proposed-tasks)
**Risk:** High — production data

### Scope

Choose the target PostgreSQL version; write a dump-and-restore upgrade with a verified
backup and a rollback; rehearse it on a restored copy using the development instance; and
record the result in the Phase 5 operations documentation.

**Target version (maintainer, 2026-12-10): PostgreSQL 19.**
- Reasons: support until November 2031; the problems reported against 19.0 need features
  szurubooru does not use (`auto_explain`, indexes on SQL functions, psycopg 3).
- Production goes live on 19.1 or later, due on 11 February 2027 as the first quarterly
  update, unless a reason to deploy earlier is recorded.
- Development and testing start on 19.0. No other version is tested, by the maintainer's
  decision. If 19 shows a problem, the choice is revisited then.
- Images stay on the Alpine family. A later bug-fix update within 19 changes only the
  pinned image tag; no dump or restore is needed.

**Order (maintainer, 2026-12-10):**
- **Preparation, early, after T-010:** the target version, the server suite against it,
  and the development instance moved to it.
- **Later, in Phase 5:** the rehearsal and the production upgrade, in the same
  maintenance window as T-010's migration and the secret rotation.
- The steps and their order are in [T-010](#t-010).

### Acceptance criteria

- The upgrade and rollback procedure is documented and has been rehearsed end to end on a
  restored copy, with the rehearsal's results recorded.
- The server test suite passes against the target version.
- The production upgrade happens only as a maintainer action.

### Preparation record — 2026-12-10

Done overnight under the maintainer's instruction to work through what needs no input.

- **The suite against PostgreSQL 19.**
  - `tests/conftest.py`: `NEKOMARU_TEST_POSTGRES` names a server to use instead of the
    test image's own PostgreSQL. Each session, and each pytest-xdist worker, gets a
    database of its own on it (`TimeZone` UTC), dropped with `WITH (FORCE)` at the end.
  - Without the variable, nothing changes.
  - TESTING §2 gives the commands. A new CI job, `server-pg19`, runs the suite against
    `postgres:19.0-alpine3.25` on an internal network with a password generated per run.
- **The development instance on PostgreSQL 19.**
  - `dev/nekomaru-dev` now uses `postgres:19.0-alpine3.25` and the volume
    `<project>-database-pg19`, mounted at `/var/lib/postgresql`. From version 18 the
    image keeps its data in `/var/lib/postgresql/<major>/docker`.
  - The existing database was moved with `pg_dump -Fc` from the PostgreSQL 11 volume,
    read by a container without network. It was restored with `pg_restore
    --exit-on-error` into the new, labelled volume, then analysed.
  - The PostgreSQL 11 volume is kept as the way back (DEVELOPMENT).
- **For the Phase 5 runbook:**
  - The new container needs its storage mapped to `/var/lib/postgresql`, not
    `/var/lib/postgresql/data`.
  - The restore needs no role or ownership changes when `POSTGRES_USER` is the same.
  - The repository's own `docker-compose.yml` still names `postgres:11-alpine`; it is
    upstream's file and is changed with the Phase 5 deployment.

**Checks:**
- **Server suite:**
  - against PostgreSQL 19.0: 1643 passed, 10 skipped, 1 xfailed;
  - on the image's own PostgreSQL (17.12): the same result.
  - A one-test probe showed the session used server 19.0 in its own database, and left no
    database behind. Without the variable the probe saw 17.12.
- **Development instance move:** the dump was 94,843 bytes, and all 23 tables had the
  same row counts before and after. Then `up` started the instance: all containers
  healthy, schema at `5b5c940b4e78`, 14 posts. `smoke` passed 15 of 15.
- **Development tooling gate**, on a throwaway checkout (its own project, port 8191):
  - an unlabelled volume under the new database name was refused;
  - `init`, `up` from nothing (data in `/var/lib/postgresql/19/docker`), `seed`, `smoke`
    (15 of 15) and `reset --yes` all succeeded, leaving no container or volume.
  - `dev/nekomaru-dev` passes black, isort and flake8 at 79 columns.
- **CI:**
  - the workflow passes actionlint 1.7.12;
  - its new step, run with podman in place of docker, passed: 1643 passed, 10 skipped,
    1 xfailed;
  - a container on the internal network could not resolve an internet host.
  - The job itself runs on the fork with the next push.
