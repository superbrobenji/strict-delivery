"""The run-time git isolation guard (Task L2.1a-RT, part A; findings F-20261209-gp7c, F-20261210-6xrc, F-20261210-84ix).

``tests/__init__.py`` calls ``install()`` once, when the ``tests`` package is first imported, so the guard is in force for
every test module (a plain ``unittest.TestCase`` included) of ``python3 -m unittest discover -s tests -t .``, the CI
shards and ``par_suite``. It wraps ``subprocess.Popen.__init__`` (every ``run``, ``call``, ``check_output`` and ``Popen``
goes through it, ``os.popen`` too) and the other spawn calls (``os.system``, ``os.spawn*``, ``os.exec*``,
``os.posix_spawn``, ``os.posix_spawnp``, ``pty.spawn``; the ``l`` forms call the ``v`` forms).

A call is a *git creation* when its program is git (the basename of ``args[0]`` or of ``executable``, ASCII-case-folded,
is ``git``) and the first non-option element is ``init``, ``clone`` or ``submodule``, after the global options git
accepts before a subcommand (``-C``, ``-c``, ``--config-env``, ``--git-dir``, ``--work-tree``, ``--namespace``,
``--exec-path``, ``--bare``, ``-p``, ``-P``, ``--paginate``, ``--no-pager``, ``--no-replace-objects``, ``--no-lazy-fetch``,
the four ``--*-pathspecs``, ``--no-optional-locks``, ``--no-advice``, ``-v``, ``-h``, ``--html-path``, ``--man-path``,
``--info-path``, ``--attr-source``, ``--list-cmds=``; ``--super-prefix`` is refused by git 2.50 too); any other option before the subcommand is refused
("unknown git option"), so a creation cannot hide behind one. A shell text (``shell=True``, or the arguments of ``sh``,
``bash``, ``zsh``, ``dash``) that names the word ``git`` counts as a creation. ``git --version`` and ``git --help`` pass.
Listed limits of that grammar against git 2.50.1, each an over-refusal (fail closed; accepting them would be new behaviour):
``--no-literal-pathspecs`` and ``--shallow-file <path>`` are options git accepts and the guard refuses them as unknown; after
``-v``, ``-h``, ``--html-path``, ``--man-path``, ``--info-path`` and ``--exec-path`` (without ``=``) git ends the option parse (it
runs ``version`` or ``help``, or prints a path and exits) and the guard keeps parsing, so a creation word after them is checked as
a creation. The tests pin each (D2a, D2b) and a hand-written table of git's options with their arities (D2c).

For a creation the guard reads the environment the child will get (``env``; for ``env=None`` the ``os._Environ`` object
captured at install, so a later ``os.environ = {}``, ``os.__dict__["environ"] = {}`` or ``setattr(os, "environ", {})``
changes nothing) and refuses with ``GitIsolationError``, before any process starts, unless: ``GIT_CONFIG_GLOBAL`` names a
regular file (no link, not a FIFO, real path equal to the path) holding exactly ``tests.helpers.GITCONFIG_TEXT``;
``GIT_CONFIG_NOSYSTEM`` is exactly ``1``; and ``GIT_CONFIG_PARAMETERS``, ``GIT_CONFIG_COUNT``, ``GIT_CONFIG_KEY_*``,
``GIT_CONFIG_VALUE_*``, ``GIT_CONFIG_SYSTEM``, ``XDG_CONFIG_HOME`` and every ``tests.helpers.CLEARED_ENV`` name are absent.
Exact types (stream-common :63): ``env`` is ``None`` or exactly ``dict`` with exactly ``str`` keys and values; an
argument element is exactly ``str``, exactly ``bytes`` or a path-like object that is neither (read with ``os.fsdecode``).
On success the checked mapping is passed to the child as ``env``, so what was checked is what the child gets.

``GitIsolationError`` is a ``BaseException``: a test's ``except Exception`` cannot swallow it, and unittest records it
as an error of a test method. In ``setUpClass``, ``setUpModule`` or at import it ends the unittest run (unittest catches
only ``Exception`` there). Its message names the subcommand and the reason, never an environment value.

``unguarded()`` lets creations of the calling thread through on purpose; its only users are the M2 oracle and this
guard's own tests (``RunTimeGuardTest`` pins the set).

Known limits, each listed on purpose: (1) the moment between the check and the use: the guard cannot see a swap of the
fixture file after its check; (2) a grandchild: a child that is not git (``python3 -m gates``, a script) and runs
``git init`` or ``git clone`` itself is not seen (the test ``test_grandchild_creations_are_a_listed_limit`` pins that
``gates/`` and ``scripts/`` hold none today); (3) the values of ``-c`` and ``--config-env`` (an ``alias.`` entry, a
``core.*`` key) and ``alias.*`` entries a repository config holds are not read; (4) a git reached under another name
(a link, a wrapper script) or by ``_posixsubprocess.fork_exec``, ``ctypes`` or ``os.fork`` is not seen; (5) the process
environment is read through ``os._Environ``, so a direct ``os.putenv`` is not seen; (6) a mocked ``Popen`` runs nothing;
(7) the environment names git reads that are not listed above (``GIT_EXEC_PATH``, ``GIT_TEMPLATE_DIR``)."""
import contextlib
import functools
import inspect
import os
import re
import stat
import subprocess
import threading

from tests.helpers import CLEARED_ENV, GITCONFIG_TEXT

try:
    import pty
except ImportError:  # no pty module on this platform
    pty = None

_ENVIRON = getattr(subprocess.Popen.__init__, "_git_guard_environ", os.environ)  # captured at the first import
_MARK = "_git_guard"
_ORIG: dict = globals().get("_ORIG", {})  # name -> the function the guard wraps; a wrapper looks it up at the call
_local = globals().get("_local") or threading.local()  # (both survive a reload of this module: the wrappers read them)
_SIG = inspect.signature(subprocess.Popen.__init__)
_UNREAD = "(no subcommand read)"

CREATIONS = ("init", "clone", "submodule")
_SHELLS = frozenset(("sh", "bash", "zsh", "dash"))
_GIT_WORD = re.compile(r"(?<![A-Za-z0-9_.-])git(?![A-Za-z0-9_.-])", re.ASCII | re.IGNORECASE)  # a case-insensitive file system runs GIT
_ASCII_LOWER = {c: c + 32 for c in range(65, 91)}  # str.translate table: ASCII A-Z only, so no Unicode version matters
_ARG1 = frozenset(("-C", "-c", "--config-env", "--git-dir", "--work-tree", "--namespace", "--attr-source"))
_ARG_EQ = ("--config-env=", "--git-dir=", "--work-tree=", "--namespace=", "--exec-path=", "--attr-source=", "--list-cmds=")
_NOARG = frozenset(("--exec-path", "--bare", "-p", "-P", "--paginate", "--no-pager", "--no-replace-objects",
                    "--no-lazy-fetch", "--literal-pathspecs", "--glob-pathspecs", "--noglob-pathspecs",
                    "--icase-pathspecs", "--no-optional-locks", "--no-advice", "-v", "-h", "--html-path", "--man-path",
                    "--info-path"))
_PASS = frozenset(("--version", "--help"))
_BANNED = ("GIT_CONFIG_PARAMETERS", "GIT_CONFIG_COUNT", "GIT_CONFIG_SYSTEM", "XDG_CONFIG_HOME") + tuple(CLEARED_ENV)
_BANNED_PREFIX = ("GIT_CONFIG_KEY_", "GIT_CONFIG_VALUE_")


class GitIsolationError(BaseException):
    """A git creation whose environment is not the fixture git environment, or an argument the guard cannot read.
    ``subcommand`` and ``reason`` are the two parts of the message; no environment value is ever in it."""

    def __init__(self, subcommand: str, reason: str) -> None:
        if type(subcommand) is not str or type(reason) is not str:  # exact types (stream-common :63)
            raise TypeError("GitIsolationError takes exactly str for subcommand and reason, not %s and %s"
                            % (type(subcommand).__name__, type(reason).__name__))
        self.subcommand = subcommand
        self.reason = reason
        super().__init__("git %s refused: %s" % (subcommand, reason))


@contextlib.contextmanager
def unguarded():
    """The calling thread's creations pass unchecked inside the block; the state before it is back at every exit."""
    previous = getattr(_local, "off", False)
    _local.off = True
    try:
        yield
    finally:
        _local.off = previous


def _text(x):
    """The ``str`` of a str, bytes or path-like value (``os.fsdecode``), or None for any other type or an unreadable one."""
    if isinstance(x, (str, bytes, os.PathLike)):
        try:
            return os.fsdecode(x)
        except (TypeError, ValueError, UnicodeError):
            return None
    return None


def _is(x, name: str) -> bool:
    text = _text(x)
    return text is not None and os.path.basename(text).translate(_ASCII_LOWER) == name


def _arg(x, subcommand: str) -> str:
    """One element of a git argv, by the exact-type rule: exactly str, exactly bytes, or a path-like that is neither."""
    if type(x) is str:
        return x
    if type(x) is bytes or (not isinstance(x, (str, bytes)) and isinstance(x, os.PathLike)):
        text = _text(x)
        if type(text) is str:  # a path-like whose __fspath__ gives a str subclass is refused below, never read as a label
            return text
    raise GitIsolationError(subcommand, "a git argument is not an exact str, bytes or path-like value")


def _subcommand(argv: list):
    """The creation (``init``, ``clone``, ``submodule``) the git argv names, or None. The elements are read one by one
    by ``_arg``; the elements after a creation are read too."""
    _arg(argv[0], _UNREAD)
    i, n = 1, len(argv)
    while i < n:
        a = _arg(argv[i], _UNREAD)
        if not a.startswith("-"):
            if a in CREATIONS:
                for x in argv[i + 1:]:
                    _arg(x, a)
                return a
            return None
        if a in _PASS:
            return None
        if a in _NOARG or a.startswith(_ARG_EQ):
            i += 1
        elif a in _ARG1:
            if i + 1 < n:
                _arg(argv[i + 1], _UNREAD)
            i += 2
        else:
            raise GitIsolationError(_UNREAD, "unknown git option")
    return None


def _classify(args, executable, shell):
    """None when the call is no creation; the subcommand (``init``, ``clone``, ``submodule``) or ``shell command``
    when it is one. ``args`` is a list, a tuple, a str, bytes or a path-like value."""
    scalar = isinstance(args, (str, bytes, os.PathLike))
    argv = [args] if scalar else list(args)
    if shell:
        return "shell command" if any(t is not None and _GIT_WORD.search(t) for t in map(_text, argv)) else None
    if not argv:
        return None
    if _is(argv[0], "git") or (executable is not None and _is(executable, "git")):
        return _subcommand(argv)
    if any(_is(p, name) for p in (argv[0], executable) if p is not None for name in _SHELLS):
        if any(t is not None and _GIT_WORD.search(t) for t in map(_text, argv[1:])):
            return "shell command"
    return None


def _fixture_file_ok(path) -> bool:
    """``path`` is a regular file (lstat: no link, no FIFO, never opened unless regular) whose real path is ``path`` and
    whose bytes are exactly ``GITCONFIG_TEXT``. Anything else, an OSError included, is False."""
    if type(path) is not str or not path or "\x00" in path:
        return False
    want = GITCONFIG_TEXT.encode("utf-8")
    try:
        os.fsencode(path)
        if os.path.realpath(path) != path:
            return False
        st = os.lstat(path)
        if not stat.S_ISREG(st.st_mode):
            return False
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC)
        try:
            st2 = os.fstat(fd)
            if not stat.S_ISREG(st2.st_mode) or (st2.st_dev, st2.st_ino) != (st.st_dev, st.st_ino):
                return False
            data = os.read(fd, len(want) + 1)
        finally:
            os.close(fd)
    except (OSError, ValueError, UnicodeError):
        return False
    return data == want


def _checked_env(env, subcommand: str) -> dict:
    """The environment the child gets, after the fixture check; ``env=None`` reads the captured ``os.environ``."""
    if env is None:
        env = dict(_ENVIRON)
    elif type(env) is not dict:
        raise GitIsolationError(subcommand, "env is not None or exactly a dict")
    for k, v in env.items():
        if type(k) is not str:
            raise GitIsolationError(subcommand, "an env key is not an exact str")
        if type(v) is not str:
            raise GitIsolationError(subcommand, "the value of %s is not an exact str" % k)
    if not env.get("GIT_CONFIG_GLOBAL"):
        raise GitIsolationError(subcommand, "GIT_CONFIG_GLOBAL is absent or empty")
    if not _fixture_file_ok(env["GIT_CONFIG_GLOBAL"]):
        raise GitIsolationError(subcommand, "GIT_CONFIG_GLOBAL is not the fixture config file")
    if env.get("GIT_CONFIG_NOSYSTEM") != "1":
        raise GitIsolationError(subcommand, "GIT_CONFIG_NOSYSTEM is not 1")
    for name in _BANNED:
        if name in env:
            raise GitIsolationError(subcommand, "%s is set" % name)
    for name in sorted(env):
        if name.startswith(_BANNED_PREFIX):
            raise GitIsolationError(subcommand, "%s is set" % name)
    return dict(env)


def _popen_init(self, *args, **kwargs):
    original = _ORIG["Popen"]
    if getattr(_local, "off", False):
        return original(self, *args, **kwargs)
    try:
        bound = _SIG.bind(self, *args, **kwargs)
    except TypeError:  # the original raises its own TypeError
        return original(self, *args, **kwargs)
    given = bound.arguments
    prog = given.get("args")
    if prog is None:
        return original(self, *args, **kwargs)
    if not isinstance(prog, (str, bytes, os.PathLike, list, tuple)):
        try:
            prog = given["args"] = list(prog)  # an iterator is read once: the original gets the list
        except TypeError:
            return original(self, *args, **kwargs)
    label = _classify(prog, given.get("executable"), given.get("shell"))
    if label is not None:
        given["env"] = _checked_env(given.get("env"), label)
    return original(*bound.args, **bound.kwargs)


def _spawn_wrapper(name: str, program, argv, env):
    """One wrapper of an ``os`` or ``pty`` spawn function. ``program``, ``argv`` and ``env`` are ``(position, keyword)``
    of the program, the argument vector (the command text for ``os.system``) and the environment, ``(None, None)`` when
    the function has none; a position that is not given falls back to the keyword."""
    def where(args, kwargs, spec):
        index, keyword = spec
        if index is not None and index < len(args):
            return args[index], True, index
        if keyword is not None and keyword in kwargs:
            return kwargs[keyword], False, keyword
        return None, False, None

    def wrapper(*args, **kwargs):
        if not getattr(_local, "off", False):
            target = where(args, kwargs, argv)[0]
            if target is not None and (name == "system" or isinstance(target, (str, bytes, os.PathLike, list, tuple))):
                label = _classify(target, where(args, kwargs, program)[0], name == "system")
                if label is not None:
                    given, positional, key = where(args, kwargs, env)
                    checked = _checked_env(given, label)
                    if key is not None:
                        if positional:
                            args = args[:key] + (checked,) + args[key + 1:]
                        else:
                            kwargs = dict(kwargs, **{key: checked})
        return _ORIG[name](*args, **kwargs)
    wrapper.__name__ = name
    setattr(wrapper, _MARK, True)
    return wrapper


_NONE = (None, None)
# name -> (module, program, argument vector or command text, env), each ``(position, keyword)``
_OTHERS = {
    "system": ("os", _NONE, (0, "command"), _NONE),
    "spawnv": ("os", (1, "file"), (2, "args"), _NONE), "spawnve": ("os", (1, "file"), (2, "args"), (3, "env")),
    "spawnvp": ("os", (1, "file"), (2, "args"), _NONE), "spawnvpe": ("os", (1, "file"), (2, "args"), (3, "env")),
    "execv": ("os", (0, None), (1, None), _NONE), "execve": ("os", (0, "path"), (1, "argv"), (2, "env")),
    "execvp": ("os", (0, "file"), (1, "args"), _NONE), "execvpe": ("os", (0, "file"), (1, "args"), (2, "env")),
    "posix_spawn": ("os", (0, None), (1, None), (2, None)), "posix_spawnp": ("os", (0, None), (1, None), (2, None)),
    "pty.spawn": ("pty", _NONE, (0, "argv"), _NONE),
}


def install() -> None:
    """Wrap ``subprocess.Popen.__init__`` and the other spawn calls, once: a second call (a second import, a reload of
    ``tests``) changes nothing. The class object is the same, so a name bound before the install sees the wrapper."""
    current = subprocess.Popen.__init__
    if getattr(current, _MARK, False):
        return
    _ORIG["Popen"] = current
    wrapper = functools.wraps(current)(_popen_init)
    setattr(wrapper, _MARK, True)
    wrapper._git_guard_environ = _ENVIRON
    subprocess.Popen.__init__ = wrapper
    for name, (modname, program, argv, env) in _OTHERS.items():
        module = os if modname == "os" else pty
        attr = name.split(".")[-1]
        real = getattr(module, attr, None) if module is not None else None
        if real is not None and not getattr(real, _MARK, False):
            _ORIG[name] = real
            setattr(module, attr, _spawn_wrapper(name, program, argv, env))
