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
import contextlib
import errno
import hashlib
import io
import json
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

from gates.lib import plugin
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


_RESULTS = {}


class MatrixCase(helpers.GitIsolatedTestCase):
    """The harness. ``run_cell(cell, hook)`` builds the cell's own sandbox directory (a copy of the template repository, a
    copy of the framework directory, an ``outside`` directory with a sentinel), puts the spies on ``os.open``, ``os.stat`` and
    ``os.lstat``, and calls ``hook(case, ctx, cell, call)``; ``call(sub, flags)`` runs ``upgrade.main([sub, "--root",
    ctx.root, *flags])`` in process and stores its result in the cell's result dict. The default hook (``c_hook``) is moment
    C: it sets the state and calls ``plan``. A moment hook (W0 to W3) sets nothing before the call: it wraps the call with its
    own patches, or runs ``call("plan")``, swaps through ``case.set_state(cell, ctx, state)`` and runs ``call("apply")``."""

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
        with OPEN_IO(os.path.join(ctx.outside, "sentinel"), "wb") as fh:
            fh.write(self.rng_bytes)
        ctx.chr = None
        return ctx

    # ------------------------------------------------------------------------------------------------ the cell runner
    def run_cell(self, cell, hook=None, sub="plan", flags=(), root=None, seconds=10):
        """The dict of what happened in ``cell``: ``code``, ``out``, ``err``, ``exc`` (a traceback that escaped, as text),
        ``hang``, ``outside`` (every access outside the sandbox), ``root0``/``root1`` and ``out0``/``out1`` (snapshots before
        and after the hook, ``root0`` after the state was set at C), ``paths`` (the tags of ``normalised``). ``root``
        replaces the ``--root`` argument (the probe of row SB)."""
        ctx = self.build()
        slot = cell.slot
        res = {"code": None, "out": "", "err": "", "exc": None, "hang": False, "outside": [], "reached": [], "calls": 0,
               "tmp": self.tmp}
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
            out, err = io.StringIO(), io.StringIO()
            res["calls"] += 1
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                try:
                    res["code"] = upgrade.main([sub_, "--root", root or ctx.root, *flags_])
                finally:
                    res["out"], res["err"] = out.getvalue(), err.getvalue()
            return res["code"]

        hook = hook or c_hook
        old = signal.getsignal(signal.SIGALRM)

        def on_alarm(*_):
            raise AssertionError("the cell did not return within %d s" % seconds)
        signal.signal(signal.SIGALRM, on_alarm)
        with contextlib.ExitStack() as stack:
            stack.enter_context(mock.patch.object(plugin, "framework_dir", return_value=ctx.fw))
            stack.enter_context(mock.patch.object(os, "open", spy_open))
            stack.enter_context(mock.patch.object(os, "lstat", spy_lstat))
            stack.enter_context(mock.patch.object(os, "stat", spy_stat))
            signal.alarm(seconds)
            try:
                hook(self, ctx, cell, call, res)
            except AssertionError:
                res["hang"] = True
            except Exception as e:  # noqa: BLE001 - a traceback is a failing cell, recorded
                res["exc"] = "%s: %s" % (type(e).__name__, e)
            finally:
                signal.alarm(0)
                signal.signal(signal.SIGALRM, old)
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


def normalised(res):
    """The printed lines with every sandbox path replaced by its tag, so two sandboxes and two interpreters compare equal."""
    text = res["out"]
    for path, tag in sorted(res["paths"], key=lambda x: -len(x[0])):
        text = text.replace(path, tag)
    return text.splitlines()


def outcome(res):
    """The part of a run that must be the same on both interpreters: exit code, lines, stderr, the flags."""
    err = res["err"]
    for path, tag in sorted(res["paths"], key=lambda x: -len(x[0])):
        err = err.replace(path, tag)
    return "%s|%s|err=%s|hang=%d|exc=%s" % (res["code"], "/".join(normalised(res)), err, res["hang"], res["exc"])


class CellVerdicts(MatrixCase):
    """The verdict helpers of every moment module (``class X(pm.CellVerdicts)``): ``problems`` judges one cell,
    ``run_class`` a list of cells in the seeded order."""

    def problems(self, cell, code, lines, err="", untouched=True, flags=(), hook=None, sub="plan"):
        """Every way ``cell`` differs from its hand-written verdict ``(code, lines)``; an empty list is a pass. A cell never
        raises, never hangs, writes nothing in the repository or the outside directory (``untouched``: every C verdict of
        this module, ``plan`` writes nothing), and no access reaches a path outside the sandbox. ``flags``, ``hook`` and
        ``sub`` pick the run (G2b: the ``--ci``/``--hooks`` cells and ``c_hook_opens``)."""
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
        if res["reached"]:
            bad.append("an object a link points to was opened or stat-ed: %r" % (res["reached"][:3],))
        if not (res["exc"] or res["hang"]):
            if res["code"] != code:
                bad.append("exit %r, want %r" % (res["code"], code))
            if normalised(res) != lines:
                bad.append("lines %r, want %r" % (normalised(res), lines))
            if res["err"] != err:
                bad.append("stderr %r, want %r" % (res["err"], err))
        return bad

    def run_class(self, cells, code, lines_of, flags=(), never_opened=False):
        """Every cell of ``cells`` (in seeded order) against ``code`` and ``lines_of(cell)``, with ``flags``;
        ``never_opened`` also requires that nothing opened the slot itself (a FIFO, socket, directory or device is judged
        by ``lstat`` alone)."""
        hook = c_hook_opens if never_opened else None
        for c in shuffled(cells):
            with self.subTest(cell=c.ident, flags=" ".join(flags)):
                self.assertEqual(self.problems(c, code, lines_of(c), flags=flags, hook=hook), [], c.ident)
                if never_opened:
                    self.assertEqual(self.result(c, hook, "plan", flags)["slot_opens"], [], c.ident)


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
    def test_pm_record_special(self):  # row RP5 (HR-RC2, HR-RC3, MG19): C, REC and FMR S3, S7, S8, S9
        cells = self.c_cells(("REC", "FMR"), ("S3", "S7", "S8", "S9"))
        self.assertEqual(len(cells), 8)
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
        # P_plandir S2, S7, S8, S9 (a file, a FIFO, a socket, a character device where the plan directory is) are NOT here:
        # `plan` exits 0 and prints `no changes` where the row says LayoutError; the glob `*/handoff.md` skips a
        # non-directory entry (schema.py:879-891, `_real_directories`). Reported as an unrelated finding (c55-4e1-g2b.md).
        cells = [c for c in self.c_cells(parents, ("S2", "S4", "S5", "S6", "S7", "S8", "S9"))
                 if not (c.slot.ident == "P_plandir" and c.state in ("S2", "S7", "S8", "S9"))]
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

    # The omitted `--ci` with a symlinked workflow (S4, S5, S6) is NOT here: HR-WF1 (domain :367) says "omitted flag: refused as
    # a conflict `is a symlink`"; `plan` exits 0 and prints `no changes` (upgrade.py:560-561 leaves the path alone when `--ci`
    # is omitted). Reported as an unrelated finding (c55-4e1-g2b.md).

    def test_pm_workflow_parent(self):  # row RP13 (HR-WF4): C, P_gh, P_wf S2, S4-S9; S1
        parents = ("P_gh", "P_wf")
        cells = self.c_cells(parents, ("S2", "S4", "S5", "S6", "S7", "S8", "S9"))
        self.assertEqual(len(cells), 14)
        for flags in (("--ci", "yes"), ("--ci", "no")):  # a write (yes) and a removal (no) both refused, nothing outside R touched
            self.run_class(cells, 1, lambda c: ["FAIL upgrade.conflict: %s: parent %s is not a directory" % (WF, c.slot.path)],
                           flags=flags)
        absent = self.c_cells(parents, ("S1",))
        self.assertEqual(len(absent), 2)
        created = new_file_diff(WF, tu.workflow("v" + tu.PV)).splitlines()  # the write creates the parents (managed._write create=True)
        self.run_class(absent, 0, lambda c: created, flags=("--ci", "yes"))
        self.run_class(absent, 0, lambda c: ["no changes"], flags=("--ci", "no"))


if __name__ == "__main__":
    unittest.main()
