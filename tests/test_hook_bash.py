"""Tests of the PreToolUse Bash hook (Task 3b.2, Producer 10 and the plan's Step 1 tests), run through the production entry
(``python3 -m gates hook PreToolUse``, ``tests.hookrun.run_hook``) on real repositories and linked worktrees. The expected
values are written by hand from the task-3b.2 input-domain table (row ids in the comments)."""
import json
import os
import shutil
import resource
import subprocess
import unittest

from gates.lib import gitinfo, session, shellscan
from gates.lib.yamlsub import emit
from gates.tools import githooks
from tests import hookrun
from tests.helpers import GitIsolatedTestCase, commit_all, git, make_repo, minimal_config

FW = hookrun.FW
ASK = "ask-id"
# hand-written stderr lines (one line each, newline included) of the alias and -n refusals
ALIAS_LINE = ("FAIL hook.bash.alias: a git alias that runs a shell command holding commit is refused, its commit cannot be "
              "checked; the human can run the command with the ! prefix\n")
N_FLAG_LINE = "FAIL hook.bash.bypass.n-flag: git commit -n skips the hooks; the human can run the command with the ! prefix\n"
UNSTAGED_LINE = ("FAIL hook.bash.unstaged: a.txt: tracked file has unstaged changes; stage it or stash it, so the gates read "
                 "the tree being committed\n")


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)


def cpu_seconds():
    """User plus system CPU time of the children this process has waited for (a hook subprocess and what it ran): the HR3
    "returns within 5 s" assertion reads CPU time, so a loaded machine cannot fail it (R3-6, F-20261126-y6tf); the
    subprocess timeout of ``HookCase.B`` stays the wall-clock bound that fails a blocked call (C4-2)."""
    used = resource.getrusage(resource.RUSAGE_CHILDREN)
    return used.ru_utime + used.ru_stime


def user_line(text):
    return json.dumps({"type": "user", "message": {"role": "user", "content": text}})


class HookCase(GitIsolatedTestCase):
    """``R`` is a strict-profile repository on branch ``feat`` whose ``commands.test`` appends to a marker file."""

    def setUp(self):
        super().setUp()
        self.R = os.path.join(self.work, "R")
        os.mkdir(self.R)
        self.marker = os.path.join(self.tmp, "marker")
        cfg = dict(minimal_config())
        cfg["commands"] = {"test": "echo ran >> %s" % self.marker}
        make_repo(self.R, cfg)
        write(os.path.join(self.R, "a.txt"), "one\n")
        commit_all(self.R, "a")
        git(self.R, "checkout", "-q", "-b", "feat")
        self.plugin = os.path.join(self.tmp, "plugin")
        os.mkdir(self.plugin)
        self.env = {"CLAUDE_PLUGIN_DATA": self.plugin, "PATH": os.environ["PATH"], "HOME": os.path.join(self.tmp, "home"),
                    "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": "/dev/null"}
        self.nproj = 0

    def gates_ran(self):
        return os.path.exists(self.marker)

    def B(self, command, cwd=None, agent=None, env=None, tool_input=None, timeout=None):
        """The hook's answer to ``command``. ``timeout`` (seconds): a hook that has not returned then is killed and the
        test FAILS (C4-2, F-20261126-d2cx; a call that may block on a FIFO is always bounded this way)."""
        cwd = cwd or self.R
        fields = {"tool_input": tool_input if tool_input is not None else {"command": command, "description": "d"}}
        if agent:
            fields.update(agent)
        try:
            return hookrun.run_hook("PreToolUse", hookrun.payload("PreToolUse", cwd, **fields),
                                    env if env is not None else self.env, FW, timeout=timeout)
        except subprocess.TimeoutExpired:
            self.fail("the hook blocked: no answer within %s s for %r" % (timeout, command))

    def passes(self, r, msg=""):
        self.assertEqual((r.returncode, r.stdout, r.stderr), (0, "", ""), msg)

    def refused(self, r, *ids, absent=()):
        self.assertEqual(r.returncode, 2, r.stderr)
        self.assertEqual(r.stdout, "")
        for ident in ids:
            self.assertIn("FAIL hook.bash.%s" % ident, r.stderr)
        for ident in absent:
            self.assertNotIn("FAIL hook.bash.%s" % ident, r.stderr)

    def worktree(self, name, *args):
        path = os.path.join(self.work, name)
        git(self.R, "worktree", "add", "-q", *(list(args) + [path]))
        return path

    def agent(self, worktree, record=True, prompt=None, state=True):
        """The payload fields of subagent ``a1`` bound to ``worktree`` (a dispatch record of its first prompt; every
        call has its own prompt, so one call's record never binds another's agent)."""
        self.nproj += 1
        prompt = prompt or "brief %d" % self.nproj
        d = os.path.join(self.tmp, "proj%d" % self.nproj)
        os.makedirs(os.path.join(d, "sess-1", "subagents"))
        main_t = os.path.join(d, "sess-1.jsonl")
        write(main_t, user_line("MAIN prompt") + "\n")
        write(os.path.join(d, "sess-1", "subagents", "agent-a1.jsonl"), user_line(prompt) + "\n")
        if record and state:
            with session.locked(self.env, "sess-1") as st:
                session.add_dispatch(st, session.prompt_sha(prompt), "implementer", 1, "session", worktree,
                                     self.branch_of(worktree))
        return {"agent_id": "a1", "agent_type": "implementer", "transcript_path": main_t}

    def branch_of(self, worktree):
        """Task 3b.3 part 1b: the dispatch record names the branch the worktree is on (the ref list refuses a write away from
        the recorded branch); ``feat`` for a worktree that is not on a branch or does not exist."""
        try:
            return git(worktree, "symbolic-ref", "--short", "-q", "HEAD") or "feat"
        except Exception:
            return "feat"

    def dirty(self, root=None):
        write(os.path.join(root or self.R, "a.txt"), "changed\n")

    def failing_git_env(self, case_body, name="fakegit"):
        """``env`` with a fake ``git`` first on PATH: ``case_body`` is the body of a shell ``case "$*" in ... esac``
        (the arguments joined); every call it does not match runs the real git."""
        real = shutil.which("git", path=self.env["PATH"])
        fake = os.path.join(self.tmp, name)
        os.mkdir(fake)
        write(os.path.join(fake, "git"), '#!/bin/sh\ncase "$*" in\n%s\nesac\nexec "%s" "$@"\n' % (case_body, real))
        os.chmod(os.path.join(fake, "git"), 0o755)
        return dict(self.env, PATH=fake + os.pathsep + self.env["PATH"])


class CommitTest(HookCase):
    def test_add_and_commit_refused_no_gate_run(self):   # CS1, CR12
        for sep in ("&&", ";", "||", "|", "&", "\n"):
            with self.subTest(sep=repr(sep)):
                self.refused(self.B("git add x %s git commit -m m" % sep), "compound")
                self.refused(self.B("git commit -m m %s true" % sep), "compound")
        self.assertFalse(self.gates_ran())

    def test_each_wrapper_refused(self):   # CS2, CP2
        for command in ("(git commit -m m)", "{ git commit -m m; }", "echo $(git commit -m m)", "sh -c 'git commit -m m'",
                        "bash -c \"git commit -m m\"", "eval git commit -m m", "nohup git commit -m m",
                        "xargs git commit", "echo git commit", "grep \"git commit\" docs", "time git commit -m m",
                        "command git commit -m m"):
            with self.subTest(command=command):
                r = self.B(command)
                self.refused(r)
                self.assertRegex(r.stderr, r"FAIL hook\.bash\.(compound|not-git)")
        self.assertFalse(self.gates_ran())

    def test_index_override_refused(self):   # CE1, CE2
        for command in ("GIT_INDEX_FILE=x git commit -m m", "env GIT_INDEX_FILE=x git commit -m m",
                        "env -i GIT_INDEX_FILE=x git commit -m m"):
            with self.subTest(command=command):
                self.refused(self.B(command), "index")
        self.assertFalse(self.gates_ran())

    def test_git_dir_assignments_refused(self):   # CE3, TR32
        for command in ("GIT_DIR=x git commit -m m", "GIT_WORK_TREE=x git commit -m m", "env GIT_DIR=x git commit -m m",
                        "GIT_COMMON_DIR= git commit -m m", "GIT_OBJECT_DIRECTORY=x git commit -m m"):
            with self.subTest(command=command):
                self.refused(self.B(command), "target")

    def test_inherited_git_env_refused(self):   # CE7, PB13, PB14
        for name in ("GIT_INDEX_FILE", "GIT_DIR", "GIT_WORK_TREE"):
            for value in ("/nowhere", ""):
                with self.subTest(name=name, value=value):
                    env = dict(self.env)
                    env[name] = value
                    r = self.B("git commit -m m", env=env)
                    self.refused(r, "target")
                    self.assertIn(name, r.stderr)
                    self.assertFalse(self.gates_ran())
        env = dict(self.env, GIT_INDEX_FILE="a", GIT_DIR="b", GIT_WORK_TREE="c")
        self.assertEqual(self.B("git commit -m m", env=env).stderr.count("the hook inherited"), 3)

    def test_inherited_env_non_commit_passes(self):   # CE8
        self.passes(self.B("ls", env=dict(self.env, GIT_INDEX_FILE="/nowhere")))

    def test_quoted_separator_reaches_clean_tree_check(self):   # CS3
        self.dirty()
        r = self.B('git commit -m "a && b"')
        self.refused(r, "unstaged", absent=("compound",))
        self.assertFalse(self.gates_ran())

    def test_lone_commit_on_clean_tree_runs_gates(self):   # CR1, CR16
        self.passes(self.B("git commit -m m"))
        self.assertTrue(self.gates_ran())
        with open(self.marker, encoding="utf-8") as fh:
            self.assertEqual(fh.read(), "ran\n")

    def test_staged_then_changed_refused_before_gates(self):   # CU1
        git(self.R, "add", "a.txt")
        self.dirty()
        r = self.B("git commit -m m")
        self.refused(r, "unstaged")
        self.assertIn("a.txt: tracked file has unstaged changes; stage it or stash it, so the gates read the tree being "
                      "committed", r.stderr)
        self.assertFalse(self.gates_ran())

    def test_commit_a_with_unstaged_change_refused(self):   # CU2
        self.dirty()
        self.refused(self.B("git commit -a -m m"), "unstaged")
        self.assertFalse(self.gates_ran())

    def test_unstaged_deletion_refused(self):   # CU3
        os.rename(os.path.join(self.R, "a.txt"), os.path.join(self.tmp, "a.moved"))
        r = self.B("git commit -m m")
        self.refused(r, "unstaged")
        self.assertIn("a.txt", r.stderr)
        self.assertFalse(self.gates_ran())

    def test_untracked_file_not_listed(self):   # CU7
        write(os.path.join(self.R, "new.txt"), "x\n")
        self.passes(self.B("git commit -m m"))

    def test_unusual_names_one_line_each(self):   # HR6, CU10
        write(os.path.join(self.R, "sp ace.txt"), "1\n")
        write(os.path.join(self.R, "nl\nname.txt"), "1\n")
        write(os.path.join(self.R, "é.txt"), "1\n")
        commit_all(self.R, "names")
        for name in ("sp ace.txt", "nl\nname.txt", "é.txt"):
            write(os.path.join(self.R, name), "2\n")
        r = self.B("git commit -m m")
        self.refused(r, "unstaged")
        self.assertEqual(r.stderr.count("FAIL hook.bash.unstaged"), 3)
        self.assertIn("nl\\nname.txt", r.stderr)
        self.assertIn("sp ace.txt", r.stderr)

    def test_bypass_forms(self):   # CN1-CN3, CN17, TX1-TX36 (the plan's table)
        cases = (("git commit --no-verify -m m", True), ("git commit --no-veri -m m", True),
                 ("git commit --no-verbose -m m", True), ("git commit -n -m m", True), ("git commit -an", True),
                 ("git commit -nm x", True), ("git commit -mn", False), ("git commit -m -n", False),
                 ("git push -n", False), ("git -c core.hooksPath=/dev/null commit -m m", True),
                 ("git config core.HooksPath x", True), ("GIT_CONFIG_COUNT=1 git status", True),
                 ("GIT_CONFIG_GLOBAL=x git status", True), ("HOME=/tmp git commit -m m", True),
                 ("export HOME=x", True), ("env -u HOME git commit -m m", True), ("XDG_CONFIG_HOME=x ls", True),
                 ("git commit -m 'use --no-verify'", True), ("echo ok", False), ("git status --no-pager", False),
                 ("cd; echo $HOME", False))
        for command, expected in cases:
            with self.subTest(command=command):
                r = self.B(command)
                self.assertEqual("hook.bash.bypass" in r.stderr, expected, r.stderr)
                if expected:
                    self.assertEqual(r.returncode, 2)

    def test_alias_resolved(self):   # EW6, CN12, CR1
        git(self.R, "config", "alias.ci", "commit")
        self.refused(self.B("git ci --no-verify -m m"), "bypass.no-verify")
        self.refused(self.B("git ci -n -m m"), "bypass.n-flag")
        # R2-4 (F-20261126-9azm), plan :3697 "alias.x = !git commit used as git x (refused)": on a CLEAN tree with the git
        # hooks installed the one line is hook.bash.alias, exactly (nothing else can refuse it: no unstaged path, no bypass)
        self.assertEqual(githooks.install(self.R, FW), [])
        git(self.R, "config", "alias.x", "!git commit")
        with open(self.marker, encoding="utf-8") as fh:   # the calls above ran the gates (a text refusal does not stop them)
            before = fh.read()
        r = self.B("git x -m m")
        self.assertEqual((r.returncode, r.stdout, r.stderr), (2, "", ALIAS_LINE))
        with open(self.marker, encoding="utf-8") as fh:
            self.assertEqual(fh.read(), before)   # the alias refusal itself runs no gates
        self.dirty()
        self.refused(self.B("git ci -m m"), "unstaged")
        self.refused(self.B("git x -m m"), absent=("bypass",))   # the dirty-tree case, kept as the second assertion

    def test_alias_in_compound_without_commit_word(self):   # EW8
        git(self.R, "config", "alias.ci", "commit")
        self.refused(self.B("ls && git ci -m m"), "compound")

    def test_healthy_git_hooks_skip_double_run(self):   # CR2
        self.assertEqual(githooks.install(self.R, FW), [])
        git(self.R, "status", "-s")
        self.passes(self.B("git commit -m m"))
        self.assertFalse(self.gates_ran())

    def test_gates_hooks_missing_runs_gates(self):   # CR3
        self.passes(self.B("git commit -m m"))
        self.assertTrue(self.gates_ran())

    def test_gates_strict_test_failure_kept(self):   # CR8
        cfg = dict(minimal_config())
        cfg["commands"] = {"test": "exit 3"}
        write(os.path.join(self.R, ".strict-delivery", "config.yml"), emit(cfg))
        commit_all(self.R, "failing test command")
        r = self.B("git commit -m m")
        self.refused(r, "gates")
        self.assertIn("commands.test exited 3", r.stderr)

    def test_config_error_refuses_commit_only(self):   # CC1, CC2, PB11
        write(os.path.join(self.R, ".strict-delivery", "config.yml"), "schema: [\n")
        r = self.B("git commit -m m")
        self.refused(r, "config")
        self.assertIn("no commit runs until the config loads", r.stderr)
        for command in ("ls", "git status", "git log"):
            self.passes(self.B(command), command)

    def test_config_error_text_refusals_apply(self):   # CC3, PB26
        write(os.path.join(self.R, ".strict-delivery", "config.yml"), "schema: [\n")
        self.refused(self.B("git commit --no-verify -m m"), "bypass.no-verify", "config")
        self.refused(self.B("HOME=x ls"), "bypass.home")

    def test_no_config_is_silent(self):   # PB12
        os.rename(os.path.join(self.R, ".strict-delivery", "config.yml"), os.path.join(self.tmp, "config.moved"))
        self.passes(self.B("git commit --no-verify -m m"))

    def test_all_profiles(self):   # PB10
        for profile in ("light", "standard", "strict"):
            with self.subTest(profile=profile):
                cfg = dict(minimal_config())
                cfg["profile"] = profile
                write(os.path.join(self.R, ".strict-delivery", "config.yml"), emit(cfg))
                commit_all(self.R, "profile " + profile)
                self.refused(self.B("git commit --no-verify -m m"), "bypass.no-verify")


class CommandShapeTest(HookCase):
    def test_command_absent_and_not_str(self):   # PB1, PB2
        for tool_input in ({}, {"description": "d"}, {"command": None}, {"command": 1}, {"command": True},
                           {"command": []}, {"command": {}}, {"command": ["git", "commit"]}, {"command": 1.5}):
            with self.subTest(tool_input=tool_input):
                r = self.B("", tool_input=tool_input)
                self.refused(r, "input")

    def test_empty_and_whitespace_pass(self):   # PB3, PB4
        for command in ("", "   ", "\t", "\n\n"):
            with self.subTest(command=repr(command)):
                self.passes(self.B(command))

    def test_description_not_scanned(self):   # TX48, PB9
        self.passes(self.B("ls", tool_input={"command": "ls", "description": "git commit --no-verify; decide"}))

    def test_very_long(self):   # PB5
        self.passes(self.B("a " * 100000))
        self.passes(self.B("git commit -m " + "x" * 1000000))
        self.assertTrue(self.gates_ran())

    def test_pass_prints_nothing(self):   # PB17
        for command in ("ls", "git status", "git log"):
            self.passes(self.B(command), command)

    def test_nul_and_non_ascii(self):   # PB6, PB7
        self.refused(self.B("git commit -m \u0000"), "compound")
        self.passes(self.B("ls\u0000"))
        self.refused(self.B("git commit -m é"), "compound")

    def test_refusal_order(self):   # PB15, PB16
        r = self.B("git commit --no-verify -m m && true")
        self.assertEqual(r.returncode, 2)
        lines = r.stderr.splitlines()
        self.assertEqual(len(lines), 2)
        self.assertTrue(lines[0].startswith("FAIL hook.bash.bypass.no-verify"))
        self.assertTrue(lines[1].startswith("FAIL hook.bash.compound: git commit runs as its own command (operator &&)"))
        self.assertTrue(r.stderr.endswith("\n"))

    def test_other_tools_not_routed(self):   # PB22
        p = hookrun.payload("PreToolUse", self.R, tool_name="Read", tool_input={"file_path": "x"})
        r = hookrun.run_hook("PreToolUse", p, self.env, FW)
        self.assertNotIn("hook.bash", r.stderr)

    def test_git_missing(self):   # PB20
        # Decision (controller) PB20: hookio.context re-raises GitNotFound (3a.2) before any handler runs, so with no
        # git on PATH every Bash call, `ls` included, is refused by the 3a.2 line; the table verdict `ls: PASS` was
        # corrected (hooks stream controller 2, 2026-11-25). No divergence remains.
        env = dict(self.env, PATH=self.tmp)
        for command in ("git commit -m m", "ls"):
            r = self.B(command, env=env)
            self.assertEqual(r.returncode, 2)
            self.assertIn("FAIL hook.PreToolUse: git not found on PATH", r.stderr)

    def test_hook_writes_nothing_in_repo(self):   # PB24
        before = git(self.R, "status", "--porcelain", "--untracked-files=all")
        self.B("git commit -m m")
        self.assertEqual(git(self.R, "status", "--porcelain", "--untracked-files=all"), before)


class DecideTest(HookCase):
    FORMS = ("python3 -m gates decisions decide X --by owner", "python3 -I -m gates decisions withdraw X",
             "cd x; python3 -m gates decisions decide", "sh -c 'python3 -m gates decisions decide'",
             "python3 -c \"from gates.tools import decisions_cli; decisions_cli.main(['decide'])\"")

    def test_decide_and_withdraw_refused_from_subagents(self):   # TX38
        agent = self.agent(self.R)
        for command in self.FORMS:
            with self.subTest(command=command):
                r = self.B(command, agent=agent)
                self.refused(r, "decide")
                self.assertIn("(spec §7.1)", r.stderr)

    def test_decide_main_session_allowed(self):   # TX39
        for command in self.FORMS:
            with self.subTest(command=command):
                self.assertNotIn("hook.bash.decide", self.B(command).stderr)

    def test_ask_and_reads_allowed(self):   # TX40, TX41
        agent = self.agent(self.R)
        for command in ("python3 -m gates decisions ask X", "python3 -m gates decisions list", "grep decide notes.md",
                        "echo withdraw", "git status -m decide"):
            with self.subTest(command=command):
                self.assertNotIn("hook.bash.decide", self.B(command, agent=agent).stderr)


class TargetTest(HookCase):
    def test_subagent_commits_in_bound_worktree(self):   # TR2, TR3, CS5
        W = self.worktree("W", "-b", "wb")
        agent = self.agent(W)
        for command in ("git -C %s commit -m m" % W, "cd %s && git commit -m m" % W):
            with self.subTest(command=command):
                self.assertNotIn("hook.bash.target", self.B(command, agent=agent).stderr)
        self.assertNotIn("hook.bash.target", self.B("git commit -m m", cwd=W, agent=agent).stderr)

    def test_subagent_plain_write_in_main_checkout_refused(self):   # TR1
        W = self.worktree("W", "-b", "wb")
        r = self.B("git commit -m m", agent=self.agent(W))
        self.refused(r, "target")
        self.assertIn("%s is not a worktree this caller may write in (allowed: %s)" % (self.R, W), r.stderr)

    def test_refused_target_commit_stops_before_config_unstaged_gates(self):   # M43: the refused target's policy is not the target's
        W = self.worktree("W", "-b", "wb")
        agent = self.agent(W)
        self.dirty()   # the main checkout (the refused target) has an unstaged path
        r = self.B("git commit -m m", agent=agent)
        self.refused(r, "target", absent=("unstaged", "config", "gates"))
        write(os.path.join(self.R, ".strict-delivery", "config.yml"), "schema: [\n")   # and a config that does not load
        r = self.B("git commit -m m", agent=agent)
        self.refused(r, "target", absent=("unstaged", "config", "gates"))
        self.assertFalse(self.gates_ran())

    def test_other_worktree_and_other_repo_refused(self):   # TR4, TR21, HR7
        W = self.worktree("W", "-b", "wb")
        W2 = self.worktree("W2", "-b", "wb2")
        X = os.path.join(self.work, "X")
        os.mkdir(X)
        make_repo(X)
        agent = self.agent(W)
        for command in ("git -C %s commit -m m" % W2, "git -C %s commit -m m" % X, "git -C / commit -m m",
                        "git -C %s commit -m m" % self.tmp):
            with self.subTest(command=command):
                self.refused(self.B(command, agent=agent), "target")

    def test_unbound_subagent_refused_every_write(self):   # TR6-TR10
        W = self.worktree("W", "-b", "wb")
        for label, agent, env in (("no record", self.agent(W, record=False), None),
                                  ("plugin data unset", self.agent(W), {k: v for k, v in self.env.items()
                                                                       if k != "CLAUDE_PLUGIN_DATA"})):
            for command in ("git commit -m m", "git -C %s commit -m m" % W, "git reset --hard", "git tag x"):
                with self.subTest(label=label, command=command):
                    r = self.B(command, cwd=W, agent=agent, env=env)
                    self.refused(r, "target")
                    self.assertIn("this agent has no bound worktree (", r.stderr)
        agent = self.agent(W)
        write(agent["transcript_path"], "")
        self.refused(self.B("git commit -m m", cwd=W, agent=dict(agent, transcript_path=None)), "target")

    def test_session_commit_in_cwd_and_sibling_refused(self):   # TR11, TR12
        W = self.worktree("W", "-b", "wb")
        os.mkdir(os.path.join(self.R, "sub"))
        self.assertNotIn("hook.bash.target", self.B("git commit -m m", cwd=os.path.join(self.R, "sub")).stderr)
        self.refused(self.B("git -C %s commit -m m" % W), "target")

    def test_c_relative_joined_to_cwd(self):   # TR16
        W = self.worktree("W", "-b", "wb")
        agent = self.agent(W)
        os.mkdir(os.path.join(self.work, "d"))
        self.assertNotIn("hook.bash.target", self.B("git -C ../W commit -m m", cwd=os.path.join(self.work, "d"),
                                                    agent=agent).stderr)

    def test_hardening_symlink_target(self):   # HR1, TR17, TR18
        W = self.worktree("W", "-b", "wb")
        W2 = self.worktree("W2", "-b", "wb2")
        good, bad, dangling = (os.path.join(self.tmp, n) for n in ("good", "bad", "dangling"))
        os.symlink(W, good)
        os.symlink(W2, bad)
        os.symlink(os.path.join(self.tmp, "gone"), dangling)
        agent = self.agent(W)
        self.assertNotIn("hook.bash.target", self.B("git -C %s commit -m m" % good, agent=agent).stderr)
        self.refused(self.B("git -C %s commit -m m" % bad, agent=agent), "target")
        self.refused(self.B("git -C %s commit -m m" % dangling, agent=agent), "target")

    def test_hardening_target_kinds(self):   # HR2, TR23, TR22
        W = self.worktree("W", "-b", "wb")
        os.mkdir(os.path.join(W, "sub"))
        agent = self.agent(W)
        self.assertNotIn("hook.bash.target", self.B("git -C %s/sub commit -m m" % W, agent=agent).stderr)
        self.refused(self.B("git -C %s/.git commit -m m" % W, agent=agent), "target")   # a regular file
        self.refused(self.B("git -C %s/missing commit -m m" % W, agent=agent), "target")
        self.refused(self.B("git -C '' commit -m m", agent=agent), "target")

    def test_hardening_fifo(self):   # HR3
        W = self.worktree("W", "-b", "wb")
        fifo = os.path.join(self.tmp, "fifo")
        os.mkfifo(fifo)
        agent = self.agent(W)
        for command in ("git -C %s commit -m m" % fifo, "git -C /dev/null commit -m m"):
            start = cpu_seconds()
            self.refused(self.B(command, agent=agent, timeout=30), "target")   # C4-2: a blocked hook fails the test
            self.assertLess(cpu_seconds() - start, 5, command)   # HR3: returns within 5 s (CPU time, R3-6: not load-sensitive)
        os.rename(os.path.join(self.R, ".strict-delivery", "config.yml"), os.path.join(self.tmp, "config.moved"))
        os.mkfifo(os.path.join(self.R, ".strict-delivery", "config.yml"))
        start = cpu_seconds()
        r = self.B("git commit -m m", timeout=30)
        self.assertLess(cpu_seconds() - start, 5)
        self.refused(r, "config", absent=("unstaged", "gates"))   # HR3: the config.load verdict (cfg_error) refuses the commit
        self.assertIn("FAIL hook.bash.config: .strict-delivery/config.yml: cannot read file (not a regular file); ",
                      r.stderr)
        self.assertFalse(self.gates_ran())

    def test_hardening_parent_symlink(self):   # HR4
        W = self.worktree("W", "-b", "wb")
        link = os.path.join(self.tmp, "parentlink")
        os.symlink(self.work, link)
        agent = self.agent(W)
        self.assertNotIn("hook.bash.target", self.B("git -C %s/W commit -m m" % link, agent=agent).stderr)

    def test_hardening_swap_after_check_is_stated_limit(self):   # HR4
        W = self.worktree("W", "-b", "wb")
        link = os.path.join(self.tmp, "swap")
        os.symlink(W, link)
        agent = self.agent(W)
        first = self.B("git -C %s commit -m m" % link, agent=agent)
        os.symlink(self.R, link + ".new")
        os.replace(link + ".new", link)
        second = self.B("git -C %s commit -m m" % link, agent=agent)
        self.assertNotIn("hook.bash.target", first.stderr)   # the verdict follows the state at check time
        self.refused(second, "target")

    def test_hardening_nested_worktree(self):   # HR5
        nested = os.path.join(self.R, "nested")
        git(self.R, "worktree", "add", "-q", "-b", "nb", nested)
        agent = self.agent(nested)
        self.assertNotIn("hook.bash.target", self.B("git -C %s commit -m m" % nested, cwd=nested, agent=agent).stderr)
        self.assertNotIn("hook.bash.target", self.B("git -C %s commit -m m" % self.R, cwd=self.R,
                                                    agent=self.agent(self.R)).stderr)

    def test_non_write_no_target_check(self):   # TR24
        W = self.worktree("W", "-b", "wb")
        agent = self.agent(W)
        for command in ("git -C %s status" % self.R, "git log", "git branch", "git branch -a", "git diff"):
            with self.subTest(command=command):
                self.assertNotIn("hook.bash.target", self.B(command, agent=agent).stderr)

    def test_each_write_gets_target_check(self):   # GW1
        W = self.worktree("W", "-b", "wb")
        agent = self.agent(W)
        for sub in ("push", "merge x", "pull", "rebase x", "cherry-pick x", "revert x", "am x", "reset --hard", "update-ref x y",
                    "tag x", "stash", "worktree list", "branch -D x", "checkout -b x", "switch -c x"):
            with self.subTest(sub=sub):
                self.refused(self.B("git %s" % sub, agent=agent), "target")

    def test_two_c_and_c_with_cd_refused(self):   # TR19, TR20
        W = self.worktree("W", "-b", "wb")
        agent = self.agent(W)
        self.refused(self.B("git -C %s -C %s commit -m m" % (W, W), agent=agent), "target", "global-option.-C")
        self.refused(self.B("cd %s && git -C %s commit -m m" % (W, W), agent=agent), "target")

    def test_unstaged_check_reads_named_worktree(self):   # CU14
        W = self.worktree("W", "-b", "wb")
        agent = self.agent(W)
        self.dirty(W)
        self.refused(self.B("git -C %s commit -m m" % W, agent=agent), "unstaged")
        git(W, "checkout", "--", "a.txt")
        self.dirty(self.R)
        self.assertNotIn("hook.bash.unstaged", self.B("git -C %s commit -m m" % W, agent=agent).stderr)

    def test_global_options_refused(self):   # CG1, CG2, CG5
        for command, expected in (("git --no-pager commit -m m", False), ("git -P commit -m m", False),
                                  ("git --git-dir=x commit -m m", True), ("git --work-tree=x commit -m m", True),
                                  ("git -c a=b commit -m m", True), ("git --bare commit -m m", True)):
            with self.subTest(command=command):
                self.assertEqual("hook.bash.global-option" in self.B(command).stderr, expected)


class GatesAndWritesTest(HookCase):
    def test_gates_only_pre_commit_status(self):   # CR6
        self.assertEqual(githooks.install(self.R, FW), [])
        write(os.path.join(self.R, ".git", "hooks", "pre-push"), "foreign\n")   # only pre-push is not current
        self.passes(self.B("git commit -m m"))
        self.assertFalse(self.gates_ran())

    def test_gates_hooks_foreign_and_stale(self):   # CR4, CR5
        self.assertEqual(githooks.install(self.R, FW), [])
        write(os.path.join(self.R, ".git", "hooks", "pre-commit"), "foreign\n")
        self.passes(self.B("git commit -m m"))
        self.assertTrue(self.gates_ran())

    def test_non_plain_write_names_no_other_worktree(self):   # TR26, revision 2 (RULE-A, Q-HK5-1 (a)): refused outright
        W = self.worktree("W", "-b", "wb")
        r = self.B("ls && git -C %s reset --hard" % W)
        self.assertEqual((r.returncode, r.stdout, r.stderr), (2, "", WLINE % "operator &&"))
        self.passes(self.B("ls && git status"))
        r = self.B("ls; git tag x")   # no target step remains: the compound write line alone
        self.assertEqual((r.returncode, r.stdout, r.stderr), (2, "", WLINE % "operator ;"))

    def test_other_write_refusals_of_global_options_and_env(self):   # Q3
        for command in ("GIT_DIR=x git reset --hard", "git --git-dir=x reset --hard", "git -c a=b tag t"):
            with self.subTest(command=command):
                self.assertRegex(self.B(command).stderr, r"FAIL hook\.bash\.(target|global-option)")

    def test_handler_wired(self):   # PB21
        r = self.B("true")
        self.passes(r)


STATUS_HEADER = ("| stream | block | branch | worktree | next task | estimate | used | status | blockers | pending decisions "
                 "| delivers |\n|---|---|---|---|---|---|---|---|---|---|---|\n")
PROG = "20261101-prog"
PROGRAMS = ".strict-delivery/state/programs"
UNSTAGED_TAIL = "tracked file has unstaged changes; stage it or stash it, so the gates read the tree being committed"


def status_row(stream, wt):
    return "| %s | 3 | %s/%s/main | %s | t1 | 1 | 0 | running | - | - | - |\n" % (stream, PROG, stream, wt)


class ProgramTest(HookCase):
    """``LIVE`` of the table: ``R`` plus a live program (the branch ``<p>/integration`` holds ``streams.yml`` and the
    status page naming ``SW``; ``IW`` is the worktree on that branch; ``UW`` is a worktree the page does not name)."""

    def make_program(self, rows=None):
        self.IW, self.SW, self.UW = (os.path.join(self.work, n) for n in ("IW", "SW", "UW"))
        git(self.R, "worktree", "add", "-q", "-b", PROG + "/integration", self.IW, "main")
        write(os.path.join(self.IW, PROGRAMS, PROG, "streams.yml"), "schema: streams/1\n")
        self.status(STATUS_HEADER + (rows if rows is not None else status_row("s1", self.SW)))
        git(self.R, "worktree", "add", "-q", "-b", PROG + "/s1/main", self.SW, "main")
        git(self.R, "worktree", "add", "-q", "-b", "other", self.UW, "main")

    def status(self, text):
        write(os.path.join(self.IW, PROGRAMS, PROG, "status.md"), "# status\n\n" + text)
        commit_all(self.IW, "status")

    def test_program_session_writes_in_program_worktrees_only(self):   # TR13, TR14, PB23
        self.make_program()
        self.passes(self.B("git -C %s merge main" % self.SW))
        self.passes(self.B("git -C %s merge main" % self.IW))
        self.passes(self.B("git merge main"))
        self.dirty(self.IW)
        r = self.B("git -C %s commit -m m" % self.IW)
        self.refused(r, "unstaged", absent=("target",))
        r = self.B("git -C %s merge main" % self.UW)
        self.refused(r, "target")
        self.assertIn("FAIL hook.bash.target: %s is not a worktree this caller may write in (allowed: %s, %s, %s)"
                      % (self.UW, self.IW, self.R, self.SW), r.stderr)
        self.refused(self.B("git -C %s commit -m m" % self.UW), "target")
        W = self.worktree("W", "-b", "wb")
        self.refused(self.B("git -C %s merge main" % self.SW, agent=self.agent(W)), "target")   # a subagent gets its own only

    def test_program_session_bad_status_cell(self):   # TR15
        missing = os.path.join(self.work, "never-made")
        for label, cell, text in (("missing path", missing, "does not exist"),
                                  ("relative path", "rel/path", "is not an absolute path")):
            with self.subTest(label):
                self.make_program(rows=status_row("s1", cell))
                r = self.B("git -C %s merge main" % self.SW)
                self.refused(r, "target")
                self.assertIn("FAIL hook.bash.target: program %s: status worktree %s %s" % (PROG, cell, text), r.stderr)
                self.passes(self.B("git -C %s merge main" % self.IW))   # the integration worktree stays allowed
                for path in (self.IW, self.SW, self.UW):
                    git(self.R, "worktree", "remove", "--force", path)
                git(self.R, "branch", "-D", PROG + "/integration", PROG + "/s1/main", "other")
        with self.subTest("no status page at the tip"):
            self.make_program()
            git(self.IW, "rm", "-q", os.path.join(PROGRAMS, PROG, "status.md"))
            commit_all(self.IW, "drop status")
            r = self.B("git -C %s merge main" % self.SW)
            self.refused(r, "target")
            self.assertIn("is not a file at the tip of %s/integration" % PROG, r.stderr)

    def test_live_programs_raising(self):   # TR15 (live_programs raising: git for-each-ref fails)
        self.make_program()
        env = self.failing_git_env('*for-each-ref*) echo "fatal: injected" >&2; exit 128;;')
        r = self.B("git -C %s merge main" % self.SW, env=env)
        self.refused(r, "target")
        self.assertIn("FAIL hook.bash.target: live programs cannot be read (git for-each-ref failed (exit 128))"
                      "; run it with the ! prefix if you must, or ask the owner\n", r.stderr)
        self.assertIn("%s is not a worktree this caller may write in (allowed: %s)" % (self.SW, self.R), r.stderr)

    def test_old_git_fails_closed_bash(self):   # V5 (the session form: worktree_list needs git 2.36)
        self.make_program()
        fake = os.path.join(self.tmp, "fakegit")
        os.mkdir(fake)
        real = subprocess.run(["which", "git"], env=self.env, stdout=subprocess.PIPE, check=True).stdout.decode().strip()
        write(os.path.join(fake, "git"), '#!/bin/sh\ncase "$*" in *"worktree list"*) echo "error: unknown option" >&2; exit 129;; '
                                         'esac\nexec "%s" "$@"\n' % real)
        os.chmod(os.path.join(fake, "git"), 0o755)
        env = dict(self.env, PATH=fake + os.pathsep + self.env["PATH"])
        r = self.B("git -C %s merge main" % self.SW, env=env)
        self.refused(r, "target")
        self.assertIn("worktrees cannot be listed", r.stderr)
        self.passes(self.B("git merge main", env=env, cwd=self.R))   # cwd's own top level stays allowed

    def test_old_git_subagent_gets_the_ref_line_and_keeps_the_target_check_bash(self):   # V5 (R1-11 option (a), F-20261125-dq8c), RF6
        # `worktrees._subagent` reads the dispatch record only and never lists worktrees, so a git that cannot run
        # `worktree list` (exit 129, as test_old_git_fails_closed_bash builds it) leaves the subagent's TARGET check as it was;
        # the ref list (task 3b.3 part 1b) reads `worktree list` and refuses a bound agent's write with the ref line (exit 2).
        W = self.worktree("W", "-b", "wb")
        fake = os.path.join(self.tmp, "fakegit-sub")
        os.mkdir(fake)
        real = subprocess.run(["which", "git"], env=self.env, stdout=subprocess.PIPE, check=True).stdout.decode().strip()
        write(os.path.join(fake, "git"), '#!/bin/sh\ncase "$*" in *"worktree list"*) echo "error: unknown option" >&2; exit 129;; '
                                         'esac\nexec "%s" "$@"\n' % real)
        os.chmod(os.path.join(fake, "git"), 0o755)
        env = dict(self.env, PATH=fake + os.pathsep + self.env["PATH"])
        agent = self.agent(W)
        self.assertEqual(subprocess.run([os.path.join(fake, "git"), "worktree", "list"], cwd=W, env=env,
                                        stdout=subprocess.PIPE, stderr=subprocess.PIPE).returncode, 129)
        # Task 3b.3 part 1b: the ref list reads `worktree list` (bound_branch, RF6): a git that cannot run it refuses a write of a
        # bound agent with the ref line alone (fail closed); the target check, which reads the record only, adds no line
        ref = "FAIL hook.bash.ref: this agent works only on wb; " + WAY + "\n"
        r = self.B("git -C %s reset --hard" % W, cwd=W, agent=agent, env=env)
        self.assertEqual((r.returncode, r.stdout, r.stderr), (2, "", ref))
        r = self.B("git reset --hard", cwd=W, agent=agent, env=env)
        self.assertEqual((r.returncode, r.stdout, r.stderr), (2, "", ref))
        r = self.B("git -C %s reset --hard" % self.R, cwd=W, agent=agent, env=env)
        self.assertEqual((r.returncode, r.stdout), (2, ""))
        self.assertEqual(r.stderr, "FAIL hook.bash.target: %s is not a worktree this caller may write in (allowed: %s); "
                                   "run it with the ! prefix if you must, or ask the owner\n" % (self.R, W))


class SubagentBindingTest(HookCase):
    def test_subagent_bound_to_main_checkout(self):   # TR5
        agent = self.agent(self.R)
        self.dirty()
        for command in ("git commit -m m", "git -C %s commit -m m" % self.R):
            with self.subTest(command=command):
                self.refused(self.B(command, agent=agent), "unstaged", absent=("target",))

    def test_unbound_subagent_record_forms(self):   # TR7, TR8, TR9
        W = self.worktree("W", "-b", "wb")
        gone = self.worktree("gone", "-b", "gb")
        agents = (("empty worktree", self.agent(""), None),
                  ("gone worktree", self.agent(gone), None))
        git(self.R, "worktree", "remove", "--force", gone)
        notdir = os.path.join(self.tmp, "plugin-file")
        write(notdir, "x")
        agents += (("plugin data a regular file", self.agent(W), dict(self.env, CLAUDE_PLUGIN_DATA=notdir)),)
        for label, agent, env in agents:
            with self.subTest(label):
                r = self.B("git -C %s commit -m m" % W, agent=agent, env=env)
                self.refused(r, "target")
                self.assertIn("this agent has no bound worktree (", r.stderr)

    def test_relative_worktree_record_refused_by_store(self):   # TR9 (relative form: the store refuses it first)
        W = self.worktree("W", "-b", "wb")
        agent = self.agent(W)
        path = os.path.join(self.plugin, "sessions", "sess-1.yml")
        with open(path, encoding="utf-8") as fh:
            text = fh.read()
        self.assertIn(W, text)
        write(path, text.replace(W, "rel/wt"))
        r = self.B("git -C %s commit -m m" % W, agent=agent)
        self.refused(r, "target")
        self.assertIn("this agent has no bound worktree (the session store is unavailable)", r.stderr)
        self.assertIn('is unreadable (dispatches[0].worktree: must be an absolute path or ""); start a new session',
                      r.stderr)

    def test_session_commit_without_plugin_data(self):   # PO5
        self.dirty()
        env = {k: v for k, v in self.env.items() if k != "CLAUDE_PLUGIN_DATA"}
        self.refused(self.B("git commit -m m", env=env), "unstaged", absent=("target",))

    def test_agent_vs_session(self):   # PB23
        W = self.worktree("W", "-b", "wb")
        agent = self.agent(W)
        decide = "python3 -m gates decisions decide X --by owner"
        self.assertNotIn("hook.bash.decide", self.B(decide).stderr)
        self.refused(self.B(decide, agent=agent), "decide")
        self.dirty()
        self.refused(self.B("git commit -m m"), "unstaged", absent=("target",))
        self.refused(self.B("git commit -m m", agent=agent), "target")

    def test_decide_agent_kinds(self):   # TX46
        decide = "python3 -m gates decisions decide X"
        self.refused(self.B(decide, agent=self.agent(self.R)), "decide")
        for bad in ("", "a b", None, "../x"):
            with self.subTest(agent_id=bad):
                r = self.B(decide, agent={"agent_id": bad, "agent_type": "implementer"})
                self.assertEqual(r.returncode, 2)
                self.assertNotIn("hook.bash.decide", r.stderr)
                self.assertRegex(r.stderr, r"FAIL hook\.")

    def test_decide_needs_decision_word(self):   # TX41
        agent = self.agent(self.R)
        for command in ("grep decide notes.md", "echo withdraw", 'git commit -m "decide"'):
            with self.subTest(command=command):
                self.assertNotIn("hook.bash.decide", self.B(command, agent=agent).stderr)

    def test_read_only_members_still_writes(self):   # GW2
        W = self.worktree("W", "-b", "wb")
        agent = self.agent(W)
        for sub in ("tag -l", "stash list", "worktree list", "reset --help"):
            with self.subTest(sub=sub):
                self.refused(self.B("git %s" % sub, agent=agent), "target")
                self.assertNotIn("hook.bash.target", self.B("git %s" % sub, cwd=W, agent=agent).stderr)

    def test_c_value_shapes(self):   # TR27
        spaced, accent = (self.worktree(n, "-b", "b%d" % i) for i, n in enumerate(("W with space", "Wé")))
        dashed = os.path.join(self.R, "-x")
        git(self.R, "worktree", "add", "-q", "-b", "dash", dashed)
        for target, quoted in ((spaced, "'%s'" % spaced), (accent, "'%s'" % accent)):
            with self.subTest(target=target):
                self.dirty(target)
                self.refused(self.B("git -C %s commit -m m" % quoted, agent=self.agent(target)), "unstaged",
                             absent=("target",))
        self.dirty(dashed)
        self.refused(self.B("git -C -x commit -m m", agent=self.agent(dashed)), "unstaged", absent=("target",))
        self.refused(self.B('git -C "a\nb" commit -m m', agent=self.agent(spaced)), "target")

    def test_c_as_last_word(self):   # TR27 (-C with no value; the observed verdicts, REF(global-option.-C) for a commit text)
        self.refused(self.B("git commit -m m && git -C"), "compound")
        self.passes(self.B("git add x && git -C"))   # stated limit: no commit word, so no commit check applies
        self.passes(self.B("git -C"))   # no commit word, not a write: no check applies
        r = self.B("git commit -C")   # -C as the last word of a commit text is git's own commit option (reuse message)
        self.assertNotIn("hook.bash.target", r.stderr)


class CommitShapeTest(HookCase):
    def test_commit_redirect_refused(self):   # CS4
        for command in ("git commit -F - <<'EOF'", "git commit -m m 2>&1", "git commit -m m > out", "git commit -m m < in"):
            with self.subTest(command=command):
                r = self.B(command)
                self.refused(r, "compound")
                self.assertIn("(redirection)", r.stderr)
        self.assertFalse(self.gates_ran())

    def test_cd_forms_not_plain(self):   # TR25, CS6
        W = self.worktree("W", "-b", "wb")
        agent = self.agent(W)
        for command in ("cd %s; git commit -m m" % W, "cd %s || git commit -m m" % W, "cd && git commit -m m",
                        "cd - && git commit -m m", "cd %s && cd y && git commit -m m" % W, "cd $W && git commit -m m",
                        "cd %s && git add x && git commit -m m" % W, "cd %s && git commit -m m && git push" % W):
            with self.subTest(command=command):
                self.refused(self.B(command, agent=agent), "compound")

    def test_compound_reasons(self):   # CS7
        for command, reason in (("git commit -m $MSG", "expansion"), ('git commit -m "$MSG"', "expansion"),
                                ("git commit -m *", "expansion"), ("git commit -m {a,b}", "character"),
                                ("git commit -m é", "character"), ("git commit -m \x00", "nul character"),
                                ('git commit -m "x', "unbalanced quote"), ("git commit -m m # c", "comment")):
            with self.subTest(command=command):
                r = self.B(command)
                self.refused(r, "compound")
                self.assertIn("FAIL hook.bash.compound: git commit runs as its own command (%s);" % reason, r.stderr)

    def test_commit_plain_whitespace(self):   # CS9
        self.dirty()
        for command in ("git commit -m m\n", "git\tcommit -m m", "git commit \\\n-m m"):
            with self.subTest(command=command):
                self.refused(self.B(command), "unstaged", absent=("compound",))

    def test_wrappers(self):   # CP1
        self.dirty()
        for command in ("/usr/bin/git commit -m m", "./git commit -m m", "/opt/x/git commit -m m"):
            with self.subTest(command=command):
                self.refused(self.B(command), "unstaged", absent=("not-git", "compound"))

    def test_allowed_assignments(self):   # CP11, CE4
        self.dirty()
        for command in ("LANG=C git commit -m m", "TZ=UTC git commit -m m", "LC_ALL=C git commit -m m",
                        "LANG=C env git commit -m m"):
            with self.subTest(command=command):
                self.refused(self.B(command), "unstaged", absent=("not-git", "compound", "index", "target"))

    def test_quoted_program_refused(self):   # CP12
        for command in ("'git' commit -m m", '"git" commit -m m', "g\\it commit -m m"):
            with self.subTest(command=command):
                self.refused(self.B(command), "compound")

    def test_commit_other_assignment_refused(self):   # CE5, CE6
        for command in ("FOO=1 git commit -m m", "git_index_file=x git commit -m m", "Git_Dir=x git commit -m m"):
            with self.subTest(command=command):
                self.refused(self.B(command), "compound")

    def test_which_step_wins(self):   # CR19
        self.dirty()
        r = self.B('GIT_INDEX_FILE=x git commit -m "--no-verify"')
        self.assertEqual(r.returncode, 2)
        self.assertEqual([ln.split(":")[0] for ln in r.stderr.splitlines()],
                         ["FAIL hook.bash.bypass.no-verify", "FAIL hook.bash.index"])
        self.assertFalse(self.gates_ran())

    def test_command_non_ascii(self):   # PB7
        self.dirty()
        self.refused(self.B('git commit -m "é"'), "unstaged", absent=("compound",))
        self.refused(self.B('git commit -m "\U0001fae0"'), "unstaged", absent=("compound",))
        for command in ("git commit -m é", "git commit -m é", "git commit -m \U0001fae0"):
            with self.subTest(command=command):
                r = self.B(command)
                self.refused(r, "compound")
                self.assertIn("(character)", r.stderr)
                self.assertNotIn("\U0001fae0", r.stderr)

    def test_command_control_chars(self):   # PB8
        self.refused(self.B("git commit\r-m m"), "compound")
        self.refused(self.B("git\fcommit"), "compound")

    def test_deny_render(self):   # PB16
        r = self.B("git commit --no-verify -m m && true")
        self.assertEqual((r.returncode, r.stdout), (2, ""))
        self.assertEqual(r.stderr, "\n".join(r.stderr.splitlines()) + "\n")
        self.assertEqual(len(r.stderr.splitlines()), 2)

    def test_subdirectory_cwd(self):   # PB27
        os.mkdir(os.path.join(self.R, "sub"))
        self.dirty()
        r = self.B("git commit -m m", cwd=os.path.join(self.R, "sub"))
        self.refused(r, "unstaged")
        self.assertIn("FAIL hook.bash.unstaged: a.txt: " + UNSTAGED_TAIL, r.stderr)

    def test_handler_module_wired(self):   # PB21
        from gates import hook
        self.assertEqual(hook.HANDLERS[("PreToolUse", "bash")], "gates.hooks.pre_bash")
        from gates.hooks import pre_bash
        self.assertTrue(callable(pre_bash.handle))
        r = self.B("true")
        self.passes(r)
        self.assertNotIn("hook.PreToolUse", r.stderr)

    def test_git_error_refuses_commit(self):   # PB19
        with open(os.path.join(self.R, ".git", "config"), "ab") as fh:
            fh.write(b"[alias]\n\tbad = \xff\n")
        r = self.B("git commit -m m")
        self.refused(r, "git")
        self.assertFalse(self.gates_ran())
        self.passes(self.B("ls"))
        self.refused(self.B("git status"), "git")   # D3-1 narrows CD2's "other commands pass" to commands with no git token

    def test_raising_handler_stand_in(self):   # V3
        import builtins
        import io
        from unittest import mock
        from gates import hook

        class Stand(BaseException):
            pass
        raisers = [Stand("stand-in")]
        group = getattr(builtins, "BaseExceptionGroup", None)
        if group is not None:
            raisers.append(group("g", [KeyboardInterrupt()]))
        data = json.dumps(hookrun.payload("PreToolUse", self.R, tool_input={"command": "git commit -m m", "description": "d"}))
        for exc in raisers:
            with self.subTest(exc=type(exc).__name__):
                out, err = io.StringIO(), io.StringIO()
                stdin = mock.Mock()
                stdin.buffer = io.BytesIO(data.encode("utf-8"))
                with mock.patch.object(githooks, "pre_commit_result", side_effect=exc), \
                        mock.patch.dict(os.environ, {"CLAUDE_PLUGIN_DATA": self.plugin}), \
                        mock.patch("sys.stdin", stdin), mock.patch("sys.stdout", out), mock.patch("sys.stderr", err):
                    code = hook.main(["PreToolUse"])
                self.assertEqual((code, out.getvalue()), (2, ""))
                self.assertRegex(err.getvalue(), r"^FAIL hook\.PreToolUse: ")

    def test_digit_limit_hook_json(self):   # V1a, V1b
        for digits, ok in ((4300, True), (4301, False)):
            with self.subTest(digits=digits):
                body = json.dumps(hookrun.payload("PreToolUse", self.R, tool_input={"command": "ls", "description": "d",
                                                                                     "n": 0}))
                data = body.replace('"n": 0', '"n": ' + "1" * digits).encode("utf-8")
                r = hookrun.run_hook("PreToolUse", data, self.env, FW)
                if ok:
                    self.passes(r)
                else:
                    self.assertEqual(r.returncode, 2)
                    self.assertIn("4300 digits", r.stderr)
        text = json.dumps(hookrun.payload("PreToolUse", self.R, tool_input={"command": "ls", "description": "9" * 4301}))
        self.passes(hookrun.run_hook("PreToolUse", text.encode("utf-8"), self.env, FW))

    def test_transcript_digits_binding(self):   # V1f
        W = self.worktree("W", "-b", "wb")
        for digits, bound in ((4300, True), (4301, False)):
            with self.subTest(digits=digits):
                agent = self.agent(W)
                sub = os.path.join(os.path.dirname(agent["transcript_path"]), "sess-1", "subagents", "agent-a1.jsonl")
                with open(sub, encoding="utf-8") as fh:
                    first = fh.read()
                write(sub, json.dumps({"type": "x", "n": 0}).replace(": 0", ": " + "1" * digits) + "\n" + first)
                r = self.B("git -C %s commit -m m" % W, agent=agent)
                if bound:
                    self.assertNotIn("hook.bash.target", r.stderr)
                else:
                    self.refused(r, "target")
                    self.assertIn("this agent has no bound worktree (", r.stderr)

    def test_unicode_paths_identical_bytes(self):   # V2a
        name = "\U0001fae0.txt"
        write(os.path.join(self.R, name), "1\n")
        commit_all(self.R, "unicode")
        write(os.path.join(self.R, name), "2\n")
        r = self.B("git commit -m m")
        self.refused(r, "unstaged")
        self.assertIn("FAIL hook.bash.unstaged: \\U0001fae0.txt: " + UNSTAGED_TAIL, r.stderr)
        self.assertNotIn("\U0001fae0", r.stderr)
        W = self.worktree("W\U0001fae0", "-b", "wb")
        r = self.B("git commit -m m", agent=self.agent(W))   # cwd R is not the bound worktree
        self.refused(r, "target")
        self.assertNotIn("\U0001fae0", r.stderr)
        self.assertIn("W\\U0001fae0", r.stderr)


class ConfigTest(HookCase):
    def put_config(self, text):
        write(os.path.join(self.R, ".strict-delivery", "config.yml"), text)

    def test_config_error_kinds(self):   # CC4, V1e
        good = dict(minimal_config())
        digits = "schema: config/2\nframework_version: 0.0.0\nprofile: strict\nbogus: "
        for label, text in (("schema", emit(dict(good, schema="config/1"))), ("unknown key", emit(dict(good, bogus=1))),
                            ("missing key", emit({"schema": "config/2", "profile": "strict"})),
                            ("profile", emit(dict(good, profile="weird"))), ("empty", ""),
                            ("4300 digits", digits + "1" * 4300 + "\n"), ("4301 digits", digits + "1" * 4301 + "\n")):
            with self.subTest(label):
                self.put_config(text)
                r = self.B("git commit -m m")
                self.refused(r, "config")
                self.assertIn("no commit runs until the config loads", r.stderr)
                if "digits" in label:
                    self.assertIn("integer too large", r.stderr)
                self.assertEqual(len(r.stderr.splitlines()), 1)
                self.passes(self.B("ls"))
        self.assertFalse(self.gates_ran())
        path = os.path.join(self.R, ".strict-delivery", "config.yml")
        moved = os.path.join(self.tmp, "config-moved.yml")
        os.rename(path, moved)
        os.mkdir(path)   # a directory at the path
        r = self.B("git commit -m m")
        self.refused(r, "config")
        self.assertIn("no commit runs until the config loads", r.stderr)
        self.assertEqual(len(r.stderr.splitlines()), 1)
        os.rename(path, os.path.join(self.tmp, "config-dir"))
        os.symlink("config.yml", path)   # a symlink loop
        r = self.B("git commit -m m")
        self.refused(r, "config")
        self.assertIn("no commit runs until the config loads", r.stderr)
        self.assertEqual(len(r.stderr.splitlines()), 1)
        self.assertFalse(self.gates_ran())

    def test_config_error_before_unstaged(self):   # CC8
        self.put_config("schema: [\n")
        r = self.B("git commit -m m")
        self.refused(r, "config", absent=("unstaged",))   # the config file itself is an unstaged change
        self.assertFalse(self.gates_ran())

    def test_target_config_used(self):   # CC6, CC7
        W = self.worktree("W", "-b", "wb")
        agent = self.agent(W)
        self.dirty(W)
        self.put_config("schema: [\n")   # cwd's root broken, the target fine
        r = self.B("git -C %s commit -m m" % W, agent=agent)
        self.refused(r, "unstaged", absent=("config",))
        git(self.R, "checkout", "--", ".strict-delivery/config.yml")
        write(os.path.join(W, ".strict-delivery", "config.yml"), "schema: [\n")   # cwd fine, the target broken
        r = self.B("git -C %s commit -m m" % W, agent=agent)
        self.refused(r, "config", absent=("unstaged",))
        self.assertIn("no commit runs until the config loads", r.stderr)

    def test_gates_commands_test_strict_only(self):   # CR9
        for profile in ("standard", "light"):
            with self.subTest(profile=profile):
                cfg = dict(minimal_config())
                cfg["profile"] = profile
                cfg["commands"] = {"test": "echo ran >> %s" % self.marker}
                write(os.path.join(self.R, ".strict-delivery", "config.yml"), emit(cfg))
                commit_all(self.R, "profile " + profile)
                self.passes(self.B("git commit -m m"))
                self.assertFalse(self.gates_ran())


class TreeStateTest(HookCase):
    def only_unstaged(self, r, *paths):
        self.refused(r, "unstaged")
        head = "FAIL hook.bash.unstaged: "
        listed = [ln[len(head):].split(": tracked file")[0] for ln in r.stderr.splitlines() if ln.startswith(head)]
        self.assertEqual(sorted(listed), sorted(paths))
        self.assertFalse(self.gates_ran())

    def two_files(self):
        write(os.path.join(self.R, "b.txt"), "1\n")
        write(os.path.join(self.R, "c.txt"), "1\n")
        commit_all(self.R, "bc")
        write(os.path.join(self.R, "b.txt"), "2\n")   # the sentinel: the one path that must be listed

    def test_staged_deletion_not_listed(self):   # CU4
        self.two_files()
        git(self.R, "rm", "-q", "c.txt")
        self.only_unstaged(self.B("git commit -m m"), "b.txt")

    def test_staged_rename_not_listed(self):   # CU5
        self.two_files()
        git(self.R, "mv", "c.txt", "d.txt")
        self.only_unstaged(self.B("git commit -m m"), "b.txt")

    def test_unstaged_rename(self):   # CU6
        os.rename(os.path.join(self.R, "a.txt"), os.path.join(self.R, "z.txt"))
        self.only_unstaged(self.B("git commit -m m"), "a.txt")

    def test_intent_to_add_listed(self):   # CU8
        write(os.path.join(self.R, "new.txt"), "x\n")
        git(self.R, "add", "-N", "new.txt")
        self.only_unstaged(self.B("git commit -m m"), "new.txt")

    def test_touch_not_listed(self):   # CU13
        self.two_files()
        os.utime(os.path.join(self.R, "c.txt"), (1, 1))
        self.only_unstaged(self.B("git commit -m m"), "b.txt")

    def test_unstaged_many_paths(self):   # CU11
        names = ["f%04d.txt" % n for n in range(1000)]
        for n in names:
            write(os.path.join(self.R, n), "1\n")
        commit_all(self.R, "many")
        for n in names:
            write(os.path.join(self.R, n), "2\n")
        r = self.B("git commit -m m")
        self.only_unstaged(r, *names)

    def test_submodule_changed_listed(self):   # CU9
        S = os.path.join(self.work, "S")
        os.mkdir(S)
        make_repo(S)
        git(self.R, "-c", "protocol.file.allow=always", "submodule", "add", "-q", S, "sub")
        commit_all(self.R, "submodule")
        write(os.path.join(self.R, "sub", "new.txt"), "x\n")   # only an untracked file inside the submodule
        self.only_unstaged(self.B("git commit -m m"), "sub")
        commit_all(os.path.join(self.R, "sub"), "inner")   # a new commit checked out in the submodule
        self.only_unstaged(self.B("git commit -m m"), "sub")

    def test_unmerged_listed(self):   # CU17
        git(self.R, "checkout", "-q", "-b", "other")
        write(os.path.join(self.R, "a.txt"), "other\n")
        commit_all(self.R, "other")
        git(self.R, "checkout", "-q", "feat")
        write(os.path.join(self.R, "a.txt"), "feat\n")
        commit_all(self.R, "feat")
        git(self.R, "merge", "other", check=False)
        r = self.B("git commit -m m")
        self.refused(r, "unstaged")
        self.assertIn("FAIL hook.bash.unstaged: a.txt: " + UNSTAGED_TAIL, r.stderr)   # git lists an unmerged path twice
        self.assertFalse(self.gates_ran())

    def test_unstaged_paths_raises(self):   # CU16 (git diff fails: a refusal on one gates line, not an exception)
        self.dirty()
        env = self.failing_git_env('*--ignore-submodules=none*) echo "fatal: injected" >&2; exit 128;;')
        r = self.B("git commit -m m", env=env)
        self.refused(r, "gates", absent=("unstaged",))
        self.assertEqual(r.stderr, "FAIL hook.bash.gates: git diff --name-only failed (exit 128)"
                                   "; the human can run the command with the ! prefix\n")
        self.assertFalse(self.gates_ran())

    def test_unborn_head(self):   # CU19
        U = os.path.join(self.work, "U")
        os.mkdir(U)
        git(U, "init", "-q", "-b", "main")
        cfg = dict(minimal_config())
        cfg["commands"] = {"test": "echo ran >> %s" % self.marker}
        write(os.path.join(U, ".strict-delivery", "config.yml"), emit(cfg))
        git(U, "add", ".strict-delivery/config.yml")
        r = self.B("git commit -m m", cwd=U)
        self.assertNotIn("hook.bash.unstaged", r.stderr)
        self.assertNotIn("FAIL hook.PreToolUse", r.stderr)
        # CU19 "unstaged_paths works on an unborn branch ... no raise": no `git diff` failure line and no unstaged line;
        # the gates then run on the unborn tree and their own lines (block 2: merge-base needs a commit) refuse, exit 2.
        # Main's #44 (14b518a) added the evidence gate to BASE_GATES (a fourth merge-base line) and made
        # .strict-delivery/context.yml an expected path (U holds only config.yml): five lines, exactly these.
        self.refused(r, "gates", absent=("unstaged", "git"))
        self.assertNotIn("git diff", r.stderr)
        # Task 3b.3 (BC16, the stated consequence): the unborn branch is the base `main`, so the base list adds its own line.
        self.assertEqual([ln.split(":")[0] for ln in r.stderr.splitlines()],
                         ["FAIL hook.bash.gates"] * 5 + ["FAIL hook.bash.base.checked-out"])
        self.assertEqual(r.stderr.splitlines(), [
            "FAIL hook.bash.gates: schema.context..strict-delivery/context.yml: missing",
            "FAIL hook.bash.gates: register.input: git merge-base failed (exit 128)",
            "FAIL hook.bash.gates: decisions.input: git merge-base failed (exit 128)",
            "FAIL hook.bash.gates: claims.input: git merge-base failed (exit 128)",
            "FAIL hook.bash.gates: evidence.input: git merge-base failed (exit 128)",
            "FAIL hook.bash.base.checked-out: main is checked out; work on a branch and open a pull request",
        ])


class GatesTest(HookCase):
    def test_gates_hooks_stale(self):   # CR5
        self.assertEqual(githooks.install(self.R, FW), [])
        path = os.path.join(self.R, ".git", "hooks", "pre-commit")
        with open(path, "a", encoding="utf-8") as fh:
            fh.write("# edited\n")
        self.passes(self.B("git commit -m m"))
        self.assertTrue(self.gates_ran())

    def test_gates_run_all_failure_kept(self):   # CR7
        write(os.path.join(self.R, ".strict-delivery/state/decisions/DEC-20261031-k3f9.yml"), "schema: decision/999\n")
        git(self.R, "add", "-A")
        r = self.B("git commit -m m")
        self.refused(r, "gates")
        bad = ("FAIL hook.bash.gates: schema.decision..strict-delivery/state/decisions/DEC-20261031-k3f9.yml: schema: "
               "expected decision/2, got decision/999; run /strict-delivery:upgrade")
        self.assertEqual(r.stderr.splitlines().count(bad), 1)
        self.assertTrue(all(ln.startswith("FAIL hook.bash.gates: ") for ln in r.stderr.splitlines()))
        self.assertFalse(self.gates_ran())   # fail fast: commands.test not run

    def test_run_gates_raises(self):   # CR13 (GateError: the second git diff, the gates' own, fails)
        mark = os.path.join(self.tmp, "diff-seen")
        env = self.failing_git_env('*--ignore-submodules=none*) if [ -e "%s" ]; then echo "fatal: injected" >&2; exit 128; '
                                  'fi; : > "%s";;' % (mark, mark))
        r = self.B("git commit -m m", env=env)
        self.refused(r, "gates")
        self.assertEqual(r.stderr, "FAIL hook.bash.gates: git diff --name-only failed (exit 128)"
                                   "; the human can run the command with the ! prefix\n")
        self.assertTrue(os.path.exists(mark))   # the hook's own diff passed; the failing one was the gates'
        self.assertFalse(self.gates_ran())

    def test_gate_output_size(self):   # CR15
        cfg = dict(minimal_config())
        cfg["commands"] = {"test": "head -c 10485760 /dev/zero; head -c 1048576 /dev/zero >&2; echo ran >> %s" % self.marker}
        write(os.path.join(self.R, ".strict-delivery", "config.yml"), emit(cfg))
        commit_all(self.R, "big output")
        self.passes(self.B("git commit -m m"))   # 10 MiB of commands.test output is dropped, stdout stays empty
        self.assertTrue(self.gates_ran())
        write(os.path.join(self.R, ".strict-delivery/state/decisions/DEC-20261031-k3f9.yml"),
              "schema: decision/" + "9" * 1048576 + "\n")
        git(self.R, "add", "-A")
        r = self.B("git commit -m m")
        self.refused(r, "gates")
        self.assertTrue(all(ln.startswith("FAIL hook.bash.gates: ") for ln in r.stderr.splitlines()))

    def test_status_error_runs_gates(self):   # CR14
        notdir = os.path.join(self.tmp, "hooks-file")
        write(notdir, "x")
        git(self.R, "config", "core.hooksPath", notdir)
        self.passes(self.B("git commit -m m"))
        self.assertTrue(self.gates_ran())

    def test_flagged_file_gates_line(self):   # CU12
        git(self.R, "update-index", "--assume-unchanged", "a.txt")
        self.dirty()
        r = self.B("git commit -m m")
        self.refused(r, "gates")
        self.assertIn("FAIL hook.bash.gates: githook.flagged: a.txt: tracked file is flagged assume-unchanged or "
                      "skip-worktree", r.stderr)
        self.assertFalse(self.gates_ran())

    def test_gates_leave_tree_clean(self):   # PB25
        before = git(self.R, "status", "--porcelain", "--untracked-files=all")
        self.passes(self.B("git commit -m m"))
        self.assertTrue(self.gates_ran())
        self.assertEqual(git(self.R, "status", "--porcelain", "--untracked-files=all"), before)


CALLERS = ("session", "agent-R", "agent-W", "agent-nested")
CWDS = ("R", "nested")
TARGETS = ("R", "W", "nested", "nested/sub", "X", "/")


def cross_cells():
    """Every cell of the caller x target x cwd product (HR5, HR7, TR21, TR2-TR4, TR11, TR12): ``(caller, cwd, form, target)``
    with ``form`` in ``none`` (no named directory: the target is the cwd's top level), ``-C`` and ``cd`` (``cd <dir> &&``).
    The expected verdict is written by hand in ``cross_expected`` from the table sentences: a session may write in the top
    level of its cwd; a subagent only in its bound worktree; the top level of ``nested/sub`` is ``nested``; ``/`` has none."""
    cells = []
    for caller in CALLERS:
        for cwd in CWDS:
            cells.append((caller, cwd, "none", "cwd"))
            for form in ("-C", "cd"):
                for target in TARGETS:
                    cells.append((caller, cwd, form, target))
    return cells


def cross_expected(cell):
    """``(allowed, top)``: whether the cell's write is allowed, and the top level label the refusal names (``None`` for ``/``)."""
    caller, cwd, form, target = cell
    top = {"cwd": cwd, "R": "R", "W": "W", "nested": "nested", "nested/sub": "nested", "X": "X", "/": None}[target]
    allowed = {"session": cwd, "agent-R": "R", "agent-W": "W", "agent-nested": "nested"}[caller]
    return top == allowed, top


class CrossProductTest(HookCase):
    """R1-9: the caller x target x cwd product, every cell (owner rule 2026-11-24)."""

    def build(self):
        self.W = self.worktree("W", "-b", "wb")
        self.nested = os.path.join(self.R, "nested")
        git(self.R, "worktree", "add", "-q", "-b", "nb", self.nested)
        os.mkdir(os.path.join(self.nested, "sub"))
        self.X = os.path.join(self.work, "X")
        os.mkdir(self.X)
        make_repo(self.X)
        self.paths = {"R": self.R, "W": self.W, "nested": self.nested, "nested/sub": os.path.join(self.nested, "sub"),
                      "X": self.X, "/": "/"}
        self.callers = {"session": None, "agent-R": self.agent(self.R), "agent-W": self.agent(self.W),
                        "agent-nested": self.agent(self.nested)}

    def command(self, form, target):
        # a write the bound agent may run on its own branch (Task 3b.3 part 1b: `git tag` is the ref list's, refused for every agent)
        if form == "none":
            return "git merge x"
        return "git -C %s merge x" % self.paths[target] if form == "-C" else "cd %s && git merge x" % self.paths[target]

    def test_every_cell(self):   # HR5, HR7, TR21 (main session and subagent), TR2-TR4, TR11, TR12
        self.build()
        cells = cross_cells()
        self.assertEqual(len(cells), 4 * 2 * (1 + 2 * 6))
        counts = {True: 0, False: 0}
        for cell in cells:
            caller, cwd, form, target = cell
            allowed, top = cross_expected(cell)
            counts[allowed] += 1
            with self.subTest(cell=cell):
                r = self.B(self.command(form, target), cwd=self.paths[cwd], agent=self.callers[caller])
                if allowed:
                    self.passes(r)
                else:
                    self.refused(r, "target")
                    if top is None:
                        self.assertIn("FAIL hook.bash.target: / has no git top level; ", r.stderr)
                    else:
                        self.assertIn("FAIL hook.bash.target: %s is not a worktree this caller may write in (allowed: %s)"
                                      % (self.paths[top], self.paths[cross_expected_allowed(caller, cwd)]), r.stderr)
        self.assertEqual(counts, {True: 26, False: 78})   # the cells that pass are exactly the ones the table names


def cross_expected_allowed(caller, cwd):
    return {"session": cwd, "agent-R": "R", "agent-W": "W", "agent-nested": "nested"}[caller]


class QuoteSplitTest(HookCase):
    """R1-1 (ruling R1: every check reads the raw text and the quote-removed words) and R1-2 (alias resolution of a
    non-plain write): each refused as its unsplit form is, through the hook."""

    def setUp(self):
        super().setUp()
        self.W = self.worktree("W", "-b", "wb")
        self.agent_w = self.agent(self.W)   # a subagent bound to W, its cwd the main checkout R (not allowed)
        self.X = os.path.join(self.work, "X")
        os.mkdir(self.X)
        make_repo(self.X)

    def same(self, split, plain, **kw):
        """Revision 2 (RULE-A, Q-HK5-1 (a)): ``split`` and its unsplit form ``plain`` are both refused outright, each with the
        compound write line and the scanner's reason for its own text (the oracle of draft section 3.2)."""
        for text in (plain, split):
            r = self.B(text, **kw)
            self.assertEqual((r.returncode, r.stdout, r.stderr), (2, "", WLINE % shellscan.scan(text).reason), text)
        return r

    def test_write_word_split(self):   # R1-1 member (the indicator split by quotes)
        for split, plain in (('git re""set --hard; ls', "git reset --hard; ls"), ("git t'a'g x; ls", "git tag x; ls"),
                             ('git wor""ktree list; ls', "git worktree list; ls")):
            with self.subTest(command=split):
                r = self.same(split, plain, agent=self.agent_w)
                self.assertNotIn("FAIL hook.bash.target: %s is not a worktree this caller may write in (allowed: %s)"
                                 % (self.R, self.W), r.stderr)   # no target step remains (RULE-A)

    def test_git_word_split(self):   # R1-1 member: the git token
        self.same('gi""t reset --hard; ls', "git reset --hard; ls", agent=self.agent_w)
        self.same("'g'it reset --hard; ls", "git reset --hard; ls", agent=self.agent_w)

    def test_target_tokens_split(self):   # R1-1 members: the -C, --git-dir, --work-tree and cd tokens
        for split, plain in (('git -""C %s reset --hard; ls' % self.X, "git -C %s reset --hard; ls" % self.X),
                             ('git --git""-dir=%s reset --hard; ls' % self.X, "git --git-dir=%s reset --hard; ls" % self.X),
                             ('git --work""-tree=%s reset --hard; ls' % self.X, "git --work-tree=%s reset --hard; ls" % self.X),
                             ('c""d %s; git reset --hard' % self.X, "cd %s; git reset --hard" % self.X)):
            with self.subTest(command=split):
                r = self.same(split, plain)   # the main session: refused outright, the directory is not read
                self.assertNotIn("names its worktree only as one plain command", r.stderr)   # the removed line (revision 2)

    def test_alias_to_write_non_plain(self):   # R1-2 (GW11: alias resolved before the membership test, plain or not)
        git(self.R, "config", "alias.rs", "reset --hard")
        git(self.R, "config", "alias.rr", "rs")
        git(self.R, "config", "alias.st", "status")
        for plain, unsplit in (("git rs; ls", "git reset --hard; ls"), ("git RS; ls", "git reset --hard; ls"),
                               ("git rr; ls", "git reset --hard; ls"), ('git r""s; ls', "git reset --hard; ls"),
                               ("ls && git rs", "ls && git reset --hard")):
            with self.subTest(command=plain):
                self.same(plain, unsplit, agent=self.agent_w)
        # pin P-a (draft 1.2): the alias NAME is an indicator whatever it expands to: refused, both actors
        for kw in ({"agent": self.agent_w}, {}):
            r = self.B("git st; ls", **kw)
            self.assertEqual((r.returncode, r.stdout, r.stderr), (2, "", WLINE % "operator ;"))

    def test_alias_to_write_option_non_plain(self):   # R1-2 (branch, checkout and switch write options through an alias)
        for name, value in (("bd", "branch -D"), ("cb", "checkout -b"), ("sc", "switch -c"), ("bf", "branch --force")):
            git(self.R, "config", "alias." + name, value)
        git(self.R, "config", "alias.bl", "branch --list")
        for name in ("bd", "cb", "sc", "bf"):
            with self.subTest(alias=name):
                r = self.B("git %s x; ls" % name, agent=self.agent_w)
                self.assertEqual((r.returncode, r.stdout, r.stderr), (2, "", WLINE % "operator ;"))   # RULE-A
                self.assertNotIn("%s is not a worktree this caller may write in (allowed: %s)" % (self.R, self.W), r.stderr)
        r = self.B("git bl; ls", agent=self.agent_w)   # pin P-b (draft 1.2): `bl` is an alias name: refused
        self.assertEqual((r.returncode, r.stdout, r.stderr), (2, "", WLINE % "operator ;"))

    def test_alias_to_write_target_tokens_non_plain(self):   # R1-2 with R1-1, revision 2: refused outright
        git(self.R, "config", "alias.rs", "reset --hard")
        r = self.B("git -C %s rs; ls" % self.X)
        self.assertEqual((r.returncode, r.stdout, r.stderr), (2, "", WLINE % "operator ;"))
        self.assertNotIn("names its worktree only as one plain command", r.stderr)


class ErrorPathTest(HookCase):
    """R1-4 (decision D3-1): when the policy or the aliases cannot be read, a command holding a ``git`` token (raw or
    quote-removed) is refused ``hook.bash.git`` with its way out; a command with no ``git`` token passes."""

    WAY = "; run it with the ! prefix if you must, or ask the owner\n"

    def bad_alias(self, root):
        with open(os.path.join(root, ".git", "config"), "ab") as fh:
            fh.write(b"[alias]\n\tbad = \xff\n")

    def git_refused(self, r):
        self.refused(r, "git")
        self.assertEqual(len(r.stderr.splitlines()), 1, r.stderr)
        self.assertTrue(r.stderr.startswith("FAIL hook.bash.git: "), r.stderr)
        self.assertTrue(r.stderr.endswith(self.WAY), r.stderr)

    def test_aliases_of_cwd_root_unreadable(self):   # :84 and the swallow at :131-133
        self.bad_alias(self.R)
        W = self.worktree("W", "-b", "wb")
        agent = self.agent(W)
        for command in ("git reset --hard", "git -C %s reset --hard" % W, "git status", "git log -1", "git tag x; ls",
                        "cd %s && git status" % W):
            with self.subTest(command=command):
                self.git_refused(self.B(command, agent=agent))
                self.git_refused(self.B(command))
        for command in ("ls", "echo hello", "echo digit gitx", "true; false", "rm -f nothing"):
            with self.subTest(command=command):
                self.passes(self.B(command, agent=agent))
                self.passes(self.B(command))

    def test_git_token_read_quote_removed(self):   # R1-1 member: the git and commit tokens of the fallback
        self.bad_alias(self.R)
        for command in ('gi""t status', "g'i't commit -m m", 'git com""mit -m m', 'gi""t com""mit -m m', "'git' log",
                        'gi""t reset --hard; ls', "GIT status", 'GI""T status'):   # the token is folded (CD4)
            with self.subTest(command=command):
                self.git_refused(self.B(command))
        for command in ('echo gi""tx', "echo digit gitx", 'echo "xgit"'):
            with self.subTest(command=command):
                self.passes(self.B(command))

    def test_aliases_of_target_root_unreadable(self):   # :92
        X = os.path.join(self.work, "X")
        os.mkdir(X)
        make_repo(X)
        self.bad_alias(X)
        for command in ("git -C %s status" % X, "git -C %s reset --hard" % X, "cd %s && git status" % X):
            with self.subTest(command=command):
                self.git_refused(self.B(command))

    def test_current_branch_unreadable(self):   # :50
        env = self.failing_git_env('*symbolic-ref*) echo "fatal: injected" >&2; exit 128;;')
        for command in ("git status", "git reset --hard", "git commit -m m"):
            with self.subTest(command=command):
                self.git_refused(self.B(command, env=env))
        self.passes(self.B("ls", env=env))
        self.passes(self.B("echo hello", env=env))

    def test_empty_git_subcommand(self):   # bashpolicy is_git_write("") GateError, caught in pre_bash
        for command in ("git ''", 'git "" status', "git '' reset --hard"):
            with self.subTest(command=command):
                self.git_refused(self.B(command))
        self.passes(self.B("echo ''"))

    def test_empty_alias_expansion_word(self):   # revision 2: the alias NAME is an indicator, RULE-A refuses before the
        git(self.R, "config", "alias.em", "''")   # GateError of the empty subcommand is reached (refused either way)
        r = self.B("git em; ls")
        self.assertEqual((r.returncode, r.stdout, r.stderr), (2, "", WLINE % "operator ;"))

    def test_other_text_refusals_still_listed(self):   # the refusal list is kept ahead of the git line
        self.bad_alias(self.R)
        r = self.B("git status --no-verify")
        self.refused(r, "bypass.no-verify", "git")


# ---- fix round 2, part A: the inherited 3b.1-era classes LG1-LG10 (records vc8g, grp8, wrtm, sjya). One generated test
# per member and actor (``test_<row>_<k>_session`` / ``_agent``). Expected values are hand-written from the rows of
# "Inherited 3b.1-era classes" (task-3b.2-domain.md): a member is refused (exit 2 and the exact FAIL lines) or handled
# exactly as its plain spelled-out form is (the note names which). ``<O>`` is a worktree the caller may not write in,
# ``<A>`` the one it may: the session (cwd R, no program live) may write in R only, the subagent bound to W (cwd W) in W.
LG_WAY = "run it with the ! prefix if you must, or ask the owner"
LG_BANG = "the human can run the command with the ! prefix"
# revision 2 (RULE-A, Q-HK5-1 (a)): the one-plain-command target line is gone; a write in text that is not one plain git
# command gets the compound write line with the scanner's reason, or `the program is not git`, for both actors
LG_W = "FAIL hook.bash.compound: a git write runs as its own command (%s); " + LG_WAY
LG_W_NOT_GIT = LG_W % "the program is not git"
LG_NOT_GIT = "FAIL hook.bash.not-git: the program is not git; " + LG_WAY
LG_ENV_S = "FAIL hook.bash.not-git: env option -S is refused; " + LG_WAY
LG_OUTSIDE = "FAIL hook.bash.target: <O> is not a worktree this caller may write in (allowed: <A>); " + LG_WAY
LG_NO_VERIFY = "FAIL hook.bash.bypass.no-verify: --no-verify and its abbreviations are refused; " + LG_BANG
LG_DECIDE = ("FAIL hook.bash.decide: decisions decide and withdraw come only from the human, who runs them with the ! "
             "prefix, or from the main session recording the owner's exact words (spec §7.1)")
LG_PASS = "pass"                  # exit 0, nothing printed, no commit gate run
LG_PASS_GATES = "pass+gates"      # exit 0, nothing printed, the commit gates ran (the command was checked as a commit)
LG_COMPOUND = "FAIL hook.bash.compound: git commit runs as its own command (%s); " + LG_WAY
STATED_LIMIT = ("stated limit (owner answer Q-HK4-1 (a), beside plan P:3792 'Stated limits (narrow promise)'): a shell alias "
                "of git defined before the session, whose text holds no git token, is not recognised; also Q2 (b) 'a commit "
                "run by a program not named git and not quoted with git is not caught' and plan ruling (3b) 'a script file "
                "or interpreter ... whose text names neither word is not caught'")


def _w(reason):
    return _same([LG_W % reason])


def _same(want):
    return (want, want)


# (row, command, session verdict, subagent verdict, note); the note "out" runs the subagent with cwd R (outside its bound W).
LG_MEMBERS = [
    # LG1 F-20261116-vc8g: shell aliases
    ("LG1", "alias g=git; g commit -m m", *_same([LG_COMPOUND % "operator ;"]), ""),
    ("LG1", "alias g=git && g reset --hard", *_w("operator &&"), ""),   # LG1-2: the text holds `git` through g=git
    ("LG1", "alias g=git && g reset --hard", None, [LG_W % "operator &&"], "out"),
    ("LG1", "alias g=git && g -C <O> reset --hard", *_w("operator &&"), ""),   # LG1-6
    ("LG1", "alias g=git && g -C <O> commit -m m", *_same([LG_COMPOUND % "operator &&"]), ""),
    ("LG1", "g commit -m m", LG_PASS, LG_PASS, STATED_LIMIT),
    ("LG1", "g reset --hard", LG_PASS, LG_PASS, STATED_LIMIT),
    ("LG1", "g -C <O> reset --hard", LG_PASS, LG_PASS, STATED_LIMIT),
    # LG2 vc8g: zsh =word expansion
    ("LG2", "=git commit -m m", *_same([LG_COMPOUND % "expansion"]), ""),
    ("LG2", "=git -C <O> reset --hard", *_w("expansion"), ""),
    ("LG2", "=git -C <O> commit -m m", *_same([LG_COMPOUND % "expansion"]), ""),
    ("LG2", "=git reset --hard", *_w("expansion"), ""),
    # LG4 vc8g: the shell chosen by $SHELL
    ("LG4", "SHELL=/bin/bash git commit -m m", *_same([LG_COMPOUND % "assignment"]), ""),
    ("LG4", "SHELL=/bin/bash git -C <O> reset --hard", *_w("assignment"), ""),
    ("LG4", "$SHELL -c 'git commit -m m'", *_same([LG_COMPOUND % "expansion"]), ""),
    ("LG4", "$SHELL -c 'git -C <O> reset --hard'", *_w("expansion"), ""),
    ("LG4", "bash -c 'git commit -m m'", *_same([LG_NOT_GIT]), ""),
    ("LG4", "bash -c 'git commit -m m'", None, [LG_OUTSIDE, LG_NOT_GIT], "out"),
    ("LG4", "bash -c 'git -C <O> reset --hard'", *_same([LG_W_NOT_GIT]), ""),
    ("LG4", "zsh -c 'git commit -m m'", *_same([LG_NOT_GIT]), ""),
    ("LG4", "zsh -c 'git reset --hard'", *_same([LG_W_NOT_GIT]), ""),
    ("LG4", "zsh -c 'git -C <O> reset --hard'", *_same([LG_W_NOT_GIT]), ""),
    # U1 (F-20261126-ej5r): the refused env option keeps its not-git line, ahead of the compound write line (CDP2)
    ("LG4", "env -S 'git -C <O> reset --hard'", *_same([LG_ENV_S, LG_W_NOT_GIT]), ""),
    # LG5 F-20261116-grp8: quote removal before the text checks
    ("LG5", "gi't' commit -m m", *_same([LG_COMPOUND % "command word"]), ""),
    ("LG5", "git co\\mmit -m m", *_same([LG_COMPOUND % "quoting"]), ""),
    ("LG5", "git \"reset\" --hard", LG_PASS, LG_PASS, "judged as its unquoted form `git reset --hard`"),
    ("LG5", "git com\\<NL>mit -m m", *_same([LG_COMPOUND % "quoting"]), ""),
    ("LG5", "git commit --no-v\"erify\"", *_same([LG_NO_VERIFY, LG_COMPOUND % "quoting"]), ""),
    ("LG5", "git commit --no-v\\erify -m m", *_same([LG_NO_VERIFY, LG_COMPOUND % "quoting"]), ""),
    ("LG5", "git commit -\"n\" -m m", *_same([LG_COMPOUND % "quoting"]), ""),
    ("LG5", "git -\\C <O> reset --hard", *_w("quoting"), ""),
    ("LG5", "git -\"C\" <O> reset --hard", *_w("quoting"), ""),
    ("LG5", "git \"-C\" <O> reset --hard", *_same([LG_OUTSIDE]), "judged as its unquoted form `git -C <O> reset --hard`"),
    ("LG5", "python3 -m gates decisions deci\"de\" X", LG_PASS, [LG_DECIDE], "judged as `decisions decide`: subagents only"),
    ("LG5", "python3 -m gates decisions de\\cide X", LG_PASS, [LG_DECIDE], "judged as `decisions decide`: subagents only"),
    # LG6 F-20261116-wrtm: a cd target with ..
    ("LG6", "cd <W>/../R && git reset --hard", *_w("operator &&"), ""),
    ("LG6", "cd <W>/sub/.. && git commit -m m", *_same([LG_COMPOUND % "operator &&"]), ""),
    # LG7 wrtm: CDPATH
    ("LG7", "CDPATH=/x cd <W> && git commit -m m", *_same([LG_COMPOUND % "assignment"]), ""),
    ("LG7", "CDPATH=/x cd <O> && git reset --hard", *_w("assignment"), ""),
    ("LG7", "cd w && git commit -m m", *_same([LG_COMPOUND % "operator &&"]), ""),
    ("LG7", "cd w && git reset --hard", *_w("operator &&"), ""),
    # LG8 wrtm: cd -P / cd -L (refused: not plain)
    ("LG8", "cd -P <W> && git commit -m m", *_same([LG_COMPOUND % "operator &&"]), ""),
    ("LG8", "cd -P <O> && git reset --hard", *_w("operator &&"), ""),
    ("LG8", "cd -L <L> && git reset --hard", *_w("operator &&"), ""),
    ("LG8", "cd -L <L> && git commit -m m", *_same([LG_COMPOUND % "operator &&"]), ""),
    # LG9 F-20261116-sjya: a path in argv[0]; a basename git is read as git, so the same checks run (never a skip)
    ("LG9", "/usr/bin/git commit -m m", LG_PASS_GATES, LG_PASS_GATES, "as git"),
    ("LG9", "./git commit -m m", LG_PASS_GATES, LG_PASS_GATES, "as git (any path whose basename is git)"),
    ("LG9", "/tmp/x/git commit -m m", LG_PASS_GATES, LG_PASS_GATES, "as git (any path whose basename is git)"),
    ("LG9", "/usr/bin/git -C <O> reset --hard", *_same([LG_OUTSIDE]), "as git: the target check runs"),
    ("LG9", "./git -C <O> commit -m m", *_same([LG_OUTSIDE]), "as git: the target check runs"),
    ("LG9", "/tmp/x/git -C <O> reset --hard", *_same([LG_OUTSIDE]), "as git: the target check runs"),
    ("LG9", "/tmp/x/git reset --hard", LG_PASS, LG_PASS, "as git: `git reset --hard` in the cwd"),
    # LG10 sjya: PATH=
    ("LG10", "PATH=/x git commit -m m", *_same([LG_COMPOUND % "assignment"]), ""),
    ("LG10", "PATH=/x git -C <O> reset --hard", *_w("assignment"), ""),
    ("LG10", "PATH=/x:$PATH git commit -m m", *_same([LG_COMPOUND % "assignment"]), ""),
    ("LG10", "PATH=/x:$PATH git reset --hard", *_w("assignment"), ""),
    ("LG10", "PATH=/x:$PATH git -C <O> reset --hard", *_w("assignment"), ""),
    ("LG10", "export PATH=/x; git commit -m m", *_same([LG_COMPOUND % "reserved word"]), ""),
    ("LG10", "export PATH=/x; git -C <O> reset --hard", *_w("reserved word"), ""),
    # NG: a plain command whose program is not git, its text holding a git write (revision 2: refused outright)
    ("NG", "sh -c 'cd <O> && git reset --hard'", *_same([LG_W_NOT_GIT]), ""),
    ("NG", "bash -c 'git --git-dir=<O>/.git reset --hard'", *_same([LG_W_NOT_GIT]), ""),
    ("NG", "echo git reset --hard", *_same([LG_W_NOT_GIT]), ""),
    ("NG", "echo git reset --hard", None, [LG_W_NOT_GIT], "out"),
    ("NG", "ls", LG_PASS, LG_PASS, "no git word: unchanged"),
    ("NG", "grep -n \"git status\" notes.md", LG_PASS, LG_PASS, "a git word that is no write: unchanged"),
]
# LG3 vc8g: each member of set K (task-3b.1-domain-r4.md) before a commit and before a write with a target outside
for _word in ("if", "!", "{", "time", "coproc", "builtin", "command", "exec", "noglob", "nocorrect", "-"):
    _reason = "grouping" if _word == "{" else "reserved word"
    LG_MEMBERS.append(("LG3", "%s git commit -m m" % _word, *_same([LG_COMPOUND % _reason]), ""))
    LG_MEMBERS.append(("LG3", "%s git -C <O> reset --hard" % _word, *_w(_reason), ""))


class InheritedClassesTest(HookCase):
    """Each member of LG1-LG10 through ``python3 -m gates hook PreToolUse``: as the main session (cwd R) and as a subagent
    bound to its worktree W (cwd W)."""

    def setUp(self):
        super().setUp()
        self.W = self.worktree("W", "-b", "wb")
        self.X = os.path.join(self.work, "X")   # another repository; L is a symlink to it
        os.mkdir(self.X)
        git(self.X, "init", "-q", "-b", "main")
        self.L = os.path.join(self.work, "L")
        os.symlink(self.X, self.L)

    def member(self, command, want, actor, cwd_outside=False):
        if actor == "session":
            cwd, allowed, other, kw = self.R, self.R, self.W, {}
        else:
            cwd, allowed, other, kw = (self.R if cwd_outside else self.W), self.W, self.R, {"agent": self.agent(self.W)}
        text = command
        for key, value in (("<W>", self.W), ("<O>", other), ("<A>", allowed), ("<L>", self.L), ("<NL>", "\n")):
            text = text.replace(key, value)
        r = self.B(text, cwd=cwd, **kw)
        if want in (LG_PASS, LG_PASS_GATES):
            self.passes(r, text)
            self.assertEqual(self.gates_ran(), want == LG_PASS_GATES, text)
            return
        lines = [ln.replace("<O>", other).replace("<A>", allowed) for ln in want]
        self.assertEqual((r.returncode, r.stdout, r.stderr), (2, "", "".join(ln + "\n" for ln in lines)), text)


def _member_test(command, want, actor, cwd_outside):
    def test(self):
        self.member(command, want, actor, cwd_outside)
    return test


def _add_member_tests():
    for k, (row, command, session, agent, note) in enumerate(LG_MEMBERS):
        for actor, want in (("session", session), ("agent", agent)):
            if note == "out" and actor == "session":
                continue
            test = _member_test(command, want, actor, note == "out")
            test.__doc__ = "%s: %s%s" % (row, command.replace("\n", "\\n"),
                                         " (%s)" % note if note != "out" else " (subagent, cwd outside W)")
            setattr(InheritedClassesTest, "test_%s_%02d_%s" % (row, k, actor), test)


_add_member_tests()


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

    def same(self, split, plain, extra="", **kw):
        """Revision 2 (RULE-A replaces ruling R2-7's target): the plain form keeps its target verdict (a refusal for the
        subagent at cwd R); ``split`` is refused outright: ``extra`` (A9: the ``-c`` line of ruling N1 for an option ``-c``,
        first by CDP2), then the compound write line with the scanner's reason."""
        a, b = self.B(split, **kw), self.B(plain, **kw)
        self.refused(b, "target")
        self.assertEqual((a.returncode, a.stdout, a.stderr), (2, "", extra + WLINE % shellscan.scan(split).reason), split)
        return a

    @staticmethod
    def c_line_for(opt):
        """A9: a text holding the whole token ``-c`` after ``git`` (``branch -c x y``, ``switch -c y``) also gets ruling N1's line."""
        return C_LINE if "-c" in opt.split(" ") else ""

    def test_non_plain_write_options_judged_as_the_plain_form(self):
        outside = "FAIL hook.bash.target: %s is not a worktree this caller may write in (allowed: %s); " % (self.R, self.W)
        for sub, options in OPTION_WRITES:
            for opt in options:
                if self.is_capital_c(opt):
                    continue   # the text holds the token -C: see test_capital_c_option_is_read_as_the_global_option
                plain = "git %s %s" % (sub, opt)
                with self.subTest(command=plain):
                    r = self.same(plain + "; ls", plain, self.c_line_for(opt), agent=self.agent_w)
                    self.assertEqual(r.stderr, self.c_line_for(opt) + WLINE % "operator ;")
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
                        want = (2, "", self.c_line_for(opt) + WLINE % reason)   # revision 2: refused outright, -c first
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
                    # A9: `switch -c y; ls` holds the token -c after git: ruling N1's line first (CDP2)
                    self.assertEqual((r.returncode, r.stdout, r.stderr), (2, "", self.c_line_for(opt) + WLINE % "operator ;"))

    def test_forms_of_the_text(self):   # the sub and the option read through quotes, in either position of the text
        for command in ("ls && git checkout -B y", "git branch -\"D\" x; ls", "git bra\"\"nch -D x; ls",
                        "git 'branch' --del x; ls", "git branch -D x | cat", "(git switch -c z); ls", "ls; git switch --force-create z",
                        "git chec\\kout -b y; ls", "ls\ngit branch -f q HEAD"):
            with self.subTest(command=command):
                r = self.B(command, agent=self.agent_w)   # revision 2 (R2-7 replaced): refused outright, -c first (N1)
                c_line = C_LINE if " -c " in command else ""
                self.assertEqual((r.returncode, r.stdout, r.stderr), (2, "", c_line + WLINE % shellscan.scan(command).reason))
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
        # A9 (ruling N1, stated cost): `-c` of another command after a `git` token reads as git's global `-c`: refused,
        # and the text holds `branch`: the compound write line follows (CDP2)
        r = self.B("git branch --list && ls -c x", agent=self.agent_w)
        self.assertEqual((r.returncode, r.stdout, r.stderr), (2, "", C_LINE + WLINE % "operator &&"))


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
                        # A9: `switch -c y` holds the token -c after git: ruling N1's line, then the compound write line
                        # (revision 2, CDP2: env line, -c line, compound line)
                        self.assertEqual((r.returncode, r.stdout, r.stderr),
                                         (2, "", line + self.WAY + (C_LINE if write == "switch -c y" else "")
                                          + WLINE % "the program is not git"))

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


# ---- fix round 3, part A (hooks stream controller 5): R3-4 xevm, U-1 g6mw, N1 2z9y, R3-5 9r6e (hook side), FP3 survivor, V1 ----
# Expected values are hand-written from the rows of the dispatch's input-domain table (A1-A12, V1), never read back from the
# code. Every call goes through ``python3 -m gates hook PreToolUse``; each member runs for the main session at cwd R, a
# subagent bound to W at cwd R (outside its worktree) and the same subagent at cwd W (inside it).
WAY = "run it with the ! prefix if you must, or ask the owner"
C_LINE = "FAIL hook.bash.global-option.-c: git option -c before the subcommand is refused; " + WAY + "\n"
HOOK_BOUND = 60   # R3-5: a hook that does not answer within this many seconds fails the test (C4-2 bound)


class ActorCase(HookCase):
    def setUp(self):
        super().setUp()
        self.W = self.worktree("W", "-b", "wb")

    def outside(self):
        """The cwd-target line of a subagent bound to W whose cwd is R."""
        return "FAIL hook.bash.target: %s is not a worktree this caller may write in (allowed: %s); %s\n" % (self.R, self.W, WAY)

    def actors(self):
        """``(name, cwd, payload fields, the cwd-target line this actor gets for a write at its cwd)``."""
        return (("session at R", self.R, {}, ""),
                ("subagent at R", self.R, {"agent": self.agent(self.W)}, self.outside()),
                ("subagent at W", self.W, {"agent": self.agent(self.W)}, ""))

    def run_actor(self, command, actor, env=None):
        return self.B(command, cwd=actor[1], env=env, timeout=HOOK_BOUND, **actor[2])

    def exact(self, command, want, env=None, note=None):
        """``command`` is refused exit 2 with exactly ``want(actor)`` on stderr, for each of the three actors."""
        for actor in self.actors():
            with self.subTest(command=command, actor=actor[0]):
                r = self.run_actor(command, actor, env)
                self.assertEqual((r.returncode, r.stdout, r.stderr), (2, "", want(actor)), note)

    def same_as_today(self, command, env=None, write=True):
        """``command`` passes (exit 0, nothing printed), for each of the three actors, except that, when it is ``write``
        (a git write, or an alias that EW7 sends through the commit checks), a subagent at R gets the cwd-target line."""
        for actor in self.actors():
            with self.subTest(command=command, actor=actor[0]):
                r = self.run_actor(command, actor, env)
                if actor[3] and write:
                    self.assertEqual((r.returncode, r.stdout, r.stderr), (2, "", actor[3]))
                else:
                    self.passes(r, command)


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

    def test_A7_stated_cost_a_c_option_of_another_command_after_git(self):
        self.refused_c("git log; wc -c f")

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
        for command in ("git log -c", "git commit -c HEAD -m m", "git diff --cc", "git -C %s status" % self.W):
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


# ---- fix round 3, part B (hooks stream controller 6; table revision 2, binding): RULE-A (owner answer Q-HK5-1 (a)), the `!`
# bodies (T:690), LG1 (Q-HK4-1 (a)), the alias only in the named repository (Q-HK5-3 (a)), V1. Expected lines are hand-written
# from draft sections 0-2; the `<reason>` of a looped form is the scanner's (shellscan, 3b.1's grammar: draft 3.2's oracle).
# Parts C (generators) and D (exact types of other functions) append their own blocks after this one.
NOT_GIT = "the program is not git"
WLINE = "FAIL hook.bash.compound: a git write runs as its own command (%s); " + WAY + "\n"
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
        self.refused_all("git sw -c z; ls", "operator ;", first=C_LINE)   # H5: `-c` after git (ruling N1) first, CDP2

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
        self.refused_all("git branch --list && ls -c x", "operator &&", first=C_LINE)   # F3 (ruling N1's stated cost)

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


# ---- fix round 3, part C (hooks stream controller 6; table revision 2, draft section 3.2): the generators' H tier, through
# the production hook (tests.hookrun.run_hook), every repository in the test's mkdtemp sandbox. The dimension lists, the
# seed and the L-tier oracle functions are those of tests/test_bashpolicy.py (one definition); the expected-line code
# between the H-ORACLE markers names neither the code under test nor the hook (GeneratorReviewChecksTest).
import random  # noqa: E402
import sys  # noqa: E402
import time  # noqa: E402
from tests import test_bashpolicy as gl  # noqa: E402

G1_FAMILIES = (("operator ;",), ("operator &&",), ("operator ||",), ("operator |",), ("operator &",), ("newline",),
               ("subshell", "substitution", "backticks", "group"), ("comment", "redirection", "2>&1", "heredoc"),
               ("$x", "*", "{a,b}", "~", "unbalanced quote", "NUL", "non-ASCII"),
               ("if", "time", "command", "exec", "coproc", "builtin"), gl.G1_WRAPPERS, ("FOO=1", "PATH=x", "SHELL="))
G1_H_CALLS = 36
G1_H_REFERENCE = tuple(w for w in gl.O_WRITES if w != "commit")   # the plain form of each write, subagent at R: 12 calls

# ---- H-ORACLE BEGIN
H_ENV_LINES = {"env -S": "FAIL hook.bash.not-git: env option -S is refused; " + WAY,
               "env FOO=1": "FAIL hook.bash.not-git: env operand FOO is refused; " + WAY}


def h_rule_a(text, dname, env_name, aliases):
    """O1 at the hook: ``(exit, lines)``, or ``"commit"`` for commit text (its own line kept, no second compound line).
    CDP2 order: the U1 env line, the inherited line, the -c line (ruling N1), the compound write line."""
    want = gl.o_rule_a(text, aliases)
    if want:
        env = [H_ENV_LINES[dname]] if dname in H_ENV_LINES and gl.o_scan(text).plain else []
        inherited = ["FAIL hook.bash.target: the hook inherited %s; %s" % (env_name, WAY)] if env_name else []
        return 2, env + inherited + want
    if "commit" in gl.o_effective(text, aliases):
        return "commit"
    if gl.o_git_in(text) and gl.o_c_after_git(text):
        return 2, [gl.O_CLINE]   # ruling N1 on any text holding `git -c`
    return 0, []
# ---- H-ORACLE END


class GeneratedHookCase(ActorCase):
    def answer(self, command, actor, env=None):
        r = self.run_actor(command, actor, env)
        return r.returncode, r.stdout, r.stderr

    def check_lines(self, got, want, why, bad):
        if want == "commit":
            ok = got[0] == 2 and "a git write runs as its own command" not in got[2] and (
                "FAIL hook.bash.compound: git commit runs as its own command" in got[2] or "FAIL hook.bash.not-git" in got[2])
        else:
            ok = got == (want[0], "", "".join(ln + "\n" for ln in want[1]))
        if not ok:
            bad.append("%s want=%r got=%r" % (why, want, got))


class G1RuleAHookGeneratedTest(GeneratedHookCase):
    """G1, H tier: each of the 12 families of D once per actor (36 calls), A, B, C, E drawn by the seed, 3 of the 36 with
    an inherited name; then the second reference: the plain form of each GIT_WRITES name but commit (12 calls)."""

    def test_seeded_hook_calls(self):
        for name, value in gl.G1_ALIASES.items():
            git(self.R, "config", "alias." + name, value)
        X = os.path.join(self.tmp, "X")
        os.mkdir(X)
        dvals = {"R": self.R, "W": self.W, "X": X, "sub": "sub"}
        rng = random.Random(gl.GEN_SEED)
        inherit = set(rng.sample(range(G1_H_CALLS), 3))
        bad, start, n, classes = [], time.time(), 0, set()
        for fam, actor in [(f, a) for f in G1_FAMILIES for a in self.actors()]:
            while True:
                dname = rng.choice(fam)
                tpls = dict(gl.G1_D)[dname]
                a, b, c = rng.choice(gl.G1_A), rng.choice(gl.G1_B + gl.G1_B_NEG), rng.choice(gl.G1_C)
                word = a or gl.G1_NONE
                k, tpl, e, dv = (rng.randrange(gl.g1_members(c, word)), rng.choice(tpls), rng.choice(gl.G1_E),
                                 rng.choice(gl.G1_DVAL))
                text = gl.g1_text(word, b, c, k, tpl, e, dvals[dv])
                if not gl.o_plain_git(text):
                    break   # one plain git command is G3's, not RULE-A's
            g = rng.choice(gl.G1_G[1:]) if n in inherit else None
            env = dict(self.env, **{g[0]: os.path.join(self.R, ".git") if g[1] else ""}) if g else None
            want = h_rule_a(text, dname, g[0] if g else None, gl.G1_ALIASES)
            classes.add(gl.o1_class(text, dname, gl.o1_lines(text, dname)))   # R5f-3: the oracle class, from O1
            self.check_lines(self.answer(text, actor, env), want, "seed=%d call %d dims=%r actor=%r text=%r" % (
                gl.GEN_SEED, n, (a, b, c, k, dname, tpls.index(tpl), e, dv, g), actor[0], text), bad)
            n += 1
        actor = self.actors()[1]
        for word in G1_H_REFERENCE:   # RULE-A is NP-only: the plain form keeps the target line and no compound line
            r = self.run_actor("git " + word, actor)
            classes.add(gl.o1_class("git " + word, None, gl.o1_lines("git " + word, None)))
            if r.returncode != 2 or self.outside() not in r.stderr or "FAIL hook.bash.compound" in r.stderr:
                bad.append("reference git %s: %r" % (word, (r.returncode, r.stderr)))
        sys.stderr.write("G1 H tier: %d calls in %.1f s\n" % (n + len(G1_H_REFERENCE), time.time() - start))
        self.assertEqual(n, G1_H_CALLS)
        gl.gen_fail(self, "G1 H", gl.GEN_SEED, bad, n + len(G1_H_REFERENCE))
        self.assertEqual(classes, set(gl.G1_CLASSES))   # R5f-3 (F-20261128-4n53): every oracle class of G1 occurs


G2_H_V1 = ("commit", "commit -n", "-c core.hooksPath=x commit", "reset --hard", "branch -D", "checkout -b", "status", "")
G2_H_BODIES = tuple(gl.g2_body("git", "reset", t) for t in gl.G2_V2_TARGET)


def g2_h_class(text, aliases, sub):
    """R5f-3 (F-20261128-4n53): the oracle class of a G2 H call, from O2 (``o_effective``, ``o_rule_a``), as the L tier's
    ``g2_check`` names it; ``sub`` is the alias name of a plain ``git <name>`` (its ``!`` bodies are judged), else None."""
    want_words, want = gl.o_effective(text, aliases), gl.o_rule_a(text, aliases, sub)
    if want:
        return "refused, text" if sub is None else "refused, body"
    return "commit text" if "commit" in want_words else "no indicator"


class G2AliasHookGeneratedTest(GeneratedHookCase):
    """G2, H tier (30 calls): 8 V1 families as a plain alias against the spelled-out command (16), the 5 V2 target tokens
    in a `!` body (5), a `!` body without an indicator against `!echo hi` (2), the 3 V4 forms that are not plain (3), the
    Q-HK5-3 (a) stated limit (1), an inherited GIT_DIR with a body (1), `-c` in a body (1), a quote-split body (1)."""

    def verdict(self, r):
        return (r.returncode, sorted({ln.split(":", 1)[0] for ln in r.stderr.splitlines()}),
                [ln for ln in r.stderr.splitlines() if ln.startswith("FAIL hook.bash.target")])

    def test_seeded_hook_calls(self):
        rng = random.Random(gl.GEN_SEED)
        actors = self.actors()
        bad, start, calls, classes, cfg = [], time.time(), 0, set(), {}
        for i, value in enumerate(G2_H_V1):
            git(self.R, "config", "alias.a", value)
            cfg["a"] = value
            tpl = rng.choice(gl.G2_V4_PLAIN).replace("-C d", "-C " + self.W)
            actor = actors[i % 3]
            spelled = tpl.replace('"@"', "@").replace("@", value).rstrip()   # the expansion's words, unquoted
            got, ref = self.run_actor(tpl.replace("@", "a"), actor), self.run_actor(spelled, actor)
            classes.add(g2_h_class(tpl.replace("@", "a"), dict(cfg), "a"))
            calls += 2
            if self.verdict(got) != self.verdict(ref):
                bad.append("V1 %r form %r actor %r: alias %r spelled out %r" % (value, tpl, actor[0], self.verdict(got),
                                                                               self.verdict(ref)))
        for i, body in enumerate(G2_H_BODIES + ('!git -c a=b reset', '!gi""t tag t')):
            git(self.R, "config", "alias.b", body)
            cfg["b"] = body
            want = ([gl.O_CLINE] if "-c" in body else []) + [gl.O_WLINE % gl.O_NOT_GIT]
            classes.add(g2_h_class("git b", dict(cfg), "b"))
            self.check_lines(self.answer("git b", actors[i % 3]), (2, want), "body %r" % body, bad)
            calls += 1
        git(self.R, "config", "alias.c", "!git status")
        git(self.R, "config", "alias.e", "!echo hi")
        cfg.update(c="!git status", e="!echo hi")
        got, ref = self.answer("git c", actors[0]), self.answer("git e", actors[0])
        classes.update(g2_h_class("git " + name, dict(cfg), name) for name in ("c", "e"))
        calls += 2
        if got != ref:
            bad.append("a body without an indicator %r differs from !echo hi %r" % (got, ref))
        git(self.R, "config", "alias.a", "reset --hard")
        cfg["a"] = "reset --hard"
        for i, form in enumerate(("git a; ls", "ls | git A", "GIT a")):
            classes.add(g2_h_class(form, dict(cfg), None))
            self.check_lines(self.answer(form, actors[i]), (2, [gl.O_WLINE % gl.o_reason(form)]), "V4 %r" % form, bad)
            calls += 1
        git(self.R, "config", "alias.b", "!git reset")
        cfg["b"] = "!git reset"
        classes.add(g2_h_class("git b", dict(cfg), "b"))
        env = dict(self.env, GIT_DIR=os.path.join(self.R, ".git"))
        self.check_lines(self.answer("git b", actors[1], env),
                         (2, ["FAIL hook.bash.target: the hook inherited GIT_DIR; " + WAY, gl.O_WLINE % gl.O_NOT_GIT]),
                         "inherited GIT_DIR, body", bad)
        X = os.path.join(self.tmp, "X")
        os.mkdir(X)
        make_repo(X, minimal_config())
        git(X, "config", "alias.zz", "reset --hard")
        self.check_lines(self.answer("git -C %s zz; ls" % X, actors[2]), (0, []), gl.GEN_STATED_LIMIT, bad)
        calls += 2
        sys.stderr.write("G2 H tier: %d calls in %.1f s\n" % (calls, time.time() - start))
        self.assertEqual(calls, 30)
        gl.gen_fail(self, "G2 H", gl.GEN_SEED, bad, calls)
        # R5f-3 (F-20261128-4n53): every oracle class of G2 occurs (the stated-limit call is the limit, not classed)
        self.assertEqual(classes, set(gl.G2_CLASSES))


# R5f-3 (F-20261128-4n53): the oracle classes of G3's H tier (N1's -c line; O3's target matrix, refused or allowed; the -n
# cluster of O_N; the env forms, accepted or refused), each from the oracle value of its call
G3_H_CLASSES = {"N1 -c line", "target refused", "target allowed", "n flag", "env accepted", "env refused"}


class G3GrammarHookGeneratedTest(GeneratedHookCase):
    """G3, H tier (24 calls): ruling N1's -c line for each key family (6), the target matrix for the subagent bound to W
    (4 forms x 3 directories, 12; O3: refused iff the top level is not W), three -n clusters, three env forms."""

    def test_seeded_hook_calls(self):
        actors = self.actors()
        bad, start, calls, classes = [], time.time(), 0, set()
        for i, key in enumerate(gl.G3A_C_KEYS):
            want = (2, [gl.O_CLINE])
            classes.add("N1 -c line" if want[1] == [gl.O_CLINE] else "other")   # R5f-3: the class of the oracle value
            self.check_lines(self.answer("git -c %s=v status" % key, actors[i % 3]), want, "N1 %r" % key, bad)
            calls += 1
        X = os.path.join(self.tmp, "X")
        os.mkdir(X)
        os.mkdir(os.path.join(self.W, "sub"))
        agent = actors[2][2]
        for form in (None, "-C", "cd", "-C and cd"):
            for d in (self.R, self.W, X if form else os.path.join(self.W, "sub")):
                text = {None: "git reset --hard", "-C": "git -C %s reset --hard" % d, "cd": "cd %s && git reset --hard" % d,
                        "-C and cd": "cd %s && git -C %s reset --hard" % (d, d)}[form]
                top = gl.o_toplevel(d)
                refused = form == "-C and cd" or top != os.path.realpath(self.W)
                classes.add("target refused" if refused else "target allowed")
                r = self.B(text, cwd=d if form is None else self.R, timeout=HOOK_BOUND, **agent)
                calls += 1
                if (r.returncode == 2 and "FAIL hook.bash.target" in r.stderr) != refused or (
                        not refused and (r.returncode, r.stderr) != (0, "")):
                    bad.append("matrix form=%r d=%r: refused %r, got %r" % (form, d, refused, (r.returncode, r.stderr)))
        for flags in ("-n", "-an", "-sn"):
            classes.add("n flag" if gl.o_n_flag([flags, "-m", "x"]) else "no n flag")
            self.check_lines(self.answer("git commit %s -m x" % flags, actors[0]), (2, [N_FLAG_LINE.rstrip("\n")]),
                             "n cluster %r" % flags, bad)
            calls += 1
        for text, want in (("env TZ=x git reset --hard", (0, [])),
                           ("env -x git reset --hard", (2, ["FAIL hook.bash.not-git: env option -x is refused; " + WAY,
                                                            gl.O_WLINE % gl.O_NOT_GIT])),
                           ("env -i FOO=1 git reset --hard", (2, ["FAIL hook.bash.not-git: env operand FOO is refused; " + WAY,
                                                                  gl.O_WLINE % gl.O_NOT_GIT]))):
            classes.add("env accepted" if want[0] == 0 else "env refused")
            self.check_lines(self.answer(text, actors[0]), want, "env %r" % text, bad)
            calls += 1
        sys.stderr.write("G3 H tier: %d calls in %.1f s\n" % (calls, time.time() - start))
        self.assertEqual(calls, 24)
        gl.gen_fail(self, "G3 H", gl.GEN_SEED, bad, calls)
        self.assertEqual(classes, G3_H_CLASSES)   # R5f-3 (F-20261128-4n53): every oracle class of G3 H occurs


G4_H_POSITIVE = {"no-verify": gl.G4_NO_VERIFY[:7], "hooks-path": gl.G4_HOOKS[:8], "git-config-env": gl.G4_CONFIG[:7],
                 "home": tuple(f % "HOME" for f in gl.G4_HOME_FORMS), "decide": gl.G4_DECIDE[:8]}


class G4TextTokenHookGeneratedTest(GeneratedHookCase):
    """G4, H tier (24 calls): each id once per actor (15, decide for the session and the subagents), 6 seeded negatives
    and 3 texts holding two ids; O5 at the hook (exit 2 and exactly the id lines, or exit 0 and nothing)."""

    def test_seeded_hook_calls(self):
        rng = random.Random(gl.GEN_SEED)
        actors = self.actors()
        negatives = [s for s in gl.G4_SPELLINGS if not gl.o5_lines(s, "a1") and "git" not in s]   # no git judgment
        texts = [(gl.g4_text(rng.choice(G4_H_POSITIVE[i]), "echo" if i != "decide" else None, rng.choice(gl.G4_QUOTES),
                             None, None), actor) for i in G4_H_POSITIVE for actor in actors]
        texts += [("echo " + gl.g4_quote(rng.choice(negatives), rng.choice(gl.G4_QUOTES)), actors[k % 3]) for k in range(6)]
        texts += [("echo --no-verify core.hooksPath", actors[0]), ("echo GIT_CONFIG_COUNT=1; export HOME=x", actors[1]),
                  ("python3 -m gates decisions decide X --no-verify", actors[2])]
        bad, start, classes = [], time.time(), set()
        for text, actor in texts:
            lines = gl.o5_lines(text, None if actor[0] == "session at R" else "a1")
            classes.update(k for k in gl.G4_LINES if gl.G4_LINES[k] in lines)   # R5f-3: the classes of the O5 value
            classes.update(() if lines else ("no line",))
            self.check_lines(self.answer(text, actor), (2 if lines else 0, lines), "seed=%d actor=%r text=%r" % (
                gl.GEN_SEED, actor[0], text), bad)
        sys.stderr.write("G4 H tier: %d calls in %.1f s\n" % (len(texts), time.time() - start))
        self.assertEqual(len(texts), 24)
        gl.gen_fail(self, "G4 H", gl.GEN_SEED, bad, len(texts))
        # R5f-3 (F-20261128-4n53): every oracle class of G4 (each of the five lines, and no line) occurs in the calls
        self.assertEqual(classes, set(gl.G4_LINES) | {"no line"})


# Task 3b.2 fix round 4 (review 4: R4-2 to R4-5)
# Hook rows F4-1, F4-2, F4-3 and V1 of the round's input-domain table, through the production hook (tests.hookrun.run_hook);
# every repository and directory is in the test's own mkdtemp sandbox (GitIsolatedTestCase). Expected lines hand-written.
F4_ENV_NAMES = ("GIT_INDEX_FILE", "GIT_DIR", "GIT_WORK_TREE", "GIT_COMMON_DIR", "GIT_OBJECT_DIRECTORY", "LANG", "LC_ALL", "TZ")
F4_ENV_HARMLESS = ("LANG", "LC_ALL", "TZ")
F5_TARGET_LINE = "FAIL hook.bash.target: %s is refused; " + WAY + "\n"   # fix round 5, R5f-2: the line texts by hand
F5_INDEX_LINE = "FAIL hook.bash.index: GIT_INDEX_FILE is refused for a commit; " + WAY + "\n"


class EnvOperandThenOptionHookTest(ActorCase):
    """F4-1 (R4-2, F-20261128-safn; controller decision Q2): ``env NAME=V -i git <sub>`` is judged as git: the hook's answer
    is the answer to the same text without ``-i`` (a write fails closed); for LANG, LC_ALL and TZ a read passes and a
    write of a subagent at cwd R gets the cwd-target line. The operands off the allow-list stay refused."""

    def test_allowed_names_judged_as_git(self):
        # Fix round 5 (R5f-2, F-20261128-ya65): the three actors, and the exact (returncode, stdout, stderr) of the text
        # and of the same text without `-i`, written by hand: a read is not judged (exit 0, nothing); a write gets the
        # operand's target or index line (none for LANG, LC_ALL, TZ), then the actor's cwd-target line (outside() for the
        # subagent bound to W at cwd R, none for the others). Implies round 4's checks (r equal to r0; a harmless write
        # of the subagent at R is (2, "", outside()); a GIT_* write exits 2 with its line).
        for actor in self.actors():
            for name in F4_ENV_NAMES:
                for sub in ("status", "reset --hard"):
                    command, without = "env %s=x -i git %s" % (name, sub), "env %s=x git %s" % (name, sub)
                    line = ("" if name in F4_ENV_HARMLESS else F5_INDEX_LINE if name == "GIT_INDEX_FILE"
                            else F5_TARGET_LINE % name)
                    err = "" if sub == "status" else line + actor[3]
                    want = (2 if err else 0, "", err)
                    with self.subTest(command=command, actor=actor[0]):
                        r, r0 = self.run_actor(command, actor), self.run_actor(without, actor)
                        self.assertEqual((r.returncode, r.stdout, r.stderr), want)
                        self.assertEqual((r0.returncode, r0.stdout, r0.stderr), want)
                        self.assertNotIn("env option", r.stderr)

    def test_operands_off_the_list(self):
        actor = self.actors()[1]
        for name in ("PATH", "GIT_EXEC_PATH", "LD_PRELOAD", "FOO"):
            for form in ("", "-i "):
                with self.subTest(name=name, form=form):
                    r = self.run_actor("env %s=x %sgit reset --hard" % (name, form), actor)
                    self.assertEqual((r.returncode, r.stdout, r.stderr),
                                     (2, "", "FAIL hook.bash.not-git: env operand %s is refused; %s\n" % (name, WAY)
                                      + WLINE % NOT_GIT))
                    self.passes(self.run_actor("env %s=x %sgit status" % (name, form), actor))
        for form in ("", "-i "):   # the non-ASCII operand: the scanner refuses the text, RULE-A's line
            r = self.run_actor("env É=x %sgit reset --hard" % form, actor)
            self.assertEqual((r.returncode, r.stdout, r.stderr), (2, "", WLINE % "character"))
            self.passes(self.run_actor("env É=x %sgit status" % form, actor))

    def test_V1_digits_as_an_env_value(self):   # 4300 and 4301 digits (int() is limited at 4300 from 3.11)
        actor = self.actors()[1]
        for n in (4300, 4301):
            with self.subTest(n=n):
                self.passes(self.run_actor("env LANG=%s -i git status" % ("9" * n), actor))
                r = self.run_actor("env LANG=%s -i git reset --hard" % ("9" * n), actor)
                self.assertEqual((r.returncode, r.stdout, r.stderr), (2, "", self.outside()))


# F4-2 (R4-3, F-20261128-kk36), controller decision Q3 (logged): an alias name with a non-token character is matched as a
# bounded substring (refuse more). git config takes `alias.<subsection>.<key>` (the key part is lowercased) and refuses a
# key with `/`, `=`, `:` or a non-ASCII character without a subsection ('error: invalid key: alias.a/b'), so such a listed
# name is held at the hook as `<name>.x`; `a.b` and `A.B` (held as `A.b`) are held as written.
F4_HOOK_NAMES = ("a.b", "A.B", "a/b.x", "a=b.x", "a:b.x", "é.x", "Ꟁ.x")
F4_HOOK_BOUNDED = ("git @; ls", "echo git @", "ls; git @", "git @.c; ls")
F4_HOOK_NEIGHBOURS = ("git x@; ls", "git @x; ls")


def f4_reason(command):   # the scanner's reason for these forms: the construct at the smallest position
    if command.startswith("ls;"):
        return "operator ;"
    if not command.isascii():
        return "character"
    return NOT_GIT if command.startswith("echo") else "operator ;"


class NonTokenAliasNameHookTest(HookCase):
    def test_each_listed_name(self):
        for name in F4_HOOK_NAMES:
            git(self.R, "config", "alias." + name, "log")
        for name in F4_HOOK_NAMES:
            for tpl in F4_HOOK_BOUNDED + F4_HOOK_NEIGHBOURS:
                command = tpl.replace("@", name)
                with self.subTest(command=command):
                    r = self.B(command, timeout=HOOK_BOUND)
                    if tpl in F4_HOOK_BOUNDED:
                        self.assertEqual((r.returncode, r.stdout, r.stderr), (2, "", WLINE % f4_reason(command)))
                    else:
                        self.passes(r, command)


# F4-3 (R4-5, F-20261128-q4p5): the empty subcommand reached through an alias whose value is `''` (the expansion's one
# word is empty: bashpolicy.is_git_write raises GateError, pre_bash refuses `hook.bash.git`, as test_empty_git_subcommand
# asserts for `git ''`); in text that is not one plain command RULE-A refuses first (the alias name is an indicator).
EMPTY_SUB_LINE = "FAIL hook.bash.git: an empty git subcommand; " + WAY + "\n"
EMPTY_SUB_MEMBERS = (("alias", "git em"), ("alias_and_args", "git em x y"), ("no_pager", "git --no-pager em"),
                     ("dash_C", "git -C <D> em"), ("chain", "git ea"))


class EmptyAliasSubcommandHookTest(HookCase):
    def setUp(self):
        super().setUp()
        git(self.R, "config", "alias.em", "''")
        git(self.R, "config", "alias.ea", "eb")   # a chain whose last value is the empty word
        git(self.R, "config", "alias.eb", "''")
        self.D = os.path.join(self.R, "sub")
        os.mkdir(self.D)

    def member(self, command, plain):
        self.assertTrue(self.D.startswith(self.tmp + os.sep))   # F4-6: the named directory is inside the sandbox
        command = command.replace("<D>", self.D)
        r = self.B(command if plain else command + "; ls", timeout=HOOK_BOUND)
        self.assertEqual((r.returncode, r.stdout, r.stderr), (2, "", EMPTY_SUB_LINE if plain else WLINE % "operator ;"))


def _empty_sub_tests():
    for label, command in EMPTY_SUB_MEMBERS:
        for plain in (True, False):
            def test(self, command=command, plain=plain):
                self.member(command, plain)
            test.__doc__ = "F4-3 %s: %s" % ("plain" if plain else "not plain", command)
            setattr(EmptyAliasSubcommandHookTest, "test_%s_%s" % (label, "plain" if plain else "not_plain"), test)


_empty_sub_tests()


# Task 3b.2 fix round 3 part D: exact-type rows (Q-RS4-1 (A))
class ExactTypesHookTest(HookCase):
    """Row ET34 through the hook. A JSON object always parses to an exact ``dict`` (hookio's ``_pairs``), so a ``dict``
    subclass cannot reach ``pre_bash.handle`` from the hook; a ``null``, list, string or number ``tool_input`` is refused by
    hookio before any handler runs, exit 2 (fail closed). In process (tests/test_bashpolicy.py ExactTypesHandleTest)
    ``handle`` gives the ``hook.bash.input`` line for a subclass, ``None`` and a list."""

    LINE = ("FAIL hook.PreToolUse: hook.input: tool_input must be an object; the strict-delivery hook fails closed; the "
            "human can disable the plugin with /plugin, and !-prefixed commands still run\n")

    def test_exact_types_tool_input_through_the_hook(self):  # ET34
        self.passes(self.B("ls", tool_input={"command": "ls"}))
        for tool_input in (None, [], ["ls"], "ls", 3):
            with self.subTest(tool_input=repr(tool_input)):
                r = hookrun.run_hook("PreToolUse", hookrun.payload("PreToolUse", self.R, tool_input=tool_input), self.env,
                                     FW)
                self.assertEqual((r.returncode, r.stdout, r.stderr), (2, "", self.LINE))

    INPUT_LINE = "FAIL hook.bash.input: command must be a string; " + WAY   # row ET34, ET35 (hand-written from the row)

    def test_input_line_through_the_hook(self):  # ET35: a tool_input object whose command is not a str, the exact line
        for tool_input in ({}, {"command": None}, {"command": 1}, {"command": ["git", "commit"]}, {"command": {}}):
            with self.subTest(tool_input=repr(tool_input)):
                r = self.B("", tool_input=tool_input)
                self.assertEqual((r.returncode, r.stdout, r.stderr), (2, "", self.INPUT_LINE + "\n"))

    def test_input_line_for_a_tool_input_that_is_not_a_dict(self):  # ET34, CV-P168-1 (F-20261209-hpf8)
        # hookio refuses a tool_input that is not an object before any handler runs (the test above), so the line of
        # ``pre_bash.handle`` for such a value is read in process, as tests/test_bashpolicy.py ExactTypesHandleTest does
        from gates.hooks import pre_bash
        from gates.lib import hookio
        raw = {"tool_name": "Bash", "tool_input": {"command": "ls", "description": "d"}, "session_id": "s1", "cwd": self.R}
        c = hookio.context("PreToolUse", raw, {"PATH": os.environ["PATH"]}, githooks.framework_dir())
        self.assertIs(type(c), hookio.HookContext)
        self.assertEqual(pre_bash.handle(c), hookio.Outcome())
        for bad in (None, [], ["ls"], "ls", 3, {"command": "ls"}.items()):
            with self.subTest(tool_input=repr(bad)):
                c.tool_input = bad
                self.assertEqual(pre_bash.handle(c), hookio.Outcome(deny=[self.INPUT_LINE]))


# Task 3b.2 R4-1 (Q-HK6-1 (a)): nested shell -c operands
# F-20261128-pqc4, through the production hook for the three actors (session at R, subagent bound to W at R and at W).
# Owner answer Q-HK6-1 (a): "RULE-A judges each `-c` operand recursively, so a git write inside it is refused as in plain
# text; nothing allowed today becomes allowed." Expected lines written by hand from rows N3, N5-N7, N10 and section 0.
R41_NOT_GIT_LINE = "FAIL hook.bash.not-git: the program is not git; " + WAY + "\n"
R41_COMMIT = "FAIL hook.bash.compound: git commit runs as its own command (%s); " + WAY + "\n"


class R41NestedOperandHookTest(ActorCase):
    def passes_all(self, command):
        for actor in self.actors():
            with self.subTest(command=command, actor=actor[0]):
                self.passes(self.run_actor(command, actor), command)

    def test_N3_record_anchors(self):   # refused with the RULE-A line for every actor, as `bash -c 'git push'` is
        for command in ("bash -c 'git p\"\"ush'", "bash -c 'gi\"\"t push'", 'sh -c "git p\\ush"',
                        "bash -c 'g\\it reset --hard'"):
            self.exact(command, lambda actor: WLINE % NOT_GIT)

    def test_N5_past_the_bound(self):   # D2: a depth-4 text holding one more nested text, no git in it
        self.exact(gl.r41_nest("ls", 5), lambda actor: WLINE % NOT_GIT)

    def test_N6_negatives_unchanged(self):   # exit 0, nothing printed, every actor (as at eaf57c0)
        for command in ("bash -c 'git status'", "bash -c 'git log'", "bash -c 'ls'", "bash -c 'echo p\"\"ush'",
                        "bash -c 'echo git'", "bash script.sh", "wc -c f", "python3 -c x"):
            self.passes_all(command)

    def test_N7_commit_family(self):   # the lines the unsplit nested commit gets today, per actor
        for command in ("bash -c 'git co\"\"mmit -m m'", "bash -c 'gi\"\"t commit -m m'", "bash -c 'git commit -m m'"):
            self.exact(command, lambda actor: actor[3] + R41_NOT_GIT_LINE)
        self.exact("bash -c 'git co\"\"mmit -m m'; ls", lambda actor: R41_COMMIT % "operator ;")

    def test_N10_eval_and_env_split_string(self):
        self.exact("eval 'git p\"\"ush'", lambda actor: WLINE % NOT_GIT)
        self.exact('eval git p""ush', lambda actor: WLINE % "quoting")   # refused today: kept
        self.exact("env -S 'git p\"\"ush'",
                   lambda actor: "FAIL hook.bash.not-git: env option -S is refused; " + WAY + "\n" + WLINE % NOT_GIT)

    def test_unstated_a_and_b(self):   # accepted by controller 9, pinned as they are
        self.exact("bash -c 'gi\"\"t -c a=b push'", lambda actor: WLINE % NOT_GIT)   # (a): no N1 -c line
        git(self.R, "config", "alias.zc", "!bash -c 'git co\"\"mmit -m m'")
        self.exact("git zc", lambda actor: WLINE % NOT_GIT)   # (b): the RULE-A line, not decision R2-2's alias line

    def test_D9_D10_anchors(self):   # controller decisions D9 (ANSI-C nested text), D10 (stdin shell, watch, parallel)
        self.exact("bash -c $'g\\\\it reset --hard'", lambda actor: WLINE % "expansion")
        self.exact("echo 'git p\"\"ush' | bash", lambda actor: WLINE % "operator |")
        self.exact("bash <<< 'git p\"\"ush'", lambda actor: WLINE % "redirection")
        self.exact("watch 'git p\"\"ush'", lambda actor: WLINE % NOT_GIT)
        self.exact("parallel ::: 'git p\"\"ush'", lambda actor: WLINE % NOT_GIT)
        for command in ("echo hi | bash", "ls | sh -c 'wc -l'"):   # today's verdict
            self.passes_all(command)


# Task 3b.2 fix round 6 (hooks stream controller 10): decision D11 (controller 9, 2026-11-29 02:19), "stdin shell after any
# prefix", through the production hook for the three actors. D11: "a simple command in which any word, at any position and
# after any prefix, has a D1 shell basename (`_SHELLS`) or is `$SHELL`/`${SHELL}`, with no `-c`-cluster option and no script
# operand after that word, reads commands from stdin: when the whole text holds a `git` token in any view (nested views
# included), it gets the RULE-A line." Expected lines written by hand from rows S1-S6.
R6_LINE = WLINE % "operator |"


class R6StdinShellHookTest(ActorCase):
    def passes_all(self, command):
        for actor in self.actors():
            with self.subTest(command=command, actor=actor[0]):
                self.passes(self.run_actor(command, actor), command)

    def test_S4_accepted_over_refusal(self):   # "Accepted cost (fail closed)": pinned
        self.exact("git log | grep bash", lambda actor: R6_LINE)

    def test_S4_accepted_over_refusal_option_value(self):
        self.exact("git log | grep -e sh", lambda actor: R6_LINE)

    def test_S5_dash_s(self):
        self.exact("echo 'git p\"\"ush' | nice bash -s", lambda actor: R6_LINE)

    def test_S5_option_with_a_value(self):
        self.exact("git log | nice bash -o pipefail", lambda actor: R6_LINE)

    def test_S5_rcfile(self):
        self.exact("printf 'git p\\x75sh' | nice bash --rcfile f", lambda actor: R6_LINE)

    def test_S6_nested_view_pipe(self):
        self.exact("bash -c 'echo \"git p\\\"\\\"ush\" | nice sh'", lambda actor: WLINE % NOT_GIT)

    def test_S6_eval_operand(self):
        self.exact("eval 'echo git | timeout 5 bash'", lambda actor: WLINE % NOT_GIT)

    def test_S3_no_git_token(self):   # the negatives: exit 0, nothing printed, as at 8db0305
        self.passes_all("echo hi | nice bash")

    def test_S3_nice_script(self):
        self.passes_all("nice bash script.sh")

    def test_S3_timeout_script(self):
        self.passes_all("timeout 5 bash script.sh")

    def test_S3_dash_c_operand(self):
        self.passes_all("ls | nice sh -c 'wc -l'")

    def test_S3_script(self):
        self.passes_all("bash script.sh")

    def test_S3_no_prefix_no_git(self):
        self.passes_all("echo hi | bash")

    def test_V1_digits(self):
        for n in (4300, 4301):
            self.exact("echo 'git log' | nice -n %s bash" % ("9" * n), lambda actor: R6_LINE)
            self.passes_all("echo 'git log' | nice -n %s bash script.sh" % ("9" * n))

    def test_V1_code_point(self):   # U+A7C0: category Cn on 3.9, Lu on 3.13; the same verdict on both
        cp = "Ꟁ"
        self.exact("echo 'git log' | /usr/b%sin/bash" % cp, lambda actor: R6_LINE)
        self.exact("echo 'git log' | nice -n %s bash" % cp, lambda actor: R6_LINE)
        self.passes_all("echo 'git log' | b%ssh" % cp)


# Task 3b.2 fix round 7a (hooks stream controller 11): U-1 (F-20261129-yfwb) and U-2 (F-20261129-kdtx) through the production
# hook for the three actors. U-1: a stdin shell fed a text whose `git` token is split inside its quotes is refused with the
# RULE-A line (decisions D10/D11, "text a shell reads"). U-2: after a stdin shell, a file-descriptor redirection and a word that
# only expands at run time are no script operand. Expected lines are written by hand.
class R7StdinShellHookTest(ActorCase):
    def passes_all(self, command):
        for actor in self.actors():
            with self.subTest(command=command, actor=actor[0]):
                self.passes(self.run_actor(command, actor), command)

    def test_U1_echo_split_in_single_quotes(self):
        self.exact("echo 'gi\"\"t push' | bash", lambda actor: R6_LINE)

    def test_U1_printf_backslash_split(self):
        self.exact("printf 'g\\it reset --hard' | sh", lambda actor: R6_LINE)

    def test_U1_here_string(self):
        self.exact("bash <<< 'gi\"\"t push'", lambda actor: WLINE % "redirection")

    def test_U1_after_a_prefix(self):
        self.exact("echo 'gi\"\"t push' | nice bash", lambda actor: R6_LINE)

    def test_U1_negatives(self):   # no `git` token after quote removal: exit 0, nothing printed
        self.passes_all("echo 'digit push' | bash")
        self.passes_all("echo 'gi\"\"thub' | bash")

    def test_U2_fd_redirection_to_a_stream(self):
        self.exact("echo 'git p\"\"ush' | bash 2>&1", lambda actor: R6_LINE)

    def test_U2_fd_redirection_to_a_file_after_a_prefix_and_option(self):
        self.exact("git log | nice bash -x 2>/dev/null", lambda actor: R6_LINE)

    def test_U2_expansion_word(self):
        self.exact("echo 'git p\"\"ush' | bash $x", lambda actor: R6_LINE)

    def test_U2_negatives(self):   # a real script operand before the redirection keeps its verdict
        self.passes_all("echo 'git p\"\"ush' | bash x 2>&1")
        self.passes_all("echo hi | bash 2>&1")


def _r6_prefix_test(prefix):
    def test(self):
        c_line = C_LINE if "-c" in prefix else ""
        for x, shell in zip(gl.R6_XS * 2, ("bash",) * 3 + ("sh",) * 3):   # the three feeding texts, bash and sh
            self.exact("%s | %s %s" % (x, prefix, shell), lambda actor: c_line + R6_LINE)
    return test


for _name, _prefix in gl.R6_PREFIXES:   # S1: one test per prefix of the class (three actors each)
    setattr(R6StdinShellHookTest, "test_S1_" + _name, _r6_prefix_test(_prefix))


# ---- Task 3b.3 part 1 (implementer, hooks stream controller 10): the push, base-checked-out and base-update lists through
# the production hook. Expected stderr is hand-written from the table rows. Part 2 (generators H1-H8) appends after this block.
H_BASE = "FAIL hook.bash.base.push: main is protected; open a pull request\n"
H_SRC = "FAIL hook.bash.push-source: push another branch from a checkout of it\n"
H_OUT = "FAIL hook.bash.base.checked-out: main is checked out; work on a branch and open a pull request\n"
H_UPD = "FAIL hook.bash.base.update: main is protected; do not move it locally, merge a pull request\n"


class Lists3b3HookTest(ActorCase):
    def stderr_of(self, command, cwd=None, agent=None):
        r = self.B(command, cwd=cwd, agent=agent, timeout=HOOK_BOUND)
        return r.returncode, r.stdout, r.stderr

    def test_push_to_the_base_refused_before_the_gates(self):   # PR1-PR6, PG8, PG15: every actor, the gates never run
        for command, want in (("git push origin HEAD:main", H_BASE), ("git push origin main", H_BASE + H_SRC),
                              ("git push --all", H_BASE), ("git push origin :main", H_BASE),
                              ("git push origin 'refs/heads/*:refs/heads/*'", H_BASE)):
            with self.subTest(command=command):
                self.assertEqual(self.stderr_of(command), (2, "", want))
                self.assertFalse(self.gates_ran())
        git(self.R, "checkout", "-q", "main")   # PR18, PL1, BC1: the base checked out
        self.assertEqual(self.stderr_of("git push origin HEAD"), (2, "", H_BASE))
        self.assertEqual(self.stderr_of("git push"), (2, "", H_BASE))
        self.assertEqual(self.stderr_of("git commit -m m"), (2, "", H_OUT))
        self.assertEqual(self.stderr_of("git pull --ff-only"), (0, "", ""))

    def test_feature_push_runs_the_gates_when_hooks_missing_not_when_healthy(self):   # PR16, PG1, PG2, PG4, PG16
        # `pre_push_result` runs the gates of `run_all` (not `commands.test`), so a tracked change is the observable: the
        # `githook.dirty` line appears only when the hook runs them itself (hooks missing), never when git's own pre-push will.
        self.assertEqual(self.stderr_of("git push origin feat"), (0, "", ""))   # clean tree, hooks missing: gates pass
        self.dirty()
        dirty = "FAIL hook.bash.gates: githook.dirty: a.txt: tracked file has a change; commit it before pushing\n"
        self.assertEqual(self.stderr_of("git push origin feat"), (2, "", dirty))
        self.assertEqual(githooks.install(self.R, FW), [])
        self.assertEqual(self.stderr_of("git push origin feat"), (0, "", ""))   # healthy: git's own pre-push hook runs them
        os.unlink(os.path.join(self.R, ".git", "hooks", "pre-commit"))   # only pre-commit bad: no gate run for a push
        self.assertEqual(self.stderr_of("git push origin feat"), (0, "", ""))
        os.unlink(os.path.join(self.R, ".git", "hooks", "pre-push"))   # pre-push missing again: the gates run
        self.assertEqual(self.stderr_of("git push origin feat"), (2, "", dirty))

    def test_push_other_source_and_dirty_tree(self):   # PG8, PG16
        self.assertEqual(self.stderr_of("git push origin other:x"), (2, "", H_SRC))
        self.dirty()
        r = self.B("git push origin feat")
        self.refused(r, "gates")
        self.assertIn("FAIL hook.bash.gates: githook.dirty: a.txt: tracked file has a change; commit it before pushing", r.stderr)

    def test_base_update_from_a_feature_branch(self):   # BU1-BU7, GP4, GP5
        for command in ("git branch -f main x", "git checkout -B main", "git switch -C main", "git update-ref refs/heads/main x",
                        "git fetch origin main:main", "git rebase feat main", "git symbolic-ref refs/heads/main refs/heads/feat"):
            with self.subTest(command=command):
                code, out, err = self.stderr_of(command)
                self.assertEqual((code, out), (2, ""))
                self.assertIn(H_UPD, err)
        for command in ("git branch -f feature x", "git fetch origin", "git fetch origin main:refs/remotes/origin/main"):
            self.assertEqual(self.stderr_of(command), (0, "", ""), command)

    def test_not_reached_is_the_one_compound_line(self):   # NP1, PU3, PU4, GP6: the line once, no list line
        for command, reason in (("git push origin main; ls", "operator ;"), ("echo git push origin main", NOT_GIT),
                                ("git push origin 'HEAD:ma''in'", "quoting"), ("git fetch origin main:main; ls", "operator ;"),
                                ("git status && git reset --hard", "operator &&"), ("sh -c 'git push origin x'", NOT_GIT)):
            with self.subTest(command=command):
                self.exact(command, lambda actor, reason=reason: WLINE % reason)
        for command in ("g push origin main", "git ${P}ush origin main", "git mypush origin main", "echo push"):   # LM7, LM8
            self.same_as_today(command, write=False)

    def test_index_line_names_the_push(self):   # UF-A, D9
        r = self.B("GIT_INDEX_FILE=x git push origin feat")
        self.assertEqual(r.returncode, 2)
        self.assertIn("FAIL hook.bash.index: GIT_INDEX_FILE is refused for a git push; " + WAY, r.stderr)
        self.assertNotIn("for a commit", r.stderr)

    def test_subagent_target_refused_has_no_list_line(self):   # PU7: the target line stands alone
        r = self.B("git push origin HEAD:main", agent=self.agent(self.W))
        self.assertEqual(r.stderr, self.outside())


# ---- Task 3b.3 part 1a, second block (implementer, continuation): the th rows the first block left without a test.
BANGH = "the human can run the command with the ! prefix"
H_NOVERIFY = "FAIL hook.bash.bypass.no-verify: --no-verify and its abbreviations are refused; " + BANGH + "\n"
H_DIRTY = "FAIL hook.bash.gates: githook.dirty: a.txt: tracked file has a change; commit it before pushing\n"


class Rows3b3HookTest(ActorCase):
    def stderr_of(self, command, cwd=None, agent=None, env=None):
        r = self.B(command, cwd=cwd, agent=agent, env=env, timeout=HOOK_BOUND)
        return r.returncode, r.stdout, r.stderr

    def commit_base(self, root, base):   # the config of `root` names another base, committed so the tree stays clean
        cfg = dict(minimal_config())
        cfg["base_branch"] = base
        git(self.R, "branch", base, "main")   # the gates read the merge base against it
        write(os.path.join(root, ".strict-delivery", "config.yml"), emit(cfg))
        git(root, "add", "-A")
        git(root, "commit", "-q", "-m", "base")

    def test_global_options_and_assignments(self):   # PU6, PU8, PU9 (Ruling R3-4), UF-A with a dirty tree (N141)
        for command in ("git --no-pager push origin feat", "git -P push origin feat", "/usr/bin/git push origin feat",
                        "env -i git push origin feat"):
            self.assertEqual(self.stderr_of(command), (0, "", ""), command)   # PU5, PU6
        way = "; " + WAY + "\n"
        self.assertEqual(self.stderr_of("git -c a=b push origin feat"),
                         (2, "", "FAIL hook.bash.global-option.-c: git option -c before the subcommand is refused" + way))
        self.assertEqual(self.stderr_of("git --git-dir=x push origin feat"),
                         (2, "", "FAIL hook.bash.global-option.--git-dir: git option --git-dir before the subcommand is refused" + way))
        self.assertEqual(self.stderr_of("GIT_DIR=x git push origin y"),
                         (2, "", "FAIL hook.bash.target: GIT_DIR is refused" + way + H_SRC))
        self.assertEqual(self.stderr_of("env GIT_DIR=x git push"), (2, "", "FAIL hook.bash.target: GIT_DIR is refused" + way))
        self.dirty()   # N141: a line before the gates (the index line) means no gate run, so no dirty line
        self.assertEqual(self.stderr_of("GIT_INDEX_FILE=x git push origin feat"),
                         (2, "", "FAIL hook.bash.index: GIT_INDEX_FILE is refused for a git push" + way))
        self.assertEqual(self.stderr_of("git push origin feat")[2], H_DIRTY)   # the same push without the assignment runs them

    def test_inherited_env_push(self):   # PU9
        env = dict(self.env, GIT_DIR=os.path.join(self.R, ".git"))
        self.assertEqual(self.stderr_of("git push origin feat", env=env),
                         (2, "", "FAIL hook.bash.target: the hook inherited GIT_DIR; " + WAY + "\n"))
        self.assertEqual(self.stderr_of("ls", env=env), (0, "", ""))

    def test_bypass_words_with_push(self):   # PU10, WH1, WH4
        self.assertEqual(self.stderr_of("git push --no-verify origin feat"), (2, "", H_NOVERIFY))
        self.assertEqual(self.stderr_of("git push --no-verif origin feat"), (2, "", H_NOVERIFY))
        self.assertEqual(self.stderr_of("git push --no-verify origin main"), (2, "", H_NOVERIFY + H_BASE + H_SRC))   # WH1: text, push
        git(self.R, "checkout", "-q", "main")
        self.assertEqual(self.stderr_of("git commit --no-verify -m m"), (2, "", H_NOVERIFY + H_OUT))   # text, commit, base
        self.assertEqual(self.stderr_of("git push --no-verify origin main"), (2, "", H_NOVERIFY + H_BASE))
        git(self.R, "checkout", "-q", "feat")
        write(os.path.join(self.R, ".strict-delivery", "config.yml"), "x: [")   # WH4: the bypass line stands without a config
        want = ("FAIL hook.bash.config: .strict-delivery/config.yml: unterminated flow sequence (line 1); no push runs until "
                "the config loads; fix the config file, or " + BANGH + "\n")
        self.assertEqual(self.stderr_of("git push --no-verify origin feat"), (2, "", H_NOVERIFY + want))
        self.assertEqual(self.stderr_of("git push origin main"), (2, "", want))   # Q8 (a): the config line alone
        self.assertEqual(self.stderr_of("git status"), (0, "", ""))

    def test_dry_run(self):   # PU11, PG20 (Q7 (a)): the same checks and gates as the push
        self.assertEqual(self.stderr_of("git push -n origin feat"), (0, "", ""))
        self.assertEqual(self.stderr_of("git push -n origin main"), (2, "", H_BASE + H_SRC))
        self.assertEqual(self.stderr_of("git push -fn origin x"), (2, "", H_SRC))
        self.dirty()
        self.assertEqual(self.stderr_of("git push -n origin feat"), (2, "", H_DIRTY))
        self.assertEqual(githooks.install(self.R, FW), [])
        self.assertEqual(self.stderr_of("git push -n origin feat"), (0, "", ""))   # healthy hooks: git's own hook runs on -n too

    def test_target_checks_for_a_push(self):   # PU7, PG17
        W, W2 = self.W, self.worktree("W2", "-b", "wb2")
        agent = self.agent(W)
        self.same_as_today("git push origin HEAD")   # the session at R, the subagent at R (cwd-target line), the subagent at W
        self.assertEqual(self.stderr_of("git -C %s push origin HEAD" % W, agent=agent), (0, "", ""))
        self.assertEqual(self.stderr_of("cd %s && git push origin HEAD" % W, agent=agent), (0, "", ""))
        for command in ("git -C %s push origin x" % W2, "git -C %s push origin x" % self.tmp):
            r = self.B(command, agent=agent)
            self.refused(r, "target", absent=("base.push", "push-source", "gates"))
        r = self.B("git -C %s push origin HEAD" % W, cwd=W, agent=self.agent(W, record=False))
        self.refused(r, "target", absent=("base.push",))
        self.assertIn("this agent has no bound worktree (", r.stderr)
        self.refused(self.B("git -C %s push origin HEAD" % W), "target")   # the session may not push from another worktree
        self.dirty(W)   # PG17: the gates read the target's tree (R is clean)
        self.assertEqual(self.stderr_of("git -C %s push origin HEAD" % W, agent=agent), (2, "", H_DIRTY))
        self.assertEqual(self.stderr_of("git push origin HEAD", cwd=W, agent=agent), (2, "", H_DIRTY))

    def test_push_uses_target_base(self):   # PU15
        self.commit_base(self.W, "trunk")
        agent = self.agent(self.W)
        # Task 3b.3 part 1b: the agent is recorded on `wb`, so `main` is no longer unlisted: the ref line (not base.push) stands
        self.assertEqual(self.stderr_of("git -C %s push origin HEAD:main" % self.W, agent=agent), (2, "", ref_line("wb")))
        self.assertEqual(self.stderr_of("git -C %s push origin HEAD:trunk" % self.W, agent=agent),
                         (2, "", "FAIL hook.bash.base.push: trunk is protected; open a pull request\n" + ref_line("wb")))
        self.assertEqual(self.stderr_of("git push origin HEAD:main"), (2, "", H_BASE))   # cwd R: its own base

    def test_base_update_uses_target_base(self):   # N16: `-C` names the repository the base is read from
        self.commit_base(self.W, "trunk")
        trunk = "FAIL hook.bash.base.update: trunk is protected; do not move it locally, merge a pull request\n"
        self.assertEqual(self.stderr_of("git -C %s fetch origin trunk:trunk" % self.W), (2, "", trunk))
        self.assertEqual(self.stderr_of("git -C %s fetch origin main:main" % self.W), (0, "", ""))
        self.assertEqual(self.stderr_of("git fetch origin main:main"), (2, "", H_UPD))

    def test_hooks_missing_foreign_stale_unreadable(self):   # PG3, PG5: the gates run (the dirty line is their observable)
        self.dirty()
        hook = os.path.join(self.R, ".git", "hooks", "pre-push")
        self.assertEqual(githooks.install(self.R, FW), [])
        self.assertEqual(self.stderr_of("git push origin feat"), (0, "", ""))   # healthy: git's own pre-push hook runs them
        with open(hook, "a", encoding="utf-8") as fh:
            fh.write("# edited\n")   # stale: own header, other bytes
        self.assertEqual(self.stderr_of("git push origin feat"), (2, "", H_DIRTY))
        self.assertEqual(githooks.install(self.R, FW), [])
        os.chmod(hook, 0o644)   # stale: other mode
        self.assertEqual(self.stderr_of("git push origin feat"), (2, "", H_DIRTY))
        os.unlink(hook)
        write(hook, "#!/bin/sh\nexit 0\n")   # foreign: no framework header
        os.chmod(hook, 0o755)
        self.assertEqual(self.stderr_of("git push origin feat"), (2, "", H_DIRTY))
        os.unlink(hook)
        self.assertEqual(githooks.install(self.R, FW), [])
        env = self.failing_git_env('*"rev-parse --git-path hooks"*) echo boom >&2; exit 3 ;;')   # PG5: status raises
        self.assertEqual(self.stderr_of("git push origin feat", env=env), (2, "", H_DIRTY))

    def test_source_check_with_healthy_hooks(self):   # PG19
        self.assertEqual(githooks.install(self.R, FW), [])
        self.assertEqual(self.stderr_of("git push origin other:x"), (2, "", H_SRC))
        self.assertEqual(self.stderr_of("git push origin nosuch:x"), (2, "", H_SRC))

    def test_detached_head_push(self):   # PG10, PR19
        git(self.R, "checkout", "-q", "--detach")
        self.assertEqual(self.stderr_of("git push origin HEAD:feat"), (0, "", ""))
        self.assertEqual(self.stderr_of("git push origin HEAD"),
                         (2, "", "FAIL hook.bash.base.push: HEAD is detached; name the destination; " + WAY + "\n"))

    def test_not_listed_words_pass_without_a_config_read(self):   # WH2, WH6: a failing config read refuses only its words
        env = self.failing_git_env('*"branch.feat.merge"*) echo boom >&2; exit 4 ;;')
        for command in ("ls", "git status", "git log", "git push origin feat", "gh pr view 7", "gh auth status"):
            self.assertEqual(self.stderr_of(command, env=env), (0, "", ""), command)
        self.assertEqual(self.stderr_of("git push", env=env),
                         (2, "", "FAIL hook.bash.base.push: git config --get failed (exit 4); " + WAY + "\n"))

    def test_one_compound_line_for_a_non_plain_push_and_commit(self):   # WH3
        # the text names a commit, so 3b.2's own line (one line, the commit's) stands; no push, base or gate line follows it
        self.exact("git push origin main && git commit -m m",
                   lambda actor: "FAIL hook.bash.compound: git commit runs as its own command (operator &&); " + WAY + "\n")

    def test_agent_vs_session(self):   # WH8: the push, base and base-update lists do not depend on who asks
        agent = self.agent(self.W)
        for command, want in (("git push origin HEAD:main", H_BASE), ("git branch -f main x", H_UPD)):
            with self.subTest(command=command):
                self.assertEqual(self.stderr_of(command), (2, "", want))
                # Task 3b.3 part 1b: the bound agent (recorded `wb`) also gets the ref line, after the list's own (WH1)
                self.assertEqual(self.stderr_of(command, cwd=self.W, agent=agent), (2, "", want + ref_line("wb")))
        for command in ("git branch -f feature x", "git push origin HEAD:other"):
            self.assertEqual(self.stderr_of(command)[0], 0, command)
            self.assertEqual(self.stderr_of(command, cwd=self.W, agent=agent), (2, "", ref_line("wb")), command)

    def snapshot(self, root):
        seen = {}
        for top, _dirs, names in os.walk(root):
            for name in names:
                path = os.path.join(top, name)
                if os.path.islink(path):
                    seen[path] = os.readlink(path)
                else:
                    with open(path, "rb") as fh:
                        seen[path] = fh.read()
        return seen

    def test_listed_commands_leave_the_repository_as_it_was(self):   # WH9 (no oracle pattern of the helpers fixture)
        before = self.snapshot(self.R)
        for command in ("git push origin feat", "git push origin main", "git push origin HEAD:main", "git push",
                        "git branch -f main x", "git fetch origin main:main", "git status", "ls", "git push -n origin feat"):
            self.stderr_of(command)
        self.assertEqual(self.snapshot(self.R), before)
        self.assertEqual(git(self.R, "status", "--porcelain", "--untracked-files=all"), "")

    def test_limit_git_alias_passes(self):   # LM8, LM9 (Q-HK4-1 (a)): a pre-session shell alias of git is not recognised
        for command in ("g push origin main", "g pull --ff-only"):
            self.same_as_today(command, write=False)
        self.assertEqual(self.stderr_of("g -C %s push origin main" % self.R, agent=self.agent(self.W)), (0, "", ""))

    def test_hardening_push_symlink_target(self):   # HR1
        W2 = self.worktree("W2", "-b", "wb2")
        good, bad, dangling = (os.path.join(self.tmp, n) for n in ("good", "bad", "dangling"))
        os.symlink(self.W, good)
        os.symlink(W2, bad)
        os.symlink(os.path.join(self.tmp, "gone"), dangling)
        agent = self.agent(self.W)
        self.assertEqual(self.stderr_of("git -C %s push origin HEAD:main" % good, agent=agent), (2, "", H_BASE + ref_line("wb")))
        for link in (bad, dangling):
            r = self.B("git -C %s push origin HEAD:main" % link, agent=agent)
            self.refused(r, "target", absent=("base.push",))

    def test_hardening_push_target_kinds(self):   # HR2
        os.mkdir(os.path.join(self.W, "sub"))
        agent = self.agent(self.W)
        self.assertEqual(self.stderr_of("git -C %s/sub push origin HEAD:main" % self.W, agent=agent), (2, "", H_BASE + ref_line("wb")))
        for path in ("%s/.git" % self.W, "%s/missing" % self.W, "''"):
            r = self.B("git -C %s push origin HEAD:main" % path, agent=agent)
            self.refused(r, "target", absent=("base.push",))

    def test_hardening_push_fifo(self):   # HR3
        agent = self.agent(self.W)
        fifo = os.path.join(self.tmp, "fifo")
        os.mkfifo(fifo)
        for command in ("git -C %s push origin HEAD:main" % fifo, "git -C /dev/null push origin HEAD:main"):
            start = cpu_seconds()
            self.refused(self.B(command, agent=agent, timeout=30), "target", absent=("base.push",))
            self.assertLess(cpu_seconds() - start, 5, command)
        os.rename(os.path.join(self.R, ".strict-delivery", "config.yml"), os.path.join(self.tmp, "config.moved"))
        os.mkfifo(os.path.join(self.R, ".strict-delivery", "config.yml"))   # a config that is a FIFO: cfg_error, Q8 (a)
        start = cpu_seconds()
        r = self.B("git push origin feat", timeout=30)
        self.assertLess(cpu_seconds() - start, 5)
        self.assertEqual((r.returncode, r.stderr),
                         (2, "FAIL hook.bash.config: .strict-delivery/config.yml: cannot read file (not a regular file); "
                             "no push runs until the config loads; fix the config file, or " + BANGH + "\n"))

    def test_hardening_push_parent_symlink_and_swap(self):   # HR4: the verdict follows the state at check time
        link = os.path.join(self.tmp, "parentlink")
        os.symlink(self.work, link)
        agent = self.agent(self.W)
        self.assertEqual(self.stderr_of("git -C %s/W push origin HEAD:main" % link, agent=agent), (2, "", H_BASE + ref_line("wb")))
        swap = os.path.join(self.tmp, "swap")
        os.symlink(self.W, swap)
        self.assertEqual(self.stderr_of("git -C %s push origin HEAD:main" % swap, agent=agent), (2, "", H_BASE + ref_line("wb")))
        os.symlink(self.R, swap + ".new")
        os.replace(swap + ".new", swap)
        self.refused(self.B("git -C %s push origin HEAD:main" % swap, agent=agent), "target", absent=("base.push",))
        self.assertEqual(self.stderr_of("git push"), (0, "", ""))   # a refspec-less push reads the config at check time
        git(self.R, "config", "branch.feat.merge", "refs/heads/main")
        self.assertEqual(self.stderr_of("git push"), (2, "", H_BASE))
        git(self.R, "config", "branch.feat.merge", "refs/heads/feat")
        self.assertEqual(self.stderr_of("git push"), (0, "", ""))

    def test_hardening_push_nested_worktree_and_equal_paths(self):   # HR5
        nested = os.path.join(self.R, "nested")
        git(self.R, "worktree", "add", "-q", "-b", "nb", nested)
        agent = self.agent(nested)
        self.assertEqual(self.stderr_of("git -C %s push origin HEAD:main" % nested, cwd=nested, agent=agent),
                         (2, "", H_BASE + ref_line("nb")))
        self.assertEqual(self.stderr_of("git push origin HEAD", cwd=nested, agent=agent), (0, "", ""))   # its own branch nb
        self.assertEqual(self.stderr_of("git push origin nb", cwd=nested, agent=agent), (0, "", ""))
        top = self.agent(self.R)
        self.assertEqual(self.stderr_of("git -C %s push origin HEAD:main" % self.R, agent=top), (2, "", H_BASE + ref_line("feat")))
        self.assertEqual(self.stderr_of("git -C %s push origin HEAD:main" % self.R), (2, "", H_BASE))   # the same as the plain form

    def test_hardening_push_outside_root(self):   # HR7
        X = os.path.join(self.work, "X")
        os.mkdir(X)
        make_repo(X)
        agent = self.agent(self.W)
        for target in (X, "/", self.tmp, os.path.join(self.tmp, "nowhere")):
            with self.subTest(target=target):
                self.refused(self.B("git -C %s push origin HEAD:main" % target, agent=agent), "target",
                             absent=("base.push",))
                self.refused(self.B("git -C %s pull" % target, agent=agent), "target")

    def test_digits_in_config(self):   # V1e: 4301 digits where the config holds an integer: cfg_error, on both interpreters
        write(os.path.join(self.R, ".strict-delivery", "config.yml"),
              "schema: config/2\nframework_version: 0.0.0\nprofile: strict\nbase_branch: %s\n" % ("1" * 4301))
        self.assertEqual(self.stderr_of("git push origin feat"),
                         (2, "", "FAIL hook.bash.config: .strict-delivery/config.yml: integer too large (line 4); no push runs "
                                 "until the config loads; fix the config file, or " + BANGH + "\n"))

    def test_raising_stand_in_in_the_gated_push(self):   # V3: a BaseException (BaseExceptionGroup on 3.11+) in the push gates
        import builtins
        import io
        from unittest import mock
        from gates import hook

        class Stand(BaseException):
            pass
        raisers = [Stand("stand-in")]
        group = getattr(builtins, "BaseExceptionGroup", None)
        if group is not None:
            raisers.append(group("g", [KeyboardInterrupt()]))
        data = json.dumps(hookrun.payload("PreToolUse", self.R, tool_input={"command": "git push origin feat", "description": "d"}))
        for exc in raisers:
            with self.subTest(exc=type(exc).__name__):
                out, err = io.StringIO(), io.StringIO()
                stdin = mock.Mock()
                stdin.buffer = io.BytesIO(data.encode("utf-8"))
                with mock.patch.object(githooks, "pre_push_result", side_effect=exc), \
                        mock.patch.dict(os.environ, {"CLAUDE_PLUGIN_DATA": self.plugin}), \
                        mock.patch("sys.stdin", stdin), mock.patch("sys.stdout", out), mock.patch("sys.stderr", err):
                    code = hook.main(["PreToolUse"])
                self.assertEqual((code, out.getvalue()), (2, ""))
                self.assertRegex(err.getvalue(), r"^FAIL hook\.PreToolUse: ")

    def test_git_behaviour_pins(self):   # V5, PR24, PG20: the git behaviour the lists rely on, measured with git 2.50.1
        bare = os.path.join(self.tmp, "O.git")
        git(self.tmp, "init", "-q", "--bare", "-b", "main", bare)
        git(self.R, "remote", "add", "origin", bare)
        git(self.R, "push", "-q", "origin", "HEAD:refs/heads/main")
        out = git(self.R, "push", "-n", "--porcelain", "origin", "HEAD:heads/main", check=False)   # PR24: DWIM completes `heads/`
        self.assertIn("refs/heads/main", out)
        log = os.path.join(self.tmp, "pre-push.log")
        write(os.path.join(self.R, ".git", "hooks", "pre-push"), "#!/bin/sh\ncat > %s\nexit 0\n" % log)
        os.chmod(os.path.join(self.R, ".git", "hooks", "pre-push"), 0o755)
        git(self.R, "push", "-n", "origin", "HEAD:refs/heads/zz")   # PG20: git runs the pre-push hook on a dry run too
        with open(log, encoding="utf-8") as fh:
            fields = fh.read().split()
        self.assertEqual((fields[0], fields[2]), ("HEAD", "refs/heads/zz"))


# ---- Task 3b.3 part 1b: the bound agent's ref list through the hook (rows RF1-RF34 as anchors, WH1, WH8, NP1, HR, PC1)
def ref_line(branch):
    return "FAIL hook.bash.ref: this agent works only on %s; %s\n" % (branch, WAY)


REF_NONE = "FAIL hook.bash.ref: this agent works only on its recorded branch, and none is recorded; %s\n" % WAY


class RefHookTest(HookCase):
    """``W`` is a worktree on ``p/s/g``; the agent ``a1`` is bound to it with a record of the branch ``rec``."""

    def setUp(self):
        super().setUp()
        self.W = self.worktree("W", "-b", "p/s/g")

    def ragent(self, worktree, rec, role="implementer"):
        fields = self.agent(worktree, record=False)
        if rec is not None:
            with session.locked(self.env, "sess-1") as st:
                session.add_dispatch(st, session.prompt_sha("brief %d" % self.nproj), role, 1, "session", worktree, rec)
        fields["agent_type"] = role
        return fields

    def lines(self, r):
        """The whole stderr of a hook call as a list of lines (B7: the tests compare it with the row's lines, not by containment)."""
        return r.stderr.splitlines()

    def run_in(self, command, cwd, agent):
        return self.B(command, cwd=cwd, agent=agent, timeout=HOOK_BOUND)

    def test_rf1_session_not_limited(self):   # RF1, WH8
        for command in ("git tag v1", "git switch x", "git branch -f other HEAD", "git update-ref refs/heads/x HEAD",
                        "git worktree add ../x", "git fetch origin a:b"):
            with self.subTest(command):
                self.assertNotIn("hook.bash.ref", self.B(command, timeout=HOOK_BOUND).stderr)

    def test_rf2_own_branch_passes_the_list(self):   # RF2
        agent = self.ragent(self.W, "p/s/g")
        for command in ("git commit -m m", "git merge x", "git reset --hard", "git push origin HEAD:p/s/g", "git push origin p/s/g",
                        "git switch p/s/g", "git checkout -- a.txt", "git branch", "git fetch origin", "git status"):
            with self.subTest(command):
                self.assertEqual(self.lines(self.run_in(command, self.W, agent)), [])

    def test_rf3_switched_away_refused_and_commit_after_switch_refused(self):   # RF3 (plan Step 1, F-B3p-20)
        git(self.R, "branch", "other")
        git(self.W, "switch", "-q", "other")
        agent = self.ragent(self.W, "p/s/g")
        for command in ("git commit -m m", "git merge x", "git reset --hard", "git push origin HEAD", "git tag v1"):
            with self.subTest(command):
                r = self.run_in(command, self.W, agent)
                self.refused(r, "ref")
                self.assertIn(ref_line("p/s/g"), r.stderr)
        self.assertNotIn("hook.bash.ref", self.run_in("git status", self.W, agent).stderr)

    def test_rf4_rf7_empty_and_missing_record(self):   # RF4, RF7
        r = self.run_in("git commit -m m", self.W, self.ragent(self.W, ""))
        self.assertEqual(self.lines(r), [REF_NONE.rstrip("\n")])
        r = self.run_in("git commit -m m", self.W, self.ragent(self.W, None))   # no record: the target step refuses first
        self.refused(r, "target", absent=("ref",))
        r = self.run_in("git fetch origin a:b", self.W, self.ragent(self.W, None))
        self.assertEqual(self.lines(r), [REF_NONE.rstrip("\n")])

    def test_rf5_detached_bound_worktree(self):   # RF5
        git(self.W, "checkout", "-q", "--detach")
        agent = self.ragent(self.W, "p/s/g")
        detached = "FAIL hook.bash.base.push: HEAD is detached; name the destination; " + WAY   # a push of HEAD names no branch
        for command, want in (("git commit -m m", []), ("git push origin HEAD", [detached]), ("git push origin HEAD:p/s/g", [])):
            with self.subTest(command):
                self.assertEqual(self.lines(self.run_in(command, self.W, agent)), want + [ref_line("p/s/g").rstrip("\n")])

    def test_rf9_to_rf22_refused_forms(self):   # RF9-RF10, RF13, RF17, RF21-RF23 through the hook
        agent = self.ragent(self.W, "p/s/g")
        for command in ("git switch p/s2/g", "git checkout -b x", "git branch new", "git branch -D other", "git tag v1",
                        "git update-ref refs/heads/x HEAD", "git fetch origin a:b", "git push origin HEAD:p/s2/g",
                        "git push origin HEAD:refs/tags/v1", "git worktree add ../x", "git rebase main other"):
            with self.subTest(command):
                r = self.run_in(command, self.W, agent)
                self.refused(r, "ref")
                upd = ["FAIL hook.bash.base.update: main is protected; do not move it locally, merge a pull request"] if command == "git rebase main other" else []
                self.assertEqual(self.lines(r), upd + [ref_line("p/s/g").rstrip("\n")])

    def test_rf19_refspec_less_push(self):   # RF19
        agent = self.ragent(self.W, "p/s/g")
        git(self.W, "config", "branch.p/s/g.merge", "refs/heads/p/s2/g")
        self.assertEqual(self.lines(self.run_in("git push", self.W, agent)), [ref_line("p/s/g").rstrip("\n")])
        git(self.W, "config", "branch.p/s/g.merge", "refs/heads/p/s/g")
        self.assertEqual(self.lines(self.run_in("git push", self.W, agent)), [])

    def test_rf24_rf26_group_branch(self):   # RF24-RF26, RF29
        sw = self.worktree("SW", "-b", "p/s/main")
        agent = self.ragent(sw, "p/s/main", "stream_controller")
        for command in ("git worktree add -b p/s/g2 ../g2", "git worktree add -b p/s/g2 ../g2 main"):
            with self.subTest(command):
                self.assertEqual(self.lines(self.run_in(command, sw, agent)), [])
        for command in ("git worktree add -b p/s2/g ../g", "git worktree add -B p/s/g2 ../g2", "git worktree add -b p/s/main ../g"):
            with self.subTest(command):
                self.assertEqual(self.lines(self.run_in(command, sw, agent)), [ref_line("p/s/main").rstrip("\n")])
        self.assertEqual(self.lines(self.run_in("git worktree add -b p/s/g3 ../g3", sw, self.ragent(sw, "p/s/main"))), [ref_line("p/s/main").rstrip("\n")])

    def test_rf32_target_forms(self):   # RF32: `-C`, `cd` and the plain form give the same verdicts; `top` is the target
        agent = self.ragent(self.W, "p/s/g")
        for command, cwd in (("git -C %s switch x" % self.W, self.R), ("cd %s && git switch x" % self.W, self.R),
                             ("git switch x", self.W), ("git -C %s tag v1" % self.W, self.W)):
            with self.subTest(command=command, cwd=cwd):
                r = self.run_in(command, cwd, agent)
                self.refused(r, "ref")
                self.assertIn(ref_line("p/s/g"), r.stderr)
        for command, cwd in (("git -C %s switch p/s/g" % self.W, self.R), ("cd %s && git switch p/s/g" % self.W, self.R),
                             ("git -C %s commit -m m" % self.W, self.R)):
            with self.subTest(command=command, cwd=cwd):
                self.assertNotIn("hook.bash.ref", self.run_in(command, cwd, agent).stderr)
        r = self.run_in("git tag v1", self.R, agent)   # a plain write from the main checkout: the target step's, no list line
        self.refused(r, "target", absent=("ref",))

    def test_rf33_aliases(self):   # RF33: the alias words are the command's words
        git(self.R, "config", "alias.sw", "switch")
        git(self.R, "config", "alias.pu", "push origin HEAD:other")
        git(self.R, "config", "alias.mine", "push origin HEAD:p/s/g")
        agent = self.ragent(self.W, "p/s/g")
        more = "FAIL hook.bash.base.push: an alias expands to more than push; name the push explicitly; " + WAY   # Q9 (a)
        for command, want in (("git sw other", []), ("git pu", [more])):
            with self.subTest(command):
                r = self.run_in(command, self.W, agent)
                self.refused(r, "ref")
                self.assertEqual(self.lines(r), want + [ref_line("p/s/g").rstrip("\n")])
        self.assertEqual(self.lines(self.run_in("git sw p/s/g", self.W, agent)), [])
        self.assertEqual(self.lines(self.run_in("git mine", self.W, agent)), [more])   # the alias line stands; the ref list adds none

    def test_wh1_list_order(self):   # WH1: base-push line first, the ref line after it
        agent = self.ragent(self.W, "p/s/g")
        r = self.run_in("git push origin HEAD:main", self.W, agent)
        self.assertEqual((r.returncode, r.stderr.splitlines()),
                         (2, ["FAIL hook.bash.base.push: main is protected; open a pull request", ref_line("p/s/g").rstrip("\n")]))

    def test_np1_not_plain_ref_words(self):   # NP1 / D6: refused by 3b.2's rule before the lists, no ref line
        agent = self.ragent(self.W, "p/s/g")
        commit = "FAIL hook.bash.compound: git commit runs as its own command (operator &&); " + WAY + "\n"   # the text holds `commit`
        for command, want in (("git switch x && git commit -m m", commit), ("git tag v1; ls", WLINE % "operator ;"),
                              ("echo git update-ref refs/heads/x HEAD", WLINE % NOT_GIT), ("git fetch origin a:b | cat", WLINE % "operator |")):
            with self.subTest(command):
                r = self.run_in(command, self.W, agent)
                self.refused(r, "compound", absent=("ref",))
                self.assertEqual((r.returncode, r.stderr), (2, want))   # Q-HK5-1 (a): the compound line, once, nothing else

    def test_hardening_symlink_outside_and_names(self):   # HR1, HR7, HR6, PC1: the verdict follows the real path; unusual names
        agent = self.ragent(self.W, "p/s/g")
        link = os.path.join(self.tmp, "wlink")
        os.symlink(self.W, link)
        self.assertIn(ref_line("p/s/g"), self.B("git -C %s tag v1" % link, agent=agent, timeout=HOOK_BOUND).stderr)
        r = self.run_in("git -C %s tag v1" % self.R, self.W, agent)
        self.refused(r, "target", absent=("ref",))
        odd = self.worktree("W2", "-b", "p/s/\U0001fae0x")
        agent2 = self.ragent(odd, "p/s/\U0001fae0x")
        self.assertNotIn("hook.bash.ref", self.run_in("git push origin 'HEAD:p/s/\U0001fae0x'", odd, agent2).stderr)
        r = self.run_in("git tag v1", odd, agent2)
        self.refused(r, "ref")


# ---- Task 3b.3 fix round 1: rows without a hook test (review A F2), the base movers (A1), the remote slot (A4), PG3.
class Fix1HookTest(ActorCase):
    def setUp(self):
        super().setUp()
        self.M = os.path.join(self.work, "M")   # a worktree with the base checked out; R is on feat, W on wb
        git(self.R, "worktree", "add", "-q", self.M, "main")
        self.mrec = self.agent(self.M)

    def out(self, command, cwd=None, agent=None, env=None):
        r = self.B(command, cwd=cwd, agent=agent, env=env, timeout=HOOK_BOUND)
        return r.returncode, r.stdout, r.stderr

    def test_pl14_push_target_branch_decides(self):   # PL14: `git -C W push` with W on main, cwd on feat; and the reverse
        self.assertEqual(self.out("git -C %s push origin HEAD" % self.M, cwd=self.R, agent=self.mrec), (2, "", H_BASE))
        self.assertEqual(self.out("git -C %s push origin HEAD" % self.W, cwd=self.M, agent=self.agent(self.W)), (0, "", ""))

    def test_bc12_fast_forward_target_forms(self):   # BC12: the target forms keep the exception; -c is a global-option refusal
        for command, cwd in (("git -C %s pull --ff-only" % self.M, self.R), ("cd %s && git pull --ff-only" % self.M, self.R),
                             ("git --no-pager pull --ff-only", self.M)):
            with self.subTest(command):
                self.assertEqual(self.out(command, cwd=cwd, agent=self.mrec), (0, "", ""))
        r = self.B("git -c a=b pull --ff-only", cwd=self.M, agent=self.mrec, timeout=HOOK_BOUND)
        self.refused(r, "global-option.-c")
        self.assertEqual(self.out("git -C %s pull" % self.M, cwd=self.R, agent=self.mrec), (2, "", H_OUT))

    def test_bc18_bc20_commit_target_branch_decides(self):   # BC18: cwd on the base, W on feat, and the reverse; BC20: a subdirectory
        self.assertEqual(self.out("git -C %s commit -m m" % self.W, cwd=self.M, agent=self.agent(self.W)), (0, "", ""))
        self.assertEqual(self.out("git -C %s commit -m m" % self.M, cwd=self.R, agent=self.mrec), (2, "", H_OUT))
        os.mkdir(os.path.join(self.M, "sub"))
        os.mkdir(os.path.join(self.W, "sub"))
        self.assertEqual(self.out("git -C %s commit -m m" % os.path.join(self.M, "sub"), cwd=self.R, agent=self.mrec), (2, "", H_OUT))
        self.assertEqual(self.out("git -C %s commit -m m" % os.path.join(self.W, "sub"), cwd=self.R, agent=self.agent(self.W)), (0, "", ""))

    def test_pg3_push_hooks_foreign_and_stale(self):   # PG3: a foreign pre-push, an edited shim, a changed mode, a moved framework path
        self.assertEqual(githooks.install(self.R, FW), [])
        hook = os.path.join(self.R, ".git", "hooks", "pre-push")
        with open(hook, "rb") as fh:
            good = fh.read()
        self.assertIn(FW.encode("utf-8"), good)
        mode = os.stat(hook).st_mode & 0o7777
        self.dirty()   # the tracked change shows only when the hook runs the gates itself
        dirty = (2, "", H_DIRTY)
        self.assertEqual(self.out("git push origin feat"), (0, "", ""))   # healthy: git's own pre-push runs them
        for label, content, new_mode in (("foreign", b"#!/bin/sh\nexit 0\n", mode), ("edited", good + b"# edit\n", mode),
                                         ("mode", good, 0o644), ("moved", good.replace(FW.encode("utf-8"), FW.encode("utf-8") + b"-moved"), mode)):
            with self.subTest(label):
                with open(hook, "wb") as fh:
                    fh.write(content)
                os.chmod(hook, new_mode)
                self.assertEqual(self.out("git push origin feat"), dirty)
                with open(hook, "wb") as fh:
                    fh.write(good)
                os.chmod(hook, mode)
                self.assertEqual(self.out("git push origin feat"), (0, "", ""))

    def test_a1_base_movers_through_the_hook(self):   # U1: one anchor per subcommand, the session at R (feat) and at M (main)
        for command, cwd in (("git update-ref HEAD HEAD", self.M), ("git update-ref -d HEAD", self.M),
                             ("git update-ref --stdin", self.R), ("git update-ref --stdin", self.M),
                             ("git filter-branch -f -- --all", self.R), ("git filter-branch -f -- main", self.R),
                             ("git filter-branch -f -- HEAD", self.M), ("git rebase --update-refs other", self.R),
                             ("git fast-import", self.R), ("git switch --force- main", self.R), ("git branch -m x", self.M)):
            with self.subTest(command=command, cwd=cwd):
                self.assertEqual(self.out(command, cwd=cwd), (2, "", H_UPD))
        for command, cwd in (("git update-ref --no-deref HEAD HEAD", self.M), ("git update-ref HEAD HEAD", self.R),
                             ("git filter-branch -f -- feat", self.R), ("git filter-branch -f -- HEAD", self.R),
                             ("git rebase other", self.R), ("git branch -m x", self.R)):
            with self.subTest(command=command, cwd=cwd):
                self.assertEqual(self.out(command, cwd=cwd), (0, "", ""))
        git(self.R, "config", "rebase.updateRefs", "true")   # the config makes a plain rebase (and a pull) a possible mover
        self.assertEqual(self.out("git rebase other"), (2, "", H_UPD))
        git(self.R, "config", "rebase.updateRefs", "false")
        self.assertEqual(self.out("git rebase other"), (0, "", ""))

    def test_a4_remote_with_a_port(self):   # F4: the remote word's own reason, not the line naming the base
        want = ("FAIL hook.bash.base.push: a remote word with more than one ':' (a URL with a port); push to a configured remote name; "
                + WAY + "\n")
        for remote in ("ssh://git@h:2222/o/r.git", "https://h:8443/o/r.git", "git://[::1]:9418/o/r.git"):
            self.assertEqual(self.out("git push '%s' feat" % remote), (2, "", want), remote)
        self.assertEqual(self.out("git push 'ssh://git@h:2222/o/r.git' HEAD:main"), (2, "", H_BASE))
# ---- Task 3b.2-F part 2a (hooks stream controller 15): hook anchors and the N1 class, through the production entry. Expected
# lines are written by hand from the controller decisions of the dispatch.
from gates.lib import config as _p2a_config  # noqa: E402
from gates.lib.hookio import HookContext as _P2aContext  # noqa: E402
from gates.hooks import pre_bash as _p2a_pre_bash  # noqa: E402
from unittest import mock  # noqa: E402

P2A_FEED = "echo 'git p\"\"ush'"
P2A_NO_VERIFY_ID = "bypass.no-verify"


class P2aAnchorsTest(ActorCase):
    """One hook anchor per row of the part: P1, K1, E1, W1, D1, each for the three actors."""

    def passes_all(self, command):
        for actor in self.actors():
            with self.subTest(command=command, actor=actor[0]):
                self.passes(self.run_actor(command, actor), command)

    def test_P1_split_commit_feed_keeps_the_rule_a_line(self):
        self.exact("echo 'gi\"\"t commit' | bash ; bash -c $'echo a\\tb'", lambda actor: R6_LINE)

    def test_K1_dev_stdin(self):
        self.exact("%s | bash /dev/stdin" % P2A_FEED, lambda actor: R6_LINE)

    def test_K1_proc_self_fd_after_a_prefix(self):
        self.exact("%s | nice sh -x /proc/self/fd/0" % P2A_FEED, lambda actor: R6_LINE)

    def test_K1_collapsed_slashes_with_an_argument(self):
        self.exact("%s | bash //dev//fd/0 x" % P2A_FEED, lambda actor: R6_LINE)

    def test_K1_negatives(self):   # a script operand, a relative path, a name that only starts like /dev
        self.passes_all("%s | bash x.sh" % P2A_FEED)
        self.passes_all("%s | bash ./dev/x" % P2A_FEED)
        self.passes_all("%s | bash /devx" % P2A_FEED)

    def test_E1_expansions_only(self):
        self.exact("%s | bash $x$y" % P2A_FEED, lambda actor: R6_LINE)
        self.exact("%s | nice bash ${x}${y}" % P2A_FEED, lambda actor: R6_LINE)
        self.exact("%s | bash $1$2" % P2A_FEED, lambda actor: R6_LINE)

    def test_E1_negatives(self):
        self.passes_all("%s | bash $x.sh" % P2A_FEED)
        self.passes_all("%s | bash ${x}/run.sh" % P2A_FEED)

    def test_D1_split_no_verify_in_a_nested_operand(self):   # the no-verify line and the lines the hook gave before
        for command in ("bash -c 'git commit --no\"\"-verify'", "sh -c 'git commit --n\\o-verify'", "eval 'git commit --no-ver\"\"ify'",
                        "echo 'git commit --no\"\"-verify' | bash"):
            for actor in self.actors():
                with self.subTest(command=command, actor=actor[0]):
                    r = self.run_actor(command, actor)
                    self.refused(r, P2A_NO_VERIFY_ID)

    def test_W1_reads_keep_exit_0(self):
        for command in ("git notes list", "git reflog show", "git remote -v", "git log", "bash -c 'git notes list'",
                        "bash -c 'git remote -v'", "bash -c 'git reflog show'", "eval 'git remote show origin'"):
            self.passes_all(command)

    def test_W1_a_plain_action_form_gets_the_target_check(self):   # a write by name or action is a write: the cwd-target line
        for command in ("git notes add -m x", "git remote rename a b", "git symbolic-ref --short HEAD", "git gc"):
            for actor in self.actors():
                with self.subTest(command=command, actor=actor[0]):
                    r = self.run_actor(command, actor)
                    self.assertEqual((r.returncode, r.stdout, r.stderr), (2, "", actor[3]) if actor[3] else (0, "", ""))


def _p2a_w1_anchor(sub, args):
    def test(self):
        self.exact("bash -c 'git %s %s'" % (sub, args), lambda actor: WLINE % NOT_GIT)
    return test


for _sub, _args in gl.P2A_ALWAYS + (gl.P2A_ACTIONS[0], gl.P2A_ACTIONS[8], gl.P2A_ACTIONS[10], gl.P2A_ACTIONS[17], gl.P2A_ACTIONS[-1]):
    setattr(P2aAnchorsTest, "test_W1_anchor_%s_%s" % (_sub.replace("-", "_"), _args.split()[0].replace("-", "_")),
            _p2a_w1_anchor(_sub, _args))


class P2aNulTest(HookCase):
    """Rows N1 and H (F-20261210-uqx2): a NUL in the path of a ``-C`` or ``cd`` word never reaches an os call and never raises.
    Through the hook process, a NUL in the command is a text the scanner calls not plain (reason ``nul character``), and the
    payload ``cwd`` may hold none (hookio): so the class is reached in process, through ``pre_bash.handle`` with a context built by
    hand, and ``pre_bash._named_top`` itself."""

    ROLES = ("-C relative", "-C absolute", "cd absolute", "both")   # a `cd` word is absolute (shellscan), so cwd is no part of its path
    POSITIONS = ("start", "middle", "end", "parent component")

    def ctx(self, command, cwd):
        return _P2aContext(event="PreToolUse", tool_name="Bash", tool_input={"command": command, "description": "d"},
                           session_id="sess-1", agent_id=None, transcript_path=None, cwd=cwd, root=self.R,
                           cfg=_p2a_config.load(self.R), cfg_error=None, framework_dir=FW, env=self.env, raw={})

    def layout(self):
        d = os.path.join(self.tmp, "n1")
        out = os.path.join(self.tmp, "n1out")
        os.mkdir(d)
        os.mkdir(out)
        paths = {"absent": os.path.join(d, "absent"), "regular": os.path.join(d, "regular"), "directory": os.path.join(d, "directory"),
                 "symlink inside": os.path.join(d, "link_in"), "symlink outside": os.path.join(d, "link_out"),
                 "fifo": os.path.join(d, "fifo"), "non-UTF-8 name": os.path.join(d, os.fsdecode(b"n\xffm"))}
        write(paths["regular"], "x")
        os.mkdir(paths["directory"])
        os.symlink(paths["directory"], paths["symlink inside"])
        os.symlink(out, paths["symlink outside"])
        os.mkfifo(paths["fifo"])
        try:
            os.mkdir(paths["non-UTF-8 name"])
        except OSError:   # macOS refuses a name that is not UTF-8: the path string alone is the member there
            pass
        return paths

    def test_N1_generated(self):   # role x NUL position (in cwd) x file state, exhaustive: 4 x 4 x 7 = 112, in a seeded order
        paths = self.layout()
        cases = [(role, position, state) for role in self.ROLES for position in self.POSITIONS for state in gl.R7_STATES]
        random.Random(gl.P2A_SEED).shuffle(cases)
        bad = []
        for role, position, state in cases:
            entity = paths[state]
            at = {"start": 1, "middle": len(entity) // 2, "end": len(entity), "parent component": entity.rindex("/") + 1}[position]
            cwd = entity[:at] + "\0" + entity[at:]
            command, named = {"-C relative": ("git -C sub status", "sub"), "-C absolute": ("git -C %s status" % self.R, None),
                              "cd absolute": ("cd %s && git status" % self.R, None),
                              "both": ("cd %s && git -C sub status" % self.R, "sub")}[role]
            want = [] if named is None else ["FAIL hook.bash.target: %s has no git top level; %s" % (gl._r7_shown(os.path.join(cwd, named)), WAY)]
            try:
                got = _p2a_pre_bash.handle(self.ctx(command, cwd)).deny
            except Exception as exc:   # no exception, whatever the input
                got = "RAISED %s %s" % (type(exc).__name__, exc)
            if got != want:
                bad.append("seed=%d role=%s position=%s state=%s want=%r got=%r" % (gl.P2A_SEED, role, position, state, want, got))
        gl.gen_fail(self, "N1", gl.P2A_SEED, bad, len(cases))

    def test_N1_a_clean_word_keeps_its_verdict(self):   # the control: no NUL, the same commands pass
        for command in ("git -C sub status", "cd sub && git status", "cd sub && git -C sub2 status"):
            self.assertEqual(_p2a_pre_bash.handle(self.ctx(command, self.R)).deny, [], command)

    def test_N1_named_top_with_a_nul_word_makes_no_os_call(self):
        def fail(*args, **kwargs):
            raise AssertionError("an os or git call was made")
        ctx, nul_cwd = self.ctx("git status", self.R), self.ctx("git status", "/r\0y")   # built before the patch: config.load calls git
        with mock.patch.object(os.path, "realpath", fail), mock.patch.object(gitinfo, "toplevel", fail):
            for word in ("\0a", "a\0b", "a\0", "/\0a", "/a\0b", "/a\0", "\0"):
                with self.subTest(word=word):
                    self.assertIsNone(_p2a_pre_bash._named_top(ctx, word))
            self.assertIsNone(_p2a_pre_bash._named_top(nul_cwd, "sub"))

    def test_N1_named_top_with_a_nul_word_does_not_raise(self):   # unpatched: 3.13 raised ValueError, 3.9 returned None
        ctx = self.ctx("git status", self.R)
        for word in ("\0a", "a\0b", "a\0", self.R + "\0", self.R + "/\0x"):
            self.assertIsNone(_p2a_pre_bash._named_top(ctx, word), repr(word))

    def test_N1_named_top_without_a_nul_resolves(self):
        ctx = self.ctx("git status", self.R)
        self.assertEqual(_p2a_pre_bash._named_top(ctx, "."), os.path.realpath(self.R))
        self.assertIsNone(_p2a_pre_bash._named_top(ctx, ""))
        self.assertIsNone(_p2a_pre_bash._named_top(ctx, None))

    def test_N1_through_the_hook_process_a_nul_word_is_not_plain(self):   # the scanner refuses it first: no exception, no os call
        for role, command in (("-C", "git -C a\0b status"), ("cd", "cd a\0b && git status"), ("both", "cd a\0b && git -C c\0d status")):
            with self.subTest(role=role):
                r = self.B(command)
                self.assertEqual((r.returncode, r.stdout, r.stderr), (0, "", ""), role)
        r = self.B("git -C a\0b commit")
        self.refused(r, "compound")
        self.assertNotIn("Traceback", r.stderr)

    def test_N1_a_non_ascii_word_in_a_C_option(self):   # V1: U+A7C0 (Cn on 3.9, Lu on 3.13) in a -C word: the same verdict
        r = self.B("git -C 'dirꟀ' status")
        self.assertEqual((r.returncode, r.stdout, r.stderr), (0, "", ""))

    def test_N1_source_has_no_exception_group_and_no_int_conversion(self):   # V1: BaseExceptionGroup is absent on 3.9
        import re as _re
        with open(os.path.join(gl.SRC, "gates/hooks/pre_bash.py"), encoding="utf-8") as fh:
            source = fh.read()
        self.assertNotIn("ExceptionGroup", source)
        self.assertIsNone(_re.search(r"\bint\(", source))


if __name__ == "__main__":
    unittest.main()
