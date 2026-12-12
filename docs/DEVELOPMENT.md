# DEVELOPMENT.md — Nekomaru

**Purpose:** Setting up a workstation, running the isolated development instance, and the
day-to-day commands.
**Owner:** Implementer (commands and prerequisites); Documentation Maintainer (wording)
**Last updated:** 2026-12-11
**Last verified:** 2026-12-09 on Fedora with rootless podman 5.8.9: `reset --yes`, `init`,
`up`, `seed` and `smoke` from empty volumes, smoke test 15 of 15 passing, `down` and `up`
keeping data, plus the safety checks recorded in [T-003](project/COMPLETED_TASKS.md#t-003).
**Update when:** Prerequisites, commands or the development instance change.

Required checks and review policy are in [TESTING](project/TESTING.md); this file only
repeats the commands for convenience.

## Prerequisites

- Linux with rootless **podman** 5. Fedora with SELinux enforcing is the tested setup.
- **python3** (standard library only) for `dev/nekomaru-dev`, and **git**.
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

`dev/nekomaru-dev` runs an instance only on the workstation: PostgreSQL 19 (the version
production moves to, T-012), the API server and the client, built from this checkout as
**release images**, with their own named volumes. The web port is bound to `127.0.0.1` only. It
never uses production data or connects to a production instance.

```bash
dev/nekomaru-dev init     # once: generates dev/local/ (secret, DB password, accounts)
dev/nekomaru-dev up       # build images from the checkout and start new containers
dev/nekomaru-dev seed     # create dev-admin and dev-user, upload synthetic images
dev/nekomaru-dev smoke    # 15 checks; exits non-zero on any failure
```

Then open <http://127.0.0.1:8180/>. Account names and passwords are in
`dev/local/credentials.json`. Use `init --port N` on the first `init` for another port.

| Command | Effect |
|---|---|
| `status` | Project name and the state of each container and volume |
| `logs` | Last 50 lines of each container |
| `down` | Remove the containers and network; database and media are kept |
| `reset --yes` | Remove the containers, network and this checkout's two data volumes |

`dev/local/` is ignored by Git and holds every generated secret: `config.yaml` (server
configuration from `dev/config.yaml.template`, with a generated secret), `db.env`,
`credentials.json` and `settings.json` (the port). The directory must be a real directory
owned by you with mode 0700, and each file a regular file owned by you with its expected
mode (0644 for `config.yaml`, 0600 for the others); every command refuses otherwise.
Files are created with their final modes and never overwritten. To change the port
later: `down`, edit `port` in `dev/local/settings.json` and the port in `domain` in
`dev/local/config.yaml`, then `up`.

**PostgreSQL 19 since 2026-12-10.** An instance created before then kept its database in
`<project>-database`, under PostgreSQL 11. It was moved with a dump and restore: every
table's row count matched (T-012). The tool no longer uses or removes that volume.

**Starting that database again is an isolated check, not a way back.** No copy of the
media was taken at the move, and PostgreSQL 19 has written to the media volume since. The
old database must never share it. It would list files that have since been replaced or
deleted, and its uploads would reuse post IDs that PostgreSQL 19 has already given out.
The same ID gives the same file paths, so such an upload would overwrite the newer post's
files for good. The check therefore gets a media volume of its own:

1. Run `down`. Nothing below mounts or changes `<project>-database-pg19` or
   `<project>-media`, so the current database and its media stay together. For a copy
   outside podman, export both now, while nothing runs: `podman --remote=false volume
   export <project>-database-pg19 -o <file>`, and the same for `<project>-media`.
2. Check that the old volume holds the old cluster: `podman --remote=false run --rm
   --network none -v <project>-database:/v:ro docker.io/library/postgres:11-alpine cat
   /v/PG_VERSION` prints `11`.
3. Change four settings together in `dev/nekomaru-dev`:

   | Setting | PostgreSQL 19 (current) | PostgreSQL 11 check |
   |---|---|---|
   | `VOLUMES["database"]` | `f"{PROJECT}-database-pg19"` | `f"{PROJECT}-database"` |
   | `VOLUMES["media"]` | `f"{PROJECT}-media"` | `f"{PROJECT}-media-pg11"` |
   | `POSTGRES_IMAGE` | `"docker.io/library/postgres:19.0-alpine3.25"` | `"docker.io/library/postgres:11-alpine"` |
   | `POSTGRES_DATA` | `"/var/lib/postgresql"` | `"/var/lib/postgresql/data"` |

   Images before version 18 keep the cluster in `/var/lib/postgresql/data`; mounted
   anywhere else, the old image starts a new, empty cluster.
4. Run `up`. It creates `<project>-media-pg11`, empty and labelled for this checkout. The
   old posts are listed without their files. The server upgrades the old database to the
   current schema; to keep it as it was at the move, export `<project>-database` before
   this step.

To finish, run `down`, put the four settings back and run `up`. With the check's
settings, `reset --yes` deletes `<project>-database` and `<project>-media-pg11`, never
the current pair. To delete the check's volumes once they are no longer wanted: `podman
--remote=false volume rm <project>-database <project>-media-pg11`.

On 2026-12-11 these steps were followed with a labelled copy of the old volume in place of
the volume itself. The server started on PostgreSQL 11.22 with its own empty media
volume, upgraded the copy to the current schema and passed the smoke test 15 of 15. Its
uploads took post IDs 185 and 186, which PostgreSQL 19 had already given out, and went to
the check's media volume. Afterwards the current database and media volumes held the same
files with the same contents as before, and PostgreSQL 19 passed the smoke test again.

**Safeguards.**

- Each checkout has its own project, `nekomaru-dev-<hash of its dev/ path>`. Its
  containers (`<project>-sql`, `-server`, `-client`), volumes (`<project>-database-pg19`,
  `-media`), network and images carry that name, and the containers, volumes and network
  carry labels naming the project, the checkout path and their role.
- Every podman call uses the local rootless engine (`--remote=false`, with remote-engine
  variables such as `CONTAINER_HOST` removed). No compose tool is involved.
- Before changing anything, each command checks every expected name: a container,
  volume or network that exists under one of those names without this checkout's labels,
  or a container labelled for the project under another name, stops the command. Volumes
  must also be local volumes without options at podman's own storage path. Only podman's
  "does not exist" answer counts as absent; any other error from a lookup stops the
  command.
- Containers join the network and mount volumes by name, so `up` proves the network and
  both volumes exist and are this checkout's immediately before starting each container.
- Containers and the network are removed by their verified IDs. Podman removes volumes
  only by name: `reset` proves both volumes in one check before deleting either.
- One command of this tool runs at a time per checkout (a lock in `dev/local/`). The lock
  does not stop other programs from using podman meanwhile.
- `seed` and `smoke` fix the verified client container and port at the start, recheck
  both before every request that carries credentials, and stop if either changed. They
  never follow HTTP redirects.

**What the smoke test checks:** the client page loads; the client publishes the port on
loopback only; signed-out requests for posts, tags, pools, comments and users are refused;
the regular user's API request authenticates and lists posts; a file upload succeeds and
its media is served; an exact duplicate is rejected; a direct media URL upload succeeds;
and every post it created in this run is deleted afterwards, even when a check fails with
an ordinary error. A failed deletion does not stop the others. If the target can no
longer be trusted (a refusal), or the run is interrupted or stopped, no further request
is sent, including deletions. The summary always lists any post of the run that remains. Its
upload images are random, so they never collide with seeded or earlier posts. Its posts
carry the source `nekomaru-dev smoke run <id>` so they are recognizable; that label is
never used to decide a deletion. If a post with the fixture image already exists (for
example, left by an interrupted run), smoke leaves it untouched and the URL check fails,
naming the post: delete it or run `reset --yes`, then retry.

**What it does not check:** authentication uses HTTP Basic on API requests; the browser
sign-in form and the login-token lifecycle are not exercised. The URL upload makes the
instance download a small image from upstream's repository at the baseline commit on
GitHub, so it needs internet access; it is the only check that leaves the workstation.

### Working on code

Run `dev/nekomaru-dev up` after changing code: it rebuilds the images (a server-only
change takes seconds; the client build takes under a minute), replaces all three
containers, and verifies that server and client run the new images. Data persists across
`up` and `down`.

The instance uses release images rather than upstream's `docker-compose.dev.yml`, which
bind-mounts the source tree for live reload, and drives podman directly rather than
through podman-compose. See [OPS-001](project/DECISIONS.md#ops-001).

### Known problems

- **502 "Failed to connect to szurubooru REST API" after the server restarts on its
  own.** nginx in the client resolves the server's address once at start, and a restarted
  server container can get a new address. Run `dev/nekomaru-dev up`, which starts the
  client after the server is healthy.
- **Media volume ownership.** While a named volume is empty, rootless podman gives it to
  the user of every container that mounts it. `up` mounts the media volume into the
  server with `:U`, creates the server's `posts` directory as the server's user before
  the client starts, and mounts it into the client read-only with `nocopy`. If uploads
  fail with `Permission denied: '/data/posts'`, run `dev/nekomaru-dev up` again.
- **A start fails or takes too long.** `up` waits up to 2 minutes for the database and 5
  minutes for the server, stops at once if either container exits, and points to `logs`.

## Pinned versions

The release images are pinned ([OPS-002](project/DECISIONS.md#ops-002)): base images by
digest in `server/Dockerfile` and `client/Dockerfile`, Python packages by exact version in
`server/Dockerfile`, and the client's packages by `client/package-lock.json` (`npm ci`).
To update one, at a release:

- **A base image:** read the digest of the tag's index, and write the tag and the digest
  together, as the Dockerfile has them.

  ```sh
  skopeo inspect --raw docker://docker.io/library/alpine:3.22.8 | sha256sum
  ```

- **A Python package:** change its version, and those of any dependency the new version
  needs that Alpine does not provide; build the image, and list what it installed with
  `python3 -c 'import importlib.metadata as m; …'` in a container of it.
- **Then** run both server suites and the development instance's smoke test (TESTING §2).

yt-dlp is pinned too, so a site change that breaks it is fixed by a release that updates
it, not by a rebuild.

## Tests and lint

Commands are in [TESTING §2](project/TESTING.md#commands): the server suite in the
Dockerfile's testing stage, the release image builds, and the pinned lint tools in
throwaway containers. `dev/nekomaru-dev` itself is checked with black, isort and flake8 at
79 columns.

## Conventions

Work rules, roles and Git policy are in [AGENTS.md](../AGENTS.md). Code follows upstream's
style; the upstream relationship and sync procedure are in [UPSTREAM](UPSTREAM.md).
