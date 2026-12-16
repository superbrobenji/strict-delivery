"""Task 4d.4 part B, FR1-c child 2a1: G-F, the members of the class statements of F-20261210-58db and F-20261211-4a2u, through
``init plan`` and ``init apply`` with ``doctor.existing`` in the plan (split from tests/test_init_doctor_b.py: one call stays under 20
minutes, stream-common :94).

The member list is the one of tests/test_init_existing_objects.py (``members()``), whose hand oracle ``expected`` (written from doctor's
text) this module reuses: the explicit filter ``in_class`` selects, by the class statements, the hooks directory (a file, FIFO or
dangling link with git_hooks false, and mode 000), every state of the file-read path keys (architecture, index, context) and of the
directory keys (reviews, specs, plans), the mode 000 state directories (decisions, findings, claims, plan_state, programs), the hook
entries beside a valid shim (git_hooks false), the workflow with ci false (dir, FIFO, links, non-UTF-8, mode 000) and U1 (the content
states of the context and of INDEX.md). Mode 000 is not built when the euid is 0 (``LOCKED``). Seed ``SEED``, order shuffled, the count
is printed and pinned."""
import errno
import os
import random
import shutil
import tempfile
from unittest import mock

from gates.lib import plugin
from gates.tools import doctor
from tests import test_init_existing_objects as old
from tests.test_init_doctor_b import LINE, PREFIX, SEED, STATE, Product, cell

LOCKED = old.LOCKED
# By hand: 100 members with no mode 000 state, plus 15 mode 000 members (6 keys, the hooks directory, 5 state directories, the workflow,
# the two hook entries ``unreadable-file``) when the euid is not 0.
COUNT = 100 + 15 * len(LOCKED)


def in_class(m):
    """G-F's filter, by hand from the class statements."""
    obj, layout, st = m
    if layout != "default":
        return False
    if obj == "hooks-off":
        return st in ("file", "fifo", "dangling") + LOCKED  # 58db (hooks directory), 4a2u (a)
    if obj in ("architecture", "index", "context", "reviews", "specs", "plans"):
        return True  # 58db (file-read keys), 4a2u (a) mode 000, U1 (the content states)
    if obj.startswith("ctl-"):
        return bool(LOCKED) and st in LOCKED and obj[4:] in old.LOCKED_KEYS  # 4a2u (a): the state directories
    if obj in old.HOOK_NAMES:
        return True  # 4a2u (b)
    if obj == "ci-off":
        return st in ("dir", "fifo", "dangling", "link-file-in", "link-file-out", "link-dir-in", "link-dir-out", "nonutf8") + LOCKED
    return False


def f_cells():
    return [m for m in old.members() if in_class(m)]


class TestF(Product):
    def test_generator(self):  # counted by hand: see ``COUNT``
        self.assertEqual(len(f_cells()), COUNT, len(f_cells()))

    def test_f58_members(self):  # F58: every member of the class statements, one verdict each, through plan and apply
        ms = f_cells()
        random.Random(SEED).shuffle(ms)
        print("G-F seed %d, %d members" % (SEED, len(ms)))
        for m in ms:
            self.check(m)


HANDOFF = STATE + "/plans/p1/handoff.md"
HANDOFF_TEXT = "---\nschema: handoff/1\nplan: p\nblock: 2a\n---\nbody\n"
DECISIONS = STATE + "/decisions"


class TestH(Product):
    """F-20261215-esme: the hardening rows H4 and H6 of the 2a1 table (c38-fr1c-2a1-brief.md, row H1-H7), through ``init plan`` and
    ``init apply`` (``doctor.existing`` in the plan). Both oracles are written by hand from doctor's own texts."""

    def clean(self, d):
        root = os.path.join(d, "r")
        shutil.copytree(self.template("default"), root, symlinks=True)
        self.put(root, HANDOFF, HANDOFF_TEXT)  # a valid record: the state is clean (doctor.indexes reads it)
        os.makedirs(os.path.join(root, *DECISIONS.split("/")), exist_ok=True)  # an empty real directory
        return root

    def test_h4_swap_between_plan_and_apply(self):
        """H4: "a parent link or swapped after the check (a swap between plan and apply is apply's doctor line, not plan's)". The
        plan of a clean state exits 0 and plans writes; then one judged object is swapped; ``apply`` exits 1 with that object's line
        (the plan phase of apply runs the same ``doctor.existing``) and writes nothing. The swapped objects: the handoff record a
        FIFO (doctor: "cannot be read as a UTF-8 regular file (not a regular file)", the literal of test_init_doctor_b's R1 cell), the
        record a link to a file outside the root holding the very bytes (a read through it would pass), the decisions directory a
        link to a directory outside the root."""
        def fifo(root, d):
            os.unlink(os.path.join(root, *HANDOFF.split("/")))
            os.mkfifo(os.path.join(root, *HANDOFF.split("/")))
            return [LINE % (HANDOFF, "handoff record", "cannot be read as a UTF-8 regular file (not a regular file)",
                            "doctor.indexes")]

        def link_out(root, d):
            outside = os.path.join(d, "outside.md")
            self.put(d, "outside.md", HANDOFF_TEXT)
            os.unlink(os.path.join(root, *HANDOFF.split("/")))
            os.symlink(outside, os.path.join(root, *HANDOFF.split("/")))
            # "(is a symlink)" is the text of doctor's race swap (tests/test_doctor_existing.py :852, an O_NOFOLLOW open); a link met
            # before the walk is read as a non-regular file, the FIFO's text: checked against doctor.check's own line below
            return [LINE % (HANDOFF, "handoff record", "cannot be read as a UTF-8 regular file (not a regular file)",
                            "doctor.indexes")]

        def dir_link(root, d):
            outside = os.path.join(d, "outside-dir")
            os.rename(os.path.join(root, *DECISIONS.split("/")), outside)
            os.symlink(outside, os.path.join(root, *DECISIONS.split("/")))
            return [DECISIONS + ": is a symlink"]

        for name, swap in (("fifo", fifo), ("link-file-out", link_out), ("dir-link-out", dir_link)):
            with self.subTest(swap=name), tempfile.TemporaryDirectory(dir=self.tmp) as d:
                d = os.path.realpath(d)
                root = self.clean(d)
                before = old.snapshot(d)
                code, out = self.init("plan", root, self.ans["off"])
                self.assertEqual((code, old.snapshot(d)), (0, before), out)  # clean: plan 0, and the plan writes nothing
                self.assertIn("mkdir .strict-delivery/state/claims/\n", out)  # the plan has writes to apply
                want = swap(root, d)
                swapped = old.snapshot(d)
                code, out = self.init("apply", root, self.ans["off"])
                self.assertEqual(code, 1, out)
                self.assertEqual(self.lines(out), want, out)
                self.assertEqual(old.snapshot(d), swapped, out)  # apply refused: nothing written
                if name != "dir-link-out":  # the record's reason is doctor's own: doctor.check prints it for the same state
                    with mock.patch.object(plugin, "framework_dir", return_value=self.fw):
                        theirs = {ln.id: ln.reason for ln in doctor.check(["--root", root]).lines if ln.status == "FAIL"}
                    self.assertEqual(theirs["doctor.indexes"], HANDOFF + ": cannot be read as a UTF-8 regular file (not a regular file)")

    def h6(self, name, shown):
        """A record file named ``name`` (bytes) in the configured decisions directory: plan and apply print one line for it, the same
        text, every character escaped (``shown``: the name as printed), and the same refusal is apply's doctor FAIL (``doctor.existing``
        patched to ``[]``: plan 0, and the apply exits 1 on doctor's own line)."""
        def build(t, d, root):
            folder = os.path.join(os.fsencode(root), os.fsencode(DECISIONS))
            os.makedirs(folder, exist_ok=True)
            try:
                with open(os.path.join(folder, name), "wb") as fh:
                    fh.write(b"x: 1\n")
            except OSError as e:
                if e.errno != errno.EILSEQ:
                    raise
                self.skipTest("EILSEQ: this file system refuses a file name that is not UTF-8 (macOS); Linux CI runs the cell")
        obj = DECISIONS + "/" + shown
        c = cell("H6", "h6-" + shown, build, "off", ("head", obj + " (decision record): "))
        self.check_cell(c)  # I1 and RO: plan 1 and apply the same text; the plan writes nothing; one line, starting with the object
        po = self.run_cell(c)["plan"][1]
        self.assertTrue(po.splitlines() and all(ln.startswith(PREFIX) for ln in po.splitlines()), repr(po))  # a raw newline would split one
        self.assertNotIn("\udcff", po)  # no raw surrogate: the text encodes
        po.encode("utf-8")
        off = self.run_cell(c, no_existing=True)  # the contradiction: the catch-all off, the plan accepts and apply's doctor FAILs
        self.assertEqual((off["plan"][0], off["apply"][0]), (0, 1), off)
        for fid in ("doctor.registers", "doctor.indexes"):  # the checks the plan line names (a decision record: R1's REGIDX)
            self.assertIn("FAIL " + fid + ": ", off["apply"][1], off)
        self.assertTrue(po.rstrip("\n").endswith("(doctor.registers, doctor.indexes)"), po)

    def test_h6_control_character_name(self):  # the same cell with a name every file system accepts: the local run of ``h6``
        self.h6(b"DEC-new\nline.yml", "DEC-new\\nline.yml")

    def test_h6_non_utf8_record_name(self):  # H6: a name of bytes that are not UTF-8 text; the file system decides whether it exists
        self.h6(b"DEC-\xff.yml", "DEC-\\udcff.yml")

