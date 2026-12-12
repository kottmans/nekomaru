"""Tests for ops/deployment-check.py on synthetic files.

Run with the server image, without network:

    podman run --rm --network none --user 0 -v "$PWD/ops:/ops:ro" \\
      --entrypoint python3 <server image> -m unittest discover -s /ops -v
"""

import contextlib
import importlib.util
import io
import os
import shutil
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location(
    "deployment_check", os.path.join(HERE, "deployment-check.py")
)
tool = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tool)


def run(*args):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        status = tool.main(["deployment-check.py"] + list(args))
    return status, out.getvalue(), err.getvalue()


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
        os.symlink("posts", os.path.join(self.store, "link-to-posts"))

    def tearDown(self):
        shutil.rmtree(self.work, ignore_errors=True)

    def write(self, rel, data, root=None):
        with open(os.path.join(root or self.store, rel), "wb") as handle:
            handle.write(data)

    def manifest(self, root, name):
        status, out, err = run("manifest", root)
        self.assertEqual(status, 0, err)
        path = os.path.join(self.work, name)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(out)
        return path, out, err

    def copy(self):
        target = os.path.join(self.work, "copy")
        shutil.copytree(self.store, target, symlinks=True)
        shutil.copystat(self.store, target)
        return target

    def compare(self, first, second, *extra):
        return run("compare-manifests", first, second, *extra)

    def test_a_manifest_lists_every_entry_sorted(self):
        path, out, err = self.manifest(self.store, "a")
        lines = out.splitlines()
        paths = [line.split("\t", 5)[5] for line in lines]
        self.assertEqual(paths, sorted(paths))
        self.assertEqual(paths[0], ".")
        kinds = {line.split("\t")[5]: line.split("\t")[0] for line in lines}
        self.assertEqual(kinds["posts"], "d")
        self.assertEqual(kinds["link-to-posts"], "l")
        self.assertEqual(kinds["posts/1_0123456789abcdef.png"], "f")
        self.assertIn("name with\\ttab", kinds)
        self.assertIn("4 files", err)
        # The link is listed, not followed.
        self.assertNotIn("link-to-posts/1_0123456789abcdef.png", kinds)

    def test_an_exact_copy_is_identical(self):
        first, _, _ = self.manifest(self.store, "a")
        second, _, _ = self.manifest(self.copy(), "b")
        status, out, _ = self.compare(first, second)
        self.assertEqual(status, 0)
        self.assertIn("entries: identical", out)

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

    def test_a_retargeted_link_is_different(self):
        copy = self.copy()
        os.remove(os.path.join(copy, "link-to-posts"))
        os.symlink("generated-thumbnails", os.path.join(copy, "link-to-posts"))
        first, _, _ = self.manifest(self.store, "a")
        second, _, _ = self.manifest(copy, "b")
        self.assertEqual(self.compare(first, second)[0], 1)

    def test_a_missing_directory_is_refused(self):
        status, _, err = run("manifest", os.path.join(self.work, "none"))
        self.assertEqual(status, 1)
        self.assertIn("is not a directory", err)

    def test_an_unreadable_directory_is_refused(self):
        if os.geteuid() == 0:
            self.skipTest("root reads every directory")
        locked = os.path.join(self.store, "posts")
        os.chmod(locked, 0)
        try:
            status, _, err = run("manifest", self.store)
        finally:
            os.chmod(locked, 0o755)
        self.assertEqual(status, 1)
        self.assertIn("PermissionError", err)

    def test_an_empty_manifest_is_refused(self):
        empty = os.path.join(self.work, "empty")
        open(empty, "w").close()
        status, _, err = self.compare(empty, empty)
        self.assertEqual(status, 1)
        self.assertIn("lists no top directory", err)

    def test_a_malformed_manifest_is_refused(self):
        bad = os.path.join(self.work, "bad")
        with open(bad, "w") as handle:
            handle.write("not a manifest line\n")
        status, _, err = self.compare(bad, bad)
        self.assertEqual(status, 1)
        self.assertIn("is not a manifest line", err)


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

    def test_the_query_counts_every_public_table(self):
        status, out, _ = run("count-query")
        self.assertEqual(status, 0)
        self.assertIn("information_schema.tables", out)
        self.assertIn("table_schema = 'public'", out)
        self.assertIn("count(*)", out)

    def test_equal_counts_are_identical(self):
        text = "alembic_version|1\npost|42\ntag|7\n"
        first = self.counts("a", text)
        second = self.counts("b", text)
        status, out, _ = run("compare-counts", first, second)
        self.assertEqual(status, 0)
        self.assertIn("tables: identical", out)
        self.assertIn("rows: first 50, second 50", out)

    def test_a_different_count_or_table_is_different(self):
        first = self.counts("a", "post|42\ntag|7\n")
        second = self.counts("b", "post|41\nsnapshot|0\n")
        status, out, _ = run("compare-counts", first, second, "--show")
        self.assertEqual(status, 1)
        self.assertIn("different: post", out)
        self.assertIn("only in first: tag", out)
        self.assertIn("only in second: snapshot", out)

    def test_malformed_or_empty_counts_are_refused(self):
        bad = self.counts("bad", "post 42\n")
        good = self.counts("good", "post|42\n")
        self.assertIn(
            "is not 'table|count'", run("compare-counts", bad, good)[2]
        )
        empty = self.counts("empty", "\n")
        self.assertIn("holds no table", run("compare-counts", empty, good)[2])


if __name__ == "__main__":
    unittest.main()
