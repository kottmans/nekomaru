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
| Server-side request forgery through `contentUrl` and other `…Url` upload parameters ([upstream #792](https://github.com/rr-/szurubooru/issues/792)) | Any account that can upload can make the server request arbitrary URLs: loopback and private-network addresses, cloud metadata, any scheme `urllib` supports (including `file:`), with redirects followed. `POST /api/uploads` stores whatever it fetched, with no type check, at `/data/temporary-uploads/<token>.dat`, returns the token, and nginx serves that path without application authentication, so the uploader can read the response back: internal HTTP responses, and local files the server process can read, including `config.yaml` with the server secret. | NEKO-002 (T-008) |
| No time limit on URL downloads or on the yt-dlp subprocess | A slow or endless response ties up a server worker. | NEKO-002 (T-008) |
| URL passed to yt-dlp without a `--` separator | A value beginning with `-` is read as a yt-dlp option. | NEKO-002 (T-008) |
| Media files are served without authentication; their names derive from the server secret ([upstream PR #580](https://github.com/rr-/szurubooru/pull/580)) | Anyone who can reach `/data/` and knows a file name can fetch it. Every image URL reveals an HMAC of a known value under the secret, so a weak secret can be recovered offline; the secret then yields every media URL and removes its protection of password hashes. | Open; depends on secret strength. Changing the secret changes every computed media name, but no code renames the stored files, so every media lookup breaks until a migration renames them. It also invalidates passwords stored as Argon2id or legacy SHA-256 hashes, which include the secret; legacy SHA-1 hashes do not. Rotation therefore needs a planned migration. |
| The login token is kept in an `auth` cookie set by script, so page scripts can read it. Cookie lifetime and token expiry differ: the cookie becomes a 365-day cookie once the client restores a session, while the server-side token expires after 365 days only when "remember me" was chosen and is otherwise issued without an expiration (an authorized token edit can add one later) | Any script injected into the client could copy the token. A copied token authenticates as the user for as long as the server accepts it: while it is enabled and not expired. A token issued without an expiration stays valid until it is disabled, deleted or given an expiration. | Inherited upstream design; documented ([ARCHITECTURE §5a](docs/project/ARCHITECTURE.md#arch-personal-data)). |
| `GET /info` needs no authentication | Exposes post count, disk usage, instance name and the privilege map; the featured post only with `posts:view:featured`. | Accepted upstream behavior; must not grow (REQ-013). |
| E-mail password reset: new passwords come from the non-cryptographic `random` module (about 34 bits), and when `domain` is unset the e-mailed link is built from the request's `Origin` or `Referer` header | Generated passwords are weaker than they look. With `domain` unset, anyone who can reach the reset endpoint can request a reset for a user with a forged header, so the e-mailed link points at another host; if the user follows it, the token reaches that host and redeeming it returns a new password for the account. Both apply only when e-mail delivery (`smtp`) is configured. | Open; not applicable without `smtp`. Depends on production configuration ([UPSTREAM](docs/UPSTREAM.md#configuration-checks)). |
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
