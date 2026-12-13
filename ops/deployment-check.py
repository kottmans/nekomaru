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
                              permissions, owner, size, SHA-256 and path, then
                              an end record; refuses anything but regular
                              files and directories
    compare-manifests A B     exit 0 when A and B list the same entries, alike;
                              refuses a manifest without its end record
    count-query               the SQL that counts every table's rows and
                              digests their contents, for psql -At; it gives
                              lines "table|count|md5"
    compare-counts A B        exit 0 when A and B give every table the same
                              count and contents; --counts-only compares the
                              counts alone
    old-binding FILE          the one address the old client publishes, from
                              its saved `docker port` output; refuses any
                              other binding (several, or all interfaces)
    compose-config OPTIONS    reads `docker compose config` of the new instance
                              on stdin, before anything is created; exit 0
                              when it holds the expected services, images by
                              digest, binds (never created when missing) and
                              published address:
        --root DIR            the new instance's directory
        --old-ports FILE      the old client's saved `docker port` output
        --publish ADDR        `old`, the old client's address, or a check
                              address 127.0.0.1:PORT, which must differ from it
        --project NAME        the Compose project (default nekomaru)
    containers OPTIONS        reads `docker inspect` of the new instance's
                              containers on stdin; exit 0 when they are the
                              expected services, images, mounts and ports:
        --root, --old-ports, --publish, --project as for compose-config
        --images FILE         lines "service image-ID" for server, client, sql
        --services LIST       the services that must exist, comma-separated
        --old PATH            an old instance's store, which no mount may be,
                              contain or lie in; repeatable

Comparisons print counts only; --show adds what differs. A manifest names the
media files, whose names derive from the server secret: keep it private, and
share only the summary lines.
"""

import hashlib
import json
import os
import posixpath
import re
import stat
import sys

# Each table's row count and a digest of its rows as PostgreSQL prints them as
# text, taken in any order: equal digests mean the same rows, with the same
# values. Sequences, indexes and permissions are not compared; they come with
# a restore that succeeded.
COUNT_QUERY = """\
SELECT format('%s|%s|%s', table_name,
    (xpath('/row/c/text()', x))[1]::text, (xpath('/row/d/text()', x))[1]::text)
FROM (
    SELECT table_name, query_to_xml(format(
        'SELECT count(*) AS c, md5(coalesce(string_agg(md5(t::text), '','' '
        'ORDER BY md5(t::text)), '''')) AS d FROM %I.%I AS t',
        table_schema, table_name), false, true, '') AS x
    FROM information_schema.tables
    WHERE table_schema = 'public' AND table_type = 'BASE TABLE'
) AS tables
ORDER BY table_name;
"""

END = "# end of manifest"
END_LINE = re.compile(
    r"\A# end of manifest: (\d+) entries, sha256 ([0-9a-f]{64})\Z"
)
ENTRY = re.compile(
    r"\A(?:f\t[0-7]{4}\t\d+:\d+\t\d+\t[0-9a-f]{64}"
    r"|d\t[0-7]{4}\t\d+:\d+\t-\t-)\t([^\t]+)\Z"
)

# What the new instance's containers mount: the source below --root, the
# destination, and whether it is writable.
EXPECTED_MOUNTS = {
    "sql": {("database", "/var/lib/postgresql", True)},
    "server": {
        ("data", "/data", True),
        ("config.yaml", "/opt/app/config.yaml", False),
    },
    "client": {("data", "/data", False)},
}
# The closed window's services (profile "closed") run the same images on the
# same data, with no network: the database has none, and the server shares the
# database's, which holds only its loopback.
CLOSED = {"sql-closed": "sql", "server-closed": "server"}
EXPECTED_MOUNTS.update(
    {name: EXPECTED_MOUNTS[of] for name, of in CLOSED.items()}
)
CONFIG_NETWORK = {"sql-closed": "none", "server-closed": "service:sql-closed"}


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
    """One manifest line for `rel` under `root`, or None for an entry that is
    neither a regular file nor a directory, which is not followed."""
    full = os.path.join(root, rel)
    info = os.lstat(full)
    mode = stat.S_IMODE(info.st_mode)
    if stat.S_ISREG(info.st_mode):
        kind, size, digest = "f", str(info.st_size), file_digest(full)
    elif stat.S_ISDIR(info.st_mode):
        kind, size, digest = "d", "-", "-"
    else:
        return None
    owner = "%d:%d" % (info.st_uid, info.st_gid)
    return "\t".join((kind, "%04o" % mode, owner, size, digest, escape(rel)))


def manifest_lines(root):
    if os.path.islink(root) or not os.path.isdir(root):
        raise Stop("%s is not a directory" % root)
    # The top directory too: its owner and permissions decide what a server
    # can create in it.
    rels = ["."]

    def unreadable(error):
        # A directory the walk cannot read would leave its files out of the
        # manifest, and out of the comparison with it.
        raise error

    # A link to a directory is listed among `dirs`; the walk does not follow
    # it, and it is refused below with every other link.
    for parent, dirs, files in os.walk(root, onerror=unreadable):
        for name in dirs + files:
            rels.append(os.path.relpath(os.path.join(parent, name), root))
    lines, links, others = [], 0, 0
    for rel in sorted(rels):
        line = entry(root, rel)
        if line is not None:
            lines.append(line)
        elif os.path.islink(os.path.join(root, rel)):
            links += 1
        else:
            others += 1
    if links or others:
        # A link copied as a link can lead the new instance back into the old
        # store, and a special file is not media: neither is supported.
        raise Stop(
            "%s holds %d symbolic links and %d other special files; only "
            "regular files and directories are supported. List them with: "
            "find <directory> ! -type f ! -type d" % (root, links, others)
        )
    return lines


def manifest_bytes(lines):
    """The manifest: its lines, then an end record with their count and the
    SHA-256 of everything before it, so a cut or changed file is refused."""
    body = "".join(line + "\n" for line in lines)
    body = body.encode("utf-8", "surrogateescape")
    end = "%s: %d entries, sha256 %s\n" % (
        END,
        len(lines),
        hashlib.sha256(body).hexdigest(),
    )
    return body + end.encode("ascii")


def cmd_manifest(args):
    if len(args) != 1:
        raise Stop("manifest takes one directory")
    lines = manifest_lines(args[0])
    sys.stdout.flush()
    sys.stdout.buffer.write(manifest_bytes(lines))
    sys.stdout.buffer.flush()
    files = [line.split("\t") for line in lines if line.startswith("f\t")]
    print(
        "manifest: %d entries, %d files, %d bytes"
        % (len(lines), len(files), sum(int(fields[3]) for fields in files)),
        file=sys.stderr,
    )
    return 0


def read_manifest(path):
    with open(path, "rb") as handle:
        text = handle.read().decode("utf-8", "surrogateescape")
    lines = text[:-1].split("\n") if text.endswith("\n") else None
    end = END_LINE.match(lines[-1]) if lines else None
    if not end:
        # As when the command that wrote it failed, or the file was cut.
        raise Stop("%s has no end record; it is not a whole manifest" % path)
    body = lines[:-1]
    digest = "".join(line + "\n" for line in body)
    digest = hashlib.sha256(digest.encode("utf-8", "surrogateescape"))
    if int(end.group(1)) != len(body) or digest.hexdigest() != end.group(2):
        raise Stop("%s does not match its end record" % path)
    entries = {}
    for number, line in enumerate(body, 1):
        match = ENTRY.match(line)
        if not match:
            raise Stop("%s line %d is not a manifest line" % (path, number))
        if match.group(1) in entries:
            raise Stop("%s line %d repeats a path" % (path, number))
        entries[match.group(1)] = tuple(line.split("\t")[:5])
    if "." not in entries:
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
            fields = line.rsplit("|", 2)
            if (
                len(fields) != 3
                or not fields[0]
                or not fields[1].isdigit()
                or not re.fullmatch(r"[0-9a-f]{32}", fields[2])
            ):
                raise Stop(
                    "%s line %d is not 'table|count|md5'" % (path, number)
                )
            if fields[0] in counts:
                raise Stop("%s line %d repeats a table" % (path, number))
            counts[fields[0]] = (int(fields[1]), fields[2])
    if not counts:
        raise Stop("%s holds no table" % path)
    return counts


def cmd_compare_counts(args):
    args, show = split_show(args)
    counts_only = "--counts-only" in args
    args = [arg for arg in args if arg != "--counts-only"]
    if len(args) != 2:
        raise Stop("compare-counts takes two count files")
    first, second = read_counts(args[0]), read_counts(args[1])
    if counts_only:
        print("compared: row counts only")
        first = {table: value[0] for table, value in first.items()}
        second = {table: value[0] for table, value in second.items()}
        rows = sum(first.values()), sum(second.values())
    else:
        print("compared: row counts and contents")
        rows = (
            sum(value[0] for value in first.values()),
            sum(value[0] for value in second.values()),
        )
    status = report("tables", first, second, show)
    print("rows: first %d, second %d" % rows)
    return status


def parse_options(args, required, repeatable):
    options = {name: [] for name in repeatable}
    if len(args) % 2:
        raise Stop("%s needs a value" % args[-1])
    for name, value in zip(args[::2], args[1::2]):
        if name not in required and name not in repeatable:
            raise Stop("unknown option %s" % name)
        if value.startswith("--"):
            raise Stop("%s needs a value" % name)
        if name in repeatable:
            options[name].append(value)
        elif name in options:
            raise Stop("%s given twice" % name)
        else:
            options[name] = value
    missing = [name for name in required if name not in options]
    if missing:
        raise Stop("missing %s" % ", ".join(missing))
    return options


def image_id(value):
    return (value or "").strip().removeprefix("sha256:")


def read_images(path):
    images = {}
    with open(path, encoding="utf-8") as handle:
        for number, line in enumerate(handle, 1):
            fields = line.split()
            if not fields:
                continue
            if (
                len(fields) != 2
                or fields[0] not in ("server", "client", "sql")
                or fields[0] in images
                or not re.fullmatch(r"[0-9a-f]{64}", image_id(fields[1]))
            ):
                raise Stop(
                    "%s line %d is not 'service image-ID'" % (path, number)
                )
            images[fields[0]] = image_id(fields[1])
    if set(images) != {"server", "client", "sql"}:
        raise Stop("%s must name server, client and sql" % path)
    images.update({name: images[of] for name, of in CLOSED.items()})
    return images


def overlaps(first, second):
    """Whether one path is the other, or lies inside it."""
    return (
        first == second
        or first.startswith(second.rstrip("/") + "/")
        or second.startswith(first.rstrip("/") + "/")
    )


OLD_BINDING = re.compile(r"\A80/tcp -> (\d{1,3}(?:\.\d{1,3}){3}):(\d{1,5})\Z")


def read_old_binding(path):
    """The address the old client publishes: one line of `docker port`, for
    port 80 on one IPv4 address that is not every interface's."""
    with open(path, encoding="utf-8") as handle:
        lines = [line.strip() for line in handle if line.strip()]
    match = OLD_BINDING.match(lines[0]) if len(lines) == 1 else None
    if not match or match.group(1) == "0.0.0.0":
        raise Stop(
            "%s does not show one binding of port 80 to one IPv4 address: "
            "this procedure supports only that" % path
        )
    return "%s:%s" % match.groups()


def cmd_old_binding(args):
    if len(args) != 1:
        raise Stop("old-binding takes the saved `docker port` output")
    print(read_old_binding(args[0]))
    return 0


def resolve_publish(options):
    """The one address the new client may publish: the old client's, for
    reopening, or a loopback check address, which must not be the old one."""
    old = read_old_binding(options["--old-ports"])
    if options["--publish"] == "old":
        return old
    if not re.fullmatch(r"127\.0\.0\.1:\d{1,5}", options["--publish"]):
        raise Stop("--publish must be `old` or 127.0.0.1:PORT")
    if options["--publish"] == old:
        raise Stop(
            "the check address is the old client's: the proxy reaches it"
        )
    return options["--publish"]


def check_root(root):
    if not root.startswith("/") or posixpath.normpath(root) != root:
        raise Stop("--root must be an absolute, normal path")
    return root


def container_problems(container, service, options, images, old):
    """What differs in one container from what its service must be."""
    problems = []
    host = container.get("HostConfig") or {}
    if image_id(container.get("Image")) != images[service]:
        problems.append("runs another image than the release's")
    mounts = set()
    for mount in container.get("Mounts") or []:
        source = posixpath.normpath(mount.get("Source") or "")
        mounts.add(
            (
                (mount.get("Type") or "").lower(),
                source,
                posixpath.normpath(mount.get("Destination") or ""),
                bool(mount.get("RW")),
            )
        )
        if any(overlaps(source, store) for store in old):
            problems.append("mounts %s, an old store" % source)
    expected = {
        ("bind", posixpath.join(options["--root"], source), target, writable)
        for source, target, writable in EXPECTED_MOUNTS[service]
    }
    for mount in sorted(mounts - expected):
        problems.append("mounts %s at %s, not expected" % mount[1:3])
    for mount in sorted(expected - mounts):
        problems.append("does not mount %s at %s as expected" % mount[1:3])
    bindings = {}
    for port, binds in (host.get("PortBindings") or {}).items():
        for bind in binds or []:
            address = bind.get("HostIp") or "0.0.0.0"
            bindings.setdefault(port, []).append(
                "%s:%s" % (address, bind.get("HostPort"))
            )
    wanted = {"80/tcp": [options["publish"]]} if service == "client" else {}
    if host.get("PublishAllPorts"):
        problems.append("publishes all its ports")
    if bindings != wanted:
        shown = "; ".join(
            "%s -> %s" % (port, ", ".join(binds))
            for port, binds in sorted(bindings.items())
        )
        problems.append("publishes %s" % (shown or "nothing"))
    mode = host.get("NetworkMode") or ""
    wanted_mode = {
        "sql-closed": "none",
        "server-closed": "container:%s" % options.get("sql-closed id"),
    }.get(service)
    if wanted_mode is not None:
        if mode != wanted_mode:
            problems.append(
                "uses the network %s, not %s" % (mode, wanted_mode)
            )
    elif mode in ("host", "none") or mode.startswith("container:"):
        problems.append("uses the network %s" % mode)
    if host.get("Privileged"):
        problems.append("is privileged")
    if host.get("VolumesFrom"):
        problems.append("borrows another container's mounts")
    return problems


def cmd_containers(args):
    options = parse_options(
        args,
        ("--root", "--images", "--old-ports", "--publish", "--services"),
        ("--old", "--project"),
    )
    project = (options["--project"] or ["nekomaru"])[-1]
    check_root(options["--root"])
    options["publish"] = resolve_publish(options)
    services = options["--services"].split(",")
    if not set(services) <= set(EXPECTED_MOUNTS):
        raise Stop(
            "--services lists only %s" % ", ".join(sorted(EXPECTED_MOUNTS))
        )
    old = sorted({posixpath.normpath(path) for path in options["--old"]})
    if not old or not all(path.startswith("/") for path in old):
        raise Stop("--old names each old store by its absolute path")
    images = read_images(options["--images"])
    try:
        containers = json.load(sys.stdin)
    except ValueError:
        raise Stop("stdin is not `docker inspect` output")
    if not isinstance(containers, list) or not containers:
        raise Stop("stdin lists no container")
    for container in containers:
        labels = (container.get("Config") or {}).get("Labels") or {}
        if labels.get("com.docker.compose.service") == "sql-closed":
            options["sql-closed id"] = container.get("Id")
    problems, seen = [], {}
    for container in containers:
        labels = (container.get("Config") or {}).get("Labels") or {}
        name = (container.get("Name") or "?").lstrip("/")
        service = labels.get("com.docker.compose.service")
        if labels.get("com.docker.compose.project") != project:
            problems.append("%s: not in project %s" % (name, project))
        elif service not in services:
            problems.append("%s: service %s not expected" % (name, service))
        elif service in seen:
            problems.append("%s: a second %s container" % (name, service))
        else:
            seen[service] = name
            found = container_problems(
                container, service, options, images, old
            )
            print(
                "%s: %s, %s: %s"
                % (
                    service,
                    name,
                    (container.get("State") or {}).get("Status", "?"),
                    "NOT as expected" if found else "as expected",
                )
            )
            problems.extend("%s: %s" % (name, problem) for problem in found)
    problems.extend(
        "no %s container" % service
        for service in services
        if service not in seen
    )
    for problem in problems:
        print("refused: %s" % problem)
    if problems:
        print("containers: REFUSED")
        return 1
    print("containers: as expected")
    return 0


def config_mounts(service, config, root):
    """The binds a service's configuration asks for, as (source, target,
    writable), and what is wrong with them."""
    mounts, problems = set(), []
    for volume in config.get("volumes") or []:
        if not isinstance(volume, dict):
            # The short syntax creates a missing source on the host.
            problems.append("uses the short volume syntax: %s" % volume)
            continue
        if volume.get("type") != "bind":
            problems.append("has a %s volume" % volume.get("type"))
            continue
        if (volume.get("bind") or {}).get("create_host_path"):
            problems.append("would create a missing bind source")
        source = str(volume.get("source") or "")
        source = posixpath.normpath(posixpath.join(root, source))
        mounts.add(
            (
                source,
                posixpath.normpath(str(volume.get("target") or "")),
                not volume.get("read_only", False),
            )
        )
    expected = {
        (posixpath.join(root, source), target, writable)
        for source, target, writable in EXPECTED_MOUNTS[service]
    }
    for mount in sorted(mounts - expected):
        problems.append("binds %s at %s, not expected" % mount[:2])
    for mount in sorted(expected - mounts):
        problems.append("does not bind %s at %s as expected" % mount[:2])
    return problems


def config_ports(config):
    """The addresses a service's configuration publishes, as ADDR:PORT for
    container port 80/tcp, or a description of anything else."""
    found = []
    for port in config.get("ports") or []:
        if isinstance(port, dict):
            target, protocol = str(port.get("target")), port.get("protocol")
            address = "%s:%s" % (
                port.get("host_ip") or "0.0.0.0",
                port.get("published"),
            )
        else:
            parts = str(port).split(":")
            target, protocol = parts[-1], "tcp"
            if "/" in target:
                target, protocol = target.split("/", 1)
            address = ":".join(
                (["0.0.0.0"] if len(parts) == 2 else []) + parts[:-1]
            )
        if target != "80" or (protocol or "tcp") != "tcp":
            address = "%s (to %s/%s)" % (address, target, protocol)
        found.append(address)
    return found


def cmd_compose_config(args):
    options = parse_options(
        args, ("--root", "--old-ports", "--publish"), ("--project",)
    )
    project = (options["--project"] or ["nekomaru"])[-1]
    root = check_root(options["--root"])
    publish = resolve_publish(options)
    import yaml

    try:
        config = yaml.safe_load(sys.stdin.read())
    except yaml.YAMLError:
        raise Stop("stdin is not `docker compose config` output")
    if not isinstance(config, dict) or not config.get("services"):
        raise Stop("stdin lists no service")
    problems = []
    if config.get("name", project) != project:
        problems.append(
            "the project is %s, not %s" % (config["name"], project)
        )
    services = config["services"]
    if set(services) != set(EXPECTED_MOUNTS):
        problems.append("the services are %s" % ", ".join(sorted(services)))
    for service in sorted(set(services) & set(EXPECTED_MOUNTS)):
        settings = services[service] or {}
        found = config_mounts(service, settings, root)
        if not re.fullmatch(
            r"[^@\s]+@sha256:[0-9a-f]{64}", str(settings.get("image"))
        ):
            found.append("names its image without a digest")
        wanted = [publish] if service == "client" else []
        ports = config_ports(settings)
        if ports != wanted:
            found.append("publishes %s" % (", ".join(ports) or "nothing"))
        mode = settings.get("network_mode")
        if mode != CONFIG_NETWORK.get(service):
            found.append("uses the network %s" % (mode or "of the project"))
        profiles = settings.get("profiles") or []
        if service in CLOSED:
            if profiles != ["closed"]:
                found.append("is not only in the profile closed")
            if str(settings.get("restart", "no")) != "no":
                found.append("restarts by itself")
        elif profiles:
            found.append("is in a profile")
        for key in ("pid", "ipc"):
            if settings.get(key) == "host":
                found.append("uses the host's %s" % key)
        if settings.get("privileged"):
            found.append("is privileged")
        if settings.get("volumes_from"):
            found.append("borrows another container's volumes")
        print(
            "%s: %s" % (service, "NOT as expected" if found else "as expected")
        )
        problems.extend("%s: %s" % (service, problem) for problem in found)
    for problem in problems:
        print("refused: %s" % problem)
    if problems:
        print("configuration: REFUSED")
        return 1
    print("configuration: as expected")
    return 0


COMMANDS = {
    "manifest": cmd_manifest,
    "compare-manifests": cmd_compare_manifests,
    "count-query": cmd_count_query,
    "compare-counts": cmd_compare_counts,
    "old-binding": cmd_old_binding,
    "compose-config": cmd_compose_config,
    "containers": cmd_containers,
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
