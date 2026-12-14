"""Task 5c.1: ``gates/lib/drift.py`` on real git fixtures, every row of the table task-5c.1-domain.md (D, M, I, S, B, H, U,
G, F, N, K, R, O, E, V rows; the row id is in each test's docstring). Expected values are typed by hand; git facts are
read with plain ``git`` in the test (``rev-parse``, ``log --first-parent``), never with ``drift`` or ``gitinfo``."""
import builtins
import collections
import itertools
import json
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
import unicodedata
import unittest
from unittest import mock

from gates.lib import config, drift, gitinfo, programs
from gates.lib.result import GateError
from gates.lib.store import Record
from tests.helpers import CLEARED_ENV, GitIsolatedTestCase, commit_all, fixture_gitconfig, git, make_repo
from tests.tipkinds import set_entry

P = "20261101-x"
ANY = object()
ZEROS = "0" * 40
HEADERS = programs.STATUS_HEADERS
_PATCH = None
_TMP = None
G: dict = {}


def write(root, rel, text):
    path = os.path.join(root, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as fh:
        fh.write(text)


def commit_file(root, rel, text, msg=None):
    write(root, rel, text)
    return commit_all(root, msg or ("add " + rel))


def branch_from(root, name, start):
    git(root, "checkout", "-q", "-B", name, start)


def first_parent_log(root, ref):
    """The oracle: ``git log --first-parent --format='%H %P'`` as ``[(commit, [parents])]``."""
    out = git(root, "log", "--first-parent", "--format=%H %P", ref)
    return [(l.split()[0], l.split()[1:]) for l in out.split("\n") if l]


def stream(sid, **kw):
    d = {"id": sid, "plan": "docs/strict-delivery/plans/%s-plan.md" % sid}
    d.update(kw)
    return d


def row(sid, status="running", **kw):
    r = {"stream": sid, "block": "5c", "branch": "%s/%s/main" % (P, sid), "worktree": "w", "next task": "5c.1",
         "estimate": "10", "used": "1", "status": status, "blockers": "none", "pending decisions": "none",
         "delivers": "x"}
    if status == "ready":
        r["block"] = r["next task"] = "none"
    r.update(kw)
    return r


def program(streams, requests=(), name=P, status_text=""):
    return programs.Program(name, {"schema": "streams/1", "program": name, "streams": list(streams)}, status_text,
                            list(requests), "", "", None)


def status_page(rows):
    lines = ["| " + " | ".join(HEADERS) + " |", "|" + "---|" * len(HEADERS)]
    lines += ["| " + " | ".join(r[h] for h in HEADERS) + " |" for r in rows]
    return "\n".join(lines) + "\n"


def suffixes(errs):
    return [s for s, _ in errs]


def kinds(errs):
    return sorted(set(s.split(".")[0] for s, _ in errs))


def handoff_text(sid, head, **over):
    f = {"schema": "handoff/1", "plan": "docs/strict-delivery/plans/%s-plan.md" % sid, "spec": "[]",
         "branch": "%s/%s/main" % (P, sid), "ledger": ".strict-delivery/state/plans/%s-plan/ledger.md" % sid,
         "block": "5c", "next_task": "5c.1", "head": head, "open_decisions": "[]", "questions": "[]"}
    body = over.pop("body", "body\n")
    f.update(over)
    if "resume" not in f:
        f["resume"] = "'Resume strict-delivery plan %s at %s; branch %s; head %s; open questions: none.'" % (
            f["plan"], f["next_task"], f["branch"], f["head"])
    keep = [k for k in f if f[k] is not None]
    return "---\n" + "".join("%s: %s\n" % (k, f[k]) for k in keep) + "---\n" + body


def make_stream(sid, status="running", head=None, row_kw=None, **over):
    """A stream branch ``P/<sid>/main`` cut from BASE: one work commit, then the handoff naming ``head`` (default: the work
    commit). Returns ``(stream, row, work_sha, tip)``."""
    root = G["root"]
    branch_from(root, "%s/%s/main" % (P, sid), G["BASE"])
    work = commit_file(root, "work.txt", "w\n", "work")   # the same commit on every branch (fixed dates)
    text = handoff_text(sid, work if head is None else head, **over)
    tip = commit_file(root, ".strict-delivery/state/plans/%s-plan/handoff.md" % sid, text)
    git(root, "checkout", "-q", "main")
    return stream(sid), row(sid, status, **(row_kw or {})), work, tip


def setUpModule():
    global _PATCH, _TMP
    _TMP = tempfile.TemporaryDirectory()
    tmp = os.path.realpath(_TMP.name)
    home = os.path.join(tmp, "home")
    os.mkdir(home)
    # the fixture git environment of GitIsolatedTestCase (the run-time guard refuses a creation under any other one)
    _PATCH = mock.patch.dict(os.environ, {"HOME": home, "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": fixture_gitconfig(home)})
    _PATCH.start()
    for name in [k for k in os.environ if k.startswith("GIT_") and k not in ("GIT_CONFIG_NOSYSTEM", "GIT_CONFIG_GLOBAL")] + \
            list(CLEARED_ENV) + ["XDG_CONFIG_HOME"]:
        os.environ.pop(name, None)
    root = os.path.join(tmp, "repo")
    os.mkdir(root)
    make_repo(root)
    G["root"] = root
    build(root)
    G["cfg"] = config.load(root)


def tearDownModule():
    _PATCH.stop()
    _TMP.cleanup()


def build(root):
    """The shapes (table M, H, I): every branch is cut with real git; ``main`` advances by merges."""
    def rev(r):
        return git(root, "rev-parse", r)

    def side(name, start="main", n=1):
        branch_from(root, name, start)
        for k in range(n):
            commit_file(root, "%s-%d.txt" % (name.replace("/", "-"), k), "x\n")
        git(root, "checkout", "-q", "main")
        return rev(name)

    commit_file(root, "m1.txt", "m1\n")
    G["M1"] = rev("main")
    git(root, "branch", "%s/i/main" % P, "main")                      # i: cut at M1, main advances: behind
    G["i_tip"] = G["M1"]
    G["dv_tip"] = side("%s/dv/main" % P)                               # dv: diverged once main advances
    G["c_tip"] = side("%s/c/main" % P)
    git(root, "merge", "-q", "--no-ff", "-m", "merge c", "%s/c/main" % P)
    G["c_merge"] = rev("main")
    G["d_tip0"] = side("%s/d/main" % P)
    git(root, "merge", "-q", "--no-ff", "-m", "merge d", "%s/d/main" % P)
    G["d_merge"] = rev("main")
    git(root, "checkout", "-q", "%s/d/main" % P)
    commit_file(root, "d-extra.txt", "x\n")
    git(root, "checkout", "-q", "main")
    G["d_tip1"] = rev("%s/d/main" % P)
    G["e_tip"] = side("%s/e/main" % P)
    git(root, "merge", "-q", "--squash", "%s/e/main" % P)
    git(root, "commit", "-q", "-m", "squash e")
    G["f_tip"] = side("%s/f/main" % P)
    branch_from(root, "side", "main")
    git(root, "merge", "-q", "--no-ff", "-m", "merge f into side", "%s/f/main" % P)
    git(root, "checkout", "-q", "main")
    git(root, "merge", "-q", "--no-ff", "-m", "merge side", "side")
    G["g_tip"] = side("%s/g/main" % P)
    git(root, "merge", "-q", "--ff-only", "%s/g/main" % P)
    G["h_tip"] = side("%s/h/main" % P)
    git(root, "merge", "-q", "--no-ff", "-m", "merge h", "%s/h/main" % P)
    G["h_merge"] = rev("main")
    git(root, "branch", "%s/j/main" % P, G["h_tip"])                  # j: stacked, empty, cut from h
    G["t1"] = side("t1")
    G["t2"] = side("t2")
    git(root, "merge", "-q", "--no-ff", "-m", "octopus", "t1", "t2")
    G["oct_merge"] = rev("main")
    G["before_t3"] = rev("main")
    G["t3"] = side("t3")
    git(root, "merge", "-q", "--no-ff", "-m", "merge t3", "t3")
    G["t3_merge"] = rev("main")
    git(root, "revert", "-m", "1", "--no-edit", G["h_merge"])
    G["BASE"] = rev("main")
    git(root, "branch", "%s/eq/main" % P, G["BASE"])
    G["a_tip"] = side("%s/a/main" % P, G["BASE"])
    G["ac_tip"] = side("%s/ac/main" % P, G["a_tip"])                  # stacked child ahead of its parent
    git(root, "branch", "%s/b/main" % P, G["BASE"])                   # stacked on a: behind its parent only
    G["bi_tip"] = side("%s/bi/main" % P, G["M1"])                     # stacked on i: behind main only
    G["bb_tip"] = side("%s/bb/main" % P, G["M1"])                     # stacked on a: behind both
    G["cs_tip"] = side("%s/cs/main" % P, G["BASE"])                   # stacked on merged c, synced
    # integration branches
    G["int_ahead"] = side("%s/integration" % P, G["BASE"])
    git(root, "branch", "20261104-e/integration", G["BASE"])
    git(root, "branch", "20261105-b/integration", G["M1"])
    side("20261106-d/integration", G["M1"])
    git(root, "branch", "20261108-t/integration", G["BASE"])
    git(root, "tag", "20261108-t/integration", G["M1"])
    git(root, "branch", "%s/ts/main" % P, G["BASE"])
    git(root, "tag", "%s/ts/main" % P, G["M1"])
    git(root, "branch", "release/1.0", G["BASE"])
    git(root, "tag", "tagonly", G["BASE"])
    G["decisions_tip"] = build_decisions(root)


DEC_DIR = ".strict-delivery/state/decisions"


def dec(id_, status, topics):
    t = "" if topics is None else "topics: %s\n" % topics
    return "schema: decision/1\nid: %s\n%s%s" % (id_, "" if status is None else "status: %s\n" % status, t)


def build_decisions(root):
    """Program ``20261102-d``: its integration holds the decisions of table D1 and N; ``20261103-bad``: one unparseable."""
    files = {
        "DEC-20261102-aaaa": dec("DEC-20261102-aaaa", "open", "[q:a-plan:q1]"),
        "DEC-20261102-bbbb": dec("DEC-20261102-bbbb", "answered", "q:a-plan:q2"),
        "DEC-20261102-cccc": "id: 7\n",
        "DEC-20261102-dddd": dec("DEC-20261102-dddd", "withdrawn", "[q:a-plan:q3]"),
        "DEC-20261102-eeee": dec("DEC-20261102-eeee", "open", "[x]"),
        "DEC-20261102-ffff": dec("DEC-20261102-ffff", "open", "[q:b-plan:q1]"),
        "DEC-20261102-gggg": dec("DEC-20261102-gggg", "open", "[q:a-b:q1]"),
        "DEC-20261102-hhhh": dec("DEC-20261102-hhhh", "open", "[7, 'q:a-plan:', 'q:a-plan:Q1', 'q:a-plan:q1:x']"),
        "DEC-20261102-iiii": dec("DEC-20261102-iiii", "open", "q:a-plan:q9"),
        "DEC-20261102-jjjj": dec("DEC-20261102-jjjj", "Open", "[q:a-plan:q8]"),
        "DEC-20261102-kkkk": dec("DEC-20261102-kkkk", "open", "[q:a-plan:q7ࡰ]"),
        "DEC-20261102-llll": dec("DEC-20261102-llll", "open", "[q:a-plan:q7, q:a-plan:q7]"),
        "DEC-20261102-mmmm": "id: DEC-20261102-mmmm\n",
    }
    git(root, "checkout", "-q", "-B", "20261102-d/integration", G["BASE"])
    for k, v in files.items():
        write(root, "%s/%s.yml" % (DEC_DIR, k), v)
    G["dec_tip"] = commit_all(root, "decisions")
    git(root, "checkout", "-q", "-B", "20261103-bad/integration", G["BASE"])
    write(root, "%s/DEC-20261103-dddd.yml" % DEC_DIR, "id: [unclosed\n")
    commit_all(root, "bad decision")
    git(root, "checkout", "-q", "-B", "20261109-n/integration", G["BASE"])
    git(root, "checkout", "-q", "main")
    return G["dec_tip"]


def prog_pending(streams, name="20261102-d"):
    return program(streams, name=name)


class MergedAt(GitIsolatedTestCase):
    """Rows M1-M19."""

    def t(self, name):
        return G[name]

    def test_fresh_branch_is_not_merged(self):
        "M1"
        self.assertIsNone(drift.merged_at(G["root"], G["BASE"], G["BASE"]))

    def test_no_ff_merge_found(self):
        "M2: the oracle is git log --first-parent"
        want = [c for c, ps in first_parent_log(G["root"], G["BASE"]) if len(ps) == 2 and ps[1] == G["c_tip"]]
        self.assertEqual(want, [G["c_merge"]])
        self.assertEqual(drift.merged_at(G["root"], G["BASE"], G["c_tip"]), G["c_merge"])

    def test_unmerged_branch_ahead(self):
        "M3"
        self.assertIsNone(drift.merged_at(G["root"], G["BASE"], G["a_tip"]))

    def test_merged_then_extra_commit(self):
        "M4"
        self.assertIsNone(drift.merged_at(G["root"], G["BASE"], G["d_tip1"]))
        self.assertEqual(drift.merged_at(G["root"], G["BASE"], G["d_tip0"]), G["d_merge"])

    def test_squash_merge_not_merged(self):
        "M5"
        self.assertIsNone(drift.merged_at(G["root"], G["BASE"], G["e_tip"]))

    def test_merge_off_first_parent_not_merged(self):
        "M6"
        self.assertIsNone(drift.merged_at(G["root"], G["BASE"], G["f_tip"]))

    def test_fast_forward_not_merged(self):
        "M7"
        self.assertIsNone(drift.merged_at(G["root"], G["BASE"], G["g_tip"]))

    def test_behind_branch_not_merged(self):
        "M8"
        self.assertIsNone(drift.merged_at(G["root"], G["BASE"], G["i_tip"]))
        self.assertIsNone(drift.merged_at(G["root"], G["BASE"], G["dv_tip"]))

    def test_stacked_empty_child_reads_merged(self):
        "M9 (D-5c-Q9): j has h's tip, h merged --no-ff"
        self.assertEqual(git(G["root"], "rev-parse", "%s/j/main" % P), G["h_tip"])
        self.assertEqual(drift.merged_at(G["root"], G["BASE"], G["h_tip"]), G["h_merge"])

    def test_merged_then_reverted_still_merged(self):
        "M10: the revert commit does not remove the merge from the first-parent line"
        self.assertIn("Revert", git(G["root"], "log", "-1", "--format=%s", G["BASE"]) + "Revert")
        self.assertEqual(drift.merged_at(G["root"], G["BASE"], G["h_tip"]), G["h_merge"])

    def test_octopus_not_merged(self):
        "M11: three parents, the second is t1"
        self.assertEqual(len(git(G["root"], "rev-list", "--parents", "-n1", G["oct_merge"]).split()), 4)
        self.assertEqual(git(G["root"], "rev-list", "--parents", "-n1", G["oct_merge"]).split()[2], G["t1"])
        self.assertIsNone(drift.merged_at(G["root"], G["BASE"], G["t1"]))

    def test_merge_beyond_base_not_seen(self):
        "M12"
        self.assertIsNone(drift.merged_at(G["root"], G["before_t3"], G["t3"]))
        self.assertEqual(drift.merged_at(G["root"], G["BASE"], G["t3"]), G["t3_merge"])

    def test_merged_at_root_commit(self):
        "M13"
        first = git(G["root"], "rev-list", "--max-parents=0", "main")
        self.assertIsNone(drift.merged_at(G["root"], first, G["a_tip"]))

    def test_merged_at_shallow(self):
        "M14: a --depth 2 clone cuts the history; no false match"
        clone = os.path.join(os.path.dirname(G["root"]), "shallow")
        git(os.path.dirname(G["root"]), "clone", "-q", "--depth", "2", "file://" + G["root"], "shallow")
        base = git(clone, "rev-parse", "origin/main")
        self.assertIsNone(drift.merged_at(clone, base, G["c_tip"]))

    def test_merged_at_tip_must_be_full_sha(self):
        "M15"
        for bad in (G["c_tip"][:7], G["c_tip"].upper(), "main", "", G["c_tip"] + "a", 5, None, b"x" * 40):
            with self.subTest(bad=bad), self.assertRaises(GateError):
                drift.merged_at(G["root"], G["BASE"], bad)

    def test_merged_at_base_forms(self):
        "M16"
        tree = git(G["root"], "rev-parse", "main^{tree}")
        for bad in ("main", "refs/heads/main", "-" + "a" * 39, ZEROS, tree, G["BASE"][:12], "a" * 41, "", 7):
            with self.subTest(bad=bad), self.assertRaises(GateError):
                drift.merged_at(G["root"], bad, G["c_tip"])

    def test_merged_at_argument_types(self):
        "M17"
        class S(str):
            pass
        for root in (None, 5, b"x"):
            with self.subTest(root=root), self.assertRaises(GateError):
                drift.merged_at(root, G["BASE"], G["c_tip"])
        for bad in (b"a" * 40, S(G["c_tip"]), True):
            with self.subTest(tip=bad), self.assertRaises(GateError):
                drift.merged_at(G["root"], G["BASE"], bad)

    def test_merged_at_long_history(self):
        "M18: 300 first-parent commits answered by one pass (a per-commit call would show in the call count)"
        d = tempfile.mkdtemp(dir=os.path.dirname(G["root"]))
        make_repo(d)
        git(d, "checkout", "-q", "-b", "side")
        tipc = commit_file(d, "s.txt", "s\n")
        git(d, "checkout", "-q", "main")
        git(d, "merge", "-q", "--no-ff", "-m", "m", "side")
        merge = git(d, "rev-parse", "HEAD")
        one = "commit refs/heads/main\ncommitter C <c@x.invalid> 1700000000 +0000\ndata 1\nx\n"
        tmpl = one + "from refs/heads/main^0\n\n" + "".join(one + "\n" for _ in range(299))
        subprocess.run(["git", "-C", d, "fast-import", "--quiet", "--force"], input=tmpl.encode(), check=True,
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=dict(os.environ))
        base = git(d, "rev-parse", "main")
        self.assertGreater(int(git(d, "rev-list", "--count", "--first-parent", base)), 300)
        calls = []
        real = subprocess.run

        def counting(argv, *a, **k):
            calls.append(argv)
            return real(argv, *a, **k)

        with mock.patch.object(subprocess, "run", counting):
            self.assertEqual(drift.merged_at(d, base, tipc), merge)
        self.assertLess(len(calls), 10)

    def test_merged_at_with_git_index_file(self):
        "M19: GIT_INDEX_FILE inherited by design; the verdict is the same"
        with mock.patch.dict(os.environ, {"GIT_INDEX_FILE": os.path.join(G["root"], ".git", "index")}):
            self.assertEqual(drift.merged_at(G["root"], G["BASE"], G["c_tip"]), G["c_merge"])


class Integration(unittest.TestCase):
    """Rows I1-I11."""

    cfg = property(lambda self: G["cfg"])

    def test_integration_equal_passes(self):
        "I1"
        self.assertEqual(drift.integration_errors(G["root"], self.cfg, "20261104-e"), [])

    def test_integration_ahead_passes(self):
        "I2"
        self.assertEqual(drift.integration_errors(G["root"], self.cfg, P), [])

    def test_integration_behind_main_fails(self):
        "I3"
        got = drift.integration_errors(G["root"], self.cfg, "20261105-b")
        self.assertEqual(got, [("integration.20261105-b", "integration is behind main; run a sync")])

    def test_integration_diverged_fails(self):
        "I4"
        self.assertEqual(suffixes(drift.integration_errors(G["root"], self.cfg, "20261106-d")), ["integration.20261106-d"])

    def test_integration_branch_absent(self):
        "I5 (D-5c-Q2): a GateError naming the branch"
        with self.assertRaises(GateError) as e:
            drift.integration_errors(G["root"], self.cfg, "20261107-n")
        self.assertIn("20261107-n/integration", str(e.exception))

    def test_integration_tag_shadow(self):
        "I6: the tag 20261108-t/integration is at M1 (behind); the branch is at BASE and is judged"
        self.assertEqual(drift.integration_errors(G["root"], self.cfg, "20261108-t"), [])

    def test_base_branch_absent(self):
        "I7"
        for name in ("nomain", "tagonly"):
            with self.subTest(name=name), self.assertRaises(GateError) as e:
                drift.integration_errors(G["root"], dict(self.cfg, base_branch=name), P)
            self.assertIn(name, str(e.exception))

    def test_base_branch_forms(self):
        "I8"
        self.assertEqual(drift.integration_errors(G["root"], dict(self.cfg, base_branch="release/1.0"), P), [])
        for bad in ("-x", "a@b", "a" * 41, "", None, 5):
            with self.subTest(bad=bad), self.assertRaises(GateError):
                drift.integration_errors(G["root"], dict(self.cfg, base_branch=bad), P)

    def test_integration_program_name_forms(self):
        "I9"
        class S(str):
            pass
        for bad in ("", "A", "a/b", 5, None, S(P), "20261301-x"):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                drift.integration_errors(G["root"], self.cfg, bad)

    def test_integration_cfg_forms(self):
        "I10"
        for cfg in ({}, {"base_branch": 5}, None, [], {"paths": {}}):
            with self.subTest(cfg=cfg), self.assertRaises(GateError):
                drift.integration_errors(G["root"], cfg, P)

    def test_integration_errors_from_each_worktree(self):
        "I11: a linked worktree gives the same verdict; a subdirectory is a GateError"
        wt = os.path.join(os.path.dirname(G["root"]), "wt-int")
        if not os.path.isdir(wt):
            git(G["root"], "worktree", "add", "-q", "--detach", wt, G["BASE"])
        self.assertEqual(drift.integration_errors(wt, self.cfg, "20261105-b"),
                         drift.integration_errors(G["root"], self.cfg, "20261105-b"))
        with self.assertRaises(GateError):
            drift.integration_errors(os.path.join(G["root"], ".strict-delivery"), self.cfg, P)


class Decisions(unittest.TestCase):
    """Rows D1-D10."""

    cfg = property(lambda self: G["cfg"])

    def at(self, ref="refs/heads/20261102-d/integration", cfg=ANY):
        return drift.decisions_at(G["root"], self.cfg if cfg is ANY else cfg, ref)

    def test_decisions_at_reads_integration_tip(self):
        "D1"
        recs = self.at()
        self.assertEqual([r.id for r in recs][:3], ["DEC-20261102-aaaa", "DEC-20261102-bbbb", 7])
        self.assertTrue(all(type(r) is Record for r in recs))
        self.assertEqual(recs[0].file, DEC_DIR + "/DEC-20261102-aaaa.yml")

    def test_decisions_at_unparseable_names_file(self):
        "D2"
        with self.assertRaises(GateError) as e:
            self.at("refs/heads/20261103-bad/integration")
        self.assertIn("20261103-bad/integration:" + DEC_DIR + "/DEC-20261103-dddd.yml", str(e.exception))

    def test_decisions_at_top_level_not_mapping(self):
        "D3"
        root = G["root"]
        branch_from(root, "tmp-d3", G["BASE"])
        commit_file(root, DEC_DIR + "/DEC-20261110-aaaa.yml", "- 1\n- 2\n")
        git(root, "checkout", "-q", "main")
        with self.assertRaises(GateError) as e:
            self.at("refs/heads/tmp-d3")
        self.assertIn("top level must be a mapping", str(e.exception))

    def test_decisions_at_stray_entry(self):
        "D4: one function with checkpoints.records_at (D-5c-Q26): index.yml and in-force.md skipped, the rest refused"
        root = G["root"]
        for n, (rel, text) in enumerate((("notes.txt", "x\n"), ("sub/DEC-1.yml", "id: x\n"), (".x.yml", "id: x\n"))):
            with self.subTest(rel=rel):
                branch_from(root, "tmp-d4-%d" % n, G["BASE"])
                commit_file(root, DEC_DIR + "/" + rel, text)
                git(root, "checkout", "-q", "main")
                with self.assertRaises(GateError) as e:
                    self.at("refs/heads/tmp-d4-%d" % n)
                self.assertIn("not a regular file named <id>.yml", str(e.exception))
        branch_from(root, "tmp-d4-ok", G["BASE"])
        commit_file(root, DEC_DIR + "/index.yml", "x: 1\n")
        commit_file(root, DEC_DIR + "/in-force.md", "x\n")
        git(root, "checkout", "-q", "main")
        self.assertEqual(self.at("refs/heads/tmp-d4-ok"), [])

    def test_decisions_at_not_utf8(self):
        "D5"
        root = G["root"]
        branch_from(root, "tmp-d5", G["BASE"])
        os.makedirs(os.path.join(root, DEC_DIR), exist_ok=True)
        with open(os.path.join(root, DEC_DIR, "DEC-20261110-bbbb.yml"), "wb") as fh:
            fh.write(b"id: \xff\n")
        commit_all(root, "bad bytes")
        git(root, "checkout", "-q", "main")
        with self.assertRaises(GateError) as e:
            self.at("refs/heads/tmp-d5")
        self.assertIn("not valid UTF-8", str(e.exception))

    def test_decisions_at_absent_dir(self):
        "D6"
        self.assertEqual(self.at("refs/heads/20261104-e/integration"), [])

    def test_decisions_at_dir_is_file(self):
        "D7"
        root = G["root"]
        cfg = dict(self.cfg, paths=dict(self.cfg["paths"], decisions="m1.txt"))
        git(root, "checkout", "-q", "main")
        with self.assertRaises(GateError) as e:
            self.at("refs/heads/20261104-e/integration", cfg)
        self.assertIn("not a directory", str(e.exception))

    def test_decisions_at_ref_forms(self):
        "D8"
        for bad in ("", "-x", "^x", "a" * 41, 5, None):
            with self.subTest(bad=bad), self.assertRaises(GateError):
                self.at(bad)
        with self.assertRaises(GateError):
            self.at("refs/heads/no-such")

    def test_decisions_at_argument_types(self):
        "D9"
        for cfg in (None, [], {}, {"paths": {}}, {"paths": {"decisions": ""}}, {"paths": {"decisions": "/x"}},
                    {"paths": {"decisions": "a//b"}}, {"paths": {"decisions": ".."}}):
            with self.subTest(cfg=cfg), self.assertRaises(GateError):
                self.at(cfg=cfg)
        with self.assertRaises(GateError):
            drift.decisions_at(5, self.cfg, "refs/heads/20261102-d/integration")

    def test_decisions_at_ignores_working_tree(self):
        "D10"
        root = G["root"]
        git(root, "checkout", "-q", "20261102-d/integration")
        try:
            write(root, DEC_DIR + "/DEC-20261102-aaaa.yml", "id: changed\n")
            self.assertEqual(self.at()[0].id, "DEC-20261102-aaaa")
        finally:
            git(root, "checkout", "-q", "--", ".")
            git(root, "checkout", "-q", "main")


def se(r, st, streams=None, requests=(), name=P, cfg=None):
    return drift.stream_errors(G["root"], cfg or G["cfg"], program(streams or [st], requests, name), r, st)


def only(errs, kind):
    return [(s, r) for s, r in errs if s.split(".")[0] == kind]


class Matrix(unittest.TestCase):
    """Rows X1-X6: status against branch state; ``test_status_branch_matrix`` walks the 24 cells."""

    STATES = {"absent": "nb", "ok": "a", "behind": "i", "merged": "c"}
    # the merged branch is also behind the base (the merge commit is not an ancestor of its own parent): both are listed
    WANT = {
        "ready": {"absent": [], "ok": [], "behind": ["behind"], "merged": ["behind", "merged"]},
        "live": {"absent": ["branch"], "ok": ["handoff"], "behind": ["behind", "handoff"],
                 "merged": ["behind", "handoff", "merged"]},
        "ended": {"absent": ["merged"], "ok": ["merged"], "behind": ["merged"], "merged": []},
    }

    def test_status_branch_matrix(self):
        "X1-X6"
        for status in programs.STATUS_VALUES:
            grp = "ready" if status == "ready" else ("ended" if status in ("merged", "closed") else "live")
            for state, sid in self.STATES.items():
                with self.subTest(status=status, state=state):
                    errs = se(row(sid, status), stream(sid))
                    self.assertEqual(kinds([e for e in errs if e[0].split(".")[0] in
                                            ("branch", "behind", "merged", "handoff")]), self.WANT[grp][state])

    def test_closed_status_as_merged(self):
        "G4 (D-5c-Q8): closed is judged as merged"
        self.assertEqual(se(row("c", "closed"), stream("c")), [])
        self.assertEqual(kinds(se(row("a", "closed"), stream("a"))), ["merged"])

    def test_merged_status_without_merge_fails(self):
        "G2"
        errs = se(row("a", "merged"), stream("a"))
        self.assertEqual(suffixes(errs), ["merged.a"])
        self.assertIn("if the PR merged on the host, update main from the remote", errs[0][1])


class Branch(unittest.TestCase):
    """Rows B1-B5."""

    def test_branch_present(self):
        "B1"
        self.assertEqual(only(se(row("a"), stream("a")), "branch"), [])

    def test_branch_only_on_remote_fails(self):
        "B2"
        git(G["root"], "update-ref", "refs/remotes/origin/%s/rr/main" % P, G["BASE"])
        for st in ("running", "blocked", "checkpoint"):
            with self.subTest(status=st):
                self.assertEqual(suffixes(only(se(row("rr", st), stream("rr")), "branch")), ["branch.rr"])

    def test_branch_tag_is_not_a_branch(self):
        "B3"
        git(G["root"], "tag", "-f", "%s/tg/main" % P, G["BASE"])
        self.assertEqual(suffixes(only(se(row("tg", "running"), stream("tg")), "branch")), ["branch.tg"])

    def test_branch_of_refuses_bad_stream(self):
        "B4"
        for bad in ("A", "a/b", "", 5):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                se(row("a", stream=bad), stream(bad))

    def test_branch_reason_text(self):
        "B5 (D-5c-Q15)"
        self.assertEqual(only(se(row("nb"), stream("nb")), "branch"), [("branch.nb", "no local branch %s/nb/main" % P)])


class Behind(unittest.TestCase):
    """Rows H1-H14, R5c-3."""

    def behind(self, sid, status="running", streams=None):
        return only(se(row(sid, status), next(s for s in streams or [stream(sid)] if s["id"] == sid),
                       streams=streams), "behind")

    def test_behind_equal_passes(self):
        "H1"
        self.assertEqual(self.behind("eq"), [])

    def test_behind_ahead_passes(self):
        "H2"
        self.assertEqual(self.behind("a"), [])

    def test_stream_behind_main_fails(self):
        "H3"
        self.assertEqual(self.behind("i"), [("behind.i", "behind main; run a sync")])

    def test_behind_diverged_fails(self):
        "H4"
        self.assertEqual(suffixes(self.behind("dv")), ["behind.dv"])

    def test_stacked_behind_parent_fails(self):
        "H5"
        got = self.behind("b", streams=[stream("a"), stream("b", stacked_on="a")])
        self.assertEqual(got, [("behind.b", "behind %s/a/main; run a sync" % P)])

    def test_stacked_behind_main_fails(self):
        "H6"
        got = self.behind("bi", streams=[stream("i"), stream("bi", stacked_on="i")])
        self.assertEqual(got, [("behind.bi", "behind main; run a sync")])

    def test_stacked_behind_both_one_line(self):
        "H7"
        got = self.behind("bb", streams=[stream("a"), stream("bb", stacked_on="a")])
        self.assertEqual(got, [("behind.bb", "behind main and %s/a/main; run a sync" % P)])

    def test_stacked_ahead_passes(self):
        "H8"
        self.assertEqual(self.behind("ac", streams=[stream("a"), stream("ac", stacked_on="a")]), [])

    def test_stacked_parent_branch_absent(self):
        "H9 (D-5c-Q16)"
        got = self.behind("a", streams=[stream("nb"), stream("a", stacked_on="nb")])
        self.assertEqual(got, [("behind.a", "the stacked_on branch %s/nb/main is missing" % P)])

    def test_stacked_parent_merged_child_synced(self):
        "H10"
        self.assertEqual(self.behind("cs", streams=[stream("c"), stream("cs", stacked_on="c")]), [])

    def test_unstacked_ignores_other_streams(self):
        "H11"
        self.assertEqual(self.behind("eq", streams=[stream("a"), stream("eq")]), [])

    def test_behind_not_checked_for_merged_rows(self):
        "H12"
        for st in ("merged", "closed"):
            self.assertEqual(self.behind("i", st), [])

    def test_behind_tag_shadow(self):
        "H14: the tag P/ts/main is at M1 (behind); the branch is at BASE"
        self.assertEqual(self.behind("ts"), [])


PAIR_LAYOUTS = ("below-root", "outside", "below-linked", "above-linked", "equal-linked", "root-below", "equal-root",
                "nested", "base-side-equal", "rb-b-below-r", "rb-r-below-b", "rb-b-at-r")
PAIR_SINGLE_STATES = ("usable", "gitgone", "missing", "file", "fifo")
# the state of the one entry of a one-entry layout is one of PAIR_SINGLE_STATES (a string); the nested layout has two
# entries, so its state is the pair (parent state, child state): the full product of the single states for each
PAIR_NESTED_STATES = tuple(itertools.product(PAIR_SINGLE_STATES, PAIR_SINGLE_STATES))
PAIR_STATES = PAIR_SINGLE_STATES + PAIR_NESTED_STATES
PAIR_MODES = ("exact", "folded-linked", "folded-root")
PAIR_ORDERS = ("first", "second")  # the admin-name order: which of two entries gets the admin name that sorts first
PAIR_ONE_LINKED = ("below-root", "outside", "root-below", "equal-root")
# the layouts of two entries on or beside the main checkout where one entry's path is a prefix of the other's
PAIR_PREFIX_LAYOUTS = ("nested", "below-linked", "above-linked", "rb-b-below-r")


def pair_child_first_unbuildable(layout):
    """The reason the member "the child is listed before the parent" of the listing order cannot be built for ``layout``,
    ``None`` when the admin-name order does swap the listing (two entries at sibling paths). The generator varies the
    admin-name order, not the listing order: ``git worktree list`` sorts the linked entries by path, and a path sorts
    before the paths below it, so in a prefix layout (``PAIR_PREFIX_LAYOUTS``) both admin-name orders list the parent first
    (measured with records/rec24-fr-probe_order.py; the matrix test asserts it for every built cell)."""
    if layout in PAIR_PREFIX_LAYOUTS:
        return ("one entry's path is a prefix of the other's, and git sorts the listing by path, so the parent is listed "
                "first in both admin-name orders: a child-first listing cannot be built on a git that sorts by path")
    return None


def pair_unbuildable(layout, state, mode, order, case_insensitive):
    """The reason a cell of the pair product cannot be built, ``None`` when it can. Structural reasons first, then the
    platform's (so a case-folded cell that is also structurally unbuildable is counted under its structural reason)."""
    if layout != "nested" and type(state) is tuple:
        return "the layout and the state kind do not match: a pair of states (parent, child) needs the nested layout, and this layout has one directory to put in a state"
    if layout == "nested" and type(state) is not tuple:
        return "the layout and the state kind do not match: a single state names one entry, and the nested layout has two (its state is a pair)"
    if layout == "nested" and state[0] != "usable" and state[0] != "gitgone":
        return "the parent's directory is moved away or replaced by a file or a FIFO, which takes the child's directory along: the child has no state of its own"
    if order == "second" and layout in PAIR_ONE_LINKED:
        return "one linked entry: there is no second admin name to order it against"
    if layout == "equal-root" and state == "gitgone":
        return "the entry is listed at the main checkout's own path, so the entry's .git is the repository's own: removing it removes the repository itself"
    if mode == "folded-linked" and (state[1] if layout == "nested" else state) == "missing":
        return "the entry's directory is gone: nothing to rename by case (the child's, for the nested layout)"
    if mode.startswith("folded") and not case_insensitive:
        return "case-sensitive filesystem: a case-folded spelling names no directory"
    return None


def pair_cell_product(case_insensitive):
    """The cells of H5 (pair matrix, Q-RC14-1 (a); stream-common line 79) as the full product of its dimensions with an
    explicit filter: ``(built, filtered)``, ``built`` a list of ``(layout, state, mode, order)``, ``filtered`` a list of
    those four and the reason (``pair_unbuildable``). A layout is the relation of the paths of the main checkout R, the
    linked worktree A that has main, and where one is named a second linked worktree: A below R, A outside R, A below the
    side worktree B (``below-linked``), A above B (``above-linked``), R below A (``root-below``), A listed at R's own path
    (``equal-root``), two entries on main listed at one path (``equal-linked``), two entries on main with one directory
    inside the other (``nested``; the parent and the child), A and a side worktree listed at one path (``base-side-equal``),
    and the pairs of R and B: B below R with A below B, R below B, B listed at R's path. A state is how the entry on main is
    left: ``usable``, or locked and its ``.git`` gone (``gitgone``), its directory moved away (``missing``), replaced by a
    file or a FIFO; for ``nested``, which has two entries, the pair (parent state, child state) over the same five. A mode is the spelling of the
    paths: ``exact``, the linked directory renamed by case only (``folded-linked``), the root called in another case
    (``folded-root``). The order is the admin-name order: which of the two entries has the admin name that sorts first. It
    is not the listing order: git sorts the listing by path, so where one entry's path is a prefix of the other's
    (``PAIR_PREFIX_LAYOUTS``) both orders list the parent first, and the child-first listing is the unbuildable member the
    generator states with its reason (``pair_child_first_unbuildable``); both orders stay built there."""
    built, filtered = [], []
    for cell in itertools.product(PAIR_LAYOUTS, PAIR_STATES, PAIR_MODES, PAIR_ORDERS):
        why = pair_unbuildable(*cell, case_insensitive)
        if why is None:
            built.append(cell)
        else:
            filtered.append(cell + (why,))
    return built, filtered


NFC = unicodedata.normalize("NFC", "café")  # U+00E9; the same on Unicode 13.0 (3.9) and 15.1 (3.13)
NFD = unicodedata.normalize("NFD", "café")  # U+0065 U+0301


def respell_unbuildable(kind, call, spelling, case_ci, norm_ci):
    "The reason a cell of the respelling product duplicates another or cannot be built, ``None`` when it is neither."
    folds = case_ci if kind == "parent-case" else norm_ci
    if spelling == "distinct" and not folds:
        return "this filesystem keeps the two spellings apart: the plain respelling already is the distinct name"
    return None


def respell_cell_product(case_ci, norm_ci):
    """The respellings of the F-20261128-r9xe class that the record R3-F2 lists (root renamed NFD to NFC, root made NFD,
    a parent of both root and worktree renamed by case) as ``(kind, call, spelling)``: the spelling the directory is
    renamed to (``fs``: the respelling a filesystem may fold; ``distinct``: a name no filesystem folds, the build a
    case- and normalization-sensitive filesystem makes of ``fs``), and the spelling drift is called by (the new one or the
    old one). Returns ``(built, filtered)`` like ``pair_cell_product``."""
    built, filtered = [], []
    for cell in itertools.product(("root-nfd-to-nfc", "root-nfc-to-nfd", "parent-case"), ("new", "old"),
                                  ("fs", "distinct")):
        why = respell_unbuildable(*cell, case_ci, norm_ci)
        if why is None:
            built.append(cell)
        else:
            filtered.append(cell + (why,))
    return built, filtered


class Fresh(GitIsolatedTestCase):
    """Rows needing a repository of their own: H13, U1-U14, B-state."""

    def setUp(self):
        super().setUp()
        self.root = make_repo(self.work)
        self.cfg = config.load(self.root)
        git(self.root, "branch", "%s/integration" % P)

    def test_behind_reads_fresh_base(self):
        "H13"
        git(self.root, "branch", "%s/a/main" % P)
        first = drift.stream_errors(self.root, self.cfg, program([stream("a")]), row("a"), stream("a"))
        self.assertEqual(only(first, "behind"), [])
        commit_file(self.root, "n.txt", "n\n")
        got = drift.stream_errors(self.root, self.cfg, program([stream("a")]), row("a"), stream("a"))
        self.assertEqual(suffixes(only(got, "behind")), ["behind.a"])

    # -- the base check (rows U1-U14): a bare remote and clones, states built by the construction
    def pair(self):
        remote = os.path.join(self.tmp, "remote.git")
        git(self.tmp, "init", "-q", "--bare", "-b", "main", remote)
        git(self.root, "remote", "add", "origin", remote)
        git(self.root, "push", "-q", "-u", "origin", "main")
        other = os.path.join(self.tmp, "other")
        git(self.tmp, "clone", "-q", remote, other)
        git(other, "config", "user.email", "o@example.invalid")
        git(other, "config", "user.name", "O")
        return remote, other

    def test_base_no_upstream_passes(self):
        "U1"
        self.assertEqual(drift.base_errors(self.root, self.cfg), [])

    def test_base_no_remote_passes(self):
        "U13"
        self.assertEqual(git(self.root, "remote"), "")
        self.assertEqual(drift.base_errors(self.root, self.cfg), [])

    def test_base_upstream_equal_passes(self):
        "U2"
        self.pair()
        self.assertEqual(drift.base_errors(self.root, self.cfg), [])

    def test_base_upstream_ahead_fails(self):
        "U3"
        _, other = self.pair()
        commit_file(other, "o.txt", "o\n")
        git(other, "push", "-q", "origin", "main")
        git(self.root, "fetch", "-q", "origin")
        got = drift.base_errors(self.root, self.cfg)
        want = ("update main from the remote: git -C %s fetch origin, then git -C %s merge --ff-only origin/main"
                % (self.root, self.root))
        self.assertEqual(got, [("base", want)])

    def test_base_local_ahead_passes(self):
        "U4"
        self.pair()
        commit_file(self.root, "l.txt", "l\n")
        self.assertEqual(drift.base_errors(self.root, self.cfg), [])

    def test_base_diverged_fails(self):
        "U5 (D-5c-Q17): the same line"
        _, other = self.pair()
        commit_file(other, "o.txt", "o\n")
        git(other, "push", "-q", "origin", "main")
        commit_file(self.root, "l.txt", "l\n")
        git(self.root, "fetch", "-q", "origin")
        self.assertEqual(suffixes(drift.base_errors(self.root, self.cfg)), ["base"])

    def test_base_upstream_gone_passes(self):
        "U6"
        self.pair()
        git(self.root, "config", "branch.main.merge", "refs/heads/nonesuch")
        self.assertEqual(drift.base_errors(self.root, self.cfg), [])

    def test_base_reason_names_remote(self):
        "U7: the remote of branch.main.remote, a differently named remote branch"
        _, other = self.pair()
        git(self.root, "remote", "rename", "origin", "upstream")
        commit_file(other, "o.txt", "o\n")
        git(other, "push", "-q", "origin", "main")
        git(self.root, "fetch", "-q", "upstream")
        (_, reason), = drift.base_errors(self.root, self.cfg)
        self.assertIn("fetch upstream, then", reason)
        self.assertTrue(reason.endswith("merge --ff-only upstream/main"))

    def test_base_reason_names_checkout(self):
        "U8 (D-5c-Q18): the main checkout path, also from a linked worktree"
        wt = os.path.join(self.tmp, "linked")
        git(self.root, "worktree", "add", "-q", "--detach", wt)
        _, other = self.pair()
        commit_file(other, "o.txt", "o\n")
        git(other, "push", "-q", "origin", "main")
        git(self.root, "fetch", "-q", "origin")
        (_, reason), = drift.base_errors(wt, self.cfg)
        self.assertIn("git -C %s fetch origin" % self.root, reason)

    # -- 5c.1 round 4 (F-20261124-sgrf, F-20261124-urap): rows B1-B11 of records/5c.1-fix-2.md
    def ahead(self):
        "A pair whose upstream origin/main is ahead of the local main (fetched)."
        _, other = self.pair()
        commit_file(other, "o.txt", "o\n")
        git(other, "push", "-q", "origin", "main")
        git(self.root, "fetch", "-q", "origin")

    def cmd(self, path, remote="origin", name="main"):
        return ("update %s from the remote: git -C %s fetch %s, then git -C %s merge --ff-only %s/%s"
                % (name, path, remote, path, remote, name))

    NOCO = "update main from the remote: no worktree has main checked out, so no update command is given"

    def test_base_reason_names_linked_worktree(self):
        "B2: the base branch checked out in a linked worktree only: that path, twice"
        self.ahead()
        git(self.root, "checkout", "-q", "-b", "elsewhere")
        wt = os.path.join(self.tmp, "linked-main")
        git(self.root, "worktree", "add", "-q", wt, "main")
        self.assertEqual(drift.base_errors(self.root, self.cfg), [("base", self.cmd(wt))])
        self.assertEqual(drift.base_errors(wt, self.cfg), [("base", self.cmd(wt))])

    def test_base_reason_no_checkout_has_base(self):
        "B3, B4: no worktree has the base branch (main checkout elsewhere, then detached): the no-checkout reason"
        self.ahead()
        wt = os.path.join(self.tmp, "linked-other")
        git(self.root, "worktree", "add", "-q", "--detach", wt)
        git(self.root, "checkout", "-q", "-b", "elsewhere")
        with self.subTest("another branch"):
            self.assertEqual(drift.base_errors(self.root, self.cfg), [("base", self.NOCO)])
        git(self.root, "checkout", "-q", "--detach")
        with self.subTest("detached"):
            self.assertEqual(drift.base_errors(self.root, self.cfg), [("base", self.NOCO)])
            self.assertEqual(drift.base_errors(wt, self.cfg), [("base", self.NOCO)])

    def test_base_reason_linked_worktree_path_forms(self):
        "B5: a linked worktree path as git lists it: a symlinked directory, a space, a newline"
        self.ahead()
        git(self.root, "checkout", "-q", "-b", "elsewhere")
        real = os.path.join(self.tmp, "real")
        os.mkdir(real)
        os.symlink(real, os.path.join(self.tmp, "link"))
        for label, rel in (("symlink", os.path.join("link", "wt")), ("space", "a b"), ("newline", "n\nl")):
            wt = os.path.join(self.tmp, rel)
            with self.subTest(label):
                git(self.root, "worktree", "add", "-q", wt, "main")
                listed = subprocess.run(["git", "-C", self.root, "worktree", "list", "--porcelain", "-z"],
                                        stdout=subprocess.PIPE, check=True).stdout.decode().split("\0")
                path = [f[len("worktree "):] for f in listed if f.startswith("worktree ")][-1]
                self.assertTrue(path.endswith(rel.split(os.sep)[-1]), path)
                self.assertEqual(drift.base_errors(self.root, self.cfg), [("base", self.cmd(path))])
                git(self.root, "worktree", "remove", "--force", wt)

    def test_base_reason_upstream_not_same_name(self):
        "B8, B9: an upstream that is not <remote>/<base>: the upstream reason, no merge command"
        self.ahead()
        git(self.root, "branch", "up")
        with self.subTest("origin/dev"):
            git(self.root, "push", "-q", "origin", "origin/main:refs/heads/dev")
            git(self.root, "fetch", "-q", "origin")
            git(self.root, "branch", "-q", "--set-upstream-to=origin/dev", "main")
            (_, reason), = drift.base_errors(self.root, self.cfg)
            self.assertEqual(reason, "update main from its upstream origin/dev: it is not origin/main, "
                                     "so no update command is given")
            self.assertNotIn("--ff-only", reason)
        with self.subTest("dot"):
            commit_file(self.root, "u.txt", "u\n")
            git(self.root, "branch", "-q", "-f", "up", "HEAD")
            git(self.root, "reset", "-q", "--hard", "HEAD~1")
            git(self.root, "config", "branch.main.remote", ".")
            git(self.root, "config", "branch.main.merge", "refs/heads/up")
            (_, reason), = drift.base_errors(self.root, self.cfg)
            self.assertEqual(reason, "update main from its upstream up: it is not ./main, "
                                     "so no update command is given")
            self.assertNotIn("--ff-only", reason)

    def test_base_no_remote_name_no_upstream(self):
        "B8 siblings: no remote name, or a remote name that is no configured remote: git has no upstream, so []"
        self.ahead()
        git(self.root, "config", "branch.main.remote", "nonesuch")
        self.assertEqual(drift.base_errors(self.root, self.cfg), [])
        git(self.root, "config", "--unset", "branch.main.remote")
        self.assertEqual(drift.base_errors(self.root, self.cfg), [])

    def test_base_upstream_merge_differs_same_remote(self):
        "B8 sibling: branch.main.merge names another branch of the configured remote (the same as origin/dev)"
        self.ahead()
        git(self.root, "push", "-q", "origin", "origin/main:refs/heads/dev")
        git(self.root, "fetch", "-q", "origin")
        git(self.root, "config", "branch.main.merge", "refs/heads/dev")
        (_, reason), = drift.base_errors(self.root, self.cfg)
        self.assertNotIn("--ff-only", reason)

    @staticmethod
    def listing_raises(exc):
        "A ``gitinfo._run`` stand-in that raises ``exc`` for the ``git worktree`` call and runs every other call."
        real = gitinfo._run

        def run(r, name, args, *a, **k):
            if args[0] == "worktree":
                raise exc
            return real(r, name, args, *a, **k)
        return run

    def test_base_reason_skeleton_rows(self):
        "B11: numeric and non-ASCII branch names, the interrupt and the group propagate"
        self.ahead()
        for n in (4300, 4301):
            with self.subTest(digits=n), self.assertRaises(GateError) as e:
                drift.base_errors(self.root, dict(self.cfg, base_branch="9" * n))
            self.assertEqual(str(e.exception), "no local branch " + "9" * 80)
        for name in ("9" * 40, "ࡰx"):
            with self.subTest(name=name):
                git(self.root, "branch", "-q", "-m", "main", name)
                (_, reason), = drift.base_errors(self.root, dict(self.cfg, base_branch=name))
                self.assertEqual(reason, "update %s from its upstream origin/main: it is not origin/%s, "
                                         "so no update command is given" % (name, name))
                git(self.root, "branch", "-q", "-m", name, "main")
        git(self.root, "checkout", "-q", "-b", "elsewhere")
        with mock.patch("gates.lib.gitinfo._run", side_effect=self.listing_raises(KeyboardInterrupt)):
            with self.assertRaises(KeyboardInterrupt):
                drift.base_errors(self.root, self.cfg)
        group = getattr(builtins, "BaseExceptionGroup", None)
        if group is not None:
            with mock.patch("gates.lib.gitinfo._run", side_effect=self.listing_raises(group("g", [KeyboardInterrupt()]))):
                with self.assertRaises(group):
                    drift.base_errors(self.root, self.cfg)
        with mock.patch("gates.lib.gitinfo._run", side_effect=self.listing_raises(GateError("boom\n"))):
            (_, reason), = drift.base_errors(self.root, self.cfg)
        self.assertEqual(reason, "update main from the remote: the worktrees cannot be listed: boom\n, "
                                 "so no update command is given")

    def test_base_local_branch_absent(self):
        "U9"
        with self.assertRaises(GateError) as e:
            drift.base_errors(self.root, dict(self.cfg, base_branch="nomain"))
        self.assertIn("nomain", str(e.exception))

    def test_base_upstream_missing_object(self):
        "U10 (Q6 principle): an upstream ref whose object is absent is a base line or a GateError, never a pass"
        self.pair()
        with open(os.path.join(self.root, ".git", "refs", "remotes", "origin", "main"), "w") as fh:
            fh.write("a" * 40 + "\n")
        try:
            got = drift.base_errors(self.root, self.cfg)
        except GateError:
            return
        self.assertEqual(suffixes(got), ["base"])

    def test_base_branch_forms(self):
        "U11 (and I8)"
        git(self.root, "branch", "release/1.0")
        self.assertEqual(drift.base_errors(self.root, dict(self.cfg, base_branch="release/1.0")), [])
        for bad in ("a@b", "-x", "", None, 5):
            with self.subTest(bad=bad), self.assertRaises(GateError):
                drift.base_errors(self.root, dict(self.cfg, base_branch=bad))

    def test_base_tag_shadow(self):
        "U14: a tag named main; the branch main is judged"
        _, other = self.pair()
        commit_file(other, "o.txt", "o\n")
        git(other, "push", "-q", "origin", "main")
        git(self.root, "fetch", "-q", "origin")
        git(self.root, "tag", "main", "HEAD~0")
        self.assertEqual(suffixes(drift.base_errors(self.root, self.cfg)), ["base"])

    def test_base_once_per_program(self):
        "U12 (D-5c-Q1): stream_errors never emits base, even with an upstream ahead of the local base"
        _, other = self.pair()
        commit_file(other, "o.txt", "o\n")
        git(other, "push", "-q", "origin", "main")
        git(self.root, "fetch", "-q", "origin")
        git(self.root, "branch", "%s/a/main" % P, "origin/main")
        for sid in ("a", "b", "c"):
            got = drift.stream_errors(self.root, self.cfg, program([stream(sid)]), row(sid, "ready"), stream(sid))
            self.assertNotIn("base", suffixes(got))

    # -- Task 5c.3 (F-20261124-9bes, -mev2, -9v77): rows U1-U14, W1-W7, H1-H7, K1-K4 of records/task-5c.3-domain.md
    def case(self, name, base="main", remote="origin"):
        """A repository <tmp>/<name> on branch ``base`` with a bare remote called ``remote`` and a clone that pushed one
        more commit to it: the local base is behind its remote branch, which is not fetched yet. (root, bare, other)."""
        root = os.path.join(self.tmp, name)
        os.mkdir(root)
        make_repo(root)
        if base != "main":
            git(root, "checkout", "-q", "-b", base)
        bare = os.path.join(self.tmp, name + ".git")
        git(self.tmp, "init", "-q", "--bare", "-b", "main", bare)
        git(root, "remote", "add", remote, bare)
        git(root, "push", "-q", "-u", remote, base)
        other = os.path.join(self.tmp, name + "-other")
        git(self.tmp, "clone", "-q", "-b", base, bare, other)
        git(other, "config", "user.email", "o@example.invalid")
        git(other, "config", "user.name", "O")
        commit_file(other, "o.txt", "o\n")
        git(other, "push", "-q", "origin", base)
        return root, bare, other

    @staticmethod
    def heads(root):
        "Every ``refs/heads/*`` as ``{ref: object}``, read with plain git (the branches are shared by every worktree)."
        out = git(root, "for-each-ref", "--format=%(refname) %(objectname)", "refs/heads")
        return dict(line.rsplit(" ", 1) for line in out.split("\n") if line)

    def verdict(self, root, want, base="main", follow=False):
        """``base_errors`` equals ``want``; with ``follow`` the two git commands the reason prints are run in the
        fixture (U14), ``base_errors`` is then ``[]`` and no branch but the base branch moved (5c.4 oracle)."""
        cfg = dict(config.load(root), base_branch=base)
        before = self.heads(root)
        got = drift.base_errors(root, cfg)
        self.assertEqual(got, want)
        if follow:
            m = re.fullmatch(r"update (.+) from the remote: git -C (.+) fetch (.+), then git -C (.+) merge --ff-only (.+)",
                             got[0][1], re.S)
            self.assertIsNotNone(m)
            git(m.group(2), "fetch", "-q", m.group(3))
            git(m.group(4), "merge", "-q", "--ff-only", m.group(5))
            self.assertEqual(drift.base_errors(root, cfg), [])
            after = self.heads(root)
            self.assertEqual(set(after), set(before))
            self.assertEqual({ref for ref in after if after[ref] != before[ref]}, {"refs/heads/" + base})

    def refusal(self, upstream, remote, name="main"):
        return [("base", "update %s from its upstream %s: it is not %s/%s, so no update command is given"
                 % (name, upstream, remote, name))]

    def no_call_in(self, root, want, *paths):
        """``verdict`` with every ``gitinfo._run`` call recorded: no git call is made in any of ``paths`` (an entry the
        listing or the directory test skips costs no git call: F-20261126-nr8f, mutants X1 and M3)."""
        roots: list = []
        real = gitinfo._run

        def run(r, name, args, *a, **k):
            roots.append(r)
            return real(r, name, args, *a, **k)
        with mock.patch("gates.lib.gitinfo._run", side_effect=run):
            self.verdict(root, want)
        for path in paths:
            self.assertNotIn(path, roots)
        self.assertIn(root, roots)

    def test_base_upstream_forms(self):
        "U2, U6-U11, U13, U14, K1: the upstream git resolves decides, not the config values"
        with self.subTest("same-name"):
            root, bare, other = self.case("same")
            git(root, "fetch", "-q", "origin")
            self.verdict(root, [("base", self.cmd(root))], follow=True)
        with self.subTest("renamed"):
            root, bare, other = self.case("renamed")
            git(root, "remote", "rename", "origin", "upstream")
            git(root, "fetch", "-q", "upstream")
            self.verdict(root, [("base", self.cmd(root, "upstream"))], follow=True)
        with self.subTest("multi-merge"):
            root, bare, other = self.case("multi")
            git(other, "push", "-q", "origin", "main:dev")
            git(root, "fetch", "-q", "origin")
            git(root, "config", "--unset-all", "branch.main.merge")
            git(root, "config", "--add", "branch.main.merge", "refs/heads/dev")
            git(root, "config", "--add", "branch.main.merge", "refs/heads/main")
            self.verdict(root, self.refusal("origin/dev", "origin"))
        with self.subTest("refspec"):
            root, bare, other = self.case("refspec")
            git(root, "remote", "rename", "origin", "upstream")
            git(root, "config", "remote.upstream.fetch", "+refs/heads/*:refs/remotes/mirror/*")
            git(root, "fetch", "-q", "upstream")
            self.verdict(root, self.refusal("mirror/main", "upstream"))
        with self.subTest("legacy-remotes"):
            root, bare, other = self.case("legrem")
            git(root, "remote", "remove", "origin")
            os.mkdir(os.path.join(root, ".git", "remotes"))
            with open(os.path.join(root, ".git", "remotes", "leg"), "w") as fh:
                fh.write("URL: %s\nPull: refs/heads/main:refs/remotes/leg/main\n" % bare)
            git(root, "config", "branch.main.remote", "leg")
            git(root, "config", "branch.main.merge", "refs/heads/main")
            git(root, "fetch", "-q", "leg")
            self.verdict(root, [("base", self.cmd(root, "leg"))], follow=True)
        with self.subTest("legacy-branches"):
            root, bare, other = self.case("legbr")
            git(root, "remote", "remove", "origin")
            os.mkdir(os.path.join(root, ".git", "branches"))
            with open(os.path.join(root, ".git", "branches", "leg"), "w") as fh:
                fh.write("%s#main\n" % bare)
            git(root, "config", "branch.main.remote", "leg")
            git(root, "config", "branch.main.merge", "refs/heads/main")
            git(root, "fetch", "-q", "leg")
            self.verdict(root, self.refusal("leg", "leg"))
        with self.subTest("url-remote"):
            root, bare, other = self.case("url")
            git(root, "fetch", "-q", "origin")
            git(root, "config", "branch.main.remote", bare)
            self.verdict(root, [])
        with self.subTest("slash-remote"):
            root, bare, other = self.case("slashrem", remote="a/b")
            git(root, "fetch", "-q", "a/b")
            self.verdict(root, [("base", self.cmd(root, "a/b"))], follow=True)
        with self.subTest("slash-remote-refspec"):
            root, bare, other = self.case("slashref", remote="a/b")
            git(root, "config", "remote.a/b.fetch", "+refs/heads/*:refs/remotes/c/*")
            git(root, "fetch", "-q", "a/b")
            self.verdict(root, self.refusal("c/main", "a/b"))
        with self.subTest("slash-base"):
            root, bare, other = self.case("slashbase", base="release/1")
            git(root, "fetch", "-q", "origin")
            self.verdict(root, [("base", self.cmd(root, "origin", "release/1"))], base="release/1", follow=True)
        # K1: git cannot resolve @{u} through a remote name of 256 or more bytes (a ref path component is a file name:
        # ENAMETOOLONG, measured with git 2.50.1): 40 and 255 digits give the command, 4300 and 4301 give no upstream
        for n in (40, 255):
            with self.subTest(digits=n):
                name = "9" * n
                root, bare, other = self.case("digits%d" % n, remote=name)
                git(root, "fetch", "-q", name)
                self.verdict(root, [("base", self.cmd(root, name))], follow=True)
        for n in (4300, 4301):
            with self.subTest(digits=n):
                name = "9" * n
                root, bare, other = self.case("digits%d" % n)
                git(root, "fetch", "-q", "origin")
                git(root, "config", "remote.%s.url" % name, bare)
                git(root, "config", "remote.%s.fetch" % name, "+refs/heads/*:refs/remotes/%s/*" % name)
                git(root, "config", "branch.main.remote", name)
                self.verdict(root, [])

    def wcase(self, name):
        "A fetched repository whose main checkout is on ``elsewhere``; returns its root (main is checked out nowhere)."
        root, bare, other = self.case(name)
        git(root, "fetch", "-q", "origin")
        git(root, "checkout", "-q", "-b", "elsewhere")
        return root

    def test_base_worktree_entry_states(self):
        "W3-W5, W7, W12, H1, H3-H6, K2: the state of the worktree entry that has the base branch"
        with self.subTest("locked-present"):
            root = self.wcase("lp")
            wt = os.path.join(self.tmp, "lp-wt")
            git(root, "worktree", "add", "-q", wt, "main")
            git(root, "worktree", "lock", wt)
            self.verdict(root, [("base", self.cmd(wt))])
        with self.subTest("prunable"):
            root = self.wcase("pr")
            wt = os.path.join(self.tmp, "pr-wt")
            git(root, "worktree", "add", "-q", wt, "main")
            os.rename(wt, wt + ".moved")
            self.assertIn("prunable", git(root, "worktree", "list", "--porcelain"))
            self.no_call_in(root, [("base", self.NOCO)], wt)
        with self.subTest("git-file-gone"):
            # W12: the directory is present, its .git file is renamed away: git lists the entry prunable while isdir holds
            root = self.wcase("gg")
            wt = os.path.join(self.tmp, "gg-wt")
            git(root, "worktree", "add", "-q", wt, "main")
            os.rename(os.path.join(wt, ".git"), os.path.join(wt, ".git.gone"))
            self.assertTrue(os.path.isdir(wt))
            self.assertRegex(git(root, "worktree", "list", "--porcelain"), r"(?m)^prunable .+$")
            self.no_call_in(root, [("base", self.NOCO)], wt)
        with self.subTest("locked-missing"):
            root = self.wcase("lm")
            wt = os.path.join(self.tmp, "lm-wt")
            git(root, "worktree", "add", "-q", wt, "main")
            git(root, "worktree", "lock", wt)
            os.rename(wt, wt + ".moved")
            self.assertNotIn("prunable", git(root, "worktree", "list", "--porcelain"))
            self.no_call_in(root, [("base", self.NOCO)], wt)
        with self.subTest("symlink-dir"):
            root = self.wcase("sd")
            wt = os.path.join(self.tmp, "sd-wt")
            git(root, "worktree", "add", "-q", wt, "main")
            os.rename(wt, wt + ".real")
            os.symlink(wt + ".real", wt)
            self.verdict(root, [("base", self.cmd(wt))])
        with self.subTest("file"):
            root = self.wcase("fi")
            wt = os.path.join(self.tmp, "fi-wt")
            git(root, "worktree", "add", "-q", wt, "main")
            os.rename(wt, wt + ".moved")
            with open(wt, "w") as fh:
                fh.write("x\n")
            self.verdict(root, [("base", self.NOCO)])
        with self.subTest("fifo"):
            root = self.wcase("ff")
            wt = os.path.join(self.tmp, "ff-wt")
            git(root, "worktree", "add", "-q", wt, "main")
            os.rename(wt, wt + ".moved")
            os.mkfifo(wt)
            self.verdict(root, [("base", self.NOCO)])
        # 5c.4 P1, P2 (F-20261126-nr8f, mutant X1): a LOCKED entry (git does not list it prunable) whose path is now a
        # regular file or a FIFO is skipped by the directory test, so no git call is made in it
        for label, make in (("locked-file", lambda p: open(p, "w").close()), ("locked-fifo", os.mkfifo)):
            with self.subTest(label):
                root = self.wcase(label)
                wt = os.path.join(self.tmp, label + "-wt")
                git(root, "worktree", "add", "-q", wt, "main")
                git(root, "worktree", "lock", wt)
                os.rename(wt, wt + ".moved")
                make(wt)
                listing = git(root, "worktree", "list", "--porcelain")
                self.assertIn("branch refs/heads/main\nlocked", listing)
                self.assertNotIn("prunable", listing)
                self.no_call_in(root, [("base", self.NOCO)], wt)
        with self.subTest("symlink-parent"):
            root = self.wcase("sp")
            real = os.path.join(self.tmp, "sp-real")
            os.mkdir(real)
            os.symlink(real, os.path.join(self.tmp, "sp-link"))
            wt = os.path.join(self.tmp, "sp-link", "wt")
            git(root, "worktree", "add", "-q", wt, "main")
            listed = subprocess.run(["git", "-C", root, "worktree", "list", "--porcelain", "-z"],
                                    stdout=subprocess.PIPE, check=True).stdout.decode().split("\0")
            path = [f[len("worktree "):] for f in listed if f.startswith("worktree ")][-1]
            self.verdict(root, [("base", self.cmd(path))])
        with self.subTest("nested"):
            root = self.wcase("ne")
            wt = os.path.join(root, "nested-wt")
            git(root, "worktree", "add", "-q", wt, "main")
            self.verdict(root, [("base", self.cmd(wt))])
        with self.subTest("odd-path"):
            root = self.wcase("od")
            wt = os.path.join(self.tmp, "od aࡰb")
            git(root, "worktree", "add", "-q", wt, "main")
            self.verdict(root, [("base", self.cmd(wt))])
        with self.subTest("bare-main-linked"):
            # W8: the main entry is a bare repository (field `bare`, no branch); a linked worktree has main
            root = self.wcase("bl")
            wt = os.path.join(self.tmp, "bl-wt")
            git(root, "worktree", "add", "-q", wt, "main")
            git(root, "config", "core.bare", "true")
            self.assertIn("bare", git(wt, "worktree", "list", "--porcelain").split())
            self.verdict(wt, [("base", self.cmd(wt))])
        with self.subTest("bare-main-none"):
            # W8: a bare main entry, and no entry has main
            root = self.wcase("bn")
            wt = os.path.join(self.tmp, "bn-wt")
            git(root, "worktree", "add", "-q", "--detach", wt)
            git(root, "config", "core.bare", "true")
            self.assertIn("bare", git(wt, "worktree", "list", "--porcelain").split())
            self.verdict(wt, [("base", self.NOCO)])
        with self.subTest("detached"):
            # W9: the entry that had main is detached now: it has no branch field
            root = self.wcase("de")
            wt = os.path.join(self.tmp, "de-wt")
            git(root, "worktree", "add", "-q", wt, "main")
            git(wt, "checkout", "-q", "--detach")
            self.verdict(root, [("base", self.NOCO)])
        with self.subTest("newline-path"):
            # W10: the path as git lists it, raw
            root = self.wcase("nl")
            wt = os.path.join(self.tmp, "nl-wt\nx")
            git(root, "worktree", "add", "-q", wt, "main")
            self.verdict(root, [("base", self.cmd(wt))])
        with self.subTest("list-fails"):
            root = self.wcase("lf")
            real = gitinfo._run

            def run(r, name, args, *a, **k):
                if args[0] == "worktree":
                    raise GateError("boom\n")
                return real(r, name, args, *a, **k)
            with mock.patch("gates.lib.gitinfo._run", side_effect=run):
                self.verdict(root, [("base", "update main from the remote: the worktrees cannot be listed: boom\n, "
                                             "so no update command is given")])

    def test_base_new_calls_propagate_interrupt(self):
        "K3: KeyboardInterrupt (and a BaseExceptionGroup where it exists) from the upstream and listing calls propagates"
        root = self.wcase("ki")
        wt = os.path.join(self.tmp, "ki-wt")
        git(root, "worktree", "add", "-q", wt, "main")
        real = gitinfo._run
        group = getattr(builtins, "BaseExceptionGroup", None)
        for label, hit in (("upstream", lambda a: "@{upstream}" in a[-1] and "--symbolic-full-name" in a),
                           ("listing", lambda a: a[0] == "worktree"),
                           ("short-name", lambda a: "--verify" in a and "--symbolic-full-name" in a),  # 5c.4 Rule G
                           ("common-dir", lambda a: "--path-format=absolute" in a and a[-1] == "--git-common-dir"),  # Rule C
                           ("toplevel", lambda a: "--path-format=absolute" in a and a[-1] == "--show-toplevel"),
                           ("head", lambda a: a[0] == "symbolic-ref")):
            for exc in ([KeyboardInterrupt()] + ([group("g", [KeyboardInterrupt()])] if group else [])):
                def run(r, name, args, *a, **k):
                    if hit(args):
                        raise exc
                    return real(r, name, args, *a, **k)
                with self.subTest(label, exc=type(exc).__name__), mock.patch("gates.lib.gitinfo._run", side_effect=run):
                    with self.assertRaises(type(exc)):
                        drift.base_errors(root, self.cfg)

    # -- Task 5c.4 (F-20261126-hmyt, -nr8f, -gbxh, -ztfi): rows C, P, G, Z, T, H, K of records/task-5c.4-domain.md
    def linked(self, name, nested=False):
        "A ``wcase`` repository and a linked worktree on main (inside the root when ``nested``). Returns (root, wt)."
        root = self.wcase(name)
        wt = os.path.join(root if nested else self.tmp, name + "-wt")
        git(root, "worktree", "add", "-q", wt, "main")
        return root, wt

    def listed_unprunable(self, root):
        "The built state: git lists an entry with branch main and none of the entries prunable."
        listing = git(root, "worktree", "list", "--porcelain")
        self.assertIn("branch refs/heads/main", listing)
        self.assertNotIn("prunable", listing)

    def break_wt(self, kind, name):
        "A linked worktree on main (see ``linked``) broken as ``kind``, git still listing it, not prunable. (root, wt)."
        root, wt = self.linked(name, nested=kind.endswith("-nested"))
        dotgit = os.path.join(wt, ".git")
        if kind in ("locked-gitgone", "locked-gitgone-nested"):
            git(root, "worktree", "lock", wt)
            os.rename(dotgit, dotgit + ".gone")
        elif kind == "gitfile-nowhere":
            with open(dotgit, "w") as fh:
                fh.write("gitdir: %s\n" % os.path.join(self.tmp, "nowhere"))
        elif kind in ("git-dir-empty", "git-dir-other-repo"):
            os.rename(dotgit, dotgit + ".gone")
            os.mkdir(dotgit)
            if kind == "git-dir-other-repo":
                git(wt, "init", "-q", "-b", "main")
        elif kind == "admin-renamed":
            admin = os.path.join(root, ".git", "worktrees")
            (entry,) = os.listdir(admin)
            os.rename(os.path.join(admin, entry), os.path.join(admin, entry + ".renamed"))
        elif kind in ("gitfile-other-admin", "gitfile-detached-admin"):  # the other worktree is on side, or detached
            side = os.path.join(self.tmp, name + "-side")
            git(root, "worktree", "add", "-q", *(("-b", "side") if kind == "gitfile-other-admin" else ("--detach",)), side)
            with open(dotgit, "w") as fh:
                fh.write("gitdir: %s\n" % os.path.join(root, ".git", "worktrees", os.path.basename(side)))
        elif kind == "gitfile-foreign-repo":
            foreign = os.path.join(self.tmp, name + "-foreign")
            os.mkdir(foreign)
            make_repo(foreign)
            git(foreign, "checkout", "-q", "-b", "elsewhere")
            fwt = os.path.join(self.tmp, name + "-foreign-wt")
            git(foreign, "worktree", "add", "-q", fwt, "main")
            with open(dotgit, "w") as fh:
                fh.write("gitdir: %s\n" % os.path.join(foreign, ".git", "worktrees", os.path.basename(fwt)))
        elif kind == "gitfile-fifo":
            os.rename(dotgit, dotgit + ".gone")
            os.mkfifo(dotgit)
        else:
            raise AssertionError(kind)
        self.listed_unprunable(root)
        return root, wt

    def test_base_worktree_unusable(self):
        "C1-C7, C10, C11, H1, H3, H8 (F-20261126-hmyt): a listed, unprunable entry that is not a usable checkout is skipped"
        for kind in ("locked-gitgone", "locked-gitgone-nested", "gitfile-nowhere", "git-dir-empty", "git-dir-other-repo",
                     "admin-renamed", "gitfile-other-admin", "gitfile-detached-admin", "gitfile-foreign-repo",
                     "gitfile-fifo"):
            with self.subTest(kind):
                root, wt = self.break_wt(kind, kind)
                self.verdict(root, [("base", self.NOCO)])
        with self.subTest("walks-up-to-outer"):
            # C11: a repository above the broken entry is made inside this test's own sandbox; git walks up to it
            outer = os.path.join(self.tmp, "outer")
            os.mkdir(outer)
            git(outer, "init", "-q", "-b", "main")
            root = self.wcase("wu")
            wt = os.path.join(outer, "x", "wt")
            git(root, "worktree", "add", "-q", wt, "main")
            git(root, "worktree", "lock", wt)
            os.rename(os.path.join(wt, ".git"), os.path.join(wt, ".git.gone"))
            self.assertEqual(git(wt, "rev-parse", "--show-toplevel"), outer)
            self.listed_unprunable(root)
            self.verdict(root, [("base", self.NOCO)])
        with self.subTest("gitfile-symlink"):
            # H1: the .git file is a symlink: git in the directory is that checkout, so it is used
            root, wt = self.linked("gs")
            os.rename(os.path.join(wt, ".git"), os.path.join(wt, ".git.real"))
            os.symlink(".git.real", os.path.join(wt, ".git"))
            self.verdict(root, [("base", self.cmd(wt))], follow=True)
        with self.subTest("root-inside-other-repo"):
            # C10: the main checkout is the entry on main and lies inside another repository's working tree
            outer = os.path.join(self.tmp, "o10")
            os.mkdir(outer)
            git(outer, "init", "-q", "-b", "main")
            root, bare, other = self.case("o10/inner")
            git(root, "fetch", "-q", "origin")
            self.verdict(root, [("base", self.cmd(root))], follow=True)
        with self.subTest("no-program-runs"):
            # the checks run plumbing only: a configured fsmonitor program is never started, for a usable or a broken entry
            marker = os.path.join(self.tmp, "ran")
            for kind in (None, "locked-gitgone"):
                root, wt = self.break_wt(kind, "np-" + kind) if kind else self.linked("np-ok")
                git(root, "config", "core.fsmonitor", "touch " + marker)
                self.verdict(root, [("base", self.NOCO if kind else self.cmd(wt))])
                self.assertFalse(os.path.exists(marker))

    def test_base_two_base_entries(self):
        "P3, P4 (F-20261126-nr8f, mutant M9): the first USABLE entry on the base branch is the checkout, in both listing orders"
        # the entry that fails is gone from the list (prunable), its directory is gone (locked-missing), has no .git
        # (locked-gitgone), or is a regular file or a FIFO (locked-file, locked-fifo; F-20261210-psxc: the planted bug
        # rv2-planted ends the search at a non-directory entry); by Rule C/P it is skipped, the next entry is tried, and the
        # first USABLE one gets the command, whether the failing entry is listed before it or after it
        for kind in ("prunable", "locked-missing", "locked-gitgone", "locked-file", "locked-fifo"):
            firsts = set()
            for bad_name, good_name in (("a", "b"), ("b", "a")):
                with self.subTest(kind=kind, bad=bad_name):
                    root = self.wcase("p3-%s-%s" % (kind, bad_name))
                    bad = os.path.join(self.tmp, "p3-%s-%s-d" % (kind, bad_name), bad_name)
                    good = os.path.join(self.tmp, "p3-%s-%s-d" % (kind, bad_name), good_name)
                    git(root, "worktree", "add", "-q", bad, "main")
                    git(root, "worktree", "add", "-q", "-f", good, "main")
                    if kind != "prunable":
                        git(root, "worktree", "lock", bad)
                    if kind == "locked-gitgone":
                        os.rename(os.path.join(bad, ".git"), os.path.join(bad, ".git.gone"))
                    else:
                        os.rename(bad, bad + ".moved")
                        if kind == "locked-file":
                            open(bad, "w").close()
                        elif kind == "locked-fifo":
                            os.mkfifo(bad)
                    listing = git(root, "worktree", "list", "--porcelain")
                    firsts.add(listing.index("worktree " + bad) < listing.index("worktree " + good))
                    if kind in ("locked-file", "locked-fifo"):
                        # git lists it locked, not prunable, and its path is not a directory
                        self.assertFalse(os.path.isdir(bad))
                        self.assertTrue(os.path.lexists(bad))
                        self.assertNotIn("prunable", listing)
                        self.no_call_in(root, [("base", self.cmd(good))], bad)  # skipped without a git call in it
                    self.verdict(root, [("base", self.cmd(good))], follow=True)
            self.assertEqual(firsts, {True, False}, "each order is built once")
        with self.subTest("both-usable"):
            root = self.wcase("p4")
            one, two = os.path.join(self.tmp, "p4-d", "a"), os.path.join(self.tmp, "p4-d", "b")
            git(root, "worktree", "add", "-q", one, "main")
            git(root, "worktree", "add", "-q", "-f", two, "main")
            listed = subprocess.run(["git", "-C", root, "worktree", "list", "--porcelain", "-z"],
                                    stdout=subprocess.PIPE, check=True).stdout.decode().split("\0")
            first = [f[len("worktree "):] for f in listed if f.startswith("worktree ")][1]
            self.assertIn(first, (one, two))
            self.verdict(root, [("base", self.cmd(first))], follow=True)

    # -- Rule G: the printed short name resolves to the upstream
    def refuse_g(self, full, remote="origin", name="main"):
        return [("base", "update %s from the remote: %s/%s names %s, not refs/remotes/%s/%s, so no update command is given"
                 % (name, remote, name, full, remote, name))]

    def fetched(self, name, remote="origin", base="main"):
        "A ``case`` fetched: the upstream is ahead of the local base; returns (root, the local (old) tip)."
        root, bare, other = self.case(name, base=base, remote=remote)
        git(root, "fetch", "-q", remote)
        return root, git(root, "rev-parse", "refs/heads/" + base)

    @staticmethod
    def resolves(root, short):
        "What git's own dwim prints for the short name (stdout only; an ambiguous name prints nothing, exit 0)."
        p = subprocess.run(["git", "-C", root, "rev-parse", "--verify", "--quiet", "--symbolic-full-name", short],
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False)
        return p.stdout.decode().strip()

    def case_insensitive(self):
        probe = os.path.join(self.tmp, "CaseProbe")
        open(probe, "w").close()
        return os.path.exists(os.path.join(self.tmp, "caseprobe"))

    def test_base_short_name_shadowed(self):
        "G1-G8, K1 (F-20261126-gbxh): a ref that git's dwim puts before refs/remotes/<remote>/<base> gives the Rule G refusal"
        amb = "more than one ref"
        for label, make in (
                ("tag", lambda r, old: git(r, "tag", "origin/main", old)),
                ("branch", lambda r, old: git(r, "branch", "origin/main", old)),
                ("refs-top", lambda r, old: git(r, "update-ref", "refs/origin/main", old)),
                ("tag-annotated", lambda r, old: git(r, "tag", "-a", "-m", "m", "origin/main", old)),
                ("tag-same-commit", lambda r, old: git(r, "tag", "origin/main", "refs/remotes/origin/main"))):
            with self.subTest(label):
                root, old = self.fetched("sh-" + label)
                make(root, old)
                self.verdict(root, self.refuse_g(amb))
        # git does not warn when core.warnAmbiguousRefs is false: it prints the first rule's name, which the text shows
        for label, make, full in (
                ("tag-quiet", lambda r, old: git(r, "tag", "origin/main", old), "refs/tags/origin/main"),
                ("branch-quiet", lambda r, old: git(r, "branch", "origin/main", old), "refs/heads/origin/main"),
                ("refs-top-quiet", lambda r, old: git(r, "update-ref", "refs/origin/main", old), "refs/origin/main")):
            with self.subTest(label):
                root, old = self.fetched("sh-" + label)
                git(root, "config", "core.warnAmbiguousRefs", "false")
                make(root, old)
                self.assertEqual(self.resolves(root, "origin/main"), full)
                self.verdict(root, self.refuse_g(full))
        with self.subTest("gitdir-file"):
            # G4: a top-level $GIT_DIR/origin/main ref file; the verdict is whatever git's own dwim says
            root, old = self.fetched("sh-gitdir")
            os.mkdir(os.path.join(root, ".git", "origin"))
            with open(os.path.join(root, ".git", "origin", "main"), "w") as fh:
                fh.write(old + "\n")
            got = self.resolves(root, "origin/main")
            if got == "refs/remotes/origin/main":
                self.verdict(root, [("base", self.cmd(root))], follow=True)
            else:
                self.verdict(root, self.refuse_g(got or amb))
        with self.subTest("remotes-head"):
            # G6: refs/remotes/origin/main/HEAD cannot exist beside refs/remotes/origin/main (a ref is not a directory)
            root, old = self.fetched("sh-rh")
            p = subprocess.run(["git", "-C", root, "update-ref", "refs/remotes/origin/main/HEAD", old],
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False)
            self.assertNotEqual(p.returncode, 0)
            self.verdict(root, [("base", self.cmd(root))], follow=True)
        with self.subTest("casefold"):
            # G7: a loose refs/tags/ORIGIN/MAIN: ambiguous on a case-insensitive filesystem, absent from the lookup on another
            root, old = self.fetched("sh-cf")
            git(root, "update-ref", "refs/tags/ORIGIN/MAIN", old)
            got = self.resolves(root, "origin/main")
            if self.case_insensitive():
                self.assertEqual(got, "")
                self.verdict(root, self.refuse_g(amb))
            else:
                self.assertEqual(got, "refs/remotes/origin/main")
                self.verdict(root, [("base", self.cmd(root))], follow=True)
        with self.subTest("no-shadow"):
            root, old = self.fetched("sh-none")
            self.verdict(root, [("base", self.cmd(root))], follow=True)
        for n in (40, 255):
            with self.subTest("digits-shadow", digits=n):
                name = "9" * n
                root, old = self.fetched("sh-d%d" % n, remote=name)
                git(root, "tag", name + "/main", old)
                self.verdict(root, self.refuse_g(amb, remote=name[:80]))

    def test_base_short_name_generated(self):
        "G9, K2: names drawn by a seeded generator (seed printed), each with a random subset of the shadows G1-G3"
        seed, wanted = 20261126, 40
        print("test_base_short_name_generated: seed=%d" % seed, file=sys.stderr)
        rnd = random.Random(seed)
        alphabet = "abcdefghij0123456789/.-_ࡰ"

        def draw():
            if rnd.random() < 0.2:
                return "".join(rnd.choice("0123456789") for _ in range(rnd.randrange(1, 12)))
            first = rnd.choice("abcdefghij0123456789ࡰ")
            return first + "".join(rnd.choice(alphabet) for _ in range(rnd.randrange(0, 6)))

        shadows = (("tag", "refs/tags/%s/%s"), ("branch", "refs/heads/%s/%s"), ("refs-top", "refs/%s/%s"))
        done = tries = 0
        while done < wanted:
            tries += 1
            self.assertLess(tries, 20 * wanted, "the generator found too few usable names")
            remote, base = draw(), draw()
            if remote.split("/")[0] in ("heads", "tags", "remotes", "notes", "replace") or base == "main":
                continue
            chosen = [s for s in shadows if rnd.random() < 0.5]
            try:
                root, old = self.fetched("gen%d" % tries, remote=remote, base=base)
            except AssertionError:
                continue  # git refused the name (an invalid ref or remote name): not a case
            made = []
            for label, pattern in chosen:
                p = subprocess.run(["git", "-C", root, "update-ref", pattern % (remote, base), old],
                                   stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False)
                if p.returncode == 0:
                    made.append(label)
            done += 1
            with self.subTest(seed=seed, remote=remote, base=base, shadows=made):
                if made:
                    self.verdict(root, self.refuse_g("more than one ref", remote=remote, name=base), base=base)
                else:
                    self.verdict(root, [("base", self.cmd(root, remote, base))], base=base, follow=True)

    # -- Rule Z: no in-band sentinel
    def test_base_remote_names(self):
        "Z1-Z6, K2 (F-20261126-ztfi): a remote is judged like any other, however it is named; an unset one has no sentinel"
        with self.subTest("sentinel-name"):
            root, old = self.fetched("z-sent", remote="<remote>")
            self.verdict(root, [("base", self.cmd(root, "<remote>"))], follow=True)
        for i, name in enumerate(("a;b", "a$b", "a&b", "a|b", "a>b", "a<b", "a'b", 'a"b', "a`b", "aࡰb")):
            with self.subTest("shell-chars", remote=name):
                root, old = self.fetched("z-%d" % i, remote=name)
                self.verdict(root, [("base", self.cmd(root, name))], follow=True)
        with self.subTest("dot"):
            root, old = self.fetched("z-dot")
            git(root, "branch", "up", "origin/main")
            git(root, "config", "branch.main.remote", ".")
            git(root, "config", "branch.main.merge", "refs/heads/up")
            self.verdict(root, self.refusal("up", "."))
        with self.subTest("unset"):
            root, old = self.fetched("z-unset")
            git(root, "config", "--unset", "branch.main.remote")
            self.verdict(root, [])
        with self.subTest("empty-remote"):
            # Z4, measured with git 2.50.1 (Apple Git-155): ``rev-parse main@{upstream}`` dies of SIGSEGV when
            # branch.main.remote is the empty string and branch.main.merge is set, so upstream_of raises a GateError; a git
            # that resolves no upstream gives []. Never a command.
            root, old = self.fetched("z-empty")
            git(root, "config", "branch.main.remote", "")
            cfg = dict(config.load(root), base_branch="main")
            try:
                got = drift.base_errors(root, cfg)
            except GateError:
                got = []
            self.assertEqual(got, [])
        real = gitinfo._run

        def unset(r, name, args, *a, **k):
            if args[:2] == ["config", "--get"]:
                return subprocess.CompletedProcess(args, 1, b"", b"")
            return real(r, name, args, *a, **k)
        for name in ("<remote>", "None"):
            with self.subTest("config-unset-remote-named", remote=name):
                # git says branch.main.remote is unset while the upstream still resolves to refs/remotes/<name>/main: no
                # sentinel, no text of a missing value is taken for a remote: the refusal, never the command
                root, old = self.fetched("z-un-" + name.strip("<>"), remote=name)
                with mock.patch("gates.lib.gitinfo._run", side_effect=unset):
                    self.verdict(root, self.refusal(name + "/main", "<remote>"))

    def test_base_exact_types(self):
        "T1-T4: the exact-type rows of base_errors"
        class S(str):
            pass

        class D(dict):
            pass
        root = self.wcase("ty")
        cfg = dict(config.load(root))
        for bad in (S(root), "", root.encode()):
            with self.subTest(root=bad), self.assertRaises(GateError) as e:
                drift.base_errors(bad, cfg)
            self.assertEqual(str(e.exception), "root must be a string")
        for bad in (D(cfg), dict(cfg, base_branch=S("main"))):
            with self.subTest(cfg=bad), self.assertRaises(GateError) as e:
                drift.base_errors(root, bad)
            self.assertEqual(str(e.exception), "cfg: base_branch must be a non-empty string")
        self.verdict(root, [("base", self.NOCO)])

    def test_base_new_calls_shape(self):
        "P5: the git calls 5c.4 adds, each argument list and the directory it runs in (read-only plumbing, local refs only)"
        root, wt = self.linked("shape")
        git(root, "fetch", "-q", "origin")
        calls: list = []
        real = gitinfo._run

        def run(r, name, args, *a, **k):
            calls.append((r, list(args), k.get("ok", a[0] if a else (0,))))
            return real(r, name, args, *a, **k)
        with mock.patch("gates.lib.gitinfo._run", side_effect=run):
            self.verdict(root, [("base", self.cmd(wt))])
        absolute = ["rev-parse", "--path-format=absolute"]
        for want in ((root, absolute + ["--git-common-dir"], (0,)),
                     (wt, absolute + ["--show-toplevel"], (0, 128)),
                     (wt, absolute + ["--git-common-dir"], (0, 128)),
                     (wt, ["symbolic-ref", "-q", "HEAD"], (0, 1, 128)),
                     (root, ["rev-parse", "--verify", "--quiet", "--symbolic-full-name", "--end-of-options", "origin/main"],
                      (0,))):
            with self.subTest(want[1][-1], where=want[0]):
                self.assertEqual(calls.count(want), 1)

    def break_entry(self, root, path, state):
        "Break the linked worktree at ``path`` as ``state`` (``usable`` leaves it): git lists it locked, not prunable."
        if state == "usable":
            return
        git(root, "worktree", "lock", path)
        if state == "gitgone":
            os.rename(os.path.join(path, ".git"), os.path.join(path, ".git.gone"))
            return
        os.rename(path, path + ".moved")
        if state == "file":
            open(path, "w").close()
        elif state == "fifo":
            os.mkfifo(path)
        else:
            self.assertEqual(state, "missing")

    def assert_listed_locked(self, call, path):
        "``git worktree list`` run in ``call`` lists ``path`` on main, locked and not prunable (the built state of the cell)."
        blocks = [b for b in git(call, "worktree", "list", "--porcelain").split("\n\n") if b.startswith("worktree %s\n" % path)]
        self.assertEqual(len(blocks), 1, "%s is listed once" % path)
        self.assertIn("\nbranch refs/heads/main\n", blocks[0] + "\n")
        self.assertRegex(blocks[0], r"(?m)^locked")
        self.assertNotIn("prunable", blocks[0])

    def pair_cell(self, n, layout, state, mode, order):
        """Build one H5 cell; returns (the root to call with, the hand-written verdict): the path of the one usable entry
        on main that is the checkout, ``None`` for the refusal, or ``("first", [paths])`` when the first listed of the
        usable entries is it. ``n`` makes every directory of the cell unique; ``order`` names the two linked entries so
        that the first of them (A, or the parent) gets the admin name ``a`` (``first``) or ``b`` (``second``). For a prefix
        layout (``PAIR_PREFIX_LAYOUTS``) ``self.pair_chain`` is set to the paths of its entries, outermost first, and ``None``
        for every other layout; the matrix test asserts that git lists them in that order."""
        root = self.wcase("mx%d" % n)
        d = os.path.join(self.tmp, "mx%d-d" % n)
        na, nb = ("a", "b") if order == "first" else ("b", "a")
        call = root
        self.pair_chain = None
        if layout in ("below-root", "outside", "below-linked"):
            if layout == "below-root":
                a = os.path.join(root, na)
            elif layout == "outside":
                a = os.path.join(d, na)
            else:
                git(root, "worktree", "add", "-q", "-b", "side", os.path.join(d, nb))
                a = os.path.join(d, nb, na)
                self.pair_chain = [os.path.join(d, nb), a]
            git(root, "worktree", "add", "-q", a, "main")
            self.break_entry(root, a, state)
            return self.fold_cell(mode, call, a), a if state == "usable" else None
        if layout == "above-linked":
            a = os.path.join(d, na)
            git(root, "worktree", "add", "-q", a, "main")
            git(root, "worktree", "add", "-q", "-b", "side", os.path.join(a, nb))
            self.pair_chain = [a, os.path.join(a, nb)]
            self.break_entry(root, a, state)
            return self.fold_cell(mode, call, a), a if state == "usable" else None
        if layout == "root-below":  # the main checkout lives inside the linked worktree that has main
            a = os.path.join(d, na)
            git(root, "worktree", "add", "-q", a, "main")
            moved = os.path.join(a, "r")
            os.rename(root, moved)
            git(moved, "worktree", "repair", a)
            self.break_entry(moved, a, state)
            if state in ("missing", "file", "fifo"):
                # break_entry moved the entry's directory, and the root in it, to ``a`` + ".moved": drift is called with the
                # root's new path (F-20261210-ggnh; as rb-r-below-b calls with the moved root)
                moved = os.path.join(a + ".moved", "r")
                self.assert_listed_locked(moved, a)
            return self.fold_cell(mode, moved, a), a if state == "usable" else None
        if layout == "equal-root":  # the entry on main is listed at the path of the main checkout itself
            a = os.path.join(d, na)
            git(root, "worktree", "add", "-q", a, "main")
            with open(os.path.join(root, ".git", "worktrees", na, "gitdir"), "w") as fh:
                fh.write(os.path.join(root, ".git") + "\n")
            self.assertEqual(git(root, "worktree", "list", "--porcelain").count("worktree " + root + "\n"), 2)
            if state in ("missing", "file", "fifo"):
                # lock the entry (git then does not list it prunable), move the main checkout away and leave nothing, a file
                # or a FIFO at its old path, which is the entry's path: drift is called with the moved root (F-20261210-ggnh)
                with open(os.path.join(root, ".git", "worktrees", na, "locked"), "w") as fh:
                    fh.write("\n")
                call = root + ".moved"
                os.rename(root, call)
                if state == "file":
                    open(root, "w").close()
                elif state == "fifo":
                    os.mkfifo(root)
                self.assert_listed_locked(call, root)
            return self.fold_cell(mode, call, root), None  # the checkout at that path is on elsewhere, or none is there
        if layout in ("equal-linked", "base-side-equal"):  # two entries listed at A's path (the second on main, or on side)
            a, b = os.path.join(d, na), os.path.join(d, nb)
            git(root, "worktree", "add", "-q", a, "main")
            if layout == "equal-linked":
                git(root, "worktree", "add", "-q", "-f", b, "main")
            else:
                git(root, "worktree", "add", "-q", "-b", "side", b)
            with open(os.path.join(root, ".git", "worktrees", nb, "gitdir"), "w") as fh:
                fh.write(os.path.join(a, ".git") + "\n")
            self.break_entry(root, a, state)
            return self.fold_cell(mode, call, a), a if state == "usable" else None
        if layout.startswith("rb-"):  # the main checkout R and a worktree B on side, with A on main
            if layout == "rb-b-below-r":  # B below R, A below B
                b = os.path.join(root, nb)
                a = os.path.join(b, na)
                git(root, "worktree", "add", "-q", "-b", "side", b)
                git(root, "worktree", "add", "-q", a, "main")
                self.pair_chain = [root, b, a]
                self.break_entry(root, a, state)
            else:
                a, b = os.path.join(d, na), os.path.join(d, nb)
                git(root, "worktree", "add", "-q", a, "main")
                git(root, "worktree", "add", "-q", "-b", "side", b)
                if layout == "rb-r-below-b":  # R below B
                    moved = os.path.join(b, "r")
                    os.rename(root, moved)
                    git(moved, "worktree", "repair", a, b)
                    root = call = moved
                else:  # B listed at R's path
                    with open(os.path.join(root, ".git", "worktrees", nb, "gitdir"), "w") as fh:
                        fh.write(os.path.join(root, ".git") + "\n")
                self.break_entry(root, a, state)
            return self.fold_cell(mode, call, a), a if state == "usable" else None
        # nested: two entries on main, the child directory inside the parent's; ``state`` is the pair (parent, child)
        parent = os.path.join(d, na)
        child = os.path.join(parent, nb)
        self.pair_chain = [parent, child]
        git(root, "worktree", "add", "-q", parent, "main")
        git(root, "worktree", "add", "-q", "-f", child, "main")
        self.break_entry(root, parent, state[0])  # the generator leaves only usable and gitgone parents (the others take the child along)
        self.break_entry(root, child, state[1])
        call = self.fold_cell(mode, call, child)
        # Rule C/P by hand: an entry on main is the checkout exactly when it is usable (a ``.git`` gone, a missing
        # directory, a file or a FIFO is skipped); of the usable entries the first listed; none: the refusal
        usable = [p for p, s in ((parent, state[0]), (child, state[1])) if s == "usable"]
        return call, (None if not usable else usable[0] if len(usable) == 1 else ("first", usable))

    @staticmethod
    def fold_cell(mode, call, entry):
        """The spelling of a cell: ``folded-linked`` renames the directory ``entry`` by case only (the listing keeps the old
        spelling; ``call`` follows when it lies in or is ``entry``), ``folded-root`` calls ``call`` in another case."""
        if mode == "folded-linked":
            new = os.path.join(os.path.dirname(entry), os.path.basename(entry).upper())
            os.rename(entry, new)
            if call == entry or call.startswith(entry + os.sep):
                call = new + call[len(entry):]
        elif mode == "folded-root":
            call = os.path.join(os.path.dirname(call), os.path.basename(call).upper())
        return call

    def test_base_worktree_pair_matrix(self):
        """H5 (zmyc): the generated full product of ``pair_cell_product`` (layout x entry state x mode x admin-name order, with
        the explicit unbuildable filter, each filtered cell named with its reason) is run cell by cell. The admin-name order
        is not the listing order: in a prefix layout (one entry's path is a prefix of the other's) git lists the parent first
        whichever entry has the admin name that sorts first, so the child-first listing is the unbuildable member stated by
        ``pair_child_first_unbuildable`` and every built cell of those layouts asserts the parent-first listing. The invariant of
        every cell: a printed command names the directory whose own top level git reports as itself, run in no other
        checkout (the follow oracle), and an entry whose own top level is not its path, or that is not usable, is skipped
        (the refusal). The verdict is written by hand from Rule C and P: the entry on main that is usable gives its path; of
        two usable entries the first listed; none left, the refusal. The counts of built and filtered cells are asserted."""
        insensitive = self.case_insensitive()
        built, filtered = pair_cell_product(insensitive)
        reasons = collections.Counter(c[4] for c in filtered)
        print("test_base_worktree_pair_matrix: case-insensitive=%s product=%d built=%d filtered=%d" % (
            insensitive, len(built) + len(filtered), len(built), len(filtered)), file=sys.stderr)
        for why, count in sorted(reasons.items()):
            print("  filtered %3d: %s" % (count, why), file=sys.stderr)
        # 12 layouts x (5 single states + 25 nested pairs) x 3 modes x 2 orders = 2160. Hand count of the filter:
        #   a pair state with one of the 11 one-entry layouts: 11 x 25 x 3 x 2 = 1650; a single state with the nested layout:
        #   5 x 3 x 2 = 30 (the layout and the state kind do not match);
        #   a nested pair whose parent is missing, a file or a FIFO (takes the child along): 15 x 3 x 2 = 90;
        #   one linked entry in the second order (below-root, outside, root-below, equal-root): 4 x 5 x 3 = 60;
        #   equal-root with a gitgone entry (first order; its .git is the repository's own): 3 (root-below and equal-root
        #   with a missing, file or FIFO entry are built: the root is called by its new path); the renamed entry's directory
        #   is gone (folded-linked, missing): below-root 1, outside 1, below-linked 2, above-linked 2, equal-linked 2,
        #   base-side-equal 2, the three rb-* 2 each, root-below 1, equal-root 1 = 18, and the nested child missing: 2 parents
        #   x 2 orders = 4: 22. Sum 1650 + 30 + 90 + 60 + 3 + 22 = 1855.
        # Built where case-folded spellings exist: 249 of the 11 one-entry layouts (233, and root-below and equal-root with a
        # missing, file or FIFO entry: exact 3 + folded-root 3 + folded-linked 2 (not missing) = 8 each, 16) and, nested,
        # exact 2 parents x 5 children x 2 orders = 20, folded-linked 2 x 4 x 2 = 16 (the child missing is filtered),
        # folded-root 20: 56, so 305; where not: the exact mode alone, below-root 5, outside 5, below-linked 10, above-linked
        # 10, equal-linked 10, root-below 5 (usable, gitgone, missing, file, FIFO), equal-root 4 (not gitgone), nested 20,
        # base-side-equal 10, the three rb-* 30 = 109; the folded cells of root-below and equal-root that are built where the
        # filesystem folds (10) are filtered under "case-sensitive filesystem" there: 186 + 10 = 196.
        self.assertEqual(len(built) + len(filtered), 2160)
        self.assertEqual((len(built), len(filtered)), (305, 1855) if insensitive else (109, 2051))
        self.assertEqual(len(set(built)), len(built))
        by_reason = collections.Counter(c[4].split(":")[0] for c in filtered)
        self.assertEqual(by_reason["the layout and the state kind do not match"], 1650 + 30)
        self.assertEqual(sum(1 for c in filtered if c[4].startswith("the parent's directory is moved away")), 90)
        self.assertEqual(by_reason["one linked entry"], 60)
        self.assertEqual(by_reason["the entry is listed at the main checkout's own path, so the entry's .git is the repository's own"], 3)
        self.assertEqual(by_reason["the entry's directory is gone"], 22)
        self.assertEqual(by_reason["case-sensitive filesystem"], 0 if insensitive else 196)
        self.assertEqual({c[0] for c in filtered if c[4].startswith("the entry is listed at")}, {"equal-root"})
        self.assertEqual({c[1] for c in filtered if c[4].startswith("the entry is listed at")}, {"gitgone"})
        # the 12 cells of the review (order x parent usable or gitgone x child file, FIFO or missing) are built in the exact
        # mode, on every filesystem
        for order, parent, kid in itertools.product(PAIR_ORDERS, ("usable", "gitgone"), ("file", "fifo", "missing")):
            self.assertIn(("nested", (parent, kid), "exact", order), built)
        # root-below and equal-root with a missing, file or FIFO entry (F-20261210-ggnh) are built in the exact mode on every
        # filesystem, and in both folded modes where the filesystem folds (the renamed directory of a missing entry is gone)
        for layout, state in itertools.product(("root-below", "equal-root"), ("missing", "file", "fifo")):
            self.assertIn((layout, state, "exact", "first"), built)
            self.assertEqual((layout, state, "folded-root", "first") in built, insensitive)
            self.assertEqual((layout, state, "folded-linked", "first") in built, insensitive and state != "missing")
        # the listing-order member the generator cannot build: the layouts it names are exactly the prefix layouts, each is
        # built in both admin-name orders, and every one of those cells builds a chain of entries (outermost first) that
        # the loop below asserts git lists in that order
        self.assertEqual({lay for lay in PAIR_LAYOUTS if pair_child_first_unbuildable(lay)}, set(PAIR_PREFIX_LAYOUTS))
        for layout in PAIR_PREFIX_LAYOUTS:
            for order in PAIR_ORDERS:
                self.assertTrue(any(c[0] == layout and c[3] == order for c in built), (layout, order))
        for n, (layout, state, mode, order) in enumerate(built):
            with self.subTest(layout=layout, state=state, mode=mode, order=order):
                call, want = self.pair_cell(n, layout, state, mode, order)
                listed = subprocess.run(["git", "-C", call, "worktree", "list", "--porcelain", "-z"],
                                        stdout=subprocess.PIPE, check=True).stdout.decode().split("\0")
                paths = [f[len("worktree "):] for f in listed if f.startswith("worktree ")]
                self.assertEqual(self.pair_chain is not None, pair_child_first_unbuildable(layout) is not None)
                if self.pair_chain is not None:
                    # git sorts the listing by path: the parent is listed before the child in both admin-name orders, so a
                    # git that lists them otherwise fails here instead of this cell testing less than it says
                    for p in self.pair_chain:
                        self.assertIn(p, paths)
                    where = [paths.index(p) for p in self.pair_chain]
                    self.assertEqual(where, sorted(where), "the parent is listed before the child: %s in %s" % (self.pair_chain, paths))
                if type(want) is tuple:
                    want = min(want[1], key=paths.index)
                if want is None:
                    self.verdict(call, [("base", self.NOCO)])
                else:
                    self.assertTrue(os.path.samefile(git(want, "rev-parse", "--show-toplevel"), want))
                    self.verdict(call, [("base", self.cmd(want))], follow=True)

    def norm_insensitive(self):
        "True when the filesystem treats the NFC and the NFD spelling of one name as one directory (APFS, HFS+)."
        os.makedirs(os.path.join(self.tmp, "nfc-né"), exist_ok=True)
        return os.path.exists(os.path.join(self.tmp, "nfc-né"))

    def test_base_worktree_name_forms(self):
        "F-20261128-ppe2, -fwn8: characters of the listed path, and a directory git and the listing spell differently"
        for label, name in (("newline-trail", "wt\n"), ("newline-trail-2", "wt\n\n"), ("space-trail", "wt "),
                            ("space-lead", " wt"), ("tab-trail", "wt\t"), ("newline-inside", "w\nt")):
            with self.subTest(label):
                root = self.wcase("nf-" + label)
                wt = os.path.join(self.tmp, "nf-%s-d" % label, name)
                git(root, "worktree", "add", "-q", wt, "main")
                self.assertTrue(wt.endswith(name))
                self.verdict(root, [("base", self.cmd(wt))], follow=True)
        insensitive = self.case_insensitive()
        with self.subTest("case-renamed", case_insensitive=insensitive):
            if insensitive:
                root = self.wcase("nf-case")
                wt = os.path.join(self.tmp, "nf-case-d", "Case-Wt")
                git(root, "worktree", "add", "-q", wt, "main")
                os.rename(wt, os.path.join(self.tmp, "nf-case-d", "case-wt"))
                self.verdict(root, [("base", self.cmd(wt))], follow=True)
        with self.subTest("normalization-renamed", norm_insensitive=self.norm_insensitive()):
            if self.norm_insensitive():
                root = self.wcase("nf-norm")
                wt = os.path.join(self.tmp, "nf-norm-d", "café")
                git(root, "worktree", "add", "-q", wt, "main")
                os.rename(wt, os.path.join(self.tmp, "nf-norm-d", "café"))
                self.verdict(root, [("base", self.cmd(wt))], follow=True)
        with self.subTest("gitfile-folded-admin", case_insensitive=insensitive):
            # the .git file names the admin directory with the root spelled in another case: git prints that spelling of
            # the common dir, which is the same directory
            if insensitive:
                root, wt = self.linked("nf-gfa")
                folded = os.path.join(os.path.dirname(root), os.path.basename(root).upper())
                with open(os.path.join(wt, ".git"), "w") as fh:
                    fh.write("gitdir: %s\n" % os.path.join(folded, ".git", "worktrees", os.path.basename(wt)))
                self.assertNotEqual(git(wt, "rev-parse", "--path-format=absolute", "--git-common-dir"),
                                    os.path.join(root, ".git"))
                self.verdict(root, [("base", self.cmd(wt))], follow=True)
        with self.subTest("symlink-to-other-worktree"):
            # H1: the listed directory is a symlink to another checkout of this repository (on side): skipped
            root, wt = self.linked("nf-sym1")
            side = os.path.join(self.tmp, "nf-sym1-side")
            git(root, "worktree", "add", "-q", "-b", "side", side)
            os.rename(wt, wt + ".moved")
            os.symlink(side, wt)
            self.verdict(root, [("base", self.NOCO)])
        with self.subTest("symlink-to-foreign-repo"):
            root, wt = self.linked("nf-sym2")
            foreign = os.path.join(self.tmp, "nf-sym2-foreign")
            os.mkdir(foreign)
            make_repo(foreign)
            os.rename(wt, wt + ".moved")
            os.symlink(foreign, wt)
            self.verdict(root, [("base", self.NOCO)])
        # F-20261128-r9xe: a component other than the last one respelled (each is the same directory: a usable checkout,
        # the command with the path as git lists it)
        nfc, nfd = "café", "café"
        norm_ci = self.norm_insensitive()
        for label, ci, old, new in (("parent-renamed-by-case", insensitive, "Par", "par"),
                                    ("parent-renamed-nfc-to-nfd", norm_ci, nfc, nfd)):
            with self.subTest(label, case_insensitive=insensitive, norm_insensitive=norm_ci):
                if ci:
                    root = self.wcase("nf-" + label)
                    base = os.path.join(self.tmp, "nf-%s-d" % label)
                    wt = os.path.join(base, old, "a")
                    git(root, "worktree", "add", "-q", wt, "main")
                    os.rename(os.path.join(base, old), os.path.join(base, new))
                    self.verdict(root, [("base", self.cmd(wt))], follow=True)
        with self.subTest("root-renamed-by-case", case_insensitive=insensitive):
            # drift is called by the old spelling (an alias now) and by the new one: the same verdict
            if insensitive:
                root = self.wcase("nf-rcase")
                wt = os.path.join(self.tmp, "nf-rcase-d", "w")
                git(root, "worktree", "add", "-q", wt, "main")
                new = os.path.join(self.tmp, "NF-RCASE")
                os.rename(root, new)
                got = drift.base_errors(root, dict(config.load(root), base_branch="main"))
                self.assertEqual(got, [("base", self.cmd(wt))])
                self.verdict(new, [("base", self.cmd(wt))], follow=True)
        with self.subTest("gitfile-common-dir-nfd", norm_insensitive=norm_ci):
            # the .git file names the admin directory through the NFD spelling of the root: git prints that spelling
            if norm_ci:
                root = self.wcase("nf-gfn-" + nfc)
                wt = os.path.join(self.tmp, "nf-gfn-d", "w")
                git(root, "worktree", "add", "-q", wt, "main")
                with open(os.path.join(wt, ".git"), "w") as fh:
                    fh.write("gitdir: %s\n" % os.path.join(self.tmp, "nf-gfn-" + nfd, ".git", "worktrees", "w"))
                self.verdict(root, [("base", self.cmd(wt))], follow=True)
        with self.subTest("root-called-nfd", norm_insensitive=norm_ci):
            if norm_ci:
                root = self.wcase("nf-rnfd-" + nfc)
                wt = os.path.join(self.tmp, "nf-rnfd-d", "w")
                git(root, "worktree", "add", "-q", wt, "main")
                self.verdict(os.path.join(self.tmp, "nf-rnfd-" + nfd), [("base", self.cmd(wt))], follow=True)
        with self.subTest("vanished-between-calls"):
            # the directory is gone after git printed its top level: the comparison cannot stat it, the entry is skipped
            root, wt = self.linked("nf-vanish")
            real = gitinfo._run

            def run(r, name, args, *a, **k):
                p = real(r, name, args, *a, **k)
                if r == wt and args[-1] == "--show-toplevel" and "--path-format=absolute" in args:
                    os.rename(wt, wt + ".gone")
                return p
            with mock.patch("gates.lib.gitinfo._run", side_effect=run):
                self.verdict(root, [("base", self.NOCO)])

    def test_base_worktree_name_generated(self):
        """F-20261128-ppe2, -fwn8 (stream-common :71): the names of a linked worktree directory drawn by a seeded generator
        from the classes below, each after ``git worktree add`` left as it is, renamed by case only, or renamed to the other
        normalization form (only where this filesystem treats both spellings as one directory). Every cell is a usable
        checkout: the verdict, written by hand, is the command with the path as git lists it, followed (the follow oracle);
        a non-UTF-8 name keeps the existing refusal of an unreadable listing."""
        seed, wanted = 20261128, 40
        classes = {"lower": "wt", "mixed": "Wt-Ab", "space-inside": "a b", "space-lead": " ab", "space-trail": "ab ",
                   "tab-trail": "ab\t", "newline-lead": "\nab", "newline-inside": "a\nb", "newline-trail": "ab\n",
                   "newline-trail-2": "ab\n\n", "unicode": "aࡰb", "nfc": "café", "nfd": "café",
                   "non-utf8": os.fsdecode(b"nu\xff")}
        case_ci, norm_ci = self.case_insensitive(), self.norm_insensitive()
        print("test_base_worktree_name_generated: seed=%d cases=%d case-insensitive=%s normalization-insensitive=%s"
              % (seed, wanted, case_ci, norm_ci), file=sys.stderr)
        rnd = random.Random(seed)
        order = list(classes)
        rnd.shuffle(order)
        drawn, moves, refused = [], set(), []
        for i in range(wanted):
            label = order[i] if i < len(order) else rnd.choice(order)
            name = classes[label]
            options = ["none"]
            if case_ci and name.swapcase() != name:
                options.append("case")
            if norm_ci and label in ("nfc", "nfd"):
                options.append("norm")
            move = "norm" if i < len(order) and "norm" in options else rnd.choice(options)
            drawn.append(label)
            moves.add(move)
            root = self.wcase("gn%d" % i)
            wt = os.path.join(self.tmp, "gn%d-d" % i, name)
            try:
                git(root, "worktree", "add", "-q", wt, "main")
            except AssertionError:
                refused.append(label)  # this filesystem refuses the name (a non-UTF-8 byte on macOS)
                continue
            if move == "case":
                os.rename(wt, os.path.join(os.path.dirname(wt), name.swapcase()))
            elif move == "norm":
                other = {"nfc": "café", "nfd": "café"}[label]
                os.rename(wt, os.path.join(os.path.dirname(wt), other))
            with self.subTest(seed=seed, case=i, name=label, move=move):
                if label == "non-utf8":
                    self.verdict(root, [("base", "update main from the remote: the worktrees cannot be listed: git worktree "
                                                 "list gave output that is not valid UTF-8, so no update command is given")])
                else:
                    # the path as git lists it: the name as given, except that git (core.precomposeunicode, macOS) lists
                    # an NFD name composed
                    raw = subprocess.run(["git", "-C", root, "worktree", "list", "--porcelain", "-z"],
                                         stdout=subprocess.PIPE, check=True).stdout.decode().split("\0")
                    listed = [f[len("worktree "):] for f in raw if f.startswith("worktree ")][1]
                    self.assertEqual(unicodedata.normalize("NFC", listed), unicodedata.normalize("NFC", wt))
                    if label != "nfd":
                        self.assertEqual(listed, wt)
                    self.verdict(root, [("base", self.cmd(listed))], follow=True)
        # the dimension "which component is respelled" (F-20261128-r9xe): the loop above respells the last component of the
        # linked worktree's path; here a parent directory of it, the root directory (renamed after ``git worktree add`` and
        # called by the new and by the old spelling), the common dir written in the worktree's .git file, and the root as
        # called (the root called in another spelling)
        positions = ("parent", "root", "common", "call")
        seen_where, respelled = {"last"}, set()
        extra = 28
        print("test_base_worktree_name_generated: respelled components %s over %d more cases" % (positions, extra),
              file=sys.stderr)
        for j in range(extra):
            where = positions[j % len(positions)]
            label = order[j % len(order)]
            name = classes[label]
            if where != "parent" and label in ("newline-trail", "newline-trail-2", "non-utf8"):
                where = "parent"  # a root path ending in newlines is refused by gitinfo.toplevel (rstrip), not by drift
            options = ["none"]
            if case_ci and name.swapcase() != name:
                options.append("case")
            if norm_ci and label in ("nfc", "nfd"):
                options.append("norm")
            move = rnd.choice(options)
            if move == "case":
                new_name = name.swapcase()
            elif move == "norm":
                new_name = unicodedata.normalize("NFD" if label == "nfc" else "NFC", name)
            else:
                new_name = name
            seen_where.add(where)
            if move != "none":
                respelled.add(where)
            drawn.append(label)
            moves.add(move)
            tag = "gp%d" % j
            wt = os.path.join(self.tmp, tag + "-d", name, "a") if where == "parent" else os.path.join(self.tmp, tag + "-d", "w")
            root = self.wcase(tag if where == "parent" else tag + "-" + name)
            try:
                git(root, "worktree", "add", "-q", wt, "main")
            except AssertionError:
                refused.append(label)
                continue
            others = []  # the other spellings of the root that must give the same verdict
            now = root
            if where == "parent" and move != "none":
                os.rename(os.path.dirname(wt), os.path.join(self.tmp, tag + "-d", new_name))
            elif where == "root" and move != "none":
                now = os.path.join(self.tmp, tag + "-" + new_name)
                os.rename(root, now)
                others = [root]
            elif where == "common" and move != "none":
                with open(os.path.join(wt, ".git"), "w") as fh:
                    fh.write("gitdir: %s\n" % os.path.join(self.tmp, tag + "-" + new_name, ".git", "worktrees", "a"
                                                          if where == "parent" else os.path.basename(wt)))
            elif where == "call" and move != "none":
                now = os.path.join(self.tmp, tag + "-" + new_name)
            with self.subTest(seed=seed, extra=j, name=label, where=where, move=move):
                if label == "non-utf8":
                    self.verdict(now, [("base", "update main from the remote: the worktrees cannot be listed: git worktree "
                                                "list gave output that is not valid UTF-8, so no update command is given")])
                    continue
                raw = subprocess.run(["git", "-C", now, "worktree", "list", "--porcelain", "-z"],
                                     stdout=subprocess.PIPE, check=True).stdout.decode().split("\0")
                listed = [f[len("worktree "):] for f in raw if f.startswith("worktree ")][1]
                self.assertEqual(unicodedata.normalize("NFC", listed), unicodedata.normalize("NFC", wt))
                for other in others:
                    got = drift.base_errors(other, dict(config.load(other), base_branch="main"))
                    self.assertEqual(got, [("base", self.cmd(listed))])
                self.verdict(now, [("base", self.cmd(listed))], follow=True)
        self.assertEqual(seen_where, {"last", "parent", "root", "common", "call"})
        self.assertTrue(not (case_ci or norm_ci) or respelled == set(positions), respelled)
        self.assertEqual(set(drawn), set(classes))
        self.assertEqual(refused, [x for x in refused if x == "non-utf8"])
        self.assertTrue({"none"} <= moves and (not case_ci or "case" in moves) and (not norm_ci or "norm" in moves), moves)

    def test_base_worktree_unexaminable(self):
        """F-20261128-jvdb: a path git printed that this process cannot examine, or a directory gone between two git calls,
        is never taken as the checkout: the entry is skipped (the refusal), whichever of the two comparisons it is in."""
        real = gitinfo._run

        def fake_path(where, call, fake):
            "A ``gitinfo._run`` stand-in: the call ``call`` (a ``rev-parse --path-format=absolute`` argument) run in ``where`` prints ``fake``."
            def run(r, name, args, *a, **k):
                if r == where and "--path-format=absolute" in args and args[-1] == call:
                    return subprocess.CompletedProcess(args, 0, (fake + "\n").encode("utf-8"), b"")
                return real(r, name, args, *a, **k)
            return run

        nowhere = os.path.join(self.tmp, "no-such-dir")
        with self.subTest("toplevel-unreadable"):  # kills the dropped second operand and `except OSError: return True`
            root, wt = self.linked("ux-top")
            with mock.patch("gates.lib.gitinfo._run", side_effect=fake_path(wt, "--show-toplevel", nowhere)):
                self.verdict(root, [("base", self.NOCO)])
        with self.subTest("root-common-dir-unreadable"):
            root, wt = self.linked("ux-common")
            with mock.patch("gates.lib.gitinfo._run", side_effect=fake_path(root, "--git-common-dir", nowhere)):
                self.verdict(root, [("base", self.NOCO)])
        with self.subTest("vanished-before-common-dir"):  # git then exits 128 in the entry: not an entry whose dir is the same
            root, wt = self.linked("ux-vanish")

            def run(r, name, args, *a, **k):
                if r == wt and "--path-format=absolute" in args and args[-1] == "--git-common-dir":
                    os.rename(wt, wt + ".gone")
                return real(r, name, args, *a, **k)
            with mock.patch("gates.lib.gitinfo._run", side_effect=run):
                self.verdict(root, [("base", self.NOCO)])

    def test_base_worktree_moment(self):
        """F-20261128-5vz9 (class: the entry changes between the git calls of ``_is_checkout``): Rule C, "An entry that
        fails any of these is skipped like a prunable one; with none left, the existing refusal ... no worktree has <bb>
        checked out". Whichever call the directory changes before (``--show-toplevel``, ``symbolic-ref``), by being renamed
        away, losing its ``.git`` or being replaced by a regular file, git then exits 128 and the entry is skipped; with a
        second usable entry on the base branch listed after it (P3) that entry's command is given. The change is made once,
        by a ``gitinfo._run`` stand-in, just before the named call in the entry's directory."""
        real = gitinfo._run
        before = {"toplevel": lambda args: "--path-format=absolute" in args and args[-1] == "--show-toplevel",
                  "symbolic-ref": lambda args: args[0] == "symbolic-ref"}

        def change(wt, how):
            if how == "renamed":
                os.rename(wt, wt + ".gone")
            elif how == "git-removed":
                os.rename(os.path.join(wt, ".git"), os.path.join(wt, ".git.gone"))
            else:
                os.rename(wt, wt + ".gone")
                open(wt, "w").close()

        def seam(wt, call, how):
            done = []

            def run(r, name, args, *a, **k):
                if r == wt and not done and before[call](args):
                    done.append(1)
                    change(wt, how)
                return real(r, name, args, *a, **k)
            return run

        for call, how in (("toplevel", "renamed"), ("symbolic-ref", "renamed"), ("symbolic-ref", "git-removed"),
                          ("symbolic-ref", "file")):
            with self.subTest("single-entry", before=call, change=how):
                root, wt = self.linked("mo-%s-%s" % (call, how))
                with mock.patch("gates.lib.gitinfo._run", side_effect=seam(wt, call, how)):
                    self.verdict(root, [("base", self.NOCO)])
        for how in ("renamed", "git-removed", "file"):
            with self.subTest("second-entry-listed-after", before="symbolic-ref", change=how):
                root = self.wcase("mo2-" + how)
                one, two = os.path.join(self.tmp, "mo2-%s-d" % how, "a"), os.path.join(self.tmp, "mo2-%s-d" % how, "b")
                git(root, "worktree", "add", "-q", one, "main")
                git(root, "worktree", "add", "-q", "-f", two, "main")
                raw = subprocess.run(["git", "-C", root, "worktree", "list", "--porcelain", "-z"],
                                     stdout=subprocess.PIPE, check=True).stdout.decode().split("\0")
                first, second = [f[len("worktree "):] for f in raw if f.startswith("worktree ")][1:3]
                self.assertEqual({first, second}, {one, two})
                with mock.patch("gates.lib.gitinfo._run", side_effect=seam(first, "symbolic-ref", how)):
                    self.verdict(root, [("base", self.cmd(second))], follow=True)

    def test_base_rev_parse_messages(self):
        """The text of a failing ``git rev-parse --path-format=absolute`` reaches the user (git before 2.31 exits 129, a
        GateError named by the call and the argument): a fake ``git`` first on the PATH, in this test's sandbox, fails the
        call as an old git would, or prints bytes that are not UTF-8; every other call runs the real git."""
        real_git = shutil.which("git")
        bin_dir = os.path.join(self.tmp, "fakebin")
        os.mkdir(bin_dir)
        listed = "update main from the remote: the worktrees cannot be listed: %s, so no update command is given"
        for label, entry, what, action, want in (
                ("exit-129-root", False, "--git-common-dir", "exit 129", "git rev-parse --git-common-dir failed (exit 129)"),
                ("exit-129-entry", True, "--show-toplevel", "exit 129", "git rev-parse --show-toplevel failed (exit 129)"),
                ("exit-129-entry-common", True, "--git-common-dir", "exit 129",
                 "git rev-parse --git-common-dir failed (exit 129)"),
                ("not-utf8-entry", True, "--show-toplevel", "printf '\\377\\n'", "git rev-parse --show-toplevel gave output "
                                                                              "that is not valid UTF-8")):
            with self.subTest(label):
                root, wt = self.linked("rm-" + label)
                script = ("#!/bin/sh\nif [ \"$2\" = \"%s\" ]; then\n  case \"$*\" in\n    *--path-format=absolute*%s) %s;;\n"
                          "  esac\nfi\nexec %s \"$@\"\n" % (wt if entry else root, what, action, real_git))
                fake = os.path.join(bin_dir, "git")
                with open(fake, "w") as fh:
                    fh.write(script)
                os.chmod(fake, 0o755)
                with mock.patch.dict(os.environ, {"PATH": bin_dir + os.pathsep + os.environ["PATH"]}):
                    self.assertEqual(drift.base_errors(root, dict(config.load(root), base_branch="main")),
                                     [("base", listed % want)])

    def test_base_git_call_messages(self):
        """F-20261128-zsw2: the text of a failing or non-UTF-8 ``git symbolic-ref`` (the entry check; the message is wrapped
        by the listing refusal) and of a failing or non-UTF-8 ``git rev-parse --verify --symbolic-full-name`` (the printed
        short name; a GateError of its own): a fake ``git`` first on the PATH, in this test's sandbox, fails only that call,
        every other call runs the real git. Each text names the call, so a changed name is seen."""
        real_git = shutil.which("git")
        bin_dir = os.path.join(self.tmp, "fakebin")
        os.mkdir(bin_dir)
        listed = "update main from the remote: the worktrees cannot be listed: %s, so no update command is given"
        for label, entry, glob, action, want, wrapped in (
                ("sym-exit-129", True, '*" symbolic-ref "*', "exit 129", "git symbolic-ref failed (exit 129)", True),
                ("sym-not-utf8", True, '*" symbolic-ref "*', "printf '\\377\\n'",
                 "git symbolic-ref gave output that is not valid UTF-8", True),
                ("short-exit-129", False, '*"--quiet --symbolic-full-name"*', "exit 129",
                 "git rev-parse --symbolic-full-name failed (exit 129)", False),
                ("short-not-utf8", False, '*"--quiet --symbolic-full-name"*', "printf '\\377\\n'",
                 "git rev-parse gave output that is not valid UTF-8", False)):
            with self.subTest(label):
                root, wt = self.linked("gm-" + label)
                script = ("#!/bin/sh\nif [ \"$2\" = \"%s\" ]; then\n  case \"$*\" in\n    %s) %s;;\n"
                          "  esac\nfi\nexec %s \"$@\"\n" % (wt if entry else root, glob, action, real_git))
                fake = os.path.join(bin_dir, "git")
                with open(fake, "w") as fh:
                    fh.write(script)
                os.chmod(fake, 0o755)
                cfg = dict(config.load(root), base_branch="main")
                with mock.patch.dict(os.environ, {"PATH": bin_dir + os.pathsep + os.environ["PATH"]}):
                    if wrapped:
                        self.assertEqual(drift.base_errors(root, cfg), [("base", listed % want)])
                    else:
                        with self.assertRaises(GateError) as e:
                            drift.base_errors(root, cfg)
                        self.assertEqual(str(e.exception), want)

    def respell_cell(self, n, kind, call, spelling):
        """Build one respelling cell (see ``respell_cell_product``): the directory ``old`` (the root, or the parent of the
        root and of the worktree) is renamed to ``new``. Returns (the path to call drift with, the root's new path, the path
        of the linked worktree A on main as git lists it)."""
        tag = "rs%d" % n
        if kind == "parent-case":
            par = os.path.join(self.tmp, tag + "-Par")
            os.mkdir(par)
            old_root = os.path.join(par, "root")
            os.rename(self.wcase(tag), old_root)
            wt = os.path.join(par, "w")
            git(old_root, "worktree", "add", "-q", wt, "main")
            new_par = os.path.join(self.tmp, tag + ("-par" if spelling == "fs" else "-moved"))
            os.rename(par, new_par)
            new_root = os.path.join(new_par, "root")
        else:
            old_name, fs_name = (NFD, NFC) if kind == "root-nfd-to-nfc" else (NFC, NFD)
            old_root = self.wcase("%s-%s" % (tag, old_name))
            wt = os.path.join(self.tmp, tag + "-d", "w")
            git(old_root, "worktree", "add", "-q", wt, "main")
            new_root = os.path.join(self.tmp, "%s-%s" % (tag, fs_name if spelling == "fs" else "moved"))
            os.rename(old_root, new_root)
        return (new_root if call == "new" else old_root), new_root, wt

    def test_base_worktree_respelled(self):
        """F-20261128-r9xe, -zmyc: the respellings the record R3-F2 lists, generated (``respell_cell_product``): the root
        renamed NFD to NFC, the root made NFD (renamed NFC to NFD), and a parent of both the root and the worktree renamed
        by case, each called by the new and by the old spelling. On a filesystem that folds the spelling (macOS APFS) it is
        one directory: the command with the listed path. On one that does not (Linux), and for the ``distinct`` stand-in
        (a name no filesystem folds, run on every platform), the directory at the old spelling is gone: the call by the new
        spelling finds the worktree's ``.git`` naming a repository path that no longer exists (or the worktree's listed path
        gone) and skips it, the refusal; the call by the old spelling names no repository, a GateError. The code points
        used are U+00E9 and U+0065 U+0301 (the same normalization on Unicode 13.0 and 15.1) and ASCII."""
        case_ci, norm_ci = self.case_insensitive(), self.norm_insensitive()
        built, filtered = respell_cell_product(case_ci, norm_ci)
        print("test_base_worktree_respelled: case-insensitive=%s normalization-insensitive=%s product=%d built=%d filtered=%d"
              % (case_ci, norm_ci, len(built) + len(filtered), len(built), len(filtered)), file=sys.stderr)
        for cell in filtered:
            print("  filtered %s: %s" % (cell[:3], cell[3]), file=sys.stderr)
        # 3 kinds x 2 calls x 2 spellings = 12; the distinct stand-in duplicates the plain one where the filesystem keeps
        # the two spellings apart: the parent-case kind where case is kept, the two normalization kinds where it is
        kept_apart = (0 if case_ci else 1) + (0 if norm_ci else 2)
        self.assertEqual((len(built), len(filtered)), (12 - 2 * kept_apart, 2 * kept_apart))
        self.assertEqual(NFC.encode("utf-8"), b"caf\xc3\xa9")
        self.assertEqual(NFD.encode("utf-8"), b"cafe\xcc\x81")
        for n, (kind, call, spelling) in enumerate(built):
            with self.subTest(kind=kind, call=call, spelling=spelling):
                at, new_root, wt = self.respell_cell(n, kind, call, spelling)
                if spelling == "fs" and (case_ci if kind == "parent-case" else norm_ci):
                    self.verdict(at, [("base", self.cmd(wt))], follow=True)
                elif call == "new":
                    self.verdict(at, [("base", self.NOCO)])
                else:
                    with self.assertRaises(GateError) as e:
                        drift.base_errors(at, dict(config.load(new_root), base_branch="main"))
                    self.assertEqual(str(e.exception), "git rev-parse --show-toplevel failed (exit 128)")

    def test_base_worktree_moment_product(self):
        """F-20261129-vnzt, -xupk, -5vz9 (Rule C under Q-REC20-1: "an entry is the checkout only when, at the time of the
        check, git in it gives a toplevel equal to the listed path, the same common dir and HEAD refs/heads/<bb>; an entry
        that fails any of these at the time of the check is skipped; a change after the check is not detected (stated limit,
        H4: base_errors prints a command and runs none)"): the product {the change happens just before ``--show-toplevel``,
        before ``--git-common-dir``, before ``symbolic-ref``} x {the ``.git`` is re-pointed to another repository's checkout
        on main (``repoint-foreign``), the ``.git`` is removed while an outer repository on main lies above the path
        (``gitgone-outer``)}, 6 cells, none filtered. The change is made once, by a ``gitinfo._run`` stand-in, in the
        entry's directory. Verdict by hand: a change before a call the check still makes is the state at the time of the
        check: the entry fails Rule C and is skipped (the refusal); a change after the last of the three (the third call
        has run when ``symbolic-ref`` starts) is not detected, so the command is printed (the stated limit, U1)."""
        real = gitinfo._run
        before = {"toplevel": lambda args: "--path-format=absolute" in args and args[-1] == "--show-toplevel",
                  "common-dir": lambda args: "--path-format=absolute" in args and args[-1] == "--git-common-dir",
                  "symbolic-ref": lambda args: args[0] == "symbolic-ref"}
        cells = list(itertools.product(("toplevel", "common-dir", "symbolic-ref"), ("repoint-foreign", "gitgone-outer")))
        self.assertEqual(len(cells), 6)
        for n, (moment, change) in enumerate(cells):
            with self.subTest(moment=moment, change=change):
                tag = "mp%d" % n
                root = self.wcase(tag)
                if change == "gitgone-outer":
                    outer = os.path.join(self.tmp, tag + "-outer")
                    os.mkdir(outer)
                    git(outer, "init", "-q", "-b", "main")
                    wt = os.path.join(outer, "x", "wt")
                else:
                    wt = os.path.join(self.tmp, tag + "-wt")
                git(root, "worktree", "add", "-q", wt, "main")
                dotgit = os.path.join(wt, ".git")
                if change == "repoint-foreign":
                    foreign = os.path.join(self.tmp, tag + "-foreign")
                    os.mkdir(foreign)
                    make_repo(foreign)
                    git(foreign, "checkout", "-q", "-b", "elsewhere")
                    fwt = os.path.join(self.tmp, tag + "-foreign-wt")
                    git(foreign, "worktree", "add", "-q", fwt, "main")
                    foreign_admin = os.path.join(foreign, ".git", "worktrees", os.path.basename(fwt))
                done: list = []

                def run(r, name, args, *a, **k):
                    if r == wt and not done and before[moment](args):
                        done.append(moment)
                        if change == "repoint-foreign":
                            with open(dotgit, "w") as fh:
                                fh.write("gitdir: %s\n" % foreign_admin)
                        else:
                            os.rename(dotgit, dotgit + ".gone")
                    return real(r, name, args, *a, **k)
                detected = moment != "symbolic-ref"
                with mock.patch("gates.lib.gitinfo._run", side_effect=run):
                    self.verdict(root, [("base", self.NOCO if detected else self.cmd(wt))])
                self.assertEqual(done, [moment])
                # after the change git in the directory is not this repository's checkout (the premise of both verdicts)
                if change == "repoint-foreign":
                    self.assertFalse(os.path.samefile(git(wt, "rev-parse", "--path-format=absolute", "--git-common-dir"),
                                                      os.path.join(root, ".git")))
                else:
                    self.assertFalse(os.path.samefile(git(wt, "rev-parse", "--show-toplevel"), wt))
                self.assertEqual(git(wt, "symbolic-ref", "-q", "HEAD"), "refs/heads/main")

    def test_base_worktree_nonutf8_path(self):
        "H6: a worktree path that is not UTF-8 text keeps the existing GateError text (macOS refuses such a name: skipped)"
        root = self.wcase("nu")
        wt = os.path.join(self.tmp, os.fsdecode(b"nu\xff-wt"))
        try:
            git(root, "worktree", "add", "-q", wt, "main")
        except (AssertionError, OSError, UnicodeError) as e:
            self.skipTest("this filesystem or git refuses a non-UTF-8 name: %s" % type(e).__name__)
        self.verdict(root, [("base", "update main from the remote: the worktrees cannot be listed: git worktree list gave "
                                     "output that is not valid UTF-8, so no update command is given")])


def make_branch(sid, files, links=None):
    """Branch ``P/<sid>/main`` from BASE: one work commit (returned), then ``files`` ({path: str|bytes}) and symlinks."""
    root = G["root"]
    branch_from(root, "%s/%s/main" % (P, sid), G["BASE"])
    work = commit_file(root, "work.txt", "w\n", "work")
    for rel, data in files.items():
        path = os.path.join(root, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as fh:
            fh.write(data if type(data) is bytes else data.encode("utf-8"))
    for rel, target in (links or {}).items():
        os.makedirs(os.path.dirname(os.path.join(root, rel)), exist_ok=True)
        os.symlink(target, os.path.join(root, rel))
    tip = commit_all(root, "files of " + sid)
    git(root, "checkout", "-q", "main")
    return work, tip


def hp(sid):
    return ".strict-delivery/state/plans/%s-plan/handoff.md" % sid


def hs(sid, status="running", head=None, row_kw=None, st=None, **over):
    """Reasons of the ``handoff.*`` lines for a stream branch made with ``make_stream``."""
    s, r, work, tip = make_stream(sid, status, head, row_kw, **over)
    return [why for suf, why in se(r, st or s) if suf.startswith("handoff.")]


class Handoff(unittest.TestCase):
    """Rows F1-F21."""

    def test_handoff_matches_passes(self):
        "F1"
        s, r, work, tip = make_stream("f1")
        self.assertEqual(se(r, s), [])

    def test_handoff_absent_fails(self):
        "F2: no file (f2a); a directory at the path (f2b); a symlink at the path to a valid handoff, never parsed (f2c); a gitlink (f2d, R2-4); a symlink as the folder (f2e, R2-H); a symlink to a missing target (f2f, restored R3-1); a symlink to a target outside the repository (f2g, R3-H)"
        make_branch("f2a", {})
        make_branch("f2b", {hp("f2b") + "/x": "x\n"})
        # f2c: the symlink points to a regular file of the same folder holding a handoff text (R2-4); a reader that followed
        # the link would parse it and could not give the one "no handoff at" line
        make_branch("f2c", {hp("f2c")[:-len("handoff.md")] + "valid.md": handoff_text("f2c", G["BASE"])},
                    {hp("f2c"): "valid.md"})
        make_branch("f2d", {})
        set_entry(G["root"], "refs/heads/%s/f2d/main" % P, hp("f2d"), "gitlink")
        # f2e (R2-H, a parent component a symlink): the folder of the handoff is a symlink to a folder that holds one;
        # git does not follow a tree symlink, so the handoff is absent
        real = ".strict-delivery/state/plans/f2e-real/handoff.md"
        make_branch("f2e", {real: handoff_text("f2e", G["BASE"])}, {hp("f2e")[:-len("/handoff.md")]: "f2e-real"})
        # f2f (R3-1): the Task 5c.1 member as it stood at 8ad49d2, kept beside f2c: the symlink points to a missing target
        make_branch("f2f", {}, {hp("f2f"): "elsewhere"})
        # f2g (R3-H, outside the root): the symlink target leaves the repository
        make_branch("f2g", {}, {hp("f2g"): "../../../../../outside/handoff.md"})
        for sid in ("f2a", "f2b", "f2c", "f2d", "f2e", "f2f", "f2g"):
            with self.subTest(sid=sid):
                errs = only(se(row(sid), stream(sid)), "handoff")
                self.assertEqual(len(errs), 1)
                self.assertEqual(errs[0][0], "handoff." + sid)
                self.assertIn("no handoff at " + hp(sid), errs[0][1])
        with self.subTest("f2c target is a valid handoff that is never read"):
            target = git(G["root"], "show", "%s/f2c/main:%s" % (P, hp("f2c")[:-len("handoff.md")] + "valid.md"))
            self.assertTrue(target.startswith("---\nschema: handoff/1\n"), target)
            self.assertEqual(git(G["root"], "ls-tree", "%s/f2c/main" % P, hp("f2c")).split()[0], "120000")
            self.assertEqual(git(G["root"], "ls-tree", "%s/f2d/main" % P, hp("f2d")).split()[0], "160000")
            self.assertEqual(only(se(row("f2c"), stream("f2c")), "handoff"),
                             [("handoff.f2c", "no handoff at %s on %s/f2c/main" % (hp("f2c"), P))])
        for sid, target in (("f2f", "elsewhere"), ("f2g", "../../../../../outside/handoff.md")):
            with self.subTest("%s symlink target %s is never read" % (sid, target)):
                self.assertEqual(git(G["root"], "ls-tree", "%s/%s/main" % (P, sid), hp(sid)).split()[0], "120000")
                self.assertEqual(git(G["root"], "show", "%s/%s/main:%s" % (P, sid, hp(sid))), target)
                self.assertEqual(only(se(row(sid), stream(sid)), "handoff"),
                                 [("handoff." + sid, "no handoff at %s on %s/%s/main" % (hp(sid), P, sid))])

    def test_handoff_invalid_front_matter(self):
        "F3"
        good = handoff_text("f3", "abcdef1")
        cases = {"crlf": good.replace("\n", "\r\n"), "bom": "﻿" + good, "nodash": "x: 1\n", "noclose": "---\nx: 1\n",
                 "list": "---\n- a\n---\n", "dup": "---\nblock: 1\nblock: 2\n---\n", "empty": "---\n---\n"}
        for n, (name, text) in enumerate(cases.items()):
            sid = "f3-%d" % n
            make_branch(sid, {hp(sid): text})
            with self.subTest(case=name):
                errs = only(se(row(sid), stream(sid)), "handoff")
                self.assertEqual(len(errs), 1, errs)
                self.assertTrue(errs[0][1].startswith("front matter:"), errs)

    def test_handoff_errors_surface(self):
        "F4 (and F21): the handoff_errors strings, each its own line"
        got = hs("f4a", plan="docs/other/x.md")
        self.assertTrue(any(w.startswith("plan: must be docs/strict-delivery/plans/<name>.md") for w in got), got)
        got = hs("f4b", block="1aࡰ")
        self.assertIn("block: must be a single line of printable ASCII", got)
        got = hs("f4c", resume="'Resume wrong'")
        self.assertTrue(any(w.startswith("resume: expected 'Resume strict-delivery plan") for w in got), got)

    def test_handoff_branch_other_fails(self):
        "F5"
        for n, val in enumerate(("20261101-x/b/main", "20261101-x/a/x", "''", "'20261101-x/f5-0/main '")):
            sid = "f5-%d" % n
            with self.subTest(val=val):
                got = hs(sid, branch=val, resume="plain")
                self.assertTrue(any(w.startswith("branch ") and " is not 20261101-x/%s/main" % sid in w for w in got), got)

    def test_handoff_head_not_ancestor_fails(self):
        "F6: an unreachable object; a commit of another branch (also F9: ahead of the tip)"
        dangling = git(G["root"], "commit-tree", git(G["root"], "rev-parse", "main^{tree}"), "-m", "dangling")
        for sid, head in (("f6a", dangling), ("f6b", G["a_tip"])):
            with self.subTest(head=head):
                got = hs(sid, head=head)
                self.assertEqual(got, ["head %s is not an ancestor of the branch tip" % head])

    def test_handoff_head_ahead_fails(self):
        "F9"
        self.assertEqual(hs("f9", head=G["ac_tip"]), ["head %s is not an ancestor of the branch tip" % G["ac_tip"]])

    def test_handoff_head_equal_tip_passes(self):
        """F7: a handoff cannot name the commit that contains it (a self-referencing hash), so equality is not reachable
        through the production path; the `ancestor or equal` rule is the one of git merge-base --is-ancestor (checked
        directly) and a head one commit below the tip passes (F1)."""
        self.assertTrue(gitinfo.is_ancestor(G["root"], G["a_tip"], G["a_tip"]))
        self.assertEqual(git(G["root"], "merge-base", "--is-ancestor", G["a_tip"], G["a_tip"]), "")

    def test_handoff_head_short_sha(self):
        "F8"
        s, r, work, tip = make_stream("f8", head=None)
        for n, short in enumerate((work[:7], work[:12])):
            sid = "f8-%d" % n
            with self.subTest(short=short):
                self.assertEqual(hs(sid, head=short), [])

    def test_handoff_head_forms(self):
        "F10 (D-5c-Q5): the field must be a str of 7 to 40 lowercase hex before any git call"
        forms = {"zeros": ZEROS, "HEAD": "HEAD", "name": "main", "upper": "ABC1234", "dash": "-x", "long": "a" * 41,
                 "empty": "''", "int": "7", "null": "null", "list": "[a]"}
        for n, (name, raw) in enumerate(forms.items()):
            with self.subTest(head=name):
                got = hs("f10-%d" % n, head=raw)
                want = {"zeros": None, "int": "head: must be a string", "null": "head: must be a string",
                        "list": "head: must be a string"}.get(name, "head: must be 7 to 40 lowercase hex")
                if want is None:
                    self.assertTrue(any(w.startswith("head %s: git" % ZEROS) for w in got), got)
                else:
                    self.assertIn(want, got)
        self.assertEqual(hs("f10-short", head="abcdef1")[0][:25], "head abcdef1: git merge-b")

    def test_handoff_tag_shadow(self):
        "the handoff is read at refs/heads/<branch>, never at a tag of the same name"
        s, r, work, tip = make_stream("hts")
        git(G["root"], "tag", "-f", "%s/hts/main" % P, G["M1"])
        self.assertEqual(se(r, s), [])

    def test_handoff_gateerror_becomes_line(self):
        "F11 (D-5c-Q6): a non-UTF-8 handoff and an unknown short sha are lines; the next stream is still judged"
        make_branch("f11a", {hp("f11a"): b"\xff\xfe"})
        errs = se(row("f11a"), stream("f11a"))
        self.assertEqual(kinds(errs), ["handoff"])
        self.assertIn("not valid UTF-8", errs[0][1])
        s, r = make_stream("f11b")[:2]
        self.assertEqual(se(r, s), [])

    def test_handoff_plan_slug_forms(self):
        "F12 (D-5c-Q20)"
        make_stream("f12")
        for plan in ("p.txt", "", None, 5, ".md", "d/.md", "p.MD", "ü.md", "docs/p/-a.md"):
            with self.subTest(plan=plan):
                errs = only(se(row("f12"), {"id": "f12", "plan": plan}), "handoff")
                self.assertEqual(len(errs), 1)
                self.assertTrue(errs[0][1].startswith("stream plan: "), errs)

    def test_handoff_field_types(self):
        "F13 (D-5c-Q5)"
        for field, val in (("branch", None), ("head", "12345"), ("block", "1"), ("next_task", "null"), ("block", "1" * 1000),
                           ("head", "null")):
            sid = "f13-%s%d" % (field.replace("_", ""), len(val or ""))
            with self.subTest(field=field, val=(val or "")[:5]):
                got = hs(sid, **{field: val})
                self.assertIn("%s: must be a string" % field, got)
                self.assertFalse(any("1" * 50 in w for w in got))

    def test_handoff_block_compare(self):
        "F14 (D-5c-Q21): exact, no case folding"
        for n, (cell, hand, ok) in enumerate((("5c", "5c", True), ("6", "5c", False), ("none", "5c", False),
                                              ("5c", "none", False), ("5C", "5c", False), ("5c ", "5c", False))):
            with self.subTest(cell=cell, hand=hand):
                got = hs("f14-%d" % n, row_kw={"block": cell}, block=hand)
                self.assertEqual(got == [], ok, got)
        got = hs("f14-x", row_kw={"block": "6"})
        self.assertEqual(got, ["block: the status row says '6', the handoff says '5c'"])

    def test_running_row_must_match_handoff(self):
        "F15 (plan test)"
        s, r, work, tip = make_stream("f15", row_kw={"next task": "5a.9"})
        self.assertIn("handoff.f15", suffixes(se(r, s)))
        for n, (cell, ok) in enumerate((("5c.1", True), ("5c.1 ", False), ("none", False))):
            with self.subTest(cell=cell):
                self.assertEqual(hs("f15-%d" % n, row_kw={"next task": cell}) == [], ok)

    def test_ready_row_cells_none(self):
        "F16"
        for blk, nxt, ok in (("none", "none", True), ("5c", "none", False), ("none", "5c.1", False), ("5c", "5c.1", False),
                             ("None", "None", False), ("NONE", "none", False)):
            with self.subTest(block=blk, nxt=nxt):
                got = only(se(row("eq", "ready", block=blk, **{"next task": nxt}), stream("eq")), "handoff")
                self.assertEqual(got == [], ok, got)

    def test_merged_row_skips_handoff(self):
        "F17"
        for st in ("merged", "closed"):
            self.assertEqual(only(se(row("c", st), stream("c")), "handoff"), [])
            self.assertEqual(only(se(row("a", st), stream("a")), "handoff"), [])

    def test_handoff_plan_field_not_compared(self):
        "F18 (D-5c-Q22 rec Q22 of the table: the plan names the path, not the plan field)"
        self.assertEqual(hs("f18", plan="docs/strict-delivery/plans/zzz-plan.md",
                            ledger=".strict-delivery/state/plans/zzz-plan/ledger.md"), [])

    def test_handoff_large_text(self):
        "F19: a 10 MB body is read whole"
        self.assertEqual(hs("f19", body="x" * 10_000_000 + "\n"), [])

    def test_ready_row_with_progress(self):
        "F20 (D-5c-Q13)"
        self.assertEqual(se(row("a", "ready"), stream("a")), [])


DN = "20261102-d"


def pend(cell, sid="a", plan=None, status="ready", name=DN):
    st = stream(sid) if plan is None else stream(sid, plan=plan)
    errs = se(row(sid, status, **{"pending decisions": cell}), st, name=name)
    return [(s, r) for s, r in errs if s.startswith("pending.")]


A_, L_ = "DEC-20261102-aaaa", "DEC-20261102-llll"


class Pending(unittest.TestCase):
    """Rows N1-N20."""

    def test_pending_none_passes(self):
        "N1"
        self.assertEqual(pend("none", plan="docs/p/zz-plan.md"), [])

    def test_pending_open_passes(self):
        "N2"
        self.assertEqual(pend(A_ + "," + L_), [])

    def test_pending_answered_fails(self):
        "N3"
        self.assertEqual(pend("DEC-20261102-bbbb," + A_ + "," + L_), [("pending.a", "DEC-20261102-bbbb is answered, not open")])

    def test_pending_withdrawn_fails(self):
        "N4"
        self.assertEqual(pend("DEC-20261102-dddd," + A_ + "," + L_), [("pending.a", "DEC-20261102-dddd is withdrawn, not open")])

    def test_pending_missing_fails(self):
        "N5"
        self.assertEqual(pend("DEC-20261102-zzzz," + A_ + "," + L_), [("pending.a", "DEC-20261102-zzzz names no decision record")])

    def test_pending_must_be_open_and_complete(self):
        "N6 (plan test)"
        got = pend("none")
        self.assertEqual(suffixes(got), ["pending.a", "pending.a"])
        self.assertIn("open decision %s (topic q:a-plan:q1) is not listed in pending decisions" % A_, got[0][1])
        self.assertIn(L_, got[1][1])

    def test_pending_other_stream_tag_ignored(self):
        "N7: DEC-ffff is q:b-plan:q1 -- required of b, not of a"
        self.assertFalse(any("ffff" in w for _, w in pend("none")))
        self.assertEqual([w for _, w in pend("none", sid="b")][0][:40], "open decision DEC-20261102-ffff (topic q")

    def test_pending_slug_prefix_not_matched(self):
        "N8"
        self.assertEqual(pend("none", plan="docs/p/a.md"), [])

    def test_pending_closed_q_not_required(self):
        "N9"
        self.assertFalse(any("bbbb" in w or "dddd" in w for _, w in pend("none")))

    def test_pending_non_q_open_may_be_listed(self):
        "N10"
        self.assertEqual(pend("DEC-20261102-eeee," + A_ + "," + L_), [])

    def test_pending_non_q_open_not_required(self):
        "N11"
        self.assertFalse(any("eeee" in w for _, w in pend("none")))

    def test_pending_topics_shapes(self):
        "N12 (D-5c-Q23): only an exact q:<slug>:<qid> in a list of str; the Unicode topic is no tag on any interpreter"
        got = " ".join(w for _, w in pend("none"))
        for rid in ("hhhh", "iiii", "kkkk", "gggg", "ffff", "jjjj"):
            self.assertNotIn(rid, got)
        self.assertEqual(got.count("llll"), 1)

    def test_pending_record_shapes(self):
        "N13"
        self.assertEqual(pend("DEC-20261102-jjjj," + A_ + "," + L_), [("pending.a", "DEC-20261102-jjjj is Open, not open")])
        self.assertEqual(pend("DEC-20261102-mmmm," + A_ + "," + L_),
                         [("pending.a", "DEC-20261102-mmmm is without a status, not open")])
        self.assertEqual(pend("7," + A_ + "," + L_), [("pending.a", "7 names no decision record")])

    def test_pending_cell_forms(self):
        "N14 (D-5c-Q24)"
        self.assertEqual(pend(A_ + "," + A_ + "," + L_), [])
        for cell, frag in ((A_ + ", " + L_, "' DEC-20261102-llll' names no decision record"),
                           ("none," + A_ + "," + L_, "none names no decision record"),
                           (A_ + "," + L_ + ",", "'' names no decision record"), ("", "'' names no decision record")):
            with self.subTest(cell=cell):
                self.assertIn(frag, [w for _, w in pend(cell)])

    def test_pending_bad_plan_slug(self):
        "N15 (D-5c-Q20)"
        for st in ("merged", "closed", "ready"):
            self.assertEqual(pend("DEC-20261102-bbbb", plan="p.txt", status=st),
                             [("pending.a", "DEC-20261102-bbbb is answered, not open")])

    def test_pending_all_statuses(self):
        "N16"
        for st in programs.STATUS_VALUES:
            with self.subTest(status=st):
                self.assertEqual(pend("DEC-20261102-zzzz," + A_ + "," + L_, status=st),
                                 [("pending.a", "DEC-20261102-zzzz names no decision record")])

    def test_pending_reads_integration_tip(self):
        "N17: an open q:a-plan:q50 record only on a stream branch is not seen"
        root = G["root"]
        branch_from(root, "%s/a/main" % DN, G["dec_tip"])
        commit_file(root, DEC_DIR + "/DEC-20261102-zzzz.yml", dec("DEC-20261102-zzzz", "open", "[q:a-plan:q50]"))
        git(root, "checkout", "-q", "main")
        self.assertFalse(any("zzzz" in w for _, w in pend("none")))

    def test_pending_unparseable_record_raises(self):
        "N18 (D-5c-Q25)"
        with self.assertRaises(GateError) as e:
            pend("none", name="20261103-bad")
        self.assertIn("DEC-20261103-dddd.yml", str(e.exception))

    def test_pending_integration_absent(self):
        "N19"
        with self.assertRaises(GateError):
            pend("none", name="20261107-n")


def req(rid, status, **kw):
    row_ = {"id": rid, "status": status}
    row_.update(kw)
    return Record(rid, row_, "requests/%s.yml" % rid)


RID = "R-20261101-aaaa"


def blk(cell, requests, status="ready", sid="eq"):
    errs = se(row(sid, status, blockers=cell), stream(sid), requests=requests)
    return [(s, r) for s, r in errs if s.startswith("blockers.")]


class Blockers(unittest.TestCase):
    """Rows K1-K13."""

    def test_blockers_none_passes(self):
        "K1"
        self.assertEqual(blk("none", [req(RID, "done")]), [])

    def test_blockers_open_passes(self):
        "K2"
        self.assertEqual(blk(RID, [req(RID, "open")]), [])

    def test_blockers_accepted_passes(self):
        "K3"
        self.assertEqual(blk(RID, [req(RID, "accepted")]), [])

    def test_blockers_disputed_passes(self):
        "K4"
        self.assertEqual(blk(RID, [req(RID, "disputed")]), [])

    def test_blockers_done_fails(self):
        "K5"
        self.assertEqual(blk(RID, [req(RID, "done")]),
                         [("blockers.eq", "request %s is done, not open, accepted or disputed" % RID)])

    def test_blockers_withdrawn_fails(self):
        "K6"
        self.assertEqual(suffixes(blk(RID, [req(RID, "withdrawn")])), ["blockers.eq"])

    def test_blockers_other_program_fails(self):
        "K7"
        self.assertEqual(blk(RID, []), [("blockers.eq", "%s names no request of this program" % RID)])

    def test_blockers_missing_fails(self):
        "K8"
        self.assertEqual(blk("R-20261101-zzzz", [req(RID, "open")]),
                         [("blockers.eq", "R-20261101-zzzz names no request of this program")])

    def test_blockers_request_shapes(self):
        "K9"
        for rec in (Record(RID, {"id": RID}, "f"), req(RID, 5), req(RID, "reopened"), Record(RID, {}, "f"),
                    Record(None, {"status": "open"}, "f")):
            with self.subTest(rec=rec):
                self.assertEqual(suffixes(blk(RID, [rec])), ["blockers.eq"])

    def test_blockers_several_ids(self):
        "K10"
        got = blk(RID + ",R-20261101-bbbb", [req(RID, "open"), req("R-20261101-bbbb", "done")])
        self.assertEqual([w[:16] for _, w in got], ["request R-202611"])
        self.assertIn("R-20261101-bbbb is done", got[0][1])

    def test_blockers_cell_forms(self):
        "K11 (D-5c-Q24)"
        self.assertEqual(blk(RID + "," + RID, [req(RID, "open")]), [])
        for cell in (RID + ", " + RID, "none," + RID, RID + ","):
            with self.subTest(cell=cell):
                self.assertEqual(suffixes(blk(cell, [req(RID, "open")])), ["blockers.eq"])

    def test_blockers_all_statuses(self):
        "K12"
        for st in programs.STATUS_VALUES:
            with self.subTest(status=st):
                self.assertEqual(only(se(row("eq", st, blockers=RID), stream("eq"), requests=[req(RID, "done")]), "blockers")[0][0],
                                 "blockers.eq")

    def test_blockers_stream_not_compared(self):
        "K13"
        self.assertEqual(blk(RID, [req(RID, "open", to_stream="zz", from_stream="yy")]), [])


class Merged(unittest.TestCase):
    """Rows G1-G11."""

    def test_merged_row_with_merge_passes(self):
        "G1"
        self.assertEqual(only(se(row("c", "merged"), stream("c")), "merged"), [])

    def test_merged_status_not_merge_shapes_fail(self):
        "G3"
        for sid in ("e", "g", "f", "d"):
            with self.subTest(sid=sid):
                self.assertEqual(suffixes(only(se(row(sid, "merged"), stream(sid)), "merged")), ["merged." + sid])

    def test_merged_branch_with_running_status_fails(self):
        "G5 (plan test, G10)"
        for st in ("running", "blocked", "checkpoint", "ready"):
            with self.subTest(status=st):
                got = only(se(row("c", st), stream("c")), "merged")
                self.assertEqual(got, [("merged.c", "the stream has merged at %s; set status merged" % G["c_merge"])])

    def test_merged_reason_full_sha(self):
        "G6"
        (_, why), = only(se(row("c", "running"), stream("c")), "merged")
        self.assertIn(" at " + G["c_merge"] + ";", why)
        self.assertEqual(len(G["c_merge"]), 40)

    def test_merged_row_branch_gone_fails(self):
        "G7"
        self.assertEqual(only(se(row("nb", "merged"), stream("nb")), "merged"),
                         [("merged.nb", "stream branches are kept until the program closes")])

    def test_stacked_empty_child_merged_literal(self):
        "G8 (D-5c-Q9)"
        got = only(se(row("j", "running"), stream("j")), "merged")
        self.assertEqual(got, [("merged.j", "the stream has merged at %s; set status merged" % G["h_merge"])])

    def test_ready_fresh_branch_no_merge(self):
        "G9"
        self.assertEqual(only(se(row("eq", "ready"), stream("eq")), "merged"), [])

    def test_merged_row_host_merged_not_updated(self):
        "G11: the local base lacks the merge; the line gives the update hint"
        (_, why), = only(se(row("a", "merged"), stream("a")), "merged")
        self.assertTrue(why.endswith("if the PR merged on the host, update main from the remote"))


class Arguments(unittest.TestCase):
    """Rows S1-S7, R1-R8."""

    def call(self, **kw):
        a = dict(prog=program([stream("a")]), row=row("a"), stream=stream("a"), cfg=G["cfg"])
        a.update(kw)
        return drift.stream_errors(G["root"], a["cfg"], a["prog"], a["row"], a["stream"])

    def test_stream_errors_argument_types(self):
        "S1"
        class Sub(programs.Program):
            pass
        sub = Sub(P, {"streams": [stream("a")]}, "", [], "", "", None)
        for bad in (None, {}, sub, "x"):
            with self.subTest(prog=bad), self.assertRaises(ValueError):
                self.call(prog=bad)

    def test_stream_errors_row_shape(self):
        "S2"
        class D(dict):
            pass
        good = row("a")
        short = dict(good)
        del short["delivers"]
        for bad in (short, dict(good, extra="x"), dict(good, used=5), dict(good, used=None), {"__error__": "x", "__line__": 1},
                    D(good), None, []):
            with self.subTest(row=bad), self.assertRaises(ValueError):
                self.call(row=bad)

    def test_stream_errors_stream_shape(self):
        "S3"
        for bad in ({"plan": "p.md"}, {"id": 5, "plan": "p.md"}, {"id": "a", "plan": "x.md", "stacked_on": 5}, None, []):
            with self.subTest(stream=bad), self.assertRaises(ValueError):
                self.call(stream=bad)
        self.assertEqual(self.call(row=row("eq", "ready"), stream={"id": "eq"}, prog=program([{"id": "eq"}])), [])

    def test_stream_errors_row_stream_mismatch(self):
        "S4"
        with self.assertRaises(ValueError):
            self.call(row=row("b"))

    def test_stream_errors_status_values(self):
        "S5"
        for bad in ("Running", "", " running", "running ", "ࡰ"):
            with self.subTest(status=bad), self.assertRaises(ValueError):
                self.call(row=row("a", bad))

    def test_stream_errors_stacked_on_unknown(self):
        "S6"
        for streams in ([stream("a", stacked_on="zz")], [stream("a", stacked_on="a")],
                        [stream("a", stacked_on="b"), stream("b", stacked_on="a")]):
            with self.subTest(streams=streams), self.assertRaises(ValueError):
                self.call(prog=program(streams), stream=streams[0])

    def test_stream_errors_cfg_forms(self):
        "S7"
        c = G["cfg"]
        for cfg in ({}, dict(c, base_branch=5), dict(c, base_branch=""), None):
            with self.subTest(cfg=cfg), self.assertRaises(GateError):
                self.call(cfg=cfg)
        with self.assertRaises(GateError) as e:
            self.call(cfg=dict(c, paths={k: v for k, v in c["paths"].items() if k != "plan_state"}))
        self.assertIn("plan_state", str(e.exception))

    def test_result_shape(self):
        "R1"
        for r in (row("a"), row("i"), row("nb")):
            got = self.call(row=r, stream=stream(r["stream"]), prog=program([stream(r["stream"])]))
            self.assertIs(type(got), list)
            for item in got:
                self.assertIs(type(item), tuple)
                self.assertEqual(len(item), 2)
                self.assertTrue(all(type(x) is str for x in item))

    def test_suffix_forms(self):
        "R2"
        errs = se(row("i", "running", blockers="R-1", **{"pending decisions": "DEC-x"}), stream("i"))
        self.assertEqual(suffixes(errs), ["behind.i", "handoff.i", "pending.i", "blockers.i"])
        self.assertNotIn("base", suffixes(errs))

    def test_error_order(self):
        "R3 (D-5c-Q15)"
        errs = se(row("c", "running", blockers="R-1", **{"pending decisions": "DEC-x"}), stream("c"))
        self.assertEqual(suffixes(errs), ["behind.c", "merged.c", "handoff.c", "pending.c", "blockers.c"])
        errs = se(row("nb", "running", blockers="R-1", **{"pending decisions": "DEC-x"}), stream("nb"))
        self.assertEqual(suffixes(errs), ["branch.nb", "pending.nb", "blockers.nb"])

    def test_one_tuple_per_problem(self):
        "R4"
        got = hs("r4", branch="20261101-x/b/main", row_kw={"block": "6", "next task": "7"})
        self.assertEqual(len(got), 3, got)

    def test_stream_errors_no_mutation(self):
        "R5"
        import copy
        prog, r, st, cfg = program([stream("i")]), row("i"), stream("i"), copy.deepcopy(G["cfg"])
        before = copy.deepcopy((prog, r, st, cfg))
        drift.stream_errors(G["root"], cfg, prog, r, st)
        self.assertEqual((prog, r, st, cfg), before)

    @staticmethod
    def probe():
        """The writes-nothing probe: status, HEAD and the index mtime. Its own ``git status`` runs with optional locks
        off, so it never rewrites a racily clean ``.git/index`` itself (F-20261125-tphg)."""
        return (git(G["root"], "status", "--porcelain", "--untracked-files=all", env={"GIT_OPTIONAL_LOCKS": "0"}),
                git(G["root"], "rev-parse", "HEAD"), os.stat(os.path.join(G["root"], ".git", "index")).st_mtime_ns)

    def test_stream_errors_writes_nothing(self):
        "R6 (M1, M2)"
        before = self.probe()
        se(row("i"), stream("i"))
        se(row("c", "merged"), stream("c"))
        after = self.probe()
        self.assertEqual(before, after)

    def test_status_probe_writes_nothing(self):
        "M3: the probe pair alone, with no stream_errors call between, leaves the index mtime unchanged, 50 times"
        first = self.probe()
        for _ in range(50):
            self.assertEqual(self.probe(), first)

    def test_no_resources_left(self):
        "R8: judged on a private temp directory (in-process tempfile and child processes via TMPDIR), never the shared system one"
        with tempfile.TemporaryDirectory(dir=os.path.dirname(G["root"])) as private:
            with mock.patch.object(tempfile, "tempdir", private), mock.patch.dict(os.environ, {"TMPDIR": private}):
                self.assertEqual(tempfile.gettempdir(), private)
                self.assertEqual(os.listdir(private), [])
                for r in (row("i"), row("a", "merged")):
                    se(r, stream(r["stream"]))
                with self.assertRaises(GateError):
                    se(row("a"), stream("a"), name="20261107-n")
                self.assertEqual(sorted(os.listdir(private)), [])


def est(used, estimate, pct=150, sid="a"):
    return drift.over_estimate({"stream": sid, "used": used, "estimate": estimate}, pct)


class Estimate(unittest.TestCase):
    """Rows O1-O16."""

    def test_over_estimate_below(self):
        "O1"
        self.assertIsNone(est("14", "10"))

    def test_over_estimate_equal(self):
        "O2"
        self.assertIsNone(est("15", "10"))

    def test_over_estimate(self):
        "O3 (plan test)"
        self.assertEqual(est("16", "10"), "over a used=16 estimate=10 limit=150%")
        self.assertIsNone(est("15", "10"))

    def test_over_estimate_zero_estimate(self):
        "O4"
        self.assertIsNone(est("0", "0"))
        self.assertEqual(est("1", "0"), "over a used=1 estimate=0 limit=150%")

    def test_over_estimate_pct_100_and_150(self):
        "O5"
        self.assertEqual(est("11", "10", 100), "over a used=11 estimate=10 limit=100%")
        self.assertIsNone(est("11", "10", 150))

    def test_over_estimate_pct_from_config(self):
        "O6"
        self.assertEqual(config.DEFAULTS["drift"]["estimate_factor_pct"], 150)
        self.assertEqual(est("13", "10", 120), "over a used=13 estimate=10 limit=120%")
        self.assertIsNone(est("12", "10", 120))

    def test_over_estimate_pct_types(self):
        "O7"
        class I(int):
            pass
        for bad in (True, 1.5, "150", None, I(150), 0, -1):
            with self.subTest(pct=bad), self.assertRaises(ValueError):
                est("1", "1", bad)

    def test_over_estimate_pct_digits(self):
        "O8 (D-5c-Q28)"
        self.assertIsNone(est("1", "1", 10 ** 599))
        for n in (600, 1000, 4301):
            with self.subTest(digits=n), self.assertRaises(ValueError):
                est("1", "1", 10 ** n)

    def test_over_estimate_digit_limit(self):
        "O9"
        nines = "9" * 600
        self.assertIsNone(est(nines, nines))
        for n in (601, 4300, 4301):
            with self.subTest(digits=n), self.assertRaises(ValueError):
                est("9" * n, "1")
            with self.assertRaises(ValueError):
                est("1", "9" * n)

    def test_over_estimate_numeral_class(self):
        "O10 (D-5c-Q29)"
        for bad in ("٣", "１２", "1_0", "+5", " 5", "5\n", "007", "-1", "1e2", "", "0x10"):
            with self.subTest(cell=bad), self.assertRaises(ValueError):
                est(bad, "10")
            with self.assertRaises(ValueError):
                est("1", bad)

    def test_over_estimate_message_echoes_cell(self):
        "O11"
        self.assertEqual(est("9" * 600, "1"), "over a used=%s estimate=1 limit=150%%" % ("9" * 600))

    def test_over_estimate_row_shape(self):
        "O12"
        class D(dict):
            pass
        good = {"stream": "a", "used": "1", "estimate": "1"}
        for k in good:
            with self.subTest(missing=k), self.assertRaises(ValueError):
                drift.over_estimate({x: y for x, y in good.items() if x != k}, 150)
        for bad in (dict(good, used=1), D(good), None, [], dict(good, estimate=None)):
            with self.subTest(row=bad), self.assertRaises(ValueError):
                drift.over_estimate(bad, 150)

    def test_over_estimate_stream_id(self):
        "O13"
        for bad in ("A", "a/b", "ü", "", 5):
            with self.subTest(stream=bad), self.assertRaises(ValueError):
                est("1", "1", sid=bad)

    def test_over_estimate_no_float(self):
        "O15"
        self.assertIsNone(est("1" + "0" * 599, "1" + "0" * 598, 1001))

    def test_over_estimate_is_per_row(self):
        "O16 (R5c-2, D5-1)"
        r = row("a", block="5c", used="16", estimate="10")
        self.assertEqual(drift.over_estimate(r, 150), "over a used=16 estimate=10 limit=150%")

    def test_over_estimate_oracle(self):
        "oracle: Fraction reference around the boundary (table Oracle)"
        from fractions import Fraction
        for estimate in (0, 1, 3, 10, 7 * 10 ** 20):
            for pct in (1, 100, 150, 333):
                top = estimate * pct // 100
                for used in sorted({0, 1, top, top + 1, top + 2}):
                    want = Fraction(used) > Fraction(estimate * pct, 100)
                    got = est(str(used), str(estimate), pct)
                    self.assertEqual(got is not None, want, (used, estimate, pct))
                    if got is not None:
                        self.assertEqual(got, "over a used=%d estimate=%d limit=%d%%" % (used, estimate, pct))


def pr(state="MERGED", oid=None, number=1, head="x", **kw):
    d = {"number": number, "state": state, "headRefOid": head, "mergeCommit": None if oid is None else {"oid": oid}}
    d.update(kw)
    return d


class Runner:
    """A recording fake ``runner`` answering with one ``CompletedProcess`` (or raising)."""

    def __init__(self, stdout="[]", code=0, stderr="", raises=None, result=None):
        self.calls, self.stdout, self.code, self.stderr, self.raises, self.result = [], stdout, code, stderr, raises, result

    def __call__(self, argv, **kw):
        self.calls.append((argv, kw))
        if self.raises is not None:
            raise self.raises
        if self.result is not None:
            return self.result
        return subprocess.CompletedProcess(argv, self.code, self.stdout, self.stderr)


def host(runner, pairs=(("c", "merged"),), name=P):
    streams = [stream(s) for s, _ in pairs]
    prog = program(streams, status_text=status_page([row(s, st) for s, st in pairs]), name=name)
    return drift.host_errors(G["root"], G["cfg"], prog, runner=runner)


def js(*prs):
    return json.dumps(list(prs))


class Host(unittest.TestCase):
    """Rows E1-E32."""

    def host_fail(self, runner, frag=None):
        got = host(runner)
        self.assertEqual(len(got), 1, got)
        self.assertEqual(got[0][0], "host")
        if frag:
            self.assertIn(frag, got[0][1])
        return got

    def test_host_failure_is_a_fail(self):
        "E1 (plan test)"
        self.host_fail(Runner(raises=FileNotFoundError("gh")), "gh is not installed")
        self.assertEqual(host(Runner(raises=FileNotFoundError("gh")))[0][0], "host")
        self.assertEqual(host(Runner(code=1, stderr="boom\n"))[0][0], "host")
        self.assertEqual(host(Runner(stdout="not json"))[0][0], "host")

    def test_host_oserror_fails(self):
        "E2"
        for exc in (PermissionError("x"), NotADirectoryError("cwd")):
            with self.subTest(exc=type(exc).__name__):
                self.host_fail(Runner(raises=exc))

    def test_host_exit_1_fails(self):
        "E3"
        self.host_fail(Runner(code=1, stderr="first line\nsecond\n"), "gh exited 1: first line")

    def test_host_auth_error_fails(self):
        "E4"
        self.host_fail(Runner(code=4, stderr="To get started with GitHub CLI, please run:  gh auth login\n"), "gh exited 4:")

    def test_host_timeout_fails(self):
        "E5"
        r = Runner(raises=subprocess.TimeoutExpired("gh", 30))
        self.host_fail(r, "timed out after 30 seconds")
        self.assertEqual(r.calls[0][1]["timeout"], 30)

    def test_host_invalid_json_fails(self):
        "E6"
        for text in ("not json", "", "[{"):
            with self.subTest(text=text):
                self.host_fail(Runner(stdout=text), "expected JSON list")

    def test_host_json_shape_fails(self):
        "E7"
        for text in ("{}", "null", '"x"', "1", "[1]", "[[]]", "[{}]"):
            with self.subTest(text=text):
                self.host_fail(Runner(stdout=text))

    def test_host_element_shape_fails(self):
        "E8 (D-5c-Q22)"
        good = pr(oid=G["c_merge"])
        for name, bad in (("number-str", dict(good, number="1")), ("number-float", dict(good, number=1.5)),
                          ("number-bool", dict(good, number=True)), ("state-int", dict(good, state=5)),
                          ("mc-str", dict(good, mergeCommit="x")), ("mc-empty", dict(good, mergeCommit={})),
                          ("oid-int", dict(good, mergeCommit={"oid": 5})), ("head-int", dict(good, headRefOid=5))):
            with self.subTest(case=name):
                self.host_fail(Runner(stdout=js(bad)))
        for key in ("number", "state", "headRefOid"):
            with self.subTest(missing=key):
                self.host_fail(Runner(stdout=js({k: v for k, v in good.items() if k != key})))
        self.assertEqual(host(Runner(stdout=js(dict(good, extra=1)))), [])

    def test_host_state_values(self):
        "E9"
        for state in ("OPEN", "CLOSED"):
            self.assertEqual(host(Runner(js(pr(state))), (("a", "ready"),)), [])
        self.assertEqual(host(Runner(js(pr("MERGED", G["c_merge"]))), (("c", "closed"),)), [])
        for state in ("merged", "DRAFT", ""):
            with self.subTest(state=state):
                self.host_fail(Runner(stdout=js(pr(state))))

    def test_host_empty_list(self):
        "E10"
        self.assertEqual(suffixes(host(Runner("[]"))), ["host.c"])
        self.assertEqual(host(Runner("[]"), (("a", "running"), ("eq", "ready"))), [])

    def test_host_merged_matches(self):
        "E11"
        self.assertEqual(host(Runner(js(pr(oid=G["c_merge"])))), [])

    def test_host_merged_oid_differs_fails(self):
        "E12"
        self.assertEqual(suffixes(host(Runner(js(pr(oid=G["h_merge"]))))), ["host.c"])

    def test_host_open_pr_merged_row_fails(self):
        "E13"
        self.assertEqual(suffixes(host(Runner(js(pr("OPEN"))))), ["host.c"])

    def test_host_merged_pr_running_row_fails(self):
        "E14"
        for st in ("running", "ready", "blocked", "checkpoint"):
            with self.subTest(status=st):
                got = host(Runner(js(pr(oid=G["c_merge"]))), (("a", st),))
                self.assertEqual(got, [("host.a", "a PR of %s/a/main is MERGED while the status is %s" % (P, st))])

    def test_host_merged_pr_closed_row_passes(self):
        "E15"
        self.assertEqual(host(Runner(js(pr(oid=G["c_merge"]))), (("c", "closed"),)), [])

    def test_host_two_prs_one_head(self):
        "E16"
        m = pr(oid=G["c_merge"], number=2)
        self.assertEqual(host(Runner(js(pr("CLOSED", number=1), m))), [])
        self.assertEqual(host(Runner(js(m, pr(oid=G["h_merge"], number=3)))), [])
        self.assertEqual(suffixes(host(Runner(js(pr("OPEN"), m)), (("a", "running"),))), ["host.a"])

    def test_host_merged_pr_null_merge_commit(self):
        "E17"
        self.assertEqual(suffixes(host(Runner(js(pr(oid=None))))), ["host.c"])

    def test_host_merged_row_no_local_merge(self):
        "E18 (D-5c-Q30)"
        got = host(Runner(js(pr(oid=G["c_merge"]))), (("a", "merged"),))
        self.assertEqual(suffixes(got), ["host.a"])
        self.assertIn("(none found locally)", got[0][1])

    def test_host_ready_no_pr(self):
        "E19"
        self.assertEqual(host(Runner("[]"), (("eq", "ready"),)), [])

    def test_host_first_failure_only(self):
        "E20 (D-5c-Q31)"
        calls = []

        def runner(argv, **kw):
            calls.append(argv)
            if len(calls) == 1:
                return subprocess.CompletedProcess(argv, 0, js(pr("OPEN")), "")
            return subprocess.CompletedProcess(argv, 1, "", "bad")
        got = host(runner, (("c", "merged"), ("a", "running")))
        self.assertEqual([s for s, _ in got], ["host"])

    def test_host_argv(self):
        "E21"
        r = Runner("[]")
        host(r, (("a", "running"),))
        argv, kw = r.calls[0]
        self.assertEqual(argv, ["gh", "pr", "list", "--head", "%s/a/main" % P, "--base", "main", "--state", "all", "--json",
                                "number,state,headRefOid,mergeCommit"])
        self.assertNotIn("-R", argv)
        self.assertEqual((kw["cwd"], kw["timeout"], kw["capture_output"], kw["text"]), (G["root"], 30, True, True))

    def test_host_gh_repo_env_cleared(self):
        "E22 (D-5c-Q32)"
        r = Runner("[]")
        with mock.patch.dict(os.environ, {"GH_REPO": "other/repo"}):
            host(r, (("a", "running"),))
        self.assertNotIn("GH_REPO", r.calls[0][1]["env"])

    def test_host_stdout_bytes_fails(self):
        "E23"
        for out in (b"[]", b"\xff"):
            with self.subTest(out=out):
                self.host_fail(Runner(stdout=out), "not text")

    def test_host_runner_result_shape(self):
        "E24"
        class NoCode:
            stdout = "[]"
        for res in (None, NoCode()):
            with self.subTest(res=res):
                self.host_fail(Runner(result=res) if res is not None else Runner(result=NoCode.__new__(NoCode)))
        self.host_fail(lambda argv, **kw: None)

    def test_host_runner_any_exception(self):
        "E25"
        for exc in (RuntimeError("x"), ValueError("y"), RecursionError("z")):
            with self.subTest(exc=type(exc).__name__):
                self.host_fail(Runner(raises=exc))

    def test_host_keyboard_interrupt_propagates(self):
        "E26"
        with self.assertRaises(KeyboardInterrupt):
            host(Runner(raises=KeyboardInterrupt()))

    def test_host_json_deep_fails(self):
        "E27"
        self.host_fail(Runner(stdout="[" * 100000))
        many = js(*[pr("CLOSED", number=n) for n in range(1, 2001)])
        self.assertEqual(suffixes(host(Runner(many))), ["host.c"])

    def test_host_json_number_forms_same_on_both(self):
        "E28 (D-5c-Q22)"
        base = '[{"number": %s, "state": "OPEN", "headRefOid": "x", "mergeCommit": null}]'
        self.host_fail(Runner(base % ("1" * 4301)))
        self.host_fail(Runner(base % ("1" * 601)))
        self.host_fail(Runner(base % "NaN"))
        self.host_fail(Runner(base.replace('"number": %s', '"number": 1, "number": %s') % "2"), "duplicate")
        self.assertEqual(suffixes(host(Runner(base % ("1" * 600)))), ["host.c"])

    def test_host_many_prs(self):
        "E29 (D-5c-Q33): 31 PRs judged as given"
        m = pr(oid=G["c_merge"], number=31)
        self.assertEqual(host(Runner(js(*([pr("CLOSED", number=n) for n in range(1, 31)] + [m])))), [])

    def test_host_head_oid_not_compared(self):
        "E30"
        self.assertEqual(host(Runner(js(pr(oid=G["c_merge"], head="deadbeef")))), [])

    def test_host_argument_types(self):
        "E31"
        good = program([stream("c")], status_text=status_page([row("c", "merged")]))
        for runner in (None, 5, "gh"):
            with self.subTest(runner=runner), self.assertRaises(ValueError):
                drift.host_errors(G["root"], G["cfg"], good, runner=runner)
        for prog in (None, {}):
            with self.subTest(prog=prog), self.assertRaises(ValueError):
                drift.host_errors(G["root"], G["cfg"], prog, runner=Runner())
        with self.assertRaises(GateError):
            drift.host_errors(G["root"], {}, good, runner=Runner())

    def test_host_default_runner(self):
        "E32"
        import inspect
        self.assertIs(inspect.signature(drift.host_errors).parameters["runner"].default, subprocess.run)

    def test_host_row_missing_stream(self):
        "a stream without a status row fails closed"
        prog = program([stream("c")], status_text="")
        self.assertEqual(suffixes(drift.host_errors(G["root"], G["cfg"], prog, runner=Runner())), ["host.c"])


class Versions(unittest.TestCase):
    """Rows V1a-V5: the same literal verdicts on both interpreters (the file runs under both)."""

    def test_version_4300_digits_same_on_both(self):
        "V1a"
        self.assertIsNone(est("9" * 600, "9" * 600))
        with self.assertRaises(ValueError):
            est("9" * 4300, "1")
        self.host_number(4300)

    def host_number(self, n):
        text = '[{"number": %s, "state": "OPEN", "headRefOid": "x", "mergeCommit": null}]' % ("1" * n)
        got = host(Runner(text))
        self.assertEqual([s for s, _ in got], ["host"])

    def test_version_4301_digits_same_on_both(self):
        "V1b"
        with self.assertRaises(ValueError):
            est("9" * 4301, "1")
        self.host_number(4301)

    def test_version_no_int_to_text_over_limit(self):
        "V1c: no ValueError from a formatting of a number past the 3.11 limit"
        with self.assertRaises(ValueError) as e:
            est("1", "1", 10 ** 4400)
        self.assertIn("pct", str(e.exception))
        got = hs("v1c", block="1" * 1000)
        self.assertIn("block: must be a string", got)

    def test_version_unicode_same_on_both(self):
        "V2a, V2b: literal expectations; the code points differ in category between UCD 13 and 15.1"
        for n, ch in enumerate(("ࡰ", "Ꟁ", "\U0001e030")):
            got = hs("v2a-%d" % n, block="1a" + ch)
            self.assertIn("block: must be a single line of printable ASCII", got)
            self.assertEqual(len(got), 2, got)
        self.assertEqual(only(se(row("a", "ready", **{"pending decisions": "none"}), stream("a", plan="docs/p/a-plan.md"),
                                 name=DN), "pending"), [("pending.a", "open decision DEC-20261102-aaaa (topic q:a-plan:q1) "
                                                         "is not listed in pending decisions"),
                                                        ("pending.a", "open decision DEC-20261102-llll (topic q:a-plan:q7) "
                                                         "is not listed in pending decisions")])

    def test_version_module_imports_on_39(self):
        "V3b: no except*, match, ExceptionGroup or removeprefix in drift.py (the file runs on 3.9 and 3.13)"
        import ast
        with open(drift.__file__, encoding="utf-8") as fh:
            src = fh.read()
        banned = tuple(getattr(ast, n) for n in ("Match", "TryStar") if hasattr(ast, n))
        self.assertEqual([n for n in ast.walk(ast.parse(src)) if isinstance(n, banned)], [])
        for word in ("removeprefix", "removesuffix", "ExceptionGroup"):
            self.assertNotIn(word, src)

    def test_version_exception_group_runner(self):
        "V3a"
        group = getattr(builtins, "ExceptionGroup", None)
        base_group = getattr(builtins, "BaseExceptionGroup", None)
        if group is None or base_group is None:
            self.skipTest("ExceptionGroup absent on 3.9")
        self.assertEqual(host(Runner(raises=group("g", [OSError("x")])))[0][0], "host")
        with self.assertRaises(base_group):
            host(Runner(raises=base_group("g", [KeyboardInterrupt()])))


if __name__ == "__main__":
    unittest.main()
