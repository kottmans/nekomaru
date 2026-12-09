#!/usr/bin/env python3
"""Rename secret-derived media files safely after a server-secret change.

Run inside the API server container, which has the application, its
configuration and the media store mounted:

    docker cp ops/secret-rotation.py <server>:/tmp/secret-rotation.py
    docker exec <server> python3 /tmp/secret-rotation.py <command>

Commands:
    status                 effective secret fingerprint, media directory
    plan                   check every rename; exit 1 on any conflict
    apply                  plan, then rename only where the target is free
    verify                 check every post's files under the current secret
    inventory              print size and SHA-256 per file (slow; optional)
    wait-ready [SECONDS]   wait until the API answers (default 120 seconds)
    check-password USER    prompt for USER's password and test it (needs -it)

Output is aggregate counts only: no secret values and no file names. The
procedure that uses this tool is docs/OPERATIONS.md#rotate-secret.
"""

import getpass
import hashlib
import os
import re
import sys
import time
import types
import urllib.request

APP = "/opt/app"
DIRS = ("posts/", "generated-thumbnails/", "posts/custom-thumbnails/")
# The file names szuru-admin --reset-filenames recognizes.
NAME = re.compile(r"(\d+)_[0-9a-f]{16}\.(\S+)$")
EXAMPLE_SECRETS = {"", "change"}


def fail(message):
    print("error: " + message, file=sys.stderr)
    sys.exit(1)


def load_app():
    os.chdir(APP)
    sys.path.insert(0, APP)
    from szurubooru import config
    from szurubooru.func import posts

    return config.config, posts


def fingerprint(secret):
    return hashlib.sha256(secret.encode("utf8")).hexdigest()[:12]


def cmd_status():
    config, _ = load_app()
    secret = str(config["secret"] or "")
    print("secret fingerprint:", fingerprint(secret))
    print("secret length:", len(secret))
    print("secret is the example value:", secret in EXAMPLE_SECRETS)
    print("media directory:", config["data_dir"])
    return 0


def build_plan(config, posts):
    """Return (moves, report, problems) for the current secret."""
    data = config["data_dir"]
    moves, report, problems = [], [], []
    claimed = {}
    for rel in DIRS:
        path = os.path.join(data, rel)
        if not os.path.isdir(path):
            if rel == "posts/custom-thumbnails/":
                report.append((rel, "missing; apply creates it", 0, 0, 0))
                continue
            problems.append(rel + " is missing")
            continue
        if not os.access(path, os.W_OK | os.X_OK):
            problems.append(rel + " is not writable by this user")
        matched = canonical = 0
        for entry in sorted(os.listdir(path)):
            found = NAME.match(entry)
            if not found or not os.path.isfile(os.path.join(path, entry)):
                continue
            matched += 1
            post_id, ext = int(found.group(1)), found.group(2)
            target = "%d_%s.%s" % (
                post_id,
                posts.get_post_security_hash(post_id),
                ext,
            )
            if target == entry:
                canonical += 1
                claimed.setdefault((rel, target), entry)
                continue
            key = (rel, target)
            if key in claimed and claimed[key] != entry:
                problems.append(
                    "%s: two files would get the same name (post %d)"
                    % (rel, post_id)
                )
            elif os.path.lexists(os.path.join(path, target)):
                problems.append(
                    "%s: target name already taken (post %d)" % (rel, post_id)
                )
            claimed[key] = entry
            moves.append((rel, entry, target))
        report.append((rel, "ok", matched, canonical, matched - canonical))
    return moves, report, problems


def print_plan(report, problems):
    for rel, state, matched, canonical, pending in report:
        print(
            "%-26s %-26s files %6d  canonical %6d  to rename %6d"
            % (rel, state, matched, canonical, pending)
        )
    for problem in problems:
        print("conflict: " + problem)
    print("conflicts:", len(problems))


def cmd_plan():
    config, posts = load_app()
    moves, report, problems = build_plan(config, posts)
    print_plan(report, problems)
    return 1 if problems else 0


def cmd_apply():
    config, posts = load_app()
    moves, report, problems = build_plan(config, posts)
    print_plan(report, problems)
    if problems:
        fail("nothing renamed: resolve the conflicts first")
    data = config["data_dir"]
    os.makedirs(os.path.join(data, "posts/custom-thumbnails"), exist_ok=True)
    done = 0
    for rel, entry, target in moves:
        src = os.path.join(data, rel, entry)
        dst = os.path.join(data, rel, target)
        before = os.lstat(src)
        if os.path.lexists(dst):
            fail(
                "stopped after %d of %d renames: a target appeared "
                "during the run" % (done, len(moves))
            )
        os.rename(src, dst)
        after = os.lstat(dst)
        if (after.st_size, after.st_mtime_ns) != (
            before.st_size,
            before.st_mtime_ns,
        ):
            fail(
                "stopped after %d of %d renames: a renamed file changed"
                % (done + 1, len(moves))
            )
        done += 1
    print("renamed:", done, "of", len(moves))
    moves, report, problems = build_plan(config, posts)
    pending = sum(row[4] for row in report)
    print("left to rename:", pending, "conflicts:", len(problems))
    return 0 if not pending and not problems else 1


def cmd_verify():
    config, posts = load_app()
    from szurubooru import db, model
    from szurubooru.func import files

    total = missing_content = missing_thumb = custom = 0
    # The path functions read only post_id and mime_type; stream just those.
    rows = db.session.query(model.Post.post_id, model.Post.mime_type)
    for post_id, mime_type in rows.yield_per(1000):
        post = types.SimpleNamespace(post_id=post_id, mime_type=mime_type)
        total += 1
        if not files.has(posts.get_post_content_path(post)):
            missing_content += 1
        if not files.has(posts.get_post_thumbnail_path(post)):
            missing_thumb += 1
        if files.has(posts.get_post_thumbnail_backup_path(post)):
            custom += 1
    _, report, problems = build_plan(config, posts)
    pending = sum(row[4] for row in report)
    print("posts:", total)
    print("content files missing:", missing_content)
    print("generated thumbnails missing:", missing_thumb)
    print("custom thumbnails present:", custom)
    print("files not yet renamed:", pending, "conflicts:", len(problems))
    return 0 if not missing_content and not pending and not problems else 1


def cmd_inventory():
    config, _ = load_app()
    data = config["data_dir"]
    for rel in DIRS:
        path = os.path.join(data, rel)
        if not os.path.isdir(path):
            continue
        for entry in sorted(os.listdir(path)):
            found = NAME.match(entry)
            full = os.path.join(path, entry)
            if not found or not os.path.isfile(full):
                continue
            digest = hashlib.sha256()
            with open(full, "rb") as handle:
                for block in iter(lambda: handle.read(1 << 20), b""):
                    digest.update(block)
            print(
                rel,
                found.group(1),
                found.group(2),
                os.path.getsize(full),
                digest.hexdigest(),
            )
    return 0


def cmd_wait_ready(seconds="120"):
    deadline = time.monotonic() + int(seconds)
    url = "http://127.0.0.1:%s/info" % os.environ.get("PORT", "6666")
    request = urllib.request.Request(
        url, headers={"Accept": "application/json"}
    )
    last = "no response"
    while time.monotonic() < deadline:
        try:
            with urllib.request.urlopen(request, timeout=5) as response:
                if response.status == 200:
                    print("API ready")
                    return 0
                last = "HTTP %d" % response.status
        except OSError as error:
            last = str(error)
        time.sleep(2)
    fail(
        "API not ready after %s seconds (last: %s); check its logs"
        % (seconds, last)
    )


def cmd_check_password(user_name):
    load_app()
    from szurubooru.func import auth, users

    user = users.get_user_by_name_or_email(user_name)
    password = getpass.getpass("Password for %s: " % user.name)
    if auth.is_valid_password(user, password):
        print("password valid")
        return 0
    fail("password not valid")


COMMANDS = {
    "status": cmd_status,
    "plan": cmd_plan,
    "apply": cmd_apply,
    "verify": cmd_verify,
    "inventory": cmd_inventory,
    "wait-ready": cmd_wait_ready,
    "check-password": cmd_check_password,
}

if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[1] not in COMMANDS:
        print(__doc__, file=sys.stderr)
        sys.exit(2)
    sys.exit(COMMANDS[sys.argv[1]](*sys.argv[2:]))
