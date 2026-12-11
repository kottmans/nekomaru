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

---

<a id="t-034"></a>

## T-034 — Write a post's replaced files only once the change commits

**Status:** Ready (defined 2026-12-11); to be done before the Phase 5 deployment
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

### Acceptance criteria

- An edit rolled back after its flush, at any point up to the commit, leaves the post's
  content and thumbnail files byte-for-byte as they were.
- A committed edit serves the new files, including when the type changes.
- Savepoints behave as in T-010: only the outermost commit makes the change.
- Tests with real commits cover rollback, a savepoint closed or rolled back, and a
  committed change; the previous code fails them.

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

Tests: `tests/func/test_sources_gelbooru_zerochan.py`, renamed
`tests/func/test_sources_zerochan.py` when T-033 removed the Gelbooru tests. In the
development instance an unconfigured Zerochan link is refused with that error.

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

**Status:** Ready for review (built 2026-12-11)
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

### Implementation record — 2026-12-11

The rule was decided under the maintainer's delegation as [ARC-002](DECISIONS.md#arc-002)
and is described in [ARCHITECTURE](ARCHITECTURE.md#arch-implied-tags).

**Server.** `posts.update_post_tags` now adds every tag implied by a named tag the post
did not have before the request. `tags.get_implied_tags` follows implications breadth
first and visits each tag once, so a cycle ends.
- Tags the post already had bring no implications, so an implied tag removed earlier
  stays removed.
- Removing a tag never removes what it implied.
- Post creation, post edits, URL import and the extension's uploads all use this
  function, so one change covers every path.

**Web client.** The tag input still adds implied tags as the user types. One difference
showed in the development instance. A user adds a tag, removes one of its implied tags
in the same edit, and saves. The server keeps the implied tag, but the edit page went on
showing the list without it. The edit page now redraws its tag list from the stored tags
after a save or a merge (`TagInputControl.refresh`). That edge case is the only
difference from before (ARC-002), and removing the tag in a later edit sticks.

**Unchanged, as stated in ARC-002:**
- tag merges (shown by a test);
- changes to a tag's implications, which do not touch posts;
- bulk tagging, which already sends implied tags;
- the tag-import report, which covers the submitted tags only.

**Tests.**
- `tests/func/test_post_tag_implications.py` (10):
  - implications of implications, and a cycle;
  - no duplicates, including through an alias;
  - new tags bring none;
  - only added tags bring implications;
  - removal keeps implied tags;
  - a tag added again brings them again;
  - traversal through a tag already present;
  - breadth-first order;
  - tag merges unchanged.
- `tests/api/test_post_tag_implications.py` (7), through the real create and edit
  paths:
  - post creation and a post edit;
  - URL import with tag import;
  - the extension's request fields;
  - the web client's request with implied tags already listed;
  - no `tags:create` needed;
  - the post snapshot.
- **Negative controls:**
  - with the previous `update_post_tags`, 12 of the 17 fail; the 5 that pass check
    unchanged behaviour;
  - applying the implications of every submitted tag fails the two tests of that rule.
- Server suite: 1735 passed, 10 skipped, 1 xfailed, both against PostgreSQL 19 and the
  image's own PostgreSQL.
- Client: prettier and eslint pass on the changed lines.
  `post_edit_sidebar_control.js` already failed prettier at the baseline on one other
  line, which was left alone.

**Development instance** (checked on 2026-12-11):
- **API:**
  - test tags in a chain, character implies copyright implies franchise;
  - an upload with the extension's fields got all three;
  - an edit that removed the implied tags kept them removed;
  - adding another tag brought none back;
  - a client-style full list was stored once.
- **Edit page, in headless Chrome:**
  - adding the character tag listed copyright and franchise;
  - the save stored exactly that list, and the page showed it;
  - removing franchise before saving: the server kept it, and the page then showed it.
- The test posts and tags were deleted.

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

**Status:** Ready for review (built 2026-12-10)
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

### Implementation record — 2026-12-10

**Konachan's terms and API rules, read on 2026-12-10:**
- **Terms of service** (`konachan.com/static/terms_of_service`, and the wiki page of the
  same name): they cover accounts, uploads, prohibited content and copyright notices.
  They say nothing about automated retrieval or API use.
- **API help** (`/help/api`, Moebooru 1.13.0+update.3): the API exists "to make scripting
  easy". It documents logging in for actions that change data, which reading does not
  need. It states no rate limit.
- **robots.txt** (the same on both hosts): only Cloudflare's content-signal preamble. It
  sets no signal and has no rules.
- **Hosts:** `konachan.net` is Konachan's safe mode. Its API answered an empty list for
  an explicit post that `konachan.com` returned, and for a search of posts rated
  questionable. `www.konachan.com` and `www.konachan.net` serve the same sites.

Nothing forbids the resolver, so the task went ahead.

**Shared Moebooru code.** yande.re's resolver moved to `func/sources/moebooru.py`, which
takes the site's name and a map of accepted hosts to API origins. `yandere.py` and the
new `konachan.py` are thin wrappers over it. yande.re's behaviour and tests are
unchanged.

**Konachan** (`func/sources/konachan.py`):
- **Hosts:** `konachan.com` and `konachan.net`, each also with `www.`, on `/post/show/<id>`
  with at most one title segment, as for yande.re.
- **Where it asks:** each link is asked at its own site, `konachan.com` or
  `konachan.net`, with `filter=1`. The `www.` hosts are asked at the bare host. The page
  kept as the post's source is that site's `/post/show/<id>`.
  - A `konachan.net` link to a post not rated safe is therefore "Konachan post N was not
    found or is not visible to this instance.", as it is on that site.
- **Rate limit:** both hosts share the limiter key `konachan`, at a 1 s interval as for
  yande.re, with the shared cooldown on HTTP 429 or 503.
- **Checksum and tags:** `md5` is checked. Tag types pass through by name, as for
  yande.re. A sample of 100 recent posts had general, artist, copyright, character,
  style and circle. A type without a category of that name goes to the default category,
  unless `url_import.type_categories` maps it.

**Test fixtures.** The fake web's TLS certificate had to name the Konachan hosts, and its
CA key had been discarded. A new throwaway CA reissued all three test certificates, with
its key discarded again. The booru certificate drops the retired Gelbooru hosts.

**Tests** (`tests/func/test_sources_konachan.py`):
- post URLs on all four hosts, with their origins and pages;
- look-alikes, other routes, ports and a media URL not recognized;
- invalid IDs refused before any request;
- an import with typed tags, the API and media on the link's host, and the page as
  Referer;
- `konachan.net` links asked at `konachan.net`;
- an empty answer is "not visible", and `filter=1` is sent;
- deleted, restricted, mismatched, 401, 403, 404 and 500 answers;
- malformed, oversized and redirected answers;
- checksum mismatch, and a malformed checksum ignored;
- a 429 cooling down both hosts, and the shared limiter key;
- `importSites` lists `konachan`.

Server suite: 1718 passed, 10 skipped, 1 xfailed, both against PostgreSQL 19 and the
image's own PostgreSQL.

**Development instance** (checked on 2026-12-10, through the API):
- **Previews:** `konachan.com`, `konachan.net` and `www.konachan.com` post 1 each showed
  its 8 tags with their types. Artist, character and copyright tags were planned for
  those categories, and general tags for the default.
- **Upload:** `konachan.net` post 1 uploaded as a 1280 × 1024 image of 364,870 bytes.
  Its MD5 matched Konachan's, and its tags went to those categories.
- **Duplicate:** the same post through `konachan.com` was refused with "Post already
  uploaded". The test post was then deleted.
- **Safe mode:** `konachan.net` post 411685, rated explicit, was refused as "not found or
  not visible".
- **Upload page:** in headless Chrome, the preview showed "Importing Konachan post 1",
  with its tags grouped under Artist, Copyright, Character and General.
- **yande.re,** through the shared code: a post preview still showed its typed tags.

**Records.** ARCHITECTURE §6a and DATA_SOURCES list Konachan. ARCHITECTURE also no longer
says Zerochan's `hash` waits on T-016, which confirmed it as the file's MD5.

<a id="t-032"></a>

T-032 was cancelled before it started: [its record](COMPLETED_TASKS.md#t-032).

<a id="t-033"></a>

## T-033 — Refuse unsupported page links clearly and retire the Gelbooru resolver

**Status:** Ready for review (built 2026-12-10)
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

### Implementation record — 2026-12-10

**Extension-only sites.** `sources.EXTENSION_ONLY` lists `gelbooru.com`,
`www.gelbooru.com`, `pixiv.net` and `www.pixiv.net`. `sources.recognize` refuses those
hosts before any resolver runs, so neither the preview nor an upload makes a request.
The message (`ExtensionOnlySiteError`) is: "This instance does not import Gelbooru page
links, because Gelbooru's terms forbid automated retrieval. Import the post with the
Nekomaru Importer browser extension while viewing its page, or upload the file."
- Hosts are compared exactly, after the guarded fetch's URL rules lowercase them.
- Media hosts such as `img3.gelbooru.com` and `i.pximg.net` are not listed, so a direct
  media link behaves as before (REQ-022).

**Pages no site resolves.** `net.download` now checks what it fetched. A result with no
media signature and either an HTML content type or a body starting `<!doctype html` or
`<html` is refused with `UnsupportedPageError`:
- "Page links from example.com cannot be imported. Paste the link of the image itself,
  upload the file, or use the Nekomaru Importer browser extension while viewing the
  page."
- On a supported site's host, such as a yande.re tag search, the first sentence is
  instead "This yande.re link is not a post page the instance can import."
- When yt-dlp ran and could not extract, the same message replaces its error. When
  yt-dlp is unavailable, that is still what is reported. Content that is not a page and
  not media keeps today's error.

**Gelbooru retired.** Removed: `func/sources/gelbooru.py`, the `url_import.sites.gelbooru`
keys in `config.yaml.dist`, its fake-web hosts, and its tests. The Zerochan tests from the
shared file moved to `tests/func/test_sources_zerochan.py`. T-015 moved to COMPLETED_TASKS
as cancelled. The resolver interface's `types_complete` flag, and the upload page's
"types incomplete" note, are now unused. They are kept for later resolvers.

**Records.** ARCHITECTURE §6a and DATA_SOURCES describe the refusals and drop Gelbooru.
DATA_SOURCES had also kept two older errors, now corrected. It still described Safebooru
links as asked "at the submitted origin" (T-030 changed that). It still called Zerochan
"not yet verified end to end", which T-016's end-to-end import had settled.

**Tests.**
- `tests/func/test_unsupported_links.py`:
  - both sites and both host forms, with and without the post route, refused before
    any request;
  - look-alike hosts and media hosts not refused;
  - the page message by content type and by body;
  - the supported-site wording;
  - media labelled `text/html` still accepted;
  - unknown non-page content unchanged;
  - yt-dlp's extraction failure on a page;
  - yt-dlp unavailable.
- `tests/api/test_import_preview.py`: an extension-only link refused by the preview.
- `tests/func/test_net_download.py`: the yt-dlp fallback test now expects the page
  message.
- Server suite: 1671 passed, 10 skipped, 1 xfailed, both against PostgreSQL 19 and the
  image's own PostgreSQL.

**Development instance** (rebuilt from this tree; checked on 2026-12-10):
- **API:** Gelbooru and Pixiv post links are refused by the preview and by an upload,
  with the message above. `https://example.com/` and a yande.re tag search are refused
  with the page message, both for the regular user and for the administrator. The
  administrator's upload ran yt-dlp first.
- **Upload page:** in headless Chrome, the Gelbooru message appears on the link's row as
  soon as the link is added, and again on submit. The `example.com` message appears on
  upload.
- **Smoke test:** 15 passed, including a direct media URL upload.

### Review round 1 corrections — 2026-12-11

[T-033-F001](reviews/T-033.md#t-033-f001), the extension-only check covered neither every
spelling of a host nor every destination. Two changes:
- **Spellings:** the policy compares the host without a trailing root dot
  (`sources.extension_only_site`). Case, ports, user information and IDNA were already
  handled by the guarded parser.
- **Destinations:** the check is enforced where requests leave, not only on the link.
  - `fetch.fetch` takes `check_destination`, called with the URL and with each redirect
    target before it is requested.
  - A link import passes `sources.refuse_extension_only` for the URL yt-dlp prints, for
    the plain fetch of the link, for a site's API requests and for its media fetch. The
    media fetch lets the refusal through instead of turning it into a media error.
  - The yt-dlp sandbox proxy refuses these hosts for CONNECT and plain http.
  - Thumbnails and avatars (`resolve_posts` false) keep the rules of any other download,
    as REQ-022 asks.

[T-033-F002](reviews/T-033.md#t-033-f002) (Low) concerns a link in the T-015 review
record, which the reviewer owns, so it is not edited here. The file it pointed to is at
`server/szurubooru/func/sources/gelbooru.py` in `b977a55f`, the last commit before T-033.

**Tests.**
- `tests/func/test_unsupported_links.py`:
  - five more spellings refused before any request: root dot, upper case with root dot,
    explicit port, another port, full-width letters;
  - a redirect to `www.pixiv.net` or `gelbooru.com.` is not followed, the extension-only
    hosts being made reachable in the fake web so that only the policy can stop it;
  - a URL yt-dlp prints on such a host is not fetched;
  - a resolver's media fetch passes the refusal on;
  - a thumbnail is still fetched through such a redirect.
- `tests/func/test_video_downloader.py`: the proxy refuses five such requests, CONNECT and
  plain http, with the hosts reachable.
- **Mutation check:** against the previous `fetch.py`, `net.py`, `video_downloader.py`
  and `sources/__init__.py`, 11 of the new tests fail.
- **Results:** the server suite on PostgreSQL 19.0 and on the image's own PostgreSQL, both
  1767 passed, 10 skipped, 1 xfailed. black, isort and flake8 pass on the changed files.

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
