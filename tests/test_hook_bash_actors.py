"""Tests of the PreToolUse Bash hook through the production entry (``python3 -m gates hook PreToolUse``,
``tests.hookrun.run_hook``): the alias, hooks-dir, option-write, env-write, global ``-c`` and RULE-A classes of Task 3b.2
(fix rounds 2 to 5), split from tests/test_hook_bash.py by class with no test changed (Task 3b.3 batch). The expected
values are written by hand from the task-3b.2 input-domain table (row ids in the comments)."""
import os
import unittest

from gates.lib import gitinfo, shellscan
from gates.lib.yamlsub import emit
from gates.tools import githooks
from tests.helpers import commit_all, git, make_repo, minimal_config
from tests.hook_bash_support import (ActorCase, ALIAS_LINE, C_LINE, FW, HOOK_BOUND, HookCase, N_FLAG_LINE, NOT_GIT, WAY,
    WLINE, write)


UNSTAGED_LINE = ("FAIL hook.bash.unstaged: a.txt: tracked file has unstaged changes; stage it or stash it, so the gates read "
                 "the tree being committed\n")


# ---- fix round 2, part B (review 2: R2-1 .. R2-7, U1, C4-2). Expected lines are hand-written from the table. ----
class AliasChainHookTest(HookCase):
    """R2-2 (F-20261126-zapk) and R2-3 (F-20261126-yfpy) through the hook, the git hooks installed (a healthy
    ``pre-commit``, so ``-n`` is the bypass) and a clean tree: the exact stderr of each member."""

    def setUp(self):
        super().setUp()
        self.assertEqual(githooks.install(self.R, FW), [])
        self.W = self.worktree("W", "-b", "wb")

    def alias(self, **aliases):
        for name, value in aliases.items():
            git(self.R, "config", "alias." + name, value)

    def check(self, command, want):
        for kw, cwd in (({}, self.R), ({"agent": self.agent(self.W)}, self.W)):   # the main session, a bound subagent
            r = self.B(command, cwd=cwd, **kw)
            self.assertEqual((r.returncode, r.stdout, r.stderr), (2, "", want), (command, cwd))
        self.assertFalse(self.gates_ran(), command)

    def test_shell_alias_through_an_alias_R2_2(self):
        self.alias(ci="commit", x1="!git commit -n -m m", x2="!git ci -n -m m", y1="x2", y2="!git x1", y3="!git x2",
                   v4="!GIT_DIR=/x git ci")
        for name, want in (("x1", N_FLAG_LINE + ALIAS_LINE), ("x2", N_FLAG_LINE + ALIAS_LINE),
                           ("y1", N_FLAG_LINE + ALIAS_LINE), ("y2", N_FLAG_LINE + ALIAS_LINE),
                           ("y3", N_FLAG_LINE + ALIAS_LINE), ("v4", ALIAS_LINE)):
            with self.subTest(alias=name):
                self.check("git %s -m m" % name, want)

    def test_shell_alias_with_a_split_commit_word_or_alias_name_R2_3(self):   # controller's mutant A8
        self.alias(ci="commit", s1='!git com""mit -m m', s2="!git com\\mit -n", s3='!git c""i -n -m m', s4="!git p1",
                   p1="x2", x2="!git ci -n -m m", s5='!git p""1')
        for name, want in (("s1", ALIAS_LINE), ("s2", N_FLAG_LINE + ALIAS_LINE), ("s3", N_FLAG_LINE + ALIAS_LINE),
                           ("s4", N_FLAG_LINE + ALIAS_LINE), ("s5", N_FLAG_LINE + ALIAS_LINE)):
            with self.subTest(alias=name):
                self.check("git %s -m m" % name, want)

    def test_split_commit_alias_R2_3_n_flag(self):
        self.alias(q1='com""mit -n', q3="com\\mit -n", q5='com""mit', q6="q5", q7='q""5 -n')
        for name in ("q1", "q3", "q7"):
            with self.subTest(alias=name):
                self.check("git %s -m m" % name, N_FLAG_LINE)
        self.check("git q5 -n -m m", N_FLAG_LINE)
        self.check("git q6 -n -m m", N_FLAG_LINE)

    def test_split_commit_alias_R2_3_dirty_tree(self):
        self.alias(q5='com""mit', q6="q5", q7='q""5')
        self.dirty()
        self.dirty(self.W)   # the subagent's worktree is a tree of its own
        for name in ("q5", "q6", "q7"):
            with self.subTest(alias=name):
                self.check("git %s -m m" % name, UNSTAGED_LINE)

    def test_split_commit_alias_R2_3_clean_tree_passes(self):   # hooks healthy: the alias commits as `git commit` does
        self.alias(q5='com""mit', q6="q5")
        for name in ("q5", "q6"):
            self.passes(self.B("git %s -m m" % name), name)
        self.assertFalse(self.gates_ran())


class HooksDirHookTest(HookCase):
    """R2-6 (F-20261126-j26u), rows HR8 and HR9 through the production hook (``pre_bash._run_gates``): the hooks directory
    forms. A ``pre-commit`` that is not a regular framework file reads as not healthy, so the gates run and the commit is
    refused exactly when they FAIL; a ``pre-push`` form does not decide a commit. Every call is bounded (C4-2)."""

    BOUND = 30

    def hooks(self):
        d = gitinfo.hooks_dir(self.R)
        os.makedirs(d, exist_ok=True)
        return d

    def shim(self, name, hooks=None):
        path = os.path.join(hooks or self.hooks(), name)
        with open(path, "wb") as fh:
            fh.write(githooks.shim(name, FW))
        os.chmod(path, 0o755)

    def form(self, name, form):
        path = os.path.join(self.hooks(), name)
        if form == "symlink":
            target = os.path.join(self.tmp, "outside-" + name)
            with open(target, "wb") as fh:
                fh.write(githooks.shim(name, FW))
            os.chmod(target, 0o755)
            os.symlink(target, path)
        elif form == "directory":
            os.mkdir(path)
        else:
            os.mkfifo(path)

    def failing_tests(self):
        cfg = dict(minimal_config())
        cfg["commands"] = {"test": "exit 3"}
        write(os.path.join(self.R, ".strict-delivery", "config.yml"), emit(cfg))
        commit_all(self.R, "failing test command")

    def ran_once(self):
        with open(self.marker, encoding="utf-8") as fh:
            self.assertEqual(fh.read(), "ran\n")

    def commit(self):
        return self.B("git commit -m m", timeout=self.BOUND)

    def equal_to_the_default(self, spelling):
        default = os.path.join(self.R, ".git", "hooks")
        git(self.R, "config", "core.hooksPath", spelling)
        self.passes(self.commit(), spelling)   # nothing installed: the gates run
        self.ran_once()
        os.makedirs(default, exist_ok=True)
        self.shim("pre-commit", default)
        self.shim("pre-push", default)
        self.passes(self.commit(), spelling)   # installed there: git runs them itself, the gates do not run twice
        self.ran_once()

    def test_hooks_path_equal_to_the_default_reads_as_unset_HR9_absolute(self):
        self.equal_to_the_default(os.path.join(self.R, ".git", "hooks"))

    def test_hooks_path_equal_to_the_default_reads_as_unset_HR9_relative(self):
        self.equal_to_the_default(".git/hooks")

    def test_hooks_path_nested_in_the_default_is_judged_at_that_path_HR9(self):
        default = os.path.join(self.R, ".git", "hooks")
        nested = os.path.join(default, "nested")
        git(self.R, "config", "core.hooksPath", nested)
        os.makedirs(nested)
        self.shim("pre-commit", default)   # installed in the default directory only: not where git looks
        self.shim("pre-push", default)
        self.passes(self.commit())
        self.ran_once()
        self.shim("pre-commit", nested)
        self.shim("pre-push", nested)
        self.passes(self.commit())
        self.ran_once()   # still once: installed at the configured path, git runs the hook itself


def _hr8_test(kind, form):
    def test(self):
        if kind == "pre_commit_runs_gates":
            self.shim("pre-push")
            self.form("pre-commit", form)
            self.passes(self.commit())
            self.ran_once()
        elif kind == "pre_commit_failing_gates_refuse":
            self.failing_tests()
            self.shim("pre-push")
            self.form("pre-commit", form)
            r = self.commit()
            self.refused(r, "gates")
            self.assertIn("commands.test exited 3", r.stderr)
        elif kind == "pre_push_does_not_decide_a_commit":
            self.shim("pre-commit")
            self.form("pre-push", form)
            self.passes(self.commit())
            self.assertFalse(self.gates_ran())
        else:
            self.form("pre-push", form)   # pre-commit missing: the gates run
            self.passes(self.commit())
            self.ran_once()
    return test


for _form in ("symlink", "directory", "fifo"):
    for _kind in ("pre_commit_runs_gates", "pre_commit_failing_gates_refuse", "pre_push_does_not_decide_a_commit",
                  "pre_push_form_with_pre_commit_missing"):
        setattr(HooksDirHookTest, "test_HR8_%s_%s" % (_kind, _form), _hr8_test(_kind, _form))


# R2-7 (F-20261126-te2b): the write options of branch, checkout and switch in a non-plain text.
OPTION_WRITES = (
    ("branch", ("-D x", "-d x", "-f x", "-m x y", "-M x y", "-c x y", "-C x y", "-t x", "--delete x", "--force x",
                "--move x y", "--copy x y", "--track x", "--del x", "--forc x", "--mo x y", "-fD x", "-vD x")),
    ("checkout", ("-b y", "-B y", "-f", "-t y", "--force", "--track y", "--orphan y", "--detach", "--fo", "--or y",
                  "-fb y", "-qB y")),
    ("switch", ("-c y", "-C y", "-f", "-d", "--create y", "--force-create y", "--force", "--discard-changes", "--detach",
                "--track y", "--orphan y", "--cr y", "-fc y")),
)
OPTION_READS = ("branch --list", "branch -v", "branch --list x", "branch", "branch -a", "checkout feat", "switch feat",
                "checkout -- a.txt", "branch --show-current", "switch --guess feat")


class OptionWriteHookTest(HookCase):
    """R2-7 (F-20261126-te2b), the controller's ruling: a non-plain text holding ``git`` and ``branch``, ``checkout`` or
    ``switch`` with one of its create, move, copy, delete or force options is judged as a git write exactly as its plain
    form is (target: the cwd's top level; with ``-C``, ``--git-dir``, ``--work-tree`` or ``cd`` the one-plain-command line).
    A subagent bound to W with its cwd in R (not allowed) is the discriminating actor."""

    def setUp(self):
        super().setUp()
        self.W = self.worktree("W", "-b", "wb")
        self.agent_w = self.agent(self.W)
        self.X = os.path.join(self.work, "X")
        os.mkdir(self.X)
        make_repo(self.X)

    def same(self, split, plain, **kw):
        """Revision 2 (RULE-A replaces ruling R2-7's target): the plain form keeps its target verdict (a refusal for the
        subagent at cwd R); ``split`` is refused outright with the compound write line with the scanner's reason alone (A9, as
        read by F-20261216-k8mm, Q-PLG-FIX (a) 2026-12-16, plan :3335: a ``-c`` after the subcommand, ``branch -c x y`` or
        ``switch -c y``, is the subcommand's own option, not git's global ``-c``: no ruling-N1 line)."""
        a, b = self.B(split, **kw), self.B(plain, **kw)
        self.refused(b, "target")
        self.assertEqual((a.returncode, a.stdout, a.stderr), (2, "", WLINE % shellscan.scan(split).reason), split)
        return a

    def test_non_plain_write_options_judged_as_the_plain_form(self):
        outside = "FAIL hook.bash.target: %s is not a worktree this caller may write in (allowed: %s); " % (self.R, self.W)
        for sub, options in OPTION_WRITES:
            for opt in options:
                if self.is_capital_c(opt):
                    continue   # the text holds the token -C: see test_capital_c_option_is_read_as_the_global_option
                plain = "git %s %s" % (sub, opt)
                with self.subTest(command=plain):
                    r = self.same(plain + "; ls", plain, agent=self.agent_w)
                    self.assertEqual(r.stderr, WLINE % "operator ;")
                    self.assertNotIn(outside, r.stderr)   # revision 2: no target step for the text

    @staticmethod
    def is_capital_c(opt):
        return opt.split(" ")[0] == "-C"

    def test_capital_c_option_is_read_as_the_global_option(self):
        # `branch -C x y` and `switch -C y` hold the token -C; revision 2: the text is refused outright before any option
        # is read (RULE-A), the same for both actors
        for command, reason in (("git branch -C x y; ls", "operator ;"), ("git switch -C y; ls", "operator ;"),
                                ("ls && git branch -C x y", "operator &&")):
            with self.subTest(command=command):
                for kw in ({}, {"agent": self.agent_w}):
                    r = self.B(command, **kw)
                    self.assertEqual((r.returncode, r.stdout, r.stderr), (2, "", WLINE % reason), command)

    def test_non_plain_write_options_with_a_named_directory(self):   # -C <O>: the plain form names the directory's top level
        for sub, options in OPTION_WRITES:
            for opt in options:
                plain = "git -C %s %s %s" % (self.X, sub, opt)
                with self.subTest(command=plain):
                    p = self.B(plain, agent=self.agent_w)
                    self.refused(p, "target")
                    self.assertIn("FAIL hook.bash.target: %s is not a worktree this caller may write in" % self.X, p.stderr)
                    for split, reason in ((plain + "; ls", "operator ;"), ("ls && " + plain, "operator &&")):
                        want = (2, "", WLINE % reason)   # revision 2: refused outright (no -c line: F-20261216-k8mm)
                        s = self.B(split, agent=self.agent_w)
                        self.assertEqual((s.returncode, s.stdout, s.stderr), want, split)
                        s = self.B(split)   # the main session: the same refusal
                        self.assertEqual((s.returncode, s.stdout, s.stderr), want, split)

    def test_non_plain_write_options_as_the_session_in_its_worktree(self):   # pin P-c: the plain form passes there, the text does not
        for sub, options in OPTION_WRITES:
            for opt in [o for o in options if not self.is_capital_c(o)][:3]:
                with self.subTest(sub=sub, opt=opt):
                    self.passes(self.B("git %s %s" % (sub, opt)))
                    r = self.B("git %s %s; ls" % (sub, opt))
                    # A9: `switch -c y; ls` holds `-c` after the subcommand: no ruling-N1 line (F-20261216-k8mm)
                    self.assertEqual((r.returncode, r.stdout, r.stderr), (2, "", WLINE % "operator ;"))

    def test_forms_of_the_text(self):   # the sub and the option read through quotes, in either position of the text
        for command in ("ls && git checkout -B y", "git branch -\"D\" x; ls", "git bra\"\"nch -D x; ls",
                        "git 'branch' --del x; ls", "git branch -D x | cat", "(git switch -c z); ls", "ls; git switch --force-create z",
                        "git chec\\kout -b y; ls", "ls\ngit branch -f q HEAD"):
            with self.subTest(command=command):
                r = self.B(command, agent=self.agent_w)   # revision 2 (R2-7 replaced): refused outright; `(git switch -c z); ls`
                # holds `-c` after the subcommand, not git's global option: no -c line (F-20261216-k8mm)
                self.assertEqual((r.returncode, r.stdout, r.stderr), (2, "", WLINE % shellscan.scan(command).reason))
                self.assertNotIn("%s is not a worktree this caller may write in (allowed: %s)" % (self.R, self.W), r.stderr)

    def test_non_write_options_still_pass(self):   # pin P-d: the plain forms pass; the text forms are refused (RULE-A)
        for read in OPTION_READS:
            for command, reason in (("git %s; ls" % read, "operator ;"), ("ls && git %s" % read, "operator &&"),
                                    ("git %s" % read, None)):
                with self.subTest(command=command):
                    if reason is None:
                        # Task 3b.3 part 1b: the agent's recorded branch is `wb`; naming another branch is the ref list's
                        self.passes(self.B(command.replace(" feat", " wb"), agent=self.agent_w), command)
                        self.passes(self.B(command), command)
                        continue
                    for kw in ({"agent": self.agent_w}, {}):   # every read holds branch, checkout or switch
                        r = self.B(command, **kw)
                        self.assertEqual((r.returncode, r.stdout, r.stderr), (2, "", WLINE % reason), command)
        # the options of ANOTHER command in the same text: refused by the bare `branch` token (revision 2)
        for command in ("git branch --list; ls -fD", "ls -fD; git branch --list"):
            with self.subTest(command=command):
                r = self.B(command, agent=self.agent_w)
                self.assertEqual((r.returncode, r.stdout, r.stderr), (2, "", WLINE % "operator ;"), command)
        # A9 (ruling N1) as read by F-20261216-k8mm (Q-PLG-FIX (a) 2026-12-16): `-c` of another command after a `git` command
        # is not git's global `-c` (no stated cost any more); the text holds `branch`: the compound write line only
        r = self.B("git branch --list && ls -c x", agent=self.agent_w)
        self.assertEqual((r.returncode, r.stdout, r.stderr), (2, "", WLINE % "operator &&"))


class RefusedEnvWriteTest(HookCase):
    """U1 (F-20261126-ej5r): a git write behind a refused ``env`` wrapper keeps its ``not-git`` line (decision of hooks
    stream controller 4: Q3's 'not-git stays commit-only' is narrowed to the case where the program word resolves)."""

    WRITES = ("push", "merge x", "pull", "rebase x", "cherry-pick x", "revert x", "am x", "reset --hard", "update-ref x y",
              "tag x", "stash", "worktree list", "branch -D x", "checkout -b y", "switch -c y")
    WRAPPERS = (("env FOO=1", "FAIL hook.bash.not-git: env operand FOO is refused; "),
                ("env -x", "FAIL hook.bash.not-git: env option -x is refused; "),
                ('env "é=1"', "FAIL hook.bash.not-git: the program is not git; "))
    WAY = "run it with the ! prefix if you must, or ask the owner\n"

    def setUp(self):
        super().setUp()
        self.W = self.worktree("W", "-b", "wb")

    def actors(self):
        return (("session", self.R, {}), ("agent", self.W, {"agent": self.agent(self.W)}))

    def test_every_git_write_behind_a_refused_env_is_refused(self):
        for wrapper, line in self.WRAPPERS:
            for write in self.WRITES:
                command = "%s git %s" % (wrapper, write)
                for actor, cwd, kw in self.actors():
                    with self.subTest(command=command, actor=actor):
                        r = self.B(command, cwd=cwd, **kw)
                        # A9, as read by F-20261216-k8mm: `switch -c y` holds `-c` after the subcommand, not git's global
                        # option: the env line, then the compound write line (no -c line)
                        self.assertEqual((r.returncode, r.stdout, r.stderr),
                                         (2, "", line + self.WAY + WLINE % "the program is not git"))

    def test_the_target_lines_follow_the_env_line(self):   # revision 2: the compound write line follows it, no target step
        for wrapper, line in self.WRAPPERS:
            with self.subTest(wrapper=wrapper):   # outside: the subagent's cwd R is not its worktree
                r = self.B("%s git reset --hard" % wrapper, cwd=self.R, agent=self.agent(self.W))
                self.assertEqual(r.stderr, line + self.WAY + WLINE % "the program is not git")
                r = self.B("%s git -C %s reset --hard" % (wrapper, self.W))   # a named directory
                self.assertEqual(r.stderr, line + self.WAY + WLINE % "the program is not git")

    def test_unchanged_around_the_refused_wrapper(self):
        # no indicator: unchanged passes, with no env line
        for command in ("env FOO=1 git status", "env FOO=1 ls", "env -x ls", 'env "é=1" git log'):
            for actor, cwd, kw in self.actors():
                with self.subTest(command=command, actor=actor):
                    self.passes(self.B(command, cwd=cwd, **kw))
        # revision 2 (RULE-A): `branch` is an indicator (the env line first, U1 and CDP2); `env -i echo ...` and
        # `env TZ=x bash -c ...` run a program that is not git: refused outright, no env line (the wrapper is accepted)
        for command, env_line in (("env FOO=1 git branch --list", "FAIL hook.bash.not-git: env operand FOO is refused; "),
                                  ("env FOO=1 git branch", "FAIL hook.bash.not-git: env operand FOO is refused; "),
                                  ("env -i echo git reset --hard", ""), ("env TZ=x bash -c 'git reset --hard'", "")):
            for actor, cwd, kw in self.actors():
                with self.subTest(command=command, actor=actor):
                    r = self.B(command, cwd=cwd, **kw)
                    self.assertEqual((r.returncode, r.stdout, r.stderr),
                                     (2, "", (env_line + self.WAY if env_line else "") + WLINE % "the program is not git"))
        for command in ("env FOO=1 git commit -m m", "env -x git commit -m m"):   # a commit keeps its own (older) path
            r = self.B(command)
            self.assertEqual(r.returncode, 2)
            self.assertEqual(r.stderr.count("FAIL hook.bash.not-git"), 1, r.stderr)

    def test_an_accepted_env_wrapper_is_the_plain_form(self):   # `env -i` and `env NAME=V` with an allowed name are unwrapped
        outside = self.B("git reset --hard", cwd=self.R, agent=self.agent(self.W))
        self.refused(outside, "target")
        for command in ("env -i git reset --hard", "env -u FOO git reset --hard", "env TZ=x git reset --hard"):
            with self.subTest(command=command):
                self.passes(self.B(command))
                self.passes(self.B(command, cwd=self.W, agent=self.agent(self.W)))
                r = self.B(command, cwd=self.R, agent=self.agent(self.W))
                self.assertEqual((r.returncode, r.stderr), (outside.returncode, outside.stderr))


# A1 and A2 (Ruling R3-4, F-20261126-xevm): the hook-inherited GIT_DIR, GIT_WORK_TREE and GIT_INDEX_FILE refusal on every
# write branch: non-plain text and a plain command whose program is not git.
INHERITED_NAMES = ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE")
INHERITED_WRITES = ("git reset --hard; ls", "git branch -D x; ls", "ls && git tag t", "bash -c 'git reset --hard'",
                    "sh -c 'git reset --hard'", "nice git reset --hard", "echo git reset --hard", "env -i git reset --hard; ls")
INHERITED_READS = ("ls", "git status; ls", "git log -1 | cat", "git status")


class InheritedEnvWriteTest(ActorCase):
    def inherit(self, name):
        value = {"GIT_DIR": os.path.join(self.R, ".git"), "GIT_WORK_TREE": self.R,
                 "GIT_INDEX_FILE": os.path.join(self.R, ".git", "index")}[name]
        return dict(self.env, **{name: value})

    def write_member(self, name, command):   # A1; revision 2 (draft 1.2 A1): the inherited line AND the compound write line
        env = self.inherit(name)
        line = "FAIL hook.bash.target: the hook inherited %s; %s\n" % (name, WAY)
        self.exact(command, lambda actor: line + wline_of(command), env)
        for actor in self.actors():   # the plain form `git reset --hard` under the same env gives the same stderr
            with self.subTest(plain=True, actor=actor[0]):
                plain = self.run_actor("git reset --hard", actor, env)
                self.assertEqual((plain.returncode, plain.stderr), (2, line + actor[3]))

    def read_member(self, name, command):   # A2: CE8 and PB13 unchanged
        env = self.inherit(name)
        for actor in self.actors():
            with self.subTest(command=command, actor=actor[0]):
                self.passes(self.run_actor(command, actor, env), command)


def _inherited_tests():
    for n, name in enumerate(INHERITED_NAMES):
        for k, command in enumerate(INHERITED_WRITES):
            def write_test(self, name=name, command=command):
                self.write_member(name, command)
            write_test.__doc__ = "A1 %s inherited: %s" % (name, command)
            setattr(InheritedEnvWriteTest, "test_A1_%d_%02d" % (n, k), write_test)
        for k, command in enumerate(INHERITED_READS):
            def read_test(self, name=name, command=command):
                self.read_member(name, command)
            read_test.__doc__ = "A2 %s inherited: %s" % (name, command)
            setattr(InheritedEnvWriteTest, "test_A2_%d_%02d" % (n, k), read_test)


_inherited_tests()


# A3, A4 and A5 (Decision U-1, F-20261126-g6mw): a plain `git <alias>` whose chain reaches a `!` value is judged, besides the
# commit checks it gets today, by the write rules of non-plain text with the body as the text.
class ShellAliasWriteTest(ActorCase):
    def setUp(self):
        super().setUp()
        R, W = self.R, self.W
        for name, value in (("g2", "!git -C %s reset --hard" % R), ("g4", "!cd %s && git reset --hard" % R),
                            ("g5", "!git --git-dir=%s/.git reset --hard" % R), ("g7", "!git --work-tree=%s reset --hard" % R),
                            ("g6", "g2"), ("g8", "!git -C %s reset --hard" % W), ("g3", "!git reset --hard"),
                            ("gb", "!git branch -D x"), ("eh", "!echo hi"), ("gs", "!git status"),
                            ("gn", "!git g2"), ("gm", '!git g""2'), ("gq", '!git -""C %s reset --hard' % R),
                            ("gr", "!git rs"), ("rs", "reset --hard"), ("gt", "!git -C %s status" % R),
                            ("gu", "!cd %s && git status" % R)):
            git(R, "config", "alias." + name, value)

    def target_line(self, name):   # A3, revision 2 (T:690): refused for every actor, the compound write line alone
        self.exact("git %s" % name, lambda actor: WLINE % NOT_GIT)

    def test_A3_g2_dash_C_in_the_body(self):
        self.target_line("g2")

    def test_A3_g4_cd_in_the_body(self):
        self.target_line("g4")

    def test_A3_g5_git_dir_in_the_body(self):
        self.target_line("g5")

    def test_A3_g7_work_tree_in_the_body(self):
        self.target_line("g7")

    def test_A3_g6_a_chain_to_a_shell_alias(self):
        self.target_line("g6")

    def test_A3_g8_names_the_bound_worktree_and_fails_closed(self):   # the decision's stated cost: refused for the subagent bound to W
        self.target_line("g8")

    def test_A3_gn_the_body_names_another_alias(self):
        self.target_line("gn")

    def test_A3_gm_the_alias_name_is_split_by_quotes(self):
        self.target_line("gm")

    def test_A3_gq_the_option_is_split_by_quotes(self):
        self.target_line("gq")

    def test_A4_gr_the_body_names_an_alias_of_a_write(self):   # the body holds `git rs`: the alias name is an indicator
        self.target_line("gr")

    def cwd_target(self, name):   # A4, revision 2: refused for every actor (no cwd target remains)
        self.target_line(name)

    def test_A4_g3_cwd_target(self):
        self.cwd_target("g3")

    def test_A4_gb_cwd_target(self):
        self.cwd_target("gb")

    def inherited(self, name):
        env = dict(self.env, GIT_DIR=os.path.join(self.R, ".git"))
        line = "FAIL hook.bash.target: the hook inherited GIT_DIR; %s\n" % WAY
        for actor in self.actors():
            with self.subTest(alias=name, actor=actor[0]):
                r = self.run_actor("git %s" % name, actor, env)   # revision 2 (CDP2): the inherited line, then RULE-A's
                self.assertEqual((r.returncode, r.stdout, r.stderr), (2, "", line + WLINE % NOT_GIT))

    def test_A4_g3_with_GIT_DIR_inherited(self):
        self.inherited("g3")

    def test_A4_gb_with_GIT_DIR_inherited(self):
        self.inherited("gb")

    def test_A5_eh_no_git_write(self):   # EW7 and decision R2-2: the commit checks only (a clean tree: nothing; no target line)
        self.same_as_today("git eh")

    def test_A5_gs_no_git_write(self):
        self.same_as_today("git gs")

    def test_A5_gt_names_a_directory_but_writes_nothing(self):   # no write in the body: no one-plain-command line (mutant F4)
        self.same_as_today("git gt")

    def test_A5_gu_cd_but_writes_nothing(self):
        self.same_as_today("git gu")


# A6, A7 and A8 (Ruling N1, F-20261126-2z9y): `git -c` before the subcommand is refused on every git command.
class GlobalCOptionTest(ActorCase):
    def setUp(self):
        super().setUp()
        self.inc = os.path.join(self.tmp, "inc.cfg")
        write(self.inc, "[alias]\n\tzi = reset --hard\n")
        git(self.R, "config", "alias.gc", "!git -c a=b status")
        with open(os.path.join(self.R, ".git", "config"), "a", encoding="utf-8") as fh:
            fh.write("[alias]\n\tac = -c a=b status\n\tad = ac\n")   # an alias whose expansion starts with -c (git refuses it)

    def refused_c(self, command):
        self.exact(command, lambda actor: C_LINE)

    def test_A6_color_option_on_a_read(self):
        self.refused_c("git -c color.ui=never log -1")

    def test_A6_status(self):
        self.refused_c("git -c a=b status")

    def test_A6_after_no_pager(self):
        self.refused_c("git --no-pager -c a=b log")

    def test_A6_after_dash_C(self):
        self.refused_c("git -C %s -c a=b status" % self.W)

    def test_A6_command_line_alias_to_a_write(self):
        self.refused_c("git -c alias.zz=reset zz --hard")

    def test_A6_command_line_shell_alias(self):
        self.refused_c("git -c alias.zz='!git reset --hard' zz")

    def test_A6_include_path(self):
        self.refused_c("git -c include.path=%s zi" % self.inc)

    def test_A6_include_if_path(self):
        self.refused_c("git -c includeIf.onbranch:feat.path=%s zi" % self.inc)

    def test_A6_quoted_option(self):
        self.refused_c('git "-c" a=b status')

    def test_A6_env_wrapper_unwrapped(self):
        self.refused_c("env -i git -c a=b log")

    def test_A6_alias_expansion_starting_with_the_option(self):   # "after alias resolution"
        self.refused_c("git ac")

    def test_A6_alias_chain_to_an_expansion_starting_with_the_option(self):
        self.refused_c("git ad")

    def test_A7_non_plain_text(self):
        self.refused_c("git -c a=b log; ls")

    def test_A7_in_a_pipe(self):
        self.refused_c("ls | git -c a=b log")

    def test_A7_other_program(self):
        self.refused_c("bash -c 'git -c a=b log'")

    def test_A7_other_program_nice(self):
        self.refused_c("nice git -c a=b log")

    def test_A7_a_c_option_of_another_command_after_git_is_not_the_global_option(self):   # was the stated cost of ruling N1
        # F-20261216-k8mm (Q-PLG-FIX (a) 2026-12-16, plan :3335): git's global `-c` is read only before the subcommand
        for command in ("git log; wc -c f", "echo git; ls -c x", "git grep -c foo; ls"):
            for actor in self.actors():
                with self.subTest(command=command, actor=actor[0]):
                    r = self.run_actor(command, actor)
                    self.assertNotIn("global-option.-c", r.stderr, command)

    def test_A7_shell_alias_body(self):   # `gc = !git -c a=b status`: the -c line, after the lines it gets today (the cwd target)
        for actor in self.actors():
            with self.subTest(actor=actor[0]):
                r = self.run_actor("git gc", actor)
                self.assertEqual((r.returncode, r.stdout, r.stderr), (2, "", actor[3] + C_LINE))

    def test_A7_with_a_commit(self):   # a non-plain commit keeps its compound line, and the -c line follows
        for actor in self.actors():
            with self.subTest(actor=actor[0]):
                r = self.run_actor("git -c a=b commit -m m; ls", actor)
                self.assertEqual(r.returncode, 2)
                self.assertIn(C_LINE, r.stderr)
                self.assertIn("FAIL hook.bash.compound", r.stderr)

    def test_A8_no_git_token(self):   # unchanged: `-c` not after a git token
        for command in ("bash -c 'ls'", "wc -c f", "ls; wc -c f"):
            self.same_as_today(command, write=False)

    def test_A8_a_commit_without_the_option(self):
        for actor in self.actors():
            with self.subTest(actor=actor[0]):
                r = self.run_actor("git commit -m m", actor)
                if actor[3]:
                    self.assertEqual((r.returncode, r.stdout, r.stderr), (2, "", actor[3]))
                else:
                    self.passes(r)

    def test_A6_the_line_is_given_once(self):   # a plain write or commit already carries it from its global options
        for command in ("git -c a=b tag t", "git -c a=b commit -m m", "git -c a=b reset --hard", "env -i git -c a=b tag t"):
            for actor in self.actors():
                with self.subTest(command=command, actor=actor[0]):
                    r = self.run_actor(command, actor)
                    self.assertEqual(r.returncode, 2)
                    self.assertEqual(r.stderr.count(C_LINE), 1, r.stderr)

    def test_A8_other_options_named_c(self):   # `-c` after the subcommand is the subcommand's own option: plain forms unchanged
        for command in ("git log -c", "git commit -c HEAD -m m", "git diff --cc", "git -C %s status" % self.W,
                        "git grep -c -E x HEAD -- .; echo rc=$?", "git diff --stat | cut -c1-120 | head -5"):   # F-20261216-k8mm
            with self.subTest(command=command):
                for actor in self.actors():
                    r = self.run_actor(command, actor)
                    self.assertNotIn("global-option.-c", r.stderr, command)


# A12 (FP3 survivor): a `git` token only in the raw view of the text.
class RawViewGitTokenTest(ActorCase):
    def test_A12_git_token_only_in_the_raw_view(self):   # raw tokens git, x, reset; quote-removed `gitx reset --hard`
        # revision 2 (draft 1.2 A12, B10 P15): the compound write line for every actor (decision R1: a hit in either view)
        self.exact('ls; "git"x reset --hard', lambda actor: WLINE % "operator ;")

    def test_A12_quote_removed_view_only(self):   # the sibling: `gi""t` has the token only quote-removed
        self.exact('ls; gi""t reset --hard', lambda actor: WLINE % "operator ;")


# V1 (PC1 skeleton): rows that depend on the interpreter (3.9 and 3.13 both run this module through the runner). A
# BaseExceptionGroup does not exist on 3.9; nothing in this part catches it.
class InterpreterRowsTest(ActorCase):
    def test_V1_numeric_text_at_the_int_digit_limit(self):   # 4300 and 4301 digits, 3.11+ limits int() at 4300
        for n in (4300, 4301):
            digits = "9" * n
            for command, writes in (("git reset --hard %s; ls" % digits, True), ("%s; git reset --hard" % digits, True),
                                    ("git status %s; ls" % digits, False), ("%s reset --hard" % digits, False)):
                for actor in self.actors():
                    with self.subTest(n=n, command=command[:24], actor=actor[0]):
                        r = self.run_actor(command, actor)
                        if writes:   # revision 2 (RULE-A): refused for every actor
                            self.assertEqual((r.returncode, r.stdout, r.stderr), (2, "", WLINE % "operator ;"))
                        else:
                            self.passes(r)

    def test_V1_code_point_whose_category_differs_between_3_9_and_3_13(self):   # U+A7C0: unassigned in Unicode 13, Lu in 14+
        name = "Ꟁx"
        # the text holds a non-ASCII character, so it is not plain (`character`): `reset` makes it RULE-A's, every actor
        for command, want in (("git %s; ls" % name, "pass"), ("git %s reset --hard" % name, "write"),
                              ("git -c %s=1 log" % name, C_LINE), ("git -c a=b %s; ls" % name, C_LINE),
                              ("git reset --hard %s; ls" % name, "write")):
            for actor in self.actors():
                with self.subTest(command=command, actor=actor[0]):
                    r = self.run_actor(command, actor)
                    want_text = {"pass": "", "write": WLINE % "character"}.get(want, want)
                    if want_text:
                        self.assertEqual((r.returncode, r.stdout, r.stderr), (2, "", want_text))
                    else:
                        self.passes(r)


# R3-5 (F-20261126-9r6e), hook side: a broken cycle guard fails the test within the bound, it does not hang. Mutants of
# hooks controller 5: `seen.add(_fold(sub))` in ``_resolve`` removed (G3), `seen.add(name)` in ``_reached_texts`` removed (M-R3-a).
class HookAliasCycleTest(HookCase):
    def alias(self, **aliases):
        for name, value in aliases.items():
            git(self.R, "config", "alias." + name, value)

    def call(self, command):
        return self.B(command, timeout=HOOK_BOUND)

    def test_resolve_ends_on_a_self_alias(self):
        self.alias(c1="c1")
        self.passes(self.call("git c1"))

    def test_resolve_ends_on_two_aliases(self):
        self.alias(a1="a2", a2="a1")
        self.passes(self.call("git a1"))
        self.passes(self.call("git a2"))

    def test_resolve_ends_on_three_aliases_and_upper_case(self):
        self.alias(b1="b2", b2="b3", b3="b1")
        self.passes(self.call("git B1"))

    def test_shell_alias_cycle_without_commit(self):
        self.alias(p="!git q", q="!git p")
        r = self.call("git p")   # revision 2 (T:690): the body holds `git` and the alias name q: refused, within the bound
        self.assertEqual((r.returncode, r.stdout, r.stderr), (2, "", WLINE % NOT_GIT))

    def test_shell_alias_cycle_reaching_commit(self):   # R2-2: cycles end, the commit word in the cycle is still found
        self.alias(x="!git y commit", y="!git x")
        r = self.call("git x")
        self.assertEqual(r.returncode, 2)
        self.assertIn("FAIL hook.bash.alias", r.stderr)


INH_GIT_DIR = "FAIL hook.bash.target: the hook inherited GIT_DIR; " + WAY + "\n"


def wline_of(command):
    """The compound write line of ``command``: the scanner's reason for text that is not plain, else ``the program is not
    git`` (a plain other program, or a plain git command reaching a ``!`` body)."""
    s = shellscan.scan(command)
    return WLINE % (s.reason if not s.plain else NOT_GIT)


class RuleAHookTest(ActorCase):
    """B1 hand-written (draft 1.3 H2-H23, F1-F34, P1-P16, CS2 siblings, fetch): through the hook, for every actor."""

    def setUp(self):
        super().setUp()
        for name, value in (("br", "branch"), ("b2", "branch"), ("co", "checkout"), ("sw", "switch"), ("st", "status"),
                            ("bl", "branch --list")):
            git(self.R, "config", "alias." + name, value)
        self.gd = dict(self.env, GIT_DIR=os.path.join(self.R, ".git"))

    def refused_all(self, command, reason, env=None, first=""):
        self.exact(command, lambda actor: first + WLINE % reason, env)

    def passes_all(self, command, env=None):
        for actor in self.actors():
            with self.subTest(command=command, actor=actor[0]):
                self.passes(self.run_actor(command, actor, env), command)

    def test_H_aliases_and_split_options(self):   # H2-H8: was PASS for the subagent at R
        for command, reason in (("git br -D x; ls", "operator ;"), ("git b2 -D x; ls", "operator ;"),
                                ("git co -b y; ls", "operator ;"), ("git branch ';' -D x; ls", "operator ;"),
                                ("git checkout '&' -b y; ls", "operator ;"), ("git branch $'-D' x; ls", "expansion")):
            self.refused_all(command, reason)
        self.refused_all("git sw -c z; ls", "operator ;")   # H5: `-c` after the subcommand `sw`: no ruling-N1 line (F-20261216-k8mm)

    def test_H_inherited_git_dir(self):   # H10-H12 and F23, P3, P12: the inherited line, then the compound write line
        for command, reason in (("git reset --hard; ls", "operator ;"), ("bash -c 'git reset --hard'", NOT_GIT),
                                ("git branch -D x; ls", "operator ;"), ("git tag -l | head", "operator |"),
                                ("echo git reset --hard", NOT_GIT)):
            self.refused_all(command, reason, self.gd, first=INH_GIT_DIR)
        for command in ("ls", "git status; ls", "git status"):   # F21, F22, F24: unchanged
            self.passes_all(command, self.gd)

    def test_H_target_tokens_need_no_listing(self):   # H17-H19 (N2, ypxp) and H23
        X = os.path.join(self.work, "X")
        for command, reason in (("export GIT_DIR=%s/.git; git reset --hard" % X, "reserved word"),
                                ("pushd %s; git reset --hard" % X, "operator ;"),
                                ("GIT_DIR=%s/.git git reset --hard; ls" % X, "operator ;")):
            self.refused_all(command, reason)
        self.refused_all("git -c alias.zz=reset zz --hard; ls", "operator ;", first=C_LINE)

    def test_F_read_only_members_by_name(self):   # F1-F9, F12-F16, F29, F31, F32, P8, P14, P16: was PASS
        for command, reason in (("git branch --list; ls -fD", "operator ;"), ("ls -fD; git branch --list", "operator ;"),
                                ("cd sub && git branch && ls -d", "operator &&"), ("git checkout feat; ls", "operator ;"),
                                ("git branch; git log -1", "operator ;"), ("git tag -l | head", "operator |"),
                                ("git stash list | cat", "operator |"), ("git worktree list | grep x", "operator |"),
                                ("git st; ls", "operator ;"), ("git bl; ls", "operator ;"),
                                ('grep -n "git reset" notes.md; ls', "operator ;"), ("cd sub && git tag -l && ls", "operator &&"),
                                ("git branch -D x; ls", "operator ;"), ("git reset --hard; ls", "operator ;"),
                                ("git branch --list; ls", "operator ;")):
            self.refused_all(command, reason)
        self.refused_all("git branch --list && ls -c x", "operator &&")   # F3: no stated cost any more (F-20261216-k8mm)

    def test_F_no_indicator_unchanged(self):   # F10, F11, F25, F30: PASS
        for command in ("git status; git log -1", "git log --oneline | head -5", "git log -1 | cat", "ls; git status"):
            self.passes_all(command)

    def test_P_other_programs(self):   # P1, P2, P4, P15 and the CS2 siblings around a non-commit write
        for command in ('grep -n "git reset" notes.md', "echo git reset --hard", "nice git reset --hard", "echo git st",
                        "sh -c 'git reset --hard'", "bash -c 'git reset --hard'", "eval git tag t", "xargs git stash",
                        "nohup git reset --hard", "time git reset --hard", "(git reset --hard)", "{ git reset --hard; }",
                        "echo $(git reset --hard)", "echo `git reset --hard`"):
            self.exact(command, lambda actor, command=command: wline_of(command))

    def test_fetch_is_an_indicator(self):   # owner answer Q-HK5-4 (a): non-plain and other-program text; plain unchanged
        self.refused_all("git fetch; ls", "operator ;")
        self.refused_all("echo git fetch origin", NOT_GIT)
        self.refused_all("ls && git fetch --all", "operator &&")
        for actor in self.actors():   # the plain form is no write (not in GIT_WRITES): unchanged
            with self.subTest(actor=actor[0]):
                r = self.run_actor("git fetch", actor)
                self.assertNotIn("hook.bash.compound", r.stderr)

    def test_commit_text_keeps_its_own_line(self):   # T:691, draft Q4: the commit compound line alone, for every actor
        for command, reason in (("git commit -m m; ls", "operator ;"), ("git commit -m m; git reset --hard", "operator ;"),
                                ("ls && git commit -m m", "operator &&")):
            self.exact(command, lambda actor, reason=reason: "FAIL hook.bash.compound: git commit runs as its own command "
                       "(%s); %s\n" % (reason, WAY))

    def test_negatives(self):   # draft 3.2 B and C negatives: no `git` token, or no whole indicator token
        for command in ("gitk reset; ls", "legit reset; ls", "git-x reset; ls", "git resetx; ls", "git reset_x; ls",
                        "git xreset; ls", "git RESET; ls"):
            self.passes_all(command)


class ShellAliasBodyHookTest(ActorCase):
    """B2 hand-written (draft 1.2 P-e/P-f at the hook, A4 `!` body with fetch, the commit body of decision R2-2)."""

    def alias(self, **aliases):
        for name, value in aliases.items():
            git(self.R, "config", "alias." + name, value)

    def test_P_f_pins_at_the_hook(self):   # the bodies hold `git` and an alias name: refused outright, every actor
        for aliases, name in (({"x": "!echo hi", "y": "!git x"}, "y"), ({"a": "!git b", "b": "!git a"}, "a"),
                              ({"p": "!git q", "q": "status"}, "p")):
            self.alias(**aliases)
            self.exact("git " + name, lambda actor: WLINE % NOT_GIT)

    def test_bodies_with_an_indicator(self):
        self.alias(gf="!git fetch", gd='!gi""t tag t', gy="!git st", st="status")
        for name in ("gf", "gd", "gy"):
            self.exact("git " + name, lambda actor: WLINE % NOT_GIT)

    def test_body_reaching_commit_keeps_the_alias_line(self):   # decision R2-2 unchanged: no compound write line
        self.alias(gk="!git commit -m m && git reset --hard")
        for actor in self.actors():
            with self.subTest(actor=actor[0]):
                r = self.run_actor("git gk", actor)
                self.assertEqual(r.returncode, 2)
                self.assertIn("FAIL hook.bash.alias: a git alias that runs a shell command holding commit", r.stderr)
                self.assertNotIn("a git write runs as its own command", r.stderr)

    def test_body_without_git_or_indicator_unchanged(self):   # P-e, F17, F18, F27, F34: the verdict of A5 (EW7)
        self.alias(eh="!echo hi", gs="!git status")
        for name in ("eh", "gs"):
            self.same_as_today("git " + name)


class StatedLimitHookTest(ActorCase):
    """B8 (LG1, Q-HK4-1 (a)) and B9 (Q-HK5-3 (a)): pinned passes, each a stated limit beside plan P:3792."""

    LG1_NOTE = ("stated limit (owner answer Q-HK4-1 (a), beside plan P:3792): a shell alias of git defined before the "
                "session, whose text holds no git token, is not recognised")
    B9_NOTE = ("stated limit (owner answer Q-HK5-3 (a), beside plan P:3792): an alias defined only in the repository named "
               "by -C or cd, used in text that is not one plain command, is not seen by RULE-A")

    def test_B8_pre_session_shell_alias_of_git(self):   # LG1-3..5: no git token in the text (InheritedClassesTest pins too)
        for command in ("g commit -m m", "g reset --hard", "g -C %s reset --hard" % self.R):
            for actor in self.actors():
                with self.subTest(command=command, actor=actor[0]):
                    self.passes(self.run_actor(command, actor), self.LG1_NOTE)
                    self.assertFalse(self.gates_ran(), self.LG1_NOTE)

    def test_B9_alias_only_in_the_named_repository(self):
        X = os.path.join(self.work, "X")
        os.mkdir(X)
        make_repo(X)
        git(X, "config", "alias.zz", "reset --hard")
        for command in ("git -C %s zz; ls" % X, "cd %s && git zz; ls" % X):
            for actor in self.actors():
                with self.subTest(command=command, actor=actor[0]):
                    self.passes(self.run_actor(command, actor), self.B9_NOTE)
        for actor in self.actors():   # the same alias in cwd's repository is an indicator: refused (the limit is narrow)
            with self.subTest(actor=actor[0], in_cwd=True):
                git(self.R, "config", "alias.zz", "reset --hard")
                r = self.run_actor("git -C %s zz; ls" % X, actor)
                self.assertEqual((r.returncode, r.stdout, r.stderr), (2, "", WLINE % "operator ;"))


class RuleAInterpreterRowsTest(ActorCase):
    """V1 for the rows of this part: 4300/4301-digit words in an alias value and a `!` body, U+A7C0 (category differs
    between 3.9 and 3.13) in an `env` operand; the runner runs both interpreters. BaseExceptionGroup does not exist on 3.9:
    nothing in this part catches an exception (write_text_refusals raises only the TypeError of its exact-type rows)."""

    def test_V1_digits_in_alias_values(self):
        for n in (4300, 4301):
            git(self.R, "config", "alias.dg", "reset --hard " + "9" * n)
            git(self.R, "config", "alias.dh", "!git reset --hard " + "9" * n)
            self.exact("git dg; ls", lambda actor: WLINE % "operator ;")
            self.exact("git dh", lambda actor: WLINE % NOT_GIT)

    def test_V1_code_point_in_an_env_operand(self):
        cp = "Ꟁ"
        self.exact('env "%s=1" git reset --hard' % cp,
                   lambda actor: "FAIL hook.bash.not-git: the program is not git; " + WAY + "\n" + WLINE % NOT_GIT)
        self.exact("env %s=1 git reset --hard" % cp, lambda actor: WLINE % "character")


if __name__ == "__main__":
    unittest.main()
