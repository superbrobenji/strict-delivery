"""Task CI2b.1 (owner Q-CI2b-2 (A)): gitinfo._require_toplevel keeps a positive top-level check per process; a refusal is
never kept. Every later call gives the verdict an uncached call would give (written by hand in each test), and git starts
are counted through the real subprocess path by a logging ``git`` script first on PATH."""
import errno
import os
import pathlib
import random
import shutil
import stat
import subprocess
import sys
import tempfile
import threading
import time
import types
import unicodedata
import unittest
from unittest import mock

from gates.lib import gitinfo
from gates.lib.result import GateError, GitNotFound
from tests.helpers import E128, TOP, GitIsolatedTestCase, git, make_repo, root_forms

REAL_GIT = shutil.which("git")
UTF8 = "git rev-parse --show-toplevel gave output that is not valid UTF-8"
UNUSABLE = "git rev-parse --show-toplevel failed: unusable argument"
SEED = 20261128  # R3: the generated path matrix's seed (printed by the test)
SHIM = """#!/bin/sh
printf '%%s\\n' "$*" >> '%s'
if [ -n "$CI2B1_BEFORE_SRC" ] && [ -f "$CI2B1_BEFORE_SRC" ]; then
  cat "$CI2B1_BEFORE_SRC" > "$CI2B1_BEFORE_DST"; mv "$CI2B1_BEFORE_SRC" "$CI2B1_BEFORE_SRC.done"
fi
if [ -n "$CI2B1_SWAP_IN" ] && [ -d "$CI2B1_SWAP_IN" ]; then
  mv "$CI2B1_SWAP_ROOT" "$CI2B1_SWAP_AWAY"; mv "$CI2B1_SWAP_IN" "$CI2B1_SWAP_ROOT"
fi
aba=
if [ -n "$CI2B1_ABA_GOOD" ] && [ -f "$CI2B1_ABA_GOOD" ]; then
  cp -p "$CI2B1_ABA_FILE" "$CI2B1_ABA_REF"; cat "$CI2B1_ABA_GOOD" > "$CI2B1_ABA_FILE"
  mv "$CI2B1_ABA_GOOD" "$CI2B1_ABA_GOOD.done"; aba=1
fi
'%s' "$@"
rc=$?
if [ -n "$CI2B1_AFTER_SRC" ] && [ -f "$CI2B1_AFTER_SRC" ]; then
  cat "$CI2B1_AFTER_SRC" > "$CI2B1_AFTER_DST"; mv "$CI2B1_AFTER_SRC" "$CI2B1_AFTER_SRC.done"
fi
if [ -n "$aba" ]; then
  cat "$CI2B1_ABA_REF" > "$CI2B1_ABA_FILE"; touch -r "$CI2B1_ABA_REF" "$CI2B1_ABA_FILE"
fi
exit $rc
"""


def verdict(root):
    """"ok", or the text of the GateError the check raises."""
    try:
        gitinfo._require_toplevel(root)
    except GateError as e:
        return str(e)
    return "ok"


class CacheCase(GitIsolatedTestCase):
    def setUp(self):
        super().setUp()
        gitinfo._clear_toplevel_cache()
        self.addCleanup(gitinfo._clear_toplevel_cache)
        self.bin = os.path.join(self.tmp, "bin")
        os.mkdir(self.bin)
        self.log = os.path.join(self.tmp, "git.log")
        self.write_shim(os.path.join(self.bin, "git"))
        patcher = mock.patch.dict(os.environ, {"PATH": self.bin + os.pathsep + os.environ.get("PATH", "")})
        patcher.start()
        self.addCleanup(patcher.stop)
        self.trash = os.path.join(self.tmp, "trash")
        os.mkdir(self.trash)
        self.root = self.repo(os.path.join(self.work, "r"))

    def write_shim(self, path):
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(SHIM % (self.log, REAL_GIT))
        os.chmod(path, 0o755)

    def repo(self, path):
        os.makedirs(path)
        root = make_repo(path)
        self.settle()
        return root

    @staticmethod
    def settle():
        """Wait until every timestamp written so far is older than gitinfo's racy margin (D-1; 20 ms, pinned by
        RacyTest.test_margin_is_20_ms)."""
        time.sleep(0.03)

    def starts(self):
        """The number of ``rev-parse --show-toplevel`` git starts so far."""
        try:
            with open(self.log, encoding="utf-8", errors="surrogateescape") as fh:
                return sum(1 for line in fh if line.rstrip("\n").endswith("rev-parse --show-toplevel"))
        except FileNotFoundError:
            return 0

    def aside(self, path):
        """Move path into the test's trash directory (nothing is deleted)."""
        dest = tempfile.mkdtemp(dir=self.trash)
        os.rename(path, os.path.join(dest, "x"))
        return os.path.join(dest, "x")

    def assert_calls(self, root, expected, n=3):
        for _ in range(n):
            self.assertEqual(verdict(root), expected)


class GainTest(CacheCase):  # row G
    def test_second_call_starts_no_toplevel_git(self):
        before = self.starts()
        self.assert_calls(self.root, "ok", 5)
        self.assertEqual(self.starts() - before, 1)
        self.assertEqual(len(gitinfo._TOPLEVEL_CACHE), 1)

    def test_refused_root_starts_git_every_call(self):
        sub = os.path.join(self.root, "sub")
        os.mkdir(sub)
        plain = os.path.join(self.tmp, "plain")
        os.mkdir(plain)
        for root, expected in ((sub, TOP), (plain, E128), (os.path.join(self.tmp, "missing"), E128)):
            with self.subTest(root=root):
                before = self.starts()
                self.assert_calls(root, expected, 4)
                self.assertEqual(self.starts() - before, 4)
        self.assertEqual(gitinfo._TOPLEVEL_CACHE, {})

    def test_clear_forgets(self):
        self.assert_calls(self.root, "ok", 2)
        gitinfo._clear_toplevel_cache()
        self.assertEqual(gitinfo._TOPLEVEL_CACHE, {})
        before = self.starts()
        self.assert_calls(self.root, "ok", 2)
        self.assertEqual(self.starts() - before, 1)

    def test_a_replaced_git_runner_is_never_cached(self):
        """A fake or wrapper of subprocess.run, gitinfo._run or gitinfo.toplevel runs the check as before, every call."""
        for target, name in ((subprocess, "run"), (gitinfo, "_run"), (gitinfo, "toplevel")):
            with self.subTest(name=name):
                gitinfo._clear_toplevel_cache()
                real = getattr(target, name)
                with mock.patch.object(target, name, wraps=real) as spy:
                    self.assert_calls(self.root, "ok", 3)
                self.assertGreaterEqual(spy.call_count, 3)
                self.assertEqual(gitinfo._TOPLEVEL_CACHE, {})

    def test_a_faked_refusal_after_a_cached_positive_is_raised(self):
        self.assert_calls(self.root, "ok", 2)
        with mock.patch.object(gitinfo, "toplevel", side_effect=GitNotFound("git is not on PATH")):
            with self.assertRaises(GitNotFound):
                gitinfo._require_toplevel(self.root)


class NarrowingTest(CacheCase):
    """What is keyed and what is not: each state that is not keyed runs the check on every call."""

    def calls_start(self, root, expected, n):
        before = self.starts()
        self.assert_calls(root, expected, 3)
        self.assertEqual(self.starts() - before, n)

    def test_symlinked_root_is_cached(self):
        link = os.path.join(self.tmp, "link")
        os.symlink(self.root, link)
        self.calls_start(link, "ok", 1)

    def test_symlinked_dot_git_is_not_cached(self):
        dot = os.path.join(self.root, ".git")
        os.rename(dot, os.path.join(self.root, ".real"))
        os.symlink(".real", dot)
        self.calls_start(self.root, "ok", 3)

    def test_symlinked_head_is_not_cached(self):
        head = os.path.join(self.root, ".git", "HEAD")
        os.rename(head, os.path.join(self.root, ".git", "HEAD.real"))
        os.symlink("refs/heads/main", head)
        self.calls_start(self.root, "ok", 3)

    def test_symlinked_objects_or_refs_is_not_cached(self):
        for name in ("objects", "refs"):
            with self.subTest(name=name):
                sub = os.path.join(self.root, ".git", name)
                os.rename(sub, sub + ".real")
                os.symlink(name + ".real", sub)
                self.calls_start(self.root, "ok", 3)
                self.aside(sub)
                os.rename(sub + ".real", sub)

    def test_symlinked_config_is_not_cached(self):
        cfg = os.path.join(self.root, ".git", "config")
        os.rename(cfg, cfg + ".real")
        os.symlink("config.real", cfg)
        self.calls_start(self.root, "ok", 3)

    def test_root_named_with_a_trailing_newline(self):  # git prints it, toplevel strips it: never the same file
        root = self.repo(os.path.join(self.tmp, "n\n"))
        self.calls_start(root, TOP, 3)
        self.assertEqual(gitinfo._TOPLEVEL_CACHE, {})

    def test_config_size_bound(self):
        cfg = os.path.join(self.root, ".git", "config")
        with open(cfg, "rb") as fh:
            text = fh.read()
        for size, n in ((gitinfo._KEYED_MAX, 1), (gitinfo._KEYED_MAX + 1, 3)):
            with self.subTest(size=size):
                gitinfo._clear_toplevel_cache()
                pad = b"#" * (size - len(text) - 1) + b"\n"
                with open(cfg, "wb") as fh:
                    fh.write(text + pad)
                self.assertEqual(os.stat(cfg).st_size, size)
                self.settle()
                self.calls_start(self.root, "ok", n)

    def test_core_worktree_through_a_symlink_retargeted(self):  # config is unchanged, the verdict changes
        elsewhere = os.path.join(self.tmp, "elsewhere")
        os.mkdir(elsewhere)
        for n, spelling in enumerate(("worktree", "WORKTREE", "WorkTree")):  # every letter in both cases
            with self.subTest(spelling=spelling):
                root = self.repo(os.path.join(self.tmp, "wt%d" % n, "r"))
                link = os.path.join(self.tmp, "wtlink%d" % n)
                os.symlink(root, link)
                with open(os.path.join(root, ".git", "config"), "a", encoding="utf-8") as fh:
                    fh.write("[core]\n\t%s = %s\n" % (spelling, link))
                self.calls_start(root, "ok", 3)
                self.aside(link)
                os.symlink(elsewhere, link)
                self.assert_calls(root, TOP, 2)

    def test_config_naming_include_is_not_cached(self):
        empty = os.path.join(self.tmp, "empty.cfg")
        with open(empty, "w", encoding="utf-8") as fh:
            fh.write("")
        for n, spelling in enumerate(("include", "INCLUDE", "IncLude")):  # every letter in both cases
            with self.subTest(spelling=spelling):
                root = self.repo(os.path.join(self.tmp, "inc%d" % n, "r"))
                with open(os.path.join(root, ".git", "config"), "a", encoding="utf-8") as fh:
                    fh.write("[%s]\n\tpath = %s\n" % (spelling, empty))
                self.calls_start(root, "ok", 3)

    def test_another_owner_is_not_cached(self):
        """The owner is faked by a wrapped lstat or stat for one path (chown needs root): root or .git owned by
        another uid is never cached."""
        real_lstat, real_stat = os.lstat, os.stat
        dot = os.path.join(self.root, ".git")
        for which, path in (("stat", self.root), ("lstat", dot)):
            with self.subTest(owner_of=which):
                gitinfo._clear_toplevel_cache()

                def fake(p, *a, _real=real_stat if which == "stat" else real_lstat, _path=path, **kw):
                    st = _real(p, *a, **kw)
                    if p == _path:
                        fields = list(st)
                        fields[stat.ST_UID] = st.st_uid + 1
                        return os.stat_result(fields)
                    return st
                with mock.patch.object(os, which, fake):
                    self.calls_start(self.root, "ok", 3)
        self.calls_start(self.root, "ok", 1)


class RootFormsTest(CacheCase):  # row R1
    def test_every_root_form_repeats_its_verdict(self):
        forms = root_forms(self.tmp, self.root)
        for name, path, expected in forms:
            with self.subTest(form=name):
                self.assert_calls(path, "ok" if expected == "ok" else expected, 3)

    def test_submodule(self):
        other = self.repo(os.path.join(self.tmp, "other"))
        git(self.root, "-c", "protocol.file.allow=always", "submodule", "add", "-q", "--", other, "sm")
        before = self.starts()
        self.assert_calls(os.path.join(self.root, "sm"), "ok", 3)
        self.assertEqual(self.starts() - before, 3)  # a .git file is not cached

    def test_case_folded_alias(self):
        alias = os.path.join(os.path.dirname(self.root), "R")
        expected = "ok" if os.path.exists(alias) else E128  # macOS default volumes fold case; Linux does not
        self.assert_calls(alias, expected, 3)
        self.assert_calls(self.root, "ok", 2)

    def test_git_not_on_path_is_never_cached(self):
        empty = os.path.join(self.tmp, "nogit")
        os.mkdir(empty)
        with mock.patch.dict(os.environ, {"PATH": empty}):
            for _ in range(2):
                with self.assertRaises(GitNotFound) as e:
                    gitinfo._require_toplevel(self.root)
                self.assertEqual(str(e.exception), "git not found on PATH; install git")
        self.assertEqual(gitinfo._TOPLEVEL_CACHE, {})
        self.assert_calls(self.root, "ok", 2)


class ChangeBetweenCallsTest(CacheCase):  # row R2
    def cached(self):
        self.settle()
        self.assert_calls(self.root, "ok", 2)
        self.assertEqual(len(gitinfo._TOPLEVEL_CACHE), 1)

    def test_a_root_swapped_for_another_repository(self):  # R2 (a)
        self.cached()
        other = self.repo(os.path.join(self.tmp, "o"))
        sub = os.path.join(other, "sub")
        os.mkdir(sub)
        self.aside(self.root)
        os.rename(sub, self.root)  # moved out of its repository: no repository at all now
        self.assert_calls(self.root, E128, 2)
        bare = self.repo(os.path.join(self.tmp, "b"))
        git(bare, "config", "core.bare", "true")
        self.aside(self.root)
        os.rename(bare, self.root)  # a repository whose config says bare
        self.assert_calls(self.root, E128, 2)

    def test_a_root_swapped_for_another_top_level_starts_git(self):  # R2 (a)
        self.cached()
        other = self.repo(os.path.join(self.tmp, "o"))
        self.aside(self.root)
        os.rename(other, self.root)
        before = self.starts()
        self.assert_calls(self.root, "ok", 2)
        self.assertEqual(self.starts() - before, 1)

    def test_dot_git_replaced(self):  # R2 (b)
        dot = os.path.join(self.root, ".git")
        for how in ("directory", "file", "removed"):
            with self.subTest(how=how):
                gitinfo._clear_toplevel_cache()
                self.cached()
                moved = self.aside(dot)
                if how == "directory":
                    os.mkdir(dot)
                elif how == "file":
                    with open(dot, "w", encoding="utf-8") as fh:
                        fh.write("gitdir: %s\n" % os.path.join(self.tmp, "nowhere"))
                self.assert_calls(self.root, E128, 2)
                if how != "removed":
                    self.aside(dot)
                os.rename(moved, dot)

    def test_dot_git_moved_into_a_new_root_starts_git(self):  # R2 (b): the same .git under another directory
        self.cached()
        old = self.aside(self.root)
        os.mkdir(self.root)
        os.rename(os.path.join(old, ".git"), os.path.join(self.root, ".git"))
        self.settle()
        before = self.starts()
        self.assert_calls(self.root, "ok", 2)
        self.assertEqual(self.starts() - before, 1)

    def test_root_moved_away_and_a_directory_put_there(self):  # R2 (c)
        self.cached()
        self.aside(self.root)
        os.mkdir(self.root)
        self.assert_calls(self.root, E128, 2)

    def test_cleared_env_names_set_between_calls(self):  # R2 (d): cleared, so the verdict stays
        other = self.repo(os.path.join(self.tmp, "o"))
        for name in gitinfo.CLEARED_ENV:
            with self.subTest(name=name):
                self.cached()
                with mock.patch.dict(os.environ, {name: os.path.join(other, ".git")}):
                    self.assert_calls(self.root, "ok", 2)

    def test_chdir_with_a_relative_root(self):  # R2 (e)
        d1 = os.path.join(self.tmp, "d1")
        d2 = os.path.join(self.tmp, "d2")
        self.repo(os.path.join(d1, "r"))
        os.makedirs(os.path.join(d2, "r"))
        here = os.getcwd()
        self.addCleanup(os.chdir, here)
        os.chdir(d1)
        self.assert_calls("r", "ok", 2)
        os.chdir(d2)
        self.assert_calls("r", E128, 2)
        os.chdir(d1)
        self.assert_calls("r", "ok", 1)

    def config_path(self):
        return os.path.join(self.root, ".git", "config")

    def test_core_worktree_by_git_config(self):  # R2 (f), lock and rename
        other = os.path.join(self.tmp, "elsewhere")
        os.mkdir(other)
        self.cached()
        git(self.root, "config", "core.worktree", other)
        self.assert_calls(self.root, TOP, 2)

    def test_core_worktree_written_in_place(self):  # R2 (f), in place
        other = os.path.join(self.tmp, "elsewhere")
        os.mkdir(other)
        self.cached()
        with open(self.config_path(), "a", encoding="utf-8") as fh:
            fh.write("[core]\n\tWorkTree = %s\n" % other)
        self.assert_calls(self.root, TOP, 2)

    def test_core_bare_written_in_place_same_size_and_times(self):  # R2 (f): only the bytes change
        cfg = self.config_path()
        with open(cfg, "rb") as fh:
            text = fh.read()
        self.assertIn(b"\tbare = false\n", text)
        self.cached()
        dot = os.lstat(os.path.join(self.root, ".git"))
        st = os.stat(cfg)
        with open(cfg, "r+b") as fh:
            fh.write(text.replace(b"\tbare = false\n", b"\tbare = true \n"))
        os.utime(cfg, ns=(st.st_atime_ns, st.st_mtime_ns))
        self.assertEqual(os.stat(cfg).st_size, st.st_size)
        self.assertEqual(os.lstat(os.path.join(self.root, ".git")).st_mtime_ns, dot.st_mtime_ns)
        self.assert_calls(self.root, E128, 2)

    def test_head_written_in_place(self):  # .git/HEAD made invalid without a change to .git itself
        self.cached()
        with open(os.path.join(self.root, ".git", "HEAD"), "w", encoding="utf-8") as fh:
            fh.write("garbage\n")
        self.assert_calls(self.root, E128, 2)

    def test_objects_made_unsearchable(self):  # git's access(objects, X_OK)
        objects = os.path.join(self.root, ".git", "objects")
        self.cached()
        os.chmod(objects, 0o600)
        self.addCleanup(os.chmod, objects, 0o755)
        self.assert_calls(self.root, E128, 2)

    def test_refs_made_unsearchable(self):
        refs = os.path.join(self.root, ".git", "refs")
        self.cached()
        os.chmod(refs, 0o600)
        self.addCleanup(os.chmod, refs, 0o755)
        self.assert_calls(self.root, E128, 2)

    def test_commondir_appears(self):
        self.cached()
        with open(os.path.join(self.root, ".git", "commondir"), "w", encoding="utf-8") as fh:
            fh.write(os.path.join(self.tmp, "elsewhere") + "\n")
        self.assert_calls(self.root, E128, 2)

    def test_commondir_present_before_the_first_call_is_never_cached(self):  # a state that is not keyed at all
        with open(os.path.join(self.root, ".git", "commondir"), "w", encoding="utf-8") as fh:
            fh.write(".\n")
        before = self.starts()
        self.assert_calls(self.root, "ok", 3)
        self.assertEqual(self.starts() - before, 3)
        self.assertEqual(gitinfo._TOPLEVEL_CACHE, {})

    def test_dot_git_ctime_change_starts_git(self):  # a chmod to the same mode changes st_ctime_ns only
        self.cached()
        dot = os.path.join(self.root, ".git")
        os.chmod(dot, stat.S_IMODE(os.lstat(dot).st_mode))
        self.settle()
        before = self.starts()
        self.assert_calls(self.root, "ok", 2)
        self.assertEqual(self.starts() - before, 1)

    def test_assumed_other_owner_between_calls(self):  # an environment name git reads: the environment is keyed
        self.cached()
        with mock.patch.dict(os.environ, {"GIT_TEST_ASSUME_DIFFERENT_OWNER": "1"}):
            self.assert_calls(self.root, E128, 2)
        self.assert_calls(self.root, "ok", 1)

    def test_git_program_replaced(self):  # another program at the same PATH entry
        self.cached()
        fake = os.path.join(self.tmp, "fake-git")
        with open(fake, "w", encoding="utf-8") as fh:
            fh.write("#!/bin/sh\nexit 128\n")
        os.chmod(fake, 0o755)
        os.rename(fake, os.path.join(self.bin, "git"))
        self.assert_calls(self.root, E128, 2)

    def test_git_config_environment_between_calls(self):  # R2 (g): measured, git 2.50.1 ignores core.worktree here
        other = os.path.join(self.tmp, "elsewhere")
        os.mkdir(other)
        for extra in ({"GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": "core.worktree", "GIT_CONFIG_VALUE_0": other},
                      {"GIT_CONFIG_PARAMETERS": "'core.worktree'='%s'" % other}):
            with self.subTest(env=sorted(extra)):
                gitinfo._clear_toplevel_cache()
                self.cached()
                with mock.patch.dict(os.environ, extra):
                    self.assert_calls(self.root, "ok", 2)

    def test_linked_worktree_changed(self):  # R2 (h)
        wt = os.path.join(self.tmp, "wt")
        git(self.root, "worktree", "add", "-q", "--detach", "--", wt)
        self.assert_calls(wt, "ok", 2)
        dot = os.path.join(wt, ".git")
        with open(dot, encoding="utf-8") as fh:
            text = fh.read()
        with open(dot, "w", encoding="utf-8") as fh:
            fh.write("gitdir: %s\n" % os.path.join(self.tmp, "nowhere"))
        self.assert_calls(wt, E128, 2)
        with open(dot, "w", encoding="utf-8") as fh:
            fh.write(text)
        self.assert_calls(wt, "ok", 2)
        self.aside(os.path.join(self.root, ".git", "worktrees", "wt"))
        self.assert_calls(wt, E128, 2)
        self.assertEqual(len(gitinfo._TOPLEVEL_CACHE), 0)

    def test_refusal_first_then_git_init(self):  # R2 (i)
        plain = os.path.join(self.tmp, "later")
        os.mkdir(plain)
        self.assert_calls(plain, E128, 2)
        git(plain, "init", "-q", "-b", "main")
        self.assert_calls(plain, "ok", 2)

    def test_swap_before_git_runs_is_not_stored(self):  # R3 moment: between the key and git
        cfg = self.config_path()
        with open(cfg, "rb") as fh:
            good = fh.read()
        bad = good.replace(b"\tbare = false\n", b"\tbare = true \n")
        with open(cfg, "r+b") as fh:
            fh.write(bad)
        src = os.path.join(self.tmp, "good.cfg")
        with open(src, "wb") as fh:
            fh.write(good)
        with mock.patch.dict(os.environ, {"CI2B1_BEFORE_SRC": src, "CI2B1_BEFORE_DST": cfg}):
            self.assertEqual(verdict(self.root), "ok")  # git saw the good config
            with open(cfg, "r+b") as fh:
                fh.write(bad)
            self.assert_calls(self.root, E128, 2)

    def test_swap_after_git_ran_is_not_stored(self):  # R3 moment: between git and the store
        cfg = self.config_path()
        with open(cfg, "rb") as fh:
            good = fh.read()
        src = os.path.join(self.tmp, "bad.cfg")
        with open(src, "wb") as fh:
            fh.write(good.replace(b"\tbare = false\n", b"\tbare = true \n"))
        with mock.patch.dict(os.environ, {"CI2B1_AFTER_SRC": src, "CI2B1_AFTER_DST": cfg}):
            self.assertEqual(verdict(self.root), "ok")
            self.assert_calls(self.root, E128, 2)

    def aba(self, path, bad):
        """F-1: ``path`` holds ``bad`` (a refused state); during the first check a writer (the git shim) makes it good,
        then writes the bad bytes back in place and sets the old mtime back (touch -r). Only st_ctime_ns moves."""
        with open(path, "rb") as fh:
            good = fh.read()
        with open(path, "r+b") as fh:  # in place: the .git directory's times do not change
            fh.write(bad)
            fh.truncate()
        self.assert_calls(self.root, E128, 1)  # the refused state, uncached
        time.sleep(0.05)  # the restore lands in a later timestamp tick than this write (coarse Linux clocks)
        src = os.path.join(self.tmp, "good.bytes")
        with open(src, "wb") as fh:
            fh.write(good)
        before = os.stat(path)
        with mock.patch.dict(os.environ, {"CI2B1_ABA_GOOD": src, "CI2B1_ABA_FILE": path,
                                          "CI2B1_ABA_REF": os.path.join(self.tmp, "ref.bytes")}):
            self.assertEqual(verdict(self.root), "ok")  # git saw the good bytes
            after = os.stat(path)
            self.assertEqual((after.st_ino, after.st_size, after.st_mtime_ns),
                             (before.st_ino, before.st_size, before.st_mtime_ns))
            with open(path, "rb") as fh:
                self.assertEqual(fh.read(), bad)
            self.assert_calls(self.root, E128, 2)  # never the stale positive
        self.assertEqual(gitinfo._TOPLEVEL_CACHE, {})

    def test_aba_head_rewritten_and_restored_during_the_check(self):  # F-1, member .git/HEAD
        self.aba(os.path.join(self.root, ".git", "HEAD"), b"garbage\n")

    def test_aba_config_rewritten_and_restored_during_the_check(self):  # F-1, member .git/config
        cfg = self.config_path()
        with open(cfg, "rb") as fh:
            text = fh.read()
        self.aba(cfg, text.replace(b"\tbare = false\n", b"\tbare = true \n"))


SWAP_SHIM = """#!/bin/sh
if [ -e '%(flag)s' ]; then
  mv '%(away)s' '%(moved)s'; mv '%(good)s' '%(away)s'
  '%(git)s' "$@"; rc=$?
  mv '%(away)s' '%(good)s'; mv '%(moved)s' '%(away)s'
  exit $rc
fi
exec '%(git)s' "$@"
"""


class StatedLimitTest(CacheCase):  # row R3-limit
    """Owner Q-CI2b1-r1 (C), 2026-11-28, "Accept as stated limit": the rename-away-and-back during the check's git call
    is the existing check-then-use race, now lasting for the process. These tests pin that stated verdict (it is not
    a fix): root, or a parent of root, is renamed away while the check's git call runs, a good repository is put at
    the path, and the original is renamed back; the key before and after the check is equal, so the positive is
    stored, and the same state later gives "ok" from the cache where an uncached check refuses."""

    def limit(self, which):
        sandbox = tempfile.mkdtemp(dir=self.tmp)  # every path of the test lies in its own sandbox
        p = os.path.join(sandbox, "p")
        root = self.repo(os.path.join(p, "r"))
        git(root, "config", "core.bare", "true")  # the state at root refuses: E128
        q = os.path.join(sandbox, "q")
        self.repo(os.path.join(q, "r"))  # a good repository at the same relative path
        away, good = (root, os.path.join(q, "r")) if which == "root" else (p, q)
        flag = os.path.join(sandbox, "flag")
        bindir = os.path.join(sandbox, "writer")
        os.mkdir(bindir)
        with open(os.path.join(bindir, "git"), "w", encoding="utf-8") as fh:
            fh.write(SWAP_SHIM % {"flag": flag, "away": away, "moved": os.path.join(sandbox, "moved"), "good": good,
                                  "git": REAL_GIT})
        os.chmod(os.path.join(bindir, "git"), 0o755)
        with mock.patch.dict(os.environ, {"PATH": bindir + os.pathsep + os.environ["PATH"]}):
            gitinfo._clear_toplevel_cache()
            self.assertEqual(verdict(root), "git rev-parse --show-toplevel failed (exit 128)")  # call 0: no writer
            open(flag, "w").close()
            self.assertEqual(verdict(root), "ok")  # call 1: the swap during the check's git call
            os.rename(flag, flag + ".off")
            self.assertEqual(len(gitinfo._TOPLEVEL_CACHE), 1)  # the positive was stored
            self.assertEqual(verdict(root), "ok")  # call 2: the same state as call 0; the stated limit
            gitinfo._clear_toplevel_cache()
            self.assertEqual(verdict(root), "git rev-parse --show-toplevel failed (exit 128)")  # call 3: uncached

    def test_r3_stated_limit_root_renamed_away_and_back_during_the_check(self):
        self.limit("root")

    def test_r3_stated_limit_parent_renamed_away_and_back_during_the_check(self):
        self.limit("parent")


ROLES = ("root", "parent1", "parent2", "dotgit")
STATES = ("absent", "regular", "directory", "symlink-inside", "symlink-outside", "fifo", "non-utf8")
MOMENTS = ("check", "use")
DARWIN = sys.platform == "darwin"
# The verdict of the checked path once the state is in place (an uncached call; measured with git 2.50.1).
EXPECT = {
    "root": {"absent": E128, "regular": E128, "directory": E128, "symlink-inside": "ok", "symlink-outside": E128,
             "fifo": E128, "non-utf8": E128 if DARWIN else UTF8},
    "dotgit": {"absent": E128, "regular": E128, "directory": E128, "symlink-inside": "ok", "symlink-outside": "ok",
               "fifo": E128, "non-utf8": E128 if DARWIN else "ok"},
}
EXPECT["parent1"] = EXPECT["parent2"] = EXPECT["root"]


class PathMatrixTest(CacheCase):  # row R3
    def build(self, sandbox):
        """sandbox/p1/p2/r, a repository; returns the paths by role."""
        root = self.repo(os.path.join(sandbox, "p1", "p2", "r"))
        return {"root": root, "parent1": os.path.dirname(root), "parent2": os.path.dirname(os.path.dirname(root)),
                "dotgit": os.path.join(root, ".git")}

    def apply(self, sandbox, paths, role, state):
        """Put ``state`` at ``role``; return the root the check is then given."""
        root = paths["root"]
        target = paths[role]
        if state == "non-utf8":
            if role == "dotgit":
                dest = os.path.join(sandbox, "g\udcff")
                try:
                    os.rename(target, dest)
                except OSError as e:
                    self.assertTrue(DARWIN and e.errno == errno.EILSEQ, e)
                    self.aside(target)
                os.symlink(dest, target)
                return root
            new = target + "\udcff"
            try:
                os.rename(target, new)
            except OSError as e:
                self.assertTrue(DARWIN and e.errno == errno.EILSEQ, e)
            return new + root[len(target):]
        if state == "symlink-inside":
            dest = os.path.join(root, ".real") if role == "dotgit" else os.path.join(sandbox, "moved")
            os.rename(target, dest)
            os.symlink(".real" if role == "dotgit" else dest, target)
            return root
        if state == "symlink-outside":
            if role == "dotgit":
                dest = os.path.join(sandbox, "outside.git")
                os.rename(target, dest)
            else:
                dest = os.path.join(sandbox, "outside")
                os.mkdir(dest)
                self.aside(target)
            os.symlink(dest, target)
            return root
        self.aside(target)
        if state == "regular":
            with open(target, "w", encoding="utf-8") as fh:
                fh.write("gitdir: nowhere\n")
        elif state == "directory":
            os.mkdir(target)
        elif state == "fifo":
            os.mkfifo(target)
        return root

    def test_generated_matrix(self):
        cases = [(r, s, m) for r in ROLES for s in STATES for m in MOMENTS]
        rng = random.Random(SEED)
        rng.shuffle(cases)
        print("CI2b.1 path matrix seed %d, %d cases" % (SEED, len(cases)), file=sys.stderr)
        for role, state, moment in cases:
            with self.subTest(role=role, state=state, moment=moment):
                gitinfo._clear_toplevel_cache()
                sandbox = tempfile.mkdtemp(dir=self.tmp)
                paths = self.build(sandbox)
                if moment == "use":
                    self.assert_calls(paths["root"], "ok", 2)
                    self.assertEqual(len(gitinfo._TOPLEVEL_CACHE), 1)
                checked = self.apply(sandbox, paths, role, state)
                expected = EXPECT[role][state]
                stored = dict(gitinfo._TOPLEVEL_CACHE)
                self.assert_calls(checked, expected, 3)
                if expected != "ok":
                    self.assertEqual(gitinfo._TOPLEVEL_CACHE, stored)  # a refusal is never stored
                if checked != paths["root"]:  # the old spelling after a rename to a non-UTF-8 name
                    self.assert_calls(paths["root"], "ok" if DARWIN else E128, 2)


class RacyTest(CacheCase):
    """D-1: a positive is not stored while a keyed timestamp is within gitinfo._RACY_NS of the check's start (a rewrite
    undone inside one coarse tick would leave bytes, inode, size and times as they were); once settled it is."""

    def test_margin_is_20_ms(self):  # larger than the coarsest Linux tick (10 ms at HZ=100)
        self.assertEqual(gitinfo._RACY_NS, 20_000_000)

    def fresh_then_settled(self, touch):
        touch()  # a keyed timestamp is now fresh
        now = time.time_ns()  # gitinfo's clock is held at the touch, so a slow machine cannot age the stamp
        before = self.starts()
        with mock.patch.object(gitinfo, "time", types.SimpleNamespace(time_ns=lambda: now), create=True):
            self.assert_calls(self.root, "ok", 2)
        self.assertEqual(self.starts() - before, 2)  # neither call stored the positive
        self.assertEqual(gitinfo._TOPLEVEL_CACHE, {})
        self.settle()
        before = self.starts()
        self.assert_calls(self.root, "ok", 3)
        self.assertEqual(self.starts() - before, 1)  # settled: stored once, then hits

    def rewrite(self, path):
        with open(path, "rb") as fh:
            data = fh.read()
        st = os.stat(path)
        with open(path, "r+b") as fh:  # in place, the same bytes, the old mtime set back: only st_ctime_ns moves
            fh.write(data)
        os.utime(path, ns=(st.st_atime_ns, st.st_mtime_ns))
        self.assertEqual(os.stat(path).st_mtime_ns, st.st_mtime_ns)

    def test_fresh_head(self):
        self.fresh_then_settled(lambda: self.rewrite(os.path.join(self.root, ".git", "HEAD")))

    def test_fresh_config(self):
        self.fresh_then_settled(lambda: self.rewrite(os.path.join(self.root, ".git", "config")))

    def test_fresh_dot_git_ctime(self):  # chmod to its own mode: st_ctime_ns only
        dot = os.path.join(self.root, ".git")
        self.fresh_then_settled(lambda: os.chmod(dot, stat.S_IMODE(os.lstat(dot).st_mode)))

    def test_fresh_dot_git_mtime(self):  # an entry made in .git moves its st_mtime_ns (and st_ctime_ns)
        dot = os.path.join(self.root, ".git")
        self.fresh_then_settled(lambda: os.mkdir(os.path.join(dot, "fresh-entry")))

    def test_fresh_git_program(self):  # chmod of the git program found on PATH: its st_ctime_ns
        shim = os.path.join(self.bin, "git")
        self.fresh_then_settled(lambda: os.chmod(shim, 0o755))

    def test_undoing_writer_with_no_sleep(self):  # the restore may share the bad write's tick on coarse clocks
        head = os.path.join(self.root, ".git", "HEAD")
        with open(head, "rb") as fh:
            good = fh.read()
        with open(head, "r+b") as fh:
            fh.write(b"garbage\n")
            fh.truncate()
        src = os.path.join(self.tmp, "good.bytes")
        with open(src, "wb") as fh:
            fh.write(good)
        with mock.patch.dict(os.environ, {"CI2B1_ABA_GOOD": src, "CI2B1_ABA_FILE": head,
                                          "CI2B1_ABA_REF": os.path.join(self.tmp, "ref.bytes")}):
            self.assertEqual(verdict(self.root), "ok")  # git saw the good bytes
            self.assertEqual(gitinfo._TOPLEVEL_CACHE, {})
            self.assert_calls(self.root, E128, 2)

    def test_one_way_root_swap_during_the_check_is_not_stored(self):  # the key after the check must equal the one before
        git(self.root, "config", "core.bare", "true")  # the refused state A, keyed
        good = self.repo(os.path.join(self.tmp, "good"))  # settles A's timestamps too
        self.assert_calls(self.root, E128, 1)
        away = os.path.join(self.tmp, "away")
        with mock.patch.dict(os.environ, {"CI2B1_SWAP_IN": good, "CI2B1_SWAP_ROOT": self.root,
                                          "CI2B1_SWAP_AWAY": away}):
            self.assertEqual(verdict(self.root), "ok")  # git saw the good repository put at the path
            self.assertEqual(gitinfo._TOPLEVEL_CACHE, {})
            self.aside(self.root)
            os.rename(away, self.root)  # A is back, its .git, HEAD and config untouched
            self.assert_calls(self.root, E128, 2)

    def test_config_absent_is_cached(self):  # D-3: an absent config is keyed as absent
        self.aside(os.path.join(self.root, ".git", "config"))
        self.settle()
        before = self.starts()
        self.assert_calls(self.root, "ok", 3)
        self.assertEqual(self.starts() - before, 1)


def unkeyed_oracle(data):
    """The words test written independently of gitinfo: ASCII case folding by bytes.lower()."""
    low = data.lower()
    return b"worktree" in low or b"include" in low


class UnkeyedWordsTest(unittest.TestCase):  # D-2: seeded generated inputs over the whole class
    SEED = 20261129

    def test_generated(self):
        rng = random.Random(self.SEED)
        print("CI2b.1 _UNKEYED_WORDS seed %d" % self.SEED, file=sys.stderr)
        cases = []
        for word in (b"worktree", b"include"):
            for mask in range(1 << len(word)):  # every case spelling
                cases.append(bytes(c - 32 if mask >> i & 1 else c for i, c in enumerate(word)))
        for _ in range(3000):
            word = rng.choice((b"worktree", b"include"))
            spelled = bytes(c - 32 if rng.random() < 0.5 else c for c in word)
            kind = rng.randrange(5)
            if kind == 1:  # a letter dropped
                i = rng.randrange(len(spelled))
                spelled = spelled[:i] + spelled[i + 1:]
            elif kind == 2:  # a letter replaced by any byte
                i = rng.randrange(len(spelled))
                spelled = spelled[:i] + bytes([rng.randrange(256)]) + spelled[i + 1:]
            elif kind == 3:  # a byte put inside
                i = rng.randrange(1, len(spelled))
                spelled = spelled[:i] + bytes([rng.randrange(256)]) + spelled[i:]
            elif kind == 4:  # a neighbour of a letter (one off in the byte value, both cases)
                i = rng.randrange(len(spelled))
                spelled = spelled[:i] + bytes([(spelled[i] + rng.choice((-1, 1, 31, -31, 33, -33))) % 256]) + spelled[i + 1:]
            pad = lambda: bytes(rng.randrange(256) for _ in range(rng.randrange(12)))  # noqa: E731
            cases.append(pad() + spelled + pad())
        for _ in range(500):
            cases.append(bytes(rng.randrange(256) for _ in range(rng.randrange(40))))
        hits = 0
        for data in cases:
            with self.subTest(data=data):
                expected = unkeyed_oracle(data)
                hits += expected
                self.assertEqual(bool(gitinfo._UNKEYED_WORDS.search(data)), expected)
        self.assertGreater(hits, 500)  # both verdicts are well represented
        self.assertGreater(len(cases) - hits, 500)


class ThreadsTest(CacheCase):  # row R4
    def test_threads_same_and_different_roots(self):
        second = self.repo(os.path.join(self.tmp, "second"))
        sub = os.path.join(self.root, "sub")
        os.mkdir(sub)
        plan = ((self.root, "ok"), (second, "ok"), (sub, TOP))
        errors = []
        seen = []
        lock = threading.Lock()

        def work():
            try:
                for _ in range(10):
                    for root, expected in plan:
                        got = verdict(root)
                        with lock:
                            seen.append((root, got, expected))
            except BaseException as e:  # any exception at all is a failure of the cache
                with lock:
                    errors.append(e)

        threads = [threading.Thread(target=work) for _ in range(6)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.assertEqual(errors, [])
        self.assertEqual(len(seen), 6 * 10 * 3)
        self.assertEqual([s for s in seen if s[1] != s[2]], [])
        self.assertEqual(len(gitinfo._TOPLEVEL_CACHE), 2)
        self.assertEqual(set(gitinfo._TOPLEVEL_CACHE.values()), {True})


class _Sub(str):
    pass


class ExactTypeTest(CacheCase):  # row E: verdicts as before the cache; nothing stored
    def test_not_exact_str_is_never_cached(self):
        for root in (self.root.encode(), pathlib.Path(self.root), _Sub(self.root)):
            with self.subTest(root=type(root).__name__):
                before = self.starts()
                self.assert_calls(root, "ok", 3)
                self.assertEqual(self.starts() - before, 3)
                self.assertEqual(gitinfo._TOPLEVEL_CACHE, {})

    def test_refused_values(self):
        with self.assertRaises(TypeError):
            gitinfo._require_toplevel(None)
        for root, expected in ((self.root + "\0x", UNUSABLE), (self.root + "\ud800", UNUSABLE)):
            with self.subTest(root=repr(root[-3:])):
                self.assert_calls(root, expected, 2)
        here = os.getcwd()
        self.addCleanup(os.chdir, here)
        for cwd, expected in ((self.tmp, E128), (self.root, TOP)):  # "" is git's cwd, and never the same file
            with self.subTest(empty_in=cwd):
                os.chdir(cwd)
                self.assert_calls("", expected, 2)
        self.assertEqual(gitinfo._TOPLEVEL_CACHE, {})


class VersionRowsTest(CacheCase):  # row PC1
    def test_4300_and_4301_digit_names(self):
        for n in (4300, 4301):
            with self.subTest(digits=n):
                self.assert_calls(os.path.join(self.tmp, "1" * n), E128, 2)
        self.assertEqual(gitinfo._TOPLEVEL_CACHE, {})

    def test_code_point_whose_category_differs(self):
        ch = "\U0001F6DC"  # unassigned before Unicode 15.0 (Python 3.12), So after
        self.assertEqual(unicodedata.category(ch), "So" if sys.version_info >= (3, 12) else "Cn")
        root = self.repo(os.path.join(self.tmp, "u" + ch))
        before = self.starts()
        self.assert_calls(root, "ok", 3)
        self.assertEqual(self.starts() - before, 1)


if __name__ == "__main__":
    unittest.main()
