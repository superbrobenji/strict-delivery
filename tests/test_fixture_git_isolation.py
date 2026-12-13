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
EXEMPT = {}  # Rq-L2-2 (test_drift_lib's MergedAt) is closed: MergedAt is a GitIsolatedTestCase now (Task L2.1a-RT)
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


def covered(rel, cls, load=importlib.import_module):
    """Whether a repository creation in class ``cls`` of the module ``rel`` runs under the fixture git config: the class
    is a ``GitIsolatedTestCase`` subclass. A module's ``setUpModule`` is never read: it cannot remove inherited
    ``GIT_CONFIG_*`` names, nor keep the fixture file in place after it has run (F-R3-1)."""
    mod = load(rel[:-3].replace("/", "."))
    c = getattr(mod, cls, None) if cls is not None else None
    return isinstance(c, type) and issubclass(c, GitIsolatedTestCase)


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
                    found[rel] = {cls: covered(rel, cls) for cls in sorted(creating.get(rel, ()))}
                    for cls, verdict in found[rel].items():
                        self.assertEqual(verdict, GitIsolatedTestCase in getattr(mod, cls).__mro__, cls)
        # hand-typed: test_drift_lib's MergedAt is a GitIsolatedTestCase since Task L2.1a-RT (it was EXEMPT, Rq-L2-2), as Fresh is
        self.assertEqual(found, {"tests/test_drift_lib.py": {"MergedAt": True, "Fresh": True}})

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
