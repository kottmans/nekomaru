# DEPLOYMENT.md — Nekomaru

**Purpose:** Deploying a Nekomaru release to production, with its backup and rollback.
**Owner:** Planner
**Last updated:** 2026-12-13
**Update when:** A release changes how it is deployed, or the procedure is rehearsed again.

This is the Phase 5 maintenance window ([T-010's plan](project/TASKS.md#t-010)): production
moves from upstream's images on PostgreSQL 11 to a Nekomaru release on PostgreSQL 19
([T-012](project/TASKS.md#t-012)), and the server secret is rotated
([OPERATIONS](OPERATIONS.md#rotate-secret)). The maintainer runs every step. Names in
angle brackets are placeholders:
- `<server>`, `<client>` and `<database>` are the old instance's containers, and
  `<old database image>` the old database's image, by ID;
- `<new>` is the new instance's directory, `<backup>` a private folder for this window's
  records, and `<tools>` the folder with this repository's files copied to the host. Write
  these three as absolute paths without symbolic links: commands run from other
  directories, Docker takes a bare name after `-v` for a volume of that name, and the
  checks compare paths as written;
- `<old media path>` is the host path behind the old server's `/data`, and
  `<old database path>` the host path behind the old database's data mount;
- `<check port>` is a free port on the host that your access proxy does not reach.

**How it stays reversible.** The new instance is built beside the old one, in a directory
of its own: a new database directory, restored from a dump of the old database, and a
copy of the media store, checked file by file. Nothing the old instance uses is changed.
The old database stays stopped from step 2 until you accept or roll back: its dump comes
from a copy, inside a container without network, so nothing can write to it meanwhile.
The old media store is recorded before it is copied, and checked again after the copy and
before reopening. The new client first publishes only a check address, which the access
proxy does not reach, so users stay out while you check the new instance. Until you
reopen at step 9, going back is stopping the new containers and starting the old ones
([Rolling back](#rolling-back)), and loses nothing. Reopening is the decision to accept:
from then on users write to the new instance, and going back would discard what they
wrote.

<a id="before"></a>

## Before the window

**What you need.**
- The release's two image digests, from its release run's summary
  ([RELEASE](RELEASE.md)), and a PostgreSQL 19 image by digest: 19.1 or later in
  production (T-012).
- `deploy/docker-compose.yml`, `deploy/env.example`, `ops/deployment-check.py` and
  `ops/secret-rotation.py` from this repository, in `<tools>` on the host, readable by
  everyone (mode 644): containers read them as their own users.
- Docker Engine 28.0.0 or later, with Compose v2, bash, and GNU `readlink`, `find`, `stat`
  and `awk`. Before 28.0.0, a port Docker publishes on `127.0.0.1` can be reached from
  other hosts on the same network segment, and the new client, checked on such a port
  before reopening, serves media without a sign-in. Upgrade Docker first, separately,
  if Prepare finds it older.
- An x86-64 host: releases are built for `linux/amd64` only. `docker info --format
  '{{.Architecture}}'` must print `x86_64`.
- Room for a copy of the old database directory and its dump, a copy of the media store,
  and the secret rotation's recovery point, which copies the new database and the media
  store once more. Compare `du -sh` of the old media store and database directory with
  `df -h` of their file system.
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

**Define the helpers** first, in bash, as root, in a protected session: the dump, the
manifests and the secrets are private. Each says what it is for; Prepare and the steps
use them.

```sh
# Before anything is written: <new> and <backup> do not exist yet, and the directory each
# will be made in exists without links, lies in no old store by path, and is no
# directory of an old store under another name, a bind mount for instance: find
# compares devices and inodes. So nothing this window writes can land in an old store.
apart() (
  media=$(readlink -e <old media path>) && data=$(readlink -e <old database path>) || exit 1
  for target in <new> <backup>; do
    parent=$(dirname "$target")
    [ ! -e "$target" ] && [ ! -L "$target" ] \
      || { echo "apart: $target exists already" >&2; exit 1; }
    [ "$(readlink -e "$parent")" = "$parent" ] \
      || { echo "apart: $parent is not an existing path without links" >&2; exit 1; }
    for store in "$media" "$data"; do
      case "$parent/" in "$store/"*) echo "apart: $target would lie in an old store" >&2; exit 1 ;; esac
    done
    found=$(find "$media" "$data" -samefile "$parent" -print -quit 2>&1) \
      || { echo "apart: the old stores could not be searched" >&2; exit 1; }
    [ -z "$found" ] || { echo "apart: $parent is a directory of an old store" >&2; exit 1; }
  done
  echo "apart: <new> and <backup> lie outside the old stores"
)
# No file system is mounted at or below a directory: a mount there could share
# directories with an old store, whatever its path, and Docker's binds include it.
nomounts() {
  local found
  found=$(awk -v d="$1" '{ p = $5; gsub(/\\040/, " ", p) } p == d || index(p, d "/") == 1 { print p }' \
    /proc/self/mountinfo) || return 1
  [ -z "$found" ] || { echo "nomounts: a file system is mounted at $found" >&2; return 1; }
}
# Removes a copy this window made, to repeat its step, and nothing else: only these
# three, as a directory without links and with nothing mounted in it.
removecopy() {
  case "$1" in
    <new>/data|<new>/database|<backup>/database-old) ;;
    *) echo "removecopy: $1 is not a copy of this window's" >&2; return 1 ;;
  esac
  [ -d "$1" ] && [ ! -L "$1" ] && [ "$(readlink -e "$1")" = "$1" ] \
    || { echo "removecopy: $1 is not a directory without links" >&2; return 1; }
  nomounts "$1" && rm -rf --one-file-system -- "$1" && echo "removed $1"
}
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
# This shell's Docker and Compose's both reach the daemon recorded before the window.
samedaemon() {
  local recorded
  recorded=$(cat <backup>/daemon.txt) && [ -n "$recorded" ] \
    && [ "$(docker info --format '{{.ID}}')" = "$recorded" ] \
    && [ "$(env -i PATH="$PATH" HOME="$HOME" docker info --format '{{.ID}}')" = "$recorded" ] \
    || { echo "samedaemon: not the Docker daemon recorded before the window" >&2; return 1; }
}
# Compose for the new instance only: its project, compose file and settings, on the
# recorded daemon, and no variable from this shell, so an exported one, such as
# upstream's MOUNT_DATA, cannot change what it creates.
newcompose() {
  samedaemon || return 1
  env -i PATH="$PATH" HOME="$HOME" docker compose --project-name nekomaru \
    --file <new>/docker-compose.yml --env-file <new>/.env "$@"
}
# The new instance's container for one service: nothing if it has none.
newid() {
  docker ps -aq --filter label=com.docker.compose.project=nekomaru \
    --filter "label=com.docker.compose.service=$1"
}
# Records the new project's containers, all created by this window (step 4 found the
# project empty): a rollback stops these and no others.
newrecord() {
  docker ps -aq --no-trunc --filter label=com.docker.compose.project=nekomaru \
    > <backup>/new-containers.tmp && mv <backup>/new-containers.tmp <backup>/new-containers.txt
}
# The gate before Compose creates anything. The configuration Compose resolved holds
# the three services, images by digest, binds of exactly the new instance's own paths
# that are never created when missing, and only the client publishing, on the address
# given: `old`, read from the old client's saved ports, or a check address. The paths
# exist, have no links, and are neither in, nor holding, nor the same directory as an
# old store.
newplan() {
  local media data p store
  media=$(readlink -e <old media path>) && data=$(readlink -e <old database path>) || return 1
  newcompose config | deploycheck compose-config --root <new> \
    --old-ports /backup/ports-old.txt --publish "$1" || return 1
  for p in <new> <new>/data <new>/config.yaml <new>/database; do
    [ "$(readlink -e "$p")" = "$p" ] \
      || { echo "newplan: $p is not an existing path without links" >&2; return 1; }
    for store in "$media" "$data"; do
      case "$p/" in "$store/"*) echo "newplan: $p lies in an old store" >&2; return 1 ;; esac
      case "$store/" in "$p/"*) echo "newplan: $p holds an old store" >&2; return 1 ;; esac
    done
  done
  [ "$(stat -c %d:%i <new>/data)" != "$(stat -c %d:%i "$media")" ] \
    && [ "$(stat -c %d:%i <new>/database)" != "$(stat -c %d:%i "$data")" ] \
    || { echo "newplan: a new directory is an old store" >&2; return 1; }
  nomounts <new> && nomounts <backup> || return 1
  echo "plan: host paths as expected"
}
# The gate before any new container starts, on the recorded daemon: every container of
# the project is recorded as this window's, nothing is mounted under <new>, every
# mount's source exists without links, and the project holds exactly the services
# named, each running the release's image, mounting only its own files under <new> and
# no old store, with only the client publishing, on the address given as for newplan.
newgate() {
  local ids sources src id
  samedaemon || return 1
  ids=$(docker ps -aq --no-trunc --filter label=com.docker.compose.project=nekomaru) \
    || return 1
  [ -n "$ids" ] || { echo "newgate: the project has no container" >&2; return 1; }
  for id in $ids; do
    grep -qx "$id" <backup>/new-containers.txt \
      || { echo "newgate: $id is not recorded as this window's" >&2; return 1; }
  done
  nomounts <new> || return 1
  sources=$(docker inspect --format '{{range .Mounts}}{{println .Source}}{{end}}' $ids) \
    || return 1
  while read -r src; do
    [ -z "$src" ] || [ "$(readlink -e "$src")" = "$src" ] \
      || { echo "newgate: $src is not an existing path without links" >&2; return 1; }
  done <<< "$sources"
  docker inspect $ids | deploycheck containers --root <new> --images /backup/images.txt \
    --old "$(readlink -e <old media path>)" --old "$(readlink -e <old database path>)" \
    --old-ports /backup/ports-old.txt --publish "$1" --services "$2"
}
# Stops the containers this window recorded as its own, on the recorded daemon, and no
# others; ends with "the window's containers are stopped" only when each one could be
# read and is stopped, or no longer exists.
stopwindow() (
  samedaemon || exit 1
  ids=$(cat <backup>/new-containers.txt <backup>/copy-container.txt 2>/dev/null)
  for id in $ids; do
    if ! state=$(docker inspect --format '{{.State.Running}}' "$id" 2>&1); then
      case "$state" in *[Nn]o\ such*) echo "gone: $id"; continue ;; esac
      echo "stopwindow: $id could not be read" >&2; exit 1
    fi
    docker update --restart=no "$id" > /dev/null || exit 1
    if [ "$state" = true ]; then docker stop "$id" > /dev/null || exit 1; fi
    [ "$(docker inspect --format '{{.State.Running}}' "$id")" = false ] \
      || { echo "stopwindow: $id still runs" >&2; exit 1; }
    echo "stopped: $(docker inspect --format '{{.Name}}' "$id")"
  done
  echo "the window's containers are stopped"
)
# The old database's data directory holds the whole database, as copying it needs: its
# PGDATA is exactly the mount from <old database path>, with no mount inside it and no
# link in it (a tablespace or a relocated write-ahead log would be one).
olddbcheck() (
  set -o pipefail
  host=$(readlink -e '<old database path>') || exit 1
  pgdata=$(docker inspect --format '{{range .Config.Env}}{{println .}}{{end}}' <database> \
    | sed -n 's/^PGDATA=//p') || exit 1
  [ -n "$pgdata" ] || { echo "olddbcheck: PGDATA not found" >&2; exit 1; }
  pgdata=${pgdata%/}
  mounts=$(docker inspect \
    --format '{{range .Mounts}}{{.Destination}}{{"\t"}}{{.Source}}{{println}}{{end}}' \
    <database>) || exit 1
  found=
  while IFS=$'\t' read -r dest src; do
    [ -n "$dest" ] || continue
    dest=${dest%/}
    case "$dest/" in "$pgdata/"?*)
      echo "olddbcheck: a separate mount lies inside PGDATA" >&2; exit 1 ;;
    esac
    [ "$dest" = "$pgdata" ] && found=$src
  done <<< "$mounts"
  [ -n "$found" ] || { echo "olddbcheck: PGDATA is not itself a mount" >&2; exit 1; }
  [ "$(readlink -m "$found")" = "$host" ] \
    || { echo "olddbcheck: PGDATA comes from another host path" >&2; exit 1; }
  version=$(cat "$host/PG_VERSION") || exit 1
  links=$(find "$host" -type l) || exit 1
  [ -z "$links" ] || { echo "olddbcheck: the data directory contains links" >&2; exit 1; }
  echo "PG_VERSION $version"
  echo "database layout covered"
)
# What can reach the old stores: containers that mount them or share the old database's
# networks, the database's published ports, and host processes with a file open in them.
# Run as root, so that the process scan reads every process; a scan that could not is
# refused. Ends with "old stores closed" only when that is the old instance alone.
oldclosed() (
  set -o pipefail
  [ "$(id -u)" = 0 ] || { echo "oldclosed: run it as root, to see every process" >&2; exit 1; }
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
  scan=$(find /proc/[0-9]*/fd /proc/[0-9]*/cwd -maxdepth 1 \( -lname "$media" \
    -o -lname "$media/*" -o -lname "$data" -o -lname "$data/*" \) -printf 'open %p\n' 2>&1)
  open=$(sed -n 's|^open /proc/\([0-9]*\)/.*|\1|p' <<< "$scan" | sort -u)
  unread=$(grep -v -e '^open ' -e 'No such file or directory' <<< "$scan" | grep -c .)
  echo "containers that mount an old store:" $stores
  echo "containers on the old database's networks:" $shared
  echo "the old database publishes:" ${ports:-nothing} "(network mode $mode)"
  echo "host processes with a file open in an old store:" ${open:-none}
  [ "$unread" = 0 ] \
    || { echo "oldclosed: the process scan could not read $unread entries" >&2; exit 1; }
  [ -z "$(comm -23 <(echo "$stores") <(echo "$old"))" ] || exit 1
  [ -z "$(comm -23 <(echo "$shared") <(echo "$old"))" ] || exit 1
  [ -z "$ports" ] && [ "$mode" != host ] && [ -z "$open" ] || exit 1
  echo "old stores closed"
)
```

**Prepare.** No `DOCKER_` variable may be set, so that every command reaches the same
Docker daemon: the first command must print nothing. Check the Engine's version, prove
that `<new>` and `<backup>` will lie outside the old stores, and only then create them.
Pull the release's images, check what they are, and record the images the new
containers must run.

```sh
env | grep '^DOCKER_'
v=$(docker version --format '{{.Server.Version}}') && echo "Docker Engine $v" \
  && [ "$(printf '%s\n' 28.0.0 "$v" | sort -V | head -n 1)" = 28.0.0 ] && echo 'Engine 28.0.0 or later'
umask 077
apart && mkdir -m 700 <backup> && mkdir -m 755 <new> && echo 'directories created'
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

Check: `env` prints nothing; `Engine 28.0.0 or later`; `apart` ends `lie outside the old
stores` and `directories created` follows; `readlink` prints the three paths exactly as
you wrote them; both images name the release's version and commit; `images.txt` has an
image ID on each of its three lines.

Then record the daemon, check that this host's Compose refuses a missing bind source
rather than creating it, and record the count query and the old client's address:

```sh
docker info --format '{{.ID}}' > <backup>/daemon.txt
samedaemon && echo 'one Docker daemon'
mkdir -m 700 <backup>/compose-probe && printf '%s\n' 'services:' '  probe:' \
  '    image: <server image>' '    volumes:' '      - type: bind' \
  '        source: ./missing' '        target: /probe' '        bind:' \
  '          create_host_path: false' > <backup>/compose-probe/compose.yml \
  && if env -i PATH="$PATH" HOME="$HOME" docker compose --project-name nekomaru-probe \
       --file <backup>/compose-probe/compose.yml up --no-start > /dev/null 2>&1; then
       echo 'Compose created the probe'
     elif [ ! -e <backup>/compose-probe/missing ]; then
       echo 'Compose refuses a missing bind source and creates nothing'
     fi
env -i PATH="$PATH" HOME="$HOME" docker compose --project-name nekomaru-probe \
  --file <backup>/compose-probe/compose.yml down > /dev/null 2>&1
deploycheck count-query > <backup>/count.sql
docker port <client> > <backup>/ports-old.txt
deploycheck old-binding /backup/ports-old.txt
```

Check: `one Docker daemon`; `Compose refuses a missing bind source and creates nothing`,
or stop: this Compose would create a mistyped source; the last command prints the one
address the old client publishes, which your access proxy reaches. It refuses any other binding, such as one
on every interface or on several: this procedure supports only that, so stop. The new
client publishes that address only from step 9, when you reopen, and every gate reads it
from `ports-old.txt`, never from what you type.

<a id="steps"></a>

## Steps

Stop at any step whose check fails, and follow [Rolling back](#rolling-back).

Run the window as root, in bash. If you open a new shell, define the helpers of
[Before the window](#before) again: the steps use them. Compose runs only through
`newcompose`, on the recorded daemon, and only to create containers, after `newplan`
has checked what it would create. `newgate` checks what it created, and `docker start`
then starts exactly the container checked, which must be recorded as this window's.
Every record a rollback reads is written whole or not at all: to a `.tmp` file, renamed
when complete. To repeat a step that made a copy, remove it only with `removecopy`.

1. **Close the old instance.** Record the three containers' restart policies, retry
   limits included, then set each to `no`, so that a reboot cannot start them. Stop the
   client, then the server; the database stops at step 2. Then check that nothing but the
   old instance can reach its stores. If your access proxy can admit only you, you may
   restrict it now.

   ```sh
   docker inspect --format \
     '{{.Name}} {{or .HostConfig.RestartPolicy.Name "no"}} {{.HostConfig.RestartPolicy.MaximumRetryCount}}' \
     <client> <server> <database> > <backup>/old-restart-policies.tmp \
     && [ "$(wc -l < <backup>/old-restart-policies.tmp)" -eq 3 ] \
     && mv <backup>/old-restart-policies.tmp <backup>/old-restart-policies.txt \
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

2. **Stop the old database, copy it, and dump the copy.** The old database stays stopped
   until you accept or roll back, so nothing can write to it from here on, from a
   container or from the host. Its data directory, copied while it is stopped, is a
   consistent copy of the database. The dump and the counts come from that copy, run by
   the old database's own image in a container without network, which nothing but this
   shell can reach. The counts give every table's rows and a digest of its contents; the
   digests compare rows as PostgreSQL prints them as text. Sequences, indexes and
   permissions are not compared, and come with a restore that succeeds.

   ```sh
   docker stop <database>
   docker inspect --format '{{.Name}} {{.State.Running}}' <client> <server> <database>
   olddbcheck
   nomounts <backup> && [ ! -e <backup>/database-old ] \
     && cp -a "$(readlink -e <old database path>)" <backup>/database-old \
     && [ -d <backup>/database-old ] && [ ! -L <backup>/database-old ] && echo 'database copied'
   ```

   Check: all three report `false`; `olddbcheck` prints `PG_VERSION 11` and `database
   layout covered`; `database copied`, a directory of its own (the path is resolved
   first, as at step 3). To repeat this step, first run `removecopy
   <backup>/database-old`. Then run the copy and dump it:

   ```sh
   docker run -d --name nekomaru-old-copy --network none --log-driver none \
     -v <backup>/database-old:/var/lib/postgresql/data <old database image> \
     > <backup>/copy-container.tmp && mv <backup>/copy-container.tmp <backup>/copy-container.txt
   ready=no
   for i in $(seq 1 60); do
     docker exec nekomaru-old-copy pg_isready -q && { ready=yes; break; }
     sleep 2
   done; echo "copy ready: $ready"
   docker exec -i nekomaru-old-copy psql -U <user> -d <database name> -At -v ON_ERROR_STOP=1 \
     < <backup>/count.sql > <backup>/counts-old.tmp \
     && mv <backup>/counts-old.tmp <backup>/counts-old.txt
   docker exec nekomaru-old-copy psql -U <user> -d <database name> -Atc \
     'SELECT version_num FROM alembic_version'
   docker exec nekomaru-old-copy pg_dump -U <user> -Fc <database name> > <backup>/database.tmp \
     && mv <backup>/database.tmp <backup>/database.dump && echo 'dump complete'
   docker exec -i nekomaru-old-copy pg_restore --list < <backup>/database.dump | grep -c 'TABLE DATA'
   wc -l < <backup>/counts-old.txt
   docker rm -f nekomaru-old-copy
   ```

   Check: `copy ready: yes`; the migration is `5b5c940b4e78`; the dump printed `dump
   complete`; it lists a `TABLE DATA` entry for every table, so the two numbers are equal
   (23 at the baseline). The copy's container is removed; `<backup>/database-old` stays,
   as a backup of the old database.

3. **Copy the media store** into the new instance's directory, as root so that owners
   and permissions are kept, and prove the copy exact. The path is resolved first: if it
   is a link, `cp` would copy the link, and the new instance would use the old store. The
   old store is recorded before the copy, so that a rollback can compare with it even if
   the copy fails, and checked again after it, so that a write during the copy shows.

   ```sh
   old_media=$(readlink -e <old media path>) && echo "$old_media" \
     && manifest "$old_media" > <backup>/media-old.tmp \
     && mv <backup>/media-old.tmp <backup>/media-old.txt \
     && nomounts <new> \
     && { [ ! -e <new>/data ] || { echo 'a copy exists already: removecopy it first' >&2; false; }; } \
     && cp -a "$old_media" <new>/data \
     && [ -d <new>/data ] && [ ! -L <new>/data ] && echo 'the copy is a directory' \
     && stat -c '%d:%i %n' "$old_media" <new>/data \
     && manifest <new>/data > <backup>/media-new.txt \
     && deploycheck compare-manifests /backup/media-old.txt /backup/media-new.txt \
     && manifest "$old_media" > <backup>/media-old-after-copy.txt \
     && deploycheck compare-manifests /backup/media-old.txt /backup/media-old-after-copy.txt
   ```

   Check: `$old_media` names the real directory; the copy is a directory; the two `stat`
   lines differ before their names; both comparisons end with `entries: identical`, the
   copy's and the old store's after the copy. `manifest` refuses a store that holds
   anything but regular files and directories, and `compare-manifests` a manifest
   without its end record, as when the command that wrote it failed. Keep
   `media-old.txt`: it describes the old store for a rollback. The copy is always fresh:
   the step stops at an existing `<new>/data`, which could share files with the old
   store, and every command runs only if the one before it succeeded, so `identical`
   describes a copy made by this run. To repeat this step, first run `removecopy
   <new>/data`.

4. **Set up the new instance's files.** Copy the compose file, the settings and the old
   configuration into `<new>`, and fill in `.env`: the release's digests, PostgreSQL
   19's, the old instance's database user, password and name, its `THREADS` and
   `BASE_URL`, and `PORT=127.0.0.1:<check port>`, the check address, not the old one.

   ```sh
   cp <tools>/docker-compose.yml <new>/
   cp <tools>/env.example <new>/.env     # then fill it in
   cp -p <old config.yaml> <new>/config.yaml
   mkdir -m 755 <new>/database && echo 'database directory created'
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

   Then check the settings, the project and the plan before anything is created:

   ```sh
   newcompose config --quiet && echo 'settings complete'
   grep -n '<' <new>/.env
   docker inspect --format '{{.Name}} {{index .Config.Labels "com.docker.compose.project"}}' \
     <client> <server> <database>
   ids=$(docker ps -aq --filter label=com.docker.compose.project=nekomaru) \
     && [ -z "$ids" ] && echo 'project nekomaru has no container'
   [ -d <new>/database ] && [ -z "$(ls -A <new>/database)" ] && echo 'database directory empty'
   newplan 127.0.0.1:<check port>
   ```

   Check: `database directory created`; `settings complete`; `grep` finds no `<` left from
   the template; none of the old containers is in project `nekomaru`, and `project
   nekomaru has no container`: Compose would otherwise take over containers of that
   project, which upstream's file gives the same service names; `database directory
   empty`; `newplan` lists the three services as expected and ends with `plan: host paths
   as expected`.

5. **Create the new database, check it, start it, and restore the dump into it.**

   ```sh
   ids=$(docker ps -aq --filter label=com.docker.compose.project=nekomaru) && [ -z "$ids" ] \
     && newplan 127.0.0.1:<check port> \
     && { newcompose up --no-start --no-deps --no-recreate sql; newrecord; }
   ```

   ```sh
   newgate 127.0.0.1:<check port> sql && docker start "$(newid sql)"
   ```

   Check: the project is still empty, so everything recorded is this window's; `newplan`
   ends as at step 4; `newgate` lists `sql` as expected and ends with `containers: as
   expected`: the container runs the release's PostgreSQL image and
   mounts `<new>/database` and nothing else. Only then does it start. If creation fails,
   for a missing directory for instance, nothing was created on the host: the binds never
   create their source. Then restore:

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
     < <backup>/count.sql > <backup>/counts-restored.tmp \
     && mv <backup>/counts-restored.tmp <backup>/counts-restored.txt
   deploycheck compare-counts /backup/counts-old.txt /backup/counts-restored.txt
   ```

   Check: the database is ready, after its first-start setup (the wait asks over TCP,
   which that setup does not open); the restore prints `restore complete`; the
   comparison says `row counts and contents` and ends with `tables: identical`. If the
   restore fails, nothing of it was kept: run `docker rm -f "$(newid sql)"`, then
   `removecopy <new>/database && mkdir -m 755 <new>/database`, and start this step again.

6. **Create the server and the client, and start the server, still closed.** The server
   applies the release's migrations as it starts. The client stays created, not started:
   the secret rotation that follows starts it.

   ```sh
   newplan 127.0.0.1:<check port> \
     && { newcompose up --no-start --no-deps --no-recreate server client; newrecord; }
   ```

   ```sh
   newgate 127.0.0.1:<check port> sql,server,client && docker start "$(newid server)"
   ```

   Check: `newplan` ends as at step 4; `newgate` lists the three as expected and ends with
   `containers: as expected`: the server mounts `<new>/data`, and `<new>/config.yaml`
   read-only; the client mounts `<new>/data` read-only and publishes only the check
   address; and each runs the release's image. Only then does the server start.

   ```sh
   docker cp <tools>/secret-rotation.py "$(newid server)":/tmp/secret-rotation.py
   docker exec "$(newid server)" python3 /tmp/secret-rotation.py wait-ready 300
   docker exec "$(newid sql)" psql -U <user> -d <database name> -Atc \
     'SELECT version_num FROM alembic_version'
   docker exec -i "$(newid sql)" psql -U <user> -d <database name> -At -v ON_ERROR_STOP=1 \
     < <backup>/count.sql > <backup>/counts-migrated.tmp \
     && mv <backup>/counts-migrated.tmp <backup>/counts-migrated.txt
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

9. **Accept and reopen.** First check that nothing wrote to the old media store during the
   window. Then move the client to the old address: set `PORT` in `.env` from the old
   client's saved ports, replace the client's container with one created from it, and
   check it before it starts. Starting it reopens the instance.

   ```sh
   manifest "$(readlink -e <old media path>)" > <backup>/media-old-at-reopening.txt
   deploycheck compare-manifests /backup/media-old.txt /backup/media-old-at-reopening.txt
   addr=$(deploycheck old-binding /backup/ports-old.txt) \
     && sed -i "s|^PORT=.*|PORT=$addr|" <new>/.env && grep '^PORT=' <new>/.env
   newplan old \
     && docker rm -f "$(newid client)" \
     && { newcompose up --no-start --no-deps --no-recreate client; newrecord; }
   ```

   ```sh
   newgate old sql,server,client && docker start "$(newid client)"
   docker port "$(newid client)" | diff - <backup>/ports-old.txt && echo 'same address'
   ```

   Check: the comparison ends with `entries: identical`: the old store is as step 3
   recorded it, so the copy holds everything; `PORT=` names the old client's address;
   `newplan` ends as before, with the client now planned on the old address; `newgate`
   ends with `containers: as expected`, the client publishing the old address from
   `ports-old.txt` and nothing else; `same address`: the access proxy stays the only way
   in. Then, in a fresh private window through the access proxy, sign in, open the post
   list and several posts, their media and a tag; then the companion extension. Then the
   rotation's step 16.

10. **Afterwards.** Keep the old containers, stopped with restart policy `no`, the old
    database and media directories, and `<backup>` for a retention period of your
    choosing, then remove them.

<a id="rolling-back"></a>

## Rolling back

Before step 9 reopens, from wherever the window stopped, an interrupted step included.
Each step below looks at what the window had recorded, so the same steps apply from
every point; a record exists only when it was written whole. Do them in order, and stop
at a check that fails. After step 9 the same steps apply, but going back then discards
everything users wrote since reopening: decide that first.

1. **Stop the window's own containers**, and keep them for a later look: those recorded
   in `new-containers.txt` and `copy-container.txt`, and no others. Before step 2 there
   are none, and nothing is done.

   ```sh
   stopwindow
   ```

   Check: it ends with `the window's containers are stopped`. A container it cannot read
   stops it: find out why before going on.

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
   if [ ! -e <backup>/counts-old.txt ]; then
     echo 'step 2 recorded no counts: nothing to compare'
   elif docker exec -i <database> psql -U <user> -d <database name> -At -v ON_ERROR_STOP=1 \
       < <backup>/count.sql > <backup>/counts-rollback.tmp \
     && mv <backup>/counts-rollback.tmp <backup>/counts-rollback.txt; then
     deploycheck compare-counts /backup/counts-old.txt /backup/counts-rollback.txt
   else
     echo 'the old database could not be read: repeat this step'
   fi
   docker exec <database> psql -U <user> -d <database name> -Atc \
     'SELECT version_num FROM alembic_version'
   ```

   Check: the comparison says `row counts and contents` and ends with `tables:
   identical`, or step 2 had recorded no counts: until then the window had at most
   stopped the database and copied its directory, and written nothing to it. The
   migration is `5b5c940b4e78`. A read that failed is not a difference: repeat the step.
   `DIFFERENT` is one: stop.

4. **Check that the old media store is as it was**, against step 3's record, while the
   old server is still stopped.

   ```sh
   if [ ! -e <backup>/media-old.txt ]; then
     echo 'step 3 recorded nothing: nothing to compare'
   elif manifest "$(readlink -e <old media path>)" > <backup>/media-rollback.tmp \
     && mv <backup>/media-rollback.tmp <backup>/media-rollback.txt; then
     deploycheck compare-manifests /backup/media-old.txt /backup/media-rollback.txt
   else
     echo 'the old store could not be read: repeat this step'
   fi
   ```

   Check: `entries: identical`, or step 3 had recorded nothing: until then the window had
   at most read the store, through a read-only mount. A read that failed is not a
   difference: repeat the step. `DIFFERENT` is one: stop.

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
   if [ -e <backup>/old-restart-policies.txt ]; then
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

**Fourth run, 2026-12-13, after review round 2**, which changed the procedure again: the
old database is stopped for the whole window and dumped from a copy, Compose's plan and
host paths are checked before anything is created, the binds never create their source,
one Docker daemon is verified for every command, the reopening reads the old address
from the saved ports, and records are written whole. A new throwaway instance was set up
as before, with release images built from scratch from `70043de2`. Every block of the
page was run as written, one shell per step, with GNU `find` and `grep`. The third run's
shells had used compatible substitutes for these two, from the machine's tooling. The
stand-ins were as before, plus four: `podman unshare` for the database copy and for
`olddbcheck`, which read the database's private directory; a fixed answer for `docker
info`'s daemon ID, which podman lacks, and another when `DOCKER_HOST` is set; and, for
`oldclosed` as a user who is not root, no root check and a scan of that user's
readable processes.

| Step | Result |
|---|---|
| Before the window | no `DOCKER_` variable; `one Docker daemon`; the old client's one address, `127.0.0.1:8290`, read from its saved ports |
| 1. Close | `old stores closed` |
| 2. Dump | the old database stopped; `PG_VERSION 11`, `database layout covered`, `database copied`; the copy ready without network; `dump complete`, 23 `TABLE DATA` entries; the copy's container removed |
| 3. Copy | 31 entries `identical` in the copy, and in the old store after the copy |
| 4. Files | `database directory created` and `empty`; `project nekomaru has no container`; the configuration and the host paths as expected |
| 5–6. Database and server | in a shell exporting upstream's settings: the plan and `newgate` as expected; 23 tables identical in count and contents between 11.22 and 19.0; migrations to `9c3f6a1e2d47`; every file found; the three containers recorded as the window's |
| 7–8. Rotation and checks | as in the third run: 0 conflicts, identical inventories, the client on the check address while the proxy's address answered nothing; `200` for the page and all 6 sampled links |
| 9. Reopen | the old store `identical` to step 3's record; `PORT=127.0.0.1:8290` from the saved ports; the plan and `newgate old` as expected; `same address`; 12 posts and 24 media files, and an upload |
| Rolling back, after reopening | the three recorded containers stopped; the old database ready and `identical` to the copy's counts; the media store `identical`; `old stores closed`; the recorded policies; the old password, 12 posts and 24 media files; the upload gone |

Rollbacks from part-way through, each by the blocks of [Rolling back](#rolling-back):

| Stopped | What the rollback found |
|---|---|
| After step 1 | no container of the window's; no counts and no media record, nothing to compare |
| After step 2 | the old database started and `identical` to the copy's counts |
| During step 2, the copy's container running | that container stopped; no counts |
| During step 2, the count file cut short (a `.tmp` only) | no counts: the cut file was never taken for a record |
| During step 3's copy | the database and the media store `identical` |
| Step 4 refused, another container in the project | nothing stopped but the window's; the other container still running. Step 5's creation, run despite the refusal, created and recorded nothing |
| After step 5 | the new database stopped; both stores `identical` |
| After step 6 | the three recorded containers stopped; both stores `identical` |

Each ended with `old stores closed`, the recorded policies, and the old instance serving
its 12 posts and 24 media files to the old password.

Negative checks: `newplan` refused a missing bind source, and creation without it then
failed and created nothing on the host. It refused `<new>/database` as a link to the old
database; created anyway, `newgate` refused the same. Both refused another daemon
(`DOCKER_HOST` set). At reopening, `newplan old` refused `PORT=0.0.0.0:8290` and
`PORT=8290`. A check address equal to the old one was refused, as were an old client
bound to every interface and the compose file in the short syntax. `oldclosed`, as
written, refused to run as a user who is not root. With that check skipped, it refused a
scan that could not read every process. It refused a host process holding a media file
open.

Three changes were made during the run and run again: the rollback's words when no record
exists, which said "not read" of a database step 2 had copied; step 5's creation, which
now requires the project to be empty, so a skipped step-4 check cannot make another
container the window's; and the scan stand-in, which first included processes its user
cannot read. A first forward run was stopped and rolled back at step 2 for that reason.

**Fifth run, 2026-12-13, after review round 3**, which made Prepare prove `<new>` and
`<backup>` apart from the old stores before writing anything, kept every copy fresh and
free of mounts, required Docker Engine 28.0.0 or later and a Compose that refuses a
missing bind source, required each container started to be recorded, and replaced the
rollback's stop with `stopwindow`. Release images were built from scratch from
`4cbc7523`; every block was run as written, as in the fourth run, with two more stand-ins:
an Engine version for podman, and `apart` run as root in podman's user namespace, which
can read the old database's directory.

| Step | Result |
|---|---|
| Before the window | `Engine 28.0.0 or later`; `apart` passed before the two directories existed; `Compose refuses a missing bind source and creates nothing` |
| 1–6 | as in the fourth run, with upstream's settings exported for steps 5 and 6; migrations to `9c3f6a1e2d47` |
| 7–9 | the rotation and the checks as before; reopened on `127.0.0.1:8290` from the saved ports; an upload |
| Rolling back, after reopening | `stopwindow` stopped the three recorded containers, the copy's container being gone; both stores `identical`; the old password, 12 posts and 24 media files; the upload gone |

Rollbacks from after Prepare, after a repeated step 3 and after step 6 each ended the same
way. Step 3, run a second time with its copy in place, first skipped the copy and still
compared the old one; it was changed to one chain that stops at an existing copy, and run
again: it stopped, and after `removecopy` made and proved a fresh copy.

Negative checks:
- `apart` refused an existing target, a parent through a link, a parent inside an old
  store, and a parent that was a bind mount of the old store's `posts` directory (made
  in podman's user namespace).
- With a file system mounted inside the copy, `nomounts` and `removecopy` refused, and
  the old store's files stayed.
- `removecopy` refused another path, an old store and a link.
- `newgate` refused a container missing from the record.
- `stopwindow` refused when Docker could not answer, instead of reporting none running.
- An Engine 27.5.1 printed no `Engine 28.0.0 or later`.
- The probe against a compose file creating its source printed `Compose created the
  probe`.

### Known limits

- Rehearsed with podman and podman-compose, not Docker and Docker Compose, and without
  the access proxy or the companion extension; the browser checks were API requests.
  The Compose options and the long bind syntax with `create_host_path: false` are
  Docker Compose's, from its documentation; podman-compose accepted the same, refused a
  missing source and created nothing. `compose-config` reads both Compose v2's resolved
  form (absolute sources, long port syntax) and podman-compose's (relative sources,
  short ports); Compose v2's comes from its documentation and was tested on an example.
- Docker's daemon ID and Engine version were stand-ins, and `oldclosed` ran as a user who
  is not root, on that user's processes: its whole-host scan as root was not run.
- Reopening publishes exactly the old client's binding, so the instance is reachable
  exactly as before the window; whether only the access proxy reaches that address is a
  matter of the host's network and firewall, which this procedure does not change.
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
  job that opens one later: scheduled jobs are reviewed before the window, and the media
  store is compared again after the copy and before reopening. A process inside a
  container shows the container's paths, so containers are found by their mounts
  instead. The old database is stopped for the whole window, so nothing reaches it.
