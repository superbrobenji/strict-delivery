"""Amendment P (owner rule 2026-11-26 21:10): the generated path matrix of Task 4d.3, path role x file state x moment, through
``doctor.main(["--root", R])`` on a copy of one template repository per cell. 21 slots (``SLOTS``), the states S1-S9 (and
the name states N1, N2 of the variable paths), the moments C (the state is set before the run) and W (the state is swapped
in between the check of the object and its open, by wrappers of ``os.open`` and ``open``): 386 cells enumerated, none
sampled; 76 cells not reached, listed and not run. ``SEED`` orders the execution and names the sentinel bytes. Every path
lies in the test's own mkdtemp sandbox (``self.tmp``): the repository copy, the framework copy and the ``outside``
directory with its sentinel are made inside it for each cell. The expected verdicts are written by hand below
(``expected_c``, ``expected_w``) from the rows of the domain table quoted at each branch; nothing is read from doctor to
build them. A cell that today's behaviour does not meet is listed in ``OPEN_CELLS`` (owner Q-CFG20-1 (a)) with its observed
outcome and the reason, and asserted to differ from its hand-written verdict (a fix makes ``test_pm_matrix_open_cells``
fail, so the entry goes with the fix); the cells that fail are exactly those."""
import contextlib
import errno
import hashlib
import io
import os
import random
import shutil
import signal
import socket
import stat
import sys
import tempfile
import unittest
from unittest import mock

from gates.lib import gitinfo, plugin
from gates.tools import doctor, githooks
from tests import helpers
from tests.doctor_base import DEPTH, PV, SETTINGS, UNSET, WF
from tests.helpers import commit_all, git, make_repo, minimal_config
from tests.test_host import FakeGh

SEED = 20261126
STATES = ["S%d" % i for i in range(1, 10)]
NAMES = ("N1", "N2")
DEC = ".strict-delivery/state/decisions/DEC-20261031-k3f9.yml"
ARCH = "docs/strict-delivery/architecture.md"
CONFIG = ".strict-delivery/config.yml"
IDX = "idxcopy"
PLUGIN = ".claude-plugin/plugin.json"
CONC = "CLAUDE_CODE_MAX_CONCURRENT_SUBAGENTS"
OPEN_IO = io.open  # bound at import: ``builtins.open`` is patched while a cell runs


class Slot:
    """``kind``: ``file`` or ``dir`` (its baseline state is S2 / S3); ``tree``: ``repo`` or ``fw`` (the framework copy);
    ``variable``: the path value can be a name state (N1, N2)."""

    def __init__(self, ident, path, kind, tree="repo", variable=False):
        self.ident, self.path, self.kind, self.tree, self.variable = ident, path, kind, tree, variable
        self.baseline = "S2" if kind == "file" else "S3"


SLOTS = [
    Slot("F1", "CLAUDE.md", "file"), Slot("F2", ".gitignore", "file"), Slot("F3", SETTINGS, "file"),
    Slot("F4", WF, "file"), Slot("F5", ".git/hooks/pre-commit", "file"), Slot("F6", ".git/hooks/pre-push", "file"),
    Slot("F7", CONFIG, "file"), Slot("F8", PLUGIN, "file", tree="fw"), Slot("F9", DEC, "file", variable=True),
    Slot("F10", ARCH, "file", variable=True), Slot("F11", IDX, "file", variable=True),
    Slot("P1", ".claude", "dir"), Slot("P2", ".github", "dir"), Slot("P3", ".github/workflows", "dir"),
    Slot("P4", ".git/hooks", "dir", variable=True), Slot("P5", ".strict-delivery", "dir"),
    Slot("P6", ".strict-delivery/state", "dir"), Slot("P7", ".strict-delivery/state/decisions", "dir"),
    Slot("P8", "docs", "dir"), Slot("P9", "docs/strict-delivery", "dir"), Slot("P10", ".claude-plugin", "dir", tree="fw"),
]
BY_ID = {s.ident: s for s in SLOTS}
COUNT = 386
NOT_REACHED = 76
PER_SLOT = {"F1": 18, "F2": 18, "F3": 18, "F4": 18, "F5": 18, "F6": 18, "F7": 18, "F8": 18, "F9": 20, "F10": 20,
            "F11": 20, "P1": 18, "P2": 18, "P3": 18, "P4": 20, "P5": 18, "P6": 18, "P7": 18, "P8": 18, "P9": 18,
            "P10": 18}
WALKED = ("F1", "F2", "F3", "F4", "F7", "F9", "F10", "P1", "P2", "P3", "P5", "P6", "P7", "P8", "P9")  # read by doctor's own walk
RECORDED = ("F5", "F6", "P4", "F8", "P10", "F11")  # W: OQ-D2, OQ-D3 (a): no text names this window
BY_DESIGN_OUTSIDE = ("F7", "F8", "P10")  # a symlink is followed and loads: FS7 (S3), FS6 (OQ-D1 (a)); C moment


class Cell:
    def __init__(self, slot, state, moment):
        self.slot, self.state, self.moment = slot, state, moment
        self.ident = "%s.%s.%s" % (slot.ident, state, moment)


def all_cells():
    out = []
    for slot in SLOTS:
        for state in STATES + (list(NAMES) if slot.variable else []):
            out.append(Cell(slot, state, "C"))
        for state in STATES:
            out.append(Cell(slot, state, "W"))
    return out


def not_reached():
    """Cells no code can reach: the name states of a fixed name (at C), and of every slot at W (a name is not swapped)."""
    out = []
    for slot in SLOTS:
        for state in NAMES:
            if not slot.variable:
                out.append("%s.%s.C" % (slot.ident, state))
            out.append("%s.%s.W" % (slot.ident, state))
    return out


def klass(cell):
    """The verdict class of a cell: the test that asserts it."""
    s, state, moment = cell.slot, cell.state, cell.moment
    if state in NAMES:
        return "names"
    if state == s.baseline:
        return "controls"
    if moment == "W":
        return "windows_recorded" if s.ident in RECORDED else "swap_after_lstat"
    if s.ident == "F11":
        return "git_index_file"
    if s.ident == "P4":
        return "hooks_dir"
    if s.kind == "dir":
        return "parent_states"
    return "absent" if state == "S1" else "file_states"


CLASS_COUNT = {"controls": 42, "absent": 10, "file_states": 70, "git_index_file": 8, "parent_states": 72,
               "hooks_dir": 8, "names": 8, "swap_after_lstat": 120, "windows_recorded": 48}


def tree(root, skip_git=True, lstat=os.lstat):
    """Every entry below ``root``: (relative path, mode, bytes or link target or None), sorted. ``lstat`` and ``io.open``
    are bound at definition time, so the patched ``os.lstat`` and ``open`` of a running cell never change a snapshot."""
    out = []
    for d, dirs, files in os.walk(root):
        if skip_git and d == root and ".git" in dirs:
            dirs.remove(".git")
        dirs.sort()
        for n in sorted(dirs + files):
            p = os.path.join(d, n)
            st = lstat(p)
            if stat.S_ISLNK(st.st_mode):
                out.append((os.path.relpath(p, root), "link", os.readlink(p)))
            elif stat.S_ISREG(st.st_mode):
                with OPEN_IO(p, "rb") as fh:
                    out.append((os.path.relpath(p, root), st.st_mode, fh.read()))
            else:
                out.append((os.path.relpath(p, root), st.st_mode, None))
    return out


# ---------------------------------------------------------------------------------------------- the hand-written oracle
def split(line):
    """``(status, id, reason)`` of an output line ``PASS id[: reason]`` / ``FAIL id: reason``."""
    status, rest = line.split(" ", 1)
    id_, _, reason = rest.partition(": ")
    return status, id_, reason


def put_line(lines, id_, new):
    """``lines`` with the line of ``id_`` replaced by ``new`` (``None`` removes it); ``new`` may be ``("prefix", text)``."""
    out = []
    for l in lines:
        if type(l) is str and split(l)[1] == id_:
            if new is not None:
                out.append(new)
        else:
            out.append(l)
    return out


def lines_match(lines, want):
    """True when ``lines`` equals ``want``; an item of ``want`` that is ``("prefix", text)`` matches a line starting so."""
    if len(lines) != len(want):
        return False
    def one(l, w):
        if type(w) is str:
            return l == w
        if w[0] == "prefix":
            return l.startswith(w[1])
        return l in [w[1] + r for r in w[2]]  # ("oneof", prefix, [reasons])
    return all(one(l, w) for l, w in zip(lines, want))


FILE_REASON = {"S3": "is not a regular file", "S4": "is a symlink", "S5": "is a symlink", "S6": "is a symlink",
               "S7": "is not a regular file", "S8": "is not a regular file", "S9": "is not a regular file"}
DEPTH_UNSET = "PASS doctor.subagents: %s=%s; %s=%s" % (DEPTH, UNSET, CONC, UNSET)


def parent_reason(state, shown):
    """FS rows S10, H4 (``_read_bytes`` :86-92): the reason a parent in ``state`` is refused; ``None``: absent."""
    if state == "S1":
        return None
    return "parent %s is a symlink" % shown if state in ("S4", "S5", "S6") else "parent %s is not a directory" % shown


def install_ci(out, ci):
    """The CI lines of ``out`` for ``ci``: ``absent`` or a refusal text of the workflow path; the hooks stay installed."""
    if ci == "absent":
        out = put_line(out, "doctor.extras", "PASS doctor.extras: git hooks: installed; CI: not installed")
    else:
        out = put_line(out, "doctor.extras", "FAIL doctor.extras: %s: %s" % (WF, ci))
    return put_line(out, "doctor.ci", None)


def failed_version(out, why):
    out = put_line(out, "doctor.version", "FAIL doctor.version: %s: %s" % (PLUGIN, why))
    for id_ in ("ci", "claude-block", "gitignore-block"):
        out = put_line(out, "doctor." + id_, "FAIL doctor.%s: not checked: doctor.version failed" % id_)
    return out


def indexes_failed(out, text):
    """Lines of a repository whose index read is refused: ``indexes`` fails and ``generated-tracked`` is not checked (IX3)."""
    out = put_line(out, "doctor.indexes", ("prefix", "FAIL doctor.indexes: " + text))
    return put_line(out, "doctor.generated-tracked", "FAIL doctor.generated-tracked: not checked: doctor.indexes failed")


def expected_c(cell, base):
    """The lines of a cell at moment C; ``base`` is the control run. ``None``: the cell has its own assertion (names)."""
    s, st, sid = cell.slot, cell.state, cell.slot.ident
    out = list(base)
    if sid == "F1":  # FS2, CB2, CB13; 2ibm (P:4115, P:4786): `claude-block` is a produced kind, so `registers` lists the id too
        out = put_line(out, "doctor.claude-block", "FAIL doctor.claude-block: missing" if st == "S1" else
                       "FAIL doctor.claude-block: CLAUDE.md: " + FILE_REASON[st])
        return out if st == "S1" else put_line(out, "doctor.registers", "FAIL doctor.registers: schema.claude-block.CLAUDE.md")
    if sid == "F2":  # FS3, GI2, GI9; 2ibm: `gitignore-block` is a produced kind, so `registers` lists the id too
        out = put_line(out, "doctor.gitignore-block", "FAIL doctor.gitignore-block: missing" if st == "S1" else
                       "FAIL doctor.gitignore-block: .gitignore: " + FILE_REASON[st])
        return out if st == "S1" else put_line(out, "doctor.registers", "FAIL doctor.registers: schema.gitignore-block..gitignore")
    if sid == "F3":  # FS1 (S1: PASS unset, SA1), SA16
        return put_line(out, "doctor.subagents", DEPTH_UNSET if st == "S1" else
                        "FAIL doctor.subagents: %s: %s" % (SETTINGS, FILE_REASON[st]))
    if sid == "F4":  # FS4 (S1: not installed), EX12, EX19, EX20
        return install_ci(out, "absent" if st == "S1" else FILE_REASON[st])
    if sid in ("F5", "F6"):  # FS5, EX9, GH16: missing / foreign for that hook; the other hook keeps `installed`
        name = "pre-commit" if sid == "F5" else "pre-push"
        return put_line(out, "doctor.githooks." + name, "FAIL doctor.githooks.%s: %s" % (
            name, "missing" if st == "S1" else "foreign"))
    if sid == "F7":  # the P1 file-slot row: a symlink is refused with `is a symlink`; the other states: the texts of FS7
        # F7.S4.C and F7.S5.C: doctor reads the file through its descriptor walk (task 4d.4): a symlink is refused, nothing read
        why = {"S1": "missing; run /strict-delivery:init", "S6": "cannot read file (No such file or directory)",
               "S4": "is a symlink", "S5": "is a symlink"}.get(st, "cannot read file (not a regular file)")
        return ["PASS doctor.python", "FAIL doctor.input: %s: %s" % (CONFIG, why)]
    if sid == "F8":  # FS6 (existing E5, plugin.py:64-95): a symlink is followed and loads (OQ-D1 (a))
        if st in ("S4", "S5"):
            return out
        return failed_version(out, "cannot be read (FileNotFoundError)" if st in ("S1", "S6") else "is not a regular file")
    if sid == "F9":  # FS8, RG5, IX3: a record that is not a regular file is a schema id and an index refusal
        if st == "S1":
            return out
        out = put_line(out, "doctor.registers", "FAIL doctor.registers: schema.decision.%s" % DEC)
        return indexes_failed(out, DEC + ": not a regular file named <id>.yml")
    if sid == "F10":  # FS8, IX3: only the index read touches it
        return out if st == "S1" else indexes_failed(out, ARCH + ": cannot be read as a UTF-8 regular file (not a regular file)")
    if sid == "F11":  # GT13 (Q-RC13-2 (a)): a nonexistent file is `cannot be checked`; S1 follows GT13 (see above OPEN_CELLS)
        return out if st == "S2" else put_line(
            out, "doctor.generated-tracked",
            "FAIL doctor.generated-tracked: cannot be checked: GIT_INDEX_FILE %s is not a regular file" % IDX)
    if sid == "P1":  # H4, SA16
        why = parent_reason(st, ".claude")
        return put_line(out, "doctor.subagents", DEPTH_UNSET if why is None else
                        "FAIL doctor.subagents: %s: %s" % (SETTINGS, why))
    if sid in ("P2", "P3"):  # H4, EX20
        why = parent_reason(st, ".github" if sid == "P2" else ".github/workflows")
        return install_ci(out, "absent" if why is None else why)
    if sid == "P4":  # Note H-2, Q-RC14-2 (b): inside the repository and unsafe: foreign per hook; absent: not installed
        out = put_line(out, "doctor.extras", "PASS doctor.extras: git hooks: not installed; CI: installed")
        if st == "S1":
            out = put_line(out, "doctor.githooks.pre-commit", None)
            return put_line(out, "doctor.githooks.pre-push", None)
        out = put_line(out, "doctor.githooks.pre-commit", "FAIL doctor.githooks.pre-commit: foreign")
        return put_line(out, "doctor.githooks.pre-push", "FAIL doctor.githooks.pre-push: foreign")
    if sid == "P5":  # H4, FS7 S10: `_parents` before config.load_read (doctor's read, through its reader); an absent parent is config.load_read's own `missing`
        why = parent_reason(st, ".strict-delivery")
        return ["PASS doctor.python", "FAIL doctor.input: %s: %s" % (
            CONFIG, "missing; run /strict-delivery:init" if why is None else why)]
    if sid in ("P6", "P7"):  # FS8 / H4: a register directory that is a file or a link is refused by the render
        if st == "S1":
            return out
        word = "is a symlink" if st in ("S4", "S5", "S6") else "is not a directory"
        out = put_line(out, "doctor.registers", ("prefix", "FAIL doctor.registers: schema."))
        return indexes_failed(out, "%s: %s" % (s.path, word))
    if sid in ("P8", "P9"):  # FS8 (architecture.md below a parent that is not a real directory)
        if st == "S1":
            return out
        out = put_line(out, "doctor.registers", ("prefix", "FAIL doctor.registers: schema."))
        return indexes_failed(out, ARCH + ": cannot be read as a UTF-8 regular file (a parent is not a real directory)")
    if sid == "P10":  # FS6: a symlinked directory is followed and loads
        if st in ("S4", "S5"):
            return out
        return failed_version(out, "cannot be read (FileNotFoundError)" if st in ("S1", "S6") else
                              "cannot be read (NotADirectoryError)")
    raise AssertionError(cell.ident)


def swap_reason(cell):
    """The reason ``_read_bytes`` gives when the slot is swapped to the state after its ``lstat`` (code :72-92, docstring
    :56-62: the open is by name with ``O_NOFOLLOW`` from the descriptor of the previous component, then ``fstat``)."""
    state, slot = cell.state, cell.slot
    if slot.kind == "file":
        return {"S1": "cannot be read (%s)" % os.strerror(errno.ENOENT), "S4": "is a symlink", "S5": "is a symlink",
                "S6": "is a symlink"}.get(state, "is not a regular file")
    if state == "S1":
        return "cannot be read (%s)" % os.strerror(errno.ENOENT)
    return "parent %s is a symlink" % slot.path if state in ("S4", "S5", "S6") else "parent %s is not a directory" % slot.path


def expected_w(cell, base):
    """The lines of a W cell of a slot read by doctor's own descriptor walk; ``None``: the invariants only."""
    sid = cell.slot.ident
    if sid == "F6" and cell.state in ("S3", "S4", "S5", "S6", "S7"):  # FS5 (S2-S7 `foreign`), F-20261129-p7tw: the pre-push hook
        # swapped to a directory, a symlink (to a file inside or outside, or dangling) or a FIFO after the check is refused by
        # the descriptor walk (never followed, never blocks) and judged `foreign`; the other hook and `extras` keep their lines
        return put_line(list(base), "doctor.githooks.pre-push", "FAIL doctor.githooks.pre-push: foreign")
    if sid not in WALKED:
        return None
    why = [swap_reason(cell)]
    if cell.state == "S8" and cell.slot.kind == "file":  # a socket opened non-blocking: the errno is the system's own
        why = ["cannot be read (%s)" % os.strerror(e) for e in (errno.ENXIO, errno.EOPNOTSUPP)]
    out = list(base)
    if sid == "F7":  # FS7, F-20261129-6rqy: the descriptor walk refuses on the input line; doctor stops there
        return ["PASS doctor.python", ("oneof", "FAIL doctor.input: %s: " % CONFIG, why)]
    if sid == "P5":  # H4, F-20261129-6rqy: the config read is the first walk to open `.strict-delivery`; doctor stops there
        return ["PASS doctor.python", "FAIL doctor.input: %s: %s" % (CONFIG, swap_reason(cell))]
    if sid == "F9":  # FS8, RG5, IX3, F-20261129-6rqy: the register read (the first to open the record) is refused by the
        # walk: `registers` names the record; the index then lstats a record that is not regular (a symlink, a directory, a
        # FIFO...) and refuses it as at moment C; swapped to absent, the index lists no record at all
        out = put_line(out, "doctor.registers", "FAIL doctor.registers: schema.decision.%s" % DEC)
        return out if cell.state == "S1" else indexes_failed(out, DEC + ": not a regular file named <id>.yml")
    if sid in ("F10", "P8", "P9"):  # FS8, IX3, F-20261129-6rqy: the registers were read before the swap and pass; the index
        # read of the architecture file (the one read of it, by the descriptor walk) is refused with the walk's own reason
        # (never read outside, never blocked) and `indexes` fails with it; `generated-tracked` is then not checked
        out = put_line(out, "doctor.indexes", ("oneof", "FAIL doctor.indexes: %s: cannot be read as a UTF-8 regular file (" % ARCH,
                                               ["%s)" % w for w in why]))
        return put_line(out, "doctor.generated-tracked", "FAIL doctor.generated-tracked: not checked: doctor.indexes failed")
    if sid in ("P6", "P7"):  # FS8 / H4: the register read walks through the swapped parent and is refused there (never
        # followed); the render's lstat chain then refuses the parent as at moment C; swapped to absent: no records
        out = put_line(out, "doctor.registers", ("prefix", "FAIL doctor.registers: schema.decision.%s" % DEC))
        if cell.state == "S1":
            return out
        word = "is a symlink" if cell.state in ("S4", "S5", "S6") else "is not a directory"
        return indexes_failed(out, "%s: %s" % (cell.slot.path, word))
    if sid == "F1":  # 2ibm: `registers` lists `schema.claude-block.CLAUDE.md` as at moment C (S1: swapped to absent, no record)
        out = put_line(out, "doctor.claude-block", ("oneof", "FAIL doctor.claude-block: CLAUDE.md: ", why))
        return out if cell.state == "S1" else put_line(out, "doctor.registers", "FAIL doctor.registers: schema.claude-block.CLAUDE.md")
    if sid == "F2":  # 2ibm: the same for `schema.gitignore-block..gitignore`
        out = put_line(out, "doctor.gitignore-block", ("oneof", "FAIL doctor.gitignore-block: .gitignore: ", why))
        return out if cell.state == "S1" else put_line(out, "doctor.registers", "FAIL doctor.registers: schema.gitignore-block..gitignore")
    if sid in ("F3", "P1"):
        return put_line(out, "doctor.subagents", ("oneof", "FAIL doctor.subagents: %s: " % SETTINGS, why))
    return put_line(install_ci(out, "x"), "doctor.extras", ("oneof", "FAIL doctor.extras: %s: " % WF, why))


# F11.S1.C (a nonexistent GIT_INDEX_FILE) follows GT13 ("a nonexistent file: ... the line is `cannot be checked`", controller
# decision under the owner's delegation): the P4 row's "S1 and S2: git's own outcome (GT13)" cites GT13 for S1, and the pinned
# `cannot be checked: GIT_INDEX_FILE <idx> is not a regular file` meets it. It is not an open cell.
#
# OPEN_CELLS (owner Q-CFG20-1 (a), 2026-11-28, binding): cells whose hand-written verdict (the table row) is not met by
# today's behaviour, pinned at that behaviour, each with its observed outcome ``(exit code, ids of the FAIL lines, whether an
# open reached the outside tree)`` and the reason. The findings of the class are minted by the controller. A fix of the
# class makes ``test_pm_matrix_open_cells`` fail, so the entry goes with the fix.
OPEN_CELLS = {}  # F10.S5.W, P8.S5.W and P9.S5.W (architecture.md by path) went with the fix of Task 4d.4 part A3


def observed(res):
    """``(exit code, ids of the FAIL lines, an open reached the outside tree)``: the compact form of an open cell's outcome."""
    return (res["code"], tuple(l[len("FAIL "):].split(":")[0] for l in normalised(res) if l.startswith("FAIL ")),
            bool(res["opened_outside"]))


# ------------------------------------------------------------------------------------------------ the cell runner
_RESULTS = {}


def builtins_open():
    import builtins
    return builtins.open


class EnvWithSurrogate:
    """A context manager: ``os.environ`` is a dict copy whose ``get`` of one name returns ``value`` (a str no environment
    can hold) while the environment handed to child processes does not hold the name."""

    def __init__(self, name, value):
        self.name, self.value = name, value

    def __enter__(self):
        outer = self

        class Env(dict):
            def get(self, key, default=None):
                return outer.value if key == outer.name else dict.get(self, key, default)
        self.patch = mock.patch.object(os, "environ", Env(os.environ))
        self.patch.start()

    def __exit__(self, *exc):
        self.patch.stop()


class MatrixCase(helpers.GitIsolatedTestCase):
    def setUp(self):
        super().setUp()
        self.fw = os.path.join(self.tmp, "fw")
        self.make_fw(self.fw)
        p = mock.patch.object(plugin, "framework_dir", return_value=self.fw)
        p.start()
        self.addCleanup(p.stop)
        self.gh = FakeGh(self, {})  # nothing can reach a real gh
        self.rng_bytes = bytes(random.Random(SEED).randrange(256) for _ in range(16))
        self.make_template()

    def make_fw(self, d):
        """The framework directory: a copy under ``self.tmp`` (F8 and P10 never touch the real plugin)."""
        import json
        os.makedirs(os.path.join(d, ".claude-plugin"))
        os.makedirs(os.path.join(d, "gates"))
        root = os.path.dirname(os.path.dirname(os.path.abspath(helpers.__file__)))
        shutil.copytree(os.path.join(root, "profiles"), os.path.join(d, "profiles"))
        with open(os.path.join(d, PLUGIN), "w", encoding="utf-8") as fh:
            json.dump({"name": "x", "version": PV, "repository": "https://github.com/o/n"}, fh)

    def put(self, root, rel, text):
        p = os.path.join(root, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8", newline="") as fh:
            fh.write(text)

    def make_template(self):
        """One initialised repository with every doctor line green: config, context, both managed blocks, a settings file,
        the managed CI workflow, both hook shims, one valid decision record, an architecture file, a copy of the index."""
        from gates.lib import config, templates
        from tests.helpers import write_record
        from tests.test_index import dec
        t = os.path.join(self.tmp, "template")
        os.mkdir(t)
        make_repo(t, dict(minimal_config(), framework_version=PV))
        cfg = config.load(t)
        self.put(t, "CLAUDE.md", "<!-- strict-delivery:begin schema=claude-block/1 version=%s -->\n" % PV
                 + templates.claude_block_body(cfg) + "<!-- strict-delivery:end -->\n")
        self.put(t, ".gitignore", "# strict-delivery:begin schema=gitignore-block/1 version=%s\n" % PV
                 + templates.gitignore_block_body(cfg) + "# strict-delivery:end\n")
        self.put(t, SETTINGS, '{"env": {"%s": "2"}}' % DEPTH)
        self.put(t, WF, templates.ci_workflow(cfg, "v" + PV, "o/n"))
        self.put(t, ARCH, "# Architecture\n")
        commit_all(t, "template")
        sha = git(t, "rev-parse", "--short=7", "HEAD")
        write_record(t, DEC, dec("DEC-20261031-k3f9", asked_at=sha, answered_at={"at": sha, "by": "who@example.invalid"}))
        commit_all(t, "record")
        shutil.copy(os.path.join(t, ".git", "index"), os.path.join(t, IDX))
        self.assertEqual(githooks.install(t, githooks.framework_dir()), [])  # last: a commit would run the shims
        self.template = os.path.realpath(t)

    # ---------------------------------------------------------------------------------------- state setting
    def set_state(self, cell, ctx, state):
        """Put the slot of ``cell`` into ``state`` (P2) below the repository or framework copy; every object that is replaced
        is moved aside inside the cell's own directory, S4 and S5 move the real object to the inside / outside directory."""
        slot = cell.slot
        p = os.path.join(ctx.fw if slot.tree == "fw" else ctx.root, slot.path)
        if state == "S9":
            ctx.chr = p
            return
        if state == slot.baseline:
            return
        if state in ("S4", "S5"):
            dest = os.path.join(ctx.inside if state == "S4" else ctx.outside, slot.ident)
            os.rename(p, dest)
            os.symlink(dest, p)
            return
        os.rename(p, os.path.join(ctx.aside, slot.ident))  # S1, S2, S3, S6, S7, S8: the slot is replaced
        if state == "S2":
            with OPEN_IO(p, "w", encoding="utf-8") as fh:
                fh.write("not a directory\n")
        elif state == "S3":
            os.mkdir(p)
        elif state == "S6":
            os.symlink("no-such-name-" + slot.ident, p)
        elif state == "S7":
            os.mkfifo(p)
        elif state == "S8":
            here = os.getcwd()
            os.chdir(os.path.dirname(p))
            try:
                sock = socket.socket(socket.AF_UNIX)
                self.addCleanup(sock.close)
                sock.bind(os.path.basename(p))
            finally:
                os.chdir(here)

    def build(self):
        class Ctx:
            pass
        ctx = Ctx()
        ctx.base = os.path.realpath(tempfile.mkdtemp(dir=self.tmp))
        ctx.root = os.path.join(ctx.base, "repo")
        shutil.copytree(self.template, ctx.root, symlinks=True)
        ctx.fw = os.path.join(ctx.base, "fw")
        shutil.copytree(self.fw, ctx.fw, symlinks=True)
        ctx.outside = os.path.join(ctx.base, "outside")
        ctx.inside = os.path.join(ctx.root, "zz-inside")
        ctx.aside = os.path.join(ctx.base, "aside")
        for d in (ctx.outside, ctx.inside, ctx.aside):
            os.mkdir(d)
        with open(os.path.join(ctx.outside, "sentinel"), "wb") as fh:
            fh.write(self.rng_bytes)
        ctx.chr = None
        return ctx

    def run_cell(self, cell):
        ctx = self.build()
        slot, state, moment = cell.slot, cell.state, cell.moment
        stacks = []
        env = {}
        if slot.ident == "F11":
            env["GIT_INDEX_FILE"] = IDX
        if state in NAMES:
            stacks = self.name_state(cell, ctx, env)
        armed = [1] if moment == "W" else []
        if moment == "C":
            self.set_state(cell, ctx, state)
        seconds = 4 if (slot.ident, state, moment) == ("F11", "S7", "W") else 10
        return self.execute(ctx, cell, armed, env, stacks, seconds)

    def execute(self, ctx, cell, armed, env, stacks, seconds=10):
        """Run doctor on ``ctx.root`` with the wrappers and the observations; the dict of what happened."""
        slot, state = cell.slot, cell.state
        res = {"exc": None, "hang": False, "swapped": False, "opened_outside": [], "code": None}
        real_open, real_lstat, real_stat, real_bopen = os.open, os.lstat, os.stat, builtins_open()
        top = ctx.fw if slot.tree == "fw" else ctx.root
        slot_abs = os.path.join(top, slot.path)
        last = os.path.basename(slot.path)
        pst = real_stat(os.path.dirname(slot_abs)) if os.path.isdir(os.path.dirname(slot_abs)) else None
        parent_id = (pst.st_dev, pst.st_ino) if pst else None

        def is_slot(path, dir_fd):
            """An access to exactly the slot: its absolute path, or its name opened from the descriptor of its parent."""
            try:
                name = os.fsdecode(path)
            except TypeError:
                return False
            if dir_fd is None:
                return name == slot_abs
            if name != last or parent_id is None:
                return False
            st = os.fstat(dir_fd)
            return (st.st_dev, st.st_ino) == parent_id

        def below(path, dir_fd):
            try:
                name = os.fsdecode(path)
            except TypeError:
                return False
            return dir_fd is None and name.startswith(slot_abs + os.sep)

        def chr_fake(path, dir_fd):
            """The effect of a character device at the slot: its own mode, ENOTDIR for anything below it."""
            if not ctx.chr:
                return False
            if slot.kind == "dir" and below(path, dir_fd):
                raise OSError(errno.ENOTDIR, os.strerror(errno.ENOTDIR), os.fsdecode(path))
            return is_slot(path, dir_fd)

        def outside_ids():
            ids = {real_stat(ctx.outside)}
            for d, dirs, files in os.walk(ctx.outside):
                ids.update(real_lstat(os.path.join(d, n)) for n in dirs + files)
            return {(s.st_dev, s.st_ino) for s in ids}

        def note(fd, name):
            try:
                st = os.fstat(fd)
                if (st.st_dev, st.st_ino) in outside_ids():
                    res["opened_outside"].append(os.fsdecode(name))
            except (OSError, TypeError, ValueError):
                pass

        def swap_now():
            armed.pop()
            res["swapped"] = True
            if state == "S9" and slot.ident == "F11":
                os.environ["GIT_INDEX_FILE"] = os.devnull  # a character device named by the variable
            elif state == "S9":
                ctx.chr = slot_abs
            else:
                self.set_state(cell, ctx, state)
            res["after_swap"] = tree(ctx.root)
            res["out_after_swap"] = tree(ctx.outside, skip_git=False)  # S5 moves the real object here

        def fake_lstat(path, *a, dir_fd=None, **kw):
            if chr_fake(path, dir_fd):
                return os.stat_result((stat.S_IFCHR | 0o600, 1, 1, 1, 0, 0, 0, 0, 0, 0))
            return real_lstat(path, *a, dir_fd=dir_fd, **kw)

        def fake_stat(path, *a, dir_fd=None, **kw):
            if chr_fake(path, dir_fd) and kw.get("follow_symlinks", True):
                return os.stat_result((stat.S_IFCHR | 0o600, 1, 1, 1, 0, 0, 0, 0, 0, 0))
            return real_stat(path, *a, dir_fd=dir_fd, **kw)

        def hit(path, dir_fd):
            return is_slot(path, dir_fd) or (slot.kind == "dir" and below(path, dir_fd))

        def spy_open(path, flags, *a, dir_fd=None, **kw):
            if armed and hit(path, dir_fd) and slot.ident != "F11":
                swap_now()
            if chr_fake(path, dir_fd):
                if slot.kind == "dir":
                    raise OSError(errno.ENOTDIR, os.strerror(errno.ENOTDIR), os.fsdecode(path))
                return real_open(os.devnull, os.O_RDONLY)
            fd = real_open(path, flags, *a, dir_fd=dir_fd, **kw)
            note(fd, path)
            return fd

        def spy_bopen(file, *a, **kw):
            if isinstance(file, (str, bytes, os.PathLike)):
                if armed and hit(file, None) and slot.ident != "F11":
                    swap_now()
                if chr_fake(file, None):
                    return real_bopen(os.devnull, *a, **kw)
            fh = real_bopen(file, *a, **kw)
            if hasattr(fh, "fileno"):
                try:
                    note(fh.fileno(), file)
                except (OSError, ValueError):
                    pass
            return fh

        real_tracked = gitinfo.tracked_files

        def spy_tracked(root):
            if armed and slot.ident == "F11":
                swap_now()  # between doctor's lstat of the GIT_INDEX_FILE value and git's read of it
            return real_tracked(root)

        res["root0"] = tree(ctx.root)
        res["out0"] = tree(ctx.outside, skip_git=False)
        old = signal.getsignal(signal.SIGALRM)

        def on_alarm(*_):
            raise AssertionError("the cell did not return within %d s" % seconds)
        signal.signal(signal.SIGALRM, on_alarm)
        out = io.StringIO()
        with contextlib.ExitStack() as stack:
            for cm in stacks:
                stack.enter_context(cm)
            stack.enter_context(mock.patch.object(plugin, "framework_dir", return_value=ctx.fw))
            stack.enter_context(mock.patch.object(os, "open", spy_open))
            stack.enter_context(mock.patch.object(os, "lstat", fake_lstat))
            stack.enter_context(mock.patch.object(os, "stat", fake_stat))
            stack.enter_context(mock.patch("builtins.open", spy_bopen))
            stack.enter_context(mock.patch.object(gitinfo, "tracked_files", spy_tracked))
            if env:
                stack.enter_context(mock.patch.dict(os.environ, env))
            signal.alarm(seconds)
            try:
                with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
                    res["code"] = doctor.main(["--root", ctx.root])
            except AssertionError:
                res["hang"] = True
            except Exception as e:  # noqa: BLE001 - a traceback is a failing cell, recorded
                res["exc"] = "%s: %s" % (type(e).__name__, e)
            finally:
                signal.alarm(0)
                signal.signal(signal.SIGALRM, old)
        res["out"] = out.getvalue()
        res["root1"] = tree(ctx.root)
        res["out1"] = tree(ctx.outside, skip_git=False)
        res["paths"] = [(ctx.root, "<R>"), (ctx.outside, "<O>"), (ctx.fw, "<F>"), (ctx.base, "<B>"),
                        (githooks.framework_dir(), "<G>"), (self.tmp, "<T>")]
        return res

    def name_state(self, cell, ctx, env):
        """The name states N1 (a value that is not UTF-8) and N2 (a lone surrogate) of a variable path, as context managers."""
        slot, state = cell.slot, cell.state
        if slot.ident == "F11":
            if state == "N1":
                env["GIT_INDEX_FILE"] = "\udcff"  # the byte 0xff, as os.environ carries it (surrogateescape)
                return []
            env.pop("GIT_INDEX_FILE", None)
            return [EnvWithSurrogate("GIT_INDEX_FILE", "\ud800")]  # a lone surrogate no environment can carry
        if slot.ident == "P4":
            with OPEN_IO(os.path.join(ctx.root, ".git", "config"), "ab") as fh:
                fh.write(b"[core]\n\thooksPath = " + (b"\xff" if state == "N1" else b"\xed\xb3\xbf") + b"\n")
            return []
        key = "decisions" if slot.ident == "F9" else "architecture"
        text = {"N1": b"\xff", "N2": b"\\udcff"}[state]
        with OPEN_IO(os.path.join(ctx.root, CONFIG), "ab") as fh:
            fh.write(b'paths:\n  ' + key.encode() + b': "x' + text + b'"\n')
        return []

    def result(self, cell):
        if cell.ident not in _RESULTS:
            _RESULTS[cell.ident] = self.run_cell(cell)
        return _RESULTS[cell.ident]


def normalised(res):
    text = res["out"]
    for path, tag in sorted(res["paths"], key=lambda x: -len(x[0])):
        text = text.replace(path, tag)
    return text.splitlines()


def outcome(res):
    """The part of a run that must be the same on both interpreters: exit code, lines, the flags."""
    return "%s|%s|hang=%d|exc=%s|swapped=%d|outside=%d" % (
        res["code"], "/".join(normalised(res)), res["hang"], res["exc"], res["swapped"], len(res["opened_outside"]))


HANGS = {"F11.S7.W": "OQ-D3 (a): git reads a FIFO swapped in after doctor's lstat of GIT_INDEX_FILE and blocks"}


def expected_names(cell, base):
    """N1 / N2 (H6): a named line, no traceback; hand-written from FS7 (S7), yamlsub's refusal text for a surrogate escape
    (line 5: the value line of the appended ``paths`` block), GT13 with ``safe_text``, and gitinfo's refusal text."""
    sid, n1 = cell.slot.ident, cell.state == "N1"
    if sid in ("F9", "F10"):
        return ["PASS doctor.python", "FAIL doctor.input: %s: %s" % (
            CONFIG, "not valid UTF-8" if n1 else "surrogate \\\\u escape is not supported (line 5)")]
    if sid == "F11":
        return put_line(base, "doctor.generated-tracked",
                        "FAIL doctor.generated-tracked: cannot be checked: GIT_INDEX_FILE %s is not a regular file" % (
                            "\\udcff" if n1 else "\\ud800"))
    out = put_line(base, "doctor.extras",  # P4: `core.hooksPath` holding bytes that are not UTF-8 (N2: an encoded surrogate)
                   "FAIL doctor.extras: cannot be checked: git rev-parse --git-path hooks gave output that is not valid UTF-8")
    return put_line(put_line(out, "doctor.githooks.pre-commit", None), "doctor.githooks.pre-push", None)


class DoctorPathMatrixTest(MatrixCase):
    """The 386 cells of Amendment P (``COUNT``), each run once (``_RESULTS``) and judged by ``problems``."""

    def base(self):
        if "base" not in _RESULTS:
            _RESULTS["base"] = normalised(self.result(Cell(BY_ID["F1"], "S2", "C")))
        return _RESULTS["base"]

    def problems(self, cell):
        """Every way ``cell`` differs from its hand-written verdict; an empty list is a pass."""
        res = self.result(cell)
        sid, state, moment = cell.slot.ident, cell.state, cell.moment
        bad = []
        if res["exc"]:
            bad.append("a traceback escaped: " + res["exc"])
        # the alarm of a run that blocked raises AssertionError, which doctor's line guard may turn into a line
        hung = res["hang"] or "did not return within" in res["out"]
        if hung and cell.ident not in HANGS:
            bad.append("the run did not return")
        if res.get("out_after_swap", res["out0"]) != res["out1"]:
            bad.append("the outside tree changed")
        if res["root1"] != res.get("after_swap", res["root0"]):
            bad.append("doctor changed the repository tree")
        lines = normalised(res)
        if not res["exc"] and not res["hang"]:
            want_code = 0 if all(l.startswith("PASS ") for l in lines) else 1
            if res["code"] != want_code:
                bad.append("exit %r for lines that want %d" % (res["code"], want_code))
        if res["opened_outside"] and klass(cell) != "windows_recorded" and not (
                moment == "C" and sid in BY_DESIGN_OUTSIDE):
            bad.append("an open reached the outside tree: %s" % res["opened_outside"][:1])
        if klass(cell) == "controls":
            want = self.base()
        elif state in NAMES:
            want = expected_names(cell, self.base())
        elif moment == "C":
            want = expected_c(cell, self.base())
        else:
            want = expected_w(cell, self.base())
        if want is not None and not (res["exc"] or res["hang"]) and not lines_match(lines, want):
            bad.append("lines %r, want %r" % (lines, want))
        return bad

    def run_class(self, name):
        cells = [c for c in all_cells() if klass(c) == name]
        self.assertEqual(len(cells), CLASS_COUNT[name], name)
        random.Random(SEED).shuffle(cells)  # the seed orders the execution, so state leaking between cells shows
        for c in cells:
            if c.ident in OPEN_CELLS:
                continue
            with self.subTest(cell=c.ident):
                self.assertEqual(self.problems(c), [], c.ident)

    def test_pm_matrix_count(self):
        cells = all_cells()
        self.assertEqual(len(cells), COUNT)
        self.assertEqual(len({c.ident for c in cells}), COUNT)
        self.assertEqual(len(not_reached()), NOT_REACHED)
        self.assertEqual(len(set(not_reached()) & {c.ident for c in cells}), 0)
        for ident, n in PER_SLOT.items():
            self.assertEqual(len([c for c in cells if c.slot.ident == ident]), n, ident)
        self.assertEqual(sorted(PER_SLOT), sorted(BY_ID))
        self.assertEqual(len([c for c in cells if c.slot.kind == "file"]), 204)
        self.assertEqual(len([c for c in cells if c.slot.kind == "dir"]), 182)
        self.assertEqual(len([c for c in cells if c.moment == "C"]), 197)
        self.assertEqual(len([c for c in cells if c.moment == "W"]), 189)
        self.assertEqual(sum(CLASS_COUNT.values()), COUNT)
        for name, n in CLASS_COUNT.items():
            self.assertEqual(len([c for c in cells if klass(c) == name]), n, name)
        self.assertEqual(len([c for c in cells if c.state in NAMES]), 8)

    def test_pm_matrix_seed_printed(self):
        line = "path matrix seed %d cells %d" % (SEED, len(all_cells()))
        self.assertEqual(line, "path matrix seed 20261126 cells 386")
        sys.stderr.write(line + "\n")

    def test_pm_matrix_controls(self):  # the repository unchanged, either moment (FS rows S1)
        self.assertEqual(self.base(), [
            "PASS doctor.python", "PASS doctor.input", "PASS doctor.context", "PASS doctor.version",
            "PASS doctor.extras: git hooks: installed; CI: installed", "PASS doctor.githooks.pre-commit",
            "PASS doctor.githooks.pre-push", "PASS doctor.ci", "PASS doctor.claude-block", "PASS doctor.gitignore-block",
            "PASS doctor.registers", "PASS doctor.indexes", "PASS doctor.generated-tracked", DEPTH_LINE,
            "PASS doctor.merge-mode: merge.mode is host", "PASS doctor.protection: not checked: no GitHub remote"])
        self.run_class("controls")

    def test_pm_matrix_absent(self):  # FS1-FS8 S1
        self.run_class("absent")

    def test_pm_matrix_file_states(self):  # FS1-FS8, EX9, EX20, CB13, RG5, IX3, SA16, SA20; H1-H3
        self.run_class("file_states")

    def test_pm_matrix_parent_states(self):  # FS rows S10, H4, EX20
        self.run_class("parent_states")

    def test_pm_matrix_hooks_dir(self):  # Note H-2, Q-RC14-2 (b), Q-RC14-3, h7nn
        self.run_class("hooks_dir")

    def test_pm_matrix_git_index_file(self):  # GT13, GT7
        self.run_class("git_index_file")

    def test_pm_matrix_names(self):  # H6
        self.run_class("names")

    def test_pm_matrix_swap_after_lstat(self):  # H4, `_read_bytes` docstring
        self.run_class("swap_after_lstat")

    def test_pm_matrix_windows_recorded(self):  # OQ-D2, OQ-D3 (a): invariants asserted, outcomes printed
        self.run_class("windows_recorded")
        for c in all_cells():
            if klass(c) == "windows_recorded":
                sys.stderr.write("pm window %s %s\n" % (c.ident, outcome(self.result(c))))

    def run_hooks_path(self, setup):
        """A cell-less run: ``core.hooksPath`` set by ``setup(ctx)`` in a fresh repository copy; ``(lines, code)``."""
        ctx = self.build()
        setup(ctx)
        res = self.execute(ctx, Cell(BY_ID["P4"], "S3", "C"), [], {}, [])
        self.assertEqual((res["exc"], res["hang"], res["out0"] == res["out1"]), (None, False, True))
        return normalised(res), res["code"]

    def test_pm_matrix_hooks_dir_outside(self):  # Note H-2, Q-RC14-2 (b), Q-RC14-3 D-1, D-2: outside the root and the common dir
        off = put_line(self.base(), "doctor.extras", "PASS doctor.extras: git hooks: not installed; CI: installed")
        off = put_line(put_line(off, "doctor.githooks.pre-commit", None), "doctor.githooks.pre-push", None)

        def absent(ctx):  # D-1: hooksPath outside with no shim there, old shims in .git/hooks: not installed, no FAIL
            git(ctx.root, "config", "core.hooksPath", os.path.join(ctx.outside, "hooks"))

        def holding(ctx):  # D-2: an outside directory holding the shims: the same
            shutil.copytree(os.path.join(ctx.root, ".git", "hooks"), os.path.join(ctx.outside, "hooks"))
            git(ctx.root, "config", "core.hooksPath", os.path.join(ctx.outside, "hooks"))
        for name, setup in (("absent", absent), ("holding", holding)):
            with self.subTest(case=name):
                self.assertEqual(self.run_hooks_path(setup), (off, 0))

        def linked(ctx):  # inside the repository through a symlinked component: unsafe, foreign per hook (CD17, R2-1)
            os.symlink(ctx.outside, os.path.join(ctx.root, "zz-link"))
            os.mkdir(os.path.join(ctx.outside, "hooks"))
            git(ctx.root, "config", "core.hooksPath", "zz-link/hooks")
        want = []
        for l in self.base():
            want.append(l)
            if l.startswith("PASS doctor.githooks.pre-push"):
                want.append("FAIL doctor.githooks.hooks-path: core.hooksPath is set (zz-link/hooks); unset it to install the hooks")
        want = put_line(put_line(want, "doctor.githooks.pre-commit", "FAIL doctor.githooks.pre-commit: foreign"),
                        "doctor.githooks.pre-push", "FAIL doctor.githooks.pre-push: foreign")
        self.assertEqual(self.run_hooks_path(linked), (want, 1))

    def test_pm_matrix_open_cells(self):  # owner Q-CFG20-1 (a): each differs from its verdict, pinned at its observed outcome
        for ident, (want, why) in sorted(OPEN_CELLS.items()):
            cell = [c for c in all_cells() if c.ident == ident][0]
            with self.subTest(cell=ident):
                self.assertNotEqual(self.problems(cell), [], why)
                self.assertEqual(observed(self.result(cell)), want, why)
                sys.stderr.write("pm open cell %s: %s\n" % (ident, why))

    def test_pm_matrix_hangs_still_hang(self):  # F-20261129-pwzd: a tolerated hang that no longer occurs is a stale entry
        cells = {c.ident: c for c in all_cells()}
        for ident, why in sorted(HANGS.items()):
            self.assertIn(ident, cells)
            with self.subTest(cell=ident):
                res = self.result(cells[ident])
                self.assertTrue(res["hang"] or "did not return within" in res["out"],
                                "%s no longer hangs: remove it from HANGS (%s)" % (ident, why))

    def test_pm_matrix_failing_cells_are_the_open_cells(self):  # no other cell fails; every open cell does
        failing = sorted(c.ident for c in all_cells() if self.problems(c))
        sys.stderr.write("path matrix failing cells %s\n" % ",".join(failing))
        self.assertEqual(failing, sorted(OPEN_CELLS))

    def test_pm_matrix_digest(self):  # the controller compares the digest across the two interpreters
        lines = ["%s=%s" % (c.ident, outcome(self.result(c))) for c in all_cells()]
        digest = hashlib.sha256("\n".join(sorted(lines)).encode("utf-8")).hexdigest()
        sys.stderr.write("path matrix digest %s\n" % digest)
        self.assertEqual(len(lines), COUNT)


DEPTH_LINE = "PASS doctor.subagents: %s=2; %s=%s" % (DEPTH, CONC, UNSET)


if __name__ == "__main__":
    unittest.main()
