"""Tests for ops/secret-rotation.py on synthetic files.

Run with the server image, without network:

    podman run --rm --network none --user 0 -v "$PWD/ops:/ops:ro" \\
      --entrypoint python3 <server image> -m unittest discover -s /ops -v
"""

import contextlib
import hashlib
import http.server
import importlib.util
import io
import os
import shutil
import tempfile
import threading
import time
import types
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location(
    "rotation", os.path.join(HERE, "secret-rotation.py")
)
tool = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tool)

OLD, NEW = "old-test-secret", "new-test-secret"


class MediaStore(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp()
        for rel in tool.DIRS:
            os.makedirs(os.path.join(self.root, rel))
        self.config, self.posts = tool.load_app(OLD)
        self.saved_dir = self.config["data_dir"]
        self.config["data_dir"] = self.root + "/"

    def tearDown(self):
        self.config["data_dir"] = self.saved_dir
        shutil.rmtree(self.root, ignore_errors=True)

    def name(self, post_id, ext, secret):
        self.config["secret"] = secret
        return "%d_%s.%s" % (
            post_id,
            self.posts.get_post_security_hash(post_id),
            ext,
        )

    def put(self, rel, name, data):
        with open(os.path.join(self.root, rel, name), "wb") as handle:
            handle.write(data)

    def read(self, rel, name):
        with open(os.path.join(self.root, rel, name), "rb") as handle:
            return handle.read()

    def fill(self):
        self.put("posts/", self.name(1, "png", OLD), b"content one")
        self.put("posts/", self.name(2, "jpg", OLD), b"content two")
        self.put("generated-thumbnails/", self.name(1, "jpg", OLD), b"t1")
        self.put("posts/custom-thumbnails/", self.name(2, "dat", OLD), b"c2")

    def plan(self, secret):
        self.config["secret"] = secret
        return tool.build_plan(self.config, self.posts)

    def run_cmd(self, command, args, stdin=""):
        out, err = io.StringIO(), io.StringIO()
        real_load = tool.load_app

        def load(secret=None):
            config, posts = real_load(secret)
            config["data_dir"] = self.root + "/"
            return config, posts

        tool.load_app = load
        try:
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(
                err
            ), _stdin(stdin):
                code = tool.main(["tool", command] + args)
        finally:
            tool.load_app = real_load
        return code, out.getvalue(), err.getvalue()

    def inventory(self):
        return self.run_cmd("inventory", [])[1]


@contextlib.contextmanager
def _stdin(text):
    import sys

    saved = sys.stdin
    sys.stdin = io.StringIO(text + "\n")
    try:
        yield
    finally:
        sys.stdin = saved


class PlanAndApply(MediaStore):
    def test_forward_and_back_keep_every_byte(self):
        self.fill()
        before = self.inventory()
        code, out, _ = self.run_cmd("apply", ["--secret-stdin"], NEW)
        self.assertEqual(code, 0)
        self.assertIn("renamed: 4 of 4", out)
        self.assertEqual(
            self.read("posts/", self.name(1, "png", NEW)), b"content one"
        )
        self.assertEqual(self.inventory(), before)
        code, out, _ = self.run_cmd("apply", ["--secret-stdin"], OLD)
        self.assertEqual(code, 0)
        self.assertEqual(
            self.read("posts/", self.name(1, "png", OLD)), b"content one"
        )
        self.assertEqual(self.inventory(), before)

    def test_a_version_token_stays_in_the_name(self):
        # T-034: the files of a changed post carry a token after the hash.
        self.fill()
        token = "_" + "0123456789abcdef" * 2

        def versioned(secret):
            return self.name(3, "png", secret).replace(".png", token + ".png")

        self.put("posts/", versioned(OLD), b"content three")
        before = self.inventory()
        self.assertIn("posts/ 3 versioned png", before)
        code, out, _ = self.run_cmd("apply", ["--secret-stdin"], NEW)
        self.assertEqual(code, 0)
        self.assertIn("renamed: 5 of 5", out)
        self.assertEqual(self.read("posts/", versioned(NEW)), b"content three")
        self.assertEqual(self.inventory(), before)

    def test_mixed_names_are_reconciled_under_one_secret(self):
        self.fill()
        before = self.inventory()
        # Half the files under the new names, as a restored mid-run point.
        src = os.path.join(self.root, "posts/", self.name(1, "png", OLD))
        tool.move_without_replacing(
            src, os.path.join(self.root, "posts/", self.name(1, "png", NEW))
        )
        src = os.path.join(self.root, "posts/custom-thumbnails/")
        tool.move_without_replacing(
            src + self.name(2, "dat", OLD), src + self.name(2, "dat", NEW)
        )
        _, out, _ = self.run_cmd("plan", ["--secret-stdin"], OLD)
        self.assertIn("conflicts: 0", out)
        code, out, _ = self.run_cmd("apply", ["--secret-stdin"], OLD)
        self.assertEqual(code, 0)
        self.assertIn("renamed: 2 of 2", out)
        self.assertIn("left to rename: 0", out)
        self.assertEqual(self.inventory(), before)

    def test_secret_never_printed(self):
        self.fill()
        _, out, err = self.run_cmd("apply", ["--secret-stdin"], NEW)
        self.assertNotIn(NEW, out + err)
        # Each command is its own process in use; the config file still
        # holds the old secret here.
        self.config["secret"] = OLD
        _, out, err = self.run_cmd("status", ["--expect-stdin"], NEW)
        self.assertNotIn(NEW, out + err)
        self.assertIn("matches the value given: False", out)

    def test_occupied_target_is_refused_before_any_rename(self):
        self.fill()
        self.put("posts/", self.name(1, "png", NEW), b"someone else")
        code, out, err = self.run_cmd("apply", ["--secret-stdin"], NEW)
        self.assertEqual(code, 1)
        self.assertIn("target name already taken (post 1)", out)
        self.assertIn("nothing renamed", err)
        self.assertEqual(
            self.read("posts/", self.name(1, "png", NEW)), b"someone else"
        )
        self.assertEqual(
            self.read("posts/", self.name(1, "png", OLD)), b"content one"
        )

    def test_target_appearing_during_the_run_is_not_replaced(self):
        self.fill()
        late = self.name(2, "jpg", NEW)
        real_move = tool.move_without_replacing
        calls = []

        def racing_move(src, dst):
            calls.append(dst)
            if dst.endswith(late):
                self.put("posts/", late, b"arrived late")
            return real_move(src, dst)

        tool.move_without_replacing = racing_move
        try:
            code, _, err = self.run_cmd("apply", ["--secret-stdin"], NEW)
        finally:
            tool.move_without_replacing = real_move
        self.assertEqual(code, 1)
        self.assertIn("a target name appeared during the run", err)
        self.assertEqual(self.read("posts/", late), b"arrived late")
        self.assertEqual(
            self.read("posts/", self.name(2, "jpg", OLD)), b"content two"
        )

    def test_two_sources_for_one_name_conflict(self):
        self.put("posts/", "3_aaaaaaaaaaaaaaaa.png", b"a")
        self.put("posts/", "3_bbbbbbbbbbbbbbbb.png", b"b")
        _, _, problems = self.plan(NEW)
        self.assertTrue(any("same name (post 3)" in p for p in problems))

    def test_interrupted_move_is_finished(self):
        self.fill()
        src = os.path.join(self.root, "posts/", self.name(1, "png", OLD))
        os.link(
            src, os.path.join(self.root, "posts/", self.name(1, "png", NEW))
        )
        _, _, problems = self.plan(NEW)
        self.assertEqual(problems, [])
        code, _, _ = self.run_cmd("apply", ["--secret-stdin"], NEW)
        self.assertEqual(code, 0)
        self.assertFalse(os.path.lexists(src))
        self.assertEqual(
            self.read("posts/", self.name(1, "png", NEW)), b"content one"
        )

    def test_link_at_target_is_not_an_interrupted_move(self):
        self.fill()
        old = os.path.join(self.root, "posts/", self.name(1, "png", OLD))
        new = os.path.join(self.root, "posts/", self.name(1, "png", NEW))
        os.symlink(old, new)
        _, _, problems = self.plan(NEW)
        self.assertTrue(any("already taken (post 1)" in p for p in problems))
        with self.assertRaises(FileExistsError):
            tool.move_without_replacing(old, new)
        code, _, _ = self.run_cmd("apply", ["--secret-stdin"], NEW)
        self.assertEqual(code, 1)
        self.assertTrue(os.path.isfile(old) and not os.path.islink(old))
        self.assertEqual(
            self.read("posts/", self.name(1, "png", OLD)), b"content one"
        )

    def test_inventory_counts_an_interrupted_move_once(self):
        self.fill()
        before = self.inventory()
        src = os.path.join(self.root, "posts/", self.name(1, "png", OLD))
        os.link(
            src, os.path.join(self.root, "posts/", self.name(1, "png", NEW))
        )
        self.assertEqual(self.inventory(), before)
        _, out, _ = self.run_cmd("plan", ["--secret-stdin"], NEW)
        self.assertIn("1 interrupted", out)

    def test_inventory_keeps_distinct_entries_sharing_an_inode(self):
        self.fill()
        first = os.path.join(self.root, "generated-thumbnails/")
        a = os.path.join(first, self.name(1, "jpg", OLD))
        b = os.path.join(first, self.name(2, "jpg", OLD))
        os.link(a, b)  # post 2 thumbnail shares post 1's inode
        before = self.inventory()
        self.assertEqual(len(before.splitlines()), 5)
        os.unlink(b)
        self.assertNotEqual(self.inventory(), before)

    def test_status_reports_identity_without_secret(self):
        self.config["secret"] = OLD
        _, out, _ = self.run_cmd("status", ["--expect-stdin"], OLD)
        self.assertIn("matches the value given: True", out)
        with open(os.path.join(HERE, "secret-rotation.py"), "rb") as handle:
            self.assertIn(hashlib.sha256(handle.read()).hexdigest(), out)
        self.assertIn("running as uid:gid", out)
        self.assertNotIn(OLD, out)

    def test_linked_directory_is_refused(self):
        self.fill()
        outside = tempfile.mkdtemp()
        thumbs = os.path.join(self.root, "generated-thumbnails")
        shutil.rmtree(thumbs)
        os.symlink(outside, thumbs)
        try:
            code, out, _ = self.run_cmd("apply", ["--secret-stdin"], NEW)
            self.assertEqual(code, 1)
            self.assertIn("generated-thumbnails/ is a link", out)
            self.assertEqual(
                self.read("posts/", self.name(1, "png", OLD)), b"content one"
            )
        finally:
            shutil.rmtree(outside)

    def test_linked_entry_is_refused(self):
        self.fill()
        os.symlink(
            "/etc/hostname",
            os.path.join(self.root, "posts/", "9_cccccccccccccccc.png"),
        )
        code, out, _ = self.run_cmd("plan", ["--secret-stdin"], NEW)
        self.assertEqual(code, 1)
        self.assertIn("post 9 entry is not a regular file", out)

    def test_missing_secret_is_refused(self):
        code, _, err = self.run_cmd("apply", ["--secret-stdin"], "")
        self.assertEqual(code, 1)
        self.assertIn("one line", err)


class StubQuery:
    def __init__(self, rows):
        self.rows = rows

    def order_by(self, *_columns):
        return iter(self.rows)


class StubSession:
    """The database as post_rows reads it: rows as wide as the columns."""

    def __init__(self, rows):
        self.rows = rows
        self.columns = None

    def query(self, *columns):
        self.columns = columns
        return StubQuery([row[: len(columns)] for row in self.rows])


TOKEN = "0123456789abcdef0123456789abcdef"


class PostRows(MediaStore):
    """verify and sample name each post's files as the server does (T-042)."""

    ROWS = [(1, "image/png", None), (2, "image/jpeg", TOKEN)]

    def setUp(self):
        super().setUp()
        from szurubooru import db

        self.db = db
        self.saved_session = db.session
        db.session = self.session = StubSession(self.ROWS)

    def tearDown(self):
        self.db.session = self.saved_session
        super().tearDown()

    def stored(self):
        self.config["secret"] = OLD
        for post_id, mime, token in self.ROWS:
            post = types.SimpleNamespace(
                post_id=post_id, mime_type=mime, file_token=token
            )
            for path, data in (
                (self.posts.get_post_content_path(post), b"content"),
                (self.posts.get_post_thumbnail_path(post), b"thumb"),
            ):
                with open(os.path.join(self.root, path), "wb") as handle:
                    handle.write(data)

    def test_verify_finds_files_named_with_a_version_token(self):
        self.stored()
        code, out, err = self.run_cmd("verify", [])
        self.assertEqual(code, 0, err)
        self.assertIn("posts: 2", out)
        self.assertIn("content files missing: 0", out)
        self.assertIn("generated thumbnails missing: 0", out)

    def test_sample_names_a_post_by_its_version_token(self):
        self.stored()
        code, out, err = self.run_cmd("sample", ["2"])
        self.assertEqual(code, 0, err)
        self.assertIn("_%s." % TOKEN, out)

    def test_a_model_without_tokens_reads_two_columns(self):
        # Upstream's baseline server, which a rotation may also run on.
        import szurubooru

        saved_model = szurubooru.model
        szurubooru.model = types.SimpleNamespace(
            Post=types.SimpleNamespace(post_id="id", mime_type="mime")
        )
        try:
            rows = list(tool.post_rows())
        finally:
            szurubooru.model = saved_model
        self.assertEqual(len(self.session.columns), 2)
        self.assertEqual([row.file_token for row in rows], [None, None])


class Diagnostics(unittest.TestCase):
    def test_unexpected_error_text_is_withheld(self):
        def boom(args):
            raise ValueError("secret: do-not-print-this")

        saved = tool.COMMANDS["status"]
        tool.COMMANDS["status"] = boom
        err = io.StringIO()
        try:
            with contextlib.redirect_stderr(err):
                code = tool.main(["tool", "status"])
        finally:
            tool.COMMANDS["status"] = saved
        self.assertEqual(code, 1)
        self.assertNotIn("do-not-print-this", err.getvalue())
        self.assertIn("ValueError", err.getvalue())

    def test_os_error_text_is_withheld(self):
        def boom(args):
            raise FileNotFoundError(2, "No such file", "/private/path")

        saved = tool.COMMANDS["status"]
        tool.COMMANDS["status"] = boom
        err = io.StringIO()
        try:
            with contextlib.redirect_stderr(err):
                tool.main(["tool", "status"])
        finally:
            tool.COMMANDS["status"] = saved
        self.assertNotIn("/private/path", err.getvalue())
        self.assertIn("ENOENT", err.getvalue())


class Handler(http.server.BaseHTTPRequestHandler):
    mode = "ok"

    def do_GET(self):
        if self.mode == "redirect":
            self.send_response(302)
            self.send_header("Location", "http://127.0.0.1:1/")
            self.end_headers()
            return
        if self.mode == "slow":
            threading.Event().wait(2.5)
        if self.mode == "drip":
            self.send_response(200)
            self.send_header("Content-Length", "100000")
            self.end_headers()
            try:
                for _ in range(40):
                    self.wfile.write(b" ")
                    self.wfile.flush()
                    threading.Event().wait(0.1)
            except OSError:
                pass
            return
        bodies = {"other": b"{}", "array": b'["postCount"]'}
        body = bodies.get(self.mode, b'{"postCount": 1}')
        self.send_response(201 if self.mode == "created" else 200)
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


class WaitReady(unittest.TestCase):
    def serve(self, mode):
        Handler.mode = mode
        server = http.server.HTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        os.environ["PORT"] = str(server.server_address[1])

    def wait(self, seconds):
        err, out = io.StringIO(), io.StringIO()
        with contextlib.redirect_stderr(err), contextlib.redirect_stdout(out):
            code = tool.main(["tool", "wait-ready", str(seconds)])
        return code, out.getvalue() + err.getvalue()

    def test_ready(self):
        self.serve("ok")
        self.assertEqual(self.wait(5)[0], 0)

    def test_redirect_is_not_followed(self):
        self.serve("redirect")
        code, text = self.wait(3)
        self.assertEqual(code, 1)
        self.assertIn("HTTP 302", text)

    def test_other_answer_is_not_ready(self):
        self.serve("other")
        code, text = self.wait(3)
        self.assertEqual(code, 1)
        self.assertIn("unexpected answer", text)

    def test_answer_after_the_deadline_is_not_ready(self):
        self.serve("slow")
        code, _ = self.wait(1)
        self.assertEqual(code, 1)

    def test_other_success_status_is_not_ready(self):
        self.serve("created")
        code, text = self.wait(3)
        self.assertEqual(code, 1)
        self.assertIn("HTTP 201", text)

    def test_array_is_not_the_api(self):
        self.serve("array")
        code, text = self.wait(3)
        self.assertEqual(code, 1)
        self.assertIn("unexpected answer", text)

    def test_slow_body_cannot_outlast_the_deadline(self):
        self.serve("drip")
        start = time.monotonic()
        code, _ = self.wait(1)
        self.assertEqual(code, 1)
        self.assertLess(time.monotonic() - start, 1.8)


if __name__ == "__main__":
    unittest.main()
