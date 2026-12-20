"""Helpers shared by tests/test_hook_bash.py, tests/test_hook_bash_actors.py and tests/test_hook_bash_rules.py (split from
one module by class, Task 3b.3 batch): the fixtures ``HookCase`` and ``ActorCase`` and the constants and functions more
than one of the three modules uses. A shared test helper: never edited to make a test pass."""
import json
import os
import resource
import shutil
import subprocess

from gates.lib import session
from tests import hookrun
from tests.helpers import GitIsolatedTestCase, add_claude_block, commit_all, git, make_repo, minimal_config


FW = hookrun.FW


# hand-written stderr lines (one line each, newline included) of the alias and -n refusals
ALIAS_LINE = ("FAIL hook.bash.alias: a git alias that runs a shell command holding commit is refused, its commit cannot be "
              "checked; the human can run the command with the ! prefix\n")
N_FLAG_LINE = "FAIL hook.bash.bypass.n-flag: git commit -n skips the hooks; the human can run the command with the ! prefix\n"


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


def ignore_generated_index(root):
    """Rq-5-3: run_all runs the index gate under standard and strict, and that gate needs the four generated index files
    git-ignored (spec 5); a fixture repository that runs the real gates ignores them through .git/info/exclude (the
    way a repository set up by init does; no tracked file moves, and a linked worktree shares the file)."""
    with open(os.path.join(root, ".git", "info", "exclude"), "a", encoding="utf-8") as fh:
        fh.write("docs/strict-delivery/INDEX.md\n.strict-delivery/state/decisions/index.yml\n"
                 ".strict-delivery/state/decisions/in-force.md\n.strict-delivery/state/findings/index.yml\n")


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
        ignore_generated_index(self.R)
        add_claude_block(self.R)   # Rq-4-3: run_all.version needs the CLAUDE.md block (committed with "a" below)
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


# ---- fix round 3, part B (hooks stream controller 6; table revision 2, binding): RULE-A (owner answer Q-HK5-1 (a)), the `!`
# bodies (T:690), LG1 (Q-HK4-1 (a)), the alias only in the named repository (Q-HK5-3 (a)), V1. Expected lines are hand-written
# from draft sections 0-2; the `<reason>` of a looped form is the scanner's (shellscan, 3b.1's grammar: draft 3.2's oracle).
# Parts C (generators) and D (exact types of other functions) append their own blocks after this one.
NOT_GIT = "the program is not git"
WLINE = "FAIL hook.bash.compound: a git write runs as its own command (%s; run the pipe/redirect in a separate command after the git write); " + WAY + "\n"
