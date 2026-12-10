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

<a id="t-008"></a>

## T-008 — Implement fetch protections for server-side downloads

**Status:** Ready
**Owner:** Implementer
**Phase:** 1
**Depends on:** T-007
**Relevant context:** REQ-026 to REQ-028; upstream issue #792, including reading fetched
content back through `POST /api/uploads` (`SECURITY.md`)

### Acceptance criteria

From [SEC-001](DECISIONS.md#sec-001) and [ARCHITECTURE §6a](ARCHITECTURE.md#arch-url-import-design):

- Every download made for a `…Url` parameter, and every later site API request, goes
  through one guarded fetch in `func/net.py`. No handler opens a connection another way.
- Offline tests prove each rule: a scheme other than `http` or `https` is refused; a URL
  with a user name or password is refused; each forbidden address class is refused for
  IPv4 and IPv6, including IPv6 addresses that embed an IPv4 address; a host that
  resolves to a public and a forbidden address is refused; the connection goes to the
  address that was checked even when a second lookup would answer differently; a
  redirect to a forbidden destination is refused at any hop, and a sixth redirect is
  refused; proxy settings in the environment are ignored; connection, read and total
  time limits and the size limit hold.
- yt-dlp receives only a checked URL after a `--` separator, ignores configuration files,
  has a time limit, and reaches the network only through the in-process proxy, which
  accepts only `CONNECT`, applies the destination rules and refuses plain `http`. Tests
  prove each, and that the URL yt-dlp prints is fetched by the guarded fetch.
- A network failure of a download is an HTTP 400 `DownloadError` with a plain description,
  and a page yt-dlp cannot extract is a `DownloadError`. No error or log line contains a
  credential.
- The T-006 tests pass unchanged, except the one pinning the error type for a page yt-dlp
  cannot extract, which this design changes.
- In the development instance, the T-006 cases behave as before for the direct image,
  the redirect, the yt-dlp page and the oversized file; the unresolvable host and the
  address that never answers return a `DownloadError`, the second within the time limit.
- `SECURITY.md` and ARCHITECTURE §6 describe the implemented protections.

---

<a id="t-009"></a>

## T-009 — Implement the Danbooru resolver

**Status:** Proposed
**Owner:** Implementer
**Phase:** 1
**Depends on:** T-008
**Relevant context:** REQ-020 to REQ-025

### Acceptance criteria

From [ARC-001](DECISIONS.md#arc-001) and [ARCHITECTURE §6a](ARCHITECTURE.md#arch-url-import-design):

- `func/sources/` has the registry and the Danbooru resolver. Offline tests with synthetic
  API responses cover: the recognized hosts and post page forms; rejected look-alikes
  (other hosts, sub-domains, non-numeric and over-long IDs); a missing, a deleted and a
  restricted post; a refused, rate-limited, slow and malformed API answer; a file that
  does not match the API's MD5; and that a recognized URL never reaches yt-dlp or a page
  fetch.
- Resolution applies to post creation, post content edits, temporary uploads and reverse
  search, and not to thumbnails or avatars.
- `POST /api/uploads` returns `import` with the site, post ID and page URL for a resolved
  URL. `GET /api/info` lists `importSites`. `config.yaml.dist` carries the `url_import`
  keys with empty values; optional Danbooru credentials are sent as Basic authentication
  and appear in no log, error or API response.
- The request limiter keeps Danbooru's minimum interval and fails as busy past 5 s.
- Each error in the design's list has its own description; tests assert them.
- A Danbooru post URL imports end to end in the development instance through the upload
  page's existing requests, and importing it again is refused as a duplicate, as for any
  other upload.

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

From [ARC-001](DECISIONS.md#arc-001) and [ARCHITECTURE §6a](ARCHITECTURE.md#arch-url-import-design):

- `func/tag_import.py` implements name normalization, the type-to-category mapping and
  the four rules. Offline tests cover each: a type with a `url_import.type_categories`
  entry selects that category, one without selects the category of the same name, and an
  entry naming a missing category selects none; a name matching any name of an existing
  tag attaches that tag; a new tag is created in the category its type selects, or the
  default one when it selects none or the type is unknown; an existing default-category tag moves only for a user
  with `tags:edit:category`; a tag in another category is unchanged; a name the instance
  rejects is left out and reported; creating still needs `tags:create`.
- `POST /api/posts` and `PUT /api/post/<id>` accept `tagTypes` and report the tags
  created, categorized and left in the default category. Requests without it behave as
  before (REQ-002).
- `POST /api/uploads` returns each tag of a resolved post with its name, type, whether it
  exists and in which category, and the category the rules would give it.
- `url_import.tags` turns all of this off: no tags are returned for a resolved post,
  `tagTypes` is ignored, and `GET /api/info` reports `importTags` accordingly.
- The upload page resolves a URL when it is added, shows a failure on its row, lists a
  resolved post's tags by type with a checkbox each, uploads with the token, the checked
  tags and their types, and reports the tags created and those left in the default
  category.
- `docs/DATA_SOURCES.md` records each site's type mapping and becomes its home.
- In the development instance, a Danbooru post imports with its tags in the categories
  the instance has, and with the setting off it imports without tags.

---

<a id="t-014"></a>

## T-014 — Implement the yande.re resolver

**Status:** Proposed
**Owner:** Implementer
**Phase:** 1
**Depends on:** T-017 (the resolver and tag-import structure it completes)
**Relevant context:** REQ-029 to REQ-031; REQ-021 to REQ-028 as they apply to yande.re

### Acceptance criteria

From [ARC-001](DECISIONS.md#arc-001) and [ARCHITECTURE §6a](ARCHITECTURE.md#arch-url-import-design):

- The yande.re resolver joins the registry: one request returns the post and its tags with their types, including `circle` and `faults`; a missing post is an empty list.
- Offline tests with synthetic API responses cover the recognized hosts and post page
  form, rejected look-alikes, a missing or unavailable post, a refused, rate-limited,
  slow and malformed API answer, and a file that does not match the site's checksum.
- The limiter keeps yande.re's minimum interval.
- A yande.re post imports end to end in the development instance with its tags under the
  tag rules, and importing it again is refused as a duplicate.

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

From [ARC-001](DECISIONS.md#arc-001) and [ARCHITECTURE §6a](ARCHITECTURE.md#arch-url-import-design):

- The Gelbooru resolver joins the registry: the post and tag-type requests carry the configured key, which appears in no log, error or API response; without a configured key the link is refused with an error that says so; the response format is verified against the live API with an account.
- Offline tests with synthetic API responses cover the recognized hosts and post page
  form, rejected look-alikes, a missing or unavailable post, a refused, rate-limited,
  slow and malformed API answer, and a file that does not match the site's checksum.
- The limiter keeps Gelbooru's minimum interval.
- A Gelbooru post imports end to end in the development instance with its tags under the
  tag rules, and importing it again is refused as a duplicate.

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

From [ARC-001](DECISIONS.md#arc-001) and [ARCHITECTURE §6a](ARCHITECTURE.md#arch-url-import-design):

- The Zerochan resolver joins the registry: requests carry the User-Agent Zerochan requires, built from the configured username, which appears in no log, error or API response; without a configured username the link is refused with an error that says so; tags arrive without types and names are normalized.
- Offline tests with synthetic API responses cover the recognized hosts and post page
  form, rejected look-alikes, a missing or unavailable post, a refused, rate-limited,
  slow and malformed API answer, and a file that does not match the site's checksum.
- The limiter keeps Zerochan's minimum interval.
- A Zerochan post imports end to end in the development instance with its tags under the
  tag rules, and importing it again is refused as a duplicate.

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
