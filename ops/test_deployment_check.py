"""Tests for ops/deployment-check.py on synthetic files.

Run with the server image, without network:

    podman run --rm --network none --user 0 -v "$PWD/ops:/ops:ro" \\
      --entrypoint python3 <server image> -m unittest discover -s /ops -v
"""

import contextlib
import copy
import importlib.util
import io
import json
import os
import shutil
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location(
    "deployment_check", os.path.join(HERE, "deployment-check.py")
)
tool = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tool)


class Output(io.StringIO):
    """A text stream with a byte buffer, as sys.stdout has."""

    def __init__(self):
        super().__init__()
        self.buffer = io.BytesIO()

    def value(self):
        text = self.buffer.getvalue().decode("utf-8", "surrogateescape")
        return text + self.getvalue()


def run(*args, stdin=None):
    out, err = Output(), io.StringIO()
    saved = sys.stdin
    sys.stdin = io.StringIO(stdin or "")
    try:
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            status = tool.main(["deployment-check.py"] + list(args))
    finally:
        sys.stdin = saved
    return status, out.value(), err.getvalue()


class Manifests(unittest.TestCase):
    def setUp(self):
        self.work = tempfile.mkdtemp()
        self.store = os.path.join(self.work, "store")
        os.makedirs(os.path.join(self.store, "posts", "custom-thumbnails"))
        os.makedirs(os.path.join(self.store, "generated-thumbnails"))
        self.write("posts/1_0123456789abcdef.png", b"\x89PNG one")
        self.write("posts/2_fedcba9876543210.jpg", b"\xff\xd8 two")
        self.write("generated-thumbnails/1_0123456789abcdef.jpg", b"thumb")
        self.write("name with\ttab", b"odd name")

    def tearDown(self):
        shutil.rmtree(self.work, ignore_errors=True)

    def write(self, rel, data, root=None):
        with open(os.path.join(root or self.store, rel), "wb") as handle:
            handle.write(data)

    def manifest(self, root, name):
        status, out, err = run("manifest", root)
        self.assertEqual(status, 0, err)
        path = os.path.join(self.work, name)
        with open(path, "wb") as handle:
            handle.write(out.encode("utf-8", "surrogateescape"))
        return path, out, err

    def save(self, name, text):
        path = os.path.join(self.work, name)
        with open(path, "wb") as handle:
            handle.write(text.encode("utf-8", "surrogateescape"))
        return path

    def copy(self):
        target = os.path.join(self.work, "copy")
        shutil.copytree(self.store, target, symlinks=True)
        shutil.copystat(self.store, target)
        return target

    def compare(self, first, second, *extra):
        return run("compare-manifests", first, second, *extra)

    def test_a_manifest_lists_every_entry_sorted_then_its_end(self):
        path, out, err = self.manifest(self.store, "a")
        lines = out.splitlines()
        self.assertRegex(
            lines[-1], r"^# end of manifest: 8 entries, sha256 [0-9a-f]{64}$"
        )
        paths = [line.split("\t", 5)[5] for line in lines[:-1]]
        self.assertEqual(paths, sorted(paths))
        self.assertEqual(paths[0], ".")
        kinds = {
            line.split("\t")[5]: line.split("\t")[0] for line in lines[:-1]
        }
        self.assertEqual(kinds["posts"], "d")
        self.assertEqual(kinds["posts/1_0123456789abcdef.png"], "f")
        self.assertIn("name with\\ttab", kinds)
        self.assertIn("4 files", err)

    def test_an_exact_copy_is_identical(self):
        first, _, _ = self.manifest(self.store, "a")
        second, _, _ = self.manifest(self.copy(), "b")
        status, out, _ = self.compare(first, second)
        self.assertEqual(status, 0)
        self.assertIn("entries: identical", out)

    def test_a_name_that_is_not_utf8_is_kept(self):
        name = os.fsdecode(b"posts/3_\xff\xfe.png")
        self.write(name, b"bytes")
        first, out, _ = self.manifest(self.store, "a")
        self.assertIn(name, out)
        second, _, _ = self.manifest(self.copy(), "b")
        self.assertEqual(self.compare(first, second)[0], 0)

    def test_changed_bytes_are_different(self):
        copy = self.copy()
        self.write("posts/1_0123456789abcdef.png", b"\x89PNG ONE", copy)
        first, _, _ = self.manifest(self.store, "a")
        second, _, _ = self.manifest(copy, "b")
        status, out, _ = self.compare(first, second)
        self.assertEqual(status, 1)
        self.assertIn("different 1", out)
        self.assertNotIn("1_0123456789abcdef", out)
        status, out, _ = self.compare(first, second, "--show")
        self.assertIn("different: posts/1_0123456789abcdef.png", out)

    def test_missing_and_extra_files_are_different(self):
        copy = self.copy()
        os.remove(os.path.join(copy, "posts", "2_fedcba9876543210.jpg"))
        self.write("posts/3_0000000000000000.gif", b"GIF", copy)
        first, _, _ = self.manifest(self.store, "a")
        second, _, _ = self.manifest(copy, "b")
        status, out, _ = self.compare(first, second)
        self.assertEqual(status, 1)
        self.assertIn("only in first 1", out)
        self.assertIn("only in second 1", out)

    def test_permissions_and_owners_count(self):
        copy = self.copy()
        os.chmod(os.path.join(copy, "posts"), 0o700)
        first, _, _ = self.manifest(self.store, "a")
        second, _, _ = self.manifest(copy, "b")
        status, out, _ = self.compare(first, second, "--show")
        self.assertEqual(status, 1)
        self.assertIn("different: posts", out)

    def test_a_manifest_cut_before_a_missing_file_is_refused(self):
        # The review's case: the copy lacks the last file, and the first
        # manifest was cut cleanly just before that file's line.
        self.write("posts/z_last.png", b"last")
        copy = self.copy()
        os.remove(os.path.join(copy, "posts", "z_last.png"))
        first, out, _ = self.manifest(self.store, "a")
        second, _, _ = self.manifest(copy, "b")
        lines = out.splitlines(keepends=True)
        self.assertIn("posts/z_last.png", lines[-2])
        cut = self.save("cut", "".join(lines[:-2]))
        status, out, err = self.compare(cut, second)
        self.assertEqual(status, 1)
        self.assertEqual(out, "")
        self.assertIn("has no end record", err)
        # Without the end record alone, or cut inside a line, likewise.
        for text in ("".join(lines[:-1]), "".join(lines)[:-30]):
            status, _, err = self.compare(self.save("cut", text), second)
            self.assertEqual(status, 1)
            self.assertIn("has no end record", err)

    def test_a_line_removed_or_changed_under_its_end_record_is_refused(self):
        _, out, _ = self.manifest(self.store, "a")
        lines = out.splitlines(keepends=True)
        removed = self.save("removed", "".join(lines[:-2] + lines[-1:]))
        changed = self.save("changed", out.replace("\t0755\t", "\t0700\t", 1))
        for path in (removed, changed):
            status, _, err = self.compare(path, path)
            self.assertEqual(status, 1)
            self.assertIn("does not match its end record", err)

    def test_an_empty_manifest_is_refused(self):
        empty = self.save("empty", "")
        status, _, err = self.compare(empty, empty)
        self.assertEqual(status, 1)
        self.assertIn("has no end record", err)

    def test_malformed_and_repeated_lines_are_refused(self):
        def whole(lines):
            return tool.manifest_bytes(lines).decode(
                "utf-8", "surrogateescape"
            )

        _, out, _ = self.manifest(self.store, "a")
        lines = out.splitlines()[:-1]
        cases = {
            "not a manifest line": ["not a manifest line"] + lines,
            "not a manifest line ": ["l\t0777\t0:0\t5\t%s\tlink" % ("0" * 64)]
            + lines,
            "repeats a path": lines + [lines[-1]],
        }
        for expected, body in cases.items():
            path = self.save("bad", whole(body))
            status, _, err = self.compare(path, path)
            self.assertEqual(status, 1)
            self.assertIn(expected.strip(), err)
        top = self.save("top", whole(lines[1:]))
        self.assertIn("lists no top directory", self.compare(top, top)[2])

    def test_links_and_special_files_are_refused(self):
        os.symlink("posts", os.path.join(self.store, "link-to-posts"))
        os.symlink("/elsewhere", os.path.join(self.store, "posts", "away"))
        os.mkfifo(os.path.join(self.store, "fifo"))
        status, out, err = run("manifest", self.store)
        self.assertEqual(status, 1)
        self.assertEqual(out, "")
        self.assertIn("2 symbolic links and 1 other special files", err)
        self.assertIn("find <directory> ! -type f ! -type d", err)

    def test_a_top_directory_that_is_a_link_or_missing_is_refused(self):
        link = os.path.join(self.work, "link")
        os.symlink(self.store, link)
        for path in (link, os.path.join(self.work, "none")):
            status, _, err = run("manifest", path)
            self.assertEqual(status, 1)
            self.assertIn("is not a directory", err)

    def test_an_unreadable_directory_is_refused(self):
        if os.geteuid() == 0:
            self.skipTest("root reads every directory")
        locked = os.path.join(self.store, "posts")
        os.chmod(locked, 0)
        try:
            status, out, err = run("manifest", self.store)
        finally:
            os.chmod(locked, 0o755)
        self.assertEqual(status, 1)
        self.assertEqual(out, "")
        self.assertIn("PermissionError", err)


MD5_A = "0" * 32
MD5_B = "f" * 32


class Counts(unittest.TestCase):
    def setUp(self):
        self.work = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.work, ignore_errors=True)

    def counts(self, name, text):
        path = os.path.join(self.work, name)
        with open(path, "w") as handle:
            handle.write(text)
        return path

    def test_the_query_counts_and_digests_every_public_table(self):
        status, out, _ = run("count-query")
        self.assertEqual(status, 0)
        self.assertIn("information_schema.tables", out)
        self.assertIn("table_schema = 'public'", out)
        self.assertIn("count(*)", out)
        self.assertIn("string_agg(md5(t::text)", out)
        self.assertIn("ORDER BY md5(t::text)", out)

    def test_equal_counts_and_contents_are_identical(self):
        text = "alembic_version|1|%s\npost|42|%s\ntag|7|%s\n" % (
            MD5_A,
            MD5_B,
            MD5_A,
        )
        first = self.counts("a", text)
        second = self.counts("b", text)
        status, out, _ = run("compare-counts", first, second)
        self.assertEqual(status, 0)
        self.assertIn("compared: row counts and contents", out)
        self.assertIn("tables: identical", out)
        self.assertIn("rows: first 50, second 50", out)

    def test_changed_contents_with_the_same_counts_are_different(self):
        first = self.counts("a", "post|42|%s\n" % MD5_A)
        second = self.counts("b", "post|42|%s\n" % MD5_B)
        status, out, _ = run("compare-counts", first, second, "--show")
        self.assertEqual(status, 1)
        self.assertIn("different: post", out)
        status, out, _ = run("compare-counts", first, second, "--counts-only")
        self.assertEqual(status, 0)
        self.assertIn("compared: row counts only", out)
        self.assertIn("tables: identical", out)
        self.assertIn("rows: first 42, second 42", out)

    def test_a_different_count_or_table_is_different(self):
        first = self.counts("a", "post|42|%s\ntag|7|%s\n" % (MD5_A, MD5_A))
        second = self.counts(
            "b", "post|41|%s\nsnapshot|0|%s\n" % (MD5_A, MD5_A)
        )
        for extra in ((), ("--counts-only",)):
            status, out, _ = run(
                "compare-counts", first, second, "--show", *extra
            )
            self.assertEqual(status, 1)
            self.assertIn("different: post", out)
            self.assertIn("only in first: tag", out)
            self.assertIn("only in second: snapshot", out)

    def test_malformed_repeated_or_empty_counts_are_refused(self):
        good = self.counts("good", "post|42|%s\n" % MD5_A)
        for text in (
            "post 42\n",
            "post|42\n",
            "post|42|xyz\n",
            "|42|%s\n" % MD5_A,
        ):
            bad = self.counts("bad", text)
            self.assertIn(
                "is not 'table|count|md5'", run("compare-counts", bad, good)[2]
            )
        twice = self.counts("twice", "post|1|%s\npost|1|%s\n" % (MD5_A, MD5_A))
        self.assertIn("repeats a table", run("compare-counts", twice, good)[2])
        empty = self.counts("empty", "\n")
        self.assertIn("holds no table", run("compare-counts", empty, good)[2])


ROOT = "/srv/nekomaru"
OLD = ["/srv/szurubooru/data", "/srv/szurubooru/sql"]
IDS = {"server": "a" * 64, "client": "b" * 64, "sql": "c" * 64}


def container(service, mounts, ports=None):
    return {
        "Name": "/nekomaru-%s-1" % service,
        "Image": "sha256:" + IDS[service.replace("-closed", "")],
        "Config": {
            "Labels": {
                "com.docker.compose.project": "nekomaru",
                "com.docker.compose.service": service,
            }
        },
        "State": {"Status": "created"},
        "HostConfig": {
            "PortBindings": ports or {},
            "NetworkMode": "nekomaru_default",
            "Privileged": False,
            "PublishAllPorts": False,
            "VolumesFrom": None,
        },
        "Mounts": [
            {
                "Type": "bind",
                "Source": source,
                "Destination": target,
                "Mode": "",
                "RW": writable,
                "Propagation": "rprivate",
            }
            for source, target, writable in mounts
        ],
    }


def instance():
    """`docker inspect` of the new instance as DEPLOYMENT creates it."""
    return [
        container("sql", [(ROOT + "/database", "/var/lib/postgresql", True)]),
        container(
            "server",
            [
                (ROOT + "/data", "/data", True),
                (ROOT + "/config.yaml", "/opt/app/config.yaml", False),
            ],
        ),
        container(
            "client",
            [(ROOT + "/data", "/data", False)],
            {"80/tcp": [{"HostIp": "127.0.0.1", "HostPort": "8291"}]},
        ),
    ]


OLD_PORTS = "80/tcp -> 127.0.0.1:8290\n"


class OldBinding(unittest.TestCase):
    def setUp(self):
        self.work = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.work, ignore_errors=True)

    def binding(self, text):
        path = os.path.join(self.work, "ports-old.txt")
        with open(path, "w") as handle:
            handle.write(text)
        return run("old-binding", path)

    def test_one_address_is_supported(self):
        self.assertEqual(self.binding(OLD_PORTS)[:2], (0, "127.0.0.1:8290\n"))
        self.assertEqual(
            self.binding("80/tcp -> 192.168.1.5:80\n")[1], "192.168.1.5:80\n"
        )

    def test_any_other_binding_is_refused(self):
        for text in (
            "",
            "80/tcp -> 0.0.0.0:8290\n",
            "80/tcp -> 0.0.0.0:8290\n80/tcp -> [::]:8290\n",
            "80/tcp -> [::1]:8290\n",
            "80/tcp -> 127.0.0.1:8290\n80/tcp -> 10.0.0.2:8290\n",
            "443/tcp -> 127.0.0.1:8443\n",
        ):
            status, out, err = self.binding(text)
            self.assertEqual(status, 1, text)
            self.assertEqual(out, "")
            self.assertIn("supports only that", err)


class Containers(unittest.TestCase):
    def setUp(self):
        self.work = tempfile.mkdtemp()
        self.images = os.path.join(self.work, "images.txt")
        with open(self.images, "w") as handle:
            for name, value in IDS.items():
                handle.write("%s sha256:%s\n" % (name, value))
        self.old_ports = os.path.join(self.work, "ports-old.txt")
        with open(self.old_ports, "w") as handle:
            handle.write(OLD_PORTS)

    def tearDown(self):
        shutil.rmtree(self.work, ignore_errors=True)

    def check(self, containers, services="sql,server,client", **options):
        args = [
            "containers",
            "--root",
            options.get("root", ROOT),
            "--images",
            self.images,
            "--old-ports",
            self.old_ports,
            "--publish",
            options.get("publish", "127.0.0.1:8291"),
            "--services",
            services,
        ]
        for path in OLD:
            args += ["--old", path]
        return run(*args, stdin=json.dumps(containers))

    def refused(self, containers, reason, **options):
        status, out, err = self.check(containers, **options)
        self.assertEqual(status, 1, out + err)
        self.assertIn("containers: REFUSED", out)
        self.assertIn(reason, out)
        return out

    def test_the_created_instance_is_as_expected(self):
        status, out, err = self.check(instance())
        self.assertEqual(status, 0, out + err)
        self.assertIn("client: nekomaru-client-1, created: as expected", out)
        self.assertIn("containers: as expected", out)

    def test_the_database_alone_before_the_rest_is_created(self):
        status, out, _ = self.check(instance()[:1], services="sql")
        self.assertEqual(status, 0, out)
        self.refused(instance()[:1], "no server container")

    def test_podman_image_ids_without_their_prefix(self):
        containers = instance()
        for item in containers:
            item["Image"] = item["Image"].removeprefix("sha256:")
        self.assertEqual(self.check(containers)[0], 0)

    def test_another_image_is_refused(self):
        containers = instance()
        containers[1]["Image"] = "sha256:" + "9" * 64
        self.refused(containers, "runs another image than the release's")

    def test_an_old_store_mounted_is_refused(self):
        containers = instance()
        containers[1]["Mounts"][0]["Source"] = OLD[0]
        out = self.refused(containers, "mounts /srv/szurubooru/data, an old")
        self.assertEqual(out.count("an old store"), 1)
        self.assertIn("does not mount /srv/nekomaru/data at /data", out)

    def test_a_new_directory_inside_an_old_store_is_refused(self):
        root = OLD[0] + "/new"
        containers = json.loads(json.dumps(instance()).replace(ROOT, root))
        self.refused(containers, "an old store", root=root)

    def test_an_extra_missing_or_writable_mount_is_refused(self):
        extra = instance()
        extra[0]["Mounts"].append(
            {
                "Type": "volume",
                "Source": "/var/lib/docker/volumes/x/_data",
                "Destination": "/var/lib/postgresql/data",
                "RW": True,
            }
        )
        self.refused(extra, "mounts /var/lib/docker/volumes/x/_data at")
        missing = instance()
        del missing[1]["Mounts"][1]
        self.refused(missing, "does not mount /srv/nekomaru/config.yaml")
        writable = instance()
        writable[2]["Mounts"][0]["RW"] = True
        self.refused(writable, "mounts /srv/nekomaru/data at /data, not")

    def test_the_client_must_publish_only_the_given_address(self):
        everywhere = instance()
        everywhere[2]["HostConfig"]["PortBindings"]["80/tcp"][0]["HostIp"] = ""
        self.refused(everywhere, "publishes 80/tcp -> 0.0.0.0:8291")
        self.refused(
            instance(),
            "publishes 80/tcp -> 127.0.0.1:8291",
            publish="127.0.0.1:8292",
        )
        twice = instance()
        twice[2]["HostConfig"]["PortBindings"]["80/tcp"].append(
            {"HostIp": "::1", "HostPort": "8291"}
        )
        self.refused(twice, "::1:8291")
        server = instance()
        server[1]["HostConfig"]["PortBindings"] = {
            "6666/tcp": [{"HostIp": "127.0.0.1", "HostPort": "6666"}]
        }
        self.refused(server, "nekomaru-server-1: publishes 6666/tcp")
        everything = instance()
        everything[0]["HostConfig"]["PublishAllPorts"] = True
        self.refused(everything, "nekomaru-sql-1: publishes all its ports")

    def test_reopening_takes_the_old_address_from_the_saved_ports(self):
        reopened = instance()
        reopened[2]["HostConfig"]["PortBindings"]["80/tcp"][0][
            "HostPort"
        ] = "8290"
        self.assertEqual(self.check(reopened, publish="old")[0], 0)
        # Still the check address: refused when reopening.
        self.refused(
            instance(), "publishes 80/tcp -> 127.0.0.1:8291", publish="old"
        )
        # The old client's binding is all that is read: an address typed in
        # both places for an all-interface client is not accepted.
        everywhere = instance()
        everywhere[2]["HostConfig"]["PortBindings"]["80/tcp"][0]["HostIp"] = ""
        everywhere[2]["HostConfig"]["PortBindings"]["80/tcp"][0][
            "HostPort"
        ] = "8290"
        self.refused(everywhere, "0.0.0.0:8290", publish="old")

    def test_a_check_address_must_be_loopback_and_not_the_old_one(self):
        for publish, reason in (
            ("127.0.0.1:8290", "the check address is the old client's"),
            ("0.0.0.0:8291", "--publish must be"),
            ("10.0.0.2:8291", "--publish must be"),
        ):
            status, _, err = self.check(instance(), publish=publish)
            self.assertEqual(status, 1)
            self.assertIn(reason, err)
        with open(self.old_ports, "w") as handle:
            handle.write("80/tcp -> 0.0.0.0:8290\n")
        self.assertIn("supports only that", self.check(instance())[2])

    def test_host_network_privilege_and_borrowed_mounts_are_refused(self):
        for key, value, reason in (
            ("NetworkMode", "host", "uses the network host"),
            ("Privileged", True, "is privileged"),
            ("VolumesFrom", ["old_server_1"], "borrows another container's"),
        ):
            containers = copy.deepcopy(instance())
            containers[1]["HostConfig"][key] = value
            self.refused(containers, reason)

    def test_other_projects_and_unexpected_services_are_refused(self):
        other = instance()
        other[0]["Config"]["Labels"]["com.docker.compose.project"] = "old"
        out = self.refused(other, "not in project nekomaru")
        self.assertIn("no sql container", out)
        twice = instance() + [instance()[0]]
        self.refused(twice, "a second sql container")
        self.refused(
            instance(), "service client not expected", services="sql,server"
        )

    def test_the_closed_services_have_no_network(self):
        closed = [
            container(
                "sql-closed",
                [(ROOT + "/database", "/var/lib/postgresql", True)],
            ),
            container(
                "server-closed",
                [
                    (ROOT + "/data", "/data", True),
                    (ROOT + "/config.yaml", "/opt/app/config.yaml", False),
                ],
            ),
        ]
        closed[0]["Id"] = "d" * 64
        closed[0]["HostConfig"]["NetworkMode"] = "none"
        closed[1]["HostConfig"]["NetworkMode"] = "container:" + "d" * 64
        closed[0]["Image"] = "sha256:" + IDS["sql"]
        closed[1]["Image"] = "sha256:" + IDS["server"]
        services = "sql-closed,server-closed"
        status, out, err = self.check(closed, services=services)
        self.assertEqual(status, 0, out + err)
        bridged = copy.deepcopy(closed)
        bridged[0]["HostConfig"]["NetworkMode"] = "nekomaru_default"
        self.refused(
            bridged,
            "uses the network nekomaru_default, not none",
            services=services,
        )
        elsewhere = copy.deepcopy(closed)
        elsewhere[1]["HostConfig"]["NetworkMode"] = "container:" + "e" * 64
        self.refused(elsewhere, "not container:" + "d" * 64, services=services)
        published = copy.deepcopy(closed)
        published[1]["HostConfig"]["PortBindings"] = {
            "6666/tcp": [{"HostIp": "127.0.0.1", "HostPort": "6666"}]
        }
        self.refused(published, "publishes 6666/tcp", services=services)
        # The production services may not borrow a network either.
        borrowed = instance()
        borrowed[1]["HostConfig"]["NetworkMode"] = "none"
        self.refused(borrowed, "nekomaru-server-1: uses the network none")

    def test_bad_options_and_input_are_refused(self):
        for options, reason in (
            ({"root": "relative"}, "--root must be"),
            ({"root": ROOT + "/"}, "--root must be"),
            ({"publish": "8291"}, "--publish must be"),
        ):
            status, _, err = self.check(instance(), **options)
            self.assertEqual(status, 1)
            self.assertIn(reason, err)
        status, _, err = run("containers", "--root", ROOT, stdin="[]")
        self.assertIn(
            "missing --images, --old-ports, --publish, --services", err
        )
        status, _, err = self.check([])
        self.assertIn("stdin lists no container", err)
        with open(self.images, "w") as handle:
            handle.write("server sha256:\nclient x\n")
        self.assertIn("is not 'service image-ID'", self.check(instance())[2])


DOCKER_CONFIG = """\
name: nekomaru
services:
  client:
    environment:
      BACKEND_HOST: server
    image: ghcr.io/kottmans/nekomaru-client@sha256:%(b)s
    ports:
      - mode: ingress
        host_ip: 127.0.0.1
        target: 80
        published: "8291"
        protocol: tcp
    restart: unless-stopped
    volumes:
      - type: bind
        source: /srv/nekomaru/data
        target: /data
        read_only: true
        bind: {}
  server:
    image: ghcr.io/kottmans/nekomaru-server@sha256:%(a)s
    volumes:
      - type: bind
        source: /srv/nekomaru/data
        target: /data
        bind: {}
      - type: bind
        source: /srv/nekomaru/config.yaml
        target: /opt/app/config.yaml
        read_only: true
        bind: {}
  sql:
    image: docker.io/library/postgres:19.1-alpine@sha256:%(c)s
    volumes:
      - type: bind
        source: /srv/nekomaru/database
        target: /var/lib/postgresql
        bind: {}
  sql-closed:
    profiles:
      - closed
    image: docker.io/library/postgres:19.1-alpine@sha256:%(c)s
    network_mode: none
    restart: "no"
    volumes:
      - type: bind
        source: /srv/nekomaru/database
        target: /var/lib/postgresql
        bind: {}
  server-closed:
    profiles:
      - closed
    image: ghcr.io/kottmans/nekomaru-server@sha256:%(a)s
    network_mode: service:sql-closed
    restart: "no"
    volumes:
      - type: bind
        source: /srv/nekomaru/data
        target: /data
        bind: {}
      - type: bind
        source: /srv/nekomaru/config.yaml
        target: /opt/app/config.yaml
        read_only: true
        bind: {}
""" % {
    "a": "a" * 64,
    "b": "b" * 64,
    "c": "c" * 64,
}

PODMAN_CONFIG = """\
services:
  client:
    image: ghcr.io/kottmans/nekomaru-client@sha256:%(b)s
    ports:
    - 127.0.0.1:8291:80
    volumes:
    - bind:
        create_host_path: false
      read_only: true
      source: ./data
      target: /data
      type: bind
  server:
    image: ghcr.io/kottmans/nekomaru-server@sha256:%(a)s
    volumes:
    - bind:
        create_host_path: false
      source: ./data
      target: /data
      type: bind
    - bind:
        create_host_path: false
      read_only: true
      source: ./config.yaml
      target: /opt/app/config.yaml
      type: bind
  sql:
    image: docker.io/library/postgres:19.1-alpine@sha256:%(c)s
    volumes:
    - bind:
        create_host_path: false
      source: ./database
      target: /var/lib/postgresql
      type: bind
  sql-closed:
    image: docker.io/library/postgres:19.1-alpine@sha256:%(c)s
    network_mode: none
    profiles:
    - closed
    restart: 'no'
    volumes:
    - bind:
        create_host_path: false
      source: ./database
      target: /var/lib/postgresql
      type: bind
  server-closed:
    image: ghcr.io/kottmans/nekomaru-server@sha256:%(a)s
    network_mode: service:sql-closed
    profiles:
    - closed
    restart: 'no'
    volumes:
    - bind:
        create_host_path: false
      source: ./data
      target: /data
      type: bind
    - bind:
        create_host_path: false
      read_only: true
      source: ./config.yaml
      target: /opt/app/config.yaml
      type: bind
""" % {
    "a": "a" * 64,
    "b": "b" * 64,
    "c": "c" * 64,
}


class ComposeConfig(unittest.TestCase):
    def setUp(self):
        self.work = tempfile.mkdtemp()
        self.old_ports = os.path.join(self.work, "ports-old.txt")
        with open(self.old_ports, "w") as handle:
            handle.write(OLD_PORTS)

    def tearDown(self):
        shutil.rmtree(self.work, ignore_errors=True)

    def check(self, text, publish="127.0.0.1:8291"):
        return run(
            "compose-config",
            "--root",
            ROOT,
            "--old-ports",
            self.old_ports,
            "--publish",
            publish,
            stdin=text,
        )

    def refused(self, text, reason, publish="127.0.0.1:8291"):
        status, out, err = self.check(text, publish)
        self.assertEqual(status, 1, out + err)
        self.assertIn("configuration: REFUSED", out)
        self.assertIn(reason, out)

    def test_docker_and_podman_forms_are_as_expected(self):
        for text in (DOCKER_CONFIG, PODMAN_CONFIG):
            status, out, err = self.check(text)
            self.assertEqual(status, 0, out + err)
            self.assertIn("configuration: as expected", out)

    def test_reopening_publishes_the_saved_old_address(self):
        reopened = DOCKER_CONFIG.replace(
            'published: "8291"', 'published: "8290"'
        )
        self.assertEqual(self.check(reopened, "old")[0], 0)
        self.refused(DOCKER_CONFIG, "client: publishes 127.0.0.1:8291", "old")
        everywhere = reopened.replace("        host_ip: 127.0.0.1\n", "")
        self.refused(everywhere, "client: publishes 0.0.0.0:8290", "old")
        short = PODMAN_CONFIG.replace("- 127.0.0.1:8291:80", "- 8290:80")
        self.refused(short, "client: publishes 0.0.0.0:8290", "old")

    def test_binds_that_create_or_point_elsewhere_are_refused(self):
        self.refused(
            PODMAN_CONFIG.replace(
                "create_host_path: false\n      source: ./database",
                "create_host_path: true\n      source: ./database",
            ),
            "sql: would create a missing bind source",
        )
        short = PODMAN_CONFIG.replace(
            """    - bind:
        create_host_path: false
      source: ./database
      target: /var/lib/postgresql
      type: bind""",
            "    - ./database:/var/lib/postgresql",
        )
        self.refused(short, "sql: uses the short volume syntax")
        self.refused(
            DOCKER_CONFIG.replace(
                "source: /srv/nekomaru/database", "source: /srv/szurubooru/sql"
            ),
            "sql: binds /srv/szurubooru/sql at /var/lib/postgresql, not",
        )
        self.refused(
            PODMAN_CONFIG.replace(
                "source: ./database", "source: ../szurubooru/sql"
            ),
            "sql: binds /srv/szurubooru/sql at /var/lib/postgresql",
        )
        writable = DOCKER_CONFIG.replace(
            "target: /opt/app/config.yaml\n        read_only: true\n",
            "target: /opt/app/config.yaml\n",
        )
        self.refused(writable, "server: binds /srv/nekomaru/config.yaml at")
        named = DOCKER_CONFIG.replace(
            "type: bind\n        source: /srv/nekomaru/database",
            "type: volume\n        source: pgdata",
        )
        self.refused(named, "sql: has a volume volume")

    def test_the_closed_services_network_profile_and_restart(self):
        for old, new, reason in (
            (
                "    network_mode: none\n",
                "",
                "sql-closed: uses the network of the",
            ),
            (
                "network_mode: service:sql-closed",
                "network_mode: host",
                "server-closed: uses the network host",
            ),
            (
                '    network_mode: none\n    restart: "no"\n',
                "    network_mode: none\n    restart: always\n",
                "sql-closed: restarts by itself",
            ),
        ):
            self.refused(DOCKER_CONFIG.replace(old, new, 1), reason)
        unprofiled = DOCKER_CONFIG.replace(
            "  sql-closed:\n    profiles:\n      - closed\n",
            "  sql-closed:\n",
            1,
        )
        self.refused(unprofiled, "sql-closed: is not only in the profile")
        profiled = DOCKER_CONFIG.replace(
            "  sql:\n", "  sql:\n    profiles:\n      - closed\n", 1
        )
        self.refused(profiled, "sql: is in a profile")
        published = DOCKER_CONFIG.replace(
            "    network_mode: service:sql-closed\n",
            "    network_mode: service:sql-closed\n"
            "    ports:\n      - 127.0.0.1:6666:6666\n",
        )
        self.refused(published, "server-closed: publishes 127.0.0.1:6666")

    def test_images_services_and_privileges_are_checked(self):
        self.refused(
            DOCKER_CONFIG.replace(
                "nekomaru-server@sha256:" + "a" * 64, "nekomaru-server:1.0.0"
            ),
            "server: names its image without a digest",
        )
        self.refused(
            DOCKER_CONFIG.replace("name: nekomaru", "name: szurubooru"),
            "the project is szurubooru",
        )
        extra = DOCKER_CONFIG + "  helper:\n    image: alpine\n"
        self.refused(
            extra,
            "the services are client, helper, server, server-closed, sql,"
            " sql-closed",
        )
        self.refused(
            DOCKER_CONFIG.replace(
                "    restart: unless-stopped\n",
                "    privileged: true\n    network_mode: host\n",
            ),
            "client: uses the network host",
        )
        server_port = DOCKER_CONFIG.replace(
            "  server:\n",
            "  server:\n    ports:\n      - 127.0.0.1:6666:6666\n",
        )
        self.refused(
            server_port, "server: publishes 127.0.0.1:6666 (to 6666/tcp)"
        )
        for text in ("", "- not a mapping\n", "services: {}\n", ": : :\n"):
            status, _, err = self.check(text)
            self.assertEqual(status, 1, text)


if __name__ == "__main__":
    unittest.main()
