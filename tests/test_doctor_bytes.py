"""Task 4d.4 part A1: doctor judges ``config.yml`` and the plugin manifest from bytes read once.

Through ``doctor.main`` (``Base.run_doctor``) on a sandbox repository (every path lies in the test's own mkdtemp
sandbox, ``self.tmp``): the read count of each file per run (F-20261129-4hj9: ``plugin.json`` once; ``config.yml`` once
by doctor's reader), the FIFO swapped into ``plugin.json`` after the check (F-20261129-3q2h), the memo of
``doctor._Reader``, the exact types of every public function added (``config.load_read``, ``plugin.version_in``,
``plugin.repository_slug_in``) and the verdicts that must hold on both interpreters."""
import builtins
import os
import signal
import unittest
from unittest import mock

from gates.lib import config, plugin
from gates.lib.result import GateError
from gates.tools import doctor
from tests.doctor_base import Base, put
from tests.helpers import make_repo, minimal_config

CONFIG = ".strict-delivery/config.yml"
PLUGIN = ".claude-plugin/plugin.json"


class Blocked(BaseException):
    """Raised by the alarm of a run that blocked (a ``BaseException``: doctor's ``except Exception`` guards let it pass)."""


class OpenSpy:
    """Counts the opens of one final name by ``os.open`` (``dir_fd`` kept) and ``builtins.open`` while it is entered; an
    optional ``hook(path)`` runs before the first open of ``watch``."""

    def __init__(self, test, name, hook=None, on_fd=False):
        self.test, self.name, self.hook, self.on_fd = test, name, hook, on_fd
        self.fd_opens, self.path_opens = [], []
        self.fired = False

    def _see(self, path, dir_fd):
        if type(path) is not str or os.path.basename(path) != self.name:
            return False
        (self.fd_opens if dir_fd is not None else self.path_opens).append(path)
        if self.hook is not None and not self.fired and (dir_fd is None or self.on_fd):
            self.fired = True
            self.hook(path)
        return True

    def __enter__(self):
        real_open, real_bopen = os.open, builtins.open
        inside = []  # an ``os.open`` made by ``open(..., opener=...)`` is the same open: counted once

        def spy_open(path, flags, *a, dir_fd=None, **kw):
            if not inside:
                self._see(path, dir_fd)
            return real_open(path, flags, *a, dir_fd=dir_fd, **kw)

        def spy_bopen(file, *a, **kw):
            self._see(file, None)
            inside.append(1)
            try:
                return real_bopen(file, *a, **kw)
            finally:
                inside.pop()
        self.patches = [mock.patch.object(os, "open", spy_open), mock.patch("builtins.open", spy_bopen)]
        for p in self.patches:
            p.start()
        return self

    def __exit__(self, *exc):
        for p in self.patches:
            p.stop()


class DoctorBytesTest(Base):
    def alarmed(self, seconds=8):
        def on_alarm(*_):
            raise Blocked("the run did not return within %d s" % seconds)
        old = signal.signal(signal.SIGALRM, on_alarm)
        self.addCleanup(signal.signal, signal.SIGALRM, old)
        signal.alarm(seconds)
        self.addCleanup(signal.alarm, 0)

    def input_line(self):
        return self.lines()[1]

    # ------------------------------------------------------------------------------------------ R1: one read per file
    def test_a1_plugin_json_opened_once_per_run(self):  # R1, F-20261129-4hj9: version and the CI slug from one read
        self.green()
        self.managed_ci()  # a managed workflow makes doctor.ci read the manifest's repository too
        with OpenSpy(self, "plugin.json") as spy:
            code, out, err = self.run_doctor()
        self.assertIn("PASS doctor.ci", out.splitlines())
        self.assertIn("PASS doctor.version", out.splitlines())
        self.assertEqual(len(spy.fd_opens) + len(spy.path_opens), 1, (spy.fd_opens, spy.path_opens))

    def test_a1_config_yml_opened_once_by_doctors_reader(self):  # R1: gate_schema's own by-path load is part A2's
        with OpenSpy(self, "config.yml") as spy:
            self.assertEqual(self.input_line(), "PASS doctor.input")
        self.assertEqual(len(spy.fd_opens), 1, spy.fd_opens)  # doctor's walk: the name from the parent descriptor

    # --------------------------------------------------------------------------------------------------- R2: the memo
    def test_a1_reader_second_ask_opens_nothing(self):  # R2
        rd = doctor._Reader(self.r)
        self.assertIsNone(rd.bytes("absent.txt"))  # absent: remembered as absent
        put(os.path.join(self.r, "absent.txt"), b"late\n")
        self.assertIsNone(rd.bytes("absent.txt"))
        put(os.path.join(self.r, ".gitignore"), b"x\n")
        a = rd.bytes(".gitignore")
        with mock.patch.object(os, "open", side_effect=AssertionError("opened")), \
                mock.patch.object(os, "lstat", side_effect=AssertionError("lstat")):
            b = rd.bytes(".gitignore")
        self.assertEqual(a, b"x\n")
        self.assertIs(a, b)

    def test_a1_reader_second_ask_of_a_refusal_is_the_same_refusal(self):  # R2
        link = os.path.join(self.r, "linked.txt")
        os.symlink(os.path.join(self.tmp, "nowhere"), link)
        rd = doctor._Reader(self.r)
        with self.assertRaises(doctor._Unreadable) as one:
            rd.bytes("linked.txt")
        os.unlink(link)
        put(link, b"now a regular file\n")  # the file changed: the run still judges what it saw first
        with mock.patch.object(os, "open", side_effect=AssertionError("opened")):
            with self.assertRaises(doctor._Unreadable) as two:
                rd.bytes("linked.txt")
        self.assertEqual((str(one.exception), one.exception.kind), ("is a symlink", "symlink"))
        self.assertEqual((str(two.exception), two.exception.kind, two.exception.late), ("is a symlink", "symlink", False))
        self.assertIsNot(one.exception, two.exception)

    def test_a1_reader_manifest_read_once_and_refusal_remembered(self):  # R2
        rd = doctor._Reader(self.r)
        first = rd.manifest(self.fw)
        with OpenSpy(self, "plugin.json") as spy:
            second = rd.manifest(self.fw)
        self.assertIs(first, second)
        self.assertEqual((spy.fd_opens, spy.path_opens), ([], []))
        bad = self.mkfw("0.1.0", name="fw2")
        put(os.path.join(bad, PLUGIN), b"{not json")
        with self.assertRaises(GateError) as one:
            rd.manifest(bad)
        put(os.path.join(bad, PLUGIN), b"{}")  # fixed afterwards: the memo still answers with the first result
        with self.assertRaises(GateError) as two:
            rd.manifest(bad)
        self.assertEqual(str(one.exception), str(two.exception))
        self.assertIn("is not valid JSON", str(two.exception))

    # ------------------------------------------------------------------------------------- M3: FIFO swapped into plugin.json
    def test_a1_fifo_swapped_into_plugin_json_after_the_check_does_not_block(self):  # M3, F-20261129-3q2h
        target = os.path.join(self.fw, PLUGIN)

        def swap(path):
            os.unlink(target)
            os.mkfifo(target)
        self.alarmed()
        with OpenSpy(self, "plugin.json", hook=swap) as spy:
            code, out, err = self.run_doctor()
        self.assertTrue(spy.fired)
        self.assertIn("FAIL doctor.version: %s: is not a regular file" % PLUGIN, out.splitlines())
        self.assertEqual(code, 1)

    def test_a1_symlinked_plugin_json_is_still_followed(self):  # M3, FS6, OQ-D1 (a): F8.S4 and F8.S5 keep loading
        target = os.path.join(self.fw, PLUGIN)
        with open(target, "rb") as fh:
            raw = fh.read()
        for where in ("inside", "outside"):
            real = os.path.join(self.fw if where == "inside" else self.tmp, "real-%s.json" % where)
            put(real, raw)
            os.unlink(target)
            os.symlink(real, target)
            with self.subTest(where=where):
                self.assertIn("PASS doctor.version", self.lines())

    def test_a1_plugin_json_fifo_present_before_the_run_is_refused_by_the_stat(self):  # M3: the existing C-moment text
        target = os.path.join(self.fw, PLUGIN)
        os.unlink(target)
        os.mkfifo(target)
        self.alarmed()
        self.assertIn("FAIL doctor.version: %s: is not a regular file" % PLUGIN, self.lines())

    # ------------------------------------------------------------------------------------------------------- X1: types
    def test_a1_exact_types(self):  # X1
        class S(str):
            pass

        class B(bytes):
            pass

        class D(dict):
            pass
        rd = doctor._Reader(self.r)
        self.assertIsNone(rd.bytes("CLAUDE.md"))
        for bad in (S("CLAUDE.md"), b"CLAUDE.md", None, 5):
            with self.subTest(rel=repr(bad)), self.assertRaises(GateError) as ctx:
                rd.bytes(bad)
            self.assertEqual(str(ctx.exception), "the path to read must be a str")
        for fw in (S(self.fw), None, b"x"):
            with self.subTest(fw=repr(fw)), self.assertRaises(GateError):
                rd.manifest(fw)
        data = plugin.manifest(self.fw)
        self.assertEqual(plugin.version_in(data), "0.1.0")
        self.assertEqual(plugin.repository_slug_in(data), "o/n")
        for fn in (plugin.version_in, plugin.repository_slug_in):
            for bad in (D(data), [("version", "0.1.0")], None, "x"):
                with self.subTest(fn=fn.__name__, arg=type(bad).__name__), self.assertRaises(GateError) as ctx:
                    fn(bad)
                self.assertEqual(str(ctx.exception), "%s: the parsed manifest must be a dict" % PLUGIN)
        with open(os.path.join(self.r, CONFIG), "rb") as fh:
            good = fh.read()
        self.assertIsInstance(config.load_read(self.r, lambda: good), dict)
        for bad in (B(good), good.decode("utf-8"), bytearray(good), 7):
            with self.subTest(read=type(bad).__name__), self.assertRaises(GateError) as ctx:
                config.load_read(self.r, lambda: bad)
            self.assertEqual(str(ctx.exception), "%s: the bytes read must be of type bytes" % CONFIG)
        with self.assertRaises(GateError) as ctx:
            config.load_read(self.r, good)
        self.assertEqual(str(ctx.exception), "%s: the reader must be callable" % CONFIG)

    def test_a1_reader_refuses_paths_that_are_not_normalised(self):  # H: nothing escapes the root, nothing is opened
        rd = doctor._Reader(self.r)
        with mock.patch.object(os, "open", side_effect=AssertionError("opened")):
            for rel in ("", ".", "..", "../x", "a/../b", "a//b", "/etc/passwd", "a/", "./a", "a\x00b"):
                with self.subTest(rel=repr(rel)), self.assertRaises(GateError) as ctx:
                    rd.bytes(rel)
                self.assertTrue(str(ctx.exception).endswith(": not a normalised relative path"), str(ctx.exception))

    def test_a1_load_read_matches_load_and_calls_read_after_the_toplevel_check(self):  # O1
        with open(os.path.join(self.r, CONFIG), "rb") as fh:
            raw = fh.read()
        self.assertEqual(config.load_read(self.r, lambda: raw), config.load(self.r))
        sub = os.path.join(self.r, "sub")
        os.mkdir(sub)
        calls = []
        with self.assertRaises(GateError) as ctx:
            config.load_read(sub, lambda: calls.append(1))
        self.assertEqual(calls, [])  # not the top level: refused before the read, as load does
        self.assertIn("root must be the repository top level", str(ctx.exception))
        with self.assertRaises(GateError) as ctx:
            config.load_read(self.r, lambda: None)
        self.assertEqual(str(ctx.exception), "%s: missing; run /strict-delivery:init" % CONFIG)
        with self.assertRaises(GateError) as ctx:
            config.load_read(self.r, lambda: b"- x\n")
        self.assertEqual(str(ctx.exception), "%s: the top level must be a mapping" % CONFIG)
        with self.assertRaises(GateError) as ctx:
            config.load_read(self.r, lambda: b"\xff\xfe")
        self.assertEqual(str(ctx.exception), "%s: not valid UTF-8" % CONFIG)
        with self.assertRaises(OSError):  # whatever the reader raises passes through
            config.load_read(self.r, lambda: (_ for _ in ()).throw(OSError("x")))

    # ----------------------------------------------------------------------- M1, M2: the texts of config.yml's states
    def config_state(self, make):
        path = os.path.join(self.r, CONFIG)
        if os.path.lexists(path):
            os.rmdir(path) if os.path.isdir(path) and not os.path.islink(path) else os.unlink(path)
        make(path)
        return self.lines()

    def test_a1_config_states_at_the_check(self):  # M1: the texts of expected_c (FS7 and the P1 file-slot row)
        outside = os.path.join(self.tmp, "outside.yml")
        with open(os.path.join(self.r, CONFIG), "rb") as fh:
            put(outside, fh.read())
        mid = os.path.join(self.r, "inside.yml")
        put(mid, b"schema: config/2\n")
        head = ["PASS doctor.python"]
        for name, make, want in (
                ("dangling", lambda p: os.symlink(os.path.join(self.tmp, "nope"), p), "cannot read file (No such file or directory)"),
                ("to inside", lambda p: os.symlink(mid, p), "is a symlink"),
                ("to outside", lambda p: os.symlink(outside, p), "is a symlink"),
                ("directory", lambda p: os.mkdir(p), "cannot read file (not a regular file)"),
                ("fifo", lambda p: os.mkfifo(p), "cannot read file (not a regular file)"),
                ("absent", lambda p: None, "missing; run /strict-delivery:init")):
            with self.subTest(state=name):
                self.alarmed()
                self.assertEqual(self.config_state(make), head + ["FAIL doctor.input: %s: %s" % (CONFIG, want)])

    def test_a1_config_swapped_after_the_check_is_refused_by_the_walk(self):  # M2: never read through, never blocks
        path = os.path.join(self.r, CONFIG)
        outside = os.path.join(self.tmp, "outside.yml")
        with open(path, "rb") as fh:
            put(outside, fh.read())
        for name, make, want in (("fifo", lambda: os.mkfifo(path), "is not a regular file"),
                                 ("symlink", lambda: os.symlink(outside, path), "is a symlink"),
                                 ("directory", lambda: os.mkdir(path), "is not a regular file")):
            with self.subTest(swapped=name):
                if os.path.lexists(path):
                    os.unlink(path) if not os.path.isdir(path) else os.rmdir(path)
                put(path, b"schema: config/2\nframework_version: 0.1.0\nprofile: strict\n")

                def swap(_):
                    os.unlink(path)
                    make()
                self.alarmed()
                with OpenSpy(self, "config.yml", hook=swap, on_fd=True) as spy:
                    lines = self.lines()
                self.assertTrue(spy.fired)
                self.assertEqual(lines, ["PASS doctor.python", "FAIL doctor.input: %s: %s" % (CONFIG, want)])

    # ------------------------------------------------------------------------------------------ H and PC1: verdicts
    def test_a1_non_utf8_config_bytes_text(self):  # H, FS7
        put(os.path.join(self.r, CONFIG), b"schema: config/2\nframework_version: \xff\n")
        self.assertEqual(self.lines(), ["PASS doctor.python", "FAIL doctor.input: %s: not valid UTF-8" % CONFIG])

    def test_a1_config_integers_4300_4301_digits_through_the_reader(self):  # PC1: one verdict, both interpreters
        head = "schema: config/2\nframework_version: 0.1.0\nprofile: strict\n"
        seen = set()
        for n in (4300, 4301):
            with self.subTest(digits=n):
                put(os.path.join(self.r, CONFIG), (head + "limits:\n  max_depth: " + "1" * n + "\n").encode("utf-8"))
                seen.add(tuple(self.lines()))
        self.assertEqual(seen, {("PASS doctor.python",
                                 "FAIL doctor.input: %s: integer too large (line 5)" % CONFIG)})

    def test_a1_root_path_holding_u_a7c0(self):  # PC1: U+A7C0 is Cn on 3.9 and Lu on 3.13: no verdict depends on it
        d = os.path.join(self.tmp, "repo-Ꟁ")
        os.mkdir(d)
        root = make_repo(d, dict(minimal_config(), framework_version="0.1.0"))
        code, out, err = self.run_doctor("--root", root)
        self.assertEqual(out.splitlines()[:2], ["PASS doctor.python", "PASS doctor.input"])
        with OpenSpy(self, "config.yml") as spy:
            self.run_doctor("--root", root)
        self.assertEqual(len(spy.fd_opens), 1)


if __name__ == "__main__":
    unittest.main()
