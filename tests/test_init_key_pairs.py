"""Owner answer Q-CFG21-1 (a) (2026-11-29: "init refuses up front the path configs that doctor would FAIL (fail closed), with
its matrix cells. Then land FR-1 (init apply ends with doctor's lines and exit code) from the parked patch."), final
review FR-1 (F-20261129-4uxf): the generated key-against-key matrix of ``init``.

The product: every pair of the 14 ``paths.*`` keys (the state keys and the record directories among them) x the relation
(equal, ``a`` below ``b``, ``a`` above ``b``) x the spelling (exact, upper case by the one explicit ASCII table of Note H-1),
91 x 3 x 2 = 546 cells. A cell sets the two keys, every other key stays at its default, on the ``missing`` hooks layout of
``tests.test_init_reviews.TestPairMatrix`` with the config's ``framework_version`` equal to the framework's (so ``doctor.version``
is no fixture artifact). Each cell runs ``init plan`` and ``init apply`` through ``init.main``; an accepted cell then runs
``doctor.check`` and every line must PASS; a cell ``init`` refuses for the doctor reason is checked against ``doctor``:
the same cell with that refusal switched off writes the tree ``init`` would have written, and ``doctor`` FAILs on it
with the check the refusal names.

``DOCTOR_REFUSED`` is the hand-written oracle (read off the doctor FAIL lines of the first run of this product, written
here by hand); nothing is read from init. ``SEED`` orders the execution. The cell count and digest are pinned."""
import contextlib
import hashlib
import os
import random
import shutil
import sys
import tempfile
from unittest import mock

from gates.lib import plugin, print_table, yamlsub
from gates.tools import doctor, init
from tests import helpers, test_init as ti, test_init_reviews as tir

SEED = 20261129
KEYS = ti.MATRIX_ROWS  # the 14 keys of paths, written out by hand in tests.test_init
FW_VERSION = "0.1.0"
BASE = "pp/q"
RELATIONS = (("equal", BASE, BASE), ("a_below_b", BASE + "/x", BASE), ("a_above_b", BASE, BASE + "/x"))
UP = ti._MATRIX_UP
COUNT = 546
DIGEST = "41333214a5cc31aa7460a759e824cddad7ab3130ba7d7c184c272b90d8b9e554"
REFUSED_GROUPS, REFUSED_CELLS = 27, 53  # 27 (pair, relation) groups; 53 = 2 spellings each, minus the folded specs/plans cell
SAME, INSIDE = "the same path", "one lies inside the other"
IND, REG = "doctor.indexes", "doctor.registers"
RECORD_KEYS = ("decisions", "findings", "claims", "plan_state", "programs", "playbooks")

# A2 (D1): a configured path with a character outside U+0020..U+007E. The eleven fixed characters are written by hand:
# U+212A and U+017F fold to k and s on macOS APFS, U+212B, U+00E9, e + U+0301 (NFD), U+00C9 and U+0130 are the
# canonically equivalent and case-paired spellings, U+00A0, U+0085 and U+FEFF are not printable (config refuses them
# first), U+1F600 is outside the BMP. The sample is 64 printable non-ASCII code points per key, seeded.
FIXED_NON_ASCII = ("K", "ſ", "Å", "é", "é", "É", "İ", " ", "\u0085", "﻿",
                   "\U0001f600")
CONFIG_REFUSED = (" ", "\u0085", "﻿")  # by hand: gates.lib.print_table does not call these printable
SAMPLE_SIZE = 64
A2_COUNT = 14 * (len(FIXED_NON_ASCII) + SAMPLE_SIZE)
A2_DIGEST = "85aadc68c24cbbb7d2dc0e99a4fa2638732069364202412d2ab384ba79c2c3dd"
D1_TEXT = ("%s (paths.%s): holds a character outside ASCII space to '~'; init compares configured paths under the ASCII "
           "case map only (Note H-1)")
CONFIG_TEXT = ("FAIL init.config: .strict-delivery/config.yml: paths.%s: must be a non-empty normalised repo-relative path "
               "of printable characters; run /strict-delivery:doctor and /strict-delivery:upgrade\n")
CONTEXT_TEXT = "FAIL init.input: path: must be a relative path inside the root\n"
# the 14 keys of config.DEFAULTS["paths"] in its order, by hand: D1 lists its lines in this order (config.load merges in place)
DEFAULTS_ORDER = ("state", "decisions", "findings", "claims", "plan_state", "programs", "playbooks", "receipts", "context",
                  "architecture", "index", "specs", "plans", "reviews")


def non_ascii_cells():
    """``[(key, character)]``: per key the eleven fixed characters, then 64 sampled printable non-ASCII code points
    (``print_table.is_printable`` over U+00A1..U+10FFFF, ``random.Random(SEED)`` in key order)."""
    pool = [chr(cp) for cp in range(0xA1, 0x110000) if print_table.is_printable(chr(cp))]
    rng = random.Random(SEED)
    out = []
    for key in KEYS:
        out.extend((key, ch) for ch in FIXED_NON_ASCII)
        out.extend((key, ch) for ch in rng.sample(pool, SAMPLE_SIZE))
    return out


def non_ascii_digest(cs):
    h = hashlib.sha256()
    for key, ch in cs:
        h.update(("%s|%s\n" % (key, ch.encode("unicode_escape").decode("ascii"))).encode("ascii"))
    return h.hexdigest()


def non_ascii_expected(key, ch):
    """The line (with its ``FAIL <id>: `` prefix and newline) a path ``pp/r<ch>x`` under ``key`` gets, by hand: config
    refuses the three not printable ones; ``context`` keeps managed's ``init.input``; every other key gets D1's line."""
    value = "pp/r" + ch + "x"
    if ch in CONFIG_REFUSED:
        return CONFIG_TEXT % key
    if key == "context":
        return CONTEXT_TEXT
    return "FAIL init.conflict: " + D1_TEXT % (value, key) + "\n"


def _oracle():
    """``{(a, b, relation): (outer key, inner key, relation text, doctor check)}``: by hand, ``a`` before ``b`` in KEYS."""
    out = {}
    # a store directory (a register read by listing: only ``<id>.yml`` records may be in it) holds another state directory
    for store in ("decisions", "findings"):
        for other in ("claims", "plan_state", "programs", "playbooks"):
            out[(store, other, "a_above_b")] = (store, other, INSIDE, IND)
    out[("decisions", "findings", "a_above_b")] = ("decisions", "findings", INSIDE, IND)
    out[("decisions", "findings", "a_below_b")] = ("findings", "decisions", INSIDE, IND)
    # architecture is read as a regular file: no state directory may be at it or below it, nor context nested with it
    for k in RECORD_KEYS:
        out[(k, "architecture", "equal")] = ("architecture", k, SAME, IND)
        out[(k, "architecture", "a_below_b")] = ("architecture", k, INSIDE, IND)
    out[("context", "architecture", "a_below_b")] = ("architecture", "context", INSIDE, IND)
    out[("context", "architecture", "a_above_b")] = ("context", "architecture", INSIDE, IND)
    # reviews is a directory of reports: the context file may not be it, nor above it
    out[("context", "reviews", "equal")] = ("context", "reviews", SAME, REG)
    out[("context", "reviews", "a_above_b")] = ("context", "reviews", INSIDE, REG)
    # doctor compares specs and plans exactly (a case-folded pair passes it); its refusal is for the exact spelling only
    out[("specs", "plans", "equal")] = ("specs", "plans", SAME, IND)
    return out


DOCTOR_REFUSED = _oracle()


def cells():
    """``[(a, b, relation, fold, value of a, value of b)]`` in generator order."""
    out = []
    for i, a in enumerate(KEYS):
        for b in KEYS[i + 1:]:
            for rel, va, vb in RELATIONS:
                for fold in ("exact", "upper"):
                    out.append((a, b, rel, fold, va, vb if fold == "exact" else vb.translate(UP)))
    return out


def digest(cs):
    h = hashlib.sha256()
    for c in cs:
        h.update(("|".join(c) + "\n").encode("utf-8"))
    return h.hexdigest()


def expected_for(cell):
    """The refusal line the oracle gives for ``cell``, or ``None`` when doctor passes the cell or ``init`` refuses it for
    another, older reason."""
    a, b, rel, fold, va, vb = cell
    hit = DOCTOR_REFUSED.get((a, b, rel))
    if hit is None or (fold == "upper" and (a, b) == ("specs", "plans")):
        return None
    outer, inner, relation, check = hit
    val = {a: va, b: vb}
    exact = " (exact spelling)" if (a, b) == ("specs", "plans") else " under the ASCII case map"
    return "%s (%s) and %s (%s): %s%s; doctor refuses this layout (%s)" % (val[outer], outer, val[inner], inner,
                                                                         relation, exact, check)


class TestKeyPairMatrix(ti.More):
    layouts = tir.TestPairMatrix.layouts

    def setUp(self):
        super().setUp()
        self.fw, self.lay, self.ans = self.layouts()

    def sandbox(self, paths, force=False, raw=None):
        """Run ``plan`` and ``apply`` on a fresh copy of the ``missing`` layout holding ``paths``; ``(plan, apply, tree before,
        tree after, doctor FAIL lines or None)``. ``force`` switches the doctor refusal off (the tree init would write);
        ``raw`` is the config text to write instead of ``paths``."""
        with tempfile.TemporaryDirectory(dir=self.tmp) as d:  # its own cleanup removes the copy
            root = os.path.join(d, "r")
            shutil.copytree(self.lay["missing"], root, symlinks=True)
            if raw is not None:
                with open(os.path.join(root, ".strict-delivery/config.yml"), "w", encoding="utf-8") as fh:
                    fh.write(raw)
            else:
                helpers.write_record(root, ".strict-delivery/config.yml", {
                    "schema": "config/2", "framework_version": FW_VERSION, "profile": "standard",
                    "commands": ti.answers()["commands"], "paths": paths})
            before = ti.snapshot(root)
            with contextlib.ExitStack() as st:
                st.enter_context(mock.patch.object(plugin, "framework_dir", return_value=self.fw))
                st.enter_context(mock.patch.object(init.gitinfo, "head_sha", side_effect=init.GitNotFound("no git")))
                if force:
                    st.enter_context(mock.patch.object(init, "_doctor_layout", return_value=[]))
                plan = self.run_init("plan", "--root", root, "--answers", self.ans[False])[:2]
                apply = self.run_init("apply", "--root", root, "--answers", self.ans[False])[:2]
                fails = None
                if apply[0] == 0 or force:  # FR-1 part B: a forced apply of a doctor-FAIL tree exits 1 (plan :4787)
                    res = doctor.check(["--root", root])
                    fails = [(ln.id, ln.reason) for ln in res.lines if ln.status == "FAIL"]
            return plan, apply, before, ti.snapshot(root), fails

    def case_insensitive(self):
        probe = os.path.join(self.tmp, "CaseProbe")
        with open(probe, "w", encoding="utf-8") as fh:
            fh.write("x")
        return os.path.exists(os.path.join(self.tmp, "caseprobe"))

    def test_generator_count_and_digest(self):  # the product is the one pinned: 91 pairs x 3 relations x 2 spellings
        cs = cells()
        self.assertEqual((len(cs), len(set(cs)), len(KEYS)), (COUNT, COUNT, 14))
        self.assertEqual(sorted(KEYS), sorted(ti.config.DEFAULTS["paths"]))
        self.assertEqual(digest(cs), DIGEST)
        self.assertEqual(len(DOCTOR_REFUSED), REFUSED_GROUPS)
        self.assertEqual(sum(1 for c in cs if expected_for(c)), REFUSED_CELLS)

    def test_matrix_seed_printed(self):  # the controller compares the line across the two interpreters
        line = "init key pair matrix seed %d cells %d digest %s" % (SEED, len(cells()), digest(cells()))
        sys.stderr.write(line + "\n")
        self.assertEqual(line, "init key pair matrix seed %d cells %d digest %s" % (SEED, COUNT, DIGEST))

    def test_key_pair_matrix(self):  # DF1, DF2: every cell; refused iff doctor would FAIL the tree (class (i))
        cs = cells()
        order = list(range(len(cs)))
        random.Random(SEED).shuffle(order)
        counts = {"doctor_refused": 0, "older_refusal": 0, "accepted": 0}
        for i in order:
            cell = cs[i]
            a, b, rel, fold, va, vb = cell
            with self.subTest(a=a, b=b, relation=rel, fold=fold):
                plan, apply, before, after, fails = self.sandbox({a: va, b: vb})
                want = expected_for(cell)
                if want is not None:
                    counts["doctor_refused"] += 1
                    line = "FAIL init.conflict: %s\n" % want
                    self.assertEqual((plan, apply), ((1, line), (1, line)))
                    self.assertEqual(after, before)
                elif plan[0] != 0:  # an older refusal (conflict, input error): no doctor reason, nothing written
                    counts["older_refusal"] += 1
                    self.assertNotEqual(apply[0], 0, (plan, apply))
                    self.assertNotIn("doctor refuses this layout", plan[1] + apply[1])
                    self.assertEqual(after, before)
                else:
                    counts["accepted"] += 1
                    self.assertEqual((plan[0], apply[0]), (0, 0), (plan, apply))
                    self.assertEqual(fails, [], (cell, fails))  # class (i) is empty: nothing doctor FAILs is accepted
        self.assertEqual(sum(counts.values()), COUNT)
        self.assertEqual(counts["doctor_refused"], REFUSED_CELLS)
        sys.stderr.write("init key pair matrix counts %s\n" % sorted(counts.items()))

    def test_sibling_prefix_is_accepted(self):
        """The ``/`` boundary of the doctor refusal: ``pp/q`` and ``pp/qx`` (the first a prefix of the second's text, not a
        parent) are two paths for every one of the 91 key pairs; init accepts the layout and doctor passes every line."""
        n = 0
        for i, a in enumerate(KEYS):
            for b in KEYS[i + 1:]:
                with self.subTest(a=a, b=b):
                    plan, apply, _before, _after, fails = self.sandbox({a: BASE, b: BASE + "x"})
                    self.assertEqual((plan[0], apply[0]), (0, 0), (plan, apply))
                    self.assertEqual(fails, [], (a, b, fails))
                    n += 1
        self.assertEqual(n, 91)

    def test_refused_cells_are_doctor_fails(self):  # the contradiction: the tree init would write FAILs the named check
        ci = self.case_insensitive()
        n = 0
        for cell in cells():
            if expected_for(cell) is None:
                continue
            a, b, rel, fold, va, vb = cell
            check = DOCTOR_REFUSED[(a, b, rel)][3]
            with self.subTest(a=a, b=b, relation=rel, fold=fold):
                plan, apply, _before, _after, fails = self.sandbox({a: va, b: vb}, force=True)
                if fold == "exact" or ci:  # an upper-case spelling is the same path only on a case-insensitive file system
                    # plan :4787: apply exits 1 when any doctor line FAILs, and the files stay
                    self.assertEqual((plan[0], apply[0]), (0, 1), (plan, apply))
                    self.assertIn(check, [fid for fid, _reason in fails], (cell, fails))
                else:
                    self.assertEqual((plan[0], apply[0]), (0, 0), (plan, apply))
                    self.assertEqual(fails, [], (cell, fails))  # a case-sensitive file system: doctor passes, init refuses
                n += 1
        self.assertEqual(n, REFUSED_CELLS)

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
                with mock.patch.object(init, "_doctor_planned", return_value=[]):
                    plan = self.matrix_main(fw, ans, "plan", root, ci)
                    apply = self.matrix_main(fw, ans, "apply", root, ci)
                if value.lower() == ".strict-delivery":  # refused by the state-directory checks even with this rule off
                    self.assertEqual((plan[0], apply[0]), (1, 1), (plan, apply))
                    continue
                with mock.patch.object(plugin, "framework_dir", return_value=fw):
                    fails = [ln.id for ln in doctor.check(["--root", root]).lines if ln.status == "FAIL"]
                if expected[1] == 1:  # plan :4787: doctor FAILs, exit 1; the named checks FAIL
                    self.assertEqual((plan[0], apply[0]), (0, 1), (plan, apply))
                    self.assertTrue(expected[2] <= set(fails), (expected, fails))
                else:  # an upper-case respelling on a case-sensitive file system: another path, doctor passes
                    self.assertEqual((plan[0], apply[0], fails), (0, 0, []), (plan, apply, fails))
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

    def refuse_in_one_root(self, key, values):
        """``[(value, plan, apply, tree equal)]``: one copy of the ``missing`` layout, its config rewritten for each value;
        every value is refused, so the tree stays the one the rewrite made."""
        out = []
        with tempfile.TemporaryDirectory(dir=self.tmp) as d:  # its own cleanup removes the copy
            root = os.path.join(d, "r")
            shutil.copytree(self.lay["missing"], root, symlinks=True)
            with contextlib.ExitStack() as st:
                st.enter_context(mock.patch.object(plugin, "framework_dir", return_value=self.fw))
                st.enter_context(mock.patch.object(init.gitinfo, "head_sha", side_effect=init.GitNotFound("no git")))
                for value in values:
                    helpers.write_record(root, ".strict-delivery/config.yml", {
                        "schema": "config/2", "framework_version": FW_VERSION, "profile": "standard",
                        "commands": ti.answers()["commands"], "paths": {key: value}})
                    before = ti.snapshot(root)
                    plan = self.run_init("plan", "--root", root, "--answers", self.ans[False])[:2]
                    apply = self.run_init("apply", "--root", root, "--answers", self.ans[False])[:2]
                    out.append((value, plan, apply, ti.snapshot(root) == before))
        return out

    def test_non_ascii_generator_count_and_digest(self):  # A2: 14 keys x (11 fixed + 64 sampled)
        cs = non_ascii_cells()
        self.assertEqual((len(cs), len(KEYS)), (A2_COUNT, 14))
        self.assertTrue(all(any(c < " " or c > "~" for c in ch) for _key, ch in cs))
        self.assertEqual(non_ascii_digest(cs), A2_DIGEST)
        sys.stderr.write("init non-ascii path matrix seed %d cells %d digest %s\n" % (SEED, len(cs), non_ascii_digest(cs)))

    def test_non_ascii_path_refused_for_every_key(self):
        """D1 (controller decision, run 23): init refuses, before the overlap compares, every ``paths.*`` value holding a
        character outside U+0020..U+007E, with ``FAIL init.conflict: <value> (paths.<key>): holds a character outside ASCII
        space to '~'; init compares configured paths under the ASCII case map only (Note H-1)``; nothing is written. A key an
        earlier check refuses keeps its line: config's for a character that is not printable, managed's ``init.input`` for
        ``context``. Note H-1: "Non-ASCII paths never reach the compare" holds for every key."""
        by_key = {}
        for key, ch in non_ascii_cells():
            by_key.setdefault(key, []).append(ch)
        n = refused = 0
        for key in KEYS:
            values = ["pp/r" + ch + "x" for ch in by_key[key]]
            for ch, (value, plan, apply, same) in zip(by_key[key], self.refuse_in_one_root(key, values)):
                with self.subTest(key=key, ch=ch.encode("unicode_escape").decode("ascii")):
                    want = non_ascii_expected(key, ch)
                    self.assertEqual((plan, apply), ((1, want), (1, want)))
                    self.assertTrue(same)
                    refused += want.startswith("FAIL init.conflict: ")
                    n += 1
        self.assertEqual(n, A2_COUNT)
        self.assertEqual(refused, 13 * (len(FIXED_NON_ASCII) - len(CONFIG_REFUSED) + SAMPLE_SIZE))  # every key but context

    def test_non_ascii_context_beside_every_other_non_ascii_key(self):
        """F-20261206-dzkm (U2), round 3 of the FR-1 final review: ``context`` keeps managed's ``init.input`` only when it is
        the one non-ASCII value (the lone control below); beside any other non-ASCII key, ``init`` lists every non-ASCII
        key's D1 line, ``context``'s included, in the order of ``config.DEFAULTS["paths"]`` (written out by hand in
        ``DEFAULTS_ORDER``); exit 1, nothing written, ``plan`` and ``apply`` alike. Members: ``context`` with each of the
        other 13 keys (the list is ``KEYS``, pinned equal to the 14 keys of DEFAULTS) and ``context`` with three keys. The
        expected lines are built from ``D1_TEXT``, not read from ``init``."""
        self.assertEqual(sorted(DEFAULTS_ORDER), sorted(KEYS))
        others = [k for k in KEYS if k != "context"]
        self.assertEqual(len(others), 13)
        members = [(k,) for k in others] + [("specs", "plans", "reviews")]
        for extra in members:
            values = {"context": "ctx/é.md"}
            values.update({k: "pp/%s/é" % k for k in extra})
            with self.subTest(keys=("context",) + extra):
                want = "".join("FAIL init.conflict: " + D1_TEXT % (values[k], k) + "\n" for k in DEFAULTS_ORDER if k in values)
                self.assertEqual(want.count("\n"), 1 + len(extra))
                plan, apply, before, after, _fails = self.sandbox(values)
                self.assertEqual((plan, apply), ((1, want), (1, want)))
                self.assertEqual(after, before)

    def test_lone_non_ascii_context_and_lone_other_keys_are_unchanged(self):  # U2c and U2a controls
        plan, apply, before, after, _fails = self.sandbox({"context": "ctx/é.md"})
        self.assertEqual((plan, apply), ((1, CONTEXT_TEXT), (1, CONTEXT_TEXT)))
        self.assertEqual(after, before)
        for keys in (("specs",), ("specs", "plans")):  # context stays ASCII: D1's line for each key, as before
            values = {k: "pp/%s/é" % k for k in keys}
            want = "".join("FAIL init.conflict: " + D1_TEXT % (values[k], k) + "\n" for k in DEFAULTS_ORDER if k in values)
            plan, apply, before, after, _fails = self.sandbox(values)
            self.assertEqual((plan, apply), ((1, want), (1, want)), keys)
            self.assertEqual(after, before)

    def test_ascii_space_and_tilde_are_accepted_in_every_key(self):  # A2 controls: the two ends of the rule
        for key in KEYS:
            for ch in (" ", "~"):
                with self.subTest(key=key, ch=ch):
                    value = "pp/r" + ch + "x"
                    plan, apply, _before, _after, fails = self.sandbox({key: value})
                    self.assertEqual((plan[0], apply[0]), (0, 0), (plan, apply))
                    self.assertEqual(fails, [], (key, ch, fails))
                    self.assertNotIn("holds a character outside", plan[1] + apply[1])

    def test_non_ascii_never_reaches_the_compare(self):  # Note H-1: the pair a Unicode fold would equate gets D1's line only
        # decisions rec/k with claims rec/<KELVIN SIGN>/x: on macOS APFS doctor FAILs this (the Kelvin sign folds to k)
        # while the ASCII map sees two paths; init now refuses the Kelvin spelling instead of accepting it
        for ch, ascii_letter in (("K", "k"), ("ſ", "s")):
            with self.subTest(char=hex(ord(ch))):
                self.assertEqual(init._fold("rec/" + ch), "rec/" + ch)  # the one ASCII table leaves the character alone
                plan, apply, before, after, _fails = self.sandbox({"decisions": "rec/" + ascii_letter,
                                                                   "claims": "rec/%s/x" % ch})
                want = "FAIL init.conflict: " + D1_TEXT % ("rec/%s/x" % ch, "claims") + "\n"
                self.assertEqual((plan, apply), ((1, want), (1, want)))
                self.assertEqual(after, before)

    def test_numeric_text_in_a_path_key(self):  # DF6: 4300 and 4301 digits: one verdict, no int() runs in the new code
        base = yamlsub.emit({"schema": "config/2", "framework_version": FW_VERSION, "profile": "standard",
                             "commands": ti.answers()["commands"]})
        for n in (4300, 4301):
            with self.subTest(digits=n):
                plan, apply, before, after, _fails = self.sandbox(None, raw=base + "paths:\n  decisions: " + "1" * n + "\n")
                want = ("FAIL init.config: .strict-delivery/config.yml: integer too large (line 10); "
                        "run /strict-delivery:doctor and /strict-delivery:upgrade\n")
                self.assertEqual((plan, apply), ((1, want), (1, want)))
                self.assertEqual(after, before)
