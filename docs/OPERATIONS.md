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
`szuru-admin --reset-filenames`. The upstream command renames without checking whether
another file already holds the new name, so a stray or leftover file can be silently
overwritten, and it stops part-way when the custom-thumbnail folder is missing. The tool
plans every rename first and refuses on any conflict, renames only into free names,
checks each renamed file, and verifies every post against the database afterwards. It
prints counts only, never secret values or file names.

### Before you start

- Plan a maintenance window: nobody may use the instance from step 1 until step 11.
- Have room for a full copy of the database and of the media store.
- Know the names of the server, client and database containers and where the instance's
  `config.yaml` is on the host.
- Tell users that their passwords will need to be reset.

### Steps

Stop at any step whose check fails; the rollback section says what to do from there.

1. **Close the instance.** Stop the client, which carries all web and extension traffic.
   If the API server can be reached any other way (a published port, another container),
   block that as well.

   ```sh
   docker stop <client>
   ```

2. **Take a recovery point** now that nothing writes: a database dump, a complete copy of
   the media store, and a copy of `config.yaml` kept where only an administrator can read
   it, because it holds the current secret. Check that the copies are complete.

   ```sh
   docker exec <database> pg_dump -U <database user> <database name> > <backup>/db.sql
   ```

3. **Copy the tool into the server container and record the baseline.** Note the counts
   from `verify` and the fingerprint from `status`. An `inventory` taken now and after
   step 9 proves that every file kept its bytes; it reads every file, so it is slow on a
   large store and optional.

   ```sh
   docker cp ops/secret-rotation.py <server>:/tmp/secret-rotation.py
   docker exec <server> python3 /tmp/secret-rotation.py verify
   docker exec <server> python3 /tmp/secret-rotation.py status
   docker exec <server> python3 /tmp/secret-rotation.py inventory > <backup>/before.txt
   ```

4. **Change only the secret.** Generate a new value, put it unquoted after `secret:` in
   `config.yaml`, and change nothing else in this window, so that a rollback has one
   thing to undo. Then compute the new value's fingerprint on the host:

   ```sh
   openssl rand -hex 32
   grep -m1 '^secret:' <config.yaml> | sed 's/^secret:[[:space:]]*//' \
     | tr -d '\r\n' | sha256sum | cut -c1-12
   ```

5. **Restart the server and wait for it.** The restart makes it read the new file, even
   when the editor replaced the file rather than changing it in place. The upstream image
   has no health check, so wait with the tool; it gives up after the number of seconds
   given and then names the last response.

   ```sh
   docker restart <server>
   docker exec <server> python3 /tmp/secret-rotation.py wait-ready 120
   ```

6. **Confirm what the tool sees.** `status` must show the fingerprint from step 4 and the
   media directory you backed up. A different fingerprint means the container is not
   reading the edited file.

   ```sh
   docker exec <server> python3 /tmp/secret-rotation.py status
   ```

7. **Plan.** The command must exit 0 and report `conflicts: 0`. On any conflict nothing
   has been renamed: find the file named in the conflict, or roll back.

   ```sh
   docker exec <server> python3 /tmp/secret-rotation.py plan
   ```

8. **Apply.** It repeats the plan, renames only into free names, and checks the size and
   modification time of each renamed file. It must end with `left to rename: 0
   conflicts: 0`.

   ```sh
   docker exec <server> python3 /tmp/secret-rotation.py apply
   ```

9. **Verify.** The missing-file counts and the custom-thumbnail count must equal the
   baseline from step 3 (normally zero missing), and nothing may be left to rename. If
   you took an inventory, take another and compare: the two files must be identical.

   ```sh
   docker exec <server> python3 /tmp/secret-rotation.py verify
   docker exec <server> python3 /tmp/secret-rotation.py inventory > <backup>/after.txt
   cmp <backup>/before.txt <backup>/after.txt
   ```

10. **Restore administrator access, still closed.** Every password stopped working at
    step 5. Reset an administrator's password, and read the output: `szuru-admin` prints
    errors but still exits 0, so only "Sucessfully changed password" counts. Then test
    the new password with the tool, which must print `password valid`.

    ```sh
    docker exec -it <server> /opt/app/szuru-admin --change-password <administrator>
    docker exec -it <server> python3 /tmp/secret-rotation.py check-password <administrator>
    ```

11. **Reopen and check through the access proxy.** Start the client. In a fresh private
    window, sign in as the administrator with the new password, open several posts and
    confirm that images and thumbnails load. A direct link to an image and to a thumbnail
    saved before the rotation must now return 404. If any check fails, stop the client
    again and roll back.

    ```sh
    docker start <client>
    ```

12. **Restore everyone else's passwords.** A user who is still signed in can set a new
    password in their account settings without the old one, provided they hold
    `users:edit:self:pass` (granted to regular users by default). Anyone else needs an
    administrator to run `szuru-admin --change-password` for them.

### Rolling back

**Media intact.** Use this when `apply` finished, or stopped, and `verify` accounts for
every file. Close the instance as in step 1, put the saved `config.yaml` back, and repeat
steps 5 to 9; `status` must now show the old fingerprint. Passwords set after step 5 were
hashed with the new secret and must be reset again: repeat step 10, then step 11, and
check that links saved before the rotation load again.

**Files missing or replaced.** Use this when `verify` reports more missing files than the
baseline, an inventory differs, or `apply` reported that a renamed file changed. Rename
nothing further. Restore the database, the media store and `config.yaml` together from
the recovery point taken in step 2, then start the server and the client.

### Rehearsal record

Rehearsed on 2026-12-09 in the development instance (podman, images built from
`2c4686b8`; 6 posts and 26 secret-derived files, including one valid and one unreadable
custom thumbnail):

| Check | Result |
|---|---|
| Recovery point | database dump and media archive taken with the client stopped |
| Baseline `verify` | 6 posts, 0 content and 0 thumbnails missing, 2 custom thumbnails |
| `status` after the restart | fingerprint equal to the host's for the new value |
| A distinct file planted at one target name | `plan` and `apply` reported the conflict and exited 1; nothing renamed |
| `plan`, `apply` after moving it out of the way | 0 conflicts; 26 of 26 renamed, 0 left |
| `verify` | equal to the baseline |
| `inventory` before and after | identical |
| `check-password`, right and wrong password, client still stopped | `password valid`, exit 0; `password not valid`, exit 1 |
| Through the client after reopening | fresh administrator password sign-in 200; a token created before the rotation 200; a regular user's unreset password 403 |
| Sampled posts' content, thumbnail and custom thumbnail | new names 200; old names 404 (all six URLs each) |
| Rollback, media intact | old fingerprint; 26 of 26 renamed back; `verify` equal; inventory identical to the original; the password set during the window rejected until reset; original names 200, rotated names 404 |
| Smoke test afterwards | 15 of 15 |

The rehearsal also found and fixed two faults in the tool: the readiness probe now asks
for JSON, which the API requires, and `verify` reads only the columns it needs. Not
rehearsed: Docker on a production host, and a restore from the recovery point, which uses
the instance's own backup method.
