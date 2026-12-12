# DEPLOYMENT.md — Nekomaru

**Purpose:** Deploying a Nekomaru release to production, with its backup and rollback.
**Owner:** Planner
**Last updated:** 2026-12-11
**Update when:** A release changes how it is deployed, or the procedure is rehearsed again.

This is the Phase 5 maintenance window ([T-010's plan](project/TASKS.md#t-010)): production
moves from upstream's images on PostgreSQL 11 to a Nekomaru release on PostgreSQL 19
([T-012](project/TASKS.md#t-012)), and the server secret is rotated
([OPERATIONS](OPERATIONS.md#rotate-secret)). The maintainer runs every step. Names in
angle brackets are placeholders: `<server>`, `<client>` and `<database>` are the old
instance's containers, `<new>` the new instance's directory, `<backup>` a private folder
for this window's records, and `<tools>` the folder with this repository's files copied
to the host. Write these three as absolute paths: commands run from other directories, and
Docker takes a bare name after `-v` for a volume of that name. `<old media path>` is the
host path behind the old server's `/data`.

**How it stays reversible.** The new instance is built beside the old one, in a directory
of its own: a new database directory, restored from a dump of the old database, and a
copy of the media store, checked file by file. Nothing the old instance uses is changed.
Until you accept the new instance, going back is stopping the new containers and starting
the old ones ([Rolling back](#rolling-back)). Whatever was written to the new instance
after it reopened is then not in the old one.

<a id="before"></a>

## Before the window

**What you need.**
- The release's two image digests, from its release run's summary
  ([RELEASE](RELEASE.md)), and a PostgreSQL 19 image by digest: 19.1 or later in
  production (T-012).
- `deploy/docker-compose.yml`, `deploy/env.example`, `ops/deployment-check.py` and
  `ops/secret-rotation.py` from this repository, in `<tools>` on the host, readable by
  everyone (mode 644): containers read them as their own users.
- Docker with Compose v2 (`docker compose version`), bash and GNU `readlink`.
- An x86-64 host: releases are built for `linux/amd64` only. `docker info --format
  '{{.Architecture}}'` must print `x86_64`.
- Room for the database dump, a copy of the media store, and the secret rotation's
  recovery point, which copies the new database and the media store once more. Compare
  `du -sh` of the old media store and database directory with `df -h` of their file
  system.
- If the release's packages are private: `docker login ghcr.io` with a token that may
  only read packages.

**Find the old instance.** Note the three containers' names, the exact images they run
(by ID), the host paths behind the server's `/data` and behind the database's data
mount, the database user and name, the client's published address, and the Compose
project the containers belong to, if any. A server that sets no `POSTGRES_DB` uses a
database named after its user.

```sh
docker ps -a --format '{{.Names}}\t{{.Image}}\t{{.Status}}\t{{.Ports}}'
docker inspect --format '{{.Name}} {{.Image}}' <server> <client> <database>
docker inspect --format '{{index .Config.Labels "com.docker.compose.project"}}' <server>
docker inspect --format '{{range .Mounts}}{{.Source}} -> {{.Destination}}{{println}}{{end}}' \
  <server> <database>
docker inspect --format '{{range .Config.Env}}{{println .}}{{end}}' <server> \
  | grep -E '^(POSTGRES_(USER|DB|HOST|PORT)|THREADS)='
docker port <client>
docker exec <database> psql -U <user> -d <database name> -Atc \
  'SHOW server_version' -c 'SELECT version_num FROM alembic_version'
```

The address the client publishes is the one your access proxy reaches; the new client
must publish exactly the same, which step 7 checks against `<backup>/ports-old.txt`,
written below.

The database must be PostgreSQL 11 at migration `5b5c940b4e78`, the baseline
([DEC-002](project/DECISIONS.md#dec-002)); otherwise stop and ask. The release's
migration adds a unique index on post checksums ([T-010](project/TASKS.md#t-010)), which
a duplicate would block. This read-only count must print `0`:

```sh
docker exec <database> psql -U <user> -d <database name> -Atc \
  'SELECT count(*) FROM (SELECT checksum FROM post GROUP BY checksum HAVING count(*) > 1) AS d'
```

**Prepare.** Work in bash, in a protected session: the dump, the manifests and the
secrets are private. Pull the release's images and check what they are.

```sh
umask 077
mkdir -m 700 <backup>
mkdir -m 755 <new>
docker pull <server image>
docker pull <client image>
docker pull <postgres image>
docker inspect --format \
  '{{index .Config.Labels "org.opencontainers.image.version"}} {{index .Config.Labels "org.opencontainers.image.revision"}}' \
  <server image> <client image>
```

Define two helpers. Both run `ops/deployment-check.py` with the new server image, without
network: `manifest` lists a directory's files with their owners, permissions and
SHA-256; `deploycheck` runs any other command, reading `<backup>` at `/backup`.

```sh
manifest() {
  docker run --rm --network none --log-driver none --user 0 -v "$1":/data:ro \
    -v <tools>/deployment-check.py:/opt/deployment-check.py:ro \
    --entrypoint python3 <server image> /opt/deployment-check.py manifest /data
}
deploycheck() {
  docker run --rm --network none --log-driver none --user 0 -v <backup>:/backup:ro \
    -v <tools>/deployment-check.py:/opt/deployment-check.py:ro \
    --entrypoint python3 <server image> /opt/deployment-check.py "$@"
}
deploycheck count-query > <backup>/count.sql
docker port <client> > <backup>/ports-old.txt
```

<a id="steps"></a>

## Steps

Stop at any step whose check fails, and follow [Rolling back](#rolling-back).

Run the window as root, in one shell if you can. In a new shell, define the helpers of
[Before the window](#before) again. Every block that runs Compose starts with `cd <new>`
and an `unset` of the variables `.env` sets, so it also works in a new shell. Compose
prefers a variable exported in the shell to `.env`'s, and upstream's `.env` uses the
same names, so an exported `MOUNT_DATA` would give the new instance the old media store.

1. **Close the old instance.** Record the three containers' restart policies, retry
   limits included, then set each to `no`, so that a reboot cannot start them. Stop the
   client, then the server; the database keeps running for the dump. If your access
   proxy can admit only you, you may restrict it now.

   ```sh
   docker inspect --format \
     '{{.Name}} {{or .HostConfig.RestartPolicy.Name "no"}} {{.HostConfig.RestartPolicy.MaximumRetryCount}}' \
     <client> <server> <database> > <backup>/old-restart-policies.txt
   docker update --restart=no <client> <server> <database>
   docker stop <client> <server>
   docker inspect --format '{{.Name}} {{.State.Running}}' <client> <server> <database>
   ```

   Check: the client and the server report `false`, the database `true`.

2. **Record and dump the old database, then stop it.** The counts give every table's
   rows; the dump is PostgreSQL's custom format.

   ```sh
   docker exec -i <database> psql -U <user> -d <database name> -At -v ON_ERROR_STOP=1 \
     < <backup>/count.sql > <backup>/counts-old.txt
   docker exec <database> psql -U <user> -d <database name> -Atc \
     'SELECT version_num FROM alembic_version' > <backup>/migration-old.txt
   docker exec <database> pg_dump -U <user> -Fc <database name> > <backup>/database.dump \
     && echo 'dump complete'
   docker exec -i <database> pg_restore --list < <backup>/database.dump | grep -c 'TABLE DATA'
   wc -l < <backup>/counts-old.txt
   docker stop <database>
   docker inspect --format '{{.Name}} {{.State.Running}}' <client> <server> <database>
   ```

   Check: the dump printed `dump complete`; `migration-old.txt` says `5b5c940b4e78`; the
   dump lists a `TABLE DATA` entry for every table, so the two numbers are equal (23 at
   the baseline); and all three containers report `false`.

3. **Copy the media store** into the new instance's directory, as root so that owners
   and permissions are kept, and prove the copy exact. The path is resolved first: if it
   is a link, `cp` would copy the link, and the new instance would use the old store.

   ```sh
   old_media=$(readlink -e <old media path>)
   echo "$old_media"
   if [ -e <new>/data ]; then echo 'a copy exists already'; else cp -a "$old_media" <new>/data; fi
   [ -d <new>/data ] && [ ! -L <new>/data ] && echo 'the copy is a directory'
   stat -c '%d:%i %n' "$old_media" <new>/data
   manifest "$old_media" > <backup>/media-old.txt
   manifest <new>/data > <backup>/media-new.txt
   deploycheck compare-manifests /backup/media-old.txt /backup/media-new.txt
   ```

   Check: `$old_media` names the real directory; the copy is a directory; the two `stat`
   lines differ before their names; the comparison ends with `entries: identical`. Keep
   `media-old.txt`: it describes the old store for a rollback. To repeat this step, first
   remove `<new>/data` as root: `cp` would copy into it, and Docker creates a missing
   directory it is asked to mount, so a failed `manifest` can leave one.

4. **Set up the new instance and restore the database into PostgreSQL 19.** Copy the
   compose file, the settings and the old configuration into `<new>`, and fill in
   `.env`: the release's digests, PostgreSQL 19's, the old instance's database user,
   password and name, its `THREADS` and `BASE_URL`, and the address the old client
   published. Start only the database, then restore the dump.

   ```sh
   cd <new>
   cp <tools>/docker-compose.yml .
   cp <tools>/env.example .env     # then fill it in
   cp -p <old config.yaml> config.yaml
   mkdir -m 755 database
   unset COMPOSE_FILE $(sed -n 's/^\([A-Za-z_][A-Za-z0-9_]*\)=.*/\1/p' .env)
   docker compose config --quiet
   grep -n '<' .env
   docker compose ps -aq
   docker compose up --no-start sql
   docker inspect --format '{{.Name}}{{range .Mounts}} {{.Source}}{{end}}' $(docker compose ps -aq)
   docker compose up -d sql
   ready=no
   for i in $(seq 1 60); do
     docker compose exec -T sql pg_isready -q -h 127.0.0.1 -U <user> -d <database name> \
       && { ready=yes; break; }
     sleep 2
   done; echo "database ready: $ready"
   docker compose exec -T sql pg_restore -U <user> -d <database name> --exit-on-error \
     --single-transaction < <backup>/database.dump && echo 'restore complete'
   docker compose exec -T sql psql -U <user> -d <database name> -c 'ANALYZE'
   docker compose exec -T sql psql -U <user> -d <database name> -At -v ON_ERROR_STOP=1 \
     < <backup>/count.sql > <backup>/counts-restored.txt
   deploycheck compare-counts /backup/counts-old.txt /backup/counts-restored.txt
   ```

   `database` must be readable by everyone (mode 755) despite the session's `umask`: the
   PostgreSQL image creates its data directory inside it as root, then runs as its own
   user, which must pass through it. The data directory itself is private (mode 700).

   Then add the release's settings to the copied `config.yaml`, keeping its owner and
   permissions; the server takes everything else from its defaults
   (`server/config.yaml.dist` of the release):
   - `name: Nekomaru`, the name the pages show;
   - under `url_import`, `sites`, `zerochan`, your Zerochan `username`, which Zerochan's
     API rules require; without it Zerochan links are refused. Danbooru's `login` and
     `api_key` are optional;
   - under `url_import`, `refused_networks`, any address of this host or its network that
     reaches services you do not want URL imports to reach, such as the host's own public
     address ([SEC-001](project/DECISIONS.md#sec-001)). Private and loopback addresses
     are refused already.

   Check: `docker compose config --quiet` prints nothing (every setting is filled in), and
   `grep` finds no `<` left from the template; the project name, `COMPOSE_PROJECT_NAME`
   in `.env`, differs from the old instance's project, and `docker compose ps -aq`
   prints nothing before the first `up`: Compose would otherwise take over the old
   containers, which upstream's file gives the same service names; the database's
   container mounts `<new>/database` and nothing else; the database is
   ready, after its first-start setup (the wait asks over TCP, which that setup does not
   open); the restore prints `restore complete`; the comparison ends with
   `tables: identical`. If the restore fails, nothing of it was kept: run
   `docker compose down`, empty `<new>/database` as root, and start this step again
   from `up -d sql`.

5. **Start the Nekomaru server, still closed.** It applies the release's migrations as
   it starts. Create the client's container without starting it: the secret rotation
   that follows starts it.

   ```sh
   cd <new>
   unset COMPOSE_FILE $(sed -n 's/^\([A-Za-z_][A-Za-z0-9_]*\)=.*/\1/p' .env)
   docker compose up --no-start server client
   docker inspect --format '{{.Name}}{{range .Mounts}} {{.Source}}{{end}}' $(docker compose ps -aq)
   docker compose up -d server
   docker cp <tools>/secret-rotation.py "$(docker compose ps -q server)":/tmp/secret-rotation.py
   docker compose exec -T server python3 /tmp/secret-rotation.py wait-ready 300
   docker compose exec -T sql psql -U <user> -d <database name> -Atc \
     'SELECT version_num FROM alembic_version'
   docker compose exec -T sql psql -U <user> -d <database name> -At -v ON_ERROR_STOP=1 \
     < <backup>/count.sql > <backup>/counts-migrated.txt
   deploycheck compare-counts /backup/counts-old.txt /backup/counts-migrated.txt
   docker compose exec -T server python3 /tmp/secret-rotation.py verify
   docker compose exec -T server python3 -c "import json, urllib.request; \
   c = json.load(urllib.request.urlopen(urllib.request.Request('http://127.0.0.1:6666/info', \
   headers={'Accept': 'application/json'})))['config']; \
   print(c['name'], c['videoDownloader'], c['importSites'])"
   docker compose ps -a
   ```

   Check: before the server starts, its container mounts `<new>/data` and
   `<new>/config.yaml`, the client's `<new>/data`, and the database's still
   `<new>/database`; the wait ends ready; the migration is the release's last (`9c3f6a1e2d47` for
   1.0.0); the counts are still identical (its migrations add an index and a column,
   not rows); `verify` reports `content files missing: 0` and
   `generated thumbnails missing: 0`; the server reports the name you set, and lists
   `zerochan` among its import sites when its username is set; and the client is
   created, not running.

   The second value says whether the video downloader runs. It runs in a sandbox that
   needs the container to be allowed to create user namespaces, which Docker's default
   seccomp profile may refuse ([SEC-001](project/DECISIONS.md#sec-001)). If it says
   `False`, the server's log names the reason; every other import still works, and links
   that need the video downloader are refused with a clear message. Allowing the sandbox
   (a seccomp profile that permits it) widens what the container may do: decide it
   separately, not during the window.

6. **Rotate the server secret** on the new instance: follow
   [OPERATIONS](OPERATIONS.md#rotate-secret) from its step 1, in a backup folder of its
   own. Its `<client>`, `<server>` and `<database>` are the new containers
   (`docker compose ps -a`, run as in step 5), its server image is the release's, and its host paths are
   `<new>/data` and `<new>/database`; run it as root, since its checks read the new
   database's private directory. Its step 1 finds the client already stopped; its
   step 15 starts the client, which reopens the instance; its step 17 gives the new
   containers back their restart policy, `unless-stopped`.

7. **Check through the access proxy.** In a fresh private window, sign in, open the
   post list and several posts, their media and a tag; then the companion extension. In
   `<new>`, `docker compose ps` lists the three containers running,
   `docker compose logs server` shows no error, and the new client publishes exactly the
   old address, so the access proxy stays the only way in:

   ```sh
   cd <new>
   unset COMPOSE_FILE $(sed -n 's/^\([A-Za-z_][A-Za-z0-9_]*\)=.*/\1/p' .env)
   docker port "$(docker compose ps -q client)" | diff - <backup>/ports-old.txt && echo 'same address'
   ```

8. **Accept, later.** Keep the old containers, stopped with restart policy `no`, the old
   database and media directories, and `<backup>` until you accept the new instance.
   Then remove the old containers and, after a retention period of your choosing, the
   old directories and `<backup>`.

<a id="rolling-back"></a>

## Rolling back

Before you accept the new instance, from any step. Before step 3 the old stores were
neither read nor copied: skip the comparisons of step 2 below.

1. **Stop the new instance**, keeping it for a later look; set its policies to `no`.

   ```sh
   cd <new>
   unset COMPOSE_FILE $(sed -n 's/^\([A-Za-z_][A-Za-z0-9_]*\)=.*/\1/p' .env)
   docker compose stop
   docker update --restart=no $(docker compose ps -aq)
   ```

2. **Check that the old stores are as they were**, before anything of the old instance
   writes again: the media store while the old server is still stopped, then the
   database, started alone.

   ```sh
   manifest "$(readlink -e <old media path>)" > <backup>/media-rollback.txt
   deploycheck compare-manifests /backup/media-old.txt /backup/media-rollback.txt
   docker start <database>
   for i in $(seq 1 60); do docker exec <database> pg_isready -q && break; sleep 2; done
   docker exec -i <database> psql -U <user> -d <database name> -At -v ON_ERROR_STOP=1 \
     < <backup>/count.sql > <backup>/counts-rollback.txt
   deploycheck compare-counts /backup/counts-old.txt /backup/counts-rollback.txt
   docker exec <database> psql -U <user> -d <database name> -Atc \
     'SELECT version_num FROM alembic_version'
   ```

   Check: both comparisons end with `identical`, and the migration is `5b5c940b4e78`.

3. **Start the old server and client**, and give the three their recorded policies.

   ```sh
   docker start <server>
   docker start <client>
   while read -r name policy count; do
     if [ "$policy" = on-failure ] && [ "$count" -gt 0 ]; then
       policy="on-failure:$count"
     fi
     docker update --restart="$policy" "${name#/}"
   done < <backup>/old-restart-policies.txt
   ```

   Check: sign in through the access proxy with the old password, and open several posts.

<a id="rehearsal"></a>

## Rehearsal record

Rehearsed end to end twice on 2026-12-11 (T-041), forward and back. The first run used
a throwaway instance set up as production is: upstream's published images
(`szurubooru/server` and `szurubooru/client` `latest`, revision `2c4686b8`) on
`postgres:11-alpine`, started with upstream's `docker-compose.yml` and an `.env`, with
synthetic data across 20 of the 23 tables (12 posts of four image types, a custom
thumbnail, notes, relations, comments, votes, favourites, a pool, a featured post, an
avatar, tag categories and implications).
The new instance used release images built from T-040's commit as version 1.0.0,
published to a throwaway local registry and pulled by digest, and
`postgres:19.0-alpine3.25` by digest. The commands ran as written, with podman standing
in for Docker and podman-compose for Docker Compose, and `podman unshare` for root.

| Step | Result |
|---|---|
| Before the window | PostgreSQL 11.22 at `5b5c940b4e78`; no duplicate checksums; images labelled `1.0.0` and the commit |
| 1–2. Close, record, dump | restart policies recorded and set to `no`; 23 tables, 162 rows; 23 `TABLE DATA` entries; all three stopped |
| 3. Copy the media | 31 entries, 26 files: `entries: identical` |
| 4. Restore into 19 | PostgreSQL 19.0; `tables: identical`, 162 rows |
| 5. Nekomaru server | migrations to `a26be277dcfd`, then `9c3f6a1e2d47`; counts identical; `verify` found every file; client created, not started |
| 6. Secret rotation | OPERATIONS steps 1–17 as written: `dbcheck` printed `PG_VERSION 19` and `database layout covered`; plan and apply with 0 conflicts; identical inventories and `verify` reports; the old password refused and the new one accepted; every old media link 404, every new one 200; policies `unless-stopped` again |
| 7. Checks | 12 posts, all 24 media files, a tag and a pool; an upload, a content edit (the old file gone, the new one served) and a deletion |
| Rolling back | the new containers stopped with policy `no`; the old media store and database `identical` to before the window, at `5b5c940b4e78`; the old client and server signed in with the old password and served all 24 media files; the recorded policies restored |

It found three faults, all corrected before the run recorded above:
- `mkdir database` under the session's `umask 077` made a directory that PostgreSQL 19's
  own user cannot pass through, so the database never started; step 4 now creates it
  with mode 755.
- OPERATIONS's `dbcheck` required `PGDATA` itself to be a mount, which is not so from
  PostgreSQL 18; it now accepts `PGDATA` inside the mount, and was rehearsed on both
  layouts.
- The rotation tool's `verify` failed on Nekomaru's server: [T-042](project/TASKS.md#t-042).

Negative checks: a copy of the media store made without root was reported `DIFFERENT`
in all 31 entries, its owners having changed; `dbcheck` refused a PostgreSQL 19
container with a mount inside `PGDATA`, and one whose data came from another host path.

**Second run**, the same day, after a review of this page corrected it. Every command
block of steps 1–7 and of [Rolling back](#rolling-back), and OPERATIONS's rotation, was
taken from the pages and run unchanged, on a new throwaway instance set up as above
except that `<old media path>` was a symbolic link to the media store. It added the
release's settings at step 4, which the first run did not have.

| Step | Result |
|---|---|
| 1–2. Close, record, dump | policies recorded: `no` for server and client, whose policy upstream's compose file leaves unset, `unless-stopped` for the database; `dump complete`, 23 `TABLE DATA` entries |
| 3. Copy the media | the link resolved to the media store; `the copy is a directory`, with its own device and inode; 31 entries `identical` |
| 4. Restore into 19 | `database ready: yes`, `restore complete`; `tables: identical`, 162 rows |
| 5. Nekomaru server | migrations to `9c3f6a1e2d47`; counts identical; `verify` found every file; the server reported `Nekomaru`, `True` and `danbooru`, `yandere`, `konachan` and `zerochan` |
| 6. Secret rotation | as in the first run: `PG_VERSION 19`, 0 conflicts, identical inventories and reports, old links 404 and new ones 200, policies `unless-stopped` |
| 7. Checks | `same address`; 12 posts, all 24 media files; an upload, a content edit and a deletion |
| Rolling back | the old media store and database `identical` to before the window, at `5b5c940b4e78`; the recorded policies restored; the old password and all 24 media files served |

It ran each block in a shell of its own, and found one more fault: step 5's Compose
commands relied on step 4's `cd <new>`, found no compose file and failed. Step 5 now
starts with `cd <new>`.
Controls: step 3 as first written copied the symbolic link, not the media store, and
the manifest check refused the copy (`lists no top directory`).

**After the second run,** another reading found two more faults:
- A variable exported in the shell, such as upstream's `MOUNT_DATA`, overrides `.env`'s.
  Each block that runs Compose now clears those variables, and steps 4 and 5 show the
  containers' mounts before anything starts.
- Step 3's check passed a copy that was never made. It now looks for a directory, and
  step 3 no longer copies into an earlier copy.

The changed lines were run with podman-compose, not in a third full run. With
`MOUNT_DATA`, `MOUNT_SQL` and the project's name exported, containers created without
the `unset` mounted the old media store and database, as the `inspect` line showed.
With it, every mount was under `<new>`. Step 3 copied through a link and declined to
copy a second time. Given a mistyped path, it printed no `the copy is a directory`, and
the comparison refused.

### Known limits

- Rehearsed with podman and podman-compose, not Docker and Docker Compose, and without
  the access proxy or the companion extension. That Docker Compose prefers an exported
  variable to `.env`'s comes from its documentation; podman-compose did the same.
- Synthetic data, not a copy of production's: that rehearsal needs the maintainer's
  recorded decision (T-012, AGENTS §7).
- The images came from a local registry, not from the release workflow and GitHub's
  registry, which run only for a release tag.
- PostgreSQL 19.0, where production uses 19.1 or later.
- Whether production's Docker lets the video downloader's sandbox start is learnt at
  step 5; podman's rootless runtime does.
