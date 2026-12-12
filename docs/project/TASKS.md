# TASKS.md — Nekomaru

**Purpose:** Unfinished work: ready, active, blocked or in review.
**Owner:** Planner (definitions); Implementer and Researcher (status of their own tasks)
**Last updated:** 2026-12-11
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

## T-034 — Write a post's replaced files only once the change commits

**Status:** In Review (built 2026-12-11; corrected after review rounds 1 to 6)
**Owner:** Implementer
**Phase:** 1 (found during T-010's review; not a Phase 1 deliverable)
**Depends on:** T-010
**Relevant context:** inherited from upstream; [T-010 review round 2](reviews/T-010.md#round-2)
("Adjacent inherited data-integrity limit")
**Risk:** High — post media

### Problem

`after_update` (`func/posts.py`, `_sync_post_content`) writes a post's new content and
regenerates its thumbnail when the change is flushed, before the transaction commits.
The post's paths depend on its ID, the server secret and the file type. If a later
step rejects the edit and the transaction rolls back, the database keeps the old checksum
and type. When the new file has the same type, the old file is already overwritten at
the same path. The reviewer reproduced it through the post edit handler. It does not
depend on `delete_source_files`.

### Scope

Write replaced content, custom thumbnails and regenerated thumbnails so that a rollback
leaves the stored files as they were, using the same per-transaction approach as T-010's
deletions. Whether a new post's files also wait is decided in the task: within one
database a rolled-back insert's ID is not given out again, so its file is only unused
space.

It also clears any deletion entry still waiting when the outermost transaction ends,
which T-010's round 3 found after a savepoint closed out of order.

### Acceptance criteria

- An edit rolled back after its flush, at any point up to the commit, leaves the post's
  content and thumbnail files byte-for-byte as they were.
- A committed edit serves the new files, including when the type changes.
- Savepoints behave as in T-010: only the outermost commit makes the change.
- Tests with real commits cover rollback, a savepoint closed or rolled back, and a
  committed change; the previous code fails them.

### Implementation record — 2026-12-11

- **One queue of file changes.** T-010's queue of deletions becomes a queue of changes kept
  with the transaction that made them: `("delete", path)` or `("replace", staged, path)`.
  The rules are T-010's: a released savepoint hands its changes to the transaction it was
  begun in, only the outermost commit applies them, and any other end drops the
  transaction's own. Dropping a replacement removes its staged file.
- **Edits are staged.** `_sync_post_content(post, replace)` runs from `after_update` with
  `replace=True`: the new content, a new custom thumbnail and the generated thumbnail are
  written to `temporary-uploads/replace-<random>.dat` (not served, on the media volume,
  purged after an hour like old uploads), and removing a custom thumbnail is queued. The
  commit moves each staged file over the post's file with `files.replace` (`os.replace`).
  A failed move after the commit is logged.
- **The generated thumbnail** is made from the files as they will be: the custom thumbnail
  or the content just given, or else what an earlier flush of the same transaction
  staged, or else the stored file (`_pending_content`). `generate_post_thumbnail`, which
  `szuru-admin --regenerate-thumbnails` uses outside any transaction, still writes at once.
- **New posts** (`after_insert`, `replace=False`) are written at once, as before: their ID
  is never given out again, so a rollback leaves only unused files. In the server, whose
  sessions do not autoflush, a new post is inserted with its content, so its files are
  written then. A post inserted before its content is given, as in tests that autoflush,
  gets its files at the commit.
- **Transaction ends identified robustly.** Writing the tests showed that the test suite's
  savepoint listener begins a savepoint while the outermost transaction commits, so the
  current savepoint at `after_commit` was not the transaction committing, and the one it
  leaves behind was still named as the session's savepoint. Now `after_commit` only notes
  the commit, and `after_transaction_end`, which names the transaction ending, applies,
  hands on or drops its changes. A savepoint counts as current only if it belongs to the
  current outermost transaction.
- **Tests.**
  - `tests/func/test_post_file_replacement.py` (10), with real commits in a schema of its
    own:
    - an edit rolled back after its flush leaves every file byte for byte, staged files
      removed;
    - an edit through the post edit handler, rejected by a later step (an invalid safety
      after the tags step's flush), keeps the files and the checksum;
    - a committed edit replaces content and thumbnail, also of another type;
    - an edit in a savepoint closed or rolled back keeps the files; one in a released
      savepoint waits for the outer commit;
    - the generated thumbnail follows content staged by an earlier flush;
    - a removed custom thumbnail comes back with a rollback;
    - a new post has its files once flushed;
    - a move that fails after the commit is logged.
  - `tests/func/test_posts.py`: 21 tests that checked an existing post's files right
    after a flush now commit first, as the API handlers do.
  - **Mutation check:** the previous `posts.py` fails 9 of the 10 (the new post's case
    behaves as before). Edits written at flush fail 6; staged files not removed fail 3;
    the thumbnail made from the stored files only fails 1.
- **Results:** the server suite on PostgreSQL 19.0 and on the image's own PostgreSQL, both 1794
  passed, 10 skipped, 1 xfailed; no test database was left on PostgreSQL 19. black,
  isort and flake8 pass on the changed files. In the development instance, rebuilt
  (smoke 15 of 15), an edit through the API whose safety was invalid, after the tags
  step's flush, answered 400 and left the post's file, thumbnail and checksum as they
  were; an accepted edit replaced the file and the thumbnail. No staged file was left.


### Review round 1 corrections — 2026-12-11

[Review round 1](reviews/T-034.md#round-1) found that publishing the files after the
commit was not safe:
- **[T-034-F001](reviews/T-034.md#t-034-f001) (Critical):** the row lock was released
  before the files moved, so a second edit could read the first one's commit, commit and
  publish, and the first's late publication then overwrote the newer file;
- **[T-034-F002](reviews/T-034.md#t-034-f002) (Critical):** a move that failed after the
  commit left a committed row without its media, with no durable record to recover from,
  and the upload purge could remove a staged file before its transaction committed;
- **[T-034-F003](reviews/T-034.md#t-034-f003):** `_pending_content` searched every queued
  change, including those of a savepoint abandoned when a savepoint around it closed.

The mechanism moves to `func/post_files.py`, shared by deletions (T-010) and edits:
- **Publication before the commit.** The engine's `commit` event, just before the
  database commits the outermost transaction and while its row locks still hold, writes
  and syncs a journal of the steps with the transaction's ID (`txid_current()`, taken at
  the first queued change), keeps each replaced file as a hard-linked backup (the old
  file stays served until renamed over), renames each staged file into place and each
  deleted file to a backup, and syncs the directories. A second edit of the same post
  waits for the row, so it reads and publishes only after these files are in place. A
  failed step raises, which stops the commit, and the steps before it are undone.
- **After the end:** a commit removes the backups and the journal; a rollback puts the
  backups back (a backup still linked to its target is only removed, since renaming one
  link over another does nothing).
- **Recovery.** `post_files.recover()` runs in `create_app` before any request: each
  journal is settled by `txid_status`. A committed one is completed (a staged file still
  there is moved, a deleted file still there removed) and its backups dropped; an aborted
  one is undone; one whose status is unknown is left with its files and logged. Every
  other file in `post-changes/` is removed.
- **Storage.** Staged files, backups and journals are in `post-changes/`, which the
  upload purge does not scan; `client/nginx.conf.docker` answers 404 for it.
- **Current transaction only (F003).** Pending content is read only from the current
  savepoint, the savepoints around it and the root. When the outermost transaction ends,
  changes left with an abandoned savepoint are dropped and their staged files removed.
- A session joined to its caller's transaction, as in the test suite, has no database
  commit of its own and publishes when it commits.

**Tests** (`tests/func/test_post_file_replacement.py`, 8 more):
- a failed second move stops the commit and leaves every file and the row as they were;
- two edits of the same post, the first paused in its publication: the second is
  refused once it gets the row, and the file on disk matches the row;
- an abandoned savepoint gives no bytes to a later generated thumbnail;
- recovery undoes an aborted transaction's files, keeps a committed one's, finishes a
  committed step left undone, and leaves an undecidable journal with its files while
  removing a stray file;
- the upload purge leaves `post-changes/` alone.
The earlier test of a failed move after the commit is replaced by the first.

- **Mutation check:** each fails at least one test:
  - publishing after the commit, as round 1 did, fails the race and the failed move (2);
  - renaming a linked backup over its target fails the failed move (1);
  - pending content from every queued change fails the abandoned savepoint (1), and so
    does keeping abandoned changes (1);
  - recovery with committed and aborted swapped fails 3.
- **Results:** the server suite on PostgreSQL 19.0 and on the image's own PostgreSQL, both 1814
  passed, 10 skipped, 1 xfailed; no test database was left on PostgreSQL 19. black,
  isort and flake8 pass on the changed files. The development instance, rebuilt with the
  nginx rule, passed smoke 15 of 15; through the API, an edit refused after the tags
  step's flush left the post's file, thumbnail and checksum as they were, an accepted
  edit replaced both, `post-changes/` was empty afterwards, and a file placed there was
  answered 404. The start's recovery ran without error.


### Review round 2 corrections — 2026-12-11

[Review round 2](reviews/T-034.md#round-2) resolved F001 for successful commits and F003,
and found that publishing on fixed names still could not be made safe:
- **[T-034-F004](reviews/T-034.md#t-034-f004) (Critical):** the new file was on the served
  path before PostgreSQL committed, so nginx could serve bytes of an edit that was then
  refused;
- **[T-034-F002](reviews/T-034.md#t-034-f002) (Critical), still open:** a commit whose
  acknowledgment was lost restored the old files under a committed row; a partial backup
  copy was restored as if complete; a recovery interrupted after restoring could delete
  the restored file on its next run; staged data and copies were not synced.

A fixed name cannot change together with a row. Each change of an existing post's files
now gets names of its own instead ([ARC-003](DECISIONS.md#arc-003)), and the
publication, backups, journal and recovery of round 1 are removed:
- `post.file_token` (migration `9c3f6a1e2d47`) holds a random 128-bit token; the post's
  file names gain `_<token>` after the hash once its files change. `_new_file_version`,
  called by `update_post_content` and `update_post_thumbnail` for a post that has a row,
  records the current names and sets a new token.
- At the flush, `_sync_post_content` writes the new version with `post_files.write_new`
  (created only where no file has the name, synced, directory synced), links an
  unchanged content or custom thumbnail with `post_files.carry`, and generates the
  thumbnail from the new files. Each new file is queued for deletion unless the change
  commits, each replaced one for deletion after it commits.
- `post_files` keeps only the two kinds of deletion with each transaction, under T-010's
  savepoint rules; changes of a savepoint left without an end are treated as not
  committed when the outermost transaction ends.
- Nothing names the new files before the commit, and nothing is renamed or overwritten.
  A lost commit acknowledgment now leaves the new files and the old ones; whichever the
  row names is served, and the other takes space only.
- `ops/secret-rotation.py` and `szuru-admin --reset-filenames` keep a name's token when
  they rename its hash; the rotation tool's `inventory` shows only whether a name has
  one. `client/nginx.conf.docker` loses the round-1 rule, and `create_app` the recovery.
- **Tests:**
  - `tests/func/test_post_file_replacement.py`, rewritten (15):
    - a rolled-back edit and one rejected through the edit handler leave every file;
    - a reader of the committed row gets the committed files while an edit is flushed;
    - a committed edit gets new names, carries the custom thumbnail and deletes the old
      files; a thumbnail-only change carries the content;
    - two changes in one transaction leave only the last;
    - savepoints closed, rolled back, released or abandoned;
    - two concurrent edits of one post;
    - a failed write leaves nothing new; an old file that cannot be deleted is logged;
    - a new post keeps the name without a token; a new version never writes over a file.
  - `tests/func/test_posts.py`: tests that named an edited post's files by a fixed name
    now ask the post for them.
  - `ops/test_secret_rotation.py`: a versioned name keeps its token through a rotation;
    the round-2 tool fails it.
- **Mutation check:** writing edits in place fails 12; no new token 12; new files kept
  after a rollback 6; old files kept after a commit 6; abandoned savepoints kept 1;
  overwriting instead of creating 1; the custom thumbnail not carried 1.
- **Results:** the server suite on PostgreSQL 19.0 and on the image's own PostgreSQL, both 1814
  passed, 10 skipped, 1 xfailed; no test database was left on PostgreSQL 19. The
  operations tool's tests passed (24). black, isort and flake8 pass on the changed files.
  The development instance, rebuilt, applied migration `9c3f6a1e2d47` and passed smoke
  15 of 15; through the API, an edit refused after the tags step's flush left the
  post's files and checksum as they were, and an accepted edit got new content and
  thumbnail addresses with the new bytes, while both old addresses answered 404.


### Review round 3 corrections — 2026-12-11

[Review round 3](reviews/T-034.md#round-3) resolved F004 and kept F001 resolved, and found
two remaining faults:
- **[T-034-F002](reviews/T-034.md#t-034-f002) (Critical):** when PostgreSQL committed but
  its answer was lost, the session rolled back and the cleanup deleted the new files the
  committed row named. A new directory's entry in its parent was not synced either.
- **[T-034-F003](reviews/T-034.md#t-034-f003) (Critical, reopened):** closing a savepoint
  does not restore the post objects it changed, so the same object, edited again before
  the outermost transaction ended, carried the abandoned version's content under a new
  token while the row kept the original checksum.

Now:
- Each queued deletion records its post, the post's ID (taken at once) and the version it
  concerns: the new file token, or none for the post's deletion.
- **Uncertain outcomes.** When the outermost transaction ends without a commit the session
  saw, `_settle` reads each changed post's row again (on a new connection, or on the
  caller's for a joined session) and deletes only what the committed version no longer
  names: the old files when the row has the new token (or, for a deletion, no row), the
  new ones otherwise. If the rows cannot be read, nothing is deleted and both versions
  stay, logged.
- **Savepoints.** A savepoint that ends without being released also takes the changes of
  savepoints begun inside it, which get no end of their own then, deletes their new files
  and expires the posts they changed, so that the same object is read again as the
  database has it.
- **Durability.** Directories a write creates are synced in their parents, and a write or
  link that fails after creating its file removes it.
- **Tests** (4 more): the same post object edited again after a savepoint around an
  abandoned one closed, without an expire; a commit whose answer is lost; the same with
  the rows unreadable, which keeps both versions; a sync that fails after the file was
  created. The round-2 code fails all four.
- **Mutation check:** treating an unheard commit as a rollback fails 2; not taking the
  inner savepoints' changes 1; not expiring the posts 1; deleting when the rows cannot be
  read 1; keeping a file whose sync failed 1.
- **Results:** the server suite on PostgreSQL 19.0 and on the image's own PostgreSQL, both
  1818 passed, 10 skipped, 1 xfailed; no test database was left on PostgreSQL 19. black,
  isort and flake8 pass on the changed files. The development instance, rebuilt, passed
  smoke 15 of 15 and the live edit check again (a refused edit kept the files and
  checksum; an accepted one got new addresses, the old ones answering 404).

### Review round 4 corrections — 2026-12-11

[Review round 4](reviews/T-034.md#round-4) found two remaining faults, both Critical:
- **[T-034-F002](reviews/T-034.md#t-034-f002):** a session joined to a transaction its
  caller owns deleted the old files at its own commit, which commits nothing yet; the
  caller then rolled back and the row named missing files. Reading the row again after an
  unheard commit could also show the old row while the commit was still under way, so the
  new files went and the commit then landed.
- **[T-034-F003](reviews/T-034.md#t-034-f003):** a change not flushed yet waits on the
  post object itself. Closing its savepoint left it there, and a later edit of the same
  post committed the abandoned custom thumbnail.

Now:
- **Only a commit the database answered is certain.** The replaced and deleted files go at
  once only when a session bound to the engine sees its own commit, which is how the
  server's request sessions work. A session bound to a connection may have joined its
  caller's transaction, and its commit then releases a savepoint at most.
- **The database's record decides the rest.** The first change of a transaction notes the
  database transaction's ID (`pg_current_xact_id()`), before any of its files is written.
  In any other end of the outermost transaction (a rollback, a lost answer, a joined
  session's commit), `pg_xact_status` read on a connection of its own decides: committed,
  the replaced and deleted files go; aborted, the new ones; in progress or not known, both
  versions stay, logged. The row is no longer read again.
- **Pending changes.** Taking a new version registers the post with the savepoint or
  transaction it is made in. A savepoint that ends without being released, or a
  transaction that rolls back, forgets the post's pending content, thumbnail and replaced
  names, and a savepoint's end also expires the post, so that its token is read again.
- **PostgreSQL 13 or later** is needed for these functions. Production moves from 11 to 19
  before the new images start ([T-010's deployment plan](#t-010), steps 2 and 3).
- **Tests** (10 more, counting parameters): a commit still under way when its answer is
  lost; an edit through a joined session, in both join modes, with the caller rolling back
  or committing; a post's deletion through a joined session; a custom thumbnail abandoned
  before its flush by closing or rolling back its savepoint, or by rolling back the
  transaction, then a content edit. The round-3 code fails all 10: a commit still under
  way left the committed row naming missing content, and a joined session's rollback left
  the post's original files deleted.
- **Mutation check:** treating a joined session's commit as certain fails 6; taking "in
  progress" for "aborted" 5; reading the status on the session's own connection 4;
  keeping a savepoint's pending changes 2; keeping a rolled-back transaction's 1; not
  expiring a post whose pending change was forgotten 1. Noting the transaction's ID only
  when the first deletion is queued, not before writing, fails none: queueing notes it as
  well. The earlier call is a second layer, so that a failed read of the ID stops the edit
  before any file exists.
- **Results:** the server suite on PostgreSQL 19.0 and on the image's own PostgreSQL, both
  1828 passed, 10 skipped, 1 xfailed, with the same warnings as before; no test database
  was left on PostgreSQL 19. black, isort and flake8 pass on the changed files. The
  development instance, rebuilt, passed smoke 15 of 15 and the live edit check, and no
  media file the checks created was left behind.

### Review round 5 corrections — 2026-12-11

[Review round 5](reviews/T-034.md#round-5) found two remaining faults, both Critical:
- **[T-034-F002](reviews/T-034.md#t-034-f002):** a savepoint whose release the database
  carried out, but whose answer the session never received, was taken for rolled back.
  SQLAlchemy sends nothing after a failed release, so the edit stayed in the transaction,
  while its new files were deleted at once, and the commit then named missing files.
- **[T-034-F003](reviews/T-034.md#t-034-f003):** closing the outermost transaction, unlike
  a rollback, leaves the session's objects as they were. Its end forgot a post's pending
  files but left the new token on the post, and the session's next commit stored it.

Now:
- **A savepoint's end counts only as the database answered it.** A listener on
  SQLAlchemy's `after_execute`, which runs only once the database answered, notes each
  `RELEASE SAVEPOINT` and `ROLLBACK TO SAVEPOINT` by name in the connection's info, and
  each `SAVEPOINT` clears the name's earlier answer. `after_begin` ties each savepoint of
  the session to its name. Released, the changes wait with the enclosing transaction;
  rolled back to, the new files go at once, as before.
- **No answer keeps both versions.** After a release or rollback that failed or went
  unanswered, the database may have released the savepoint, rolled it back or still hold
  it. The savepoint's new files then wait with the enclosing transaction and go only if
  it does not commit; the files it replaced are kept, and the case is logged.
- **The session reads the posts again.** Every savepoint end not seen as a release, and
  every end of the outermost transaction other than a commit, forgets the pending changes
  and expires the posts changed, so that a later flush cannot store a version the
  database never kept.
- **Tests** (18 more, counting parameters): a release or a rollback to a savepoint that
  fails before the database gets it, after the database answered but before the driver
  returns, or after the driver returned, with the outermost transaction committing or
  rolling back; an earlier savepoint's answer under the same name; a post's thumbnail
  edit before or after its flush, the outermost transaction closed, then a commit with or
  without another edit; and closing the outermost transaction before a later edit.
  The round-4 code fails 10 of them; 8 commit a row naming content that does not
  exist: a release never sent, answered but lost, or answered but unheard; a rollback
  never sent; and a closed transaction followed by a commit or by another edit. The
  other 2 fail on the new warning and on the new answers' name.
- **Mutation check:** taking an unanswered end for a rollback fails 4; ignoring an
  answered release 1; keeping the replaced files of an unanswered savepoint 5; dropping
  its new files 4; not expiring the posts when the outermost transaction closes 4;
  keeping a name's earlier answer when a savepoint is begun under it again 1. Expiring
  only the posts with pending changes, not those with queued files as well, fails none:
  every edit that queued files stays pending until its transaction ends, and a deleted
  post is not expired. The wider expiry is a second layer.
- **Results:** the server suite on PostgreSQL 19.0 and on the image's own PostgreSQL, both
  1846 passed, 10 skipped, 1 xfailed, with the same warnings as before; no test database
  was left on PostgreSQL 19. black, isort and flake8 pass on the changed files. The
  development instance, rebuilt, passed smoke 15 of 15 and the live edit check; no media
  file the checks created was left behind, and the server logged no warning.

### Review round 6 corrections — 2026-12-11

[Review round 6](reviews/T-034.md#round-6) found F003 resolved and
[T-034-F002](reviews/T-034.md#t-034-f002) still open at the outermost transaction's end.
A savepoint still open when its root closes gets no end of its own, and the root's end
deleted its new files at once. Closing the root of a session joined to its caller's
transaction in `rollback_only` mode sends the database nothing, so the caller's commit
then stored the savepoint's change, naming files that no longer existed.

Now:
- **An open savepoint is settled with its transaction.** At the outermost transaction's
  end, the new files of savepoints that got no end of their own join the transaction's
  own changes, and go only if the transaction does not commit: for a joined session, only
  once `pg_xact_status` records it as aborted. The files they replaced are kept, and the
  case is logged. Their posts are expired as the transaction's own are. The helper that
  deleted them at once is removed.
- **Tests** (5 more, counting parameters): a joined session, in both join modes, closes
  its root over a savepoint holding a flushed content change, and the caller then commits
  or rolls back; every file the committed row names exists. A session bound to the engine
  closing its root the same way leaves every file as it was. The
  round-5 code fails the 4 joined cases: the caller's commit after a `rollback_only` close
  left the row naming missing content; the other 3 fail only on the new warning.
- **Mutation check:** deleting an open savepoint's new files at once again fails 1;
  not deleting them when the transaction rolls back fails 1. Two survive, both
  equivalent: keeping an open savepoint's entries for the replaced files (open savepoints
  are left only when the transaction did not commit, since a commit releases them first,
  and those files go only on a commit), and not expiring its posts (each of its edits is
  also pending, and every pending post is expired).
- **Results:** the server suite on PostgreSQL 19.0 and on the image's own PostgreSQL, both
  1851 passed, 10 skipped, 1 xfailed, with the same warnings as before; no test database
  was left on PostgreSQL 19. black, isort and flake8 pass on the changed files. The
  development instance, rebuilt, passed smoke 15 of 15 and the live edit check; no media
  file the checks created was left behind, and the server logged no warning.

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

## T-037 — Stop serving search results bound to an earlier request's session

**Status:** Ready (defined 2026-12-11); to be done before the Phase 5 deployment
**Owner:** Implementer
**Phase:** 5
**Depends on:** none
**Relevant context:** found while building T-036 (2026-12-11); inherited from upstream;
`search/executor.py`, `middleware/cache_purger.py`
**Risk:** Medium — list and search requests

### Problem

The search executor caches each search's count and result objects, keyed by the search
configuration, the query, the offset and the limit, but not the fields asked for. The
cache is cleared before every request other than GET. So a second identical search, in
another request, gets the objects the first one loaded, whose session has been closed
since. When it serializes something the first did not load, such as a tag's category, the
request fails with HTTP 500 (`DetachedInstanceError`). The development instance logged
it twice on 2026-12-11, for `GET /posts/`, during a run of the extension's Firefox
harness. The objects are also shared between the server's threads.

### Scope

Keep in the cache only what a session does not own, such as the count and the matching
IDs in order, and load the objects in the current request's session. Or drop the cache if
measurement shows it is not worth it.

### Acceptance criteria

- The same search run twice, in two sessions, the first with few fields and the second
  with all, answers both; a test shows it, and fails against the current executor.
- No result object outlives the request whose session loaded it.
