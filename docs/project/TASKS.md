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

**Status:** Implemented; review deferred — on 2026-12-09 the maintainer chose one combined
review of this and later tasks over a review per task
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

### Characterization record — 2026-12-09

**Setup.** The development instance, from release images built from this checkout. The
download code, the six handlers and the error mapping (`func/net.py`, `rest/context.py`,
`rest/app.py`, `facade.py`, `api/upload_api.py`, `api/post_api.py`, `api/user_api.py`,
`func/posts.py`, `func/users.py`, `func/file_uploads.py`) are unchanged from the upstream
baseline `2c4686b8`. yt-dlp 2026.12.06, Python 3.12.16. Configuration defaults:
`max_dl_filesize` 25,000,000 bytes, `user_agent` unset (urllib sends
`Python-urllib/3.12`), `delete_source_files: no`. `dev-user` is a regular user, without
`uploads:use_downloader`; `dev-admin` is an administrator, with it. Only public URLs were
fetched. Every post and user created was deleted again.

**Cases** through the three content routes, for both users unless a cell says otherwise.
Statuses are HTTP statuses; errors are the API's `name` and `description`.

| Case | `POST /api/uploads` | `POST /api/posts` | `POST /api/posts/reverse-search` |
|---|---|---|---|
| Direct image: a 1,848-byte PNG on `www.w3.org` | 200; the PNG is stored | 200; an `image/png` post | 200; no matches |
| Page that yt-dlp handles: an `archive.org` item | user: 200, the 188,440-byte HTML page is stored; admin: 200, the 5,253,880-byte MP4 that yt-dlp printed is stored | user: 400 `InvalidPostContentError` "Unhandled file type: 'application/octet-stream'"; admin: 200, a `video/mp4` post whose source is the page URL | 200; no matches (yt-dlp is never used here) |
| YouTube video: yt-dlp fails, as the image has no JavaScript runtime | user: 200, the 1,414,155-byte HTML page is stored; admin: 500 `ThirdPartyError` "Could not extract content location from URL." | user: 400 `InvalidPostContentError` as above; admin: 500 `ThirdPartyError` as above | 200; no matches |
| Danbooru post page, `https://danbooru.donmai.us/posts/12732020?q=rating%3Ag`: urllib receives the post's HTML page; yt-dlp is refused by Cloudflare (HTTP 403) | user: 200, the 35,325-byte HTML page is stored; admin: 500 `ThirdPartyError` as above | user: 400 `InvalidPostContentError` as above; admin: 500 `ThirdPartyError` as above | 200; no matches |
| Redirect: `https://github.com/github.png`, 302 to a 13,138-byte PNG | 200; the PNG is stored | 200; an `image/png` post | 200; no matches |
| Oversized: a 100 MB file, over the 25,000,000-byte limit | 400 `DownloadTooLargeError` "Download target exceeds maximum. (25000000)", after reading the limit (5 to 7 s) | as uploads | as uploads |
| Host that refuses urllib's User-Agent: an `upload.wikimedia.org` PNG | 400 `DownloadError` "Download target returned HTTP 403. (Forbidden)" | as uploads | as uploads |
| Unresolvable host under `.invalid` | 500 with waitress's plain-text "Internal Server Error" page, not JSON; the log shows `urllib.error.URLError` "[Errno -2] Name does not resolve" | as uploads | as uploads |
| Address that never answers, `192.0.2.1` (uploads only) | The client gave up after 60 s. The server kept the worker until the system's connection timeout and logged `URLError` "[Errno 110] Operation timed out" about 136 s (user) and 158 s (admin, yt-dlp first) after the request | — | — |

`DownloadTooLargeError` and `DownloadError` have the title "Processing error";
`ThirdPartyError` has the title "Server configuration error". With the downloader
privilege, each request first runs yt-dlp, which adds about 1 s when it fails. A repeat of
the oversized case once received HTTP 429 from the test host; rerun, it gave the error
above.

**The other handlers**, as `dev-admin` unless stated, with a web page
(`https://www.w3.org/`) as the non-media URL:

| Request | Result | What stays stored |
|---|---|---|
| Post creation with an image as content and the page as `thumbnailUrl` | 200 | The page as received, 48,807 bytes of HTML, under `posts/custom-thumbnails/`; the post shows a 43-byte GIF placeholder. The file is still there after the post is deleted. |
| Post edit with the page as `contentUrl` | 500 `ThirdPartyError` "Could not extract content location from URL." | Nothing changes. |
| Post edit with the page as `thumbnailUrl` | 200 | As for creation, including after deletion. |
| User creation with a manual avatar from the page | 400 `ProcessingError` "Error while processing image." followed by ffmpeg's diagnostic output, which names a temporary file | No user and no avatar. |
| User creation with a manual avatar from the image | 200 | A 61,462-byte PNG under `avatars/`, still there after the user is deleted. |
| `dev-user` setting a manual avatar from the page | 400 `ProcessingError` as above | Nothing. |
| `dev-user` choosing Gravatar with a missing image's URL as `avatarUrl` | 400 `DownloadError` "Download target returned HTTP 404. (Not Found)" | Nothing; the URL is fetched although a Gravatar change discards it. |

Deleting a post removes its content and generated thumbnail only when
`delete_source_files` is on, and never its custom thumbnail (`_before_post_delete` in
`func/posts.py`). Post creation fetches the URL before it reads the tags, safety and other post
parameters (`create_post` in `api/post_api.py`, from the code).

**For the redesign** (not changed here): failures to reach a host are unhandled and
return waitress's 500 page; `ThirdPartyError` is reported as a server configuration
error; without the downloader privilege a page is stored by `POST /api/uploads` and
rejected by post creation only as an unknown file type; reverse search reports no matches,
not an error, for anything that is not an image; the release image's yt-dlp cannot
extract YouTube and is refused by Cloudflare on Danbooru, and the server does not look
inside the Danbooru post page that urllib receives; some hosts refuse urllib's default User-Agent; a host that never
answers holds a worker for minutes; custom thumbnails and manual avatars outlive their
post or user; image-processing errors return ffmpeg's diagnostics.

**Offline tests.** `server/szurubooru/tests/func/test_net_download.py` serves files from
a loopback HTTP server inside the test and pins: the body is returned; the configured
User-Agent and a `Referer` equal to the URL are sent; a redirect to the file is
followed; a file exactly at the limit is accepted and one byte over raises
`DownloadTooLargeError` with its message and URL; an HTTP error raises `DownloadError`
with the status; yt-dlp is not run without the downloader flag; with it, the URL yt-dlp
prints is fetched, a yt-dlp failure still returns media from the URL itself, and a page
raises `ThirdPartyError`. `server/szurubooru/tests/api/test_url_download_handlers.py` pins
that temporary uploads use yt-dlp only with `uploads:use_downloader` and accept no token,
and that reverse search never uses yt-dlp. Post creation and editing were already covered
(`test_post_creating.py`, `test_post_updating.py`). Behavior the redesign is to change is
not pinned.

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
