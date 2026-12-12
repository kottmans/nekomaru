#!/usr/bin/env python3
"""Check that a deployment's copies are exact (docs/DEPLOYMENT.md, T-041).

Runs with the server image, in a one-off container without network. A
directory is mounted read-only:

    docker run --rm --network none --user 0 -v <directory>:/data:ro \\
      -v <host copy of this file>:/opt/deployment-check.py:ro \\
      --entrypoint python3 <server image> \\
      /opt/deployment-check.py manifest /data

Files read on the host need no container:

    python3 deployment-check.py compare-manifests <first> <second>

Commands:
    manifest DIR              every entry under DIR, sorted by path: its type,
                              permissions, owner, size, SHA-256 and path
    compare-manifests A B     exit 0 when A and B list the same entries, alike
    count-query               the SQL that counts every table's rows, for
                              psql -At; it gives lines "table|count"
    compare-counts A B        exit 0 when A and B give every table the same
                              count

Comparisons print counts only; --show adds what differs. A manifest names the
media files, whose names derive from the server secret: keep it private, and
share only the summary lines.
"""

import hashlib
import os
import stat
import sys

COUNT_QUERY = """\
SELECT format('%s|%s', table_name, (xpath('/row/c/text()', query_to_xml(
    format('SELECT count(*) AS c FROM %I.%I', table_schema, table_name),
    false, true, '')))[1]::text)
FROM information_schema.tables
WHERE table_schema = 'public' AND table_type = 'BASE TABLE'
ORDER BY table_name;
"""


class Stop(Exception):
    """An expected refusal; its message is safe to print."""


def escape(path):
    return path.replace("\\", "\\\\").replace("\t", "\\t").replace("\n", "\\n")


def file_digest(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def entry(root, rel):
    """One manifest line for `rel` under `root`, which is not followed."""
    full = os.path.join(root, rel)
    info = os.lstat(full)
    mode = stat.S_IMODE(info.st_mode)
    if stat.S_ISREG(info.st_mode):
        kind, size, digest = "f", str(info.st_size), file_digest(full)
    elif stat.S_ISDIR(info.st_mode):
        kind, size, digest = "d", "-", "-"
    elif stat.S_ISLNK(info.st_mode):
        target = os.readlink(full)
        kind = "l"
        size = str(len(target))
        digest = hashlib.sha256(target.encode("utf-8", "surrogateescape"))
        digest = digest.hexdigest()
    else:
        kind, size, digest = "o", "-", "-"
    return "\t".join(
        (
            kind,
            "%04o" % mode,
            "%d:%d" % (info.st_uid, info.st_gid),
            size,
            digest,
            escape(rel),
        )
    )


def manifest_lines(root):
    if not os.path.isdir(root):
        raise Stop("%s is not a directory" % root)
    # The top directory too: its owner and permissions decide what a server
    # can create in it.
    rels = ["."]

    def unreadable(error):
        # A directory the walk cannot read would leave its files out of the
        # manifest, and out of the comparison with it.
        raise error

    for parent, dirs, files in os.walk(root, onerror=unreadable):
        # A link to a directory is listed as a link, not walked.
        names = dirs + files
        dirs[:] = [
            name
            for name in dirs
            if not os.path.islink(os.path.join(parent, name))
        ]
        for name in names:
            rels.append(os.path.relpath(os.path.join(parent, name), root))
    return [entry(root, rel) for rel in sorted(rels)]


def cmd_manifest(args):
    if len(args) != 1:
        raise Stop("manifest takes one directory")
    lines = manifest_lines(args[0])
    for line in lines:
        print(line)
    files = sum(1 for line in lines if line.startswith("f\t"))
    size = sum(
        int(line.split("\t")[3]) for line in lines if line.startswith("f\t")
    )
    print(
        "manifest: %d entries, %d files, %d bytes" % (len(lines), files, size),
        file=sys.stderr,
    )
    return 0


def read_manifest(path):
    entries = {}
    with open(path, encoding="utf-8", errors="surrogateescape") as handle:
        for number, line in enumerate(handle, 1):
            line = line.rstrip("\n")
            if not line:
                continue
            fields = line.split("\t")
            if len(fields) != 6:
                raise Stop(
                    "%s line %d is not a manifest line" % (path, number)
                )
            entries[fields[5]] = tuple(fields[:5])
    if "." not in entries:
        # Every manifest lists its top directory: an empty or cut-short file is
        # not one, as when the command that wrote it failed.
        raise Stop("%s lists no top directory; it is not a manifest" % path)
    return entries


def split_show(args):
    show = "--show" in args
    return [arg for arg in args if arg != "--show"], show


def report(label, first, second, show):
    """Compare two mappings; print counts, and with `show` the keys."""
    only_first = sorted(set(first) - set(second))
    only_second = sorted(set(second) - set(first))
    changed = sorted(
        key for key in set(first) & set(second) if first[key] != second[key]
    )
    same = len(set(first) & set(second)) - len(changed)
    print(
        "%s: first %d, second %d; same %d; only in first %d; "
        "only in second %d; different %d"
        % (
            label,
            len(first),
            len(second),
            same,
            len(only_first),
            len(only_second),
            len(changed),
        )
    )
    if show:
        for key in only_first:
            print("only in first: %s" % key)
        for key in only_second:
            print("only in second: %s" % key)
        for key in changed:
            print("different: %s" % key)
    if only_first or only_second or changed:
        print("%s: DIFFERENT" % label)
        return 1
    print("%s: identical" % label)
    return 0


def cmd_compare_manifests(args):
    args, show = split_show(args)
    if len(args) != 2:
        raise Stop("compare-manifests takes two manifests")
    return report(
        "entries", read_manifest(args[0]), read_manifest(args[1]), show
    )


def cmd_count_query(args):
    if args:
        raise Stop("count-query takes no argument")
    sys.stdout.write(COUNT_QUERY)
    return 0


def read_counts(path):
    counts = {}
    with open(path, encoding="utf-8") as handle:
        for number, line in enumerate(handle, 1):
            line = line.strip()
            if not line:
                continue
            table, sep, count = line.rpartition("|")
            if not sep or not table or not count.isdigit():
                raise Stop("%s line %d is not 'table|count'" % (path, number))
            counts[table] = int(count)
    if not counts:
        raise Stop("%s holds no table" % path)
    return counts


def cmd_compare_counts(args):
    args, show = split_show(args)
    if len(args) != 2:
        raise Stop("compare-counts takes two count files")
    first, second = read_counts(args[0]), read_counts(args[1])
    status = report("tables", first, second, show)
    print(
        "rows: first %d, second %d"
        % (sum(first.values()), sum(second.values()))
    )
    return status


COMMANDS = {
    "manifest": cmd_manifest,
    "compare-manifests": cmd_compare_manifests,
    "count-query": cmd_count_query,
    "compare-counts": cmd_compare_counts,
}


def main(argv):
    if len(argv) < 2 or argv[1] not in COMMANDS:
        print(__doc__, file=sys.stderr)
        return 2
    try:
        return COMMANDS[argv[1]](argv[2:])
    except Stop as stop:
        print("error: %s" % stop, file=sys.stderr)
    except OSError as error:
        print(
            "error: %s during %s; details withheld"
            % (type(error).__name__, argv[1]),
            file=sys.stderr,
        )
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
