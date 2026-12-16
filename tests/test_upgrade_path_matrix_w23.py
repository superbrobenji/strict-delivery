"""Task 4e.1 (R-P, owner rule 2026-11-26 21:10, stream-common :69), part G2e: the moments W2 and W3 of the generated path matrix
for ``upgrade`` (the generator and the harness are in ``tests/test_upgrade_path_matrix.py``, imported here as ``pm``; the swap
helpers of the W0/W1 module as ``w01``).

W2 (117 cells, 13 slots x S1-S9): ``apply`` writes the slot, and between the writer's read or check and its write the slot is
put into the cell's state: the hook wraps the writer's first real call below the read (the ``os.open`` that makes the temporary
file for ``managed.overwrite``; ``os.replace`` for state S3; the entry of ``managed.overwrite`` for a parent, so the descriptor
walk finds the parent already swapped; ``tempfile.mkstemp`` in ``Store.replace`` and in ``githooks._write``), swaps, and makes
the real call. W3 (54 cells, 6 slots x S1-S9): ``apply`` removes the slot (``--ci no``, ``--hooks no``) and the swap is made at
the second ``os.stat`` of the slot's name inside ``managed.remove`` (the identity check, after the header read and before the
``os.unlink``), or at the entry of ``managed.remove`` for a parent. The smallest pre-state per slot is ``SPEC`` below; each cell
first runs ``plan`` and asserts that it names exactly that write or removal, so the window has teeth. Expected texts are written by
hand from the domain rows (task-4e.1-domain.md :844-847) and the managed.py messages at their source lines (``_NOT_MANAGED``
managed.py:38; ``_ABSENT``, ``_PARENT``, ``_refused`` :664-670; ``_cannot`` :673-675; ``_replace`` :763-791; ``_unlink`` :794-802;
``_still`` :731-741), printed by upgrade as ``FAIL upgrade.write: <text>`` and ``written: nothing`` (upgrade.py:905-906 text
shape); never read from a run of the code under test."""
import contextlib
import hashlib
import os
import stat
import sys
import tempfile
import unittest
from unittest import mock

from gates.lib import managed
from tests import test_upgrade as tu
from tests import test_upgrade_path_matrix as pm
from tests import test_upgrade_path_matrix_w01 as w01

OLD = "0.0.1"  # an older version than the plugin's 0.1.0 (the block version, the workflow pin)
FAKE_CHR = os.stat_result((stat.S_IFCHR | 0o600, 1, 1, 1, 0, 0, 0, 0, 0, 0))  # state S9 as the harness builds it
NOT_MANAGED = "exists and is not framework-managed"  # managed.py:38
ABSENT = "does not exist"  # managed.py:664
DIRECTORY = "Is a directory"  # EISDIR strerror: ``os.replace`` of a file over a directory (domain :541 P-M4)
# W3, P_hooks (RP26 read so for this slot: decision of controller C56, run 56, owner delegation on wording, stream-config-56-log.md
# :21): a shim is removed with the hooks directory itself as ``root`` (upgrade.py:686-691), so a swapped hooks directory is refused
# by the root checks, not as ``parent <p> is not a directory``. The behaviour is the row's (exit 1, ``written: nothing``, nothing
# unlinked, the outside tree equal); the two texts are written by hand from their managed.py source lines.
ROOT_NOT_DIR = "root: not a directory"  # managed.py:208-209 (_check_root: ``root == "" or not os.path.isdir(root)``): S2, S6-S9
ROOT_LINK = "root: is a symbolic link or not a directory"  # managed.py:597-598 (_at_root: O_NOFOLLOW gives ELOOP or ENOTDIR): S4, S5
W2_ID, W3_ID = "W2", "W3"
# The W2 literal is the value printed by the run in which every verdict test of this module was green (only the two digest
# assertions failed, with these literals zero): both interpreters printed W2 `3b340b256ea5b4e8` over 117 cells
# (/private/tmp/claude-501/c163.dz0uiP/run3.out lines 18-19 on 3.9, 231-232 on 3.13); no W2 cell changed since (the red run of
# C167 printed the same W2 value again). The W3 literal is the value printed over all 54 W3 cells (the 47 of C163 and the 7
# P_hooks cells, pinned by hand texts): `4d4ff8eaee0a18f1` over 54 cells on both interpreters, printed by the red run of the
# per-row proof (a failing module's output is kept; the digest does not depend on the expected texts)
# (/private/tmp/claude-501/c167.aQasNe/run1.out line 19 on 3.9, line 2990 on 3.13); the green run (run2.out lines 1-2: `Ran 7 tests; OK`
# on both) passed test_pm_w23_digests with this literal, every verdict test green.
# F-20261216-xb4f: `pm.outcome` replaces an operating-system error text by a token (W2 holds `Is a directory`), so the W2 value changed
# from `3b340b256ea5b4e8` to `3db2f5767ea25975`, printed on both interpreters by /private/tmp/claude-501/c176.8CNXhX/run2.out (lines 18
# and 294); W3 holds none (`4d4ff8eaee0a18f1` again on 3.13, line 295).
W2_DIGEST = "3db2f5767ea25975"
W3_DIGEST = "4d4ff8eaee0a18f1"


def edit(ctx, rel, fn):
    p = os.path.join(ctx.root, rel)
    with pm.OPEN_IO(p, "r", encoding="utf-8", newline="") as fh:
        text = fh.read()
    new = fn(text)
    if new == text:
        raise AssertionError("the pre-state of %s changes nothing" % rel)
    with pm.OPEN_IO(p, "w", encoding="utf-8", newline="") as fh:
        fh.write(new)


def older_config(case, ctx):
    edit(ctx, pm.CFG, lambda t: "\n".join("framework_version: 0.0.0" if ln.startswith("framework_version:") else ln
                                          for ln in t.split("\n")))


def older_decision(case, ctx):
    edit(ctx, pm.DEC, lambda t: t.replace("schema: decision/2", "schema: decision/1"))


def older_text(rel, text):
    return lambda case, ctx: edit(ctx, rel, lambda t: text)


def stale_shim(name):
    """A shim with its own header and the wrong mode: ``githooks._state`` calls it ``stale`` and the plan names it."""
    return lambda case, ctx: os.chmod(os.path.join(ctx.root, ".git", "hooks", name), 0o644)


def drop_shim(name):
    return lambda case, ctx: os.unlink(os.path.join(ctx.root, ".git", "hooks", name))


def nothing(case, ctx):
    return None


class Spec:
    """``prepare``: the pre-state; ``flags``: the run's flags; ``kind``: where the swap happens (``temp``, ``entry_overwrite``,
    ``store``, ``hook`` for W2; ``stat2``, ``entry_remove`` for W3); ``names``: what ``plan`` must name (the lines that start
    with ``--- a/``, ``hook `` or ``remove ``, ``<R>`` for the repository); ``nth``: which ``githooks._write`` is the slot's."""

    def __init__(self, prepare, flags, kind, names, nth=1):
        self.prepare, self.flags, self.kind, self.names, self.nth = prepare, flags, kind, names, nth


CI_YES, CI_NO, HK_YES, HK_NO = ("--ci", "yes"), ("--ci", "no"), ("--hooks", "yes"), ("--hooks", "no")
OLD_CLM = older_text("CLAUDE.md", tu.claude_block(OLD))
OLD_GI = older_text(".gitignore", tu.ignore_block(OLD))
OLD_WF = older_text(pm.WF, tu.workflow("v" + OLD))
H = "hook <R>/.git/hooks/"
RM = "remove <R>/.git/hooks/"
SPEC = {
    # W2. Slot: pre-state, writer and wrapped call (the report lists them again).
    ("CFG", "W2"): Spec(older_config, (), "temp", ["--- a/" + pm.CFG]),  # managed.overwrite; os.open of the temp file
    ("CLM", "W2"): Spec(OLD_CLM, (), "temp", ["--- a/CLAUDE.md"]),
    ("GI", "W2"): Spec(OLD_GI, (), "temp", ["--- a/.gitignore"]),
    ("WF", "W2"): Spec(OLD_WF, CI_YES, "temp", ["--- a/" + pm.WF]),
    ("REC", "W2"): Spec(older_decision, (), "store", ["--- a/" + pm.DEC]),  # Store.replace; tempfile.mkstemp
    ("HK1", "W2"): Spec(stale_shim("pre-commit"), HK_YES, "hook", [H + "pre-commit"], 1),  # githooks._write; mkstemp #1
    ("HK2", "W2"): Spec(stale_shim("pre-push"), HK_YES, "hook", [H + "pre-push"], 2),  # mkstemp #2
    ("P_sd", "W2"): Spec(older_config, (), "entry_overwrite", ["--- a/" + pm.CFG]),  # entry of managed.overwrite
    ("P_state", "W2"): Spec(older_decision, (), "store", ["--- a/" + pm.DEC]),  # its only writer is Store.replace
    ("P_dec", "W2"): Spec(older_decision, (), "store", ["--- a/" + pm.DEC]),
    ("P_gh", "W2"): Spec(OLD_WF, CI_YES, "entry_overwrite", ["--- a/" + pm.WF]),
    ("P_wf", "W2"): Spec(OLD_WF, CI_YES, "entry_overwrite", ["--- a/" + pm.WF]),
    ("P_hooks", "W2"): Spec(stale_shim("pre-commit"), HK_YES, "hook", [H + "pre-commit"], 1),
    # W3. The other shim is dropped, so the plan removes exactly one file.
    ("WF", "W3"): Spec(nothing, CI_NO, "stat2", ["remove " + pm.WF]),  # managed.remove; the identity check's os.stat
    ("HK1", "W3"): Spec(drop_shim("pre-push"), HK_NO, "stat2", [RM + "pre-commit"]),
    ("HK2", "W3"): Spec(drop_shim("pre-commit"), HK_NO, "stat2", [RM + "pre-push"]),
    ("P_gh", "W3"): Spec(nothing, CI_NO, "entry_remove", ["remove " + pm.WF]),  # entry of managed.remove
    ("P_wf", "W3"): Spec(nothing, CI_NO, "entry_remove", ["remove " + pm.WF]),
    ("P_hooks", "W3"): Spec(drop_shim("pre-push"), HK_NO, "entry_remove", [RM + "pre-commit"]),
}

def flags_of(cell):
    return SPEC[(cell.slot.ident, cell.moment)].flags


def plan_names(out):
    return [ln for ln in out.splitlines() if ln.startswith(("--- a/", "hook ", "remove "))]


def leftovers(ctx):
    """Every temporary file of the writers left anywhere in the cell's directory (the repository, the outside directory)."""
    out = []
    for d, dirs, files in os.walk(ctx.base):
        out.extend(os.path.join(d, n) for n in dirs + files if n.startswith((".sd-managed-", ".sd-hook-")))
    return sorted(out)


def w23_hook(case, ctx, cell, call, res):
    """The cell: pre-state, ``plan`` (``res["plan"]``), then ``apply`` with the slot swapped to the cell's state at the first
    real call below the writer's read or check (``res["fired"]`` counts the swaps; ``root0``/``out0`` are the trees right
    after it)."""
    spec = SPEC[(cell.slot.ident, cell.moment)]
    spec.prepare(case, ctx)
    res["root_start"] = pm.tree(ctx.root)
    call("plan")
    res["plan"] = (res["code"], res["out"].replace(ctx.root, "<R>"), res["err"])
    res["fired"], res["tmp_left"] = 0, []
    is_slot = w01.slot_matcher(ctx, cell.slot)
    state = {"chr": False, "armed": False, "stats": 0, "n": 0}
    real_stat, real_open, real_replace, real_mkstemp = os.stat, os.open, os.replace, tempfile.mkstemp
    real_overwrite, real_remove = managed.overwrite, managed.remove
    kind = "replace" if spec.kind == "temp" and cell.state == "S3" else spec.kind  # S3: over a directory, after the check

    def fire():
        res["fired"] += 1
        w01.swap(case, ctx, cell, cell.state)
        state["chr"] = cell.state == "S9"
        # the temporary file the writer has made by now (the S3 swap is at ``os.replace``) is not part of the swapped state
        res["root0"] = [row for row in pm.tree(ctx.root) if not os.path.basename(row[0]).startswith(".sd-managed-")]
        res["out0"] = pm.tree(ctx.outside)

    def stater(path, *a, dir_fd=None, **kw):
        if dir_fd is not None and kw.get("follow_symlinks", True) is False and is_slot(path, dir_fd):
            if kind == "stat2" and state["armed"]:
                state["stats"] += 1
                if state["stats"] == 2 and not res["fired"]:
                    fire()
            if state["chr"]:
                return FAKE_CHR  # the slot is a character device: the identity check sees another object
        return real_stat(path, *a, dir_fd=dir_fd, **kw)

    def opener(path, flags_, *a, dir_fd=None, **kw):
        if not res["fired"] and dir_fd is not None and flags_ & os.O_CREAT and os.fsdecode(path).startswith(".sd-managed-"):
            fire()
        return real_open(path, flags_, *a, dir_fd=dir_fd, **kw)

    def replacer(src, dst, *a, **kw):
        if not res["fired"] and os.fsdecode(src).startswith(".sd-managed-"):
            fire()
        return real_replace(src, dst, *a, **kw)

    def mkstemp(*a, **kw):
        if (kw.get("suffix") == ".tmp") if kind == "store" else (kw.get("prefix") == ".sd-hook-"):
            state["n"] += 1
            if state["n"] == spec.nth and not res["fired"]:
                fire()
        return real_mkstemp(*a, **kw)

    def entering(real):
        def wrapper(*a, **kw):
            if not res["fired"]:
                fire()
            return real(*a, **kw)
        return wrapper

    def arming(*a, **kw):
        state["armed"] = True
        return real_remove(*a, **kw)

    with contextlib.ExitStack() as stack:
        stack.enter_context(mock.patch.object(os, "stat", stater))
        if kind == "temp":
            stack.enter_context(mock.patch.object(os, "open", opener))
        elif kind == "replace":
            stack.enter_context(mock.patch.object(os, "replace", replacer))
        elif kind in ("store", "hook"):
            stack.enter_context(mock.patch.object(tempfile, "mkstemp", mkstemp))
        elif kind == "entry_overwrite":
            stack.enter_context(mock.patch.object(managed, "overwrite", entering(real_overwrite)))
        elif kind == "entry_remove":
            stack.enter_context(mock.patch.object(managed, "remove", entering(real_remove)))
        else:
            stack.enter_context(mock.patch.object(managed, "remove", arming))
        try:
            call("apply")
        finally:
            res["tmp_left"] = leftovers(ctx)


def w23_control(case, ctx, cell, call, res):
    """The control: the same pre-state, ``plan``, ``apply`` with no swap."""
    spec = SPEC[(cell.slot.ident, cell.moment)]
    spec.prepare(case, ctx)
    res["root_start"] = pm.tree(ctx.root)
    res["out_start"] = pm.tree(ctx.outside)
    call("plan")
    res["plan"] = (res["code"], res["out"].replace(ctx.root, "<R>"), res["err"])
    call("apply")


def files(snapshot):
    """``{relative path: (mode, bytes)}`` of the regular files of a ``pm.tree`` snapshot, without git's ``*.sample`` files."""
    return {row[0]: (row[1], row[2]) for row in snapshot
            if isinstance(row[1], int) and stat.S_ISREG(row[1]) and not row[0].endswith(".sample")}


def others(snapshot):
    return [row for row in snapshot if not (isinstance(row[1], int) and stat.S_ISREG(row[1]))]


def refused(path, reason):
    return ["FAIL upgrade.write: apply refused: %s: %s" % (path, reason), "written: nothing"]


# W2 targets of a slot's write, as the path the writer is called with (a managed.py refusal names it).
CHILD = {"CFG": pm.CFG, "CLM": "CLAUDE.md", "GI": ".gitignore", "WF": pm.WF, "P_sd": pm.CFG, "P_gh": pm.WF, "P_wf": pm.WF}
# W3: the path ``managed.remove`` is called with (upgrade.py:686-691: a shim is removed from its own directory, by name).
REMOVED = {"WF": pm.WF, "HK1": "pre-commit", "HK2": "pre-push", "P_gh": pm.WF, "P_wf": pm.WF, "P_hooks": "pre-commit"}
FILE_SLOTS_W2, PARENTS_W2 = ("CFG", "CLM", "GI", "WF"), ("P_sd", "P_gh", "P_wf")
RECORDED_W2 = ("REC", "HK1", "HK2", "P_hooks", "P_state", "P_dec")
# RP25 gets P_state and P_dec: the only writer below both is ``Store.replace`` (the decision record; ``paths.decisions`` lies
# below ``paths.state``), whose check-then-write window is the accepted one of HR-RC4/MG24, not a descriptor writer that
# refuses with ``parent <p> is not a directory`` (RP24 lists P_state, P_dec beside the descriptor parents P_sd, P_gh, P_wf).
LAST_ONLY = ("REC", "HK1", "HK2")  # a swap of the slot's own name: ``os.replace`` over it never follows it


def w2_file_want(c):
    """RP23: ``(exit code, lines)`` of CFG, CLM, GI, WF; ``None`` where no row text settles the cell (S6)."""
    path = CHILD[c.slot.ident]
    if c.state == "S1":
        return 1, refused(path, ABSENT)  # OQ-M3 (a), managed.py:664, :669-670
    if c.state == "S3":
        return 1, ["FAIL upgrade.write: %s: cannot write (%s)" % (path, DIRECTORY), "written: nothing"]  # HM-O2, P-M4, :673-675
    if c.state == "S6":
        return None
    return 1, refused(path, NOT_MANAGED)  # OQ-M4 (ii), Note M-2: an identity change, managed.py:740-741


def parent_want(c, names):
    """RP24 (W2) and the parents of RP26 (W3): ``None`` for S1 and S3 (no row text)."""
    if c.state in ("S1", "S3"):
        return None
    return 1, refused(names[c.slot.ident], "parent %s is not a directory" % c.slot.path)  # managed.py:666, :685


def hooks_root_want(c):
    """RP26 for P_hooks (the decision cited at ROOT_NOT_DIR): ``None`` for S1 (the hooks directory gone) and S3 (the baseline: no
    object changes), which no row text settles."""
    if c.state in ("S1", "S3"):
        return None
    return 1, ["FAIL upgrade.write: " + (ROOT_LINK if c.state in ("S4", "S5") else ROOT_NOT_DIR), "written: nothing"]


def w3_file_want(c):
    path = REMOVED[c.slot.ident]
    return 1, refused(path, ABSENT if c.state == "S1" else NOT_MANAGED)  # OQ-M3 (a); OQ-M4 (ii), HM-R4c, CI22, HK18


class UpgradePathMatrixW23Test(pm.CellVerdicts):
    """The cells of W2 (``cells_of("W2")``) and W3 (``cells_of("W3")``)."""

    def cells(self, moment, slots, states=pm.STATES):
        return [c for c in pm.cells_of(moment) if c.slot.ident in slots and c.state in states]

    def result_of(self, c):
        return self.result(c, w23_hook, "apply", flags_of(c))

    def plan_problems(self, c):
        """The pre-state's ``plan`` exits 0 and names exactly the one write or removal of the slot."""
        res, spec = self.result_of(c), SPEC[(c.slot.ident, c.moment)]
        code, out, err = res["plan"]
        bad = []
        if (code, err) != (0, ""):
            bad.append("the plan before the swap: exit %r, stderr %r, out %r" % (code, err, out[:300]))
        if plan_names(out) != spec.names:
            bad.append("the plan names %r, want %r" % (plan_names(out), spec.names))
        return bad

    def window_problems(self, c, outside_same, no_temp, link_ok=False):
        """The invariants of a cell no row text settles, or that is recorded: no traceback, no hang, the window fired once, no
        access outside the sandbox, no link target opened, exit 0 or 1; the outside directory unchanged where ``outside_same``;
        no temporary file left where ``no_temp``."""
        res, bad = self.result_of(c), []
        if res["exc"]:
            bad.append("a traceback escaped: " + res["exc"])
        if res["hang"]:
            bad.append("the run did not return")
        if res["fired"] != 1:
            bad.append("the window fired %r times" % (res["fired"],))
        if pm.violations(res):
            bad.append("an access outside the sandbox: %r" % (pm.violations(res)[:3],))
        if res["reached"] and not link_ok:
            bad.append("a link target was opened: %r" % (res["reached"][:3],))
        if not (res["exc"] or res["hang"]) and res["code"] not in (0, 1):
            bad.append("exit %r" % (res["code"],))
        if outside_same and res["out1"] != res["out0"]:
            bad.append("the outside tree changed")
        if no_temp and res["tmp_left"]:
            bad.append("a temporary file is left: %r" % (res["tmp_left"],))
        return bad

    def run_w(self, cells, want, outside_same=True, no_temp=True, follow_states=()):
        """``cells`` in seeded order: ``apply`` after the swap against ``want(cell)`` = ``(code, lines)``, or the invariants
        and a printed outcome where ``want`` gives ``None``. Returns the printed lines. ``follow_states``: the states in which
        the code's own root check follows the swapped link (``os.path.isdir(root)``, managed.py:208), so the spy sees a
        following ``stat`` land on the link's target; the cell then still requires that nothing was opened."""
        printed = []
        for c in pm.shuffled(cells):
            flags = flags_of(c)
            with self.subTest(cell=c.ident, flags=" ".join(flags), sub="apply"):
                w = want(c)
                bad = self.plan_problems(c)
                if w is None:
                    bad += self.window_problems(c, outside_same, no_temp)
                    printed.append("%s=%s" % (c.ident, pm.outcome(self.result_of(c))))
                else:
                    code, lines = w
                    bad += self.problems(c, code, lines, flags=flags, hook=w23_hook, sub="apply", follow=c.state in follow_states)
                    if c.state in follow_states:
                        opened = [r for r in self.result_of(c)["reached"] if r[0] != "stat"]
                        if opened:
                            bad.append("a link target was opened: %r" % (opened[:3],))
                    if self.result_of(c)["fired"] != 1:
                        bad.append("the window fired %r times" % (self.result_of(c)["fired"],))
                    if no_temp and self.result_of(c)["tmp_left"]:
                        bad.append("a temporary file is left: %r" % (self.result_of(c)["tmp_left"],))
                self.assertEqual(bad, [], c.ident)
        return sorted(printed)

    # ---------------------------------------------------------------------------------------------------------- CNT
    def test_pm_w23_counts(self):  # row CNT
        w2, w3 = list(pm.cells_of("W2")), list(pm.cells_of("W3"))
        self.assertEqual((len(w2), len(w3)), (117, 54))
        self.assertEqual((len({c.ident for c in w2}), len({c.ident for c in w3})), (117, 54))  # each id once
        self.assertEqual({c.moment for c in w2}, {"W2"})
        self.assertEqual({c.moment for c in w3}, {"W3"})
        self.assertEqual({c.slot.ident for c in w2}, set(pm.MOMENT_SLOTS["W2"]))
        self.assertEqual({c.slot.ident for c in w3}, set(pm.MOMENT_SLOTS["W3"]))
        # every W2 cell is in exactly one row's set: RP23 (CFG, CLM, GI, WF), RP24 (P_sd, P_gh, P_wf), RP25 (REC, HK1, HK2,
        # P_hooks, and P_state and P_dec: their writer is Store.replace, see RECORDED_W2)
        rp23, rp24, rp25 = (self.cells("W2", s) for s in (FILE_SLOTS_W2, PARENTS_W2, RECORDED_W2))
        every = [c.ident for c in rp23 + rp24 + rp25]
        self.assertEqual((len(rp23), len(rp24), len(rp25)), (36, 27, 54))
        self.assertEqual(sorted(every), sorted(c.ident for c in w2))  # a partition: no cell twice, none lost
        self.assertEqual(len(every), 117)
        self.assertEqual(sorted(s for s in SPEC if s[1] == "W2"), sorted((s, "W2") for s in pm.MOMENT_SLOTS["W2"]))
        self.assertEqual(sorted(s for s in SPEC if s[1] == "W3"), sorted((s, "W3") for s in pm.MOMENT_SLOTS["W3"]))
        # every W3 cell is in exactly one set of RP26: the file slots (WF, HK1, HK2), the descriptor parents (P_gh, P_wf) and P_hooks
        # (whose root texts are ROOT_NOT_DIR and ROOT_LINK); none is left out
        files3, parents3, hooks3 = (self.cells("W3", s) for s in (("WF", "HK1", "HK2"), ("P_gh", "P_wf"), ("P_hooks",)))
        every3 = [c.ident for c in files3 + parents3 + hooks3]
        self.assertEqual((len(files3), len(parents3), len(hooks3)), (27, 18, 9))
        self.assertEqual(sorted(every3), sorted(c.ident for c in w3))  # a partition: no cell twice, none left out
        self.assertEqual(len(every3), 54)
        self.assertEqual(len(self.cells("W3", pm.MOMENT_SLOTS["W3"])), 54)  # the six slots of RP26 hold all of them

    # ---------------------------------------------------------------------------------------------------------- CT
    def test_pm_w23_controls(self):  # row CT: each slot in its pre-state, no swap: ``apply`` changes exactly that slot
        for moment, slots in (("W2", pm.MOMENT_SLOTS["W2"]), ("W3", pm.MOMENT_SLOTS["W3"])):
            for s in slots:
                slot = pm.BY_ID[s]
                cell = pm.Cell(slot, slot.baseline, moment)
                with self.subTest(cell=cell.ident, control=True):
                    flags = SPEC[(s, moment)].flags
                    res = self.run_cell(cell, w23_control, "apply", flags)
                    bad = []
                    if res["exc"] or res["hang"]:
                        bad.append("traceback %r or hang %r" % (res["exc"], res["hang"]))
                    code, out, err = res["plan"]
                    if (code, err) != (0, "") or plan_names(out) != SPEC[(s, moment)].names:
                        bad.append("the plan names %r, exit %r" % (plan_names(out), code))
                    if (res["code"], res["err"]) != (0, ""):
                        bad.append("apply: exit %r, stderr %r, out %r" % (res["code"], res["err"], res["out"][:300]))
                    start, end = files(res["root_start"]), files(res["root1"])
                    changed = sorted(p for p in set(start) | set(end) if start.get(p) != end.get(p))
                    # the one path the plan names: a diff header, a shim path (below ``<R>/``), or the removed workflow
                    target = SPEC[(s, moment)].names[0]
                    for pre in ("--- a/", "remove <R>/", "hook <R>/", "remove "):
                        if target.startswith(pre):
                            target = target[len(pre):]
                            break
                    if changed != [target]:
                        bad.append("apply changed %r, want exactly %r" % (changed, target))
                    if moment == "W3" and target in end:
                        bad.append("the removed file is still there")
                    if moment == "W2" and target not in end:
                        bad.append("the written file is gone")
                    if others(res["root_start"]) != others(res["root1"]):
                        bad.append("a directory, link or special file changed")
                    if res["out1"] != res["out_start"]:
                        bad.append("the outside tree changed")
                    if pm.violations(res):
                        bad.append("an access outside the sandbox: %r" % (pm.violations(res)[:3],))
                    self.assertEqual(bad, [], cell.ident)

    # ----------------------------------------------------------------------------------------------------- RP23
    def test_pm_overwrite_swap(self):  # row RP23 (OQ-M3 (a), OQ-M4 (ii), Note M-2, HM-O2, HM-O4a-f, P-M4, HR-CB4): W2
        cells = self.cells("W2", FILE_SLOTS_W2)
        self.assertEqual(len(cells), 36)
        # S6 (a dangling link put in place) has no row text (the row lists S1, S2-S5, S7-S9 and S3): CFG.S6.W2, CLM.S6.W2,
        # GI.S6.W2, WF.S6.W2 assert the invariants and print their outcome (they are in the digest)
        printed = self.run_w(cells, w2_file_want)
        self.assertEqual(len(printed), 4)
        for line in printed:
            sys.stderr.write(line + "\n")

    # ----------------------------------------------------------------------------------------------------- RP24
    def test_pm_parent_swap(self):  # row RP24 (HM-O4b, HR-CF4, HR-WF4, PS3): W2, P_sd, P_gh, P_wf
        cells = self.cells("W2", PARENTS_W2)
        self.assertEqual(len(cells), 27)
        # S1 (the parent gone) and S3 (the baseline: no object changes) have no row text: P_sd, P_gh, P_wf at S1 and S3 (6
        # cells) assert the invariants (no traceback, no hang, outside untouched, no ``.sd-managed-`` file) and print
        printed = self.run_w(cells, lambda c: parent_want(c, CHILD))
        self.assertEqual(len(printed), 6)
        for line in printed:
            sys.stderr.write(line + "\n")

    # ----------------------------------------------------------------------------------------------------- RP25
    def test_pm_writer_windows_recorded(self):  # row RP25 (HR-RC4, HR-HK4, MG24): W2, Store.replace, githooks._write
        cells = self.cells("W2", RECORDED_W2)
        self.assertEqual(len(cells), 54)
        lines = []
        for c in pm.shuffled(cells):
            with self.subTest(cell=c.ident):
                # invariants: no traceback, no hang, the window fired, nothing outside the sandbox; the writers join a path
                # (``mkstemp(dir=dirname)``, ``os.replace(tmp, path)``): the outside directory is asserted unchanged only
                # where the swapped object is the slot's own last component (LAST_ONLY); a swapped parent is followed by the
                # joined path (the accepted window), and its effect is printed as ``outside=``
                res = self.result_of(c)
                # a swapped parent (P_state, P_dec, P_hooks) is followed by the writer's joined path: the accepted window, its
                # link target is opened and written (``outside=changed`` for S5), recorded, not asserted
                bad = self.plan_problems(c) + self.window_problems(c, c.slot.ident in LAST_ONLY, False,
                                                                   link_ok=c.slot.ident not in LAST_ONLY)
                self.assertEqual(bad, [], c.ident)
                lines.append("%s=%s outside=%s" % (c.ident, pm.outcome(res), "same" if res["out1"] == res["out0"] else "changed"))
        for line in sorted(lines):
            sys.stderr.write(line + "\n")

    # ----------------------------------------------------------------------------------------------------- RP26
    def test_pm_remove_swap(self):  # row RP26 (OQ-M3 (a), OQ-M4 (ii), HM-R4a-e, CI22, HK18): W3, 54 cells
        files_ = self.cells("W3", ("WF", "HK1", "HK2"))
        parents = self.cells("W3", ("P_gh", "P_wf"))
        hooks = self.cells("W3", ("P_hooks",))
        self.assertEqual((len(files_), len(parents), len(hooks)), (27, 18, 9))
        self.run_w(files_, w3_file_want)  # S1 gone; S2 foreign, S3-S9: refused, the foreign object stays (root1 == root0)
        printed = self.run_w(parents, lambda c: parent_want(c, REMOVED))
        self.assertEqual(len(printed), 4)  # S1 and S3 of P_gh and P_wf: no row text
        # P_hooks S2, S4-S9 (7 cells): the root texts (ROOT_NOT_DIR, ROOT_LINK), exit 1, ``written: nothing``, nothing unlinked, the
        # outside tree equal (``problems``); S4, S5: the code's ``os.path.isdir(root)`` follows the link (a ``stat``, not an open)
        printed += self.run_w(hooks, hooks_root_want, follow_states=("S4", "S5"))
        self.assertEqual(len(printed), 6)  # S1 and S3 of the three parents: no row text
        for line in printed:
            sys.stderr.write(line + "\n")

    # ------------------------------------------------------------------------------------------------------- DG
    def digest_of(self, moment):
        cells = list(pm.cells_of(moment))
        lines = sorted("%s=%s" % (c.ident, pm.outcome(self.result_of(c))) for c in cells)
        return hashlib.sha256("\n".join(lines).encode("utf-8")).hexdigest()[:16], len(lines)

    def test_pm_w23_digests(self):  # row DG
        w2, n2 = self.digest_of("W2")
        w3, n3 = self.digest_of("W3")
        sys.stderr.write("path matrix W2 outcome digest %s over %d cells\n" % (w2, n2))
        sys.stderr.write("path matrix W3 outcome digest %s over %d cells\n" % (w3, n3))
        self.assertEqual((n2, n3), (117, 54))
        self.assertEqual((w2, w3), (W2_DIGEST, W3_DIGEST))


if __name__ == "__main__":
    unittest.main()
