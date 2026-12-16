"""The key against planned path family of ``tests.test_init_key_pairs`` (FR-1 cause (b), Q-CFG21-1 (a)): a configured path against
``init``'s own planned files and directories: the hand oracle ``ti.planned_refusals``, the 132 runs and 250 cells, the refusal and its
contradiction (doctor FAILs with the refusal off), the case-sensitive verdicts, the planned siblings and the git directory without hooks.

A split from ``tests.test_init_key_pairs`` (stream-common :94: a module that runs over 20 minutes per run is not extended). The fixture
stays defined once, in that module (``tkp.KeyPairFixture``, which holds no test); every method below moved byte for byte, and the
class does not import another module's test class, so no test runs twice."""
import os
import shutil
import tempfile
from unittest import mock

from gates.lib import plugin, yamlsub
from gates.tools import doctor, init
from tests import helpers, test_init as ti, test_init_reviews as tir, test_init_key_pairs as tkp

FW_VERSION = tkp.FW_VERSION
PREFIX = "FAIL init.conflict: "
# F-20261211-9sxh (part B of Task 4d.4, F-20261210-58db, owner answer Q-CFG21-1 (a)): a configured path equal to or below an
# object that exists in the fixture layout, which ``doctor`` FAILs on, is refused by ``init``'s plan itself, with the planned-path
# rule off or not. The objects of each layout, by hand from ``tests.test_init_reviews.TestPairMatrix.layouts`` (``git init``
# makes ``.git``; the layout ``nodir`` renames ``.git/hooks`` away; ``installed`` holds two shims; ``config.yml`` is written
# into every run): the directories and the regular files.
EXISTING_DIRS = {"missing": (".git", ".git/hooks"), "installed": (".git", ".git/hooks"), "nodir": (".git",)}
EXISTING_FILES = {"missing": (".strict-delivery/config.yml",),
                  "installed": (".strict-delivery/config.yml", ".git/hooks/pre-commit", ".git/hooks/pre-push"),
                  "nodir": (".strict-delivery/config.yml",)}


def existing_lines(row, value, layout, fs_folds):
    """By hand from what ``doctor`` reads (``index._architecture``: a UTF-8 regular file below real directories, a directory is
    a FAIL; ``schema.overview``: ``index`` a regular file; ``schema.entries_of``: ``reviews`` a real directory all the way, a
    regular file on the way or as the last component is a FAIL): the conflict lines of the existing-object rule for key ``row``
    set to ``value`` in ``layout``, ``[]`` when doctor reads nothing wrong there. The configured spelling is shown; on a
    case-sensitive file system (``fs_folds`` false) an upper-case respelling is another, absent path."""
    key = value.lower() if fs_folds else value
    if row in ("architecture", "index") and key in EXISTING_DIRS[layout]:
        return ["%s (paths.%s): is not a regular file; doctor refuses this repository state (%s)"
                % (value, row, "doctor.indexes" if row == "architecture" else "doctor.registers")]
    if row in ("architecture", "reviews"):
        for f in EXISTING_FILES[layout]:
            if key.startswith(f + "/") or (row == "reviews" and key == f):
                return ["%s (paths.%s): %s is not a directory; doctor refuses this repository state (%s)"
                        % (value[:len(f)], row, value[:len(f)], "doctor.indexes" if row == "architecture" else "doctor.registers")]
    return []


def conflict_lines(out):
    return [ln[len(PREFIX):] for ln in out.splitlines() if ln.startswith(PREFIX)]


class TestKeyPairPlanned(tkp.KeyPairFixture):
    # --- FR-1 cause (b) (Q-CFG21-1 (a)): a configured path against init's own planned files and directories ----------
    matrix_main = tir.TestPairMatrix.matrix_main

    def planned_runs(self):
        """``[(row, value, layout, ci, cells, [expected lines])]``: the runs of ``ti.matrix_cells()`` the hand oracle
        ``ti.planned_refusals`` refuses, sorted."""
        out = []
        for (row, value, layout, ci), labels in sorted(ti.matrix_cells().items()):
            want = ti.planned_refusals(row, value, layout, ci)
            if want:
                out.append((row, value, layout, ci, len(labels), want))
        return out

    def test_planned_oracle_counts(self):  # the classification: 132 runs, 250 cells; per key runs by hand
        # The config directory itself (.strict-delivery) is a planned directory too, but the state-directory checks
        # (Part A, _dir_plan) refuse it already for the four keys that read it; the 132 runs are the others.
        runs = [r for r in self.planned_runs() if r[1].lower() != ".strict-delivery"]
        self.assertEqual((len(runs), sum(r[4] for r in runs)), (132, 250))
        self.assertEqual(sorted(r[0] for r in self.planned_runs() if r[1].lower() == ".strict-delivery"),
                         ["architecture"] * 2 + ["claims"] * 2 + ["decisions"] * 2 + ["findings"] * 2)  # claims holds config.yml
        per_key = {}
        for r in runs:
            per_key[r[0]] = per_key.get(r[0], 0) + 1
        self.assertEqual(per_key, {"architecture": 40, "claims": 2, "decisions": 18, "findings": 18, "index": 10,
                                   "reviews": 44})
        self.assertEqual(sorted(per_key), sorted(ti.B_ROWS))

    def test_planned_cells_are_refused(self):  # the 140 runs (132 + the 8 of the config directory): the oracle's lines, nothing written
        fw, lay, ans = self.fw, self.lay, self.ans
        n = 0
        for row, value, layout, ci, cells, want in self.planned_runs():
            with self.subTest(row=row, value=value, layout=layout, ci=ci), tempfile.TemporaryDirectory(dir=self.tmp) as d:
                root = os.path.join(d, "r")
                shutil.copytree(lay[layout], root, symlinks=True)
                helpers.write_record(root, ".strict-delivery/config.yml", {
                    "schema": "config/2", "framework_version": FW_VERSION, "profile": "standard",
                    "commands": ti.answers()["commands"], "paths": {row: value}})
                before = ti.snapshot(root)
                for sub in ("plan", "apply"):
                    code, out = self.matrix_main(fw, ans, sub, root, ci)
                    self.assertEqual(code, 1, (sub, out))
                    self.assertEqual(sorted(ti.planned_lines(out)), sorted(want), (sub, out))
                    # F-20261211-y6iv, one line per object: the existing-object rule adds none to a path this line names
                    if value.lower() != ".strict-delivery":  # (the 8 runs of the config directory also hold the state checks' lines)
                        self.assertEqual(len(conflict_lines(out)), len(want), (sub, out))
                    self.assertEqual(ti.snapshot(root), before, sub)
                n += 1
        self.assertEqual(n, 140)

    def test_planned_siblings_are_accepted(self):  # the boundary: a name that only shares a prefix with a planned path
        for key in ti.B_ROWS:
            for planned in (*ti.B_FILES, *ti.B_DIRS):
                value = planned + "x"
                with self.subTest(key=key, value=value):
                    plan, apply, _before, _after, fails = self.sandbox({key: value})
                    self.assertEqual((plan[0], apply[0]), (0, 0), (plan, apply))
                    self.assertEqual(fails, [], (key, value, fails))
                    self.assertEqual(ti.planned_lines(plan[1] + apply[1]), [])

    def planned_verdict(self, run, fs_folds):
        """``(plan exit, apply exit, doctor checks that FAIL)`` for a run of ``planned_runs`` with the refusal off, by hand
        from the hand oracle (F-20261206-m4ka): on a folding file system the case-mapped oracle; on a case-sensitive one
        the oracle on the paths as spelled (an upper-case respelling is another path there, ``CLAUDE.md`` itself is not)."""
        row, value, layout, ci, _cells, _want = run
        want = ti.planned_refusals(row, value, layout, ci, exact=not fs_folds)
        return (0, 1 if want else 0, {ln.rsplit("(", 1)[1].rstrip(")") for ln in want})

    def planned_doctor_runs(self, fs_folds):
        """The contradiction for the file system kind ``fs_folds``: each run with the refusal off is checked against
        ``planned_verdict``. The real file system decides what doctor sees, so a run whose verdict differs between the two
        kinds is run only when ``fs_folds`` is the real kind. Returns ``(runs run, runs the oracle alone decides)``; the
        config directory's 8 runs (refused by the state-directory checks either way) are in neither."""
        real = self.case_insensitive()
        fw, lay, ans = self.fw, self.lay, self.ans
        ran = oracle_only = 0
        for run in self.planned_runs():
            row, value, layout, ci, _cells, _want = run
            expected = self.planned_verdict(run, fs_folds)
            if value.lower() != ".strict-delivery" and expected != self.planned_verdict(run, real):
                oracle_only += 1  # this file system cannot show the other kind's verdict
                continue
            with self.subTest(row=row, value=value, layout=layout, ci=ci, fs_folds=fs_folds), \
                    tempfile.TemporaryDirectory(dir=self.tmp) as d:
                root = os.path.join(d, "r")
                shutil.copytree(lay[layout], root, symlinks=True)
                helpers.write_record(root, ".strict-delivery/config.yml", {
                    "schema": "config/2", "framework_version": FW_VERSION, "profile": "standard",
                    "commands": ti.answers()["commands"], "paths": {row: value}})
                before = ti.snapshot(root)
                with mock.patch.object(init, "_doctor_planned", return_value=[]), \
                        mock.patch.object(init.doctor, "existing", return_value=[]):  # FR1-c 2a1: only this module's rule is off; the catch-all's too
                    plan = self.matrix_main(fw, ans, "plan", root, ci)
                    apply = self.matrix_main(fw, ans, "apply", root, ci)
                if value.lower() == ".strict-delivery":  # refused by the state-directory checks even with this rule off
                    self.assertEqual((plan[0], apply[0]), (1, 1), (plan, apply))
                    continue
                held = existing_lines(row, value, layout, fs_folds)
                if held:  # F-20261211-9sxh: the object exists: the plan refuses it with its one line, writes nothing
                    self.assertEqual((plan[0], apply[0]), (1, 1), (plan, apply))
                    self.assertEqual((conflict_lines(plan[1]), conflict_lines(apply[1])), (held, held), (plan, apply))
                    self.assertEqual(ti.snapshot(root), before)
                    root = os.path.join(d, "r-off")  # the contradiction: with that rule off too, plan 0 and apply's doctor FAILs
                    shutil.copytree(lay[layout], root, symlinks=True)
                    helpers.write_record(root, ".strict-delivery/config.yml", {
                        "schema": "config/2", "framework_version": FW_VERSION, "profile": "standard",
                        "commands": ti.answers()["commands"], "paths": {row: value}})
                    with mock.patch.object(init, "_doctor_planned", return_value=[]), \
                            mock.patch.object(init, "_doctor_existing", return_value=[]):
                        plan = self.matrix_main(fw, ans, "plan", root, ci)
                        apply = self.matrix_main(fw, ans, "apply", root, ci)
                with mock.patch.object(plugin, "framework_dir", return_value=fw):
                    fails = [ln.id for ln in doctor.check(["--root", root]).lines if ln.status == "FAIL"]
                if expected[1] == 1:  # plan :4787: doctor FAILs, exit 1; the named checks FAIL
                    self.assertEqual((plan[0], apply[0]), (0, 1), (plan, apply))
                    self.assertTrue(expected[2] <= set(fails), (expected, fails))
                else:  # an upper-case respelling on a case-sensitive file system: another path, doctor passes
                    self.assertEqual((plan[0], apply[0], fails), (0, 0, []), (plan, apply, fails))
                    self.assertEqual(held, [])
                ran += 1
        return ran, oracle_only

    def test_planned_cells_are_doctor_fails(self):  # the contradiction: with the refusal off, doctor FAILs the named check
        # the real file system's kind: on APFS (folds) every one of the 132 runs; on ubuntu (case-sensitive) the same 132
        self.assertEqual(self.planned_doctor_runs(self.case_insensitive()), (132, 0))

    def test_planned_cells_case_sensitive_verdicts(self):
        """F-20261206-m4ka, CI job 145885245944 (ubuntu-24.04): "exact spelling" is decided by the planned path's own
        spelling, not by lower case. ``fs_folds`` False forced on any file system: of the 132 runs, 66 (the planned paths as
        spelled) FAIL doctor and 66 (their upper-case respellings) do not; ``CLAUDE.md`` is the one planned path with an
        upper-case letter, so its three cells are in the FAIL half although their value is not lower case. The three cells'
        verdicts are written by hand from the ubuntu log (architecture: doctor.indexes, reviews: doctor.registers)."""
        runs = [r for r in self.planned_runs() if r[1].lower() != ".strict-delivery"]
        fails = [r for r in runs if self.planned_verdict(r, False)[1] == 1]
        self.assertEqual((len(runs), len(fails)), (132, 66))
        self.assertEqual(sorted({(r[0], r[1]) for r in fails if r[1] != r[1].lower()}),
                         [("architecture", "CLAUDE.md/x"), ("reviews", "CLAUDE.md"), ("reviews", "CLAUDE.md/x")])
        by_cell = {(r[0], r[1]): self.planned_verdict(r, False) for r in runs if r[1].startswith("CLAUDE.")}
        self.assertEqual(by_cell, {("architecture", "CLAUDE.md/x"): (0, 1, {"doctor.indexes"}),
                                   ("reviews", "CLAUDE.md"): (0, 1, {"doctor.registers"}),
                                   ("reviews", "CLAUDE.md/x"): (0, 1, {"doctor.registers"}),
                                   ("architecture", "CLAUDE.MD/X"): (0, 0, set()),
                                   ("reviews", "CLAUDE.MD"): (0, 0, set()),
                                   ("reviews", "CLAUDE.MD/X"): (0, 0, set())})
        ran, oracle_only = self.planned_doctor_runs(False)  # the runs this file system can show are run through doctor
        self.assertEqual(ran + oracle_only, 132)
        self.assertEqual(ran, 132 if not self.case_insensitive() else 66)

    def test_git_dir_is_planned_without_hooks(self):  # git_hooks false: no hook file is planned, .git and .git/hooks are kept
        fw, lay, ans = self.fw, self.lay, self.ans
        off = os.path.join(self.tmp, "answers-nohooks.yml")
        with open(off, "w", encoding="utf-8") as fh:
            fh.write(yamlsub.emit(ti.answers(git_hooks=False)))
        for key, value, check in (("decisions", ".git", "doctor.indexes"), ("findings", ".git/hooks", "doctor.indexes"),
                                  ("architecture", ".git", "doctor.indexes"), ("index", ".git/hooks", "doctor.registers")):
            with self.subTest(key=key, value=value), tempfile.TemporaryDirectory(dir=self.tmp) as d:
                root = os.path.join(d, "r")
                shutil.copytree(lay["missing"], root, symlinks=True)
                helpers.write_record(root, ".strict-delivery/config.yml", {
                    "schema": "config/2", "framework_version": FW_VERSION, "profile": "standard",
                    "commands": ti.answers()["commands"], "paths": {key: value}})
                before = ti.snapshot(root)
                with mock.patch.object(plugin, "framework_dir", return_value=fw), \
                        mock.patch.object(init.gitinfo, "head_sha", side_effect=init.GitNotFound("no git")):
                    got = [self.run_init(sub, "--root", root, "--answers", off)[:2] for sub in ("plan", "apply")]
                want = "FAIL init.conflict: %s (paths.%s) and %s (planned directory): the same path%s\n" \
                       % (value, key, value, ti.B_TAIL % check)
                self.assertEqual(got, [(1, want), (1, want)])
                self.assertEqual(ti.snapshot(root), before)
