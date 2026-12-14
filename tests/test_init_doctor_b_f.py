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
import random

from tests import test_init_existing_objects as old
from tests.test_init_doctor_b import SEED, Product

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
