# Security policy — Nekomaru

**Purpose:** Vulnerability reporting, security expectations and known weaknesses.
**Owner:** Planner · **Maintainer:** Sean Kottman
**Last updated:** 2026-12-09
**Update when:** A weakness is found or fixed, a reporting route changes, or a release
changes the supported versions.

## Supported versions

Nekomaru has no release yet. Only `main` is maintained. Until Nekomaru publishes images,
deployments run upstream szurubooru, and upstream's security status applies.

## Reporting a vulnerability

Please do not open a public issue or pull request. Report privately through GitHub's
**Security → Report a vulnerability** form on this repository. Include the affected
commit, steps to reproduce and the impact you observed.

A weakness that also exists in upstream szurubooru affects other instances. Upstream has
no private reporting channel; tell us in the report whether you have contacted upstream,
so disclosure can be coordinated.

## Security model

Nekomaru is built for a private instance with a small number of known accounts, reached
through an authenticating access proxy. The code must still be safe without that proxy:
accounts are trusted with content, not with the server's network position or files.

- Authorization is enforced by the server on every endpoint
  ([ARCHITECTURE §4](docs/project/ARCHITECTURE.md#arch-trust)). The client is never an
  enforcement point.
- No feature may add an anonymous bypass, a public data endpoint or a proxy exclusion
  (`docs/project/REQUIREMENTS.md` REQ-011).
- Any URL the server fetches, whether typed by a user or returned by another service, is
  validated before connecting (REQ-026, REQ-027).

## Known weaknesses at the baseline

These exist in upstream szurubooru at `2c4686b8` and therefore in the current production
deployment.

| Weakness | Impact | Status |
|---|---|---|
| Server-side request forgery through `contentUrl`, `thumbnailUrl`, `avatarUrl` and other `…Url` parameters ([upstream #792](https://github.com/rr-/szurubooru/issues/792)) | Every route that accepts a `…Url` parameter makes the server fetch it, with no check on scheme (`file:` included), destination (loopback, private networks, cloud metadata) or redirects. Each route applies only its own privilege: `uploads:create` for temporary uploads; `posts:create:*` for new posts; `posts:edit:content` and `posts:edit:thumbnail` for edits; `posts:reverse_search`; and `users:create:*` or `users:edit:*:avatar` for avatars. What happens to the fetched data differs by route. Post content is type-checked and manual avatars are converted before storage; a Gravatar change discards the data; reverse search falls back to exact matching when image processing fails. Two routes keep fetched bytes unchecked in media storage, which the shipped nginx configuration serves without an application check: temporary uploads (`uploads:create`) and custom post thumbnails (`posts:create:*`, `posts:edit:thumbnail`), whose original bytes stay stored even when thumbnail processing fails. An account holding one of those privileges that can reach the media route can therefore read back fetched data, including internal responses and local files readable by the server process. Differing errors from the other routes reveal which internal addresses answer. | Mitigated in T-008 (2026-12-09), pending the maintainer's combined review: every download goes through the guarded fetch, which accepts only `http` and `https` without user information, refuses non-public destinations after DNS resolution and on every redirect, and pins the connection to the checked address; yt-dlp runs in a sandbox whose only way out is a proxy applying the same checks; the shipped nginx refuses the temporary-upload and custom-thumbnail stores. Fetched bytes can still be stored unchecked there, but only from public addresses. ([SEC-001](docs/project/DECISIONS.md#sec-001)) |
| No time limit on URL downloads or on the yt-dlp subprocess | A slow or endless response ties up a server worker. | Mitigated in T-008, pending review: one deadline per download (120 s) covers DNS, connecting, TLS, the body and redirects; DNS runs in a bounded pool; the yt-dlp sandbox is killed at 60 s. |
| URL passed to yt-dlp without a `--` separator | A value beginning with `-` is read as a yt-dlp option. | Fixed in T-008, pending review: the URL follows `--`, must pass the fetch rules first, and yt-dlp ignores configuration files. |
| Media files are served without authentication; their names derive from the server secret ([upstream PR #580](https://github.com/rr-/szurubooru/pull/580)) | Anyone who can reach `/data/` and knows a file name can fetch it. Every image URL reveals an HMAC of a known value under the secret, so a weak secret can be recovered offline; the secret then yields every media URL and removes its protection of password hashes. | Open; depends on secret strength. Changing the secret changes the names of post content files, generated thumbnails and custom thumbnails until the stored files are renamed, and invalidates passwords stored as Argon2id or legacy SHA-256 hashes, which include the secret; legacy SHA-1 hashes do not. Rehearsed rotation procedure and tool: [OPERATIONS](docs/OPERATIONS.md#rotate-secret) (T-013). |
| The login token is kept in an `auth` cookie set by script, so page scripts can read it. Cookie lifetime and token expiry differ: the cookie becomes a 365-day cookie once the client restores a session, while the server-side token expires after 365 days only when "remember me" was chosen and is otherwise issued without an expiration (an authorized token edit can add one later) | Any script injected into the client could copy the token. A copied token authenticates as the user for as long as the server accepts it: while it is enabled and not expired. A token issued without an expiration stays valid until it is disabled, deleted or given an expiration. | Inherited upstream design; documented ([ARCHITECTURE §5a](docs/project/ARCHITECTURE.md#arch-personal-data)). |
| `GET /info` needs no authentication | Exposes post count, disk usage, instance name and the privilege map; the featured post only with `posts:view:featured`. | Accepted upstream behavior; must not grow (REQ-013). |
| Password-reset completion (`POST /password-reset/<user>`) needs no privilege and no mail delivery. It accepts a token derived from the server secret and the user's password salt, which stays valid until the user's password changes, and returns a new password | Whoever holds or can derive a user's token can take over that account. The token stays unguessable only while the server secret is strong and private. Disabling `smtp` stops reset mails but does not close this endpoint. | Open. Mitigated by a strong `secret` ([configuration checks](docs/UPSTREAM.md#configuration-checks)); no code change scheduled. |
| Reset passwords come from the non-cryptographic `random` module (about 34 bits) | Every completed reset issues a password weaker than it looks, with or without mail delivery. | Open. Users should change a generated password at once; a cryptographic generator is not scheduled. |
| With `domain` unset, the e-mailed reset link takes its origin from the request's `Origin` or `Referer` header | A reset mail can carry a link to a host other than the instance, exposing the reset token there. Applies only when reset mails are sent (`smtp` configured). | Open until `domain` is confirmed as the instance's HTTPS address ([configuration checks](docs/UPSTREAM.md#configuration-checks)). |
| A failed webhook call writes the full webhook URL to the server log (`func/net.py:_post_to_webhook`) | A webhook URL that carries a secret token, as Discord's do, ends up in the log, contrary to REQ-028. Applies only when `webhooks` is configured. | Open; not applicable without webhooks. Depends on production configuration ([UPSTREAM](docs/UPSTREAM.md#configuration-checks)). |

## Secrets and private data

- The server `secret` must be long and randomly generated. It is never committed, logged
  or shared.
- `config.yaml`, `.env` files, database dumps, media and tokens are never committed
  (`.gitignore` covers `config.yaml` and `.env`).
- Documentation and tests use placeholders and synthetic data; no production host name,
  domain, address, path, account name or e-mail appears in the repository.
- Logs and error messages must not contain passwords, tokens or credentials embedded in
  URLs.

## Dependencies

Released images pin their dependencies, including yt-dlp, which upstream installs unpinned.
Updates are deliberate changes with a stated reason and the full test suite.
