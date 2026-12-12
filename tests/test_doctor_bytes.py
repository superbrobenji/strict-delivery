"""Task 4d.4 parts A1 and A2: doctor judges ``config.yml``, the plugin manifest, the context file and the register records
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
import unittest
from unittest import mock

from gates import gate_schema
from gates.lib import config, plugin, store, yamlsub
from gates.lib.result import GateError
from gates.tools import doctor, index
from tests.doctor_base import Base, put
from tests.helpers import make_repo, minimal_config, write_record
from tests.test_index import dec, fnd

CONFIG = ".strict-delivery/config.yml"
PLUGIN = ".claude-plugin/plugin.json"
CONTEXT = ".strict-delivery/context.yml"
DEC = ".strict-delivery/state/decisions/DEC-20261031-k3f9.yml"
FND = ".strict-delivery/state/findings/F-20261031-k3f9.yml"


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


if __name__ == "__main__":
    unittest.main()
