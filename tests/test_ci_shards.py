"""Tests of Task CI1 (input-domain table task-CI1-domain.md: rows S, M, H, R, W2 and W4 here; the other W rows are pins in
test_self_adoption). Every test calls ``tests.ci_shards.main`` on the real tests directory or on a fixture tree, or runs
``python -m tests.ci_shards``. Expected values are written by hand from the table; M1's oracle is stdlib discover."""
import contextlib
import functools
import io
import itertools
import os
import pathlib
import re
import signal
import subprocess
import sys
import tempfile
import unicodedata
import unittest
from unittest import mock

from tests import ci_shards
from tests import test_self_adoption as sa
from tests.helpers import within

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TESTS = os.path.join(REPO, "tests")
PASSING = "import unittest\n\n\nclass T(unittest.TestCase):\n    def test_a(self):\n        self.assertTrue(True)\n"
COUNTER = itertools.count()
NESTED = "CISHARDS_TEST_NESTED"  # set in the child of a real command-line test (see CommandLineTest.cli)
# the 93 files tests/test*.py at 94fe5e3 (the start of Task CImut.T5), hand-copied from ls
HEAD_MODULES = frozenset([
    "test_argparse_text", "test_batch", "test_breakdown_c", "test_breakdown_d", "test_breakdown", "test_checkpoints_lib",
    "test_ci_changes", "test_ci_mutants", "test_ci_shards", "test_cites_lib", "test_cites_perf", "test_claims_cli",
    "test_claims_lib", "test_cleanup_lib", "test_config", "test_context_cli", "test_context_lib", "test_context_load_text",
    "test_context_registry", "test_continue_cli", "test_decisions_cli", "test_decisions_lib", "test_detect",
    "test_dispatch_lib", "test_docs_links", "test_drift_cli", "test_drift_lib", "test_evidence_lib", "test_findings_cli",
    "test_findings_lib", "test_fold_table", "test_gate_checkpoint", "test_gate_cites", "test_gate_claims",
    "test_gate_cleanup", "test_gate_context", "test_gate_decisions", "test_gate_dispatch", "test_gate_drift_rows",
    "test_gate_drift", "test_gate_evidence", "test_gate_index", "test_gate_register", "test_gate_schema",
    "test_gate_streams_rows", "test_gate_streams", "test_githooks", "test_gitinfo", "test_helpers_fixture",
    "test_hook_agent", "test_hook_edit", "test_hook_entry", "test_hook_session_start", "test_hookio", "test_ids",
    "test_index", "test_loopstats_command", "test_loopstats", "test_managed", "test_merge_lib", "test_migrations",
    "test_nested_selection", "test_playbook_drift", "test_playbook", "test_plugin_manifest", "test_print_table",
    "test_profiles", "test_program_cli", "test_program_merged", "test_program_rows_c", "test_program_rows_c2",
    "test_program_rows_d", "test_program_rows", "test_program_schemas", "test_programs_lib", "test_prompt_blocks",
    "test_prompt_learnings", "test_questions_cli", "test_receipt_cli", "test_receipts_lib", "test_result", "test_run_all",
    "test_schema_lib", "test_self_adoption", "test_session_store", "test_shellscan", "test_skill", "test_store",
    "test_templates", "test_tipread", "test_transcript", "test_worktrees", "test_yamlsub"])


def real_modules():
    """The module names at the top of tests/, by a hand-written filter (M1's second oracle)."""
    return sorted(n[:-3] for n in os.listdir(TESTS) if re.fullmatch(r"test[A-Za-z0-9_]*\.py", n))


def sized(size):
    """A passing test module of exactly ``size`` bytes."""
    body = PASSING
    assert size >= len(body)
    return body + "#" * (size - len(body) - 1) + "\n"


def no_workers(package, parent, groups):
    """The worker seam of the tests that expect the in-process run: a call fails the test's exit code at once (a wrong default
    of --workers would otherwise start real workers on the real tests directory)."""
    return 97


class FixtureCase(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = tmp.name
        self.new_root()

    def new_root(self):
        """A fresh empty fixture root under a package name not used before (modules are cached by name)."""
        self.package = "cishardsfx%d" % next(COUNTER)
        self.root = os.path.join(self.tmp, self.package)
        os.mkdir(self.root)
        self.addCleanup(self.forget, self.package)

    @staticmethod
    def forget(package):
        for name in [n for n in sys.modules if n == package or n.startswith(package + ".")]:
            del sys.modules[name]

    def tree(self, files, init=True):
        """Write ``files`` ({name: text}) under the fixture root; the package gets an __init__.py."""
        if init:
            self.write("__init__.py", "")
        for name, text in files.items():
            self.write(name, text)
        return self.root

    def write(self, rel, text):
        path = os.path.join(self.root, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)

    def call(self, argv, root=None, run=None):
        """(exit code, stdout, stderr, recorded run calls) of main(); by default run() is recorded, not executed."""
        calls = []

        def record(package, parent, names):
            calls.append((package, parent, list(names)))
            return 0
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = ci_shards.main(argv, root=self.root if root is None else root, run=run or record, run_parallel=no_workers)
        return code, out.getvalue(), err.getvalue(), calls

    def call_workers(self, argv, root=None):
        """(exit code, stdout, stderr, recorded run calls, recorded worker calls) of main(), neither runner executed."""
        calls, groups = [], []

        def record(package, parent, names):
            calls.append((package, parent, list(names)))
            return 0

        def record_workers(package, parent, grouped):
            groups.append((package, parent, [list(g) for g in grouped]))
            return 0
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = ci_shards.main(argv, root=self.root if root is None else root, run=record, run_parallel=record_workers)
        return code, out.getvalue(), err.getvalue(), calls, groups

    def shard_of(self, count, index, root=None):
        code, out, err, calls = self.call(["--shards", str(count), "--index", str(index)], root)
        self.assertEqual((code, err), (0, ""), out)
        self.assertEqual(len(calls), 1)
        return calls[0][2], out

    def refused(self, argv, root=None, message=None):
        code, out, err, calls = self.call(argv, root)
        self.assertEqual((code, out, calls), (2, "", []), (argv, err))
        self.assertTrue(err.startswith("ci_shards: refused: "), err)
        self.assertEqual(err.count("\n"), 1, err)
        if message is not None:
            self.assertIn(message, err)
        return err


class ShardCountTest(FixtureCase):
    def test_workflow_value_on_real_tree(self):  # S1
        names = real_modules()
        got = []
        for k in range(1, 6):
            code, out, err, calls = self.call(["--shards", "5", "--index", str(k)], TESTS)
            self.assertEqual((code, err), (0, ""))
            self.assertEqual(len(calls), 1)
            self.assertEqual(calls[0][0:2], ("tests", REPO))
            self.assertTrue(calls[0][2])
            got.append(calls[0][2])
        self.assertEqual(sorted(m for shard in got for m in shard), names)

    def test_default_root_is_the_tests_directory(self):  # S1: the CLI has no path; main() without root reads tests/
        calls = []
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = ci_shards.main(["--shards", "1", "--index", "1"], run=lambda p, parent, names: calls.append(names) or 0,
                                  run_parallel=no_workers)
        self.assertEqual((code, calls), (0, [real_modules()]))

    def test_partition_for_every_count_up_to_ten(self):  # S2
        names = real_modules()
        for n in range(1, 11):
            shards = []
            for k in range(1, n + 1):
                code, out, err, calls = self.call(["--shards", str(n), "--index", str(k)], TESTS)
                self.assertEqual((code, err), (0, ""), (n, k))
                shards.append(calls[0][2])
            flat = [m for s in shards for m in s]
            self.assertTrue(all(shards), (n, shards))  # none empty
            self.assertEqual(len(flat), len(set(flat)), n)  # pairwise disjoint
            self.assertEqual(sorted(flat), names, n)  # union is the whole set

    def test_bad_shard_counts(self):  # S3: Arabic-indic digit five has str.isdigit() true and int() accepts it
        bad = ["0", "-1", "+5", " 5", "5 ", "5\n", "5.0", "0x5", "٥", "", "05", "1000000", "5_0", "--index"]
        for text in bad:
            self.refused(["--shards", text, "--index", "1"], TESTS, "--shards needs a whole number from 1 to 999999")
        self.assertEqual("٥".isdigit(), True)

    def test_more_shards_than_modules(self):  # S4
        self.tree({"test_a.py": PASSING, "test_b.py": PASSING, "test_c.py": PASSING})
        self.refused(["--shards", "4", "--index", "1"], message="--shards 4 asks for more shards than the 3 test modules")
        for k in (1, 2, 3):
            shard, _ = self.shard_of(3, k)
            self.assertEqual(len(shard), 1)  # the boundary: one module per shard, none empty
        code, out, err, calls = self.call(["--shards", "3", "--index", "3"])
        self.assertEqual(code, 0)

    def test_numeric_text_of_4300_and_4301_digits(self):  # S5: both interpreters; int() of that text is never reached
        errs = {}
        for digits in (4300, 4301):
            text = "9" * digits
            errs[digits] = (self.refused(["--shards", text, "--index", "1"], TESTS),
                            self.refused(["--shards", "5", "--index", text], TESTS))
        shown = "'" + "9" * 80 + "...'"
        want_n = ("ci_shards: refused: --shards needs a whole number from 1 to 999999 (ASCII digits, no sign, no leading "
                  "zero), got %s\n" % shown)
        want_k = want_n.replace("--shards needs", "--index needs")
        for digits in (4300, 4301):
            self.assertEqual(errs[digits], (want_n, want_k))
        text = "9" * 4301
        for k in ("1", text):
            self.assertEqual(self.call(["--shards", text, "--index", k], TESTS)[0], 2)

    def test_shard_index(self):  # S6
        self.tree({"test_a.py": PASSING, "test_b.py": PASSING, "test_c.py": PASSING})
        for k in (1, 2, 3):
            self.assertEqual(self.call(["--shards", "3", "--index", str(k)])[0], 0)
        for text in ("0", "4", "-1", "x", "1.0", "١", "", "+1", " 1"):
            self.refused(["--shards", "3", "--index", text], message="--index")
        self.refused(["--shards", "3"], message="--index is required")
        self.refused(["--shards", "3", "--index"], message="--index needs a value")
        self.refused(["--index", "1"], message="--shards is required")
        self.refused(["--shards", "3", "--index", "4"], message="--index 4 is past --shards 3")

    def test_arguments(self):  # S7, H5, H7: no path option exists
        self.tree({"test_a.py": PASSING, "test_b.py": PASSING})
        base = ["--shards", "2", "--index", "1"]
        for argv in (["--bogus"], base + ["--bogus", "x"], base + ["--root", self.root], ["--root", self.root] + base,
                     base + ["--shards", "2"], base + ["--index", "1"], base + ["extra"], ["extra"] + base,
                     ["--shards=2", "--index=1"], ["--shards", "--index", "1"], [], ["--SHARDS", "2", "--index", "1"],
                     ["--shard", "2", "--index", "1"], ["-h"], ["--help"]):
            self.refused(argv)
        self.refused(base + ["--root", self.root], message="unknown argument '--root'")
        self.refused(base + ["--shards", "2"], message="--shards given twice")
        self.assertEqual(self.call(base)[0], 0)
        self.assertEqual(self.call(["--index", "1", "--shards", "2"])[0], 0)


class ModuleSetTest(FixtureCase):
    def test_module_set_equals_stdlib_discover(self):  # M1: the oracles are discover itself and a listdir filter
        import unittest as ut
        found = set()

        def walk(suite):
            for item in suite:
                if isinstance(item, ut.TestSuite):
                    walk(item)
                elif type(item).__module__ == "unittest.loader":  # an import failure: the module name is the test name
                    found.add(item._testMethodName.split(".")[-1])
                else:
                    found.add(type(item).__module__.split(".")[-1])
        walk(ut.TestLoader().discover(TESTS, top_level_dir=REPO))
        names = real_modules()
        self.assertEqual(sorted(found), names)
        for n in range(1, 8):
            flat = [m for k in range(1, n + 1) for m in self.call(["--shards", str(n), "--index", str(k)], TESTS)[3][0][2]]
            self.assertEqual(sorted(flat), names)  # each module in exactly one shard
        self.assertIn("test_ci_shards", names)
        self.assertNotIn("ci_shards", names)  # the runner itself, helpers and the like are not test modules

    def test_new_module_gets_the_size_weight(self):  # M2: 1500 bytes per second, at least 1
        self.tree({"test_zzz_new.py": sized(1500 * 7 + 5), "test_zzz_tiny.py": PASSING, "test_hookio.py": PASSING})  # CImut T5: 1700 became 1500
        shard, out = self.shard_of(1, 1)
        self.assertEqual(shard, ["test_hookio", "test_zzz_new", "test_zzz_tiny"])
        self.assertEqual(out.splitlines()[0], "ci_shards: shard 1 of 1: 3 modules, weight %d" % (7 + 1 + 1))

    def test_table_entry_without_a_file_is_ignored(self):  # M3
        self.tree({"test_hookio.py": PASSING, "test_yamlsub.py": PASSING})
        shard, out = self.shard_of(1, 1)
        self.assertEqual(shard, ["test_hookio", "test_yamlsub"])
        self.assertEqual(out.splitlines()[0], "ci_shards: shard 1 of 1: 2 modules, weight 4")  # 1 + 3 seconds, by table (CI2b.5, edited on purpose)

    def test_test_file_inside_a_package(self):  # M4
        cases = {"fixtures/test_a.py": "fixtures/__init__.py", "fixtures/deep/more/test_b.py": "fixtures/deep/more/__init__.py"}
        cases["pkg/test.py"] = "pkg/__init__.py"  # matches test*.py as well
        for rel, init in cases.items():
            with self.subTest(rel):
                self.new_root()
                self.tree({"test_ok.py": PASSING})
                self.write("fixtures/__init__.py", "")
                self.write("fixtures/deep/__init__.py", "")
                self.write(init, "")
                self.write(rel, PASSING)
                self.refused(["--shards", "1", "--index", "1"], message="'%s' sits inside a package" % rel)

    def test_directories_discover_does_not_enter(self):  # M4: no __init__.py, so discover loads nothing there; they are not refused
        self.tree({"test_ok.py": PASSING})
        self.write("data/test_c.py", PASSING)
        self.write("fixtures/__init__.py", "")
        self.write("fixtures/data.txt", "x")
        self.write("__pycache__/test_ok.cpython-39.pyc", "x")
        shard, _ = self.shard_of(1, 1)
        self.assertEqual(shard, ["test_ok"])

    def test_package_that_is_a_symlink(self):  # M4, H4: discover follows a symlinked package
        self.tree({"test_ok.py": PASSING})
        real = os.path.join(self.tmp, "elsewhere")
        os.makedirs(real)
        for name in ("__init__.py", "test_far.py"):
            with open(os.path.join(real, name), "w") as fh:
                fh.write("")
        os.symlink(real, os.path.join(self.root, "linked"))
        self.refused(["--shards", "1", "--index", "1"], message="is a symbolic link")

    def test_names_that_are_not_ascii_test_modules(self):  # M5
        for name in ("test-x.py", "testé.py", "test x.py", "test.x.py", "test٥.py"):
            with self.subTest(name):
                self.new_root()
                self.tree({"test_ok.py": PASSING})
                self.write(name, PASSING)
                self.refused(["--shards", "1", "--index", "1"], message="is not named test[A-Za-z0-9_]*.py in ASCII")

    def test_names_that_are_test_modules(self):  # M5: the boundary, accepted (discover loads these too)
        self.tree({"test.py": PASSING, "test9.py": PASSING, "testX_y.py": PASSING, "test_ok.py": PASSING,
                   "helpers.py": PASSING, "tests.py": PASSING, "ci_shards.py": PASSING, "test_x.pyc": "", "Test_y.py": PASSING})
        shard, _ = self.shard_of(1, 1)
        self.assertEqual(shard, ["test", "test9", "testX_y", "test_ok", "tests"])

    def test_code_point_whose_category_differs_by_unicode_version(self):  # M6 (PC1): U+1E030, new in Unicode 15.0
        c = chr(0x1E030)
        newer = sys.version_info >= (3, 12)  # 3.9 has Unicode 13.0 (Cn, not an identifier), 3.13 has 15.1 (Lm, an identifier)
        self.assertEqual(unicodedata.category(c), "Lm" if newer else "Cn")
        self.assertEqual(("test" + c).isidentifier(), newer)
        name = "test" + c + ".py"
        try:
            self.tree({"test_ok.py": PASSING})
            self.write(name, PASSING)
        except OSError as err:  # pragma: no cover
            self.skipTest("this filesystem refuses the name: %s" % err)
        self.refused(["--shards", "1", "--index", "1"], message="is not named test[A-Za-z0-9_]*.py in ASCII")

    def test_split_is_pinned_and_independent_of_creation_order(self):  # M7: weights from the table, worked by hand
        # Task CImut.T5 (edited on purpose, new table): 258 gate_streams, 208 gate_streams_rows, 127 githooks, 110 gitinfo, 103
        # index, 1 hookio: s1=258; s2=208; s3=127; gitinfo to s3 (237); index to s2 (311); hookio to s3 (238 < 258 < 311)
        names = ["test_gate_streams", "test_gate_streams_rows", "test_gitinfo", "test_githooks", "test_index", "test_hookio"]
        for order in (names, list(reversed(names))):
            self.new_root()
            self.tree({n + ".py": PASSING for n in order})
            want = [["test_gate_streams"], ["test_gate_streams_rows", "test_index"],
                    ["test_githooks", "test_gitinfo", "test_hookio"]]
            self.assertEqual([self.shard_of(3, k)[0] for k in (1, 2, 3)], want)
            self.assertEqual(self.shard_of(3, 3)[1].splitlines()[:4],
                             ["ci_shards: shard 3 of 3: 3 modules, weight 238", "  %s.test_githooks" % self.package,
                              "  %s.test_gitinfo" % self.package, "  %s.test_hookio" % self.package])

    def test_equal_weights_break_by_name(self):  # M7: four modules of weight 1 (table 0 s), two shards
        # Task CI2b.5 (edited on purpose): the table has four 0 s modules now (test_batch and test_breakdown are 1 s)
        self.tree({n + ".py": PASSING for n in ("test_transcript", "test_migrations", "test_playbook_drift", "test_nested_selection")})
        self.assertEqual([self.shard_of(2, k)[0] for k in (1, 2)],
                         [["test_migrations", "test_playbook_drift"], ["test_nested_selection", "test_transcript"]])

    def test_real_tree_split_is_the_hand_computed_greedy_split(self):  # M7 on the real tree, N=2: the two heavy modules apart
        a, b = (self.shard_of(2, k, TESTS)[0] for k in (1, 2))
        # Task 3b.3 merged with Task 3b.2-F part 2a (the literal was stale: a module outside the table weighs file size // 1500, and
        # test_bashpolicy.py (409961 bytes, 273) and test_hook_bash.py (230483 bytes, 153) grew with the merge): 376 gate_checkpoint,
        # the heaviest module of the table, opens shard 1; 359 self_adoption goes to the empty shard 2; 273 bashpolicy to the lighter
        # (359 against 376): shard 2 (632); 258 gate_streams to the lighter (376 against 632): shard 1 (634); 227 drift_lib to the
        # lighter (634 against 632): shard 2 (859); 215 questions_cli to the lighter (634 against 859): shard 1 (849); 208
        # gate_streams_rows to the lighter (849 against 859): shard 1 (1057), the one assertion that moved (it was shard 2 before
        # the merge); then 176 gate_cleanup shard 2 (1035).
        # Task 3b.3 batch (tests/test_hook_bash.py, 230483 bytes, weight 153, split by class into test_hook_bash.py 86622 bytes,
        # 57; test_hook_bash_actors.py 48416 bytes, 32; test_hook_bash_rules.py 88534 bytes, 59; tests/hook_bash_support.py is no
        # test module: ci_shards lists only test*.py; test_bashpolicy.py is 410172 bytes, still 273): the three new modules weigh
        # less than 176, so the seven assertions below hold as before and none moved. The steps go on to the new modules: 127
        # githooks to the lighter (1035 against 1057): shard 2 (1162); 125 ci_mutants shard 1 (1182); 123 helpers_fixture shard 2
        # (1285); 110 gitinfo shard 1 (1292); 103 index shard 2 (1388); 103 run_all shard 1 (1395); 97 argparse_text shard 2 (1485);
        # 92 ci_proofs (139K bytes, outside the table) shard 1 (1487); 83 findings_cli shard 2 (1568); 83 gate_evidence shard 1
        # (1570); 79 release (outside the table) shard 2 (1647); 75 shellscan shard 1 (1645); 74 cleanup_lib shard 1 (1719); 66
        # gate_drift_rows shard 2 (1713); 66 hook_agent shard 2 (1779); 64 gate_register shard 1 (1783); 64 programs_lib shard 2
        # (1843); 61 decisions_cli shard 1 (1844); 59 hook_bash_rules shard 2 (1902); 57 hook_bash shard 1 (1901); 57 tipread shard 1
        # (1958); 56 gate_dispatch shard 2 (1958); 53 gate_claims shard 1 (2011); 53 hook_edit shard 2 (2011); 51 gate_decisions
        # shard 1 (2062); 46 claims_cli shard 2 (2057); 44 gate_drift shard 2 (2101); 39 program_rows shard 1 (2101); 34 drift_cli
        # shard 1 (2135); 32 hook_bash_actors shard 2 (2133)
        # Task 3b.3 fix round 2 (F-20261210-yk69, -c9e9, -s3k4, -qdry, -imfa): test_bashpolicy.py grew to 430497 bytes (286) and
        # test_hook_bash_rules.py to 92455 (61); tests/basemover_cases.py is no test module. Walked by hand, heaviest first, to the
        # lighter shard (a tie to shard 1): 376 gate_checkpoint shard 1 (376); 359 self_adoption shard 2 (359); 287 bashpolicy (the
        # file is 431615 bytes) to the lighter (359 against 376): shard 2 (646); 258 gate_streams shard 1 (634); 227 drift_lib to the
        # lighter (634 against 646): shard 1 (861), the first assertion that moved (it was shard 2); 215 questions_cli shard 2 (861),
        # moved; 208 gate_streams_rows to the lighter (861 against 861, a tie to shard 1): shard 1 (1069), as before; then 176
        # gate_cleanup shard 2 (1037). The seven assertions keep their modules; two name the other shard now (nothing dropped or
        # loosened).
        self.assertIn("test_gate_checkpoint", a)
        self.assertIn("test_self_adoption", b)
        self.assertIn("test_bashpolicy", b)
        self.assertIn("test_gate_streams", a)
        self.assertIn("test_drift_lib", a)
        self.assertIn("test_questions_cli", b)
        self.assertIn("test_gate_streams_rows", a)
        # FR-1 round 3 (F-20261206-uv6i; edited on purpose, a cross-stream literal of stream ci, Task CImut.T5): tests/test_init.py was split by
        # class, and test_init (137900 bytes), test_init_reviews (97817) and test_init_migrate (83574) are not in the table, so each weighs its size
        # // 1500 (91, 65, 55); the table is a measurement of two named CI runs and takes no entry for them. The walk goes on from 1317 against 1290
        # (97 argparse_text to shard 1): 92 ci_proofs to shard 2 (1317 against 1290); 91 test_init to shard 1 (1317 against 1382); 83 findings_cli
        # to 2, 83 gate_evidence to 1, 79 release to 2, 75 shellscan to 1, 74 cleanup_lib to 2, 66 docmove to 1, 66 gate_drift_rows to 2, 66 hook_agent
        # to 1 (1698 against 1684); 65 test_init_reviews to shard 2 (1698 against 1684); 64 gate_register to 1, 64 programs_lib to 2, 61 decisions_cli
        # to 1, 57 tipread to 2, 56 gate_dispatch to 1 (1879 against 1870); 55 test_init_migrate to shard 2 (1879 against 1870)
        # Merge of origin/main fdb1f20 (#59 config FR-1) into the 3b.3 batch, which also holds Task 3b.2-F part 2c: both sides moved
        # the walk, so the literal is recomputed once for the merged tree (the two walks above name the two parent trees). The head
        # tree's weights: test_bashpolicy.py 466641 bytes (311); outside the table, ci_proofs 92, release 79, hook_bash 58 (87576
        # bytes), hook_bash_rules 63 (95513), hook_bash_actors 32 (48416), and from main init 91 (137831), init_reviews 65, init_migrate
        # 55, docmove 66 (100460), doctor 41 (62985). Walked by hand, heaviest first, to the lighter shard (a tie to shard 1): 376
        # gate_checkpoint shard 1 (376); 359 self_adoption shard 2 (359); 311 bashpolicy to the lighter (359 against 376): shard 2
        # (670); 258 gate_streams shard 1 (634); 227 drift_lib to the lighter (634 against 670): shard 1 (861); 215 questions_cli
        # shard 2 (885); 208 gate_streams_rows to the lighter (861 against 885): shard 1 (1069); 176 gate_cleanup shard 2 (1061);
        # 127 githooks shard 2 (1188); 125 ci_mutants shard 1 (1194); 123 helpers_fixture shard 2 (1311); 110 gitinfo shard 1
        # (1304); 103 index shard 1 (1407); 103 run_all shard 2 (1414); 97 argparse_text shard 1 (1504); 92 ci_proofs shard 2 (1506);
        # 91 init shard 1 (1595); 83 findings_cli shard 2 (1589); 83 gate_evidence shard 2 (1672); 79 release shard 1 (1674); 75
        # shellscan shard 2 (1747); 74 cleanup_lib shard 1 (1748); 66 docmove shard 2 (1813); 66 gate_drift_rows shard 1 (1814); 66
        # hook_agent shard 2 (1879); 65 init_reviews to the lighter (1814 against 1879): shard 1 (1879);
        # 64 gate_register, a tie (1879 against 1879) to shard 1 (1943); 64 programs_lib shard 2 (1943); 63 hook_bash_rules, a tie
        # (1943 against 1943) to shard 1 (2006); 61 decisions_cli shard 2 (2004); 58 hook_bash shard 2 (2062); 57 tipread shard 1 (2063); 56 gate_dispatch
        # shard 2 (2118); 55 init_migrate to the lighter (2063 against 2118): shard 1 (2118). The seven
        # assertions above keep the shards they had at 8fa72b1; of main's three, test_init stays in shard 1 and test_init_reviews and
        # test_init_migrate, which main's walk put in shard 2, are in shard 1 now (the only assertions that moved; none dropped or
        # loosened).
        # Task 3b.3 narrowing round A (F-20261210-jtu6, -fbra, -84kc): test_bashpolicy.py grew to 486112 bytes (324) and
        # test_hook_bash_rules.py to 97572 (65); every other weight is as above. Walked by hand, heaviest first, to the lighter
        # shard (a tie to shard 1): 376 gate_checkpoint shard 1 (376); 359 self_adoption shard 2 (359); 324 bashpolicy to the lighter
        # (359 against 376): shard 2 (683); 258 gate_streams shard 1 (634); 227 drift_lib to the lighter (634 against 683): shard 1
        # (861); 215 questions_cli shard 2 (898); 208 gate_streams_rows to the lighter (861 against 898): shard 1 (1069); 176
        # gate_cleanup shard 2 (1074); 127 githooks shard 1 (1196); 125 ci_mutants shard 2 (1199); 123 helpers_fixture shard 1 (1319);
        # 110 gitinfo shard 2 (1309); 103 index shard 2 (1412); 103 run_all shard 1 (1422); 97 argparse_text shard 2 (1509); 92
        # ci_proofs shard 1 (1514); 91 init to the lighter (1509 against 1514): shard 2 (1600); 83 findings_cli shard 1 (1597); 83
        # gate_evidence shard 1 (1680); 79 release shard 2 (1679); 75 shellscan shard 2 (1754); 74 cleanup_lib shard 1 (1754); 66
        # docmove, a tie, shard 1 (1820); 66 gate_drift_rows shard 2 (1820); 66 hook_agent, a tie, shard 1 (1886); 65 init_reviews
        # shard 2 (1885); 65 hook_bash_rules shard 2 (1950); 64 gate_register shard 1 (1950); 64 programs_lib, a tie, shard 1 (2014);
        # 61 decisions_cli shard 2 (2011); 58 hook_bash shard 2 (2069); 57 tipread shard 1 (2071); 56 gate_dispatch shard 2 (2125); 55
        # init_migrate shard 1 (2126). The seven assertions above keep their shards; of main's three, test_init and test_init_reviews
        # moved to shard 2 and test_init_migrate stays in shard 1 (the assertions name them now; none dropped or loosened).
        # Task 3b.3 narrowing round B (F-20261210-gey3 and the new tests of delta review 3A F-D): test_bashpolicy.py grew to 492732 bytes
        # (328); every other weight is as above. Walked by hand, heaviest first, to the lighter shard (a tie to shard 1): 376
        # gate_checkpoint shard 1 (376); 359 self_adoption shard 2 (359); 328 bashpolicy to the lighter (359 against 376): shard 2 (687);
        # 258 gate_streams shard 1 (634); 227 drift_lib to the lighter (634 against 687): shard 1 (861); 215 questions_cli shard 2 (902);
        # 208 gate_streams_rows to the lighter (861 against 902): shard 1 (1069); 176 gate_cleanup shard 2 (1078); 127 githooks shard 1
        # (1196); 125 ci_mutants shard 2 (1203); 123 helpers_fixture shard 1 (1319); 110 gitinfo shard 2 (1313); 103 index shard 2
        # (1416); 103 run_all shard 1 (1422); 97 argparse_text shard 2 (1513); 92 ci_proofs shard 1 (1514); 91 init shard 2 (1604); 83
        # findings_cli shard 1 (1597); 83 gate_evidence shard 1 (1680); 79 release shard 2 (1683); 75 shellscan shard 1 (1755); 74
        # cleanup_lib shard 2 (1757); 66 docmove shard 1 (1821); 66 gate_drift_rows shard 2 (1823); 66 hook_agent shard 1 (1887); 65
        # hook_bash_rules shard 2 (1888); 65 init_reviews shard 1 (1952); 64 gate_register shard 2 (1952); 64 programs_lib shard 1 (2016);
        # 61 decisions_cli shard 2 (2013); 58 hook_bash shard 2 (2071); 57 tipread shard 1 (2073); 56 gate_dispatch shard 2 (2127); 55
        # init_migrate shard 1 (2128). One assertion moved: test_init_reviews names shard 1 now (it was shard 2); the other nine keep
        # their shards (none dropped or loosened).
        # Task 3b.2-F narrowing (killing tests, hk18/kill) and Task 3b.3 part 1c-A (hk18/gh-a) merged: test_bashpolicy.py and
        # test_hook_bash_rules.py both grew (497670 bytes, 331; 129021 bytes, 86), so neither side's hand walk holds on the merged
        # tree (the kill side had test_init a, test_init_reviews a, test_init_migrate b; the gh side b, b, a). The split was
        # recomputed on the merged tree with the splitter's own functions (tests/ci_shards.py list_modules, weight, split; N=2) by
        # the hooks controller 18 (scratch shards.py, output in stream-hooks-18-log.md): loads 2735 and 2734; the seven assertions
        # above hold; the three below are its result, the same three assertion lines as both sides (none dropped or loosened).
        # Task 3b.3 part 1c-B (hk19/gm and hk19/ga) and Task 3b.2-F narrowing eq with the wc8r pins (hk19/eq), merged by the hooks
        # controller 19: each side walked its own tree (gm: b, a, a; ga: b, a, b; eq: a, a, b for test_init, test_init_reviews,
        # test_init_migrate). On the merged tree test_bashpolicy.py is 520356 bytes (346) and test_hook_bash_rules.py 182313 (121); the
        # split was recomputed there with the splitter's own functions (tests/ci_shards.py list_modules, weight, split; N=2; scratch
        # shards.py, output in stream-hooks-19-log.md): loads 2760 and 2759; the seven assertions above hold; the three below are its
        # result (test_init b, test_init_reviews b, test_init_migrate b), the same three assertion lines (none dropped or loosened).
        # Fix round 4, groups B and S merged (hk20/fxb test_hook_bash_rules.py, hk20/fxs test_bashpolicy.py): the split recomputed on
        # the merged tree with the splitter's own functions (scratch shards.py, N=2; stream-hooks-20-log.md): loads 2766 and
        # 2766; the seven assertions above hold; test_init b, test_init_reviews a, test_init_migrate a: two assertion lines name the
        # other shard now (S moved test_init_reviews, the merge moves test_init_migrate), none dropped or loosened.
        # Fix round 5 (F-20261212-7hkt, hk21/sur): test_bashpolicy.py is 532560 bytes (355) and test_hook_bash_rules.py 198873 (132);
        # the split recomputed with the splitter's own functions (scratch shards.py, N=2): the seven assertions above hold,
        # test_init b, test_init_reviews a, test_init_migrate b: the last assertion names the other shard, none dropped or loosened.
        # Final-review fix round 1 (hk22-fr F1-F5), children hk22/fa, hk22/fb and hk22/fc merged: test_bashpolicy.py is 544538 bytes
        # (363) and test_hook_bash_rules.py 214606 (143); the split recomputed on the merged tree with the splitter's own functions
        # (scratch shards.py, N=2): loads 2779 and 2779; the seven assertions above hold; test_init b, test_init_reviews a,
        # test_init_migrate b. No assertion line names another shard than before (the merge of fa and fb alone, at loads 2777 and
        # 2777, gave test_init_migrate a; fc's additions move it back); none dropped or loosened.
        # Final-review fix round 2 (hk22-rv1 RV1-1 to RV1-4, child hk22/fd): test_bashpolicy.py is 553799 bytes (369) and
        # test_hook_bash_rules.py 218120 (145); the split recomputed with the splitter's own functions (scratch shards.py, N=2):
        # loads 2783 and 2783; the seven assertions above hold; test_init b, test_init_reviews a, test_init_migrate a: the last
        # assertion names the other shard again (as at 2777 and 2777), none dropped or loosened.
        # Narrowing round of the final loop (F-20261213-aqp2 and -rr4v, child hk23/fe): test_bashpolicy.py is 558150 bytes (372) and
        # test_hook_bash_rules.py 221057 (147); the split recomputed with the splitter's own functions (scratch shards.py, N=2):
        # loads 2786 and 2785; the seven assertions above hold; test_init b, test_init_reviews a, test_init_migrate b: the last
        # assertion names the other shard again (as in fix round 5), none dropped or loosened.
        # Residual batch 2 round 4 (F-20261213-vuae; edited on purpose, a cross-stream literal of stream ci): the narrowing round grew test_init
        # (144487 bytes, 96), test_init_migrate (88299, 58) and test_docmove (105811, 70); test_bashpolicy (179), test_hook_bash (117) and
        # test_release (99) are also off the table and weigh their size; test_managed and test_ci_shards are in the table (2 each), so their growth
        # moves nothing. The walk after 208 gate_streams_rows to shard 2 (818 against 825) is, shard and then the two loads, lighter against heavier:
        # 179 bashpolicy to 1 (818 against 825); 176 gate_cleanup to 2 (825 against 997); 127 githooks to 1 (997 against 1001); 125 ci_mutants to 2
        # (1001 against 1124); 123 helpers_fixture to 1 (1124 against 1126); 117 hook_bash to 2 (1126 against 1247); 110 gitinfo to 2 (1243 against
        # 1247); 103 index to 1 (1247 against 1353); 103 run_all to 1 (1350 against 1353); 99 release to 2 (1353 against 1453); 97 argparse_text to 2
        # (1452 against 1453); 96 test_init to 1 (1453 against 1549); 92 ci_proofs to 1 (1549 against 1549, a tie goes to shard 1); 83 findings_cli
        # to 2 (1549 against 1641); 83 gate_evidence to 2 (1632 against 1641)
        # Residual batch 3, L2.1a-RT part B (F-20261213-fzis; edited on purpose, a cross-stream literal of stream ci): test_fixture_git_isolation is
        # off the table and grew from 82176 to 114733 bytes (weight 54 to 76), so 76 fixture_git_isolation goes to 1 (1641 against 1715) and the
        # rest of the walk moves, each step shard and then the two loads, lighter against heavier: 75 shellscan to 2 (1715 against 1717); 74
        # cleanup_lib to 1 (1717 against 1790); 70 docmove to 2 (1790 against 1791); 66 gate_drift_rows to 1 (1791 against 1860); 66 hook_agent to
        # 1 (1857 against 1860); 65 test_init_reviews to shard 2 (1860 against 1923; it was shard 1); 64 gate_register to 1 (1923 against 1925);
        # 64 programs_lib to 2 (1925 against 1987); 61 decisions_cli to 1 (1987 against 1989); 58 test_init_migrate to shard 2 (1989 against 2048)
        # Residual batch 3, L2.1a-RT fix round 2 (F-20261213-wadx; edited on purpose, a cross-stream literal of stream ci; the comment only, no
        # assertion changed): test_fixture_git_isolation grew from 114733 to 144815 bytes (weight 76 to 96), so the walk after 97 argparse_text to
        # 2 (1452 against 1453) is, shard and then the two loads, lighter against heavier: 96 fixture_git_isolation to 1 (1453 against 1549); 96
        # test_init to 1 (1549 against 1549, a tie goes to shard 1); 92 ci_proofs to 2 (1549 against 1645); 83 findings_cli to 2 (1641 against
        # 1645); 83 gate_evidence to 1 (1645 against 1724); 75 shellscan to 2 (1724 against 1728); 74 cleanup_lib to 1 (1728 against 1799); 70
        # docmove to 2 (1799 against 1802); 66 gate_drift_rows to 1 (1802 against 1869); 66 hook_agent to 1 (1868 against 1869); 65
        # test_init_reviews to 2 (1869 against 1934); 64 gate_register to 1 (1934 against 1934, a tie); 64 programs_lib to 2 (1934 against 1998);
        # 61 decisions_cli to 1 (1998 against 1998, a tie); 58 test_init_migrate to 2 (1998 against 2059); the final loads are 2709 and 2708
        # Residual batch 3, L2.1a-RT fix round 2 (F-20261213-fyiu; edited on purpose, a cross-stream literal of stream ci): the scan of the
        # creating helpers grew test_fixture_git_isolation from 144815 to 153693 bytes (weight 96 to 102), so it moves up the walk, in front of
        # 99 release, and the walk from 103 run_all to 1 (1453 against 1353) is, shard and then the two loads: 102 fixture_git_isolation to 2
        # (1453 against 1455); 99 release to 1 (1552 against 1455); 97 argparse_text to 2 (1552 against 1552); 96 test_init to 1 (1648 against
        # 1552, a tie goes to shard 1); 92 ci_proofs to 2 (1648 against 1644); 83 findings_cli to 2 (1648 against 1727); 83 gate_evidence to 1
        # (1731 against 1727); 75 shellscan to 2 (1731 against 1802); 74 cleanup_lib to 1 (1805 against 1802); 70 docmove to 2 (1805 against 1872);
        # 66 gate_drift_rows to 1 (1871 against 1872); 66 hook_agent to 1 (1937 against 1872); 65 test_init_reviews to 2 (1937 against 1937); 64
        # gate_register to 1 (2001 against 1937, a tie); 64 programs_lib to 2 (2001 against 2001); 61 decisions_cli to 1 (2062 against 2001, a
        # tie); 58 test_init_migrate to 2 (2062 against 2059); the final loads are 2712 and 2711. Only the shard of fixture_git_isolation changed
        # (1 to 2); test_init, test_init_reviews and test_init_migrate stay where they were
        # Merge of origin/main df22e07 (#73, residual batch 2) into the 3b.3 batch by the hooks controller 23: both sides moved the walk, so
        # the split was recomputed on the merged tree with the splitter's own functions (scratch shards.py, N=2): loads 2830 and 2830; the
        # seven assertions above hold; test_init b, test_init_reviews b, test_init_migrate b: test_init_reviews names the other shard
        # now, none dropped or loosened.
        # Merge loop fix round 1 (F-20261213-382q, 83zn, 7mps; hooks controller 23, implementer hk23g; edited on purpose, a cross-stream
        # literal of stream ci): the new tests grew test_hook_bash_rules.py (222215 bytes, 148); the split recomputed with the splitter's own
        # functions (scratch shards.py, N=2): loads 2832 and 2831; the seven assertions above hold; test_init b, test_init_reviews b,
        # test_init_migrate a: the last assertion names the other shard, none dropped or loosened.
        # Merge of origin/main 56b9687 (#76, config batch) into the 3b.3 batch by the hooks controller 24 (edited on purpose, a
        # cross-stream literal of stream ci): main grew test_init.py (145292 bytes) and the table's other modules; the split
        # recomputed on the merged tree with the splitter's own functions (scratch shards.py, N=2): loads 2909 and 2909; the seven
        # assertions above hold; test_init b, test_init_reviews b, test_init_migrate b: the last assertion names the other shard
        # again (as at the df22e07 merge), none dropped or loosened.
        # Merge of origin/main 7bd0f5f (#77, residual batch 3) into the 3b.3 batch by the hooks controller 24 (edited on purpose, a
        # cross-stream literal of stream ci): the conflict was the two sides' paragraphs and assertions; the comments of both sides are kept
        # (main's walk above, the batch's paragraphs before this one), and the split was recomputed on the merged tree with the splitter's
        # own functions (scratch shards.py, N=2) over the eleven modules both sides assert: the seven assertions above hold; test_init a,
        # test_fixture_git_isolation b, test_init_reviews b, test_init_migrate a. Main's four assertions are kept as they were but
        # test_init_migrate, which names the other shard on the merged tree; none dropped or loosened.
        # Config batch 2 (#78, FR1-c 2a2-b's pins and F-20261215-9rqj; edited on purpose, a cross-stream literal of stream ci): test_init.py
        # grew to 147000 bytes (weight 98) and test_init_migrate.py to 88706 (59); the split recomputed on the branch tree with the
        # splitter's own functions (config 44 scratch shards.py: `git ls-tree -l` sizes, ci_shards.WEIGHTS and ci_shards.split, N=2):
        # loads 2977 and 2977; the seven assertions above hold; test_init b, test_fixture_git_isolation b, test_init_reviews b,
        # test_init_migrate a: test_init names the other shard now, none dropped or loosened.
        # Residual batch 4, Task L2.2 fix round 2 (F-20261215-4tqc, the CI run 49515498157, shard 5; edited on purpose, a cross-stream literal of
        # stream ci): the growth of test_hook_bash_rules.py moved the weight, 242780 bytes (161) at 29ff9b85 and 243518 (162) with the cd-form
        # cells of the path matrix; the split recomputed with the splitter's own functions (tests/ci_shards.py list_modules, weight, split; N=2;
        # scratch shards.py): loads 2955 and 2954 (2954 and 2954 at weight 161); the seven assertions above hold; test_init a,
        # test_fixture_git_isolation b, test_init_reviews a, test_init_migrate a. At weight 161 the split gave test_init_reviews a and
        # test_init_migrate b, which the old lines (b and a) did not match, and the CI run was red. test_init_reviews names the other shard
        # now, the three others stay; none dropped or loosened.
        # Merge of origin/main 31d8fa0f into config batch 2 (#78) by the config controller 47 (edited on purpose, a cross-stream literal of
        # stream ci): the conflict was the two sides' paragraphs and the test_init assertion; both paragraphs are kept, and the split was
        # recomputed on the merged tree with the splitter's own functions (scratch shards2.py: working-tree sizes, ci_shards.WEIGHTS,
        # BYTES_PER_SECOND and split, N=2; the same method gives main's own four lines on 31d8fa0f): loads 2993 and 2993; the seven
        # assertions above hold; test_init b (the batch's line: FR1-c grew test_init.py to weight 98), test_fixture_git_isolation b,
        # test_init_reviews a (main's line), test_init_migrate a; none dropped or loosened.
        # Merge of origin/main 163de7e3 (#84, residual batch 4) into the phase-1 PR (#83) by the records controller 37 (edited on purpose,
        # a cross-stream literal of stream ci, line 15): both sides' text is kept (#84's paragraph and test_init_reviews a above); the split
        # recomputed on the merged tree with the splitter's own functions (scratch shards36.py: tests/ci_shards.py weight and split copied
        # by ast; N=2; 3.9.6 and 3.13.18 alike): loads 2953 and 2952; the seven assertions above hold; test_init a,
        # test_fixture_git_isolation b, test_init_reviews a, test_init_migrate b. test_init_migrate names the other shard now, the three
        # others stay; none dropped or loosened.
        # Merge of origin/main a115e78f (#83 records phase 1 and #84 residual batch 4) into config batch 2 (#78) by config controller 49's
        # child C138 (edited on purpose, a cross-stream literal of stream ci, line 15): both sides' paragraphs above are kept whole (the config
        # controller 47 merge of 31d8fa0f, and the records controller 37 merge of 163de7e3); the split recomputed on the merged tree with the
        # splitter's own functions (scratch shards2.py: working-tree sizes, ci_shards.WEIGHTS, BYTES_PER_SECOND and split, N=2; 3.9.6 and
        # 3.13 alike): loads 3000 and 3000 over 134 modules; the seven assertions above hold; test_init a, test_fixture_git_isolation b,
        # test_init_reviews a, test_init_migrate a. test_init names shard a again (the batch's line was b at weight 98 on 31d8fa0f; main's
        # was a), and test_init_migrate names shard a (the batch's line a, main's line b); the two others stay; none dropped or loosened.
        self.assertIn("test_init", a)
        self.assertIn("test_fixture_git_isolation", b)
        self.assertIn("test_init_reviews", a)
        self.assertIn("test_init_migrate", a)


class WeightTableTest(FixtureCase):
    """Task CImut.T5 (replaces the table of CI2b.5): seconds measured on the macOS Python 3.13 cells of the CI runs 46325468288
    and 46318328619 (the two most recent successful push runs of main at the task's start)."""

    def test_table_values_are_exact_ints_and_names_are_module_names(self):  # W4
        for name, value in ci_shards.WEIGHTS.items():
            with self.subTest(name):
                self.assertIs(type(value), int)  # not a bool, not a float
                self.assertGreaterEqual(value, 0)
                self.assertIs(type(name), str)
                self.assertIsNotNone(re.fullmatch(r"test[A-Za-z0-9_]*", name), name)  # the grammar of ci_shards.MODULE_FILE

    def test_table_holds_the_measured_means(self):  # W5: hand-copied from the measurement report, the three heaviest and three light
        w = ci_shards.WEIGHTS
        self.assertEqual((w["test_gate_checkpoint"], w["test_self_adoption"], w["test_gate_streams"]), (376, 359, 258))
        self.assertEqual((w["test_ci_mutants"], w["test_drift_lib"], w["test_program_rows"]), (125, 227, 39))
        self.assertEqual((w["test_migrations"], w["test_nested_selection"], w["test_batch"]), (0, 0, 0))
        self.assertEqual((w["test_prompt_learnings"], w["test_ci_changes"], w["test_docs_links"]), (12, 1, 0))  # the modules the old table lacked
        self.assertEqual(len(w), 93)  # every module of the tree at the measured runs

    def test_every_module_of_the_task_head_has_a_weight(self):  # row 8: the 93 tests/test*.py of 94fe5e3, hand-copied from ls
        self.assertEqual(len(HEAD_MODULES), 93)
        self.assertEqual(sorted(HEAD_MODULES - set(ci_shards.WEIGHTS)), [])
        self.assertEqual(sorted(set(ci_shards.WEIGHTS) - HEAD_MODULES), [])
        self.assertEqual(sorted(HEAD_MODULES - set(real_modules())), [])  # and each still has its file

    def test_the_comment_names_the_runs_and_the_size_rule_constant(self):  # row 8: the method and the runs are written above the table
        with open(os.path.join(TESTS, "ci_shards.py"), encoding="utf-8") as fh:
            source = fh.read()
        head = source.split("WEIGHTS = {")[0]
        for run_id in ("46325468288", "46318328619"):
            self.assertIn(run_id, head)
        for old in ("46155788043", "46168960731"):
            self.assertNotIn(old, head)
        self.assertIn("macOS", head)
        self.assertIn("3.13", head)
        self.assertEqual(ci_shards.BYTES_PER_SECOND, 1500)  # median 1487 bytes per second over the 63 modules at 5 s or more, rounded up to 100
        self.assertIn("1500 is\n# the median of file size / measured seconds over the 63 modules", source)

    def test_zero_seconds_weigh_one(self):  # W2: the table says 0, the shard counts 1 for each
        self.tree({"test_migrations.py": PASSING, "test_transcript.py": PASSING})
        shard, out = self.shard_of(1, 1)
        self.assertEqual(shard, ["test_migrations", "test_transcript"])
        self.assertEqual(out.splitlines()[0], "ci_shards: shard 1 of 1: 2 modules, weight 2")
        self.assertEqual((ci_shards.WEIGHTS["test_migrations"], ci_shards.WEIGHTS["test_transcript"]), (0, 0))

    def test_table_names_missing_from_the_tree_are_never_listed(self):  # W3 (M3 pins the same on a two-module tree)
        self.tree({"test_hookio.py": PASSING})  # the other 89 names of the table have no file
        shard, out = self.shard_of(1, 1)
        self.assertEqual(shard, ["test_hookio"])
        self.assertEqual(out.splitlines(), ["ci_shards: shard 1 of 1: 1 modules, weight 1", "  %s.test_hookio" % self.package])


class HardeningTest(FixtureCase):
    def test_symlink_module(self):  # H1
        self.tree({"test_ok.py": PASSING, "real.txt": PASSING})
        os.symlink(os.path.join(self.root, "real.txt"), os.path.join(self.root, "test_x.py"))
        self.refused(["--shards", "1", "--index", "1"], message="'test_x.py' is not a regular file")

    def test_directory_module(self):  # H2
        self.tree({"test_ok.py": PASSING})
        os.mkdir(os.path.join(self.root, "test_x.py"))
        self.refused(["--shards", "1", "--index", "1"], message="'test_x.py' is not a regular file")

    def test_fifo_module_is_never_opened(self):  # H3: an open() of a FIFO with no writer blocks, so a hang fails by name
        self.tree({"test_ok.py": PASSING})
        os.mkfifo(os.path.join(self.root, "test_x.py"))
        err = within(lambda: self.refused(["--shards", "1", "--index", "1"], message="'test_x.py' is not a regular file"))
        self.assertTrue(err)

    def test_root_is_a_symlink(self):  # H4
        self.tree({"test_ok.py": PASSING})
        link = os.path.join(self.tmp, "linkroot")
        os.symlink(self.root, link)
        self.refused(["--shards", "1", "--index", "1"], link, "is a symbolic link")
        self.refused(["--shards", "1", "--index", "1"], link + os.sep, "is a symbolic link")  # a trailing slash does not hide it
        self.refused(["--shards", "1", "--index", "1"], os.path.join(self.tmp, "missing"), "is not a directory")
        self.assertEqual(self.call(["--shards", "1", "--index", "1"], self.root)[0], 0)

    def test_root_name_that_cannot_be_a_package(self):  # the modules are imported as <root name>.<module>: refuse what is no such name
        for name in ("bad-name", "pké", "1abc", "a b"):
            root = os.path.join(self.tmp, name)
            os.mkdir(root)
            self.refused(["--shards", "1", "--index", "1"], root, "is not an ASCII package name")

    def test_undecodable_file_name(self):  # H6
        name = b"test_\xff.py"
        try:
            self.tree({"test_ok.py": PASSING})
            with open(os.path.join(os.fsencode(self.root), name), "wb"):
                pass
        except OSError as err:
            self.skipTest("this filesystem refuses an undecodable name (macOS APFS does): %s" % err)
        self.refused(["--shards", "1", "--index", "1"], message="is not named test[A-Za-z0-9_]*.py in ASCII")


class OutcomeTest(FixtureCase):
    def run_shard(self, count, index):
        code, out, err, calls = self.call(["--shards", str(count), "--index", str(index)], run=ci_shards.run_modules)
        self.assertEqual(calls, [])
        return code, out, err

    def test_pass_with_a_skip_exits_zero(self):  # R1
        self.tree({"test_a.py": PASSING + "\n    @unittest.skip('why')\n    def test_skipped(self):\n        pass\n"})
        code, out, err = self.run_shard(1, 1)
        self.assertEqual((code, err), (0, ""))
        pkg = re.escape(self.package)  # verbosity 2 names each test; 3.13 adds the method name inside the parentheses
        self.assertRegex(out, r"(?m)^test_a \(%s\.test_a\.T(\.test_a)?\) \.\.\. ok$" % pkg)
        self.assertRegex(out, r"(?m)^test_skipped \(%s\.test_a\.T(\.test_skipped)?\) \.\.\. skipped 'why'$" % pkg)
        self.assertIn("Ran 2 tests", out)
        self.assertIn("OK (skipped=1)", out)

    def test_failure_error_and_import_error_exit_one(self):  # R2
        bodies = {"failing": "import unittest\n\n\nclass T(unittest.TestCase):\n    def test_a(self):\n        self.fail('no')\n",
                  "erroring": "import unittest\n\n\nclass T(unittest.TestCase):\n    def test_a(self):\n        1 / 0\n",
                  "import_error": "import a_module_that_does_not_exist_cishards\n",
                  "raises_on_import": "raise RuntimeError('boom')\n",
                  "syntax_error": "def broken(:\n"}
        for label, body in bodies.items():
            with self.subTest(label):
                self.new_root()
                self.tree({"test_good.py": PASSING, "test_bad.py": body})
                code, out, err = self.run_shard(1, 1)
                self.assertEqual(code, 1, (out, err))
                self.assertRegex(out, r"(?m)^test_a \(.*test_good\.T(\.test_a)?\) \.\.\. ok$")  # the good module still ran
                if label in ("raises_on_import", "syntax_error"):  # not an ImportError: the loader raises, the runner reports
                    self.assertIn("ci_shards: module test_bad did not load:", err)

    def test_zero_tests_exit_one(self):  # R3
        self.tree({"test_none.py": "import unittest\n\n\nclass Helper:\n    pass\n"})
        code, out, err = self.run_shard(1, 1)
        self.assertEqual(code, 1, out)
        self.assertIn("Ran 0 tests", out)  # 3.12 and later add a line "NO TESTS RAN" after it
        self.assertEqual(err, "ci_shards: no test ran in this shard\n")

    def test_only_the_chosen_shard_runs(self):  # R1: shard 2 of 3 runs its module alone
        self.tree({"test_a.py": PASSING.replace("test_a", "test_in_a"), "test_b.py": PASSING.replace("test_a", "test_in_b"),
                   "test_c.py": PASSING.replace("test_a", "test_in_c")})
        order = [self.shard_of(3, k)[0][0] for k in (1, 2, 3)]
        self.assertEqual(order, ["test_a", "test_b", "test_c"])  # equal weights: by name
        code, out, err = self.run_shard(3, 2)
        self.assertEqual((code, err), (0, ""))
        self.assertIn("test_in_b", out)
        self.assertNotIn("test_in_a", out)
        self.assertNotIn("test_in_c", out)
        self.assertIn("Ran 1 test", out)

    def test_parent_is_not_left_on_sys_path(self):  # the fixture's parent is added only for the run
        self.tree({"test_a.py": PASSING})
        before = list(sys.path)
        self.run_shard(1, 1)
        self.assertEqual(sys.path, before)

    def test_no_exception_group_in_the_new_files(self):  # R4 (PC1): the exception-group classes are absent on 3.9
        word = "Exception" + "Group"
        star = "except" + "*"  # Task CImut.T5 (row 0c): the `except` form of exception groups is a syntax error before 3.11
        for rel in ("tests/ci_shards.py", "tests/test_ci_shards.py"):
            with open(os.path.join(REPO, rel), encoding="utf-8") as fh:
                text = fh.read()
            self.assertNotIn(word, text, rel)  # the base class of exception groups ends in the same word
            self.assertNotIn(star, text, rel)
            self.assertIsNone(re.search(r"except\s*\*", text), rel)


def case(method):
    """A passing test module whose one test method is called ``method``."""
    return PASSING.replace("test_a", method)


WORKERS_REFUSED = ("ci_shards: refused: --workers needs a whole number from 1 to 8 (ASCII digits, no sign, no leading zero), "
                   "got %s\n")
BASE = ["--shards", "1", "--index", "1"]


class StrSub(str):
    pass


class ListSub(list):
    pass


class WorkersArgumentTest(FixtureCase):
    """Task CImut.T5, rows 0a, 0b, 1 to 4 and 11: the option --workers and the split of a shard into workers (no process started)."""

    def names9(self):
        names = ["test_" + c for c in "abcdefghi"]
        self.tree({n + ".py": PASSING for n in names})
        return names

    def test_absent_is_the_in_process_run_with_todays_output(self):  # row 1
        self.tree({"test_a.py": PASSING, "test_b.py": PASSING, "test_c.py": PASSING})
        code, out, err, calls, groups = self.call_workers(BASE)
        self.assertEqual((code, err, groups), (0, "", []))
        self.assertEqual(calls, [(self.package, os.path.dirname(self.root), ["test_a", "test_b", "test_c"])])
        self.assertEqual(out, "ci_shards: shard 1 of 1: 3 modules, weight 3\n  %s.test_a\n  %s.test_b\n  %s.test_c\n"
                         % (self.package, self.package, self.package))

    def test_one_worker_is_the_same_in_process_run(self):  # row 2 (W = 1)
        self.tree({"test_a.py": PASSING, "test_b.py": PASSING})
        absent = self.call_workers(["--shards", "1", "--index", "1"])
        for argv in (BASE + ["--workers", "1"], ["--workers", "1"] + BASE):
            self.assertEqual(self.call_workers(argv), absent)
        self.assertEqual(absent[4], [])

    def test_two_to_eight_workers_start_workers_not_the_in_process_run(self):  # row 2: the equal weights go round the workers
        names = self.names9()
        base = self.call_workers(BASE)
        for w in range(2, 9):
            code, out, err, calls, groups = self.call_workers(BASE + ["--workers", str(w)])
            self.assertEqual((code, err, calls), (0, "", []), w)
            self.assertEqual(out, base[1], w)  # the shard header is the one of the in-process run
            want = [[names[i] for i in range(k, 9, w)] for k in range(w)]
            self.assertEqual(groups, [(self.package, os.path.dirname(self.root), want)], w)

    def test_workers_flag_order_does_not_matter_and_the_code_is_the_runners(self):  # row 2
        self.tree({"test_a.py": PASSING, "test_b.py": PASSING})
        for result in (0, 1, 7):
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                code = ci_shards.main(["--workers", "2", "--index", "1", "--shards", "1"], root=self.root,
                                      run=lambda *a: 99, run_parallel=lambda *a, r=result: r)
            self.assertEqual(code, result)

    def test_refused_values(self):  # rows 0a, 0b, 3: nothing is run
        bad = {"0": "'0'", "9": "'9'", "10": "'10'", "-1": "'-1'", "+3": "'+3'", "03": "'03'", " 3": "' 3'", "3 ": "'3 '",
               "3\n": "'3\\n'", "3.0": "'3.0'", "0x3": "'0x3'", "": "''", "3_0": "'3_0'", "1000000": "'1000000'",
               "٣": "'\\u0663'", "\U0001FAE8": "'\\U0001fae8'", "٣٣": "'\\u0663\\u0663'", "３": "'\\uff13'",
               "8 ": "'8 '", "--shards": "'--shards'"}
        self.tree({"test_a.py": PASSING})
        for text, shown in bad.items():
            with self.subTest(text):
                code, out, err, calls, groups = self.call_workers(BASE + ["--workers", text])
                self.assertEqual((code, out, err, calls, groups), (2, "", WORKERS_REFUSED % shown, [], []))
        self.assertEqual(self.call_workers(BASE + ["--workers", "8"])[0], 0)  # the boundary
        self.assertEqual(self.call_workers(BASE + ["--workers", "1"])[0], 0)

    def test_numeric_text_of_4300_and_4301_digits(self):  # row 0a: refused before int() sees it, on both interpreters
        self.tree({"test_a.py": PASSING})
        for digits in (4300, 4301):
            for text in ("9" * digits, "1" + "0" * (digits - 1)):
                with self.subTest((digits, text[:3])):
                    code, out, err, calls, groups = self.call_workers(BASE + ["--workers", text])
                    self.assertEqual((code, out, calls, groups), (2, "", [], []))
                    self.assertEqual(err, WORKERS_REFUSED % ("'" + text[:80] + "...'"))

    def test_refused_forms(self):  # row 3: given twice, missing value, alone
        self.tree({"test_a.py": PASSING})
        for argv, message in ((BASE + ["--workers", "2", "--workers", "3"], "--workers given twice"),
                              (BASE + ["--workers", "2", "--workers", "2"], "--workers given twice"),
                              (BASE + ["--workers"], "--workers needs a value"),
                              (["--workers", "2"], "--shards is required"),
                              (["--shards", "1", "--workers", "2"], "--index is required"),
                              (BASE + ["--worker", "2"], "unknown argument '--worker'"),
                              (BASE + ["--workers=2"], "unknown argument '--workers=2'"),
                              (BASE + ["--WORKERS", "2"], "unknown argument '--WORKERS'")):
            with self.subTest(argv):
                code, out, err, calls, groups = self.call_workers(argv)
                self.assertEqual((code, out, calls, groups), (2, "", [], []))
                self.assertTrue(err.startswith("ci_shards: refused: "), err)
                self.assertIn(message, err)
                self.assertEqual(err.count("\n"), 1)
        self.assertIn("[--workers W]", ci_shards.USAGE)

    def test_more_workers_than_modules_start_one_worker_per_module(self):  # row 4: none empty
        self.tree({"test_a.py": PASSING, "test_b.py": PASSING, "test_c.py": PASSING})
        code, out, err, calls, groups = self.call_workers(BASE + ["--workers", "8"])
        self.assertEqual(groups[0][2], [["test_a"], ["test_b"], ["test_c"]])
        code, out, err, calls, groups = self.call_workers(["--shards", "2", "--index", "1", "--workers", "5"])
        self.assertEqual(groups[0][2], [["test_a"], ["test_c"]])  # shard 1 of 2 holds test_a and test_c
        code, out, err, calls, groups = self.call_workers(["--shards", "2", "--index", "2", "--workers", "5"])
        self.assertEqual(groups[0][2], [["test_b"]])
        code, out, err, calls, groups = self.call_workers(BASE + ["--workers", "3"])  # as many as modules: the boundary
        self.assertEqual(groups[0][2], [["test_a"], ["test_b"], ["test_c"]])
        code, out, err, calls, groups = self.call_workers(BASE + ["--workers", "2"])
        self.assertEqual(groups[0][2], [["test_a", "test_c"], ["test_b"]])

    def test_worker_split_is_the_greedy_split_by_weight(self):  # row 5: by hand from the table: 258, 208, 127, 110, 103, 1
        names = ["test_gate_streams", "test_gate_streams_rows", "test_gitinfo", "test_githooks", "test_index", "test_hookio"]
        want = [["test_gate_streams"], ["test_gate_streams_rows", "test_index"], ["test_githooks", "test_gitinfo", "test_hookio"]]
        for order in (names, list(reversed(names))):
            self.new_root()
            self.tree({n + ".py": PASSING for n in order})
            groups = self.call_workers(BASE + ["--workers", "3"])[4][0][2]
            self.assertEqual(groups, want)
            self.assertEqual(sorted(m for g in groups for m in g), sorted(names))  # each module in exactly one worker
        self.assertEqual(self.call_workers(BASE + ["--workers", "3"])[4], self.call_workers(BASE + ["--workers", "3"])[4])  # deterministic

    def test_worker_split_of_a_shard_uses_the_shards_modules_only(self):  # row 5: the shard first, the workers second
        names = ["test_gate_streams", "test_gate_streams_rows", "test_gitinfo", "test_githooks", "test_index", "test_hookio"]
        self.tree({n + ".py": PASSING for n in names})
        # 2 shards by hand: 258 to s1; 208 to s2; 127 to s2 (335); 110 to s1 (368); 103 to s2 (438); 1 to s1 (369): shard 1 holds
        # gate_streams, gitinfo and hookio
        got = self.call_workers(["--shards", "2", "--index", "1", "--workers", "2"])[4][0][2]
        self.assertEqual(got, [["test_gate_streams"], ["test_gitinfo", "test_hookio"]])  # 258 | 110 + 1

    def test_exact_types_of_main(self):  # row 11: exact types accepted (every test above), subclasses refused
        self.tree({"test_a.py": PASSING})

        def ok(*a):
            return 0
        argv = list(BASE)
        texts = "ci_shards.main: argv must be a list of str (exact types, no subclass), got %s"
        text = "ci_shards.main: root must be a str (an exact str, no subclass), got %s"
        seam = "ci_shards.main: %s must be a plain function (an exact function type), got %s"
        for label, kwargs, message in (
                ("argv list subclass", dict(argv=ListSub(argv)), texts % "ListSub"),
                ("argv tuple", dict(argv=tuple(argv)), texts % "tuple"),
                ("argv item str subclass", dict(argv=[StrSub("--shards"), "1", "--index", "1"]), texts % "list"),
                ("argv value str subclass", dict(argv=["--shards", StrSub("1"), "--index", "1"]), texts % "list"),
                ("argv item int", dict(argv=["--shards", 1, "--index", "1"]), texts % "list"),
                ("argv None", dict(argv=None), texts % "NoneType"),
                ("root str subclass", dict(root=StrSub(self.root)), text % "StrSub"),
                ("root path", dict(root=pathlib.Path(self.root)), text % type(pathlib.Path(self.root)).__name__),
                ("root bytes", dict(root=os.fsencode(self.root)), text % "bytes"),
                ("run partial", dict(run=functools.partial(ok)), seam % ("run", "partial")),
                ("run callable object", dict(run=type("C", (), {"__call__": ok})()), seam % ("run", "C")),
                ("run None", dict(run=None), seam % ("run", "NoneType")),
                ("run class", dict(run=type("D", (), {})), seam % ("run", "type")),
                ("run_parallel partial", dict(run_parallel=functools.partial(ok)), seam % ("run_parallel", "partial")),
                ("run_parallel None", dict(run_parallel=None), seam % ("run_parallel", "NoneType")),
                ("run_parallel callable object", dict(run_parallel=type("E", (), {"__call__": ok})()),
                 seam % ("run_parallel", "E"))):
            with self.subTest(label):
                args = dict(argv=argv, root=self.root, run=ok, run_parallel=ok)
                args.update(kwargs)
                out, err = io.StringIO(), io.StringIO()
                with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                    with self.assertRaises(TypeError) as ctx:
                        ci_shards.main(args.pop("argv"), **args)
                self.assertEqual((out.getvalue(), err.getvalue()), ("", ""))
                self.assertEqual(str(ctx.exception), message)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(ci_shards.main(argv, root=self.root, run=ok, run_parallel=ok), 0)  # exact types, and builtins as seams
            self.assertEqual(ci_shards.main(argv, self.root, ok, ok), 0)
            self.assertEqual(ci_shards.main(argv, root=self.root, run=ok, run_parallel=len), 0)  # a builtin is an exact seam type too

    def test_exact_types_of_parse_and_number(self):  # row 11: the altered public functions
        self.assertEqual(ci_shards.parse(["--shards", "3", "--index", "2", "--workers", "8"]), (3, 2, 8))
        self.assertEqual(ci_shards.parse(["--shards", "3", "--index", "2"]), (3, 2, 1))
        self.assertEqual(ci_shards.number("--workers", "8"), 8)
        texts = "ci_shards.parse: argv must be a list of str (exact types, no subclass), got %s"
        for bad, got in ((ListSub(["--shards", "3", "--index", "2"]), "ListSub"), (("--shards", "3", "--index", "2"), "tuple"),
                         (None, "NoneType"), ([StrSub("--shards"), "3", "--index", "2"], "list"),
                         (["--shards", StrSub("3"), "--index", "2"], "list"), (["--shards", 3, "--index", "2"], "list")):
            with self.subTest(bad):
                with self.assertRaises(TypeError) as ctx:
                    ci_shards.parse(bad)
                self.assertEqual(str(ctx.exception), texts % got)
        text = "ci_shards.number: %s must be a str (an exact str, no subclass), got %s"
        for option, value, name, got in ((StrSub("--workers"), "3", "option", "StrSub"), ("--workers", StrSub("3"), "text", "StrSub"),
                                         ("--workers", 3, "text", "int"), (None, "3", "option", "NoneType"),
                                         ("--workers", None, "text", "NoneType")):
            with self.subTest((option, value)):
                with self.assertRaises(TypeError) as ctx:
                    ci_shards.number(option, value)
                self.assertEqual(str(ctx.exception), text % (name, got))
        with self.assertRaises(ValueError) as ctx:
            ci_shards.number("--root", "3")  # an option the runner does not have
        self.assertEqual(str(ctx.exception), "ci_shards.number: '--root' is not an option of the runner")
        self.assertEqual([ci_shards.number(o, "1") for o in ("--shards", "--index", "--workers")], [1, 1, 1])
        for option, edge in (("--shards", "999999"), ("--index", "999999"), ("--workers", "8")):  # the boundary of each limit
            self.assertEqual(ci_shards.number(option, edge), int(edge))
        for option, over in (("--shards", "1000000"), ("--index", "1000000"), ("--workers", "9")):
            with self.assertRaises(ci_shards.Refused):
                ci_shards.number(option, over)


FIXED = "import unittest\n\n\nclass T(unittest.TestCase):\n    def test_a(self):\n        %s\n"
BODIES = {
    "failing": FIXED % "self.fail('no')",
    "erroring": FIXED % "1 / 0",
    "import_error": "import a_module_that_does_not_exist_cishards\n",
    "raises_on_import": "raise RuntimeError('boom')\n",
    "syntax_error": "def broken(:\n",
    "zero_tests": "import unittest\n\n\nclass Helper:\n    pass\n",
    "killed": "import os\nimport signal\nimport unittest\n\n\nclass T(unittest.TestCase):\n    def test_a(self):\n"
              "        os.kill(os.getpid(), signal.SIGKILL)\n",
    "killed_at_import": "import os\nimport signal\n\nos.kill(os.getpid(), signal.SIGKILL)\n",
    # signal 1: the boundary of "ended by a signal" (the exit code is -1); the default action is set in case the parent ignores it
    "killed_by_hangup": "import os\nimport signal\nimport unittest\n\n\nclass T(unittest.TestCase):\n    def test_a(self):\n"
                        "        signal.signal(signal.SIGHUP, signal.SIG_DFL)\n        os.kill(os.getpid(), signal.SIGHUP)\n",
}
REASONS = {"failing": "exit code 1", "erroring": "exit code 1", "import_error": "exit code 1", "raises_on_import": "no test ran",
           "syntax_error": "no test ran", "zero_tests": "no test ran", "killed": "killed by signal 9",
           "killed_at_import": "killed by signal 9", "killed_by_hangup": "killed by signal 1"}


def blocks(out):
    """[(header line, the output under it)] of the worker blocks of a run's stdout, and the text before the first header."""
    parts = re.split(r"(?m)^(ci_shards: worker \d+ of \d+: .*)\n", out)
    return parts[0], list(zip(parts[1::2], parts[2::2]))


class WorkerRunTest(FixtureCase):
    """Task CImut.T5, rows 6, 7 and 11: real worker processes (``python -m unittest -v``) on fixture packages."""

    def real(self, argv, root=None):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = ci_shards.main(argv, root=self.root if root is None else root)
        return code, out.getvalue(), err.getvalue()

    def test_all_pass(self):  # row 6
        self.tree({"test_a.py": case("test_in_a"), "test_b.py": case("test_in_b")})
        code, out, err = self.real(BASE + ["--workers", "2"])
        self.assertEqual((code, err), (0, ""))
        before, found = blocks(out)
        self.assertEqual(before, "ci_shards: shard 1 of 1: 2 modules, weight 2\n  %s.test_a\n  %s.test_b\n" % (self.package, self.package))
        self.assertEqual([h for h, _ in found], ["ci_shards: worker 1 of 2: %s.test_a" % self.package,
                                                 "ci_shards: worker 2 of 2: %s.test_b" % self.package])
        pkg = re.escape(self.package)
        for (header, body), name in zip(found, ("a", "b")):
            other = "b" if name == "a" else "a"
            self.assertRegex(body, r"(?m)^test_in_%s \(%s\.test_%s\.T(\.test_in_%s)?\) \.\.\. ok$" % (name, pkg, name, name))
            self.assertNotIn("test_in_" + other, body)  # not interleaved: each worker's output sits whole under its own header
            self.assertRegex(body, r"(?m)^Ran 1 test in ")
            self.assertRegex(body, r"(?m)^OK$")

    def test_each_failure_kind_fails_the_shard_and_the_other_worker_is_printed_whole(self):  # row 6
        for label, body in BODIES.items():
            with self.subTest(label):
                self.new_root()
                self.tree({"test_a.py": case("test_in_a"), "test_b.py": body})
                code, out, err = self.real(BASE + ["--workers", "2"])
                self.assertEqual(code, 1, (out, err))
                self.assertEqual(err, "ci_shards: worker 2 of 2 failed: %s\n" % REASONS[label])
                before, found = blocks(out)
                self.assertEqual(len(found), 2)
                self.assertRegex(found[0][1], r"(?m)^OK$")  # worker 1 passed and its output is whole
                self.assertIn("test_in_a", found[0][1])
                if label in ("failing", "erroring"):
                    self.assertRegex(found[1][1], r"(?m)^FAILED \((failures|errors)=1\)$")
                if label in ("killed", "killed_by_hangup"):
                    self.assertNotRegex(found[1][1], r"(?m)^Ran ")  # no summary: the process ended at the kill
                    self.assertTrue(found[1][1].endswith("\n"))  # the unfinished line of the test is closed
                if label == "killed_at_import":
                    self.assertEqual(found[1][1], "")  # no output at all: nothing is added to it
                if label in ("raises_on_import", "syntax_error"):
                    self.assertIn("Traceback", found[1][1])  # the traceback of the worker is in the log

    def test_failures_in_the_first_worker_and_in_both(self):  # row 6: worker order, both reasons named in order
        self.tree({"test_a.py": BODIES["failing"], "test_b.py": BODIES["zero_tests"], "test_c.py": case("test_in_c")})
        code, out, err = self.real(BASE + ["--workers", "3"])
        self.assertEqual(code, 1)
        self.assertEqual(err, "ci_shards: worker 1 of 3 failed: exit code 1\nci_shards: worker 2 of 3 failed: no test ran\n")
        self.assertEqual([h.split(": ")[1] for h, _ in blocks(out)[1]], ["worker 1 of 3", "worker 2 of 3", "worker 3 of 3"])

    def test_the_first_worker_killed_mid_line_and_the_second_header_stays_on_its_own_line(self):  # row 6: not interleaved
        self.tree({"test_a.py": BODIES["killed"], "test_b.py": case("test_in_b")})
        code, out, err = self.real(BASE + ["--workers", "2"])
        self.assertEqual((code, err), (1, "ci_shards: worker 1 of 2 failed: killed by signal 9\n"))
        found = blocks(out)[1]
        self.assertEqual([h for h, _ in found], ["ci_shards: worker 1 of 2: %s.test_a" % self.package,
                                                 "ci_shards: worker 2 of 2: %s.test_b" % self.package])
        self.assertTrue(found[0][1].endswith(" ... \n"), found[0][1])  # the result of the killed test was never written
        self.assertRegex(found[1][1], r"(?m)^OK$")

    def test_a_line_a_test_prints_to_stdout_is_no_summary(self):  # row 6, F-20261205-kjym: unflushed on purpose
        # stdout is a file here and is written when the worker exits, after unittest's summary on stderr: a worker of zero tests that
        # prints a summary-like line must still fail on both interpreters (on 3.9 a zero-test run exits 0), and a worker that ran a test
        # and printed "Ran 0 tests" must still pass
        self.tree({"test_a.py": "print('Ran 0 tests in 0.001s')\n" + case("test_in_a"),
                   "test_b.py": "print('Ran 5 tests in 0.001s')\n" + BODIES["zero_tests"]})
        code, out, err = self.real(BASE + ["--workers", "2"])
        self.assertEqual((code, err), (1, "ci_shards: worker 2 of 2 failed: no test ran\n"))  # worker 1 ran a test
        found = blocks(out)[1]
        self.assertTrue(found[0][1].startswith("Ran 0 tests in 0.001s\n"), found[0][1])  # stdout whole first, then stderr whole
        self.assertRegex(found[0][1], r"(?m)^Ran 1 test in .*\n\nOK\n$")
        self.assertTrue(found[1][1].startswith("Ran 5 tests in 0.001s\n"), found[1][1])
        self.assertRegex(found[1][1], r"(?m)^Ran 0 tests in ")

    def test_the_last_summary_on_stderr_is_the_one_that_counts(self):  # row 6: stderr is the stream of unittest's summary
        early = "import sys\nprint('Ran 0 tests in 0.001s', file=sys.stderr, flush=True)\n"
        self.tree({"test_a.py": early + case("test_in_a"), "test_b.py": case("test_in_b")})
        code, out, err = self.real(BASE + ["--workers", "2"])
        self.assertEqual((code, err), (0, ""), out)

    def test_summary_like_text_inside_a_line_is_no_summary(self):  # row 6: only a line that starts with Ran counts
        inside = "import sys\nprint('see Ran 3 tests in 0.1s', file=sys.stderr, flush=True)\nraise RuntimeError('boom')\n"
        self.tree({"test_a.py": case("test_in_a"), "test_b.py": inside})
        code, out, err = self.real(BASE + ["--workers", "2"])
        self.assertEqual((code, err), (1, "ci_shards: worker 2 of 2 failed: no test ran\n"))
        self.assertIn("see Ran 3 tests in 0.1s", blocks(out)[1][1][1])

    def test_a_worker_of_twelve_tests_passes(self):  # row 6: the count has more than one digit
        many = "import unittest\n\n\nclass T(unittest.TestCase):\n" + "".join("    def test_%d(self):\n        pass\n" % i for i in range(12))
        self.tree({"test_a.py": many, "test_b.py": case("test_in_b")})
        code, out, err = self.real(BASE + ["--workers", "2"])
        self.assertEqual((code, err), (0, ""), out)
        self.assertIn("Ran 12 tests in ", blocks(out)[1][0][1])

    def test_two_modules_in_one_worker(self):  # row 5: one command, the modules in name order
        self.tree({"test_a.py": case("test_in_a"), "test_b.py": case("test_in_b"), "test_c.py": case("test_in_c")})
        code, out, err = self.real(BASE + ["--workers", "2"])
        self.assertEqual((code, err), (0, ""))
        found = blocks(out)[1]
        self.assertEqual(found[0][0], "ci_shards: worker 1 of 2: %s.test_a %s.test_c" % (self.package, self.package))
        self.assertIn("Ran 2 tests in ", found[0][1])
        self.assertIn("Ran 1 test in ", found[1][1])

    def test_workers_run_together_and_print_in_worker_order(self):  # row 6: worker 1 waits until worker 2 is done
        flag = os.path.join(self.tmp, "b.done")
        waiting = ("import os\nimport time\nimport unittest\n\nFLAG = %r\n\n\nclass T(unittest.TestCase):\n    def test_in_a(self):\n"
                   "        for _ in range(400):\n            if os.path.exists(FLAG):\n                return\n"
                   "            time.sleep(0.05)\n        self.fail('worker 2 never ran')\n" % flag)
        making = ("import unittest\n\nFLAG = %r\n\n\nclass T(unittest.TestCase):\n    def test_in_b(self):\n"
                  "        open(FLAG, 'w').close()\n" % flag)
        self.tree({"test_a.py": waiting, "test_b.py": making})
        code, out, err = self.real(BASE + ["--workers", "2"])  # run one after the other, worker 1 would fail after 20 s
        self.assertEqual((code, err), (0, ""), out)
        found = blocks(out)[1]
        self.assertEqual([h for h, _ in found], ["ci_shards: worker 1 of 2: %s.test_a" % self.package,
                                                 "ci_shards: worker 2 of 2: %s.test_b" % self.package])  # worker order, not end order
        self.assertIn("test_in_a", found[0][1])
        self.assertIn("test_in_b", found[1][1])
        self.assertTrue(os.path.exists(flag))

    def test_the_worker_command_environment_and_directory(self):  # row 7
        parent = os.path.dirname(self.root)
        probe = ("import os\nimport sys\nimport unittest\n\n\nclass T(unittest.TestCase):\n    def test_in_%(n)s(self):\n"
                 "        self.assertEqual(os.environ.get('PYTHONDONTWRITEBYTECODE'), '1')\n"
                 "        self.assertEqual(os.environ.get('CISHARDS_MARK'), 'kept')\n"
                 "        self.assertEqual(os.path.realpath(os.getcwd()), %(cwd)r)\n"
                 "        self.assertEqual(os.path.realpath(sys.executable), %(exe)r)\n"
                 "        self.assertEqual(sys.argv[1:], %(argv)r)\n")
        common = {"cwd": os.path.realpath(parent), "exe": os.path.realpath(sys.executable)}
        pkg = self.package
        self.tree({"test_a.py": probe % dict(common, n="a", argv=["-v", pkg + ".test_a", pkg + ".test_c"]),
                   "test_b.py": probe % dict(common, n="b", argv=["-v", pkg + ".test_b"]),
                   "test_c.py": case("test_in_c")})
        for inherited in ({"PYTHONDONTWRITEBYTECODE": "0"}, {}):
            with self.subTest(inherited):
                env = dict(CISHARDS_MARK="kept", **inherited)
                with mock.patch.dict(os.environ, env):
                    if not inherited:
                        os.environ.pop("PYTHONDONTWRITEBYTECODE", None)
                    code, out, err = self.real(BASE + ["--workers", "2"])
                self.assertEqual((code, err), (0, ""), out)
                self.assertEqual(len(re.findall(r"(?m)^OK$", out)), 2)

    def test_parent_environment_is_not_changed(self):  # row 7: the variable is set for the workers only
        self.tree({"test_a.py": case("test_in_a")})
        with mock.patch.dict(os.environ, {"CISHARDS_MARK": "kept"}):
            os.environ.pop("PYTHONDONTWRITEBYTECODE", None)
            before = dict(os.environ)
            self.real(BASE + ["--workers", "2"])
            self.assertEqual(dict(os.environ), before)

    def test_a_worker_that_cannot_start_fails_the_shard(self):  # row 6, fail closed
        self.tree({"test_a.py": case("test_in_a")})
        with mock.patch.object(sys, "executable", os.path.join(self.tmp, "no-such-python")):
            code, out, err = self.real(BASE + ["--workers", "2"])
        self.assertEqual(code, 1)
        self.assertEqual(err, "ci_shards: worker 1 of 1 failed: could not start\n")
        header, body = blocks(out)[1][0]
        self.assertEqual(header, "ci_shards: worker 1 of 1: %s.test_a" % self.package)
        self.assertTrue(body.startswith("ci_shards: could not start the worker: "), body)
        self.assertIn("no-such-python", body)

    def test_run_workers_direct_exact_types_and_empty_input(self):  # row 11: the new public function
        self.tree({"test_a.py": case("test_in_a"), "test_b.py": case("test_in_b")})
        parent = os.path.dirname(self.root)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(ci_shards.run_workers(self.package, parent, [["test_a"], ["test_b"]]), 0)
        self.assertEqual(len(re.findall(r"(?m)^OK$", out.getvalue())), 2)
        text = "ci_shards.run_workers: %s must be a str (an exact str, no subclass), got %s"
        texts = "ci_shards.run_workers: each group must be a list of str (exact types, no subclass), got %s"
        lists = "ci_shards.run_workers: groups must be a list of lists of str (exact types), got %s"
        for label, args, message in (
                ("package subclass", (StrSub(self.package), parent, [["test_a"]]), text % ("package", "StrSub")),
                ("parent subclass", (self.package, StrSub(parent), [["test_a"]]), text % ("parent", "StrSub")),
                ("parent path", (self.package, pathlib.Path(parent), [["test_a"]]), text % ("parent", type(pathlib.Path(parent)).__name__)),
                ("groups subclass", (self.package, parent, ListSub([["test_a"]])), lists % "ListSub"),
                ("group subclass", (self.package, parent, [ListSub(["test_a"])]), lists % "list"),
                ("name subclass", (self.package, parent, [[StrSub("test_a")]]), texts % "list"),
                ("groups tuple", (self.package, parent, (["test_a"],)), lists % "tuple"),
                ("group tuple", (self.package, parent, [("test_a",)]), lists % "list"),
                ("name int", (self.package, parent, [[1]]), texts % "list"),
                ("package None", (None, parent, [["test_a"]]), text % ("package", "NoneType")),
                ("groups None", (self.package, parent, None), lists % "NoneType")):
            with self.subTest(label):
                with contextlib.redirect_stdout(io.StringIO()) as seen:
                    with self.assertRaises(TypeError) as ctx:
                        ci_shards.run_workers(*args)
                self.assertEqual(seen.getvalue(), "")  # refused before any worker starts
                self.assertEqual(str(ctx.exception), message)
        package_bad = "ci_shards.run_workers: %s is not an ASCII package name"
        group_bad = "ci_shards.run_workers: each worker needs test modules named test[A-Za-z0-9_]*, got %s"
        for label, package, groups, message in (
                ("no workers", self.package, [], "ci_shards.run_workers: no worker to run"),
                ("an empty worker", self.package, [["test_a"], []], group_bad % "'[]'"),
                ("an empty name", self.package, [[""]], group_bad % "\"['']\""),
                ("a name that is no test module", self.package, [["x"]], group_bad % "\"['x']\""),
                ("a name with a dot", self.package, [["test_a.T"]], group_bad % "\"['test_a.T']\""),
                ("a name with a dash", self.package, [["test-a"]], group_bad % "\"['test-a']\""),
                ("a name with a non-ASCII digit", self.package, [["test٣"]], group_bad % ("\"['test" + chr(92) + "u0663']\"")),
                ("a good name after a bad one", self.package, [["test_a", "x"]], group_bad % "\"['test_a', 'x']\""),
                ("an empty package", "", [["test_a"]], package_bad % "''"),
                ("a package that is no name", "bad-name", [["test_a"]], package_bad % "'bad-name'"),
                ("a dotted package", "a.b", [["test_a"]], package_bad % "'a.b'"),
                ("a package of non-ASCII letters", "pké", [["test_a"]], package_bad % "'pk\\xe9'")):
            with self.subTest(label):
                with contextlib.redirect_stdout(io.StringIO()) as seen:
                    with self.assertRaises(ValueError) as ctx:
                        ci_shards.run_workers(package, parent, groups)
                self.assertEqual(seen.getvalue(), "")  # a run with no worker must not pass, and nothing is started on a bad name
                self.assertEqual(str(ctx.exception), message)


class CommandLineTest(unittest.TestCase):
    def cli(self, *argv):
        """The real command line on the real tests directory. A wrong split could make it run the whole suite, and this module
        with it: the child carries NESTED so that a nested call stops here at once, and a run over 300 s is killed with its
        whole process group (its workers too) and fails the test."""
        self.assertNotIn(NESTED, os.environ)
        proc = subprocess.Popen([sys.executable, "-m", "tests.ci_shards"] + list(argv), cwd=REPO, stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, universal_newlines=True, env=dict(os.environ, **{NESTED: "1"}),
                                start_new_session=True)
        try:
            out, err = proc.communicate(timeout=300)
        except subprocess.TimeoutExpired:
            os.killpg(proc.pid, signal.SIGKILL)
            proc.communicate()
            self.fail("ci_shards %s ran for over 300 s" % " ".join(argv))
        return subprocess.CompletedProcess(proc.args, proc.returncode, out, err)

    def test_refusal_exits_two(self):
        p = self.cli("--shards", "0", "--index", "1")
        self.assertEqual((p.returncode, p.stdout), (2, ""))
        self.assertIn("ci_shards: refused: --shards needs a whole number", p.stderr)
        p = self.cli("--shards", "100000", "--index", "1")  # reads the real tests/: more shards than modules
        self.assertEqual((p.returncode, p.stdout), (2, ""))
        self.assertIn("asks for more shards than the %d test modules" % len(real_modules()), p.stderr)

    def test_lightest_shard_of_the_real_tree_runs_and_passes(self):  # one real module through the real command line
        count = len(real_modules())
        p = self.cli("--shards", str(count), "--index", str(count))
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        lines = p.stdout.splitlines()
        self.assertRegex(lines[0], r"ci_shards: shard %d of %d: 1 modules, weight 1$" % (count, count))
        self.assertRegex(lines[1], r"^  tests\.test_[a-z_]+$")
        self.assertRegex(p.stdout, r"(?m)^Ran \d+ tests? in ")  # unittest's own summary, on stdout
        self.assertRegex(p.stdout, r"(?m)^OK")

    def test_workers_on_the_real_command_line(self):  # rows 2, 6: one real module in one real worker process
        count = len(real_modules())
        p = self.cli("--shards", str(count), "--index", str(count), "--workers", "3")
        self.assertEqual((p.returncode, p.stderr), (0, ""), p.stdout)
        before, found = blocks(p.stdout)
        self.assertRegex(before, r"^ci_shards: shard %d of %d: 1 modules, weight 1\n  tests\.test_[a-z_]+\n$" % (count, count))
        self.assertEqual(len(found), 1)
        self.assertRegex(found[0][0], r"^ci_shards: worker 1 of 1: tests\.test_[a-z_]+$")
        self.assertRegex(found[0][1], r"(?m)^Ran \d+ tests? in ")
        self.assertRegex(found[0][1], r"(?m)^OK$")

    def test_workers_refusal_on_the_real_command_line(self):  # rows 3, 0b
        for text in ("9", "0", "٣", "\U0001FAE8", "9" * 4301):
            # 100000 shards is refused later (more shards than the real modules): a broken --workers check then fails the message
            # below at once, and never starts a shard of the real suite
            p = self.cli("--shards", "100000", "--index", "1", "--workers", text)
            self.assertEqual((p.returncode, p.stdout), (2, ""), text)
            self.assertTrue(p.stderr.startswith("ci_shards: refused: --workers needs a whole number from 1 to 8"), p.stderr)


class SourcePinTest(unittest.TestCase):
    def test_the_number_line_is_byte_identical(self):  # row 10: the CI3.py id ci3-killed targeted this line; dropped at phase 1 (owner 3b / V2-64)
        with open(os.path.join(TESTS, "ci_shards.py"), encoding="utf-8") as fh:
            lines = fh.read().split("\n")
        want = ('NUMBER = re.compile(r"[1-9][0-9]{0,5}")  # at most six digits, so int() never sees long text (4300-digit limit '
                'of 3.11+)')
        self.assertEqual(lines.count(want), 1)
        self.assertEqual(sum(ln.startswith("NUMBER = ") for ln in lines), 1)


class WorkflowTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = sa.read_text(os.path.join(REPO, sa.WORKFLOW))
        cls.gates = sa.job_text(cls.text, "gates")
        cls.shard = sa.job_text(cls.text, "shard")

    def test_shard_matrix_is_the_run_lines_count(self):  # W4
        values = sa.flow_items(self.shard, "shard")
        self.assertEqual(values, [["1", "2", "3", "4", "5"]])
        runs = [st["run"] for st in sa.steps(self.shard) if "run" in st]
        # Task CIdocs (edited on purpose): the shard job also runs the gates after the suite, in shard 3 (pinned in test_self_adoption)
        # Task CImut.T5 (edited on purpose): the suite line gains --workers (3 on macOS, 1 on ubuntu; pinned as sa.SUITE)
        self.assertEqual(runs, [sa.SUITE, "python -m gates index", "|", sa.RUN_ALL])
        runs = runs[:1]
        count = int(re.search(r"--shards (\d+) ", runs[0]).group(1))
        self.assertEqual(values[0], [str(i) for i in range(1, count + 1)])
        self.assertEqual(sa.oses(self.shard), sa.oses(self.gates))
        self.assertEqual(sa.pythons(self.shard), sa.pythons(self.gates))
        self.assertEqual(sa.oses(self.shard), [["ubuntu-24.04", "macos-15"]])
        self.assertEqual(sa.pythons(self.shard), [['"3.9"', '"3.13"']])
        self.assertLessEqual(count, len(real_modules()))  # every shard of the workflow is non-empty

    def test_macos_cells_run_three_workers_and_ubuntu_one(self):  # row 9: the macos-15 runner has 3 vCPU (ci-workflow-review.md 2-3)
        run = [st["run"] for st in sa.steps(self.shard) if "run" in st][0]
        self.assertEqual(run, "python -m tests.ci_shards --shards 5 --index ${{ matrix.shard }} "
                              "--workers ${{ matrix.os == 'macos-15' && 3 || 1 }}")
        expression = re.search(r"--workers \$\{\{ (.*) \}\}$", run).group(1)
        condition, then, other = re.fullmatch(r"matrix\.os == '([a-z0-9.-]+)' && (\d+) \|\| (\d+)", expression).groups()
        os_cells = sa.oses(self.shard)[0]
        self.assertEqual(os_cells, ["ubuntu-24.04", "macos-15"])
        # GitHub's `a && b || c` is b when a is true and b is not 0 or empty, else c: a cell named by the condition gets b, the others c
        got = {cell: int(then) if cell == condition else int(other) for cell in os_cells}
        self.assertEqual(got, {"ubuntu-24.04": 1, "macos-15": 3})

    def test_failfast_cancels_shards_but_gates_still_fail(self):  # Task CIfailfast
        # the shard job fails fast on a pull request only; the gates job keeps fail-fast false, runs always, needs the shard job and
        # fails on a cancelled shard (a fail-fast failure leaves its siblings cancelled)
        self.assertEqual([ln for ln in sa.code_lines(self.shard) if "fail-fast" in ln],
                         ["      fail-fast: ${{ github.event_name == 'pull_request' }}"])
        self.assertEqual([ln for ln in sa.code_lines(self.gates) if "fail-fast" in ln], ["      fail-fast: false"])
        self.assertIn("    needs: shard", sa.code_lines(self.gates))
        self.assertIn("    if: always()", sa.code_lines(self.gates))
        p = subprocess.run(["bash", "-e", "-c", self.first_step_script()], env={"SHARD_RESULT": "cancelled", "PATH": os.environ["PATH"]},
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True)
        self.assertEqual(p.returncode, 1)
        self.assertIn("result: cancelled", p.stderr)

    def first_step_script(self):
        first = sa.steps(self.gates)[0]
        self.assertEqual(first["name"], "Require every shard")
        return sa.PullRequestJobTest.step_script(self.gates, first["name"])

    def test_gates_first_step_passes_only_on_success(self):  # W2: the step's shell text under bash, one run per value
        script = self.first_step_script()
        self.assertEqual(sa.steps(self.gates)[0]["SHARD_RESULT"], "${{ needs.shard.result }}")
        self.assertNotIn("${{", script)  # the value reaches the shell through env, never through the run text
        rc = {}
        for value in ("success", "failure", "cancelled", "skipped", "", "SUCCESS", "success ", "successful", "success\n",
                      "*", "$(true)"):
            p = subprocess.run(["bash", "-e", "-c", script], env={"SHARD_RESULT": value, "PATH": os.environ["PATH"]},
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True)
            rc[value] = p.returncode
            if value != "success":
                self.assertIn("result: %s" % value, p.stderr)
            else:
                self.assertEqual((p.stdout, p.stderr), ("", ""))
        self.assertEqual(rc.pop("success"), 0)
        self.assertEqual(set(rc.values()), {1}, rc)
        p = subprocess.run(["bash", "-e", "-c", script], env={"PATH": os.environ["PATH"]}, stdout=subprocess.PIPE,
                           stderr=subprocess.PIPE)  # the variable is not set at all
        self.assertEqual(p.returncode, 1)


if __name__ == "__main__":
    unittest.main()
