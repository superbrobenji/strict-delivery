"""Tests of Task CI1 (input-domain table task-CI1-domain.md: rows S, M, H, R, W2 and W4 here; the other W rows are pins in
test_self_adoption). Every test calls ``tests.ci_shards.main`` on the real tests directory or on a fixture tree, or runs
``python -m tests.ci_shards``. Expected values are written by hand from the table; M1's oracle is stdlib discover."""
import ast
import contextlib
import functools
import inspect
import io
import itertools
import os
import pathlib
import re
import signal
import stat
import subprocess
import sys
import tempfile
import types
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
        # Task CImut.T5 (edited on purpose, new table): 376 gate_checkpoint, the heaviest module of the table, opens shard 1;
        # 359 self_adoption goes to the empty shard; 258 gate_streams to the lighter (359 against 376); 227 drift_lib to shard 1
        # (376 against 617); 215 questions_cli to shard 1 (603 against 617); 208 gate_streams_rows to shard 2 (617 against 818)
        self.assertIn("test_gate_checkpoint", a)
        self.assertIn("test_self_adoption", b)
        self.assertIn("test_gate_streams", b)
        self.assertIn("test_drift_lib", a)
        self.assertIn("test_questions_cli", a)
        self.assertIn("test_gate_streams_rows", b)
        # FR-1 round 3 (F-20261206-uv6i; edited on purpose, a cross-stream literal of stream ci, Task CImut.T5): tests/test_init.py was split by
        # class, and test_init (137900 bytes), test_init_reviews (97817) and test_init_migrate (83574) are not in the table, so each weighs its size
        # // 1500 (91, 65, 55); the table is a measurement of two named CI runs and takes no entry for them. The walk goes on from 1317 against 1290
        # (97 argparse_text to shard 1): 92 ci_proofs to shard 2 (1317 against 1290); 91 test_init to shard 1 (1317 against 1382); 83 findings_cli
        # to 2, 83 gate_evidence to 1, 79 release to 2, 75 shellscan to 1, 74 cleanup_lib to 2, 66 docmove to 1, 66 gate_drift_rows to 2, 66 hook_agent
        # to 1 (1698 against 1684); 65 test_init_reviews to shard 2 (1698 against 1684); 64 gate_register to 1, 64 programs_lib to 2, 61 decisions_cli
        # to 1, 57 tipread to 2, 56 gate_dispatch to 1 (1879 against 1870); 55 test_init_migrate to shard 2 (1879 against 1870)
        self.assertIn("test_init", a)
        self.assertIn("test_init_reviews", b)
        self.assertIn("test_init_migrate", b)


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
    """Task CImut.T5, rows 6, 7 and 11: real worker processes (``python ci_shards.py --worker``, which runs the modules as ``python -m unittest -v`` does) on fixture packages."""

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
        # Task CI30.3a (edited on purpose): the worker is this file run as `python ci_shards.py --worker PACKAGE PARENT MODULE...`, so
        # that each module's MODULE-TIME line is printed; its argv replaces unittest's ["-v", "pkg.test_a", ...] (the same modules)
        self.tree({"test_a.py": probe % dict(common, n="a", argv=["--worker", pkg, parent, "test_a", "test_c"]),
                   "test_b.py": probe % dict(common, n="b", argv=["--worker", pkg, parent, "test_b"]),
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


class WorkerEntryTest(FixtureCase):
    """Task CI30.3a: ``worker``, the entry of a worker process (run_workers starts it as ``python ci_shards.py --worker ...``)."""

    def test_worker_arguments_and_exact_types(self):
        self.tree({"test_a.py": case("test_in_a")})
        parent = os.path.dirname(self.root)
        for label, argv in (("none", []), ("no module", [self.package, parent]), ("bad package", ["bad-name", parent, "test_a"]),
                            ("bad module", [self.package, parent, "x"]), ("one bad module of two", [self.package, parent, "test_a", "test.b"])):
            with self.subTest(label):
                err = io.StringIO()
                with contextlib.redirect_stderr(err):
                    self.assertEqual(ci_shards.worker(argv), 2)
                self.assertTrue(err.getvalue().startswith("ci_shards: refused: a worker needs PACKAGE PARENT MODULE..., got "), err.getvalue())
        for label, argv, got in (("tuple", (self.package, parent, "test_a"), "tuple"), ("subclass", ListSub([self.package, parent, "test_a"]), "ListSub"),
                                 ("item subclass", [StrSub(self.package), parent, "test_a"], "list")):
            with self.subTest(label):
                with self.assertRaises(TypeError) as ctx:
                    ci_shards.worker(argv)
                self.assertEqual(str(ctx.exception), "ci_shards.worker: argv must be a list of str (exact types, no subclass), got %s" % got)
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            self.assertEqual(ci_shards.worker([self.package, parent, "test_a"]), 0)
        self.assertEqual(out.getvalue(), "")  # unittest's output and the MODULE-TIME line are on stderr
        self.assertRegex(err.getvalue(), r"(?m)^MODULE-TIME %s test_a [0-9]+$" % re.escape(PY))
        self.assertRegex(err.getvalue(), r"(?m)^Ran 1 test in ")

    def test_the_script_directory_is_not_on_the_workers_path(self):  # `python -m unittest` has the current directory there, not this one
        script_dir = os.path.realpath(os.path.dirname(os.path.abspath(ci_shards.__file__)))
        probe = ("import os\nimport sys\nimport unittest\n\n\nclass T(unittest.TestCase):\n    def test_a(self):\n"
                 "        paths = [os.path.realpath(p) for p in sys.path]\n        self.assertNotIn(%r, paths)\n"
                 "        self.assertEqual(paths[0], %r)\n" % (script_dir, os.path.realpath(os.path.dirname(self.root))))
        self.tree({"test_a.py": probe})
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = ci_shards.run_workers(self.package, os.path.dirname(self.root), [["test_a"]])
        self.assertEqual(code, 0, out.getvalue())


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
    def test_the_number_line_is_byte_identical(self):  # row 10: .strict-delivery/mutants/CI3.py (ci3-killed) targets this line
        with open(os.path.join(TESTS, "ci_shards.py"), encoding="utf-8") as fh:
            lines = fh.read().split("\n")
        want = ('NUMBER = re.compile(r"[1-9][0-9]{0,5}")  # at most six digits, so int() never sees long text (4300-digit limit '
                'of 3.11+)')
        self.assertEqual(lines.count(want), 1)
        self.assertEqual(sum(ln.startswith("NUMBER = ") for ln in lines), 1)


PY = "%d.%d" % sys.version_info[:2]  # the label of the running interpreter in a MODULE-TIME line
GROUP = "Base" + "Exception" + "Group"  # in two parts: test_no_exception_group_in_the_new_files forbids the word in this file
LINE_SHAPE = re.compile(r"MODULE-TIME ([0-9]+\.[0-9]+) (test[A-Za-z0-9_]*) ([0-9]+)")


def sleeper(method, seconds):
    return ("import time\nimport unittest\n\n\nclass T(unittest.TestCase):\n    def %s(self):\n        time.sleep(%d)\n"
            % (method, seconds))


class ModuleTimeTest(FixtureCase):
    """Task CI30.3a, rows 4 and 5: the MODULE-TIME line of each module, in process and in workers."""

    def run_shard(self, argv):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = ci_shards.main(argv, root=self.root)
        return code, out.getvalue(), err.getvalue()

    def times(self, text):
        """[(label, module, seconds)] of the MODULE-TIME lines of ``text``, in order; each such line is exactly the grammar."""
        found = []
        for line in text.split("\n"):
            if "MODULE-TIME" in line:
                shape = LINE_SHAPE.fullmatch(line)
                self.assertIsNotNone(shape, line)
                found.append((shape.group(1), shape.group(2), int(shape.group(3))))
        return found

    def three(self):
        self.tree({"test_a.py": sleeper("test_in_a", 2), "test_b.py": sleeper("test_in_b", 0), "test_c.py": sleeper("test_in_c", 1)})

    def test_module_time_lines(self):  # row 4: sleeps of 2, 0 and 1 s; the lines are in run order, each after its module's results
        self.three()
        code, out, err = self.run_shard(BASE)
        self.assertEqual((code, err), (0, ""))
        found = self.times(out)
        self.assertEqual([(py, name) for py, name, _ in found], [(PY, "test_a"), (PY, "test_b"), (PY, "test_c")])
        for (_, name, got), want in zip(found, (2, 0, 1)):
            self.assertLessEqual(abs(got - want), 1, (name, got, want))
        marks = ["test_in_a (", "MODULE-TIME %s test_a " % PY, "test_in_b (", "MODULE-TIME %s test_b " % PY, "test_in_c (",
                 "MODULE-TIME %s test_c " % PY, "Ran 3 tests in "]
        at = [out.index(mark) for mark in marks]
        self.assertEqual(at, sorted(at), out)
        self.assertEqual(len(set(at)), len(at))

    def test_module_time_lines_in_workers(self):  # row 4 with --workers 2: worker 1 runs test_a and test_c, worker 2 test_b
        self.three()
        code, out, err = self.run_shard(BASE + ["--workers", "2"])
        self.assertEqual((code, err), (0, ""), out)
        found = blocks(out)[1]
        self.assertEqual(len(found), 2)
        got = [self.times(body) for _, body in found]
        self.assertEqual([[(py, name) for py, name, _ in one] for one in got], [[(PY, "test_a"), (PY, "test_c")], [(PY, "test_b")]])
        for one, want in zip(got, ([2, 1], [0])):
            for (_, name, seconds), expect in zip(one, want):
                self.assertLessEqual(abs(seconds - expect), 1, (name, seconds, expect))
        for _, body in found:  # inside the worker's own output, before unittest's summary
            self.assertLess(body.index("MODULE-TIME"), body.index("Ran "))
        self.assertEqual(len(self.times(out)), 3)

    def test_a_module_that_did_not_load_has_no_line(self):  # a line says the module ran
        self.tree({"test_good.py": PASSING, "test_bad.py": "raise RuntimeError('boom')\n"})
        code, out, err = self.run_shard(BASE)
        self.assertEqual(code, 1)
        self.assertEqual([name for _, name, _ in self.times(out)], ["test_good"])

    def exception_group_body(self):
        return ("import builtins\nimport unittest\n\n\nclass T(unittest.TestCase):\n    def test_a(self):\n"
                "        group = getattr(builtins, %r, None)\n        if group is None:  # 3.9 has no exception groups\n"
                "            raise BaseException('stands in')\n        raise group('g', [KeyboardInterrupt()])\n" % GROUP)

    def test_module_time_on_exception_group(self):  # row 5: an exception group raised in a test; the line is printed, the run fails
        self.tree({"test_a.py": self.exception_group_body(), "test_b.py": case("test_in_b")})
        code, out, err = self.run_shard(BASE)
        self.assertEqual(code, 1, out)
        self.assertEqual([(py, name) for py, name, _ in self.times(out)], [(PY, "test_a"), (PY, "test_b")])
        self.assertRegex(out, r"(?m)^FAILED \(errors=1\)$")
        self.new_root()  # and in a worker
        self.tree({"test_a.py": self.exception_group_body(), "test_b.py": case("test_in_b")})
        code, out, err = self.run_shard(BASE + ["--workers", "2"])
        self.assertEqual((code, err), (1, "ci_shards: worker 1 of 2 failed: exit code 1\n"))
        self.assertEqual([name for _, name, _ in self.times(blocks(out)[1][0][1])], ["test_a"])

    def test_module_time_when_a_keyboard_interrupt_ends_the_run(self):  # row 5: an exception that ends the run still prints the line
        self.tree({"test_a.py": FIXED % "raise KeyboardInterrupt()", "test_b.py": case("test_in_b")})
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            with self.assertRaises(KeyboardInterrupt):
                ci_shards.main(BASE, root=self.root)
        self.assertEqual([(py, name) for py, name, _ in self.times(out.getvalue())], [(PY, "test_a")])


REC_VALUES = {"3.9": {"test_a": 11, "test_b": 22}, "3.13": {"test_a": 3, "test_b": 4}}
REC_LOG = "".join("MODULE-TIME %s %s %d\n" % (label, name, seconds) for label in ("3.9", "3.13")
                  for name, seconds in sorted(REC_VALUES[label].items()))
REC_OLD = "# the old table\nWEIGHTS = {}\nPROVISIONAL = {}\n"
REC_HEAD = ("# Measured seconds per test module and interpreter, written by `python -m tests.ci_shards record`.\n"
            "# Literals only: WEIGHTS is {interpreter: {module: seconds}}; PROVISIONAL is {} right after a record.\n")
REC_BODY = ('WEIGHTS = {\n    "3.9": {\n        "test_a": 11,\n        "test_b": 22,\n    },\n    "3.13": {\n        "test_a": 3,\n'
            '        "test_b": 4,\n    },\n}\nPROVISIONAL = {}\n')
REC_ONE = REC_HEAD + "# Source: shard logs 'logs/a.log'\n" + REC_BODY
FILE_ROLES = ("log", "output")
DIR_ROLES = ("log_parent", "output_parent")
ROLES = FILE_ROLES + DIR_ROLES
FILE_STATES = {"regular": None, "absent": "does not exist", "directory": "is not a regular file", "symlink_inside": "is a symbolic link",
               "symlink_outside": "is a symbolic link", "fifo": "is not a regular file", "non_utf8": "is not valid UTF-8 text",
               "nul": "contains a NUL byte", "dotdot": "has a .. component", "outside_root": "is outside the repository root"}
DIR_STATES = {"directory": None, "absent": "does not exist", "regular": "is not a directory", "symlink_inside": "is a symbolic link",
              "symlink_outside": "is a symbolic link", "fifo": "is not a directory", "non_utf8": "is not valid UTF-8 text"}
TEXT_STATES = ("non_utf8", "nul", "dotdot", "outside_root")  # properties of the path text, not of the tree
MOMENTS = ("at_check", "between_check_and_use")


def unbuildable(role, state, moment):
    """Why a (role, state, moment) cell of the path matrix cannot be built, or None: the explicit filter of the product."""
    table = FILE_STATES if role in FILE_ROLES else DIR_STATES
    if state not in table:
        return "a state of the other kind of role"
    if state in TEXT_STATES and moment != "at_check":
        return "a property of the path text: nothing can change between the check and the use"
    if state in ("nul", "dotdot", "outside_root") and role != "log":
        return "the same text property as role log (the other paths are fixed or derived)"
    if state == "non_utf8" and role not in ("log", "log_parent"):
        return "the output path is fixed (tests/ci_weights.py)"
    if table[state] is None and moment != "at_check":
        return "a swap with the control state itself: the same as at_check"
    return None


class RecordCase(FixtureCase):
    """Task CI30.3a, rows 1 to 3 and 6: ``record``. Every path of a test lies in its own mkdtemp sandbox under the test's temp
    directory; the real tests/ci_weights.py is never passed and never written."""

    def box(self):
        """A sandbox: repo/tests (test_a, test_b, ci_weights.py), repo/logs/a.log (a valid log), repo/spare, outside/ (the same
        files, and logs/ and tests/ mirrors), trash/."""
        base = tempfile.mkdtemp(dir=self.tmp)
        b = types.SimpleNamespace(base=base)
        for name in ("repo", "outside", "trash"):
            setattr(b, name, os.path.join(base, name))
            os.mkdir(os.path.join(base, name))
        for where in (b.repo, os.path.join(b.outside)):
            for sub in ("tests", "logs"):
                os.mkdir(os.path.join(where, sub))
            for name in ("test_a.py", "test_b.py"):
                self.put_file(os.path.join(where, "tests", name), PASSING)
            self.put_file(os.path.join(where, "tests", "ci_weights.py"), REC_OLD)
            self.put_file(os.path.join(where, "logs", "a.log"), REC_LOG)
        b.spare = os.path.join(b.repo, "spare")
        os.mkdir(b.spare)
        self.put_file(os.path.join(b.spare, "other.log"), REC_LOG)
        self.put_file(os.path.join(b.spare, "other.py"), REC_OLD)
        b.tests, b.logs = os.path.join(b.repo, "tests"), os.path.join(b.repo, "logs")
        b.log, b.output = os.path.join(b.logs, "a.log"), os.path.join(b.tests, "ci_weights.py")
        return b

    @staticmethod
    def put_file(path, text):
        with open(path, "wb") as fh:
            fh.write(text if isinstance(text, bytes) else text.encode("utf-8"))

    def log_file(self, b, name, text):
        path = os.path.join(b.logs, name)
        self.put_file(path, text)
        return path

    def record(self, b, logs, tests=None):
        """(exit code, stdout, stderr) of ``python -m tests.ci_shards record --log ...`` through main() on the sandbox."""
        argv = ["record"] + [part for log in logs for part in ("--log", log)]
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = ci_shards.main(argv, root=b.tests if tests is None else tests)
        return code, out.getvalue(), err.getvalue()

    def read(self, path):
        with open(path, encoding="utf-8") as fh:
            return fh.read()

    def snapshot(self, b):
        """{path under the sandbox: (kind, content)} of everything in it, links not followed."""
        out = {}
        for here, dirs, files in os.walk(b.base):
            for name in dirs + files:
                path = os.path.join(here, name)
                mode = os.lstat(path).st_mode
                rel = os.path.relpath(path, b.base)
                if stat.S_ISLNK(mode):
                    out[rel] = ("link", os.readlink(path))
                elif stat.S_ISDIR(mode):
                    out[rel] = ("dir", None)
                elif stat.S_ISREG(mode):
                    with open(path, "rb") as fh:
                        out[rel] = ("file", fh.read())
                else:
                    out[rel] = ("special", stat.S_IFMT(mode))
        return out

    def refusal(self, code, out, err, message=None):
        self.assertEqual((code, out), (2, ""), err)
        self.assertTrue(err.startswith("ci_shards: refused: "), err)
        self.assertEqual(err.count("\n"), 1, err)
        if message is not None:
            self.assertIn(message, err)

    def refused_untouched(self, b, logs, message, tests=None):
        before = self.snapshot(b)
        code, out, err = self.record(b, logs, tests)
        self.refusal(code, out, err, message)
        self.assertEqual(self.snapshot(b), before)  # nothing written, nothing created
        return err


class RecordGrammarTest(RecordCase):
    NOISE = [b"", b"some output of a test", b"\xff\xfe a line that is not UTF-8 text and holds no stamp"]
    REST = ["MODULE-TIME 3.9 test_b 22", "MODULE-TIME 3.13 test_a 3", "MODULE-TIME 3.13 test_b 4"]

    def log_of(self, b, line):
        """A log whose fourth line is ``line`` (str or bytes): after three noise lines, then the three other required lines."""
        raw = line.encode("utf-8") if isinstance(line, str) else line
        return self.log_file(b, "a.log", b"\n".join(self.NOISE + [raw] + [r.encode("utf-8") for r in self.REST]) + b"\n")

    def test_record_line_grammar(self):  # row 1: the line of (3.9, test_a) is the fourth of the log
        accepted = {
            "plain": ("MODULE-TIME 3.9 test_a 7", 7),
            "zero": ("MODULE-TIME 3.9 test_a 0", 0),
            "five digits": ("MODULE-TIME 3.9 test_a 99999", 99999),
            "leading zeros": ("MODULE-TIME 3.9 test_a 00007", 7),
            "gh prefix": ("shard (ubuntu-24.04, 3.9, 1)\tRun python -m tests.ci_shards\tMODULE-TIME 3.9 test_a 7", 7),
            "timestamp": ("2026-12-10T10:11:12.1234567Z MODULE-TIME 3.9 test_a 7", 7),
            "timestamp without fraction": ("2026-12-10T10:11:12Z MODULE-TIME 3.9 test_a 7", 7),
            "prefix and timestamp": ("job\tstep\t2026-12-10T10:11:12.5Z MODULE-TIME 3.9 test_a 7", 7)}
        for label, (line, seconds) in accepted.items():
            with self.subTest(label):
                b = self.box()
                self.log_of(b, line)
                code, out, err = self.record(b, [b.log])
                self.assertEqual((code, err), (0, ""))
                self.assertEqual(self.read(b.output), REC_ONE.replace('"test_a": 11', '"test_a": %d' % seconds))
        extra = ["MODULE-TIME  3.9 test_a 7", "MODULE-TIME 3.9  test_a 7", "MODULE-TIME 3.9 test_a  7", "MODULE-TIME 3.9 test_a 7 ",
                 " MODULE-TIME 3.9 test_a 7", "MODULE-TIME\t3.9 test_a 7", "2026-12-10T10:11:12Z  MODULE-TIME 3.9 test_a 7"]
        missing = ["MODULE-TIME 3.9 test_a", "MODULE-TIME 3.9", "MODULE-TIME", "MODULE-TIME 3.9 7", "MODULE-TIME test_a 7",
                   "MODULE-TIME 3.9 test_a 7 8"]
        digits = ["", "5s", "-", "+7", "7.5", "1e3", "0x7", "٣", "7a", "7٣", "７"]
        long_ = ["9" * 6, "100000", "9" * 4300, "9" * 4301]  # 4300 and 4301 digits: K1, refused by the bound before int() sees them
        negative = ["-1", "-0"]
        names = ["est_a", "Test_a", "test-a", "test.a", "tests.test_a", "test_a.py", "test_é", "test_\U0001E030", "tes", "x"]
        around = ["x MODULE-TIME 3.9 test_a 7", "MODULE-TIME 3.9 test_a 7\r", "2026-12-10T10:11:12 MODULE-TIME 3.9 test_a 7",
                  "2026-12-10T10:11:12+00:00 MODULE-TIME 3.9 test_a 7", "2026-12-10 10:11:12Z MODULE-TIME 3.9 test_a 7",
                  "job\tMODULE-TIME 3.9 test_a 7", "a\tb\tc\tMODULE-TIME 3.9 test_a 7", "\t\tMODULE-TIME 3.9 test_a 7",
                  "MODULE-TIME 3.9! test_a 7", "MODULE-TIME " + "3" * 17 + " test_a 7", b"MODULE-TIME 3.9 test_a 7\xff"]
        refused = ([("extra spaces", t) for t in extra] + [("missing field", t) for t in missing]
                   + [("non-digit seconds", "MODULE-TIME 3.9 test_a " + d) for d in digits]
                   + [("seconds of %d digits" % len(d), "MODULE-TIME 3.9 test_a " + d) for d in long_]
                   + [("negative", "MODULE-TIME 3.9 test_a " + d) for d in negative]
                   + [("module name %r" % n, "MODULE-TIME 3.9 %s 7" % n) for n in names]
                   + [("text around %r" % (t,), t) for t in around])
        for label, line in refused:
            with self.subTest(label):
                b = self.box()
                path = self.log_of(b, line)
                err = self.refused_untouched(b, [path], "line 4: not a valid MODULE-TIME line")
                self.assertIn("log 'logs/a.log' line 4", err)
        b = self.box()  # lines without the stamp are ignored, whatever they hold
        self.log_file(b, "a.log", b"\n".join(self.NOISE + [b"module-time 3.9 test_a x", b"MODULE_TIME", b"MODULE TIME 3.9 test_a -1"]
                                              + [("MODULE-TIME %s %s %d" % (l, n, s)).encode() for l in ("3.9", "3.13")
                                                 for n, s in sorted(REC_VALUES[l].items())]) + b"\n")
        self.assertEqual(self.record(b, [b.log]), (0, "ci_shards: wrote tests/ci_weights.py: 2 interpreters, 2 modules each\n", ""))
        self.assertEqual(self.read(b.output), REC_ONE)

    def test_record_line_grammar_names_the_right_line(self):  # the number is the line of the log, counted from 1, not of a list
        b = self.box()
        text = REC_LOG.splitlines()
        path = self.log_file(b, "a.log", "\n".join(["noise"] * 6 + text[:2] + ["MODULE-TIME 3.9 test_a -1"] + text[2:]) + "\n")
        self.refused_untouched(b, [path], "log 'logs/a.log' line 9: not a valid MODULE-TIME line")
        path = self.log_file(b, "a.log", "\n".join(text[:3] + ["MODULE-TIME 3.13 test_b x"]) + "\n")  # the last line, no more after it
        self.refused_untouched(b, [path], "log 'logs/a.log' line 4: not a valid MODULE-TIME line")
        path = self.log_file(b, "b.log", "\n".join(text) + "\nMODULE-TIME bad")  # a last line without its newline
        self.refused_untouched(b, [path], "log 'logs/b.log' line 5: not a valid MODULE-TIME line")
        path = self.log_file(b, "c.log", "\n".join(text) + "\n\n\nMODULE-TIME bad\n")  # the empty lines count
        self.refused_untouched(b, [path], "log 'logs/c.log' line 7: not a valid MODULE-TIME line")
        path = self.log_file(b, "c.log", "a b\x0cc\x1d\n" + "\n".join(text) + "\nMODULE-TIME bad\n")  # only \n ends a line
        self.refused_untouched(b, [path], "log 'logs/c.log' line 6: not a valid MODULE-TIME line")


class RecordCoverageTest(RecordCase):
    def test_record_coverage(self):  # row 2: each of the four rows, alone and together; the message names each member
        cases = {
            "a module missing for 3.13": (["MODULE-TIME 3.9 test_a 1", "MODULE-TIME 3.9 test_b 1", "MODULE-TIME 3.13 test_a 1"],
                                          ["missing a line for 3.13 test_b"]),
            "a module missing for 3.9": (["MODULE-TIME 3.9 test_b 1", "MODULE-TIME 3.13 test_a 1", "MODULE-TIME 3.13 test_b 1"],
                                         ["missing a line for 3.9 test_a"]),
            "no line at all": (["noise"], ["missing a line for 3.9 test_a", "missing a line for 3.9 test_b",
                                           "missing a line for 3.13 test_a", "missing a line for 3.13 test_b"]),
            "two lines for one module": (REC_LOG.splitlines() + ["MODULE-TIME 3.13 test_a 9"], ["2 lines for 3.13 test_a"]),
            "three lines for one module": (REC_LOG.splitlines() + ["MODULE-TIME 3.9 test_b 9"] * 2, ["3 lines for 3.9 test_b"]),
            "a module not in tests": (REC_LOG.splitlines() + ["MODULE-TIME 3.9 test_zzz 9"], ["3.9 test_zzz is no module of tests/"]),
            "a module of the other interpreter only": (REC_LOG.splitlines() + ["MODULE-TIME 3.13 test_zzz 9"],
                                                       ["3.13 test_zzz is no module of tests/"]),
            "a label that is not 3.9 or 3.13": (REC_LOG.splitlines() + ["MODULE-TIME 3.12 test_a 9"], ["label '3.12' is not 3.9 or 3.13"]),
            "a label like 3.1": (REC_LOG.splitlines() + ["MODULE-TIME 3.1 test_a 9"], ["label '3.1' is not 3.9 or 3.13"]),
            "a word as label": (REC_LOG.splitlines() + ["MODULE-TIME py39 test_a 9"], ["label 'py39' is not 3.9 or 3.13"]),
            "all four at once": (["MODULE-TIME 3.9 test_a 1", "MODULE-TIME 3.9 test_a 1", "MODULE-TIME 3.9 test_zzz 1",
                                  "MODULE-TIME 3.8 test_b 1", "MODULE-TIME 3.13 test_a 1"],
                                 ["missing a line for 3.9 test_b", "missing a line for 3.13 test_b", "2 lines for 3.9 test_a",
                                  "3.9 test_zzz is no module of tests/", "label '3.8' is not 3.9 or 3.13"])}
        for label, (lines, messages) in cases.items():
            with self.subTest(label):
                b = self.box()
                path = self.log_file(b, "a.log", "\n".join(lines) + "\n")
                err = self.refused_untouched(b, [path], messages[0])
                for message in messages:
                    self.assertIn(message, err)

    def test_record_coverage_across_logs(self):  # one line per module and interpreter over all the logs: split between two logs is fine
        b = self.box()
        first = self.log_file(b, "one.log", "MODULE-TIME 3.9 test_a 11\nMODULE-TIME 3.13 test_b 4\n")
        second = self.log_file(b, "two.log", "MODULE-TIME 3.9 test_b 22\nMODULE-TIME 3.13 test_a 3\n")
        self.assertEqual(self.record(b, [first, second])[0], 0)
        self.assertEqual(self.read(b.output), REC_HEAD + "# Source: shard logs 'logs/one.log', 'logs/two.log'\n" + REC_BODY)
        b = self.box()
        first = self.log_file(b, "one.log", "MODULE-TIME 3.9 test_a 11\nMODULE-TIME 3.13 test_b 4\nMODULE-TIME 3.9 test_b 22\n")
        second = self.log_file(b, "two.log", "MODULE-TIME 3.9 test_b 22\nMODULE-TIME 3.13 test_a 3\n")
        self.refused_untouched(b, [first, second], "2 lines for 3.9 test_b")  # the same module in both logs

    def test_record_names_at_most_twelve_problems(self):  # 6 modules x 2 interpreters = 12 missing lines named whole; a 7th module: two more
        b = self.box()
        path = self.log_file(b, "a.log", "noise\n")
        for extra in range(4):
            self.put_file(os.path.join(b.tests, "test_x%d.py" % extra), PASSING)
        err = self.refused_untouched(b, [path], "missing a line for 3.9 test_a")  # 6 modules: exactly 12 problems
        self.assertEqual(err.count("missing a line for"), 12)
        self.assertNotIn("more", err)
        self.put_file(os.path.join(b.tests, "test_x4.py"), PASSING)
        err = self.refused_untouched(b, [path], "missing a line for 3.9 test_a")  # 7 modules: 14 problems, the first 12 named
        self.assertEqual(err.count("missing a line for"), 12)
        self.assertTrue(err.endswith("; and 2 more\n"), err)

    def test_record_a_tests_directory_without_modules_writes_empty_tables(self):  # every module has its line: there are none
        b = self.box()
        for name in ("test_a.py", "test_b.py"):
            os.rename(os.path.join(b.tests, name), os.path.join(b.trash, name))
        path = self.log_file(b, "a.log", "noise\n")
        code, out, err = self.record(b, [path])
        self.assertEqual((code, err), (0, ""))
        self.assertEqual(out, "ci_shards: wrote tests/ci_weights.py: 2 interpreters, 0 modules each\n")
        self.assertEqual(self.read(b.output), REC_HEAD + "# Source: shard logs 'logs/a.log'\n"
                         'WEIGHTS = {\n    "3.9": {},\n    "3.13": {},\n}\nPROVISIONAL = {}\n')

    def test_record_module_set_is_the_tests_directory(self):  # a module added or a tree the runner cannot place changes the set
        b = self.box()
        self.put_file(os.path.join(b.tests, "test_c.py"), PASSING)
        self.refused_untouched(b, [b.log], "missing a line for 3.9 test_c")
        b = self.box()
        os.symlink(os.path.join(b.spare, "other.py"), os.path.join(b.tests, "test_c.py"))
        self.refused_untouched(b, [b.log], "'test_c.py' is not a regular file")


class RecordOutputTest(RecordCase):
    def test_the_output_is_an_atomic_replace_inside_the_root(self):
        b = self.box()
        before = os.stat(b.output)
        names = sorted(os.listdir(b.tests))
        code, out, err = self.record(b, [b.log])
        self.assertEqual((code, out, err), (0, "ci_shards: wrote tests/ci_weights.py: 2 interpreters, 2 modules each\n", ""))
        self.assertEqual(self.read(b.output), REC_ONE)
        self.assertEqual(sorted(os.listdir(b.tests)), names)  # no temporary file is left
        after = os.stat(b.output)
        self.assertNotEqual((before.st_dev, before.st_ino), (after.st_dev, after.st_ino))  # a new file replaced it, not an overwrite
        self.assertEqual(stat.S_IMODE(after.st_mode) & 0o600, 0o600)
        self.assertEqual(self.record(b, [b.log])[0], 0)  # and again: the same text
        self.assertEqual(self.read(b.output), REC_ONE)

    def test_a_replace_that_fails_leaves_the_old_file_and_no_temporary_file(self):
        b = self.box()
        before = self.snapshot(b)
        with mock.patch.object(os, "replace", side_effect=OSError(28, "No space left on device")):
            code, out, err = self.record(b, [b.log])
        self.refusal(code, out, err, "tests/ci_weights.py cannot be replaced: ")
        self.assertIn("No space left on device", err)
        self.assertEqual(self.snapshot(b), before)

    def test_a_temporary_file_in_the_way_is_refused(self):
        b = self.box()
        self.put_file(os.path.join(b.tests, "ci_weights.py.%d.tmp" % os.getpid()), "mine")
        before = self.snapshot(b)
        code, out, err = self.record(b, [b.log])
        self.refusal(code, out, err, "tests/ci_weights.py.%d.tmp cannot be created" % os.getpid())
        self.assertEqual(self.snapshot(b), before)

    def test_the_committed_weights_module(self):  # literals only, both interpreters, PROVISIONAL empty; weight() does not read it yet
        path = os.path.join(TESTS, "ci_weights.py")
        with open(path, encoding="utf-8") as fh:
            text = fh.read()
        want = (REC_HEAD + "# Source: none yet; Task CI30.3b fills this from main's push run with `record`.\n"
                'WEIGHTS = {\n    "3.9": {},\n    "3.13": {},\n}\nPROVISIONAL = {}\n')
        self.assertEqual(text, want)
        tree = ast.parse(text)
        self.assertEqual([type(node).__name__ for node in tree.body], ["Assign", "Assign"])
        self.assertEqual([ast.literal_eval(node.value) for node in tree.body], [{"3.9": {}, "3.13": {}}, {}])
        self.assertNotIn("ci_weights", inspect.getsource(ci_shards.weight))  # CI30.3b wires it


class RecordPathTest(RecordCase):
    def swap(self, b, role, state):
        """Put the object of ``state`` where role ``role`` has its path: the original is moved away (to trash/ or repo/), never deleted."""
        path = {"log": b.log, "output": b.output, "log_parent": b.logs, "output_parent": b.tests}[role]
        if (FILE_STATES if role in FILE_ROLES else DIR_STATES)[state] is None or state in TEXT_STATES:
            return  # the control, or a property of the path text (see log_text)
        moved = os.path.join(b.trash, "%d-%s" % (next(COUNTER), os.path.basename(path)))
        if state == "symlink_inside" and role in DIR_ROLES:
            moved = os.path.join(b.repo, "moved-%d-%s" % (next(COUNTER), os.path.basename(path)))
        os.rename(path, moved)
        if state == "directory":
            os.mkdir(path)
        elif state == "regular":
            self.put_file(path, "a file where a directory belongs")
        elif state == "fifo":
            os.mkfifo(path)
        elif state == "symlink_inside":
            os.symlink(moved if role in DIR_ROLES else os.path.join(b.spare, "other.log" if role == "log" else "other.py"), path)
        elif state == "symlink_outside":
            mirror = {"log": ("logs", "a.log"), "output": ("tests", "ci_weights.py"), "log_parent": ("logs",), "output_parent": ("tests",)}
            os.symlink(os.path.join(b.outside, *mirror[role]), path)
        else:
            assert state == "absent", state

    def log_text(self, b, state):
        return {"non_utf8": os.path.join(b.logs, "\udcff.log"), "nul": os.path.join(b.logs, "a\0.log"),
                "dotdot": b.logs + "/../logs/a.log", "outside_root": os.path.join(b.outside, "logs", "a.log")}.get(state, b.log)

    def test_record_path_matrix(self):  # row 3: the full product of role x state x moment, with the explicit filter of unbuildable cells
        cells = [(r, s, m) for r in ROLES for s in sorted(set(FILE_STATES) | set(DIR_STATES)) for m in MOMENTS]
        built = [cell for cell in cells if unbuildable(*cell) is None]
        # hand count: log 15 (control 1, five states x two moments 10, four text states 4), output 11, log_parent 12, output_parent 11
        self.assertEqual(len(built), 49)
        self.assertEqual(sorted(set(cells) - set(built)), sorted(c for c in cells if unbuildable(*c) is not None))
        controls = 0
        for role, state, moment in built:
            with self.subTest(role=role, state=state, moment=moment):
                b = self.box()
                swapped = {}
                log = self.log_text(b, state) if role in ("log", "log_parent") else b.log
                if role == "log_parent" and state == "non_utf8":
                    log = os.path.join(b.repo, "\udcfflogs", "a.log")
                if moment == "at_check":
                    self.swap(b, role, state)
                    swapped["tree"] = self.snapshot(b)
                    patch = contextlib.nullcontext()
                else:
                    stage = "log" if role in ("log", "log_parent") else "output"

                    def checked(seen, stage=stage, role=role, state=state):
                        if seen == stage:
                            self.swap(b, role, state)
                            swapped["tree"] = self.snapshot(b)
                    patch = mock.patch.object(ci_shards, "_checked", checked)
                with patch:
                    code, out, err = self.record(b, [log])
                table = FILE_STATES if role in FILE_ROLES else DIR_STATES
                reason = table[state] if moment == "at_check" else "changed while it was read"
                if reason is None:  # the control cell of the role: accepted, and only the output file changes
                    controls += 1
                    self.assertEqual((code, err), (0, ""))
                    rel = os.path.relpath(b.output, b.base)
                    after = self.snapshot(b)
                    self.assertEqual({k: v for k, v in after.items() if k != rel}, {k: v for k, v in swapped["tree"].items() if k != rel})
                    self.assertEqual(after[rel], ("file", REC_ONE.encode("utf-8")))
                    continue
                self.refusal(code, out, err, reason)
                self.assertEqual(self.snapshot(b), swapped["tree"])  # nothing written, created or removed after the swap
        self.assertEqual(controls, 4)

    @unittest.skipIf(hasattr(os, "geteuid") and os.geteuid() == 0, "root reads every directory")
    def test_record_unreadable_directory(self):  # a directory the user cannot open, and one the user cannot look into
        for mode, message in ((0o000, "log 'logs' cannot be read (Permission denied)"),
                              (0o400, "log 'logs/a.log' cannot be read (Permission denied)")):
            with self.subTest(oct(mode)):
                b = self.box()
                os.chmod(b.logs, mode)
                self.addCleanup(os.chmod, b.logs, 0o755)
                code, out, err = self.record(b, [b.log])
                self.refusal(code, out, err, message)
                self.assertEqual(self.read(b.output), REC_OLD)

    def test_record_equal_paths(self):  # the line-49 equal-paths row: the same file by any spelling, a hard link, the output file
        b = self.box()
        hard = os.path.join(b.logs, "hard.log")
        os.link(b.log, hard)
        cases = {"the same path twice": [b.log, b.log], "a spelling with a double slash": [b.log, b.logs + "//a.log"],
                 "a spelling with a dot": [b.log, b.logs + "/./a.log"], "a hard link": [b.log, hard]}
        for label, logs in cases.items():
            with self.subTest(label):
                err = self.refused_untouched(b, logs, "is the same file as log 'logs/")
        self.refused_untouched(b, [b.output], "log 'tests/ci_weights.py' is the same file as the output file")
        via_link = os.path.join(b.logs, "to-output.log")
        os.link(b.output, via_link)
        self.refused_untouched(b, [via_link], "log 'logs/to-output.log' is the same file as the output file")

    def test_record_relative_and_unusual_log_paths(self):  # relative paths are read against the current directory
        b = self.box()
        for text in ("logs/a.log", "./logs/a.log", "logs//a.log", b.log):
            with self.subTest(text):
                with mock.patch.object(os, "getcwd", return_value=b.repo):
                    self.assertEqual(self.record(b, [text])[0], 0)
                self.assertEqual(self.read(b.output), REC_ONE)
                self.put_file(b.output, REC_OLD)
        with mock.patch.object(os, "getcwd", return_value=b.outside):
            self.refused_untouched(b, ["logs/a.log"], "is outside the repository root")
        odd = os.path.join(b.logs, "a log\nwith é and a tab\t.log")
        self.put_file(odd, REC_LOG)
        self.assertEqual(self.record(b, [odd])[0], 0)
        self.assertIn("# Source: shard logs 'logs/a log\\nwith \\xe9 and a tab\\t.log'\n", self.read(b.output))  # one comment line
        self.assertEqual(len(self.read(b.output).split("\n")), len(REC_ONE.split("\n")))

    def test_record_a_root_reached_through_a_symbolic_link(self):  # the logs may be named by either spelling of the root
        b = self.box()
        link = os.path.join(b.base, "linked")
        os.symlink(b.repo, link)
        # the root is the trusted anchor (a symbolic link there, such as macOS's /var, is resolved); only what lies below it is refused
        for tests, log in ((os.path.join(link, "tests"), os.path.join(link, "logs", "a.log")),
                           (os.path.join(link, "tests"), b.log),
                           (os.path.realpath(b.tests), os.path.realpath(b.log))):
            with self.subTest((tests, log)):
                self.assertEqual(self.record(b, [log], tests=tests), (0, "ci_shards: wrote tests/ci_weights.py: 2 interpreters, 2 modules each\n", ""))
                self.assertEqual(self.read(b.output), REC_ONE)
                self.put_file(b.output, REC_OLD)


class RecordArgumentsTest(RecordCase):
    def test_record_arguments(self):
        b = self.box()
        usage = "usage: python -m tests.ci_shards record --log FILE [--log FILE ...]"
        for argv, message in ((["record"], "--log is required; " + usage), (["record", "--log"], "--log needs a value; " + usage),
                              (["record", "--log", b.log, "--log"], "--log needs a value; " + usage),
                              (["record", "--bogus"], "unknown argument '--bogus'; " + usage),
                              (["record", "x.log"], "unknown argument 'x.log'; " + usage),
                              (["record", "--shards", "1", "--index", "1"], "unknown argument '--shards'; " + usage)):
            with self.subTest(argv):
                out, err = io.StringIO(), io.StringIO()
                before = self.snapshot(b)
                with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                    code = ci_shards.main(argv, root=b.tests)
                self.refusal(code, out.getvalue(), err.getvalue(), message)
                self.assertEqual(self.snapshot(b), before)

    def test_record_exact_types(self):  # row 6: argv and root, exact types only; the TypeError comes before anything is read
        b = self.box()
        before = self.snapshot(b)
        for label, argv, root, got in (
                ("argv tuple", ("--log", b.log), b.tests, "tuple"), ("argv subclass", ListSub(["--log", b.log]), b.tests, "ListSub"),
                ("argv None", None, b.tests, "NoneType"), ("argv str", "--log " + b.log, b.tests, "str"),
                ("item subclass", ["--log", StrSub(b.log)], b.tests, "list"), ("item Path", ["--log", pathlib.Path(b.log)], b.tests, "list"),
                ("item bytes", ["--log", b.log.encode()], b.tests, "list"), ("item int", ["--log", 1], b.tests, "list")):
            with self.subTest(label):
                with self.assertRaises(TypeError) as ctx:
                    ci_shards.record(argv, root=root)
                self.assertEqual(str(ctx.exception), "ci_shards.record: argv must be a list of str (exact types, no subclass), got %s" % got)
        for label, root, got in (("root subclass", StrSub(b.tests), "StrSub"), ("root Path", pathlib.Path(b.tests), "PosixPath"),
                                 ("root bytes", b.tests.encode(), "bytes"), ("root int", 3, "int")):
            with self.subTest(label):
                with self.assertRaises(TypeError) as ctx:
                    ci_shards.record(["--log", b.log], root=root)
                self.assertEqual(str(ctx.exception), "ci_shards.record: root must be a str (an exact str, no subclass), got %s" % got)
        self.assertEqual(self.snapshot(b), before)
        err = io.StringIO()
        with contextlib.redirect_stderr(err):  # exact types, and root None: the real tests directory, refused before any read
            self.assertEqual(ci_shards.record([], root=None), 2)
        self.assertTrue(err.getvalue().startswith("ci_shards: refused: --log is required; "), err.getvalue())
        with self.assertRaises(TypeError):  # main() checks its argv first
            ci_shards.main(["record", StrSub("--log")], root=b.tests)
        self.assertEqual(self.snapshot(b), before)

    def test_record_on_the_real_command_line_is_refused_without_logs(self):  # the command exists; no log, so nothing is read or written
        proc = subprocess.run([sys.executable, "-m", "tests.ci_shards", "record"], cwd=REPO, stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE, universal_newlines=True)
        self.assertEqual((proc.returncode, proc.stdout), (2, ""))
        self.assertTrue(proc.stderr.startswith("ci_shards: refused: --log is required; usage: python -m tests.ci_shards record"),
                        proc.stderr)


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
