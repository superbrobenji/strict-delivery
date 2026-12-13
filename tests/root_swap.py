"""The root-refusal cells and seams the managed-write tests share (F-20261213-ccj8, -p2ju, -x5xp, -ckxr): the product of
how the root of a managed write is refused, the caller that makes the write, the moment of the write, the swap that makes
a root so at that moment, and a writer that lets a FIFO open return. A plain module, no test in it; every path it creates
lies below the sandbox directory the caller passes, and it refuses (``ValueError``, ``TypeError``) before it moves or
writes anything when the paths it is given are not so."""
import contextlib
import os
import stat
import tempfile
import threading
from unittest import mock

ROOT_KINDS = ("symlink-in", "symlink-out", "file", "fifo")  # what the root path is when the write opens it
DIR_FD = ("present", "absent")  # whether the platform has descriptor-relative calls (absent: ``os.supports_dir_fd`` emptied)
CALLERS = ("docmove", "init", "migrate")  # docmove.apply_moves, init apply (managed.apply), init's migrate step (init.py:1045)
MOMENTS = ("first", "later")  # the managed write the root is swapped before: the first one of the caller, or its second
WRITE_AT = {"first": 1, "later": 2}  # the 1-based number of that write among the caller's managed writes
FIXTURE_WRITES = {"docmove": 2, "init": 5, "migrate": 3}  # managed writes of each caller's test fixture
PINNED = (("docmove", "first"), ("init", "first"))  # the caller x moment pairs ``cells()`` already pins (F-20261213-ccj8)
# What each caller prints for a root refused by ``managed._write`` and for a platform without dir_fd; the whole line of
# the managed message each wraps is written here by hand from gates/lib/managed.py (:567, :578) and each caller's wrapper.
ROOT_MSG = "root: is a symbolic link or not a directory"
LACKS_MSG = "this platform lacks descriptor-relative file calls (open, mkdir, rename, stat, unlink)"


def _str(name: str, value) -> None:
    """The exact-type rule (stream-common :63): a ``str`` and nothing else, a subclass included."""
    if type(value) is not str:
        raise TypeError("%s must be a str, not %s" % (name, type(value).__name__))


def _below(path: str, base: str) -> bool:
    """``path`` resolves strictly below ``base`` (after ``realpath``): not equal to it, not above it, not beside it."""
    real, top = os.path.realpath(path), os.path.realpath(base)
    return real != top and os.path.commonpath([real, top]) == top


def unbuildable(kind: str):
    """The reason a root kind cannot be built on this platform, or ``None``."""
    _str("kind", kind)
    if kind == "fifo" and not hasattr(os, "mkfifo"):
        return "this platform has no os.mkfifo"
    if kind.startswith("symlink") and not hasattr(os, "symlink"):
        return "this platform has no os.symlink"
    return None


def cells() -> list:
    """``[(root kind, dir_fd, reason)]``: the full product of ``ROOT_KINDS`` and ``DIR_FD``, in that order, each with its
    reason for being left out (``None`` when buildable). The cells of the first write of docmove and init apply."""
    return [(k, d, unbuildable(k)) for k in ROOT_KINDS for d in DIR_FD]


def product() -> list:
    """``[(caller, moment, root kind, dir_fd, reason)]``: the full product of ``CALLERS``, ``MOMENTS``, ``ROOT_KINDS``
    and ``DIR_FD``, in that order. The reason is why the cell cannot be built (``None`` when it can): the kind is
    unbuildable here, or the caller's fixture has fewer managed writes than the moment needs."""
    out = []
    for caller in CALLERS:
        for moment in MOMENTS:
            short = None
            if WRITE_AT[moment] > FIXTURE_WRITES[caller]:
                short = "the %s fixture has %d managed write(s); the %s moment needs %d" % (
                    caller, FIXTURE_WRITES[caller], moment, WRITE_AT[moment])
            for kind in ROOT_KINDS:
                for dir_fd in DIR_FD:
                    out.append((caller, moment, kind, dir_fd, short or unbuildable(kind)))
    return out


def new_cells(caller: str) -> list:
    """The cells of ``product()`` of one caller that ``cells()`` does not already pin."""
    _str("caller", caller)
    return [c for c in product() if c[0] == caller and (c[0], c[1]) not in PINNED]


def tree(path: str) -> dict:
    """``{relative path: (type, mode, bytes or link target)}`` of everything below ``path``, ``.git`` left out."""
    out = {}
    for dp, dns, fns in os.walk(path):
        dns[:] = [d for d in dns if d != ".git"]
        for n in dns + fns:
            p = os.path.join(dp, n)
            st = os.lstat(p)
            if os.path.islink(p):
                body = os.readlink(p)
            elif os.path.isfile(p):
                with open(p, "rb") as fh:
                    body = fh.read()
            else:
                body = None
            out[os.path.relpath(p, path)] = (st.st_mode, body)
    return out


def temp_leftovers(path: str) -> list:
    """The managed temporary files (``.sd-managed-*``) anywhere below ``path``, ``.git`` included."""
    return sorted(os.path.join(dp, n) for dp, dns, fns in os.walk(path) for n in dns + fns if n.startswith(".sd-managed-"))


class FifoPeer:
    """A writer for the FIFO at ``path``: a thread that opens it ``O_WRONLY`` (which waits for a reader). A code path
    that wrongly opens the FIFO for reading with a blocking call then returns at once, so the test fails with the
    code's own result instead of hanging; ``release`` pairs a still-waiting writer with a non-blocking reader, joins
    the thread and closes what it opened, so no thread or descriptor is left. ``release`` is safe to call twice."""

    def __init__(self, path: str):
        self.path, self.fds, self.error, self.thread, self.done = path, [], None, None, False

    def _open(self) -> None:
        try:
            self.fds.append(os.open(self.path, os.O_WRONLY))
        except OSError as e:
            self.error = e

    def start(self) -> "FifoPeer":
        self.thread = threading.Thread(target=self._open, daemon=True)
        self.thread.start()
        return self

    def release(self) -> None:
        if self.done or self.thread is None:
            return
        self.done = True
        reader = os.open(self.path, os.O_RDONLY | os.O_NONBLOCK)  # a reader is there: a waiting writer's open returns
        try:
            self.thread.join(10)
        finally:
            os.close(reader)
        for fd in self.fds:
            os.close(fd)
        if self.thread.is_alive() or self.error is not None:
            raise AssertionError("the FIFO writer thread did not finish (%r)" % (self.error,))

    def __enter__(self) -> "FifoPeer":
        return self.start()

    def __exit__(self, *exc) -> None:
        self.release()


class RootSwap:
    """The swap of a root at the write moment: ``__call__(root)`` moves the directory ``root`` aside (inside
    ``sandbox``) and puts a ``kind`` at its path: a symlink to the directory moved aside (``symlink-in``), a symlink to
    ``out`` (``symlink-out``, a directory of the sandbox outside the repository), a regular file or a FIFO. A FIFO gets
    its ``FifoPeer`` at once, so a blocking read open of it cannot hang the test. ``aside`` is where the root went.
    Before anything moves it refuses (``ValueError``) an unknown kind, a ``root`` that is not a real directory (a
    symlink, file, FIFO or absent path) or does not resolve strictly below ``sandbox``, and an ``out`` that does not
    resolve strictly below ``sandbox``; ``swapped`` lists the roots it swapped."""

    def __init__(self, kind: str, sandbox: str, out: str):
        _str("kind", kind)
        _str("sandbox", sandbox)
        _str("out", out)
        self.kind, self.sandbox, self.out, self.aside, self.peer, self.swapped = kind, sandbox, out, None, None, []

    def __call__(self, root: str) -> None:
        _str("root", root)
        if self.kind not in ROOT_KINDS:
            raise ValueError("unknown root kind %r" % (self.kind,))
        try:
            real_dir = stat.S_ISDIR(os.lstat(root).st_mode)  # lstat: a link to a directory is not a real directory
        except OSError:
            real_dir = False
        if not real_dir:
            raise ValueError("root is not a real directory: %s" % root)
        if not _below(root, self.sandbox):
            raise ValueError("root is not strictly below the sandbox: %s" % root)
        if not _below(self.out, self.sandbox):
            raise ValueError("out is not below the sandbox: %s" % self.out)
        self.swapped.append(root)
        held = tempfile.mkdtemp(prefix="held-", dir=self.sandbox)
        self.aside = os.path.join(held, "aside")
        os.rename(root, self.aside)
        if self.kind == "symlink-in":
            os.symlink(self.aside, root)
        elif self.kind == "symlink-out":
            os.symlink(self.out, root)
        elif self.kind == "file":
            with open(root, "w", encoding="utf-8") as fh:
                fh.write("F\n")
        else:  # "fifo"
            os.mkfifo(root)
            self.peer = FifoPeer(root).start()

    def release(self) -> None:
        if self.peer is not None:
            self.peer.release()


@contextlib.contextmanager
def dir_fd_state(state: str):
    """``DIR_FD`` value ``state`` for the duration: ``absent`` empties ``os.supports_dir_fd``; any other value than the
    two of ``DIR_FD`` is refused (``ValueError``) when the block is entered."""
    _str("state", state)
    if state not in DIR_FD:
        raise ValueError("dir_fd state %r is not one of %r" % (state, DIR_FD))
    if state == "absent":
        with mock.patch.object(os, "supports_dir_fd", set()):
            yield
    else:
        yield


class WriteSeam:
    """The moment seam: a stand-in for ``managed._write`` that counts the writes it sees (``calls``, their paths) and,
    at the write the ``moment`` names (``WRITE_AT``), makes the swap and runs ``real`` with ``dir_fd_state(dir_fd)``
    around both, so the dir_fd patch holds at that write only. ``fired`` is the number of the write it fired at (``None``
    while it has not) and it fires once. ``scope(fn)`` returns ``fn`` wrapped so that only the writes made while ``fn``
    runs are counted (init's migrate step, ``docmove.apply_moves``, after init's own writes)."""

    def __init__(self, swap, real, moment: str, dir_fd: str):
        _str("moment", moment)
        _str("dir_fd", dir_fd)
        if moment not in WRITE_AT:
            raise ValueError("moment %r is not one of %r" % (moment, MOMENTS))
        if dir_fd not in DIR_FD:
            raise ValueError("dir_fd state %r is not one of %r" % (dir_fd, DIR_FD))
        self.swap, self.real, self.moment, self.dir_fd = swap, real, moment, dir_fd
        self.calls, self.fired, self.inside = [], None, True

    def scope(self, fn):
        self.inside = False

        def scoped(*args):
            self.inside = True
            try:
                return fn(*args)
            finally:
                self.inside = False
        return scoped

    def __call__(self, root: str, path: str, text: str):
        _str("root", root)
        _str("path", path)
        _str("text", text)
        if not self.inside:
            return self.real(root, path, text)
        self.calls.append(path)
        if len(self.calls) != WRITE_AT[self.moment]:
            return self.real(root, path, text)
        self.fired = len(self.calls)
        with dir_fd_state(self.dir_fd):
            self.swap(root)
            return self.real(root, path, text)
