# Nekomaru

Nekomaru is a self-hosted image board for a small private collection, built on
[szurubooru](https://github.com/rr-/szurubooru). It keeps everything szurubooru does
(tagging, search, pools, duplicate detection, comments, a privilege system and a JSON REST
API) and adds the features its own instance needs.

## Status

**Early setup. Nekomaru currently behaves exactly like upstream szurubooru** at commit
`2c4686b8`; the work so far is documentation, a recorded baseline and development tooling.
Current state and active work: [STATUS](docs/project/STATUS.md).

Planned, not implemented:

- **URL import from Danbooru.** Pasting a Danbooru post URL on the upload page fails
  upstream because the page is behind anti-bot protection. Nekomaru will resolve such URLs
  through Danbooru's official API and protect every server-side download against reaching
  internal network resources (upstream issue
  [#792](https://github.com/rr-/szurubooru/issues/792)).
- **Its own homepage and visual identity**, within the existing client architecture.

## Running it

Nekomaru publishes no images yet. Its code is upstream's at the baseline, so upstream's
[installation guide](doc/INSTALL.md) applies. Development setup will be documented in
`docs/DEVELOPMENT.md` (task T-003).

## Repository layout

| Path | Contents |
|---|---|
| `server/` | Python API server (waitress, SQLAlchemy, Alembic) |
| `client/` | Browser client, built with browserify and served by nginx |
| `doc/` | Upstream documentation: [installation](doc/INSTALL.md), [REST API](doc/API.md) |
| `docs/` | Nekomaru documentation |

## Documentation

| Question | Where |
|---|---|
| What must it do? | [Requirements](docs/project/REQUIREMENTS.md) |
| How is it built? | [Architecture](docs/project/ARCHITECTURE.md) |
| Why was it built this way? | [Decisions](docs/project/DECISIONS.md) |
| What is underway? | [Status](docs/project/STATUS.md), [tasks](docs/project/TASKS.md), [plan](docs/project/IMPLEMENTATION_PLAN.md) |
| How is it tested and reviewed? | [Testing](docs/project/TESTING.md) |
| How does it relate to upstream? | [Upstream](docs/UPSTREAM.md) |
| How do I report a vulnerability? | [Security](SECURITY.md) |

The companion browser extension is
[nekomaru-importer](https://github.com/kottmans/nekomaru-importer).

## License and credits

Nekomaru is a modified version of szurubooru, © the szurubooru contributors, and is
distributed under the [GNU General Public License v3](LICENSE.md). Modifications by Sean
Kottman began on 2026-12-09; the commit history and [docs/UPSTREAM.md](docs/UPSTREAM.md)
identify every change relative to upstream.
