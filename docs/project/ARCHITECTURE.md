# ARCHITECTURE.md — Nekomaru

**Purpose:** The current approved technical design and its boundaries.
**Owner:** Planner · **Maintainer:** Sean Kottman
**Last updated:** 2026-12-13
**Update when:** A boundary, component responsibility, data flow, dependency or delivery
mechanism changes.

At the baseline (`2c4686b8`, see [UPSTREAM](../UPSTREAM.md)) the design is upstream
szurubooru's unchanged. This document describes it to the depth Nekomaru's work needs and
links to the machine-readable sources rather than restating them. Changes proposed by open
tasks are listed in §10 and are not part of the approved design until accepted.

<a id="arch-components"></a>

## 1. Components

| Component | Location | Technology | Responsibility |
|---|---|---|---|
| API server | `server/` | Python 3 (Alpine 3.22 image), waitress, SQLAlchemy 2, Alembic, Pillow with HEIF/AVIF plugins, ffmpeg, yt-dlp | REST API, authentication and privileges, media processing, thumbnails, duplicate detection, URL downloads |
| Client | `client/` | Plain JavaScript (CommonJS) bundled with browserify and Babel 6, Stylus styles, underscore `.tpl` templates; served by nginx | Single-page browser interface; nginx also proxies `/api/` to the server and serves media from `/data/` |
| Database | external | PostgreSQL (production: 11) | All metadata: posts, tags, pools, users, comments, snapshots |
| Media storage | volume mounted at `/data` | Filesystem | Original files and thumbnails |

The two deliverables are built as separate container images from one repository
(`server/Dockerfile`, `client/Dockerfile`). Compose examples are `docker-compose.yml` and
`docker-compose.dev.yml`.

<a id="arch-flow"></a>

## 2. Request flow

```text
browser ── nginx (client image) ──┬─ /api/*  → proxied to the API server → PostgreSQL
                                  ├─ /data/* → served from the media volume (read-only)
                                  └─ /*      → built client assets (index.htm fallback)
```

In production an authenticating access proxy sits in front of nginx. That is a property
of the deployment, not of this code, and the code must not depend on it (REQ-011).

<a id="arch-config"></a>

## 3. Configuration

The server reads `config.yaml.dist`, deep-merges `config.yaml` over it, and inside a
container merges environment-derived settings (database connection, `data_dir=/data/`,
`DATA_URL`) last (`server/szurubooru/config.py`). Container detection accepts `/.dockerenv`,
Kubernetes, or the `container` environment variable that podman and LXC set. The client
image substitutes `BACKEND_HOST` and `BASE_URL` into nginx and the built assets at start
(`client/docker-start.sh`). `config.yaml` is never committed (`.gitignore`).

<a id="arch-trust"></a>

## 4. Trust and security boundaries

- **Authentication** is HTTP Basic (user name and password) or a user token
  (`server/szurubooru/middleware/authenticator.py`). The browser client stores the token.
- **Authorization** is enforced on the server per endpoint against the `privileges` map,
  which assigns a minimum rank to each action (`config.yaml.dist`). The client hides
  controls it cannot use but is not an enforcement point.
- **`GET /info` needs no authentication.** It returns post count, disk usage, the instance
  name and the full privilege map; it includes the featured post only when the caller has
  `posts:view:featured` (`server/szurubooru/api/info_api.py`). The homepage uses it.
- **Media under `/data/` is served by nginx without authentication.** Its protection is
  the file name: `<post id>_<first 16 hex digits of HMAC-MD5(secret, post id)>`
  (`get_post_security_hash` in `server/szurubooru/func/posts.py`). The same `secret`
  also prefixes every password before Argon2id hashing (`server/szurubooru/func/auth.py`).
  Its strength therefore protects both media URLs and password hashes; see `SECURITY.md`.
- **Outbound requests** are made by the URL downloader (§6) and by webhooks configured by
  the administrator.

<a id="arch-data"></a>

## 5. Data model and migrations

The schema is defined by the SQLAlchemy models in `server/szurubooru/model/` and the
Alembic migrations in `server/szurubooru/migrations/versions/` (31 at the baseline; single
head `5b5c940b4e78`, which the production database reports). The server container runs
`alembic upgrade head` on every start (`server/docker-start.sh`), so deploying an image
that contains a new migration changes the production schema immediately. Any migration
must be tested against a restored copy of the production database first (REQ-003).

Duplicate detection compares a checksum of the content and, for images, a perceptual
signature used by reverse search (`server/szurubooru/func/posts.py`,
`server/szurubooru/func/image_hash.py`).

Since T-010 the database holds at most one post per file: `ix_post_checksum` is a unique
index on `post.checksum`.
- Two uploads of one file can still both pass the application's check before either
  commits. The index then refuses the later insert or update when it is flushed, and
  `posts.duplicates_stored_concurrently` reports it as the usual "already uploaded"
  error, naming the stored post. The checksum is read from the refused statement's own
  parameters, which do not depend on the database's message language. If the stored
  post cannot be found any more, the error is `PostUploadedConcurrentlyError` (409),
  asking the user to try again; a refusal by the index never becomes a server error.
- The post creation and update endpoints run inside it.

With `delete_source_files` on, a deleted post's content and thumbnail are deleted only
with the deletion's commit (T-010-F002). The database can still refuse the deletion, for
example for a stale version, or roll back the transaction, and deleted files cannot come
back. The paths wait with the transaction that deleted the row: the innermost savepoint,
or else the outermost transaction. Releasing a savepoint hands them to the one it was
begun in. Any other end of a transaction (a rollback, including after a failed flush; a
savepoint closed while active, or one left without an end when a savepoint around it
closed; a session closed) forgets only that transaction's paths. Only the outermost
transaction's commit deletes files. This covers deleting a post and merging one into
another.

An edit's files are never replaced in place (T-034, [ARC-003](DECISIONS.md#arc-003);
`func/post_files.py`). A post's files are named after its ID and secret-derived hash and,
once they have changed, a random version token kept in the row (`post.file_token`):
`posts/<id>_<hash>_<token>.<ext>`, and likewise for the generated and custom thumbnails.
When an existing post's content or custom thumbnail changes, the change takes a new
token, and the flush writes the new version's files under it, each synced to disk and
created only if the name is free; an unchanged content or custom thumbnail is linked to
the new name. No committed row names them and the token cannot be guessed, so nothing
serves them before the row commits. The replaced version's files are deleted when the
change commits, and the new ones when it does not, with the same savepoint rules as
deletions. A savepoint's end counts as the database answered it, noted from the
savepoint statements it answered (SQLAlchemy's `after_execute` event). Released, its
changes wait with the transaction it was begun in. Rolled back to, its changes, and those
of savepoints begun inside it that get no end of their own, are undone at once. After a
release or rollback that failed or went unanswered, SQLAlchemy sends neither again, and
the database may have released the savepoint, rolled it back or still hold it: its new
files then wait with the enclosing transaction and go only if that does not commit, and
the files it replaced are kept. A savepoint still open when the outermost transaction
ends gets no end of its own and is settled the same way: closing a session's transaction
joined to its caller's sends the database nothing, and the caller can still commit the
savepoint's change. Every end the session did not see as a release expires
the posts it changed, so that the same post object is read again as the database has it
before it changes again. A change not flushed yet is registered with the savepoint or
transaction it is made in from the moment it takes its token. Such an end forgets it, as
does any end of the outermost transaction other than a commit, which also expires the
posts: closing a transaction, unlike a rollback, leaves them as the session had them.
Only a commit the database answered is certain: the replaced and
deleted files go at once only when a session bound to the engine, as the server's
request sessions are, sees its own commit. In any other end (a rollback, a commit whose
answer was lost, or the commit of a session joined to a transaction its caller owns,
which commits nothing yet) the database's record of the transaction decides. Its ID
(`pg_current_xact_id()`) is noted before the transaction's first files are written, and
`pg_xact_status` is read on a connection of its own: committed, the replaced and deleted
files go; aborted, the new ones; still in progress or not known, both versions stay. A
read of the row would not do: while a commit is under way it shows the old row. The
server therefore needs PostgreSQL 13 or later. New files and new directories are synced
in their parents before the row can name them, and a write that fails after creating its
file removes it. At worst, after a crash, a failed deletion or an outcome that could not
be known, a file no row names is left behind. A new post's
files keep the name without a token and are written in place at its insert: its ID is
never given out again. Posts from before T-034 keep their names until their files next
change. `ops/secret-rotation.py` and `szuru-admin --reset-filenames` keep a name's token
when they rename its hash.

At startup, before any request, `post_files.recover()` settles each journal an
interrupted server left, by the transaction's status in PostgreSQL (`txid_status`): a
committed one is completed, an aborted one undone, and one whose status is unknown is
left with its files and logged. Other files in `post-changes/` are removed. A new post's
files are still written at its flush: its ID is never given out again, so a rollback
leaves only files nothing uses. When an edit changes the file's type, the file under the
old extension stays, as before. A session joined to a transaction its caller owns (the
test suite's) publishes when it commits, since no commit of its own reaches the database.

<a id="arch-personal-data"></a>

## 5a. Personal data and browser storage (baseline)

What the unchanged baseline collects, stores and sends. Decisions about it are listed in
[REQUIREMENTS](REQUIREMENTS.md#req-privacy-decisions).

| Subject | Baseline behavior | Source |
|---|---|---|
| Account record | User name, optional e-mail, password hash and salt, rank, avatar style, creation time and last login time. The e-mail is returned only to the user, to accounts with `users:edit:any:email`, and to an account's creator in the creation response. | `server/szurubooru/model/user.py`; `get_email` in `server/szurubooru/func/users.py`; `server/szurubooru/api/user_api.py` |
| Login tokens | Server-side records holding the token, a note, an enabled flag, an optional expiration time, and creation, last-edit and last-usage times. The server accepts a token while it is enabled and not expired. | `UserToken` in `server/szurubooru/model/user.py`; `is_valid_token` in `server/szurubooru/func/auth.py` |
| Signing in and the `auth` cookie | Signing in creates a token noted "Web Login Token" and stores user name and token in an `auth` cookie set by script, so page scripts can read it. With "remember me", the token expires after 365 days and the cookie lasts 365 days. Without it, the token is issued **without an expiration** (an authorized edit of the token can add one later) and the cookie lasts for the browser session. Whenever the client restores a session from the cookie, it rewrites the cookie with a 365-day lifetime, so after the first reload even an unremembered session's cookie persists; restoring does not change the token's server-side expiration. | `login`, `createToken`, `loginFromCookies` and `loginWithToken` in `client/js/api.js` |
| Other browser storage | `localStorage` holds display settings and the open or closed state of panels. | `client/js/models/settings.js`, `client/js/controls/expander_control.js` |
| Attribution | Posts, comments, post and comment scores, favorites, featured-post records and edit snapshots record the acting user. | `server/szurubooru/model/` |
| Gravatar | The default avatar style for new accounts. Whenever the client shows such a user's avatar (for example beside comments or on user pages), the viewer's browser requests `gravatar.com/avatar/<MD5 of the lowercased e-mail, or of the user name when there is no e-mail>`. Gravatar receives the viewer's network address and a stable identifier for the user. | `get_avatar_url` in `server/szurubooru/func/users.py`; `client/html/comment.tpl` |
| URL downloads | The server fetches the URL itself, so the remote site sees the server's address, the configured `user_agent` when one is set, and a `Referer` equal to the URL. When yt-dlp extraction runs (`uploads:use_downloader`), yt-dlp makes its own requests with the same user agent. | `server/szurubooru/func/net.py` |
| Webhooks | Each configured webhook receives every snapshot payload; the acting user appears as user name and avatar URL. | `server/szurubooru/func/snapshots.py`, `serialize_micro_user` in `server/szurubooru/func/users.py` |
| Password-reset e-mail | Only when SMTP is configured: a reset request sends the user's e-mail address and a message containing a reset link with a reset token to the configured SMTP server. | `server/szurubooru/api/password_reset_api.py`, `server/szurubooru/func/mailer.py` |
| Server log | For each request that matches an API route and passes the pre-request hooks, including authentication, one line with method, path (without the query string), user name and number of database queries, written whether the handler succeeds or fails. Requests to unknown paths, with a disallowed method, without JSON acceptance, or failing authentication produce no such line. Logged at INFO level, which the container configuration enables, through coloredlogs to standard error. | `server/szurubooru/middleware/request_logger.py`, `server/szurubooru/rest/app.py`, `create_app` in `server/szurubooru/facade.py`, `server/szurubooru/config.py` |
| nginx log | Every request: client address, full request line including the query string (so search terms appear), status, `Referer` and `X-Forwarded-For`, to standard output. | `client/nginx.conf.docker` |
| Account deletion | Allowed for the account itself (`users:delete:self`, default `regular`) and for others (`users:delete:any`, default `administrator`); the row is deleted through the ORM. Posts and snapshots keep their content with the author cleared, by database `ON DELETE SET NULL` (migration `840b460c5613`). Tokens are deleted by database `CASCADE` (migration `a39c7f98a7fa`). The comment author column has no database rule (migration `46df355634dc`); the ORM clears it, so comments remain without an author. The ORM deletes the user's post scores, comment scores, favorites and featured-post records. This matches `test_cascade_deletions` in `server/szurubooru/tests/model/test_user.py`, which runs on tables created from the models rather than by the migrations; **behavior on a database built by the migrations is not yet verified.** | `server/szurubooru/api/user_api.py`, `server/szurubooru/model/`, the migrations named |

**Unknown here, set by the deployment:** whether SMTP is configured, container log
retention, database and media backups and their retention, and logs kept by the access
proxy.

<a id="arch-url-download"></a>

## 6. URL download path (current)

Any upload parameter named `<field>Url` (for example `contentUrl`, `thumbnailUrl` or
`avatarUrl`) is downloaded by the server instead of being read from the request
(`Context.get_file` in `server/szurubooru/rest/context.py`). Six handlers call it, each
checking only its own privilege: temporary uploads (`uploads:create`), post creation
(`posts:create:*`), post update (`posts:edit:content`, `posts:edit:thumbnail`), reverse
search (`posts:reverse_search`), user creation and avatar changes (`users:create:*`,
`users:edit:*:avatar`). For content, a Danbooru, Safebooru, yande.re, Konachan or Zerochan
post page URL is first resolved through the site's API and its original file fetched,
never handed to yt-dlp (`server/szurubooru/func/sources/`, T-009, T-014, T-016, T-030 and
T-031; §6a). Otherwise `net.download`
(`server/szurubooru/func/net.py`), since T-008:

1. If the caller has `uploads:use_downloader`, asks yt-dlp for the media URL, running it
   in the bubblewrap sandbox of [SEC-001](DECISIONS.md#sec-001-review-2)
   (`server/szurubooru/func/video_downloader.py`). Its only way out is the downloader
   proxy, which checks every destination like the guarded fetch. If the sandbox did not
   pass its probe, yt-dlp does not run (`videoDownloader: false` in `GET /api/info`).
2. Fetches the URL yt-dlp printed, or else the URL itself, through the guarded fetch
   (`server/szurubooru/func/fetch.py`): `http` and `https` only, no user information,
   every resolved address public on every hop, the connection pinned to the checked
   address, at most five redirects, one deadline (120 s) covering DNS, connecting, TLS and
   the body, and `max_dl_filesize`. The `Referer` is the URL's origin; the User-Agent is
   the configured one or a default naming Nekomaru.
3. If yt-dlp failed or was unavailable and the result is not a recognized media type,
   reports that failure as a `DownloadError`.

Every failure to reach a host is a `DownloadError` (HTTP 400) naming at most the host;
errors carry no URL. What happens to the result depends on the handler. Post content
enters the normal upload pipeline (type detection, duplicate check, thumbnail
generation). A custom thumbnail is saved as received under `posts/custom-thumbnails/`
before a thumbnail is generated from it, and stays there when generation fails and a
placeholder is used instead (`_sync_post_content` and `generate_post_thumbnail` in
`server/szurubooru/func/posts.py`). Reverse search falls back to exact matching when image
processing fails. A manual avatar is converted to PNG before it is stored; a Gravatar
change discards the fetched bytes. `POST /api/uploads` stores the bytes unchecked under a
random per-request token with a provenance record
(`server/szurubooru/func/file_uploads.py`); the content is checked only when a later
request uses the token, and a token without its record is answered as expired. The
shipped nginx configuration serves `/data/` but refuses `/data/temporary-uploads/` and
`/data/posts/custom-thumbnails/`, which no client reads. A URL the content was fetched
through is never saved as the post's source (`server/szurubooru/func/attribution.py`).

<a id="arch-url-import-design"></a>

## 6a. URL import (approved design, not implemented)

Approved in [ARC-001](DECISIONS.md#arc-001) and [SEC-001](DECISIONS.md#sec-001), as
amended after review rounds 1 and 2 ([record](reviews/T-007.md)). Until T-008 to T-017 are
implemented, §6 describes what the code does. The facts this design rests on are recorded
in [T-006](COMPLETED_TASKS.md#t-006).

### Flow

```text
<field>Url ─► site post page? ─yes─► site API (credentials bound to that origin)
                  │                       └─► original media URL ─► guarded fetch
                  │ invalid post URL on a site's post route ─► typed error, no fallback
                  │ no
                  └─► guarded fetch of the URL; with uploads:use_downloader, yt-dlp first,
                      inside its sandbox, whose only way out is the guarded proxy (SEC-001)
```

- **Guarded fetch** (`func/net.py`) is the only code that opens a connection for a
  download or a site API request, under the rules of [SEC-001](DECISIONS.md#sec-001).
- **Sources** (`func/sources/`, one module per site and a registry) turn a site post page
  URL into a resolved post: site, origin, post ID, canonical page URL, original media URL,
  the media MD5 where the site's field is documented as one, and the tags with their
  types.
- **Tag import** (`func/tag_import.py`) applies one set of rules to tags a client submits
  with types.

Resolution only decides which file is fetched. It applies where post content is fetched:
post creation, post content edits, temporary uploads and reverse search. It never adds or
changes tags by itself. Thumbnail and avatar URLs are fetched as given, through the guarded
fetch.

### Recognizing a post URL (REQ-020, REQ-021, REQ-029)

The whole submitted URL first passes the guarded fetch's URL rules (scheme, no user
information). Recognition then needs an exact host from the table, the scheme's default
port, and the site's post route. The post ID is ASCII digits without a leading zero, 1 to
12 of them. On a post route, an ID that breaks this grammar or extra path segments are a
typed error: "not a valid <site> post URL". The URL is not handled any other way. A URL on
a site host that is not on the post route is not a post URL and is handled like any other
URL. Of a recognized URL, only the host and the ID are used; the query and fragment are
dropped after these checks.

**Extension-only sites (REQ-036, T-033).** Before any site is asked, a URL on
`gelbooru.com`, `www.gelbooru.com`, `pixiv.net` or `www.pixiv.net` is refused with a
message naming the site and pointing to the companion extension. Those sites' terms
forbid automated retrieval. Their media hosts are not refused, so a direct media URL is
handled like any other. The Gelbooru resolver that T-015 built was retired with T-033.
- **Every destination is checked, not only the link.** A link import sends no request to
  these hosts wherever it is led (`sources.refuse_extension_only`): the guarded fetch
  checks the link, the URL yt-dlp prints, a site's API and media URLs, and each redirect
  target before requesting it (`check_destination`). yt-dlp's own requests are checked in
  its proxy at the connection: the host of a CONNECT request, or the authority of a plain
  request's target, both read by the guarded fetch's parser (`fetch.parse_url`; a CONNECT
  target must name its port). A plain request reaches the checked host by name too: its
  request line and every header field are checked against HTTP/1.1's syntax before any
  connection, a request with `Transfer-Encoding` or more than one `Content-Length` is
  refused, fields are forwarded in one form, and the client's `Host` fields are replaced
  by the checked authority. Only the body the request declares goes on, none without a
  `Content-Length`; the client is then no longer read while the answer comes back
  (T-035). The proxy cannot see inside a CONNECT tunnel.
- **The host is compared as DNS names it.** It arrives case-folded, in IDNA form, without
  port or user information, and a trailing root dot is ignored. So `WWW.PIXIV.NET.` and
  full-width letters are refused too.
- **Thumbnails and avatars** fetched by URL are not link imports and keep the rules of any
  other download.

**Pages no site resolves (T-033).** A URL that no resolver recognizes is fetched as
before, through yt-dlp first when the user may use it. When the result is a web page
rather than media, the import is refused with a message. "Web page" means no media
signature, and either an HTML content type or a body that starts as HTML.
- The message says page links from that host cannot be imported. For the host of a
  supported site, it says the link is not a post page instead.
- It suggests the image's own link, a file upload or the extension.
- A web page yt-dlp could not extract from gets the same message. "The video downloader
  is not available" is still reported as such.

| Site | Hosts (each its own origin) | Post route | API request, at the submitted host |
|---|---|---|---|
| Danbooru | `danbooru.donmai.us`; Safebooru: `safebooru.donmai.us`, `donmai.moe` | `/posts/<id>`, optionally ending in `/` | `/posts/<id>.json`, always at `danbooru.donmai.us` |
| yande.re | `yande.re` | `/post/show/<id>`, optionally followed by `/` and one title segment | `/post.json?tags=id:<id>&api_version=2&include_tags=1` |
| Konachan | `konachan.com`, `konachan.net`, and each with `www.` | as yande.re | as yande.re, at `konachan.com` or `konachan.net` |
| Zerochan | `www.zerochan.net`, `zerochan.net` | `/<id>` | `/<id>?json` |

API requests always use `https` at the host submitted, and a refusal is reported, never
retried at another origin. There are three exceptions:
- `zerochan.net` only redirects to `www.zerochan.net` (checked on 2026-12-09). It is asked
  there, because API requests follow no redirects.
- `www.konachan.com` and `www.konachan.net` serve the same sites as `konachan.com` and
  `konachan.net` (checked on 2026-12-10), which are asked instead. `konachan.net` is
  Konachan's safe mode: its API leaves out every post not rated safe, as its pages do.
  So the two are never swapped, and a `konachan.net` link to another post is "not found
  or not visible".
- **Safebooru** is Danbooru's safe mode: the same posts under the same numbers, showing
  only those rated general. Since T-030 ([ARC-001
  amendment](DECISIONS.md#arc-001-safebooru)), its links are asked at Danbooru's API and
  imported only when the post is rated general. Otherwise they are refused with
  "Safebooru does not show post N; it shows only posts rated general." The post keeps the
  Safebooru link as its page.

Verified on 2026-12-09 with read-only requests: Danbooru returns `file_url`, `md5` and
`tag_string_general`, `_artist`, `_copyright`, `_character` and `_meta`, and HTTP 404 for a
missing post; yande.re returns the post with `file_url`, `md5`, `status` and a `tags`
object of name to type, and an empty list for a missing post (Konachan, checked on
2026-12-10, answers the same way); Zerochan returns `full`,
`hash` and a list of tag names without types. (Gelbooru, whose resolver T-015 built and
T-033 retired, answered HTTP 401 without an API key.) Safebooru answered HTTP 403 to the
same anonymous request that Danbooru answered; T-009 checks it with the configured
identification.

**What the site allows.** The import takes only the original file that the site's answer,
for that origin and the configured account, offers. If the answer omits the original file
URL, the import fails as restricted; a page, sample, preview or other origin is never
substituted. Deleted and restricted are told apart only from the site's own fields:
Danbooru's `is_deleted` and `is_banned`, the Moebooru sites' `status` of `deleted`.
yande.re's and Konachan's APIs return nothing for a post they do not show to this account,
so an empty answer is "not found or not visible". The same resolution serves the import
preview, reverse search and post content, so they cannot disagree.

**The file.** The media URL is fetched through the guarded fetch like a typed URL
(REQ-027), without site credentials. Where the site's field is the file's MD5 (Danbooru,
yande.re and Konachan `md5`, and Zerochan's `hash`, which T-016 confirmed), the downloaded
file must match it. The file then enters the existing upload pipeline, so type checks and
duplicate detection are unchanged (REQ-023).

### Site access (REQ-025, REQ-028)

```yaml
url_import:
    tags: yes            # transfer tags and tag types (REQ-032)
    type_categories: {}  # tag type: this instance's category, e.g. {meta: faults}
    refused_networks: [] # further networks to refuse, e.g. the host's own public address
    sites:
        danbooru: {login: null, api_key: null}     # optional
        zerochan: {username: null}                 # required by Zerochan's API rules
```

- Values live only in the instance's `config.yaml`. `config.yaml.dist` carries the keys
  with empty values.
- **Binding.** A site's credentials and identification are attached only to requests to
  that site's API, over `https`, at the exact origin the API request was built for:
  Danbooru's as HTTP Basic authentication, and Zerochan's username in the User-Agent
  `<project> - <username>` that its rules require. API requests follow no redirects: a
  redirect is an unexpected answer. Media requests carry no site credentials and use the
  general User-Agent.
- A site that needs a value refuses its links with an error that says so until the value
  is configured.
- **Request limits.** One limiter in the server process keeps a minimum interval per site:
  1 s for yande.re, Konachan (both hosts together) and Zerochan (whose limit is 60 a
  minute), 0.5 s for Danbooru. A caller reserves the next free slot atomically under a
  lock and waits for it; if the wait would exceed 5 s it reserves nothing and fails as
  busy. Every API request counts, including preview requests. HTTP 429 or 503 from a site
  starts a cooldown for that site shared by all callers: until it ends, every request to
  the site fails at once with an error giving the time left. The cooldown is the site's
  `Retry-After`, or 60 s without one, at most 10 minutes. Nothing is retried
  automatically, and no anti-bot measure is worked around.

### Diagnostics (REQ-028)

Logs, error responses and exception messages carry only fixed fields: the site key or
`direct`, the post ID, the error class, the HTTP status a remote server returned, and for a
direct download the destination host name. They never carry a submitted URL, a site API
URL, a path or query, a header, or a configured value. Error responses no longer echo the
URL in an extra field; the client already knows what it submitted. The `Referer` of a
direct download is the URL's origin (`scheme://host/`); for a site's media it is the
canonical post page built from the site and ID.

**Source.** A URL content was fetched from is never stored or returned as attribution
([SEC-001](DECISIONS.md#sec-001-verification)). Each line of a `source` that is the same
URL as any the content was fetched through, redirects included, is removed. For a token,
the server compares against HMACs of those URLs recorded with that upload: each
`POST /api/uploads` request gets its own random token, file and record, and a token
without a record is answered as expired
([SEC-001](DECISIONS.md#sec-001-verification-2)). Without a `source`, a new
resolved post gets its canonical page and a direct download gets none. A content edit
without a `source` keeps the existing one; an explicit `source` needs `posts:edit:source`.

### Errors (REQ-024)

Each is an HTTP 400 with its own description, naming the site and post: not a valid post
URL; post not found, or not found or not visible where the site cannot tell; post deleted;
restricted (the site does not offer this post's original file to this origin and account);
the site refused the request (credentials missing or rejected); the site is rate limiting
or cooling down; busy; the site did not answer in time; the site's answer could not be
understood; the downloaded file does not match the site's checksum. Network failures of
any download become a `DownloadError` with a plain description in place of today's
unhandled 500, and a page yt-dlp cannot extract becomes a `DownloadError` in place of a
server configuration error.

### Tags (REQ-030, REQ-031)

Tag import happens only for names a client submits in `tags` with an entry in `tagTypes`.
Names without an entry are handled as today. A content-only edit never changes tags.

**Names.** A name with a type is trimmed, lowercased, has each run of whitespace replaced
by one underscore, and loses leading and trailing underscores. Danbooru, yande.re and
Konachan names already have this form; Zerochan's `Blue Hair` becomes `blue_hair`. A name
the instance's `tag_name_regex` then rejects is left out and reported as rejected. Names
that normalize to the same name, or that match names of the same existing tag, become one
tag, reported as merged; its type is the first known type in submission order.

**Types.** Sites' types are brought to one vocabulary. A type selects a category: the one
`url_import.type_categories` maps it to, or, for a type with no entry, the category of the
same name, compared without case. An entry that names a category the instance does not
have selects none. A type that is not known, which includes every Zerochan tag, is sent
as `null` and selects none. A resolver can mark its types as incomplete; the preview then
says so. Only the retired Gelbooru resolver did, and the field is kept for later
resolvers.

| Site | Types as the site gives them | Type used |
|---|---|---|
| Danbooru | general, artist, copyright, character, meta | the same |
| yande.re | general, artist, copyright, character, circle, faults | the same |
| Konachan | general, artist, copyright, character, style, circle | the same |
| Zerochan | none through its API | `null` |

[DATA_SOURCES](../DATA_SOURCES.md) is now this table's home and holds each site's API details.

**Rules,** for each submitted name with a type:

1. If a tag has that name among its names, the post gets that tag. The instance's
   aliases, being further names of a tag, therefore resolve differences between sites.
2. Otherwise the tag is created, in the category its type selects, or in the default
   category when it selects none. Creating needs `tags:create`, as today.
3. An existing tag moves to the category its type selects only if the user holds
   `tags:edit:category` and, checked again under a row lock in the same transaction, the
   tag is still in the default category; the move bumps the tag's version, as an ordinary
   tag edit does. Otherwise it stays and is reported.
4. A tag in any other category is never changed.

Editing a post's tags still needs `posts:edit:tags`, whether or not types are sent.

<a id="arch-implied-tags"></a>

### Implied tags (REQ-037, T-029)

Decided in [ARC-002](DECISIONS.md#arc-002). `posts.update_post_tags` gives a post the
named tags, then adds every tag implied by a named tag the post did not have before.
- `tags.get_implied_tags` follows implications breadth first and visits each tag once,
  so a cycle ends.
- Tags the post already had bring no implications, so an implied tag removed earlier is
  not added back.
- Implied tags always exist already, so adding one needs no `tags:create`. The tag-import
  report covers only the submitted tags.

Every path that sets a post's tags goes through this function: post creation, post
edits, URL import and the companion extension's uploads. Tag merges and changes to a
tag's implications do not touch posts.

The web client's tag input still adds implied tags as the user types. After a save or
a merge, the post edit page redraws the tag list from the tags the server stored
(`TagInputControl.refresh`).

### API changes, all additive (REQ-002)

- `POST /api/posts/import-preview` with `contentUrl` is new and read-only. It needs a post
  creation privilege (`posts:create:identified` or `posts:create:anonymous`). It makes the
  site API requests only, downloads no media and stores nothing. It returns
  `{"recognized": false}` for a URL that is not a post URL. For a post URL it returns the
  site, post ID and canonical page URL, and, when tag transfer is on, each tag with its
  normalized name and type. With `tags:view` it also gives, for each, whether a tag by that
  name exists, its category, and the category the rules would give it.
- `POST /api/posts` and `PUT /api/post/<id>` accept `tagTypes`, an object of tag name to
  type or `null`, for names also in `tags`. An entry for a name not in `tags` is ignored.
  This works the same whether the content comes as a URL, a token or bytes. When a request
  carries `tagTypes`, the response adds `tagImport`:
  `{"enabled": true, "created": [...], "categorized": [...], "leftInDefault": [...],
  "merged": [...], "rejected": [{"name": ..., "reason": ...}]}`, with tag names in each
  list. With tag transfer off it is `{"enabled": false}`, `tagTypes` is ignored, and the
  tags are handled as plain tags, as today.
- `GET /api/info` adds `importTags` (the setting) and `importSites` (the sites usable with
  the current configuration) to `config`. No credential appears there.
- `POST /api/uploads` returns a random per-request token in place of the content's SHA-1
  (still an opaque string), and a token without its record is answered as expired.
  Otherwise it and reverse search change only in which file a post URL fetches.
- Route privileges are unchanged. Resolvers need no new privilege.

### Upload page

When a URL is added, the page asks `POST /api/posts/import-preview`. A failure shows its
error on the row at once. For a post URL the row names the site and post and lists the
tags by type with a checkbox each, marking those that will be created when the user may
see that. Each URL row has a source field: the canonical page for a resolved post, empty
for a direct URL; the page no longer copies the URL into the source. Upload then works as
today: reverse search and post creation with the URL, adding the checked names to `tags`
with their `tagTypes` and sending the source field. The page reports `tagImport` after the upload. Nothing is staged
before the user uploads. Safety stays the user's choice; a site's rating is not imported.

### The setting (REQ-032)

`url_import.tags` is the one setting. Off, the preview returns no tags, `tagTypes` is
ignored, and the upload page shows none. The companion extension reads `importTags` from
`GET /api/info`: true, it sends its scraped tags with `tagTypes` and leaves categorizing to
the server (nekomaru-importer T-008); false, it sends neither scraped tags nor types;
absent, the instance lacks the feature and the extension uses its own option. If the info
request fails, the extension cannot know: it uploads without scraped tags or types and says
so.

<a id="arch-homepage"></a>

## 7. Homepage (current)

Route `/` is handled by `client/js/controllers/home_controller.js`, which renders
`client/js/views/home_view.js` with `client/html/home.tpl` and styles from
`client/css/home-view.styl` and `client/css/colors.styl`, and fills statistics and the
featured post from `GET /info`.

<a id="arch-build"></a>

## 8. Build, delivery and environments

| Environment | Description |
|---|---|
| Local development | An isolated instance on the development workstation: release images built from the checkout, PostgreSQL 19, its own named volumes, port bound to `127.0.0.1`, run with podman by `dev/nekomaru-dev` ([DEVELOPMENT](../DEVELOPMENT.md); OPS-001). |
| Production | One self-hosted instance running upstream's published `latest` images built from the baseline commit. Changing it is a maintainer action (AGENTS §7). |

Continuous integration (`.github/workflows/run-unit-tests.yml`, T-005) runs on
GitHub-hosted Ubuntu runners for pushes to `main`, pull requests and manual dispatch. Its
jobs build the server's `testing` image and run the suite without network, build the
server image and run the operations tool's tests in it without network, build the client
image, and lint Nekomaru's own Python tooling. It has read-only repository access, uses no
secrets, pins third-party actions to commit hashes and publishes nothing. Upstream's
workflow that published images to its Docker Hub account was removed.

Releases ([OPS-002](DECISIONS.md#ops-002), T-040) are semantic versions, released by an
annotated tag `vMAJOR.MINOR.PATCH` on `main`. `.github/workflows/release.yml` runs only
for such a tag, and only while a repository ruleset forbids moving or deleting release
tags: it checks the tag, runs the server suite, builds both release images with the
version, commit and commit date, and publishes them to `ghcr.io/kottmans/nekomaru-server`
and `ghcr.io/kottmans/nekomaru-client` under the version (never `latest`). Each image is
pushed only after the tag is found unmoved and the registry, asked with the run's token,
answers that the version does not exist; after both pushes each version must name what
the run pushed, and only then are the digests recorded in the run's summary. It is the
packages' only writer, uses the repository's own token, for packages only, and no
third-party action. Base images are
pinned by digest, Python packages by version and the client's packages by its lockfile,
and the client's build date and compressed files come from the commit, so a rebuild of a
release gives the same packages and client files. Production refers to the images by
digest.

A release reaches production by [DEPLOYMENT](../DEPLOYMENT.md) (T-041): the new instance
runs from `deploy/docker-compose.yml` in a directory of its own, beside the old one,
with a database restored from a dump into PostgreSQL 19 and a copy of the media store,
so the old instance's database and media are never written and a rollback is starting
it again. Before anything is written, the procedure proves its own directories lie
outside the old stores, under any name, and every later write first checks they are
still the ones it made. The old database is stopped for the whole window and dumped from
a copy in a container without network. Compose runs on one verified Docker daemon, with only the new
instance's project, file and settings, and only creates containers, after its resolved
configuration and the host paths it names are checked; its binds never create a missing
source. Each container is checked before it starts (its project, image, mounts, network
and published address). Until the maintainer accepts, the new database and API run as
the closed window's services, with no network at all: the database has none and the API
shares only its loopback. The checks before acceptance go through a copy of the client,
also without network. At acceptance the production containers, with the client on the
address read from the old client's saved ports, take over the same data, each started
only after the checks before it pass. Before the backup, and again before a rollback reopens, the
procedure checks that nothing but the old instance can reach its stores; a rollback acts
only on the containers and records the window made. `ops/deployment-check.py` proves the copies: a manifest of every file with its
owner, permissions and SHA-256, closed by an end record, and every table's row count with
a digest of its rows, compared before and after.

<a id="arch-testing"></a>

## 9. Testing architecture

The server suite (pytest with xdist, about 70 test modules) runs inside the Dockerfile's
`testing` stage against a throwaway PostgreSQL started by `testing.postgresql`. Tests that
need the internet (`tests/func/test_net.py`) are skipped unless `TEST_NET` is set, so the
URL downloader has no offline coverage at the baseline. The client has no automated tests.
Commands and gates are in [TESTING](TESTING.md).

<a id="arch-proposed"></a>

## 10. Planned changes

- **NEKO-002 (design approved):** URL import as designed in
  [§6a](#arch-url-import-design), implemented by T-008, T-009, T-017 and T-014 to T-016.
- **NEKO-001 (not approved):** homepage and theme changes within the existing client
  architecture, after the maintainer approves design concepts.
