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
- Copy `ops/secret-rotation.py` to the host, readable only by you.
- Know the names of the server, client and database containers, the server's image, and
  the host paths behind its mounts:

  ```sh
  docker inspect --format '{{.Config.Image}}' <server>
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
  borrows the stopped server's mounts and has no network:

  ```sh
  rotate() {
    docker run --rm -i --network none --volumes-from <server> \
      -v <host copy of the tool>:/opt/secret-rotation.py:ro \
      --entrypoint python3 <server image> /opt/secret-rotation.py "$@"
  }
  ```

### Steps

Stop at any step whose check fails, and follow the rollback section.

1. **Close the instance.** Stop the client, which carries all web and extension traffic.
   If the API server can be reached any other way (a published port, another container),
   block that as well. If your access proxy can admit only you for the window, you may
   restrict it now and lift the restriction after step 15.

   ```sh
   docker stop <client>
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

6. **Confirm the store.** The first line must say `False`, because the configuration
   still holds the old value. The media store identity must equal the host's for the
   path behind `/data`; otherwise the one-off container is not looking at that store.

   ```sh
   rotate status --expect-stdin < <backup>/new-secret
   stat -c '%d:%i' <host path behind /data>
   ```

7. **Inventory the media store.** This reads every file, so it takes a while on a large
   store; the result lists files by post, not by name.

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

15. **Reopen and check through the access proxy.** Start the client. In a fresh private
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

**Why the instance reopens before the browser check.** Every check that decides whether
the media is intact (steps 6 to 13) runs while the instance is closed, and so does the
check of administrator access (step 14). After step 15 the recovery point is never
restored, so nothing users write after reopening can be discarded: the only recovery from
then on is renaming back (rollback A), which renames their new files along with the rest.

### Rolling back

Each path ends with the same gates as the forward steps; expectations differ only in which
links load.

**A. Rename back.** Use this when the media is intact: `apply` finished, or it stopped and
the inventories still match. It is the only path after reopening.

1. Close the instance and stop the server (steps 1 and 3).
2. Put the saved `config.yaml` back as it was, then confirm:
   `rotate status --expect-stdin < <backup>/old-secret` says `True`.
3. Plan and apply with the old secret (steps 8 and 9, with `<backup>/old-secret`).
4. Before reopening, the new inventory must equal `<backup>/inventory-before.txt`. After
   reopening, users may have added files, so rely on step 13's `verify` instead.
5. Start the server and wait (step 12); `status --expect-stdin < <backup>/old-secret`
   says `True`, and `verify` matches the baseline (or reports no missing content files,
   after reopening).
6. Passwords set since step 14 were hashed with the new secret: check the administrator's
   (step 14's `check-password`); if it fails, reset and check it again.
7. Reopen. Every link in `<backup>/urls-old.txt` must load again, and every link in
   `<backup>/urls-new.txt` must return 404.

**B. Restore the recovery point.** Use this only before reopening, when the media is not
intact: the inventories differ, `verify` reports more missing files than the baseline, or
`apply` stopped and a new `plan` reports conflicts you cannot explain.

1. Keep the instance closed and the server stopped.
2. Restore the database, the media store and `config.yaml` together from step 4.
3. `rotate status --expect-stdin < <backup>/old-secret` says `True`, and
   `rotate inventory` equals `<backup>/inventory-before.txt`.
4. Start the server and wait (step 12); `verify` matches the baseline; the
   administrator's old password passes `check-password`.
5. Reopen. Every link in `<backup>/urls-old.txt` must load.

**If `apply` was interrupted** (a power cut, a closed terminal): run `plan` again with the
same secret. A move that stopped half-way is finished by the next `apply`. If a fresh
inventory equals `<backup>/inventory-before.txt`, either finish with `apply` or use path
A; otherwise use path B.

### Rehearsal record

Rehearsed on 2026-12-09 in the development instance (podman in place of Docker; images
built from `2c4686b8`; 6 posts and 30 secret-derived files, including one valid and one
unreadable custom thumbnail):

| Check | Result |
|---|---|
| Steps 1 to 4 | client and server stopped, only the database running; dump, media archive and configuration copy written with mode 600 in a mode 700 folder |
| Step 6 | `False` for the unchanged configuration; store identity equal to the host's |
| Steps 7 to 10 | 0 conflicts; 30 of 30 moved by linking; inventories identical |
| Steps 11 to 13 | `True` from the one-off container and from the started server; ready within the wait; `verify` identical to the baseline |
| Step 14 | reset succeeded; `password valid` |
| Step 15, through the client | fresh administrator password sign-in 200; a token created before the rotation 200; old links 404, new links 200 |
| Rollback A, after reopening | `True` for the old value; 30 of 30 moved back; inventory identical to the recovery point's; `verify` identical; the password set in the window rejected until reset; old links 200, new links 404 |
| Smoke test afterwards | 15 of 15 |

The tool's tests (`ops/test_secret_rotation.py`, 15 tests on synthetic files, run with
the server image and no network) cover a forward and inverse run with identical
inventories; an occupied target refused before any rename; a target that appears during
the run left untouched, with the source kept; two files converging on one name; finishing
an interrupted move; a linked directory and a linked entry refused; no secret in any
output; error text withheld; and the readiness wait refusing redirects, wrong answers and
answers after its deadline. Not rehearsed: Docker on a production host, and path B, which
uses the instance's own backup method.
