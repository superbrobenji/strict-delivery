"""Task 4e.1 (R-P, owner rule 2026-11-26 21:10, stream-common :69): the generated path matrix for ``upgrade``, path role x file
state x moment, through ``upgrade.main([sub, "--root", R, ...])`` in process on a copy of one template repository per cell.
19 slots (``SLOTS``), the file states S1-S9, the name states N1 and N2 of the 7 slots with a variable name, and the moments C
(the state is set before ``main``), W0 (between a library reader's ``stat`` and its ``open``), W1 (between ``plan`` and
``apply``), W2 (between the compare or read and the write of a written slot) and W3 (between the header read and the
``unlink`` of a removed slot): 590 cells enumerated, none sampled; 24 names (the fixed-name slots at C) not reached, listed
and not run. This module holds the generator (``cells_of``, ``all_cells``), the cell harness (``MatrixCase.run_cell`` with a
moment hook) and the C-moment cells (185) with their verdict tests; ``tests/test_upgrade_path_matrix_w01.py`` (W0, W1) and
``tests/test_upgrade_path_matrix_w23.py`` (W2, W3) import it as a module (``from tests import test_upgrade_path_matrix as
pm``) and plug their moment in as a hook. ``SEED`` orders the execution and names the sentinel bytes. Every path lies in the
test's own sandbox (``self.tmp``): the repository copy, the framework copy and the ``outside`` directory with its sentinel are
made inside it for each cell, and an ``os.open``/``os.stat``/``os.lstat`` spy records every access to a path outside it. The
expected verdicts are written by hand below from the rows of the domain table (task-4e.1-domain.md :788-850) quoted at each
test; nothing is read from ``upgrade`` to build them."""
import ast
import contextlib
import errno
import hashlib
import importlib
import inspect
import io
import json
import os
import random
import re
import shutil
import socket
import stat
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock

from gates import __main__ as gates_main
from gates.lib import plugin
from gates.lib.result import Line, Result
from gates.lib.yamlsub import emit
from gates.tools import githooks, upgrade
from tests import helpers
from tests import test_upgrade as tu  # a module import: its TestCase classes are not collected here

SEED = 20261129
STATES = ["S%d" % i for i in range(1, 10)]
NAMES = ("N1_non_utf8", "N2_lone_surrogate")
MOMENTS = ("C", "W0", "W1", "W2", "W3")
COUNT = 590
MOMENT_COUNT = {"C": 185, "W0": 63, "W1": 171, "W2": 117, "W3": 54}
NOT_REACHED = 24
FILE_SLOT_CELLS = 339
PARENT_SLOT_CELLS = 251

CFG = ".strict-delivery/config.yml"
CTX = ".strict-delivery/context.yml"
DEC = ".strict-delivery/state/decisions/DEC-20261031-k3f9.yml"
PLANDIR = ".strict-delivery/state/plans/p1"
HANDOFF = PLANDIR + "/handoff.md"
WF = ".github/workflows/strict-delivery.yml"
PLUGIN = ".claude-plugin/plugin.json"
OPEN_IO = io.open  # bound at import: a patched ``builtins.open`` never changes a snapshot


class NameStateError(ValueError):
    """``set_state`` was asked for a name state (N1, N2) of a slot whose name is fixed."""


class Slot:
    """``kind``: ``file`` or ``dir`` (its baseline state is S2 / S3); ``tree``: ``repo`` or ``fw`` (the framework copy);
    ``variable``: the name can be a name state (N1, N2) at moment C."""

    def __init__(self, ident, path, kind, tree="repo", variable=False):
        self.ident, self.path, self.kind, self.tree, self.variable = ident, path, kind, tree, variable
        self.baseline = "S2" if kind == "file" else "S3"


SLOTS = [
    Slot("CFG", CFG, "file"), Slot("REC", DEC, "file", variable=True), Slot("FMR", HANDOFF, "file", variable=True),
    Slot("CTX", CTX, "file", variable=True), Slot("CLM", "CLAUDE.md", "file"), Slot("GI", ".gitignore", "file"),
    Slot("WF", WF, "file"), Slot("HK1", ".git/hooks/pre-commit", "file"), Slot("HK2", ".git/hooks/pre-push", "file"),
    Slot("PJ", PLUGIN, "file", tree="fw"),
    Slot("P_sd", ".strict-delivery", "dir"), Slot("P_state", ".strict-delivery/state", "dir"),
    Slot("P_dec", ".strict-delivery/state/decisions", "dir", variable=True),
    Slot("P_plans", ".strict-delivery/state/plans", "dir", variable=True),
    Slot("P_plandir", PLANDIR, "dir", variable=True),
    Slot("P_gh", ".github", "dir"), Slot("P_wf", ".github/workflows", "dir"),
    Slot("P_hooks", ".git/hooks", "dir", variable=True), Slot("P_cp", ".claude-plugin", "dir", tree="fw"),
]
BY_ID = {s.ident: s for s in SLOTS}
NAME_SLOTS = frozenset(s.ident for s in SLOTS if s.variable)  # the 7 slots of domain :812
CONFIG_NAME_KEYS = {"CTX": "context", "P_dec": "decisions", "P_plans": "plan_state"}  # a name that is a ``paths`` value
ON_DISK_NAMES = ("REC", "FMR", "P_plandir")  # a name on disk: not buildable where the file system refuses non-UTF-8 names
# Which slot gets which moment (domain :814).
MOMENT_SLOTS = {
    "C": tuple(s.ident for s in SLOTS),
    "W0": ("CFG", "REC", "FMR", "CTX", "PJ", "HK1", "HK2"),
    "W1": tuple(s.ident for s in SLOTS),
    "W2": ("CFG", "REC", "CLM", "GI", "WF", "HK1", "HK2", "P_sd", "P_state", "P_dec", "P_gh", "P_wf", "P_hooks"),
    "W3": ("WF", "HK1", "HK2", "P_gh", "P_wf", "P_hooks"),
}


class Cell:
    def __init__(self, slot, state, moment):
        self.slot, self.state, self.moment = slot, state, moment
        self.ident = "%s.%s.%s" % (slot.ident, state, moment)


def cells_of(moment):
    """The cells of one moment, in a fixed order (slot order, then S1-S9, then N1, N2 where the moment has name states).
    Part G2d and G2e call this with their moment (``W0``, ``W1``; ``W2``, ``W3``)."""
    if moment not in MOMENT_SLOTS:
        raise ValueError("unknown moment %r" % (moment,))
    for slot in SLOTS:
        if slot.ident not in MOMENT_SLOTS[moment]:
            continue
        for state in STATES + (list(NAMES) if moment == "C" and slot.variable else []):
            yield Cell(slot, state, moment)


def all_cells():
    return [c for moment in MOMENTS for c in cells_of(moment)]


def other_than_baseline(slot_ids):
    """The generator of the cell lists of rows QA, QB and QC (stream-common :79): the cells of moment C of the slots
    ``slot_ids`` in every file state S1-S9 (the name states are not of this product) except S1 (absent: the slot's own row)
    and the slot's baseline (S2 of a file slot, S3 of a parent: the control, RP27). A row test filters the result by a
    further explicit rule and asserts its count."""
    return [c for c in cells_of("C") if c.slot.ident in slot_ids and c.state in STATES
            and c.state not in ("S1", c.slot.baseline)]


def not_reached():
    """The names no code can reach: N1 and N2 of the 12 fixed-name slots at C (a fixed name has no name state)."""
    return ["%s.%s.C" % (s.ident, n) for s in SLOTS if not s.variable for n in NAMES]


def shuffled(cells):
    """``cells`` in the order the seed gives (the execution order, so state leaking between cells shows)."""
    out = list(cells)
    random.Random(SEED).shuffle(out)
    return out


def digest(idents):
    return hashlib.sha256("\n".join(sorted(idents)).encode("ascii")).hexdigest()[:16]


def tree(root, lstat=os.lstat):
    """Every entry below ``root`` as (relative path, mode, bytes or link target or None), sorted; of ``.git`` only the
    ``hooks`` entry and what lies below it (the hooks directory is a slot; git's own files change by themselves).
    ``lstat`` is bound at definition time, so a patched ``os.lstat`` (the character-device cells) never changes a snapshot."""
    out = []
    git = os.path.join(root, ".git")
    for d, dirs, files in os.walk(root):
        dirs.sort()
        for n in sorted(dirs + files):
            if (d == root and n == ".git") or (d == git and n != "hooks"):
                continue
            p = os.path.join(d, n)
            st = lstat(p)
            rel = os.path.relpath(p, root)
            if stat.S_ISLNK(st.st_mode):
                out.append((rel, "link", os.readlink(p)))
            elif stat.S_ISREG(st.st_mode):
                with OPEN_IO(p, "rb") as fh:
                    out.append((rel, st.st_mode, fh.read()))
            else:
                out.append((rel, st.st_mode, None))
        if d == git:
            dirs[:] = [x for x in dirs if x == "hooks"]
    return out


# The paths outside the sandbox a run may reach (measured on the C cells, then fixed here): the code and templates of the
# checkout and the system, read only (the schemas and templates ``upgrade`` loads, the interpreter); ``/dev/null`` for a
# child process's standard input; and the ``lstat`` of a directory above the sandbox or the checkout (a ``realpath`` walks
# every ancestor). Never a write elsewhere, never TMPDIR itself, ``$HOME``, ``/tmp`` or the checkout's work tree: those are what
# the spy exists to catch.
CHECKOUT = os.path.dirname(os.path.dirname(os.path.realpath(helpers.__file__)))
READ_OK = tuple(os.path.realpath(p) for p in (
    sys.prefix, sys.base_prefix, sys.exec_prefix, "/usr", "/bin", "/sbin", "/System", "/Library", "/opt/homebrew", "/etc",
    "/private/etc", "/private/var/db", "/var/db", "/dev/urandom")) + (
    os.path.join(CHECKOUT, "gates"), os.path.join(CHECKOUT, "templates"))
WRITE_OK = (os.devnull,)
WRITE_FLAGS = os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND


def under(path, base):
    return path == base or path.startswith(base.rstrip(os.sep) + os.sep)


def violations(res):
    """The recorded accesses outside the sandbox (``res["tmp"]``) that nothing above allows: a write other than to
    ``WRITE_OK``, a read outside ``READ_OK``, an ``open`` of anything else, a ``stat`` of a path that is no ancestor of the
    sandbox or the checkout."""
    out = []
    for kind, p in res["outside"]:
        if kind == "write":
            ok = p in WRITE_OK
        elif any(under(p, b) for b in READ_OK):
            ok = True
        else:
            ok = kind in ("lstat", "stat") and (under(res["tmp"], p) or under(CHECKOUT, p))
        if not ok:
            out.append((kind, p))
    return out


class CellHang(BaseException):
    """``call`` abandons a call of ``main`` that has stopped moving and raises this in the hook's thread, never in the code under
    test. A ``BaseException``, so no ``except Exception`` of a hook turns it into a traceback."""


CELL_STACK = 32 * 1024 * 1024  # the C stack of the thread that runs ``main``


def stack_of(thread):
    """``((code id, instruction), ...)`` of every frame of ``thread`` now: the same tuple twice is the same place."""
    frame, out = sys._current_frames().get(thread.ident), []
    while frame is not None:
        out.append((id(frame.f_code), frame.f_lasti))
        frame = frame.f_back
    return tuple(out)


def below_us():
    """``((pid, cpu time), ...)`` of every process below this one, as ``ps`` prints them (the cpu time to the second on Linux, to
    the hundredth on macOS): what moves while a call waits for a ``git`` child. ``None`` where ``ps`` cannot run."""
    try:
        ps = subprocess.Popen(["ps", "-A", "-o", "pid=", "-o", "ppid=", "-o", "time="], stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE)
        text = ps.communicate()[0].decode("ascii", "replace")
    except OSError:
        return None
    rows = {}
    for line in text.splitlines():
        parts = line.split()
        if len(parts) == 3 and all(re.fullmatch("[0-9]+", p) for p in parts[:2]):
            rows[int(parts[0])] = (int(parts[1]), parts[2])
    mine, grew = {os.getpid()}, True
    while grew:
        grew = False
        for pid, (ppid, _) in rows.items():
            if ppid in mine and pid not in mine:
                mine.add(pid)
                grew = True
    return tuple(sorted((pid, rows[pid][1]) for pid in mine if pid in rows and pid not in (os.getpid(), ps.pid)))


def stalled(worker, finished, beat, seconds):
    """Whether ``worker`` (the thread of one ``main`` call) has stopped moving: it has not finished, and two looks ``seconds``
    apart show the same stack, the same count of spied accesses and the same child processes with the same cpu times. A call that
    is slow moves (a child that works, a gate that reads files), so it is never a hang whatever the load; a call blocked in a
    FIFO open, a wait or a child that does nothing moves nothing. The one rule for every cell of every moment (F-20261216-jeg5)."""
    seen = None
    while not finished.wait(seconds):
        now = (stack_of(worker), beat[0], below_us())
        if now == seen:
            return True
        seen = now
    return False


_RESULTS = {}


class MatrixCase(helpers.GitIsolatedTestCase):
    """The harness. ``run_cell(cell, hook)`` builds the cell's own sandbox directory (a copy of the template repository, a
    copy of the framework directory, an ``outside`` directory with a sentinel), puts the spies on ``os.open``, ``os.stat`` and
    ``os.lstat``, and calls ``hook(case, ctx, cell, call)``; ``call(sub, flags)`` runs ``upgrade.main([sub, "--root",
    ctx.root, *flags])`` in process and stores its result in the cell's result dict. The default hook (``c_hook``) is moment
    C: it sets the state and calls ``plan``. A moment hook (W0 to W3) sets nothing before the call: it wraps the call with its
    own patches, or runs ``call("plan")``, swaps through ``case.set_state(cell, ctx, state)`` and runs ``call("apply")``."""

    maxDiff = None  # a failing cell prints its whole expected and actual lines (the per-literal red runs read them)

    def setUp(self):
        super().setUp()
        self.fw = os.path.join(self.tmp, "fw")
        os.makedirs(os.path.join(self.fw, ".claude-plugin"))
        os.makedirs(os.path.join(self.fw, "gates"))
        shutil.copytree(os.path.join(tu.ROOT, "profiles"), os.path.join(self.fw, "profiles"))
        tu.put(os.path.join(self.fw, PLUGIN), json.dumps(tu.MANIFEST))
        p = mock.patch.object(plugin, "framework_dir", return_value=self.fw)
        p.start()
        self.addCleanup(p.stop)
        self.rng_bytes = bytes(random.Random(SEED).randrange(256) for _ in range(16))
        self.make_template()

    def make_template(self):
        """One initialised repository for which ``plan`` prints ``no changes``: the config at the plugin version, the context,
        both managed blocks, the managed workflow at ``v0.1.0``, one current decision record, one current handoff, both hook
        shims (installed last: a commit would run them)."""
        t = os.path.join(self.tmp, "template")
        os.mkdir(t)
        helpers.make_repo(t, dict(helpers.minimal_config(), framework_version=tu.PV))
        tu.put(os.path.join(t, "CLAUDE.md"), tu.claude_block())
        tu.put(os.path.join(t, ".gitignore"), tu.ignore_block())
        tu.put(os.path.join(t, WF), tu.workflow("v" + tu.PV))
        tu.put(os.path.join(t, DEC), emit(
            {"schema": "decision/2", "id": "DEC-20261031-k3f9", "status": "open", "class": "scope", "question": "q?",
             "options": [{"label": "a", "cost": "c"}, {"label": "b", "cost": "c"}],
             "asked_at": "0123456789abcdef0123456789abcdef01234567", "asked_by": "x", "topics": [], "applies_to": [],
             "effect": "lasting", "checked_against": []}))
        tu.put(os.path.join(t, HANDOFF), "---\n" + emit(tu.HAND_ROW) + "---\nbody\n")
        helpers.commit_all(t, "template")
        self.assertEqual(githooks.install(t, githooks.framework_dir()), [])
        self.template = os.path.realpath(t)

    # ------------------------------------------------------------------------------------------- state setting
    def set_state(self, cell, ctx, state):
        """Put the slot of ``cell`` into ``state`` below the repository or framework copy of ``ctx``; every object that is
        replaced is moved aside inside the cell's own directory, S4 and S5 move the real object to the inside / outside
        directory and link to it, S9 is a ``lstat``/``stat`` result of ``S_IFCHR`` (no root needed, ``ctx.chr``)."""
        slot = cell.slot
        if state in NAMES:
            return self.set_name_state(cell, ctx, state)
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

    def set_name_state(self, cell, ctx, state):
        """The name states N1 (a name that is not UTF-8) and N2 (a lone surrogate) of the 7 slots with a variable name
        (domain :812); any other slot raises ``NameStateError``. Three ways, by where the name lives:
        ``paths.<key>`` of the config (CTX, P_dec, P_plans): N1 is the raw byte 0xff inside a double-quoted value, N2 the
        escape text ``\\udcff`` (a surrogate escape; the same two values as tests/test_doctor_path_matrix.py ``name_state``);
        ``core.hooksPath`` of the repository's ``.git/config`` (P_hooks): the raw byte 0xff, or the three bytes of a surrogate
        written as UTF-8 (``\\xed\\xb3\\xbf``); a name on disk (REC, FMR, P_plandir): the record file or the plan directory is
        renamed to a name with the byte 0xe9 (N1, a bytes path) or the surrogate escape ``\\udcff`` (N2, a ``str`` path).
        The last way raises ``OSError`` ``EILSEQ`` where the file system refuses a name that is not UTF-8 (macOS: APFS)."""
        slot = cell.slot
        if slot.ident not in NAME_SLOTS or state not in NAMES:
            raise NameStateError("slot %s has no name state %s: only %s have a variable name" % (
                slot.ident, state, ", ".join(sorted(NAME_SLOTS))))
        n1 = state == NAMES[0]
        if slot.ident in CONFIG_NAME_KEYS:
            value = b"x\xff" if n1 else b"x\\udcff"
            with OPEN_IO(os.path.join(ctx.root, CFG), "ab") as fh:
                fh.write(b'paths:\n  ' + CONFIG_NAME_KEYS[slot.ident].encode("ascii") + b': "' + value + b'"\n')
        elif slot.ident == "P_hooks":
            with OPEN_IO(os.path.join(ctx.root, ".git", "config"), "ab") as fh:
                fh.write(b"[core]\n\thooksPath = " + (b"x\xff" if n1 else b"x\xed\xb3\xbf") + b"\n")
        else:
            old = os.path.join(ctx.root, DEC if slot.ident == "REC" else PLANDIR)
            top = os.path.dirname(old)
            base = os.path.basename(old)
            stem, ext = (base[:-4], base[-4:]) if slot.ident == "REC" else (base, "")
            if n1:
                os.rename(os.fsencode(old), os.path.join(os.fsencode(top), stem.encode("ascii") + b"\xe9" + ext.encode("ascii")))
            else:
                os.rename(old, os.path.join(top, stem + "\udcff" + ext))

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
        with OPEN_IO(os.path.join(ctx.outside, "sentinel"), "wb") as fh:
            fh.write(self.rng_bytes)
        ctx.chr = None
        return ctx

    # ------------------------------------------------------------------------------------------------ the cell runner
    def run_cell(self, cell, hook=None, sub="plan", flags=(), root=None, seconds=10):
        """The dict of what happened in ``cell``: ``code``, ``out``, ``err``, ``exc`` (a traceback that escaped, as text),
        ``hang``, ``outside`` (every access outside the sandbox), ``root0``/``root1`` and ``out0``/``out1`` (snapshots before
        and after the hook, ``root0`` after the state was set at C), ``paths`` (the tags of ``normalised``). ``root``
        replaces the ``--root`` argument (the probe of row SB). ``hang`` is true when a call of ``main`` stopped moving for a whole
        interval of ``seconds`` (``stalled``: no access the spies see, no change in its stack, no change among its child
        processes); a slow cell is not a hang, and nothing of the harness is ever raised into ``main`` (F-20261216-jeg5)."""
        ctx = self.build()
        slot = cell.slot
        res = {"code": None, "out": "", "err": "", "exc": None, "hang": False, "outside": [], "reached": [], "calls": 0,
               "tmp": self.tmp}
        beat = [0]  # one more for every access a spy sees
        real_open, real_lstat, real_stat = os.open, os.lstat, os.stat
        top = ctx.fw if slot.tree == "fw" else ctx.root
        slot_abs = os.path.join(top, slot.path)
        last = os.path.basename(slot.path)
        parent = os.path.dirname(slot_abs)
        pst = real_stat(parent) if os.path.isdir(parent) else None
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

        def watch(kind, path, dir_fd, flags_=0):
            beat[0] += 1  # the call moves the cell (see ``stalled``)
            if dir_fd is not None:
                return  # a name below a descriptor the spy saw opened
            try:
                p = os.path.abspath(os.fsdecode(path))
            except (TypeError, ValueError):
                return
            if under(p, self.tmp):
                return
            res["outside"].append(("write" if kind == "open" and flags_ & WRITE_FLAGS else kind, p))

        fake_chr = os.stat_result((stat.S_IFCHR | 0o600, 1, 1, 1, 0, 0, 0, 0, 0, 0))

        def spy_lstat(path, *a, dir_fd=None, **kw):
            watch("lstat", path, dir_fd)
            if chr_fake(path, dir_fd):
                return fake_chr
            return real_lstat(path, *a, dir_fd=dir_fd, **kw)

        def target_ids():
            """The identities of everything in the ``inside`` and ``outside`` directories: where S4 and S5 move the real
            object, and the sentinel. An ``open`` or a following ``stat`` that lands on one of them has read through a link."""
            ids = set()
            for d in (ctx.inside, ctx.outside):
                for dp, dns, fns in os.walk(d):
                    for n in dns + fns:
                        st = real_lstat(os.path.join(dp, n))
                        ids.add((st.st_dev, st.st_ino))
            return ids

        def reached(kind, name, st):
            if (st.st_dev, st.st_ino) in target_ids():
                res["reached"].append((kind, os.fsdecode(name) if isinstance(name, (str, bytes, os.PathLike)) else name))

        def spy_stat(path, *a, dir_fd=None, **kw):
            watch("stat", path, dir_fd)
            if chr_fake(path, dir_fd) and kw.get("follow_symlinks", True):
                return fake_chr
            st = real_stat(path, *a, dir_fd=dir_fd, **kw)
            if kw.get("follow_symlinks", True):
                reached("stat", path, st)
            return st

        def spy_open(path, flags_, *a, dir_fd=None, **kw):
            watch("open", path, dir_fd, flags_)
            if chr_fake(path, dir_fd):
                if slot.kind == "dir":
                    raise OSError(errno.ENOTDIR, os.strerror(errno.ENOTDIR), os.fsdecode(path))
                return real_open(os.devnull, os.O_RDONLY)
            fd = real_open(path, flags_, *a, dir_fd=dir_fd, **kw)
            reached("open", path, os.fstat(fd))
            return fd

        def call(sub_=sub, flags_=flags):
            """``upgrade.main`` in a thread of its own, supervised from this one: the code under test never meets a signal, an
            exception or a wait of the harness, so nothing of it can be caught or printed by a gate (F-20261216-jeg5). A call
            that stops moving is abandoned and raises ``CellHang`` here, in the hook's frames (patches unwind as for any error)."""
            out, err = io.StringIO(), io.StringIO()
            res["calls"] += 1
            box, finished = {}, threading.Event()

            def go():
                try:
                    box["code"] = upgrade.main([sub_, "--root", root or ctx.root, *flags_])
                except BaseException as e:  # noqa: BLE001 - raised below, where ``main``'s own exception always surfaced
                    box["error"] = e
                finally:
                    finished.set()
            size = threading.stack_size(CELL_STACK)  # a thread's C stack is smaller than the main thread's on macOS
            try:
                worker = threading.Thread(target=go, daemon=True)
                worker.start()
            finally:
                threading.stack_size(size)
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                try:
                    hung = stalled(worker, finished, beat, seconds)
                finally:
                    res["out"], res["err"] = out.getvalue(), err.getvalue()
            if hung:
                raise CellHang("nothing moved for %s s" % seconds)
            if "error" in box:
                raise box["error"]
            res["code"] = box["code"]
            return res["code"]

        hook = hook or c_hook
        with contextlib.ExitStack() as stack:
            stack.enter_context(mock.patch.object(plugin, "framework_dir", return_value=ctx.fw))
            stack.enter_context(mock.patch.object(os, "open", spy_open))
            stack.enter_context(mock.patch.object(os, "lstat", spy_lstat))
            stack.enter_context(mock.patch.object(os, "stat", spy_stat))
            try:
                hook(self, ctx, cell, call, res)
            except CellHang:
                res["hang"] = True
            except Exception as e:  # noqa: BLE001 - a traceback is a failing cell, recorded
                res["exc"] = "%s: %s" % (type(e).__name__, e)
        res["root1"] = tree(ctx.root)
        res["out1"] = tree(ctx.outside)
        res.setdefault("root0", res["root1"])
        res.setdefault("out0", res["out1"])
        res["paths"] = [(ctx.root, "<R>"), (ctx.outside, "<O>"), (ctx.fw, "<F>"), (ctx.base, "<B>"),
                        (githooks.framework_dir(), "<G>"), (self.tmp, "<T>")]
        return res

    def result(self, cell, hook=None, sub="plan", flags=()):
        """``run_cell`` once per (cell, sub, flags), cached for the process (every verdict test and the digest read the same
        run; a moment's hook never changes between two calls with one cell id)."""
        key = (cell.ident, sub, tuple(flags), getattr(hook, "__name__", None))
        if key not in _RESULTS:
            _RESULTS[key] = self.run_cell(cell, hook, sub, flags)
        return _RESULTS[key]


def c_hook(case, ctx, cell, call, res):
    """Moment C: the state is set, the snapshots are taken, then ``main`` runs (``plan`` unless the cell's row names
    ``apply``)."""
    case.set_state(cell, ctx, cell.state)
    res["root0"] = tree(ctx.root)
    res["out0"] = tree(ctx.outside)
    call()


def c_hook_opens(case, ctx, cell, call, res):
    """Moment C as ``c_hook``, with ``res["slot_opens"]``: every ``os.open`` of exactly the slot (its absolute path, or its
    last component opened from a descriptor), so a verdict can say "never opened" (a FIFO or a socket would block, a link
    or a device must not be read). The recorder sits above the harness spy and calls through to it."""
    slot = cell.slot
    slot_abs = os.path.join(ctx.fw if slot.tree == "fw" else ctx.root, slot.path)
    last = os.path.basename(slot.path)
    res["slot_opens"] = []
    inner = os.open

    def spy(path, flags_, *a, dir_fd=None, **kw):
        try:
            name = os.fsdecode(path)
        except TypeError:
            name = None
        if name == slot_abs or (dir_fd is not None and name == last):
            res["slot_opens"].append((name, flags_))
        return inner(path, flags_, *a, dir_fd=dir_fd, **kw)

    with mock.patch.object(os, "open", spy):
        c_hook(case, ctx, cell, call, res)


def eilseq_reason(cell):
    """The reason of the named skip of a name cell that this file system cannot build: a name on disk that is not UTF-8 is
    refused with ``EILSEQ`` (macOS: APFS); the ubuntu CI cells build and run it (F-20261216-25tq)."""
    return "%s: the file system refuses a name that is not UTF-8 (EILSEQ), so the cell cannot be built here" % cell.ident


def c_hook_names(case, ctx, cell, call, res):
    """Moment C as ``c_hook`` for a name state. The one failure of ``set_state`` that is no verdict, ``EILSEQ`` on a name on
    disk, is recorded as ``res["eilseq"]`` (the caller skips with ``eilseq_reason``); every other error is a failing cell."""
    try:
        case.set_state(cell, ctx, cell.state)
    except OSError as e:
        if not (e.errno == errno.EILSEQ and cell.slot.ident in ON_DISK_NAMES):
            raise
        res["eilseq"] = True
        return
    res["root0"] = tree(ctx.root)
    res["out0"] = tree(ctx.outside)
    call()


def planted_gate(plant):
    """Moment C of ``CLM.S1.C`` under ``apply`` (the block is inserted, so ``apply`` runs ``doctor.check`` and ``run_all.check``
    before and after the write, each through ``run_check``, whose catch-all prints any exception it meets as ``FAIL
    <gate>.input``). The second ``doctor.check`` runs ``plant(ctx, res)`` first: in the production call, where a slow gate or a
    hang would be (row AL)."""
    def hook(case, ctx, cell, call, res):
        calls = []

        def doctor_check(args):
            calls.append(args)
            if len(calls) == 2:
                plant(ctx, res)
            return Result("doctor", [Line("PASS", "doctor.planted", "ok")])

        def run_all_check(args):
            return Result("run_all", [Line("PASS", "run_all.planted", "ok")])
        with mock.patch.object(upgrade.doctor, "check", doctor_check), mock.patch.object(upgrade.run_all, "check", run_all_check):
            c_hook(case, ctx, cell, call, res)
    return hook


def plant_spy(ctx, res):
    """Slow, and moving: four accesses the spy sees, half a second apart (2 s in all)."""
    for _ in range(4):
        time.sleep(0.5)
        os.stat(ctx.root)


def plant_children(ctx, res):
    """Slow, and moving: five children one after the other, each 0.4 s (2 s in all): what a gate's ``git`` calls are."""
    for _ in range(5):
        subprocess.run(["sleep", "0.4"], check=True)


def plant_wait(ctx, res):
    """A wait that never returns and moves nothing."""
    threading.Event().wait()


def plant_fifo(ctx, res):
    """A FIFO opened by name for reading: ``open(2)`` blocks until a writer comes, and none does."""
    path = os.path.join(ctx.root, "zz-fifo")
    os.mkfifo(path)
    os.open(path, os.O_RDONLY)


def plant_child(ctx, res):
    """The production call waits for a child that does nothing for an hour; the test ends the child, and the call then ends its
    thread with ``KeyboardInterrupt`` (no ``except Exception`` of ``run_check`` catches it)."""
    res["child"] = subprocess.Popen(["sleep", "3600"])
    res["child"].wait()
    raise KeyboardInterrupt


# Row AL, the generated product: what the second gate of the cell does (the channel through which it moves: an access the spy
# sees, a child process, nothing; and whether it returns), each with the verdict the harness must give.
HANG_PLANTS = (
    ("slow_spy", plant_spy, False),
    ("slow_children", plant_children, False),
    ("block_wait", plant_wait, True),
    ("block_fifo", plant_fifo, True),
    ("block_child", plant_child, True),
)
ALARM_NAMES = frozenset(("alarm", "setitimer", "SIGALRM", "ITIMER_REAL", "signal"))


def normalised(res):
    """The printed lines with every sandbox path replaced by its tag, so two sandboxes and two interpreters compare equal."""
    text = res["out"]
    for path, tag in sorted(res["paths"], key=lambda x: -len(x[0])):
        text = text.replace(path, tag)
    return text.splitlines()


STRERROR_TOKEN = "<os-error-text>"


def strerror_mask(texts):
    """A function that replaces every text of ``texts`` in a line by ``STRERROR_TOKEN``, the longest text first (so
    ``Operation not supported on socket`` is one token, not ``Operation not supported`` and a rest)."""
    pattern = re.compile("|".join(re.escape(t) for t in sorted(set(texts), key=lambda t: (-len(t), t))))
    return lambda line: pattern.sub(STRERROR_TOKEN, line)


# The one rule of F-20261216-xb4f (a difference class, stream-common :115: macOS and Linux word the same errno differently, and
# open(2) of a socket is EOPNOTSUPP on macOS and ENXIO on Linux): every ``os.strerror(n)`` text of this machine, n over
# ``errno.errorcode``, is one fixed token in an outcome line. ``outcome`` applies it, and every digest of the three matrix
# modules (C, W0-W3) is a hash of outcome lines, so all of them inherit it.
mask_strerror = strerror_mask(os.strerror(n) for n in errno.errorcode)
# The texts of the one errno that differs by platform in these cells, by hand from the man pages (open(2) on a socket):
# macOS EOPNOTSUPP, Linux ENXIO. ``test_pm_os_error_texts`` pins the map against this machine's ``os.strerror``.
OPEN_SOCKET_TEXT = {"darwin": "Operation not supported on socket", "linux": "No such device or address"}


def os_error_texts_in(source, texts):
    """``(line, text)`` for every string constant of ``source`` (a docstring is no compared literal and is left out) that holds
    one of ``texts``, except the two values of ``OPEN_SOCKET_TEXT`` (the hand-written map of the one errno that differs)."""
    tree = ast.parse(source)
    docstrings = {id(n.body[0].value) for n in ast.walk(tree)
                  if isinstance(n, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) and n.body
                  and isinstance(n.body[0], ast.Expr) and isinstance(n.body[0].value, ast.Constant)}
    return [(n.lineno, t) for n in ast.walk(tree)
            if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in docstrings
            and n.value not in OPEN_SOCKET_TEXT.values() for t in texts if t in n.value]


def outcome(res):
    """The part of a run that must be the same on both interpreters and both operating systems: exit code, lines, stderr, the
    flags; an operating-system error text in it is ``STRERROR_TOKEN`` (``mask_strerror``)."""
    err = res["err"]
    for path, tag in sorted(res["paths"], key=lambda x: -len(x[0])):
        err = err.replace(path, tag)
    return mask_strerror("%s|%s|err=%s|hang=%d|exc=%s" % (res["code"], "/".join(normalised(res)), err, res["hang"], res["exc"]))


class CellVerdicts(MatrixCase):
    """The verdict helpers of every moment module (``class X(pm.CellVerdicts)``): ``problems`` judges one cell,
    ``run_class`` a list of cells in the seeded order."""

    def problems(self, cell, code, lines, err="", untouched=True, flags=(), hook=None, sub="plan", follow=False):
        """Every way ``cell`` differs from its hand-written verdict ``(code, lines)``; an empty list is a pass. A cell never
        raises, never hangs, writes nothing in the repository or the outside directory (``untouched``: every C verdict of
        this module, ``plan`` writes nothing), and no access reaches a path outside the sandbox. ``flags``, ``hook`` and
        ``sub`` pick the run (G2b: the ``--ci``/``--hooks`` cells and ``c_hook_opens``). ``follow``: the verdict is that the
        run reads through a link (G2c, RP17: a symlinked ``plugin.json`` is followed), so an open or stat that lands on the
        link's target is not a violation."""
        res = self.result(cell, hook, sub, flags)
        bad = []
        if res["exc"]:
            bad.append("a traceback escaped: " + res["exc"])
        if res["hang"]:
            bad.append("the run did not return")
        if untouched and res["root1"] != res["root0"]:
            bad.append("the repository tree changed")
        if res["out1"] != res["out0"]:
            bad.append("the outside tree changed")
        if violations(res):
            bad.append("an access outside the sandbox: %r" % (violations(res)[:3],))
        if res["reached"] and not follow:
            bad.append("an object a link points to was opened or stat-ed: %r" % (res["reached"][:3],))
        if not (res["exc"] or res["hang"]):
            if res["code"] != code:
                bad.append("exit %r, want %r" % (res["code"], code))
            if normalised(res) != lines:
                bad.append("lines %r, want %r" % (normalised(res), lines))
            if res["err"] != err:
                bad.append("stderr %r, want %r" % (res["err"], err))
        return bad

    def run_class(self, cells, code, lines_of, flags=(), never_opened=False, sub="plan", follow=False, hook=None):
        """Every cell of ``cells`` (in seeded order) against ``code`` and ``lines_of(cell)``, with ``flags``;
        ``never_opened`` also requires that nothing opened the slot itself (a FIFO, socket, directory or device is judged
        by ``lstat`` alone). ``sub`` is ``plan`` or ``apply``; ``follow``: see ``problems``; ``hook``: another moment hook
        (``c_hook_names`` for a name on disk). A cell the file system cannot build (``res["eilseq"]``) is a named skip."""
        hook = c_hook_opens if never_opened else hook
        for c in shuffled(cells):
            with self.subTest(cell=c.ident, flags=" ".join(flags), sub=sub):
                if self.result(c, hook, sub, flags).get("eilseq"):
                    self.skipTest(eilseq_reason(c))
                self.assertEqual(self.problems(c, code, lines_of(c), flags=flags, hook=hook, sub=sub, follow=follow), [], c.ident)
                if never_opened:
                    self.assertEqual(self.result(c, hook, sub, flags)["slot_opens"], [], c.ident)


def new_file_diff(path, text):
    """The plan's diff of a file that is created with ``text``: one hunk of added lines (unified diff, ``a/`` and ``b/``
    prefixes, ``@@ -0,0 +1,<n> @@``), written here by hand."""
    lines = text.splitlines()
    span = "1" if len(lines) == 1 else "1,%d" % len(lines)
    return "--- a/%s\n+++ b/%s\n@@ -0,0 +%s @@\n" % (path, path, span) + "".join("+%s\n" % line for line in lines)


class UpgradePathMatrixTest(CellVerdicts):
    """The 185 cells of moment C (``cells_of("C")``), each judged by ``problems``."""

    def c_cells(self, slot_ids, states):
        return [c for c in cells_of("C") if c.slot.ident in slot_ids and c.state in states]

    # --------------------------------------------------------------------------------------------- CNT and SEED
    def test_pm_matrix_count(self):  # row CNT
        cells = all_cells()
        self.assertEqual(len(cells), COUNT)
        self.assertEqual(len({c.ident for c in cells}), COUNT)
        for moment, n in MOMENT_COUNT.items():
            self.assertEqual(len(list(cells_of(moment))), n, moment)
        self.assertEqual(sum(MOMENT_COUNT.values()), COUNT)
        self.assertEqual(len(SLOTS), 19)
        self.assertEqual(len([c for c in cells if c.slot.kind == "file"]), FILE_SLOT_CELLS)
        self.assertEqual(len([c for c in cells if c.slot.kind == "dir"]), PARENT_SLOT_CELLS)
        self.assertEqual(len(not_reached()), NOT_REACHED)
        self.assertEqual(len(set(not_reached()) & {c.ident for c in cells}), 0)
        self.assertEqual(sorted(s.ident for s in SLOTS if s.variable),
                         sorted(["REC", "FMR", "CTX", "P_dec", "P_plans", "P_plandir", "P_hooks"]))  # domain :812
        self.assertEqual(len([c for c in cells if c.state in NAMES]), 14)
        self.assertIn("CFG.S1.C", {c.ident for c in cells})
        self.assertIn("REC.N1_non_utf8.C", {c.ident for c in cells})
        self.assertEqual({c.moment for c in cells if c.state in NAMES}, {"C"})
        for moment, ids in MOMENT_SLOTS.items():
            self.assertEqual(len(ids), {"C": 19, "W0": 7, "W1": 19, "W2": 13, "W3": 6}[moment], moment)
        # The domain file gives the enumeration's digest (`f761c4ef5823fcad`, :816) with no recipe, so it cannot be matched;
        # this one (sha256 of the sorted cell ids joined by newlines, first 16 hex digits, name states spelled N1_non_utf8
        # and N2_lone_surrogate) is pinned here, printed, and the same on both interpreters (each runs this test).
        self.assertEqual(digest(c.ident for c in cells), "9bc7a68bd84d0f3b")
        sys.stderr.write("path matrix enumeration digest %s\n" % digest(c.ident for c in cells))

    def test_pm_matrix_seed_printed(self):  # row SEED
        line = "path matrix seed %d cells %d" % (SEED, len(all_cells()))
        self.assertEqual(line, "path matrix seed 20261129 cells 590")
        sys.stderr.write(line + "\n")
        order = [c.ident for c in shuffled(cells_of("C"))]
        self.assertEqual(order, [c.ident for c in shuffled(cells_of("C"))])  # the same seed, the same order
        self.assertNotEqual(order, [c.ident for c in cells_of("C")])  # and not the enumeration order
        self.assertEqual(sorted(order), sorted(c.ident for c in cells_of("C")))

    # ------------------------------------------------------------------------------------------------------------ AL
    def test_pm_cell_hang_rule(self):  # row AL (F-20261216-jeg5): the harness never raises into the code under test
        """A cell is a hang when nothing it does moves for a whole interval (``seconds``), never because it is slow: a slow cell
        keeps its verdict and its digest line (``outcome``), a cell that blocks is recorded as a hang with no text of the harness
        in its output, and no matrix module has an alarm of its own."""
        cell = next(c for c in cells_of("C") if c.ident == "CLM.S1.C")
        quiet = self.run_cell(cell, planted_gate(lambda ctx, res: None), "apply")
        want = outcome(quiet)
        self.assertEqual((quiet["hang"], quiet["exc"], quiet["code"]), (False, None, 0), want)
        self.assertNotIn("newly failing", quiet["out"])
        for name, plant, hangs in HANG_PLANTS:
            with self.subTest(plant=name):
                res = self.run_cell(cell, planted_gate(plant), "apply", seconds=1)
                try:
                    text = outcome(res)
                    if hangs:
                        self.assertEqual((res["hang"], res["exc"], res["code"], res["out"], res["err"]), (True, None, None, "", ""), text)
                    else:
                        self.assertEqual(text, want)
                    self.assertNotIn("did not return", text)
                finally:
                    if res.get("child"):
                        res["child"].terminate()
                        res["child"].wait()
        for module in ("tests.test_upgrade_path_matrix", "tests.test_upgrade_path_matrix_w01", "tests.test_upgrade_path_matrix_w23"):
            with self.subTest(module=module):
                nodes = list(ast.walk(ast.parse(inspect.getsource(importlib.import_module(module)))))
                used = {n.attr for n in nodes if isinstance(n, ast.Attribute)} | {n.id for n in nodes if isinstance(n, ast.Name)}
                used |= {a.name.split(".")[0] for n in nodes if isinstance(n, ast.Import) for a in n.names}
                used |= {(n.module or "").split(".")[0] for n in nodes if isinstance(n, ast.ImportFrom)}
                self.assertEqual(sorted(used & ALARM_NAMES), [], module)

    # ------------------------------------------------------------------------------------------------- the rows
    def test_pm_controls(self):  # row RP27 (C): each slot in its baseline state is the unchanged repository
        cells = [c for c in cells_of("C") if c.state == c.slot.baseline]
        self.assertEqual(len(cells), 19)
        self.run_class(cells, 0, lambda c: ["no changes"])

    def test_pm_cfg_absent(self):  # row RP1 (RT7): C, CFG S1; P_sd S1
        cells = self.c_cells(("CFG",), ("S1",)) + self.c_cells(("P_sd",), ("S1",))
        self.assertEqual([c.ident for c in cells], ["CFG.S1.C", "P_sd.S1.C"])
        self.run_class(cells, 1, lambda c: ["FAIL upgrade.config: .strict-delivery/config.yml: missing; "
                                            "run /strict-delivery:init"])

    def c_cell(self, ident, state):
        (cell,) = self.c_cells((ident,), (state,))
        return cell

    def test_pm_cfg_special(self):  # row RP2 (HR-CF2, HR-CF3): C, CFG S3, S7, S8, S9
        cells = self.c_cells(("CFG",), ("S3", "S7", "S8", "S9"))
        self.assertEqual(len(cells), 4)
        # The text is the 4c.1 text of a managed-planned path (domain :342; owner delegation, run 51): `_plan_config` reads
        # through `managed._inspect`, which answers a last component that is not a regular file with `_NOT_MANAGED`
        # (gates/lib/managed.py:38, :350-351), before `yamlsub` is reached; nothing is written; a FIFO and a socket are never opened
        # (an `lstat` decides), so the cell cannot block.
        self.run_class(cells, 1, lambda c: ["FAIL upgrade.config: .strict-delivery/config.yml: "
                                            "exists and is not framework-managed"], never_opened=True)
        # control of the recorder: the same slot as a regular file IS opened by the reader
        self.assertTrue(self.run_cell(self.c_cell("CFG", "S2"), c_hook_opens)["slot_opens"])

    def test_pm_cfg_symlink(self):  # row RP3 (HR-CF1): C, CFG S4, S5, S6; the link target (inside, outside, dangling) unchanged
        cells = self.c_cells(("CFG",), ("S4", "S5", "S6"))
        self.assertEqual(len(cells), 3)
        self.run_class(cells, 1, lambda c: ["FAIL upgrade.config: .strict-delivery/config.yml: is a symlink"])
        # byte- and mode-identical: ``problems`` compares the snapshots before and after; here the target is shown to be in them
        # (S4 moved the real file inside the repository, S5 outside it, S6 points at nothing), so the comparison is not empty
        for c in cells:
            with self.subTest(cell=c.ident, target="present"):
                res = self.result(c)
                self.assertEqual("zz-inside/CFG" in [row[0] for row in res["root1"]], c.state == "S4", c.ident)
                self.assertEqual("CFG" in [row[0] for row in res["out1"]], c.state == "S5", c.ident)

    def test_pm_cfg_parent(self):  # row RP4 (HR-CF4): C, P_sd S2, S4, S5, S6, S7, S8, S9
        cells = self.c_cells(("P_sd",), ("S2", "S4", "S5", "S6", "S7", "S8", "S9"))
        self.assertEqual(len(cells), 7)
        # refused with the 4c.1 text of a parent that is no directory (domain :342, :834 for the same parents), whatever it is
        # (a file, a link to a directory inside or outside, a dangling link, a FIFO, a socket, a character device)
        self.run_class(cells, 1, lambda c: ["FAIL upgrade.config: .strict-delivery/config.yml: "
                                            "parent .strict-delivery is not a directory"])

    # ------------------------------------------------------------------------------------------------ G2b: records
    def test_pm_record_special(self):  # row RP5 (HR-RC2, HR-RC3, MG19): C, REC, FMR and CTX S3, S7, S8, S9
        # CTX (F-20261216-yf2s): the role table reads the file at `paths.context` "listed and read as REC" (domain :799); the
        # row names REC and FMR only. `{path: context}` is listed by `lexists` (schema.py:836-840), so the same text applies.
        cells = self.c_cells(("REC", "FMR", "CTX"), ("S3", "S7", "S8", "S9"))
        self.assertEqual(len(cells), 12)
        # `files_of` lists the entry (a glob's last segment matches any type, schema.py:817-818, :865-868) and upgrade
        # refuses it with the reason of `managed._inspect` for a non-regular last component, `_NOT_MANAGED` (managed.py:38,
        # :350-351), as `upgrade.migrate.<file>` (domain :826, :342); never opened, nothing written
        self.run_class(cells, 1, lambda c: ["FAIL upgrade.migrate.%s: exists and is not framework-managed" % c.slot.path],
                       never_opened=True)

    def test_pm_record_symlink(self):  # row RP6 (HR-RC1): C, REC, FMR, CTX S4, S5, S6; the target unchanged
        cells = self.c_cells(("REC", "FMR", "CTX"), ("S4", "S5", "S6"))
        self.assertEqual(len(cells), 9)
        # the reason of `managed._inspect` for a symlinked last component (managed.py:348-349; domain :827, :353), refused
        # before any open, never written through; ``problems`` compares the trees before and after, including the outside one
        self.run_class(cells, 1, lambda c: ["FAIL upgrade.migrate.%s: is a symlink" % c.slot.path], never_opened=True)
        for c in cells:  # the real object is in one of the trees (S4 inside the repository, S5 outside), so the comparison is not empty
            with self.subTest(cell=c.ident, target="present"):
                res = self.result(c, c_hook_opens)
                self.assertEqual("zz-inside/" + c.slot.ident in [row[0] for row in res["root1"]], c.state == "S4", c.ident)
                self.assertEqual(c.slot.ident in [row[0] for row in res["out1"]], c.state == "S5", c.ident)

    def test_pm_record_absent(self):  # row RP7 (MG25, E9): C, REC, FMR, CTX S1
        cells = self.c_cells(("REC", "FMR", "CTX"), ("S1",))
        self.assertEqual([c.ident for c in cells], ["REC.S1.C", "FMR.S1.C", "CTX.S1.C"])
        self.run_class(cells, 0, lambda c: ["no changes"])  # an absent file is not listed: no action, no line

    def test_pm_record_parent(self):  # row RP8 (HR-RC4, MG19, E9): C, P_state, P_dec, P_plans, P_plandir S2, S4-S9; S1
        parents = ("P_state", "P_dec", "P_plans", "P_plandir")
        every = other_than_baseline(parents)
        with self.subTest(check="every-count"):
            self.assertEqual(len(every), 28)
        # QC (F-20261216-amtt; owner answer Q-CFG55-1 (a), 2026-12-16: the shipped behaviour stands, RP8 is corrected to D-Q4):
        # P_plandir S2, S7, S8, S9 (a file, a FIFO, a socket, a character device where the plan directory is) are skipped: the
        # glob `*/handoff.md` skips an entry of its non-last segment that is no directory (decision D-Q4, schema.py:879-881,
        # :890-891 `_real_directories`), so `plan` exits 0 and prints `no changes` (a symlink, S4-S6, is refused: RP8's cells).
        skipped = [c for c in other_than_baseline(("P_plandir",)) if c.state not in ("S4", "S5", "S6")]
        with self.subTest(check="qc-ids"):
            self.assertEqual(sorted(c.ident for c in skipped),
                             ["P_plandir.S2.C", "P_plandir.S7.C", "P_plandir.S8.C", "P_plandir.S9.C"])
        self.run_class(skipped, 0, lambda c: ["no changes"])
        skipped_ids = {c.ident for c in skipped}
        cells = [c for c in every if c.ident not in skipped_ids]
        self.assertEqual(len(cells), 24)
        # `LayoutError(rel, reason)` of `schema.entries_of`, printed `FAIL upgrade.migrate.<rel>: <reason>` with ``rel`` the
        # component at fault: a symlink (schema.py:853-854, :888-889) and anything that is no directory (schema.py:855-856)

        def lines(c):
            reason = ("is a symlink; directories must be real directories" if c.state in ("S4", "S5", "S6")
                      else "is not a directory")
            return ["FAIL upgrade.migrate.%s: %s" % (c.slot.path, reason)]
        self.run_class(cells, 1, lines)
        absent = self.c_cells(parents, ("S1",))
        self.assertEqual(len(absent), 4)
        self.run_class(absent, 0, lambda c: ["no changes"])  # an absent directory lists nothing

    # ------------------------------------------------------------------------------------------------- G2b: blocks
    def test_pm_block_absent(self):  # row RP9 (plan :4848 "inserting a missing block", BK rows): C, CLM and GI S1
        cells = self.c_cells(("CLM", "GI"), ("S1",))
        self.assertEqual([c.ident for c in cells], ["CLM.S1.C", "GI.S1.C"])
        # a new file: the whole block as one added hunk (`_diff_text`, init.py:1326-1334; domain :240 PO2); the block text is
        # the fixture's (`tu.claude_block()`, `tu.ignore_block()`, equal to the render, domain notation GOOD_CB/GOOD_GB)
        text = {"CLM": tu.claude_block(), "GI": tu.ignore_block()}
        self.run_class(cells, 0, lambda c: new_file_diff(c.slot.path, text[c.slot.ident]).splitlines())

    def test_pm_block_special(self):  # row RP10 (HR-CB2, HR-CB3, E5): C, CLM, GI S3, S7, S8, S9
        cells = self.c_cells(("CLM", "GI"), ("S3", "S7", "S8", "S9"))
        self.assertEqual(len(cells), 8)
        # one conflict line per path (`managed.plan`, managed.py:421-423, `_NOT_MANAGED` managed.py:38), never opened
        self.run_class(cells, 1, lambda c: ["FAIL upgrade.conflict: %s: exists and is not framework-managed" % c.slot.path],
                       never_opened=True)

    def test_pm_block_symlink(self):  # row RP11 (HR-CB1): C, CLM, GI S4, S5, S6
        cells = self.c_cells(("CLM", "GI"), ("S4", "S5", "S6"))
        self.assertEqual(len(cells), 6)
        self.run_class(cells, 1, lambda c: ["FAIL upgrade.conflict: %s: is a symlink" % c.slot.path], never_opened=True)

    # ---------------------------------------------------------------------------------------------- G2b: the workflow
    def test_pm_workflow_states(self):  # row RP12 (CI14, HR-WF1, HR-WF2, HR-WF3): C, WF S1; S3, S7, S8, S9; S4, S5, S6
        (absent,) = self.c_cells(("WF",), ("S1",))
        created = new_file_diff(WF, tu.workflow("v" + tu.PV)).splitlines()  # the fixture workflow, equal to the render (WF_OK)
        self.run_class([absent], 0, lambda c: created, flags=("--ci", "yes"))  # created under --ci yes
        self.run_class([absent], 0, lambda c: ["no changes"])  # no action with the flag omitted
        self.run_class([absent], 0, lambda c: ["no changes"], flags=("--ci", "no"))  # CI14: no action, no note
        special = self.c_cells(("WF",), ("S3", "S7", "S8", "S9"))
        links = self.c_cells(("WF",), ("S4", "S5", "S6"))
        self.assertEqual((len(special), len(links)), (4, 3))
        for flags in (("--ci", "yes"), ("--ci", "no")):  # --ci no removes nothing: the plan prints no `remove` line
            self.run_class(special, 1, lambda c: ["FAIL upgrade.conflict: %s: exists and is not framework-managed" % WF],
                           flags=flags, never_opened=True)
            self.run_class(links, 1, lambda c: ["FAIL upgrade.conflict: %s: is a symlink" % WF], flags=flags,
                           never_opened=True)
        # QA (F-20261216-4ham; owner answer Q-CFG55-1 (a), 2026-12-16: the shipped behaviour stands and HR-WF1 is corrected to
        # CI8 "omitted, foreign: untouched, byte-identical; no note"): with `--ci` omitted a workflow that is no text file (a
        # directory, a link, a FIFO, a socket, a character device) is left alone: `plan` exits 0 and prints `no changes`
        # (upgrade.py:576-577 drops the conflict of a path when `--ci` is omitted); nothing is written, never opened.
        qa = other_than_baseline(("WF", "P_gh", "P_wf"))
        with self.subTest(check="qa-count"):
            self.assertEqual(len(qa), 21)  # 7 + 7 + 7: WF S3-S9; P_gh and P_wf S2, S4-S9 (test_pm_workflow_parent runs the 14)
        self.assertEqual(sorted(c.ident for c in special + links), sorted(c.ident for c in qa if c.slot.ident == "WF"))
        self.run_class(special, 0, lambda c: ["no changes"], never_opened=True)
        self.run_class(links, 0, lambda c: ["no changes"], never_opened=True)

    def test_pm_workflow_parent(self):  # row RP13 (HR-WF4): C, P_gh, P_wf S2, S4-S9; S1
        parents = ("P_gh", "P_wf")
        cells = self.c_cells(parents, ("S2", "S4", "S5", "S6", "S7", "S8", "S9"))
        self.assertEqual(len(cells), 14)
        for flags in (("--ci", "yes"), ("--ci", "no")):  # a write (yes) and a removal (no) both refused, nothing outside R touched
            self.run_class(cells, 1, lambda c: ["FAIL upgrade.conflict: %s: parent %s is not a directory" % (WF, c.slot.path)],
                           flags=flags)
        # QA (F-20261216-4ham; owner answer Q-CFG55-1 (a): HR-WF4 is corrected, one rule with the workflow itself, CI8): with
        # `--ci` omitted a parent of the workflow that is no directory leaves the workflow alone: `no changes`, exit 0, nothing
        # written (upgrade.py:576-577 drops the conflict when `--ci` is omitted). The 14 cells are the generator's, less WF's 7.
        qa = other_than_baseline(("WF", "P_gh", "P_wf"))
        self.assertEqual(sorted(c.ident for c in cells), sorted(c.ident for c in qa if c.slot.ident in parents))
        self.run_class(cells, 0, lambda c: ["no changes"])
        absent = self.c_cells(parents, ("S1",))
        self.assertEqual(len(absent), 2)
        created = new_file_diff(WF, tu.workflow("v" + tu.PV)).splitlines()  # the write creates the parents (managed._write create=True)
        self.run_class(absent, 0, lambda c: created, flags=("--ci", "yes"))
        self.run_class(absent, 0, lambda c: ["no changes"], flags=("--ci", "no"))

    # ------------------------------------------------------------------------------------------------ G2c: the hooks
    def hook_lines(self, cell, kind, other=False):
        """The hand-written plan line of the hook shim slot of ``cell`` (``other``: the other one of the two names), as
        ``hook <path>`` (an install, CD8 and HK4) or ``remove <path>`` (HK9), the path the repository's own ``.git/hooks``."""
        name = os.path.basename(cell.slot.path)
        if other:
            name = {"pre-commit": "pre-push", "pre-push": "pre-commit"}[name]
        return ["%s <R>/.git/hooks/%s" % (kind, name)]

    def test_pm_hook_states(self):  # row RP14 (HR-HK1, HR-HK2, HR-HK3, HK10, E6): C, HK1, HK2 S1; S3; S4, S5, S6; S7, S8, S9
        absent = self.c_cells(("HK1", "HK2"), ("S1",))
        foreign = self.c_cells(("HK1", "HK2"), ("S3", "S4", "S5", "S6", "S7", "S8", "S9"))
        self.assertEqual((len(absent), len(foreign)), (2, 14))
        # S1: one shim is absent and the other is current. `--hooks yes` writes the absent one (one `hook <path>` line, HK4,
        # HK6); omitted, the current one counts as installed, so the absent one is completed (HK4); `--hooks no` removes the
        # shim that is there (HK9: one `remove <path>` line); with both absent HK12 says no action, which no cell here is.
        self.run_class(absent, 0, lambda c: self.hook_lines(c, "hook"), flags=("--hooks", "yes"))
        self.run_class(absent, 0, lambda c: self.hook_lines(c, "hook"))
        self.run_class(absent, 0, lambda c: self.hook_lines(c, "remove", other=True), flags=("--hooks", "no"))
        # a directory, a link (inside, outside, dangling), a FIFO, a socket, a character device: `githooks._state` answers
        # `foreign` for a last component that is no regular file (githooks.py:81-82), the conflict is the `install` text
        # `githooks.<name>: foreign` (githooks.py:143; HK7, HK10) as `upgrade.conflict` (PO6), nothing written, nothing
        # removed, the link target unchanged (``problems`` compares the trees, the outside one included), the other shim stays
        for flags in (("--hooks", "yes"), ("--hooks", "no")):
            for sub in ("plan", "apply"):
                self.run_class(foreign, 1, lambda c: ["FAIL upgrade.conflict: githooks.%s: foreign" % os.path.basename(c.slot.path)],
                               flags=flags, sub=sub)
        for c in foreign:  # the real object is in one of the trees (S4 inside the repository, S5 outside), so the comparison is not empty
            with self.subTest(cell=c.ident, target="present"):
                res = self.result(c, None, "plan", ("--hooks", "yes"))
                self.assertEqual("zz-inside/" + c.slot.ident in [row[0] for row in res["root1"]], c.state == "S4", c.ident)
                self.assertEqual(c.slot.ident in [row[0] for row in res["out1"]], c.state == "S5", c.ident)

    def test_pm_hooks_dir_states(self):  # row RP15 (HK15, CD17, HR-HK4, HR-HK7): C, P_hooks S1; S2, S4, S5, S6, S7, S8, S9
        (absent,) = self.c_cells(("P_hooks",), ("S1",))
        bad = self.c_cells(("P_hooks",), ("S2", "S4", "S5", "S6", "S7", "S8", "S9"))
        self.assertEqual(len(bad), 7)
        # S1: the hooks directory is created by the install (`os.makedirs`, githooks.py:149; HK15): the plan names both shims
        both = ["hook <R>/.git/hooks/pre-commit", "hook <R>/.git/hooks/pre-push"]
        self.run_class([absent], 0, lambda c: both, flags=("--hooks", "yes"))
        self.run_class([absent], 0, lambda c: ["no changes"])  # omitted: nothing installed, no action
        self.run_class([absent], 0, lambda c: ["no changes"], flags=("--hooks", "no"))  # HK12
        res = self.run_cell(absent, None, "apply", ("--hooks", "yes"))
        self.assertEqual((res["exc"], res["hang"], res["code"]), (None, False, 0), res["out"])
        shims = {row[0]: row[1] for row in res["root1"] if row[0].startswith(".git/hooks/pre-")}
        self.assertEqual(sorted(shims), [".git/hooks/pre-commit", ".git/hooks/pre-push"])  # created below the new directory
        self.assertEqual({stat.S_IMODE(m) for m in shims.values()}, {0o755})
        # a hooks directory that is a file, a link (inside, outside, dangling), a FIFO, a socket, a character device
        # (HK15, CD17, HR-HK4): the conflict `<dir>: exists and is not a directory`, `--hooks yes` and `--hooks no`, nothing
        # written or removed
        for flags in (("--hooks", "yes"), ("--hooks", "no")):
            for sub in ("plan", "apply"):
                self.run_class(bad, 1, lambda c: ["FAIL upgrade.conflict: <R>/.git/hooks: exists and is not a directory"],
                               flags=flags, sub=sub)
        # QB (F-20261216-ty7u; owner answer Q-CFG55-1 (a), 2026-12-16: the shipped behaviour stands and HR-HK4 is corrected, one
        # rule with QA): with `--hooks` omitted no shim counts as installed in a hooks directory that is no directory, so
        # nothing is planned: `no changes`, exit 0, nothing written (upgrade.py:618-628: `states` holds the safe directories
        # only, so `installed` is false, and the conflict `exists and is not a directory` of :627-628 is reached only for
        # `--hooks yes` or an installed shim; `--hooks no` has its own conflict, :637-639).
        qb = other_than_baseline(("P_hooks",))
        with self.subTest(check="qb-count"):
            self.assertEqual(len(qb), 7)
        self.assertEqual(sorted(c.ident for c in qb), sorted(c.ident for c in bad))
        self.run_class(bad, 0, lambda c: ["no changes"])

    # -------------------------------------------------------------------------------------------- G2c: the framework
    def test_pm_plugin_states(self):  # row RP16 (HR-FW1, CI18): C, PJ S1, S3, S6, S7, S8, S9; P_cp S1, S2, S6, S7, S8, S9
        pj = self.c_cells(("PJ",), ("S1", "S3", "S6", "S7", "S8", "S9"))
        cp = self.c_cells(("P_cp",), ("S1", "S2", "S6", "S7", "S8", "S9"))
        self.assertEqual((len(pj), len(cp)), (6, 6))
        # plugin.py:83-90: `os.stat` follows the path; a last component that is no regular file is `is not a regular file`;
        # an `OSError` from the `stat` (absent, dangling: ENOENT; below a file, FIFO, socket or device: ENOTDIR) is
        # `cannot be read (<type name of the error>)`; GateError `<MANIFEST>: <reason>` as `upgrade.input`
        refused = {"S3": "is not a regular file", "S7": "is not a regular file", "S8": "is not a regular file",
                   "S9": "is not a regular file", "S1": "cannot be read (FileNotFoundError)",
                   "S6": "cannot be read (FileNotFoundError)", "S2": "cannot be read (NotADirectoryError)"}

        def lines(c):
            reason = refused[c.state]
            if c.slot.ident == "P_cp" and c.state in ("S7", "S8", "S9"):
                reason = "cannot be read (NotADirectoryError)"  # `<file-like object>/plugin.json`: ENOTDIR
            return ["FAIL upgrade.input: .claude-plugin/plugin.json: " + reason]
        self.run_class(pj + cp, 1, lines)

    def test_pm_plugin_symlink(self):  # row RP17 (OQ-R7 (a), domain :982): C, PJ S4, S5; P_cp S4, S5
        cells = self.c_cells(("PJ", "P_cp"), ("S4", "S5"))
        self.assertEqual(len(cells), 4)
        # `plugin.py` follows a symlinked `plugin.json` and a symlinked `.claude-plugin` (plugin.py:72, :83): the plan is the
        # control's `no changes`; the link is followed, so an access that lands on its target is the verdict, not a violation
        self.run_class(cells, 0, lambda c: ["no changes"], follow=True)
        for c in cells:
            with self.subTest(cell=c.ident, followed=True):
                self.assertTrue(self.result(c)["reached"], c.ident)  # the spy saw the read go through the link

    # ----------------------------------------------------------------------------------------------- G2c: name states
    def name_cells(self, slot_ids):
        return [c for c in cells_of("C") if c.slot.ident in slot_ids and c.state in NAMES]

    def build_name_cell(self, c):
        """A fresh context with the name state of ``c`` set. A name on disk that is not UTF-8 is refused by some file systems
        (APFS: ``EILSEQ``): the one errno that skips is that one, for a slot of ``ON_DISK_NAMES``, with ``eilseq_reason``; any
        other error fails the cell."""
        ctx = self.build()
        try:
            self.set_state(c, ctx, c.state)
        except OSError as e:
            if not (e.errno == errno.EILSEQ and c.slot.ident in ON_DISK_NAMES):
                raise
            self.skipTest(eilseq_reason(c))
        return ctx

    def test_pm_name_states(self):  # row NS: the N1/N2 setter
        cells = [c for c in cells_of("C") if c.state in NAMES]
        self.assertEqual(len(cells), 14)
        self.assertEqual({c.slot.ident for c in cells}, set(NAME_SLOTS))
        self.assertEqual(sorted(c.ident for c in cells),
                         sorted("%s.%s.C" % (s, n) for s in NAME_SLOTS for n in NAMES))  # 7 slots x 2
        self.assertEqual(len(not_reached()), 24)  # the 12 fixed-name slots x 2 stay in `not_reached()`
        self.assertEqual(sorted(not_reached()), sorted("%s.%s.C" % (s.ident, n) for s in SLOTS if not s.variable for n in NAMES))
        self.assertEqual(set(not_reached()) & {c.ident for c in cells}, set())
        for c in cells:
            with self.subTest(cell=c.ident):
                ctx = self.build_name_cell(c)
                if c.slot.ident in CONFIG_NAME_KEYS:
                    with OPEN_IO(os.path.join(ctx.root, CFG), "rb") as fh:
                        want = b'\n  ' + CONFIG_NAME_KEYS[c.slot.ident].encode("ascii") + b': "x'
                        self.assertIn(want + (b"\xff" if c.state == NAMES[0] else b"\\udcff") + b'"\n', fh.read())
                elif c.slot.ident == "P_hooks":
                    with OPEN_IO(os.path.join(ctx.root, ".git", "config"), "rb") as fh:
                        self.assertIn(b"\thooksPath = x" + (b"\xff" if c.state == NAMES[0] else b"\xed\xb3\xbf") + b"\n", fh.read())
                else:  # a name on disk (where the file system takes it): some name in the listing holds the byte 0xff or 0xe9
                    top = os.path.dirname(os.path.join(ctx.root, DEC if c.slot.ident == "REC" else PLANDIR))
                    names = os.listdir(os.fsencode(top))
                    self.assertTrue(any(b"\xff" in n or b"\xe9" in n for n in names), names)
        for ident in sorted(s.ident for s in SLOTS if not s.variable):  # any other slot: a named error
            for n in NAMES:
                with self.subTest(slot=ident, name=n):
                    with self.assertRaises(NameStateError):
                        self.set_state(Cell(BY_ID[ident], n, "C"), self.build(), n)

    # The names on disk (REC, FMR, P_plandir) are not buildable where the file system refuses non-UTF-8 names (EILSEQ, macOS):
    # their 6 cells are pinned in test_pm_names_on_disk (named skip on EILSEQ) and stay out of the C digest.

    def config_name_text(self, c):
        """The refusal of a ``paths`` value that is a name state (a name held by the config), as the hand text of its state.
        N1 (the raw byte 0xff): ``_plan_config`` reads the config through ``managed._inspect`` (upgrade.py:218-224), which
        answers bytes that do not decode with ``_NOT_MANAGED`` (managed.py:383-386, :38), the 4c.1 text of domain :342 and
        HR-CB6, printed as ``<path>: <reason>`` (upgrade.py:223-224); this is the wording of run 55's decision (C161 item 1,
        the RP2 precedent of run 51), the behaviour (refused, exit 1, nothing written) is the row's. N2 (the escape text
        ``\\udcff``) on line 5 (the 5th line of the file once the ``paths`` block is appended after the template's 3 keys):
        ``yamlsub`` ``surrogate \\u escape is not supported`` (yamlsub.py:120) behind the file name (yamlsub.py:583,
        ``load_bytes``) and with ``(line 5)`` (config.py:389); ``safe_text`` doubles the backslash."""
        if c.state == NAMES[0]:
            return ["FAIL upgrade.config: .strict-delivery/config.yml: exists and is not framework-managed"]
        return ["FAIL upgrade.config: .strict-delivery/config.yml: surrogate \\\\u escape is not supported (line 5)"]

    def test_pm_names_records(self):  # row RP18 (HR-RC6, MG16, HR-RC7): P_dec, P_plans N1 and N2
        # P_dec and P_plans name a directory by a `paths` value: that value is checked as text when the config is read, before
        # any directory is listed, so the refusal is the config's (the same text as CTX), not a store or schema name error.
        # REC, FMR and P_plandir are names on disk: test_pm_names_on_disk.
        cells = self.name_cells(("P_dec", "P_plans"))
        self.assertEqual(len(cells), 4)
        for c in shuffled(cells):
            with self.subTest(cell=c.ident):
                self.assertEqual(self.problems(c, 1, self.config_name_text(c)), [], c.ident)

    def test_pm_names_context(self):  # row RP19 (HR-RC7, E7): C, CTX N1 and N2
        cells = self.name_cells(("CTX",))
        self.assertEqual(len(cells), 2)
        for c in shuffled(cells):
            with self.subTest(cell=c.ident):
                self.assertEqual(self.problems(c, 1, self.config_name_text(c)), [], c.ident)

    def test_pm_names_hooks_path(self):  # row RP20 (OQ-R6 (a), domain :981): C, P_hooks N1, N2 (the `core.hooksPath` value)
        cells = self.name_cells(("P_hooks",))
        self.assertEqual(len(cells), 2)
        # `gitinfo.hooks_dir` reads `git rev-parse --git-path hooks` through `_text` (gitinfo.py:457, :80): the text as it stands,
        # `git <what> gave output that is not valid UTF-8`, as `FAIL upgrade.input`
        self.run_class(cells, 1, lambda c: ["FAIL upgrade.input: git rev-parse --git-path hooks gave output that is not valid UTF-8"])

    # ------------------------------------------------------------------------------- the names on disk (QD, QG)
    def test_pm_names_on_disk(self):  # row RP18-D (QD, F-20261216-af9u): REC, FMR, P_plandir N1 and N2 (names on disk)
        # QD (owner answer Q-CFG55-1 (a), 2026-12-16: the shipped behaviour stands and RP18 is corrected): `upgrade` does not
        # report a record or plan directory name: a current-tag record gives no migration row (`_record_row` returns None,
        # upgrade.py:347-348) and `upgrade` never calls `store_errors`, so `plan` exits 0 and prints `no changes`, nothing
        # written (the invariants of ``problems``: no traceback, no hang, no write, no access outside the sandbox). Where the
        # file system refuses the name (EILSEQ, macOS) the cell is a named skip (``run_class``); the ubuntu CI cells run them.
        # Out of the C digest, which holds the cells this machine can build.
        cells = [c for c in cells_of("C") if c.state in NAMES and c.slot.ident in ON_DISK_NAMES]
        self.assertEqual(sorted(c.ident for c in cells), [
            "FMR.N1_non_utf8.C", "FMR.N2_lone_surrogate.C", "P_plandir.N1_non_utf8.C", "P_plandir.N2_lone_surrogate.C",
            "REC.N1_non_utf8.C", "REC.N2_lone_surrogate.C"])
        self.run_class(cells, 0, lambda c: ["no changes"], hook=c_hook_names)

    def gates_check(self, gate, root):
        """``python3 -m gates check <gate> --root <root>`` in process: ``(exit code, the lines that are not PASS)``; nothing
        on stderr."""
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = gates_main.main(["check", gate, "--root", root])
        self.assertEqual(err.getvalue(), "")
        return code, [ln for ln in out.getvalue().splitlines() if not ln.startswith("PASS ")]

    def test_pm_names_on_disk_gates_check(self):  # row QG (F-20261216-af9u): a record name on disk x `gates check`
        # The 6 on-disk name cells x the checks of `python3 -m gates check` that read the store and the plan directories
        # (task-4e.1 child G, fix round 2 part X1b). By reading (gates/lib/store.py:34-35, :122-124, :222-233; gates/lib/schema.py:
        # 861-868; gates/tools/index.py:40-52, :176-205) a record that is listed and whose file name differs from its id is
        # reported by the store (`decisions` and `index`), and no check reports a plan directory whose name is not a slug: the
        # glob `*/handoff.md` matches any name, and `_tree_handoffs` keys the handoff by the folder name. So the 2 REC cells are
        # pinned here and the 4 cells of FMR and P_plandir (the same rename of the plan directory) are an unrelated finding,
        # pinned nowhere. The hand lines: `decisions.<category>.<suffix>` (gate_decisions.py:104-106, store_errors suffix
        # `name.<file>`: store.py:232-233; base_errors suffix `deleted.<id>`: store.py:319-320, because the cell renames the
        # committed record); `index.render` (gate_index.py:61, tools/index.py:49-51); `safe_text` shows a byte that is no
        # UTF-8 as `\udcXX` (result.py:33-55). On macOS the 2 cells are named skips; the third cell has a name that is
        # valid UTF-8 (`...k3f9X.yml`, shown as is) and runs everywhere, so the hand lines are compared with the real checks here.
        recs = [c for c in cells_of("C") if c.state in NAMES and c.slot.ident == "REC"]
        with self.subTest(check="rec-ids"):
            self.assertEqual(sorted(c.ident for c in recs), ["REC.N1_non_utf8.C", "REC.N2_lone_surrogate.C"])
        shown = {NAMES[0]: "\\udce9", NAMES[1]: "\\udcff"}
        directory = ".strict-delivery/state/decisions"
        record = "DEC-20261031-k3f9"

        def check(root, mark):
            reason = "file name %s%s.yml differs from the record id %s" % (record, mark, record)
            with self.subTest(gate="decisions"):
                self.assertEqual(self.gates_check("decisions", root), (1, [
                    "FAIL decisions.store.name.%s/%s%s.yml: %s" % (directory, record, mark, reason),
                    "FAIL decisions.base.deleted.%s: %s/%s.yml exists on main; records on the base branch are never deleted"
                    % (record, directory, record)]))
            with self.subTest(gate="index"):
                self.assertEqual(self.gates_check("index", root), (1, [
                    "FAIL index.render: %s/%s%s.yml: %s" % (directory, record, mark, reason)]))
        for c in shuffled(recs):
            with self.subTest(cell=c.ident):
                check(self.build_name_cell(c).root, shown[c.state])
        with self.subTest(cell="stand-in"):
            ctx = self.build()
            os.rename(os.path.join(ctx.root, DEC), os.path.join(ctx.root, directory, record + "X.yml"))
            check(ctx.root, "X")

    def test_pm_eilseq_skips_named(self):  # row T5 (F-20261216-t5vy): the three skip sites x the on-disk name cells
        # The three sites (`test_pm_name_states` and `test_pm_names_on_disk_gates_check` through ``build_name_cell``,
        # `test_pm_names_on_disk` through ``run_class``) are run under a `unittest.TestResult` on a file system that refuses
        # every name that is not UTF-8 (``os.rename`` raises ``EILSEQ`` as APFS does, whatever this machine's file system is),
        # so a silent `continue` in place of any skip shows as too few skips.
        cells = [c for c in cells_of("C") if c.state in NAMES and c.slot.ident in ON_DISK_NAMES]
        self.assertEqual(len(cells), 6)
        sites = {"test_pm_name_states": cells, "test_pm_names_on_disk": cells,
                 "test_pm_names_on_disk_gates_check": [c for c in cells if c.slot.ident == "REC"]}
        real_rename = os.rename

        def refusing(src, dst, *a, **kw):
            try:
                os.fsencode(dst).decode("utf-8")
            except UnicodeDecodeError:
                refused = True
            else:
                refused = False
            if refused:
                raise OSError(errno.EILSEQ, os.strerror(errno.EILSEQ), os.fsdecode(dst))
            return real_rename(src, dst, *a, **kw)
        for site, skipped in sites.items():
            with self.subTest(site=site):
                with mock.patch.dict(_RESULTS, clear=True), mock.patch.object(os, "rename", refusing):
                    result = unittest.TestResult()
                    type(self)(site).run(result)
                self.assertEqual((result.errors, result.failures), ([], []))
                self.assertEqual(sorted(reason for _, reason in result.skipped), sorted(eilseq_reason(c) for c in skipped))
        for c in cells:  # the reason names the cell and the errno
            self.assertTrue(eilseq_reason(c).startswith(c.ident + ": ") and "(EILSEQ)" in eilseq_reason(c), c.ident)

    # --------------------------------------------------------------------------------------------------- G2c: the digest
    def test_pm_matrix_digest(self):  # row DG: sha256 of the sorted `cell-id=outcome` lines of the C cells this module runs
        cells = [c for c in cells_of("C") if not (c.state in NAMES and c.slot.ident in ON_DISK_NAMES)]
        self.assertEqual(len(cells), 179)  # 185 less the 6 names on disk (test_pm_names_on_disk)
        lines = sorted("%s=%s" % (c.ident, outcome(self.result(c))) for c in cells)
        d = hashlib.sha256("\n".join(lines).encode("utf-8")).hexdigest()[:16]
        sys.stderr.write("path matrix C outcome digest %s over %d cells\n" % (d, len(cells)))
        # The literal is the value printed by a run in which every verdict test of this module was green (the cells' outcomes
        # are the ones those tests judge; the default-flag runs of the hook cells are the unflagged `plan`): in that run (only
        # this assertion and test_pm_w01_digests failed, with this literal zero) both interpreters printed `007b935d58bdece8
        # over 179 cells` (/private/tmp/claude-501/c166.fEz9Hm/run1.out lines 3 and 168). `outcome` replaces every operating-system
        # error text by a token (F-20261216-xb4f); no C outcome holds one, so the value did not change (`007b935d58bdece8` again, both
        # interpreters: /private/tmp/claude-501/c176.8CNXhX/run1.out lines 3 and 185). The 21 + 7 + 4 cells of QA, QB and QC
        # (Q-CFG55-1) print `0|no changes|err=|hang=0|exc=None`, each pinned by its own row test and inside this digest, whose
        # cell set did not change in part X1b.
        self.assertEqual(d, "007b935d58bdece8")

    # ------------------------------------------------------------------------------ operating-system error texts (xb4f)
    def test_pm_digest_masks_os_error_text(self):  # row DG-E: every errno text x 3 places an outcome holds it
        # An outcome that holds ``os.strerror(n)`` hashes the same as one that holds the token (the rule of ``outcome``), for n
        # over every errno of this machine and a text in a printed line, in stderr and in a traceback line.
        shapes = {
            "out": (lambda t, n: {"out": "FAIL upgrade.x: cannot read (%s)\n" % t, "err": "", "exc": None},
                    lambda n: "1|FAIL upgrade.x: cannot read (<os-error-text>)|err=|hang=0|exc=None"),
            "err": (lambda t, n: {"out": "", "err": "%s\n" % t, "exc": None},
                    lambda n: "1||err=<os-error-text>\n|hang=0|exc=None"),
            "exc": (lambda t, n: {"out": "", "err": "", "exc": "OSError: [Errno %d] %s: 'p'" % (n, t)},
                    lambda n: "1||err=|hang=0|exc=OSError: [Errno %d] <os-error-text>: 'p'" % n),
        }
        cells = [(name, n, shape) for n in sorted(errno.errorcode) for name, shape in sorted(shapes.items())]
        self.assertEqual(len(cells), 3 * len(errno.errorcode))
        for name, n, (build_res, want) in cells:
            with self.subTest(errno=errno.errorcode[n], place=name):
                res = dict(build_res(os.strerror(n), n), code=1, hang=False, paths=[])
                self.assertEqual(outcome(res), want(n))
                other = dict(build_res("some other text", n), code=1, hang=False, paths=[])  # a text that is no errno text stays
                self.assertIn("some other text", outcome(other))

    def test_pm_digest_same_on_both_platforms(self):  # row DG-E: the macOS line and the Linux line of the one cell
        # W0 CFG.S8 (a socket swapped in): managed.py:367 prints ``cannot read (<strerror>)``, the text of macOS's EOPNOTSUPP or
        # Linux's ENXIO. Each machine masks the texts of its own table; the two lines hash alike after the token, and not before.
        line = "W0 CFG.S8.W0=1|FAIL upgrade.config: .strict-delivery/config.yml: cannot read (%s)|err=|hang=0|exc=None"

        def sha(text):
            return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]
        mac, linux = OPEN_SOCKET_TEXT["darwin"], OPEN_SOCKET_TEXT["linux"]
        self.assertNotEqual(sha(line % mac), sha(line % linux))
        self.assertEqual(sha(strerror_mask([mac])(line % mac)), sha(strerror_mask([linux])(line % linux)))
        prefix = mac.rsplit(" on ", 1)[0]  # a shorter text that is the start of the longer one (ENOTSUP's)
        self.assertNotEqual(prefix, mac)
        self.assertEqual(strerror_mask([prefix, mac])(line % mac), line % "<os-error-text>")  # the longest first
        key = "darwin" if sys.platform == "darwin" else "linux" if sys.platform.startswith("linux") else None
        if key is None:
            self.skipTest("no hand-written text of open(2) on a socket for %s" % sys.platform)
        # the hand-written map against this machine: macOS EOPNOTSUPP, Linux ENXIO
        self.assertEqual(OPEN_SOCKET_TEXT[key], os.strerror(errno.EOPNOTSUPP if key == "darwin" else errno.ENXIO))
        self.assertEqual(mask_strerror(line % OPEN_SOCKET_TEXT[key]), line % "<os-error-text>")

    def test_pm_no_hand_os_error_text(self):  # row HE: no string of this module holds an operating-system error text
        texts = sorted({os.strerror(n) for n in errno.errorcode})
        planted = "X = 'cannot read (%s)'\n" % os.strerror(errno.EACCES)  # the scan finds a text, and no docstring text
        self.assertEqual(os_error_texts_in(planted, texts), [(1, os.strerror(errno.EACCES))])
        self.assertEqual(os_error_texts_in('"""%s"""\n' % os.strerror(errno.EACCES), texts), [])
        with OPEN_IO(__file__, "rb") as fh:
            self.assertEqual(os_error_texts_in(fh.read().decode("utf-8"), texts), [])


if __name__ == "__main__":
    unittest.main()
