# DEPLOYMENT.md — Nekomaru

**Purpose:** Deploying a Nekomaru release to production, with its backup and rollback.
**Owner:** Planner
**Last updated:** 2026-12-14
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
  `<old database path>` the host path behind the old database's data mount.

These paths may hold only letters, digits, `.`, `_`, `-` and `/`: the checks compare them
with the kernel's list of mounts, which writes other characters escaped.

**How it stays reversible.** The new instance is built beside the old one, in a directory
of its own: a new database directory, restored from a dump of the old database, and a
copy of the media store, checked file by file. Nothing the old instance uses is changed.
The old database stays stopped from step 2 until you accept or roll back: its dump comes
from a copy, inside a container without network, so nothing can write to it meanwhile.
The old media store is recorded before it is copied, and checked again after the copy and
before reopening. Until you reopen, the new database and API run with no network at all: the database
has none, and the API shares only the database's loopback, so nothing outside the host
can reach them, whatever Docker's routing allows. The checks before reopening go through
a throwaway copy of the client, also without network. At step 9 these stop, and the
production containers, on their own network and with the client on the old address,
take over the same data. Until step 9 starts the production database, going back is stopping the new containers and starting the old ones
([Rolling back](#rolling-back)), and loses nothing. Starting the production database
is the decision to accept: from then on the new instance may be reachable, before the
client starts on a host whose Docker lets other machines reach bridge networks, and
going back would discard what was written to it.

<a id="before"></a>

## Before the window

**What you need.**
- The release's two image digests, from its release run's summary
  ([RELEASE](RELEASE.md)), and a PostgreSQL 19 image by digest: 19.0 at the first
  deployment, the tested version ([OPS-003](project/DECISIONS.md#ops-003)); a later
  19.x only changes this pin.
- `deploy/docker-compose.yml`, `deploy/env.example`, `ops/deployment-check.py` and
  `ops/secret-rotation.py` from this repository, in `<tools>` on the host, readable by
  everyone (mode 644): containers read them as their own users.
- Docker with Compose v2 or later (v5.8.1 was used in production), bash, and GNU
  `readlink`, `find`, `stat` and `awk`. On a host whose root file system lives
  in memory, such as Unraid, a Compose plugin installed by hand is gone after a reboot:
  check `docker compose version` at the start of the window.
- A place for `<new>` and `<backup>` on a file system with stable inode numbers: every
  check compares the device and inode that Prepare recorded. A FUSE file system does not
  qualify: Unraid's user shares (`/mnt/user`, type `fuse.shfs`) can report a new inode
  for the same directory minutes later. `apart` refuses a FUSE parent.
- **On Unraid**, put `<new>` and `<backup>` in a share by a disk's or pool's own path
  (`/mnt/<disk or pool>/<share>/…`, such as `/mnt/disk1/nekomaru/new`), and write the old
  stores as the old containers mount them. A share appears in several views:
  `/mnt/user/<share>` and `/mnt/user0/<share>` across its disks, and
  `/mnt/<disk or pool>/<share>` for its part on one device. Paths and inodes differ from
  view to view, so `apart` also compares each path's share path, its part after
  `/mnt/<view>/`: a new folder whose share path lies in an old store's, or holds one, is
  refused, whatever the views. A new folder on one disk joins its share's folder of the
  same name on the others. `apart` refuses, as paths it cannot compare, an old store or
  new folder at a view's root (such as an old store mounted from all of `/mnt/user`) or
  under `/mnt/disks`, `/mnt/remotes`, `/mnt/addons` or `/mnt/rootshare`. It recognises
  Unraid by `/etc/unraid-version`, and stops if `/mnt/user` cannot then be read.
- An x86-64 host: releases are built for `linux/amd64` only. `docker info --format
  '{{.Architecture}}'` must print `x86_64`.
- Room for a copy of the old database directory and its dump, a copy of the media store,
  and the secret rotation's recovery point, which copies the new database and the media
  store once more. Compare `du -sh` of the old media store and database directory with
  `df -h` of their file system.
- If the release's packages are private: `docker login ghcr.io` with a token that may
  only read packages.

**Find the old instance.** Note the three containers' names, the exact images they run
(by ID), the host paths behind the server's `/data` and behind the database's data
mount, the database user and name, the client's published address, and the Compose
project the containers belong to, if any. A server that sets no `POSTGRES_DB` uses a
database named after its user. Note also where your access proxy sends its traffic,
from the proxy's own configuration: it must be the client's published address.

Two settings of the old instance must be right before the window, or a check refuses:
Prepare's `old-binding` checks the client, and step 1's `oldclosed`, with the instance
already closed, the database:
- **The old database publishes no port.** `docker port <database>` must print nothing;
  `oldclosed` (step 1) refuses a published port, which is a way to the stores it cannot
  close. The server reaches the database over their network, so remove the publication
  (on Unraid: the container's template, then Apply) and check that the site still works.
- **The old client publishes on one IPv4 address**, the one the access proxy uses, and
  nothing else: `docker port <client>` prints exactly one line, not `0.0.0.0` or `[::]`.
  `old-binding` refuses any other binding. A proxy on the same host reaches
  `127.0.0.1`; on Unraid, remove the port from the template and add
  `-p 127.0.0.1:<port>:80` to Extra Parameters.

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

**One block at a time, in this one session.** Start a block only when the last one has
returned to the prompt. Nothing else creates, removes or records the new project's
containers during the window: no second session, and no Compose command outside these
blocks. The helpers rely on this and do not detect overlapping work. First note the
session's ID, which the first command prints, in the root bash that will run the blocks,
after any `sudo` or `su`. If the session is lost while a block runs, go on only from a
new session, and only when the second command, run there, prints nothing but its header
line: no process of the lost session remains.

```sh
ps -o sid= -p $$
ps -s <session ID> -o pid,etime,args
```

**After an interrupted block**, stopped by Ctrl-C, killed, or with its session lost,
Docker may still be carrying out a start, stop or command it had accepted: it does not
cancel them when the command that asked goes away. Before anything else, run `settled`
(defined below). It waits until none of the window's containers has had an event for
five whole minutes after it started. Then read where the window stands, and run the
step again or roll back.

```sh
# Before anything is written: <new> and <backup> do not exist yet, and the directory each
# will be made in exists without links, is on no FUSE file system, lies in no old store
# by path, and is no directory of an old store under another name, a bind mount for
# instance: find compares devices and inodes. On Unraid, paths under /mnt are also
# compared by their share paths, across the share's views. So nothing this window writes
# can land in an old store.
apart() (
  media=$(readlink -e <old media path>) && data=$(readlink -e <old database path>) || exit 1
  # Unraid shows each share in several views: /mnt/user/<share> and /mnt/user0/<share>
  # across its devices, /mnt/<disk or pool>/<share> on one. Its share path is
  # /<share>/<rest>. A view's root holds every share, and /mnt/disks, /mnt/remotes,
  # /mnt/addons and /mnt/rootshare are not views of shares: neither can be compared.
  # Outside /mnt there is no share path (empty).
  inshare() {
    case "$1" in
      /mnt/disks/*|/mnt/remotes/*|/mnt/addons/*|/mnt/rootshare/*) return 1 ;;
      /mnt/?*/?*) r=${1#/mnt/}; echo "/${r#*/}" ;;
      /mnt|/mnt/*) return 1 ;;
      *) echo "" ;;
    esac
  }
  unraid=
  if [ -e /etc/unraid-version ]; then
    [ "$(stat -f -c %t /mnt/user)" = 65735546 ] \
      || { echo "apart: Unraid's share view /mnt/user could not be read" >&2; exit 1; }
    unraid=1
  elif [ "$(stat -f -c %t /mnt/user 2>/dev/null)" = 65735546 ]; then
    unraid=1
  fi
  for p in <new> <backup> <tools> "$media" "$data"; do
    case "$p" in /*) ;; *) echo "apart: $p is not an absolute path" >&2; exit 1 ;; esac
    case "$p" in *[!A-Za-z0-9._/-]*)
      echo "apart: $p holds characters this procedure does not support" >&2; exit 1 ;;
    esac
  done
  for target in <new> <backup>; do
    parent=$(dirname "$target")
    [ ! -e "$target" ] && [ ! -L "$target" ] \
      || { echo "apart: $target exists already" >&2; exit 1; }
    [ "$(readlink -e "$parent")" = "$parent" ] \
      || { echo "apart: $parent is not an existing path without links" >&2; exit 1; }
    # Written in its plain form: no //, no . or .. part, no / at the end.
    [ "$(readlink -m "$target")" = "$target" ] \
      || { echo "apart: write $target in its plain form, as $(readlink -m "$target")" >&2; exit 1; }
    # statfs of the file system the path is on: 65735546 is FUSE's type.
    fstype=$(stat -f -c %t "$parent") && [ -n "$fstype" ] \
      || { echo "apart: the file system of $parent could not be read" >&2; exit 1; }
    [ "$fstype" != 65735546 ] || {
      echo "apart: $parent is on a FUSE file system, whose inode numbers are not stable: use the disk's own path" >&2
      exit 1; }
    for store in "$media" "$data"; do
      case "$parent/" in "$store/"*) echo "apart: $target would lie in an old store" >&2; exit 1 ;; esac
      # In another view, <new> could also hold an old store: a new folder on one disk
      # joins its share's folder of the same name on the others.
      [ -n "$unraid" ] || continue
      st=$(inshare "$target") && ss=$(inshare "$store") || {
        echo "apart: $target or $store has no share path to compare: see Before the window" >&2
        exit 1; }
      [ -n "$st" ] && [ -n "$ss" ] || continue
      case "$st/" in "$ss/"*) echo "apart: $target would lie in an old store's share path" >&2; exit 1 ;; esac
      case "$ss/" in "$st/"*) echo "apart: $target would hold an old store's share path" >&2; exit 1 ;; esac
    done
    found=$(find "$media" "$data" -samefile "$parent" -print -quit 2>&1) \
      || { echo "apart: the old stores could not be searched" >&2; exit 1; }
    [ -z "$found" ] || { echo "apart: $parent is a directory of an old store" >&2; exit 1; }
  done
  echo "apart: <new> and <backup> lie outside the old stores"
)
# No file system is mounted at or below a directory: a mount there could share
# directories with an old store, whatever its path, and Docker's binds include it. The
# directory's path is plain (apart), so the kernel's escaping of other characters in
# mount paths cannot hide a mount at or under it.
nomounts() {
  local found
  case "$1" in /*) ;; *) echo "nomounts: $1 is not an absolute path" >&2; return 1 ;; esac
  case "$1" in *[!A-Za-z0-9._/-]*) echo "nomounts: $1 is not a plain path" >&2; return 1 ;; esac
  found=$(awk -v d="$1" '$5 == d || index($5, d "/") == 1 { print $5 }' /proc/self/mountinfo) \
    || return 1
  [ -z "$found" ] || { echo "nomounts: a file system is mounted at $found" >&2; return 1; }
}
# <new> and <backup> are still the directories Prepare made: real directories, with the
# device and inode it recorded, nothing mounted in them, and nothing inside them that a
# write could follow elsewhere: no symbolic link, and no file with a second name, which
# could be a file of an old store. Every block that writes to them runs only after this.
ourdirs() { ourdir <new> && ourdir <backup>; }
# One of the two: the rollback checks only <backup>, the one it writes to, so that a pair
# of names an interrupted rotation leaves in <new>/data cannot stop it.
ourdir() {
  local field found
  case "$1" in <new>) field=1 ;; <backup>) field=2 ;; *) return 1 ;; esac
  [ -d "$1" ] && [ ! -L "$1" ] && [ ! -L <backup>/dirs.txt ] \
    && [ "$(stat -c %d:%i "$1")" = "$(cut -d ' ' -f "$field" <backup>/dirs.txt 2>/dev/null)" ] \
    && nomounts "$1" \
    && found=$(find "$1" \( -type l -o -type f -links +1 \) -print -quit 2>&1) \
    && [ -z "$found" ] \
    || { echo "ourdirs: $1 is not as Prepare made it ${found:+($found)}" >&2; return 1; }
}
# Prepare, as one step that stops at the first failure: nothing is written until the
# DOCKER_ variables are unset and apart has passed.
prepare() (
  [ -z "$(env | grep '^DOCKER_')" ] \
    || { echo "prepare: unset the DOCKER_ variables first" >&2; exit 1; }
  apart || exit 1
  mkdir -m 700 <backup> && mkdir -m 755 <new> || exit 1
  stat -c %d:%i <new> <backup> | tr '\n' ' ' > <backup>/dirs.txt && ourdirs || exit 1
  readlink -e <new> <backup> <tools> || exit 1
  docker pull -q <server image> && docker pull -q <client image> \
    && docker pull -q <postgres image> || exit 1
  docker inspect --format \
    '{{index .Config.Labels "org.opencontainers.image.version"}} {{index .Config.Labels "org.opencontainers.image.revision"}}' \
    <server image> <client image> || exit 1
  {
    echo "server $(docker image inspect --format '{{.Id}}' <server image>)"
    echo "client $(docker image inspect --format '{{.Id}}' <client image>)"
    echo "sql $(docker image inspect --format '{{.Id}}' <postgres image>)"
  } > <backup>/images.tmp && mv <backup>/images.tmp <backup>/images.txt || exit 1
  echo "prepared"
)
# Removes a copy this window made, to repeat its step, and nothing else: only these
# three, as a directory without links and with nothing mounted in it.
removecopy() {
  ourdirs || return 1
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
  ourdirs || return 1
  docker ps -aq --no-trunc --filter label=com.docker.compose.project=nekomaru \
    > <backup>/new-containers.tmp && mv <backup>/new-containers.tmp <backup>/new-containers.txt
}
# The gate before Compose creates anything. The configuration Compose resolved, the
# closed window's services included, holds the five services, images by digest, binds of
# exactly the new instance's own paths that are never created when missing, the closed
# services without network, and only the client publishing, on the old client's
# address, read from its saved ports. The paths exist, have no links, and are
# neither in, nor holding, nor the same directory as an old store.
newplan() {
  local media data p store
  ourdirs || return 1
  media=$(readlink -e <old media path>) && data=$(readlink -e <old database path>) || return 1
  newcompose --profile closed config | deploycheck compose-config --root <new> \
    --old-ports /backup/ports-old.txt --publish old || return 1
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
  echo "plan: host paths as expected"
}
# The gate before any new container starts, on the recorded daemon: every container of
# the project is recorded as this window's, <new> and <backup> are Prepare's, every
# mount's source exists without links, and the project holds exactly the services
# named, each running the release's image, mounting only its own files under <new> and
# no old store, sql-closed without network and server-closed sharing only its loopback,
# with only the client publishing, on the old client's address.
newgate() {
  local ids sources src id
  samedaemon && ourdirs || return 1
  ids=$(docker ps -aq --no-trunc --filter label=com.docker.compose.project=nekomaru) \
    || return 1
  [ -n "$ids" ] || { echo "newgate: the project has no container" >&2; return 1; }
  for id in $ids; do
    grep -qx "$id" <backup>/new-containers.txt \
      || { echo "newgate: $id is not recorded as this window's" >&2; return 1; }
  done
  sources=$(docker inspect --format '{{range .Mounts}}{{println .Source}}{{end}}' $ids) \
    || return 1
  while read -r src; do
    [ -z "$src" ] || [ "$(readlink -e "$src")" = "$src" ] \
      || { echo "newgate: $src is not an existing path without links" >&2; return 1; }
  done <<< "$sources"
  docker inspect $ids | deploycheck containers --root <new> --images /backup/images.txt \
    --old "$(readlink -e <old media path>)" --old "$(readlink -e <old database path>)" \
    --old-ports /backup/ports-old.txt --publish old --services "$1"
}
# After an interrupted block: Docker carries on with what it had accepted. Waits until
# five whole minutes, all after this started, pass without an event of the window's
# containers: the project's, the copy's and the check client's. Each start, stop, exit
# or command in a container is an event, so work still under way shows.
settled() (
  samedaemon || exit 1
  start=$(date +%s)
  while :; do
    sleep 30
    now=$(date +%s)
    [ $((now - start)) -ge 300 ] || continue
    events=$(docker events --since $((now - 300)) --until "$now" \
        --filter label=com.docker.compose.project=nekomaru \
      && docker events --since $((now - 300)) --until "$now" \
        --filter container=nekomaru-old-copy --filter container=nekomaru-check) \
      || { echo "settled: Docker's events could not be read" >&2; exit 1; }
    [ -z "$events" ] && break
    printf '%s\n' "$events"
  done
  echo "no event of the window's containers for five minutes"
)
# Stops the containers this window recorded as its own, on the recorded daemon, and no
# others; ends with "the window's containers are stopped" only when each one could be
# read and is stopped, or no longer exists. It first withdraws step 9's handover record,
# so the client can start again only after a new handover completes.
stopwindow() (
  samedaemon && ourdir <backup> && rm -f <backup>/handover.txt || exit 1
  ids=$(cat <backup>/new-containers.txt <backup>/copy-container.txt \
    <backup>/check-container.txt 2>/dev/null)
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
# Both closed services exist once and report stopped, each read on its own: a read that
# fails is not a stop, whatever it printed.
closedstopped() {
  local s id running
  for s in sql-closed server-closed; do
    id=$(newid "$s") && [ -n "$id" ] && [ "$(printf '%s\n' "$id" | wc -l)" -eq 1 ] \
      || { echo "closedstopped: not one $s container" >&2; return 1; }
    running=$(docker inspect --format '{{.State.Running}}' "$id") && [ "$running" = false ] \
      || { echo "closedstopped: $s is not stopped" >&2; return 1; }
  done
  echo "closed services stopped"
}
# Step 9's handover, stopping at the first check that fails: the five containers gated
# and the closed ones stopped, then the production database started and ready, then the
# server started, ready and verified. Run again after a failure, it starts nothing that
# has not passed its checks. Each run first withdraws an earlier run's record, and
# copies the recorded containers to a new file of its own. Only a run whose verify
# report is the rotation's step 13 report, with the recorded containers unchanged
# since its start, renames that copy to <backup>/handover.txt.
handover() (
  ourdir <backup> && rm -f <backup>/handover.txt <backup>/handover.?????? \
    && held=$(mktemp <backup>/handover.XXXXXX) \
    && cp <backup>/new-containers.txt "$held" || exit 1
  newgate sql-closed,server-closed,sql,server,client && closedstopped || exit 1
  docker start "$(newid sql)" > /dev/null || exit 1
  for i in $(seq 1 60); do
    docker exec "$(newid sql)" pg_isready -q -h 127.0.0.1 -U <user> -d <database name> \
      && { echo "database ready"; break; }
    [ "$i" -lt 60 ] || { echo "handover: the database did not answer" >&2; exit 1; }
    sleep 2
  done
  newgate sql-closed,server-closed,sql,server,client && closedstopped || exit 1
  docker start "$(newid server)" > /dev/null \
    && docker cp <tools>/secret-rotation.py "$(newid server)":/tmp/secret-rotation.py \
    && docker exec "$(newid server)" python3 /tmp/secret-rotation.py wait-ready 300 \
    || exit 1
  report=$(docker exec "$(newid server)" python3 /tmp/secret-rotation.py verify)
  verified=$?
  printf '%s\n' "$report"
  [ "$verified" -eq 0 ] && [ -s <backup>/rotation/verify-after.txt ] \
    && printf '%s\n' "$report" | cmp -s - <backup>/rotation/verify-after.txt \
    || { echo "handover: verify does not report what the rotation's step 13 did" >&2; exit 1; }
  ourdir <backup> && cmp -s "$held" <backup>/new-containers.txt \
    || { echo "handover: the recorded containers changed during the handover" >&2; exit 1; }
  mv -T "$held" <backup>/handover.txt && echo "handover complete"
)
# The last handover ended verified, for the containers this window has recorded, and
# the database and server it handed over still run.
handedover() {
  local s id running
  ourdir <backup> && [ -f <backup>/handover.txt ] \
    && cmp -s <backup>/handover.txt <backup>/new-containers.txt \
    || { echo "handedover: no completed handover of this window's containers" >&2; return 1; }
  for s in sql server; do
    id=$(newid "$s") && [ -n "$id" ] && [ "$(printf '%s\n' "$id" | wc -l)" -eq 1 ] \
      && running=$(docker inspect --format '{{.State.Running}}' "$id") \
      && [ "$running" = true ] \
      || { echo "handedover: the handed-over $s is not running" >&2; return 1; }
  done
  echo "handover completed"
}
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

**Prepare**, with the helpers defined: `prepare` checks that no `DOCKER_` variable is set,
so that every command reaches the same Docker daemon, and that `<new>` and `<backup>`
will lie outside the old stores; only then does it create them and record their device
and inode. It pulls the release's images, shows what they are, and records the images
the new containers must run. It stops at the first failure, and writes nothing before
its checks have passed.

```sh
umask 077
prepare
```

Check: `apart` ends `lie outside the old stores`; `readlink` prints the three paths
exactly as you wrote them; both images name the release's version and commit; it ends
with `prepared`.

Then record the daemon, check that this host's Compose refuses a missing bind source
rather than creating it, and record the count query and the old client's address:

```sh
if ourdirs; then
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
fi
```

Check: `one Docker daemon`; `Compose refuses a missing bind source and creates nothing`,
or stop: this Compose would create a mistyped source; the last command prints the one
address the old client publishes, which your access proxy reaches. It refuses any other
binding, such as one on every interface or on several: this procedure supports only
that, so stop. The new client is created on that address and started at step 9, when
you reopen; every gate reads it from `ports-old.txt`, never from what you type.

<a id="steps"></a>

## Steps

Stop at any step whose check fails, and follow [Rolling back](#rolling-back).

Run the window as root, in bash. If you open a new shell, define the helpers of
[Before the window](#before) again: the steps use them. Every block that writes to
`<new>` or `<backup>` runs only after `ourdirs` has passed. Compose runs only through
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
   ourdirs && docker inspect --format \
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
   ourdirs && [ ! -e <backup>/database-old ] \
     && cp -a "$(readlink -e <old database path>)" <backup>/database-old \
     && [ -d <backup>/database-old ] && [ ! -L <backup>/database-old ] && echo 'database copied'
   ```

   Check: all three report `false`; `olddbcheck` prints `PG_VERSION 11` and `database
   layout covered`; `database copied`, a directory of its own (the path is resolved
   first, as at step 3). To repeat this step, first run `removecopy
   <backup>/database-old`. Then run the copy and dump it:

   ```sh
   if ourdirs; then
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
   fi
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
   old_media=$(readlink -e <old media path>) && echo "$old_media" && ourdirs \
     && manifest "$old_media" > <backup>/media-old.tmp \
     && mv <backup>/media-old.tmp <backup>/media-old.txt \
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
   `BASE_URL`. Leave `PORT`: the checks below set it from the old client's saved ports.

   ```sh
   if ourdirs; then
   cp <tools>/docker-compose.yml <new>/
   cp <tools>/env.example <new>/.env     # then fill it in
   cp -p <old config.yaml> <new>/config.yaml
   mkdir -m 755 <new>/database && echo 'database directory created'
   fi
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
   if ourdirs; then
   addr=$(deploycheck old-binding /backup/ports-old.txt) \
     && sed -i "s|^PORT=.*|PORT=$addr|" <new>/.env && grep '^PORT=' <new>/.env
   newcompose config --quiet && echo 'settings complete'
   grep -n '<' <new>/.env
   docker inspect --format '{{.Name}} {{index .Config.Labels "com.docker.compose.project"}}' \
     <client> <server> <database>
   ids=$(docker ps -aq --filter label=com.docker.compose.project=nekomaru) \
     && [ -z "$ids" ] && echo 'project nekomaru has no container'
   [ -d <new>/database ] && [ -z "$(ls -A <new>/database)" ] && echo 'database directory empty'
   newplan
   fi
   ```

   Check: `database directory created`; `PORT=` names the old client's address;
   `settings complete`; `grep` finds no `<` left from
   the template; none of the old containers is in project `nekomaru`, and `project
   nekomaru has no container`: Compose would otherwise take over containers of that
   project, which upstream's file gives the same service names; `database directory
   empty`; `newplan` lists the three services as expected and ends with `plan: host paths
   as expected`.

5. **Create the new database, check it, start it, and restore the dump into it.** It is
   the closed window's database, `sql-closed`, with no network.

   ```sh
   ids=$(docker ps -aq --filter label=com.docker.compose.project=nekomaru) && [ -z "$ids" ] \
     && newplan \
     && { newcompose --profile closed up --no-start --no-deps --no-recreate sql-closed; newrecord; }
   ```

   ```sh
   newgate sql-closed && docker start "$(newid sql-closed)"
   ```

   Check: the project is still empty, so everything recorded is this window's; `newplan`
   ends as at step 4; `newgate` lists `sql-closed` as expected and ends with `containers:
   as expected`: the container runs the release's PostgreSQL image, has no network, and
   mounts `<new>/database` and nothing else. Only then does it start. If creation fails,
   for a missing directory for instance, nothing was created on the host: the binds never
   create their source. Then restore:

   ```sh
   if ourdirs; then
   ready=no
   for i in $(seq 1 60); do
     docker exec "$(newid sql-closed)" pg_isready -q -h 127.0.0.1 -U <user> -d <database name> \
       && { ready=yes; break; }
     sleep 2
   done; echo "database ready: $ready"
   docker exec -i "$(newid sql-closed)" pg_restore -U <user> -d <database name> --exit-on-error \
     --single-transaction < <backup>/database.dump && echo 'restore complete'
   docker exec "$(newid sql-closed)" psql -U <user> -d <database name> -c 'ANALYZE'
   docker exec -i "$(newid sql-closed)" psql -U <user> -d <database name> -At -v ON_ERROR_STOP=1 \
     < <backup>/count.sql > <backup>/counts-restored.tmp \
     && mv <backup>/counts-restored.tmp <backup>/counts-restored.txt
   deploycheck compare-counts /backup/counts-old.txt /backup/counts-restored.txt
   fi
   ```

   Check: the database is ready, after its first-start setup (the wait asks over TCP,
   which that setup does not open); the restore prints `restore complete`; the
   comparison says `row counts and contents` and ends with `tables: identical`. If the
   restore fails, nothing of it was kept: run `docker rm -f "$(newid sql-closed)"`, then
   `removecopy <new>/database && mkdir -m 755 <new>/database`, and start this step again.

6. **Create the server and start it, still closed.** It is the closed window's server,
   `server-closed`, which shares only the database's loopback and reaches the database
   there. It applies the release's migrations as it starts. The client is created only
   at step 9.

   ```sh
   newplan \
     && { newcompose --profile closed up --no-start --no-deps --no-recreate server-closed; newrecord; }
   ```

   ```sh
   newgate sql-closed,server-closed && docker start "$(newid server-closed)"
   ```

   Check: `newplan` ends as at step 4; `newgate` lists the two as expected and ends with
   `containers: as expected`: the server mounts `<new>/data`, and `<new>/config.yaml`
   read-only, shares the database's network and nothing else, publishes nothing, and
   runs the release's image. Only then does it start.

   ```sh
   if ourdirs; then
   docker cp <tools>/secret-rotation.py "$(newid server-closed)":/tmp/secret-rotation.py
   docker exec "$(newid server-closed)" python3 /tmp/secret-rotation.py wait-ready 300
   docker exec "$(newid sql-closed)" psql -U <user> -d <database name> -Atc \
     'SELECT version_num FROM alembic_version'
   docker exec -i "$(newid sql-closed)" psql -U <user> -d <database name> -At -v ON_ERROR_STOP=1 \
     < <backup>/count.sql > <backup>/counts-migrated.tmp \
     && mv <backup>/counts-migrated.tmp <backup>/counts-migrated.txt
   deploycheck compare-counts --counts-only /backup/counts-old.txt /backup/counts-migrated.txt
   docker exec "$(newid server-closed)" python3 /tmp/secret-rotation.py verify
   docker exec "$(newid server-closed)" python3 -c "import json, urllib.request; \
   c = json.load(urllib.request.urlopen(urllib.request.Request('http://127.0.0.1:6666/info', \
   headers={'Accept': 'application/json'})))['config']; \
   print(c['name'], c['videoDownloader'], c['importSites'])"
   docker ps -a --filter label=com.docker.compose.project=nekomaru --format '{{.Names}} {{.Status}}'
   fi
   ```

   Check: the wait ends ready; the migration is the release's last (`9c3f6a1e2d47` for
   1.0.0); the comparison of `row counts only` ends with `tables: identical` (the
   migrations add an index and a column, which changes rows' contents but not their
   number); `verify` reports `content files missing: 0` and `generated thumbnails
   missing: 0`; the server reports the name you set, and lists `zerochan` among its
   import sites when its username is set; and the two closed containers run, with no
   client.

   The second value says whether the video downloader runs. It runs in a sandbox that
   needs the container to be allowed to create user namespaces, which Docker's default
   seccomp profile may refuse ([SEC-001](project/DECISIONS.md#sec-001)). If it says
   `False`, the server's log names the reason; every other import still works, and links
   that need the video downloader are refused with a clear message. Allowing the sandbox
   (a seccomp profile that permits it) widens what the container may do: decide it
   separately, not during the window.

7. **Rotate the server secret** on the new instance: follow
   [OPERATIONS](OPERATIONS.md#rotate-secret) from its step 1, with `<backup>/rotation` as
   its backup folder. Its `<server>` and `<database>` are `server-closed` and
   `sql-closed`, as `docker ps -a --filter label=com.docker.compose.project=nekomaru`
   names them; there is no `<client>` yet, so leave it out of its commands. Its server
   image is the release's; its host paths are `<new>/data` and `<new>/database`. Run it
   as root, since its checks read the new database's private directory.

   First check that its folder is still free, inside the recorded `<backup>`; then, before
   each of its steps, check the directories again, and go on only when the check prints
   `directories as made`:

   ```sh
   ourdirs && [ ! -e <backup>/rotation ] && echo 'rotation folder free'
   ourdirs && echo 'directories as made'
   ```

   Within this window three of its steps change:
   - its step 1 has no client to stop;
   - its step 15 starts nothing, and its checks of the links are made at step 8;
   - its step 16, restoring the other users' passwords, waits until step 9 has reopened.

   Its step 17 gives the two containers back the policy it recorded, `no`.

   If a rotation is interrupted while it moves a file, the file has two names in
   `<new>/data` until its `apply` is run again, which finishes the move; until then
   `ourdirs` refuses, naming one of them. Finish it as the rotation's rollback section
   says (*Finish*), and `ourdirs` passes again. A rollback of the whole window is not
   held up by such a pair: it checks only `<backup>`.

   Within this window the rotation takes only its own steps, or that same operation's
   *Finish*: both leave its step 13 report in `<backup>/rotation`, the report step 9's
   `handover` compares with. If its rollback section calls for anything else, do not
   follow it here: a new recovery point in a new backup folder, a new operation, or
   restoring its recovery point. Roll the whole window back instead
   ([Rolling back](#rolling-back)), which leaves the old instance as it was, and plan a
   new window.

8. **Check the new instance, still closed**, through a throwaway copy of the client with
   no network at all: it serves the media and the pages from `<new>/data` like the real
   client, and only this shell reaches it, with `docker exec`. Create it, check that it
   has no network, no published port and only `<new>/data` read-only, then start it.

   ```sh
   if ourdirs; then
   docker create --name nekomaru-check --network none --log-driver none \
     -v <new>/data:/data:ro -e BACKEND_HOST=127.0.0.1 -e BASE_URL=/ <client image> \
     > <backup>/check-container.tmp && mv <backup>/check-container.tmp <backup>/check-container.txt
   fi
   [ "$(docker inspect --format '{{.HostConfig.NetworkMode}} {{len .HostConfig.PortBindings}} {{range .Mounts}}{{.Source}}:{{.Destination}}:{{.RW}}{{end}}' nekomaru-check)" \
     = "none 0 <new>/data:/data:false" ] \
     && docker start nekomaru-check > /dev/null && echo 'check client running, without network'
   ```

   Then, through it:

   ```sh
   # One request: its status, "none" without one, and "200-incomplete" when a 200's body
   # did not arrive whole. It takes $2 seconds at most (15 by default), reading 5.
   status() {
     local out rc code
     out=$(timeout "${2:-15}" docker exec nekomaru-check wget -q -T 5 -S -O /dev/null \
       "http://127.0.0.1/$1" < /dev/null 2>&1)
     rc=$?
     code=$(printf '%s\n' "$out" | awk '$1 ~ /^HTTP\// { print $2; exit }')
     [ "$code" != 200 ] || [ "$rc" = 0 ] || code=200-incomplete
     echo "${code:-none}"
   }
   # Up to 30 s in all for the page, then the links, only once it has answered.
   end=$((SECONDS + 30)) page=none
   while left=$((end - SECONDS)); [ "$left" -gt 0 ]; do
     page=$(status '' "$((left < 15 ? left : 15))"); [ "$page" = 200 ] && break
     [ $((end - SECONDS)) -le 1 ] || sleep 1
   done
   echo "page: $page"
   if [ "$page" = 200 ]; then
     while read -r path; do status "$path"; done < <backup>/rotation/urls-new.txt | sort | uniq -c
     while read -r path; do status "$path"; done < <backup>/rotation/urls-old.txt | sort | uniq -c
   fi
   docker logs --tail 50 "$(newid server-closed)"
   docker rm -f nekomaru-check
   ```

   Check: `check client running, without network`; `page: 200`, after waiting 30 s at
   most for the check client to answer (without the wait, its first requests can get no
   answer); every new link answers `200` and every old one `404`, as the rotation's
   step 15 expects; the server's log shows no error. A request without an answer in time
   shows `none`, and one whose body was cut short `200-incomplete`. Then decide: accept (step 9), or [roll back](#rolling-back),
   which still loses nothing. Signing in through a browser waits for step 9: before then
   nothing of the new instance can be reached from outside.

9. **Accept and reopen.** First check that nothing wrote to the old media store during the
   window, and stop the closed window's server and database. Then create the production
   containers over the same data and check them. Starting the production database is
   the acceptance: from then on the new instance may be reachable, even before its
   client starts, on a host whose Docker lets other machines reach bridge networks.

   ```sh
   if ourdirs; then
   manifest "$(readlink -e <old media path>)" > <backup>/media-old-at-reopening.txt
   deploycheck compare-manifests /backup/media-old.txt /backup/media-old-at-reopening.txt
   fi
   docker stop "$(newid server-closed)" > /dev/null && docker stop "$(newid sql-closed)" > /dev/null
   closedstopped
   newplan \
     && { newcompose up --no-start --no-deps --no-recreate sql server client; newrecord; }
   ```

   Check: `entries: identical`: the old store is as step 3 recorded it, so the copy holds
   everything; `closed services stopped`; `newplan` ends as before. Then accept, with
   `handover`, which stops at the first check that fails and starts nothing unchecked:

   ```sh
   handover
   ```

   Check: it ends with `handover complete`, after `containers: as expected` and `closed
   services stopped` twice, `database ready`, the server ready, and `verify`'s report,
   which `handover` itself compares with the rotation's step 13 report
   (`<backup>/rotation/verify-after.txt`). Only one database runs on the data. If it
   stopped earlier, find out why (after `settled`, if it was interrupted), then run it
   again or roll back. A run leaves a record
   only once it renames it into place, its last action before `handover complete`, so
   the client cannot start until a run has got that far. Then start the client, which
   reopens through the access proxy:

   ```sh
   handedover && newgate sql-closed,server-closed,sql,server,client && closedstopped \
     && docker start "$(newid client)" > /dev/null \
     && docker port "$(newid client)" | diff - <backup>/ports-old.txt && echo 'same address'
   ```

   Check: `handover completed`, which also requires the handed-over database and server
   to be running; `containers: as expected`, the client publishing the old
   address from `ports-old.txt` and nothing else; `same address`. Then, in a fresh private window
   through the access proxy, sign in as the administrator with the new password, open the
   post list and several posts, their media and a tag; then the companion extension.
   Then the rotation's step 16.

10. **Afterwards.** Keep the old containers, stopped with restart policy `no`, the old
    database and media directories, and `<backup>` for a retention period of your
    choosing, then remove them, with the closed window's two stopped containers.

<a id="rolling-back"></a>

## Rolling back

Before step 9's `handover` starts the production database, from wherever the window
stopped, an interrupted step included: after an interrupted block, first `settled`, as
[*One block at a time*](#before) says. Each step below looks at what the window had
recorded, so the same steps apply from every point; a record exists only when it was
written whole. Do them in order, and stop at a check that fails. Once the production
database has started, the same steps apply, but going back then discards everything
written to the new instance since: decide that first.

1. **Stop the window's own containers**, and keep them for a later look: those recorded
   in `new-containers.txt`, `copy-container.txt` and `check-container.txt`, and no others. Before step 2 there
   are none, and nothing is done.

   ```sh
   stopwindow
   ```

   Check: it ends with `the window's containers are stopped`. A container it cannot read
   stops it: find out why before going on. It first withdraws step 9's handover record,
   so the window's client cannot start again unless a new `handover` completes.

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
   elif ourdir <backup> && docker exec -i <database> psql -U <user> -d <database name> -At -v ON_ERROR_STOP=1 \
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
   elif ourdir <backup> && manifest "$(readlink -e <old media path>)" > <backup>/media-rollback.tmp \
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

<a id="updating"></a>

## Updating to a later release

For an instance deployed with this procedure, and a later release that changes the server
and client images, with the same database schema and no new setting or change to stored
data in its notes. Its compose file may also change the containers' names and Unraid's
display labels, and nothing else ([OPS-004](project/DECISIONS.md#ops-004)). The update
replaces all three containers: it stops and removes them, then creates them from the new
files, the database first and alone. The database's data directory and the media store
are not touched. The site is down for the half minute or so this takes. Before and after,
users and the server's own jobs can write to the database, and the way back keeps what
they wrote. The dump taken at step 2 is the database before the update, for a damaged
database only.

**What must hold, and when it is checked.** The server migrates its database to its
image's newest revision whenever it starts, and putting the old images back cannot undo
a migration. Release notes describe the changes since the release before, so a skipped
release can bring a migration they do not mention. So the database's revision must be
the one head of each server image that will start, read from the image without starting
it. Two database servers on one data directory can corrupt it, and PostgreSQL cannot
always see a second one in another container. And the update changes the images and at
most the containers' names and `net.unraid.docker.*` labels: no mount, no published
address, no network, no other setting. So:
- the compose file in place must be the running release's own, byte for byte;
- the new release's compose file, resolved with the same settings and every profile
  enabled, must equal it but for each service's `container_name` and
  `net.unraid.docker.*` labels, and no container name may be another service's name;
- `.env` may differ from the backed-up settings only in the two image lines; no other
  line may name either image variable. It must keep a plain form that this check reads
  as Compose does: blank lines, comments, and `NAME=value` lines whose values hold only
  letters, digits and `@:/._+-`. And it may set no `COMPOSE_` or `DOCKER_` option but
  the project's name;
- each container must run as the settings in place describe it, as Compose's
  configuration hash of each service shows, on the one network the file gives every
  service;
- no PostgreSQL server but the instance's own works in its database's cluster, and none
  at all when the database is started. A server is found by the cluster it works in,
  known by its system identifier, whatever container runs it and whatever path or
  mount reaches its files. No container but the database's mounts its data directory;
- every start names its services, with orphan removal off: the database alone, then
  the server and the client.

`update` and `back` check these, and that the backup is this instance's, immediately
before they change anything; every command stops at the first failure. If a check fails,
nothing has changed. A release whose compose file changes anything else needs a window,
planned from this document's steps.

`<new>` is the instance's directory (its `docker-compose.yml` and `.env`), `<backups>` a
private directory for update backups, `<client address>` the address in `.env`'s `PORT`,
`<user>` and `<database name>` `.env`'s `POSTGRES_USER` and `POSTGRES_DB`, `<old tag>` the
running release's tag and `<tag>` the new release's, such as `v1.1.0` and `v1.2.0`. The
running release's version is the one `versions` prints. The new release's digests come
from its GitHub release; step 1 downloads both releases' compose files.

Run the blocks one at a time, in one root bash session: finding PostgreSQL servers reads
every process's working directory, which only root may. Every command reaches Docker
through `dk`, without the shell's `DOCKER_` variables, as the deployment's Compose did;
the backup records that daemon. Keep the old images until the update is accepted: the
way back starts them again. **After an interruption**, in this session or a new one with
the helpers defined again and `u` set to the backup folder: an interrupted backup is
simply made again. After an interrupted update or way back, or a failed check after
either, take the way back: it starts from whatever containers are left, none included.

1. **Define the helpers, and prepare.** Nothing changes yet.

   ```sh
   umask 077
   dk() { env -i PATH="$PATH" HOME="$HOME" docker "$@"; }
   # Compose for the instance, with the compose file and settings given, paths resolved
   # from <new>; nk with the file and settings in place.
   nkf() {
     local file=$1 settings=$2; shift 2
     dk compose --project-name nekomaru --project-directory <new> --file "$file" \
       --env-file "$settings" "$@"
   }
   nk() { nkf <new>/docker-compose.yml <new>/.env "$@"; }
   # One setting's value from a settings file: exactly one line.
   envval() {
     local v
     v=$(sed -n "s/^$2=//p" "$1") && [ -n "$v" ] \
       && [ "$(printf '%s\n' "$v" | wc -l)" = 1 ] && printf '%s\n' "$v"
   }
   # A settings file in a form this check reads as Compose does: a readable file of
   # printable ASCII, tabs and line ends only (no NUL or other byte, which would turn
   # grep's binary mode on); each line blank, a comment, or NAME=value with a value of
   # letters, digits and @:/._+- only (no quote, space, $ or backslash). And no Compose
   # or Docker option among the names but the project's, so the settings select no
   # profile and change nothing about how Compose runs.
   plainenv() {
     local bad
     [ -f "$1" ] && [ -r "$1" ] || { echo "plainenv: $1 cannot be read" >&2; return 1; }
     bad=$(LC_ALL=C tr -d '\t\n -~' < "$1" | wc -c) && [ "$bad" = 0 ] \
       || { echo "plainenv: $1 holds a byte outside printable ASCII" >&2; return 1; }
     if LC_ALL=C grep -aEvx '[[:blank:]]*|#.*|[A-Za-z_][A-Za-z0-9_]*=[A-Za-z0-9@:/._+-]*' "$1" \
       | grep -aq .; then
       echo "plainenv: $1 has a line outside the plain form" >&2; return 1
     fi
     if LC_ALL=C grep -aE '^(COMPOSE|DOCKER)_' "$1" | grep -aqvx 'COMPOSE_PROJECT_NAME=nekomaru'; then
       echo "plainenv: $1 sets a Compose or Docker option" >&2; return 1
     fi
   }
   # <new>'s compose file is, byte for byte, the file given.
   pinned() {
     cmp -s <new>/docker-compose.yml "$1" \
       || { echo "pinned: <new>/docker-compose.yml is not $1" >&2; return 1; }
   }
   # The full IDs of a service's containers of the project, in any state; oneid wants
   # exactly one.
   svcids() {
     dk ps -aq --no-trunc --filter label=com.docker.compose.project=nekomaru \
       --filter "label=com.docker.compose.service=$1"
   }
   oneid() {
     local ids
     ids=$(svcids "$1") || return 1
     [ -n "$ids" ] && [ "$(printf '%s\n' "$ids" | wc -l)" = 1 ] \
       || { echo "oneid: $1 has not exactly one container" >&2; return 1; }
     printf '%s\n' "$ids"
   }
   # The instance runs as the compose file given, in place, and the settings given (.env
   # by default) describe it: each service is one container, running, created by
   # Compose from <new>'s file with the configuration hash they give it (images, names,
   # labels, mounts, ports and environment), and attached to nekomaru_default alone, the
   # network the file gives every service.
   current() (
     settings=${2:-<new>/.env}
     pinned "$1" && hashes=$(nkf <new>/docker-compose.yml "$settings" config --hash='*') \
       || exit 1
     for s in sql server client; do
       id=$(oneid "$s") || exit 1
       info=$(dk inspect --format \
         '{{.State.Running}} {{index .Config.Labels "com.docker.compose.project.config_files"}} {{index .Config.Labels "com.docker.compose.config-hash"}}{{range $k, $v := .NetworkSettings.Networks}} {{$k}}{{end}}' \
         "$id") || exit 1
       want=$(printf '%s\n' "$hashes" | sed -n "s/^$s //p")
       [ -n "$want" ] && [ "$info" = "true <new>/docker-compose.yml $want nekomaru_default" ] \
         || { echo "current: $s is not running as the settings describe it" >&2; exit 1; }
     done
     echo "current: the instance in <new>, running as its settings describe it"
   )
   # The new release's compose file, resolved with the settings given and every profile
   # enabled, equals the one in place but for each service's container_name and
   # net.unraid.docker.* labels; and no container name is another service's name,
   # container name or network alias, compared as DNS compares them, without case.
   # Compared by the new server image's Python, without network.
   onlynames() (
     set -o pipefail
     a=$(nkf <new>/docker-compose.yml "$1" --profile '*' config --format json) \
       && b=$(nkf <backups>/docker-compose-<tag>.yml "$1" --profile '*' config --format json) \
       || exit 1
     printf '%s\n%s\n' "$a" "$b" | dk run --rm -i --network none --log-driver none \
       --entrypoint python3 <server image> -c '
   import copy, json, sys
   text = sys.stdin.read()
   decoder = json.JSONDecoder()
   a, end = decoder.raw_decode(text)
   b, _ = decoder.raw_decode(text[end:].lstrip())
   def plain(config):
       config = copy.deepcopy(config)
       for service in config.get("services", {}).values():
           service.pop("container_name", None)
           labels = {k: v for k, v in (service.pop("labels", None) or {}).items()
                     if not k.startswith("net.unraid.docker.")}
           if labels:
               service["labels"] = labels
       return config
   if plain(a) != plain(b):
       sys.exit("onlynames: the new compose file changes more than names and Unraid labels")
   services = b.get("services", {})
   def names(name, service):
       found = {name, service.get("container_name") or ""}
       for network in (service.get("networks") or {}).values():
           found.update((network or {}).get("aliases") or [])
       return {n.lower() for n in found}
   for name, service in services.items():
       own = (service.get("container_name") or "").lower()
       if own and any(own in names(other, s) for other, s in services.items() if other != name):
           sys.exit("onlynames: the container name %s is another service'"'"'s name" % own)
   print("compose: " + ("the same" if a == b else "names and Unraid labels change, nothing else"))'
   )
   # A directory, by path and device and inode; a database container's data directory.
   dirof() {
     local ino
     [ -n "$1" ] && [ -d "$1" ] && ino=$(stat -c %d:%i "$1") && printf '%s %s\n' "$1" "$ino"
   }
   dbdir() {
     local src
     src=$(dk inspect --format \
       '{{range .Mounts}}{{if eq .Destination "/var/lib/postgresql"}}{{.Source}}{{end}}{{end}}' "$1") \
       && dirof "$src"
   }
   # The head revision of a server image, read without its entrypoint, which migrates,
   # and without network; the settings it needs to load are placeholders.
   imagehead() (
     set -o pipefail
     dk run --rm --network none --log-driver none -e PYTHONPATH=/opt/app \
       -e POSTGRES_USER=none -e POSTGRES_PASSWORD=none -e POSTGRES_HOST=none \
       --entrypoint alembic "$1" heads | sed -n 's/ (head)$//p'
   )
   # The database is at the one head of every server image given: none would migrate it.
   sameschema() (
     db=$(nk exec -T sql psql -U <user> -d <database name> -Atc \
       'SELECT version_num FROM alembic_version') || exit 1
     for image in "$@"; do
       head=$(imagehead "$image") || exit 1
       for v in "$db" "$head"; do
         case "$v" in ''|*[!0-9a-f]*) echo "sameschema: a revision could not be read" >&2; exit 1 ;; esac
       done
       [ "$head" = "$db" ] \
         || { echo "sameschema: database $db, $image $head: plan a window" >&2; exit 1; }
     done
     echo "schema $db, the head of each image"
   )
   # The database accepts connections, within two minutes: after a stop that took too
   # long, it first recovers.
   dbready() {
     local end=$((SECONDS + 120))
     while [ "$SECONDS" -lt "$end" ]; do
       nk exec -T sql pg_isready -q -t 5 -U <user> -d <database name> \
         && { echo "database ready"; return 0; }
       sleep 2
     done
     echo "dbready: the database did not accept connections in two minutes" >&2; return 1
   }
   # The client serves the page and the API: both requests complete, with 200, within
   # two minutes in all.
   ready() {
     local end=$((SECONDS + 120)) left page=unread api=unread
     while :; do
       left=$((end - SECONDS)); [ "$left" -gt 0 ] || break
       page=$(curl -sf --max-time "$((left < 5 ? left : 5))" -o /dev/null -w '%{http_code}' \
         http://<client address>/) || page=failed
       left=$((end - SECONDS)); [ "$left" -gt 0 ] || break
       api=$(curl -sf --max-time "$((left < 5 ? left : 5))" -H 'Accept: application/json' \
         -o /dev/null -w '%{http_code}' http://<client address>/api/info) || api=failed
       [ "$page $api" = "200 200" ] && { echo "ready: frontend 200, api 200"; return 0; }
       [ $((end - SECONDS)) -gt 2 ] || break
       sleep 2
     done
     echo "ready: frontend $page, api $api, in two minutes" >&2; return 1
   }
   # The server and client containers, with the version their images name.
   versions() {
     local server client
     server=$(oneid server) && client=$(oneid client) \
       && dk inspect --format '{{.Name}} {{index .Config.Labels "org.opencontainers.image.version"}}' \
         "$server" "$client"
   }
   dk compose version
   mkdir -p <backups> \
     && curl -fsSL -o <backups>/docker-compose-<old tag>.yml \
       https://raw.githubusercontent.com/kottmans/nekomaru/<old tag>/deploy/docker-compose.yml \
     && curl -fsSL -o <backups>/docker-compose-<tag>.yml \
       https://raw.githubusercontent.com/kottmans/nekomaru/<tag>/deploy/docker-compose.yml \
     && dk pull -q <server image> && dk pull -q <client image> \
     && dk inspect --format \
       '{{index .Config.Labels "org.opencontainers.image.version"}} {{index .Config.Labels "org.opencontainers.image.revision"}}' \
       <server image> <client image> \
     && current <backups>/docker-compose-<old tag>.yml && versions && plainenv <new>/.env \
     && running=$(envval <new>/.env SERVER_IMAGE) && sameschema "$running" <server image> \
     && onlynames <new>/.env
   ```

   Check: a Compose version; both images name the new version and the tagged commit;
   `current: …`; both containers naming the running version, `<old tag>` without its
   `v`; `schema <revision>, the head of each image`; `compose: the same` or `compose:
   names and Unraid labels change, nothing else`. If `pinned` refuses, the compose file
   in place is not the running release's: compare the two, and find out why before going
   on. If `onlynames` refuses, the release changes its compose file in another way: plan
   a window. If `plainenv` refuses, rewrite that line of `.env` in the plain form, or remove
   it, first.

2. **Back up**, into a new private folder of `<backups>` made for this attempt: a retry
   makes another one and never replaces a recovery point. It records the instance, the
   daemon and the database's data directory, the settings and compose file in place and
   what Compose resolves them to, and a dump `pg_restore` can read; it is complete only
   once all of these are there. The next steps use the folder it prints as `$u`, and
   `backup` refuses to replace it in the same session.

   ```sh
   backup() {
     local d daemon sql db
     [ -z "${u:-}" ] || { echo "backup: this session's backup is $u; the way back uses it" >&2; return 1; }
     current <backups>/docker-compose-<old tag>.yml && daemon=$(dk info --format '{{.ID}}') \
       && [ -n "$daemon" ] && sql=$(oneid sql) && db=$(dbdir "$sql") || return 1
     mkdir -p <backups> && d=$(mktemp -d <backups>/update.XXXXXX) || return 1
     printf 'new %s\ndaemon %s\ndatabase %s\n' <new> "$daemon" "$db" > "$d/record" \
       && cp -p <new>/.env "$d/env" && cp -p <new>/docker-compose.yml "$d/docker-compose.yml" \
       && nk config > "$d/config.yml" \
       && nk exec -T sql pg_dump -U <user> -Fc <database name> > "$d/database.part" \
       && nk exec -T sql pg_restore --list < "$d/database.part" > "$d/database.list" \
       && mv "$d/database.part" "$d/database.dump" && touch "$d/complete" \
       || { echo "backup: incomplete, in $d" >&2; return 1; }
     u=$d
     echo "backup complete: $u"
   }
   # $u is a complete backup of this instance, on this daemon, and its data directory is
   # the one the database container uses, or, with no database container, the one there.
   ours() {
     local daemon record ids db
     [ -n "${u:-}" ] && [ -f "$u/complete" ] \
       || { echo "ours: \$u is not a complete backup" >&2; return 1; }
     daemon=$(dk info --format '{{.ID}}') && record=$(cat "$u/record") && ids=$(svcids sql) \
       || return 1
     case $(printf '%s' "$ids" | grep -c .) in
       0) db=$(dirof "$(sed -n 's/^database \(.*\) [0-9]*:[0-9]*$/\1/p' "$u/record")") ;;
       1) db=$(dbdir "$ids") ;;
       *) echo "ours: the database has more than one container" >&2; return 1 ;;
     esac || return 1
     [ "$record" = "$(printf 'new %s\ndaemon %s\ndatabase %s' <new> "$daemon" "$db")" ] \
       || { echo "ours: \$u is not this instance's backup, on this daemon and database directory" >&2; return 1; }
   }
   # The containers, in any state, that mount the recorded data directory.
   mounting() (
     src=$(sed -n 's/^database \(.*\) [0-9]*:[0-9]*$/\1/p' "$u/record") && [ -n "$src" ] \
       && ids=$(dk ps -aq --no-trunc) || exit 1
     for id in $ids; do
       m=$(dk inspect --format '{{range .Mounts}}{{println .Source}}{{end}}' "$id") || exit 1
       if printf '%s\n' "$m" | grep -qxF "$src"; then printf '%s\n' "$id"; fi
     done
   )
   # The host's PostgreSQL server processes working in the recorded cluster, by process
   # ID. Every server process keeps its working directory in its cluster's data
   # directory; the cluster is known by the system identifier in global/pg_control,
   # whatever container runs the server and whatever path or mount reaches the files.
   servers() (
     [ "$(id -u)" = 0 ] || { echo "servers: run as root, to see every process" >&2; exit 1; }
     src=$(sed -n 's/^database \(.*\) [0-9]*:[0-9]*$/\1/p' "$u/record") && [ -n "$src" ] \
       && pgdata=$(find "$src" -maxdepth 3 -name PG_VERSION -type f -printf '%h\n') || exit 1
     [ -n "$pgdata" ] && [ "$(printf '%s\n' "$pgdata" | wc -l)" = 1 ] \
       || { echo "servers: not one cluster in $src" >&2; exit 1; }
     id=$(od -An -tx8 -N8 "$pgdata/global/pg_control" | tr -d ' ') && [ -n "$id" ] || exit 1
     for p in /proc/[0-9]*; do
       if [ "$(od -An -tx8 -N8 "$p/cwd/global/pg_control" 2>/dev/null | tr -d ' ')" = "$id" ]; then
         echo "${p#/proc/}"
       fi
     done
   )
   # Every server process of the cluster is the database container's: its first
   # process, or a child of it. A process that has ended meanwhile is passed over.
   onlyours() (
     main=$(dk inspect --format '{{.State.Pid}}' "$1") && [ "$main" -gt 0 ] \
       && pids=$(servers) || exit 1
     for pid in $pids; do
       ppid=$(awk '/^PPid:/ { print $2 }' "/proc/$pid/status" 2>/dev/null)
       [ ! -d "/proc/$pid" ] || [ "$pid" = "$main" ] || [ "$ppid" = "$main" ] \
         || { echo "onlyours: process $pid works in the cluster outside the database container" >&2; exit 1; }
     done
   )
   # The database container uses the recorded data directory; no other container
   # mounts it, and no other PostgreSQL server works in its cluster.
   samedb() {
     local sql db users
     sql=$(oneid sql) && db=$(dbdir "$sql") && users=$(mounting) || return 1
     [ "database $db" = "$(sed -n '/^database /p' "$u/record")" ] && [ "$users" = "$sql" ] \
       || { echo "samedb: not the recorded directory, or another container uses it" >&2; return 1; }
     onlyours "$sql" || return 1
     echo "the same database directory and cluster, used by the database alone"
   }
   # Puts a file in place of another: a fresh file beside it, given its owner and mode,
   # then renamed over it, so the file in place is always one whole file.
   publish() {
     local tmp
     tmp=$(mktemp "$2.XXXXXX") && cp "$1" "$tmp" && chown --reference="$2" "$tmp" \
       && chmod --reference="$2" "$tmp" && mv -f "$tmp" "$2" && cmp -s "$1" "$2" \
       || { [ -z "$tmp" ] || rm -f "$tmp"; echo "publish: $2 was not replaced by $1" >&2; return 1; }
   }
   # Replaces the three containers with ones made from the compose file and settings
   # given, never two databases at once: stops and removes them, checks that none is
   # left, that no container mounts the data directory and that no PostgreSQL server
   # works in the cluster, puts the files in place, starts the database alone and waits
   # for it, checks its schema against the server image given, and only then starts the
   # server and the client.
   switchto() {
     local s ids
     nk stop -t 60 client server sql && nk rm -f client server sql || return 1
     for s in sql server client; do
       ids=$(svcids "$s") && [ -z "$ids" ] \
         || { echo "switchto: $s still has a container" >&2; return 1; }
     done
     ids=$(mounting) && [ -z "$ids" ] \
       || { echo "switchto: a container still uses the database directory" >&2; return 1; }
     ids=$(servers) && [ -z "$ids" ] \
       || { echo "switchto: a PostgreSQL server still works in the cluster" >&2; return 1; }
     publish "$1" <new>/docker-compose.yml && publish "$2" <new>/.env \
       && nk up -d --remove-orphans=false sql && dbready && sameschema "$3" \
       && nk up -d --remove-orphans=false --no-deps server client
   }
   backup
   ```

3. **Update.** `update` checks first, then changes: `$u` is this instance's backup; the
   settings and compose file in place are its own, the running release's, the
   containers run as they describe, and only the database uses its data directory and
   cluster; the
   new settings are those with only the two image lines changed, no other line names an
   image variable, and they are in the plain form and set no Compose or Docker option;
   the new release's compose
   file changes nothing but names and Unraid labels; the database is at the head of
   both server images. Then `switchto` replaces the containers, and `update` checks the
   result.

   ```sh
   update() {
     local old_server changed
     ours && current <backups>/docker-compose-<old tag>.yml && samedb \
       && cmp -s "$u/env" <new>/.env && cmp -s "$u/docker-compose.yml" <new>/docker-compose.yml \
       || { echo "update: what is in place is not \$u's, or the instance does not run as it describes" >&2; return 1; }
     plainenv "$u/env" && old_server=$(envval "$u/env" SERVER_IMAGE) \
       && sed 's|^SERVER_IMAGE=.*|SERVER_IMAGE=<server image>|; s|^CLIENT_IMAGE=.*|CLIENT_IMAGE=<client image>|' \
         "$u/env" > "$u/env.next" && plainenv "$u/env.next" || return 1
     # Settings that differ only in these two lines, which no other line names, change
     # only the services' images.
     changed=$(diff "$u/env" "$u/env.next" | grep -a '^[<>]' | grep -aEv '^[<>] (SERVER|CLIENT)_IMAGE=')
     [ -z "$changed" ] \
       && ! grep -aEv '^(SERVER|CLIENT)_IMAGE=' "$u/env" | grep -aEq '(SERVER|CLIENT)_IMAGE' \
       && [ "$(envval "$u/env.next" SERVER_IMAGE)" = '<server image>' ] \
       && [ "$(envval "$u/env.next" CLIENT_IMAGE)" = '<client image>' ] \
       || { echo "update: the new settings change more than the two images" >&2; return 1; }
     onlynames "$u/env.next" \
       && sameschema "$old_server" '<server image>' || return 1
     switchto <backups>/docker-compose-<tag>.yml "$u/env.next" '<server image>' || return 1
     current <backups>/docker-compose-<tag>.yml && samedb && sameschema '<server image>' \
       && ready && versions
   }
   update
   ```

   Check: `compose: …`, then `database ready` and `schema …` for the new database
   container, and after the server and client `current: …`, `the same database
   directory, used by the database alone`, `schema …`, `ready: frontend 200, api 200`,
   and both containers naming the new version. Then, in a fresh private window through
   the access proxy, sign in and open the homepage and a post. If anything fails, take
   the way back.

4. **The way back.** `back` checks first, then changes: `$u` is this instance's backup;
   the compose file in place is its own or the new release's, and the settings its own
   or this update's; its saved settings are in the plain form and set no Compose or
   Docker option, and its saved files still resolve to the backed-up configuration;
   each service has at most one container, in any state or none, and one that exists
   was made by Compose from `<new>`'s file with the saved files or this update's; no
   other container mounts the data directory, and no PostgreSQL server but the database
   container's works in the cluster; with the database running, it is ready and its
   schema is the saved server image's head. Then `switchto` replaces the containers with
   ones made from the saved files, checking the schema again before it starts the
   server, and `back` checks the result.

   ```sh
   back() {
     local old_server s ids info saved tried cfg users sql
     ours || return 1
     cmp -s "$u/docker-compose.yml" <new>/docker-compose.yml \
       || cmp -s <backups>/docker-compose-<tag>.yml <new>/docker-compose.yml \
       || { echo "back: the compose file in place is neither \$u's nor the new release's" >&2; return 1; }
     cmp -s "$u/env" <new>/.env || cmp -s "$u/env.next" <new>/.env \
       || { echo "back: the settings in place are neither \$u's nor this update's" >&2; return 1; }
     plainenv "$u/env" && cfg=$(nkf "$u/docker-compose.yml" "$u/env" config) || return 1
     [ "$cfg" = "$(cat "$u/config.yml")" ] \
       || { echo "back: the saved files no longer resolve as at the backup" >&2; return 1; }
     old_server=$(envval "$u/env" SERVER_IMAGE) || return 1
     for s in sql server client; do
       ids=$(svcids "$s") || return 1
       [ "$(printf '%s' "$ids" | grep -c .)" -le 1 ] \
         || { echo "back: $s has more than one container" >&2; return 1; }
       [ -n "$ids" ] || continue
       info=$(dk inspect --format \
         '{{index .Config.Labels "com.docker.compose.project.config_files"}} {{index .Config.Labels "com.docker.compose.config-hash"}}' \
         "$ids") && saved=$(nkf "$u/docker-compose.yml" "$u/env" config --hash="$s") || return 1
       tried=none
       if [ -f "$u/env.next" ]; then
         tried=$(nkf <backups>/docker-compose-<tag>.yml "$u/env.next" config --hash="$s") || return 1
       fi
       [ "$info" = "<new>/docker-compose.yml ${saved#"$s "}" ] \
         || [ "$info" = "<new>/docker-compose.yml ${tried#"$s "}" ] \
         || { echo "back: the $s container is not one Compose made from <new> with \$u's files" >&2; return 1; }
     done
     users=$(mounting) && sql=$(svcids sql) || return 1
     [ -z "$users" ] || [ "$users" = "$sql" ] \
       || { echo "back: another container uses the database directory" >&2; return 1; }
     # Only the database container may run a server in the cluster; with it running, the
     # schema is checked, once the database is ready, before anything changes too.
     if [ -n "$sql" ] && [ "$(dk inspect --format '{{.State.Running}}' "$sql")" = true ]; then
       onlyours "$sql" && dbready && sameschema "$old_server" || return 1
     else
       ids=$(servers) && [ -z "$ids" ] \
         || { echo "back: a PostgreSQL server works in the cluster outside the database container" >&2; return 1; }
     fi
     switchto "$u/docker-compose.yml" "$u/env" "$old_server" || return 1
     current "$u/docker-compose.yml" && samedb && sameschema "$old_server" && ready && versions
   }
   back
   ```

   Check the same lines, now naming the version before, and the site through the access
   proxy. If `sameschema` inside `switchto` reports a different revision (`plan a
   window`), the database is running alone, at a revision the saved server image would
   migrate: leave it so, keep the site closed, and plan a restore from the dump in
   `$u`. If it could not read a revision, or `dbready` gave up, nothing is established
   about the schema: read the database container's log (`nk logs sql`), and run `back`
   again once it is ready. If the database runs but never becomes ready, stop it
   (`nk stop sql`) and run `back` again.

<a id="rehearsal"></a>

## Rehearsal record

**Production, 2026-12-14.** The maintainer deployed release 1.0.0 with this procedure,
with Docker Engine 29 and Compose v5.8.1. Every check passed: the copy and the old store
`identical` before and after, the restore and the migrated row counts `identical`,
the rotation's inventories identical and `verify` unchanged, `handover complete` and
`same address`. Five things had to be done by hand; [T-048](project/TASKS.md#t-048) put
them into the procedure above: stable-inode paths for `<new>` and `<backup>`, the old
database's published port and the old client's every-interface binding removed before
the window, step 8's wait for the check client, and a `config.yaml` without a `secret:`
line.

**Updating in production, 2026-12-14.** The maintainer updated production from 1.0.0 to
1.1.0 with [Updating to a later release](#updating), its first use, on Docker Engine 29
and Compose v5.8.1. Prepare passed: the compose file was 1.1.0's, the instance ran as its
settings describe, and the schema `9c3f6a1e2d47` was the head of both releases. The
backup took a 12.5 MB dump. `update` recreated the server and the client in about
8 seconds, and every check after it passed: the same database container, the same
schema, `ready`, and both containers on 1.1.0. The way back was not needed.

**Updating in production to 1.2.0, 2026-12-14.** The maintainer updated production from
1.1.0 to 1.2.0 with [Updating to a later release](#updating) as T-050 left it, on Docker
Engine 29 and Compose v5.8.1. Prepare passed: the compose file in place was v1.1.0's,
`.env` was in the plain form, the schema `9c3f6a1e2d47` was the head of both releases,
and the new compose file changed only names and Unraid labels. Before the change, the
database alone used its directory and cluster. `switchto` stopped the three containers
in about 1.5 s and removed them. It started `nekomaru-db` alone, which was ready
at once with the same schema, then `nekomaru-api` and `nekomaru`. Every check after it
passed: the same database directory and cluster, `ready`, and both containers on 1.2.0.
The way back was not needed.

**Afterwards, 2026-12-14.** The maintainer chose no retention period and did step 10
the same day, after the update to 1.1.0. The old instance's three containers, its images
and network, the closed window's two containers, the old media and database
directories, `<backup>` and `<tools>` were removed. Each deletion first checked that no
container used the directory and that the new instance answered.

**Updating with new names, rehearsed 2026-12-14** ([T-050](project/TASKS.md#t-050)). The
four blocks ran as written on the same isolated engine, from released 1.1.0 to a 1.2.0
candidate whose compose file names the containers and adds Unraid's icon label, and back.
`onlynames` refused every other change tried to the new compose file, `plainenv` every
Compose or Docker option in the settings, and both refused a closed database container
on the data directory. The update replaced all three containers, the database first and
alone, and kept its directory. The way back restored the old names and both files
exactly, also after an interruption at each point of `switchto`.

**Updating, rehearsed 2026-12-14.** The four blocks of
[Updating to a later release](#updating) ran as written on an isolated Podman engine
driven by Docker CLI 29.5.3 and Compose v5.8.1. The update went from release 1.0.0's
published images to a candidate pushed by digest to a local registry, then back, and
again after a failed attempt. Every refusal of `update` and `back` was tried and left
the settings and the three containers as they were. The cases: the database off the
images' head, settings or compose file changed after the backup (a mount, the default
network's name, an image variable in another setting), a container on a second network,
a backup of another database container or daemon, the database stopped, an interrupted
dump, a stopped duplicate container, a replacement container Compose did not make, and a
stray `DOCKER_HOST`. The way back ran with the server missing and the client stopped,
and from a failed update. It restored `.env` exactly, and the database container and its
revision stayed the same throughout ([T-048](project/TASKS.md#t-048) lists the checks).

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

**Third run, 2026-12-12, after review round 1** ([T-041](project/COMPLETED_TASKS.md#t-041)),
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

**Sixth run, 2026-12-13, after review round 4**, which made Prepare one function that stops
at its first failure, gated every later write on `ourdirs`, limited the paths to plain
characters, and kept every port closed until reopening: the client is created on the old
address at step 6 and started only at step 9, and step 8 checks through a copy of the
client without network. Release images were built from scratch from `0d6c7677`; every
block ran as written, with the fifth run's stand-ins.

| Step | Result |
|---|---|
| Prepare | `apart` passed, then `prepared`; the probe refused a missing source |
| 1–6 | as before, with upstream's settings exported for steps 5 and 6; `PORT` set from the saved ports at step 4; after step 6, no port published by the new instance, and nothing answering at the old address |
| 7 | the rotation as before, its step 15 sampling links without starting the client |
| 8 | the check client running without network; the page `200`, all 6 new links `200`, all 6 old links `404` |
| 9 | the old store `identical`; `newgate` as expected; `same address`; 12 posts, 24 media files and an upload through the reopened address |
| Rolling back | the three containers stopped, the copy's and the check client's gone; both stores `identical`; the old instance as before, without the upload |

Rollbacks during step 8, with the check client running, and after Prepare ended the same
way, `stopwindow` stopping the check client too. The first attempt at these two ran the
wrong blocks, the rehearsal driver's numbering being one off; the old instance was set
back by hand and both were run again.

Negative checks:
- Prepare with `<backup>` a link into the old media store, which held a file named
  `images.txt`: `apart` refused, Prepare stopped, nothing was created, and the old store's
  files, sizes and times, and that file, were unchanged.
- A file system mounted under `<new>` at a name with a tab and a backslash, which the
  kernel lists escaped: `nomounts` found it. A path with a space was refused as not
  plain.
- `<backup>` replaced by a link into the old store during the window: step 9's first
  block wrote nothing, `ourdirs` refusing.
- The check client created with a network: its gate refused, and it stayed unstarted.

**Seventh run, 2026-12-13, after review round 5**, which ran the database and API without
network until reopening, as the closed window's services, and made `ourdirs` refuse any
symbolic link or second name of a file inside the window's directories. Release images
were built from scratch from `8dc8a530`; every block ran as written, with the sixth run's
stand-ins, `ourdirs`'s search run as root in podman's user namespace, and the rotation's
commands without `<client>`, as step 7 says.

| Step | Result |
|---|---|
| Prepare, 1–4 | as in the sixth run; all five services planned as expected |
| 5–6 | `sql-closed` and `server-closed`, created and gated with upstream's settings exported: each had only a loopback interface, and nothing published a port; restore, migrations to `9c3f6a1e2d47`, `verify` and `/info` as before |
| 7 | the rotation on the closed services, `ourdirs` passing before each of its steps |
| 8 | through the check client: the page `200`, all 6 new links `200`, all 6 old links `404` |
| 9 | the old store `identical`; the closed services stopped; the production containers created, gated, and started over the same data, the database first; `verify` as at step 13; `same address`; 12 posts, 24 media files and an upload |
| Rolling back | the five recorded containers stopped, the copy's and the check client's gone; both stores `identical`; the old instance as before, without the upload |

Rollbacks with the closed services running, and part-way through step 9, the closed
services stopped and the production ones created but not started, ended the same way,
`stopwindow` stopping every recorded container. The first attempt at these two ran after
the rehearsal driver's cleanup had failed, podman refusing to remove `sql-closed` while
`server-closed` shared its namespace; the old instance was set back by hand and both
were run again with a cleanup that removes the dependent container first.

Negative checks: `ourdirs` refused `<new>/.env` replaced by a link to an old store file,
and step 4's checks block then wrote nothing there; it refused a second name, made
inside `<new>`, of an old store file, and a link to the old store placed in `<backup>`.

**Eighth run, 2026-12-13, after review round 6**, which made step 9's handover one
function that starts each production service only after the gate and the closed
services' stop check pass, and split `ourdirs` into a check of each directory. Release
images were built from scratch from `9bbc917f`; every block ran as written, with the
seventh run's stand-ins.

| Step | Result |
|---|---|
| Prepare, 1–8 | as in the seventh run |
| 9 | the old store `identical`; the closed services stopped and found stopped; the production containers created and gated; `handover`: the gate and the stop check passed, `database ready`, the gate and the stop check again, `API ready`, `verify`, `handover complete`; `same address`; 12 posts, 24 media files and an upload |
| Rolling back | the five recorded containers stopped, the copy's and the check client's gone; both stores `identical`; the old instance as before, without the upload |

Negative checks, after step 9's first block, each run of `handover` as written:

| Case | Result |
|---|---|
| the closed services started again | `closedstopped: sql-closed is not stopped`; nothing started |
| a container missing from the record | the gate refused; nothing started |
| a database that never answers | after two minutes, `handover: the database did not answer`; the database running, the server and client not started |
| the closed server removed, in a window of its own | `closedstopped: not one server-closed container`; nothing started; the rollback then ended as above |
| a second name in `<new>/data`, as an interrupted rotation leaves | `ourdirs` refused it and `ourdir <backup>` passed, so the rollback is not held up; with the name removed, `ourdirs` passed |

T-044 later made the stop check require each inspection to succeed, and the client's
start require a recorded completed handover. The handover now compares its `verify`
report with the rotation's step 13 report, and records only the containers it started
with. The client also requires the handed-over database and server to be running, and
`stopwindow` withdraws the record. After an interrupted block, `settled` waits for
Docker's outstanding work. These checks were tested on the published blocks with a
stand-in for Docker, not in a further rehearsal; `settled`'s `docker events` query was
run on podman.

### Known limits

- Rehearsed with podman and podman-compose, not Docker and Docker Compose, and without
  the access proxy or the companion extension; the browser checks were API requests.
  The Compose options and the long bind syntax with `create_host_path: false` are
  Docker Compose's, from its documentation; podman-compose accepted the same, refused a
  missing source and created nothing. `compose-config` reads both Compose v2's resolved
  form (absolute sources, long port syntax) and podman-compose's (relative sources,
  short ports); Compose v2's comes from its documentation and was tested on an example.
- Docker's daemon ID was a stand-in, and `oldclosed` ran as a user who
  is not root, on that user's processes: its whole-host scan as root was not run.
- Before reopening, the new database and API have no network and the check client
  none either, so nothing outside the host reaches the new instance. Reopening publishes
  exactly the old client's binding, and the production containers sit on a bridge
  network as the old ones do, so the instance is then reachable exactly as before the
  window. Whether only the access proxy reaches that address, and whether the host lets
  other machines route to Docker's bridge networks, are the host's network, firewall and
  Docker settings, which this procedure does not change. On Docker Engine before 28.0.0,
  a port published on `127.0.0.1`, the old client's included, can be reached from the
  same network segment; upgrading Docker is a separate change.
- Synthetic data, not a copy of production's. Production's data is first migrated and
  checked inside the window, on its restored copy, before acceptance
  ([OPS-003](project/DECISIONS.md#ops-003)): a failure there costs that window, not data.
- The images came from a local registry, not from the release workflow and GitHub's
  registry, which run only for a release tag.
- PostgreSQL 19.0, as production uses at first ([OPS-003](project/DECISIONS.md#ops-003)).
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
- `apart`'s share comparison knows Unraid's layout, `/mnt/<view>/<share>/…`, recognised
  by `/etc/unraid-version` or a FUSE `/mnt/user`; it was tested on a simulated tree, not
  on Unraid. On another
  host with a union file system, put the new folders on a different disk from the old
  stores. A bind mount that shows an Unraid share outside `/mnt` is not recognised.
- The update compares `.env` line by line, and refuses settings in which any other line
  names an image variable. It compares the two compose files as Compose resolves them,
  so it relies on Compose to resolve both alike. [T-048](project/TASKS.md#t-048)
  accepted two limits that T-050 closed: other lines of `.env` were not checked, and the
  compose file in place was compared only with the new release's.
- That only the instance's database container runs a server on its files is a rule the
  host keeps ([OPS-004](project/DECISIONS.md#ops-004-exclusive-database)), as it must at
  every reboot, when Docker restarts the database unchecked. The update's checks for
  another server are a best effort: `servers` finds a server by the working directory
  every server process keeps in its cluster's data directory, as root, and refuses what
  it sees. It does not see a process whose directory it cannot read, nor a server
  started after it looked; a stopped container that could reach the files through
  another path runs no server, so it is not refused.
- The update procedure was rehearsed on Podman's Docker-compatible API, not on Docker
  Engine. Podman reports a new daemon ID at every call, so a fixed stand-in replaced it;
  Docker Engine's is fixed, as the deployment's `samedaemon` relies on.
- Docker does not show requests it is still carrying out. `settled` relies on each
  finishing, with an event, within five minutes of the interruption; a start or stop
  Docker takes longer over, with no event in that time, is not covered, nor are the old
  services and the rotation's one-off container, which its filters do not select
  ([T-045](project/TASKS.md#t-045) follows this up). The window's helpers do not detect
  overlapping work: one block at a time is the operator's rule.
