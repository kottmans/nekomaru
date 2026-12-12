#!/usr/bin/env python3
"""Rename secret-derived media files safely during a server-secret change.

Runs with the server image. Commands that touch only files run in a one-off
container that borrows the stopped server's mounts and has no network:

    docker run --rm -i --network none --volumes-from <server> \\
      -v <host copy of this file>:/opt/secret-rotation.py:ro \\
      --entrypoint python3 <server image> /opt/secret-rotation.py <command>

Commands that need the database run in the started server container:

    docker exec <server> python3 /tmp/secret-rotation.py <command>

Commands:
    status [--expect-stdin]  effective secret checks and media store identity
    plan --secret-stdin      check every rename; exit 1 on any conflict
    apply --secret-stdin     plan, then move each file without replacement
    inventory                size and SHA-256 per file, sorted, name-free
    verify                   check every post's files (needs the database)
    sample COUNT             media paths of COUNT posts (needs the database)
    wait-ready [SECONDS]     wait for the local API (default 120 seconds)
    check-password USER      prompt for USER's password and test it (-it)

A secret given on stdin is one line, as written by `openssl rand -hex 32`.
Output contains no secret values. Conflict lines name a directory and post;
inventory and sample output are private diagnostics. Errors are reported by
type only, because their text can include configuration values or paths.
The procedure is docs/OPERATIONS.md#rotate-secret.
"""

import errno
import getpass
import hashlib
import json
import os
import re
import signal
import stat
import sys
import time
import types
import urllib.error
import urllib.request

APP = "/opt/app"
DIRS = ("posts/", "generated-thumbnails/", "posts/custom-thumbnails/")
# The file names szuru-admin --reset-filenames recognizes; since T-034 a name
# may carry its files' version token after the hash.
NAME = re.compile(r"(\d+)_[0-9a-f]{16}((?:_[0-9a-f]{32})?)\.(\S+)$")
EXAMPLE_SECRETS = {"", "change"}


class Stop(Exception):
    """An expected refusal; its message is safe to print."""


def load_app(secret=None):
    # Config loading otherwise requires the database variables, which the
    # file-only commands neither have nor need. This flag skips only that
    # check (server/szurubooru/config.py).
    os.environ.setdefault("TEST_ENVIRONMENT", "1")
    os.chdir(APP)
    sys.path.insert(0, APP)
    from szurubooru import config
    from szurubooru.func import posts

    if secret is not None:
        config.config["secret"] = secret
    return config.config, posts


def read_secret():
    value = sys.stdin.readline().strip()
    if not value or any(c.isspace() for c in value):
        raise Stop("stdin must hold the secret on one line")
    return value


def take_secret(args):
    if args != ["--secret-stdin"]:
        raise Stop("give the target secret on stdin with --secret-stdin")
    return read_secret()


def media_root(config):
    return os.path.realpath(config["data_dir"])


def check_dir(root, rel):
    """Return a problem with a media directory, or None."""
    path = os.path.join(root, rel)
    try:
        info = os.lstat(path.rstrip("/"))
    except FileNotFoundError:
        return "missing"
    if stat.S_ISLNK(info.st_mode):
        return "is a link"
    if not stat.S_ISDIR(info.st_mode):
        return "is not a directory"
    if os.path.realpath(path) != os.path.join(root, rel.rstrip("/")):
        return "resolves outside the media directory"
    if not os.access(path, os.W_OK | os.X_OK):
        return "is not writable by this user"
    return None


def scan(root, rel):
    """Yield (entry, post_id, token, ext, lstat) for matching names in rel;
    token is "", or "_" and the name's version token."""
    path = os.path.join(root, rel)
    for entry in sorted(os.listdir(path)):
        found = NAME.match(entry)
        if found:
            info = os.lstat(os.path.join(path, entry))
            yield (
                entry,
                int(found.group(1)),
                found.group(2),
                found.group(3),
                info,
            )


def build_plan(config, posts):
    """Return (moves, report, problems) for the configured secret."""
    root = media_root(config)
    moves, report, problems = [], [], []
    for rel in DIRS:
        trouble = check_dir(root, rel)
        if trouble == "missing" and rel == "posts/custom-thumbnails/":
            report.append((rel, "missing; apply creates it", 0, 0, 0))
            continue
        if trouble:
            problems.append("%s %s" % (rel, trouble))
            continue
        claimed = set()
        matched = canonical = interrupted = 0
        for entry, post_id, token, ext, info in scan(root, rel):
            matched += 1
            if not stat.S_ISREG(info.st_mode):
                problems.append(
                    "%s: post %d entry is not a regular file" % (rel, post_id)
                )
                continue
            target = "%d_%s%s.%s" % (
                post_id,
                posts.get_post_security_hash(post_id),
                token,
                ext,
            )
            if target == entry:
                canonical += 1
                continue
            src = os.path.join(root, rel, entry)
            dst = os.path.join(root, rel, target)
            if os.path.lexists(dst):
                # The same file under both names is a move that stopped
                # after linking; apply finishes it. Anything else is taken.
                if same_regular_file(src, dst):
                    interrupted += 1
                else:
                    problems.append(
                        "%s: target name already taken (post %d)"
                        % (rel, post_id)
                    )
            elif target in claimed:
                problems.append(
                    "%s: two files would get the same name (post %d)"
                    % (rel, post_id)
                )
            claimed.add(target)
            moves.append((rel, entry, target))
        state = "ok" if not interrupted else "%d interrupted" % interrupted
        report.append((rel, state, matched, canonical, matched - canonical))
    return moves, report, problems


def same_regular_file(a, b):
    """True when a and b are two regular names of one file (no links)."""
    try:
        first, second = os.lstat(a), os.lstat(b)
    except OSError:
        return False
    return (
        stat.S_ISREG(first.st_mode)
        and stat.S_ISREG(second.st_mode)
        and (first.st_dev, first.st_ino) == (second.st_dev, second.st_ino)
    )


def print_plan(report, problems):
    for rel, state, matched, canonical, pending in report:
        print(
            "%-26s %-26s files %6d  canonical %6d  to rename %6d"
            % (rel, state, matched, canonical, pending)
        )
    for problem in problems:
        print("conflict: " + problem)
    print("conflicts:", len(problems))


def move_without_replacing(src, dst):
    """Give src the name dst; the kernel refuses if dst exists."""
    if os.path.lexists(dst):
        if not same_regular_file(src, dst):
            raise FileExistsError(errno.EEXIST, "target exists")
        os.unlink(src)  # finish a move that was interrupted after linking
        return
    os.link(src, dst, follow_symlinks=False)
    if not same_regular_file(src, dst):
        raise Stop("a new name does not point at the moved file")
    os.unlink(src)


def cmd_status(args):
    expect = None
    if args == ["--expect-stdin"]:
        expect = read_secret()
    elif args:
        raise Stop("status takes only --expect-stdin")
    config, _ = load_app()
    secret = str(config["secret"] or "")
    if expect is not None:
        print("secret in config matches the value given:", secret == expect)
    print("secret is the example value:", secret in EXAMPLE_SECRETS)
    root = media_root(config)
    info = os.stat(root)
    print("media directory:", config["data_dir"])
    print("media store identity: %d:%d" % (info.st_dev, info.st_ino))
    print("running as uid:gid %d:%d" % (os.getuid(), os.getgid()))
    with open(os.path.abspath(__file__), "rb") as handle:
        tool_hash = hashlib.sha256(handle.read()).hexdigest()
    print("tool sha256:", tool_hash)
    return 0


def cmd_plan(args):
    config, posts = load_app(take_secret(args))
    _, report, problems = build_plan(config, posts)
    print_plan(report, problems)
    return 1 if problems else 0


def cmd_apply(args):
    config, posts = load_app(take_secret(args))
    moves, report, problems = build_plan(config, posts)
    print_plan(report, problems)
    if problems:
        raise Stop("nothing renamed: resolve the conflicts first")
    root = media_root(config)
    custom = os.path.join(root, "posts/custom-thumbnails")
    if not os.path.lexists(custom):
        os.mkdir(custom)
    done = 0
    for rel, entry, target in moves:
        trouble = check_dir(root, rel)
        if trouble:
            raise Stop(
                "stopped after %d of %d renames: %s %s"
                % (done, len(moves), rel, trouble)
            )
        src = os.path.join(root, rel, entry)
        dst = os.path.join(root, rel, target)
        before = os.lstat(src)
        if not stat.S_ISREG(before.st_mode):
            raise Stop(
                "stopped after %d of %d renames: a source is no longer "
                "a regular file" % (done, len(moves))
            )
        try:
            move_without_replacing(src, dst)
        except FileExistsError:
            raise Stop(
                "stopped after %d of %d renames: a target name appeared "
                "during the run; nothing was replaced" % (done, len(moves))
            )
        after = os.lstat(dst)
        if (after.st_size, after.st_mtime_ns) != (
            before.st_size,
            before.st_mtime_ns,
        ):
            raise Stop(
                "stopped after %d of %d renames: a moved file changed"
                % (done + 1, len(moves))
            )
        done += 1
    print("renamed:", done, "of", len(moves))
    _, report, problems = build_plan(config, posts)
    pending = sum(row[4] for row in report)
    print("left to rename:", pending, "conflicts:", len(problems))
    return 0 if not pending and not problems else 1


def cmd_inventory(args):
    config, _ = load_app()
    root = media_root(config)
    rows, seen = [], set()
    for rel in DIRS:
        trouble = check_dir(root, rel)
        if trouble == "missing":
            continue
        if trouble:
            raise Stop("%s %s" % (rel, trouble))
        for entry, post_id, token, ext, info in scan(root, rel):
            if not stat.S_ISREG(info.st_mode):
                raise Stop(
                    "%s: post %d entry is not a regular file" % (rel, post_id)
                )
            # The old and new names of one post's file in one directory are
            # an interrupted move: count that file once. Entries with any
            # other directory, post or extension keep their own rows.
            alias = (rel, post_id, token, ext, info.st_dev, info.st_ino)
            if alias in seen:
                continue
            seen.add(alias)
            digest = hashlib.sha256()
            with open(os.path.join(root, rel, entry), "rb") as handle:
                for block in iter(lambda: handle.read(1 << 20), b""):
                    digest.update(block)
            # Name-free: only whether the name has a version token.
            version = "versioned" if token else "-"
            rows.append(
                (rel, post_id, version, ext, info.st_size, digest.hexdigest())
            )
    for row in sorted(rows):
        print(*row)
    return 0


def post_rows():
    from szurubooru import db, model

    # The path functions read post_id and mime_type, and since T-034 the
    # version token too, where the server's model has one (T-042).
    token = getattr(model.Post, "file_token", None)
    columns = [model.Post.post_id, model.Post.mime_type]
    if token is not None:
        columns.append(token)
    for row in db.session.query(*columns).order_by(model.Post.post_id):
        yield types.SimpleNamespace(
            post_id=row[0],
            mime_type=row[1],
            file_token=row[2] if token is not None else None,
        )


def cmd_verify(args):
    config, posts = load_app()
    from szurubooru.func import files

    total = missing_content = missing_thumb = custom = 0
    for post in post_rows():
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


def cmd_sample(args):
    count = int(args[0]) if args else 3
    _, posts = load_app()
    for index, post in enumerate(post_rows()):
        if index >= count:
            break
        print("data/" + posts.get_post_content_path(post))
        print("data/" + posts.get_post_thumbnail_path(post))
    return 0


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def _deadline_reached(signum, frame):
    raise TimeoutError("deadline reached")


def cmd_wait_ready(args):
    seconds = int(args[0]) if args else 120
    deadline = time.monotonic() + seconds
    url = "http://127.0.0.1:%s/info" % os.environ.get("PORT", "6666")
    opener = urllib.request.build_opener(
        urllib.request.ProxyHandler({}), NoRedirect()
    )
    request = urllib.request.Request(
        url, headers={"Accept": "application/json"}
    )
    last = "no response"
    while True:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            break
        # The alarm bounds the whole attempt, body included, by the deadline.
        signal.signal(signal.SIGALRM, _deadline_reached)
        signal.setitimer(signal.ITIMER_REAL, remaining)
        try:
            with opener.open(request, timeout=min(5, remaining)) as response:
                status = response.status
                raw = response.read(1 << 16)
            if status != 200:
                last = "HTTP %d" % status
            else:
                body = json.loads(raw)
                if isinstance(body, dict):
                    count = body.get("postCount")
                else:
                    count = None
                if time.monotonic() > deadline:
                    last = "answered after the deadline"
                    break
                if type(count) is int and count >= 0:
                    print("API ready")
                    return 0
                last = "unexpected answer"
        except urllib.error.HTTPError as error:
            last = "HTTP %d" % error.code
        except (OSError, ValueError) as error:
            last = type(error).__name__
        finally:
            signal.setitimer(signal.ITIMER_REAL, 0)
        time.sleep(min(2, max(0, deadline - time.monotonic())))
    raise Stop("API not ready after %d seconds (last: %s)" % (seconds, last))


def cmd_check_password(args):
    if len(args) != 1:
        raise Stop("check-password takes one user name")
    load_app()
    from szurubooru.func import auth, users

    user = users.get_user_by_name_or_email(args[0])
    password = getpass.getpass("Password for %s: " % user.name)
    if auth.is_valid_password(user, password):
        print("password valid")
        return 0
    raise Stop("password not valid")


COMMANDS = {
    "status": cmd_status,
    "plan": cmd_plan,
    "apply": cmd_apply,
    "inventory": cmd_inventory,
    "verify": cmd_verify,
    "sample": cmd_sample,
    "wait-ready": cmd_wait_ready,
    "check-password": cmd_check_password,
}


def main(argv):
    if len(argv) < 2 or argv[1] not in COMMANDS:
        print(__doc__, file=sys.stderr)
        return 2
    try:
        return COMMANDS[argv[1]](argv[2:])
    except Stop as stop:
        print("error: %s" % stop, file=sys.stderr)
    except KeyboardInterrupt:
        print("error: interrupted", file=sys.stderr)
    except OSError as error:
        name = errno.errorcode.get(error.errno, "unknown")
        print(
            "error: %s (%s) during %s; details withheld"
            % (type(error).__name__, name, argv[1]),
            file=sys.stderr,
        )
    except Exception as error:
        print(
            "error: %s during %s; details withheld because they can "
            "include configuration values" % (type(error).__name__, argv[1]),
            file=sys.stderr,
        )
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
