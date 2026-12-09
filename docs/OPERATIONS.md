# OPERATIONS.md — Nekomaru

**Purpose:** Procedures for operating a running instance: maintenance that changes its
configuration, files or accounts.
**Owner:** Planner
**Last updated:** 2026-12-09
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
| Names of post content files, generated thumbnails and custom thumbnails | Each stored name is stale until the file is renamed. |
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
  step 3 until step 12 the API server is stopped, so its background jobs (the
  temporary-upload purge and the checks it starts at boot) cannot touch the media store.
- Copy `ops/secret-rotation.py` to the host. It is public code; leave it readable by
  everyone (mode 644), because the container user must be able to read it.
- Know the names of the server, client and database containers, the exact image the
  server runs (by ID, so a retagged image cannot be picked up by mistake), and the host
  paths behind its mounts:

  ```sh
  docker inspect --format '{{.Image}}' <server>
  docker inspect --format '{{range .Mounts}}{{.Source}} -> {{.Destination}}{{println}}{{end}}' <server>
  ```

- Have room for a full copy of the database and of the media store.
- Work in a protected session, so that every file you write is readable only by you. The
  database dump, the media copy, the secrets, the inventories and the sampled links are
  all private. When reporting results to anyone, share only the summary count lines.

  ```sh
  umask 077
  mkdir -m 700 <backup>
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

1. **Close the instance and keep it closed.** Record the restart policies of the client
   and the server and set both to `no`, so that a reboot or an engine restart cannot
   start either of them during the window; if your platform starts containers at boot
   by its own means, turn that off for both as well. Then stop the client, which carries
   all web and extension traffic, and record when it last started: an unchanged start
   time later proves that it stayed stopped. If the API server can be reached any other
   way (a published port, another container), block that too. If your access proxy can
   admit only you for the window, you may restrict it now and lift the restriction after
   step 15.

   ```sh
   docker inspect --format '{{.Name}} {{.HostConfig.RestartPolicy.Name}}' <client> <server> \
     > <backup>/restart-policies.txt
   docker update --restart=no <client>
   docker update --restart=no <server>
   docker stop <client>
   docker inspect --format '{{.State.StartedAt}}' <client> > <backup>/client-started.txt
   ```

2. **Record the baseline from the running server**, still under the old secret. The copy
   of the tool inside the server survives stopping and starting it; copy it again if the
   container is recreated.

   ```sh
   docker cp <host copy of the tool> <server>:/tmp/secret-rotation.py
   docker exec <server> python3 /tmp/secret-rotation.py verify > <backup>/verify-before.txt
   docker exec <server> python3 /tmp/secret-rotation.py sample 3 > <backup>/urls-old.txt
   ```

3. **Stop the server**, then confirm that only the database is still running.

   ```sh
   docker stop <server>
   docker ps
   ```

4. **Take the recovery point**: a database dump, a complete copy of the media store from
   the host path behind `/data`, and a copy of `config.yaml`. Check that the copies are
   complete, for example by comparing file counts and sizes.

   ```sh
   docker exec <database> pg_dump -U <database user> <database name> > <backup>/db.sql
   cp -a <host path behind /data> <backup>/media
   cp <config.yaml> <backup>/config.yaml.old
   ```

5. **Prepare the secrets** as files: a new value, and the old one taken from the saved
   configuration.

   ```sh
   openssl rand -hex 32 > <backup>/new-secret
   grep -m1 '^secret:' <backup>/config.yaml.old | sed 's/^secret:[[:space:]]*//' \
     > <backup>/old-secret
   ```

6. **Preflight.** Check four things before anything is renamed:
   - the saved old value is the one the application uses: the first line of the first
     command must say `True` (if it says `False`, the configuration quotes or otherwise
     writes the value differently; correct `<backup>/old-secret` until it says `True`);
   - the configuration does not yet hold the new value: the second command says `False`;
   - the one-off container sees the store you backed up: its media store identity equals
     the host's `stat` of the path behind `/data`;
   - the right tool runs as the right user: its sha256 equals the host copy's, and it runs
     as the server image's user, which owns the media files.

   ```sh
   rotate status --expect-stdin < <backup>/old-secret
   rotate status --expect-stdin < <backup>/new-secret
   stat -c '%d:%i' <host path behind /data>
   sha256sum <host copy of the tool>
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

11. **Change the configuration.** Replace only the value after `secret:` in `config.yaml`
    with the contents of `<backup>/new-secret`, unquoted, and nothing else. Then confirm:
    the first line must now say `True`.

    ```sh
    rotate status --expect-stdin < <backup>/new-secret
    ```

12. **Start the server and wait for it.** The wait gives up after the seconds given and
    names the last answer; do not go on if it fails, but read `docker logs <server>`.

    ```sh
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

17. **Restore the restart policies** recorded in step 1, and any platform autostart you
    turned off.

    ```sh
    docker update --restart=<client's policy from restart-policies.txt> <client>
    docker update --restart=<server's policy from restart-policies.txt> <server>
    ```

**Why the instance reopens before the browser check.** Every check that decides whether
the media is intact (steps 6 to 13) runs while the instance is closed, and so does the
check of administrator access (step 14). A recovery point is only ever restored before the
instance reopens after it was taken, so nothing users write after reopening can be
discarded.

### Rolling back

One rule decides every case: **a recovery point may be restored only while the instance
has stayed closed since that point was taken.** Once users have been let back in, their
writes exist only in the live database and media store, so going back means a new closed
window with its own recovery point.

The instance has reopened as soon as the client has started, or traffic has been admitted
any other way, at any moment since step 1: at step 15, by a person, or by a reboot. Before
restoring a recovery point, prove that this has not happened. The command must print
`false` followed by exactly the time saved in `<backup>/client-started.txt`:

```sh
docker inspect --format '{{.State.Running}} {{.State.StartedAt}}' <client>
```

If it prints anything else, or the saved time is missing, treat the instance as having
reopened: restore nothing, keep the current state, and go back with a new operation as
described under "After reopening".

**Before reopening (step 15 not yet done).** Nothing has been written since step 4.

- *Rename back*, when the media is intact (the inventories match). Stop the server if it
  is running, put the saved `config.yaml` back, and confirm that
  `rotate status --expect-stdin < <backup>/old-secret` says `True`. Plan and apply with
  `<backup>/old-secret` (steps 8 and 9), and check that a new inventory equals
  `<backup>/inventory-before.txt`. Start the server and wait (step 12); `status` with the
  old value says `True`, and `verify` equals `<backup>/verify-before.txt`. If an
  administrator password was reset in step 14, it no longer works: reset and check it
  again (step 14). Reopen. Every link in `<backup>/urls-old.txt` must load, and every
  link in `<backup>/urls-new.txt` must return 404.
- *Restore the recovery point*, when the media is not intact: the inventories differ, or
  `apply` stopped and a new `plan` reports conflicts you cannot explain. First prove that
  the instance stayed closed (above). Keep the server stopped and restore the database,
  the media store and `config.yaml` together from step 4. Then `rotate status
  --expect-stdin < <backup>/old-secret` says `True` and `rotate inventory` equals
  `<backup>/inventory-before.txt`. Start the server and wait; `verify` equals the
  baseline; the administrator's old password passes `check-password`. Reopen. Every link
  in `<backup>/urls-old.txt` must load.

**After reopening.** Run the whole procedure again as a new operation, in a new backup
folder, with the previous old value as the target: in that operation's step 5, copy the
previous `<backup>/old-secret` to the new folder as `new-secret` instead of generating a
value, and save the value now in use as `old-secret` as usual. That operation takes its
own baseline, sample, recovery point and inventories, so its checks describe the media as
users left it, and if it needs a restore it restores its own recovery point. The first
operation's recovery point is never restored once the instance has reopened.

**If `apply` is interrupted** (a power cut, a closed terminal) in any operation, first
check whether the instance stayed closed (above); after a reboot, confirm that neither
the client nor the server was started. Then run `plan` again with the same target value:
a move that stopped half-way is reported as interrupted, is counted once by `inventory`,
and is finished by the next `apply`. If a new inventory equals that operation's
`inventory-before.txt`, finish with `apply`, or rename back as above. Otherwise, restore
that operation's recovery point only if the instance provably stayed closed; if it did
not, keep the current state and start a new operation.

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

The closure steps were added after those operations and rehearsed separately: both
restart policies were set to `no` and later restored from the record, one container per
command; the proof before a restore held while the client stayed stopped, and failed
after the client was started and stopped again, as a reboot would.

The tool's tests (`ops/test_secret_rotation.py`, 22 tests on synthetic files, run with the
server image and no network) cover a forward and inverse run with identical inventories;
an occupied target refused before any rename; a target that appears during the run left
untouched, with the source kept; a link at the target not mistaken for an interrupted
move; two files converging on one name; an interrupted move counted once by the inventory
and finished by `apply`, while distinct entries sharing an inode keep their own rows, so
removing one changes the inventory; a linked directory and a linked entry refused; no
secret in any output; the tool's hash and user reported by `status`; error text withheld;
and the readiness wait refusing redirects, a success status other than 200, wrong answers
including a JSON array, answers after its deadline, and a slow response held past it. Not
rehearsed: Docker on a production host, and restoring a recovery point, which uses the
instance's own backup method.
