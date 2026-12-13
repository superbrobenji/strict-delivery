"""The root-refusal cells and seams the managed-write tests share (F-20261213-ccj8, -p2ju): the product of how the root
of a managed write is refused, the swap that makes a root so at the write moment, and a writer that lets a FIFO open
return. A plain module, no test in it; every path it creates lies below the sandbox directory the caller passes."""
import contextlib
import os
import tempfile
import threading
from unittest import mock

ROOT_KINDS = ("symlink-in", "symlink-out", "file", "fifo")  # what the root path is when the write opens it
DIR_FD = ("present", "absent")  # whether the platform has descriptor-relative calls (absent: ``os.supports_dir_fd`` emptied)
# What each caller prints for a root refused by ``managed._write`` and for a platform without dir_fd; the whole line of
# the managed message each wraps is written here by hand from gates/lib/managed.py (:567, :578) and each caller's wrapper.
ROOT_MSG = "root: is a symbolic link or not a directory"
LACKS_MSG = "this platform lacks descriptor-relative file calls (open, mkdir, rename, stat, unlink)"


def unbuildable(kind: str):
    """The reason a root kind cannot be built on this platform, or ``None``."""
    if kind == "fifo" and not hasattr(os, "mkfifo"):
        return "this platform has no os.mkfifo"
    if kind.startswith("symlink") and not hasattr(os, "symlink"):
        return "this platform has no os.symlink"
    return None


def cells() -> list:
    """``[(root kind, dir_fd)]``: the full product of ``ROOT_KINDS`` and ``DIR_FD``, in that order, each with its
    reason for being left out (``None`` when buildable): ``[(kind, dir_fd, reason)]``."""
    return [(k, d, unbuildable(k)) for k in ROOT_KINDS for d in DIR_FD]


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
    its ``FifoPeer`` at once, so a blocking read open of it cannot hang the test. ``aside`` is where the root went."""

    def __init__(self, kind: str, sandbox: str, out: str):
        self.kind, self.sandbox, self.out, self.aside, self.peer, self.swapped = kind, sandbox, out, None, None, []

    def __call__(self, root: str) -> None:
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
        elif self.kind == "fifo":
            os.mkfifo(root)
            self.peer = FifoPeer(root).start()
        else:
            raise ValueError(self.kind)

    def release(self) -> None:
        if self.peer is not None:
            self.peer.release()


@contextlib.contextmanager
def dir_fd_state(state: str):
    """``DIR_FD`` value ``state`` for the duration: ``absent`` empties ``os.supports_dir_fd``."""
    if state == "absent":
        with mock.patch.object(os, "supports_dir_fd", set()):
            yield
    else:
        yield
