"""Tests of ``gate_context`` in the PreToolUse Agent hook and in the gated commit of the Bash hook (Task R3.2; owner answer
Q-RS18-1 (A); decisions D-R32-W, D-R32-R, D-R32-T, D-R32-K; the input-domain table of the brief with its generated groups
G1-G5).

Production path: ``python3 -m gates hook PreToolUse`` through ``tests.hookrun.run_hook`` on a temporary repository with the
real gate and the real receipts; the cases that make the gate raise, give the hook a broken config or ask which arguments
the gate got call ``handle`` in process with ``gates.gate_context.check`` patched (the gate is a function the hook calls,
its raising is not reachable by any input). Every repository, root and path lies in the test's own sandbox. Expected lines
are typed by hand from the plan (R3.2, Step 1), spec section 9 and the decisions above, never read back from the code.

Generated groups (stream-common :79): each group is the product of its dimensions with its filter written next to it; the
kept count is asserted by hand-typed arithmetic and every kept cell is one subTest."""
import builtins
import hashlib
import itertools
import json
import os
import random
import unittest
from unittest import mock

from gates.hooks import pre_agent, pre_bash
from gates.lib import config, dispatch, receipts, session, shellscan
from gates.lib.bashpolicy import git_call
from gates.lib.hookio import HookContext, Outcome
from gates.lib.result import Result
from gates.tools import githooks, index
from tests.helpers import GitIsolatedTestCase, commit_all, git, make_repo, minimal_config, write_record
from tests.hookrun import FW, payload, run_hook

PROMPTS = os.path.join(FW, "skills", "strict-delivery", "prompts")
WAY = "; the human can disable the plugin with /plugin until a fix merges, and !-prefixed commands still run"
BWAY = "run it with the ! prefix if you must, or ask the owner"
WARN = "warning: "
AGENT_CTX = ("FAIL hook.agent.context: the session's required reads are missing, stale or could not be checked; "
             "read the files named above and dispatch again" + WAY)
BASH_CTX = ("FAIL hook.bash.context: the session's required reads are missing, stale or could not be checked; "
            "read the files named above and commit again; " + BWAY)
BASE_UPDATE = "FAIL hook.bash.base.update: main is protected; do not move it locally, merge a pull request"   # MF-1: the batch's line
N_FLAG = "FAIL hook.bash.bypass.n-flag: git commit -n skips the hooks; the human can run the command with the ! prefix"
PROFILE_TEXT = "cfg: profile must be one of light, standard, strict"
SESSION_TEXT = "session: must be 1 to 128 characters, A-Z a-z 0-9 _ -, starting with a letter or a digit"
BRANCHES = ("agent", "bash-commit")
PROFILES = ("light", "standard", "strict")
HAS_GROUP = hasattr(builtins, "BaseExceptionGroup")
A, B = b"a\n", b"b\n"


def SHA(data):
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


def E(path):
    return {"path": path, "why": "w " + path}


def real_prompt(role, model="sonnet", brief="b", task="t"):
    with open(os.path.join(PROMPTS, role + ".md"), "rb") as fh:
        block = fh.read().decode("utf-8")
    return ("## Role\n%s\n\n## Brief\n%s\n\n## Findings\n\n## Claims\n\n## Budget: tokens=1000 minutes=10\n\n"
            "## Model\n%s\n\n## Report\nr\n\n## Strict block\n\n%s\n## Task\n%s\n" % (role, brief, model, block, task))


def tin(prompt, **extra):
    d = {"prompt": prompt, "subagent_type": "general-purpose", "model": "sonnet", "description": "d"}
    d.update(extra)
    return d


def user_line(text):
    return json.dumps({"type": "user", "message": {"role": "user", "content": text}})


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)


def oracle(profile, fails, other, way):
    """The verdict the plan and spec section 9 state, as ``(kind, lines)``: ``deny`` lines go to stderr (exit 2), ``allow``
    lines are the additionalContext (exit 0). Spec 9: the hooks refuse on a gate FAIL under ``strict`` and print it as a
    warning under ``light`` and ``standard``; D-R32-W: the warnings print whatever else the hook decides (after the other
    reasons); a strict refusal lists the gate lines verbatim and one way-out line, after the other reasons."""
    if not fails:
        return ("deny", list(other)) if other else ("allow", [])
    if profile == "strict":
        return "deny", list(other) + list(fails) + [way]
    warns = [WARN + ln for ln in fails]
    return ("deny", list(other) + warns) if other else ("allow", warns)


def seen_view(p):
    """``(kind, lines)`` of a finished hook process, after checking its stdout and stderr shape."""
    if p.returncode == 2:
        assert p.stdout == "", p.stdout
        assert p.stderr.endswith("\n"), p.stderr
        return "deny", p.stderr.split("\n")[:-1]
    assert p.returncode == 0, (p.returncode, p.stderr)
    assert p.stderr == "", p.stderr
    if p.stdout == "":
        return "allow", []
    body = json.loads(p.stdout)
    assert list(body) == ["hookSpecificOutput"] and list(body["hookSpecificOutput"]) == ["hookEventName", "additionalContext"]
    assert body["hookSpecificOutput"]["hookEventName"] == "PreToolUse"
    assert p.stdout == json.dumps(body) + "\n"
    return "allow", body["hookSpecificOutput"]["additionalContext"].split("\n")


def out_view(out):
    if out.deny:
        assert out.context == [], out.context
        return "deny", list(out.deny)
    return "allow", list(out.context)


class Env(GitIsolatedTestCase):
    def setUp(self):
        super().setUp()
        self.pd = os.path.join(self.tmp, "pd")
        os.makedirs(self.pd)
        self.env = {"PATH": os.environ["PATH"], "HOME": os.environ["HOME"], "GIT_CONFIG_NOSYSTEM": "1",
                    "GIT_CONFIG_GLOBAL": "/dev/null", "LC_ALL": "C", "CLAUDE_PLUGIN_DATA": self.pd}
        self.repos = {}
        self.n = 0

    # ------------------------------------------------------------------------------------------ fixtures
    def uid(self, prefix):
        self.n += 1
        return "%s-%d" % (prefix, self.n)

    def new_repo(self, name, profile="strict", ctx=None, cfg_extra=None):
        """A repository on branch ``feat`` with the config and the context list committed, the git hooks healthy (a commit
        runs no gates) and the two required files ``docs/a.md`` and ``docs/b.md`` present and untracked."""
        root = os.path.join(self.work, name)
        os.mkdir(root)
        make_repo(root, dict(minimal_config(), profile=profile, **(cfg_extra or {})))
        root = os.path.realpath(root)
        git(root, "checkout", "-q", "-b", "feat")
        write_record(root, ".strict-delivery/context.yml",
                     ctx or {"schema": "context/1", "every": [E("docs/a.md"), E("docs/b.md")]})
        commit_all(root, "context")
        self.assertEqual(githooks.install(root, FW), [])
        self.put(root, "docs/a.md", A)
        self.put(root, "docs/b.md", B)
        return root

    def repo(self, profile="strict"):
        if profile not in self.repos:
            self.repos[profile] = self.new_repo("r-" + profile, profile)
        return self.repos[profile]

    def put(self, root, rel, data):
        path = os.path.join(root, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as fh:
            fh.write(data)
        return path

    def read(self, root, sid, *rels):
        cfg = config.load(root)
        for rel in rels:
            receipts.record(root, cfg, sid, os.path.join(root, rel))

    def fail_read(self, root, rel, why="not read in this session"):
        return "FAIL context.read.%s/%s: %s" % (root, rel, why)

    def receipts_state(self, root, sid, state):
        """The receipts of session ``sid`` for each state of the G1 dimension and the gate FAIL lines it must give."""
        if state == "complete":
            self.read(root, sid, "docs/a.md", "docs/b.md")
            return []
        if state == "missing one read":
            self.read(root, sid, "docs/a.md")
            return [self.fail_read(root, "docs/b.md")]
        if state == "stale (read at older content)":
            self.read(root, sid, "docs/a.md", "docs/b.md")
            self.put(root, "docs/b.md", b"b2\n")
            return [self.fail_read(root, "docs/b.md", "read at %s, now %s: read it again" % (SHA(B), SHA(b"b2\n")))]
        if state == "no receipt file":
            return [self.fail_read(root, "docs/a.md"), self.fail_read(root, "docs/b.md")]
        raise AssertionError(state)

    def subagent(self, root, sid, role, name=None):
        """The payload fields of subagent ``a1`` whose dispatch record (role ``role``, bound to ``root``) is in the store."""
        n = name or self.uid("p")
        prompt = "brief %s" % n
        main_t = os.path.join(self.tmp, "main-%s.jsonl" % n)
        write(main_t, user_line("MAIN") + "\n")
        write(os.path.join(self.tmp, sid, "subagents", "agent-a1.jsonl"), user_line(prompt) + "\n")
        if role is not None:
            # MF-1 (F-20261213-382q): the dispatch records the branch the bound worktree has checked out, read through git here
            # (spec section 4: "a subagent may commit, push or move only the branch its bound worktree had checked out when the
            # dispatch was recorded"); a worktree on `feat` records "feat" as before, a linked worktree on `wb-<name>` its own
            branch = git(root, "symbolic-ref", "--short", "HEAD")
            with session.locked(self.env, sid) as st:
                session.add_dispatch(st, session.prompt_sha(prompt), role, 1, "session", root, branch)
        return {"agent_id": "a1", "agent_type": role or "general-purpose", "transcript_path": main_t}

    # ------------------------------------------------------------------------------------------ runs
    def agent_hook(self, root, sid, prompt=None, fields=None, env=None):
        f = dict(tool_name="Agent", tool_input=tin(prompt or real_prompt("implementer")), session_id=sid)
        f.update(fields or {})
        return run_hook("PreToolUse", payload("PreToolUse", root, **f), env or self.env, FW)

    def bash_hook(self, root, sid, command, fields=None, cwd=None, env=None):
        f = dict(tool_name="Bash", tool_input={"command": command, "description": "d"}, session_id=sid)
        f.update(fields or {})
        return run_hook("PreToolUse", payload("PreToolUse", cwd or root, **f), env or self.env, FW)

    def hook(self, branch, root, sid, other=False, fields=None):
        """The production run of one branch; ``other`` makes the call refused for a reason of its own."""
        if branch == "agent":
            task = "worktree: /nonexistent-r32" if other else "t"
            return self.agent_hook(root, sid, real_prompt("implementer", task=task), fields)
        return self.bash_hook(root, sid, "git commit -n -m m" if other else "git commit -m m", fields)

    def other_lines(self, branch, other):
        if not other:
            return []
        if branch == "agent":
            return ["FAIL hook.agent.worktree: /nonexistent-r32 is not the top level of a worktree of this repository "
                    "(the first line of '## Task' must read 'worktree: <absolute path>')" + WAY]
        return [N_FLAG]

    def way(self, branch):
        return AGENT_CTX if branch == "agent" else BASH_CTX

    def ctx_of(self, branch, root, sid="s1", agent_id=None, cfg=None, command="git commit -m m", cwd=None, transcript=None):
        return HookContext(
            event="PreToolUse", tool_name="Agent" if branch == "agent" else "Bash",
            tool_input=tin(real_prompt("implementer")) if branch == "agent" else {"command": command, "description": "d"},
            session_id=sid, agent_id=agent_id, transcript_path=transcript or os.path.join(self.tmp, "main.jsonl"),
            cwd=cwd or root, root=root, cfg=cfg if cfg is not None else config.load(root), cfg_error=None, framework_dir=FW,
            env=dict(self.env), raw={})

    @staticmethod
    def dispatch_pass(args):
        r = Result("dispatch")
        r.passed("dispatch.input")
        return r

    @staticmethod
    def context_pass(args):
        r = Result("context")
        r.passed("context.reads")
        return r

    def handle(self, branch, ctx):
        with mock.patch("gates.hooks.pre_agent.gate_dispatch.check", self.dispatch_pass):
            return (pre_agent if branch == "agent" else pre_bash).handle(ctx)

    def spy(self, branch, ctx):
        """``(outcome, argument lists the gate got)`` of one in-process call with a passing gate."""
        calls = []
        self.receipts_at = []   # the second argument of each call: the root and config the receipts are loaded from (7fef)

        def check(args, receipts_at=None):
            calls.append(list(args))
            self.receipts_at.append(receipts_at)
            return self.context_pass(args)
        with mock.patch("gates.gate_context.check", check):
            out = self.handle(branch, ctx)
        return out, calls


# ---------------------------------------------------------------------------------------------- the plan's three tests

class PlanSteps(Env):
    def test_strict_missing_read_refuses_dispatch(self):   # row 6
        root = self.repo("strict")
        self.read(root, "s1", "docs/a.md")
        p = self.agent_hook(root, "s1")
        self.assertEqual((p.returncode, p.stdout), (2, ""))
        self.assertEqual(p.stderr, self.fail_read(root, "docs/b.md") + "\n" + AGENT_CTX + "\n")

    def test_standard_missing_read_warns(self):   # row 7
        root = self.repo("standard")
        self.read(root, "s1", "docs/a.md")
        p = self.agent_hook(root, "s1")
        self.assertEqual((p.returncode, p.stderr), (0, ""))
        self.assertEqual(json.loads(p.stdout), {"hookSpecificOutput": {
            "hookEventName": "PreToolUse", "additionalContext": WARN + self.fail_read(root, "docs/b.md")}})

    def test_strict_missing_read_refuses_commit(self):   # row 8
        root = self.repo("strict")
        self.read(root, "s1", "docs/a.md")
        p = self.bash_hook(root, "s1", "git commit -m m")
        self.assertEqual((p.returncode, p.stdout), (2, ""))
        self.assertEqual(p.stderr, self.fail_read(root, "docs/b.md") + "\n" + BASH_CTX + "\n")
        self.read(root, "s1", "docs/b.md")
        p = self.bash_hook(root, "s1", "git commit -m m")
        self.assertEqual((p.returncode, p.stdout, p.stderr), (0, "", ""))


# ---------------------------------------------------------------------------------------------- review 1, part A (Agent side)

class AgentReview1(Env):
    """Fix round 1, part A, of R3.2: F-20261210-yi45 (rows A3a), -ds5v (A4a), -itej (A5a). The expected lines are typed by hand."""

    # -- yi45 / row A3a: the two refusals that return before the context gate print their one line only
    def test_config_refusal_prints_one_line_only(self):   # pre_agent.py :239, hook.agent.config, each profile
        for profile in PROFILES:
            with self.subTest(profile=profile):
                root = self.new_repo(self.uid("cfgerr"), profile)     # reads a.md and b.md are NOT recorded: the gate would have lines
                cfg_path = os.path.join(root, ".strict-delivery", "config.yml")
                with open(cfg_path, "a", encoding="utf-8") as fh:
                    fh.write("not_a_config_key: 1\n")
                p = self.agent_hook(root, self.uid("s"))
                self.assertEqual(p.stdout, "")
                self.assertEqual(p.returncode, 2)
                self.assertEqual(p.stderr, "FAIL hook.agent.config: .strict-delivery/config.yml: unknown key 'not_a_config_key'; "
                                           "fix .strict-delivery/config.yml" + WAY + "\n")   # no warning line, no context line, no gate line

    def test_prompt_refusal_prints_one_line_only(self):   # pre_agent.py :249, hook.agent.prompt, each profile and prompt shape
        shapes = (("absent", {"subagent_type": "general-purpose", "description": "d"}),
                  ("an int", tin(5)),
                  ("a lone surrogate", tin("\ud800")))
        for profile in PROFILES:
            root = self.repo(profile)     # the required reads are NOT recorded: the gate would have lines
            for label, tool_input in shapes:
                with self.subTest(profile=profile, prompt=label):
                    p = self.agent_hook(root, self.uid("s"), fields={"tool_input": tool_input})
                    self.assertEqual(p.stdout, "")
                    self.assertEqual(p.returncode, 2)
                    self.assertEqual(p.stderr, "FAIL hook.agent.prompt: the Agent call has no usable prompt "
                                               "(a str that encodes as UTF-8)" + WAY + "\n")

    # -- ds5v / row A4a: the lock-exit path keeps the warning lines of the context and nothing else of it
    def test_lock_exit_failure_drops_in_force_lines(self):   # pre_agent.py :264 variant `if True`
        root = self.repo("standard")
        self.read(root, "s1", "docs/a.md")

        def gate(args):
            r = Result("dispatch")
            r.passed("dispatch.in-force.DEC-20261101-k3f9")
            r.passed("dispatch.in-force.DEC-20261101-aaaa")
            return r
        with mock.patch("gates.hooks.pre_agent.gate_dispatch.check", gate), \
                mock.patch("gates.lib.session._write", side_effect=session.SessionUnavailable("disk full")):
            out = pre_agent.handle(self.ctx_of("agent", root, sid="s1"))
        self.assertEqual(out_view(out), ("deny", ["FAIL hook.agent.session: disk full" + WAY,
                                                  WARN + self.fail_read(root, "docs/b.md")]))   # no PASS dispatch.in-force line

    # -- itej / row A5a: pre_agent.context_gate(cfg, root, session_id, role), exact types
    def args_of(self):
        root = self.repo("strict")
        self.read(root, "s1", "docs/a.md", "docs/b.md")
        return config.load(root), root, "s1", "implementer"

    def test_context_gate_cfg_exact(self):
        cfg, root, sid, role = self.args_of()

        class D(dict):
            pass
        self.assertEqual(pre_agent.context_gate(cfg, root, sid, role, root, cfg), (True, []))
        with self.assertRaises(ValueError) as cm:      # None passes the type check; the profile cannot be read (D-Q1 (b))
            pre_agent.context_gate(None, root, sid, role, root, cfg)
        self.assertEqual(str(cm.exception), PROFILE_TEXT)
        for label, bad, name in (("subclass", D(cfg), "D"), ("list", [], "list")):
            with self.subTest(bad=label):
                with self.assertRaises(TypeError) as cm:
                    pre_agent.context_gate(bad, root, sid, role, root, cfg)
                self.assertEqual(str(cm.exception), "context_gate: cfg must be dict or None, not " + name)

    def test_context_gate_root_exact(self):
        cfg, root, sid, role = self.args_of()

        class S(str):
            pass
        self.assertEqual(pre_agent.context_gate(cfg, root, sid, role, root, cfg), (True, []))
        for label, bad, name in (("subclass", S(root), "S"), ("bytes", root.encode("utf-8"), "bytes")):
            with self.subTest(bad=label):
                with self.assertRaises(TypeError) as cm:
                    pre_agent.context_gate(cfg, bad, sid, role, root, cfg)
                self.assertEqual(str(cm.exception), "context_gate: root must be str, not " + name)

    def test_context_gate_session_id_exact(self):
        cfg, root, sid, role = self.args_of()

        class S(str):
            pass
        self.assertEqual(pre_agent.context_gate(cfg, root, sid, role, root, cfg), (True, []))
        for label, bad, name in (("subclass", S(sid), "S"), ("int", 1, "int")):
            with self.subTest(bad=label):
                with self.assertRaises(TypeError) as cm:
                    pre_agent.context_gate(cfg, root, bad, role, root, cfg)
                self.assertEqual(str(cm.exception), "context_gate: session_id must be str, not " + name)

    def test_context_gate_role_exact(self):
        cfg, root, sid, role = self.args_of()

        class S(str):
            pass
        self.assertEqual(pre_agent.context_gate(cfg, root, sid, role, root, cfg), (True, []))
        self.assertEqual(pre_agent.context_gate(cfg, root, sid, None, root, cfg), (True, []))
        for label, bad, name in (("subclass", S(role), "S"), ("int", 5, "int")):
            with self.subTest(bad=label):
                with self.assertRaises(TypeError) as cm:
                    pre_agent.context_gate(cfg, root, sid, bad, root, cfg)
                self.assertEqual(str(cm.exception), "context_gate: role must be str, not " + name)

    def test_context_gate_receipts_root_exact(self):   # F-20261213-7fef, row H6: the receipts root is exactly a str
        cfg, root, sid, role = self.args_of()

        class S(str):
            pass
        for label, bad, name in (("subclass", S(root), "S"), ("bytes", root.encode("utf-8"), "bytes"), ("None", None, "NoneType")):
            with self.subTest(bad=label):
                with self.assertRaises(TypeError) as cm:
                    pre_agent.context_gate(cfg, root, sid, role, bad, cfg)
                self.assertEqual(str(cm.exception), "context_gate: receipts_root must be str, not " + name)

    def test_context_gate_receipts_cfg_exact(self):   # F-20261213-7fef, row H6: the receipts config is exactly a dict or None
        cfg, root, sid, role = self.args_of()

        class D(dict):
            pass
        for label, bad, name in (("subclass", D(cfg), "D"), ("list", [], "list")):
            with self.subTest(bad=label):
                with self.assertRaises(TypeError) as cm:
                    pre_agent.context_gate(cfg, root, sid, role, root, bad)
                self.assertEqual(str(cm.exception), "context_gate: receipts_cfg must be dict or None, not " + name)
        # None is accepted by the type check: the gate's own line refuses it (H2), the receipts of that root were never recorded
        enforced, fails = pre_agent.context_gate(cfg, root, sid, role, root, None)
        self.assertEqual((enforced, fails), (True, ["FAIL context.input: receipts root %s: its config did not load, so no read "
                                                    "of this session was recorded there; fix its .strict-delivery/config.yml"
                                                    % root]))

    def test_context_gate_receipts_are_loaded_from_the_receipts_root(self):   # F-20261213-7fef, rows H1, H3 at the call
        cfg, root, sid, role = self.args_of()   # `root` holds both reads of session s1, of its own files
        other = self.new_repo(self.uid("rr"), "strict")      # holds no receipt of s1
        ocfg = config.load(other)
        # the required reads are `other`'s (the first root), the receipts are `root`'s: they name root's files, not other's
        self.assertEqual(pre_agent.context_gate(ocfg, other, sid, role, root, cfg),
                         (True, [self.fail_read(other, "docs/a.md"), self.fail_read(other, "docs/b.md")]))
        # the required reads are `root`'s, the receipts are `other`'s: it holds none
        self.assertEqual(pre_agent.context_gate(cfg, root, sid, role, other, ocfg),
                         (True, [self.fail_read(root, "docs/a.md"), self.fail_read(root, "docs/b.md")]))


# ---------------------------------------------------------------------------------------------- G1

class MatrixG1(Env):
    def test_context_matrix_g1(self):   # rows 6-8, 16, 17; group G1
        states = ("complete", "missing one read", "stale (read at older content)", "no receipt file")
        cells = list(itertools.product(BRANCHES, PROFILES, states, (False, True)))   # no filter: every cell is kept
        self.assertEqual(len(cells), 2 * 3 * 4 * 2)
        self.assertEqual(len(cells), 48)
        for branch, profile, state, other in cells:
            with self.subTest(branch=branch, profile=profile, state=state, other=other):
                root = self.repo(profile)
                sid = self.uid("g1")
                fails = self.receipts_state(root, sid, state)
                try:
                    got = seen_view(self.hook(branch, root, sid, other))
                finally:
                    self.put(root, "docs/b.md", B)
                self.assertEqual(got, oracle(profile, fails, self.other_lines(branch, other), self.way(branch)))


# ---------------------------------------------------------------------------------------------- G2

class RaisingG2(Env):
    RAISES = ("GateError (bad --session key)", "GateError (invalid context.yml)", "Exception (OSError inside check)",
              "RecursionError", "BaseExceptionGroup (3.13 only)", "context.enforced ValueError (cfg profile not exact str)",
              "KeyboardInterrupt")

    def exc_of(self, name):
        if name.startswith("Exception"):
            return OSError("boom"), "FAIL context.input: OSError: boom"
        if name == "RecursionError":
            return RecursionError("deep"), "FAIL context.input: RecursionError: deep"
        if name.startswith("BaseExceptionGroup"):
            return builtins.BaseExceptionGroup("g", [OSError("x")]), "FAIL context.input: ExceptionGroup: g (1 sub-exception)"
        return KeyboardInterrupt(), None

    def test_context_raising_g2(self):   # rows 12, 16; group G2
        cells = list(itertools.product(BRANCHES, PROFILES, self.RAISES))
        self.assertEqual(len(cells), 2 * 3 * 7)
        self.assertEqual(len(cells), 42)
        kept = [c for c in cells if c[2] != "KeyboardInterrupt"]    # filter: the interrupt is outside the input class, tested below
        self.assertEqual(len(kept), 2 * 3 * 6)
        self.assertEqual(len(kept), 36)
        for branch, profile, name in kept:
            with self.subTest(branch=branch, profile=profile, raises=name):
                if name.startswith("BaseExceptionGroup") and not HAS_GROUP:
                    self.skipTest("BaseExceptionGroup is absent on Python 3.9")
                self.cell(branch, profile, name)

    def cell(self, branch, profile, name):
        way = self.way(branch)
        if name.startswith("GateError (bad"):
            root = self.repo(profile)
            got = seen_view(self.hook(branch, root, "_" + self.uid("bad")))
            line = "FAIL context.input: " + SESSION_TEXT
            self.assertEqual(got, oracle(profile, [line], [], way))
            return
        if name.startswith("GateError (invalid"):
            root = self.new_repo(self.uid("inv"), profile)
            write(os.path.join(root, ".strict-delivery", "context.yml"), "schema: [\n")
            git(root, "add", ".strict-delivery/context.yml")
            kind, lines = seen_view(self.hook(branch, root, self.uid("g2")))
            self.assertEqual(kind, "deny" if profile == "strict" else "allow")
            gate = lines[:-1] if profile == "strict" else lines
            self.assertEqual(len(gate), 1, lines)
            self.assertTrue(gate[0].startswith(("" if profile == "strict" else WARN) + "FAIL context.input: "), gate[0])
            self.assertIn("context.yml", gate[0])
            if profile == "strict":
                self.assertEqual(lines[-1], way)
            return
        root = self.repo(profile)
        if name.startswith("context.enforced"):
            class Sub(str):
                pass
            for bad in (Sub(profile), 7, None, ["strict"]):
                cfg = dict(config.load(root), profile=bad)
                out, calls = self.spy(branch, self.ctx_of(branch, root, cfg=cfg))
                hook = ("FAIL hook.agent.context: " + PROFILE_TEXT + WAY) if branch == "agent" else (
                    "FAIL hook.bash.context: " + PROFILE_TEXT + "; " + BWAY)
                self.assertEqual(out_view(out), ("deny", [hook]), repr(bad))
                self.assertEqual(calls, [], "the gate is not run when the profile cannot be read")
            return
        exc, line = self.exc_of(name)
        with mock.patch("gates.gate_context.check", side_effect=exc):
            out = self.handle(branch, self.ctx_of(branch, root))
        self.assertEqual(out_view(out), oracle(profile, [line], [], way))

    def test_keyboard_interrupt_propagates(self):   # group G2, the filtered cells: outside the input class
        for branch, profile in itertools.product(BRANCHES, PROFILES):
            with self.subTest(branch=branch, profile=profile):
                root = self.repo(profile)
                with mock.patch("gates.gate_context.check", side_effect=KeyboardInterrupt()):
                    with self.assertRaises(KeyboardInterrupt):
                        self.handle(branch, self.ctx_of(branch, root))

    @unittest.skipUnless(HAS_GROUP, "BaseExceptionGroup is absent on Python 3.9")
    def test_group_holding_an_interrupt_propagates(self):   # a group with a non-Exception leaf is not an input problem
        root = self.repo("strict")
        for branch in BRANCHES:
            with self.subTest(branch=branch):
                exc = builtins.BaseExceptionGroup("g", [KeyboardInterrupt()])
                with mock.patch("gates.gate_context.check", side_effect=exc):
                    with self.assertRaises(builtins.BaseExceptionGroup):
                        self.handle(branch, self.ctx_of(branch, root))

    def test_context_session_digits(self):   # row 10: numeric text of 4300 and 4301 digits
        root = self.repo("strict")
        for digits in (4300, 4301):
            for branch in BRANCHES:
                with self.subTest(digits=digits, branch=branch):
                    sid = "9" * digits
                    out = self.handle(branch, self.ctx_of(branch, root, sid=sid))   # never a ValueError from int()
                    kind, lines = out_view(out)
                    self.assertEqual(kind, "deny")
                    self.assertIn("FAIL context.input: " + SESSION_TEXT, lines)
                    self.assertEqual(lines[-1], self.way(branch))   # the agent's store refuses the id too: its line comes first
                    data = json.dumps(payload("PreToolUse", root, tool_name="Agent", tool_input=tin("p"), session_id=sid))
                    p = run_hook("PreToolUse", data.encode("utf-8"), self.env, FW)
                    self.assertEqual(p.returncode, 2)
                    self.assertIn("session_id must be 1 to 128 letters, digits, '_' or '-'", p.stderr)


# ---------------------------------------------------------------------------------------------- G3

ROLES = ("program_controller", "stream_controller", "controller", "implementer", "implementer_transcription",
         "task_reviewer", "final_reviewer", "final_verifier", "exception_reviewer", "audit_reviewer", "audit_verifier",
         "investigator", "plan_writer", "plan_reviewer", "drafter")


# Group F1a (F-20261210-82nd): which Bash commands are gated as a commit. Dimensions: the git subcommand x where the word
# `commit` sits in the text x the compound form. The filter is explicit (F-20261211-vbth, stream-common :79): every
# (subcommand, place) pair is either a text in F1_TEXT or a reason in F1_DROPPED saying why no text exists (never both, never
# neither: the test checks the whole product). A pair is buildable when git parses a text that holds the word in that place
# and reads it there; a pair git reads as another place (a word after `--` that the command reads as a ref, a key or a
# topic) is dropped, the place it falls into being kept.
F1_SUBS =("commit", "ci (alias: commit)", "log", "lg (alias: log --grep commit)", "show", "config", "branch", "tag",
           "rev-parse", "stash list", "notes", "cherry-pick", "revert", "rebase", "help")
F1_PLACES = ("absent", "the subcommand", "an option value", "a path after --", "a ref name", "a config key")
F1_FORMS = ("plain", "; ls", "&& ls")
F1_TEXT = {
    ("commit", "the subcommand"): "git commit -m m", ("commit", "an option value"): "git commit -m commit",
    ("commit", "a path after --"): "git commit -m m -- commit", ("commit", "a ref name"): "git commit -C commit",
    ("ci (alias: commit)", "the subcommand"): "git ci -m m", ("ci (alias: commit)", "an option value"): "git ci -m commit",
    ("ci (alias: commit)", "a path after --"): "git ci -m m -- commit", ("ci (alias: commit)", "a ref name"): "git ci -C commit",
    ("log", "absent"): "git log --oneline", ("log", "an option value"): "git log --grep commit",
    ("log", "a path after --"): "git log --oneline -- commit", ("log", "a ref name"): "git log commit",
    ("lg (alias: log --grep commit)", "an option value"): "git lg",
    ("lg (alias: log --grep commit)", "a path after --"): "git lg -- commit",
    ("lg (alias: log --grep commit)", "a ref name"): "git lg commit",
    ("show", "absent"): "git show HEAD", ("show", "a path after --"): "git show HEAD -- commit",
    ("show", "a ref name"): "git show commit", ("show", "an option value"): "git show --grep commit HEAD",
    ("config", "absent"): "git config user.name x", ("config", "an option value"): "git config --file commit user.name",
    ("config", "a config key"): "git config alias.commit x",
    ("branch", "absent"): "git branch -v", ("branch", "an option value"): "git branch --contains commit",
    ("branch", "a ref name"): "git branch commit", ("branch", "a path after --"): "git branch -- commit",
    ("tag", "absent"): "git tag -l", ("tag", "an option value"): "git tag -l --contains commit", ("tag", "a ref name"): "git tag commit",
    ("tag", "a path after --"): "git tag -- commit",
    ("rev-parse", "absent"): "git rev-parse HEAD", ("rev-parse", "a ref name"): "git rev-parse commit",
    ("rev-parse", "a path after --"): "git rev-parse HEAD -- commit", ("rev-parse", "an option value"): "git rev-parse --git-path commit",
    ("stash list", "absent"): "git stash list", ("stash list", "an option value"): "git stash list --grep commit",
    ("stash list", "a ref name"): "git stash list commit", ("stash list", "a path after --"): "git stash list -- commit",
    ("notes", "absent"): "git notes list", ("notes", "a ref name"): "git notes list commit",
    ("notes", "an option value"): "git notes --ref commit list", ("notes", "a path after --"): "git notes list -- commit",
    ("cherry-pick", "absent"): "git cherry-pick HEAD",
    ("cherry-pick", "a ref name"): "git cherry-pick commit", ("cherry-pick", "an option value"): "git cherry-pick -m 1 commit",
    ("revert", "absent"): "git revert HEAD",
    ("revert", "a ref name"): "git revert commit", ("revert", "an option value"): "git revert -m 1 commit",
    ("rebase", "absent"): "git rebase main",
    ("rebase", "a ref name"): "git rebase commit", ("rebase", "an option value"): "git rebase --onto commit HEAD",
    ("help", "absent"): "git help", ("help", "a ref name"): "git help commit",
}
# Every dropped pair with its reason (F-20261211-vbth). Checked against git in a scratch repository where the reason says git
# reads the word differently: `git cherry-pick HEAD~1 -- commit` and `git revert --no-commit HEAD -- commit` answer "fatal: bad
# revision 'commit'", `git rebase HEAD -- commit` "no such branch/commit 'commit'", `git help -- commit` and `git help -m commit`
# open the page of `commit`, `git config -- commit` answers "key does not contain a section: commit".
_R_SUB = "the subcommand is %s, not the word: only `commit` has the word as its subcommand"
_R_NOCFG = "takes no config key operand: a config key is only the operand of `git config`"
_R_ALIAS_SUB = "the subcommand is the alias name, not the word"
_R_ALIAS_ABSENT = "the alias expands to a text that holds the word, so the word is never absent"
_R_PATH_REF = "takes no pathspec: git reads the word after -- as a ref (fatal: bad revision), the ref-name place, kept"
F1_DROPPED = {
    ("commit", "absent"): "the subcommand is the word, so it is always present",
    ("commit", "a config key"): _R_NOCFG,
    ("ci (alias: commit)", "absent"): _R_ALIAS_ABSENT, ("ci (alias: commit)", "a config key"): _R_NOCFG,
    ("log", "the subcommand"): _R_SUB % "log", ("log", "a config key"): _R_NOCFG,
    ("lg (alias: log --grep commit)", "absent"): _R_ALIAS_ABSENT,
    ("lg (alias: log --grep commit)", "the subcommand"): _R_ALIAS_SUB,
    ("lg (alias: log --grep commit)", "a config key"): _R_NOCFG,
    ("show", "the subcommand"): _R_SUB % "show", ("show", "a config key"): _R_NOCFG,
    ("config", "the subcommand"): _R_SUB % "config",
    ("config", "a path after --"): "takes no pathspec: git reads the word after -- as the key (error: key does not contain a section), the config-key place, kept",
    ("config", "a ref name"): "takes no ref operand: its only ref is the value of --blob, the option-value place, kept",
    ("branch", "the subcommand"): _R_SUB % "branch", ("branch", "a config key"): _R_NOCFG,
    ("tag", "the subcommand"): _R_SUB % "tag", ("tag", "a config key"): _R_NOCFG,
    ("rev-parse", "the subcommand"): _R_SUB % "rev-parse", ("rev-parse", "a config key"): _R_NOCFG,
    ("stash list", "the subcommand"): _R_SUB % "stash", ("stash list", "a config key"): _R_NOCFG,
    ("notes", "the subcommand"): _R_SUB % "notes", ("notes", "a config key"): _R_NOCFG,
    ("cherry-pick", "the subcommand"): _R_SUB % "cherry-pick", ("cherry-pick", "a path after --"): _R_PATH_REF,
    ("cherry-pick", "a config key"): _R_NOCFG,
    ("revert", "the subcommand"): _R_SUB % "revert", ("revert", "a path after --"): _R_PATH_REF, ("revert", "a config key"): _R_NOCFG,
    ("rebase", "the subcommand"): _R_SUB % "rebase",
    ("rebase", "a path after --"): "takes no pathspec: git reads the word after -- as a branch or commit (fatal: no such branch/commit), the ref-name place, kept",
    ("rebase", "a config key"): _R_NOCFG,
    ("help", "the subcommand"): _R_SUB % "help",
    ("help", "an option value"): "its options take no value: `-m commit` is a flag and a topic, the ref-name place (a help topic), kept",
    ("help", "a path after --"): "takes no pathspec: git reads the word after -- as the topic, the ref-name place, kept",
    ("help", "a config key"): _R_NOCFG,
}

# Group F1b (F-20261211-5fct): a plain git text whose subcommand cannot be resolved. Dimensions: the alias kind x where the
# word `commit` sits (generated by a scratch script, printed here as the table the test types in) x the plain form only
# (the compound forms are F1a's). The filter: a pair is dropped when no text can hold the place (reason in F1B_DROPPED).
F1B_ALIASES = {"ci": "commit", "lg": "log --grep commit", "x": '!git "$@"', "f": '!f() { git "$@"; }; f',
               "y": "!git commit", "e": "!echo hi"}
F1B_KINDS = ("none", "ci", "lg", "x", "f", "y", "e")
F1B_ARGS = ("absent", "as the subcommand", "an operand of another subcommand")
F1B_TEXT = {
    ("none", "absent"): "git status", ("none", "as the subcommand"): "git commit -m m",
    ("none", "an operand of another subcommand"): "git log commit",
    ("ci", "absent"): "git ci -m m", ("ci", "as the subcommand"): "git ci -m commit",
    ("lg", "absent"): "git lg", ("lg", "as the subcommand"): "git lg commit",
    ("x", "absent"): "git x status", ("x", "as the subcommand"): "git x commit -m m",
    ("x", "an operand of another subcommand"): "git x log commit",
    ("f", "absent"): "git f status", ("f", "as the subcommand"): "git f commit -m m",
    ("f", "an operand of another subcommand"): "git f log commit",
    ("y", "absent"): "git y -m m", ("y", "as the subcommand"): "git y commit",
    ("y", "an operand of another subcommand"): "git y log commit",
    ("e", "absent"): "git e", ("e", "as the subcommand"): "git e commit",
    ("e", "an operand of another subcommand"): "git e log commit",
}
F1B_DROPPED = {
    ("ci", "an operand of another subcommand"): "the alias name is the subcommand, so no other subcommand can follow it",
    ("lg", "an operand of another subcommand"): "the alias name is the subcommand, so no other subcommand can follow it",
}
# Plain texts with a wrapper in front of git (F-20261211-5fct, the class's wrapper members): the production reading of each.
F1B_WRAPPERS = ("env git commit -m m", "command git commit -m m", "echo git commit")


class RoleG3(Env):
    def test_roles_tuple_is_dispatch_roles(self):   # G3's role dimension: a new role fails here instead of escaping
        self.assertEqual(ROLES, tuple(dispatch.ROLES))

    def test_commit_classification_f1a(self):   # F-20261210-82nd: gate_context runs exactly for what the commit refusals judge
        # The rule, typed by hand from the finding's class and the plan ("gated commit"): a plain command is a commit when its
        # subcommand, after alias resolution, is `commit` (the reading `commit_refusals` uses for its `-n` step); a text that is
        # not one plain git command whose words hold `commit` is judged by the commit refusals alone, which refuse it as
        # a compound commit, and the context lines follow that refusal. Every other command runs no context gate (as at 952ebbb).
        cells = list(itertools.product(F1_SUBS, F1_PLACES, F1_FORMS))
        self.assertEqual(len(cells), 15 * 6 * 3)
        kept = [c for c in cells if (c[0], c[1]) in F1_TEXT]
        # F-20261211-vbth: the filter is explicit. Every pair of the 15 x 6 product is kept (a text) or dropped (a reason), none
        # in both and none in neither; the 90 pairs are typed by hand as 53 kept and 37 dropped.
        pairs = set(itertools.product(F1_SUBS, F1_PLACES))
        self.assertEqual(len(pairs), 90)
        self.assertEqual(set(F1_TEXT) & set(F1_DROPPED), set())
        self.assertEqual(set(F1_TEXT) | set(F1_DROPPED), pairs)
        self.assertEqual(len(F1_TEXT) + len(F1_DROPPED), 90)
        # hand count of the kept pairs: commit 4, ci 4, log 4, lg 3, show 4, config 3, branch 4, tag 4, rev-parse 4, stash list 4,
        # notes 4, cherry-pick 3, revert 3, rebase 3, help 2
        self.assertEqual(len(F1_TEXT), 4 + 4 + 4 + 3 + 4 + 3 + 4 + 4 + 4 + 4 + 4 + 3 + 3 + 3 + 2)
        self.assertEqual(len(F1_TEXT), 53)
        # hand count of the dropped pairs: commit 2, ci 2, log 2, lg 3, show 2, config 3, branch 2, tag 2, rev-parse 2,
        # stash list 2, notes 2, cherry-pick 3, revert 3, rebase 3, help 4
        self.assertEqual(len(F1_DROPPED), 2 + 2 + 2 + 3 + 2 + 3 + 2 + 2 + 2 + 2 + 2 + 3 + 3 + 3 + 4)
        self.assertEqual(len(F1_DROPPED), 37)
        for pair, why in F1_DROPPED.items():
            self.assertTrue(why and "\n" not in why, pair)    # one line of reason per dropped pair
        self.assertEqual(len(kept), 53 * 3)
        root = self.repo("strict")
        git(root, "config", "alias.ci", "commit")
        git(root, "config", "alias.lg", "log --grep commit")
        for sub, place, form in kept:
            with self.subTest(sub=sub, place=place, form=form):
                text = F1_TEXT[(sub, place)] + ("" if form == "plain" else " " + form)
                if form == "plain":
                    gated = sub in ("commit", "ci (alias: commit)")
                else:
                    gated = place != "absent"     # a compound text holds the word, or it holds no commit at all
                out, calls = self.spy("bash-commit", self.ctx_of("bash-commit", root, sid="f1", command=text))
                self.assertEqual(calls, [["--root", root, "--session", "f1"]] if gated else [], text)
                if not gated and form == "plain":
                    # MF-1 (F-20261213-382q): `git rebase main` moves the protected base: the batch's decided rule (bashpolicy.py
                    # `_update_hit`: rebase with a positional word naming the base; decisions Q11 (b), GP4, GP5) refuses it from
                    # any branch, so the cell expects the base.update line where main's R3.2 expected allow; no other cell changes
                    want = ("deny", [BASE_UPDATE]) if text == "git rebase main" else ("allow", [])
                    self.assertEqual(out_view(out), want, text)

    def test_commit_unresolvable_subcommand_f1b(self):   # F-20261211-5fct: a text whose subcommand cannot be resolved fails closed
        # The rule, typed by hand from the plan (R3.2 gates "the gated commit") and decision 23: one plain git text the commit
        # refusals judge runs the context gate unless its call resolves to a git subcommand other than commit. A `!` alias
        # (`effective_words` counts it as a commit; its subcommand is None) may run a commit, so it is gated whatever the
        # arguments; `ci` resolves to commit; `lg` resolves to log and a text with another subcommand holds no commit.
        cells = list(itertools.product(F1B_KINDS, F1B_ARGS))
        self.assertEqual(len(cells), 7 * 3)
        self.assertEqual(set(F1B_TEXT) & set(F1B_DROPPED), set())
        self.assertEqual(set(F1B_TEXT) | set(F1B_DROPPED), set(cells))
        self.assertEqual(len(F1B_TEXT), 3 + 2 + 2 + 3 + 3 + 3 + 3)   # none, ci, lg, x, f, y, e
        self.assertEqual(len(F1B_DROPPED), 2)
        root = self.repo("strict")
        for name, value in F1B_ALIASES.items():
            git(root, "config", "alias." + name, value)
        for kind, arg in cells:
            if (kind, arg) not in F1B_TEXT:
                continue
            with self.subTest(kind=kind, arg=arg):
                text = F1B_TEXT[(kind, arg)]
                # `f` (`!f() { git "$@"; }; f`) is refused by RULE-A (`write_text_refusals`, a `!` body that is a shell function:
                # `FAIL hook.bash.compound`) before `_judged` runs, at 874f8c3 as now: it gets no context gate, whatever the arguments
                gated = kind in ("ci", "x", "y", "e") or (kind == "none" and arg == "as the subcommand")
                out, calls = self.spy("bash-commit", self.ctx_of("bash-commit", root, sid="f1b", command=text))
                self.assertEqual(calls, [["--root", root, "--session", "f1b"]] if gated else [], text)
                verdict, lines = out_view(out)
                if kind == "y":   # 952ebbb refuses a `!` alias whose body holds the word commit: still there
                    self.assertEqual(verdict, "deny", text)
                    self.assertTrue(any(ln.startswith("FAIL hook.bash.alias") for ln in lines), (text, lines))
                elif kind == "f":
                    self.assertEqual(verdict, "deny", text)
                    self.assertTrue(any(ln.startswith("FAIL hook.bash.compound") for ln in lines), (text, lines))
                else:
                    self.assertEqual((verdict, lines), ("allow", []), text)

    def test_commit_wrapper_texts_f1b(self):   # F-20261211-5fct: wrappers in front of git, each text's call and verdict
        root = self.repo("strict")
        want = {   # text: (plain, call is not None, call.sub is None, gate runs): each typed from the production reading
            "env git commit -m m": (True, True, False, True),   # the call resolves to commit
            "command git commit -m m": (False, False, True, True),   # not one plain text: judged by the compound refusal
            "echo git commit": (True, True, True, True),   # a call with no subcommand (program echo): refused as not git
        }
        self.assertEqual(tuple(want), F1B_WRAPPERS)
        for text, (plain, has_call, no_sub, gated) in want.items():
            with self.subTest(text=text):
                scan = shellscan.scan(text)
                call = git_call(scan, {}) if scan.plain else None
                self.assertEqual((scan.plain, call is not None, call is None or call.sub is None), (plain, has_call, no_sub))
                out, calls = self.spy("bash-commit", self.ctx_of("bash-commit", root, sid="f1w", command=text))
                self.assertEqual(calls, [["--root", root, "--session", "f1w"]] if gated else [], text)
                verdict, lines = out_view(out)
                if text.startswith("env"):
                    self.assertEqual((verdict, lines), ("allow", []))
                elif text.startswith("command"):
                    self.assertEqual(verdict, "deny")
                    self.assertTrue(any(ln.startswith("FAIL hook.bash.compound") for ln in lines), lines)
                else:
                    self.assertEqual(verdict, "deny")
                    self.assertTrue(any(ln.startswith("FAIL hook.bash.not-git") for ln in lines), lines)

    def test_commit_word_without_commit_is_not_gated_through_the_hook(self):   # F-20261210-82nd, the reviewer's reproducers
        root = self.repo("strict")
        sid = self.uid("f1h")
        for command in ("git log --grep commit", "git log --oneline -- commit", "git show commit", "git config alias.commit x"):
            with self.subTest(command=command):
                self.assertEqual(seen_view(self.bash_hook(root, sid, command)), ("allow", []))
        with self.subTest(command="git commit -m m"):   # the control: a commit with the reads missing is still refused
            self.assertEqual(seen_view(self.bash_hook(root, sid, "git commit -m m")),
                             ("deny", [self.fail_read(root, "docs/a.md"), self.fail_read(root, "docs/b.md"), BASH_CTX]))

    def test_context_role_g3(self):   # row 1; group G3
        callers = ("main session",) + ROLES + ("dispatcher record missing",)
        commands = ("git commit", "git status (no commit)", "non-git command")
        text = {"git commit": "git commit -m m", "git status (no commit)": "git status", "non-git command": "ls"}
        self.assertEqual(len(callers), 1 + 15 + 1)
        agent_cells = [("agent", who, "-") for who in callers]
        bash_cells = [("bash-commit", who, c) for who in callers for c in commands]
        self.assertEqual(len(agent_cells), 17)
        self.assertEqual(len(bash_cells), 17 * 3)
        cells = agent_cells + bash_cells
        self.assertEqual(len(cells), 68)
        root = self.repo("strict")
        for branch, who, command in cells:
            with self.subTest(branch=branch, caller=who, command=command):
                sid = self.uid("g3")
                if who == "main session":
                    fields, agent_id = {}, None
                else:
                    fields = self.subagent(root, sid, None if who == "dispatcher record missing" else who)
                    agent_id = "a1"
                ctx = self.ctx_of(branch, root, sid=sid, agent_id=agent_id, command=text.get(command, ""),
                                  transcript=fields.get("transcript_path"))
                out, calls = self.spy(branch, ctx)
                want = ["--root", root, "--session", sid]
                if who in ROLES:
                    want += ["--role", who]    # D-R32-R: no --role for the main session or an unknown dispatcher
                missing = who == "dispatcher record missing"
                if command in ("git status (no commit)", "non-git command"):
                    self.assertEqual(calls, [])   # Q-B5plan-4 (a): only a dispatch or a commit is gated
                elif missing and branch == "bash-commit":
                    # Decision of controller 20, option (A) (on the first implementer's Decision needed, G3 vs G5): a Bash
                    # commit by a subagent with no dispatch record has no bound worktree, so its target is refused by the
                    # existing commit refusal and gate_context is not run (the G5 rule wins: already refused, fail closed)
                    self.assertEqual(calls, [])
                else:
                    self.assertEqual(calls, [want])
                if missing and command != "git status (no commit)" and command != "non-git command":
                    self.assertEqual(out_view(out)[0], "deny")   # the hook's own dispatcher / target refusal stands
                else:
                    self.assertEqual(out_view(out)[0], "allow")

    def test_role_list_is_gated_and_kind_list_is_not(self):   # row 1 through the production entry
        ctx = {"schema": "context/1", "every": [E("docs/a.md")], "kinds": {"plan": [E("docs/k.md")]},
               "roles": {"controller": [E("docs/c.md")], "drafter": [E("docs/d.md")]}}
        root = self.new_repo("roles", "strict", ctx)
        for rel in ("k.md", "c.md", "d.md"):
            self.put(root, "docs/" + rel, b"x\n")
        sid = self.uid("rl")
        self.read(root, sid, "docs/a.md")
        fields = self.subagent(root, sid, "controller")
        p = self.agent_hook(root, sid, fields=fields)
        self.assertEqual(seen_view(p), ("deny", [self.fail_read(root, "docs/c.md"), AGENT_CTX]))
        self.read(root, sid, "docs/c.md")
        self.assertEqual(seen_view(self.agent_hook(root, sid, fields=fields)), ("allow", []))
        # the main session has no role: its list is `every` alone
        sid2 = self.uid("rl")
        self.read(root, sid2, "docs/a.md")
        self.assertEqual(seen_view(self.agent_hook(root, sid2)), ("allow", []))

    def test_context_call_has_no_kind(self):   # row 1
        root = self.repo("strict")
        for branch in BRANCHES:
            with self.subTest(branch=branch):
                out, calls = self.spy(branch, self.ctx_of(branch, root, sid="s1"))
                self.assertEqual(calls, [["--root", root, "--session", "s1"]])
                for flag in ("--kind", "--handoff", "--plan", "--program", "--stream", "--brief"):
                    self.assertNotIn(flag, calls[0])

    def test_context_session_key_passed(self):   # row 9
        root = self.repo("strict")
        for sid in ("s1", "a" * 128, "0-_x", "A_b-9"):
            for branch in BRANCHES:
                with self.subTest(sid=sid, branch=branch):
                    out, calls = self.spy(branch, self.ctx_of(branch, root, sid=sid))
                    self.assertEqual(calls, [["--root", root, "--session", sid]])


# ---------------------------------------------------------------------------------------------- G4

class PathG4(Env):
    def test_context_path_matrix_g4(self):   # rows 11, 16; group G4
        states = ("regular", "symlink to inside", "symlink to outside", "directory", "FIFO", "absent", "non-UTF-8 name")
        moments = ("at the Read", "swapped between the Read and the gate")
        cells = list(itertools.product(states, moments))
        self.assertEqual(len(cells), 7 * 2)
        # filter: a name cannot be swapped to non-UTF-8 in place; the rename case is the `absent` cell with its swap
        kept = [c for c in cells if c != ("non-UTF-8 name", moments[1])]
        self.assertEqual(len(kept), 7 * 2 - 1)
        self.assertEqual(len(kept), 13)
        random.Random(20261210).shuffle(kept)    # seeded: one fixed order, no cell depends on another
        # F-20261210-79q6: the branch dimension (the dispatch gate and the gated commit) over the same kept list
        self.assertEqual(len(kept) * len(BRANCHES) * 2, 13 * 2 * 2)
        for branch in BRANCHES:
            for state, moment in kept:
                for profile in ("strict", "standard"):
                    with self.subTest(branch=branch, state=state, moment=moment, profile=profile):
                        self.cell(state, moment, profile, branch)

    def cell(self, state, moment, profile, branch="agent"):
        ctx = {"schema": "context/1", "every": [E("docs/t.md")]}
        root = self.new_repo(self.uid("g4"), profile, ctx)
        out_dir = os.path.join(self.tmp, "outside-" + self.uid("o"))
        os.mkdir(out_dir)
        T = os.path.join(root, "docs", "t.md")
        sid = self.uid("g4")
        swapped = moment != "at the Read"
        fail_t = lambda why: "FAIL context.read.%s: %s" % (T, why)
        file_t = "FAIL context.file.%s: not a readable regular file now" % T
        fails = []
        if state == "regular":
            self.put(root, "docs/t.md", b"t\n")
            self.read(root, sid, "docs/t.md")
            if swapped:
                self.put(root, "docs/t.md", b"t2\n")
                fails = [fail_t("read at %s, now %s: read it again" % (SHA(b"t\n"), SHA(b"t2\n")))]
        elif state in ("symlink to inside", "symlink to outside"):
            base = root + "/docs" if state == "symlink to inside" else out_dir
            self.put(base, "real.md", b"t\n")
            self.put(base, "other.md", b"o\n")
            os.symlink(os.path.join(base, "real.md"), T)
            self.read(root, sid, "docs/t.md")        # the receipt holds the realpath of the link's target
            if swapped:
                os.rename(T, T + ".old")
                os.symlink(os.path.join(base, "other.md"), T)
                fails = ["FAIL context.read.%s: not read in this session" % os.path.realpath(os.path.join(base, "other.md"))]
        elif state in ("directory", "FIFO", "absent"):
            if swapped:
                self.put(root, "docs/t.md", b"t\n")
                self.read(root, sid, "docs/t.md")
                os.rename(T, T + ".old")
            if state == "directory":
                os.mkdir(T)
            elif state == "FIFO":
                os.mkfifo(T)
            fails = [file_t]
        else:   # non-UTF-8 name, at the Read: a link whose target is named with bytes that are not UTF-8
            os.symlink(os.path.join(os.fsencode(root), b"docs", b"\xff-target"), os.fsencode(T))
            kind, lines = seen_view(self.hook(branch, root, sid))
            expect = oracle(profile, ["X"], [], self.way(branch))
            self.assertEqual(kind, expect[0])
            gate = [ln for ln in lines if ln != self.way(branch)]
            self.assertEqual(len(gate), 1, lines)
            self.assertTrue(gate[0].startswith(("" if profile == "strict" else WARN) + "FAIL context.file."), gate[0])
            self.assertTrue(gate[0].endswith(": not a readable regular file now"), gate[0])
            self.assertEqual(lines[-1] == self.way(branch), profile == "strict")
            return
        self.assertEqual(seen_view(self.hook(branch, root, sid)), oracle(profile, fails, [], self.way(branch)))

    def test_outside_unread_read_fails(self):   # row 16: a required read resolving outside the tree, never read
        ctx = {"schema": "context/1", "every": [E("docs/t.md")]}
        for branch in BRANCHES:   # F-20261210-79q6: on both branches
            for profile in ("strict", "standard", "light"):
                with self.subTest(branch=branch, profile=profile):
                    root = self.new_repo(self.uid("out"), profile, ctx)
                    out_dir = os.path.join(self.tmp, "outside-" + self.uid("o"))
                    os.mkdir(out_dir)
                    self.put(out_dir, "o.md", b"o\n")
                    os.symlink(os.path.join(out_dir, "o.md"), os.path.join(root, "docs", "t.md"))
                    got = seen_view(self.hook(branch, root, self.uid("o")))
                    self.assertEqual(got, oracle(profile, ["FAIL context.read.%s/o.md: not read in this session" % out_dir],
                                                 [], self.way(branch)))

    def test_context_unicode_name(self):   # row 11: U+1FAE8, a code point whose category differs between 3.9 and 3.13
        name = "docs/\U0001fae8.md"
        ctx = {"schema": "context/1", "every": [{"path": name, "why": "w"}]}
        root = self.new_repo(self.uid("uni"), "strict", ctx)
        self.put(root, name, b"u\n")
        sid = self.uid("u")
        # the gate's printable table is its own (print_table), so U+1FAE8 is refused as a path on both interpreters
        want = "FAIL context.input: .strict-delivery/context.yml: every.0.path: path holds a character that is not printable"
        for branch in BRANCHES:
            with self.subTest(branch=branch):
                self.assertEqual(seen_view(self.hook(branch, root, sid)), ("deny", [want, self.way(branch)]))

    def test_context_paths_overlap(self):   # row 15: two configured paths equal, or one inside the other (F-20261210-79q6)
        shared = ".strict-delivery/state/shared"
        inner = shared + "/inner"
        # arrangement -> (the paths config, the files that exist, the lines the gate gives, typed by hand: a path read in
        # twice by the same name is one line, two different files are two lines in the order of `every`)
        # F-20261216-i7zq: the nested arrangement makes index.regenerate refuse (the decisions directory holds a directory,
        # the plan folder), so the gate's lines are preceded by that one `context.index` line (index's own text, typed by hand)
        nested_index = ("FAIL context.index: %s: not a regular file named <id>.yml (only index.yml and in-force.md are allowed "
                        "besides records)" % inner)
        arrangements = {
            "equal": ({"decisions": shared, "plan_state": shared}, [shared + "/in-force.md"], [shared + "/in-force.md"], []),
            "nested": ({"decisions": shared, "plan_state": inner}, [shared + "/in-force.md", inner + "/in-force.md"],
                       [shared + "/in-force.md", inner + "/in-force.md"], [nested_index]),
        }
        ctx = {"schema": "context/1", "every": [E("{paths.decisions}/in-force.md"), E("{paths.plan_state}/in-force.md")]}
        for branch in BRANCHES:
            for name, (paths, files, lines, index_lines) in arrangements.items():
                with self.subTest(branch=branch, arrangement=name):
                    root = self.new_repo(self.uid("ov"), "light", ctx, {"paths": paths})
                    for rel in files:
                        self.put(root, rel, b"x\n")
                    # light: gate_dispatch does not run, so the shared directory is not read as decisions
                    got = seen_view(self.hook(branch, root, self.uid("ov")))
                    self.assertEqual(got, ("allow", [WARN + ln for ln in index_lines]
                                           + [WARN + "FAIL context.read.%s/%s: not read in this session" % (root, rel)
                                              for rel in lines]))


# ---------------------------------------------------------------------------------------------- G5

class RootG5(Env):
    def test_context_commit_root_g5(self):   # row 1, D-R32-T; group G5
        targets = ("hook root", "git -C <other worktree of this repo>", "cd <other worktree> && git commit",
                   "target unresolved")
        self.assertEqual(len(targets), 4)
        root = self.repo("strict")
        W = os.path.join(self.work, "W")
        git(root, "worktree", "add", "-q", "-b", "wb", W)
        W = os.path.realpath(W)
        for target in targets:
            with self.subTest(target=target):
                sid = self.uid("g5")
                bound = root if target == "hook root" else W
                fields = self.subagent(bound, sid, "implementer")
                command = {"hook root": "git commit -m m", "git -C <other worktree of this repo>": "git -C %s commit -m m" % W,
                           "cd <other worktree> && git commit": "cd %s && git commit -m m" % W,
                           "target unresolved": "git -C %s/nonexistent commit -m m" % self.tmp}[target]
                ctx = self.ctx_of("bash-commit", root, sid=sid, agent_id="a1", command=command, transcript=fields["transcript_path"])
                out, calls = self.spy("bash-commit", ctx)
                if target == "target unresolved":
                    self.assertEqual(calls, [])
                    self.assertEqual(out_view(out)[0], "deny")   # refused by the commit refusals, not by the context gate
                else:
                    self.assertEqual(calls, [["--root", bound, "--session", sid, "--role", "implementer"]])
                    self.assertEqual(out_view(out), ("allow", []))

    def test_target_profile_decides(self):   # D-R32-T: the profile of the target root, not the hook root's
        root = self.repo("strict")
        W = os.path.join(self.work, "WL")
        git(root, "worktree", "add", "-q", "-b", "wl", W)
        W = os.path.realpath(W)
        write_record(W, ".strict-delivery/config.yml", dict(minimal_config(), profile="light"))
        git(W, "add", "-A")
        git(W, "-c", "core.hooksPath=/dev/null", "commit", "-q", "-m", "light")
        sid = self.uid("tp")
        fields = self.subagent(W, sid, "implementer")
        ctx = self.ctx_of("bash-commit", root, sid=sid, agent_id="a1", command="git -C %s commit -m m" % W,
                          transcript=fields["transcript_path"])
        out = self.handle("bash-commit", ctx)    # the real gate: W has no docs/a.md and docs/b.md
        lines = ["FAIL context.file.%s/docs/a.md: not a readable regular file now" % W,
                 "FAIL context.file.%s/docs/b.md: not a readable regular file now" % W]
        self.assertEqual(out_view(out), ("allow", [WARN + ln for ln in lines]))
        git(W, "-c", "core.hooksPath=/dev/null", "commit", "-q", "--allow-empty", "-m", "again")

    def test_non_plain_commit_gets_context_lines_after_the_compound_refusal(self):   # F-20261210-79q6 (F3b)
        # A text that is not one plain git command and holds `commit` is refused as a compound commit (existing line); the
        # context lines follow it (D-R32-W: whatever else the hook decides): strict adds the gate lines and the way-out line,
        # light prints the gate lines as warnings.
        compound = "FAIL hook.bash.compound: git commit runs as its own command (operator ;); " + BWAY
        for profile in ("strict", "light"):
            with self.subTest(profile=profile):
                root = self.repo(profile)
                self.read(root, "s1", "docs/a.md")
                got = seen_view(self.bash_hook(root, "s1", "git commit -m m; ls"))
                self.assertEqual(got, oracle(profile, [self.fail_read(root, "docs/b.md")], [compound], BASH_CTX))

    def test_non_plain_commit_role_is_the_dispatch_records(self):   # F-20261210-xpds on the non-plain line: D-R32-R
        root = self.repo("strict")
        for who, record_role in (("a record", "implementer"), ("no record", None)):
            with self.subTest(caller=who):
                sid = self.uid("np")
                fields = self.subagent(root, sid, record_role)
                ctx = self.ctx_of("bash-commit", root, sid=sid, agent_id="a1", command="git commit -m m; ls",
                                  transcript=fields["transcript_path"])
                out, calls = self.spy("bash-commit", ctx)
                want = ["--root", root, "--session", sid] + (["--role", record_role] if record_role else [])
                self.assertEqual(calls, [want])
                self.assertEqual(out_view(out)[0], "deny")   # the compound refusal stands

    def test_assignments_only_text_is_judged_as_non_plain(self):   # F-20261210-82nd: `git` and `commit` words, no program word
        # The scanner calls an assignment-only text not plain (reason `assignment`), so the commit refusals refuse it as a
        # compound commit and the context lines follow, as for any non-plain text with the word (no call object is reached).
        root = self.repo("strict")
        out, calls = self.spy("bash-commit", self.ctx_of("bash-commit", root, sid="as", command="x=git y=commit"))
        self.assertEqual(calls, [["--root", root, "--session", "as"]])
        self.assertEqual(out_view(out), ("deny", ["FAIL hook.bash.compound: git commit runs as its own command (assignment); "
                                                  + BWAY]))


# ---------------------------------------------------------------------------------------------- F-20261213-7fef

COMPOUND = "FAIL hook.bash.compound: git commit runs as its own command (operator ;); " + BWAY
# Generated product of the finding's class (stream-common :79): the top level of the hook input's cwd (where the PostToolUse Read
# hook writes the receipts) x the commit text x the copy of docs/a.md the session read. The subagent is bound to the worktree the
# commit text names (a subagent may write only in its bound worktree, so the bound worktree is the commit's target); the compound
# text is judged at the hook root, so it is bound to the cwd's top level. Filter: no cell is unbuildable (each of the 20 holds a
# buildable repository, binding and text: `cd W` and `git -C W` from a cwd that is already W name that same worktree), so none
# is dropped.
F7_CWDS = ("R", "W")
F7_TEXTS = {   # text: (the command with R and W given, where the gate loads the required reads: "cwd", "R" or "W")
    "plain": ("git commit -m m", "cwd"),
    "git -C W": ("git -C {W} commit -m m", "W"),
    "cd W &&": ("cd {W} && git commit -m m", "W"),
    "git -C R": ("git -C {R} commit -m m", "R"),
    "compound": ("git commit -m m; ls", "cwd"),
}
F7_COPIES = ("R", "W")


def f7_gate_at(cwd_top, text):
    """The worktree whose required reads the gate wants for the commit ``text`` run from ``cwd_top``."""
    where = F7_TEXTS[text][1]
    return cwd_top if where == "cwd" else where


class ReceiptsRootF7fef(Env):
    """F-20261213-7fef: the receipts the Read hook writes are the ones the commit gate reads (spec section 9: "It checks the
    reads of the session making the dispatch or commit"), while the required reads, their paths and the profile are the
    commit target's (D-R32-T). Every case runs the real PostToolUse Read hook and then the real PreToolUse Bash hook on a
    temporary repository R with a linked worktree W. Expected lines are typed by hand from the spec sentence."""

    def pair(self, profile, ctx=None, cfg_extra=None):
        """``(R, W)``: a repository and a linked worktree, each holding its own untracked copy of ``docs/a.md``."""
        name = self.uid("f7")
        R = self.new_repo(name, profile, ctx or {"schema": "context/1", "every": [E("docs/a.md")]}, cfg_extra)
        W = os.path.join(self.work, name + "-W")
        git(R, "worktree", "add", "-q", "-b", "wb-" + name, W)
        W = os.path.realpath(W)
        self.put(W, "docs/a.md", A)
        return R, W

    def read_hook(self, cwd, sid, path, fields):
        return run_hook("PostToolUse", payload("PostToolUse", cwd, tool_name="Read", session_id=sid,
                                               tool_input={"file_path": path}, **fields), self.env, FW)

    def test_receipts_root_product_f7fef(self):   # rows H1, H4 (the compound text, hook root), H8 (equal roots, linked worktree)
        cells = list(itertools.product(PROFILES, F7_CWDS, F7_TEXTS, F7_COPIES))
        self.assertEqual(len(cells), 3 * 2 * 5 * 2)   # 60 cells
        # Filter (a cost cut, not an unbuildable cell): under light and standard only the cells that read the target's copy are
        # kept (they must print no warning, spec section 9); the 20 others print the gate's lines as warnings, the text the
        # module's existing tests pin and strict's 10 refused cells pin here for the same cells. 20 strict + 10 + 10.
        kept = [c for c in cells if c[0] == "strict" or c[3] == f7_gate_at(c[1], c[2])]
        self.assertEqual(len(kept), 20 + 10 + 10)
        pairs = {profile: self.pair(profile) for profile in PROFILES}
        for profile, cwd_top, text, copy in kept:
            with self.subTest(profile=profile, cwd=cwd_top, text=text, copy=copy):
                R, W = pairs[profile]
                tops = {"R": R, "W": W}
                command = F7_TEXTS[text][0]
                gate_at = f7_gate_at(cwd_top, text)
                sid = self.uid("f7s")
                fields = self.subagent(tops[gate_at], sid, "implementer")
                p = self.read_hook(tops[cwd_top], sid, tops[copy] + "/docs/a.md", fields)
                self.assertEqual((p.returncode, p.stdout, p.stderr), (0, "", ""))
                got = seen_view(self.bash_hook(tops[cwd_top], sid, command.format(R=R, W=W), fields=fields))
                # spec section 9: the gate checks the reads of the session; it wants the target's copy, read or not
                fails = [] if copy == gate_at else [self.fail_read(tops[gate_at], "docs/a.md")]
                want = oracle(profile, fails, [COMPOUND] if text == "compound" else [], BASH_CTX)
                self.assertEqual(got, want)

    # -- H2: the hook root's receipts cannot be used: refused (strict) or warned, never read from the target's file
    F7_UNUSABLE = ("config does not load", "file is a symlink", "file is a directory", "file is a FIFO", "file has a wrong header")

    def test_receipts_root_unusable_h2(self):
        REMEDY = "; delete it to start the session's receipts again"
        for profile in PROFILES:
            for state in self.F7_UNUSABLE:
                with self.subTest(profile=profile, state=state):
                    R, W = self.pair(profile)
                    sid = self.uid("f7u")
                    self.read(W, sid, "docs/a.md")    # the TARGET's receipt file holds the read: a fallback to it would pass
                    shown = ".strict-delivery/receipts/%s.yml" % sid
                    mine = os.path.join(R, shown)
                    if state == "config does not load":
                        cfg_path = os.path.join(R, ".strict-delivery", "config.yml")
                        os.rename(cfg_path, os.path.join(self.tmp, "config.moved-" + sid))
                        os.mkfifo(cfg_path)     # a config that is not a regular file cannot load (as test_commit_config_unloadable)
                        line = ("FAIL context.input: receipts root %s: its config did not load, so no read of this session was "
                                "recorded there; fix its .strict-delivery/config.yml" % R)
                    else:
                        os.makedirs(os.path.dirname(mine), exist_ok=True)
                        if state == "file is a symlink":
                            self.put(self.tmp, "elsewhere.yml", b"schema: receipt/1\nreads:\n")
                            os.symlink(os.path.join(self.tmp, "elsewhere.yml"), mine)
                            line = "FAIL context.input: %s: is a symlink; receipt files must be regular files%s" % (shown, REMEDY)
                        elif state == "file is a directory":
                            os.mkdir(mine)
                            line = "FAIL context.input: %s: is not a regular file; receipt files must be regular files%s" % (shown, REMEDY)
                        elif state == "file is a FIFO":
                            os.mkfifo(mine)
                            line = "FAIL context.input: %s: is not a regular file; receipt files must be regular files%s" % (shown, REMEDY)
                        else:
                            self.put(os.path.dirname(mine), sid + ".yml", b"schema: receipt/9\nreads:\n")
                            line = None
                    fields = self.subagent(W, sid, "implementer")
                    got = seen_view(self.bash_hook(R, sid, "git -C %s commit -m m" % W, fields=fields))
                    if line is None:     # the schema's own sentence is not retyped here: the one gate line names the file
                        self.assertEqual(got[0], "deny" if profile == "strict" else "allow")
                        gate = [ln for ln in got[1] if "FAIL context.input" in ln]
                        self.assertEqual(len(gate), 1, got)
                        self.assertTrue(gate[0].replace(WARN, "").startswith("FAIL context.input: " + shown + ": "), gate[0])
                        self.assertTrue(gate[0].endswith(REMEDY), gate[0])
                        self.assertEqual(got[1][-1] == BASH_CTX, profile == "strict")
                    else:
                        self.assertEqual(got, oracle(profile, [line], [], BASH_CTX))

    # -- H3: the hook root's paths.receipts differs from the target's; the target keeps its reads and its profile
    def test_two_configs_differ_h3(self):
        R, W = self.pair("strict")
        write_record(W, ".strict-delivery/config.yml", dict(minimal_config(), profile="strict", paths={"receipts": "rcpt-w"}))
        write_record(W, ".strict-delivery/context.yml",
                     {"schema": "context/1", "every": [E("docs/a.md"), E("docs/w.md")]})
        git(W, "add", ".strict-delivery")
        git(W, "-c", "core.hooksPath=/dev/null", "commit", "-q", "-m", "w config")
        self.put(W, "docs/w.md", B)
        for reads, fails in ((("docs/a.md", "docs/w.md"), []), (("docs/a.md",), [self.fail_read(W, "docs/w.md")])):
            with self.subTest(reads=reads):
                sid = self.uid("f7c")
                fields = self.subagent(W, sid, "implementer")
                for rel in reads:
                    p = self.read_hook(R, sid, os.path.join(W, rel), fields)
                    self.assertEqual((p.returncode, p.stdout, p.stderr), (0, "", ""))
                self.assertTrue(os.path.isfile(os.path.join(R, ".strict-delivery", "receipts", sid + ".yml")))   # R's own place
                self.assertFalse(os.path.exists(os.path.join(W, "rcpt-w")))
                got = seen_view(self.bash_hook(R, sid, "git -C %s commit -m m" % W, fields=fields))
                self.assertEqual(got, oracle("strict", fails, [], BASH_CTX))
        # the profile is the target's: W is light, R is strict, one required read of W missing
        write_record(W, ".strict-delivery/config.yml", dict(minimal_config(), profile="light", paths={"receipts": "rcpt-w"}))
        git(W, "add", ".strict-delivery")
        git(W, "-c", "core.hooksPath=/dev/null", "commit", "-q", "-m", "w light")
        sid = self.uid("f7c")
        fields = self.subagent(W, sid, "implementer")
        self.assertEqual(self.read_hook(R, sid, os.path.join(W, "docs/a.md"), fields).returncode, 0)
        got = seen_view(self.bash_hook(R, sid, "git -C %s commit -m m" % W, fields=fields))
        self.assertEqual(got, oracle("light", [self.fail_read(W, "docs/w.md")], [], BASH_CTX))

    # -- H4: the Agent branch reads the receipts at the hook root and keeps its verdicts
    def test_agent_dispatch_unchanged_h4(self):
        R, W = self.pair("strict")
        for copy in ("R", "W"):
            with self.subTest(copy=copy):
                sid = self.uid("f7a")
                top = {"R": R, "W": W}[copy]
                for rel in ("docs/a.md",):
                    p = self.read_hook(R, sid, os.path.join(top, rel), {})
                    self.assertEqual((p.returncode, p.stdout, p.stderr), (0, "", ""))
                got = seen_view(self.agent_hook(R, sid))
                want = ("allow", []) if copy == "R" else ("deny", [self.fail_read(R, "docs/a.md"), AGENT_CTX])
                self.assertEqual(got, want)

    # -- H5: the session key forms the hooks accept reach the same receipt file in both hooks
    def test_session_key_forms_h5(self):
        R, W = self.pair("strict")
        for sid in ("s", "a" * 128, "0-_x", "A_b-9"):
            with self.subTest(sid=sid[:8]):
                fields = self.subagent(W, sid, "implementer")
                p = self.read_hook(R, sid, os.path.join(W, "docs/a.md"), fields)
                self.assertEqual((p.returncode, p.stdout, p.stderr), (0, "", ""))
                self.assertTrue(os.path.isfile(os.path.join(R, ".strict-delivery", "receipts", sid + ".yml")))
                self.assertEqual(seen_view(self.bash_hook(R, sid, "git -C %s commit -m m" % W, fields=fields)), ("allow", []))

    # -- H8: a target outside the hook root's repository is refused as before, and no receipt is read for it
    def test_target_outside_the_repository_h8(self):
        R, W = self.pair("strict")
        X = os.path.join(self.work, "X")
        os.mkdir(X)
        make_repo(X, dict(minimal_config(), profile="strict"))
        X = os.path.realpath(X)
        sid = self.uid("f7o")
        fields = self.subagent(R, sid, "implementer")
        got = seen_view(self.bash_hook(R, sid, "git -C %s commit -m m" % X, fields=fields))
        self.assertEqual(got[0], "deny")
        self.assertEqual(got[1][0], "FAIL hook.bash.target: %s is not a worktree this caller may write in (allowed: %s); %s"
                         % (X, R, BWAY))
        self.assertEqual([ln for ln in got[1] if "context" in ln], [])    # no context gate ran for it
        self.assertFalse(os.path.exists(os.path.join(R, ".strict-delivery", "receipts")))


# ---------------------------------------------------------------------------------------------- the rest

class Misc(Env):
    def test_agent_handle_ctx_exact_type(self):   # row 13 (row 14 is the existing ET33 test, tests/test_bashpolicy.py test_exact_types_handle_ctx)
        root = self.repo("strict")
        self.read(root, "s1", "docs/a.md", "docs/b.md")
        good = self.ctx_of("agent", root)
        self.assertEqual(out_view(self.handle("agent", good)), ("allow", []))

        class Sub(HookContext):
            pass
        sub = Sub(**{f: getattr(good, f) for f in good.__dataclass_fields__})
        for label, bad in (("subclass", sub), ("None", None), ("dict", dict(good.__dict__))):
            with self.subTest(bad=label):
                with self.assertRaises(TypeError) as cm:
                    pre_agent.handle(bad)
                self.assertEqual(str(cm.exception), "ctx must be a HookContext")

    def test_light_context_warns_without_dispatch_gate(self):   # row 17
        root = self.repo("light")
        self.read(root, "s1", "docs/a.md")
        calls = []

        def dispatch_spy(args):
            calls.append(args)
            return self.dispatch_pass(args)
        with mock.patch("gates.hooks.pre_agent.gate_dispatch.check", dispatch_spy):
            out = pre_agent.handle(self.ctx_of("agent", root, sid="s1"))
        self.assertEqual(calls, [])    # dispatch.required is False: light with no live program
        self.assertEqual(out_view(out), ("allow", [WARN + self.fail_read(root, "docs/b.md")]))

    def test_warnings_survive_a_failed_session_write(self):   # D-R32-W on the lock-exit path
        root = self.repo("standard")
        self.read(root, "s1", "docs/a.md")
        with mock.patch("gates.lib.session._write", side_effect=session.SessionUnavailable("disk full")):
            out = self.handle("agent", self.ctx_of("agent", root, sid="s1"))
        self.assertEqual(out_view(out), ("deny", ["FAIL hook.agent.session: disk full" + WAY,
                                                  WARN + self.fail_read(root, "docs/b.md")]))

    def test_commit_config_unloadable_no_context_gate(self):   # R32-B1: the config line alone refuses; the gate is not asked
        root = self.new_repo(self.uid("cfgx"), "strict")
        cfg_path = os.path.join(root, ".strict-delivery", "config.yml")
        os.rename(cfg_path, os.path.join(self.tmp, "config.moved"))
        os.mkfifo(cfg_path)    # as test_hook_bash HR3: a config that is not a regular file cannot load
        p = self.bash_hook(root, "s1", "git commit -m m")
        self.assertEqual((p.returncode, p.stdout), (2, ""))
        self.assertEqual(p.stderr, "FAIL hook.bash.config: .strict-delivery/config.yml: cannot read file "
                                   "(not a regular file); no commit runs until the config loads; fix the config file, or "
                                   "the human can run the command with the ! prefix\n")   # no hook.bash.context line, no gate line

    def test_commit_record_lost_between_state_accesses(self):   # R32-B3, F-20261210-xpds (F2a): one store access per commit
        # Changed pin (fix round 1): at 07d5fa3 this test pinned "the store gone after the commit refusals: allowed, the gate
        # gets no --role" (the role was read in a second store access that failed open). The role is now read from the one
        # access the commit refusals made (module docstring: "entered once"), so a store that goes away after it cannot
        # change the role: the gate still gets `--role implementer`, and the store is entered once, never twice.
        root = self.repo("strict")
        sid = self.uid("lost")
        fields = self.subagent(root, sid, "implementer")
        ctx = self.ctx_of("bash-commit", root, sid=sid, agent_id="a1", transcript=fields["transcript_path"])
        want = [["--root", root, "--session", sid, "--role", "implementer"]]
        entered, armed, real_refusals, real_locked = [], [], pre_bash.commit_refusals, session.locked

        def refusals(*args, **kw):
            lines = real_refusals(*args, **kw)
            armed.append(True)     # from here on the store is gone: a second access would find no record
            return lines

        def locked(env, key):
            if armed:
                raise session.SessionUnavailable("store gone")
            entered.append(key)
            return real_locked(env, key)
        with mock.patch("gates.hooks.pre_bash.commit_refusals", refusals), mock.patch("gates.lib.session.locked", locked):
            out, calls = self.spy("bash-commit", ctx)
        self.assertEqual(armed, [True])
        self.assertEqual(entered, [sid])    # entered once
        self.assertEqual((out_view(out), calls), (("allow", []), want))   # the role of the one record read

    def test_commit_store_entered_once(self):   # F2a: no second entry on the unmocked path either
        root = self.repo("strict")
        sid = self.uid("once")
        fields = self.subagent(root, sid, "implementer")
        ctx = self.ctx_of("bash-commit", root, sid=sid, agent_id="a1", transcript=fields["transcript_path"])
        entered, real_locked = [], session.locked

        def locked(env, key):
            entered.append(key)
            return real_locked(env, key)
        with mock.patch("gates.lib.session.locked", locked):
            out, calls = self.spy("bash-commit", ctx)
        self.assertEqual(entered, [sid])
        self.assertEqual(calls, [["--root", root, "--session", sid, "--role", "implementer"]])

    def test_every_policy_of_a_call_shares_one_store_entry(self):   # MF-2 (F-20261213-83zn): the list rules read the commit's record
        # The rule, quoted from pre_bash.py `_state_access` (F-20261210-xpds): the session store is "entered only for a subagent
        # ..., and once per callable: the first answer is kept ..., so the commit refusals and the context gate read one record".
        # One Bash hook call builds one callable that every Policy of the call shares (`p0`, `target`, the list rules' `p`, the
        # gh policy); a bound agent's text of each kind enters the store at most once. Hand-typed counts: the commit, the push
        # and the fetch read the record once (the ref rule reads it); `gh pr merge 1` in its cd form reads none.
        root = self.repo("strict")
        sid = self.uid("shared")
        fields = self.subagent(root, sid, "implementer")
        real_locked = session.locked
        for command, want in (("git commit -m m", 1), ("git push origin HEAD", 1), ("git fetch origin main:x", 1),
                              ("cd %s && gh pr merge 1" % root, 0)):
            with self.subTest(command=command):
                ctx = self.ctx_of("bash-commit", root, sid=sid, agent_id="a1", transcript=fields["transcript_path"], command=command)
                entered = []

                def locked(env, key):
                    entered.append(key)
                    return real_locked(env, key)
                with mock.patch("gates.lib.session.locked", locked):
                    self.spy("bash-commit", ctx)
                self.assertEqual(entered, [sid] * want)

    def test_commit_store_down_refused_before_the_gate(self):   # F2a: the store failing at the one access
        root = self.repo("strict")
        sid = self.uid("down")
        fields = self.subagent(root, sid, "implementer")
        ctx = self.ctx_of("bash-commit", root, sid=sid, agent_id="a1", transcript=fields["transcript_path"])

        def locked(env, key):
            raise session.SessionUnavailable("store gone")
        with mock.patch("gates.lib.session.locked", locked):
            out, calls = self.spy("bash-commit", ctx)
        self.assertEqual(calls, [])     # the target is refused first (no worktree is known without the store): no role-less gate
        kind, lines = out_view(out)
        self.assertEqual(kind, "deny")
        self.assertTrue(lines[0].startswith("FAIL hook.bash.target: "), lines)

    def test_store_down_still_gates_context(self):   # the store is unavailable: the context gate still runs
        root = self.repo("strict")
        env = {k: v for k, v in self.env.items() if k != "CLAUDE_PLUGIN_DATA"}
        p = self.agent_hook(root, "s1", env=env)
        kind, lines = seen_view(p)
        self.assertEqual(kind, "deny")
        self.assertIn(self.fail_read(root, "docs/a.md"), lines)
        self.assertEqual(lines[-1], AGENT_CTX)


# ---------------------------------------------------------------------------------------------- F-20261216-i7zq

DECD = ".strict-delivery/state/decisions"
IN_FORCE = DECD + "/in-force.md"
REGEN = "; run 'python3 -m gates index' to regenerate"      # D-2
GENERATED = (DECD + "/index.yml", ".strict-delivery/state/findings/index.yml", IN_FORCE, "docs/strict-delivery/INDEX.md")
IN_FORCE_EMPTY = ("<!-- schema: in-force/1 -->\n# In-force decisions (generated; do not edit)\n\n"
                  "| id | topics | rule | landed_in |\n|---|---|---|---|\n")
DEC_ID = "DEC-20261031-a2b3"


def decision_row(**over):
    """A valid answered, lasting decision record (spec section 5's decision/2 fields), as tests/test_index.py's ``lasting``."""
    row = {"schema": "decision/2", "id": DEC_ID, "status": "answered", "class": "scope", "question": "Keep X?",
           "options": [{"label": "yes", "cost": "none"}, {"label": "no", "cost": "some"}], "asked_at": "a1b2c3d",
           "asked_by": "agent", "topics": ["ids"], "applies_to": [], "checked_against": [], "effect": "lasting",
           "answer": "Yes", "answered_at": {"at": "a1b2c3d", "by": "who@example.invalid"}, "rule": "rule text",
           "landed_in": ["CLAUDE.md"]}
    row.update(over)
    return row


class RegenerateI7zq(Env):
    """F-20261216-i7zq: the context gate regenerates the generated files at its target root before it reads them (spec
    spec :235-237: "The SessionStart hook, ``python3 -m gates index`` and CI (when installed) regenerate the generated files
    before use"; owner Q-PLG-FIX (a), 2026-12-16, "the plan's form"; plan :3334, ruling (3a): "``in-force.md``, regenerated
    first"). Every case runs a context.yml that names ``{paths.decisions}/in-force.md``, in a repository with no decisions
    directory (a linked worktree, or a plugin enabled mid-session, that no SessionStart reached). The expected lines are
    typed by hand from the gate's own line forms.

    PC1 rows (4300/4301-digit text, a Unicode-version code point, BaseExceptionGroup): not applicable. The change adds no
    parse; the one ``except`` clause of ``context_gate`` is ``except Exception`` (r8by: an interrupt and ``SystemExit`` propagate,
    every other exception is one ``FAIL context.index:`` line); every message is ``safe_text`` of that exception."""

    def idx_repo(self, profile="strict"):
        return self.new_repo(self.uid("i7"), profile, {"schema": "context/1", "every": [E("{paths.decisions}/in-force.md")]})

    def absent(self, root, *rels):
        for rel in rels:
            self.assertFalse(os.path.lexists(os.path.join(root, *rel.split("/"))), rel)

    def slurp(self, root, rel):
        with open(os.path.join(root, *rel.split("/")), "rb") as fh:
            return fh.read()

    def test_commit_regenerates_absent_in_force(self):   # row: reported form, the Bash commit path
        root = self.idx_repo()
        self.absent(root, ".strict-delivery/state")
        p = self.bash_hook(root, "s1", "git commit -m m")
        self.assertEqual((p.returncode, p.stdout), (2, ""))
        self.assertEqual(p.stderr, self.fail_read(root, IN_FORCE) + "\n" + BASH_CTX + "\n")   # no context.file. line
        self.assertEqual(self.slurp(root, IN_FORCE), IN_FORCE_EMPTY.encode("utf-8"))
        for rel in GENERATED:
            self.assertTrue(os.path.isfile(os.path.join(root, *rel.split("/"))), rel)

    def test_dispatch_regenerates_absent_in_force(self):   # row: reported form, the Agent dispatch path
        root = self.idx_repo()
        self.absent(root, ".strict-delivery/state")
        p = self.agent_hook(root, "s1")
        self.assertEqual((p.returncode, p.stdout), (2, ""))
        self.assertEqual(p.stderr, self.fail_read(root, IN_FORCE) + "\n" + AGENT_CTX + "\n")
        self.assertEqual(self.slurp(root, IN_FORCE), IN_FORCE_EMPTY.encode("utf-8"))

    def test_commit_passes_after_reading_regenerated_in_force(self):   # row: read after regenerate
        root = self.idx_repo()
        p = self.bash_hook(root, "s1", "git commit -m m")
        self.assertEqual((p.returncode, p.stderr), (2, self.fail_read(root, IN_FORCE) + "\n" + BASH_CTX + "\n"))
        self.read(root, "s1", IN_FORCE)
        p = self.bash_hook(root, "s1", "git commit -m m")
        self.assertEqual((p.returncode, p.stdout, p.stderr), (0, "", ""))

    def test_context_gate_keeps_current_in_force(self):   # row: current file, read by the session
        root = self.idx_repo()
        cfg = config.load(root)
        text = index.render(root, cfg)[IN_FORCE]
        path = self.put(root, IN_FORCE, text.encode("utf-8"))
        os.chmod(path, 0o600)
        self.read(root, "s1", IN_FORCE)
        self.assertEqual(pre_agent.context_gate(cfg, root, "s1", None, root, cfg), (True, []))
        self.assertEqual(self.slurp(root, IN_FORCE), text.encode("utf-8"))
        self.assertEqual(os.stat(path).st_mode & 0o777, 0o600)

    def test_context_gate_regenerates_stale_in_force(self):   # row: stale file
        root = self.idx_repo()
        cfg = config.load(root)
        self.put(root, IN_FORCE, IN_FORCE_EMPTY.encode("utf-8"))
        self.read(root, "s1", IN_FORCE)
        write_record(root, DECD + "/%s.yml" % DEC_ID, decision_row())   # answered after the session read in-force.md
        new = IN_FORCE_EMPTY + "| %s | ids | rule text | CLAUDE.md |\n" % DEC_ID
        want = ["FAIL context.read.%s/%s: read at %s, now %s: read it again"
                % (root, IN_FORCE, SHA(IN_FORCE_EMPTY.encode("utf-8")), SHA(new.encode("utf-8")))]
        self.assertEqual(pre_agent.context_gate(cfg, root, "s1", None, root, cfg), (True, want))
        self.assertEqual(self.slurp(root, IN_FORCE), new.encode("utf-8"))

    def test_context_gate_regenerates_at_the_target_root(self):   # row: target root
        R = self.idx_repo()
        W = os.path.join(self.work, "i7-W")
        git(R, "worktree", "add", "-q", "-b", "wb-i7", W)
        W = os.path.realpath(W)
        fields = self.subagent(W, "s1", "implementer")             # a caller bound to W may commit there
        p = self.bash_hook(R, "s1", "git -C %s commit -m m" % W, fields=fields)   # judged at W, from a hook rooted at R
        self.assertEqual((p.returncode, p.stdout), (2, ""))
        self.assertEqual(p.stderr, self.fail_read(W, IN_FORCE) + "\n" + BASH_CTX + "\n")
        for rel in GENERATED:
            self.assertTrue(os.path.isfile(os.path.join(W, *rel.split("/"))), rel)
        self.absent(R, ".strict-delivery/state", "docs/strict-delivery")   # nothing under the hook root

    def test_context_gate_index_failure_line(self):   # rows: refusal, bad record; profiles
        for profile in PROFILES:
            with self.subTest(profile=profile):
                root = self.idx_repo(profile)
                self.put(root, DECD + "/%s.yml" % DEC_ID, b"schema: decision/2\nid: %s\n" % DEC_ID.encode("ascii"))
                p = self.bash_hook(root, "s1", "git commit -m m")
                line = "FAIL context.index: %s/%s.yml: status: required key is missing" % (DECD, DEC_ID)
                want = oracle(profile, [line, "FAIL context.file.%s/%s: not a readable regular file now" % (root, IN_FORCE) + REGEN], [],
                              BASH_CTX)
                self.assertEqual(seen_view(p), want)
                self.absent(root, *GENERATED)   # index's own rule: a refusal before the first write writes nothing

    def test_context_gate_index_refusals(self):   # rows: target states that index's _check_target and Store refuse
        """Each state gives one ``context.index`` line (index's own text, typed by hand) and no write. The full product of path
        role x file state x moment is index's own generated matrix (tests/test_index.py: test_W1_parent_directories_created,
        test_W2_symlinked_parent_of_index_refused, test_W2_output_symlink_replaced_not_followed, test_W3_output_is_a_fifo,
        test_W3_parent_is_a_regular_file, test_W3_read_only_parent, test_W6_unreadable_target_refused,
        test_regenerate_writes_nothing_on_refusal); here each refusal is shown through the context gate."""
        states = {"in-force.md is a directory": "%s: is a directory" % IN_FORCE,
                  "in-force.md is a FIFO": "%s: is not a regular file" % IN_FORCE,
                  "the decisions directory is a symlink": "%s: is a symlink; register paths must be real directories (register "
                                                          "directory %s)" % (DECD, DECD),
                  "a parent component is a regular file": ".strict-delivery/state: is not a directory (register directory %s)"
                                                          % DECD}
        for state, reason in states.items():
            with self.subTest(state=state):
                root = self.idx_repo()
                cfg = config.load(root)
                elsewhere = os.path.join(self.tmp, self.uid("elsewhere"))
                os.mkdir(elsewhere)
                if state == "in-force.md is a directory":
                    os.makedirs(os.path.join(root, *IN_FORCE.split("/")))
                elif state == "in-force.md is a FIFO":
                    os.makedirs(os.path.join(root, *DECD.split("/")))
                    os.mkfifo(os.path.join(root, *IN_FORCE.split("/")))
                elif state == "the decisions directory is a symlink":
                    os.makedirs(os.path.join(root, ".strict-delivery", "state"))
                    os.symlink(elsewhere, os.path.join(root, *DECD.split("/")))
                else:
                    self.put(root, ".strict-delivery/state", b"x")
                enforced, fails = pre_agent.context_gate(cfg, root, "s1", None, root, cfg)
                self.assertTrue(enforced)
                shown = os.path.join(elsewhere, "in-force.md") if "symlink" in state else os.path.join(root, *IN_FORCE.split("/"))
                self.assertEqual(fails, ["FAIL context.index: " + reason, "FAIL context.file.%s: not a readable regular file now"
                                         % shown + REGEN])
                self.assertEqual(os.listdir(elsewhere), [])
                self.absent(root, *GENERATED[:2], GENERATED[3])

    def test_context_gate_index_writes(self):   # rows: target states that write (a symlink is replaced, W2; absent parents)
        root = self.idx_repo()
        cfg = config.load(root)
        elsewhere = os.path.join(self.tmp, "kept.md")
        with open(elsewhere, "wb") as fh:
            fh.write(b"keep\n")
        os.makedirs(os.path.join(root, *DECD.split("/")))
        os.symlink(elsewhere, os.path.join(root, *IN_FORCE.split("/")))
        self.assertEqual(pre_agent.context_gate(cfg, root, "s1", None, root, cfg), (True, [self.fail_read(root, IN_FORCE)]))
        self.assertFalse(os.path.islink(os.path.join(root, *IN_FORCE.split("/"))))
        self.assertEqual(self.slurp(root, IN_FORCE), IN_FORCE_EMPTY.encode("utf-8"))
        with open(elsewhere, "rb") as fh:
            self.assertEqual(fh.read(), b"keep\n")      # the link's target is untouched
        self.read(root, "s1", IN_FORCE)
        self.assertEqual(pre_agent.context_gate(cfg, root, "s1", None, root, cfg), (True, []))   # the gate reads the regular file
        other = self.idx_repo()                          # absent parents are created
        ocfg = config.load(other)
        self.absent(other, ".strict-delivery/state", "docs/strict-delivery")
        self.assertEqual(pre_agent.context_gate(ocfg, other, "s1", None, other, ocfg), (True, [self.fail_read(other, IN_FORCE)]))
        for rel in GENERATED:
            self.assertTrue(os.path.isfile(os.path.join(other, *rel.split("/"))), rel)

    def test_context_gate_cfg_none_writes_nothing(self):   # row: cfg None; the ValueError of context.enforced, no regenerate
        root = self.idx_repo()
        cfg = config.load(root)
        with self.assertRaises(ValueError) as cm:
            pre_agent.context_gate(None, root, "s1", None, root, cfg)
        self.assertEqual(str(cm.exception), PROFILE_TEXT)
        self.absent(root, ".strict-delivery/state", "docs/strict-delivery")

    # ------------------------------------------------------------------------------------------ fix round 1 (F-20261216-xtyi, r8by, vuzd, zwj9)
    def make_state(self, root, state, other):
        """Change what ``root`` is: the repository moves aside and ``state`` takes its place. Returns the paths whose trees must
        not change afterwards (the moved repository, ``other`` or the new top level)."""
        if state == "its .git removed alone":   # the same directory (same inode), no .git entry in it any more (F-20261216-59tm)
            os.rename(os.path.join(root, ".git"), root + ".git-moved")
            return [root, other]
        if state == "its .git replaced by another repository's":   # the same directory (same inode), another repository inside
            os.rename(os.path.join(root, ".git"), root + ".git-moved")
            os.rename(os.path.join(other, ".git"), os.path.join(root, ".git"))
            return [root, other]
        moved = root + ".moved"
        os.rename(root, moved)
        if state == "removed":
            return [moved, other]
        if state == "replaced by a regular file":
            with open(root, "wb") as fh:
                fh.write(b"not a directory\n")
            return [moved, other]
        if state == "replaced by a symlink to another directory":
            os.symlink(other, root)
            return [moved, other]
        os.rename(other, root)                    # replaced by another repository's top level
        return [moved, root]

    ROOT_STATES = ("removed", "replaced by a regular file", "replaced by a symlink to another directory",
                   "replaced by another repository's top level", "its .git replaced by another repository's",
                   "its .git removed alone")
    GONE = "FAIL context.index: %s: the target root is gone or changed"

    def test_context_gate_vanished_root_writes_nothing(self):   # rows: target root removed or replaced between the checks and the write
        """Each state is made while ``index.regenerate`` runs (``index.render`` is the call that takes the time: it reads the whole
        register through git), after the hook has resolved the root and before the first write. Nothing is written anywhere and
        the context gate says it in one ``context.index`` line; strict refuses and standard warns, on both hook paths."""
        self.assertEqual(len(self.ROOT_STATES), 6)   # the table's four, a repository swapped inside the same directory, and its .git removed alone
        real_render = index.render
        for state in self.ROOT_STATES:
            for branch in BRANCHES:
                for profile in ("strict", "standard"):
                    with self.subTest(state=state, branch=branch, profile=profile):
                        root = self.idx_repo(profile)
                        other = self.idx_repo(profile)
                        cfg = config.load(root)
                        ctx = self.ctx_of(branch, root, cfg=cfg)
                        watched = []

                        def render(r, c, read=None):
                            files = real_render(r, c, read)
                            watched.extend(self.make_state(root, state, other))
                            return files
                        with mock.patch("gates.tools.index.render", render):
                            # each hook's one call to the gate; `handle` goes on to read the dispatch's worktree, the policy and
                            # the lists at the changed root (a GateError of its own that no profile softens, and it drops the
                            # lines gathered: outside this finding, and it fails closed)
                            if branch == "agent":
                                refuse, warn = pre_agent._context(ctx, None)
                            else:
                                access, warn = pre_bash._state_access(ctx), []
                                pol = pre_bash._policy(ctx, root, {}, access)
                                refuse = pre_bash._context_lines(ctx, pol, warn, access)
                            out = Outcome(deny=refuse + warn) if refuse else Outcome(context=warn)
                        self.assertEqual(len(watched), 2)
                        kind, lines = out_view(out)
                        gone = self.GONE % root
                        self.assertEqual([ln for ln in lines if "context.index" in ln],
                                         [gone] if profile == "strict" else [WARN + gone])
                        self.assertEqual(kind, "deny" if profile == "strict" else "allow")
                        if state == "removed":
                            self.assertFalse(os.path.lexists(root))
                        elif state == "replaced by a regular file":
                            self.assertEqual(self.slurp(os.path.dirname(root), os.path.basename(root)), b"not a directory\n")
                        for top in watched:
                            self.absent(top, *GENERATED)
                            self.assertFalse(os.path.exists(os.path.join(top, ".strict-delivery", "state")), top)

    # ------------------------------------------------------------------------------------------ fix round 2 (F-20261216-kviw)
    AT_WRITE = "FAIL context.index: %s: the target root is not an existing directory when the files are written"
    WRITE_STATES = ("removed", "replaced by a regular file", "replaced by a symlink to another directory")

    def hook_out(self, branch, ctx, root):
        """The one call each hook path makes to the gate (see ``test_context_gate_vanished_root_writes_nothing``)."""
        warn = []
        if branch == "agent":
            refuse, warn = pre_agent._context(ctx, None)
        else:
            access = pre_bash._state_access(ctx)
            pol = pre_bash._policy(ctx, root, {}, access)
            refuse = pre_bash._context_lines(ctx, pol, warn, access)
        return Outcome(deny=refuse + warn) if refuse else Outcome(context=warn)

    def test_regenerate_vanished_root_at_write_writes_nothing(self):   # rows: root at the write; control; both hook paths
        """The root changes after ``index.regenerate`` has checked every target (the instant after ``_check_target``'s last call:
        the guard of ``context_gate`` has passed, no directory is created yet). The write step creates nothing at or above the
        root: one ``context.index`` line with the write step's own message, and the root stays what it became. The control state
        leaves the root intact, with its generated parents absent: they are created below it and the four files are written."""
        real_check = index._check_target
        for state in (None,) + self.WRITE_STATES:
            for branch in BRANCHES:
                for profile in ("strict", "standard"):
                    with self.subTest(state=state, branch=branch, profile=profile):
                        root = self.idx_repo(profile)
                        other = self.idx_repo(profile)
                        cfg = config.load(root)
                        ctx = self.ctx_of(branch, root, cfg=cfg)
                        self.absent(root, ".strict-delivery/state", "docs/strict-delivery")
                        calls, watched = [], []

                        def check(r, rel):
                            real_check(r, rel)
                            calls.append(rel)
                            if len(calls) == len(GENERATED) and state is not None:
                                watched.extend(self.make_state(root, state, other))
                        with mock.patch("gates.tools.index._check_target", check):
                            out = self.hook_out(branch, ctx, root)
                        self.assertEqual(calls, list(GENERATED))   # the guard passed and every target was checked first
                        kind, lines = out_view(out)
                        index_lines = [ln for ln in lines if "context.index" in ln]
                        if state is None:
                            self.assertEqual(index_lines, [])
                            for rel in GENERATED:
                                self.assertTrue(os.path.isfile(os.path.join(root, *rel.split("/"))), rel)
                            continue
                        gone = self.AT_WRITE % root
                        self.assertEqual(index_lines, [gone] if profile == "strict" else [WARN + gone])
                        self.assertEqual(kind, "deny" if profile == "strict" else "allow")
                        if state == "removed":
                            self.assertFalse(os.path.lexists(root))
                        elif state == "replaced by a regular file":
                            self.assertEqual(self.slurp(os.path.dirname(root), os.path.basename(root)), b"not a directory\n")
                        else:
                            self.assertEqual(os.readlink(root), other)
                        self.assertEqual(len(watched), 2)
                        for top in watched:
                            self.absent(top, *GENERATED)
                            self.assertFalse(os.path.exists(os.path.join(top, ".strict-delivery", "state")), top)

    def test_regenerate_parent_component_swapped_at_write_refused(self):   # row: a parent component a symlink, or not a directory
        """A real ``.strict-delivery`` directory is swapped, after the targets are checked, for a link to a directory outside the
        root or for a regular file: the write step refuses it with ``_check_target``'s own message (that check's early states
        are ``test_context_gate_index_refusals``) and nothing is written below the link."""
        real_check = index._check_target
        states = {"a symlink to a directory outside": ".strict-delivery: is a symlink; generated files are written only under real "
                                                      "directories",
                  "a regular file": ".strict-delivery: is not a directory"}
        for state, reason in states.items():
            with self.subTest(state=state):
                root = self.idx_repo()
                cfg = config.load(root)
                elsewhere = os.path.join(self.tmp, self.uid("elsewhere"))
                os.mkdir(elsewhere)
                self.assertTrue(os.path.isdir(os.path.join(root, ".strict-delivery")))   # holds config.yml; no state/ yet
                calls = []

                def check(r, rel):
                    real_check(r, rel)
                    calls.append(rel)
                    if len(calls) == len(GENERATED):
                        os.rename(os.path.join(root, ".strict-delivery"), os.path.join(root, ".sd-moved"))
                        if state == "a regular file":
                            with open(os.path.join(root, ".strict-delivery"), "wb") as fh:
                                fh.write(b"x")
                        else:
                            os.symlink(elsewhere, os.path.join(root, ".strict-delivery"))
                with mock.patch("gates.tools.index._check_target", check):
                    enforced, fails = pre_agent.context_gate(cfg, root, "s1", None, root, cfg)
                self.assertTrue(enforced)
                self.assertEqual(len(calls), len(GENERATED))
                self.assertEqual([ln for ln in fails if "context.index" in ln], ["FAIL context.index: " + reason])
                self.assertEqual(os.listdir(elsewhere), [])
                self.assertNotIn("state", os.listdir(os.path.join(root, ".sd-moved")))

    def test_regenerate_root_removed_after_its_check_cannot_be_created(self):   # row: the instant after the write step's root check
        """The root vanishes right after the write step's own check (the first ``_require_root``), before the first directory is
        made: ``os.mkdir`` creates one level and never the missing root above it (``os.makedirs`` would create it again), so the
        call refuses with the directory's message and the root stays absent."""
        real_require = index._require_root
        root = self.idx_repo()
        cfg = config.load(root)
        moved = root + ".moved"
        calls = []

        def require(r):
            real_require(r)
            calls.append(r)
            if len(calls) == 1:
                os.rename(root, moved)
        with mock.patch("gates.tools.index._require_root", require):
            enforced, fails = pre_agent.context_gate(cfg, root, "s1", None, root, cfg)
        self.assertTrue(enforced)
        self.assertEqual(calls, [root])
        self.assertEqual([ln for ln in fails if "context.index" in ln],
                         ["FAIL context.index: .strict-delivery/state/decisions: cannot create the directory (No such file or "
                          "directory)"])
        self.assertFalse(os.path.lexists(root))
        self.absent(moved, ".strict-delivery/state", "docs/strict-delivery")

    def test_context_gate_root_gone_at_entry(self):   # rows: the same states, already in place when the gate is called
        """Replaced by another repository's top level cannot be told at entry: it is a real top level, and the gate holds no
        earlier identity of the root; that state is the mid-call test's (the identity is the one taken at entry)."""
        for state in self.ROOT_STATES[:3]:
            with self.subTest(state=state):
                root = self.idx_repo()
                other = self.idx_repo()
                cfg = config.load(root)
                watched = self.make_state(root, state, other)
                enforced, fails = pre_agent.context_gate(cfg, root, "s1", None, root, cfg)
                self.assertTrue(enforced)
                self.assertEqual(fails[0], self.GONE % root)
                self.assertEqual(len([ln for ln in fails if "context.index" in ln]), 1)
                for top in watched:
                    self.absent(top, *GENERATED)

    def test_context_gate_non_gateerror_follows_profile(self):   # rows: exception types of regenerate, each profile and hook path
        errors = (("GateError", pre_agent.GateError("g text"), "g text"),
                  ("OSError", OSError("os text"), "os text"),
                  ("ValueError", ValueError("value text"), "value text"),
                  ("UnicodeDecodeError", UnicodeDecodeError("utf-8", b"\xff", 0, 1, "invalid start byte"),
                   "'utf-8' codec can't decode byte 0xff in position 0: invalid start byte"))
        for name, exc, text in errors:
            for branch in BRANCHES:
                for profile in PROFILES:
                    with self.subTest(error=name, branch=branch, profile=profile):
                        root = self.idx_repo(profile)
                        ctx = self.ctx_of(branch, root)
                        with mock.patch("gates.tools.index.regenerate", side_effect=exc):
                            out = self.handle(branch, ctx)
                        want = oracle(profile, ["FAIL context.index: " + text,
                                                "FAIL context.file.%s/%s: not a readable regular file now" % (root, IN_FORCE) + REGEN],
                                      [], self.way(branch))
                        self.assertEqual(out_view(out), want)
        for branch in BRANCHES:                    # an interrupt is not an input problem: it propagates, on every profile
            for profile in PROFILES:
                with self.subTest(error="KeyboardInterrupt", branch=branch, profile=profile):
                    root = self.idx_repo(profile)
                    with mock.patch("gates.tools.index.regenerate", side_effect=KeyboardInterrupt):
                        with self.assertRaises(KeyboardInterrupt):
                            self.handle(branch, self.ctx_of(branch, root))

    def test_context_gate_target_cfg_not_hook_cfg(self):   # row: the target's cfg names other paths than the hook root's
        R = self.idx_repo()
        paths = {"decisions": "reg/d", "findings": "reg/f", "index": "out/deep/IDX.md"}
        W = self.new_repo(self.uid("i7-cfg"), "strict", {"schema": "context/1", "every": [E("{paths.decisions}/in-force.md")]},
                          {"paths": paths})
        rcfg, wcfg = config.load(R), config.load(W)
        self.assertEqual(wcfg["paths"]["decisions"], "reg/d")
        self.assertNotEqual(rcfg["paths"]["decisions"], wcfg["paths"]["decisions"])
        enforced, fails = pre_agent.context_gate(wcfg, W, "s1", None, R, rcfg)    # judged at W, from a hook rooted at R
        self.assertEqual((enforced, fails), (True, [self.fail_read(W, "reg/d/in-force.md")]))
        for rel in ("reg/d/index.yml", "reg/f/index.yml", "reg/d/in-force.md", "out/deep/IDX.md"):
            self.assertTrue(os.path.isfile(os.path.join(W, *rel.split("/"))), rel)
        self.absent(W, ".strict-delivery/state", "docs/strict-delivery")     # nothing at the hook root's paths
        self.absent(R, ".strict-delivery/state", "docs/strict-delivery", "reg", "out")

    # ------------------------------------------------------------------------------------------ the Agent dispatch path
    def test_dispatch_regenerates_stale_in_force(self):   # row: stale file, Agent path
        root = self.idx_repo()
        self.put(root, IN_FORCE, IN_FORCE_EMPTY.encode("utf-8"))
        self.read(root, "s1", IN_FORCE)
        write_record(root, DECD + "/%s.yml" % DEC_ID, decision_row())
        new = IN_FORCE_EMPTY + "| %s | ids | rule text | CLAUDE.md |\n" % DEC_ID
        p = self.agent_hook(root, "s1")
        want = ("FAIL context.read.%s/%s: read at %s, now %s: read it again"
                % (root, IN_FORCE, SHA(IN_FORCE_EMPTY.encode("utf-8")), SHA(new.encode("utf-8"))))
        self.assertEqual((p.returncode, p.stdout, p.stderr), (2, "", want + "\n" + AGENT_CTX + "\n"))
        self.assertEqual(self.slurp(root, IN_FORCE), new.encode("utf-8"))

    def test_dispatch_keeps_current_in_force(self):   # row: current file, Agent path
        root = self.idx_repo()
        text = index.render(root, config.load(root))[IN_FORCE]
        path = self.put(root, IN_FORCE, text.encode("utf-8"))
        os.chmod(path, 0o600)
        self.read(root, "s1", IN_FORCE)
        p = self.agent_hook(root, "s1")
        self.assertEqual((p.returncode, p.stdout, p.stderr), (0, "", ""))
        self.assertEqual(self.slurp(root, IN_FORCE), text.encode("utf-8"))
        self.assertEqual(os.stat(path).st_mode & 0o777, 0o600)

    def test_dispatch_index_failure_line(self):   # row: refusal (bad record), each profile, Agent path
        for profile in PROFILES:
            with self.subTest(profile=profile):
                root = self.idx_repo(profile)
                self.put(root, DECD + "/%s.yml" % DEC_ID, b"schema: decision/2\nid: %s\n" % DEC_ID.encode("ascii"))
                p = self.agent_hook(root, "s1")
                line = "FAIL context.index: %s/%s.yml: status: required key is missing" % (DECD, DEC_ID)
                want = oracle(profile, [line, "FAIL context.file.%s/%s: not a readable regular file now" % (root, IN_FORCE) + REGEN], [],
                              AGENT_CTX)
                self.assertEqual(seen_view(p), want)
                self.absent(root, *GENERATED)

    def test_dispatch_regenerates_at_the_target_root(self):   # row: target root, Agent path (the hook's own root is a linked worktree)
        R = self.idx_repo()
        W = os.path.join(self.work, "i7-AW")
        git(R, "worktree", "add", "-q", "-b", "wb-i7-agent", W)
        W = os.path.realpath(W)
        p = self.agent_hook(W, "s1")
        self.assertEqual((p.returncode, p.stdout), (2, ""))
        self.assertEqual(p.stderr, self.fail_read(W, IN_FORCE) + "\n" + AGENT_CTX + "\n")
        for rel in GENERATED:
            self.assertTrue(os.path.isfile(os.path.join(W, *rel.split("/"))), rel)
        self.absent(R, ".strict-delivery/state", "docs/strict-delivery")

