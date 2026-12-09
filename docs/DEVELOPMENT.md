# DEVELOPMENT.md — Nekomaru

**Purpose:** Setting up a workstation, running the isolated development instance, and the
day-to-day commands.
**Owner:** Implementer (commands and prerequisites); Documentation Maintainer (wording)
**Last updated:** 2026-12-09
**Last verified:** 2026-12-09 on Fedora with rootless podman 5.8.9 and podman-compose
1.6.0: `reset --yes`, `init`, `up`, `seed` and `smoke` from empty volumes, smoke test 15 of
15 passing, plus the safety checks recorded in [T-003](project/TASKS.md#t-003).
**Update when:** Prerequisites, commands or the development instance change.

Required checks and review policy are in [TESTING](project/TESTING.md); this file only
repeats the commands for convenience.

## Prerequisites

- Linux with rootless **podman** 5 and **podman-compose** 1.6 or later. Fedora with
  SELinux enforcing is the tested setup.
- **python3** (standard library only) for `dev/nekomaru-dev`, **git**, and `ss`
  (iproute).
- About 2 GB of disk for images; internet access for image builds and for the smoke
  test's URL upload.

## Repository setup

```bash
git clone git@github.com:kottmans/nekomaru.git
cd nekomaru
git remote add upstream https://github.com/rr-/szurubooru.git
git remote set-url --push upstream DISABLED   # upstream is fetch-only
git config user.email "<your GitHub no-reply address>"   # the repository is public
```

## Development instance

`dev/` defines an instance that runs only on the workstation: PostgreSQL 11 (as in
production), the API server and the client, built from this checkout as **release
images**, with their own named volumes. The web port is bound to `127.0.0.1` only. It
never uses production data or connects to a production instance.

```bash
dev/nekomaru-dev init     # once: generates dev/local/ (secret, DB password, accounts)
dev/nekomaru-dev up       # build images from the checkout and (re)start
dev/nekomaru-dev seed     # create dev-admin and dev-user, upload synthetic images
dev/nekomaru-dev smoke    # 15 checks; exits non-zero on any failure
```

Then open <http://127.0.0.1:8180/>. Account names and passwords are in
`dev/local/credentials.json`. Use `init --port N` on the first `init` for another port.

Always use `dev/nekomaru-dev`, not podman-compose directly; `dev/compose.yml` refuses to
run without the values the tool supplies.

| Command | Effect |
|---|---|
| `status` | Project name, container health and the published address |
| `logs` | Last 50 lines of each service |
| `down` | Stop; database and media are kept |
| `reset --yes` | Stop and delete this checkout's two data volumes |

`dev/local/` is ignored by Git and holds every generated secret: `config.yaml` (server
configuration from `dev/config.yaml.template`, with a generated secret), `db.env`,
`credentials.json` and `settings.json` (the port). The directory must be a real directory,
owned by you, mode 0700; every command refuses otherwise. Files are created with their
final modes and never overwritten. To change the port later: `down`, edit `port` in
`dev/local/settings.json` and the port in `domain` in `dev/local/config.yaml`, then `up`.

**Safeguards.** Each checkout gets its own project, `nekomaru-dev-<hash of its path>`, so
containers, images and volumes of different checkouts never mix, and `COMPOSE_*`
variables are ignored. Every podman call, including those podman-compose makes through
`dev/podman-local`, uses the local rootless engine (`--remote=false`, with remote-engine
variables removed). Before running the bootstrap, changing volume ownership, deleting
volumes or sending credentials, the tool checks that the containers carry this checkout's
compose labels, that the volumes are this project's local volumes, and that the published
port belongs to this project's client. It never follows HTTP redirects.

**What the smoke test checks:** the client page loads; the client publishes the port on
loopback only; signed-out requests for posts, tags, pools, comments and users are refused;
the regular user's API request authenticates and lists posts; a file upload succeeds and
its media is served; an exact duplicate is rejected; a direct media URL upload succeeds;
and every post it created is deleted, even when a check fails. Its upload images are
random, so they never collide with seeded or earlier posts, and a fixture post left by an
interrupted run is removed first.

**What it does not check:** authentication uses HTTP Basic on API requests; the browser
sign-in form and the login-token lifecycle are not exercised. The URL upload makes the
instance download a small image from upstream's repository at the baseline commit on
GitHub, so it needs internet access; it is the only check that leaves the workstation.

### Working on code

Run `dev/nekomaru-dev up` after changing code: it rebuilds the images (a server-only
change takes seconds; the client build takes under a minute), recreates all three
containers so they run the new images, and verifies that they do. Data persists across
`up` and `down`.

The instance uses release images rather than upstream's `docker-compose.dev.yml`, which
bind-mounts the source tree for live reload. Under rootless podman with SELinux, that
needs relabelled source directories, user-namespace mapping and a host copy of the
client's `node_modules`; release images avoid all three and match what production runs.
See [OPS-001](project/DECISIONS.md#ops-001).

### Known problems

- **502 "Failed to connect to szurubooru REST API" after the server restarts on its
  own.** nginx in the client resolves the server's address once at start, and a restarted
  server container can get a new address. Run `dev/nekomaru-dev up`, which recreates the
  client after the server is healthy.
- **`Permission denied: '/data/posts'`.** The media volume must belong to the server's
  unprivileged user. `up` sets this after every start, because podman-compose drops the
  `:U` volume option; run `dev/nekomaru-dev up` again.
- **`Permission denied: 'config.yaml'`.** `dev/local/config.yaml` must be mode 0644
  inside the 0700 folder; `init` creates it that way.
- **A start takes longer than expected or fails.** `up` waits up to 2 minutes for the
  database and 5 minutes for the server, then stops with a message; see `logs`.

## Tests and lint

Commands are in [TESTING §2](project/TESTING.md#commands): the server suite in the
Dockerfile's testing stage, the release image builds, and the pinned lint tools in
throwaway containers. `dev/nekomaru-dev` itself is checked with black, isort and flake8 at
79 columns.

## Conventions

Work rules, roles and Git policy are in [AGENTS.md](../AGENTS.md). Code follows upstream's
style; the upstream relationship and sync procedure are in [UPSTREAM](UPSTREAM.md).
