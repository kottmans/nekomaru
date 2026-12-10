# TASKS.md — Nekomaru

**Purpose:** Unfinished work: ready, active, blocked or in review.
**Owner:** Planner (definitions); Implementer and Researcher (status of their own tasks)
**Last updated:** 2026-12-09
**Update when:** A task is added, starts, is blocked, changes scope, or closes.

Closed tasks move to [COMPLETED_TASKS](COMPLETED_TASKS.md) in the same update that closes
them. Statuses: Proposed · Ready · In Progress · Blocked · In
Review · Complete · Cancelled. Review policy: [TESTING §7](TESTING.md#review-policy).

---

## Phase 1 — URL import repair (NEKO-002)

<a id="t-006"></a>

## T-006 — Characterize the current URL download path

**Status:** Ready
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
**Relevant context:** REQ-020 to REQ-032; ARCHITECTURE §6, §10; upstream issue #674
(a `Referer` equal to the URL makes some hosts answer with HTML). Each site's own API
documentation, read on 2026-12-10: yande.re runs Moebooru's API ("mostly compatible with
Danbooru API"; login optional); Gelbooru's API looks a post up by ID with JSON output, and
"occasionally" requires an account's API key and user ID; Zerochan's read-only API serves
`/<id>?json`, requires a User-Agent naming the project and a Zerochan username, and limits
clients to 60 requests per minute.

### Scope

Propose where the resolver sits, how post URLs from each of the four sites are recognized
and resolved, how per-site credentials and identification (such as Gelbooru's key and
Zerochan's User-Agent) are configured per instance and kept out of the repository and the
logs, how each site's rate limits are respected, how a resolved post carries its tags and
their types (REQ-030), how names from sites other than Danbooru are brought to Danbooru's
naming and matched against the instance's aliases, including whether Danbooru's own alias
data should be consulted (REQ-031), who may categorize the tags an import creates, how
the upload page presents imported tags for review, where the setting that enables or
disables tag transfer lives and how the companion extension learns it and hands its
scraped tags and types to the server so both paths apply one set of rules (REQ-032), how
every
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

<a id="t-017"></a>

## T-017 — Import tags with their types

**Status:** Proposed
**Owner:** Implementer
**Phase:** 1
**Depends on:** T-009
**Relevant context:** REQ-030 to REQ-032; the companion extension uses this through
nekomaru-importer T-008, and its own fix for other instances is nekomaru-importer T-007

### Acceptance criteria

To be finalized from the approved design. At minimum, for a post resolved from Danbooru:
every tag is created or attached to the existing tag whose names include it; a new or
default-category tag gets the category named after its source type when that category
exists, and stays in the default category otherwise; a tag with a non-default category is
unchanged; the upload page shows the imported tags for review before posting and reports
tags created and tags left in the default category; offline tests cover each rule; the
per-site type mapping is recorded in `docs/DATA_SOURCES.md`; with the setting off, an
import transfers no tags; the API lets a client submit tags with their types under the
same rules, additively (REQ-002).

---

<a id="t-014"></a>

## T-014 — Implement the yande.re resolver

**Status:** Proposed
**Owner:** Implementer
**Phase:** 1
**Depends on:** T-017 (the resolver and tag-import structure it completes)
**Relevant context:** REQ-029 to REQ-031; REQ-021 to REQ-028 as they apply to yande.re

### Acceptance criteria

To be finalized from the approved design. The import includes the post's tags and their
types (REQ-030, REQ-031). At minimum, offline tests cover recognized and
rejected yande.re URLs, API errors, missing or restricted files, and an end-to-end import
verified in the development instance, with duplicate detection unchanged.

---

<a id="t-015"></a>

## T-015 — Implement the Gelbooru resolver

**Status:** Proposed
**Owner:** Implementer
**Phase:** 1
**Depends on:** T-017
**Relevant context:** REQ-029 to REQ-031; REQ-021 to REQ-028 as they apply to Gelbooru;
the API key and user ID Gelbooru may require are instance configuration, never committed

### Acceptance criteria

To be finalized from the approved design. The import includes the post's tags and their
types (REQ-030, REQ-031). At minimum, offline tests cover recognized and
rejected Gelbooru URLs, API errors including a refused unauthenticated request, missing
or restricted files, and an end-to-end import verified in the development instance, with
duplicate detection unchanged.

---

<a id="t-016"></a>

## T-016 — Implement the Zerochan resolver

**Status:** Proposed
**Owner:** Implementer
**Phase:** 1
**Depends on:** T-017
**Relevant context:** REQ-029 to REQ-031; REQ-021 to REQ-028 as they apply to Zerochan;
the User-Agent with a Zerochan username that its API requires is instance configuration,
never committed

### Acceptance criteria

To be finalized from the approved design. The import includes the post's tags and their
types (REQ-030, REQ-031). At minimum, offline tests cover recognized and
rejected Zerochan URLs, API errors including rate limiting, missing or restricted files,
and an end-to-end import verified in the development instance, with duplicate detection
unchanged.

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
