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
| Account record | User name, optional e-mail, password hash and salt, rank, avatar style, creation time and last login time | `server/szurubooru/model/user.py` |
| Attribution | Posts, comments, scores, favorites and edit snapshots record the acting user | `server/szurubooru/model/` |
| Browser storage | An `auth` cookie holding user name and token, set by script (so readable by page scripts), kept for the session or 365 days when "remember me" is chosen; `localStorage` holds display settings | `client/js/api.js`, `client/js/models/settings.js` |
| Gravatar | The default avatar style for new accounts. Every viewer's browser requests `gravatar.com/avatar/<MD5 of e-mail, or of user name>`, giving Gravatar the viewer's address and a stable hash of the user | `server/szurubooru/func/users.py` (`get_avatar_url`) |
| URL downloads | The remote site receives the server's address, the configured user agent and a `Referer` equal to the URL | `server/szurubooru/func/net.py` |
| Webhooks | Each configured webhook receives every snapshot, including the acting user's serialized data | `server/szurubooru/func/snapshots.py` |
| Server log | One line per request with method, URL and user name, to standard output | `server/szurubooru/middleware/request_logger.py` |
| nginx log | Client address, request line and status for every request, to standard output | `client/nginx.conf.docker` |
| Account deletion | Allowed for the account itself (`users:delete:self`, `regular`) and administrators. Posts, comments and snapshots stay with the author cleared (`ON DELETE SET NULL`); the user's tokens are deleted. Handling of the user's scores and favorites is not verified. | `server/szurubooru/api/user_api.py`, model foreign keys |

**Unknown here, set by the deployment:** container log retention, database and media
backups and their retention, logs kept by the access proxy, and any SMTP configuration
(password reset by e-mail is unavailable without it).

<a id="arch-url-download"></a>

## 6. URL download path (current)

Any upload parameter named `<field>Url` (for example `contentUrl`) is downloaded by the
server instead of being read from the request (`Context.get_file` in
`server/szurubooru/rest/context.py`). The caller needs only the privilege of the endpoint
itself (`uploads:create`, `posts:create:*`). `net.download`
(`server/szurubooru/func/net.py`):

1. If the caller has `uploads:use_downloader`, runs `yt-dlp --get-url` on the URL and, on
   success, downloads the URL it prints instead. On failure it remembers the error.
2. Opens the URL with `urllib.request.urlopen`, with the configured `user_agent` and a
   `Referer` equal to the URL, reading in chunks until `max_dl_filesize`.
3. If yt-dlp failed and the result is not a recognized media type, raises the yt-dlp
   error: "Could not extract content location from URL."

The result enters the normal upload pipeline (type detection, duplicate check, thumbnail
generation). Known weaknesses of this path at the baseline (no scheme or destination
checks, unvalidated redirects, no timeouts, no `--` before the yt-dlp URL) are listed in
`SECURITY.md` and are the subject of NEKO-002.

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
| Local development | An isolated instance on the development workstation with its own database and media volume, run with rootless podman. Defined by `T-003`. |
| Production | One self-hosted instance running upstream's published `latest` images built from the baseline commit. Changing it is a maintainer action (AGENTS §7). |

Upstream CI (`.github/workflows/`) runs the server test suite and publishes images to
upstream's Docker Hub account. GitHub Actions are disabled in this fork until `T-005`
replaces the publishing workflow. Nekomaru's own image names, registry and versioning are
decided in Phase 5; until then nothing is published.

<a id="arch-testing"></a>

## 9. Testing architecture

The server suite (pytest with xdist, about 70 test modules) runs inside the Dockerfile's
`testing` stage against a throwaway PostgreSQL started by `testing.postgresql`. Tests that
need the internet (`tests/func/test_net.py`) are skipped unless `TEST_NET` is set, so the
URL downloader has no offline coverage at the baseline. The client has no automated tests.
Commands and gates are in [TESTING](TESTING.md).

<a id="arch-proposed"></a>

## 10. Proposed changes (not approved)

- **NEKO-002:** a source-aware URL resolver in front of the download step, starting with
  Danbooru post URLs resolved through the official JSON API, plus destination, redirect,
  scheme, time and size validation for every outbound fetch. The design is produced by
  `T-007` for maintainer approval before implementation.
- **NEKO-001:** homepage and theme changes within the existing client architecture,
  after the maintainer approves design concepts.
