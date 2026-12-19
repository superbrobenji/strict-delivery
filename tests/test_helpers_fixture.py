"""Tests of Task CI2 (test-suite speed): the per-process template behind ``tests.helpers.make_repo`` (input-domain table
task-CI2-domain.md rows F1-F10, K1-K3, H1-H7) and the optional-locks default of ``helpers.git`` with the ``.git`` mtime
and index oracles (rows L1, L2).

Expected values are built here with raw ``git`` commands (an oracle independent of ``helpers``): the same commands the
slow path ran before this task, never a second call of the code under test."""
import ast
import collections
import contextlib
import hashlib
import importlib
import inspect
import os
import random
import re
import stat
import subprocess
import sys
import tempfile
import threading
import types
import unittest
from unittest import mock

from tests import git_guard, helpers
from tests.helpers import GitIsolatedTestCase, git, make_repo, minimal_config

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUTER_XDG = "XDG_CONFIG_HOME" in os.environ  # at import, before any setUp (FastPathProbeTest, the PR #50 diagnostic)
MINIMAL_TEXT = "schema: config/2\nframework_version: 0.0.0\nprofile: strict\n"
# The second committed file of every fixture, as main's make_repo writes it (14b518a, tests/helpers.py: the line
# `write_record(tmp, ".strict-delivery/context.yml", {"schema": "context/1"})  # the gate_context producer makes this file
# required (Rq-5-2)` before `commit_all`; docstring "with the config and a minimal context.yml committed"): written here as
# raw bytes, an oracle independent of ``helpers.emit``.
CONTEXT_TEXT = "schema: context/1\n"
RAW_ENV = {
    "GIT_AUTHOR_NAME": "Fixture Author", "GIT_AUTHOR_EMAIL": "author@example.invalid",
    "GIT_AUTHOR_DATE": "2026-01-01T00:00:00+0000", "GIT_COMMITTER_NAME": "Fixture Committer",
    "GIT_COMMITTER_EMAIL": "committer@example.invalid", "GIT_COMMITTER_DATE": "2026-01-01T00:00:00+0000",
    "LC_ALL": "C",
}


def raw(root, *args, optional_locks=True):
    """Plain git, no helper: returns (returncode, stdout, stderr text)."""
    env = dict(os.environ)
    env.update(RAW_ENV)
    if not optional_locks:
        env["GIT_OPTIONAL_LOCKS"] = "0"
    p = subprocess.run(["git", "-C", root] + list(args), env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    return p.returncode, p.stdout.decode("utf-8", "replace").strip(), p.stderr.decode("utf-8", "replace")


def rawok(root, *args):
    rc, out, err = raw(root, *args)
    if rc != 0:
        raise AssertionError("raw git %s failed: %s" % (" ".join(args), err))
    return out


def slow_build(root, text=MINIMAL_TEXT):
    """What ``make_repo`` built before the template: init, five config lines, the config file and main's minimal
    context file, add, commit."""
    rawok(root, "init", "-q", "-b", "main")
    for k, v in (("user.email", "fixture@example.invalid"), ("user.name", "Fixture"), ("commit.gpgsign", "false"),
                 ("maintenance.auto", "false"), ("gc.auto", "0")):
        rawok(root, "config", k, v)
    path = os.path.join(root, ".strict-delivery", "config.yml")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as fh:
        fh.write(text)
    with open(os.path.join(root, ".strict-delivery", "context.yml"), "w", encoding="utf-8", newline="") as fh:
        fh.write(CONTEXT_TEXT)
    rawok(root, "add", "-A")
    rawok(root, "commit", "-q", "--allow-empty", "-m", "fixture")
    return root


def facts(root):
    """Everything the equivalence rows compare: head, branch, tracked paths with blob ids, local config, status, fsck,
    the bytes of the tracked files."""
    tracked = rawok(root, "ls-tree", "-r", "-z", "HEAD")
    paths = [ln.split("\t", 1)[1] for ln in tracked.split("\0") if ln]
    data = {}
    for rel in paths:
        with open(os.path.join(root, rel), "rb") as fh:
            data[rel] = fh.read()
    cfg = rawok(root, "config", "--local", "--list")
    rc, fsck, ferr = raw(root, "fsck", "--strict")
    return {
        "head": rawok(root, "rev-parse", "HEAD"), "branch": rawok(root, "symbolic-ref", "HEAD"),
        "tracked": tracked, "bytes": data, "config": cfg,
        "status": rawok(root, "status", "--porcelain", "--untracked-files=all"),
        "fsck": (rc, fsck, ferr), "log": rawok(root, "log", "--format=%H %an <%ae> %cn <%ce> %at %ct %s"),
    }


def tree_state(top):
    """Relative path -> (kind, mode, sha256 of bytes or link target) of every entry under ``top`` (mtimes excluded)."""
    out = {}
    for d, dirs, files in os.walk(top):
        for n in dirs + files:
            p = os.path.join(d, n)
            st = os.lstat(p)
            if stat.S_ISLNK(st.st_mode):
                body = os.readlink(p)
            elif stat.S_ISREG(st.st_mode):
                with open(p, "rb") as fh:
                    body = hashlib.sha256(fh.read()).hexdigest()
            else:
                body = None
            out[os.path.relpath(p, top)] = (stat.S_IFMT(st.st_mode), stat.S_IMODE(st.st_mode), body)
    return out


def index_state(root):
    path = os.path.join(root, ".git", "index")
    with open(path, "rb") as fh:
        return fh.read(), os.stat(path).st_mtime_ns


class Base(GitIsolatedTestCase):
    # F-20261128-fwtc (row F4a) and F-20261128-w5wd: an inherited XDG_CONFIG_HOME refuses both fast paths;
    # GitIsolatedTestCase.setUp removes it for every test (XdgIsolationTest), so no setUp of its own here.

    @staticmethod
    def write(d, rel, data):
        p = os.path.join(d, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "wb") as fh:
            fh.write(data)

    def fresh(self, name):
        d = self.inside(os.path.join(self.tmp, name))  # checked before it is created: a name like ".." fails the test
        os.mkdir(d)
        return d

    def inside(self, path):
        """SAFETY (rows D2, D3, E4; F-20261126-djav): returns ``path`` unchanged when its real path equals or lies below
        the real path of this test's own directory (``self.tmp``, which holds every ``self.sandbox()`` box), else fails the
        test with a message that starts ``inside:`` before any guard or write sees the path. ``path`` is exactly ``str``
        (anything else is a ``TypeError``, before any filesystem call) and absolute (a relative path depends on the
        working directory). Only ``realpath`` is called, which looks at links and never opens, creates or writes the
        path. The comparison is case-folded, as ``helpers._overlaps`` compares (chosen: the pair-matrix test hands the
        guards the case-folded spelling of a path of its sandbox, which must reach the guard; on a case-insensitive file
        system that spelling is the same directory, on a case-sensitive one it names nothing that exists). It is not a
        lock: a component swapped for a link after the check is seen by the next call only, which is why the call
        stands in the argument of the guard call itself."""
        if type(path) is not str:
            raise TypeError("inside: path must be exactly str, not %s" % type(path).__name__)
        if "\0" in path:  # not every interpreter's realpath refuses it: one named verdict on both
            self.fail("inside: %r holds a NUL" % (path,))
        try:
            os.fsencode(path)
        except UnicodeEncodeError:  # a lone surrogate no file system name can hold
            self.fail("inside: %r cannot be encoded as a file system name" % (path,))
        if not os.path.isabs(path):
            self.fail("inside: %r is not an absolute path" % (path,))
        real, home = os.path.realpath(path), os.path.realpath(self.tmp)  # lstat and readlink only; never raises here
        folded, top = real.casefold(), home.casefold().rstrip(os.sep)  # only the real path "/" ends in a separator
        if folded != top and not folded.startswith(top + os.sep):
            self.fail("inside: %r is not inside this test's directory %r" % (path, home))
        return path

    def sandbox(self):
        """SAFETY (a test of a refusal guard must never reach a real shared directory if the guard fails): from here
        to the end of the test, the template and history roots are made fresh, inside a private ``box`` under this
        test's own temporary directory (``tempfile.tempdir`` is ``box``, the registries are empty, nothing is
        registered with the real ``atexit``; the roots are removed by this test's cleanup). The roots, their parent
        (``box``) and every path built from them lie inside ``self.tmp``; so a guard that fails writes there only.
        Returns ``box``."""
        box = os.path.realpath(tempfile.mkdtemp(prefix="box-", dir=self.tmp))
        exits = []
        for p in (mock.patch.object(tempfile, "tempdir", box), mock.patch.object(helpers, "_TEMPLATE_ROOT", []),
                  mock.patch.object(helpers, "_HISTORY_ROOT", []), mock.patch.object(helpers, "_TEMPLATES", {}),
                  mock.patch.object(helpers, "_HISTORIES", {}),
                  mock.patch.object(helpers, "atexit", types.SimpleNamespace(register=exits.append))):
            p.start()
            self.addCleanup(p.stop)
        self.addCleanup(lambda: [fn() for fn in exits])  # runs before the patches stop and before self.tmp is removed
        return box

    def no_copy(self):
        """Patch that fails the test if the fast path (a copy of the template) is taken."""
        return mock.patch.object(helpers.shutil, "copytree", side_effect=AssertionError("fast path taken"))

    def stat_dirty_repo(self, name="dirty"):
        """A fixture repository whose tracked file is stat-dirty with equal content: a plain ``git status`` refreshes
        and rewrites ``.git/index`` (as the PR-5c flake showed), a status under GIT_OPTIONAL_LOCKS=0 does not."""
        root = make_repo(self.fresh(name))
        os.utime(os.path.join(root, ".strict-delivery", "config.yml"), (1, 1))
        return root


class EquivalenceTest(Base):
    def test_f1_default_equals_slow_build(self):  # F1
        fast = make_repo(self.fresh("fast"))
        slow = slow_build(self.fresh("slow"))
        self.assertEqual(facts(fast), facts(slow))
        f = facts(fast)
        self.assertEqual(f["branch"], "refs/heads/main")
        self.assertEqual(f["status"], "")
        self.assertEqual(f["fsck"][0], 0, f["fsck"])
        self.assertEqual(f["bytes"], {".strict-delivery/config.yml": MINIMAL_TEXT.encode(),
                                      ".strict-delivery/context.yml": CONTEXT_TEXT.encode()})
        for want in ("user.email=fixture@example.invalid", "user.name=Fixture", "commit.gpgsign=false",
                     "maintenance.auto=false", "gc.auto=0", "core.bare=false"):
            self.assertIn(want, f["config"].splitlines())
        self.assertEqual(tree_state(os.path.join(fast, ".git", "hooks")), tree_state(os.path.join(slow, ".git", "hooks")))

    def test_f2_config_variants(self):  # F2
        minimal = minimal_config()
        other = {"schema": "config/2", "framework_version": "1.2.3", "profile": "light", "base_branch": "trunk"}
        reordered = {"profile": "strict", "schema": "config/2", "framework_version": "0.0.0"}
        same_again = {"schema": "config/2", "framework_version": "0.0.0", "profile": "strict"}
        texts = {}
        before = len(helpers._TEMPLATES)
        for label, cfg in (("minimal", minimal), ("other", other), ("same", same_again), ("reordered", reordered),
                           ("none", None)):
            with self.subTest(label):
                text = helpers.emit(cfg if cfg is not None else minimal_config())
                texts[label] = text
                fast = make_repo(self.fresh("f-" + label), cfg)
                slow = slow_build(self.fresh("s-" + label), text)
                self.assertEqual(facts(fast), facts(slow))
        # one template per emitted text: minimal, same_again and none share one; other and reordered add one each
        self.assertEqual(texts["minimal"], texts["same"])
        self.assertEqual(texts["minimal"], texts["none"])
        self.assertNotEqual(texts["minimal"], texts["reordered"])  # emit keeps insertion order: a different text
        self.assertEqual(len({t for t in texts.values()}), 3)
        keys = [k for k in helpers._TEMPLATES if k[0] in texts.values()]
        self.assertEqual(len({helpers._TEMPLATES[k] for k in keys}), len(keys))  # no two keys share a directory
        self.assertNotEqual(facts(make_repo(self.fresh("x1"), other))["head"],
                            facts(make_repo(self.fresh("x2"), minimal))["head"])

    def test_f3_existing_files_and_dot_git(self):  # F3
        for label, prep in (("files", lambda d: self.write(d, "a.txt", b"a\n")),
                            ("nested", lambda d: self.write(d, "sub/deeper/b.txt", b"b\n")),
                            ("config-path", lambda d: self.write(d, ".strict-delivery/other.txt", b"o\n")),
                            ("dot-git", lambda d: rawok(d, "init", "-q", "-b", "main")),
                            ("empty-subdir", lambda d: os.mkdir(os.path.join(d, "emptydir")))):
            with self.subTest(label):
                a, b = self.fresh("a-" + label), self.fresh("b-" + label)
                prep(a)
                prep(b)
                with self.no_copy():
                    make_repo(a)
                slow_build(b)
                self.assertEqual(facts(a), facts(b))

    def test_f4_environment_takes_the_slow_path(self):  # F4
        tdir = self.fresh("gittemplate")
        self.write(tdir, "marker.txt", b"from the template dir\n")
        self.write(self.tmp, "gcfg", b"[core]\n\tautocrlf = true\n")
        gcfg = os.path.join(self.tmp, "gcfg")
        slow_cases = (("GIT_TEMPLATE_DIR", tdir), ("GIT_CONFIG_GLOBAL", gcfg), ("GIT_CONFIG_COUNT", "0"),
                      ("GIT_CONFIG_NOSYSTEM", "0"), ("GIT_DEFAULT_HASH", "sha1"), ("GIT_EXEC_PATH", "/nonexistent"),
                      ("GIT_CONFIG_KEY_0", "a.b"), ("GIT_CONFIG_PARAMETERS", "'a.b=c'"))
        for name, value in slow_cases:
            with self.subTest(name):
                with mock.patch.dict(os.environ, {name: value}):
                    if name == "GIT_EXEC_PATH":
                        continue  # a bad exec path breaks git itself: only the decision is checked below
                    a = self.fresh("a-" + name)
                    with self.no_copy(), git_guard.unguarded():  # the refused name is the input of this row (L2.1a-RT)
                        make_repo(a)
                    b = self.fresh("b-" + name)
                    with git_guard.unguarded():
                        slow_build(b)
                    self.assertEqual(facts(a), facts(b))
                    self.assertEqual(os.path.exists(os.path.join(a, ".git", "marker.txt")), name == "GIT_TEMPLATE_DIR")
        with mock.patch.dict(os.environ, {"GIT_EXEC_PATH": "/nonexistent"}):
            self.assertFalse(helpers._fast_path_ok(self.fresh("execpath"), helpers._template_root()))
        with mock.patch.dict(os.environ):  # GIT_CONFIG_NOSYSTEM unset
            os.environ.pop("GIT_CONFIG_NOSYSTEM")
            with self.no_copy(), git_guard.unguarded():
                make_repo(self.fresh("nosys"))
        # any other GIT_* name leaves the sandbox: the slow path, no template, equal to a slow build in that environment
        for name, value in (("GIT_SOMETHING_ELSE", "1"), ("GIT_OPTIONAL_LOCKS", "1"), ("GIT_EDITOR", "ci2-editor")):
            with self.subTest(name), mock.patch.dict(os.environ, {name: value}):
                before = len(helpers._TEMPLATES)
                with self.no_copy():
                    a = make_repo(self.fresh("k-" + name))
                self.assertEqual(len(helpers._TEMPLATES), before)
                self.assertEqual(facts(a), facts(slow_build(self.fresh("ks-" + name))))
        with mock.patch.dict(os.environ):  # HOME other than the sandbox's: the slow path
            os.environ["HOME"] = self.tmp
            with self.no_copy():
                a = make_repo(self.fresh("home2"))
            self.assertEqual(facts(a), facts(slow_build(self.fresh("home2-slow"))))

    def test_f4_path_is_part_of_the_template_key(self):  # F4 (a test-set PATH)
        make_repo(self.fresh("p0"))
        keys = len(helpers._TEMPLATES)
        shim = self.fresh("shimbin")
        with mock.patch.dict(os.environ, {"PATH": shim + os.pathsep + os.environ["PATH"]}):
            a = make_repo(self.fresh("p1"))
        self.assertEqual(len(helpers._TEMPLATES), keys + 1)
        self.assertEqual(facts(a), facts(slow_build(self.fresh("p1-slow"))))


class IsolationTest(Base):
    def expected(self):
        return facts(slow_build(self.fresh("expected")))

    def test_f5_mutating_a_copy_leaves_the_template_and_others(self):  # F5
        first = make_repo(self.fresh("first"))
        tpl_dirs = [helpers._TEMPLATES[k] for k in helpers._TEMPLATES]
        before = [tree_state(t) for t in tpl_dirs]
        for p, _, files in os.walk(first):  # no hard links, no symlinks, no alternates
            for n in files:
                st = os.lstat(os.path.join(p, n))
                self.assertFalse(stat.S_ISLNK(st.st_mode), os.path.join(p, n))
                self.assertEqual(st.st_nlink, 1, os.path.join(p, n))
        self.assertFalse(os.path.exists(os.path.join(first, ".git", "objects", "info", "alternates")))
        git(first, "checkout", "-q", "-b", "side")
        self.write(first, "new.txt", b"n\n")
        git(first, "add", "-A")
        git(first, "commit", "-q", "-m", "more")
        git(first, "config", "x.y", "z")
        self.write(first, ".git/hooks/pre-commit", b"#!/bin/sh\nexit 1\n")
        git(first, "gc", "-q")
        git(first, "tag", "t1")
        second = make_repo(self.fresh("second"))
        self.assertEqual(facts(second), self.expected())
        self.assertEqual([tree_state(t) for t in tpl_dirs], before)
        self.assertEqual(git(second, "branch", "--list"), "* main")
        self.assertNotIn("x.y", git(second, "config", "--local", "--list"))
        self.assertEqual(git(second, "tag", "--list"), "")

    def test_f8_same_size_edit_right_after_is_seen(self):  # F8
        for i in range(3):
            root = make_repo(self.fresh("r%d" % i))
            path = os.path.join(root, ".strict-delivery", "config.yml")
            st = os.stat(path)
            with open(path, "rb") as fh:
                data = fh.read()
            edited = data.replace(b"strict", b"stric!")
            self.assertEqual(len(edited), len(data))
            with open(path, "wb") as fh:
                fh.write(edited)
            os.utime(path, ns=(st.st_atime_ns, st.st_mtime_ns))  # same size and the recorded mtime: the worst case
            self.assertEqual(git(root, "status", "--porcelain"), "M .strict-delivery/config.yml")  # helpers.git strips
            self.assertEqual(git(root, "diff", "--stat").count("config.yml"), 1)

    def test_f9_maintenance_on_both_paths(self):  # F9
        fast = make_repo(self.fresh("fast"))
        busy = self.fresh("busy")
        self.write(busy, "f.txt", b"x\n")
        slow = make_repo(busy)
        for root in (fast, slow):
            self.assertEqual(git(root, "config", "--get", "maintenance.auto"), "false")
            self.assertEqual(git(root, "config", "--get", "gc.auto"), "0")


class OrderFreeTest(Base):
    SCRIPT = ("import os, sys\n"
              "sys.path.insert(0, %r)\n"
              "from tests import helpers\n"
              "d = sys.argv[1]\n"
              "os.mkdir(d)\n"
              "helpers.make_repo(d)\n"
              "print(helpers._TEMPLATE_ROOT[0])\n"
              "print(helpers.git(d, 'rev-parse', 'HEAD'))\n")

    def run_script(self, name, wait=True):
        script = os.path.join(self.tmp, "script.py")
        if not os.path.exists(script):
            with open(script, "w", encoding="utf-8") as fh:
                fh.write(self.SCRIPT % REPO)
        env = dict(os.environ)
        return subprocess.Popen([sys.executable, script, os.path.join(self.tmp, name)], cwd=self.tmp, env=env,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE)

    def test_f6_f7_two_processes_each_own_template_removed_at_exit(self):  # F6, F7
        want = facts(slow_build(self.fresh("expected")))["head"]
        procs = [self.run_script("p1"), self.run_script("p2")]
        outs = []
        for p in procs:
            out, err = p.communicate(timeout=300)
            self.assertEqual((p.returncode, err), (0, b""), err)
            outs.append(out.decode().splitlines())
        self.assertEqual([o[1] for o in outs], [want, want])
        self.assertNotEqual(outs[0][0], outs[1][0])  # a private directory per process
        for o in outs:
            self.assertFalse(os.path.exists(o[0]), o[0])  # F7: gone at exit
            self.assertFalse(o[0].startswith(REPO + os.sep))

    def test_f6_second_call_alone_equals_first(self):  # F6: the lazy template: any call may be the first
        a = make_repo(self.fresh("a"))
        b = make_repo(self.fresh("b"))
        self.assertEqual(facts(a), facts(b))


def history_build(root):
    """A history with a symlink, an executable, a nested file and two commits; the facts are its commit ids."""
    make_repo(root)
    os.makedirs(os.path.join(root, "d", "e"))
    for rel, data in (("a.txt", b"alpha\n"), ("d/e/f.txt", b"f\n"), ("run", b"#!/bin/sh\n")):
        with open(os.path.join(root, rel), "wb") as fh:
            fh.write(data)
    os.chmod(os.path.join(root, "run"), 0o755)
    os.symlink("a.txt", os.path.join(root, "ln"))
    one = helpers.commit_all(root, "one")
    return {"one": one, "two": helpers.commit_all(root, "two")}


class HistoryTemplateTest(Base):
    """Row F11 (per-module fixtures), the helper behind it: ``helpers.cached_history``; rows F5, F6, F8, H1, H5 for it."""

    def counting(self):
        calls = []

        def build(root):
            calls.append(root)
            return history_build(root)
        return calls, build

    def regular_files(self, top):
        """Path relative to ``top`` -> (inode, link count) of every regular file."""
        out = {}
        for d, dirs, files in os.walk(top):
            for n in files:
                st = os.lstat(os.path.join(d, n))
                if stat.S_ISREG(st.st_mode):
                    out[os.path.relpath(os.path.join(d, n), top)] = (st.st_ino, st.st_nlink)
        return out

    def test_f11_copy_equals_a_direct_build(self):  # F11: same facts, same repository as the builder run on its own
        calls, build = self.counting()
        dest, got = helpers.cached_history("k-equal", self.fresh("copy"), build)
        direct = self.fresh("direct")
        want = history_build(direct)
        self.assertEqual(got, want)
        self.assertEqual(facts(dest), facts(direct))
        got_tree, want_tree = tree_state(dest), tree_state(direct)
        self.assertEqual(got_tree.pop(".git/index")[:2], want_tree.pop(".git/index")[:2])  # the index holds stat data
        self.assertEqual(got_tree, want_tree)
        self.assertEqual(rawok(dest, "ls-files", "-s"), rawok(direct, "ls-files", "-s"))
        self.assertEqual(os.readlink(os.path.join(dest, "ln")), "a.txt")
        self.assertEqual(stat.S_IMODE(os.stat(os.path.join(dest, "run")).st_mode), 0o755)
        self.assertEqual(rawok(dest, "rev-list", "--count", "HEAD"), "3")

    def test_f11_builds_once_per_key(self):  # F11: the second and later callers copy
        calls, build = self.counting()
        a = helpers.cached_history("k-once", self.fresh("a"), build)
        b = helpers.cached_history("k-once", self.fresh("b"), build)
        self.assertEqual(len(calls), 1)
        self.assertEqual((a[1], facts(a[0])), (b[1], facts(b[0])))
        helpers.cached_history("k-once-other", self.fresh("c"), build)
        self.assertEqual(len(calls), 2)
        with mock.patch.dict(os.environ, {"GIT_FIXTURE_PROBE": "1"}):  # another GIT_* name: outside the sandbox, in place
            helpers.cached_history("k-once", self.fresh("d"), build)
        self.assertEqual(len(calls), 3)
        with mock.patch.dict(os.environ, {"PATH": os.environ.get("PATH", "") + os.pathsep + self.tmp}):
            helpers.cached_history("k-once", self.fresh("e"), build)
        self.assertEqual(len(calls), 4)

    def test_f5_copies_share_nothing(self):  # F5: no hard links, alternates, symlinked object stores, shared inodes
        calls, build = self.counting()
        a, _ = helpers.cached_history("k-iso", self.fresh("a"), build)
        b, _ = helpers.cached_history("k-iso", self.fresh("b"), build)
        tree = {top: self.regular_files(top) for top in (calls[0], a, b)}
        for top in (a, b):
            self.assertTrue(tree[top])
            self.assertEqual({n for (_, n) in tree[top].values()}, {1}, top)  # no hard link to anything
            self.assertEqual(tree[top].keys(), tree[calls[0]].keys())
            self.assertFalse(os.path.lexists(os.path.join(top, ".git", "objects", "info", "alternates")))
            self.assertFalse(os.path.islink(os.path.join(top, ".git", "objects")))
            self.assertFalse(os.path.islink(os.path.join(top, ".git")))
        inodes = [{i for (i, _) in tree[top].values()} for top in (calls[0], a, b)]
        self.assertEqual(inodes[0] & inodes[1], set())
        self.assertEqual(inodes[0] & inodes[2], set())
        self.assertEqual(inodes[1] & inodes[2], set())

    def test_f5_mutating_a_copy_leaves_the_template_and_others(self):  # F5: commit, branch, config, hooks, gc
        calls, build = self.counting()
        a, _ = helpers.cached_history("k-mut", self.fresh("a"), build)
        b, _ = helpers.cached_history("k-mut", self.fresh("b"), build)
        built = calls[0]
        template_before, b_before = tree_state(built), tree_state(b)
        self.write(a, "new.txt", b"n\n")
        git(a, "add", "-A")
        git(a, "commit", "-q", "-m", "three")
        git(a, "branch", "side")
        git(a, "config", "k.v", "1")
        self.write(a, ".git/hooks/pre-commit", b"#!/bin/sh\nexit 0\n")
        rawok(a, "gc", "-q")
        self.assertEqual(tree_state(built), template_before)
        self.assertEqual(tree_state(b), b_before)
        c, _ = helpers.cached_history("k-mut", self.fresh("c"), build)
        self.assertEqual(facts(c), facts(b))
        self.assertEqual(len(calls), 1)

    def test_f11_facts_are_a_copy(self):  # a test that edits its facts cannot change the next caller's
        _, build = self.counting()
        _, one = helpers.cached_history("k-facts", self.fresh("a"), build)
        one["one"] = "changed"
        _, two = helpers.cached_history("k-facts", self.fresh("b"), build)
        self.assertNotEqual(two["one"], "changed")

    def test_f11_keeps_mtimes_and_a_same_size_edit_is_seen(self):  # F8 for a cached history
        calls, build = self.counting()
        a, _ = helpers.cached_history("k-mtime", self.fresh("a"), build)
        for rel in ("a.txt", "d/e/f.txt", ".git/index", ".git/HEAD"):
            self.assertEqual(os.stat(os.path.join(a, rel)).st_mtime_ns, os.stat(os.path.join(calls[0], rel)).st_mtime_ns, rel)
        path = os.path.join(a, "a.txt")
        stamp = os.stat(path).st_mtime_ns
        with open(path, "wb") as fh:
            fh.write(b"omega\n")  # same size as "alpha\n"
        os.utime(path, ns=(stamp, stamp))
        self.assertEqual(rawok(a, "status", "--porcelain"), "M a.txt")

    def test_h1_non_empty_or_symlinked_dest_builds_in_place(self):  # F3, H1: the fast path's own conditions
        calls, build = self.counting()
        busy = self.fresh("busy")
        self.write(busy, "pre.txt", b"p\n")
        with self.no_copy():
            helpers.cached_history("k-busy", busy, build)
        self.assertEqual(calls, [busy])
        real = self.fresh("real")
        link = os.path.join(self.tmp, "lnk")
        os.symlink(real, link)
        with self.no_copy():
            helpers.cached_history("k-link", link, build)
        self.assertEqual(calls, [busy, link])
        self.assertEqual(rawok(real, "rev-list", "--count", "HEAD"), "3")

    def test_h2_regular_file_and_missing_dest(self):  # H2: the build runs in place and fails as make_repo does
        calls, build = self.counting()
        plain = os.path.join(self.tmp, "plain")
        with open(plain, "w", encoding="utf-8") as fh:
            fh.write("x")
        for label, path in (("file", plain), ("missing", os.path.join(self.tmp, "nope"))):
            with self.subTest(label):
                rc, _, err = raw(path, "init", "-q", "-b", "main")
                self.assertNotEqual(rc, 0)
                with self.no_copy(), self.assertRaises(AssertionError) as cm:
                    helpers.cached_history("k-h2", path, build)
                self.assertEqual(str(cm.exception), "git init -q -b main failed: %s" % err)
        self.assertEqual(calls, [plain, os.path.join(self.tmp, "nope")])

    def test_h3_fifo_dest_is_never_opened(self):  # H3
        calls, build = self.counting()
        fifo = os.path.join(self.tmp, "fifo")
        os.mkfifo(fifo)
        rc, _, err = raw(fifo, "init", "-q", "-b", "main")
        self.assertNotEqual(rc, 0)
        kind, val = helpers.watched(lambda: helpers.cached_history("k-h3", fifo, build), 20)
        self.assertEqual(kind, "err")
        self.assertIsInstance(val, AssertionError)
        self.assertEqual(str(val), "git init -q -b main failed: %s" % err)
        self.assertEqual(calls, [fifo])
        self.assertTrue(stat.S_ISFIFO(os.lstat(fifo).st_mode))

    def test_h4_a_parent_of_dest_is_a_symlink(self):  # H4: the copy equals a direct build
        calls, build = self.counting()
        real = self.fresh("real")
        os.mkdir(os.path.join(real, "sub"))
        link = os.path.join(self.tmp, "parentlink")
        os.symlink(real, link)
        dest, got = helpers.cached_history("k-h4", os.path.join(link, "sub"), build)
        direct = self.fresh("direct")
        want = history_build(direct)
        self.assertEqual(got, want)
        self.assertEqual(facts(os.path.join(real, "sub")), facts(direct))
        self.assertFalse(os.path.islink(os.path.join(real, "sub")))

    def test_h6_unusual_names_in_an_existing_dest(self):  # H6 (F3): built in place, equal to a direct build
        calls, build = self.counting()
        names = ["sp ace.txt", "new\nline.txt", "éè.txt", "‮.txt", "-dash", "tab\t.txt"]
        a, b = self.fresh("a"), self.fresh("b")
        for d in (a, b):
            for n in names:
                with open(os.path.join(d, n), "wb") as fh:
                    fh.write(b"x\n")
        with self.no_copy():
            _, got = helpers.cached_history("k-h6", a, build)
        self.assertEqual((calls, got), ([a], history_build(b)))
        self.assertEqual(facts(a), facts(b))

    def test_h6_non_utf8_name_in_an_existing_dest(self):  # H6 (skipped where the file system refuses the name)
        calls, build = self.counting()
        a, b = self.fresh("a"), self.fresh("b")
        try:
            for d in (a, b):
                with open(os.path.join(os.fsencode(d), b"\xff\xfe.txt"), "wb") as fh:
                    fh.write(b"x\n")
        except OSError as e:
            self.skipTest("the file system refuses a non-UTF-8 name: %s" % e)
        with self.no_copy():
            helpers.cached_history("k-h6u", a, build)
        history_build(b)
        self.assertEqual(rawok(a, "rev-parse", "HEAD^{tree}"), rawok(b, "rev-parse", "HEAD^{tree}"))
        self.assertEqual(calls, [a])

    def test_k1_numeric_text_4300_and_4301_digits(self):  # K1: the text is never turned into an int
        for digits in (4300, 4301):
            for limit in helpers.INT_LIMITS:
                with self.subTest(digits=digits, limit=limit), helpers.int_limit(limit):
                    cfg = dict(minimal_config(), big="7" * digits)
                    dest, got = helpers.cached_history(("k-k1", digits, limit), self.fresh("f%d-%s" % (digits, limit)),
                                                       lambda root, cfg=cfg: (make_repo(root, cfg), {"n": 1})[1])
                    slow = slow_build(self.fresh("s%d-%s" % (digits, limit)), helpers.emit(cfg))
                    self.assertEqual(got, {"n": 1})
                    self.assertEqual(facts(dest), facts(slow))
                    self.assertIn(("7" * digits).encode(), facts(dest)["bytes"][".strict-delivery/config.yml"])

    def test_k2_unicode_code_point_whose_category_differs(self):  # K2: U+1FAE0 is unassigned in 3.9's Unicode, a symbol in 3.13's
        for ch in ("\U0001fae0", "é", " ", "ퟻ"):
            with self.subTest(code=hex(ord(ch))):
                cfg = dict(minimal_config(), note="a" + ch + "b")
                dest, _ = helpers.cached_history(("k-k2", ord(ch)), self.fresh("f%x" % ord(ch)),
                                                 lambda root, cfg=cfg: (make_repo(root, cfg), {})[1])
                self.assertEqual(facts(dest), facts(slow_build(self.fresh("s%x" % ord(ch)), helpers.emit(cfg))))

    def test_h5_history_and_template_directories_are_never_a_target(self):  # H5
        box = self.sandbox()  # the roots and their parent are private to this test (F-20261125-hqt5)
        calls, build = self.counting()
        helpers.cached_history("k-h5", self.fresh("warm"), build)
        for root in (helpers._TEMPLATE_ROOT[0], helpers._HISTORY_ROOT[0]):
            self.assertEqual(os.path.dirname(root), box)
            before = tree_state(box)
            for label, path in (("root", root), ("inside", os.path.join(root, "x")), ("parent", os.path.dirname(root)),
                                ("a built history", calls[0])):
                with self.subTest(root=root, label=label), self.assertRaises(ValueError) as cm:
                    helpers.cached_history("k-h5", self.inside(path), build)
                self.assertIn("overlaps the fixture template directory", str(cm.exception))
            self.assertEqual(tree_state(box), before)  # nothing written anywhere in the sandbox
        self.assertEqual(len(calls), 1)

    def test_h7_history_root_is_private_and_outside_the_checkout(self):  # H7
        helpers.cached_history("k-h7", self.fresh("warm"), self.counting()[1])
        root = helpers._HISTORY_ROOT[0]
        self.assertEqual(os.path.dirname(root), os.path.realpath(tempfile.gettempdir()))
        self.assertTrue(os.path.basename(root).startswith("sd-fixture-history-"))
        self.assertEqual(stat.S_IMODE(os.stat(root).st_mode), 0o700)
        for under in (REPO, self.tmp):
            self.assertFalse(root.startswith(under + os.sep), under)
        self.assertNotEqual(root, helpers._TEMPLATE_ROOT[0])

    def test_f6_f7_order_free_and_removed_at_exit(self):  # F6, F7: any call may be first, in any process
        script = os.path.join(self.tmp, "hscript.py")
        with open(script, "w", encoding="utf-8") as fh:
            fh.write("import os, sys\nsys.path.insert(0, %r)\nfrom tests import helpers\n"
                     "tc = helpers.GitIsolatedTestCase()\ntc.setUp()\n"  # Q-RS10-1: the fast path only in a sandbox
                     "n = []\n"
                     "def build(root):\n    n.append(1)\n    helpers.make_repo(root)\n    return {'x': 1}\n"
                     "for name in sys.argv[1:]:\n    os.mkdir(name)\n    helpers.cached_history('k', name, build)\n"
                     "print(len(n))\nprint(helpers._HISTORY_ROOT[0])\nprint(helpers._TEMPLATE_ROOT[0])\n"
                     "tc.doCleanups()\n" % REPO)
        procs = [subprocess.Popen([sys.executable, script] + [os.path.join(self.tmp, "p%d%s" % (i, k)) for k in "ab"],
                                  cwd=self.tmp, stdout=subprocess.PIPE, stderr=subprocess.PIPE) for i in (1, 2)]
        roots = []
        for p in procs:
            out, err = p.communicate(timeout=300)
            self.assertEqual((p.returncode, err), (0, b""), err)
            lines = out.decode().splitlines()
            self.assertEqual(lines[0], "1")  # built once for two copies
            roots.append(lines[1])
            for r in lines[1:]:
                self.assertFalse(os.path.exists(r), r)
                self.assertFalse(r.startswith(REPO + os.sep))
        self.assertNotEqual(roots[0], roots[1])
        for i in (1, 2):
            self.assertEqual(facts(os.path.join(self.tmp, "p%da" % i)), facts(os.path.join(self.tmp, "p%db" % i)))

    def test_k3_no_exception_group_in_cached_history(self):  # K3 (PC1): the new helper names none
        with open(os.path.join(REPO, "tests", "helpers.py"), encoding="utf-8") as fh:
            self.assertNotIn("Exception" + "Group", fh.read())


class InterfaceTest(unittest.TestCase):
    SIGS = {
        "git": "(root: str, *args: str, env: Optional[dict] = None, check: bool = True) -> str",
        "make_repo": "(tmp: str, config: Optional[dict] = None) -> str",
        "commit_all": "(root: str, msg: str) -> str",
        "write_record": "(root: str, rel: str, row: dict) -> str",
        "minimal_config": "() -> dict",
        "GitIsolatedTestCase": "(methodName='runTest')",
        "root_forms": "(tmp: str, top: str) -> list",
        "check_root_forms": "(tc: unittest.case.TestCase, forms: list, calls: dict) -> None",
        "watched": "(fn, secs=10)",
        "within": "(fn, secs=10)",
        "int_limit": "(value)",
        "fixture_gitconfig": "(home: str) -> str",
    }

    def test_f10_public_names_and_signatures(self):  # F10
        for name, want in self.SIGS.items():
            with self.subTest(name):
                self.assertEqual(str(inspect.signature(getattr(helpers, name))), want)
        self.assertEqual(helpers.TOP, "git rev-parse --show-toplevel: root must be the repository top level")
        self.assertEqual(helpers.E128, "git rev-parse --show-toplevel failed (exit 128)")
        self.assertEqual(helpers.CLEARED_ENV, (
            "GIT_DIR", "GIT_WORK_TREE", "GIT_COMMON_DIR", "GIT_OBJECT_DIRECTORY", "GIT_ALTERNATE_OBJECT_DIRECTORIES",
            "GIT_NAMESPACE", "GIT_CEILING_DIRECTORIES", "GIT_INDEX_FILE", "CLAUDE_PROJECT_DIR"))
        self.assertEqual(helpers._IDENTITY, {
            "GIT_AUTHOR_NAME": "Fixture Author", "GIT_AUTHOR_EMAIL": "author@example.invalid",
            "GIT_AUTHOR_DATE": "2026-01-01T00:00:00+0000", "GIT_COMMITTER_NAME": "Fixture Committer",
            "GIT_COMMITTER_EMAIL": "committer@example.invalid", "GIT_COMMITTER_DATE": "2026-01-01T00:00:00+0000"})
        self.assertEqual(helpers.INT_LIMITS, (None, 640, 0) if hasattr(sys, "set_int_max_str_digits") else (None,))
        self.assertEqual(helpers.GITCONFIG_TEXT, "[maintenance]\n\tauto = false\n[gc]\n\tauto = 0\n")
        self.assertEqual(helpers.FixtureGitConfigRefused.__mro__[1:], (Exception, BaseException, object))

    def test_k3_no_exception_group_in_the_changed_files(self):  # K3
        word = "Exception" + "Group"
        for rel in ("tests/helpers.py", "tests/test_helpers_fixture.py"):
            with open(os.path.join(REPO, rel), encoding="utf-8") as fh:
                self.assertNotIn(word, fh.read(), rel)


class InputDomainTest(Base):
    def test_k1_numeric_text_4300_and_4301_digits(self):  # K1
        for digits in (4300, 4301):
            for limit in helpers.INT_LIMITS:
                with self.subTest(digits=digits, limit=limit), helpers.int_limit(limit):
                    cfg = dict(minimal_config(), big="7" * digits)
                    text = helpers.emit(cfg)
                    fast = make_repo(self.fresh("f%d-%s" % (digits, limit)), cfg)
                    slow = slow_build(self.fresh("s%d-%s" % (digits, limit)), text)
                    self.assertEqual(facts(fast), facts(slow))
                    self.assertIn(("7" * digits).encode(), facts(fast)["bytes"][".strict-delivery/config.yml"])

    def test_k2_unicode_code_point_whose_category_differs(self):  # K2
        # U+1FAE0 (melting face): unassigned (Cn) in the Unicode of Python 3.9, a symbol (So) in 3.13's
        for ch in ("\U0001fae0", "é", " ", "ퟻ"):
            with self.subTest(code=hex(ord(ch))):
                cfg = dict(minimal_config(), note="a" + ch + "b")
                fast = make_repo(self.fresh("f%x" % ord(ch)), cfg)
                slow = slow_build(self.fresh("s%x" % ord(ch)), helpers.emit(cfg))
                self.assertEqual(facts(fast), facts(slow))

    def test_h1_tmp_is_a_symlink(self):  # H1
        target = self.fresh("target")
        link = os.path.join(self.tmp, "link")
        os.symlink(target, link)
        with self.no_copy():
            self.assertEqual(make_repo(link), link)
        self.assertEqual(facts(target), facts(slow_build(self.fresh("slow"))))

    def test_h2_regular_file_and_missing(self):  # H2
        plain = os.path.join(self.tmp, "plain")
        with open(plain, "w", encoding="utf-8") as fh:
            fh.write("x")
        for label, path in (("file", plain), ("missing", os.path.join(self.tmp, "nope"))):
            with self.subTest(label):
                rc, _, err = raw(path, "init", "-q", "-b", "main")
                self.assertNotEqual(rc, 0)
                with self.assertRaises(AssertionError) as cm:
                    make_repo(path)
                self.assertEqual(str(cm.exception), "git init -q -b main failed: %s" % err)
                self.assertTrue(err)

    def test_h3_fifo_is_never_opened(self):  # H3
        fifo = os.path.join(self.tmp, "fifo")
        os.mkfifo(fifo)
        rc, _, err = raw(fifo, "init", "-q", "-b", "main")
        self.assertNotEqual(rc, 0)
        kind, val = helpers.watched(lambda: make_repo(fifo), 20)
        self.assertEqual(kind, "err")
        self.assertIsInstance(val, AssertionError)
        self.assertEqual(str(val), "git init -q -b main failed: %s" % err)
        self.assertTrue(stat.S_ISFIFO(os.lstat(fifo).st_mode))

    def test_h4_a_parent_is_a_symlink(self):  # H4
        real = self.fresh("real")
        os.mkdir(os.path.join(real, "sub"))
        link = os.path.join(self.tmp, "parentlink")
        os.symlink(real, link)
        make_repo(os.path.join(link, "sub"))
        self.assertEqual(facts(os.path.join(real, "sub")), facts(slow_build(self.fresh("slow"))))

    def test_h5_template_directory_is_never_a_target(self):  # H5
        box = self.sandbox()  # the root and its parent are private to this test (F-20261125-hqt5)
        make_repo(self.fresh("warm"))
        root = helpers._TEMPLATE_ROOT[0]
        self.assertEqual(os.path.dirname(root), box)
        tpl = next(iter(helpers._TEMPLATES.values()))
        before = tree_state(box)
        inner = os.path.join(tpl, "subdir")
        for label, path in (("root itself", root), ("template", tpl), (".git of the template", os.path.join(tpl, ".git")),
                            ("missing under it", inner), ("parent of the root", os.path.dirname(root))):
            with self.subTest(label), self.assertRaises(ValueError) as cm:
                make_repo(self.inside(path))
            self.assertIn("overlaps the fixture template directory", str(cm.exception))
        self.assertEqual(tree_state(box), before)  # nothing written anywhere in the sandbox
        self.assertFalse(os.path.exists(inner))

    def test_h6_unusual_names_in_an_existing_directory(self):  # H6
        names = ["sp ace.txt", "new\nline.txt", "éè.txt", "‮.txt", "-dash", "tab\t.txt"]
        a, b = self.fresh("a"), self.fresh("b")
        for d in (a, b):
            for n in names:
                with open(os.path.join(d, n), "wb") as fh:
                    fh.write(b"x\n")
        with self.no_copy():
            make_repo(a)
        slow_build(b)
        self.assertEqual(facts(a), facts(b))

    def test_h6_non_utf8_name(self):  # H6 (skipped where the file system refuses the name)
        a, b = self.fresh("a"), self.fresh("b")
        try:
            for d in (a, b):
                with open(os.path.join(os.fsencode(d), b"\xff\xfe.txt"), "wb") as fh:
                    fh.write(b"x\n")
        except OSError as e:
            self.skipTest("the file system refuses a non-UTF-8 name: %s" % e)
        with self.no_copy():
            make_repo(a)
        slow_build(b)
        self.assertEqual(rawok(a, "rev-parse", "HEAD^{tree}"), rawok(b, "rev-parse", "HEAD^{tree}"))

    def test_h8_another_file_system_takes_the_slow_path(self):  # F1 (init's core.* lines depend on the file system)
        make_repo(self.fresh("warm"))
        root = helpers._TEMPLATE_ROOT[0]
        real_stat = os.stat

        def stat(path, *a, **kw):
            st = real_stat(path, *a, **kw)
            if isinstance(path, str) and os.path.realpath(path) == root:
                fields = list(st)
                fields[2] = st.st_dev + 1
                return os.stat_result(fields)
            return st
        with mock.patch.object(helpers.os, "stat", side_effect=stat), self.no_copy():
            a = make_repo(self.fresh("other-fs"))
        self.assertEqual(facts(a), facts(slow_build(self.fresh("slow"))))

    def test_h7_template_lives_in_a_private_temp_directory(self):  # H7
        make_repo(self.fresh("warm"))
        root = helpers._TEMPLATE_ROOT[0]
        self.assertEqual(os.path.dirname(root), os.path.realpath(tempfile.gettempdir()))
        self.assertTrue(os.path.basename(root).startswith("sd-fixture-template-"))
        self.assertEqual(stat.S_IMODE(os.stat(root).st_mode), 0o700)
        for under in (REPO, self.tmp):
            self.assertFalse(root.startswith(under + os.sep), under)
        for tpl in helpers._TEMPLATES.values():
            self.assertTrue(tpl.startswith(root + os.sep))


def entry_state(path):
    """``(kind, mode, body)`` of the entry at ``path`` without following a final symbolic link and without opening a
    FIFO: the bytes of a regular file, the target of a link, the ``tree_state`` of a directory; ``None`` when absent."""
    try:
        st = os.lstat(path)
    except FileNotFoundError:
        return None
    if stat.S_ISREG(st.st_mode):
        with open(path, "rb") as fh:
            body = fh.read()
    elif stat.S_ISLNK(st.st_mode):
        body = os.readlink(path)
    elif stat.S_ISDIR(st.st_mode):
        body = tree_state(path)
    else:
        body = None
    return stat.S_IFMT(st.st_mode), stat.S_IMODE(st.st_mode), body


class FailedBuildTest(Base):
    """F-20261128-n9fa, rows F1, F7 and H8: a template build that raises leaves its half-built directory under a name no
    later build uses; the exception reaches the caller unchanged, no key is stored for it, and every later ``make_repo``
    (the same key or another) equals a slow build made here with raw git. The failing builds: a ``git`` on PATH that
    fails at ``add`` (a shim, so the key differs from the clean one) and a ``write_record`` that raises (the same key)."""
    OTHER = {"schema": "config/2", "framework_version": "1.2.3", "profile": "light"}

    def shim(self):
        """A directory holding a ``git`` that runs the real one but fails at ``add`` with ``ci2 shim`` on stderr."""
        d = self.fresh("shimbin")
        real = helpers.shutil.which("git")
        self.write(d, "git", ("#!/bin/sh\ncase \" $* \" in *\" add \"*) echo 'ci2 shim' >&2; exit 3;; esac\n"
                              "exec %s \"$@\"\n" % real).encode())
        os.chmod(os.path.join(d, "git"), 0o755)
        return d

    def expected(self, name, cfg=None):
        return facts(slow_build(self.fresh(name), helpers.emit(cfg if cfg is not None else minimal_config())))

    def test_f1_a_failed_build_under_another_key_leaves_the_next_builds_alone(self):  # F1
        self.sandbox()
        shim = self.shim()
        with mock.patch.dict(os.environ, {"PATH": shim + os.pathsep + os.environ["PATH"]}):
            with self.assertRaises(AssertionError) as cm:
                make_repo(self.fresh("failed"))
        self.assertEqual(str(cm.exception), "git add -A failed: ci2 shim\n")  # the build's own exception, unchanged
        self.assertEqual(helpers._TEMPLATES, {})  # no key for a failed build
        root = helpers._TEMPLATE_ROOT[0]
        (half,) = os.listdir(root)
        left = entry_state(os.path.join(root, half))
        self.assertTrue(os.path.isdir(os.path.join(root, half, ".git")))  # really half-built
        for label, cfg in (("same text", None), ("other text", self.OTHER), ("same text again", None)):
            with self.subTest(label):
                self.assertEqual(facts(make_repo(self.fresh("a " + label), cfg)), self.expected("s " + label, cfg))
        self.assertEqual(len(helpers._TEMPLATES), 2)
        self.assertNotIn(os.path.join(root, half), helpers._TEMPLATES.values())  # never copied from
        self.assertEqual(entry_state(os.path.join(root, half)), left)  # never written into

    def test_f1_a_failed_build_under_the_same_key_leaves_the_next_builds_alone(self):  # F1
        self.sandbox()
        boom = OSError("ci2 planted failure")
        with mock.patch.object(helpers, "write_record", side_effect=boom):
            with self.assertRaises(OSError) as cm:
                make_repo(self.fresh("failed"))
        self.assertIs(cm.exception, boom)  # propagated unchanged
        self.assertEqual(helpers._TEMPLATES, {})
        root = helpers._TEMPLATE_ROOT[0]
        (half,) = os.listdir(root)
        left = entry_state(os.path.join(root, half))
        for label, cfg in (("same key", None), ("other key", self.OTHER)):
            with self.subTest(label):
                self.assertEqual(facts(make_repo(self.fresh("a " + label), cfg)), self.expected("s " + label, cfg))
        self.assertEqual(sorted(os.path.dirname(t) for t in helpers._TEMPLATES.values()), [root, root])
        self.assertNotIn(os.path.join(root, half), helpers._TEMPLATES.values())
        self.assertEqual(entry_state(os.path.join(root, half)), left)

    def test_f1_a_failed_history_build_leaves_the_next_alone(self):  # F1, the class's cached_history member
        self.sandbox()
        calls = []

        def failing(root):
            calls.append(root)
            raise KeyError("ci2 planted history failure")
        with self.assertRaises(KeyError):
            helpers.cached_history("k-failed", self.fresh("failed"), failing)
        self.assertEqual(helpers._HISTORIES, {})
        fast, got = helpers.cached_history("k-failed", self.fresh("again"), history_build)
        direct = self.fresh("direct")
        self.assertEqual(got, history_build(direct))
        self.assertEqual(facts(fast), facts(direct))
        self.assertNotIn(calls[0], [h[0] for h in helpers._HISTORIES.values()])

    STATES = ("absent", "regular file", "directory", "symlink to inside", "symlink to outside", "fifo", "non-UTF-8 name")
    MOMENTS = ("at the check", "between check and use")
    SEED_COUNT = 28  # every (state, moment) pair twice, with a drawn config text

    def plant(self, root, state):
        """Put ``state`` at ``root``/t0 (the first name the old scheme used); returns the paths whose state must not
        change, or None when the file system refuses the entry (non-UTF-8 name)."""
        old = os.path.join(root, "t0")
        outside = tempfile.mkdtemp(prefix="outside-", dir=self.tmp)
        self.write(outside, "marker", b"outside\n")
        if state == "regular file":
            self.write(root, "t0", b"planted\n")
        elif state == "directory":
            self.write(old, "marker", b"planted\n")
        elif state == "symlink to inside":
            self.write(os.path.join(root, "inside-target"), "marker", b"inside\n")
            os.symlink(os.path.join(root, "inside-target"), old)
        elif state == "symlink to outside":
            os.symlink(outside, old)
        elif state == "fifo":
            os.mkfifo(old)
        elif state == "non-UTF-8 name":
            try:
                for raw_name in (b"t0\xff", b"t\xff"):
                    os.mkdir(os.path.join(os.fsencode(root), raw_name))
                    with open(os.path.join(os.fsencode(root), raw_name, b"marker"), "wb") as fh:
                        fh.write(b"planted\n")
            except OSError:
                return None
            return [os.path.join(os.fsencode(root), b"t0\xff"), os.path.join(os.fsencode(root), b"t\xff"), outside]
        return [old, os.path.join(root, "inside-target"), outside]

    def test_h8_an_entry_at_the_old_name_is_never_written_into_or_copied_from(self):  # H8, generated
        pairs = [(s, m) for s in self.STATES for m in self.MOMENTS]
        refused = []
        for seed in range(self.SEED_COUNT):
            rng = random.Random(seed)
            state, moment = pairs[seed % len(pairs)]
            cfg = rng.choice((None, self.OTHER, dict(minimal_config(), note="é " + "\U0001fae0")))
            where = "seed %d, state %r, moment %r, config %r" % (seed, state, moment, cfg)
            with self.subTest(seed=seed, state=state, moment=moment):
                self.sandbox()
                root = helpers._template_root()
                planted = {}

                def plant_now():
                    paths = self.plant(root, state)
                    planted["paths"] = paths
                    planted["before"] = None if paths is None else {p: entry_state(p) for p in paths}
                if moment == "at the check":
                    plant_now()
                    patch = contextlib.nullcontext()
                else:
                    real_write = helpers.write_record

                    def planting(*args, **kw):  # the template directory exists now: t0 appears before the build writes
                        if not planted:
                            plant_now()
                        return real_write(*args, **kw)
                    patch = mock.patch.object(helpers, "write_record", side_effect=planting)
                if planted and planted["paths"] is None:
                    refused.append(where)
                    continue
                names_before = set(os.listdir(os.fsencode(root)))
                a = self.fresh("a%d" % seed)
                with patch:
                    kind, val = helpers.watched(lambda: make_repo(a, cfg), 60)
                if planted and planted["paths"] is None:
                    refused.append(where)
                    continue
                self.assertEqual(kind, "ok", "%s: %r" % (where, val))
                self.assertIn("paths", planted, where)  # the entry was planted
                self.assertEqual(facts(a), self.expected("s%d" % seed, cfg), where)  # never copied from
                self.assertEqual({p: entry_state(p) for p in planted["paths"]}, planted["before"], where)  # never written into
                (tpl,) = helpers._TEMPLATES.values()
                self.assertEqual(os.path.dirname(tpl), root, where)
                self.assertNotIn(os.fsencode(os.path.basename(tpl)), names_before, where)  # a fresh name
                self.assertNotEqual(os.path.basename(tpl), "t0", where)
                self.assertFalse(os.path.exists(os.path.join(a, "marker")), where)
        self.assertEqual([r for r in refused if "non-UTF-8" not in r], [])  # only the file system may refuse, that name only
        self.assertLess(len(refused), self.SEED_COUNT)

    F7_SCRIPT = ("import os, sys\n"
                 "sys.path.insert(0, %r)\n"
                 "from tests import helpers\n"
                 "tc = helpers.GitIsolatedTestCase()\n"  # Q-RS10-1: the fast path is taken only inside a sandbox
                 "tc.setUp()\n"
                 "shim, top = sys.argv[1], sys.argv[2]\n"
                 "plain = os.environ['PATH']\n"
                 "os.environ['PATH'] = shim + os.pathsep + plain\n"
                 "os.mkdir(os.path.join(top, 'failed'))\n"
                 "try:\n"
                 "    helpers.make_repo(os.path.join(top, 'failed'))\n"
                 "except AssertionError as e:\n"
                 "    print('failed', str(e).splitlines()[0])\n"
                 "os.environ['PATH'] = plain\n"
                 "print(helpers._TEMPLATE_ROOT[0])\n"
                 "print(len(os.listdir(helpers._TEMPLATE_ROOT[0])))\n"
                 "os.mkdir(os.path.join(top, 'clean'))\n"
                 "helpers.make_repo(os.path.join(top, 'clean'))\n"
                 "print(helpers.git(os.path.join(top, 'clean'), 'rev-parse', 'HEAD'))\n"
                 "print(len(os.listdir(helpers._TEMPLATE_ROOT[0])))\n"
                 "tc.doCleanups()\n")

    def test_f7_the_root_with_a_half_built_template_is_removed_at_exit(self):  # F7 (and F1 in a fresh process)
        want = self.expected("expected")["head"]
        script = os.path.join(self.tmp, "f7.py")
        with open(script, "w", encoding="utf-8") as fh:
            fh.write(self.F7_SCRIPT % REPO)
        tmpdir = tempfile.mkdtemp(prefix="f7-tmpdir-", dir=self.tmp)  # the subprocess's template root lies in this test
        top = tempfile.mkdtemp(prefix="f7-top-", dir=self.tmp)
        p = subprocess.run([sys.executable, script, self.shim(), top], cwd=self.tmp, env=dict(os.environ, TMPDIR=tmpdir),
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=300)
        self.assertEqual((p.returncode, p.stderr), (0, b""), p.stderr)
        lines = p.stdout.decode().splitlines()
        self.assertEqual(lines[0], "failed git add -A failed: ci2 shim")
        root = lines[1]
        self.assertEqual(os.path.dirname(root), os.path.realpath(tmpdir))
        self.assertEqual(lines[2:], ["1", want, "2"])  # the half-built directory, then the clean template beside it
        self.assertFalse(os.path.exists(root), root)  # F7: gone at exit, the half-built directory with it
        self.assertEqual(os.listdir(tmpdir), [])


GUARD_ARGS = {"make_repo": ("tmp", 0), "_make_repo_slow": ("tmp", 0), "cached_history": ("dest", 1)}  # name -> (keyword, position) of the path
OWN_FILE = "test_helpers_fixture.py"
DYNAMIC = ("getattr", "globals", "vars", "__dict__", "__getattribute__", "attrgetter")  # ways to reach a name given as a string


def _callee(node):
    return getattr(node, "attr", getattr(node, "id", ""))


def _dotted(node):
    """``a.b.c`` for a chain of attributes ending in a name, else ``None``."""
    parts = []
    while isinstance(node, ast.Attribute):
        parts.append(node.attr)
        node = node.value
    return ".".join([node.id] + parts[::-1]) if isinstance(node, ast.Name) else None


def guard_units(tree):
    """``[(qualified name, scope node)]``: every function and method (at any class depth; a nested function or lambda
    belongs to the function that holds it), the module level, and the statements of every class body."""
    units = []

    def collect(node, prefix):
        for ch in ast.iter_child_nodes(node):
            if isinstance(ch, ast.ClassDef):
                collect(ch, prefix + ch.name + ".")
            elif isinstance(ch, (ast.FunctionDef, ast.AsyncFunctionDef)):
                units.append((prefix + ch.name, ch))
    collect(tree, "")
    defs = (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)
    units.append(("<module level>", ast.Module(body=[n for n in tree.body if not isinstance(n, defs)], type_ignores=[])))
    for cl in [n for n in ast.walk(tree) if isinstance(n, ast.ClassDef)]:
        units.append((cl.name + ".<class body>", ast.Module(body=[n for n in cl.body if not isinstance(n, defs)], type_ignores=[])))
    return units


def _raises_area(node):
    """The ids of every node inside an ``assertRaises`` / ``assertRaisesRegex`` block or inside the arguments of such a call."""
    area = set()
    for sub in ast.walk(node):
        if isinstance(sub, ast.With) and any(isinstance(i.context_expr, ast.Call) and _callee(i.context_expr.func).startswith("assertRaises")
                                             for i in sub.items):
            for stmt in sub.body:
                area.update(id(n) for n in ast.walk(stmt))
        elif isinstance(sub, ast.Call) and _callee(sub.func).startswith("assertRaises"):
            for a in list(sub.args) + [k.value for k in sub.keywords]:
                area.update(id(n) for n in ast.walk(a))
    return area


def unsandboxed_guard_tests(tests_dir):
    """Row S1 / H5 safety (F-20261125-hqt5, F-20261126-djav; stream-common :65), the class: ``{"file::Qualified.name"}`` of
    every refusal-guard test in a ``test_*.py`` file of ``tests_dir`` (row D1) that hands ``make_repo``, ``cached_history``
    or ``_make_repo_slow`` a path that is not positively the test's own (row D2, a closed grammar: everything not listed
    is reported, whatever it spells). Members: in ``test_helpers_fixture.py`` every function (method, helper, nested
    function, lambda), the module level and every class body that names a guarded function; in any other module only a
    guarded call inside an ``assertRaises`` / ``assertRaisesRegex`` block or passed to one (a plain caller that expects no
    refusal is outside the class). Accepted path forms: ``self.inside(..)`` (checks at run time that the real path lies
    inside the test's own directory); in ``test_helpers_fixture.py`` also ``self.tmp``, ``self.work``, ``self.fresh(..)``
    (it calls ``self.inside``) and ``self.sandbox()`` (a box below ``self.tmp``), ``Str(<accepted>)`` and ``None`` and
    an ``int`` (type-refusal tests); everywhere ``tempfile.mkdtemp(..)`` and ``tempfile.TemporaryDirectory(..)`` (a new
    directory), ``os.path.join(<accepted>, <relative literal without a ``..`` component>...)``, ``os.path.realpath``,
    ``os.path.abspath`` and ``os.fsencode`` of an accepted path, the result of ``make_repo`` of an accepted path, a
    conditional of two accepted paths, and a name whose every binding (assignment, tuple assignment, loop over literal
    tuples, ``with .. as``, the directory a ``cached_history`` build callback gets) is accepted. A guarded name used other
    than as a called name (an alias, a string beside ``getattr``/``globals``/``vars``/``__dict__``), a guarded function
    passed by value to anything but ``assertRaises``/``assertRaisesRegex`` (or ``self.refused(fn, text, *args)`` in the own
    file), starred arguments, and a rebinding of ``self.tmp`` or ``self.work`` are reported. It reports more than the
    name-list scan it replaces: that one accepted a ``self.sandbox()`` test with any path."""
    found = set()
    for name in sorted(os.listdir(tests_dir)):
        if not (name.startswith("test_") and name.endswith(".py")):
            continue
        with open(os.path.join(tests_dir, name), encoding="utf-8") as fh:
            text = fh.read()
        tree = ast.parse(text)
        own = name == OWN_FILE
        builders = set()  # names passed as the build callback of cached_history anywhere in the file
        for sub in ast.walk(tree):
            if isinstance(sub, ast.Call) and _callee(sub.func) == "cached_history":
                for b in list(sub.args[2:3]) + [k.value for k in sub.keywords if k.arg == "build"]:
                    if isinstance(b, ast.Name):
                        builders.add(b.id)
        for qual, node in guard_units(tree):
            if _guard_problems(node, text, own, qual in builders):
                found.add(name + "::" + qual)
    return found


def _guard_problems(node, text, own, is_builder):
    """The reasons (source texts) why ``node`` hands a guarded function a path that is not positively the test's own."""
    named = any(isinstance(s, (ast.Name, ast.Attribute)) and _callee(s) in GUARD_ARGS or isinstance(s, ast.Constant) and s.value in GUARD_ARGS
                for s in ast.walk(node))
    if not named:  # the unit names no guarded function: not a member
        return []
    area = _raises_area(node)
    scope = named and (own or any(isinstance(s, ast.Call) and _callee(s.func).startswith("assertRaises") for s in ast.walk(node)))
    binds, stored = {}, set()

    def bind(target, kind, value):
        for n in ast.walk(target):
            if isinstance(n, ast.Name):
                binds.setdefault(n.id, []).append((kind, target, value))
                stored.add(id(n))
    other = ("other", None, None)
    for sub in ast.walk(node):
        if isinstance(sub, ast.Assign):
            for t in sub.targets:
                bind(t, "assign", sub.value)
        elif isinstance(sub, ast.For):
            bind(sub.target, "for", sub.iter)
        elif isinstance(sub, ast.withitem) and sub.optional_vars is not None:
            bind(sub.optional_vars, "with", sub.context_expr)
        elif isinstance(sub, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)):
            a = sub.args
            for arg in a.posonlyargs + a.args + a.kwonlyargs + [x for x in (a.vararg, a.kwarg) if x]:
                binds.setdefault(arg.arg, []).append(("param", sub, arg))
            if not isinstance(sub, ast.Lambda):
                binds.setdefault(sub.name, []).append(other)
        elif isinstance(sub, ast.ClassDef):
            binds.setdefault(sub.name, []).append(other)
        elif isinstance(sub, ast.ExceptHandler) and sub.name:
            binds.setdefault(sub.name, []).append(other)
        elif isinstance(sub, (ast.Import, ast.ImportFrom)):
            for al in sub.names:
                binds.setdefault((al.asname or al.name).split(".")[0], []).append(other)
    for sub in ast.walk(node):  # every other way a name gets a value: augmented, walrus, comprehension, delete, match
        if isinstance(sub, ast.Name) and isinstance(sub.ctx, (ast.Store, ast.Del)) and id(sub) not in stored:
            binds.setdefault(sub.id, []).append(other)
    handed = set()  # build callbacks of cached_history: their first parameter is the helper's own directory
    if is_builder:  # a function (a module or class body has no name a callback could be passed by)
        handed.add(id(node))
    for sub in ast.walk(node):
        if isinstance(sub, ast.Call) and _callee(sub.func) == "cached_history":
            for b in list(sub.args[2:3]) + [k.value for k in sub.keywords if k.arg == "build"]:
                if isinstance(b, ast.Lambda):
                    handed.add(id(b))
                elif isinstance(b, ast.Name):
                    handed.update(id(v) for kind, tgt, v in binds.get(b.id, []) if kind == "assign" and isinstance(v, ast.Lambda))
                    handed.update(id(i) for i in ast.walk(node) if isinstance(i, (ast.FunctionDef, ast.AsyncFunctionDef)) and i.name == b.id)

    def accepted(e, seen):
        if isinstance(e, ast.Name):
            if e.id in seen:
                return True
            bs = binds.get(e.id)
            # a parameter is the helper's directory only where the function that binds it holds the use
            return bool(bs) and all(binding_ok(e.id, b, seen | {e.id}) and (b[0] != "param" or id(e) in {id(n) for n in ast.walk(b[1])})
                                    for b in bs)
        if isinstance(e, ast.Attribute):
            return own and isinstance(e.value, ast.Name) and e.value.id == "self" and e.attr in ("tmp", "work")
        if isinstance(e, ast.Constant):
            return own and (e.value is None or (type(e.value) is int))
        if isinstance(e, ast.Call):
            f, d = e.func, _dotted(e.func)
            if isinstance(f, ast.Attribute) and isinstance(f.value, ast.Name) and f.value.id == "self":
                return f.attr == "inside" or (own and f.attr in ("fresh", "sandbox"))
            if d in ("tempfile.mkdtemp", "tempfile.TemporaryDirectory"):
                return True
            if d == "os.path.join" and e.args and not e.keywords:
                return accepted(e.args[0], seen) and all(relative(a, seen) for a in e.args[1:])
            if d in ("os.path.realpath", "os.path.abspath", "os.fsencode") and len(e.args) == 1 and not e.keywords:
                return accepted(e.args[0], seen)
            if own and d == "Str" and len(e.args) == 1 and not e.keywords:
                return accepted(e.args[0], seen)
            if _callee(f) in ("make_repo", "_make_repo_slow"):
                return True  # its result is its path; that nested guarded call is a call of this unit, checked on its own
            return False
        if isinstance(e, ast.IfExp):
            return accepted(e.body, seen) and accepted(e.orelse, seen)
        return False

    def relative(a, seen):
        if isinstance(a, ast.Constant):
            return isinstance(a.value, str) and a.value[:1] not in ("", "/") and ".." not in a.value.split("/")
        if isinstance(a, ast.Name):
            bs = binds.get(a.id)
            return bool(bs) and a.id not in seen and all(
                (k == "assign" and relative(v, seen | {a.id})) or (k == "for" and isinstance(t, ast.Name) and isinstance(v, (ast.Tuple, ast.List))
                                                                   and all(relative(x, seen | {a.id}) for x in v.elts))
                for k, t, v in bs)
        return False

    def binding_ok(name, b, seen):
        kind, tgt, v = b
        if kind == "param":
            args = tgt.args.posonlyargs + tgt.args.args
            return id(tgt) in handed and bool(args) and args[0] is v
        if kind in ("assign", "with"):
            return accepted(v, seen) if isinstance(tgt, ast.Name) else positional(tgt, v, name, seen, False)
        if kind == "for":
            if isinstance(tgt, ast.Name):
                return isinstance(v, (ast.Tuple, ast.List)) and all(accepted(x, seen) for x in v.elts)
            return positional(tgt, v, name, seen, True)
        return False

    def positional(tgt, v, name, seen, loop):
        if not isinstance(tgt, ast.Tuple):
            return False
        pos = [i for i, t in enumerate(tgt.elts) if isinstance(t, ast.Name) and t.id == name]
        if len(pos) != 1:
            return False
        rows = (v.elts if isinstance(v, (ast.Tuple, ast.List)) else None) if loop else [v]
        if rows is None:
            return False
        return all(isinstance(r, (ast.Tuple, ast.List)) and len(r.elts) == len(tgt.elts) and not any(isinstance(x, ast.Starred) for x in r.elts)
                   and accepted(r.elts[pos[0]], seen) for r in rows)

    def guard_path(args, keywords, name):
        kw, idx = GUARD_ARGS[name]
        return args[idx] if len(args) > idx else next((k.value for k in keywords if k.arg == kw), None)

    bad, refs = [], set()
    for sub in ast.walk(node):
        if isinstance(sub, ast.Call):
            callee = _callee(sub.func)
            if callee in GUARD_ARGS and (own or id(sub) in area):
                arg = guard_path(sub.args, sub.keywords, callee)  # a starred argument or ``**kw`` is no accepted form: reported
                if not accepted(arg, frozenset()):  # no path argument at all (None) is no accepted form either
                    bad.append("a path that is not an accepted form")
            # a guarded function passed by value: its arguments are the ones after it (after the text for ``self.refused``)
            for i, a in enumerate(sub.args):
                if isinstance(a, (ast.Name, ast.Attribute)) and _callee(a) in GUARD_ARGS:
                    refs.add(id(a))
                    if not (own or id(sub) in area or callee.startswith("assertRaises")):
                        continue  # a plain caller outside the own file expects no refusal: not in the class (row D1 (b))
                    skip = 1 if callee.startswith("assertRaises") else 2 if own and callee == "refused" else None
                    if skip is None:
                        bad.append("%s passed to %s" % (_callee(a), callee))
                        continue
                    rest, kws = sub.args[i + skip:], sub.keywords
                    arg = guard_path(rest, kws, _callee(a))
                    if not accepted(arg, frozenset()):
                        bad.append("a path that is not an accepted form")
            if own and len(sub.args) > 1 and isinstance(sub.args[0], ast.Name) and sub.args[0].id == "self" \
                    and isinstance(sub.args[1], ast.Constant) and sub.args[1].value in ("tmp", "work"):
                bad.append("rebinds self.%s" % sub.args[1].value)  # setattr(self, "tmp", ..), patch.object(self, "tmp", ..)
        elif own and isinstance(sub, ast.Attribute) and isinstance(sub.ctx, ast.Store) and isinstance(sub.value, ast.Name) \
                and sub.value.id == "self" and sub.attr in ("tmp", "work"):
            bad.append("assigns self.%s" % sub.attr)
    calls = {id(s.func) for s in ast.walk(node) if isinstance(s, ast.Call)}
    if scope:
        dynamic = guard_string = False
        for sub in ast.walk(node):
            if isinstance(sub, (ast.Name, ast.Attribute)) and _callee(sub) in GUARD_ARGS and id(sub) not in calls and id(sub) not in refs:
                bad.append("%s named other than in a call" % _callee(sub))
            if isinstance(sub, (ast.Name, ast.Attribute)) and _callee(sub) in DYNAMIC:
                dynamic = True
            if isinstance(sub, ast.Constant) and sub.value in GUARD_ARGS:
                guard_string = True
        if dynamic and guard_string:
            bad.append("a guarded name as a string beside a dynamic lookup")
    return bad


class OverlapMatrixTest(Base):
    """Row H5, the pair matrix (F-20261125-zgnj, F-20261125-hqt5): {template root, history root} x {equal, below,
    above} x {exact, case-folded} for ``make_repo`` and ``cached_history``, all inside ``self.sandbox()``. Case-folded
    aliases are refused on a case-sensitive file system too (chosen: fail closed and simpler); on a case-insensitive
    one (macOS APFS) the alias really is the same directory (checked with ``samefile`` where it exists)."""
    MSG = "overlaps the fixture template directory"

    def cells(self):
        """The cross product, generated: ``(guard, root name, relation, spelling, path)``. ``below`` is an existing empty
        directory inside the root, ``above`` the parent of the root (the sandbox)."""
        roots = {"template": helpers._TEMPLATE_ROOT[0], "history": helpers._HISTORY_ROOT[0]}
        out = []
        for guard in ("make_repo", "cached_history"):
            for rname in sorted(roots):
                root = roots[rname]
                sub = os.path.join(root, "below")
                if not os.path.isdir(sub):
                    os.mkdir(sub)
                for rel, path in (("equal", root), ("below", sub), ("above", os.path.dirname(root))):
                    for spelling in ("exact", "folded"):
                        out.append((guard, rname, rel, spelling, path if spelling == "exact" else path.upper()))
        return out

    @staticmethod
    def refused(guard, rname, rel):
        """The invariant of a cell: ``cached_history`` refuses both roots; ``make_repo`` refuses the template root and
        every directory above it, and leaves the history root and what is below it alone (a history build runs there)."""
        return guard == "cached_history" or rname == "template" or rel == "above"

    def test_h5_pair_matrix(self):
        box = self.sandbox()
        make_repo(self.fresh("warm"))
        warm_calls = []
        helpers.cached_history("k-matrix", self.fresh("warm2"), lambda root: warm_calls.append(root) or {})
        cells = self.cells()
        self.assertEqual(len(cells), 2 * 2 * 3 * 2)
        self.assertEqual(len({c[:4] for c in cells}), 24)
        before = tree_state(box)
        for guard, rname, rel, spelling, path in cells:
            with self.subTest(guard=guard, root=rname, relation=rel, spelling=spelling):
                if spelling == "folded":
                    exact = next(c[4] for c in cells if c[:3] == (guard, rname, rel) and c[3] == "exact")
                    self.assertNotEqual(path, exact)  # a different spelling
                    if os.path.exists(path):  # case-insensitive file system: the alias is the same directory
                        self.assertTrue(os.path.samefile(path, exact))
                built = []
                if guard == "make_repo":
                    run = lambda: make_repo(self.inside(path))  # noqa: E731
                else:
                    run = lambda: helpers.cached_history("k-cell", self.inside(path), lambda root: built.append(root) or {})  # noqa: E731
                if self.refused(guard, rname, rel):
                    with self.assertRaises(ValueError) as cm:
                        run()
                    self.assertTrue(str(cm.exception).startswith(guard + ": "), str(cm.exception))
                    self.assertIn(self.MSG, str(cm.exception))
                else:  # not a target of the guard: nothing is written either (the slow path is stubbed)
                    with mock.patch.object(helpers, "_fast_path_ok", return_value=False), \
                            mock.patch.object(helpers, "_make_repo_slow", side_effect=lambda t, c: t) as slow:
                        self.assertEqual(run(), path)
                    self.assertEqual(slow.call_count, 1)
                self.assertEqual(built, [])
                self.assertEqual(tree_state(box), before)  # invariant of every cell: the sandbox is unchanged
        self.assertEqual(len(warm_calls), 1)  # only the warm-up built anything

    def test_h5_filesystem_root_contains_every_root(self):
        """``/`` lies above every root; a ``realpath`` that says ``/`` for a directory of the sandbox is refused (the
        directory itself is private, so a failing guard writes only there)."""
        box = self.sandbox()
        make_repo(self.fresh("warm"))
        helpers.cached_history("k-warm", self.fresh("warm2"), lambda root: {})  # both roots exist before the snapshot
        target = os.path.join(box, "claims-to-be-the-filesystem-root")
        os.mkdir(target)
        real_realpath = os.path.realpath

        def fake(path, *a, **kw):
            return "/" if path == target else real_realpath(path, *a, **kw)
        before = tree_state(box)
        with mock.patch.object(os.path, "realpath", side_effect=fake):
            for guard, run in (("make_repo", lambda: make_repo(target)),
                               ("cached_history", lambda: helpers.cached_history("k-slash", target, lambda r: {}))):
                with self.subTest(guard), self.assertRaises(ValueError) as cm:
                    run()
                self.assertIn("overlaps the fixture template directory", str(cm.exception))
        self.assertEqual(tree_state(box), before)

    def test_h5_sandbox_keeps_every_root_and_parent_private(self):
        box = self.sandbox()
        self.assertTrue(box.startswith(self.tmp + os.sep), box)
        self.assertEqual(os.path.realpath(tempfile.gettempdir()), box)
        make_repo(self.fresh("w1"))
        helpers.cached_history("k-priv", self.fresh("w2"), lambda root: {})
        for root in (helpers._TEMPLATE_ROOT[0], helpers._HISTORY_ROOT[0]):
            self.assertEqual(os.path.dirname(root), box)
            self.assertTrue(root.startswith(self.tmp + os.sep), root)
        self.assertIsInstance(helpers.atexit, types.SimpleNamespace)  # nothing is registered with the real atexit

    def test_h5_every_guard_test_is_sandboxed(self):  # the class: a test that hands a guard a path from a shared root
        self.assertEqual(unsandboxed_guard_tests(os.path.join(REPO, "tests")), set())

    def test_h5_every_guard_test_is_sandboxed_has_teeth(self):
        bad = ("class T:\n    def test_a(self):\n        root = helpers._TEMPLATE_ROOT[0]\n"
               "        make_repo(os.path.dirname(root))\n"
               "    def test_b(self):\n        for p in (tempfile.gettempdir(),):\n            helpers.cached_history('k', p, b)\n"
               "    def test_c(self):\n        make_repo(os.path.join(REPO, 'x'))\n")
        good = ("class T:\n    def test_a(self):\n        self.sandbox()\n        root = helpers._TEMPLATE_ROOT[0]\n"
                "        make_repo(self.inside(os.path.dirname(root)))\n"
                "    def test_b(self):\n        make_repo(self.fresh('x'))\n")
        own = "test_helpers_fixture.py"  # the file whose every function is a member of the class (row D1 (a))
        with tempfile.TemporaryDirectory(dir=self.tmp) as d, tempfile.TemporaryDirectory(dir=self.tmp) as g:
            self.write(d, own, bad.encode())
            self.write(g, own, good.encode())
            self.assertEqual(unsandboxed_guard_tests(d), {own + "::T.test_a", own + "::T.test_b", own + "::T.test_c"})
            self.assertEqual(unsandboxed_guard_tests(g), set())


class GuardScanTest(Base):
    """Rows D1, D2 (F-20261126-djav): the S1 scan ``unsandboxed_guard_tests`` over planted files in a scratch tests
    directory (the production scan, never an extracted helper). Membership (D1): every function of
    tests/test_helpers_fixture.py that names a guarded function; in any other module only a guarded call inside an
    ``assertRaises`` / ``assertRaisesRegex`` block or passed to one (a plain caller is outside the class). The closed
    grammar (D2): a path argument is accepted only in the forms listed in ``unsandboxed_guard_tests``'s docstring."""
    OWN = "test_helpers_fixture.py"
    OTHER = "test_other.py"
    SPELLINGS = (  # the seven reviewer spellings of a shared root, TMPDIR in its three forms: (label, expression)
        ("dirname-of-self-tmp", "os.path.dirname(self.tmp)"),
        ("slash", '"/"'),
        ("tempfile-tempdir", "tempfile.tempdir"),
        ("environ-subscript", 'os.environ["TMPDIR"]'),
        ("environ-get", 'os.environ.get("TMPDIR")'),
        ("os-getenv", 'os.getenv("TMPDIR")'),
        ("getcwd", "os.getcwd()"),
        ("dirname-of-file", "os.path.dirname(__file__)"),
        ("helper-method-return", "self.shared_dir()"),
        ("module-function-return", "shared_dir()"),
    )

    def scan(self, **files):
        """The set the real scan reports for a scratch directory holding ``files`` (name -> source text)."""
        d = tempfile.mkdtemp(dir=self.tmp)
        for name, src in files.items():
            self.write(d, name, src.encode("utf-8"))
        return unsandboxed_guard_tests(d)

    @staticmethod
    def guard_test(call):
        return "class T(Base):\n    def test_x(self):\n        with self.assertRaises(ValueError):\n            %s\n" % call

    def test_each_listed_spelling_is_reported_for_both_guards_in_and_outside_the_own_file(self):
        for label, expr in self.SPELLINGS:
            for call in ("make_repo(%s)", "helpers.cached_history('k', %s, build)", "_make_repo_slow(%s, {})",
                         "make_repo(tmp=%s)"):
                src = self.guard_test(call % expr)
                with self.subTest(label=label, call=call):
                    self.assertEqual(self.scan(**{self.OWN: src}), {self.OWN + "::T.test_x"})
                    self.assertEqual(self.scan(**{self.OTHER: src}), {self.OTHER + "::T.test_x"})

    def test_a_spelling_reaches_the_scan_through_a_name_or_a_conditional(self):
        for label, expr in self.SPELLINGS:
            for body in ("        p = %s\n        with self.assertRaises(ValueError):\n            make_repo(p)\n",
                         "        p = self.tmp if self.x else %s\n        with self.assertRaises(ValueError):\n            make_repo(p)\n",
                         "        for p in (self.tmp, %s):\n            with self.assertRaises(ValueError):\n                make_repo(p)\n"):
                src = "class T(Base):\n    def test_x(self):\n" + body % expr
                with self.subTest(label=label, body=body[:30]):
                    self.assertEqual(self.scan(**{self.OWN: src}), {self.OWN + "::T.test_x"})

    def reported(self, expr):
        """``expr`` as the path of a guarded call in a refusal-guard test is reported, in the own file and in another one."""
        src = self.guard_test("make_repo(%s)" % expr)
        self.assertEqual(self.scan(**{self.OWN: src}), {self.OWN + "::T.test_x"})
        self.assertEqual(self.scan(**{self.OTHER: src}), {self.OTHER + "::T.test_x"})

    def test_spelling_dirname_of_self_tmp(self):
        self.reported("os.path.dirname(self.tmp)")

    def test_spelling_slash(self):
        self.reported('"/"')

    def test_spelling_tempfile_tempdir(self):
        self.reported("tempfile.tempdir")

    def test_spelling_environ_subscript_tmpdir(self):
        self.reported('os.environ["TMPDIR"]')

    def test_spelling_environ_get_tmpdir(self):
        self.reported('os.environ.get("TMPDIR")')

    def test_spelling_getenv_tmpdir(self):
        self.reported('os.getenv("TMPDIR")')

    def test_spelling_getcwd(self):
        self.reported("os.getcwd()")

    def test_spelling_dirname_of_file(self):
        self.reported("os.path.dirname(__file__)")

    def test_spelling_helper_method_return_value(self):
        src = ("class T(Base):\n    def shared(self):\n        return os.path.dirname(self.tmp)\n"
               "    def test_x(self):\n        with self.assertRaises(ValueError):\n            make_repo(self.shared())\n")
        self.assertEqual(self.scan(**{self.OWN: src}), {self.OWN + "::T.test_x"})
        self.assertEqual(self.scan(**{self.OTHER: src}), {self.OTHER + "::T.test_x"})

    def test_the_wrapped_form_is_accepted_and_nothing_else_of_these_spellings(self):
        for label, expr in self.SPELLINGS:
            src = self.guard_test("make_repo(self.inside(%s))" % expr)
            with self.subTest(label=label):
                self.assertEqual(self.scan(**{self.OWN: src}), set())
                self.assertEqual(self.scan(**{self.OTHER: src}), set())

    def test_aliasing_a_guarded_name_or_reaching_it_through_a_string_is_reported(self):
        cases = (
            "mr = make_repo\n        with self.assertRaises(ValueError):\n            mr(self.tmp)",
            "mr = helpers.make_repo\n        with self.assertRaises(ValueError):\n            mr(self.tmp)",
            "with self.assertRaises(ValueError):\n            getattr(helpers, 'make_repo')(self.tmp)",
            "with self.assertRaises(ValueError):\n            getattr(helpers, \"make_\" \"repo\")(self.tmp)",
            "with self.assertRaises(ValueError):\n            helpers.__dict__['make_repo'](self.tmp)",
            "with self.assertRaises(ValueError):\n            globals()['cached_history']('k', self.tmp, b)",
            "with self.assertRaises(ValueError):\n            vars(helpers)['_make_repo_slow'](self.tmp, {})",
            "fn = (make_repo,)[0]\n        with self.assertRaises(ValueError):\n            fn(self.tmp)",
            "with self.assertRaises(ValueError):\n            helpers.__getattribute__('make_repo')(self.tmp)",
            "with self.assertRaises(ValueError):\n            operator.attrgetter('make_repo')(helpers)(self.tmp)",
        )
        for body in cases:
            src = "class T(Base):\n    def test_x(self):\n        " + body + "\n"
            with self.subTest(body=body.split("\n")[0]):
                self.assertEqual(self.scan(**{self.OWN: src}), {self.OWN + "::T.test_x"})
                self.assertEqual(self.scan(**{self.OTHER: src}), {self.OTHER + "::T.test_x"})

    def test_membership_a_guard_test_in_another_module_is_in_a_plain_caller_is_out(self):
        shared = "os.path.dirname(self.tmp)"
        member_forms = (
            self.guard_test("make_repo(%s)" % shared),
            "class T(Base):\n    def test_x(self):\n        self.assertRaises(ValueError, make_repo, %s)\n" % shared,
            "class T(Base):\n    def test_x(self):\n        self.assertRaisesRegex(ValueError, 'x', helpers.cached_history, 'k', %s, b)\n" % shared,
            "class T(Base):\n    def test_x(self):\n        self.assertRaises(ValueError, lambda: make_repo(%s))\n" % shared,
            "class T(Base):\n    def test_x(self):\n        with self.subTest(), self.assertRaisesRegex(ValueError, 'x'):\n            make_repo(%s)\n" % shared,
            "class T(Base):\n    def test_x(self):\n        self.assertRaises(ValueError, msg=make_repo(%s))\n" % shared,
        )
        for src in member_forms:
            with self.subTest(src=src.split("\n")[2]):
                self.assertEqual(self.scan(**{self.OTHER: src}), {self.OTHER + "::T.test_x"})
        plain = ("class T(Base):\n    def test_x(self):\n        make_repo(%s)\n"
                 "        with self.assertRaises(KeyError):\n            {}['k']\n" % shared)
        with_helper = "class T(Base):\n    def new(self):\n        return make_repo(%s)\n" % shared
        self.assertEqual(self.scan(**{self.OTHER: plain, "test_third.py": with_helper}), set())
        self.assertEqual(self.scan(**{self.OWN: plain}), {self.OWN + "::T.test_x"})  # the own file: every function is in

    def test_membership_every_function_kind_of_the_own_file_is_scanned(self):
        bad = 'make_repo("/")'
        kinds = {
            "method": ("class T(Base):\n    def test_a(self):\n        %s\n" % bad, "T.test_a"),
            "helper method": ("class T(Base):\n    def build_it(self):\n        return %s\n" % bad, "T.build_it"),
            "module function": ("def helper_fn():\n    %s\n" % bad, "helper_fn"),
            "module level": ("%s\n" % bad, "<module level>"),
            "class body": ("class T(Base):\n    made = %s\n" % bad, "T.<class body>"),
            "nested function": ("class T(Base):\n    def test_n(self):\n        def inner():\n            %s\n        inner()\n" % bad,
                                "T.test_n"),
            "nested class": ("class T(Base):\n    class U:\n        def test_u(self):\n            %s\n" % bad, "T.U.test_u"),
            "nested class body": ("class T(Base):\n    class U:\n        made = %s\n" % bad, "U.<class body>"),
            "lambda": ("class T(Base):\n    def test_l(self):\n        f = lambda: %s\n        f()\n" % bad, "T.test_l"),
            "async function": ("class T(Base):\n    async def test_s(self):\n        %s\n" % bad, "T.test_s"),
        }
        for kind, (src, key) in kinds.items():
            with self.subTest(kind=kind):
                self.assertEqual(self.scan(**{self.OWN: src}), {self.OWN + "::" + key})
        good = {kind: src.replace(bad, "make_repo(self.inside('/x'))") for kind, (src, key) in kinds.items()}
        for kind, src in good.items():
            with self.subTest(kind=kind, wrapped=True):
                self.assertEqual(self.scan(**{self.OWN: src}), set())

    def test_the_accepted_forms_of_the_grammar_and_their_look_alikes(self):
        head = "class T(Base):\n    def test_x(self):\n"
        accepted = (
            "self.tmp", "self.work", "self.fresh('a')", "self.fresh(name)", "self.sandbox()", "self.inside(x)",
            "tempfile.mkdtemp(dir=self.tmp)", "os.path.join(self.tmp, 'a', 'b')", "os.path.join(self.sandbox(), 'a')",
            "os.path.realpath(self.tmp)", "os.path.abspath(self.fresh('a'))", "self.tmp if x else self.work",
            "make_repo(self.fresh('a'))", "Str(self.tmp)", "os.fsencode(self.tmp)", "None", "3",
            "os.path.join(self.inside(p), 'a')", "_make_repo_slow(self.fresh('a'), {})", "os.path.join(self.fresh('a'), 'b', 'c')",
        )
        for expr in accepted:
            with self.subTest(accepted=expr):
                self.assertEqual(self.scan(**{self.OWN: head + "        with self.assertRaises(TypeError):\n            make_repo(%s)\n" % expr}),
                                 set())
        refused = (
            "os.path.join(self.tmp, '..')", "os.path.join(self.tmp, '../x')", "os.path.join(self.tmp, 'a/../..')",
            "os.path.join(self.tmp, '/etc')", "os.path.join(self.tmp, name)", "os.path.join(self.tmp, 'a' + x)",
            "os.path.join('/', 'a')", "os.path.join(x, 'a')", "'a'", "''", "x", "self.root", "self.tmp.upper()",
            "self.tmp + '/..'", "os.path.dirname(self.fresh('a'))", "os.path.normpath(self.tmp)", "str(self.tmp)",
            "tmp_of(self)", "[self.tmp][0]", "self.tmp[:-1]", "f'{self.tmp}/..'", "make_repo(os.getcwd())",
            "other.tmp", "other.inside(x)", "True", "self.tmp if x else '/'", "'/' if x else self.tmp", "os.path.join(self.tmp, '')",
            "os.path.join(self.tmp, 3)", "os.path.join(self.tmp, 'a', x=1)", "os.path.realpath(self.tmp, strict=True)",
            "os.path.realpath(self.tmp, '/')", "Str(self.tmp, '/')", "Str(x=self.tmp)", "os.path.join()", "os.path.join(**kw)",
            "mkdtemp(dir=self.tmp)", "other.mkdtemp()", "Str('/')", "os.fsencode('/')", "4.5", "b'/'", "self.fresh",
        )
        for expr in refused:
            with self.subTest(refused=expr):
                self.assertEqual(self.scan(**{self.OWN: head + "        with self.assertRaises(TypeError):\n            make_repo(%s)\n" % expr}),
                                 {self.OWN + "::T.test_x"})

    def test_a_name_is_accepted_only_when_every_binding_is_and_loops_need_literal_elements(self):
        head = "class T(Base):\n    def test_x(self):\n"
        ok = (
            "        p = self.fresh('a')\n        make_repo(p)\n",
            "        p = self.fresh('a')\n        q = os.path.join(p, 'b')\n        make_repo(q)\n",
            "        for p in (self.tmp, self.work):\n            make_repo(p)\n",
            "        for p, c in ((self.tmp, 1), (self.work, 2)):\n            make_repo(p)\n",
            "        with tempfile.TemporaryDirectory(dir=self.tmp) as d:\n            make_repo(d)\n",
            "        n = 'sub'\n        make_repo(os.path.join(self.tmp, n))\n",
            "        for n in ('a', 'b'):\n            make_repo(os.path.join(self.tmp, n))\n",
            "        helpers.cached_history('k', self.tmp, lambda root: make_repo(root))\n",
            "        f = lambda root: make_repo(root)\n        helpers.cached_history('k', self.tmp, f)\n",
            "        p = self.fresh('a')\n        p = os.path.join(p, 'b')\n        make_repo(p)\n",
            "        p, q = self.tmp, self.work\n        make_repo(p)\n",
            "        helpers.cached_history('k', self.tmp, build=lambda root: make_repo(root))\n",
            "        def build(root):\n            make_repo(root)\n        helpers.cached_history('k', self.tmp, build)\n",
        )
        bad = (
            "        p = self.fresh('a')\n        p = '/'\n        make_repo(p)\n",
            "        p = self.fresh('a')\n        p += '/..'\n        make_repo(p)\n",
            "        p = self.fresh('a')\n        (p := '/')\n        make_repo(p)\n",
            "        p = self.fresh('a')\n        del p\n        make_repo(p)\n",
            "        p = self.fresh('a')\n        with open('x') as p:\n            make_repo(p)\n",
            "        p = self.fresh('a')\n        try:\n            pass\n        except OSError as p:\n            make_repo(p)\n",
            "        p = self.fresh('a')\n        import os as p\n        make_repo(p)\n",
            "        for p in (self.tmp, '/'):\n            make_repo(p)\n",
            "        for p in roots():\n            make_repo(p)\n",
            "        for p in [x for x in ('/',)]:\n            make_repo(p)\n",
            "        for p, c in ((self.tmp, 1), ('/', 2)):\n            make_repo(p)\n",
            "        for p, c in rows:\n            make_repo(p)\n",
            "        for p, c in ((self.tmp,),):\n            make_repo(p)\n",
            "        for p, c in ((self.tmp, *r),):\n            make_repo(p)\n",
            "        for p, p in ((self.tmp, self.work),):\n            make_repo(p)\n",
            "        n = 'a'\n        n = n\n        make_repo(os.path.join(self.tmp, n))\n",
            "        for n in names:\n            make_repo(os.path.join(self.tmp, n))\n",
            "        for n, m in (('a', 'b'),):\n            make_repo(os.path.join(self.tmp, n))\n",
            "        f = lambda root: 0\n        helpers.cached_history('k', self.tmp, f)\n        make_repo(root)\n",
            "        for c, p in ((1, self.tmp),):\n            make_repo(p)\n            p = '/'\n",
            "        p, q = '/', self.tmp\n        make_repo(p)\n",
            "        n = '..'\n        make_repo(os.path.join(self.tmp, n))\n",
            "        for n in ('a', '..'):\n            make_repo(os.path.join(self.tmp, n))\n",
            "        helpers.cached_history('k', self.tmp, lambda root: 0)\n        make_repo(root)\n",
            "        def build(root):\n            make_repo(root)\n        other(build)\n",
            "        def build(root, extra):\n            make_repo(extra)\n        helpers.cached_history('k', self.tmp, build)\n",
            "        self.tmp = '/'\n        make_repo(self.tmp)\n",
            "        self.work = os.getcwd()\n        make_repo(self.work)\n",
            "        make_repo(*args)\n",
            "        make_repo(**kw)\n",
            "        make_repo()\n",
        )
        for body in ok:
            with self.subTest(ok=body):
                self.assertEqual(self.scan(**{self.OWN: head + body}), set())
        for body in bad:
            with self.subTest(bad=body):
                self.assertEqual(self.scan(**{self.OWN: head + body}), {self.OWN + "::T.test_x"})

    def test_a_guard_passed_by_value_maps_its_arguments_to_the_guards_parameters(self):
        head = "class T(Base):\n    def test_x(self):\n"
        cases = (  # (statement, reported)
            ("self.refused(make_repo, 'make_repo: tmp must be exactly str', Str(self.fresh('a')))", False),
            ("self.refused(make_repo, 'make_repo: tmp must be exactly str', '/')", True),
            ("self.refused(make_repo, 'x', self.fresh('a'), 1)", False),
            ("self.refused(make_repo, 'x', self.fresh('a'), os.getcwd())", False),  # the config is no path
            ("self.refused(helpers.cached_history, 'x', 'k', Str(self.tmp), build)", False),
            ("self.refused(helpers.cached_history, 'x', 'k', '/', build)", True),
            ("self.refused(helpers.cached_history, 'x', 'k', dest='/', build=build)", True),
            ("self.refused(helpers.cached_history, 'x', '/', self.tmp, build)", False),  # the key is no path
            ("self.refused(make_repo, 'x')", True),
            ("self.refused(make_repo)", True),
            ("self.refused(*args)", False),
            ("self.refused(make_repo, 'x', *rest)", True),
            ("self.assertRaises(TypeError, make_repo, self.tmp)", False),
            ("self.assertRaises(TypeError, make_repo, '/')", True),
            ("self.assertRaisesRegex(TypeError, 'x', make_repo, '/')", True),
            ("self.assertRaises(TypeError, make_repo)", True),
            ("self.other(make_repo, self.tmp)", True),  # any other consumer of the function itself
            ("fns = [make_repo]", True),
            ("x = helpers.cached_history", True),
        )
        for stmt, reported in cases:
            with self.subTest(stmt=stmt):
                self.assertEqual(self.scan(**{self.OWN: head + "        " + stmt + "\n"}),
                                 {self.OWN + "::T.test_x"} if reported else set())
        outside = "class T(Base):\n    def test_x(self):\n        self.refused(make_repo, 'x', self.tmp)\n"
        self.assertEqual(self.scan(**{self.OTHER: outside}), set())  # `refused` is the convention of the own file only
        other = ("class T(Base):\n    def test_x(self):\n        with self.assertRaises(ValueError):\n"
                 "            self.refused(make_repo, 'x', self.tmp)\n")
        self.assertEqual(self.scan(**{self.OTHER: other}), {self.OTHER + "::T.test_x"})
        wrapped = other.replace("self.tmp", "self.inside(p)")  # `refused` is unknown outside the own file: even a wrapped path is reported
        self.assertEqual(self.scan(**{self.OTHER: wrapped}), {self.OTHER + "::T.test_x"})

    def test_the_own_file_forms_are_not_accepted_in_other_modules_and_inside_is(self):
        for expr in ("self.tmp", "self.work", "self.fresh('a')", "self.sandbox()", "Str(self.tmp)"):
            with self.subTest(expr=expr):
                self.assertEqual(self.scan(**{self.OTHER: self.guard_test("make_repo(%s)" % expr)}),
                                 {self.OTHER + "::T.test_x"})
        for expr in ("self.inside(p)", "tempfile.mkdtemp()", "os.path.join(self.inside(p), 'a')", "os.fsencode(self.inside(p))"):
            with self.subTest(expr=expr):
                self.assertEqual(self.scan(**{self.OTHER: self.guard_test("make_repo(%s)" % expr)}), set())

    def test_the_build_callback_of_a_module_function_is_the_helpers_directory(self):
        src = ("def builder(root):\n    make_repo(root)\n\ndef other(root):\n    make_repo(root)\n\n"
               "class T(Base):\n    def test_x(self):\n        helpers.cached_history('k', self.tmp, builder)\n")
        self.assertEqual(self.scan(**{self.OWN: src}), {self.OWN + "::other"})
        self.assertEqual(self.scan(**{self.OWN: src.replace("builder)", "builder, 0)")}), {self.OWN + "::other"})
        src2 = src.replace("self.tmp, builder)", "self.tmp, build=builder)")
        self.assertEqual(self.scan(**{self.OWN: src2}), {self.OWN + "::other"})
        self.assertEqual(self.scan(**{self.OWN: src.replace("helpers.cached_history", "helpers.unrelated")}),
                         {self.OWN + "::builder", self.OWN + "::other"})

    def test_self_tmp_is_never_assigned_in_a_scanned_function(self):
        for stmt in ("self.tmp = '/'", "self.work = '/'", "self.tmp, self.x = '/', 1", "setattr(self, 'tmp', '/')",
                     "mock.patch.object(self, 'tmp', '/').start()"):
            src = "class T(Base):\n    def test_x(self):\n        %s\n        make_repo(self.tmp)\n" % stmt
            with self.subTest(stmt=stmt):
                self.assertEqual(self.scan(**{self.OWN: src}), {self.OWN + "::T.test_x"})

    def test_a_plain_caller_in_another_module_that_sets_self_work_is_outside_the_class(self):
        """The shape of ``tests/test_index.py`` ``Base.build``: it sets ``self.work`` and builds a history, expecting no refusal."""
        src = ("class Base(T):\n    def build(self):\n        self.work = os.path.join(self.tmp, 'w1')\n        setattr(self, 'tmp', 1)\n"
               "        cached_history('k', self.work, make)\n        make_repo(self.work)\n")
        self.assertEqual(self.scan(**{self.OTHER: src}), set())
        self.assertEqual(self.scan(**{self.OWN: src}), {self.OWN + "::Base.build"})

    def test_only_test_python_files_are_read(self):
        bad = self.guard_test("make_repo('/')")
        self.assertEqual(self.scan(**{"test_notes.txt": "def (", "helpers_x.py": bad, "testing.py": bad, "conftest.py": bad,
                                      "test_ok.py": "x = 1\n"}), set())
        self.assertEqual(self.scan(**{"test_a.py": bad}), {"test_a.py::T.test_x"})

    def test_a_string_alone_or_a_dynamic_lookup_alone_is_not_reported(self):
        head = "class T(Base):\n    def test_x(self):\n"
        for body in ("        names = ['make_repo']\n        make_repo(self.fresh('a'))\n",
                     "        x = getattr(self, 'y')\n        make_repo(self.fresh('a'))\n"):
            with self.subTest(body=body):
                self.assertEqual(self.scan(**{self.OWN: head + body}), set())

    def test_a_guarded_name_stored_to_is_reported(self):
        for stmt in ("make_repo = self.stub", "helpers.make_repo = self.stub", "cached_history, x = self.a, 1"):
            with self.subTest(stmt=stmt):
                self.assertEqual(self.scan(**{self.OWN: "class T(Base):\n    def test_x(self):\n        %s\n" % stmt}),
                                 {self.OWN + "::T.test_x"})

    def test_the_old_teeth_cases_are_still_reported_and_a_sandboxed_root_needs_the_wrapped_form(self):
        old_bad = ("class T(Base):\n    def test_a(self):\n        root = helpers._TEMPLATE_ROOT[0]\n"
                   "        make_repo(os.path.dirname(root))\n"
                   "    def test_b(self):\n        for p in (tempfile.gettempdir(),):\n            helpers.cached_history('k', p, b)\n"
                   "    def test_c(self):\n        make_repo(os.path.join(REPO, 'x'))\n"
                   "    def test_d(self):\n        self.sandbox()\n        root = helpers._TEMPLATE_ROOT[0]\n"
                   "        make_repo(os.path.dirname(root))\n")
        self.assertEqual(self.scan(**{self.OWN: old_bad}), {self.OWN + "::T.test_" + n for n in "abcd"})
        wrapped = old_bad.replace("make_repo(os.path.dirname(root))", "make_repo(self.inside(os.path.dirname(root)))")
        self.assertEqual(self.scan(**{self.OWN: wrapped}), {self.OWN + "::T.test_" + n for n in "bc"})

    def test_the_scan_over_the_real_tests_directory_reports_nothing_and_fresh_is_the_checked_form(self):
        self.assertEqual(unsandboxed_guard_tests(os.path.join(REPO, "tests")), set())
        src = inspect.getsource(Base.fresh)
        self.assertIn("self.inside(os.path.join(self.tmp, name))", src)  # `self.fresh(..)` is accepted because of this line
        # each name is chosen so that `os.mkdir` could not create anything if the check were gone: an existing directory
        # (EEXIST) or a missing parent (ENOENT), so a weakened `inside` writes nothing here
        for bad in ("..", "../x/y", "a/../..", "/etc", "a" + os.sep + ".." + os.sep + ".."):
            with self.subTest(name=bad):
                before = tree_state(self.tmp)
                with self.assertRaises(AssertionError) as cm:
                    self.fresh(bad)
                self.assertTrue(str(cm.exception).startswith("inside: "), str(cm.exception))
                self.assertEqual(tree_state(self.tmp), before)


class Probe(object):
    """A stand-in test whose own directory is ``tmp``: ``inside`` is the real ``Base.inside`` bound to it, ``fail`` raises
    ``AssertionError`` as ``TestCase.fail`` does."""
    inside = Base.inside

    def __init__(self, tmp):
        self.tmp = tmp

    def fail(self, msg=None):
        raise AssertionError(msg)


class InsideTest(Base):
    """Rows D3 and E4 (F-20261126-djav): ``Base.inside(path)``, the run-time check behind the S1 scan. D3: a seeded,
    generated matrix of path role (the argument, a parent of it, the test's own directory as holder) x file state
    (absent, regular, directory, symlink to inside, symlink to outside, FIFO, non-UTF-8 name) x relation of the
    location (equal, below, above, sibling of the holder) x spelling (exact, case-folded) x moment (at the check;
    between check and use). The expected verdict of every cell is written by hand in ``expect``, from the row: the
    path is returned only when its real path equals or lies below the real path of the holder, else the test fails
    with a message that starts ``inside:``. E4: exact ``str`` accepted; a subclass, bytes, a PathLike, None refused."""
    STATES = ("absent", "regular", "directory", "symlink-inside", "symlink-outside", "fifo", "non-utf8")
    ROLES = ("argument", "parent", "holder")
    RELATIONS = ("equal", "below", "above", "sibling")
    SPELLINGS = ("exact", "folded")
    SEEDS = tuple(range(1, 9))
    # names: ASCII, accents, case folds that change length (ß, ﬁ, İ), a code point new in Unicode 14 and one whose category
    # differs between 3.9 and 3.13, a surrogate-escaped (non-UTF-8) name, and glob or pathspec magic (* ? [ ] ! : \ and
    # git's ``:(top)``, ``:!x``, ``:/``)
    POOL = ("a", "é", "ß", "ﬁ", "İ", "x y", "dot.d", "-dash", "\U0001fae0", "ퟻ", "Ꟁ", "n\nl", "t\tb", "g*lob", "q?", "[x]",
            "[!a]", ":(top)m", ":!ex", ":(glob)r", "b\\s", "{a,b}", "~tilde", "$HOME")

    @staticmethod
    def expect(role, relation, state, spelling, case_insensitive):
        """The row, by hand. ``relation`` is where the object (the argument, or the parent of the argument) lives
        relative to the holder. A symlink state decides the real path (its target); every other state leaves the real
        path equal to the lexical location. A holder is judged by its real path, so every path equal to or below the
        holder (spelled through the holder or through a link to it) is accepted and nothing else is. The comparison
        folds case: a case-folded spelling is the same directory on a case-insensitive file system (a link in it still
        resolves), and on a case-sensitive one it names nothing that exists, so it is judged by its lexical place."""
        if role == "holder":
            if spelling == "folded" and state.startswith("symlink") and not case_insensitive:
                return False  # the folded name of the holder's link is no link: its lexical place is not the holder's real path
            return relation in ("equal", "below")
        if state == "symlink-outside":
            real_outside = True
        elif state == "symlink-inside":
            real_outside = False
        else:
            real_outside = relation not in ("equal", "below")
        if spelling == "folded" and state.startswith("symlink") and not case_insensitive:
            real_outside = relation not in ("equal", "below")  # on a case-sensitive file system the folded name is no link
        return not real_outside

    @staticmethod
    def fold(path):
        """Upper-case the ASCII letters only (the upper case of other letters can be a different name: ß -> SS)."""
        return "".join(c.upper() if c.isascii() else c for c in path)

    def world(self, rng, seed):
        """A private world under this test's own directory: ``scratch`` holds ``holder`` (the probe's own directory),
        ``outside`` (a sibling) and a target directory in each. Names are drawn from the pool, each made unique by an
        index, so no two casefold equal."""
        names = rng.sample(self.POOL, 6)
        scratch = self.fresh("world-%d" % seed)
        w = {"scratch": scratch}
        for i, key in enumerate(("holder", "outside", "in-target", "out-target", "deep", "other")):
            w[key] = names[i] + "-%d" % i
        w["holder"], w["outside"] = os.path.join(scratch, w["holder"]), os.path.join(scratch, w["outside"])
        os.mkdir(w["holder"])
        os.mkdir(w["outside"])
        w["in-target"], w["out-target"] = os.path.join(w["holder"], w["in-target"]), os.path.join(w["outside"], w["out-target"])
        os.mkdir(w["in-target"])
        os.mkdir(w["out-target"])
        return w

    @staticmethod
    def make(path, state, w):
        """Create the object of ``state`` at ``path``; True when it exists as that state (a file system may refuse a
        non-UTF-8 name: then the cell is the absent one)."""
        if state == "absent":
            return True
        if state == "directory":
            os.mkdir(path)
        elif state == "regular":
            with open(path, "wb") as fh:
                fh.write(b"x")
        elif state == "symlink-inside":
            os.symlink(w["in-target"], path)
        elif state == "symlink-outside":
            os.symlink(w["out-target"], path)
        elif state == "fifo":
            os.mkfifo(path)
        elif state == "non-utf8":
            try:
                with open(path, "wb") as fh:
                    fh.write(b"x")
            except OSError:  # EILSEQ on APFS: the name cannot exist; the check still sees the name
                return False
        return True

    def cells(self, rng, w):
        """``(role, relation, state, spelling, path, holder_spelling)``: every cell of the cross product that exists
        (an object that is the holder or its parent directory has the state ``directory`` only)."""
        out = []
        holder, scratch = w["holder"], w["scratch"]
        loc = {"below": holder, "sibling": w["outside"]}
        n = 0
        for state in self.STATES:
            for relation in ("below", "sibling"):
                for role in ("argument", "parent"):
                    n += 1
                    depth = rng.randrange(0, 3)  # directories between the location and the object
                    where = loc[relation]
                    for k in range(depth):
                        where = os.path.join(where, "d%d-%d" % (n, k))
                        os.mkdir(where)
                    name = "%s-%d" % (rng.choice(self.POOL), n) if state != "non-utf8" else os.fsdecode(b"o%d-\xff\xfe" % n)
                    obj = os.path.join(where, name)
                    self.make(obj, state, w)
                    rest = [] if role == "argument" else ["child"] + ["r%d" % k for k in range(rng.randrange(0, 2))]
                    path = os.path.join(obj, *rest)
                    out.append((role, relation, state, "exact", path, holder))
                    out.append((role, relation, state, "folded", self.fold(path), holder))
        link = os.path.join(holder, "link-to-holder")
        os.symlink(holder, link)
        for spelling, p in (("exact", holder), ("folded", self.fold(holder))):
            out.append(("argument", "equal", "directory", spelling, p, holder))
            out.append(("argument", "above", "directory", spelling, scratch if spelling == "exact" else self.fold(scratch), holder))
        out.append(("argument", "equal", "symlink-inside", "exact", link, holder))  # a link to the holder is the holder
        # the holder as a role: the probe's own directory is spelled through a link, case-folded, absent, a file, a FIFO
        for hstate in self.STATES:
            hp = os.path.join(scratch, "h-%s" % hstate)
            if hstate == "symlink-inside":
                os.symlink(holder, hp)  # a link to a directory: its real path is the holder's
            elif hstate == "symlink-outside":
                os.symlink(w["out-target"], hp)
            elif hstate == "directory":
                os.mkdir(hp)
            elif hstate == "non-utf8":
                hp = os.path.join(scratch, os.fsdecode(b"h\xff"))
            else:
                self.make(hp, hstate, w)
            for relation, rel_path in (("equal", hp), ("below", os.path.join(hp, "x", "y")),
                                       ("above", scratch), ("sibling", os.path.join(scratch, "sibling-of-h"))):
                out.append(("holder", relation, hstate, "exact", rel_path, hp))
            out.append(("holder", "below", hstate, "folded", self.fold(os.path.join(hp, "x")), hp))
        return out

    def run_cell(self, cell, case_insensitive, seed):
        role, relation, state, spelling, path, holder = cell
        want = self.expect(role, relation, state, spelling, case_insensitive)
        label = "seed=%d role=%s relation=%s state=%s spelling=%s path=%r holder=%r" % (seed, role, relation, state, spelling, path, holder)
        probe = Probe(holder)
        with mock.patch("builtins.open", side_effect=AssertionError("inside opened a file: " + label)), \
                mock.patch.object(os, "open", side_effect=AssertionError("inside opened a file: " + label)), \
                mock.patch.object(os, "mkdir", side_effect=AssertionError("inside created: " + label)), \
                mock.patch.object(os, "makedirs", side_effect=AssertionError("inside created: " + label)), \
                mock.patch.object(os, "mkfifo", side_effect=AssertionError("inside created: " + label)), \
                mock.patch.object(os, "symlink", side_effect=AssertionError("inside created: " + label)), \
                mock.patch.object(os, "rename", side_effect=AssertionError("inside moved: " + label)), \
                mock.patch.object(os, "unlink", side_effect=AssertionError("inside removed: " + label)), \
                mock.patch.object(os, "rmdir", side_effect=AssertionError("inside removed: " + label)), \
                mock.patch.object(os, "utime", side_effect=AssertionError("inside wrote: " + label)), \
                mock.patch.object(os, "chmod", side_effect=AssertionError("inside wrote: " + label)):
            try:
                got = Probe.inside(probe, path)
            except AssertionError as err:
                self.assertFalse(want, "refused but expected accepted (%s): %s" % (label, err))
                self.assertTrue(str(err).startswith("inside: "), "message of the refusal (%s): %s" % (label, err))
            else:
                self.assertTrue(want, "accepted but expected refused (%s)" % label)
                self.assertIs(got, path, label)  # returned unchanged (the same object)
        return want, label

    def test_d3_generated_path_matrix(self):
        for seed in self.SEEDS:
            rng = random.Random(seed)
            w = self.world(rng, seed)
            ci = os.path.exists(self.fold(w["holder"])) and os.path.samefile(self.fold(w["holder"]), w["holder"])
            cells = self.cells(rng, w)
            seen = collections.Counter()
            before = tree_state(w["scratch"])
            for cell in cells:
                want, label = self.run_cell(cell, ci, seed)
                seen[(cell[0], want)] += 1
                self.assertEqual(tree_state(w["scratch"]), before, "the world changed: " + label)
            # every role has accepted and refused cells, and every file state appears at least once as an argument
            self.assertEqual(set(r for r, _ in seen), set(self.ROLES), "seed=%d" % seed)
            for role in self.ROLES:
                self.assertGreater(seen[(role, True)], 0, "seed=%d role=%s" % (seed, role))
                self.assertGreater(seen[(role, False)], 0, "seed=%d role=%s" % (seed, role))
            self.assertEqual({c[2] for c in cells if c[0] != "holder"}, set(self.STATES), "seed=%d" % seed)
            self.assertEqual({c[1] for c in cells}, set(self.RELATIONS), "seed=%d" % seed)
            self.assertEqual({c[3] for c in cells}, set(self.SPELLINGS), "seed=%d" % seed)
            # the cross product: role x state x relation x spelling of the generated (non-holder) cells is complete
            keys = {(c[0], c[2], c[1], c[3]) for c in cells if c[0] != "holder" and c[1] in ("below", "sibling")}
            self.assertEqual(len(keys), 2 * len(self.STATES) * 2 * 2, "seed=%d" % seed)

    def test_d3_the_draw_is_a_function_of_the_seed(self):
        def shape(seed, call):
            rng = random.Random(seed)
            w = self.world(rng, 700 + call)  # a fresh scratch directory for each call
            return [(c[0], c[1], c[2], c[3], os.path.relpath(c[4], w["scratch"] if c[3] == "exact" else self.fold(w["scratch"])))
                    for c in self.cells(rng, w)]
        self.assertEqual(shape(3, 1), shape(3, 2))
        self.assertNotEqual(shape(3, 3), shape(4, 4))

    def test_d3_a_swap_between_check_and_use_is_seen_by_the_next_check_only(self):
        """Moment: between check and use. ``inside`` is not a lock: the answer it gave stays what it was (it returned the
        path), a component swapped for a link to outside afterwards is refused by the NEXT call. So the wrapped form
        puts the call in the argument of the guard call (the window is one argument evaluation) and ``fresh`` checks
        before it creates."""
        for seed in self.SEEDS:
            rng = random.Random(seed)
            w = self.world(rng, 50 + seed)
            probe = Probe(w["holder"])
            for role in ("argument", "parent"):
                for depth in (0, 1, 2):
                    where = os.path.join(w["holder"], "s%s%d" % (role, depth))
                    os.mkdir(where)
                    swapped = where
                    path = os.path.join(where, *["sub%d" % k for k in range(depth)] + ["leaf"])
                    label = "seed=%d role=%s depth=%d path=%r" % (seed, role, depth, path)
                    self.assertIs(Probe.inside(probe, path), path, label)  # the check passes
                    os.rename(swapped, swapped + ".moved")  # the swap, after the check and before the use
                    os.symlink(w["out-target"], swapped)
                    self.assertEqual(path, os.path.join(swapped, *["sub%d" % k for k in range(depth)] + ["leaf"]), label)
                    with self.assertRaises(AssertionError, msg=label) as cm:  # the next check sees it
                        Probe.inside(probe, path)
                    self.assertTrue(str(cm.exception).startswith("inside: "), label)
                    self.assertIn(repr(path), str(cm.exception), label)

    def test_d3_refusals_write_nothing_and_name_the_path(self):
        w = self.world(random.Random(0), 99)
        probe = Probe(w["holder"])
        before = tree_state(self.tmp)
        for path in (w["scratch"], w["outside"], os.path.join(w["outside"], "x"), "/", os.path.dirname(self.tmp), os.getcwd(),
                     os.path.join(w["holder"], "..", "outside", "x"), "relative/path", "", ".", "~", "a" + os.sep,
                     os.path.join(w["holder"], "a\0b"), os.path.join(w["holder"], "\ud800"), "\0", w["holder"] + "\0"):
            with self.subTest(path=path[:60]), self.assertRaises(AssertionError) as cm:
                Probe.inside(probe, path)
            self.assertTrue(str(cm.exception).startswith("inside: "), str(cm.exception))
            self.assertIn(repr(path), str(cm.exception))
            self.assertEqual(tree_state(self.tmp), before)
        # a name too long to exist is still a place below the holder (it is the guard's and the file system's to refuse)
        for path in (w["holder"], w["holder"] + os.sep, os.path.join(w["holder"], "a", "..", "b"), os.path.join(w["holder"], "l" * 300),
                     os.path.join(w["holder"], "l" * 70000)):
            with self.subTest(accepted=path[:60]):
                self.assertIs(Probe.inside(probe, path), path)

    def test_d3_through_the_real_test_object_the_sandbox_box_and_self_tmp_are_inside(self):
        box = self.sandbox()
        for path in (self.tmp, self.work, box, os.path.join(box, "x"), self.fresh("a"), tempfile.mkdtemp(dir=self.tmp)):
            self.assertIs(self.inside(path), path)
        for path in (os.path.dirname(self.tmp), "/", self.tmp + "-other", REPO):  # "-other": a sibling that shares the prefix
            with self.assertRaises(AssertionError) as cm:
                self.inside(path)
            self.assertTrue(str(cm.exception).startswith("inside: "), str(cm.exception))
            self.assertIn(repr(path), str(cm.exception))

    def test_d3_a_holder_that_is_the_file_system_root_holds_every_absolute_path(self):
        probe = Probe("/")  # nothing is created or opened: the check only looks at links
        for path in ("/", "/x", "/x/y", "//x"):
            with self.subTest(path=path):
                self.assertIs(Probe.inside(probe, path), path)

    def test_e4_exact_types_only_and_before_any_filesystem_call(self):
        class S(str):
            pass

        class P:
            def __fspath__(self):
                return self.path
        good = os.path.join(self.tmp, "ok")
        pathlike = P()
        pathlike.path = good
        calls = []
        with contextlib.ExitStack() as stack:
            for mod, name in ((os.path, "realpath"), (os.path, "isabs"), (os.path, "exists"), (os, "lstat"), (os, "readlink"),
                              (os, "stat")):
                stack.enter_context(mock.patch.object(mod, name, side_effect=lambda *a, _n=name, **k: calls.append(_n)))
            for bad in (S(good), os.fsencode(good), pathlike, None, 3, [good], bytearray(good, "utf-8"), ("a",)):
                with self.subTest(type=type(bad).__name__), self.assertRaises(TypeError) as cm:
                    self.inside(bad)
                self.assertEqual(str(cm.exception), "inside: path must be exactly str, not %s" % type(bad).__name__)
        self.assertEqual(calls, [])  # no filesystem call before the type refusal
        self.assertEqual(self.inside(good), good)
        self.assertIs(type(self.inside(good)), str)


class UmaskTest(Base):
    """Row F4, process state not in the template key (F-20261125-ix2g): a copy equals the slow build made under the
    caller's umask, whichever umask built the template first; two umasks in both orders, for ``make_repo`` and
    ``cached_history``. The expected tree is built with raw git in this test."""

    def modes(self, top):
        return {rel: v[:2] for rel, v in tree_state(top).items()}

    def umask(self, value):
        old = os.umask(value)
        self.addCleanup(os.umask, old)

    @staticmethod
    def raw_history(root):
        slow_build(root)
        os.makedirs(os.path.join(root, "d", "e"))
        for rel, data in (("a.txt", b"alpha\n"), ("d/e/f.txt", b"f\n"), ("run", b"#!/bin/sh\n")):
            with open(os.path.join(root, rel), "wb") as fh:
                fh.write(data)
        os.chmod(os.path.join(root, "run"), 0o755)
        os.symlink("a.txt", os.path.join(root, "ln"))
        rawok(root, "add", "-A")
        rawok(root, "commit", "-q", "--allow-empty", "-m", "one")
        rawok(root, "commit", "-q", "--allow-empty", "-m", "two")

    def test_f4_umask_make_repo_both_orders(self):
        seen = {}
        for order in ((0o077, 0o022), (0o022, 0o077)):
            self.sandbox()  # a fresh template registry per order: the first caller's umask builds the template
            for um in order:
                with self.subTest(order=order, umask=oct(um)):
                    self.umask(um)
                    tag = "%o-%o" % (order[0], um)
                    fast = make_repo(self.fresh("f" + tag))
                    slow = slow_build(self.fresh("s" + tag))
                    self.assertEqual(self.modes(fast), self.modes(slow))
                    self.assertEqual(facts(fast), facts(slow))
                    seen[um] = self.modes(fast)[".git"]
        self.assertEqual(seen[0o077], (stat.S_IFDIR, 0o700))  # the two umasks really give different trees
        self.assertEqual(seen[0o022], (stat.S_IFDIR, 0o755))

    def test_f4_umask_cached_history_both_orders(self):
        for order in ((0o077, 0o022), (0o022, 0o077)):
            self.sandbox()
            for um in order:
                with self.subTest(order=order, umask=oct(um)):
                    self.umask(um)
                    tag = "%o-%o" % (order[0], um)
                    fast, _ = helpers.cached_history("k-umask", self.fresh("f" + tag), history_build)
                    slow = self.fresh("s" + tag)
                    self.raw_history(slow)
                    self.assertEqual(self.modes(fast), self.modes(slow))
                    self.assertEqual(rawok(fast, "rev-list", "--count", "HEAD"), "3")

    def test_f4_umask_is_part_of_both_keys(self):
        self.sandbox()
        self.umask(0o077)
        make_repo(self.fresh("a"))
        helpers.cached_history("k-key", self.fresh("b"), history_build)
        before = (len(helpers._TEMPLATES), len(helpers._HISTORIES))
        self.umask(0o022)
        make_repo(self.fresh("c"))
        helpers.cached_history("k-key", self.fresh("d"), history_build)
        self.assertGreater(len(helpers._TEMPLATES), before[0])
        self.assertEqual(len(helpers._HISTORIES), before[1] + 1)


class UmaskThreadTest(Base):
    """F-20261126-jth9, row F4 / process state: ``helpers._umask`` reads the umask by setting it to 0 and putting it back,
    so two threads interleaving would leave the process umask at 0 for good. It takes ``_UMASK_LOCK`` around the pair."""

    def test_umask_reads_from_threads_leave_the_umask_alone(self):
        old_interval = sys.getswitchinterval()
        self.addCleanup(sys.setswitchinterval, old_interval)
        sys.setswitchinterval(1e-6)
        before = os.umask(0o022)
        self.addCleanup(os.umask, before)
        for round_no in range(5):
            seen, barrier = [], threading.Barrier(6)

            def hammer():
                barrier.wait()
                got = {helpers._umask() for _ in range(3000)}
                seen.append(got)
            threads = [threading.Thread(target=hammer) for _ in range(6)]
            for t in threads:
                t.start()
            for t in threads:
                t.join()
            self.assertEqual(os.umask(0o022), 0o022, "round %d: the process umask was left changed" % round_no)
            self.assertEqual(seen, [{0o022}] * 6, "round %d: a thread read a umask that was not the process's" % round_no)


def process_state_sites(text):
    """``{(function, kind): locked}``: every function of ``text`` that touches process state shared by all threads:
    ``os.umask``, ``os.chdir``, ``os.putenv``, ``os.unsetenv``, ``os.environ`` (read or written) or ``tempfile.tempdir``;
    ``locked`` is true when every such use lies inside a ``with <name ending in LOCK>:`` block."""
    kinds = {"umask", "chdir", "putenv", "unsetenv", "environ"}
    out = {}

    def walk(node, qual, locked):
        for ch in ast.iter_child_nodes(node):
            if isinstance(ch, ast.ClassDef):
                walk(ch, qual + ch.name + ".", locked)
            elif isinstance(ch, (ast.FunctionDef, ast.AsyncFunctionDef)):
                walk(ch, qual + ch.name + ".", False)
            else:
                here = locked or (isinstance(ch, ast.With) and any(
                    isinstance(i.context_expr, ast.Name) and i.context_expr.id.endswith("LOCK") for i in ch.items))
                if isinstance(ch, ast.Attribute) and isinstance(ch.value, ast.Name):
                    kind = None
                    if ch.value.id == "os" and ch.attr in kinds:
                        kind = "os." + ch.attr
                    elif ch.value.id == "tempfile" and ch.attr == "tempdir":
                        kind = "tempfile.tempdir"
                    if kind:
                        key = (qual[:-1], kind)
                        out[key] = out.get(key, True) and here
                walk(ch, qual, here)
    walk(ast.parse(text), "", False)
    return out


class ProcessStateTest(Base):
    """F-20261126-jth9, the class: process-state reads and writes in ``tests/helpers.py``. The one member is
    ``_umask`` (locked). Non-members: ``_fast_path_ok``, ``_in_sandbox``, ``make_repo`` and ``cached_history`` only read ``os.environ``
    (nothing in helpers.py writes it from a thread); ``GitIsolatedTestCase.setUp`` patches and pops ``os.environ``
    once per test, on the thread that runs the test, restored by its cleanup."""
    EXPECTED = {
        ("_umask", "os.umask"): True,  # member
        ("_fast_path_ok", "os.environ"): False,  # non-member: reads
        ("_in_sandbox", "os.environ"): False,  # non-member: reads (Q-RS10-1)
        ("make_repo", "os.environ"): False,  # non-member: reads
        ("cached_history", "os.environ"): False,  # non-member: reads
        ("GitIsolatedTestCase.setUp", "os.environ"): False,  # non-member: one thread per test, restored by cleanup
        ("git", "os.environ"): False,  # non-member: reads
    }

    def test_helpers_touches_process_state_only_where_listed(self):
        with open(os.path.join(REPO, "tests", "helpers.py"), encoding="utf-8") as fh:
            sites = process_state_sites(fh.read())
        self.assertEqual(sites, self.EXPECTED)

    def test_every_umask_chdir_putenv_use_is_locked(self):
        with open(os.path.join(REPO, "tests", "helpers.py"), encoding="utf-8") as fh:
            sites = process_state_sites(fh.read())
        for (fn, kind), locked in sorted(sites.items()):
            if kind != "os.environ":
                with self.subTest(fn=fn, kind=kind):
                    self.assertTrue(locked, "%s: %s is not inside a lock" % (fn, kind))

    def test_scan_teeth(self):
        text = ("import os, tempfile\nL = 1\ndef a():\n    os.umask(0)\ndef b():\n    with L_LOCK:\n        os.umask(0)\n"
                "def c():\n    os.chdir('x')\n    with M_LOCK:\n        os.chdir('y')\ndef d():\n    tempfile.tempdir = 1\n"
                "class K:\n    def m(self):\n        os.environ['A'] = '1'\n")
        self.assertEqual(process_state_sites(text), {("a", "os.umask"): False, ("b", "os.umask"): True,
                                                     ("c", "os.chdir"): False, ("d", "tempfile.tempdir"): False,
                                                     ("K.m", "os.environ"): False})


class HistorySymlinkTest(Base):
    """Rows F5/F11 (F-20261125-fiw5): symlinks inside a cached history are copied as symlinks, never followed. One test
    per member: a top-level symlink to a directory, a dangling symlink, a symlink to a directory below a directory. The
    expected tree is built with raw git in the test; the copy must equal it entry by entry."""

    def check(self, label, extra, links):
        """``extra(root)`` adds files and links to a repository; ``links`` is the hand-written ``{path: target}``."""
        def build(root):
            make_repo(root)
            extra(root)
            helpers.commit_all(root, "links")
            return {}
        dest, _ = helpers.cached_history("k-sym-" + label, self.fresh("copy-" + label), build)
        want = self.fresh("want-" + label)
        slow_build(want)
        extra(want)
        rawok(want, "add", "-A")
        rawok(want, "commit", "-q", "--allow-empty", "-m", "links")
        for rel, target in links.items():
            path = os.path.join(dest, rel)
            self.assertTrue(os.path.islink(path), rel)
            self.assertEqual(os.readlink(path), target)
            self.assertEqual(rawok(dest, "ls-files", "-s", "--", rel).split()[0], "120000")
        got_tree, want_tree = tree_state(dest), tree_state(want)
        self.assertEqual(got_tree.pop(".git/index")[:2], want_tree.pop(".git/index")[:2])
        self.assertEqual(got_tree, want_tree)
        self.assertEqual(rawok(dest, "ls-files", "-s"), rawok(want, "ls-files", "-s"))
        self.assertEqual(rawok(dest, "status", "--porcelain", "--untracked-files=all"), "")

    def test_top_level_symlink_to_a_directory(self):
        def extra(root):
            os.makedirs(os.path.join(root, "realdir"))
            with open(os.path.join(root, "realdir", "inner.txt"), "wb") as fh:
                fh.write(b"inner\n")
            os.symlink("realdir", os.path.join(root, "dirlink"))
        self.check("topdir", extra, {"dirlink": "realdir"})

    def test_dangling_symlink(self):
        def extra(root):
            os.symlink("no-such-target", os.path.join(root, "dangling"))
        self.check("dangling", extra, {"dangling": "no-such-target"})

    def test_nested_symlink_to_a_directory(self):
        def extra(root):
            os.makedirs(os.path.join(root, "a", "b"))
            with open(os.path.join(root, "a", "b", "f.txt"), "wb") as fh:
                fh.write(b"f\n")
            os.symlink("b", os.path.join(root, "a", "blink"))
            os.symlink("gone", os.path.join(root, "a", "b", "dangling"))
        self.check("nested", extra, {"a/blink": "b", "a/b/dangling": "gone"})


class OptionalLocksTest(Base):
    def test_l1_helpers_git_status_leaves_the_index_alone(self):  # L1
        root = self.stat_dirty_repo()
        before = index_state(root)
        for args in (("status", "--porcelain"), ("status", "--porcelain=v1", "--untracked-files=all"),
                     ("ls-files", "-s"), ("status",), ("log", "-1"), ("rev-parse", "HEAD")):
            with self.subTest(args):
                git(root, *args)
                self.assertEqual(index_state(root), before)

    def test_l1_teeth_a_plain_status_rewrites_the_index(self):  # L1: the fixture really is the flake's state
        root = self.stat_dirty_repo()
        before = index_state(root)
        self.assertEqual(raw(root, "status", "--porcelain")[0], 0)
        self.assertNotEqual(index_state(root)[0], before[0])

    def test_l1_explicit_env_wins(self):  # L1: a caller's env overrides the default
        root = self.stat_dirty_repo()
        before = index_state(root)
        git(root, "status", "--porcelain", env={"GIT_OPTIONAL_LOCKS": "1"})
        self.assertNotEqual(index_state(root)[0], before[0])

    def test_l1_identity_and_lc_all_unchanged(self):  # the other env entries keep their values
        root = make_repo(self.fresh("id"))
        self.assertEqual(git(root, "log", "-1", "--format=%an|%ae|%cn|%ce|%at"),
                         "Fixture Author|author@example.invalid|Fixture Committer|committer@example.invalid|"
                         "1767225600")


class Str(str):
    pass


class Dict(dict):
    pass


class ExactTypeTest(Base):
    """Rows E1-E3 (owner Q-RS4-1 (A), 2026-11-26): ``git``, ``make_repo`` and ``cached_history`` accept exact types only; a
    subclass or any other type raises a named ``TypeError`` before anything is written, git is run or a build is called.
    Per parameter: the exact types are accepted, a subclass is refused."""

    def untouched(self):
        """The patches under which a refusal must not reach git, a copy, the slow build, a template or a history."""
        box = self.sandbox()
        stack = contextlib.ExitStack()
        self.addCleanup(stack.close)
        stack.enter_context(mock.patch.object(helpers.subprocess, "run", side_effect=AssertionError("git was run")))
        stack.enter_context(mock.patch.object(helpers.shutil, "copytree", side_effect=AssertionError("a copy was made")))
        stack.enter_context(mock.patch.object(helpers, "_make_repo_slow", side_effect=AssertionError("a slow build")))
        return box, tree_state(box), tree_state(self.tmp)

    def refused(self, fn, text, *args, **kw):
        box, in_box, in_tmp = self.untouched()
        with self.assertRaises(TypeError) as cm:
            fn(*args, **kw)
        self.assertTrue(str(cm.exception).startswith(text), str(cm.exception))
        self.assertEqual((helpers._TEMPLATE_ROOT, helpers._HISTORY_ROOT, helpers._TEMPLATES, helpers._HISTORIES),
                         ([], [], {}, {}))
        self.assertEqual((tree_state(box), tree_state(self.tmp)), (in_box, in_tmp))

    # E1 git
    def test_e1_git_root(self):
        root = make_repo(self.fresh("r"))
        self.assertEqual(git(root, "rev-parse", "--is-inside-work-tree"), "true")  # exact str accepted
        for bad in (Str(root), os.fsencode(root), None, 3):
            with self.subTest(root=type(bad).__name__):
                self.refused(git, "git: root must be exactly str", bad, "status")

    def test_e1_git_args(self):
        root = make_repo(self.fresh("r"))
        self.assertEqual(git(root, "status", "--porcelain"), "")
        for bad in (Str("status"), b"status", 5, None):
            with self.subTest(arg=type(bad).__name__):
                self.refused(git, "git: argument 1 must be exactly str", root, "status", bad)

    def test_e1_git_env(self):
        root = make_repo(self.fresh("r"))
        self.assertEqual(git(root, "status", "--porcelain", env=None), "")
        self.assertEqual(git(root, "status", "--porcelain", env={"GIT_OPTIONAL_LOCKS": "1"}), "")
        for bad in (Dict(), os.environ, [], "A=1", collections.OrderedDict()):
            with self.subTest(env=type(bad).__name__):
                self.refused(git, "git: env must be exactly dict", root, "status", env=bad)

    def test_e1_git_env_contents(self):
        """F-20261128-jkth (row E1, "env: None or an exact dict whose keys and values are exact str"): one case per member
        of the class, each refused with a named TypeError before git runs (``refused`` fails the test if git is run).
        Only harmless names (no GIT_* name, no PATH or HOME) and only ``git --version`` in this test's own directory."""
        root = self.fresh("r")
        self.assertTrue(git(root, "--version", env={"CI2_X": "v", "CI2_Y": ""}).startswith("git version"))  # exact str accepted
        cases = (  # (member, env, the message the refusal starts with)
            ("key str subclass", {Str("CI2_X"): "v"}, "git: env key must be exactly str, not Str"),
            ("value str subclass", {"CI2_X": Str("v")}, "git: env value must be exactly str, not Str"),
            ("bytes value", {"CI2_X": b"v"}, "git: env value must be exactly str, not bytes"),
            ("bytes key", {b"CI2_X": "v"}, "git: env key must be exactly str, not bytes"),
            ("int key", {1: "v"}, "git: env key must be exactly str, not int"),
            ("int value", {"CI2_X": 1}, "git: env value must be exactly str, not int"),
            ("None value", {"CI2_X": None}, "git: env value must be exactly str, not NoneType"),
            ("a later entry", {"CI2_X": "v", "CI2_Y": 2}, "git: env value must be exactly str, not int"),
        )
        for member, env, text in cases:
            with self.subTest(member=member):
                self.refused(git, text, root, "--version", env=env)

    def test_e1_git_check(self):
        root = make_repo(self.fresh("r"))
        self.assertEqual(git(root, "status", "--porcelain", check=True), "")
        self.assertEqual(git(root, "rev-parse", "--verify", "nope", check=False), "")
        for bad in (1, 0, None, "yes"):
            with self.subTest(check=repr(bad)):
                self.refused(git, "git: check must be exactly bool", root, "status", check=bad)

    # E2 make_repo
    def test_e2_make_repo_tmp(self):
        make_repo(self.fresh("ok"))  # exact str accepted
        d = os.path.join(self.tmp, "bad")
        os.mkdir(d)
        for bad in (Str(d), os.fsencode(d), None, 3):
            with self.subTest(tmp=type(bad).__name__):
                self.refused(make_repo, "make_repo: tmp must be exactly str", bad)

    def test_e2_make_repo_config(self):
        make_repo(self.fresh("none"), None)
        make_repo(self.fresh("dict"), minimal_config())  # None and an exact dict accepted
        d = os.path.join(self.tmp, "bad")
        os.mkdir(d)
        for bad in (Dict(minimal_config()), collections.OrderedDict(minimal_config()), [], "x", 0):
            with self.subTest(config=type(bad).__name__):
                self.refused(make_repo, "make_repo: config must be exactly dict", d, bad)

    # E3 cached_history
    def test_e3_cached_history_dest(self):
        helpers.cached_history("k", self.fresh("ok"), lambda root: {})
        d = os.path.join(self.tmp, "bad")
        os.mkdir(d)
        built = []
        for bad in (Str(d), os.fsencode(d), None, 3):
            with self.subTest(dest=type(bad).__name__):
                self.refused(helpers.cached_history, "cached_history: dest must be exactly str", "k", bad,
                             lambda root: built.append(root))
        self.assertEqual(built, [])

    def test_e3_cached_history_build(self):
        d = os.path.join(self.tmp, "bad")
        os.mkdir(d)

        class Callable:
            def __call__(self, root):
                return {}
        helpers.cached_history("k-callable", self.fresh("ok"), Callable())  # any callable is accepted
        for bad in (None, "build", 3, [lambda root: {}]):
            with self.subTest(build=type(bad).__name__):
                self.refused(helpers.cached_history, "cached_history: build must be callable", "k", d, bad)

    def test_e3_cached_history_build_message_names_the_type(self):  # E3 (F-20261128-7i99: ci2-ch-build-msg-actual)
        """The refusal of a non-callable ``build`` names its type, never its repr; each value's repr differs from its
        type name. Texts by hand."""
        d = os.path.join(self.tmp, "bad")
        os.mkdir(d)
        for bad, text in ((None, "NoneType"), ("build", "str"), (3, "int"), ([1], "list")):
            with self.subTest(build=text):
                want = "cached_history: build must be callable, not " + text
                self.refused(helpers.cached_history, want, "k", d, bad)
                with self.assertRaises(TypeError) as cm:
                    helpers.cached_history("k", d, bad)
                self.assertEqual(str(cm.exception), want)
        self.assertEqual(os.listdir(d), [])

    def test_e3_cached_history_key(self):
        n = 0
        for good in ("k", 3, 0, None, ("a", 1, (None, "x")), (), 10 ** 4300, 10 ** 4300 - 1):  # K1: ints of 4301, 4300 digits
            n += 1
            with self.subTest(key=n):  # never repr: a 4301-digit int has no text under the int limit
                helpers.cached_history(good, self.fresh("ok%d" % n), lambda root: {})
        d = os.path.join(self.tmp, "bad")
        os.mkdir(d)
        for bad in (Str("k"), 1.5, [1], {"a": 1}, ("a", Str("b")), ("a", ["b"]), b"k", frozenset(),
                    True, False, ("a", True), ("x", (1, (False,))), ((True,),)):  # F-20261128-2srf: bool at any depth
            with self.subTest(key=repr(bad)):
                self.refused(helpers.cached_history, "cached_history: key must be built of exact", bad, d,
                             lambda root: {})

    def test_e3_bool_key_never_shares_an_int_keys_history(self):
        """F-20261128-2srf (row E3): ``True == 1`` and ``hash(True) == hash(1)``, so a bool key would be handed the
        history built for the int key (and 0 for False), at any tuple depth. Each bool form is refused with the named
        TypeError before its build runs; the int and str keys keep their own histories, each built once."""
        self.sandbox()
        for i, k in enumerate((1, 0, ("x", 1), ("x", (0,)), "1")):
            with self.subTest(key=repr(k)):
                calls = []

                def build(root, k=k):
                    calls.append(root)
                    return {"key": k}
                self.assertEqual(helpers.cached_history(k, self.fresh("first%d" % i), build)[1], {"key": k})
                self.assertEqual(helpers.cached_history(k, self.fresh("again%d" % i), build)[1], {"key": k})
                self.assertEqual(len(calls), 1)  # the second call copies
        built = []
        for i, bad in enumerate((True, False, ("x", True), ("x", (False,)))):
            with self.subTest(key=repr(bad)):
                d = self.fresh("bad%d" % i)
                with self.assertRaises(TypeError) as cm:
                    helpers.cached_history(bad, d, lambda root: built.append(root) or {"key": bad})
                self.assertEqual(str(cm.exception),
                                 "cached_history: key must be built of exact str, int, None and tuple, not %s"
                                 % type(bad).__name__)
                self.assertEqual(os.listdir(d), [])
        self.assertEqual(built, [])


class InheritedEnvTest(Base):
    """Rows G1 and G1a (owner Q-HK5-2 (a), 2026-11-26; F-20261128-bd56): F4's inherited environment, pinned by a seeded
    generated-input test over the whole class. The members (``members``): every name of the guard's set, written here by
    hand (``SHAPING``; since CI2b.8 helpers holds no such set, each of them is outside the sandbox: the slow path),
    GIT_CONFIG_KEY_n and GIT_CONFIG_VALUE_n for n = 0 and a generated n >= 1, PATH values (an absolute entry before the
    inherited PATH; F-20261128-n9fa: PATH empty, unset, relative entries only, a relative entry with the K2 code point,
    and a relative entry before the inherited PATH) and HOME values (HOME also unset; F-20261128-fwtc: HOMEs holding a
    per-user git ignore or attributes file in each file state but a FIFO, a ``.config`` that is a file, a relative
    HOME), XDG_CONFIG_HOME values (empty, holding git/ignore or git/attributes, an empty directory, missing, relative,
    K1 digits, the K2 code point),
    GIT_CONFIG_GLOBAL empty, unset and with unusual characters, GIT_CONFIG_NOSYSTEM other than "1" and unset, other GIT_*
    names, and the K1 / K2 texts (names and values of 4300 and 4301 digits, the code point U+1FAE0). Seed ``s`` draws the
    member ``s`` mod the member count and, from the second round on, up to two more of other names, each with a
    generated value. Expected decision (row G1, written here, not read from helpers): never the fast path for a SHAPING
    name or a GIT_CONFIG_KEY_ / GIT_CONFIG_VALUE_ name (checked through ``_fast_path_ok`` alone: git never runs under
    them); otherwise the fast path exactly in this test's sandbox (Q-RS10-1, option D: GIT_CONFIG_GLOBAL this test's
    ``gitconfig``, GIT_CONFIG_NOSYSTEM=1, HOME this test's ``home``, XDG_CONFIG_HOME unset, no other GIT_* name; row F2)
    and a PATH that is set and holds absolute entries only (git's lookup of an unset, empty or relative PATH is not
    part of the template key: it depends on the working directory or on the default path); the result equals a slow
    build made with raw git under the same environment, or both raise the same exception type, after which a build in
    the clean environment still equals a slow build. The seed, the drawn members and the environment are in every
    failure text."""
    SHAPING = ("GIT_DIR", "GIT_WORK_TREE", "GIT_COMMON_DIR", "GIT_OBJECT_DIRECTORY", "GIT_ALTERNATE_OBJECT_DIRECTORIES",
               "GIT_NAMESPACE", "GIT_CEILING_DIRECTORIES", "GIT_INDEX_FILE", "GIT_TEMPLATE_DIR", "GIT_DEFAULT_HASH",
               "GIT_DEFAULT_REF_FORMAT", "GIT_EXEC_PATH", "GIT_CONFIG", "GIT_CONFIG_COUNT", "GIT_CONFIG_PARAMETERS",
               "GIT_CONFIG_SYSTEM")
    ROUNDS = 2
    K2 = "\U0001fae0"  # unassigned in 3.9's Unicode, a symbol in 3.13's
    TEXTS = ("", "1", "a b", "n\nl", "t\tb", "=x=", "é", K2, "9" * 4300, "1" + "0" * 4300, "/")

    def members(self):
        """``{label: function(rng) -> {name: value, or None to unset}}``; every path a value names lies in this test's
        directory. The first word of a label is its name family: one draw never holds two members of one family."""
        odd = self.fresh("odd dir é " + self.K2 + " =x")
        self.write(odd, ".gitconfig", b"[core]\n\tautocrlf = true\n[init]\n\tdefaultBranch = other\n")
        cfg = os.path.join(odd, "global config é" + self.K2)
        self.write(odd, os.path.basename(cfg), b"[core]\n\tautocrlf = true\n")
        missing = os.path.join(self.tmp, "missing")
        # F-20261128-fwtc (row F4a): HOMEs holding a per-user git file in each state but a FIFO (git would block on it
        # in the slow build; UserGitFilesTest feeds the FIFO members), and XDG_CONFIG_HOME values
        homes = []
        for i, (name, state) in enumerate((("ignore", "regular"), ("attributes", "regular"), ("ignore", "directory"),
                                           ("attributes", "dangling"), ("ignore", "outside link"), (".config", "file"))):
            h = self.fresh("g1 home %d %s" % (i, self.K2))
            gdir = os.path.join(h, ".config", "git")
            rule = UserGitFilesTest.RULES.get(name, b"x\n")
            if state == "regular":
                self.write(gdir, name, rule)
            elif state == "directory":
                os.makedirs(os.path.join(gdir, name))
            elif state == "dangling":
                os.makedirs(gdir)
                os.symlink(os.path.join(self.tmp, "missing-g1"), os.path.join(gdir, name))
            elif state == "outside link":
                self.write(self.tmp, "g1-outside-" + name, rule)
                os.makedirs(gdir)
                os.symlink(os.path.join(self.tmp, "g1-outside-" + name), os.path.join(gdir, name))
            else:
                self.write(h, name, b"not a directory\n")
            homes.append(h)
        xdgs = []
        for i, (name, rule) in enumerate((("ignore", b"context.yml\n"), ("attributes", UserGitFilesTest.RULES["attributes"]),
                                          (None, None))):
            x = self.fresh("g1 xdg %d" % i)
            if name:
                self.write(os.path.join(x, "git"), name, rule)
            xdgs.append(x)
        xdgs += [missing, "rel-xdg", os.path.join(self.tmp, "9" * 4300), os.path.join(self.tmp, "1" + "0" * 4300),
                 os.path.join(self.tmp, "x" + self.K2)]
        texts = self.TEXTS + (odd,)
        number = lambda rng: rng.choice(("1", "7", str(rng.randint(2, 10 ** 9)), "9" * 4300, "1" + "0" * 4300))  # noqa: E731
        other = {"GIT_SOMETHING_ELSE": texts, "GIT_EDITOR": texts, "GIT_OPTIONAL_LOCKS": ("0", "1"),
                 "GIT_TERMINAL_PROMPT": ("0", "1")}
        out = {}
        for name in self.SHAPING:
            out[name] = lambda rng, name=name: {name: rng.choice(texts)}
        out.update({
            "GIT_CONFIG_KEY_0": lambda rng: {"GIT_CONFIG_KEY_0": rng.choice(("a.b", "core.autocrlf") + texts)},
            "GIT_CONFIG_KEY_n": lambda rng: {"GIT_CONFIG_KEY_" + number(rng): rng.choice(("a.b",) + texts)},
            "GIT_CONFIG_VALUE_0": lambda rng: {"GIT_CONFIG_VALUE_0": rng.choice(texts)},
            "GIT_CONFIG_VALUE_n": lambda rng: {"GIT_CONFIG_VALUE_" + number(rng): rng.choice(texts)},
            "PATH value": lambda rng: {"PATH": rng.choice((odd, missing, os.path.dirname(helpers.shutil.which("git"))))
                                       + os.pathsep + os.environ["PATH"]},
            "PATH empty": lambda rng: {"PATH": ""},  # F-20261128-n9fa: git unreachable
            "PATH unset": lambda rng: {"PATH": None},  # the exec lookup falls back to the default path
            "PATH relative": lambda rng: {"PATH": rng.choice(("bin", ".", "..", "~/bin", "rel dir é/bin", "bin:sub/bin"))},
            "PATH relative K2": lambda rng: {"PATH": "rel" + self.K2 + ":" + rng.choice(("bin", "."))},
            "PATH mixed": lambda rng: {"PATH": rng.choice(("bin", "", ".", "rel" + self.K2)) + ":" + os.environ["PATH"]},
            "HOME value": lambda rng: {"HOME": rng.choice((odd, "", missing))},
            "HOME unset": lambda rng: {"HOME": None},
            "HOME git file": lambda rng: {"HOME": rng.choice(homes)},  # F-20261128-fwtc
            "HOME relative": lambda rng: {"HOME": rng.choice(("rel-home", "."))},
            "XDG_CONFIG_HOME value": lambda rng: {"XDG_CONFIG_HOME": rng.choice(xdgs)},
            "XDG_CONFIG_HOME empty": lambda rng: {"XDG_CONFIG_HOME": ""},
            "GIT_CONFIG_GLOBAL empty": lambda rng: {"GIT_CONFIG_GLOBAL": ""},
            "GIT_CONFIG_GLOBAL unset": lambda rng: {"GIT_CONFIG_GLOBAL": None},
            "GIT_CONFIG_GLOBAL unusual": lambda rng: {"GIT_CONFIG_GLOBAL": rng.choice((cfg, missing + " \n" + self.K2,
                                                                                         " /dev/null", "/dev/null "))},
            "GIT_CONFIG_NOSYSTEM other": lambda rng: {"GIT_CONFIG_NOSYSTEM": rng.choice(("0", "", "true", "yes"))},
            "GIT_CONFIG_NOSYSTEM unset": lambda rng: {"GIT_CONFIG_NOSYSTEM": None},
            "GIT_other name": lambda rng: (lambda n: {n: rng.choice(other[n])})(rng.choice(sorted(other))),
            "K1 GIT_CONFIG_KEY_ of 4301 digits": lambda rng: {"GIT_CONFIG_KEY_" + "1" + "0" * 4300: "a.b"},
            "K1 GIT_CONFIG_VALUE_ of 4300 digits": lambda rng: {"GIT_CONFIG_VALUE_" + "9" * 4300: "c"},
            "K1 GIT_ name of 4300 digits": lambda rng: {"GIT_" + "9" * 4300: rng.choice(("x", "9" * 4300))},
            "K1 GIT_ value of 4301 digits": lambda rng: {"GIT_CI2_K1": "1" + "0" * 4300},
            "K2 GIT_ value": lambda rng: {"GIT_CI2_K2": "a" + self.K2},
            "K2 GIT_DIR value": lambda rng: {"GIT_DIR": os.path.join(odd, self.K2)},
        })
        return out

    def draw(self, seed, members):
        """``(labels, environment)`` for ``seed``: a function of the seed (and of this test's directory) only."""
        rng = random.Random(seed)
        labels = sorted(members)
        chosen = [labels[seed % len(labels)]]
        if seed >= len(labels):
            for label in rng.sample(labels, rng.randint(0, 2)):
                if label.split()[0] not in {c.split()[0] for c in chosen}:
                    chosen.append(label)
        env = {}
        for label in chosen:
            env.update(members[label](rng))
        return chosen, env

    def expected_fast(self):
        """Row G1 by hand, on the environment as it now is: ``(moved, fast)``. Q-RS10-1 (option D): fast exactly in
        this test's sandbox (the two GIT_CONFIG_ names alone among GIT_* names, GIT_CONFIG_GLOBAL this test's
        ``gitconfig``, GIT_CONFIG_NOSYSTEM ``1``, HOME this test's ``home``, XDG_CONFIG_HOME absent) under a PATH of
        absolute entries."""
        present = {k for k in os.environ if k.startswith("GIT_")}
        moved = any(k in self.SHAPING or k.startswith("GIT_CONFIG_KEY_") or k.startswith("GIT_CONFIG_VALUE_")
                    for k in present)
        sandbox = (present == {"GIT_CONFIG_GLOBAL", "GIT_CONFIG_NOSYSTEM"} and "XDG_CONFIG_HOME" not in os.environ
                   and os.environ.get("GIT_CONFIG_GLOBAL") == self.tmp + "/gitconfig"
                   and os.environ.get("GIT_CONFIG_NOSYSTEM") == "1" and os.environ.get("HOME") == self.tmp + "/home")
        path = os.environ.get("PATH")  # F-20261128-n9fa: unset, empty or any relative entry: the lookup is not in the key
        absolute = path is not None and all(p.startswith("/") for p in path.split(":"))
        return moved, not moved and sandbox and absolute

    @staticmethod
    def outcome(fn):
        """``("ok", None)`` or ``("err", the exception's exact type)`` of ``fn()``."""
        try:
            fn()
        except Exception as e:  # noqa: BLE001 -- row G1 compares the failure types of the two paths
            return "err", type(e)
        return "ok", None

    def test_g1_generated_environments_equal_a_slow_build(self):
        members = self.members()
        seeds = range(self.ROUNDS * len(members))
        drawn, guarded, built, decisions = (collections.Counter() for _ in range(4))
        for seed in seeds:
            labels, env = self.draw(seed, members)
            where = "seed %d, members %r, environment %r" % (seed, labels, env)
            drawn.update(labels)
            got = None
            with self.subTest(seed=seed), mock.patch.dict(os.environ, {k: v for k, v in env.items() if v is not None}):
                for k in [k for k, v in env.items() if v is None]:
                    os.environ.pop(k, None)
                moved, fast = self.expected_fast()
                decisions["fast" if fast else "slow"] += 1
                a = self.fresh("a%d" % seed)
                self.assertEqual(helpers._fast_path_ok(a, helpers._template_root()), fast, where)
                if moved:  # a name that moves or reshapes a repository: the decision is all, git is never run under it
                    guarded.update(labels)
                    continue
                built.update(labels)
                if fast:
                    with mock.patch.object(helpers.shutil, "copytree", wraps=helpers.shutil.copytree) as copied:
                        got = self.outcome(lambda: make_repo(a))
                    self.assertTrue(got[0] == "err" or copied.call_count > 0, where)
                else:
                    with self.no_copy(), git_guard.unguarded():  # the drawn names are the input of this row (L2.1a-RT)
                        got = self.outcome(lambda: make_repo(a))
                b = self.fresh("b%d" % seed)
                with git_guard.unguarded():
                    want = self.outcome(lambda: slow_build(b))
                self.assertEqual(got, want, where)  # both end the same: the same failure type, or both built
                if got[0] == "ok":
                    self.assertEqual(facts(a), facts(b), where)
            if got is not None and got[0] == "err":  # a later build in the clean environment still succeeds and equals a slow build
                with self.subTest(seed=seed, after="clean"):
                    self.assertEqual(facts(make_repo(self.fresh("c%d" % seed))), facts(slow_build(self.fresh("d%d" % seed))),
                                     where)
        moving = [m for m in members if m in self.SHAPING or m.startswith(("GIT_CONFIG_KEY", "GIT_CONFIG_VALUE", "K1 GIT_CONFIG"))
                  or m == "K2 GIT_DIR value"]
        self.assertEqual(sorted(drawn), sorted(members))  # every member is drawn
        self.assertEqual(sorted(m for m in moving if guarded[m] == 0), [])  # each moving member reaches the decision
        self.assertEqual(sorted(m for m in members if m not in moving and built[m] == 0), [])  # each other one a build
        self.assertGreater(decisions["slow"], 0)
        self.assertGreater(decisions["fast"], 0)

    def unset_path(self):
        p = mock.patch.dict(os.environ)
        p.start()
        self.addCleanup(p.stop)
        os.environ.pop("PATH")

    def test_g1_path_unset_then_empty_end_as_their_slow_builds(self):  # G1: unset and empty PATH read the same ""
        self.sandbox()
        self.unset_path()
        self.assertEqual(facts(make_repo(self.fresh("unset"))), facts(slow_build(self.fresh("unset-slow"))))
        os.environ["PATH"] = ""
        got = self.outcome(lambda: make_repo(self.fresh("empty")))
        self.assertEqual(got, ("err", FileNotFoundError))  # git is not reachable: no copy of the unset-PATH template
        self.assertEqual(got, self.outcome(lambda: slow_build(self.fresh("empty-slow"))))

    def test_g1_cached_history_under_a_path_not_in_the_key_builds_in_place(self):  # G1, the cached_history member
        for label, value in (("empty", ""), ("unset", None), ("relative", "bin"), ("relative K2", "rel" + self.K2),
                             ("mixed", "bin:" + os.environ["PATH"]), ("empty entry", ":" + os.environ["PATH"])):
            with self.subTest(label), mock.patch.dict(os.environ):
                self.sandbox()
                if value is None:
                    os.environ.pop("PATH")
                else:
                    os.environ["PATH"] = value
                calls = []

                def build(root):
                    calls.append(root)
                    return {"n": len(calls)}
                dest = self.fresh("dest " + label)
                self.assertEqual(helpers.cached_history(("g1", label), dest, build), (dest, {"n": 1}))
                self.assertEqual(calls, [dest])  # the slow path: the build ran on dest itself
                self.assertEqual(helpers._HISTORIES, {})

    def test_g1_the_draw_is_a_function_of_the_seed(self):
        members = self.members()
        seeds = range(self.ROUNDS * len(members))
        self.assertEqual([self.draw(s, members) for s in seeds], [self.draw(s, members) for s in seeds])
        self.assertGreater(len({repr(self.draw(s, members)) for s in seeds}), len(members))


class PrivateRootRemoveTest(Base):
    """F-20261128-g8fj (rows F7, H7): the exit handler ``_private_root`` registers removes the whole root even where a
    test left a read-only directory holding a file (``rmtree`` alone cannot unlink inside it: its ``onerror`` handler
    makes the directory writable and retries). Run through the production function on a root inside this test's
    sandbox (``tempfile.tempdir`` is the box), with the exit handler captured instead of registered."""

    def test_f7_a_read_only_directory_with_a_file_is_removed_at_exit(self):
        box = self.sandbox()
        exits = []
        with mock.patch.object(helpers, "atexit", types.SimpleNamespace(register=exits.append)):
            root = helpers._private_root([], "sd-remove-")
        self.assertEqual(os.path.dirname(self.inside(root)), box)
        ro = os.path.join(root, "ro")
        self.write(ro, "f", b"x\n")
        os.chmod(ro, 0o500)
        self.addCleanup(lambda: os.path.isdir(ro) and os.chmod(ro, 0o700))  # before this test's directory is removed
        self.assertEqual(len(exits), 1)
        exits[0]()
        self.assertFalse(os.path.lexists(root))


@contextlib.contextmanager
def fed(fifos):
    """While the body runs, each FIFO in ``fifos`` is opened for writing and closed again and again, so a git that opens
    one for reading reads an empty file instead of blocking; at the end each writer is released by a non-blocking read
    open of its FIFO. Only the test's own threads open the FIFOs."""
    stop = threading.Event()

    def feed(p):
        while not stop.is_set():
            os.close(os.open(p, os.O_WRONLY))
    threads = [threading.Thread(target=feed, args=(p,), daemon=True) for p in fifos]
    for t in threads:
        t.start()
    try:
        yield
    finally:
        stop.set()
        for p, t in zip(fifos, threads):
            for _ in range(200):
                if not t.is_alive():
                    break
                os.close(os.open(p, os.O_RDONLY | os.O_NONBLOCK))
                t.join(0.05)


class UserGitFilesTest(Base):
    """Row F4a (F-20261128-fwtc): git reads core.excludesFile and core.attributesFile from their default places,
    ``$XDG_CONFIG_HOME/git/ignore`` and ``.../attributes`` when XDG_CONFIG_HOME is set and not empty, else
    ``$HOME/.config/git/ignore`` and ``.../attributes``, whatever GIT_CONFIG_GLOBAL says; neither file is in a template or
    history key. Expected (written here): both fast paths are refused when XDG_CONFIG_HOME is set (any value, empty
    included), when HOME is set but not absolute, and when ``$HOME/.config/git/ignore`` or ``$HOME/.config/git/attributes``
    is anything but absent (a regular file, a directory, a symlink to inside or outside, a dangling symlink, a FIFO; a
    ``.config`` that is not a directory cannot be told absent either); the helpers never open those files. Each member
    compares ``make_repo``'s result with a slow build made with raw git under the same environment (the same failure
    type, or equal facts), checks that no copy is made and that ``cached_history`` builds on ``dest`` itself. A template
    is first built under the clean environment, so a fast path taken would copy it. Every path lies in this test's
    sandbox: HOME and XDG_CONFIG_HOME point into it. Since Q-RS10-1 (option D) each member is refused by the sandbox
    identity (another HOME, XDG_CONFIG_HOME set; a file in the sandbox's own HOME is SandboxTest's F2 member)."""
    RULES = {"ignore": b".strict-delivery/\n", "attributes": b"*.yml working-tree-encoding=UTF-16LE\n"}
    STATES = ("regular", "directory", "symlink to inside", "symlink to outside", "dangling symlink", "fifo")
    K2 = "\U0001fae0"  # unassigned in 3.9's Unicode, a symbol in 3.13's

    def setUp(self):
        super().setUp()
        self.sandbox()
        make_repo(self.fresh("warm"))  # the template a wrongly taken fast path would copy
        self.assertEqual(len(helpers._TEMPLATES), 1)

    def place(self, path, name, state, label):
        """Make ``path`` (git's file ``name``, ``ignore`` or ``attributes``) in ``state``; returns the FIFOs made."""
        os.makedirs(os.path.dirname(path), exist_ok=True)
        rule = self.RULES[name]
        if state == "regular":
            self.write(os.path.dirname(path), name, rule)
        elif state == "directory":
            os.mkdir(path)
        elif state == "symlink to inside":
            self.write(os.path.dirname(path), "real-" + name, rule)
            os.symlink("real-" + name, path)
        elif state == "symlink to outside":
            target = os.path.join(self.fresh("outside-" + label), name)
            self.write(os.path.dirname(target), name, rule)
            os.symlink(target, path)
        elif state == "dangling symlink":
            os.symlink(os.path.join(self.tmp, "missing-" + label), path)
        else:
            os.mkfifo(path)
            return [path]
        return []

    @contextlib.contextmanager
    def never_opened(self, paths):
        """Fails the test if this thread opens one of ``paths`` (by ``open`` or ``os.open``) while the body runs."""
        me, real_open, real_os_open = threading.get_ident(), open, os.open
        bad = {os.path.abspath(p) for p in paths}

        def check(p):
            if threading.get_ident() == me and type(p) in (str, bytes) and os.path.abspath(os.fsdecode(p)) in bad:
                raise AssertionError("a per-user git file was opened: %r" % (p,))

        def guarded_open(f, *a, **k):
            check(f)
            return real_open(f, *a, **k)

        def guarded_os_open(f, *a, **k):
            check(f)
            return real_os_open(f, *a, **k)
        with mock.patch("builtins.open", side_effect=guarded_open), mock.patch.object(os, "open", side_effect=guarded_os_open):
            yield

    def check(self, label, env, files=(), fifos=()):
        """Under ``env`` (its state already made): never a fast path, the result equal to a raw-git slow build, the
        ``files`` never opened by the helpers."""
        where = "member %r, environment %r" % (label, env)
        with mock.patch.dict(os.environ, env):
            a = self.fresh("a-" + label)
            self.assertEqual(helpers.watched(lambda: helpers._fast_path_ok(a, helpers._template_root())), ("ok", False),
                             where)  # watched: an open of a FIFO by name would block and fail here by name
            with fed(list(fifos)):
                with self.no_copy(), self.never_opened(files), git_guard.unguarded():  # XDG_CONFIG_HOME is the input (L2.1a-RT)
                    got = InheritedEnvTest.outcome(lambda: make_repo(a))
                b = self.fresh("b-" + label)
                with git_guard.unguarded():
                    want = InheritedEnvTest.outcome(lambda: slow_build(b))
                self.assertEqual(got, want, where)
                if got[0] == "ok":
                    self.assertEqual(facts(a), facts(b), where)
            calls, dest, before = [], self.fresh("h-" + label), dict(helpers._HISTORIES)
            with self.never_opened(files):
                self.assertEqual(helpers.cached_history(("f4a", label), dest, lambda root: calls.append(root) or {}),
                                 (dest, {}), where)
            self.assertEqual((calls, helpers._HISTORIES), ([dest], before), where)  # built on dest itself
        self.assertEqual(len(helpers._TEMPLATES), 1, where)

    def each_state(self, name, env_for):
        """One sub-test per file state of git's file ``name`` in the directory ``env_for(label)`` returns."""
        for state in self.STATES:
            label = "%s %s %s" % (env_for.__name__, name, state)
            with self.subTest(state=state):
                base, env = env_for(label)
                path = os.path.join(base, name)
                fifos = self.place(path, name, state, label.replace(" ", "-"))
                self.check(label, env, files=[path], fifos=fifos)

    def home(self, label):
        h = self.fresh("home-" + label.replace(" ", "-"))
        return os.path.join(h, ".config", "git"), {"HOME": h}

    def xdg(self, label):
        x = self.fresh("xdg-" + label.replace(" ", "-"))
        return os.path.join(x, "git"), {"XDG_CONFIG_HOME": x}

    def test_f4a_home_ignore(self):
        self.each_state("ignore", self.home)

    def test_f4a_home_attributes(self):
        self.each_state("attributes", self.home)

    def test_f4a_xdg_config_home_ignore(self):
        self.each_state("ignore", self.xdg)

    def test_f4a_xdg_config_home_attributes(self):
        self.each_state("attributes", self.xdg)

    def test_f4a_xdg_config_home_set_but_empty(self):
        self.check("xdg empty", {"XDG_CONFIG_HOME": ""})
        base, env = self.home("xdg empty with home ignore")  # git falls back to HOME's file under an empty value
        self.place(os.path.join(base, "ignore"), "ignore", "regular", "xe")
        self.check("xdg empty with home ignore", dict(env, XDG_CONFIG_HOME=""), files=[os.path.join(base, "ignore")])

    def test_f4a_xdg_config_home_set_without_files(self):
        for label, value in (("empty dir", self.fresh("xdg-none")), ("missing", os.path.join(self.tmp, "xdg-missing")),
                             ("relative", "rel-xdg"), ("K1 4300 digits", os.path.join(self.tmp, "9" * 4300)),
                             ("K1 4301 digits", os.path.join(self.tmp, "1" + "0" * 4300)),
                             ("K2", os.path.join(self.tmp, "x" + self.K2))):
            with self.subTest(label):
                self.check("xdg " + label, {"XDG_CONFIG_HOME": value})

    def test_f4a_home_config_is_not_a_directory(self):  # lstat fails with ENOTDIR: not known absent, refused
        h = self.fresh("home-file-config")
        self.write(h, ".config", b"not a directory\n")
        self.check("home .config file", {"HOME": h})

    def test_f4a_home_not_absolute(self):  # git would read the file relative to the repository, not to this process
        for value in ("", "rel-home"):
            with self.subTest(home=value):
                self.check("home %r" % value, {"HOME": value})

    def test_f4a_k2_code_point_in_home(self):
        h = self.fresh("home " + self.K2)
        self.place(os.path.join(h, ".config", "git", "ignore"), "ignore", "regular", "k2")
        self.check("home K2", {"HOME": h}, files=[os.path.join(h, ".config", "git", "ignore")])

    def test_f4a_non_utf8_name_in_home(self):  # skipped where the file system refuses the name
        h = os.path.join(self.tmp, os.fsdecode(b"home-\xff"))
        try:
            os.mkdir(h)
        except OSError as e:
            self.skipTest("the file system refuses a non-UTF-8 name: %s" % e)
        self.place(os.path.join(h, ".config", "git", "ignore"), "ignore", "regular", "nu")
        self.check("home non-UTF-8", {"HOME": h}, files=[os.path.join(h, ".config", "git", "ignore")])

    def test_f4a_absent_files_keep_the_fast_path(self):  # the replaced code's invariant: nothing to read, a copy
        a = self.fresh("fast-private")  # the sandbox's own HOME, untouched: the fast path
        self.assertTrue(helpers._fast_path_ok(a, helpers._template_root()))
        with mock.patch.object(helpers.shutil, "copytree", wraps=helpers.shutil.copytree) as copied:
            make_repo(a)
        self.assertGreater(copied.call_count, 0)
        self.assertEqual(facts(a), facts(slow_build(self.fresh("slow-private"))))

    def test_f4a_another_home_without_files_is_outside_the_sandbox(self):  # Q-RS10-1: HOME is part of the identity
        h1 = self.fresh("home-git-dir-only")
        os.makedirs(os.path.join(h1, ".config", "git"))
        h2 = self.fresh("home-git-config-only")
        self.write(os.path.join(h2, ".config", "git"), "config", b"[core]\n\tautocrlf = true\n")
        for label, home in (("git dir only", h1), ("config only", h2), ("empty", self.fresh("home-empty")),
                            ("missing", os.path.join(self.tmp, "home-missing"))):
            with self.subTest(label):
                self.check("other home " + label, {"HOME": home})
        with mock.patch.dict(os.environ):
            os.environ.pop("HOME")
            self.check("home unset", {})


class SurvivorTest(Base):
    """F-20261128-7i99: the CI2.py ids that SURVIVED on CI, each killed here through ``make_repo`` or ``cached_history``
    with its expected value written by hand from its table row (F2, F3, F6, F7, F11, G1, H5, H7). Every path lies in
    this test's own sandbox (row S1). ``git_inits`` counts the builds: the slow path is ``git init`` plus the commit."""

    def counting(self):
        calls = []

        def build(root):
            calls.append(root)
            return history_build(root)
        return calls, build

    def test_f2_f11_a_git_environment_outside_the_sandbox_is_never_a_key(self):
        """Rows F2, F11 (Q-RS10-1, option D: the GIT_* environment left the keys): an extra GIT_* name, in either order
        or with another value, is outside the sandbox, so every call builds in place and no template or history is
        made. Builds by hand: 1, 1, 1, for both helpers."""
        self.sandbox()
        calls, build = self.counting()
        steps = (("A then B", (("GIT_CI2_A", "1"), ("GIT_CI2_B", "1"))),
                 ("B then A", (("GIT_CI2_B", "1"), ("GIT_CI2_A", "1"))),
                 ("A changed", (("GIT_CI2_B", "1"), ("GIT_CI2_A", "2"))))
        got = []
        for i, (label, pairs) in enumerate(steps):
            with mock.patch.dict(os.environ):
                for name, value in pairs:
                    os.environ.pop(name, None)
                for name, value in pairs:
                    os.environ[name] = value
                self.assertEqual([k for k in os.environ if k.startswith("GIT_CI2_")], [n for n, _ in pairs], label)
                before = len(calls)
                with mock.patch.object(helpers.subprocess, "run", wraps=subprocess.run) as run:
                    a = make_repo(self.fresh("r%d" % i))
                got.append((label, len(git_inits(run)), None))
                helpers.cached_history("k-env", self.fresh("h%d" % i), build)
                got[-1] = (label, got[-1][1], len(calls) - before)
                self.assertEqual(facts(a), facts(slow_build(self.fresh("s%d" % i))), label)
        self.assertEqual(got, [("A then B", 1, 1), ("B then A", 1, 1), ("A changed", 1, 1)])
        self.assertEqual((helpers._TEMPLATES, helpers._HISTORIES), ({}, {}))

    def test_f3_the_slow_path_commits_the_callers_config(self):  # F3 (ci2-make-repo-slow-config)
        other = {"schema": "config/2", "framework_version": "1.2.3", "profile": "light"}
        text = "schema: config/2\nframework_version: 1.2.3\nprofile: light\n"  # by hand
        a, b = self.fresh("a"), self.fresh("b")
        for d in (a, b):
            self.write(d, "keep.txt", b"k\n")
        with self.no_copy():
            make_repo(a, other)
        self.assertEqual(facts(a), facts(slow_build(b, text)))
        with open(os.path.join(a, ".strict-delivery", "config.yml"), "rb") as fh:
            self.assertEqual(fh.read(), text.encode())

    def test_g1_an_oserror_of_the_probes_ends_as_the_slow_path(self):  # G1 (ci2-fast-path-oserror-class)
        """An empty tmp this process cannot list: ``os.listdir`` raises PermissionError inside the fast path's probes.
        Fast and slow end the same: ``make_repo`` fails as a raw-git build there fails (git cannot enter it), and
        ``cached_history`` runs the build on ``dest`` itself."""
        self.sandbox()
        a, b, h = self.fresh("a"), self.fresh("b"), self.fresh("h")
        for d in (a, b, h):
            os.chmod(d, 0)
            self.addCleanup(os.chmod, d, 0o700)
        try:
            os.listdir(a)
        except PermissionError:
            pass
        else:
            self.skipTest("this process lists a mode 0 directory (root): no OSError to probe")
        got = InheritedEnvTest.outcome(lambda: make_repo(a))
        self.assertEqual(got, InheritedEnvTest.outcome(lambda: slow_build(b)))
        self.assertEqual(got, ("err", AssertionError))  # rawok's and helpers.git's failure type
        built = []
        self.assertEqual(helpers.cached_history("k-g1", h, lambda root: built.append(root) or {"x": 1}), (h, {"x": 1}))
        self.assertEqual(built, [h])

    def test_h5_a_sibling_sharing_a_roots_name_is_not_an_overlap(self):  # H5 (ci2-overlaps-below-prefix)
        """Pair-matrix relation "sibling whose name has the root's name as a prefix", exact and case-folded, for both
        roots and both guards: accepted (not equal, not below, not above), each result equal to a direct build."""
        self.sandbox()
        make_repo(self.fresh("warm"))
        helpers.cached_history("k-warm", self.fresh("warm2"), lambda root: {})
        roots = {"template": helpers._TEMPLATE_ROOT[0], "history": helpers._HISTORY_ROOT[0]}
        want = facts(slow_build(self.fresh("slow")))
        for rname in sorted(roots):
            root = roots[rname]
            for guard in ("make_repo", "cached_history"):
                for spelling in ("exact", "folded"):
                    name = os.path.basename(root) + "-" + guard + "-" + spelling  # apart on a case-insensitive system
                    path = os.path.join(os.path.dirname(root), name if spelling == "exact" else name.upper())
                    with self.subTest(root=rname, guard=guard, spelling=spelling):
                        self.assertTrue(path.casefold().startswith(root.casefold()), path)
                        os.mkdir(self.inside(path))
                        if guard == "make_repo":
                            self.assertEqual(facts(make_repo(self.inside(path))), want)
                        else:
                            calls, build = self.counting()
                            self.assertEqual(helpers.cached_history(("sib", rname, spelling), self.inside(path), build)[0],
                                             path)
                            self.assertEqual(len(calls), 1)
                            self.assertEqual(rawok(path, "rev-list", "--count", "HEAD"), "3")

    def test_f7_h7_a_tempdir_reached_through_a_link_keeps_the_real_roots(self):  # ci2-private-root-realpath-dropped
        """Rows F6, F7, H7: the private roots are real paths, made once. ``tempfile.tempdir`` is a link inside this
        test's sandbox; after the roots are made the link is pointed at another empty directory. Expected by hand:
        the second ``make_repo`` copies the first template (one ``git init`` in all), the second ``cached_history``
        copies the first history (one build), and the exit functions remove both roots from the first directory,
        leaving both directories empty."""
        self.sandbox()
        first, other = self.fresh("tmp-a"), self.fresh("tmp-b")
        link, swap = os.path.join(self.tmp, "tmp-link"), os.path.join(self.tmp, "tmp-swap")
        os.symlink(first, link)
        os.symlink(other, swap)
        exits = []
        calls, build = self.counting()
        with mock.patch.object(tempfile, "tempdir", link), \
                mock.patch.object(helpers, "atexit", types.SimpleNamespace(register=exits.append)), \
                mock.patch.object(helpers.subprocess, "run", wraps=subprocess.run) as run:
            make_repo(self.fresh("r1"))
            helpers.cached_history("k-link", self.fresh("h1"), build)
            os.replace(swap, link)  # the link now points at the other directory
            second = make_repo(self.fresh("r2"))
            dest, _ = helpers.cached_history("k-link", self.fresh("h2"), build)
        self.assertEqual((len(git_inits(run)), len(calls)), (1, 1))
        self.assertEqual(facts(second), facts(slow_build(self.fresh("slow"))))
        self.assertEqual(rawok(dest, "rev-list", "--count", "HEAD"), "3")
        self.assertEqual(len(exits), 2)
        for fn in exits:
            fn()
        self.assertEqual((os.listdir(first), os.listdir(other)), ([], []))

    def test_f6_two_threads_making_the_first_repository_of_one_key_build_it_once(self):  # F6 (ci2-template-lock-null)
        """Two threads call ``make_repo`` at once for the first repository of one key. The first ``git init`` waits up
        to three seconds for a second one; expected by hand: one ``git init`` (the template), both results equal to a
        raw-git build, one template."""
        self.sandbox()
        targets = [self.fresh("t0"), self.fresh("t1")]
        real_run, second, inits, lock = subprocess.run, threading.Event(), [], threading.Lock()

        def run(argv, *a, **k):
            if argv[:2] == ["git", "-C"] and argv[3:4] == ["init"]:
                with lock:
                    inits.append(argv[2])
                    n = len(inits)
                if n == 1:
                    second.wait(3)
                else:
                    second.set()
            return real_run(argv, *a, **k)
        gate, results = threading.Barrier(2), {}

        def work(i):
            gate.wait(10)
            try:
                results[i] = ("ok", make_repo(self.inside(targets[i])))
            except Exception as e:  # noqa: BLE001 -- reported below
                results[i] = ("err", repr(e))
        with mock.patch.object(helpers.subprocess, "run", side_effect=run):
            threads = [threading.Thread(target=work, args=(i,)) for i in (0, 1)]
            for t in threads:
                t.start()
            for t in threads:
                t.join(120)
        self.assertEqual((results, len(inits), len(helpers._TEMPLATES)),
                         ({0: ("ok", targets[0]), 1: ("ok", targets[1])}, 1, 1))
        want = facts(slow_build(self.fresh("slow")))
        self.assertEqual([facts(t) for t in targets], [want, want])


class FastPathProbeTest(Base):
    """Diagnostic for PR #50 (F-20261128-7i99, F-20261128-w5wd), kept by CI2b.8: writes one line to stderr, shown in
    each CI job log, saying whether ``make_repo``'s fast path is taken in that cell and the three things it depends on
    (``_in_sandbox``, a PATH of absolute entries, the template's file system). ``taken`` comes from behaviour: two
    ``make_repo`` calls on fresh empty sandboxed directories under one config, taken when ``_TEMPLATES`` grew by
    exactly one (it stays empty on the slow path); ``outer_xdg`` is the environment at import. It fails when the line
    is malformed, when ``taken`` disagrees with the three, or when the test is not in its sandbox (Q-RS10-1)."""
    LINE = re.compile(r"CI2-FASTPATH platform=\S+ python=\d+\.\d+ taken=(True|False) outer_xdg=(set|unset) "
                      r"in_sandbox=(True|False) path_relative=\[.*\] same_dev=(True|False)")

    def test_print_fast_path_verdict(self):
        self.sandbox()
        root = helpers._template_root()
        a, b = self.fresh("a"), self.fresh("b")
        env = os.environ
        inside = helpers._in_sandbox()
        relative = [p for p in env.get("PATH", "").split(os.pathsep) if not os.path.isabs(p)]
        if "PATH" not in env:
            relative = ["<PATH unset>"]
        same_dev = os.stat(a).st_dev == os.stat(root).st_dev
        before = len(helpers._TEMPLATES)
        make_repo(a)
        make_repo(b)
        taken = len(helpers._TEMPLATES) - before == 1
        line = ("CI2-FASTPATH platform=%s python=%d.%d taken=%s outer_xdg=%s in_sandbox=%s path_relative=%r "
                "same_dev=%s" % (sys.platform, sys.version_info[0], sys.version_info[1], taken,
                                 "set" if OUTER_XDG else "unset", inside, relative, same_dev))
        sys.stderr.write("\n" + line + "\n")
        sys.stderr.flush()
        self.assertRegex(line, self.LINE)
        self.assertEqual(taken, inside and not relative and same_dev, line)
        self.assertTrue(inside, line)  # Q-RS10-1: every GitIsolatedTestCase test runs in its sandbox


class _XdgPlain(GitIsolatedTestCase):
    """Inner test of ``XdgIsolationTest``: a plain GitIsolatedTestCase (not ``Base``), so the removal is the helper's.
    It has no ``test`` method (the loader never collects it); it is run by name, ``body``."""

    def body(self):
        self.report["environment"] = {n: os.environ.get(n) for n in ("XDG_CONFIG_HOME", "GIT_CONFIG_NOSYSTEM",
                                                                       "GIT_CONFIG_GLOBAL") + helpers.CLEARED_ENV}
        if self.report["environment"]["GIT_CONFIG_GLOBAL"] == os.path.join(self.tmp, "gitconfig"):
            self.report["environment"]["GIT_CONFIG_GLOBAL"] = "<self.tmp>/gitconfig"
        self.report["home"] = os.environ.get("HOME") == os.path.join(self.tmp, "home")


def git_inits(run):
    """The directories ``git -C <dir> init`` ran in, from the calls of a ``mock`` wrapping ``helpers.subprocess.run``."""
    return [c[0][0][2] for c in run.call_args_list if c[0][0][:2] == ["git", "-C"] and c[0][0][3:4] == ["init"]]


class _XdgInner(Base):
    """Inner test of ``XdgIsolationTest``, run by name (``body``): records what the test body sees, the fast-path
    observables (one ``git init`` for two ``make_repo`` calls, in a template directory of the template root, never in
    a target; the history build runs once, inside the history root) and the F1 equality with raw-git builds made here."""

    def body(self):
        r = self.report
        r["xdg in body"] = "XDG_CONFIG_HOME" in os.environ
        self.sandbox()
        with mock.patch.object(helpers.subprocess, "run", wraps=subprocess.run) as run:
            a = make_repo(self.fresh("a"))
            b = make_repo(self.fresh("b"))
        r["slow builds"] = [os.path.dirname(d) == helpers._TEMPLATE_ROOT[0] for d in git_inits(run)]
        want = facts(slow_build(self.fresh("slow")))
        r["make_repo equal"] = (facts(a) == want, facts(b) == want)
        calls = []

        def build(root):
            calls.append(root)
            return history_build(root)
        h1 = helpers.cached_history("w5wd", self.fresh("h1"), build)
        h2 = helpers.cached_history("w5wd", self.fresh("h2"), build)
        r["history builds"] = [os.path.dirname(p) == helpers._HISTORY_ROOT[0] for p in calls]
        direct = self.fresh("direct")
        dfacts = history_build(direct)
        r["history equal"] = (h1[1] == dfacts, h2[1] == dfacts, facts(h1[0]) == facts(direct),
                              facts(h2[0]) == facts(direct))


class XdgIsolationTest(Base):
    """F-20261128-w5wd (rows W1, W3, F1): an XDG_CONFIG_HOME inherited from outside (the CI runner exports one) is
    absent inside every GitIsolatedTestCase test, so ``make_repo`` and ``cached_history`` take their fast paths there,
    each result equal to a raw-git build; the outer value, or its absence, is back after the test. Each W1 value is set
    around an inner test (``_XdgInner``, ``_XdgPlain``) run with a ``unittest`` result object. Expected values by hand:
    the template built once, from a directory of the template root; the history built once, in the history root."""
    EXPECTED = {"xdg in body": False, "slow builds": [True], "make_repo equal": (True, True),
                "history builds": [True], "history equal": (True, True, True, True)}

    def values(self):
        full = self.fresh("xdg-full")
        self.write(os.path.join(full, "git"), "ignore", UserGitFilesTest.RULES["ignore"])
        self.write(os.path.join(full, "git"), "attributes", UserGitFilesTest.RULES["attributes"])
        return (("unset", None), ("empty", ""), ("holding git/ignore and git/attributes", full),
                ("empty directory", self.fresh("xdg-none")), ("missing", os.path.join(self.tmp, "xdg-missing")),
                ("relative", "rel-xdg"))

    def run_inner(self, cls, label, value, extra=None):
        with mock.patch.dict(os.environ, extra or {}):
            if value is None:
                os.environ.pop("XDG_CONFIG_HOME", None)
            else:
                os.environ["XDG_CONFIG_HOME"] = value
            inner = cls("body")
            inner.report = {}
            result = unittest.TestResult()
            inner.run(result)
            problems = [text for _, text in result.errors + result.failures]
            self.assertEqual(("XDG_CONFIG_HOME" in os.environ, os.environ.get("XDG_CONFIG_HOME")),
                             (value is not None, value), label)  # the outer value, or its absence, is back
            for name, v in (extra or {}).items():
                self.assertEqual(os.environ.get(name), v, label)
        return inner.report, problems

    def test_w1_inherited_xdg_config_home_is_absent_and_both_fast_paths_run(self):
        for label, value in self.values():
            with self.subTest(label):
                self.assertEqual(self.run_inner(_XdgInner, label, value), (self.EXPECTED, []), label)

    def test_w3_the_other_isolated_names_are_unchanged(self):
        outer = {"GIT_CONFIG_NOSYSTEM": "0", "GIT_CONFIG_GLOBAL": os.path.join(self.tmp, "gcfg")}
        outer.update({n: "w3-" + n for n in helpers.CLEARED_ENV})
        want = {n: None for n in ("XDG_CONFIG_HOME",) + helpers.CLEARED_ENV}
        want.update({"GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": "<self.tmp>/gitconfig"})
        for label, value in self.values():
            with self.subTest(label):
                self.assertEqual(self.run_inner(_XdgPlain, label, value, outer),
                                 ({"environment": want, "home": True}, []), label)


# Every GIT_* name git 2.50.1 documents in git(1) (its ENVIRONMENT VARIABLES section; listed from the man page of the
# CommandLineTools git by a scratch grep), plus git-config(1)'s GIT_CONFIG_COUNT / GIT_CONFIG_PARAMETERS / GIT_CONFIG
# and git-init(1)'s GIT_TEMPLATE_DIR (row S2).
DOCUMENTED_GIT_NAMES = (
    "GIT_ADVICE", "GIT_ALLOW_PROTOCOL", "GIT_ALTERNATE_OBJECT_DIRECTORIES", "GIT_ASKPASS", "GIT_ATTR_SOURCE",
    "GIT_AUTHOR_DATE", "GIT_AUTHOR_EMAIL", "GIT_AUTHOR_NAME", "GIT_CEILING_DIRECTORIES", "GIT_COMMIT_GRAPH_PARANOIA",
    "GIT_COMMITTER_DATE", "GIT_COMMITTER_EMAIL", "GIT_COMMITTER_NAME", "GIT_COMMON_DIR", "GIT_CONFIG_GLOBAL",
    "GIT_CONFIG_NOSYSTEM", "GIT_CONFIG_SYSTEM", "GIT_DEFAULT_HASH", "GIT_DEFAULT_REF_FORMAT", "GIT_DIFF_OPTS",
    "GIT_DIFF_PATH_COUNTER", "GIT_DIFF_PATH_TOTAL", "GIT_DIR", "GIT_DISCOVERY_ACROSS_FILESYSTEM", "GIT_EDITOR",
    "GIT_EXEC_PATH", "GIT_EXTERNAL_DIFF", "GIT_EXTERNAL_DIFF_TRUST_EXIT_CODE", "GIT_FLUSH", "GIT_GLOB_PATHSPECS",
    "GIT_ICASE_PATHSPECS", "GIT_INDEX_FILE", "GIT_INDEX_VERSION", "GIT_LITERAL_PATHSPECS", "GIT_MERGE_VERBOSITY",
    "GIT_NAMESPACE", "GIT_NO_LAZY_FETCH", "GIT_NO_REPLACE_OBJECTS", "GIT_NOGLOB_PATHSPECS", "GIT_OBJECT_DIRECTORY",
    "GIT_OPTIONAL_LOCKS", "GIT_PAGER", "GIT_PRINT_SHA1_ELLIPSIS", "GIT_PROGRESS_DELAY", "GIT_PROTOCOL",
    "GIT_PROTOCOL_FROM_USER", "GIT_REDIRECT_STDERR", "GIT_REDIRECT_STDIN", "GIT_REDIRECT_STDOUT", "GIT_REF_PARANOIA",
    "GIT_REFLOG_ACTION", "GIT_SEQUENCE_EDITOR", "GIT_SSH", "GIT_SSH_COMMAND", "GIT_SSH_VARIANT", "GIT_SSL_NO_VERIFY",
    "GIT_TERMINAL_PROMPT", "GIT_TRACE", "GIT_TRACE_CURL", "GIT_TRACE_CURL_NO_DATA", "GIT_TRACE_FSMONITOR",
    "GIT_TRACE_PACK_ACCESS", "GIT_TRACE_PACKET", "GIT_TRACE_PACKFILE", "GIT_TRACE_PERFORMANCE", "GIT_TRACE_REDACT",
    "GIT_TRACE_REFS", "GIT_TRACE_SETUP", "GIT_TRACE_SHALLOW", "GIT_TRACE2", "GIT_TRACE2_EVENT", "GIT_TRACE2_PERF",
    "GIT_WORK_TREE", "GIT_CONFIG_COUNT", "GIT_CONFIG_PARAMETERS", "GIT_CONFIG", "GIT_TEMPLATE_DIR")
SANDBOX_TEXT = "[maintenance]\n\tauto = false\n[gc]\n\tauto = 0\n"  # by hand (row S1), not read from helpers
PROBE_EXPECTED = {"git names": ["GIT_CONFIG_GLOBAL", "GIT_CONFIG_NOSYSTEM"], "GIT_CONFIG_GLOBAL": True,
                  "GIT_CONFIG_NOSYSTEM": "1", "HOME": True, "XDG_CONFIG_HOME": False, "cleared": [], "in sandbox": True}


def run_inner(cls, outer, action=None):
    """Run ``cls("body")`` (a GitIsolatedTestCase whose ``body`` fills ``self.report``) under the outer environment
    ``outer`` (name -> value, or None to unset), with ``action(test)`` called by the body where it calls it. Returns
    ``(report, problems, environment before, environment after)``; the outer environment is put back afterwards."""
    with mock.patch.dict(os.environ):
        for name, value in outer.items():
            if value is None:
                os.environ.pop(name, None)
            else:
                os.environ[name] = value
        before = dict(os.environ)
        inner = cls("body")
        inner.report, inner.action = {}, action
        result = unittest.TestResult()
        inner.run(result)
        after = dict(os.environ)
    return inner.report, [text for _, text in result.errors + result.failures], before, after


class _EnvProbe(GitIsolatedTestCase):
    """Inner test of ``SandboxTest`` (run by name, ``body``): what the test body sees of its environment."""

    def body(self):
        env = dict(os.environ)
        self.report["tmp"] = self.tmp
        self.report.update({
            "git names": sorted(k for k in env if k.startswith("GIT_")),
            "GIT_CONFIG_GLOBAL": env.get("GIT_CONFIG_GLOBAL") == os.path.join(self.tmp, "gitconfig"),
            "GIT_CONFIG_NOSYSTEM": env.get("GIT_CONFIG_NOSYSTEM"),
            "HOME": env.get("HOME") == os.path.join(self.tmp, "home"),
            "XDG_CONFIG_HOME": "XDG_CONFIG_HOME" in env,
            "cleared": sorted(n for n in helpers.CLEARED_ENV if n in env),
        })
        self.report["in sandbox"] = helpers._in_sandbox()
        if self.action is not None:
            self.action(self)


class _Mutated(Base):
    """Inner test of ``SandboxTest.test_f2_...`` (run by name, ``body``): ``action(self)`` changes one member of the
    sandbox, then the body records the decision and, unless ``self.decision_only``, both helpers' slow paths: no copy,
    no template or history made, ``make_repo`` ending as a raw-git build in the same environment ends."""
    decision_only = False

    def body(self):
        self.action(self)
        r = self.report
        r["in sandbox"] = helpers._in_sandbox()
        a = self.fresh("a")
        r["fast"] = helpers.watched(lambda: helpers._fast_path_ok(a, helpers._template_root()))
        if self.decision_only:
            return
        before = (len(helpers._TEMPLATES), len(helpers._HISTORIES))
        with self.no_copy():
            got = InheritedEnvTest.outcome(lambda: make_repo(self.fresh("m")))
        b = self.fresh("b")
        want = InheritedEnvTest.outcome(lambda: slow_build(b))
        r["same end"] = got == want
        r["equal"] = got[0] != "ok" or facts(os.path.join(self.tmp, "m")) == facts(b)
        calls = []
        dest = self.fresh("h")
        r["history"] = InheritedEnvTest.outcome(lambda: helpers.cached_history(("f2",), dest, lambda root: calls.append(root) or {}))
        r["history in place"] = calls == [dest]
        r["made"] = (len(helpers._TEMPLATES), len(helpers._HISTORIES)) == before


class _OneRepo(Base):
    """Inner test of ``SandboxTest.test_f4_...``: one ``make_repo`` and one ``cached_history``, counting git inits."""

    def body(self):
        with mock.patch.object(helpers.subprocess, "run", wraps=subprocess.run) as run:
            a = make_repo(self.fresh("a"))
        self.report["inits"] = len(git_inits(run))
        self.report["facts"] = facts(a)
        calls = []
        h = helpers.cached_history("f4-share", self.fresh("h"), lambda root: calls.append(root) or history_build(root))
        self.report["history builds"] = len(calls)
        self.report["history facts"] = facts(h[0])


class SandboxTest(Base):
    """Owner answer Q-RS10-1, option D (Task CI2b.8; rows S1-S4, F1-F4, H, E, PC1; F-20261128-3cbb). Every
    GitIsolatedTestCase test runs in a sandbox git environment: HOME a fresh empty directory of its private root, the
    fixture file ``gitconfig`` beside it as GIT_CONFIG_GLOBAL (exactly maintenance.auto=false and gc.auto=0),
    GIT_CONFIG_NOSYSTEM=1, XDG_CONFIG_HOME and every other inherited GIT_* name removed, the outer environment back
    exactly after the test. ``make_repo`` and ``cached_history`` copy a template only exactly inside that sandbox.
    Expected values are written here by hand. Inner tests run with a ``unittest`` result object (``run_inner``); the
    outer test's registries are sandboxed (``self.sandbox()``) wherever an inner test builds."""
    K1 = ("9" * 4300, "1" + "0" * 4300)
    K2 = "\U0001fae0"  # unassigned in 3.9's Unicode, a symbol in 3.13's
    ROUNDS = 40

    # S1: one test per variable
    def test_s1_home_is_a_fresh_empty_directory_of_the_private_root(self):
        home = os.environ["HOME"]
        self.assertEqual(home, os.path.join(self.tmp, "home"))
        self.assertTrue(stat.S_ISDIR(os.lstat(home).st_mode))
        self.assertEqual((os.listdir(home), os.path.realpath(home)), ([], home))

    def test_s1_git_config_global_is_the_fixture_file_with_exactly_two_keys(self):
        cfg = os.environ["GIT_CONFIG_GLOBAL"]
        self.assertEqual(cfg, os.path.join(self.tmp, "gitconfig"))
        self.assertTrue(stat.S_ISREG(os.lstat(cfg).st_mode))
        with open(cfg, "rb") as fh:
            self.assertEqual(fh.read(), SANDBOX_TEXT.encode())
        self.assertEqual(rawok(self.tmp, "config", "--file", cfg, "--list"), "maintenance.auto=false\ngc.auto=0")
        self.assertEqual(rawok(self.tmp, "config", "--global", "--list"), "maintenance.auto=false\ngc.auto=0")

    def test_s1_git_config_nosystem_is_1(self):
        self.assertEqual(os.environ.get("GIT_CONFIG_NOSYSTEM"), "1")

    def test_s1_xdg_config_home_is_absent(self):
        self.assertNotIn("XDG_CONFIG_HOME", os.environ)
        report, problems, _, _ = run_inner(_EnvProbe, {"XDG_CONFIG_HOME": self.fresh("xdg")})
        self.assertEqual((report["XDG_CONFIG_HOME"], problems), (False, []))

    # S2, PC1: generated inherited environments
    def outer_env(self, seed):
        """The outer environment of seed ``seed`` (a function of the seed and this test's directory): seed 0 holds
        every documented name at once; any other seed one to six GIT_* names drawn from the documented ones,
        GIT_CONFIG_KEY_n / GIT_CONFIG_VALUE_n (n of 1, 2 or 4300 / 4301 digits) and random GIT_ names (ASCII, the K2
        code point, a surrogate-escaped byte, digits of K1 length), plus XDG_CONFIG_HOME and HOME half of the time;
        values empty, non-UTF-8 (surrogate-escaped), long, of K1 digits, the K2 code point, a path of this test."""
        rng = random.Random(seed)
        values = ("", "1", "0", "a\udcff", "x" * 5000, self.K1[0], self.K1[1], "k2" + self.K2, self.tmp, "/")
        if seed == 0:
            return {n: values[i % len(values)] for i, n in enumerate(DOCUMENTED_GIT_NAMES)}
        names = []
        for _ in range(rng.randint(1, 6)):
            kind = rng.randrange(4)
            if kind == 0:
                names.append(rng.choice(DOCUMENTED_GIT_NAMES))
            elif kind == 1:
                names.append("GIT_CONFIG_%s_%s" % (rng.choice(("KEY", "VALUE")), rng.choice(("0", "1", "17") + self.K1)))
            else:
                names.append("GIT_" + rng.choice(("X", "FIXTURE_PROBE", "CI2B_" + str(rng.randint(0, 10 ** 6)),
                                                  "K2" + self.K2, "NU\udcff", self.K1[rng.randrange(2)], "lower")))
        env = {n: rng.choice(values) for n in names}
        if rng.random() < 0.5:
            env["XDG_CONFIG_HOME"] = rng.choice(values)
        if rng.random() < 0.5:
            env["HOME"] = rng.choice(values)
        return env

    def test_s2_no_inherited_git_xdg_or_home_value_reaches_a_test(self):
        seen = set()
        for seed in range(self.ROUNDS):
            outer = self.outer_env(seed)
            seen.update(outer)
            where = "seed %d, outer names %r" % (seed, sorted(outer))
            with self.subTest(seed=seed):
                report, problems, before, after = run_inner(_EnvProbe, outer)
                report.pop("tmp")
                seen_env = {k: report.get(k) for k in PROBE_EXPECTED if k != "in sandbox"}
                self.assertEqual(seen_env, {k: v for k, v in PROBE_EXPECTED.items() if k != "in sandbox"}, where)
                self.assertEqual((report, problems), (PROBE_EXPECTED, []), where)
                self.assertEqual(after, before, where)  # S3 on every seed
        self.assertEqual(sorted(set(DOCUMENTED_GIT_NAMES) - seen), [])
        self.assertTrue(any(k.startswith("GIT_CONFIG_KEY_") and len(k) > 4000 for k in seen))
        self.assertIn("XDG_CONFIG_HOME", seen)
        self.assertIn("HOME", seen)

    def test_s2_the_draw_is_a_function_of_the_seed(self):
        self.assertEqual([self.outer_env(s) for s in range(self.ROUNDS)], [self.outer_env(s) for s in range(self.ROUNDS)])
        self.assertGreater(len({repr(sorted(self.outer_env(s).items())) for s in range(self.ROUNDS)}), self.ROUNDS - 2)

    def test_s2_f_3cbb_members_pass_under_inherited_git_names(self):  # F-20261128-3cbb, through the real tests
        self.sandbox()  # fresh registries: the inner tests' keys are not shared with their own earlier runs
        outer = {"GIT_OPTIONAL_LOCKS": "1", "GIT_EDITOR": "ci2-editor", "GIT_SOMETHING_ELSE": "1",
                 "GIT_FIXTURE_PROBE": "1"}
        for cls, name in ((EquivalenceTest, "test_f4_environment_takes_the_slow_path"),
                          (HistoryTemplateTest, "test_f11_builds_once_per_key")):
            with self.subTest(name), mock.patch.dict(os.environ, outer):
                result = unittest.TestResult()
                cls(name).run(result)
                self.assertEqual((result.testsRun, [t for _, t in result.errors + result.failures], result.skipped),
                                 (1, [], []))

    def test_s2_the_fast_path_runs_under_every_documented_name_inherited(self):
        self.sandbox()
        outer = self.outer_env(0)
        outer.update({"XDG_CONFIG_HOME": self.tmp, "HOME": self.tmp})
        report, problems, before, after = run_inner(_XdgInner, outer)
        self.assertEqual((report, problems), (XdgIsolationTest.EXPECTED, []))
        self.assertEqual(after, before)

    # S3, S4
    def test_s3_the_environment_is_back_exactly_absent_names_included(self):
        outer = {"GIT_DIR": None, "GIT_EDITOR": "e", "XDG_CONFIG_HOME": None, "HOME": self.tmp, "CLAUDE_PROJECT_DIR": None,
                 "GIT_CONFIG_GLOBAL": None, "GIT_CONFIG_NOSYSTEM": "0", "GIT_INDEX_FILE": "idx"}
        report, problems, before, after = run_inner(_EnvProbe, outer)
        self.assertEqual(problems, [])
        self.assertEqual(after, before)
        for name in ("GIT_DIR", "XDG_CONFIG_HOME", "CLAUDE_PROJECT_DIR", "GIT_CONFIG_GLOBAL"):
            self.assertNotIn(name, after)
        self.assertEqual((after["GIT_EDITOR"], after["HOME"], after["GIT_CONFIG_NOSYSTEM"]), ("e", self.tmp, "0"))
        mine = os.path.join(self.tmp, "gitconfig")  # this (outer) test's sandbox is back as well
        self.assertEqual((os.environ["GIT_CONFIG_GLOBAL"], helpers._in_sandbox()), (mine, True))

    def test_s4_git_config_global_writes_only_the_tests_own_copy(self):
        def write_global(tc):
            rawok(tc.tmp, "config", "--global", "ci2b.key", "v")
            tc.report["own"] = rawok(tc.tmp, "config", "--file", os.path.join(tc.tmp, "gitconfig"), "--list")
            tc.report["in sandbox after"] = helpers._in_sandbox()

        def read_global(tc):
            tc.report["own"] = rawok(tc.tmp, "config", "--global", "--list")
        first, p1, _, _ = run_inner(_EnvProbe, {}, write_global)
        second, p2, _, _ = run_inner(_EnvProbe, {}, read_global)
        self.assertEqual((p1, p2), ([], []))
        self.assertEqual(first["own"], "maintenance.auto=false\ngc.auto=0\nci2b.key=v")
        self.assertIs(first["in sandbox after"], False)  # its fixture file changed: the slow path for the rest of it
        self.assertEqual(second["own"], "maintenance.auto=false\ngc.auto=0")
        self.assertNotEqual(first["tmp"], second["tmp"])
        with open(os.environ["GIT_CONFIG_GLOBAL"], "rb") as fh:
            self.assertEqual(fh.read(), SANDBOX_TEXT.encode())

    # F1
    def test_f1_a_copy_starts_no_git_and_equals_the_slow_build(self):
        self.sandbox()
        make_repo(self.fresh("warm"))
        with mock.patch.object(helpers.subprocess, "run", wraps=subprocess.run) as run:
            a = make_repo(self.fresh("copy"))
        self.assertEqual(run.call_count, 0)
        self.assertEqual(facts(a), facts(slow_build(self.fresh("slow"))))

    # F2, F3: one member of the sandbox changed (or no sandbox): the slow path
    def members(self):
        """``{label: (action(test, rng), decision only)}``. Every path an action writes lies in the inner test's own
        private root (``tc.tmp``; the fixture file is reached as ``tc.tmp/gitconfig``, never through the environment)."""
        rules = {"ignore": b".strict-delivery/\n", "attributes": b"*.yml working-tree-encoding=UTF-16LE\n"}

        def env(name, value):
            def act(tc, rng):
                if value is None:
                    os.environ.pop(name, None)
                else:
                    os.environ[name] = value(tc, rng) if callable(value) else value
            return act

        def home_file(rel, data):
            def act(tc, rng):
                tc.write(os.path.join(tc.tmp, "home"), rel, data)
            return act

        def swap(rel, make):
            def act(tc, rng):
                p = os.path.join(tc.tmp, rel)
                os.rename(p, p + ".old")
                make(tc, p)
            return act

        def copy_of(tc, p):
            with open(p + ".old", "rb") as src, open(p, "xb") as dst:
                dst.write(src.read())

        def no_sandbox(tc, rng):
            patcher = mock.patch.object(helpers, "_SANDBOX", [])
            patcher.start()
            tc.addCleanup(patcher.stop)

        def drawn_name(tc, rng):
            os.environ[rng.choice(("GIT_EDITOR", "GIT_OPTIONAL_LOCKS", "GIT_PAGER", "GIT_TERMINAL_PROMPT", "GIT_X",
                                   "GIT_" + self.K1[1], "GIT_K2" + self.K2))] = rng.choice(("", "1", "a\udcff", self.K1[0]))

        def moving_name(tc, rng):
            os.environ[rng.choice(DOCUMENTED_GIT_NAMES)] = os.path.join(tc.tmp, "w")

        def config_set(tc, rng):
            rawok(tc.tmp, "config", "--file", os.path.join(tc.tmp, "gitconfig"), "a.b", "c")

        def appended(tc, rng):
            with open(os.path.join(tc.tmp, "gitconfig"), "a", encoding="utf-8") as fh:
                fh.write("\n")

        return {
            "no sandbox (not a GitIsolatedTestCase)": (no_sandbox, False),
            "HOME another directory": (env("HOME", lambda tc, rng: tc.fresh("other-home")), False),
            "HOME unset": (env("HOME", None), False),
            "HOME relative": (env("HOME", "home"), False),
            "HOME .gitconfig": (home_file(".gitconfig", b"[core]\n\tautocrlf = true\n"), False),
            "HOME .config/git/ignore": (home_file(".config/git/ignore", rules["ignore"]), False),
            "HOME .config/git/attributes": (home_file(".config/git/attributes", rules["attributes"]), False),
            "HOME any file": (home_file("x" + self.K2, b"x\n"), False),
            "HOME empty subdirectory": (lambda tc, rng: os.mkdir(os.path.join(tc.tmp, "home", ".config")), False),
            "HOME symlink to an empty directory": (swap("home", lambda tc, p: os.symlink("home.old", p)), False),
            "HOME a regular file": (swap("home", lambda tc, p: tc.write(tc.tmp, "home", b"")), False),
            "GIT_CONFIG_GLOBAL another file, same text": (env("GIT_CONFIG_GLOBAL", lambda tc, rng: (
                tc.write(tc.tmp, "other-gitconfig", SANDBOX_TEXT.encode()), os.path.join(tc.tmp, "other-gitconfig"))[1]),
                False),
            "GIT_CONFIG_GLOBAL /dev/null": (env("GIT_CONFIG_GLOBAL", "/dev/null"), False),
            "GIT_CONFIG_GLOBAL unset": (env("GIT_CONFIG_GLOBAL", None), False),
            "GIT_CONFIG_GLOBAL empty": (env("GIT_CONFIG_GLOBAL", ""), False),
            "GIT_CONFIG_NOSYSTEM 0": (env("GIT_CONFIG_NOSYSTEM", "0"), False),
            "GIT_CONFIG_NOSYSTEM unset": (env("GIT_CONFIG_NOSYSTEM", None), False),
            "XDG_CONFIG_HOME empty": (env("XDG_CONFIG_HOME", ""), False),
            "XDG_CONFIG_HOME a directory": (env("XDG_CONFIG_HOME", lambda tc, rng: tc.fresh("xdg")), False),
            "GIT_ name, a harmless one": (drawn_name, False),
            "GIT_ name, any documented one": (moving_name, True),
            "fixture: git config --file a.b c": (config_set, False),
            "fixture: one byte appended": (appended, False),
            "fixture: same text, another inode": (swap("gitconfig", copy_of), False),
            "fixture: symlink to the same text": (swap("gitconfig", lambda tc, p: os.symlink("gitconfig.old", p)), False),
            "fixture: a directory": (swap("gitconfig", lambda tc, p: os.mkdir(p)), False),
            "fixture: a FIFO": (swap("gitconfig", lambda tc, p: os.mkfifo(p)), True),  # git would block reading it
            "fixture: missing": (swap("gitconfig", lambda tc, p: None), False),
        }

    def test_f2_f3_any_member_changed_takes_the_slow_path(self):
        self.sandbox()
        members = self.members()
        labels = sorted(members)
        want_build = {"in sandbox": False, "fast": ("ok", False), "same end": True, "equal": True,
                      "history": ("ok", None), "history in place": True, "made": True}
        want_decision = {"in sandbox": False, "fast": ("ok", False)}
        drawn = collections.Counter()
        for seed in range(2 * len(labels)):
            rng = random.Random(seed)
            label = labels[seed % len(labels)] if seed < len(labels) else rng.choice(labels)
            drawn[label] += 1
            action, decision_only = members[label]
            where = "seed %d, member %r" % (seed, label)
            cls = type("_M", (_Mutated,), {"decision_only": decision_only})
            with self.subTest(seed=seed, member=label), git_guard.unguarded():  # each member changes the environment on purpose
                report, problems, before, after = run_inner(cls, {}, lambda tc, a=action, r=rng: a(tc, r))
                self.assertEqual((report, problems), (want_decision if decision_only else want_build, []), where)
                self.assertEqual(after, before, where)
        self.assertEqual(sorted(drawn), labels)

    def test_f2_the_untouched_sandbox_takes_the_fast_path(self):  # the members' control: the same probes, a copy
        self.sandbox()
        report, problems, _, _ = run_inner(_EnvProbe, {})
        self.assertEqual((report["in sandbox"], problems), (True, []))
        a = self.fresh("a")
        self.assertTrue(helpers._fast_path_ok(a, helpers._template_root()))
        with mock.patch.object(helpers.shutil, "copytree", wraps=helpers.shutil.copytree) as copied:
            make_repo(a)
        self.assertGreater(copied.call_count, 0)

    def test_f2_a_parent_of_the_recorded_paths_swapped_for_a_link_is_refused(self):  # H: realpath of HOME and the file
        real = self.fresh("real")
        os.mkdir(os.path.join(real, "home"))
        cfg = helpers.fixture_gitconfig(os.path.join(real, "home"))
        link = os.path.join(self.tmp, "link")
        os.symlink(real, link)
        st = os.lstat(cfg)
        entry = (os.path.join(link, "home"), os.path.join(link, "gitconfig"), (st.st_dev, st.st_ino))
        with mock.patch.object(helpers, "_SANDBOX", [entry]), \
                mock.patch.dict(os.environ, {"HOME": entry[0], "GIT_CONFIG_GLOBAL": entry[1]}):
            self.assertFalse(helpers._in_sandbox())
        entry = (os.path.join(real, "home"), cfg, (st.st_dev, st.st_ino))  # the same files by their real paths
        with mock.patch.object(helpers, "_SANDBOX", [entry]), \
                mock.patch.dict(os.environ, {"HOME": entry[0], "GIT_CONFIG_GLOBAL": entry[1]}):
            self.assertTrue(helpers._in_sandbox())

    def test_f2_f3_outside_any_test_both_helpers_build_in_place(self):  # a process with no GitIsolatedTestCase
        box = self.sandbox()
        script = os.path.join(self.tmp, "outside.py")
        self.write(self.tmp, "outside.py", (
            "import sys\nsys.path.insert(0, sys.argv[1])\nfrom tests import helpers\n"
            "helpers.make_repo(sys.argv[2])\ncalls = []\n"
            "helpers.cached_history('k', sys.argv[3], lambda root: calls.append(root) or {})\n"
            "print(len(helpers._TEMPLATES), len(helpers._HISTORIES), calls == [sys.argv[3]])\n").encode())
        a, h = self.fresh("a"), self.fresh("h")
        env = dict(os.environ, TMPDIR=box)
        p = subprocess.run([sys.executable, script, REPO, a, h], cwd=self.tmp, env=env, stdout=subprocess.PIPE,
                           stderr=subprocess.PIPE, timeout=120)
        self.assertEqual((p.returncode, p.stdout.decode(), p.stderr.decode()), (0, "0 0 True\n", ""))
        self.assertEqual(facts(a), facts(slow_build(self.fresh("slow"))))

    # F4
    def test_f4_two_tests_in_one_process_share_one_template_and_one_history(self):
        self.sandbox()
        first, p1, _, _ = run_inner(_OneRepo, {})
        second, p2, _, _ = run_inner(_OneRepo, {})
        self.assertEqual((p1, p2), ([], []))
        self.assertEqual((first["inits"], second["inits"]), (1, 0))  # the template's init, then a copy only
        self.assertEqual((first["history builds"], second["history builds"]), (1, 0))
        self.assertEqual(first["facts"], second["facts"])
        self.assertEqual(first["history facts"], second["history facts"])
        self.assertEqual((len(helpers._TEMPLATES), len(helpers._HISTORIES)), (1, 1))

    # H, E: fixture_gitconfig
    def test_h_fixture_gitconfig_path_matrix(self):
        """Generated matrix (stream-common :69): role (the target ``<holder>/gitconfig``, the holder, ``home``) x state
        (absent, regular, directory, symlink to inside, symlink to outside the case, dangling symlink, FIFO, non-UTF-8
        name), each case in its own mkdtemp sandbox under this test's directory. Expected by hand: the target absent and
        the holder a directory (or a link to one): the file, exactly SANDBOX_TEXT, mode 0600; any existing target:
        FixtureGitConfigRefused and the entry unchanged (a FIFO never opened); the holder absent or a file: refused.
        ``home`` itself is never read. Nothing is written outside the case's sandbox."""
        states = ("absent", "regular", "directory", "symlink to inside", "symlink to outside", "dangling symlink",
                  "fifo", "non-utf8")
        seed = 20261128
        rng = random.Random(seed)
        cases = [(role, st) for role in ("target", "holder", "home") for st in states]
        rng.shuffle(cases)
        for role, st in cases:
            where = "seed %d, %s %s" % (seed, role, st)
            with self.subTest(role=role, state=st):
                case = os.path.realpath(tempfile.mkdtemp(prefix="case-", dir=self.tmp))
                outside = os.path.join(case, "outside")
                os.mkdir(outside)
                holder = os.path.join(case, "holder")
                if role == "holder" and st == "non-utf8":  # the holder's own name is not UTF-8
                    holder = os.path.join(case, os.fsdecode(b"holder-\xff"))
                    try:
                        os.mkdir(holder)
                    except OSError:
                        continue  # the file system refuses the name (APFS): nothing to test in this cell
                elif role == "holder":
                    self.make_state(holder, st, case, outside)
                else:
                    os.mkdir(holder)
                home = os.path.join(holder, "home")
                target = os.path.join(holder, "gitconfig")
                if role != "holder":
                    self.make_state({"target": target, "home": home}[role], st, case, outside)
                snap = tree_state(case)
                expect_ok = (role == "home" or role == "target" and st in ("absent", "non-utf8")
                             or role == "holder" and st in ("directory", "symlink to inside", "symlink to outside",
                                                             "non-utf8"))
                if expect_ok:
                    got = helpers.watched(lambda: helpers.fixture_gitconfig(home))
                    self.assertEqual(got, ("ok", target), where)
                    real = os.path.realpath(target)
                    self.assertTrue(real.startswith(case + os.sep), where)
                    with open(target, "rb") as fh:
                        self.assertEqual(fh.read(), SANDBOX_TEXT.encode(), where)
                    self.assertEqual(stat.S_IMODE(os.lstat(real).st_mode), 0o600, where)
                else:
                    got = helpers.watched(lambda: helpers.fixture_gitconfig(home))
                    self.assertEqual(got[0], "err", where)
                    self.assertIs(type(got[1]), helpers.FixtureGitConfigRefused, where)
                    self.assertTrue(str(got[1]).startswith(target + ": "), (where, str(got[1])))
                    self.assertEqual(tree_state(case), snap, where)

    def make_state(self, path, st, case, outside):
        if st == "absent":
            return
        if st == "regular":
            self.write(os.path.dirname(path), os.path.basename(path), b"[core]\n\tbare = true\n")
        elif st == "directory":
            os.mkdir(path)
        elif st == "symlink to inside":
            os.mkdir(os.path.join(case, "inside"))
            os.symlink(os.path.join(case, "inside"), path)
        elif st == "symlink to outside":
            os.symlink(outside, path)
        elif st == "dangling symlink":
            os.symlink(os.path.join(case, "missing"), path)
        elif st == "fifo":
            os.mkfifo(path)
        elif st == "non-utf8":  # a sibling with a non-UTF-8 name beside ``path`` (path itself stays absent)
            try:
                os.mkdir(os.path.join(os.path.dirname(path), os.fsdecode(b"x-\xff")))
            except OSError:
                pass

    def test_h_fixture_gitconfig_refuses_home_spellings(self):
        box = os.path.realpath(tempfile.mkdtemp(prefix="spell-", dir=self.tmp))
        for home in ("", "/", "//", "rel/home", "home", ".", "..", box + "/.", box + "/..", box + "/./",
                     box + "/../"):
            with self.subTest(home=home):
                with self.assertRaises(helpers.FixtureGitConfigRefused) as cm:
                    helpers.fixture_gitconfig(home)
                self.assertIn("home must be an absolute path with a name of its own", str(cm.exception))
        self.assertEqual(os.listdir(box), [])
        self.assertEqual(helpers.fixture_gitconfig(box + "/h///"), box + "/gitconfig")  # trailing slashes trimmed

    def test_e_fixture_gitconfig_exact_str_only(self):
        box = os.path.realpath(tempfile.mkdtemp(prefix="types-", dir=self.tmp))
        home = os.path.join(box, "home")
        for bad in (Str(home), os.fsencode(home), None, 1, types.SimpleNamespace(), _PathLike(home)):
            with self.subTest(type=type(bad).__name__):
                with self.assertRaises(TypeError) as cm:
                    helpers.fixture_gitconfig(bad)
                self.assertEqual(str(cm.exception), "home must be an exact str, got %s" % type(bad).__name__)
                self.assertEqual(os.listdir(box), [])
        self.assertEqual(helpers.fixture_gitconfig(home), os.path.join(box, "gitconfig"))

    def test_pc1_no_int_of_env_text_and_no_exception_group(self):  # PC1 (K1, K3); K2 is in S2's draws
        src = inspect.getsource(helpers._in_sandbox) + inspect.getsource(helpers.GitIsolatedTestCase.setUp) + \
            inspect.getsource(helpers.fixture_gitconfig)
        self.assertNotIn("int(", src)
        self.assertNotIn("Exception" + "Group", src)


class _PathLike:
    def __init__(self, p):
        self.p = p

    def __fspath__(self):
        return self.p


class TranscriptCiteTest(unittest.TestCase):
    """F-20261126-i27y, F-20261128-uu6c, F-20261128-kcwz (rows C1-C3, K1, K2, N1): in every CI2 mutation transcript
    (``TRANSCRIPTS``, by hand; every transcript whose TEST line names this module is one of them) a line reference has
    one accepted form, a cite: the full repo-relative path of a tracked file in its exact spelling, ``:``, ASCII digits,
    then a non-digit or the end. Each cite is listed in ``CITES`` and its line on this head holds the listed text.
    Every other line-reference spelling is refused for the whole class (stream-common :64), with a named message:
    (i) a file-name-like token (``<name>.<ext>``, any directories, any case) with optional whitespace around ``:``,
    ``#``, ``#L`` or ``L`` and a digit, unless it is the accepted form (``CITE_FORM``); (ii) a line word (``line``,
    ``lines``, ``ln``, ``l.``, ``no``, ``no.``, and ``L`` directly before two or more digits) with up to three
    separators (whitespace, ``#``, ``:``, ``(``, ``.``) and a digit, and the earlier refused forms ``line is|was|at|
    number|no N`` (``PROSE``); (iii) an ordinal followed by ``line`` (``ORDINAL``). A digit is a Unicode decimal (Nd)
    of either interpreter's Unicode version (``NEW_DIGITS``), a space any Unicode space; a range after the number is
    reported whole, and word boundaries are ASCII (row K2). Row K1: a number is passed to ``int()`` only when it is
    ASCII and at most six digits."""
    MUTATIONS = os.path.join(REPO, ".strict-delivery", "state", "plans", "2026-10-31-strict-delivery-framework", "mutations")
    TRANSCRIPTS = ("F-20261125-hqt5.md", "F-20261125-765j.md", "F-20261125-ix2g.md", "F-20261125-fiw5.md",
                   "F-20261125-zgnj.md", "F-20261126-hk6k.md", "F-20261126-yga8.md", "F-20261126-jth9.md",
                   "F-20261126-eid2.md", "F-20261126-djav.md", "F-20261126-i27y.md", "F-20261128-jkth.md",
                   "F-20261128-bd56.md", "F-20261128-uu6c.md", "F-20261128-n9fa.md", "F-20261128-kcwz.md",
                   "F-20261128-8yt6.md", "F-20261128-fwtc.md", "F-20261128-2srf.md", "F-20261128-m9d8.md",
                   "F-20261128-w5wd.md", "F-20261128-7i99.md", "F-20261128-3cbb.md")
    COPY_LINE = "if os.path.isdir(src) and not os.path.islink(src):"
    CITES = {"F-20261125-fiw5.md": [("tests/helpers.py", COPY_LINE)], "F-20261126-i27y.md": [("tests/helpers.py", COPY_LINE)]}
    _SCAN = []

    @classmethod
    def scan(cls):
        """``(tracked paths, cite pattern, [(prose pattern, message)])``, built once per process."""
        if not cls._SCAN:
            points = sorted({c for c in range(sys.maxunicode + 1) if chr(c).isdecimal()}
                            | {c for lo, hi in cls.NEW_DIGITS for c in range(lo, hi + 1)})
            runs = []
            for c in points:
                if runs and runs[-1][1] == c - 1:
                    runs[-1][1] = c
                else:
                    runs.append([c, c])
            digits = "".join("\\U%08x-\\U%08x" % (lo, hi) for lo, hi in runs)
            d = "[%s]" % digits
            delim = r"\s:#()\[\]{}<>\"'`,;|*=!?&"
            token, ext = "[^%s]" % delim, "[^%s./\\\\%s]" % (delim, digits)
            dash = r"(?:\s*[-‐-―−]\s*%s+)?" % d
            span = d + "+" + dash
            word = r"(?<![A-Za-z0-9_])"
            cite = re.compile(r"(?<!%s)(%s*\.%s%s*?)(\s*)(:|#L|#|L)(\s*)(%s+)(%s)" % (token, token, ext, token, d, dash),
                              re.IGNORECASE)
            prose = [(re.compile(word + r"(?:(?i:lines?|ln|l\.|no\.?)[\s#:(.]{0,3}|(?i:l)(?=%s{2}))%s" % (d, span)),
                      cls.PROSE),
                     (re.compile(word + r"(?i:lines?|l\.)\s+(?:(?i:is|was|at|number|no\.?)\s+)?%s" % span), cls.PROSE),
                     (re.compile(r"(?<!%s)%s+(?i:st|nd|rd|th)\s{0,3}(?i:lines?)" % (d, d)), cls.ORDINAL)]
            out = subprocess.run(["git", "-C", REPO, "ls-files", "-z"], stdout=subprocess.PIPE, check=True).stdout
            cls._SCAN.append((frozenset(os.fsdecode(p) for p in out.split(b"\0") if p), cite, prose))
        return cls._SCAN[0]

    def read(self, path):
        with open(path, encoding="utf-8") as fh:
            return fh.read()

    def problems(self, name, text, wanted):
        """Every problem of one transcript's ``text`` against its listed cites ``wanted`` ([(path, text at the line)]),
        in text order after the cite comparison."""
        tracked, cite, prose = self.scan()
        found, refused, masked, last = [], [], [], 0
        for m in cite.finditer(text):
            path, before, sep, after, number, _ = m.groups()
            if path in tracked and sep == ":" and not before and not after and number.isascii():
                found.append((path, number))
            else:
                refused.append((m.start(), "%s: %s: %r" % (name, self.CITE_FORM, m.group(0))))
            masked += [text[last:m.start()], "\0" * (m.end() - m.start())]
            last = m.end()
        masked = "".join(masked) + text[last:]
        end = -1
        for start, stop, what, got in sorted((m.start(), -m.end(), what, m.group(0))
                                             for pattern, what in prose for m in pattern.finditer(masked)):
            if start >= end:
                refused.append((start, "%s: %s: %r" % (name, what, got)))
                end = -stop
        out = []
        if [c[0] for c in found] != [w[0] for w in wanted]:
            out.append("%s: cites %r, listed %r" % (name, found, [w[0] for w in wanted]))
        else:
            for (path, line), (_, want) in zip(found, wanted):
                if len(line) > 6:
                    out.append("%s: %s: a line number of %d digits" % (name, path, len(line)))
                    continue
                lines = self.read(os.path.join(REPO, path)).split("\n")
                n = int(line)
                if not 1 <= n <= len(lines) or want not in lines[n - 1]:
                    out.append("%s: %s:%d does not hold %r" % (name, path, n, want))
        return out + [r for _, r in sorted(refused)]

    def test_every_cite_in_the_ci2_transcripts_is_listed_and_points_at_its_line(self):
        self.assertEqual(set(self.CITES) - set(self.TRANSCRIPTS), set())
        for name in self.TRANSCRIPTS:
            with self.subTest(transcript=name):
                text = self.read(os.path.join(self.MUTATIONS, name))
                self.assertEqual(self.problems(name, text, self.CITES.get(name, [])), [])

    def test_every_transcript_of_this_module_is_listed(self):
        mine = [n for n in sorted(os.listdir(self.MUTATIONS))
                if re.search(r"^TEST tests\.test_helpers_fixture\.", self.read(os.path.join(self.MUTATIONS, n)),
                             re.MULTILINE)]
        self.assertEqual(sorted(set(mine) - set(self.TRANSCRIPTS)), [])
        self.assertEqual(len(set(self.TRANSCRIPTS)), len(self.TRANSCRIPTS))

    def test_scan_teeth(self):
        self.assertEqual(self.problems("t", "x tests/helpers.py:218; y gates/run_all.py:3 and tests/b.py 4", []),
                         ["t: cites [('tests/helpers.py', '218'), ('gates/run_all.py', '3')], listed []"])
        self.assertEqual(self.problems("t", "the line is 269 on this head; lines 3; Line 4; at line number 5; l. 6; "
                                       "102 tests", []),
                         [self.message("t", "prose", p) for p in ("line is 269", "lines 3", "Line 4", "line number 5",
                                                                  "l. 6")])
        copy = [("tests/helpers.py", self.COPY_LINE)]
        at = self.read(os.path.join(REPO, "tests", "helpers.py")).split("\n").index("        " + self.COPY_LINE) + 1
        self.assertEqual(self.problems("t", "tests/helpers.py:%d" % at, copy), [])
        for bad in (at + 1, at - 1, 0, 999999):  # moved by one line either way, before the first line, past the last
            with self.subTest(line=bad):
                self.assertEqual(self.problems("t", "tests/helpers.py:%d" % bad, copy),
                                 ["t: tests/helpers.py:%d does not hold %r" % (bad, self.COPY_LINE)])
        self.assertEqual(self.problems("t", "no cite", copy), ["t: cites [], listed ['tests/helpers.py']"])
        self.assertEqual(self.problems("t", "tests/helpers.py:%d, line %d" % (at, at), copy),
                         ["t: a line number in prose: 'line %d'" % at])

    def test_k1_long_line_numbers_are_reported_without_int(self):
        """Row K1: 4300 and 4301 digits (3.11+ refuse ``int()`` of more than 4300 digits) give the same report on 3.9."""
        for digits in (7, 4300, 4301):
            with self.subTest(digits=digits):
                text = "tests/helpers.py:" + "1" * digits
                self.assertEqual(self.problems("t", text, [("tests/helpers.py", self.COPY_LINE)]),
                                 ["t: tests/helpers.py: a line number of %d digits" % digits])

    CITE_FORM = "a cite not in the accepted form <tracked path>:<ASCII digits>"
    PROSE = "a line number in prose"
    ORDINAL = "an ordinal line number in prose"
    # Row K2: the Nd code points of Unicode 15.1.0 (3.13) that 13.0.0 (3.9) lacks: Kawi, Tangsa, Nag Mundari digits.
    NEW_DIGITS = ((0x11F50, 0x11F59), (0x16AC0, 0x16AC9), (0x1E4F0, 0x1E4F9))

    # F-20261128-kcwz: (spelling as planted, expected problems of "x <spelling> ok" with no listed cite); review 4's
    # list (F-R4-3) of unflagged and flagged spellings, one member each, and the one-digit table row ids.
    SPELLINGS = (
        ("helpers.py:274", "cite", "helpers.py:274"),
        ("test_helpers_fixture.py:2204", "cite", "test_helpers_fixture.py:2204"),
        ("tests/helpers.py#L274", "cite", "tests/helpers.py#L274"),
        ("tests/helpers.py: 274", "cite", "tests/helpers.py: 274"),
        ("tests/helpers.py :274", "cite", "tests/helpers.py :274"),
        ("Tests/Helpers.py:274", "cite", "Tests/Helpers.py:274"),
        ("./tests/helpers.py:274", "cite", "./tests/helpers.py:274"),
        ("tests/helpers\udcff.py:274", "cite", "tests/helpers\udcff.py:274"),
        ("tests/helpers.py:27４", "cite", "tests/helpers.py:27４"),
        ("line #5", "prose", "line #5"),
        ("line:5", "prose", "line:5"),
        ("line (5)", "prose", "line (5"),
        ("L218", "prose", "L218"),
        ("ln 5", "prose", "ln 5"),
        ("the 269th line", "ordinal", "269th line"),
        ("line no 5", "prose", "line no 5"),
        ("line\xa05", "prose", "line\xa05"),
        ("line ５", "prose", "line ５"),
        ("lines 3-5", "prose", "lines 3-5"),
        ("line is 269", "prose", "line is 269"),
        ("at line 269", "prose", "line 269"),
        ("lines 3", "prose", "lines 3"),
        ("line number 5", "prose", "line number 5"),
        ("l. 6", "prose", "l. 6"),
        ("rows L1 and L9", None, None),
    )

    def message(self, name, kind, got):
        return "%s: %s: %r" % (name, {"cite": self.CITE_FORM, "prose": self.PROSE, "ordinal": self.ORDINAL}[kind], got)

    def test_c2_each_listed_spelling_is_refused_with_its_named_message(self):
        for spelling, kind, got in self.SPELLINGS:
            with self.subTest(spelling=spelling):
                want = [] if kind is None else [self.message("t", kind, got)]
                self.assertEqual(self.problems("t", "x %s ok" % spelling, []), want)

    def test_c2_an_unlisted_tracked_cite_is_reported(self):
        self.assertEqual(self.problems("t", "x .strict-delivery/mutants/CI2.py:12 ok", []),
                         ["t: cites [('.strict-delivery/mutants/CI2.py', '12')], listed []"])

    def test_k1_long_numbers_in_refused_forms_are_reported_without_int(self):
        """Row K1 for the refused forms: 4300 and 4301 digits, reported whole on both interpreters."""
        for digits in (4300, 4301):
            n = "1" * digits
            for text, kind in (("tests/helpers.py#L" + n, "cite"), ("line " + n, "prose"), (n + "th line", "ordinal")):
                with self.subTest(digits=digits, kind=kind):
                    self.assertEqual(self.problems("t", "x %s ok" % text, []), [self.message("t", kind, text)])

    def test_k2_a_digit_new_in_unicode_15_is_a_digit_on_both(self):
        """Row K2: U+1E4F0 NAG MUNDARI DIGIT ZERO is ``Nd`` in 3.13's Unicode 15.1.0 and unassigned (``Cn``) in 3.9's
        13.0.0; ``NEW_DIGITS`` (the 30 Nd code points of 15.1.0 that 13.0.0 lacks, compared on both interpreters) makes
        it a digit on both, so the verdict is the same. U+1E030 (``Lm`` in 15.1.0, ``Cn`` in 13.0.0) next to a word does
        not change a word boundary (the boundaries are ASCII)."""
        import unicodedata
        nd, cn = "\U0001E4F0", "\U0001E030"
        version = unicodedata.unidata_version
        self.assertIn(version, ("13.0.0", "15.1.0"))
        self.assertEqual(unicodedata.category(nd), "Nd" if version == "15.1.0" else "Cn")
        self.assertEqual(unicodedata.category(cn), "Lm" if version == "15.1.0" else "Cn")
        new = {c for lo, hi in self.NEW_DIGITS for c in range(lo, hi + 1)}
        decimal = {c for c in range(sys.maxunicode + 1) if chr(c).isdecimal()}
        self.assertEqual((len(new), len(decimal | new)), (30, 680))
        self.assertEqual(new & decimal, new if version == "15.1.0" else set())
        for text, kind, got in (("line " + nd, "prose", "line " + nd), ("tests/helpers.py:27" + nd, "cite", None),
                                (cn + "line 5" + cn, "prose", "line 5"),
                                (cn + "tests/helpers.py:274" + cn, "cite", cn + "tests/helpers.py:274")):
            with self.subTest(text=text):
                self.assertEqual(self.problems("t", "x %s ok" % text, []), [self.message("t", kind, got or text)])

    # The generator's dimensions (F-20261128-kcwz; stream-common :64, :72). Digit scripts: ASCII, fullwidth,
    # Arabic-Indic, Devanagari, mathematical bold, Nag Mundari (Unicode 15, row K2).
    SCRIPTS = tuple("".join(chr(z + i) for i in range(10)) for z in (0x30, 0xFF10, 0x660, 0x966, 0x1D7CE, 0x1E4F0))
    SPACES = (" ", "\xa0", "\t", " ", " ", "　")
    TRACKED = ("tests/helpers.py", "tests/test_helpers_fixture.py", ".strict-delivery/mutants/CI2.py")
    SEEDS = 480

    def flip(self, rng, text):
        return "".join(c.upper() if rng.random() < 0.5 else c.lower() for c in text)

    def number(self, rng, script=None):
        script = script or rng.choice(self.SCRIPTS)
        size = rng.choice((1, 2, 3, 6, rng.randint(1, 6), 4300, 4301)) if rng.random() < 0.1 else rng.randint(1, 6)
        n = "".join(rng.choice(script) for _ in range(size))
        if rng.random() < 0.3:
            n += rng.choice(("-", " - ", "–", "\xa0— ")) + "".join(rng.choice(script) for _ in range(3))
        return n

    def generated_paths(self):
        """Path parts (row N1): every one but a tracked file's exact spelling; ``draw`` also case-flips them."""
        base = os.path.basename(REPO)
        return ("helpers.py", "test_helpers_fixture.py", "CI2.py", "tests/helpers.py", "Tests/Helpers.py",
                "TESTS/HELPERS.PY", "tests/helpers.PY", "./tests/helpers.py", "../%s/tests/helpers.py" % base,
                "tests/../tests/helpers.py", "tests//helpers.py", "tests\\helpers.py", REPO + "/tests/helpers.py",
                os.fsdecode(b"tests/helpers\xff.py"), "tests/hеlpers.py", "ｔests/helpers.py",
                "tests/helpers.py​", "other/dir/helpers.py", "docs/notes.md", ".strict-delivery/mutants/CI2.py")

    def families(self):
        """``{label: function(rng) -> (spelling, kind)}``; kind None marks the accepted form."""
        def cite(rng, path=None, sep=None, script=None):
            path = path if path is not None else rng.choice(self.generated_paths())
            if rng.random() < 0.5:
                path = self.flip(rng, path)
            ws = lambda: rng.choice(("",) * 3 + self.SPACES)  # noqa: E731
            parts = [path, ws(), sep or rng.choice((":", "#", "#L", "L", "#l", "l")), ws(), self.number(rng, script)]
            if parts[0] in self.TRACKED and parts[1:4] == ["", ":", ""] and parts[4].isascii():
                parts[2] = "#"  # the accepted form exactly: make it one refused spelling
            return "".join(parts), "cite"

        def word(rng, w):
            seps = "".join(rng.choice(self.SPACES + ("#", ":", "(", ".")) for _ in range(rng.randint(0, 3)))
            return self.flip(rng, w) + seps + self.number(rng), "prose"

        out = {}
        for sep in (":", "#", "#L", "L"):
            out["i sep %s" % sep] = lambda rng, sep=sep: cite(rng, sep=sep)
        for k, script in enumerate(self.SCRIPTS):
            out["i script %d" % k] = lambda rng, script=script: cite(rng, script=script)
        out["i tracked path"] = lambda rng: cite(rng, path=rng.choice(self.TRACKED))
        for w in ("line", "lines", "ln", "l.", "no", "no."):
            out["ii word %s" % w] = lambda rng, w=w: word(rng, w)
        out["ii L"] = lambda rng: (self.flip(rng, "L") + self.number(rng)[:1] * 2 + self.number(rng), "prose")
        for w in ("is", "was", "at", "number", "no", "no."):
            out["ii after %s" % w] = lambda rng, w=w: (self.flip(rng, rng.choice(("line", "lines", "l."))) + rng.choice(
                self.SPACES) + self.flip(rng, w) + rng.choice(self.SPACES) + self.number(rng), "prose")
        for s in ("st", "nd", "rd", "th"):
            out["iii %s" % s] = lambda rng, s=s: ("".join(rng.choice(rng.choice(self.SCRIPTS)) for _ in range(
                rng.choice((1, 3, 6, 4301)))) + self.flip(rng, s) + "".join(rng.choice(self.SPACES) for _ in range(
                    rng.randint(0, 3))) + self.flip(rng, rng.choice(("line", "lines"))), "ordinal")
        out["accepted"] = lambda rng: (None, None)
        return out

    def test_c2_generated_spellings_are_refused_and_the_accepted_form_is_accepted(self):
        """The seeded generated-input test over families (i)-(iii) x separators x digit scripts x case (rows C1, C2,
        K1, K2, N1): seed ``s`` draws family ``s`` mod the family count, plants the drawn spelling as a new line of a
        copy of one real transcript (between two of its lines, after a non-separator lead, before a non-digit tail)
        and checks the copy with ``problems``, the check the real-transcript test runs. A refused draw gives exactly
        its named message; an accepted draw (a listed cite of ``tests/helpers.py`` at the copy line, planted in a
        transcript with no cite) gives none, alone or next to a refused draw. The seed is in every failure text."""
        families = self.families()
        labels = sorted(families)
        at = self.read(os.path.join(REPO, "tests", "helpers.py")).split("\n").index("        " + self.COPY_LINE) + 1
        plain = sorted(set(self.TRANSCRIPTS) - set(self.CITES))
        for seed in range(self.SEEDS):
            rng = random.Random(seed)
            label = labels[seed % len(labels)]
            spelling, kind = families[label](rng)
            name = rng.choice(plain if spelling is None else self.TRANSCRIPTS)
            wanted, want, plants = self.CITES.get(name, []), [], []
            if spelling is None:
                wanted, plants = [("tests/helpers.py", self.COPY_LINE)], ["tests/helpers.py:%d" % at]
                if rng.random() < 0.5:
                    spelling, kind = families[rng.choice([b for b in labels if b != "accepted"])](rng)
            if spelling is not None:
                plants.append(spelling)
                want = [self.message(name, kind, spelling)]
            lines = self.read(os.path.join(self.MUTATIONS, name)).split("\n")
            for plant in plants:
                lines.insert(rng.randint(1, len(lines)), rng.choice(("`", "- ", "x ", "> ")) + plant
                             + rng.choice(("`", " ok", ").", ",", " x")))
            text = "\n".join(lines)
            with self.subTest(seed=seed, family=label, transcript=name, plants=plants):
                self.assertEqual(self.problems(name, text, wanted), want,
                                 "seed %d family %s transcript %s plants %r" % (seed, label, name, plants))


class ParentProbe(GitIsolatedTestCase):
    """A parent test case of the shape ``run_real`` runs: ``self.root`` is a repository of its own (F-20261126-hk6k). A module-level
    class, not one nested in ``MemberOracleTest``: the scan of tests/*.py names a creation's class by its module attribute
    (F-20261213-fyiu)."""
    def setUp(self):
        super().setUp()
        self.root = make_repo(self.work)


class MemberOracleTest(Base):
    """Row L2: every oracle in tests/ that observes ``.git`` bytes, mtimes or the index across a probe, found by
    grep (mtime, st_mtime, getmtime, index, "writes nothing", snapshot); one test per member. A member is
    immune when the probe a test takes with ``helpers.git`` (status, ls-files, diff) leaves the member's
    measurement unchanged on a stat-dirty fixture; ``teeth`` shows the measurement does see a plain
    ``git status``'s rewrite (the oracle stays as strict as before), except for the content-level members.

    Members (file: test):
      1 test_gate_index.py: Writes.test_gate_writes_nothing (size and mtime of every entry, .git included)
      2 test_hook_entry.py: PostReadTest.test_no_config_noop (sha256 of every file, .git included; Task R3.1 retired
        test_post_read_writes_nothing and this test carries its snapshot oracle)
      3 test_claims_lib.py: ArgvChunkTests.test_large_claim_file_gives_verdicts, test_invariants_hold_across_chunks,
        test_failure_in_a_later_chunk (index_state: bytes and mtime of .git/index)
      4 test_gitinfo.py: test_dirty_paths_does_not_write_the_index (DP12, index bytes)
      5 test_gitinfo.py: test_does_not_write_the_index (CP20, index bytes)
      6 test_gitinfo.py: test_changed_paths_index_settings (CP14, ``ls-files -s``)
      7 test_checkpoints_lib.py: test_records_at_writes_nothing (RA20, status and ``ls-files -s``)
      8 test_gate_context.py: Receipts.test_gate_writes_nothing (RC26, mtimes outside .git and status)
      9 test_gate_cleanup.py: test_cleanup_gate_writes_nothing (OUT5) and test_gate_evidence.py: test_gate_writes_nothing
        (C10): status text only
     10 test_gate_streams.py: test_inside_pre_commit_hook_environment (BS18, real index bytes after a gate run)
     11 test_self_adoption.py: listing() (size, mode, mtime of this checkout's hooks directory, H3)
     12 test_drift_lib.py: Arguments.test_stream_errors_writes_nothing and test_status_probe_writes_nothing (``probe()``:
        status with explicit optional locks off, HEAD, index st_mtime_ns)
     13 test_drift_cli.py: test_report_writes_nothing (drift_fx.snapshot: sha256 of every path, .git included)
     14 test_gate_drift_rows.py: test_gate_writes_nothing (the same snapshot)
     15-22 test_claims_lib.py StagedBlobIdTests: test_conversion_cases_match_git_add, test_f1_reproducer_crlf_in_index_is_fresh,
        test_lf_file_and_spaces_and_dash, test_non_regular_is_stale_and_never_staged (found by the search: it also goes
        through ``verdict``), test_tab_and_newline_paths, test_no_index_entry_yet,
        test_index_from_git_index_file_is_read_and_unchanged, test_temp_index_removed_on_every_exit (index bytes
        before and after the production call, ``index_bytes``/``verdict``)
     23 test_context_cli.py Process.test_cli_leaves_index_alone (C46: ``ls-files --stage`` and the GIT_INDEX_FILE copy)
     24 test_hook_bash.py CommandShapeTest.test_hook_writes_nothing_in_repo (PB24: status text, ``--untracked-files=all``,
        before and after one hook run; pinned to its real source by test_member24_hook_bash_status_text)
     25 test_init.py TestPieces.test_hooks_idempotent_mtime (ID2, HK7: st_mtime_ns of ``.git/hooks/pre-commit`` across two
        ``init apply`` runs; F-20261129-w4en)
     26 test_docmove.py snap(): the tree without ``.git`` plus ``ls-files -s`` as ``.git/index`` (12 tests, content-level)
     27 test_docmove_path_matrix.py PathMatrixTest.snap(top, git_index=True): the same shape (18 tests, which run or read the
        shared cells; content-level)
     28 test_init.py snapshot(): path, mode and bytes of every entry of the root, ``.git`` included (3 tests)
     29 test_doctor_registers.py TestProtection.test_doctor_writes_nothing (doctor_base.snap: size, sha256 and mtime_ns of
        every entry of the repository, ``.git`` included) and test_doctor_existing.py TestReadOnly.test_ro_snapshot_and_guards
        (the same snap, plus ``TestReadOnly.index_bytes``: the bytes of ``.git/index`` read before and after one
        ``doctor.existing`` call; the test takes no ``helpers.git`` probe between its readings, CIF1)
     30 test_upgrade.py snap(path): mode, size, sha256 (or link target) and mtime_ns of every entry, ``.git`` included (36 tests
        of test_upgrade.py, F-20261214-ffug)
     31 test_upgrade_apply.py snap_safe(path): the same shape with the file bytes, an unreadable file by mode and size
        (TestPlanCheckMoment.test_plan_check_moment_generated, F-20261214-ffug)
     32 test_init_e2e.py tree_hash(root): name, mode and bytes of every entry, ``.git`` included except its index file, plus
        the text of ``ls-files -s`` (content-level; InitE2ETest.test_collision_writes_nothing, F-20261216-fzpk)
     Members 15-23 and 25 are checked by running the real test itself on a stat-dirty fixture (``run_real``). The complete list,
     per test with the checked non-members and their reasons, is LISTED_TESTS; ``test_member_list_is_complete`` compares
     it per test (a test that names an oracle pattern itself or through a helper of its file), not per file.
     Member 8 is also pinned to its real test's source and teeth by test_member8_real_test_is_the_measured_one.
    ``git diff`` is not a status probe: it refreshes a stat-dirty index even under GIT_OPTIONAL_LOCKS=0 (measured, and
    noted at test_gitinfo.py CP14), so no member's setup may probe with ``diff`` between its two measurements.
    Not members (no .git in the measurement, grep-checked): test_detect snapshot (a plain directory), test_claims_cli
    snap, test_continue_cli snap, test_decisions_cli snap, test_questions_cli snap, test_findings_cli snapshot
    (all skip .git), test_claims_cli V-8 (the claim file's mtime)."""

    def immune(self, measure, teeth=True):
        root = self.stat_dirty_repo()
        before = measure(root)
        git(root, "status", "--porcelain")
        git(root, "status")
        git(root, "ls-files", "-s")
        self.assertEqual(measure(root), before)
        if teeth:
            self.assertEqual(raw(root, "status", "--porcelain")[0], 0)
            self.assertNotEqual(measure(root), before, "the measurement does not see a plain status's index rewrite")

    def test_member1_gate_index_snapshot(self):
        from tests import test_gate_index
        self.immune(test_gate_index.snapshot)

    def test_member2_hook_entry_snapshot(self):
        from tests import test_hook_entry
        self.immune(lambda root: test_hook_entry.PostReadTest.snapshot(None, root))

    def test_member3_claims_lib_index_state(self):
        from tests import test_claims_lib
        self.immune(lambda root: test_claims_lib.ArgvChunkTests.index_state(types.SimpleNamespace(root=root)))

    def test_member4_gitinfo_dirty_paths_index_bytes(self):
        self.immune(lambda root: index_state(root)[0])

    def test_member5_gitinfo_commit_paths_index_bytes(self):
        self.immune(lambda root: index_state(root)[0])

    def test_member6_gitinfo_ls_files_stage(self):
        self.immune(lambda root: raw(root, "ls-files", "-s")[1], teeth=False)

    def test_member7_checkpoints_status_and_ls_files(self):
        self.immune(lambda root: (raw(root, "status", "--porcelain", "--untracked-files=all", optional_locks=False)[1],
                                  raw(root, "ls-files", "-s")[1]), teeth=False)

    def test_member8_gate_context_mtimes_and_status(self):
        def snap(root):
            out = {}
            for base, dirs, files in os.walk(root):
                dirs[:] = [d for d in dirs if d != ".git"]
                for n in dirs + files:
                    p = os.path.join(base, n)
                    out[p] = os.lstat(p).st_mtime_ns
            return out, raw(root, "status", "--porcelain", "--untracked-files=all", optional_locks=False)[1]
        self.immune(snap, teeth=False)

    def test_member10_gate_streams_real_index_bytes(self):
        self.immune(lambda root: index_state(root)[0])

    def test_member11_self_adoption_hooks_listing(self):
        from tests import test_self_adoption
        self.immune(lambda root: test_self_adoption.listing(os.path.join(root, ".git", "hooks")), teeth=False)

    def test_member9_status_text_oracles(self):
        self.immune(lambda root: git(root, "status", "--porcelain", "--untracked-files=all"), teeth=False)

    def test_member12_drift_lib_probe(self):  # tests/test_drift_lib.py Arguments.test_stream_errors_writes_nothing
        from tests import test_drift_lib

        def measure(root):
            with mock.patch.dict(test_drift_lib.G, {"root": root}):
                return test_drift_lib.Arguments.probe()
        self.immune(measure)

    def test_member13_drift_cli_snapshot(self):  # tests/test_drift_cli.py test_report_writes_nothing (sha256, .git included)
        from tests import test_drift_cli
        self.immune(test_drift_cli.snapshot)

    def test_member14_gate_drift_rows_snapshot(self):  # tests/test_gate_drift_rows.py test_gate_writes_nothing (same)
        from tests import test_gate_drift_rows
        self.immune(test_gate_drift_rows.snapshot)

    def test_member24_hook_bash_status_text(self):  # tests/test_hook_bash.py CommandShapeTest.test_hook_writes_nothing_in_repo
        """Member 24 (F-20261129-74cu) measures the text of ``git status --porcelain --untracked-files=all`` through
        ``helpers.git`` (optional locks off) before and after one hook run. The real test is pinned to that measurement;
        the measurement is unchanged by a probe on a stat-dirty fixture (a status text does not show an index
        refresh) and does see a changed tracked file and a new file (it stays as strict as before)."""
        import inspect as _inspect
        from tests import test_hook_bash
        src = _inspect.getsource(test_hook_bash.CommandShapeTest.test_hook_writes_nothing_in_repo)
        self.assertEqual(src.count('git(self.R, "status", "--porcelain", "--untracked-files=all")'), 2)
        self.assertIs(test_hook_bash.git, git)

        def measure(root):
            return git(root, "status", "--porcelain", "--untracked-files=all")
        self.immune(measure, teeth=False)
        root = self.stat_dirty_repo("dirty24")
        before = measure(root)
        self.assertEqual(before, "")
        self.write(root, ".strict-delivery/config.yml", b"changed\n")
        self.assertEqual(measure(root), "M .strict-delivery/config.yml")
        self.write(root, "new.txt", b"x")
        self.assertIn("?? new.txt", measure(root))

    def test_member8_real_test_is_the_measured_one(self):
        """Member 8 is measured above by a copy of the snapshot; this pins the real test to the same shape: the walk
        leaves out ``.git`` (so a probe's index rewrite cannot show in it) and the status goes through ``helpers.git``
        (optional locks off), and the copy sees a touched file, a new file and a changed status (teeth)."""
        import inspect as _inspect
        from tests import test_gate_context
        src = _inspect.getsource(test_gate_context.Receipts.test_gate_writes_nothing)
        self.assertIn('dirs[:] = [d for d in dirs if d != ".git"]', src)
        self.assertIn('os.lstat(p).st_mtime_ns', src)
        self.assertIn('git(self.fx, "status", "--porcelain", "--untracked-files=all")', src)
        self.assertIs(test_gate_context.git, git)
        root = self.stat_dirty_repo()

        def snap():
            out = {}
            for base, dirs, files in os.walk(root):
                dirs[:] = [d for d in dirs if d != ".git"]
                for n in dirs + files:
                    p = os.path.join(base, n)
                    out[p] = os.lstat(p).st_mtime_ns
            return out, git(root, "status", "--porcelain", "--untracked-files=all")
        before = snap()
        git(root, "status")
        git(root, "ls-files", "-s")
        self.assertEqual(snap(), before)
        cfg = os.path.join(root, ".strict-delivery", "config.yml")
        os.utime(cfg, (2, 2))
        self.assertNotEqual(snap(), before)
        os.utime(cfg, (1, 1))
        self.assertEqual(snap(), before)
        self.write(root, "new.txt", b"x")
        self.assertNotEqual(snap(), before)

    # Members 15-23 (F-20261125-765j): the real test is run on a fixture whose tracked files are all stat-dirty (so a
    # plain ``git status`` would rewrite ``.git/index``), unchanged, through its own oracle; one test per member.
    def run_real(self, module, cls, name):
        """Run ``module.cls.name`` itself (its own fixture, its own oracle, no assertion changed) with every tracked
        file of its repository made stat-dirty right after ``setUp``; the fixture is proven dirty (a plain status
        rewrites the index) before the test body runs. Fails unless that one test ran and passed."""
        parent = getattr(module, cls)

        class Dirty(parent):
            def setUp(self):
                super().setUp()
                dirty(self.root)
                before = index_state(self.root)[0]
                rc, _, _ = raw(self.root, "status", "--porcelain")  # plain: refreshes (the teeth of the fixture)
                assert rc == 0 and index_state(self.root)[0] != before, "the fixture is not stat-dirty"
                dirty(self.root)

        result = unittest.TestResult()
        Dirty(name).run(result)
        self.assertEqual(result.testsRun, 1)
        self.assertEqual((result.failures, result.errors, result.skipped), ([], [], []), result.failures + result.errors)

    def test_member15_claims_lib_conversion_cases(self):
        self.run_member(15)

    def test_member16_claims_lib_f1_reproducer(self):
        self.run_member(16)

    def test_member17_claims_lib_lf_spaces_dash(self):
        self.run_member(17)

    def test_member18_claims_lib_non_regular(self):
        self.run_member(18)

    def test_member19_claims_lib_tab_and_newline_paths(self):
        self.run_member(19)

    def test_member20_claims_lib_no_index_entry_yet(self):
        self.run_member(20)

    def test_member21_claims_lib_git_index_file(self):
        self.run_member(21)

    def test_member22_claims_lib_temp_index_removed(self):
        self.run_member(22)

    def test_member23_context_cli_leaves_index_alone(self):
        self.run_member(23)

    def test_member25_init_hooks_idempotent_mtime(self):  # F-20261129-w4en: the measurement lives inside the real test
        self.run_member(25)

    # Members 26-29 (F-20261129-w4en): module-level measurements, checked as members 1-14 are.
    def index_teeth(self, measure):
        """Teeth of a content-level member (an ``ls-files -s`` text, which no probe changes): the measurement does see a
        change of the index's content (a tracked path dropped from the index, the file kept in the work tree)."""
        root = self.stat_dirty_repo("teeth")
        before = measure(root)
        git(root, "rm", "--cached", "-q", "--", ".strict-delivery/config.yml")
        self.assertNotEqual(measure(root), before, "the measurement does not see the index's content")

    def test_member26_docmove_snap_ls_files_stage(self):  # tests/test_docmove.py snap(root)
        from tests import test_docmove
        self.immune(test_docmove.snap, teeth=False)
        self.index_teeth(test_docmove.snap)

    def test_member27_docmove_path_matrix_snap_ls_files_stage(self):  # tests/test_docmove_path_matrix.py snap(top, True)
        from tests import test_docmove_path_matrix
        self.immune(test_docmove_path_matrix.PathMatrixTest.snap, teeth=False)
        self.index_teeth(test_docmove_path_matrix.PathMatrixTest.snap)

    def test_member28_init_snapshot_bytes_of_every_entry(self):  # tests/test_init.py snapshot(root), .git included
        from tests import test_init
        self.immune(test_init.snapshot)

    def test_member29_doctor_base_snap(self):  # tests/doctor_base.py snap(path): sha256, size and mtime_ns, .git included
        from tests import doctor_base
        self.immune(doctor_base.snap)

    # Members 30 and 31 (F-20261214-ffug): the two snapshot helpers of the upgrade tests (Task 4e.1), each read every entry of a
    # repository, ``.git`` included (``os.walk`` with no skip), so the mtime of ``.git/index`` is part of what they compare.
    def test_member30_upgrade_snap(self):  # tests/test_upgrade.py snap(path): mode, size, sha256 and mtime_ns, .git included
        from tests import test_upgrade
        self.immune(test_upgrade.snap)

    def test_member31_upgrade_apply_snap_safe(self):  # tests/test_upgrade_apply.py snap_safe(path): the same shape, file bytes
        from tests import test_upgrade_apply
        self.immune(test_upgrade_apply.snap_safe)

    # Member 32 (F-20261216-fzpk): the snapshot of test_collision_writes_nothing reads every entry of the repository, the git
    # directory included, except the index file, which it replaces by the text of ``ls-files -s`` (a content-level member,
    # checked as members 26 and 27 are: immune to the probes, and it sees a change of what the index holds).
    def test_member32_init_e2e_tree_hash(self):  # tests/test_init_e2e.py tree_hash(root)
        from tests import test_init_e2e
        self.immune(test_init_e2e.tree_hash, teeth=False)
        self.index_teeth(test_init_e2e.tree_hash)

    def run_member(self, number):
        """Members 15-23 and 25: the real test, by the table ``REAL_MEMBERS`` (module, class, test method)."""
        module, cls, name = REAL_MEMBERS[number]
        self.run_real(importlib.import_module("tests." + module), cls, name)

    # F-20261126-hk6k: ``run_real`` fails when the real test fails, errors or skips (teeth: a deliberately failing,
    # erroring and skipping parent test case, and each of the nine real tests replaced by such a body).
    BODIES = {
        "failure": lambda self: self.fail("deliberate failure"),
        "error": lambda self: (_ for _ in ()).throw(RuntimeError("deliberate error")),
        "skip": lambda self: self.skipTest("deliberate skip"),
        "pass": lambda self: None,
    }

    def probe_module(self, mode):
        probe = type("Probe", (ParentProbe,), {"test_body": self.BODIES[mode]})
        return types.SimpleNamespace(Probe=probe)

    def test_run_real_fails_when_the_real_test_fails_errors_or_skips(self):
        self.run_real(self.probe_module("pass"), "Probe", "test_body")  # a passing real test passes
        for mode in ("failure", "error", "skip"):
            with self.subTest(mode=mode), self.assertRaises(AssertionError):
                self.run_real(self.probe_module(mode), "Probe", "test_body")

    def test_each_of_members_15_23_fails_when_its_real_test_fails(self):  # members 15-23 and 25 (25: F-20261129-w4en)
        self.assertEqual(sorted(REAL_MEMBERS), list(range(15, 24)) + [25])
        for number, (module, cls, name) in sorted(REAL_MEMBERS.items()):
            mod = importlib.import_module("tests." + module)
            for mode in ("failure", "error", "skip"):
                with self.subTest(member=number, mode=mode), mock.patch.object(getattr(mod, cls), name, self.BODIES[mode]):
                    with self.assertRaises(AssertionError):
                        self.run_member(number)

    def test_members_15_23_oracles_see_a_plain_status(self):
        """Teeth of 15-23: their oracles (``StagedBlobIdTests.index_bytes``, the ``ls-files --stage`` and copy bytes of
        member 23) do see the rewrite a plain status makes, so a green member means the probe-free run left it alone."""
        from tests import test_claims_lib
        root = self.stat_dirty_repo()
        case = types.SimpleNamespace(root=root)
        before = test_claims_lib.StagedBlobIdTests.index_bytes(case)
        git(root, "status", "--porcelain")
        self.assertEqual(test_claims_lib.StagedBlobIdTests.index_bytes(case), before)
        self.assertEqual(raw(root, "status", "--porcelain")[0], 0)
        self.assertNotEqual(test_claims_lib.StagedBlobIdTests.index_bytes(case), before)

    def test_member_list_is_complete(self):  # per test, not per file: an unlisted test of a listed file fails here
        self.assertEqual(unlisted_oracle_tests(os.path.join(REPO, "tests")), set())

    def test_member_list_is_exact_about_its_labels(self):  # every label is a member number or a checked non-member reason
        for key, label in LISTED_TESTS.items():
            with self.subTest(key):
                self.assertRegex(label, r"^(M\d+|N-(env|own-mtime|plain-dir|tree-without-git|exists|state-file"
                                        r"|writes-index|call-form|reads-mtime))$")
        self.assertEqual(sorted({int(v[1:]) for v in LISTED_TESTS.values() if v.startswith("M")}), list(range(1, 33)))

    def test_oracle_closure_has_teeth_for_every_branch(self):
        """F-20261126-eid2: every branch of the call closure of ``oracle_tests`` (which functions a test reaches by name):
        a method calling a method of its class, a method calling a module-level function, a module-level test calling a
        module-level function or a method of any class, two links, a cycle; and what it must NOT follow (a method of
        another class), a helper nobody calls, a file that is not a test file and this file."""
        mtime = "'st_mtime'"
        body = (
            "def mod_helper():\n    return %(m)s\n"
            "def far():\n    return mod_helper()\n"
            "def loop_a():\n    loop_b()\n"
            "def loop_b():\n    loop_a()\n    return %(m)s\n"
            "def unused():\n    return %(m)s\n"
            "def test_module_calls_module():\n    mod_helper()\n"
            "def test_module_calls_method():\n    method_only()\n"
            "class Other:\n    def method_only(self):\n        return %(m)s\n"
            "    def other_class_only(self):\n        return %(m)s\n"
            "class T:\n"
            "    def same(self):\n        return %(m)s\n"
            "    def test_same_class(self):\n        self.same()\n"
            "    def test_module_level_helper(self):\n        mod_helper()\n"
            "    def test_two_links(self):\n        far()\n"
            "    def test_cycle(self):\n        loop_a()\n"
            "    def test_other_class_is_not_followed(self):\n        self.other_class_only()\n"
            "    def test_calls_nothing(self):\n        pass\n"
        ) % {"m": mtime}
        with tempfile.TemporaryDirectory(dir=self.tmp) as d:
            self.write(d, "test_closure.py", body.encode())
            self.write(d, "helper_closure.py", body.encode())  # not a test file
            self.write(d, "test_helpers_fixture.py", body.encode())  # this file is the oracle's own
            got = set(oracle_tests(d))
        want = {"test_closure.py::" + n for n in (
            "test_module_calls_module", "test_module_calls_method", "T.test_same_class", "T.test_module_level_helper",
            "T.test_two_links", "T.test_cycle")}
        self.assertEqual(got, want)

    def test_oracle_nested_names_resolve_per_enclosing_function(self):
        """F-20261128-m9d8 (row O1): a nested function is reached only from inside the function that defines it, so a
        nested ``setup`` in one test never makes another test's own ``setup(...)`` (or a test with none) reach it;
        a nested function still reaches its sibling, a module-level helper and a method of its class."""
        body = (
            "def mod_helper():\n    return 'st_mtime'\n"
            "def test_mod_own_nested():\n    def h():\n        return 'st_mtime'\n    h()\n"
            "def test_mod_other_nested():\n    h()\n"
            "class T:\n"
            "    def meth(self):\n        return 'st_mtime'\n"
            "    def test_a_own_nested(self):\n        def setup():\n            return 'st_mtime'\n        setup()\n"
            "    def test_b_own_quiet_nested(self):\n        def setup():\n            return 0\n        setup()\n"
            "    def test_c_no_nested_of_its_own(self):\n        setup()\n"
            "    def test_d_nested_reaches_its_sibling(self):\n        def inner():\n            return helper2()\n"
            "        def helper2():\n            return 'st_mtime'\n        inner()\n"
            "    def test_e_nested_reaches_module_helper(self):\n        def outer():\n            mod_helper()\n"
            "        outer()\n"
            "    def test_f_nested_reaches_method(self):\n        def via():\n            self.meth()\n        via()\n"
            "    def test_g_calls_another_tests_nested(self):\n        helper2()\n        inner()\n"
            "class U:\n"
            "    def test_u_other_class_same_nested_name(self):\n        def setup():\n            return 0\n"
            "        setup()\n"
        )
        with tempfile.TemporaryDirectory(dir=self.tmp) as d:
            self.write(d, "test_nested.py", body.encode())
            got = set(oracle_tests(d))
        self.assertEqual(got, {"test_nested.py::" + n for n in (
            "test_mod_own_nested", "T.test_a_own_nested", "T.test_d_nested_reaches_its_sibling",
            "T.test_e_nested_reaches_module_helper", "T.test_f_nested_reaches_method")})

    def test_member_list_has_teeth(self):  # a new test that names a pattern is found, in a new file or a listed one
        for pattern in ORACLE_PATTERNS:
            body = "class T:\n    def helper(self):\n        return %r\n    def test_new(self):\n        self.helper()\n" % pattern
            with self.subTest(pattern=pattern), tempfile.TemporaryDirectory(dir=self.tmp) as d:
                self.write(d, "test_new_oracle.py", body.encode())
                self.write(d, "test_quiet.py", b"class T:\n    def test_q(self):\n        pass\n")
                # a listed file: its listed test is accepted, a new test next to it is found
                self.write(d, "test_gitinfo.py", (
                    "class DirtyPaths:\n    def test_dirty_paths_does_not_write_the_index(self):\n        x = %r\n"
                    "    def test_added_later(self):\n        x = %r\n" % (pattern, pattern)).encode())
                self.assertEqual(unlisted_oracle_tests(d), {"test_new_oracle.py::T.test_new",
                                                            "test_gitinfo.py::DirtyPaths.test_added_later"})
        with tempfile.TemporaryDirectory(dir=self.tmp) as d:  # the drift_fx snapshot is an oracle of ``.git`` bytes
            self.write(d, "test_drifty.py", b"from tests.drift_fx import snapshot\n\nclass T:\n    def test_d(self):\n"
                                            b"        snapshot('.')\n")
            self.write(d, "test_plain.py", b"class T:\n    def test_d(self):\n        snapshot('.')\n")
            self.assertEqual(unlisted_oracle_tests(d), {"test_drifty.py::T.test_d"})


REAL_MEMBERS = {
    15: ("test_claims_lib", "StagedBlobIdTests", "test_conversion_cases_match_git_add"),
    16: ("test_claims_lib", "StagedBlobIdTests", "test_f1_reproducer_crlf_in_index_is_fresh"),
    17: ("test_claims_lib", "StagedBlobIdTests", "test_lf_file_and_spaces_and_dash"),
    18: ("test_claims_lib", "StagedBlobIdTests", "test_non_regular_is_stale_and_never_staged"),
    19: ("test_claims_lib", "StagedBlobIdTests", "test_tab_and_newline_paths"),
    20: ("test_claims_lib", "StagedBlobIdTests", "test_no_index_entry_yet"),
    21: ("test_claims_lib", "StagedBlobIdTests", "test_index_from_git_index_file_is_read_and_unchanged"),
    22: ("test_claims_lib", "StagedBlobIdTests", "test_temp_index_removed_on_every_exit"),
    23: ("test_context_cli", "Process", "test_cli_leaves_index_alone"),
    25: ("test_init", "TestPieces", "test_hooks_idempotent_mtime"),
}

ORACLE_PATTERNS = ("st_mtime", "getmtime", ".git/index", '".git", "index"', "GIT_OPTIONAL_LOCKS", "writes_nothing")


def dirty(root):
    """Make every tracked file of ``root`` stat-dirty with equal content (mtime 1)."""
    for rel in rawok(root, "ls-files").splitlines():
        os.utime(os.path.join(root, rel), (1, 1))


def oracle_tests(tests_dir):
    """``{"file::Class.test": patterns}``: every test function of every ``test_*.py`` under ``tests_dir`` (this file
    excepted) whose own source, or the source of any function of the same file it calls by name (transitively, helpers
    of its class or of the module; a nested function only from inside the function that defines it, so a nested name
    another test shares is never reached), names an oracle pattern (an mtime, ``.git/index``, ``GIT_OPTIONAL_LOCKS``, a
    "writes nothing" test) or, in a file importing ``tests.drift_fx``, calls its ``snapshot`` (a hash of ``.git``)."""
    out = {}
    for name in sorted(os.listdir(tests_dir)):
        if not (name.startswith("test_") and name.endswith(".py")) or name == "test_helpers_fixture.py":
            continue
        with open(os.path.join(tests_dir, name), encoding="utf-8") as fh:
            text = fh.read()
        lines = text.split("\n")
        defs = []

        def walk(node, prefix, cls, fn):  # fn: the qualified name of the nearest enclosing function, or None
            for ch in ast.iter_child_nodes(node):
                if isinstance(ch, ast.ClassDef):
                    walk(ch, prefix + ch.name + ".", ch.name, fn)
                elif isinstance(ch, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    defs.append((prefix + ch.name, cls, ch, fn))
                    walk(ch, prefix + ch.name + ".", cls, prefix + ch.name)
        walk(ast.parse(text), "", None, None)
        by_simple = {}
        for q, c, n, f in defs:
            by_simple.setdefault(n.name, []).append((q, c, f))
        direct, calls = {}, {}
        for q, c, n, f in defs:
            seg = "\n".join(lines[n.lineno - 1:n.end_lineno])
            direct[q] = [p for p in ORACLE_PATTERNS if p in seg]
            calls[q] = set()
            for sub in ast.walk(n):
                if isinstance(sub, ast.Call):
                    calls[q].add(getattr(sub.func, "attr", getattr(sub.func, "id", "")))
            if "snapshot" in calls[q] and "tests.drift_fx" in text:
                direct[q].append("drift_fx.snapshot")
        for q, c, n, f in defs:
            if not n.name.startswith("test"):
                continue
            seen, todo, hit = set(), [q], set()
            while todo:
                cur = todo.pop()
                if cur in seen:
                    continue
                seen.add(cur)
                hit.update(direct[cur])
                for called in calls[cur]:  # F-20261128-m9d8: a nested function only from inside its enclosing function
                    todo.extend(q2 for q2, c2, f2 in by_simple.get(called, []) if (c2 == c or c2 is None or c is None)
                                and (f2 is None or cur == f2 or cur.startswith(f2 + ".")))
            if hit:
                out[name + "::" + q] = sorted(hit)
    return out


def unlisted_oracle_tests(tests_dir):
    return set(oracle_tests(tests_dir)) - set(LISTED_TESTS)


# Every test that names an oracle pattern, with its member number (M) or the reason it is a checked non-member:
# N-env: sets or copies ``.git/index`` as an input (``GIT_INDEX_FILE``), compares no index bytes or mtimes across a probe;
# N-own-mtime: the test sets the mtime itself; N-plain-dir: snapshot of a plain directory or of a tree without ``.git``;
# N-tree-without-git: a snapshot that skips ``.git``, or a verdict check whose name only says "writes nothing" (no
# snapshot, no ``.git`` in what it compares); N-exists: only the existence of a file in a repository of its own;
# N-state-file: compares the bytes, mtime and directory listing of a hook state file in the test's data directory (its
# snap() never reads ``.git``), so a probe's rewrite of the repository's index cannot change what it compares;
# N-writes-index: sets ``GIT_OPTIONAL_LOCKS=1`` (test_githooks ``fsmon_prime``) so that a setup ``git status`` writes
# ``.git/index`` on purpose, and compares no index bytes or mtimes across a probe;
# N-call-form: pins the arguments of a call (for example its ``extra_env``) and compares no bytes or mtimes;
# N-reads-mtime: compares the mtime of a work-tree file it did not set, never of a path under ``.git``.
LISTED_TESTS = {
    "test_gate_index.py::Writes.test_gate_writes_nothing": "M1",
    "test_hook_entry.py::PostReadTest.test_no_config_noop": "M2",
    "test_claims_lib.py::ArgvChunkTests.test_failure_in_a_later_chunk": "M3",
    "test_claims_lib.py::ArgvChunkTests.test_invariants_hold_across_chunks": "M3",
    "test_claims_lib.py::ArgvChunkTests.test_large_claim_file_gives_verdicts": "M3",
    "test_gitinfo.py::DirtyPaths.test_dirty_paths_does_not_write_the_index": "M4",
    "test_githooks.py::UnstagedPathsTest.test_I1_index_bytes_and_paths_matrix": "M4",
    "test_githooks.py::UnstagedPathsTest.test_I1_not_utf8_name_raw_and_index_bytes": "M4",
    "test_githooks.py::UnstagedPathsTest.test_I1_the_old_call_does_rewrite_a_stat_dirty_index": "M4",
    "test_gitinfo.py::P23dGitinfoTest.test_does_not_write_the_index": "M5",
    "test_gitinfo.py::ChangedPaths.test_changed_paths_index_settings": "M6",
    "test_checkpoints_lib.py::RecordsAt.test_records_at_writes_nothing": "M7",
    "test_gate_context.py::Receipts.test_gate_writes_nothing": "M8",
    "test_gate_cleanup.py::OutputTests.test_cleanup_gate_writes_nothing": "M9",
    "test_gate_evidence.py::InputFailures.test_gate_writes_nothing": "M9",
    "test_gate_streams.py::RowsD.test_inside_pre_commit_hook_environment": "M10",
    "test_hook_bash.py::CommandShapeTest.test_I1_hook_leaves_the_index_bytes_of_a_stat_dirty_repository": "M10",
    "test_self_adoption.py::CopyTest.test_hooks_in_a_disposable_clone": "M11",
    "test_drift_lib.py::Arguments.test_stream_errors_writes_nothing": "M12",
    "test_drift_lib.py::Arguments.test_status_probe_writes_nothing": "M12",
    "test_drift_cli.py::Report.test_report_writes_nothing": "M13",
    "test_gate_drift_rows.py::ProgramLines.test_gate_writes_nothing": "M14",
    "test_claims_lib.py::StagedBlobIdTests.test_conversion_cases_match_git_add": "M15",
    "test_claims_lib.py::StagedBlobIdTests.test_f1_reproducer_crlf_in_index_is_fresh": "M16",
    "test_claims_lib.py::StagedBlobIdTests.test_lf_file_and_spaces_and_dash": "M17",
    "test_claims_lib.py::StagedBlobIdTests.test_non_regular_is_stale_and_never_staged": "M18",
    "test_claims_lib.py::StagedBlobIdTests.test_tab_and_newline_paths": "M19",
    "test_claims_lib.py::StagedBlobIdTests.test_no_index_entry_yet": "M20",
    "test_claims_lib.py::StagedBlobIdTests.test_index_from_git_index_file_is_read_and_unchanged": "M21",
    "test_claims_lib.py::StagedBlobIdTests.test_temp_index_removed_on_every_exit": "M22",
    "test_context_cli.py::Process.test_cli_leaves_index_alone": "M23",
    "test_hook_bash.py::CommandShapeTest.test_hook_writes_nothing_in_repo": "M24",
    "test_claims_lib.py::StagedBlobIdTests.test_racy_entry_is_rehashed": "N-own-mtime",
    "test_claims_lib.py::StagedBlobIdTests.test_repository_without_index_file": "N-exists",
    "test_claims_cli.py::VerifyTests.test_verify_idempotent": "N-reads-mtime",
    "test_claims_cli.py::AddFlagTests.test_add_without_contradiction_writes_nothing": "N-tree-without-git",
    "test_decisions_cli.py::Batch.test_batch_writes_nothing": "N-tree-without-git",
    "test_decisions_cli.py::Overrides.test_ask_fixed_override_writes_nothing": "N-tree-without-git",
    "test_decisions_cli.py::PlanTests.test_ask_one_option_writes_nothing": "N-tree-without-git",
    "test_questions_cli.py::ListOutput.test_list_writes_nothing": "N-tree-without-git",
    "test_hook_context_gate.py::RegenerateI7zq.test_context_gate_cfg_none_writes_nothing": "N-tree-without-git",
    "test_hook_context_gate.py::RegenerateI7zq.test_context_gate_index_refusals": "N-tree-without-git",
    "test_hook_context_gate.py::RegenerateI7zq.test_context_gate_vanished_root_writes_nothing": "N-tree-without-git",
    "test_hook_context_gate.py::RegenerateI7zq.test_regenerate_vanished_root_at_write_writes_nothing": "N-tree-without-git",
    "test_index.py::Overview2.test_regenerate_writes_nothing_on_refusal": "N-tree-without-git",
    "test_index.py::Overview2.test_render_writes_nothing_overview_2": "N-tree-without-git",
    "test_store.py::LoadTest.test_symlinked_register_path_refused_by_create_and_writes_nothing": "N-tree-without-git",
    "test_detect.py::OrderAndEffectTests.test_detect_has_no_side_effects": "N-plain-dir",
    "test_detect.py::OrderAndEffectTests.test_no_side_effects_on_problem_paths": "N-plain-dir",
    "test_detect.py::OrderTests.test_no_side_effects_on_problem_paths": "N-plain-dir",
    "test_detect.py::OrderTests.test_no_side_effects_with_every_source": "N-plain-dir",
    "test_drift_lib.py::MergedAt.test_merged_at_with_git_index_file": "N-env",
    "test_gate_cleanup.py::OutputTests.test_cleanup_in_hook_environment": "N-env",
    "test_gate_context.py::Lists.test_git_config_noise_has_no_effect": "N-env",
    "test_gate_index.py::CleanAndArgs.test_index_with_git_index_file": "N-env",
    "test_githooks.py::CommandsTestTest.test_commands_test_environment": "N-env",
    "test_githooks.py::FlaggedPathsTest.test_flagged_paths_git_failure": "N-env",
    "test_githooks.py::FlaggedPathsTest.test_flagged_paths_index_file": "N-env",
    "test_githooks.py::PreCommitTest.test_fsmonitor_hidden_change_refuses_commit": "N-env",
    "test_githooks.py::PreCommitTest.test_index_file_forms": "N-env",
    "test_githooks.py::PreCommitTest.test_relative_index_file_with_cd_shim": "N-env",
    "test_githooks.py::PreCommitTest.test_shim_under_each_posix_shell": "N-env",
    "test_githooks.py::UnstagedPathsTest.test_unstaged_paths_git_failure": "N-env",
    "test_githooks.py::UnstagedPathsTest.test_unstaged_paths_index_file": "N-env",
    "test_githooks.py::FlaggedPathsTest.test_flagged_paths_ignore_fsmonitor": "N-writes-index",
    "test_githooks.py::PrePushTest.test_pre_push_refuses_fsmonitor_hidden_change": "N-writes-index",
    "test_githooks.py::UnstagedPathsTest.test_unstaged_paths_ignore_fsmonitor": "N-writes-index",
    "test_gitinfo.py::DirtyPaths.test_dirty_paths_call_form": "N-env",
    "test_gitinfo.py::DirtyPaths.test_dirty_paths_inherits_git_index_file": "N-env",
    "test_gitinfo.py::EnvAndFlagsTest.test_repository_env_names_cleared": "N-env",
    "test_gitinfo.py::LastTextTests.test_last_text_call_shape": "N-env",
    "test_gitinfo.py::P23dGitinfoTest.test_ignores_user_config_and_index_file": "N-env",
    "test_gitinfo.py::TrackedFilesTest.test_git_index_file_is_honoured": "N-env",
    "test_gitinfo.py::UpstreamOfTests.test_upstream_of_inherits_index_env": "N-env",
    "test_hook_entry.py::SilentTest.test_inherited_git_env_ignored": "N-env",
    "test_hookio.py::ContextTest.test_inherited_git_env_ignored": "N-env",
    "test_hook_edit.py::ReviewOneTest.test_no_match_leaves_store_unchanged": "N-state-file",
    # from main 3787493 (config 4a-4c): the snapshot of test_managed skips ``.git`` (``if ".git" in d.split(os.sep): continue``);
    # test_render_writes_nothing compares directory listings of a template directory, no repository
    "test_managed.py::ApplyTests.test_apply_precheck_writes_nothing": "N-tree-without-git",
    "test_managed.py::PlanTests.test_plan_writes_nothing": "N-tree-without-git",
    "test_templates.py::TestRender.test_render_writes_nothing": "N-plain-dir",
    # from main c2ba203 (CI3): SwapAfterCheckTest sets the mtime of its own outside file (os.utime) and compares only that file, never .git
    "test_ci_mutants.py::SwapAfterCheckTest.test_a_hard_link_swapped_in_at_every_open_of_the_target_is_never_written_through": "N-own-mtime",
    "test_ci_mutants.py::SwapAfterCheckTest.test_a_hard_link_to_a_file_outside_the_root_keeps_the_outside_bytes_when_the_write_open_is_refused": "N-own-mtime",
    "test_ci_mutants.py::SwapAfterCheckTest.test_a_parent_at_every_depth_swapped_for_a_symlink_is_never_followed": "N-own-mtime",
    "test_ci_mutants.py::SwapAfterCheckTest.test_a_parent_at_every_depth_that_is_a_symlink_at_the_check_is_refused": "N-own-mtime",
    "test_ci_mutants.py::SwapAfterCheckTest.test_a_parent_directory_swapped_for_a_symlink_is_never_followed": "N-own-mtime",
    "test_ci_mutants.py::SwapAfterCheckTest.test_a_regular_file_renamed_over_the_path_from_elsewhere_in_the_tree_is_an_error": "N-own-mtime",
    "test_ci_mutants.py::SwapAfterCheckTest.test_o_nofollow_a_symlink_swapped_in_is_never_followed": "N-own-mtime",
    "test_ci_mutants.py::SwapAfterCheckTest.test_o_nonblock_a_fifo_swapped_in_never_blocks_the_open": "N-own-mtime",
    "test_ci_mutants.py::SwapAfterCheckTest.test_the_regular_file_check_on_the_opened_file": "N-own-mtime",
    "test_ci_mutants.py::SwapAfterCheckTest.test_the_write_open_before_the_run_never_follows_a_swap": "N-own-mtime",
    "test_ci_mutants.py::SwapAfterCheckTest.test_the_write_open_of_the_restore_never_follows_a_swap": "N-own-mtime",
    # from CI30.4b fix 2 (b1431390): BudgetPointsTest.cut_cell sets the mtime of src/a.py and src/b.py itself (os.utime) and
    # compares only those two work-tree files after the run, never a path under ``.git``
    "test_ci_mutants.py::BudgetPointsTest.test_budget_cut_keeps_errors": "N-own-mtime",
    # from PR-4d (F-20261129-w4en). test_init: M25 compares the mtime of .git/hooks/pre-commit across two applies; M28's
    # snapshot() reads every entry of the root, .git included; test_apply_after_partial_run_completes compares the mtime
    # of a work-tree file (config.yml), no .git; test_apply_status_call_form pins the call form (GIT_OPTIONAL_LOCKS in
    # extra_env), no bytes or mtimes
    "test_init.py::TestPieces.test_hooks_idempotent_mtime": "M25",
    "test_init.py::TestPlanApplyRows.test_apply_after_partial_run_completes": "N-reads-mtime",
    "test_init.py::TestPlanApplyRows.test_apply_status_call_form": "N-call-form",
    "test_init.py::TestStep1.test_conflict_writes_nothing": "M28",
    "test_init.py::TestStep1.test_plan_writes_nothing": "M28",
    "test_init.py::TestStep1.test_questions_writes_nothing_and_json": "M28",
    # test_doctor_registers: M29's doctor_base.snap reads every entry of the repository, .git included; the three
    # generated_git_index_file tests copy .git/index and name it in GIT_INDEX_FILE (an input), comparing no bytes
    "test_doctor_registers.py::TestProtection.test_doctor_writes_nothing": "M29",
    "test_doctor_registers.py::TestRowsLate.test_doctor_generated_git_index_file": "N-env",
    "test_doctor_registers.py::TestRowsLate.test_doctor_generated_git_index_file_not_regular": "N-env",
    "test_doctor_registers.py::TestRowsLate.test_doctor_generated_git_index_file_relative": "N-env",
    # test_doctor_existing (CIF1): TestReadOnly.test_ro_snapshot_and_guards takes doctor_base.snap (M29) and the bytes of
    # .git/index (its own index_bytes, a plain read of the file) before and after one doctor.existing call, with no
    # helpers.git probe between its readings: the guards refuse every subprocess outside the git subcommands rev-parse,
    # ls-files, log, ls-tree, for-each-ref, cat-file and ``config --get``, none of which rewrites the index
    "test_doctor_existing.py::TestReadOnly.test_ro_snapshot_and_guards": "M29",
    # test_docmove: snap(top) = the tree without .git plus ``ls-files -s`` (M26); the dn1 tests (through ParentSwapTest.fresh)
    # and test_oq3 snapshot only a plain outside directory (snap(out, index=False): no repository, no .git read)
    "test_docmove.py::ApplyRowsTest.test_ra1_os_errors_are_named": "M26",
    "test_docmove.py::ApplyRowsTest.test_ra4_holder_swapped_after_plan": "M26",
    "test_docmove.py::HolderKindsTest.test_rw_f8_socket_and_device": "M26",
    "test_docmove.py::HolderKindsTest.test_rw_f_holder_kinds": "M26",
    "test_docmove.py::PlanMovesTest.test_pm_s_basic_moves": "M26",
    "test_docmove.py::PlanMovesTest.test_pm_t_target_conflicts": "M26",
    "test_docmove.py::Round2Test.test_r2a1_lone_surrogate_members": "M26",
    "test_docmove.py::SourceStateTest.test_rb1_apply_parent_swapped_after_plan": "M26",
    "test_docmove.py::SourceStateTest.test_rb1_parent_swapped_for_a_file": "M26",
    "test_docmove.py::SourceStateTest.test_rb1_plan_parent_symlink_is_conflict": "M26",
    "test_docmove.py::SourceStateTest.test_rb2_rb3_plan_and_apply_special_source": "M26",
    "test_docmove.py::StateRecordTest.test_rw_x1_state_record_conflicts": "M26",
    "test_docmove.py::ParentSwapTest.test_dn1_base_exception_group_passes_through": "N-plain-dir",
    "test_docmove.py::ParentSwapTest.test_dn1_moves_done_before_the_swap_stay": "N-plain-dir",
    "test_docmove.py::ParentSwapTest.test_dn1_only_not_directory_is_named": "N-plain-dir",
    "test_docmove.py::ParentSwapTest.test_dn1_other_exceptions_pass_through_unchanged": "N-plain-dir",
    "test_docmove.py::ParentSwapTest.test_dn1_parent_removed_is_recreated_inside_the_root": "N-plain-dir",
    "test_docmove.py::ParentSwapTest.test_dn1_parent_swapped_before_write": "N-plain-dir",
    "test_docmove.py::ParentSwapTest.test_dn1_tail_names_only_the_written_changes": "N-plain-dir",
    "test_docmove.py::Round2Test.test_oq3_holder_parent_swapped_before_open": "N-plain-dir",
    # test_docmove_path_matrix: every test runs or reads the shared cells, which take snap(root) (``ls-files -s``, M27)
    # of the repository around each production call; the outside tree is a plain directory
    "test_docmove_path_matrix.py::PathMatrixTest.test_pm_matrix_between_moves": "M27",
    "test_docmove_path_matrix.py::PathMatrixTest.test_pm_matrix_controls": "M27",
    "test_docmove_path_matrix.py::PathMatrixTest.test_pm_matrix_digest": "M27",
    "test_docmove_path_matrix.py::PathMatrixTest.test_pm_matrix_holder_parents": "M27",
    "test_docmove_path_matrix.py::PathMatrixTest.test_pm_matrix_holders": "M27",
    "test_docmove_path_matrix.py::PathMatrixTest.test_pm_matrix_init_cells": "M27",
    "test_docmove_path_matrix.py::PathMatrixTest.test_pm_matrix_named_review2_cells": "M27",
    "test_docmove_path_matrix.py::PathMatrixTest.test_pm_matrix_names_args": "M27",
    "test_docmove_path_matrix.py::PathMatrixTest.test_pm_matrix_names_index": "M27",
    "test_docmove_path_matrix.py::PathMatrixTest.test_pm_matrix_names_index_init": "M27",
    "test_docmove_path_matrix.py::PathMatrixTest.test_pm_matrix_source_last": "M27",
    "test_docmove_path_matrix.py::PathMatrixTest.test_pm_matrix_source_parents": "M27",
    "test_docmove_path_matrix.py::PathMatrixTest.test_pm_matrix_state_dirs": "M27",
    "test_docmove_path_matrix.py::PathMatrixTest.test_pm_matrix_state_keys": "M27",
    "test_docmove_path_matrix.py::PathMatrixTest.test_pm_matrix_target_last": "M27",
    "test_docmove_path_matrix.py::PathMatrixTest.test_pm_matrix_target_parents": "M27",
    "test_docmove_path_matrix.py::PathMatrixTest.test_pm_matrix_windows_recorded": "M27",
    "test_docmove_path_matrix.py::PathMatrixTest.test_pm_matrix_write_window": "M27",
    # Task 3b.2 fix round 7b (F-20261129-74cu): the two ShellAliasWriteTest tests below name ``writes_nothing`` about the alias
    # body (a git alias whose body holds no git write, so the hook gives the commit checks only); they measure the hook's
    # verdict (exit code, stdout, stderr per actor) and read no repository bytes, mtime or index: no ``.git`` in the measurement
    "test_hook_bash_actors.py::ShellAliasWriteTest.test_A5_gt_names_a_directory_but_writes_nothing": "N-tree-without-git",
    "test_hook_bash_actors.py::ShellAliasWriteTest.test_A5_gu_cd_but_writes_nothing": "N-tree-without-git",
    # from 6R.2-F (8c76373): test_release's snapshot() skips ``.git`` (tests/test_release.py:106-110); the K3 test compares only that snapshot
    "test_release.py::DescriptorEntry.test_exception_group_in_a_write_propagates_and_writes_nothing_after": "N-tree-without-git",
    # Task 4e.1 (F-20261214-ffug), test_managed_overwrite: Checks.full() walks the Sandbox, a mkdtemp directory of plain
    # directories and files; the file has no ``git`` call and no ``.git`` path (grep ``git``: ``digits`` and the file name ``.gitignore``)
    "test_managed_overwrite.py::Checks.test_check_functions_no_read_directories": "N-plain-dir",
    "test_managed_overwrite.py::Checks.test_check_overwrite_generated": "N-plain-dir",
    "test_managed_overwrite.py::Checks.test_check_remove_generated": "N-plain-dir",
    # 976475b6 (F-20261216-7svc, OW7): snap() of the same Sandbox, and the mtime it compares is one it set itself (os.utime)
    "test_managed_overwrite.py::OverwriteTests.test_overwrite_noop_when_equal": "N-plain-dir",
    # test_upgrade: M30 is snap() (every entry, ``.git`` included, mtime_ns of ``.git/index`` among them) of a repository made by
    # make_repo, bare_repo or ``git init`` (self.r, fresh(), the cells of TestTwoRoles through refused() and clean(), the
    # linked worktrees and the --separate-git-dir tree of TestSharedHooks, whose ``.git`` is a file); a ``git`` call of the
    # test (hookspath, worktree add, init) sits before its first reading, none between the two readings
    "test_upgrade.py::TestArgv.test_argv_plan_takes_flags": "M30",
    "test_upgrade.py::TestBlocks.test_blocks_malformed_is_a_conflict": "M30",
    "test_upgrade.py::TestBlocks.test_plain_gitignore_notes_every_run_and_near_forms": "M30",
    "test_upgrade.py::TestCi.test_ci_manifest_without_repository": "M30",
    "test_upgrade.py::TestCi.test_ci_matrix": "M30",
    "test_upgrade.py::TestCiRows.test_upgrade_ci_diff_shape": "M30",
    "test_upgrade.py::TestConfig.test_config_hardening_states": "M30",
    "test_upgrade.py::TestConfig.test_config_tag_line_edit_keeps_comments": "M30",
    "test_upgrade.py::TestConfig.test_config_unreadable_refused": "M30",
    "test_upgrade.py::TestExactTypes.test_exact_types_opts": "M30",
    "test_upgrade.py::TestExtrasHardening.test_extras_hardening_blocks": "M30",
    "test_upgrade.py::TestExtrasHardening.test_extras_hardening_hooks": "M30",
    "test_upgrade.py::TestExtrasHardening.test_extras_hardening_records": "M30",
    "test_upgrade.py::TestExtrasHardening.test_extras_hardening_workflow": "M30",
    "test_upgrade.py::TestFrontMatterAndMarkdown.test_front_matter_current_untouched": "M30",
    "test_upgrade.py::TestFrontMatterAndMarkdown.test_front_matter_path_outside_the_grammar_is_a_conflict": "M30",
    "test_upgrade.py::TestHookRows.test_upgrade_hooks_directory_states": "M30",
    "test_upgrade.py::TestHookRows.test_upgrade_hooks_framework_path_classes": "M30",
    "test_upgrade.py::TestHookRows.test_upgrade_hooks_no_mixed_all_or_nothing": "M30",
    "test_upgrade.py::TestHookRows.test_upgrade_hooks_stale_reinstalled": "M30",
    "test_upgrade.py::TestHookRows.test_upgrade_hooks_yes_hookspath_conflict": "M30",
    "test_upgrade.py::TestHooks.test_hooks_matrix": "M30",
    "test_upgrade.py::TestPlanOutput.test_plan_writes_nothing": "M30",
    "test_upgrade.py::TestProfile.test_profile_product": "M30",
    "test_upgrade.py::TestRecordRows.test_upgrade_markdown_kinds_old_and_current": "M30",
    "test_upgrade.py::TestRecordRows.test_upgrade_record_bytes_and_names": "M30",
    "test_upgrade.py::TestRecordTags.test_gap_refused_writes_nothing": "M30",
    "test_upgrade.py::TestRecordTags.test_tag_classes_generated": "M30",
    "test_upgrade.py::TestRootRows.test_upgrade_framework_via_link_or_case": "M30",
    "test_upgrade.py::TestSharedHooks.test_upgrade_git_failure_after_the_hook_rows_is_an_input_refusal": "M30",
    "test_upgrade.py::TestSharedHooks.test_upgrade_hooks_note_no_main_worktree": "M30",
    "test_upgrade.py::TestSharedHooks.test_upgrade_hooks_shared_worktree_note": "M30",
    "test_upgrade.py::TestTwoRoles.test_upgrade_named_and_managed_path_characters": "M30",
    "test_upgrade.py::TestTwoRoles.test_upgrade_named_and_managed_record_dir": "M30",
    "test_upgrade.py::TestTwoRoles.test_upgrade_named_and_managed_record_dir_other_keys": "M30",
    "test_upgrade.py::TestTwoRoles.test_upgrade_named_and_managed_refused": "M30",
    # TestRoot: snap() of self.fw, a plain directory (the plugin manifest, gates and profiles; nothing runs ``git`` in it);
    # TestBlocks.test_blocks_conflict_writes_nothing names ``writes nothing`` but takes no snapshot and compares only the plan
    # object and the FAIL line
    "test_upgrade.py::TestRoot.test_framework_dir_refused_as_root": "N-plain-dir",
    "test_upgrade.py::TestRoot.test_root_framework_config_not_read": "N-plain-dir",
    "test_upgrade.py::TestBlocks.test_blocks_conflict_writes_nothing": "N-tree-without-git",
    # test_upgrade_apply: M31 is snap_safe() of a repository clone, before and after the production call;
    # test_apply_writes_nothing_under_the_framework snaps only self.fw, a plain directory; TestNever compares the lstat
    # fields and st_mtime_ns of .claude/settings.json (a work-tree file it did not set, never a path under ``.git``) and
    # snap(self.fw) of the plain directory; its state() reads rev-parse, ``ls-files -s`` text, for-each-ref and stash list
    # through helpers.git, the text member 6 measures
    "test_upgrade_apply.py::TestPlanCheckMoment.test_plan_check_moment_generated": "M31",
    "test_upgrade_apply.py::TestExtrasApply.test_apply_writes_nothing_under_the_framework": "N-plain-dir",
    "test_upgrade_apply.py::TestNever.test_apply_never_commits_or_touches_settings": "N-reads-mtime",
    # test_init_e2e (Task 4e.3, F-20261216-fzpk): test_collision_writes_nothing compares tree_hash, which reads every entry
    # of the repository, the git directory included, except the index file (replaced by the text of ``ls-files -s``): member 32
    "test_init_e2e.py::InitE2ETest.test_collision_writes_nothing": "M32",
}
