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
| Media file names (content, generated thumbnails, custom thumbnails) | Every stored name is stale until the files are renamed. `szuru-admin --reset-filenames` renames them. |
| Password hashes (Argon2id and legacy SHA-256) | Every such password stops working until it is reset. |
| Password-reset tokens | Old reset links stop working; new ones use the new secret. |

Login tokens do not depend on the secret. Signed-in browser sessions and the companion
extension keep working through a rotation, and posts, tags, pools and accounts are
unchanged.

### Before you start

- Back up the database, and know where the instance's `config.yaml` is.
- Make sure at least one administrator can still act afterwards: either keep a signed-in
  administrator session, or plan to reset passwords with `szuru-admin` as below.
- Tell users that their passwords will need to be reset.

### Steps

1. Generate a new secret on the host and keep it out of chat, logs and tickets:

   ```sh
   openssl rand -hex 32
   ```

2. In `config.yaml`, replace the value of `secret:` with the new one. While the file is
   open, apply any pending [configuration checks](UPSTREAM.md#configuration-checks), such
   as setting `domain` to the instance's HTTPS address.

3. Create the custom-thumbnail folder if it does not exist. The rename command stops with
   an error, after renaming only part of the files, when it is missing:

   ```sh
   docker exec <server> mkdir -p /data/posts/custom-thumbnails
   ```

4. Rename every content file and thumbnail to its name under the new secret. The command
   reads `config.yaml` itself, so it already uses the new value. Run it a second time to
   confirm that nothing is left; the second run prints nothing.

   ```sh
   docker exec <server> /opt/app/szuru-admin --reset-filenames
   ```

5. Restart the server, wait until it reports healthy, then restart the client. The
   client's web server keeps the server's previous network address until it restarts and
   otherwise answers every API request with 502.

   ```sh
   docker restart <server>
   docker restart <client>
   ```

6. Check the site in a browser: images and thumbnails load. A direct image link copied
   before the rotation now returns 404; that is expected.

7. Restore passwords. A user who is still signed in can set a new password in their
   account settings without the old one. Anyone else needs an administrator:

   ```sh
   docker exec -it <server> /opt/app/szuru-admin --change-password <user name>
   ```

### Rolling back

Put the previous secret back in `config.yaml` and repeat steps 3 to 5; the rename is
deterministic, so files return to their earlier names. Passwords set after the rotation
were hashed with the new secret and must be reset again.

### Rehearsal record

Rehearsed on 2026-12-09 in the development instance (podman, the images built from
`2c4686b8`): after a rotation, the sampled post's content and thumbnail loaded under new
names and the old name returned 404; a login token created beforehand still
authenticated; password sign-in failed until `--change-password` reset it, then
succeeded. Rolling back restored the original names. The rename stopped on the missing
custom-thumbnail folder (step 3), and the client answered 502 until it was restarted
(step 5). The smoke test passed afterwards (15 of 15).
