# TASKS.md — Nekomaru

**Purpose:** Unfinished work: ready, active, blocked or in review.
**Owner:** Planner (definitions); Implementer and Researcher (status of their own tasks)
**Last updated:** 2026-12-09
**Update when:** A task is added, starts, is blocked, changes scope, or closes.

Closed tasks move to [COMPLETED_TASKS](COMPLETED_TASKS.md) in the same update that closes
them. Statuses: Proposed · Ready · In Progress · Blocked · In
Review · Complete · Cancelled. Review policy: [TESTING §7](TESTING.md#review-policy).

---

## Phase 0 — Repository and environment setup

<a id="t-005"></a>

## T-005 — Replace upstream CI workflows and enable Actions

**Status:** Ready
**Owner:** Implementer
**Phase:** 0
**Depends on:** T-002
**Relevant context:** ARCHITECTURE §8; DEC-001
**Risk:** Medium — a wrong workflow could publish or leak secrets
**Required checks:** workflow syntax check; one successful run on the fork after enabling

### Scope

Keep the unit-test workflow, updated as needed. Remove the Docker Hub publishing workflow
(image publishing is designed in Phase 5). Enable Actions on the fork only after the
change is pushed with the maintainer's approval.

### Acceptance criteria

- No workflow can push images or use upstream's registry.
- The server test workflow passes on the fork.

---

## Phase 1 — URL import repair (NEKO-002)

<a id="t-006"></a>

## T-006 — Characterize the current URL download path

**Status:** Proposed
**Owner:** Implementer
**Phase:** 1
**Depends on:** T-003
**Relevant context:** REQ-020 to REQ-028; ARCHITECTURE §6; `SECURITY.md`; T-004 review
finding F003: record what each of the six fetching handlers keeps, including custom
thumbnails that stay stored when processing fails

### Scope

In the development instance, exercise the existing path end to end: a direct image URL, a
URL handled by yt-dlp, the Danbooru post URL from the brief, a redirect, an oversized file
and an unreachable host, for a user with and without `uploads:use_downloader`. Record what
each produces. Add offline tests that pin the current behavior where the redesign must
preserve it.

### Acceptance criteria

- The behavior of each case is recorded with the exact error returned.
- Offline characterization tests run in the server suite without internet access.

---

<a id="t-007"></a>

## T-007 — Design the source-aware resolver and fetch protections

**Status:** Proposed
**Owner:** Planner
**Phase:** 1
**Depends on:** T-006
**Relevant context:** REQ-020 to REQ-028; ARCHITECTURE §6, §10; upstream issue #674
(a `Referer` equal to the URL makes some hosts answer with HTML)

### Scope

Propose where the resolver sits, how Danbooru URLs are recognized and resolved, how every
outbound fetch validates scheme, resolved address, redirects, time and size, how yt-dlp is
invoked safely, and how errors reach the user. Record the alternatives and, after the
maintainer's decision, an `ARC-` or `SEC-` decision entry.

### Acceptance criteria

- The maintainer has approved the design before implementation starts.

---

<a id="t-008"></a>

## T-008 — Implement fetch protections for server-side downloads

**Status:** Proposed
**Owner:** Implementer
**Phase:** 1
**Depends on:** T-007
**Relevant context:** REQ-026 to REQ-028; upstream issue #792, including reading fetched
content back through `POST /api/uploads` (`SECURITY.md`)

### Acceptance criteria

To be finalized from the approved design. At minimum, offline tests prove refusal of each
forbidden scheme and destination class for IPv4 and IPv6, after DNS resolution and on
redirect, and prove time and size limits.

---

<a id="t-009"></a>

## T-009 — Implement the Danbooru resolver

**Status:** Proposed
**Owner:** Implementer
**Phase:** 1
**Depends on:** T-008
**Relevant context:** REQ-020 to REQ-025

### Acceptance criteria

To be finalized from the approved design. At minimum, offline tests cover recognized and
rejected URLs, API errors, missing or restricted files, and an end-to-end import verified
in the development instance, with duplicate detection unchanged.

---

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

<a id="t-011"></a>

## T-011 — Make negated source filters include posts without a source

**Status:** Ready
**Owner:** Implementer
**Phase:** 1 (carried in from the upstream triage; not a Phase 1 deliverable)
**Depends on:** Phase 0 complete
**Relevant context:** upstream #486, the source case of #619 and PR #627; triage proposal
P-2 in [UPSTREAM](../UPSTREAM.md#proposed-tasks)
**Risk:** Low — search results change only for negated string filters on columns that can
be empty

### Scope

Adopt PR #627, which makes a negated string filter also match rows where the column is
NULL, and add the regression test it lacks. The named-uploader case in #619 is a separate
defect and out of scope.

### Acceptance criteria

- `-source:*` returns posts without a source, and `-source:x` returns every post whose
  source does not match, including posts without one; positive filters are unchanged.
- Server tests cover both cases.
- Every other filter built on `create_str_filter` is checked for changed results, and the
  changes are recorded.



---

## Operations

<a id="t-013"></a>

## T-013 — Rehearse and document rotating the server secret

**Status:** In Review
**Owner:** Implementer; the maintainer performs every production step
**Phase:** 5 (operations), brought forward under the maintainer's delegation of
2026-12-09
**Depends on:** T-003 (development instance)
**Relevant context:** `SECURITY.md` (media names, password hashes and reset tokens derive
from the secret); PR #580; [configuration checks](../UPSTREAM.md#configuration-checks)
**Risk:** Medium — the procedure renames every media file and invalidates every password

### Scope

Provide a rotation tool (`ops/secret-rotation.py`) with tests that plans every rename,
refuses on conflicts, moves files without ever replacing one and verifies the result
against the database, because `szuru-admin --reset-filenames` can overwrite files.
Rehearse the rotation and its rollback in the development instance with the API stopped
and the instance closed, record the procedure in `docs/OPERATIONS.md`, and correct
`SECURITY.md`, which said no code renames the stored files.

### Acceptance criteria

- The rehearsal shows media served under the new names, the old names returning 404,
  login tokens surviving, and password sign-in restored by an administrator reset.
- The tool refuses a planted rename conflict without renaming anything, and its tests
  show that a target appearing during the run is never replaced.
- The rollback is rehearsed and restores the original names and bytes.
- `docs/OPERATIONS.md` and the tool's output contain no production values.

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
