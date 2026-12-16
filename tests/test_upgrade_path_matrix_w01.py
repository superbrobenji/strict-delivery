"""Task 4e.1 (R-P, owner rule 2026-11-26 21:10, stream-common :69), part G2d: the moments W0 and W1 of the generated path matrix
for ``upgrade`` (the generator and the harness are in ``tests/test_upgrade_path_matrix.py``, imported here as ``pm``).

W0 (63 cells, 7 file slots x S1-S9): the slot is swapped to its state between the library reader's check of it and the first
``os.open`` of it (by absolute path, or by name from the descriptor of its parent): the hook wraps ``os.open`` and, on the first
open of exactly the slot, puts the state in place and then makes the real call (domain task-4e.1-domain.md :814, :842 RP21).
No text settles the outcome of an object swapped in at that point (UF-1, UF-3, UF-4, U6), so the invariants are asserted (no
traceback, no hang, the run writes nothing: the repository tree after the call equals the tree right after the swap, the
outside directory is byte- and mode-equal, no write outside the sandbox, so no write through a link) and the outcome of each cell
is printed (``<cell-id>=<outcome>``).

W1 (171 cells, 19 slots x S1-S9): ``plan`` prints ``no changes``, the slot is swapped, ``apply`` re-plans first (AP26, MG24) and
its verdict is that of the same slot and state at C (RP1-RP20 as the C tests of ``pm`` pin them: the hand text is written out
below, never read from a run). A cell that leaves the slot in its baseline state is the control. Four cells are the W1 twins of
the C cells of row QC (F-20261216-amtt; owner answer Q-CFG55-1 (a), 2026-12-16): P_plandir S2, S7, S8, S9, where the plan
directory is a file, a FIFO, a socket or a character device: ``apply`` skips it as decision D-Q4 says (exit 0, ``no changes``),
and no cell is left out. WF S4, S5, S6 run under ``--ci yes`` (the flag RP12 pins ``is a symlink`` under), so they are not cells
of F-20261216-4ham (omitted ``--ci``): they are swap cells of RP22."""
import hashlib
import os
import stat
import sys
import unittest
from unittest import mock

from tests import test_upgrade_path_matrix as pm

WRITE_SLOTS = ("CLM", "GI", "WF", "HK1", "HK2", "P_gh", "P_wf", "P_hooks")  # S1 of these: ``apply`` creates the object again
LINKS = ("S4", "S5", "S6")  # a symlink to inside, to outside, dangling
# QC-W (F-20261216-amtt): the W1 twins of C177's row QC, generated from the same product (``pm.other_than_baseline``: the cells of
# the slot in S2-S9 except its baseline) less the links (S4-S6, refused: RP8's cells): P_plandir S2, S7, S8, S9. They are not in
# the 144 swap cells of the W1 digest (its scope is unchanged, F-20261216-xb4f).
QC_W = tuple("%s.%s.W1" % (c.slot.ident, c.state) for c in pm.other_than_baseline(("P_plandir",)) if c.state not in LINKS)
NONREG = ("S3", "S7", "S8", "S9")  # a directory, a FIFO, a socket, a character device
# The flag each slot's C cells were pinned under (RP12-RP15): the workflow cells under --ci yes, the hook cells under --hooks yes.
FLAGS = {"HK1": ("--hooks", "yes"), "HK2": ("--hooks", "yes"), "P_hooks": ("--hooks", "yes"),
         "WF": ("--ci", "yes"), "P_gh": ("--ci", "yes"), "P_wf": ("--ci", "yes")}
NOT_MANAGED = "exists and is not framework-managed"
# The W0 cells where the window need not fire (the run never opens the slot), by id with the reason: none. The slot is a file that
# exists in its baseline state at the start, so the library reads it by an ``os.open`` whatever the state the swap puts in place,
# and the first run of every one of the 63 cells opened it on both interpreters (C162 run1.out: "opened in 9 of 9 cells" for each of
# the 7 slots). A cell with no ``fired`` would compare the trees after the call with the trees ``run_cell`` defaults to (F-20261216-dasc).
NO_WINDOW = {}
# The literals are the values printed by the run in which every verdict test of this module was green (only the digest assertion
# failed, with the W1 literal zero): both interpreters printed W0 `fcb2f68e74ffe1f1` over 63 cells and W1 `e3a2ac6ac7c7bdd4` over
# the 144 swap cells (the 141 of C163's `05c7a4cd27541526` and the 3 WF S4, S5, S6 cells under `--ci yes`)
# (/private/tmp/claude-501/c166.fEz9Hm/run1.out lines 144 on 3.9, 310 on 3.13; the W0 value is C162's and C163's).
# F-20261216-xb4f: `pm.outcome` replaces an operating-system error text by a token (the W0 socket cells CFG, REC, FMR, CTX S8 held
# `Operation not supported on socket`, macOS's text; Linux's is `No such device or address`), so the W0 value changed from
# `fcb2f68e74ffe1f1` to the one both interpreters printed (/private/tmp/claude-501/c176.8CNXhX/run1.out lines 135 and 319);
# W1 holds no such text (`e3a2ac6ac7c7bdd4` again, lines 160 and 344).
W0_DIGEST = "5321c0b529d65ec0"
W1_DIGEST = "e3a2ac6ac7c7bdd4"


def flags_of(cell):
    return FLAGS.get(cell.slot.ident, ())


def w1_groups():
    """The 171 W1 cells in four classes that partition them: the controls (baseline state, no swap), the RP17-W cells (a
    symlinked plugin.json or .claude-plugin: loads), the 4 QC-W cells (the plan directory is no directory: skipped), and the
    swap cells of RP22 (144, the cells of the W1 digest)."""
    cells = list(pm.cells_of("W1"))
    controls = [c for c in cells if c.state == c.slot.baseline]
    loads = [c for c in cells if c.slot.ident in ("PJ", "P_cp") and c.state in ("S4", "S5")]
    qc = [c for c in cells if c.ident in QC_W]
    taken = {c.ident for c in controls + loads + qc}
    return controls, loads, qc, [c for c in cells if c.ident not in taken]


def w1_expected(c):
    """``(exit code, lines)`` of ``apply`` after the swap, from the hand text of the C row of the same slot and state; ``None``
    for the cells where ``apply`` writes (S1 of the WRITE_SLOTS: the C row is the plan that inserts or creates the object)."""
    s, st, p = c.slot.ident, c.state, c.slot.path
    cfg = pm.CFG
    if s in WRITE_SLOTS and st == "S1":
        return None
    if c.ident in QC_W:  # row QC: the glob `*/handoff.md` skips a non-directory plan directory (D-Q4, schema.py:879-881, :890-891)
        return 0, ["no changes"]
    if s == "CFG":  # RP1 (missing), RP2 (the 4c.1 text, run 51), RP3
        if st == "S1":
            return 1, ["FAIL upgrade.config: %s: missing; run /strict-delivery:init" % cfg]
        return 1, ["FAIL upgrade.config: %s: %s" % (cfg, "is a symlink" if st in LINKS else NOT_MANAGED)]
    if s in ("REC", "FMR", "CTX"):  # RP7, RP5, RP6 (CTX S3, S7-S9 have no C row: the role table :799 reads CTX as REC)
        if st == "S1":
            return 0, ["no changes"]
        return 1, ["FAIL upgrade.migrate.%s: %s" % (p, "is a symlink" if st in LINKS else NOT_MANAGED)]
    if s in ("CLM", "GI", "WF"):  # RP10, RP11, RP12 (WF under `--ci yes`, FLAGS: `is a symlink` for S4-S6, F-20261216-4ham is `--ci` omitted)
        return 1, ["FAIL upgrade.conflict: %s: %s" % (p, "is a symlink" if st in LINKS else NOT_MANAGED)]
    if s in ("HK1", "HK2"):  # RP14
        return 1, ["FAIL upgrade.conflict: githooks.%s: foreign" % os.path.basename(p)]
    if s == "P_sd":  # RP1 (S1), RP4
        if st == "S1":
            return 1, ["FAIL upgrade.config: %s: missing; run /strict-delivery:init" % cfg]
        return 1, ["FAIL upgrade.config: %s: parent .strict-delivery is not a directory" % cfg]
    if s in ("P_state", "P_dec", "P_plans", "P_plandir"):  # RP8
        if st == "S1":
            return 0, ["no changes"]
        reason = "is a symlink; directories must be real directories" if st in LINKS else "is not a directory"
        return 1, ["FAIL upgrade.migrate.%s: %s" % (p, reason)]
    if s in ("P_gh", "P_wf"):  # RP13
        return 1, ["FAIL upgrade.conflict: %s: parent %s is not a directory" % (pm.WF, p)]
    if s == "P_hooks":  # RP15
        return 1, ["FAIL upgrade.conflict: <R>/.git/hooks: exists and is not a directory"]
    if s == "PJ":  # RP16
        reason = "is not a regular file" if st in NONREG else "cannot be read (FileNotFoundError)"
        return 1, ["FAIL upgrade.input: .claude-plugin/plugin.json: " + reason]
    if s == "P_cp":  # RP16
        reason = "cannot be read (FileNotFoundError)" if st in ("S1", "S6") else "cannot be read (NotADirectoryError)"
        return 1, ["FAIL upgrade.input: .claude-plugin/plugin.json: " + reason]
    raise AssertionError("no expectation for %s" % c.ident)


def slot_matcher(ctx, slot):
    """``is_slot(path, dir_fd)``: an ``os.open`` of exactly the slot, by its absolute path or by its name from the descriptor
    of its parent directory (the two ways the library readers reach it)."""
    top = ctx.fw if slot.tree == "fw" else ctx.root
    slot_abs = os.path.join(top, slot.path)
    last = os.path.basename(slot.path)
    st = os.lstat(os.path.dirname(slot_abs))
    parent = (st.st_dev, st.st_ino)

    def is_slot(path, dir_fd):
        try:
            name = os.fsdecode(path)
        except TypeError:
            return False
        if dir_fd is None:
            return name == slot_abs
        if name != last:
            return False
        got = os.fstat(dir_fd)
        return (got.st_dev, got.st_ino) == parent
    return is_slot


def swap(case, ctx, cell, state):
    """Put the slot into ``state``. The file slots' baseline S2 is swapped for another regular file (an object that is a
    different file with other bytes), which ``set_state`` leaves alone as the baseline; every other state is ``set_state``."""
    slot = cell.slot
    if state == "S2" and slot.baseline == "S2":
        p = os.path.join(ctx.fw if slot.tree == "fw" else ctx.root, slot.path)
        os.rename(p, os.path.join(ctx.aside, slot.ident))
        with pm.OPEN_IO(p, "w", encoding="utf-8") as fh:
            fh.write("another regular file\n")
        return
    case.set_state(cell, ctx, state)


def w0_hook(case, ctx, cell, call, res):
    """Moment W0: the first ``os.open`` of the slot finds it in the cell's state (the swap runs just before the real call);
    ``res["fired"]`` says whether the run opened the slot at all, ``root0``/``out0`` are the trees right after the swap."""
    res["fired"] = 0
    is_slot = slot_matcher(ctx, cell.slot)
    inner = os.open

    def window(path, flags_, *a, dir_fd=None, **kw):
        if not res["fired"] and is_slot(path, dir_fd):
            res["fired"] = 1
            swap(case, ctx, cell, cell.state)
            res["root0"] = pm.tree(ctx.root)
            res["out0"] = pm.tree(ctx.outside)
        return inner(path, flags_, *a, dir_fd=dir_fd, **kw)
    with mock.patch.object(os, "open", window):
        call()


def w0_control(case, ctx, cell, call, res):
    """The control of W0: the same run with no swap. ``root0`` and ``out0`` are the trees before the call, so a write by ``plan``
    (or through a link) makes ``problems`` fail the cell; without them ``run_cell`` compares the trees after the call with
    themselves (F-20261216-dasc)."""
    res["fired"] = 0
    res["root0"] = pm.tree(ctx.root)
    res["out0"] = pm.tree(ctx.outside)
    call()


def w1_hook(case, ctx, cell, call, res):
    """Moment W1: ``plan`` (baseline, ``res["plan"]``), the swap, the trees, then ``apply`` (its result is the cell's)."""
    res["root_start"] = pm.tree(ctx.root)
    call("plan")
    res["plan"] = (res["code"], res["out"], res["err"])
    case.set_state(cell, ctx, cell.state)
    res["root0"] = pm.tree(ctx.root)
    res["out0"] = pm.tree(ctx.outside)
    call("apply")


def regular_files(snapshot):
    """``{relative path: bytes}`` of the regular files of a ``pm.tree`` snapshot, without git's ``*.sample`` hook files (they lie
    in the hooks directory that the P_hooks swap moves away, and ``apply`` writes only the two shims into the new one)."""
    return {row[0]: row[2] for row in snapshot
            if isinstance(row[1], int) and stat.S_ISREG(row[1]) and not row[0].endswith(".sample")}


class UpgradePathMatrixW01Test(pm.CellVerdicts):
    """The cells of W0 (``cells_of("W0")``) and W1 (``cells_of("W1")``)."""

    # ---------------------------------------------------------------------------------------------------- helpers
    def plan_problems(self, c, flags):
        """The ``plan`` before the swap is the control's line: ``no changes``, exit 0."""
        res = self.result(c, w1_hook, "apply", flags)
        return [] if res["plan"] == (0, "no changes\n", "") else ["the plan before the swap printed %r" % (res["plan"],)]

    def run_w1(self, cells, want, follow=False):
        """``cells`` in seeded order: ``apply`` after the swap against ``want(cell) = (code, lines)`` and the plan before it."""
        for c in pm.shuffled(cells):
            flags = flags_of(c)
            code, lines = want(c)
            with self.subTest(cell=c.ident, flags=" ".join(flags), sub="apply"):
                bad = self.plan_problems(c, flags) + self.problems(c, code, lines, flags=flags, hook=w1_hook, sub="apply",
                                                                   follow=follow)
                self.assertEqual(bad, [], c.ident)

    def window_problems(self, res):
        """The invariants of a W0 cell, whatever the outcome: no traceback, no hang, an exit code of a run (0 or 1), nothing
        written (the trees after the call are those right after the swap, the repository's and the outside one's, so nothing was
        written through a link either), no access outside the sandbox."""
        bad = []
        if res["exc"]:
            bad.append("a traceback escaped: " + res["exc"])
        if res["hang"]:
            bad.append("the run did not return")
        if res["root1"] != res["root0"]:
            bad.append("the repository tree changed after the swap")
        if res["out1"] != res["out0"]:
            bad.append("the outside tree changed")
        if pm.violations(res):
            bad.append("an access outside the sandbox: %r" % (pm.violations(res)[:3],))
        if not (res["exc"] or res["hang"]) and res["code"] not in (0, 1):
            bad.append("exit %r" % (res["code"],))
        return bad

    def write_problems(self, c, flags):
        """``apply`` re-creates the object the swap removed (S1 of a WRITE_SLOTS slot): exit 0, nothing printed (the object is
        written with the bytes it had, so ``git diff`` of it is empty), the regular files of the repository are those of the
        start, the outside directory is untouched, a hook shim has mode 0o755."""
        res = self.result(c, w1_hook, "apply", flags)
        bad = []
        if res["exc"] or res["hang"]:
            bad.append("traceback %r or hang %r" % (res["exc"], res["hang"]))
        elif (res["code"], pm.normalised(res), res["err"]) != (0, [], ""):
            bad.append("exit %r lines %r stderr %r, want 0, no lines" % (res["code"], pm.normalised(res), res["err"]))
        if regular_files(res["root1"]) != regular_files(res["root_start"]):
            bad.append("the files after apply differ from the start: %r" % (
                sorted(set(regular_files(res["root1"]).items()) ^ set(regular_files(res["root_start"]).items()))[:2],))
        if res["out1"] != res["out0"]:
            bad.append("the outside tree changed")
        if pm.violations(res):
            bad.append("an access outside the sandbox: %r" % (pm.violations(res)[:3],))
        if res["reached"]:
            bad.append("a link target was opened: %r" % (res["reached"][:3],))
        if c.slot.ident in ("HK1", "HK2", "P_hooks"):
            shims = {row[0]: stat.S_IMODE(row[1]) for row in res["root1"]
                     if row[0] in (".git/hooks/pre-commit", ".git/hooks/pre-push")}
            if sorted(shims) != [".git/hooks/pre-commit", ".git/hooks/pre-push"] or set(shims.values()) != {0o755}:
                bad.append("the shims after apply: %r" % (shims,))
        return bad

    # ---------------------------------------------------------------------------------------------------------- CNT
    def test_pm_w01_counts(self):  # row CNT
        w0, w1 = list(pm.cells_of("W0")), list(pm.cells_of("W1"))
        self.assertEqual((len(w0), len(w1)), (63, 171))
        self.assertEqual((len({c.ident for c in w0}), len({c.ident for c in w1})), (63, 171))  # each id once
        self.assertEqual({c.slot.ident for c in w0}, {"CFG", "REC", "FMR", "CTX", "PJ", "HK1", "HK2"})
        self.assertEqual(len({c.slot.ident for c in w1}), 19)
        self.assertEqual({c.moment for c in w0}, {"W0"})
        self.assertEqual({c.moment for c in w1}, {"W1"})
        self.assertEqual(len([c for c in w0 if c.state in ("S3", "S4", "S5", "S6", "S7", "S8", "S9")]), 49)  # RP21
        self.assertEqual(len([c for c in w0 if c.state in ("S1", "S2")]), 14)  # RP21-S12
        # QC-W: the W1 twins of row QC (F-20261216-amtt, Q-CFG55-1 (a)), listed by id; no cell of W1 is left out
        controls, loads, qc, swaps = w1_groups()
        self.assertEqual(list(QC_W), ["P_plandir.S2.W1", "P_plandir.S7.W1", "P_plandir.S8.W1", "P_plandir.S9.W1"])
        self.assertEqual([c.ident for c in qc], list(QC_W))
        self.assertEqual((len(controls), len(loads), len(qc), len(swaps)), (19, 4, 4, 144))
        every = [c.ident for c in controls + loads + qc + swaps]
        self.assertEqual(sorted(every), sorted(c.ident for c in w1))  # a partition: no cell twice, none lost
        self.assertEqual(len(every), 171)
        self.assertEqual(sorted(c.ident for c in controls),
                         sorted("%s.%s.W1" % (s.ident, s.baseline) for s in pm.SLOTS))
        # the cells where apply writes: S1 of the eight WRITE_SLOTS, none of them left out
        self.assertEqual([c.ident for c in swaps if w1_expected(c) is None],
                         [c.ident for c in swaps if c.state == "S1" and c.slot.ident in WRITE_SLOTS])
        self.assertEqual(len([c for c in swaps if w1_expected(c) is None]), 8)

    # ---------------------------------------------------------------------------------------------------------- CT
    def test_pm_w01_controls(self):  # row CT: every slot of W0 and W1 in its baseline state, no swap
        w0 = [c for c in pm.cells_of("W0") if c.state == c.slot.baseline]
        self.assertEqual(len(w0), 7)
        for c in pm.shuffled(w0):  # `plan`, the unchanged repository's line
            with self.subTest(cell=c.ident, moment="W0"):
                self.assertEqual(self.problems(c, 0, ["no changes"], hook=w0_control), [], c.ident)
        controls = w1_groups()[0]
        self.assertEqual(len(controls), 19)
        self.run_w1(controls, lambda c: (0, ["no changes"]))  # `apply`: exit 0, nothing written (``problems`` compares the trees)

    # ------------------------------------------------------------------------------------------------ RP21, RP21-S12
    def test_pm_matrix_windows_recorded(self):  # rows RP21 (S3-S9) and RP21-S12 (S1, S2): W0, 63 cells
        cells = list(pm.cells_of("W0"))
        self.assertEqual(len(cells), 63)
        lines, fired = [], {}
        for c in pm.shuffled(cells):
            with self.subTest(cell=c.ident):
                res = self.result(c, w0_hook)
                lines.append("%s=%s" % (c.ident, pm.outcome(res)))
                fired[c.slot.ident] = fired.get(c.slot.ident, 0) + res["fired"]
                self.assertEqual(self.window_problems(res), [], c.ident)
            with self.subTest(cell=c.ident, check="fired"):  # the swap happened: the trees compared are those right after it
                self.assertEqual(res["fired"], 0 if c.ident in NO_WINDOW else 1, c.ident)
        lines.sort()
        for line in lines:
            sys.stderr.write(line + "\n")
        for ident in sorted(fired):
            sys.stderr.write("path matrix W0 window %s: the slot was opened in %d of 9 cells\n" % (ident, fired[ident]))
        sys.stderr.write("path matrix W0 outcome digest %s over %d cells\n" % (
            hashlib.sha256("\n".join(lines).encode("utf-8")).hexdigest()[:16], len(lines)))

    # ----------------------------------------------------------------------------------------------------------- RP22
    def test_pm_swap_after_plan(self):  # row RP22 (MG24, Q5 (a), AP26): W1, the swap cells
        swaps = w1_groups()[3]
        self.assertEqual(len(swaps), 144)
        writes = [c for c in swaps if w1_expected(c) is None]
        refused = [c for c in swaps if w1_expected(c) is not None]
        self.assertEqual((len(writes), len(refused)), (8, 136))
        self.run_w1(refused, w1_expected)
        qc = w1_groups()[2]  # QC-W: the plan directory swapped to a file, a FIFO, a socket or a device is skipped (D-Q4)
        self.assertEqual(len(qc), 4)
        self.run_w1(qc, w1_expected)
        # an object that ``apply`` creates again (S1 of the WRITE_SLOTS): the C row is the plan that would insert it
        for c in pm.shuffled(writes):
            with self.subTest(cell=c.ident, sub="apply", write=True):
                self.assertEqual(self.plan_problems(c, flags_of(c)) + self.write_problems(c, flags_of(c)), [], c.ident)
        # records (Q5 (b)): a decision, front-matter or context file swapped after ``plan`` is read again by ``apply``; the window
        # of ``Store.replace`` between its check and its write is accepted and not asserted. The outcome of each record cell is
        # recorded in the run output.
        lines = sorted("%s=%s" % (c.ident, pm.outcome(self.result(c, w1_hook, "apply", flags_of(c))))
                       for c in swaps if c.slot.ident in ("REC", "FMR", "CTX"))
        self.assertEqual(len(lines), 24)  # REC, FMR, CTX x (S1, S3-S9)
        for line in lines:
            sys.stderr.write(line + "\n")
        every = sorted("%s=%s" % (c.ident, pm.outcome(self.result(c, w1_hook, "apply", flags_of(c)))) for c in swaps)
        sys.stderr.write("path matrix W1 outcome digest %s over %d cells\n" % (
            hashlib.sha256("\n".join(every).encode("utf-8")).hexdigest()[:16], len(every)))

    # --------------------------------------------------------------------------------------------------------- DG
    def test_pm_w01_digests(self):  # row DG (G2e): the W0 and W1 outcome digests, pinned (sha256 of the sorted `cell-id=outcome` lines)
        w0 = sorted("%s=%s" % (c.ident, pm.outcome(self.result(c, w0_hook))) for c in pm.cells_of("W0"))
        swaps = w1_groups()[3]
        w1 = sorted("%s=%s" % (c.ident, pm.outcome(self.result(c, w1_hook, "apply", flags_of(c)))) for c in swaps)
        self.assertEqual((len(w0), len(w1)), (63, 144))
        got = tuple(hashlib.sha256("\n".join(lines).encode("utf-8")).hexdigest()[:16] for lines in (w0, w1))
        sys.stderr.write("path matrix W0 outcome digest %s over 63 cells, W1 outcome digest %s over 144 cells\n" % got)
        self.assertEqual(got, (W0_DIGEST, W1_DIGEST))

    # ------------------------------------------------------------------------------------------------------- RP17-W
    def test_pm_plugin_symlink_windows(self):  # row RP17-W (OQ-R7 (a), domain :982): W0 PJ S4, S5; W1 PJ, P_cp S4, S5
        w0 = [c for c in pm.cells_of("W0") if c.slot.ident == "PJ" and c.state in ("S4", "S5")]
        loads = w1_groups()[1]
        self.assertEqual((len(w0), len(loads)), (2, 4))  # P_cp is no W0 slot: 6 cells exist, not the 8 the table says
        for c in pm.shuffled(w0):  # `plugin.py` follows the link: the plan is the baseline's
            with self.subTest(cell=c.ident):
                self.assertEqual(self.problems(c, 0, ["no changes"], hook=w0_hook, follow=True), [], c.ident)
                res = self.result(c, w0_hook)
                self.assertEqual(res["fired"], 1, c.ident)  # the swap happened, before the first open of the manifest
                self.assertTrue(res["reached"], c.ident)  # and the read went through the link
        self.run_w1(loads, lambda c: (0, ["no changes"]), follow=True)
        for c in loads:
            with self.subTest(cell=c.ident, followed=True):
                self.assertTrue(self.result(c, w1_hook, "apply", ())["reached"], c.ident)


if __name__ == "__main__":
    unittest.main()
