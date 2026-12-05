"""Tests of the fixture git configuration (Task L2.1a, process learnings B5): ``helpers.fixture_gitconfig``, the
``GIT_CONFIG_GLOBAL`` of ``GitIsolatedTestCase``, the two local keys of ``make_repo``, and the scan of every
repository creation in ``tests/*.py``.

Row ids in comments: B1-B6, M1 (the transport child), V4 of the Task L2.1 input-domain table; X5, FG1-FG4, G3, PM2 of
the controller's rows. Every path a test here creates or passes lies under the test's own ``mkdtemp`` sandbox
(``self.tmp``); a call that is meant to be refused before any write runs with ``os.open`` replaced by a function that
fails the test, so a failed guard writes nothing anywhere (FG4)."""
import ast
import errno
import importlib
import itertools
import json
import os
import random
import stat
import subprocess
import types
import unittest
from pathlib import PurePosixPath
from unittest import mock

from tests.helpers import (CLEARED_ENV, GITCONFIG_TEXT, FixtureGitConfigRefused, GitIsolatedTestCase, commit_all,
                           fixture_gitconfig, git, make_repo, within)

TESTS_DIR = os.path.dirname(os.path.abspath(__file__))
FF = os.fsdecode(b"\xff")
SKIP_FF = "APFS refuses non-UTF-8 names (EILSEQ)"
MAINT = {"maintenance", "gc"}
EXPECTED_TEXT = "[maintenance]\n\tauto = false\n[gc]\n\tauto = 0\n"
# Every class that creates a repository and is not (yet) a GitIsolatedTestCase, with the request that fixes it.
EXEMPT = {("tests/test_drift_lib.py", "MergedAt"): "Rq-L2-2"}
IDENTITY = {"GIT_AUTHOR_NAME": "A", "GIT_AUTHOR_EMAIL": "a@example.invalid", "GIT_COMMITTER_NAME": "A",
            "GIT_COMMITTER_EMAIL": "a@example.invalid"}


def creation_calls(tests_dir):
    """``(rel, line, class, function)`` of every ``git(<root>, "init"|"clone", ...)`` and
    ``subprocess.*(["git", "init"|"clone", ...])`` call in ``tests/*.py`` (``ast``; class and function are the
    innermost enclosing names, ``None`` at module level)."""
    out = []
    for fn in sorted(os.listdir(tests_dir)):
        if not fn.endswith(".py"):
            continue
        with open(os.path.join(tests_dir, fn), encoding="utf-8") as fh:
            tree = ast.parse(fh.read())

        def walk(node, cls, func):
            for child in ast.iter_child_nodes(node):
                c, f = cls, func
                if isinstance(child, ast.ClassDef):
                    c = child.name
                elif isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    f = child.name
                elif isinstance(child, ast.Call) and is_creation(child):
                    out.append(("tests/" + fn, child.lineno, cls, func))
                walk(child, c, f)

        walk(tree, None, None)
    return out


def _const(node, *values):
    return isinstance(node, ast.Constant) and node.value in values


def _creation_items(items):
    """Whether the nodes after ``git`` (and after the root, for the helper) name an ``init`` or a ``clone``, with an
    optional ``-C <dir>`` before the subcommand."""
    i = 2 if items and _const(items[0], "-C") else 0
    return len(items) > i and _const(items[i], "init", "clone")


def is_creation(call):
    f = call.func
    if isinstance(f, ast.Name) and f.id == "git":
        return len(call.args) >= 2 and _creation_items(call.args[1:])
    if isinstance(f, ast.Attribute) and isinstance(f.value, ast.Name) and f.value.id == "subprocess":
        if call.args and isinstance(call.args[0], ast.List):
            el = call.args[0].elts
            return len(el) >= 2 and _const(el[0], "git") and _creation_items(el[1:])
    return False


def _fixture_call(node):
    return isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "fixture_gitconfig"


def _is_environ(node):
    return isinstance(node, ast.Attribute) and node.attr == "environ" and isinstance(node.value, ast.Name) and node.value.id == "os"


# What an argument of ``fixture_gitconfig(...)`` or a value of the patch dict may hold: names, constants, attribute
# chains, calls, subscripts, arithmetic, f-strings, tuples, lists, dicts. Nothing that binds a name (``:=``, a lambda, a
# comprehension) and nothing that yields or awaits.
_PLAIN = (ast.Constant, ast.Name, ast.Attribute, ast.Call, ast.Subscript, ast.BinOp, ast.JoinedStr, ast.FormattedValue,
          ast.Tuple, ast.List, ast.Dict, ast.keyword, ast.Slice, ast.expr_context, ast.operator)
_GUARDED = ("os", "mock", "fixture_gitconfig", "setUpModule")


def _plain(node):
    return all(isinstance(n, _PLAIN) for n in ast.walk(node))


def _fixture_value(node):
    return _fixture_call(node) and _plain(node)


def _bindings(tree):
    """``{name: [(node, alias or None), ...]}`` for each guarded name: every place the module binds it, in any scope (a
    conservative reading of "no other top-level binding"): a def or class of that name, a store or delete of the name,
    an import (``alias`` is the ``ast.alias`` that binds it), a ``global`` or ``nonlocal`` naming it, an ``except ... as``,
    a match capture."""
    out = {name: [] for name in _GUARDED}
    for node in ast.walk(tree):
        if isinstance(node, ast.Name) and isinstance(node.ctx, (ast.Store, ast.Del)) and node.id in out:
            out[node.id].append((node, None))
        elif isinstance(node, (ast.Import, ast.ImportFrom)):
            for alias in node.names:
                bound = alias.asname or alias.name.split(".")[0]
                if bound in out:
                    out[bound].append((node, alias))
        elif isinstance(node, (ast.Global, ast.Nonlocal)):
            for name in node.names:
                if name in out:
                    out[name].append((node, None))
        elif not isinstance(node, ast.alias):  # def, class, except-as, match capture: their ``name`` or ``rest``
            for attr in ("name", "rest"):
                if getattr(node, attr, None) in out:
                    out[getattr(node, attr)].append((node, None))
    return out


def _canonical_import(entry, top, module, name):
    """Whether the binding ``entry`` of ``_bindings`` is the one top-level import ``import <name>`` (``module`` None) or
    ``from <module> import <name>``, with no alias."""
    node, alias = entry
    if node not in top or alias is None or alias.name != name or alias.asname is not None:
        return False
    if module is None:
        return isinstance(node, ast.Import)
    return isinstance(node, ast.ImportFrom) and node.level == 0 and node.module == module


def _form_assign(stmt):
    """``os.environ["GIT_CONFIG_GLOBAL"] = fixture_gitconfig(...)``: one target, the call alone on the right."""
    if not (isinstance(stmt, ast.Assign) and len(stmt.targets) == 1):
        return False
    target = stmt.targets[0]
    return (isinstance(target, ast.Subscript) and _is_environ(target.value) and _const(target.slice, "GIT_CONFIG_GLOBAL")
            and _fixture_value(stmt.value))


def _form_patch(first, second):
    """``x = mock.patch.dict(os.environ, {...})`` then ``x.start()``: two positional arguments and no keyword, a dict of
    distinct string constants (no splat, no computed key) with the key ``GIT_CONFIG_GLOBAL`` holding
    ``fixture_gitconfig(...)``, and a ``start()`` of that same name with no arguments."""
    if not (isinstance(first, ast.Assign) and len(first.targets) == 1 and isinstance(first.targets[0], ast.Name)
            and isinstance(first.value, ast.Call)):
        return False
    call, name = first.value, first.targets[0].id
    f = call.func
    if not (isinstance(f, ast.Attribute) and f.attr == "dict" and isinstance(f.value, ast.Attribute) and f.value.attr == "patch"
            and isinstance(f.value.value, ast.Name) and f.value.value.id == "mock"):
        return False
    if call.keywords or len(call.args) != 2 or not _is_environ(call.args[0]) or not isinstance(call.args[1], ast.Dict):
        return False
    entries = call.args[1]
    if not all(isinstance(k, ast.Constant) and isinstance(k.value, str) for k in entries.keys):  # a splat has the key None
        return False
    keys = [k.value for k in entries.keys]
    if len(set(keys)) != len(keys) or "GIT_CONFIG_GLOBAL" not in keys:
        return False
    if not all(_fixture_value(v) if k == "GIT_CONFIG_GLOBAL" else _plain(v) for k, v in zip(keys, entries.values)):
        return False
    start = second.value if isinstance(second, ast.Expr) else None
    return (isinstance(start, ast.Call) and not start.args and not start.keywords and isinstance(start.func, ast.Attribute)
            and start.func.attr == "start" and isinstance(start.func.value, ast.Name) and start.func.value.id == name)


def source_sets_up_fixture(src):
    """Whether the module source sets ``GIT_CONFIG_GLOBAL`` to ``fixture_gitconfig(...)`` in a closed grammar (what
    Rq-L2-2 makes ``tests/test_drift_lib.py`` do); every other source is not covered (R2-1, F-20261129-v4iw). It holds
    exactly when all of these hold:

    * one top-level ``def setUpModule()`` (no decorator, no parameter) and no other binding of that name, and no other
      mention of the name;
    * the guarded names are bound once each, by the plain imports ``from tests.helpers import fixture_gitconfig``,
      ``import os`` and (if bound at all) ``from unittest import mock``; no star import, no ``global`` of them, no store
      to ``os.environ``; ``os`` and ``mock`` are only ever the object of an attribute, ``fixture_gitconfig`` only ever the
      callee of a call (so ``importlib.reload(os)``, ``setattr(os, ...)`` and ``x = os`` are refused);
    * the body of ``setUpModule``, after an optional docstring, is exactly one of two forms: ``os.environ[
      "GIT_CONFIG_GLOBAL"] = fixture_gitconfig(...)``, or ``x = mock.patch.dict(os.environ, {...})`` followed by
      ``x.start()`` (``mock`` must then be imported). Nothing before the form, nothing after it."""
    tree = ast.parse(src)
    top = tree.body
    bound = _bindings(tree)
    defs = bound["setUpModule"]
    if len(defs) != 1 or type(defs[0][0]) is not ast.FunctionDef or defs[0][0] not in top:
        return False
    fn = defs[0][0]
    if len(bound["fixture_gitconfig"]) != 1 or not _canonical_import(bound["fixture_gitconfig"][0], top, "tests.helpers", "fixture_gitconfig"):
        return False
    if len(bound["os"]) != 1 or not _canonical_import(bound["os"][0], top, None, "os"):
        return False
    mocks = bound["mock"]
    if len(mocks) > 1 or (mocks and not _canonical_import(mocks[0], top, "unittest", "mock")):
        return False
    if any(isinstance(n, ast.ImportFrom) and any(a.name == "*" for a in n.names) for n in ast.walk(tree)):
        return False
    if any(isinstance(n, ast.Attribute) and n.attr == "environ" and isinstance(n.ctx, (ast.Store, ast.Del)) for n in ast.walk(tree)):
        return False
    parents = {child: node for node in ast.walk(tree) for child in ast.iter_child_nodes(node)}
    for node in ast.walk(tree):
        if not isinstance(node, ast.Name):
            continue
        parent = parents.get(node)
        if node.id == "setUpModule":
            return False
        if node.id in ("os", "mock") and not (isinstance(parent, ast.Attribute) and parent.value is node):
            return False
        if node.id == "fixture_gitconfig" and not (isinstance(parent, ast.Call) and parent.func is node):
            return False
    a = fn.args
    if (fn.decorator_list or getattr(fn, "type_params", None) or a.posonlyargs or a.args or a.vararg or a.kwonlyargs or a.kwarg
            or a.defaults or a.kw_defaults):
        return False
    body = list(fn.body)
    if body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant) and isinstance(body[0].value.value, str):
        body = body[1:]  # the docstring
    if len(body) == 1:
        return _form_assign(body[0])
    return len(body) == 2 and bool(mocks) and _form_patch(body[0], body[1])


def module_sets_up_fixture(rel):
    with open(os.path.join(os.path.dirname(TESTS_DIR), rel), encoding="utf-8") as fh:
        return source_sets_up_fixture(fh.read())


def covered(rel, cls, load=importlib.import_module, sets_up=module_sets_up_fixture):
    """Whether a repository creation in class ``cls`` of the module ``rel`` runs under the fixture git config: the
    class is a ``GitIsolatedTestCase``, or its module's ``setUpModule`` calls ``fixture_gitconfig``."""
    if sets_up(rel):
        return True
    mod = load(rel[:-3].replace("/", "."))
    c = getattr(mod, cls, None) if cls is not None else None
    return isinstance(c, type) and issubclass(c, GitIsolatedTestCase)


# ---- R2a: the generated product that tests ``source_sets_up_fixture`` (F-20261129-v4iw) ----
# One cell is a (form, perturbation, position, docstring) of a ``setUpModule`` source. The verdict is True for the
# perturbation "none" and False for every other cell: each perturbation is a way the source can end without
# ``GIT_CONFIG_GLOBAL`` set to the fixture file, or leaves the closed grammar of ``source_sets_up_fixture``.

B6_FORMS = ("assign", "patch")
B6_POSITIONS = ("before", "after")  # before or after the form (body, entry) or before or after the def (module)
B6_DOCS = (False, True)  # whether the function starts with a docstring
B6_CALL = 'fixture_gitconfig(os.path.join(os.sep, "x", "home"))'
B6_HOME_ENTRY = '"HOME": "/h"'
B6_IMPORTS = ("import os", "from unittest import mock", "from tests.helpers import fixture_gitconfig")


def b6_assign(value=B6_CALL, target='os.environ["GIT_CONFIG_GLOBAL"]'):
    return ["%s = %s" % (target, value)]


def b6_patch(value=B6_CALL, key='"GIT_CONFIG_GLOBAL"', target="os.environ", callee="mock.patch.dict", before=(), after=(),
             tail="", start="_p.start()", store="_p"):
    entries = [B6_HOME_ENTRY] + list(before) + ["%s: %s" % (key, value)] + list(after)
    return ["%s = %s(%s, {%s}%s)" % (store, callee, target, ", ".join(entries), tail)] + ([start] if start else [])


def b6_value(value):
    return {"assign": b6_assign(value), "patch": b6_patch(value)}


def b6_indent(lines):
    return ["    " + line for line in lines]


# Members by site; (name, ...) with a name unique over every table. Statements that go into the body, before or after
# the form: (name, lines).
B6_BODY = (
    ("return", ["return"]),                                                           # (a) with the form after it
    ("raise", ['raise RuntimeError("x")']),
    ("override", ['os.environ["GIT_CONFIG_GLOBAL"] = "/dev/null"']),                  # (b)
    ("del", ['del os.environ["GIT_CONFIG_GLOBAL"]']),                                 # (c)
    ("pop", ['os.environ.pop("GIT_CONFIG_GLOBAL")']),                                 # (d)
    ("pop with default", ['os.environ.pop("GIT_CONFIG_GLOBAL", None)']),
    ("clear", ["os.environ.clear()"]),
    ("update", ['os.environ.update({"GIT_CONFIG_GLOBAL": "/dev/null"})']),
    ("unsetenv", ['os.unsetenv("GIT_CONFIG_GLOBAL")']),
    ("environ rebound", ["os.environ = {}"]),                                         # (j)
    ("reload", ["import importlib", "importlib.reload(os)"]),
    ("string statement", ['"not a docstring"']),
    ("pass", ["pass"]),
    ("other variable set", ['os.environ["HOME"] = "/nowhere"']),
    ("fixture name shadowed", ['fixture_gitconfig = lambda h: "/dev/null"']),        # (i), in the body
    ("patch of another target", ['mock.patch.dict(other, {"GIT_CONFIG_GLOBAL": "/dev/null"}).start()']),
    ("nested def", ["def _f():", "    pass"]),
    ("assert", ["assert True"]),
    ("global statement", ["global _g"]),
    ("benign call", ['print("x")']),
    ("patch stopped", ["_p.stop()"]),                                                 # (e), patch form only
    ("patch stopped through an alias", ["_q = _p", "_q.stop()"]),                     # patch form only
)
# The form wrapped by a compound statement: (name, lines before the form (the form is indented), lines after it).
B6_WRAP = (
    ("under if True", ["if True:"], []),
    ("under if False", ["if False:"], []),
    ("under else", ["if False:", "    pass", "else:"], []),
    ("under try", ["try:"], ["except Exception:", "    pass"]),
    ("under with", ["with open(os.devnull):"], []),
    ("under for", ["for _ in ():"], []),
    ("under while", ["while False:"], []),
    ("in a nested def", ["def _f():"], []),
    ("in a nested def, called", ["def _f():"], ["_f()"]),
    ("in a class body", ["class _C:"], []),
)
# The form replaced by another one: (name, {form: lines}); a form with no lines is in B6_UNBUILDABLE.
B6_FORM_VARIANTS = (
    ("other value", b6_value('"/dev/null"')),
    ("other variable", {"assign": b6_assign(target='os.environ["PATH"]'), "patch": b6_patch(key='"PATH"')}),
    ("attribute call on another object", b6_value("x." + B6_CALL)),
    ("attribute call through helpers", b6_value("helpers." + B6_CALL)),
    ("value not a bare call", b6_value(B6_CALL + ' + "x"')),
    ("value conditional", b6_value(B6_CALL + ' if True else "/dev/null"')),
    ("value or default", b6_value(B6_CALL + ' or "/dev/null"')),
    ("walrus in the argument", b6_value("fixture_gitconfig((os := other))")),
    ("lambda in the argument", b6_value('fixture_gitconfig((lambda: "h")())')),
    ("comprehension in the argument", b6_value('fixture_gitconfig([a for a in "b"][0])')),
    ("two targets", {"assign": ["_a = " + b6_assign()[0]], "patch": b6_patch(store="_a = _p")}),
    ("environ through an alias", {"assign": ["_e = os.environ"] + b6_assign(target='_e["GIT_CONFIG_GLOBAL"]'),
                                  "patch": ["_e = os.environ"] + b6_patch(target="_e")}),
    ("other target", {"assign": b6_assign(target='other["GIT_CONFIG_GLOBAL"]'), "patch": b6_patch(target="other")}),
    ("environ copy as target", {"assign": b6_assign(target='os.environ.copy()["GIT_CONFIG_GLOBAL"]'),
                                "patch": b6_patch(target="os.environ.copy()")}),
    ("setdefault", {"assign": ['os.environ.setdefault("GIT_CONFIG_GLOBAL", %s)' % B6_CALL]}),
    ("putenv", {"assign": ['os.putenv("GIT_CONFIG_GLOBAL", %s)' % B6_CALL]}),
    ("string as target", {"patch": b6_patch(target='"os.environ"')}),
    ("unittest.mock callee", {"patch": b6_patch(callee="unittest.mock.patch.dict")}),
    ("bare patch callee", {"patch": b6_patch(callee="patch.dict")}),
    ("clear keyword", {"patch": b6_patch(tail=", clear=True")}),
    ("third positional argument", {"patch": b6_patch(tail=", False")}),
    ("never started", {"patch": b6_patch(start=None)}),                               # (e), no start
    ("start with an argument", {"patch": b6_patch(start="_p.start(1)")}),
    ("enter instead of start", {"patch": b6_patch(start="_p.__enter__()")}),
    ("start before the patch exists", {"patch": ["_p.start()"] + b6_patch(start=None)}),  # (f)
    ("start of another object", {"patch": b6_patch(start="_q.start()")}),
    ("start under if", {"patch": b6_patch(start=None) + ["if True:", "    _p.start()"]}),
)
# An entry added to the patch dict, before or after the fixture entry: (name, entry text); patch form only.
B6_ENTRIES = (
    ("duplicate key, other value", '"GIT_CONFIG_GLOBAL": "/dev/null"'),                # (h)
    ("duplicate key, fixture value", '"GIT_CONFIG_GLOBAL": ' + B6_CALL),
    ("dict splat", '**{"GIT_CONFIG_GLOBAL": "/dev/null"}'),
    ("non-constant key", 'k: "v"'),
    ("bytes key", 'b"GIT_CONFIG_GLOBAL": "v"'),
    ("computed key", '"GIT_" + "CONFIG_GLOBAL": "/dev/null"'),
)
# The ``def`` line replaced: (name, lines).
B6_DEFS = (
    ("async def", ["async def setUpModule():"]),
    ("decorated", ["@_deco", "def setUpModule():"]),
    ("with a parameter", ["def setUpModule(x=None):"]),
    ("with *args", ["def setUpModule(*a):"]),
    ("with a keyword-only parameter", ["def setUpModule(*, k=1):"]),
)
# One import line replaced: (name, the line, its replacement lines).
B6_IMPORT_CHANGES = (
    ("no fixture import", B6_IMPORTS[2], []),
    ("fixture from another module", B6_IMPORTS[2], ["from other import fixture_gitconfig"]),
    ("fixture under an alias", B6_IMPORTS[2], ["from tests.helpers import fixture_gitconfig as g"]),
    ("module imported, not the name", B6_IMPORTS[2], ["from tests import helpers"]),
    ("fixture relative import", B6_IMPORTS[2], ["from .helpers import fixture_gitconfig"]),
    ("fixture star import", B6_IMPORTS[2], ["from tests.helpers import *"]),
    ("fixture imported twice", B6_IMPORTS[2], [B6_IMPORTS[2], B6_IMPORTS[2]]),
    ("fixture import under try", B6_IMPORTS[2], ["try:", "    from tests.helpers import fixture_gitconfig", "except ImportError:",
                                                  "    fixture_gitconfig = None"]),
    ("no os import", B6_IMPORTS[0], []),
    ("os under an alias", B6_IMPORTS[0], ["import os as o"]),
    ("os from another module", B6_IMPORTS[0], ["import posix as os"]),
    ("no mock import", B6_IMPORTS[1], []),
    ("mock from another module", B6_IMPORTS[1], ["import mock"]),
    ("mock under an alias", B6_IMPORTS[1], ["from unittest import mock as mk"]),
)
# Module-level statements, before or after the def: (name, lines).
B6_MODULE = (
    ("setUpModule redefined", ["def setUpModule():", "    pass"]),                         # (g)
    ("setUpModule rebound to None", ["setUpModule = None"]),
    ("setUpModule deleted", ["del setUpModule"]),
    ("setUpModule attribute set", ["setUpModule.__code__ = (lambda: None).__code__"]),
    ("setUpModule redefined as async", ["async def setUpModule():", "    pass"]),
    ("setUpModule redefined as a class", ["class setUpModule:", "    pass"]),
    ("setUpModule imported", ["from other import setUpModule"]),
    ("fixture name shadowed at module level", ['fixture_gitconfig = lambda h: "/dev/null"']),  # (i)
    ("fixture name deleted", ["del fixture_gitconfig"]),
    ("os rebound", ["os = None"]),
    ("os deleted", ["del os"]),
    ("os rebound under if", ["if True:", "    os = None"]),
    ("os rebound through global", ["def _f():", "    global os", "    os = None"]),
    ("os aliased", ["_o = os"]),
    ("mock rebound", ["mock = None"]),
    ("os.environ rebound at module level", ["os.environ = {}"]),
    ("os.environ deleted", ["del os.environ"]),
    ("os.environ replaced by setattr", ['setattr(os, "environ", {})']),
    ("os reloaded", ["import importlib", "importlib.reload(os)"]),
    ("star import at module level", ["from tests.helpers import *"]),
)
B6_GROUPS = (("body", B6_BODY), ("wrap", B6_WRAP), ("form", B6_FORM_VARIANTS), ("entry", B6_ENTRIES), ("def", B6_DEFS),
             ("import", B6_IMPORT_CHANGES), ("module", B6_MODULE))
B6_POSITIONED = ("body", "entry", "module")
_NO_PATCH = "the assign form has no patch object"
_NO_DICT = "an assignment has no patch dict to add an entry to"
_NO_START = "an assignment has no start call to vary"
_NO_MOCK = "the assign form never reads mock: without its binding the verdict stays True, so the cell is no member"
# The filter: (name, form or None, position or None, docstring or None, reason); None matches every value. Every rule
# must remove at least one cell (a stale rule fails), and nothing else is removed.
B6_UNBUILDABLE = (
    ("patch stopped", "assign", None, None, _NO_PATCH + " to stop"),
    ("patch stopped through an alias", "assign", None, None, _NO_PATCH + " to stop"),
    ("string statement", None, "before", False, "with no docstring the string before the form is the docstring: the cell equals none"),
    ("setdefault", "patch", None, None, "setdefault is a call of os.environ itself and has no patch counterpart"),
    ("putenv", "patch", None, None, "putenv is a call of os and has no patch counterpart"),
    ("string as target", "assign", None, None, "an assignment has no patch target to spell as a string"),
    ("unittest.mock callee", "assign", None, None, "an assignment has no patch callee"),
    ("bare patch callee", "assign", None, None, "an assignment has no patch callee"),
    ("clear keyword", "assign", None, None, "an assignment has no keyword argument"),
    ("third positional argument", "assign", None, None, "an assignment has no positional arguments to add to"),
    ("never started", "assign", None, None, _NO_START),
    ("start with an argument", "assign", None, None, _NO_START),
    ("enter instead of start", "assign", None, None, _NO_START),
    ("start before the patch exists", "assign", None, None, _NO_START),
    ("start of another object", "assign", None, None, _NO_START),
    ("start under if", "assign", None, None, _NO_START),
    ("duplicate key, other value", "assign", None, None, _NO_DICT),
    ("duplicate key, fixture value", "assign", None, None, _NO_DICT),
    ("dict splat", "assign", None, None, _NO_DICT),
    ("non-constant key", "assign", None, None, _NO_DICT),
    ("bytes key", "assign", None, None, _NO_DICT),
    ("computed key", "assign", None, None, _NO_DICT),
    ("no mock import", "assign", None, None, _NO_MOCK),
    ("mock under an alias", "assign", None, None, _NO_MOCK),
)


def b6_source(form, doc, group, member, position):
    """The source of one cell: the three imports, the def with its body, and the member's change (``group`` None: none)."""
    imports, head, mod_before, mod_after = list(B6_IMPORTS), ["def setUpModule():"], [], []
    before, after = [], []
    body = b6_patch() if form == "patch" else b6_assign()
    if group == "body":
        (before if position == "before" else after).extend(member[1])
    elif group == "module":
        (mod_before if position == "before" else mod_after).extend(member[1])
    elif group == "wrap":
        body = member[1] + b6_indent(body) + member[2]
    elif group == "form":
        body = member[1][form]
    elif group == "entry":
        assert form == "patch", "an entry belongs to the patch dict"
        body = b6_patch(before=[member[1]] if position == "before" else (), after=[member[1]] if position == "after" else ())
    elif group == "def":
        head = member[1]
    elif group == "import":
        at = imports.index(member[1])
        imports[at:at + 1] = member[2]
    lines = imports + mod_before + head + b6_indent((['"""Doc."""'] if doc else []) + before + body + after) + mod_after
    return "\n".join(lines) + "\n"


def b6_cells():
    """``(cells, skipped)``: the product form x perturbation x position x docstring (position only for the groups in
    ``B6_POSITIONED``, plus the perturbation "none"), minus the members ``B6_UNBUILDABLE`` removes. ``cells`` are
    ``(label, source, expected)``, expected True for "none" alone; ``skipped`` are ``(label, index of the rule)``."""
    raw = []
    for form in B6_FORMS:
        for doc in B6_DOCS:
            raw.append((form, "none", None, doc, None, None))
            for group, members in B6_GROUPS:
                for member in members:
                    for position in (B6_POSITIONS if group in B6_POSITIONED else (None,)):
                        raw.append((form, member[0], position, doc, group, member))
    cells, skipped = [], []
    for form, name, position, doc, group, member in raw:
        label = "%s | %s | %s | docstring %s" % (form, name, position or "-", "yes" if doc else "no")
        rules = [i for i, (n, f, p, d, _reason) in enumerate(B6_UNBUILDABLE)
                 if n == name and f in (None, form) and p in (None, position) and d in (None, doc)]
        if rules:
            skipped.append((label, rules[0]))
        else:
            cells.append((label, b6_source(form, doc, group, member, position), name == "none"))
    return cells, skipped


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
        self.assertGreaterEqual(len(calls), 100)
        problems = []
        for rel, line, cls, func in calls:
            if rel == "tests/helpers.py" and func in ("make_repo", "_make_repo_slow", "root_forms"):  # _make_repo_slow: make_repo's old body, called only by make_repo
                continue
            if (rel, cls) in EXEMPT:
                continue
            if not covered(rel, cls):
                problems.append("%s:%d %s" % (rel, line, cls))
        self.assertEqual(problems, [])

    def test_exempt_entries_still_needed(self):  # B6: an EXEMPT entry whose class is now covered is stale
        for (rel, cls), request in EXEMPT.items():
            with self.subTest(rel=rel, cls=cls):
                self.assertTrue(any(r == rel and c == cls for r, _l, c, _f in creation_calls(TESTS_DIR)), request)
                self.assertFalse(covered(rel, cls), "%s is covered now: drop %s" % (cls, request))

    def test_covered_rule_by_examples(self):  # B6: the rule that decides a creation is covered, on typed cases
        class Plain(unittest.TestCase):
            pass

        class Isolated(GitIsolatedTestCase):
            pass

        fake = types.SimpleNamespace(Plain=Plain, Isolated=Isolated, notaclass=3)
        load = {"tests.x": fake}.__getitem__
        no, yes = (lambda rel: False), (lambda rel: True)
        self.assertTrue(covered("tests/x.py", "Isolated", load, no))
        self.assertFalse(covered("tests/x.py", "Plain", load, no))
        self.assertFalse(covered("tests/x.py", "notaclass", load, no))
        self.assertFalse(covered("tests/x.py", "nothere", load, no))
        self.assertFalse(covered("tests/x.py", None, load, no))
        self.assertTrue(covered("tests/x.py", "Plain", load, yes))
        imp = "import os\nfrom unittest import mock\nfrom tests.helpers import fixture_gitconfig\n"
        patch = "_P = mock.patch.dict(os.environ, {'HOME': home, 'GIT_CONFIG_GLOBAL': fixture_gitconfig(home)})\n"
        for name, src, want in (  # F1: covered only for the exact form
                ("assignment", imp + "def setUpModule():\n    os.environ['GIT_CONFIG_GLOBAL'] = fixture_gitconfig(home)\n", True),
                ("started patch", imp + "def setUpModule():\n    " + patch + "    _P.start()\n", True),
                ("call without the assignment", imp + "def setUpModule():\n    env = {'GIT_CONFIG_GLOBAL': '/dev/null'}\n"
                 "    fixture_gitconfig(home)\n", False),
                ("under if False", imp + "def setUpModule():\n    if False:\n"
                 "        os.environ['GIT_CONFIG_GLOBAL'] = fixture_gitconfig(home)\n", False),
                ("attribute call on another object", imp + "def setUpModule():\n"
                 "    os.environ['GIT_CONFIG_GLOBAL'] = x.fixture_gitconfig(home)\n", False),
                ("attribute call through helpers", "from tests import helpers\ndef setUpModule():\n"
                 "    os.environ['GIT_CONFIG_GLOBAL'] = helpers.fixture_gitconfig(home)\n", False),
                ("nested function never called", imp + "def setUpModule():\n    def f():\n"
                 "        os.environ['GIT_CONFIG_GLOBAL'] = fixture_gitconfig(home)\n", False),
                ("another value", imp + "def setUpModule():\n    os.environ['GIT_CONFIG_GLOBAL'] = '/dev/null'\n"
                 "    y = fixture_gitconfig(home)\n", False),
                ("another variable", imp + "def setUpModule():\n    os.environ['HOME'] = fixture_gitconfig(home)\n", False),
                ("patch never started", imp + "def setUpModule():\n    " + patch, False),
                ("patch under if", imp + "def setUpModule():\n    if cond:\n        " + patch + "        _P.start()\n", False),
                ("dict of another call", imp + "def setUpModule():\n    print({'GIT_CONFIG_GLOBAL': fixture_gitconfig(home)})\n",
                 False),
                ("name not imported", "def setUpModule():\n    os.environ['GIT_CONFIG_GLOBAL'] = fixture_gitconfig(home)\n", False),
                ("name imported from another module", "from other import fixture_gitconfig\ndef setUpModule():\n"
                 "    os.environ['GIT_CONFIG_GLOBAL'] = fixture_gitconfig(home)\n", False),
                ("name imported under an alias", "from tests.helpers import fixture_gitconfig as g\ndef setUpModule():\n"
                 "    os.environ['GIT_CONFIG_GLOBAL'] = fixture_gitconfig(home)\n", False),
                ("not in setUpModule", imp + "def other():\n    os.environ['GIT_CONFIG_GLOBAL'] = fixture_gitconfig(home)\n",
                 False)):
            with self.subTest(source=name):
                self.assertEqual(source_sets_up_fixture(src), want)

    def test_covered_rule_generated_product(self):  # R2a (F-20261129-v4iw): the closed grammar, on a generated product
        cells, skipped = b6_cells()
        names = [m[0] for _g, members in B6_GROUPS for m in members]
        self.assertEqual(len(names), len(set(names)))  # a perturbation name is unique over every table
        self.assertEqual(len(B6_UNBUILDABLE), 24)
        self.assertEqual({rule for _label, rule in skipped}, set(range(len(B6_UNBUILDABLE))))  # no stale rule
        for _n, _f, _p, _d, reason in B6_UNBUILDABLE:
            self.assertTrue(reason and "\n" not in reason)
        # hand-typed: 2 docstring states x [none 2 forms + body 22 x 2 forms x 2 positions + wrap 10 x 2 forms
        # + form variants 27 x 2 forms + entries 6 x 2 forms x 2 positions + defs 5 x 2 forms + import changes 14 x 2 forms
        # + module statements 20 x 2 forms x 2 positions]
        self.assertEqual(len(cells) + len(skipped), 2 * (2 + 22 * 2 * 2 + 10 * 2 + 27 * 2 + 6 * 2 * 2 + 5 * 2 + 14 * 2 + 20 * 2 * 2))
        # hand-typed skipped: patch-only body 2 x assign x 2 positions x 2 docstrings, the string before the form with no
        # docstring x 2 forms, assign-only variants 2 x patch x 2 docstrings, patch-only variants 11 x assign x 2
        # docstrings, entries 6 x assign x 2 positions x 2 docstrings, mock imports 2 x assign x 2 docstrings
        self.assertEqual(len(skipped), 2 * 1 * 2 * 2 + 1 * 2 + 2 * 1 * 2 + 11 * 1 * 2 + 6 * 1 * 2 * 2 + 2 * 1 * 2)
        self.assertEqual(len(cells), 548)
        self.assertEqual(len({label for label, _src, _want in cells}), len(cells))
        self.assertEqual(sum(1 for _label, _src, want in cells if want), 4)  # none: 2 forms x 2 docstring states
        for label, src, want in cells:
            with self.subTest(cell=label):
                self.assertEqual(source_sets_up_fixture(src), want, src)

    def test_real_setup_modules_classification(self):  # R2b: every tests/*.py that defines setUpModule, as before R2-1
        found = {}
        for fn in sorted(os.listdir(TESTS_DIR)):
            if fn.endswith(".py"):
                with open(os.path.join(TESTS_DIR, fn), encoding="utf-8") as fh:
                    tree = ast.parse(fh.read())
                if any(isinstance(n, ast.FunctionDef) and n.name == "setUpModule" for n in tree.body):
                    found["tests/" + fn] = module_sets_up_fixture("tests/" + fn)
        self.assertEqual(found, {"tests/test_drift_lib.py": False})  # Rq-L2-2: exempt until it calls fixture_gitconfig

    def test_no_unused_module_function(self):  # F10, R2-2: every module-level function and import of this file is used
        with open(os.path.abspath(__file__), encoding="utf-8") as fh:
            tree = ast.parse(fh.read())
        defined = {n.name for n in tree.body if isinstance(n, ast.FunctionDef)}
        imported = set()
        for n in tree.body:
            if isinstance(n, ast.Import):
                imported.update((a.asname or a.name).split(".")[0] for a in n.names)
            elif isinstance(n, ast.ImportFrom):
                imported.update(a.asname or a.name for a in n.names)
        used = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load)}
        self.assertEqual(sorted(defined - used), [])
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


if __name__ == "__main__":
    unittest.main()
