"""Tests of CImut T1 (tests/ci_proofs.py; the input-domain table of the plan stream-ci-CImut-plan.md, rows 0a-25).

Every test calls the production path: the public function of ``tests.ci_proofs`` or its ``main`` (and ``python -m
tests.ci_proofs`` for the refused arguments) on a fixture built under a temporary directory; git fixtures come from
``tests.helpers``. Expected values are written by hand from the brief: the fingerprints are the sha256 of the literal JSON
text (computed once, pasted), the proof files are byte-exact literals, the path matrices are the full product of their
dimensions (a filter names every member that cannot be built)."""
import collections
import contextlib
import errno
import io
import itertools
import os
import re
import stat
import subprocess
import sys
import unittest
from unittest import mock

from tests import ci_proofs as cp
from tests.helpers import INT_LIMITS, GitIsolatedTestCase, commit_all, git, int_limit, make_repo, within
from tests.test_ci_mutants import repo_text

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PY39, PY313 = "/usr/bin/python3", "/opt/homebrew/bin/python3.13"
INTERPRETERS = sorted({sys.executable} | {p for p in (PY39, PY313) if os.access(p, os.X_OK)})
U = "\U0001FAE8"  # unassigned in Unicode 13.0 (Python 3.9), a symbol in 15.0 (Python 3.13)
A40, B64, FP = "a" * 40, "b" * 64, "0123456789abcdef"
TABLE = ".strict-delivery/mutants/T9.py"
TABLE8 = ".strict-delivery/mutants/T8.py"
PDIR = ".strict-delivery/mutant-proofs"
PROOF = PDIR + "/T9.py"
M = {"i1": ("src/a.py", "a + b", "a - b"), "i2": ("src/b.py", "X = 1", "X = 2")}
KILL = {"i1": ("tests.test_a",), "i2": ("tests.test_a", "tests.test_b")}
M8 = {"j1": ("src/c.py", "X = 1", "X = 2")}
KILL8 = {"j1": ("tests.test_b",)}
FP1, FP2, FPJ = "5d6a52b8a1524f34", "6d8037f050bf1651", "30fe9b9817d570e2"  # sha256 of the JSON text of the row, first 16 hex
T1, T2 = "tests.test_a.C.test_x", "tests.test_b.D.test_y"
HEADER = "# Proofs of .strict-delivery/mutants/T9.py: written by python -m tests.ci_proofs record; do not edit by hand.\n"
SEP = "=" * 70
DASH = "-" * 70
ID_RULE = "[A-Za-z0-9][A-Za-z0-9._-]{0,63}"


class S(str):
    pass


class T(tuple):
    pass


class L(list):
    pass


class D(dict):
    pass


def table_text(m, kill):
    return "M = %r\nKILL = %r\n" % (m, kill)


def proof_text(entries):
    return "PROOF = {\n" + "".join("    %r: %r,\n" % kv for kv in entries.items()) + "}\n"


TEST_A = "import unittest\nfrom src.a import add\nfrom tests import helper\n\n\nclass C(unittest.TestCase):\n" \
         "    def test_x(self):\n        self.assertEqual(add(1, 2), 3)\n"
BASE = {
    ".gitignore": "__pycache__/\n", "docs/note.txt": "n\n", "src/__init__.py": "",
    "src/a.py": "from src import b\n\n\ndef add(x, y):\n    return x + y\n", "src/b.py": "from src import c\n",
    "src/c.py": "X = 1\n", "src/lonely.py": "Z = 1\n", "tests/__init__.py": "", "tests/test_a.py": TEST_A,
    "tests/test_b.py": "import unittest\n", "tests/helper.py": "from tests import deep\n", "tests/deep.py": "D = 1\n",
    "tests/other_helper.py": "O = 1\n", "tests/fixtures/data.txt": "d\n", "tests/ci_mutants.py": "# runner\n",
    "tests/ci_proofs.py": "# proofs\n", TABLE: table_text(M, KILL), TABLE8: table_text(M8, KILL8),
    "forms/std.py": "import os\nimport json.decoder\nfrom os import path\nimport importlib\nimport unittest.mock\n",
}
# The import forms of row 18: (name, path of the target, its source, the file whose change must make the id STALE); {p} is
# the form's own package directory, so one head commit changes every form's file and each form sees only its own.
FORMS = [
    ("import a.b", "forms/{p}_t.py", "import {p}.m\n", "{p}/m.py"),
    ("from a import b (a module)", "forms/{p}_t.py", "from {p} import m\n", "{p}/m.py"),
    ("from a import b (a name)", "forms/{p}_t.py", "from {p} import name\n", "{p}/__init__.py"),
    ("from a.b import c", "forms/{p}_t.py", "from {p}.m import f\n", "{p}/m.py"),
    ("import inside a function", "forms/{p}_t.py", "def f():\n    import {p}.m\n", "{p}/m.py"),
    ("from . import b", "{p}/t.py", "from . import m\n", "{p}/m.py"),
    ("from .b import c", "{p}/t.py", "from .m import f\n", "{p}/m.py"),
    ("from .. import b", "{p}/sub/t.py", "from .. import m\n", "{p}/m.py"),
    ("from ..b import c", "{p}/sub/t.py", "from ..m import f\n", "{p}/m.py"),
    ("importlib.import_module", "forms/{p}_t.py", "import importlib\nimportlib.import_module('{p}.m')\n", "{p}/m.py"),
    ("import_module", "forms/{p}_t.py", "from importlib import import_module\nimport_module('{p}.m')\n", "{p}/m.py"),
    ("__import__", "forms/{p}_t.py", "__import__('{p}.m')\n", "{p}/m.py"),
]
for _i, _form in enumerate(FORMS):
    _p = "pkg%d" % _i
    BASE.update({_p + "/__init__.py": "name = 1\n", _p + "/m.py": "def f():\n    pass\n", _p + "/other.py": "o = 1\n",
                 _p + "/sub/__init__.py": "", _form[1].format(p=_p): _form[2].format(p=_p)})


class Base(GitIsolatedTestCase):
    """Fixture repositories under the test's sandbox: ``build`` makes one at BASE (plus ``files``) and commits."""
    count = 0

    def new_root(self):
        Base.count += 1
        path = os.path.join(self.tmp, "w%d" % Base.count)
        os.mkdir(path)
        return make_repo(path)

    def put(self, rel, data, root=None):
        path = os.path.join(root or self.root, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as fh:
            fh.write(data if isinstance(data, bytes) else data.encode("utf-8"))

    def build(self, files=None):
        self.root = self.new_root()
        for rel, text in dict(BASE, **(files or {})).items():
            self.put(rel, text)
        self.base = commit_all(self.root, "base")
        return self.root

    def plain(self):
        """An empty directory that is no repository: a root for the readers that never run git."""
        self.root = self.new_root_plain()
        return self.root

    def new_root_plain(self):
        Base.count += 1
        path = os.path.join(self.tmp, "p%d" % Base.count)
        os.mkdir(path)
        return path

    def status(self):
        return git(self.root, "status", "--porcelain", "--untracked-files=all")

    def main(self, argv, root=None):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = cp.main(argv, root=self.root if root is None else root)
        return code, out.getvalue(), err.getvalue()


# ---- the module itself: rows 0c, constants, exact types -----------------------------------------------------------------
class SourceTest(unittest.TestCase):
    def source(self):
        return repo_text("tests/ci_proofs.py")  # F-20261215-f9pa: a link or a special file there fails the test, named

    def test_no_exception_group_syntax_or_names(self):  # row 0c: BaseExceptionGroup is absent on Python 3.9
        text = self.source()
        self.assertIsNone(re.search(r"except\s*\*", text))
        self.assertIsNone(re.search(r"ExceptionGroup", text))

    def test_constants(self):
        self.assertEqual((cp.PROOF_DIR, cp.TABLE_DIR, cp.MAX_TESTS), (PDIR, ".strict-delivery/mutants", 8))

    def test_docstring_names_the_grammar_and_the_exit_codes(self):
        doc = cp.__doc__
        for needle in ("python -m tests.ci_proofs record --head SHA --log FILE", "PROOF = {", "Exit 0", "Exit 1", "Exit 2",
                       ".strict-delivery/mutant-proofs", "every tracked ``.py`` file", "``getattr`` holding it", "``pkg/``",
                       "is no ``.py`` file", "a deleted line only means no proof", "``git rev-parse HEAD`` is the head",
                       "the tree is clean", "[A-Za-z0-9][A-Za-z0-9._-]{0,63}", "renamed over the target", "``PlanCache``",
                       "never written to disk"):
            self.assertIn(needle, doc)

    def test_ci_mutants_is_not_imported(self):  # ci_mutants imports ci_proofs, never the other way round
        self.assertIsNone(re.search(r"^\s*(import|from)\s+.*ci_mutants", self.source(), re.M))


# ---- row 12: fingerprint -------------------------------------------------------------------------------------------------
class FingerprintTest(unittest.TestCase):
    def test_hand_computed_values(self):  # sha256 of the literal JSON text, first 16 hex
        cases = [(("src/a.py", "a + b", "a - b", ("tests.test_a", "tests.test_b")), "973763768967f497"),
                 (("src/a.py", "x", "y", ()), "8e78b9970e7b5be1"),
                 (("src/é.py", U + " old", "café " + U, ("tests.test_a",)), "2a7961765fc44d6f")]
        for args, want in cases:
            with self.subTest(args):
                self.assertEqual(cp.fingerprint(*args), want)

    def test_every_operand_matters(self):
        base = ("p", "o", "n", ("m",))
        seen = {cp.fingerprint(*base)}
        for i, other in enumerate(("q", "q", "q", ("q",))):
            args = list(base)
            args[i] = other
            seen.add(cp.fingerprint(*args))
        seen.add(cp.fingerprint("p", "o", "n", ("m", "k")))
        self.assertEqual(len(seen), 6)

    def test_exact_types(self):
        for i, bad in itertools.product(range(4), ("subclass", "bytes", None)):
            args = ["p", "o", "n", ("m",)]
            args[i] = ((S("x") if i < 3 else T(("m",))) if bad == "subclass" else b"x" if bad == "bytes" else None)
            with self.subTest((i, bad)):
                self.assertRaises(cp._Refused, cp.fingerprint, *args)
        self.assertRaises(cp._Refused, cp.fingerprint, "p", "o", "n", ["m"])
        self.assertRaises(cp._Refused, cp.fingerprint, "p", "o", "n", (S("m"),))
        self.assertRaises(cp._Refused, cp.fingerprint, "p", "o", "n", (1,))
        self.assertTrue(issubclass(cp._Refused, ValueError))


# ---- rows 13, 14: killing_tests -----------------------------------------------------------------------------------------
def report(*heads, tail=""):
    """The failure sections of one unittest run: a separator line, the header, a dashed line and some traceback each."""
    body = "".join("%s\n%s\n%s\nTraceback (most recent call last):\n  boom\n\n" % (SEP, h, "-" * 70) for h in heads)
    return "FE.\n" + body + "-" * 70 + "\nRan 3 tests in 0.1s\n\nFAILED (failures=1)\n" + tail


FX_MODULE = (
    "import unittest\n\n\nclass C(unittest.TestCase):\n    def test_f(self):\n        \"\"\"A docstring line.\"\"\"\n"
    "        self.assertEqual(1, 2)\n\n    def test_e(self):\n        raise RuntimeError('x')\n\n    def test_s(self):\n"
    "        for i in range(2):\n            with self.subTest(i=i):\n                self.assertEqual(i, 5)\n"
    "        with self.subTest('msg'):\n            self.fail('m')\n        with self.subTest('msg', k=1):\n"
    "            self.fail('m')\n\n    def test_ok(self):\n        pass\n")
FS_MODULE = ("import unittest\n\n\nclass Z(unittest.TestCase):\n    def test_real(self):\n"
             "        print('=' * 70)\n        print('FAIL: test_fake (tests.test_fs.Z)')\n        self.fail('x')\n\n"
             "    def test_fake_two(self):\n        print('=' * 70)\n        print('ERROR: test_other (tests.test_fs.Z.test_other)')\n"
             "        print('x')\n")
FZ_MODULE = ("import unittest\n\n\nclass C(unittest.TestCase):\n    @classmethod\n    def setUpClass(cls):\n"
             "        raise RuntimeError('boom')\n\n    def test_d(self):\n        pass\n\n\nclass E(unittest.TestCase):\n"
             "    def test_f(self):\n        self.fail('x')\n")


class KillingTestsTest(Base):
    def test_both_header_shapes_ids_sorted_and_unique(self):  # row 13
        for shape, text in (("3.9", report("FAIL: test_m (tests.test_x.C)", "ERROR: test_a (tests.test_x.B)")),
                            ("3.11", report("FAIL: test_m (tests.test_x.C.test_m)", "ERROR: test_a (tests.test_x.B.test_a)"))):
            with self.subTest(shape):
                self.assertEqual(cp.killing_tests(text), ("tests.test_x.B.test_a", "tests.test_x.C.test_m"))

    def test_subtest_suffixes_and_docstring_lines(self):  # row 13
        heads = ["FAIL: test_m (tests.test_x.C) (k=1)", "FAIL: test_m (tests.test_x.C) [msg]", "FAIL: test_m (tests.test_x.C) [msg] (k=1)",
                 "FAIL: test_m (tests.test_x.C.test_m) (i=0)", "FAIL: test_m (tests.test_x.C.test_m) [a (b)] (i=1, j=2)",
                 "FAIL: test_m (tests.test_x.C)\nFirst line of the docstring."]
        self.assertEqual(cp.killing_tests(report(*heads)), ("tests.test_x.C.test_m",))

    def test_more_than_the_limit_are_all_returned(self):  # the cut to 8 is the caller's
        heads = ["FAIL: test_m%d (tests.test_x.C)" % i for i in range(10)]
        self.assertEqual(cp.killing_tests(report(*heads)), tuple(sorted("tests.test_x.C.test_m%d" % i for i in range(10))))

    def run_fixture(self, python, name, source, target, **extra):
        self.put("tests/__init__.py", "", self.fx)
        self.put("tests/" + name + ".py", source, self.fx)
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", **extra)
        p = subprocess.run([python, "-m", "unittest", target], cwd=self.fx, env=env, stdin=subprocess.DEVNULL,
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        return p.stdout.decode("utf-8", "replace")

    def test_real_runs_of_a_fixture_module_on_each_interpreter(self):  # row 13
        self.fx = self.new_root_plain()
        want = ("tests.test_fx.C.test_e", "tests.test_fx.C.test_f", "tests.test_fx.C.test_s")
        for python in INTERPRETERS:
            with self.subTest(python):
                out = self.run_fixture(python, "test_fx", FX_MODULE, "tests.test_fx")
                self.assertEqual(cp.killing_tests(out), want)
                version = subprocess.run([python, "--version"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT).stdout.decode("ascii").split()[1]
                new_shape = tuple(int(n) for n in version.split(".")[:2]) >= (3, 11)  # the header names the method twice from 3.11
                self.assertEqual("FAIL: test_f (tests.test_fx.C.test_f)" in out, new_shape, version)
                self.assertEqual("FAIL: test_f (tests.test_fx.C)" in out, not new_shape, version)

    def test_real_runs_with_a_set_up_class_error_or_an_import_error_are_unknown(self):  # row 14
        self.fx = self.new_root_plain()
        for python in INTERPRETERS:
            for name, source, target in (("test_fz", FZ_MODULE, "tests.test_fz"), ("test_fy", "", "tests.test_missing")):
                with self.subTest((python, name)):
                    out = self.run_fixture(python, name, source, target)
                    self.assertIn(SEP + "\nERROR: ", out)
                    self.assertIsNone(cp.killing_tests(out))

    def test_headers_the_grammar_cannot_place_are_unknown(self):  # row 14
        for head in ("ERROR: setUpClass (tests.test_x.C)", "ERROR: tearDownClass (tests.test_x.C)",
                     "ERROR: setUpModule (tests.test_x)", "ERROR: test_x (unittest.loader._FailedTest)",
                     "ERROR: tests.test_x (unittest.loader._FailedTest.tests.test_x)", "FAIL: tests.test_x.f",
                     "FAIL: test_m (tests.helpers.C.test_m)", "FAIL: test_m (tests.test_x.C.D.test_m)",
                     "FAIL: test_m (tests.test_x.C.other)", "FAIL: runTest (tests.test_x.C)", "FAIL: test_m (tests.test_x)",
                     "FAIL: test_m (tests.test_x.C.test_m.more)", "FAIL: test_m (tests.test_x.C) tail",
                     "FAIL: test_m (tests.test_x.C", "FAIL: ", "ERROR: test_m (tests.test_x." + U + ".test_m)",
                     "FAIL: test_" + U + " (tests.test_x.C)", "FAIL: test_m (tests.test_" + U + ".C)", "FAIL: test_m (tests.test_x.9C)"):
            with self.subTest(head):
                self.assertIsNone(cp.killing_tests(report(head)))
                self.assertIsNone(cp.killing_tests(report("FAIL: test_m (tests.test_x.C)", head)))

    def test_a_header_needs_the_dashed_line_after_it_too(self):  # row 14 (F-20261205-ftfx L1): a printed pair is no header
        want = ("tests.test_x.C.test_m",)
        ok = report("FAIL: test_m (tests.test_x.C)")
        spoof = SEP + "\nFAIL: test_fake (tests.test_x.Z)\n"
        for name, text in (("before", spoof + ok), ("before, after a progress line", spoof + "F\n" + ok), ("after", ok + spoof),
                           ("between two", report("FAIL: test_m (tests.test_x.C)") + spoof + ok)):
            with self.subTest(name):
                self.assertEqual(cp.killing_tests(text), want)
        self.assertIsNone(cp.killing_tests(spoof))
        self.assertIsNone(cp.killing_tests(DASH + "\nFAIL: test_fake (tests.test_x.Z)\n" + DASH + "\n"))  # dashes, no separator
        for tail in ("-" * 69, "-" * 71, " " + DASH, DASH + " ", DASH + "\r", "", "x", "=" * 70):  # not the line of exactly 70 dashes
            with self.subTest(tail):
                self.assertIsNone(cp.killing_tests("%s\nFAIL: test_fake (tests.test_x.Z)\n%s\n" % (SEP, tail)))
        # the docstring line sits between the header and the dashes: one line, no more
        self.assertEqual(cp.killing_tests("%s\nFAIL: test_m (tests.test_x.C)\nDoc line.\n%s\n" % (SEP, DASH)), want)
        self.assertIsNone(cp.killing_tests("%s\nFAIL: test_m (tests.test_x.C)\nDoc line.\nmore\n%s\n" % (SEP, DASH)))
        self.assertIsNone(cp.killing_tests("%s\nFAIL: test_m (tests.test_x.C)\nDoc line.\n\n%s\n" % (SEP, DASH)))

    def test_real_runs_of_a_test_that_prints_a_separator_and_a_header_name_the_real_failure_only(self):  # row 14 (L1), both interpreters
        self.fx = self.new_root_plain()
        for python in INTERPRETERS:
            for extra in ({}, {"PYTHONUNBUFFERED": "1"}):
                with self.subTest(python, extra=extra):
                    out = self.run_fixture(python, "test_fs", FS_MODULE, "tests.test_fs", **extra)
                    self.assertIn("FAIL: test_fake (tests.test_fs.Z)", out)  # the spoof is in the output
                    self.assertEqual(cp.killing_tests(out), ("tests.test_fs.Z.test_real",))

    def test_lines_not_directly_after_the_separator_are_ignored(self):  # row 14
        stray = "FAIL: test_s (tests.test_x.C)"
        ok = report("FAIL: test_m (tests.test_x.C)")
        self.assertEqual(cp.killing_tests(stray + "\n" + ok), ("tests.test_x.C.test_m",))
        self.assertEqual(cp.killing_tests(ok + stray + "\nERROR: " + "x" + "\n"), ("tests.test_x.C.test_m",))
        for sep in ("=" * 69, "=" * 71, " " + SEP, SEP + " ", "-" * 70, "=" * 70 + "\r"):
            with self.subTest(sep):
                self.assertIsNone(cp.killing_tests("%s\n%s\n" % (sep, stray)))
        self.assertIsNone(cp.killing_tests("%s\n\n%s\n" % (SEP, stray)))  # a blank line between

    def test_a_header_at_the_start_and_other_sections_after_a_separator(self):  # row 14
        want = ("tests.test_x.C.test_m",)
        self.assertEqual(cp.killing_tests(SEP + "\nFAIL: test_m (tests.test_x.C)\n" + DASH + "\n"), want)
        ok = report("FAIL: test_m (tests.test_x.C)")
        for extra in ("UNEXPECTED SUCCESS: test_u (tests.test_x.C)", "FAILED (failures=1)", "FAILURE: x", "FAIL:x", "ERROR:x", "SKIP: x",
                      "ERRORS: x"):
            with self.subTest(extra):
                self.assertEqual(cp.killing_tests(ok + SEP + "\n" + extra + "\n"), want)
                self.assertEqual(cp.killing_tests(ok + SEP + "\n" + extra + "\n" + DASH + "\n"), want)  # a dashed line after it is no header

    def test_no_header_is_unknown(self):  # row 14
        for text in ("", "OK\n", "Ran 1 test in 0.0s\n\nOK\n", SEP + "\n", SEP + "\nUNEXPECTED SUCCESS: test_u (tests.test_x.C)\n",
                     SEP + "\nSKIP: x\n"):
            with self.subTest(text):
                self.assertIsNone(cp.killing_tests(text))

    def test_exact_type(self):  # row 24
        for bad in (S(report("FAIL: test_m (tests.test_x.C)")), b"x", None, ["x"]):
            self.assertRaises(cp._Refused, cp.killing_tests, bad)


# ---- rows 1-10, 23 (reader), 24: load_proofs ---------------------------------------------------------------------------
GOOD = {"i1": (A40, FP, ()), "i2": (B64, FP, (T1, T2))}


class LoadProofsTest(Base):
    def setUp(self):
        super().setUp()
        self.plain()

    def load(self, text=None, kill=KILL, table=TABLE):
        if text is not None:
            self.put(PROOF, text)
        return cp.load_proofs(self.root, table, kill)

    def only_error(self, text, needle, where=""):
        proofs, errors = self.load(text)
        self.assertEqual(proofs, {}, text)
        self.assertEqual(len(errors), 1, errors)
        self.assertTrue(errors[0].startswith("ERROR proof %s%s: " % (PROOF, where)), errors)
        self.assertIn(needle, errors[0])
        return errors[0]

    def test_no_proof_file_is_no_proofs_and_no_error(self):  # row 1
        self.assertEqual(self.load(), ({}, []))

    def test_a_literal_assignment_with_comments_is_read(self):  # row 2
        text = "# header\n\nPROOF = {  # c\n    # inner\n    'i1': ('%s', '%s', ()),  # e\n    'i2': ('%s', '%s', ('%s', '%s')),\n}\n# end\n" \
               % (A40, FP, B64, FP, T1, T2)
        self.assertEqual(self.load(text), (GOOD, []))
        self.assertEqual(self.load(proof_text({})), ({}, []))

    def test_the_proof_file_is_found_by_the_name_of_the_table(self):
        self.put(PDIR + "/Other.py", proof_text({"j1": (A40, FP, ())}))
        self.assertEqual(cp.load_proofs(self.root, TABLE8, KILL8), ({}, []))
        self.put(PDIR + "/T8.py", proof_text({"j1": (A40, FP, ())}))
        self.assertEqual(cp.load_proofs(self.root, TABLE8, KILL8), ({"j1": (A40, FP, ())}, []))

    def test_files_that_are_no_literal_assignment_are_refused_whole(self):  # row 3
        deep = "PROOF = " + "[" * 3000 + "]" * 3000 + "\n"
        cases = [("a statement", "import os\nPROOF = {}\n", "only the literal assignment"),
                 ("a docstring", '"doc"\nPROOF = {}\n', "only the literal assignment"),
                 ("another name", "OTHER = {}\n", "only the literal assignment"),
                 ("an augmented assignment", "PROOF = {}\nPROOF += {}\n", "only the literal assignment"),
                 ("two targets", "PROOF = X = {}\n", "only the literal assignment"),
                 ("an attribute target", "PROOF.x = {}\n", "only the literal assignment"),
                 ("a subscript target", "PROOF[0] = {}\n", "only the literal assignment"),
                 ("a tuple target", "A, B = {}, {}\n", "only the literal assignment"),
                 ("a second assignment", "PROOF = {}\nPROOF = {}\n", "assigned twice"),
                 ("a call", "PROOF = dict()\n", "not a literal"),
                 ("a name", "PROOF = {'i1': X}\n", "not a literal"),
                 ("an expression", "PROOF = {'i1': 1 + 2}\n", "not a literal"),
                 ("a dict unpacking", "PROOF = {**X}\n", "not a literal"),
                 ("an unhashable key", "PROOF = {[1]: 2}\n", "not a literal"),
                 ("a duplicate key", "PROOF = {'i1': ('%s', '%s', ()), 'i1': ('%s', '%s', ())}\n" % (A40, FP, A40, FP), "duplicate key"),
                 ("a syntax error", "PROOF = {\n", "cannot be parsed"),
                 ("a NUL byte", "PROOF = {}\n\x00\n", "cannot be parsed"),
                 ("nesting too deep", deep, "cannot be parsed"),
                 ("more than 1 MiB", "PROOF = {}\n" + "#" * (1 << 20), "larger than"),
                 ("not UTF-8", b"PROOF = {}\n# \xff\n", "UTF-8"),
                 ("not a dict", "PROOF = []\n", "must be a dict"),
                 ("an empty file", "", "PROOF is missing"),
                 ("only comments", "# nothing\n", "PROOF is missing")]
        for name, text, needle in cases:
            with self.subTest(name):
                self.only_error(text, needle)

    def test_a_file_of_exactly_the_limit_is_read_and_one_byte_more_is_refused(self):  # row 3
        head = "PROOF = {}\n"
        self.assertEqual(self.load(head + "#" * ((1 << 20) - len(head))), ({}, []))
        self.only_error(head + "#" * ((1 << 20) - len(head) + 1), "larger than")

    def test_a_root_that_is_no_directory_is_an_error(self):  # row 23
        file_root = os.path.join(self.tmp, "afile")
        with open(file_root, "w", encoding="utf-8") as fh:
            fh.write("x\n")
        for root in (file_root, os.path.join(self.tmp, "absent")):
            with self.subTest(root):
                proofs, errors = cp.load_proofs(root, TABLE, KILL)
                self.assertEqual((proofs, len(errors)), ({}, 1))
                self.assertIn("cannot open", errors[0])

    def test_a_proof_file_with_two_hard_links_is_refused(self):  # row 23
        alias = os.path.join(self.tmp, "alias.py")
        with open(alias, "w", encoding="utf-8") as fh:
            fh.write(proof_text({"i1": (A40, FP, ())}))
        os.makedirs(os.path.join(self.root, PDIR))
        os.link(alias, os.path.join(self.root, PROOF))
        proofs, errors = cp.load_proofs(self.root, TABLE, KILL)
        self.assertEqual(proofs, {})
        self.assertEqual(len(errors), 1)
        self.assertIn("more than one hard link", errors[0])

    def test_an_integer_of_4301_digits_is_refused_on_every_interpreter(self):  # row 0a (the parser limit differs: 3.9 reads it)
        for limit in INT_LIMITS:
            with int_limit(limit):
                text = "PROOF = {'i1': %s}\n" % ("9" * 4301)
                proofs, errors = self.load(text)
                self.assertEqual(proofs, {})
                self.assertTrue(errors and all(e.startswith("ERROR proof %s" % PROOF) for e in errors), errors)

    def test_entries_that_are_not_an_exact_3_tuple_are_refused_per_id(self):  # row 4
        bad = {"two": (A40, FP), "four": (A40, FP, (), 1), "list": [A40, FP, ()], "dict": {}, "str": A40, "int": 7,
               "sha int": (1, FP, ()), "fp int": (A40, 1, ()), "tests list": (A40, FP, []), "tests str": (A40, FP, ""),
               "tests none": (A40, FP, None), "sha bytes": (b"a" * 40, FP, ())}
        for name, entry in bad.items():
            with self.subTest(name):
                proofs, errors = self.load(proof_text({"i1": entry, "i2": GOOD["i2"]}))
                self.assertEqual(proofs, {"i2": GOOD["i2"]})
                self.assertEqual(len(errors), 1)
                self.assertTrue(errors[0].startswith("ERROR proof %s id i1: " % PROOF), errors)
                self.assertIn("3-tuple", errors[0])

    def test_subclasses_of_str_and_tuple_are_refused(self):  # row 4 (a literal never yields one: the evaluator is replaced)
        real = cp.ast.literal_eval

        def fake(node):
            value = real(node)
            if type(value) is dict:
                return {k: T((S(v[0]), S(v[1]), T(S(t) for t in v[2])) if kind == "all" else v[:2] + (T(v[2]),) if kind == "tuple" else (S(v[0]),) + v[1:])
                        if kind != "entry" else T(v) for k, v in value.items()}
            return value
        for kind in ("all", "tuple", "entry", "sha"):
            with self.subTest(kind), mock.patch.object(cp.ast, "literal_eval", fake):
                proofs, errors = self.load(proof_text({"i1": GOOD["i1"], "i2": GOOD["i2"]}))
                self.assertEqual(proofs, {})
                self.assertEqual(len(errors), 2, errors)

    def test_sha_of_40_or_64_lowercase_hex_is_accepted(self):  # row 5
        for sha in ("a" * 40, "0123456789" * 4, "f" * 64, "9" * 64):
            self.assertEqual(self.load(proof_text({"i1": (sha, FP, ())})), ({"i1": (sha, FP, ())}, []))

    def test_other_shas_are_refused(self):  # rows 6, 0a, 0b
        shas = ["A" * 40, "a" * 39, "a" * 41, "a" * 63, "a" * 65, "g" * 40, "a" * 39 + "G", "", " " + "a" * 39, "a" * 40 + "\n",
                "1" * 4300, "1" * 4301, "a" * 39 + U, U * 40, "a" * 38 + "éa", "-" * 40]
        for limit in INT_LIMITS:
            for sha in shas:
                with self.subTest(limit=limit, sha=sha[:12]), int_limit(limit):
                    proofs, errors = self.load(proof_text({"i1": (sha, FP, ()), "i2": GOOD["i2"]}))
                    self.assertEqual((len(errors), "i1" in proofs), (1, False))
                    self.assertTrue(errors[0].startswith("ERROR proof %s id i1: " % PROOF) and "sha" in errors[0], errors)
                    self.assertTrue(errors[0].endswith(": sha must be 40 or 64 lowercase hex digits"), errors)

    def test_fingerprint_is_16_lowercase_hex(self):  # row 7
        self.assertEqual(self.load(proof_text({"i1": (A40, "ffffffffffffffff", ())}))[1], [])
        for fp in ("A" * 16, "a" * 15, "a" * 17, "g" * 16, "", "a" * 15 + U, U * 16, "1" * 4300, "1" * 4301):
            with self.subTest(fp[:20]):
                proofs, errors = self.load(proof_text({"i1": (A40, fp, ())}))
                self.assertEqual((proofs, len(errors)), ({}, 1))
                self.assertIn("fingerprint", errors[0])

    def test_tests_of_the_grammar_in_a_killing_module_are_accepted(self):  # row 8
        ids = ["tests.test_a.C.test_m%d" % i for i in range(8)]
        for n in range(9):
            with self.subTest(n):
                entry = (A40, FP, tuple(ids[:n]))
                self.assertEqual(self.load(proof_text({"i1": entry})), ({"i1": entry}, []))
        entry = (A40, FP, (T1, T2))  # i2 is killed by both modules
        self.assertEqual(self.load(proof_text({"i2": entry})), ({"i2": entry}, []))

    def test_other_tests_are_refused(self):  # row 9
        ids = ["tests.test_a.C.test_m%d" % i for i in range(9)]
        cases = {"nine": tuple(ids), "unsorted": (ids[1], ids[0]), "duplicate": (ids[0], ids[0]),
                 "module not in KILL": ("tests.test_z.C.test_x",), "module of another id": (T2,),
                 "two parts": ("tests.test_a",), "three parts": ("tests.test_a.C",),
                 "four parts, five": ("tests.test_a.C.test_x.y",), "not a tests module": ("test_a.C.test_x", "x.test_a.C.test_x"),
                 "non-ASCII": ("tests.test_a.C.test_" + U,), "non-ASCII module": ("tests.test_" + U + ".C.test_x",),
                 "latin": ("tests.test_a.C.tést",), "a non-str item": (T1, 5), "bytes": (b"tests.test_a.C.test_x",),
                 "empty": ("",), "a digit first": ("tests.test_a.C.1x",), "a space": ("tests.test_a.C.test x",),
                 "a newline": ("tests.test_a.C.test_x\n",), "not a tests module name": ("tests.helpers.C.test_x",)}
        for name, tests in cases.items():
            with self.subTest(name):
                proofs, errors = self.load(proof_text({"i1": (A40, FP, tests), "i2": GOOD["i2"]}))
                self.assertEqual(proofs, {"i2": GOOD["i2"]})
                self.assertEqual(len(errors), 1, errors)
                self.assertTrue(errors[0].startswith("ERROR proof %s id i1: " % PROOF) and "test" in errors[0], errors)
                needle = ("more than 8 items" if name == "nine" else "sorted and unique" if name in ("unsorted", "duplicate")
                          else "killing module" if name in ("module not in KILL", "module of another id")
                          else "must be strings" if name in ("a non-str item", "bytes") else "is not tests.test<x>.<Class>.<method>")
                self.assertIn(needle, errors[0])

    def test_an_id_not_in_the_table_is_a_stale_proof(self):  # row 10
        proofs, errors = self.load(proof_text({"i1": GOOD["i1"], "gone": GOOD["i1"], 5: GOOD["i1"]}))
        self.assertEqual(proofs, {"i1": GOOD["i1"]})
        tail = ": not in the table (a stale proof: delete its line from %s, or the whole file)" % PROOF
        self.assertEqual(sorted(errors), ["ERROR proof %s id 5%s" % (PROOF, tail), "ERROR proof %s id gone%s" % (PROOF, tail)])
        self.assertEqual(self.load(proof_text({"i1": GOOD["i1"]}), kill={"i1": ("tests.test_a",), "gone": ("tests.test_a",)}),
                         ({"i1": GOOD["i1"]}, []))

    BAD_IDS = ['a"b', "\u00e9", "a b", "", "-a", ".a", "_a", "a/b", "a\n", U, "a" * 65, "1" * 4300, "1" * 4301, "a'b", "a\\b", "a:b"]
    BAD_SHOWN = ['a"b', "\\xe9", "a b", "", "-a", ".a", "_a", "a/b", "a\\x0a", "\\U0001fae8", "a" * 65, "1" * 80 + "...", "1" * 80 + "...",
                 "a'b", "a\\b", "a:b"]

    def test_ids_outside_the_id_grammar_are_refused_per_id(self):  # rows 10, 0a, 0b (F-20261205-ntxv), the members of load_proofs
        kill = dict(KILL, **{k: ("tests.test_a",) for k in self.BAD_IDS})
        fine = ["a" * 64, "A0._-", "0", "z.y-x_w"]  # the whole grammar is accepted: 1 to 64 of the characters, the first no dot, dash, underscore
        kill.update({k: ("tests.test_a",) for k in fine})
        text = proof_text(dict({"i1": GOOD["i1"]}, **{k: GOOD["i1"] for k in self.BAD_IDS + fine}))
        proofs, errors = self.load(text, kill=kill)
        self.assertEqual(sorted(proofs), sorted(["i1"] + fine))
        tail = ": the id is outside the id grammar (%s)" % ID_RULE
        self.assertEqual(sorted(errors), sorted("ERROR proof %s id %s%s" % (PROOF, shown, tail) for shown in self.BAD_SHOWN))
        self.assertEqual(len(errors), len(self.BAD_IDS))

    def test_an_id_that_is_not_ascii_text_is_shown_escaped(self):
        proofs, errors = self.load(proof_text({U + "\n": GOOD["i1"]}))
        self.assertEqual(len(errors), 1)
        self.assertTrue(re.fullmatch(r"[ -~]*", errors[0]), errors)

    def test_a_table_path_outside_the_table_directory_is_refused(self):  # row 23: a path outside the root
        for rel in ("../x/T9.py", "/etc/T9.py", ".strict-delivery/mutants/../../x.py", ".strict-delivery/mutants/sub/T9.py",
                    "src/a.py", ".strict-delivery/mutants/.py", ".strict-delivery/mutants/T9.txt", "", ".strict-delivery/mutants/",
                    ".strict-delivery/mutantsXT9.py", ".strict-delivery/mutants-T9.py", ".strict-delivery/mutants.py"):
            with self.subTest(rel):
                self.assertRaisesRegex(cp._Refused, "table path must be .strict-delivery/mutants/<name>.py, got ", cp.load_proofs, self.root, rel, KILL)

    def test_exact_types(self):  # row 24
        bad = [(0, S(self.root)), (0, None), (1, S(TABLE)), (1, None), (2, D(KILL)), (2, None), (2, [("i1", ("tests.test_a",))]),
               (2, {"i1": ["tests.test_a"]}), (2, {"i1": T(("tests.test_a",))}), (2, {S("i1"): ("tests.test_a",)}),
               (2, {"i1": (S("tests.test_a"),)}), (2, {1: ("tests.test_a",)})]
        for i, value in bad:
            args = [self.root, TABLE, KILL]
            args[i] = value
            with self.subTest((i, type(value).__name__)):
                if i == 2 and type(value) is dict:  # a dict of the wrong item types: its own message
                    self.assertRaisesRegex(cp._Refused, "^kill must be an exact dict of exact str to exact tuples of exact str$",
                                           cp.load_proofs, *args)
                self.assertRaises(cp._Refused, cp.load_proofs, *args)


# ---- row 11: orphans ----------------------------------------------------------------------------------------------------
class OrphansTest(Base):
    def test_files_of_no_table_are_errors_and_the_rest_are_not(self):
        self.build({PDIR + "/T9.py": proof_text({}), PDIR + "/Z.py": "x\n", PDIR + "/notes.txt": "x\n", PDIR + "/sub/x.py": "x\n",
                    PDIR + "/T8.py": proof_text({})})
        self.put(PDIR + "/untracked.py", "x\n")  # present, not tracked
        os.mkdir(os.path.join(self.root, PDIR, "emptydir"))
        os.symlink("T9.py", os.path.join(self.root, PDIR, "link.py"))
        os.mkfifo(os.path.join(self.root, PDIR, "fifo.py"))
        self.put(PDIR + "/café" + U + ".py", "x\n")
        errors = cp.orphans(self.root, [TABLE, TABLE8])
        want = sorted("ERROR proof %s/%s: no table of that name (an orphan)" % (PDIR, name) for name in (
            "Z.py", "notes.txt", "sub/x.py", "untracked.py", "emptydir", "link.py", "fifo.py", "caf\\xe9\\U0001fae8.py", "sub"))
        self.assertEqual(sorted(errors), want)
        self.assertEqual(cp.orphans(self.root, [TABLE, TABLE8, ".strict-delivery/mutants/Z.py"])[0:0], [])

    def test_a_table_name_matches_its_proof_file_only(self):
        self.build({PDIR + "/T9.py": proof_text({}), PDIR + "/Z.py": "x\n"})
        self.assertEqual(cp.orphans(self.root, [TABLE]), ["ERROR proof %s/Z.py: no table of that name (an orphan)" % PDIR])
        self.assertEqual(cp.orphans(self.root, [TABLE, ".strict-delivery/mutants/Z.py"]), [])
        self.assertEqual(len(cp.orphans(self.root, [])), 2)

    def test_no_proof_directory_no_orphans(self):
        self.build()
        self.assertEqual(cp.orphans(self.root, [TABLE]), [])

    def test_a_proof_directory_that_is_a_link_or_a_file_is_an_error_and_nothing_is_followed(self):  # row 23
        for kind in ("symlink", "file"):
            with self.subTest(kind):
                self.build()
                outside = os.path.join(self.tmp, "out%s" % kind)
                os.mkdir(outside)
                self.put("o.py", "x\n", outside)
                path = os.path.join(self.root, PDIR)
                if kind == "symlink":
                    os.symlink(outside, path)
                else:
                    self.put(PDIR, "x\n")
                errors = cp.orphans(self.root, [TABLE])
                self.assertEqual(len(errors), 1, errors)
                self.assertTrue(errors[0].startswith("ERROR proof %s: " % PDIR), errors)
                self.assertNotIn("o.py", errors[0])

    def test_a_git_failure_is_an_error(self):
        root = self.new_root_plain()
        errors = cp.orphans(root, [TABLE])
        self.assertEqual(len(errors), 1)
        self.assertTrue(errors[0].startswith("ERROR proof %s: git ls-files failed" % PDIR), errors)

    def test_exact_types_and_table_names(self):  # row 24
        self.build()
        for bad in (S(self.root), None, b"x"):
            self.assertRaises(cp._Refused, cp.orphans, bad, [TABLE])
        for bad in (T((TABLE,)), None, [S(TABLE)], [5], L([TABLE]), "x", [".strict-delivery/mutants/../x.py", "src/a.py"][0:1], ["src/a.py"],
                    [".strict-delivery/mutants/a/b.py"]):
            with self.subTest(bad):
                self.assertRaises(cp._Refused, cp.orphans, self.root, bad)

    def test_a_long_orphan_name_is_shown_cut_at_200_characters(self):
        self.build({PDIR + "/" + "o" * 240 + ".py": "x\n"})
        self.assertEqual(cp.orphans(self.root, [TABLE]),
                         ["ERROR proof %s/%s: no table of that name (an orphan)" % (PDIR, "o" * 200 + "...")])

    def test_the_refusal_of_an_item_subclass_says_the_items_must_be_exact(self):  # row 24
        self.plain()
        with self.assertRaises(cp._Refused) as caught:
            cp.orphans(self.root, [S(TABLE)])
        self.assertEqual(str(caught.exception),
                         "table_rels must be an exact list of exact str (a subclass or another type is refused), got type list")


# ---- rows 15-18, 24: stale_reason ---------------------------------------------------------------------------------------
class StaleReasonTest(Base):
    def setUp(self):
        super().setUp()
        self.build()

    def stale(self, head, path="src/a.py", modules=("tests.test_a",), sha=None, fp=FP, now=FP, proof="x"):
        proof = (sha or self.base, fp, ()) if proof == "x" else proof
        return cp.stale_reason(self.root, head, path, modules, proof, now)

    def child(self, files, delete=()):
        """A commit on top of base with ``files`` written and ``delete`` removed; the work tree is left at it."""
        git(self.root, "checkout", "-q", self.base)
        for rel, text in files.items():
            self.put(rel, text)
        for rel in delete:
            os.rename(os.path.join(self.root, rel), os.path.join(self.tmp, "gone%d" % len(os.listdir(self.tmp))))
        return commit_all(self.root, "child")

    def test_proven_when_nothing_changed(self):  # row 16
        self.assertEqual(self.stale(self.base), "")

    def test_each_dependency_class_changed_alone_is_stale_and_named(self):  # row 15
        classes = [("target", "src/a.py"), ("callee", "src/b.py"), ("callee two imports away", "src/c.py"),
                   ("package init", "src/__init__.py"), ("KILL module", "tests/test_a.py"), ("tests helper", "tests/helper.py"),
                   ("helper of the helper", "tests/deep.py"), ("fixture", "tests/fixtures/data.txt"),
                   ("fixture added", "tests/fixtures/new.txt"), ("tests package", "tests/__init__.py"),
                   ("runner", "tests/ci_mutants.py"), ("proofs library", "tests/ci_proofs.py")]
        for name, rel in classes:
            with self.subTest(name):
                head = self.child({rel: "# changed\n"})
                reason = self.stale(head)
                self.assertTrue(reason, rel)
                self.assertIn(rel, reason)
        head = self.child({}, delete=["src/c.py"])
        self.assertIn("src/c.py", self.stale(head))

    def test_second_kill_module_counts_only_when_named(self):  # row 15
        head = self.child({"tests/test_b.py": "# changed\n"})
        self.assertEqual(self.stale(head), "")
        self.assertIn("tests/test_b.py", self.stale(head, modules=("tests.test_a", "tests.test_b")))

    def test_unrelated_files_and_the_table_and_the_proof_file_do_not_make_it_stale(self):  # row 16
        head = self.child({"src/lonely.py": "# x\n", "docs/note.txt": "x\n", "tests/other_helper.py": "# x\n",
                           "tests/test_b.py": "# x\n", TABLE: table_text(M, dict(KILL, i2=("tests.test_a",))), PROOF: proof_text({}),
                           PDIR + "/T8.py": proof_text({}), "README.md": "x\n"})
        self.assertEqual(self.stale(head), "")

    def test_no_proof_or_a_changed_row_is_stale(self):  # row 17
        head = self.base
        self.assertIn("no proof", cp.stale_reason(self.root, head, "src/a.py", ("tests.test_a",), None, FP))
        self.assertIn("fingerprint", self.stale(head, fp="f" * 16))
        self.assertEqual(self.stale(head, fp="f" * 16, now="f" * 16), "")

    def test_a_sha_that_is_not_an_ancestor_or_not_known_is_stale(self):  # row 17
        side = self.child({"src/lonely.py": "# side\n"})
        git(self.root, "checkout", "-q", "-b", "other", self.base)
        head = self.child({"src/lonely.py": "# other\n"})
        self.assertIn("not an ancestor", self.stale(head, sha=side))
        self.assertIn("unknown to git", self.stale(head, sha="1" * 40))
        self.assertIn("unknown to git", self.stale(head, sha="1" * 64))
        self.assertEqual(self.stale(head, sha=head), "")

    def test_git_failing_is_stale(self):  # row 17
        root = self.new_root_plain()
        reason = cp.stale_reason(root, self.base, "src/a.py", ("tests.test_a",), (self.base, FP, ()), FP)
        self.assertIn("git failed (rev-parse, exit ", reason)

    def test_a_dependency_that_cannot_be_read_is_stale_with_its_name(self):  # row 17
        cases = [("an unparsable module", {"src/c.py": "def (:\n"}, "src/c.py"),
                 ("a NUL byte", {"src/c.py": b"x = 1\n\x00\n"}, "src/c.py"),
                 ("an unparsable KILL module", {"tests/test_a.py": "def (:\n"}, "tests/test_a.py")]
        for name, files, rel in cases:
            with self.subTest(name):
                head = self.child(files)
                reason = self.stale(head, sha=head)  # nothing changed since the proof: only the reading can make it stale
                self.assertIn("dependency unknown", reason)
                self.assertIn(rel, reason)

    def test_a_target_or_kill_module_that_is_not_a_tracked_file_is_unknown(self):  # row 17
        self.assertEqual(self.stale(self.base, path="src/nothere.py", sha=self.base),
                         "dependency unknown: src/nothere.py is not a tracked file")
        self.assertEqual(self.stale(self.base, modules=("tests.test_nope",), sha=self.base),
                         "dependency unknown: tests/test_nope.py is not a tracked file")

    def test_a_tracked_module_missing_from_the_work_tree_is_unknown_not_a_crash(self):  # row 17
        os.rename(os.path.join(self.root, "src/c.py"), os.path.join(self.tmp, "c-away.py"))  # tracked, deleted, not committed
        self.assertEqual(self.stale(self.base, sha=self.base), "dependency unknown: src/c.py cannot be read")

    def test_a_dependency_that_is_a_link_is_unknown(self):  # row 17 and 23
        os.rename(os.path.join(self.root, "src/c.py"), os.path.join(self.tmp, "c.py"))
        os.symlink(os.path.join(self.tmp, "c.py"), os.path.join(self.root, "src/c.py"))
        head = commit_all(self.root, "link")
        self.assertIn("src/c.py", self.stale(head, sha=head))
        self.assertIn("dependency unknown", self.stale(head, sha=head))

    def test_a_non_python_target_is_a_dependency_without_imports(self):  # row 15
        self.build({"data/x.yml": "- a: 1\n  b: [\n"})  # not Python: a parse would refuse it
        base = self.base
        self.assertEqual(cp.stale_reason(self.root, base, "data/x.yml", ("tests.test_a",), (base, FP, ()), FP), "")
        self.put("data/x.yml", "- a: 2\n  b: [\n")
        head = commit_all(self.root, "x")
        self.assertIn("data/x.yml", cp.stale_reason(self.root, head, "data/x.yml", ("tests.test_a",), (base, FP, ()), FP))

    def test_import_forms_each_repository_module_is_followed_and_the_standard_library_is_not(self):  # row 18
        files = {}
        for i, (name, target, source, changed) in enumerate(FORMS):
            files[changed.format(p="pkg%d" % i)] = "# changed\n"
            files["pkg%d/other.py" % i] = "# changed, never imported\n"
        head = self.child(files)
        for i, (name, target, source, changed) in enumerate(FORMS):
            with self.subTest(name):
                path = target.format(p="pkg%d" % i)
                reason = self.stale(head, path=path)
                self.assertIn(changed.format(p="pkg%d" % i), reason)
                self.assertNotIn("other.py", reason)
        head = self.child({"docs/note.txt": "y\n"})
        self.assertEqual(self.stale(head, path="forms/std.py"), "")  # nothing of the standard library is a repository file

    def test_a_relative_import_above_the_repository_root_names_nothing(self):  # row 18
        self.build({"m.py": "m = 1\n", "up/__init__.py": "", "up/inside.py": "from .. import m\n", "up/above.py": "from ... import m\n"})
        head = self.child({"m.py": "m = 2\n"})
        self.assertIn("m.py", self.stale(head, path="up/inside.py"))  # the root itself is reachable: one level up from up/
        self.assertEqual(self.stale(head, path="up/above.py"), "")  # a level beyond it is not a repository path

    # -- Ruling 1 (F-20261205-s5i8): the dynamic import forms. A form the closure cannot read by its literal name makes every
    # tracked .py file of the repository a dependency (a literal prefix "pkg." only every .py under pkg/); the id is PROVEN
    # only when none of them changed.
    DYN_FILES = {"pk/__init__.py": "", "pk/sub/__init__.py": "", "pk/sub/m1.py": "from src import c\n", "pk/sub/m2.py": "m = 2\n",
                 "pk/zzz.py": "z = 1\n",
                 "pk/sub/data.json": "{}\n", "pk/data.txt": "d\n"}
    DYN_ALL = [  # (name, source of the target)
        ("an aliased import_module", "from importlib import import_module as im\nim('src.b')\n"),
        ("a variable holding importlib.import_module", "import importlib\nf = importlib.import_module\nf('src.b')\n"),
        ("a variable holding the bare import_module", "from importlib import import_module\nf = import_module\nf('src.b')\n"),
        ("getattr(importlib, 'import_module')", "import importlib\nm = 'src.' + 'b'\ngetattr(importlib, 'import_module')(m)\n"),
        ("getattr(builtins, '__import__')", "import builtins\ngetattr(builtins, '__import__')('src.b')\n"),
        ("a variable holding __import__", "f = __import__\nf('src.b')\n"),
        ("builtins.__import__ not called", "import builtins\nf = builtins.__import__\n"),
        ("an aliased importlib", "import importlib as il\nil.import_module('src.b')\n"),
        ("an aliased importlib.util", "import importlib.util as u\nu.find_spec('src.b')\n"),
        ("an aliased __import__", "from builtins import __import__ as imp\nimp('src.b')\n"),
        ("importlib.util.spec_from_file_location", "import importlib.util\nimportlib.util.spec_from_file_location('x', 'src/b.py')\n"),
        ("from importlib import util", "from importlib import util\nutil.find_spec('src.b')\n"),
        ("from importlib import *", "from importlib import *\n"),
        ("from importlib.util import find_spec", "from importlib.util import find_spec\nfind_spec('src.b')\n"),
        ("importlib.reload", "import importlib\nimportlib.reload(x)\n"),
        ("importlib passed on", "import importlib\nuse(importlib)\n"),
        ("the string import_module", "x = 'import_module'\n"),
        ("the string __import__", "x = '__import__'\n"),
        ("the string importlib", "x = 'importlib'\n"),
        ("a name that is a variable", "import importlib\nimportlib.import_module(name)\n"),
        ("a __import__ name that is no literal", "__import__('a' + x)\n"),
        ("a call with no name", "__import__()\n"),
        ("a number as the name", "import importlib\nimportlib.import_module(5)\n"),
        ("None as the name", "__import__(None)\n"),
        ("a keyword name", "import importlib\nimportlib.import_module(name='src.b')\n"),
        ("a starred name", "import importlib\nimportlib.import_module(*names)\n"),
        ("a relative name", "import importlib\nimportlib.import_module('.b', 'src')\n"),
        ("a prefix that does not end in a dot", "import importlib\nimportlib.import_module('tests.test_' + x)\n"),
        ("a prefix with no package", "import importlib\nimportlib.import_module('x' + y)\n"),
        ("a name that starts with the variable", "import importlib\nimportlib.import_module(x + '.m')\n"),
        ("an f-string that starts with a value", "import importlib\nimportlib.import_module(f'{x}.m')\n"),
        ("a format call", "import importlib\nimportlib.import_module('pk.sub.{}'.format(x))\n"),
        ("a join", "import importlib\nimportlib.import_module('.'.join(['pk', x]))\n"),
        ("a non-literal fromlist", "__import__('src', fromlist=names)\n"),
        ("a fromlist item that is no literal", "__import__('src', fromlist=['b', x])\n"),
        ("a fromlist of a number", "__import__('src', fromlist=5)\n"),
        ("a level by keyword", "__import__('b', level=1)\n"),
        ("a level by position", "__import__('b', None, None, [], 1)\n"),
        ("a level that is no literal", "__import__('b', None, None, [], n)\n"),
        ("a ** argument of __import__", "__import__('src.b', **kw)\n"),
        ("a * argument of __import__", "__import__('src.b', *rest)\n"),
        # the real tree (the lines of gates/lib/schema.py:790 and tests/test_self_adoption.py:64)
        ("gates/lib/schema.py:790", "import importlib\n\n\ndef produced_kinds(producers):\n    for mod in producers.PRODUCER_MODULES:\n"
                                    "        try:\n            m = importlib.import_module(mod)\n        except Exception as e:\n"
                                    "            raise RuntimeError(mod)\n"),
        ("tests/test_self_adoption.py:64", "import importlib\nimport unittest\n\n\ndef ids(modules):\n    for name in modules:\n"
                                           "        walk(unittest.defaultTestLoader.loadTestsFromModule(importlib.import_module(name)))\n"),
    ]
    DYN_DIR = [  # (name, source, a file inside the directory the prefix names, a file outside it, an __init__.py above it)
        ("import_module and a +", "import importlib\nimportlib.import_module('pk.sub.' + x)\n", "pk/sub/m2.py", "pk/zzz.py", "pk/__init__.py"),
        ("an f-string", "import importlib\nimportlib.import_module(f'pk.sub.{x}')\n", "pk/sub/m2.py", "pk/zzz.py", "pk/__init__.py"),
        ("a % format", "import importlib\nimportlib.import_module('pk.sub.%s' % x)\n", "pk/sub/m2.py", "pk/zzz.py", "pk/__init__.py"),
        ("a chain of +", "import importlib\nimportlib.import_module('pk.sub.' + x + '.m')\n", "pk/sub/m2.py", "pk/zzz.py", "pk/__init__.py"),
        ("__import__", "__import__('pk.sub.' + x)\n", "pk/sub/m2.py", "pk/zzz.py", "pk/__init__.py"),
        ("the bare import_module", "from importlib import import_module\nimport_module('pk.sub.' + x)\n", "pk/sub/m2.py", "pk/zzz.py", "pk/__init__.py"),
        ("a prefix of one package", "import importlib\nimportlib.import_module('pk.' + x)\n", "pk/zzz.py", None, "pk/__init__.py"),
        ("tests/test_helpers_fixture.py:4270", "import importlib\n\n\nclass X:\n    def run_member(self, number):\n"
                                              "        self.run_real(importlib.import_module(\"tests.\" + module), cls, name)\n",
         "tests/other_helper.py", None, None),
    ]
    DYN_PRECISE = [  # (name, source, the file whose change makes it STALE, None: no file does)
        ("importlib.import_module with a literal", "import importlib\nimportlib.import_module('src.b')\n", "src/b.py"),
        ("a method that is called import_module", "obj.import_module('src.b')\n", "src/b.py"),
        ("__import__ with a literal fromlist", "__import__('src', fromlist=['b'])\n", "src/b.py"),
        ("__import__ with a positional fromlist", "__import__('src', None, None, ['b'])\n", "src/b.py"),
        ("__import__ with a tuple fromlist", "__import__('src', fromlist=('b',))\n", "src/b.py"),
        ("__import__ with a level 0", "__import__('src.b', None, None, [], 0)\n", "src/b.py"),
        ("__import__ with an empty fromlist", "__import__('src', fromlist=[])\n", None),
        ("__import__ with three arguments", "__import__('src.b', None, None)\n", "src/b.py"),
        ("__import__ with four arguments", "__import__('src.b', None, None, [])\n", "src/b.py"),
        ("__import__ with fromlist=None", "__import__('src.b', fromlist=None)\n", "src/b.py"),
        ("an aliased import of another module", "import json as j\n", None),
        ("an aliased from-import of another module", "from os import path as p\n", None),
        ("a relative import of a module named importlib", "from .importlib import util\n", None),
        ("import importlib alone", "import importlib\n", None),
        ("import importlib.util alone", "import importlib.util\n", None),
        ("from importlib import import_module alone", "from importlib import import_module\n", None),
        ("words in a comment, a docstring and a string", "'''importlib import_module __import__'''\n# import_module\nx = 'import_module()'\n", None),
    ]

    def dyn_repo(self):
        files, paths = dict(self.DYN_FILES), {}
        for kind, table in (("all", self.DYN_ALL), ("dir", self.DYN_DIR), ("precise", self.DYN_PRECISE)):
            for i, row in enumerate(table):
                paths[(kind, i)] = "forms/dyn_%s%d.py" % (kind, i)
                files[paths[(kind, i)]] = row[1]
        self.build(files)
        return paths

    def test_dynamic_import_forms_make_every_repository_python_file_a_dependency(self):  # row 18 (Ruling 1), H1
        paths = self.dyn_repo()
        head = self.child({"src/lonely.py": "# changed\n"})
        for i, (name, source) in enumerate(self.DYN_ALL):
            with self.subTest(name):
                self.assertEqual(self.stale(head, path=paths[("all", i)]), "src/lonely.py changed since the proof at " + self.base[:12])
        for kind, table in (("dir", self.DYN_DIR), ("precise", self.DYN_PRECISE)):  # these read the names or the directory
            for i, row in enumerate(table):
                with self.subTest(row[0]):
                    self.assertEqual(self.stale(head, path=paths[(kind, i)]), "")

    def test_a_dynamic_import_with_a_package_prefix_makes_the_python_files_under_it_dependencies(self):  # row 18 (Ruling 1), H1
        paths = self.dyn_repo()
        for i, (name, source, inside, outside, init) in enumerate(self.DYN_DIR):
            path = paths[("dir", i)]
            with self.subTest(name):
                head = self.child({inside: "# changed\n"})
                self.assertEqual(self.stale(head, path=path), "%s changed since the proof at %s" % (inside, self.base[:12]))
                head = self.child({"src/c.py": "X = 2\n"})  # a module that a file under the directory imports
                self.assertEqual(self.stale(head, path=path), "src/c.py changed since the proof at " + self.base[:12])
                head = self.child({"src/lonely.py": "# x\n", "docs/note.txt": "y\n"})  # outside the directory
                self.assertEqual(self.stale(head, path=path), "")
                if outside is not None:
                    self.assertEqual(self.stale(self.child({outside: "# changed\n"}), path=path), "")
                if init is not None:  # the packages above the directory
                    self.assertEqual(self.stale(self.child({init: "# changed\n"}), path=path),
                                     "%s changed since the proof at %s" % (init, self.base[:12]))

    def test_dynamic_import_forms_that_name_their_modules_follow_those_modules_only(self):  # row 18, H1
        paths = self.dyn_repo()
        head = self.child({"src/b.py": "# changed\n", "src/c.py": "X = 2\n"})
        for i, (name, source, changed) in enumerate(self.DYN_PRECISE):
            with self.subTest(name):
                reason = self.stale(head, path=paths[("precise", i)])
                if changed is None:
                    self.assertEqual(reason, "")
                else:
                    self.assertTrue(reason.startswith(changed + " changed since the proof at "), reason)

    def test_only_files_that_are_not_python_changed_the_id_stays_proven_with_a_dynamic_import_in_the_closure(self):  # row 16, H1
        paths = self.dyn_repo()
        head = self.child({"docs/note.txt": "y\n", "data/x.yml": "k: 1\n", "README.md": "x\n", "docs/new.md": "n\n",
                           "src/data.json": "{}\n", "pk/sub/data.json": "{\"k\": 1}\n", "pk/data.txt": "changed\n", TABLE: table_text(M, dict(KILL, i2=("tests.test_a",))), PROOF: proof_text({}),
                           PDIR + "/T8.py": proof_text({})})  # a table and the proof files are data: no .py file of the code
        for kind, table in (("all", self.DYN_ALL), ("dir", self.DYN_DIR), ("precise", self.DYN_PRECISE)):
            for i, row in enumerate(table):
                with self.subTest(row[0]):
                    self.assertEqual(self.stale(head, path=paths[(kind, i)]), "")
        # the dependency that is no .py file stays a dependency by its own rule: tests/fixtures, here
        head = self.child({"tests/fixtures/data.txt": "changed\n"})
        self.assertIn("tests/fixtures/data.txt", self.stale(head, path=paths[("all", 0)]))

    def test_a_dynamic_import_does_not_hide_a_module_that_cannot_be_read(self):  # row 17, H1
        self.build({"forms/w.py": "import importlib\nimportlib.import_module(x)\nimport src.c\n", "src/c.py": "def (:\n",
                    "forms/d.py": "import importlib\nimportlib.import_module('pk.sub.' + x)\n", "pk/__init__.py": "",
                    "pk/sub/__init__.py": "", "pk/sub/m1.py": "def (:\n"})
        base = self.base
        self.assertEqual(self.stale(base, path="forms/w.py"), "dependency unknown: src/c.py cannot be parsed")
        self.assertEqual(self.stale(base, path="forms/d.py"), "dependency unknown: pk/sub/m1.py cannot be parsed")
        self.build({"forms/w.py": "import importlib\nimportlib.import_module(x)\n", "junk/bad.py": "def (:\n"})  # not in the closure: not read
        self.assertEqual(self.stale(self.base, path="forms/w.py"), "")

    def test_a_dynamic_import_in_a_kill_module_makes_every_repository_python_file_a_dependency(self):  # row 18 (Ruling 1), H1
        self.build({"tests/test_k.py": "import importlib\nimportlib.import_module(name)\n"})
        head = self.child({"src/lonely.py": "# x\n"})
        self.assertEqual(self.stale(head, modules=("tests.test_k",)), "src/lonely.py changed since the proof at " + self.base[:12])

    def test_the_real_tree_cases_as_the_review_found_them(self):  # row 18 (Ruling 1): the three dynamic imports of the repository
        # gates/lib/schema.py:790 and tests/test_self_adoption.py:64 are in DYN_ALL, tests/test_helpers_fixture.py:4270 in DYN_DIR
        names = [n for n, _ in self.DYN_ALL] + [r[0] for r in self.DYN_DIR]
        for needle in ("gates/lib/schema.py:790", "tests/test_self_adoption.py:64", "tests/test_helpers_fixture.py:4270"):
            self.assertIn(needle, names)

    # -- F-20261205-38dz: the star forms load the submodules named by the package's __all__; each adds every tracked .py file
    # under the package's directory to the dependencies (the same set as a literal "pkg." prefix), followed as modules.
    STAR_FILES = {"sp/__init__.py": "__all__ = ['b']\n", "sp/b.py": "from src import c\n", "sp/sub/__init__.py": "",
                  "sp/sub/c.py": "c = 1\n", "other/x.py": "x = 1\n", "spx/y.py": "y = 1\n",
                  "sr/__init__.py": "", "sr/b.py": "from src import c\n", "sr/sub/__init__.py": ""}  # sr: where "from .. import *" lives
    STAR = [  # (name, path of the target, its source, a file under the package directory, a file that is not under it or None)
        ("fromlist ['*']", "forms/star0.py", "__import__('sp', fromlist=['*'])\n", "sp/b.py", "other/x.py"),
        ("fromlist ('*',)", "forms/star1.py", "__import__('sp', fromlist=('*',))\n", "sp/b.py", "other/x.py"),
        ("a fromlist mixing a name and '*'", "forms/star2.py", "__import__('sp', fromlist=['b', '*'])\n", "sp/sub/c.py", "other/x.py"),
        ("a positional fromlist of '*'", "forms/star3.py", "__import__('sp', None, None, ['*'])\n", "sp/b.py", "other/x.py"),
        ("a subpackage with fromlist ['*']", "forms/star4.py", "__import__('sp.sub', fromlist=['*'])\n", "sp/sub/c.py", "sp/b.py"),
        ("from sp import *", "forms/star5.py", "from sp import *\n", "sp/b.py", "other/x.py"),
        ("from sp.sub import *", "forms/star6.py", "from sp.sub import *\n", "sp/sub/c.py", "sp/b.py"),
        ("from . import *", "sp/rel1.py", "from . import *\n", "sp/b.py", "other/x.py"),
        ("from .sub import *", "sp/rel2.py", "from .sub import *\n", "sp/sub/c.py", "sp/b.py"),
        ("from . import * in the subpackage", "sp/sub/rel3.py", "from . import *\n", "sp/sub/c.py", "sp/b.py"),
        ("from .. import *", "sr/sub/rel4.py", "from .. import *\n", "sr/b.py", "other/x.py"),
        ("from . import * at the root", "rootstar.py", "from . import *\n", "src/lonely.py", None),  # every .py file is under the root
    ]

    def star_repo(self):
        files = dict(self.STAR_FILES)
        files.update({row[1]: row[2] for row in self.STAR})
        self.build(files)

    def test_a_star_form_makes_every_python_file_under_the_package_a_dependency(self):  # rows 15, 18 (F-20261205-38dz)
        self.star_repo()
        for name, path, source, inside, outside in self.STAR:
            with self.subTest(name):
                head = self.child({inside: "# changed\n"})
                self.assertEqual(self.stale(head, path=path), "%s changed since the proof at %s" % (inside, self.base[:12]))

    def test_a_star_form_stays_proven_when_nothing_under_the_package_changed(self):  # row 16 (F-20261205-38dz)
        self.star_repo()
        for name, path, source, inside, outside in self.STAR:
            with self.subTest(name):
                git(self.root, "checkout", "-q", self.base)
                self.assertEqual(self.stale(self.base, path=path), "")
                if outside is None:
                    continue
                head = self.child({"src/lonely.py": "# x\n", "docs/note.txt": "y\n", "sp/data.json": "{}\n", "spx/y.py": "# x\n",
                                     outside: "# other\n"})  # spx/ shares the characters of sp/, not its directory
                self.assertEqual(self.stale(head, path=path), "")

    def test_a_module_under_the_star_package_is_followed_like_any_dependency(self):  # row 18 (F-20261205-38dz)
        self.star_repo()  # sp/b.py imports src.c
        for name, path, source, inside, outside in self.STAR:
            if not inside.endswith("/b.py"):
                continue
            with self.subTest(name):
                head = self.child({"src/c.py": "X = 2\n"})
                self.assertEqual(self.stale(head, path=path), "src/c.py changed since the proof at " + self.base[:12])

    def test_a_star_form_in_a_kill_module_counts_too(self):  # row 18 (F-20261205-38dz)
        self.build(dict(self.STAR_FILES, **{"tests/test_k.py": "from sp import *\n"}))
        head = self.child({"sp/sub/c.py": "# changed\n"})
        self.assertEqual(self.stale(head, modules=("tests.test_k",)), "sp/sub/c.py changed since the proof at " + self.base[:12])
        self.assertEqual(self.stale(self.child({"src/lonely.py": "# x\n"}), modules=("tests.test_k",)), "")

    def test_a_star_form_with_very_long_or_unassigned_unicode_names_gives_the_verdict_of_its_class(self):  # rows 0a, 0b (F-20261205-38dz)
        long_name = "a" * 4300
        for name, source in (("a package name of 4300 characters", "__import__(%r, fromlist=['*'])\n" % long_name),
                             ("a package name of 4301 characters", "__import__(%r, fromlist=['*'])\n" % (long_name + "a")),
                             ("a from-import of a 4301 character name", "from %s import *\n" % (long_name + "a"))):
            with self.subTest(name):
                self.build(dict(self.STAR_FILES, **{"forms/long.py": source}))  # no tracked file under that package
                self.assertEqual(self.stale(self.base, path="forms/long.py"), "")
                self.assertEqual(self.stale(self.child({"sp/b.py": "# x\n"}), path="forms/long.py"), "")
        with self.subTest("U+1FAE8 in the package name"):  # not an identifier: the prefix cannot be read, so every .py file counts
            self.build(dict(self.STAR_FILES, **{"forms/u.py": "__import__('sp.%s', fromlist=['*'])\n" % U}))
            self.assertEqual(self.stale(self.child({"src/lonely.py": "# x\n"}), path="forms/u.py"),
                             "src/lonely.py changed since the proof at " + self.base[:12])
        with self.subTest("U+1FAE8 in the fromlist"):  # the package stays readable: its files, no others
            self.build(dict(self.STAR_FILES, **{"forms/u.py": "__import__('sp', fromlist=['*', '%s'])\n" % U}))
            self.assertEqual(self.stale(self.child({"sp/sub/c.py": "# x\n"}), path="forms/u.py"),
                             "sp/sub/c.py changed since the proof at " + self.base[:12])
            self.assertEqual(self.stale(self.child({"src/lonely.py": "# x\n"}), path="forms/u.py"), "")

    # -- F-20261205-6ah7: the diff has no ambiguity between a revision and a file
    def test_a_tracked_file_named_like_the_proof_sha_gives_the_clean_tree_verdict(self):  # row 17 (F-20261205-6ah7)
        self.build({"forms/w.py": "from importlib import import_module as im\nim('src.b')\n"})  # a wide-all closure
        head = self.child({self.base: "named like the proof sha\n"})  # a commit's own id cannot be the name of a file in it
        self.assertEqual(self.stale(head, path="forms/w.py"), "")  # nothing changed that is code
        head = self.child({self.base: "named like the proof sha\n", "src/lonely.py": "# x\n"})
        self.assertEqual(self.stale(head, path="forms/w.py"), "src/lonely.py changed since the proof at " + self.base[:12])
        self.build({"forms/n.py": "import src.b\n"})  # the narrow closure: the same
        head = self.child({self.base: "named like the proof sha\n"})
        self.assertEqual(self.stale(head, path="forms/n.py"), "")

    def test_a_file_named_like_a_revision_stays_a_pathspec(self):  # row 17 (F-20261205-6ah7)
        self.build({"forms/w.py": "from importlib import import_module as im\nim('src.b')\n"})
        head = self.child({"HEAD": "a file named HEAD\n", "src/b.py": "# changed\n"})
        self.assertEqual(self.stale(head, path="forms/w.py"), "src/b.py changed since the proof at " + self.base[:12])

    def test_a_file_deleted_anywhere_or_under_a_dynamic_prefix_makes_the_id_stale(self):  # row 15, 18 (Ruling 1): a deleted file is no tracked file
        paths = self.dyn_repo()
        head = self.child({}, delete=["src/lonely.py"])
        for i in range(len(self.DYN_ALL)):
            self.assertEqual(self.stale(head, path=paths[("all", i)]), "src/lonely.py changed since the proof at " + self.base[:12])
        head = self.child({}, delete=["pk/sub/m2.py"])
        for i, row in enumerate(self.DYN_DIR):
            with self.subTest(row[0]):
                want = "pk/sub/m2.py changed since the proof at " + self.base[:12] if row[2].startswith("pk/") else ""
                self.assertEqual(self.stale(head, path=paths[("dir", i)]), want)

    def test_a_production_file_that_only_a_kill_module_imports_is_no_dependency(self):  # row 15: the KILL closure follows tests/ only
        self.build({"tests/test_k.py": "import src.lonely\n"})
        head = self.child({"src/lonely.py": "# x\n"})
        self.assertEqual(self.stale(head, modules=("tests.test_k",)), "")
        self.assertEqual(self.stale(head, path="src/lonely.py", modules=("tests.test_k",)), "src/lonely.py changed since the proof at " + self.base[:12])

    def test_a_name_that_is_a_pathspec_magic_is_taken_literally(self):  # row 18: git sees every dependency name as a plain path
        self.build({"src/a.py": "import src.b\nimport importlib\nimportlib.import_module(':(exclude)src/b')\n"})
        head = self.child({"src/b.py": "# x\n"})
        self.assertEqual(self.stale(head), "src/b.py changed since the proof at " + self.base[:12])

    def test_a_module_of_three_mebibytes_is_read(self):  # row 17: the module size limit is 8 MiB
        self.build({"src/c.py": "X = 1\n" + "#" * (3 << 20)})
        self.assertEqual(self.stale(self.base, sha=self.base), "")

    # -- F-20261205-p592 (M1): the package __init__.py files between the root and a module are dependencies of their own
    def test_a_package_init_between_the_root_and_a_module_is_a_dependency_of_its_own(self):  # row 15, M1
        self.build({"ia/__init__.py": "", "ia/sub/__init__.py": "", "ia/sub/t.py": "x = 1\n",
                    "forms/anc.py": "import ib.sub.c\n", "ib/__init__.py": "", "ib/sub/__init__.py": "", "ib/sub/c.py": "c = 1\n",
                    "tests/test_k.py": "import tests.hp.sub.c\n", "tests/hp/__init__.py": "", "tests/hp/sub/__init__.py": "",
                    "tests/hp/sub/c.py": "c = 1\n"})
        routes = [("the target", "ia/sub/t.py", ("tests.test_a",), ("ia/__init__.py", "ia/sub/__init__.py")),
                  ("a followed module", "forms/anc.py", ("tests.test_a",), ("ib/__init__.py", "ib/sub/__init__.py")),
                  ("a module a KILL module imports", "src/lonely.py", ("tests.test_k",), ("tests/hp/__init__.py", "tests/hp/sub/__init__.py"))]
        for name, path, modules, inits in routes:
            for init in inits:
                with self.subTest(name, init=init):
                    head = self.child({init: "# changed\n"})
                    self.assertEqual(self.stale(head, path=path, modules=modules),
                                     "%s changed since the proof at %s" % (init, self.base[:12]))

    # -- F-20261205-ftfx (L2): the head is checked out, the tree is clean
    def test_a_head_that_is_not_checked_out_is_stale(self):  # row 17, L2
        head = self.child({"src/lonely.py": "# x\n"})
        git(self.root, "checkout", "-q", self.base)
        self.assertEqual(self.stale(head), "the head %s is not checked out (HEAD is %s)" % (head[:12], self.base[:12]))
        git(self.root, "checkout", "-q", head)
        self.assertEqual(self.stale(self.base, sha=self.base), "the head %s is not checked out (HEAD is %s)" % (self.base[:12], head[:12]))
        self.assertEqual(self.stale(head), "")
        git(self.root, "checkout", "-q", "-b", "named")  # a branch name is no difference: the commit counts
        self.assertEqual(self.stale(head), "")

    def test_a_tree_that_is_not_clean_is_stale(self):  # row 17, L2
        for name, make, first in (("modified", lambda: self.put("src/lonely.py", "z = 9\n"), "M src/lonely.py"),
                                  ("untracked", lambda: self.put("new.txt", "x\n"), "?? new.txt"),
                                  ("staged", lambda: (self.put("docs/note.txt", "z\n"), git(self.root, "add", "docs/note.txt")), "M  docs/note.txt"),
                                  ("a tracked file deleted", lambda: os.rename(os.path.join(self.root, "docs/note.txt"),
                                                                                os.path.join(self.tmp, "gone-note")), "D docs/note.txt")):
            with self.subTest(name):
                make()
                self.assertEqual(self.stale(self.base), "the tree is not clean (1 entries, first: %s)" % first)
                git(self.root, "reset", "-q", "--hard")
                git(self.root, "clean", "-q", "-fd")
                self.assertEqual(self.stale(self.base), "")
        self.put("a.txt", "1\n")
        self.put("b.txt", "1\n")
        self.assertEqual(self.stale(self.base), "the tree is not clean (2 entries, first: ?? a.txt)")

    def test_git_that_cannot_be_run_is_stale(self):  # row 17
        with mock.patch.object(cp.subprocess, "run", side_effect=OSError("no git")):
            self.assertEqual(self.stale(self.base), "git failed (rev-parse, exit -1)")

    def test_the_refusals_of_stale_reason_say_what_is_wrong(self):  # row 24
        bad = [(1, "zz", "head must be 40 or 64 lowercase hex digits, got zz"), (2, "../x.py", "path must be a relative repository path, got ../x.py"),
               (3, ("tests.helpers",), "modules must be tests.test<x> names, got ('tests.helpers',)"),
               (4, (self.base, FP), "proof must be None or an exact (sha, fingerprint, tests) tuple"),
               (4, (1, FP, ()), "proof must be None or an exact (sha, fingerprint, tests) tuple"),
               (4, (self.base, "x", ()), "proof must hold a sha, a fingerprint and tests of the grammar")]
        for i, value, message in bad:
            args = [self.root, self.base, "src/a.py", ("tests.test_a",), (self.base, FP, ()), FP]
            args[i] = value
            with self.subTest(message):
                self.assertRaisesRegex(cp._Refused, "^%s$" % re.escape(message), cp.stale_reason, *args)

    def test_head_and_status_that_git_cannot_answer_are_stale(self):  # row 17, L2
        real = cp._git

        def fail(*what):
            def run(root, *args):
                return (7, b"") if args[:len(what)] == what else real(root, *args)
            return run
        for what, text in ((("rev-parse", "HEAD"), "git failed (rev-parse HEAD, exit 7)"), (("status",), "git status failed"),
                           (("merge-base",), "git failed (merge-base, exit 7)"), (("--literal-pathspecs",), "git failed (diff, exit 7)"),
                           (("ls-files",), "dependency unknown: git ls-files failed")):
            with self.subTest(what), mock.patch.object(cp, "_git", fail(*what)):
                self.assertEqual(self.stale(self.base), text)

    def test_a_repository_module_named_like_a_standard_one_is_followed(self):  # row 18
        self.put("forms/std.py", "import os\n")
        self.put("os.py", "x = 1\n")
        base = commit_all(self.root, "std")
        self.put("os.py", "x = 2\n")
        head = commit_all(self.root, "std2")
        self.assertIn("os.py", self.stale(head, path="forms/std.py", sha=base))

    def test_exact_types(self):  # row 24
        good = [self.root, self.base, "src/a.py", ("tests.test_a",), (self.base, FP, ()), FP]
        bad = [(0, S(self.root)), (0, None), (1, S(self.base)), (1, "zz"), (1, self.base.upper()), (1, "a" * 4301), (1, U * 40),
               (2, S("src/a.py")), (2, None), (2, "/etc/passwd"), (2, "../x.py"), (2, "-x.py"), (2, "src/../x.py"), (2, "src/a\n.py"), (2, ""),
               (2, "src/" + U + ".py"), (3, ["tests.test_a"]), (3, T(("tests.test_a",))), (3, (S("tests.test_a"),)), (3, None),
               (3, ("tests.helpers",)), (3, ("tests.test_a",) * 0 + ("x",)), (3, ("tests.test_" + U,)), (4, [self.base, FP, ()]),
               (4, T((self.base, FP, ()))), (4, (S(self.base), FP, ())), (4, (self.base, S(FP), ())), (4, (self.base, FP, [])),
               (4, (self.base, FP, T())), (4, (self.base, FP)), (4, (self.base.upper(), FP, ())), (4, (self.base, "x", ())),
               (4, (self.base, FP, (1,))), (4, (self.base, FP, ("x",))), (4, (self.base, FP, (T2, T1))), (5, S(FP)), (5, None), (5, 5)]
        for i, value in bad:
            args = list(good)
            args[i] = value
            with self.subTest((i, str(value)[:20])):
                self.assertRaises(cp._Refused, cp.stale_reason, *args)
        for tests in (("x",), (T2, T1)):
            with self.assertRaisesRegex(cp._Refused, "^proof must hold a sha, a fingerprint and tests of the grammar$"):
                cp.stale_reason(self.root, self.base, "src/a.py", ("tests.test_a",), (self.base, FP, tests), FP)
        self.assertEqual(cp.stale_reason(*good), "")
        good[4] = None
        self.assertIn("no proof", cp.stale_reason(*good))


# ---- Task CI30.1: PlanCache ---------------------------------------------------------------------------------------------
class CacheTest(Base):
    """Task CI30.1 (plan ci30-plan.md rows 1, 4, 5, 7, 8 of the table of Task CI30.1): ``stale_reason`` with a ``PlanCache``
    gives the answer it gives without one (the oracle of every equality) and reads each file once. The texts of the
    verdicts are written by hand from the plan and the module's messages; the counts go through the seams ``_imports``,
    ``_read_file``, ``_closure`` and ``_git`` of the production path."""
    EXTRA = {"lib/t.py": "import lib2.imp\n", "lib/u.py": "import lib2.imp\n", "lib2/imp.py": "I = 1\n",
             "tests/test_k.py": "import unittest\n"}
    # (role, the file made unreadable, the rows that reach it: (path, KILL tuple)): every row sees the same verdict (row 4)
    ROLES = (
        ("the target", "lib/t.py", (("lib/t.py", ("tests.test_a",)), ("lib/t.py", ("tests.test_b",)),
                                     ("lib/t.py", ("tests.test_a", "tests.test_k")))),
        ("a killing module", "tests/test_k.py", (("src/lonely.py", ("tests.test_k",)), ("src/b.py", ("tests.test_k",)),
                                                  ("src/lonely.py", ("tests.test_a", "tests.test_k")))),
        ("an imported module", "lib2/imp.py", (("lib/t.py", ("tests.test_a",)), ("lib/u.py", ("tests.test_b",)),
                                                ("lib/t.py", ("tests.test_b",)))),
    )
    STATES = ("a symlink to outside", "a symlink to inside", "absent", "a directory", "a FIFO", "a parent that is a symlink",
              "two hard links", "over the size limit", "a syntax error", "non-UTF-8 bytes", "a non-UTF-8 name")
    # the member "a non-UTF-8 name" (line 69): a role whose name the grammar fixes cannot have one (filtered, with the reason);
    # an imported module can, when a wide import (``from sp import *``) lists every tracked ``.py`` file under ``sp/``: the
    # name comes from git's bytes through ``os.fsdecode`` (tests/ci_proofs.py:437), so it holds a lone surrogate
    UNBUILDABLE = {
        "the target": "the path of a target is refused unless it matches PATH_CHARS [A-Za-z0-9_./+@=,-]+ "
                      "(tests/ci_proofs.py:678, PATH_CHARS of tests/ci_mutants.py): ASCII only",
        "a killing module": "a KILL module is refused unless it matches MODULE tests\\.test[A-Za-z0-9_]* "
                            "(tests/ci_proofs.py:91, MODULE of tests/ci_mutants.py): ASCII only"}
    NAME_ROWS = (("forms/wide.py", ("tests.test_a",)), ("forms/wide.py", ("tests.test_b",)),
                 ("forms/wide.py", ("tests.test_a", "tests.test_k")))  # each reaches sp/ by ``from sp import *``
    # the name as ``_clean`` prints it: the byte 0xff of the file name is the lone surrogate U+DCFF (``os.fsdecode``),
    # ``encode("ascii", "backslashreplace")`` writes it as a backslash, "udcff"
    NAME_SHOWN = "sp/bad\\udcff.py"
    # the text after ``dependency unknown: <rel> ``, written by hand from ``_why``/``_checked``/``_file_imports`` (ci_proofs.py):
    # ``"is %s" % _why(err)`` with ELOOP -> "a symbolic link" (O_NOFOLLOW: where the link points does not matter), the
    # ``problem`` of ``_checked``, ``"is larger than %d bytes"``, ``"%s cannot be read"`` (``_read_file`` gives None for an
    # absent file) and ``"%s cannot be parsed"``
    WHY = {"a symlink to outside": "is a symbolic link", "a symlink to inside": "is a symbolic link",
           "absent": "cannot be read", "a directory": "is not a regular file (a directory or special file)",
           "a FIFO": "is not a regular file (a directory or special file)", "two hard links": "has more than one hard link",
           "over the size limit": "is larger than 8388608 bytes", "a syntax error": "cannot be parsed",
           "non-UTF-8 bytes": "cannot be parsed", "a non-UTF-8 name": "cannot be parsed"}

    def build_with_a_non_utf8_name(self):
        """A repository with ``forms/wide.py`` (``from sp import *``) and ``sp/bad<0xff>.py``, a tracked syntax error, made
        with a bytes path in the test's own sandbox; skipTest where the file system refuses the name (macOS APFS)."""
        self.root = self.new_root()
        for rel, text in dict(BASE, **self.EXTRA, **{"forms/wide.py": "from sp import *\n", "sp/__init__.py": ""}).items():
            self.put(rel, text)
        bad = os.path.join(os.fsencode(self.root), b"sp", b"bad\xff.py")
        try:
            with open(bad, "wb") as fh:
                fh.write(b"def (:\n")
        except OSError as err:
            if err.errno != errno.EILSEQ:  # F-20261214-q248: only the file system's refusal of the name skips; any other error is a failure
                raise
            self.skipTest("the file system refuses a file name that is not UTF-8 (%s)" % err)
        self.base = commit_all(self.root, "base")

    def setUp(self):
        super().setUp()
        self.build(self.EXTRA)

    def child(self, files):
        """A commit on top of base with ``files`` written; the work tree is left at it."""
        git(self.root, "checkout", "-q", self.base)
        for rel, text in files.items():
            self.put(rel, text)
        return commit_all(self.root, "child")

    def reason(self, head, path, modules, cache=None, sha=None):
        args = (self.root, head, path, tuple(modules), (sha or self.base, FP, ()), FP)
        return cp.stale_reason(*args) if cache is None else cp.stale_reason(*args, cache=cache)

    def reasons(self, head, rows, cache=None, sha=None):
        return [self.reason(head, path, modules, cache, sha) for path, modules in rows]

    def both(self, head, rows, sha=None):
        """(the verdicts of the rows without a cache, the verdicts with one PlanCache shared by every row)."""
        return self.reasons(head, rows, sha=sha), self.reasons(head, rows, cp.PlanCache(), sha)

    def at(self, rel):
        return "%s changed since the proof at %s" % (rel, self.base[:12])

    def damage(self, state, rel):
        """Replace the tracked file ``rel`` of the work tree by what ``state`` names (nothing is committed)."""
        path = os.path.join(self.root, rel)
        gone = os.path.join(self.tmp, "gone%d" % len(os.listdir(self.tmp)))
        if state == "a parent that is a symlink":
            os.rename(os.path.dirname(path), gone)
            os.symlink(gone, os.path.dirname(path))
            return
        os.rename(path, gone)
        if state == "a symlink to outside":  # the moved file: inside the test's sandbox, outside the repository
            os.symlink(gone, path)
        elif state == "a symlink to inside":  # another tracked file of the repository, by its absolute path
            os.symlink(os.path.join(self.root, "src", "b.py"), path)
        elif state == "absent":
            pass
        elif state == "a directory":
            os.mkdir(path)
        elif state == "a FIFO":
            os.mkfifo(path)
        elif state == "two hard links":
            os.rename(gone, path)
            os.link(path, gone)
        elif state == "over the size limit":
            self.put(rel, b"#" * ((8 << 20) + 1))
        elif state == "a syntax error":
            self.put(rel, "def (:\n")
        elif state == "non-UTF-8 bytes":
            self.put(rel, b"x = '\xff\xfe'\n")
        else:
            raise AssertionError(state)

    # -- row 1
    def test_cache_parses_each_file_once(self):  # row 1
        parsed = sorted(["src/__init__.py", "src/a.py", "src/b.py", "src/c.py",  # the closure of the target
                         "tests/__init__.py", "tests/deep.py", "tests/helper.py", "tests/test_a.py"])  # of the KILL module
        for n in (1, 2, 50):
            rows = [("src/a.py", ("tests.test_a",))] * n
            with self.subTest(n):
                with mock.patch.object(cp, "_imports", wraps=cp._imports) as seam:
                    plain = self.reasons(self.base, rows)
                self.assertEqual(sorted(c.args[1] for c in seam.call_args_list), sorted(parsed * n))  # the seam counts
                with mock.patch.object(cp, "_imports", wraps=cp._imports) as seam:
                    cached = self.reasons(self.base, rows, cp.PlanCache())
                self.assertEqual(sorted(c.args[1] for c in seam.call_args_list), parsed)  # once each, whatever n
                self.assertEqual((plain, cached), ([""] * n, [""] * n))

    def test_cache_runs_git_ls_files_status_and_head_once(self):  # row 1: the tracked set, the tree problem and HEAD
        def counts(cache):
            with mock.patch.object(cp, "_git", wraps=cp._git) as seam:
                self.reasons(self.base, [("src/a.py", ("tests.test_a",))] * 50, cache)
            return collections.Counter(c.args[1:3] for c in seam.call_args_list)
        per_row = {("rev-parse", "--verify"): 50, ("merge-base", "--is-ancestor"): 50, ("--literal-pathspecs", "diff"): 50}
        self.assertEqual(counts(None), {**per_row, ("ls-files", "-z"): 50, ("rev-parse", "HEAD"): 50, ("status", "--porcelain"): 50})
        self.assertEqual(counts(cp.PlanCache()), {**per_row, ("ls-files", "-z"): 1, ("rev-parse", "HEAD"): 1, ("status", "--porcelain"): 1})

    def test_cache_keeps_the_verdict_of_every_row_while_it_shares(self):  # row 1: other verdicts than PROVEN, on every row
        head = self.child({"src/c.py": "X = 2\n"})
        rows = [("src/a.py", ("tests.test_a",)), ("src/lonely.py", ("tests.test_a",)), ("src/a.py", ("tests.test_b",)),
                ("src/c.py", ("tests.test_b",)), ("src/a.py", ("tests.test_a",))]
        plain, cached = self.both(head, rows)
        want = [self.at("src/c.py"), "", self.at("src/c.py"), self.at("src/c.py"), self.at("src/c.py")]
        self.assertEqual((plain, cached), (want, want))

    def build_outcome(self, code):
        """What ``build_with_a_non_utf8_name`` does when the open of ``sp/bad<0xff>.py`` raises OSError(``code``; None: no errno at
        all) and every other open is real: "skipped", the OSError it raises, or "built"."""
        real_open = open

        def refusing(path, *args, **kwargs):
            if isinstance(path, bytes) and path.endswith(b"bad\xff.py"):
                raise OSError("no errno") if code is None else OSError(code, os.strerror(code), path)
            return real_open(path, *args, **kwargs)
        with mock.patch("builtins.open", refusing):
            try:
                self.build_with_a_non_utf8_name()
            except unittest.SkipTest:
                return "skipped"
            except OSError as err:
                return err
        return "built"

    def test_the_non_utf8_name_member_skips_only_on_the_name_refusal(self):  # F-20261214-q248 (rows Q.1, Q.2), class: platform skip on any OSError
        self.assertEqual(self.build_outcome(errno.EILSEQ), "skipped")  # Q.1: the refusal of the name (APFS) skips
        for code in (errno.EACCES, errno.ENOSPC, errno.EEXIST, errno.EIO, errno.EINVAL, None):  # Q.2: any other OSError is raised
            with self.subTest(errno.errorcode.get(code, "no errno")):
                got = self.build_outcome(code)
                self.assertIsInstance(got, OSError, got)  # (a skip or a built tree is the failure)
                self.assertEqual(got.errno, code)

    # -- row 4 (and the hardening rows of line 49, the matrix of line 69: role x state x with and without the cache)
    def test_cache_keeps_refusals(self):  # row 4 (R4.1-R4.9, the 7 states of line 49 and the member "a non-UTF-8 name")
        ran, filtered, conditional, built = [], [], [], []
        for role, rel, rows in self.ROLES:
            for state in self.STATES:
                ran.append((role, state))
                with self.subTest(role=role, state=state):
                    shown, reached = rel, rows  # the file the rows reach, as the verdict prints it, and the rows
                    if state == "a non-UTF-8 name":
                        if role in self.UNBUILDABLE:  # the grammar of this role fixes the name: no such member can exist
                            self.assertTrue(self.UNBUILDABLE[role])  # with its reason
                            filtered.append((role, state))
                            continue
                        conditional.append((role, state))  # an imported module, reached by a wide import
                    built.append((role, state))  # every member that was not filtered
                    if state == "a non-UTF-8 name":
                        self.build_with_a_non_utf8_name()  # built where the file system allows the name (skipTest here otherwise)
                        shown, reached = self.NAME_SHOWN, self.NAME_ROWS
                    else:
                        self.build(self.EXTRA)
                        self.damage(state, rel)
                    plain, cached = self.both(self.base, reached)
                    self.assertEqual(cached, plain)
                    for got in (plain, cached):
                        self.assertEqual(len(got), 3)  # every row that reaches the file, not only the first
                        for text in got:
                            if state == "a parent that is a symlink":
                                self.assertRegex(text, "^dependency unknown: %s %s is (a symbolic link|not a directory or a "
                                                       "symbolic link)$" % (re.escape(rel), re.escape(rel.split("/")[0])))
                            else:
                                self.assertEqual(text, "dependency unknown: %s %s" % (shown, self.WHY[state]))
        # the product ran whole: 3 roles x 11 states = 33, an independent product over literal lists (cached and uncached in each
        # member): 2 filtered (the target and a killing module x "a non-UTF-8 name"), 1 built only where the file system
        # allows the name (an imported module x "a non-UTF-8 name"), 30 built everywhere
        want = list(itertools.product(
            ("the target", "a killing module", "an imported module"),
            ("a symlink to outside", "a symlink to inside", "absent", "a directory", "a FIFO", "a parent that is a symlink",
             "two hard links", "over the size limit", "a syntax error", "non-UTF-8 bytes", "a non-UTF-8 name")))
        self.assertEqual(len(want), 33)
        self.assertEqual(ran, want)
        self.assertEqual(filtered, [("the target", "a non-UTF-8 name"), ("a killing module", "a non-UTF-8 name")])
        self.assertEqual(conditional, [("an imported module", "a non-UTF-8 name")])
        self.assertEqual(len(want) - len(filtered) - len(conditional), 30)
        self.assertEqual(built, [m for m in want if m not in filtered])  # the 31 that were not filtered, the conditional one included

    def test_cache_keeps_the_answer_of_a_file_changed_after_its_read(self):  # row 4, the moment of line 69 (R4.10-R4.12)
        """The limit of the cache (the tree problem is read at the first row that reaches it and kept, so a change after it
        is not seen; on CI the checkout does not change during a plan): a file changed after the first row's read keeps the
        first answer for the later rows, the uncached path reads it again.
        A regular file that becomes a syntax error, and a syntax error that becomes a regular file again."""
        broken = "def (:\n"
        for role, rel, rows in self.ROLES:
            for direction in ("regular file to syntax error", "syntax error to regular file"):
                for cached in (False, True):
                    with self.subTest(role=role, direction=direction, cached=cached):
                        self.build(self.EXTRA)
                        refused = "dependency unknown: %s cannot be parsed" % rel  # the file the rows reach, by hand
                        to_broken = direction == "regular file to syntax error"
                        if not to_broken:
                            self.put(rel, broken)  # the first row reads the broken file
                        cache = cp.PlanCache() if cached else None
                        got = [self.reason(self.base, rows[0][0], rows[0][1], cache)]
                        if to_broken:
                            self.put(rel, broken)  # between the first and the second row
                        else:
                            git(self.root, "checkout", "-q", "--", rel)  # the committed regular file is back (tree clean)
                        got += [self.reason(self.base, path, modules, cache) for path, modules in rows[1:]]
                        first, new = ("", refused) if to_broken else (refused, "")
                        self.assertEqual(got, [first] + [first if cached else new] * 2)

    def test_cache_reads_an_unreadable_file_and_refuses_a_closure_once(self):  # row 4: the refusal is cached too
        self.put("lib2/imp.py", "def (:\n")
        rows = [("lib/t.py", ("tests.test_a",)), ("lib/u.py", ("tests.test_b",)), ("lib/t.py", ("tests.test_a",)),
                ("lib/u.py", ("tests.test_b",))]
        with mock.patch.object(cp, "_read_file", wraps=cp._read_file) as reads, \
                mock.patch.object(cp, "_closure", wraps=cp._closure) as closures:
            cached = self.reasons(self.base, rows, cp.PlanCache())
        self.assertEqual(cached, ["dependency unknown: lib2/imp.py cannot be parsed"] * 4)
        self.assertEqual(sorted("/".join(c.args[1]) for c in reads.call_args_list), ["lib/t.py", "lib/u.py", "lib2/imp.py"])
        self.assertEqual(closures.call_count, 2)  # one per distinct (roots, only_tests) that was asked, the refusals included

    def test_cache_keys_the_closure_by_the_roots_and_by_only_tests(self):  # rows 2, 3 (the key of a closure)
        head = self.child({"src/c.py": "X = 2\n"})
        one = ("tests/test_a.py", ("tests.test_b",))  # roots (tests/test_a.py,), every module it imports
        two = ("src/lonely.py", ("tests.test_a",))  # the same roots, the modules under tests/ only
        for order in ((one, two), (two, one)):
            with self.subTest(order[0][0]):
                plain, cached = self.both(head, list(order))
                want = {one: self.at("src/c.py"), two: ""}
                self.assertEqual(plain, [want[r] for r in order])
                self.assertEqual(cached, plain)

    def test_cache_keys_the_closure_by_the_order_of_the_roots(self):  # rows 2, 3 (the first refusal depends on the order)
        self.build(dict(self.EXTRA, **{"tests/test_x.py": "def (:\n", "tests/test_y.py": "def (:\n"}))
        rows = [("src/lonely.py", ("tests.test_x", "tests.test_y")), ("src/lonely.py", ("tests.test_y", "tests.test_x"))]
        want = ["dependency unknown: tests/test_y.py cannot be parsed", "dependency unknown: tests/test_x.py cannot be parsed"]
        plain, cached = self.both(self.base, rows)  # the roots are read from the last: x then y reports y, y then x reports x
        self.assertEqual((plain, cached), (want, want))

    # -- row 5
    def test_cache_dynamic_imports(self):  # row 5
        forms = {"forms/lit.py": "import importlib\nimportlib.import_module('src.b')\n",
                 "forms/computed.py": "import importlib\nimportlib.import_module(NAME)\n",
                 "forms/star.py": "from tests.x import *\n", "tests/x/__init__.py": "", "tests/x/m.py": "m = 1\n"}
        self.build(dict(self.EXTRA, **forms))
        rows = [(rel, ("tests.test_a",)) for rel in ("forms/lit.py", "forms/computed.py", "forms/star.py")]
        wants = (("src/lonely.py", ["", "src/lonely.py", ""]),  # a literal name is followed alone, the computed one reads every file,
                 ("tests/x/m.py", ["", "tests/x/m.py", "tests/x/m.py"]),  # the star form the files under its package
                 ("src/b.py", ["src/b.py", "src/b.py", ""]))
        for changed, want in wants:
            with self.subTest(changed):
                head = self.child({changed: "# changed\n"})
                plain, cached = self.both(head, rows)
                want = [self.at(w) if w else "" for w in want]
                self.assertEqual((plain, cached), (want, want))

    # -- row 7
    def test_stale_reason_cache_exact_type(self):  # row 7
        class P(cp.PlanCache):
            pass
        args = (self.root, self.base, "src/a.py", ("tests.test_a",), (self.base, FP, ()), FP)
        self.assertEqual(cp.stale_reason(*args), "")
        self.assertEqual(cp.stale_reason(*args, None), "")
        self.assertEqual(cp.stale_reason(*args, cache=None), "")
        self.assertEqual(cp.stale_reason(*args, cache=cp.PlanCache()), "")
        self.assertEqual(cp.stale_reason(*args, cp.PlanCache()), "")
        for name, value in (("a subclass", P()), ("a dict", {}), ("a dict subclass", D()), ("the class itself", cp.PlanCache),
                            ("an object", object()), ("a str", "cache"), ("a list", []), ("0", 0), ("False", False)):
            with self.subTest(name):
                message = ("cache must be None or an exact PlanCache (a subclass or another type is refused), got type %s"
                           % type(value).__name__)
                with mock.patch.object(cp, "_git", wraps=cp._git) as seam:
                    with self.assertRaisesRegex(cp._Refused, "^%s$" % re.escape(message)):
                        cp.stale_reason(*args, cache=value)
                self.assertEqual(seam.call_count, 0)  # refused before any work

    def test_a_cache_serves_one_root_and_one_head(self):  # row 7 (the cache holds the reads of one root and head)
        cache = cp.PlanCache()
        self.assertEqual(self.reason(self.base, "src/a.py", ("tests.test_a",), cache), "")
        head = self.child({"src/lonely.py": "# x\n"})
        with self.assertRaisesRegex(cp._Refused, "^cache was made for another root or head"):
            self.reason(head, "src/a.py", ("tests.test_a",), cache)
        with self.assertRaisesRegex(cp._Refused, "^cache was made for another root or head"):
            cp.stale_reason(self.new_root_plain(), self.base, "src/a.py", ("tests.test_a",), None, FP, cache=cache)
        git(self.root, "checkout", "-q", self.base)  # the refusals changed nothing: the first root and head are still served
        self.assertEqual(self.reason(self.base, "src/lonely.py", ("tests.test_a",), cache), "")

    def test_plan_cache_has_no_public_attribute(self):  # row 7 (line 63): the class has no public method, so no parameter to type
        self.assertEqual(sorted(n for n in vars(cp.PlanCache) if not n.startswith("_")), [])
        self.assertEqual(sorted(n for n in vars(cp.PlanCache()) if not n.startswith("_")), [])
        for args, kwargs in (((1,), {}), ((self.root,), {}), ((None,), {}), (("a", "b"), {}), ((), {"root": self.root}),
                             ((), {"cache": None})):
            with self.subTest(args=args, kwargs=kwargs):
                with self.assertRaises(TypeError):
                    cp.PlanCache(*args, **kwargs)  # the class takes no parameter

    # -- row 8 (PC1: K1-K3)
    def test_cache_pc1_rows(self):  # row 8
        head_text = "9" * 4301  # K1: a sha text of 4301 digits
        for cache in (None, cp.PlanCache()):
            kw = {} if cache is None else {"cache": cache}
            with self.assertRaisesRegex(cp._Refused, "^head must be 40 or 64 lowercase hex digits, got 9{80}\\.\\.\\.$"):
                cp.stale_reason(self.root, head_text, "src/a.py", ("tests.test_a",), None, FP, **kw)
        for limit in INT_LIMITS:  # K1: an integer literal of 4300 and 4301 digits in a dependency, under each limit
            for digits in (4300, 4301):
                with self.subTest(limit=limit, digits=digits), int_limit(limit):
                    head = self.child({"src/c.py": "X = %s\n" % ("9" * digits)})
                    plain, cached = self.both(head, [("src/a.py", ("tests.test_a",))] * 2, sha=head)
                    effective = 4300 if limit is None else limit
                    refused = hasattr(sys, "set_int_max_str_digits") and effective != 0 and digits > effective
                    want = ["dependency unknown: src/c.py cannot be parsed" if refused else ""] * 2
                    self.assertEqual((plain, cached), (want, want))
        name = "tests.test_\U0001e030"  # K2: a module name with U+1E030 (not ASCII: refused whatever the Unicode version)
        shown = "modules must be tests.test<x> names, got ('tests.test_\\U0001e030',)"  # ASCII, one backslash, on both interpreters
        for cache in (None, cp.PlanCache()):
            kw = {} if cache is None else {"cache": cache}
            with self.assertRaisesRegex(cp._Refused, "^%s$" % re.escape(shown)):
                cp.stale_reason(self.root, self.base, "src/a.py", (name,), None, FP, **kw)
        ident = "x\U0001e030"  # K2: the same code point in an identifier of a parsed file: a letter from Unicode 15, else a syntax error
        head = self.child({"src/c.py": "%s = 1\n" % ident})
        plain, cached = self.both(head, [("src/a.py", ("tests.test_a",))] * 2, sha=head)
        want = [("" if ident.isidentifier() else "dependency unknown: src/c.py cannot be parsed")] * 2
        self.assertEqual((plain, cached), (want, want))
        group = "try:\n    pass\nexcept BaseExceptionGroup:\n    pass\n"  # K3: the name, then the syntax ``except*`` (3.11 and later)
        star = "try:\n    pass\nexcept* ValueError:\n    pass\n"
        for text, ok in ((group, True), (star, sys.version_info >= (3, 11))):
            with self.subTest(text[-20:]):
                head = self.child({"src/c.py": text})
                plain, cached = self.both(head, [("src/a.py", ("tests.test_a",))] * 2, sha=head)
                want = [("" if ok else "dependency unknown: src/c.py cannot be parsed")] * 2
                self.assertEqual((plain, cached), (want, want))


# ---- proof_line --------------------------------------------------------------------------------------------------------
class ProofLineTest(unittest.TestCase):
    def test_lines(self):
        self.assertEqual(cp.proof_line("T9.py", "i1", A40, FP, ()), "PROOF T9.py i1 %s %s -" % (A40, FP))
        self.assertEqual(cp.proof_line("T9.py", "i1", B64, FP, (T1,)), "PROOF T9.py i1 %s %s %s" % (B64, FP, T1))
        self.assertEqual(cp.proof_line("T9.py", "i1", A40, FP, (T1, T2)), "PROOF T9.py i1 %s %s %s,%s" % (A40, FP, T1, T2))
        for ident in ("i" * 64, "a" + "." * 63, "0" + "_-" * 31 + "x", "A", "9"):  # 1 to 64 characters, the first not a dot
            self.assertEqual(cp.proof_line("T9.py", ident, A40, FP, ()), "PROOF T9.py %s %s %s -" % (ident, A40, FP))

    def test_what_the_record_command_would_refuse_is_refused(self):  # row 24
        good = ["T9.py", "i1", A40, FP, (T1,)]
        bad = [(0, S("T9.py")), (0, "T9.txt"), (0, "a b.py"), (0, ".py"), (0, None), (1, S("i1")), (1, ""), (1, "a b"), (1, "i" * 65),
               (1, U), (2, S(A40)), (2, "A" * 40), (2, "a" * 39), (2, "1" * 4301), (3, S(FP)), (3, "x" * 16), (4, [T1]), (4, T((T1,))),
               (4, (S(T1),)), (4, (T2, T1)), (4, (T1, T1)), (4, tuple("tests.test_a.C.test_m%d" % i for i in range(9))),
               (4, ("tests.test_a.C",)), (4, (T1 + U,)), (4, (5,)), (4, ("a,b",)), (4, None)]
        for i, value in bad:
            args = list(good)
            args[i] = value
            with self.subTest((i, str(value)[:20])):
                exact = type(value) in (str, tuple) and all(type(x) is str for x in (value if type(value) is tuple else ()))
                with self.assertRaisesRegex(cp._Refused, "proof_line arguments" if exact else "must be an exact"):
                    cp.proof_line(*args)
        self.assertEqual(cp.proof_line(*good), "PROOF T9.py i1 %s %s %s" % (A40, FP, T1))


# ---- rows 19-22: record ------------------------------------------------------------------------------------------------
class RecordTest(Base):
    def setUp(self):
        super().setUp()
        self.build()
        self.head = self.base
        self.logs = os.path.join(self.tmp, "logs")
        os.mkdir(self.logs)

    def line(self, ident="i1", sha=None, fp=None, tests="-", table="T9.py"):
        fp = fp or {"i1": FP1, "i2": FP2, "j1": FPJ}.get(ident, FP)
        return "PROOF %s %s %s %s %s" % (table, ident, sha or self.head, fp, tests)

    def log(self, *lines, name="ci.log", raw=None):
        path = os.path.join(self.logs, name)
        with open(path, "wb") as fh:
            fh.write(raw if raw is not None else ("\n".join(lines) + "\n").encode("utf-8"))
        return path

    def rec(self, *lines, head=None, log=None, raw=None):
        path = log or self.log(*lines, raw=raw)
        return self.main(["record", "--head", head or self.head, "--log", path])

    def read(self, rel=PROOF):
        with open(os.path.join(self.root, rel), "rb") as fh:
            return fh.read().decode("utf-8")

    def refused(self, code, out, err, needle=None):
        self.assertEqual(code, 1, (out, err))
        self.assertTrue(any(ln.startswith("ERROR ") for ln in out.splitlines()), out)
        if needle is not None:
            self.assertIn(needle, out)
        self.assertFalse(os.path.lexists(os.path.join(self.root, PDIR)), "something was written")
        self.assertEqual(self.status(), "")

    def test_proof_lines_with_and_without_a_timestamp_prefix_are_written_and_other_lines_ignored(self):  # rows 19, 21
        log = [" Run python -m tests.ci_mutants summary", "2026-12-04T10:11:12.1234567Z " + self.line("i1", tests=T1),
               "2026-12-04T10:11:12Z   i1: KILLED | 3.9 Ran 3 tests OK", self.line("i2", tests="%s,%s" % (T1, T2)),
               "2026-12-04T10:11:12.5Z another line", "xPROOF T9.py i1 not a proof line", "  " + self.line("i1", sha="b" * 40), ""]
        code, out, err = self.rec(*log)
        self.assertEqual((code, err), (0, ""), out)
        self.assertEqual(out, "record: wrote %s (2 ids)\n" % PROOF)
        self.assertEqual(self.read(),
                         HEADER + "PROOF = {\n"
                         '    "i1": ("%s", "5d6a52b8a1524f34", ("tests.test_a.C.test_x",)),\n' % self.head
                         + '    "i2": ("%s", "6d8037f050bf1651", ("tests.test_a.C.test_x", "tests.test_b.D.test_y")),\n' % self.head
                         + "}\n")
        self.assertEqual(cp.load_proofs(self.root, TABLE, KILL),
                         ({"i1": (self.head, FP1, (T1,)), "i2": (self.head, FP2, (T1, T2))}, []))

    def test_the_file_is_byte_exact_for_no_one_and_two_tests_and_sorted_by_id(self):  # row 21
        code, out, err = self.rec(self.line("i2", tests=T1), self.line("i1"))
        self.assertEqual(code, 0, out)
        self.assertEqual(self.read(), HEADER + "PROOF = {\n"
                         '    "i1": ("%s", "5d6a52b8a1524f34", ()),\n' % self.head
                         + '    "i2": ("%s", "6d8037f050bf1651", ("tests.test_a.C.test_x",)),\n' % self.head + "}\n")

    def test_crlf_lines_and_identical_repeats_are_accepted(self):  # rows 19, 20
        raw = ("%s\r\n%s\r\n%s\n" % (self.line("i1"), self.line("i1"), self.line("i2"))).encode("utf-8")
        code, out, err = self.rec(raw=raw)
        self.assertEqual(code, 0, out)
        self.assertEqual(sorted(cp.load_proofs(self.root, TABLE, KILL)[0]), ["i1", "i2"])

    def test_the_other_ids_proofs_are_kept_and_a_new_line_replaces_its_own(self):  # row 21
        self.assertEqual(self.rec(self.line("i1", tests=T1), self.line("i2"))[0], 0)
        old = self.head
        self.put("docs/note.txt", "y\n")
        self.put(PROOF, self.read())
        self.head = commit_all(self.root, "proofs")
        code, out, err = self.rec(self.line("i1", tests="-"))
        self.assertEqual(code, 0, out)
        self.assertEqual(cp.load_proofs(self.root, TABLE, KILL)[0], {"i1": (self.head, FP1, ()), "i2": (old, FP2, ())})
        self.assertEqual(self.read(), HEADER + "PROOF = {\n"
                         '    "i1": ("%s", "5d6a52b8a1524f34", ()),\n' % self.head
                         + '    "i2": ("%s", "6d8037f050bf1651", ()),\n' % old + "}\n")

    def test_a_head_that_is_an_older_commit_of_the_checkout_is_accepted(self):  # row 20
        old = self.head
        self.put("docs/note.txt", "y\n")
        commit_all(self.root, "later")
        code, out, err = self.rec(self.line("i1", sha=old), head=old)
        self.assertEqual(code, 0, out)
        self.assertEqual(cp.load_proofs(self.root, TABLE, KILL)[0], {"i1": (old, FP1, ())})

    def test_only_the_touched_tables_files_are_written(self):  # row 21
        self.put(PDIR + "/T8.py", "garbage = 1\n")
        self.put(PROOF, proof_text({"i2": (B64, FP2, ())}))
        self.head = commit_all(self.root, "proofs")
        code, out, err = self.rec(self.line("i1"))
        self.assertEqual(code, 0, out)
        self.assertEqual(self.read(PDIR + "/T8.py"), "garbage = 1\n")
        self.head = commit_all(self.root, "recorded")
        code, out, err = self.rec(self.line("i1"), self.line("j1", table="T8.py"))
        self.assertEqual(code, 1, out)  # T8's file is now read, and refused
        self.assertIn("ERROR proof %s/T8.py" % PDIR, out)

    def test_two_tables_in_one_log_write_two_files(self):  # row 19
        code, out, err = self.rec(self.line("i1"), self.line("j1", table="T8.py", tests="tests.test_b.D.test_y"))
        self.assertEqual((code, out), (0, "record: wrote %s/T8.py (1 ids)\nrecord: wrote %s (1 ids)\n" % (PDIR, PROOF)))
        self.assertEqual(cp.load_proofs(self.root, TABLE8, KILL8)[0], {"j1": (self.head, FPJ, ("tests.test_b.D.test_y",))})

    def test_lines_that_do_not_parse_or_disagree_refuse_everything(self):  # row 20
        good = self.line("i1")
        cases = [("a short line", "PROOF T9.py i1 nothing", "line 2"), ("PROOF alone", "PROOF", "line 2"),
                 ("a long line", good + " extra", "line 2"), ("a doubled space", good.replace("i1 ", "i1  "), "line 2"),
                 ("a tab", good.replace(" i1", "\ti1"), "line 2"), ("a word that starts with PROOF", "PROOFREAD me", "line 2"),
                 ("a lower-case sha", good.replace(self.head, self.head.upper()), "line 2"),
                 ("a 39 digit sha", self.line("i1", sha=self.head[:39]), "line 2"),
                 ("a sha of 4300 digits", self.line("i1", sha="1" * 4300), "line 2"),
                 ("a sha of 4301 digits", self.line("i1", sha="1" * 4301), "line 2"),
                 ("a sha with U+1FAE8", self.line("i1", sha=self.head[:39] + U), "line 2"),
                 ("a bad fingerprint", self.line("i1", fp="x" * 16), "line 2"), ("a bad table name", self.line("i1", table="T9.txt"), "line 2"),
                 ("a bad id", self.line("a b"), "line 2"), ("an id with U+1FAE8", self.line("i" + U), "line 2"), ("a bad tests list", self.line("i1", tests="a,b"), "line 2"),
                 ("unsorted tests", self.line("i1", tests="%s,%s" % (T2, T1)), "line 2"),
                 ("an empty test", self.line("i1", tests="%s," % T1), "line 2"),
                 ("tests with U+1FAE8", self.line("i1", tests=T1 + U), "line 2"),
                 ("the same id twice, different", self.line("i1", tests=T1), "i1")]
        for name, bad, needle in cases:
            with self.subTest(name):
                code, out, err = self.rec(good if name.startswith("the same") is False else good, bad)
                self.refused(code, out, err, needle)

    def test_content_that_disagrees_with_the_head_or_the_tables_refuses_everything(self):  # row 20
        cases = [("sha is not --head", self.line("i1", sha="c" * 40), "is not --head"),
                 ("an unknown table", self.line("i1", table="Nope.py"), "Nope.py"),
                 ("an id not in the table", self.line("zz"), "zz"),
                 ("a fingerprint that is not the current row's", self.line("i1", fp=FP2), "fingerprint"),
                 ("a test in a module that is not in KILL", self.line("i1", tests="tests.test_b.D.test_y"), "killing module")]
        for name, bad, needle in cases:
            with self.subTest(name):
                code, out, err = self.rec(self.line("i2"), bad)
                self.refused(code, out, err, needle)

    def test_every_problem_is_listed(self):  # row 20
        code, out, err = self.rec(self.line("i1", sha="c" * 40), self.line("zz"), "PROOF x")
        self.assertEqual(code, 1)
        self.assertEqual(len([ln for ln in out.splitlines() if ln.startswith("ERROR ")]), 3, out)

    def test_a_log_without_a_proof_line_is_refused(self):  # row 20
        for lines in ((), ("some text",), ("i1: KILLED | x",)):
            with self.subTest(lines):
                self.refused(*self.rec(*lines, raw=("\n".join(lines) + "\n").encode()), needle="no PROOF line")

    def test_the_head_must_be_a_commit_and_an_ancestor_of_the_checkout(self):  # row 20
        git(self.root, "checkout", "-q", "-b", "side")
        self.put("docs/note.txt", "side\n")
        side = commit_all(self.root, "side")
        git(self.root, "checkout", "-q", "main")
        self.put("docs/note.txt", "main\n")
        commit_all(self.root, "main")
        code, out, err = self.rec(self.line("i1", sha=side), head=side)
        self.refused(code, out, err, "ancestor")
        code, out, err = self.rec(self.line("i1", sha="1" * 40), head="1" * 40)
        self.refused(code, out, err, "not a commit")
        code, out, err = self.rec(self.line("i1", sha="1" * 64), head="1" * 64)  # a 64 digit head is valid grammar
        self.refused(code, out, err, "not a commit")

    def test_the_tree_must_be_clean(self):  # row 20
        for name, make in (("untracked", lambda: self.put("new.txt", "x\n")), ("modified", lambda: self.put("docs/note.txt", "z\n")),
                           ("staged", lambda: (self.put("docs/note.txt", "z\n"), git(self.root, "add", "docs/note.txt")))):
            with self.subTest(name):
                make()
                code, out, err = self.rec(self.line("i1"))
                self.assertEqual(code, 1)
                self.assertIn("not clean", out)
                self.assertFalse(os.path.lexists(os.path.join(self.root, PDIR)))
                git(self.root, "reset", "-q", "--hard")
                git(self.root, "clean", "-q", "-fd")

    def test_a_git_status_that_fails_is_refused(self):  # row 20
        real = cp._git

        def run(root, *args):
            return (7, b"") if args[:1] == ("status",) else real(root, *args)
        with mock.patch.object(cp, "_git", run):
            code, out, err = self.rec(self.line("i1"))
        self.refused(code, out, err, "ERROR tree: git status failed\n")

    def test_an_existing_proof_file_with_an_error_is_refused_whole(self):  # row 20: no prune; the stale id's refusal says how to leave
        for text in (proof_text({"gone": (A40, FP, ())}), "garbage = 1\n", proof_text({"i1": (A40, "x", ())})):
            with self.subTest(text[:20]):
                self.put(PROOF, text)
                self.head = commit_all(self.root, "proofs")
                code, out, err = self.rec(self.line("i1"))
                self.assertEqual(code, 1, out)
                self.assertIn("ERROR proof %s" % PROOF, out)
                if "gone" in text:
                    self.assertIn("ERROR proof %s id gone: not in the table (a stale proof: delete its line from %s, or the whole file)\n"
                                  % (PROOF, PROOF), out)
                self.assertEqual(self.read(), text)
                self.assertEqual(self.status(), "")

    def table_with(self, m, kill):
        self.put(TABLE, table_text(m, kill))
        self.head = commit_all(self.root, "table")

    def test_ids_outside_the_id_grammar_in_the_table_refuse_everything(self):  # rows 10, 20, 0a, 0b (F-20261205-ntxv): M and KILL keys
        row = M["i1"]
        shown = {'a"b': 'a"b', "\u00e9": "\\xe9", "a" * 65: "a" * 65, "1" * 4301: "1" * 80 + "...", U: "\\U0001fae8", "a\n": "a\\x0a", 5: "5",
                 None: "None", (1,): "(1,)"}
        tail = " is outside the id grammar (%s)" % ID_RULE
        for bad, text in shown.items():
            for member in ("M", "KILL", "both"):
                m = dict(M, **{bad: row}) if type(bad) is str else dict(M)
                kill = dict(KILL, **{bad: ("tests.test_a",)}) if type(bad) is str else dict(KILL)
                if type(bad) is not str:
                    m[bad], kill[bad] = row, ("tests.test_a",)
                if member == "M":
                    kill = dict(KILL)
                elif member == "KILL":
                    m = dict(M)
                with self.subTest(member, bad=text):
                    self.table_with(m, kill)
                    code, out, err = self.rec(self.line("i1"))
                    name = "KILL" if member == "KILL" else "M"
                    self.refused(code, out, err, "ERROR table %s: %s id %s%s\n" % (TABLE, name, text, tail))
                    self.assertEqual(out.count("\n"), 1, out)

    def test_a_kept_proof_with_an_id_outside_the_id_grammar_is_refused_not_written(self):  # rows 10, 20 (F-20261205-ntxv): the kept ids
        for bad, shown in (('a"b', 'a"b'), ("\u00e9", "\\xe9"), ("a b", "a b"), ("a" * 65, "a" * 65), (U, "\\U0001fae8")):
            with self.subTest(shown):
                text = proof_text({bad: (A40, FP, ()), "i2": (B64, FP2, ())})
                self.put(PROOF, text)
                self.head = commit_all(self.root, "proofs")
                code, out, err = self.rec(self.line("i1"))
                self.assertEqual(code, 1, (out, err))
                self.assertEqual(out, "ERROR proof %s id %s: not in the table (a stale proof: delete its line from %s, or the whole file)\n"
                                 % (PROOF, shown, PROOF))
                self.assertEqual(self.read(), text)
                self.assertEqual(self.status(), "")

    # -- F-20261205-ftfx (L4): the proof file is written to a temporary file and renamed over the target
    def tmp_name(self):
        return ".T9.py.%d.tmp" % os.getpid()

    def test_the_proof_file_is_written_to_a_temporary_file_and_renamed_over_the_target(self):  # row 21, L4
        self.assertEqual(self.rec(self.line("i2"))[0], 0)
        old = self.read()
        old_head = self.head
        self.head = commit_all(self.root, "recorded")
        pdir, seen = os.path.join(self.root, PDIR), []

        def between(stage):
            if stage == "rename":
                with open(os.path.join(pdir, self.tmp_name()), "rb") as fh:
                    seen.append((sorted(os.listdir(pdir)), self.read(), fh.read().decode("utf-8"),
                                 stat.S_IMODE(os.stat(os.path.join(pdir, self.tmp_name())).st_mode)))
        umask = os.umask(0o022)
        try:
            with mock.patch.object(cp, "_between", between):
                code, out, err = self.rec(self.line("i1"))
        finally:
            os.umask(umask)
        self.assertEqual((code, err), (0, ""), out)
        new = (HEADER + "PROOF = {\n" + '    "i1": ("%s", "5d6a52b8a1524f34", ()),\n' % self.head
               + '    "i2": ("%s", "6d8037f050bf1651", ()),\n' % old_head + "}\n")
        self.assertEqual(seen, [(sorted([self.tmp_name(), "T9.py"]), old, new, 0o644)])  # the target is whole until the rename
        self.assertEqual(os.listdir(pdir), ["T9.py"])
        self.assertEqual(self.read(), new)

    def interrupted(self, error, existing):
        """The proof file after a ``record`` of i1 that ``error`` interrupts between the write and the rename."""
        if existing:
            self.put(PROOF, proof_text({"i2": (B64, FP2, ())}))
            self.head = commit_all(self.root, "proofs")

        def between(stage):
            if stage == "rename":
                raise error
        with mock.patch.object(cp, "_between", between):
            self.assertRaises(type(error), self.rec, self.line("i1"))

    def test_an_interruption_before_the_rename_leaves_the_old_file_whole_and_no_stray_file(self):  # row 21, L4
        pdir = os.path.join(self.root, PDIR)
        for error in (KeyboardInterrupt(), RuntimeError("stop")):
            with self.subTest(type(error).__name__):
                self.interrupted(error, True)
                self.assertEqual(os.listdir(pdir), ["T9.py"])
                self.assertEqual(self.read(), proof_text({"i2": (B64, FP2, ())}))
                self.assertEqual(self.status(), "")

    def test_an_interruption_before_the_rename_leaves_no_proof_file_when_there_was_none(self):  # row 21, L4
        for error in (KeyboardInterrupt(), RuntimeError("stop")):
            with self.subTest(type(error).__name__):
                self.interrupted(error, False)
                self.assertEqual(os.listdir(os.path.join(self.root, PDIR)), [])
                self.assertEqual(self.status(), "")

    def test_a_temporary_file_left_by_an_earlier_run_is_not_followed_or_replaced(self):  # row 21, 23, L4
        outside = os.path.join(self.tmp, "outside.txt")
        with open(outside, "w", encoding="utf-8") as fh:
            fh.write("keep\n")
        for kind in ("a file", "a link"):
            with self.subTest(kind):
                path = os.path.join(self.root, PDIR, self.tmp_name())
                os.makedirs(os.path.dirname(path), exist_ok=True)
                if kind == "a file":
                    self.put(PDIR + "/" + self.tmp_name(), "left\n")
                else:
                    os.rename(path, path + ".away")
                    os.symlink(outside, path)
                self.head = commit_all(self.root, "leftover")
                code, out, err = self.rec(self.line("i1"))
                self.assertEqual(code, 1, (out, err))
                self.assertEqual(out, "ERROR proof %s: cannot create its temporary file (File exists)\n" % PROOF)
                self.assertFalse(os.path.lexists(os.path.join(self.root, PROOF)))
                with open(outside, encoding="utf-8") as fh:
                    self.assertEqual(fh.read(), "keep\n")

    def test_what_is_swapped_in_at_the_target_before_the_rename_is_replaced_not_written_through(self):  # row 23, L4
        alias = os.path.join(self.tmp, "alias.py")
        with open(alias, "w", encoding="utf-8") as fh:
            fh.write("keep\n")
        target = os.path.join(self.root, PROOF)
        for kind in ("a hard link", "a symbolic link"):
            with self.subTest(kind):
                reached = []

                def between(stage):
                    if stage == "rename":
                        reached.append(stage)
                        (os.link if kind == "a hard link" else os.symlink)(alias, target)
                with mock.patch.object(cp, "_between", between):
                    code, out, err = self.rec(self.line("i1"))
                self.assertEqual((reached, code, err), (["rename"], 0, ""), out)
                with open(alias, encoding="utf-8") as fh:
                    self.assertEqual(fh.read(), "keep\n")
                self.assertTrue(stat.S_ISREG(os.lstat(target).st_mode) and os.lstat(target).st_nlink == 1)
                self.assertEqual(sorted(cp.load_proofs(self.root, TABLE, KILL)[0]), ["i1"])
                os.unlink(target)
                self.head = commit_all(self.root, "next")

    def test_a_rename_that_fails_is_refused_and_leaves_no_stray_file(self):  # row 23, L4
        target = os.path.join(self.root, PROOF)

        def between(stage):
            if stage == "rename":
                os.mkdir(target)  # a directory comes to the target's name: a file cannot replace it
        with mock.patch.object(cp, "_between", between):
            code, out, err = self.rec(self.line("i1"))
        self.assertEqual(code, 1, (out, err))
        self.assertEqual(out, "ERROR proof %s: cannot be replaced (Is a directory)\n" % PROOF)
        self.assertEqual(os.listdir(os.path.join(self.root, PDIR)), ["T9.py"])  # only the directory that was swapped in

    def test_the_log_must_be_readable_utf8_and_not_too_large(self):  # rows 20, 23
        code, out, err = self.rec(raw=b"PROOF \xff\n")
        self.refused(code, out, err, "UTF-8")
        code, out, err = self.main(["record", "--head", self.head, "--log", os.path.join(self.logs, "absent.log")])
        self.refused(code, out, err, "ERROR log")
        with mock.patch.object(cp, "MAX_LOG_BYTES", 10):
            self.refused(*self.rec(self.line("i1")), needle="larger than")

    def test_the_log_may_be_a_relative_path(self):  # row 19
        self.log(self.line("i1"), name="rel.log")
        with mock.patch.object(os, "getcwd", return_value=self.logs):
            code, out, err = self.main(["record", "--head", self.head, "--log", "rel.log"])
        self.assertEqual(code, 0, (out, err))

    def test_a_log_that_is_a_proof_file_is_refused(self):  # row 23
        self.put(PROOF, proof_text({"i2": (A40, FP2, ())}))
        self.head = commit_all(self.root, "proofs")
        code, out, err = self.main(["record", "--head", self.head, "--log", os.path.join(self.root, PROOF)])
        self.assertEqual(code, 1, out)
        self.assertIn("proof file", out)
        self.assertEqual(self.status(), "")
        link = os.path.join(self.tmp, "rootlink")  # the same file reached through another spelling of the root
        os.symlink(self.root, link)
        code, out, err = self.main(["record", "--head", self.head, "--log", os.path.join(self.root, PROOF)], root=link)
        self.assertEqual(code, 1, out)
        self.assertIn("proof file", out)

    def test_a_hard_link_swapped_in_before_the_write_is_refused_and_not_written_through(self):  # row 23
        alias = os.path.join(self.tmp, "alias.py")
        with open(alias, "w", encoding="utf-8") as fh:
            fh.write("keep\n")

        def between(stage):
            if stage == "write":
                os.makedirs(os.path.join(self.root, PDIR), exist_ok=True)
                os.link(alias, os.path.join(self.root, PROOF))
        with mock.patch.object(cp, "_between", between):
            code, out, err = self.rec(self.line("i1"))
        self.assertEqual(code, 1, out)
        self.assertIn("more than one hard link", out)
        with open(alias, encoding="utf-8") as fh:
            self.assertEqual(fh.read(), "keep\n")

    def test_a_new_proof_file_has_mode_0644_and_a_shorter_rewrite_leaves_no_tail(self):  # row 21
        old = os.umask(0)
        try:
            self.assertEqual(self.rec(self.line("i1", tests=T1))[0], 0)
        finally:
            os.umask(old)
        self.assertEqual(stat.S_IMODE(os.stat(os.path.join(self.root, PROOF)).st_mode), 0o644)
        self.assertEqual(stat.S_IMODE(os.stat(os.path.join(self.root, PDIR)).st_mode), 0o755)
        long_text = self.read()
        self.head = commit_all(self.root, "recorded")
        self.assertEqual(self.rec(self.line("i1"))[0], 0)
        self.assertLess(len(self.read()), len(long_text))
        self.assertTrue(self.read().endswith('()),\n}\n'))

    def test_a_write_that_fails_is_refused(self):  # row 23
        real = os.fdopen

        class Full:
            def __init__(self, fd):
                self.fd = fd

            def __enter__(self):
                return self

            def __exit__(self, *exc):
                os.close(self.fd)

            def write(self, data):
                raise OSError(errno.ENOSPC, "No space left on device")
        with mock.patch.object(cp.os, "fdopen", lambda fd, mode: real(fd, mode) if mode == "rb" else Full(fd)):
            code, out, err = self.rec(self.line("i1"))
        self.assertEqual(code, 1, out)
        self.assertIn("cannot be written", out)
        self.assertEqual(os.listdir(os.path.join(self.root, PDIR)), [])  # the temporary file is gone, no proof file was made

    # -- row 22: the command line
    def test_arguments_that_are_not_the_grammar_exit_2_before_anything_is_read(self):
        log = os.path.join(self.logs, "never-read.log")  # absent: reading it would exit 1
        ok = ["record", "--head", self.head, "--log", log]
        cases = [("no command", []), ("unknown command", ["split"] + ok[1:]), ("the command alone", ["record"]),
                 ("unknown option", ok + ["--parts", "1"]), ("an option twice", ok + ["--head", self.head]),
                 ("--log twice", ok + ["--log", log]), ("missing value", ok[:-1]), ("missing --log", ok[:3]), ("missing --head", ok[:1] + ok[3:]),
                 ("head 39", ["record", "--head", "a" * 39, "--log", log]), ("head 41", ["record", "--head", "a" * 41, "--log", log]),
                 ("head 63", ["record", "--head", "a" * 63, "--log", log]), ("head 65", ["record", "--head", "a" * 65, "--log", log]),
                 ("head upper", ["record", "--head", "A" * 40, "--log", log]), ("head not hex", ["record", "--head", "g" * 40, "--log", log]),
                 ("head 4300 digits", ["record", "--head", "1" * 4300, "--log", log]),
                 ("head 4301 digits", ["record", "--head", "1" * 4301, "--log", log]),
                 ("head with U+1FAE8", ["record", "--head", "a" * 39 + U, "--log", log]),
                 ("head a ref", ["record", "--head", "HEAD", "--log", log]), ("an option as the value", ["record", "--head", "--log", log]),
                 ("a positional", ok + ["x"]), ("the option form --head=x", ["record", "--head=" + self.head, "--log", log]),
                 ("an empty log path", ["record", "--head", self.head, "--log", ""]),
                 ("a NUL in the log path", ["record", "--head", self.head, "--log", log + "\0x"]),
                 ("a log path that is not UTF-8", ["record", "--head", self.head, "--log", os.path.join(self.logs, "ci\udcff.log")])]
        for limit in INT_LIMITS:
            for name, argv in cases:
                with self.subTest(name, limit=limit), int_limit(limit):
                    code, out, err = self.main(argv)
                    self.assertEqual((code, out), (2, ""), err)
                    self.assertIn("ci_proofs: refused: ", err)
                    self.assertEqual(self.status(), "")
        self.assertEqual(self.main(ok)[0], 1)  # the same call with the grammar right reads the log and is refused as input

    def test_exact_types_of_main(self):  # row 24
        ok = ["record", "--head", self.head, "--log", self.log(self.line("i1"))]
        for name, argv, root in (("a tuple", tuple(ok), self.root), ("a list subclass", L(ok), self.root),
                                 ("an item subclass", ok[:1] + [S("--head")] + ok[2:], self.root), ("bytes", [b"record"], self.root),
                                 ("None", None, self.root), ("a root subclass", ok, S(self.root)), ("a root of bytes", ok, os.fsencode(self.root))):
            with self.subTest(name):
                out, err = io.StringIO(), io.StringIO()
                with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                    code = cp.main(argv, root=root)
                self.assertEqual((code, out.getvalue()), (2, ""))
                self.assertIn("ci_proofs: refused: ", err.getvalue())
        self.assertFalse(os.path.lexists(os.path.join(self.root, PDIR)))
        self.assertEqual(self.main(ok)[0], 0)

    def test_python_dash_m_runs_the_command_and_refuses_arguments(self):  # rows 22, 25
        for python in INTERPRETERS:
            for argv, code in (([], 2), (["record", "--head", "x", "--log", "y"], 2), (["nope"], 2)):
                with self.subTest((python, argv)):
                    p = subprocess.run([python, "-m", "tests.ci_proofs"] + argv, cwd=REPO, stdin=subprocess.DEVNULL,
                                       stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"))
                    self.assertEqual(p.returncode, code, p.stderr)
                    self.assertIn(b"ci_proofs: refused: ", p.stderr)

    # -- CImut T1 survivor round: the refusal messages (exact text written by hand) and the branches of record that no test reached
    def test_the_refused_arguments_say_what_is_wrong(self):  # row 22: exit 2, the exact message
        usage = "usage: python -m tests.ci_proofs record --head SHA --log FILE"
        h, log = self.head, "ci.log"
        ok = ["record", "--head", h, "--log", log]
        head_msg = "--head needs the full lowercase hex commit sha (40 or 64 digits), got "
        cases = [("no command", [], usage), ("unknown command", ["split"] + ok[1:], "unknown command split; " + usage),
                 ("unknown option", ok + ["--parts", "1"], "unknown argument --parts; " + usage),
                 ("unknown first option", ["record", "--parts", "1"], "unknown argument --parts; " + usage),
                 ("--head twice", ok + ["--head", h], "--head given twice; " + usage),
                 ("--log twice", ok + ["--log", log], "--log given twice; " + usage),
                 ("a missing value", ok[:-1], "--log needs a value; " + usage),
                 ("missing --log", ok[:3], "--head and --log are both required; " + usage),
                 ("missing --head", ok[:1] + ok[3:], "--head and --log are both required; " + usage),
                 ("head 39", ["record", "--head", "a" * 39, "--log", log], head_msg + "a" * 39),
                 ("head 4301 digits", ["record", "--head", "1" * 4301, "--log", log], head_msg + "1" * 80 + "..."),
                 ("head with U+1FAE8", ["record", "--head", "a" * 39 + U, "--log", log], head_msg + "a" * 39 + "\\U0001fae8"),
                 ("an empty log path", ["record", "--head", h, "--log", ""], "--log needs a file path, got "),
                 ("a NUL in the log path", ["record", "--head", h, "--log", "ci.log\0x"], "--log needs a file path, got ci.log\\x00x"),
                 ("a log path that is not UTF-8", ["record", "--head", h, "--log", "ci\udcff.log"],
                  "--log must be valid UTF-8 text without a NUL byte, got ci\\udcff.log")]
        for name, argv, message in cases:
            with self.subTest(name):
                self.assertEqual(self.main(argv), (2, "", "ci_proofs: refused: %s\n" % message))

    def test_the_exact_type_refusals_of_main_name_the_type(self):  # row 24: the exact message
        ok = ["record", "--head", self.head, "--log", "ci.log"]
        base = " must be an exact %s (a subclass or another type is refused), got type %s\n"
        for name, argv, root, text in (
                ("a tuple", tuple(ok), self.root, "argv" + base % ("list of exact str", "tuple")),
                ("a list subclass", L(ok), self.root, "argv" + base % ("list of exact str", "L")),
                ("an item subclass", ok[:1] + [S("--head")] + ok[2:], self.root, "argv" + base % ("list of exact str", "list")),
                ("None", None, self.root, "argv" + base % ("list of exact str", "NoneType")),
                ("a root subclass", ok, S(self.root), "root" + base % ("str", "S"))):
            with self.subTest(name):
                out, err = io.StringIO(), io.StringIO()
                with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                    code = cp.main(argv, root=root)
                self.assertEqual((code, out.getvalue(), err.getvalue()), (2, "", "ci_proofs: refused: " + text))

    def test_a_line_that_starts_with_PROOF_and_is_not_of_the_grammar_is_refused_for_that_reason_only(self):  # row 20
        good = self.line("i1")
        gram = "ERROR log line 2: not a PROOF line of the grammar (PROOF <table> <id> <sha> <fingerprint> <tests>)\n"
        for name, bad in (("another first word", "PROOFS" + good[5:]), ("a bad table name", self.line("i1", table="T9.txt")),
                          ("a bad id", self.line("a/b")), ("an upper-case sha", self.line("i1", sha=self.head.upper())),
                          ("a bad fingerprint", self.line("i1", fp="x" * 16)), ("a bad tests list", self.line("i1", tests="a,b")),
                          ("unsorted tests", self.line("i1", tests="%s,%s" % (T2, T1))), ("too few fields", "PROOF T9.py i1")):
            with self.subTest(name):
                code, out, err = self.rec(good, bad)
                self.refused(code, out, err)
                self.assertEqual(out, gram)

    def test_a_timestamp_that_is_not_at_the_start_of_the_line_is_no_prefix(self):  # row 19
        stamp = "2026-12-04T10:11:12.1234567Z "
        code, out, err = self.rec(self.line("i2"), "x " + stamp + self.line("i1"), " " + stamp + self.line("i1"))
        self.assertEqual((code, out, err), (0, "record: wrote %s (1 ids)\n" % PROOF, ""))
        self.assertEqual(cp.load_proofs(self.root, TABLE, KILL), ({"i2": (self.head, FP2, ())}, []))

    def test_the_errors_of_several_lines_come_in_the_order_of_table_and_id(self):  # row 20
        row = "the row changed since the proof run"
        code, out, err = self.rec(self.line("i2", fp=FP1), self.line("i1", fp=FP2), self.line("j1", table="T8.py", fp=FP1))
        self.refused(code, out, err)
        self.assertEqual(out, "".join("ERROR table .strict-delivery/mutants/%s id %s: fingerprint is not the current row's (%s)\n" % (t, i, row)
                                      for t, i in (("T8.py", "j1"), ("T9.py", "i1"), ("T9.py", "i2"))))

    def test_a_table_that_is_not_tracked_is_refused_for_that_reason(self):  # row 20
        code, out, err = self.rec(self.line("i2"), self.line("i1", table="Nope.py"))
        self.refused(code, out, err)
        self.assertEqual(out, "ERROR table .strict-delivery/mutants/Nope.py: is not a tracked table at HEAD\n")

    def test_a_tracked_table_that_is_absent_from_the_work_tree_is_refused_for_that_reason(self):  # row 20: skip-worktree hides it from status
        git(self.root, "update-index", "--skip-worktree", TABLE)
        os.rename(os.path.join(self.root, TABLE), os.path.join(self.tmp, "away.py"))
        code, out, err = self.rec(self.line("i1"))
        self.refused(code, out, err)
        self.assertEqual(out, "ERROR table %s: does not exist\n" % TABLE)

    def test_a_table_that_is_not_the_assignments_of_m_and_kill_is_refused_with_its_reason(self):  # row 20
        m, kill = "M = %r\n" % (M,), "KILL = %r\n" % (KILL,)
        for name, text, why in (("M missing", kill, "M is missing"), ("KILL missing", m, "KILL is missing"),
                                ("both missing", "GUARD = 1\n", "M is missing"), ("M a list", "M = [1]\n" + kill, "M must be a dict"),
                                ("KILL a list", m + "KILL = []\n", "KILL must be a dict"),
                                ("a statement that is no assignment of the three", "x = 1\n",
                                 "only the literal assignment of M, KILL, GUARD is allowed (found Assign)")):
            with self.subTest(name):
                self.table_with_text(text)
                code, out, err = self.rec(self.line("i1"))
                self.refused(code, out, err)
                self.assertEqual(out, "ERROR table %s: %s\n" % (TABLE, why))

    def table_with_text(self, text):
        self.put(TABLE, text)
        self.head = commit_all(self.root, "table")

    def test_a_table_may_assign_guard(self):  # row 20: M, KILL and GUARD are the three names a table may assign
        self.table_with_text(table_text(M, KILL) + "GUARD = ('i1',)\n")
        code, out, err = self.rec(self.line("i1"))
        self.assertEqual((code, out, err), (0, "record: wrote %s (1 ids)\n" % PROOF, ""))

    def test_a_row_or_kill_entry_that_is_not_readable_is_refused_for_that_reason(self):  # rows 4, 10, 20
        row = M["i1"]
        why = "ERROR table %s id i1: not an id of the table with a readable row and KILL tuple\n" % TABLE
        for name, m, kill in (("a 2-tuple row", dict(M, i1=row[:2]), KILL), ("a 4-tuple row", dict(M, i1=row + ("x",)), KILL),
                              ("a row with an int", dict(M, i1=(row[0], 1, row[2])), KILL), ("a list row", dict(M, i1=list(row)), KILL),
                              ("a list KILL entry", M, dict(KILL, i1=["tests.test_a"])),
                              ("a KILL entry with an int", M, dict(KILL, i1=("tests.test_a", 5))),
                              ("no KILL entry", M, {"i2": KILL["i2"]}), ("no row", {"i2": M["i2"]}, KILL)):
            with self.subTest(name):
                self.table_with(m, kill)
                code, out, err = self.rec(self.line("i1"))
                self.refused(code, out, err)
                self.assertEqual(out, why)
        self.table_with(M, KILL)
        code, out, err = self.rec(self.line("zz"))
        self.refused(code, out, err)
        self.assertEqual(out, "ERROR table %s id zz: not an id of the table with a readable row and KILL tuple\n" % TABLE)

    def test_kill_entries_of_other_ids_that_are_no_tuples_of_str_do_not_stop_a_record(self):  # rows 4, 21
        self.table_with(M, dict(KILL, i3=["tests.test_a"], i4=("tests.test_a", 5), i5=5))
        code, out, err = self.rec(self.line("i1"))
        self.assertEqual((code, out, err), (0, "record: wrote %s (1 ids)\n" % PROOF, ""))
        self.assertEqual(cp.load_proofs(self.root, TABLE, KILL), ({"i1": (self.head, FP1, ())}, []))

    def test_a_tracked_file_list_that_git_cannot_give_is_refused(self):  # row 20
        real = cp._git

        def run(root, *args):
            return (7, b"") if args[:1] == ("ls-files",) else real(root, *args)
        with mock.patch.object(cp, "_git", run):
            code, out, err = self.rec(self.line("i1"))
        self.refused(code, out, err)
        self.assertEqual(out, "ERROR tree: git ls-files failed\n")

    def test_a_log_that_is_absent_says_so(self):  # rows 20, 23
        with mock.patch.object(os, "getcwd", return_value=self.logs):
            code, out, err = self.main(["record", "--head", self.head, "--log", "absent.log"])
        self.refused(code, out, err)
        self.assertEqual(out, "ERROR log absent.log: does not exist\n")

    def test_a_log_of_more_than_one_mebibyte_is_read_up_to_64_mebibytes(self):  # row 23: the log limit
        self.assertEqual(cp.MAX_LOG_BYTES, 64 << 20)
        raw = (self.line("i1") + "\n" + " " * ((1 << 20) + 1) + "\n").encode("utf-8")
        code, out, err = self.rec(raw=raw)
        self.assertEqual((code, out, err), (0, "record: wrote %s (1 ids)\n" % PROOF, ""))

    def test_the_log_is_a_proof_file_only_when_device_and_inode_are_the_same(self):  # row 23
        self.put(PROOF, proof_text({"i2": (A40, FP2, ())}))
        self.head = commit_all(self.root, "proofs")
        real = os.stat

        def other_device(path, *args, **kwargs):
            st = real(path, *args, **kwargs)
            if kwargs.get("dir_fd") is None:
                return st
            fields = list(st)[:10]
            fields[2] += 1  # st_dev of the entries of the proof directory: another device, the same inode number
            return os.stat_result(fields)
        with mock.patch.object(os, "stat", other_device):
            code, out, err = self.main(["record", "--head", self.head, "--log", os.path.join(self.root, PROOF)])
        self.assertEqual(code, 1)
        self.assertEqual(self.status(), "")
        self.assertEqual(out, "ERROR log line 1: not a PROOF line of the grammar (PROOF <table> <id> <sha> <fingerprint> <tests>)\n")

    def test_a_link_in_the_proof_directory_to_the_log_is_not_the_log(self):  # row 23: the entries are looked at, not followed
        log = self.log("placeholder")
        os.makedirs(os.path.join(self.root, PDIR))
        os.symlink(log, os.path.join(self.root, PDIR, "link.py"))
        self.head = commit_all(self.root, "a link to the log")
        self.log(self.line("i1"))  # the same file (same inode), now holding the proof line
        code, out, err = self.main(["record", "--head", self.head, "--log", log])
        self.assertEqual((code, out, err), (0, "record: wrote %s (1 ids)\n" % PROOF, ""))

    def test_a_relative_root_is_made_absolute_before_anything_runs(self):  # row 22
        log = self.log(self.line("i1"))
        start = os.getcwd()
        self.addCleanup(os.chdir, start)
        os.chdir(self.tmp)

        def elsewhere(stage):
            if stage == "log":
                os.chdir(self.logs)
        with mock.patch.object(cp, "_between", elsewhere):
            code, out, err = self.main(["record", "--head", self.head, "--log", log], root=os.path.relpath(self.root, self.tmp))
        self.assertEqual((code, out, err), (0, "record: wrote %s (1 ids)\n" % PROOF, ""))


# ---- row 23: the generated path matrices -------------------------------------------------------------------------------
STATES = ("absent", "regular", "directory", "symlink_in", "symlink_out", "fifo", "non_utf8_name")
MOMENTS = ("check", "swap")
LOG_TEXT = "PROOF T9.py i1 %s %s -\n"


def matrix(roles, moments, unbuildable):
    """(members, filtered): the full product role x state x moment; ``unbuildable(role, state, moment)`` names a reason or ''."""
    members, filtered = [], []
    for role, state, moment in itertools.product(roles, STATES, moments):
        why = unbuildable(role, state, moment)
        (filtered if why else members).append((role, state, moment))
    assert len(members) + len(filtered) == len(roles) * len(STATES) * len(moments)
    return members, filtered


class PathMatrixTest(Base):
    """Every path role x file state x moment, the full products. A member that cannot be built is filtered with its reason:
    the name of a fixed path cannot be non-UTF-8, and an argument is fixed before the run (no swap to a new name)."""

    def fresh(self):
        """A new repository and a case directory: ``outside`` (outside the root; holds the targets a link could lead to),
        ``inside`` (next to the logs), ``away`` (where a replaced path is moved)."""
        self.build()
        self.head = self.base
        Base.count += 1
        self.case = os.path.join(self.tmp, "case%d" % Base.count)
        for name in ("", "outside", "inside", "away", "outside/odir"):
            os.mkdir(os.path.join(self.case, name) if name else self.case)
        self.outside = os.path.join(self.case, "outside")
        self.put("target.txt", "sentinel\n", self.outside)
        self.src_before = sorted(os.listdir(os.path.join(self.root, "src")))
        self.moved = 0

    def move_away(self, path):
        if os.path.lexists(path):
            self.moved += 1
            os.rename(path, os.path.join(self.case, "away", "m%d" % self.moved))

    def place(self, path, state, kind, content=b"", link_in=None, link_out=None):
        """The state at ``path`` (``kind`` is "file" or "dir": what the role normally is); what is there moves away first."""
        self.move_away(path)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        if state == "regular":
            with open(path, "wb") as fh:
                fh.write(content)
        elif state == "directory":
            os.mkdir(path)
            if kind == "file":
                self.put("x", "x\n", path)
        elif state == "symlink_in":
            os.symlink(link_in or os.path.join(self.root, "src" if kind == "dir" else "src/c.py"), path)
        elif state == "symlink_out":
            os.symlink(link_out or os.path.join(self.outside, "odir" if kind == "dir" else "target.txt"), path)
        elif state == "fifo":
            os.mkfifo(path)

    def assert_nothing_followed(self, where):
        with open(os.path.join(self.outside, "target.txt"), encoding="utf-8") as fh:
            self.assertEqual(fh.read(), "sentinel\n", where)
        self.assertEqual(os.listdir(os.path.join(self.outside, "odir")), [], where)
        self.assertEqual(sorted(os.listdir(os.path.join(self.root, "src"))), self.src_before, where)
        with open(os.path.join(self.root, "src/c.py"), encoding="utf-8") as fh:
            self.assertEqual(fh.read(), "X = 1\n", where)

    ROLES = (("proof file", PROOF, "file"), ("proof directory", PDIR, "dir"), ("strict directory", ".strict-delivery", "dir"))
    NORMAL = {"proof file": ("absent", "regular"), "proof directory": ("absent", "directory"), "strict directory": ("directory",)}

    NEEDLE = {("file", "directory"): "is not a regular file", ("file", "fifo"): "is not a regular file",
              ("file", "symlink_in"): "is a symbolic link", ("file", "symlink_out"): "is a symbolic link",
              ("dir", "regular"): "not a directory", ("dir", "fifo"): "not a directory",
              ("dir", "symlink_in"): "symbolic link", ("dir", "symlink_out"): "symbolic link"}

    def fixed_name(self, role, state, moment):
        return "the name of this path is fixed by the grammar: it cannot be non-UTF-8" if state == "non_utf8_name" else ""

    def role(self, name):
        return [r for r in self.ROLES if r[0] == name][0]

    # -- the reader: the open is the check, so the moment does not split
    def test_load_proofs_matrix(self):
        members, filtered = matrix([r[0] for r in self.ROLES], ("check",), self.fixed_name)
        self.assertEqual(len(filtered), 3)
        good = proof_text({"i1": (A40, FP1, ())})
        for name, state, moment in members:
            _, rel, kind = self.role(name)
            where = (name, state)
            with self.subTest(where):
                self.fresh()
                self.put("target.txt", good, self.outside)  # a followed link would read valid proofs
                path = os.path.join(self.root, rel)
                self.place(path, state, kind, good.encode())
                result = within(lambda: cp.load_proofs(self.root, TABLE, KILL))
                if name == "proof file" and state == "regular":
                    self.assertEqual(result, ({"i1": (A40, FP1, ())}, []))
                elif state == "absent" or (kind == "dir" and state == "directory"):
                    self.assertEqual(result, ({}, []))  # nothing there, or a directory without the proof file
                else:
                    self.assertEqual(result[0], {})
                    self.assertEqual(len(result[1]), 1, result)
                    self.assertTrue(result[1][0].startswith("ERROR proof %s: " % PROOF), result)
                    self.assertIn(self.NEEDLE[(kind, state)], result[1][0])
                    if kind == "dir":
                        self.assertIn(os.path.basename(rel) + " is ", result[1][0])
                self.assertEqual(os.listdir(os.path.join(self.outside, "odir")), [])

    # -- the writer (record): role x state x moment
    def test_record_write_matrix(self):
        members, filtered = matrix([r[0] for r in self.ROLES], MOMENTS, self.fixed_name)
        self.assertEqual(len(filtered), 6)
        for name, state, moment in members:
            _, rel, kind = self.role(name)
            where = (name, state, moment)
            normal = state in self.NORMAL[name]
            with self.subTest(where):
                self.fresh()
                path = os.path.join(self.root, rel)
                existing = {}
                swap = []
                if moment == "swap":
                    swap.append(lambda: self.place(path, state, kind, b"garbage = 1\n"))
                elif name == "proof file" and state == "regular":
                    existing = {"i2": (B64, FP2, ())}
                    self.put(rel, proof_text(existing))
                elif name == "proof directory" and state == "directory":
                    os.mkdir(path)
                elif not normal:
                    self.place(path, state, kind, b"garbage = 1\n")
                self.head = commit_all(self.root, "state")
                log = os.path.join(self.case, "inside", "ci.log")
                with open(log, "w", encoding="utf-8") as fh:
                    fh.write(LOG_TEXT % (self.head, FP1))

                def between(stage):
                    if stage == "write" and swap:
                        swap.pop()()
                with mock.patch.object(cp, "_between", between):
                    code, out, err = within(lambda: self.main(["record", "--head", self.head, "--log", log]))
                self.assertEqual(swap, [], "the seam was not reached")
                self.assert_nothing_followed(where)
                if normal:
                    self.assertEqual((code, err), (0, ""), out)
                    existing["i1"] = (self.head, FP1, ())
                    self.assertEqual(cp.load_proofs(self.root, TABLE, KILL), (existing, []), where)
                else:
                    self.assertEqual(code, 1, (out, err))
                    self.assertTrue(any(ln.startswith("ERROR ") for ln in out.splitlines()), out)
                    if moment == "swap":
                        needle = ("cannot be opened for writing" if kind == "file" else "a parent directory is absent" if state == "absent"
                                  else self.NEEDLE[(kind, state)])
                        self.assertIn(needle, out)
                    elif name != "strict directory":
                        self.assertIn(self.NEEDLE[(kind, state)], out)

    # -- the writer (record), F-20261205-g5f2: the temporary file role x state x {check, swap at the rename stage}, and the
    # three roles above swapped at the rename stage (the temporary file is then written; the parent directories are swapped
    # under it). The product is the full one; the expected verdict of every member is written here by hand, from the rules:
    # an existing or leftover entry at the temporary file's name is refused ("File exists", O_EXCL, nothing followed); what is
    # swapped in under the temporary file's name is renamed (never followed), so the target then is what was swapped in; a
    # directory cannot replace a file and a file cannot replace a directory ("cannot be replaced"); a parent directory that is
    # swapped away is not looked up again (the write goes to the directory that was open), so the new path stays as it is.
    TEMP_ROLE = ("temporary file", ".strict-delivery/mutant-proofs/.T9.py.%d.tmp" % os.getpid(), "file")
    RENAME_MOMENTS = ("check", "rename")
    EXISTS = "cannot create its temporary file (File exists)"
    GONE = "cannot be replaced (No such file or directory)"
    ISDIR = "cannot be replaced (Is a directory)"
    NOTDIR = "cannot be replaced (Not a directory)"
    RENAME_EXPECT = {
        # (role, state, moment): "written" (the proof file holds the record), "refused: <reason>", "elsewhere" (exit 0, the proof
        # file is not at its path: it was written into the directory that was swapped away), "swapped <kind>" (exit 0, the
        # target is what was swapped in, a kind of entry the reader refuses)
        ("temporary file", "absent", "check"): "written",
        ("temporary file", "regular", "check"): "refused: " + EXISTS,
        ("temporary file", "directory", "check"): "refused: " + EXISTS,
        ("temporary file", "symlink_in", "check"): "refused: " + EXISTS,
        ("temporary file", "symlink_out", "check"): "refused: " + EXISTS,
        ("temporary file", "fifo", "check"): "refused: " + EXISTS,
        ("temporary file", "absent", "rename"): "refused: " + GONE,
        ("temporary file", "regular", "rename"): "swapped regular",
        ("temporary file", "directory", "rename"): "swapped directory",
        ("temporary file", "symlink_in", "rename"): "swapped symlink",
        ("temporary file", "symlink_out", "rename"): "swapped symlink",
        ("temporary file", "fifo", "rename"): "swapped fifo",
        ("proof file", "absent", "rename"): "written",
        ("proof file", "regular", "rename"): "written",
        ("proof file", "directory", "rename"): "refused: " + ISDIR,
        ("proof file", "symlink_in", "rename"): "written",
        ("proof file", "symlink_out", "rename"): "written",
        ("proof file", "fifo", "rename"): "written",
        ("proof directory", "absent", "rename"): "elsewhere",
        ("proof directory", "regular", "rename"): "elsewhere",
        ("proof directory", "directory", "rename"): "elsewhere",
        ("proof directory", "symlink_in", "rename"): "elsewhere",
        ("proof directory", "symlink_out", "rename"): "elsewhere",
        ("proof directory", "fifo", "rename"): "elsewhere",
        ("strict directory", "absent", "rename"): "elsewhere",
        ("strict directory", "regular", "rename"): "elsewhere",
        ("strict directory", "directory", "rename"): "elsewhere",
        ("strict directory", "symlink_in", "rename"): "elsewhere",
        ("strict directory", "symlink_out", "rename"): "elsewhere",
        ("strict directory", "fifo", "rename"): "elsewhere",
    }

    def rename_unbuildable(self, role, state, moment):
        if state == "non_utf8_name":
            return "the name of this path is fixed by the grammar: it cannot be non-UTF-8"
        if role != "temporary file" and moment == "check":
            return "covered by test_record_write_matrix (the moments check and swap)"
        return ""

    def rename_outcome(self, code, out):
        target = os.path.join(self.root, PROOF)
        if code == 1:
            lines = [ln for ln in out.splitlines() if ln.startswith("ERROR ")]
            self.assertEqual(len(lines), 1, out)
            prefix = "ERROR proof %s: " % PROOF
            self.assertTrue(lines[0].startswith(prefix), lines)
            return "refused: " + lines[0][len(prefix):]
        self.assertEqual(code, 0, out)
        if not os.path.lexists(target):
            return "elsewhere"
        mode = os.lstat(target).st_mode
        if stat.S_ISREG(mode) and os.lstat(target).st_nlink == 1 and cp.load_proofs(self.root, TABLE, KILL)[1] == []:
            return "written"
        return "swapped " + ("symlink" if stat.S_ISLNK(mode) else "directory" if stat.S_ISDIR(mode) else
                             "fifo" if stat.S_ISFIFO(mode) else "regular")

    def test_record_temporary_file_and_rename_stage_matrix(self):  # row 23 (F-20261205-g5f2)
        roles = [self.TEMP_ROLE[0]] + [r[0] for r in self.ROLES]
        members, filtered = matrix(roles, self.RENAME_MOMENTS, self.rename_unbuildable)
        self.assertEqual((len(members), len(filtered)), (len(self.RENAME_EXPECT), 56 - len(self.RENAME_EXPECT)))
        self.assertEqual(sorted(members), sorted(self.RENAME_EXPECT))
        for cell in members:
            name, state, moment = cell
            _, rel, kind = self.TEMP_ROLE if name == self.TEMP_ROLE[0] else self.role(name)
            with self.subTest(cell):
                self.fresh()
                path = os.path.join(self.root, rel)
                swap = []
                if moment == "rename":
                    swap.append(lambda: self.place(path, state, kind, b"garbage = 1\n"))
                elif state != "absent":
                    self.place(path, state, kind, b"garbage = 1\n")
                self.head = commit_all(self.root, "state")
                log = os.path.join(self.case, "inside", "ci.log")
                with open(log, "w", encoding="utf-8") as fh:
                    fh.write(LOG_TEXT % (self.head, FP1))

                def between(stage):
                    if stage == "rename" and swap:
                        swap.pop()()
                with mock.patch.object(cp, "_between", between):
                    code, out, err = within(lambda: self.main(["record", "--head", self.head, "--log", log]))
                self.assertEqual(err, "")
                if moment == "rename":
                    self.assertEqual(swap, [], "the seam was not reached")
                self.assert_nothing_followed(cell)
                self.assertEqual(self.rename_outcome(code, out), self.RENAME_EXPECT[cell], (out, err))
                if moment == "rename" and name in ("proof directory", "strict directory") and state == "absent":
                    self.assertFalse(os.path.lexists(os.path.join(self.root, PDIR if name != "strict directory" else ".strict-delivery")))

    # -- the log: role x state x moment
    LOG_ROLES = ("log file", "log parent")

    def log_unbuildable(self, role, state, moment):
        if state == "non_utf8_name" and moment == "swap":
            return "the log path is an argument, fixed before the run: it cannot change to a non-UTF-8 name afterwards"
        return ""

    def log_build(self, role, state, text):
        """The state of the log file (or of its parent directory); the links lead to places that hold a valid log."""
        logdir = os.path.join(self.case, "logs")
        for folder in (os.path.join(self.case, "inside", "logs"), os.path.join(self.outside, "logs")):
            os.makedirs(folder, exist_ok=True)
            self.put("ci.log", text, folder)
        self.put("real.log", text, os.path.join(self.case, "inside"))
        self.put("real.log", text, self.outside)
        if role == "log file":
            self.place(os.path.join(logdir, "ci.log"), state, "file", text.encode(), os.path.join(self.case, "inside", "real.log"),
                       os.path.join(self.outside, "real.log"))
        elif state == "directory":
            self.move_away(logdir)
            os.mkdir(logdir)
            self.put("ci.log", text, logdir)
        else:
            self.place(logdir, state, "dir", b"x", os.path.join(self.case, "inside", "logs"), os.path.join(self.outside, "logs"))

    def test_log_matrix(self):
        members, filtered = matrix(self.LOG_ROLES, MOMENTS, self.log_unbuildable)
        self.assertEqual(len(filtered), 2)
        for role, state, moment in members:
            where = (role, state, moment)
            with self.subTest(where):
                self.fresh()
                text = LOG_TEXT % (self.head, FP1)
                if state == "non_utf8_name":
                    arg = os.path.join(self.case, "logs", "ci\udcff.log") if role == "log file" else os.path.join(self.case, "logs\udcff", "ci.log")
                else:
                    arg = os.path.join(self.case, "logs", "ci.log")
                seam = []
                if moment == "swap":
                    self.log_build(role, "regular" if role == "log file" else "directory", text)
                    seam.append(lambda: self.log_build(role, state, text))
                elif state != "non_utf8_name":
                    self.log_build(role, state, text)

                def between(stage):
                    if stage == "log" and seam:
                        seam.pop()()
                with mock.patch.object(cp, "_between", between):
                    code, out, err = within(lambda: self.main(["record", "--head", self.head, "--log", arg]))
                self.assertEqual(seam, [], "the seam was not reached" if state != "non_utf8_name" else "")
                self.assert_nothing_followed(where)
                if (role, state) in (("log file", "regular"), ("log parent", "directory")):
                    self.assertEqual((code, err), (0, ""), out)
                    self.assertEqual(cp.load_proofs(self.root, TABLE, KILL)[0], {"i1": (self.head, FP1, ())})
                elif state == "non_utf8_name":
                    self.assertEqual((code, out), (2, ""), err)
                    self.assertIn("UTF-8", err)
                else:
                    self.assertEqual(code, 1, (out, err))
                    self.assertTrue(any(ln.startswith("ERROR log ") for ln in out.splitlines()), out)
                    self.assertFalse(os.path.lexists(os.path.join(self.root, PDIR)))


if __name__ == "__main__":
    unittest.main()
