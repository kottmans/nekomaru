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

<a id="t-008"></a>

## T-008 — Implement fetch protections for server-side downloads

**Status:** Implemented except the source rules, which await the F002 verification;
review deferred to the maintainer's combined review
**Owner:** Implementer
**Phase:** 1
**Depends on:** T-007
**Relevant context:** REQ-026 to REQ-028; upstream issue #792, including reading fetched
content back through `POST /api/uploads` (`SECURITY.md`)

### Acceptance criteria

From [SEC-001](DECISIONS.md#sec-001) as amended and [ARCHITECTURE §6a](ARCHITECTURE.md#arch-url-import-design):

- **One guarded fetch.** Every download for a `…Url` parameter and every site API request
  goes through it, with an injectable resolver and connector. No handler opens a
  connection another way.
- **Refusals, offline, with real literal addresses:** a scheme other than `http` or
  `https`; a URL with user information; each refused IPv4 and IPv6 class, including
  scoped, IPv4-mapped, NAT64, 6to4 and Teredo forms; a host resolving to a public and a
  refused address; a range in `url_import.refused_networks`; a forbidden redirect target
  at any hop; a sixth redirect.
- **Connection identity:** the connection goes to the checked address even when a second
  lookup would answer differently, and TLS verifies the original host name. Tests use a
  local TLS fixture with a certificate for a test name, and fail for a certificate of
  another name.
- **Deadlines and limits:** one deadline covers DNS (the bounded resolver pool), waiting,
  connecting, TLS, headers, the body and redirects. Tests prove each budget with fixtures
  that stall at each stage, prove a busy failure when the resolver pool is full, and prove
  the size limit while streaming. Proxy settings in the environment are ignored.
- **yt-dlp sandbox:** yt-dlp, its relay and their children run in the bubblewrap
  sandbox of SEC-001's round 2 amendment, whose only socket is the downloader proxy's.
  Isolation tests with synthetic resources prove that inside the sandbox direct IPv4 and
  IPv6 connections fail, a canary file in the data and configuration directories is
  absent, a canary Unix socket outside is unreachable, a canary environment variable and
  a canary open descriptor are absent, and the proxy socket is reachable. The same checks
  run as the fail-closed probe at startup. Tests also prove that the proxy refuses
  forbidden destinations, other ports and over-long or oversized tunnels; that plain
  `http` through it works for a public destination; that the process group is killed at
  its limit; that a `--` precedes the URL and configuration files are ignored; and that
  the URL yt-dlp prints is fetched by the guarded fetch. When bubblewrap cannot start the
  sandbox or any probe check fails, yt-dlp does not run, the error says the video
  downloader is unavailable, and `videoDownloader` in `GET /api/info` is false.
- **Diagnostics:** with synthetic secret markers in a submitted URL's query and path and
  in configured values, forced failures at each stage (DNS, connect, TLS, timeout, HTTP
  error, redirect, oversize, yt-dlp failure) put no marker in a log line, error response,
  exception message, saved source or `Referer`. Error responses carry no URL field.
  Network failures are HTTP 400 `DownloadError`, and a page yt-dlp cannot extract is a
  `DownloadError`.
- **No fetch URL as source** (SEC-001's verification amendment): each `source` entry the
  same as any URL of the fetch chain (redirect targets included) is removed, under the
  defined URL comparison; `POST /api/uploads` issues a random token per request with its
  own file and a record of the chain's HMACs, without the URLs, and posts using the token
  are checked against it; a token without its record fails as expired and creates no
  post; a content edit without `source` keeps the old
  source, and an explicit `source` needs `posts:edit:source`. With synthetic markers in a
  fetch URL's path and query, tests cover a coincident page and media URL, a multi-entry
  source holding the fetch URL among other entries, a redirect from a marked URL to a clean
  one with the marked URL in the source, the edit cases, a token staged by URL and then
  posted, two uploads of identical bytes (one by marked URL, one as bytes) each filtered by
  its own record, and a token without a record, each through a successful save, its snapshot and a later post read,
  with no marker stored or returned. The staging record is purged with its file and
  holds no URL.
- **Staged bytes:** the shipped nginx refuses `/data/temporary-uploads/` and
  `/data/posts/custom-thumbnails/`, checked against the built client image.
- **T-006 tests:** their behavior checks run against the guarded fetch through the
  injected resolver and connector. Only the checks this design changes are updated: the
  `Referer`, now the origin, and the error type for a page yt-dlp cannot extract.
- **Development instance:** the direct image, redirect, yt-dlp page and oversized cases
  behave as recorded in T-006. The unresolvable host is a `DownloadError`; a refused
  destination such as `192.0.2.1` is refused at once. The video downloader runs in its
  namespace. Timing budgets are verified by the offline fixtures, because every address a
  local fixture could use is one the protections refuse, and an override for testing
  would be a bypass in production code.
- `SECURITY.md` and ARCHITECTURE §6 describe the implemented protections.

### Implementation record — 2026-12-09

**Done:** the guarded fetch (`server/szurubooru/func/fetch.py`) with every refusal, the
pinned connection and TLS identity, redirects, deadlines, the bounded DNS pool and size
limits; `net.download` on it; yt-dlp in the bubblewrap sandbox with the downloader proxy
and the fail-closed probe (`func/video_downloader.py`, `func/sandbox_relay.py`,
`bubblewrap` in the image); `videoDownloader` in `GET /api/info`; network failures and
yt-dlp failures as `DownloadError` naming at most the host; the nginx refusals; the
`url_import.refused_networks` setting; the T-006 tests carried onto the injected resolver
and connector, which is T-018. The sandbox's `/dev` holds only `null`, `zero`, `random`
and `urandom`, because a rootless container refuses to mount devpts.

**Not done yet:** the source rules (no fetch URL as source, per-upload tokens, the fetch
chain filter), which wait for the F002 verification of SEC-001's latest amendment.

**Tests:** `test_fetch.py` (74), `test_video_downloader.py` (30, including the real
sandbox's probe and kill limit), `test_net_download.py` (13), and the info test. The
full server suite passes offline under rootless podman: 1380 passed, 10 skipped, 1
xfailed before the Host header fix below, which added 4 tests.

**Development instance** (rebuilt from this checkout): `videoDownloader` is true; the
temporary-upload and custom-thumbnail paths return 404 through nginx; the yt-dlp page
imports its MP4 through the sandbox; the direct image, the redirect and the oversized file
behave as recorded in T-006; the unresolvable host is a `DownloadError` (HTTP 400) and
`192.0.2.1` is refused at once, where T-006 recorded a bare 500 and a worker held for
136 s. YouTube and Danbooru pages still fail with "Could not extract content location
from URL.", now as HTTP 400. The first run found the guarded fetch sending
`Host: <host>:443` on https, which a CDN refused with 403; the connection now names a
port only when it is not the default, with a test.

---

<a id="t-017"></a>

## T-017 — Import tags with their types

**Status:** Implemented except the upload page's source field, which awaits the F002
verification; review deferred to the maintainer's combined review
**Owner:** Implementer
**Phase:** 1
**Depends on:** T-009
**Relevant context:** REQ-030 to REQ-032; the companion extension uses this through
nekomaru-importer T-008, and its own fix for other instances is nekomaru-importer T-007

### Acceptance criteria

From [ARC-001](DECISIONS.md#arc-001) as amended and [ARCHITECTURE §6a](ARCHITECTURE.md#arch-url-import-design):

- `func/tag_import.py` implements name normalization, the type mapping and the four rules,
  only for names sent with a `tagTypes` entry. Offline tests cover:
  - a mapped type, an unmapped type falling back to the category of the same name, an
    entry naming a missing category, and a `null` type, each selecting as designed;
  - a name matching any name of an existing tag attaching that tag;
  - creation in the selected category, needing `tags:create`;
  - a default-category tag moving only with `tags:edit:category` and only if still in the
    default category when rechecked under the row lock, with negative cases for a user
    without the privilege and for a tag recategorized meanwhile;
  - a tag in another category unchanged;
  - rejected names, and names that normalize to, or alias, the same tag being merged;
  - names without an entry, and requests without `tagTypes`, behaving exactly as before;
  - a content-only edit leaving tags alone, and tag edits still needing `posts:edit:tags`.
- The same rules apply for content sent as a URL, a token or bytes. The response's
  `tagImport` has the keys of §6a; with tag transfer off it is `{"enabled": false}` and
  the tags are stored as plain tags.
- `POST /api/posts/import-preview` returns each tag's normalized name and type, and only to
  holders of `tags:view` whether it exists, its category and the category it would get. It
  never creates or changes a tag, and neither does reverse search.
- `GET /api/info` reports `importTags`. Contract tests cover a legacy client sending no
  `tagTypes`, and requests from the extension's three branches.
- The upload page calls the preview when a URL is added, shows errors on the row, lists the
  tags by type with a checkbox each, has a source field per URL row (the canonical page for
  a resolved post, empty for a direct URL) and never copies the URL into the source,
  uploads as today with the checked names and their types, and reports `tagImport`. It no longer needs
  `uploads:create` for URL posts.
- `docs/DATA_SOURCES.md` records each site's type mapping and becomes its home.
- In the development instance a Danbooru post imports with its tags in the categories the
  instance has and maps, and with the setting off it imports without them.

### Implementation record — 2026-12-10

**Done, server side:** `server/szurubooru/func/tag_import.py` (normalization, the
`url_import.type_categories` mapping, the four rules, the report, the preview's tag list);
`tagTypes` on `POST /api/posts` and `PUT /api/post/<id>` with `tagImport` in the response;
the tag list in `POST /api/posts/import-preview`, with existence and categories only for
holders of `tags:view`; `importTags` in `GET /api/info`; `url_import.tags` and
`url_import.type_categories` in `config.yaml.dist`; `docs/DATA_SOURCES.md`. T-020 is done
with it: before reading the default category, the import locks every category row, so a
concurrent change of the default is either waited out and seen, or held off until the
import commits.

**Tests:** `tests/api/test_post_tag_import.py` (each rule, privileges with negative cases,
the setting, requests without types, creation and edits, the preview) and
`tests/func/test_tag_import_concurrency.py` (two real transactions: a default changed
during an import, and a default change waiting for one). With the previous default lock
(`get_default_category(lock=True)`), the first concurrency test fails: Postgres re-checks
the locked row, finds it no longer default, and the old lookup falls back to the first
category. The full server suite passes offline: 1477 passed, 10 skipped, 1 xfailed.

**Development instance:** with categories default, artist, character and copyright, the
preview of Danbooru post 12732020 listed its 24 tags with their types and planned
categories; importing it with those tags and types created the artist, copyright and
character tags in their categories and left the general and meta tags in the default
category, as `tagImport` reported. The test post was deleted.

**Upload page, done 2026-12-10:** adding a URL asks `POST /api/posts/import-preview`; a
failure shows on the row; a resolved post's row names the site and post and lists its
tags grouped by type (artist, copyright, character, general, meta, then others), each with
a checkbox, ticked by default, marking new tags and their planned category; uploading
adds the ticked tags with `tagTypes` and uses the canonical post page as the source; the
success message reports the tags created and left in the default category
(`client/js/controllers/post_upload_controller.js`, `client/js/views/post_upload_view.js`,
`client/html/post_upload_row.tpl`, `client/js/models/post.js`, `client/js/api.js`,
`client/css/post-upload.styl`). Changed files are formatted with Prettier 2.7.1 and the
client's configuration; the client image builds.

**Browser check** (headless Chrome with a throwaway profile, against the development
instance, logged in as `dev-user`): for Danbooru post 12732687 the row listed its 18 tags
by type, all ticked, new ones marked with their planned category; uploading imported the
artist and copyright tags into their categories and the rest into the default category,
with the source `https://danbooru.donmai.us/posts/12732687`, and the posts page said
"Posts uploaded. Imported tags: 15 created, 16 left in the default category." On a second
import with `flower` unticked, the post had 17 tags and no `flower`. A first run showed
the checkboxes drawn unticked although ticked; the row now uses the client's own
checkbox helper. Not checked: the dark theme and narrow screens.

**Not done yet:** the upload page's source field for direct URLs, which waits for the
F002 verification; a direct URL still becomes the source as before.

---

<a id="t-015"></a>

## T-015 — Implement the Gelbooru resolver

**Status:** Implemented; the end-to-end import awaits a Gelbooru account's API key and user
ID from the maintainer; review deferred to the combined review
**Owner:** Implementer
**Phase:** 1
**Depends on:** T-017
**Relevant context:** REQ-029 to REQ-031; REQ-021 to REQ-028 as they apply to Gelbooru;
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

**Status:** Implemented; the end-to-end import awaits a Zerochan username from the
maintainer; review deferred to the combined review
**Owner:** Implementer
**Phase:** 1
**Depends on:** T-017
**Relevant context:** REQ-029 to REQ-031; REQ-021 to REQ-028 as they apply to Zerochan;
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
