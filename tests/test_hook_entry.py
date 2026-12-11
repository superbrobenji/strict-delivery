"""Tests of ``python3 -m gates hook`` (Task 3a.2 rows A, F, J, K, PR1 and the input rows through ``hook.main``) and of
``hooks/hooks.json``. Every run goes through ``tests/hookrun.py``, the production entry. Expected lines are written by
hand from the plan and the table. Patched handler modules are fixtures in a temporary package on PYTHONPATH of the
subprocess (a ``sitecustomize`` that edits ``gates.hook.HANDLERS`` before the entry runs), never files in the tree."""
import builtins
import contextlib
import dataclasses
import errno
import hashlib
import io
import itertools
import json
import os
import random
import stat
import subprocess
import sys
import unittest
from unittest import mock

from gates import hook
from gates.lib import config, hookio, receipts
from tests import hookrun
from tests.hookrun import FW, payload, run_hook
from tests.helpers import GitIsolatedTestCase, commit_all, git, make_repo, minimal_config, write_record

TAIL = "; the strict-delivery hook fails closed; the human can disable the plugin with /plugin, and !-prefixed commands still run"
USAGE = "FAIL hook.usage: python3 -m gates hook <Event>; events: SessionStart, UserPromptSubmit, PreToolUse, PostToolUse, SubagentStop\n"


def fc(event, reason):
    return "FAIL hook.%s: %s%s" % (event, reason, TAIL)


FIXTURE_MODULES = {
    "ok_context": "from gates.lib.hookio import Outcome\ndef handle(ctx):\n    return Outcome(context=['x'])\n",
    "ok_text": "from gates.lib.hookio import Outcome\ndef handle(ctx):\n    return Outcome(text=['t1', 't2'])\n",
    "ok_deny": "from gates.lib.hookio import Outcome\ndef handle(ctx):\n    return Outcome(deny=['FAIL a', 'FAIL b'], context=['c'])\n",
    "ok_empty": "from gates.lib.hookio import Outcome\ndef handle(ctx):\n    return Outcome()\n",
    "no_handle": "x = 1\n",
    "not_callable": "handle = 1\n",
    "raises_exception": "def handle(ctx):\n    raise Exception('boom')\n",
    "raises_gate": "from gates.lib.result import GateError\ndef handle(ctx):\n    raise GateError('gate says no')\n",
    "raises_kbd": "def handle(ctx):\n    raise KeyboardInterrupt()\n",
    "raises_exit0": "def handle(ctx):\n    raise SystemExit(0)\n",
    "raises_beg": ("import builtins\n"
                   "def handle(ctx):\n"
                   "    if hasattr(builtins, 'BaseExceptionGroup'):\n"
                   "        raise builtins.BaseExceptionGroup('g', [KeyboardInterrupt()])\n"
                   "    class Stand(BaseException):\n        pass\n"
                   "    raise Stand('g')\n"),
    "raises_eg": ("import builtins\n"
                  "def handle(ctx):\n"
                  "    if hasattr(builtins, 'ExceptionGroup'):\n"
                  "        raise builtins.ExceptionGroup('g', [ValueError('v')])\n"
                  "    raise ValueError('g')\n"),
    "returns_none": "def handle(ctx):\n    return None\n",
    "returns_dict": "def handle(ctx):\n    return {'deny': []}\n",
    "returns_subclass": "from gates.lib.hookio import Outcome\nclass Sub(Outcome):\n    pass\ndef handle(ctx):\n    return Sub()\n",
    "deny_nonstr": "from gates.lib.hookio import Outcome\ndef handle(ctx):\n    return Outcome(deny=[1])\n",
    "deny_tuple": "from gates.lib.hookio import Outcome\ndef handle(ctx):\n    return Outcome(deny=('FAIL a',))\n",
    "context_nonlist": "from gates.lib.hookio import Outcome\ndef handle(ctx):\n    return Outcome(context='x')\n",
    "weird_reason": "from gates.lib.result import GateError\ndef handle(ctx):\n    raise GateError('a\\nb\\x07\\U0001fae0\\u2c2f')\n",
    "show_root": "from gates.lib.hookio import Outcome\ndef handle(ctx):\n    return Outcome(context=[ctx.root], text=[ctx.root])\n",
    "show_fw": "from gates.lib.hookio import Outcome\ndef handle(ctx):\n    return Outcome(context=[ctx.framework_dir], text=[ctx.framework_dir])\n",
    "show_env": ("from gates.lib.hookio import Outcome\n"
                 "def handle(ctx):\n"
                 "    try:\n        ctx.env['ZZ'] = '1'\n        r = 'writable'\n"
                 "    except TypeError:\n        r = 'read-only'\n"
                 "    return Outcome(context=[r + ' ' + ctx.env.get('HOOK_ENV_PROBE', '-')])\n"),
}

SITE = ("import json, os, sys\n"
        "spec = os.environ.get('HOOKTEST_HANDLERS')\n"
        "if spec:\n"
        "    import gates.hook as h\n"
        "    for k, v in json.loads(spec).items():\n"
        "        e, g = k.split('|')\n"
        "        h.HANDLERS[(e, g or None)] = v\n"
        "if os.environ.get('HOOKTEST_BREAK'):\n"
        "    class Broken:\n"
        "        def write(self, s):\n            raise BrokenPipeError('closed')\n"
        "        def flush(self):\n            pass\n"
        "    sys.stdout = Broken()\n    sys.stderr = Broken()\n")

# Task R3.1: two more fixtures of the same package. HOOKTEST_RECORD = [kind, message] makes ``receipts.record`` raise; the
# builtin ``BaseExceptionGroup`` is looked up at run time, so the kinds that need it are tests skipped on 3.9.
# HOOKTEST_SWAP = {name, victim, what, inside, outside, copy} wraps ``os.open`` once ``gates.lib.receipts`` is imported (its
# ``_REAL_OPEN`` seam stays the real call, so ``_need_fd_support`` judges the real one): the first ``os.open(name,
# dir_fd=...)`` of that name, which is the use after the check, first moves ``victim`` aside and puts ``what`` in its place.
SITE_R31 = (
    "rec = os.environ.get('HOOKTEST_RECORD')\n"
    "sw = os.environ.get('HOOKTEST_SWAP')\n"
    "if rec or sw:\n"
    "    import builtins\n"
    "    import gates.lib.receipts as rc\n"
    "    import gates.lib.result as rs\n"
    "if rec:\n"
    "    kind, msg = json.loads(rec)\n"
    "    def make():\n"
    "        if kind == 'GateError':\n            return rs.GateError(msg)\n"
    "        if kind == 'OSError':\n            return OSError(msg)\n"
    "        if kind == 'ValueError':\n            return ValueError(msg)\n"
    "        if kind == 'ExceptionGroup':\n            return builtins.BaseExceptionGroup(msg, [ValueError('v')])\n"
    "        if kind == 'BaseExceptionGroup':\n            return builtins.BaseExceptionGroup(msg, [KeyboardInterrupt()])\n"
    "        if kind == 'KeyboardInterrupt':\n            return KeyboardInterrupt()\n"
    "        return SystemExit(0)\n"
    "    def raiser(*a, **k):\n        raise make()\n"
    "    rc.record = raiser\n"
    "if sw:\n"
    "    spec = json.loads(sw)\n"
    "    real_open = os.open\n"
    "    fired = []\n"
    "    def swap():\n"
    "        v = spec['victim']\n"
    "        if os.path.lexists(v):\n            os.rename(v, v + '.moved')\n"
    "        what = spec['what']\n"
    "        if what == 'directory':\n"
    "            os.mkdir(v)\n"
    "            if spec.get('copy'):\n"
    "                with open(os.path.join(v, spec['copy']), 'w') as fh:\n                    fh.write('data\\n')\n"
    "        elif what == 'symlink-in':\n            os.symlink(spec['inside'], v)\n"
    "        elif what == 'symlink-out':\n            os.symlink(spec['outside'], v)\n"
    "        elif what == 'fifo':\n            os.mkfifo(v)\n"
    "        elif what == 'regular':\n"
    "            with open(v, 'w') as fh:\n                fh.write('')\n"
    "    def wrapped(path, flags, *a, **k):\n"
    "        if not fired and path == spec['name'] and k.get('dir_fd') is not None:\n"
    "            fired.append(1)\n"
    "            swap()\n"
    "        return real_open(path, flags, *a, **k)\n"
    "    os.open = wrapped\n")

HEADER = "schema: receipt/1\nreads:\n"
NFC = "pé"


def blob(data):
    """The git blob id of ``data``, computed here by hand (the oracle of every ``sha``)."""
    return hashlib.sha1(b"blob %d\0" % len(data) + data, usedforsecurity=False).hexdigest()


def row(path, data):
    """The two lines a receipt row takes in the file, typed from the spec (section 9): ``- path`` and ``sha``."""
    return "  - path: %s\n    sha: %s\n" % (path, blob(data))


def rb(path):
    with open(path, "rb") as fh:
        return fh.read()


# Row 24: session ids. The product length x first character x rest character, and the filter that drops the members a
# length cannot have (no first or rest character at length 0, no rest character at length 1).
SESS_LENGTHS = (0, 1, 2, 128, 129)
SESS_FIRST = {"letter": "a", "digit": "7", "underscore": "_", "hyphen": "-", "dot": ".", "U+1FAE8": "\U0001fae8"}
SESS_REST = {"alnum": "b", "underscore": "_", "hyphen": "-", "dot": ".", "NUL": "\0", "newline": "\n",
             "U+1FAE8": "\U0001fae8", "Arabic digit": "٣"}


def session_cells():
    """``(kept, filtered)``: kept is ``(cell, session id, accepted by the input parser, accepted by record)``."""
    kept, filtered = [], []
    for n, first, rest in itertools.product(SESS_LENGTHS, SESS_FIRST, SESS_REST):
        cell = "%d/%s/%s" % (n, first, rest)
        if (n == 0 and (first != "letter" or rest != "alnum")) or (n == 1 and rest != "alnum"):
            filtered.append(cell)
            continue
        sid = "" if n == 0 else SESS_FIRST[first] + SESS_REST[rest] * (n - 1)
        hook_ok = 1 <= n <= 128 and first in ("letter", "digit", "underscore", "hyphen") and \
            (n == 1 or rest in ("alnum", "underscore", "hyphen"))   # [A-Za-z0-9_-]{1,128}
        kept.append((cell, sid, hook_ok, hook_ok and first in ("letter", "digit")))   # record: a letter or a digit first
    return kept, filtered


# Row 25: spellings of one file path.
SPELLINGS = ("identity", "dot-slash", "double slash", "inner dot", "dotdot", "symlink alias", "upper case",
             "NFD of NFC name", "relative")
TARGETS = ("absent", "regular file")


def respelling_cells():
    kept, filtered = [], []
    for spelling, target in itertools.product(SPELLINGS, TARGETS):
        if target == "absent" and spelling in ("symlink alias", "upper case", "NFD of NFC name"):
            filtered.append((spelling, target))   # an absent target has no alias, case twin or normalisation twin
        else:
            kept.append((spelling, target))
    return kept, filtered


def respell(top, spelling):
    return {"identity": top + "/d/" + NFC, "dot-slash": top + "/./d/" + NFC, "double slash": top + "//d/" + NFC,
            "inner dot": top + "/d/./" + NFC, "dotdot": top + "/d/../d/" + NFC, "symlink alias": top + "/link/" + NFC,
            "upper case": top + "/d/Pé", "NFD of NFC name": top + "/d/pé", "relative": "d/" + NFC}[spelling]


# Rows 21 and 26: the path matrix.
MATRIX_ROLES = ("file_path", "receipts file", "receipts dir", ".strict-delivery dir", "read file's parent dir",
                "repository root")
MATRIX_STATES = ("absent", "regular", "directory", "symlink to inside", "symlink to outside", "FIFO", "non-UTF-8 name")
MATRIX_MOMENTS = ("at the check", "between check and use")


def matrix_cells():
    kept, filtered = [], []
    for role, state, moment in itertools.product(MATRIX_ROLES, MATRIX_STATES, MATRIX_MOMENTS):
        holder = role not in ("file_path", "receipts file")
        if holder and state in ("regular", "FIFO"):   # a regular file or a FIFO cannot hold its child
            filtered.append((role, state, moment))
        elif role == "file_path" and state == "regular" and moment == "between check and use":   # the baseline, no swap
            filtered.append((role, state, moment))
        elif role == "repository root" and state == "directory" and moment == "between check and use":   # opened once
            filtered.append((role, state, moment))
        else:
            kept.append((role, state, moment))
    return kept, filtered


class EntryCase(GitIsolatedTestCase):
    """A fixture repository, a fixture handler package and a plugin-data directory per test."""

    def setUp(self):
        super().setUp()
        self.repo = os.path.join(self.work, "repo")
        os.makedirs(self.repo)
        make_repo(self.repo)
        self.fx = os.path.join(self.tmp, "fx")
        os.makedirs(os.path.join(self.fx, "fxh"))
        with open(os.path.join(self.fx, "sitecustomize.py"), "w", encoding="utf-8") as fh:
            fh.write(SITE + SITE_R31)
        with open(os.path.join(self.fx, "fxh", "__init__.py"), "w", encoding="utf-8") as fh:
            fh.write("")
        for name, src in FIXTURE_MODULES.items():
            with open(os.path.join(self.fx, "fxh", name + ".py"), "w", encoding="utf-8") as fh:
                fh.write(src)
        self.data = os.path.join(self.tmp, "plugin-data")
        os.makedirs(self.data)

    def env(self, patch=None, **extra):
        e = {"PATH": os.environ["PATH"], "HOME": os.environ["HOME"], "GIT_CONFIG_NOSYSTEM": "1",
             "GIT_CONFIG_GLOBAL": "/dev/null", "LC_ALL": "C", "CLAUDE_PLUGIN_DATA": self.data}
        if patch:
            e["PYTHONPATH"] = self.fx + os.pathsep + FW
            e["HOOKTEST_HANDLERS"] = json.dumps({k: "fxh." + v for k, v in patch.items()})
        e.update(extra)
        return e

    def run_h(self, event, data=None, patch=None, cwd=FW, **extra):
        if data is None:
            data = payload(event, self.repo)
        return run_hook(event, data, self.env(patch, **extra), cwd)


def key(event, group=None):
    return "%s|%s" % (event, group or "")


class ArgvTest(EntryCase):
    def test_argv_usage(self):   # A1, A2, A3, A5: stdin is not read, argv not echoed
        cases = [[], ["X"], ["sessionstart"], ["Stop"], [""], ["PreToolUse", "x"], ["SessionStart", "--"],
                 ["X\U0001fae0"], ["PreToolUse", "PreToolUse"]]
        for argv in cases:
            with self.subTest(argv=argv):
                p = subprocess.run([sys.executable, "-m", "gates", "hook"] + argv, cwd=FW, env=self.env(), check=False,
                                   stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
                self.assertEqual((p.returncode, p.stdout, p.stderr), (2, b"", USAGE.encode("utf-8")))

    def test_argv_usage_in_process(self):   # A1: stdin is not read
        class Boom:
            @property
            def buffer(self):
                raise AssertionError("stdin was read")
        err = io.StringIO()
        with mock.patch.object(sys, "stdin", Boom()), contextlib.redirect_stderr(err):
            self.assertEqual(hook.main([]), 2)
        self.assertEqual(err.getvalue(), USAGE)

    def test_each_event_routes(self):   # A4: every event reaches its handler and is rendered by its rules
        patch = {key("SessionStart"): "ok_text", key("UserPromptSubmit"): "ok_text", key("PreToolUse", "bash"): "ok_context",
                 key("PostToolUse", "read"): "ok_text", key("SubagentStop"): "ok_text"}
        expected = {"SessionStart": ("t1\nt2\n", "", 0), "UserPromptSubmit": ("t1\nt2\n", "", 0),
                    "PreToolUse": (json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "additionalContext": "x"}}) + "\n", "", 0),
                    "PostToolUse": ("", "", 0), "SubagentStop": ("", "", 0)}
        for event in hookio.EVENTS:
            with self.subTest(event=event):
                data = payload(event, self.repo)
                if event == "PostToolUse":
                    data["tool_name"] = "Read"
                p = self.run_h(event, data, patch)
                self.assertEqual((p.stdout, p.stderr, p.returncode), expected[event])


class SilentTest(EntryCase):
    def test_no_config_is_silent(self):   # R2, spec section 4
        bare = os.path.join(self.tmp, "bare")
        os.makedirs(bare)
        git(bare, "init", "-q", "-b", "main")
        for event in hookio.EVENTS:
            with self.subTest(event=event):
                p = self.run_h(event, payload(event, bare, tool_name="Bash", tool_input={"command": "git commit --no-verify"}))
                self.assertEqual((p.returncode, p.stdout, p.stderr), (0, "", ""))

    def test_outside_git_is_silent(self):   # R1, R8
        plain = os.path.join(self.tmp, "plain")
        os.makedirs(plain)
        for cwd in (plain, os.path.join(self.tmp, "missing"), os.path.join(self.repo, ".git")):
            for event in hookio.EVENTS:
                with self.subTest(cwd=cwd, event=event):
                    p = self.run_h(event, payload(event, cwd))
                    self.assertEqual((p.returncode, p.stdout, p.stderr), (0, "", ""))

    def test_unknown_tool_silent(self):   # F7
        for name in ("Task", "Glob", "ToolSearch", "SubagentHandback", "agent", "bash", ""):
            with self.subTest(tool=name):
                p = self.run_h("PreToolUse", payload("PreToolUse", self.repo, tool_name=name))
                self.assertEqual((p.returncode, p.stdout, p.stderr), (0, "", ""))

    def test_claude_project_dir_ignored(self):   # R6
        other = os.path.join(self.tmp, "other")
        os.makedirs(other)
        make_repo(other)
        patch = {key("PreToolUse", "bash"): "show_root"}
        p = self.run_h("PreToolUse", patch=patch, cwd=other, CLAUDE_PROJECT_DIR=other, PYTHONPATH=self.fx + os.pathsep + FW)
        self.assertEqual(p.returncode, 0)
        self.assertEqual(json.loads(p.stdout)["hookSpecificOutput"]["additionalContext"], self.repo)

    def test_inherited_git_env_ignored(self):   # R7
        other = os.path.join(self.tmp, "other")
        os.makedirs(other)
        make_repo(other)
        patch = {key("PreToolUse", "bash"): "show_root"}
        p = self.run_h("PreToolUse", patch=patch, GIT_DIR=os.path.join(other, ".git"), GIT_WORK_TREE=other,
                       GIT_INDEX_FILE=os.path.join(other, ".git", "index"))
        self.assertEqual(json.loads(p.stdout)["hookSpecificOutput"]["additionalContext"], self.repo)

    def test_subdirectory_root(self):   # R3 through the entry
        sub = os.path.join(self.repo, "a", "b")
        os.makedirs(sub)
        p = self.run_h("PreToolUse", payload("PreToolUse", sub), {key("PreToolUse", "bash"): "show_root"})
        self.assertEqual(json.loads(p.stdout)["hookSpecificOutput"]["additionalContext"], self.repo)

    def test_linked_worktree_root(self):   # R4 through the entry
        wt = os.path.join(self.tmp, "wt")
        git(self.repo, "worktree", "add", "-q", "-b", "other", wt)
        p = self.run_h("PreToolUse", payload("PreToolUse", wt), {key("PreToolUse", "bash"): "show_root"})
        self.assertEqual(json.loads(p.stdout)["hookSpecificOutput"]["additionalContext"], wt)

    def test_root_with_space(self):   # R9
        odd = os.path.join(self.tmp, "re po é")
        os.makedirs(odd)
        make_repo(odd)
        p = self.run_h("PreToolUse", payload("PreToolUse", odd), {key("PreToolUse", "bash"): "show_root"})
        self.assertEqual(json.loads(p.stdout)["hookSpecificOutput"]["additionalContext"], odd)

    def test_config_error_named(self):   # R5: not silent; the handler sees cfg_error
        cfg = os.path.join(self.repo, ".strict-delivery", "config.yml")
        os.remove(cfg)
        with open(cfg, "w", encoding="utf-8") as fh:
            fh.write("a: [\n")
        p = self.run_h("SessionStart", patch={key("SessionStart"): "ok_text"})
        self.assertEqual((p.stdout, p.returncode), ("t1\nt2\n", 0))   # the handler ran: the hook is not silent

    def test_framework_dir(self):   # R10
        p = self.run_h("SessionStart", patch={key("SessionStart"): "show_fw"})
        self.assertEqual(p.stdout, FW + "\n")

    def test_context_env_copy(self):   # R11
        p = self.run_h("PreToolUse", patch={key("PreToolUse", "bash"): "show_env"}, HOOK_ENV_PROBE="seen")
        self.assertEqual(json.loads(p.stdout)["hookSpecificOutput"]["additionalContext"], "read-only seen")


class InputTest(EntryCase):
    BAD = [b"", b"\xff{}", b"{", b"x", b"[]", b'{"hook_event_name": "PostToolUse"}']

    def test_malformed_input_fails_closed_for_pretooluse(self):   # I1-I11 through the entry
        for data in self.BAD:
            for event in hookio.EVENTS:
                with self.subTest(event=event, data=data):
                    p = self.run_h(event, data)
                    if event == "PreToolUse":
                        self.assertEqual((p.returncode, p.stdout), (2, ""))
                        self.assertEqual(len(p.stderr.splitlines()), 1)
                        self.assertTrue(p.stderr.startswith("FAIL hook.PreToolUse: hook.input: "), p.stderr)
                        self.assertTrue(p.stderr.endswith(TAIL + "\n"))
                    elif event in ("SessionStart", "UserPromptSubmit"):
                        self.assertEqual((p.returncode, p.stderr), (0, ""))
                        self.assertTrue(p.stdout.startswith("FAIL hook.%s: hook.input: " % event), p.stdout)
                        self.assertTrue(p.stdout.endswith(TAIL + "\n"))
                    else:
                        self.assertEqual((p.returncode, p.stdout, p.stderr), (0, "", ""))

    def test_exact_input_failure_line(self):
        p = self.run_h("PreToolUse", b"")
        self.assertEqual(p.stderr, fc("PreToolUse", "hook.input: input is not valid JSON: Expecting value: line 1 column 1 (char 0)") + "\n")

    def test_event_mismatch_refused(self):   # I8
        for fields in ({"hook_event_name": "SessionStart"}, {"hook_event_name": 1}, {"hook_event_name": "pretooluse"}):
            with self.subTest(fields=fields):
                p = self.run_h("PreToolUse", payload("PreToolUse", self.repo, **fields))
                self.assertEqual(p.returncode, 2)
                self.assertTrue(p.stderr.startswith("FAIL hook.PreToolUse: hook.input: "))
        data = payload("PreToolUse", self.repo)
        del data["hook_event_name"]
        self.assertEqual(self.run_h("PreToolUse", data).returncode, 2)

    def test_unicode_version_lines_identical(self):   # I17, V2: the FAIL line naming U+1FAE0 is the same everywhere
        data = (json.dumps(payload("PreToolUse", self.repo))[:-1] + ', "\U0001fae0": 1, "\U0001fae0": 2}').encode("utf-8")
        p = self.run_h("PreToolUse", data)
        self.assertEqual(p.stderr, fc("PreToolUse", "hook.input: input is not valid JSON: duplicate key '\\U0001fae0'") + "\n")

    def test_session_id_128_accepted_129_refused(self):   # I9 through the entry
        patch = {key("PreToolUse", "bash"): "ok_context"}
        self.assertEqual(self.run_h("PreToolUse", payload("PreToolUse", self.repo, session_id="a" * 128), patch).returncode, 0)
        self.assertEqual(self.run_h("PreToolUse", payload("PreToolUse", self.repo, session_id="a" * 129), patch).returncode, 2)

    def test_post_and_stop_never_print(self):   # F8, I19
        internal = payload("SubagentStop", self.repo, agent_type="", agent_transcript_path="/nonexistent/agent-x.jsonl")
        cases = [("PostToolUse", b"x", None), ("SubagentStop", b"x", None), ("SubagentStop", internal, None),
                 ("PostToolUse", payload("PostToolUse", self.repo, tool_name="Read"), {key("PostToolUse", "read"): "raises_exception"}),
                 ("SubagentStop", payload("SubagentStop", self.repo), {key("SubagentStop"): "raises_exit0"})]
        for event, data, patch in cases:
            with self.subTest(event=event, data=str(data)[:40]):
                p = self.run_h(event, data, patch)
                self.assertEqual((p.returncode, p.stdout, p.stderr), (0, "", ""))


class HandlerTest(EntryCase):
    def test_handlers_table(self):   # F1
        self.assertEqual(hook.HANDLERS, {
            ("SessionStart", None): "gates.hooks.session_start",
            ("UserPromptSubmit", None): "gates.hooks.prompt_submit",
            ("PreToolUse", "agent"): "gates.hooks.pre_agent",
            ("PreToolUse", "bash"): "gates.hooks.pre_bash",
            ("PreToolUse", "edit"): "gates.hooks.pre_edit",
            ("PostToolUse", "read"): "gates.hooks.post_read",
            ("SubagentStop", None): "gates.hooks.subagent_stop"})

    def test_missing_handler_fails_closed(self):   # F2, F3, F11
        real = {"pre_agent", "pre_bash", "pre_edit", "subagent_stop"}   # absent in this task (streams bash and tools)
        for group, tool in (("agent", "Agent"), ("bash", "Bash"), ("edit", "Edit"), ("edit", "MultiEdit")):
            with self.subTest(tool=tool):
                mod = hook.HANDLERS[("PreToolUse", group)]
                self.assertIn(mod.rsplit(".", 1)[1], real)
                if os.path.exists(os.path.join(FW, *mod.split(".")) + ".py"):
                    self.skipTest("handler module exists")   # a later stream added it
                p = self.run_h("PreToolUse", payload("PreToolUse", self.repo, tool_name=tool))
                self.assertEqual((p.returncode, p.stdout), (2, ""))
                self.assertEqual(p.stderr, fc("PreToolUse", "ModuleNotFoundError: No module named '%s'" % mod) + "\n")
        for name, reason in (("fxh.nonexistent", "ModuleNotFoundError: No module named 'fxh.nonexistent'"),):
            p = self.run_h("SessionStart", patch={key("SessionStart"): "nonexistent"})
            self.assertEqual((p.returncode, p.stderr), (0, ""))
            self.assertEqual(p.stdout, fc("SessionStart", reason) + "\n")
        for name, reason in (("no_handle", "handler module fxh.no_handle has no handle"),
                             ("not_callable", "handler fxh.not_callable.handle is not callable")):
            for event, group in (("PreToolUse", "bash"), ("SessionStart", None)):
                with self.subTest(module=name, event=event):
                    p = self.run_h(event, patch={key(event, group): name})
                    if event == "PreToolUse":
                        self.assertEqual((p.returncode, p.stdout, p.stderr), (2, "", fc(event, reason) + "\n"))
                    else:
                        self.assertEqual((p.returncode, p.stdout, p.stderr), (0, fc(event, reason) + "\n", ""))

    def test_raising_handler_fails_closed(self):   # F4, F5
        cases = [("raises_exception", "Exception: boom"), ("raises_gate", "gate says no"),
                 ("raises_kbd", "KeyboardInterrupt: "), ("raises_exit0", "SystemExit: 0"),
                 ("raises_beg", None), ("raises_eg", None)]
        for name, reason in cases:
            for event, group in (("PreToolUse", "bash"), ("SessionStart", None)):
                with self.subTest(module=name, event=event):
                    p = self.run_h(event, patch={key(event, group): name})
                    line = p.stderr if event == "PreToolUse" else p.stdout
                    self.assertEqual(p.returncode, 2 if event == "PreToolUse" else 0)
                    self.assertEqual(p.stdout if event == "PreToolUse" else p.stderr, "")
                    self.assertTrue(line.startswith("FAIL hook.%s: " % event) and line.endswith(TAIL + "\n"), line)
                    self.assertEqual(len(line.splitlines()), 1)
                    if reason is not None:
                        self.assertEqual(line, fc(event, reason) + "\n")

    def test_bad_outcome_fails_closed(self):   # F6
        for name in ("returns_none", "returns_dict", "returns_subclass", "deny_nonstr", "deny_tuple", "context_nonlist"):
            with self.subTest(module=name):
                p = self.run_h("PreToolUse", patch={key("PreToolUse", "bash"): name})
                self.assertEqual((p.returncode, p.stdout), (2, ""))
                self.assertEqual(p.stderr, fc("PreToolUse", "handler fxh.%s.handle returned a bad outcome" % name) + "\n")

    def test_pass_never_allows(self):   # O3 through the entry
        p = self.run_h("PreToolUse", patch={key("PreToolUse", "bash"): "ok_context"})
        self.assertEqual((p.returncode, p.stderr), (0, ""))
        self.assertEqual(json.loads(p.stdout), {"hookSpecificOutput": {"hookEventName": "PreToolUse", "additionalContext": "x"}})
        self.assertEqual(p.stdout, '{"hookSpecificOutput": {"hookEventName": "PreToolUse", "additionalContext": "x"}}\n')

    def test_deny_through_entry(self):   # O1 through the entry
        p = self.run_h("PreToolUse", patch={key("PreToolUse", "bash"): "ok_deny"})
        self.assertEqual((p.returncode, p.stdout, p.stderr), (2, "", "FAIL a\nFAIL b\n"))

    def test_fail_line_one_line(self):   # F9
        p = self.run_h("PreToolUse", patch={key("PreToolUse", "bash"): "weird_reason"})
        self.assertEqual(p.stderr, fc("PreToolUse", "a\\nb\\x07\\U0001fae0\\u2c2f") + "\n")

    def test_write_failure_exit(self):   # F10
        for event, group, mod, code in (("PreToolUse", "bash", "ok_context", 2), ("PreToolUse", "bash", "ok_deny", 2),
                                        ("PreToolUse", "bash", "raises_gate", 2), ("SessionStart", None, "ok_text", 0),
                                        ("UserPromptSubmit", None, "ok_text", 0)):
            with self.subTest(event=event, module=mod):
                p = self.run_h(event, patch={key(event, group): mod}, HOOKTEST_BREAK="1")
                self.assertEqual(p.returncode, code)

    def run_pipes(self, event, group, mod, break_out, break_err):
        """The production entry with fd 1 and/or fd 2 a real OS pipe whose read end is closed before the hook writes;
        the stream that is not broken is captured. Returns (returncode, stdout bytes or None, stderr bytes or None)."""
        ends = []
        fds = {}
        for name, broken in (("stdout", break_out), ("stderr", break_err)):
            if broken:
                r, w = os.pipe()
                os.close(r)
                ends.append(w)
                fds[name] = w
            else:
                fds[name] = subprocess.PIPE
        try:
            p = subprocess.run(hookrun.argv_for(event), input=json.dumps(payload(event, self.repo)).encode("utf-8"),
                               cwd=FW, check=False, env=self.env({key(event, group): mod}),
                               stdout=fds["stdout"], stderr=fds["stderr"])
        finally:
            for w in ends:
                os.close(w)
        return p.returncode, (None if break_out else p.stdout), (None if break_err else p.stderr)

    def test_real_broken_pipe_exit(self):   # F10 (b), (c), (d), V9: never 120, no noise on the other stream
        deny = b"FAIL a\nFAIL b\n"
        cases = [   # part, event, group, module, exit code, fd 1 broken, fd 2 broken, expected bytes of the stream kept
            ("b", "PreToolUse", "bash", "ok_context", 2, True, False, b""),
            ("b", "PreToolUse", "bash", "ok_deny", 2, True, False, deny),
            ("b", "SessionStart", None, "ok_text", 0, True, False, b""),
            ("b", "UserPromptSubmit", None, "ok_text", 0, True, False, b""),
            ("b", "SessionStart", None, "raises_gate", 0, True, False, b""),
            ("b", "UserPromptSubmit", None, "raises_gate", 0, True, False, b""),
            ("c", "PreToolUse", "bash", "raises_gate", 2, False, True, b""),
            ("d", "PreToolUse", "bash", "raises_gate", 2, True, True, None),
            ("d", "SessionStart", None, "ok_text", 0, True, True, None),
        ]
        for part, event, group, mod, code, bo, be, kept in cases:
            with self.subTest(part=part, event=event, module=mod):
                rc, out, err = self.run_pipes(event, group, mod, bo, be)
                self.assertEqual(rc, code)
                if kept is not None:
                    self.assertEqual(err if bo else out, kept)

    def test_usage_broken_stderr_exit(self):   # F10d (A1-A3 with fd 2 a real broken pipe, and closed at start)
        launcher = os.path.join(self.tmp, "closefd_usage.py")
        with open(launcher, "w", encoding="utf-8") as fh:
            fh.write("import os, sys\nos.close(2)\nos.execv(sys.executable, [sys.executable] + sys.argv[1:])\n")
        for args in ([], ["Bogus"], ["PreToolUse", "x"]):
            base = [sys.executable, "-m", "gates", "hook"] + args
            with self.subTest(args=args, how="real broken pipe"):
                r, w = os.pipe()
                os.close(r)
                try:
                    p = subprocess.run(base, cwd=FW, check=False, env=self.env(), stdin=subprocess.DEVNULL,
                                       stdout=subprocess.PIPE, stderr=w)
                finally:
                    os.close(w)
                self.assertEqual((p.returncode, p.stdout), (2, b""))
            with self.subTest(args=args, how="closed at start"):
                p = subprocess.run([sys.executable, launcher] + base[1:], cwd=FW, check=False, env=self.env(),
                                   stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
                self.assertEqual((p.returncode, p.stdout), (2, b""))

    def test_closed_fd_exit(self):   # F10c, V9: the process starts with fd 1 (or fd 2) closed
        launcher = os.path.join(self.tmp, "closefd.py")
        with open(launcher, "w", encoding="utf-8") as fh:
            fh.write("import os, sys\nos.close(int(sys.argv[1]))\nos.execv(sys.executable, [sys.executable] + sys.argv[2:])\n")
        cases = [   # fd closed, event, group, module, exit code, expected bytes of the other stream (None: unchecked)
            (1, "PreToolUse", "bash", "ok_context", 2, b""),
            (1, "PreToolUse", "bash", "raises_gate", 2, None),
            (1, "SessionStart", None, "ok_text", 0, b""),
            (2, "PreToolUse", "bash", "ok_context", 0, None),
            (2, "PreToolUse", "bash", "raises_gate", 2, b""),
            (2, "SessionStart", None, "ok_text", 0, b"t1\nt2\n"),
        ]
        for fd, event, group, mod, code, other in cases:
            with self.subTest(fd=fd, event=event, module=mod):
                argv = [sys.executable, launcher, str(fd)] + hookrun.argv_for(event)[1:]
                p = subprocess.run(argv, cwd=FW, check=False, input=json.dumps(payload(event, self.repo)).encode("utf-8"),
                                   env=self.env({key(event, group): mod}), stdout=subprocess.PIPE, stderr=subprocess.PIPE)
                self.assertEqual(p.returncode, code)
                if other is not None:
                    self.assertEqual(p.stderr if fd == 1 else p.stdout, other)

    def test_tool_groups_route(self):   # F11, V5: MultiEdit routes like Edit
        patch = {key("PreToolUse", "edit"): "ok_context"}
        for tool in ("Edit", "Write", "MultiEdit", "NotebookEdit"):
            with self.subTest(tool=tool):
                p = self.run_h("PreToolUse", payload("PreToolUse", self.repo, tool_name=tool), patch)
                self.assertEqual(p.returncode, 0)
                self.assertIn("additionalContext", p.stdout)


class PostReadTest(EntryCase):
    def snapshot(self, *roots):   # called unbound (self is None) by tests/test_helpers_fixture.py member 2
        out = {}
        for top in roots:
            for d, dirs, files in os.walk(top):
                for n in sorted(files + dirs):
                    p = os.path.join(d, n)
                    if os.path.isfile(p):
                        with open(p, "rb") as fh:
                            out[p] = hashlib.sha256(fh.read()).hexdigest()
                    else:
                        out[p] = "dir"
        return out

    # Task R3.1 (plan R3.1; spec section 9): the Read hook appends a receipt row. The retired PR1 test
    # ``test_post_read_writes_nothing`` pinned the empty stub (a handler that wrote nothing in a repository with a config
    # and returned ``Outcome()`` for ``None``); rows 9 and 31 below keep what still holds of it.
    def setUp(self):
        super().setUp()
        self.top = os.path.realpath(self.repo)
        self.f = self.put("f.txt", b"data\n")
        commit_all(self.repo, "f")

    def put(self, rel, data, root=None):
        path = os.path.join(root or self.repo, *rel.split("/"))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as fh:
            fh.write(data)
        return path

    def site(self, **extra):
        return dict(PYTHONPATH=self.fx + os.pathsep + FW, **extra)

    def read(self, file_path, session="sess-1", root=None, tool_input=None, drop=(), **extra):
        ti = {"file_path": file_path} if tool_input is None else tool_input
        pl = payload("PostToolUse", root or self.repo, tool_name="Read", tool_input=ti, session_id=session)
        pl.update(extra.pop("fields", {}))
        env = self.env(**extra)
        for name in drop:
            del env[name]
        return run_hook("PostToolUse", pl, env, FW)

    def rfile(self, session="sess-1", root=None):
        return os.path.join(root or self.repo, ".strict-delivery", "receipts", session + ".yml")

    def body(self, session="sess-1", root=None):
        try:
            with open(self.rfile(session, root), "rb") as fh:
                return fh.read().decode("utf-8")
        except FileNotFoundError:
            return None

    def expect_rows(self, p, rows, session="sess-1", root=None):
        self.assertEqual((p.returncode, p.stdout, p.stderr), (0, "", ""))
        self.assertEqual(self.body(session, root), HEADER + "".join(rows))

    def expect_reported(self, p, line, session="sess-1"):
        self.assertEqual((p.returncode, p.stdout, p.stderr), (0, "", line + "\n"))
        self.assertIsNone(self.body(session))

    def test_read_appends_receipt(self):   # row 1: one row {path: realpath, sha: blob id}, silent
        self.expect_rows(self.read(self.f), [row(os.path.join(self.top, "f.txt"), b"data\n")])

    def test_read_untracked_recorded(self):   # row 2
        u = self.put("u.txt", b"untracked\n")
        self.expect_rows(self.read(u), [row(u, b"untracked\n")])

    def test_read_outside_root_recorded(self):   # row 3: recorded, never refused
        o = self.put("o.txt", b"outside\n", root=os.path.join(self.tmp, "elsewhere"))
        self.expect_rows(self.read(o), [row(o, b"outside\n")])

    def test_partial_read_recorded(self):   # row 4: the sha is of the whole file
        data = b"a\nb\nc\n"
        p = self.put("three.txt", data)
        self.expect_rows(self.read(p, tool_input={"file_path": p, "offset": 2, "limit": 1}), [row(p, data)])

    def test_repeat_reads_append(self):   # row 5: append-only, the header once
        p = self.put("r.txt", b"one\n")
        self.read(p)
        self.read(p)
        self.put("r.txt", b"two\n")
        q = self.read(p)
        self.expect_rows(q, [row(p, b"one\n"), row(p, b"one\n"), row(p, b"two\n")])

    def test_read_without_file_path_reported(self):   # row 6 (D-R31-3)
        line = "FAIL hook.post-read.input: tool_input.file_path must be a string"
        for ti in ({}, {"offset": 1}, {"file_path": 5}, {"file_path": None}, {"file_path": ["x"]}, {"file_path": {"a": 1}}):
            with self.subTest(tool_input=ti):
                self.expect_reported(self.read(None, tool_input=ti), line)
        with self.subTest(tool_input="empty string"):   # a str reaches record, which refuses a directory
            self.expect_reported(self.read(""), "FAIL hook.post-read.record: %s: is not a regular file" % self.top)

    def run_raising(self, kind, message):
        return self.read(self.f, **self.site(HOOKTEST_RECORD=json.dumps([kind, message])))

    def test_record_error_never_blocks(self):   # row 7 (D-R31-1): reported on stderr, exit 0, the Read is not blocked
        cases = [("GateError", "gate says no", "gate says no"), ("GateError", "a\nb\x07", "a\\nb\\x07"),
                 ("OSError", "disk full", "OSError: disk full"), ("ValueError", "bad", "ValueError: bad")]
        if hasattr(builtins, "BaseExceptionGroup"):
            cases.append(("ExceptionGroup", "g", "ExceptionGroup: g (1 sub-exception)"))
        for kind, message, shown in cases:
            with self.subTest(kind=kind, message=message):
                p = self.run_raising(kind, message)
                self.assertEqual((p.returncode, p.stdout, p.stderr), (0, "", "FAIL hook.post-read.record: %s\n" % shown))
                self.assertIsNone(self.body())

    def test_base_exception_group_never_blocks(self):   # row 20: a BaseException reaches the entry, which prints nothing
        cases = ["KeyboardInterrupt", "SystemExit"]
        if hasattr(builtins, "BaseExceptionGroup"):
            cases.append("BaseExceptionGroup")
        for kind in cases:
            with self.subTest(kind=kind):
                p = self.run_raising(kind, "g")
                self.assertEqual((p.returncode, p.stdout, p.stderr), (0, "", ""))
                self.assertIsNone(self.body())
        if not hasattr(builtins, "BaseExceptionGroup"):
            with self.subTest(kind="BaseExceptionGroup"):
                self.skipTest("BaseExceptionGroup does not exist before Python 3.11")

    def test_bad_receipt_file_cases(self):   # row 8
        rdir = os.path.join(self.repo, ".strict-delivery", "receipts")
        shown = ".strict-delivery/receipts/sess-1.yml"
        notreg = "FAIL hook.post-read.record: %s: is not a regular file; receipt files must be regular files" % shown
        link = "FAIL hook.post-read.record: %s: is a symlink; receipt files must be regular files" % shown
        for name in ("symlink", "directory", "fifo", "parent symlink", "wrong header"):
            with self.subTest(case=name):
                os.makedirs(self.repo + "/.strict-delivery", exist_ok=True)
                self.clean(rdir)
                if name == "parent symlink":
                    os.makedirs(os.path.join(self.repo, "alt"), exist_ok=True)
                    os.symlink(os.path.join(self.repo, "alt"), rdir)
                else:
                    os.makedirs(rdir)
                    target = self.rfile()
                    if name == "symlink":
                        os.symlink(self.f, target)
                    elif name == "directory":
                        os.mkdir(target)
                    elif name == "fifo":
                        os.mkfifo(target)
                    else:
                        with open(target, "wb") as fh:
                            fh.write(b"garbage\n")
                p = self.read(self.f)
                self.assertEqual((p.returncode, p.stdout), (0, ""))
                self.assertEqual(rb(self.f), b"data\n")
                if name == "wrong header":   # Task 5a.2: record appends without reading the old content
                    self.assertEqual((p.stderr, self.body()), ("", "garbage\n" + row(self.f, b"data\n")))
                elif name == "parent symlink":
                    self.assertEqual(p.stderr, "FAIL hook.post-read.record: .strict-delivery/receipts: is a symlink; "
                                               "directories must be real directories\n")
                    self.assertEqual(os.listdir(os.path.join(self.repo, "alt")), [])
                else:
                    self.assertEqual(p.stderr, (link if name == "symlink" else notreg) + "\n")

    def clean(self, path):
        """Empty the receipts directory of the previous subTest (sandbox only)."""
        if os.path.islink(path):
            os.unlink(path)
        elif os.path.isdir(path):
            for n in os.listdir(path):
                q = os.path.join(path, n)
                if os.path.isdir(q) and not os.path.islink(q):
                    os.rmdir(q)
                else:
                    os.unlink(q)
            os.rmdir(path)

    def test_no_config_noop(self):   # row 9: no .strict-delivery/config.yml is a silent no-op
        bare = os.path.join(self.tmp, "bare")
        os.makedirs(bare)
        git(bare, "init", "-q", "-b", "main")
        for ti in ({"file_path": os.path.join(bare, "x")}, {}, {"a": [1]}):
            with self.subTest(tool_input=ti):
                before = self.snapshot(self.repo, bare, self.data)
                p = run_hook("PostToolUse", payload("PostToolUse", bare, tool_name="Read", tool_input=ti), self.env(), FW)
                self.assertEqual((p.returncode, p.stdout, p.stderr), (0, "", ""))
                self.assertEqual(self.snapshot(self.repo, bare, self.data), before)

    def test_config_error_reported(self):   # row 10 (D-R31-4)
        self.put(".strict-delivery/config.yml", b'schema: config/2\nframework_version: "0.0.0"\nprofile: bogus\n')
        p = self.read(self.f)
        self.assertEqual((p.returncode, p.stdout), (0, ""))
        self.assertTrue(p.stderr.startswith("FAIL hook.post-read.config: "), p.stderr)
        self.assertEqual(p.stderr.count("\n"), 1)
        self.assertFalse(os.path.lexists(os.path.join(self.repo, ".strict-delivery", "receipts")))

    def test_read_without_context_yml(self):   # row 11
        os.unlink(os.path.join(self.repo, ".strict-delivery", "context.yml"))
        self.expect_rows(self.read(self.f), [row(self.f, b"data\n")])

    def test_read_without_plugin_data(self):   # row 12
        self.expect_rows(self.read(self.f, drop=("CLAUDE_PLUGIN_DATA",)), [row(self.f, b"data\n")])

    def test_read_receipt_every_profile(self):   # row 13
        for profile in ("light", "standard", "strict"):
            with self.subTest(profile=profile):
                write_record(self.repo, ".strict-delivery/config.yml", {**minimal_config(), "profile": profile})
                s = "p-" + profile
                self.expect_rows(self.read(self.f, session=s), [row(self.f, b"data\n")], session=s)

    def test_subagent_receipt_session_key(self):   # row 14: the file of the session_id given; agent_id is not in the name
        p = self.read(self.f, session="sub-1", fields={"agent_id": "a-1"})
        self.expect_rows(p, [row(self.f, b"data\n")], session="sub-1")
        self.assertIsNone(self.body("sess-1"))
        self.assertIsNone(self.body("a-1"))
        self.expect_rows(self.read(self.f), [row(self.f, b"data\n")])

    def test_session_id_digit_text_both_lengths(self):   # row 15: refused by the input parser, silent
        for n in (4300, 4301):
            with self.subTest(digits=n):
                p = self.read(self.f, session="9" * n)
                self.assertEqual((p.returncode, p.stdout, p.stderr), (0, "", ""))
                self.assertFalse(os.path.lexists(os.path.join(self.repo, ".strict-delivery", "receipts")))

    def test_json_integer_4300_4301(self):   # row 16: hookio._integer allows 4300 digits, refuses 4301, on both interpreters
        for n, recorded in ((4300, True), (4301, False)):
            with self.subTest(digits=n):
                text = json.dumps(payload("PostToolUse", self.repo, tool_name="Read",
                                          tool_input={"file_path": self.f, "offset": 1}))
                data = text.replace('"offset": 1', '"offset": ' + "9" * n).encode("utf-8")
                p = run_hook("PostToolUse", data, self.env(), FW)
                self.assertEqual((p.returncode, p.stdout, p.stderr), (0, "", ""))
                self.assertEqual(self.body(), HEADER + row(self.f, b"data\n") if recorded else None)
                self.clean(os.path.join(self.repo, ".strict-delivery", "receipts"))

    def test_path_digit_names(self):   # row 17: no number is parsed; a name past NAME_MAX cannot be read
        name = "9" * 255
        p = self.put(name, b"n\n")
        self.expect_rows(self.read(p), [row(p, b"n\n")])
        for n in (4300, 4301):
            with self.subTest(digits=n):
                long_path = os.path.join(self.top, "9" * n)
                self.expect_reported(self.read(long_path, session="long-%d" % n), "FAIL hook.post-read.record: %s: cannot read file (%s)"
                                     % (long_path, os.strerror(errno.ENAMETOOLONG)), "long-%d" % n)

    def test_unicode_version_code_point(self):   # row 19: recorded as given; the row round-trips through receipts.load
        cfg = config.load(self.repo)
        for name in ("İ.txt", "\U0001fae8.txt"):
            with self.subTest(name=name):
                p = self.put(name, b"u\n")
                self.read(p, session="u-" + str(ord(name[0])))
                rows = receipts.load(self.repo, cfg, "u-" + str(ord(name[0])))
                self.assertEqual(rows, [{"path": p, "sha": blob(b"u\n")}])

    def test_unicode_version_printed_escape_record(self):   # F3b (row 19, post_read.py:35): a name read from disk is printed escaped
        # A Read of an absent file whose name holds U+1FAE8 (unassigned in Unicode 13.0.0 of Python 3.9, assigned on 3.13): the
        # record error names the path; through safe_text it is the escaped `\U0001fae8` on both interpreters, never the raw character.
        p = os.path.join(self.top, "\U0001fae8.txt")
        want = "FAIL hook.post-read.record: %s/\\U0001fae8.txt: cannot read file (%s)" % (self.top, os.strerror(errno.ENOENT))
        got = self.read(p, session="esc-1")
        self.expect_reported(got, want, "esc-1")
        self.assertNotIn("\U0001fae8", got.stderr)

    def test_nested_paths_config_cases(self):   # row 22: config.load has no nesting check at this head (see the report)
        ctx_path = os.path.join(self.repo, ".strict-delivery", "context.yml")
        ctx_before = rb(ctx_path)
        notdir = "FAIL hook.post-read.record: .strict-delivery/context.yml: is not a directory"
        cases = [({"receipts": ".strict-delivery/context.yml"}, notdir), ({"receipts": ".strict-delivery/context.yml/r"}, notdir),
                 ({"receipts": ".strict-delivery"}, None), ({"receipts": ".strict-delivery/state/plans"}, None),
                 ({"receipts": "docs/strict-delivery"}, None),
                 # F4 (R16-1): another configured path set inside the receipts directory; the outcome is a recorded row
                 ({"receipts": "rcpt", "plan_state": "rcpt/plans"}, None), ({"receipts": "rcpt2", "index": "rcpt2/INDEX.md"}, None),
                 # F4b (R16-1, review 2 F-B2): neither spec section 6 nor config.py refuses nested or overlapping paths.*, so
                 # no overlap is a refusal; no file sits at either path in the fixture, so each is a recorded row
                 ({"receipts": "docs/strict-delivery/INDEX.md", "index": "docs/strict-delivery/INDEX.md"}, None),   # receipts = index
                 ({"receipts": ".strict-delivery/state/plans/rc", "plan_state": ".strict-delivery/state/plans"}, None)]   # inside plan_state
        for paths, line in cases:
            rec = paths["receipts"]
            with self.subTest(paths=paths):
                write_record(self.repo, ".strict-delivery/config.yml", {**minimal_config(), "paths": paths})
                before = self.snapshot(self.repo, self.data)
                p = self.read(self.f, session="n-1")
                self.assertEqual((p.returncode, p.stdout), (0, ""))
                self.assertEqual(rb(ctx_path), ctx_before)
                where = os.path.join(self.repo, *rec.split("/"), "n-1.yml")
                if line is None:
                    self.assertEqual(p.stderr, "")
                    self.assertEqual(rb(where).decode("utf-8"), HEADER + row(self.f, b"data\n"))
                else:
                    self.assertEqual(p.stderr, line + "\n")
                self.assertOnlyInside(before, os.path.join(self.repo, *rec.split("/")), line is None)
        sub = self.put("sub/in.txt", b"s\n")
        write_record(self.repo, ".strict-delivery/config.yml", {**minimal_config(), "paths": {"receipts": "sub/rec"}})
        before = self.snapshot(self.repo, self.data)
        self.assertEqual(self.read(sub, session="n-2").stderr, "")   # receipts inside the read file's own directory
        self.assertEqual(rb(os.path.join(self.repo, "sub", "rec", "n-2.yml")).decode("utf-8"), HEADER + row(sub, b"s\n"))
        self.assertOnlyInside(before, os.path.join(self.repo, "sub", "rec"), True)

    def assertOnlyInside(self, before, receipts, wrote):
        """R16-1: nothing is added, changed or removed in the sandbox outside ``receipts`` except the directories above it
        that the write had to make; a refusal changes nothing at all."""
        after = self.snapshot(self.repo, self.data)
        changed = sorted(p for p in set(before) | set(after) if before.get(p) != after.get(p))
        for p in changed:
            inside = p == receipts or p.startswith(receipts + os.sep)
            made_above = after.get(p) == "dir" and before.get(p) is None and receipts.startswith(p + os.sep)
            self.assertTrue(wrote and (inside or made_above), "outside the receipts: %s (receipts %s, wrote %s)" % (p, receipts, wrote))
        if wrote:
            self.assertTrue(changed, "nothing was written")

    def test_unusual_characters_in_path(self):   # row 23
        cfg = config.load(self.repo)
        for name in ("a\nb", "a\tb", "a b", "a b", "-lead"):
            with self.subTest(name=name):
                p = self.put("odd/" + name, b"x\n")
                s = "ch-" + "-".join("%x" % ord(c) for c in name)   # one session per name: the name's code points
                self.assertEqual(self.read(p, session=s).stderr, "")
                self.assertEqual(receipts.load(self.repo, cfg, s), [{"path": p, "sha": blob(b"x\n")}])
        for name in ("a\0b", "a\udcffb"):
            with self.subTest(name=name):
                self.expect_reported(self.read(os.path.join(self.top, name), session="ch-bad"),
                                     "FAIL hook.post-read.record: path: invalid (a NUL or a lone surrogate)", "ch-bad")

    def ctx(self, **over):
        raw = payload("PostToolUse", self.repo, tool_name="Read", tool_input={"file_path": self.f})
        c = hookio.context("PostToolUse", raw, {"PATH": os.environ["PATH"]}, FW)
        for k, v in over.items():
            setattr(c, k, v)
        return c

    def test_post_read_ctx_exact_type(self):   # row 31 (D-EXACT): a TypeError naming the parameter
        from gates.hooks import post_read
        good = self.ctx()
        sub = type("Sub", (hookio.HookContext,), {})(**{f.name: getattr(good, f.name) for f in dataclasses.fields(good)})
        for bad in (None, {}, "x", sub):
            with self.subTest(ctx=type(bad).__name__):
                with self.assertRaises(TypeError) as cm:
                    post_read.handle(bad)
                self.assertEqual(str(cm.exception), "ctx must be HookContext, got %s" % type(bad).__name__)
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            out = post_read.handle(good)
        self.assertEqual((out, err.getvalue()), (hookio.Outcome(), ""))
        self.assertEqual(self.body(), HEADER + row(self.f, b"data\n"))

    def test_record_argument_types(self):   # row 33: exact str and dict reach record; anything else is reported
        from gates.hooks import post_read

        class S(str):
            pass

        class D(dict):
            pass
        good = self.ctx()
        calls = []
        with mock.patch.object(receipts, "record", lambda *a: calls.append(a) or {}):
            post_read.handle(good)
        self.assertEqual(calls, [(good.root, good.cfg, "sess-1", self.f)])
        self.assertEqual([type(x) for x in calls[0]], [str, dict, str, str])
        inp = "FAIL hook.post-read.input: tool_input.file_path must be a string\n"
        cases = [({"session_id": S("sess-1")}, "FAIL hook.post-read.record: session: must be a string\n"),
                 ({"tool_input": D(file_path=self.f)}, inp), ({"tool_input": {"file_path": S(self.f)}}, inp),
                 ({"tool_input": {"file_path": 7}}, inp), ({"tool_input": {"file_path": None}}, inp),
                 ({"tool_input": {"file_path": [self.f]}}, inp), ({"tool_input": {}}, inp)]
        for over, line in cases:
            with self.subTest(over=sorted(over)):
                err = io.StringIO()
                with contextlib.redirect_stderr(err):
                    out = post_read.handle(self.ctx(**over))
                self.assertEqual((out, err.getvalue()), (hookio.Outcome(), line))
        self.assertIsNone(self.body())

    def test_session_id_class(self):   # row 24: one subTest per kept cell of the generated product
        kept, filtered = session_cells()
        self.assertEqual((len(kept), len(filtered)), (151, 89))   # 1 + 6 + 3 * 48 kept, 47 + 42 filtered, 5 * 6 * 8 = 240
        refused = "FAIL hook.post-read.record: session: must be 1 to 128 characters, A-Z a-z 0-9 _ -, starting with a letter or a digit\n"
        for cell, sid, hook_ok, record_ok in kept:
            with self.subTest(cell=cell):
                p = self.read(self.f, session=sid)
                if record_ok:
                    self.expect_rows(p, [row(self.f, b"data\n")], session=sid)
                elif hook_ok:
                    self.assertEqual((p.returncode, p.stdout, p.stderr), (0, "", refused))
                    self.assertFalse(os.path.lexists(os.path.join(self.repo, ".strict-delivery", "receipts")))
                else:
                    self.assertEqual((p.returncode, p.stdout, p.stderr), (0, "", ""))
                    self.assertFalse(os.path.lexists(os.path.join(self.repo, ".strict-delivery", "receipts")))
                if record_ok:
                    self.clean(os.path.join(self.repo, ".strict-delivery", "receipts"))

    def test_path_respelling_cells(self):   # row 25: one subTest per kept cell; the row path is the one given, no folding
        kept, filtered = respelling_cells()
        self.assertEqual((len(kept), len(filtered)), (15, 3))   # 9 * 2 = 18 cells, 3 filtered (absent target, 3 twins)
        d = os.path.join(self.repo, "d")
        os.makedirs(d)
        os.symlink(d, os.path.join(self.repo, "link"))
        real = os.path.join(self.top, "d", NFC)
        rdir = os.path.join(self.repo, ".strict-delivery", "receipts")
        for spelling, target in kept:
            with self.subTest(spelling=spelling, target=target):
                if target == "regular file":
                    self.put("d/" + NFC, b"alpha\n")
                given = respell(self.top, spelling)
                twin = spelling in ("upper case", "NFD of NFC name")
                p = self.read(given, session="rs-1")
                self.assertEqual((p.returncode, p.stdout), (0, ""))
                if target == "absent":
                    self.assertEqual(p.stderr, "FAIL hook.post-read.record: %s: cannot read file (%s)\n"
                                     % (real, os.strerror(errno.ENOENT)))
                    self.assertIsNone(self.body("rs-1"))
                elif twin and not os.path.exists(given):   # a case or normalisation sensitive file system: no such file
                    self.assertTrue(p.stderr.startswith("FAIL hook.post-read.record: "), p.stderr)
                    self.assertIsNone(self.body("rs-1"))
                else:   # D-R31-8: the spelling given for a twin, the realpath of the identity otherwise
                    self.assertEqual(p.stderr, "")
                    self.assertEqual(self.body("rs-1"), HEADER + row(given if twin else real, b"alpha\n"))
                self.clean(rdir)
                if target == "regular file":
                    os.unlink(os.path.join(d, NFC))

    def test_path_matrix(self):   # rows 21 and 26: seeded generated matrix, one subTest per kept cell
        kept, filtered = matrix_cells()
        self.assertEqual(len(MATRIX_ROLES) * len(MATRIX_STATES) * len(MATRIX_MOMENTS), 84)   # 6 * 7 * 2
        self.assertEqual((len(kept), len(filtered)), (66, 18))
        by_role = {}
        for role, _s, _m in kept:
            by_role[role] = by_role.get(role, 0) + 1
        self.assertEqual(by_role, {"file_path": 13, "receipts file": 14, "receipts dir": 10, ".strict-delivery dir": 10,
                                   "read file's parent dir": 10, "repository root": 9})   # 13+14+10+10+10+9 = 66
        random.Random(20261210).shuffle(kept)
        for i, (role, state, moment) in enumerate(kept):
            with self.subTest(role=role, state=state, moment=moment):
                self.matrix_cell(i, role, state, moment)

    def matrix_cell(self, i, role, state, moment):
        S = os.path.join(self.work, "cell%d" % i)
        R, O = os.path.join(S, "repo"), os.path.join(S, "out")
        os.makedirs(R)
        os.makedirs(os.path.join(O, "extdir"))
        make_repo(R)
        f = self.put("f.txt", b"data\n", root=R)
        ext = self.put("ext.txt", b"outside\n", root=O)
        top = os.path.realpath(R)
        recdir = os.path.join(R, ".strict-delivery", "receipts")
        rfile = os.path.join(recdir, "sess-1.yml")
        sd = os.path.join(R, ".strict-delivery")
        alt = os.path.join(R, "alt")
        os.makedirs(alt)
        site = None
        swap = None
        cwd, target, want = R, f, ("row", os.path.realpath(f), b"data\n", rfile)
        bad_config = False
        between = moment == "between check and use"
        what = {"absent": "absent", "regular": "regular", "directory": "directory", "symlink to inside": "symlink-in",
                "symlink to outside": "symlink-out", "FIFO": "fifo"}.get(state)

        def spec(name, victim, is_dir, copy=None):
            return {"name": name, "victim": victim, "what": what, "inside": alt if is_dir else f,
                    "outside": os.path.join(O, "extdir") if is_dir else ext, "copy": copy}

        def build(path, is_dir):   # the state of ``path`` at the check
            os.makedirs(os.path.dirname(path), exist_ok=True)
            if state == "regular":
                self.put(os.path.relpath(path, R), b"tdata\n", root=R)
            elif state == "directory":
                os.makedirs(path)
            elif state == "symlink to inside":
                os.symlink(alt if is_dir else f, path)
            elif state == "symlink to outside":
                os.symlink(os.path.join(O, "extdir") if is_dir else ext, path)
            elif state == "FIFO":
                os.mkfifo(path)
        if role == "file_path":
            t = os.path.join(R, "t")
            target = t
            if state == "non-UTF-8 name":
                target = t + "\udcff"
                want = ("reported", None, None, rfile)
            elif between:
                self.put("t", b"tdata\n", root=R)
                swap = spec("t", t, False)
                want = ("reported", None, None, rfile)
            else:
                build(t, False)
                want = {"absent": ("reported", None, None, rfile), "regular": ("row", t, b"tdata\n", rfile),
                        "directory": ("reported", None, None, rfile),
                        "symlink to inside": ("row", os.path.realpath(f), b"data\n", rfile),
                        "symlink to outside": ("row", os.path.realpath(ext), b"outside\n", rfile),
                        "FIFO": ("reported", None, None, rfile)}[state]
        elif role == "receipts file":
            if state == "non-UTF-8 name":
                bad_config = True
                want = ("reported", None, None, rfile)
            else:
                if between:
                    os.makedirs(recdir)
                    swap = spec("sess-1.yml", rfile, False)
                elif state == "absent":
                    pass
                elif state == "regular":
                    self.put(".strict-delivery/receipts/sess-1.yml", HEADER.encode(), root=R)
                else:
                    os.makedirs(recdir)
                    build(rfile, False)
                ok = state in ("absent", "regular")
                want = ("row" if ok else "reported", os.path.realpath(f) if ok else None, b"data\n" if ok else None, rfile)
        elif role == "receipts dir":
            if state == "non-UTF-8 name":
                bad_config = True
                want = ("reported", None, None, rfile)
            else:
                if between:
                    swap = spec("receipts", recdir, True)
                elif state != "absent":
                    build(recdir, True)
                ok = state in ("absent", "directory")
                want = ("row" if ok else "reported", os.path.realpath(f) if ok else None, b"data\n" if ok else None, rfile)
        elif role == ".strict-delivery dir":
            if state == "non-UTF-8 name":
                bad_config = True
                want = ("reported", None, None, rfile)
            elif between:
                swap = spec(".strict-delivery", sd, True)
                ok = state in ("absent", "directory")
                want = ("row" if ok else "reported", os.path.realpath(f) if ok else None, b"data\n" if ok else None, rfile)
            elif state == "absent":
                os.rename(sd, sd + ".moved")
                want = ("silent", None, None, rfile)
            elif state == "directory":
                pass
            else:
                os.rename(sd, sd + ".moved")
                os.symlink(alt if state == "symlink to inside" else os.path.join(O, "extdir"), sd)
                for n in os.listdir(sd + ".moved"):
                    os.rename(os.path.join(sd + ".moved", n), os.path.join(sd, n))
                want = ("reported", None, None, rfile)
        elif role == "read file's parent dir":
            pdx = os.path.join(R, "pdx")
            target = os.path.join(pdx, "t.txt")
            if state == "non-UTF-8 name":
                target = os.path.join(R, "pdx\udcff", "t.txt")
                want = ("reported", None, None, rfile)
            elif between:
                self.put("pdx/t.txt", b"data\n", root=R)
                swap = spec("pdx", pdx, True, copy="t.txt")
                ok = state == "directory"
                want = ("row" if ok else "reported", target if ok else None, b"data\n" if ok else None, rfile)
            elif state == "absent":
                want = ("reported", None, None, rfile)
            elif state == "directory":
                self.put("pdx/t.txt", b"data\n", root=R)
                want = ("row", target, b"data\n", rfile)
            else:
                real_dir = alt if state == "symlink to inside" else os.path.join(O, "extdir")
                self.put("t.txt", b"data\n", root=real_dir)
                os.symlink(real_dir, pdx)
                want = ("row", os.path.join(os.path.realpath(real_dir), "t.txt"), b"data\n", rfile)
        else:   # repository root: no swap point, the root is opened once as a descriptor before any component is walked
            if state == "absent":
                cwd = os.path.join(S, "no-such-repo")
                want = ("silent", None, None, rfile)
            elif state == "non-UTF-8 name":
                cwd = R + "\udcff"
                want = ("silent", None, None, rfile)
            elif state in ("symlink to inside", "symlink to outside"):
                other = R
                if state == "symlink to outside":
                    other = os.path.join(O, "repo2")
                    os.makedirs(other)
                    make_repo(other)
                cwd = os.path.join(S, "rootlink")
                os.symlink(other, cwd)
                rfile = os.path.join(other, ".strict-delivery", "receipts", "sess-1.yml")
                want = ("row", os.path.realpath(f), b"data\n", rfile)
        if bad_config:
            with open(os.path.join(R, ".strict-delivery", "config.yml"), "wb") as fh:
                fh.write(b'schema: config/2\nframework_version: "0.0.0"\nprofile: strict\npaths:\n  receipts: ".x\xff"\n')
        pl = payload("PostToolUse", cwd, tool_name="Read", tool_input={"file_path": target}, session_id="sess-1")
        env = self.env(**(self.site(HOOKTEST_SWAP=json.dumps(swap)) if swap else {}))
        p = subprocess.run(hookrun.argv_for("PostToolUse"), input=json.dumps(pl).encode("utf-8"), env=env, cwd=FW,
                           check=False, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=120)
        err = p.stderr.decode("utf-8")
        kind, path, data, rf = want
        self.assertEqual((p.returncode, p.stdout), (0, b""))
        if kind == "row":
            self.assertEqual(err, "")
            self.assertEqual(rb(rf).decode("utf-8"), HEADER + row(path, data))
        elif kind == "reported":
            self.assertTrue(err.startswith("FAIL hook.post-read.") and err.count("\n") == 1 and err.endswith("\n"), err)
            try:
                self.assertFalse(stat.S_ISREG(os.lstat(rf).st_mode), "a header-only file was left")
            except OSError:
                pass
        else:
            self.assertEqual(err, "")
            self.assertFalse(os.path.lexists(os.path.join(top, ".strict-delivery", "receipts")))
        # whatever the verdict: nothing was written through a link or outside the receipts path
        self.assertEqual(rb(f), b"data\n")
        self.assertEqual(rb(ext), b"outside\n")
        for linked in (os.path.join(O, "extdir"), alt):
            found = [n for _d, ds, fs in os.walk(linked) for n in ds + fs if n in ("receipts", "sess-1.yml")]
            self.assertEqual(found, [], linked)


class HookrunTest(unittest.TestCase):
    def test_hookrun_uses_production_entry(self):   # K1
        self.assertEqual(hookrun.argv_for("SessionStart"), [sys.executable, "-m", "gates", "hook", "SessionStart"])
        calls = []

        def fake(argv, **kw):
            calls.append((argv, kw))
            return subprocess.CompletedProcess(argv, 0, b"o", b"e")
        with mock.patch("tests.hookrun.subprocess.run", fake):
            p = run_hook("PreToolUse", {"a": 1}, {"E": "1"}, "/fw")
        argv, kw = calls[0]
        self.assertEqual(argv, [sys.executable, "-m", "gates", "hook", "PreToolUse"])
        self.assertEqual((kw["cwd"], kw["env"], kw["input"]), ("/fw", {"E": "1"}, b'{"a": 1}'))
        self.assertEqual((p.stdout, p.stderr, p.returncode), ("o", "e", 0))
        from gates import __main__ as entry
        with mock.patch.dict(entry.COMMANDS, clear=False):
            del entry.COMMANDS["hook"]
            self.assertEqual(hookrun.argv_for("SessionStart")[:2], [sys.executable, "-c"])
            self.assertEqual(hookrun.argv_for("SessionStart")[-1], "SessionStart")

    def test_hookrun_payload_shape(self):   # K2
        keys = {
            "PreToolUse": "cwd effort hook_event_name permission_mode prompt_id scratchpad_dir session_id tool_input tool_name tool_use_id transcript_path",
            "PostToolUse": "cwd duration_ms effort hook_event_name permission_mode prompt_id scratchpad_dir session_id tool_input tool_name tool_response tool_use_id transcript_path",
            "SessionStart": "cwd hook_event_name model scratchpad_dir session_id source transcript_path",
            "UserPromptSubmit": "cwd hook_event_name permission_mode prompt prompt_id scratchpad_dir session_id transcript_path",
            "SubagentStop": "agent_id agent_transcript_path agent_type background_tasks cwd effort hook_event_name last_assistant_message permission_mode prompt_id scratchpad_dir session_crons session_id stop_hook_active transcript_path",
        }
        for event, names in keys.items():
            with self.subTest(event=event):
                p = payload(event, "/r")
                self.assertEqual(sorted(p), sorted(names.split()))
                self.assertEqual((p["cwd"], p["hook_event_name"]), ("/r", event))
                hookio.parse(event, json.dumps(p).encode("utf-8"))
        sub = payload("PreToolUse", "/r", agent_id="a-1", agent_type="general-purpose", tool_name="Read")
        self.assertEqual((sub["agent_id"], sub["agent_type"], sub["tool_name"]), ("a-1", "general-purpose", "Read"))
        self.assertEqual(len(sub), len(payload("PreToolUse", "/r")) + 2)


# ---------------------------------------------------------------- hooks/hooks.json

def load_json():
    with open(os.path.join(FW, "hooks", "hooks.json"), encoding="utf-8") as fh:
        text = fh.read()
    return text, json.loads(text)


def handler_objects(data):
    """(event, matcher or None, handler object) for every handler object."""
    out = []
    for event, groups in data["hooks"].items():
        for g in groups:
            for h in g["hooks"]:
                out.append((event, g.get("matcher"), h))
    return out


EXPECTED_ENTRIES = [("SessionStart", None), ("UserPromptSubmit", None), ("PreToolUse", "Agent"), ("PreToolUse", "Bash"),
                    ("PreToolUse", "Edit|Write|MultiEdit|NotebookEdit"), ("PostToolUse", "Read"), ("SubagentStop", None)]


class HooksJsonTest(unittest.TestCase):
    def test_hooks_json_matches_handlers(self):   # J1-J4
        text, data = load_json()
        self.assertTrue(text.endswith("}\n") and not text.endswith("\n\n"))
        self.assertEqual(sorted(data), ["description", "hooks"])
        self.assertIs(type(data["description"]), str)
        objs = handler_objects(data)
        self.assertEqual([(e, m) for e, m, h in objs], EXPECTED_ENTRIES)
        self.assertEqual(sorted(data["hooks"]), sorted(hookio.EVENTS))
        for event, matcher, h in objs:
            self.assertEqual(h["type"], "command")
            self.assertEqual(h["command"], 'cd "${CLAUDE_PLUGIN_ROOT}" && exec python3 -m gates hook ' + event)
        for event, groups in data["hooks"].items():   # J3: no matcher key on the three matcher-less events
            for g in groups:
                self.assertEqual("matcher" in g, event in ("PreToolUse", "PostToolUse"))
                self.assertEqual(sorted(g), ["hooks", "matcher"] if "matcher" in g else ["hooks"])

    def test_every_handlers_key_present_once(self):   # J2
        _, data = load_json()
        per_event = {}
        for event, matcher, h in handler_objects(data):
            per_event.setdefault(event, []).append(matcher)
        keys = []
        for event, matchers in per_event.items():
            if event == "PreToolUse" or event == "PostToolUse":
                for m in matchers:
                    groups = {hookio.TOOL_GROUPS[t] for t in m.split("|")}
                    self.assertEqual(len(groups), 1, m)
                    keys.append((event, groups.pop()))
            else:
                self.assertEqual(matchers, [None])
                keys.append((event, None))
        self.assertEqual(sorted(keys, key=str), sorted(hook.HANDLERS, key=str))

    def test_pretooluse_entries_block_on_failure(self):   # J5
        _, data = load_json()
        for event, matcher, h in handler_objects(data):
            with self.subTest(event=event, matcher=matcher):
                if event == "PreToolUse":
                    self.assertEqual(h.get("onFailure"), "block")
                else:
                    self.assertNotIn("onFailure", h)

    def test_hooks_json_no_timeout(self):   # J6
        _, data = load_json()
        for event, matcher, h in handler_objects(data):
            self.assertNotIn("timeout", h)

    def test_matchers_route_to_handlers(self):   # J7, V5
        _, data = load_json()
        for event, matcher, h in handler_objects(data):
            if matcher is None:
                continue
            for tool in matcher.split("|"):
                with self.subTest(tool=tool):
                    group = hookio.TOOL_GROUPS[tool]
                    self.assertIn((event, group), hook.HANDLERS)
        self.assertNotIn("Task", json.dumps(data))


if __name__ == "__main__":
    unittest.main()
