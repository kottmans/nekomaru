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
<a id="review-round-3-and-the-maintainers-decision--2026-12-14"></a>

T-048 is complete: [its record](COMPLETED_TASKS.md#t-048), with the maintainer's decision
after review round 3.

<a id="t-049"></a>

## T-049 — Find why a signed-in homepage sometimes gets the anonymous `/api/info`

**Status:** Ready
**Owner:** Implementer
**Phase:** post-launch (after Phase 5)
**Priority:** Medium: seen in production by the maintainer (2026-12-14); a reload clears it

While checking T-047, two of eight Firefox page loads showed a signed-in header but no
featured card. The server log showed the homepage's `GET /info` sent without
credentials after the sign-in request, where good loads send it as the user. Chrome
showed it in none of twelve loads. Only startup's configuration read and the homepage
fetch `/info`, and sign-in clears the client's cache between them. A credential-free
request in the server log is a request sent without the login, so the order in which
the client sends it and attaches credentials is the first thing to check; a browser
cache hit would leave no request in the log. Reproduce against the released client,
then fix or close.

**Seen in production, 2026-12-14.** Right after the update to 1.1.0, the maintainer
signed in, in a private window, and the homepage showed no featured post; after a reload
it did. The feature was never lost: `post_feature` still held its only row, made before
the update. The server log of that moment was not read.

<a id="t-050"></a>

## T-050 — Name the production containers, give them an icon, and let the update apply that

**Status:** In Review, round 4 (round 3 corrections made 2026-12-14)
**Owner:** Implementer
**Phase:** post-launch (after Phase 5)
**Priority:** Maintainer's request after launch
**Relevant context:** [OPS-004](DECISIONS.md#ops-004), [DEPLOYMENT, Updating](../DEPLOYMENT.md#updating)

### Acceptance criteria

- `deploy/docker-compose.yml` names the containers `nekomaru`, `nekomaru-api` and
  `nekomaru-db`, and gives each the label `net.unraid.docker.icon` with the address of
  `deploy/nekomaru-icon.png` on `main`. Nothing else in it changes.
- `deploy/nekomaru-icon.png` is a square icon of the logo's cat with its picture,
  legible at 48 px on light and dark backgrounds.
- DEPLOYMENT's update applies a new release whose compose file differs from the running
  release's only in `container_name` and `net.unraid.docker.*` labels. It checks that
  difference, and that the running release's own compose file is in place, before
  anything changes. Its way back restores both files. The recovery point names the
  database by its data directory.
- The update is rehearsed from 1.1.0 to a candidate with the new compose file and back,
  with the earlier refusals still refusing before any change.

### Built — 2026-12-14

- **`deploy/docker-compose.yml`:** `container_name` `nekomaru-api`, `nekomaru` and
  `nekomaru-db` on `server`, `client` and `sql`. Each also gets the label
  `net.unraid.docker.icon`, the address of `deploy/nekomaru-icon.png` on `main`. The
  closed services are unchanged, and so is everything else.
- **`deploy/nekomaru-icon.png`** (256 × 256, RGBA): the logo's cat with its picture.
  Each opaque pixel goes to the nearest art, the cat's or the N's; the N's share is
  cleared, so the cat keeps its own white edge. Checked by eye at 256 and 48 px on light
  and dark.
- **DEPLOYMENT, Updating:**
  - New placeholder `<old tag>`. Step 1 downloads both releases' compose files.
  - `current <file> [settings]` pins the compose file in place to the file given: the
    running release's before the update, the new release's after it, and the backup's
    after the way back.
  - `onlynames` resolves both compose files with the same settings, every profile
    included, as JSON. It compares them in the new server image's Python without
    network, after removing each service's `container_name` and `net.unraid.docker.*`
    labels. It prints `compose: the same` or `compose: names and Unraid labels change,
    nothing else`.
  - The record names the database by its data directory (`dbdir`: the source of the
    mount at `/var/lib/postgresql`, with its device and inode); `ours` and `samedb`
    check that.
  - `update` also requires `.env` and the compose file in place to be the backup's, and
    refuses when another line of `.env` names an image variable. It then publishes the
    new compose file and settings by rename, and runs `nk up -d`. Compose recreates what
    changed, all three containers when the names change.
  - `back` accepts the backup's compose file or the new release's, and the backup's
    settings or this update's. The saved files must still resolve as at the backup.
    Every existing container, the database's included, must carry `<new>`'s file and
    the hash of the saved files or of this update's. Then it publishes both saved files
    and runs `nk up -d`.
  - `nkf` resolves paths from `<new>` (`--project-directory`), so the saved and
    downloaded copies resolve as the file in place does. In the sandbox, this gave
    identical `config` output and hashes.
  - Known limits: the two limits T-048 accepted are closed.
- **Checks:**
  - **Rehearsal**, as before: Docker CLI 29.5.3 and Compose v5.8.1 on an isolated
    Podman engine, with the fixed daemon ID stand-in. It went from released 1.1.0 (GHCR
    digests, v1.1.0's compose file downloaded) to a 1.2.0 candidate (local registry, this
    tree's compose file), and back. 53 checks passed:
    - `onlynames` refuses a changed port, an added proxy label, a mount made writable,
      and the closed database given a network. It accepts other `net.unraid.docker.*`
      labels, and reports the same file as `the same`.
    - `current` refuses: the new release's file before the update, an edited file in
      place, a changed `PORT`, a second network, a stopped duplicate. It passes with a
      stray `DOCKER_HOST`.
    - With nothing changed, `update` or `back` refuses:
      - without a backup;
      - with the database off the head;
      - after `.env` or the compose file changed after the backup;
      - with another `.env` line naming an image variable;
      - with a backup of another database directory or daemon;
      - with a new compose file that changes the port;
      - with the database stopped;
      - with a lone server container Compose did not make;
      - when run again after the update.
    - Forward: the containers become `nekomaru`, `nekomaru-api` and `nekomaru-db`, each
      with the icon label, on 1.2.0-rehearsal, with the same database directory; the
      compose file in place is the new release's, and `.env` changed only in its image
      lines.
    - Back, with the server missing and the client stopped: the old names, 1.1.0, both
      files byte-identical to the originals.
    - The way back also recovers with only the new compose file in place, and after an
      unpullable image stopped the update at `up`. A second update passes.
  - `deployment-check.py compose-config` accepts the new compose file as it did v1.1.0's,
    with all five services `as expected`. Its 39 tests pass.

### Review round 1 corrections — 2026-12-14

The update now replaces the containers itself instead of letting Compose recreate
them. `switchto` stops the three containers (`stop -t 60`), removes them, and checks
that none is left and that no container at all uses the data directory. It then
publishes the files and starts `sql` alone. It waits for the database (`dbready`),
checks its schema against the server image that will start, and only then starts
`server` and `client`. Every start names its services. `update` and `back` both end in
it, and the site is down for about half a minute.
- **F001 (Critical), two databases.**
  - `nocompose` refuses settings that set any `COMPOSE_` or `DOCKER_` option but
    `COMPOSE_PROJECT_NAME=nekomaru`. Prepare checks `.env`, `update` checks the new
    settings, and `back` checks the saved ones.
  - Every start names its services, so no profile's service is selected.
  - `mounting` lists every container, in any state, that mounts the recorded data
    directory. `samedb` requires it to be the database container alone; `update` checks
    it before any change and after. `back` requires none but the database's.
    `switchto` requires none at all before the database is created.
- **F002 (High), an interrupted recreation.** Compose no longer recreates a container in
  place: the containers are removed before new ones are created, so its temporary
  replacement does not arise. `ours` accepts no database container, when the recorded
  directory is still the same. `back` accepts every service missing, stopped, or made
  from either release's files. It checks the schema before any change when the database
  runs; otherwise `switchto` checks it after starting the database alone, before the
  server. Duplicates of a service are still refused.
- **F003 (High), other profiles.** `onlynames` resolves both files with `--profile '*'`,
  every profile enabled; `--profile closed` left out a service of another profile.
- **F004, database readiness.** `dbready` waits up to two minutes for `pg_isready`
  after the database starts, before the schema check and the other services.
- **F005, publication.** `publish` writes a fresh `mktemp` file beside the destination,
  gives it the destination's owner and mode, and renames it over the destination. A
  failure removes the temporary file.
- **F006, names on the network.** `onlynames` refuses a container name that is another
  service's name, container name or network alias.
- **Checks:**
  - **Rehearsal** as before (Docker CLI 29.5.3, Compose v5.8.1, isolated Podman engine,
    fixed daemon ID stand-in), from released 1.1.0 to the 1.2.0 candidate and back:
    65 checks passed:
    - `onlynames` refuses a changed port, an added proxy label, a service added under a
      `maintenance` profile, and the server named `sql`; it accepts other
      `net.unraid.docker.*` labels. `nocompose` refuses `COMPOSE_PROFILES=closed` (with
      or without `export`), `COMPOSE_REMOVE_ORPHANS` and `DOCKER_HOST`, and accepts the
      stock settings.
    - With nothing changed, `update` or `back` refuses:
      - with the running database off the head;
      - with `COMPOSE_PROFILES` in `.env` or in the backed-up settings;
      - with another `.env` line naming an image variable;
      - with a backup of another database directory or daemon;
      - after `.env` or the compose file changed after the backup;
      - with a new compose file that changes the port;
      - with a stopped closed database container on the data directory (made with
        `--profile closed create sql-closed`);
      - with a second database container;
      - with the server stopped (`update`), or a lone server container Compose did not
        make (`back`).
    - Forward: `database ready` before the server starts; the names `nekomaru`,
      `nekomaru-api` and `nekomaru-db` with the icon label, on 1.2.0-rehearsal; the
      database alone on its directory; `.env` changed only in its image lines.
    - Back, with the server missing and the client stopped: the old names, 1.1.0, both
      files byte-identical to the originals.
    - Back after `switchto` was interrupted after the removal, after the publication,
      and after the database started: each time the old names, `ready`. Also run again
      when already back, and with the database stopped.
    - An unpullable image stops `update` after the database started; `back` recovers. A
      second update passes.
  - `publish`: a symlink at `<destination>.next` is left alone and the destination
    replaced; a failed rename leaves the live file and no temporary file; a failed
    comparison is reported.
  - Compose 5.8.1: `--profile closed` resolves five services, `--profile '*'` the
    added one too.
  - Every `sh` block in DEPLOYMENT parses with `bash -n`.

### Review round 2 corrections — 2026-12-14

- **F001 (Critical), a server reaching the cluster another way.**
  - `servers` (as root) lists every host process whose working directory holds the
    recorded cluster. A cluster is known by the system identifier in
    `global/pg_control`, the first eight bytes, read through `/proc/<pid>/cwd`. Every
    PostgreSQL server process keeps its working directory in its data directory,
    whatever container runs it and whatever bind, parent or subdirectory, or share view
    reaches the files.
  - `onlyours` requires each such process to be the database container's first process
    (`.State.Pid`) or a child of it.
  - `samedb` adds `onlyours`, so `update` checks it before any change and after.
  - `back` runs `onlyours` when the database container runs; otherwise it requires
    `servers` to be empty.
  - `switchto` requires `servers` to be empty before it starts the database.
  - The exact-mount check (`mounting`) stays, for containers that are stopped.
- **F007 (High), settings Compose reads differently.** `plainenv` replaces `nocompose`.
  - Every line of the settings must be blank, a full-line comment, or
    `NAME=value` with a value of `[A-Za-z0-9@:/._+-]` only, checked bytewise
    (`LC_ALL=C`). In that form a line means to Compose what it means to the check.
  - Of those names, `COMPOSE_` and `DOCKER_` ones are refused but
    `COMPOSE_PROJECT_NAME=nekomaru`.
  - Every `up` passes `--remove-orphans=false`.
  - `update` checks the backed-up settings and the new ones; `back` checks the saved
    ones.
- **F004, readiness on the way back.** With the database running, `back` waits for it
  (`dbready`) before its schema check. The text now tells a different revision (plan a
  restore) from a revision that could not be read, or a database that never became
  ready (read its log, stop it if needed, run `back` again).
- **F006, DNS names.** `onlynames` compares names and aliases without case.
- TASKS no longer ends in an extra blank line.
- **Checks:** the rehearsal as before, run as root in the sandbox engine's user
  namespace (`podman unshare`) so `servers` reads every process: 79 checks passed.
  The new ones:
  - `servers` finds a foreign container's process whose working directory is the
    cluster's, reached through a bind of the instance directory (a parent) or of
    `19/docker` itself (a subdirectory). With either, `update` and `back` refuse with
    nothing changed; so does `back` with no containers left.
  - `plainenv` refuses each of these added to `.env`:
    - `COMPOSE_PROFILES=closed`, with and without `export`, behind a UTF-8 byte order
      mark, or behind a nonbreaking space;
    - `COMPOSE_REMOVE_ORPHANS=true`, and the same after `A="x"` on one line;
    - `DOCKER_HOST`;
    - a quoted value;
    - a line ending in CR.

    It accepts the stock settings.
  - `onlynames` refuses the server named `SQL`.
  - A container of the project that no service owns survives the update (orphan
    removal off).
  - Every earlier check passes as before: the gates, the update to the new names, the
    way back from the updated state and from each interruption point, after a failed
    update, and a second update.

### Review round 3 corrections and the maintainer's decision — 2026-12-14

- **F001 (Critical), what the scan cannot see.** The maintainer decided that only the
  instance's database container runs a server on its files is a rule the host keeps
  ([OPS-004, amendment](DECISIONS.md#ops-004-exclusive-database)). The host already
  depends on it at every reboot, when Docker restarts the database unchecked. The
  update's checks for another server stay as they are, a best effort that refuses what
  it sees, and are not hardened further. DEPLOYMENT's known limits say what they do
  not see: a process they cannot read, or a server started after they looked.
- **F007 (High), a NUL byte.**
  - `plainenv` refuses a file it cannot read, and any byte outside printable ASCII,
    tab and line end (counted with `tr`). Its greps read text (`grep -a`).
  - `update` runs `plainenv` on the backed-up settings, and on the new ones, before its
    other checks of them, whose greps also read text.
- **Checks:**
  - `plainenv`, as written: it refuses a NUL in a comment followed by
    `COMPOSE_PROFILES=closed`, a NUL in a comment followed by `BASE_URL` naming the
    server image, a missing file, a control byte in a value, and a file of one NUL. It
    accepts the stock settings.
  - **Rehearsal** as in round 2, as root in the sandbox engine's user namespace:
    83 checks passed. Added: `update` refuses, with nothing changed, backed-up
    settings with a NUL in a comment hiding `COMPOSE_PROFILES`, or hiding a line that
    names an image variable.
