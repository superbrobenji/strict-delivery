"""Tests of ``python3 -m gates check dispatch`` (plan Task 2c.3; rows I1-I14, Q1-Q3, M1-M8, S5, S13-S15, B8, V1-V3 of
task-2c.3-domain.md) through ``gates.__main__.main`` on fixture repositories and fixture prompt directories in temp
directories. Prompt files are never read from this repository's own prompts (stream rules); expected lines are written
out literally."""
import builtins
import contextlib
import io
import itertools
import json
import os
import shutil
import subprocess
import sys
import unittest
from fractions import Fraction
from unittest import mock

from gates import __main__ as gates_main
from gates.lib import claims as claims_lib, config, dispatch, migrations, programs, yamlsub
from gates.lib.result import GateError
from tests.test_dispatch_lib import FINDINGS_DIR, DROP, NAME, add_program, fin_id, fin_row, write_series
from tests.helpers import (INT_LIMITS, GitIsolatedTestCase, commit_all, git, int_limit, make_repo, minimal_config,
                           write_record)

ENV_D, ENV_C = "CLAUDE_CODE_MAX_SUBAGENT_SPAWN_DEPTH", "CLAUDE_CODE_MAX_CONCURRENT_SUBAGENTS"
ALL_PASS = ["PASS dispatch.input", "PASS dispatch.fork", "PASS dispatch.grammar", "PASS dispatch.role",
            "PASS dispatch.dispatcher", "PASS dispatch.program", "PASS dispatch.stream", "PASS dispatch.depth", "PASS dispatch.concurrency", "PASS dispatch.children",
            "PASS dispatch.model", "PASS dispatch.tier", "PASS dispatch.top-tier", "PASS dispatch.block",
            "PASS dispatch.budget", "PASS dispatch.size", "PASS dispatch.claims", "PASS dispatch.decisions"]
MODELS = {1: "haiku", 2: "sonnet", 3: "opus", 4: "fable"}
CTAG = "claim/%d" % migrations.current_version("claim")
FTAG = "finding/%d" % migrations.current_version("finding")
SESSION = {"id": "session", "depth": 0, "live_children": 0, "live_total": 0}
LINE = "small-re-review: plan=p task=t round=2 fix=%s..%s narrowed=none questions=none prev-fix-defects=0"


def block(role):
    return "# Strict block: %s\n\nbody of %s\n" % (role, role)


def prompt(role, brief="b", findings="", claims="", model="sonnet", body=None, extra_heading=""):
    body = block(role) if body is None else body
    return ("## Role\n%s\n\n## Brief\n%s\n\n## Findings\n%s\n\n## Claims\n%s\n\n## Budget: tokens=1000 minutes=10\n\n"
            "## Model\n%s\n\n## Report\nr\n\n## Strict block\n\n%s\n## Task\nt\n%s" % (role, brief, findings, claims,
                                                                                  model, body, extra_heading))


def live_lines(out):
    return out.splitlines()


class GateCase(GitIsolatedTestCase):
    def setUp(self):
        super().setUp()
        self.root = make_repo(self.work)
        self.prompts = os.path.join(self.tmp, "prompts")
        os.mkdir(self.prompts)
        for r in dispatch.ROLES:
            with open(os.path.join(self.prompts, r + ".md"), "w", encoding="utf-8", newline="") as f:
                f.write(block(r))
        patcher = mock.patch.dict(os.environ)
        patcher.start()
        self.addCleanup(patcher.stop)
        os.environ.pop(ENV_D, None)
        os.environ.pop(ENV_C, None)
        self.n = 0

    def set_config(self, **extra):
        write_record(self.root, ".strict-delivery/config.yml", dict(minimal_config(), **extra))
        commit_all(self.root, "config")

    def write_input(self, data):
        self.n += 1
        path = os.path.join(self.tmp, "in%d.json" % self.n)
        with open(path, "wb") as f:
            f.write(data if isinstance(data, bytes) else json.dumps(data).encode("utf-8"))
        return path

    def base(self, role="implementer", **over):
        d = {"prompt": prompt(role, model=MODELS[dispatch.MIN_TIERS[role] if dispatch.MIN_TIERS[role] < 4 else 3]),
             "model": MODELS[dispatch.MIN_TIERS[role] if dispatch.MIN_TIERS[role] < 4 else 3],
             "dispatcher": dict(SESSION), "program_live": False}
        d.update(over)
        return d

    def run_gate(self, data, *extra, prompts=True):
        path = data if isinstance(data, str) else self.write_input(data)
        argv = ["check", "dispatch", "--root", self.root, "--input", path] + (["--prompts", self.prompts] if prompts else []) \
            + list(extra)
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(io.StringIO()):
            code = gates_main.main(argv)
        return buf.getvalue(), code

    def lines(self, data, *extra):
        out, code = self.run_gate(data, *extra)
        return out.splitlines(), code

    def only(self, data, name):
        """The one line of ``dispatch.<name>`` of a run."""
        out, _ = self.lines(data)
        got = [ln for ln in out if ln.split(":")[0].split(" ")[1] == "dispatch." + name]
        self.assertEqual(len(got), 1, out)
        return got[0]


class InputTest(GateCase):
    def test_valid_dispatch_passes(self):                           # I14
        out, code = self.lines(self.base())
        self.assertEqual((out, code), (ALL_PASS, 0))

    def test_input_file_refused(self):                              # I1-I4
        d = self.base()
        link = os.path.join(self.tmp, "link.json")
        real = self.write_input(d)
        os.symlink(real, link)
        cases = {"missing": os.path.join(self.tmp, "nope.json"), "directory": self.tmp, "symlink": link,
                 "invalid json": self.write_input(b"{"), "not utf-8": self.write_input(b"\xff\xfe{}"),
                 "list": self.write_input([]), "string": self.write_input('"x"'), "empty": self.write_input(b""),
                 "duplicate keys": self.write_input(b'{"prompt": "a", "prompt": "b"}'),
                 "duplicate key in a valid input": self.write_input(
                     json.dumps(d)[:-1].encode("utf-8") + b', "program_live": false}'),
                 "NaN": self.write_input(b'{"prompt": "a", "dispatcher": NaN}'),
                 "Infinity": self.write_input(b'{"prompt": "a", "x": Infinity}'),
                 "unknown key": self.write_input(dict(d, extra=1)),
                 "unknown dispatcher key": self.write_input(dict(d, dispatcher=dict(SESSION, extra=1))),
                 "prompt absent": self.write_input({k: v for k, v in d.items() if k != "prompt"})}
        for v in (1, None, []):
            cases["prompt %r" % (v,)] = self.write_input(dict(d, prompt=v))
        for k in ("subagent_type", "model"):
            for v in (1, None):
                cases["%s %r" % (k, v)] = self.write_input(dict(d, **{k: v}))
        for name, path in cases.items():
            with self.subTest(name):
                out, code = self.run_gate(path)
                self.assertEqual(code, 1)
                self.assertEqual(len(out.splitlines()), 1, out)
                self.assertTrue(out.startswith("FAIL dispatch.input: "), out)
        out, _ = self.run_gate(cases["unknown key"])
        self.assertIn("extra", out)

    def test_absent_dispatcher_fails_input(self):                   # I5
        d = self.base()
        for name, value in (("absent", None), ("list", []), ("string", "session")):
            with self.subTest(name):
                data = {k: v for k, v in d.items() if k != "dispatcher"} if value is None else dict(d, dispatcher=value)
                out, code = self.run_gate(data)
                self.assertTrue(out.startswith("FAIL dispatch.input"), out)
                self.assertEqual(code, 1)
        for field in SESSION:
            with self.subTest(field):
                out, _ = self.run_gate(dict(d, dispatcher={k: v for k, v in SESSION.items() if k != field}))
                self.assertTrue(out.startswith("FAIL dispatch.input") and field in out, out)

    def test_input_values(self):                                    # I6-I9
        d = self.base()
        bad = [("id", "boss"), ("id", 1), ("depth", -1), ("depth", True), ("depth", 1.0), ("depth", "1"),
               ("live_children", -1), ("live_children", True), ("live_children", "0"), ("live_total", -1),
               ("live_total", True), ("live_total", "0")]
        for k, v in bad:
            with self.subTest(k=k, v=v):
                out, _ = self.run_gate(dict(d, dispatcher=dict(SESSION, **{k: v})))
                self.assertTrue(out.startswith("FAIL dispatch.input"), out)
        for v in (None, 1, "true", "absent"):
            with self.subTest(program_live=v):
                data = {k: x for k, x in d.items() if k != "program_live"} if v == "absent" else dict(d, program_live=v)
                self.assertTrue(self.run_gate(data)[0].startswith("FAIL dispatch.input"))

    def test_program_live_values(self):                             # I9
        self.assertIn("PASS dispatch.dispatcher", self.lines(self.base(program_live=False))[0])
        out, code = self.lines(self.base(program_live=True))        # a program is live: the session may not dispatch it
        self.assertIn("FAIL dispatch.dispatcher: session may not dispatch implementer (program_live true; allowed: "
                      "stream_controller, controller)", out)
        self.assertEqual(code, 1)

    def test_config_missing_fails_input(self):                      # I12
        os.unlink(os.path.join(self.root, ".strict-delivery", "config.yml"))
        out, code = self.run_gate(self.base())
        self.assertEqual((out, code), ("FAIL dispatch.input: .strict-delivery/config.yml: missing; run "
                                       "/strict-delivery:init\n", 1))

    def test_missing_input_argument(self):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            code = gates_main.main(["check", "dispatch", "--root", self.root])
        self.assertEqual((buf.getvalue(), code), ("FAIL dispatch.input: input: --input FILE is required\n", 1))

    def test_env_values_through_the_gate(self):                     # E4 through the gate
        for bad in ("0", "abc", "", " 5", "٥"):
            for name in (ENV_D, ENV_C):
                with self.subTest(name=name, bad=bad):
                    os.environ[name] = bad
                    out, _ = self.run_gate(self.base())
                    self.assertTrue(out.startswith("FAIL dispatch.input: ") and name in out and len(out.splitlines()) == 1)
                    os.environ.pop(name)


class RulesTest(GateCase):
    def test_worker_dispatcher_refused(self):                       # Q-H4, I6
        for w in dispatch.ROLES:
            if w in dispatch.CONTROLLER_ROLES:
                continue
            for live in (False, True):
                with self.subTest(worker=w, live=live):
                    got = self.only(self.base(program_live=live, dispatcher=dict(SESSION, id=w)), "dispatcher")
                    self.assertEqual(got, "FAIL dispatch.dispatcher: %s is a worker role, and a worker dispatches no "
                                          "agent" % w)

    def test_sub_controller_may_dispatch_sub_controller(self):      # Q-H3
        d = self.base("controller", dispatcher=dict(SESSION, id="controller", depth=1), program_live=True)
        self.assertEqual(self.only(d, "dispatcher"), "PASS dispatch.dispatcher")
        d = self.base("controller", dispatcher=dict(SESSION, id="stream_controller", depth=1), program_live=True)
        self.assertEqual(self.only(d, "dispatcher"), "PASS dispatch.dispatcher")
        self.assertTrue(self.only(self.base("program_controller", program_live=False), "dispatcher").startswith("FAIL"))

    def test_depth_limit(self):                                     # I7, P1 through the gate
        for role, level, ok in (("implementer", 2, True), ("implementer", 3, False), ("controller", 1, True),
                                ("controller", 2, False), ("program_controller", 0, True), ("program_controller", 1, False)):
            with self.subTest(role=role, level=level):
                live = role == "controller"
                d = self.base(role, program_live=live, dispatcher=dict(SESSION, id="controller" if level else "session",
                                                                        depth=level))
                if role == "program_controller":
                    d["program_live"] = True
                got = self.only(d, "depth")
                self.assertEqual(got.startswith("PASS"), ok, got)
        os.environ[ENV_D] = "5"                                     # limit 6 admits level 3
        self.assertEqual(self.only(self.base(dispatcher=dict(SESSION, id="controller", depth=3)), "depth"),
                         "PASS dispatch.depth")
        os.environ.pop(ENV_D)
        self.set_config(limits={"max_depth": 2})
        self.assertTrue(self.only(self.base(dispatcher=dict(SESSION, id="controller", depth=2)), "depth").startswith("FAIL"))

    def test_concurrency_limit(self):                               # I8
        self.assertEqual(self.only(self.base(dispatcher=dict(SESSION, live_total=19)), "concurrency"),
                         "PASS dispatch.concurrency")
        self.assertEqual(self.only(self.base(dispatcher=dict(SESSION, live_total=20)), "concurrency"),
                         "FAIL dispatch.concurrency: 20 running + 1 exceeds max_concurrent 20")
        os.environ[ENV_C] = "30"
        self.assertEqual(self.only(self.base(dispatcher=dict(SESSION, live_total=29)), "concurrency"),
                         "PASS dispatch.concurrency")
        self.set_config(limits={"max_concurrent": 5})
        self.assertTrue(self.only(self.base(dispatcher=dict(SESSION, live_total=5)), "concurrency").startswith("FAIL"))

    def test_child_cap(self):                                       # Q-H2, I8
        d = self.base(dispatcher=dict(SESSION, live_children=3))
        self.assertEqual(self.only(d, "children"), "PASS dispatch.children")            # uncapped
        self.set_config(limits={"max_children": {"session": 3}})
        self.assertEqual(self.only(d, "children"),
                         "FAIL dispatch.children: 3 running children + 1 exceeds limits.max_children.session 3")
        self.assertEqual(self.only(self.base(dispatcher=dict(SESSION, live_children=2)), "children"),
                         "PASS dispatch.children")
        self.set_config(limits={"max_children": {"controller": 1}})                     # another dispatcher's cap
        self.assertEqual(self.only(d, "children"), "PASS dispatch.children")

    def test_unknown_max_children_key_fails_input(self):            # I10, Q-2c2-1 (a)
        for key, ok in (("implementer", True), ("session", True), ("drafter", True), ("implementor", False)):
            with self.subTest(key):
                self.set_config(limits={"max_children": {key: 2}})
                out, _ = self.run_gate(self.base())
                self.assertEqual(out.startswith("FAIL dispatch.input"), not ok, out)
                if not ok:
                    self.assertIn("implementor", out)

    def test_fork_refused(self):                                    # I11
        for st, ok in (("fork", False), ("Fork", False), ("FORK", False), ("general-purpose", True), (None, True)):
            with self.subTest(st):
                d = self.base()
                if st is not None:
                    d["subagent_type"] = st
                self.assertEqual(self.only(d, "fork").startswith("PASS"), ok)
        self.assertEqual(self.only(self.base(subagent_type="fork"), "fork"), "FAIL dispatch.fork: subagent_type is fork")

    def test_dependent_lines_fail_closed(self):                     # I13
        out, code = self.lines(self.base(prompt="## Role\nimplementer\n"))
        self.assertEqual(code, 1)
        self.assertEqual(out[0], "PASS dispatch.input")
        self.assertTrue(any(ln.startswith("FAIL dispatch.grammar: missing heading ## Brief") for ln in out), out)
        self.assertIn("FAIL dispatch.model: not checked: dispatch.grammar failed", out)
        self.assertIn("FAIL dispatch.block: not checked: dispatch.grammar failed", out)
        out, _ = self.lines(self.base(prompt=prompt("implementor")))
        self.assertTrue(any(ln.startswith("FAIL dispatch.role: ") for ln in out))
        for name in ("dispatcher", "depth", "tier", "top-tier", "block"):
            self.assertTrue(any(ln.startswith("FAIL dispatch.%s: not checked: " % name) for ln in out), (name, out))
        self.assertEqual(len([ln for ln in out if ln.startswith(("PASS", "FAIL"))]), len(ALL_PASS))

    def test_prompts_never_read_from_root(self):                    # H9
        other = os.path.join(self.root, "skills", "strict-delivery", "prompts")
        os.makedirs(other)
        with open(os.path.join(other, "implementer.md"), "w", encoding="utf-8") as f:
            f.write("a different block\n")
        self.assertEqual(self.only(self.base(), "block"), "PASS dispatch.block")
        out, _ = self.run_gate(self.base(), prompts=False)       # the default: the installed package's own prompts
        self.assertIn("FAIL dispatch.block: ## Strict block is not the block", out)
        self.assertNotIn(other, out)
        decoy = os.path.join(self.tmp, "cwd", "skills", "strict-delivery", "prompts")      # nor under the cwd
        os.makedirs(decoy)
        with open(os.path.join(decoy, "implementer.md"), "w", encoding="utf-8", newline="") as f:
            f.write(block("implementer"))
        before = os.getcwd()
        os.chdir(os.path.join(self.tmp, "cwd"))
        self.addCleanup(os.chdir, before)
        out, _ = self.run_gate(self.base(), prompts=False)
        self.assertIn("FAIL dispatch.block: ## Strict block is not the block", out)

    def test_strict_block_variants(self):                           # H8 through the gate
        t = block("implementer")
        for name, body, ok in (("equal", t, True), ("trailing space", t.replace("body", "body "), False),
                               ("another role's", block("controller"), False)):
            with self.subTest(name):
                self.assertEqual(self.only(self.base(prompt=prompt("implementer", body=body)), "block").startswith("PASS"), ok)
        self.assertTrue(self.only(self.base(prompt=prompt("implementer").replace("\n\n## Task", "\n## Task")), "block")
                        .startswith("FAIL"))                       # missing final empty line
        self.assertTrue(self.only(self.base(prompt=prompt("implementer").replace("\n", "\r\n")), "block")
                        .startswith("FAIL"))                       # CRLF
        os.unlink(os.path.join(self.prompts, "implementer.md"))
        got = self.only(self.base(), "block")
        self.assertIn("implementer.md cannot be read", got)


class ModelTierTest(GateCase):
    def test_absent_tool_model_fails(self):                         # M1
        d = self.base()
        del d["model"]
        self.assertEqual(self.only(d, "model"), "FAIL dispatch.model: the dispatch call passes no model")
        self.assertEqual(self.only(d, "tier"), "FAIL dispatch.tier: not checked: dispatch.model failed")

    def test_model_variants(self):                                  # M1
        for name, model, body, ok in (("equal", "sonnet", "sonnet", True), ("different", "opus", "sonnet", False),
                                      ("case", "Sonnet", "sonnet", False), ("two lines", "sonnet", "sonnet\nsonnet", False),
                                      ("empty body", "sonnet", "", False), ("padded", "sonnet", "\nsonnet\n", True)):
            with self.subTest(name):
                d = self.base(prompt=prompt("implementer", model=body), model=model)
                self.assertEqual(self.only(d, "model").startswith("PASS"), ok)

    def test_tier_each_role(self):                                  # M3: each role at, above, below MIN_TIERS
        self.set_config(models={"tiers": {"tier1": "haiku", "tier2": "sonnet", "tier3": "opus", "tier4": "fable"}})
        for role, need in dispatch.MIN_TIERS.items():
            for tier in (1, 2, 3, 4):
                with self.subTest(role=role, tier=tier):
                    d = self.base(role, model=MODELS[tier], prompt=prompt(role, model=MODELS[tier]))
                    got = self.only(d, "tier")
                    self.assertEqual(got.startswith("PASS"), tier >= need, got)

    def test_tier_names(self):                                      # M2
        got = self.only(self.base(model="mystery", prompt=prompt("implementer", model="mystery")), "tier")
        self.assertEqual(got, "FAIL dispatch.tier: model 'mystery' is named by no tier")
        self.set_config(models={"tiers": {"tier2": "same", "tier3": "same"}})
        got = self.only(self.base(model="same", prompt=prompt("implementer", model="same")), "tier")
        self.assertTrue(got.startswith("FAIL dispatch.tier: model 'same' is named by more than one tier"), got)

    def test_top_tier_fallback(self):                               # M4, M8
        fv = lambda m: self.base("final_verifier", model=m, prompt=prompt("final_verifier", model=m))
        self.assertEqual(self.only(fv("opus"), "tier"), "PASS dispatch.tier")             # default fallback tier3
        self.assertTrue(self.only(fv("sonnet"), "tier").startswith("FAIL dispatch.tier"))
        self.set_config(top_tier_fallback="tier2")
        self.assertEqual(self.only(fv("sonnet"), "tier"), "PASS dispatch.tier")
        self.assertTrue(self.only(fv("haiku"), "tier").startswith("FAIL"))
        for bad in ("tier9", "tier4"):
            self.set_config(top_tier_fallback=bad)
            got = self.only(fv("opus"), "tier")
            self.assertTrue(got.startswith("FAIL dispatch.tier") and "top_tier_fallback" in got, got)
        self.set_config(top_tier_roles=["exception_reviewer"])
        self.assertTrue(self.only(fv("opus"), "tier").startswith("FAIL dispatch.tier: final_verifier needs tier4"))
        self.set_config(top_tier_roles="x")
        self.assertTrue(self.run_gate(fv("opus"))[0].startswith("FAIL dispatch.input"))

    def test_top_tier_fallback_value_types(self):                   # F-2c3-R1-3, P:2064
        """A top_tier_fallback that is not a str naming a set tier of tier1-tier3 fails dispatch.tier, and only for a
        dispatch of a top_tier_roles role whose minimum is tier4, tier4 being unset; every other dispatch passes."""
        cases = ((3, "3"), (None, "None"), (["tier3"], "['tier3']"), ("tier9", "tier9"), (True, "True"), ("", ""),
                 ("tier4", "tier4"), ({"a": 1}, "{'a': 1}"), ("Tier3", "Tier3"),
                 (["tier3", "tier2"], "['tier3', 'tier2']"))
        for bad, shown in cases:
            self.set_config(top_tier_fallback=bad)
            for role in ("final_verifier", "exception_reviewer"):
                with self.subTest(fallback=repr(bad), role=role):
                    d = self.base(role, model="opus", prompt=prompt(role, model="opus"))
                    out, code = self.lines(d)
                    self.assertEqual(code, 1)
                    self.assertEqual(out, ["PASS dispatch.input", "PASS dispatch.fork", "PASS dispatch.grammar",
                                           "PASS dispatch.role", "PASS dispatch.dispatcher", "PASS dispatch.program", "PASS dispatch.stream", "PASS dispatch.depth",
                                           "PASS dispatch.concurrency", "PASS dispatch.children", "PASS dispatch.model",
                                           "FAIL dispatch.tier: top_tier_fallback '%s' names a tier that is unset or "
                                           "not tier1-tier4" % shown,
                                           "FAIL dispatch.top-tier: not checked: dispatch.tier failed",
                                           "PASS dispatch.block", "PASS dispatch.budget", "PASS dispatch.size",
                                           "PASS dispatch.claims", "PASS dispatch.decisions"])
            for role in dispatch.ROLES:                              # every other role: unaffected, whole run passes
                if dispatch.MIN_TIERS[role] < 4 and role not in ("program_controller", "stream_controller"):
                    with self.subTest(fallback=repr(bad), role=role):
                        out, code = self.lines(self.base(role))
                        self.assertEqual((out, code), (ALL_PASS, 0))
        self.set_config(models={"tiers": {"tier1": "haiku", "tier2": "sonnet", "tier3": "opus", "tier4": "fable"}},
                        top_tier_fallback=3)                        # tier4 set: the fallback is never read
        d = self.base("final_verifier", model="fable", prompt=prompt("final_verifier", model="fable"))
        self.assertEqual(self.lines(d), (ALL_PASS, 0))
        self.set_config(top_tier_roles=["exception_reviewer"], top_tier_fallback=3)   # not a top_tier_roles role
        d = self.base("final_verifier", model="opus", prompt=prompt("final_verifier", model="opus"))
        self.assertEqual(self.only(d, "tier"),
                         "FAIL dispatch.tier: final_verifier needs tier4, which is unset, and is not in top_tier_roles")

    def test_top_tier_roles_bad_shapes_fail_input(self):            # F-2c3-R1-3: fail closed, for every role
        for bad in ("final_verifier", 3, [3], [""], None, [None], ["final_verifier", ""], {"final_verifier": 1}, True,
                    ["final_verifier", ["x"]]):
            self.set_config(top_tier_roles=bad)
            for role in ("implementer", "final_verifier", "controller"):
                with self.subTest(top_tier_roles=repr(bad), role=role):
                    out, code = self.run_gate(self.base(role))
                    self.assertEqual((out, code), ("FAIL dispatch.input: input: config top_tier_roles must be a list "
                                                   "of non-empty strings\n", 1))
        self.set_config(top_tier_roles=[])                          # an empty list is a list: no top tier role
        self.assertEqual(self.lines(self.base()), (ALL_PASS, 0))
        self.set_config(top_tier_roles=["final_verifier"])
        self.assertEqual(self.lines(self.base()), (ALL_PASS, 0))

    def test_top_tier_set(self):                                    # M5
        self.set_config(models={"tiers": {"tier1": "haiku", "tier2": "sonnet", "tier3": "opus", "tier4": "fable"}},
                        top_tier_fallback="tier2")
        fv = lambda m: self.base("final_verifier", model=m, prompt=prompt("final_verifier", model=m))
        self.assertEqual(self.only(fv("fable"), "tier"), "PASS dispatch.tier")
        self.assertTrue(self.only(fv("opus"), "tier").startswith("FAIL dispatch.tier"))

    def test_top_tier_only_for_top_tier_roles(self):                # M6, R2
        self.set_config(models={"tiers": {"tier1": "haiku", "tier2": "sonnet", "tier3": "opus", "tier4": "fable"}})
        ctl = lambda role, m: self.base(role, model=m, prompt=prompt(role, model=m))
        self.assertEqual(self.only(ctl("final_verifier", "fable"), "top-tier"), "PASS dispatch.top-tier")
        self.assertEqual(self.only(ctl("controller", "fable"), "top-tier"),
                         "FAIL dispatch.top-tier: tier4 is only for top_tier_roles, not controller")
        self.assertEqual(self.only(ctl("controller", "opus"), "top-tier"), "PASS dispatch.top-tier")
        self.set_config()
        self.assertEqual(self.only(ctl("controller", "opus"), "top-tier"), "PASS dispatch.top-tier")   # tier4 unset

    def test_top_tier_roles_default(self):                          # M7, D9
        self.set_config(models={"tiers": {"tier3": "opus", "tier4": "fable"}})
        self.assertEqual(self.only(self.base("exception_reviewer", model="fable",
                                              prompt=prompt("exception_reviewer", model="fable")), "top-tier"),
                         "PASS dispatch.top-tier")
        self.assertTrue(self.only(self.base("audit_reviewer", model="fable", prompt=prompt("audit_reviewer", model="fable")),
                                  "top-tier").startswith("FAIL"))

    def test_plan_writer_dispatch_from_session_passes(self):        # B8
        d = self.base("plan_writer", model="opus", prompt=prompt("plan_writer", model="opus"))
        self.assertEqual(self.lines(d), (ALL_PASS, 0))
        d = self.base("plan_writer", model="sonnet", prompt=prompt("plan_writer", model="sonnet"))
        self.assertTrue(self.only(d, "tier").startswith("FAIL"))
        for role in ("plan_reviewer",):
            d = self.base(role, model="opus", prompt=prompt(role, model="opus"))
            self.assertEqual(self.lines(d), (ALL_PASS, 0))

    def test_drafter_dispatch_at_tier2_passes(self):                # B8
        d = self.base("drafter", model="sonnet", prompt=prompt("drafter", model="sonnet"))
        out, code = self.lines(d)
        self.assertEqual((out, code), (ALL_PASS, 0))
        d = self.base("drafter", model="haiku", prompt=prompt("drafter", model="haiku"))
        out, code = self.lines(d)
        self.assertIn("FAIL dispatch.tier: tier1 is below the minimum tier2 of drafter", out)
        self.assertEqual(code, 1)

    def test_task_reviewer_minimum_is_tier2(self):                  # owner model-policy 2026-11-17: task reviewers on tier2
        self.assertEqual(dispatch.MIN_TIERS["task_reviewer"], 2)
        for model, want in (("haiku", "FAIL dispatch.tier: tier1 is below the minimum tier2 of task_reviewer"),
                            ("sonnet", "PASS dispatch.tier"), ("opus", "PASS dispatch.tier")):
            with self.subTest(model=model):
                d = self.base("task_reviewer", model=model, prompt=prompt("task_reviewer", model=model))
                self.assertEqual(self.only(d, "tier"), want)
        for role in ("final_reviewer", "final_verifier"):           # unchanged: the final roles keep their minimum
            self.assertEqual(dispatch.MIN_TIERS[role], {"final_reviewer": 3, "final_verifier": 4}[role])


class SmallGateTest(GateCase):
    def setUp(self):
        super().setUp()
        self.fid = "F-20261031-k3f9"
        write_record(self.root, ".strict-delivery/state/findings/%s.yml" % self.fid,
                     fin_row(self.fid, 1, "LOW", "d-" + self.fid, False))
        commit_all(self.root, "finding")
        self.a = git(self.root, "rev-parse", "HEAD")
        with open(os.path.join(self.root, "x.txt"), "w") as f:
            f.write("x\n")
        self.b = commit_all(self.root, "fix")
        # task_reviewer's minimum is tier2 (owner 2026-11-17), so the only tier a small re-review can save is tier1
        self.set_config(reviews={"small": {"tier": "tier1"}})

    def small(self, role="task_reviewer", model="haiku", line=None, findings=None, **over):
        line = LINE % (self.a[:12], self.b[:12]) if line is None else line
        findings = self.fid if findings is None else findings
        return self.base(role, model=model, prompt=prompt(role, model=model, brief="intro\n" + line + "\nend",
                                                          findings=findings), **over)

    def test_small_re_review_below_min_tier_passes(self):           # S13
        out, code = self.lines(self.small())
        self.assertEqual(code, 0, out)
        self.assertIn("PASS dispatch.tier", out)
        self.assertIn("PASS dispatch.small", out)
        self.assertEqual(out.index("PASS dispatch.small") - out.index("PASS dispatch.tier"), 1)   # plan order

    def test_small_re_review_failing_condition_refused(self):       # S14
        for name, kw in (("not a finding", {"findings": "F-20261031-zzzz"}), ("no ids", {"findings": ""}),
                         ("round 5", {"line": (LINE % (self.a[:12], self.b[:12])).replace("round=2", "round=5")})):
            with self.subTest(name):
                out, code = self.lines(self.small(**kw))
                self.assertEqual(code, 1)
                self.assertTrue(any(ln.startswith("FAIL dispatch.small: ") for ln in out), out)
                self.assertTrue(any(ln.startswith("FAIL dispatch.tier: tier1 is below") for ln in out), out)

    def test_small_tier_variants(self):                             # S13
        # a small tier at or above the minimum (tier2) is allowed and saves nothing: tier2 passes on its own
        for cfgtier, tier, ok in (("tier1", 1, True), ("tier1", 2, True), ("tier2", 1, False), ("tier2", 2, True),
                                  ("tier3", 1, False), ("tier3", 2, True), ("tier3", 3, True)):
            with self.subTest(cfgtier=cfgtier, tier=tier):
                self.set_config(reviews={"small": {"tier": cfgtier}})
                a = git(self.root, "rev-parse", "HEAD~1")
                b = git(self.root, "rev-parse", "HEAD")
                d = self.small(model=MODELS[tier], line=LINE % (self.a[:12], self.b[:12]))
                got = self.only(d, "tier")
                self.assertEqual(got.startswith("PASS"), ok, got)
                del a, b

    def test_small_line_at_min_tier(self):                          # S15, D11
        for line in ("small-re-review: plan=p", (LINE % (self.a[:12], self.b[:12])).replace("round=2", "round=5")):
            out, code = self.lines(self.small(model="opus", line=line))
            self.assertIn("PASS dispatch.tier", out)
            self.assertTrue(any(ln.startswith("FAIL dispatch.small") for ln in out), out)
            self.assertEqual(code, 1)

    def test_small_line_long_numbers(self):                         # F-2c3-R1-4, I1, I2, K1 (G1)
        ln = LINE % (self.a[:12], self.b[:12])
        for lim in INT_LIMITS:
            with int_limit(lim):
                self.small_line_long_numbers(ln, lim)

    def small_line_long_numbers(self, ln, lim):
        for n in (1, 9, 10, 11, 600):          # narrowed ids of any length up to 600 digits parse; round 2 allows only 1
            with self.subTest(limit=lim, n=n, key="narrowed"):
                out, code = self.lines(self.small(line=ln.replace("narrowed=none", "narrowed=1,%s" % ("7" * n))))
                self.assertEqual(code, 1, out)
                self.assertIn("FAIL dispatch.small: signals: narrowing %s is outside 1..1 (the contract is narrowed "
                              "after a review, not the last)" % ("7" * n), out)
                self.assertNotIn("is malformed", "\n".join(out))
        with self.subTest(limit=lim, key="narrowed", n="one id"):
            out, code = self.lines(self.small(line=ln.replace("narrowed=none", "narrowed=1")))
            self.assertEqual(code, 0, out)
            self.assertIn("PASS dispatch.small", out)
            self.assertIn("PASS dispatch.tier", out)
        for n in (1, 9, 10, 11, 600):                               # a long round is parsed, then refused as a reason
            with self.subTest(limit=lim, n=n, key="round"):
                out, code = self.lines(self.small(line=ln.replace("round=2", "round=%s" % ("7" * n))))
                self.assertEqual(code, 1)
                self.assertIn("FAIL dispatch.small: round %s: only rounds 1-4 may be small; round 5 always runs at "
                              "the minimum tier" % ("7" * n), out)
                self.assertIn("FAIL dispatch.tier: tier1 is below the minimum tier2 of task_reviewer", out)
        for n in (601, 700, 4300, 4301):
            for key, text in (("round", ln.replace("round=2", "round=" + "7" * n)),
                              ("narrowed", ln.replace("narrowed=none", "narrowed=" + "7" * n)),
                              ("narrowed", ln.replace("narrowed=none", "narrowed=1," + "7" * n))):
                with self.subTest(limit=lim, n=n, key=key):
                    out, code = self.lines(self.small(line=text))
                    self.assertEqual(code, 1)
                    self.assertIn("FAIL dispatch.small: small-re-review: key %s is malformed" % key, out)
                    self.assertTrue(any(x.startswith("FAIL dispatch.tier") for x in out), out)
        for key, text in (("round", ln.replace("round=2", "round=٥")),
                          ("round", ln.replace("round=2", "round=５")),
                          ("narrowed", ln.replace("narrowed=none", "narrowed=٥"))):        # K2
            with self.subTest(limit=lim, key=key, shape="non-ASCII digit"):
                out, code = self.lines(self.small(line=text))
                self.assertEqual(code, 1)
                self.assertIn("FAIL dispatch.small: small-re-review: key %s is malformed" % key, out)

    def test_malformed_below_min_fails_both(self):                  # S3
        out, _ = self.lines(self.small(line="small-re-review: plan=p"))
        self.assertTrue(any(ln.startswith("FAIL dispatch.small: small-re-review: key task") for ln in out), out)
        self.assertTrue(any(ln.startswith("FAIL dispatch.tier") for ln in out))

    def test_small_line_ignored_on_other_roles(self):               # S5
        for role in ("final_reviewer", "implementer"):
            out, _ = self.lines(self.small(role=role, model="haiku"))
            self.assertFalse(any("dispatch.small" in ln for ln in out), out)
            self.assertTrue(any(ln.startswith("FAIL dispatch.tier") for ln in out))
        out, _ = self.lines(self.small(role="task_reviewer", model="haiku", line="no small line here"))
        self.assertFalse(any("dispatch.small" in ln for ln in out))
        self.assertTrue(any(ln.startswith("FAIL dispatch.tier") for ln in out))


class RegisterTest(GateCase):
    def decision(self, did, status="answered", **kw):
        row = {"id": did, "status": status, "class": "scope", "effect": "lasting", "question": "q", "answer": "a",
               "topics": [], "applies_to": []}
        row.update(kw)
        write_record(self.root, ".strict-delivery/state/decisions/%s.yml" % did, row)

    def test_decisions_line(self):                                  # Q2
        self.decision("DEC-20261031-k3f9")
        self.decision("DEC-20261031-m4n5", status="open")
        mk = lambda text: self.base(prompt=prompt("implementer", brief=text))
        self.assertEqual(self.only(mk("none"), "decisions"), "PASS dispatch.decisions")
        self.assertEqual(self.only(mk("see DEC-20261031-k3f9."), "decisions"), "PASS dispatch.decisions")
        self.assertEqual(self.only(mk("see DEC-20261031-m4n5"), "decisions"),
                         "FAIL dispatch.decisions: DEC-20261031-m4n5 is an open decision")
        self.assertEqual(self.only(mk("see DEC-20261031-zzzz"), "decisions"),
                         "FAIL dispatch.decisions: DEC-20261031-zzzz names no decision")
        self.assertEqual(self.only(mk("XDEC-20261031-zzzz DEC-20261031-zzzza"), "decisions"), "PASS dispatch.decisions")
        # the strict block is never read for ids
        d = self.base(prompt=prompt("implementer", body="# Strict block: implementer\n\nDEC-20261031-zzzz\n"))
        with open(os.path.join(self.prompts, "implementer.md"), "w") as f:
            f.write("# Strict block: implementer\n\nDEC-20261031-zzzz\n")
        self.assertEqual(self.only(d, "decisions"), "PASS dispatch.decisions")

    def test_in_force_lines(self):                                  # Q3
        self.decision("DEC-20261031-k3f9", applies_to=["gates/*.py"])
        self.decision("DEC-20261031-m4n5", applies_to=["docs/**"])
        self.decision("DEC-20261031-p6q7", applies_to=["gates/*.py"], supersedes="DEC-20261031-k3f9")
        self.decision("DEC-20261031-r8s9", applies_to=["gates/*.py"], status="open")
        d = self.base(prompt=prompt("implementer", brief="edit `gates/x.py`, then (src/y.txt)."))
        out, _ = self.lines(d)
        self.assertEqual([ln for ln in out if "in-force" in ln], ["PASS dispatch.in-force.DEC-20261031-p6q7"])
        d = self.base(prompt=prompt("implementer", brief="docs/a/b.md gates/z.py"))
        out, _ = self.lines(d)
        self.assertEqual([ln for ln in out if "in-force" in ln],
                         ["PASS dispatch.in-force.DEC-20261031-m4n5", "PASS dispatch.in-force.DEC-20261031-p6q7"])

    def claim_fixture(self):
        for rel, text in (("docs/a.md", "# A\n"), ("src/x.txt", "x\n")):
            p = os.path.join(self.root, rel)
            os.makedirs(os.path.dirname(p), exist_ok=True)
            with open(p, "w") as f:
                f.write(text)
        blob = git(self.root, "hash-object", "--", "src/x.txt")
        c = {"id": "C-20261031-k3f9", "text": "x holds", "cites": [{"path": "src/x.txt", "lines": "1", "blob": blob}],
             "direct": "grep -n x src/x.txt", "contradiction": "grep -c y src/x.txt", "by": "implementer"}
        write_record(self.root, ".strict-delivery/state/claims/docs--a.yml",
                     {"schema": CTAG, "document": "docs/a.md", "claims": [c]})
        commit_all(self.root, "claims")

    def test_claims_line(self):                                     # Q1
        self.claim_fixture()
        mk = lambda text: self.base(prompt=prompt("implementer", claims=text))
        self.assertEqual(self.only(mk(""), "claims"), "PASS dispatch.claims")
        self.assertEqual(self.only(mk("C-20261031-k3f9"), "claims"), "PASS dispatch.claims")
        self.assertEqual(self.only(mk("C-20261031-zzzz"), "claims"), "FAIL dispatch.claims: C-20261031-zzzz names no claim")
        with open(os.path.join(self.root, "src/x.txt"), "w") as f:
            f.write("changed\n")
        got = self.only(mk("C-20261031-k3f9"), "claims")
        self.assertTrue(got.startswith("FAIL dispatch.claims: C-20261031-k3f9 is stale: "), got)

    def test_exception_groups(self):                                # V3
        self.claim_fixture()
        d = self.base(prompt=prompt("implementer", claims="C-20261031-k3f9"))
        if not hasattr(builtins, "ExceptionGroup"):
            self.skipTest("ExceptionGroup is absent before Python 3.11")
        eg = ExceptionGroup("x", [ValueError()])           # noqa: F821
        with mock.patch.object(claims_lib, "load", side_effect=eg):
            out, code = self.run_gate(d)
        self.assertEqual((out, code), ("FAIL dispatch.input: ExceptionGroup: x (1 sub-exception)\n", 1))
        beg = BaseExceptionGroup("x", [KeyboardInterrupt()])   # noqa: F821
        with mock.patch.object(claims_lib, "load", side_effect=beg):
            with self.assertRaises(BaseExceptionGroup):         # noqa: F821
                self.run_gate(d)


class VersionTest(GateCase):
    def test_digit_limits_same_on_both(self):                       # V1, I3, I4, K1 (G2, G3)
        for lim in INT_LIMITS:
            with int_limit(lim):
                self.digit_limits_same_on_both(lim)

    def test_derived_max_depth_printed_in_full(self):               # I5 (G4): max_depth = env depth + 1 has 601 digits
        nines, ten = "9" * 600, "1" + "0" * 600
        want_depth = ("FAIL dispatch.depth: dispatcher depth %s + 1 + 1 level(s) below controller exceeds max_depth %s"
                      % (nines, ten))
        raw = json.dumps({"prompt": prompt("controller", model="sonnet"), "model": "sonnet", "program_live": False,
                          "dispatcher": {"id": "session", "depth": 0, "live_children": 0, "live_total": 0}})
        raw = raw.replace('"depth": 0', '"depth": ' + nines)
        outs = []
        for lim in INT_LIMITS:
            with int_limit(lim):
                os.environ[ENV_D] = nines
                with self.subTest(limit=lim):
                    out, code = self.run_gate(self.write_input(raw.encode()))
                    outs.append(out)
                    self.assertEqual(code, 1)
                    self.assertEqual(len(out.splitlines()), 18, out)
                    self.assertIn(want_depth, out.splitlines())
        self.assertEqual(len(set(outs)), 1)                          # the same bytes under every limit setting
        os.environ.pop(ENV_D)

    def test_non_ascii_digits_in_integers(self):                    # K2: no isdigit/isdecimal decides
        for lim in INT_LIMITS:
            with int_limit(lim):
                for text in ('"٥"', '"５"', '"\U0001FAE8"'):
                    with self.subTest(limit=lim, text=text):
                        d = json.dumps(self.base()).replace('"depth": 0', '"depth": ' + text)
                        out, code = self.run_gate(self.write_input(d.encode()))
                        self.assertEqual((out.count("\n"), code), (1, 1))
                        self.assertTrue(out.startswith("FAIL dispatch.input: input: dispatcher.depth must be"), out)
                for name in (ENV_D, ENV_C):
                    for val in ("٥", "５"):
                        os.environ[name] = val
                        with self.subTest(limit=lim, env=name, value=val):
                            out, code = self.run_gate(self.base())
                            self.assertEqual(code, 1)
                            self.assertTrue(out.startswith("FAIL dispatch.input: input: %s must be a decimal" % name), out)
                        os.environ.pop(name)

    def digit_limits_same_on_both(self, lim):
        """The whole output, not a prefix: the reason text is the gate's own on both interpreters (F-2c3-R1-5)."""
        def raw(field, text):
            disp = {"depth": "0", "live_children": "0", "live_total": "0"}
            disp[field] = text
            return ('{"prompt": %s, "model": "sonnet", "dispatcher": {"id": "session", "depth": %s, "live_children": %s, '
                    '"live_total": %s}, "program_live": false}' % (json.dumps(prompt("implementer")), disp["depth"],
                                                                   disp["live_children"], disp["live_total"])).encode()

        def refused(path):                      # the gate's own text, written here, with no interpreter wording in it
            return "FAIL dispatch.input: input: %s: not valid UTF-8 JSON (an integer of more than 600 digits)\n" % path

        for field in ("depth", "live_children", "live_total"):
            for text in ("9" * 601, "-" + "9" * 601, "1" + "0" * 699, "9" * 4300, "9" * 4301, "-" + "9" * 4301,
                         "1" + "0" * 4300, "9" * 4301 + "0" * 3):
                with self.subTest(limit=lim, field=field, digits=len(text.lstrip("-")), sign=text[0]):
                    path = self.write_input(raw(field, text))
                    self.assertEqual(self.run_gate(path), (refused(path), 1))
            with self.subTest(limit=lim, field=field, digits=600, sign="-"):  # parsed (the sign is no digit), then negative
                self.assertEqual(self.run_gate(self.write_input(raw(field, "-" + "9" * 600))),
                                 ("FAIL dispatch.input: input: dispatcher.%s must be an integer of at least 0\n" % field,
                                  1))
            with self.subTest(limit=lim, field=field, digits=600):       # 600 digits parse, then the line judges them
                out, code = self.lines(self.write_input(raw(field, "9" * 600)))
                self.assertEqual(out, {
                    "depth": ["PASS dispatch.input", "PASS dispatch.fork", "PASS dispatch.grammar", "PASS dispatch.role",
                              "PASS dispatch.dispatcher", "PASS dispatch.program", "PASS dispatch.stream", "FAIL dispatch.depth: dispatcher depth %s + 1 + 0 "
                              "level(s) below implementer exceeds max_depth 3" % ("9" * 600), "PASS dispatch.concurrency",
                              "PASS dispatch.children", "PASS dispatch.model", "PASS dispatch.tier",
                              "PASS dispatch.top-tier", "PASS dispatch.block", "PASS dispatch.budget",
                              "PASS dispatch.size", "PASS dispatch.claims", "PASS dispatch.decisions"],
                    "live_children": ALL_PASS,
                    "live_total": ["PASS dispatch.input", "PASS dispatch.fork", "PASS dispatch.grammar",
                                   "PASS dispatch.role", "PASS dispatch.dispatcher", "PASS dispatch.program", "PASS dispatch.stream", "PASS dispatch.depth",
                                   "FAIL dispatch.concurrency: %s running + 1 exceeds max_concurrent 20" % ("9" * 600),
                                   "PASS dispatch.children", "PASS dispatch.model", "PASS dispatch.tier",
                                   "PASS dispatch.top-tier", "PASS dispatch.block", "PASS dispatch.budget",
                                   "PASS dispatch.size", "PASS dispatch.claims", "PASS dispatch.decisions"]}[field])
                self.assertEqual(code, 0 if field == "live_children" else 1)
        for name, text in ((ENV_D, "depth"), (ENV_C, "concurrency")):
            for n in (601, 700, 4300, 4301, 5000):
                os.environ[name] = "9" * n
                with self.subTest(limit=lim, env=name, digits=n):
                    self.assertEqual(self.run_gate(self.base()), (
                        "FAIL dispatch.input: input: %s must be a decimal integer of at least 1 (digits 0-9 only, no sign, "
                        "space or leading zero, at most 600 digits)\n" % name, 1))
            os.environ[name] = "9" * 600
            with self.subTest(limit=lim, env=name, digits=600):          # accepted, min with the default
                self.assertEqual(self.lines(self.base()), (ALL_PASS, 0))
            os.environ.pop(name)
        big = prompt("implementer").replace("tokens=1000", "tokens=" + "1" * 4301)
        self.assertEqual(self.lines(self.base(prompt=big)), (ALL_PASS, 0))                 # budget by regex only

    def test_unicode_version_independent(self):                     # V2
        for cp in ("\U0001fae8", "ࡰ"):
            for field, data in (("id", self.base(dispatcher=dict(SESSION, id="a" + cp))),
                                ("role", self.base(prompt=prompt("implementer" + cp))),
                                ("model", self.base(model="sonnet" + cp)),
                                ("key", self.base(prompt=prompt("task_reviewer", brief="small-re-review: plan=p " + cp + "=1"),
                                                  model="haiku"))):
                with self.subTest(cp=hex(ord(cp[0])), field=field):
                    out, code = self.run_gate(data)
                    self.assertEqual(code, 1)
                    self.assertTrue(out.isascii(), out)           # escaped through result's frozen table
        out, _ = self.run_gate(self.base(prompt=prompt("implementerࡰ")))
        self.assertIn("FAIL dispatch.role: the first non-empty line of ## Role must be exactly one role id, not "
                      "'implementer\\u0870'", out)


REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BRIEF = "program: %s\nstream: a" % NAME
PROG_ORDER = ["PASS dispatch.dispatcher", "PASS dispatch.program", "PASS dispatch.stream"]


def ids(out):
    return [ln.split(":")[0].split(" ")[1] for ln in out]


class ProgramLinesTest(GateCase):
    """Task P4.3, rows GL1-GL21 of task-P4.3-domain.md with D-Q5 (a): the lines come right after dispatch.dispatcher."""

    def setUp(self):
        super().setUp()
        for key, val in (("color.ui", "always"), ("color.diff", "always"), ("core.abbrev", "7")):
            git(self.root, "config", key, val)

    def stream_dispatch(self, brief=BRIEF, live=True, **over):
        d = self.base("stream_controller", program_live=live, prompt=prompt("stream_controller", brief=brief,
                                                                           model=MODELS[3]))
        d.update(over)
        return d

    def test_session_dispatches_stream_controller_in_live_program(self):     # GL1, Q-H5 (a)
        add_program(self.root)
        out, code = self.lines(self.stream_dispatch())
        self.assertEqual(code, 0, out)
        self.assertEqual(out[4:7], PROG_ORDER)
        self.assertEqual(ids(out)[:8], ["dispatch.input", "dispatch.fork", "dispatch.grammar", "dispatch.role",
                                        "dispatch.dispatcher", "dispatch.program", "dispatch.stream", "dispatch.depth"])
        self.assertTrue(all(ln.startswith("PASS") for ln in out), out)

    def test_stream_controller_without_live_program_refused(self):           # GL2
        out, code = self.lines(self.stream_dispatch(live=False))
        self.assertEqual(code, 1)
        self.assertIn("FAIL dispatch.dispatcher: session may not dispatch stream_controller (program_live false; "
                      "allowed: none); register a program first with 'python3 -m gates program create <name>'", out)
        self.assertTrue(any(ln.startswith("FAIL dispatch.program: ") for ln in out), out)
        self.assertTrue(any(ln.startswith("FAIL dispatch.stream: ") for ln in out), out)

    def test_gate_claim_false_against_live_program_fails_program_line(self):  # GL3, GL4
        add_program(self.root)
        out, code = self.lines(self.base("implementer", program_live=False))
        self.assertEqual(code, 1)
        self.assertIn("PASS dispatch.dispatcher", out)
        got = [ln for ln in out if ln.startswith("FAIL dispatch.program")]
        self.assertEqual(got, ["FAIL dispatch.program: program_live is false in the input, but true in git "
                               "(1 live program(s))"])
        self.assertIn("PASS dispatch.stream", out)
        os.environ.pop(ENV_D, None)
        git(self.root, "branch", "-q", "-D", NAME + "/integration")
        d = self.base("controller", program_live=True, dispatcher=dict(SESSION, id="stream_controller", depth=1))
        out, code = self.lines(d)
        self.assertEqual(code, 1)
        self.assertIn("FAIL dispatch.program: program_live is true in the input, but false in git "
                      "(0 live program(s))", out)

    def test_session_dispatches_program_controller(self):                   # GL5
        add_program(self.root)
        out, code = self.lines(self.base("program_controller", program_live=True,
                                         prompt=prompt("program_controller", brief="program: " + NAME, model=MODELS[3])))
        self.assertEqual((out[4:8], code), (PROG_ORDER + ["PASS dispatch.depth"], 0), out)

    def test_program_roles_depth_matrix(self):                             # GL6
        add_program(self.root)
        for role in ("program_controller", "stream_controller"):
            brief = "program: " + NAME if role == "program_controller" else BRIEF
            for limit, env in ((3, None), (6, "5")):
                for depth in (0, 1):
                    want = {("program_controller", 3, 0): True, ("program_controller", 3, 1): False,
                            ("program_controller", 6, 0): True, ("program_controller", 6, 1): True,
                            ("stream_controller", 3, 0): True, ("stream_controller", 3, 1): True,
                            ("stream_controller", 6, 0): True, ("stream_controller", 6, 1): True}[(role, limit, depth)]
                    with self.subTest(role=role, limit=limit, depth=depth):
                        os.environ.pop(ENV_D, None)
                        if env:
                            os.environ[ENV_D] = env
                        # a depth-1 dispatcher of program_controller (the one controller the session may not be at depth 1)
                        disp = dict(SESSION, depth=depth)
                        out, _ = self.lines(self.base(role, program_live=True, dispatcher=disp,
                                                      prompt=prompt(role, brief=brief, model=MODELS[3])))
                        self.assertIn("PASS dispatch.dispatcher", out)
                        self.assertIn("PASS dispatch.program", out)
                        self.assertEqual(any(ln.startswith("PASS dispatch.depth") for ln in out), want, out)

    def test_program_controller_dispatches_stream_controller(self):         # GL7
        add_program(self.root)
        d = self.stream_dispatch(dispatcher=dict(SESSION, id="program_controller", depth=1))
        out, code = self.lines(d)
        self.assertEqual((out[4:8], code), (PROG_ORDER + ["PASS dispatch.depth"], 0), out)

    def test_stream_controller_cannot_dispatch_program_controller(self):    # GL8
        add_program(self.root)
        d = self.base("program_controller", program_live=True, dispatcher=dict(SESSION, id="stream_controller", depth=1),
                      prompt=prompt("program_controller", brief="program: " + NAME, model=MODELS[3]))
        self.assertTrue(self.only(d, "dispatcher").startswith("FAIL dispatch.dispatcher: stream_controller may not "))

    def test_worker_dispatcher_refused_with_program_lines(self):            # GL9
        add_program(self.root)
        for w in ("implementer", "task_reviewer"):
            for role in ("stream_controller", "program_controller"):
                with self.subTest(w=w, role=role):
                    out, code = self.lines(self.base(role, program_live=True, dispatcher=dict(SESSION, id=w),
                                                     prompt=prompt(role, brief=BRIEF, model=MODELS[3])))
                    self.assertIn("FAIL dispatch.dispatcher: %s is a worker role, and a worker dispatches no agent" % w, out)
                    self.assertTrue({"dispatch.program", "dispatch.stream"} <= set(ids(out)))
                    self.assertEqual(code, 1)

    def test_program_lines_not_checked_without_role(self):                  # GL10
        for brief_prompt in (prompt("implementer").replace("## Role\nimplementer\n\n", ""),
                             prompt("implementer").replace("## Role\nimplementer", "## Role\nboss")):
            out, code = self.lines(self.base(prompt=brief_prompt))
            self.assertEqual(code, 1)
            self.assertIn("FAIL dispatch.dispatcher: not checked: dispatch.role failed", out)
            self.assertIn("FAIL dispatch.program: not checked: dispatch.role failed", out)
            self.assertIn("FAIL dispatch.stream: not checked: dispatch.role failed", out)
            i = ids(out)
            self.assertEqual(i[i.index("dispatch.dispatcher"):i.index("dispatch.dispatcher") + 4],
                             ["dispatch.dispatcher", "dispatch.program", "dispatch.stream", "dispatch.depth"])

    def test_input_failure_prints_only_input_line(self):                    # GL11
        out, code = self.lines(self.base(program_live="yes"))
        self.assertEqual((len(out), code), (1, 1))
        self.assertTrue(out[0].startswith("FAIL dispatch.input: "))

    def test_program_line_joins_reasons(self):                              # GL12
        add_program(self.root)
        out, _ = self.lines(self.stream_dispatch(brief="nothing", live=False))
        got = [ln for ln in out if ln.startswith("FAIL dispatch.program: ")][0]
        parts = got[len("FAIL dispatch.program: "):].split("; ")
        self.assertEqual(len(parts), 2, got)
        self.assertTrue(parts[0].startswith("program_live is false in the input"))
        self.assertTrue(parts[1].startswith("## Brief holds no line 'program: <program>'"))

    def test_stream_line_fails_for_unknown_stream(self):                    # BL14 through the gate
        add_program(self.root)
        out, code = self.lines(self.stream_dispatch(brief="program: %s\nstream: nope" % NAME))
        self.assertEqual(code, 1)
        self.assertIn("PASS dispatch.program", out)
        self.assertTrue(any(ln.startswith("FAIL dispatch.stream: ") for ln in out))

    def test_stream_not_checked_after_program_failure(self):                # D-Q4 through the gate
        add_program(self.root)
        out, _ = self.lines(self.stream_dispatch(brief="program: 20261102-y\nstream: a"))
        self.assertIn("FAIL dispatch.stream: stream not checked: the program line failed", out)

    def test_program_lines_git_failure(self):                              # GL15, D-Q3: live_programs' GateError
        with mock.patch.object(programs, "live_programs", side_effect=GateError("refs are broken")):
            out, code = self.lines(self.base())
        self.assertEqual((out, code), (["FAIL dispatch.input: refs are broken"], 1))

    def test_program_roles_min_tier(self):                                  # GL17
        add_program(self.root)
        for role in ("program_controller", "stream_controller"):
            brief = "program: " + NAME if role == "program_controller" else BRIEF
            for model, ok in ((MODELS[3], True), (MODELS[2], False), (MODELS[1], False)):
                with self.subTest(role=role, model=model):
                    d = self.base(role, program_live=True, model=model, prompt=prompt(role, brief=brief, model=model))
                    self.assertEqual(self.only(d, "tier").startswith("PASS"), ok)

    def test_run_all_has_no_dispatch_line(self):                           # GL21
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(io.StringIO()):
            gates_main.main(["run_all", "--root", self.root])
        self.assertNotIn("dispatch.", buf.getvalue())

    def test_gate_dispatch_subprocess(self):                               # GL18
        add_program(self.root)
        path = self.write_input(self.stream_dispatch())
        env = dict(os.environ, PYTHONPATH=REPO)
        p = subprocess.run([sys.executable, "-m", "gates", "check", "dispatch", "--root", self.root, "--input", path,
                            "--prompts", self.prompts], cwd=REPO, env=env, stdout=subprocess.PIPE,
                           stderr=subprocess.PIPE)
        inproc, code = self.lines(path)
        self.assertEqual((p.returncode, p.stdout.decode("utf-8").splitlines()), (code, inproc))
        self.assertEqual(p.returncode, 0, p.stdout)
        self.assertEqual(p.stdout.decode("utf-8").splitlines()[4:7], PROG_ORDER)

    def real(self, role):
        with open(os.path.join(REPO, "skills", "strict-delivery", "prompts", role + ".md"), encoding="utf-8",
                  newline="") as fh:
            return fh.read()

    def real_dispatch(self, role, **over):
        brief = "program: " + NAME if role == "program_controller" else BRIEF
        return self.base(role, program_live=True, prompt=prompt(role, brief=brief, model=MODELS[3],
                                                                body=self.real(role)), **over)

    def test_program_role_blocks_present_byte_equal_and_absent(self):      # GL16, plan P:3218
        add_program(self.root)
        real_dir = os.path.join(REPO, "skills", "strict-delivery", "prompts")
        for role in ("program_controller", "stream_controller"):
            d = self.real_dispatch(role)
            with self.subTest(role=role, case="present"):
                out, code = self.run_gate(d, "--prompts", real_dir, prompts=False)
                self.assertIn("PASS dispatch.block\n", out)
                self.assertEqual(code, 0, out)
            for name, body in (("one byte", self.real(role).replace("Zero bugs.", "Zero bug.", 1)
                                if role == "stream_controller" else self.real(role).replace("Sync.", "Sync", 1)),
                               ("trailing space", self.real(role).replace("\n\n", " \n\n", 1)),
                               ("CRLF", self.real(role).replace("\n", "\r\n")),
                               ("BOM", "﻿" + self.real(role))):
                with self.subTest(role=role, case=name):
                    bad = self.real_dispatch(role)
                    bad["prompt"] = prompt(role, brief="program: %s\nstream: a" % NAME, model=MODELS[3], body=body)
                    out, code = self.run_gate(bad, "--prompts", real_dir, prompts=False)
                    self.assertIn("FAIL dispatch.block: ## Strict block is not the block ", out)
            with self.subTest(role=role, case="absent"):
                empty = os.path.join(self.tmp, "emptyprompts")
                os.makedirs(empty, exist_ok=True)
                out, code = self.run_gate(d, "--prompts", empty, prompts=False)
                self.assertIn("FAIL dispatch.block: strict block file %s cannot be read (No such file or directory)"
                              % os.path.join(empty, role + ".md"), out)
                self.assertEqual(code, 1)

    def test_default_prompts_dir_serves_program_blocks(self):              # GL19, via the subprocess's own package
        add_program(self.root)
        os.makedirs(os.path.join(self.root, "skills", "strict-delivery", "prompts"))     # a decoy under --root
        for role in ("program_controller", "stream_controller"):
            path = self.write_input(self.real_dispatch(role))
            p = subprocess.run([sys.executable, "-m", "gates", "check", "dispatch", "--root", self.root, "--input", path],
                               cwd=REPO, env=dict(os.environ, PYTHONPATH=REPO), stdout=subprocess.PIPE,
                               stderr=subprocess.PIPE)
            out = p.stdout.decode("utf-8")
            self.assertEqual(p.returncode, 0, out)
            self.assertIn("PASS dispatch.block\n", out)
            self.assertNotIn("FAIL", out)


class StepFiveTest(GitIsolatedTestCase):
    """Task P4.3 Step 5 (rows EN1-EN9, D-Q10 (a)): a repository carrying this checkout's real gates package and prompt
    blocks; ``program create``, then the commit of the program folder on the integration branch, then the gate."""

    def setUp(self):
        super().setUp()
        for name in (ENV_D, ENV_C):
            os.environ.pop(name, None)
        from tests import test_program_cli as pcli
        self.pcli = pcli
        self.fx = pcli.Fx("create")
        self.fx.tmp, self.fx.work = self.tmp, self.work
        self.fx.addCleanup = self.addCleanup
        pcli.make_repo(self.work)
        self.fx.write_main(pcli.PG + "/%s.md" % pcli.PLAN, pcli.PLAN_TEXT)
        pcli.write_record(self.work, "%s/%s/breakdown.yml" % (pcli.PS, pcli.PLAN), pcli.breakdown_row())
        self.fx.decision(pcli.DEC)
        for key, val in (("color.ui", "always"), ("color.diff", "always"), ("core.abbrev", "7")):
            git(self.work, "config", key, val)
        shutil.copytree(os.path.join(REPO, "gates"), os.path.join(self.work, "gates"),
                        ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copytree(os.path.join(REPO, "profiles"), os.path.join(self.work, "profiles"))  # Task 4a.2: config.load reads profiles/<p>.yml
        shutil.copytree(os.path.join(REPO, "skills", "strict-delivery", "prompts"),
                        os.path.join(self.work, "skills", "strict-delivery", "prompts"))
        commit_all(self.work, "plan")
        self.fx.iw = os.path.join(self.tmp, "w", NAME, "integration")
        git(self.work, "worktree", "add", "-q", "-b", NAME + "/integration", self.fx.iw, "main")
        self.fx.sf = os.path.join(self.tmp, "streams.yml")
        self.fx.set_streams(pcli.streams_row())
        self.n = 0

    def gate(self, role="stream_controller", brief=BRIEF, live=True, dispatcher=None, body=None):
        self.n += 1
        with open(os.path.join(self.work, "skills", "strict-delivery", "prompts", role + ".md"), encoding="utf-8",
                  newline="") as fh:
            real = fh.read()
        model = config.load(self.work)["models"]["tiers"]["tier3"]
        data = {"prompt": prompt(role, brief=brief, model=model, body=real if body is None else body), "model": model,
                "dispatcher": dispatcher or dict(SESSION), "program_live": live}
        path = os.path.join(self.tmp, "step5-%d.json" % self.n)
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(data, fh)
        p = subprocess.run([sys.executable, "-m", "gates", "check", "dispatch", "--root", self.work, "--input", path],
                           cwd=self.work, env=dict(os.environ, PYTHONPATH=""), stdout=subprocess.PIPE,
                           stderr=subprocess.PIPE)
        return p.stdout.decode("utf-8").splitlines(), p.returncode

    def test_step5_enable(self):                                           # EN1-EN9
        code, out, err = self.fx.create()
        self.assertEqual((code, err, out), (0, "", "push %s/integration\n" % NAME))        # EN5
        before, bcode = self.gate()                                         # EN6: not committed yet: not live
        self.assertEqual(bcode, 1)
        self.assertTrue(any(ln.startswith("FAIL dispatch.program: ") for ln in before), before)
        self.fx.commit_iw()                                                 # D-Q10 (a)
        out, code = self.gate()                                             # EN8
        self.assertEqual(code, 0, out)
        self.assertTrue(out and all(ln.startswith("PASS ") for ln in out), out)
        for want in ("dispatch.dispatcher", "dispatch.program", "dispatch.stream", "dispatch.block", "dispatch.tier",
                     "dispatch.depth"):
            self.assertIn("PASS " + want, out)
        out, code = self.gate("program_controller", brief="program: " + NAME)
        self.assertEqual(code, 0, out)
        for name, kw, want in (                                             # EN9
                ("claim", dict(live=False), "FAIL dispatch.program: "),
                ("unknown stream", dict(brief="program: %s\nstream: nope" % NAME), "FAIL dispatch.stream: "),
                ("no program line", dict(brief="stream: a"), "FAIL dispatch.program: "),
                ("worker dispatcher", dict(dispatcher=dict(SESSION, id="implementer")), "FAIL dispatch.dispatcher: "),
                ("block byte", dict(body="x"), "FAIL dispatch.block: ")):
            with self.subTest(name):
                out, code = self.gate(**kw)
                self.assertEqual(code, 1, out)
                self.assertTrue(any(ln.startswith(want) for ln in out), out)
        git(self.work, "worktree", "remove", "--force", self.fx.iw)
        git(self.work, "branch", "-q", "-D", NAME + "/integration")
        out, code = self.gate()
        self.assertEqual(code, 1)
        self.assertTrue(any(ln.startswith("FAIL dispatch.program: ") for ln in out), out)


# ---------------------------------------------------------------- Task 4b.2: project roles, budget caps, prompt size cap
# Rows RO, MC, DR, MT, PP, BU, SZ, LN, CF, V of task-4b.2-domain.md; every expected line is written out by hand.

FRAMEWORK_IDS = ["program_controller", "stream_controller", "controller", "implementer", "implementer_transcription",
                 "task_reviewer", "final_reviewer", "final_verifier", "exception_reviewer", "audit_reviewer",
                 "audit_verifier", "investigator", "plan_writer", "plan_reviewer", "drafter"]
TIERS4 = {"tiers": {"tier1": "haiku", "tier2": "sonnet", "tier3": "opus", "tier4": "fable"}}
BUDGET_HEAD = "## Budget: tokens=1000 minutes=10"
BLOCK_ERR = "FAIL dispatch.block: ## Strict block is not the block p.md byte for byte ("


def with_budget(text, tokens, minutes):
    assert BUDGET_HEAD in text
    return text.replace(BUDGET_HEAD, "## Budget: tokens=%s minutes=%s" % (tokens, minutes), 1)


class ProjectCase(GateCase):
    """``doc_writer`` (prompt ``p.md``, min_tier tier2) in the config and its prompt file in the working tree."""

    def setUp(self):
        super().setUp()
        self.write_prompt("p.md", block("doc_writer"))
        self.set_roles()

    def write_prompt(self, rel, text):
        path = os.path.join(self.root, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as f:
            f.write(text if isinstance(text, bytes) else text.encode("utf-8"))
        return path

    def set_roles(self, roles=None, **extra):
        roles = {"doc_writer": {"prompt": "p.md", "min_tier": "tier2"}} if roles is None else roles
        self.set_config(roles=roles, **extra)

    def proj(self, role="doc_writer", model="sonnet", body=None, **over):
        d = {"prompt": prompt(role, model=model, body=body), "model": model, "dispatcher": dict(SESSION),
             "program_live": False}
        d.update(over)
        return d

    def run_json(self, data):
        argv = ["check", "dispatch", "--json", "--root", self.root, "--input", self.write_input(data),
                "--prompts", self.prompts]
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(io.StringIO()):
            gates_main.main(argv)
        return json.loads(buf.getvalue())


class RolesTest(ProjectCase):
    def test_project_role_dispatch_passes(self):                    # DR2, PP3, LN1
        out, code = self.lines(self.proj())
        self.assertEqual((out, code), (ALL_PASS, 0))

    def test_project_role_collision_fails(self):                    # RO4, CF3, Q2
        for rid in FRAMEWORK_IDS:
            with self.subTest(rid):
                self.set_roles({rid: {"prompt": "p.md", "min_tier": "tier2"}})
                out, code = self.lines(self.base())
                self.assertEqual(code, 1)
                self.assertIn("FAIL dispatch.role: %s: a project role may not reuse a framework role id" % rid, out)
                self.assertIn("FAIL dispatch.dispatcher: not checked: dispatch.role failed", out)
                self.assertIn("FAIL dispatch.block: not checked: dispatch.role failed", out)
                self.assertIn("FAIL dispatch.budget: not checked: dispatch.role failed", out)
                self.assertNotIn("FAIL dispatch.input", "\n".join(out))

    def test_two_collisions_name_first_sorted(self):                # RO5, RO6
        e = {"prompt": "p.md", "min_tier": "tier2"}
        self.set_roles({"plan_writer": e, "doc_writer": e, "drafter": e})
        out, _ = self.lines(self.base())
        self.assertEqual(self.only(self.base(), "role"),
                         "FAIL dispatch.role: drafter: a project role may not reuse a framework role id")

    def test_project_role_named_session(self):                      # RO8, Q3
        self.set_roles({"session": {"prompt": "p.md", "min_tier": "tier2"}})
        self.assertEqual(self.only(self.base(), "role"),
                         "FAIL dispatch.role: session: a project role may not reuse the dispatcher id session")

    def test_collision_with_max_children_key(self):                 # MC9, BU21
        e = {"prompt": "p.md", "min_tier": "tier2"}
        self.set_roles({"plan_writer": e}, limits={"max_children": {"plan_writer": 2}},
                       budgets={"plan_writer": {"tokens": 5}})
        out, _ = self.run_gate(self.base())
        self.assertTrue(out.startswith("PASS dispatch.input\n"), out)
        self.assertIn("FAIL dispatch.role: plan_writer: a project role may not reuse a framework role id", out)

    def test_project_role_cannot_dispatch(self):                    # DR6, Q-H4, MC10
        both = {"doc_writer": {"prompt": "p.md", "min_tier": "tier2"}, "doc_two": {"prompt": "p.md", "min_tier": "tier2"}}
        self.set_roles(both)
        for child in ("implementer", "controller", "doc_two"):
            for live in (True, False):
                with self.subTest(child, live=live):
                    d = self.proj(child) if child == "doc_two" else self.base(child)
                    d["dispatcher"] = dict(SESSION, id="doc_writer")
                    d["program_live"] = live
                    out, _ = self.lines(d)
                    self.assertIn("FAIL dispatch.dispatcher: doc_writer is a worker role, and a worker dispatches no "
                                  "agent", out)
                    self.assertNotIn("FAIL dispatch.input", "\n".join(out))

    def test_project_role_takes_worker_row(self):                   # DR3, DR4, DR5
        passing = {(False, "session"), (False, "controller"), (True, "stream_controller"), (True, "controller")}
        for live in (True, False):
            for did in FRAMEWORK_IDS + ["session"]:
                with self.subTest(live=live, dispatcher=did):
                    got = self.only(self.proj(dispatcher=dict(SESSION, id=did), program_live=live), "dispatcher")
                    self.assertEqual(got.startswith("PASS"), (live, did) in passing, got)
        got = self.only(self.proj(program_live=True), "dispatcher")
        self.assertEqual(got, "FAIL dispatch.dispatcher: session may not dispatch doc_writer (program_live true; "
                              "allowed: stream_controller, controller)")

    def test_unknown_dispatcher_id_fails_input(self):               # DR7
        for did in ("boss", "implementor", "Doc_writer"):
            with self.subTest(did):
                out, code = self.run_gate(self.proj(dispatcher=dict(SESSION, id=did)))
                self.assertEqual((out.startswith("FAIL dispatch.input"), code), (True, 1))

    def test_project_role_depth_as_worker(self):                    # DR8
        c = dict(SESSION, id="controller")
        self.assertEqual(self.only(self.proj(dispatcher=dict(c, depth=2)), "depth"), "PASS dispatch.depth")
        self.assertEqual(self.only(self.proj(dispatcher=dict(c, depth=3)), "depth"),
                         "FAIL dispatch.depth: dispatcher depth 3 + 1 + 0 level(s) below doc_writer exceeds max_depth 3")

    def test_role_exact(self):                                      # DR9
        for text in ("doc_writer ", " doc_writer", "Doc_writer", "doc_writer extra"):
            with self.subTest(text):
                d = self.proj()
                d["prompt"] = d["prompt"].replace("## Role\ndoc_writer\n", "## Role\n%s\n" % text, 1)
                self.assertTrue(self.only(d, "role").startswith("FAIL dispatch.role: the first non-empty line"))
        d = self.proj()
        d["prompt"] = d["prompt"].replace("## Role\ndoc_writer\n", "## Role\ndoc_writer\nthen text\n", 1)
        self.assertEqual(self.only(d, "role"), "PASS dispatch.role")

    def test_no_roles_project_role_id_in_role_fails(self):          # DR1
        self.set_config()
        self.assertEqual(self.only(self.proj(), "role"), "FAIL dispatch.role: the first non-empty line of ## Role "
                                                         "must be exactly one role id, not 'doc_writer'")

    def test_constants_unchanged_after_project_dispatch(self):      # DR11, RO14
        before = (dispatch.ROLES, dispatch.CONTROLLER_ROLES, dict(dispatch.MIN_TIERS),
                  {k: dict(v) for k, v in dispatch.DISPATCHERS.items()})
        self.lines(self.proj())
        self.assertEqual(before, (dispatch.ROLES, dispatch.CONTROLLER_ROLES, dispatch.MIN_TIERS, dispatch.DISPATCHERS))
        self.assertNotIn("doc_writer", dispatch.DISPATCHERS[True])

    def test_small_line_ignored_for_project_role(self):             # DR12
        d = self.proj()
        d["prompt"] = d["prompt"].replace("## Brief\nb\n", "## Brief\n%s\n" % (LINE % ("a" * 7, "b" * 7)), 1)
        out, code = self.lines(d)
        self.assertEqual((out, code), (ALL_PASS, 0))

    def test_project_role_top_tier(self):                           # DR13, MT6
        self.set_roles(models=TIERS4, roles={"doc_writer": {"prompt": "p.md", "min_tier": "tier4"}})
        d = self.proj(model="fable")
        self.assertEqual(self.only(d, "top-tier"), "FAIL dispatch.top-tier: tier4 is only for top_tier_roles, not "
                                                   "doc_writer")
        self.assertEqual(self.only(d, "tier"), "PASS dispatch.tier")
        self.set_roles(models=TIERS4, roles={"doc_writer": {"prompt": "p.md", "min_tier": "tier4"}},
                       top_tier_roles=["doc_writer"])
        self.assertEqual(self.only(d, "top-tier"), "PASS dispatch.top-tier")

    def test_project_role_min_tier_below_equal_above(self):         # MT4
        self.set_roles(models=TIERS4)
        self.assertEqual(self.only(self.proj(model="haiku"), "tier"),
                         "FAIL dispatch.tier: tier1 is below the minimum tier2 of doc_writer")
        self.assertEqual(self.only(self.proj(model="sonnet"), "tier"), "PASS dispatch.tier")
        self.assertEqual(self.only(self.proj(model="opus"), "tier"), "PASS dispatch.tier")

    def test_project_role_tier4_unset_never_passes(self):           # MT5
        self.set_roles({"doc_writer": {"prompt": "p.md", "min_tier": "tier4"}}, top_tier_roles=["doc_writer"])
        self.assertEqual(self.only(self.proj(model="opus"), "tier"),
                         "FAIL dispatch.tier: tier3 is below the minimum tier4 of doc_writer")
        # Decision (controller, 2026-11-22), MT5 amended: dispatch.top-tier is PASS whenever the tier is known (3 != 4),
        # even after dispatch.tier failed, as for a framework role (plan :4414 "the order of every existing line is
        # unchanged").
        self.assertEqual(self.only(self.proj(model="opus"), "top-tier"), "PASS dispatch.top-tier")

    def test_project_role_model_and_fork_as_framework(self):        # DR14, DR16
        d = self.proj()
        del d["model"]
        self.assertEqual(self.only(d, "model"), "FAIL dispatch.model: the dispatch call passes no model")
        self.assertEqual(self.only(d, "tier"), "FAIL dispatch.tier: not checked: dispatch.model failed")
        self.assertEqual(self.only(self.proj(subagent_type="fork"), "fork"), "FAIL dispatch.fork: subagent_type is fork")

    def test_project_role_program_line_only_mismatch(self):         # DR15
        d = self.proj(dispatcher=dict(SESSION, id="controller"), program_live=True)
        out, _ = self.lines(d)
        self.assertIn("FAIL dispatch.program: program_live is true in the input, but false in git (0 live program(s))", out)
        self.assertIn("PASS dispatch.stream", out)

    def test_project_role_dispatcher_cap_line_independent(self):    # MC12
        self.set_roles(limits={"max_children": {"doc_writer": 1}})
        d = self.proj(dispatcher=dict(SESSION, id="doc_writer", live_children=1))
        out, _ = self.lines(d)
        self.assertIn("FAIL dispatch.dispatcher: doc_writer is a worker role, and a worker dispatches no agent", out)
        self.assertIn("FAIL dispatch.children: 1 running children + 1 exceeds limits.max_children.doc_writer 1", out)


class MaxChildrenKeyTest(ProjectCase):
    def test_project_role_is_a_max_children_key(self):             # MC3, MC4
        self.set_roles(limits={"max_children": {"doc_writer": 2}})
        out, _ = self.run_gate(self.proj())
        self.assertNotIn("FAIL dispatch.input", out)
        self.set_roles(limits={"max_children": {"implementor": 2}})
        out, code = self.run_gate(self.proj())
        self.assertEqual((out, code), ("FAIL dispatch.input: input: limits.max_children.implementor names no role\n", 1))

    def test_max_children_key_without_role_fails_input(self):      # MC5
        self.set_config(limits={"max_children": {"doc_writer": 2}})
        self.assertEqual(self.run_gate(self.proj()),
                         ("FAIL dispatch.input: input: limits.max_children.doc_writer names no role\n", 1))

    def test_max_children_key_variants_same_on_both(self):         # MC6, V2
        for key, shown in (("Doc_writer", "Doc_writer"), ("doc_writer ", "doc_writer "), ("Ꟁ", "\\ua7c0"),
                           ("\U0001fae8", "\\U0001fae8"), ("﻿doc", "\\ufeffdoc")):
            with self.subTest(repr(key)):
                self.set_roles(limits={"max_children": {key: 1}})
                self.assertEqual(self.run_gate(self.proj()),
                                 ("FAIL dispatch.input: input: limits.max_children.%s names no role\n" % shown, 1))

    def test_max_children_first_bad_key_named(self):               # MC7
        self.set_roles(limits={"max_children": {"doc_writer": 1, "implementor": 1, "zzz": 1}})
        self.assertEqual(self.run_gate(self.proj()),
                         ("FAIL dispatch.input: input: limits.max_children.implementor names no role\n", 1))

    def test_override_max_children_project_key(self):              # MC11, CF12: the real override route
        dec = "DEC-20261111-abcd"
        write_record(self.root, ".strict-delivery/state/decisions/%s.yml" % dec,
                     {"id": dec, "status": "answered", "class": "profile-override", "effect": "lasting",
                      "question": "q", "answer": "a", "topics": [], "applies_to": []})
        ovr = {"limits.max_children.doc_writer": {"value": 2, "decision": dec}}
        self.set_roles(overrides=ovr)                               # with the roles entry: the override reaches the gate
        self.assertEqual(config.load(self.root)["limits"]["max_children"], {"doc_writer": 2})
        self.assertEqual(self.lines(self.proj()), (ALL_PASS, 0))
        self.set_config(overrides=ovr)                              # without it: the key names no role
        self.assertEqual(self.run_gate(self.proj()),
                         ("FAIL dispatch.input: input: limits.max_children.doc_writer names no role\n", 1))

    def test_max_children_key_nul_newline_empty_injected(self):    # MC6, MC8, MC13: shapes the YAML writer cannot carry
        base = config.load(self.root)
        for key, shown in (("doc\x00writer", "doc\\x00writer"), ("doc_writer\n", "doc_writer\\n"),
                           ("\ndoc_writer", "\\ndoc_writer"), ("doc_writer\x00", "doc_writer\\x00")):
            with self.subTest(repr(key)):
                cfg = dict(base, limits={"max_children": {key: 1}})
                with mock.patch.object(config, "load", return_value=cfg):
                    self.assertEqual(self.run_gate(self.proj()),
                                     ("FAIL dispatch.input: input: limits.max_children.%s names no role\n" % shown, 1))
        with mock.patch.object(config, "load", return_value=dict(base, limits={"max_children": {}})):
            self.assertEqual(self.lines(self.proj()), (ALL_PASS, 0))        # MC8
        cfg = dict(base, limits={"max_children": {"doc_writer": 1}})          # MC13: a worker's cap is accepted, never read
        with mock.patch.object(config, "load", return_value=cfg):
            self.assertEqual(self.lines(self.proj()), (ALL_PASS, 0))

    def test_max_children_builtin_keys(self):                      # MC1, MC2
        for key in FRAMEWORK_IDS + ["session"]:
            with self.subTest(key):
                self.set_config(limits={"max_children": {key: 2}})
                self.assertNotIn("FAIL dispatch.input", self.run_gate(self.base())[0])


class ProjectPromptTest(ProjectCase):
    def blk(self, text):
        return self.proj(body=text)

    def test_prompt_path_not_from_prompts_dir(self):                # PP23
        with open(os.path.join(self.prompts, "doc_writer.md"), "w", encoding="utf-8", newline="") as f:
            f.write(block("doc_writer"))
        os.remove(os.path.join(self.root, "p.md"))
        self.assertEqual(self.only(self.proj(), "block"),
                         "FAIL dispatch.block: strict block file p.md cannot be read (No such file or directory)")

    def test_project_prompt_missing_fails_block(self):              # PP5, PP14
        for rel in ("p.md", "nodir/p.md"):
            with self.subTest(rel):
                self.set_roles({"doc_writer": {"prompt": rel, "min_tier": "tier2"}} )
                if rel == "p.md":
                    os.remove(os.path.join(self.root, "p.md"))
                self.assertEqual(self.only(self.proj(), "block"),
                                 "FAIL dispatch.block: strict block file %s cannot be read (No such file or directory)"
                                 % rel)

    def test_project_block_byte_variants(self):                     # PP4, PP25
        good = block("doc_writer")
        for name, body in (("one char", good.replace("body", "bodx")), ("trailing space", good + " "),
                           ("crlf", good.replace("\n", "\r\n")), ("bom", "﻿" + good),
                           ("framework block", block("implementer")), ("extra newline", good + "\n"),
                           ("empty", "")):
            with self.subTest(name):
                self.assertTrue(self.only(self.blk(body), "block").startswith(BLOCK_ERR))
        self.write_prompt("p.md", "")
        self.assertEqual(self.only(self.blk(""), "block"), "PASS dispatch.block")
        self.write_prompt("p.md", good.rstrip("\n"))
        self.assertTrue(self.only(self.blk(good), "block").startswith(BLOCK_ERR))
        self.write_prompt("p.md", good.replace("\n", "\r\n"))
        self.assertEqual(self.only(self.blk(good.replace("\n", "\r\n")), "block"), "PASS dispatch.block")
        self.assertTrue(self.only(self.blk(good), "block").startswith(BLOCK_ERR))

    def test_block_diff_offset_names_both_characters(self):          # D-4: the first differing offset and the two characters
        good = block("doc_writer")
        self.assertEqual(self.only(self.blk(good.replace("body", "bodx")), "block"),
                         "FAIL dispatch.block: ## Strict block is not the block p.md byte for byte "
                         "(first diff at offset 32: got 'x', expected 'y')")

    def test_block_diff_body_ends_first(self):                       # D-4: a length mismatch, the body is shorter
        good = block("doc_writer")
        self.assertEqual(self.only(self.blk(good.rstrip("\n")), "block"),
                         "FAIL dispatch.block: ## Strict block is not the block p.md byte for byte "
                         "(first diff at offset 48: got '^EOF', expected '\\\\n')")

    def test_block_diff_file_longer_than_body(self):                 # D-4: the file outruns the body
        good = block("doc_writer")
        self.write_prompt("p.md", good + "more" * 20)
        self.assertEqual(self.only(self.blk(good), "block"),
                         "FAIL dispatch.block: ## Strict block is not the block p.md byte for byte "
                         "(the file is longer than the body, which ends at offset %d)" % (len(good) + 2))      # the body is "\n" + block + "\n"

    def test_project_prompt_symlink_fails_block(self):             # PP6-PP9
        os.rename(os.path.join(self.root, "p.md"), os.path.join(self.root, "real.md"))
        outside = os.path.join(self.tmp, "x.md")
        with open(outside, "w", encoding="utf-8", newline="") as f:
            f.write(block("doc_writer"))
        p = os.path.join(self.root, "p.md")
        for name, target in (("inside", "real.md"), ("outside", outside), ("dangling", "nothing.md"), ("loop", "p.md")):
            with self.subTest(name):
                os.symlink(target, p)
                try:
                    self.assertEqual(self.only(self.proj(), "block"),
                                     "FAIL dispatch.block: strict block file p.md is a symlink, never followed")
                finally:
                    os.unlink(p)

    def test_project_prompt_directory_fails_block(self):           # PP10
        os.remove(os.path.join(self.root, "p.md"))
        os.mkdir(os.path.join(self.root, "p.md"))
        self.assertEqual(self.only(self.proj(), "block"),
                         "FAIL dispatch.block: strict block file p.md is not a regular file")

    def test_project_prompt_fifo_fails_block_without_hanging(self):  # PP11, V4
        os.remove(os.path.join(self.root, "p.md"))
        os.mkfifo(os.path.join(self.root, "p.md"))
        path = self.write_input(self.proj())
        env = dict(os.environ, PYTHONPATH=REPO)
        p = subprocess.run([sys.executable, "-m", "gates", "check", "dispatch", "--root", self.root, "--input", path,
                            "--prompts", self.prompts], cwd=REPO, env=env, stdout=subprocess.PIPE,
                           stderr=subprocess.PIPE, timeout=30)
        self.assertIn("FAIL dispatch.block: strict block file p.md is not a regular file",
                      p.stdout.decode("utf-8").splitlines())

    def test_project_prompt_socket_fails_block(self):              # PP12
        import socket
        os.remove(os.path.join(self.root, "p.md"))
        s = socket.socket(socket.AF_UNIX)
        self.addCleanup(s.close)
        try:
            s.bind(os.path.join(self.root, "p.md"))
        except OSError as e:
            self.skipTest("cannot bind a socket here: %s" % e)
        self.assertEqual(self.only(self.proj(), "block"),
                         "FAIL dispatch.block: strict block file p.md is not a regular file")

    def test_project_prompt_parent_component_refused(self):        # PP13, PP14
        os.mkdir(os.path.join(self.root, "realdir"))
        self.write_prompt("realdir/doc.md", block("doc_writer"))
        os.symlink("realdir", os.path.join(self.root, "playbooks"))
        self.set_roles({"doc_writer": {"prompt": "playbooks/doc.md", "min_tier": "tier2"}})
        self.assertEqual(self.only(self.proj(), "block"), "FAIL dispatch.block: strict block file playbooks/doc.md: "
                                                          "the component 'playbooks' is a symlink or not a directory")
        self.set_roles({"doc_writer": {"prompt": "p.md/b.md", "min_tier": "tier2"}})
        self.assertEqual(self.only(self.proj(), "block"), "FAIL dispatch.block: strict block file p.md/b.md: "
                                                          "the component 'p.md' is a symlink or not a directory")

    def test_project_prompt_unreadable(self):                      # PP15
        path = os.path.join(self.root, "p.md")
        os.chmod(path, 0)
        self.addCleanup(os.chmod, path, 0o644)
        try:
            open(path, "rb").close()
        except OSError:
            pass
        else:
            self.skipTest("the process reads a mode 0 file")
        self.assertEqual(self.only(self.proj(), "block"),
                         "FAIL dispatch.block: strict block file p.md cannot be read (Permission denied)")

    def test_project_prompt_not_utf8(self):                        # PP16
        self.write_prompt("p.md", b"\xff\xfe")
        self.assertEqual(self.only(self.proj(), "block"), "FAIL dispatch.block: strict block file p.md is not valid UTF-8")

    def test_project_prompt_huge_file_not_read(self):              # PP17
        path = self.write_prompt("p.md", b"")
        os.truncate(path, 2 * 1024 ** 3)
        with mock.patch.object(os, "fdopen", side_effect=AssertionError("read")):
            self.assertTrue(self.only(self.proj(), "block").startswith(BLOCK_ERR))

    def test_project_prompt_swap_to_symlink_refused(self):         # PP18, V4
        os.rename(os.path.join(self.root, "p.md"), os.path.join(self.root, "real.md"))
        os.symlink("real.md", os.path.join(self.root, "p.md"))
        real = os.lstat
        regular = os.lstat(os.path.join(self.root, "real.md"))

        def lie(path, *a, **k):
            return regular if os.path.basename(path) == "p.md" else real(path, *a, **k)
        with mock.patch.object(os, "lstat", side_effect=lie):
            got = self.only(self.proj(), "block")
        self.assertTrue(got.startswith("FAIL dispatch.block: strict block file p.md cannot be read ("), got)

    def test_project_prompt_read_from_working_tree(self):          # PP19
        self.write_prompt("p.md", block("doc_writer") + "edited")
        self.assertTrue(self.only(self.proj(), "block").startswith(BLOCK_ERR))
        self.write_prompt("p.md", "other")
        self.assertEqual(self.only(self.blk("other"), "block"), "PASS dispatch.block")
        git(self.root, "checkout", "--", "p.md")
        self.assertEqual(self.only(self.proj(), "block"), "PASS dispatch.block")

    def test_project_prompt_root_through_symlink(self):            # PP20
        link = os.path.join(self.tmp, "rootlink")
        os.symlink(self.root, link)
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(io.StringIO()):
            gates_main.main(["check", "dispatch", "--root", link, "--input", self.write_input(self.proj()),
                             "--prompts", self.prompts])
        self.assertIn("PASS dispatch.block", buf.getvalue().splitlines())

    def test_project_prompt_name_read_as_given(self):              # PP26
        self.write_prompt("é.md", block("doc_writer"))
        self.set_roles({"doc_writer": {"prompt": "é.md", "min_tier": "tier2"}})
        self.assertEqual(self.only(self.proj(), "block"), "PASS dispatch.block")

    def test_project_prompt_name_too_long(self):                   # PP27
        self.set_roles({"doc_writer": {"prompt": "a" * 300 + ".md", "min_tier": "tier2"}})
        self.assertEqual(self.only(self.proj(), "block"), "FAIL dispatch.block: strict block file %s.md cannot be read "
                                                          "(File name too long)" % ("a" * 300))

    def test_two_project_roles_one_prompt_file(self):              # PP24
        e = {"prompt": "p.md", "min_tier": "tier2"}
        self.set_roles({"a": e, "b": e})
        for r in ("a", "b"):
            self.assertEqual(self.only(self.proj(r, body=block("doc_writer")), "block"), "PASS dispatch.block")

    def test_prompt_path_refused_values_fail_block(self):          # PP21 through the gate (injected cfg)
        base = config.load(self.root)
        for bad in ("../p.md", "/etc/passwd", "a//b.md", "./p.md", "p.txt", "p.md "):
            with self.subTest(bad):
                cfg = dict(base, roles={"doc_writer": {"prompt": bad, "min_tier": "tier2"}})
                with mock.patch.object(config, "load", return_value=cfg):
                    got = self.only(self.proj(), "block")
                self.assertEqual(got, "FAIL dispatch.block: roles.doc_writer.prompt is not a normalised "
                                      "repository-relative .md path")


class BudgetTest(ProjectCase):
    def caps(self, role="implementer", **c):
        self.set_roles(budgets={role: c})

    def test_budget_cap_exceeded(self):                            # BU3
        self.caps(tokens=50000)
        for n, want in ((49999, "PASS dispatch.budget"), (50000, "PASS dispatch.budget"),
                        (50001, "FAIL dispatch.budget: tokens 50001 exceeds the cap 50000")):
            with self.subTest(n):
                d = self.base()
                d["prompt"] = with_budget(d["prompt"], n, 10)
                self.assertEqual(self.only(d, "budget"), want)

    def test_budget_minutes_boundary(self):                        # BU4
        self.caps(minutes=30)
        for n, want in ((29, "PASS dispatch.budget"), (30, "PASS dispatch.budget"),
                        (31, "FAIL dispatch.budget: minutes 31 exceeds the cap 30")):
            with self.subTest(n):
                d = self.base()
                d["prompt"] = with_budget(d["prompt"], 5, n)
                self.assertEqual(self.only(d, "budget"), want)

    def test_budget_both_exceed_one_line(self):                    # BU5, BU6, BU7
        self.caps(tokens=50000, minutes=30)
        for t, m, want in ((60000, 40, "FAIL dispatch.budget: tokens 60000 exceeds the cap 50000; minutes 40 exceeds "
                                       "the cap 30"),
                           (60000, 30, "FAIL dispatch.budget: tokens 60000 exceeds the cap 50000"),
                           (50000, 40, "FAIL dispatch.budget: minutes 40 exceeds the cap 30")):
            d = self.base()
            d["prompt"] = with_budget(d["prompt"], t, m)
            self.assertEqual(self.only(d, "budget"), want)
        self.caps(tokens=5)
        d = self.base()
        d["prompt"] = with_budget(d["prompt"], 5, "9" * 500)
        self.assertEqual(self.only(d, "budget"), "PASS dispatch.budget")

    def test_budget_cap_absent_and_other_role(self):               # BU1, BU2, BU10
        d = self.base()
        d["prompt"] = with_budget(d["prompt"], 99999999, 99999999)
        self.assertEqual(self.only(d, "budget"), "PASS dispatch.budget")
        self.caps("controller", tokens=1, minutes=1)
        self.assertEqual(self.only(d, "budget"), "PASS dispatch.budget")
        self.caps("controller", tokens=1)
        d["dispatcher"] = dict(SESSION, id="controller")
        self.assertEqual(self.only(d, "budget"), "PASS dispatch.budget")

    def test_budget_project_role_cap(self):                        # BU9
        self.caps("doc_writer", tokens=5)
        d = self.proj()
        self.assertEqual(self.only(d, "budget"), "FAIL dispatch.budget: tokens 1000 exceeds the cap 5")

    def test_budget_key_naming_no_role(self):                      # BU19, Q5
        for key in ("nosuch", "session"):
            with self.subTest(key):
                self.caps(key, tokens=5)
                self.assertEqual(self.run_gate(self.base()),
                                 ("FAIL dispatch.input: input: budgets.%s names no role\n" % key, 1))
        self.caps("doc_writer", tokens=5)
        self.assertNotIn("FAIL dispatch.input", self.run_gate(self.base())[0])
        self.set_config(budgets={"doc_writer": {"tokens": 5}})
        self.assertEqual(self.run_gate(self.base()), ("FAIL dispatch.input: input: budgets.doc_writer names no role\n", 1))

    def test_budget_line_not_checked(self):                        # BU11-BU13
        self.caps(tokens=5)
        d = self.base()
        d["prompt"] = d["prompt"].replace(BUDGET_HEAD, "## Budget: tokens=0 minutes=10")
        self.assertEqual(self.only(d, "budget"), "FAIL dispatch.budget: not checked: dispatch.grammar failed")
        d = self.base()
        d["prompt"] = d["prompt"].replace("## Role\nimplementer", "## Role\nnobody")
        self.assertEqual(self.only(d, "budget"), "FAIL dispatch.budget: not checked: dispatch.role failed")

    def test_budget_numbers_come_from_the_heading(self):           # BU14, BU12 duplicate
        self.caps(tokens=50000)
        d = self.base(prompt=prompt("implementer", brief="tokens=99999999 minutes=99999999 and Budget: tokens=99999999"))
        self.assertEqual(self.only(d, "budget"), "PASS dispatch.budget")
        d = self.base()
        d["prompt"] = d["prompt"].replace("## Model\n", BUDGET_HEAD.replace("1000", "99999") + "\n\n## Model\n", 1)
        self.assertEqual(self.only(d, "budget"), "PASS dispatch.budget")           # judges the first heading

    def test_budget_huge_numbers_same_on_both(self):               # BU15-BU18, V1
        for lim in INT_LIMITS:
            with int_limit(lim):
                self.caps(tokens=5)
                for digits, want in ((599, "tokens %s exceeds the cap 5" % ("9" * 599)),
                                     (600, "tokens %s exceeds the cap 5" % ("9" * 600)),
                                     (601, "tokens (a number of 601 digits) exceeds the cap 5"),
                                     (4300, "tokens (a number of 4300 digits) exceeds the cap 5"),
                                     (4301, "tokens (a number of 4301 digits) exceeds the cap 5")):
                    with self.subTest(limit=lim, digits=digits):
                        d = self.base()
                        d["prompt"] = with_budget(d["prompt"], "9" * digits, 10)
                        self.assertEqual(self.only(d, "budget"), "FAIL dispatch.budget: " + want)
                with self.subTest(limit=lim, case="no cap"):
                    self.set_roles()
                    d = self.base()
                    d["prompt"] = with_budget(d["prompt"], "9" * 4301, 10)
                    self.assertEqual(self.only(d, "budget"), "PASS dispatch.budget")
                with self.subTest(limit=lim, case="cap of 600 digits"):
                    self.caps(tokens=int("9" * 600))
                    d = self.base()
                    d["prompt"] = with_budget(d["prompt"], "9" * 600, 10)
                    self.assertEqual(self.only(d, "budget"), "PASS dispatch.budget")

    def test_budget_json_line(self):                               # BU22
        self.caps(tokens=50000)
        d = self.base()
        d["prompt"] = with_budget(d["prompt"], 50001, 10)
        got = self.run_json(d)
        self.assertFalse(got["ok"])
        self.assertIn({"status": "FAIL", "id": "dispatch.budget", "reason": "tokens 50001 exceeds the cap 50000"},
                      got["lines"])

    def test_budget_and_size_exit_codes_and_order(self):           # LN3-LN5
        self.set_roles(budgets={"implementer": {"tokens": 5}}, dispatch={"max_prompt_chars": 5})
        out, code = self.lines(self.base())
        ids = [ln.split(":")[0] for ln in out]
        self.assertEqual(ids[13:17], ["PASS dispatch.block", "FAIL dispatch.budget", "FAIL dispatch.size",
                                      "PASS dispatch.claims"])
        self.assertEqual(code, 1)
        self.set_roles(budgets={"implementer": {"tokens": 5000}}, dispatch={"max_prompt_chars": 100000})
        self.assertEqual(self.lines(self.base()), (ALL_PASS, 0))


class SizeTest(ProjectCase):
    def sized(self, role, total, unit="x"):
        """A prompt of exactly ``total`` characters whose Brief holds ``unit`` copies and then ``x`` padding."""
        d = self.base(role) if role in dispatch.ROLES else self.proj(role)
        empty = len(prompt(role, brief="", model=d["model"]))
        pad = unit * 50
        pad += "x" * (total - empty - len(pad))
        d["prompt"] = prompt(role, brief=pad, model=d["model"])
        self.assertEqual(len(d["prompt"]), total)
        return d

    def test_prompt_size_boundary(self):                           # SZ2, SZ11
        self.set_config(dispatch={"max_prompt_chars": 5000})
        for n, want in ((4999, "PASS dispatch.size"), (5000, "PASS dispatch.size"),
                        (5001, "FAIL dispatch.size: the prompt holds 5001 characters, more than "
                               "dispatch.max_prompt_chars 5000")):
            with self.subTest(n):
                self.assertEqual(self.only(self.sized("implementer", n), "size"), want)

    def test_prompt_size_counts_characters(self):                  # SZ3
        self.set_config(dispatch={"max_prompt_chars": 5000})
        for name, unit in (("e-acute", "é"), ("emoji", "\U0001f600"), ("combining", "é"),
                           ("surrogate", "\ud800"), ("crlf", "\r\n"), ("bom", "﻿"), ("nul", "\x00"), ("ff", "\f")):
            for n, want in ((5000, "PASS dispatch.size"), (5001, "FAIL dispatch.size: the prompt holds 5001 characters, "
                                                                  "more than dispatch.max_prompt_chars 5000")):
                with self.subTest(name, n=n):
                    self.assertEqual(self.only(self.sized("implementer", n, unit), "size"), want)

    def test_prompt_size_whole_prompt(self):                       # SZ4
        self.set_config(dispatch={"max_prompt_chars": 100})
        d = self.base()
        n = len(d["prompt"])
        self.assertEqual(self.only(d, "size"), "FAIL dispatch.size: the prompt holds %d characters, more than "
                                               "dispatch.max_prompt_chars 100" % n)
        self.set_config(dispatch={"max_prompt_chars": n})
        self.assertEqual(self.only(d, "size"), "PASS dispatch.size")
        self.assertEqual(self.only(dict(d, prompt=d["prompt"].replace("\n", "\r\n")), "size")[:9], "FAIL disp")

    def test_size_cap_one_huge_and_every_role(self):               # SZ5, SZ6, SZ8
        self.set_roles(dispatch={"max_prompt_chars": 1})
        for d in (self.base(), self.base("controller"), self.proj()):
            self.assertTrue(self.only(d, "size").startswith("FAIL dispatch.size: the prompt holds "), d)
        out, _ = self.lines(self.base(prompt=""))
        self.assertIn("PASS dispatch.size", out)
        self.assertTrue(any(ln.startswith("FAIL dispatch.grammar") for ln in out))
        self.set_roles(dispatch={"max_prompt_chars": int("9" * 599)})
        self.assertEqual(self.only(self.base(), "size"), "PASS dispatch.size")

    def test_size_independent_of_grammar(self):                    # SZ7
        self.set_config(dispatch={"max_prompt_chars": 5})
        out, _ = self.lines(self.base(prompt="x" * 10))
        self.assertIn("FAIL dispatch.size: the prompt holds 10 characters, more than dispatch.max_prompt_chars 5", out)
        self.assertTrue(any(ln.startswith("FAIL dispatch.grammar") for ln in out))

    def test_size_absent_and_long(self):                           # SZ1, SZ10
        d = self.base()
        d["prompt"] = prompt("implementer", brief="x" * 5000000)
        self.assertEqual(self.only(d, "size"), "PASS dispatch.size")

    def test_size_json_line(self):                                 # SZ12
        self.set_config(dispatch={"max_prompt_chars": 5})
        n = len(self.base()["prompt"])
        got = self.run_json(self.base())
        self.assertIn({"status": "FAIL", "id": "dispatch.size",
                       "reason": "the prompt holds %d characters, more than dispatch.max_prompt_chars 5" % n},
                      got["lines"])


class InputShapeTest(ProjectCase):
    def injected(self, **extra):
        cfg = dict(config.load(self.root), **extra)
        with mock.patch.object(config, "load", return_value=cfg):
            return self.run_gate(self.proj())

    def test_new_input_failures_are_one_line(self):                # LN6, BU20, SZ9, RO10
        cap = "must be an integer of at least 1 and of at most 600 digits"
        shapes = [("budgets", {"implementer": {"tokens": v}}, "budgets.implementer.tokens: " + cap)
                  for v in (0, -1, True, "5", 2.5, None, [5], 10 ** 600)]
        shapes += [("budgets", {"implementer": {"minutes": 0}}, "budgets.implementer.minutes: " + cap)]
        shapes += [("budgets", v, "budgets must be a mapping") for v in (None, 5, [], "x", True)]
        shapes += [("budgets", {"implementer": v}, "budgets.implementer must be a mapping")
                   for v in (5, None, [], "x", True)]
        shapes += [("budgets", {"implementer": {"other": 1}}, "budgets.implementer: unknown key 'other'"),
                   ("budgets", {"nosuch": {"tokens": 5}}, "budgets.nosuch names no role")]
        shapes += [("dispatch", v, "dispatch must be a mapping") for v in (None, 5, [], "x", True)]
        shapes += [("dispatch", {"other": 1}, "dispatch: unknown key 'other'")]
        shapes += [("dispatch", {"max_prompt_chars": v}, "dispatch.max_prompt_chars: " + cap)
                   for v in (0, True, "5", 2.5, 10 ** 600)]
        shapes += [("roles", v, "roles must be a mapping") for v in (None, 5, True, "x", [])]
        shapes += [("roles", {1: {}}, "roles: a key must be a role id string"),    # 4b.2-followup FU2: was "'1' is not a role id ..."
                   ("roles", {"X": {}}, "roles: 'X' is not a role id [a-z][a-z0-9_]*"),
                   ("roles", {"a b": {}}, "roles: 'a b' is not a role id [a-z][a-z0-9_]*"),
                   ("roles", {"x\n": {}}, "roles: 'x\\n' is not a role id [a-z][a-z0-9_]*"),
                   ("roles", {"\n": {}}, "roles: '\\n' is not a role id [a-z][a-z0-9_]*"),
                   ("roles", {"": {}}, "roles: '' is not a role id [a-z][a-z0-9_]*"),
                   ("roles", {"a-b": {}}, "roles: 'a-b' is not a role id [a-z][a-z0-9_]*"),
                   ("roles", {"Ꟁ": {}}, "roles: '\\ua7c0' is not a role id [a-z][a-z0-9_]*")]   # FU3, V2
        for key, val, reason in shapes:
            with self.subTest(key, val=repr(val)[:30]):
                self.assertEqual(self.injected(**{key: val}), ("FAIL dispatch.input: input: %s\n" % reason, 1))

    def test_non_str_keys_are_named_refusals(self):                # F2 (review 1): BU20 "a non-str key", MC, SZ9
        class S(str):
            pass
        keys = [("a", "b"), ("a",), None, 1, True, S("implementer")]
        for k in keys:
            with self.subTest("budgets", key=repr(k)):
                self.assertEqual(self.injected(budgets={k: {"tokens": 5}}),
                                 ("FAIL dispatch.input: input: budgets: a key must be a role id string\n", 1))
            with self.subTest("max_children", key=repr(k)):
                self.assertEqual(self.injected(limits={"max_children": {k: 1}}),
                                 ("FAIL dispatch.input: input: limits.max_children: a key must be a role id string\n", 1))
        for k in (("a", "b"), ("a",), None, 1, True, S("max_prompt_chars"), S("tokens")):
            with self.subTest("dispatch", key=repr(k)):
                self.assertEqual(self.injected(dispatch={k: 5}),
                                 ("FAIL dispatch.input: input: dispatch: a key must be a string\n", 1))
            with self.subTest("budgets field", key=repr(k)):
                self.assertEqual(self.injected(budgets={"implementer": {k: 5}}),
                                 ("FAIL dispatch.input: input: budgets.implementer: a field name must be a string\n", 1))

    def test_hostile_str_subclass_key_runs_no_method(self):        # R2-1 (review 2 F3): D3 exact type, no key method runs
        calls = []

        def spy(name):
            def m(self, *a):
                calls.append(name)
                return getattr(str, name)(self, *a)
            return m

        class H(str):
            __str__, __repr__, __format__ = spy("__str__"), spy("__repr__"), spy("__format__")
            __eq__, __ne__, __hash__, __len__ = spy("__eq__"), spy("__ne__"), spy("__hash__"), spy("__len__")
        for name, make, line in (
                ("dispatch", lambda k: {"dispatch": {k: 5}}, "dispatch: a key must be a string"),
                ("budgets field", lambda k: {"budgets": {"implementer": {k: 5}}},
                 "budgets.implementer: a field name must be a string"),
                ("budgets key", lambda k: {"budgets": {k: {"tokens": 5}}}, "budgets: a key must be a role id string"),
                ("max_children", lambda k: {"limits": {"max_children": {k: 1}}},
                 "limits.max_children: a key must be a role id string")):
            for text in ("max_prompt_chars", "tokens", "implementer"):
                with self.subTest(name, text=text):
                    extra = make(H(text))
                    del calls[:]
                    got = self.injected(**extra)
                    self.assertEqual((got, calls), (("FAIL dispatch.input: input: %s\n" % line, 1), []))

    def test_roles_key_str_subclass_runs_no_method(self):          # FU1, FU2 (F-20261122-q5rk): no key method runs
        calls = []

        def spy(name):
            def m(self, *a):
                calls.append(name)
                return getattr(str, name)(self, *a) if isinstance(self, str) else getattr(object, name)(self, *a)
            return m

        class H(str):
            __str__, __repr__, __format__ = spy("__str__"), spy("__repr__"), spy("__format__")
            __eq__, __ne__, __hash__, __len__ = spy("__eq__"), spy("__ne__"), spy("__hash__"), spy("__len__")

        class O:
            __str__, __repr__, __format__ = spy("__str__"), spy("__repr__"), spy("__format__")
            __eq__, __ne__, __hash__ = spy("__eq__"), spy("__ne__"), spy("__hash__")
        line = "FAIL dispatch.input: input: roles: a key must be a role id string\n"
        for text in ("x", "doc_writer", "X"):
            with self.subTest("H", text=text):
                roles = {H(text): {}}
                del calls[:]
                self.assertEqual((self.injected(roles=roles), calls), ((line, 1), []))
                for fn in (dispatch.project_ids, dispatch.roles_of):
                    with self.assertRaises(ValueError) as e:
                        fn({"roles": roles})
                    self.assertEqual((str(e.exception), calls), ("roles: a key must be a role id string", []))
        for name, make in (("O", O), ("1", lambda: 1), ("tuple", lambda: (1,)), ("None", lambda: None)):
            with self.subTest(name):
                roles = {make(): {}}
                del calls[:]
                self.assertEqual((self.injected(roles=roles), calls), ((line, 1), []))
                with self.assertRaises(ValueError) as e:
                    dispatch.project_ids({"roles": roles})
                self.assertEqual((str(e.exception), calls), ("roles: a key must be a role id string", []))

    def test_roles_key_long_digits_is_the_grammar_refusal(self):   # V1: no int() of the text
        for n in (4300, 4301):
            key = "1" * n
            with self.subTest(n=n):
                self.assertEqual(self.injected(roles={key: {}}),
                                 ("FAIL dispatch.input: input: roles: '%s' is not a role id [a-z][a-z0-9_]*\n" % key, 1))
                with self.assertRaises(ValueError) as e:
                    dispatch.project_ids({"roles": {key: {}}})
                self.assertEqual(str(e.exception), "roles: '%s' is not a role id [a-z][a-z0-9_]*" % key)
                want = "%s is no framework role and no project role" % key
                self.assertEqual(dispatch.project_block_errors("b", key, {}, "/nonexistent"), [want])

    def test_library_role_text_is_raw(self):                     # R2-2 (review 2 U-1): D2 raw text, one escape at render
        # unreachable through the gate (the role is validated first), so the library messages are tested directly
        for role in ("x\n", "x\x00", "x\\n"):
            with self.subTest(role=role):
                want = "%s is no framework role and no project role" % role
                with self.assertRaises(ValueError) as e:
                    dispatch.min_tier_of(role, {})
                self.assertEqual(str(e.exception), want)
                self.assertEqual(dispatch.project_block_errors("b", role, {}, "/nonexistent"), [want])

    def test_budget_empty_entry_is_no_cap(self):                   # BU8: an empty entry reaches only by injection
        base = config.load(self.root)
        for budgets in ({"implementer": {}}, {"doc_writer": {}}, {}):
            with self.subTest(repr(budgets)):
                with mock.patch.object(config, "load", return_value=dict(base, budgets=budgets)):
                    self.assertEqual(self.lines(self.base()), (ALL_PASS, 0))
                    self.assertEqual(self.lines(self.proj()), (ALL_PASS, 0))

    def test_bad_config_values_are_one_input_line(self):           # CF15
        for key, val in (("roles", 5), ("roles", {"x": {"prompt": "../p.md", "min_tier": "tier2"}}),
                         ("budgets", {"controller": {"tokens": 0}}), ("dispatch", {"max_prompt_chars": 0})):
            with self.subTest(key):
                self.set_config(**{key: val})
                out, code = self.run_gate(self.base())
                self.assertEqual(code, 1)
                self.assertEqual(len(out.splitlines()), 1)
                self.assertTrue(out.startswith("FAIL dispatch.input: .strict-delivery/config.yml: "), out)

    def test_no_roles_no_budgets_no_dispatch_output_unchanged(self):  # CF1, LN2
        self.set_config()
        self.assertEqual(self.lines(self.base()), (ALL_PASS, 0))

    def test_long_role_id_and_path(self):                          # CF5
        rid = "r" * 5000
        self.write_prompt("q.md", block(rid))
        self.set_roles({rid: {"prompt": "q.md", "min_tier": "tier2"}})
        self.assertEqual(self.lines(self.proj(rid, body=block(rid))), (ALL_PASS, 0))

    def test_exception_groups_not_swallowed(self):                 # V3
        if not hasattr(builtins, "BaseExceptionGroup"):
            self.skipTest("BaseExceptionGroup is absent on this interpreter")
        with mock.patch.object(config, "load", side_effect=builtins.ExceptionGroup("x", [ValueError()])):
            out, code = self.run_gate(self.proj())
        self.assertEqual(code, 1)
        self.assertTrue(out.startswith("FAIL dispatch.input: ExceptionGroup"), out)
        with mock.patch.object(config, "load", side_effect=builtins.BaseExceptionGroup("x", [KeyboardInterrupt()])):
            with self.assertRaises(builtins.BaseExceptionGroup):
                self.run_gate(self.proj())


# ---------------------------------------------------------------- Task R4.1: conditions 6-8 of the small re-review
# Spec section 10 ("Small re-review", "Rules N and T"), plan Task R4.1. The oracle below is written here from the spec:
# the exact P(S' <= S) by convolution, the boundary test 2S >= N(k-1), E_next = N/k at the boundary and 0 for S = 0,
# the truncated-geometric fit by float bisection elsewhere, value = E_next * sum_s (n_s / N) * cost_s with E_next and N over W and n_s a number of findings (spec section 10, DN-2 (a)).
# Nothing is read back from ``loopstats``.
RN_REASON = "rule N fired"
RT_REASON = "rule T not converging"
RE_REASON = "expected next-round cost not below one round"
CELL_ROUNDS = (1, 2, 3, 4)
CELL_SERIES = ("converging", "flat", "rising", "boundary-in", "boundary-out")
CELL_RULE_N = ("fires", "not")
CELL_COSTS = ("unset", "ev<1", "ev==1", "ev>1")
CELL_NARROWED = ("none", "one")
TENTH = Fraction(1, 10)


def p_value(w):
    """P(S' <= S): S' the sum of N = sum(w) independent uniform draws on 0..k-1, S = sum(i * w[i])."""
    k, n = len(w), sum(w)
    s = sum(i * x for i, x in enumerate(w))
    dist = {0: 1}
    for _ in range(n):
        nd = {}
        for t, c in dist.items():
            for j in range(k):
                if t + j <= s:
                    nd[t + j] = nd.get(t + j, 0) + c
        dist = nd
    return Fraction(sum(dist.values()), k ** n)


def at_boundary(w):
    k, n = len(w), sum(w)
    return n > 0 and 2 * sum(i * x for i, x in enumerate(w)) >= n * (k - 1)


def e_next(w):
    """E_next over the weighted tally: 0 when S = 0, N/k at the boundary (exact Fraction), else the truncated-geometric
    fit a(1-q)q^k with a = N/(1-q^k) and q solving m(q) = S/N (float bisection)."""
    k, n = len(w), sum(w)
    s = sum(i * x for i, x in enumerate(w))
    if s == 0:
        return Fraction(0)
    if at_boundary(w):
        return Fraction(n, k)
    lo, hi = 0.0, 1.0
    for _ in range(200):
        q = (lo + hi) / 2
        mean = sum(j * q ** j for j in range(k)) / sum(q ** j for j in range(k))
        lo, hi = (q, hi) if mean < s / n else (lo, q)
    q = (lo + hi) / 2
    return n * (1 - q) * q ** k / (1 - q ** k)


_EDGES = {}


def edge_series(k):
    """(just inside, just outside): the series of k reviews (counts 0..cap, not all 0) with the largest p <= 1/10 and a
    finite remainder, and the one with the smallest p > 1/10; ties by the series itself. p = 1/10 is unreachable."""
    if k not in _EDGES:
        cap = {3: 8, 4: 5}[k]
        ins, outs = [], []
        for s in itertools.product(range(cap + 1), repeat=k):
            if sum(s) == 0:
                continue
            w = [2 * c for c in s]
            p = p_value(w)
            if p <= TENTH and not at_boundary(w):
                ins.append((p, s))
            elif p > TENTH:
                outs.append((p, s))
        _EDGES[k] = (max(ins)[1], min(outs)[1])
    return _EDGES[k]


def shape_counts(k, shape):
    """The counted findings per review of a series shape at k reviews; None when the shape does not exist at k."""
    if shape == "flat":
        return (1,) * k
    if shape == "converging" and k >= 2:
        return {2: (4, 3), 3: (8, 4, 2), 4: (8, 4, 2, 1)}[k]
    if shape == "rising" and k >= 2:
        return tuple(range(1, k + 1))
    if shape == "boundary-in" and k >= 3:
        return edge_series(k)[0]
    if shape == "boundary-out" and k >= 3:
        return edge_series(k)[1]
    return None


def cost_for(k, counts, cls):
    """An integer MEDIUM escape cost of the value class ``cls`` ("unset" for none); None when no integer gives it.
    Before review 3 the value is not read, so the class is a label only (0, 1, 10 ** 6)."""
    if cls == "unset":
        return "unset"
    if k < 3:
        return {"ev<1": 0, "ev==1": 1, "ev>1": 10 ** 6}[cls]
    if cls == "ev<1":
        return 0
    if cls == "ev==1":
        if type(e_next([2 * c for c in counts])) is not Fraction:   # off the boundary E_next is irrational
            return None
        return next((c for c in range(1, 51) if ev_value(counts, c) == 1), None)
    return next((c for c in (1, 2, 3, 10, 100) if ev_value(counts, c) > 2), None)


def ev_value(counts, cost):
    """Spec section 10: value = E_next * sum_s (n_s / N) * escape_cost[s], E_next and N over the weighted tally W, n_s the
    number of findings of severity s. Every finding is MEDIUM (weight 2), so n_s / N = X_total / (2 * X_total) = 1/2."""
    w = [2 * c for c in counts]
    return e_next(w) * Fraction(sum(counts), sum(w)) * cost


def expected_reasons(k, counts, fires, cost):
    """The reasons of spec section 10, conditions 6-8, in the order of the plan."""
    out = []
    if fires:
        out.append(RN_REASON)
    if k >= 3:
        w = [2 * c for c in counts]
        if not (p_value(w) <= TENTH and not at_boundary(w)):
            out.append(RT_REASON)
        if cost != "unset" and ev_value(counts, cost) >= 1:
            out.append(RE_REASON)
    return out


def can_fire(counts):
    """Rule N with new dimensions (novelty 1): k >= 2, X_k > 0 and X_k >= X_(k-1)."""
    return len(counts) >= 2 and counts[-1] > 0 and counts[-1] >= counts[-2]


def cell_dims(counts, fires):
    """The dimension of finding j of review r: always new, except in the last review of a "not" cell, which reuses the
    dimension of the first finding of the earliest earlier review that has one (novelty 0)."""
    k = len(counts)
    earlier = next((r for r in range(1, k) if counts[r - 1] > 0), None)

    def dim(r, j):
        if r == k and not fires and earlier is not None:
            return "r%d-0" % earlier
        return "r%d-%d" % (r, j)
    return dim


def small_cells():
    """(kept, filtered): the full product of the dimensions, each filtered member with its reason."""
    kept, filtered = [], []
    for k, shape, rn, ec, nar in itertools.product(CELL_ROUNDS, CELL_SERIES, CELL_RULE_N, CELL_COSTS, CELL_NARROWED):
        cid = "%d/%s/%s/%s/%s" % (k, shape, rn, ec, nar)
        counts = shape_counts(k, shape)
        if counts is None:
            filtered.append((cid, "no such series at this number of reviews"))
        elif nar == "one" and k == 1:
            filtered.append((cid, "no review before the last to narrow after"))
        elif k == 1 and rn == "fires":
            filtered.append((cid, "Rule N needs k >= 2"))
        elif rn == "fires" and not can_fire(counts):
            filtered.append((cid, "Rule N cannot fire on this series"))
        elif rn == "not" and can_fire(counts) and all(c == 0 for c in counts[:-1]):
            filtered.append((cid, "no earlier counted dimension to reuse, so novelty is 1"))
        else:
            cost = cost_for(k, counts, ec)
            if cost is None:
                filtered.append((cid, "no integer cost gives this value class"))
                continue
            fires = rn == "fires"
            kept.append({"id": cid, "k": k, "counts": counts, "fires": fires, "cost": cost, "narrowed": nar == "one",
                         "dim": cell_dims(counts, fires), "reasons": expected_reasons(k, counts, fires, cost)})
    return kept, filtered


def extra_cells():
    """Hand-computed value cells with a positive cost (all findings MEDIUM, weight 2, so the severity share n_s/N of the
    value is X_total/(2 X_total) = 1/2; boundary series, so E_next = N/k exactly):
    (0,0,1) k=3: W=(0,0,2), N=2, S=4, 2S=8 >= N(k-1)=4, E_next=2/3, ev = 2/3 * 1/2 * cost = cost/3: cost 1 gives 1/3 (below
    one), cost 3 gives 1 (not below one), cost 4 gives 4/3;
    (0,0,1,1) k=4: W=(0,0,2,2), N=4, S=10, 2S=20 >= 12, E_next=4/4=1, ev = cost/2: cost 1 gives 1/2 (below one), cost 2 gives 1;
    (1,0,0) k=3: W=(2,0,0), S=0, E_next=0: cost 5 gives ev=0, and p=(1/3)^2=1/9 > 1/10."""
    spec = (("ev 1/3", (0, 0, 1), True, 1, Fraction(1, 3), [RN_REASON, RT_REASON]),
            ("ev 1 (k=3)", (0, 0, 1), True, 3, Fraction(1), [RN_REASON, RT_REASON, RE_REASON]),
            ("ev 4/3", (0, 0, 1), True, 4, Fraction(4, 3), [RN_REASON, RT_REASON, RE_REASON]),
            ("ev 1/2", (0, 0, 1, 1), False, 1, Fraction(1, 2), [RT_REASON]),
            ("ev 1 (k=4)", (0, 0, 1, 1), False, 2, Fraction(1), [RT_REASON, RE_REASON]),
            ("ev 0 at cost 5", (1, 0, 0), False, 5, Fraction(0), [RT_REASON]))
    out = []
    for name, counts, fires, cost, ev, reasons in spec:
        assert ev_value(counts, cost) == ev, name
        out.append({"id": "extra/" + name, "k": len(counts), "counts": counts, "fires": fires, "cost": cost,
                    "narrowed": False, "dim": cell_dims(counts, fires), "reasons": reasons})
    return out


# Counted by hand from the dimensions (ev == 1 exactly needs a boundary series with an integer cost: only the flat series
# (1,1,1) and (1,1,1,1) have one, cost 1, since ev = N/k * 1/2 * cost = X_total/k * cost; the other four series have 3
# cost classes; before review 3 the class is a label):
#   round 1: flat; Rule N cannot fire; 4 costs; no narrowing                                      = 4
#   round 2: converging (4,3) cannot fire: 1 x 4 x 2 = 8; flat and rising fire or not: 2 x 2 x 4 x 2 = 32          = 40
#   round 3: converging 3 costs x 2 narrowed = 6; flat 2 x 4 x 2 = 16; rising 12; boundary-in (8,0,5) 12; boundary-out
#            (5,7,2) cannot fire 6                                                                                = 52
#   round 4: converging 6; flat 16; rising 12; boundary-in (5,5,5,2) 6; boundary-out (0,5,0,0) 6                  = 46
KEPT = 4 + 40 + 52 + 46
FILTERED = 4 * 5 * 2 * 4 * 2 - KEPT


class SmallSignalsTest(GateCase):
    """``dispatch.small`` and ``dispatch.tier`` read conditions 6-8 through ``gate_dispatch.check`` (plan Task R4.1)."""
    COST = {"CRITICAL": 0, "HIGH": 0, "MEDIUM": 0, "LOW": 0}

    def setUp(self):
        super().setUp()
        self.a = git(self.root, "rev-parse", "HEAD")
        with open(os.path.join(self.root, "x.txt"), "w") as f:
            f.write("x\n" * 10)                                       # a qualifying one-file fix of 10 lines
        self.b = commit_all(self.root, "fix")
        self.write_config()

    def write_config(self, cost=None, tier="tier1"):
        extra = {} if cost is None else {"escape_cost": dict(self.COST, MEDIUM=cost)}
        write_record(self.root, ".strict-delivery/config.yml",
                     dict(minimal_config(), reviews={"small": {"tier": tier}}, **extra))

    def brief(self, rnd, task="t", narrowed="none", plan="p"):
        return ("small-re-review: plan=%s task=%s round=%s fix=%s..%s narrowed=%s questions=none prev-fix-defects=0"
                % (plan, task, rnd, self.a[:12], self.b[:12], narrowed))

    def run_small(self, line, ids, role="task_reviewer", model="haiku"):
        d = self.base(role, model=model, prompt=prompt(role, model=model, brief="intro\n" + line + "\nend",
                                                       findings=ids))
        return self.lines(d)

    def small_line_of(self, out):
        got = [ln for ln in out if ln.split(":")[0] == "FAIL dispatch.small" or ln.split(":")[0] == "PASS dispatch.small"]
        self.assertEqual(len(got), 1, out)
        return got[0]

    def series_run(self, counts, rnd, cost=None, task="t", fires=True):
        ids = write_series(self.root, counts, dim=cell_dims(counts, fires), task=task)
        self.write_config(cost)
        return self.run_small(self.brief(rnd, task=task), ids[0])

    def test_small_passes_on_converging_series(self):              # plan Step 1 (1): (8,4,2,1), round 4, no escape_cost
        out, code = self.series_run((8, 4, 2, 1), 4)
        self.assertIn("PASS dispatch.small", out)
        self.assertIn("PASS dispatch.tier", out)
        self.assertEqual(code, 0, out)

    def test_small_refused_when_rule_n_fires(self):                # (2): (2,3), review 2 all new dimensions, round 2
        out, code = self.series_run((2, 3), 2)
        self.assertIn("FAIL dispatch.small: rule N fired", out)
        self.assertEqual(code, 1)

    def test_small_refused_when_not_converging_from_round_3(self):  # (3): (4,5,3), round 3, Rule N not firing
        out, code = self.series_run((4, 5, 3), 3)
        self.assertIn("FAIL dispatch.small: rule T not converging", out)
        self.assertNotIn("rule N fired", self.small_line_of(out))
        self.assertEqual(code, 1)

    def test_small_round_2_ignores_rule_t(self):                   # (4): (4,3), round 2: converging is None
        out, code = self.series_run((4, 3), 2)
        self.assertNotIn("rule T", "\n".join(out))
        self.assertIn("PASS dispatch.small", out)
        self.assertEqual(code, 0)

    def test_small_refused_when_ev_not_below_one(self):            # (5): (8,4,2), round 3, escape_cost MEDIUM 9
        out, code = self.series_run((8, 4, 2), 3, cost=9)
        self.assertIn("FAIL dispatch.small: expected next-round cost not below one round", out)
        self.assertEqual(code, 1)

    def test_small_ev_ignored_when_escape_cost_unset(self):        # (6): the same series, no escape_cost
        out, code = self.series_run((8, 4, 2), 3)
        self.assertNotIn("expected next-round cost", "\n".join(out))
        self.assertIn("PASS dispatch.small", out)

    def test_small_unclassified_finding_refused(self):             # (7), rows 4-6: a counted finding missing a field
        for n, field in enumerate(("review_round", "caused_by_change", "dimension")):
            with self.subTest(field):
                task = "m%d" % n
                ids = write_series(self.root, (2, 3), task=task, start=40 * n)
                bad = fin_id(40 * n + 30)
                write_record(self.root, "%s/%s.yml" % (FINDINGS_DIR, bad),
                             fin_row(bad, 2, "MEDIUM", "x", True, task=task, **{field: DROP}))
                out, code = self.run_small(self.brief(2, task=task), ids[0])
                line = self.small_line_of(out)
                self.assertTrue(line.startswith("FAIL dispatch.small: signals: finding %s: %s is missing; loopstats "
                                                "needs it on " % (bad, field)), line)
                self.assertEqual(code, 1)

    def test_missing_field_not_counted(self):                      # row 7, D-R41-3
        ids = write_series(self.root, (3, 2), task="n1", start=0)
        quiet = fin_id(20)                                         # caused_by_change false, no dimension: not counted
        write_record(self.root, "%s/%s.yml" % (FINDINGS_DIR, quiet),
                     fin_row(quiet, 2, "MEDIUM", "x", False, task="n1", dimension=DROP))
        info = fin_id(21)                                          # INFO is no counted severity, no dimension
        write_record(self.root, "%s/%s.yml" % (FINDINGS_DIR, info),
                     fin_row(info, 2, "INFO", "x", True, task="n1", dimension=DROP))
        out, code = self.run_small(self.brief(2, task="n1"), ids[0])
        self.assertIn("PASS dispatch.small", out)
        self.assertEqual(code, 0)
        for n, field in enumerate(("review_round", "caused_by_change")):
            with self.subTest(field):
                bad = fin_id(22 + n)
                write_record(self.root, "%s/%s.yml" % (FINDINGS_DIR, bad),
                             fin_row(bad, 2, "MEDIUM", "x", False, task="n1", **{field: DROP}))
                out, code = self.run_small(self.brief(2, task="n1"), ids[0])
                self.assertIn("FAIL dispatch.small: signals: finding %s: %s is missing; loopstats needs it on every "
                              "finding of the task" % (bad, field), out)
                self.assertEqual(code, 1)
                write_record(self.root, "%s/%s.yml" % (FINDINGS_DIR, bad), fin_row(bad, 2, "MEDIUM", "x", False,
                                                                                     task="n1"))

    def test_other_task_finding(self):                             # row 8
        ids = write_series(self.root, (3, 2), task="o1")
        other = fin_id(20)
        for n, over in enumerate(({"task": "o2"}, {"plan": "q"})):
            with self.subTest(over):
                write_record(self.root, "%s/%s.yml" % (FINDINGS_DIR, other),
                             fin_row(other, 2, "MEDIUM", "x", True, review_round=DROP, caused_by_change=DROP,
                                     dimension=DROP, **over))
                out, code = self.run_small(self.brief(2, task="o1"), ids[0])
                self.assertIn("PASS dispatch.small", out)
                self.assertEqual(code, 0)
        write_record(self.root, "%s/%s.yml" % (FINDINGS_DIR, other),
                     fin_row(other, 2, "MEDIUM", "x", True, task="o2", status="bogus"))
        out, code = self.run_small(self.brief(2, task="o1"), ids[0])
        self.assertTrue(self.small_line_of(out).startswith("FAIL dispatch.small: signals: finding %s: " % other), out)
        self.assertEqual(code, 1)

    def test_store_unreadable_one_reason(self):                    # row 9, D-R41-4
        ids = write_series(self.root, (3, 2), task="s1")
        with open(os.path.join(self.root, FINDINGS_DIR, "junk.txt"), "w") as fh:
            fh.write("x\n")
        out, code = self.run_small(self.brief(2, task="s1"), ids[0])
        line = self.small_line_of(out)
        self.assertTrue(line.startswith("FAIL dispatch.small: findings: "), line)
        self.assertEqual(line.count("findings: "), 1, line)
        self.assertNotIn("signals:", line)
        self.assertEqual(code, 1)

    def test_signals_error_without_finding(self):                  # row 10, D-R41-2
        ids = write_series(self.root, (3, 2), task="g1")
        out, _ = self.run_small(self.brief(2, task="g1", narrowed="2"), ids[0])
        self.assertEqual(self.small_line_of(out), "FAIL dispatch.small: signals: narrowing 2 is outside 1..1 (the "
                                                  "contract is narrowed after a review, not the last)")
        out, _ = self.run_small(self.brief(1, task="g1", narrowed="1"), ids[0])
        self.assertEqual(self.small_line_of(out), "FAIL dispatch.small: signals: narrowing 1 is outside 1..0 (the "
                                                  "contract is narrowed after a review, not the last)")

    def test_signals_only_for_rounds_1_to_4(self):                 # row 3, D-R41-1
        ids = write_series(self.root, (3, 2), task="r1")
        bad = fin_id(20)                                           # would make the signals raise, were they computed
        write_record(self.root, "%s/%s.yml" % (FINDINGS_DIR, bad),
                     fin_row(bad, 1, "MEDIUM", "x", True, task="r1", review_round=DROP))
        out, _ = self.run_small(self.brief(2, task="r1"), ids[0])
        self.assertIn("signals: finding %s: review_round is missing" % bad, self.small_line_of(out))
        for lim in INT_LIMITS:
            for rnd in ("5", "99", "100", "7" * 600):
                with self.subTest(limit=lim, round=rnd[:6]), int_limit(lim):
                    out, code = self.run_small(self.brief(rnd, task="r1"), ids[0])
                    self.assertEqual(self.small_line_of(out), "FAIL dispatch.small: round %s: only rounds 1-4 may be "
                                     "small; round 5 always runs at the minimum tier" % rnd)
                    self.assertEqual(code, 1)

    def test_small_tier_follows_reasons(self):                     # row 11
        out, code = self.series_run((2, 3), 2)                     # Rule N fires
        self.assertTrue(any(ln.startswith("FAIL dispatch.tier: tier1 is below the minimum tier2") for ln in out), out)
        self.assertIn("FAIL dispatch.small: rule N fired", out)
        self.assertEqual(code, 1)
        out, code = self.series_run((3, 2), 2, task="u")           # no reason
        self.assertIn("PASS dispatch.tier", out)
        self.assertIn("PASS dispatch.small", out)
        self.assertEqual(code, 0)

    def test_no_small_line_no_signals(self):                       # row 12
        from gates.lib import loopstats, store as store_lib
        real = store_lib.Store.load

        def guard(self_):
            if self_.directory.endswith("findings"):
                raise AssertionError("the finding store was read")
            return real(self_)
        write_series(self.root, (3, 2), task="z1")
        with mock.patch.object(store_lib.Store, "load", guard), \
                mock.patch.object(loopstats, "small_signals", side_effect=AssertionError("signals computed")):
            out, _ = self.run_small("no small line here", fin_id(0), model="sonnet")
            self.assertFalse(any("dispatch.small" in ln for ln in out), out)
            out, _ = self.run_small(self.brief(2, task="z1"), fin_id(0), role="implementer", model="sonnet")
            self.assertFalse(any("dispatch.small" in ln for ln in out), out)

    def test_record_digit_text(self):                              # row 15: yaml integer cap, same on both interpreters
        for lim in INT_LIMITS:
            for n in (4300, 4301):
                with self.subTest(limit=lim, n=n), int_limit(lim):
                    fid = fin_id(0)
                    ids = write_series(self.root, (3, 2), task="d1")
                    path = os.path.join(self.root, FINDINGS_DIR, ids[1] + ".yml")
                    with open(path, encoding="utf-8") as fh:
                        text = fh.read()
                    self.assertIn("review_round: 1\n", text)
                    with open(path, "w", encoding="utf-8") as fh:
                        fh.write(text.replace("review_round: 1\n", "review_round: %s\n" % ("7" * n)))
                    out, code = self.run_small(self.brief(2, task="d1"), ids[0])
                    line = self.small_line_of(out)
                    self.assertTrue(line.startswith("FAIL dispatch.small: findings: "), line[:80])
                    self.assertNotIn("signals:", line)
                    self.assertEqual(code, 1)
                    del fid

    def test_escape_cost_digit_text(self):                         # row 16
        from gates.lib import loopstats
        for lim in INT_LIMITS:
            for n in (4300, 4301):
                with self.subTest(limit=lim, n=n), int_limit(lim):
                    text = yamlsub.emit(dict(minimal_config(), reviews={"small": {"tier": "tier1"}},
                                             escape_cost=dict(self.COST, MEDIUM=1)))
                    self.assertIn("MEDIUM: 1\n", text)
                    with open(os.path.join(self.root, ".strict-delivery", "config.yml"), "w", encoding="utf-8") as fh:
                        fh.write(text.replace("MEDIUM: 1\n", "MEDIUM: %s\n" % ("7" * n)))
                    ids = write_series(self.root, (3, 2), task="k1")
                    out, code = self.run_small(self.brief(2, task="k1"), ids[0])
                    self.assertEqual(code, 1)
                    self.assertEqual(len(out), 1, out)
                    self.assertTrue(out[0].startswith("FAIL dispatch.input: "), out)
        for lim in INT_LIMITS:                 # small_signals itself, called directly: compared as numbers, never as text
            with int_limit(lim):
                for cost, ok in ((10 ** 599, True), (10 ** 600, False)):
                    cfg = {"escape_cost": dict(self.COST, MEDIUM=cost)}
                    if ok:
                        self.assertEqual(loopstats.small_signals([], "p", "t", 3, [], cfg)["ev_below_one"], None)
                    else:
                        with self.assertRaises(GateError) as e:
                            loopstats.small_signals([], "p", "t", 3, [], cfg)
                        self.assertIn("at most 600 digits", str(e.exception))

    def test_unicode_dimension_and_ids(self):                      # row 17: U+1FAE8/U+1FAE9 are unassigned before Unicode 15
        a, b = "\U0001fae8", "\U0001fae9"
        for n, (d1, d2, fires) in enumerate(((a, b, True), (a, a, False), (b, a, True))):
            with self.subTest(d1=ascii(d1), d2=ascii(d2)):
                task = "w%d" % n
                ids = write_series(self.root, (2, 2), dim=lambda r, j: d1 if r == 1 else d2, task=task,
                                   start=10 * n)
                out, _ = self.run_small(self.brief(2, task=task), ids[0])
                self.assertEqual(self.small_line_of(out).startswith("FAIL dispatch.small: rule N fired"), fires, out)
        bad = "F-20261031-zz\U0001fae8x"
        write_record(self.root, "%s/%s.yml" % (FINDINGS_DIR, bad), fin_row(bad, 1, "MEDIUM", "x", True, task="w0"))
        out, code = self.run_small(self.brief(2, task="w0"), fin_id(0))
        line = self.small_line_of(out)
        self.assertIn("signals: finding F-20261031-zz", line)
        self.assertIn("U0001fae8", line)
        self.assertNotIn("\U0001fae8", line)
        for plan in ("İ", "pİ"):
            out, _ = self.run_small(self.brief(2, plan=plan), fin_id(0))
            self.assertEqual(self.small_line_of(out), "FAIL dispatch.small: small-re-review: key plan is malformed")

    def test_base_exception_group_propagates(self):                # row 18
        if not hasattr(builtins, "BaseExceptionGroup"):
            self.skipTest("BaseExceptionGroup is absent on this interpreter (3.9)")
        from gates.lib import loopstats, store as store_lib
        group = builtins.BaseExceptionGroup("x", [KeyboardInterrupt()])
        ids = write_series(self.root, (3, 2), task="x1")
        real = store_lib.Store.load

        def load(self_):
            if self_.directory.endswith("findings"):
                raise group
            return real(self_)
        with mock.patch.object(store_lib.Store, "load", load):
            with self.assertRaises(builtins.BaseExceptionGroup):
                self.run_small(self.brief(2, task="x1"), ids[0])
        with mock.patch.object(loopstats, "small_signals", side_effect=group):
            with self.assertRaises(builtins.BaseExceptionGroup):
                self.run_small(self.brief(2, task="x1"), ids[0])

    def test_small_cells(self):                                    # row 1: the generated product, one subTest per cell
        kept, filtered = small_cells()
        # 4 rounds x 5 series x 2 Rule N x 4 escape_cost x 2 narrowed = 320 members; KEPT kept + FILTERED filtered
        self.assertEqual((KEPT, FILTERED, KEPT + FILTERED), (142, 178, 320))
        self.assertEqual((len(kept), len(filtered)), (KEPT, FILTERED))
        self.assertEqual(len(set(c["id"] for c in kept) | set(i for i, _ in filtered)), 320)
        for n, cell in enumerate(kept + extra_cells()):
            with self.subTest(cell["id"]):
                task = "c%d" % n
                ids = write_series(self.root, cell["counts"], dim=cell["dim"], task=task)
                self.write_config(None if cell["cost"] == "unset" else cell["cost"])
                out, code = self.run_small(self.brief(cell["k"], task=task, narrowed="1" if cell["narrowed"] else "none"),
                                           ids[0])
                if cell["reasons"]:
                    self.assertIn("FAIL dispatch.small: " + "; ".join(cell["reasons"]), out)
                    self.assertEqual(code, 1)
                else:
                    self.assertIn("PASS dispatch.small", out)
                    self.assertIn("PASS dispatch.tier", out)
                    self.assertEqual(code, 0, out)


if __name__ == "__main__":
    unittest.main()
