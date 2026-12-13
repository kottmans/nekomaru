# DEPLOYMENT.md — Nekomaru

**Purpose:** Deploying a Nekomaru release to production, with its backup and rollback.
**Owner:** Planner
**Last updated:** 2026-12-12
**Update when:** A release changes how it is deployed, or the procedure is rehearsed again.

This is the Phase 5 maintenance window ([T-010's plan](project/TASKS.md#t-010)): production
moves from upstream's images on PostgreSQL 11 to a Nekomaru release on PostgreSQL 19
([T-012](project/TASKS.md#t-012)), and the server secret is rotated
([OPERATIONS](OPERATIONS.md#rotate-secret)). The maintainer runs every step. Names in
angle brackets are placeholders:
- `<server>`, `<client>` and `<database>` are the old instance's containers;
- `<new>` is the new instance's directory, `<backup>` a private folder for this window's
  records, and `<tools>` the folder with this repository's files copied to the host. Write
  these three as absolute paths without symbolic links: commands run from other
  directories, Docker takes a bare name after `-v` for a volume of that name, and the
  checks compare paths as written;
- `<old media path>` is the host path behind the old server's `/data`, and
  `<old database path>` the host path behind the old database's data mount;
- `<check port>` is a free port on the host that your access proxy does not reach, and
  `<old address>` the address and port the old client publishes, such as
  `127.0.0.1:8080`.

**How it stays reversible.** The new instance is built beside the old one, in a directory
of its own: a new database directory, restored from a dump of the old database, and a
copy of the media store, checked file by file. Nothing the old instance uses is changed,
and step 1 checks that nothing else can write to its stores during the window. The new
client first publishes only a check address, which the access proxy does not reach, so
users stay out while you check the new instance. Until you reopen at step 9, going back
is stopping the new containers and starting the old ones ([Rolling back](#rolling-back)),
and loses nothing. Reopening is the decision to accept: from then on users write to the
new instance, and going back would discard what they wrote.

<a id="before"></a>

## Before the window

**What you need.**
- The release's two image digests, from its release run's summary
  ([RELEASE](RELEASE.md)), and a PostgreSQL 19 image by digest: 19.1 or later in
  production (T-012).
- `deploy/docker-compose.yml`, `deploy/env.example`, `ops/deployment-check.py` and
  `ops/secret-rotation.py` from this repository, in `<tools>` on the host, readable by
  everyone (mode 644): containers read them as their own users.
- Docker with Compose v2 (`docker compose version`), bash, and GNU `readlink` and
  `find`.
- An x86-64 host: releases are built for `linux/amd64` only. `docker info --format
  '{{.Architecture}}'` must print `x86_64`.
- Room for the database dump, a copy of the media store, and the secret rotation's
  recovery point, which copies the new database and the media store once more. Compare
  `du -sh` of the old media store and database directory with `df -h` of their file
  system.
- If the release's packages are private: `docker login ghcr.io` with a token that may
  only read packages.
- For the browser check before reopening, an SSH connection to the host that may forward
  a port (`ssh -L`). Without one, step 8 checks from the host alone.

**Find the old instance.** Note the three containers' names, the exact images they run
(by ID), the host paths behind the server's `/data` and behind the database's data
mount, the database user and name, the client's published address, and the Compose
project the containers belong to, if any. A server that sets no `POSTGRES_DB` uses a
database named after its user. Note also where your access proxy sends its traffic,
from the proxy's own configuration: it must be the client's published address.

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

The database must be PostgreSQL 11 at migration `5b5c940b4e78`, the baseline
([DEC-002](project/DECISIONS.md#dec-002)); otherwise stop and ask. The release's
migration adds a unique index on post checksums ([T-010](project/TASKS.md#t-010)), which
a duplicate would block. This read-only count must print `0`:

```sh
docker exec <database> psql -U <user> -d <database name> -Atc \
  'SELECT count(*) FROM (SELECT checksum FROM post GROUP BY checksum HAVING count(*) > 1) AS d'
```

**Check what the old stores hold, and what else writes to them.** The procedure copies
and compares regular files and directories only: the first command must print nothing.
A link would be copied as a link and could lead the new instance back into the old
store. The other two list the host's scheduled jobs that name either store, and its
timers: none may write to the stores during the window, so pause any that would. A job
that only reads them, such as a backup, may stay.

```sh
find <old media path>/ ! -type f ! -type d
grep -rlsF -e "$(readlink -e <old media path>)" -e "$(readlink -e <old database path>)" \
  /etc/crontab /etc/cron.d /etc/cron.hourly /etc/cron.daily /etc/cron.weekly \
  /etc/cron.monthly /var/spool/cron /etc/systemd/system
systemctl list-timers --all
```

**Prepare.** Work in bash, as root, in a protected session: the dump, the manifests and
the secrets are private. Pull the release's images, check what they are, and record the
images the new containers must run.

```sh
umask 077
mkdir -m 700 <backup>
mkdir -m 755 <new>
readlink -e <new> <backup> <tools>
docker pull <server image>
docker pull <client image>
docker pull <postgres image>
docker inspect --format \
  '{{index .Config.Labels "org.opencontainers.image.version"}} {{index .Config.Labels "org.opencontainers.image.revision"}}' \
  <server image> <client image>
{
  echo "server $(docker image inspect --format '{{.Id}}' <server image>)"
  echo "client $(docker image inspect --format '{{.Id}}' <client image>)"
  echo "sql $(docker image inspect --format '{{.Id}}' <postgres image>)"
} > <backup>/images.txt
```

Check: `readlink` prints the three paths exactly as you wrote them; both images name the
release's version and commit; `images.txt` has an image ID on each of its three lines.

Define the helpers. Each says what it is for:

```sh
# A manifest of a directory: every file with its owner, permissions and SHA-256,
# then an end record. Runs ops/deployment-check.py in the new server image, without
# network, with the directory mounted read-only.
manifest() {
  docker run --rm --network none --log-driver none --user 0 -v "$1":/data:ro \
    -v <tools>/deployment-check.py:/opt/deployment-check.py:ro \
    --entrypoint python3 <server image> /opt/deployment-check.py manifest /data
}
# Any other command of ops/deployment-check.py, reading <backup> at /backup and stdin.
deploycheck() {
  docker run --rm -i --network none --log-driver none --user 0 -v <backup>:/backup:ro \
    -v <tools>/deployment-check.py:/opt/deployment-check.py:ro \
    --entrypoint python3 <server image> /opt/deployment-check.py "$@"
}
# Compose for the new instance only: its project, compose file and settings, and no
# variable from this shell, so an exported one, such as upstream's MOUNT_DATA, cannot
# change what it creates.
newcompose() {
  env -i PATH="$PATH" HOME="$HOME" docker compose --project-name nekomaru \
    --file <new>/docker-compose.yml --env-file <new>/.env "$@"
}
# The new instance's container for one service: nothing if it has none.
newid() {
  docker ps -aq --filter label=com.docker.compose.project=nekomaru \
    --filter "label=com.docker.compose.service=$1"
}
# The gate before any new container starts: the project holds exactly the services
# named, each runs the release's image, mounts only its own files under <new> and no
# old store (named as written and as resolved), and only the client publishes, on
# exactly the address given.
newgate() {
  local ids
  ids=$(docker ps -aq --filter label=com.docker.compose.project=nekomaru) || return 1
  [ -n "$ids" ] || { echo "newgate: the project has no container" >&2; return 1; }
  docker inspect $ids | deploycheck containers --root <new> --images /backup/images.txt \
    --old <old media path> --old "$(readlink -e <old media path>)" \
    --old <old database path> --old "$(readlink -e <old database path>)" \
    --publish "$1" --services "$2"
}
# What can reach the old stores: containers that mount them or share the old database's
# networks, the database's published ports, and host processes with a file open in them.
# Ends with "old stores closed" only when that is the old instance alone.
oldclosed() (
  set -o pipefail
  media=$(readlink -e '<old media path>') || exit 1
  data=$(readlink -e '<old database path>') || exit 1
  old=$(docker inspect --format '{{.Name}}' <client> <server> <database> | sort) || exit 1
  nets=$(docker inspect <database> \
    --format '{{range $k, $v := .NetworkSettings.Networks}}{{println $k}}{{end}}') || exit 1
  ids=$(docker ps -aq) || exit 1
  stores=; shared=
  for id in $ids; do
    name=$(docker inspect --format '{{.Name}}' "$id") || exit 1
    sources=$(docker inspect --format '{{range .Mounts}}{{println .Source}}{{end}}' "$id") \
      || exit 1
    while read -r src; do
      [ -n "$src" ] || continue
      src=$(readlink -m "$src") || exit 1
      for store in "$media" "$data"; do
        case "$store/" in "${src%/}/"*) stores+="$name"$'\n' ;; esac
        case "$src/" in "${store%/}/"*) stores+="$name"$'\n' ;; esac
      done
    done <<< "$sources"
    theirs=$(docker inspect "$id" \
      --format '{{range $k, $v := .NetworkSettings.Networks}}{{println $k}}{{end}}') || exit 1
    if [ -n "$(comm -12 <(sort -u <<< "$nets" | sed '/^$/d') \
                         <(sort -u <<< "$theirs" | sed '/^$/d'))" ]; then
      shared+="$name"$'\n'
    fi
  done
  stores=$(sort -u <<< "$stores" | sed '/^$/d'); shared=$(sort -u <<< "$shared" | sed '/^$/d')
  ports=$(docker port <database>) || exit 1
  mode=$(docker inspect --format '{{.HostConfig.NetworkMode}}' <database>) || exit 1
  open=$(find /proc/[0-9]*/fd /proc/[0-9]*/cwd -maxdepth 1 \( -lname "$media" \
    -o -lname "$media/*" -o -lname "$data" -o -lname "$data/*" \) 2>/dev/null \
    | cut -d/ -f3 | sort -u)
  echo "containers that mount an old store:" $stores
  echo "containers on the old database's networks:" $shared
  echo "the old database publishes:" ${ports:-nothing} "(network mode $mode)"
  echo "host processes with a file open in an old store:" ${open:-none}
  [ -z "$(comm -23 <(echo "$stores") <(echo "$old"))" ] || exit 1
  [ -z "$(comm -23 <(echo "$shared") <(echo "$old"))" ] || exit 1
  [ -z "$ports" ] && [ "$mode" != host ] && [ -z "$open" ] || exit 1
  echo "old stores closed"
)
deploycheck count-query > <backup>/count.sql
docker port <client> > <backup>/ports-old.txt
cat <backup>/ports-old.txt
```

The address `ports-old.txt` shows is `<old address>`: the one your access proxy reaches.
The new client publishes it only from step 9, when you reopen.

<a id="steps"></a>

## Steps

Stop at any step whose check fails, and follow [Rolling back](#rolling-back).

Run the window as root, in bash. If you open a new shell, define the helpers of
[Before the window](#before) again: the steps use them. Compose runs only through
`newcompose`, and only to create containers; `newgate` checks what it created, and
`docker start` then starts exactly the container checked.

1. **Close the old instance.** Record the three containers' restart policies, retry
   limits included, then set each to `no`, so that a reboot cannot start them. Stop the
   client, then the server; the database keeps running for the dump. Then check that
   nothing but the old instance can reach its stores. If your access proxy can admit only
   you, you may restrict it now.

   ```sh
   docker inspect --format \
     '{{.Name}} {{or .HostConfig.RestartPolicy.Name "no"}} {{.HostConfig.RestartPolicy.MaximumRetryCount}}' \
     <client> <server> <database> > <backup>/old-restart-policies.txt \
     && [ "$(wc -l < <backup>/old-restart-policies.txt)" -eq 3 ] \
     && docker update --restart=no <client> <server> <database> \
     && docker stop <client> <server>
   docker inspect --format '{{.Name}} {{.State.Running}} {{.HostConfig.RestartPolicy.Name}}' \
     <client> <server> <database>
   oldclosed
   ```

   Check: the client and the server report `false no`, the database `true no`; `oldclosed`
   names only the old instance's own containers, no published port and no host process,
   and ends with `old stores closed`. Anything else is another way to write to the
   stores: close it first, or stop the window here.

2. **Record and dump the old database, then stop it.** The counts give every table's rows
   and a digest of its contents. Taken before and after the dump, they show that nothing
   was written while it ran; with step 1's check, and the database stopped right after,
   the dump holds the database's last state. The digests compare rows as PostgreSQL
   prints them as text; sequences, indexes and permissions are not compared, and come
   with a restore that succeeds.

   ```sh
   docker exec <database> psql -U <user> -d <database name> -Atc \
     "SELECT count(*) FROM pg_stat_activity WHERE backend_type = 'client backend' AND pid <> pg_backend_pid()"
   docker exec -i <database> psql -U <user> -d <database name> -At -v ON_ERROR_STOP=1 \
     < <backup>/count.sql > <backup>/counts-old.txt
   docker exec <database> psql -U <user> -d <database name> -Atc \
     'SELECT version_num FROM alembic_version' > <backup>/migration-old.txt
   docker exec <database> pg_dump -U <user> -Fc <database name> > <backup>/database.dump \
     && echo 'dump complete'
   docker exec -i <database> psql -U <user> -d <database name> -At -v ON_ERROR_STOP=1 \
     < <backup>/count.sql > <backup>/counts-after-dump.txt
   docker exec -i <database> pg_restore --list < <backup>/database.dump | grep -c 'TABLE DATA'
   wc -l < <backup>/counts-old.txt
   docker stop <database>
   deploycheck compare-counts /backup/counts-old.txt /backup/counts-after-dump.txt
   cat <backup>/migration-old.txt
   docker inspect --format '{{.Name}} {{.State.Running}}' <client> <server> <database>
   ```

   Check: the first query prints `0`, no other session; the dump printed `dump
   complete`; the dump lists a `TABLE DATA` entry for every table, so the two numbers are
   equal (23 at the baseline); the comparison says `row counts and contents` and ends
   with `tables: identical`; the migration is `5b5c940b4e78`; and all three containers
   report `false`.

3. **Copy the media store** into the new instance's directory, as root so that owners
   and permissions are kept, and prove the copy exact. The path is resolved first: if it
   is a link, `cp` would copy the link, and the new instance would use the old store. The
   old store's manifest is taken before the copy, so that a rollback can compare with it
   even if the copy fails.

   ```sh
   old_media=$(readlink -e <old media path>)
   echo "$old_media"
   manifest "$old_media" > <backup>/media-old.txt \
     && if [ -e <new>/data ]; then echo 'a copy exists already'; else cp -a "$old_media" <new>/data; fi
   [ -d <new>/data ] && [ ! -L <new>/data ] && echo 'the copy is a directory'
   stat -c '%d:%i %n' "$old_media" <new>/data
   manifest <new>/data > <backup>/media-new.txt
   deploycheck compare-manifests /backup/media-old.txt /backup/media-new.txt
   ```

   Check: `$old_media` names the real directory; the copy is a directory; the two `stat`
   lines differ before their names; the comparison ends with `entries: identical`.
   `manifest` refuses a store that holds anything but regular files and directories, and
   `compare-manifests` a manifest without its end record, as when the command that wrote
   it failed. Keep `media-old.txt`: it describes the old store for a rollback. To repeat
   this step, first remove `<new>/data` as root: `cp` would copy into it, and Docker
   creates a missing directory it is asked to mount, so a failed `manifest` can leave
   one.

4. **Set up the new instance's files.** Copy the compose file, the settings and the old
   configuration into `<new>`, and fill in `.env`: the release's digests, PostgreSQL
   19's, the old instance's database user, password and name, its `THREADS` and
   `BASE_URL`, and `PORT=127.0.0.1:<check port>`, the check address, not the old one.

   ```sh
   cp <tools>/docker-compose.yml <new>/
   cp <tools>/env.example <new>/.env     # then fill it in
   cp -p <old config.yaml> <new>/config.yaml
   mkdir -m 755 <new>/database
   ```

   `database` must be readable by everyone (mode 755) despite the session's `umask`: the
   PostgreSQL image creates its data directory inside it as root, then runs as its own
   user, which must pass through it. The data directory itself is private (mode 700).

   Add the release's settings to the copied `config.yaml`, keeping its owner and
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

   Then check the settings and the project before anything is created:

   ```sh
   newcompose config --quiet && echo 'settings complete'
   grep -n '<' <new>/.env
   docker inspect --format '{{.Name}} {{index .Config.Labels "com.docker.compose.project"}}' \
     <client> <server> <database>
   ids=$(docker ps -aq --filter label=com.docker.compose.project=nekomaru) \
     && [ -z "$ids" ] && echo 'project nekomaru has no container'
   ```

   Check: `settings complete`; `grep` finds no `<` left from the template; none of the old
   containers is in project `nekomaru`; and `project nekomaru has no container`. Compose
   would otherwise take over containers of that project, which upstream's file gives the
   same service names.

5. **Create the new database, check it, start it, and restore the dump into it.**

   ```sh
   newcompose up --no-start --no-deps --no-recreate sql
   ```

   ```sh
   newgate 127.0.0.1:<check port> sql && docker start "$(newid sql)"
   ```

   Check: `newgate` lists `sql` as expected and ends with `containers: as expected`: the
   container runs the release's PostgreSQL image and mounts `<new>/database` and nothing
   else. Only then does it start. Then restore:

   ```sh
   ready=no
   for i in $(seq 1 60); do
     docker exec "$(newid sql)" pg_isready -q -h 127.0.0.1 -U <user> -d <database name> \
       && { ready=yes; break; }
     sleep 2
   done; echo "database ready: $ready"
   docker exec -i "$(newid sql)" pg_restore -U <user> -d <database name> --exit-on-error \
     --single-transaction < <backup>/database.dump && echo 'restore complete'
   docker exec "$(newid sql)" psql -U <user> -d <database name> -c 'ANALYZE'
   docker exec -i "$(newid sql)" psql -U <user> -d <database name> -At -v ON_ERROR_STOP=1 \
     < <backup>/count.sql > <backup>/counts-restored.txt
   deploycheck compare-counts /backup/counts-old.txt /backup/counts-restored.txt
   ```

   Check: the database is ready, after its first-start setup (the wait asks over TCP,
   which that setup does not open); the restore prints `restore complete`; the
   comparison says `row counts and contents` and ends with `tables: identical`. If the
   restore fails, nothing of it was kept: run `docker rm -f "$(newid sql)"`, empty
   `<new>/database` as root, and start this step again.

6. **Create the server and the client, and start the server, still closed.** The server
   applies the release's migrations as it starts. The client stays created, not started:
   the secret rotation that follows starts it.

   ```sh
   newcompose up --no-start --no-deps --no-recreate server client
   ```

   ```sh
   newgate 127.0.0.1:<check port> sql,server,client && docker start "$(newid server)"
   ```

   Check: `newgate` lists the three as expected and ends with `containers: as expected`:
   the server mounts `<new>/data`, and `<new>/config.yaml` read-only; the client mounts
   `<new>/data` read-only and publishes only the check address; and each runs the
   release's image. Only then does the server start.

   ```sh
   docker cp <tools>/secret-rotation.py "$(newid server)":/tmp/secret-rotation.py
   docker exec "$(newid server)" python3 /tmp/secret-rotation.py wait-ready 300
   docker exec "$(newid sql)" psql -U <user> -d <database name> -Atc \
     'SELECT version_num FROM alembic_version'
   docker exec -i "$(newid sql)" psql -U <user> -d <database name> -At -v ON_ERROR_STOP=1 \
     < <backup>/count.sql > <backup>/counts-migrated.txt
   deploycheck compare-counts --counts-only /backup/counts-old.txt /backup/counts-migrated.txt
   docker exec "$(newid server)" python3 /tmp/secret-rotation.py verify
   docker exec "$(newid server)" python3 -c "import json, urllib.request; \
   c = json.load(urllib.request.urlopen(urllib.request.Request('http://127.0.0.1:6666/info', \
   headers={'Accept': 'application/json'})))['config']; \
   print(c['name'], c['videoDownloader'], c['importSites'])"
   docker ps -a --filter label=com.docker.compose.project=nekomaru --format '{{.Names}} {{.Status}}'
   ```

   Check: the wait ends ready; the migration is the release's last (`9c3f6a1e2d47` for
   1.0.0); the comparison of `row counts only` ends with `tables: identical` (the
   migrations add an index and a column, which changes rows' contents but not their
   number); `verify` reports `content files missing: 0` and `generated thumbnails
   missing: 0`; the server reports the name you set, and lists `zerochan` among its
   import sites when its username is set; and the client is created, not running.

   The second value says whether the video downloader runs. It runs in a sandbox that
   needs the container to be allowed to create user namespaces, which Docker's default
   seccomp profile may refuse ([SEC-001](project/DECISIONS.md#sec-001)). If it says
   `False`, the server's log names the reason; every other import still works, and links
   that need the video downloader are refused with a clear message. Allowing the sandbox
   (a seccomp profile that permits it) widens what the container may do: decide it
   separately, not during the window.

7. **Rotate the server secret** on the new instance: follow
   [OPERATIONS](OPERATIONS.md#rotate-secret) from its step 1, in a backup folder of its
   own, `<rotation backup>`. Its `<client>`, `<server>` and `<database>` are the new
   containers, as `docker ps -a --filter label=com.docker.compose.project=nekomaru`
   names them; its server image is the release's; its host paths are `<new>/data` and
   `<new>/database`. Run it as root, since its checks read the new database's private
   directory. Within this window three of its steps change:
   - its step 1 finds the client already stopped;
   - its step 15 starts the client on the check address, which the access proxy does not
     reach, so the instance stays closed. Just before that step's `docker start`, run
     `newgate 127.0.0.1:<check port> sql,server,client` again: it must end with
     `containers: as expected`. Make its browser check through the check address, as
     step 8 describes, not through the access proxy;
   - its step 16, restoring the other users' passwords, waits until step 9 has reopened.

   Its step 17 gives the new containers back their restart policy, `unless-stopped`.

8. **Check the new instance, still closed**, through the check address. From the host:

   ```sh
   curl -sS -o /dev/null -w '%{http_code}\n' http://127.0.0.1:<check port>/
   while read -r path; do
     curl -sS -o /dev/null -w '%{http_code}\n' "http://127.0.0.1:<check port>/$path"
   done < <rotation backup>/urls-new.txt | sort | uniq -c
   docker logs --tail 50 "$(newid server)"
   ```

   With an SSH connection to the host, check in a browser too: on your own computer run
   `ssh -L 8080:127.0.0.1:<check port> <host>`, then in a fresh private window open
   `http://localhost:8080`, sign in as the administrator with the new password, and open
   the post list, several posts, their media and a tag.

   Check: the page answers `200`; every sampled link answers `200`; the server's log shows
   no error; the browser check, if made, passes. Then decide: accept and reopen (step 9),
   or [roll back](#rolling-back), which still loses nothing.

9. **Accept and reopen.** Move the client to the old address: change `PORT` in `.env`,
   replace the client's container with one created from it, and check it before it
   starts. Starting it reopens the instance.

   ```sh
   sed -i 's|^PORT=.*|PORT=<old address>|' <new>/.env
   grep '^PORT=' <new>/.env
   newcompose config --quiet && echo 'settings complete'
   docker rm -f "$(newid client)"
   newcompose up --no-start --no-deps --no-recreate client
   ```

   ```sh
   newgate <old address> sql,server,client && docker start "$(newid client)"
   docker port "$(newid client)" | diff - <backup>/ports-old.txt && echo 'same address'
   ```

   Check: `PORT=<old address>`; `settings complete`; `newgate` ends with `containers: as
   expected`, the client now publishing the old address and nothing else; `same
   address`: the access proxy stays the only way in. Then, in a fresh private window
   through the access proxy, sign in, open the post list and several posts, their media
   and a tag; then the companion extension. Then the rotation's step 16.

10. **Afterwards.** Keep the old containers, stopped with restart policy `no`, the old
    database and media directories, and `<backup>` for a retention period of your
    choosing, then remove them.

<a id="rolling-back"></a>

## Rolling back

Before step 9 reopens, from wherever the window stopped, an interrupted step included.
Each step below looks at what the window had reached, so the same steps apply from every
point. Do them in order, and stop at a check that fails. After step 9 the same steps
apply, but going back then discards everything users wrote since reopening: decide that
first.

1. **Stop the new instance, if any of it exists**, and keep it for a later look. This
   needs no Compose: before step 5 the project has no container, and nothing is done.

   ```sh
   ids=$(docker ps -aq --filter label=com.docker.compose.project=nekomaru) \
     && echo "new containers:" ${ids:-none} \
     && if [ -n "$ids" ]; then docker update --restart=no $ids && docker stop $ids; fi
   docker ps --filter label=com.docker.compose.project=nekomaru --format '{{.Names}}'
   ```

   Check: the first line names the new containers, or `none`; the last command prints
   nothing: none runs.

2. **Start the old database**, whether or not the window stopped it, and wait until it
   answers. Nothing of the old instance starts before it.

   ```sh
   docker start <database>
   ready=no
   for i in $(seq 1 60); do
     docker exec <database> pg_isready -q -h 127.0.0.1 -U <user> -d <database name> \
       && { ready=yes; break; }
     sleep 2
   done; echo "old database ready: $ready"
   ```

   Check: `old database ready: yes`. Otherwise stop and read the database's log.

3. **Check that the old database is as it was**, against step 2's record.

   ```sh
   if [ -e <backup>/counts-old.txt ]; then
     docker exec -i <database> psql -U <user> -d <database name> -At -v ON_ERROR_STOP=1 \
       < <backup>/count.sql > <backup>/counts-rollback.txt
     deploycheck compare-counts /backup/counts-old.txt /backup/counts-rollback.txt
   else
     echo 'step 2 recorded nothing: the database was only read'
   fi
   docker exec <database> psql -U <user> -d <database name> -Atc \
     'SELECT version_num FROM alembic_version'
   ```

   Check: the comparison says `row counts and contents` and ends with `tables:
   identical`, or step 2 had recorded nothing; and the migration is `5b5c940b4e78`.

4. **Check that the old media store is as it was**, against step 3's record, while the
   old server is still stopped.

   ```sh
   if [ -e <backup>/media-old.txt ]; then
     manifest "$(readlink -e <old media path>)" > <backup>/media-rollback.txt
     deploycheck compare-manifests /backup/media-old.txt /backup/media-rollback.txt
   else
     echo 'step 3 recorded nothing: the store was not read'
   fi
   ```

   Check: `entries: identical`, or step 3 had recorded nothing. If the comparison refuses
   `media-old.txt` for having no end record, step 3 stopped while recording it: until
   then the store had only been read, through a read-only mount, so go on.

5. **Check that nothing else can reach the old stores**, before anything of the old
   instance writes again.

   ```sh
   oldclosed
   ```

   Check: as at step 1, ending with `old stores closed`.

6. **Start the old server and client**, and give the three their recorded policies. If
   step 1 never recorded them, it changed none.

   ```sh
   docker start <server>
   docker start <client>
   if [ -s <backup>/old-restart-policies.txt ]; then
     while read -r name policy count; do
       if [ "$policy" = on-failure ] && [ "$count" -gt 0 ]; then
         policy="on-failure:$count"
       fi
       docker update --restart="$policy" "${name#/}"
     done < <backup>/old-restart-policies.txt
   fi
   docker inspect --format '{{.Name}} {{.State.Running}} {{.HostConfig.RestartPolicy.Name}}' \
     <client> <server> <database>
   ```

   Check: all three report `true`, with the policies `old-restart-policies.txt` records.
   Then sign in through the access proxy with the old password, and open several posts.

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
- The rotation tool's `verify` failed on Nekomaru's server: [T-042](project/COMPLETED_TASKS.md#t-042).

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

**Third run, 2026-12-12, after review round 1** ([T-041](project/TASKS.md#t-041)),
which rewrote the procedure. A new throwaway instance was set up as for the second run,
`<old media path>` again a symbolic link. The release images were built from scratch
from `46b6f260` as version 1.0.0, published to a throwaway local registry and pulled by
digest; PostgreSQL 19 was `postgres:19.0-alpine3.25`, by digest. Every command block of
[Before the window](#before), steps 1 to 9 and [Rolling back](#rolling-back) was taken
from this page and run unchanged, one shell per step with the helpers defined, and
OPERATIONS's rotation likewise. The stand-ins were podman for Docker, podman-compose for
Docker Compose, `podman unshare` for root's `cp -a`, and edits by script where the page
says to fill in `.env` and `config.yaml`. Steps 5 and 6 ran in a shell that exported
upstream's settings: `MOUNT_DATA` and `MOUNT_SQL` at the old stores, the old project's
name, compose file and environment file (`COMPOSE_PROJECT_NAME`, `COMPOSE_FILE`,
`COMPOSE_ENV_FILES`), upstream's images and `PORT=8291`.

| Step | Result |
|---|---|
| Before the window | PostgreSQL 11.22 at `5b5c940b4e78`; no duplicate checksums; no link or special file in the media store; no scheduled job naming the stores; both images labelled `1.0.0` and the commit |
| 1. Close | policies recorded (`no`, `no`, `unless-stopped`) and set to `no`; `oldclosed` named only the three old containers, no port and no host process: `old stores closed` |
| 2. Dump | no other session; `dump complete`; 23 `TABLE DATA` entries; counts and contents identical before and after the dump, 162 rows |
| 3. Copy | the old store recorded first, through the resolved link; `the copy is a directory`, with its own device and inode; 31 entries `identical` |
| 4. Files | `settings complete`; no `<` left; the old containers in project `old`; `project nekomaru has no container` |
| 5. Database | despite the exports, `newgate` found the database mounting only `<new>/database` and running the release's PostgreSQL; ready; `restore complete`; all 23 tables identical in count and contents between PostgreSQL 11.22 and 19.0 |
| 6. Server | `newgate`: the three as expected, despite the exports; migrations to `9c3f6a1e2d47`; counts identical; `verify` found every file; `Nekomaru`, `True` and the four import sites; the client created |
| 7. Rotation | OPERATIONS steps 1–17: `PG_VERSION 19`, `overlap` naming the three new containers, 0 conflicts, identical inventories and reports; `newgate` again before step 15; the client started on the check address, where the old links answered 404, while the access proxy's address answered nothing; policies `unless-stopped` |
| 8. Checks | `200` at the check address and for all 6 sampled links; no error in the server's log; signed in with the new password through the check address: 12 posts, all 24 media files, a tag and a pool |
| 9. Reopen | the client re-created and checked with the old address; `same address`; 12 posts and 24 media files at the old address; an upload |
| Rolling back, after reopening | the three new containers stopped; the old database ready; it and the media store `identical` to before the window, at `5b5c940b4e78`; `old stores closed`; the recorded policies restored; the old password, 12 posts and 24 media files; the upload made after reopening gone, as this page warns |

Rollbacks from part-way through the window, each by the blocks of
[Rolling back](#rolling-back) unchanged, on the same instance:

| Stopped after | What the rollback found |
|---|---|
| Step 1 | no new container; step 2 and step 3 had recorded nothing |
| Step 2, the old database stopped | the old database started and answered before anything else; its counts and contents identical; step 3 had recorded nothing |
| Step 3, during the copy (the old store recorded, the copy partial) | the database and the media store identical |
| Step 3, while recording the old store (the record cut short) | the database identical; the record refused for having no end record, which the page reads as nothing recorded |
| Step 5, the new database restored and running | its container stopped; the database and the media store identical |
| Step 6, the new server running | the three new containers stopped; the database and the media store identical |

Each ended with `old stores closed`, the recorded policies, and the old instance serving
its 12 posts and 24 media files to the old password.

Negative checks, on the same instance:
- `newgate` refused, before anything started, a `PORT` without an address
  (`0.0.0.0:8291`), `MOUNT_DATA` at the old media store, `MOUNT_SQL` at the old database,
  and upstream's server image. Step 4's check printed no `project nekomaru has no
  container` with a container already in that project.
- `oldclosed` refused a host process holding a media file open, another container
  mounting the media store, and another container on the old database's network.
- A row changed with the table's count unchanged: the comparison said `DIFFERENT` and
  named the table; with `--counts-only`, as counts alone had compared, `identical`.

The run found two faults, both corrected and run again:
- `newgate` passed each old store only as resolved, while Docker records a mount's
  source as written: a source given through the link was refused only as an unexpected
  mount, not as an old store. It now passes both forms, and both refusals appear.
- A rollback without step 2's or step 3's record printed the tool's error. Those blocks
  now say that nothing was recorded.

### Known limits

- Rehearsed with podman and podman-compose, not Docker and Docker Compose, and without
  the access proxy or the companion extension; the browser checks were API requests.
  The Compose options the page uses (`--project-name`, `--file`, `--env-file`, and `up
  --no-start --no-deps --no-recreate`) are Docker Compose's, from its documentation;
  podman-compose accepted the same. `newcompose` clears the shell's variables with
  `env -i`, whichever Compose runs.
- Synthetic data, not a copy of production's: that rehearsal needs the maintainer's
  recorded decision (T-012, AGENTS §7).
- The images came from a local registry, not from the release workflow and GitHub's
  registry, which run only for a release tag.
- PostgreSQL 19.0, where production uses 19.1 or later.
- Whether production's Docker lets the video downloader's sandbox start is learnt at
  step 6; podman's rootless runtime does.
- The contents digests compare rows as PostgreSQL 11 and 19 print them as text. On the
  rehearsal's data, 23 tables of the baseline's schema, they were identical. A value the
  two versions print differently would show as `DIFFERENT`: a false alarm, never a false
  `identical`.
- `oldclosed` finds a host process that has a file open in a store when it runs, not a
  job that opens one later: scheduled jobs are reviewed before the window. A process
  inside a container shows the container's paths, so containers are found by their
  mounts instead.
