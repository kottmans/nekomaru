# OPERATIONS.md — Nekomaru

**Purpose:** Procedures for operating a running instance: maintenance that changes its
configuration, files or accounts.
**Owner:** Planner
**Last updated:** 2026-12-14
**Update when:** A procedure is added, rehearsed again, or changed by an upstream sync or a
Nekomaru release.

Every procedure here is written for an instance run from the upstream or Nekomaru images
with Docker. Names in angle brackets are placeholders: `<server>` and `<client>` are the
API and web-client containers. Production steps are run by the maintainer. Each procedure
is rehearsed in the development instance (`dev/nekomaru-dev`) before it is recorded here.

<a id="rotate-secret"></a>

## Rotating the server secret

The `secret` setting in `config.yaml` is mixed into three things
([SECURITY](../SECURITY.md#known-weaknesses-at-the-baseline)):

| Derived from the secret | Effect of a new secret |
|---|---|
| Names of post content files, generated thumbnails and custom thumbnails | Each stored name is stale until the file is renamed. A name with a version token after the hash ([ARC-003](project/DECISIONS.md#arc-003)) keeps the token. |
| Password hashes (Argon2id and legacy SHA-256) | Each such password stops working until it is reset. |
| Password-reset tokens | Old reset links stop working; new ones use the new secret. |

Login tokens, avatars and temporary uploads do not depend on the secret. Signed-in browser
sessions and the companion extension keep working through a rotation, and posts, tags,
pools and accounts are unchanged.

Use [`ops/secret-rotation.py`](../ops/secret-rotation.py), not
`szuru-admin --reset-filenames`, which renames without checking whether another file
already holds the new name and so can silently overwrite one. The tool plans every rename
and refuses on any conflict; moves each file by linking the new name, which the kernel
refuses if the name exists, before removing the old one; refuses links, entries that are
not regular files and directories outside the media store; finishes a move that was
interrupted; and verifies every post against the database afterwards. It never prints a
secret: given a value on stdin, it says only whether the configuration holds that value.

### Before you start

- Plan a maintenance window. From step 1 until step 15 nobody uses the instance, and from
  step 3 until step 12 the API server and the database are stopped, so nothing can write
  to the database or the media store: neither the API's background jobs (the
  temporary-upload purge and the checks it starts at boot) nor any direct writer.
- The database server must serve only this instance. If it also holds other
  applications' databases, stopping it stops them too; do not use this procedure as
  written.
- The database's data directory must be self-contained: no tablespace or write-ahead log
  stored elsewhere. Step 4 checks this; if it fails, the copy would miss data, so do not
  use this procedure as written.
- Copy `ops/secret-rotation.py` to the host. It is public code; leave it readable by
  everyone (mode 644), because the container user must be able to read it.
- Know the names of the server, client and database containers, the exact image the
  server runs (by ID, so a retagged image cannot be picked up by mistake), and the host
  paths behind the server's mounts and behind the database's data mount. Up to
  PostgreSQL 17 the image's data directory, `PGDATA`, is itself the mount
  (`/var/lib/postgresql/data`); from 18 the mount is `/var/lib/postgresql` and `PGDATA`
  lies inside it (`/var/lib/postgresql/<major>/docker`). The host path behind the
  database data is the source of that mount:

  ```sh
  docker inspect --format '{{.Image}}' <server>
  docker inspect --format '{{range .Mounts}}{{.Source}} -> {{.Destination}}{{println}}{{end}}' <server>
  docker inspect --format '{{range .Mounts}}{{.Source}} -> {{.Destination}}{{println}}{{end}}' <database>
  ```

- Have room for a full copy of the database's data directory and of the media store.
- Work in a protected session, so that every file you write is readable only by you. The
  database dump, the media copy, the secrets, the inventories and the sampled links are
  all private. When reporting results to anyone, share only the summary count lines.

  ```sh
  umask 077
  mkdir -m 700 <backup>
  ```

- Run every command in this procedure in bash, and define two checks. Each one either
  ends with its confirmation line and exits 0, or the check has not passed: any failed
  listing, inspection or path lookup makes it exit non-zero without that line.
  - `overlap` names every container with a mount that is one of the two stores, contains
    one (a parent directory) or lies inside one, comparing canonical paths. It must name
    the client, the server and the database and nothing else, then print
    `overlap complete`.
  - `dbcheck` confirms that the host directory you copy holds the whole database: the
    database container's effective `PGDATA` is that directory or lies inside it, as the
    mount closest to `PGDATA` brings it from exactly that directory; no other mount lies
    inside `PGDATA` (a separately mounted write-ahead log would); and the directory
    contains no links (a tablespace or a relocated write-ahead log would). It prints the
    major version from `PGDATA`'s `PG_VERSION`, then must print `database layout covered`.

  ```sh
  overlap() (
    set -o pipefail
    media=$(readlink -m '<host path behind /data>') || exit 1
    data=$(readlink -m '<host path behind the database data>') || exit 1
    ids=$(docker ps -aq) || { echo "overlap: cannot list containers" >&2; exit 1; }
    for id in $ids; do
      name=$(docker inspect --format '{{.Name}}' "$id") || exit 1
      sources=$(docker inspect --format '{{range .Mounts}}{{println .Source}}{{end}}' "$id") \
        || exit 1
      while read -r src; do
        [ -n "$src" ] || continue
        src=$(readlink -m "$src") || exit 1
        for store in "$media" "$data"; do
          case "$store/" in "${src%/}/"*) echo "$name" ;; esac
          case "$src/" in "${store%/}/"*) echo "$name" ;; esac
        done
      done <<< "$sources"
    done | sort -u || exit 1
    echo "overlap complete"
  )

  dbcheck() (
    set -o pipefail
    host=$(readlink -m '<host path behind the database data>') || exit 1
    pgdata=$(docker inspect --format '{{range .Config.Env}}{{println .}}{{end}}' <database> \
      | sed -n 's/^PGDATA=//p') || exit 1
    [ -n "$pgdata" ] || { echo "dbcheck: PGDATA not found" >&2; exit 1; }
    pgdata=${pgdata%/}
    mounts=$(docker inspect \
      --format '{{range .Mounts}}{{.Destination}}{{"\t"}}{{.Source}}{{println}}{{end}}' \
      <database>) || exit 1
    best=; bestsrc=
    while IFS=$'\t' read -r dest src; do
      [ -n "$dest" ] || continue
      dest=${dest%/}
      case "$dest/" in "$pgdata/"?*)
        echo "dbcheck: a separate mount lies inside PGDATA" >&2; exit 1 ;;
      esac
      case "$pgdata/" in "$dest/"*)
        if [ ${#dest} -gt ${#best} ]; then best=$dest; bestsrc=$src; fi ;;
      esac
    done <<< "$mounts"
    [ -n "$best" ] || { echo "dbcheck: PGDATA is not mounted from the host" >&2; exit 1; }
    [ "$(readlink -m "$bestsrc")" = "$host" ] \
      || { echo "dbcheck: PGDATA comes from another host path" >&2; exit 1; }
    inside=${pgdata#"$best"}
    version=$(cat "$host$inside/PG_VERSION") || exit 1
    links=$(find "$host" -type l) || exit 1
    [ -z "$links" ] || { echo "dbcheck: the data directory contains links" >&2; exit 1; }
    echo "PG_VERSION $version"
    echo "database layout covered"
  )
  ```

- Define the one-off command for the steps that run while the server is stopped. It
  borrows the stopped server's mounts, has no network, and keeps its output out of the
  engine's container logs; its output goes only to your terminal or to the protected files
  you redirect it to. Output of `docker exec` is not collected by the logging driver.

  ```sh
  rotate() {
    docker run --rm -i --network none --log-driver none --volumes-from <server> \
      -v <host copy of the tool>:/opt/secret-rotation.py:ro \
      --entrypoint python3 <server image ID> /opt/secret-rotation.py "$@"
  }
  ```

### Steps

Stop at any step whose check fails, and follow the rollback section.

1. **Close the instance and keep it closed.** Every way in is closed for the whole
   window, and you record evidence that it stayed closed.
   - The ways in are the client, which carries all web and extension traffic, and any
     other container that sends requests to the API. The server itself must publish no
     ports: `docker port <server>` must print nothing; a published port is a way in this
     procedure cannot prove closed, so remove it before you start.
   - Record the full restart policies, retry limits included, of the client, the server,
     the database and every other way in, then set each to `no`, so that a reboot or an
     engine restart cannot start them during the window. If an earlier operation in this
     change has not yet reached step 17, its policies are still `no`: copy its
     `restart-policies.txt` instead of recording again. If your platform starts containers
     at boot by its own means, turn that off for them as well.
   - Stop the client and every other way in, and record their identity and start time. An
     unchanged identity and start time later prove that they stayed stopped.

   ```sh
   docker port <server>
   docker inspect --format \
     '{{.Name}} {{or .HostConfig.RestartPolicy.Name "no"}} {{.HostConfig.RestartPolicy.MaximumRetryCount}}' \
     <client> <server> <database> > <backup>/restart-policies.txt
   docker update --restart=no <client>
   docker update --restart=no <server>
   docker update --restart=no <database>
   docker stop <client>
   docker inspect --format '{{.Name}} {{.Id}} {{.State.StartedAt}}' <client> > <backup>/ingress.txt
   ```

   Add any other way in to the `restart-policies.txt`, `update`, `stop` and `ingress.txt`
   commands. If your access proxy can admit only you for the window, you may restrict it
   now and lift the restriction after step 15.

2. **Record the baseline from the running server**, still under the old secret. The copy
   of the tool inside the server survives stopping and starting it; copy it again if the
   container is recreated.

   ```sh
   docker cp <host copy of the tool> <server>:/tmp/secret-rotation.py
   docker exec <server> python3 /tmp/secret-rotation.py verify > <backup>/verify-before.txt
   docker exec <server> python3 /tmp/secret-rotation.py sample 3 > <backup>/urls-old.txt
   ```

3. **Stop the server, then the database.** Confirm that none of the instance's containers
   is running, and record the identity and start time of both. Then check that no other
   container can reach the media store or the database's data directory: `overlap` must
   name only the instance's own containers and end with `overlap complete`. From here until step 12 neither the API
   nor the database runs, so nothing can write to either store; on the host, make sure
   no other process writes there either.

   ```sh
   docker stop <server>
   docker stop <database>
   docker ps
   docker inspect --format '{{.Name}} {{.Id}} {{.State.StartedAt}}' <server> <database> \
     > <backup>/stopped.txt
   overlap
   ```

4. **Take the recovery point**: a copy of the database's data directory, a complete copy
   of the media store from the host path behind `/data`, and a copy of `config.yaml`.
   Because the database is stopped, its data directory is a consistent physical backup;
   it restores with the same PostgreSQL version, which the unchanged database image
   provides. First confirm that the copy will hold the whole database: `dbcheck` names the
   major version (`PG_VERSION`) and must end with `database layout covered`. If it does
   not, the procedure does not apply as written. Then copy, check that the copy contains
   no links, and check that the copies are complete, for example by comparing file counts
   and sizes.

   ```sh
   dbcheck
   cp -a <host path behind the database data> <backup>/database
   find <backup>/database -type l
   cp -a <host path behind /data> <backup>/media
   cp <config.yaml> <backup>/config.yaml.old
   ```

5. **Prepare the secrets** as files: a new value, and the old one taken from the saved
   configuration. A `config.yaml` without a `secret:` line uses the built-in default,
   `change` (`server/config.yaml.dist`), which then is the old value; step 6 confirms it.
   Then prepare the new configuration, which step 11 installs: the saved one without its
   `secret:` lines, ending in a line break, then `secret:` with the new value. Step 6
   checks it before anything is renamed.

   ```sh
   openssl rand -hex 32 > <backup>/new-secret
   if grep -q '^secret:' <backup>/config.yaml.old; then
     grep -m1 '^secret:' <backup>/config.yaml.old | sed 's/^secret:[[:space:]]*//' \
       > <backup>/old-secret
   else
     printf '%s\n' change > <backup>/old-secret
     echo 'no secret line: the old value is the built-in default'
   fi
   sed '/^secret:/d' <backup>/config.yaml.old > <backup>/config.yaml.new \
     && { [ -z "$(tail -c 1 <backup>/config.yaml.new)" ] || echo >> <backup>/config.yaml.new; } \
     && printf 'secret: %s\n' "$(cat <backup>/new-secret)" >> <backup>/config.yaml.new
   ```

6. **Preflight.** Check five things before anything is renamed:
   - the saved old value is the one the application uses: the first line of the first
     command must say `True` (if it says `False`, the configuration quotes or otherwise
     writes the value differently; correct `<backup>/old-secret` until it says `True`);
   - the configuration does not yet hold the new value: the second command says `False`;
   - the one-off container sees the store you backed up: its media store identity equals
     the host's `stat` of the path behind `/data`;
   - the right tool runs as the right user: its sha256 equals the host copy's, and it runs
     as the server image's user, which owns the media files;
   - the new configuration is the old one with only the secret changed: read by the
     server's own YAML loader, every other setting is equal, value and type, and
     `secret` holds the new value. The last command must print `new configuration
     checked` and nothing else; otherwise it says what differs, without the files'
     contents, and you write `<backup>/config.yaml.new` by hand until it passes.

   ```sh
   rotate status --expect-stdin < <backup>/old-secret
   rotate status --expect-stdin < <backup>/new-secret
   stat -c '%d:%i' <host path behind /data>
   sha256sum <host copy of the tool>
   docker run --rm -i --network none --log-driver none --user 0 \
     -v <backup>/config.yaml.old:/old.yaml:ro -v <backup>/config.yaml.new:/new.yaml:ro \
     --entrypoint python3 <server image ID> -c '
   import sys, yaml
   def load(name):
       try:
           return yaml.load(open(name).read(), Loader=yaml.SafeLoader) or {}
       except yaml.YAMLError as e:
           mark = getattr(e, "problem_mark", None)
           sys.exit(name + " is not valid YAML" + (" (line %d)" % (mark.line + 1) if mark else ""))
   def canon(x):
       if isinstance(x, dict):
           return ("dict", sorted((repr(canon(k)), canon(v)) for k, v in x.items()))
       if isinstance(x, list):
           return ("list", [canon(v) for v in x])
       return (type(x).__name__, repr(x))
   old, new, value = load("/old.yaml"), load("/new.yaml"), sys.stdin.read().strip()
   if not (isinstance(old, dict) and isinstance(new, dict)):
       sys.exit("a configuration is not a mapping")
   rest = lambda d: canon({k: v for k, v in d.items() if k != "secret"})
   if rest(old) != rest(new):
       sys.exit("settings other than the secret differ")
   if new.get("secret") != value:
       sys.exit("the new configuration does not hold the new secret")
   print("new configuration checked")
   ' < <backup>/new-secret
   ```

7. **Inventory the media store.** This reads every file, so it takes a while on a large
   store; the result lists each file once by post, not by name.

   ```sh
   rotate inventory > <backup>/inventory-before.txt
   ```

8. **Plan** with the new secret. It must exit 0 and report `conflicts: 0`. A conflict line
   names a directory and a post; nothing has been renamed.

   ```sh
   rotate plan --secret-stdin < <backup>/new-secret
   ```

9. **Apply.** It must end with `left to rename: 0 conflicts: 0`.

   ```sh
   rotate apply --secret-stdin < <backup>/new-secret
   ```

10. **Prove that every file kept its bytes.** The two inventories must be identical.

    ```sh
    rotate inventory > <backup>/inventory-after.txt
    cmp <backup>/inventory-before.txt <backup>/inventory-after.txt
    ```

11. **Change the configuration** to the one step 6 checked. It is copied beside the live
    file with that file's owner and permissions, then renamed over it, so `config.yaml`
    is always one whole file, the old or the new. The server is stopped (step 3), so it
    reads the new file when step 12 starts it, and the one-off container `rotate` starts
    reads it too. Each command runs only if the one before succeeded: the first line of
    `rotate status` must say `True`.

    ```sh
    cp <backup>/config.yaml.new <config.yaml>.next \
      && chown --reference=<config.yaml> <config.yaml>.next \
      && chmod --reference=<config.yaml> <config.yaml>.next \
      && mv -f <config.yaml>.next <config.yaml> \
      && cmp <backup>/config.yaml.new <config.yaml> \
      && rotate status --expect-stdin < <backup>/new-secret
    ```

12. **Start the database, then the server, and wait for each.** Both waits give up after
    two minutes; do not go on if either fails, but read that container's logs.

    ```sh
    docker start <database>
    for i in $(seq 1 60); do docker exec <database> pg_isready -q && break; sleep 2; done
    docker exec <database> pg_isready
    docker start <server>
    docker exec <server> python3 /tmp/secret-rotation.py wait-ready 120
    ```

13. **Confirm what the server sees.** The first command must say `True`, and the two
    verification reports must be identical.

    ```sh
    docker exec -i <server> python3 /tmp/secret-rotation.py status --expect-stdin < <backup>/new-secret
    docker exec <server> python3 /tmp/secret-rotation.py verify > <backup>/verify-after.txt
    diff <backup>/verify-before.txt <backup>/verify-after.txt
    ```

14. **Restore administrator access, still closed.** Every password stopped working when
    the server started with the new secret. Reset an administrator's password and read the
    output: `szuru-admin` prints errors but still exits 0, so only "Sucessfully changed
    password" counts. Then test the new password; the tool must print `password valid`.
    `<administrator>` is the account's name; both commands ask for the password at a
    prompt, so it never appears on the command line or in the shell's history.

    ```sh
    docker exec -it <server> /opt/app/szuru-admin --change-password <administrator>
    docker exec -it <server> python3 /tmp/secret-rotation.py check-password <administrator>
    ```

15. **Reopen and check through the access proxy.** Starting the client reopens the
    instance, whether or not the rest of this step completes. In a fresh private
    window, sign in as the administrator with the new password and open several posts.
    Every link in `<backup>/urls-old.txt` must now return 404, and every link in
    `<backup>/urls-new.txt` must load; both list paths relative to the site's address.

    ```sh
    docker start <client>
    docker exec <server> python3 /tmp/secret-rotation.py sample 3 > <backup>/urls-new.txt
    ```

16. **Restore everyone else's passwords.** A user who is still signed in can set a new
    password in their account settings without the old one, provided they hold
    `users:edit:self:pass` (granted to regular users by default). Anyone else needs an
    administrator to run `szuru-admin --change-password` for them.

17. **Return to service: restore the restart policies** recorded in step 1, retry limits
    included, and any platform autostart you turned off. This is the last step of
    whichever operation finally reopens the instance.

    ```sh
    while read -r name policy count; do
      if [ "$policy" = on-failure ] && [ "$count" -gt 0 ]; then
        policy="on-failure:$count"
      fi
      docker update --restart="$policy" "${name#/}"
    done < <backup>/restart-policies.txt
    ```

**Why the instance reopens before the browser check.** Every check that decides whether
the media is intact (steps 6 to 13) runs while the instance is closed, and so does the
check of administrator access (step 14). A recovery point is only ever restored before
step 12, while nothing can have written since it was taken, so nothing users write after
reopening can be discarded.

### Rolling back

The boundary is **step 12, when the database and the server start again.** Until then
neither has run since step 3, so nothing can have written to the database or the media
store, and that can be proven. From step 12 on it cannot be proven: the API runs, and
something could reach it.

**The closure proof.** The two `diff` commands must print nothing, every container must
report `false`, `docker port` must print nothing, and `overlap` must name only the
instance's own containers and end with `overlap complete`:

```sh
docker inspect --format '{{.Name}} {{.Id}} {{.State.StartedAt}}' <client> | diff - <backup>/ingress.txt
docker inspect --format '{{.Name}} {{.Id}} {{.State.StartedAt}}' <server> <database> \
  | diff - <backup>/stopped.txt
docker inspect --format '{{.Name}} {{.State.Running}}' <client> <server> <database>
docker port <server>
overlap
```

Include every other way in from step 1. A failed proof is the safe answer.

**Before step 12, with the proof.** Choose one, from wherever the operation stopped
(an interrupted `apply` included):

- *Finish.* Run `plan` and `apply` again with the same target value; a move that
  stopped half-way is finished. Continue at step 10.
- *Rename back*, when the media is intact (`rotate inventory` equals
  `<backup>/inventory-before.txt`). Put the saved `config.yaml` back, confirm that
  `rotate status --expect-stdin < <backup>/old-secret` says `True`, plan and apply with
  `<backup>/old-secret`, and check that a new inventory equals
  `<backup>/inventory-before.txt`. Then follow *Reopen after going back* below.
- *Restore the recovery point*, when the media is not intact (the inventories differ, or a
  new `plan` reports conflicts you cannot explain). Restore the database's data
  directory, the media store and `config.yaml` together from step 4, and run `dbcheck`
  again on the restored layout; it must end with `database layout covered`. Then
  reconcile and check the names before anything starts: `rotate status --expect-stdin <
  <backup>/old-secret` says `True`; `rotate plan` and, if it lists renames,
  `rotate apply` with `<backup>/old-secret` leave nothing to rename (a recovery point
  taken on a partly renamed store has files under both names until this step); and
  `rotate inventory` equals `<backup>/inventory-before.txt`. Then follow *Reopen after
  going back*.

*Reopen after going back.* Start the database and the server (step 12). `status` with the
old value says `True`. `verify` must match the operation's reference: its own
`verify-before.txt` if it has one; for an operation on a partly renamed store, which has
none, it must report nothing left to rename and no more missing files than the first
operation's `verify-before.txt`. Check the administrator: after a restore, the password
from before the operation passes `check-password`; after a rename back, no password has
changed. Reopen. The links to check are the operation's own `urls-old.txt` when it has
one, which must load; otherwise sample now (`sample 3`) and check that those load. Then
step 17.

**Before step 12, without the proof.** Something may have written since step 4, so this
operation's records no longer describe the instance. Change nothing: keep every way in,
the server and the database stopped, take a new recovery point of the current state
(step 4, into a new backup folder), and continue as a new operation on a partly renamed
store (below).

**From step 12 on**, before or after reopening, going back is a new operation in a new
backup folder, with the old value as its target: in its step 5, copy the previous
`<backup>/old-secret` to the new folder as `new-secret` instead of generating a value,
and save the value now in use as `old-secret` as usual. In its step 1, copy the first
operation's `restart-policies.txt`, because the policies are still `no`. It takes its own
baseline, sample, recovery point and inventories, so its checks describe the instance as
it is, and only its own recovery point can be restored, under its own closure proof.

**A new operation on a partly renamed store** follows the same steps with these changes,
because a store with some files under each name has no meaningful baseline. Skip step 2;
its references are its own step 7 inventory and the first operation's
`verify-before.txt`. At step 13, require that `verify` reports nothing left to rename and
no more missing files than that file, instead of an identical report. Its target may be
either value: the new one to finish the rotation, the old one to go back. At step 15,
check only that links sampled after step 12 load.

### Rehearsal record

Rehearsed on 2026-12-09 in the development instance (podman in place of Docker; the
server image by ID, built from `2c4686b8`; posts including one valid and one unreadable
custom thumbnail), as two operations: a rotation, then, after reopening and a user's
upload, a new operation renaming everything back.

| Check | Rotation | Rename back, after reopening |
|---|---|---|
| Steps 1 to 4 | client and server stopped, only the database running; recovery point written with mode 600 in a mode 700 folder | same, a new folder and recovery point |
| Step 2 baseline | 6 posts | 7 posts, including the upload made after reopening |
| Step 6 preflight | old value `True`, new `False`; store identity equal to the host's; tool hash equal to the host copy's; running as the image's user | same |
| Steps 7 to 10 | 34 files; 0 conflicts; 34 of 34 moved by linking; inventories identical | 36 files; 0 conflicts; 36 of 36 moved; inventories identical |
| Steps 11 to 13 | `True` from the one-off container and from the started server; ready within the wait; `verify` identical to the baseline | same |
| Step 14 | the old administrator password rejected; reset succeeded; `password valid` | same |
| Step 15, through the client | fresh administrator password sign-in 200; a token created before the rotation 200; old links 404, new links 200 | same; the upload made after reopening loads under its restored name, and its previous name returns 404 |

Afterwards the configuration was byte-for-byte the original, and the smoke test passed
15 of 15. The one-off container's output reached the terminal with `--log-driver none`.

The closure steps were added after those operations and rehearsed separately; see the
closure rehearsal below.

**Closure rehearsal** (development instance, after the operations above): the server
published no ports; the full restart policies were recorded (the server's with a retry
limit of 5), set to `no` one container at a time, and later restored from the record with
the step 17 loop, identical to the record, retry limit included. Only the instance's own
three containers mounted the media store and the database's data directory. The proof held
while the containers stayed stopped and failed when the client, the server and,
separately, the database was started and stopped again. An earlier version of the proof
relied on the database's write counter; it was replaced by stopping the database, because
a counter cannot prove that no write happened.

**Recovery-point rehearsal** (development instance): with the client, the server and the
database stopped, the database's data directory was copied, unpacked into a separate
scratch volume and started there as its own PostgreSQL 11 server without network; it
held the same 7 posts as the live database. The scratch server and volume were then
removed and the instance started again. The data directory was self-contained:
`PG_VERSION` 11, no links, `pg_wal` a directory inside it, no tablespace entries. On a
synthetic layout, the same `find` reported one link for an external tablespace and one
for a relocated write-ahead log.

**Overlap rehearsal** (development instance): `overlap` named only the instance's three
containers. A never-started container mounting the stores' common parent directory, and
another mounting a folder inside the media store, were each named by `overlap`, while the
earlier literal-path filter missed the parent mount. Both were then removed.

**Check-failure rehearsal** (development instance; the two documented functions run
unchanged, with a wrapper standing in for `docker` that could make a listing or an
inspection fail): `overlap` named the three containers and printed `overlap complete`;
when the container listing failed it exited 1 without that line, and when one container's
inspection failed it exited 1 with a partial list and without that line. `dbcheck`
printed `database layout covered` for the instance (run inside the rootless namespace,
so that the data files were readable; an unreadable directory makes it fail). It refused
a scratch container with a write-ahead-log volume mounted inside `PGDATA`, and refused
when `PGDATA` came from a different host path than the one to be copied.

The tool's tests (`ops/test_secret_rotation.py`, 23 tests on synthetic files, run with the
server image and no network) cover a forward and inverse run with identical inventories; a
store with files under both names reconciled under one secret; an occupied target refused
before any rename; a target that appears during the run left untouched, with the source
kept; a link at the target not mistaken for an interrupted move; two files converging on
one name; an interrupted move counted once by the inventory and finished by `apply`, while
distinct entries sharing an inode keep their own rows, so removing one changes the
inventory; a linked directory and a linked entry refused; no secret in any output; the
tool's hash and user reported by `status`; error text withheld; and the readiness wait
refusing redirects, a success status other than 200, wrong answers including a JSON array,
answers after its deadline, and a slow response held past it. Not rehearsed: Docker on a
production host, and swapping a recovery point back into the live instance, which uses the
instance's own backup method.

**Empty restart policies (2026-12-11, T-041).** A container started without a restart
policy can report none, and step 17 read the retry count as the policy. Step 1 now records
`no` for it.

**PostgreSQL 19 layout (2026-12-11, T-041).** `dbcheck` first required `PGDATA` to be a
mount of the host path, which holds up to PostgreSQL 17. From 18 the image mounts
`/var/lib/postgresql` and keeps `PGDATA` at `/var/lib/postgresql/<major>/docker`, so the
check refused the new instance in the Phase 5 window. It now takes the mount closest to
`PGDATA`, which must come from the host path, still refuses a mount inside `PGDATA` and
any link, and prints the major version it read, which replaces step 4's `cat`. In the
rehearsal of [DEPLOYMENT](DEPLOYMENT.md#rehearsal) the whole rotation ran on a
PostgreSQL 19 instance: `dbcheck` printed `PG_VERSION 19` and `database layout covered`,
and on the old PostgreSQL 11 instance `PG_VERSION 11` and the same line. It refused a
PostgreSQL 19 container with a mount inside `PGDATA`, and one whose data came from
another host path.

### Known limits

- The procedure has been rehearsed with podman on the development instance, not with
  Docker on a production host.
- Putting a recovery point back into the live instance has not been rehearsed; it uses
  the instance's own backup and restore method. Only the copy's restorability was shown,
  by starting it as a separate database.
- A host process writing either store is excluded by instruction, not by a check.
- It applies only to a database server that serves this instance alone, with its whole
  data directory under one mounted host path (`dbcheck`).
- It needs bash and GNU `readlink` on the host.
- The last corrections, the fail-closed checks and the database layout gate, were
  rehearsed but not independently re-reviewed.
