"""FR1-c child 2b-2c part 2, F-20261215-yevn (the rest of F-20261213-usck's class; stream-common :57, :79, :113): one line per object (F-20261211-y6iv)
for the plan steps that run after ``_plan_hooks``. A line that names an object a ``_plan_hooks`` line labels (``core.hooksPath is set (<value>)``, ``<hooks
directory>: exists and is not a directory``, ``githooks.<name>: foreign``) is a second line for that object, and the step that runs first in ``_build``
keeps its line (plan :8, c33: "There is one line per object: same-object lines merge, and a line is dropped when the object is already named"; the
decision of run 45, built by C127 for the steps before ``_doctor_planned``): the label stands, the later step's line is dropped. The steps: ``_context_overlap``
for ``paths.index`` and for ``paths.receipts``, ``_over_long`` (every ``paths.*`` key and the planned directories), and the migrate move lines
(``plan_moves``' ``move_conflicts``, the ``<target>: parent P is not a directory`` text first). The module reuses ``Cases`` and its producers from
tests/test_init_existing_objects.py (as tests/test_init_fifo_open.py does) and holds no test of that module's.

The class is generated (``product``): a hooksPath value kind x the later step's key x relation x spelling x disk state, the full product, and the explicit
filter ``reason`` (each reason with its count by hand below), then the singles. Every expected line is written by hand from the texts of ``_plan_hooks``
(the label), ``_context_overlap`` and ``_over_long`` (the later lines), ``_dir_plan`` (``exists and is not a directory``, ``is a symlink``) and docmove /
managed (``parent P is not a directory``), never read back from ``init``. The comparison is the one ``_doctor_existing`` makes of a labelled object (a label
names its own object only, F-20261213-uyxs): a later line is dropped when an object it names (``_named_objects``: its head, both paths of a pair head, and
the ``P`` of ``parent P is not a directory``) is the labelled object, equal under the ASCII map. A line of a different object below the labelled one stands
(``below`` cells); a line whose ``parent P`` is the labelled object is dropped (the migrate lines name ``P``, c33 :8).

Kinds (the hooksPath value ``V``, always spelled exactly): ``st-<key>`` the six state directories of ``STATE_KEYS`` (R1), ``pf`` ``CLAUDE.md`` a planned
file (R2), ``bpf`` ``CLAUDE.md/x`` below a planned file (R3), ``pd`` ``.claude`` a planned directory (R4), ``ol`` ``pp/`` and 256 bytes, a path with an
over-long component (R5; the ``pp/`` parent is absent on every kernel, so no ``lstat`` of the component fails with ``ENAMETOOLONG``: the plan reaches
``_plan_hooks`` on macOS and on Linux, test_init_over_long.py :129-148). Steps: the 14 keys of ``config.DEFAULTS["paths"]``: ``index`` and ``receipts`` for
the ``_context_overlap`` step (every kind), every key for ``_over_long`` (kind ``ol``). The key's value is ``V`` (equal) or ``V/x`` (below), spelled exactly or
upper-cased (folded). Disk states of ``V`` (the hardening row, :49): ``dir`` (a real directory, or absent for the planned kinds), ``fifo``, ``link`` (a link to a
directory inside the root), ``parent-link`` (the parent of ``V`` a link to a directory inside the root). Singles: ``mig`` (R6: a tracked superpowers spec,
``docs/strict-delivery/specs`` a regular file at hooksPath, migrate true), ``migx`` (a move target that exists, ``<target>: exists``, at hooksPath),
``hk-link`` (R7: the hooks directory a link to a directory, context ``.git/hooks/x``, index ``.git/hooks``), and the three not-members (N): ``nm-hook``
(``_hook_overlap``), ``nm-state`` (``_state_overlap`` for a hook file), ``nm-pair`` (``_doctor_layout``'s pair line beside a label).

Filter (``reason``, applied in this order; the counts by hand):
* K: ``_context_overlap`` for index and receipts and ``_over_long`` are the later steps; a short value has nothing for ``_over_long``, and the other keys of a short
  kind are steps that run before ``_plan_hooks`` or are usck's members (``_dir_plan``, ``_doctor_planned``, managed's context line), tests/test_init_existing_objects.py.
  9 short kinds x 12 other keys x 2 relations x 2 spellings x 4 disk states = 1728.
* D: a disk state other than a directory is built for a state directory kind, equal and exact (the kinds whose object ``_dir_plan`` names for every disk
  state, so one rule gives the line; a below or upper-cased key is another, absent object): of the 512 cells left, 3/4 have a disk state other than ``dir``
  (384), of which 6 kinds x 2 keys x 3 disk states = 36 are kept: 384 - 36 = 348 filtered.
* P: ``parent-link`` of ``st-playbooks``: its parent ``.strict-delivery`` holds ``config.yml``, so a link there is ``init.config``'s refusal, before any plan
  line: 2 cells (index, receipts).
The product is 10 kinds x 14 keys x 2 x 2 x 4 = 2240; kept 2240 - 1728 - 348 - 2 = 162; with the 10 singles (mig 4, migx 1, hk-link 2, nm 3) 172 members.
Rows: R1 the ``st-*`` cells, R2 ``pf``, R3 ``bpf``, R4 ``pd``, R5 ``ol``, R6 ``mig``, R7 ``hk-link``; H: directory = the ``dir`` cells of ``st-*``, symlink = the ``link``
cells and R7, FIFO = the ``fifo`` cells, a parent component a symlink = the ``parent-link`` cells; X and S: ``test_exit_unchanged_and_nothing_written`` (plan and apply exit
1 as before, the same output, the tree unchanged: no hook is written, ``hooks_refused`` still holds); N: ``test_not_members_unchanged``."""
import os
import shutil

from gates.lib import config
from tests import test_init_existing_objects as ex

PC = ex.PC
SPEC = "docs/strict-delivery/specs"
OL = "pp/" + "a" * 256
OL_COMPONENT = "a component holds more than 255 bytes; init refuses the path on every platform (NAME_MAX)"
SHORT = {"pf": "CLAUDE.md", "bpf": "CLAUDE.md/x", "pd": ".claude"}
VALUES = {**{"st-" + k: v for k, v in ex.STATE_KEYS.items()}, **SHORT, "ol": OL}  # the hooksPath value of each kind
KEYS = tuple(config.DEFAULTS["paths"])  # the 14 keys
STEP_KEYS = ("index", "receipts")  # the keys of ``_context_overlap``'s later step
RELS = ("equal", "below")
SPELLS = ("exact", "folded")
DISKS = ("dir", "fifo", "link", "parent-link")
COUNTS = {"product": 2240, "K": 1728, "D": 348, "P": 2, "kept": 162, "singles": 10, "members": 172}


def spelled(path, spell):
    return path.upper() if spell == "folded" else path


def reason(cell):
    """``None`` (a member) or the filter's reason letter of ``cell`` ``(kind, key, rel, spell, disk)``."""
    kind, key, rel, spell, disk = cell
    if kind != "ol" and key not in STEP_KEYS:
        return "K"
    if disk != "dir" and not (kind.startswith("st-") and rel == "equal" and spell == "exact"):
        return "D"
    if disk == "parent-link" and kind == "st-playbooks":
        return "P"
    return None


def product():
    return [(kind, key, rel, spell, disk) for kind in VALUES for key in KEYS for rel in RELS for spell in SPELLS for disk in DISKS]


def members():
    out = [("later-" + c[0], "default", "|".join(c[1:])) for c in product() if reason(c) is None]
    out += [("later-mig", "default", "-|%s|%s|dir" % (rel, sp)) for rel in RELS for sp in SPELLS]
    out += [("later-migx", "default", "-|equal|exact|dir")]
    out += [("later-hk-link", "default", "index|equal|%s|dir" % sp) for sp in SPELLS]
    out += [("later-nm-hook", "default", "-"), ("later-nm-state", "default", "-"), ("later-nm-pair", "default", "-")]
    return out


def label_line(value):
    """By hand, from ``_plan_hooks``: the label of ``core.hooksPath`` set to ``value``."""
    return "core.hooksPath is set (%s); unset it to install the hooks" % value


def want(m):
    """By hand: the conflict lines of member ``m``, after the fix."""
    obj, _layout, state = m
    kind = obj[len("later-"):]
    if kind == "nm-hook":  # ``_hook_overlap``: a planned hook file, index at it: managed's text, no label involved
        return [PC + ": two writes name the same path"]
    if kind == "nm-state":  # ``_state_overlap`` for a hook file: the state directory ``decisions`` at the planned hook
        return [PC + ": two writes name the same path"]
    if kind == "nm-pair":  # ``_doctor_layout``'s pair line beside the label line of the object it names (the foreign hook): both stand (H3)
        return [PC + ": exists and is not a directory",
                "%s (architecture) and %s (decisions): the same path under the ASCII case map; doctor refuses this layout (doctor.indexes)" % (PC, PC)]
    key, rel, spell, disk = state.split("|")
    if kind == "hk-link":  # the hooks directory a link: the label is dropped (managed's line names it first), index at it adds none
        return [".git/hooks/x: parent .git/hooks is not a directory"]
    if kind == "migx":  # ``<target>: exists`` names the labelled object (the target): dropped
        return [label_line(SPEC + "/a.md")]
    if kind == "mig":  # the move line ``<target>: parent P is not a directory`` names ``P``, the spec path: the labelled object when equal
        if rel == "equal":
            return [label_line(spelled(SPEC, spell))]
        return [label_line(spelled(SPEC + "/x", spell)), SPEC + "/a.md: parent " + SPEC + " is not a directory"]  # below: another object, its line stands
    v = VALUES[kind]
    w = spelled(v if rel == "equal" else v + "/x", spell)
    label = label_line(v)
    if kind.startswith("st-"):
        if disk == "fifo":  # ``_dir_plan`` names the object: it is the line, the label is left out
            return [v + ": exists and is not a directory"]
        if disk == "link":
            return [v + ": is a symlink"]
        if disk == "parent-link":  # ``_dir_plan`` names the parent (another object): both stand
            return [".strict-delivery/state: is a symlink", label]
        return [label] if rel == "equal" else [label, "%s: inside the state directory %s" % (w, v)]
    if kind == "pf":  # equal: ``two writes name the same path``; below: ``parent CLAUDE.md is not a directory``, which names the labelled object
        return [label]
    if kind == "bpf":  # equal: ``<w>: parent CLAUDE.md ...`` names ``w`` (the labelled object); below: ``w`` is another object
        return [label] if rel == "equal" else [label, "%s: parent CLAUDE.md is not a directory" % w]
    if kind == "pd":  # equal: ``two writes name the same path``; below ``.claude``: no line
        return [label]
    return [label] if rel == "equal" else [label, "%s (paths.%s): %s" % (w, key, OL_COMPONENT)]  # ol


class TestLabelLater(ex.Cases):
    def setUp(self):
        super().setUp()
        self.ans_mighook = self.put_answers("mighook", True, migrate=True)

    def build(self, d, m):
        """``(root, answers)`` of member ``m`` in the fresh directory ``d``."""
        obj, layout, state = m
        if obj == "later-nm-pair":  # the existing member ``skey-pair``: the foreign hook is the object of ``decisions`` and ``architecture``
            return super().build(d, ("skey-pair", "default", "-"))
        root = os.path.join(d, "r")
        kind = obj[len("later-"):]
        key, rel, spell, disk = state.split("|") if state != "-" else ("-", "equal", "exact", "dir")
        if kind in ("mig", "migx"):
            shutil.copytree(self.migrate_template(), root, symlinks=True)
            if kind == "mig":  # the target's parent is a regular file; hooksPath is it (equal) or below it
                os.makedirs(os.path.join(root, "docs", "strict-delivery"))
                self.write(os.path.join(root, *SPEC.split("/")), "x\n")
                ex.git(root, "config", "core.hooksPath", spelled(SPEC if rel == "equal" else SPEC + "/x", spell))
            else:  # the target exists: ``<target>: exists``; hooksPath is the target
                os.makedirs(os.path.join(root, *SPEC.split("/")))
                self.write(os.path.join(root, *(SPEC + "/a.md").split("/")), "x\n")
                ex.git(root, "config", "core.hooksPath", SPEC + "/a.md")
            return root, self.ans_mighook
        custom = {"hk-link": {"context": ".git/hooks/x", "index": spelled(".git/hooks", spell)},
                  "nm-hook": {"index": PC}, "nm-state": {"decisions": PC}}.get(kind) or {key: spelled(VALUES[kind] if rel == "equal" else VALUES[kind] + "/x", spell)}
        shutil.copytree(self.template("default", custom), root, symlinks=True)
        os.makedirs(os.path.join(root, ".git", "hooks"), exist_ok=True)
        if kind == "hk-link":
            self.shape(d, root, os.path.join(root, ".git", "hooks"), "link-dir-in", "x\n")
        elif kind in VALUES:
            value = VALUES[kind]
            ex.git(root, "config", "core.hooksPath", value)
            path = os.path.join(root, *value.split("/"))
            if kind.startswith("st-"):
                if disk == "parent-link":
                    self.shape(d, root, os.path.dirname(path), "link-dir-in", "x\n")
                elif disk == "dir":
                    os.makedirs(path, exist_ok=True)
                else:
                    self.shape(d, root, path, "fifo" if disk == "fifo" else "link-dir-in", "x\n")
        return root, self.ans_on

    def lines(self, m):
        rec = self.run_member(m)
        (pc, po), (ac, ao) = rec["plan"], rec["apply"]
        with self.subTest(member=m):
            self.assertEqual((pc, ac), (1, 1), (po, ao))
            self.assertEqual(self.conflicts(po), want(m), po)

    def group(self, pred):
        ms = [m for m in members() if pred(m)]
        for m in ms:
            self.lines(m)
        return len(ms)

    def test_generator_counts(self):  # the product and its filter, counted by hand (the arithmetic is in the module comment)
        cells = product()
        self.assertEqual((len(cells), len(set(cells)), len(KEYS), len(VALUES)), (COUNTS["product"], COUNTS["product"], 14, 10))
        self.assertEqual(sorted(KEYS), ["architecture", "claims", "context", "decisions", "findings", "index", "plan_state", "plans",
                                        "playbooks", "programs", "receipts", "reviews", "specs", "state"])  # by hand: the 14 keys
        got = {"K": 0, "D": 0, "P": 0, "kept": 0}
        for c in cells:
            got[reason(c) or "kept"] += 1
        self.assertEqual(got, {k: COUNTS[k] for k in got})
        ms = members()
        self.assertEqual((len(ms), len(set(ms))), (COUNTS["members"], COUNTS["members"]))
        self.assertEqual(COUNTS["members"], COUNTS["kept"] + COUNTS["singles"])

    def test_later_step_label_one_line(self):  # R1-R7, H: one line per object; the later step's line for a labelled object is dropped, a below object keeps its own
        self.assertEqual(self.group(lambda m: not m[0].startswith("later-nm-")), COUNTS["members"] - 3)

    def test_not_members_unchanged(self):  # N: ``_hook_overlap``, ``_state_overlap`` for a hook file and ``_doctor_layout``'s pair line keep their lines
        self.assertEqual(self.group(lambda m: m[0].startswith("later-nm-")), 3)

    def test_exit_unchanged_and_nothing_written(self):  # X, S: every member exits 1 on plan and apply (the label stands), the same output, nothing written
        for m in members():
            rec = self.run_member(m)
            with self.subTest(member=m):
                self.assertEqual((rec["plan"][0], rec["apply"][0]), (1, 1), (rec["plan"][1], rec["apply"][1]))
                self.assertEqual(rec["apply"], rec["plan"])
                self.assertTrue(rec["plan_same"] and rec["apply_same"], m)
