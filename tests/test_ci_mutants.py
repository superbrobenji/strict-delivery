"""Tests of Task CI3 (input-domain table task-CI3-domain.md: rows T1-T14 and K1-K3; T15 is the PR's own CI run).

Every test calls ``tests.ci_mutants.main`` (or runs ``python -m tests.ci_mutants``) on a fixture git repository built
under a temporary directory: a base commit on ``main`` and a head commit on ``feature`` that adds, changes or removes
mutant tables. The test runs the runner would start are replaced by a recorded fake (``Fake``) except in
``RealRunTest``, which runs the real ``unittest`` of this interpreter on a tiny fixture. Expected values are written by
hand from the table; T6 is a generated cross product (stream-common "Pair matrix" rule)."""
import ast
import base64
import builtins
import collections
import contextlib
import errno
import hashlib
import io
import itertools
import os
import pathlib
import random
import re
import socket
import stat
import subprocess
import sys
import threading
import tokenize
import types
import unittest
import zlib
from unittest import mock

from tests import ci_mutants
from tests import ci_proofs
from tests import test_self_adoption as sa
from tests.helpers import GitIsolatedTestCase, commit_all, git, make_repo

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PY39 = "/fake/python3.9"
PY313 = "/fake/python3.13"
PYTHONS = ["--python", "3.9=" + PY39, "--python", "3.13=" + PY313]
TABLE = ".strict-delivery/mutants/CI9.py"
PASS = (0, "..\n----------------------------------------------------------------------\nRan 3 tests in 0.1s\n\nOK\n", False)
FAIL = (1, "F..\n----------------------------------------------------------------------\nRan 3 tests in 0.1s\n\n"
           "FAILED (failures=1)\n", False)
HANG = (-9, "", True)
LINE = re.compile(r"^([A-Za-z0-9][A-Za-z0-9._-]*): (KILLED|SURVIVED|SPLIT|NOT_APPLIED|TIMEOUT|ERROR|NOT_RUN)(.*)$", re.M)  # (edited on purpose, CI30.4b part 1: NOT_RUN is a verdict)

class UnsafeEntry(AssertionError):
    """An entry of a real directory that a repository reader refuses (F-20261215-f9pa): the test fails and the message names it."""


def _entry_parts(rel):
    """The components of the repository path ``rel`` ("/" between them, below the root). UnsafeEntry for an empty, "." or ".."
    component and for a name that is not valid UTF-8 (a name of bytes that do not decode: ``os.listdir`` hands it back with a
    lone surrogate in it)."""
    parts = rel.split("/")
    for part in parts:
        if part in ("", ".", ".."):
            raise UnsafeEntry("%s: the path has an empty, '.' or '..' component" % ascii(rel))
        try:
            part.encode("utf-8")
        except UnicodeEncodeError:
            raise UnsafeEntry("%s: the name %s is not valid UTF-8" % (ascii(rel), ascii(part)))
    return parts


def _kind(mode):
    return ("a symbolic link" if stat.S_ISLNK(mode) else "a directory" if stat.S_ISDIR(mode)
            else "a special file (a FIFO, socket or device)")


def _real_directory(root, rel):
    """The path of ``root``/``rel`` once every component of ``rel`` is known (``os.lstat``, nothing followed) to be a real
    directory: a symbolic link, to a directory or not, is refused naming it (UnsafeEntry). A component that is another kind of
    file is a NotADirectoryError, an absent one a FileNotFoundError (what the plain path gave). ``root`` itself is not checked."""
    path, walked = root, []
    for part in _entry_parts(rel):
        path = os.path.join(path, part)
        walked.append(part)
        mode = os.lstat(path).st_mode
        if stat.S_ISLNK(mode):
            raise UnsafeEntry("%s: %s is a symbolic link" % (ascii(rel), ascii("/".join(walked))))
        if not stat.S_ISDIR(mode):
            raise NotADirectoryError(errno.ENOTDIR, os.strerror(errno.ENOTDIR), path)
    return path


def repo_text(rel, root=REPO):
    """The text (UTF-8) of the regular file ``rel`` below ``root`` (the repository), read by a test of the real tree
    (F-20261215-f9pa). Nothing is followed and nothing blocks: every parent component below ``root`` is a real directory, the
    last one is looked at with ``os.lstat`` and must be a regular file (a symbolic link to a file, to a directory or broken, a
    FIFO, a socket or a device is UnsafeEntry naming ``rel``), and is opened with O_NOFOLLOW and O_NONBLOCK and checked again
    on the opened file. A name that is not valid UTF-8 and content that is not valid UTF-8 are UnsafeEntry too."""
    parts = _entry_parts(rel)
    path = os.path.join(_real_directory(root, "/".join(parts[:-1])) if len(parts) > 1 else root, parts[-1])
    mode = os.lstat(path).st_mode
    if not stat.S_ISREG(mode):
        raise UnsafeEntry("%s: %s, not a regular file" % (ascii(rel), _kind(mode)))
    fd = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0))
    with os.fdopen(fd, "rb") as fh:
        if not stat.S_ISREG(os.fstat(fh.fileno()).st_mode):
            raise UnsafeEntry("%s: not a regular file when opened (swapped after the check)" % ascii(rel))
        data = fh.read()
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        raise UnsafeEntry("%s: the content is not valid UTF-8" % ascii(rel))


def repo_texts(rel_dir, root=REPO, recursive=False, suffix=""):
    """[(rel, text)] of the regular files whose name ends with ``suffix`` in the directory ``rel_dir`` below ``root`` (and below
    its directories when ``recursive``), in the order of a sorted walk; read by a test of the real tree (F-20261215-f9pa). The
    directory and every parent component below ``root`` is a real directory, and every entry of every scanned directory
    is looked at with ``os.lstat`` whatever its name: a symbolic link (to a file, to a directory or broken), a FIFO, a socket, a
    device and a name that is not valid UTF-8 are UnsafeEntry naming the entry; a real directory is entered only when
    ``recursive``; a file is read by ``repo_text``."""
    found = []

    def scan(rel, path):
        for name in sorted(os.listdir(path)):
            child = rel + "/" + name
            _entry_parts(child)
            mode = os.lstat(os.path.join(path, name)).st_mode
            if stat.S_ISDIR(mode):
                if recursive:
                    scan(child, os.path.join(path, name))
            elif not stat.S_ISREG(mode):
                raise UnsafeEntry("%s: %s, not a regular file or directory" % (ascii(child), _kind(mode)))
            elif name.endswith(suffix):
                found.append((child, repo_text(child, root)))
    scan(rel_dir, _real_directory(root, rel_dir))
    return found


class RepoReaderTest(GitIsolatedTestCase):
    """F-20261215-f9pa, rows A3a-A3g: the reader that the tests of the real tree call (``repo_text``, ``repo_texts``), run on a
    sandbox root made in the test's own mkdtemp directory (no repository is made, so no git is run). Every refusal is an
    UnsafeEntry whose message names the entry."""

    def setUp(self):
        super().setUp()
        self.root = os.path.join(self.tmp, "reader")
        os.mkdir(self.root)

    def put(self, rel, data=b"x\n"):
        path = os.path.join(self.root, *rel.split("/"))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as fh:
            fh.write(data)

    def link(self, rel, target):  # a symbolic link ``rel`` whose text is ``target``
        path = os.path.join(self.root, *rel.split("/"))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        os.symlink(target, path)

    def refused(self, label, name, call, *args, **kw):
        with self.subTest(label):
            with self.assertRaises(UnsafeEntry) as caught:
                call(*args, root=self.root, **kw)
            self.assertIn(name, str(caught.exception), label)  # the message names the entry

    def test_a_regular_file_is_read(self):  # A3a
        self.put("reg/ok.txt", b"ok\n")
        self.put("reg/top.py", b"t\n")
        self.put("reg/sub/in.py", b"i\n")
        self.put("reg/sub/deeper/z.txt", b"z\n")
        self.assertEqual(repo_text("reg/ok.txt", self.root), "ok\n")
        self.assertEqual(repo_texts("reg", self.root), [("reg/ok.txt", "ok\n"), ("reg/top.py", "t\n")])  # a directory is entered only when recursive
        self.assertEqual(repo_texts("reg", self.root, recursive=True), [
            ("reg/ok.txt", "ok\n"), ("reg/sub/deeper/z.txt", "z\n"), ("reg/sub/in.py", "i\n"), ("reg/top.py", "t\n")])
        self.assertEqual(repo_texts("reg", self.root, suffix=".py"), [("reg/top.py", "t\n")])
        self.assertEqual(repo_texts("reg", self.root, recursive=True, suffix=".py"), [("reg/sub/in.py", "i\n"), ("reg/top.py", "t\n")])
        os.symlink(self.root, os.path.join(self.tmp, "rootlink"))  # the root itself may be reached through a link (a /tmp that is one)
        self.assertEqual(repo_text("reg/ok.txt", os.path.join(self.tmp, "rootlink")), "ok\n")

    def test_a_symbolic_link_is_refused_to_a_file_to_a_directory_and_broken(self):  # A3b, A3c, A3d
        self.put("flink/real.txt")
        self.link("flink/link.txt", "real.txt")
        self.put("dlink/real/in.txt")
        self.link("dlink/linkdir", "real")
        self.link("broken/gone", "nowhere.txt")
        for label, rel, name in (("file", "flink", "flink/link.txt"), ("directory", "dlink", "dlink/linkdir"),
                                 ("broken", "broken", "broken/gone")):
            self.refused(label + " listed", name, repo_texts, rel)
            self.refused(label + " listed with a suffix that does not match its name", name, repo_texts, rel, suffix=".py")
            self.refused(label + " listed recursively", name, repo_texts, rel, recursive=True)
            self.refused(label + " read", name, repo_text, name)
        self.refused("a file below a link to a directory", "dlink/linkdir", repo_text, "dlink/linkdir/in.txt")

    def test_a_fifo_is_refused_without_opening_it(self):  # A3e
        os.makedirs(os.path.join(self.root, "pipes"))
        os.mkfifo(os.path.join(self.root, "pipes", "fifo"))
        with mock.patch.object(os, "open", wraps=os.open) as seam:
            self.refused("listed", "pipes/fifo", repo_texts, "pipes")
            self.refused("read", "pipes/fifo", repo_text, "pipes/fifo")
        self.assertEqual(seam.call_args_list, [])  # a blocking open of a FIFO is never tried
        with self.subTest("a socket"):  # the same branch: neither a regular file nor a directory
            os.makedirs(os.path.join(self.root, "socks"))
            sock = socket.socket(socket.AF_UNIX)
            try:
                try:
                    sock.bind(os.path.join(self.root, "socks", "s"))
                except OSError as err:
                    self.skipTest("this system refuses the socket file here (%s)" % err)
                self.refused("listed", "socks/s", repo_texts, "socks")
                self.refused("read", "socks/s", repo_text, "socks/s")
            finally:
                sock.close()

    def test_a_scanned_directory_or_a_parent_that_is_a_link_is_refused(self):  # A3f
        self.put("real/sub/f.txt")
        self.link("linkroot", "real")
        self.link("real/lsub", "sub")
        self.assertEqual(repo_texts("real/sub", self.root), [("real/sub/f.txt", "x\n")])  # the control: the same files by their own path
        self.refused("the directory is a link", "linkroot", repo_texts, "linkroot")
        self.refused("a parent of the directory is a link", "linkroot", repo_texts, "linkroot/sub")
        self.refused("a parent of the file is a link", "linkroot", repo_text, "linkroot/sub/f.txt")
        self.refused("the directory is a link below the first component", "real/lsub", repo_texts, "real/lsub")
        self.refused("a parent of the file is a link below the first component", "real/lsub", repo_text, "real/lsub/f.txt")

    def test_a_name_that_is_not_utf8_is_refused(self):  # A3g
        with self.subTest("a name of bytes"):
            folder = os.path.join(os.fsencode(self.root), b"bytes")
            os.mkdir(folder)
            try:
                with open(os.path.join(folder, b"bad\xff.txt"), "wb") as fh:
                    fh.write(b"x\n")
            except OSError as err:
                self.skipTest("this file system refuses a name that is not valid UTF-8 (%s)" % err.strerror)
            self.refused("listed", "bad", repo_texts, "bytes")
            with self.assertRaises(UnsafeEntry) as caught:
                repo_texts("bytes", root=self.root)
            self.assertIn("not valid UTF-8", str(caught.exception))
        with self.subTest("a path of a lone surrogate"):  # the path form of the same name, which no system has to create
            self.refused("read", "bad", repo_text, "bytes/bad\udcff.txt")
        self.put("content/bin.txt", b"\xff\xfe\n")
        self.refused("content that is not UTF-8", "content/bin.txt", repo_text, "content/bin.txt")

    def test_a_path_that_leaves_the_root_is_refused(self):
        for rel in ("../x", "a/../x", "/etc/passwd", "a//b", "./a"):
            self.refused(rel, rel, repo_text, rel)
            self.refused("directory " + rel, rel, repo_texts, rel)


BASE_FILES = {
    ".gitignore": "__pycache__/\n",
    "docs/readme.txt": "docs\n",
    "src/__init__.py": "",
    "src/a.py": "def add(a, b):\n    return a + b\n\n\nVERSION = 1\n",
    "src/b.py": "X = 'one'\nY = 'two'\n",
    "tests/__init__.py": "",
    "tests/test_a.py": "import unittest\n\nfrom src.a import add\n\n\nclass T(unittest.TestCase):\n"
                       "    def test_add(self):\n        self.assertEqual(add(1, 2), 3)\n",
    "tests/test_b.py": "import unittest\n\nfrom src import b\n\n\nclass T(unittest.TestCase):\n"
                       "    def test_x(self):\n        self.assertEqual(b.X, 'one')\n",
    "tests/test_c.py": "import unittest\n\n\nclass T(unittest.TestCase):\n    def test_c(self):\n        self.assertTrue(True)\n",
    "tests/ci_mutants.py": "# fixture runner\n",
    "tests/test_ci_mutants.py": "# fixture tests\n",
    ".github/workflows/strict-delivery.yml": "name: fixture\n",
}


def table(m, kill, extra=""):
    """The text of a table file: two literal assignments (a repr of a dict of tuples is a valid literal)."""
    return "M = %r\nKILL = %r\n%s" % (m, kill, extra)


SIMPLE_M = {"i1": ("src/a.py", "a + b", "a - b"), "i2": ("src/b.py", "'two'", "'three'")}
SIMPLE_KILL = {"i1": ("tests.test_a",), "i2": ("tests.test_b",)}
SIMPLE = table(SIMPLE_M, SIMPLE_KILL)


def lines_of(out):
    """{id: rest of the line} for every id line of the output."""
    got = {}
    for m in LINE.finditer(out):
        assert m.group(1) not in got, "duplicate id line " + m.group(1)
        got[m.group(1)] = (m.group(2), m.group(3))
    return got


def verdicts(out):
    return {k: v[0] for k, v in lines_of(out).items()}


def wire(text):
    """The job-output form of the lines ``text`` (joined by "\\n"), written by hand from the plan (Task CI30.T), not through
    ci_mutants: ``zlib1:`` and the base64 of the zlib level 9 compression. "" stays "" (a part with no output). Non-ASCII text
    is compressed as UTF-8 (the summary refuses it)."""
    return "" if text == "" else "zlib1:" + base64.b64encode(zlib.compress(text.encode("utf-8"), 9)).decode("ascii")


def unwire(text):
    """The list of lines of ``text`` in the job-output form: the hand-written inverse of ``wire``."""
    assert text.startswith("zlib1:"), text
    return zlib.decompress(base64.b64decode(text[len("zlib1:"):], validate=True)).decode("ascii").split("\n")


def wire_env(env):
    """A copy of the summary environment ``env`` whose MUTANT_LINES_* values (the plain text of the lines) are in the job-output form."""
    return {name: wire(text) if name.startswith("MUTANT_LINES_") else text for name, text in env.items()}


class Fake:
    """The recorded stand-in for the test run: ``policy(py, mods, mutated)`` answers; every call is kept with the bytes of
    the watched files at that moment (so a test sees what the runner had written when it ran the modules)."""

    def __init__(self, root, policy=None, watch=("src/a.py", "src/b.py")):
        self.root = root
        self.watch = list(watch)
        self.policy = policy or (lambda py, mods, mutated: PASS)
        self.pristine = self.snapshot()
        self.calls = []

    def snapshot(self):
        snap = {}
        for rel in self.watch:
            with open(os.path.join(self.root, rel), "rb") as fh:
                snap[rel] = fh.read()
        return snap

    def __call__(self, py, mods, root, timeout):
        snap = self.snapshot()
        mutated = snap != self.pristine
        self.calls.append((py, tuple(mods), snap, timeout))
        return self.policy(py, tuple(mods), mutated)

    def mutated_calls(self):
        return [c for c in self.calls if c[2] != self.pristine]

    def baseline_calls(self):
        return [c for c in self.calls if c[2] == self.pristine]


class Fx(GitIsolatedTestCase):
    """A fixture repository: ``main`` holds BASE_FILES, ``feature`` adds the tables of ``repo()``."""

    ipp = 1000000  # IDS_PER_PART during main(): one part holds every id, unless a test names the parts it wants

    def repo(self, tables=None, files=None, base_extra=None, head_extra=None):
        if getattr(self, "root", None) is not None:  # a second repository in one test gets a fresh work directory
            self.work = os.path.join(self.tmp, "work%d" % next(COUNTER))
            os.mkdir(self.work)
        root = make_repo(self.work)
        self.root = root
        for rel, text in dict(BASE_FILES, **(base_extra or {})).items():
            self.put(rel, text)
        git(root, "add", "-A")
        commit_all(root, "base")
        git(root, "checkout", "-q", "-b", "feature")
        for rel, text in (tables if tables is not None else {TABLE: SIMPLE}).items():
            self.put(rel, text)
        for rel, text in (head_extra or {}).items():
            self.put(rel, text)
        self.head = commit_all(root, "head")
        return root

    def put(self, rel, text):
        path = os.path.join(self.root, rel)
        os.makedirs(os.path.dirname(path) or self.root, exist_ok=True)
        with open(path, "wb") as fh:
            fh.write(text if isinstance(text, bytes) else text.encode("utf-8"))

    def read(self, rel):
        with open(os.path.join(self.root, rel), "rb") as fh:
            return fh.read()

    def status(self):
        return git(self.root, "status", "--porcelain", "--untracked-files=all")

    def argv(self, cmd="run", part=1, parts=1, base="main", head=None, extra=(), mode="full", pr=7):
        out = [cmd, "--head", head or self.head, "--mode", mode]
        if mode != "push":
            out += ["--base", base]
        if mode == "pr":
            out += ["--pr", str(pr)]
        if cmd != "plan":
            out += ["--parts", str(parts)]
        if cmd == "run":
            out += ["--part", str(part)] + PYTHONS
        return out + list(extra)

    def call(self, argv, execute=None, env=None, clock=None):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err), \
                mock.patch.object(ci_mutants, "IDS_PER_PART", self.ipp):
            code = ci_mutants.main(argv, root=self.root, execute=execute, env=env if env is not None else {}, clock=clock)
        return code, out.getvalue(), err.getvalue()

    def go(self, fake=None, **kw):
        fake = fake or Fake(self.root)
        code, out, err = self.call(self.argv(**kw), execute=fake)
        return code, out, err, fake

    def only_error(self, name, needle, text, files=None, kill=None, m=None):
        """A table ``text`` is refused as ERROR naming the table, with ``needle`` in the message; nothing ran."""
        self.repo({TABLE: text}, head_extra=files)
        fake = Fake(self.root)
        code, out, err = self.call(self.argv(), execute=fake)
        self.assertEqual(code, 1, (name, out, err))
        errs = [ln for ln in out.splitlines() if ln.startswith("ERROR")]
        self.assertTrue(errs, (name, out))
        self.assertTrue(any(TABLE in ln and needle in ln for ln in errs), (name, needle, errs))
        self.assertEqual(fake.calls, [], name)  # nothing is run, nothing mutated
        self.assertEqual(self.status(), "", name)
        return errs


# ---- T1: where a table lives --------------------------------------------------------------------------------------
class LocationTest(Fx):
    def test_convention_path_is_recorded(self):  # T1
        self.assertEqual(ci_mutants.TABLE_DIR, ".strict-delivery/mutants")
        self.assertIn(".strict-delivery/mutants/<task-id>.py", ci_mutants.__doc__)

    def test_only_files_under_the_convention_are_tables(self):  # T1
        other = table({"zz": ("src/a.py", "a + b", "a - b")}, {"zz": ("tests.test_a",)})
        self.repo({TABLE: SIMPLE, "docs/CI9.py": other, "mutants/CI9.py": other, ".strict-delivery/CI9.py": other,
                   ".strict-delivery/state/CI9.py": other, "tests/table.py": other})
        code, out, err, fake = self.go()
        self.assertEqual((code, sorted(verdicts(out))), (0, ["i1", "i2"]), out)  # "zz" of the other files never ran

    def test_a_file_under_the_directory_that_is_no_table_is_refused(self):  # T1
        for name in ("README.md", "sub/x.py", "has space.py", "OTHER.PY", ".hidden.py", "a;b.py", "x.py.bak"):
            with self.subTest(name):
                self.repo({TABLE: SIMPLE, ".strict-delivery/mutants/" + name: SIMPLE.replace("i1", "j1").replace("i2", "j2")})
                fake = Fake(self.root)
                code, out, err = self.call(self.argv(), execute=fake)
                self.assertEqual(code, 1, out)
                self.assertRegex(out, r"(?m)^ERROR table \.strict-delivery/mutants/.*not a table file name")
                self.assertEqual(fake.calls, [])


# ---- T2: syntax ---------------------------------------------------------------------------------------------------
class SyntaxTest(Fx):
    def test_plain_literal_table_runs_and_is_never_executed(self):  # T2
        self.repo({TABLE: SIMPLE})
        code, out, err, fake = self.go()
        self.assertEqual((code, verdicts(out)), (0, {"i1": "SURVIVED", "i2": "SURVIVED"}), out)

    def test_nonliteral_content_is_refused_without_executing_it(self):  # T2
        marker = os.path.join(self.work, "..", "executed-marker")
        marker = os.path.normpath(marker)
        bodies = {
            "import": "import os\n" + SIMPLE,
            "from-import": "from os import path\n" + SIMPLE,
            "call": SIMPLE + "open(%r, 'w').close()\n" % marker,
            "call-in-value": "M = {'i1': ('src/a.py', 'a', open(%r, 'w').close())}\nKILL = {'i1': ('tests.test_a',)}\n" % marker,
            "name": "X = 'a + b'\nM = {'i1': ('src/a.py', X, 'a - b')}\nKILL = {'i1': ('tests.test_a',)}\n",
            "comprehension": "M = {k: ('src/a.py', 'a + b', 'a - b') for k in ['i1']}\nKILL = {'i1': ('tests.test_a',)}\n",
            "set-comp": "M = {'i1': ('src/a.py', 'a + b', 'a - b')}\nKILL = {x for x in 'a'}\n",
            "binop": "M = {'i1': ('src/a.py', 'a ' + '+ b', 'a - b')}\nKILL = {'i1': ('tests.test_a',)}\n",
            "fstring": "M = {'i1': ('src/a.py', f'a + b', 'a - b')}\nKILL = {'i1': ('tests.test_a',)}\n",
            "extra-statement": SIMPLE + "N = 1\n",
            "def": SIMPLE + "def main():\n    pass\n",
            "main-call": SIMPLE + "import sys\nsys.exit(0)\n",
            "docstring": '"""doc"""\n' + SIMPLE,
            "annotated": "M: dict = {}\nKILL = {}\n",
            "augmented": SIMPLE + "M += {}\n",
            "assigned-twice": SIMPLE + "M = {}\n",
            "no-KILL": "M = {}\n",
            "no-M": "KILL = {}\n",
            "tuple-target": "M, KILL = {}, {}\n",
            "chained": "M = KILL = {}\n",
            "empty-file": "",
        }
        for label, body in bodies.items():
            with self.subTest(label):
                self.only_error(label, "literal", body)
                self.assertFalse(os.path.exists(marker), label)  # the call never ran

    def test_syntax_error_nul_and_non_utf8_are_refused(self):  # T2
        self.only_error("syntax", "syntax", "M = {\n")
        self.only_error("nul", "syntax", "M = {}\x00\nKILL = {}\n")
        self.only_error("bom-latin1", "UTF-8", b"M = {'a': ('src/a.py', '\xe9', 'b')}\nKILL = {}\n")
        self.only_error("deep", "syntax", "M = " + "[" * 20000 + "]" * 20000 + "\nKILL = {}\n")

    def test_table_that_is_a_symlink_directory_or_too_large_is_refused(self):  # T2, T5 shape of the table file
        self.repo({TABLE: SIMPLE})
        git(self.root, "checkout", "-q", "-b", "link")
        os.rename(os.path.join(self.root, TABLE), os.path.join(self.root, "docs/real.py"))
        os.symlink("../../docs/real.py", os.path.join(self.root, TABLE))
        head = commit_all(self.root, "link table")
        fake = Fake(self.root)
        code, out, err = self.call(self.argv(head=head), execute=fake)
        self.assertEqual(code, 1, out)
        self.assertRegex(out, r"(?m)^ERROR table %s: .*not a regular file" % re.escape(TABLE))
        self.assertEqual(fake.calls, [])
        self.only_error("big", "too large", table(SIMPLE_M, SIMPLE_KILL, "# " + "x" * (1 << 20) + "\n"))


# ---- T3: shape ----------------------------------------------------------------------------------------------------
class ShapeTest(Fx):
    def case(self, label, m, kill, needle, ident):
        errs = self.only_error(label, needle, table(m, kill))
        self.assertTrue(any(ident in ln for ln in errs), (label, errs))

    def test_every_shape_error_names_table_and_id(self):  # T3
        ok = ("src/a.py", "a + b", "a - b")
        k = ("tests.test_a",)
        cases = [
            ("id-not-str", {1: ok}, {1: k}, "not a str", "1"),
            ("id-bytes", {b"i1": ok}, {b"i1": k}, "not a str", "i1"),
            ("id-bad-chars", {"i 1": ok}, {"i 1": k}, "id", "i 1"),
            ("id-colon", {"a: KILLED": ok}, {"a: KILLED": k}, "id", "a: KILLED"),
            ("id-newline", {"a\nb": ok}, {"a\nb": k}, "id", "a"),
            ("id-empty", {"": ok}, {"": k}, "id", "''"),
            ("id-too-long", {"a" * 65: ok}, {"a" * 65: k}, "id", "aaaa"),
            ("value-list", {"i1": list(ok)}, {"i1": k}, "3-tuple", "i1"),
            ("value-2-tuple", {"i1": ok[:2]}, {"i1": k}, "3-tuple", "i1"),
            ("value-4-tuple", {"i1": ok + ("x",)}, {"i1": k}, "3-tuple", "i1"),
            ("value-str", {"i1": "src/a.py"}, {"i1": k}, "3-tuple", "i1"),
            ("value-bytes-element", {"i1": ("src/a.py", b"a + b", "a - b")}, {"i1": k}, "3-tuple of str", "i1"),
            ("value-int-element", {"i1": ("src/a.py", "a + b", 1)}, {"i1": k}, "3-tuple of str", "i1"),
            ("old-equals-new", {"i1": ("src/a.py", "a + b", "a + b")}, {"i1": k}, "old equals new", "i1"),
            ("empty-old", {"i1": ("src/a.py", "", "x")}, {"i1": k}, "empty old", "i1"),
            ("unencodable", {"i1": ("src/a.py", "a + b", "\ud800")}, {"i1": k}, "UTF-8", "i1"),
            ("no-killing-module", {"i1": ok}, {}, "no killing module", "i1"),
            ("empty-killing-modules", {"i1": ok}, {"i1": ()}, "no killing module", "i1"),
            ("kill-not-tuple", {"i1": ok}, {"i1": "tests.test_a"}, "tuple of str", "i1"),
            ("kill-list", {"i1": ok}, {"i1": ["tests.test_a"]}, "tuple of str", "i1"),
            ("kill-for-unknown-id", {"i1": ok}, {"i1": k, "ghost": k}, "not in M", "ghost"),
            ("M-not-dict", [("i1", ok)], {"i1": k}, "dict", "M"),
            ("KILL-not-dict", {"i1": ok}, [("i1", k)], "dict", "KILL"),
        ]
        for case in cases:
            with self.subTest(case[0]):
                self.case(*case)

    def test_duplicate_key_inside_one_literal(self):  # T3
        self.only_error("dup-key", "duplicate", "M = {'i1': ('src/a.py', 'a', 'b'), 'i1': ('src/a.py', 'c', 'd')}\n"
                        "KILL = {'i1': ('tests.test_a',)}\n")
        self.only_error("dup-kill", "duplicate", "M = {'i1': ('src/a.py', 'a + b', 'a - b')}\n"
                        "KILL = {'i1': ('tests.test_a',), 'i1': ('tests.test_b',)}\n")

    def test_duplicate_id_across_two_tables_names_both(self):  # T3
        self.repo({TABLE: SIMPLE, ".strict-delivery/mutants/CI8.py": SIMPLE})
        fake = Fake(self.root)
        code, out, err = self.call(self.argv(), execute=fake)
        self.assertEqual(code, 1, out)
        for tab, other in ((TABLE, "CI8.py"), (".strict-delivery/mutants/CI8.py", "CI9.py")):
            self.assertRegex(out, r"(?m)^ERROR table %s id i1: duplicate id, also in .*%s" % (re.escape(tab), other))
        self.assertEqual(fake.calls, [])

    def test_the_same_id_in_an_unchanged_table_is_a_duplicate_too(self):  # T3 (edited on purpose, CImut T2: every table is read)
        self.repo({TABLE: SIMPLE}, base_extra={".strict-delivery/mutants/CI1.py": SIMPLE})
        fake = Fake(self.root)
        code, out, err = self.call(self.argv(), execute=fake)
        self.assertEqual(code, 1, out)
        self.assertRegex(out, r"(?m)^ERROR table %s id i1: duplicate id, also in .*CI1\.py" % re.escape(TABLE))
        self.assertEqual(fake.calls, [])

    def test_one_bad_id_stops_the_other_ids_too(self):  # T3: nothing runs while any table is refused
        m = dict(SIMPLE_M, bad=("src/a.py", "x", "x"))
        self.only_error("one-bad", "old equals new", table(m, dict(SIMPLE_KILL, bad=("tests.test_a",))))


# ---- T4: killing modules ------------------------------------------------------------------------------------------
class ModuleTest(Fx):
    def run_with(self, modules):
        self.repo({TABLE: table({"i1": ("src/a.py", "a + b", "a - b")}, {"i1": modules})})
        fake = Fake(self.root)
        code, out, err = self.call(self.argv(), execute=fake)
        return code, out, fake

    def test_existing_modules_run(self):  # T4
        code, out, fake = self.run_with(("tests.test_a", "tests.test_c"))
        self.assertEqual((code, verdicts(out)), (0, {"i1": "SURVIVED"}), out)
        self.assertTrue(any(c[1] == ("tests.test_a", "tests.test_c") and c[2] != fake.pristine for c in fake.calls))

    def test_every_other_module_text_is_refused_and_never_reaches_unittest(self):  # T4
        bad = ["tests.test_missing", "gates.lib.config", "tests.helpers", "tests.sub.test_a", "tests", "tests.", "test_a",
               "tests/test_a.py", "tests.test_a.T", "-k", "--x", "-v", "tests.test_a;x", "tests.test_a x", "tests.test_a\n",
               "tests.test_a -k t", "$(x)", "`x`", "tests.test_\u0665", "tests.test_a\x00", "", "tests.test_*", "tests.test-a",
               ".tests.test_a", "tests..test_a", "tests.test_a.py"]
        for text in bad:
            with self.subTest(text):
                code, out, fake = self.run_with((text,))
                self.assertEqual(code, 1, out)
                self.assertRegex(out, r"(?m)^ERROR table %s id i1: .*killing module" % re.escape(TABLE))
                self.assertEqual(fake.calls, [])  # never started, so never passed to unittest as an option

    def test_a_good_module_beside_a_bad_one_refuses_the_id(self):  # T4
        code, out, fake = self.run_with(("tests.test_a", "--failfast"))
        self.assertEqual(code, 1, out)
        self.assertEqual(fake.calls, [])

    def test_a_module_that_is_a_symlink_or_untracked_is_refused(self):  # T4
        self.repo({TABLE: table({"i1": ("src/a.py", "a + b", "a - b")}, {"i1": ("tests.test_new",)})},
                  head_extra={})
        self.put("tests/test_new.py", "import unittest\n")  # on disk, untracked
        fake = Fake(self.root)
        code, out, err = self.call(self.argv(), execute=fake)
        self.assertEqual(code, 1, out)
        self.assertEqual(fake.calls, [])
        git(self.root, "checkout", "-q", "-b", "sym")
        os.rename(os.path.join(self.root, "tests/test_new.py"), os.path.join(self.root, "tests/test_new.moved"))
        os.symlink("test_a.py", os.path.join(self.root, "tests/test_new.py"))
        head = commit_all(self.root, "symlinked module")
        code, out, err = self.call(self.argv(head=head), execute=fake)
        self.assertEqual(code, 1, out)
        self.assertRegex(out, r"killing module")
        self.assertEqual(fake.calls, [])


# ---- T5: the mutated path -----------------------------------------------------------------------------------------
class PathTest(Fx):
    def one(self, path, files=None, base_extra=None, setup=None):
        """Run one id that mutates ``path`` (old text 'a + b' is only in src/a.py, so a refused path never reaches it)."""
        self.repo({TABLE: table({"i1": (path, "a + b", "a - b")}, {"i1": ("tests.test_a",)})}, head_extra=files,
                  base_extra=base_extra)
        if setup:
            setup()
        fake = Fake(self.root)
        code, out, err = self.call(self.argv(), execute=fake)
        return code, out, fake

    def refused(self, path, needle="path", **kw):
        code, out, fake = self.one(path, **kw)
        self.assertEqual(code, 1, (path, out))
        self.assertRegex(out, r"(?m)^i1: ERROR .*%s" % needle)
        self.assertEqual(fake.mutated_calls(), [], path)
        self.assertEqual(self.status(), "", path)

    def test_tracked_regular_file_is_mutated(self):  # T5
        code, out, fake = self.one("src/a.py")
        self.assertEqual((code, verdicts(out)), (0, {"i1": "SURVIVED"}), out)
        self.assertEqual(len(fake.mutated_calls()), 2)  # one run per interpreter

    def test_absolute_dotdot_and_malformed_paths(self):  # T5
        for path in ("/etc/passwd", os.path.join(self.work, "x"), "../src/a.py", "src/../src/a.py", "src/./a.py", "./src/a.py",
                     "src//a.py", "src/a.py/", "", ".", "..", "src\\a.py", "~/a.py", "src/a.py\n", "src/a.py\x00",
                     "src/a.py ", " src/a.py", "src/a:b.py", "src/a*.py", "src/[a].py", "src/\u00e4.py", "src/\udcff.py",
                     "-src", ":(top)src/a.py", ".git/config", "a" * 5000):
            with self.subTest(path[:40]):
                self.refused(path)

    def test_directory_missing_and_untracked_paths(self):  # T5
        self.refused("src")
        self.refused("src/")
        self.refused("src/missing.py")
        self.refused("__pycache__/u.py", setup=lambda: self.put("__pycache__/u.py", "a + b\n"),  # ignored, so the tree is clean
                     needle="not a tracked regular file")

    def test_tracked_symlink_to_a_file(self):  # T5
        def link():
            os.symlink("a.py", os.path.join(self.root, "src/alias.py"))
        self.repo({TABLE: table({"i1": ("src/alias.py", "a + b", "a - b")}, {"i1": ("tests.test_a",)})})
        git(self.root, "checkout", "-q", "-b", "sym")
        link()
        head = commit_all(self.root, "alias")
        fake = Fake(self.root)
        code, out, err = self.call(self.argv(head=head), execute=fake)
        self.assertEqual(code, 1, out)
        self.assertRegex(out, r"(?m)^i1: ERROR .*symbolic link")
        self.assertEqual(self.read("src/a.py"), BASE_FILES["src/a.py"].encode())

    def test_path_through_a_tracked_symlink_directory(self):  # T5
        self.repo({TABLE: table({"i1": ("link/a.py", "a + b", "a - b")}, {"i1": ("tests.test_a",)})})
        git(self.root, "checkout", "-q", "-b", "sym")
        os.symlink("src", os.path.join(self.root, "link"))
        head = commit_all(self.root, "link dir")
        fake = Fake(self.root)
        code, out, err = self.call(self.argv(head=head), execute=fake)
        self.assertEqual(code, 1, out)
        self.assertRegex(out, r"(?m)^i1: ERROR ")
        self.assertEqual(fake.mutated_calls(), [])

    def hide(self, rel, names):
        """Make git ignore ``names`` and skip the worktree state of ``rel``, so a swapped path leaves a clean status."""
        with open(os.path.join(self.root, ".git", "info", "exclude"), "a", encoding="utf-8") as fh:
            fh.write("\n".join(names) + "\n")
        git(self.root, "update-index", "--skip-worktree", rel)

    def test_a_parent_swapped_for_a_symlink_after_the_commit(self):  # T5 hardening row
        def swap():
            os.rename(os.path.join(self.root, "src"), os.path.join(self.root, "srcreal"))
            os.symlink("srcreal", os.path.join(self.root, "src"))
            self.hide("src/a.py", ["srcreal", "/src"])
        self.repo({TABLE: table({"i1": ("src/a.py", "a + b", "a - b")}, {"i1": ("tests.test_a",)})})
        swap()
        # the swap leaves tracked src/__init__.py and src/b.py missing as seen by git: hide them as well
        for rel in ("src/__init__.py", "src/b.py"):
            git(self.root, "update-index", "--skip-worktree", rel)
        self.assertEqual(self.status(), "")
        fake = Fake(self.root, watch=["srcreal/a.py"])
        code, out, err = self.call(self.argv(), execute=fake)
        self.assertEqual(code, 1, out)
        self.assertRegex(out, r"(?m)^i1: ERROR .*symbolic link")
        self.assertEqual(fake.mutated_calls(), [])

    def test_a_tracked_file_swapped_for_a_fifo_or_directory(self):  # T5 hardening row
        for kind in ("fifo", "dir"):
            with self.subTest(kind):
                self.work_reset()
                self.repo({TABLE: table({"i1": ("src/a.py", "a + b", "a - b")}, {"i1": ("tests.test_a",)})})
                os.rename(os.path.join(self.root, "src/a.py"), os.path.join(self.root, "src/a.moved"))
                with open(os.path.join(self.root, ".git", "info", "exclude"), "a", encoding="utf-8") as fh:
                    fh.write("src/a.moved\n")
                if kind == "fifo":
                    os.mkfifo(os.path.join(self.root, "src/a.py"))
                else:
                    os.mkdir(os.path.join(self.root, "src/a.py"))
                    self.put("src/a.py/inner.txt", "x\n")
                    with open(os.path.join(self.root, ".git", "info", "exclude"), "a", encoding="utf-8") as fh:
                        fh.write("src/a.py/inner.txt\n")
                git(self.root, "update-index", "--skip-worktree", "src/a.py")
                self.assertEqual(self.status(), "")
                fake = Fake(self.root, watch=["src/b.py"])
                code, out, err = self.call(self.argv(), execute=fake)  # a FIFO is never opened (it would block)
                self.assertEqual(code, 1, out)
                self.assertRegex(out, r"(?m)^i1: ERROR .*not a regular file")
                self.assertEqual(fake.mutated_calls(), [])

    def work_reset(self):
        """A fresh work directory for a sub-test that builds a second repository."""
        self.work = os.path.join(self.tmp, "work%d" % next(COUNTER))
        os.mkdir(self.work)

    def test_non_utf8_contents_are_mutated_bytewise(self):  # T5: unusual contents
        body = b"head \xff\xfe a + b \x80 tail\n"
        self.repo({TABLE: table({"i1": ("src/raw.py", "a + b", "a - b")}, {"i1": ("tests.test_a",)})},
                  base_extra={"src/raw.py": body})
        fake = Fake(self.root, watch=["src/raw.py"])
        code, out, err = self.call(self.argv(), execute=fake)
        self.assertEqual((code, verdicts(out)), (0, {"i1": "SURVIVED"}), out)
        self.assertEqual(fake.mutated_calls()[0][2]["src/raw.py"], body.replace(b"a + b", b"a - b"))
        self.assertEqual(self.read("src/raw.py"), body)

    def test_a_tracked_file_below_two_and_three_directories_is_mutated_and_restored(self):  # T5: parent walk, success path
        body = b"head \xff\xfe a + b \x80 tail\n"
        for path in ("src/sub/deep.py", "src/sub/sub2/deeper.py"):
            with self.subTest(path):
                self.repo({TABLE: table({"i1": (path, "a + b", "a - b")}, {"i1": ("tests.test_a",)})}, base_extra={path: body})
                fake = Fake(self.root, watch=[path])
                code, out, err = self.call(self.argv(), execute=fake)
                self.assertEqual((code, verdicts(out)), (0, {"i1": "SURVIVED"}), out)
                self.assertEqual([c[2][path] for c in fake.mutated_calls()], [body.replace(b"a + b", b"a - b")] * 2)
                self.assertEqual(self.read(path), body)  # restored byte-exact
                self.assertEqual(self.status(), "")

    def test_a_tracked_file_with_a_second_hard_link_is_refused_at_the_check(self):  # T5 link count
        text = BASE_FILES["src/a.py"]
        self.repo({TABLE: table({"i1": ("src/a.py", "a + b", "a - b"), "i2": ("src/c.py", "a + b", "a - b"),
                                 "i3": ("src/b.py", "'two'", "'three'")},
                                {"i1": ("tests.test_a",), "i2": ("tests.test_a",), "i3": ("tests.test_b",)})},
                  base_extra={"src/c.py": text, "src/d.py": text})
        outside = os.path.join(self.tmp, "outside_alias.py")
        os.link(os.path.join(self.root, "src/a.py"), outside)  # a.py is also a file outside the root (i1): two links
        os.link(os.path.join(self.root, "src/c.py"), os.path.join(self.root, "src/d.link"))  # d.py is another tracked file
        os.rename(os.path.join(self.root, "src/d.link"), os.path.join(self.root, "src/d.py"))  # same inode as c.py (i2)
        self.assertEqual(self.status(), "")  # same bytes: git sees no change
        fake = Fake(self.root, watch=["src/a.py", "src/b.py", "src/c.py", "src/d.py"])
        code, out, err = self.call(self.argv(), execute=fake)
        self.assertEqual((code, verdicts(out)), (1, {"i1": "ERROR", "i2": "ERROR", "i3": "SURVIVED"}), out)
        self.assertRegex(lines_of(out)["i1"][1], r"^ \| path 'src/a\.py' has more than one hard link$")
        self.assertRegex(lines_of(out)["i2"][1], r"^ \| path 'src/c\.py' has more than one hard link$")
        for call in fake.mutated_calls():  # only i3 ever ran: no linked file was ever mutated
            for rel in ("src/a.py", "src/c.py", "src/d.py"):
                self.assertEqual(call[2][rel], fake.pristine[rel], rel)
        for path in (outside, os.path.join(self.root, "src/a.py"), os.path.join(self.root, "src/c.py"),
                     os.path.join(self.root, "src/d.py")):
            with open(path, "rb") as fh:
                self.assertEqual(fh.read(), text.encode())
            self.assertEqual(os.stat(path).st_nlink, 2, path)
        self.assertEqual(self.status(), "")

    def test_a_killing_module_with_a_second_hard_link_is_refused(self):  # T5 link count, T4
        self.repo({TABLE: table({"i1": ("src/a.py", "a + b", "a - b")}, {"i1": ("tests.test_a",)})})
        os.link(os.path.join(self.root, "tests/test_a.py"), os.path.join(self.tmp, "module_alias.py"))
        fake = Fake(self.root)
        code, out, err = self.call(self.argv(), execute=fake)
        self.assertEqual(code, 1, out)
        self.assertRegex(out, r"(?m)^ERROR table %s id i1: .*killing module" % re.escape(TABLE))
        self.assertEqual(fake.calls, [])


class SwapAfterCheckTest(Fx):
    """T5 hardening row "a parent component is a symlink or is swapped after the check", one test per member of the class:
    the O_NONBLOCK flag, the O_NOFOLLOW flag, the fstat regular-file check, the write-open before the run, the write-open
    of the restore, and the parent components. The path of the one id is checked as a tracked regular file; then it is
    swapped (after the check, hidden from ``git status``) at one of three moments: AFTER_CHECK (while the baseline runs, before
    the file is read), BEFORE_WRITE (after the read, before the mutated bytes are written: the hook is count_problem) and
    BEFORE_RESTORE (during the mutated run, before the restore writes the bytes back). Every swap target lives in this
    test's own temporary directory (self.tmp, a sibling of the repository), never in a shared directory.

    The depth cases: the target is a file below one, two or three directories, and the directory swapped by the ``parent``
    kinds (PARENT) is any one of its ancestors, so every level of the parent walk is hit. The link-count kinds: a hard link
    to a file outside the root and a hard link to another tracked file, swapped in at each open of the target."""

    OUTSIDE_BODY = b"OUTSIDE a + b\n"
    ALL = ("symlink-inside", "symlink-outside", "directory", "fifo", "fifo-with-reader", "parent-inside", "parent-outside")
    HARD = ("hardlink-outside", "hardlink-inside")
    MOMENTS = ("after-check", "before-write", "before-restore")
    SWAP_AT_CALL = {"after-check": 1, "before-restore": 3}  # the 1st execute call is a baseline run, the 3rd the mutated run
    DEEP = {"src/sub/deep.py": "VALUE = a + b\n", "src/sub/b.py": "SUB = 1\n",
            "src/sub/sub2/deeper.py": "VALUE = a + b\n", "src/sub/sub2/b.py": "SUB2 = 1\n"}
    DEPTHS = (("src/a.py", ("src",)),  # one parent
              ("src/sub/deep.py", ("src", "src/sub")),  # two parents
              ("src/sub/sub2/deeper.py", ("src", "src/sub", "src/sub/sub2")))  # three parents
    PAIRS = tuple((target, parent) for target, parents in DEPTHS for parent in parents)

    def setUp(self):
        super().setUp()
        self.fds = []
        self.addCleanup(lambda: [os.close(fd) for fd in self.fds])
        self.extra, self.visible = dict(self.DEEP), set()
        self.use("src/a.py", "src")

    def use(self, target, parent):
        """The target path of the one id, and the ancestor directory that the ``parent`` kinds swap."""
        self.TARGET, self.PARENT = target, parent
        self.SIBLING = os.path.dirname(target) + "/b.py"  # a tracked file beside the target

    def moved(self, rel, kind):
        """Where the tracked file ``rel`` is after the swap ``kind``: a swapped parent moves its whole directory."""
        if kind.startswith("parent") and (rel == self.PARENT or rel.startswith(self.PARENT + "/")):
            return self.PARENT + "real" + rel[len(self.PARENT):]
        return rel

    def prepare(self):
        self.repo({TABLE: table({"i1": (self.TARGET, "a + b", "a - b")}, {"i1": ("tests.test_a",)})}, base_extra=self.extra)
        self.contents = dict(BASE_FILES, **self.extra)
        self.outside = os.path.join(self.tmp, "outside%d" % next(COUNTER))
        # the parent kinds link the swapped directory to ``outside``: the rest of the target path exists there, so a
        # parent that was followed would open (and write) this file
        self.outside_file = os.path.join(self.outside, self.TARGET[len(self.PARENT) + 1:])
        os.makedirs(os.path.dirname(self.outside_file))
        with open(self.outside_file, "wb") as fh:
            fh.write(self.OUTSIDE_BODY)
        os.utime(self.outside_file, ns=(10 ** 18, 10 ** 18))  # an old mtime: any write to the file changes it
        self.outside_before = (self.OUTSIDE_BODY, os.stat(self.outside_file).st_mtime_ns)
        with open(os.path.join(self.root, ".git", "info", "exclude"), "a", encoding="utf-8") as fh:
            fh.write("%s.aside\n%sreal\n/%s\n" % (self.TARGET, self.PARENT, self.PARENT))
        for rel in git(self.root, "ls-files", "--", self.PARENT).split("\n"):
            if rel and rel not in self.visible:
                git(self.root, "update-index", "--skip-worktree", rel)
        self.assertEqual(self.status(), "")

    def swap(self, kind):
        path = os.path.join(self.root, self.TARGET)
        if kind.startswith("parent"):
            os.rename(os.path.join(self.root, self.PARENT), os.path.join(self.root, self.PARENT + "real"))
            os.symlink(os.path.basename(self.PARENT) + "real" if kind == "parent-inside" else self.outside,
                       os.path.join(self.root, self.PARENT))
            return
        if kind == "renamed-over":  # a regular file of the tree (link count 1) renamed over the path
            os.rename(os.path.join(self.root, "src/c.py"), path)
            return
        os.rename(path, path + ".aside")
        if kind == "symlink-inside":
            os.symlink("b.py", path)  # another tracked file of the repository
        elif kind == "symlink-outside":
            os.symlink(self.outside_file, path)
        elif kind == "hardlink-outside":
            os.link(self.outside_file, path)  # the same inode as a file outside the root
        elif kind == "hardlink-inside":
            os.link(os.path.join(self.root, self.SIBLING), path)  # the same inode as another tracked file
        elif kind == "directory":
            os.mkdir(path)
        else:
            os.mkfifo(path)
            if kind == "fifo-with-reader":  # a FIFO that a non-blocking write open can reach
                self.fds.append(os.open(path, os.O_RDONLY | os.O_NONBLOCK))

    def attempt(self, moment, kind):
        """One run through main() with the swap at ``moment``; (code, out, execute calls). A run that blocks (on a FIFO)
        fails the test after it is released."""
        self.prepare()
        lock, calls, result = threading.Lock(), [], {}

        def execute(py, mods, root, timeout):
            with lock:
                calls.append(py)
                if len(calls) == self.SWAP_AT_CALL.get(moment):
                    self.swap(kind)
            return PASS
        real_count = ci_mutants.count_problem

        def count_then_swap(data, old):
            if moment == "before-write":
                self.swap(kind)
            return real_count(data, old)

        def work():
            result["r"] = self.call(self.argv(), execute=execute)
        with mock.patch.object(ci_mutants, "count_problem", count_then_swap):
            thread = threading.Thread(target=work, daemon=True)
            thread.start()
            thread.join(30)
            if thread.is_alive():  # blocked in an open of the FIFO: release it, then fail
                path = os.path.join(self.root, self.TARGET)
                for _ in range(100):
                    for flag in (os.O_WRONLY, os.O_RDONLY):
                        try:
                            self.fds.append(os.open(path, flag | os.O_NONBLOCK))
                        except OSError:
                            pass
                    thread.join(0.1)
                    if not thread.is_alive():
                        break
                self.fail("the run blocked on %s swapped in at %s" % (kind, moment))
        code, out, err = result["r"]
        return code, out, calls

    def check(self, moment, kind):
        code, out, calls = self.attempt(moment, kind)
        self.assertEqual((code, verdicts(out)), (1, {"i1": "ERROR"}), (moment, kind, out))
        line = lines_of(out)["i1"][1]
        who = re.escape(self.TARGET)
        refused = r" \| path '%s' changed after the check" % who
        if moment == "after-check":
            self.assertRegex(line, "^" + refused, (moment, kind, line))
            self.assertEqual(len(calls), 2, (moment, kind))  # the baseline only: the id never ran
        elif moment == "before-write":
            self.assertRegex(line, refused + r".*the file %s was not restored" % who, (moment, kind, line))
            self.assertEqual(len(calls), 2, (moment, kind))
        else:
            self.assertRegex(line, r" \| the file %s was not restored: path '%s' changed after the check" % (who, who),
                             (moment, kind, line))
            self.assertEqual(len(calls), 4, (moment, kind))
        self.assertOutsideAndSiblingUntouched(moment, kind)
        if moment != "before-restore":  # the original file was never touched
            original = self.moved(self.TARGET, kind) if kind.startswith("parent") else self.TARGET + ".aside"
            self.assertEqual(self.read(original), self.contents[self.TARGET].encode(), (moment, kind))

    def assertOutsideAndSiblingUntouched(self, moment, kind):
        with open(self.outside_file, "rb") as fh:  # nothing was written outside the root, through any link
            body = fh.read()
        self.assertEqual((body, os.stat(self.outside_file).st_mtime_ns), self.outside_before, (moment, kind))
        self.assertEqual(self.read(self.moved(self.SIBLING, kind)), self.contents[self.SIBLING].encode(),
                         (moment, kind))  # nor to another tracked file

    def each(self, moments, kinds):
        for moment, kind in itertools.product(moments, kinds):
            with self.subTest(moment=moment, kind=kind):
                self.check(moment, kind)

    def check_time(self, kind):
        """The swap is done BEFORE the run, so the check itself sees it: refused at the check, nothing run or mutated."""
        self.prepare()
        self.swap(kind)
        calls = []

        def execute(py, mods, root, timeout):
            calls.append(py)
            return PASS
        code, out, err = self.call(self.argv(), execute=execute)
        self.assertEqual((code, verdicts(out)), (1, {"i1": "ERROR"}), (self.TARGET, kind, out))
        self.assertRegex(lines_of(out)["i1"][1], r"^ \| path '%s' has a parent that is a symbolic link$" % re.escape(self.TARGET),
                         (self.TARGET, kind))
        self.assertEqual(calls, [], (self.TARGET, kind))  # not even the baseline ran
        self.assertOutsideAndSiblingUntouched("before the check", kind)

    def test_o_nonblock_a_fifo_swapped_in_never_blocks_the_open(self):  # T5 swapped after the check: O_NONBLOCK
        self.each(self.MOMENTS, ("fifo", "fifo-with-reader"))

    def test_o_nofollow_a_symlink_swapped_in_is_never_followed(self):  # T5 swapped after the check: O_NOFOLLOW
        self.each(self.MOMENTS, ("symlink-inside", "symlink-outside"))

    def test_the_regular_file_check_on_the_opened_file(self):  # T5 swapped after the check: fstat S_ISREG
        self.each(("after-check",), ("directory", "fifo", "fifo-with-reader"))
        self.each(("before-write", "before-restore"), ("fifo", "fifo-with-reader"))

    def test_the_write_open_before_the_run_never_follows_a_swap(self):  # T5 swapped after the check: the mutated write
        self.each(("before-write",), self.ALL)

    def test_the_write_open_of_the_restore_never_follows_a_swap(self):  # T5 swapped after the check: the restore write
        self.each(("before-restore",), self.ALL)

    def test_a_parent_directory_swapped_for_a_symlink_is_never_followed(self):  # T5 swapped after the check: parents
        self.each(self.MOMENTS, ("parent-inside", "parent-outside"))

    def test_a_parent_at_every_depth_swapped_for_a_symlink_is_never_followed(self):  # T5 swapped after the check: depth 1-3
        for target, parent in self.PAIRS:
            self.use(target, parent)
            with self.subTest(target=target, parent=parent):
                self.each(self.MOMENTS, ("parent-inside", "parent-outside"))

    def test_a_parent_at_every_depth_that_is_a_symlink_at_the_check_is_refused(self):  # T5 parent is a symlink: depth 1-3
        for target, parent in self.PAIRS:
            self.use(target, parent)
            for kind in ("parent-inside", "parent-outside"):
                with self.subTest(target=target, parent=parent, kind=kind):
                    self.check_time(kind)

    def test_a_hard_link_swapped_in_at_every_open_of_the_target_is_never_written_through(self):  # T5 link count: swapped
        self.each(self.MOMENTS, self.HARD)  # after-check: the read open; before-write: the write open; before-restore: the restore

    def test_a_hard_link_to_a_file_outside_the_root_keeps_the_outside_bytes_when_the_write_open_is_refused(self):  # T5 link count
        self.check("before-write", "hardlink-outside")
        with open(self.outside_file, "rb") as fh:
            self.assertEqual(fh.read(), self.OUTSIDE_BODY)  # a write open that truncated first would leave it empty
        self.assertEqual(os.stat(self.outside_file).st_nlink, 2)  # the link is still there: nothing was removed or rewritten

    def test_a_truncate_that_fails_is_a_named_error_and_leaks_no_descriptor(self):  # T5, T10: the truncate moved out of the open
        def refuse(fd, length):
            raise OSError(30, "Read-only file system")
        self.repo({TABLE: SIMPLE})
        before = len(os.listdir("/dev/fd"))
        with mock.patch.object(os, "ftruncate", refuse):
            code, out, err, fake = self.go()
        self.assertEqual((code, verdicts(out)), (1, {"i1": "ERROR", "i2": "ERROR"}), out)
        self.assertRegex(lines_of(out)["i1"][1], r"^ \| path 'src/a\.py' changed after the check \(cannot be truncated: "
                         r"Read-only file system\); the file src/a\.py was not restored: path 'src/a\.py' changed after the check")
        self.assertRegex(lines_of(out)["i2"][1], r"not run: the file of i1 was not restored")
        self.assertEqual(fake.mutated_calls(), [])
        self.assertEqual(self.read("src/a.py"), BASE_FILES["src/a.py"].encode())
        self.assertEqual(len(os.listdir("/dev/fd")), before)  # the descriptor of each refused open was closed

    def test_a_regular_file_renamed_over_the_path_from_elsewhere_in_the_tree_is_an_error(self):  # T5 swapped, T10 tree clean
        self.extra["src/c.py"] = "C = a + b\n"  # a tracked regular file of the tree, link count 1
        self.visible.add("src/c.py")  # its disappearance must show in git status
        for moment in self.MOMENTS:
            with self.subTest(moment=moment):
                code, out, calls = self.attempt(moment, "renamed-over")
                self.assertEqual((code, verdicts(out)), (1, {"i1": "ERROR"}), (moment, out))
                self.assertRegex(lines_of(out)["i1"][1],
                                 r"^ \| the tree is not clean \(\d+ entries, first: .*\) after (the baseline|this id)$")
                self.assertEqual(self.status().split(), ["D", "src/c.py"], moment)  # the vanished source is the only change
                self.assertOutsideAndSiblingUntouched(moment, "renamed-over")  # and nothing written outside the root
                self.assertEqual(len(calls), {"after-check": 2, "before-write": 4, "before-restore": 4}[moment], moment)

    def test_a_restore_that_does_not_read_back_the_bytes_is_an_error_and_stops_the_job(self):  # T10 restore
        class Lying:
            """The file of the restore, whose write is replaced."""
            def __init__(self, fh, write):
                self.fh, self.lie = fh, write

            def write(self, data):
                return self.lie(data)

            def __getattr__(self, name):
                return getattr(self.fh, name)

            def __enter__(self):
                self.fh.__enter__()
                return self

            def __exit__(self, *exc):
                return self.fh.__exit__(*exc)

        def full_disk(data):
            raise OSError(28, "No space left on device")
        real = ci_mutants.open_target
        for label, lie, needle in (("dropped", lambda data: len(data), "the bytes read back differ"),
                                   ("failed", full_disk, "OSError: .*No space left")):
            with self.subTest(label):
                writes = []

                def patched(root, rel, write):
                    fh = real(root, rel, write)
                    if write:
                        writes.append(rel)
                        if len(writes) == 2:  # the second write open of the run is the restore of the first id
                            return Lying(fh, lie)
                    return fh
                self.repo({TABLE: SIMPLE})
                with mock.patch.object(ci_mutants, "open_target", patched):
                    code, out, err, fake = self.go()
                self.assertEqual((code, verdicts(out)), (1, {"i1": "ERROR", "i2": "ERROR"}), out)
                self.assertRegex(lines_of(out)["i1"][1], r"the file src/a\.py was not restored: " + needle)
                self.assertRegex(lines_of(out)["i2"][1], r"not run: the file of i1 was not restored")
                self.assertEqual(len(fake.mutated_calls()), 2)  # i1's two runs only: i2 never ran

COUNTER = itertools.count(1)


# ---- T6: pair matrix ----------------------------------------------------------------------------------------------
class PairMatrixTest(Fx):
    """The mutated path against every protected path and every relation, generated, not listed by hand."""

    PROTECTED = {  # kind -> the path it names in the fixture
        "table-itself": TABLE,
        "other-table": ".strict-delivery/mutants/CI8.py",
        "runner": "tests/ci_mutants.py",
        "splitter": "tests/ci_mutants.py",
        "workflow": ".github/workflows/strict-delivery.yml",
        "killing-module": "tests/test_a.py",
        "runner-tests": "tests/test_ci_mutants.py",
        "imported-test-module": "tests/test_lib.py",  # imported by the killing module tests/test_a.py (F-20261126-5nhg)
        "imported-transitively": "tests/test_deep.py",  # imported by tests/test_lib.py
        "imported-through-support": "tests/test_viahelper.py",  # imported by tests/support_fx.py, which test_a imports
        "tests-package": "tests/__init__.py",
    }
    ORACLE_FILES = {  # the import graph of the fixture: test_a -> test_lib -> test_deep; test_a -> support_fx -> test_viahelper
        "tests/test_a.py": "import unittest\n\nfrom src.a import add\nfrom tests import support_fx\nfrom tests import test_lib\n\n\n"
                           "class T(unittest.TestCase):\n    def test_add(self):\n        self.assertEqual(add(1, 2), 3)\n",
        "tests/test_lib.py": "from tests import test_deep\n\nVALUE = 1\n",
        "tests/test_deep.py": "VALUE = 2\n",
        "tests/support_fx.py": "from tests import test_viahelper\n\nVALUE = 3\n",
        "tests/test_viahelper.py": "VALUE = 4\n",
    }
    ORACLE_PATHS = ["tests/test_lib.py", "tests/test_deep.py", "tests/test_viahelper.py", "tests/__init__.py"]

    @staticmethod
    def relate(path, relation):
        if relation == "equal":
            return path
        if relation == "below":
            return path + "/x.py"
        if relation == "above":
            return os.path.dirname(path)
        if relation == "case-folded":
            return path.upper()
        raise AssertionError(relation)

    def cells(self, protected=None):
        for (kind, path), relation in itertools.product(sorted((protected or self.PROTECTED).items()),
                                                         ("equal", "below", "above", "case-folded")):
            yield "%s-%s" % (kind, relation), kind, relation, self.relate(path, relation)

    def test_generated_cross_product(self):  # T6
        m, kill, expect = {}, {}, {}
        for n, (label, kind, relation, path) in enumerate(self.cells()):
            ident = "p%02d" % n
            m[ident] = (path, "a + b", "a - b")
            kill[ident] = ("tests.test_a",)
            expect[ident] = (label, path)
        m["okA"] = ("src/a.py", "a + b", "a - b")  # other cells are allowed: an ordinary source file
        kill["okA"] = ("tests.test_a",)
        m["okB"] = ("tests/test_c.py", "assertTrue(True)", "assertTrue(False)")  # a test module that kills nothing here
        kill["okB"] = ("tests.test_a",)
        m["okC"] = ("tests/support_fx.py", "VALUE = 3", "VALUE = 5")  # a support module (not test*) a killer imports stays allowed
        kill["okC"] = ("tests.test_a",)
        self.repo({TABLE: table(m, kill), ".strict-delivery/mutants/CI8.py": table(
            {"o1": ("src/b.py", "'one'", "'uno'")}, {"o1": ("tests.test_b",)})}, base_extra=self.ORACLE_FILES)
        fake = Fake(self.root, watch=["src/a.py", "src/b.py", "tests/test_c.py", "tests/test_a.py", "tests/ci_mutants.py",
                                      ".github/workflows/strict-delivery.yml", TABLE, ".strict-delivery/mutants/CI8.py",
                                      "tests/support_fx.py"] + self.ORACLE_PATHS)
        code, out, err = self.call(self.argv(), execute=fake)
        got = verdicts(out)
        self.assertEqual(code, 1, out)
        for ident, (label, path) in expect.items():
            with self.subTest(label):
                self.assertEqual(got.get(ident), "ERROR", (label, path, lines_of(out).get(ident)))
                if label.endswith(("-equal", "-case-folded")) or label.startswith(("table-itself-below", "other-table-below",
                                                                                      "workflow-below", "workflow-above")):
                    self.assertIn("protected", lines_of(out)[ident][1], label)
        self.assertEqual(got["okA"], "SURVIVED", out)
        self.assertEqual(got["okB"], "SURVIVED", out)
        self.assertEqual(got["okC"], "SURVIVED", out)
        self.assertEqual(got["o1"], "SURVIVED", out)
        # the invariant of every refused cell: the protected file was never altered, at any run
        for call in fake.calls:
            for rel in ["tests/ci_mutants.py", ".github/workflows/strict-delivery.yml", TABLE,
                        ".strict-delivery/mutants/CI8.py", "tests/test_a.py"] + self.ORACLE_PATHS:
                self.assertEqual(call[2][rel], fake.pristine[rel], rel)
        self.assertEqual(self.status(), "")

    def test_the_protected_set_covers_every_killing_module_of_every_table(self):  # T6
        m = {"i1": ("tests/test_b.py", "assertEqual", "assertNotEqual"), "i2": ("src/a.py", "a + b", "a - b")}
        kill = {"i1": ("tests.test_a",), "i2": ("tests.test_b",)}  # i2's killing module is i1's mutated file
        self.repo({TABLE: table(m, kill)})
        code, out, err, fake = self.go()
        self.assertEqual(verdicts(out), {"i1": "ERROR", "i2": "SURVIVED"}, out)
        self.assertIn("protected", lines_of(out)["i1"][1])

    def cross_product_in_parts(self, parts, targets_first):
        """The same cross product on a run split in ``parts`` jobs: the ids that mutate a protected path (targets) are in
        one part, the ids that protect it (their table, their killing module) in another part, through main() per part."""
        first, second = ".strict-delivery/mutants/CI8.py", TABLE  # the sorted tables: ids of ``first`` come first
        target_table, other_table = (first, second) if targets_first else (second, first)
        paths = dict(self.PROTECTED, **{"table-itself": target_table, "other-table": other_table})
        m_t, k_t, expect = {}, {}, {}
        for n, (label, kind, relation, path) in enumerate(self.cells(paths)):
            m_t["t%02d" % n] = (path, "a + b", "a - b")
            k_t["t%02d" % n] = ("tests.test_b",)  # tests/test_a.py is no killing module of any target, only of the protectors
            expect["t%02d" % n] = (label, path)
        size = len(m_t) + 2
        controls = {"t%02d" % len(m_t): ("src/a.py", "a + b", "a - b"),  # allowed cells: an ordinary source file
                    "t%02d" % (len(m_t) + 1): ("tests/test_c.py", "assertTrue(True)", "assertTrue(False)")}  # no killer here
        m_t.update(controls)
        k_t.update({ident: ("tests.test_b",) for ident in controls})
        self.assertEqual(len(m_t), size)
        harmless = ("src/b.py", "'two'", "'three'")
        protectors = {"q%02d" % n: harmless for n in range(size)}  # their killing module tests.test_a is the protected path
        fillers = {"f%02d" % n: harmless for n in range(size)}
        table_first = m_t if targets_first else protectors
        table_second = dict(fillers if parts == 3 else {}, **(protectors if targets_first else m_t))
        kills = dict(k_t, **{ident: ("tests.test_a",) for ident in protectors}, **{ident: ("tests.test_b",) for ident in fillers})
        self.repo({first: table(table_first, {i: kills[i] for i in table_first}),
                   second: table(table_second, {i: kills[i] for i in table_second})}, base_extra=self.ORACLE_FILES)
        order = (["targets"] + ["fillers"] * (parts == 3) + ["protectors"]) if targets_first \
            else (["protectors"] + ["fillers"] * (parts == 3) + ["targets"])
        groups = {"targets": set(m_t), "protectors": set(protectors), "fillers": set(fillers)}
        protected_files = ["tests/test_a.py", "tests/ci_mutants.py", "tests/test_ci_mutants.py",
                           ".github/workflows/strict-delivery.yml", first, second] + self.ORACLE_PATHS
        watch =["src/a.py", "src/b.py", "tests/test_c.py"] + protected_files
        for k, name in enumerate(order, 1):
            fake = Fake(self.root, watch=watch)
            self.ipp = size  # every table holds ``size`` ids: one part per table
            code, out, err = self.call(self.argv(part=k, parts=parts), execute=fake)
            got = verdicts(out)
            self.assertEqual(set(got), groups[name], (parts, k, name, out))  # the layout: this part holds exactly this group
            if name == "targets":
                self.assertEqual(code, 1, out)
                for ident, (label, path) in expect.items():
                    self.assertEqual(got[ident], "ERROR", (parts, label, path, lines_of(out)[ident]))
                    if label.endswith(("-equal", "-case-folded")):
                        self.assertIn("protected", lines_of(out)[ident][1], (parts, label))
                for ident in controls:
                    self.assertEqual(got[ident], "SURVIVED", (parts, ident, out))
            else:
                self.assertEqual((code, set(got.values())), (0, {"SURVIVED"}), (parts, k, name, out))
            for call in fake.calls:  # the invariant of every refused cell: no protected file was ever altered
                for rel in protected_files:
                    self.assertEqual(call[2][rel], fake.pristine[rel], (parts, k, rel))
            self.assertEqual(self.status(), "")

    def test_the_cross_product_holds_on_a_run_split_in_parts(self):  # T6, multi-part
        for parts, targets_first in itertools.product((2, 3), (True, False)):
            with self.subTest(parts=parts, targets_first=targets_first):
                self.cross_product_in_parts(parts, targets_first)


# ---- T7: replacement ----------------------------------------------------------------------------------------------
class ReplacementTest(Fx):
    def apply(self, body, old, new, rel="src/raw.py"):
        self.repo({TABLE: table({"i1": (rel, old, new)}, {"i1": ("tests.test_a",)})}, base_extra={rel: body})
        fake = Fake(self.root, watch=[rel])
        code, out, err = self.call(self.argv(), execute=fake)
        self.assertEqual(self.read(rel), body if isinstance(body, bytes) else body.encode("utf-8"))  # restored, byte for byte
        self.assertEqual(hashlib.sha256(self.read(rel)).hexdigest(),
                         hashlib.sha256(body if isinstance(body, bytes) else body.encode("utf-8")).hexdigest())
        self.assertEqual(self.status(), "")
        return code, out, fake

    def test_zero_one_and_many_matches(self):  # T7
        code, out, fake = self.apply("alpha beta\n", "gamma", "x")
        self.assertEqual((code, verdicts(out)), (0, {"i1": "NOT_APPLIED"}), out)
        self.assertIn("0 matches", out)
        self.assertEqual(fake.mutated_calls(), [])
        code, out, fake = self.apply("alpha beta\n", "beta", "gamma")
        self.assertEqual(verdicts(out), {"i1": "SURVIVED"}, out)
        self.assertEqual(fake.mutated_calls()[0][2]["src/raw.py"], b"alpha gamma\n")
        code, out, fake = self.apply("beta alpha beta\n", "beta", "x")
        self.assertEqual((code, verdicts(out)), (0, {"i1": "NOT_APPLIED"}), out)
        self.assertIn("2 or more matches", out)
        self.assertEqual(fake.mutated_calls(), [])

    def test_overlapping_occurrences_count(self):  # T7: str.count would say one
        code, out, fake = self.apply("xaaay\n", "aa", "b")
        self.assertEqual(verdicts(out), {"i1": "NOT_APPLIED"}, out)
        self.assertIn("2 or more matches", out)
        self.assertEqual(fake.mutated_calls(), [])
        code, out, fake = self.apply("xaay\n", "aa", "b")  # exactly once: applied
        self.assertEqual(verdicts(out), {"i1": "SURVIVED"}, out)
        self.assertEqual(fake.mutated_calls()[0][2]["src/raw.py"], b"xby\n")

    def test_old_text_spanning_a_line_break(self):  # T7
        code, out, fake = self.apply("one\ntwo\nthree\n", "one\ntwo", "ONE\nTWO")
        self.assertEqual(verdicts(out), {"i1": "SURVIVED"}, out)
        self.assertEqual(fake.mutated_calls()[0][2]["src/raw.py"], b"ONE\nTWO\nthree\n")

    def test_crlf_files_are_matched_and_written_bytewise(self):  # T7
        body = b"one\r\ntwo\r\nthree\r\n"
        code, out, fake = self.apply(body, "one\ntwo", "x")  # a bare LF does not match inside CRLF text: no translation
        self.assertEqual(verdicts(out), {"i1": "NOT_APPLIED"}, out)
        code, out, fake = self.apply(body, "one\r\ntwo", "ONE\r\nTWO")
        self.assertEqual(verdicts(out), {"i1": "SURVIVED"}, out)
        self.assertEqual(fake.mutated_calls()[0][2]["src/raw.py"], b"ONE\r\nTWO\r\nthree\r\n")  # the other CRLFs untouched
        code, out, fake = self.apply(body, "two", "2")
        self.assertEqual(fake.mutated_calls()[0][2]["src/raw.py"], b"one\r\n2\r\nthree\r\n")

    def test_replacement_that_contains_old_and_empty_new(self):  # T7
        code, out, fake = self.apply("k=1\n", "k=1", "k=1;k=1")
        self.assertEqual(fake.mutated_calls()[0][2]["src/raw.py"], b"k=1;k=1\n")
        code, out, fake = self.apply("a b c\n", " b", "")
        self.assertEqual(fake.mutated_calls()[0][2]["src/raw.py"], b"a c\n")
        code, out, fake = self.apply("a b c\n", "a b c\n", "")  # the whole file removed: the write opens truncate to 0 bytes
        self.assertEqual(fake.mutated_calls()[0][2]["src/raw.py"], b"")
        self.assertEqual(self.read("src/raw.py"), b"a b c\n")

    def test_numeric_text_of_4300_and_4301_digits(self):  # K1
        for digits in (4300, 4301):
            with self.subTest(digits):
                old, new = "7" * digits, "8" * digits
                code, out, fake = self.apply("x = %s\n" % old, old, new)
                self.assertEqual((code, verdicts(out)), (0, {"i1": "SURVIVED"}), out)
                self.assertEqual(fake.mutated_calls()[0][2]["src/raw.py"], ("x = %s\n" % new).encode())

    def test_code_point_with_version_dependent_category(self):  # K2: U+1E030 is unassigned in Unicode 13 (3.9), a letter in 15
        mark = "\U0001e030"
        body = "a%sb\n" % mark
        code, out, fake = self.apply(body, mark, "Z")
        self.assertEqual(verdicts(out), {"i1": "SURVIVED"}, out)
        self.assertEqual(fake.mutated_calls()[0][2]["src/raw.py"], b"aZb\n")
        code, out, fake = self.apply(body + body, mark, "Z")  # two matches on both interpreters, whatever str.isalpha says
        self.assertEqual(verdicts(out), {"i1": "NOT_APPLIED"}, out)


# ---- T8, T9, T10: outcomes, baseline, restore ----------------------------------------------------------------------
def killed_by_mutation(py, mods, mutated):
    return FAIL if mutated else PASS


class OutcomeTest(Fx):
    def test_the_five_outcomes_one_line_each(self):  # T8
        self.repo({TABLE: table(
            {"kil": ("src/a.py", "a + b", "a - b"), "sur": ("src/a.py", "VERSION = 1", "VERSION = 2"),
             "spl": ("src/b.py", "'one'", "'uno'"), "tim": ("src/b.py", "'two'", "'zwei'"),
             "err": ("src/a.py", "def add", "def sum")},
            {"kil": ("tests.test_a",), "sur": ("tests.test_c",), "spl": ("tests.test_b",), "tim": ("tests.test_b",),
             "err": ("tests.test_a",)})})

        def policy(py, mods, mutated):
            snap = self.read("src/a.py"), self.read("src/b.py")
            if not mutated:
                return PASS
            if b"a - b" in snap[0]:
                return FAIL
            if b"uno" in snap[1]:
                return FAIL if py == PY39 else PASS
            if b"zwei" in snap[1]:
                return HANG if py == PY313 else PASS
            if b"def sum" in snap[0]:
                raise RuntimeError("the fake runner broke")
            return PASS
        code, out, err, fake = self.go(Fake(self.root, policy))
        got = lines_of(out)
        self.assertEqual({k: v[0] for k, v in got.items()},
                         {"kil": "KILLED", "sur": "SURVIVED", "spl": "SPLIT", "tim": "TIMEOUT", "err": "ERROR"}, out)
        self.assertEqual(code, 1, out)  # an ERROR line makes the job exit non-zero
        self.assertRegex(out, r"(?m)^kil: KILLED \| 3\.9 Ran 3 tests FAILED ; 3\.13 Ran 3 tests FAILED ; tests=-$")
        self.assertRegex(out, r"(?m)^sur: SURVIVED \| 3\.9 Ran 3 tests OK ; 3\.13 Ran 3 tests OK$")
        self.assertRegex(out, r"(?m)^spl: SPLIT \| 3\.9 Ran 3 tests FAILED ; 3\.13 Ran 3 tests OK$")
        self.assertRegex(out, r"(?m)^tim: TIMEOUT \| 3\.9 Ran 3 tests OK ; 3\.13 timed out$")
        self.assertRegex(out, r"(?m)^err: ERROR \| RuntimeError: the fake runner broke$")
        self.assertEqual(self.status(), "")
        self.assertEqual(self.read("src/a.py"), BASE_FILES["src/a.py"].encode())

    def test_exit_zero_when_no_line_is_an_error(self):  # T8: KILLED, SURVIVED, SPLIT, NOT_APPLIED, TIMEOUT leave the exit code to the summary
        self.repo({TABLE: table({"a1": ("src/a.py", "a + b", "a - b"), "a2": ("src/a.py", "nothere", "x"),
                                 "a3": ("src/b.py", "'two'", "'zwei'")},
                                {"a1": ("tests.test_a",), "a2": ("tests.test_a",), "a3": ("tests.test_b",)})})
        code, out, err, fake = self.go(Fake(self.root, lambda py, mods, mutated: HANG if mutated and mods == ("tests.test_b",)
                                             else killed_by_mutation(py, mods, mutated)))
        self.assertEqual(verdicts(out), {"a1": "KILLED", "a2": "NOT_APPLIED", "a3": "TIMEOUT"}, out)
        self.assertEqual(code, 0, out)

    def test_a_run_with_no_ran_line_or_zero_tests_is_not_a_pass(self):  # T8
        self.repo({TABLE: table({"i1": ("src/a.py", "a + b", "a - b")}, {"i1": ("tests.test_a",)})})
        for text in ("", "OK\n", "Ran 0 tests in 0.0s\n\nOK\n"):
            with self.subTest(text):
                def policy(py, mods, mutated, text=text):
                    return PASS if not mutated else (0, text, False)
                code, out, err, fake = self.go(Fake(self.root, policy))
                self.assertEqual(verdicts(out), {"i1": "KILLED"}, out)

    def test_the_nonzero_exit_with_an_ok_text_is_a_failure(self):  # T8
        self.repo({TABLE: table({"i1": ("src/a.py", "a + b", "a - b")}, {"i1": ("tests.test_a",)})})
        code, out, err, fake = self.go(Fake(self.root, lambda py, mods, mutated: PASS if not mutated else (1, PASS[1], False)))
        self.assertEqual(verdicts(out), {"i1": "KILLED"}, out)

    def test_both_interpreters_get_the_same_modules_and_the_timeout(self):  # T8
        self.repo()
        code, out, err, fake = self.go()
        mut = fake.mutated_calls()
        self.assertEqual(sorted({c[0] for c in mut}), sorted([PY39, PY313]))
        self.assertEqual({c[3] for c in fake.calls}, {ci_mutants.DEFAULT_TIMEOUT})
        code, out, err = self.call(self.argv(extra=["--timeout", "7"]), execute=(f := Fake(self.root)))
        self.assertEqual({c[3] for c in f.calls}, {7})

    # ---- T9
    def test_failing_baseline_is_an_error_for_every_id_of_that_module(self):  # T9 (a1 and a3 share the failing KILL tuple)
        self.repo({TABLE: table(
            {"a1": ("src/a.py", "a + b", "a - b"), "a2": ("src/a.py", "VERSION = 1", "VERSION = 2"),
             "a3": ("src/a.py", "return a", "return 0 + a"), "b1": ("src/b.py", "'two'", "'three'")},
            {"a1": ("tests.test_a",), "a2": ("tests.test_a", "tests.test_c"), "a3": ("tests.test_a",),
             "b1": ("tests.test_b",)})})

        def policy(py, mods, mutated):
            if not mutated and mods == ("tests.test_a",) and py == PY39:
                return FAIL
            return PASS
        code, out, err, fake = self.go(Fake(self.root, policy))
        # a2's tuple (test_a, test_c) is baselined as it is run (F-20261126-rw5k): it passes, so a2 runs
        self.assertEqual(verdicts(out), {"a1": "ERROR", "a2": "SURVIVED", "a3": "ERROR", "b1": "SURVIVED"}, out)
        for ident in ("a1", "a3"):
            self.assertIn("baseline", lines_of(out)[ident][1])
            self.assertIn("tests.test_a", lines_of(out)[ident][1])
            self.assertIn("3.9", lines_of(out)[ident][1])
        self.assertEqual(code, 1)
        self.assertEqual({c[1] for c in fake.mutated_calls()}, {("tests.test_b",), ("tests.test_a", "tests.test_c")})  # no mutation of an id with a bad baseline

    def test_passing_baseline_runs_each_kill_tuple_once_per_interpreter_before_any_mutation(self):  # T9 (the tuple, as it is run)
        self.repo({TABLE: table(
            {"a1": ("src/a.py", "a + b", "a - b"), "a2": ("src/a.py", "VERSION = 1", "VERSION = 2")},
            {"a1": ("tests.test_a", "tests.test_c"), "a2": ("tests.test_a",)})})
        code, out, err, fake = self.go()
        base = fake.baseline_calls()
        self.assertEqual(sorted((c[0], c[1]) for c in base),
                         sorted([(PY39, ("tests.test_a",)), (PY313, ("tests.test_a",)),
                                 (PY39, ("tests.test_a", "tests.test_c")), (PY313, ("tests.test_a", "tests.test_c"))]))
        first_mut = min(i for i, c in enumerate(fake.calls) if c[2] != fake.pristine)
        self.assertTrue(all(c[2] == fake.pristine for c in fake.calls[:first_mut]))
        self.assertEqual(len(base), 4)
        self.assertEqual(code, 0)

    def test_baseline_timeout_is_a_baseline_failure(self):  # T9
        self.repo()
        code, out, err, fake = self.go(Fake(self.root, lambda py, mods, mutated: HANG if not mutated else PASS))
        self.assertEqual(verdicts(out), {"i1": "ERROR", "i2": "ERROR"}, out)
        self.assertIn("baseline", lines_of(out)["i1"][1])
        self.assertEqual(fake.mutated_calls(), [])

    # ---- T10
    def test_file_is_restored_after_every_outcome_including_timeout_and_exception(self):  # T10
        for label, policy in (("killed", killed_by_mutation), ("timeout", lambda py, m, mu: HANG if mu else PASS),
                              ("raise", self.raiser)):
            with self.subTest(label):
                self.work_reset()
                self.repo()
                before = {rel: self.read(rel) for rel in ("src/a.py", "src/b.py")}
                seen = []

                def watch(py, mods, mutated, policy=policy):
                    seen.append({rel: self.read(rel) for rel in ("src/a.py", "src/b.py")})
                    return policy(py, mods, mutated)
                code, out, err, fake = self.go(Fake(self.root, watch))
                self.assertTrue(any(s != before for s in seen), label)  # the file really was mutated while it ran
                self.assertEqual({rel: self.read(rel) for rel in before}, before, label)
                self.assertEqual(self.status(), "", label)

    @staticmethod
    def raiser(py, mods, mutated):
        if mutated:
            raise OSError("boom")
        return PASS

    def work_reset(self):
        self.work = os.path.join(self.tmp, "work%d" % next(COUNTER))
        os.mkdir(self.work)

    def test_a_run_that_leaves_an_untracked_file_is_an_error_and_stops_the_job(self):  # T10
        self.repo({TABLE: table({"a1": ("src/a.py", "a + b", "a - b"), "a2": ("src/a.py", "VERSION = 1", "VERSION = 2"),
                                 "a3": ("src/b.py", "'two'", "'three'")},
                                {"a1": ("tests.test_a",), "a2": ("tests.test_a",), "a3": ("tests.test_b",)})})

        def policy(py, mods, mutated):
            if mutated:
                with open(os.path.join(self.root, "litter.txt"), "w") as fh:
                    fh.write("x")
            return PASS
        code, out, err, fake = self.go(Fake(self.root, policy))
        got = lines_of(out)
        self.assertEqual({k: v[0] for k, v in got.items()}, {"a1": "ERROR", "a2": "ERROR", "a3": "ERROR"}, out)
        self.assertIn("tree is not clean", got["a1"][1])
        self.assertIn("not run", got["a2"][1])
        self.assertIn("not run", got["a3"][1])
        self.assertEqual(code, 1)
        self.assertEqual(len(fake.mutated_calls()), 2)  # only a1's pair of runs; a2 and a3 never started
        self.assertEqual(self.read("src/a.py"), BASE_FILES["src/a.py"].encode())  # the mutated file is restored anyway

    def test_a_run_that_changes_another_tracked_file_is_an_error(self):  # T10
        def policy(py, mods, mutated):
            if mutated:
                self.put("docs/readme.txt", "changed\n")
            return PASS
        self.repo()
        code, out, err, fake = self.go(Fake(self.root, policy))
        self.assertEqual(verdicts(out), {"i1": "ERROR", "i2": "ERROR"}, out)
        self.assertIn("tree is not clean", lines_of(out)["i1"][1])
        self.assertEqual(code, 1)

    def test_a_dirty_tree_at_the_start_runs_nothing(self):  # T10
        self.repo()
        self.put("docs/readme.txt", "dirty\n")
        fake = Fake(self.root)
        code, out, err = self.call(self.argv(), execute=fake)
        self.assertEqual(code, 1, out)
        self.assertRegex(out, r"(?m)^ERROR tree: .*not clean")
        self.assertEqual(fake.calls, [])
        self.assertEqual(verdicts(out), {})

    def test_an_untracked_file_at_the_start_runs_nothing(self):  # T10: --untracked-files=all
        self.repo()
        self.put("deep/er/file.txt", "x\n")
        fake = Fake(self.root)
        code, out, err = self.call(self.argv(), execute=fake)
        self.assertEqual(code, 1, out)
        self.assertEqual(fake.calls, [])

    def test_a_baseline_that_dirties_the_tree_stops_before_any_mutation(self):  # T10
        self.repo()

        def policy(py, mods, mutated):
            self.put("litter.txt", "x")
            return PASS
        code, out, err, fake = self.go(Fake(self.root, policy))
        self.assertEqual(code, 1, out)
        self.assertEqual(verdicts(out), {"i1": "ERROR", "i2": "ERROR"}, out)
        self.assertEqual(fake.mutated_calls(), [])

    def test_the_head_must_be_the_checkout(self):  # T11 head
        self.repo()
        git(self.root, "checkout", "-q", "main")
        fake = Fake(self.root)
        code, out, err = self.call(self.argv(), execute=fake)
        self.assertEqual(code, 1, out)
        self.assertRegex(out, r"(?m)^ERROR head: ")
        self.assertEqual(fake.calls, [])


# ---- T11: change detection ----------------------------------------------------------------------------------------
class ChangeTest(Fx):
    def plan_out(self, **kw):
        code, out, err = self.call(self.argv("plan", **kw))
        self.assertEqual(err, "")
        return code, out

    def ids(self, out):
        return sorted(ln.split()[1] for ln in out.splitlines() if ln.startswith("  "))

    def reasons(self, out):
        return {ln.split()[1]: " ".join(ln.split()[2:]) for ln in out.splitlines() if ln.startswith("  ")}

    def test_added_table_runs_all_its_ids(self):  # T11
        self.repo()
        code, out = self.plan_out()
        self.assertEqual((code, self.ids(out)), (0, ["i1", "i2"]), out)
        self.assertEqual(self.reasons(out), {"i1": "RUN full", "i2": "RUN full"})

    def test_modified_table_runs_all_its_ids(self):  # T11
        self.repo({}, base_extra={TABLE: SIMPLE})
        git(self.root, "checkout", "-q", "-b", "mod")
        self.put(TABLE, table(dict(SIMPLE_M, i3=("src/b.py", "'one'", "'1'")), dict(SIMPLE_KILL, i3=("tests.test_b",))))
        head = commit_all(self.root, "modify")
        code, out = self.plan_out(head=head)
        self.assertEqual((code, self.ids(out)), (0, ["i1", "i2", "i3"]), out)  # the unchanged ids run again too
        self.assertEqual(set(self.reasons(out).values()), {"RUN full"})

    def test_renamed_table_runs_under_its_new_name(self):  # T11
        self.repo({}, base_extra={".strict-delivery/mutants/OLD.py": SIMPLE})
        git(self.root, "checkout", "-q", "-b", "ren")
        git(self.root, "mv", ".strict-delivery/mutants/OLD.py", ".strict-delivery/mutants/NEW.py")
        head = commit_all(self.root, "rename")
        code, out = self.plan_out(head=head)
        self.assertEqual((code, self.ids(out)), (0, ["i1", "i2"]), out)
        self.assertIn(".strict-delivery/mutants/NEW.py", out)
        self.assertNotIn("OLD.py", out)
        self.assertEqual(set(self.reasons(out).values()), {"RUN full"})  # the new name is an added table

    def test_deleted_table_runs_nothing(self):  # T11
        self.repo({}, base_extra={TABLE: SIMPLE})
        git(self.root, "checkout", "-q", "-b", "del")
        git(self.root, "rm", "-q", TABLE)
        head = commit_all(self.root, "delete")
        code, out = self.plan_out(head=head)
        self.assertEqual((code, self.ids(out)), (0, []), out)

    def test_no_table_at_the_head_plans_no_part_and_a_run_of_one_part_is_refused(self):  # T11 (edited on purpose, CImut T2)
        self.repo({"docs/other.txt": "x\n"})
        path = os.path.join(self.tmp, "github_output")
        code, out, err = self.call(self.argv("plan"), env={"GITHUB_OUTPUT": path})
        self.assertEqual((code, err), (0, ""), out)
        self.assertIn("ci_mutants: plan mode full sample 25 %: 0 to run, 0 proven, 0 not sampled, 0 parts", out)
        with open(path, encoding="utf-8") as fh:
            self.assertEqual(fh.read(), "parts=0\nmatrix=[0]\n")
        fake = Fake(self.root)
        code, out, err = self.call(self.argv(), execute=fake)
        self.assertEqual((code, fake.calls), (1, []), out)
        self.assertIn("ERROR plan: --parts 1 but the plan has 0 parts", out)

    def test_an_unchanged_table_runs_in_full_mode(self):  # T11 (edited on purpose, CImut Q1: every id of every table runs)
        self.repo({}, base_extra={TABLE: SIMPLE}, head_extra={"docs/other.txt": "y\n"})
        code, out = self.plan_out()
        self.assertEqual((code, self.reasons(out)), (0, {"i1": "RUN full", "i2": "RUN full"}), out)
        code, out, err, fake = self.go()
        self.assertEqual((code, sorted(verdicts(out))), (0, ["i1", "i2"]), out)

    def test_whitespace_only_change_still_runs(self):  # T11
        self.repo({}, base_extra={TABLE: SIMPLE})
        git(self.root, "checkout", "-q", "-b", "ws")
        self.put(TABLE, SIMPLE + "\n\n")
        head = commit_all(self.root, "whitespace")
        code, out = self.plan_out(head=head)
        self.assertEqual(self.ids(out), ["i1", "i2"], out)
        self.assertEqual(set(self.reasons(out).values()), {"RUN full"})

    def test_missing_or_unrelated_base_fails_closed(self):  # T11
        self.repo()
        for base in ("nosuchbranch", "origin/main", "0" * 40):
            with self.subTest(base):
                fake = Fake(self.root)
                code, out, err = self.call(self.argv(base=base), execute=fake)
                self.assertEqual(code, 1, out)
                self.assertRegex(out, r"(?m)^ERROR base %s: " % re.escape(base))
                self.assertEqual(fake.calls, [])
        tree = subprocess.run(["git", "-C", self.root, "mktree"], input=b"", stdout=subprocess.PIPE, check=True).stdout.strip()
        orphan = git(self.root, "commit-tree", tree.decode(), "-m", "unrelated")
        git(self.root, "branch", "unrelated", orphan)
        fake = Fake(self.root)
        code, out, err = self.call(self.argv(base="unrelated"), execute=fake)
        self.assertEqual(code, 1, out)
        self.assertRegex(out, r"(?m)^ERROR base unrelated: .*history")
        self.assertEqual(fake.calls, [])
        for mode in ("pr", "full"):  # the plan refuses the same, in both modes that read a base
            code, out, err = self.call(self.argv("plan", base="nosuchbranch", mode=mode))
            self.assertEqual(code, 1, (mode, out))
            self.assertRegex(out, r"(?m)^ERROR base nosuchbranch: ")

    def test_the_diff_is_against_the_merge_base_not_the_base_tip(self):  # T11 (CImut Q1: mode pr; mode full reads no diff any more)
        self.repo({}, base_extra={TABLE: SIMPLE})
        git(self.root, "checkout", "-q", "main")
        self.put("src/a.py", BASE_FILES["src/a.py"].replace("a + b", "a + b + 0"))
        commit_all(self.root, "main moves on")  # main changes i1's target after the fork; the head does not
        git(self.root, "checkout", "-q", "feature")
        with mock.patch.object(ci_mutants, "sample", lambda ids, seed, percent: []):
            code, out = self.plan_out(head=git(self.root, "rev-parse", "HEAD"), mode="pr")
            self.assertEqual((code, self.reasons(out)), (0, {"i1": "NOT_SAMPLED", "i2": "NOT_SAMPLED"}), out)
            self.put("src/a.py", BASE_FILES["src/a.py"].replace("a + b", "a + b + 1"))  # the head itself changes the line
            code, out = self.plan_out(head=commit_all(self.root, "head changes it"), mode="pr")
        self.assertEqual((code, self.reasons(out)), (0, {"i1": "RUN guard changed", "i2": "NOT_SAMPLED"}), out)

    def git_says(self, word, result):
        """A ``subprocess.run`` that answers every git command naming ``word`` with ``result`` (code, stdout)."""
        real = subprocess.run

        def fake(cmd, *a, **kw):
            if word in cmd:
                return subprocess.CompletedProcess(cmd, result[0], result[1], b"")
            return real(cmd, *a, **kw)
        return mock.patch.object(ci_mutants.subprocess, "run", fake)

    def test_a_merge_base_that_git_succeeds_with_but_cannot_print_is_refused(self):  # T11: fail closed on either operand
        self.repo()
        for mode in ("pr", "full"):
            for text in (b"not-a-sha\n", b"", b"A" * 40 + b"\n", b"a" * 39 + b"\n"):
                with self.subTest((mode, text)), self.git_says("merge-base", (0, text)):
                    code, out, err = self.call(self.argv("plan", mode=mode))
                    self.assertEqual(code, 1, out)
                    self.assertRegex(out, r"(?m)^ERROR base main: is missing or shares no history with the head$")

    def test_a_table_that_changes_its_file_type_is_read_and_refused_as_a_table(self):  # T11: a type change is read as the table it is
        self.repo({}, base_extra={TABLE: SIMPLE})
        git(self.root, "checkout", "-q", "-b", "type")
        git(self.root, "rm", "-q", TABLE)
        os.makedirs(os.path.dirname(os.path.join(self.root, TABLE)), exist_ok=True)  # (git rm removed the empty directory)
        os.symlink("elsewhere", os.path.join(self.root, TABLE))
        head = commit_all(self.root, "typechange")
        code, out, err = self.call(self.argv("plan", head=head))
        self.assertEqual(code, 1, out)
        self.assertRegex(out, r"(?m)^ERROR table %s: is not a regular file" % re.escape(TABLE))

    def test_a_base_with_u1fae8_is_refused_whole_in_mode_full(self):  # row 0b (CImut Q1 fix 1, U1; green on the parent too)
        self.repo()
        for base, shown in (("main\U0001fae8", "'main\\U0001fae8'"), ("\U0001fae8", "'\\U0001fae8'")):  # shown: quoted ascii escapes
            with self.subTest(base):
                fake = Fake(self.root)
                code, out, err = self.call(self.argv("plan", base=base, mode="full"), execute=fake)
                self.assertEqual((code, out, fake.calls), (2, "", []))
                self.assertEqual(err, "ci_mutants: refused: --base needs a branch or ref name (letters, digits, _ . / -, no .., "
                                      "not starting with - or a dot-dot), got " + shown + "\n")

    def test_option_like_refs_are_refused_before_git_runs(self):  # T11: never passed through to git as an option
        self.repo()
        for base in ("--output=x", "-x", "a b", "a;b", "", "a\nb", "a..b", "@{u}", "a:b"):
            with self.subTest(base):
                code, out, err = self.call(self.argv(base=base))
                self.assertEqual((code, out), (2, ""), err)
                self.assertTrue(err.startswith("ci_mutants: refused: --base "), err)


# ---- T12: split, the parts of a run and the command line ----------------------------------------------------------
class SplitTest(Fx):
    def test_function_properties(self):  # T12
        for parts in range(1, 9):
            for n in list(range(0, 30)) + [101, 500]:
                items = [("t%d" % (i % 3), "id%04d" % i) for i in range(n)]
                got = ci_mutants.split(items, parts)
                self.assertEqual(len(got), parts)
                flat = [x for part in got for x in part]
                self.assertEqual(sorted(flat), sorted(items), (parts, n))  # union is the set
                self.assertEqual(len(flat), len(set(flat)), (parts, n))  # no id twice
                sizes = [len(p) for p in got]
                self.assertLessEqual(max(sizes) - min(sizes), 1, (parts, n, sizes))
                self.assertEqual(sizes, sorted(sizes, reverse=True))  # the larger parts come first

    def test_deterministic_from_the_sorted_ids_only(self):  # T12
        items = [("CI9.py", "b"), ("CI9.py", "a"), ("CI1.py", "z"), ("CI1.py", "a"), ("CI5.py", "m")]
        want = ci_mutants.split(sorted(items), 2)
        self.assertEqual(ci_mutants.split(items, 2), want)
        self.assertEqual(ci_mutants.split(list(reversed(items)), 2), want)
        self.assertEqual(want, [[("CI1.py", "a"), ("CI1.py", "z"), ("CI5.py", "m")], [("CI9.py", "a"), ("CI9.py", "b")]])

    def test_run_takes_its_own_slice(self):  # T12 (edited on purpose, CImut T2: the plan holds the part count)
        self.repo()
        self.ipp = 1  # two ids to run, one per part: two parts
        code, out, err, fake = self.go(parts=2, part=2)
        self.assertEqual(verdicts(out), {"i2": "SURVIVED"}, out)
        self.assertEqual({c[1] for c in fake.calls}, {("tests.test_b",)})  # only its modules, baseline included
        self.assertIn("ci_mutants: part 2 of 2: 1 mutants", out)

    NUMBER_OPTIONS = (("plan", ("--pr",)), ("run", ("--pr", "--parts", "--part", "--timeout")), ("summary", ("--pr", "--parts")))
    BAD_NUMBERS = ["0", "-1", "+5", " 5", "5 ", "5\n", "5.0", "0x5", "٥", "５", "\U0001fae8", "5\U0001fae8", "", "05",
                   "1000000", "5_0", "--part", "9" * 4300, "9" * 4301]

    def argv_with(self, cmd, option, text, mode="pr"):
        argv = self.argv(cmd, mode=mode, extra=[] if cmd != "run" else ["--timeout", "5"])
        argv[argv.index(option) + 1] = text
        return argv

    def test_refused_numbers_exit_two(self):  # T12 rows 0a, 0b, 2: every option x every bad text, generated
        self.repo()
        for cmd, options in self.NUMBER_OPTIONS:
            for option in options:
                for text in self.BAD_NUMBERS:
                    if cmd == "summary" and option == "--parts" and text == "0":
                        continue  # the one valid zero
                    with self.subTest((cmd, option, text[:12], len(text))):
                        code, out, err = self.call(self.argv_with(cmd, option, text))
                        self.assertEqual((code, out), (2, ""), err)
                        self.assertTrue(err.startswith("ci_mutants: refused: %s needs a whole number from " % option), err)
                        self.assertEqual(err.count("\n"), 1)

    def test_the_valid_number_ranges(self):  # T12 row 2: the edges of each range are accepted
        self.repo()
        for option, text in (("--pr", "1"), ("--pr", "999999")):
            code, out, err = self.call(self.argv_with("plan", option, text))
            self.assertEqual((code, err), (0, ""), (option, text))
        code, out, err = self.call(self.argv_with("summary", "--parts", "0"), env={})  # summary: --parts 0 is read
        self.assertNotEqual(code, 2, err)
        self.assertEqual(err, "")
        for text, ok in (("20", True), ("21", False), ("100", False)):
            code, out, err = self.call(self.argv_with("summary", "--parts", text))
            self.assertEqual(code == 2, not ok, (text, err))
        for option, text in (("--timeout", "1"), ("--timeout", "999999")):
            code, out, err = self.call(self.argv_with("run", option, text), execute=Fake(self.root))
            self.assertNotEqual(code, 2, (option, text, err))

    def test_parts_zero_is_refused_by_run_and_above_the_maximum_by_both(self):  # T12 row 2
        self.repo()
        for text, want in (("0", "from 1 to 20"), ("21", "from 1 to 20")):
            code, out, err = self.call(self.argv_with("run", "--parts", text))
            self.assertEqual((code, out), (2, ""), text)
            self.assertIn("--parts needs a whole number " + want, err)
        code, out, err = self.call(self.argv_with("summary", "--parts", "21"))
        self.assertEqual((code, out), (2, ""))
        self.assertIn("--parts needs a whole number from 0 to 20", err)
        code, out, err = self.call(self.argv("run", part=3, parts=2))
        self.assertEqual((code, out), (2, ""))
        self.assertIn("--part 3 is past --parts 2", err)

    def test_the_mode_rules(self):  # T12 row 1: --base and --pr required or refused by the mode, in every command
        self.repo()
        for cmd in ("plan", "run", "summary"):
            tail = [] if cmd == "plan" else ["--parts", "1"] + (["--part", "1"] + PYTHONS if cmd == "run" else [])
            head = [cmd, "--head", self.head]
            for mode, base, pr, needle in (
                    ("pr", True, False, "--pr is required for --mode pr"), ("pr", False, True, "--base is required for --mode pr"),
                    ("full", False, False, "--base is required for --mode full"),
                    ("full", True, True, "--pr is refused for --mode full"),
                    ("push", True, False, "--base is refused for --mode push"),
                    ("push", False, True, "--pr is refused for --mode push"),
                    ("push", True, True, "refused for --mode push")):
                with self.subTest((cmd, mode, base, pr)):
                    argv = head + ["--mode", mode] + (["--base", "main"] if base else []) + (["--pr", "5"] if pr else []) + tail
                    code, out, err = self.call(argv)
                    self.assertEqual((code, out), (2, ""), err)
                    self.assertIn(needle, err)
            for mode, extra in (("pr", ["--base", "main", "--pr", "5"]), ("full", ["--base", "main"]), ("push", [])):
                with self.subTest((cmd, mode, "accepted")):
                    code, out, err = self.call(head + ["--mode", mode] + extra + tail, execute=Fake(self.root))
                    self.assertNotEqual(code, 2, err)
            for bad in ("PR", "", "pr ", "all", "push\n", "\U0001fae8"):
                code, out, err = self.call(head + ["--mode", bad, "--base", "main", "--pr", "5"] + tail)
                self.assertEqual((code, out), (2, ""), bad)
                self.assertIn("ci_mutants: refused: --mode needs pr, full or push, got ", err)
            code, out, err = self.call(head + ["--base", "main"] + tail)  # no --mode at all
            self.assertEqual((code, out), (2, ""))
            self.assertIn("--mode is required", err)

    def test_the_split_command_is_retired(self):  # T12 row 1
        self.repo()
        for argv in (["split", "--base", "main", "--head", self.head, "--parts", "1", "--part", "1"],
                     ["split", "--head", self.head, "--mode", "full", "--base", "main", "--parts", "1", "--part", "1"]):
            code, out, err = self.call(argv)
            self.assertEqual((code, out), (2, ""))
            self.assertIn("unknown command 'split'", err)

    def test_other_refused_arguments(self):  # T12 like ci_shards
        self.repo()
        for argv, needle in (([], "usage"), (["nosuch"], "unknown command"),
                             (["plan", "--mode", "push"], "--head is required"),
                             (["plan", "--head", self.head, "--head", self.head, "--mode", "push"], "given twice"),
                             (["plan", "--bogus", "1"], "unknown argument"), (["plan", "--head"], "needs a value"),
                             (["plan", "--head", "x" * 40, "--mode", "push"], "--head needs"),
                             (["plan", "--head", "A" * 40, "--mode", "push"], "--head needs"),
                             (["plan", "--head", "a" * 41, "--mode", "push"], "--head needs"),
                             (["plan", "--head", self.head, "--mode", "push", "--parts", "1"], "unknown argument"),
                             (["summary", "--head", "a" * 40, "--mode", "push", "--parts", "1", "--part", "1"], "unknown argument"),
                             (["run", "--head", self.head, "--mode", "push", "--parts", "1"], "--part is required"),
                             (["summary", "--head", self.head, "--mode", "push"], "--parts is required"),
                             (["run", "--head", self.head, "--mode", "push", "--parts", "1", "--part", "1"], "two --python")):
            code, out, err = self.call(argv)
            self.assertEqual((code, out), (2, ""), argv)
            self.assertIn(needle, err, argv)
            self.assertEqual(err.count("\n"), 1, err)

    def test_run_arguments_python_and_timeout(self):  # T12
        self.repo()
        base = ["run", "--head", self.head, "--mode", "full", "--base", "main", "--parts", "1", "--part", "1"]
        for extra, needle in (([], "--python"), (["--python", "3.9=" + PY39], "two --python"),
                              (["--python", "3.9=" + PY39, "--python", "3.9=" + PY313], "twice"),
                              (["--python", "3.9=relative/py", "--python", "3.13=" + PY313], "absolute"),
                              (["--python", "3.9", "--python", "3.13=" + PY313], "LABEL=PATH"),
                              (["--python", "=" + PY39, "--python", "3.13=" + PY313], "LABEL=PATH"),
                              (["--python", "a b=" + PY39, "--python", "3.13=" + PY313], "LABEL=PATH"),
                              (PYTHONS + ["--timeout", "0"], "--timeout needs"), (PYTHONS + ["--timeout", "1e3"], "--timeout needs")):
            code, out, err = self.call(base + extra)
            self.assertEqual((code, out), (2, ""), extra)
            self.assertIn(needle, err, extra)

    def test_the_command_line_entry_point(self):  # T12: python -m tests.ci_mutants, refusal exits 2
        p = subprocess.run([sys.executable, "-m", "tests.ci_mutants", "plan", "--head", "a" * 40, "--mode", "push", "--pr", "5"],
                           cwd=REPO, stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True)
        self.assertEqual((p.returncode, p.stdout), (2, ""))
        self.assertIn("ci_mutants: refused: --pr is refused for --mode push", p.stderr)


# ---- T13: summary -------------------------------------------------------------------------------------------------
PROVEN_AT = "PROVEN at " + "a" * 40  # what the seam _stale returns for a proven id
PROVEN_TEXT = "PROVEN | at " + "a" * 40  # what the plan and the summary print for it (CImut T3)


class SummaryTest(Fx):
    IDS = ["s%d" % i for i in range(1, 7)]
    ipp = 3  # six ids, three per part: two parts

    def setup_repo(self):
        m = {i: ("src/a.py", "a + b", "a - b") for i in self.IDS}
        self.repo({TABLE: table(m, {i: ("tests.test_a",) for i in self.IDS})})

    def env(self, plan, run, lines):
        env = {}
        if plan is not None:
            env["MUTANT_PLAN_RESULT"] = plan
        if run is not None:
            env["MUTANT_RESULT"] = run
        for k, text in enumerate(lines, 1):
            if text is not None:
                env["MUTANT_LINES_%d" % k] = wire(text)  # (edited on purpose, CI30.T: the lines are in the job-output form)
        return env

    def summary(self, plan, run, lines, parts=2, **kw):
        return self.call(self.argv("summary", parts=parts, **kw), env=self.env(plan, run, lines))

    def split_lines(self, verdicts_by_id=None):
        """The lines the two parts would print, with the verdict of ``verdicts_by_id`` for the ids named in it."""
        verdicts_by_id = verdicts_by_id or {}
        parts = ci_mutants.split([(TABLE, i) for i in self.IDS], 2)
        out = []
        for part in parts:
            out.append("\n".join("%s: %s | %s" % (i, verdicts_by_id.get(i, "KILLED"), "budget" if verdicts_by_id.get(i) == "NOT_RUN"
                                                  else "3.9 Ran 3 tests FAILED ; 3.13 Ran 3 tests FAILED") for _, i in part))
        return out

    def encoded_summary(self, verdicts_by_id=None):
        """The summary of the lines of ``split_lines`` with each part encoded by ``_encode_lines``, as ``run`` writes it."""
        env = {"MUTANT_PLAN_RESULT": "success", "MUTANT_RESULT": "success"}
        for k, text in enumerate(self.split_lines(verdicts_by_id), 1):
            env["MUTANT_LINES_%d" % k] = ci_mutants._encode_lines(text.split("\n"))
        return self.call(self.argv("summary", parts=2), env=env)

    def test_not_run_line_grammar(self):  # CI30.4b part 1, rows 6.1-6.5 and 7.1 (K2)
        self.assertEqual(ci_mutants.VERDICTS, ("KILLED", "SURVIVED", "SPLIT", "NOT_APPLIED", "TIMEOUT", "ERROR", "NOT_RUN"))
        for text in ("a: NOT_RUN | budget", "a: NOT_RUN | other text", "a: NOT_RUN | ~ !}", "a: NOT_RUN"):  # 6.1, 6.2, 6.3
            with self.subTest(text):
                m = ci_mutants.LINE.fullmatch(text)
                self.assertIsNotNone(m, text)
                self.assertEqual(m.group(2), "NOT_RUN")
        for text in ("a: NOT_RUNX | budget", "a: not_run | budget", "a: NOT RUN | budget", "a: NOT_RUN_ | budget",  # 6.4
                     "a: NOT_RUN | \U0001e030", "a: NOT_RUN | \x7f", "a: NOT_RUN | \xe9", "a: NOT_RUN | x\ny"):  # 7.1: not printable ASCII
            with self.subTest(text):
                self.assertIsNone(ci_mutants.LINE.fullmatch(text), text)
        for verdict in ci_mutants.VERDICTS:  # 6.5: every verdict with ``| budget`` (the six that were there before: as today)
            with self.subTest(verdict):
                self.assertIsNotNone(ci_mutants.LINE.fullmatch("a: %s | budget" % verdict), verdict)

    def proofs(self, out):
        """The ids of the PROOF lines of ``out``, in order."""
        return [ln.split()[2] for ln in out.splitlines() if ln.startswith("PROOF ")]

    def test_summary_fails_on_not_run(self):  # CI30.4b part 1, rows 5.1-5.4 and 7.1 (K2); every part is encoded by _encode_lines
        self.setup_repo()
        code, out, err = self.encoded_summary()  # 5.4: no NOT_RUN line; the summary is today's (the hand-written ``wire`` path)
        self.assertEqual((code, err), (0, ""), out)
        self.assertEqual((code, out, err), self.summary("success", "success", self.split_lines()))
        self.assertEqual(out.splitlines()[0], "ci_mutants: summary: 6 mutants: KILLED 6")
        self.assertNotIn("NOT_RUN", out)
        every = self.proofs(out)
        self.assertEqual(every, self.IDS)
        for label, not_run, fails in (
                ("5.1 one NOT_RUN line", ["s3"], ["FAIL job 1: 1 NOT_RUN ids: s3"]),
                ("5.2 NOT_RUN beside KILLED, in the second part", ["s5", "s6"], ["FAIL job 2: 2 NOT_RUN ids: s5, s6"]),
                ("5.3 NOT_RUN in two parts", ["s1", "s3", "s5"], ["FAIL job 1: 2 NOT_RUN ids: s1, s3", "FAIL job 2: 1 NOT_RUN ids: s5"])):
            with self.subTest(label):
                code, out, err = self.encoded_summary({i: "NOT_RUN" for i in not_run})
                self.assertEqual((code, err), (1, ""), out)
                lines = out.splitlines()
                self.assertEqual([ln for ln in lines if "NOT_RUN ids" in ln], fails)  # NOT_RUN ids named in the FAIL line, with its part and count
                self.assertEqual([ln for ln in lines if ln.startswith("FAIL")], fails)  # nothing else fails (no unreadable line, no missing line)
                self.assertEqual(lines[0], "ci_mutants: summary: 6 mutants: KILLED %d, NOT_RUN %d" % (6 - len(not_run), len(not_run)))
                self.assertEqual(lines[-1], "ci_mutants: summary FAILED (%d problems)" % len(fails))
                self.assertEqual(self.proofs(out), [i for i in every if i not in not_run])  # the KILLED ids as today; no PROOF line for a NOT_RUN id
        code, out, err = self.summary("success", "success", ["s1: NOT_RUN | \U0001e030\ns2: KILLED | x\ns3: KILLED | x",
                                                                self.split_lines()[1]])  # 7.1: the text is not ASCII
        self.assertEqual((code, err), (1, ""), out)
        self.assertIn("FAIL job 1: undecodable lines (not ASCII)", out.splitlines())
        self.assertNotIn("NOT_RUN ids", out)

    def test_all_killed_and_survived_passes_and_lists_survivors(self):  # T13
        self.setup_repo()
        a, b = self.split_lines({"s2": "SURVIVED", "s5": "SPLIT"})
        code, out, err = self.summary("success", "success", [a, b])
        self.assertEqual(code, 0, out)
        self.assertRegex(out, r"(?m)^survivor: s2 ")
        self.assertRegex(out, r"(?m)^split: s5 ")
        self.assertIn("6 mutants: KILLED 4, SURVIVED 1, SPLIT 1", out)

    def test_each_failing_verdict_fails(self):  # T13
        self.setup_repo()
        for verdict in ("NOT_APPLIED", "TIMEOUT", "ERROR"):
            with self.subTest(verdict):
                a, b = self.split_lines({"s3": verdict})
                code, out, err = self.summary("success", "success", [a, b])
                self.assertEqual(code, 1, out)
                self.assertRegex(out, r"(?m)^FAIL s3: %s" % verdict)

    def test_a_plan_job_that_did_not_succeed_fails(self):  # T13 row 15
        self.setup_repo()
        a, b = self.split_lines()
        for result in ("failure", "cancelled", "skipped", "", "SUCCESS", "success ", "neutral"):
            with self.subTest(result):
                code, out, err = self.summary(result, "success", [a, b])
                self.assertEqual(code, 1, out)
                self.assertRegex(out, r"(?m)^FAIL MUTANT_PLAN_RESULT: result %s, want success" % re.escape(repr(result)))
        code, out, err = self.summary(None, "success", [a, b])
        self.assertEqual(code, 1, out)
        self.assertRegex(out, r"(?m)^FAIL MUTANT_PLAN_RESULT: no result")

    def test_a_matrix_job_that_did_not_succeed_fails_when_parts_are_planned(self):  # T13 row 15
        self.setup_repo()
        a, b = self.split_lines()
        for result in ("failure", "cancelled", "skipped", "", "SUCCESS", "success ", "neutral"):
            with self.subTest(result):
                code, out, err = self.summary("success", result, [a, b])
                self.assertEqual(code, 1, out)
                self.assertRegex(out, r"(?m)^FAIL MUTANT_RESULT: result %s, want success" % re.escape(repr(result)))
        code, out, err = self.summary("success", None, [a, b])
        self.assertEqual(code, 1, out)
        self.assertRegex(out, r"(?m)^FAIL MUTANT_RESULT: no result")

    def test_a_crashed_part_with_no_lines_fails_on_both_counts(self):  # T13
        self.setup_repo()
        a, b = self.split_lines()
        code, out, err = self.summary("success", "failure", [a, None])
        self.assertEqual(code, 1, out)
        self.assertRegex(out, r"(?m)^FAIL MUTANT_RESULT: result 'failure'")
        self.assertRegex(out, r"(?m)^FAIL s4: no line")

    def test_missing_duplicated_and_unknown_lines_fail(self):  # T13
        self.setup_repo()
        a, b = self.split_lines()
        missing = "\n".join(a.splitlines()[:-1])
        code, out, err = self.summary("success", "success", [missing, b])
        self.assertEqual(code, 1, out)
        self.assertRegex(out, r"(?m)^FAIL s3: no line")
        code, out, err = self.summary("success", "success", [a + "\n" + b.splitlines()[0], b])  # across jobs
        self.assertEqual(code, 1, out)
        self.assertRegex(out, r"(?m)^FAIL s4: 2 lines")
        code, out, err = self.summary("success", "success", [a + "\n" + a.splitlines()[0], b])  # inside one job
        self.assertEqual(code, 1, out)
        self.assertRegex(out, r"(?m)^FAIL s1: 2 lines")
        code, out, err = self.summary("success", "success", [a + "\nghost: KILLED | x", b])
        self.assertEqual(code, 1, out)
        self.assertRegex(out, r"(?m)^FAIL ghost: unknown id")

    def test_an_unreadable_line_fails(self):  # T13
        self.setup_repo()
        a, b = self.split_lines()
        for junk in ("s1 KILLED", "s1: MAYBE | x", "s1:KILLED", ": KILLED", "::error::x", "killed: s1"):
            with self.subTest(junk):
                code, out, err = self.summary("success", "success", [a + "\n" + junk, b])
                self.assertEqual(code, 1, out)
                self.assertRegex(out, r"(?m)^FAIL job 1: unreadable line")
        code, out, err = self.summary("success", "success", [a + "\n\n", b])  # blank lines are not lines
        self.assertEqual(code, 0, out)

    def test_lines_above_the_planned_parts_must_be_empty(self):  # T13 row 15
        self.setup_repo()
        a, b = self.split_lines()
        code, out, err = self.summary("success", "success", [a, b, ""])
        self.assertEqual(code, 0, out)  # an empty key above N is fine
        for k in (3, 4, 20):
            with self.subTest(k):
                lines = [a, b] + [""] * (k - 3) + ["s1: KILLED | x"]
                code, out, err = self.summary("success", "success", lines)
                self.assertEqual(code, 1, out)
                self.assertRegex(out, r"(?m)^FAIL job %d: lines past the plan's 2 parts" % k)
                self.assertIn("ci_mutants: summary FAILED (1 problems)", out)  # the lines past the plan are not read as lines too

    def test_a_line_for_an_id_the_plan_did_not_run_fails(self):  # T13 row 15: PROVEN and NOT_SAMPLED ids are not run
        self.setup_repo()
        a, b = self.split_lines()
        pr = dict(mode="pr")
        code, out = self.call(self.argv("plan", **pr))[:2]
        skipped = [ln.split()[1] for ln in out.splitlines() if ln.endswith("NOT_SAMPLED")]
        self.assertEqual(len(skipped), 4, out)  # 25 % of 6 ids: 2 sampled, 4 not
        self.ipp = 1
        ran = [ln.split()[1] for ln in out.splitlines() if " RUN " in ln]
        lines = ["\n".join("%s: KILLED | x" % i for i in ran[:1]), "\n".join("%s: KILLED | x" % i for i in ran[1:])]
        code, out, err = self.summary("success", "success", lines, **pr)
        self.assertEqual(code, 0, out)
        lines[1] += "\n%s: KILLED | x" % skipped[0]
        code, out, err = self.summary("success", "success", lines, **pr)
        self.assertEqual(code, 1, out)
        self.assertRegex(out, r"(?m)^FAIL %s: unknown id \(the plan did not run it\)" % skipped[0])

    def test_the_parts_given_must_equal_the_plans(self):  # T13 row 15
        self.setup_repo()
        a, b = self.split_lines()
        for parts in (1, 3, 20):
            code, out, err = self.summary("success", "success", [a, b], parts=parts)
            self.assertEqual(code, 1, (parts, out))
            self.assertRegex(out, r"(?m)^FAIL plan: --parts %d but the plan has 2 parts" % parts)

    def test_proven_and_not_sampled_ids_are_listed_and_never_fail(self):  # T13 row 16
        self.setup_repo()
        proven = {"s1", "s2"}
        pr = dict(mode="pr")
        with mock.patch.object(ci_mutants, "_stale", lambda root, head, row, cache=None: PROVEN_AT if row.id in proven else "no proof"):
            code, out = self.call(self.argv("plan", **pr))[:2]
            ran = [ln.split()[1] for ln in out.splitlines() if " RUN " in ln]
            skipped = [ln.split()[1] for ln in out.splitlines() if ln.endswith("NOT_SAMPLED")]
            self.assertEqual(sorted(ran + skipped + sorted(proven)), self.IDS, out)  # every id is in exactly one state
            self.assertTrue(ran, out)
            self.ipp = 1
            lines = ["\n".join("%s: KILLED | x" % i for i in ran[:1]), "\n".join("%s: KILLED | x" % i for i in ran[1:])]
            code, out, err = self.summary("success", "success", lines, parts=min(len(ran), 2), **pr)
            self.assertEqual(code, 0, out)
        for ident in sorted(proven):
            self.assertIn("proven: %s (%s) %s" % (ident, TABLE, PROVEN_TEXT), out.splitlines())
        for ident in skipped:
            self.assertIn("not sampled: %s (%s) NOT_SAMPLED" % (ident, TABLE), out.splitlines())

    def test_no_tables_plans_nothing_and_the_matrix_job_must_be_skipped(self):  # T13 row 14, 15
        self.repo({"docs/x.txt": "x\n"})
        code, out, err = self.summary("success", "skipped", [], parts=0)
        self.assertEqual(code, 0, out)
        self.assertIn("ci_mutants: summary: no mutants to run (0 proven, 0 not sampled)", out)
        for plan, run, lines in (("success", "success", []), ("success", "failure", []), ("success", "cancelled", []),
                                 ("success", None, []), ("failure", "skipped", []), ("cancelled", "skipped", []),
                                 ("skipped", "skipped", []), (None, "skipped", []), ("success", "skipped", ["s1: KILLED | x"])):
            with self.subTest((plan, run, lines)):
                code, out, err = self.summary(plan, run, lines, parts=0)
                self.assertEqual(code, 1, out)
        code, out, err = self.summary("success", "skipped", [], parts=1)  # --parts must equal the plan's 0
        self.assertEqual(code, 1, out)

    def test_a_refused_table_fails_the_summary(self):  # T13
        self.repo({TABLE: "M = {}\n"})
        code, out, err = self.summary("success", "success", ["", ""])
        self.assertEqual(code, 1, out)
        self.assertRegex(out, r"(?m)^ERROR table %s" % re.escape(TABLE))

    def test_lines_that_forge_workflow_commands_are_not_echoed_as_commands(self):  # T13
        self.setup_repo()
        a, b = self.split_lines()
        code, out, err = self.summary("success", "success", [a + "\n::set-output name=x::y", b])
        self.assertEqual(code, 1, out)
        self.assertFalse([ln for ln in out.splitlines() if ln.startswith("::")], out)


# ---- GITHUB_OUTPUT ------------------------------------------------------------------------------------------------
class OutputFileTest(Fx):
    def test_run_writes_one_encoded_line(self):  # CI30.T row 5 (replaces test_lines_are_written_as_a_multiline_output)
        self.repo()
        path = os.path.join(self.tmp, "github_output")
        fake = Fake(self.root, killed_by_mutation)
        code, out, err = self.call(self.argv(), execute=fake, env={"GITHUB_OUTPUT": path})
        with open(path, encoding="utf-8") as fh:
            text = fh.read()
        m = re.fullmatch(r"lines_1=(zlib1:[A-Za-z0-9+/]*={0,2})\n", text)  # exactly one line, and no ``<<`` delimiter
        self.assertIsNotNone(m, text)
        self.assertNotIn("<<", text)
        decoded = "\n".join(unwire(m.group(1)))
        self.assertEqual(verdicts(decoded), {"i1": "KILLED", "i2": "KILLED"})
        self.assertEqual(sorted(decoded.splitlines()), sorted(ln for ln in out.splitlines() if LINE.match(ln)))  # the log keeps them
        # the summary accepts exactly that text
        env = {"MUTANT_PLAN_RESULT": "success", "MUTANT_RESULT": "success", "MUTANT_LINES_1": m.group(1)}
        code, out2, err = self.call(self.argv("summary"), env=env)
        self.assertEqual(code, 0, out2)

    def test_each_part_writes_its_own_key(self):  # T13 row 13 (edited on purpose, CI30.T: the one-line form)
        self.repo()
        self.ipp = 1
        for k in (1, 2):
            path = os.path.join(self.tmp, "github_output%d" % k)
            code, out, err = self.call(self.argv(parts=2, part=k), execute=Fake(self.root), env={"GITHUB_OUTPUT": path})
            self.assertEqual(code, 0, out)
            with open(path, encoding="utf-8") as fh:
                text = fh.read()
            m = re.fullmatch(r"lines_%d=(zlib1:[A-Za-z0-9+/]*={0,2})\n" % k, text)
            self.assertIsNotNone(m, text)
            got = unwire(m.group(1))
            self.assertEqual(len(got), 1, got)
            self.assertRegex(got[0], r"\Ai%d: SURVIVED \|[^\n]*\Z" % k)

    def test_the_writer_refuses_an_item_whose_third_value_is_not_exactly_false(self):  # CI30.T part 2, rows W.1 and W.2
        class Zero(int):  # (bool cannot be subclassed: an int subclass equal to 0 is the nearest member)
            pass
        path = os.path.join(self.tmp, "github_output")
        env = {"GITHUB_OUTPUT": path}
        for label, value, shown in (("True (the removed multi-line form)", True, "True"), ("0", 0, "0"), ("1", 1, "1"),
                                    ("None", None, "None"), ("an int subclass equal to 0", Zero(0), "0"), ("0.0", 0.0, "0.0"),
                                    ("an empty str", "", "''"), ("the str False", "False", "'False'"), ("an empty tuple", (), "()")):
            for where, items in (("only item", [("lines_1", "x", value)]), ("second item", [("a", "1", False), ("b", "2", value)])):
                with self.subTest((label, where)):
                    got = ci_mutants._write_output(env, items)
                    self.assertEqual(got, "output item %r: the third value must be exactly False (the multi-line form is not written), got %s"
                                     % (items[-1][0], shown))
                    self.assertFalse(os.path.exists(path))  # nothing written: not even the first, valid item
        got = ci_mutants._write_output({}, [("a", "1", True)])  # refused too when there is no GITHUB_OUTPUT (a caller's bug is not hidden)
        self.assertRegex(got, r"\Aoutput item 'a': the third value must be exactly False")
        self.assertEqual(ci_mutants._write_output(env, [("a", "1", False), ("b", "x=y", False)]), "")  # control: exactly False
        with open(path, encoding="utf-8") as fh:
            self.assertEqual(fh.read(), "a=1\nb=x=y\n")  # one line each, no delimiter form

    def test_an_unwritable_output_file_is_an_error(self):  # T10 fail closed
        self.repo()
        code, out, err = self.call(self.argv(), execute=Fake(self.root), env={"GITHUB_OUTPUT": os.path.join(self.tmp, "nodir", "x")})
        self.assertEqual(code, 1, out)
        self.assertRegex(out, r"(?m)^ERROR output: ")
        code, out, err = self.call(self.argv("plan"), env={"GITHUB_OUTPUT": os.path.join(self.tmp, "nodir", "x")})
        self.assertEqual(code, 1, out)
        self.assertRegex(out, r"(?m)^ERROR output: ")


# ---- Task CI30.T: the lines of a part reach the summary compressed (zlib + base64) ------------------------------------
def real_table_rows():
    """[(id, KILL modules)] of every table of this repository, read as text with ast (the literal assignments M and KILL)."""
    rows = []
    for _, text in repo_texts(ci_mutants.TABLE_DIR, suffix=".py"):
        found = {}
        for node in ast.parse(text).body:
            if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name) \
                    and node.targets[0].id in ("M", "KILL"):
                found[node.targets[0].id] = ast.literal_eval(node.value)
        for ident in sorted(found.get("M", {})):
            rows.append((ident, tuple(found.get("KILL", {}).get(ident, ()))))
    return rows


def module_test_ids(module, cache):
    """The ids ``tests.test<x>.<Class>.<method>`` of the test methods of a KILL module, read as text with ast ([] when the
    module file is not there or holds a non-ASCII name)."""
    if module not in cache:
        ids = []
        try:
            tree = ast.parse(repo_text("/".join(module.split(".")) + ".py"))
        except OSError:
            tree = ast.Module(body=[], type_ignores=[])
        for node in tree.body:
            if isinstance(node, ast.ClassDef):
                ids += ["%s.%s.%s" % (module, node.name, sub.name) for sub in node.body
                        if isinstance(sub, ast.FunctionDef) and sub.name.startswith("test")]
        cache[module] = [t for t in ids if t.isascii()]
    return cache[module]


class SeamStop(BaseException):
    """What a seam raises to show an exception that is not an Exception (like the group type of 3.11) is not swallowed."""


class TransportTest(Fx):
    IDS = ["s%d" % i for i in range(1, 7)]
    ipp = 3  # six ids, three per part: two parts
    PLAIN = "3.9 Ran 3 tests FAILED ; 3.13 Ran 3 tests FAILED"
    TESTS = "tests.test_a.T.test_add"
    DETAILS = (None, "plain", "tests")  # no detail at all, a detail without ``tests=``, a detail with it
    VERDICTS = ci_mutants.VERDICTS

    def setUp(self):
        super().setUp()
        self.repo({TABLE: table({i: ("src/a.py", "a + b", "a - b") for i in self.IDS}, {i: ("tests.test_a",) for i in self.IDS})})

    def line(self, ident, verdict, detail):
        return "%s: %s" % (ident, verdict) + {None: "", "plain": " | " + self.PLAIN, "tests": " | %s ; tests=%s" % (self.PLAIN, self.TESTS)}[detail]

    def plain_parts(self, pairs=None):
        """The plain text of the lines of the two parts: {id: verdict} (default every id KILLED), the ids of a part together."""
        pairs = pairs or {}
        return ["\n".join(self.line(i, pairs.get(i, "KILLED"), "plain") for _, i in part)
                for part in ci_mutants.split([(TABLE, i) for i in self.IDS], 2)]

    def summary(self, values, extra=None):
        env = {"MUTANT_PLAN_RESULT": "success", "MUTANT_RESULT": "success"}
        env.update({"MUTANT_LINES_%d" % k: v for k, v in enumerate(values, 1) if v is not None})
        env.update(extra or {})
        return self.call(self.argv("summary", parts=2), env=env)

    def test_lines_round_trip_generated(self):  # CI30.T row 1 (rows 1.1-1.11), seeded
        seed = 20261214
        rng = random.Random(seed)
        # 0, 1 and 160 lines (the plan's bound: IDS_PER_PART 8 x MAX_PARTS 20, the constants of tests/ci_mutants.py) are members
        sizes = [0, 1, 2, 3, 6, 8, 9, 159, 160] + [rng.randint(0, 160) for _ in range(30)]
        seen_verdicts, seen_details = set(), set()
        for case, size in enumerate(sizes):
            lines = []
            for i in range(size):
                verdict = self.VERDICTS[(i + case) % len(self.VERDICTS)] if case % 2 == 0 else rng.choice(self.VERDICTS)
                detail = self.DETAILS[(i + case) % 3] if case % 3 == 0 else rng.choice(self.DETAILS)
                seen_verdicts.add(verdict)
                seen_details.add(detail)
                lines.append(self.line("g%d" % i, verdict, detail))
            why = "seed=%d case=%d size=%d" % (seed, case, size)
            for line in lines:
                self.assertIsNotNone(ci_mutants.LINE.fullmatch(line), (why, line))
            encoded = ci_mutants._encode_lines(lines)
            self.assertIsNotNone(ci_mutants.ENCODED.fullmatch(encoded), why)
            self.assertNotIn("\n", encoded, why)
            self.assertEqual(ci_mutants._decode_lines(encoded), lines if lines else [""], why)  # 0 lines: the plan's [""]
            self.assertEqual(unwire(encoded), lines if lines else [""], why)  # the hand-written inverse agrees
            self.assertEqual(encoded, wire("\n".join(lines)) if lines else "zlib1:eNoDAAAAAAE=", why)  # (that literal: zlib of b"")
        self.assertEqual(seen_verdicts, set(self.VERDICTS))
        self.assertEqual(seen_details, set(self.DETAILS))

    def test_the_summary_of_the_encoded_lines_equals_the_summary_of_the_plain_lines(self):  # CI30.T row 1: "equals today's"
        rng = random.Random(20261215)
        cases = [dict(zip(self.IDS, self.VERDICTS[:6])), dict(zip(self.IDS, self.VERDICTS[1:]))]  # every verdict at least once (edited on purpose, CI30.4b part 1: seven verdicts, six ids)
        cases += [{i: rng.choice(self.VERDICTS) for i in self.IDS} for _ in range(12)]
        for case, verdict_of in enumerate(cases):
            blocks = ci_mutants.split([(TABLE, i) for i in self.IDS], 2)
            plain = ["\n".join(self.line(i, verdict_of[i], rng.choice(self.DETAILS)) for _, i in block) for block in blocks]
            got = self.summary([wire(t) for t in plain])
            # today's summary cut the text of a job at "\n" and read the lines: the same text through a decoder that only cuts
            with mock.patch.object(ci_mutants, "_decode_lines", lambda text: text.split("\n")):
                want = self.summary(plain)
            self.assertEqual(got, want, (case, plain))
            self.assertIn("ci_mutants: summary: 6 mutants: ", got[1])

    def test_an_encoded_empty_list_is_no_line_for_every_id(self):  # CI30.T row 1.1 through the summary
        code, out, err = self.summary([ci_mutants._encode_lines([]), wire("\n".join(self.plain_parts()[1:]))])
        self.assertEqual((code, err), (1, ""), out)
        for ident in self.IDS[:3]:
            self.assertIn("FAIL %s: no line" % ident, out.splitlines())
        self.assertNotIn("undecodable", out)

    def test_encoded_part_fits_the_shared_budget(self):  # CI30.T row 2: the real tables' ids and tests, seeded
        rows = real_table_rows()
        self.assertGreaterEqual(len(rows), 160)
        rng = random.Random(20261214)
        cache = {}

        def line_of(ident, modules):
            pool = sorted(t for m in modules for t in module_test_ids(m, cache))
            chosen = sorted(rng.sample(pool, min(len(pool), rng.randint(1, ci_proofs.MAX_TESTS))))
            return "%s: KILLED | 3.9 Ran %d tests FAILED ; 3.13 Ran %d tests FAILED ; tests=%s" % (
                ident, rng.randint(1, 3000), rng.randint(1, 3000), ",".join(chosen) or "-")
        lines = [line_of(ident, modules) for ident, modules in rng.sample(rows, 160)]
        for line in lines:
            self.assertIsNotNone(ci_mutants.LINE.fullmatch(line), line)
        encoded = ci_mutants._encode_lines(lines)
        self.assertLessEqual(len(encoded), (1 << 20) // 40, "160 lines encode to %d characters" % len(encoded))
        # and the whole run of the tables as they are: at most MAX_PARTS parts together stay below the shared 1 MiB
        every = {ident: line_of(ident, modules) for ident, modules in rows}
        blocks = ci_mutants.split([(TABLE, i) for i in every], ci_mutants.MAX_PARTS)
        sizes = [len(ci_mutants._encode_lines([every[i] for _, i in block])) for block in blocks]
        self.assertLessEqual(sum(sizes), 1 << 20, sizes)

    def stream(self, residue):
        """The zlib level 9 stream of one result line (a detail of 0 to 63 x's) whose length is ``residue`` mod 3: its base64 text has
        no padding sign of its own for 0, ``==`` for 1 and ``=`` for 2."""
        for pad in range(64):
            raw = zlib.compress(("s1: KILLED | " + "x" * pad).encode("ascii"), 9)
            if len(raw) % 3 == residue:
                return raw
        self.fail("no stream length is %d mod 3" % residue)

    def test_summary_refuses_undecodable_lines(self):  # CI30.T row 3 (rows 3.1-3.6, and the rest of the whole-text rule)
        good = wire("\n".join(self.plain_parts()[:1]))
        bomb = lambda n: "zlib1:" + base64.b64encode(zlib.compress(b"a" * n, 9)).decode("ascii")  # noqa: E731
        text = lambda data: "zlib1:" + base64.b64encode(data).decode("ascii")  # noqa: E731
        full = zlib.compress("\n".join(self.plain_parts()[:1]).encode("ascii"), 9)
        self.assertEqual(wire("\n".join(self.plain_parts()[:1])), text(full))  # the stream of the good text, which the cuts below start from
        # the unused bits of the last base64 character are zero in the text b64encode gives; one more makes the same bytes a second text
        alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"
        slack = []
        for residue in (1, 2):  # ``==`` (four unused bits) and ``=`` (two): QQ== and QR==
            plain = text(self.stream(residue))
            at = len(plain.rstrip("=")) - 1
            slack.append(plain[:at] + alphabet[alphabet.index(plain[at]) + 1] + plain[at + 1:])
            self.assertEqual(base64.b64decode(slack[-1][len("zlib1:"):]), self.stream(residue))  # the same bytes as the canonical text
        extra_pad = "base64: (not canonical|Excess padding not allowed)"  # 3.9 reaches the canonical check, 3.13 refuses the sign itself
        members = [
            ("Z.1 a stream cut 4 bytes before its end (truncated)", text(full[:-4]), "zlib: incomplete stream"),
            ("Z.1 a stream cut in half", text(full[:len(full) // 2]), "zlib: incomplete stream"),
            ("Z.2 a stream followed by abc (trailing data)", text(full + b"abc"), "zlib: trailing data"),
            ("Z.2 a stream followed by one zero byte", text(full + b"\0"), "zlib: trailing data"),
            ("Z.3 the empty payload", "zlib1:", "zlib: incomplete stream"),
            ("B.1 one padding sign after a complete group", text(self.stream(0)) + "=", extra_pad),
            ("B.1 two padding signs after a complete group", text(self.stream(0)) + "==", extra_pad),
            ("B.2 unused bits that are not zero (two padding signs)", slack[0], "base64: not canonical"),
            ("B.2 unused bits that are not zero (one padding sign)", slack[1], "base64: not canonical"),
            ("3.1 plain text lines (the old format)", self.plain_parts()[0], "not zlib1 base64 text"),
            ("3.2 bad base64: one data character", "zlib1:A", "base64: .+"),
            ("3.2 bad base64: a missing pad", "zlib1:AAA", "base64: .+"),
            ("3.3 base64 of bytes that are no zlib stream", "zlib1:" + base64.b64encode(b"hello world").decode("ascii"), "zlib: .+"),
            ("3.4 a zlib bomb, one byte over 8 MiB", bomb((8 << 20) + 1), "larger than 8 MiB"),
            ("3.4 a zlib bomb of 32 MiB", bomb(4 * (8 << 20)), "larger than 8 MiB"),
            ("3.5 non-ASCII decompressed bytes", wire("s1: KILLED | caf\xe9"), "not ASCII"),
            ("3.6 a trailing line break", good + "\n", "not zlib1 base64 text"),
            ("a leading space", " " + good, "not zlib1 base64 text"),
            ("a line break inside", good[:12] + "\n" + good[12:], "not zlib1 base64 text"),
            ("no prefix", good[len("zlib1:"):], "not zlib1 base64 text"),
            ("an upper-case prefix", "ZLIB1:" + good[len("zlib1:"):], "not zlib1 base64 text"),
            ("a padding sign inside", "zlib1:AA=A", "not zlib1 base64 text"),
            ("three padding signs", "zlib1:AAAA===", "not zlib1 base64 text"),
            ("a character outside the alphabet", "zlib1:AAA*", "not zlib1 base64 text"),
            ("the prefix of another format", "zlib2:" + good[len("zlib1:"):], "not zlib1 base64 text"),
        ]
        for label, bad, reason in members:
            for k in (1, 2):
                with self.subTest((label, k)):
                    values = [good, wire(self.plain_parts()[1])]
                    values[k - 1] = bad
                    code, out, err = self.summary(values)
                    self.assertEqual((code, err), (1, ""), (label, out))
                    self.assertRegex(out, r"(?m)^FAIL job %d: undecodable lines \(%s\)$" % (k, reason), (label, out))
                    other = ("s4", "s5", "s6") if k == 1 else ("s1", "s2", "s3")  # the other part is still read
                    for ident in other:
                        self.assertNotIn("FAIL %s: no line" % ident, out.splitlines(), label)
                    self.assertIn("ci_mutants: summary FAILED", out)

    def test_the_decoded_size_limit_is_exact(self):  # CI30.T row 3.4: 8 MiB itself is decoded, one byte more is refused
        job = lambda n: "zlib1:" + base64.b64encode(zlib.compress(b"a" * n, 9)).decode("ascii")  # noqa: E731
        code, out, err = self.summary([job(8 << 20), wire(self.plain_parts()[1])])
        self.assertEqual((code, err), (1, ""), out)  # the 8 MiB line is read, and is no result line
        self.assertRegex(out, r"(?m)^FAIL job 1: unreadable line ")
        self.assertNotIn("undecodable", out)
        code, out, err = self.summary([job((8 << 20) + 1), wire(self.plain_parts()[1])])
        self.assertRegex(out, r"(?m)^FAIL job 1: undecodable lines \(larger than 8 MiB\)$")
        self.assertNotIn("unreadable line", out)

    def test_padding_after_a_complete_group_is_refused_on_both_interpreters(self):  # CI30.T row 3.2 / B.1, a version difference
        text = "zlib1:" + base64.b64encode(self.stream(0)).decode("ascii")  # a stream whose length is a multiple of 3: no padding of its own
        self.assertFalse(text.endswith("="))
        # base64.b64decode(validate=True) accepts the extra sign on 3.9 (the canonical check refuses it) and refuses it itself from
        # binascii's strict mode on 3.13: the same refusal of the text, the reason of the interpreter's own check
        reason = "base64: Excess padding not allowed" if sys.version_info >= (3, 13) else "base64: not canonical"
        code, out, err = self.summary([text + "=", wire(self.plain_parts()[1])])
        self.assertEqual((code, err), (1, ""), out)
        self.assertRegex(out, r"(?m)^FAIL job 1: undecodable lines \(%s\)$" % re.escape(reason))
        code, out, err = self.summary([text, wire(self.plain_parts()[1])])  # without the extra sign it is read: the line is a result line
        self.assertNotIn("undecodable", out)

    def test_summary_empty_and_extra_parts(self):  # CI30.T row 4
        a, b = self.plain_parts()
        for label, first in (("empty", ""), ("missing", None)):  # 4.1: no lines for k <= N: every id of the part has no line
            with self.subTest(label):
                code, out, err = self.summary([first, wire(b)])
                self.assertEqual((code, err), (1, ""), out)
                lines = out.splitlines()
                for ident in ("s1", "s2", "s3"):
                    self.assertIn("FAIL %s: no line" % ident, lines)
                for ident in ("s4", "s5", "s6"):
                    self.assertNotIn("FAIL %s: no line" % ident, lines)
                self.assertNotIn("undecodable", out)
        for label, value in (("a valid encoding", wire(a)), ("text that is no encoding", "x"), ("the old format", a),
                             ("a bomb", "zlib1:" + base64.b64encode(zlib.compress(b"a" * ((8 << 20) + 1), 9)).decode("ascii"))):
            for k in (3, 4, 20):  # 4.2: any value for k > N is past the plan's parts, and is not decoded
                with self.subTest((label, k)):
                    values = [wire(a), wire(b)] + [""] * (k - 3) + [value]
                    code, out, err = self.summary(values)
                    self.assertEqual((code, err), (1, ""), out)
                    self.assertRegex(out, r"(?m)^FAIL job %d: lines past the plan's 2 parts$" % k)
                    self.assertIn("ci_mutants: summary FAILED (1 problems)", out)
                    self.assertNotIn("undecodable", out)
        code, out, err = self.summary([wire(a), wire(b), ""])  # an empty value above N is fine
        self.assertEqual((code, err), (0, ""), out)

    def test_transport_pc1_rows(self):  # CI30.T row 6: K1 (4300 and 4301 digits), K2 (U+1E030), K3 (the group type)
        good = wire(self.plain_parts()[1])
        for label, bad, reason in (("6.1 K1: 4301 base64 digits", "zlib1:" + "A" * 4301, "base64: .+"),
                                   ("6.2 K1: 4300 base64 digits", "zlib1:" + "A" * 4300, "zlib: .+"),
                                   ("6.3 K2: U+1E030 after the prefix", "zlib1:\U0001e030", "not zlib1 base64 text"),
                                   ("6.3 K2: U+1E030 inside the digits", "zlib1:AAAA\U0001e030AAAA", "not zlib1 base64 text"),
                                   ("6.3 K2: U+1E030 as the prefix", "\U0001e030", "not zlib1 base64 text")):
            with self.subTest(label):
                code, out, err = self.summary([bad, good])
                self.assertEqual((code, err), (1, ""), out)
                self.assertRegex(out, r"(?m)^FAIL job 1: undecodable lines \(%s\)$" % reason, out)
        # 6.4 K3: an exception that is not an Exception, raised by the zlib seam, is not caught as a refusal and ends main()
        group = getattr(builtins, "Base" + "Exception" + "Group", None)  # absent on 3.9: that member is the plain BaseException below
        members = [SeamStop("seam")] + ([group("seam", [SeamStop("inner")])] if group is not None else [])
        for exc in members:
            with self.subTest(type(exc).__name__):
                with mock.patch.object(ci_mutants.zlib, "decompressobj", side_effect=exc):
                    with self.assertRaises(type(exc)) as caught:
                        self.summary([good, good])
                self.assertIs(caught.exception, exc)

    def test_decode_exact_type(self):  # CI30.T row 7: the summary passes an exact str from the environment; nothing else is decoded
        text = wire("s1: KILLED")
        self.assertEqual(ci_mutants._decode_lines(text), ["s1: KILLED"])  # control: the exact str
        for label, value in (("7.1 a str subclass", StrSub(text)), ("7.2 bytes", text.encode("ascii")), ("7.2 None", None),
                             ("an int", 1), ("a list", [text]), ("an empty str subclass", StrSub(""))):
            with self.subTest(label):
                with self.assertRaises(ci_mutants._Refused) as caught:
                    ci_mutants._decode_lines(value)
                self.assertIn("exact str", str(caught.exception))
        with self.assertRaises(ci_mutants._Refused) as caught:  # the empty exact str is no encoding either
            ci_mutants._decode_lines("")
        self.assertEqual(str(caught.exception), "not zlib1 base64 text")


# ---- the real runner on a real fixture ----------------------------------------------------------------------------
class RealRunTest(Fx):
    def test_real_unittest_runs_kill_survive_and_time_out(self):  # T8: no fake; this interpreter runs the fixture tests twice
        m = {"k1": ("src/a.py", "a + b", "a - b"), "s1": ("src/a.py", "VERSION = 1", "VERSION = 2"),
             "t1": ("src/a.py", "return a + b", "while True:\n        pass")}
        self.repo({TABLE: table(m, {i: ("tests.test_a",) for i in m})})
        argv = ["run", "--head", self.head, "--mode", "full", "--base", "main", "--parts", "1", "--part", "1",
                "--python", "A=" + sys.executable, "--python", "B=" + sys.executable, "--timeout", "3"]
        code, out, err = self.call(argv)
        self.assertEqual(verdicts(out), {"k1": "KILLED", "s1": "SURVIVED", "t1": "TIMEOUT"}, out + err)
        self.assertRegex(out, r"(?m)^k1: KILLED \| A Ran 1 test FAILED ; B Ran 1 test FAILED ; tests=tests\.test_a\.T\.test_add$")
        self.assertEqual(self.status(), "")
        self.assertEqual(self.read("src/a.py"), BASE_FILES["src/a.py"].encode())

    def test_a_missing_interpreter_is_an_error_not_a_pass(self):  # T8
        self.repo()
        argv = self.argv()
        code, out, err = self.call(argv)  # the real execute with /fake/python...: nothing can start
        self.assertEqual(code, 1, out)
        self.assertEqual(set(verdicts(out).values()), {"ERROR"}, out)
        self.assertEqual(self.status(), "")


# ---- T14: the workflows, as text ----------------------------------------------------------------------------------
MUTANTS_WF = ".github/workflows/mutants.yml"
FIXED_PATHS = [".strict-delivery/mutants/**", ".strict-delivery/mutant-proofs/**", "tests/ci_mutants.py", "tests/ci_proofs.py",
               ".github/workflows/mutants.yml"]
CHECKOUT = ("      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1  # v7.0.1\n"
            "        with:\n"
            "          ref: ${{ github.event.pull_request.head.sha || github.sha }}\n"
            "          fetch-depth: 0\n")
SETUP = ("      - %suses: actions/setup-python@6d4fd22b20465ccc0f7354476588e8df7c9ca0e0  # v7.1.0\n"
         "        with:\n"
         "          python-version: \"%s\"\n")
MODE_EXPRESSION = ("${{ github.event_name == 'push' && 'push' || (contains(github.event.pull_request.labels.*.name, "
                   "'mutants-full') && 'full' || 'pr') }}")
ARGS = ("          set -- --head \"$HEAD_SHA\" --mode \"$MODE\"\n"
        "          if [ \"$MODE\" != push ]; then set -- \"$@\" --base \"origin/$BASE_REF\"; fi\n"
        "          if [ \"$MODE\" = pr ]; then set -- \"$@\" --pr \"$PR_NUMBER\"; fi\n")
COMMON_ENV = ("          MODE: " + MODE_EXPRESSION + "\n"
              "          BASE_REF: ${{ github.base_ref }}\n"
              "          HEAD_SHA: ${{ github.event.pull_request.head.sha || github.sha }}\n"
              "          PR_NUMBER: ${{ github.event.pull_request.number }}\n")
PLAN_JOB = ("  plan:\n"
            "    runs-on: ubuntu-24.04\n"
            "    timeout-minutes: 30\n"  # Task CI30.4a (edited on purpose): a literal timeout on the job
            "    outputs:\n"
            "      parts: ${{ steps.plan.outputs.parts }}\n"
            "      matrix: ${{ steps.plan.outputs.matrix }}\n"
            "    steps:\n" + CHECKOUT + SETUP % ("", "3.13") +
            "      - id: plan\n"
            "        env:\n" + COMMON_ENV +
            "        run: |\n" + ARGS +
            "          python -m tests.ci_mutants plan \"$@\"\n")
RUN_JOB = ("  run:\n"
           "    needs: plan\n"
           "    if: needs.plan.outputs.parts != '0'\n"
           "    runs-on: ubuntu-24.04\n"
           "    timeout-minutes: 30\n"  # Task CI30.4a (edited on purpose): was 180; a part stops itself at 1500 s (CI30.4b)
           "    strategy:\n"
           "      fail-fast: false\n"
           "      matrix:\n"
           "        part: ${{ fromJSON(needs.plan.outputs.matrix) }}\n"
           "    outputs:\n" + "".join("      lines_%d: ${{ steps.run.outputs.lines_%d }}\n" % (k, k) for k in range(1, 21)) +
           "    steps:\n" + CHECKOUT + SETUP % ("id: py39\n        ", "3.9") + SETUP % ("id: py313\n        ", "3.13") +
           "      - id: run\n"
           "        env:\n" + COMMON_ENV +
           "          PARTS: ${{ needs.plan.outputs.parts }}\n"
           "          PART: ${{ matrix.part }}\n"
           "          PY39: ${{ steps.py39.outputs.python-path }}\n"
           "          PY313: ${{ steps.py313.outputs.python-path }}\n"
           "        run: |\n" + ARGS +
           "          python -m tests.ci_mutants run \"$@\" --parts \"$PARTS\" --part \"$PART\" --python \"3.9=$PY39\" "
           "--python \"3.13=$PY313\"\n")
SUMMARY_JOB = ("  summary:\n"
               "    needs: [plan, run]\n"
               "    if: always()\n"
               "    runs-on: ubuntu-24.04\n"
               "    timeout-minutes: 30\n"  # Task CI30.4a (edited on purpose): a literal timeout on the job
               "    steps:\n" + CHECKOUT + SETUP % ("", "3.13") +
               "      - env:\n" + COMMON_ENV +
               "          PARTS: ${{ needs.plan.outputs.parts }}\n"
               "          MUTANT_PLAN_RESULT: ${{ needs.plan.result }}\n"
               "          MUTANT_RESULT: ${{ needs.run.result }}\n" +
               "".join("          MUTANT_LINES_%d: ${{ needs.run.outputs.lines_%d }}\n" % (k, k) for k in range(1, 21)) +
               "        run: |\n" + ARGS +
               "          python -m tests.ci_mutants summary \"$@\" --parts \"$PARTS\"\n")


def derived_targets(root):
    """The sorted target paths of every table at ``root``, read with the runner's own parser (a refused table fails)."""
    tracked = ci_mutants._tracked_files(root)
    paths, errors = ci_mutants._table_paths(tracked)
    found = set()
    for rel in paths:
        rows, errs = ci_mutants._load_table(root, rel, tracked)
        errors.extend(errs)
        found.update(row.path for row in rows)
    assert not errors, errors
    return sorted(found)


def mode_of(event_name, labels):
    """The mode the workflows pick (hand-written from the brief): push on a push, full on a pull request labelled
    mutants-full, else pr."""
    return "push" if event_name == "push" else "full" if "mutants-full" in labels else "pr"


class MutantsWorkflowTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = repo_text(MUTANTS_WF)

    def job(self, name):
        return sa.job_text(self.text, name)

    def test_triggers_the_path_list_is_the_fixed_five_and_every_table_target(self):  # T17
        want = (["  push:", "    branches: [main]", "  pull_request:", "    paths:"]
                + ["      - '%s'" % p for p in FIXED_PATHS + derived_targets(REPO)])
        self.assertEqual(sa.top_block(self.text, "on"), want)
        listed = [ln[len("      - '"):-1] for ln in want[4:]]
        self.assertEqual(listed[:5], FIXED_PATHS)
        self.assertEqual(listed[5:], sorted(set(listed[5:])))  # sorted, one per line, none twice
        self.assertNotIn("paths", "\n".join(sa.top_block(self.text, "on")[:3]))  # the push trigger is not filtered

    def test_every_table_target_is_in_the_list_and_nothing_else(self):  # T17
        listed = [ln.strip()[3:-1] for ln in sa.top_block(self.text, "on")[4:]]
        self.assertEqual(listed[5:], derived_targets(REPO))
        self.assertGreater(len(listed), 5)

    def test_name_permissions_and_concurrency(self):  # T17, T19
        self.assertEqual(self.text.split("\n", 1)[0], "name: strict-delivery-mutants")
        self.assertEqual(sa.top_block(self.text, "permissions"), ["  contents: read"])
        self.assertEqual(sa.top_block(self.text, "concurrency"), [
            "  group: ${{ github.workflow }}-${{ github.event.pull_request.number || github.sha }}",
            "  cancel-in-progress: ${{ github.event_name == 'pull_request' }}"])
        self.assertEqual(self.text.split("\n").count("concurrency:"), 1)
        self.assertEqual(sum("concurrency:" in ln for ln in sa.code_lines(self.text)), 1)
        for name in ("plan", "run", "summary"):
            self.assertNotIn("concurrency:", self.job(name))

    def test_job_order_and_no_other_job(self):  # T18
        names = re.findall(r"(?m)^  ([a-z][a-z0-9-]*):$", self.text.split("\njobs:\n", 1)[1])
        self.assertEqual(names, ["plan", "run", "summary"])

    def test_the_plan_job_byte_for_byte(self):  # T18
        self.assertEqual(self.job("plan"), PLAN_JOB)

    def test_the_run_job_byte_for_byte(self):  # T18
        self.assertEqual(self.job("run"), RUN_JOB)

    def test_the_summary_job_byte_for_byte(self):  # T18
        self.assertEqual(self.job("summary"), SUMMARY_JOB)

    def test_the_whole_file_is_the_parts_and_comments_only(self):  # T18: nothing hides between the pinned parts
        code = "\n".join(sa.code_lines(self.text))
        for job in (PLAN_JOB, RUN_JOB, SUMMARY_JOB):
            self.assertEqual(code.count("\n".join(sa.code_lines(job)).rstrip("\n")), 1)
        rest = code
        for job in (PLAN_JOB, RUN_JOB, SUMMARY_JOB):
            rest = rest.replace("\n".join(sa.code_lines(job)).rstrip("\n"), "")
        left = [ln for ln in rest.split("\n") if ln.strip() and not ln.startswith("#")]
        want = (["name: strict-delivery-mutants", "on:", "  push:", "    branches: [main]", "  pull_request:", "    paths:"]
                + ["      - '%s'" % p for p in FIXED_PATHS + derived_targets(REPO)]
                + ["permissions:", "  contents: read", "concurrency:",
                   "  group: ${{ github.workflow }}-${{ github.event.pull_request.number || github.sha }}",
                   "  cancel-in-progress: ${{ github.event_name == 'pull_request' }}", "jobs:"])
        self.assertEqual(left, want)

    def test_actions_are_the_two_pinned_ones_and_values_reach_scripts_through_env(self):  # T18
        self.assertEqual(len(sa.uses(self.text)), 2 + 3 + 2)
        for repo, (sha, tag) in sa.PINS.items():
            self.assertEqual(self.text.count("uses: %s@%s  # %s\n" % (repo, sha, tag)), self.text.count("uses: %s@" % repo))
        for value in sa.uses(self.text):
            self.assertIn(value, ["%s@%s" % (repo, sa.PINS[repo][0]) for repo in sa.PINS])
        in_script = False
        for ln in self.text.split("\n"):  # no ${{ }} inside a run script
            if re.fullmatch(r"\s+run: \|", ln):
                in_script = True
            elif in_script and ln and not ln.startswith("          "):
                in_script = False
            elif in_script:
                self.assertNotIn("${{", ln)
        self.assertEqual([ln for ln in self.text.split("\n") if re.search(r"run: .*\$\{\{", ln)], [])
        self.assertEqual(self.text.count("python-version: \"3.9\""), 1)  # the run job only
        self.assertEqual(self.text.count("timeout-minutes: 30"), 3)  # Task CI30.4a (edited on purpose): was 180 once; plan, run, summary
        self.assertEqual(self.text.count("timeout-minutes: 180"), 0)
        self.assertNotIn("timeout-minutes: 330", self.text)

    def test_the_mode_expression_and_its_model(self):  # T18
        self.assertEqual(self.text.count("MODE: " + MODE_EXPRESSION + "\n"), 3)
        self.assertEqual(mode_of("push", []), "push")
        self.assertEqual(mode_of("push", ["mutants-full"]), "push")
        self.assertEqual(mode_of("pull_request", ["mutants-full", "x"]), "full")
        self.assertEqual(mode_of("pull_request", ["x"]), "pr")
        self.assertEqual(mode_of("pull_request", []), "pr")
        self.assertEqual(self.text.count("python -m tests.ci_mutants"), 3)

    def test_the_ascii_file_names_no_exception_group(self):  # K3 (PC1)
        self.text.encode("ascii")
        self.assertNotIn("Exception" + "Group", self.text)
        src = repo_text("tests/ci_mutants.py")
        self.assertNotIn("Exception" + "Group", src)
        self.assertIsNone(re.search(r"\bexcept\s*\*", src))  # row 0c: no ``except*`` (3.11+ syntax) in the runner

    def test_the_part_list_names_twenty_outputs(self):  # T18: MAX_PARTS and the outputs agree
        self.assertEqual(ci_mutants.MAX_PARTS, 20)
        self.assertEqual(re.findall(r"(?m)^      (lines_\d+): ", self.job("run")), ["lines_%d" % k for k in range(1, 21)])
        self.assertEqual(re.findall(r"(?m)^          (MUTANT_LINES_\d+): ", self.job("summary")),
                         ["MUTANT_LINES_%d" % k for k in range(1, 21)])


class StaleTargetListTest(Fx):
    def test_a_table_that_gains_a_target_fails_the_derived_list_test(self):  # T17: the comparison is red on a stale list
        self.repo({TABLE: SIMPLE})
        listed = ["src/a.py", "src/b.py"]  # the list a workflow would hold for SIMPLE
        self.assertEqual(derived_targets(self.root), listed)
        grown = table(dict(SIMPLE_M, i3=("src/c.py", "x", "y")), dict(SIMPLE_KILL, i3=("tests.test_a",)))
        self.put(TABLE, grown)
        self.put("src/c.py", "x\n")
        commit_all(self.root, "gain a target")
        self.assertEqual(derived_targets(self.root), ["src/a.py", "src/b.py", "src/c.py"])
        self.assertNotEqual(derived_targets(self.root), listed)  # a list that lacks src/c.py no longer equals the derived one

    def test_two_tables_with_one_target_list_it_once(self):  # T17
        other = table({"o1": ("src/a.py", "a + b", "a * b")}, {"o1": ("tests.test_a",)})
        self.repo({TABLE: SIMPLE, ".strict-delivery/mutants/CI8.py": other})
        self.assertEqual(derived_targets(self.root), ["src/a.py", "src/b.py"])


class StrictDeliveryWorkflowTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = repo_text(sa.WORKFLOW)

    def test_the_mutation_jobs_are_gone_and_the_rest_is_as_it_was(self):  # T20
        names = re.findall(r"(?m)^  ([a-z][a-z0-9-]*):$", self.text.split("\njobs:\n", 1)[1])
        self.assertEqual(names, ["shard", "gates", "pull-request"])
        # Task C-a.1 (edited on purpose): the suite jobs now hold a literal timeout (pinned in test_ci_changes TimeoutPinTest and in
        # sa.GATES_JOB / sa.SHARD_JOB); the needle "timeout-minutes" became the mutation jobs' 180
        for needle in ("mutants", "ci_mutants", "MUTANT_"):
            self.assertNotIn(needle, self.text)
        self.assertEqual(self.text.count("timeout-minutes: 180"), 0)
        self.assertEqual(sa.job_text(self.text, "gates"), sa.GATES_JOB)
        self.assertEqual(sa.job_text(self.text, "shard"), sa.SHARD_JOB)
        pr = sa.job_text(self.text, "pull-request")
        self.assertEqual(hashlib.sha256(pr.encode("utf-8")).hexdigest(), PULL_REQUEST_SHA256)
        self.assertTrue(self.text.endswith('          python -m gates check cleanup --plan="$PLAN"\n'))
        self.assertEqual(len(sa.uses(self.text)), 4)

    def test_no_exception_group_in_the_files(self):  # K3 (PC1)
        for rel in ("tests/ci_mutants.py", "tests/test_ci_mutants.py", sa.WORKFLOW, MUTANTS_WF):
            self.assertNotIn("Exception" + "Group", repo_text(rel), rel)

    def test_runner_sources_read_numbers_as_text_only(self):  # K1: no int() of table text
        src = repo_text("tests/ci_mutants.py")
        self.assertEqual(len(re.findall(r"\bint\(", src)), 1)  # the one int() of a short run of ASCII digits (_to_int)


# ---- Task CImut T2: the number of parts follows the plan, at most twenty ----------------------------------------------------
class TwentyPartsTest(Fx):
    ipp = 1  # one id per part, until the twenty parts are full

    def test_every_part_of_the_plan_runs_ids_and_the_summary_accepts_the_whole(self):  # C4 (edited on purpose, CImut T2)
        for count in (1, 2, 5, 19, 20, 21, 25):
            with self.subTest(count=count):
                ids = ["p%02d" % i for i in range(1, count + 1)]
                m = {i: ("src/a.py", "a + b", "a - b") for i in ids}
                self.repo({TABLE: table(m, {i: ("tests.test_a",) for i in ids})})
                parts = min(20, count)
                code, out, err = self.call(self.argv("plan"))
                self.assertIn("%d to run, 0 proven, 0 not sampled, %d parts" % (count, parts), out)
                env = {"MUTANT_PLAN_RESULT": "success", "MUTANT_RESULT": "success"}
                ran = []
                for k in range(1, parts + 1):
                    path = os.path.join(self.tmp, "gh_output_%d_%d" % (count, k))
                    fake = Fake(self.root, killed_by_mutation)
                    code, out, err = self.call(self.argv(part=k, parts=parts), execute=fake, env={"GITHUB_OUTPUT": path})
                    self.assertEqual((code, err), (0, ""), (k, out))
                    with open(path, encoding="utf-8") as fh:
                        text = fh.read()
                    m_out = re.fullmatch(r"lines_%d=(zlib1:[A-Za-z0-9+/]*={0,2})\n" % k, text)  # (edited on purpose, CI30.T)
                    self.assertIsNotNone(m_out, text)
                    self.assertTrue(verdicts(out), (k, out))  # every part holds at least one id
                    env["MUTANT_LINES_%d" % k] = m_out.group(1)
                    ran.extend(verdicts(out))
                    self.assertEqual(self.status(), "")
                self.assertEqual(sorted(ran), ids)  # the parts together run every id once
                code, out, err = self.call(self.argv("summary", parts=parts), env=env)
                self.assertEqual((code, err), (0, ""), out)
                self.assertIn("ci_mutants: summary: %d mutants: KILLED %d" % (count, count), out)
                self.assertNotIn("FAIL", out)
                code, out, err = self.call(self.argv(part=1, parts=parts + 1 if parts < 20 else 19))
                self.assertEqual(code, 1, out)  # a count that is not the plan's is refused
                self.assertRegex(out, r"(?m)^ERROR plan: --parts \d+ but the plan has %d parts$" % parts)


# ---- final review: F1 (oracle import closure), F2 (baseline set), F3/F4 (G1), F5 (docstrings) ------------------------
TEST_A_BODY = ("import unittest\n\nfrom src.a import add\n\n\nclass T(unittest.TestCase):\n"
               "    def test_add(self):\n        self.assertEqual(add(1, 2), 3)\n")


class ImportClosureTest(Fx):  # F-20261126-5nhg (T6: a mutant of the oracle is refused)
    FORMS = {  # how the killing module tests/test_a.py names tests/test_lib.py
        "from tests import x": "from tests import test_lib\n",
        "from tests.x import y": "from tests.test_lib import VALUE\n",
        "import tests.x": "import tests.test_lib\n",
        "import tests.x as y": "import tests.test_lib as lib\n",
        "from . import x": "from . import test_lib\n",
        "from .x import y": "from .test_lib import VALUE\n",
        "import_module literal": "import importlib\nimportlib.import_module('tests.test_lib')\n",
        "__import__ literal": "__import__('tests.test_lib')\n",
        "inside a function": "def f():\n    from tests import test_lib\n",
        "two names on one line": "from tests import test_c, test_lib\n",
    }

    def mutate(self, files, path="tests/test_lib.py", old="VALUE = 1", new="VALUE = 2"):
        base = dict({"tests/test_lib.py": "VALUE = 1\n"}, **files)
        self.repo({TABLE: table({"x1": (path, old, new)}, {"x1": ("tests.test_a",)})}, base_extra=base)
        code, out, err, fake = self.go()
        return code, lines_of(out).get("x1"), fake

    def test_each_form_of_import_protects_the_module(self):  # F1: one test per member of the class
        for label, line in self.FORMS.items():
            with self.subTest(label):
                code, line_of, fake = self.mutate({"tests/test_a.py": line + TEST_A_BODY})
                self.assertEqual((code, line_of[0]), (1, "ERROR"), (label, line_of))
                self.assertIn("is protected", line_of[1], label)
                self.assertEqual(fake.calls, [], label)  # nothing run, nothing mutated
                self.assertEqual(self.status(), "")

    def test_a_module_imported_through_a_support_module_or_a_chain_is_protected(self):  # F1: transitive
        chain = {"tests/test_a.py": "from tests import support_fx\n" + TEST_A_BODY, "tests/support_fx.py": "from tests import test_lib\n"}
        code, line_of, fake = self.mutate(chain)
        self.assertEqual((code, line_of[0]), (1, "ERROR"), line_of)
        longer = {"tests/test_a.py": "from tests import test_mid\n" + TEST_A_BODY, "tests/test_mid.py": "from tests import test_lib\n"}
        code, line_of, fake = self.mutate(longer)
        self.assertEqual((code, line_of[0]), (1, "ERROR"), line_of)

    def test_what_is_not_an_import_or_not_a_test_module_stays_allowed(self):  # F1: controls and the stated exceptions
        cases = {
            "imported by nothing": ({"tests/test_a.py": TEST_A_BODY}, "tests/test_lib.py"),
            "named in a comment": ({"tests/test_a.py": "# from tests import test_lib\n" + TEST_A_BODY}, "tests/test_lib.py"),
            "named in a string": ({"tests/test_a.py": "X = 'tests.test_lib'\n" + TEST_A_BODY}, "tests/test_lib.py"),
            "a name built at run time": ({"tests/test_a.py": "import importlib\nimportlib.import_module('tests.' + 'test_lib')\n"
                                          + TEST_A_BODY}, "tests/test_lib.py"),
            "a support module": ({"tests/test_a.py": "from tests import helpers\n" + TEST_A_BODY, "tests/helpers.py": "VALUE = 1\n"},
                                 "tests/helpers.py"),
            "ci_shards": ({"tests/test_a.py": "from tests import ci_shards\n" + TEST_A_BODY, "tests/ci_shards.py": "VALUE = 1\n"},
                          "tests/ci_shards.py"),
            "a fixture file": ({"tests/test_a.py": TEST_A_BODY, "tests/fixtures/f.py": "VALUE = 1\n"}, "tests/fixtures/f.py"),
            # F-20261126-7bbd: a module the closure never reaches may be unreadable; a name that is no file is no refusal
            "an unparsable module nothing imports": ({"tests/test_a.py": TEST_A_BODY, "tests/other.py": "def (:\n"},
                                                     "tests/test_lib.py"),
            "an imported name that is no file": ({"tests/test_a.py": "from tests import nothing_here\n" + TEST_A_BODY},
                                                 "tests/test_lib.py"),
            "a name that is no module name": ({"tests/test_a.py": "import importlib\nimportlib.import_module('tests.sub/support')\n"
                                               + TEST_A_BODY, "tests/sub/support.py": "from tests import test_lib\n"},
                                              "tests/test_lib.py"),
            "constants and calls that name no module": ({"tests/test_a.py": "import importlib\nimportlib.import_module(5)\n"
                                                         "__import__(b'tests.test_lib')\nimportlib.import_module()\n"
                                                         "importlib.import_module(None)\ndict()\n" + TEST_A_BODY}, "tests/test_lib.py"),
        }
        for label, (files, path) in cases.items():
            with self.subTest(label):
                code, line_of, fake = self.mutate(files, path=path)
                self.assertEqual((code, line_of[0]), (0, "SURVIVED"), (label, line_of))

    # F-20261126-7bbd (T6, H1): a tests module the closure reaches and cannot read and parse refuses the whole run.
    def refused(self, bad, files, prepare=None, label="", mode=None, why=r"\S"):
        """The run is refused as ``ERROR oracle <bad>: <why>``: exit 1, nothing run, nothing mutated, the tree clean. ``files``
        are committed; ``prepare()`` then changes the working tree and the change is committed too."""
        self.repo({TABLE: table({"x1": ("src/a.py", "a + b", "a - b")}, {"x1": ("tests.test_a",)})}, base_extra=files)
        if prepare:
            prepare()
            self.head = commit_all(self.root, "the module that cannot be read")
        if mode is not None:  # a file git is told not to look at (it cannot read it either)
            git(self.root, "update-index", "--skip-worktree", bad)
            os.chmod(os.path.join(self.root, bad), mode)
            self.addCleanup(os.chmod, os.path.join(self.root, bad), 0o644)
        fake = Fake(self.root)
        code, out, err = self.call(self.argv(), execute=fake)
        self.assertEqual(code, 1, (label, out, err))
        self.assertRegex(out, r"(?m)^ERROR oracle %s: %s" % (re.escape(bad), why), (label, out))
        self.assertEqual(fake.calls, [], label)  # not even the baseline ran
        self.assertEqual(self.status(), "", label)
        self.assertEqual(self.read("src/a.py"), BASE_FILES["src/a.py"].encode("utf-8"), label)  # nothing mutated
        return out

    # Where the module that cannot be read sits: imported by the killing module tests/test_a.py, or through a support module.
    # (A killing module that is a symbolic link, a directory or has two hard links is refused earlier, as a table error.)
    IMPORTED = {"direct": ({"tests/test_a.py": "from tests import support\n" + TEST_A_BODY}, "tests/support.py"),
                "transitive": ({"tests/test_a.py": "from tests import mid\n" + TEST_A_BODY, "tests/mid.py": "import tests.support\n"},
                               "tests/support.py")}

    def test_an_imported_module_that_is_a_symbolic_link_is_refused(self):  # F3: a link to a regular module (Python imports it)
        for label, (files, rel) in self.IMPORTED.items():
            with self.subTest(label):
                def link():
                    self.put("tests/real_module.py", "VALUE = 1\n")
                    os.symlink("real_module.py", os.path.join(self.root, rel))
                self.refused(rel, files, link, label, why="is not a regular file")

    def test_an_imported_module_that_is_a_directory_is_refused(self):  # F3 / H1
        for label, (files, rel) in self.IMPORTED.items():
            with self.subTest(label):
                def directory():
                    self.put(rel + "/x.txt", "x\n")
                self.refused(rel, files, directory, label, why="is not a regular file")

    def test_an_imported_module_that_is_a_fifo_is_refused_without_blocking(self):  # F3 / H1: nothing opens it
        for label, (files, rel) in self.IMPORTED.items():
            with self.subTest(label):
                def fifo():
                    with open(os.path.join(self.root, ".git", "info", "exclude"), "a", encoding="utf-8") as fh:
                        fh.write("/%s\n" % rel)  # git ignores it (it cannot be added)
                    os.mkfifo(os.path.join(self.root, rel))
                self.refused(rel, files, fifo, label, why="is not a regular file")

    def test_an_imported_module_larger_than_8_mib_is_refused_and_one_of_exactly_8_mib_is_read(self):  # F3: the size cap
        limit = 8 << 20
        head = "from tests import test_lib\n"

        def padded(size):
            return head + "#" + "x" * (size - len(head) - 1)
        for size, label in ((limit + 1, "8 MiB + 1 byte"),):
            with self.subTest(label):
                out = self.refused("tests/support.py", {"tests/test_a.py": "from tests import support\n" + TEST_A_BODY,
                                                        "tests/support.py": padded(size)}, label=label, why="is larger than 8 MiB")
        for size, label in ((limit, "exactly 8 MiB"),):
            with self.subTest(label):  # read and walked: its import is protected
                code, line_of, fake = self.mutate({"tests/test_a.py": "from tests import support\n" + TEST_A_BODY,
                                                   "tests/support.py": padded(size)})
                self.assertEqual((code, line_of[0]), (1, "ERROR"), (label, line_of))
                self.assertIn("is protected", line_of[1], label)

    def test_an_imported_module_that_cannot_be_parsed_is_refused(self):  # F3: unparsable source, per kind of text
        texts = {"a syntax error": b"def (:\n", "a NUL byte": b"VALUE = 1\x00\n", "bytes that are not UTF-8": b"VALUE = '\xff\xfe'\n",
                 "an unknown encoding": b"# coding: nonsense-9\nVALUE = 1\n", "a bad indent": b"if 1:\nx = 1\n",
                 "nested too deep": b"x = " + b"[" * 3000 + b"]" * 3000 + b"\n"}
        for what, text in texts.items():
            for label, (files, rel) in dict(self.IMPORTED, **{"the killing module": ({}, "tests/test_a.py")}).items():
                with self.subTest((what, label)):
                    body = text + b"\n" + (TEST_A_BODY.encode("utf-8") if rel == "tests/test_a.py" else b"")
                    self.refused(rel, dict(files, **{rel: body}), None, label, why="cannot be parsed")

    @unittest.skipIf(hasattr(os, "geteuid") and os.geteuid() == 0, "root reads a file whatever its mode")
    def test_an_imported_module_that_cannot_be_read_is_refused(self):  # F3: unreadable (mode 0), per position
        for label, (files, rel) in dict(self.IMPORTED, **{"the killing module": ({}, "tests/test_a.py")}).items():
            with self.subTest(label):
                self.refused(rel, dict(files, **({} if rel == "tests/test_a.py" else {rel: "VALUE = 1\n"})), None, label, 0,
                             why="cannot be read")

    def test_an_imported_module_with_two_hard_links_is_refused(self):  # F3 / H1: open_target refuses a second link
        for label, (files, rel) in self.IMPORTED.items():
            with self.subTest(label):
                def twin():
                    os.link(os.path.join(self.root, rel), os.path.join(self.root, rel + ".twin"))
                self.refused(rel, dict(files, **{rel: "VALUE = 1\n"}), twin, label, why="cannot be read as a regular file with one hard link")

    def test_an_imported_module_whose_status_or_content_cannot_be_read_is_refused(self):  # F3: an OS error, injected at the seam
        files = {"tests/test_a.py": "from tests import support\n" + TEST_A_BODY, "tests/support.py": "VALUE = 1\n"}
        real_lstat, real_open = os.lstat, ci_mutants.open_target

        def lstat(path, *args, **kw):  # the status of the module cannot be read (any error but "no such file")
            if str(path).endswith("tests/support.py"):
                raise PermissionError(13, "Permission denied")
            return real_lstat(path, *args, **kw)

        class ReadFails:
            def __init__(self, fh):
                self.fh = fh

            def __enter__(self):
                return self

            def __exit__(self, *exc):
                self.fh.close()

            def fileno(self):
                return self.fh.fileno()

            def read(self, *args):
                raise OSError(5, "Input/output error")

        def open_target(root, rel, write):
            fh = real_open(root, rel, write)
            return ReadFails(fh) if rel == "tests/support.py" else fh
        with mock.patch.object(os, "lstat", lstat):
            self.refused("tests/support.py", files, why=r"cannot be read \(Permission denied\)")
        with mock.patch.object(ci_mutants, "open_target", open_target):
            self.refused("tests/support.py", files, why=r"cannot be read \(Input/output error\)")

    def test_a_module_reached_twice_is_read_once(self):  # F3: the closure keeps the modules it has read (a diamond)
        files = {"tests/test_a.py": "from tests import test_b2, test_c2\n" + TEST_A_BODY, "tests/test_b2.py": "from tests import test_lib\n",
                 "tests/test_c2.py": "from tests import test_lib\n"}
        self.repo({TABLE: table({"x1": ("tests/test_lib.py", "VALUE = 1", "VALUE = 2")}, {"x1": ("tests.test_a",)})},
                  base_extra=dict({"tests/test_lib.py": "VALUE = 1\n"}, **files))
        parsed, real_parse = [], ast.parse

        def counting(source, filename="<unknown>", *args, **kw):
            parsed.append(filename)
            return real_parse(source, filename, *args, **kw)
        with mock.patch.object(ast, "parse", counting):
            code, out, err = self.call(self.argv(), execute=Fake(self.root))
        self.assertEqual(code, 1, out)  # test_lib is protected
        for rel in ("tests/test_a.py", "tests/test_b2.py", "tests/test_c2.py", "tests/test_lib.py"):
            self.assertEqual(parsed.count(rel), 1, (rel, parsed))

    def test_the_tests_package_file_is_protected_once_it_has_content(self):  # F1: tests/__init__.py
        files = {"tests/__init__.py": "VALUE = 1\n"}
        code, line_of, fake = self.mutate(files, path="tests/__init__.py")
        self.assertEqual((code, line_of[0]), (1, "ERROR"), line_of)
        self.assertIn("is protected", line_of[1])

    def test_the_case_folded_path_of_an_imported_module_is_protected(self):  # F1
        files = {"tests/test_a.py": "from tests import test_lib\n" + TEST_A_BODY}
        code, line_of, fake = self.mutate(files, path="TESTS/TEST_LIB.PY")
        self.assertEqual((code, line_of[0]), (1, "ERROR"), line_of)
        self.assertIn("is protected", line_of[1])


class BaselineTupleTest(Fx):  # F-20261126-rw5k (T9: the named modules fail before any mutation)
    PAIR = ("tests.test_a", "tests.test_b")

    def pair_fails(self, py, mods, mutated):
        return FAIL if tuple(mods) == self.PAIR or tuple(mods) == self.PAIR[::-1] else PASS

    def test_an_id_whose_modules_fail_together_is_an_error_and_is_not_mutated(self):  # F2
        m = {"noop": ("src/a.py", "a + b", "a - b"), "ok": ("src/b.py", "'two'", "'three'")}
        kill = {"noop": self.PAIR, "ok": ("tests.test_b",)}
        self.repo({TABLE: table(m, kill)})
        fake = Fake(self.root, self.pair_fails)
        code, out, err = self.call(self.argv(), execute=fake)
        got = lines_of(out)
        self.assertEqual((code, got["noop"][0], got["ok"][0]), (1, "ERROR", "SURVIVED"), out)
        self.assertIn("baseline failed: tests.test_a tests.test_b failed on", got["noop"][1])
        self.assertEqual([c[1] for c in fake.mutated_calls()], [("tests.test_b",)] * 2)  # noop was never mutated

    def test_each_distinct_tuple_is_baselined_once_exactly_as_it_is_run(self):  # F2: same order, no union, no split
        m = {"a1": ("src/a.py", "a + b", "a - b"), "a2": ("src/b.py", "'two'", "'three'"), "a3": ("src/b.py", "'one'", "'uno'")}
        kill = {"a1": ("tests.test_b", "tests.test_a"), "a2": ("tests.test_b", "tests.test_a"), "a3": ("tests.test_c",)}
        self.repo({TABLE: table(m, kill)})
        fake = Fake(self.root, watch=["src/a.py", "src/b.py"])
        code, out, err = self.call(self.argv(), execute=fake)
        self.assertEqual(code, 0, out)
        baselines = sorted({c[1] for c in fake.baseline_calls()})
        self.assertEqual(baselines, [("tests.test_b", "tests.test_a"), ("tests.test_c",)])
        self.assertEqual(len(fake.baseline_calls()), 4)  # two tuples, two interpreters: a shared tuple runs once

    def test_a_failing_tuple_does_not_hide_a_passing_one(self):  # F2: the tuples are independent
        m = {"p1": ("src/a.py", "a + b", "a - b"), "p2": ("src/b.py", "'two'", "'three'")}
        kill = {"p1": self.PAIR, "p2": self.PAIR[::-1]}
        self.repo({TABLE: table(m, kill)})
        fake = Fake(self.root, lambda py, mods, mutated: FAIL if tuple(mods) == self.PAIR else PASS)
        code, out, err = self.call(self.argv(), execute=fake)
        self.assertEqual((code, verdicts(out)), (1, {"p1": "ERROR", "p2": "SURVIVED"}), out)


class JobEnvTest(Fx):  # F-20261126-zzcq (G1: a job index outside 1..parts) and F-20261126-y8hc (G1, generated)
    IDS = ["s%d" % i for i in range(1, 7)]
    LINE_TEXT = "%s: KILLED | 3.9 Ran 3 tests FAILED ; 3.13 Ran 3 tests FAILED"

    def setup_repo(self):
        m = {i: ("src/a.py", "a + b", "a - b") for i in self.IDS}
        self.repo({TABLE: table(m, {i: ("tests.test_a",) for i in self.IDS})})

    def valid_env(self, parts):
        env = {"MUTANT_PLAN_RESULT": "success", "MUTANT_RESULT": "success"}
        blocks = ci_mutants.split([(TABLE, i) for i in self.IDS], parts)
        for k, block in enumerate(blocks, 1):
            env["MUTANT_LINES_%d" % k] = "\n".join(self.LINE_TEXT % i for _, i in block)
        return env

    def summary(self, parts, env):
        self.ipp = -(-len(self.IDS) // parts)  # the ids per part that make the plan hold ``parts`` parts
        return self.call(self.argv("summary", parts=parts), env=wire_env(env))  # (edited on purpose, CI30.T: the job-output form)

    def test_the_valid_environment_passes(self):  # G1 control
        self.setup_repo()
        for parts in (1, 2, 3):
            code, out, err = self.summary(parts, self.valid_env(parts))
            self.assertEqual(code, 0, (parts, out))

    def test_a_job_index_outside_the_closed_grammar_fails_the_summary(self):  # F3: one subtest per member
        self.setup_repo()
        bad = {"k=0": "0", "k past the maximum": "21", "k far past the maximum": "99", "leading zero": "01", "double zero": "00",
               "non-ASCII digit": "٣", "full-width digit": "１", "empty": "", "sign": "+1", "negative": "-1",
               "space": " 1", "trailing newline": "1\n", "decimal point": "1.0", "text": "x"}
        for label, suffix in bad.items():
            for kind in ("RESULT", "LINES"):
                with self.subTest((label, kind)):
                    env = self.valid_env(2)
                    env["MUTANT_%s_%s" % (kind, suffix)] = "failure" if kind == "RESULT" else "g1: ERROR | y\nghost: TIMEOUT | z"
                    code, out, err = self.summary(2, env)
                    self.assertEqual(code, 1, (label, out))
                    self.assertRegex(out, r"(?m)^FAIL env 'MUTANT_%s_.*': job index .* is outside 1\.\.20$" % kind)
        env = self.valid_env(2)  # names that only look similar are not job names
        env.update({"MUTANT_X_9": "1", "XMUTANT_RESULT_9": "1", "mutant_result_9": "1", "MUTANT_RESULTS_9": "1"})
        self.assertEqual(self.summary(2, env)[0], 0)
        env = self.valid_env(2)  # a result under a canonical index 1..20 is no name this summary reads: it is ignored
        env["MUTANT_RESULT_7"] = "failure"
        self.assertEqual(self.summary(2, env)[0], 0)
        env = self.valid_env(2)  # lines under a canonical index above the plan's parts must be empty
        env["MUTANT_LINES_7"] = "g1: ERROR | y"
        code, out, err = self.summary(2, env)
        self.assertEqual(code, 1, out)
        self.assertRegex(out, r"(?m)^FAIL job 7: lines past the plan's 2 parts")

    # Every character at which str.splitlines cuts a line besides "\n" (and the pair "\r\n"), and every whitespace-only
    # line that str.strip drops: none of them separates or blanks a line of the closed grammar, which cuts at "\n" only.
    SEPARATORS = ["\x85", " ", " ", "\x0b", "\x0c", "\x1c", "\x1d", "\x1e", "\r", "\r\n"]
    BLANKS = ["\xa0", "　", "\x1f", " ", "\t", " ", " ", " ", " ", "\x1f\x1f", " \t "]
    DETAIL_CHARS = ["\U0001fae0", "é", "\x7f", "\x01", "‮", "퟿"]  # U+1FAE0: assigned in Unicode 14 (3.13), not 13 (3.9)
    RAW_SEPARATORS = ["\x85"," ", " ", "\x0b", "\x0c", "\x1c", "\x1d", "\x1e", "\r"]
    RESULTS = ["success", "failure", "cancelled", "skipped", "", "Success", "success ", " success", "success\n", "\x85",
               "ok", " ", "null", "SUCCESS", "success\x00x", "‮success"]
    PATHS = ["g out", "g'out", "g\"out", "géout", "g\nout", "g;out", "g$(x)out", "-gout", "g\U0001fae0out"]  # names a file can have
    SURROGATES = ["\ud800", "\udbff", "\udfff", "g\ud800out", "\ud83d" + "\ude00", "x\udc00"]  # lone surrogates: os.fsencode raises
    ESCAPED = ["\udc80", "\udcff", "g\udcc3out", "\udcc3", "\udce9\udca9"]  # surrogate-escaped bytes: fsencode gives bytes that are no UTF-8

    def lines_case(self, rng, env, k, kind, char=None):
        """(label, env, 1) of one case of the lines grammar: the part's lines are the valid ones with ``char`` (a separator
        between the first two lines, a whitespace-only line after the first, or a character in the detail of the first). The
        grammar cuts lines at "\\n" only and allows one line or an empty line, so every such text is unreadable: exit 1."""
        first, second, *rest = env["MUTANT_LINES_%d" % k].split("\n")
        if kind == "separator-between":
            char = char if char is not None else rng.choice(self.SEPARATORS)
            first = first + char + second
            second = None
        elif kind == "blank-line-of-whitespace":
            char = char if char is not None else rng.choice(self.BLANKS)
            first = first + "\n" + char
        else:
            char = char if char is not None else rng.choice(self.DETAIL_CHARS)
            first = first + " " + char
        env["MUTANT_LINES_%d" % k] = "\n".join([first] + ([second] if second is not None else []) + rest)
        return "%s=%r" % (kind, char), env, 1

    def mutations(self, rng, parts):
        """(label, env, expected exit code) of one generated case, built from the valid environment by one change whose
        verdict the closed grammar fixes: a part's job result must be exactly ``success``, its lines must be exactly the
        part's ids, cut at "\\n" only (an empty line, exactly "", is allowed; any other text is no line of the grammar), each
        line printable ASCII, and every job-looking name must carry a canonical index 1..parts."""
        env = self.valid_env(parts)
        k = rng.randint(1, parts)
        kind = rng.choice(["none", "result", "result-missing", "plan-result", "plan-result-missing", "lines-text", "lines-missing", "lines-empty", "blank-lines",
                           "separator-in-line", "extra-name", "duplicate-line", "unknown-id", "separator-between",
                           "blank-line-of-whitespace", "detail-char"])
        if kind in ("separator-between", "blank-line-of-whitespace", "detail-char"):
            return self.lines_case(rng, env, k, kind)
        if kind == "none":
            return kind, env, 0
        if kind in ("result", "plan-result"):
            text = rng.choice(self.RESULTS)
            env["MUTANT_RESULT" if kind == "result" else "MUTANT_PLAN_RESULT"] = text
            return "%s=%r" % (kind, text), env, 0 if text == "success" else 1
        if kind in ("result-missing", "plan-result-missing"):
            del env["MUTANT_RESULT" if kind == "result-missing" else "MUTANT_PLAN_RESULT"]
            return kind, env, 1
        if kind == "lines-text":
            text = "".join(rng.choice("\U0001fae0abcxyz: |\t\x7f\x01é퟿ \x85-_.") for _ in range(rng.randint(1, 40)))
            env["MUTANT_LINES_%d" % k] = text
            return "%s=%r" % (kind, text), env, 1
        if kind == "lines-missing":
            del env["MUTANT_LINES_%d" % k]
            return kind, env, 1
        if kind == "lines-empty":
            env["MUTANT_LINES_%d" % k] = ""
            return kind, env, 1
        if kind == "blank-lines":
            env["MUTANT_LINES_%d" % k] = "\n" * rng.randint(0, 3) + env["MUTANT_LINES_%d" % k].replace("\n", "\n" * rng.randint(1, 3)) + "\n\n"
            return kind, env, 0
        if kind == "separator-in-line":  # splitlines cuts the line: the second piece is no line of the grammar
            sep = rng.choice(self.SEPARATORS)
            env["MUTANT_LINES_%d" % k] = env["MUTANT_LINES_%d" % k] + sep + "tail"
            return "%s=%r" % (kind, sep), env, 1
        if kind == "extra-name":
            suffix = rng.choice(["0", str(parts + 1), "0%d" % k, "00", "٣", "", "1.0", "-1", " 1", "x"] + [str(parts + rng.randint(1, 50))])
            which = rng.choice(["RESULT", "LINES"])
            name = "MUTANT_%s_%s" % (which, suffix)
            env[name] = rng.choice(["success", "x"])
            canonical = suffix in {str(i) for i in range(1, 21)}
            return "%s=%r" % (kind, name), env, 0 if canonical and which == "RESULT" else 1  # a canonical result name is ignored
        if kind == "duplicate-line":
            first = env["MUTANT_LINES_%d" % k].splitlines()[0]
            env["MUTANT_LINES_%d" % k] += "\n" + first
            return kind, env, 1
        env["MUTANT_LINES_%d" % k] += "\nghost: KILLED | x"  # unknown-id
        return kind, env, 1

    def test_generated_environments_get_the_verdict_of_the_closed_grammar(self):  # G1: seeded generator, through main()
        seed = 20261126
        self.setup_repo()
        rng = random.Random(seed)
        for n in range(150):
            parts = rng.choice([1, 2, 3])
            label, env, want = self.mutations(rng, parts)
            code, out, err = self.summary(parts, env)
            self.assertEqual(code, want, "seed=%d case=%d parts=%d %s\n%s" % (seed, n, parts, label, out))
            self.assertEqual(err, "", "seed=%d case=%d" % (seed, n))

    def test_a_detail_of_every_printable_ascii_character_and_a_line_without_detail_are_accepted(self):  # F-20261126-5ssd control
        self.setup_repo()
        env = self.valid_env(1)
        printable = "".join(chr(c) for c in range(0x20, 0x7f))
        lines = env["MUTANT_LINES_1"].split("\n")
        lines[0] = "s1: KILLED | " + printable
        lines[1] = lines[1].split(" ")[0] + " KILLED"  # a line with no detail at all
        env["MUTANT_LINES_1"] = "\n".join(lines)
        code, out, err = self.summary(1, env)
        self.assertEqual(code, 0, out)

    def test_every_separator_and_whitespace_line_of_the_pool_is_refused(self):  # F-20261126-5ssd: one case per member, seeded
        seed = 20261127
        self.setup_repo()
        rng = random.Random(seed)
        self.assertEqual(self.RAW_SEPARATORS, self.SEPARATORS[:-1])  # the escapes above are the literal characters
        members = ([("separator-between", c) for c in self.SEPARATORS] + [("blank-line-of-whitespace", c) for c in self.BLANKS]
                   + [("detail-char", c) for c in self.DETAIL_CHARS] + [("separator-at-the-end", c) for c in self.SEPARATORS])
        for n, (kind, char) in enumerate(members):
            parts = rng.choice([1, 2, 3])
            env = self.valid_env(parts)
            k = rng.randint(1, parts)
            if kind == "separator-at-the-end":  # a valid last line followed by the separator only
                env["MUTANT_LINES_%d" % k] += char
                label = "%s=%r" % (kind, char)
            else:
                label, env, _ = self.lines_case(rng, env, k, kind, char)
            code, out, err = self.summary(parts, env)
            why = "seed=%d case=%d parts=%d k=%d %s\n%s" % (seed, n, parts, k, label, out)
            self.assertEqual(code, 1, why)
            if char.isascii():
                self.assertRegex(out, r"(?m)^FAIL (job %d: unreadable line|s\d: no line)" % k, why)
            else:  # (edited on purpose, CI30.T: the transport refuses non-ASCII text before any line is read)
                self.assertRegex(out, r"(?m)^FAIL job %d: undecodable lines \(not ASCII\)$" % k, why)
            self.assertEqual(err, "", why)
        for n in range(20):  # the valid environment and the empty lines of "\n" stay accepted (control)
            parts = rng.choice([1, 2, 3])
            env = self.valid_env(parts)
            k = rng.randint(1, parts)
            env["MUTANT_LINES_%d" % k] = "\n" * rng.randint(1, 3) + env["MUTANT_LINES_%d" % k].replace("\n", "\n" * rng.randint(1, 3)) + "\n"
            self.assertEqual(self.summary(parts, env)[0], 0, "seed=%d control %d" % (seed, n))

    @contextlib.contextmanager
    def creates_only_in(self, box, swap=None):
        """F-20261214-642g, a tripwire on ``os.open`` as ``tests.ci_mutants`` calls it. The writer opens ``/`` and creates the output with ``dir_fd``, so a relative path is never
        resolved against the working directory: an open that creates a file (``O_CREAT``) in a directory that is not ``box`` or
        one of its subdirectories (compared by device and inode: ``/dev/fd/N`` is not portable) raises AssertionError before
        anything is created. The real open is called for every other open, and for a create that is let through.
        ``swap``, when given, is called once, just before the first open of ``/``: the moment between the check of the path and
        its use (H1; it is the first open of the writer: the runner opens its own files by path under the repository root).
        Yields (the names of the creating opens let through, a list that holds one item once ``swap`` has run)."""
        real_open, let_through, fired = os.open, [], []

        def guarded(path, flags, mode=0o777, *, dir_fd=None):
            if swap is not None and path == "/" and not fired:
                fired.append(1)
                swap()
            if dir_fd is not None and flags & os.O_CREAT:
                inside = {(st.st_dev, st.st_ino) for st in [os.stat(box)] + [
                    os.stat(os.path.join(top, name)) for top, names, _ in os.walk(box) for name in names]}
                here = os.fstat(dir_fd)
                if (here.st_dev, here.st_ino) not in inside:
                    raise AssertionError("an open would create %r outside the sandbox %s" % (path, box))
                let_through.append(path)
            return real_open(path, flags, mode, dir_fd=dir_fd)
        with mock.patch.object(ci_mutants.os, "open", guarded):
            yield let_through, fired

    def test_the_output_matrix_tripwire_refuses_a_create_outside_the_sandbox(self):  # F-20261214-642g: the seam above works
        box, other = os.path.join(self.tmp, "box"), os.path.join(self.tmp, "other")
        os.makedirs(os.path.join(box, "sub", "deeper"))
        os.mkdir(other)
        outside = os.path.join(other, "out.txt")  # a sibling of the box: where a create through a broken sandbox would land, not ``/``
        with self.creates_only_in(box) as (let_through, fired):
            with self.assertRaises(AssertionError):
                ci_mutants._write_output({"GITHUB_OUTPUT": outside}, [("suite", "true", False)])
        self.assertEqual((let_through, fired), ([], []))
        self.assertFalse(os.path.exists(outside))  # raised before the file was created
        for inside in (os.path.join(box, "x.txt"), os.path.join(box, "sub", "deeper", "y.txt")):  # the box and a subdirectory
            with self.creates_only_in(box) as (let_through, fired):
                self.assertEqual(ci_mutants._write_output({"GITHUB_OUTPUT": inside}, [("suite", "true", False)]), "")
            self.assertEqual(let_through, [os.fsencode(os.path.basename(inside))])  # (the writer passes each name as bytes)
            with open(inside, encoding="utf-8") as fh:
                self.assertEqual(fh.read(), "suite=true\n")
        calls = []  # the swap runs once, before the first open of ``/``, and the write after it is let through
        with self.creates_only_in(box, lambda: calls.append(os.path.exists(os.path.join(box, "z.txt")))) as (let_through, fired):
            self.assertEqual(ci_mutants._write_output({"GITHUB_OUTPUT": os.path.join(box, "z.txt")}, [("a", "1", False)]), "")
        self.assertEqual((calls, fired, len(let_through)), ([False], [1], 1))

    def bounded(self, fn, release, what):
        """``fn()`` run in a thread joined with a timeout. On timeout ``release()`` frees the thread (it is called until the
        thread ends), then the test fails: a blocked open is a failure, never a hang. An exception of ``fn`` is re-raised."""
        result = {}

        def work():
            try:
                result["r"] = fn()
            except BaseException as err:  # noqa: BLE001 - re-raised in the test thread
                result["e"] = err
        thread = threading.Thread(target=work, daemon=True)
        thread.start()
        thread.join(20)
        if thread.is_alive():
            for _ in range(100):
                release()
                thread.join(0.1)
                if not thread.is_alive():
                    break
            self.fail("the run blocked (%s)" % what)
        if "e" in result:
            raise result["e"]
        return result["r"]

    def test_generated_github_output_values_get_the_verdict_of_the_closed_grammar(self):  # G1, H1: seeded, through main()
        seed = 20261126
        self.repo()
        rng = random.Random(seed)
        kinds = ["missing", "empty", "relative", "directory", "fifo", "fifo-with-reader", "symlink", "dangling-symlink",
                 "new-file", "nested-new-file", "existing-file", "write-only-file", "nul", "lone-surrogate",
                 "surrogate-escaped", "escaped-utf8-alias", "long-name", "long-parent", "long-path", "no-file-name",
                 "symlinked-parent", "parent-swapped", "final-swapped", "file-as-parent", "fifo-as-parent"]
        umask = os.umask(0)
        os.umask(umask)
        self.assertEqual(os.path.realpath(self.tmp), self.tmp)  # no component above a sandbox is a symbolic link
        fds = []
        self.addCleanup(lambda: [os.close(fd) for fd in fds])
        for n in range(len(kinds) + 60):  # every kind once, then a seeded draw
            kind = kinds[n] if n < len(kinds) else rng.choice(kinds)
            box = os.path.join(self.tmp, "out%d" % n)  # the sandbox of the case: every path below it
            os.mkdir(box)
            name = rng.choice(self.PATHS)
            path = os.path.join(box, name)
            target = os.path.join(box, "target")
            with open(target, "wb") as fh:
                fh.write(b"KEEP\n")
            env, want, swap, none_made = {}, 1, None, False  # none_made: the case must leave nothing but ``target`` in the box
            if kind == "missing":
                want = 0
            elif kind == "empty":
                env["GITHUB_OUTPUT"] = ""
            elif kind == "relative":
                env["GITHUB_OUTPUT"] = rng.choice(["out.txt", "./out.txt", "a/b.txt", name, "../x"])
            elif kind == "nul":
                env["GITHUB_OUTPUT"] = path + "\0x"
            elif kind == "directory":
                os.mkdir(path)
                env["GITHUB_OUTPUT"] = path
            elif kind in ("fifo", "fifo-with-reader"):
                os.mkfifo(path)
                if kind == "fifo-with-reader":
                    fds.append(os.open(path, os.O_RDONLY | os.O_NONBLOCK))
                env["GITHUB_OUTPUT"] = path
            elif kind == "symlink":
                os.symlink(target, path)
                env["GITHUB_OUTPUT"] = path
            elif kind == "dangling-symlink":
                os.symlink(os.path.join(box, "nothing"), path)
                env["GITHUB_OUTPUT"] = path
            elif kind in ("lone-surrogate", "surrogate-escaped"):  # no valid UTF-8 path: a named refusal, not a traceback
                env["GITHUB_OUTPUT"] = box + "/" + rng.choice(self.SURROGATES if kind == "lone-surrogate" else self.ESCAPED)
                none_made = True
            elif kind == "escaped-utf8-alias":  # surrogate-escaped bytes that are valid UTF-8 spell a valid path: accepted
                env["GITHUB_OUTPUT"] = box + "/g\udcc3\udca9out"
                path = os.path.join(box, "géout")
                want = 0
            elif kind == "long-name":
                env["GITHUB_OUTPUT"] = box + "/" + "x" * rng.choice([256, 300, 1000, 5000])  # more than 255 bytes: ENAMETOOLONG
                none_made = True
            elif kind == "long-parent":
                env["GITHUB_OUTPUT"] = box + "/" + "y" * rng.choice([256, 4096]) + "/out"
                none_made = True
            elif kind == "long-path":  # every component is short; the whole path is longer than PATH_MAX and does not exist
                env["GITHUB_OUTPUT"] = box + "".join("/" + "d" * 100 for _ in range(rng.randint(11, 60))) + "/out"
                none_made = True
            elif kind == "no-file-name":  # a path that does not end in a file name
                env["GITHUB_OUTPUT"] = rng.choice([box + "/", box + "/out/", box + "//", box + "/out//", "/", "//", "///"])
                none_made = True
            elif kind in ("symlinked-parent", "parent-swapped"):
                real, elsewhere = os.path.join(box, "real"), os.path.join(box, "elsewhere")
                os.makedirs(os.path.join(real, "sub"))
                os.makedirs(os.path.join(elsewhere, "sub"))
                os.makedirs(os.path.join(elsewhere, "d2"))  # what the swapped link of the parent kind leads to
                if kind == "symlinked-parent":  # a symbolic link is a component of the parent chain at the check
                    link = rng.choice(["link", "a/link", "a/b/link"])
                    os.makedirs(os.path.dirname(os.path.join(box, link)) or box, exist_ok=True)
                    os.symlink(rng.choice([real, os.path.relpath(real, os.path.dirname(os.path.join(box, link)))]),
                               os.path.join(box, link))
                    env["GITHUB_OUTPUT"] = os.path.join(box, link, rng.choice(["", "sub/"]) + "out")
                else:  # a real directory at the check, swapped for a link after it (while the runner holds the path)
                    chain = os.path.join(box, "d1", "d2")
                    os.makedirs(chain)
                    env["GITHUB_OUTPUT"] = os.path.join(chain, "out")
                    held = rng.choice([os.path.join(box, "d1"), chain])

                    def swap(held=held):
                        os.rename(held, held + ".aside")
                        os.symlink(os.path.join(elsewhere, "sub") if held == chain else elsewhere, held)
            elif kind in ("file-as-parent", "fifo-as-parent"):  # a parent that is no directory: a regular file, or a FIFO
                holder = os.path.join(box, "holder")  # (a FIFO nobody has open: opening it without O_DIRECTORY blocks)
                if kind == "file-as-parent":
                    with open(holder, "wb") as fh:
                        fh.write(b"KEEP\n")
                else:
                    os.mkfifo(holder)
                env["GITHUB_OUTPUT"] = holder + "/out"
            elif kind == "final-swapped":  # the file does not exist at the check; a link is there when it is opened
                env["GITHUB_OUTPUT"] = path

                def swap():
                    os.symlink(target, path)
            else:
                if kind in ("existing-file", "write-only-file"):
                    with open(path, "wb") as fh:
                        fh.write(b"BEFORE\n")
                    if kind == "write-only-file":
                        os.chmod(path, 0o200)  # a file that can be appended to but not read
                if kind == "nested-new-file":
                    path = os.path.join(box, "d1", "d2", name)
                    os.makedirs(os.path.dirname(path))
                env["GITHUB_OUTPUT"] = path
                want = 0
            fifo = {"fifo": path, "fifo-as-parent": os.path.join(box, "holder")}.get(kind)

            def release():  # a reader frees a blocked writer, a writer frees a blocked reader
                for flag in (os.O_RDONLY, os.O_WRONLY):
                    try:
                        fds.append(os.open(fifo, flag | os.O_NONBLOCK))
                    except OSError:
                        pass
            with self.creates_only_in(box, swap) as (let_through, fired):  # (edited on purpose, F-20261214-642g and CI30.T part 2)
                code, out, err = self.bounded(lambda: self.call(self.argv(), execute=Fake(self.root), env=env), release,
                                              "seed=%d case=%d kind=%s: O_NONBLOCK is missing from the open of GITHUB_OUTPUT"
                                              % (seed, n, kind))
            why = "seed=%d case=%d kind=%s path=%r\n%s" % (seed, n, kind, env.get("GITHUB_OUTPUT"), out)
            self.assertEqual(code, want, why)
            self.assertEqual(err, "", why)
            self.assertEqual(bool(fired), swap is not None, why)  # the swap ran after the runner had checked the path
            if kind in ("missing", "empty", "relative", "nul", "lone-surrogate", "surrogate-escaped", "no-file-name"):
                self.assertEqual(let_through, [], why)  # refused (or nothing to write) before any file was opened for creation
            if kind in ("new-file", "nested-new-file", "existing-file", "write-only-file", "escaped-utf8-alias"):
                self.assertEqual(len(let_through), 1, why)  # the one create of the output file, inside the sandbox
            if want:
                self.assertRegex(out, r"(?m)^ERROR output: ", why)
            if kind in ("lone-surrogate", "surrogate-escaped"):  # the same refusal on every platform, not an open that fails
                self.assertRegex(out, r"(?m)^ERROR output: GITHUB_OUTPUT must be valid UTF-8 text", why)
                self.assertTrue(out.isascii(), why)  # the name is shown escaped: a lone surrogate would break a real stdout
            if kind == "no-file-name":
                self.assertRegex(out, r"(?m)^ERROR output: GITHUB_OUTPUT must name a file", why)
            if kind in ("symlink", "dangling-symlink", "final-swapped"):
                with open(target, "rb") as fh:
                    self.assertEqual(fh.read(), b"KEEP\n", why)  # nothing written through the link
                self.assertFalse(os.path.exists(os.path.join(box, "nothing")), why)
            if none_made:
                self.assertEqual(sorted(os.listdir(box)), ["target"], why)
            if kind in ("symlinked-parent", "parent-swapped"):
                for top in (os.path.join(box, "real"), os.path.join(box, "elsewhere")):
                    self.assertFalse([f for _, _, files in os.walk(top) for f in files if f == "out"], why)  # nothing written through
            if kind in ("new-file", "nested-new-file", "escaped-utf8-alias"):  # a created file has the mode of open(..., 0o666)
                self.assertEqual(stat.S_IMODE(os.stat(path).st_mode), 0o666 & ~umask, why)
            if kind in ("new-file", "nested-new-file", "existing-file", "write-only-file", "escaped-utf8-alias"):
                os.chmod(path, 0o600)
                with open(path, "rb") as fh:
                    text = fh.read().decode("utf-8")
                self.assertTrue(text.startswith("BEFORE\nlines_1=zlib1:" if kind in ("existing-file", "write-only-file")
                                                else "lines_1=zlib1:"), why)  # (edited on purpose, CI30.T: was "lines_1<<ci_mutants_")
                self.assertIn("i1: SURVIVED", "\n".join(unwire(re.search(r"(?m)^lines_1=(zlib1:[^\n]*)$", text).group(1))), why)
            if kind == "relative":
                self.assertEqual(self.status(), "", why)  # nothing was written below the repository root either
            self.assertEqual(self.status(), "", why)


class DocstringTest(unittest.TestCase):  # F-20261126-pwu6: the docs of the path rule name the link-count refusal
    def test_the_module_docstring_and_regular_problem_name_the_hard_link_refusal(self):  # F5
        doc = " ".join(ci_mutants.__doc__.split())
        rule = doc[doc.index("A path is relative"):doc.index("must occur exactly once")]
        self.assertIn("exactly one hard link", rule)
        self.assertIn("exactly one hard link", " ".join(ci_mutants._regular_problem.__doc__.split()))
        self.assertIn("exactly one hard link", " ".join(ci_mutants.open_target.__doc__.split()))  # already stated there

    def test_the_docs_state_the_baseline_per_kill_tuple(self):  # F-20261126-bfmx: each tuple as it is run, not each module
        doc = " ".join(ci_mutants.__doc__.split())
        self.assertIn("``run`` baselines each distinct KILL tuple of its part exactly as it is run (the same modules in the "
                      "same order, on both interpreters)", doc)
        stale = re.compile(r"(every|each|per|one)[ -](killing )?" + "mod" + "ule", re.I)  # (the word is split: this file is scanned)
        for rel in ("tests/ci_mutants.py", "tests/test_ci_mutants.py"):
            source = repo_text(rel)
            texts = [t.string for t in tokenize.generate_tokens(io.StringIO(source).readline) if t.type == tokenize.COMMENT]
            tree = ast.parse(source)
            texts += [ast.get_docstring(n) or "" for n in ast.walk(tree)
                      if isinstance(n, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef))]
            for text in texts:
                for sentence in re.split(r"(?<=[.;])\s+"," ".join(text.split())):
                    if re.search("baselin", sentence, re.I):  # every sentence of a docstring or comment that names the baseline
                        self.assertIsNone(stale.search(sentence), (rel, sentence))

    def test_the_docs_state_the_grammar_of_the_job_lines_the_output_path_and_the_closure(self):  # F-20261126-5ssd, uvbz, 7bbd
        doc = " ".join(ci_mutants.__doc__.split())
        for needle in ("separated by \"\\n\" only", "printable ASCII", "valid UTF-8", "a symbolic link in any component",
                       "ERROR output:", "ERROR oracle", "larger than 8 MiB"):
            self.assertIn(needle, doc)


# ---- Task CImut T2: sample, GUARD, the plan and its parts -------------------------------------------------------------
class SampleTest(unittest.TestCase):  # row 5, 6, 21
    ABC = ["a", "b", "c", "d", "e", "f", "g", "h"]
    SEED = "7:" + "a" * 40 + "\0" + ".strict-delivery/mutants/CI9.py"

    def test_the_count_is_ceil_of_n_times_percent_over_100(self):  # row 5: hand-written table of (n, percent) -> size
        sizes = {0: (0, 0, 0), 1: (1, 1, 1), 3: (1, 1, 3), 4: (1, 1, 4), 5: (1, 2, 5), 100: (1, 25, 100)}
        for n, want in sizes.items():
            ids = ["id%03d" % i for i in range(n)]
            for percent, size in zip((1, 25, 100), want):
                with self.subTest((n, percent)):
                    got = ci_mutants.sample(ids, "seed", percent)
                    self.assertEqual(len(got), size)
                    self.assertEqual(got, sorted(got))
                    self.assertTrue(set(got) <= set(ids))
                    self.assertEqual(len(set(got)), len(got))
        self.assertEqual(ci_mutants.sample(["b", "a"], "s", 100), ["a", "b"])  # everything, sorted

    def test_hand_computed_samples(self):  # row 5: sha256 of seed + NUL + id, ranked by hex then id, computed once by hand
        # (a script printed the digests of a..h; the first digits: f 156893b2, c 2700f388, a 33303b93, b 549fce92 ...)
        self.assertEqual(ci_mutants.sample(self.ABC, self.SEED, 25), ["c", "f"])
        self.assertEqual(ci_mutants.sample(self.ABC, self.SEED, 50), ["a", "b", "c", "f"])
        self.assertEqual(ci_mutants.sample(self.ABC, self.SEED, 1), ["f"])
        self.assertEqual(ci_mutants.sample(self.ABC, self.SEED.replace("7:", "8:"), 25), ["g", "h"])  # another pull request
        self.assertEqual(ci_mutants.sample(self.ABC, self.SEED.replace("a" * 40, "b" * 40), 25), ["a", "c"])  # another head
        twelve = ["i%02d" % k for k in range(1, 13)]
        self.assertEqual(ci_mutants.sample(twelve, "5:" + "c" * 40 + "\0T", 25), ["i01", "i07", "i08"])
        self.assertEqual(ci_mutants.sample(["z", "é", "\U0001fae8"], "x", 1), ["\U0001fae8"])  # the same on 3.9 and 3.13

    def test_a_tie_is_broken_by_the_id_and_the_order_of_the_input_does_not_matter(self):  # row 5
        self.assertEqual(ci_mutants.sample(list(reversed(self.ABC)), self.SEED, 25), ["c", "f"])
        for percent in (1, 25, 50, 100):  # a smaller percent is a prefix of the ranking of a larger one
            small = ci_mutants.sample(self.ABC, self.SEED, percent)
            large = ci_mutants.sample(self.ABC, self.SEED, min(100, percent + 25))
            self.assertTrue(set(small) <= set(large), percent)

    def refused(self, label, needle, *args):
        with self.assertRaises(ci_mutants._Refused, msg=label) as caught:
            ci_mutants.sample(*args)
        self.assertTrue(str(caught.exception).startswith(needle + " "), (label, str(caught.exception)))

    def test_exact_types(self):  # row 21
        self.assertEqual(ci_mutants.sample(["a"], "s", 50), ["a"])
        for label, ids in (("list subclass", ListSub(["a"])), ("tuple", ("a",)), ("a set", {"a"}), ("a generator", (i for i in "a")),
                           ("None", None), ("a str", "ab"), ("str subclass item", [StrSub("a")]), ("int item", ["a", 1]),
                           ("bytes item", [b"a"]), ("a duplicate", ["a", "a"])):
            with self.subTest(label):
                self.refused(label, "ids must be", ids, "s", 50)
        for label, seed in (("str subclass", StrSub("s")), ("bytes", b"s"), ("None", None), ("int", 7)):
            with self.subTest(label):
                self.refused(label, "seed must be", ["a"], seed, 50)
        for label, percent in (("True", True), ("False", False), ("int subclass", IntSub(25)), ("0", 0), ("101", 101), ("-1", -1),
                               ("float", 25.0), ("str", "25"), ("None", None)):
            with self.subTest(label):
                self.refused(label, "percent must be", ["a"], "s", percent)
        for label, ids, seed in (("lone surrogate id", ["a\ud800"], "s"), ("lone surrogate seed", ["a"], "s\udfff")):
            with self.subTest(label):
                with self.assertRaises(ci_mutants._Refused):
                    ci_mutants.sample(ids, seed, 25)

    def test_the_percent_constant(self):  # row 5
        self.assertEqual((ci_mutants.SAMPLE_PERCENT, ci_mutants.IDS_PER_PART, ci_mutants.MAX_PARTS), (25, 8, 20))


def expected_sample(ids, seed, percent):
    """The sample, written again from the brief with hashlib (the test's own copy of the rule)."""
    ranked = sorted((hashlib.sha256((seed + "\0" + i).encode("utf-8")).hexdigest(), i) for i in ids)
    return sorted(i for _, i in ranked[:(len(ids) * percent + 99) // 100])


def plan_lines(out):
    """{id: text after the id} of the plan's id lines."""
    return {ln.split()[1]: " ".join(ln.split()[2:]) for ln in out.splitlines() if ln.startswith("  ")}


class GuardTableTest(Fx):  # rows 3, 4, 0b
    def test_absent_and_exact_tuples_are_read(self):  # row 3
        for extra in ("", "GUARD = ('i1',)\n", "GUARD = ('i1', 'i2')\n", "GUARD = ()\n", "# a comment\nGUARD = ('i2',)\n"):
            with self.subTest(extra):
                self.repo({TABLE: SIMPLE + extra})
                code, out, err = self.call(self.argv("plan"))
                self.assertEqual((code, err), (0, ""), out)

    def test_refused_guards_name_the_table(self):  # row 4
        for name, extra, needle in (
                ("list", "GUARD = ['i1']\n", "GUARD must be an exact tuple of ids of M"),
                ("set", "GUARD = {'i1'}\n", "GUARD must be an exact tuple of ids of M"),
                ("str", "GUARD = 'i1'\n", "GUARD must be an exact tuple of ids of M"),
                ("non-str item", "GUARD = (1,)\n", "GUARD item is not a str"),
                ("None item", "GUARD = (None,)\n", "GUARD item is not a str"),
                ("id not in M", "GUARD = ('zz',)\n", "GUARD item is not an id of M"),
                ("U+1FAE8 item", "GUARD = ('\U0001fae8',)\n", "GUARD item is not an id of M"),
                ("duplicate", "GUARD = ('i1', 'i1')\n", "GUARD names this id twice"),
                ("non-literal", "GUARD = tuple(['i1'])\n", "GUARD is not a literal"),
                ("non-literal name", "GUARD = (KILL,)\n", "GUARD is not a literal"),
                ("assigned twice", "GUARD = ('i1',)\nGUARD = ('i2',)\n", "GUARD is assigned twice"),
                ("annotated", "GUARD: tuple = ('i1',)\n", "only the literal assignments"),
                ("augmented", "GUARD = ('i1',)\nGUARD += ('i2',)\n", "only the literal assignments")):
            with self.subTest(name):
                errs = self.only_error(name, needle, SIMPLE + extra)
                self.assertTrue(all(ln.isascii() for ln in errs), errs)

    def test_a_tuple_subclass_and_a_str_subclass_item_are_refused(self):  # row 4: no literal can be one: the parser is made to yield it
        real = ci_mutants.ast.literal_eval
        for name, make, needle in (("tuple subclass", lambda v: TupleSub(v), "GUARD must be an exact tuple of ids of M"),
                                   ("str subclass item", lambda v: tuple(StrSub(i) for i in v), "GUARD item is not a str")):
            def literal_eval(node, make=make):
                value = real(node)
                return make(value) if value == ("i1",) else value
            with self.subTest(name), mock.patch.object(ci_mutants.ast, "literal_eval", literal_eval):
                self.only_error(name, needle, SIMPLE + "GUARD = ('i1',)\n")

    def test_the_item_is_named_in_the_error(self):  # row 4
        errs = self.only_error("named", "GUARD item is not an id of M", SIMPLE + "GUARD = ('zz',)\n")
        self.assertIn("ERROR table %s id zz: GUARD item is not an id of M" % TABLE, errs)

    def test_u1fae8_in_an_id_is_refused_whole(self):  # row 0b
        m = {"i\U0001fae8": ("src/a.py", "a + b", "a - b")}
        errs = self.only_error("id", "id must be ASCII", table(m, {"i\U0001fae8": ("tests.test_a",)}))
        self.assertEqual(errs, [r"""ERROR table %s id 'i\U0001fae8': id must be ASCII [A-Za-z0-9][A-Za-z0-9._-]{0,63}""" % TABLE])


class GuardChangedTest(Fx):  # row 7, 8
    OLD = "GUARD_A\nGUARD_B\nGUARD_C\n"  # lines 3 to 5 of BASE_G
    BASE_G = "line1\nline2\nGUARD_A\nGUARD_B\nGUARD_C\nline6\nline7\n"

    def case(self, head_g, base_g=BASE_G, guard="('g1',)", old=OLD, mutate=None):
        """The line the pull-request plan prints for g1 when src/g.py is ``base_g`` at the merge base and ``head_g`` at the
        head and nothing is sampled (so only a changed guard condition can run it)."""
        extra = "" if guard is None else "GUARD = %s\n" % guard
        text = table({"g1": ("src/g.py", old, "X")}, {"g1": ("tests.test_a",)}, extra)
        self.repo({TABLE: text}, base_extra={} if base_g is None else {"src/g.py": base_g},
                  head_extra={} if head_g is None else {"src/g.py": head_g})
        if mutate:
            mutate()
        head = git(self.root, "rev-parse", "HEAD")
        with mock.patch.object(ci_mutants, "sample", lambda ids, seed, percent: []):
            code, out, err = self.call(self.argv("plan", mode="pr", head=head))
        self.assertEqual((code, err), (0, ""), out)
        return plan_lines(out)["g1"]

    def edit(self, n, text="changed"):
        lines = self.BASE_G.split("\n")
        lines[n - 1] = text
        return "\n".join(lines)

    def drop(self, n):
        lines = self.BASE_G.split("\n")
        del lines[n - 1]
        return "\n".join(lines)

    def test_the_target_added_is_changed(self):  # row 7
        self.assertEqual(self.case(self.BASE_G, base_g=None), "RUN guard changed")

    def test_a_hunk_on_the_first_middle_and_last_line_is_changed(self):  # row 7
        for n in (3, 4, 5):
            with self.subTest(n):
                head_g = self.edit(n, "GUARD_Z")  # old is the block as it reads at the head
                self.assertEqual(self.case(head_g, old="\n".join(head_g.split("\n")[2:5]) + "\n"), "RUN guard changed")

    def test_a_hunk_one_line_before_and_after_is_unchanged(self):  # row 7
        for n in (2, 6):
            with self.subTest(n):
                self.assertEqual(self.case(self.edit(n)), "NOT_SAMPLED")

    def test_a_pure_deletion_at_the_boundary_is_changed(self):  # row 7: +c,0 touches c and c+1
        self.assertEqual(self.case(self.drop(2)), "RUN guard changed")  # +1,0 and the block now starts at line 2: c = first - 1
        self.assertEqual(self.case(self.drop(6)), "RUN guard changed")  # +5,0 and the block ends at line 5: c = last
        self.assertEqual(self.case(self.drop(1)), "NOT_SAMPLED")  # +0,0, the block now starts at line 2: touches 0 and 1
        self.assertEqual(self.case(self.drop(7)), "NOT_SAMPLED")  # +6,0, the block ends at line 5: touches 6 and 7

    def test_a_pure_insertion_at_the_boundary(self):  # row 7: -a,0 +c,d is a hunk of the lines c..c+d-1
        lines = self.BASE_G.split("\n")
        inside = "\n".join(lines[:3] + ["new"] + lines[3:])
        self.assertEqual(self.case(inside, old="new\n"), "RUN guard changed")  # not part of OLD: old is now the new line alone
        before = "\n".join(lines[:2] + ["new"] + lines[2:])  # inserted at line 3, the block now lines 4 to 6
        self.assertEqual(self.case(before), "NOT_SAMPLED")
        after = "\n".join(lines[:5] + ["new"] + lines[5:])  # inserted at line 6, the block still lines 3 to 5
        self.assertEqual(self.case(after), "NOT_SAMPLED")

    def test_no_change_is_unchanged(self):  # row 7
        self.assertEqual(self.case(self.BASE_G), "NOT_SAMPLED")

    def test_an_unreadable_diff_is_changed(self):  # row 7: fail closed
        real = subprocess.run

        def failing(cmd, *a, **kw):
            if "diff" in cmd and "-U0" in cmd:
                return subprocess.CompletedProcess(cmd, 128, b"", b"fatal")
            return real(cmd, *a, **kw)
        with mock.patch.object(ci_mutants.subprocess, "run", failing):
            self.assertEqual(self.case(self.edit(2)), "RUN guard changed")  # (the change itself is outside the block)

    def test_output_the_reader_cannot_read_is_changed(self):  # row 7: fail closed
        real = subprocess.run
        outputs = {"bad header": b"@@ -1 +x @@\n", "a hunk header with a long number": b"@@ -1 +%s @@\n" % (b"9" * 4301),
                   "a binary file": b"Binary files a/src/g.py and b/src/g.py differ\n", "a mode line": b"old mode 100644\nnew mode 100755\n",
                   "empty line": b"\n", "text only": b"nothing here\n", "no hunk": b"diff --git a/src/g.py b/src/g.py\nindex 1..2 100644\n"}
        for label, text in outputs.items():
            def fake(cmd, *a, text=text, **kw):
                if "diff" in cmd and "-U0" in cmd:
                    return subprocess.CompletedProcess(cmd, 0, text, b"")
                return real(cmd, *a, **kw)
            with self.subTest(label), mock.patch.object(ci_mutants.subprocess, "run", fake):
                self.assertEqual(self.case(self.BASE_G), "RUN guard changed")

    def test_the_mode_change_of_the_target_is_unreadable_and_changed(self):  # row 7: through the real git
        def chmod():
            git(self.root, "update-index", "--chmod=+x", "src/g.py")
            git(self.root, "commit", "-q", "-m", "mode")
        self.assertEqual(self.case(self.BASE_G, mutate=chmod), "RUN guard changed")

    def test_the_target_deleted_runs_and_the_run_reports_it(self):  # row 7
        def delete():
            git(self.root, "rm", "-q", "src/g.py")
            git(self.root, "commit", "-q", "-m", "delete the target")
        # the file is in the base and gone at the head: the diff is a deletion
        self.assertEqual(self.case(None, mutate=delete), "RUN guard changed")
        self.assertFalse(os.path.exists(os.path.join(self.root, "src/g.py")))
        fake = Fake(self.root)
        code, out, err = self.call(self.argv(mode="pr", head=git(self.root, "rev-parse", "HEAD")), execute=fake)
        self.assertEqual(code, 1, out)  # the runner's path check reports a target that is no tracked file (an ERROR line)
        self.assertRegex(out, r"(?m)^g1: ERROR \| path 'src/g.py' is not a tracked regular file$")

    def test_old_that_does_not_occur_once_is_changed_and_not_applied(self):  # row 7
        self.assertEqual(self.case(self.BASE_G, old="GUARD_Q\n"), "RUN guard changed")
        self.assertEqual(self.case(self.BASE_G.replace("line6", "GUARD_A"), base_g=self.BASE_G.replace("line6", "GUARD_A"),
                                   old="GUARD_A\n"), "RUN guard changed")  # two matches

    def test_a_refused_path_is_changed(self):  # row 7: the run reports the refusal
        for path in ("../x", "-x", "a b", "src//g.py", "src/./g.py"):
            with self.subTest(path):
                text = table({"g1": (path, "x", "y")}, {"g1": ("tests.test_a",)})
                self.repo({TABLE: text})
                with mock.patch.object(ci_mutants, "sample", lambda ids, seed, percent: []):
                    code, out, err = self.call(self.argv("plan", mode="pr"))
                self.assertEqual(plan_lines(out)["g1"], "RUN guard changed", out)

    def test_a_path_the_run_refuses_runs_even_when_its_file_is_unchanged(self):  # row 7: the run then reports the refusal
        long_ok = "/".join(["d" * 99, "d" * 99, "d" * 100])  # 300 characters: the longest path the runner accepts
        long_bad = "/".join(["d" * 99, "d" * 99, "d" * 101])  # 301
        self.assertEqual((len(long_ok), len(long_bad)), (300, 301))
        files = {p: "line1\nGUARD_A\nline3\n" for p in ("src/g.py", "src/a b.py", "src/-g.py", long_ok, long_bad)}
        m = {"ok": ("src/g.py", "GUARD_A", "X"), "space": ("src/a b.py", "GUARD_A", "X"), "dash": ("src/-g.py", "GUARD_A", "X"),
             "long300": (long_ok, "GUARD_A", "X"), "long301": (long_bad, "GUARD_A", "X")}
        self.repo({TABLE: table(m, {i: ("tests.test_a",) for i in m})}, base_extra=files)
        with mock.patch.object(ci_mutants, "sample", lambda ids, seed, percent: []):
            code, out, err = self.call(self.argv("plan", mode="pr"))
        self.assertEqual(plan_lines(out), {"ok": "NOT_SAMPLED", "long300": "NOT_SAMPLED", "space": "RUN guard changed",
                                            "dash": "RUN guard changed", "long301": "RUN guard changed"}, out)
        fake = Fake(self.root, watch=["src/g.py"])  # the run reports each refusal as an ERROR line
        code, out, err = self.call(self.argv(mode="pr"), execute=fake)
        self.assertEqual(code, 1, out)
        self.assertEqual({k: v for k, v in verdicts(out).items() if k in ("space", "dash", "long301")},
                         {"space": "ERROR", "dash": "ERROR", "long301": "ERROR"}, out)

    def test_old_at_the_very_start_of_the_file_is_not_a_failure_to_find_it(self):  # row 7: index 0 is a match
        self.assertEqual(self.case(self.edit(7), old="line1\n"), "NOT_SAMPLED")
        self.assertEqual(self.case(self.edit(1, "line one"), old="line one\n"), "RUN guard changed")

    def test_the_last_line_of_old_when_old_ends_in_a_blank_line(self):  # row 7: the last line is the one before the last newline
        base = "a\nb\n\nc\nd\n"
        self.assertEqual(self.case("a\nb\n\nd\n", base_g=base, old="b\n\n"), "RUN guard changed")  # +3,0 touches lines 3 and 4
        self.assertEqual(self.case("a\nb\n\nc\n", base_g=base, old="b\n\n"), "NOT_SAMPLED")  # +4,0 touches 4 and 5

    def test_a_non_guard_id_never_runs_for_its_guard(self):  # row 8
        self.assertEqual(self.case(self.edit(4), guard="()"), "NOT_SAMPLED")
        self.assertEqual(self.case(self.edit(4), guard="('g1',)"), "RUN guard changed")
        self.assertEqual(self.case(self.edit(4), guard=None), "RUN guard changed")  # no GUARD: every id is a guard id
        self.assertEqual(self.case(self.edit(2), guard=None), "NOT_SAMPLED")

    def test_a_guard_id_that_is_sampled_runs_as_sampled(self):  # row 8
        text = table({"g1": ("src/g.py", self.OLD, "X")}, {"g1": ("tests.test_a",)}, "GUARD = ('g1',)\n")
        self.repo({TABLE: text}, base_extra={"src/g.py": self.BASE_G}, head_extra={"src/g.py": self.edit(2)})
        code, out, err = self.call(self.argv("plan", mode="pr"))
        self.assertEqual(plan_lines(out)["g1"], "RUN sampled")  # one id of one: ceil(25 / 100) = 1


class PlanModesTest(Fx):  # rows 6, 8, 9, 10, 16
    IDS = ["i%02d" % k for k in range(1, 13)]

    def twelve(self, guard=None, base_table=False):
        m = {i: ("src/a.py", "a + b", "a - b") for i in self.IDS}
        extra = "" if guard is None else "GUARD = %s\n" % guard
        text = table(m, {i: ("tests.test_a",) for i in self.IDS}, extra)
        if base_table:
            self.repo({}, base_extra={TABLE: text})
        else:
            self.repo({TABLE: text})
        return TABLE

    def stale(self, proven):
        return mock.patch.object(ci_mutants, "_stale",
                                 lambda root, head, row, cache=None: PROVEN_AT if row.id in proven else "no proof")

    def test_mode_pr_runs_the_sample_of_each_table_and_prints_the_seed(self):  # rows 6, 8
        self.twelve(guard="()")
        for pr in (7, 8):
            with self.subTest(pr):
                code, out, err = self.call(self.argv("plan", mode="pr", pr=pr))
                self.assertEqual((code, err), (0, ""), out)
                seed = "%d:%s\0%s" % (pr, self.head, TABLE)
                want = expected_sample(self.IDS, seed, 25)
                self.assertEqual(len(want), 3)
                got = plan_lines(out)
                self.assertEqual(sorted(i for i, t in got.items() if t == "RUN sampled"), want)
                self.assertEqual(sorted(i for i, t in got.items() if t == "NOT_SAMPLED"), sorted(set(self.IDS) - set(want)))
                self.assertIn("ci_mutants: plan mode pr seed %d:%s sample 25 %%: 3 to run, 0 proven, 9 not sampled, 1 parts"
                              % (pr, self.head), out.splitlines())
                self.assertEqual(out.count(self.head), 1)  # only the seed names the head
        a = expected_sample(self.IDS, "7:%s\0%s" % (self.head, TABLE), 25)
        self.assertNotEqual(a, expected_sample(self.IDS, "8:%s\0%s" % (self.head, TABLE), 25))  # another pr: another sample
        self.assertNotEqual(a, expected_sample(self.IDS, "7:%s\0%s" % ("0" * 40, TABLE), 25))  # another head

    def test_each_table_is_sampled_with_its_own_seed(self):  # row 8
        other = ".strict-delivery/mutants/CI8.py"
        ids2 = ["j%02d" % k for k in range(1, 9)]
        m2 = {i: ("src/b.py", "'two'", "'three'") for i in ids2}
        m1 = {i: ("src/a.py", "a + b", "a - b") for i in self.IDS}
        self.repo({TABLE: table(m1, {i: ("tests.test_a",) for i in m1}, "GUARD = ()\n"),
                   other: table(m2, {i: ("tests.test_b",) for i in m2}, "GUARD = ()\n")})
        code, out, err = self.call(self.argv("plan", mode="pr", pr=3))
        got = plan_lines(out)
        want = expected_sample(self.IDS, "3:%s\0%s" % (self.head, TABLE), 25) + expected_sample(ids2, "3:%s\0%s" % (self.head, other), 25)
        self.assertEqual(sorted(i for i, t in got.items() if t == "RUN sampled"), sorted(want))
        self.assertEqual(len(want), 3 + 2)
        self.assertEqual([ln.split()[0] for ln in out.splitlines() if ln.startswith("  ")],
                         [other] * 8 + [TABLE] * 12)  # the (table, id) order: CI8.py sorts before CI9.py

    def test_mode_pr_proven_ids_are_listed_and_never_run_but_count_in_the_sample(self):  # row 8, 16
        self.twelve(guard="()")
        want = expected_sample(self.IDS, "7:%s\0%s" % (self.head, TABLE), 25)  # three ids
        proven = {want[0], next(i for i in self.IDS if i not in want)}
        with self.stale(proven):
            code, out, err = self.call(self.argv("plan", mode="pr"))
        got = plan_lines(out)
        self.assertEqual(sorted(i for i, t in got.items() if t == "RUN sampled"), sorted(set(want) - proven))
        for ident in proven:
            self.assertEqual(got[ident], PROVEN_TEXT)
        self.assertEqual(sum(t == "NOT_SAMPLED" for t in got.values()), 12 - len(set(want) | proven))
        self.assertIn("ci_mutants: plan mode pr seed 7:%s sample 25 %%: %d to run, 2 proven, %d not sampled, 1 parts"
                      % (self.head, 3 - len(set(want) & proven), 12 - len(set(want) | proven)), out.splitlines())

    def test_mode_pr_a_stale_guard_id_runs_when_its_condition_changed_whatever_the_sample(self):  # row 8
        self.repo({TABLE: table({"g1": ("src/a.py", "a + b", "a - b"), "g2": ("src/b.py", "'two'", "'three'")},
                                {"g1": ("tests.test_a",), "g2": ("tests.test_b",)}, "GUARD = ('g1', 'g2')\n")},
                  head_extra={"src/a.py": BASE_FILES["src/a.py"].replace("a + b", "a + b + 0")})
        with mock.patch.object(ci_mutants, "sample", lambda ids, seed, percent: ["g2"]):
            code, out, err = self.call(self.argv("plan", mode="pr"))
        # g1's old text "a + b" still occurs once in src/a.py and its line is touched; g2 is sampled only
        self.assertEqual(plan_lines(out), {"g1": "RUN guard changed", "g2": "RUN sampled"})

    def test_mode_full_runs_every_id_of_every_table_whatever_the_proofs(self):  # row 9 (CImut Q1: the other tables run in full too)
        other = ".strict-delivery/mutants/CI1.py"
        o = table({"o1": ("src/b.py", "'one'", "'uno'"), "o2": ("src/b.py", "'two'", "'zwei'")},
                  {"o1": ("tests.test_b",), "o2": ("tests.test_b",)})
        self.repo({}, base_extra={other: o})
        git(self.root, "checkout", "-q", "-b", "mod")
        self.put(TABLE, SIMPLE)
        head = commit_all(self.root, "add")
        code, out, err = self.call(self.argv("plan", head=head))
        self.assertEqual(plan_lines(out), {"i1": "RUN full", "i2": "RUN full", "o1": "RUN full", "o2": "RUN full"})
        self.assertIn("4 to run, 0 proven, 0 not sampled, 1 parts", out)
        with self.stale({"i1", "o1"}):
            code, out, err = self.call(self.argv("plan", head=head))
        self.assertEqual(plan_lines(out), {"i1": "RUN full", "i2": "RUN full", "o1": "RUN full", "o2": "RUN full"})
        self.assertIn("4 to run, 0 proven, 0 not sampled, 1 parts", out)

    def test_mode_push_runs_every_stale_id_with_no_sample(self):  # row 10
        self.twelve(base_table=True)
        self.ipp = 8
        code, out, err = self.call(self.argv("plan", mode="push"))
        self.assertEqual((code, err), (0, ""), out)
        self.assertEqual(plan_lines(out), {i: "RUN stale (no proof recorded)" for i in self.IDS})
        self.assertIn("ci_mutants: plan mode push sample 25 %: 12 to run, 0 proven, 0 not sampled, 2 parts", out.splitlines())
        self.assertNotIn("seed", out)
        self.assertEqual(self.status(), "")
        with self.stale({"i01", "i02", "i12"}):
            code, out, err = self.call(self.argv("plan", mode="push"))
        got = plan_lines(out)
        self.assertEqual(sorted(i for i, t in got.items() if t == PROVEN_TEXT), ["i01", "i02", "i12"])
        self.assertEqual(sum(t == "RUN stale (no proof)" for t in got.values()), 9)
        self.assertIn("9 to run, 3 proven, 0 not sampled, 2 parts", out)

    def test_a_push_run_needs_no_base_and_runs_the_ids(self):  # row 10
        self.repo()
        self.ipp = 8
        fake = Fake(self.root)
        code, out, err = self.call(self.argv(mode="push"), execute=fake)
        self.assertEqual((code, sorted(verdicts(out))), (0, ["i1", "i2"]), out)

    def test_the_oracle_of_a_table_that_is_not_run_is_still_protected(self):  # row 8: every table's killers, not the run's only
        other = ".strict-delivery/mutants/CI8.py"
        files = {"tests/test_lib.py": "VALUE = 1\n", "tests/test_a.py": "from tests import test_lib\n" + TEST_A_BODY}
        x = table({"x1": ("tests/test_lib.py", "VALUE = 1", "VALUE = 2")}, {"x1": ("tests.test_b",)}, "GUARD = ()\n")
        y = table({"y1": ("src/b.py", "'two'", "'three'")}, {"y1": ("tests.test_a",)}, "GUARD = ()\n")  # y1's killer imports test_lib
        self.repo({other: x, TABLE: y}, base_extra=files)
        fake = Fake(self.root, watch=["src/a.py", "src/b.py", "tests/test_lib.py"])
        with mock.patch.object(ci_mutants, "sample", lambda ids, seed, percent: ids if ids == ["x1"] else []):
            code, out, err = self.call(self.argv(mode="pr"), execute=fake)
        self.assertEqual(verdicts(out), {"x1": "ERROR"}, out)  # y1 is not run, and x1 may not mutate y1's oracle
        self.assertIn("is protected", lines_of(out)["x1"][1])
        self.assertEqual(fake.mutated_calls(), [])

    def test_run_runs_only_the_ids_the_plan_names(self):  # row 8
        self.twelve(guard="()")
        want = expected_sample(self.IDS, "7:%s\0%s" % (self.head, TABLE), 25)
        fake = Fake(self.root)
        code, out, err = self.call(self.argv(mode="pr"), execute=fake)
        self.assertEqual((code, sorted(verdicts(out))), (0, want), out)
        self.assertEqual(self.status(), "")


class PartsTest(Fx):  # rows 11, 12, 13
    ipp = 8

    def ids(self, n):
        m = {"m%03d" % k: ("src/a.py", "a + b", "a - b") for k in range(n)}
        self.repo({TABLE: table(m, {i: ("tests.test_a",) for i in m})})

    def test_parts_and_matrix(self):  # row 11: the numbers written by hand from min(20, ceil(n / 8))
        for n, parts, matrix in ((0, 0, "[0]"), (1, 1, "[1]"), (8, 1, "[1]"), (9, 2, "[1,2]"), (16, 2, "[1,2]"), (17, 3, "[1,2,3]"),
                                 (160, 20, "[%s]" % ",".join(str(k) for k in range(1, 21))),
                                 (161, 20, "[%s]" % ",".join(str(k) for k in range(1, 21)))):
            with self.subTest(n):
                self.ids(n) if n else self.repo({TABLE: table({}, {})})
                path = os.path.join(self.tmp, "gh_%d" % n)
                code, out, err = self.call(self.argv("plan"), env={"GITHUB_OUTPUT": path})
                self.assertEqual((code, err), (0, ""), out)
                self.assertIn("ci_mutants: plan mode full sample 25 %%: %d to run, 0 proven, 0 not sampled, %d parts" % (n, parts),
                              out.splitlines())
                with open(path, encoding="utf-8") as fh:
                    self.assertEqual(fh.read(), "parts=%d\nmatrix=%s\n" % (parts, matrix))
                self.assertEqual(len(plan_lines(out)), n)

    def test_the_real_constants_cut_a_run_into_blocks(self):  # row 11
        self.ids(161)
        sizes = []
        for k in range(1, 21):
            code, out, err = self.call(self.argv(part=k, parts=20), execute=Fake(self.root))
            self.assertEqual(code, 0, out)
            sizes.append(len(verdicts(out)))
        self.assertEqual(sum(sizes), 161)
        self.assertEqual(sizes, [9] + [8] * 19)  # 161 = 20 blocks, the larger first

    def test_run_with_parts_that_differ_from_the_plan_runs_nothing(self):  # row 12
        self.ids(9)  # two parts
        for parts in (1, 3, 20):
            with self.subTest(parts):
                fake = Fake(self.root)
                path = os.path.join(self.tmp, "gh_run_%d" % parts)
                code, out, err = self.call(self.argv(parts=parts), execute=fake, env={"GITHUB_OUTPUT": path})
                self.assertEqual((code, fake.calls), (1, []), out)
                self.assertEqual(out.strip(), "ERROR plan: --parts %d but the plan has 2 parts" % parts)
                self.assertFalse(os.path.exists(path))
                self.assertEqual(self.status(), "")
        fake = Fake(self.root)
        code, out, err = self.call(self.argv(parts=2), execute=fake)
        self.assertEqual(code, 0, out)

    def test_run_writes_lines_under_its_part_key(self):  # row 13
        self.ids(9)
        for k in (1, 2):
            path = os.path.join(self.tmp, "gh_lines_%d" % k)
            code, out, err = self.call(self.argv(parts=2, part=k), execute=Fake(self.root), env={"GITHUB_OUTPUT": path})
            with open(path, encoding="utf-8") as fh:
                text = fh.read()
            m = re.fullmatch(r"lines_%d=(zlib1:[A-Za-z0-9+/]*={0,2})\n" % k, text)  # (edited on purpose, CI30.T)
            self.assertIsNotNone(m, text)
            got = unwire(m.group(1))
            self.assertEqual(len(got), 5 if k == 1 else 4)  # 9 ids: blocks of 5 and 4
            self.assertEqual(sorted(verdicts("\n".join(got))), sorted(verdicts(out)))

    def test_the_part_count_of_summary_must_equal_the_plans(self):  # row 14
        self.ids(9)
        code, out, err = self.call(self.argv("summary", parts=3), env={"MUTANT_PLAN_RESULT": "success", "MUTANT_RESULT": "success"})
        self.assertEqual(code, 1, out)
        self.assertIn("FAIL plan: --parts 3 but the plan has 2 parts", out)


class RetiredSplitTest(unittest.TestCase):
    def test_the_split_command_and_its_helpers_are_gone(self):  # row 1: the function stays (run cuts its block with it)
        self.assertTrue(callable(ci_mutants.split))
        self.assertFalse(hasattr(ci_mutants, "_command_split"))
        self.assertNotIn("split", ci_mutants.OPTIONS)
        self.assertEqual(sorted(ci_mutants.OPTIONS), ["plan", "run", "summary"])


# ---- E0-E4: the interface of tests/ci_mutants.py (stream-common :63 exact types; Q-CI5-1 (A) interface names) ----------
class StrSub(str):
    pass


class ListSub(list):
    pass


class TupleSub(tuple):
    pass


class IntSub(int):
    pass


class DictSub(dict):
    pass


class BytesSub(bytes):
    pass


class BoolLike:
    """An object that is true and is not a bool."""

    def __bool__(self):
        return True


class FsPath:
    """An os.PathLike that is not a str."""

    def __init__(self, text):
        self.text = text

    def __fspath__(self):
        return self.text


# The names tests/ci_mutants.py leaves without a leading underscore: the five called from outside (E1-E4 and Task CImut T2's
# sample; the module's upper-case constants are not functions or classes), written by hand from the table row E0.
PUBLIC_NAMES = {"main", "split", "sample", "open_target", "count_problem"}
# The other module-level functions and classes, written by hand from the finding F-20261126-qm9a: each is private. Task CImut
# T2 (edited on purpose): command_split is gone; to_int parts_number merge_base table_paths stale proven guard_changed Plan
# make_plan command_plan are new (42 in all). Task CImut Q1 (edited on purpose): changed_tables is gone (41).
INTERNAL_NAMES = ("Refused Stop show clean number parse git tracked_files tree_problem check_head ident_text "
                  "regular_problem Row literal_assignments read_literals load_table gather run_unittest Result run_pair "
                  "protected_reason path_problem Unsafe restore one_row run_rows write_output say refusals command_run "
                  "command_summary to_int parts_number merge_base table_paths stale proven guard_changed Plan make_plan "
                  "command_plan").split()
# Private functions added after the rename by the final-review fixes (F-20261126-5nhg: the import closure of the oracle).
ADDED_PRIVATE = {"_import_closure", "_" + "parse_module", "_" + "verdict", "_" + "killers", "_" + "mutated_run",
                 "_" + "proof_line", "_" + "of_modules", "_" + "encode_lines", "_" + "decode_lines"}  # (edited on purpose, CI30.T: the last two are new, 50 in all)  # (the five before them: CImut T3; built, so that this file's own scan does not find them)  # (the second, F-20261126-7bbd, is built: PRIVATE_USES_HERE stays as it was)
PRIVATE_NAMES = {"_" + name for name in INTERNAL_NAMES} | ADDED_PRIVATE
# The private names of ci_mutants that this test module itself uses, each with the reason (E0: "nothing outside the module
# uses a private name" has this one exception, because the tests name the refusal class of E2-E4).
PRIVATE_USES_HERE = {"_Refused": "the named error of split, open_target and count_problem: a test pins the class, not a "
                                 "TypeError or ValueError raised by something else",
                     "_import_closure": "named as a string in ADDED_PRIVATE, the hand-written expected set of E0 (not called)",
                     "_tracked_files": "T17: the derived target list reads every table with the runner's own parser",
                     "_table_paths": "T17: the same (the table files of the head)",
                     "_load_table": "T17: the same (the rows of one table, each with its target path)",
                     "_stale": "Task CImut T2: the seam of the proof records; a test replaces it to model a PROVEN id, and a test pins its docstring",
                     "_regular_problem":"F5: a test pins the text of this function's docstring (the link-count clause); a "
                                         "docstring cannot be read through a public name",
                     "_encode_lines": "CI30.T row 1 and 2: the round trip and the size of the encoded lines of a part",
                     "_decode_lines": "CI30.T row 1 and 7: the round trip, and the exact-type refusal (the summary only ever passes a str)",
                     "_write_output": "CI30.T part 2 W.1/W.2 and F-20261214-642g: the writer's refusal of a third value that is not exactly "
                                      "False cannot be reached through main() (no command passes one), and the tripwire seam is tested on it"}


# A private name that a file outside the module uses on another module's own object: {path: {alias of that module: names}}.
# tests/test_ci_proofs.py raises and catches tests/ci_proofs.py's _Refused (cp._Refused) and patches tests/ci_proofs.py's
# git runner (cp._git, mock.patch.object(cp, "_git", ...)), not this module's (the name is built, so that this file's own scan
# does not find it). Only a use through the alias ``cp`` is exempt: the same name used through the ci_mutants module there is still
# caught (F-20261205-6bwj).
OTHER_MODULES_PRIVATE = {"tests/test_ci_proofs.py": {"cp": {"_Refused", "_" + "git"}}}

# A private name of ci_mutants that a file outside the module may use, in any form: {path: {name: reason}} (the name is built, so
# that this file's own scan does not find it). Task C-a.2 (plan: the command prints and writes its output through the shared
# writer, ``the writer and its path rows are shared``): tests/ci_changes.py calls it and tests/test_ci_changes.py tests that call
# (its path and type rows stay with the writer's own tests in this file). The exemption is for the one name in those two paths:
# the same name in another path, and any other private name in these two, are still caught (F-20261214-ewjf).
_SHARED_WRITER = "_" + "write_output"
SHARED_WRITER_USES = {
    "tests/ci_changes.py": {_SHARED_WRITER: "the plan's shared writer: main appends suite=<value> to GITHUB_OUTPUT through it"},
    "tests/test_ci_changes.py": {_SHARED_WRITER: "the plan's shared writer: its tripwire test calls it and the module docstring names it"},
}

# The near paths of an exact-key exemption map (F-20261215-4in2, F-20261215-p46n; stream-common lines 79 and 113): the product of the
# map's keys and these folds, so that no hand-written list can miss a kind of lookup mutation. Each fold is one respelling of a key
# ``d/b`` (directory ``d``, basename ``b``) that a lookup folded away from the exact key could still find: a case fold, the basename
# alone, ``rel.endswith(key)`` (a leading directory: ``x/``, ``./``, ``/``), ``key.endswith(rel)`` (the basename), ``rel.startswith(key)``
# (a suffix after the key), ``key.startswith(rel)`` and a substring (a prefix of the key), a normpath (``./``, ``/./``, ``//``), a
# sub directory, and a letter before the basename (``rel.endswith(basename)``). Every member is a different string from every key.
PATH_FOLDS = (
    ("case-basename", lambda d, b: d + "/" + b[0].upper() + b[1:]),
    ("case-whole", lambda d, b: (d + "/" + b).upper()),
    ("basename", lambda d, b: b),
    ("sub-directory", lambda d, b: d + "/sub/" + b),
    ("leading-directory", lambda d, b: "x/" + d + "/" + b),
    ("leading-dot", lambda d, b: "./" + d + "/" + b),
    ("absolute", lambda d, b: "/" + d + "/" + b),
    ("inner-dot", lambda d, b: d + "/./" + b),
    ("double-slash", lambda d, b: d + "//" + b),
    ("letter-before-basename", lambda d, b: d + "/x" + b),
    ("suffix-after-key", lambda d, b: d + "/" + b + ".bak"),
    ("key-without-extension", lambda d, b: d + "/" + b.rsplit(".", 1)[0]),
    ("directory-only", lambda d, b: d),
)


def near_paths(keys):
    """[(key, fold name, near path)]: every key of ``keys`` under every fold of PATH_FOLDS. The filter drops a member that is
    one of the keys (unbuildable as a near path: it is that key, or another key), an empty path (the directory of a key with none)
    and a path that the key already has from another fold."""
    keys = sorted(keys)
    members = []
    for key, (name, make) in itertools.product(keys, PATH_FOLDS):
        directory, _, base = key.rpartition("/")
        path = make(directory, base)
        if path and path not in keys and path not in [p for k, _, p in members if k == key]:
            members.append((key, name, path))
    return members


def outside_uses(rel, text):
    """The private names of ci_mutants that the file ``rel`` (its ``text``) uses and may not."""
    return private_uses(text, PRIVATE_NAMES, owned=OTHER_MODULES_PRIVATE.get(rel)) - set(SHARED_WRITER_USES.get(rel, ()))


def private_uses(text, names, python=True, owned=None):
    """The names of ``names`` (private names of ci_mutants) that ``text`` refers to: an attribute of a module, a name
    imported from it, a quoted name (patch.object, getattr), or, for text that is not Python, any whole word. ``owned`` is
    {alias: names}: a name used through that alias (``alias.name``, or quoted as the second argument of a call whose first is
    the alias) belongs to another module and is not counted."""
    found = set(re.findall(r"ci_mutants\s*\.\s*(_(?!_)\w+)", text))  # (a dunder such as __doc__ is not a name of the module)
    if python and "ci_mutants" not in text:
        return found  # a file that never names the module cannot use its names (a name like _git may be its own)
    if python:
        tree = ast.parse(text)
        owned = owned or {}
        quoted = set()  # the quoted names of calls such as mock.patch.object(cp, "_git", ...) and getattr(cp, "_git")
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and len(node.args) >= 2 and isinstance(node.args[0], ast.Name) \
                    and isinstance(node.args[1], ast.Constant) and node.args[1].value in owned.get(node.args[0].id, ()):
                quoted.add(id(node.args[1]))
        for node in ast.walk(tree):
            if isinstance(node, ast.Attribute) and node.attr in names:
                if not (isinstance(node.value, ast.Name) and node.attr in owned.get(node.value.id, ())):
                    found.add(node.attr)
            elif isinstance(node, ast.ImportFrom) and (node.module or "").endswith("ci_mutants"):
                found.update(a.name for a in node.names if a.name in names)
            elif isinstance(node, ast.Constant) and isinstance(node.value, str) and node.value in names and id(node) not in quoted:
                found.add(node.value)
    else:
        found.update(n for n in names if re.search(r"(?<![A-Za-z0-9_])%s(?![A-Za-z0-9_])" % re.escape(n), text))
    return found


class InterfaceNamesTest(unittest.TestCase):  # E0
    def module_names(self):
        """(public, private, all) names of the module-level functions and classes, from an ast scan of the file."""
        tree = ast.parse(repo_text("tests/ci_mutants.py"))
        names = [n.name for n in tree.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))]
        return ({n for n in names if not n.startswith("_")}, {n for n in names if n.startswith("_")}, names)

    def test_only_the_five_called_names_are_public(self):  # E0
        public, private, names = self.module_names()
        self.assertEqual(public, PUBLIC_NAMES)
        self.assertEqual(len(names), len(set(names)))  # no name defined twice
        self.assertEqual(len(INTERNAL_NAMES), 41)
        self.assertEqual(len(PRIVATE_NAMES), 50)  # (edited on purpose, CI30.T: was 48; _encode_lines and _decode_lines are new)

    def test_the_generated_private_list_equals_the_expected_set(self):  # E0
        self.assertEqual(self.module_names()[1], PRIVATE_NAMES)

    def test_the_imported_module_agrees_with_the_scan(self):  # E0: what a caller can see
        seen = {n for n, v in vars(ci_mutants).items() if (callable(v) and getattr(v, "__module__", None) == ci_mutants.__name__)
                and not n.startswith("_")}
        self.assertEqual(seen, PUBLIC_NAMES)
        for name in PRIVATE_NAMES:
            self.assertTrue(hasattr(ci_mutants, name), name)  # renamed, not removed
        for name in INTERNAL_NAMES:
            self.assertFalse(hasattr(ci_mutants, name), name)  # no old public name is left
        self.assertFalse(hasattr(ci_mutants, "import_closure"))

    def test_the_scanner_finds_each_form_of_use(self):  # E0: the contradiction of the scan below
        names = PRIVATE_NAMES
        n = "_" + "show"  # built, so that this file's own scan does not find it
        for text in ("from tests import ci_mutants\nci_mutants.%s(1)\n" % n, "from tests.ci_mutants import %s\n" % n,
                     "mock.patch.object(ci_mutants, '%s')\n" % n, "mock.patch('tests.ci_mutants.%s')\n" % n,
                     "import tests.ci_mutants as cm\ncm.%s\n" % n, "getattr(ci_mutants, '%s')\n" % n):
            self.assertEqual(private_uses(text, names), {n}, text)
        self.assertEqual(private_uses("python -m tests.ci_mutants.%s\n" % n, names, python=False), {n})
        self.assertEqual(private_uses("run: %s\n" % n, names, python=False), {n})
        for text in ("from tests import ci_mutants\nci_mutants.main([])\nci_mutants.split([], 1)\nci_mutants.TABLE_DIR\n",
                     "x = show(1)\n"):
            self.assertEqual(private_uses(text, names), set(), text)

    def test_no_file_outside_the_module_uses_a_private_name(self):  # E0: tests/*.py and .github/
        checked = []
        for rel, text in repo_texts("tests", suffix=".py"):  # (F-20261215-f9pa: no link, FIFO or other special file is read)
            if rel in ("tests/ci_mutants.py", "tests/test_ci_mutants.py"):
                continue
            checked.append(rel)
            self.assertEqual(outside_uses(rel, text), set(), rel)
        for rel, text in repo_texts(".github", recursive=True):
            checked.append(rel)
            self.assertEqual(private_uses(text, PRIVATE_NAMES, python=False), set(), rel)
        self.assertIn(sa.WORKFLOW, checked)
        self.assertIn("tests/test_self_adoption.py", checked)

    def test_ci_mutants_own_git_and_refused_are_caught_in_test_ci_proofs_but_ci_proofs_own_are_not(self):  # F-20261205-6bwj
        rel = "tests/test_ci_proofs.py"  # the path rule: its exemption names ci_proofs' own _git and _Refused only
        for name in ("_" + "git", "_Refused"):
            for form in ("from tests import ci_mutants\nci_mutants.%s(1)\n", "from tests import ci_mutants\nci_mutants . %s\n",
                         "from tests import ci_mutants\nmock.patch.object(ci_mutants, '%s')\n",
                         "from tests.ci_mutants import %s\n", "import tests.ci_mutants as cm\ncm.%s\n",
                         "from tests import ci_proofs as cp\nfrom tests import ci_mutants\ncp.%s\nci_mutants.%s\n"):
                with self.subTest((name, form)):
                    self.assertEqual(outside_uses(rel, form.replace("%s", name)), {name})
            own = ("from tests import ci_proofs as cp\nfrom tests import ci_mutants\nreal = cp.%s\n"
                   "mock.patch.object(cp, '%s', real)\nself.assertRaises(cp.%s, f)\nx = getattr(cp, '%s')\n")
            with self.subTest(name):
                self.assertEqual(outside_uses(rel, own.replace("%s", name)), set())
            with self.subTest(("another file", name)):  # the exemption belongs to the one path
                self.assertEqual(outside_uses("tests/test_x.py", own.replace("%s", name)), {name})

    def test_no_near_path_of_the_ci_proofs_path_owns_its_private_names(self):  # F-20261215-p46n
        # the exact-key lookup of OTHER_MODULES_PRIVATE against every near path (PATH_FOLDS x its keys): each use through the alias that
        # the key owns is still reported in a near path, though not in the key
        own = ("from tests import ci_proofs as ALIAS\nfrom tests import ci_mutants\nreal = ALIAS.NAME\n"
               "mock.patch.object(ALIAS, 'NAME', real)\nself.assertRaises(ALIAS.NAME, f)\nx = getattr(ALIAS, 'NAME')\n")
        members = near_paths(OTHER_MODULES_PRIVATE)
        self.assertEqual({key for key, _, _ in members}, set(OTHER_MODULES_PRIVATE))
        for key, aliases in sorted(OTHER_MODULES_PRIVATE.items()):
            for alias, names in sorted(aliases.items()):
                self.assertEqual(names, {"_Refused", "_" + "git"})  # (cp._Refused and cp._git: the two names the reports of 6bwj name)
                for name in sorted(names):
                    text = own.replace("ALIAS", alias).replace("NAME", name)
                    with self.subTest((key, alias, name, "the key")):
                        self.assertEqual(outside_uses(key, text), set())  # the exact key owns the name
                    for _, fold, path in [m for m in members if m[0] == key]:
                        with self.subTest((key, alias, name, fold, path)):
                            self.assertEqual(outside_uses(path, text), {name}, path)  # a near path does not

    def test_the_near_path_generator_builds_every_fold_for_every_key(self):  # F-20261215-4in2, F-20261215-p46n: the generator, checked
        for owner in (OTHER_MODULES_PRIVATE, SHARED_WRITER_USES):
            members = near_paths(owner)
            self.assertEqual(len(members), len(owner) * len(PATH_FOLDS))  # none of the real keys filters a member
            self.assertEqual({fold for _, fold, _ in members}, {name for name, _ in PATH_FOLDS})
            self.assertEqual(len(PATH_FOLDS), len({name for name, _ in PATH_FOLDS}))
            for key, fold, path in members:
                self.assertNotIn(path, owner, (key, fold))  # a different string from every key
                self.assertNotEqual(path, "", (key, fold))
            self.assertEqual(len({(key, path) for key, _, path in members}), len(members))
        # the filter: a fold that gives another key, or the same path twice for one key, is dropped
        got = near_paths(["tests/x.py", "x.py"])
        self.assertNotIn("x.py", [path for key, fold, path in got if key == "tests/x.py"])  # its basename fold is the other key
        self.assertEqual([m for m in got if m[0] == "tests/x.py" and m[1] == "basename"], [])
        self.assertIn(("tests/x.py", "sub-directory", "tests/sub/x.py"), got)
        self.assertEqual([m for m in got if m[0] == "x.py" and m[1] == "basename"], [])  # its own basename is itself
        self.assertEqual([m for m in got if m[0] == "x.py" and m[1] == "directory-only"], [])  # its directory is empty: no path
        self.assertEqual([m for m in got if m[0] == "x.py" and m[1] == "double-slash"], [])  # "//x.py" is the absolute fold's path already
        self.assertEqual(len([m for m in got if m[0] == "x.py"]), len(PATH_FOLDS) - 3)
        self.assertEqual(len([m for m in got if m[0] == "tests/x.py"]), len(PATH_FOLDS) - 1)
        self.assertEqual(near_paths([]), [])

    def test_the_shared_writer_is_exempt_in_its_two_paths_only_and_no_other_private_name_is(self):  # F-20261214-ewjf
        name = _SHARED_WRITER
        self.assertEqual(sorted(SHARED_WRITER_USES), ["tests/ci_changes.py", "tests/test_ci_changes.py"])  # the two paths, by hand
        for rel in SHARED_WRITER_USES:
            self.assertEqual(set(SHARED_WRITER_USES[rel]), {name}, rel)
            self.assertTrue(SHARED_WRITER_USES[rel][name], rel)  # each with its reason
        forms = ("from tests import ci_mutants\nci_mutants.%s(1)\n", "from tests import ci_mutants\nci_mutants . %s\n",
                 "from tests import ci_mutants\nmock.patch.object(ci_mutants, '%s')\n", "from tests.ci_mutants import %s\n",
                 "import tests.ci_mutants as cm\ncm.%s\n", "from tests import ci_mutants\ngetattr(ci_mutants, '%s')\n",
                 "mock.patch('tests.ci_mutants.%s')\n", '"""the writer tests.ci_mutants.%s"""\n')
        # F-20261215-vdw3, F-20261215-4in2: the near paths of each exempt path under each fold of the exact-key lookup, generated as
        # the product of the two paths and PATH_FOLDS (a case fold, a leading directory, the basename, a suffix, ...): none is exempt
        near = [path for _, _, path in near_paths(SHARED_WRITER_USES)]
        self.assertEqual(len(near), len(SHARED_WRITER_USES) * len(PATH_FOLDS))
        for form in forms:
            text = form.replace("%s", name)
            with self.subTest(form):
                self.assertEqual(private_uses(text, PRIVATE_NAMES), {name})  # the scan itself still sees every form of the name
                for rel in SHARED_WRITER_USES:
                    self.assertEqual(outside_uses(rel, text), set(), rel)  # every form, in the two paths: not counted
                for other in ["tests/test_x.py", "tests/test_ci_proofs.py", "tests/ci_proofs.py", "tests/ci_changes.py.bak"] + near:
                    self.assertEqual(outside_uses(other, text), {name}, other)  # the same use in any other path: caught
        for other_name in ("_Refused", "_" + "git", "_" + "show"):  # any other private name, in the two paths and in the others
            for form in forms:
                text = form.replace("%s", other_name)
                for rel in list(SHARED_WRITER_USES) + ["tests/test_x.py"]:
                    with self.subTest((rel, other_name, form)):
                        self.assertEqual(outside_uses(rel, text), {other_name})
            both = "from tests import ci_mutants\nci_mutants.%s(1)\nci_mutants.%s(2)\n" % (name, other_name)
            for rel in SHARED_WRITER_USES:
                with self.subTest((rel, other_name, "both")):
                    self.assertEqual(outside_uses(rel, both), {other_name})  # the writer is dropped, the other name stays

    def test_this_test_module_uses_only_the_listed_private_names(self):  # E0
        got = private_uses(repo_text("tests/test_ci_mutants.py"), PRIVATE_NAMES)
        self.assertEqual(got, set(PRIVATE_USES_HERE))

    def test_the_refusal_class_is_a_value_error(self):  # E2-E4: the named error
        self.assertTrue(issubclass(ci_mutants._Refused, ValueError))


class MainTypesTest(Fx):  # E1
    PREFIX = "ci_mutants: refused: "

    def attempt(self, argv=None, **kw):
        fake = Fake(self.root)
        kw.setdefault("root", self.root)
        kw.setdefault("execute", fake)
        kw.setdefault("env", {})
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = ci_mutants.main(self.argv() if argv is None else argv, **kw)
        return code, out.getvalue(), err.getvalue(), fake

    def refused(self, label, needle, argv=None, **kw):
        code, out, err, fake = self.attempt(argv, **kw)
        self.assertEqual((code, out), (2, ""), (label, err))
        self.assertTrue(err.startswith(self.PREFIX + needle + " "), (label, err))
        self.assertEqual(len(err.splitlines()), 1, (label, err))
        self.assertEqual(fake.calls, [], label)  # nothing run
        self.assertEqual(self.status(), "", label)  # nothing mutated

    def passed_the_guards(self, label, argv=None, marker="unknown command ", **kw):
        """An unknown command is refused by the argument parser itself: the value went through every type guard."""
        code, out, err, fake = self.attempt(["frobnicate"] if argv is None else argv, **kw)
        self.assertEqual((code, out), (2, ""), (label, err))
        self.assertTrue(err.startswith(self.PREFIX + marker), (label, err))

    def test_argv(self):  # E1
        self.repo()
        code, out, err, fake = self.attempt()
        self.assertEqual((code, err), (0, ""), out)  # an exact list of exact str is accepted and runs
        self.assertEqual(len(fake.mutated_calls()), 4)
        self.passed_the_guards("empty list", argv=[], marker="usage: ")
        for label, argv in (("list subclass", ListSub(self.argv())), ("tuple", tuple(self.argv())),
                            ("str subclass element", [StrSub(self.argv()[0])] + self.argv()[1:]),
                            ("str subclass option", self.argv()[:1] + [StrSub("--base")] + self.argv()[2:]),
                            ("bytes element", self.argv()[:-1] + [b"x"]), ("int element", self.argv()[:-1] + [1]),
                            ("None element", self.argv()[:-1] + [None]), ("a str", "run"),
                            ("a generator", (a for a in self.argv()))):
            with self.subTest(label):
                self.refused(label, "argv must be", argv=argv)
        err = io.StringIO()
        with contextlib.redirect_stderr(err):  # None is no list (attempt() reads None as "the default argv")
            self.assertEqual(ci_mutants.main(None, root=self.root, env={}), 2)
        self.assertTrue(err.getvalue().startswith(self.PREFIX + "argv must be "), err.getvalue())

    def test_root(self):  # E1
        self.repo()
        self.passed_the_guards("exact str", root=self.root)
        self.passed_the_guards("None", root=None)
        for label, root in (("str subclass", StrSub(self.root)), ("bytes", self.root.encode("utf-8")),
                            ("PathLike", FsPath(self.root)), ("pathlib", pathlib.Path(self.root)),
                            ("int", 3)):
            with self.subTest(label):
                self.refused(label, "root must be", root=root)

    def test_execute(self):  # E1
        self.repo()
        self.passed_the_guards("None", execute=None)
        self.passed_the_guards("a callable", execute=Fake(self.root))
        self.passed_the_guards("a lambda", execute=lambda *a: PASS)
        for label, execute in (("str", "run"), ("int", 1), ("a tuple", (1, 2)), ("a dict", {})):
            with self.subTest(label):
                self.refused(label, "execute must be", execute=execute)

    def test_main_clock_seam_types(self):  # CI30.4b part 2, rows 8.1-8.5
        self.repo()
        self.passed_the_guards("8.1 None", clock=None)
        self.passed_the_guards("8.2 a function", clock=lambda: 0.0)
        self.passed_the_guards("8.3 an instance with __call__", clock=CallableClock())
        for label, clock in (("8.4 an int", 5), ("8.5 a str", "time"), ("a float", 1.5), ("a bool", True), ("a tuple", (1,)),
                             ("a dict", {}), ("an object that is not callable", object())):
            with self.subTest(label):
                self.refused(label, "clock must be", clock=clock)  # nothing ran, nothing was mutated, one line, exit 2
                self.refused("plan " + label, "clock must be", argv=self.argv("plan"), clock=clock)  # whatever the command
        code, out, err, fake = self.attempt(["frobnicate"], clock=7)  # the guard runs before the arguments are read
        self.assertEqual((code, out), (2, ""))
        self.assertTrue(err.startswith(self.PREFIX + "clock must be "), err)
        # 8.1: None is time.monotonic (read at the call, not bound at import): its first reading starts the budget, a later one
        # ends it, so every id is NOT_RUN and the interpreters never run
        readings = []

        def monotonic():
            readings.append(1)
            return 0.0 if len(readings) == 1 else 5000.0
        with mock.patch.object(ci_mutants.time, "monotonic", monotonic):
            code, out, err, fake = self.attempt(clock=None)
        self.assertEqual((code, err), (0, ""), out)
        self.assertEqual(verdicts(out), {"i1": "NOT_RUN", "i2": "NOT_RUN"}, out)
        self.assertEqual(fake.calls, [])
        self.assertGreaterEqual(len(readings), 2)

    def test_env(self):  # E1
        self.repo()
        self.passed_the_guards("None", env=None)
        self.passed_the_guards("an empty dict", env={})
        self.passed_the_guards("an exact dict of str", env={"A": "b", "MUTANT_RESULT_1": "success"})
        self.passed_the_guards("os.environ itself", env=os.environ)
        self.passed_the_guards("a copy of os.environ is an exact dict", env=dict(os.environ))
        code, out, err, fake = self.attempt(self.argv("plan"), env=os.environ)  # the real call path, nothing is written
        self.assertEqual((code, err), (0, ""), out)
        bad = (("dict subclass", DictSub()), ("dict subclass with items", DictSub(A="b")),
               ("a Mapping that is no dict", collections.UserDict()),
               ("a read-only mapping", types.MappingProxyType({})), ("a Mapping of os.environ", types.MappingProxyType(os.environ)),
               ("os.environ.copy() as a subclass", DictSub(os.environ)), ("str subclass key", {StrSub("A"): "b"}),
               ("str subclass value", {"A": StrSub("b")}), ("int key", {1: "b"}), ("int value", {"A": 1}),
               ("bytes value", {"A": b"b"}), ("None value", {"A": None}), ("a list of pairs", [("A", "b")]), ("a str", "A=b"))
        for label, env in bad:
            with self.subTest(label):
                self.refused(label, "env must be", env=env)
        for label, env in bad:  # the same on the plan command: the refusal does not depend on the command
            with self.subTest("plan " + label):
                self.refused("plan " + label, "env must be", argv=self.argv("plan"), env=env)

    def test_the_type_guards_run_before_the_arguments_are_read(self):  # E1: a bad command and a bad env: the type is named
        self.repo()
        code, out, err, fake = self.attempt(["frobnicate"], env=DictSub())
        self.assertEqual((code, out), (2, ""))
        self.assertTrue(err.startswith(self.PREFIX + "env must be "), err)


class SplitTypesTest(unittest.TestCase):  # E2
    KEYS = [("t1.py", "b"), ("t1.py", "a"), ("t2.py", "c")]

    def refused(self, label, needle, keys, parts):
        with self.assertRaises(ci_mutants._Refused, msg=label) as caught:
            ci_mutants.split(keys, parts)
        self.assertTrue(str(caught.exception).startswith(needle + " "), (label, str(caught.exception)))

    def test_keys(self):  # E2
        want = [[("t1.py", "a"), ("t1.py", "b")], [("t2.py", "c")]]
        self.assertEqual(ci_mutants.split(list(self.KEYS), 2), want)
        self.assertEqual(ci_mutants.split([], 3), [[], [], []])
        first = self.KEYS[:1]
        for label, keys in (("list subclass", ListSub(self.KEYS)), ("tuple", tuple(self.KEYS)), ("a set", set(self.KEYS)),
                            ("a generator", (k for k in self.KEYS)), ("None", None), ("a str", "ab"),
                            ("list item", first + [["t1.py", "a"]]), ("tuple subclass item", first + [TupleSub(("t1.py", "a"))]),
                            ("str subclass table", first + [(StrSub("t1.py"), "a")]),
                            ("str subclass id", first + [("t1.py", StrSub("a"))]),
                            ("1-tuple", first + [("t1.py",)]), ("3-tuple", first + [("t1.py", "a", "x")]),
                            ("empty tuple", first + [()]), ("int id", first + [("t1.py", 1)]),
                            ("bytes table", first + [(b"t1.py", "a")]), ("str item", first + ["ab"])):
            with self.subTest(label):
                self.refused(label, "keys must be", keys, 2)

    def test_keys_refused_before_any_work(self):  # E2: split builds nothing
        touched = []

        class Watched(ListSub):
            def __iter__(self):
                touched.append("iter")
                return ListSub.__iter__(self)
        self.refused("watched", "keys must be", Watched(self.KEYS), 2)
        self.assertEqual(touched, [])

    def test_parts(self):  # E2
        self.assertEqual(len(ci_mutants.split(list(self.KEYS), 1)), 1)
        self.assertEqual(len(ci_mutants.split(list(self.KEYS), 5)), 5)
        for label, parts in (("True", True), ("False", False), ("int subclass", IntSub(2)), ("0", 0), ("-1", -1),
                             ("float", 2.0), ("str", "2"), ("None", None), ("bytes", b"2"), ("a list", [2])):
            with self.subTest(label):
                self.refused(label, "parts must be", list(self.KEYS), parts)


class OpenTargetTypesTest(GitIsolatedTestCase):  # E3
    def setUp(self):
        super().setUp()
        self.box = os.path.join(self.tmp, "box")  # the sandbox: every path this class passes is below it
        os.mkdir(self.box)
        self.file = os.path.join(self.box, "f.bin")
        with open(self.file, "wb") as fh:
            fh.write(b"data\n")
        self.opens = []
        real_open = os.open

        def recording(*args, **kw):
            self.opens.append(args)
            return real_open(*args, **kw)
        self.patcher = mock.patch.object(os, "open", recording)

    def read(self):
        with open(self.file, "rb") as fh:
            return fh.read()

    def refused(self, label, needle, root, rel, write):
        self.patcher.start()
        try:
            with self.assertRaises(ci_mutants._Refused, msg=label) as caught:
                ci_mutants.open_target(root, rel, write)
        finally:
            self.patcher.stop()
        self.assertTrue(str(caught.exception).startswith(needle + " "), (label, str(caught.exception)))
        self.assertEqual(self.opens, [], label)  # opens nothing
        self.assertEqual(self.read(), b"data\n", label)  # and truncates nothing

    def test_exact_values_are_accepted(self):  # E3
        with ci_mutants.open_target(self.box, "f.bin", False) as fh:
            self.assertEqual(fh.read(), b"data\n")
        with ci_mutants.open_target(self.box, "f.bin", True) as fh:
            fh.write(b"new")
        self.assertEqual(self.read(), b"new")

    def test_root(self):  # E3
        for label, root in (("str subclass", StrSub(self.box)), ("bytes", self.box.encode("utf-8")),
                            ("PathLike", FsPath(self.box)), ("pathlib", pathlib.Path(self.box)), ("None", None)):
            for write in (False, True):
                with self.subTest((label, write)):
                    self.refused(label, "root must be", root, "f.bin", write)

    def test_rel(self):  # E3
        for label, rel in (("str subclass", StrSub("f.bin")), ("bytes", b"f.bin"), ("PathLike", FsPath("f.bin")),
                           ("pathlib", pathlib.PurePosixPath("f.bin")), ("None", None)):
            for write in (False, True):
                with self.subTest((label, write)):
                    self.refused(label, "rel must be", self.box, rel, write)

    def test_write(self):  # E3
        for label, write in (("int 1", 1), ("int 0", 0), ("bool-like", BoolLike()), ("None", None), ("str", "yes"),
                             ("a list", [True])):
            with self.subTest(label):
                self.refused(label, "write must be", self.box, "f.bin", write)


class CountProblemTypesTest(unittest.TestCase):  # E4: data and old are bytes (the file's bytes and the row's encoded old text)
    def refused(self, label, needle, data, old):
        with self.assertRaises(ci_mutants._Refused, msg=label) as caught:
            ci_mutants.count_problem(data, old)
        self.assertTrue(str(caught.exception).startswith(needle + " "), (label, str(caught.exception)))

    def test_exact_bytes_are_accepted(self):  # E4
        self.assertEqual(ci_mutants.count_problem(b"abc", b"b"), (1, ""))
        self.assertEqual(ci_mutants.count_problem(b"abc", b"x"), (-1, "0 matches"))
        self.assertEqual(ci_mutants.count_problem(b"aaa", b"aa"), (-1, "2 or more matches"))
        self.assertEqual(ci_mutants.count_problem(b"", b"a"), (-1, "0 matches"))

    def test_data(self):  # E4
        for label, data in (("str", "abc"), ("bytes subclass", BytesSub(b"abc")), ("bytearray", bytearray(b"abc")),
                            ("memoryview", memoryview(b"abc")), ("None", None), ("int", 1), ("a list", [b"abc"])):
            with self.subTest(label):
                self.refused(label, "data must be", data, b"b")

    def test_old(self):  # E4
        for label, old in (("str", "b"), ("bytes subclass", BytesSub(b"b")), ("bytearray", bytearray(b"b")),
                           ("memoryview", memoryview(b"b")), ("None", None), ("int", 98), ("a list", [b"b"])):
            with self.subTest(label):
                self.refused(label, "old must be", b"abc", old)


# ---- Task CImut T3: the message text of untrusted non-ASCII input (F-20261205-75ue) ----------------------------------------
class MessageTextTest(Fx):
    """The exact text of the messages that quote untrusted non-ASCII text, on both interpreters. U+00E9 and U+0665 are
    printable on 3.9 and on 3.13 (repr keeps them, ascii escapes them); U+1FAE8 is unassigned on 3.9 and printable on 3.13.
    Written by hand: ``ascii`` of the text, once (F-20261205-zix3: the id and key messages used to escape twice), so a
    backslash is single in every message."""
    CHARS = (("\xe9", "\\xe9"), ("\u0665", "\\u0665"), ("\U0001fae8", "\\U0001fae8"))

    def test_the_duplicate_key_message_in_m_and_in_kill(self):  # F-20261205-75ue (line 393)
        row = "('src/a.py', 'a + b', 'a - b')"
        for char, once in self.CHARS:
            with self.subTest("M " + once):
                text = "M = {'%s': %s, '%s': %s}\nKILL = {'i1': ('tests.test_a',)}\n" % (char, row, char, row)
                errs = self.only_error("dup-m", "duplicate key", text)
                self.assertEqual(errs, ["ERROR table %s: duplicate key '%s' in M" % (TABLE, once)])
            with self.subTest("KILL " + once):
                text = "M = {'i1': %s}\nKILL = {'%s': ('tests.test_a',), '%s': ('tests.test_b',)}\n" % (row, char, char)
                errs = self.only_error("dup-kill", "duplicate key", text)
                self.assertEqual(errs, ["ERROR table %s: duplicate key '%s' in KILL" % (TABLE, once)])

    def test_a_key_that_is_no_str_is_shown_once_and_bounded_at_80_characters(self):  # F-20261205-zix3
        row = "('src/a.py', 'a + b', 'a - b')"
        for n, want in ((77, "b'" + "a" * 77 + "'"), (78, "b'" + "a" * 78 + "..."), (100, "b'" + "a" * 78 + "...")):
            with self.subTest(n):  # ascii(b"a" * 77) is 80 characters: kept whole; one more is cut to 80 and "..."
                key = "b'%s'" % ("a" * n)
                text = "M = {%s: %s, %s: %s}\nKILL = {'i1': ('tests.test_a',)}\n" % (key, row, key, row)
                errs = self.only_error("dup-bytes", "duplicate key", text)
                self.assertEqual(errs, ["ERROR table %s: duplicate key %s in M" % (TABLE, want)])

    def test_the_id_in_a_refusal_message(self):  # F-20261205-75ue (line 318)
        for char, once in self.CHARS:
            with self.subTest(once):
                ident = "i" + char
                errs = self.only_error("id", "id must be ASCII", table({ident: ("src/a.py", "a + b", "a - b")},
                                                                       {ident: ("tests.test_a",)}))
                self.assertEqual(errs, ["ERROR table %s id 'i%s': id must be ASCII [A-Za-z0-9][A-Za-z0-9._-]{0,63}"
                                        % (TABLE, once)])

    def test_the_quoted_argument_of_a_refused_option(self):  # F-20261205-75ue (line 133)
        self.repo()
        want = ("ci_mutants: refused: --pr needs a whole number from 1 to 999999 (ASCII digits, no sign, no leading zero), "
                "got '%s'\n")
        for char, once in self.CHARS:
            with self.subTest(once):
                code, out, err = self.call(self.argv("plan", mode="pr", pr=char))
                self.assertEqual((code, out, err), (2, "", want % once))
        with self.subTest("longer than 80 characters"):
            code, out, err = self.call(self.argv("plan", mode="pr", pr="\xe9" * 100))
            self.assertEqual((code, out, err), (2, "", want % ("\\xe9" * 80 + "...")))


# ---- Task CImut T3: the proof records wired into the runner ----------------------------------------------------------
PROOF_FILE = ".strict-delivery/mutant-proofs/CI9.py"
FP_I1, FP_I2, FP_I3 = "5d6a52b8a1524f34", "65f22f04e550d469", "ae22df94b9ea76f6"  # sha256 of the JSON text of the row, 16 hex
FP_I1_STAR = "0c67b17f2b368a0d"  # the row i1 with the new text "a * b"
TEST_A, TEST_B = "tests.test_a.T.test_add", "tests.test_b.T.test_x"
ONE = table({"i1": SIMPLE_M["i1"]}, {"i1": SIMPLE_KILL["i1"]})
RULE = "-" * 70
A_CHANGE = {"src/a.py": BASE_FILES["src/a.py"] + "# touched\n"}  # a change of the target that leaves the old text once


def failed_run(*headers):
    """The output of a failed unittest run whose failure headers are ``headers`` (each preceded by the 70-= separator)."""
    body = "".join("%s\n%s\n%s\nTraceback (most recent call last):\nAssertionError\n\n" % ("=" * 70, h, RULE) for h in headers)
    return (1, "F\n" + body + RULE + "\nRan 1 test in 0.0s\n\nFAILED (failures=%d)\n" % len(headers), False)


def old_header(test):  # Python before 3.11: FAIL: test_add (tests.test_a.T)
    return "FAIL: %s (%s)" % (test.rsplit(".", 1)[1], test.rsplit(".", 1)[0])


def new_header(test):  # Python 3.11 and later: FAIL: test_add (tests.test_a.T.test_add)
    return "FAIL: %s (%s)" % (test.rsplit(".", 1)[1], test)


def proof_text(sha, entries):
    """A proof file written by hand: ``entries`` is {id: (fingerprint, tests tuple)}."""
    return "PROOF = {\n" + "".join('    "%s": ("%s", "%s", (%s)),\n' % (i, sha, fp, "".join('"%s", ' % t for t in tests))
                                   for i, (fp, tests) in sorted(entries.items())) + "}\n"


class WireFx(Fx):
    """A fixture whose proof file is committed on top of the table (the proof sha is the commit before it)."""

    def commit_proof(self, entries, sha=None):
        self.proof_sha = sha or self.head
        self.put(PROOF_FILE, proof_text(self.proof_sha, entries))
        self.head = commit_all(self.root, "proof")

    def proofed(self, entries, change=None, tables=None, base_extra=None, head_extra=None):
        """The repository at the head: the tables, then the proof commit, then (when given) the commit ``change``."""
        self.repo(tables if tables is not None else {TABLE: SIMPLE}, base_extra=base_extra, head_extra=head_extra)
        self.commit_proof(entries)
        if change:
            for rel, text in change.items():
                self.put(rel, text)
            self.head = commit_all(self.root, "change")
        return self.head

    def plan(self, **kw):
        code, out, err = self.call(self.argv("plan", **kw))
        self.assertEqual((code, err), (0, ""), out)
        return plan_lines(out), out

    def run_all(self, policy=None, mode="push", **kw):
        fake = Fake(self.root, policy)
        code, out, err = self.call(self.argv(mode=mode, **kw), execute=fake)
        return code, out, err, fake


class ProvenTest(WireFx):  # rows 1, 12
    def test_a_proven_id_is_not_run_and_a_stale_one_is(self):  # row 1: mode push
        self.proofed({"i1": (FP_I1, ())})
        got, out = self.plan(mode="push")
        self.assertEqual(got, {"i1": "PROVEN | at " + self.proof_sha, "i2": "RUN stale (no proof recorded)"})
        self.assertIn("ci_mutants: plan mode push sample 25 %: 1 to run, 1 proven, 0 not sampled, 1 parts", out)
        code, out, err, fake = self.run_all(killed_by_mutation)
        self.assertEqual(code, 0, out)
        self.assertEqual(verdicts(out), {"i2": "KILLED"})
        self.assertEqual({c[1] for c in fake.calls}, {("tests.test_b",)})  # no run, not even a baseline, for the proven id
        self.assertEqual({c[2]["src/a.py"] for c in fake.calls}, {fake.pristine["src/a.py"]})
        self.assertEqual(self.status(), "")

    def test_the_summary_lists_a_proven_id_and_it_never_fails_it(self):  # row 1
        self.proofed({"i1": (FP_I1, ())})
        code, out, err, fake = self.run_all(killed_by_mutation)
        line = [ln for ln in out.splitlines() if ln.startswith("i2: ")]
        code, out, err = self.call(self.argv("summary", mode="push"), env={
            "MUTANT_PLAN_RESULT": "success", "MUTANT_RESULT": "success", "MUTANT_LINES_1": wire("\n".join(line))})
        self.assertEqual(code, 0, out)
        self.assertIn("proven: i1 (%s) PROVEN | at %s" % (TABLE, self.proof_sha), out.splitlines())
        self.assertIn("ci_mutants: summary: 1 mutants: KILLED 1", out)

    def test_mode_pr_never_runs_a_proven_id(self):  # row 1
        self.proofed({"i1": (FP_I1, ()), "i2": (FP_I2, ())})
        got, out = self.plan(mode="pr")
        self.assertEqual(got, {"i1": "PROVEN | at " + self.proof_sha, "i2": "PROVEN | at " + self.proof_sha})
        self.assertIn("0 to run, 2 proven, 0 not sampled, 0 parts", out)

    def test_mode_full_runs_every_id_of_a_changed_table_whatever_the_proofs(self):  # rows 1, 3: the table is new against main
        self.proofed({"i1": (FP_I1, (TEST_A,)), "i2": (FP_I2, ())})
        got, out = self.plan(mode="push")
        self.assertEqual(got, {"i1": "PROVEN | at " + self.proof_sha, "i2": "PROVEN | at " + self.proof_sha})  # proofs are read here
        got, out = self.plan(mode="full")
        self.assertEqual(got, {"i1": "RUN full", "i2": "RUN full"})
        self.assertIn("ci_mutants: plan mode full sample 25 %: 2 to run, 0 proven, 0 not sampled, 1 parts", out.splitlines())
        code, out, err, fake = self.run_all(killed_by_mutation, mode="full")
        self.assertEqual((code, verdicts(out)), (0, {"i1": "KILLED", "i2": "KILLED"}), out)
        self.assertEqual({c[1] for c in fake.calls}, {("tests.test_a",), ("tests.test_b",)})  # the whole modules, not the tests

    def test_mode_full_runs_the_proven_ids_of_an_unchanged_table(self):  # rows 1, 3 (CImut Q1: was ..._skips_the_proven_ids_...)
        self.proofed({"i1": (FP_I1, (TEST_A,)), "i2": (FP_I2, ())}, tables={}, base_extra={TABLE: SIMPLE})
        got, out = self.plan(mode="push")
        self.assertEqual(got, {"i1": "PROVEN | at " + self.proof_sha, "i2": "PROVEN | at " + self.proof_sha})
        got, out = self.plan(mode="full")
        self.assertEqual(got, {"i1": "RUN full", "i2": "RUN full"})
        self.assertIn("ci_mutants: plan mode full sample 25 %: 2 to run, 0 proven, 0 not sampled, 1 parts", out.splitlines())
        code, out, err, fake = self.run_all(killed_by_mutation, mode="full")
        self.assertEqual((code, verdicts(out)), (0, {"i1": "KILLED", "i2": "KILLED"}), out)
        self.assertEqual({c[1] for c in fake.calls}, {("tests.test_a",), ("tests.test_b",)})  # whole KILL modules, not TEST_A
        self.assertEqual(self.status(), "")

    def test_mode_full_runs_a_stale_id_and_a_table_without_a_proof_file(self):  # row 2
        star = table({"i1": ("src/a.py", "a + b", "a * b"), "i2": SIMPLE_M["i2"]}, SIMPLE_KILL)
        self.proofed({"i1": (FP_I1, ()), "i2": (FP_I2, ())}, tables={}, base_extra={TABLE: star})  # i1's row differs from its proof
        got, out = self.plan(mode="push")
        self.assertEqual(got["i2"], "PROVEN | at " + self.proof_sha)
        self.assertTrue(got["i1"].startswith("RUN stale (the row changed"), got)
        got, out = self.plan(mode="full")
        self.assertEqual(got, {"i1": "RUN full", "i2": "RUN full"})
        other = ".strict-delivery/mutants/CI8.py"  # a second table, unchanged, with no proof file
        o = table({"o1": ("src/b.py", "'one'", "'uno'")}, {"o1": ("tests.test_b",)})
        self.proofed({"i1": (FP_I1, ()), "i2": (FP_I2, ())}, tables={}, base_extra={TABLE: SIMPLE, other: o})
        got, out = self.plan(mode="push")
        self.assertEqual(got, {"i1": "PROVEN | at " + self.proof_sha, "i2": "PROVEN | at " + self.proof_sha, "o1": "RUN stale (no proof recorded)"})
        got, out = self.plan(mode="full")
        self.assertEqual(got, {"i1": "RUN full", "i2": "RUN full", "o1": "RUN full"})
        self.assertIn("3 to run, 0 proven, 0 not sampled, 1 parts", out)

    def test_modes_pr_and_push_still_list_a_proven_id_of_an_unchanged_table_and_do_not_run_it(self):  # row 5
        self.proofed({"i1": (FP_I1, ())}, tables={}, base_extra={TABLE: SIMPLE})
        for mode in ("pr", "push"):
            with self.subTest(mode):
                got, out = self.plan(mode=mode)
                self.assertEqual(got["i1"], "PROVEN | at " + self.proof_sha)
                code, out, err, fake = self.run_all(killed_by_mutation, mode=mode)
                self.assertNotIn("i1", verdicts(out))
                self.assertNotIn(("tests.test_a",), {c[1] for c in fake.calls})


class StaleReasonTest(WireFx):  # row 2
    LIB = {"src/a.py": "import src.c\n\n\n" + BASE_FILES["src/a.py"], "src/c.py": "import src.d\n", "src/d.py": "D = 1\n"}
    HELPER = {"tests/helper_x.py": "H = 1\n",
              "tests/test_a.py": "from tests import helper_x\n" + BASE_FILES["tests/test_a.py"]}

    def stale(self, why, change, base_extra=None, entries=None):
        self.proofed(entries or {"i1": (FP_I1, ())}, change=change, base_extra=base_extra)
        got, out = self.plan(mode="push")
        self.assertTrue(got["i1"].startswith("RUN stale (" + why), (why, got))
        self.assertEqual(got["i2"], "RUN stale (no proof recorded)")
        code, out, err, fake = self.run_all(killed_by_mutation)
        self.assertEqual((code, verdicts(out)), (0, {"i1": "KILLED", "i2": "KILLED"}), out)  # a stale id runs

    def test_each_dependency_class_changed_alone(self):  # row 2 (T1 row 15)
        cases = (
            ("the target", {"src/a.py": BASE_FILES["src/a.py"] + "# x\n"}, None, "src/a.py"),
            ("a callee two imports away", {"src/d.py": "D = 2\n"}, self.LIB, "src/d.py"),
            ("a killing module", {"tests/test_a.py": BASE_FILES["tests/test_a.py"] + "# x\n"}, None, "tests/test_a.py"),
            ("a helper of the killing module", {"tests/helper_x.py": "H = 2\n"}, self.HELPER, "tests/helper_x.py"),
            ("a fixture", {"tests/fixtures/data.txt": "2\n"}, {"tests/fixtures/data.txt": "1\n"}, "tests/fixtures/data.txt"),
            ("tests/__init__.py", {"tests/__init__.py": "# x\n"}, None, "tests/__init__.py"),
            ("the runner", {"tests/ci_mutants.py": "# fixture runner 2\n"}, None, "tests/ci_mutants.py"),
            ("the proof library", {"tests/ci_proofs.py": "# 2\n"}, {"tests/ci_proofs.py": "# 1\n"}, "tests/ci_proofs.py"))
        for label, change, base_extra, name in cases:
            with self.subTest(label):
                self.stale("%s changed since the proof at " % name, change, base_extra)

    def test_the_row_changed(self):  # row 2 (T1 row 17)
        star = table({"i1": ("src/a.py", "a + b", "a * b"), "i2": SIMPLE_M["i2"]}, SIMPLE_KILL)
        self.stale("the row changed (fingerprint %s, proof %s)" % (FP_I1_STAR, FP_I1), {TABLE: star})

    def test_the_proof_sha_is_not_an_ancestor_or_unknown(self):  # row 2 (T1 row 17)
        self.repo()
        git(self.root, "checkout", "-q", "-b", "side")
        self.put("docs/side.txt", "s\n")
        side = commit_all(self.root, "side")
        git(self.root, "checkout", "-q", "feature")
        for label, sha, why in (("not an ancestor", side, "the proof sha %s is not an ancestor of the head" % side[:12]),
                                ("unknown", "d" * 40, "the proof sha %s is unknown to git" % ("d" * 12))):
            with self.subTest(label):
                self.commit_proof({"i1": (FP_I1, ())}, sha=sha)
                got, out = self.plan(mode="push")
                self.assertEqual(got["i1"], "RUN stale (%s)" % why)

    def test_a_dynamic_import_and_an_unparsable_module_in_the_closure(self):  # row 2 (T1 row 17)
        dynamic = {"src/a.py": "import importlib\n\nNAME = 'x'\nimportlib.import_module(NAME)\n\n\n" + BASE_FILES["src/a.py"]}
        self.stale("", {"src/b.py": "X = 'one'\nY = 'two'\n# x\n"}, base_extra=dynamic)  # (stale whatever the reason text)
        self.stale("dependency unknown", {"docs/readme.txt": "docs 2\n"},
                   base_extra={"src/a.py": "import src.c\n\n\n" + BASE_FILES["src/a.py"], "src/c.py": "def (\n"})

    def test_an_unrelated_change_and_a_change_of_the_table_comment_only_stay_proven(self):  # row 2 (T1 row 16)
        for label, change in (("unrelated file", {"docs/readme.txt": "docs 2\n"}),
                              ("a comment in the table", {TABLE: SIMPLE + "# a comment\n"}),
                              ("a source file nothing imports", {"src/b.py": "X = 'one'\nY = 'two'\n# x\n"})):
            with self.subTest(label):
                self.proofed({"i1": (FP_I1, ())}, change=change)
                got, out = self.plan(mode="push")
                self.assertEqual(got["i1"], "PROVEN | at " + self.proof_sha)

    def test_a_path_the_proof_check_refuses_is_stale_and_reported_by_the_run(self):  # row 2: fail closed
        m = {"i1": ("src/a b.py", "a + b", "a - b")}
        kill = {"i1": ("tests.test_a",)}
        fp = "0000000000000000"  # (never compared: the path is refused first)
        self.proofed({"i1": (fp, ())}, tables={TABLE: table(m, kill)}, head_extra={"src/a b.py": "a + b\n"})
        got, out = self.plan(mode="push")
        self.assertTrue(got["i1"].startswith("RUN stale (proof check refused ("), got)
        code, out, err, fake = self.run_all()
        self.assertEqual((code, verdicts(out)), (1, {"i1": "ERROR"}), out)
        self.assertEqual(fake.calls, [])


class ProofErrorsTest(WireFx):  # rows 3, 0a
    def check(self, label, text, want, files=None):
        """A repository whose proof file is ``text`` (and that holds ``files``): every command refuses with ``want``."""
        self.repo({TABLE: SIMPLE}, head_extra=dict(files or {}, **{PROOF_FILE: text}))
        for cmd in ("plan", "run", "summary"):
            with self.subTest("%s %s" % (label, cmd)):
                fake = Fake(self.root)
                code, out, err = self.call(self.argv(cmd, mode="push"), execute=fake, env={})
                self.assertEqual((code, out.splitlines()), (1, want), err)
                self.assertEqual(fake.calls, [])
                self.assertEqual(self.status(), "")

    def test_a_syntax_error_in_the_proof_file(self):  # row 3
        self.check("syntax", "PROOF = {\n",
                   ["ERROR proof %s: cannot be parsed (a syntax error, a NUL byte or nesting too deep)" % PROOF_FILE])

    def test_an_id_that_is_not_in_the_table(self):  # row 3
        self.check("stale id", proof_text("a" * 40, {"zz": (FP_I1, ())}),
                   ["ERROR proof %s id zz: not in the table (a stale proof: delete its line from %s, or the whole file)"
                    % (PROOF_FILE, PROOF_FILE)])

    def test_an_orphan_proof_file(self):  # row 3
        self.check("orphan", proof_text("a" * 40, {"i1": (FP_I1, ())}),
                   ["ERROR proof .strict-delivery/mutant-proofs/ZZ.py: no table of that name (an orphan)"],
                   files={".strict-delivery/mutant-proofs/ZZ.py": "PROOF = {}\n"})

    def test_a_proof_sha_of_4300_and_4301_digits_is_refused(self):  # row 0a
        for n in (4300, 4301):
            self.check("%d digits" % n, 'PROOF = {"i1": ("%s", "%s", ())}\n' % ("1" * n, FP_I1),
                       ["ERROR proof %s id i1: sha must be 40 or 64 lowercase hex digits" % PROOF_FILE])

    def test_the_tests_of_a_proof_with_u1fae8_are_refused(self):  # row 0b, the input of load_proofs
        self.repo()
        self.put(PROOF_FILE, 'PROOF = {"i1": ("%s", "%s", ("tests.test_a.T.test_\U0001fae8",))}\n' % ("a" * 40, FP_I1))
        self.head = commit_all(self.root, "u1fae8")
        code, out, err = self.call(self.argv("plan", mode="push"), env={})
        self.assertEqual(code, 1, out)
        self.assertTrue(out.startswith("ERROR proof %s id i1: test " % PROOF_FILE), out)
        self.assertTrue(out.isascii(), out)


class TargetedTest(WireFx):  # rows 4, 5, 6, 7
    ENTRY = {"i1": (FP_I1, (TEST_A,))}

    def setUp(self):
        super().setUp()
        self.proofed(self.ENTRY, change=A_CHANGE, tables={TABLE: ONE})

    def stages(self, fake):
        """The distinct (modules, mutated) pairs in order of first appearance, with how often each ran."""
        order, counts = [], collections.Counter()
        for _, mods, snap, _ in fake.calls:
            key = (mods, snap != fake.pristine)
            counts[key] += 1
            if key not in order:
                order.append(key)
        return order, counts

    def test_a_targeted_kill_runs_only_the_recorded_tests(self):  # row 4
        got, out = self.plan(mode="push")
        self.assertEqual(got, {"i1": "RUN stale (src/a.py changed since the proof at %s)" % self.proof_sha[:12]})

        def policy(py, mods, mutated):
            return failed_run(old_header(TEST_A) if py == PY39 else new_header(TEST_A)) if mutated else PASS
        code, out, err, fake = self.run_all(policy)
        self.assertEqual(code, 0, out)
        order, counts = self.stages(fake)
        self.assertEqual(order, [((TEST_A,), False), ((TEST_A,), True)])  # the seam saw only the test id
        self.assertEqual(counts, {((TEST_A,), False): 2, ((TEST_A,), True): 2})  # both interpreters, baseline and mutant
        self.assertIn("i1: KILLED | targeted ; 3.9 Ran 1 test FAILED ; 3.13 Ran 1 test FAILED ; tests=" + TEST_A, out.splitlines())
        self.assertEqual(self.status(), "")

    def test_a_stale_row_with_recorded_tests_still_runs_them_first(self):  # row 4: the fallback makes the verdict sound
        star = table({"i1": ("src/a.py", "a + b", "a * b")}, {"i1": ("tests.test_a",)})
        self.put(TABLE, star)
        self.head = commit_all(self.root, "row changed")
        got, out = self.plan(mode="push")
        self.assertTrue(got["i1"].startswith("RUN stale (the row changed"), got)
        code, out, err, fake = self.run_all(killed_by_mutation)
        self.assertEqual(self.stages(fake)[0], [((TEST_A,), False), ((TEST_A,), True)])

    def test_a_targeted_survivor_runs_the_whole_modules_and_that_verdict_counts(self):  # row 5
        def policy(py, mods, mutated):
            if mods == (TEST_A,) or not mutated:
                return PASS
            header = new_header if py == PY313 else old_header
            return failed_run(header(TEST_A), header("tests.test_a.T.test_two"))
        code, out, err, fake = self.run_all(policy)
        self.assertEqual(code, 0, out)
        order, counts = self.stages(fake)
        self.assertEqual(order, [((TEST_A,), False), ((TEST_A,), True), (("tests.test_a",), False), (("tests.test_a",), True)])
        self.assertEqual(set(counts.values()), {2})
        self.assertIn("i1: KILLED | modules (targeted SURVIVED) ; 3.9 Ran 1 test FAILED ; 3.13 Ran 1 test FAILED ; tests=%s,"
                      "tests.test_a.T.test_two" % TEST_A, out.splitlines())

    def test_a_targeted_split_runs_the_whole_modules_and_a_surviving_module_run_survives(self):  # row 5
        def policy(py, mods, mutated):
            if mods == (TEST_A,) and mutated and py == PY39:
                return failed_run(old_header(TEST_A))
            return PASS
        code, out, err, fake = self.run_all(policy)
        self.assertEqual(code, 0, out)
        self.assertEqual(self.stages(fake)[0][-1], (("tests.test_a",), True))
        self.assertIn("i1: SURVIVED | modules (targeted SPLIT) ; 3.9 Ran 3 tests OK ; 3.13 Ran 3 tests OK", out.splitlines())

    def test_a_targeted_timeout_and_a_targeted_error_stand(self):  # row 5
        def hang(py, mods, mutated):
            return HANG if mutated and py == PY313 else PASS
        code, out, err, fake = self.run_all(hang)
        self.assertEqual((code, verdicts(out)), (0, {"i1": "TIMEOUT"}), out)  # (the summary fails it, the run does not)
        self.assertIn("i1: TIMEOUT | targeted ; 3.9 Ran 3 tests OK ; 3.13 timed out", out.splitlines())
        self.assertEqual({c[1] for c in fake.calls}, {(TEST_A,)})  # no whole-module run

        def broken(py, mods, mutated):
            if mutated:
                raise RuntimeError("the fake runner broke")
            return PASS
        code, out, err, fake = self.run_all(broken)
        self.assertEqual((code, verdicts(out)), (1, {"i1": "ERROR"}), out)
        self.assertEqual({c[1] for c in fake.calls}, {(TEST_A,)})
        self.assertEqual(self.status(), "")

    def test_the_baseline_of_the_whole_modules_is_run_before_the_second_mutation_and_may_fail(self):  # row 5
        def policy(py, mods, mutated):
            if mods == ("tests.test_a",) and not mutated:
                return FAIL  # the whole modules fail unmutated
            return PASS
        code, out, err, fake = self.run_all(policy)
        self.assertEqual(code, 1, out)
        self.assertRegex(out, r"(?m)^i1: ERROR \| baseline failed: tests\.test_a failed on 3\.9 Ran 3 tests FAILED and "
                              r"3\.13 Ran 3 tests FAILED$")
        order, counts = self.stages(fake)
        self.assertEqual(order, [((TEST_A,), False), ((TEST_A,), True), (("tests.test_a",), False)])  # no second mutation
        self.assertEqual(self.status(), "")
        self.assertEqual(self.read("src/a.py"), A_CHANGE["src/a.py"].encode())

    def test_a_failing_baseline_of_the_targeted_tests_falls_back_to_the_whole_modules(self):  # row 6 (F-20261205-juzd)
        def policy(py, mods, mutated):  # a recorded test was renamed: the tests fail unmutated, the modules do not
            if mods == (TEST_A,):
                return FAIL
            return failed_run(new_header(TEST_A) if py == PY313 else old_header(TEST_A)) if mutated else PASS
        code, out, err, fake = self.run_all(policy)
        self.assertEqual(code, 0, out)
        order, counts = self.stages(fake)
        self.assertEqual(order, [((TEST_A,), False), (("tests.test_a",), False), (("tests.test_a",), True)])  # tests never mutated
        self.assertIn("i1: KILLED | modules (targeted baseline failed) ; 3.9 Ran 1 test FAILED ; 3.13 Ran 1 test FAILED ; tests="
                      + TEST_A, out.splitlines())
        self.assertEqual(self.status(), "")

    def test_a_failing_baseline_of_the_targeted_tests_and_of_the_modules_is_an_error(self):  # row 6
        def policy(py, mods, mutated):
            return FAIL if not mutated else PASS
        code, out, err, fake = self.run_all(policy)
        self.assertEqual(code, 1, out)
        self.assertRegex(out, r"(?m)^i1: ERROR \| baseline failed: tests\.test_a failed on 3\.9 Ran 3 tests FAILED and 3\.13 Ran 3 "
                              r"tests FAILED$")
        self.assertEqual(self.stages(fake)[0], [((TEST_A,), False), (("tests.test_a",), False)])  # nothing was mutated

    def test_an_empty_tests_tuple_and_no_proof_run_the_whole_modules(self):  # row 7
        for label, entries in (("empty tuple", {"i1": (FP_I1, ())}), ("no proof", {})):
            with self.subTest(label):
                self.proofed(entries, change=A_CHANGE, tables={TABLE: ONE})
                code, out, err, fake = self.run_all(killed_by_mutation)
                self.assertEqual(code, 0, out)
                self.assertEqual(self.stages(fake)[0], [(("tests.test_a",), False), (("tests.test_a",), True)])
                self.assertIn("i1: KILLED | 3.9 Ran 3 tests FAILED ; 3.13 Ran 3 tests FAILED ; tests=-", out.splitlines())


class KilledTestsTest(Fx):  # rows 8, 0b
    def killed(self, text39, text313):
        """The KILLED line of one id when 3.9 prints ``text39`` and 3.13 ``text313`` for the mutated run."""
        self.repo({TABLE: ONE})

        def policy(py, mods, mutated):
            return (text39 if py == PY39 else text313) if mutated else PASS
        code, out, err, fake = self.go(Fake(self.root, policy), mode="push")
        self.assertEqual(code, 0, out)
        self.out = out
        return [ln for ln in out.splitlines() if ln.startswith("i1: ")][0].rsplit(" ; ", 1)[1]

    def test_readable_on_both_is_the_sorted_intersection(self):  # row 8
        t = ["tests.test_a.T.test_%s" % c for c in "dcab"]
        got = self.killed(failed_run(*[old_header(x) for x in t[:3]] + ["ERROR: test_z (tests.test_a.T)"]),
                          failed_run(*[new_header(x) for x in t[1:]] + ["FAIL: test_a (tests.test_a.T.test_a) [msg]"]))
        self.assertEqual(got, "tests=tests.test_a.T.test_a,tests.test_a.T.test_c")  # {d, c, a, z} and {c, a, b}

    def test_unreadable_on_one_or_disjoint_is_a_dash(self):  # row 8
        a, b = new_header(TEST_A), new_header(TEST_B)
        self.assertEqual(self.killed(failed_run(old_header(TEST_A)), failed_run("FAIL: setUpClass (tests.test_a.T)")), "tests=-")
        self.assertEqual(self.killed(FAIL, failed_run(a)), "tests=-")  # no header at all on 3.9
        self.assertEqual(self.killed(failed_run(a), FAIL), "tests=-")
        self.assertEqual(self.killed(failed_run(old_header(TEST_A)), failed_run(b)), "tests=-")  # disjoint

    def test_at_most_eight_tests_are_listed(self):  # row 8
        t = ["tests.test_a.T.test_%02d" % i for i in range(10)]
        got = self.killed(failed_run(*[old_header(x) for x in t]), failed_run(*[new_header(x) for x in reversed(t)]))
        self.assertEqual(got, "tests=" + ",".join(t[:8]))

    def test_a_test_of_another_module_is_left_out(self):  # F-20261205-ce76: a killing module imports a TestCase of test_other
        other = "tests.test_other.T.test_z"
        got = self.killed(failed_run(old_header(TEST_A), old_header(other)), failed_run(new_header(TEST_A), new_header(other)))
        self.assertEqual(got, "tests=" + TEST_A)
        self.assertEqual(self.killed(failed_run(old_header(other)), failed_run(new_header(other))), "tests=-")

    def test_a_header_with_u1fae8_cannot_be_placed(self):  # row 0b
        bad = "FAIL: test_add (tests.test_a.T\U0001fae8)"
        self.assertEqual(self.killed(failed_run(bad), failed_run(bad)), "tests=-")
        self.assertEqual(self.killed(failed_run(bad, old_header(TEST_A)), failed_run(bad, new_header(TEST_A))), "tests=-")

    def test_the_line_is_printable_ascii_whatever_the_output_says(self):  # row 8, 0b
        self.killed(failed_run("FAIL: test_\U0001fae8 (tests.test_a.T)"), failed_run("FAIL: test_\xe9 (tests.test_a.T)"))
        self.assertTrue(all(ch == "\n" or " " <= ch <= "~" for ch in self.out), self.out)


class SummaryProofLineTest(WireFx):  # row 9
    def summary(self, line_texts, **kw):
        lines = "\n".join(line_texts)
        return self.call(self.argv("summary", mode="push", **kw), env={
            "MUTANT_PLAN_RESULT": "success", "MUTANT_RESULT": "success", "MUTANT_LINES_1": wire(lines)})

    def test_one_proof_line_per_killed_id_after_the_listing(self):  # row 9
        self.proofed({}, tables={TABLE: SIMPLE})
        head = self.head
        two = "i1: KILLED | 3.9 Ran 3 tests FAILED ; 3.13 Ran 3 tests FAILED ; tests=%s,tests.test_a.T.test_zz" % TEST_A
        code, out, err = self.summary([two, "i2: SURVIVED | 3.9 Ran 3 tests OK ; 3.13 Ran 3 tests OK"])
        self.assertEqual(code, 0, out)
        want = ["PROOF CI9.py i1 %s %s %s,tests.test_a.T.test_zz" % (head, FP_I1, TEST_A)]
        lines = out.splitlines()
        self.assertEqual([ln for ln in lines if ln.startswith("PROOF")], want)
        self.assertLess(max(i for i, ln in enumerate(lines) if ln.startswith("survivor: ")), lines.index(want[0]))

    def test_unknown_tests_print_a_dash(self):  # row 9
        self.proofed({})
        for label, tail in (("dash", " ; tests=-"), ("absent", ""), ("not the grammar", " ; tests=zz"),
                            ("three parts", " ; tests=tests.test_a.T")):
            with self.subTest(label):
                lines = ["i1: KILLED | 3.9 Ran 3 tests FAILED ; 3.13 Ran 3 tests FAILED" + tail,
                         "i2: KILLED | 3.9 Ran 3 tests FAILED ; 3.13 Ran 3 tests FAILED ; tests=%s" % TEST_B]
                code, out, err = self.summary(lines)
                self.assertEqual(code, 0, out)
                self.assertEqual([ln for ln in out.splitlines() if ln.startswith("PROOF")], [
                    "PROOF CI9.py i1 %s %s -" % (self.head, FP_I1), "PROOF CI9.py i2 %s %s %s" % (self.head, FP_I2, TEST_B)])

    def test_a_proof_line_never_names_a_test_outside_the_kill_modules_and_record_takes_the_log(self):  # F-20261205-ce76
        self.proofed({})
        head = self.head
        lines = ["i1: KILLED | x ; tests=tests.test_other.T.test_z,%s" % TEST_A, "i2: KILLED | x ; tests=tests.test_other.T.test_z"]
        code, out, err = self.summary(lines)
        self.assertEqual(code, 0, out)
        want = ["PROOF CI9.py i1 %s %s %s" % (head, FP_I1, TEST_A), "PROOF CI9.py i2 %s %s -" % (head, FP_I2)]
        self.assertEqual([ln for ln in out.splitlines() if ln.startswith("PROOF")], want)
        log = os.path.join(self.tmp, "summary.log")
        with open(log, "w") as fh:
            fh.write("\n".join(want) + "\n")
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(ci_proofs.main(["record", "--head", head, "--log", log], root=self.root), 0)  # (not refused)

    def test_not_run_writes_no_proof_line(self):  # CI30.4b part 1, row 9.1: the part is encoded by _encode_lines, as ``run`` writes it
        self.proofed({})
        head = self.head
        killed = "%s: KILLED | 3.9 Ran 3 tests FAILED ; 3.13 Ran 3 tests FAILED ; tests=%s"
        for not_run, other, fp, test in (("i1", "i2", FP_I2, TEST_B), ("i2", "i1", FP_I1, TEST_A)):
            with self.subTest(not_run):
                text = ci_mutants._encode_lines(sorted(["%s: NOT_RUN | budget" % not_run, killed % (other, test)]))
                code, out, err = self.call(self.argv("summary", mode="push"), env={
                    "MUTANT_PLAN_RESULT": "success", "MUTANT_RESULT": "success", "MUTANT_LINES_1": text})
                self.assertEqual((code, err), (1, ""), out)
                lines = out.splitlines()
                self.assertIn("FAIL job 1: 1 NOT_RUN ids: %s" % not_run, lines)  # read as a NOT_RUN line, not as an unreadable one
                self.assertNotIn("unreadable", out)
                self.assertEqual([ln for ln in lines if ln.startswith("PROOF")], ["PROOF CI9.py %s %s %s %s" % (other, head, fp, test)])
                self.assertFalse([ln for ln in lines if ln.startswith("PROOF") and ln.split()[2] == not_run])  # no PROOF line names it

    def test_no_proof_line_for_an_id_that_is_not_killed_or_has_no_single_line(self):  # row 9
        self.proofed({})
        code, out, err = self.summary(["i1: SURVIVED | x", "i2: KILLED | x ; tests=" + TEST_B, "i2: KILLED | x ; tests=" + TEST_B])
        self.assertEqual(code, 1, out)
        self.assertEqual([ln for ln in out.splitlines() if ln.startswith("PROOF")], [])


class RoundTripTest(WireFx):  # row 9, the end-to-end run of the brief (item 6)
    M3 = {"i1": ("src/a.py", "a + b", "a - b"), "i2": ("src/b.py", "'two'", "'three'"), "i3": ("src/a.py", "VERSION = 1", "VERSION = 2")}
    K3 = {"i1": ("tests.test_a",), "i2": ("tests.test_b",), "i3": ("tests.test_c",)}

    def test_full_run_record_commit_then_pr_run(self):  # rows 1, 9
        self.repo({TABLE: table(self.M3, self.K3)})
        first = self.head

        def policy(py, mods, mutated):  # i1 and i2 are killed, with the failing test headers in the text
            if not mutated:
                return PASS
            if b"a - b" in self.read("src/a.py"):
                return failed_run(old_header(TEST_A) if py == PY39 else new_header(TEST_A))
            if b"'three'" in self.read("src/b.py"):
                return failed_run(old_header(TEST_B) if py == PY39 else new_header(TEST_B))
            return PASS
        code, out, err, fake = self.run_all(policy, mode="full")
        self.assertEqual((code, verdicts(out)), (0, {"i1": "KILLED", "i2": "KILLED", "i3": "SURVIVED"}), out)
        job_lines = "\n".join(ln for ln in out.splitlines() if LINE.match(ln))
        code, out, err = self.call(self.argv("summary", mode="full"), env={
            "MUTANT_PLAN_RESULT": "success", "MUTANT_RESULT": "success", "MUTANT_LINES_1": wire(job_lines)})
        self.assertEqual(code, 0, out)
        log = os.path.join(self.tmp, "summary.log")
        with open(log, "w") as fh:
            fh.write("\n".join("2026-12-05T10:00:00.1234567Z " + ln for ln in out.splitlines()) + "\n")
        self.assertEqual([ln for ln in out.splitlines() if ln.startswith("PROOF")], [
            "PROOF CI9.py i1 %s %s %s" % (first, FP_I1, TEST_A), "PROOF CI9.py i2 %s %s %s" % (first, FP_I2, TEST_B)])
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(ci_proofs.main(["record", "--head", first, "--log", log], root=self.root), 0)
        self.assertEqual(self.read(PROOF_FILE).decode(), (
            "# Proofs of .strict-delivery/mutants/CI9.py: written by python -m tests.ci_proofs record; do not edit by hand.\n"
            'PROOF = {\n    "i1": ("%s", "%s", ("%s",)),\n    "i2": ("%s", "%s", ("%s",)),\n}\n'
            % (first, FP_I1, TEST_A, first, FP_I2, TEST_B)))
        self.head = commit_all(self.root, "proofs")
        got, out = self.plan(mode="pr")  # the new head: the two killed ids are proven, the survivor is not
        self.assertEqual(got["i1"], "PROVEN | at " + first)
        self.assertEqual(got["i2"], "PROVEN | at " + first)
        self.assertFalse(got["i3"].startswith("PROVEN"), got)
        got, out = self.plan(mode="push")
        self.assertEqual(got["i3"], "RUN stale (no proof recorded)")
        self.put("src/b.py", "X = 'one'\nY = 'two'\n# touched\n")  # a commit that changes one target
        self.head = commit_all(self.root, "touch b")
        got, out = self.plan(mode="push")
        self.assertEqual(got["i1"], "PROVEN | at " + first)
        self.assertEqual(got["i2"], "RUN stale (src/b.py changed since the proof at %s)" % first[:12])
        self.assertEqual(got["i3"], "RUN stale (no proof recorded)")


class ProtectionTest(WireFx):  # row 10
    def test_the_proof_library_its_tests_and_the_proof_directory_are_protected(self):  # row 10
        files = {"tests/ci_proofs.py": "X = 1\n", "tests/test_ci_proofs.py": "X = 1\n", PROOF_FILE: "PROOF = {}\n"}
        want = {"p1": "path 'tests/ci_proofs.py' is protected (equal to tests/ci_proofs.py)",
                "p2": "path 'tests/test_ci_proofs.py' is protected (equal to tests/test_ci_proofs.py)",
                "p3": "path '%s' is protected (.strict-delivery/mutant-proofs)" % PROOF_FILE}
        m = {"p1": ("tests/ci_proofs.py", "X = 1", "X = 2"), "p2": ("tests/test_ci_proofs.py", "X = 1", "X = 2"),
             "p3": (PROOF_FILE, "PROOF = {}", "PROOF = {1: 1}")}
        self.repo({TABLE: table(m, {i: ("tests.test_a",) for i in m})}, head_extra=files)
        code, out, err, fake = self.run_all(killed_by_mutation, mode="full")
        self.assertEqual(code, 1, out)
        self.assertEqual({k: v[1] for k, v in lines_of(out).items()}, {k: " | " + w for k, w in want.items()}, out)
        self.assertEqual(verdicts(out), {"p1": "ERROR", "p2": "ERROR", "p3": "ERROR"})
        self.assertEqual(fake.calls, [])
        self.assertEqual(self.status(), "")


class WireDocsTest(unittest.TestCase):  # rows 11, 0c
    def flat(self, text):
        return " ".join(text.split())

    def test_the_module_docstring_states_modes_proofs_targeted_runs_and_the_record_step(self):  # row 11
        doc = self.flat(ci_mutants.__doc__)
        for needle in ("PROVEN | at <sha>", "tests/ci_proofs.py", ".strict-delivery/mutant-proofs", "targeted", "SURVIVED or SPLIT",
                       "whole KILL modules", "; tests=", "PROOF <table file name> <id> <sha> <fingerprint> <tests>",
                       "python -m tests.ci_proofs record --head SHA --log FILE", "mutants-full", "ERROR proof", "tests/__init__.py",
                       "is not an ancestor of the head or is unknown to git", "modules (targeted baseline failed)"):
            self.assertTrue(needle in doc, needle)
        self.assertTrue("(every id in this version: the proof records are task CImut T3's)" not in doc)
        self.assertTrue("until then no id has a proof" not in self.flat(ci_mutants._stale.__doc__))

    def test_contributing_names_the_record_step_and_the_workflow_trigger(self):  # row 11
        text = self.flat(repo_text("CONTRIBUTING.md"))
        for needle in ("mutants-full", "python -m tests.ci_proofs record --head <sha> --log <saved summary log>",
                       "mutation workflow runs only when a table, a proof, a runner file or a table target changes",
                       "is proven once a proof is recorded", "`tests/__init__.py`", "not an ancestor of the head or is unknown to git",
                       "deletes that bug's line from the proof file", "or no longer pass"):
            self.assertTrue(needle in text, needle)
        for stale in ("only the tables the pull request adds or changes", "that a pull request adds or changes"):
            self.assertTrue(stale not in text, stale)
            self.assertTrue(stale not in self.flat(ci_mutants.__doc__), stale)

    def test_the_dependency_set_and_mode_full_are_stated_as_the_code_has_them(self):  # F-20261205-ww5q, CImut Q1 (docs rows)
        docs = {"tests/ci_mutants.py": self.flat(ci_mutants.__doc__),
                "tests/ci_proofs.py": self.flat(ci_proofs.__doc__),
                "CONTRIBUTING.md": self.flat(repo_text("CONTRIBUTING.md")),
                ".github/workflows/mutants.yml": self.flat(re.sub(r"(?m)^\s*#\s?", "", repo_text(".github/workflows/mutants.yml")))}
        for name in ("tests/ci_mutants.py", "CONTRIBUTING.md"):  # the wrong statement: a killing module's imports, all of them
            for wrong in ("killing modules and what those import", "killing test modules and what those import"):
                self.assertTrue(wrong not in docs[name], (name, wrong))
        self.assertTrue("its killing modules and every ``tests`` module those import" in docs["tests/ci_mutants.py"])
        self.assertTrue("its killing test modules and every `tests` module those import" in docs["CONTRIBUTING.md"])
        self.assertTrue("every KILL module and every ``tests`` module those import" in docs["tests/ci_proofs.py"])
        self.assertTrue("every ``tests.test*`` module those import" not in docs["tests/ci_proofs.py"])
        self.assertTrue("the ``tests.test*`` modules those import directly or through any ``tests`` module" in docs["tests/ci_mutants.py"])
        for name, prefix in (("tests/ci_mutants.py", "literal ``pkg.`` prefix"), ("CONTRIBUTING.md", "literal `pkg.` prefix")):
            # F-20261205-avp7: a dynamic or star import widens the dependency set (owner Ruling 1), so "no file outside tests/" is false
            self.assertTrue("(not a file outside" not in docs[name], name)
            for needle in ("a literal import of a file outside", "a dynamic", "makes every tracked", prefix, "a star import adds the package's files"):
                self.assertTrue(needle in docs[name], (name, needle))
        for name, text in docs.items():  # mode full is every id of every table, no proof read
            for stale in ("of the tables the head adds or changes", "every STALE id of the other tables",
                          "every bug of the tables it adds or changes", "for a changed table"):
                self.assertTrue(stale not in text, (name, stale))
        self.assertTrue("every id of every table runs on its whole KILL modules; no proof is read" in docs["tests/ci_mutants.py"])
        self.assertTrue("runs every bug of every table, whatever its proof says: the stream-end run" in docs["CONTRIBUTING.md"])
        self.assertTrue("the stream-end run, every id of every table, no proof read; mode push: every stale id)"
                        in docs[".github/workflows/mutants.yml"])
        self.assertTrue("every id without a proof" not in docs[".github/workflows/mutants.yml"])

    def test_no_except_star_in_the_module(self):  # row 0c: absent on 3.9 (the name is pinned by StrictDeliveryWorkflowTest, K3)
        source = repo_text("tests/ci_mutants.py")
        self.assertIsNone(re.search(r"except\s*\*", source))
        self.assertFalse([n for n in ast.walk(ast.parse(source)) if type(n).__name__ == "TryStar"])


# ---- Task CI30.1: the plan reads each file once -------------------------------------------------------------------------
class CountedPlanCache:
    """Context manager: every PlanCache made inside is kept in ``made`` (the class stays the real one, so the exact-type guard
    of ``stale_reason`` still accepts it)."""

    def __init__(self):
        self.made = []

    def __enter__(self):
        real, made = ci_proofs.PlanCache.__init__, self.made

        def init(cache):
            made.append(cache)
            real(cache)
        self.patch = mock.patch.object(ci_proofs.PlanCache, "__init__", init)
        self.patch.start()
        return self

    def __exit__(self, *exc):
        self.patch.stop()
        return False


class CachedPlanTest(WireFx):  # rows 2, 3: the plan of a cached run equals the plan of an uncached run
    """The oracle is the uncached plan: ``ci_proofs.PlanCache`` is replaced by a function that answers None, so ``_make_plan``
    hands every ``_stale`` call no cache (today's path). The plan is the product of table layouts (one table of nine ids, or one
    table per target) x six assignments of the six proof states to the nine ids x the modes pr, full and push; the ids are
    every pair of 3 targets x 3 KILL tuples. The six assignments of a layout are a Latin square: assignment j gives id i the
    state S[(i + j) % 6], S being the states under one seeded permutation of that layout, so every id meets every state in
    each layout (the test checks the set it built against the product of the literal dimensions)."""
    TARGETS = ("src/t1.py", "src/t2.py", "src/t3.py")
    KILLS = (("tests.test_a",), ("tests.test_b",), ("tests.test_a", "tests.test_b"))
    STATES = ("none", "fingerprint changed", "sha unknown", "not an ancestor", "dependency changed", "PROVEN")
    FILES = {"src/shared.py": "S = 1\n", "tests/helper_a.py": "H = 1\n",
             "src/t1.py": "from src import shared\nVALUE = 1\n", "src/t2.py": "from src import shared\nVALUE = 1\n",
             "src/t3.py": "from src import shared\nVALUE = 1\n",
             "tests/test_a.py": "from tests import helper_a\n" + BASE_FILES["tests/test_a.py"]}
    CHANGE = {"tests/helper_a.py": "H = 2\n", "src/t1.py": "from src import shared\nVALUE = 1\n# changed\n"}
    SEED = 20261210

    def rows(self):
        """[(id, target, KILL tuple)] in the order of the product."""
        return [("g%d%d" % (t + 1, k + 1), self.TARGETS[t], self.KILLS[k]) for t in range(3) for k in range(3)]

    def tables_of(self, layout):
        rows = self.rows()
        groups = {TABLE: rows} if layout == "one table" else {
            ".strict-delivery/mutants/CI9%s.py" % "abc"[t]: [r for r in rows if r[1] == self.TARGETS[t]] for t in range(3)}
        return {name: table({i: (target, "VALUE = 1", "VALUE = 2") for i, target, kill in group},
                            {i: kill for i, target, kill in group}) for name, group in groups.items()}, groups

    def build_repo(self, layout, states):
        tables, groups = self.tables_of(layout)
        self.repo(tables, base_extra=self.FILES, head_extra=self.CHANGE)
        c1 = self.head
        c0 = git(self.root, "rev-parse", "main")
        git(self.root, "checkout", "-q", "-b", "side", "main")
        self.put("docs/side.txt", "side\n")
        side = commit_all(self.root, "side")
        git(self.root, "checkout", "-q", "feature")
        shas = {"fingerprint changed": c1, "sha unknown": "d" * 40, "not an ancestor": side, "dependency changed": c0, "PROVEN": c1}
        for name, group in groups.items():
            entries = []
            for ident, target, kill in group:
                state = states[ident]
                self.built.add((layout, ident, state))
                if state != "none":
                    fp = "0" * 16 if state == "fingerprint changed" else ci_proofs.fingerprint(target, "VALUE = 1", "VALUE = 2", kill)
                    entries.append('    "%s": ("%s", "%s", ()),\n' % (ident, shas[state], fp))
            if entries:
                self.put(".strict-delivery/mutant-proofs/" + os.path.basename(name), "PROOF = {\n" + "".join(entries) + "}\n")
        self.head = commit_all(self.root, "proofs")

    def plan_run(self, mode, cached):
        target = os.path.join(self.tmp, "output%d" % next(COUNTER))
        with CountedPlanCache() as counted:
            if cached:
                code, out, err = self.call(self.argv("plan", mode=mode), env={"GITHUB_OUTPUT": target})
            else:
                with mock.patch.object(ci_proofs, "PlanCache", create=True, new=lambda: None):
                    code, out, err = self.call(self.argv("plan", mode=mode), env={"GITHUB_OUTPUT": target})
        with open(target, "rb") as fh:
            return (code, out, err, fh.read()), len(counted.made)

    def test_cached_plan_equals_uncached_generated(self):  # rows 2, 3
        rng = random.Random(self.SEED)
        seen = set()
        self.built = set()  # (layout, id, state) of every repo the test built
        for layout in ("one table", "one table per target"):
            order = list(self.STATES)
            rng.shuffle(order)  # one seeded permutation per layout: it relabels the states and keeps the Latin square
            for k in range(len(order)):
                states = [order[(i + k) % len(order)] for i in range(9)]  # id i meets order[(i + k) % 6]
                with self.subTest(layout=layout, k=k):
                    self.build_repo(layout, {r[0]: s for r, s in zip(self.rows(), states)})
                    for mode in ("pr", "full", "push"):
                        plain, plain_made = self.plan_run(mode, cached=False)
                        cached, cached_made = self.plan_run(mode, cached=True)
                        self.assertEqual((plain[0], plain[2]), (0, ""), (mode, plain[1]))
                        self.assertEqual(cached, plain, mode)  # stdout, stderr, the exit code and GITHUB_OUTPUT, byte for byte
                        self.assertEqual((plain_made, cached_made), (0, 1))  # the cached plan did use a PlanCache
                        if mode == "push":
                            seen.update(plan_lines(cached[1]).values())
        full = set(itertools.product(("one table", "one table per target"),  # the product, written from its dimensions
                                     ("g11", "g12", "g13", "g21", "g22", "g23", "g31", "g32", "g33"),
                                     ("none", "fingerprint changed", "sha unknown", "not an ancestor", "dependency changed", "PROVEN")))
        self.assertEqual(len(full), 108)
        self.assertEqual(self.built, full)  # every id met every state in each layout
        for fragment in ("RUN stale (no proof recorded)", "RUN stale (the row changed (fingerprint ", "is unknown to git)",
                         "is not an ancestor of the head)", "RUN stale (tests/helper_a.py changed since the proof at ",
                         "RUN stale (src/t1.py changed since the proof at ", "PROVEN | at "):
            self.assertTrue(any(fragment in text for text in seen), fragment)  # every proof state reached the comparison

    def test_every_stale_call_of_a_command_gets_the_one_cache(self):  # the interface of Task CI30.1
        self.proofed({"i1": (FP_I1, ())})
        firsts = []
        for _ in range(2):
            with mock.patch.object(ci_proofs, "stale_reason", wraps=ci_proofs.stale_reason) as seam:
                code, out, err = self.call(self.argv("plan", mode="push"))
            self.assertEqual((code, err), (0, ""), out)
            caches = [c.kwargs.get("cache") for c in seam.call_args_list]
            self.assertEqual(len(caches), 2)  # one call per id, i1 and i2
            self.assertTrue(all(type(c) is ci_proofs.PlanCache for c in caches), caches)
            self.assertIs(caches[0], caches[1])
            firsts.append(caches[0])
        self.assertIsNot(firsts[0], firsts[1])  # one cache per command, never kept between two


class CacheMadeAfterTheChecksTest(Fx):  # row 6
    def test_cache_made_after_head_check(self):  # row 6
        with CountedPlanCache() as counted:
            self.repo({TABLE: SIMPLE})
            for mode in ("pr", "push", "full"):
                counted.made.clear()
                code, out, err = self.call(self.argv("plan", mode=mode))
                self.assertEqual((code, err, len(counted.made)), (0, "", 1), mode)  # one cache per command
            counted.made.clear()
            code, out, err, fake = self.go(mode="push")
            self.assertEqual((code, len(counted.made)), (0, 1), out)  # run makes its own plan: one cache
            counted.made.clear()
            git(self.root, "checkout", "-q", "main")  # the head is not the checked-out commit: refused before any cache
            code, out, err = self.call(self.argv("plan", mode="push", head=self.head))
            self.assertEqual((code, counted.made), (1, []), out)
            self.assertIn("ERROR head", out)
            self.repo({TABLE: "M = {\n"})  # a table that is refused: no cache either
            code, out, err = self.call(self.argv("plan", mode="push"))
            self.assertEqual((code, counted.made), (1, []), out)
            self.assertIn("ERROR table", out)


class SandboxPlanTest(WireFx):  # row 9
    """The plan of a sandbox tree, written by hand in the test's own mkdtemp sandbox (mode push, the production ``main``), parses
    each file once. The tree carries the two properties the plan's cache is for, and no other stream can trim them (the plan of
    the real tables used to be the premise of row 9: 145 rows, and every trim by another stream broke it): two targets T1 and T2
    that two rows each share, whose closures share two imported modules S1 and S2 (a second parse of one of them shows as a
    path twice), and a third module S3 that only S1 imports, so that it is reached through one more step of the closure. Every
    row is proven by its proof (the proof sha is the commit before the proof file), so every row reads both closures."""
    T1, T2 = "src/t1.py", "src/t2.py"
    FILES = {
        "src/t1.py": "from src import s1, s2\nVALUE = 1\nOTHER = 10\n",
        "src/t2.py": "from src import s1, s2\nVALUE = 1\nOTHER = 10\n",
        "src/s1.py": "from src import s3\nS = 1\n",  # the third module is imported by S1 alone
        "src/s2.py": "S = 2\n",
        "src/s3.py": "S = 3\n",
    }
    ROWS = {"i1": ("src/t1.py", "VALUE = 1", "VALUE = 2"), "i2": ("src/t1.py", "OTHER = 10", "OTHER = 11"),
            "i3": ("src/t2.py", "VALUE = 1", "VALUE = 2"), "i4": ("src/t2.py", "OTHER = 10", "OTHER = 11")}

    def test_plan_on_sandbox_tree_parses_each_file_once(self):  # row 9: a count, not a time
        kill = {ident: ("tests.test_a",) for ident in self.ROWS}
        self.repo({TABLE: table(self.ROWS, kill)}, base_extra=self.FILES)
        self.commit_proof({ident: (ci_proofs.fingerprint(path, old, new, kill[ident]), ())
                           for ident, (path, old, new) in self.ROWS.items()})
        self.assertEqual(dict(collections.Counter(path for path, _, _ in self.ROWS.values())), {self.T1: 2, self.T2: 2})  # rows share a target
        for target in (self.T1, self.T2):  # the hand oracle: each target imports S1 and S2, and not S3
            self.assertIn("from src import s1, s2\n", self.FILES[target])
            self.assertNotIn("s3", self.FILES[target])
        self.assertIn("from src import s3\n", self.FILES["src/s1.py"])
        with mock.patch.object(ci_proofs, "_imports", wraps=ci_proofs._imports) as seam:
            code, out, err = self.call(self.argv("plan", mode="push"))
        self.assertEqual((code, err), (0, ""), out)
        parsed = [c.args[1] for c in seam.call_args_list]
        # Row 9's bound (the controller's ruling, records stream 30; ci30-plan.md :50, :62; v02-design.md :693): every path the
        # plan parses is parsed once and is a tracked .py file.
        self.assertEqual(len(parsed), len(set(parsed)), sorted(p for p in set(parsed) if parsed.count(p) > 1))  # no file twice
        tracked_py = {p for p in git(self.root, "ls-files", "-z").split("\0") if p.endswith(".py")}
        self.assertEqual(set(parsed) - tracked_py, set())
        for path in (self.T1, self.T2, "src/s1.py", "src/s2.py", "src/s3.py"):  # the targets, the shared modules and the third one
            self.assertEqual(parsed.count(path), 1, path)
        lines = plan_lines(out)
        self.assertEqual(sorted(lines), sorted(self.ROWS), out)  # every row was planned, one line each
        self.assertEqual(set(lines.values()), {"PROVEN | at " + self.proof_sha}, out)  # and every closure was read to its end


class RealTreePlanTest(Fx):  # row 9
    """The plan of the real repository at its head (mode push, the production ``main``) over one real table parses each file
    once. The table is chosen when the test runs: the real table with the fewest rows, at least one, ties broken by path, so the
    plan costs its three git calls per row for a few rows and no premise names a table or counts rows (other streams trim and add
    rows and tables; a named table or a count then breaks this test, as it broke CI run 49500185959). It is a smoke test of the
    production call path on the real tree: the properties the cache is for (a target several rows share, two closures that share
    a module) are tested on the sandbox tree of ``SandboxPlanTest``."""

    def test_plan_on_real_tree_parses_each_file_once(self):  # row 9: a count, not a time
        head = git(REPO, "rev-parse", "HEAD")
        seen = {}
        real_table_paths, real_orphans = ci_mutants._table_paths, ci_proofs.orphans

        def narrowed(tracked):  # only the chosen real table is read; a table error of the real function is kept
            paths, errors = real_table_paths(tracked)
            if not seen:
                counts = {}
                for rel in paths:
                    rows = ci_mutants._load_table(REPO, rel, tracked)[0]
                    if rows:
                        counts[rel] = len(rows)
                seen.update(all=paths, counts=counts, chosen=min(counts, key=lambda rel: (counts[rel], rel)) if counts else None)
            return [seen["chosen"]] if seen["chosen"] is not None else [], errors

        def orphans(root, rels):  # the real check, against every real table: the other tables' proof files are no orphans
            return real_orphans(root, seen["all"])

        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err), \
                mock.patch.object(ci_mutants, "_table_paths", narrowed), mock.patch.object(ci_proofs, "orphans", orphans), \
                mock.patch.object(ci_proofs, "_imports", wraps=ci_proofs._imports) as seam:
            code = ci_mutants.main(["plan", "--head", head, "--mode", "push"], root=REPO, env={})
        self.assertEqual((code, err.getvalue()), (0, ""), out.getvalue()[:2000])
        chosen, counts = seen["chosen"], seen["counts"]
        self.assertIsNotNone(chosen, "no real table has a row")
        self.assertEqual(sorted(p for p in counts if (counts[p], p) < (counts[chosen], chosen)), [])  # the fewest rows, then the path
        parsed = [c.args[1] for c in seam.call_args_list]
        # Row 9's bound (the controller's ruling, records stream 30; ci30-plan.md :50, :62; v02-design.md :693): every path the
        # plan parses is parsed once and is a tracked .py file.
        self.assertEqual(len(parsed), len(set(parsed)), sorted(p for p in set(parsed) if parsed.count(p) > 1))  # no file twice
        tracked_py = {p for p in git(REPO, "ls-files", "-z").split("\0") if p.endswith(".py")}
        self.assertEqual(set(parsed) - tracked_py, set())
        lines = [ln for ln in out.getvalue().splitlines() if ln.startswith("  %s " % chosen)]
        self.assertEqual(len(lines), counts[chosen], out.getvalue()[:2000])  # every row of the table was planned


# ---- Task CI30.4b part 2: a part stops at its budget ---------------------------------------------------------------------
class StepClock:
    """The clock seam of the budget tests. Reading 0 is the one at the entry of ``main`` (the start of the budget); reading k is
    the k-th after it, and the runner reads the clock once before each test run, a baseline or an id's, until one cannot start.
    ``at`` is {k: seconds}; every other reading is ``base``. ``readings`` counts the calls."""

    def __init__(self, at=None, base=0):
        self.at, self.base, self.readings = dict(at or {}), base, 0

    def __call__(self):
        k = self.readings
        self.readings += 1
        return self.at.get(k, self.base)


class CallableClock:
    """A clock that is an instance with __call__ and no function."""

    def __call__(self):
        return 0.0


class BudgetTest(Fx):
    """Rows 1, 3, 4 and 7 of Task CI30.4b part 2 (the table is test-ci-redesign-plan.md's ci30-plan :193-204 and the brief's
    row-to-test list); ``SIMPLE`` has two ids with two baselines (test_a, test_b), so a part makes four runs when none is cut."""
    PASS_ALL = staticmethod(lambda py, mods, mutated: PASS)
    HANG_MUTATED = staticmethod(lambda py, mods, mutated: HANG if mutated else PASS)

    def go_budget(self, policy, budget=None, clock=None, extra=(), env=None):
        """One ``run`` of the part on a Fake with ``policy``: (code, out, err, fake)."""
        fake = Fake(self.root, policy)
        argv = self.argv(extra=(["--budget", str(budget)] if budget is not None else []) + list(extra))
        code, out, err = self.call(argv, execute=fake, clock=clock or StepClock(), env=env)
        return code, out, err, fake

    def test_budget_option(self):  # rows 1.1-1.10
        self.repo()
        refusal = "ci_mutants: refused: --budget needs a whole number from 60 to 1680 (ASCII digits, no sign, no leading zero), got "
        for label, text in (("1.1", "59"), ("1.4", "1681"), ("1.5", "01"), ("1.6 K1", "9" * 4300), ("1.7 K1", "9" * 4301),
                            ("1.8", "١٢٠"), ("zero", "0"), ("minus", "-60"), ("plus", "+60"), ("space", " 60"),
                            ("trailing space", "60 "), ("newline", "60\n"), ("exponent", "6e1"), ("float", "60.0"), ("empty", ""),
                            ("a seven-digit number", "1000000")):
            with self.subTest(label):
                code, out, err, fake = self.go_budget(self.PASS_ALL, budget=text)
                self.assertEqual((code, out), (2, ""), err)
                self.assertTrue(err.startswith(refusal), err)
                self.assertEqual(err.count("\n"), 1, err)
                self.assertEqual(fake.calls, [], label)  # refused before anything runs
                self.assertEqual(self.status(), "", label)
        # 1.2 and 1.3: accepted, and the value is the budget (the timeout of every run is the budget left, or --timeout when less)
        for label, text, spent, want in (("1.2", "60", 0, 60), ("1.3", "1680", 1000, 680)):
            with self.subTest(label):
                code, out, err, fake = self.go_budget(self.PASS_ALL, budget=text, clock=StepClock({0: 0}, base=spent))
                self.assertEqual((code, err), (0, ""), out)
                self.assertEqual(verdicts(out), {"i1": "SURVIVED", "i2": "SURVIVED"}, out)
                self.assertEqual({c[3] for c in fake.calls}, {want})
        # 1.9: no --budget: PART_BUDGET, 1500: a clock at 1499 s still starts the runs (1 s left), at 1500 s none starts
        self.assertEqual(ci_mutants.PART_BUDGET, 1500)
        code, out, err, fake = self.go_budget(self.PASS_ALL, clock=StepClock({0: 0}, base=1499))
        self.assertEqual((code, err), (0, ""), out)
        self.assertEqual(verdicts(out), {"i1": "SURVIVED", "i2": "SURVIVED"}, out)
        self.assertEqual({c[3] for c in fake.calls}, {1})
        code, out, err, fake = self.go_budget(self.PASS_ALL, clock=StepClock({0: 0}, base=1500))
        self.assertEqual((code, err), (0, ""), out)
        self.assertEqual(verdicts(out), {"i1": "NOT_RUN", "i2": "NOT_RUN"}, out)
        self.assertEqual(fake.calls, [])
        # 1.10: --budget is an option of run only: plan and summary refuse it as any option that is not theirs
        self.assertEqual([c for c in ci_mutants.OPTIONS if "--budget" in ci_mutants.OPTIONS[c]], ["run"])
        self.assertIn("[--budget SECONDS]", ci_mutants.USAGE)
        for cmd in ("plan", "summary"):
            with self.subTest(cmd):
                code, out, err = self.call(self.argv(cmd, extra=["--budget", "120"]))
                self.assertEqual((code, out), (2, ""), err)
                self.assertTrue(err.startswith("ci_mutants: refused: unknown argument '--budget'; "), err)
        code, out, err, fake = self.go_budget(self.PASS_ALL, budget=100, extra=["--budget", "100"])  # given twice
        self.assertEqual((code, out), (2, ""), err)
        self.assertTrue(err.startswith("ci_mutants: refused: --budget given twice; "), err)
        self.assertEqual(fake.calls, [])

    def test_budget_caps_run_timeout(self):  # rows 3.1-3.5 (and the boundaries around them)
        self.repo()
        for label, budget, spent, extra, want in (
                ("3.1 remaining 100, --timeout 900", 100, 0, (), 100), ("3.2 remaining 1000, --timeout 900", 1680, 680, (), 900),
                ("3.3 remaining 900, --timeout 900", 1500, 600, (), 900), ("remaining 1 starts a run", 100, 99, (), 1),
                ("remaining 100, --timeout 7", 100, 0, ("--timeout", "7"), 7)):
            with self.subTest(label):
                code, out, err, fake = self.go_budget(self.PASS_ALL, budget=budget, clock=StepClock({0: 0}, base=spent), extra=extra)
                self.assertEqual((code, err), (0, ""), out)
                self.assertEqual(verdicts(out), {"i1": "SURVIVED", "i2": "SURVIVED"}, out)
                self.assertEqual(len(fake.calls), 8)  # two baselines and two ids, each on both interpreters
                self.assertEqual({c[3] for c in fake.calls}, {want}, label)  # the timeout of every run
        # 3.4: the run whose timeout is the budget left times out: NOT_RUN, not TIMEOUT, and the part ends there
        path = os.path.join(self.tmp, "github_output")
        code, out, err, fake = self.go_budget(self.HANG_MUTATED, budget=100, env={"GITHUB_OUTPUT": path})
        self.assertEqual((code, err), (0, ""), out)
        self.assertEqual(verdicts(out), {"i1": "NOT_RUN", "i2": "NOT_RUN"}, out)
        self.assertEqual([ln for ln in out.splitlines() if LINE.match(ln)], ["i1: NOT_RUN | budget", "i2: NOT_RUN | budget"])
        self.assertEqual(len(fake.calls), 6)  # four baseline runs and i1's pair: i2 never starts
        self.assertEqual({c[3] for c in fake.calls}, {100})
        self.assertEqual(self.status(), "")
        with open(path, encoding="utf-8") as fh:  # the lines on the wire carry them, and the summary fails on them
            text = fh.read()
        m = re.fullmatch(r"lines_1=(zlib1:[A-Za-z0-9+/]*={0,2})\n", text)
        self.assertIsNotNone(m, text)
        self.assertEqual(unwire(m.group(1)), ["i1: NOT_RUN | budget", "i2: NOT_RUN | budget"])
        env = {"MUTANT_PLAN_RESULT": "success", "MUTANT_RESULT": "success", "MUTANT_LINES_1": m.group(1)}
        code, out2, err2 = self.call(self.argv("summary"), env=env)
        self.assertEqual(code, 1, out2)
        self.assertIn("FAIL job 1: 2 NOT_RUN ids: i1, i2", out2.splitlines())
        # the boundary: a run whose timeout is the budget left, that is exactly --timeout, is cut by the budget too
        code, out, err, fake = self.go_budget(self.HANG_MUTATED, budget=1500, clock=StepClock({0: 0}, base=600))
        self.assertEqual(verdicts(out), {"i1": "NOT_RUN", "i2": "NOT_RUN"}, out)
        self.assertEqual({c[3] for c in fake.calls}, {900})
        # one interpreter timing out is enough
        code, out, err, fake = self.go_budget(lambda py, mods, mutated: HANG if mutated and py == PY313 else PASS, budget=100)
        self.assertEqual(verdicts(out), {"i1": "NOT_RUN", "i2": "NOT_RUN"}, out)
        # 3.5: a run whose timeout is --timeout, the budget left being more, that times out is a TIMEOUT as today
        for label, budget, spent, extra, want in (("3.5 remaining 901, --timeout 900", 1500, 599, (), 900),
                                                  ("remaining 100, --timeout 50", 100, 0, ("--timeout", "50"), 50)):
            with self.subTest(label):
                code, out, err, fake = self.go_budget(self.HANG_MUTATED, budget=budget, clock=StepClock({0: 0}, base=spent), extra=extra)
                self.assertEqual((code, err), (0, ""), out)
                self.assertEqual(verdicts(out), {"i1": "TIMEOUT", "i2": "TIMEOUT"}, out)  # i2 still runs: the budget is not spent
                self.assertEqual({c[3] for c in fake.calls}, {want}, label)
                self.assertEqual(len(fake.calls), 8)

    def test_budget_cut_restores_file(self):  # rows 4.1 and 4.2: a mkdtemp sandbox repository (every Fx test has one)
        rel, body = "src/raw.py", b"k = 1\r\nraw = \xff\xfe\r\n"
        rows = {"i1": (rel, "k = 1", "k = 2"), "i2": (rel, "raw = ", "RAW = ")}
        self.repo({TABLE: table(rows, {"i1": ("tests.test_a",), "i2": ("tests.test_a",)})}, base_extra={rel: body})
        before = hashlib.sha256(self.read(rel)).hexdigest()
        seen = []

        def cut_mutated(py, mods, mutated):  # 4.1: the mutated run times out with the budget left as its timeout
            seen.append(self.read(rel))
            return HANG if mutated else PASS
        fake = Fake(self.root, cut_mutated, watch=[rel])
        code, out, err = self.call(self.argv(extra=["--budget", "100"]), execute=fake, clock=StepClock())
        self.assertEqual((code, err), (0, ""), out)
        self.assertEqual(verdicts(out), {"i1": "NOT_RUN", "i2": "NOT_RUN"}, out)
        self.assertIn(b"k = 2\r\nraw = \xff\xfe\r\n", seen)  # the file really was mutated while the cut run ran
        self.assertEqual(len(fake.mutated_calls()), 2)
        self.assertEqual(self.read(rel), body)  # back, byte for byte
        self.assertEqual(hashlib.sha256(self.read(rel)).hexdigest(), before)
        self.assertEqual(self.status(), "")
        # 4.2: a cut baseline: no file was mutated, nothing to restore, the tree is clean and every id is NOT_RUN
        fake = Fake(self.root, lambda py, mods, mutated: PASS if mutated else HANG, watch=[rel])
        code, out, err = self.call(self.argv(extra=["--budget", "100"]), execute=fake, clock=StepClock())
        self.assertEqual((code, err), (0, ""), out)
        self.assertEqual(verdicts(out), {"i1": "NOT_RUN", "i2": "NOT_RUN"}, out)
        self.assertEqual(fake.mutated_calls(), [])
        self.assertEqual(len(fake.calls), 2)  # the one baseline, on both interpreters
        self.assertEqual(self.read(rel), body)
        self.assertEqual(self.status(), "")
        # a run the budget does not let start never writes the mutation
        fake = Fake(self.root, lambda py, mods, mutated: PASS, watch=[rel])
        code, out, err = self.call(self.argv(extra=["--budget", "100"]), execute=fake, clock=StepClock({2: 100}))
        self.assertEqual(verdicts(out), {"i1": "NOT_RUN", "i2": "NOT_RUN"}, out)  # reading 1: the baseline, 2: i1's run
        self.assertEqual((len(fake.calls), fake.mutated_calls()), (2, []))
        self.assertEqual(self.read(rel), body)
        self.assertEqual(self.status(), "")

    def test_budget_pc1_rows(self):  # row 7.1 (K3): what execute raises that is no Exception: today's behaviour, no catch-all
        # Today (Q-REC32-1 (a), plan :430 "propagates out of main() as today"): _run_pair catches Exception only, so the thread
        # of the run ends on the exception (threading.excepthook gets it) and leaves no Result: _run_pair hands on [None, None].
        # Baseline path: ``bad = [r for r in results if not r.passed]`` (outside baseline's try) raises an AttributeError that
        # nothing of _run_rows or main() catches: it escapes main() (a traceback, exit 1 of the interpreter), no line, no output.
        # Mutated path: _verdict raises the same kind of AttributeError in _one_row, which the one ``except Exception`` of _run_rows
        # around _one_row turns into the ERROR line of the id (exit 1); _mutated_run's ``finally`` has put the file back.
        # (The budget left, 1500 s, is more than --timeout, 900 s: ``run`` itself does not read ``timed_out`` of a Result here.)
        # Budget left at or below --timeout (F-20261215-89mt, owner Q-REC32-1 (a) "as today": no production change, pinned as it
        # is): ``run`` reads ``timed_out`` of the two Results right after ``_run_pair`` (``remaining <= timeout and any(r.timed_out
        # ...)``), so the AttributeError is raised inside ``run``, before ``_verdict`` could. Baseline path: ``baseline()``'s one
        # ``except Exception`` around ``run`` keeps it as the reason the unit failed, and each id gets its own line ``iK: ERROR |
        # baseline failed: <its KILL module>: AttributeError: ...``; nothing is mutated, the part goes on to the end (exit 1).
        # Mutated path: ``_mutated_run``'s ``except Exception`` (the mutation was written, its ``finally`` puts the file back)
        # gives the line ``iK: ERROR | AttributeError: ...``, the same text as the ``_run_rows`` handler gives above (exit 1).
        # (--budget 900 is the boundary: remaining equals --timeout, and ``<=`` holds.)
        self.repo()
        group = getattr(builtins, "Base" + "Exception" + "Group", None)  # absent on 3.9
        for label, make in (("a BaseException that is no group", lambda: SeamStop("seam")),
                            ("a thread that ends on SystemExit", lambda: SystemExit(3)),
                            ("the group type", lambda: group("seam", [SeamStop("inner")]))):
            with self.subTest(label):
                if group is None and label == "the group type":
                    self.skipTest("the group type of PC1 row K3 does not exist on this interpreter (new in Python 3.11)")
                for phase in ("baseline", "mutated"):
                    self.pc1_phase(label + ", " + phase, make(), phase)
                for budget in (100, ci_mutants.DEFAULT_TIMEOUT):  # the budget left is at or below --timeout
                    for phase in ("baseline", "mutated"):
                        self.pc1_phase("%s, %s, budget %d" % (label, phase, budget), make(), phase, budget)

    def pc1_phase(self, label, exc, phase, budget=None):
        """One run of the SIMPLE part whose ``execute`` raises ``exc`` in every unmutated run (phase ``baseline``) or in every
        mutated run (phase ``mutated``), on both interpreters. ``budget`` None: the default budget (1500 s, more than --timeout);
        else --budget of that many seconds (at or below --timeout, 900 s: the case of F-20261215-89mt)."""
        seen = []

        def policy(py, mods, mutated):
            if mutated == (phase == "mutated"):
                raise exc
            return PASS
        fake = Fake(self.root, policy)
        path = os.path.join(self.tmp, "github_output_%d" % next(COUNTER))
        argv = self.argv(extra=[] if budget is None else ["--budget", str(budget)])
        if phase == "baseline" and budget is None:
            out, err = io.StringIO(), io.StringIO()
            with mock.patch.object(threading, "excepthook", seen.append), contextlib.redirect_stdout(out), \
                    contextlib.redirect_stderr(err), mock.patch.object(ci_mutants, "IDS_PER_PART", self.ipp):
                with self.assertRaises(AttributeError) as caught:  # not exc: exc only ended its thread
                    ci_mutants.main(argv, root=self.root, execute=fake, env={"GITHUB_OUTPUT": path}, clock=StepClock())
            self.assertEqual(str(caught.exception), "'NoneType' object has no attribute 'passed'", label)
            self.assertEqual([m.group(0) for m in LINE.finditer(out.getvalue())], [], label)  # no result line at all
            self.assertEqual(err.getvalue(), "", label)
            self.assertFalse(os.path.exists(path), label)  # no ``lines_1`` output
            self.assertEqual(len(seen), 2, label)  # the first baseline's two runs; main() ended before the second tuple
            self.assertEqual(len(fake.calls), 2, label)
            self.assertEqual(fake.mutated_calls(), [], label)
        else:
            with mock.patch.object(threading, "excepthook", seen.append):
                code, out, err = self.call(argv, execute=fake, clock=StepClock(), env={"GITHUB_OUTPUT": path})
            error = "AttributeError: 'NoneType' object has no attribute 'timed_out'"
            if phase == "baseline":  # (a budget at or below --timeout only) each id has the line of the baseline of its KILL module
                want = ["i1: ERROR | baseline failed: tests.test_a: " + error, "i2: ERROR | baseline failed: tests.test_b: " + error]
                calls, mutated_calls = 4, 0  # the two baselines, each on both interpreters; no id ran, nothing was mutated
            else:
                want = ["i1: ERROR | " + error, "i2: ERROR | " + error]
                calls, mutated_calls = 8, 4  # two baselines and two ids, each on both interpreters
            self.assertEqual((code, err), (1, ""), (label, out))
            self.assertEqual([m.group(0) for m in LINE.finditer(out)], want, label)
            with open(path, encoding="utf-8") as fh:  # the part wrote its lines: the ERROR lines are what the summary reads
                m = re.fullmatch(r"lines_1=(zlib1:[A-Za-z0-9+/]*={0,2})\n", fh.read())
            self.assertIsNotNone(m, label)
            self.assertEqual(unwire(m.group(1)), want, label)
            self.assertEqual(len(seen), 4, label)  # four threads end on exc: two pairs of runs (the two baselines, or i1's and i2's)
            self.assertEqual(len(fake.calls), calls, label)
            self.assertEqual(len(fake.mutated_calls()), mutated_calls, label)
        self.assertEqual({a.exc_type for a in seen}, {type(exc)}, label)
        self.assertEqual(self.status(), "", label)
        self.assertEqual(self.read("src/a.py"), BASE_FILES["src/a.py"].encode(), label)
        self.assertEqual(self.read("src/b.py"), BASE_FILES["src/b.py"].encode(), label)


class BudgetPointsTest(WireFx):
    """Row 2: where the budget runs out. The product is point x number of ids x the id the point falls on (nothing is sampled:
    the whole product runs). The filter: a ``baseline`` point comes before every id, so it falls on id 1 only (every id is then
    NOT_RUN); ``id`` points are reached in the plain part (ids with no recorded tests, one baseline); ``fallback`` points need an
    id with recorded tests whose targeted run SURVIVED, so they are reached in the targeted part only, where each id has its own
    KILL tuple (a fallback baseline runs once per tuple). The runner reads the clock once before each run: the plain part's run k
    is reading k (1 the baseline, 1 + j the run of id j), the targeted part's id j has its recorded tests at 3j - 1, its
    fallback baseline at 3j and its whole-module run at 3j + 1. ``over`` is a reading past the budget, ``at`` a reading exactly at
    it (nothing left), ``during`` a run that times out when its timeout is the budget left."""
    BUDGET = 100
    IDS = ("g1", "g2", "g3", "g4")
    OLD_NEW = {"g1": ("a + b", "a - b"), "g2": ("VERSION = 1", "VERSION = 2"), "g3": ("return a", "return 0 + a"),
               "g4": ("def add", "def sum")}
    MARK = {"g1": b"a - b", "g2": b"VERSION = 2", "g3": b"return 0 + a", "g4": b"def sum"}  # what src/a.py holds when it is mutated
    MODULES = {"g1": ("tests.test_a",), "g2": ("tests.test_a", "tests.test_c"), "g3": ("tests.test_c", "tests.test_a"),
               "g4": ("tests.test_a", "tests.test_b")}  # four distinct KILL tuples
    FPS = {"g1": "5d6a52b8a1524f34", "g2": "02fb279a411be17b", "g3": "40acbcd113a94e7c", "g4": "e86c37c7e26878c2"}
    PLAIN_POINTS = ("baseline-over", "baseline-at", "baseline-during", "id-over", "id-at", "id-during")
    TARGETED_POINTS = ("fallback-over", "fallback-at", "fallback-during")
    KILLED = "%s: KILLED | 3.9 Ran 3 tests FAILED ; 3.13 Ran 3 tests FAILED ; tests=-"
    KILLED_FALLBACK = "%s: KILLED | modules (targeted SURVIVED) ; 3.9 Ran 3 tests FAILED ; 3.13 Ran 3 tests FAILED ; tests=-"
    NOT_RUN = "%s: NOT_RUN | budget"

    def build(self, scenario, n):
        rows = {i: ("src/a.py",) + self.OLD_NEW[i] for i in self.IDS[:n]}
        if scenario == "plain":
            self.repo({TABLE: table(rows, {i: ("tests.test_a",) for i in rows})})
        else:  # every id is STALE (src/a.py changed after the proofs) and has the recorded test TEST_A
            self.proofed({i: (self.FPS[i], (TEST_A,)) for i in rows}, change=A_CHANGE,
                         tables={TABLE: table(rows, {i: self.MODULES[i] for i in rows})})
        self.original = self.read("src/a.py")

    def test_budget_points(self):  # row 2, generated; every expected line is written from the rule, not from a run
        cells = 0
        for scenario, points in (("plain", self.PLAIN_POINTS), ("targeted", self.TARGETED_POINTS)):
            for n in (1, 2, 3, 4):
                self.build(scenario, n)
                for point in points:
                    for j in range(1, n + 1):
                        if point.startswith("baseline") and j != 1:
                            continue  # the filter: a baseline point falls before id 1
                        cells += 1
                        with self.subTest(scenario=scenario, point=point, n=n, j=j):
                            self.cell(scenario, point, n, j)
        self.assertEqual(cells, 4 * 3 + 10 * 3 + 10 * 3)  # 72: 12 baseline cells, 30 id cells, 30 fallback cells

    def cell(self, scenario, point, n, j):
        ids, targeted = self.IDS[:n], scenario == "targeted"
        kind = point.split("-")[1]
        index = 1 if point.startswith("baseline") else 1 + j if point.startswith("id") else 3 * j
        at = {index: {"over": self.BUDGET + 5, "at": self.BUDGET}[kind]} if kind in ("over", "at") else {}
        fallback_modules = self.MODULES[ids[j - 1]]

        def policy(py, mods, mutated):
            if not mutated:
                return HANG if point == "baseline-during" or (point == "fallback-during" and mods == fallback_modules) else PASS
            if point == "id-during" and self.MARK[ids[j - 1]] in self.read("src/a.py"):
                return HANG
            return PASS if mods == (TEST_A,) else FAIL  # the recorded test survives, the whole modules kill
        fake, clock = Fake(self.root, policy), StepClock(at)
        argv = self.argv(mode="push" if targeted else "full", extra=["--budget", str(self.BUDGET)])
        code, out, err = self.call(argv, execute=fake, clock=clock)
        done = self.KILLED_FALLBACK if targeted else self.KILLED
        want = [done % i for i in ids[:j - 1]] + [self.NOT_RUN % i for i in ids[j - 1:]]
        self.assertEqual([m.group(0) for m in LINE.finditer(out)], want, out)
        self.assertEqual((code, err), (0, ""), out)  # a NOT_RUN line is no ERROR: the summary fails on it, the run does not
        calls = {"baseline-over": 0, "baseline-at": 0, "baseline-during": 2, "id-over": 2 + 2 * (j - 1), "id-at": 2 + 2 * (j - 1),
                 "id-during": 2 + 2 * j, "fallback-over": 4 + 6 * (j - 1), "fallback-at": 4 + 6 * (j - 1),
                 "fallback-during": 6 + 6 * (j - 1)}[point]
        self.assertEqual(len(fake.calls), calls)  # nothing starts after the cut, and no run of the cut id mutates its file
        self.assertEqual({c[3] for c in fake.calls}, {self.BUDGET} if calls else set())  # the budget left, 100 s, is the timeout
        reads = 2 if point.startswith("baseline") else 2 + j if point.startswith("id") else 3 * j + 1
        self.assertEqual(clock.readings, reads)  # the entry of main, each run's start, and none once the budget is spent
        self.assertEqual(self.read("src/a.py"), self.original)
        self.assertEqual(self.status(), "")

    # ---- F-20261215-wypp (Q-REC32-2 (a)): after a cut, an id that needs no test run keeps its own line ----------------------
    ERROR_PATH = "%s: ERROR | path 'src/missing.py' is not a tracked regular file"
    ERROR_FAILED = "%s: ERROR | baseline failed: tests.test_a failed on 3.9 Ran 3 tests FAILED and 3.13 Ran 3 tests FAILED"
    ERROR_FAILED_G3 = ("%s: ERROR | baseline failed: tests.test_c tests.test_a failed on 3.9 Ran 3 tests FAILED and "
                       "3.13 Ran 3 tests FAILED")  # F-20261215-bpn6: the KILL tuple of g3 (MODULES) fails unmutated
    ERROR_DIRTY = "%s: ERROR | the tree is not clean (1 entries, first: ?? litter.txt) after the baseline"
    KILLED_TARGETED_FAILED = ("%s: KILLED | modules (targeted baseline failed) ; 3.9 Ran 3 tests FAILED ; "
                              "3.13 Ran 3 tests FAILED ; tests=-")
    # F-20261215-7wky: the two no-run verdicts of _one_row (its old text is not in the file exactly once; its path no longer opens)
    NOT_APPLIED_0 = "%s: NOT_APPLIED | 0 matches of old in src/a.py"
    NOT_APPLIED_2 = "%s: NOT_APPLIED | 2 or more matches of old in src/b.py"
    ERROR_UNSAFE = "%s: ERROR | path 'src/b.py' changed after the check (it has more than one hard link)"

    def test_budget_cut_keeps_errors(self):  # F-20261215-wypp, 7wky, xucz, bpn6: generated, the whole product, nothing sampled
        """The rule: once the budget has cut the part, an id that would have run is ``NOT_RUN | budget``; an id that needs no test
        run keeps its own line (its path is refused, or the baseline of its first run failed, or the tree is dirty: ERROR; its old
        text is not in its file exactly once: NOT_APPLIED; its file no longer opens as the checked regular file: ERROR; it has
        recorded tests and both their baseline and the baseline of its KILL modules failed before the cut: ERROR, from the cache); ids done
        before the cut keep their lines; ``run`` exits 1 when any line is an ERROR and 0 when there is none (NOT_RUN and
        NOT_APPLIED are no ERROR).
        The product is the problem of one id x its position (before or after the cut point in the order of the part) x where the
        cut falls (``baseline``: the second baseline of the part's up-front baselines is refused by the clock; ``id``: the mutated
        run of id g2 times out with the budget left as its timeout). Three ids, g1 g2 g3; the id with the problem (the probe) is g1
        before the cut point and g3 after it; g2 is the id the cut falls on in the ``id`` cuts. In the ``baseline`` cuts the three
        ids have three distinct first runs, ordered so that the probe's is the first to be baselined (test_a, then the others:
        the baselines run in sorted order, the first runs and the second is refused), so a failing baseline of the probe is
        buildable after the cut point as well. Problems: ``none`` (the probe would run), ``path`` (its path is no tracked file),
        ``fail`` (the baseline of its KILL modules fails, it has no recorded tests), ``fail_tests`` (its recorded test fails
        unmutated, so it falls back to its KILL modules and would run), ``fail_both`` (its recorded test fails unmutated and so
        does its KILL tuple: in the ``baseline`` cuts that tuple was never baselined (the cut falls before it), so the id would
        still have run: NOT_RUN; in the ``id`` cuts the KILL tuple is also the first run of the sibling id g3 (probe g1) or g1
        (probe g3), which has no recorded tests, so it was baselined up front and failed: the probe ends in the cached ERROR
        after the cut as before it, and so does the sibling), ``absent`` (its old text is not in its file: 0 matches),
        ``twice`` (its old text is in its file twice: 2 or more matches), ``unsafe`` (its file gets a second hard link after the
        path check, while the first baseline runs: the open refuses it), ``dirty`` (the tree is dirty after the up-front
        baselines: a baseline run writes litter.txt; that is a problem of the whole part, not of one id, so every id is an ERROR
        whatever its position). The one filter, the cells that cannot be built: ``dirty`` x ``id`` (the dirty tree ends every id
        before any id runs, so no id can be cut): 9 x 2 x 2 - 2 = 34 cells. The expected lines and exit codes below are written
        by hand from the rule."""
        K, N, P, F, D, T = (self.KILLED, self.NOT_RUN, self.ERROR_PATH, self.ERROR_FAILED, self.ERROR_DIRTY,
                            self.KILLED_TARGETED_FAILED)
        F3 = self.ERROR_FAILED_G3
        A, B, U = self.NOT_APPLIED_0, self.NOT_APPLIED_2, self.ERROR_UNSAFE
        want = {  # (problem, position, cut): ((line of g1, of g2, of g3), exit code of run)
            ("none", "before", "baseline"): ((N, N, N), 0), ("none", "after", "baseline"): ((N, N, N), 0),
            ("path", "before", "baseline"): ((P, N, N), 1), ("path", "after", "baseline"): ((N, N, P), 1),
            ("fail", "before", "baseline"): ((F, N, N), 1), ("fail", "after", "baseline"): ((N, N, F), 1),
            ("fail_tests", "before", "baseline"): ((N, N, N), 0), ("fail_tests", "after", "baseline"): ((N, N, N), 0),
            ("fail_both", "before", "baseline"): ((N, N, N), 0), ("fail_both", "after", "baseline"): ((N, N, N), 0),
            ("absent", "before", "baseline"): ((A, N, N), 0), ("absent", "after", "baseline"): ((N, N, A), 0),
            ("twice", "before", "baseline"): ((B, N, N), 0), ("twice", "after", "baseline"): ((N, N, B), 0),
            ("unsafe", "before", "baseline"): ((U, N, N), 1), ("unsafe", "after", "baseline"): ((N, N, U), 1),
            ("dirty", "before", "baseline"): ((D, D, D), 1), ("dirty", "after", "baseline"): ((D, D, D), 1),
            ("none", "before", "id"): ((K, N, N), 0), ("none", "after", "id"): ((K, N, N), 0),
            ("path", "before", "id"): ((P, N, N), 1), ("path", "after", "id"): ((K, N, P), 1),
            ("fail", "before", "id"): ((F, N, N), 1), ("fail", "after", "id"): ((K, N, F), 1),
            ("fail_tests", "before", "id"): ((T, N, N), 0), ("fail_tests", "after", "id"): ((K, N, N), 0),
            ("fail_both", "before", "id"): ((F, N, F), 1), ("fail_both", "after", "id"): ((F3, N, F3), 1),
            ("absent", "before", "id"): ((A, N, N), 0), ("absent", "after", "id"): ((K, N, A), 0),
            ("twice", "before", "id"): ((B, N, N), 0), ("twice", "after", "id"): ((K, N, B), 0),
            ("unsafe", "before", "id"): ((U, N, N), 1), ("unsafe", "after", "id"): ((K, N, U), 1),
        }
        seen = []
        for problem, position, cut in itertools.product(("none", "path", "fail", "fail_tests", "fail_both", "absent", "twice", "unsafe",
                                                         "dirty"),
                                                        ("before", "after"), ("baseline", "id")):
            if problem == "dirty" and cut == "id":
                continue  # the one filter, see the docstring
            seen.append((problem, position, cut))
            lines, code = want[(problem, position, cut)]
            with self.subTest(problem=problem, position=position, cut=cut):
                self.cut_cell(problem, position, cut, [t % i for t, i in zip(lines, ("g1", "g2", "g3"))], code)
        self.assertEqual(sorted(seen), sorted(want))
        self.assertEqual(len(seen), 34)

    def cut_cell(self, problem, position, cut, want, code):
        probe = "g1" if position == "before" else "g3"
        targeted = problem in ("fail_tests", "fail_both")
        rows = {i: ("src/a.py",) + self.OLD_NEW[i] for i in ("g1", "g2", "g3")}
        if problem == "path":
            rows[probe] = ("src/missing.py",) + self.OLD_NEW[probe]
        elif problem == "absent":
            rows[probe] = ("src/a.py", "NOT IN THE FILE", "x")  # 0 matches
        elif problem == "twice":
            rows[probe] = ("src/b.py", "o", "x")  # src/b.py is "X = 'one'\nY = 'two'\n": two o, so 2 or more matches
        elif problem == "unsafe":
            rows[probe] = ("src/b.py", "'two'", "'three'")  # (one match; the open of the file is what fails)
        if cut == "baseline":  # three distinct first runs: the probe's is baselined first, the second is refused by the clock
            kill = ({"g1": ("tests.test_a",), "g2": ("tests.test_b",), "g3": ("tests.test_c",)} if position == "before"
                    else {"g1": ("tests.test_b",), "g2": ("tests.test_c",), "g3": ("tests.test_a",)})
        else:  # one first run for every id but a ``fail`` probe, whose KILL modules fail unmutated
            kill = {i: ("tests.test_b",) for i in rows}
            if problem == "fail":
                kill[probe] = ("tests.test_a",)
        if targeted:
            kill[probe] = self.MODULES[probe]  # the fingerprint of FPS is that of the row with these modules
            if problem == "fail_both" and cut == "id":  # the sibling (no recorded tests) shares the tuple: baselined up front
                kill["g3" if position == "before" else "g1"] = self.MODULES[probe]
            self.proofed({probe: (self.FPS[probe], (TEST_A,))}, change=A_CHANGE, tables={TABLE: table(rows, kill)})
        else:
            self.repo({TABLE: table(rows, kill)})
        original = self.read("src/a.py")
        old_ns = 10 ** 18  # an old mtime: any write to a file changes it
        for rel in ("src/a.py", "src/b.py"):
            os.utime(os.path.join(self.root, rel), ns=(old_ns, old_ns))

        def policy(py, mods, mutated):
            if not mutated:
                if problem == "dirty":
                    self.put("litter.txt", "x")  # a baseline run leaves a file behind: the tree is dirty after the baselines
                if problem == "unsafe":  # the path check is past: the probe's file gets a second hard link (in .git: tree clean)
                    try:
                        os.link(os.path.join(self.root, "src/b.py"), os.path.join(self.root, ".git", "b-link"))
                    except FileExistsError:
                        pass  # the other interpreter's thread made it first (the two runs of a baseline are concurrent)
                if ((problem == "fail" and mods == ("tests.test_a",)) or (targeted and mods == (TEST_A,))
                        or (problem == "fail_both" and mods == self.MODULES[probe])):
                    return FAIL
                return PASS
            if self.MARK["g2"] in self.read("src/a.py"):  # the run of g2 times out: the budget left was its timeout
                return HANG
            return FAIL  # every other id is killed
        fake = Fake(self.root, policy)
        clock = StepClock({2: self.BUDGET + 5} if cut == "baseline" else {})  # reading 2: the second baseline is past the budget
        argv = self.argv(mode="push" if targeted else "full", extra=["--budget", str(self.BUDGET)])
        got_code, out, err = self.call(argv, execute=fake, clock=clock)
        self.assertEqual([m.group(0) for m in LINE.finditer(out)], want, out)
        self.assertEqual((got_code, err), (code, ""), out)
        if cut == "baseline":
            self.assertEqual(len(fake.calls), 2)  # the first baseline on both interpreters; nothing starts after the cut
            self.assertEqual(clock.readings, 3)  # the entry of main, the first baseline, the refused one
            for rel in ("src/a.py", "src/b.py"):  # no id ran: a cut id's file is read, never written (not even its own bytes back)
                self.assertEqual(os.stat(os.path.join(self.root, rel)).st_mtime_ns, old_ns, rel)
        self.assertEqual(self.read("src/a.py"), original)
        self.assertEqual(self.read("src/b.py"), BASE_FILES["src/b.py"].encode())  # no cell writes the probe's file either
        self.assertEqual(self.status().split(), ["??", "litter.txt"] if problem == "dirty" else [])

    def test_budget_cut_two_baselines(self):  # F-20261215-wypp and se4j: the up-front baselines of two distinct first runs
        self.repo()  # SIMPLE: i1 runs tests.test_a, i2 runs tests.test_b: two distinct first runs, baselined in that order
        argv = self.argv(extra=["--budget", str(self.BUDGET)])
        # the first fails and the second is refused by the clock: i1 keeps its ERROR line, i2 is NOT_RUN, exit 1
        fake = Fake(self.root, lambda py, mods, mutated: FAIL if mods == ("tests.test_a",) else PASS)
        clock = StepClock({2: self.BUDGET + 5})
        code, out, err = self.call(argv, execute=fake, clock=clock)
        self.assertEqual([m.group(0) for m in LINE.finditer(out)],
                         [self.ERROR_FAILED % "i1", self.NOT_RUN % "i2"], out)
        self.assertEqual((code, err), (1, ""), out)
        self.assertEqual(len(fake.calls), 2)  # the first baseline only
        self.assertEqual(clock.readings, 3)
        # the first is refused by the clock: every id is NOT_RUN and the second never starts (the part ends there), exit 0
        fake = Fake(self.root, lambda py, mods, mutated: PASS)
        clock = StepClock({1: self.BUDGET + 5})
        code, out, err = self.call(argv, execute=fake, clock=clock)
        self.assertEqual([m.group(0) for m in LINE.finditer(out)], [self.NOT_RUN % "i1", self.NOT_RUN % "i2"], out)
        self.assertEqual((code, err), (0, ""), out)
        self.assertEqual(fake.calls, [])  # no run of any kind: execute is not called again after the cut
        self.assertEqual(clock.readings, 2)  # the entry of main and the first baseline: the clock is not read again
        self.assertEqual(self.status(), "")

    def test_budget_cut_stopped_stays_error(self):  # F-20261215-wypp: the ``stopped`` case, read from _run_rows
        # An id that ends in a dirty tree stops the part: its own line is the ERROR of the tree (even when its run was the one
        # the budget cut, so its NOT_RUN is replaced) and every later id is ``ERROR | not run: ...``, never NOT_RUN: ``stopped``
        # comes before the cut in _run_rows. The verdict of the stopped case after a cut is ERROR, and run exits 1.
        self.build("plain", 3)

        def policy(py, mods, mutated):
            if not mutated:
                return PASS
            if self.MARK["g2"] in self.read("src/a.py"):
                self.put("litter.txt", "x")  # g2's run leaves a file behind and times out
                return HANG
            return FAIL
        fake, clock = Fake(self.root, policy), StepClock()
        code, out, err = self.call(self.argv(extra=["--budget", str(self.BUDGET)]), execute=fake, clock=clock)
        self.assertEqual([m.group(0) for m in LINE.finditer(out)],
                         [self.KILLED % "g1", "g2: ERROR | the tree is not clean (1 entries, first: ?? litter.txt) after this id",
                          "g3: ERROR | not run: the tree is not clean after g2"], out)
        self.assertEqual((code, err), (1, ""), out)
        self.assertEqual(self.read("src/a.py"), self.original)
        self.assertEqual(self.status().split(), ["??", "litter.txt"])


# the sha256 of the pull-request job's text on origin/main at 22b9cb2 (the job Task CI3 leaves unchanged)
# Task C-a.1 (edited on purpose): plus the one line `    timeout-minutes: 15` after runs-on (the text at 22b9cb2 hashes to
# 8cc5ff6b4ab4956c074304f2f823b894cf04a3ade424dffa991df6314dc62b56)
PULL_REQUEST_SHA256 = "19761ee4a5ce17454f20d2942d44f5ec7df2958882a80e0e460919468ca31c15"


if __name__ == "__main__":
    unittest.main()
