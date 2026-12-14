"""Task 4d.4 parts A1 to A3 and C1 (the plan folders' handoffs through the reader: F-20261128-76jn; the doctor.context rows
of F-20261129-ck53): doctor judges ``config.yml``, the plugin manifest, the context file and the register records
from bytes read once (A2: the ``read=`` reader of ``gate_schema.check``, ``index.render`` and ``Store.load``).

Through ``doctor.main`` (``Base.run_doctor``) on a sandbox repository (every path lies in the test's own mkdtemp
sandbox, ``self.tmp``): the read count of each file per run (F-20261129-4hj9: ``plugin.json`` once; ``config.yml`` once
by doctor's reader), the FIFO swapped into ``plugin.json`` after the check (F-20261129-3q2h), the memo of
``doctor._Reader``, the exact types of every public function added (``config.load_read``, ``plugin.version_in``,
``plugin.repository_slug_in``) and the verdicts that must hold on both interpreters."""
import builtins
import errno
import os
import signal
import stat
import sys
import unittest
from unittest import mock

from gates import gate_schema
from gates.lib import config, plugin, store, yamlsub
from gates.lib.result import GateError
from gates.tools import doctor, githooks, index
from tests.doctor_base import Base, CONTEXT_OK, clear, put
from tests.helpers import git, make_repo, minimal_config, write_record
from tests.test_index import dec, fnd

CONFIG = ".strict-delivery/config.yml"
PLUGIN = ".claude-plugin/plugin.json"
CONTEXT = ".strict-delivery/context.yml"
DEC = ".strict-delivery/state/decisions/DEC-20261031-k3f9.yml"
FND = ".strict-delivery/state/findings/F-20261031-k3f9.yml"
ARCH = "docs/strict-delivery/architecture.md"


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

    def test_f1_exact_types_of_the_bytes_and_the_names(self):  # X1, T1-T3, PC1 (F-20261212-mycy)
        class B(bytes):
            pass

        class S(str):
            pass
        self.assertEqual(yamlsub.load_bytes(b"a: 1\n", "x.yml"), {"a": 1})
        self.assertEqual(yamlsub.load_bytes(b"a: 1\n", "Ꟁ.yml"), {"a": 1})  # PC1: U+A7C0 in an exact str is accepted
        for bad in (B(b"a: 1\n"), bytearray(b"a: 1\n"), memoryview(b"a: 1\n"), "a: 1\n", None):  # T1
            with self.subTest(data=type(bad).__name__), self.assertRaises(yamlsub.YamlError) as ctx:
                yamlsub.load_bytes(bad, "x.yml")
            self.assertEqual((ctx.exception.line, ctx.exception.reason),
                             (0, "load_bytes: data must be of type bytes, got %s" % type(bad).__name__))
        for bad in (S("x.yml"), 5, b"x.yml"):  # T2: ``shown`` of each of the three, refused before ``read`` is called
            calls = []

            def read():
                calls.append(1)
                return b"a: 1\n"
            for name, call in (("load_bytes", lambda: yamlsub.load_bytes(b"a: 1\n", bad)),
                               ("read_via", lambda: yamlsub.read_via(read, bad)),
                               ("load_read", lambda: yamlsub.load_read(read, bad))):
                with self.subTest(fn=name, shown=type(bad).__name__), self.assertRaises(yamlsub.YamlError) as ctx:
                    call()
                self.assertEqual((ctx.exception.line, ctx.exception.reason),
                                 (0, "%s: shown must be of type str, got %s" % (name, type(bad).__name__)))
            self.assertEqual(calls, [])
        verdicts = set()  # PC1: 4300 and 4301 digits, one verdict on both interpreters
        for n in (4300, 4301):
            try:
                yamlsub.load_bytes(b"a: " + b"9" * n + b"\n", "x.yml")
                verdicts.add("loaded")
            except yamlsub.YamlError as e:
                verdicts.add(e.reason)
        self.assertEqual(len(verdicts), 1, verdicts)
        for bad in (S(self.r), os.fsencode(self.r), 5, None):  # T3: ``config.load_read``'s root
            with self.subTest(root=type(bad).__name__), self.assertRaises(GateError) as ctx:
                config.load_read(bad, lambda: b"x")
            self.assertEqual(str(ctx.exception), "%s: root must be of type str, got %s" % (CONFIG, type(bad).__name__))
        with open(os.path.join(self.r, CONFIG), "rb") as fh:
            good = fh.read()
        self.assertIsInstance(config.load_read(self.r, lambda: good), dict)

    def test_f3_a_symlinked_parent_reads_as_a_parent_and_a_symlinked_file_as_a_file(self):  # R1 (F-20261212-pmdf)
        sd = os.path.join(self.r, ".strict-delivery")
        outside = os.path.join(self.tmp, "outside-sd")
        os.mkdir(outside)
        put(os.path.join(outside, "config.yml"), b"x: 1\n")
        absent = "cannot read file (%s)" % os.strerror(errno.ENOENT)

        def reason():
            with self.assertRaises(doctor._Unreadable) as ctx:
                doctor._Reader(self.r).bytes(CONFIG)
            return doctor._config_reason(self.r, ctx.exception)
        os.rename(sd, sd + ".aside")  # the parent a symlink: dangling, to a directory inside the root, to one outside
        for name, target in (("dangling", os.path.join(self.tmp, "nowhere")), ("inside", sd + ".aside"), ("outside", outside)):
            os.symlink(target, sd)
            try:
                with self.subTest(parent=name):
                    self.assertEqual(reason(), "parent .strict-delivery is a symlink")
            finally:
                os.unlink(sd)
        os.rename(sd + ".aside", sd)
        config_yml = os.path.join(self.r, CONFIG)  # the file a symlink: dangling reads as the lstat-follow failure, a link that resolves as a link
        inside = os.path.join(self.r, "inside.yml")
        put(inside, b"x: 1\n")
        os.rename(config_yml, config_yml + ".aside")
        for name, target, want in (("dangling", os.path.join(self.tmp, "nowhere"), absent), ("inside", inside, "is a symlink"),
                                   ("outside", os.path.join(outside, "config.yml"), "is a symlink")):
            os.symlink(target, config_yml)
            try:
                with self.subTest(file=name):
                    self.assertEqual(reason(), want)
            finally:
                os.unlink(config_yml)
        os.rename(config_yml + ".aside", config_yml)

    def test_f4_a_str_subclass_framework_dir_goes_to_the_plugin_each_time_and_an_exact_str_is_read_once(self):  # K4
        class S(str):
            pass
        rd = doctor._Reader(self.r)
        with mock.patch.object(plugin, "manifest", wraps=plugin.manifest) as m:
            for _ in range(2):  # not memoised: the plugin refuses a subclass itself, each time
                with self.assertRaises(GateError) as ctx:
                    rd.manifest(S(self.fw))
                self.assertTrue(str(ctx.exception).startswith("framework_dir "), str(ctx.exception))
        self.assertEqual(m.call_count, 2)
        with mock.patch.object(plugin, "manifest", wraps=plugin.manifest) as m:
            first = rd.manifest(self.fw)
            self.assertIs(rd.manifest(self.fw), first)
        self.assertEqual(m.call_count, 1)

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

    # ============================================================================================ part A2 (4d.4)
    def records(self):
        write_record(self.r, DEC, dec("DEC-20261031-k3f9"))
        write_record(self.r, FND, fnd("F-20261031-k3f9"))

    def reader_over_files(self, calls):
        """A reader of the contract the libraries take: ``read(rel)`` -> the bytes, ``None`` for an absent file."""
        def read(rel):
            calls.append(rel)
            path = os.path.join(self.r, rel)
            if not os.path.lexists(path):
                return None
            with open(path, "rb") as fh:
                return fh.read()
        return read

    @staticmethod
    def triples(res):
        return [(ln.status, ln.id, ln.reason) for ln in res.lines]

    def by_path(self, spy):
        """The opens by path of a file of the sandbox repository (the framework's own schema files share the names)."""
        return [p for p in spy.path_opens if p.startswith(self.r + os.sep)]

    def test_a2_config_yml_opened_once_per_run(self):  # R1, F-20261129-4hj9: doctor's read and gate_schema's, one open
        self.records()
        with OpenSpy(self, "config.yml") as spy:
            code, out, err = self.run_doctor()
        self.assertIn("PASS doctor.registers", out.splitlines())
        self.assertIn("PASS doctor.indexes", out.splitlines())
        self.assertEqual(self.by_path(spy), [])  # nothing reads it by path any more
        self.assertEqual(len(spy.fd_opens), 1, spy.fd_opens)

    def test_a2_each_register_record_and_the_context_file_opened_once_per_run(self):  # R1, F-20261129-4hj9
        self.records()
        for name in ("DEC-20261031-k3f9.yml", "F-20261031-k3f9.yml", "context.yml"):
            with self.subTest(file=name):
                with OpenSpy(self, name) as spy:
                    code, out, err = self.run_doctor()
                self.assertIn("PASS doctor.context", out.splitlines())
                self.assertIn("PASS doctor.registers", out.splitlines())
                self.assertIn("PASS doctor.indexes", out.splitlines())
                self.assertEqual(self.by_path(spy), [])
                self.assertEqual(len(spy.fd_opens), 1, spy.fd_opens)

    def test_a2_the_libraries_ask_their_reader_once_per_file(self):  # R1, O1: with a reader the result is the by-path result
        self.records()
        cfg = config.load(self.r)
        calls = []
        read = self.reader_over_files(calls)
        want = self.triples(gate_schema.check(["--root", self.r]))
        self.assertEqual(self.triples(gate_schema.check(["--root", self.r], read=read)), want)
        self.assertEqual(sorted(calls), sorted([CONFIG, CONTEXT, DEC, FND]))  # each file once, no other file
        del calls[:]
        self.assertEqual(index.render(self.r, cfg, read=read), index.render(self.r, cfg))
        self.assertEqual(sorted(calls), sorted([DEC, FND]))
        del calls[:]
        recs = store.Store(self.r, "decision", cfg).load(read)
        self.assertEqual([r.file for r in recs], [DEC])
        self.assertEqual(calls, [DEC])

    def test_a2_markdown_and_front_matter_kinds_are_judged_from_the_reader_too(self):  # O1: the lines of the by-path run
        files = {".strict-delivery/state/plans/p/mutations/t.md": "mutation-transcript",
                 "docs/strict-delivery/reviews/x/r.md": "review-report", "docs/strict-delivery/INDEX.md": "overview"}
        for rel in files:
            self.write(rel, "not what the schema asks for\n")
        calls = []
        want = self.triples(gate_schema.check(["--root", self.r]))
        got = self.triples(gate_schema.check(["--root", self.r], read=self.reader_over_files(calls)))
        self.assertEqual(got, want)
        failed = [t[1] for t in want if t[0] == "FAIL"]
        for rel, kind in files.items():  # the precondition: the file was judged, and read once through the reader
            self.assertIn("schema.%s.%s" % (kind, rel), failed)
            self.assertEqual(calls.count(rel), 1, rel)

    def test_g1_a_non_callable_reader_of_read_via_and_load_read_is_refused_by_name(self):  # R1, R2, X1, PC1 (F-20261212-639t)
        class Obj:  # not callable
            pass

        class Caller:
            def __call__(self):
                return b"a: 1\n"

        class Holder:
            def get(self):
                return b"a: 1\n"

        def func():
            return b"a: 1\n"
        for what, read in (("function", func), ("lambda", lambda: b"a: 1\n"), ("bound method", Holder().get),
                           ("callable object", Caller())):
            with self.subTest(accepted=what):
                self.assertEqual(yamlsub.read_via(read, "x.yml"), b"a: 1\n")
                self.assertEqual(yamlsub.load_read(read, "x.yml"), {"a": 1})
        for bad, name in ((5, "int"), (None, "NoneType"), ("x", "str"), (b"x", "bytes"), (object(), "object"), (Obj(), "Obj")):
            for shown in ("x.yml", "Ꟁ.yml"):  # PC1: U+A7C0 in ``shown`` gives the same text
                for fn, call, text in (("read_via", yamlsub.read_via, "read_via: read must be callable, got %s"),
                                       ("load_read", yamlsub.load_read, "load_read: read must be callable, got %s")):
                    with self.subTest(fn=fn, read=name, shown=shown), self.assertRaises(yamlsub.YamlError) as ctx:
                        call(bad, shown)
                    self.assertEqual((ctx.exception.line, ctx.exception.reason), (0, text % name))

    def test_a2_read_contract_and_exact_types(self):  # X1: every parameter of each function added or changed
        class B(bytes):
            pass
        self.records()
        cfg = config.load(self.r)
        yamlsub.need_read(None)
        yamlsub.need_read(lambda rel: None)
        for bad in (5, "x", b"x", object()):
            for name, call in (("need_read", lambda: yamlsub.need_read(bad)),
                               ("check", lambda: gate_schema.check(["--root", self.r], read=bad)),
                               ("render", lambda: index.render(self.r, cfg, read=bad)),
                               ("load", lambda: store.Store(self.r, "decision", cfg).load(bad))):
                with self.subTest(fn=name, read=type(bad).__name__), self.assertRaises(TypeError) as ctx:
                    call()
                self.assertEqual(str(ctx.exception), "read must be callable or None, got %s" % type(bad).__name__)
        absent = "cannot read file (%s)" % os.strerror(errno.ENOENT)
        self.assertEqual(yamlsub.read_via(lambda: b"a: 1\n", "x.yml"), b"a: 1\n")
        self.assertEqual(yamlsub.load_read(lambda: b"a: 1\n", "x.yml"), {"a": 1})
        for bad, why in ((None, absent), (B(b"a: 1\n"), "the bytes read must be of type bytes"),
                         ("a: 1\n", "the bytes read must be of type bytes"),
                         (bytearray(b"a: 1\n"), "the bytes read must be of type bytes"),
                         (7, "the bytes read must be of type bytes")):
            with self.subTest(returned=type(bad).__name__):
                for fn in (yamlsub.read_via, yamlsub.load_read):
                    with self.assertRaises(yamlsub.YamlError) as ctx:
                        fn(lambda: bad, "x.yml")
                    self.assertEqual((ctx.exception.line, ctx.exception.reason), (0, "x.yml: " + why))
        with self.assertRaises(yamlsub.YamlError) as ctx:
            yamlsub.load_read(lambda: b"\xff", "x.yml")
        self.assertEqual(ctx.exception.reason, "x.yml: not valid UTF-8")
        with self.assertRaises(OSError):  # whatever the reader raises passes through
            yamlsub.read_via(lambda: (_ for _ in ()).throw(OSError("x")), "x.yml")
        # the same refusals through the register store, the schema gate and the index, in their own texts
        for bad, why in ((None, absent), (B(b"x: 1\n"), "the bytes read must be of type bytes")):
            with self.subTest(store=type(bad).__name__):
                with self.assertRaises(GateError) as ctx:
                    store.Store(self.r, "decision", cfg).load(lambda rel: bad)
                self.assertEqual(str(ctx.exception), "%s: %s" % (DEC, why))
                with self.assertRaises(GateError) as ctx:
                    index.render(self.r, cfg, read=lambda rel: bad)
                self.assertEqual(str(ctx.exception), "%s: %s" % (DEC, why))
                with self.assertRaises(GateError) as ctx:  # config.yml itself (a direct caller; doctor's is memoised bytes)
                    gate_schema.check(["--root", self.r], read=lambda rel: bad)
                self.assertEqual(str(ctx.exception), "%s: %s" % (CONFIG, why))
        real = self.reader_over_files([])
        res = gate_schema.check(["--root", self.r], read=lambda rel: B(real(rel)) if rel == DEC else real(rel))
        self.assertEqual([(ln.id, ln.reason) for ln in res.lines if ln.status == "FAIL"],
                         [("schema.decision.%s" % DEC, "%s: the bytes read must be of type bytes" % DEC)])

    def test_a2_record_bytes_that_are_not_utf8_keep_the_schema_text(self):  # H: the existing texts, by path and read
        self.records()
        put(os.path.join(self.r, DEC), b"schema: decision/1\nid: \xff\n")
        want = [("FAIL", "schema.decision." + DEC, "%s: not valid UTF-8" % DEC)]
        for read in (None, self.reader_over_files([])):
            got = [(ln.status, ln.id, ln.reason) for ln in gate_schema.check(["--root", self.r], read=read).lines
                   if ln.status == "FAIL"]
            self.assertEqual(got, want)
        lines = self.lines()
        self.assertIn("FAIL doctor.registers: schema.decision.%s" % DEC, lines)
        self.assertIn("FAIL doctor.indexes: %s: not valid UTF-8" % DEC, lines)
        self.assertIn("FAIL doctor.generated-tracked: not checked: doctor.indexes failed", lines)

    def test_a2_record_integers_of_4300_and_4301_digits_give_one_verdict(self):  # PC1
        seen = set()
        self.green()
        self.records()
        for n in (4300, 4301):
            with self.subTest(digits=n):
                put(os.path.join(self.r, DEC), ("schema: decision/1\nid: DEC-20261031-k3f9\nzz: " + "1" * n + "\n").encode())
                lines = self.lines()
                seen.add(tuple(ln for ln in lines if ln.startswith("FAIL")))
        self.assertEqual(seen, {("FAIL doctor.registers: schema.decision.%s" % DEC,
                                 "FAIL doctor.indexes: %s: integer too large (line 3)" % DEC,
                                 "FAIL doctor.generated-tracked: not checked: doctor.indexes failed")})

    def test_a2_record_name_holding_u_a7c0_gives_one_verdict_and_is_opened_once(self):  # PC1: Cn on 3.9, Lu on 3.13
        name = "DEC-20261031-k3fꟀ.yml"
        rel = ".strict-delivery/state/decisions/" + name
        self.green()
        write_record(self.r, rel, dec("DEC-20261031-k3f9"))
        with OpenSpy(self, name) as spy:
            code, out, err = self.run_doctor()
        self.assertEqual(self.by_path(spy), [])
        self.assertEqual(len(spy.fd_opens), 1, spy.fd_opens)
        shown = rel.replace("Ꟁ", "\\ua7c0")  # safe_text escapes it by the project's own table (print_table): both interpreters
        self.assertEqual([ln for ln in out.splitlines() if ln.startswith("FAIL")], [
            "FAIL doctor.indexes: %s: file name %s differs from the record id DEC-20261031-k3f9" % (
                shown, name.replace("Ꟁ", "\\ua7c0")),
            "FAIL doctor.generated-tracked: not checked: doctor.indexes failed"])
        self.assertIn("PASS doctor.registers", out.splitlines())  # the record is schema-valid; only its name differs
        self.assertEqual(code, 1)

    # ============================================================================================ part A3 (4d.4)
    def hooks_up(self):
        """Both hook shims installed, the managed blocks, and an architecture file with two headings."""
        self.green()
        self.shims()
        self.write(ARCH, "# Architecture\n\n## Part one\n\n## Part two\n")

    def hook_path(self, name):
        return os.path.join(self.r, ".git", "hooks", name)

    @staticmethod
    def hook_triples(res):
        return [(ln.status, ln.id, ln.reason) for ln in res.lines]

    def swap_after_lstat(self, path):
        """``(patch, fired)``: while the patch is entered, the first ``os.lstat`` of ``path`` answers as the regular file it
        is and then ``path`` becomes a FIFO (the file moved aside): the object swapped in after its check."""
        real, fired = os.lstat, []

        def lstat(p, *a, **kw):
            st = real(p, *a, **kw)
            if p == path and not fired:
                fired.append(1)
                os.rename(path, path + ".aside")
                os.mkfifo(path)
            return st
        return mock.patch.object(os, "lstat", lstat), fired

    def test_a3_each_hook_file_and_the_architecture_file_opened_once_per_run(self):  # R1, F-20261129-4hj9
        self.hooks_up()
        for variant in ("both shims", "foreign pre-commit"):
            if variant == "foreign pre-commit":  # `_has_header` reads pre-commit, finds no header, then pre-push
                put(self.hook_path("pre-commit"), b"#!/bin/sh\nexit 0\n")
                os.chmod(self.hook_path("pre-commit"), 0o755)
            for name in ("pre-commit", "pre-push", "architecture.md"):
                with self.subTest(variant=variant, file=name):
                    with OpenSpy(self, name) as spy:
                        code, out, err = self.run_doctor()
                    lines = out.splitlines()
                    self.assertIn("PASS doctor.githooks.pre-push", lines)
                    self.assertIn("PASS doctor.indexes", lines)
                    self.assertEqual(self.by_path(spy), [])  # nothing reads it by path any more
                    self.assertEqual(len(spy.fd_opens), 1, spy.fd_opens)

    def test_a3_status_of_a_hook_swapped_to_a_fifo_after_its_check_is_foreign_and_never_blocks(self):  # F-20261129-p7tw, FS5
        self.hooks_up()
        fw = githooks.framework_dir()
        path = self.hook_path("pre-push")
        want = [("PASS", "githooks.pre-commit", ""), ("FAIL", "githooks.pre-push", "foreign")]
        for fn in (githooks.status, githooks.status_result):
            with self.subTest(fn=fn.__name__):
                patch, fired = self.swap_after_lstat(path)
                self.alarmed()
                with patch:
                    res = fn(self.r, fw)
                self.assertEqual(fired, [1])  # the swap happened between the check and the read
                self.assertTrue(stat.S_ISFIFO(os.lstat(path).st_mode))
                self.assertEqual(self.hook_triples(res), want)
                os.unlink(path)  # back to the shim for the next round
                os.rename(path + ".aside", path)

    @staticmethod
    def refuse(path):
        raise OSError(errno.EACCES, "refused")

    def test_a3_the_hooks_reader_contract_and_exact_types(self):  # X1: every parameter of status and status_result
        class B(bytes):
            pass
        self.hooks_up()
        fw = githooks.framework_dir()
        shims = {n: githooks.shim(n, fw) for n in githooks.NAMES}
        asked = []

        def reader(path):
            asked.append(path)
            return shims[os.path.basename(path)]
        both = [("PASS", "githooks.pre-commit", ""), ("PASS", "githooks.pre-push", "")]
        for fn in (githooks.status, githooks.status_result):
            del asked[:]
            self.assertEqual(self.hook_triples(fn(self.r, fw, read=reader)), both)
            self.assertEqual(sorted(asked), sorted(self.hook_path(n) for n in githooks.NAMES))  # each hook once
            self.assertEqual(self.hook_triples(fn(self.r, fw, read=None)), both)
            for bad in (5, "x", b"x", object()):
                with self.subTest(fn=fn.__name__, read=type(bad).__name__), self.assertRaises(GateError) as ctx:
                    fn(self.r, fw, read=bad)
                self.assertEqual(str(ctx.exception), "the hook reader must be callable or None")
            for bad in (B(shims["pre-push"]), bytearray(shims["pre-push"]), "text", 7):
                with self.subTest(fn=fn.__name__, returned=type(bad).__name__), self.assertRaises(GateError) as ctx:
                    fn(self.r, fw, read=lambda p: bad)
                self.assertEqual(str(ctx.exception), "the hook bytes read must be of type bytes")
            with self.assertRaises(TypeError):  # the reader is keyword-only
                fn(self.r, fw, reader)
        self.assertEqual(self.hook_triples(githooks.status(self.r, fw, read=lambda p: None)),
                         [("FAIL", "githooks.pre-commit", "missing"), ("FAIL", "githooks.pre-push", "missing")])
        self.assertEqual(self.hook_triples(githooks.status(self.r, fw, read=self.refuse)),
                         [("FAIL", "githooks.pre-commit", "foreign"), ("FAIL", "githooks.pre-push", "foreign")])
        self.assertEqual(self.hook_triples(githooks.status(self.r, fw, read=lambda p: b"#!/bin/sh\nexit 0\n")),
                         [("FAIL", "githooks.pre-commit", "foreign"), ("FAIL", "githooks.pre-push", "foreign")])
        self.assertEqual(self.hook_triples(githooks.status(self.r, fw, read=lambda p: shims[os.path.basename(p)] + b"x\n")),
                         [("FAIL", "githooks.pre-commit", "stale"), ("FAIL", "githooks.pre-push", "stale")])

    def test_a3_the_architecture_file_is_read_through_the_reader_once(self):  # R1, X1: index.render's own reader contract
        class B(bytes):
            pass
        self.green()
        cfg = config.load(self.r)
        calls = []
        read = self.reader_over_files(calls)
        self.assertEqual(index.render(self.r, cfg, read=read), index.render(self.r, cfg))
        self.assertEqual(calls, [])  # an absent file is found absent by the lstat chain: the reader is not asked
        self.write(ARCH, "# Architecture\n\n## Part one\n")
        want = index.render(self.r, cfg)
        self.assertIn("- Part one", want[cfg["paths"]["index"]])
        self.assertEqual(index.render(self.r, cfg, read=read), want)
        self.assertEqual(calls, [ARCH])
        what = "%s: cannot be read as a UTF-8 regular file (%%s)" % ARCH
        for bad, why in ((None, "cannot read file (%s)" % os.strerror(errno.ENOENT)),
                         (B(b"# A\n"), "the bytes read must be of type bytes"), ("# A\n", "the bytes read must be of type bytes"),
                         (b"\xff", "not valid UTF-8")):
            with self.subTest(returned=type(bad).__name__), self.assertRaises(GateError) as ctx:
                index.render(self.r, cfg, read=lambda rel: bad if rel == ARCH else read(rel))
            self.assertEqual(str(ctx.exception), what % why)

        def boom(rel):
            raise yamlsub.YamlError(0, "%s: boom" % rel)
        with self.assertRaises(GateError) as ctx:  # the reader's own refusal: its reason, the file name once
            index.render(self.r, cfg, read=boom)
        self.assertTrue(str(ctx.exception).endswith("(boom)") or str(ctx.exception).endswith(": boom"), str(ctx.exception))

    def test_a3_reader_at_reads_below_a_base_once_and_refuses_what_is_not_a_path(self):  # R2, X1, H
        class S(str):
            pass
        base = os.path.join(self.r, ".git")
        put(os.path.join(base, "x.txt"), b"x\n")
        rd = doctor._Reader(self.r)
        a = rd.at(base, "x.txt")
        self.assertEqual(a, b"x\n")
        with mock.patch.object(os, "open", side_effect=AssertionError("opened")), \
                mock.patch.object(os, "lstat", side_effect=AssertionError("lstat")):
            self.assertIs(rd.at(base, "x.txt"), a)  # the second ask opens nothing
        self.assertIsNone(rd.at(self.r, "x.txt"))  # the same name below another base is another file
        put(os.path.join(self.r, "y.txt"), b"y\n")
        self.assertIs(rd.bytes("y.txt"), rd.at(self.r, "y.txt"))  # ``bytes(rel)`` is ``at(root, rel)``
        for bad in (S(base), os.fsencode(base), 5, None):
            with self.subTest(base=type(bad).__name__), self.assertRaises(GateError) as ctx:
                rd.at(bad, "x.txt")
            self.assertEqual(str(ctx.exception), "the base to read from must be a str")
        for bad in (S("x.txt"), b"x.txt", 5, None):
            with self.subTest(rel=type(bad).__name__), self.assertRaises(GateError) as ctx:
                rd.at(base, bad)
            self.assertEqual(str(ctx.exception), "the path to read must be a str")
        for bad in ("", "a//b", "../x", "./x", "a/../b", "x\x00y"):
            with self.subTest(rel=bad), self.assertRaises(GateError):
                rd.at(base, bad)
        link = os.path.join(base, "l.txt")
        os.symlink(os.path.join(self.tmp, "nowhere"), link)
        with self.assertRaises(doctor._Unreadable) as ctx:  # a symlink below the base is refused as below the root
            rd.at(base, "l.txt")
        self.assertEqual(str(ctx.exception), "is a symlink")

    def test_z4da_the_reader_takes_only_the_root_or_the_common_dir_as_a_base(self):  # H: nothing outside is read (F-20261212-z4da)
        put(os.path.join(self.tmp, "outside.txt"), b"o\n")
        put(os.path.join(self.r, "x.txt"), b"x\n")
        put(os.path.join(self.r, ".git", "y.txt"), b"y\n")
        rd = doctor._Reader(self.r)
        want = "%s: not the root or the git common directory of the root"
        self.assertEqual(rd.at(os.path.join(self.r, ".git"), "y.txt"), b"y\n")  # the common directory (``.git`` here), asked of git
        with mock.patch.object(os, "open", side_effect=AssertionError("opened")), \
                mock.patch.object(doctor, "_common_dir", side_effect=AssertionError("git asked again")):  # once per reader
            for base, rel in (("/etc", "hosts"), (self.tmp, "outside.txt"), (os.path.dirname(self.r), "outside.txt"),
                              ("relative", "x.txt"), (".", "x.txt"), ("", "x.txt"), (self.r + "/.", "x.txt"),
                              (self.r + os.sep, "x.txt"), (os.path.join(self.r, "sub", ".."), "x.txt"),
                              (os.path.join(self.r, ".git", "hooks"), "x.txt")):
                with self.subTest(base=base), self.assertRaises(GateError) as ctx:
                    rd.at(base, rel)
                self.assertEqual(str(ctx.exception), want % base)
        self.assertEqual(rd.at(self.r, "x.txt"), b"x\n")  # the root
        spelled = doctor._Reader(self.r + "/.")  # a root as its caller spells it: its ``os.path.abspath`` spelling is the root too
        self.assertEqual(spelled.at(os.path.abspath(self.r), "x.txt"), b"x\n")
        self.assertEqual(spelled.at(self.r + "/.", "x.txt"), b"x\n")
        self.assertEqual(spelled.at(os.path.join(self.r, ".git"), "y.txt"), b"y\n")

    def test_a3_the_hooks_reader_refuses_a_directory_that_is_neither_below_the_root_nor_the_common_dir(self):  # H: outside
        self.hooks_up()
        outside = os.path.join(self.tmp, "outside-hooks")  # inside this test's own mkdtemp sandbox
        os.mkdir(outside)
        put(os.path.join(outside, "pre-commit"), githooks.shim("pre-commit", githooks.framework_dir()))
        read = doctor._hook_read(doctor._Reader(self.r), self.r)
        with OpenSpy(self, "pre-commit") as spy:
            with self.assertRaises(OSError) as ctx:
                read(os.path.join(outside, "pre-commit"))
        self.assertEqual((spy.fd_opens, spy.path_opens), ([], []))  # nothing outside is ever opened
        self.assertEqual((ctx.exception.errno, ctx.exception.strerror), (errno.EACCES, "not a hooks directory of the repository"))
        self.assertEqual(read(self.hook_path("pre-commit")), githooks.shim("pre-commit", githooks.framework_dir()))
        self.assertIsNone(read(self.hook_path("post-commit")))  # an absent file below a hooks directory of the repository

    def test_a3_hook_bytes_that_are_not_utf8_keep_the_verdicts_by_bytes(self):  # H, FS5 S9
        self.hooks_up()
        fw = githooks.framework_dir()
        head = b"#!/bin/sh\n" + githooks.HEADER.encode("utf-8") + b"\n"
        for name, data, want in (
                ("own header, other bytes", head + b"\xff\xfe\n", "stale"),
                ("non-UTF-8 first line", b"#!\xff\n" + githooks.HEADER.encode("utf-8") + b"\nx\n", "stale"),
                ("no header", b"#!/bin/sh\n\xff\xfe\n", "foreign")):
            with self.subTest(case=name):
                put(self.hook_path("pre-commit"), data)
                os.chmod(self.hook_path("pre-commit"), 0o755)
                self.assertEqual(self.hook_triples(githooks.status(self.r, fw))[0], ("FAIL", "githooks.pre-commit", want))
                lines = self.lines()
                self.assertIn("FAIL doctor.githooks.pre-commit: %s" % want, lines)
                self.assertIn("PASS doctor.githooks.pre-push", lines)
                self.assertIn("PASS doctor.extras: git hooks: installed; CI: not installed", lines)

    def test_a3_architecture_headings_of_4300_and_4301_digits_give_one_verdict(self):  # PC1
        seen = set()
        self.green()
        for n in (4300, 4301):
            with self.subTest(digits=n):
                self.write(ARCH, "# Architecture\n\n## " + "1" * n + "\n")
                lines = self.lines()
                self.assertIn("PASS doctor.indexes", lines)
                seen.add(tuple(ln for ln in lines if ln.startswith("FAIL")))
        self.assertEqual(len(seen), 1)

    def test_a3_a_hooks_path_holding_u_a7c0_gives_one_verdict(self):  # PC1: Cn on 3.9, Lu on 3.13
        self.hooks_up()
        name = "hooks-Ꟁ"
        os.rename(os.path.join(self.r, ".git", "hooks"), os.path.join(self.r, name))
        git(self.r, "config", "core.hooksPath", name)
        code, out, err = self.run_doctor()
        self.assertEqual([ln for ln in out.splitlines() if "githooks" in ln], [
            "PASS doctor.githooks.pre-commit", "PASS doctor.githooks.pre-push",
            "FAIL doctor.githooks.hooks-path: core.hooksPath is set (hooks-\\ua7c0); unset it to install the hooks"])
        self.assertEqual(code, 1)

    # ============================================================================================ part C1 (4d.4)
    PS = ".strict-delivery/state/plans"
    HANDOFF = b"---\nschema: handoff/1\nplan: p\nblock: 2a\n---\nbody\n"
    OUTSIDE_HANDOFF = b"---\nschema: handoff/1\nplan: p\nblock: 2a\nnot_a_key: [\n---\n"  # a handoff that does not load

    def handoff_at(self, name="p", data=None):
        path = os.path.join(self.r, self.PS, name, "handoff.md")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        put(path, self.HANDOFF if data is None else data)
        return path

    def rel_handoff(self, name="p"):
        return "%s/%s/handoff.md" % (self.PS, name)

    def indexes_line(self, out):
        found = [ln for ln in out.splitlines() if ln.split(":")[0].endswith(" doctor.indexes")]
        self.assertEqual(len(found), 1, found)
        return found[0]

    def swap_at_the_index_lstat(self, path, swap):
        """``(patch, fired)``: the first ``os.lstat`` of ``path`` made by ``decisions._regular_file_text`` (the index's own
        check of the handoff) answers as the regular file it is and then ``swap()`` replaces the object: swapped after the
        check, before the read. Other lstats of the path (the schema walk, the lister) are not touched."""
        real, fired = os.lstat, []

        def lstat(p, *a, **kw):
            st = real(p, *a, **kw)
            if p == path and not fired and sys._getframe(1).f_code.co_name == "_regular_file_text":
                fired.append(1)
                swap()
            return st
        return mock.patch.object(os, "lstat", lstat), fired

    def swappers(self, path):
        """``{name: (swap function, restore function, the reason the descriptor walk gives)}`` for the handoff at ``path``;
        the outside objects lie in this test's own sandbox."""
        out_dir = os.path.join(self.tmp, "outside-dir")
        os.makedirs(out_dir, exist_ok=True)
        put(os.path.join(out_dir, "handoff.md"), self.OUTSIDE_HANDOFF)
        out_file = os.path.join(self.tmp, "outside-handoff.md")
        put(out_file, self.OUTSIDE_HANDOFF)
        in_file = os.path.join(self.r, "inside-handoff.md")  # inside the repository root (self.r), unlike out_file
        put(in_file, self.HANDOFF)
        folder = os.path.dirname(path)

        def aside(p):
            os.rename(p, p + ".aside")

        def back(p):
            clear(p)
            os.rename(p + ".aside", p)
        return {
            "symlink to an outside file": (lambda: (aside(path), os.symlink(out_file, path)), lambda: back(path), "is a symlink"),
            "symlink to an inside file": (lambda: (aside(path), os.symlink(in_file, path)), lambda: back(path), "is a symlink"),
            "fifo": (lambda: (aside(path), os.mkfifo(path)), lambda: back(path), "is not a regular file"),
            "directory": (lambda: (aside(path), os.mkdir(path)), lambda: back(path), "is not a regular file"),
            "plan folder to a symlink to an outside directory":
                (lambda: (aside(folder), os.symlink(out_dir, folder)), lambda: back(folder), "parent %s/p is a symlink" % self.PS),
            "plan folder to a file":
                (lambda: (aside(folder), put(folder, b"x\n")), lambda: back(folder), "parent %s/p is not a directory" % self.PS),
        }

    def test_c1_the_handoff_at_the_check_keeps_the_verdicts(self):  # D1 C: the lstat chain's verdicts are unchanged
        self.green()
        p = self.handoff_at()
        outside = os.path.join(self.tmp, "outside-handoff.md")  # self.tmp holds the repository (self.r) and lies above it
        put(outside, self.HANDOFF)
        inside = os.path.join(self.r, "inside-handoff.md")  # a file inside the repository root
        put(inside, self.HANDOFF)
        refused = "FAIL doctor.indexes: %s: cannot be read as a UTF-8 regular file (%%s)" % self.rel_handoff()
        for name, make, want in (
                ("regular", lambda: put(p, self.HANDOFF), "PASS doctor.indexes"),
                ("absent", lambda: None, "PASS doctor.indexes"),
                ("symlink to a file outside the repository", lambda: os.symlink(outside, p), refused % "not a regular file"),
                ("symlink to a file inside the repository", lambda: os.symlink(inside, p), refused % "not a regular file"),
                ("directory", lambda: os.mkdir(p), refused % "not a regular file"),
                ("fifo", lambda: os.mkfifo(p), refused % "not a regular file"),
                ("non-UTF-8 bytes", lambda: put(p, b"---\nblock: \xff\n---\n"), refused % "not valid UTF-8")):
            if os.path.lexists(p):
                clear(p)
            make()
            with self.subTest(state=name):
                self.alarmed()
                code, out, err = self.run_doctor()
                self.assertEqual(self.indexes_line(out), want)
                self.assertEqual(err, "")

    def test_c1_each_handoff_opened_once_per_run(self):  # D3, R1, F-20261128-76jn: the registers' read and the index's are one
        self.green()
        self.handoff_at("p")
        self.handoff_at("q")
        with OpenSpy(self, "handoff.md") as spy:
            code, out, err = self.run_doctor()
        self.assertEqual(self.indexes_line(out), "PASS doctor.indexes")
        self.assertEqual(self.by_path(spy), [])  # nothing reads a handoff by path any more
        self.assertEqual(len(spy.fd_opens), 2, spy.fd_opens)  # one per plan folder

    def test_c1_a_handoff_swapped_after_the_index_check_is_refused_with_the_walks_reason(self):  # D1 W, D2, F-20261128-76jn
        # (the schema check of doctor.registers does not read handoffs: the index's read is the first ask of the run's reader)
        self.green()
        path = self.handoff_at()
        for name in self.swappers(path):
            with self.subTest(swapped_to=name):
                swap, restore, why = self.swappers(path)[name]
                patch, fired = self.swap_at_the_index_lstat(path, swap)
                self.alarmed()
                try:
                    with patch, OpenSpy(self, "handoff.md") as spy:
                        code, out, err = self.run_doctor()
                finally:
                    if fired:
                        restore()
                self.assertEqual(fired, [1])
                self.assertEqual(self.indexes_line(out), "FAIL doctor.indexes: %s: cannot be read as a UTF-8 regular file (%s)"
                                 % (self.rel_handoff(), why))
                self.assertIn("FAIL doctor.generated-tracked: not checked: doctor.indexes failed", out.splitlines())
                self.assertEqual((spy.fd_opens, spy.path_opens), ([], []))  # refused before any open, inside or outside
                self.assertEqual((code, err), (1, ""))

    def test_c1_a_handoff_swapped_to_absent_after_the_check_is_refused_on_the_index(self):  # D1 W: fail closed, not "none"
        self.green()
        path = self.handoff_at()
        patch, fired = self.swap_at_the_index_lstat(path, lambda: os.rename(path, path + ".aside"))
        with patch:
            code, out, err = self.run_doctor()
        self.assertEqual(fired, [1])
        self.assertEqual(self.indexes_line(out), "FAIL doctor.indexes: %s: cannot be read as a UTF-8 regular file "
                         "(cannot read file (No such file or directory))" % self.rel_handoff())

    def test_c1_the_handoff_read_of_render_takes_exact_bytes_from_the_reader_once(self):  # X1, R1: index.render's reader contract
        class B(bytes):
            pass
        self.green()
        self.handoff_at()
        cfg = config.load(self.r)
        calls = []
        read = self.reader_over_files(calls)
        want = index.render(self.r, cfg)
        self.assertEqual(index.render(self.r, cfg, read=read), want)
        self.assertEqual(calls, [self.rel_handoff()])  # asked once, after the lstat chain
        what = "%s: cannot be read as a UTF-8 regular file (%%s)" % self.rel_handoff()
        for bad, why in ((None, "cannot read file (%s)" % os.strerror(errno.ENOENT)),
                         (B(self.HANDOFF), "the bytes read must be of type bytes"),
                         (self.HANDOFF.decode(), "the bytes read must be of type bytes"),
                         (b"\xff", "not valid UTF-8")):
            with self.subTest(returned=type(bad).__name__), self.assertRaises(GateError) as ctx:
                index.render(self.r, cfg, read=lambda rel: bad if rel == self.rel_handoff() else read(rel))
            self.assertEqual(str(ctx.exception), what % why)

        def boom(rel):
            raise yamlsub.YamlError(0, "%s: boom" % rel)
        with self.assertRaises(GateError) as ctx:  # the reader's own refusal: its reason, the file name once
            index.render(self.r, cfg, read=boom)
        self.assertEqual(str(ctx.exception), what % "boom")
        self.assertEqual(index.render(self.r, cfg), want)  # no reader: read by path, as ever

    def test_c1_handoff_blocks_of_4300_and_4301_digits_give_one_verdict(self):  # PC1
        self.green()
        for quoted in (False, True):
            seen = set()
            for n in (4300, 4301):
                block = ('"%s"' if quoted else "%s") % ("1" * n)
                self.handoff_at(data=("---\nschema: handoff/1\nplan: p\nblock: %s\n---\n" % block).encode())
                with self.subTest(digits=n, quoted=quoted):
                    code, out, err = self.run_doctor()
                    seen.add(self.indexes_line(out))
            self.assertEqual(len(seen), 1, seen)
            self.assertEqual(seen.pop().startswith("PASS"), quoted)

    def test_c1_a_plan_folder_holding_u_a7c0_gives_one_verdict(self):  # PC1: Cn on 3.9, Lu on 3.13
        self.green()
        path = self.handoff_at("pꟀ")
        os.unlink(path)
        os.mkdir(path)
        code, out, err = self.run_doctor()
        self.assertEqual(self.indexes_line(out), "FAIL doctor.indexes: %s/p\\ua7c0/handoff.md: cannot be read as a UTF-8 "
                         "regular file (not a regular file)" % self.PS)
        os.rmdir(path)
        put(path, self.HANDOFF)
        with OpenSpy(self, "handoff.md") as spy:
            code, out, err = self.run_doctor()
        self.assertEqual(self.indexes_line(out), "PASS doctor.indexes")
        self.assertEqual((self.by_path(spy), len(spy.fd_opens)), ([], 1))

    def test_c1_a_plan_folder_name_of_invalid_utf8_bytes_gives_one_verdict(self):  # H: non-UTF-8 names (F-20261212-ayuf)
        self.green()
        folder = os.fsencode(os.path.join(self.r, self.PS)) + b"/p\xff"
        try:
            os.makedirs(folder)
        except OSError as e:
            if e.errno not in (errno.EILSEQ, errno.EINVAL):
                raise
            self.skipTest("this filesystem refuses a name of invalid UTF-8 bytes (%s)" % e.strerror)
        put(folder + b"/handoff.md", self.HANDOFF)
        self.alarmed()
        code, out, err = self.run_doctor()
        # the folder name is only a dict key of the index (a regular, valid handoff.md inside): the verdicts at 034e709 stand
        # (c50.md rows D1 and H), the repository is otherwise green: the one line is exactly PASS, the exit code 0, no stderr
        self.assertEqual(self.indexes_line(out), "PASS doctor.indexes")
        self.assertEqual((code, err), (0, ""))

    # ------------------------------------------------------------- F-20261129-ck53: doctor.context rows with no test
    CTX_BAD_PATH = ("FAIL doctor.input: .strict-delivery/config.yml: paths.context: "
                    "must be a non-empty normalised repo-relative path of printable characters")

    def context_run(self, value):
        self.set_cfg(paths={"context": value})
        self.alarmed()
        return self.run_doctor()

    def test_ck53_h5_context_equal_to_the_config_file_is_refused_on_the_context_line(self):  # H5 equal: fail closed
        code, out, err = self.context_run(CONFIG)
        lines = out.splitlines()
        self.assertEqual((code, err), (1, ""))
        self.assertEqual(lines[:2], ["PASS doctor.python", "PASS doctor.input"])
        self.assertTrue(lines[2].startswith("FAIL doctor.context: .strict-delivery/config.yml: schema: expected context/1, "
                                            "got config/2"), lines[2])

    def test_ck53_h5_context_containing_the_config_file_is_refused_on_the_context_line(self):  # H5 nested: a directory
        code, out, err = self.context_run(".strict-delivery")
        self.assertEqual((code, err), (1, ""))
        self.assertEqual(out.splitlines()[:3], ["PASS doctor.python", "PASS doctor.input",
                                                "FAIL doctor.context: .strict-delivery: is not a regular file"])

    def test_ck53_h7_context_outside_the_root_is_refused_and_nothing_outside_is_read(self):  # H7
        put(os.path.join(self.tmp, "outside.yml"), CONTEXT_OK)  # beside the repository root, valid as a context file
        for value, name in (("../outside.yml", "outside.yml"), ("/etc/hosts", "hosts")):
            with self.subTest(value=value), OpenSpy(self, name) as spy:
                code, out, err = self.context_run(value)
                self.assertEqual((code, err, out.splitlines()), (1, "", ["PASS doctor.python", self.CTX_BAD_PATH]))
                self.assertEqual((spy.fd_opens, spy.path_opens), ([], []))

    def test_ck53_context_path_not_normalised_is_refused(self):  # H5/H7 (IN4): the configured path must be normalised
        for value in ("a//b.yml", "./ctx.yml", ".strict-delivery/../x.yml"):
            with self.subTest(value=value):
                code, out, err = self.context_run(value)
                self.assertEqual((code, err, out.splitlines()), (1, "", ["PASS doctor.python", self.CTX_BAD_PATH]))

    # PC1 (stream-common :6; final review side B, B4): "whatever ``read`` raises passes through" for a BaseExceptionGroup,
    # which is new in 3.11 and absent on 3.9. One test per reader entry point the batch adds; each calls the public entry.
    EG_SKIP = "BaseExceptionGroup is new in 3.11"

    @staticmethod
    def eg_reader():
        """``(exc, read)``: ``read`` takes any arguments and raises ``exc``, a ``BaseExceptionGroup`` of a ``KeyboardInterrupt``."""
        exc = builtins.BaseExceptionGroup("g", [KeyboardInterrupt()])

        def read(*args):
            raise exc
        return exc, read

    @unittest.skipUnless(hasattr(builtins, "BaseExceptionGroup"), EG_SKIP)
    def test_pc1_config_load_read_gives_back_the_exception_group_of_its_reader(self):
        exc, read = self.eg_reader()
        with self.assertRaises(builtins.BaseExceptionGroup) as cm:
            config.load_read(self.r, read)
        self.assertIs(cm.exception, exc)

    @unittest.skipUnless(hasattr(builtins, "BaseExceptionGroup"), EG_SKIP)
    def test_pc1_yamlsub_read_via_gives_back_the_exception_group_of_its_reader(self):
        exc, read = self.eg_reader()
        with self.assertRaises(builtins.BaseExceptionGroup) as cm:
            yamlsub.read_via(read, "x.yml")
        self.assertIs(cm.exception, exc)

    @unittest.skipUnless(hasattr(builtins, "BaseExceptionGroup"), EG_SKIP)
    def test_pc1_yamlsub_load_read_gives_back_the_exception_group_of_its_reader(self):
        exc, read = self.eg_reader()
        with self.assertRaises(builtins.BaseExceptionGroup) as cm:
            yamlsub.load_read(read, "x.yml")
        self.assertIs(cm.exception, exc)

    @unittest.skipUnless(hasattr(builtins, "BaseExceptionGroup"), EG_SKIP)
    def test_pc1_gate_schema_check_gives_back_the_exception_group_of_its_reader(self):
        exc, read = self.eg_reader()
        with self.assertRaises(builtins.BaseExceptionGroup) as cm:
            gate_schema.check(["--root", self.r], read=read)
        self.assertIs(cm.exception, exc)

    @unittest.skipUnless(hasattr(builtins, "BaseExceptionGroup"), EG_SKIP)
    def test_pc1_index_render_gives_back_the_exception_group_of_its_reader(self):
        self.records()
        cfg = config.load(self.r)
        exc, read = self.eg_reader()
        with self.assertRaises(builtins.BaseExceptionGroup) as cm:
            index.render(self.r, cfg, read=read)
        self.assertIs(cm.exception, exc)

    @unittest.skipUnless(hasattr(builtins, "BaseExceptionGroup"), EG_SKIP)
    def test_pc1_store_load_gives_back_the_exception_group_of_its_reader(self):
        self.records()
        cfg = config.load(self.r)
        exc, read = self.eg_reader()
        with self.assertRaises(builtins.BaseExceptionGroup) as cm:
            store.Store(self.r, "decision", cfg).load(read)
        self.assertIs(cm.exception, exc)

    @unittest.skipUnless(hasattr(builtins, "BaseExceptionGroup"), EG_SKIP)
    def test_pc1_githooks_status_gives_back_the_exception_group_of_its_reader(self):
        self.hooks_up()
        exc, read = self.eg_reader()
        with self.assertRaises(builtins.BaseExceptionGroup) as cm:
            githooks.status(self.r, githooks.framework_dir(), read=read)
        self.assertIs(cm.exception, exc)

    @unittest.skipUnless(hasattr(builtins, "BaseExceptionGroup"), EG_SKIP)
    def test_pc1_githooks_status_result_gives_back_the_exception_group_of_its_reader(self):
        self.hooks_up()
        exc, read = self.eg_reader()
        with self.assertRaises(builtins.BaseExceptionGroup) as cm:
            githooks.status_result(self.r, githooks.framework_dir(), read=read)
        self.assertIs(cm.exception, exc)


if __name__ == "__main__":
    unittest.main()
