# TASKS.md — Nekomaru

**Purpose:** Unfinished work: ready, active, blocked or in review.
**Owner:** Planner (definitions); Implementer and Researcher (status of their own tasks)
**Last updated:** 2026-12-14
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
database and its migration wait for the Phase 5 maintenance window. The copy is the
window's own restored database, before acceptance ([OPS-003](DECISIONS.md#ops-003),
2026-12-13)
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
- **Not yet done:** the migration on a restored copy of the production database. Since
  [OPS-003](DECISIONS.md#ops-003) (2026-12-13) that is the window's own restore, checked
  before acceptance; no production data is copied off its host.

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
  update, unless a reason to deploy earlier is recorded. **Recorded 2026-12-13
  ([OPS-003](DECISIONS.md#ops-003)):** production starts on 19.0, the tested version;
  19.1 follows as an update of the pinned image.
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
  restored copy, with the rehearsal's results recorded. (Rehearsed on the development
  instance with synthetic data; production's own restored copy is checked inside the
  window before acceptance, [OPS-003](DECISIONS.md#ops-003).)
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

T-041 is complete: [its record](COMPLETED_TASKS.md#t-041).

T-042 is complete: [its record](COMPLETED_TASKS.md#t-042).

<a id="t-043"></a>

T-043 is complete: [its record](COMPLETED_TASKS.md#t-043).

<a id="t-044"></a>

T-044 is complete: [its record](COMPLETED_TASKS.md#t-044).

<a id="t-045"></a>

## T-045 — Confirm interrupted deployment work has ended before resuming

**Status:** Deferred until after the first deployment (maintainer, 2026-12-13)
**Owner:** Implementer
**Phase:** 5 follow-up
**Priority:** Non-blocking for Phase 5
**Depends on:** T-044
**Relevant context:** [T-044-F003, final disposition](reviews/T-044.md#round-3-f003)

### Acceptance criteria

- After a canceled block or lost session, the deployment procedure tells the operator
  how to confirm completion of the interrupted work or stop if it cannot be confirmed.
  An empty Docker event window alone does not authorize a retry or rollback. Cover the
  old services, the new project's services and one-off commands that can write the
  copies, including secret rotation. Give a recovery path before daemon identity has
  been recorded that leaves the old instance untouched.
- On an isolated Docker Engine and Compose instance, exercise recovery after an
  interrupted start or stop and after a long-running one-off write. Verify that a
  delayed or unavailable event cannot let the operator proceed while work may still be
  in flight, and that a completed or reconciled command permits recovery.

<a id="t-046"></a>

T-046 is complete: [its record](COMPLETED_TASKS.md#t-046).

<a id="t-047"></a>

T-047 is complete: [its record](COMPLETED_TASKS.md#t-047).

<a id="t-048"></a>

## T-048 — Fold the first deployment's lessons into the procedure, and document updates

**Status:** In Review, round 4: a focused check of F003 and F004 (maintainer, 2026-12-14)
**Owner:** Planner
**Phase:** post-launch (after Phase 5)

The first production deployment (2026-12-14) followed DEPLOYMENT and needed these
changes, made by hand during the window. They go into the procedure:
- **Unstable inode numbers.** On a union filesystem such as Unraid's user shares, the
  device and inode a path reports can change between lookups, so `ourdirs` would refuse
  later in the window. The new and backup directories go on a filesystem with stable
  inodes (there, the disk's own path). Add a check before Prepare.
- **The old database publishes a port.** `oldclosed` refuses while the old database
  publishes one; remove the publication before the window.
- **The old client publishes on every interface.** `old-binding` refuses; publish the old
  client on the one address the access proxy uses before the window.
- **Step 8 starts its requests before the check client answers.** Wait for it first.
- **No `secret:` line in `config.yaml`.** The old value is then the built-in default;
  OPERATIONS' rotation steps 5 and 11 handle it (step 11 adds the line).
- **Rotation step 14 takes the account name**, not a password; say so.
- **Compose v5** rendered the plan in a form `compose-config` accepted.
- **Updating to a later release** is not documented: add a short procedure for releases
  without a migration (image digests in `.env`, recreate, check, way back).

### Written — 2026-12-14

- DEPLOYMENT, *What you need*: Compose v2 or later (v5.8.1 in production), `findmnt`, the
  hand-installed Compose plugin lost on a reboot, and stable inode numbers for `<new>`
  and `<backup>`. `apart` refuses a parent on a FUSE file system (`findmnt`'s last line,
  for stacked mounts); checked here on an ext4 mount (accepted) and a FUSE one (refused).
- DEPLOYMENT, *Find the old instance*: the old database publishes no port, and the old
  client publishes on exactly one IPv4 address, both settled before the window.
- DEPLOYMENT step 8 waits up to 30 s for the check client before its requests.
- OPERATIONS rotation step 5 takes the built-in default `change` when `config.yaml` has no
  `secret:` line; step 11 then adds the line; step 14 says `<administrator>` is the
  account's name and the passwords are typed at prompts.
- DEPLOYMENT, new *Updating to a later release*: prepare and check the images, back up
  `.env` and a database dump, switch the digests, recreate `server` and `client` with
  `--no-deps`, check, and the way back. Its blocks parse (`bash -n`); it has not run
  yet: release 1.1.0 is its first use.
- DEPLOYMENT's rehearsal record notes the production deployment and the five changes.

### Review round 1 corrections — 2026-12-14

- **F001, schema.** *Updating* now requires, before anything changes, that the
  database's Alembic revision is the one head of both the running server image and the
  new one (`sameschema`). Each head is read with `alembic heads` from the image, with its
  entrypoint replaced, no network and placeholder database settings. Otherwise it says
  to plan a window.
- **F002, recovery point.** `backup` makes a new private folder per attempt
  (`mktemp -d`), refuses unless `.env` names the running images, refuses a second backup
  in one session, and marks the folder `complete` only after the settings and a dump
  that `pg_restore --list` reads. `switch` and the way back need a complete folder;
  `switch` also needs `.env` unchanged since the backup.
- **F003, Unraid views.** `apart` reads the file system type with `stat -f`, whose
  status is kept and which reports the file system the path is on: FUSE is type
  `65735546`. On a host whose `/mnt/user` is FUSE, it also compares paths within their
  shares (the part after `/mnt/<view>/`), so a new folder that lies in, or would hold, an
  old store's share path is refused whatever the views. The prerequisites say where to
  put the new folders on Unraid; `findmnt` is no longer needed.
- **F004, one daemon.** Every update command goes through `dk` (`env -i` Docker), and
  `current` proves the three services are single running containers created from
  `<new>`'s compose file, with the server and client on the images `.env` names.
- **F005, configuration.** Rotation step 5 now prepares the new `config.yaml` (the old
  one without `secret:` lines, a final line break, then the new `secret:`); step 6 checks
  it with the server's own loader (`yaml.SafeLoader`) before anything is renamed: every
  other setting equal and the new secret in effect. Step 11 installs that file with
  `cat >`, keeping the file's owner and mode.
- **F006, bounds.** Step 8's requests are bounded (`timeout 15`, `wget -T 5`, a 30 s
  deadline). The update's `ready` gives each request 5 s and gives up after two minutes;
  steps 4 and 5 chain every command with `&&`, and the way back runs the same checks.
- **Notes.** The old-instance settings paragraph says which check refuses each
  (`old-binding` in Prepare, `oldclosed` at step 1). STATUS gives the production
  database's revision after the deployment.
- **Checks:**
  - **Update rehearsal**, on an isolated Podman 5.8.9 engine driven by Docker CLI 29.5.3
    and Compose v5.8.1, the versions on the production host. Its five blocks ran as
    written, placeholders substituted, from release 1.0.0's published images to a
    candidate built from this tree and pushed by digest to a local registry; 31 checks
    passed. They cover refusals and recovery:
    - refusals: `sameschema` with the database set back to `a26be277dcfd`; `current`
      through a symbolic link to `<new>`; `switch` without a complete backup; a second
      `backup` in the session; a retry's `backup` after `switch`;
    - one daemon: `current` with a stray `DOCKER_HOST` in the shell;
    - an interrupted dump: no `complete`, `u` unset;
    - forward: same database container, `schema 9c3f6a1e2d47`, `ready`, both containers
      `1.1.0-rehearsal`;
    - the way back: 1.0.0 again, `.env` identical to the original;
    - an unpullable image: step 4 stopped at `up` with no check after it, then the way
      back; `ready` with the client stopped gave up at 121 s.
  - **`apart`**, as written: a real FUSE parent (`fuse.portal`, type `65735546`) refused.
    In a simulated Unraid tree (`/mnt` rewritten to a test root, `/mnt/user`'s probe
    pointed at a FUSE mount), separate shares passed and a new folder or backup inside
    a store, or holding one, through the other view was refused; 8 cases.
  - **Rotation config**, steps 5 and 6 as written on 11 YAML fixtures with the server
    image's PyYAML:
    - checked: plain, no final newline, no secret, comment last, empty, quoted key,
      two `secret:` lines, a nested `secret`;
    - not checked: flow mapping and a document end marker (parse errors), a block-scalar
      secret (`differs`).
  - Every `sh` block in DEPLOYMENT (36) and OPERATIONS (21) parses with `bash -n`.
- **Not verified:** Unraid itself (its views were simulated); the rehearsal used Podman's
  Docker-compatible API, not Docker Engine.

### Review round 2 corrections — 2026-12-14

*Updating* is rebuilt so that every check runs immediately before the change it guards,
in four steps: prepare, back up, `update`, `back`.
- **F001, F002: checks before changes, bound to this instance.**
  - The backup's `record` names `<new>`, the daemon's ID and the database container's
    full ID. It also keeps the settings, the compose file and Compose's resolved
    configuration.
  - `ours` checks the record against the live daemon and the one database container,
    which must be running.
  - `update` runs, in order, before any change: `ours`; `current`; `.env` equal to the
    backup's; the new settings resolving to the backed-up configuration but for the two
    images; `sameschema` of the database against the running and new server images.
    Only then does it publish the settings and recreate.
  - `back` runs before any change: `ours`; `.env` being the backup's or this update's;
    the saved settings still resolving as at the backup; `sameschema` against the
    backup's own server image; at most one server and one client container, in any
    state. Then it publishes and recreates.
  - Settings are published by copying beside `.env` and renaming over it, so `.env` is
    always one whole file.
  - The introduction says the site stays open: users and the server's own jobs keep
    writing, the way back keeps their writes, and the dump is for a damaged database
    only.
- **F003: Unraid's views.** Unraid is recognised by `/etc/unraid-version`; if
  `/mnt/user` cannot then be read as FUSE, `apart` stops. Paths `apart` cannot compare
  are refused: an old store or new folder at a view's root (such as all of `/mnt/user`
  or `/mnt/user0`), or under `/mnt/disks`, `/mnt/remotes`, `/mnt/addons` or
  `/mnt/rootshare`.
- **F004: the configuration Compose applies.** `current` compares each container's
  `com.docker.compose.config-hash` label with `config --hash` for the settings in place.
  The hash covers images, mounts, ports and environment, and Compose uses it to decide
  what to recreate. It looks containers up by label including stopped ones (`oneid`:
  exactly one per service) and keeps every lookup's status.
- **F005: the configuration install.**
  - Step 6's check compares type and value (`canon`) and exits non-zero with a reason;
    on a YAML error it names only the file and line, never its contents.
  - Step 11 copies beside `config.yaml`, with its owner and mode, then renames, then
    `cmp`, then `rotate status`, each only after the one before succeeded.
- **F006: readiness.**
  - `ready` needs both `curl -f` requests to succeed with 200, each given what is left of
    the two minutes.
  - Step 8's `status` marks a 200 whose body did not arrive whole (`200-incomplete`),
    each request gets what is left of the 30 s, and the link samples run only after
    `page: 200`.
- **Checks:**
  - **Update rehearsal** (same engine, CLI and Compose as round 1; Podman's daemon ID,
    new at every call, replaced by a fixed stand-in). Its four blocks ran as written;
    43 checks passed.
    - Every refusal below left `.env` and the three containers' IDs unchanged. `update`
      or `back` was refused with: no backup; the database moved off the head after the
      backup; `.env` changed after it; the compose file changed after it; a backup of
      another database container; a backup from another daemon; the database stopped.
    - `current` refuses after `.env`'s `PORT` changes, after the compose file changes a
      mount, and with a stopped duplicate container; it passes with a stray
      `DOCKER_HOST`.
    - An interrupted dump leaves no complete backup; a second backup is refused.
    - Forward: the same database container, both containers `1.1.0-rehearsal`, only the
      two image lines changed, `.env` keeps its mode; `update` again is refused.
    - `ready` refuses requests that print 200 but fail.
    - Back: with the client stopped it returns to 1.0.0, with `.env` byte-identical; an
      unpullable image stops `update` at `up`, and `back` recovers; a second update
      passes.
  - **`apart`**: 18 cases, as written, in a simulated Unraid tree. Refused: overlaps
    through another view (disk, pool, `user0`), a share root holding a store, a store at
    all of `/mnt/user` or `/mnt/user0`, a target under `/mnt/disks`, Unraid with
    `/mnt/user` not FUSE or missing, and a real FUSE parent. Accepted: separate shares,
    beside a store in its share, outside `/mnt`, and, without Unraid, the other-view
    overlap, which then cannot exist.
  - **Rotation config**: 18 fixtures and 4 installs.
    - Step 5 as written, then step 6 (11 fixtures): the 11 cases of round 1, with the
      same results; the step 6 messages hold no secret.
    - Hand-written candidates (7 fixtures): int to float, bool to int, string to int,
      and list order are refused; key order is accepted; a file broken after the
      secret is refused, naming its line only; a wrong secret is refused.
    - Step 11 with `rotate` stubbed: it works; a failed copy or rename leaves the old
      file and skips `rotate`; a failed `cmp` skips `rotate`.
  - **Step 8**, as written, with a stand-in `docker` on `PATH`:
    - a whole 200 runs the samples;
    - a 200 cut short gives `200-incomplete` at 30 s, with no samples;
    - no answer gives `none` at 30 s;
    - refused until 20 s, then 200, answers at 20 s.
  - Every `sh` block in DEPLOYMENT (35) and OPERATIONS (21) parses with `bash -n`.
- **Not verified:** Docker Engine and its daemon ID; Unraid itself.

### Review round 3 and the maintainer's decision — 2026-12-14

Review round 3, the final pass under the cap, resolved F001, F002, F005 and F006 and left
F003 and F004 High ([record](reviews/T-048.md#round-3)). **The maintainer decided**
(2026-12-14): correct both. Codex then makes one focused check of F003 and F004 only.
Any non-Critical finding left after it is recorded as a known limit, with no further
round.

### Round 3 corrections — 2026-12-14

- **F003: a path written another way.** `apart` requires each new folder to be written
  in its plain form (`readlink -m` of it is itself: no `//`, `.` or `..` part, no
  trailing `/`), before any comparison and before anything is written. A share root
  spelled with `//` is refused.
- **F004: what the hash leaves out.**
  - `pinned`: `<new>/docker-compose.yml` must be the new release's own, byte for byte,
    downloaded from its tag in step 1. Compose's service hash does not cover the
    project's networks, dependencies or scaling, but these come from that file alone.
    The settings can then change services only through `.env`'s variables, which the
    hash covers. A release that changes its compose file needs a window.
  - `current` runs `pinned`, and requires each container to be attached to
    `nekomaru_default` alone, the one network that file gives every service.
  - `update` no longer compares the resolved configuration with image references
    replaced across the whole text. Each line by which the new settings differ from the
    backed-up ones must be `SERVER_IMAGE=` or `CLIENT_IMAGE=`, and the compose file is
    pinned, so the new settings can change only the services' images.
  - `back` runs `pinned`. A server or client container that exists must carry
    `<new>`'s compose file and the configuration hash of the saved settings or of this
    update's; a missing or stopped one is still accepted.
  - `ours` and `back` capture each command's status before comparing its output
    (`ours`: the record and the database's state; `back`: `config`). The new `samedb`
    does the same for the after-check.
- **Checks:**
  - **Update rehearsal** (same engine, CLI, Compose and daemon stand-in as round 2;
    `<tag>` was `v1.0.0`, whose compose file is this tree's): 47 checks passed.
  - The new cases. `current` refuses when the compose file renames the default network,
    and when the server is also on a second network. `update` is refused, with nothing
    changed, when an image variable is added to another setting. `back` is refused, with
    nothing changed, when a lone server container was not made by Compose. `back` then
    runs with the server missing and the client stopped.
  - **`apart`**: 22 cases, as written. Added: a share root written with `//`, a
    trailing `/`, a `/./` part, and `//` in the backup's path, all refused.
  - Every `sh` block in DEPLOYMENT (35) and OPERATIONS (21) parses with `bash -n`.
- **Not verified:** Docker Engine and its daemon ID; Unraid itself; the download of a
  tag's compose file on the production host.

<a id="t-049"></a>

## T-049 — Find why a signed-in homepage sometimes gets the anonymous `/api/info`

**Status:** Ready
**Owner:** Implementer
**Phase:** post-launch (after Phase 5)
**Priority:** Low: seen only in headless Firefox with scripted reloads

While checking T-047, two of eight Firefox page loads showed a signed-in header but no
featured card. The server log showed the homepage's `GET /info` sent without
credentials after the sign-in request, where good loads send it as the user. Chrome
showed it in none of twelve loads. Only startup's configuration read and the homepage
fetch `/info`, and sign-in clears the client's cache between them. A credential-free
request in the server log is a request sent without the login, so the order in which
the client sends it and attaches credentials is the first thing to check; a browser
cache hit would leave no request in the log. Reproduce against the released client,
then fix or close.
