"""Task 4e.1 child A1: ``gates.tools.upgrade`` apply side (plan :4853-4859, :4887-4893, :4905-4906).

Every expected text is a literal written from the plan sentence, the domain row (task-4e.1-domain.md Producers 10-11 and the
W-moment cells) or the report row it cites, never read back from upgrade.py. ``apply`` runs through ``upgrade.main`` on
fixture repositories with no remote. The two checks of apply are replaced by ``FakeChecks`` wherever the test is not
about their lines; the rows that are, run the real ``doctor.check`` and ``run_all.check``.
"""
import builtins
import contextlib
import errno
import io
import itertools
import os
import random
import shutil
import socket
import stat
import subprocess
import unittest
from unittest import mock

from gates import gate_decisions, run_all
from gates.lib import config, gitinfo, managed, migrations, schema, yamlsub
from gates.lib.result import Line, Result, run_check
from gates.lib.store import Store
from gates.tools import doctor, githooks, init, upgrade
from tests.helpers import INT_LIMITS, commit_all, git, int_limit, make_repo, minimal_config, root_forms, watched, within
from tests.test_upgrade import (CFG, CLAUDE_MD, CURRENT, DEC_DIR, FOREIGN, GITIGNORE, GI_BODY, HANDOFF, ID_D, NEW, NOTE_FOREIGN,
                                OLD, PV, USAGE, WF, FakeStep, Extras, claude_block, ignore_block, put, read_text, snap, workflow)

OLD_PLAIN = "schema: config/1\nframework_version: 0.0.0\nprofile: strict\n"
STATE = ".strict-delivery/state"
NOT_MANAGED = "exists and is not framework-managed"
ROOT_EUID = hasattr(os, "geteuid") and os.geteuid() == 0
# HE-A (F-20261216-xb4f): the operating system's own text of an error a refusal embeds, never a literal: EACCES (13) and ENOSPC (28)
# are the same number on Linux and macOS, their text is whatever this system gives, so no per-platform map is needed
PERM_DENIED = os.strerror(errno.EACCES)
NO_SPACE = os.strerror(errno.ENOSPC)
CANNOT_READ = "%s: cannot read (" + PERM_DENIED + ")"
CANNOT_WRITE = "%s: cannot write (" + PERM_DENIED + ")"
CANNOT_REMOVE = "%s: cannot remove (" + PERM_DENIED + ")"


def dec_text(status, tag="decision/1", did=ID_D, landed="CLAUDE.md", extra=""):
    """A decision record written by hand in the form ``yamlsub.emit`` writes (the tag aside, a migration keeps it)."""
    text = ("schema: %s\nid: %s\nstatus: %s\nclass: scope\nquestion: Keep X?\noptions:\n  - label: yes\n    cost: none\n"
            "  - label: no\n    cost: some\nasked_at: a1b2c3d\nasked_by: agent\ntopics:\n  - ids\napplies_to:\n  - src/*\n"
            "checked_against: []\neffect: lasting\n" % (tag, did, status))
    if status == "answered":
        text += "answer: Yes\nanswered_at:\n  at: b2c3d4e\n  by: who@example.invalid\nrule: Keep X.\nlanded_in:\n  - %s\n" % landed
    if status == "withdrawn":
        text += "withdrawn:\n  at: a1b2c3d\n  by: who@example.invalid\n  reason: asked twice\n"
    return text + extra


def dec_path(did=ID_D, directory=DEC_DIR):
    return "%s/%s.yml" % (directory, did)


HAND_HEAD = (  # a valid handoff/1 front matter (gates/schemas/handoff.yml, D: MG14: the migrated row is validated), tag handoff/1
    "---\nschema: handoff/1\nplan: docs/strict-delivery/plans/x.md\nspec:\n  - docs/strict-delivery/specs/s.md\n"
    "branch: block/p1\nhead: abcdef1\nbase: 0123456789abcdef0123456789abcdef01234567\n"
    "ledger: .strict-delivery/state/plans/x/ledger.md\n"
    'resume: "Resume strict-delivery plan docs/strict-delivery/plans/x.md at P1.3; branch block/p1; head abcdef1; '
    'open questions: none."\n'
    "block: P1\nnext_task: P1.3\nfindings_in_flight: []\nopen_decisions: []\nrulings: 0\ngrant: null\nlive_subagents: []\n"
    "role: controller\nbudget:\n  tokens: 300000\n  minutes: 150\nworktrees:\n  - path: .\n    branch: block/p1\n"
    '    head: abcdef1\n    porcelain: ""\nskills:\n  - strict-delivery\nledger_from: 3\nbatch_cut: null\nquestions: []\n'
    "---\n")


def hand_text(body="body\n", tag="handoff/1"):
    """The handoff record ``HAND_HEAD`` and ``body``, with the tag ``tag`` (a migration changes the tag and keeps the rest)."""
    return HAND_HEAD.replace("schema: handoff/1", "schema: " + tag, 1) + body


class FakeChecks:
    """``doctor.check`` and ``run_all.check`` replaced: call n of each returns the n-th run of its list, ``(status, id,
    reason)`` triples (the last run repeats). ``calls`` lists ``(name, args)``; ``on_call(name, n)`` runs inside each call
    (a test changes the tree there: after the plan, before the first write, or after the last)."""

    def __init__(self, doctor_runs=None, run_all_runs=None, on_call=None, raises=None):
        self.runs = {"doctor": doctor_runs or [[("PASS", "doctor.ok", "")]],
                     "run_all": run_all_runs or [[("PASS", "run_all.ok", "")]]}
        self.calls, self.on_call, self.raises = [], on_call, raises or {}

    def _make(self, name):
        def check(args):
            n = sum(1 for c in self.calls if c[0] == name)
            self.calls.append((name, list(args)))
            if self.on_call is not None:
                self.on_call(name, n)
            if (name, n) in self.raises:
                raise self.raises[(name, n)]
            runs = self.runs[name]
            return Result(name, [Line(*t) for t in runs[min(n, len(runs) - 1)]])
        return check

    def __enter__(self):
        self.stack = contextlib.ExitStack()
        self.stack.enter_context(mock.patch.object(doctor, "check", side_effect=self._make("doctor")))
        self.stack.enter_context(mock.patch.object(run_all, "check", side_effect=self._make("run_all")))
        return self

    def __exit__(self, *exc):
        self.stack.close()


class Apply(Extras):
    def apply(self, *flags, root=None):
        return self.run_main("apply", "--root", root or self.r, *flags)

    def old_repo(self, name, cfg=OLD):
        """A repository with the old config ``cfg`` committed (plan: one config write), both blocks current."""
        top = self.fresh(name)
        put(os.path.join(top, CFG), cfg)
        commit_all(top, "old config")
        return top

    def hooks(self, top):
        return os.path.join(os.path.realpath(top), ".git", "hooks")

    def put_shims(self, top, names=("pre-commit", "pre-push")):
        for n in names:
            path = os.path.join(self.hooks(top), n)
            put(path, githooks.shim(n, githooks.framework_dir()))
            os.chmod(path, 0o755)

    def read(self, top, rel):
        return read_text(os.path.join(top, rel))

    def read_bytes(self, path):
        with open(path, "rb") as fh:
            return fh.read()

    def no_write(self, top, rel):
        """``rel`` is read-only for the test (a directory without a write bit), restored for the clean-up."""
        if ROOT_EUID:
            self.skipTest("root ignores the write bit")
        path = os.path.join(top, rel)
        os.chmod(path, 0o555)
        self.addCleanup(os.chmod, path, 0o755)


class TestMigrates(Apply):
    """Row MG1: an old fixture per registered migration, then apply, then the gates (plan :4897, :4911; F-1)."""

    def run_all_rc(self, top):
        with contextlib.redirect_stdout(io.StringIO()):
            return run_all.main(["--root", top])

    def test_upgrade_migrates_old_fixture(self):  # the plan's name; spec §15
        for name, cfg, tail in (("config/1 with comments", OLD, NEW), ("config/1 without comments", OLD_PLAIN, CURRENT)):
            with self.subTest(fixture=name):
                top = self.old_repo("cfg-" + str(len(cfg)), cfg)
                code, out, err = self.apply(root=top)
                self.assertEqual((code, err), (0, ""), out)
                self.assertNotIn("newly failing:", out)
                self.assertEqual(self.read(top, CFG), tail)
                self.assertEqual(self.read(top, CFG).splitlines()[1] == "# my comment", cfg is OLD)
                self.assertEqual(self.run_all_rc(top), 0)
        top = self.fresh("decs")
        put(os.path.join(top, CLAUDE_MD), claude_block() + "Decision DEC-20261111-a333 is landed here.\n")
        olds = {}
        for i, status in enumerate(("open", "answered", "withdrawn")):
            did = "DEC-20261111-a%d%d%d" % ((i + 2,) * 3)
            olds[did] = dec_text(status, did=did)
            put(os.path.join(top, dec_path(did)), olds[did])
        base = commit_all(top, "decision/1 records")
        control = gate_decisions.check(["--root=" + top, "--base=" + base])
        self.assertFalse(control.ok())  # decision/1 under a decision/2 plugin: the gate asks for the upgrade
        code, out, err = self.apply(root=top)
        self.assertEqual((code, err), (0, ""), out)
        self.assertNotIn("newly failing:", out)
        for did, old in olds.items():
            self.assertEqual(yamlsub.load(os.path.join(top, dec_path(did)), "x")["schema"],
                             "decision/%d" % migrations.current_version("decision"))
            self.assertEqual(self.read(top, dec_path(did)), old.replace("schema: decision/1", "schema: decision/2", 1))
        got = gate_decisions.check(["--root=" + top, "--base=" + base])
        self.assertTrue(got.ok(), [(ln.id, ln.reason) for ln in got.lines if ln.status == "FAIL"])
        self.assertEqual(self.run_all_rc(top), 0)


class TestConflictsAndChecks(Apply):
    """Rows AP1 (conflicts), AP2 and AP3 (when the checks run), AP25 (a check raises), AP26-AP27 (re-plan, cwd)."""

    def test_apply_conflicts_write_nothing(self):  # AP1, Q11 (a)
        top = self.old_repo("conf")
        put(os.path.join(top, WF), FOREIGN)
        put(os.path.join(self.hooks(top), "pre-commit"), b"#!/bin/sh\necho mine\n")
        before = snap(top)
        with FakeChecks() as fc:
            got = self.apply("--ci", "yes", "--hooks", "yes", root=top)
        self.assertEqual(got, (1, "FAIL upgrade.conflict: %s: %s\nFAIL upgrade.conflict: githooks.pre-commit: foreign\n"
                               % (WF, NOT_MANAGED), ""))
        self.assertEqual(fc.calls, [])  # no check runs on a conflict
        self.assertEqual(snap(top), before)

    def test_apply_checks_before_and_after(self):  # AP2: once before the first write, once after the last
        top = self.old_repo("chk")
        seen = []
        with FakeChecks(on_call=lambda name, n: seen.append((name, n, read_text(os.path.join(top, CFG))))) as fc:
            code, out, err = self.apply(root=top)
        real = "--root=" + os.path.realpath(top)
        self.assertEqual(fc.calls, [("doctor", [real]), ("run_all", [real]), ("doctor", [real]), ("run_all", [real])])
        self.assertEqual(seen, [("doctor", 0, OLD), ("run_all", 0, OLD), ("doctor", 1, NEW), ("run_all", 1, NEW)])
        self.assertEqual((code, err), (0, ""))

    def test_apply_checks_raise(self):  # AP25: run_check turns each into one input FAIL line; a BaseException propagates
        def boom(exc):
            def check(args):
                raise exc
            return check
        for exc in (upgrade.GateError("boom"), ValueError("bad"), OSError(errno.EIO, "io"), KeyError("k")):
            text = run_check("doctor", boom(exc), []).lines[0].reason  # the one line result.run_check makes of it
            self.assertTrue(text.startswith("boom" if type(exc) is upgrade.GateError else type(exc).__name__ + ": "), text)
            with self.subTest(exc=type(exc).__name__):
                top = self.old_repo("raise-" + type(exc).__name__)
                with FakeChecks(raises={("doctor", 1): exc}):  # only the after-run raises: the line is new
                    code, out, err = self.apply(root=top)
                self.assertEqual((code, err), (1, ""))
                self.assertTrue(out.endswith("newly failing:\nFAIL doctor.input: %s\n" % text), out)
                before = self.old_repo("raise2-" + type(exc).__name__)
                with FakeChecks(raises={("doctor", 0): exc, ("doctor", 1): exc}):  # FAIL before and after: not listed
                    self.assertEqual(self.apply(root=before)[0], 0)
        top = self.old_repo("interrupt")
        with FakeChecks(raises={("run_all", 1): KeyboardInterrupt()}):
            with self.assertRaises(KeyboardInterrupt):
                self.apply(root=top)

    def test_apply_config_row_without_old_text_is_created(self):  # P3 (F-20261215-pa5t): UpgradePlan docstring, `old` None = the file was absent at the first read
        top = self.fresh("cfg-none")
        os.unlink(os.path.join(top, CFG))
        commit_all(top, "no config")
        pl = upgrade.UpgradePlan(writes=((CFG, None, "x: 1\n"),))
        with FakeChecks() as fc, mock.patch.object(upgrade, "_plan_at", return_value=pl):  # main plans through _plan_at (qft5)
            got = self.apply(root=top)
        self.assertEqual(got, (0, "untracked: %s\n" % CFG, ""))
        self.assertEqual(self.read(top, CFG), "x: 1\n")
        self.assertEqual([c[0] for c in fc.calls], ["doctor", "run_all", "doctor", "run_all"])

    def test_apply_replans_and_cwd_unchanged(self):  # AP26, AP27
        top = self.old_repo("replan")
        self.assertEqual(self.plan(root=top)[0], 0)
        put(os.path.join(top, CFG), NEW)  # someone upgraded the config after the plan was printed
        cwd = os.getcwd()
        with FakeChecks() as fc:
            self.assertEqual(self.apply(root=top), (0, "no changes\n", ""))
        self.assertEqual((fc.calls, os.getcwd()), ([], cwd))

    def test_apply_root_forms(self):  # RT1 on apply (F-20261215-3n3u): main normalises the root, the writes and the checks see the real path
        for name, label in (("top/", "slash"), ("link", "link"), ("link/", "linkslash"), ("relative", "rel")):
            with self.subTest(form=name):
                top = self.old_repo("rf-" + label)
                self.assertEqual(top, os.path.realpath(top))  # the oracle: the real path is the repository's own spelling
                around = os.path.join(self.tmp, "rfx-" + label)
                os.mkdir(around)
                forms = {n: (p, v) for n, p, v in root_forms(around, top)}
                base = os.path.dirname(forms["link"][0])  # the directory that holds the link, the worktree and the other forms
                before = snap(base)
                cwd = os.getcwd()
                try:
                    if name == "relative":
                        os.chdir(os.path.dirname(top))  # the form is the repository's name, from its parent
                        root = os.path.basename(top)
                    else:
                        root, verdict = forms[name]
                        self.assertEqual(verdict, "ok")  # a form the root check accepts
                    with FakeChecks() as fc:
                        code, out, err = self.apply(root=root)
                finally:
                    os.chdir(cwd)
                self.assertEqual((code, err), (0, ""), out)
                self.assertEqual(self.read(top, CFG), NEW)  # the write landed in the real repository
                want = "--root=" + top
                self.assertEqual(fc.calls, [("doctor", [want]), ("run_all", [want]), ("doctor", [want]), ("run_all", [want])])
                self.assertEqual(snap(base), before)  # nothing written through the link name, the worktree or the other forms
                self.assertTrue(os.path.islink(forms["link"][0]))
                self.assertEqual(os.readlink(forms["link"][0]), top)

    def test_apply_exit_codes(self):  # AP14
        code, out, err = self.run_main("apply")
        self.assertEqual((code, out, err), (2, "", USAGE))
        code, out, err = self.run_main("apply", "--root", os.path.join(self.tmp, "nowhere"))
        self.assertEqual((code, err), (1, ""))
        self.assertTrue(out.startswith("FAIL upgrade.input: "), out)


class TestNewlyFailing(Apply):
    """Rows AP2, AP7-AP13 (newly failing)."""

    def cell(self, before, after, tail, code):
        top = self.old_repo("nf-%d" % id(after))
        with FakeChecks(doctor_runs=before + after):  # run 0 is the before-run, run 1 the after-run
            got = self.apply(root=top)
        self.assertEqual((got[0], got[2]), (code, ""))
        self.assertTrue(got[1].endswith(tail), got[1])
        self.assertEqual(got[1].count("newly failing:"), 1 if tail else 0, got[1])
        return got[1]

    def test_newly_failing_cells(self):
        P, F = "PASS", "FAIL"
        cells = (
            ("none", [[(P, "decisions.schema", "")]], [[(P, "decisions.schema", "")]], "", 0),
            ("PASS before, FAIL after", [[(P, "decisions.schema", "")]], [[(F, "decisions.schema", "r")]],
             "newly failing:\nFAIL decisions.schema: r\n", 1),
            ("FAIL before and after", [[(F, "decisions.schema", "r")]], [[(F, "decisions.schema", "r")]], "", 0),
            ("reason changes between runs", [[(F, "decisions.schema", "r1")]], [[(F, "decisions.schema", "r2")]], "", 0),
            ("absent before", [[(P, "doctor.ok", "")]], [[(P, "doctor.ok", ""), (F, "decisions.store", "r")]],
             "newly failing:\nFAIL decisions.store: r\n", 1),
            ("PASS before, absent after", [[(P, "decisions.schema", "")]], [[(P, "doctor.ok", "")]], "", 0),
            ("id repeats, one FAIL before", [[(P, "x.a", ""), (F, "x.a", "r1")]], [[(F, "x.a", "r2")]], "", 0),
            ("id repeats after, PASS before", [[(P, "x.a", "")]], [[(P, "x.a", ""), (F, "x.a", "r2")]],
             "newly failing:\nFAIL x.a: r2\n", 1),
            ("after-run order, doctor first", [[(P, "a.ok", "")]], [[(F, "doctor.z", "1"), (F, "doctor.a", "2")]],
             "newly failing:\nFAIL doctor.z: 1\nFAIL doctor.a: 2\n", 1))
        for name, before, after, tail, code in cells:
            with self.subTest(cell=name):
                self.cell(before, after, tail, code)
        out = self.cell([[(P, "doctor.ok", "")]], [[(F, "doctor.x", "a\nb")]], "newly failing:\nFAIL doctor.x: a\\nb\n", 1)
        self.assertNotIn("a\nb", out)  # AP13: each line goes through format_lines (safe_text)

    def test_newly_failing_listed(self):  # the plan's name, Q13 (a): an old config gives only the input lines before
        top = self.old_repo("nfl")
        put(os.path.join(top, dec_path()), dec_text("answered", tag="decision/2", landed="docs/nope.md"))
        commit_all(top, "answered, landed file missing")
        code, out, err = self.apply(root=top)
        self.assertTrue("newly failing:\nFAIL decisions." in out and code == 1, out)
        self.assertEqual(err, "")
        self.assertIn("FAIL decisions.landed", out)
        self.assertNotIn("FAIL doctor.input", out)

    def test_newly_failing_before_and_after_not_listed(self):  # AP9 with the real checks
        top = self.fresh("nfba")
        put(os.path.join(top, dec_path()), dec_text("answered", tag="decision/2", landed="docs/nope.md"))
        put(os.path.join(top, CLAUDE_MD), claude_block("0.0.9"))
        commit_all(top, "answered, landed file missing; old block")
        code, out, err = self.apply(root=top)
        self.assertEqual((code, err), (0, ""))
        self.assertNotIn("newly failing:", out)
        self.assertIn("-<!-- strict-delivery:begin schema=claude-block/1 version=0.0.9 -->", out)


PF_CLAIM = ("schema: claim/1\ndocument: docs/a.md\nclaims:\n  - id: C-20261111-abcd\n    text: t\n    cites:\n"
            "      - path: docs/b.md\n        blob: %s\n    direct: d\n    contradiction: c\n    by: x\n")
PF_CLAIM_PATH = ".strict-delivery/state/claims/docs--a.yml"
PF_ZERO_BLOB = "0" * 40
PF_STALE_ID = "claims.stale.C-20261111-abcd"
PF_CITE_ID = "cites.line.docs/b.md:3"
PF_LIGHT = ("schema.", "register.", "decisions.", "run_all.version")  # run_all.PROFILE_GATES["light"], then the version line
PF_DROPPED = ("claims.", "cites.", "evidence.", "index.")  # the gates strict has and light has not


class TestProfileChangeGateList(Apply):
    """Row PF11 (D:232): ``run_all.check`` after the write runs the new profile's gate list; ``doctor.check`` is stubbed (CD10)."""

    def repo(self, name, profile, claims_defect, cites_defect):
        """Two docs, a claim file citing ``docs/b.md`` and the config at the profile, committed. The claim's blob is the
        wrong one with ``claims_defect`` (``claims.stale``); ``docs/b.md`` cites ``docs/a.md:99`` (a file of 2 lines) with
        ``cites_defect`` (``cites.line``). A scratch run of ``run_all.check`` showed that neither defect makes a ``schema.*`` line FAIL."""
        top = self.fresh(name)
        put(os.path.join(top, "docs/a.md"), "# A\nline two\n")
        put(os.path.join(top, "docs/b.md"), "# B\n\nSee `docs/a.md:%d`.\n" % (99 if cites_defect else 2))
        blob = PF_ZERO_BLOB if claims_defect else git(top, "hash-object", os.path.join(top, "docs", "b.md"))
        put(os.path.join(top, PF_CLAIM_PATH), PF_CLAIM % blob)
        put(os.path.join(top, CFG), "schema: config/2\nframework_version: 0.1.0\nprofile: %s\n" % profile)
        commit_all(top, "claims and cites, " + profile)
        return top, git(top, "hash-object", os.path.join(top, "docs", "b.md"))

    def run_profile(self, top, profile):
        """``(code, out, err), runs``: apply ``--profile <profile>``, and each ``run_all.check`` run as ``[(status, id)]``."""
        runs, real = [], run_all.check

        def record(args):
            res = real(args)
            runs.append([(ln.status, ln.id) for ln in res.lines])
            return res
        stub = Result("doctor", [Line("PASS", "doctor.ok", "")])
        with mock.patch.object(doctor, "check", return_value=stub), mock.patch.object(run_all, "check", side_effect=record):
            return self.apply("--profile", profile, root=top), runs

    def test_upgrade_profile_change_gate_list(self):
        # PF11-a, PF11-c: strict to light, claims and cites FAIL before
        top, blob = self.repo("pf-a", "strict", True, True)
        (code, out, err), runs = self.run_profile(top, "light")
        self.assertEqual((code, err), (0, ""), out)
        self.assertNotIn("newly failing:", out)
        before, after = runs
        self.assertIn(("FAIL", PF_STALE_ID), before)
        self.assertIn(("FAIL", PF_CITE_ID), before)
        self.assertEqual([i for s, i in before if s == "FAIL"], [PF_STALE_ID, PF_CITE_ID])  # the only two lines that FAIL
        self.assertTrue(all(i.startswith(PF_LIGHT) for s, i in after), after)  # PF11-c: the light list only
        self.assertFalse([i for s, i in after if i.startswith(PF_DROPPED)], after)
        self.assertEqual([s for s, i in after if s != "PASS"], [])
        # PF11-b: strict to light, claims and cites PASS before
        top, blob = self.repo("pf-b", "strict", False, False)
        (code, out, err), runs = self.run_profile(top, "light")
        self.assertEqual((code, err), (0, ""), out)
        self.assertNotIn("newly failing:", out)
        before, after = runs
        self.assertIn(("PASS", "claims.stale"), before)
        self.assertIn(("PASS", "cites.line"), before)
        self.assertEqual([s for s, i in before if s != "PASS"], [])
        self.assertFalse([i for s, i in after if i.startswith(PF_DROPPED)], after)
        # PF11-d: light to strict, a stale claim: absent before, FAIL after
        top, blob = self.repo("pf-d", "light", True, False)
        (code, out, err), runs = self.run_profile(top, "strict")
        before, after = runs
        self.assertFalse([i for s, i in before if i.startswith(PF_DROPPED)], before)
        self.assertIn(("FAIL", PF_STALE_ID), after)
        self.assertEqual(code, 1)
        self.assertEqual(err, "")
        self.assertTrue(out.endswith("newly failing:\nFAIL %s: cites.0: docs/b.md has blob %s; the claim records %s\n"
                                     % (PF_STALE_ID, blob, PF_ZERO_BLOB)), out)
        self.assertEqual(out.count("newly failing:"), 1)


class TestDiff(Apply):
    """Row AP3: the git diff of the paths apply wrote (Q12 (a), OQ-R10 (a)), then the untracked names."""

    def test_apply_diff_tracked_and_untracked(self):
        top = self.old_repo("diff")
        put(os.path.join(top, "README.md"), "mine\n")  # an edit of the owner's: never shown
        put(os.path.join(top, GITIGNORE), "plain\n" + ignore_block())
        with FakeChecks():
            code, out, err = self.apply("--ci", "yes", root=top)
        self.assertEqual((code, err), (0, ""))
        lines = out.split("\n")
        head = ("diff --git a/%s b/%s" % (CFG, CFG))
        self.assertEqual(lines[0], head)
        self.assertRegex(lines[1], r"^index [0-9a-f]+\.\.[0-9a-f]+ 100644$")
        want = ("--- a/%s\n+++ b/%s\n@@ -1,4 +1,4 @@\n-schema: config/1\n+schema: config/2\n # my comment\n"
                "-framework_version: 0.0.0\n+framework_version: 0.1.0\n profile: strict\n" % (CFG, CFG))
        self.assertTrue(out.split("\n", 2)[2].startswith(want), out)
        self.assertTrue(out.endswith("untracked: %s\n" % WF), out)  # the new workflow has no diff, only its name
        self.assertNotIn("README.md", out)
        self.assertNotIn("+++ b/" + WF, out)

    def test_apply_diff_deletion_of_tracked_workflow(self):
        top = self.fresh("difdel")
        put(os.path.join(top, WF), workflow("v0.1.0"))
        commit_all(top, "wf")
        with FakeChecks():
            code, out, err = self.apply("--ci", "no", root=top)
        self.assertEqual((code, err), (0, ""))
        self.assertIn("deleted file mode 100644", out)
        self.assertIn("--- a/%s\n+++ /dev/null\n" % WF, out)
        self.assertNotIn("untracked:", out)

    def test_apply_diff_literal_pathspecs(self):  # OQ-R10 (a): a path with pathspec magic names itself only
        for directory, other in (("a*b", "axb"), ("x[1]", "x1"), ("w?", "wz")):
            with self.subTest(directory=directory):
                top = os.path.join(self.tmp, "lit-%d" % len(directory) + other)
                os.mkdir(top)
                make_repo(top, dict(minimal_config(), framework_version=PV, paths={"plan_state": directory}))
                self.blocks(top)
                put(os.path.join(top, directory, "p1", "handoff.md"), hand_text())
                put(os.path.join(top, other, "p1", "handoff.md"), "same\n")
                commit_all(top, "paths")
                put(os.path.join(top, other, "p1", "handoff.md"), "edited by the owner\n")
                with FakeStep("handoff", 1), FakeChecks():
                    code, out, err = self.apply(root=top)
                self.assertEqual((code, err), (0, ""), out)
                self.assertIn("-schema: handoff/1\n+schema: handoff/2\n", out)
                self.assertNotIn("edited by the owner", out)  # a glob reading would show the sibling
                self.assertNotIn("diff --git a/%s/" % other, out)

    def test_apply_hooks_only_runs_no_git_diff(self):  # a shim lies outside the work tree: no pathspec, so no diff at all
        top = self.fresh("hookonly")
        put(os.path.join(top, "README.md"), "mine\n")
        calls = []
        real = gitinfo._run

        def spy(root, name, *a, **k):
            calls.append(name)
            return real(root, name, *a, **k)
        with FakeChecks(), mock.patch.object(gitinfo, "_run", side_effect=spy):
            self.assertEqual(self.apply("--hooks", "yes", root=top), (0, "", ""))
        self.assertNotIn("diff", calls)
        self.assertNotIn("ls-files", calls)
        for n in ("pre-commit", "pre-push"):
            with open(os.path.join(self.hooks(top), n), "rb") as fh:
                self.assertEqual(fh.read(), githooks.shim(n, githooks.framework_dir()))

    def test_apply_diff_failure_is_a_line_and_exit_1(self):
        top = self.old_repo("diffail")
        real = gitinfo._run

        def boom(root, name, *a, **k):
            if name == "diff":
                raise upgrade.GateError("git diff failed (exit 128)")
            return real(root, name, *a, **k)
        with FakeChecks(), mock.patch.object(gitinfo, "_run", side_effect=boom):
            self.assertEqual(self.apply(root=top), (1, "FAIL upgrade.diff: git diff failed (exit 128)\n", ""))
        self.assertEqual(self.read(top, CFG), NEW)  # the writes stand


class TestNever(Apply):
    """Rows AP4 (never commits, never touches settings), AP15, AP16, AP24, AP19."""

    def state(self, top):
        return (git(top, "rev-parse", "HEAD"), git(top, "ls-files", "-s"), git(top, "for-each-ref"), git(top, "stash", "list"))

    def test_apply_never_commits_or_touches_settings(self):
        settings = ".claude/settings.json"
        for name, make in (("absent", lambda p: None), ("valid", lambda p: put(p, '{"a": 1}\n')),
                           ("invalid", lambda p: put(p, "{not json")),
                           ("symlink", lambda p: (os.makedirs(os.path.dirname(p)), os.symlink(os.path.join(self.tmp, "out.json"), p)))):
            with self.subTest(settings=name):
                top = self.fresh("set-" + name)
                put(os.path.join(self.tmp, "out.json"), "{}\n")
                make(os.path.join(top, settings))
                put(os.path.join(top, CFG), OLD)
                commit_all(top, "x")
                path = os.path.join(top, settings)
                shot = lambda: (os.path.lexists(path) and os.lstat(path)[:9] + (os.lstat(path).st_mtime_ns,),  # noqa: E731
                                os.path.islink(path) and os.readlink(path))
                before, state, fw = shot(), self.state(top), snap(self.fw)
                outside = read_text(os.path.join(self.tmp, "out.json"))
                with FakeChecks():
                    self.assertEqual(self.apply(root=top)[0], 0)
                self.assertEqual((shot(), self.state(top), snap(self.fw)), (before, state, fw))
                self.assertEqual(read_text(os.path.join(self.tmp, "out.json")), outside)
                self.assertEqual(self.read(top, CFG), NEW)  # and the upgrade itself happened


class TestWriteOrder(Apply):
    """Rows AP4 (write order, CD10) and AP5 (the written files are exactly the planned ones), AP19 (no temp file)."""

    def spy(self, calls):
        stack = contextlib.ExitStack()
        for obj, name, label, pick in ((Store, "replace", "replace", lambda a: a[1]["id"]),  # autospec: a[0] is the Store
                                       (managed, "overwrite", "overwrite", lambda a: a[1]),
                                       (managed, "apply", "apply", lambda a: a[1][0][0]),
                                       (managed, "remove", "remove", lambda a: a[1]),
                                       (githooks, "install", "install", lambda a: "")):
            real = getattr(obj, name)

            def make(real=real, label=label, pick=pick):
                def f(*a, **k):
                    calls.append((label, pick(a)))
                    return real(*a, **k)
                return f
            stack.enter_context(mock.patch.object(obj, name, autospec=True, side_effect=make()))
        return stack

    def files(self, top):
        return {r[0]: r[3] for r in snap(top) if stat.S_ISREG(r[1]) and (not r[0].startswith(".git/") or r[0].startswith(".git/hooks/"))}

    def test_apply_write_order_and_exactly_planned_paths(self):
        top = self.fresh("order")
        put(os.path.join(top, CFG), OLD)
        put(os.path.join(top, dec_path()), dec_text("open"))
        put(os.path.join(top, dec_path("DEC-20261111-bbbb")), dec_text("open", did="DEC-20261111-bbbb"))
        put(os.path.join(top, CLAUDE_MD), claude_block("0.0.9"))
        put(os.path.join(top, GITIGNORE), ignore_block("0.0.9"))
        put(os.path.join(top, WF), workflow("v0.0.9"))
        commit_all(top, "everything old")
        before, calls = self.files(top), []
        with FakeChecks(), self.spy(calls):
            code, out, err = self.apply("--hooks", "yes", root=top)
        self.assertEqual((code, err), (0, ""), out)
        self.assertEqual(calls, [("replace", ID_D), ("replace", "DEC-20261111-bbbb"), ("overwrite", CFG),
                                 ("overwrite", CLAUDE_MD), ("overwrite", GITIGNORE), ("overwrite", WF), ("install", "")])
        after = self.files(top)
        changed = {p for p in set(before) | set(after) if before.get(p) != after.get(p)}
        self.assertEqual(changed, {dec_path(), dec_path("DEC-20261111-bbbb"), CFG, CLAUDE_MD, GITIGNORE, WF,
                                   ".git/hooks/pre-commit", ".git/hooks/pre-push"})
        self.assertEqual(self.read(top, CFG), NEW)
        self.assertEqual(self.read(top, CLAUDE_MD), claude_block())
        self.assertEqual(self.read(top, GITIGNORE), ignore_block())
        self.assertEqual(self.read(top, WF), workflow("v0.1.0"))
        left = [n for dp, _, fns in os.walk(top) for n in fns if n.startswith((".sd-managed-", ".sd-hook-")) or n.endswith(".tmp")]
        self.assertEqual(left, [])
        self.assertEqual(self.run_main("apply", "--root", top, "--hooks", "yes"), (0, "no changes\n", ""))

    def test_apply_empty_block_files_are_overwritten_absent_ones_applied(self):  # E8 and E7's writer (F-20261215-jrbh, R39-1, CD5 (a))
        for state, writer in (("empty", "overwrite"), ("absent", "apply")):
            with self.subTest(state=state):
                top = self.fresh("order-" + state)
                for rel in (CLAUDE_MD, GITIGNORE):
                    if state == "empty":
                        put(os.path.join(top, rel), "")
                    else:
                        os.unlink(os.path.join(top, rel))
                commit_all(top, state + " block files")
                calls = []
                with FakeChecks(), self.spy(calls):
                    code, out, err = self.apply(root=top)
                self.assertEqual((code, err), (0, ""), out)
                self.assertEqual(calls, [(writer, CLAUDE_MD), (writer, GITIGNORE)])

    def test_apply_removals_come_after_writes(self):
        top = self.old_repo("remove-order")
        put(os.path.join(top, WF), workflow("v0.1.0"))
        commit_all(top, "wf")
        self.put_shims(top)
        calls = []
        with FakeChecks(), self.spy(calls):
            code, out, err = self.apply("--ci", "no", "--hooks", "no", root=top)
        self.assertEqual((code, err), (0, ""), out)
        self.assertEqual(calls, [("overwrite", CFG), ("remove", WF), ("remove", "pre-commit"), ("remove", "pre-push")])
        self.assertFalse(os.path.exists(os.path.join(top, WF)))
        self.assertEqual(os.listdir(self.hooks(top)).count("pre-commit"), 0)

    def test_apply_interrupt_leaves_no_temp_file(self):  # AP18: a KeyboardInterrupt in the replace propagates, no temp stays
        top = self.old_repo("intr")
        with FakeChecks(), mock.patch.object(os, "replace", side_effect=KeyboardInterrupt):
            with self.assertRaises(KeyboardInterrupt):
                self.apply(root=top)
        self.assertEqual(self.read(top, CFG), OLD)
        left = [n for n in os.listdir(os.path.join(top, ".strict-delivery")) if n.startswith(".sd-managed-")]
        self.assertEqual(left, [])


class TestWriteFailure(Apply):
    """Row AP5 (CD12): ``FAIL upgrade.write: ...``, ``written: <paths so far>``, exit 1, no after-run, no rollback."""

    def check(self, top, flags, text, written, calls=1):
        with FakeChecks() as fc:
            got = self.apply(*flags, root=top)
        self.assertEqual(got, (1, "FAIL upgrade.write: %s\nwritten: %s\n" % (text, written), ""))
        self.assertEqual([c[0] for c in fc.calls], ["doctor", "run_all"] * calls)  # the before-run only

    def test_apply_write_failure_overwrite_present_target_in_a_read_only_directory(self):
        # C89 decision 3: check_overwrite gives None for a 0o555 directory, overwrite then raises
        top = self.old_repo("wf-over")
        put(os.path.join(top, dec_path()), dec_text("open"))
        commit_all(top, "dec")
        self.assertIsNone(managed.check_overwrite(top, CFG, OLD))
        self.no_write(top, ".strict-delivery")
        self.check(top, (), CANNOT_WRITE %CFG, dec_path())
        self.assertEqual(self.read(top, dec_path()), dec_text("open", tag="decision/2"))  # no rollback of the record
        self.assertEqual(self.read(top, CFG), OLD)

    def test_apply_write_failure_lists_two_written_paths(self):  # W1 (F-20261215-vxu4): the joiner of `written: <p1>, <p2>`, in _write_plan's order
        top = self.old_repo("wf-two")
        second = "DEC-20261111-bbbb"
        put(os.path.join(top, dec_path()), dec_text("open"))
        put(os.path.join(top, dec_path(second)), dec_text("open", did=second))
        commit_all(top, "two decisions")
        self.no_write(top, ".strict-delivery")
        self.check(top, (), CANNOT_WRITE %CFG,
                   ".strict-delivery/state/decisions/DEC-20261111-abcd.yml, .strict-delivery/state/decisions/DEC-20261111-bbbb.yml")
        self.assertEqual(self.read(top, CFG), OLD)  # the config was not reached

    def test_apply_write_failure_remove(self):
        top = self.old_repo("wf-rm")
        put(os.path.join(top, WF), workflow("v0.1.0"))
        commit_all(top, "wf")
        self.no_write(top, ".github/workflows")
        self.check(top, ("--ci", "no"), CANNOT_REMOVE % WF, CFG)

    def test_apply_write_failure_store_replace(self):
        top = self.old_repo("wf-store")
        put(os.path.join(top, dec_path()), dec_text("open"))
        commit_all(top, "dec")
        self.no_write(top, DEC_DIR)
        self.check(top, (), CANNOT_WRITE %dec_path(), "nothing")
        self.assertEqual(self.read(top, CFG), OLD)  # the config was not reached

    def test_apply_write_failure_managed_apply_new_workflow(self):
        top = self.fresh("wf-apply")
        os.makedirs(os.path.join(top, ".github"))
        self.no_write(top, ".github")
        self.check(top, ("--ci", "yes"), CANNOT_WRITE %WF, "nothing")

    def test_apply_write_failure_githooks_install(self):
        top = self.fresh("wf-hooks")
        self.no_write(top, ".git/hooks")
        hooks = self.hooks(top)
        self.check(top, ("--hooks", "yes"), CANNOT_WRITE % (hooks + "/pre-commit"), "nothing")

    def test_apply_write_failure_second_shim_lists_the_first(self):
        top = self.fresh("wf-hooks2")
        real = githooks._write

        def second_fails(path, data):
            if path.endswith("pre-push"):
                raise OSError(errno.ENOSPC, NO_SPACE)
            return real(path, data)
        hooks = self.hooks(top)
        with mock.patch.object(githooks, "_write", side_effect=second_fails):
            self.check(top, ("--hooks", "yes"), "%s/pre-push: cannot write (%s)" % (hooks, NO_SPACE), hooks + "/pre-commit")

    def test_apply_write_failure_current_shim_rewritten_by_install(self):  # install rewrites a shim that is already current
        top = self.fresh("wf-hooks3")
        self.put_shims(top, ("pre-commit",))
        real = githooks._write

        def first_fails(path, data):
            if path.endswith("pre-commit"):
                raise OSError(errno.ENOSPC, NO_SPACE)
            return real(path, data)
        with mock.patch.object(githooks, "_write", side_effect=first_fails):
            self.check(top, ("--hooks", "yes"), "%s/pre-commit: cannot write (%s)" % (self.hooks(top), NO_SPACE), "nothing")

    def test_apply_write_failure_front_matter_record(self):
        top = self.old_repo("wf-fm")
        put(os.path.join(top, HANDOFF), hand_text())
        commit_all(top, "handoff")
        self.no_write(top, os.path.dirname(HANDOFF))
        with FakeStep("handoff", 1):
            self.check(top, (), CANNOT_WRITE %HANDOFF, "nothing")

    def test_apply_write_failure_cannot_read_lists_written(self):  # 8M-4 (CD12; AP17 D:273): CLAUDE.md is an overwrite target
        if ROOT_EUID:
            self.skipTest("root ignores the read bit")
        top = self.old_repo("wf-cannot-read")
        put(os.path.join(top, CLAUDE_MD), claude_block("0.0.9"))
        commit_all(top, "old block")
        path = os.path.join(top, CLAUDE_MD)
        self.addCleanup(os.chmod, path, 0o644)

        def lose_read(name, n):  # after the plan, inside the before-run, before the first write
            if (name, n) == ("doctor", 0):
                os.chmod(path, 0o000)
        with FakeChecks(on_call=lose_read) as fc:
            got = self.apply(root=top)
        self.assertEqual(got, (1, "FAIL upgrade.write: %s\nwritten: %s\n" % (CANNOT_READ % CLAUDE_MD, CFG), ""))
        self.assertEqual([c[0] for c in fc.calls], ["doctor", "run_all"])  # the before-run only: no after-run
        os.chmod(path, 0o644)
        self.assertEqual(self.read(top, CFG), NEW)  # the config was written before the refusal and stays (no rollback)
        self.assertEqual(self.read(top, CLAUDE_MD), claude_block("0.0.9"))  # not rolled back, not written


class TestChangedBetweenPlanAndWrite(Apply):
    """Row AP6 (the W2 moment; Q5 (a), OQ-R13 (a)): the change is made inside the before-run, after the plan, before the write."""

    def between(self, top, flags, mutate, steps=()):
        def hook(name, n):
            if (name, n) == ("doctor", 0):
                mutate()
        with contextlib.ExitStack() as stack:
            for s in steps:
                stack.enter_context(s)
            with FakeChecks(on_call=hook) as fc:
                got = self.apply(*flags, root=top)
        return got, fc

    def refused(self, got, fc, path, written="nothing"):
        self.assertEqual(got, (1, "FAIL upgrade.write: apply refused: %s: %s\nwritten: %s\n" % (path, NOT_MANAGED, written), ""))
        self.assertEqual(len(fc.calls), 2)  # no after-run

    def test_apply_changed_between_plan_and_write_config(self):
        top = self.old_repo("cb-cfg")
        got, fc = self.between(top, (), lambda: put(os.path.join(top, CFG), OLD + "extra: 1\n"))
        self.refused(got, fc, CFG)
        self.assertEqual(self.read(top, CFG), OLD + "extra: 1\n")

    def test_apply_changed_between_plan_and_write_workflow(self):
        top = self.fresh("cb-wf")
        put(os.path.join(top, WF), workflow("v0.0.9"))
        commit_all(top, "wf")
        got, fc = self.between(top, (), lambda: put(os.path.join(top, WF), workflow("v0.0.9") + "# hand edit\n"))
        self.refused(got, fc, WF)
        self.assertEqual(self.read(top, WF), workflow("v0.0.9") + "# hand edit\n")

    def test_apply_changed_between_plan_and_write_blocks(self):
        for rel, make, first in ((CLAUDE_MD, claude_block, ""), (GITIGNORE, ignore_block, CLAUDE_MD)):
            with self.subTest(file=rel):
                top = self.fresh("cb-bl-" + rel.strip("."))
                put(os.path.join(top, CLAUDE_MD), claude_block("0.0.9"))
                put(os.path.join(top, GITIGNORE), ignore_block("0.0.9"))
                commit_all(top, "old blocks")
                got, fc = self.between(top, (), lambda: put(os.path.join(top, rel), "mine\n" + make("0.0.9")))
                self.refused(got, fc, rel, first or "nothing")
                self.assertEqual(self.read(top, rel), "mine\n" + make("0.0.9"))

    def test_apply_changed_between_plan_and_write_block_body_refused(self):
        # R39-1 (D: Q5 (a), OW5): a block file is written through managed.overwrite, which compares the whole text, so an edit
        # inside the managed block is refused like one outside it (row B1)
        top = self.fresh("cb-body")
        put(os.path.join(top, CLAUDE_MD), claude_block("0.0.9"))
        commit_all(top, "old block")
        edited = claude_block("0.0.9", "edited body\n")
        got, fc = self.between(top, (), lambda: put(os.path.join(top, CLAUDE_MD), edited))
        self.refused(got, fc, CLAUDE_MD)
        self.assertEqual(self.read(top, CLAUDE_MD), edited)

    def test_apply_changed_between_plan_and_write_block_cells(self):
        # rows B3, B5, B7, B9, B10: a change inside, inside and outside, or to exactly the new render; the planned old text
        # (the 0.0.9 block) no longer matches, so each is refused, the edit stays, and the file before it is written
        for rel, make, first in ((CLAUDE_MD, claude_block, "nothing"), (GITIGNORE, ignore_block, CLAUDE_MD)):
            for name, text in (("inside", make("0.0.9", "edited body\n")),
                               ("both", "mine\n" + make("0.0.9", "edited body\n")),
                               ("new render", make())):
                with self.subTest(file=rel, change=name):
                    top = self.fresh("cb-cell-%s-%s" % (rel.strip("."), name.replace(" ", "")))
                    put(os.path.join(top, CLAUDE_MD), claude_block("0.0.9"))
                    put(os.path.join(top, GITIGNORE), ignore_block("0.0.9"))
                    commit_all(top, "old blocks")
                    got, fc = self.between(top, (), lambda: put(os.path.join(top, rel), text))
                    self.refused(got, fc, rel, first)
                    self.assertEqual(self.read(top, rel), text)

    def test_apply_absent_block_file_created_between_plan_and_write(self):
        # rows B12a-c: CLAUDE.md is absent at the plan (old is None), so managed.apply writes it and re-checks what plan would
        # now report: foreign text is refused; the new text or a file holding only a block is replaced (CD5 (a))
        new = claude_block()
        for name, text, want in (("foreign", "mine\n", None), ("equal", new, new),
                                 ("other block", claude_block("0.0.9", "other body\n"), new)):
            with self.subTest(created=name):
                top = self.fresh("cb-abs-" + name.replace(" ", ""))
                os.unlink(os.path.join(top, CLAUDE_MD))
                commit_all(top, "no CLAUDE.md")
                got, fc = self.between(top, (), lambda: put(os.path.join(top, CLAUDE_MD), text))
                if want is None:
                    self.refused(got, fc, CLAUDE_MD)
                    self.assertEqual(self.read(top, CLAUDE_MD), text)
                else:
                    self.assertEqual(got[0], 0, got)
                    self.assertEqual(self.read(top, CLAUDE_MD), want)

    def test_apply_present_empty_block_file_changed_refused(self):
        # rows E1-E5 and H (F-20261215-jrbh; R39-1: a block file changed between plan and write is refused like every other
        # writer, D:426 Q5 (a), OW17 D:529, OQ-M3 (a) D:674): CLAUDE.md and .gitignore are present but empty at the plan, so
        # each is a replace target (only a file absent at the first read, and again at the third, is created, B12; a file
        # there but not text at the first read is a conflict, SG1-SG3; a present empty file is ""). Changed to a block-only file with
        # another body: refused and the change stays (E1, E2); unchanged: overwritten, equal to the render (E3, E4);
        # removed: does not exist (E5); a link, a directory or a FIFO at the write moment: managed's own refusal (H)
        def link(path, target, other):
            put(target, "x\n")
            os.unlink(path)
            os.symlink(target, path)

        def directory(path, target, other):
            os.unlink(path)
            os.mkdir(path)

        def fifo(path, target, other):
            os.unlink(path)
            os.mkfifo(path)

        cells = (("block only, other body", lambda path, target, other: put(path, other), NOT_MANAGED,
                  lambda path, target, other: self.assertEqual(read_text(path), other)),
                 ("unchanged", lambda path, target, other: None, None, None),
                 ("removed", lambda path, target, other: os.unlink(path), "does not exist",
                  lambda path, target, other: self.assertFalse(os.path.lexists(path))),
                 ("symlink", link, "is a symlink",
                  lambda path, target, other: self.assertEqual((os.readlink(path), read_text(target)), (target, "x\n"))),
                 ("directory", directory, NOT_MANAGED,
                  lambda path, target, other: self.assertTrue(os.path.isdir(path) and not os.path.islink(path))),
                 ("FIFO", fifo, NOT_MANAGED,
                  lambda path, target, other: self.assertTrue(stat.S_ISFIFO(os.lstat(path).st_mode))))
        for rel, make, written in ((CLAUDE_MD, claude_block, "nothing"), (GITIGNORE, ignore_block, CLAUDE_MD)):
            other = make("0.0.9", "other body\n")
            for name, mutate, reason, check in cells:
                with self.subTest(file=rel, change=name):
                    slug = "%s-%s" % (rel.strip("."), name.replace(" ", "").replace(",", ""))
                    top = self.fresh("pe-" + slug)
                    put(os.path.join(top, CLAUDE_MD), "")
                    put(os.path.join(top, GITIGNORE), "")
                    commit_all(top, "empty block files")
                    path, target = os.path.join(top, rel), os.path.join(self.tmp, "target-%s.txt" % slug)
                    got, fc = self.between(top, (), lambda: mutate(path, target, other))
                    if reason is None:
                        self.assertEqual(got[0], 0, got)
                        self.assertEqual((self.read(top, CLAUDE_MD), self.read(top, GITIGNORE)), (claude_block(), ignore_block()))
                    else:
                        self.assertEqual(got, (1, "FAIL upgrade.write: apply refused: %s: %s\nwritten: %s\n" % (rel, reason, written), ""))
                        self.assertEqual(len(fc.calls), 2)  # no after-run
                        check(path, target, other)

    def test_apply_changed_between_plan_and_write_shim_removal(self):
        top = self.fresh("cb-rm")
        self.put_shims(top)
        path = os.path.join(self.hooks(top), "pre-commit")
        got, fc = self.between(top, ("--hooks", "no"), lambda: put(path, b"#!/bin/sh\necho mine\n"))
        self.assertEqual(got, (1, "FAIL upgrade.write: apply refused: pre-commit: %s\nwritten: nothing\n" % NOT_MANAGED, ""))
        self.assertEqual(self.read_bytes(path), b"#!/bin/sh\necho mine\n")

    def test_apply_changed_between_plan_and_write_workflow_removal(self):  # RP26: W3 for the workflow
        for name, mutate, text in (("foreign", lambda p: put(p, FOREIGN), NOT_MANAGED), ("gone", os.unlink, "does not exist")):
            with self.subTest(change=name):
                top = self.fresh("cb-wfrm-" + name)
                put(os.path.join(top, WF), workflow("v0.1.0"))
                commit_all(top, "wf")
                got, fc = self.between(top, ("--ci", "no"), lambda: mutate(os.path.join(top, WF)))
                self.assertEqual(got, (1, "FAIL upgrade.write: apply refused: %s: %s\nwritten: nothing\n" % (WF, text), ""))
                self.assertEqual(os.path.exists(os.path.join(top, WF)), name == "foreign")

    def test_apply_changed_between_plan_and_write_shim_install(self):
        top = self.fresh("cb-in")
        path = os.path.join(self.hooks(top), "pre-commit")
        got, fc = self.between(top, ("--hooks", "yes"), lambda: put(path, b"#!/bin/sh\necho mine\n"))
        self.assertEqual(got, (1, "FAIL upgrade.write: githooks.pre-commit: foreign\nwritten: nothing\n", ""))
        self.assertEqual(self.read_bytes(path), b"#!/bin/sh\necho mine\n")

    def test_apply_changed_between_plan_and_write_record_window_stays(self):  # OQ-R13 (a): Store.replace has no re-read
        top = self.old_repo("cb-rec")
        put(os.path.join(top, dec_path()), dec_text("open"))
        commit_all(top, "dec")
        got, fc = self.between(top, (), lambda: put(os.path.join(top, dec_path()), dec_text("open", extra="source: mine\n")))
        self.assertEqual(got[0], 0, got)
        self.assertEqual(self.read(top, dec_path()), dec_text("open", tag="decision/2"))  # the owner's edit is replaced

    def test_apply_changed_between_plan_and_write_front_matter_record(self):  # Q-CFG36-2 (a): managed.overwrite re-reads
        top = self.fresh("cb-fm")
        old = hand_text()
        put(os.path.join(top, HANDOFF), old)
        commit_all(top, "handoff")
        got, fc = self.between(top, (), lambda: put(os.path.join(top, HANDOFF), old + "more\n"), (FakeStep("handoff", 1),))
        self.refused(got, fc, HANDOFF)
        self.assertEqual(self.read(top, HANDOFF), old + "more\n")


class TestRootResolvedOnce(Apply):
    """F-20261216-qft5 (rows R1-R4, config run 60): ``apply`` resolves ``--root`` once per run and gives that one value to the
    plan, the checks, the writes and the diff, as ``init`` does (init.py :1629, :1636). The link is repointed inside the plan
    and inside the first check run (``FakeChecks.on_call``), before the first write; every test runs through ``upgrade.main``."""

    KINDS = (("workflow", ("--ci", "yes")), ("config", ()))  # R1: a workflow is created; R2: the config is overwritten

    def repo(self, kind, name):
        return self.fresh(name) if kind == "workflow" else self.old_repo(name)  # old_repo: the old config, one config write

    def test_apply_root_resolved_once_link_repointed(self):  # R1, R2
        # Two moments. "plan": inside the plan, after the first resolution of the root (the wrapped ``_plan_ci`` is step 4 of the
        # plan; the repoint falls between the two resolutions of the parent, upgrade.py :730 and :937). "check": inside the first
        # check run, after both resolutions of the parent (measured: the parent already passes that moment, so only "plan" is red there).
        for moment in ("plan", "check"):
            for kind, flags in self.KINDS:
                with self.subTest(moment=moment, kind=kind):
                    tag = "%s-%s" % (moment, kind)
                    a, b, c = (self.repo(kind, "%s-%s" % (n, tag)) for n in ("rra", "rrb", "rrc"))  # A planned, B the new target, C the control
                    link, control = os.path.join(self.tmp, "link-" + tag), os.path.join(self.tmp, "ctl-" + tag)
                    os.symlink(a, link)
                    os.symlink(c, control)
                    with FakeChecks():
                        want = self.apply(*flags, root=control)  # the run with no repoint

                    def repoint():
                        os.unlink(link)
                        os.symlink(b, link)
                    real_ci = upgrade._plan_ci

                    def ci_then_repoint(*args, **kwargs):
                        answer = real_ci(*args, **kwargs)
                        repoint()
                        return answer
                    before_b = snap(b)
                    with contextlib.ExitStack() as stack:
                        if moment == "plan":
                            stack.enter_context(mock.patch.object(upgrade, "_plan_ci", side_effect=ci_then_repoint))
                        fc = stack.enter_context(FakeChecks(
                            on_call=lambda name, n: repoint() if moment == "check" and (name, n) == ("doctor", 0) else None))
                        got = self.apply(*flags, root=link)
                    self.assertEqual(os.readlink(link), b)  # the repoint happened inside the run
                    self.assertEqual(got, want)
                    self.assertEqual(got[0], 0, got)
                    self.assertEqual(snap(b), before_b)  # B: nothing written
                    self.assertEqual([c[1] for c in fc.calls], [["--root=" + a]] * 4)  # the checks ran for A, before and after
                    if kind == "workflow":
                        self.assertEqual(got[1], "untracked: %s\n" % WF)
                        self.assertEqual(self.read(a, WF), self.read(c, WF))
                        self.assertNotEqual(self.read(a, WF), "")  # the workflow, not an empty file
                    else:
                        self.assertEqual(self.read(a, CFG), NEW)
                        self.assertEqual(self.read(b, CFG), OLD)

    def test_apply_root_resolved_once_controls(self):  # R3: a real directory and a link that is not repointed
        for kind, flags in self.KINDS:
            for form in ("real", "link"):
                with self.subTest(kind=kind, form=form):
                    top = self.repo(kind, "r3-%s-%s" % (kind, form))
                    root = top
                    if form == "link":
                        root = os.path.join(self.tmp, "r3link-" + kind)
                        os.symlink(top, root)
                    with FakeChecks() as fc:
                        code, out, err = self.apply(*flags, root=root)
                    self.assertEqual((code, err), (0, ""), out)
                    self.assertEqual([c[1] for c in fc.calls], [["--root=" + top]] * 4)
                    if kind == "workflow":
                        self.assertEqual(out, "untracked: %s\n" % WF)
                        self.assertNotEqual(self.read(top, WF), "")
                    else:
                        self.assertTrue(out.startswith("diff --git a/%s b/%s\n" % (CFG, CFG)), out)
                        self.assertEqual(self.read(top, CFG), NEW)

    def test_apply_root_resolved_once_count(self):  # R4 (and R5: the plan subcommand resolves once too)
        for kind, flags in self.KINDS + (("idle", ()),):
            with self.subTest(kind=kind):
                top = self.fresh("r4-idle") if kind == "idle" else self.repo(kind, "r4-" + kind)
                with FakeChecks(), mock.patch.object(init, "_check_root", wraps=init._check_root) as spy:
                    code, out, err = self.apply(*flags, root=top)
                self.assertEqual((code, err), (0, ""), out)
                self.assertEqual(spy.call_count, 1)
        top = self.repo("config", "r4-plan")
        with mock.patch.object(init, "_check_root", wraps=init._check_root) as spy:
            self.assertEqual(self.plan(root=top)[0], 0)
        self.assertEqual(spy.call_count, 1)


class TestHooksDirRechecked(Apply):
    """F-20261216-zys3 (rows H1-H13, config run 60; D: HR-HK4 "upgrade does the same re-check before each write and each
    removal"): the shims are written and removed only when the hooks directory is, at that moment, reached through real
    directories from its base (``doctor._locate`` and ``doctor._dir_safe``). The state change is made inside the first check
    run, after the plan. Every cell runs through ``upgrade.main``; the tree outside the repository (and the directory a link
    points to) is compared before and after, and nothing is created beside the repository."""

    SEED = 20261216
    ROLES = ("hooks", "git")  # what changes: ``.git/hooks`` itself, or its parent ``.git``
    STATES = ("real", "absent", "link-in", "link-out", "file", "fifo")
    OPS = ("yes", "no")  # ``--hooks yes`` installs the shims, ``--hooks no`` removes them
    FILTERED = {  # (role, state): why no cell is built for it (one reason each, both operations)
        ("git", "real"): "the same tree as the (hooks, real) control: neither role changes anything, so it repeats those two cells"}
    GIT_FAILS = "FAIL upgrade.write: git rev-parse --git-common-dir failed (exit 128)\nwritten: nothing\n"

    def cells(self):
        every = list(itertools.product(self.ROLES, self.STATES, self.OPS))
        cells = [c for c in every if (c[0], c[1]) not in self.FILTERED]
        random.Random(self.SEED).shuffle(cells)
        return every, cells

    def build(self, role, state, op, name):
        """``(top, cell, mutate, watch)``: the repository ``top`` in the sandbox ``cell`` (beside ``out``); ``mutate()`` brings
        the role to the state; ``watch`` lists the directories that must be equal before and after (taken after ``mutate``)."""
        cell = os.path.join(self.tmp, name)
        os.mkdir(cell)
        top = self.fresh(name + "/repo")
        if op == "no":
            self.put_shims(top)  # after the commit of fresh(): a shim in place would run the gates on that commit
        real = os.path.realpath(top)
        git_dir, hooks, out = os.path.join(real, ".git"), os.path.join(real, ".git", "hooks"), os.path.join(cell, "out")
        put(os.path.join(out, "keep.txt"), "keep\n")
        watch = [out]

        def shims(directory):  # the directory a link points to holds the shims when they are to be removed
            for n in githooks.NAMES:
                put(os.path.join(directory, n), githooks.shim(n, githooks.framework_dir()))
                os.chmod(os.path.join(directory, n), 0o755)

        def mutate():
            if role == "hooks":
                if state == "real":
                    return
                os.rename(hooks, hooks + ".moved")
                if state in ("link-in", "link-out"):
                    target = os.path.join(real if state == "link-in" else out, "hooks-target")
                    put(os.path.join(target, "keep.sample"), "keep\n")
                    if op == "no":
                        shims(target)
                    if state == "link-in":
                        watch.append(target)
                    os.symlink(target, hooks)
                elif state == "file":
                    put(hooks, "not a directory\n")
                elif state == "fifo":
                    os.mkfifo(hooks)
                return
            moved = os.path.join(real if state == "link-in" else out, "git-moved")  # the whole .git, where git still finds it
            os.rename(git_dir, moved)
            if state == "link-in":
                watch.append(moved)
            if state in ("link-in", "link-out"):
                os.symlink(moved, git_dir)
            elif state == "file":
                put(git_dir, "gitdir: %s\n" % moved)
            elif state == "fifo":
                os.mkfifo(git_dir)
        return top, cell, mutate, watch

    def expected(self, role, state, op, real):
        """``(code, out, err)`` of the cell: the plan's own conflict text for a directory that is not one (D: CD17), the
        outcome ``githooks.install`` and ``managed.remove`` give today for an absent directory, git's own failure line for
        a repository git no longer finds."""
        if state == "real" or (role == "hooks" and state == "absent" and op == "yes"):
            return (0, "", "")
        if role == "hooks" and state == "absent":
            return (1, "FAIL upgrade.write: root: not a directory\nwritten: nothing\n", "")  # managed._check_root of the removal
        if role == "git" and state in ("absent", "fifo"):
            return (1, self.GIT_FAILS, "")
        return (1, "FAIL upgrade.write: %s: exists and is not a directory\nwritten: nothing\n" % os.path.join(real, ".git", "hooks"), "")

    def test_apply_hooks_dir_rechecked_product(self):  # H1-H12
        every, cells = self.cells()
        self.assertEqual(len(every), 24)
        self.assertEqual(len(cells), 22)
        self.assertEqual(sorted(set(c[:2] for c in every) - set(c[:2] for c in cells)), sorted(self.FILTERED))
        for i, (role, state, op) in enumerate(cells):
            with self.subTest(role=role, state=state, op=op):
                top, cell, mutate, watch = self.build(role, state, op, "h%02d" % i)
                real = os.path.realpath(top)
                seen = {}

                def on_call(name, n):
                    if (name, n) == ("doctor", 0):
                        mutate()
                        seen.update((d, snap(d)) for d in watch)
                with FakeChecks(on_call=on_call) as fc:
                    got = within(lambda: self.apply("--hooks", op, root=top))
                want = self.expected(role, state, op, real)
                self.assertEqual(got, want)
                self.assertEqual({d: snap(d) for d in watch}, seen)  # nothing written, created or removed outside the repository
                self.assertEqual(sorted(os.listdir(cell)), ["out", "repo"])
                self.assertEqual(len(fc.calls), 4 if want[0] == 0 else 2)  # a refusal runs no after-run
                hooks = os.path.join(real, ".git", "hooks")
                if want[0] == 0 and op == "yes":
                    for n in githooks.NAMES:
                        self.assertEqual(self.read_bytes(os.path.join(hooks, n)), githooks.shim(n, githooks.framework_dir()))
                if want[0] == 0 and op == "no":
                    self.assertFalse(any(n in os.listdir(hooks) for n in githooks.NAMES))

    def test_apply_hooks_dir_recheck_linked_worktree(self):  # H13: the hooks of a linked worktree are in the common directory
        for op in ("yes", "no"):
            for state in ("control", "link-out"):
                with self.subTest(op=op, state=state):
                    tag = "%s-%s" % (op, state)
                    main = self.fresh("wm-" + tag)
                    wt = os.path.join(self.tmp, "wl-" + tag)
                    git(main, "worktree", "add", "-q", "-b", "wb-" + tag, wt)
                    if op == "no":
                        self.put_shims(main)
                    common = self.hooks(main)
                    out = os.path.join(self.tmp, "wo-" + tag)
                    put(os.path.join(out, "keep.sample"), "keep\n")
                    if op == "no":
                        for n in githooks.NAMES:
                            put(os.path.join(out, n), githooks.shim(n, githooks.framework_dir()))
                    seen = {}

                    def on_call(name, n):
                        if (name, n) == ("doctor", 0):
                            if state == "link-out":
                                os.rename(common, common + ".moved")
                                os.symlink(out, common)
                            seen["out"] = snap(out)
                    with FakeChecks(on_call=on_call):
                        got = self.apply("--hooks", op, root=wt)
                    self.assertEqual(snap(out), seen["out"])
                    if state == "control":
                        note = "note: hooks go to %s, shared by every worktree of this repository\n" % common
                        self.assertEqual(got, (0, note, ""))
                        for n in githooks.NAMES:
                            self.assertEqual(os.path.exists(os.path.join(common, n)), op == "yes")
                    else:
                        self.assertEqual(got, (1, "FAIL upgrade.write: %s: exists and is not a directory\nwritten: nothing\n" % common, ""))


class TestExtrasApply(Apply):
    """Row CI-A (the apply half of P2's plan tests), the front-matter record, ID2-ID6 (a second apply, flags)."""

    def test_ci_no_removes_managed_only(self):
        top = self.fresh("cirm")
        put(os.path.join(top, WF), workflow("v0.1.0"))
        commit_all(top, "wf")
        with FakeChecks():
            code, out, err = self.apply("--ci", "no", root=top)
        self.assertTrue(not os.path.exists(os.path.join(top, WF)) and code == 0, (code, out))

    def test_ci_no_leaves_foreign_workflow(self):
        top = self.fresh("cifo")
        put(os.path.join(top, WF), FOREIGN)
        with FakeChecks() as fc:
            code, out, err = self.apply("--ci", "no", root=top)
        self.assertTrue(self.read(top, WF) == FOREIGN and "a project workflow, not the framework template; left as is" in out)
        self.assertEqual((code, out, err, fc.calls), (0, "no changes\nnote: %s\n" % NOTE_FOREIGN, "", []))

    def test_ci_yes_foreign_workflow_conflict(self):
        top = self.fresh("ciyf")
        put(os.path.join(top, WF), FOREIGN)
        with FakeChecks():
            code, out, err = self.apply("--ci", "yes", root=top)
        self.assertTrue(code == 1 and self.read(top, WF) == FOREIGN)
        self.assertEqual(out, "FAIL upgrade.conflict: %s: %s\n" % (WF, NOT_MANAGED))

    def test_hooks_no_in_a_linked_worktree(self):  # the shims lie in the common directory, outside the work tree: no diff of them
        top = self.fresh("wtmain")
        wt = os.path.join(self.tmp, "wtlinked")
        git(top, "worktree", "add", "-q", "-b", "wt", wt)
        self.put_shims(top)
        common = os.path.join(os.path.realpath(top), ".git", "hooks")
        note = "note: hooks go to %s, shared by every worktree of this repository\n" % common  # HK14 (D: :210), as init
        with FakeChecks():
            self.assertEqual(self.apply("--hooks", "no", root=wt), (0, note, ""))
        self.assertTrue("pre-commit" not in os.listdir(common) and "pre-push" not in os.listdir(common))

    def test_hooks_no_removes_the_shims(self):
        top = self.fresh("hkno")
        self.put_shims(top)
        put(os.path.join(self.hooks(top), "pre-commit.sample"), "keep\n")
        with FakeChecks():
            self.assertEqual(self.apply("--hooks", "no", root=top), (0, "", ""))
        left = os.listdir(self.hooks(top))
        self.assertTrue("pre-commit" not in left and "pre-push" not in left and "pre-commit.sample" in left, left)

    def test_front_matter_body_byte_identical(self):
        bodies = ("body\n", "---\nin the body\n---\n", "a\r\nb\r\n", "no final newline", "café\n中\n", "", "x" * 1000000)
        for i, body in enumerate(bodies):
            with self.subTest(body=body[:12]):
                top = self.fresh("fm%d" % i)
                old = hand_text(body)
                put(os.path.join(top, HANDOFF), old.encode("utf-8"))
                commit_all(top, "handoff")
                with FakeStep("handoff", 1), FakeChecks():
                    code, out, err = self.apply(root=top)
                self.assertEqual((code, err), (0, ""))
                with open(os.path.join(top, HANDOFF), "rb") as fh:
                    self.assertEqual(fh.read(), hand_text(body, "handoff/2").encode("utf-8"))

    def test_second_apply_noop(self):  # the plan's name (ID1, AP20): plan prints exactly ``no changes``
        top = self.old_repo("second")
        put(os.path.join(top, dec_path()), dec_text("open"))
        commit_all(top, "dec")
        with FakeChecks() as fc:
            self.assertEqual(self.apply("--hooks", "yes", root=top)[0], 0)
            after = snap(top)
            self.assertEqual(self.plan("--hooks", "yes", root=top), (0, "no changes\n", ""))
            self.assertEqual(self.apply("--hooks", "yes", root=top), (0, "no changes\n", ""))
        self.assertEqual(len(fc.calls), 4)  # the second apply ran no check
        self.assertEqual(snap(top), after)

    def test_second_apply_notes_persist(self):  # ID2, ID3, AP21
        top = self.old_repo("notes")
        put(os.path.join(top, GITIGNORE), "docs/strict-delivery/INDEX.md\n" + ignore_block())
        put(os.path.join(top, WF), FOREIGN)
        commit_all(top, "plain duplicate, foreign workflow")
        dup = "note: .gitignore:1: docs/strict-delivery/INDEX.md duplicates a block entry\n"
        with FakeChecks():
            code, out, err = self.apply("--ci", "no", root=top)
            self.assertEqual((code, err), (0, ""))
            self.assertTrue(out.startswith(dup + "note: %s\n" % NOTE_FOREIGN + "diff --git a/%s " % CFG), out)  # notes first
            self.assertEqual(self.apply("--ci", "no", root=top), (0, "no changes\n" + dup + "note: %s\n" % NOTE_FOREIGN, ""))

    def test_flags_are_state(self):  # ID4, ID5, ID6
        top = self.fresh("flags")
        with FakeChecks():
            self.assertEqual(self.apply("--ci", "no", root=top), (0, "no changes\n", ""))
            code, out, err = self.apply("--ci", "yes", "--hooks", "yes", root=top)
            self.assertEqual((code, err), (0, ""))
            self.assertEqual(self.read(top, WF), workflow("v0.1.0"))
            self.assertEqual(self.apply(root=top), (0, "no changes\n", ""))  # flags omitted: installed pieces stay
            code, out, err = self.apply("--ci", "no", "--hooks", "no", root=top)
            self.assertEqual((code, err), (0, ""))
            self.assertFalse(os.path.exists(os.path.join(top, WF)))
            self.assertEqual(os.listdir(self.hooks(top)).count("pre-push"), 0)

    def test_adoption_route(self):  # ID6: a project workflow, plain duplicates; ``--hooks yes --ci no``
        top = self.fresh("adopt")
        os.unlink(os.path.join(top, CLAUDE_MD))
        put(os.path.join(top, GITIGNORE), ".strict-delivery/receipts/\n")
        put(os.path.join(top, WF), FOREIGN)
        commit_all(top, "a clone-like repository")
        with FakeChecks():
            code, out, err = self.apply("--hooks", "yes", "--ci", "no", root=top)
        self.assertEqual((code, err), (0, ""))
        self.assertEqual(self.read(top, WF), FOREIGN)
        self.assertEqual(self.read(top, CLAUDE_MD), claude_block())
        self.assertEqual(self.read(top, GITIGNORE), ".strict-delivery/receipts/\n" + ignore_block())
        self.assertTrue(out.startswith("note: .gitignore:1: .strict-delivery/receipts/ duplicates a block entry\nnote: %s\n"
                                       % NOTE_FOREIGN), out)

    def test_apply_profile_twice(self):  # AP28: each run changes only the profile line
        top = self.fresh("prof")
        with FakeChecks():
            for want in ("light", "standard"):
                before = self.read(top, CFG)
                code, out, err = self.apply("--profile", want, root=top)
                self.assertEqual((code, err), (0, ""), out)
                after = self.read(top, CFG)
                self.assertEqual([a for a in after.split("\n") if a not in before.split("\n")], ["profile: " + want])
                self.assertEqual(len(after.split("\n")), len(before.split("\n")))

    def test_apply_writes_nothing_under_the_framework(self):  # AP24
        top = self.old_repo("fwdir")
        before = snap(self.fw)
        with FakeChecks():
            self.apply("--hooks", "yes", "--ci", "yes", root=top)
        self.assertEqual(snap(self.fw), before)


class TestTypesAndText(Apply):
    """Rows XR (no new public name; apply's argv is main's) and PC1."""

    def test_exact_types_apply(self):
        class S(str):
            pass
        public = sorted(n for n in dir(upgrade) if not n.startswith("_") and getattr(getattr(upgrade, n), "__module__", None) == upgrade.__name__
                        and callable(getattr(upgrade, n)))
        self.assertEqual(public, ["UpgradeError", "UpgradePlan", "main", "plan_upgrade", "render_plan"])
        for argv in (None, ("apply", "--root", self.r), ["apply", "--root", S(self.r)], [S("apply"), "--root", self.r],
                     ["apply", "--root", self.r, "--ci", S("yes")], ["apply", "--root", self.r, "--hooks", "maybe"]):
            with self.subTest(argv=repr(argv)), FakeChecks() as fc:
                with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                    code = upgrade.main(argv)
                self.assertEqual((code, fc.calls), (2, []))

    def test_pc1_apply(self):
        for digits in (4300, 4301):
            for limit in INT_LIMITS:
                with self.subTest(digits=digits, limit=limit), int_limit(limit):
                    top = self.old_repo("pc1-%d-%s" % (digits, limit))
                    old = dec_text("open", extra='source: "%s"\n' % ("9" * digits))  # ``source``: an optional text field
                    put(os.path.join(top, dec_path()), old)
                    commit_all(top, "dec")
                    with FakeChecks():
                        code, out, err = self.apply(root=top)
                    self.assertEqual((code, err), (0, ""), out[:300])
                    self.assertEqual(self.read(top, dec_path()), old.replace("decision/1", "decision/2", 1))
        outcomes = set()
        for limit in INT_LIMITS:  # a bare numeral value: the one verdict and text under every limit
            with int_limit(limit):
                top = self.old_repo("pc1b-%s" % limit)
                put(os.path.join(top, dec_path()), dec_text("open", extra="source: %s\n" % ("9" * 4301)))
                commit_all(top, "dec")
                with FakeChecks():
                    code, out, err = self.apply(root=top)
                self.assertEqual(err, "")
                outcomes.add((code, out.replace(top, "R") if code else "ok"))
        self.assertEqual(len(outcomes), 1, outcomes)
        # a record name with U+1FAE0 (assigned from Unicode 14): the plan refuses it the same way on 3.9 and 3.13; nothing is written
        top = self.old_repo("pc1cp")
        put(os.path.join(top, DEC_DIR + "/DEC-20261111-\U0001FAE0.yml"), dec_text("open"))
        before = snap(top)
        with FakeChecks() as fc:
            self.assertEqual(self.apply(root=top),
                             (1, "FAIL upgrade.migrate.%s/DEC-20261111-\\U0001fae0.yml: no writer for kind decision\n" % DEC_DIR, ""))
        self.assertEqual((fc.calls, snap(top)), ([], before))


# ------------------------------------------------------------------------- OQ-M8 (a): plan calls the check functions (A2b-C)
def snap_safe(path):
    """``snap`` of a tree in which a test made a file unreadable (mode 0o000): that file is taken by mode and size only."""
    out = []
    for dp, dns, fns in os.walk(path, followlinks=False):
        for n in sorted(dns + fns):
            p = os.path.join(dp, n)
            st = os.lstat(p)
            digest = None
            if stat.S_ISREG(st.st_mode):
                try:
                    with open(p, "rb") as fh:
                        digest = fh.read()
                except PermissionError:
                    digest = "unreadable"
            elif stat.S_ISLNK(st.st_mode):
                digest = os.readlink(p)
            out.append((os.path.relpath(p, path), st.st_mode, st.st_size, digest, st.st_mtime_ns))
    return sorted(out)


CK_REFUSED = "FAIL upgrade.conflict: %s\n"


class TestPlanCheckMoment(Apply):
    """Rows CK-G (the generated product), CK-S1-S3, CK-P, CK-N1-N5, CK-PC1a-d and CK-B13 (OQ-M8 (a); D: PO6 "``plan`` and
    ``apply`` print the same conflicts"). Each text is written by hand from the D: row it cites. The moment of a cell: the state
    of the one target is changed after the plan has read every file and before the plan's check of that target (the injection
    wraps ``managed.check_overwrite`` and ``managed.check_remove``, so a later plan step never sees the change)."""

    SEED = 20261215
    KINDS = ("CFG", "WFo", "FMR", "CLM", "GI", "WFr", "HK")  # overwrite: config, workflow, front-matter record, CLAUDE.md, .gitignore
    STATES = ("none", "gone", "link-in", "link-out", "directory", "FIFO", "changed text", "changed undecodable", "parent link",
              "0o000")
    NO_PARENT = ("CLM", "GI", "HK")  # below their root there is no parent directory (D: HR-CB4 "not reached")
    SPEC = {  # label (the <p> of a refusal), path below the root, flags, parent, the text a "changed text" cell writes
        "CFG": (CFG, CFG, (), ".strict-delivery", lambda: OLD + "extra: 1\n"),
        "WFo": (WF, WF, (), ".github/workflows", lambda: workflow("v0.0.9") + "# hand edit\n"),
        "FMR": (HANDOFF, HANDOFF, (), os.path.dirname(HANDOFF), lambda: hand_text() + "more\n"),
        "CLM": (CLAUDE_MD, CLAUDE_MD, (), None, lambda: "mine\n" + claude_block("0.0.9")),
        "GI": (GITIGNORE, GITIGNORE, (), None, lambda: "mine\n" + ignore_block("0.0.9")),
        "WFr": (WF, WF, ("--ci", "no"), ".github/workflows", lambda: FOREIGN),
        "HK": ("pre-commit", ".git/hooks/pre-commit", ("--hooks", "no"), None, lambda: b"#!/bin/sh\necho mine\n")}
    REASON = {"gone": "does not exist", "link-in": "is a symlink", "link-out": "is a symlink", "directory": NOT_MANAGED,
              "FIFO": NOT_MANAGED, "changed text": NOT_MANAGED, "changed undecodable": NOT_MANAGED}

    def setUp(self):
        super().setUp()
        self.template = {}

    def template_of(self, kind):
        """The repository of ``kind`` with its one target planned: committed once, copied for each cell."""
        if kind not in self.template:
            top = self.fresh("tpl-" + kind)
            if kind == "CFG":
                put(os.path.join(top, CFG), OLD)
            elif kind in ("WFo", "WFr"):
                put(os.path.join(top, WF), workflow("v0.0.9" if kind == "WFo" else "v0.1.0"))
            elif kind == "FMR":
                put(os.path.join(top, HANDOFF), hand_text())
            elif kind == "CLM":
                put(os.path.join(top, CLAUDE_MD), claude_block("0.0.9"))
            elif kind == "GI":
                put(os.path.join(top, GITIGNORE), ignore_block("0.0.9"))
            commit_all(top, "fixture " + kind)
            if kind == "HK":
                self.put_shims(top)  # after the commit: an installed pre-commit shim would run the gates on it
            self.template[kind] = top
        return self.template[kind]

    def clone(self, kind, name):
        top = os.path.join(self.tmp, name)
        shutil.copytree(self.template_of(kind), top, symlinks=True)
        return top

    def inject(self, state, kind, top, path):
        """Change the target ``path`` of the repository ``top`` to ``state``."""
        if state == "gone":
            os.unlink(path)
        elif state in ("link-in", "link-out"):
            target = os.path.join(top if state == "link-in" else self.tmp, "%s-target-%s.txt" % (state, os.path.basename(top)))
            put(target, state[5:] + "\n")
            os.unlink(path)
            os.symlink(target, path)
        elif state in ("directory", "FIFO"):
            os.unlink(path)
            os.mkdir(path) if state == "directory" else os.mkfifo(path)
        elif state == "changed text":
            os.unlink(path)
            put(path, self.SPEC[kind][4]())
        elif state == "changed undecodable":
            os.unlink(path)
            put(path, b"\xff\xfe\n")
        elif state == "parent link":
            parent, moved = os.path.join(top, self.SPEC[kind][3]), os.path.join(self.tmp, "moved-" + os.path.basename(top))
            os.rename(parent, moved)
            os.symlink(moved, parent)
        elif state == "0o000":
            os.chmod(path, 0)

    def untouched(self, state, top, path):
        """What a refusal leaves: a link still points at its target and the target is unchanged; a FIFO is still one."""
        if state in ("link-in", "link-out"):
            target = os.path.join(top if state == "link-in" else self.tmp, "%s-target-%s.txt" % (state, os.path.basename(top)))
            self.assertEqual(os.readlink(path), target)
            self.assertEqual(read_text(target), state[5:] + "\n")
        elif state == "FIFO":
            self.assertTrue(stat.S_ISFIFO(os.lstat(path).st_mode))

    def target_of(self, kind, top):
        return os.path.join(os.path.realpath(top), *self.SPEC[kind][1].split("/"))

    def refusal(self, kind, state):
        """The text ``apply`` gives for the state (D: OQ-M3 (a) :674, OW10 :522, OW5 :517, CI22 :604, HK18 :606, OQ-M7 (a) :754,
        HR-CF4 :619, HR-WF4 :623, OQ-M1 (b) :665)."""
        label = self.SPEC[kind][0]
        if state == "0o000":
            return CANNOT_READ % label
        if state == "parent link":
            return "apply refused: %s: parent %s is not a directory" % (label, self.SPEC[kind][3])
        return "apply refused: %s: %s" % (label, self.REASON[state])

    def run_cell(self, kind, state, name, sub):
        """``upgrade <sub>`` on a copy of the repository of ``kind`` whose target is changed to ``state`` when its check is
        called. ``(top, target, output, checked paths, tree right after the change, FakeChecks)``."""
        top = self.clone(kind, name)
        target = self.target_of(kind, top)
        checked, shot = [], []
        real = {"check_overwrite": managed.check_overwrite, "check_remove": managed.check_remove}

        def spy(which):
            def check(root, path, arg):
                here = os.path.join(os.path.realpath(root), path)
                checked.append(here)
                if here == target and not shot:
                    self.inject(state, kind, top, target)
                    shot.append(snap_safe(top))
                return real[which](root, path, arg)
            return check
        steps = FakeStep("handoff", 1) if kind == "FMR" else contextlib.nullcontext()
        with steps, mock.patch.object(managed, "check_overwrite", side_effect=spy("check_overwrite")), \
                mock.patch.object(managed, "check_remove", side_effect=spy("check_remove")), FakeChecks() as fc:
            got = within(lambda: self.run_main(sub, "--root", top, *self.SPEC[kind][2]))
        return top, target, got, checked, shot, fc

    def cell(self, kind, state, n):
        shown = "%s-%s-%d" % (kind, state.replace(" ", "").replace("0o", "z"), n)
        top, target, got, checked, shot, fc = self.run_cell(kind, state, "p-" + shown, "plan")
        self.assertEqual(checked, [os.path.join(os.path.dirname(target), nm) for nm in ("pre-commit", "pre-push")]
                         if kind == "HK" else [target])  # every overwrite and removal target is checked, once
        self.assertEqual(fc.calls, [])
        if state == "none":  # the control: no conflict, the rows as without the check
            marker = "remove %s\n" % (WF if kind == "WFr" else target) if kind in ("WFr", "HK") else "+++ b/%s\n" % self.SPEC[kind][1]
            self.assertEqual((got[0], got[2]), (0, ""), got)
            self.assertIn(marker, got[1])
            return
        line = CK_REFUSED % self.refusal(kind, state)
        self.assertEqual(got, (1, line, ""))
        self.assertEqual(snap_safe(top), shot[0])  # nothing written
        self.untouched(state, top, target)
        top2, target2, got2, checked2, shot2, fc2 = self.run_cell(kind, state, "a-" + shown, "apply")
        self.assertEqual(got2, got)  # PO6: apply prints what plan printed
        self.assertEqual(fc2.calls, [])  # no check runs on a conflict
        self.assertEqual(snap_safe(top2), shot2[0])
        self.untouched(state, top2, target2)

    @classmethod
    def product(cls):
        full = list(itertools.product(cls.KINDS, cls.STATES))
        keep = [c for c in full if not (c[1] == "parent link" and c[0] in cls.NO_PARENT)]
        random.Random(cls.SEED).shuffle(keep)
        print("CK-G seed=%d dimensions=kind%d x state%d product=%d buildable=%d"
              % (cls.SEED, len(cls.KINDS), len(cls.STATES), len(full), len(keep)))
        return keep

    def test_plan_check_moment_generated(self):  # CK-G
        cells = self.product()
        self.assertEqual((len(self.KINDS) * len(self.STATES), len(cells)), (70, 67))
        for n, (kind, state) in enumerate(cells):
            with self.subTest(kind=kind, state=state):
                if state == "0o000" and ROOT_EUID:
                    self.skipTest("root reads a file with no read bit")
                self.cell(kind, state, n)

    def test_plan_hooks_no_shim_not_generated(self):  # CK-S1, CK-S2, CK-S3 (D: OQ-M7 (a) :678, :754; HK11 :207; P:4490)
        head = b"#!/bin/sh\n" + githooks.HEADER.encode("ascii") + b"\n"
        cd_line = githooks.shim("pre-commit", githooks.framework_dir()).split(b"\n")[2] + b"\n"
        for row, name, data in (("CK-S1", "pre-commit", head + b"\xff\n"),
                                ("CK-S2", "pre-commit", b"echo x\n" + githooks.HEADER.encode("ascii") + b"\n" + cd_line),
                                ("CK-S3", "pre-push", head + b"\xff\n")):
            for sub in ("plan", "apply"):
                with self.subTest(row=row, sub=sub):
                    top = self.fresh("s-%s-%s" % (row, sub))
                    self.put_shims(top)
                    path = os.path.join(self.hooks(top), name)
                    put(path, data)
                    os.chmod(path, 0o755)
                    shims = {n: self.read_bytes(os.path.join(self.hooks(top), n)) for n in githooks.NAMES}
                    before = snap(top)
                    with FakeChecks() as fc:
                        got = self.run_main(sub, "--root", top, "--hooks", "no")
                    self.assertEqual(got, (1, CK_REFUSED % ("apply refused: %s: %s" % (name, NOT_MANAGED)), ""))
                    self.assertEqual(fc.calls, [])
                    self.assertEqual(snap(top), before)  # both shims stay (HK11: all or nothing)
                    self.assertEqual({n: self.read_bytes(os.path.join(self.hooks(top), n)) for n in githooks.NAMES}, shims)

    def test_plan_check_platform_without_dir_fd(self):  # CK-P (W3; fail closed): one line, though two targets are refused
        top = self.old_repo("nodirfd")
        put(os.path.join(top, WF), workflow("v0.1.0"))
        commit_all(top, "wf")
        before = snap(top)
        line = CK_REFUSED % "this platform lacks descriptor-relative file calls (open, mkdir, rename, stat, unlink)"
        with mock.patch.object(os, "supports_dir_fd", set()):
            self.assertEqual(self.plan("--ci", "no", root=top), (1, line, ""))
            with FakeChecks() as fc:
                self.assertEqual(self.apply("--ci", "no", root=top), (1, line, ""))
        self.assertEqual((fc.calls, snap(top)), ([], before))

    def test_plan_check_record_name_outside_grammar(self):  # CK-N1-N5 (CD2; managed.py _check_path: ASCII ``!``..``~``, no ``:`` or ``\``)
        names = (("CK-N1", "p:1", "p:1"), ("CK-N2", "p\\1", "p\\\\1"), ("CK-N3", "pé", "pé"),
                 ("CK-N4", "p\U0001FAE0", "p\\U0001fae0"), ("CK-N5", "p\n1", "p\\n1"))  # the name, then as safe_text prints it
        for row, name, shown in names:
            for sub in ("plan", "apply"):
                with self.subTest(row=row, sub=sub):
                    top = self.fresh("n-%s-%s" % (row, sub))
                    rel = "%s/plans/%s/handoff.md" % (STATE, name)
                    put(os.path.join(top, rel), hand_text())
                    commit_all(top, "handoff")
                    listed = schema.files_of(schema.schemas()["handoff"], top, config.load(top))
                    self.assertIn(rel, listed)  # the grammar of managed is narrower than the layout's: files_of lists the name
                    before = snap(top)
                    with FakeStep("handoff", 1), FakeChecks() as fc:
                        got = self.run_main(sub, "--root", top)
                    self.assertEqual(got, (1, CK_REFUSED % ("%s/plans/%s/handoff.md: path: must be a relative path inside the root"
                                                            % (STATE, shown)), ""))
                    self.assertEqual((fc.calls, snap(top)), ([], before))

    def test_pc1_check_numeric_text(self):  # CK-PC1a, CK-PC1b, CK-PC1c: a long numeral is never refused by the check pass
        for digits in (4300, 4301):
            for limit in INT_LIMITS:
                with self.subTest(row="CK-PC1a/b", digits=digits, limit=limit), int_limit(limit):
                    top = self.fresh("pc1-fm-%d-%s" % (digits, limit))
                    old = HAND_HEAD[:-len("---\n")] + 'program: "%s"\n---\nbody\n' % ("9" * digits)
                    put(os.path.join(top, HANDOFF), old)
                    commit_all(top, "handoff")
                    with FakeStep("handoff", 1):
                        code, out, err = self.plan(root=top)
                    self.assertEqual((code, err), (0, ""), out[:300])
                    self.assertIn("+++ b/%s\n" % HANDOFF, out)
                    with FakeStep("handoff", 1), FakeChecks():
                        code, out, err = self.apply(root=top)
                    self.assertEqual((code, err), (0, ""), out[:300])
                    self.assertEqual(self.read_bytes(os.path.join(top, HANDOFF)),
                                     old.replace("schema: handoff/1", "schema: handoff/2", 1).encode("utf-8"))
        for limit in INT_LIMITS:
            with self.subTest(row="CK-PC1c", limit=limit), int_limit(limit):
                top = self.fresh("pc1-cl-%s" % limit)
                line = "9" * 4301 + "\n"
                put(os.path.join(top, CLAUDE_MD), line + claude_block("0.0.9"))
                commit_all(top, "long line")
                self.assertEqual(self.plan(root=top)[0], 0)
                with FakeChecks():
                    code, out, err = self.apply(root=top)
                self.assertEqual((code, err), (0, ""), out[:300])
                self.assertEqual(self.read(top, CLAUDE_MD), line + claude_block())

    @unittest.skipUnless(hasattr(builtins, "BaseExceptionGroup"), "BaseExceptionGroup exists from Python 3.11")
    def test_pc1_check_exception_group_propagates(self):  # CK-PC1d: the module has no ``except*`` (test_pc1_no_except_star)
        top = self.old_repo("grp")
        before = snap(top)
        for sub in ("plan", "apply"):
            boom = builtins.BaseExceptionGroup("g", [KeyboardInterrupt()])
            with mock.patch.object(managed, "check_overwrite", side_effect=boom), FakeChecks() as fc:
                with self.assertRaises(builtins.BaseExceptionGroup):
                    self.run_main(sub, "--root", top)
            self.assertEqual(fc.calls, [])
        self.assertEqual(snap(top), before)

    def test_plan_block_changed_while_planning(self):  # CK-B13, F-20261215-jday (CD6 (b)): old is read before managed.plan reads
        edited = claude_block("0.0.9", "edited body\n")
        for sub in ("plan", "apply"):
            with self.subTest(sub=sub):
                top = self.fresh("b13-" + sub)
                put(os.path.join(top, CLAUDE_MD), claude_block("0.0.9"))
                commit_all(top, "old block")
                real, seen = managed._inspect, []

                def spy(root, path):
                    state = real(root, path)
                    if path == CLAUDE_MD and not seen:  # upgrade's own read of ``old``: the block body changes right after it
                        seen.append(state)
                        put(os.path.join(top, CLAUDE_MD), edited)
                    return state
                with mock.patch.object(managed, "_inspect", side_effect=spy), FakeChecks() as fc:
                    got = self.run_main(sub, "--root", top)
                self.assertEqual(got, (1, CK_REFUSED % ("apply refused: %s: %s" % (CLAUDE_MD, NOT_MANAGED)), ""))
                self.assertEqual((fc.calls, self.read(top, CLAUDE_MD), seen), ([], edited, [("text", claude_block("0.0.9"))]))

    def test_plan_present_empty_block_file_changed_while_planning(self):  # E6, F-20261215-jrbh: CK-B13 for an empty file
        # the file is present but empty when upgrade reads it, so it is a replace target and the plan's check pass judges it
        for rel, make in ((CLAUDE_MD, claude_block), (GITIGNORE, ignore_block)):
            edited = make("0.0.9", "other body\n")
            for sub in ("plan", "apply"):
                with self.subTest(file=rel, sub=sub):
                    top = self.fresh("e6-%s-%s" % (rel.strip("."), sub))
                    put(os.path.join(top, rel), "")
                    commit_all(top, "empty block file")
                    real, seen = managed._inspect, []

                    def spy(root, path):
                        state = real(root, path)
                        if path == rel and not seen:  # upgrade's own read of ``old``: the file changes right after it
                            seen.append(state)
                            put(os.path.join(top, rel), edited)
                        return state
                    with mock.patch.object(managed, "_inspect", side_effect=spy), FakeChecks() as fc:
                        got = self.run_main(sub, "--root", top)
                    self.assertEqual(got, (1, CK_REFUSED % ("apply refused: %s: %s" % (rel, NOT_MANAGED)), ""))
                    self.assertEqual((fc.calls, self.read(top, rel), seen), ([], edited, [("text", "")]))

    BLOCK_FILES = ((CLAUDE_MD, claude_block), (GITIGNORE, ignore_block))  # the two files of ``_plan_blocks`` and their renders

    def other_block_file(self, rel):
        return [(r, make) for r, make in self.BLOCK_FILES if r != rel][0]

    # The states of a block file at one of upgrade's three reads of it (SG1-SG8): the file's own states are generated, never listed by hand.
    LINKS = ("link inside", "link outside", "dangling link")
    NON_TEXT = LINKS + ("FIFO", "socket", "character device", "directory", "not UTF-8")  # eight states that are not text (SG1-SG3)
    TEXTS = ("foreign text", "stale block", "empty file", "current block")  # four texts; the last is the render itself (no action)
    FAKE_CHR = os.stat_result((stat.S_IFCHR | 0o600, 1, 1, 1, 0, 0, 0, 0, 0, 0))  # S9 of the path matrix: a lstat result, no root

    def block_template(self, rel, make, absent):
        """The repository with ``rel`` stale (or absent) and committed, built once and copied for each cell."""
        key = ("block", rel, absent)
        if key not in self.template:
            top = self.fresh("tpl-%s-%s" % (rel.strip("."), "absent" if absent else "stale"))
            if absent:
                os.unlink(os.path.join(top, rel))
            else:
                put(os.path.join(top, rel), make("0.0.9"))
            commit_all(top, "block file " + ("absent" if absent else "stale"))
            self.template[key] = top
        return self.template[key]

    def set_state(self, name, top, rel, make, tag, targets):
        """Make the block file ``rel`` of ``top`` the state ``name``; ``targets`` collects each file a link points at."""
        path = os.path.join(top, rel)
        if os.path.isdir(path) and not os.path.islink(path):
            os.rmdir(path)
        elif os.path.lexists(path):
            os.unlink(path)
        if name in ("link inside", "link outside"):
            target = os.path.join(top if name == "link inside" else self.tmp, "%s-%d-target.txt" % (tag, len(targets)))
            put(target, "x\n")
            os.chmod(target, 0o640)
            targets.append((target, self.read_bytes(target), stat.S_IMODE(os.stat(target).st_mode)))
            os.symlink(target, path)
        elif name == "dangling link":
            os.symlink("%s-no-such-target" % tag, path)
        elif name == "FIFO":
            os.mkfifo(path)
        elif name == "socket":
            here = os.getcwd()
            os.chdir(top)
            try:
                sock = socket.socket(socket.AF_UNIX)
                self.addCleanup(sock.close)
                sock.bind(rel)
            finally:
                os.chdir(here)
        elif name == "directory":
            os.mkdir(path)
        elif name == "not UTF-8":
            put(path, b"\xff\xfe\n")
        elif name in ("character device", "stale block"):  # the device is lstat's answer; a text file is what a missed patch reads
            put(path, make("0.0.9"))
        elif name == "foreign text":
            put(path, "mine\n")
        elif name == "empty file":
            put(path, "")
        elif name == "current block":
            put(path, make())
        else:
            self.assertEqual(name, "absent")

    def probe(self, path):
        """What ``path`` is, by lstat alone (a FIFO is never opened): the state the test compares before and after the run."""
        try:
            st = os.lstat(path)
        except FileNotFoundError:
            return ("absent",)
        if stat.S_ISLNK(st.st_mode):
            return ("link", os.readlink(path))
        if stat.S_ISREG(st.st_mode):
            return ("file", self.read_bytes(path))
        return ("special", stat.S_IFMT(st.st_mode))

    def block_reads(self, sub, rel, make, first, second, third, tag):
        """Run upgrade ``sub`` on a repository whose block file ``rel`` is the state ``first`` at upgrade's own read of it,
        ``second`` from the moment that read returned (managed.plan's read) and ``third`` from the moment managed.plan returned
        (None: no change, upgrade makes no third read of a file that was not absent). Returns ``(top, got, fc, reads, probes,
        targets)``: ``reads`` lists ``(after managed.plan, state the file was in, what _inspect gave)`` for each read of ``rel``,
        ``probes`` what the file was after each change, ``targets`` the files a link points at with their bytes and mode."""
        real, real_plan, real_lstat = managed._inspect, managed.plan, os.lstat
        top = os.path.join(self.tmp, tag)
        shutil.copytree(self.block_template(rel, make, first == "absent"), top, symlinks=True)
        path, targets, cur, reads, planned, armed, probes = os.path.join(top, rel), [], [first], [], [], [], []

        def inject(name):
            cur[0] = name
            self.set_state(name, top, rel, make, tag, targets)
            probes.append(self.probe(path))

        def lstat(p, *a, **kw):
            if armed and os.path.basename(p) == rel and os.path.realpath(os.path.dirname(p)) == os.path.realpath(top):
                return self.FAKE_CHR  # the character device: only the reads of the state "character device" see it
            return real_lstat(p, *a, **kw)

        def spy(root, name):
            if name != rel:
                return real(root, name)
            if cur[0] == "character device":
                armed.append(True)
            try:
                state = real(root, name)
            finally:
                armed.clear()
            reads.append((bool(planned), cur[0], state))
            if len(reads) == 1:  # upgrade's own read of ``old``: the file changes right after it
                inject(second)
            return state

        def plan_spy(*a, **kw):
            done = real_plan(*a, **kw)
            planned.append(True)
            if third is not None and len(planned) == 1:  # _plan_blocks's own call: the file changes right after it
                inject(third)
            return done
        self.set_state(first, top, rel, make, tag, targets)
        probes.append(self.probe(path))
        with mock.patch.object(managed, "_inspect", side_effect=spy), mock.patch.object(managed, "plan", side_effect=plan_spy), \
                mock.patch.object(os, "lstat", side_effect=lstat), FakeChecks() as fc:
            ran, got = watched(lambda: self.run_main(sub, "--root", top))  # a FIFO opened by name would hang here
        self.assertEqual(ran, "ok", got)
        return top, got, fc, reads, probes, targets

    def reason_of(self, name):
        """The text ``managed._inspect`` gives for the non-text state ``name``."""
        return "is a symlink" if name in self.LINKS else NOT_MANAGED

    def assert_nothing_written(self, top, rel, probes, targets):
        """The block file is what the last change left it, a link's target is untouched, the other block file is current."""
        other, other_make = self.other_block_file(rel)
        self.assertEqual(self.probe(os.path.join(top, rel)), probes[-1])
        self.assertEqual(self.read(top, other), other_make())
        for target, data, mode in targets:
            self.assertEqual((self.read_bytes(target), stat.S_IMODE(os.stat(target).st_mode)), (data, mode))

    def test_plan_block_kind_changed_while_planning(self):  # SG1-SG3, SG5, SG8, F-20261215-shge: CK-B13 for a first read that gave no text
        # R39-1: a block file that is not text at upgrade's first read (the eight NON_TEXT states) is never created over, whatever
        # managed.plan's read finds: the generated product is first (8) x second (the four TEXTS, absent and the eight NON_TEXT
        # states) x the two block files x plan and apply, no filter (every cell is buildable: the character device is lstat's answer).
        # Expected: a second read that gives an action (foreign text, a stale block, an empty file, absent) is a conflict with the
        # first read's text; the current render gives no action, so no row and exit 0 (the text first read behaves the same); a
        # second read that is itself not text is managed.plan's own conflict, with the second read's text. Nothing is written.
        seconds = self.TEXTS + ("absent",) + self.NON_TEXT
        cells = list(itertools.product(self.BLOCK_FILES, self.NON_TEXT, seconds, ("plan", "apply")))
        self.assertEqual(len(cells), 2 * 8 * 13 * 2)
        for (rel, make), first, second, sub in cells:
            with self.subTest(file=rel, first=first, second=second, sub=sub):
                tag = "sg8-%s-%s-%s-%s" % (rel.strip("."), first.replace(" ", ""), second.replace(" ", ""), sub)
                top, got, fc, reads, probes, targets = self.block_reads(sub, rel, make, first, second, None, tag)
                self.assertEqual(reads[0], (False, first, ("conflict", self.reason_of(first))))
                if second == "current block":  # no action: no row, nothing to refuse (the file is read again by no later step)
                    self.assertEqual((got[0], got[2]), (0, ""), got)
                else:
                    reason = self.reason_of(second if second in self.NON_TEXT else first)
                    self.assertEqual(got, (1, CK_REFUSED % ("%s: %s" % (rel, reason)), ""))
                    self.assertEqual(fc.calls, [])
                self.assert_nothing_written(top, rel, probes, targets)

    def test_plan_block_third_read_kind(self):  # SG7, F-20261216-33i7: a block file absent at the first read, not absent at the third
        # R39-1 (managed.apply's create accepts a block-only or block-appended file at the write): a block file that is absent at
        # upgrade's first read and present at the read after managed.plan, in any state, exists and is not framework-managed:
        # refused, the third read's text is always that one (not "is a symlink"). The generated product is second (the four
        # TEXTS and absent) x third (the eight NON_TEXT states) x the two block files x plan and apply, with this explicit filter.
        seconds = self.TEXTS + ("absent",)

        def unbuildable(second, third):  # the reason a member of the product has no cell, or None
            if second == "current block":
                return "managed.plan gives no action for the current render, so upgrade makes no third read (SG4's current block cell)"
            return None
        cells = list(itertools.product(self.BLOCK_FILES, seconds, self.NON_TEXT, ("plan", "apply")))
        self.assertEqual(len(cells), 2 * 5 * 8 * 2)
        dropped = [c for c in cells if unbuildable(c[1], c[2])]
        self.assertEqual(len(dropped), 2 * 1 * 8 * 2)
        for (rel, make), second, third, sub in cells:
            if unbuildable(second, third):
                continue
            with self.subTest(file=rel, second=second, third=third, sub=sub):
                tag = "sg7-%s-%s-%s-%s" % (rel.strip("."), second.replace(" ", ""), third.replace(" ", ""), sub)
                top, got, fc, reads, probes, targets = self.block_reads(sub, rel, make, "absent", second, third, tag)
                self.assertEqual(got, (1, CK_REFUSED % ("%s: %s" % (rel, NOT_MANAGED)), ""))
                after = [r for r in reads if r[0]]  # the reads after managed.plan returned: _plan_blocks's third read, once
                self.assertEqual((reads[0], after, fc.calls), ((False, "absent", ("absent",)), [(True, third, ("conflict", self.reason_of(third)))], []))
                self.assert_nothing_written(top, rel, probes, targets)

    def test_plan_block_stale_block_without_swap_is_replaced(self):  # SG5, F-20261215-shge: the control of the kind tests
        for (rel, make), sub in itertools.product(self.BLOCK_FILES, ("plan", "apply")):  # SG5: no swap, the stale block is replaced
            with self.subTest(control=rel, sub=sub):
                top = self.fresh("shge-ctl-%s-%s" % (rel.strip("."), sub))
                put(os.path.join(top, rel), make("0.0.9"))
                commit_all(top, "stale block")
                with FakeChecks():
                    got = self.run_main(sub, "--root", top)
                self.assertEqual((got[0], got[2]), (0, ""), got)
                self.assertEqual(self.read(top, rel), make("0.0.9") if sub == "plan" else make())

    def test_plan_block_appeared_while_planning(self):  # SG4, SG5, F-20261215-shge: CK-B13 for a block file absent at the first read
        # absent at upgrade's first read and a text file at managed.plan's read: managed.apply's create would write the text file
        # (its re-check accepts a block-only or block-appended file), so it is a conflict here, as the replace of a text file is
        texts = (("foreign text", lambda make: "mine\n", False), ("stale block", lambda make: make("0.0.9"), False),
                 ("empty file", lambda make: "", False), ("current block", lambda make: make(), True))
        real = managed._inspect
        for (rel, make), (name, text, same), sub in itertools.product(self.BLOCK_FILES, texts, ("plan", "apply")):
            with self.subTest(file=rel, second=name, sub=sub):
                top = self.fresh("shge-abs-%s-%s-%s" % (rel.strip("."), name.replace(" ", ""), sub))
                path, (other, other_make) = os.path.join(top, rel), self.other_block_file(rel)
                os.unlink(path)
                commit_all(top, "no block file")
                seen = []

                def spy(root, p):
                    state = real(root, p)
                    if p == rel and not seen:  # upgrade's own read of ``old``: the file appears right after it
                        seen.append(state)
                        put(path, text(make))
                    return state
                with mock.patch.object(managed, "_inspect", side_effect=spy), FakeChecks() as fc:
                    got = self.run_main(sub, "--root", top)
                self.assertEqual((seen, self.read(top, rel), self.read(top, other)), ([("absent",)], text(make), other_make()))
                if same:  # the file is already the render: no row, nothing to write or refuse
                    self.assertEqual((got[0], got[2]), (0, ""), got)
                else:
                    self.assertEqual(got, (1, CK_REFUSED % ("%s: %s" % (rel, NOT_MANAGED)), ""))
                    self.assertEqual(fc.calls, [])
        for (rel, make), sub in itertools.product(self.BLOCK_FILES, ("plan", "apply")):  # SG5: no swap, the absent file is created
            with self.subTest(control=rel, sub=sub):
                top = self.fresh("shge-actl-%s-%s" % (rel.strip("."), sub))
                os.unlink(os.path.join(top, rel))
                commit_all(top, "no block file")
                with FakeChecks():
                    got = self.run_main(sub, "--root", top)
                self.assertEqual((got[0], got[2]), (0, ""), got)
                self.assertEqual(os.path.lexists(os.path.join(top, rel)), sub == "apply")
                if sub == "apply":
                    self.assertEqual(self.read(top, rel), make())

    def test_plan_block_third_read_unreadable(self):  # SG4-E, F-20261215-shge: the re-read of an absent block file after managed.plan fails
        # the ManagedError arm of the third read in _plan_blocks gives ``(), [str(e)], []`` as the first read's arm does: refused, nothing written
        real, real_plan = managed._inspect, managed.plan
        for (rel, make), sub in itertools.product(self.BLOCK_FILES, ("plan", "apply")):
            with self.subTest(file=rel, sub=sub):
                top = self.fresh("shge-third-%s-%s" % (rel.strip("."), sub))
                path, (other, other_make) = os.path.join(top, rel), self.other_block_file(rel)
                os.unlink(path)
                commit_all(top, "no block file")
                planned, reads, text = [], [], CANNOT_READ % rel

                def spy(root, p):
                    if p == rel:
                        reads.append(bool(planned))
                        if planned:  # the read after managed.plan returned: only _plan_blocks's third read
                            raise managed.ManagedError(text)
                    return real(root, p)

                def plan_spy(*a, **kw):
                    done = real_plan(*a, **kw)
                    planned.append(True)
                    return done
                with mock.patch.object(managed, "_inspect", side_effect=spy), mock.patch.object(managed, "plan", side_effect=plan_spy), \
                        FakeChecks() as fc:
                    got = self.run_main(sub, "--root", top)
                self.assertEqual(got, (1, CK_REFUSED % text, ""))
                self.assertEqual((reads[0], reads[-1], reads.count(True)), (False, True, 1))
                self.assertEqual((fc.calls, os.path.lexists(path), self.read(top, other)), ([], False, other_make()))

    def test_plan_block_root_swapped_while_planning(self):  # HR, F-20261215-shge: a block file has no parent below the root, the root is the parent
        # not this finding's class (the file is read as text at both reads): what upgrade does when the root becomes a symlink between them
        real = managed._inspect
        for sub in ("plan", "apply"):
            with self.subTest(sub=sub):
                top = self.fresh("shge-root-" + sub)
                put(os.path.join(top, CLAUDE_MD), claude_block("0.0.9"))
                commit_all(top, "old block")
                moved, seen = top + "-moved", []

                def spy(root, path):
                    state = real(root, path)
                    if path == CLAUDE_MD and not seen:  # upgrade's own read of ``old``: the root becomes a symlink to the moved tree
                        seen.append(state)
                        os.rename(top, moved)
                        os.symlink(moved, top)
                    return state
                with mock.patch.object(managed, "_inspect", side_effect=spy), FakeChecks() as fc:
                    got = self.run_main(sub, "--root", top)
                self.assertEqual((got, fc.calls, seen), ((1, CK_REFUSED % "root: is a symbolic link or not a directory", ""), [], [("text", claude_block("0.0.9"))]))
                self.assertEqual(self.read(moved, CLAUDE_MD), claude_block("0.0.9"))
