# TASKS.md — Nekomaru

**Purpose:** Unfinished work: ready, active, blocked or in review.
**Owner:** Planner (definitions); Implementer and Researcher (status of their own tasks)
**Last updated:** 2026-12-13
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

**Status:** Approved in review round 3 (2026-12-11). Its test on a copy of the production
database and its migration wait for the Phase 5 maintenance window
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

### Review round 1 corrections — 2026-12-11

[Review round 1](reviews/T-010.md#round-1) found two issues.

**[T-010-F002](reviews/T-010.md#t-010-f002), a failed merge could delete the source
media (Critical, inherited from upstream).** With `delete_source_files` on, the
`before_delete` hook deleted a post's content and thumbnail as the deletion was flushed,
before the database confirmed it. A merge the database then refused, such as one with a
stale source version, kept the source post without its media. Now:
- `before_delete` only notes the two paths in the session;
- they are deleted on the session's `after_commit`, and not when a savepoint is released;
- a rollback (`after_soft_rollback`, which also follows a failed flush) or a session that
  ends without committing (`after_transaction_end` of the outermost transaction) forgets
  them;
- a file that cannot be deleted after the commit is logged, and the request still
  succeeds.

This covers deleting a post and merging one into another. The option defaults off.

**[T-010-F001](reviews/T-010.md#t-010-f001), a recognized refusal could still be a server
error.** The mapper reraised the database error when it could not parse PostgreSQL's
English message detail, or when the stored post was gone before its lookup. Now:
- once the index's name identifies the refusal, the checksum comes from the refused
  statement's parameters (one row, or the rows of a multi-row insert), with the English
  detail as a fallback;
- the stored post found is named as before;
- when none is found, it raises `PostUploadedConcurrentlyError`, an integrity error (409):
  "Another request stored the same file at the same moment. Please try again." It does
  not reuse the duplicate error's name, because clients read that error's `otherPostId`:
  the web client puts it in its message, and the importer links to it.
- Other integrity errors stay distinct.

**Tests.**
- `tests/func/test_post_file_deletion.py` (9), with real commits in a schema of their own
  and the option on:
  - files go only when the deletion commits;
  - they stay after a rollback, after a session closed without committing, and after a
    stale deletion; the post keeps its newer version;
  - they stay after a merge with a stale source and after a merge rolled back later;
  - a committed merge deletes only the source's files;
  - nothing is deleted with the option off;
  - an undeletable file is logged without failing the commit.
- `tests/api/test_post_creating_concurrently.py` adds 4:
  - a refused update;
  - a refused row of a multi-row insert;
  - a refusal read without the message detail;
  - a stored post deleted before the lookup, which asks to try again (409) and leaves the
    session usable.
- The separate-schema fixture moved to `conftest.py` for both files.
- **Mutation check:** against the previous `posts.py`, 9 of the 15 new tests fail. The
  update and multi-row cases passed before too and guard the new parameter reading.
- **Results:** the server suite on PostgreSQL 19.0 and on the image's own PostgreSQL, both
  1767 passed, 10 skipped, 1 xfailed. black, isort and flake8 pass on the changed files.

**Not changed:**
- The same kind of gap remains for new content, inherited: `after_update` writes a post's
  new file when the change is flushed, before the commit. If the transaction then rolls
  back and the new file has the old one's type, the old file is overwritten while the
  database keeps the old checksum. Nothing is deleted, but the post shows the new file.
  Reported for a follow-up.
- The existing `nontransacted_session` fixture waits forever for the autouse
  transaction's locks and is used by no test. It is left as it is.

### Review round 2 corrections — 2026-12-11

[Review round 2](reviews/T-010.md#round-2) resolved T-010-F001 and kept
[T-010-F002](reviews/T-010.md#t-010-f002) open. Closing an active savepoint rolls its
statements back without a rollback event, and only the outermost transaction's end
cleared the queue, so the files of a post that survived went at the outer commit. An
explicit savepoint rollback cleared the whole queue, so files of deletions made before
the savepoint stayed behind. Request handlers use the outermost transaction only, but the
hook's guarantee did not hold. Now:
- the paths wait with the transaction that deleted the row: the innermost savepoint, or
  the outermost transaction (`get_nested_transaction()` or `get_transaction()`);
- releasing a savepoint hands its paths to the savepoint or transaction it was begun in;
- only the outermost commit deletes files;
- every other end of a transaction (`after_transaction_end`: rollback, a savepoint closed
  while active, a session closed or removed) forgets that transaction's own paths and
  nothing else. The separate `after_soft_rollback` handler is gone.

**Tests.** `tests/func/test_post_file_deletion.py` adds 7 savepoint cases, with real
commits:
- a savepoint closed while active;
- a savepoint rolled back after an earlier deletion, whose files still go;
- a savepoint left by an error;
- a released savepoint, whose files go only at the outer commit;
- a released savepoint inside one that is then closed;
- a released savepoint followed by a rollback of the outer transaction;
- a session removed inside a savepoint.

The six that end with a commit also check that nothing is left waiting.
- **Mutation check:** against the previous `posts.py`, 3 of the 7 fail (close, rollback,
  release inside a closed savepoint). Each change below also fails at least one test:
  - not handing paths on (1);
  - handing them to the outermost transaction (1);
  - deleting when a savepoint is released (3);
  - keying every path to the outermost transaction (6);
  - not forgetting a transaction's paths at its end (5).
- **Results:** the server suite on PostgreSQL 19.0 and on the image's own PostgreSQL,
  both 1774 passed, 10 skipped, 1 xfailed; no test database was left on PostgreSQL 19.
  black, isort and flake8 pass on the changed files.

**Not changed:** Round 2 confirmed the inherited `after_update` case noted above as a
Critical data-integrity consequence, independent of this queue. It is now its own task,
[T-034](#t-034).

### Review round 3 — 2026-12-11

[Review round 3](reviews/T-010.md#round-3) approved the correction: T-010-F002 is resolved
for the application's sessions, which own their database transactions. Two limits are
recorded:
- Closing an outer savepoint directly while an inner one is active ends the inner one
  without an event, so its entry can stay in a reused session's queue. Nothing is
  deleted for it. [T-034](#t-034) clears any entry still waiting when the outermost
  transaction ends.
- A session joined to a transaction its caller owns reports a commit before the database
  commits, so files could go early. The application's sessions are bound to the engine;
  only the test suite's autouse fixture joins a caller's connection.

The task stays open for its acceptance criterion on a copy of the production database
(Phase 5).

---

<a id="t-034"></a>

T-034 is complete: [its record](COMPLETED_TASKS.md#t-034).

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

T-015 was cancelled after implementation: [its record](COMPLETED_TASKS.md#t-015).

<a id="t-016"></a>

T-016 is complete; its record is in [COMPLETED_TASKS](COMPLETED_TASKS.md#t-016).

<a id="t-029"></a>

T-029 is complete; its record is in [COMPLETED_TASKS](COMPLETED_TASKS.md#t-029).

<a id="t-030"></a>

T-030 is complete; its record is in [COMPLETED_TASKS](COMPLETED_TASKS.md#t-030).

<a id="t-031"></a>

T-031 is complete; its record is in [COMPLETED_TASKS](COMPLETED_TASKS.md#t-031).

<a id="t-032"></a>

T-032 was cancelled before it started: [its record](COMPLETED_TASKS.md#t-032).

<a id="t-033"></a>

T-033 is complete; its record is in [COMPLETED_TASKS](COMPLETED_TASKS.md#t-033).

<a id="t-035"></a>

T-035 is complete: [its record](COMPLETED_TASKS.md#t-035).

---

## Phase 5 — Release and deployment

<a id="t-012"></a>

## T-012 — Plan and rehearse a PostgreSQL major-version upgrade

**Status:** Preparation approved in review round 3 (2026-12-11); the rehearsal and upgrade
wait for Phase 5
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

### Review round 1 corrections — 2026-12-11

[Review round 1](reviews/T-012.md#round-1) found two issues in the preparation.

**[T-012-F001](reviews/T-012.md#t-012-f001), the rollback mounted the old data at the
wrong path.** Images before PostgreSQL 18 keep the cluster in `/var/lib/postgresql/data`,
and the documented rollback changed only the volume and the image. `dev/nekomaru-dev`
now names the mount target as `POSTGRES_DATA`, and DEVELOPMENT gives the three settings
to change together, with a read-only check that the volume holds the old cluster. The
rollback was rehearsed on a copy of the retained volume (the volume itself was only
read): with `postgres:11-alpine` mounted at `/var/lib/postgresql/data` it opened the old
cluster, without initializing a new one, at migration `5b5c940b4e78`, with every table's
row count equal to the count taken before the move. The copy was then deleted.

**[T-012-F002](reviews/T-012.md#t-012-f002), a database created by a failed setup
escaped cleanup.** `_ExternalPostgresql` now drops a database it created when the rest
of its setup fails, and disposes of its administrative engine whatever happens, also in
`stop()` when the drop fails. `tests/test_external_postgresql.py` (4) drives the class
with a recording engine: a failure after creation drops the database, a failure before
it drops nothing, and the engine is disposed of in every case. Against the previous
fixture, 3 of the 4 fail.

**Checks:** the server suite on PostgreSQL 19.0 and on the image's own PostgreSQL, both
1767 passed, 10 skipped, 1 xfailed (with the T-010 and T-033 corrections). The tool
passes black, isort and flake8 at the server's settings.

### Review round 2 corrections — 2026-12-11

[Review round 2](reviews/T-012.md#round-2) resolved T-012-F001 and T-012-F002, and found
[T-012-F003](reviews/T-012.md#t-012-f003). The documented way back started the old
database on the current media volume. Since the move, PostgreSQL 19 has replaced or
deleted files there that the old database still lists. The old sequence also gives out
post IDs that PostgreSQL 19 has already used, and the same ID gives the same paths, so an
upload there overwrites the newer post's files.

No media snapshot was taken at the development move, so there is no matching media for a
real return to PostgreSQL 11. DEVELOPMENT now describes starting the old database as an
isolated check, not a way back:
- `down` leaves the current database and media volumes unused and together, with an
  optional export of both;
- the read-only `PG_VERSION` check comes first;
- four settings change together, the fourth being `VOLUMES["media"]`, set to its own
  volume, `<project>-media-pg11`;
- `up` creates that volume empty and upgrades the old schema.

The comment in `dev/nekomaru-dev` says the same.

**Rehearsal (2026-12-11),** with a labelled copy of the retained volume in place of the
volume itself, and the four settings changed as written:
- the server started healthy on PostgreSQL 11.22, at migration `a26be277dcfd`, with an
  empty `<project>-media-pg11`;
- `smoke` passed 15 of 15;
- its uploads took post IDs 185 and 186, which PostgreSQL 19 had already given out (its
  sequence stood at 308), and their files went to the check's volume;
- afterwards the current database volume (1394 files) and media volume (582 files) had
  the same SHA-256 digest over every file's path and contents as before;
- with the settings restored, PostgreSQL 19 passed `smoke` 15 of 15;
- the copy and the check's media volume were deleted, and the retained volume still
  holds `PG_VERSION` 11.

`dev/nekomaru-dev` passes black, isort and flake8 at the server's settings.

**For the Phase 5 runbook:** the production move stops the server and takes the database
dump and a media snapshot together. A rollback restores both as a pair, never the old
database alone on media the new one has written.

### Review round 3 — 2026-12-11

[Review round 3](reviews/T-012.md#round-3) approved the preparation: T-012-F003 is
resolved. The reviewer replayed the switch with scratch volumes; `reset --yes` with the
check's settings removed only the check's pair.

<a id="t-036"></a>

T-036 is complete: [its record](COMPLETED_TASKS.md#t-036).

<a id="t-037"></a>

T-037 is complete: [its record](COMPLETED_TASKS.md#t-037).

<a id="t-038"></a>

T-038 is complete: [its record](COMPLETED_TASKS.md#t-038).

<a id="t-039"></a>

T-039 is complete: [its record](COMPLETED_TASKS.md#t-039).

T-040 is complete: [its record](COMPLETED_TASKS.md#t-040).

<a id="t-041"></a>

## T-041 — Write and rehearse the deployment, backup and rollback procedure

**Status:** In Review (built 2026-12-11; review rounds 1 to 6 corrected 2026-12-12 and 13)
**Owner:** Implementer; the maintainer performs every production step
**Phase:** 5
**Depends on:** T-040 (the images it deploys)
**Relevant context:** NFR-005, REQ-003; [T-010's deployment plan](#t-010);
[T-012](#t-012); [OPERATIONS](../OPERATIONS.md) (the secret rotation)
**Risk:** High — production data

### Problem

NFR-005 requires a tested upgrade and rollback procedure for every release, including a
database backup. The Phase 5 window moves production from upstream's images on
PostgreSQL 11 to Nekomaru's on PostgreSQL 19 in five steps (T-010), and T-012 found that a
rollback must restore the database and the media store as a pair.

### Scope

- `docs/DEPLOYMENT.md`: the window step by step, for the maintainer: read-only commands
  that find the containers, images and paths; the backup of the database and the media
  together; the restore into PostgreSQL 19; the new images, pinned by digest; the secret
  rotation (OPERATIONS); the final checks; and the rollback. Every step that changes
  something is followed by a check with its expected result.
- `docs/RELEASE.md`: how a release is cut, published and recorded.
- Tools in `ops/`, with tests, for the checks that are easy to get wrong by hand: a
  manifest of the media store compared before and after, and the row counts of every
  table compared between the old and the new database.
- A rehearsal of the whole procedure, forward and back, on a throwaway instance that
  starts as production does: upstream's code at the baseline (`2c4686b8`) on PostgreSQL
  11, with synthetic data. The rehearsal on a copy of production data waits for the
  maintainer's recorded decision (T-012, AGENTS §7).

### Acceptance criteria

- Followed as written on the throwaway instance, DEPLOYMENT moves it to Nekomaru on
  PostgreSQL 19 with every table's rows and every media file accounted for, the
  migrations applied and the smoke test passing; and the rollback returns it to the
  original images on PostgreSQL 11 with its original database and media, as the tools
  confirm.
- The tools have tests; the rehearsal's results are recorded.

### Implementation record — 2026-12-11

- **`deploy/docker-compose.yml` and `deploy/env.example`:** the new instance's three
  services, every image by digest from `.env`, PostgreSQL 19's data mounted at
  `/var/lib/postgresql`, the old instance's database settings and published address
  kept. Compose refuses to start with any setting missing.
- **`ops/deployment-check.py`:** `manifest` lists every entry under a directory, top
  included, with its type, permissions, owner, size and SHA-256, links listed and not
  followed; `compare-manifests` and `compare-counts` exit 0 only when the two match, and
  print counts unless asked for the differences, since a manifest names files whose names
  derive from the secret; `count-query` prints the SQL that counts every table's rows on
  PostgreSQL 11 and 19 alike.
- **`docs/DEPLOYMENT.md`:** before the window (what is needed, finding the old instance,
  the duplicate count, the helpers); eight steps, each change followed by a check and its
  expected result; the rollback, which checks the old stores before anything old writes
  again; and the rehearsal record and its limits.
- **`docs/RELEASE.md`:** the version rules, the steps from tag to recorded digests, the
  packages' visibility at the first release, and what to do when the workflow fails.
- **The release's settings:** step 4 adds `name: Nekomaru`, the Zerochan username and a
  review of `url_import.refused_networks` to the copied `config.yaml`, and step 5 checks
  the server's report of them and of the video downloader, whose sandbox Docker's
  default seccomp profile may refuse (SEC-001); allowing it is left to a separate
  decision. Added after the rehearsal; the report's command ran as written on the
  development instance.
- **The Compose project's name:** `env.example` sets `COMPOSE_PROJECT_NAME=nekomaru`, and
  DEPLOYMENT finds the old instance's project and checks that the two differ, since
  Compose identifies containers by project and would otherwise take over the old ones.
  Found reading the procedure after the rehearsal, whose directories had different
  names; podman-compose honoured the setting from `.env` in a probe.
- **OPERATIONS:** `dbcheck` accepts PostgreSQL 18's layout, where `PGDATA` lies inside the
  mount, and prints the major version, which replaces step 4's `cat`; the change is
  recorded with its rehearsal.
- AGENTS lists the new documents; ARCHITECTURE §8 describes the deployment's layout.
- **Rehearsal** ([DEPLOYMENT](../DEPLOYMENT.md#rehearsal)): forward through all eight
  steps, the secret rotation's 17 included, then back, on a throwaway instance set up as
  production is, with synthetic data across 20 of the 23 tables. Every check passed: 23
  tables and 162 rows identical after the restore and after the migrations, 31 media
  entries identical after the copy and after the rollback, the migrations to
  `9c3f6a1e2d47`, the rotation's renames with 0 conflicts and identical inventories, and
  reads and writes on the new instance and on the old one after going back.
- **Faults the rehearsal found,** corrected before the recorded run: the database
  directory's mode under `umask 077`, which kept PostgreSQL 19 from starting;
  `dbcheck`, which refused PostgreSQL 19's layout; and the rotation tool's `verify`,
  which failed on Nekomaru's server ([T-042](COMPLETED_TASKS.md#t-042)).
- **Negative checks:** a copy of the media made without root differed in all 31 entries;
  `dbcheck` refused a mount inside `PGDATA` and data from another host path, and still
  accepted PostgreSQL 11's layout.
- **Tests** (`ops/test_deployment_check.py`, 12): an exact copy is identical; changed
  bytes, a missing or an extra file, a changed permission and a retargeted link are each
  different; names are withheld unless asked for; a link is listed, not followed; a
  missing directory and malformed input are refused; equal and different row counts.
- **Mutation check:** leaving out the top directory fails 1; comparing only sizes and
  hashes fails 1; following links fails 2.
- **Results:** the operations tools' 39 tests pass in the release server image without
  network; black, isort and flake8 pass at CI's settings; the document links resolve. The
  server's code is unchanged, so its suites were not run again.

### Pre-review corrections — 2026-12-11

A reading of the change before its review found these; each is corrected, and the whole
procedure was rehearsed again as corrected.
- **Paths:** `<new>`, `<backup>` and `<tools>` must be absolute, since commands run from
  other directories and Docker reads a bare name after `-v` as a volume's name. The
  media's host path is named once, `<old media path>`.
- **A media path that is a link:** `cp -a` would have copied the link, and the new
  instance would have written to the old store. Step 3 now resolves the path first,
  checks that the copy is a directory with its own device and inode, and makes the
  manifests from the resolved path, as the rollback now does too.
- **The published address:** recorded before the window (`ports-old.txt`). Step 7 checks
  that the new client publishes exactly the same, so the access proxy stays the only way
  in.
- **Empty restart policies:** a container started without one reports an empty name.
  Step 1's record then had the retry count where the policy belongs, and the rollback
  would have set that as the policy. DEPLOYMENT's step 1 and OPERATIONS's step 1 now
  record `no` for it, with a note in OPERATIONS.
- **Step 2** prints `dump complete` only when `pg_dump` succeeds.
- **Step 4:**
  - It clears an exported `COMPOSE_PROJECT_NAME`, which would override `.env`'s.
  - It checks that no `<` is left from the template, and that the project has no
    container yet, since upstream's file uses the same service names.
  - Its wait asks over TCP, as the database's user, and says whether the database
    became ready. The image's first-start setup answers on the socket only, so the old
    wait could end during that setup.
  - The restore runs as a single transaction and prints `restore complete`. A failed
    restore keeps nothing, and the step says how to start it again.
- **Step 5** starts with `cd <new>`, which the second rehearsal showed to be missing.
- **Step 6** runs the rotation as root, whose checks read the new database's private
  directory.
- **Rolling back** from before step 3 skips the comparisons, which have nothing to
  compare against.
- **`ops/deployment-check.py`:**
  - `manifest` refuses a directory it cannot read. It used to skip that directory, which
    left its files out of both manifests and so out of the comparison.
  - `compare-manifests` refuses a file that lists no top directory, such as the empty
    file a failed `manifest` leaves.
  - Two more tests (14). The committed tool fails both. The test of an unreadable
    directory is skipped as root, who reads every directory.
- **Second rehearsal** ([DEPLOYMENT](../DEPLOYMENT.md#rehearsal)): every command block of
  DEPLOYMENT and the rotation, taken from the pages and run unchanged, forward and back,
  with the media path a symbolic link and the release's settings added at step 4. Every
  check passed:
  - the link resolved, and the copy was a directory with 31 entries identical;
  - the database became ready, the restore completed, and 162 rows were identical;
  - the server reported its name, the video downloader and four import sites;
  - the rotation's checks as in the first run;
  - `same address`, then reads and writes;
  - the rollback restored identical stores, the recorded policies, and the old password
    with all 24 media files.
  In a control, step 3 as first written copied the link, and the manifest check refused
  that copy.
- **A second reading** found two more; each is corrected:
  - **Exported variables.** Compose prefers a variable exported in the shell to `.env`'s,
    and upstream's `.env` uses the same names, so an exported `MOUNT_DATA` or `MOUNT_SQL`
    would have given the new instance the old stores. Every block that runs Compose now
    starts in `<new>` and clears the variables `.env` sets, so it also works in a new
    shell. Steps 4 and 5 create the containers first and show their mounts before any
    starts, and the head of the steps says why.
  - **Step 3's checks.** The check passed a copy that was never made, since `[ ! -L ]` is
    true of a missing path, and a repeated step 3 copied into the earlier copy. The copy
    is now made only where none exists, the check asks for a directory, and the page
    says to remove `<new>/data` before repeating the step.
  - The rehearsal record now gives the step-5 fault's real cause: each block ran in a
    shell of its own.
  - **Tests, with podman-compose, the lines taken from the page:** with `MOUNT_DATA`,
    `MOUNT_SQL` and the project's name exported, containers created without the `unset`
    mounted the old stores, and the `inspect` line showed it; with it, every mount was
    under `<new>`. Step 3 copied through a link, declined to copy a second time, and,
    given a mistyped path, printed no `the copy is a directory` while the comparison
    refused. These lines were not rehearsed in a third full run.
- **Results:** the operations tools' 41 tests pass in the release server image without
  network, as root (1 skipped) and as an ordinary user; black, isort and flake8 pass at
  CI's settings; the document links resolve.

### Review round 1 corrections — 2026-12-12

[Round 1](reviews/T-041.md#round-1) requested changes; all five findings are corrected,
and the procedure was rehearsed again, forward, back, and back from six points part-way
through ([DEPLOYMENT](../DEPLOYMENT.md#rehearsal)).
- **[T-041-F001](reviews/T-041.md#t-041-f001), Compose could change the old instance
  before the checks.** Compose now runs only through `newcompose`, which names the
  project, compose file and settings file and runs under `env -i`, so no variable from
  the shell reaches it (`COMPOSE_ENV_FILES` and every other one included). It only
  creates containers (`up --no-start --no-deps --no-recreate`), and in its own blocks.
  Before anything is created, step 4 checks that the settings are complete, that no old
  container is in project `nekomaru`, and that the project is empty. Before any new
  container starts, `newgate` runs a new command of the tool, `containers`, on `docker
  inspect` of the project. It requires exactly the services named, each running the
  release's image by ID (from `images.txt`, recorded from the digests you pulled), with
  exactly its own mounts under `<new>`, none of them an old store, as written or as
  resolved, and no host network, privilege or borrowed mounts. Only then does `docker
  start` start that one container: no Compose command starts anything.
- **[T-041-F002](reviews/T-041.md#t-041-f002), the client opened before its binding was
  checked.** The new client is created on a check address, `127.0.0.1:<check port>`,
  which the access proxy does not reach, so the instance stays closed through the
  rotation and the checks. `newgate` requires the client to publish exactly that address
  and nothing else, and runs again just before the rotation's step 15 starts it. Step 8
  checks through the check address, from the host and in a browser through an SSH
  tunnel. Step 9 is the decision to accept: it re-creates the client with the old
  address, checks it, starts it, and compares the address with the old client's. The
  page says that reopening is acceptance, and that a rollback after it discards users'
  writes.
- **[T-041-F003](reviews/T-041.md#t-041-f003), an early rollback could leave
  PostgreSQL stopped.** The rollback now acts on what exists, not on how far the window
  got. It stops the project's containers with plain Docker (none before step 5), always
  starts the old database and waits until it answers, and compares the database and
  the media store only against the records the window made. It says so when there is
  none. It checks that the old stores are closed before it starts the old server and
  client. Step 3 records the old store before copying, so a failed copy leaves the
  record in place. Step 1 changes the policies only after recording all three.
- **[T-041-F004](reviews/T-041.md#t-041-f004), the media comparison accepted incomplete
  records.** A manifest ends with a record of its entry count and the SHA-256 of its
  lines. `compare-manifests` refuses a manifest without it, one cut anywhere, one with a
  line removed or changed under it, malformed lines, and a path listed twice. `manifest`
  supports regular files and directories only: it refuses a store holding a symbolic
  link or a special file, or that is itself a link. Before the window, the page has the
  maintainer look for such entries.
- **[T-041-F005](reviews/T-041.md#t-041-f005), nothing excluded other writers.** A new
  helper, `oldclosed`, lists every container that mounts an old store, as written or
  resolved, and every container on the old database's networks. It also reports the
  database's published ports and network mode, and host processes with a file open in a
  store. It passes only when that is the old instance alone. It runs at step 1, before
  the backup, and again before a rollback reopens. Step 2 refuses another database
  session. The counts now carry a digest of each table's rows, so a row changed with its
  table's count unchanged shows. Taken before and after the dump, they show that nothing
  was written while it ran. The page says what the digests cover (rows as PostgreSQL
  prints them) and what they do not (sequences, indexes, permissions). Step 6 compares
  counts alone, since the migrations change rows' contents. Before the window, the
  page lists the host's scheduled jobs that name the stores, for the maintainer to pause
  any that write.
- **Rehearsal, third run** (2026-12-12): every block of the page as written, with
  podman, podman-compose and the release images built from scratch from `46b6f260`.
  Steps 5 and 6 ran in a shell exporting upstream's settings. Forward to the reopening,
  then back. The six partial windows each rolled back to identical stores and the old
  instance in service: after step 1, after step 2, during the copy, while recording the
  old store, with the new database running, and with the new server running. The
  negative checks were refused as they should be: `newgate` refused a `PORT` without an
  address, `MOUNT_DATA` and `MOUNT_SQL` at the old stores, and upstream's image. Step 4
  noticed a container already in the project. `oldclosed` refused a host process with a
  file open, another container mounting the store, and another on the database's
  network. A row changed under an unchanged count was found. The contents digests of all
  23 tables matched between PostgreSQL 11.22 and 19.0. The run found two faults, both
  corrected and run again: `newgate` named old stores only as resolved, and a rollback
  without a record printed the tool's error.
- **Results:** the operations tools' 56 tests (41 before, 15 new) pass in the release
  server image without network, as root (1 skipped) and as an ordinary user. black,
  isort and flake8 pass at CI's settings, and the document links resolve.
- **Not verified:** Docker Engine and Docker Compose v2 themselves, which this machine
  does not have; a copy of production's data; and the browser and access proxy, for
  which API requests stood in.

### Review round 2 corrections — 2026-12-13

[Round 2](reviews/T-041.md#round-2) resolved T-041-F004 and left four findings open;
each is corrected, and the procedure was rehearsed a fourth time
([DEPLOYMENT](../DEPLOYMENT.md#rehearsal)).
- **[T-041-F001](reviews/T-041.md#t-041-f001), creation before the checks.**
  - The compose file uses the long bind syntax with `create_host_path: false`, so a
    missing source stops the creation instead of being made on the host.
  - Before every creation, `newplan` runs the tool's new `compose-config` on what
    `newcompose config` resolved. It requires the three services, images by digest,
    exactly the expected binds (none that creates its source, none in the short syntax)
    and the expected published address.
  - It then checks on the host that `<new>` and its three paths exist without links,
    lie neither in nor around an old store, and are not the same directory as one
    (device and inode).
  - `newgate` now checks, on the host, that every inspected mount source exists without
    links. Step 4 checks that `mkdir` made the database directory and that it is empty.
  - One Docker daemon: Prepare requires no `DOCKER_` variable and records the daemon's
    ID. `samedaemon`, run by `newcompose` and `newgate`, requires both the shell's Docker
    and Compose's (under `env -i`) to answer that ID.
- **[T-041-F002](reviews/T-041.md#t-041-f002), the reopening gate took a typed
  address.** A new tool command, `old-binding`, reads the old client's saved
  `docker port` output. It supports only one binding of port 80 to one IPv4 address that
  is not every interface's, and refuses anything else; Prepare runs it, so an
  unsupported setup stops before the window. Every gate (`compose-config`,
  `containers`) takes `--old-ports` and `--publish old`, so at reopening the expected
  address comes from that file, never from what is typed. A check address must be
  `127.0.0.1:PORT` and differ from the old address. Step 9 also sets `PORT` from the
  file.
- **[T-041-F003](reviews/T-041.md#t-041-f003), the rollback misread interrupted records
  and stopped others' containers.** Every record a rollback reads is written to a
  `.tmp` file and renamed when complete: the restart policies, counts, dump, manifests
  and container lists. The rollback compares only against complete records and tells a
  failed read ("repeat this step") from a difference ("stop"). It stops only the
  containers recorded as the window's own: `newrecord` after each creation, and the
  dump's copy container. Step 5's creation requires the project to be empty, so nothing
  else is ever recorded.
- **[T-041-F005](reviews/T-041.md#t-041-f005), writers to the old stores.** The old
  database is stopped at the start of step 2 and stays stopped until acceptance or
  rollback, so nothing reaches it from a container or the host. `olddbcheck` confirms its
  directory holds the whole database. The directory is copied, and the counts and dump
  come from that copy, run by the old database's image in a container without network,
  then removed. The media store is recorded before the copy, checked again after it, and
  again before reopening. `oldclosed` must run as root, and refuses a process scan that
  could not read every process.
- **Tests:** the ops tests grow from 56 to 64. New: `old-binding`'s accepted and refused
  bindings; reopening from the saved ports (an all-interface address typed in both
  places is refused); check addresses; and `compose-config` on Compose v2's and
  podman-compose's forms, refusing the short syntax, `create_host_path`, other sources,
  writable config, named volumes, images without a digest, another project or service,
  privilege, host network and other ports.
- **Rehearsal, fourth run** (2026-12-13), with release images built from scratch from
  `70043de2`, GNU `find` and `grep`, and every block as written:
  - forward through reopening, steps 5 and 6 in a shell exporting upstream's settings,
    then the full rollback;
  - rollbacks after step 1, after step 2, during step 2, with the count file cut short,
    during the copy, after step 4 refused an occupied project, after step 5, and after
    step 6;
  - negative checks for each new gate.
  The run found three things, each changed and run again: wording, step 5's emptiness
  check, and the stand-in scan. The third run had used compatible substitutes for
  `find` and `grep` from the machine's tooling; this run used GNU's.
- **Results:** 64 ops tests pass in the release server image without network, as root
  (1 skipped) and as an ordinary user. black, isort and flake8 pass at CI's settings,
  and the document links resolve.
- **Not verified:** Docker Engine and Compose v2 (their resolved configuration's form
  from documentation, tested on an example); `oldclosed`'s whole-host scan as root;
  production data; the access proxy and browser.

### Review round 3 corrections — 2026-12-13

[Round 3](reviews/T-041.md#round-3), the final pass, left two Critical findings, which
justify a fourth round, and one High accepted as non-blocking; all three are corrected,
and the procedure was rehearsed a fifth time ([DEPLOYMENT](../DEPLOYMENT.md#rehearsal)).
- **[T-041-F001](reviews/T-041.md#t-041-f001), writes before isolation, and shared
  subtrees.**
  - The helpers are defined before Prepare. Prepare runs `apart` before creating
    anything: `<new>` and `<backup>` must not exist, and the directory each is made in
    must exist without links, lie in no old store by path, and be no directory of an
    old store under another name (`find -samefile` compares device and inode, so a bind
    mount of a store's directory is found).
  - `nomounts` refuses a file system mounted at or under a directory. It runs before
    each copy (step 2 into `<backup>`, step 3 into `<new>`), in `newplan` for both
    directories, and in `newgate` for `<new>`.
  - Copies are always fresh: step 3 stops at an existing `<new>/data`, as one chain in
    which `identical` describes a copy made by that run. Repeating a step removes a copy
    only through `removecopy`, which accepts only the window's three copies, as
    directories without links and with nothing mounted in them, and removes with
    `--one-file-system`.
  - Prepare checks this host's Compose: a probe binding a missing source with
    `create_host_path: false` must be refused and create nothing.
- **[T-041-F002](reviews/T-041.md#t-041-f002), the check address on older Engines.**
  The procedure requires Docker Engine 28.0.0 or later. Prepare checks the server's
  version and stops on an older one, since before 28.0.0 a port published on
  `127.0.0.1` can be reached from the same network segment and the client serves media
  without a sign-in. A known limit now says that reopening proves binding continuity
  only: the host's network and firewall decide who else reaches that address, as before
  the window.
- **[T-041-F003](reviews/T-041.md#t-041-f003), unrecorded starts and an optimistic
  stop.** `newgate` refuses any project container missing from `new-containers.txt`, so
  nothing unrecorded starts. The rollback's first step is `stopwindow`, on the recorded
  daemon: it reads each recorded container's state. A container that no longer exists
  is reported gone; any other failed read stops it. It ends `the window's containers
  are stopped` only when each one is stopped.
- **Rehearsal, fifth run** (2026-12-13), with release images built from scratch from
  `4cbc7523`:
  - every block as written, forward through reopening and back;
  - rollbacks after Prepare, after a repeated step 3, and after step 6;
  - negative checks for `apart` (existing, linked, inside, bind-mount alias),
    `nomounts` and `removecopy` with a mount inside the copy, `removecopy` on other
    paths, `newgate` with an unrecorded container, `stopwindow` with a failing daemon,
    an older Engine, and the Compose probe against a source-creating file.
  The run found one fault, changed and run again: step 3, repeated with its copy in
  place, skipped the copy but still compared the old one.
- **Results:** the tool is unchanged this round; its 64 tests passed as before. The
  document links resolve.
- **Not verified:** Docker Engine and Compose v2 themselves (the Engine version and
  daemon ID were stand-ins); `oldclosed`'s whole-host scan as root; production data;
  the access proxy and browser.

### Review round 4 corrections — 2026-12-13

[Round 4](reviews/T-041.md#round-4) found both Critical findings still open; both are
corrected, and the procedure was rehearsed a sixth time
([DEPLOYMENT](../DEPLOYMENT.md#rehearsal)).
- **[T-041-F001](reviews/T-041.md#t-041-f001), writes after a refusal, and escaped mount
  paths.**
  - Prepare is one function, `prepare`, which stops at its first failure. It checks the
    `DOCKER_` variables and `apart` before creating anything. Then it creates the two
    directories, records their device and inode in `dirs.txt`, and records the images
    atomically.
  - `ourdirs` checks that `<new>` and `<backup>` are still those directories (not
    links, the recorded device and inode, nothing mounted in them). Every later block
    that writes to them runs only after it passes: a chain beginning with it, or an
    `if ourdirs; then … fi`. The same goes for `newplan`, `newgate`, `newrecord`,
    `removecopy`, `stopwindow` and the rollback's comparisons. The rotation's backup
    folder is now `<backup>/rotation`, inside the checked directory.
  - The paths (`<new>`, `<backup>`, `<tools>` and the old stores, resolved) may hold
    only letters, digits, `.`, `_`, `-` and `/`; `apart` and `nomounts` refuse others.
    The kernel escapes only other characters in mount paths, so a mount at or under a
    plain path always shows its plain prefix; `nomounts` compares the kernel's fields
    as written.
- **[T-041-F002](reviews/T-041.md#t-041-f002), ingress before acceptance.** Nothing of
  the new instance publishes a port before reopening, so no check of Docker's routing
  policy is needed for the window.
  - The check address is gone. Step 4 sets `PORT` from the old client's saved ports.
    Step 6 creates the client on that address but does not start it; the rotation's
    step 15 does not start it either. Step 9 checks it with `newgate` and starts it,
    which reopens.
  - Step 8 checks through a copy of the client created with `--network none`, gated on
    having no network, no published port and only `<new>/data` read-only, and probed
    with `docker exec … wget`.
  - The Engine minimum was there only for the check address, and is dropped. A known
    limit now says that the host's network, firewall and Docker settings, an Engine
    before 28.0.0 included, decide who else reaches the reopened address and the bridge
    network, as they do for the old instance.
- **Rehearsal, sixth run** (2026-12-13), with release images built from scratch from
  `0d6c7677`:
  - every block as written, forward through reopening and back;
  - rollbacks during step 8 and after Prepare;
  - negative checks: Codex's case of `<backup>` a link into the old store (Prepare
    refused and the old store was unchanged), a mount under a name with a tab and a
    backslash, a path with a space, `<backup>` swapped during the window, and a check
    client created with a network.
  The rehearsal driver first ran two rollbacks with the wrong block numbers; they were
  repeated.
- **Results:** the tool is unchanged; the document links resolve.
- **Not verified:** Docker Engine and Compose v2 themselves (the daemon ID was a
  stand-in); `oldclosed`'s whole-host scan as root; production data; the access proxy
  and browser.

### Review round 5 corrections — 2026-12-13

[Round 5](reviews/T-041.md#round-5) found both Critical findings still open; both are
corrected. For F002 the maintainer chose, of three options offered, to isolate the
backend rather than check Docker's settings or accept the risk. The procedure was
rehearsed a seventh time ([DEPLOYMENT](../DEPLOYMENT.md#rehearsal)).
- **[T-041-F001](reviews/T-041.md#t-041-f001), writes through links inside the
  directories.** `ourdirs` now also refuses any symbolic link, and any regular file with
  more than one name, anywhere inside `<new>` or `<backup>`. Either could lead a write,
  or a removal, to an old store's file. Every write still runs only after it passes,
  step 4's copies included.
  - Step 7 first requires `<backup>/rotation` not to exist yet, so the rotation makes
    its folder fresh inside the checked directory. It then runs `ourdirs` before each of
    the rotation's steps, which go on only when it prints `directories as made`.
- **[T-041-F002](reviews/T-041.md#t-041-f002), the backend reachable before
  acceptance.**
  - The compose file adds two services in the profile `closed`: `sql-closed`, with
    `network_mode: none`, and `server-closed`, sharing only `sql-closed`'s loopback
    (`network_mode: service:sql-closed`, `POSTGRES_HOST: 127.0.0.1`). They use the same
    images and binds and never restart by themselves.
  - Steps 5 to 8 run on them: restore, migrations, the rotation and the checks. So
    until acceptance nothing outside the host can reach the database or the API,
    whatever Docker's routing allows.
  - At step 9, the closed services stop, and the production `sql`, `server` and
    `client` are created over the same data, gated, and started. The database starts
    only after both closed containers are checked stopped; then the server, then the
    client on the old address.
  - The tool's `compose-config` checks the five services: the closed ones' network
    modes, profile and restart, and that the production ones have no network mode and
    no profile. `containers` requires `sql-closed`'s network mode `none`, and
    `server-closed`'s `container:` followed by `sql-closed`'s ID. It refuses a
    production service with `none`, `host` or `container:`.
- **Tests:** 66 ops tests (64 before), as root (1 skipped) and as an ordinary user.
  black, isort and flake8 pass at CI's settings.
- **Rehearsal, seventh run** (2026-12-13), with release images built from scratch from
  `8dc8a530`:
  - every block as written, forward through reopening and back;
  - the closed containers had only a loopback interface, and nothing published a port
    before step 9;
  - rollbacks with the closed services running and part-way through step 9, repeated
    after the rehearsal driver's own cleanup first failed;
  - negative checks for a link and a second name planted inside the directories.
- **Not verified:** Docker Engine and Compose v2 themselves (the daemon ID was a
  stand-in); `oldclosed`'s whole-host scan as root; production data; the access proxy
  and browser.

### Review round 6 corrections — 2026-12-13

[Round 6](reviews/T-041.md#round-6) resolved T-041-F001 and kept the isolated design; it
left F002 open at step 9's handover. Both points are corrected, with the availability
limit it noted.
- **[T-041-F002](reviews/T-041.md#t-041-f002), the handover.**
  - `closedstopped` reads each closed container on its own and requires exactly one of
    each, reporting `false`. A read that fails is not a stop; `sort -u` over several
    answers is gone.
  - `handover`, one function that stops at its first failure, gates the five
    containers and checks the closed ones stopped, then starts the production
    database. It requires it to answer within two minutes, then checks the gate and the
    stop again, then starts the server, waits for it and runs `verify`. The client's
    start is chained on the gate and the stop check too. Run again after a failure, it
    starts nothing unchecked.
  - The acceptance boundary is the production database's start, since on a host whose
    Docker lets other machines reach bridge networks the database or the API could be
    reached before the client starts. Step 9, "How it stays reversible" and the
    rollback's opening say so.
- **The availability limit F001 noted:** an interrupted rotation can leave a file with
  two names in `<new>/data`, which `ourdirs` refuses. `ourdirs` is now two checks of one
  directory each (`ourdir`). The rollback, which writes only to `<backup>`, checks only
  `<backup>`, so such a pair no longer holds it up. Step 7 says how to finish the
  rotation's move, after which `ourdirs` passes again.
- **Rehearsal, eighth run** (2026-12-13), with release images built from scratch from
  `9bbc917f`:
  - every block as written, forward through reopening and back;
  - `handover` refused, starting nothing, with the closed services running, a
    container missing from the record, and the closed server removed;
  - with a database that never answers, it stopped before the server's start;
  - with an interrupted rotation's second name in `<new>/data`, `ourdirs` refused and
    `ourdir <backup>` passed;
  - the rollback after the closed server's removal ended as the full one did.
- **Results:** the tool is unchanged; the document links resolve.

T-042 is complete: [its record](COMPLETED_TASKS.md#t-042).

<a id="t-043"></a>

T-043 is complete: [its record](COMPLETED_TASKS.md#t-043).

<a id="t-044"></a>

## T-044 — Require explicit handover success before reopening the client

**Status:** Ready
**Owner:** Implementer
**Phase:** 5 follow-up
**Priority:** Non-blocking for Phase 5
**Depends on:** T-041
**Relevant context:** [T-041-F006](reviews/T-041.md#t-041-f006)

### Acceptance criteria

- The stopped-state gate requires a successful inspection and exactly
  one stopped result per closed container. A synthetic inspection
  that prints `false` and exits nonzero prevents startup.
- The client start requires a successful handover for the current
  window and its recorded containers. A failed or interrupted readiness
  or media verification prevents the client start when its block is
  run separately. A completed handover still permits the client to open.
