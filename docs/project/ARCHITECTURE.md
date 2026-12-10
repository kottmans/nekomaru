# ARCHITECTURE.md — Nekomaru

**Purpose:** The current approved technical design and its boundaries.
**Owner:** Planner · **Maintainer:** Sean Kottman
**Last updated:** 2026-12-09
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
`users:edit:*:avatar`). `net.download` (`server/szurubooru/func/net.py`):

1. If the caller has `uploads:use_downloader`, runs `yt-dlp --get-url` on the URL and, on
   success, downloads the URL it prints instead. On failure it remembers the error.
2. Opens the URL with `urllib.request.urlopen`, with the configured `user_agent` and a
   `Referer` equal to the URL, reading in chunks until `max_dl_filesize`.
3. If yt-dlp failed and the result is not a recognized media type, raises the yt-dlp
   error: "Could not extract content location from URL."

What happens to the result depends on the handler. Post content enters the normal upload
pipeline (type detection, duplicate check, thumbnail generation). A custom thumbnail is
saved as received under `posts/custom-thumbnails/` before a thumbnail is generated from
it, and stays there when generation fails and a placeholder is used instead
(`_sync_post_content` and `generate_post_thumbnail` in `server/szurubooru/func/posts.py`).
Reverse search falls back to exact matching when image processing fails. A manual avatar
is converted to PNG before it is stored; a Gravatar change discards the fetched bytes.
`POST /api/uploads` stores the bytes unchecked as a temporary upload
(`server/szurubooru/func/file_uploads.py`) at `/data/temporary-uploads/<sha1>.dat` and
returns the SHA-1 as the token; the content is checked only when a later request uses the
token. The shipped nginx configuration serves `/data/`, custom thumbnails and temporary
uploads included, without an application check; who can reach it in a deployment also
depends on any access proxy in front. Known weaknesses of this path at the baseline (no
scheme or destination checks, unvalidated redirects, no timeouts, no `--` before the
yt-dlp URL, fetched data kept unchecked where it can be read back) are listed in
`SECURITY.md` and are the subject of NEKO-002.

<a id="arch-url-import-design"></a>

## 6a. URL import (approved design, not implemented)

Approved in [ARC-001](DECISIONS.md#arc-001) and [SEC-001](DECISIONS.md#sec-001). Until
T-008 to T-017 are implemented, §6 describes what the code does. The facts this design
rests on are recorded in [T-006](TASKS.md#t-006).

### Flow

```text
<field>Url ──► recognized post page? ──yes──► site API ──► original file + tags with types
                     │ no
                     └──► as today: yt-dlp (with uploads:use_downloader), then the URL itself

every outbound request above ──► guarded fetch (SEC-001)
```

- **Guarded fetch** (`func/net.py`) is the only code that opens a connection for a
  download. It enforces the rules in [SEC-001](DECISIONS.md#sec-001).
- **Sources** (`func/sources/`, one module per site and a registry) turn a recognized post
  page URL into a resolved post: site, post ID, page URL, original media URL, the file's
  MD5 where the site gives it, and the post's tags with their types.
- **Tag import** (`func/tag_import.py`) applies one set of rules to imported tags, whether
  the server resolved them or a client submitted them.

Resolution applies where a post's content is fetched: post creation, post content edits,
temporary uploads and reverse search. Thumbnail and avatar URLs are fetched as given,
through the guarded fetch. A recognized URL never goes to yt-dlp or to a fetch of the page
itself: if its resolver fails, the request fails with that resolver's error.

### Recognized URLs (REQ-020, REQ-021, REQ-029)

Only these exact host names, with `http` or `https`. The post ID is 1 to 12 digits.
Everything else in the URL is ignored, including search terms. A URL on one of these hosts
that is not a post page is not recognized and is handled as today. The API is always
called over `https` at the first host listed.

| Site | Hosts | Post page | API request |
|---|---|---|---|
| Danbooru | `danbooru.donmai.us`, `safebooru.donmai.us` | `/posts/<id>` | `/posts/<id>.json` |
| yande.re | `yande.re` | `/post/show/<id>`, optionally followed by a title | `/post.json?tags=id:<id>&api_version=2&include_tags=1` |
| Gelbooru | `gelbooru.com` | `/index.php` with `page=post`, `s=view` and `id=<id>` | `/index.php?page=dapi&s=post&q=index&json=1&id=<id>`, then `…&s=tag&q=index&json=1&names=<tags>` for the tag types |
| Zerochan | `www.zerochan.net`, `zerochan.net` | `/<id>` | `/<id>?json` |

Verified on 2026-12-09 with read-only requests: Danbooru returns `file_url`, `md5` and
`tag_string_general`, `_artist`, `_copyright`, `_character` and `_meta`, and HTTP 404 for a
missing post; yande.re returns the post with `file_url` and `md5` and a `tags` object of
name to type, and an empty list for a missing post; Zerochan returns `full`, `hash` and a
list of tag names without types (whether `hash` is the file's MD5 is checked in T-016);
Gelbooru answers HTTP 401 without an API key, so its response format and tag type codes
are taken from its documentation until T-015 verifies them with an account.

The media URL a site returns is fetched through the guarded fetch like a URL a user typed
(REQ-027), with the post page as `Referer`. When the site gives an MD5, the downloaded
file must match it. The file then enters the existing upload pipeline, so type checks and
duplicate detection are unchanged (REQ-023).

### Site access (REQ-025, REQ-028)

```yaml
url_import:
    tags: yes            # transfer tags and tag types (REQ-032)
    type_categories: {}  # tag type: this instance's category, e.g. {meta: faults}
    sites:
        danbooru: {login: null, api_key: null}     # optional
        gelbooru: {user_id: null, api_key: null}   # required by Gelbooru's API
        zerochan: {username: null}                 # required by Zerochan's API rules
```

- Values live only in the instance's `config.yaml`. `config.yaml.dist` carries the keys
  with empty values.
- Requests identify the software with the configured `user_agent`, or a default naming
  Nekomaru. Zerochan's rule is a User-Agent of the form `<project> - <username>`; without
  a configured username Zerochan links are refused with an error that says so. Gelbooru
  links are refused the same way without its key. Danbooru's credentials are optional and
  sent as HTTP Basic authentication.
- Gelbooru's documentation puts its key in the query string. A site API URL is therefore
  never logged and never returned: logs and errors name the site and carry the URL the
  user submitted.
- Each site has a minimum interval between requests, kept by one limiter in the server
  process: 1 s for yande.re, Gelbooru and Zerochan (whose limit is 60 a minute), 0.5 s for
  Danbooru. A request that would wait more than 5 s fails as busy. HTTP 429 or 503 from a
  site fails the import with an error that includes the site's `Retry-After` when given.
  Nothing is retried automatically, and no anti-bot measure is worked around.

### Errors (REQ-024)

Each is an HTTP 400 with its own description, naming the site and post: post not found;
post deleted; the site does not give this post's file to this account (restricted); the
site refused the request (credentials missing or rejected); the site is rate limiting;
the site did not answer in time; the site's answer could not be understood; the
downloaded file does not match the site's checksum. Network
failures of any download become a `DownloadError` with a plain description in place of
today's unhandled 500, and a page yt-dlp cannot extract becomes a `DownloadError` in place
of a server configuration error.

### Tags (REQ-030, REQ-031)

**Names.** Every imported name is trimmed, lowercased, and has each run of whitespace
replaced by one underscore, then loses leading and trailing underscores. Danbooru,
yande.re and Gelbooru names already have this form; Zerochan's `Blue Hair` becomes
`blue_hair`. A name the instance's `tag_name_regex` rejects is left out and reported.

**Types.** Sites' types are brought to one vocabulary. A type selects a category: the one
`url_import.type_categories` maps it to, or, for a type with no entry, the category of the
same name, compared without case. The mapping lets an instance whose categories have
other names, or fewer categories, say where each type goes; with no mapping, same-named
categories work unconfigured. An entry that names a category the instance does not have
selects none.

| Site | Types as the site gives them | Type used |
|---|---|---|
| Danbooru | general, artist, copyright, character, meta | the same |
| yande.re | general, artist, copyright, character, circle, faults | the same |
| Gelbooru | tag, artist, copyright, character, metadata (numeric codes 0, 1, 3, 4, 5) | general, artist, copyright, character, meta |
| Zerochan | none through its API | none |

T-017 moves this table to `docs/DATA_SOURCES.md`, which becomes its home.

**Rules,** for each name and type:

1. If a tag has that name among its names, the post gets that tag. The instance's
   aliases, being further names of a tag, therefore resolve differences between sites.
2. Otherwise the tag is created, in the category its type selects, or in the default
   category when the type selects none or is unknown. Creating needs `tags:create`, as
   today, which already allows choosing a category.
3. An existing tag still in the default category moves to the category its type selects
   only if the user holds `tags:edit:category`. Otherwise it stays and is reported.
4. A tag in any other category is never changed.

The response to a post creation or edit that carried types lists the tags created, the
tags categorized, and the tags left in the default category.

### API changes, all additive (REQ-002)

- `POST /api/uploads` with a recognized `contentUrl` also returns `import`: the site,
  post ID and page URL, and, when tag transfer is on, each tag with its normalized name,
  its type, whether a tag by that name exists and in which category, and the category
  rule 2 or 3 would give it.
- `POST /api/posts` and `PUT /api/post/<id>` accept `tagTypes`, an object of tag name to
  type for names also in `tags`. The rules above apply to those names. It is ignored when
  tag transfer is off.
- `GET /api/info` adds `importTags` (the setting) and `importSites` (the sites usable with
  the current configuration) to `config`. No credential appears there.
- The privilege of each route is unchanged. Resolvers need no new privilege: anyone who
  may submit a URL on a route may submit a recognized one.

### Upload page

When a URL is added, the client sends it to `POST /api/uploads` and keeps the returned
token, so the file is fetched once instead of twice. A failure shows its error on the row
at once. For a resolved post the row names the site and post and lists the tags by type,
each with a checkbox, marking those that will be created. Uploading then uses the token
for the duplicate search and the post, sends the checked names as `tags` with their
`tagTypes`, and keeps the submitted URL as the source. After the upload the page reports
how many tags were created and how many were left in the default category. Safety stays
the user's choice; a site's rating is not imported.

### The setting (REQ-032)

`url_import.tags` is the one setting. Off, the server returns no tags for a resolved post
and ignores `tagTypes`, and the upload page shows none. The companion extension reads
`importTags` from `GET /api/info`: on an instance that reports it, the extension follows
it, sends its scraped tags with `tagTypes` and leaves categorizing to the server
(nekomaru-importer T-008); on an instance that does not, it uses its own option.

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
| Local development | An isolated instance on the development workstation: release images built from the checkout, PostgreSQL 11, its own named volumes, port bound to `127.0.0.1`, run with podman by `dev/nekomaru-dev` ([DEVELOPMENT](../DEVELOPMENT.md); OPS-001). |
| Production | One self-hosted instance running upstream's published `latest` images built from the baseline commit. Changing it is a maintainer action (AGENTS §7). |

Continuous integration (`.github/workflows/run-unit-tests.yml`, T-005) runs on
GitHub-hosted Ubuntu runners for pushes to `main`, pull requests and manual dispatch. Its
jobs build the server's `testing` image and run the suite without network, build the
server image and run the operations tool's tests in it without network, build the client
image, and lint Nekomaru's own Python tooling. It has read-only repository access, uses no
secrets, pins third-party actions to commit hashes and publishes nothing. Upstream's
workflow that published images to its Docker Hub account was removed. Nekomaru's own
image names, registry and versioning are decided in Phase 5.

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
