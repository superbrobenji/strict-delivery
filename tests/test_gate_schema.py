"""Tests of gates/gate_schema.py through run_gate on real fixture repositories; rows K, P, C, N, A, F, M, E."""
import builtins
import contextlib
import importlib.abc
import importlib.machinery
import importlib.util
import inspect
import io
import itertools
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import types
import unittest
from typing import List
from unittest import mock

from gates import __main__ as gates_main
from gates import gate_schema, producers
from gates.lib import config, schema, yamlsub
from gates.lib.result import GateError, run_gate
from tests.helpers import GitIsolatedTestCase, commit_all, git, make_repo, minimal_config, write_record

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CFGFILE = ".strict-delivery/config.yml"
INDEX = "docs/strict-delivery/INDEX.md"
DEC = ".strict-delivery/state/decisions"
CTX = ".strict-delivery/context.yml"
ID1 = "DEC-20261031-k3f9"
ID2 = "DEC-20261031-m4n5"
CURRENT = minimal_config()["schema"]  # the config tag the gate expects (test_minimal_config_is_current pins it)

SCHEMA_TEXT = {
    "decision": '''kind: decision
version: 1
format: yaml
files:
  - dir: decisions
    glob: "*.yml"
    exclude:
      - index.yml
fields:
  schema:
    type: str
  id:
    type: id
    id_kind: decision
  status:
    type: enum
    values:
      - open
      - answered
''',
    "claim": '''kind: claim
version: 1
format: yaml
files:
  - dir: claims
    glob: "*.yml"
fields:
  schema:
    type: str
''',
    "context": '''kind: context
version: 1
format: yaml
files:
  - path: context
fields:
  schema:
    type: str
  x:
    type: str
''',
}
SCHEMA_TEXT["handoff"] = '''kind: handoff
version: 1
format: front-matter
files:
  - dir: plan_state
    glob: "*/handoff.md"
fields:
  schema:
    type: str
  plan:
    type: str
  ref:
    type: id
    id_kind: decision
    required: false
'''  # a front-matter kind; the real handoff.yml is Task P1.2's, this one is the test's own
_MD_VERSION = 1
for _k in ("in-force", "overview", "decision-index", "finding-index"):
    SCHEMA_TEXT[_k] = '''kind: %s
version: %d
format: markdown
files:
  - path: index
first_line: "<!-- schema: %s/%d -->"
''' % (_k, _MD_VERSION, _k, _MD_VERSION)


def _tag(kind):
    """The tag of the schema this file builds for ``kind``: its kind and the version line of SCHEMA_TEXT[kind]."""
    return "%s/%s" % (kind, re.search(r"^version: (\d+)$", SCHEMA_TEXT[kind], re.M).group(1))


TAG = "<!-- schema: %s -->" % _tag("in-force")
DTAG = _tag("decision")
CTXTAG = _tag("context")
HTAG = _tag("handoff")
PS = ".strict-delivery/state/plans"  # config.DEFAULTS paths.plan_state, written out by hand
HOK = "---\nschema: %s\nplan: p\n---\nbody\n" % HTAG


class GateCase(GitIsolatedTestCase):
    def setUp(self):
        super().setUp()
        self.root = make_repo(self.work)
        self.sdir = os.path.join(self.tmp, "schemas")
        os.mkdir(self.sdir)
        shutil.copy(os.path.join(schema.SCHEMAS_DIR, "config.yml"), self.sdir)

    def kinds(self, *names, extra=None):
        for n in names:
            with open(os.path.join(self.sdir, n + ".yml"), "w") as fh:
                fh.write((extra or {}).get(n, SCHEMA_TEXT[n]))

    def run_g(self, args=None, producers=(), schemas_dir=True):
        argv = ["--root", self.root] if args is None else args
        out, err = io.StringIO(), io.StringIO()
        patches = [mock.patch("gates.producers.PRODUCER_MODULES", tuple("tests.fixtures." + p for p in producers))]
        if schemas_dir:
            patches.append(mock.patch.object(schema, "SCHEMAS_DIR", self.sdir))
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            for p in patches:
                p.start()
            try:
                code = run_gate("schema", gate_schema.check, argv)
            finally:
                for p in patches:
                    p.stop()
        return out.getvalue(), code

    def lines(self, *a, **kw):
        out, code = self.run_g(*a, **kw)
        return out.splitlines(), code

    def put(self, rel, text, root=None):
        path = os.path.join(root or self.root, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as fh:
            fh.write(text if isinstance(text, bytes) else text.encode("utf-8"))
        return path

    def cfg_text(self, text):
        self.put(CFGFILE, text)

    def load_text(self):
        try:
            config.load(self.root)
        except GateError as e:
            return str(e)
        raise AssertionError("config.load accepted the tree")


class Config2Schema(GateCase):
    """Rows S1-S7 of Task 2c.2: the production schema file through ``check schema``; expected texts by hand."""

    def out(self, extra):
        write_record(self.root, CFGFILE, dict(minimal_config(), **extra))
        return self.lines(schemas_dir=False)

    def fail_line(self, dotted, problem):
        return "FAIL schema.config..strict-delivery/config.yml: %s: %s" % (dotted, problem)

    def test_config_schema_is_version_2(self):  # S1
        self.assertEqual(schema.load_schema(os.path.join(schema.SCHEMAS_DIR, "config.yml")).version, 2)

    def test_schema_file_new_keys_optional(self):  # S2
        spec = schema.load_schema(os.path.join(schema.SCHEMAS_DIR, "config.yml")).fields
        for key in ("limits", "merge", "escape_cost", "reviews", "context"):
            with self.subTest(key=key):
                self.assertIn(key, spec)
                self.assertEqual(spec[key]["required"], False)
        self.assertEqual(self.out({}), (["PASS schema.kinds", "PASS schema.config"], 0))

    def test_schema_file_accepts_reviews_and_context(self):  # S3
        self.assertNotIn("FAIL", "\n".join(self.out({"reviews": {"small": {"max_lines": 10}},
                                                      "context": {"max_lines": 50}})[0]))
        self.assertEqual(self.out({"reviews": {"small": {"max_lines": 10}}, "context": {"max_lines": 50}})[1], 0)
        lines, _ = self.out({"reviews": {"extra": 1}})
        self.assertIn(self.fail_line("reviews.extra", "unknown key"), lines)

    def test_schema_file_accepts_limits_merge_escape_cost(self):  # S3
        for extra in ({"limits": {"max_children": {"stream_controller": 4}, "max_depth": 3, "max_concurrent": 20}},
                      {"merge": {"mode": "controller"}},
                      {"escape_cost": {"CRITICAL": 8, "HIGH": 4, "MEDIUM": 2, "LOW": 1}},
                      {"reviews": {"small": {"exclude": ["docs/**"], "tier": "tier3", "max_files": 1}}}):
            with self.subTest(extra=extra):
                self.assertEqual(self.out(extra), (["PASS schema.kinds", "PASS schema.config"], 0))

    def test_schema_file_refuses_unknown_nested_keys(self):  # S4
        full = {"CRITICAL": 8, "HIGH": 4, "MEDIUM": 2, "LOW": 1}
        for extra, dotted in (({"reviews": {"extra": 1}}, "reviews.extra"),
                              ({"reviews": {"small": {"extra": 1}}}, "reviews.small.extra"),
                              ({"context": {"extra": 1}}, "context.extra"), ({"merge": {"extra": 1}}, "merge.extra"),
                              ({"limits": {"extra": 1}}, "limits.extra"),
                              ({"escape_cost": dict(full, INFO=1)}, "escape_cost.INFO")):
            with self.subTest(dotted=dotted):
                lines, code = self.out(extra)
                self.assertEqual((lines[1:], code), ([self.fail_line(dotted, "unknown key")], 1))

    def test_schema_file_escape_cost_all_four(self):  # S5
        full = {"CRITICAL": 8, "HIGH": 4, "MEDIUM": 2, "LOW": 1}
        for left_out in full:
            with self.subTest(left_out=left_out):
                lines, code = self.out({"escape_cost": {k: v for k, v in full.items() if k != left_out}})
                self.assertEqual((lines[1:], code),
                                 ([self.fail_line("escape_cost." + left_out, "required key is missing")], 1))

    def test_schema_file_int_minimums(self):  # S6: every int field, at its minimum minus one
        cases = [({"reviews": {"small": {"max_lines": 0}}}, "reviews.small.max_lines", 1),
                 ({"reviews": {"small": {"max_files": 0}}}, "reviews.small.max_files", 1),
                 ({"context": {"max_lines": 0}}, "context.max_lines", 1),
                 ({"context": {"max_bytes": 0}}, "context.max_bytes", 1),
                 ({"limits": {"max_depth": 0}}, "limits.max_depth", 1),
                 ({"limits": {"max_concurrent": 0}}, "limits.max_concurrent", 1)]
        for sev in ("CRITICAL", "HIGH", "MEDIUM", "LOW"):
            cases.append(({"escape_cost": dict({"CRITICAL": 8, "HIGH": 4, "MEDIUM": 2, "LOW": 1}, **{sev: -1})},
                          "escape_cost." + sev, 0))
        for extra, dotted, low in cases:
            with self.subTest(dotted=dotted):
                lines, code = self.out(extra)
                self.assertEqual((lines[1:], code), ([self.fail_line(dotted, "must be at least %d" % low)], 1))
        for extra, dotted in ((cases[0][0], "reviews.small.max_lines"), (cases[4][0], "limits.max_depth")):
            with self.subTest(at_min=dotted):  # the minimum itself passes
                ok = {"reviews": {"small": {"max_lines": 1}}} if "reviews" in extra else {"limits": {"max_depth": 1}}
                self.assertEqual(self.out(ok)[1], 0)

    def test_schema_file_enums(self):  # S7
        for extra, dotted, vals in (({"merge": {"mode": "auto"}}, "merge.mode", "host, controller"),
                                    ({"reviews": {"small": {"tier": "tier5"}}}, "reviews.small.tier",
                                     "tier1, tier2, tier3, tier4")):
            with self.subTest(dotted=dotted):
                lines, code = self.out(extra)
                self.assertEqual((lines[1:], code), ([self.fail_line(dotted, "must be one of " + vals)], 1))
        for mode in ("host", "controller"):
            with self.subTest(mode=mode):
                self.assertEqual(self.out({"merge": {"mode": mode}})[1], 0)
        for tier in ("tier1", "tier2", "tier3", "tier4"):
            with self.subTest(tier=tier):
                self.assertEqual(self.out({"reviews": {"small": {"tier": tier}}})[1], 0)

    def test_schema_file_each_nested_key_alone(self):  # S2 for the nested keys: every one is optional
        for extra in ({"limits": {"max_children": {"a": 1}}}, {"limits": {"max_depth": 2}},
                      {"limits": {"max_concurrent": 2}}, {"merge": {"mode": "host"}},
                      {"reviews": {"small": {"max_lines": 2}}}, {"reviews": {"small": {"max_files": 2}}},
                      {"reviews": {"small": {"exclude": ["a"]}}}, {"reviews": {"small": {"tier": "tier1"}}},
                      {"context": {"max_lines": 2}}, {"context": {"max_bytes": 2}}):
            with self.subTest(extra=extra):
                self.assertEqual(self.out(extra), (["PASS schema.kinds", "PASS schema.config"], 0))

    def test_schema_file_list_and_map_types(self):  # shapes the schema file alone refuses
        for extra, dotted in (({"reviews": {"small": {"exclude": "x"}}}, "reviews.small.exclude"),
                              ({"limits": {"max_children": 3}}, "limits.max_children"),
                              ({"reviews": {"small": {"exclude": [3]}}}, "reviews.small.exclude.0")):
            with self.subTest(dotted=dotted):
                lines, code = self.out(extra)
                self.assertEqual(code, 1)
                self.assertTrue(lines[1].startswith("FAIL schema.config..strict-delivery/config.yml: " + dotted + ": "),
                                lines)

    def test_schema_file_exclude_items_are_globs(self):  # F-2c2-R1-1: the item type of reviews.small.exclude
        """Exact lines, written by hand from schema.py's ``glob`` type: a non-str or empty item gives ``must be a
        non-empty glob``, null gives ``must not be null``, a bracket expression outside the grammar gives
        ``must be a supported glob: the bracket expression [..] holds <problem>``. ``[!]`` has no closing ``]``
        once the leading ``!`` and ``]`` are read, so fnmatch takes it as literal text and it is accepted."""
        allowed = (r"which is not allowed: inside [ ] use an optional leading ! then characters or ranges x-y "
                   r"(x <= y) of printable ASCII other than ! - [ \\ ] ^ & ~ |")  # Result.render escapes `\` once
        pre = "FAIL schema.config..strict-delivery/config.yml: reviews.small.exclude.%d: "
        cases = [("[z-a]", "must be a supported glob: the bracket expression [z-a] holds the reversed range z-a"),
                 ("[a-]", "must be a supported glob: the bracket expression [a-] holds U+002D, " + allowed),
                 ("[^a]", "must be a supported glob: the bracket expression [^a] holds U+005E, " + allowed),
                 ("[é]", "must be a supported glob: the bracket expression [é] holds U+00E9, " + allowed),
                 (3, "must be a non-empty glob"), ("", "must be a non-empty glob"), (None, "must not be null")]
        for item, why in cases:
            for pos in (0, 1):
                with self.subTest(item=item, pos=pos):
                    items = ["ok/**"] * pos + [item]
                    lines, code = self.out({"reviews": {"small": {"exclude": items}}})
                    self.assertEqual((lines[1:], code), ([(pre % pos) + why], 1))
        for item in ("[!]", "[a]", "[!a]", "a/*.py", "CLAUDE.md"):
            with self.subTest(accepted=item):
                self.assertEqual(self.out({"reviews": {"small": {"exclude": [item]}}}),
                                 (["PASS schema.kinds", "PASS schema.config"], 0))


class Config(GateCase):
    def test_C15_valid_config_passes(self):
        self.assertEqual(self.lines(schemas_dir=False), (["PASS schema.kinds", "PASS schema.config"], 0))
        self.assertEqual(self.lines(), (["PASS schema.kinds", "PASS schema.config"], 0))

    def test_C1_missing_config_is_input_fail_naming_init(self):
        bare = os.path.join(self.tmp, "bare")
        os.mkdir(bare)
        git(bare, "init", "-q", "-b", "main")
        out, code = self.run_g(["--root", bare])
        want = "FAIL schema.input: .strict-delivery/config.yml: missing; run /strict-delivery:init\n"
        self.assertEqual((out, code), (want, 1))
        with self.assertRaises(GateError) as cm:
            config.load(bare)
        self.assertEqual(str(cm.exception), want[len("FAIL schema.input: "):-1])

    def test_C1_unreadable_config_kinds_use_config_loads_text(self):
        for make in ("dir", "fifo", "chmod"):
            os.makedirs(os.path.join(self.root, ".strict-delivery"), exist_ok=True)
            path = os.path.join(self.root, CFGFILE)
            if os.path.lexists(path):
                os.replace(path, os.path.join(self.tmp, "moved-%s" % make))
            if make == "dir":
                os.mkdir(path)
            elif make == "fifo":
                os.mkfifo(path)
            else:
                self.put(CFGFILE, "x: 1\n")
                os.chmod(path, 0)
                self.addCleanup(os.chmod, path, stat.S_IRUSR | stat.S_IWUSR)
            want = self.load_text()
            self.assertEqual(self.run_g()[0], "FAIL schema.input: %s\n" % want, make)
            self.assertTrue(want.startswith(".strict-delivery/config.yml: cannot read file"), want)
            if make != "chmod":
                os.rmdir(path) if make == "dir" else os.replace(path, os.path.join(self.tmp, "gone"))

    def test_F5_symlinked_config_is_read(self):
        self.put("real-config.yml", "schema: %s\nframework_version: \"0.0.0\"\nprofile: strict\n" % CURRENT)
        os.replace(os.path.join(self.root, CFGFILE), os.path.join(self.tmp, "old"))
        os.symlink("../real-config.yml", os.path.join(self.root, CFGFILE))
        self.assertEqual(self.lines(), (["PASS schema.kinds", "PASS schema.config"], 0))

    def test_C2_yaml_error_and_not_utf8_are_input_fail(self):
        for body in (b"a: [b", b"schema: \xff\n"):
            self.cfg_text(body)
            out, code = self.run_g()
            self.assertEqual((out, code), ("FAIL schema.input: %s\n" % self.load_text(), 1), body)
            self.assertTrue(out.startswith("FAIL schema.input:"))
        self.cfg_text(b"a: [b")
        self.assertIn("(line 1)", self.run_g()[0])

    def test_C3_top_level_not_a_mapping(self):
        for body in ("", "[]\n", "x\n"):
            self.cfg_text(body)
            want = ["FAIL schema.config..strict-delivery/config.yml: top level: must be a mapping"]
            self.assertEqual(self.lines()[0][1:], want, repr(body))

    def test_C4_required_keys(self):
        for key in ("schema", "framework_version", "profile"):
            cfg = minimal_config()
            del cfg[key]
            write_record(self.root, CFGFILE, cfg)
            got = self.lines()[0]
            self.assertIn("FAIL schema.config..strict-delivery/config.yml: %s: required key is missing" % key
                          if key != "schema" else
                          "FAIL schema.config..strict-delivery/config.yml: schema: expected %s, got (missing)"
                          % CURRENT, got)

    def test_C5_schema_tag(self):  # S8: old-version refusal and malformed-tag test, the tags are its subject
        pre = "FAIL schema.config..strict-delivery/config.yml: schema: expected %s, got " % CURRENT
        for tag, tail in (("config/1", "config/1; run /strict-delivery:upgrade"),
                          ("config/3", "config/3; run /strict-delivery:upgrade"), ("decision/1", "decision/1"),
                          ("1", "1"), (CURRENT + " ", CURRENT + " ")):
            write_record(self.root, CFGFILE, dict(minimal_config(), schema=tag))
            self.assertEqual(self.lines()[0][1:], [pre + tail], tag)
        self.cfg_text("schema: 1\nframework_version: x\nprofile: strict\n")
        self.assertEqual(self.lines()[0][1:], [pre + "1"])

    def test_C6_profile(self):
        for prof in ("light", "standard", "strict"):
            write_record(self.root, CFGFILE, dict(minimal_config(), profile=prof))
            self.assertEqual(self.lines()[0], ["PASS schema.kinds", "PASS schema.config"], prof)
        for prof in ("loose", "Strict"):
            write_record(self.root, CFGFILE, dict(minimal_config(), profile=prof))
            self.assertEqual(self.lines()[0][1:], [
                "FAIL schema.config..strict-delivery/config.yml: profile: must be one of light, standard, strict"])

    def test_C7_framework_version(self):
        for v in ("", 1):
            write_record(self.root, CFGFILE, dict(minimal_config(), framework_version=v))
            self.assertEqual(self.lines()[0][1:], [
                "FAIL schema.config..strict-delivery/config.yml: framework_version: must be a non-empty string"])

    def test_C8_C9_unknown_keys(self):
        write_record(self.root, CFGFILE, dict(minimal_config(), profle="x", paths={"stat": "x"},
                                              ids={"width": "x"}, decisions={"scn": ["a"]},
                                              decision_classes={"owner": ["a"]}))
        pre = "FAIL schema.config..strict-delivery/config.yml: "
        self.assertEqual(self.lines()[0][1:], [pre + "paths.stat: unknown key", pre + "ids.width: unknown key",
                                               pre + "decisions.scn: unknown key",
                                               pre + "decision_classes.owner: unknown key",
                                               pre + "profle: unknown key"])

    def test_C10_optional_mappings_and_empty_maps(self):
        write_record(self.root, CFGFILE, dict(minimal_config(), paths={"state": "s"}, ids={"decision": "DX"}))
        self.assertEqual(self.lines()[0], ["PASS schema.kinds", "PASS schema.config"])
        # `decisions: {}` has no YAML source in the subset (flow mappings are refused), so the empty maps reach
        # validate as caller values, as config.load's yamlsub.load never produces them either.
        s = schema.load_schema(os.path.join(schema.SCHEMAS_DIR, "config.yml"))
        value = dict(minimal_config(), decisions={}, decision_classes={}, paths={}, ids={})
        self.assertEqual(schema.validate(s, value, config.DEFAULTS), [])

    def test_C11_scan_and_owner_only(self):
        pre = "FAIL schema.config..strict-delivery/config.yml: "
        cases = [({"decisions": {"scan": []}}, []),
                 ({"decisions": {"scan": [""]}}, [pre + "decisions.scan.0: must be a non-empty glob"]),
                 ({"decisions": {"scan": ["a", "d/[z-a]"]}},  # F-1, U-2 folded into F-1 (D-31)
                  [pre + "decisions.scan.1: must be a supported glob: the bracket expression [z-a] holds the "
                         "reversed range z-a"]),
                 ({"decision_classes": {"owner_only": []}}, [pre + "decision_classes.owner_only: must hold at least 1 items"]),
                 ({"decision_classes": {"owner_only": [""]}},
                  [pre + "decision_classes.owner_only.0: must be a non-empty string"]),
                 ({"decision_classes": {"owner_only": "triage"}}, [pre + "decision_classes.owner_only: must be a list"])]
        for extra, want in cases:
            write_record(self.root, CFGFILE, dict(minimal_config(), **extra))
            got = self.lines()[0]
            if not want:
                self.assertEqual(got, ["PASS schema.kinds", "PASS schema.config"])
            else:
                self.assertEqual(got[1:], want, extra)

    def test_C12_unlanded_keys(self):
        pre = "FAIL schema.config..strict-delivery/config.yml: "
        for key in ("commands", "models", "roles", "block", "rulings", "dispatch", "budgets", "drift", "overrides"):
            ok = {"models": {"tiers": {"tier1": "x"}}, "drift": {"estimate_factor_pct": 5},
                  # Task 4a.2: config.load now checks the shape of an override entry; this one is valid
                  "overrides": {"limits.max_depth": {"value": 2, "decision": "DEC-20261111-abcd"}},
                  # Task 4a.3: config.load now types these five keys; each value below is valid (hand-written)
                  "roles": {"x": {"prompt": "p.md", "min_tier": "tier2"}}, "block": {"max_tasks": 2},
                  "rulings": {"max_per_block": 2}, "dispatch": {"max_prompt_chars": 2},
                  "budgets": {"controller": {"tokens": 2, "minutes": 2}},
                  }.get(key, {"x": [1, {"y": 2}]})
            # strict presets block.max_tasks (a file value is refused, Task 4a.2), so the block row runs under light
            write_record(self.root, CFGFILE, dict(minimal_config(), **{key: ok},
                                                  **({"profile": "light"} if key == "block" else {})))
            self.assertEqual(self.lines()[0], ["PASS schema.kinds", "PASS schema.config"], key)
            write_record(self.root, CFGFILE, dict(minimal_config(), **{key: ["a"]}))
            self.assertEqual(self.lines()[0][1:], [pre + "%s: must be a mapping" % key], key)
        write_record(self.root, CFGFILE, dict(minimal_config(), top_tier_roles=["x"], top_tier_fallback="x"))
        self.assertEqual(self.lines()[0], ["PASS schema.kinds", "PASS schema.config"])
        write_record(self.root, CFGFILE, dict(minimal_config(), top_tier_roles="x", top_tier_fallback=1))
        self.assertEqual(self.lines()[0][1:], [pre + "top_tier_roles: must be a list",
                                               pre + "top_tier_fallback: must be a non-empty string"])

    def test_C13_raw_check_passes_config_load_refuses(self):
        cases = [{"paths": {"decisions": "/abs"}}, {"ids": {"decision": "dec"}},
                 {"ids": {"decision": "AB", "finding": "AB"}}, {"base_branch": "a" * 41},
                 {"models": {"tiers": {"tier1": ""}}}]
        for extra in cases:
            write_record(self.root, CFGFILE, dict(minimal_config(), **extra))
            want = self.load_text()
            out, code = self.run_g()
            self.assertEqual((out, code), ("FAIL schema.input: %s\n" % want, 1), extra)

    def test_C14_raw_failure_checks_no_other_kind_and_calls_no_config_load(self):
        self.kinds("claim")
        self.put(".strict-delivery/state/claims/bad.yml", "schema: other/1\n")
        write_record(self.root, CFGFILE, dict(minimal_config(), profile="loose", paths={"decisions": "/abs"}))
        with mock.patch.object(config, "load", side_effect=AssertionError("config.load called")):
            out, code = self.run_g(producers=["prod_claim"])
        self.assertEqual((out, code), (
            "PASS schema.kinds\nFAIL schema.config..strict-delivery/config.yml: profile: must be one of "
            "light, standard, strict\n", 1))


class Kinds(GateCase):
    def test_K2_P4_unknown_stem_and_unknown_produced_kind(self):
        with open(os.path.join(self.sdir, "widget.yml"), "w") as fh:
            fh.write(SCHEMA_TEXT["claim"].replace("claim", "widget"))
        self.assertEqual(self.lines()[0], ["FAIL schema.kinds.widget: widget.yml: kind 'widget' is not in KNOWN_KINDS",
                                           "PASS schema.config"])
        only = os.path.join(self.tmp, "only-upper")  # a fresh directory: Config.yml and config.yml are one file on macOS
        os.mkdir(only)
        with open(os.path.join(only, "Config.yml"), "w") as fh:
            fh.write(SCHEMA_TEXT["claim"].replace("claim", "Config"))
        with mock.patch.object(schema, "SCHEMAS_DIR", only):
            out, _ = self.run_g(schemas_dir=False)
        self.assertEqual(out.splitlines(), [
            "FAIL schema.kinds.Config: Config.yml: kind 'Config' is not in KNOWN_KINDS",
            "FAIL schema.kinds.config: gates/schemas/config.yml: missing"])
        os.replace(os.path.join(self.sdir, "widget.yml"), os.path.join(self.tmp, "widget.moved"))
        self.assertEqual(self.lines(producers=["prod_widget"])[0],
                         ["FAIL schema.kinds.widget: produced kind is not in KNOWN_KINDS", "PASS schema.config"])

    def test_K3_other_entries_fail_closed_and_never_block(self):
        os.mkfifo(os.path.join(self.sdir, "x.yml"))
        os.mkdir(os.path.join(self.sdir, "sub"))
        self.put("../schemas/README.md", "x")
        os.symlink(os.path.join(schema.SCHEMAS_DIR, "config.yml"), os.path.join(self.sdir, "decision.yml"))
        got = self.lines()[0]
        self.assertEqual(got, ["FAIL schema.kinds.README.md: README.md: not a regular *.yml schema file",
                               "FAIL schema.kinds.decision.yml: decision.yml: not a regular *.yml schema file",
                               "FAIL schema.kinds.sub: sub: not a regular *.yml schema file",
                               "FAIL schema.kinds.x.yml: x.yml: not a regular *.yml schema file",
                               "PASS schema.config"])

    def test_K4_checked_kind_without_schema_file(self):
        self.assertEqual(self.lines(producers=["prod_claim"])[0],
                         ["FAIL schema.kinds.claim: gates/schemas/claim.yml: missing", "PASS schema.config"])
        os.replace(os.path.join(self.sdir, "config.yml"), os.path.join(self.tmp, "config.moved"))
        out, code = self.run_g()
        self.assertEqual((out, code), ("FAIL schema.kinds.config: gates/schemas/config.yml: missing\n", 1))

    def test_K5_one_bad_schema_file_others_still_checked(self):
        self.kinds("claim")
        bad = os.path.join(self.sdir, "decision.yml")
        with open(bad, "w") as fh:
            fh.write(SCHEMA_TEXT["decision"].replace("version: 1", "version: 0"))
        self.assertEqual(self.lines(producers=["prod_claim_decision"])[0], [
            "FAIL schema.kinds.decision: %s: version: must be a positive integer" % bad,
            "PASS schema.config", "PASS schema.claim"])

    def test_K7_all_good_one_pass_line(self):
        self.kinds("decision", "claim")
        self.assertEqual(self.lines(producers=["prod_claim_decision"])[0], [
            "PASS schema.kinds", "PASS schema.config", "PASS schema.decision", "PASS schema.claim"])

    def test_P5_producer_errors_are_input_fail_and_nothing_else(self):
        out, code = self.run_g(producers=["raising_producer"])
        self.assertEqual((out, code), (
            "FAIL schema.input: producer module tests.fixtures.raising_producer cannot be imported "
            "(RuntimeError: boom)\n", 1))
        out, _ = self.run_g(producers=["prod_str"])
        self.assertEqual(out, "FAIL schema.input: producer module tests.fixtures.prod_str: "
                              "PRODUCES must be a tuple of strings\n")

    def test_A7_unproduced_kind_not_checked(self):
        self.kinds("claim")
        self.put(".strict-delivery/state/claims/bad.yml", "schema: other/1\n")
        out, _ = self.run_g()
        self.assertNotIn("schema.claim", out)
        self.assertEqual(out, "PASS schema.kinds\nPASS schema.config\n")

    def test_A9_produces_is_empty_tuple(self):
        self.assertEqual(gate_schema.PRODUCES, ())


class Generated(GateCase):
    def test_N1_N3_absent_generated_files_are_skipped(self):
        for kind in schema.GENERATED_KINDS:
            self.kinds(kind)
        self.assertEqual(self.lines(producers=["prod_inforce"])[0],
                         ["PASS schema.kinds", "PASS schema.config", "PASS schema.in-force"])
        self.assertEqual(sorted(schema.GENERATED_KINDS), ["decision-index", "finding-index", "in-force", "overview"])

    def test_N1_all_four_generated_kinds_skipped(self):
        for kind in schema.GENERATED_KINDS:
            self.kinds(kind)
        modules = []
        for kind in schema.GENERATED_KINDS:
            name = "prod_gen_" + kind.replace("-", "_")
            with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures", name + ".py")) as fh:
                self.assertIn(kind, fh.read())
            modules.append(name)
        self.assertEqual(self.lines(producers=modules)[0][:2], ["PASS schema.kinds", "PASS schema.config"])
        self.assertEqual(self.lines(producers=modules)[0][2:],
                         ["PASS schema.overview", "PASS schema.in-force", "PASS schema.decision-index",
                          "PASS schema.finding-index"])

    def test_N2_present_generated_file_valid_and_invalid(self):
        self.kinds("in-force")
        self.put(INDEX, TAG + "\nbody\n")
        self.assertEqual(self.lines(producers=["prod_inforce"])[0][2:], ["PASS schema.in-force"])
        self.put(INDEX, "<!-- schema: in-force/2 -->\nbody\n")
        self.assertEqual(self.lines(producers=["prod_inforce"])[0][2:], [
            "FAIL schema.in-force.%s: first line: expected '%s'" % (INDEX, TAG)])

    def test_M5_markdown_read_raw(self):
        self.kinds("in-force")
        want = "FAIL schema.in-force.%s: first line: expected '%s'" % (INDEX, TAG)
        for body in ("﻿" + TAG + "\nx\n", TAG + "\r\nx\r\n"):
            self.put(INDEX, body)
            self.assertEqual(self.lines(producers=["prod_inforce"])[0][2:], [want], repr(body))
        self.put(INDEX, b"\xff\xfe")
        self.assertEqual(self.lines(producers=["prod_inforce"])[0][2:],
                         ["FAIL schema.in-force.%s: %s: not valid UTF-8" % (INDEX, INDEX)])
        os.replace(os.path.join(self.root, INDEX), os.path.join(self.tmp, "old-index"))
        os.mkfifo(os.path.join(self.root, INDEX))
        self.assertEqual(self.lines(producers=["prod_inforce"])[0][2:],
                         ["FAIL schema.in-force.%s: %s: cannot read file (not a regular file)" % (INDEX, INDEX)])
        os.replace(os.path.join(self.root, INDEX), os.path.join(self.tmp, "fifo-moved"))
        self.put("real-index.md", TAG + "\n")
        os.symlink("../../real-index.md", os.path.join(self.root, INDEX))
        self.assertEqual(self.lines(producers=["prod_inforce"])[0][2:], ["PASS schema.in-force"])

    def test_N4_absent_non_generated_path_file_fails(self):
        self.kinds("context")
        os.remove(os.path.join(self.root, CTX))  # make_repo writes a valid context.yml; this test needs it absent
        self.assertEqual(self.lines(producers=["prod_context"])[0][2:],
                         ["FAIL schema.context.%s: missing" % CTX])
        self.put(CTX, "schema: " + CTXTAG + "\nx: y\n")
        self.assertEqual(self.lines(producers=["prod_context"])[0][2:], ["PASS schema.context"])

    def test_N4_dangling_symlink_path_file_is_a_read_failure_not_missing(self):
        self.kinds("context")
        os.remove(os.path.join(self.root, CTX))  # make_repo writes a valid context.yml; this test needs the link in its place
        os.symlink("nowhere", os.path.join(self.root, CTX))
        self.assertEqual(self.lines(producers=["prod_context"])[0][2:], [
            "FAIL schema.context.%s: %s: cannot read file (No such file or directory)" % (CTX, CTX)])

    def test_K6_unreadable_schemas_directory_is_input_fail(self):
        afile = os.path.join(self.tmp, "afile")
        self.put("../afile", "x")
        with mock.patch.object(schema, "SCHEMAS_DIR", afile):
            out, code = self.run_g(schemas_dir=False)
        self.assertEqual((out, code), ("FAIL schema.input: %s: cannot read the schemas directory (Not a directory)\n"
                                       % afile, 1))

    def test_N5_empty_or_missing_register_passes(self):
        self.kinds("decision")
        self.assertEqual(self.lines(producers=["prod_decision"])[0][2:], ["PASS schema.decision"])
        os.makedirs(os.path.join(self.root, DEC))
        self.assertEqual(self.lines(producers=["prod_decision"])[0][2:], ["PASS schema.decision"])

    def test_A8_checked_data_file_errors(self):
        self.kinds("decision")
        rec = DEC + "/" + ID1 + ".yml"
        pre = "FAIL schema.decision." + rec + ": "
        self.put(rec, "schema: " + DTAG + "\nid: %s\nstatus: [open\n" % ID1)
        got = self.lines(producers=["prod_decision"])[0][2]
        self.assertTrue(got.startswith(pre + rec + ": ") and got.endswith(" (line 3)"), got)
        self.put(rec, b"schema: \xff\n")
        self.assertEqual(self.lines(producers=["prod_decision"])[0][2:], [pre + rec + ": not valid UTF-8"])
        self.put(rec, "- a\n")
        self.assertEqual(self.lines(producers=["prod_decision"])[0][2:], [pre + "top level: must be a mapping"])
        self.put(rec, "schema: " + DTAG + "\nid: DEC-20261031-K3F9\nstatus: done\nzzz: 1\n")
        self.assertEqual(self.lines(producers=["prod_decision"])[0][2:], [
            pre + "id: id does not match the form; expected DEC-<YYYYMMDD>-<xxxx>: a valid calendar date and "
                  "four characters from 23456789abcdefghijkmnpqrstuvwxyz",
            pre + "status: must be one of open, answered", pre + "zzz: unknown key"])
        self.put(rec, "schema: " + DTAG + "\nid: %s\nstatus: open\n" % ID1)
        self.put(DEC + "/index.yml", "not: a record\n")  # excluded by the schema
        self.assertEqual(self.lines(producers=["prod_decision"])[0][2:], ["PASS schema.decision"])

    def test_F4_non_regular_register_entries(self):
        self.kinds("decision")
        d = os.path.join(self.root, DEC)
        os.makedirs(d)
        self.put(DEC + "/real.yml", "schema: " + DTAG + "\nid: %s\nstatus: open\n" % ID1)
        os.symlink("real.yml", os.path.join(d, "link.yml"))
        os.symlink("nowhere", os.path.join(d, "dangling.yml"))
        os.mkfifo(os.path.join(d, "fifo.yml"))
        os.mkdir(os.path.join(d, "dir.yml"))
        msg = "is not a regular file (a directory, symlink or other entry is never followed)"
        self.assertEqual(self.lines(producers=["prod_decision"])[0][2:], [
            "FAIL schema.decision.%s/%s: %s" % (DEC, n, msg) for n in ("dangling.yml", "dir.yml", "fifo.yml",
                                                                        "link.yml")])

    def test_F4_symlinked_directory_component(self):
        self.kinds("decision")
        other = os.path.join(self.tmp, "other")
        os.makedirs(os.path.join(other, "decisions"))
        os.makedirs(os.path.join(self.root, ".strict-delivery/state"))
        os.symlink(os.path.join(other, "decisions"), os.path.join(self.root, DEC))
        self.assertEqual(self.lines(producers=["prod_decision"])[0][2:], [
            "FAIL schema.decision.%s: is a symlink; directories must be real directories" % DEC])

    def test_F1_schema_naming_an_unknown_paths_key_fails_kinds(self):
        self.kinds("claim", extra={"claim": SCHEMA_TEXT["claim"].replace("dir: claims", "dir: stat")})
        got = self.lines(producers=["prod_claim"])[0]
        self.assertEqual(got[2], "FAIL schema.kinds.claim: %s: files: 'stat' is not a key of paths"
                         % os.path.join(self.sdir, "claim.yml"))
        self.assertEqual(len(got), 3)

    def test_A6_all_pass_line_set(self):
        self.kinds("decision", "claim", "context")
        self.put(DEC + "/" + ID1 + ".yml", "schema: " + DTAG + "\nid: %s\nstatus: answered\n" % ID1)
        self.put(CTX, "schema: " + CTXTAG + "\nx: y\n")
        self.assertEqual(self.lines(producers=["prod_claim_decision", "prod_context"]), ([
            "PASS schema.kinds", "PASS schema.config", "PASS schema.decision", "PASS schema.claim",
            "PASS schema.context"], 0))


class Args(GateCase):
    def test_A1_root_default_and_spellings(self):
        want = ["PASS schema.kinds", "PASS schema.config"]
        with mock.patch.dict(os.environ, {"CLAUDE_PROJECT_DIR": self.root}):
            self.assertEqual(self.lines([])[0], want)
        cwd = os.getcwd()
        self.addCleanup(os.chdir, cwd)
        os.chdir(self.root)
        self.assertEqual(self.lines([])[0], want)
        self.assertEqual(self.lines(["--root", self.root + "/"])[0], want)
        link = os.path.join(self.tmp, "link")
        os.symlink(self.root, link)
        self.assertEqual(self.lines(["--root", link])[0], want)
        self.assertEqual(self.lines(["--root=" + self.root])[0], want)

    def test_A2_root_not_the_toplevel(self):
        sub = os.path.join(self.root, "sub")
        os.mkdir(sub)
        top = "FAIL schema.input: git rev-parse --show-toplevel: root must be the repository top level"
        self.assertEqual(self.lines(["--root", sub]), ([top], 1))
        outside = os.path.join(self.tmp, "outside")
        os.mkdir(outside)
        init = "FAIL schema.input: git rev-parse --show-toplevel failed (exit 128); run /strict-delivery:init"
        self.assertEqual(self.lines(["--root", outside]), ([init], 1))
        self.assertEqual(self.lines(["--root", os.path.join(self.tmp, "missing")]), ([init], 1))
        self.assertEqual(self.lines(["--root", os.path.join(self.root, CFGFILE)]), ([init], 1))

    def test_A2_toplevel_check_comes_before_config(self):
        sub = os.path.join(self.root, "sub")
        os.mkdir(sub)
        self.put(CFGFILE, "x: [", root=sub)  # a config in the subdirectory must not be reached
        self.assertEqual(self.lines(["--root", sub])[0], [
            "FAIL schema.input: git rev-parse --show-toplevel: root must be the repository top level"])

    def test_A3_git_missing(self):
        with mock.patch.dict(os.environ, {"PATH": os.path.join(self.tmp, "empty")}):
            self.assertEqual(self.lines(), (["FAIL schema.input: git not found on PATH; install git"], 1))

    def test_A4_other_arguments(self):
        for args in (["--root", self.root, "--bogus"], ["--root", self.root, "extra"],
                     ["--root", self.root, "--root", self.root], ["--root", "a", "--root", "b"], ["--root", "--root"]):
            got, code = self.lines(args)
            self.assertEqual(code, 1, args)
            self.assertEqual(len(got), 1, args)
            self.assertTrue(got[0].startswith("FAIL schema.input: "), got)
        # Q-DOGFOOD-F1 (A), 2026-12-20: --help/-h on a gate CLI exits 0 with no FAIL line (help text on stderr).
        for argv in (["--help"], ["-h"]):
            got, code = self.lines(argv)
            self.assertEqual((got, code), ([], 0), argv)
        self.assertEqual(self.lines(["--root", self.root, "--root", self.root])[0],
                         ["FAIL schema.input: invalid arguments: --root given more than once"])
        self.assertEqual(self.lines(["--root", self.root, "--bogus"])[0],
                         ["FAIL schema.input: invalid arguments: unrecognized arguments: --bogus"])
        self.assertEqual(self.lines(["--ro", self.root, "--roo", self.root])[0],
                         ["FAIL schema.input: invalid arguments: --root given more than once"])

    def test_A5_json_first_only(self):
        out, code = self.run_g(["--json", "--root", self.root])
        self.assertEqual(json.loads(out), {"gate": "schema", "ok": True, "lines": [
            {"status": "PASS", "id": "schema.kinds", "reason": ""},
            {"status": "PASS", "id": "schema.config", "reason": ""}]})
        self.assertEqual(code, 0)
        text, _ = self.lines(["--root", self.root])
        self.assertEqual(text, ["%s %s" % (ln["status"], ln["id"]) for ln in json.loads(out)["lines"]])
        self.assertEqual(self.lines(["--root", self.root, "--json"])[0],
                         ["FAIL schema.input: invalid arguments: unrecognized arguments: --json"])


class Enabling(unittest.TestCase):
    def test_E1_this_repository_config_and_check(self):
        with open(os.path.join(REPO, CFGFILE), encoding="utf-8") as fh:
            self.assertTrue(fh.read().startswith('schema: %s\nframework_version: "0.0.0"\nprofile: strict\n' % CURRENT))
        loaded = yamlsub.load(os.path.join(REPO, CFGFILE), CFGFILE)
        self.assertEqual({k: loaded[k] for k in ("schema", "framework_version", "profile")},
                         {"schema": CURRENT, "framework_version": "0.0.0", "profile": "strict"})
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_") and k != "CLAUDE_PROJECT_DIR"}
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        p = subprocess.run([sys.executable, "-m", "gates", "check", "schema", "--root", REPO], cwd=REPO, env=env,
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False)
        self.assertEqual((p.returncode, p.stderr), (0, b""))
        lines = p.stdout.decode().splitlines()
        self.assertEqual(lines[:2], ["PASS schema.kinds", "PASS schema.config"])
        self.assertTrue(all(ln.startswith("PASS ") for ln in lines), lines)

    def test_this_repo_config_is_current(self):  # S9, G5
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_") and k != "CLAUDE_PROJECT_DIR"}
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        p = subprocess.run([sys.executable, "-m", "gates", "check", "schema", "--root", REPO], cwd=REPO, env=env,
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False)
        self.assertEqual((p.returncode, p.stderr), (0, b""))
        self.assertIn("PASS schema.config", p.stdout.decode().splitlines())
        self.assertNotIn("FAIL", p.stdout.decode())

    def test_E2_check_command_form(self):
        err, out = io.StringIO(), io.StringIO()
        with contextlib.redirect_stderr(err), contextlib.redirect_stdout(out):
            self.assertEqual(gates_main.main(["check"]), 2)
            self.assertEqual(gates_main.main(["check", "bogus"]), 2)
            self.assertEqual(gates_main.main(["bogus"]), 2)
        self.assertEqual(out.getvalue(), "")
        self.assertEqual(err.getvalue(), "usage: python3 -m gates check <gate> [args]\n"
                         "gates: checkpoint, cites, claims, cleanup, context, decisions, dispatch, drift, evidence, index, pr-body, register, schema, streams\n" * 2 +"usage: python3 -m gates <command> [args]\ncommands: check, claims, context, continue, decisions, doctor, drift, findings, githook, githooks, hook, index, init, loopstats, program, questions, receipt, run_all, upgrade\n")
        out = io.StringIO()
        with contextlib.redirect_stdout(out), mock.patch("gates.producers.PRODUCER_MODULES", ()):
            self.assertEqual(gates_main.main(["check", "schema", "--root", REPO]), 0)
        self.assertEqual(out.getvalue().splitlines()[:2], ["PASS schema.kinds", "PASS schema.config"])

    def test_gates_literal(self):  # R2.2 row 1, Q1 of F-20261213-qfnv: the 13 keys plus pr-body (Rq-L2-1)
        want = {
            "checkpoint": "gates.gate_checkpoint", "cites": "gates.gate_cites", "claims": "gates.gate_claims",
            "cleanup": "gates.gate_cleanup", "context": "gates.gate_context", "decisions": "gates.gate_decisions",
            "dispatch": "gates.gate_dispatch", "drift": "gates.gate_drift", "evidence": "gates.gate_evidence",
            "index": "gates.gate_index", "pr-body": "gates.gate_pr_body", "register": "gates.gate_register",
            "schema": "gates.gate_schema", "streams": "gates.gate_streams"}
        self.assertEqual(len(want), 14)
        self.assertIs(type(gates_main.GATES), dict)
        self.assertEqual(gates_main.GATES, want)
        for k, v in gates_main.GATES.items():
            self.assertIs(type(k), str, k)
            self.assertIs(type(v), str, k)
        self.assertEqual(gates_main.GATES["pr-body"], "gates.gate_pr_body")   # D-R22-1 ended: Rq-L2-1 is this line

    def test_commands_literal(self):  # R2.2 row 2: Rq-5-1 (the drift row); replaces R2.1's 15-name literal
        self.assertEqual(sorted(gates_main.COMMANDS), [
            "check", "claims", "context", "continue", "decisions", "doctor", "drift", "findings", "githook", "githooks",
            "hook", "index", "init", "loopstats", "program", "questions", "receipt", "run_all", "upgrade"])
        for name, fn in gates_main.COMMANDS.items():
            self.assertTrue(callable(fn), name)

    def test_context_producer_listed(self):  # R2.1 D3: Rq-5-2
        from gates import producers
        self.assertEqual(producers.PRODUCER_MODULES, (
            "gates.tools.index", "gates.tools.decisions_cli", "gates.tools.findings_cli", "gates.tools.claims_cli",
            "gates.gate_checkpoint", "gates.tools.program_cli", "gates.gate_context", "gates.gate_evidence",
            "gates.tools.init"))   # Rq-4-2 appends init
        self.assertEqual(producers.PRODUCER_MODULES.count("gates.gate_context"), 1)
        self.assertEqual(producers.PRODUCER_MODULES.count("gates.gate_evidence"), 1)  # Rq-6-2



class CitesDispatchTest(GitIsolatedTestCase):
    """Q-C2fin-1 (a), Q-1c0-1 (a), Q-1c0-4 (a): `check cites` is registered, lazily imported inside the gate
    contract, and fails closed as one `cites.input` line while gates/gate_cites.py is absent (task 1c0.1, D1-D10)."""

    PRESENT = importlib.util.find_spec("gates.gate_cites") is not None

    def run_main(self, argv):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = gates_main.main(argv)
        return code, out.getvalue(), err.getvalue()

    def module(self, name, source):
        """A real module file on sys.path, registered as the cites gate for the duration of the test."""
        directory = os.path.join(self.tmp, "mods")
        os.makedirs(directory, exist_ok=True)
        with open(os.path.join(directory, name + ".py"), "w", encoding="utf-8") as fh:
            fh.write(source)
        for patcher in (mock.patch.object(sys, "path", [directory] + sys.path),
                        mock.patch.dict(sys.modules), mock.patch.dict(gates_main.GATES, {"cites": name})):
            patcher.start()
            self.addCleanup(patcher.stop)

    def test_check_cites_missing_module_fails_closed(self):  # D4, Q-1c0-1 (a)
        if self.PRESENT:
            self.skipTest("gates/gate_cites.py exists")
        want = "FAIL cites.input: gates/gate_cites.py missing (stream C, Task C2.2)\n"
        self.assertEqual(self.run_main(["check", "cites"]), (1, want, ""))
        code, out, err = self.run_main(["check", "cites", "--json"])
        self.assertEqual((code, err), (1, ""))
        self.assertEqual(json.loads(out), {"gate": "cites", "ok": False, "lines": [
            {"status": "FAIL", "id": "cites.input",
             "reason": "gates/gate_cites.py missing (stream C, Task C2.2)"}]})
        env = dict(os.environ)
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        p = subprocess.run([sys.executable, "-m", "gates", "check", "cites"], cwd=REPO, env=env,
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False)
        self.assertEqual((p.returncode, p.stdout.decode(), p.stderr), (1, want, b""))

    def test_check_cites_runs(self):  # D6, Q-1c0-4 (a)
        if not self.PRESENT:
            self.skipTest("gates/gate_cites.py is absent until stream C (Task C2.2) merges")
        root = make_repo(self.work)
        code, out, err = self.run_main(["check", "cites", "--root", root])
        lines = out.splitlines()
        self.assertEqual((code, err), (0, ""), out)
        self.assertTrue(lines and all(ln.startswith("PASS cites.") for ln in lines), lines)

    def test_skip_condition_is_the_module_not_being_found(self):  # D7
        self.assertEqual(self.PRESENT, os.path.exists(os.path.join(REPO, "gates", "gate_cites.py")))

    def test_registered_module_routes_through_the_gate_contract(self):  # D6 routing, whatever C has merged
        self.module("stub_gate_ok", "from gates.lib.result import Result\n\n"
                                    "def check(args):\n    r = Result('cites', [])\n    r.passed('cites.stub')\n"
                                    "    return r\n")
        self.assertEqual(self.run_main(["check", "cites"]), (0, "PASS cites.stub\n", ""))
        self.assertEqual(self.run_main(["check", "cites", "--json"])[1],
                         '{"gate": "cites", "ok": true, "lines": [{"status": "PASS", "id": "cites.stub", '
                         '"reason": ""}]}\n')

    def test_other_import_failures_are_not_reported_as_absent(self):  # D5
        cases = {
            "stub_dep_missing": ("import gates.lib.nonexistent_dep_x\n",
                                 "FAIL cites.input: ModuleNotFoundError: No module named 'gates.lib.nonexistent_dep_x'\n"),
            "stub_syntax": ("def (:\n", None),
            "stub_boom": ("raise RuntimeError('boom')\n", "FAIL cites.input: RuntimeError: boom\n"),
            "stub_no_check": ("X = 1\n", None),
        }
        for name, (source, want) in cases.items():
            with self.subTest(module=name):
                self.module(name, source)
                code, out, err = self.run_main(["check", "cites"])
                self.assertEqual((code, err), (1, ""))
                self.assertEqual(len(out.splitlines()), 1)
                if want is not None:
                    self.assertEqual(out, want)
                else:
                    self.assertTrue(out.startswith("FAIL cites.input: "), out)
                    self.assertNotIn("missing", out)

    def test_json_flag_position(self):  # D8
        code, out, err = self.run_main(["check", "--json", "cites"])
        self.assertEqual((code, out), (2, ""))
        self.assertIn("gates: checkpoint, cites, claims, cleanup, context, decisions, dispatch, drift, evidence, index, pr-body, register, schema, streams\n", err)


# ---------------------------------------------------------------- Task R2.2, Rq-5-1: the index and drift registry rows
GATE_NAMES = ("checkpoint", "cites", "claims", "cleanup", "context", "decisions", "dispatch", "drift", "evidence",
              "index", "pr-body", "register", "schema", "streams")
COMMAND_NAMES = ("check", "claims", "context", "continue", "decisions", "doctor", "drift", "findings", "githook",
                 "githooks", "hook", "index", "init", "loopstats", "program", "questions", "receipt", "run_all",
                 "upgrade")
GATES_USAGE = ("usage: python3 -m gates check <gate> [args]\ngates: checkpoint, cites, claims, cleanup, context, "
               "decisions, dispatch, drift, evidence, index, pr-body, register, schema, streams\n")
DRIFT_USAGE = "drift: usage: python3 -m gates drift report [--program P]... [--root R]\n"
NOT_LIVE = ("drift: program 20261103-z is not live: no local branch 20261103-z/integration whose tip holds "
            "streams.yml\n")


class RegistryR22(GitIsolatedTestCase):
    """Rows 6-11, 14-17 and 19 of the R2.2 table: the registry as ``python3 -m gates`` dispatches it, in process."""

    def setUp(self):
        super().setUp()
        self.root = make_repo(self.work)

    def run_cmd(self, fn, argv):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = fn(list(argv))
        return out.getvalue(), err.getvalue(), code

    def config(self, text):
        with open(os.path.join(self.root, CFGFILE), "w", encoding="utf-8") as fh:
            fh.write(text)

    def test_gate_registered(self):  # row 6: gate x state, 39 cells, no filter
        states = ("key present", "module file present", "check callable")
        cells = list(itertools.product(GATE_NAMES, states))
        self.assertEqual(len(cells), 14 * 3)
        for gate, state in cells:
            with self.subTest(gate=gate, state=state):
                module = "gates.gate_" + gate.replace("-", "_")   # the key `pr-body` names the module gate_pr_body
                if state == "key present":
                    self.assertEqual(gates_main.GATES[gate], module)
                elif state == "module file present":
                    self.assertTrue(os.path.isfile(os.path.join(REPO, "gates", module.split(".")[1] + ".py")))
                else:
                    self.assertTrue(callable(importlib.import_module(module).check))

    def test_command_registered(self):  # row 7: command x state, 38 cells, no filter
        states = ("key present", "callable")
        cells = list(itertools.product(COMMAND_NAMES, states))
        self.assertEqual(len(cells), 19 * 2)
        for name, state in cells:
            with self.subTest(command=name, state=state):
                if state == "key present":
                    self.assertIn(name, gates_main.COMMANDS)
                else:
                    self.assertTrue(callable(gates_main.COMMANDS[name]))
        self.assertEqual(len(gates_main.COMMANDS), 19)   # the table is the whole key set

    def test_registered_modules_exist(self):  # row 11: no registry line lands before its module
        for module in ("gates.gate_index", "gates.gate_drift", "gates.tools.drift_cli"):
            with self.subTest(module=module):
                self.assertIsNotNone(importlib.util.find_spec(module))

    def test_drift_command_registered(self):  # row 8, plan 5c.2 test_report_none
        self.assertEqual(self.run_cmd(gates_main.main, ["drift", "report", "--root", self.root]), ("none\n", "", 0))

    def test_drift_passthrough_cases(self):  # row 8: usage 2, not live 1, not a repository 1; equal to drift_cli.main
        from gates.tools import drift_cli
        outside = os.path.join(self.tmp, "outside")
        os.mkdir(outside)
        cases = (
            ("none", ["report", "--root", self.root], ("none\n", "", 0)),
            ("no arguments", [], ("", DRIFT_USAGE, 2)),
            ("bogus", ["bogus"], ("", DRIFT_USAGE, 2)),
            ("not live", ["report", "--root", self.root, "--program", "20261103-z"], ("", NOT_LIVE, 1)),
            ("malformed program", ["report", "--root", self.root, "--program", "nope"],
             ("", "drift: program name: program name 'nope' is not <YYYYMMDD>-<slug>\n", 1)),
            ("not a repository", ["report", "--root", outside], None))
        for label, args, want in cases:
            with self.subTest(case=label):
                got = self.run_cmd(gates_main.main, ["drift"] + args)
                self.assertEqual(got, self.run_cmd(drift_cli.main, args))
                if want is not None:
                    self.assertEqual(got, want)
                else:
                    self.assertEqual((got[0], got[2]), ("", 1))
                    self.assertTrue(got[1].startswith("drift: ") and got[1].endswith("; run /strict-delivery:init\n"),
                                    got[1])

    def test_drift_arguments_forwarded_unchanged(self):  # row 8: the dispatch forwards args[1:]
        from gates.tools import drift_cli
        with mock.patch.object(drift_cli, "main", return_value=7) as m:
            self.assertEqual(gates_main.COMMANDS["drift"](["report", "--program", "x"]), 7)
            m.assert_called_once_with(["report", "--program", "x"])
            self.assertEqual(gates_main.main(["drift", "a", "b"]), 7)
            self.assertEqual(m.call_args[0][0], ["a", "b"])

    def test_check_drift_registered(self):  # row 9, plan 5c.2 test_no_program_passes_one_line
        self.assertEqual(self.run_cmd(gates_main.main, ["check", "drift", "--root", self.root]),
                         ("PASS drift.none\n", "", 0))

    def test_check_index_registered(self):  # row 10: this repository, one PASS per check (plan 5b.2)
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_") and k != "CLAUDE_PROJECT_DIR"}
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        env["PYTHONPATH"] = REPO
        p = subprocess.run([sys.executable, "-m", "gates", "check", "index", "--root", REPO], cwd=REPO, env=env,
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False)
        self.assertEqual((p.returncode, p.stderr), (0, b""))
        self.assertEqual(p.stdout.decode(), "PASS index.render\nPASS index.valid\nPASS index.tracked\nPASS index.ignored\n")

    def test_registry_numeric_text_both_lengths(self):  # row 14: PC1 4300 and 4301 digits; unchanged by R2.2
        got = {}
        for n in (4300, 4301):
            self.config("schema: %s\nframework_version: 0.0.0\nprofile: strict\ndrift:\n  estimate_factor_pct: %s\n"
                        % (CURRENT, "9" * n))
            got[n, "drift"] = self.run_cmd(gates_main.main, ["drift", "report", "--root", self.root])
            self.config("schema: %s\nframework_version: 0.0.0\nprofile: strict\npaths:\n  index: \"%s\"\n"
                        % (CURRENT, "1" * n))
            got[n, "index"] = self.run_cmd(gates_main.main, ["check", "index", "--root", self.root])
        for kind in ("drift", "index"):
            with self.subTest(command=kind):
                short, long_ = got[4300, kind], got[4301, kind]
                mark = "1" * 4300   # the index path itself is echoed in its lines: compare them with the digit run named
                self.assertEqual(tuple(s.replace("1" * 4301, "<N>").replace(mark, "<N>") for s in short[:2]) + short[2:],
                                 tuple(s.replace("1" * 4301, "<N>").replace(mark, "<N>") for s in long_[:2]) + long_[2:])
                out, err, code = short
                self.assertNotIn("Traceback", out + err)
                self.assertEqual(code, 1)
                if kind == "drift":
                    self.assertEqual((out, err), ("", "drift: .strict-delivery/config.yml: integer too large (line 5)\n"))
                else:
                    self.assertEqual(err, "")
                    self.assertIn("FAIL index.ignored.", out)   # the fixture ignores nothing: a verdict, never a traceback

    def test_unicode_gate_names_refused(self):  # row 15: exact `in GATES`, no lower(); the usage lists all 14 names
        # Q7: the pr-body respellings and 4300/4301 digit names; no number is parsed, each is refused with the usage.
        for name in ("\U0001fae8", "INDEX", "Index", "ındex", "DRIFT", "Drift", "PR-BODY", "pr_body", "pr-bodY",
                     "1" * 4300, "1" * 4301):
            with self.subTest(name=ascii(name)):
                self.assertEqual(self.run_cmd(gates_main.main, ["check", name]), ("", GATES_USAGE, 2))

    def test_drift_command_propagates_exception_group(self):  # row 16: pure delegation, no try/except
        from gates.tools import drift_cli
        group = getattr(builtins, "BaseExceptionGroup", None)
        if group is None:
            self.skipTest("BaseExceptionGroup is absent before Python 3.11")
        boom = group("boom", [KeyboardInterrupt()])
        with mock.patch.object(drift_cli, "main", side_effect=boom):
            with self.assertRaises(group) as cm:
                gates_main.main(["drift", "report"])
        self.assertIs(cm.exception, boom)

    def test_registry_value_types(self):  # row 17: exact str for GATES values, plain functions of (args: list) -> int
        for gate in ("index", "drift"):
            self.assertIs(type(gates_main.GATES[gate]), str, gate)
        for name, fn in gates_main.COMMANDS.items():
            with self.subTest(command=name):
                self.assertIs(type(fn), types.FunctionType)
                sig = inspect.signature(fn)
                self.assertEqual(list(sig.parameters), ["args"])
                self.assertEqual(sig.parameters["args"].annotation, List[str])
                self.assertIs(sig.return_annotation, int)
        self.assertEqual(gates_main.COMMANDS["drift"].__name__, "_drift")

    def test_main_signature_unchanged(self):  # row 19: main(argv) is not altered by R2.2
        sig = inspect.signature(gates_main.main)
        self.assertEqual(list(sig.parameters), ["argv"])
        self.assertEqual(sig.parameters["argv"].annotation, List[str])
        self.assertIs(sig.return_annotation, int)


TOOL_NAMES = ("init", "doctor", "upgrade")   # Rq-4-2: the three block-4 tools, each a lazy wrapper over gates.tools.<name>


class _Raiser(importlib.abc.MetaPathFinder, importlib.abc.Loader):
    """A finder that finds ``module`` and raises ``exc`` when it is executed: a module that is present and breaks."""

    def __init__(self, module, exc):
        self.module, self.exc = module, exc

    def find_spec(self, fullname, path=None, target=None):
        return importlib.machinery.ModuleSpec(fullname, self) if fullname == self.module else None

    def create_module(self, spec):
        return None

    def exec_module(self, module):
        raise self.exc


class RegistryRq42(GitIsolatedTestCase):
    """Request Rq-4-2 (rows R1-R8): ``init``, ``doctor`` and ``upgrade`` in the registry as lazy wrappers."""

    def setUp(self):
        super().setUp()
        self.root = make_repo(self.work)

    def run_cmd(self, fn, argv):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = fn(list(argv))
        return out.getvalue(), err.getvalue(), code

    @contextlib.contextmanager
    def absent(self, name):
        """``gates.tools.<name>`` is not installed: ``None`` in ``sys.modules`` makes the import and ``find_spec`` say so."""
        with mock.patch.dict(sys.modules, {"gates.tools." + name: None}):
            yield

    @contextlib.contextmanager
    def broken(self, name, exc):
        """``gates.tools.<name>`` is found and raises ``exc`` while it executes."""
        module = "gates.tools." + name
        finder = _Raiser(module, exc)
        with mock.patch.dict(sys.modules):
            sys.modules.pop(module, None)
            sys.meta_path.insert(0, finder)
            try:
                yield
            finally:
                sys.meta_path.remove(finder)

    def others(self):
        """Commands that must work whichever block-4 tool is broken: (label, argv)."""
        return (("check schema", ["check", "schema", "--root", self.root]), ("hook", ["hook"]),
                ("check index", ["check", "index", "--root", self.root]))

    def test_registry_routes_each_tool(self):  # R1: a usage error through each key is the tool's own exit and text
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_") and k != "CLAUDE_PROJECT_DIR"}
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        env["PYTHONPATH"] = REPO
        for name in TOOL_NAMES:
            with self.subTest(command=name):
                tool = importlib.import_module("gates.tools." + name)
                direct = self.run_cmd(tool.main, [])
                self.assertEqual((direct[0], direct[2]), ("", 2))
                self.assertTrue(direct[1].startswith("usage: "), direct[1])
                self.assertEqual(self.run_cmd(gates_main.main, [name]), direct)
                self.assertEqual(self.run_cmd(gates_main.COMMANDS[name], []), direct)
                p = subprocess.run([sys.executable, "-m", "gates", name], cwd=REPO, env=env,
                                   stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False)
                self.assertEqual((p.returncode, p.stdout, p.stderr.decode()), (2, b"", direct[1]))

    def test_registry_lazy_absent_module(self):  # R2: an absent module fails that command closed, named; the rest work
        for name in TOOL_NAMES:
            module = "gates.tools." + name
            with self.subTest(command=name):
                with self.absent(name):
                    got = self.run_cmd(gates_main.main, [name, "--root", self.root])
                self.assertEqual(got, ("", "FAIL %s.missing: %s is not installed\n" % (name, module), 2))
        for name in TOOL_NAMES:
            for label, argv in self.others():
                with self.subTest(broken=name, command=label):
                    want = self.run_cmd(gates_main.main, argv)
                    with self.absent(name):
                        got = self.run_cmd(gates_main.main, argv)
                    self.assertNotIn("Traceback", got[0] + got[1])
                    if name == "init" and label == "check schema":
                        # init is a producer module (R7): schema.produced_kinds names a producer that cannot be imported
                        self.assertEqual(got[2], 1)
                        self.assertIn("gates.tools.init", got[0] + got[1])
                    else:
                        self.assertEqual(got, want)

    def test_registry_lazy_import_at_load(self):  # R2/R3: loading the registry, or running other commands, imports no tool
        src = ("import sys\nfrom gates import __main__ as m\nm.main(['index', '--bogus'])\nm.main(['hook'])\n"
               "sys.stdout.write('LOADED=%s' % [n for n in ('init', 'doctor', 'upgrade') if 'gates.tools.' + n in sys.modules])\n")
        p = subprocess.run([sys.executable, "-c", src], cwd=REPO, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        self.assertTrue(p.stdout.decode().endswith("LOADED=[]"), p.stdout + p.stderr)
        for name in TOOL_NAMES:
            src = ("import sys\nfrom gates import __main__ as m\nm.main(['%s'])\n"
                   "sys.stdout.write('LOADED=%%s' %% ('gates.tools.%s' in sys.modules))\n" % (name, name))
            p = subprocess.run([sys.executable, "-c", src], cwd=REPO, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            self.assertTrue(p.stdout.decode().endswith("LOADED=True"), p.stdout + p.stderr)

    def test_registry_lazy_import_error_other_commands_work(self):  # R3: a module that raises at import
        cases = (("RuntimeError", RuntimeError("boom"), "RuntimeError"),
                 ("SystemExit 0", SystemExit(0), "SystemExit"),
                 ("SystemExit 3", SystemExit(3), "SystemExit"),
                 ("ImportError of a dependency", ImportError("x", name="no_such_dependency"), "no_such_dependency"),
                 ("ModuleNotFoundError of a dependency", ModuleNotFoundError("x", name="no_such_dependency"),
                  "no_such_dependency"),
                 ("ImportError with no name", ImportError("x"), "ImportError"),
                 ("ModuleNotFoundError of the module itself, present", None, None))
        for name in TOOL_NAMES:
            module = "gates.tools." + name
            for label, exc, shown in cases:
                if exc is None:
                    exc, shown = ModuleNotFoundError("x", name=module), module   # present but names itself: not "missing"
                with self.subTest(command=name, raises=label):
                    with self.broken(name, exc):
                        got = self.run_cmd(gates_main.main, [name, "--root", self.root])
                        self.assertEqual(got, ("", "FAIL %s.import: %s\n" % (name, shown), 2))
                        for other_label, argv in self.others():
                            self.assertNotIn("%s.import" % name, "".join(self.run_cmd(gates_main.main, argv)[:2]), other_label)
        for name in TOOL_NAMES:
            for label, argv in self.others():
                with self.subTest(broken=name, command=label):
                    want = self.run_cmd(gates_main.main, argv)
                    with self.broken(name, RuntimeError("boom")):
                        got = self.run_cmd(gates_main.main, argv)
                    if name == "init" and label == "check schema":
                        self.assertEqual(got[2], 1)   # the producer module that cannot be imported (R7)
                        self.assertIn("gates.tools.init", got[0] + got[1])
                    else:
                        self.assertEqual(got, want)

    def test_registry_import_base_exception_propagates(self):  # R3: only Exception and SystemExit are failures, as _hook's
        for name in TOOL_NAMES:
            with self.subTest(command=name):
                with self.broken(name, KeyboardInterrupt()):
                    with self.assertRaises(KeyboardInterrupt):
                        gates_main.main([name])

    def test_registry_no_callable_main(self):  # R3: a module with no main, or one that is not callable
        for name in TOOL_NAMES:
            module = "gates.tools." + name
            for label, attrs in (("no main", {}), ("main is a str", {"main": "x"}), ("main is None", {"main": None})):
                with self.subTest(command=name, case=label):
                    fake = types.ModuleType(module)
                    fake.__dict__.update(attrs)
                    with mock.patch.dict(sys.modules, {module: fake}):
                        got = self.run_cmd(gates_main.main, [name])
                    self.assertEqual(got, ("", "FAIL %s.import: %s has no callable main\n" % (name, module), 2))

    def test_registry_non_int_result(self):  # R4: anything but an int is a failure, as _hook's (None would exit 0)
        for name in TOOL_NAMES:
            tool = importlib.import_module("gates.tools." + name)
            for value in (None, True, False, "0", 0.0, b"0", [0]):
                with self.subTest(command=name, value=repr(value)):
                    with mock.patch.object(tool, "main", return_value=value):
                        got = self.run_cmd(gates_main.main, [name])
                    self.assertEqual(got, ("", "FAIL %s.result: gates.tools.%s main returned %s\n"
                                           % (name, name, type(value).__name__), 2))
            for value in (0, 1, 2, 7, -1):
                with self.subTest(command=name, value=value):
                    with mock.patch.object(tool, "main", return_value=value):
                        self.assertEqual(self.run_cmd(gates_main.main, [name]), ("", "", value))

    def test_registry_passes_argv_list(self):  # R5: a list of str reaches main unchanged; main's own raise propagates
        for name in TOOL_NAMES:
            tool = importlib.import_module("gates.tools." + name)
            with self.subTest(command=name):
                with mock.patch.object(tool, "main", return_value=5) as m:
                    self.assertEqual(gates_main.COMMANDS[name](["a", "--b", ""]), 5)
                    self.assertEqual(gates_main.main([name, "x", "--y", "z"]), 5)
                self.assertEqual([c[0][0] for c in m.call_args_list], [["a", "--b", ""], ["x", "--y", "z"]])
                for call in m.call_args_list:
                    self.assertIs(type(call[0][0]), list)
                    self.assertTrue(all(type(a) is str for a in call[0][0]))
                with mock.patch.object(tool, "main", side_effect=ValueError("main's own")):
                    with self.assertRaises(ValueError):
                        gates_main.main([name])

    def test_usage_lists_new_commands(self):  # R6
        out, err, code = self.run_cmd(gates_main.main, [])
        self.assertEqual((out, code), ("", 2))
        self.assertEqual(err, "usage: python3 -m gates <command> [args]\ncommands: check, claims, context, continue, "
                              "decisions, doctor, drift, findings, githook, githooks, hook, index, init, loopstats, "
                              "program, questions, receipt, run_all, upgrade\n")
        for name in TOOL_NAMES:
            self.assertIn(" " + name + ",", err.replace("\n", ","))

    def test_producers_include_init(self):  # R7
        self.assertEqual(producers.PRODUCER_MODULES.count("gates.tools.init"), 1)
        kinds = schema.produced_kinds()
        self.assertTrue({"claude-block", "gitignore-block"} <= kinds, kinds)
        init_mod = importlib.import_module("gates.tools.init")
        self.assertEqual(init_mod.PRODUCES, ("claude-block", "gitignore-block"))
        with mock.patch("gates.producers.PRODUCER_MODULES", tuple(m for m in producers.PRODUCER_MODULES
                                                                  if m != "gates.tools.init")):
            self.assertFalse({"claude-block", "gitignore-block"} & schema.produced_kinds())

    def test_pc1_registry_rows(self):  # R8: a 4301-digit word, no ExceptionGroup, ASCII command names
        word = "9" * 4301
        for name in TOOL_NAMES:
            tool = importlib.import_module("gates.tools." + name)
            with self.subTest(command=name):
                with mock.patch.object(tool, "main", return_value=0) as m:
                    self.assertEqual(gates_main.main([name, word, "1" * 4300]), 0)
                self.assertEqual(m.call_args[0][0], [word, "1" * 4300])
                self.assertIs(type(m.call_args[0][0][0]), str)
                self.assertTrue(name.isascii() and name in gates_main.COMMANDS)
                got = self.run_cmd(gates_main.main, [name, "--root", self.root, word])
                self.assertNotIn("Traceback", got[0] + got[1])
                self.assertNotIn("ExceptionGroup", got[0] + got[1])
                self.assertIn(got[2], (1, 2))
        self.assertTrue(all(k.isascii() for k in gates_main.COMMANDS))
        with open(os.path.join(REPO, "gates", "__main__.py"), encoding="utf-8") as fh:
            source = fh.read()
        self.assertNotIn("ExceptionGroup", source)
        self.assertNotIn("except*", source)


HEAD = ["PASS schema.kinds", "PASS schema.config"]
NOT_REG = "is not a regular file (a directory, symlink or other entry is never followed)"


class FrontMatterKind(GateCase):
    """Producer 7 of the P1.1 table (rows GS1-GS11): ``gate_schema`` on a front-matter kind."""

    def setUp(self):
        super().setUp()
        self.kinds("handoff")

    def hid(self, rel):
        return "schema.handoff.%s/%s" % (PS, rel)

    def test_front_matter_kind_not_checked_unless_produced(self):  # GS1
        self.put(PS + "/a/handoff.md", "bad")
        self.assertEqual(self.run_g(), ("PASS schema.kinds\nPASS schema.config\n", 0))

    def test_front_matter_kind_valid_passes(self):  # GS2
        self.put(PS + "/a/handoff.md", HOK)
        self.put(PS + "/b/handoff.md", HOK.replace("plan: p\n", "plan: p\nref: %s\n" % ID1) + "---\nx: 1\n")
        self.assertEqual(self.lines(producers=["prod_handoff"]), (HEAD + ["PASS schema.handoff"], 0))

    def test_front_matter_kind_checked_once_produced(self):  # GS3, plan Step 1
        self.put(PS + "/a/handoff.md", "---\nschema: %s\nzzz: 1\n---\n" % HTAG)
        self.put(PS + "/b/handoff.md", HOK)
        self.put(PS + "/c/handoff.md", "---\nschema: %s\n" % HTAG)
        out, code = self.run_g(producers=["prod_handoff"])
        self.assertIn("FAIL schema.handoff.", out)
        self.assertEqual(code, 1)
        self.assertEqual(out.splitlines(), HEAD + [
            "FAIL %s: plan: required key is missing" % self.hid("a/handoff.md"),
            "FAIL %s: zzz: unknown key" % self.hid("a/handoff.md"),
            "FAIL %s: front matter: no closing '---' line" % self.hid("c/handoff.md")])

    def test_front_matter_kind_symlinked_directory_fails(self):  # GS4
        self.put(PS + "/a/handoff.md", HOK)
        os.makedirs(os.path.join(self.tmp, "elsewhere"))
        os.symlink(os.path.join(self.tmp, "elsewhere"), os.path.join(self.root, PS, "link"))
        self.assertEqual(self.lines(producers=["prod_handoff"]), (HEAD + [
            "FAIL %s: is a symlink; directories must be real directories" % self.hid("link")], 1))

    def test_front_matter_kind_non_regular_entries(self):  # GS5
        base = os.path.join(self.root, PS)
        self.put("real.md", HOK)
        os.makedirs(base + "/a/handoff.md")
        os.makedirs(base + "/b")
        os.symlink(os.path.join(self.root, "real.md"), base + "/b/handoff.md")
        os.makedirs(base + "/c")
        os.mkfifo(base + "/c/handoff.md")
        os.makedirs(base + "/d")
        os.symlink("nowhere", base + "/d/handoff.md")
        self.assertEqual(self.lines(producers=["prod_handoff"]),
                         (HEAD + ["FAIL %s: %s" % (self.hid(x + "/handoff.md"), NOT_REG) for x in "abcd"], 1))

    def test_front_matter_kind_file_encodings(self):  # GS6 (D-Q14)
        first = "front matter: first line must be '---'"
        self.put(PS + "/a/handoff.md", "﻿" + HOK)
        self.put(PS + "/b/handoff.md", HOK.replace("\n", "\r\n"))
        self.put(PS + "/c/handoff.md", b"---\n\xff\n---\n")
        self.put(PS + "/d/handoff.md", b"")
        self.put(PS + "/e/handoff.md", "---\nschema: %s\n---\n" % ("9" * 4301))
        want = ["FAIL %s: %s" % (self.hid("a/handoff.md"), first), "FAIL %s: %s" % (self.hid("b/handoff.md"), first),
                "FAIL %s: %s/c/handoff.md: not valid UTF-8" % (self.hid("c/handoff.md"), PS),
                "FAIL %s: %s" % (self.hid("d/handoff.md"), first),
                "FAIL %s: front matter: line 2: integer too large" % self.hid("e/handoff.md")]
        self.assertEqual(self.lines(producers=["prod_handoff"]), (HEAD + want, 1))

    def test_front_matter_kind_missing_path_file(self):  # GS7
        self.kinds("handoff", extra={"handoff": SCHEMA_TEXT["handoff"].replace(
            "  - dir: plan_state\n    glob: \"*/handoff.md\"\n", "  - path: context\n")})
        os.remove(os.path.join(self.root, CTX))  # make_repo writes a valid context.yml; this test needs it absent
        self.assertEqual(self.lines(producers=["prod_handoff"]),
                         (HEAD + ["FAIL schema.handoff.%s: missing" % CTX], 1))
        self.put(CTX, HOK)
        self.assertEqual(self.lines(producers=["prod_handoff"]), (HEAD + ["PASS schema.handoff"], 0))

    def test_front_matter_kind_empty_passes(self):  # GS8
        self.assertEqual(self.lines(producers=["prod_handoff"]), (HEAD + ["PASS schema.handoff"], 0))
        self.put(PS + "/c/notes.md", "x")
        os.makedirs(os.path.join(self.root, PS, "d"))
        self.assertEqual(self.lines(producers=["prod_handoff"]), (HEAD + ["PASS schema.handoff"], 0))

    def test_front_matter_unknown_dir_key(self):  # GS9
        self.kinds("handoff", extra={"handoff": SCHEMA_TEXT["handoff"].replace("plan_state", "stat")})
        out, code = self.run_g(producers=["prod_handoff"])
        self.assertEqual(code, 1)
        self.assertEqual(out.splitlines()[2], "FAIL schema.kinds.handoff: %s: files: 'stat' is not a key of paths"
                         % os.path.join(self.sdir, "handoff.yml"))

    def test_gate_dispatch_by_format(self):  # GS10, GS11: yaml, markdown and front-matter kinds in one run
        self.kinds("claim", "in-force")
        self.put(PS + "/a/handoff.md", HOK)
        self.put(".strict-delivery/state/claims/x.yml", "schema: other/1\n")
        self.assertEqual(self.lines(producers=["prod_claim_handoff"]), (HEAD + [
            "FAIL schema.claim..strict-delivery/state/claims/x.yml: schema: expected %s, got other/1" % _tag("claim"),
            "PASS schema.handoff"], 1))
        self.put(INDEX, TAG + "\n| x |\n")
        self.assertEqual(self.lines(producers=["prod_inforce"]), (HEAD + ["PASS schema.in-force"], 0))

    def test_front_matter_kind_through_gates_main(self):  # the command form: python3 -m gates check schema --root
        self.put(PS + "/a/handoff.md", "---\nschema: %s\n---\n" % HTAG)
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err), \
                mock.patch("gates.producers.PRODUCER_MODULES", ("tests.fixtures.prod_handoff",)), \
                mock.patch.object(schema, "SCHEMAS_DIR", self.sdir):
            code = gates_main.main(["check", "schema", "--root", self.root])
        self.assertEqual((code, err.getvalue()), (1, ""))
        self.assertEqual(out.getvalue().splitlines(), HEAD + ["FAIL %s: plan: required key is missing" % self.hid("a/handoff.md")])

    def test_exception_groups(self):  # V3, the gate half
        beg = getattr(builtins, "BaseExceptionGroup", None)
        eg = getattr(builtins, "ExceptionGroup", None)
        if beg is None:
            self.skipTest("BaseExceptionGroup is absent on this interpreter (3.9)")
        self.put(PS + "/a/handoff.md", "---\nschema: %s\nplan: p\nboom: 1\n---\n" % HTAG)
        real = yamlsub.parse

        def parse(text):
            if "boom" in text:
                raise self.exc
            return real(text)
        self.exc = eg("x", [ValueError()])
        with mock.patch.object(yamlsub, "parse", side_effect=parse):
            out, code = self.run_g(producers=["prod_handoff"])
        self.assertEqual(code, 1)
        self.assertTrue(out.startswith("FAIL schema.input: ExceptionGroup: "), out)
        self.exc = beg("x", [KeyboardInterrupt()])
        with mock.patch.object(yamlsub, "parse", side_effect=parse):
            with self.assertRaises(beg) as cm:
                self.run_g(producers=["prod_handoff"])
        self.assertIs(cm.exception, self.exc)


# ---------------------------------------------------------------- Task R2.3, Rq-6-2: gate_evidence is a producer
EV_TAG = "<!-- schema: mutation-transcript/1 -->"
EV_FIRST = "first line: expected '%s'" % EV_TAG
HOOKS = PS + "/2026-11-10-v01-hooks/mutations"
BAD_TRANSCRIPT = "legacy text, no schema tag\n"
# owner answers 2026-11-21 (a) and Q-RS1-1 (a), 2026-11-24 ("Exclude as history"), one entry per file, written by hand
LEGACY_TRANSCRIPTS = (
    PS + "/2026-10-31-strict-delivery-framework/mutations/F-20261124-3a2a.md",
    PS + "/2026-10-31-strict-delivery-framework/mutations/F-20261124-5gfw.md",
    PS + "/2026-10-31-strict-delivery-framework/mutations/F-20261124-fbwp.md",
    PS + "/2026-10-31-strict-delivery-framework/mutations/F-20261124-tcyn.md",
    PS + "/2026-10-31-strict-delivery-framework/mutations/F-20261124-ui2n.md",
    PS + "/2026-10-31-strict-delivery-framework/mutations/F-20261124-wtu5.md",
    PS + "/2026-11-10-v01-hooks/mutations/3b.1.txt",
    PS + "/2026-11-10-v01-hooks/mutations/3b.1-fix1.txt",
    PS + "/2026-11-10-v01-hooks/mutations/3b.1-fix2.txt",
    PS + "/2026-11-10-v01-hooks/mutations/3b.1-fix3.txt",
    PS + "/2026-11-10-v01-hooks/mutations/3b.1-fix4.txt",
    PS + "/2026-11-10-v01-runtime/mutations/3a.1.txt")


class EvidenceProducer(GateCase):
    """Rows S1-S5 and H1-H5 of Task R2.3's input-domain table (H6 is test_schema_lib X7, the loader's refusal of
    ``..`` and absolute exclude entries). The real schema files and the real ``gates.gate_evidence`` producer."""

    def ev(self, root=None):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err), \
                mock.patch("gates.producers.PRODUCER_MODULES", ("gates.gate_evidence",)):
            code = run_gate("schema", gate_schema.check, ["--root", root or self.root])
        return out.getvalue().splitlines()[2:], code

    def mt(self, rel):
        return "FAIL schema.mutation-transcript.%s: %s" % (rel, EV_FIRST)

    def test_S1_evidence_kinds_are_produced(self):
        self.assertEqual(producers.PRODUCER_MODULES.count("gates.gate_evidence"), 1)
        self.assertLessEqual({"mutation-transcript", "review-report"}, schema.produced_kinds())

    def test_S1_fixture_without_transcripts_passes_both_kinds(self):
        self.assertEqual(self.ev(), (["PASS schema.mutation-transcript", "PASS schema.review-report"], 0))

    def test_S2_this_repository_passes(self):
        out, code = self.run_repo()
        self.assertEqual(code, 0, out)
        self.assertIn("PASS schema.mutation-transcript", out)
        self.assertIn("PASS schema.review-report", out)
        self.assertEqual([ln for ln in out if not ln.startswith("PASS ")], [])

    def run_repo(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = run_gate("schema", gate_schema.check, ["--root", REPO])
        return out.getvalue().splitlines(), code

    def test_S3_excluded_path_unchecked_sibling_and_new_dir_fail(self):
        for rel in (HOOKS + "/3b.1.txt", HOOKS + "/3b.1-fix5.txt", PS + "/2099-new-plan/mutations/3b.1.txt"):
            self.put(rel, BAD_TRANSCRIPT)
        self.assertEqual(self.ev(), ([self.mt(HOOKS + "/3b.1-fix5.txt"), self.mt(PS + "/2099-new-plan/mutations/3b.1.txt"),
                                      "PASS schema.review-report"], 1))

    def test_S3_framework_b_glob_still_excluded_and_conforming_siblings_checked(self):
        self.put(PS + "/2026-10-31-strict-delivery-framework-b/mutations/x.md", BAD_TRANSCRIPT)
        self.put(PS + "/2026-10-31-strict-delivery-framework/mutations/F-20261121-zzzz.md", BAD_TRANSCRIPT)
        self.assertEqual(self.ev(), ([self.mt(PS + "/2026-10-31-strict-delivery-framework/mutations/F-20261121-zzzz.md"),
                                      "PASS schema.review-report"], 1))

    def test_S4_exclude_list_is_exactly_the_owner_approved_one(self):
        s = schema.load_schema(os.path.join(schema.SCHEMAS_DIR, "mutation-transcript.yml"))
        plain = [e.replace(PS + "/", "") for e in LEGACY_TRANSCRIPTS]
        self.assertEqual(s.files[0]["exclude"], ["2026-10-31-strict-delivery-framework-b/mutations/*"] + plain)
        self.assertEqual(len(set(s.files[0]["exclude"])), len(s.files[0]["exclude"]))   # H4: no duplicate
        for rel in LEGACY_TRANSCRIPTS:   # each entry names a tracked file, outside the -b glob
            self.assertNotIn("framework-b/", rel)
            self.assertEqual(git(REPO, "ls-files", "--", rel), rel)

    def test_S5_nonconforming_review_report_fails(self):
        self.put("docs/strict-delivery/reviews/blk/r1.md", "not a report\n")
        self.assertEqual(self.ev(), (["PASS schema.mutation-transcript",
                                      "FAIL schema.review-report.docs/strict-delivery/reviews/blk/r1.md: first line: "
                                      "expected '<!-- schema: review-report/1 -->'"], 1))

    def test_H1_symlinks_match_by_name_only(self):
        self.put(HOOKS + "/3b.1.txt", BAD_TRANSCRIPT)   # excluded, a real file
        os.symlink("3b.1.txt", os.path.join(self.root, HOOKS, "3b.1-fix9.txt"))   # not excluded: a symlink to it
        os.symlink("nowhere", os.path.join(self.root, HOOKS, "3b.1-fix1.txt"))   # excluded, itself a (dangling) symlink
        self.assertEqual(self.ev(), (["FAIL schema.mutation-transcript.%s: %s" % (HOOKS + "/3b.1-fix9.txt", NOT_REG),
                                      "PASS schema.review-report"], 1))

    def test_H2_directory_and_fifo_at_excluded_and_other_names(self):
        base = os.path.join(self.root, HOOKS)
        os.makedirs(base + "/3b.1.txt")            # excluded name: a directory
        os.mkfifo(base + "/3b.1-fix2.txt")         # excluded name: a FIFO
        os.makedirs(base + "/other-dir.txt")       # other name: a directory
        os.mkfifo(base + "/other-fifo.txt")        # other name: a FIFO
        self.assertEqual(self.ev(), (["FAIL schema.mutation-transcript.%s: %s" % (HOOKS + "/" + n, NOT_REG)
                                      for n in ("other-dir.txt", "other-fifo.txt")] + ["PASS schema.review-report"], 1))

    def test_H3_symlinked_plan_directory_is_refused_whatever_the_spelling(self):
        self.put(self.tmp + "/real/mutations/3b.1.txt", BAD_TRANSCRIPT)
        os.makedirs(os.path.join(self.root, PS))
        os.symlink(os.path.join(self.tmp, "real"), os.path.join(self.root, PS, "2026-11-10-v01-hooks"))
        self.assertEqual(self.ev(), (["FAIL schema.mutation-transcript.%s: is a symlink; directories must be real "
                                      "directories" % (PS + "/2026-11-10-v01-hooks"), "PASS schema.review-report"], 1))

    def test_H5_names_with_spaces_unicode_and_metacharacters_are_not_excluded(self):
        names = ["3b.1 txt", "3b.1.täxt", "3b.1[.]txt", "3b.*.txt", "3b.1.tx?", "*", "[x]"]
        for n in names:
            self.put(HOOKS + "/" + n, BAD_TRANSCRIPT)
        self.put(HOOKS + "/3b.1.txt", BAD_TRANSCRIPT)
        got, code = self.ev()
        self.assertEqual(code, 1)
        self.assertEqual(sorted(got[:-1]), sorted(self.mt(HOOKS + "/" + n) for n in names))
        self.assertEqual(got[-1], "PASS schema.review-report")


CB_BEGIN = "<!-- strict-delivery:begin schema=claude-block/1 version=0.1.0 -->"
CB_END = "<!-- strict-delivery:end -->"
GB_BEGIN = "# strict-delivery:begin schema=gitignore-block/1 version=0.1.0"
GB_END = "# strict-delivery:end"
BASE_LINES = ["PASS schema.kinds", "PASS schema.config"]
SYM = "is a symlink; a file item must be a regular file"
FIFTEEN = ["PASS schema.kinds", "PASS schema.config", "PASS schema.decision", "PASS schema.finding",
           "PASS schema.claim", "PASS schema.request", "PASS schema.streams", "PASS schema.context",
           "PASS schema.status",
           "PASS schema.sync-log", "PASS schema.merged-log", "PASS schema.breakdown", "PASS schema.overview",
           "PASS schema.in-force", "PASS schema.decision-index", "PASS schema.finding-index",
           "PASS schema.mutation-transcript", "PASS schema.review-report",
           "PASS schema.claude-block", "PASS schema.gitignore-block"]  # hand-written, at 3f65424; context,
# mutation-transcript and review-report added by residual batch 1 (R2.1 context producer, R2.3 evidence producer);
# claude-block and gitignore-block added by Rq-4-2 (gates.tools.init, the last producer)


class ManagedBlockGate(GateCase):
    """Task 4a.1 producer 6 (rows GD): ``gate_schema`` and the managed-block, loader-only kinds. A producer module is
    injected in ``sys.modules`` (D7); the schema files are the production ones copied from the working tree."""

    def real_kinds(self, *names):
        for n in names:
            shutil.copy(os.path.join(schema.SCHEMAS_DIR, n + ".yml"), self.sdir)

    def prod(self, *kinds):
        mod = types.ModuleType("tests.fixtures.prod_mb")
        mod.PRODUCES = tuple(kinds)
        patcher = mock.patch.dict(sys.modules, {"tests.fixtures.prod_mb": mod})
        patcher.start()
        self.addCleanup(patcher.stop)
        return ["prod_mb"]

    def test_claude_block_not_checked_before_producer(self):  # GD1, GD16
        self.real_kinds("claude-block", "gitignore-block", "profile", "init-answers")
        self.put("CLAUDE.md", CB_BEGIN + "\nb\n")
        out, code = self.run_g()
        self.assertEqual((out.splitlines(), code), (BASE_LINES, 0))
        self.assertNotIn("claude-block", out)
        self.assertNotIn("profile", out)
        self.assertNotIn("init-answers", out)

    def test_claude_block_checked_once_produced(self):  # GD2
        self.real_kinds("claude-block")
        self.put("CLAUDE.md", "x\n" + CB_BEGIN + "\nb\n")
        out, code = self.run_g(producers=self.prod("claude-block"))
        self.assertEqual(out.splitlines(), BASE_LINES + ["FAIL schema.claude-block.CLAUDE.md: block: no end marker"])
        self.assertEqual(code, 1)
        self.assertNotIn("PASS schema.claude-block", out)

    def test_claude_block_valid_passes(self):  # GD3
        self.real_kinds("claude-block")
        self.put("CLAUDE.md", "x\n" + CB_BEGIN + "\nb\n" + CB_END + "\ny\n")
        self.assertEqual(self.lines(producers=self.prod("claude-block")), (BASE_LINES + ["PASS schema.claude-block"], 0))

    def test_claude_block_no_marker_passes(self):  # GD4, GD5, GD6
        self.real_kinds("claude-block")
        producers = self.prod("claude-block")
        want = (BASE_LINES + ["PASS schema.claude-block"], 0)
        self.assertEqual(self.lines(producers=producers), want)  # GD5: no CLAUDE.md
        self.put("CLAUDE.md", "")
        self.assertEqual(self.lines(producers=producers), want)  # GD6
        self.put("CLAUDE.md", "# Project\ntext\n")
        self.assertEqual(self.lines(producers=producers), want)  # GD4

    def test_claude_block_symlink_fails(self):  # GD7
        self.real_kinds("claude-block")
        self.put("real.md", CB_BEGIN + "\n" + CB_END + "\n")
        os.symlink("real.md", os.path.join(self.root, "CLAUDE.md"))
        out, code = self.lines(producers=self.prod("claude-block"))
        self.assertEqual((out, code), (BASE_LINES + ["FAIL schema.claude-block.CLAUDE.md: " + SYM], 1))

    def test_claude_block_fifo(self):  # GD8: never opened, so never blocks
        self.real_kinds("claude-block")
        os.mkfifo(os.path.join(self.root, "CLAUDE.md"))
        out, code = self.lines(producers=self.prod("claude-block"))
        self.assertEqual((out, code), (BASE_LINES + ["FAIL schema.claude-block.CLAUDE.md: is not a regular file"], 1))

    def test_claude_block_directory(self):  # GD8
        self.real_kinds("claude-block")
        os.mkdir(os.path.join(self.root, "CLAUDE.md"))
        out, code = self.lines(producers=self.prod("claude-block"))
        self.assertEqual((out, code), (BASE_LINES + ["FAIL schema.claude-block.CLAUDE.md: is not a regular file"], 1))

    def test_claude_block_not_utf8(self):  # GD9
        self.real_kinds("claude-block")
        self.put("CLAUDE.md", b"\xff\n")
        out, code = self.lines(producers=self.prod("claude-block"))
        self.assertEqual((out, code), (BASE_LINES + ["FAIL schema.claude-block.CLAUDE.md: CLAUDE.md: not valid UTF-8"], 1))

    def test_claude_block_bom_file(self):  # GD10, VM37
        self.real_kinds("claude-block")
        self.put("CLAUDE.md", b"\xef\xbb\xbf" + (CB_BEGIN + "\n" + CB_END + "\n").encode("utf-8"))
        out, code = self.lines(producers=self.prod("claude-block"))
        self.assertEqual((out, code), (BASE_LINES + ["FAIL schema.claude-block.CLAUDE.md: "
                                                     "block: begin marker malformed: line 1"], 1))

    def test_claude_block_old_version_fails(self):  # GD11
        self.real_kinds("claude-block")
        self.put("CLAUDE.md", CB_BEGIN.replace("claude-block/1", "claude-block/0") + "\n" + CB_END + "\n")
        out, code = self.lines(producers=self.prod("claude-block"))
        self.assertEqual((out, code), (BASE_LINES + [
            "FAIL schema.claude-block.CLAUDE.md: schema: expected claude-block/1, got claude-block/0; "
            "run /strict-delivery:upgrade"], 1))

    def test_both_block_kinds(self):  # GD12, GD14
        self.real_kinds("claude-block", "gitignore-block")
        self.put("CLAUDE.md", CB_BEGIN + "\nb\n" + CB_END + "\n")
        self.put(".gitignore", GB_BEGIN + "\nx\n")
        out, code = self.lines(producers=self.prod("claude-block", "gitignore-block"))
        self.assertEqual((out, code), (BASE_LINES + ["PASS schema.claude-block",
                                                     "FAIL schema.gitignore-block..gitignore: block: no end marker"], 1))
        self.put(".gitignore", GB_BEGIN + "\nx\n" + GB_END + "\n")
        out, code = self.lines(producers=self.prod("claude-block", "gitignore-block"))
        self.assertEqual((out, code), (BASE_LINES + ["PASS schema.claude-block", "PASS schema.gitignore-block"], 0))

    def test_claude_block_schema_missing(self):  # GD13
        out, code = self.lines(producers=self.prod("claude-block"))
        self.assertEqual((out, code), (["FAIL schema.kinds.claude-block: gates/schemas/claude-block.yml: missing",
                                        "PASS schema.config"], 1))

    def test_loader_only_produced_passes(self):  # GD15
        self.real_kinds("profile", "init-answers")
        self.put("profile.yml", "not read\n")
        out, code = self.lines(producers=self.prod("profile", "init-answers"))
        self.assertEqual((out, code), (BASE_LINES + ["PASS schema.profile", "PASS schema.init-answers"], 0))

    def test_new_schema_file_broken(self):  # GD20
        path = os.path.join(self.sdir, "profile.yml")
        with open(path, "w") as fh:
            fh.write("kind: profile\nversion: 1\nformat: yaml\nfiles:\n  - x\nfields:\n  schema:\n    type: str\n")
        out, code = self.lines()
        self.assertEqual((out, code), (["FAIL schema.kinds.profile: %s: files.0: must be a mapping" % path,
                                        "PASS schema.config"], 1))

    def test_this_repos_schema_files_load(self):  # GD17, EX1
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_") and k != "CLAUDE_PROJECT_DIR"}
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        p = subprocess.run([sys.executable, "-m", "gates", "check", "schema", "--root", REPO], cwd=REPO, env=env,
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False)
        self.assertEqual((p.returncode, p.stderr), (0, b""))
        self.assertEqual(p.stdout.decode().splitlines(), FIFTEEN)
        self.assertIn("PASS schema.kinds", p.stdout.decode().splitlines())

    def test_gate_subprocess_managed_block(self):  # GD18: exit code and lines of the CLI, producer declared
        script = os.path.join(self.tmp, "run_gate.py")
        with open(script, "w", encoding="utf-8") as fh:
            fh.write("import sys, types\nsys.path.insert(0, sys.argv[2])\n"
                     "from gates import __main__ as m\nimport gates.producers as p\n"
                     "mod = types.ModuleType('tests.fixtures.prod_mb')\nmod.PRODUCES = ('claude-block',)\n"
                     "sys.modules['tests.fixtures.prod_mb'] = mod\n"
                     "p.PRODUCER_MODULES = ('tests.fixtures.prod_mb',)\n"
                     "sys.exit(m.main(['check', 'schema', '--root', sys.argv[1]]))\n")
        self.put("CLAUDE.md", CB_BEGIN + "\nb\n")
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_") and k != "CLAUDE_PROJECT_DIR"}
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        p = subprocess.run([sys.executable, script, self.root, REPO], cwd=self.tmp, env=env, stdout=subprocess.PIPE,
                           stderr=subprocess.PIPE, check=False)
        self.assertEqual((p.returncode, p.stderr), (1, b""))
        self.assertEqual(p.stdout.decode().splitlines(), BASE_LINES + [
            "FAIL schema.claude-block.CLAUDE.md: block: no end marker"])


if __name__ == "__main__":
    unittest.main()
