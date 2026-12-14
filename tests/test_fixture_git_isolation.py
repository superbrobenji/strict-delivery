"""Tests of the fixture git configuration (Task L2.1a, process learnings B5): ``helpers.fixture_gitconfig``, the
``GIT_CONFIG_GLOBAL`` of ``GitIsolatedTestCase``, the two local keys of ``make_repo``, and the scan of every
repository creation in ``tests/*.py``.

Row ids in comments: B1-B6, M1 (the transport child), V4 of the Task L2.1 input-domain table; X5, FG1-FG4, G3, PM2 of
the controller's rows. Every path a test here creates or passes lies under the test's own ``mkdtemp`` sandbox
(``self.tmp``); a call that is meant to be refused before any write runs with ``os.open`` replaced by a function that
fails the test, so a failed guard writes nothing anywhere (FG4)."""
import ast
import builtins
import collections
import errno
import importlib
import itertools
import json
import os
import pty
import random
import re
import stat
import subprocess
import tempfile
import threading
import types
import unittest
from pathlib import PurePosixPath
from unittest import mock

import tests
from tests import git_guard
from tests.helpers import (CLEARED_ENV, GITCONFIG_TEXT, FixtureGitConfigRefused, GitIsolatedTestCase, commit_all,
                           fixture_gitconfig, git, make_repo, within)

TESTS_DIR = os.path.dirname(os.path.abspath(__file__))
FF = os.fsdecode(b"\xff")
SKIP_FF = "APFS refuses non-UTF-8 names (EILSEQ)"
MAINT = {"maintenance", "gc"}
EXPECTED_TEXT = "[maintenance]\n\tauto = false\n[gc]\n\tauto = 0\n"
# Every class that creates a repository and is not (yet) a GitIsolatedTestCase, with the request that fixes it.
# Rq-L2-2 (test_drift_lib's MergedAt) is closed: MergedAt is a GitIsolatedTestCase now (Task L2.1a-RT). F-20261213-fyiu: the scan now
# finds the make_repo call of test_drift_lib's setUpModule (class None); that call runs under the fixture environment the function sets
# itself (``fixture_gitconfig``, GIT_CONFIG_NOSYSTEM, no other GIT_* name), which the run-time guard checks on every creation.
EXEMPT = {("tests/test_drift_lib.py", None): "F-20261213-fyiu: setUpModule builds under the fixture environment it sets itself"}
IDENTITY = {"GIT_AUTHOR_NAME": "A", "GIT_AUTHOR_EMAIL": "a@example.invalid", "GIT_COMMITTER_NAME": "A",
            "GIT_COMMITTER_EMAIL": "a@example.invalid"}


FUNCS = (ast.FunctionDef, ast.AsyncFunctionDef)
WRAPPER_ROUNDS = 2  # a function that runs git, and a function that forwards its parameters to one (raw, rawok); a third level is a listed limit
MAKERS = ("make_repo", "cached_history", "root_forms")  # F-20261213-fyiu: the creating helpers of tests/helpers.py (each runs git init inside)


def creation_calls(tests_dir):
    """``(rel, line, class, function)`` of every git repository creation found in ``tests/*.py``, the guard's creation set
    (``init``, ``clone``, ``submodule``; ``is_creation`` lists the forms). ``class`` and ``function`` are the innermost
    enclosing names, ``None`` at module level. A creation in a module-level function is reported at each call site of
    that function in the same module, under the caller's class and function (the module-level-helper rule, through every
    level: a module-level function that calls one with a creation is itself a creator and is reported at its own call
    sites, F-20261213-fyiu); a module-level function with creations, or calls of creators, and no call site in its module
    is reported once per creation, with ``class`` ``None``, and so is a call from module level or from ``setUpModule``
    (``covered`` refuses a ``None`` class); a call from a plain ``TestCase``'s method is reported under that class. A call
    of a creating helper of ``tests/helpers.py`` (``make_repo``, ``cached_history``, ``root_forms``) is a creation at its call
    site (``is_creation`` lists the call forms).

    This scan is a best-effort lint, never the acceptance of a class: the run-time guard (``tests/git_guard.py``) is the
    acceptance. The lint exists so that a class that creates repositories is visibly a ``GitIsolatedTestCase``.
    ``tests_dir`` is exactly ``str`` (``TypeError`` otherwise).

    The walk (F-20261213-wadx; stream-common :49, :69) reads each ``*.py`` entry by ``lstat`` first and refuses, with a
    ``ValueError`` naming the entry, a symbolic link, a directory, a FIFO or any other entry that is not a regular file (a
    FIFO is never opened: the open uses ``O_NOFOLLOW`` and ``O_NONBLOCK`` and compares ``fstat`` with the ``lstat``), and a
    file whose bytes are not UTF-8; it refuses the same way a tests directory that is absent, a link or not a directory. A
    file or directory name that is not UTF-8 is read like any other. Listed limit: the moment between the check and the use
    (a swap after the ``lstat``): the ``fstat`` compare and ``O_NOFOLLOW`` narrow it, nothing closes it."""
    if type(tests_dir) is not str:
        raise TypeError("creation_calls takes the tests directory as exactly str, not %s" % type(tests_dir).__name__)
    try:
        mode = os.lstat(tests_dir).st_mode
    except (OSError, ValueError) as e:
        raise ValueError("creation_calls: the tests directory %r cannot be read: %s" % (tests_dir, e)) from None
    if not stat.S_ISDIR(mode):
        raise ValueError("creation_calls: the tests directory %r is not a directory (a link, a file or a FIFO is refused)" % tests_dir)
    out = []
    for fn in sorted(os.listdir(tests_dir)):
        if not fn.endswith(".py"):
            continue
        tree = ast.parse(_read_entry(os.path.join(tests_dir, fn), "tests/" + fn))
        for line, cls, func in _scan_tree(tree):
            out.append(("tests/" + fn, line, cls, func))
    return out


def _read_entry(path, label):
    """The UTF-8 text of the regular file ``path`` (``label`` names it in a ``ValueError``): ``lstat``, then an open that
    follows no link and never blocks on a FIFO, then the ``fstat`` of the descriptor must be the same file."""
    try:
        st = os.lstat(path)
        if not stat.S_ISREG(st.st_mode):
            raise ValueError("creation_calls: %r is %s, not a regular file" % (label, "a symbolic link" if stat.S_ISLNK(st.st_mode) else "not a regular file (a directory, a FIFO or another entry)"))
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC)
        try:
            st2 = os.fstat(fd)
            if not stat.S_ISREG(st2.st_mode) or (st2.st_dev, st2.st_ino) != (st.st_dev, st.st_ino):
                raise ValueError("creation_calls: %r changed between the check and the open" % label)
            with os.fdopen(fd, "rb", closefd=False) as fh:
                data = fh.read()
        finally:
            os.close(fd)
    except OSError as e:
        raise ValueError("creation_calls: %r cannot be read: %s" % (label, e)) from None
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        raise ValueError("creation_calls: %r is not UTF-8" % label) from None


class _Module(object):
    """What one module says about its calls: the names that run the fixture ``git`` helper, the names its ``tests.helpers``
    module goes by, the wrappers it defines (``name -> {(kind, position, method)}``) and a cache of the scope hints."""

    def __init__(self):
        self.git_names = {"git"}
        self.helper_names = {"helpers"}
        self.maker_names = set()  # the names a creating helper of tests.helpers goes by (``from tests.helpers import make_repo [as x]``)
        self.wrappers = {}
        self.hints = {}


def _is_str(node):
    return isinstance(node, ast.Constant) and type(node.value) is str


def _skip_options(items):
    """``(index, state)`` after the global options git takes before a subcommand (the closed list of ``git_guard``):
    ``sub`` (``items[index]`` is the subcommand text), ``unknown`` (an option git_guard does not list), ``other`` (a node
    that is not a str constant: a name, a call, a starred argument) or ``end`` (no item left)."""
    i = 0
    while i < len(items):
        node = items[i]
        if not _is_str(node):
            return i, "other"
        text = node.value
        if text in git_guard._ARG1:
            i += 2
        elif text.startswith(git_guard._ARG_EQ) or text in git_guard._NOARG:
            i += 1
        elif text.startswith("-"):
            return i, "unknown"
        else:
            return i, "sub"
    return i, "end"


def _argv(node):
    """``(items, tail)`` of an argv expression that starts with a literal list whose first element is the constant
    ``"git"``: the items after ``git`` that the literal lists give (lists joined by ``+`` are read in order) and the first
    operand or starred element that is not a literal (``None`` when there is none); ``None`` for any other expression."""
    operands = []

    def flat(n):
        if isinstance(n, ast.BinOp) and isinstance(n.op, ast.Add):
            flat(n.left)
            flat(n.right)
        else:
            operands.append(n)

    flat(node)
    items, tail = [], None
    for op in operands:
        if not isinstance(op, ast.List):
            tail = op
            break
        for el in op.elts:
            if isinstance(el, ast.Starred):
                tail = el
                break
            items.append(el)
        if tail is not None:
            break
    if not items or not isinstance(operands[0], ast.List) or not (_is_str(items[0]) and items[0].value == "git"):
        return None
    return items[1:], tail


def _runs(call, info):
    """``[(items, tail)]`` of what a call hands to git as the arguments of a subcommand: the fixture helper (``git`` or an
    import of it ``as`` a name; ``helpers.git`` or ``<alias>.git`` for a ``tests.helpers`` alias imported at module level),
    ``subprocess.<attr>`` with a literal argv, and a call of a wrapper the module defines (``info.wrappers``). An
    attribute ``.git`` of any other object (``self.git``, ``repo.git``) is nothing."""
    f = call.func
    if (isinstance(f, ast.Name) and f.id in info.git_names) or (
            isinstance(f, ast.Attribute) and f.attr == "git" and isinstance(f.value, ast.Name) and f.value.id in info.helper_names):
        return [(call.args[1:], None)] if len(call.args) >= 2 else []
    if isinstance(f, ast.Attribute) and isinstance(f.value, ast.Name) and f.value.id == "subprocess":
        argv = _argv(call.args[0]) if call.args else None
        return [argv] if argv else []
    name, method = None, False
    if isinstance(f, ast.Name):
        name = f.id
    elif isinstance(f, ast.Attribute) and isinstance(f.value, ast.Name) and f.value.id in ("self", "cls"):
        name, method = f.attr, True
    out = []
    for kind, pos, is_method in sorted(info.wrappers.get(name, ())):
        if is_method != method or any(isinstance(a, ast.Starred) for a in call.args[:pos]):
            continue
        if kind == "spread":
            out.append((call.args[pos:], None))
        elif len(call.args) > pos:
            arg = call.args[pos]
            out.append((arg.elts if isinstance(arg, ast.List) else [arg], None))
    return out


def _has_creation_constant(scope, info):
    key = id(scope)
    if key not in info.hints:
        info.hints[key] = any(_is_str(n) and n.value in git_guard.CREATIONS for n in ast.walk(scope))
    return info.hints[key]


def _scan_items(items, tail, info, scope):
    i, state = _skip_options(items)
    hint = tail is not None and scope is not None and _has_creation_constant(scope, info)
    if state == "sub":
        return items[i].value in git_guard.CREATIONS
    if state == "unknown":  # fail closed: an option the guard does not list, then a creation constant anywhere after it
        return hint or any(_is_str(x) and x.value in git_guard.CREATIONS for x in items[i + 1:])
    if state == "end":
        return hint  # the subcommand is in a non-literal operand: a creation constant in the enclosing function (over-approximates)
    return False


def is_creation(call, module=None, scope=None):
    """Whether the ``ast.Call`` ``call`` runs a git repository creation: ``init``, ``clone`` or ``submodule`` (the guard's
    set) as the subcommand, after any of the global options ``tests/git_guard.py`` lists (``-C <dir>``, ``-c <kv>``,
    ``--git-dir=...``, ``--no-pager``, ...); an unknown option before a creation constant counts (fail closed). Forms:
    the fixture helper ``git(<root>, ...)``; ``helpers.git(...)`` and ``<alias>.git(...)`` for a module-level
    ``import tests.helpers as <alias>`` or ``from tests import helpers as <alias>``; ``<name>(...)`` after
    ``from tests.helpers import git as <name>``; ``subprocess.<attr>(<argv>)`` where the argv is a literal list or literal
    lists joined by ``+`` (``["git", "-C", d] + ["init"]``); a literal list joined to a non-literal operand
    (``["git", "-C", d] + cmd``) counts when a string constant ``init``, ``clone`` or ``submodule`` appears in ``scope``: the
    outermost function that encloses the call (so a constant of every function that encloses the call counts, an outer one
    for a nested one), or the module for a call at module level; this over-approximates. A call of a module-local wrapper (a function, nested or a
    method, whose body runs git with a parameter at the subcommand position: ``*args``, or a list or text parameter) with
    a creation at its subcommand position, resolved over two levels (``raw`` and ``rawok``). The ``.git`` attribute of any
    other object (``self.git``, ``repo.git``) is not the helper. A call of a creating helper of ``tests/helpers.py``
    (``make_repo``, ``cached_history``, ``root_forms``) is a creation too: ``<name>(...)`` after ``from tests.helpers import
    <name>`` (also ``as`` an alias), and ``helpers.<name>(...)`` or ``<alias>.<name>(...)`` for a ``tests.helpers`` module
    alias; ``self.<name>`` and ``<obj>.<name>`` of any other object are not the helper. ``module`` is the scan's per-module record (default:
    the names ``git`` and ``helpers``, no wrappers). Exact types (``TypeError`` otherwise): ``call`` is exactly ``ast.Call``,
    ``module`` exactly ``_Module`` or ``None``, ``scope`` exactly ``ast.Module``, ``ast.FunctionDef``, ``ast.AsyncFunctionDef``
    or ``None``.

    The scan reads the guard's option lists (``_ARG1``, ``_ARG_EQ``, ``_NOARG``) and does not read the guard's pass list
    (``--version``, ``--help``): ``git --help init`` is reported as a creation (fail closed), where the guard lets it pass.
    The two options git 2.50.1 takes that the guard does not list, ``--no-literal-pathspecs`` and ``--shallow-file`` count as
    unknown options: a creation constant after them is found.

    Known limits (a lint, best effort): a wrapper chain of three or more functions; an argv built in another function or
    module; calls built with ``getattr`` or ``eval``; an alias of a git subcommand (``git alias``) or of a function
    (``g = git``); other spawn APIs than ``subprocess`` (``os.system``, ``os.spawn*``, ``pty.spawn``); a keyword
    argument at the subcommand position; ``import tests.helpers`` without ``as`` and an import that is not at module
    level; a module-level replacement of ``os.environ`` (the scan reads sources, never the environment a call runs in); a
    creation constant at module level does not reach a call inside a function; the argv given as the keyword ``args=``
    (``subprocess.run(args=[...])``); a tuple argv; an argv held in a local variable of the same function; a ``subprocess``
    module alias (``import subprocess as sp``); ``from subprocess import <attr>``.
    The scan never accepts a class on its own: the run-time guard (``tests/git_guard.py``) is the acceptance, and this
    lint only makes a class that creates repositories visibly a ``GitIsolatedTestCase``."""
    if type(call) is not ast.Call:
        raise TypeError("is_creation takes an ast.Call, not %s" % type(call).__name__)
    if module is not None and type(module) is not _Module:
        raise TypeError("is_creation takes the module record as exactly _Module or None, not %s" % type(module).__name__)
    if scope is not None and type(scope) not in (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef):
        raise TypeError("is_creation takes the scope as exactly ast.Module, ast.FunctionDef, ast.AsyncFunctionDef or None, not %s"
                        % type(scope).__name__)
    info = _Module() if module is None else module
    return _is_maker(call, info) or any(_scan_items(items, tail, info, scope) for items, tail in _runs(call, info))


def _is_maker(call, info):
    """Whether ``call`` calls a creating helper of ``tests/helpers.py`` (``MAKERS``): the bare name after ``from tests.helpers
    import <name> [as <alias>]``, or ``<alias>.<name>`` for a ``tests.helpers`` module alias (``helpers`` after ``from tests
    import helpers``)."""
    f = call.func
    if isinstance(f, ast.Name):
        return f.id in info.maker_names
    return isinstance(f, ast.Attribute) and f.attr in MAKERS and isinstance(f.value, ast.Name) and f.value.id in info.helper_names


def _param_ref(node, params, vararg):
    """``(kind, position)`` when ``node`` is a parameter of a function standing at its subcommand position: ``spread``
    (``*args``: the subcommand is the call argument at ``position`` and the rest follow) or ``single`` (a parameter
    holding the subcommand text or a list of the arguments); ``None`` otherwise."""
    if isinstance(node, ast.Starred):
        node = node.value
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in ("list", "tuple") and len(node.args) == 1:
        node = node.args[0]
    if isinstance(node, ast.Name):
        if node.id == vararg:
            return "spread", len(params)
        if node.id in params:
            return "single", params.index(node.id)
    return None


def _find_wrappers(tree, info):
    """The wrappers one round finds: functions whose body runs git (``_runs`` with the wrappers known so far) with a
    parameter at the subcommand position."""
    methods = {id(item) for cls in ast.walk(tree) if isinstance(cls, ast.ClassDef) for item in cls.body if isinstance(item, FUNCS)}
    found = set()
    for fn in ast.walk(tree):
        if not isinstance(fn, FUNCS):
            continue
        is_method = id(fn) in methods
        static = any(isinstance(d, ast.Name) and d.id == "staticmethod" for d in fn.decorator_list)
        params = [a.arg for a in fn.args.posonlyargs + fn.args.args]
        if is_method and not static:
            params = params[1:]
        vararg = fn.args.vararg.arg if fn.args.vararg else None
        for call in ast.walk(fn):
            if not isinstance(call, ast.Call):
                continue
            for items, tail in _runs(call, info):
                i, state = _skip_options(items)
                source = items[i] if state == "other" else tail if state == "end" else None
                ref = _param_ref(source, params, vararg) if source is not None else None
                if ref is not None:
                    found.add((fn.name, ref[0], ref[1], is_method))
    return found


def _module_info(tree):
    info = _Module()
    for node in tree.body:
        if isinstance(node, ast.Import):
            for a in node.names:
                if a.name == "tests.helpers" and a.asname:
                    info.helper_names.add(a.asname)
        elif isinstance(node, ast.ImportFrom) and node.level == 0:
            for a in node.names:
                if node.module == "tests" and a.name == "helpers":
                    info.helper_names.add(a.asname or a.name)
                elif node.module == "tests.helpers" and a.name == "git":
                    info.git_names.add(a.asname or a.name)
                elif node.module == "tests.helpers" and a.name in MAKERS:
                    info.maker_names.add(a.asname or a.name)
    for _ in range(WRAPPER_ROUNDS):
        for name, kind, pos, is_method in _find_wrappers(tree, info):
            info.wrappers.setdefault(name, set()).add((kind, pos, is_method))
    return info


def _scan_tree(tree):
    """``[(line, class, function)]`` of the creations of one parsed module, the module-level-helper rule applied."""
    info = _module_info(tree)
    hits = []
    sites = []

    def walk(node, cls, func, top, outer):
        for child in ast.iter_child_nodes(node):
            c, f, t, o = cls, func, top, outer
            if isinstance(child, ast.ClassDef):
                c = child.name
            elif isinstance(child, FUNCS):
                f = child
                o = outer if outer is not None else child  # the hint scope: the outermost function that encloses the call
                if node is tree:
                    t = child.name
            elif isinstance(child, ast.Call):
                name = f.name if f is not None else None
                if is_creation(child, info, outer if outer is not None else tree):
                    hits.append((child.lineno, cls, name, top if cls is None else None))
                if isinstance(child.func, ast.Name):
                    sites.append((child.func.id, child.lineno, cls, name, top))
            walk(child, c, f, t, o)

    walk(tree, None, None, None, None)
    # the module-level-helper rule (F-20261213-fyiu: through every level of module-level functions, a call-graph fixpoint): a
    # module-level function that holds a creation, or calls one that does, is a creator; each call of a creator is a creation
    # at its call site, reported under the caller's class and function
    creators = {top for _line, _cls, _name, top in hits if top is not None}
    grew = True
    while grew:
        grew = False
        for callee, _line, cls, _name, top in sites:
            if callee in creators and cls is None and top is not None and top != callee and top not in creators:
                creators.add(top)
                grew = True
    called = {callee for callee, _line, _cls, _name, top in sites if callee in creators and top != callee}
    events = list(hits) + [(line, cls, name, top if cls is None else None) for callee, line, cls, name, top in sites
                           if callee in creators and top != callee]
    out = {(line, cls, name) for line, cls, name, top in events if not (top is not None and top in creators and top in called)}
    return sorted(out, key=lambda hit: (hit[0], hit[1] or "", hit[2] or ""))


def covered(rel, cls, load=importlib.import_module):
    """Whether a repository creation in class ``cls`` of the module ``rel`` runs under the fixture git config: the class
    is a ``GitIsolatedTestCase`` subclass. A module's ``setUpModule`` is never read: it cannot remove inherited
    ``GIT_CONFIG_*`` names, nor keep the fixture file in place after it has run (F-R3-1)."""
    mod = load(rel[:-3].replace("/", "."))
    c = getattr(mod, cls, None) if cls is not None else None
    return isinstance(c, type) and issubclass(c, GitIsolatedTestCase)


def uncovered(calls, load=importlib.import_module):
    """The problems of a ``creation_calls`` result: ``"<rel>:<line> <class>"`` for every creation that is not under a
    ``GitIsolatedTestCase`` class. A creation with no class (module level, ``setUpModule``, or a module-level helper with
    no call site) is reported as ``module level``. ``tests/helpers.py``'s three fixture builders are skipped (their
    callers are in other modules); ``EXEMPT`` entries are skipped. Exact types (stream-common :63): ``calls`` is exactly a ``list`` of
    exactly 4-``tuple`` of (exactly ``str``, exactly ``int`` and not ``bool``, exactly ``str`` or ``None``, exactly ``str`` or
    ``None``); ``load`` is any callable (``TypeError`` otherwise)."""
    if type(calls) is not list:
        raise TypeError("uncovered takes the calls as exactly a list, not %s" % type(calls).__name__)
    if not callable(load):
        raise TypeError("uncovered takes load as a callable, not %s" % type(load).__name__)
    for entry in calls:
        if type(entry) is not tuple or len(entry) != 4 or type(entry[0]) is not str or type(entry[1]) is not int or any(
                x is not None and type(x) is not str for x in entry[2:]):
            raise TypeError("uncovered takes each call as a (str, int, str or None, str or None) tuple, not %r" % (entry,))
    problems = []
    for rel, line, cls, func in calls:
        if rel == "tests/helpers.py" and func in ("make_repo", "_make_repo_slow", "root_forms"):  # _make_repo_slow: make_repo's old body, called only by make_repo
            continue
        if (rel, cls) in EXEMPT:
            continue
        if not covered(rel, cls, load):
            problems.append("%s:%d %s" % (rel, line, cls if cls is not None else "module level (%s)" % func))
    return problems


SCAN_SUBS = ("init", "clone", "submodule", "status", "commit")
# F-20261213-pafx: the oracle of the generated product, typed by hand from git 2.50.1 (Apple Git-155): the usage text of ``git --help``,
# ``git help --all``, and a probe of each option as ``git OPT version``, ``git OPT x version`` and ``git OPT=x version`` (final review B's
# probe found 31 accepted options). It never reads ``tests/git_guard.py``. Arity of each option before a subcommand:
#   none: no argument; sep: the next element is its argument (``--name=x`` is refused by git); sep-or-eq: the next element or ``=x``;
#   eq: only ``=x``; end: git ends the option parse there (``version``, ``help``, or it prints a path and exits);
#   end-or-eq: ``--exec-path`` alone ends the parse, ``--exec-path=x`` is an ordinary option.
GIT_OPTIONS = {
    "-C": "sep", "-c": "sep", "--shallow-file": "sep",
    "--config-env": "sep-or-eq", "--git-dir": "sep-or-eq", "--work-tree": "sep-or-eq", "--namespace": "sep-or-eq",
    "--attr-source": "sep-or-eq",
    "--list-cmds": "eq",
    "--exec-path": "end-or-eq",
    "--bare": "none", "-p": "none", "-P": "none", "--paginate": "none", "--no-pager": "none", "--no-replace-objects": "none",
    "--no-lazy-fetch": "none", "--literal-pathspecs": "none", "--no-literal-pathspecs": "none", "--glob-pathspecs": "none",
    "--noglob-pathspecs": "none", "--icase-pathspecs": "none", "--no-optional-locks": "none", "--no-advice": "none",
    "--version": "end", "--help": "end", "-v": "end", "-h": "end", "--html-path": "end", "--man-path": "end", "--info-path": "end",
}
HAND_CREATIONS = ("init", "clone", "submodule")  # the subcommands that create a repository (git help --all)
# The differences between the guard and the table, each an over-refusal against git (fail closed, listed in the guard's docstring):
D2A_ARG1 = frozenset(("--shallow-file",))  # D2a: valid in git, absent from the guard (refused as an unknown option)
D2A_NOARG = frozenset(("--no-literal-pathspecs",))  # D2a: the same
D2B = frozenset(("-v", "-h", "--html-path", "--man-path", "--info-path", "--exec-path"))  # D2b: git ends the parse, the guard continues
# form -> (header lines, one-line template, whether the form is never a creation). The template takes {a} the arguments after the
# root (options, the subcommand, ``-q`` after a creation), {o} the options alone and {s} the subcommand text
SCAN_FORMS = {
    "name git": ([], "git(r, {a})", False),
    "subprocess list": ([], 'subprocess.run(["git", {a}])', False),
    "helpers.git": (["from tests import helpers"], "helpers.git(r, {a})", False),
    "import as alias": (["import tests.helpers as hi"], "hi.git(r, {a})", False),
    "from import as alias": (["from tests import helpers as hf"], "hf.git(r, {a})", False),
    "git imported as a name": (["from tests.helpers import git as gn"], "gn(r, {a})", False),
    "list concatenation": ([], 'subprocess.run(["git"] + [{a}])', False),
    "list concatenation after -C": ([], 'subprocess.run(["git", "-C", d] + [{a}])', False),
    "wrapper of *args": (["def w1(*a):", "    git(r, *a)"], "w1({a})", False),
    "wrapper of root and *args": (["def w2(root, *a):", '    subprocess.run(["git", "-C", root] + list(a))'], "w2(r, {a})", False),
    "wrapper of a list parameter": (["def w3(cmd):", '    subprocess.run(["git"] + cmd)'], "w3([{a}])", False),
    "self.git": ([], "self.git(r, {a})", True),
    "repo.git": ([], "repo.git(r, {a})", True),
}
# F-20261213-keer: the other subprocess attributes beside ``run``, the list-concatenation form with a non-literal right operand
# with the subcommand text as a constant of the enclosing function (found when it names a creation) and with none (never found)
SCAN_ATTRS = ("call", "check_call", "check_output", "Popen")
for _attr in SCAN_ATTRS:
    SCAN_FORMS["subprocess.%s list" % _attr] = ([], 'subprocess.%s(["git", {a}])' % _attr, False)
for _attr in ("run",) + SCAN_ATTRS:
    SCAN_FORMS["non-literal tail, constant in scope: %s" % _attr] = ([], 'def nl(cmd): x = {s}; subprocess.%s(["git", {o}] + cmd)' % _attr, False)
SCAN_FORMS["non-literal tail, no constant in scope"] = ([], 'def nl(cmd): subprocess.run(["git", {o}] + cmd)', True)


def option_prefixes():
    """``[(label, [source text of each argument])]``: no option, each option of ``GIT_OPTIONS`` (the hand table of git 2.50.1)
    with each arity it takes (a separate value, ``--name=value`` in one argument, none), and one unknown option."""
    out = [("none", [])]
    for name, arity in sorted(GIT_OPTIONS.items()):
        if arity in ("sep", "sep-or-eq"):
            out.append(("%s <v>" % name, [repr(name), repr("v")]))
        if arity in ("sep-or-eq", "eq", "end-or-eq"):
            out.append(("%s=v" % name, [repr(name + "=v")]))
        if arity in ("none", "end", "end-or-eq"):
            out.append((name, [repr(name)]))
    out.append(("unknown", [repr("--bogus-option")]))
    return out


R3_IMPORTS = ("import os\nimport tempfile\nimport unittest\nfrom unittest import mock\n"
              "from tests.helpers import fixture_gitconfig\n")
R3_CALL = 'fixture_gitconfig(os.path.join(os.sep, "x", "home"))'
R3_PLAIN = "\n\nclass Plain(unittest.TestCase):\n    pass\n"
R3_FORMS = ("assign", "patch")
R3_DOCS = (False, True)


def r3_patch(extra=""):
    return '_p = mock.patch.dict(os.environ, {"HOME": "/h", "GIT_CONFIG_GLOBAL": %s%s})\n    _p.start()\n' % (R3_CALL, extra)


def r3_def(body, doc=False):
    return "def setUpModule():\n" + ('    """Doc."""\n' if doc else "") + "    " + body


def r3_cells():
    """``[(label, source)]``: a module source with a real ``setUpModule`` and a plain ``unittest.TestCase`` class. The
    four canonical forms (form x docstring), and the review's members that reach ``setUpModule``: (k) patch-dict entries
    of a stronger config source (P1, P2), (n) a replaced ``os.environ`` (P9), and the drift-like shape (P12)."""
    cells = []
    for form in R3_FORMS:
        for doc in R3_DOCS:
            body = ('os.environ["GIT_CONFIG_GLOBAL"] = %s\n' % R3_CALL) if form == "assign" else r3_patch()
            cells.append(("%s | docstring %s" % (form, "yes" if doc else "no"), R3_IMPORTS + "\n" + r3_def(body, doc) + R3_PLAIN))
    cells.append(("P1 patch entry GIT_CONFIG_PARAMETERS", R3_IMPORTS + "\n" + r3_def(
        r3_patch(', "GIT_CONFIG_PARAMETERS": "\'maintenance.auto=true\'"')) + R3_PLAIN))
    cells.append(("P2 patch entries GIT_CONFIG_COUNT, KEY_0, VALUE_0", R3_IMPORTS + "\n" + r3_def(
        r3_patch(', "GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": "maintenance.auto", "GIT_CONFIG_VALUE_0": "true"')) + R3_PLAIN))
    cells.append(("P9 os.__dict__['environ'] replaced", R3_IMPORTS + 'os.__dict__["environ"] = {}\n\n' + r3_def(
        'os.environ["GIT_CONFIG_GLOBAL"] = %s\n' % R3_CALL) + R3_PLAIN))
    cells.append(("P12 drift-like: global, home first, start, tearDownModule stop", R3_IMPORTS + "_P = None\n\n" + (
        "def setUpModule():\n    global _P\n    home = tempfile.mkdtemp()\n    _P = mock.patch.dict(os.environ, "
        '{"GIT_CONFIG_GLOBAL": fixture_gitconfig(home)})\n    _P.start()\n\n\ndef tearDownModule():\n    _P.stop()\n') + R3_PLAIN))
    return cells


def r3_module(src):
    """The module object of ``src``, exec'd into a fresh namespace. ``import os`` and ``from tests.helpers import ...``
    give stand-ins, so a module-level write such as ``os.__dict__["environ"] = {}`` reaches no real process state."""
    stub_os = types.SimpleNamespace(environ={}, sep=os.sep, path=os.path)
    stub_helpers = types.SimpleNamespace(fixture_gitconfig=lambda home: "/dev/null")
    real_import = builtins.__import__

    def fake_import(name, globs=None, locs=None, fromlist=(), level=0):
        if name == "os":
            return stub_os
        if name == "tests.helpers":
            return stub_helpers
        return real_import(name, globs, locs, fromlist, level)

    ns = {"__builtins__": dict(vars(builtins), __import__=fake_import), "__name__": "tests.cell"}
    exec(compile(src, "<cell>", "exec"), ns)
    ns.pop("__builtins__")
    return types.SimpleNamespace(**ns)


def trace_children(tmp, name, run):
    """The argv lists of every ``child_start`` event of the git commands ``run(extra_env)`` starts; the trace is
    asserted live (a ``start`` event exists)."""
    trace = os.path.join(tmp, "trace-%s.jsonl" % name)
    with mock.patch.dict(os.environ, {"GIT_TRACE2_EVENT": trace}):
        run({"GIT_TRACE2_EVENT": trace})
    with open(trace, encoding="utf-8") as fh:
        events = [json.loads(line) for line in fh.read().split("\n") if line.strip()]
    assert any(e.get("event") == "start" for e in events), "the trace is not live"
    return events, [e.get("argv", []) for e in events if e.get("event") == "child_start"]


def has_maintenance(children):
    return any(MAINT & set(argv) for argv in children)


def snapshot(top):
    """Every entry under ``top`` by relative path: regular files with their bytes, links with their text, never
    followed and never opened (a FIFO is not read)."""
    out = {}
    for dirpath, dirnames, filenames in os.walk(top, followlinks=False):
        for name in dirnames + filenames:
            p = os.path.join(dirpath, name)
            mode = os.lstat(p).st_mode
            rel = os.path.relpath(p, top)
            if stat.S_ISLNK(mode):
                out[rel] = ("l", os.readlink(p))
            elif stat.S_ISREG(mode):
                with open(p, "rb") as fh:
                    out[rel] = ("f", fh.read())
            elif stat.S_ISDIR(mode):
                out[rel] = ("d",)
            else:
                out[rel] = ("o", stat.S_IFMT(mode))
    return out


class FixtureGitConfigTest(GitIsolatedTestCase):
    def kinds(self):
        """``(name, run)`` for each way a fixture creates a repository; each run also commits (and pushes)."""
        def sub(*args):  # the environment is read at the call, so the trace variable of the run is in it
            subprocess.run(["git"] + list(args), env=dict(os.environ, LC_ALL="C", **IDENTITY), check=True, stdout=subprocess.PIPE,
                           stderr=subprocess.PIPE)

        def made(name):
            path = os.path.join(self.tmp, name)
            os.mkdir(path)
            return path

        def k_make_repo(_e):
            r = make_repo(made("k1"))
            commit_all(r, "c")

        def k_helper_init(_e):
            r = made("k2")
            git(r, "init", "-q", "-b", "main")
            git(r, "commit", "-q", "--allow-empty", "-m", "m")

        def k_subprocess_init(_e):
            r = made("k3")
            sub("init", "-q", "-b", "main", r)
            sub("-C", r, "commit", "-q", "--allow-empty", "-m", "m")

        def k_clone(_e):
            src = make_repo(made("k4src"))
            dst = os.path.join(self.tmp, "k4dst")
            git(self.tmp, "clone", "-q", "--", src, dst)
            git(dst, "commit", "-q", "--allow-empty", "-m", "m")

        def k_bare_push(_e):
            r = make_repo(made("k5"))
            bare = os.path.join(self.tmp, "k5.git")
            git(self.tmp, "init", "-q", "--bare", "--", bare)
            commit_all(r, "c")
            git(r, "push", "-q", bare, "main")

        def k_worktree(_e):
            r = make_repo(made("k6"))
            wt = os.path.join(self.tmp, "k6wt")
            git(r, "worktree", "add", "-q", "--detach", "--", wt)
            git(wt, "commit", "-q", "--allow-empty", "-m", "m")

        return [("make_repo", k_make_repo), ("helpers init", k_helper_init), ("subprocess init", k_subprocess_init),
                ("clone", k_clone), ("bare remote and push", k_bare_push), ("worktree add", k_worktree)]

    def test_global_fixture_file_holds_only_the_two_keys(self):  # B1, V4
        print("git version: %s" % subprocess.run(["git", "--version"], stdout=subprocess.PIPE).stdout.decode().strip())
        self.assertEqual(sorted(git(self.work, "config", "--global", "--list").split("\n")),
                         ["gc.auto=0", "maintenance.auto=false"])
        self.assertEqual(os.environ["GIT_CONFIG_GLOBAL"], os.path.join(self.tmp, "gitconfig"))
        with open(os.path.join(self.tmp, "gitconfig"), "rb") as fh:
            self.assertEqual(fh.read(), EXPECTED_TEXT.encode("utf-8"))
        self.assertEqual(os.environ["GIT_CONFIG_NOSYSTEM"], "1")
        self.assertEqual(os.environ["HOME"], os.path.join(self.tmp, "home"))
        for name in CLEARED_ENV:
            self.assertNotIn(name, os.environ)

    def test_make_repo_writes_the_keys_locally(self):  # B2
        r = make_repo(self.work)
        self.assertEqual(git(r, "config", "--local", "--get", "maintenance.auto"), "false")
        self.assertEqual(git(r, "config", "--local", "--get", "gc.auto"), "0")
        with open(os.path.join(r, ".git", "config"), encoding="utf-8") as fh:
            text = fh.read()
        self.assertIn("\tauto = false\n", text)
        self.assertIn("\tauto = 0\n", text)

    def test_no_maintenance_child_in_any_creation_kind(self):  # B3, M1
        for name, run in self.kinds():
            with self.subTest(kind=name):
                events, children = trace_children(self.tmp, name.replace(" ", "-"), run)
                self.assertFalse(has_maintenance(children), (name, children))
                if name == "bare remote and push":  # M1: the receive-pack child ran and started no maintenance
                    starts = [e.get("argv", [""])[0] for e in events if e.get("event") == "start"]
                    self.assertIn("git-receive-pack", starts)

    def test_constructed_env_on_make_repo_tree(self):  # B4
        r = make_repo(self.work)
        env = {"PATH": os.environ["PATH"], "HOME": os.environ["HOME"], "GIT_CONFIG_NOSYSTEM": "1",
               "GIT_CONFIG_GLOBAL": "/dev/null", "LC_ALL": "C"}
        env.update(IDENTITY)
        _events, children = trace_children(self.tmp, "b4", lambda e: subprocess.run(
            ["git", "-C", r, "commit", "-q", "--allow-empty", "-m", "m"], env=dict(env, **e), check=True))
        self.assertFalse(has_maintenance(children), children)

    def test_oracle_sees_maintenance_without_the_keys(self):  # B5m, M2
        bare_env = {"GIT_CONFIG_GLOBAL": "/dev/null"}
        r = os.path.join(self.tmp, "nokeys")
        os.mkdir(r)
        with git_guard.unguarded():  # the oracle runs git without the fixture keys on purpose (the run-time guard refuses that)
            git(r, "init", "-q", "-b", "main", env=bare_env)
        _events, children = trace_children(self.tmp, "b5m", lambda e: git(
            r, "commit", "-q", "--allow-empty", "-m", "m", env=dict(bare_env, **e)))
        print("M2 children: %s" % [c for c in children if MAINT & set(c)])
        self.assertTrue(has_maintenance(children), children)

    def test_generated_inherited_env(self):  # G3
        rng = random.Random(20261126)
        letters = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
        noise = {"GIT_ZZ" + "".join(rng.choice(letters) for _ in range(8)): "".join(rng.choice("ab/ .x") for _ in range(6))
                 for _ in range(60)}
        self.assertGreaterEqual(len(noise), 50)
        inherited = dict(noise)
        inherited.update({name: os.path.join(self.tmp, "nowhere") for name in CLEARED_ENV})
        inherited["GIT_CONFIG_GLOBAL"] = "/dev/null"

        class Probe(GitIsolatedTestCase):
            def runTest(self):
                pass

        probe = Probe()
        with mock.patch.dict(os.environ, inherited):
            probe.setUp()
            try:
                self.assertEqual(os.environ["GIT_CONFIG_GLOBAL"], os.path.join(probe.tmp, "gitconfig"))
                self.assertEqual(os.environ["GIT_CONFIG_NOSYSTEM"], "1")
                for name in CLEARED_ENV:
                    self.assertNotIn(name, os.environ)
                for name in noise:
                    self.assertNotIn(name, os.environ)  # main's setUp removes every inherited GIT_* name (F-20261128-3cbb)

                def run(_e):
                    r = make_repo(probe.work)
                    commit_all(r, "c")

                _events, children = trace_children(probe.tmp, "g3", run)
                self.assertFalse(has_maintenance(children), children)
            finally:
                probe.doCleanups()

    def test_generated_inherited_config_injection(self):  # G3, F7: real GIT_CONFIG_* variables, not only random names
        rng = random.Random(20261128)
        cases = 60
        settings = [("maintenance.auto", "true"), ("gc.auto", "1"), ("color.ui", "always"), ("core.abbrev", "12")]
        system_file = os.path.join(self.tmp, "system.cfg")
        with open(system_file, "w", encoding="utf-8") as fh:
            fh.write("[maintenance]\n\tauto = true\n")
        sample = {"count": 0, "parameters": 0, "system": 0}

        class Probe(GitIsolatedTestCase):
            def runTest(self):
                pass

        for n in range(cases):
            env = {}
            kinds = [k for k in ("count", "parameters", "system") if rng.random() < 0.5] or ["count"]
            if "count" in kinds:
                entries = [rng.choice(settings) for _ in range(rng.randint(0, 3))]
                entries.insert(rng.randint(0, len(entries)), ("maintenance.auto", "true"))
                env["GIT_CONFIG_COUNT"] = str(len(entries))
                for i, (k, v) in enumerate(entries):
                    env["GIT_CONFIG_KEY_%d" % i] = k
                    env["GIT_CONFIG_VALUE_%d" % i] = v
                if rng.random() < 0.5:  # a pair beyond the count: git ignores it, the fixture still removes it
                    env["GIT_CONFIG_KEY_%d" % (len(entries) + 2)] = "maintenance.auto"
                    env["GIT_CONFIG_VALUE_%d" % (len(entries) + 2)] = "true"
            if "parameters" in kinds:
                env["GIT_CONFIG_PARAMETERS"] = "'maintenance.auto=true'" + (" 'gc.auto=1'" if rng.random() < 0.5 else "")
            if "system" in kinds:
                env["GIT_CONFIG_SYSTEM"] = system_file
            for k in kinds:
                sample[k] += 1
            with self.subTest(case=n, kinds=kinds):
                inherited = dict(env, GIT_CONFIG_GLOBAL="/dev/null")
                with mock.patch.dict(os.environ, inherited):
                    # the oracle can fail: without the fixture the injected key wins (system file read as well)
                    if "system" in kinds and "count" not in kinds and "parameters" not in kinds:
                        raw = git(self.work, "config", "--get", "maintenance.auto", env={"GIT_CONFIG_NOSYSTEM": "0"})
                    else:
                        raw = git(self.work, "config", "--get", "maintenance.auto")
                    self.assertEqual(raw, "true")
                    probe = Probe()
                    probe.setUp()
                    try:
                        for name in env:
                            self.assertNotIn(name, os.environ)
                        self.assertEqual(os.environ["GIT_CONFIG_GLOBAL"], os.path.join(probe.tmp, "gitconfig"))
                        self.assertEqual(git(probe.work, "config", "--get", "maintenance.auto"), "false")
                        self.assertEqual(git(probe.work, "config", "--get", "gc.auto"), "0")
                    finally:
                        probe.doCleanups()
        self.assertGreater(min(sample.values()), 5, sample)  # each real variable was generated many times

    def test_every_repository_creation_is_covered(self):  # B6, the whole class
        calls = creation_calls(TESTS_DIR)
        # a smoke check only (F-20261213-fzis): a count cannot notice a creation in a form the scan misses; the forms are
        # pinned by test_creation_scan_forms and test_scan_finds_the_known_members, and the acceptance of a class is the
        # run-time guard (tests/git_guard.py), never this lint
        self.assertGreaterEqual(len(calls), 100)
        self.assertEqual(uncovered(calls), [])

    def test_exempt_entries_still_needed(self):  # B6: an EXEMPT entry whose class is now covered is stale
        for (rel, cls), request in EXEMPT.items():
            with self.subTest(rel=rel, cls=cls):
                self.assertTrue(any(r == rel and c == cls for r, _l, c, _f in creation_calls(TESTS_DIR)), request)
                self.assertFalse(covered(rel, cls), "%s is covered now: drop %s" % (cls, request))

    def test_covered_rule_by_examples(self):  # R3b: the class rule of covered(), on typed cases
        class Plain(unittest.TestCase):
            pass

        class Isolated(GitIsolatedTestCase):
            pass

        fake = types.SimpleNamespace(Plain=Plain, Isolated=Isolated, notaclass=3)
        load = {"tests.x": fake}.__getitem__
        self.assertTrue(covered("tests/x.py", "Isolated", load))
        self.assertFalse(covered("tests/x.py", "Plain", load))
        self.assertFalse(covered("tests/x.py", "notaclass", load))
        self.assertFalse(covered("tests/x.py", "nothere", load))
        self.assertFalse(covered("tests/x.py", None, load))

    def test_covered_never_reads_a_set_up_module(self):  # R3a (F-R3-1): generated; a setUpModule never covers a creation
        class Isolated(GitIsolatedTestCase):
            pass

        cells = r3_cells()
        # hand-typed: form {assign, patch} x docstring {no, yes} = 2 * 2, plus P1, P2, P9 and P12
        self.assertEqual(len(cells), 2 * 2 + 4)
        self.assertEqual(len({label for label, _src in cells}), len(cells))
        for label, src in cells:
            with self.subTest(cell=label):
                mod = r3_module(src)
                self.assertTrue(callable(mod.setUpModule), src)  # a real setUpModule, defined by exec
                mod.Isolated = Isolated
                load = {"tests.cell": mod}.__getitem__
                self.assertFalse(covered("tests/cell.py", "Plain", load), src)
                self.assertTrue(covered("tests/cell.py", "Isolated", load), src)

    def test_real_setup_modules_classification(self):  # R3c: every tests/*.py that defines setUpModule
        found = {}
        creating = {}
        for rel, _line, cls, _func in creation_calls(TESTS_DIR):
            creating.setdefault(rel, set()).add(cls)
        for fn in sorted(os.listdir(TESTS_DIR)):
            if fn.endswith(".py"):
                with open(os.path.join(TESTS_DIR, fn), encoding="utf-8") as fh:
                    tree = ast.parse(fh.read())
                if any(isinstance(n, ast.FunctionDef) and n.name == "setUpModule" for n in tree.body):
                    rel = "tests/" + fn
                    mod = importlib.import_module("tests." + fn[:-3])
                    # covered exactly when the class is a GitIsolatedTestCase subclass (read here from the class's MRO)
                    found[rel] = {cls: covered(rel, cls) for cls in sorted(creating.get(rel, ()), key=lambda c: c or "")}
                    for cls, verdict in found[rel].items():
                        if cls is not None:
                            self.assertEqual(verdict, GitIsolatedTestCase in getattr(mod, cls).__mro__, cls)
        # hand-typed: test_drift_lib's MergedAt is a GitIsolatedTestCase since Task L2.1a-RT (it was EXEMPT, Rq-L2-2), as Fresh is;
        # the class None is its setUpModule's make_repo (F-20261213-fyiu), never covered by a class: EXEMPT carries it
        self.assertEqual(found, {"tests/test_drift_lib.py": {None: False, "MergedAt": True, "Fresh": True}})

    def test_no_unused_module_function(self):  # F10, R2-2, R3e: every module-level function, import and constant is used
        with open(os.path.abspath(__file__), encoding="utf-8") as fh:
            tree = ast.parse(fh.read())
        defined = {n.name for n in tree.body if isinstance(n, ast.FunctionDef)}
        constants = {t.id for n in tree.body if isinstance(n, ast.Assign) for t in n.targets if isinstance(t, ast.Name)}
        imported = set()
        for n in tree.body:
            if isinstance(n, ast.Import):
                imported.update((a.asname or a.name).split(".")[0] for a in n.names)
            elif isinstance(n, ast.ImportFrom):
                imported.update(a.asname or a.name for a in n.names)
        used = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load)}
        self.assertEqual(sorted(defined - used), [])
        self.assertEqual(sorted(constants - used), [])
        self.assertEqual(sorted(imported - used), [])

    def test_creation_scan_forms(self):  # B6 scan: every form of a creation call, found on a typed source file
        os.mkdir(os.path.join(self.tmp, "scan"))
        lines = [
            'git(r, "init", "-q")',                                   # 1: found (the old forms)
            'git(r, "clone", "-q", a, b)',                            # 2
            'subprocess.run(["git", "init", "-q", r])',               # 3
            'subprocess.run(["git", "clone", a, b])',                 # 4
            'git(r, "-C", d, "init")',                                # 5: found (-C before the subcommand)
            'git(r, "-C", d, "clone", a, b)',                         # 6
            'subprocess.run(["git", "-C", d, "init", "-q"])',         # 7
            'subprocess.check_call(["git", "-C", d, "clone", a, b])', # 8
            'git(r, "-C", d, "status")',                              # 9: not a creation
            'git(r, "status", "init")',                               # 10
            'subprocess.run(["git", "-C", d, "commit"])',             # 11
            'subprocess.run(["git", "commit", "init"])',              # 12
            'git(r, "-C", "init")',                                   # 13: -C takes the directory "init"; no subcommand
            'subprocess.run(["git", "-C"])',                          # 14
            'git(r)',                                                 # 15
        ]
        with open(os.path.join(self.tmp, "scan", "x.py"), "w", encoding="utf-8") as fh:
            fh.write("\n".join(lines) + "\n")
        self.assertEqual([line for _rel, line, _cls, _func in creation_calls(os.path.join(self.tmp, "scan"))],
                         [1, 2, 3, 4, 5, 6, 7, 8])
        # F-20261213-fzis, F-20261210-84ix: one typed cell per new form, each found (a line ending "# found") and its negative
        # (the other lines of the cell); the expected lines are read from the markers, never from a count
        for label, cell in (
            ("helpers.git", ["from tests import helpers",
                             'helpers.git(r, "init", "-q")  # found',
                             'helpers.git(r, "status")']),
            ("import as alias, from import as alias", ["import tests.helpers as h1", "from tests import helpers as h2",
                                                      'h1.git(r, "init")  # found',
                                                      'h2.git(r, "clone", a, b)  # found',
                                                      'h1.git(r, "status")',
                                                      'h2.git(r, "commit")']),
            ("git imported as a name", ["from tests.helpers import git as run_git",
                                        'run_git(r, "init")  # found',
                                        'run_git(r, "status")',
                                        'other(r, "init")']),
            ("an unrelated object's .git attribute is not the helper (self, repo, an alias of os, an unimported name)",
             ["import os as h1", 'self.git(r, "init")', 'repo.git(r, "init")', 'h1.git(r, "init")', 'helper.git(r, "init")']),
            ("list concatenation with a literal right operand", ['subprocess.run(["git", "-C", d] + ["init", "-q"])  # found',
                                                                  'subprocess.run(["git"] + ["init"])  # found',
                                                                  'subprocess.run(["git", "clone"] + more)  # found',
                                                                  'subprocess.run(["git"] + ["status"])',
                                                                  'subprocess.run(["git", "-C", d] + ["commit"] + ["init"])']),
            ("list concatenation with a non-literal right operand: an init constant in the enclosing function",
             ["def a(cmd):",
              '    subprocess.run(["git", "-C", d] + cmd)',
              "def b(cmd):",
              '    subprocess.run(["git", "-C", d] + cmd)  # found',
              '    x = "init"',
              "def c(cmd):",
              '    subprocess.run(["git", "status"] + cmd)',
              '    x = "clone"']),
            # F-20261213-keer (S1b): the hint scope is every function that encloses the call, up to the outermost; at module level, the module
            ("hint scope: the innermost function", ["def f(cmd):", '    x = "init"', '    subprocess.run(["git"] + cmd)  # found']),
            ("hint scope: an outer function's constant counts for a nested function",
             ["def outer():", '    x = "init"', "    def inner(cmd):", '        subprocess.run(["git"] + cmd)  # found', "    inner(x)"]),
            ("hint scope: two levels up", ["def a():", '    x = "clone"', "    def b():", "        def c(cmd):",
                                           '            subprocess.run(["git", "-C", d] + cmd)  # found']),
            ("hint scope: a call at module level and a constant at module level", ['x = "submodule"', 'subprocess.run(["git"] + cmd)  # found']),
            ("hint scope: no creation constant anywhere", ["def outer():", '    x = "status"', "    def inner(cmd):",
                                                           '        subprocess.run(["git"] + cmd)', "    inner(x)"]),
            ("hint scope: a module-level constant does not reach a call inside a function (a listed limit)",
             ['x = "init"', "def f(cmd):", '    subprocess.run(["git"] + cmd)']),
            # F-20261213-9tjb (S3a): five forms the scan does not read, each a listed limit
            ("limit: the argv as the keyword args=", ['subprocess.run(args=["git", "init"])']),
            ("limit: a tuple argv", ['subprocess.run(("git", "init"))']),
            ("limit: an argv held in a local variable of the same function", ["def f():", '    cmd = ["git", "init"]', "    subprocess.run(cmd)"]),
            ("limit: a subprocess module alias", ["import subprocess as sp", 'sp.run(["git", "init"])']),
            ("limit: from subprocess import <attr>", ["from subprocess import run", 'run(["git", "init"])']),
            # F-20261213-hkbe: the scan reads the guard's option lists, never its pass list; the options git 2.50.1 takes that the guard
            # does not list count as unknown options (a creation constant after them is found)
            ("the guard passes git --help init, the scan reports it (fail closed)",
             ['subprocess.run(["git", "--help", "init"])  # found', 'git(r, "--version", "clone", a)  # found', 'git(r, "--help", "status")']),
            ("options git 2.50.1 accepts that the guard does not list", ['git(r, "--no-literal-pathspecs", "init")  # found',
                                                                         'git(r, "--shallow-file", "p", "clone", a)  # found',
                                                                         'git(r, "--shallow-file", "p", "status")',
                                                                         'git(r, "--no-literal-pathspecs", "status")']),
            ("submodule", ['git(r, "submodule", "add", u)  # found', 'subprocess.run(["git", "submodule", "update"])  # found',
                           'git(r, "-C", d, "submodule", "init")  # found']),
            ("global options before the subcommand", ['git(r, "-c", "k=v", "init")  # found',
                                                      'git(r, "--git-dir=x", "--no-pager", "clone", a)  # found',
                                                      'subprocess.run(["git", "--bare", "-C", d, "init"])  # found',
                                                      'git(r, "--bogus-option", "init")  # found',
                                                      'git(r, "--bogus-option", "status")',
                                                      'git(r, "-c", "init", "status")']),
            ("a wrapper of *args", ["def w(*a):", "    git(r, *a)", 'w("init", "-q")  # found', 'w("status")']),
            ("a wrapper of a root and *args (raw)", ["def w(root, *a):", '    subprocess.run(["git", "-C", root] + list(a))',
                                                    'w(r, "init")  # found', 'w(r, "clone", x, y)  # found',
                                                    'w(r, "status")', 'w("init")']),
            ("a wrapper of a list parameter", ["def w(cmd):", '    subprocess.run(["git"] + cmd)',
                                              'w(["init", "-q"])  # found', 'w("init")  # found', 'w(["status"])', "w(cmd_var)"]),
            # F-20261213-keer: the creation constant "init" of outer() reaches the call inside sub (the widened hint scope), so line 3 is found too
            ("a nested wrapper (sub)", ["def outer():", "    def sub(*args):", '        subprocess.run(["git"] + list(args), check=True)  # found',
                                       '    sub("init", "-q")  # found', '    sub("status")']),
            ("a method wrapper", ["class T:", "    def run(self, root, *a):", "        git(root, *a)", "    def t(self):",
                                  '        self.run(r, "init")  # found', '        self.run(r, "status")', '        run(r, "init")']),
            ("the basemover _git shape (on #75, not on main)",
             ["def _git(d, *args, stdin=None):",
              '    return subprocess.run(["git", "-C", d] + list(args), env=ENV, input=stdin, capture_output=True, text=True, timeout=120)',
              '_git(d, "init", "-q", "-b", "main")  # found', '_git(".", "clone", "-q", "--bare", src, dst)  # found',
              '_git(d, "add", name)']),
            ("a wrapper that reaches git through helpers.git", ["from tests import helpers", "def w(root, *a):", "    helpers.git(root, *a)",
                                                                'w(r, "init")  # found', 'w(r, "status")']),
            ("a wrapper of a wrapper (raw, rawok): the two levels the scan resolves",
             ["def raw(root, *args):", '    subprocess.run(["git", "-C", root] + list(args))',
              "def rawok(root, *args):", "    raw(root, *args)", 'raw(r, "init")  # found', 'rawok(r, "init")  # found', 'rawok(r, "status")']),
            ("a chain of three wrappers is a listed limit: the third is not found",
             ["def inner(*a):", '    subprocess.run(["git"] + list(a))', "def mid(*a):", "    inner(*a)", "def top(*a):", "    mid(*a)",
              'inner("init")  # found', 'mid("init")  # found', 'top("init")']),
            ("a wrapper that never takes the subcommand from its parameters adds nothing",
             ["def w(root):", '    git(root, "status")', 'w("init")', 'w(r)']),
            ("a wrapper never called with a creation adds nothing", ["def w(*a):", "    git(r, *a)", 'w("status")', 'w("commit", "-m", "init")']),
        ):
            with self.subTest(cell=label):
                expected = [i + 1 for i, text in enumerate(cell) if text.endswith("# found")]
                self.assertEqual([line for line, _cls, _func in self.scan("\n".join(cell) + "\n")], expected)

    def scan(self, src):
        """``[(line, class, function)]`` of ``creation_calls`` on one typed source file in a fresh directory of the sandbox."""
        d = tempfile.mkdtemp(dir=self.tmp)
        with open(os.path.join(d, "x.py"), "w", encoding="utf-8") as fh:
            fh.write(src)
        return [(line, cls, func) for _rel, line, cls, func in creation_calls(d)]

    def test_creation_scan_product(self):  # S1, S2: form x subcommand x option before it, generated, seeded; one file per form
        rng = random.Random(20261213)
        options = option_prefixes()
        # by hand from GIT_OPTIONS: no option; 3 sep (x1) + 5 sep-or-eq (x2) + 1 eq + end-or-eq (x2) + 14 none + 7 end; one unknown
        self.assertEqual(len(options), 1 + (3 + 5 * 2 + 1 + 2 + 14 + 7) + 1)
        self.assertEqual(len(SCAN_FORMS), 13 + 4 + 5 + 1)  # the old 13, four subprocess attrs, five non-literal forms, one without a constant
        for form, (header, template, never) in sorted(SCAN_FORMS.items()):
            cells = [(sub, opt) for sub in SCAN_SUBS for opt in options]
            rng.shuffle(cells)
            lines = list(header)
            expected = []
            labels = {}
            for sub, (olabel, oargs) in cells:
                args = oargs + [repr(sub)] + (["'-q'"] if sub in HAND_CREATIONS else [])
                lines.append(template.format(a=", ".join(args), o=", ".join(oargs), s=repr(sub)))
                labels[len(lines)] = "%s after %s" % (sub, olabel)
                if sub in HAND_CREATIONS and not never:
                    expected.append(len(lines))
            found = [line for line, _cls, _func in self.scan("\n".join(lines) + "\n")]
            with self.subTest(form=form):
                self.assertEqual(len(cells), len(SCAN_SUBS) * len(options))
                self.assertEqual([labels[n] for n in sorted(set(found) ^ set(expected))], [])
                self.assertEqual(found, expected)

    def test_module_level_helper_rule(self):  # S4: a creation in a module-level function counts at each call site, under the caller's class
        iso = type("Iso", (GitIsolatedTestCase,), {})
        plain = type("Plain", (unittest.TestCase,), {})
        load = {"tests.x": types.SimpleNamespace(Iso=iso, Plain=plain)}.__getitem__
        helper = ["def mk(r):", '    git(r, "init")']
        for label, body, sites, problems in (
            ("called from a GitIsolatedTestCase method", ["class Iso:", "    def test(self):", "        mk(r)"], [(5, "Iso", "test")], []),
            ("called from a plain TestCase", ["class Plain:", "    def test(self):", "        mk(r)"], [(5, "Plain", "test")],
             ["tests/x.py:5 Plain"]),
            ("called at module level", ["mk(r)"], [(3, None, None)], ["tests/x.py:3 module level (None)"]),
            ("called from setUpModule", ["def setUpModule():", "    mk(r)"], [(4, None, "setUpModule")],
             ["tests/x.py:4 module level (setUpModule)"]),
            ("never called: reported at the creation, as module level", [], [(2, None, "mk")], ["tests/x.py:2 module level (mk)"]),
            ("called from both a GitIsolatedTestCase and a plain TestCase",
             ["class Iso:", "    def test(self):", "        mk(r)", "class Plain:", "    def test(self):", "        mk(r)"],
             [(5, "Iso", "test"), (8, "Plain", "test")], ["tests/x.py:8 Plain"]),
            # F-20261213-fyiu: through every level (it was one level): the middle function is a creator, reported at its call sites
            ("called through another module-level function from a GitIsolatedTestCase method",
             ["def other(r):", "    mk(r)", "class Iso:", "    def test(self):", "        other(r)"], [(7, "Iso", "test")], []),
            ("called through another module-level function from a plain TestCase",
             ["def other(r):", "    mk(r)", "class Plain:", "    def test(self):", "        other(r)"], [(7, "Plain", "test")],
             ["tests/x.py:7 Plain"]),
            ("called through two module-level functions from a plain TestCase",
             ["def other(r):", "    mk(r)", "def third(r):", "    other(r)", "class Plain:", "    def test(self):", "        third(r)"],
             [(9, "Plain", "test")], ["tests/x.py:9 Plain"]),
            ("called through another module-level function that nothing calls: reported at the middle function",
             ["def other(r):", "    mk(r)"], [(4, None, "other")], ["tests/x.py:4 module level (other)"]),
            ("a creation in a nested function of a method is the method's class; the uncalled helper beside it is reported",
             ["class Iso:", "    def test(self):", "        def inner():", '            git(r, "clone", a, b)'],
             [(2, None, "mk"), (6, "Iso", "inner")], ["tests/x.py:2 module level (mk)"]),
        ):
            with self.subTest(cell=label):
                src = "\n".join(helper + body) + "\n"
                found = self.scan(src)
                self.assertEqual(found, sites)
                self.assertEqual(uncovered([("tests/x.py", line, cls, func) for line, cls, func in found], load), problems)

    def test_creating_helper_calls(self):  # F-20261213-fyiu: a call of make_repo, cached_history or root_forms is a creation at its call site
        iso = type("Iso", (GitIsolatedTestCase,), {})
        plain = type("Plain", (unittest.TestCase,), {})
        load = {"tests.x": types.SimpleNamespace(Iso=iso, Plain=plain)}.__getitem__
        forms = (  # (label, header, call text); the helper name is NAME
            ("bare name", ["from tests.helpers import NAME"], "NAME(r)"),
            ("bare name as an alias", ["from tests.helpers import NAME as q"], "q(r)"),
            ("helpers.NAME", ["from tests import helpers"], "helpers.NAME(r)"),
            ("import tests.helpers as alias", ["import tests.helpers as th"], "th.NAME(r)"),
            ("from tests import helpers as alias", ["from tests import helpers as hh"], "hh.NAME(r)"),
        )
        callers = (  # (label, body with CALL, class, function, whether the class is a GitIsolatedTestCase)
            ("an isolated method", ["class Iso:", "    def test(self):", "        CALL  # found"], "Iso", "test", True),
            ("a plain method", ["class Plain:", "    def test(self):", "        CALL  # found"], "Plain", "test", False),
            ("a same-module helper called from an isolated method",
             ["def mk(r):", "    CALL", "class Iso:", "    def test(self):", "        mk(r)  # found"], "Iso", "test", True),
            ("a same-module helper called from a plain method",
             ["def mk(r):", "    CALL", "class Plain:", "    def test(self):", "        mk(r)  # found"], "Plain", "test", False),
            ("a helper behind a helper, called from a plain method",
             ["def mk(r):", "    CALL", "def mk2(r):", "    mk(r)", "class Plain:", "    def test(self):", "        mk2(r)  # found"],
             "Plain", "test", False),
        )
        self.assertEqual(len(MAKERS), 3)
        self.assertEqual(len(forms) * len(callers) * len(MAKERS), 75)  # 5 forms x 5 callers x 3 helpers, by hand
        for name in MAKERS:
            for flabel, header, call in forms:
                for clabel, body, cls, func, isolated in callers:
                    cell = [h.replace("NAME", name) for h in header] + [b.replace("CALL", call.replace("NAME", name)) for b in body]
                    expected = [(i + 1, cls, func) for i, text in enumerate(cell) if text.endswith("# found")]
                    with self.subTest(helper=name, form=flabel, caller=clabel):
                        found = self.scan("\n".join(cell) + "\n")
                        self.assertEqual(found, expected)
                        problems = [] if isolated else ["tests/x.py:%d %s" % (expected[0][0], cls)]
                        self.assertEqual(uncovered([("tests/x.py", line, c, f) for line, c, f in found], load), problems)
        for label, cell in (  # nothing: not a creating helper, or not the helper of tests/helpers.py
            ("a helper of tests.helpers that does not create", ["from tests.helpers import commit_all", "class Plain:", "    def test(self):",
                                                              "        commit_all(r, 'x')"]),
            ("make_repo without an import (any local function of that name)", ["class Plain:", "    def test(self):", "        make_repo(r)"]),
            ("make_repo imported from another module", ["from tests.other import make_repo", "class Plain:", "    def test(self):",
                                                       "        make_repo(r)"]),
            ("self.make_repo", ["from tests.helpers import make_repo", "class Plain:", "    def test(self):", "        self.make_repo(r)"]),
            ("obj.make_repo", ["from tests.helpers import make_repo", "class Plain:", "    def test(self):", "        obj.make_repo(r)"]),
            ("a name that only ends like a creating helper", ["from tests.helpers import make_repo", "class Plain:", "    def test(self):",
                                                              "        remake_repo(r)"]),
            ("helpers.<other name>", ["from tests import helpers", "class Plain:", "    def test(self):", "        helpers.commit_all(r, 'x')"]),
            ("the name used as a value, not called", ["from tests.helpers import make_repo", "class Plain:", "    def test(self):",
                                                       "        f = make_repo"]),
        ):
            with self.subTest(cell=label):
                self.assertEqual(self.scan("\n".join(cell) + "\n"), [])

    def test_is_creation_exact_types(self):  # S7 (stream-common :63): ast.Call only; the tests directory exactly str
        call = ast.parse('git(r, "init")').body[0].value

        class SubCall(ast.Call):
            pass

        self.assertIs(is_creation(call), True)
        self.assertIs(is_creation(ast.parse('git(r, "status")').body[0].value), False)
        for bad in (ast.Name(id="git"), ast.parse("x").body[0], ast.parse('git(r, "init")'), "git(r, 'init')", None, 3, b"git",
                    [call], SubCall(func=call.func, args=call.args, keywords=[])):
            with self.subTest(type=type(bad).__name__):
                with self.assertRaises(TypeError):
                    is_creation(bad)

        class Sub(str):
            pass

        d = os.path.join(self.tmp, "types")
        os.mkdir(d)
        with open(os.path.join(d, "x.py"), "w", encoding="utf-8") as fh:
            fh.write('git(r, "init")\n')
        self.assertEqual(creation_calls(d), [("tests/x.py", 1, None, None)])
        for bad in (os.fsencode(d), PurePosixPath(d), Sub(d), None, 3, [d]):
            with self.subTest(type=type(bad).__name__):
                with self.assertRaises(TypeError):
                    creation_calls(bad)

    def test_s7a_is_creation_module_and_scope_exact_types(self):  # S7a (:63): module exactly _Module or None; scope exactly Module, FunctionDef, AsyncFunctionDef or None
        call = ast.parse('subprocess.run(["git"] + cmd)').body[0].value
        tree = ast.parse("x = 'init'\n")
        func = ast.parse("def f(cmd):\n    x = 'init'\n").body[0]
        afunc = ast.parse("async def f(cmd):\n    x = 'init'\n").body[0]

        class SubModule(_Module):
            pass

        class SubFunc(ast.FunctionDef):
            pass

        sub_func = SubFunc(**{field: getattr(func, field) for field in func._fields})
        for scope in (None, tree, func, afunc):
            with self.subTest(scope=type(scope).__name__):
                self.assertIs(is_creation(call, _Module(), scope), scope is not None)
        self.assertIs(is_creation(call, None, func), True)
        for bad in (SubModule(), types.SimpleNamespace(git_names={"git"}, helper_names={"helpers"}, wrappers={}, hints={}), {}, "module", 3, b"x"):
            with self.subTest(module=type(bad).__name__):
                with self.assertRaises(TypeError):
                    is_creation(call, bad, func)
        for bad in (sub_func, ast.Name(id="x"), ast.Expr(value=ast.Constant(1)), call, "def f(): pass", [func], (func,), 3, b"x"):
            with self.subTest(scope=type(bad).__name__):
                with self.assertRaises(TypeError):
                    is_creation(call, _Module(), bad)

    def test_s7a_uncovered_calls_exact_types(self):  # S7a (:63): a list of tuples (str, int, str or None, str or None), exactly
        iso = type("Iso", (GitIsolatedTestCase,), {})
        load = {"tests.x": types.SimpleNamespace(Iso=iso)}.__getitem__
        good = ("tests/x.py", 3, "Iso", "t")

        class SubList(list):
            pass

        class SubTuple(tuple):
            pass

        class SubStr(str):
            pass

        class SubInt(int):
            pass

        self.assertEqual(uncovered([good, ("tests/x.py", 4, None, None)], load), ["tests/x.py:4 module level (None)"])
        self.assertEqual(uncovered([], load), [])
        for bad in (SubList([good]), (good,), iter([good]), None, "x", 3, {good}, [list(good)], [good + ("x",)], [good[:3]], [SubTuple(good)],
                    [("tests/x.py", True, "Iso", "t")], [(SubStr("tests/x.py"), 3, "Iso", "t")], [("tests/x.py", SubInt(3), "Iso", "t")],
                    [("tests/x.py", 3, SubStr("Iso"), "t")], [("tests/x.py", 3, "Iso", SubStr("t"))], [("tests/x.py", 3.0, "Iso", "t")],
                    [(b"tests/x.py", 3, "Iso", "t")], [("tests/x.py", 3, 5, "t")], [("tests/x.py", 3, "Iso", 5)], ["x"], [None]):
            with self.subTest(calls=repr(bad)[:60]):
                with self.assertRaises(TypeError):
                    uncovered(bad, load)

    def test_s7a_uncovered_load_must_be_callable(self):  # S7a (:63): load is the module loader: any callable, nothing else
        self.assertEqual(uncovered([], importlib.import_module), [])
        self.assertEqual(uncovered([], lambda name: None), [])
        for bad in (None, 3, "importlib.import_module", {}, [], ("tests.x",)):
            with self.subTest(load=type(bad).__name__):
                with self.assertRaises(TypeError):
                    uncovered([], bad)

    def test_s7a_git_isolation_error_subcommand_and_reason_exact_types(self):  # S7a (:63): exactly str for both; a subclass or any other type is a TypeError
        class SubStr(str):
            pass

        error = git_guard.GitIsolationError("init", "no reason")
        self.assertEqual(str(error), "git init refused: no reason")
        self.assertEqual((error.subcommand, error.reason), ("init", "no reason"))
        for bad in (SubStr("init"), b"init", None, 3, ["init"], PurePosixPath("init")):
            with self.subTest(subcommand=type(bad).__name__):
                with self.assertRaises(TypeError):
                    git_guard.GitIsolationError(bad, "no reason")
        for bad in (SubStr("no reason"), b"no reason", None, 3, ["no reason"], PurePosixPath("no reason")):
            with self.subTest(reason=type(bad).__name__):
                with self.assertRaises(TypeError):
                    git_guard.GitIsolationError("init", bad)

    def walk_cell(self, role, state):
        """``(path, name, creation_calls expected on success)`` of one cell of the walk matrix, built in its own sandbox: ``path`` is the
        directory handed to ``creation_calls``; for the role ``entry`` it holds ``ok.py`` and the entry ``name`` in ``state``; for the
        role ``tests directory`` the directory itself is in ``state``. Skips a cell whose non-UTF-8 name the file system refuses."""
        sandbox = tempfile.mkdtemp(dir=self.tmp)
        other = os.path.join(sandbox, "other")  # a directory outside the tests directory, with a source file that holds a creation
        os.mkdir(other)
        make = 'git(r, "clone", a, b)\n'

        def write(path, data=make.encode("utf-8")):
            with open(path, "wb") as fh:
                fh.write(data)

        write(os.path.join(other, "out.py"))
        try:
            if role == "entry":
                path, name = os.path.join(sandbox, "tests"), "e.py"
                os.mkdir(path)
                write(os.path.join(path, "ok.py"), b'git(r, "init")\n')
                entry = os.path.join(path, name)
                if state == "non-UTF-8 name":
                    name = "e" + FF + ".py"
                    entry = os.path.join(path, name)
                if state in ("regular", "non-UTF-8 name"):
                    write(entry)
                elif state == "non-UTF-8 content":
                    write(entry, make.encode("utf-8") + b"# \xff\n")
                elif state == "directory":
                    os.mkdir(entry)
                elif state == "symlink to inside":
                    os.symlink(os.path.join(path, "ok.py"), entry)
                elif state == "symlink to outside":
                    os.symlink(os.path.join(other, "out.py"), entry)
                elif state == "FIFO":
                    os.mkfifo(entry)
                names = ["ok.py"] + ([name] if state in ("regular", "non-UTF-8 name") else [])
                return path, name, [("tests/" + n, 1, None, None) for n in sorted(names)]
            path = os.path.join(sandbox, "tests" + (FF if state == "non-UTF-8 name" else ""))
            if state in ("directory", "non-UTF-8 name"):
                os.mkdir(path)
                write(os.path.join(path, "ok.py"), b'git(r, "init")\n')
            elif state == "regular":
                write(path)
            elif state in ("symlink to inside", "symlink to outside"):
                real = os.path.join(sandbox, "real")
                os.mkdir(real)
                write(os.path.join(real, "ok.py"), b'git(r, "init")\n')
                os.symlink(real if state.endswith("inside") else other, path)
            elif state == "FIFO":
                os.mkfifo(path)
            return path, os.path.basename(path), [("tests/ok.py", 1, None, None)]
        except OSError as e:
            if e.errno == errno.EILSEQ:
                self.skipTest(SKIP_FF)
            raise

    def test_s9_the_walk_generated_path_matrix(self):  # S9 (:49, :69): role x state at the check; between check and use is a listed limit
        roles = ("entry", "tests directory")
        states = ("absent", "regular", "directory", "symlink to inside", "symlink to outside", "FIFO", "non-UTF-8 name", "non-UTF-8 content")
        cells = [(role, state) for role in roles for state in states if (role, state) != ("tests directory", "non-UTF-8 content")]  # a directory has no content
        verdict = {  # typed by hand: what the walk does with each cell
            ("entry", "absent"): "scanned", ("entry", "regular"): "scanned", ("entry", "directory"): "refused",
            ("entry", "symlink to inside"): "refused", ("entry", "symlink to outside"): "refused", ("entry", "FIFO"): "refused",
            ("entry", "non-UTF-8 name"): "scanned", ("entry", "non-UTF-8 content"): "refused",
            ("tests directory", "absent"): "refused", ("tests directory", "regular"): "refused", ("tests directory", "directory"): "scanned",
            ("tests directory", "symlink to inside"): "refused", ("tests directory", "symlink to outside"): "refused",
            ("tests directory", "FIFO"): "refused", ("tests directory", "non-UTF-8 name"): "scanned"}
        self.assertEqual(sorted(cells), sorted(verdict))
        self.assertEqual(len(cells), 2 * 8 - 1)
        random.Random(20261213).shuffle(cells)
        real_open = os.open
        for role, state in cells:
            with self.subTest(role=role, state=state):
                path, name, expected = self.walk_cell(role, state)
                opened = []

                def hooked(p, *a, **k):
                    opened.append(p)
                    return real_open(p, *a, **k)

                with mock.patch("os.open", hooked):
                    if verdict[(role, state)] == "scanned":
                        self.assertEqual(within(lambda: creation_calls(path)), expected)
                    else:
                        with self.assertRaises(ValueError) as caught:
                            within(lambda: creation_calls(path))
                        self.assertIn(name, str(caught.exception))
                        if state == "non-UTF-8 content":
                            self.assertIn("UTF-8", str(caught.exception))
                if state == "FIFO":
                    self.assertNotIn(os.path.join(path, name), opened)  # a FIFO is never opened
                    self.assertNotIn(path, opened)

    def test_p1_k1_a_4301_digit_option_value(self):  # PC1 K1: the scan and the guard read an option value as text, never as an int
        digits = "9" * 4301
        self.assertEqual(self.scan('git(r, "--shallow-file", "%s", "init")  # found\ngit(r, "-C", "%s", "status")\n' % (digits, digits)),
                         [(1, None, None)])
        d = tempfile.mkdtemp(dir=self.tmp)
        with open(os.path.join(d, "x.py"), "w", encoding="utf-8") as fh:
            fh.write('git(r, "clone", "%s")\n' % digits)
        self.assertEqual(creation_calls(d), [("tests/x.py", 1, None, None)])

    def test_p1_k2_a_code_point_in_a_walked_file_name(self):  # PC1 K2: U+1E030 is a letter on 3.13 and unassigned on 3.9; the verdict is the same
        cp = "\U0001E030"
        d = tempfile.mkdtemp(dir=self.tmp)
        try:
            with open(os.path.join(d, cp + "x.py"), "w", encoding="utf-8") as fh:
                fh.write('git(r, "init")\n')
        except OSError as e:
            if e.errno == errno.EILSEQ:
                self.skipTest(SKIP_FF)
            raise
        self.assertEqual(creation_calls(d), [("tests/" + cp + "x.py", 1, None, None)])

    def test_scan_numbers_unicode_and_syntax(self):  # S6, S8: K1 (int limit), K2 (Unicode version), K3 (ExceptionGroup)
        huge = ast.Constant(value=10 ** 4300)  # 4301 digits: str() of it raises ValueError on 3.11+, so the scan must never convert
        helper = ast.Attribute(value=ast.Name(id="helpers"), attr="git")
        argv = ast.Attribute(value=ast.Name(id="subprocess"), attr="run")
        for label, call, verdict in (
            ("-C <huge> init", ast.Call(func=helper, args=[ast.Name(id="r"), ast.Constant("-C"), huge, ast.Constant("init")], keywords=[]), True),
            ("<huge> at the subcommand", ast.Call(func=helper, args=[ast.Name(id="r"), huge, ast.Constant("init")], keywords=[]), False),
            ("argv list with a huge constant after init",
             ast.Call(func=argv, args=[ast.List(elts=[ast.Constant("git"), ast.Constant("init"), huge])], keywords=[]), True),
            ("argv list with a huge constant at the subcommand",
             ast.Call(func=argv, args=[ast.List(elts=[ast.Constant("git"), huge, ast.Constant("init")])], keywords=[]), False),
            ("a 4301-digit str constant", ast.Call(func=helper, args=[ast.Name(id="r"), ast.Constant("1" * 4301)], keywords=[]), False),
        ):
            with self.subTest(cell=label):
                self.assertIs(is_creation(call), verdict)
        # a source file with the 4301-digit literal: 3.9 parses it (found), 3.13 refuses it in ast.parse itself (SyntaxError, 4300-digit
        # limit); the scan never converts a constant, so its verdict is the parser's on each interpreter
        big_src = 'helpers.git(r, "-C", %s, "init")\n' % ("9" * 4301)
        try:
            ast.parse(big_src)
        except SyntaxError:
            with self.assertRaises(SyntaxError):
                self.scan(big_src)
        else:
            self.assertEqual(self.scan(big_src), [(1, None, None)])
        cp = "\U0001E030"  # a letter in Unicode 15.1 (3.13), unassigned in Unicode 13 (3.9): in a string it must not change a verdict
        text = 'helpers.git(r, "-C", "%s", "init")\nhelpers.git(r, "%sinit")\nhelpers.git(r, "init%s")\nhelpers.git(r, "init")  # %s\n' % (cp, cp, cp, cp)
        self.assertEqual([line for line, _cls, _func in self.scan("from tests import helpers\n" + text)], [2, 5])
        tree = ast.parse("from tests import helpers as zz\nzz.git(r, 'init')\n")  # the identifier is built in memory: 3.9 cannot parse it
        for node in ast.walk(tree):
            if isinstance(node, ast.Name) and node.id == "zz":
                node.id = cp
            elif isinstance(node, ast.alias):
                node.asname = cp
        self.assertEqual(_scan_tree(tree), [(2, None, None)])
        self.assertEqual([(l, c, f) for l, c, f in self.scan("from tests import helpers as h\u00e9\ndef caf\u00e9(r):\n    h\u00e9.git(r, 'init')\n"
                                                              "class T\u00ebst:\n    def t(self):\n        caf\u00e9(r)\n")], [(6, "T\u00ebst", "t")])
        with open(os.path.abspath(__file__), encoding="utf-8") as fh:
            own = ast.parse(fh.read())
        used = {n.id for n in ast.walk(own) if isinstance(n, ast.Name)} | {n.attr for n in ast.walk(own) if isinstance(n, ast.Attribute)}
        self.assertEqual(sorted(u for u in used if u.endswith("ExceptionGroup")), [])  # K3: neither used nor caught
        self.assertEqual([n for n in ast.walk(own) if type(n).__name__ == "TryStar"], [])

    def test_scan_docstrings_list_the_known_limits(self):  # the limits are in the docstring, and the scan never accepts a class on its own
        doc = " ".join(is_creation.__doc__.split())
        for limit in ("a wrapper chain of three or more functions", "an argv built in another function or module",
                      "calls built with ``getattr`` or ``eval``", "an alias of a git subcommand", "other spawn APIs than ``subprocess``",
                      "a module-level replacement of ``os.environ``", "The scan never accepts a class on its own",
                      "the run-time guard (``tests/git_guard.py``) is the acceptance",
                      # F-20261213-9tjb: five forms the scan does not read
                      "the argv given as the keyword ``args=``", "a tuple argv", "an argv held in a local variable of the same function",
                      "a ``subprocess`` module alias (``import subprocess as sp``)", "``from subprocess import <attr>``",
                      # F-20261213-keer: the hint scope; F-20261213-hkbe: the guard's pass list and the options it does not list
                      "every function that encloses the call", "a creation constant at module level does not reach a call inside a function",
                      "does not read the guard's pass list (``--version``, ``--help``)", "``git --help init`` is reported as a creation (fail closed)",
                      "``--no-literal-pathspecs`` and ``--shallow-file`` count as unknown options"):
            with self.subTest(limit=limit):
                self.assertIn(limit, doc)
        walk_doc = " ".join(creation_calls.__doc__.split())
        self.assertIn("never the acceptance of a class", walk_doc)
        self.assertIn("module-level-helper rule", walk_doc)
        # F-20261213-fyiu: the helper rule runs through every level, and a call of a creating helper of tests/helpers.py is a creation
        self.assertIn("through every level", walk_doc)
        self.assertIn("(``make_repo``, ``cached_history``, ``root_forms``) is a creation at its call site", walk_doc)
        self.assertIn("``<name>(...)`` after ``from tests.helpers import <name>`` (also ``as`` an alias)", doc)
        self.assertIn("``self.<name>`` and ``<obj>.<name>`` of any other object are not the helper", doc)
        # F-20261213-wadx: the walk refuses what is not a regular UTF-8 file, with a named error; the swap after the check is a listed limit
        for phrase in ("``ValueError`` naming the entry", "a symbolic link, a directory, a FIFO or any other entry that is not a regular file",
                       "a file whose bytes are not UTF-8", "a tests directory that is absent, a link or not a directory",
                       "a FIFO is never opened", "the moment between the check and the use"):
            with self.subTest(walk=phrase):
                self.assertIn(phrase, walk_doc)

    def test_real_tree_parses_as_python_3_9(self):  # S6: no tests/*.py uses syntax only 3.10+ accepts (3.9 is supported)
        with self.assertRaises(SyntaxError):  # control: feature_version rejects 3.10 syntax on this interpreter
            ast.parse("match x:\n    case 1:\n        pass\n", feature_version=(3, 9))
        with self.assertRaises(SyntaxError):
            self.scan("def (:\n")
        names = [fn for fn in sorted(os.listdir(TESTS_DIR)) if fn.endswith(".py")]
        self.assertGreater(len(names), 100)
        for fn in names:
            with open(os.path.join(TESTS_DIR, fn), encoding="utf-8") as fh:
                ast.parse(fh.read(), feature_version=(3, 9))

    def test_scan_finds_the_known_members(self):  # F-20261213-fzis, F-20261210-84ix: the real-tree members of each new form, by name
        found = {(rel, cls, func) for rel, _line, cls, func in creation_calls(TESTS_DIR)}
        for member in (  # (module, class, function): each function holds no creation in an older form
            ("tests/test_docmove_path_matrix.py", "PathMatrixTest", "build_template"),  # helpers.git
            ("tests/test_init_over_long.py", "TestOverLongPaths", "deep_root"),  # helpers.git
            ("tests/test_docs_links.py", "SymlinkFixtureTest", "make_swapped"),  # list concatenation, non-literal right operand
            ("tests/test_docs_links.py", "SymlinkFixtureTest", "make_root"),
            ("tests/test_helpers_fixture.py", "HistoryTemplateTest", "test_h2_regular_file_and_missing_dest"),  # raw
            ("tests/test_helpers_fixture.py", "EquivalenceTest", "test_f3_existing_files_and_dot_git"),  # rawok, and slow_build (the helper rule)
            ("tests/test_fixture_git_isolation.py", "FixtureGitConfigTest", "k_subprocess_init"),  # the local wrapper sub
            ("tests/test_bashpolicy.py", "UnstagedNonUtf8Test", "test_submodule_still_listed_beside_a_non_utf8_name"),  # submodule
            ("tests/test_githooks.py", "PrePushTest", "test_pre_push_staged_submodule_ignore_config"),  # add_submodule (the helper rule)
        ):
            with self.subTest(member=member):
                self.assertIn(member, found)


class NoWrite(object):
    """Replace ``os.open`` by a function that fails the test: the call it wraps must write nothing."""

    def __enter__(self):
        self.patch = mock.patch("os.open", side_effect=AssertionError("os.open must not run"))
        self.patch.start()

    def __exit__(self, *exc):
        self.patch.stop()


class FixtureGitConfigFunctionTest(GitIsolatedTestCase):
    def home(self, name="home"):
        return os.path.join(self.tmp, "box", name)

    def setUp(self):
        super().setUp()
        os.mkdir(os.path.join(self.tmp, "box"))

    def test_fixture_gitconfig_exact_types(self):  # X5
        class S(str):
            pass

        with NoWrite():
            for bad, name in ((S(self.home()), "S"), (self.home().encode(), "bytes"), (PurePosixPath(self.home()), "PurePosixPath"),
                              (None, "NoneType")):
                with self.subTest(value=name):
                    with self.assertRaises(TypeError) as cm:
                        fixture_gitconfig(bad)
                    self.assertEqual(str(cm.exception), "home must be an exact str, got %s" % name)
        self.assertEqual(snapshot(os.path.join(self.tmp, "box")), {})
        got = fixture_gitconfig(self.home())
        self.assertEqual(got, os.path.join(self.tmp, "box", "gitconfig"))
        with open(got, "rb") as fh:
            self.assertEqual(fh.read(), EXPECTED_TEXT.encode("utf-8"))
        self.assertEqual(GITCONFIG_TEXT, EXPECTED_TEXT)
        self.assertEqual(stat.S_IMODE(os.stat(got).st_mode) & 0o077, 0)  # created 0o600: no group or other bits

    def test_fixture_gitconfig_refuses_existing_target(self):  # FG1
        box = os.path.join(self.tmp, "box")
        target = os.path.join(box, "gitconfig")
        original = os.path.join(self.tmp, "original")
        with open(original, "wb") as fh:
            fh.write(b"ORIGINAL\n")
        makers = {
            "regular file": lambda: open(target, "wb").close(),
            "symlink to a file": lambda: os.symlink(original, target),
            "dangling symlink": lambda: os.symlink(os.path.join(self.tmp, "nowhere"), target),
            "directory": lambda: os.mkdir(target),
            "fifo": lambda: os.mkfifo(target),
        }
        for name, make in makers.items():
            with self.subTest(existing=name):
                make()
                before = snapshot(self.tmp)
                with self.assertRaises(FixtureGitConfigRefused) as cm:
                    within(lambda: fixture_gitconfig(self.home()))
                self.assertTrue(str(cm.exception).startswith(target + ": "), str(cm.exception))
                self.assertEqual(snapshot(self.tmp), before)
                self.assertFalse(os.path.exists(os.path.join(self.tmp, "nowhere")))
                os.rename(target, os.path.join(self.tmp, "moved-" + name.replace(" ", "-")))

    def test_fixture_gitconfig_parent_forms(self):  # FG2
        real = os.path.join(self.tmp, "realdir")
        os.mkdir(real)
        os.symlink(real, os.path.join(self.tmp, "linkdir"))
        got = fixture_gitconfig(os.path.join(self.tmp, "linkdir", "home"))
        self.assertEqual(got, os.path.join(self.tmp, "linkdir", "gitconfig"))
        with open(os.path.join(real, "gitconfig"), "rb") as fh:  # the file lands in the link's target, in the sandbox
            self.assertEqual(fh.read(), EXPECTED_TEXT.encode("utf-8"))
        with NoWrite():
            for bad in ("/", "//", "", ".", "..", "home", "relative/home", "/a/..", "/a/.", self.tmp + "/..", self.tmp + "/box/.."):
                with self.subTest(home=bad):
                    with self.assertRaises(FixtureGitConfigRefused) as cm:
                        fixture_gitconfig(bad)
                    self.assertEqual(str(cm.exception), "home must be an absolute path with a name of its own: %s" % bad)
        self.assertEqual(os.path.dirname("/"), "/")  # the parent of / is /
        with NoWrite():  # F14: a NUL or a lone surrogate is refused by name, before any write
            for bad, shown in ((self.tmp + "/box/ho\x00me", "'" + self.tmp + "/box/ho\\x00me'"),
                               (self.tmp + "/box/ho\ud800me", "'" + self.tmp + "/box/ho\\ud800me'"),
                               (self.tmp + "/bo\x00x/home", "'" + self.tmp + "/bo\\x00x/home'")):
                with self.subTest(home=shown):
                    with self.assertRaises(FixtureGitConfigRefused) as cm:
                        fixture_gitconfig(bad)
                    self.assertEqual(str(cm.exception), "home must not hold a NUL or a character the file system encoding "
                                                        "cannot encode: %s" % shown)
        self.assertEqual(snapshot(os.path.join(self.tmp, "box")), {})

    def test_fixture_gitconfig_trailing_slash(self):  # FG2: a trailing slash names the same home
        got = fixture_gitconfig(self.home() + "/")
        self.assertEqual(got, os.path.join(self.tmp, "box", "gitconfig"))
        self.assertEqual(os.listdir(os.path.join(self.tmp, "box")), ["gitconfig"])

    def test_fixture_gitconfig_names(self):  # FG3
        for name in ("a b", "café", "x" + FF):
            with self.subTest(parent=name):
                parent = os.path.join(self.tmp, name)
                try:
                    os.mkdir(parent)
                except OSError as e:
                    if name == "x" + FF and e.errno == errno.EILSEQ:  # only that errno skips; every other error fails
                        self.skipTest(SKIP_FF)
                    raise
                got = fixture_gitconfig(os.path.join(parent, "home"))
                self.assertEqual(got, os.path.join(parent, "gitconfig"))
                with open(os.fsencode(got), "rb") as fh:
                    self.assertEqual(fh.read(), EXPECTED_TEXT.encode("utf-8"))


# ---- PM2: the generated path matrix of fixture_gitconfig ----

PM2_ROLES = ("p1", "p2", "holder", "target")
PM2_DIR_VERDICT = {  # typed by hand: the holder and each parent above it
    "absent": "refused", "file": "refused", "dir": "written", "symlink_dir_in": "written", "symlink_dir_out": "written",
    "symlink_file_in": "refused", "symlink_file_out": "refused", "dangling": "refused", "fifo": "refused", "ff": "written"}
PM2_TARGET_VERDICT = {  # typed by hand: the entry <holder>/gitconfig exists already (a neighbour named with 0xff does not matter)
    "absent": "written", "file": "refused", "dir": "refused", "symlink_file_in": "refused", "symlink_file_out": "refused",
    "dangling": "refused", "fifo": "refused", "ff": "written"}


def pm2_cells():
    """Every cell: (role, state, moment, verdict). The moment ``call`` has the state in place when the function is
    called; ``between`` swaps the role to the state just before the ``os.open`` (the verdict is the same)."""
    cells = []
    for role in PM2_ROLES:
        table = PM2_TARGET_VERDICT if role == "target" else PM2_DIR_VERDICT
        for state, verdict in table.items():
            cells.append((role, state, "call", verdict))
            cells.append((role, state, "between", verdict))
    return cells


def make_target_state(holder, state, original, nowhere, outside_file):
    """Create ``<holder>/gitconfig`` as ``state`` (never a hang, never a write through anything)."""
    target = os.path.join(holder, "gitconfig")
    if state == "file":
        with open(target, "wb") as fh:
            fh.write(b"ORIGINAL\n")
    elif state == "dir":
        os.mkdir(target)
    elif state == "symlink_file_in":
        os.symlink(original, target)
    elif state == "symlink_file_out":
        os.symlink(outside_file, target)
    elif state == "dangling":
        os.symlink(nowhere, target)
    elif state == "fifo":
        os.mkfifo(target)
    elif state == "ff":
        with open(os.fsencode(target) + b"\xff", "wb") as fh:
            fh.write(b"neighbour\n")


class PathMatrixFixtureTest(GitIsolatedTestCase):
    def setUp(self):
        super().setUp()
        self.count = itertools.count()

    def make_entry(self, cell, outside, entry, rest, state):
        """Create ``entry`` as ``state``, with the plain directories ``rest`` below it where the state is a directory.
        Returns the directory a written ``gitconfig`` lands in."""
        landing = os.path.join(entry, *rest)
        if state == "absent":
            return landing
        if state in ("dir", "ff"):
            os.mkdir(entry)
            inner = entry
            for name in rest:
                inner = os.path.join(inner, name)
                os.mkdir(inner)
        elif state == "file":
            with open(entry, "wb") as fh:
                fh.write(b"x")
        elif state == "fifo":
            os.mkfifo(entry)
        elif state.startswith("symlink_file"):
            os.symlink(self.original if state.endswith("_in") else self.outside_file, entry)
        elif state == "dangling":
            os.symlink(os.path.join(cell, "nowhere"), entry)
        elif state.startswith("symlink_dir"):
            where = os.path.join(cell if state.endswith("_in") else outside, "dir%d" % next(self.count))
            os.mkdir(where)
            inner = where
            for name in rest:
                inner = os.path.join(inner, name)
                os.mkdir(inner)
            os.symlink(where, entry)
            landing = inner
        return landing

    def build(self, cell, outside, role, state, moment):
        """Returns ``(home, target, box, inject)``: the ``home`` argument, the path ``fixture_gitconfig`` opens, a
        one-element list holding the directory a written file lands in, and ``inject`` (``None`` for the moment
        ``call``): the function that puts ``role`` into ``state`` just before the open. Under ``between`` the role
        is a plain directory until then."""
        names = ["p1", "p2", "holder"]
        use = os.path.join(cell, "use")
        os.mkdir(use)
        self.original = os.path.join(cell, "original")
        with open(self.original, "wb") as fh:
            fh.write(b"ORIGINAL\n")
        self.outside_file = os.path.join(outside, os.path.basename(cell) + "-file")
        with open(self.outside_file, "wb") as fh:
            fh.write(b"OUTSIDE\n")
        k = names.index(role) if role != "target" else len(names)
        cur = use
        for name in names[:k]:
            cur = os.path.join(cur, name)
            os.mkdir(cur)
        if role == "target":
            def inject():
                make_target_state(cur, state, self.original, os.path.join(cell, "nowhere"), self.outside_file)

            if moment == "call":
                inject()
                inject = None
            return os.path.join(cur, "home"), os.path.join(cur, "gitconfig"), [cur], inject
        entry = os.path.join(cur, names[k] + (FF if state == "ff" else ""))
        rest = names[k + 1:]
        home, target = os.path.join(entry, *rest, "home"), os.path.join(entry, *rest, "gitconfig")
        if moment == "call":
            return home, target, [self.make_entry(cell, outside, entry, rest, state)], None
        box = [self.make_entry(cell, outside, entry, rest, "dir")]

        def swap():
            os.rename(entry, entry + ".moved")
            box[0] = self.make_entry(cell, outside, entry, rest, state)

        return home, target, box, swap

    def test_generated_path_matrix_fixture_gitconfig(self):  # PM2
        outside = os.path.join(self.tmp, "second")
        os.mkdir(outside)
        cells = pm2_cells()
        random.Random(20261126).shuffle(cells)
        self.assertEqual(len(cells), (10 * 3 + 8) * 2)  # three directory roles of 10 states, the target of 8, two moments
        real_open = os.open
        for n, (role, state, moment, verdict) in enumerate(cells):
            cell = os.path.join(self.tmp, "cell%d" % n)
            os.mkdir(cell)
            with self.subTest(role=role, state=state, moment=moment):
                if state == "ff":  # APFS refuses the name (EILSEQ): skip; any other error fails
                    try:
                        os.mkdir(os.path.join(cell, "probe" + FF))
                    except OSError as e:
                        if e.errno == errno.EILSEQ:
                            self.skipTest(SKIP_FF)
                        raise
                home, target, box, inject = self.build(cell, outside, role, state, moment)
                injected, flag_sets = [], []

                def hooked(p, flags, *a, **k):
                    if p == target:
                        flag_sets.append(flags)
                    if inject is not None and p == target and not injected:
                        inject()
                        injected.append(snapshot(self.tmp))
                    return real_open(p, flags, *a, **k)

                before = snapshot(self.tmp)
                with mock.patch("os.open", hooked):
                    try:
                        got = within(lambda: fixture_gitconfig(home))
                        outcome = "written"
                    except FixtureGitConfigRefused:
                        outcome = "refused"
                self.assertEqual(outcome, verdict)
                # F5: the one os.open of the call carries exactly the documented flag set (O_CLOEXEC is not observable
                # on the descriptor: Python makes every descriptor non-inheritable)
                self.assertEqual(flag_sets, [os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_CLOEXEC])
                if inject is not None:
                    self.assertEqual(len(injected), 1)  # the swap happened, before the open
                    before = injected[0]
                after = snapshot(self.tmp)
                if outcome == "refused":
                    self.assertEqual(after, before)  # nothing written, nothing changed
                else:
                    self.assertEqual(got, target)
                    with open(os.fsencode(os.path.join(box[0], "gitconfig")), "rb") as fh:
                        self.assertEqual(fh.read(), EXPECTED_TEXT.encode("utf-8"))
                    new = sorted(set(after) - set(before))
                    self.assertEqual(len(new), 1, new)
                    self.assertEqual(os.path.basename(os.fsencode(new[0])), b"gitconfig")
                    self.assertEqual({k: v for k, v in before.items() if k in after and after[k] != v}, {})


# ---- Task L2.1a-RT part A: the run-time guard (tests/git_guard.py). Rows D1-D16 of the controller's table. ----
D1_NAMES = (("git", True), ("GIT", True), ("Git", True), ("gIT", True), ("git-foo", False), ("mygit", False),
            ("gitx", False), ("git.exe", False), ("git ", False), ("\uff47\uff49\uff54", False))
D1_SHELL_TEXTS = (("git init x", True), ("cd x && git init -q", True), ("/usr/bin/git clone a b", True), ("GIT init x", True),
                  ("echo hello", False), ("mygit init x", False), ("git-foo init x", False), ("ls .git", False))
D1_SHELLS = ("sh", "bash", "zsh", "dash", "/bin/sh", "SH")
# D2: each global option as the argv tokens it takes before the subcommand (the arity of every option git accepts).
D2_OPTIONS = (("-C", ["-C", "P"]), ("-c", ["-c", "k=v"]), ("--config-env=", ["--config-env=k=V"]),
              ("--config-env sep", ["--config-env", "k=V"]), ("--git-dir=", ["--git-dir=P"]), ("--git-dir sep", ["--git-dir", "P"]),
              ("--work-tree=", ["--work-tree=P"]), ("--work-tree sep", ["--work-tree", "P"]), ("--namespace=", ["--namespace=n"]),
              ("--namespace sep", ["--namespace", "n"]), ("--exec-path=", ["--exec-path=P"]), ("--exec-path bare", ["--exec-path"]),
              ("--bare", ["--bare"]), ("-p", ["-p"]), ("-P", ["-P"]), ("--paginate", ["--paginate"]),
              ("--no-pager", ["--no-pager"]), ("--no-replace-objects", ["--no-replace-objects"]),
              ("--no-lazy-fetch", ["--no-lazy-fetch"]), ("--literal-pathspecs", ["--literal-pathspecs"]),
              ("--glob-pathspecs", ["--glob-pathspecs"]), ("--noglob-pathspecs", ["--noglob-pathspecs"]),
              ("--icase-pathspecs", ["--icase-pathspecs"]), ("--no-optional-locks", ["--no-optional-locks"]),
              ("--no-advice", ["--no-advice"]),
              # F-20261213-nukh: the rest of git 2.50's options, from `git` usage (-v, -h, --html-path, --man-path, --info-path) and
              # measured on this git (--attr-source takes an argument with `=` or as the next element; --list-cmds only with `=`)
              ("-v", ["-v"]), ("-h", ["-h"]), ("--html-path", ["--html-path"]), ("--man-path", ["--man-path"]),
              ("--info-path", ["--info-path"]), ("--attr-source=", ["--attr-source=HEAD"]),
              ("--attr-source sep", ["--attr-source", "HEAD"]), ("--list-cmds=", ["--list-cmds=main"]))
D2_CREATIONS = ("init", "clone", "submodule")
D2_OTHERS = ("status", "commit", "log")
D2_UNKNOWN = (["--foo"], ["-x"], ["-Cfoo"], ["--git-dir-x"], ["--no-pager=1"], ["--exec-path-x"], ["-"],
              ["--super-prefix=x/"], ["--super-prefix"], ["--list-cmds"], ["--attr-source-x"], ["--html-path=x"])  # git 2.50 refuses these too
D2_NO_SUBCOMMAND = (["git"], ["git", "--version"], ["git", "--help"], ["git", "-C", "x"], ["git", "-c"], ["git", "-C", "init"],
                    ["git", "-c", "init", "status"], ["git", "--git-dir=init", "status"], ["git", "--no-pager"])
D4_BANNED = ("GIT_CONFIG_PARAMETERS", "GIT_CONFIG_COUNT", "GIT_CONFIG_KEY_0", "GIT_CONFIG_VALUE_0", "GIT_CONFIG_SYSTEM",
             "XDG_CONFIG_HOME") + CLEARED_ENV
D9_APIS = ("system", "popen", "spawnv", "spawnve", "spawnvp", "spawnvpe", "spawnl", "spawnle", "spawnlp", "spawnlpe", "execv",
           "execve", "execvp", "execvpe", "execl", "execle", "execlp", "execlpe", "posix_spawn", "posix_spawnp", "pty.spawn")
# D8: every user of git_guard.unguarded outside RunTimeGuardTest: the M2 oracle, and the F5 test of test_gitinfo (a decision
# of the implementer, reported: it injects GIT_CONFIG_COUNT on purpose and cannot pass the guard otherwise).
UNGUARDED_USERS = {("tests/test_fixture_git_isolation.py", "FixtureGitConfigTest", "test_oracle_sees_maintenance_without_the_keys"),
                   ("tests/test_gitinfo.py", "MakeRepoTest", "test_make_repo_branch_is_main"),
                   # F-20261213-cwev: each builds under a refused name on purpose (the slow path against a slow build)
                   ("tests/test_helpers_fixture.py", "EquivalenceTest", "test_f4_environment_takes_the_slow_path"),
                   ("tests/test_helpers_fixture.py", "InheritedEnvTest", "test_g1_generated_environments_equal_a_slow_build"),
                   ("tests/test_helpers_fixture.py", "SandboxTest", "test_f2_f3_any_member_changed_takes_the_slow_path"),
                   ("tests/test_helpers_fixture.py", "UserGitFilesTest", "check")}  # check: the four test_f4a_xdg_config_home_* methods


class RunTimeGuardTest(GitIsolatedTestCase):
    """The run-time guard, each row through the real ``subprocess`` call path. A call that must pass runs with
    ``Popen._execute_child`` replaced by a recorder, so no process starts; a refused call is asserted never to have
    reached it (D7)."""

    def good(self):
        """The environment of this test (the fixture one), as an exact dict."""
        return dict(os.environ)

    def bad(self):
        return {k: v for k, v in self.good().items() if k != "GIT_CONFIG_GLOBAL"}

    def run_call(self, args, **kw):
        """``("refused", message, calls)`` or ``("passed", "", calls)``; ``calls`` are the ``(args, env)`` that reached
        ``Popen._execute_child`` (none for a refused call: no process started)."""
        calls = []

        def fake(proc, a, executable, preexec_fn, close_fds, pass_fds, cwd, env, *rest):
            calls.append((a, env))
            proc.pid = 0
            proc.returncode = 0

        with mock.patch.object(subprocess.Popen, "_execute_child", fake):
            try:
                subprocess.run(args, **kw)
            except git_guard.GitIsolationError as e:
                self.assertEqual(calls, [], "a refused call started a process")
                return "refused", str(e), calls
        return "passed", "", calls

    def refused(self, args, reason, **kw):
        kind, message, _calls = self.run_call(args, **kw)
        self.assertEqual(kind, "refused", (args, kw))
        self.assertIn(reason, message)
        return message

    def passed(self, args, **kw):
        kind, message, calls = self.run_call(args, **kw)
        self.assertEqual(kind, "passed", (args, kw, message))
        self.assertEqual(len(calls), 1)
        return calls[0]

    def target(self, name="t"):
        return os.path.join(self.tmp, name)

    def test_sanity_the_test_environment_is_the_fixture_one(self):  # D4 baseline
        self.assertEqual(self.passed(["git", "init", self.target()], env=self.good())[1], self.good())
        self.refused(["git", "init", self.target()], "GIT_CONFIG_GLOBAL", env=self.bad())

    def test_d1_which_process_is_git(self):  # D1, D12, D13: argv form x basename, seeded
        rng = random.Random(20261213)
        cells = []
        for name, is_git in D1_NAMES:
            absolute = os.path.join(self.tmp, "bin%d" % rng.randint(0, 9), name)
            cells += [(is_git, [name, "init", self.target()], {}),
                      (is_git, [absolute, "init", self.target()], {}),
                      (is_git, [PurePosixPath(absolute), "init", self.target()], {}),
                      (is_git, [os.fsencode(name), "init", self.target()], {}),
                      (is_git, ["other", "init", self.target()], {"executable": absolute}),
                      (False, absolute, {})]  # a str with shell=False is the program name: no subcommand, no creation
        rng.shuffle(cells)
        self.assertEqual(len(cells), 6 * len(D1_NAMES))
        for is_git, args, kw in cells:
            with self.subTest(args=args, kw=kw):
                if is_git:
                    self.refused(args, "git init", env=self.bad(), **kw)
                else:
                    self.passed(args, env=self.bad(), **kw)
        for text, names_git in D1_SHELL_TEXTS:
            with self.subTest(shell_text=text):
                if names_git:
                    self.refused(text, "shell command", shell=True, env=self.bad())
                    self.passed(text, shell=True, env=self.good())
                else:
                    self.passed(text, shell=True, env=self.bad())
        for shell in D1_SHELLS:
            for text, names_git in D1_SHELL_TEXTS:
                with self.subTest(shell=shell, text=text):
                    if names_git:
                        self.refused([shell, "-c", text], "shell command", env=self.bad())
                    else:
                        self.passed([shell, "-c", text], env=self.bad())

    def test_d2_the_subcommand_after_global_options(self):  # D2, D12: options x subcommands, seeded
        rng = random.Random(20261214)
        subs = D2_CREATIONS + D2_OTHERS
        cells = [(opt, sub) for _label, opt in D2_OPTIONS for sub in subs]
        cells += [(a[1] + b[1], rng.choice(subs)) for a in D2_OPTIONS for b in rng.sample(D2_OPTIONS, 4)]
        rng.shuffle(cells)
        self.assertEqual(len(cells), len(D2_OPTIONS) * 6 + len(D2_OPTIONS) * 4)
        self.assertEqual(len(D2_OPTIONS), 33)
        for opt, sub in cells:
            argv = ["git"] + opt + [sub, "x"]
            with self.subTest(argv=argv):
                if sub in D2_CREATIONS:
                    self.refused(argv, "git " + sub, env=self.bad())
                    self.assertEqual(self.passed(argv, env=self.good()), (argv, self.good()))
                else:
                    self.passed(argv, env=self.bad())
        for opt in D2_UNKNOWN:
            for sub in subs:
                for env in (self.good(), self.bad()):
                    with self.subTest(opt=opt, sub=sub):
                        self.refused(["git"] + opt + [sub, "x"], "unknown git option", env=env)
        for argv in D2_NO_SUBCOMMAND:
            with self.subTest(argv=argv):
                self.passed(argv, env=self.bad())
        self.refused(["git", "--git-dir", "init", "clone", "x"], "git clone", env=self.bad())  # the option's own argument is not the subcommand
        argv = ["git", "init", "x"]
        self.refused(iter(argv), "git init", env=self.bad())  # an iterator is read once: the child gets the whole list
        self.assertEqual(self.passed(iter(argv), env=self.good()), (argv, self.good()))

    def d2a(self, option):
        """An option git 2.50.1 accepts that the guard does not list: refused as unknown before status and before init, under either environment."""
        for value in ("p", "9" * 4301):  # the second is a 4301-digit value (PC1 K1): read as text, never as an int
            args = [option[0]] + ([value] if len(option) == 2 else [])
            for sub in ("status", "init"):
                for label, env in (("fixture env", self.good()), ("polluted env", self.bad())):
                    with self.subTest(option=option[0], sub=sub, env=label, digits=len(value)):
                        self.refused(["git"] + args + [sub, "x"], "unknown git option", env=env)

    def test_d2a_no_literal_pathspecs_is_refused_as_unknown(self):  # F-20261213-hkbe D2a: passes on a5cfea0 (it pins the verdict); an over-refusal, fail closed
        self.d2a(["--no-literal-pathspecs"])

    def test_d2a_shallow_file_is_refused_as_unknown(self):  # F-20261213-hkbe D2a: passes on a5cfea0 (it pins the verdict); an over-refusal, fail closed
        self.d2a(["--shallow-file", "p"])

    def test_d2b_options_where_git_ends_its_parse_keep_the_guard_parsing(self):  # F-20261213-hkbe D2b: passes on a5cfea0 (it pins the verdict)
        self.assertEqual(sorted(D2B), ["--exec-path", "--html-path", "--info-path", "--man-path", "-h", "-v"])
        for option in sorted(D2B):
            with self.subTest(option=option):
                argv = ["git", option, "init", "x"]
                self.refused(argv, "git init", env=self.bad())
                self.assertEqual(self.passed(argv, env=self.good()), (argv, self.good()))
                self.passed(["git", option, "status", "x"], env=self.bad())
        self.passed(["git", "--help", "init", "x"], env=self.bad())  # --help and --version end the parse in the guard too (the scan does not read that)
        self.passed(["git", "--version", "init", "x"], env=self.bad())

    def test_d2c_the_guard_lists_equal_the_hand_table_but_for_the_named_differences(self):  # F-20261213-pafx D2c: the oracle is typed by hand
        self.assertEqual(len(GIT_OPTIONS), 31)  # final review B's probe: 31 options accepted by git 2.50.1
        sep = {o for o, arity in GIT_OPTIONS.items() if arity in ("sep", "sep-or-eq")}
        eq = {o + "=" for o, arity in GIT_OPTIONS.items() if arity in ("sep-or-eq", "eq", "end-or-eq")}
        none = {o for o, arity in GIT_OPTIONS.items() if arity == "none"}
        end = {o for o, arity in GIT_OPTIONS.items() if arity in ("end", "end-or-eq")}
        self.assertEqual((len(sep), len(eq), len(none), len(end)), (8, 7, 14, 8))
        self.assertTrue(D2A_ARG1 <= sep and D2A_NOARG <= none and D2B <= end)  # each named difference is a member of its class
        self.assertEqual(git_guard._ARG1, sep - D2A_ARG1)
        self.assertEqual(set(git_guard._ARG_EQ), eq)
        self.assertEqual(len(git_guard._ARG_EQ), len(eq))
        self.assertEqual(git_guard._NOARG, (none - D2A_NOARG) | D2B)
        self.assertEqual(git_guard._PASS, end - D2B)
        for name in D2A_ARG1 | D2A_NOARG:  # the differences are real: the guard lists none of them anywhere
            self.assertFalse(name in git_guard._ARG1 or name in git_guard._NOARG or name in git_guard._PASS, name)

    def test_guard_docstring_names_the_option_limits(self):  # F-20261213-hkbe: each difference is a listed limit that fails closed
        doc = " ".join(git_guard.__doc__.split())
        for phrase in ("each an over-refusal (fail closed", "``--no-literal-pathspecs`` and ``--shallow-file <path>``",
                       "refuses them as unknown", "git ends the option parse", "``-v``, ``-h``, ``--html-path``, ``--man-path``, ``--info-path`` and ``--exec-path``",
                       "the guard keeps parsing, so a creation word after them is checked as a creation"):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, doc)

    def test_a_path_like_argument_that_reads_as_a_str_subclass_is_refused_by_name(self):  # F-20261213-wadx S7a: GitIsolationError takes exactly str
        class SubStr(str):
            pass

        class Like(object):
            def __init__(self, text):
                self.text = text

            def __fspath__(self):
                return self.text

        refused = self.refused(["git", Like(SubStr("init")), "x"], "not an exact str", env=self.bad())
        self.assertIn("git (no subcommand read) refused", refused)
        self.assertEqual(len(self.passed(["git", Like("status"), "x"], env=self.bad())[0]), 3)  # a path-like that reads as a plain str is no creation

    def test_d11a_a_reload_of_the_guard_module_keeps_the_captured_state(self):  # F-20261213-qswr D11a: the claim of tests/git_guard.py:62
        wrapper = subprocess.Popen.__init__
        self.assertTrue(getattr(wrapper, "_git_guard", False))  # the guard is installed before the reload
        saved = dict(vars(git_guard))
        environ, orig, local = git_guard._ENVIRON, git_guard._ORIG, git_guard._local
        self.assertIs(environ, wrapper._git_guard_environ)

        def restore():
            vars(git_guard).clear()
            vars(git_guard).update(saved)

        self.addCleanup(restore)
        with mock.patch.object(os, "environ", {"ONLY": "this"}):  # a reload that re-read os.environ would capture this dict
            importlib.reload(git_guard)
        try:
            self.assertIs(subprocess.Popen.__init__, wrapper)  # a reload installs nothing and wraps nothing twice
            self.assertIs(git_guard._ENVIRON, environ)
            self.assertIs(git_guard._ORIG, orig)
            self.assertIs(git_guard._local, local)
            git_guard.install()
            self.assertIs(subprocess.Popen.__init__, wrapper)
            self.refused(["git", "init", self.target()], "GIT_CONFIG_GLOBAL", env=self.bad())  # the installed wrapper still checks, through the reloaded module
            self.assertEqual(self.passed(["git", "init", self.target()], env=self.good())[1], self.good())
            with git_guard.unguarded():  # the thread-local switch is the same object the wrapper reads
                self.passed(["git", "init", self.target()], env=self.bad())
        finally:
            restore()
        self.assertIs(git_guard.GitIsolationError, saved["GitIsolationError"])  # the state before the test is back
        self.refused(["git", "init", self.target()], "GIT_CONFIG_GLOBAL", env=self.bad())

    def test_d3_env_none_reads_the_captured_environ(self):  # D3: the child gets the checked mapping
        args, env = self.passed(["git", "init", self.target()])
        self.assertIs(type(env), dict)
        self.assertEqual(env, dict(os.environ))
        self.assertEqual(env["GIT_CONFIG_GLOBAL"], os.path.join(self.tmp, "gitconfig"))
        with mock.patch.dict(os.environ):
            del os.environ["GIT_CONFIG_GLOBAL"]
            self.refused(["git", "init", self.target()], "GIT_CONFIG_GLOBAL")

    def test_d3_6xrc_a_replaced_os_environ_changes_nothing(self):  # F-20261210-6xrc: the three spellings, undone in cleanup
        saved = os.environ
        want = dict(saved)
        self.addCleanup(setattr, os, "environ", saved)
        for spelling in ("assign", "dict", "setattr"):
            with self.subTest(spelling=spelling):
                if spelling == "assign":
                    os.environ = {}
                elif spelling == "dict":
                    os.__dict__["environ"] = {}
                else:
                    setattr(os, "environ", {})
                try:
                    self.assertIsNot(os.environ, saved)
                    args, env = self.passed(["git", "init", self.target()])
                    self.assertEqual(env, want)  # the captured environment, not the {} the name now holds
                finally:
                    os.environ = saved
        self.assertIs(os.environ, saved)

    def test_d3_exact_dict_is_checked_as_given(self):  # D3
        env = self.good()
        env["EXTRA"] = "1"
        sent = self.passed(["git", "init", self.target()], env=env)[1]
        self.assertEqual(sent, env)
        self.assertIsNot(sent, env)  # a checked copy goes to the child
        env["GIT_CONFIG_COUNT"] = "0"
        self.refused(["git", "init", self.target()], "GIT_CONFIG_COUNT", env=env)

    def test_d3_other_mappings_are_refused_for_a_creation(self):  # D3, D13 (:63): exact dict only
        good = self.good()
        for label, env in (("OrderedDict", collections.OrderedDict(good)), ("defaultdict", collections.defaultdict(str, good)),
                           ("MappingProxyType", types.MappingProxyType(good)), ("UserDict", collections.UserDict(good)),
                           ("os.environ", os.environ)):
            with self.subTest(label=label):
                self.refused(["git", "init", self.target()], "env is not None or exactly a dict", env=env)
                self.passed(["git", "status"], env=env)  # no creation: untouched

    def test_d3_bytes_keys_are_refused(self):  # D3
        self.refused(["git", "init", self.target()], "an env key is not an exact str",
                     env={b"GIT_CONFIG_GLOBAL": os.environ["GIT_CONFIG_GLOBAL"].encode()})

    def test_d13_exact_types_of_arguments_and_env(self):  # D13 (:63)
        class S(str):
            pass

        good = self.good()
        for label, element in (("str", "x"), ("bytes", b"x"), ("PathLike", PurePosixPath("x"))):
            with self.subTest(read=label):
                self.passed(["git", "-C", element, "init", self.target()], env=good)
                self.passed(["git", "init", element], env=good)
        for label, element in (("str subclass", S("x")), ("int", 5), ("None", None)):
            for argv in (["git", "-C", element, "init", "q"], ["git", "init", element], ["git", element, "init"]):
                with self.subTest(refused=label, argv=argv):
                    self.refused(argv, "exact str, bytes or path-like", env=good)
        self.refused([S("git"), "init", "x"], "exact str, bytes or path-like", env=good)
        keyed = dict(good)
        keyed[S("EXTRA")] = "1"
        self.refused(["git", "init", "x"], "an env key is not an exact str", env=keyed)
        for label, value in (("str subclass", S("1")), ("int", 1)):
            with self.subTest(value=label):
                self.refused(["git", "init", "x"], "the value of EXTRA is not an exact str", env=dict(good, EXTRA=value))
        with self.assertRaises(TypeError):
            git_guard.install(1)
        with self.assertRaises(TypeError):
            git_guard.unguarded(1)

    def global_states(self):
        """``(label, value or None, ok)``: GIT_CONFIG_GLOBAL as absent, empty, /dev/null and files near the fixture text."""
        base = os.path.join(self.tmp, "g4")
        os.mkdir(base)
        text = EXPECTED_TEXT.encode("utf-8")
        out = [("absent", None, False), ("empty", "", False), ("/dev/null", "/dev/null", False),
               ("fixture file", os.path.join(self.tmp, "gitconfig"), True)]
        for label, data in (("plus a byte", text + b"x"), ("minus a byte", text[:-1]), ("crlf", text.replace(b"\n", b"\r\n")),
                            ("empty file", b""), ("same bytes", text)):
            path = os.path.join(base, label.replace(" ", "-"))
            with open(path, "wb") as fh:
                fh.write(data)
            out.append((label, path, data == text))
        return out

    def test_d4_gp7c_fixture_check_product(self):  # D4: name x state, seeded
        rng = random.Random(20261215)
        good = self.good()
        for label, value, ok in self.global_states():
            for nosys in (None, "0", "1", " 1", "", "true"):
                env = dict(good)
                env.pop("GIT_CONFIG_GLOBAL", None)
                env.pop("GIT_CONFIG_NOSYSTEM", None)
                if value is not None:
                    env["GIT_CONFIG_GLOBAL"] = value
                if nosys is not None:
                    env["GIT_CONFIG_NOSYSTEM"] = nosys
                with self.subTest(global_state=label, nosystem=nosys):
                    if ok and nosys == "1":
                        self.passed(["git", "init", self.target()], env=env)
                    elif not ok:
                        self.refused(["git", "init", self.target()], "GIT_CONFIG_GLOBAL", env=env)
                    else:
                        self.refused(["git", "init", self.target()], "GIT_CONFIG_NOSYSTEM", env=env)
        for name in D4_BANNED + ("GIT_CONFIG_KEY_%d" % rng.randint(1, 99), "GIT_CONFIG_VALUE_%d" % rng.randint(1, 99)):
            for state in ("absent", "empty", "set"):
                env = dict(good)
                env.pop(name, None)
                if state == "empty":
                    env[name] = ""
                elif state == "set":
                    env[name] = "".join(rng.choice("ab/ .'=") for _ in range(8))
                with self.subTest(name=name, state=state):
                    if state == "absent":
                        self.passed(["git", "init", self.target()], env=env)
                    else:
                        self.refused(["git", "init", self.target()], name, env=env)

    def assert_refused_creation(self, name, reason="GIT_CONFIG"):
        root = os.path.join(self.work, name)
        os.mkdir(root)
        with self.assertRaises(git_guard.GitIsolationError) as cm:
            git(root, "init", "-q")
        self.assertIn(reason, str(cm.exception))
        self.assertFalse(os.path.exists(os.path.join(root, ".git")), "a refused creation wrote a repository")

    def test_gp7c_member_global_removed(self):  # F-20261209-gp7c
        del os.environ["GIT_CONFIG_GLOBAL"]
        self.assert_refused_creation("m1")

    def test_gp7c_member_global_replaced(self):  # F-20261209-gp7c
        other = os.path.join(self.tmp, "other-gitconfig")
        with open(other, "w", encoding="utf-8") as fh:
            fh.write(GITCONFIG_TEXT + "[init]\n\tdefaultBranch = master\n")
        for n, value in enumerate(("/dev/null", other, os.path.join(self.tmp, "nowhere"))):
            with self.subTest(value=value):
                os.environ["GIT_CONFIG_GLOBAL"] = value
                self.assert_refused_creation("m2-%d" % n)

    def test_gp7c_member_environ_cleared(self):  # F-20261209-gp7c
        os.environ.clear()
        self.assert_refused_creation("m3")

    def test_gp7c_member_stopall(self):  # F-20261209-gp7c: stopall ends the fixture patch, the runner's environment is back
        mock.patch.stopall()
        self.assert_refused_creation("m4")

    def test_gp7c_member_parameters_added(self):  # F-20261209-gp7c
        os.environ["GIT_CONFIG_PARAMETERS"] = "'maintenance.auto=true'"
        self.assert_refused_creation("m5", "GIT_CONFIG_PARAMETERS")

    def test_gp7c_member_count_key_value_added(self):  # F-20261209-gp7c
        os.environ.update({"GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": "maintenance.auto", "GIT_CONFIG_VALUE_0": "true"})
        self.assert_refused_creation("m6", "GIT_CONFIG_COUNT")
        del os.environ["GIT_CONFIG_COUNT"]
        self.assert_refused_creation("m7", "GIT_CONFIG_KEY_0")
        del os.environ["GIT_CONFIG_KEY_0"]
        self.assert_refused_creation("m8", "GIT_CONFIG_VALUE_0")

    def d5_cells(self):
        """``(role, state, path, passes)``: the GIT_CONFIG_GLOBAL path as the file or its parent in each state; the
        non-UTF-8 cell has the path ``None`` on a file system that refuses such a name."""
        base = os.path.join(self.tmp, "d5")
        os.mkdir(base)
        text = EXPECTED_TEXT.encode("utf-8")
        other = tempfile.TemporaryDirectory()
        self.addCleanup(other.cleanup)
        outside = os.path.join(os.path.realpath(other.name), "outside-config")

        def write(path):
            with open(path, "wb") as fh:
                fh.write(text)

        write(outside)
        cells = []
        for state in ("regular", "absent", "directory", "symlink inside", "symlink outside", "fifo", "non-utf8"):
            holder = os.path.join(base, "file-" + state.replace(" ", "-"))
            os.mkdir(holder)
            path = os.path.join(holder, "gitconfig")
            if state == "regular":
                write(path)
            elif state == "directory":
                os.mkdir(path)
            elif state == "symlink inside":
                write(os.path.join(holder, "real"))
                os.symlink(os.path.join(holder, "real"), path)
            elif state == "symlink outside":
                os.symlink(outside, path)
            elif state == "fifo":
                os.mkfifo(path)
            elif state == "non-utf8":
                path = os.path.join(holder, "gitconfig" + FF)
                try:
                    write(path)
                except OSError as e:
                    if e.errno != errno.EILSEQ:
                        raise
                    path = None
            cells.append(("file", state, path, state in ("regular", "non-utf8")))
        real = os.path.join(base, "parent-real")
        os.mkdir(real)
        write(os.path.join(real, "gitconfig"))
        link = os.path.join(base, "parent-link")
        os.symlink(real, link)
        plain = os.path.join(base, "parent-file")
        write(plain)
        cells += [("parent", "directory", os.path.join(real, "gitconfig"), True),
                  ("parent", "symlink", os.path.join(link, "gitconfig"), False),
                  ("parent", "absent", os.path.join(base, "no-such-dir", "gitconfig"), False),
                  ("parent", "regular file", os.path.join(plain, "gitconfig"), False),
                  ("file", "relative", "gitconfig", False), ("file", "trailing slash", os.path.join(real, "gitconfig") + "/", False),
                  ("file", "unencodable", os.path.join(base, "\ud800"), False), ("file", "NUL", os.path.join(base, "a\x00b"), False)]
        return cells

    def test_d5_the_path_matrix(self):  # D5: path role x state at the check (the moment between check and use is a listed limit)
        cells = self.d5_cells()
        random.Random(20261216).shuffle(cells)
        self.assertEqual(len(cells), 15)
        for role, state, path, passes in cells:
            with self.subTest(role=role, state=state):
                if path is None:
                    self.skipTest(SKIP_FF)
                env = dict(self.good(), GIT_CONFIG_GLOBAL=path)
                kind, message, _calls = within(lambda: self.run_call(["git", "init", self.target()], env=env), 10)  # a FIFO never blocks
                self.assertEqual(kind, "passed" if passes else "refused", (state, message))
                if not passes:
                    self.assertIn("GIT_CONFIG_GLOBAL is not the fixture config file", message)

    def test_d5_the_docstring_lists_the_check_to_use_limit(self):  # D5: a listed limit, no test swaps the file
        self.assertIn("the moment between the check and the use", git_guard.__doc__)

    def inner(self, source):
        """Run the typed ``source`` (a module of tests) in this test's sandbox, in an environment without the fixture
        names; the unittest result. ``os.environ`` is back whatever the source did to it."""
        mod = types.ModuleType("tests.inner_rt")
        mod.SANDBOX = self.work
        saved = os.environ
        result = unittest.TestResult()
        try:
            with mock.patch.dict(os.environ):
                for name in ("GIT_CONFIG_GLOBAL", "GIT_CONFIG_NOSYSTEM"):
                    os.environ.pop(name, None)
                exec(compile(source, "<inner>", "exec"), mod.__dict__)
                unittest.defaultTestLoader.loadTestsFromModule(mod).run(result)
        finally:
            os.environ = saved
        return result

    INNER_HEAD = ("import os, subprocess, unittest\nfrom unittest import mock\n"
                  "from tests.helpers import GitIsolatedTestCase, fixture_gitconfig\n")
    INNER_CALL = '        subprocess.run(["git", "init", "-q", os.path.join(SANDBOX, "r")], check=True)\n'

    def repo_made(self):
        return os.path.isdir(os.path.join(self.work, "r", ".git"))

    def test_d6_a_git_isolated_test_case_passes(self):  # D6
        result = self.inner(self.INNER_HEAD + "class T(GitIsolatedTestCase):\n    def test_x(self):\n" + self.INNER_CALL)
        self.assertEqual((result.testsRun, result.errors, result.failures), (1, [], []))
        self.assertTrue(self.repo_made())

    def test_d6_a_plain_test_case_is_refused(self):  # D6, F-20261210-84ix (the class of its real member)
        result = self.inner(self.INNER_HEAD + "class T(unittest.TestCase):\n    def test_x(self):\n" + self.INNER_CALL)
        self.assertEqual(result.testsRun, 1)
        self.assertEqual(len(result.errors), 1, result.errors)
        self.assertIn("GitIsolationError: git init refused: GIT_CONFIG_GLOBAL", result.errors[0][1])
        self.assertFalse(self.repo_made())

    def test_d6_set_up_class_is_refused(self):  # D6: unittest catches only Exception there, so the refusal ends the run
        source = (self.INNER_HEAD + "class T(GitIsolatedTestCase):\n    @classmethod\n    def setUpClass(cls):\n        super().setUpClass()\n"
                  + self.INNER_CALL + "    def test_x(self):\n        pass\n")
        with self.assertRaises(git_guard.GitIsolationError):
            self.inner(source)
        self.assertFalse(self.repo_made())

    def test_d6_module_import_time_is_refused(self):  # D6
        with self.assertRaises(git_guard.GitIsolationError):
            self.inner(self.INNER_HEAD + 'subprocess.run(["git", "init", "-q", os.path.join(SANDBOX, "r")], check=True)\n')
        self.assertFalse(self.repo_made())

    def test_d6_a_plain_test_case_with_its_own_fixture_env_passes(self):  # D6
        names = repr(("XDG_CONFIG_HOME",) + CLEARED_ENV + ("GIT_CONFIG_PARAMETERS", "GIT_CONFIG_COUNT", "GIT_CONFIG_SYSTEM"))
        source = (self.INNER_HEAD + "class T(unittest.TestCase):\n    def setUp(self):\n"
                  '        home = os.path.join(SANDBOX, "own-home")\n        os.mkdir(home)\n        cfg = fixture_gitconfig(home)\n'
                  '        patcher = mock.patch.dict(os.environ, {"GIT_CONFIG_GLOBAL": cfg, "GIT_CONFIG_NOSYSTEM": "1"})\n'
                  "        patcher.start()\n        self.addCleanup(patcher.stop)\n"
                  "        for name in %s:\n            os.environ.pop(name, None)\n"
                  "    def test_x(self):\n" % names + self.INNER_CALL)
        result = self.inner(source)
        self.assertEqual((result.testsRun, result.errors, result.failures), (1, [], []))
        self.assertTrue(self.repo_made())

    def test_d6_6xrc_a_module_level_replaced_os_environ_is_refused(self):  # F-20261210-6xrc: setUp writes into a plain dict
        for spelling in ('os.__dict__["environ"] = {}', 'setattr(os, "environ", {})', "os.environ = {}"):
            with self.subTest(spelling=spelling):
                source = self.INNER_HEAD + spelling + "\nclass T(GitIsolatedTestCase):\n    def test_x(self):\n" + self.INNER_CALL
                result = self.inner(source)
                self.assertEqual(len(result.errors), 1, result.errors)
                self.assertIn("GitIsolationError", result.errors[0][1])
                self.assertFalse(self.repo_made())

    def test_d7_the_refusal(self):  # D7
        self.assertTrue(issubclass(git_guard.GitIsolationError, BaseException))
        self.assertFalse(issubclass(git_guard.GitIsolationError, Exception))
        group = getattr(builtins, "BaseExceptionGroup", None)  # absent on 3.9
        if group is not None:
            self.assertFalse(issubclass(git_guard.GitIsolationError, group))
        secret = "SECRET-VALUE-4711"
        env = dict(self.good(), GIT_CONFIG_PARAMETERS=secret)
        root = self.target("d7")

        def boom(*_a, **_k):
            raise AssertionError("a refused call started a process")

        with mock.patch.object(subprocess.Popen, "_execute_child", boom):
            with self.assertRaises(git_guard.GitIsolationError) as cm:
                try:
                    subprocess.run(["git", "init", "-q", root], env=env)
                except Exception:
                    self.fail("an except Exception swallowed the refusal")
        message = str(cm.exception)
        self.assertEqual(message, "git init refused: GIT_CONFIG_PARAMETERS is set")
        for value in (secret, os.environ["GIT_CONFIG_GLOBAL"], os.environ["HOME"]):
            self.assertNotIn(value, message)
        self.assertEqual((cm.exception.subcommand, cm.exception.reason), ("init", "GIT_CONFIG_PARAMETERS is set"))
        self.assertFalse(os.path.exists(root))

    def test_d8_unguarded_exits_restore_the_guard(self):  # D8: normal exit, an exception inside, nesting
        args = ["git", "init", self.target()]
        self.refused(args, "GIT_CONFIG_GLOBAL", env=self.bad())
        with git_guard.unguarded():
            self.passed(args, env=self.bad())
        self.refused(args, "GIT_CONFIG_GLOBAL", env=self.bad())
        with self.assertRaises(ValueError):
            with git_guard.unguarded():
                self.passed(args, env=self.bad())
                raise ValueError("inside")
        self.refused(args, "GIT_CONFIG_GLOBAL", env=self.bad())
        with git_guard.unguarded():
            with git_guard.unguarded():
                self.passed(args, env=self.bad())
            self.passed(args, env=self.bad())  # the inner exit restores the outer state: still unguarded
        self.refused(args, "GIT_CONFIG_GLOBAL", env=self.bad())

    def test_d8_unguarded_is_per_thread(self):  # D8: use from another thread
        args = ["git", "init", self.target()]
        seen = []

        def other_thread():
            seen.append(self.run_call(args, env=self.bad())[0])  # guarded: this thread never entered the block
            with git_guard.unguarded():
                seen.append(self.run_call(args, env=self.bad())[0])
            seen.append(self.run_call(args, env=self.bad())[0])

        with git_guard.unguarded():
            thread = threading.Thread(target=other_thread)
            thread.start()
            thread.join(30)
            self.assertEqual(self.run_call(args, env=self.bad())[0], "passed")
        self.assertEqual(seen, ["refused", "passed", "refused"])
        self.assertEqual(self.run_call(args, env=self.bad())[0], "refused")

    def test_d8_the_users_of_unguarded_are_pinned(self):  # D8: exact set, by an ast scan of tests/*.py
        users = set()
        for fn in sorted(os.listdir(TESTS_DIR)):
            if not fn.endswith(".py") or fn == "git_guard.py":
                continue
            with open(os.path.join(TESTS_DIR, fn), encoding="utf-8") as fh:
                tree = ast.parse(fh.read())

            def walk(node, cls, func):
                for child in ast.iter_child_nodes(node):
                    c, f = cls, func
                    if isinstance(child, ast.ClassDef):
                        c = child.name
                    elif isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                        f = child.name
                    if ((isinstance(child, ast.Attribute) and child.attr == "unguarded")
                            or (isinstance(child, ast.Name) and child.id == "unguarded")
                            or (isinstance(child, ast.ImportFrom) and any(a.name == "unguarded" for a in child.names))):
                        users.add(("tests/" + fn, c, f))
                    walk(child, c, f)

            walk(tree, None, None)
        self.assertEqual({u for u in users if u[1] != "RunTimeGuardTest"}, UNGUARDED_USERS)
        self.assertTrue(any(u[1] == "RunTimeGuardTest" for u in users))

    def stubs(self, names):
        """A recorder for each name, put where the guard looks the wrapped function up; ``(patcher, calls)``."""
        calls = []

        def make(name):
            def stub(*a, **k):
                calls.append((name, a, k))
                return 0
            return stub

        return mock.patch.dict(git_guard._ORIG, {n: make(n) for n in names}), calls

    def assert_wrapped(self):
        """Every other spawn API is wrapped: checked first, so a tree without the guard fails here and never reaches a
        real ``os.exec*`` (which would replace the test process)."""
        for module, names in ((os, [n.split(".")[-1] for n in D9_APIS if n not in ("popen", "pty.spawn") and "." not in n]),
                              (pty, ["spawn"])):
            for name in names:
                if name.startswith(("spawnl", "execl")):
                    continue  # the l forms call the v forms
                self.assertTrue(getattr(getattr(module, name), "_git_guard", False), name)

    def test_d9_other_spawn_apis(self):  # D9: each API, the spawn stubbed so nothing runs
        self.assert_wrapped()
        target = self.target("d9")
        creation, other = ["git", "init", target], ["git", "status"]
        env_bad, env_good = self.bad(), self.good()
        names = ["system", "spawnv", "spawnve", "spawnvp", "spawnvpe", "execv", "execve", "execvp", "execvpe", "posix_spawn",
                 "posix_spawnp", "pty.spawn"]
        patcher, calls = self.stubs(names)
        # (api, call(argv, env), the stub it reaches, whether it takes an env)
        cases = [("system", lambda a, e: os.system(" ".join(a)), "system", False),
                 ("spawnv", lambda a, e: os.spawnv(os.P_WAIT, a[0], a), "spawnv", False),
                 ("spawnve", lambda a, e: os.spawnve(os.P_WAIT, a[0], a, e), "spawnve", True),
                 ("spawnvp", lambda a, e: os.spawnvp(os.P_WAIT, a[0], a), "spawnvp", False),
                 ("spawnvpe", lambda a, e: os.spawnvpe(os.P_WAIT, a[0], a, e), "spawnvpe", True),
                 ("spawnl", lambda a, e: os.spawnl(os.P_WAIT, a[0], *a), "spawnv", False),
                 ("spawnle", lambda a, e: os.spawnle(os.P_WAIT, a[0], *(a + [e])), "spawnve", True),
                 ("spawnlp", lambda a, e: os.spawnlp(os.P_WAIT, a[0], *a), "spawnvp", False),
                 ("spawnlpe", lambda a, e: os.spawnlpe(os.P_WAIT, a[0], *(a + [e])), "spawnvpe", True),
                 ("execv", lambda a, e: os.execv(a[0], a), "execv", False),
                 ("execve", lambda a, e: os.execve(a[0], a, e), "execve", True),
                 ("execvp", lambda a, e: os.execvp(a[0], a), "execvp", False),
                 ("execvpe", lambda a, e: os.execvpe(a[0], a, e), "execvpe", True),
                 ("execl", lambda a, e: os.execl(a[0], *a), "execv", False),
                 ("execle", lambda a, e: os.execle(a[0], *(a + [e])), "execve", True),
                 ("execlp", lambda a, e: os.execlp(a[0], *a), "execvp", False),
                 ("execlpe", lambda a, e: os.execlpe(a[0], *(a + [e])), "execvpe", True),
                 ("posix_spawn", lambda a, e: os.posix_spawn(a[0], a, e), "posix_spawn", True),
                 ("posix_spawnp", lambda a, e: os.posix_spawnp(a[0], a, e), "posix_spawnp", True),
                 ("pty.spawn", lambda a, e: pty.spawn(a), "pty.spawn", False)]
        self.assertEqual(len(cases) + 1, len(D9_APIS))  # os.popen is the one API below: it goes through Popen
        with patcher:
            for label, call, stub, takes_env in cases:
                quiet = ["echo", "hi"] if label == "system" else other  # a shell text that names git counts as a creation
                for process_env in (env_good, env_bad):
                    with self.subTest(api=label, process_env="good" if process_env is env_good else "bad"), \
                            mock.patch.dict(os.environ, clear=True):
                        os.environ.update(process_env)
                        del calls[:]
                        if takes_env:  # the env argument is checked, whatever the process environment is
                            with self.assertRaises(git_guard.GitIsolationError):
                                call(list(creation), env_bad)
                            self.assertEqual(calls, [])
                            call(list(creation), env_good)
                            self.assertEqual([c[0] for c in calls], [stub])
                            call(list(quiet), env_bad)
                            self.assertEqual([c[0] for c in calls], [stub, stub])
                        elif process_env is env_bad:
                            with self.assertRaises(git_guard.GitIsolationError):
                                call(list(creation), None)
                            self.assertEqual(calls, [])
                            call(list(quiet), None)
                            self.assertEqual([c[0] for c in calls], [stub])
                        else:
                            call(list(creation), None)
                            self.assertEqual([c[0] for c in calls], [stub])
        with mock.patch.dict(os.environ):
            del os.environ["GIT_CONFIG_GLOBAL"]
            with mock.patch.object(subprocess.Popen, "_execute_child", side_effect=AssertionError("started")):
                with self.assertRaises(git_guard.GitIsolationError):
                    os.popen("git init " + target)  # os.popen runs the text through Popen(shell=True)
            with patcher, git_guard.unguarded():  # the block lets the other spawn APIs through too
                del calls[:]
                os.system("git init " + target)
                self.assertEqual([c[0] for c in calls], ["system"])

    def test_d9_the_keyword_forms_of_the_spawn_apis_are_checked(self):  # D9: a keyword never bypasses the guard
        self.assert_wrapped()
        good = self.good()
        patcher, calls = self.stubs(["system", "spawnve", "execve", "pty.spawn"])
        with patcher, mock.patch.dict(os.environ):
            del os.environ["GIT_CONFIG_GLOBAL"]
            bad = self.bad()
            for call in (lambda: os.system(command="git init x"), lambda: pty.spawn(argv=["git", "init", "x"]),
                         lambda: os.spawnve(os.P_WAIT, "git", ["git", "init", "x"], env=bad),
                         lambda: os.execve(path="git", argv=["git", "init", "x"], env=bad)):
                with self.assertRaises(git_guard.GitIsolationError):
                    call()
            self.assertEqual(calls, [])
            os.spawnve(os.P_WAIT, "git", ["git", "init", "x"], env=good)
            self.assertEqual(calls[0][2]["env"], good)

    def test_d9_no_test_spawns_git_through_the_other_apis_today(self):  # D9: the measured count, 0 today
        pattern = re.compile(r"\bos\.(system|popen|spawn\w*|exec\w*|posix_spawn\w*)\(|\bpty\.spawn\(")
        hits = []
        for fn in sorted(os.listdir(TESTS_DIR)):
            if fn.endswith(".py") and fn not in ("test_fixture_git_isolation.py", "git_guard.py"):
                with open(os.path.join(TESTS_DIR, fn), encoding="utf-8") as fh:
                    for n, line in enumerate(fh, 1):
                        if pattern.search(line) and "git" in line:
                            hits.append("%s:%d" % (fn, n))
        self.assertEqual(hits, [])

    def test_grandchild_creations_are_a_listed_limit(self):  # D10: gates/ and scripts/ hold no creation today
        root = os.path.dirname(TESTS_DIR)
        pattern = re.compile(r"\"clone\"|\"init\",|git init|git clone")
        seen, hits = 0, []
        for top in ("gates", "scripts"):
            for dirpath, dirnames, filenames in os.walk(os.path.join(root, top)):
                dirnames[:] = [d for d in dirnames if d != "__pycache__"]
                for name in filenames:
                    if name.endswith((".py", ".sh")):
                        seen += 1
                        with open(os.path.join(dirpath, name), encoding="utf-8") as fh:
                            for n, line in enumerate(fh, 1):
                                if pattern.search(line):
                                    hits.append("%s:%d" % (os.path.relpath(os.path.join(dirpath, name), root), n))
        self.assertGreater(seen, 50)
        self.assertEqual(hits, [], "production code creates a repository: a grandchild the guard cannot see")

    def test_d11_install_once(self):  # D11: never wrapped twice; a bound name reaches the wrapper; a mocked Popen is out of scope
        early = subprocess.Popen
        current = subprocess.Popen.__init__
        self.assertTrue(getattr(current, "_git_guard", False))
        self.assertFalse(getattr(current.__wrapped__, "_git_guard", False))
        git_guard.install()
        self.assertIs(subprocess.Popen.__init__, current)
        importlib.reload(tests)
        self.assertIs(subprocess.Popen.__init__, current)
        self.assertIs(early, subprocess.Popen)
        self.assertIs(early.__init__, current)
        with mock.patch.object(early, "_execute_child", side_effect=AssertionError("started")):
            with self.assertRaises(git_guard.GitIsolationError):
                early(["git", "init", self.target()], env=self.bad())
        with mock.patch("subprocess.Popen") as fake:  # nothing runs, so nothing is checked
            subprocess.Popen(["git", "init", self.target()], env=self.bad())
        self.assertEqual(fake.call_count, 1)

    def test_k1_a_long_digit_run_is_refused_by_name_never_read_as_an_int(self):  # D14 K1
        for digits in (4300, 4301):
            with self.subTest(digits=digits):
                env = dict(self.good(), GIT_CONFIG_COUNT="9" * digits)
                self.refused(["git", "init", self.target()], "GIT_CONFIG_COUNT is set", env=env)
                self.passed(["git", "-c", "core.x=" + "9" * digits, "init", self.target()], env=self.good())

    def test_k2_a_code_point_whose_category_differs_between_unicode_versions(self):  # D14 K2: the same verdict on both
        melting = "\U0001fae0"  # Unicode 14: unassigned on 3.9, a symbol on 3.13
        for argv in (["git", "-C", self.target("a" + melting), "init", "x"], [melting + "git", "init", "x"],
                     ["git" + melting, "init", "x"], ["git", "init", self.target(melting)]):
            with self.subTest(argv=argv):
                if argv[0] == "git":
                    self.refused(argv, "git init", env=self.bad())
                else:
                    self.passed(argv, env=self.bad())

    def test_k3_the_error_is_defined_and_raised_the_same_on_both(self):  # D14 K3: no BaseExceptionGroup on 3.9
        self.refused(["git", "init", self.target()], "git init refused: GIT_CONFIG_GLOBAL is absent or empty", env=self.bad())
        self.assertEqual(git_guard.GitIsolationError.__mro__[1:], (BaseException, object))


if __name__ == "__main__":
    unittest.main()
