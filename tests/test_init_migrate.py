"""The migration classes (Mig and TestFix2b) of tests/test_init.py, moved whole and unchanged by the split of tests/test_init.py (source sha d7dc0a5; test runner limit).

Base classes and helpers are reached through ``ti`` so that no class is bound by name here and the loader
collects each test once."""
import builtins
import contextlib
import copy
import io
import json
import os
import shutil
import socket
import subprocess
import tempfile
from unittest import mock

from gates.lib import config, docmove, managed, plugin, templates
from gates.lib.result import GateError
from gates.tools import doctor, init
from tests import helpers, root_swap, test_init as ti
from tests.helpers import git

BODY = ti.BODY
CONTEXT_YML = ti.CONTEXT_YML
DOCTOR_FRESH = ti.DOCTOR_FRESH
DOC_MOVES = ti.DOC_MOVES
DOC_PLAN_DST = ti.DOC_PLAN_DST
DOC_SPEC_DST = ti.DOC_SPEC_DST
G_PATCH = ti.G_PATCH
G_PROT = ti.G_PROT
G_PUT = ti.G_PUT
G_REPO = ti.G_REPO
INSIDE = ti.INSIDE
MATRIX_CI = ti.MATRIX_CI
MATRIX_DEFAULT_CTX = ti.MATRIX_DEFAULT_CTX
MATRIX_DIRS = ti.MATRIX_DIRS
NOTE_WRITTEN = ti.NOTE_WRITTEN
PARENT = ti.PARENT
PLAN_NEW = ti.PLAN_NEW
PLAN_OLD = ti.PLAN_OLD
SAME = ti.SAME
SPEC_NEW = ti.SPEC_NEW
SPEC_OLD = ti.SPEC_OLD
STATE_KEYS = ti.STATE_KEYS
STATUS_FRESH = ti.STATUS_FRESH
answers = ti.answers
plan_moves_printed = ti.plan_moves_printed
plan_paths = ti.plan_paths
prot_json = ti.prot_json
repo_json = ti.repo_json
snapshot = ti.snapshot
unprot = ti.unprot


class Mig(ti.More):
    """Producer 8 (rows IN-*, AM-F8): ``init.main`` on ``make_repo``-style fixtures, with a fake ``gh`` and a tracing
    ``git`` that are the test's own scripts in its own temp directory, first on PATH."""

    def setUp(self):
        super().setUp()
        self.ghdir = None
        self.gitdir = None
        self.real_git = shutil.which("git")

    def prepend_path(self, d):
        patcher = mock.patch.dict(os.environ, {"PATH": d + os.pathsep + os.environ["PATH"]})
        patcher.start()
        self.addCleanup(patcher.stop)

    def gh(self, rules):
        """A ``gh`` that logs ``$*`` and, for a write call, whether config, the old and the new path exist (cwd = root)."""
        d = self.ghdir = os.path.join(self.tmp, "ghbin")
        os.makedirs(d, exist_ok=True)
        lines = ["#!/bin/sh", "D='%s'" % d, 'echo "$*" >> "$D/argv.log"', 'case "$1 $2" in "api -X")',
                 "  if [ -f .strict-delivery/config.yml ]; then c=1; else c=0; fi",
                 "  if [ -e %s ]; then s=1; else s=0; fi" % SPEC_OLD,
                 "  if [ -e %s ]; then t=1; else t=0; fi" % SPEC_NEW,
                 '  echo "cfg=$c src=$s dst=$t" >> "$D/state.log";; esac',
                 'case "$*" in "api -X PUT"*) /bin/cat > "$D/body.txt";; esac',
                 # FR-1 part B: a successful PUT protects the branch and a successful PATCH leaves merge commits only, as on
                 # GitHub, so the doctor lines that ``apply`` now ends with read the state the host calls made (a PUT or a
                 # PATCH that fails leaves the rule it was given)
                 'if [ -f "$D/put.done" ]; then case "$*" in "%s") /bin/cat "$D/prot.json"; exit 0;; esac; fi' % G_PROT,
                 'if [ -f "$D/patch.done" ]; then case "$*" in "%s") /bin/cat "$D/repo.json"; exit 0;; esac; fi' % G_REPO,
                 'case "$*" in']
        for name, text in (("prot.json", prot_json()), ("repo.json", repo_json())):
            with open(os.path.join(d, name), "w", encoding="utf-8") as fh:
                fh.write(text)
        for i, (key, (out, err, code)) in enumerate(rules.items()):
            for ext, data in (("out", out), ("err", err)):
                with open(os.path.join(d, "%s.%d" % (ext, i)), "w", encoding="utf-8") as fh:
                    fh.write(data)
            mark = 'touch "$D/put.done"; ' if key == G_PUT and code == 0 else 'touch "$D/patch.done"; ' \
                if key == G_PATCH and code == 0 else ""
            lines.append("'%s') /bin/cat \"$D/out.%d\"; /bin/cat \"$D/err.%d\" >&2; %sexit %d;;" % (key, i, i, mark, code))
        lines += ["esac", "echo unexpected >&2", "exit 99"]
        with open(os.path.join(d, "gh"), "w", encoding="utf-8") as fh:
            fh.write("\n".join(lines) + "\n")
        os.chmod(os.path.join(d, "gh"), 0o755)
        self.prepend_path(d)

    def ghlog(self, name="argv.log"):
        if self.ghdir is None:
            return []
        try:
            with open(os.path.join(self.ghdir, name), encoding="utf-8") as fh:
                return fh.read().splitlines()
        except FileNotFoundError:
            return []

    def no_gh(self):
        """PATH holds ``git`` and nothing else: no ``gh`` can be found."""
        d = os.path.join(self.tmp, "gitonly")
        os.makedirs(d, exist_ok=True)
        os.symlink(self.real_git, os.path.join(d, "git"))
        patcher = mock.patch.dict(os.environ, {"PATH": d})
        patcher.start()
        self.addCleanup(patcher.stop)

    def trace_git(self, fail_on=None):
        """A ``git`` that logs ``$*`` and runs the real one; ``fail_on`` is a ``case`` pattern of ``$*`` that exits 1."""
        d = self.gitdir = os.path.join(self.tmp, "gitbin")
        os.makedirs(d, exist_ok=True)
        lines = ["#!/bin/sh", 'echo "$*" >> \'%s/git.log\'' % d]
        if fail_on:
            lines += ['case "$*" in', "%s) echo boom >&2; exit 1;;" % fail_on, "esac"]
        lines.append("exec '%s' \"$@\"" % self.real_git)
        with open(os.path.join(d, "git"), "w", encoding="utf-8") as fh:
            fh.write("\n".join(lines) + "\n")
        os.chmod(os.path.join(d, "git"), 0o755)
        self.prepend_path(d)

    def gitlog(self):
        with open(os.path.join(self.gitdir, "git.log"), encoding="utf-8") as fh:
            return fh.read().splitlines()

    def docs(self, spec="spec a\n", plan="plan p\n", **more):
        self.write(SPEC_OLD, spec)
        self.write(PLAN_OLD, plan)
        for rel, text in more.items():
            self.write(rel.replace("__", "/"), text)
        git(self.root, "add", "-A")
        git(self.root, "commit", "-q", "-m", "docs")

    def remote(self, url, name="origin"):
        git(self.root, "remote", "add", name, url)

    def mc(self, sub, migrate=None, protect=False, js=False, root=None, **over):
        a = answers(protect_base=protect, **over)
        if migrate is not None:
            a["migrate"] = migrate
        self.put_answers(a)
        return self.run_init(sub, "--root", root or self.root, "--answers", self.ans, *(["--json"] if js else []))

    def questions_json(self):
        code, out, _ = self.run_init("questions", "--root", self.root, "--json")
        self.assertEqual(code, 0, out)
        return json.loads(out)

    def tree(self, root):
        """The work tree (never ``.git``) as ``{relative path: (mode, bytes)}``."""
        return {os.path.relpath(p, root): (m, d) for p, m, d in snapshot(root)
                if os.path.relpath(p, root).split(os.sep)[0] != ".git"}

    # --- questions (IN-Q*) ---------------------------------------------------------------------------------------
    def test_in_q1_questions_no_docs(self):  # IN-Q1; red on 9390daf (the control); kills fb-1
        self.gh({})
        before = snapshot(self.root)
        self.assertEqual(self.questions_json()["superpowers_docs"], [])
        self.assertEqual(self.ghlog(), [])
        self.assertEqual(snapshot(self.root), before)
        self.docs()  # control: the same call lists the moves once documents are tracked
        self.assertEqual(self.questions_json()["superpowers_docs"], [[PLAN_OLD, PLAN_NEW], [SPEC_OLD, SPEC_NEW]])

    def test_in_q2_questions_pairs_sorted(self):  # IN-Q2, Q15; kills b-1
        self.docs()
        self.assertEqual(self.questions_json()["superpowers_docs"], [[PLAN_OLD, PLAN_NEW], [SPEC_OLD, SPEC_NEW]])

    def test_in_q3_questions_cfg_source(self):  # IN-Q3; kills b-2
        self.docs()
        q = self.questions_json()
        self.assertEqual((q["initialised"], q["superpowers_docs"][1]), (False, [SPEC_OLD, SPEC_NEW]))
        self.init_config(paths={"specs": "docs/s2"})
        q = self.questions_json()
        self.assertEqual((q["initialised"], q["superpowers_docs"]), (True, [[PLAN_OLD, PLAN_NEW], [SPEC_OLD, "docs/s2/a.md"]]))

    def test_in_q4_untracked_only(self):  # IN-Q4; red on 9390daf (the control)
        self.write(SPEC_OLD, "new\n")
        self.assertEqual(self.questions_json()["superpowers_docs"], [])
        git(self.root, "add", SPEC_OLD)  # control: the same file, once tracked, is listed
        self.assertEqual(self.questions_json()["superpowers_docs"], [[SPEC_OLD, SPEC_NEW]])

    def test_in_q5_non_utf8_tracked_path(self):  # IN-Q5 (CD23), H6
        blob = git(self.root, "hash-object", "-w", "README.md")
        cacheinfo = b"100644," + blob.encode() + b",docs/superpowers/specs/\xff.md"
        subprocess.run([os.fsencode(a) for a in ("git", "-C", self.root, "update-index", "--add", "--cacheinfo")]
                       + [cacheinfo], check=True)
        before = snapshot(self.root)
        for sub in ("questions", "plan", "apply"):  # apply: nothing is written before the refusal (RB-9)
            argv = [sub, "--root", self.root] + (["--answers", self.put_answers(migrate=True)] if sub != "questions" else [])
            code, out, _ = self.run_init(*argv)
            self.assertEqual((code, out), (1, "FAIL init.input: git ls-files gave output that is not valid UTF-8\n"), sub)
        self.assertEqual(snapshot(self.root), before)

    def test_in_q6_conflicting_docs_listed(self):  # IN-Q6 (CD3)
        self.write(SPEC_NEW, "exists\n")
        self.docs()
        self.assertEqual(self.questions_json()["superpowers_docs"], [[PLAN_OLD, PLAN_NEW], [SPEC_OLD, SPEC_NEW]])

    # --- the migrate answer (IN-L*) ------------------------------------------------------------------------------
    def test_in_l1_migrate_with_docs(self):  # IN-L1; kills fb-3
        self.docs()
        for value in (True, False):
            self.assertEqual(self.mc("plan", migrate=value)[0], 0, value)

    def test_in_l2_migrate_required(self):  # IN-L2; kills b-3
        self.docs()
        code, out, _ = self.mc("plan")
        self.assertEqual((code, out.startswith("FAIL init.answers: migrate: ")), (1, True), out)

    def test_in_l3_migrate_refused_without_docs(self):  # IN-L3 (also untracked only); kills fb-2
        for untracked in (False, True):
            if untracked:
                self.write(SPEC_OLD, "x\n")
            for value in (True, False):
                self.assertEqual(self.mc("plan", migrate=value)[:2],
                                 (1, "FAIL init.answers: migrate: no superpowers documents are tracked\n"), (untracked, value))

    def test_in_l5_protect_base_required(self):  # IN-L5; kills fb-4 (the schema's required key)
        a = answers()
        del a["protect_base"]
        self.put_answers(a)
        code, out, _ = self.run_init("plan", "--root", self.root, "--answers", self.ans)
        self.assertEqual((code, out.startswith("FAIL init.answers: protect_base: ")), (1, True), out)
        self.assertEqual(out.count("\n"), 1, out)

    # --- plan output (IN-P*) -------------------------------------------------------------------------------------
    def test_in_p1_plan_prints_moves(self):  # IN-P1; kills b-4
        self.docs()
        before, index = snapshot(self.root), git(self.root, "ls-files", "-s")
        code, out, _ = self.mc("plan", migrate=True)
        self.assertEqual(code, 0, out)
        self.assertIn("move %s -> %s\nmove %s -> %s\n" % (PLAN_OLD, PLAN_NEW, SPEC_OLD, SPEC_NEW), out)
        self.assertEqual((snapshot(self.root), git(self.root, "ls-files", "-s")), (before, index))

    def test_in_p2_plan_diffs(self):  # IN-P2; kills b-5
        self.docs(spec="see docs/superpowers/specs/a.md here\n", **{"README.md": "ref docs/superpowers/specs/a.md\r\nl2\r\n"})
        out = self.mc("plan", migrate=True)[1]
        self.assertIn("--- a/%s\n+++ b/%s\n@@ -1 +1 @@\n-see docs/superpowers/specs/a.md here\n"
                      "+see docs/strict-delivery/specs/a.md here\n" % (SPEC_OLD, SPEC_NEW), out)
        self.assertIn("--- a/README.md\n+++ b/README.md\n", out)
        self.assertIn("-ref docs/superpowers/specs/a.md\\r\n+ref docs/strict-delivery/specs/a.md\\r\n", out)

    def test_in_p3_plan_notes(self):  # IN-P3; kills b-6
        self.docs(**{"README.md": "see [a](a.md)\n"})
        self.write("docs/superpowers/specs/new.md", "n\n")
        out = self.mc("plan", migrate=True)[1]
        notes = ["note: README.md:1: mentions a.md; not rewritten\n",
                 "note: docs/superpowers/specs/new.md: untracked; not moved\n"]
        for n in notes:
            self.assertEqual(out.count(n), 1, out)
            self.assertGreater(out.index(n), out.rindex("move "))

    def test_in_p4_plan_host_calls_verbatim(self):  # IN-P4; kills b-7
        self.docs()
        self.remote("https://github.com/o/n.git")
        self.gh(unprot(merge_only=False))
        out = self.mc("plan", migrate=False, protect=True)[1]
        self.assertIn("call: gh api -X PUT repos/o/n/branches/main/protection --input -\nbody: %s\n"
                      "call: gh api -X PATCH repos/o/n -F allow_merge_commit=true -F allow_squash_merge=false "
                      "-F allow_rebase_merge=false\n" % BODY, out)
        self.assertEqual(self.ghlog(), [G_REPO, G_PROT])  # reads only: nothing ran

    def test_in_p5_plan_migrate_false_silent(self):  # IN-P5, IN-M1; red on 9390daf (the exit code)
        self.docs(spec="see docs/superpowers/specs/a.md\n")
        code, out, err = self.mc("plan", migrate=False)
        self.assertEqual((code, err), (0, ""), out)
        for text in ("move ", "docs/superpowers", "mentions", "untracked"):
            self.assertNotIn(text, out)
        # the whole output, by hand: the new-file diffs of the init writes, the directories and the hooks (nothing of
        # the documents), 10 + 23 + 7 + 6 + 47 body lines under the five hunk headers
        head = [line for line in out.splitlines() if not line.startswith(("+", " ")) or line.startswith("+++")]
        hooks = os.path.join(self.root, ".git", "hooks")
        self.assertEqual(head, [
            "--- a/.strict-delivery/config.yml", "+++ b/.strict-delivery/config.yml", "@@ -0,0 +1,10 @@",
            "mkdir .strict-delivery/state/", "mkdir .strict-delivery/state/decisions/",
            "mkdir .strict-delivery/state/findings/", "mkdir .strict-delivery/state/claims/",
            "mkdir .strict-delivery/state/plans/", "mkdir .strict-delivery/state/programs/",
            "mkdir .strict-delivery/playbooks/",
            "--- a/CLAUDE.md", "+++ b/CLAUDE.md", "@@ -0,0 +1,23 @@",
            "--- a/.gitignore", "+++ b/.gitignore", "@@ -0,0 +1,7 @@",
            "--- a/.claude/settings.json", "+++ b/.claude/settings.json", "@@ -0,0 +1,6 @@",
            "--- a/.strict-delivery/context.yml", "+++ b/.strict-delivery/context.yml", "@@ -0,0 +1,47 @@",
            "hook " + os.path.join(hooks, "pre-commit"), "hook " + os.path.join(hooks, "pre-push")])
        self.assertEqual(len(out.splitlines()), len(head) + 10 + 23 + 7 + 6 + 47, out)

    def test_in_p6_plan_conflict_exit_1(self):  # IN-P6; kills b-8
        self.write(SPEC_NEW, "exists\n")
        self.docs()
        before = snapshot(self.root)
        self.assertEqual(self.mc("plan", migrate=True)[:2], (1, "FAIL init.conflict: %s: exists\n" % SPEC_NEW))
        self.assertEqual(snapshot(self.root), before)

    def test_in_p7_plan_reads_host(self):  # IN-P7 (Q12): a plan reads, never writes
        self.remote("https://github.com/o/n.git")
        self.gh(unprot())
        before = snapshot(self.root)
        self.assertEqual(self.mc("plan", protect=True)[0], 0)
        self.assertEqual((self.ghlog(), snapshot(self.root)), ([G_REPO, G_PROT], before))

    def test_in_h8_plan_host_error(self):  # IN-H8 (Q12): FAIL init.protection, exit 1, nothing written
        self.remote("https://github.com/o/n.git")
        self.no_gh()
        before = snapshot(self.root)
        self.assertEqual(self.mc("plan", protect=True)[:2], (1, "FAIL init.protection: gh api repos/o/n: gh not found on PATH\n"))
        self.assertEqual(snapshot(self.root), before)

    def test_in_p8_plan_json(self):  # IN-P8 (CD23); kills b-9
        self.docs(**{"README.md": "see docs/superpowers/specs/a.md\n"})
        self.write("docs/superpowers/specs/new.md", "n\n")
        self.remote("https://github.com/o/n.git")
        self.gh(unprot())
        code, out, _ = self.mc("plan", migrate=True, protect=True, js=True)
        self.assertEqual(code, 0, out)
        d = json.loads(out)
        self.assertEqual(d["moves"], [[PLAN_OLD, PLAN_NEW], [SPEC_OLD, SPEC_NEW]])
        self.assertEqual([r["path"] for r in d["rewrites"]], ["README.md"])
        self.assertTrue(d["rewrites"][0]["diff"].startswith("--- a/README.md\n+++ b/README.md\n"))
        self.assertEqual(d["notes"], ["docs/superpowers/specs/new.md: untracked; not moved"])
        self.assertEqual(d["host_calls"], [["gh", "api", "-X", "PUT", "repos/o/n/branches/main/protection", "--input", "-"]])
        text = self.mc("plan", migrate=True, protect=True)[1]  # the same facts in the text form
        self.assertIn("note: " + d["notes"][0], text)
        self.assertIn(d["rewrites"][0]["diff"], text)
        self.assertTrue(all("move %s -> %s\n" % tuple(m) in text for m in d["moves"]))

    def test_in_p9_plan_odd_names(self):  # IN-P9; PM-S18, Q1
        names = ["a b.md", "it's.md", 'q"x.md']
        self.docs(**{"docs__superpowers__specs__" + n: "t\n" for n in names})
        out = self.mc("plan", migrate=True)[1]
        for n in names:
            self.assertEqual(out.splitlines().count("move docs/superpowers/specs/%s -> docs/strict-delivery/specs/%s" % (n, n)), 1, n)

    def test_in_p9_odd_names_refused(self):  # IN-P9: a name that cannot be shown or checked is a conflict, never raw
        self.docs(**{"docs__superpowers__specs__x\ny.md": "t\n", "docs__superpowers__specs__é.md": "t\n"})
        code, out, _ = self.mc("plan", migrate=True)
        text = "path: must be a relative path inside the root"
        self.assertEqual((code, out), (1, "FAIL init.conflict: docs/strict-delivery/specs/x\\ny.md: %s\n"
                                           "FAIL init.conflict: docs/strict-delivery/specs/é.md: %s\n" % (text, text)))

    # --- apply (IN-A*, IN-M*) ------------------------------------------------------------------------------------
    def test_in_a2_migration_only_on_word(self):  # IN-A2, IN-M1, AM-I1 (the plan's name)
        self.docs(spec="see docs/superpowers/specs/a.md\n")
        self.trace_git()
        before = self.tree(self.root)
        code, out, _ = self.mc("apply", migrate=False)
        self.assertEqual(code, 0, out)
        self.assertFalse(any("mv" in line.split() for line in self.gitlog()))
        self.assertEqual(self.read(SPEC_OLD), "see docs/superpowers/specs/a.md\n")
        self.assertEqual(self.tree(self.root)[SPEC_OLD], before[SPEC_OLD])

    def test_migration_only_on_word(self):  # the plan's test name: answers migrate false leaves the file
        self.docs()
        self.assertEqual(self.mc("apply", migrate=False)[0], 0)
        self.assertTrue(os.path.exists(os.path.join(self.root, SPEC_OLD)))
        self.assertFalse(os.path.exists(os.path.join(self.root, SPEC_NEW)))

    def test_in_a3_moves_staged_edits_not(self):  # IN-A3, IN-M2, IN-M3; kills b-11, b-35
        self.docs(spec="see docs/superpowers/specs/a.md\n", **{"README.md": "see docs/superpowers/specs/a.md\n"})
        code, out, _ = self.mc("apply", migrate=True)
        self.assertEqual(code, 0, out)
        status = git(self.root, "status", "--porcelain", "--untracked-files=no").splitlines()
        self.assertIn("R  %s -> %s" % (PLAN_OLD, PLAN_NEW), status)
        self.assertIn("RM %s -> %s" % (SPEC_OLD, SPEC_NEW), status)
        self.assertEqual(git(self.root, "diff", "--name-only").splitlines(), ["README.md", SPEC_NEW])  # unstaged edits
        self.assertEqual(git(self.root, "diff", "--cached", "--name-only", "--no-renames").splitlines(),
                         [PLAN_NEW, SPEC_NEW, PLAN_OLD, SPEC_OLD])
        self.assertEqual(self.read(SPEC_NEW), "see docs/strict-delivery/specs/a.md\n")
        self.assertEqual(self.read("README.md"), "see docs/strict-delivery/specs/a.md\n")

    def test_in_a4_no_host_call_when_false(self):  # IN-A4; kills b-12
        self.remote("https://github.com/o/n.git")
        self.gh(unprot())
        other = os.path.join(self.tmp, "a4-other")
        shutil.copytree(self.root, other, symlinks=True)  # an unwritten copy, for the apply without gh
        code, out, _ = self.mc("apply", protect=False)
        self.assertEqual(code, 1, out)  # plan :4787: the branch is not protected (nothing was asked), so doctor.protection FAILs
        self.assertTrue(out.splitlines()[-1].startswith("FAIL doctor.protection: "), out)
        self.assertEqual(sorted(self.ghlog()), sorted([G_REPO, G_PROT]))  # init made no call; the two are doctor's reads
        self.no_gh()  # and a missing gh is no init error, on plan and on apply
        self.assertEqual(self.mc("plan", protect=False, root=other)[0], 0)
        code, out, _ = self.mc("apply", protect=False, root=other)
        self.assertNotIn("FAIL init.", out)
        fails = [l for l in out.splitlines() if l.startswith("FAIL ")]  # plan :4787: doctor cannot read the host, so exit 1
        self.assertEqual((code, len(fails), fails[0].startswith("FAIL doctor.protection: cannot read o/n: ")), (1, 1, True), out)
        self.assertTrue(os.path.isfile(os.path.join(other, ".strict-delivery/config.yml")))

    def test_in_a5_put_runs_with_body_on_stdin(self):  # IN-A5, IN-A1, IN-M3; kills b-13
        self.docs()
        self.remote("https://github.com/o/n.git")
        self.gh(unprot())
        code, out, _ = self.mc("apply", migrate=True, protect=True)
        self.assertEqual(code, 0, out)
        log = self.ghlog()  # init's three calls, then doctor's two reads (it ends the apply)
        self.assertEqual((log[:3], sorted(log[3:])), ([G_REPO, G_PROT, G_PUT], sorted([G_REPO, G_PROT])))
        self.assertEqual(self.ghlog("body.txt"), [BODY])
        self.assertEqual(self.ghlog("state.log"), ["cfg=1 src=0 dst=1"])  # the file writes and the moves came first

    def test_in_a6_patch_runs(self):  # IN-A6; kills b-13
        self.remote("https://github.com/o/n.git")
        self.gh(unprot(merge_only=False))
        self.assertEqual(self.mc("apply", protect=True)[0], 0)
        log = self.ghlog()
        self.assertEqual((log[:4], sorted(log[4:])), ([G_REPO, G_PROT, G_PUT, G_PATCH], sorted([G_REPO, G_PROT])))

    def test_in_a7_nothing_to_do(self):  # IN-A7: protected with everything, Q9 (no host call of any kind)
        self.remote("https://github.com/o/n.git")
        self.gh({G_REPO: (repo_json(), "", 0), G_PROT: (prot_json(), "", 0)})
        code, out, _ = self.mc("apply", protect=True)
        self.assertEqual((code, sorted(self.ghlog()), "protection of" in out),
                         (0, sorted([G_REPO, G_PROT, G_REPO, G_PROT]), False))  # init's two reads and doctor's two

    def test_in_a8_protected_missing_note(self):  # IN-A8, HC-C13 (Q9): a note each, no write
        self.remote("https://github.com/o/n.git")
        self.gh({G_REPO: (repo_json(True, True, False), "", 0), G_PROT: (prot_json(admins=False), "", 0)})
        code, out, _ = self.mc("apply", protect=True)
        # plan :4787: doctor FAILs the unenforced administrators, so exit 1; init's own result is the two notes
        self.assertEqual((code, sorted(self.ghlog())), (1, sorted([G_REPO, G_PROT, G_REPO, G_PROT])))
        self.assertEqual(out.splitlines()[-1], "FAIL doctor.protection: administrators not enforced; squash merge allowed")
        self.assertIn("note: protection of main on o/n: administrators not enforced\n"
                      "note: protection of main on o/n: squash merge allowed\n", out)

    def test_target_exists_conflict_and_nothing_moved(self):  # IN-A9 (the plan's name); kills b-8
        self.write(SPEC_NEW, "exists\n")
        self.docs()
        before = snapshot(self.root)
        self.assertEqual(self.mc("apply", migrate=True)[:2], (1, "FAIL init.conflict: %s: exists\n" % SPEC_NEW))
        self.assertEqual(snapshot(self.root), before)

    def test_in_a10_block_survives_rewrite(self):  # IN-A10 (Q16); kills b-35, b-11
        old = "x docs/superpowers/specs/a.md y\n"
        self.docs(**{"CLAUDE.md": old, ".gitignore": old})
        code, out, _ = self.mc("apply", migrate=True)
        self.assertEqual(code, 0, out)
        for path in ("CLAUDE.md", ".gitignore"):
            text = self.read(path)
            self.assertIn("x docs/strict-delivery/specs/a.md y\n", text, path)
        self.assertEqual(managed.find_block(self.read("CLAUDE.md"), managed._KIND_STYLE["claude-block"]).kind, "claude-block")
        self.assertEqual(managed.find_block(self.read(".gitignore"), managed._KIND_STYLE["gitignore-block"]).kind,
                         "gitignore-block")

    def test_in_a10_workflow_holding_a_reference(self):  # IN-A10 (RB-9); FR1-c 2a2-b: a generated workflow with another body is refused
        fw = self.make_fw("tagged", version="0.1.0")
        text = templates.ci_workflow(copy.deepcopy(config.DEFAULTS), "v0.1.0", plugin.repository_slug(fw)) \
            + "# " + SPEC_OLD + "\n"
        self.assertEqual(text.count(SPEC_OLD), 1)
        self.docs(**{".github__workflows__strict-delivery.yml": text})
        before = snapshot(self.root)
        # the workflow is stale for doctor (doctor.ci: test_init_doctor_b R6), so plan and apply both refuse with the one line,
        # exit 1, and move and rewrite nothing: the rewrite of a generated workflow is no longer reached through init
        want = ("FAIL init.conflict: %s (CI workflow): stale; doctor refuses this repository state (doctor.ci)\n" % MATRIX_CI)
        for sub in ("plan", "apply"):
            with mock.patch.object(plugin, "framework_dir", return_value=fw), \
                    mock.patch.object(init.gitinfo, "head_sha", side_effect=init.GitNotFound("no git")):
                self.assertEqual(self.mc(sub, migrate=True, ci=True)[:2], (1, want), sub)
            self.assertEqual(snapshot(self.root), before, sub)
        self.assertEqual(self.read(MATRIX_CI), text)

    def test_in_a11_second_run_noop(self):  # IN-A11, IN-A14, IN-R2 (Q13); kills b-17
        self.docs()
        self.remote("https://github.com/o/n.git")
        self.gh(unprot())
        self.assertEqual(self.mc("apply", migrate=True, protect=True)[0], 0)
        git(self.root, "add", "-A")
        git(self.root, "commit", "-q", "-m", "init")
        calls = self.ghlog()
        self.assertEqual(self.mc("plan", migrate=True)[:2],
                         (1, "FAIL init.answers: migrate: no superpowers documents are tracked\n"))
        before = snapshot(self.root)
        note = "note: initialised repository: document migration and branch protection are not offered\n"
        self.assertEqual(self.mc("plan", protect=True)[:2], (0, "no changes\n" + note))
        code, out, _ = self.mc("apply", protect=True)
        self.assertEqual((code, out.startswith("no changes\n" + note)), (0, True), out)
        self.assertEqual(snapshot(self.root), before)  # nothing written
        self.assertEqual((self.ghlog()[:len(calls)], sorted(self.ghlog()[len(calls):])),
                         (calls, sorted([G_REPO, G_PROT])))  # init made no call; the two are doctor's reads
        self.assertEqual(self.mc("plan", protect=False)[:2], (0, "no changes\n"))  # no offer answered: no note

    def test_in_a12_migrate_failure_exit_1(self):  # IN-A12, AM-F8 (CD12, CD21); kills b-18
        self.docs()
        self.remote("https://github.com/o/n.git")
        self.gh(unprot())
        self.trace_git(fail_on='*" mv -- docs/superpowers/specs"*')
        code, out, _ = self.mc("apply", migrate=True, protect=True)
        self.assertEqual(code, 1, out)
        self.assertIn("FAIL init.migrate: git mv failed (exit 1): %s -> %s; moved before it: %s -> %s\n"
                      % (SPEC_OLD, SPEC_NEW, PLAN_OLD, PLAN_NEW), out)
        self.assertTrue(os.path.isfile(os.path.join(self.root, ".strict-delivery/config.yml")))  # the file writes stay
        log = self.ghlog()  # the host calls did not run after the failed migration; the last two are doctor's reads
        self.assertEqual((log[:2], sorted(log[2:])), ([G_REPO, G_PROT], sorted([G_REPO, G_PROT])))

    def test_never_commits(self):  # IN-A13 (the plan's name): no commit, no push
        self.docs()
        self.remote("https://github.com/o/n.git")
        self.gh(unprot())
        refs = lambda: (git(self.root, "rev-list", "--count", "HEAD"), git(self.root, "for-each-ref"))  # noqa: E731
        before = refs()
        self.assertEqual(self.mc("apply", migrate=True, protect=True)[0], 0)
        self.assertEqual(refs(), before)

    def test_in_r1_linked_worktree_moves(self):  # IN-R1 (F-B4p-13)
        self.docs()
        wt = os.path.join(self.tmp, "wt")
        git(self.root, "worktree", "add", "-q", "-b", "wtb", wt)
        code, out, _ = self.mc("apply", migrate=True, root=wt)
        self.assertEqual(code, 0, out)
        self.assertIn("note: hooks go to ", out)
        self.assertEqual(git(wt, "diff", "--cached", "--name-only", "--no-renames").splitlines(),
                         [PLAN_NEW, SPEC_NEW, PLAN_OLD, SPEC_OLD])
        self.assertTrue(os.path.isfile(os.path.join(wt, SPEC_NEW)))

    # --- the remote (IN-N*) --------------------------------------------------------------------------------------
    NO_REMOTE = "note: no GitHub remote recognised; branch protection is not offered\n"

    def no_remote(self, url=None, name="origin"):
        if url is not None:
            self.remote(url, name)
        self.no_gh()
        code, out, err = self.mc("apply", protect=True)
        self.assertEqual(code, 0, out)
        self.assertIn(self.NO_REMOTE, out)
        return out + err

    def test_in_n1_no_remote_note(self):  # IN-N1 (also with gh missing); kills b-14, fb-13
        self.no_remote()
        self.gh({})
        self.assertEqual(self.mc("plan", protect=True)[0], 0)
        self.assertEqual(self.ghlog(), [])

    def test_in_n2_https_origin(self):  # IN-N2
        self.remote("https://github.com/o/n.git")
        self.gh({G_REPO: (repo_json(), "", 0), G_PROT: (prot_json(), "", 0)})
        self.assertEqual(self.mc("plan", protect=True)[0], 0)
        self.assertEqual(self.ghlog(), [G_REPO, G_PROT])

    def test_in_n3_ssh_origin(self):  # IN-N3
        self.remote("git@github.com:o/n.git")
        self.gh({G_REPO: (repo_json(), "", 0), G_PROT: (prot_json(), "", 0)})
        self.assertEqual(self.mc("plan", protect=True)[0], 0)
        self.assertEqual(self.ghlog(), [G_REPO, G_PROT])

    def test_in_n4_other_host(self):  # IN-N4
        self.no_remote("https://gitlab.com/o/n")

    def test_in_n5_other_remote_name_only(self):  # IN-N5
        self.no_remote("https://github.com/o/n", name="upstream")

    def test_in_n6_token_not_printed(self):  # IN-N6
        text = self.no_remote("https://u:tok@github.com/o/n")
        self.assertNotIn("tok", text)
        self.assertNotIn("github.com", text)

    def test_in_n7_ssh_scheme_url(self):  # IN-N7 (CD16)
        text = self.no_remote("ssh://git@github.com/o/n.git")
        self.assertNotIn("not GitHub", text)

    # --- host failures (IN-H*) -----------------------------------------------------------------------------------
    def host_fail(self, rules=None, js=False, migrate=None):
        self.remote("https://github.com/o/n.git")
        if rules is None:
            self.no_gh()
        else:
            self.gh(rules)
        return self.mc("apply", migrate=migrate, protect=True, js=js)

    def test_gh_missing_fails_closed(self):  # IN-H1 (the plan's name); kills b-15, b-19, fb-18
        code, out, _ = self.host_fail()
        self.assertEqual(code, 1, out)
        self.assertIn("FAIL init.protection: gh api repos/o/n: gh not found on PATH\n", out)
        self.assertTrue(os.path.isfile(os.path.join(self.root, ".strict-delivery/config.yml")))

    def test_in_h2_gh_fails(self):  # IN-H2
        self.remote("https://github.com/o/n.git")
        for status in (1, 4):
            with self.subTest(status=status):
                root = os.path.join(self.tmp, "h2-%d" % status)
                shutil.copytree(self.root, root, symlinks=True)
                self.gh({G_REPO: ("", "gh: not logged in\n", status)})
                code, out, _ = self.mc("apply", protect=True, root=root)
                self.assertEqual(code, 1, out)
                self.assertIn("FAIL init.protection: gh api repos/o/n: gh: not logged in (exit %d)\n" % status, out)
                self.assertTrue(os.path.isfile(os.path.join(root, ".strict-delivery/config.yml")))

    def test_in_h3_put_fails(self):  # IN-H3
        rules = unprot()
        rules[G_PUT] = ("", "gh: Forbidden (HTTP 403)\n", 1)
        code, out, _ = self.host_fail(rules)
        self.assertEqual(code, 1, out)
        self.assertIn("FAIL init.protection: gh %s: gh: Forbidden (HTTP 403) (exit 1)\n" % G_PUT, out)
        log = self.ghlog()  # init's three calls (the PUT failed), then doctor's two reads
        self.assertEqual((log[:3], sorted(log[3:])), ([G_REPO, G_PROT, G_PUT], sorted([G_REPO, G_PROT])))
        self.assertTrue(os.path.isfile(os.path.join(self.root, "CLAUDE.md")))  # nothing is rolled back

    def test_in_h4_patch_fails_after_put(self):  # IN-H4 (Q9, Q13: the second run makes no call at all)
        rules = unprot(merge_only=False)
        rules[G_PATCH] = ("", "gh: Server Error (HTTP 500)\n", 1)
        code, out, _ = self.host_fail(rules)
        log = self.ghlog()  # init's four calls, then doctor's two reads
        self.assertEqual((code, log[:4], sorted(log[4:])), (1, [G_REPO, G_PROT, G_PUT, G_PATCH], sorted([G_REPO, G_PROT])))
        git(self.root, "add", "-A")
        git(self.root, "commit", "-q", "-m", "init")
        self.assertEqual(self.mc("apply", protect=True)[0], 1)  # plan :4787: doctor still FAILs the merge settings the PATCH left
        self.assertEqual(len(self.ghlog()), 8)  # the second apply makes no call of its own: only doctor's two reads

    def test_in_h5_files_stay(self):  # IN-H5: the tree after the FAIL equals the tree of the same apply without protection
        self.docs()
        self.remote("https://github.com/o/n.git")
        other = os.path.join(self.tmp, "other")
        shutil.copytree(self.root, other, symlinks=True)
        self.no_gh()
        self.assertEqual(self.mc("apply", migrate=True, protect=True)[0], 1)
        self.assertEqual(self.mc("apply", migrate=True, protect=False, root=other)[0], 1)  # plan :4787: doctor cannot read the host
        self.assertEqual(self.tree(self.root), self.tree(other))
        for name in ("pre-commit", "pre-push"):  # the hooks stay too (RB-9): the files and their modes are the same
            mine, theirs = (os.path.join(r, ".git", "hooks", name) for r in (self.root, other))
            with open(mine, "rb") as a, open(theirs, "rb") as b:
                self.assertEqual((a.read(), os.stat(mine).st_mode), (b.read(), os.stat(theirs).st_mode), name)

    def test_in_h6_output_order(self):  # IN-H6 (CD22): FAIL line, then the status listing
        code, out, _ = self.host_fail()
        self.assertEqual(code, 1)
        self.assertLess(out.index("FAIL init.protection"), out.index("?? .strict-delivery/"))

    def test_in_h7_json_form(self):  # IN-H7 (CD23)
        code, out, _ = self.host_fail(js=True)
        self.assertEqual(code, 1)
        self.assertIn({"id": "init.protection", "status": "FAIL", "reason": "gh api repos/o/n: gh not found on PATH"},
                      [json.loads(line) for line in out.splitlines() if line.startswith("{")])

    def test_in_q14_branch_refused_no_gh_call(self):  # Q14: a branch gh could misread is refused before any call; kills fb-5
        self.remote("https://github.com/o/n.git")
        self.gh(unprot())
        want = "FAIL init.answers: base_branch: must be a branch name of letters, digits, '.', '_', '-' and '/'\n"
        for branch in ("a?b", "a#b"):
            for sub in ("plan", "apply"):
                self.assertEqual(self.mc(sub, protect=True, base_branch=branch)[:2], (1, want), (branch, sub))
                self.assertEqual(self.ghlog(), [], (branch, sub))

    # --- the --json failure shapes (RB-8, D1): one object ``{"id", "status", "reason"}`` per FAIL line --------------------
    def non_utf8_path(self, root):
        blob = git(root, "hash-object", "-w", "README.md")
        cacheinfo = b"100644," + blob.encode() + b",docs/superpowers/specs/\xff.md"
        subprocess.run([os.fsencode(a) for a in ("git", "-C", root, "update-index", "--add", "--cacheinfo")] + [cacheinfo],
                       check=True)

    def test_json_failure_input_questions_plan_apply(self):  # init.input in all three subcommands; kills fb-26, fb-27
        self.non_utf8_path(self.root)
        before = snapshot(self.root)
        want = '{"id": "init.input", "status": "FAIL", "reason": "git ls-files gave output that is not valid UTF-8"}\n'
        for sub in ("questions", "plan", "apply"):
            argv = [sub, "--root", self.root, "--json"] + (["--answers", self.put_answers(migrate=True)] if sub != "questions" else [])
            self.assertEqual(self.run_init(*argv), (1, want, ""), sub)
        self.assertEqual(snapshot(self.root), before)

    def test_json_failure_questions_is_json_not_text(self):  # D1: questions --json failed as text before; pin both forms
        root = os.path.join(self.tmp, "nonrepo")
        os.mkdir(root)
        reason = "%s: git rev-parse --show-toplevel failed (exit 128)" % root
        self.assertEqual(self.run_init("questions", "--root", root, "--json"),
                         (1, json.dumps({"id": "init.input", "status": "FAIL", "reason": reason}) + "\n", ""))
        self.assertEqual(self.run_init("questions", "--root", root), (1, "FAIL init.input: %s\n" % reason, ""))

    def test_json_failure_framework_error_is_input(self):  # a GateError outside the build: init.input; kills fb-28
        for sub in ("questions", "plan"):
            argv = [sub, "--root", self.root, "--json"] + (["--answers", self.put_answers()] if sub == "plan" else [])
            with mock.patch.object(plugin, "framework_dir", side_effect=GateError("no framework here")):
                self.assertEqual(self.run_init(*argv), (1, '{"id": "init.input", "status": "FAIL", "reason": '
                                                          '"no framework here"}\n', ""), sub)

    def test_json_failure_answers_plan_apply(self):  # init.answers; kills fb-27
        self.docs()
        want = ('{"id": "init.answers", "status": "FAIL", "reason": "migrate: required key is missing '
                '(superpowers documents are tracked)"}\n')
        for sub in ("plan", "apply"):
            self.assertEqual(self.mc(sub, js=True), (1, want, ""), sub)

    def test_json_failure_conflict_plan_apply(self):  # init.conflict; kills fb-29
        self.write(SPEC_NEW, "exists\n")
        self.docs()
        before = snapshot(self.root)
        want = '{"id": "init.conflict", "status": "FAIL", "reason": "docs/strict-delivery/specs/a.md: exists"}\n'
        for sub in ("plan", "apply"):
            self.assertEqual(self.mc(sub, migrate=True, js=True), (1, want, ""), sub)
        self.assertEqual(snapshot(self.root), before)

    def test_json_failure_write_apply(self):  # init.write (the ``written:`` line stays text); kills fb-31
        self.init_config()
        os.chmod(os.path.join(self.root, ".strict-delivery"), 0o555)
        self.addCleanup(os.chmod, os.path.join(self.root, ".strict-delivery"), 0o755)
        self.assertEqual(self.mc("apply", js=True),
                         (1, '{"id": "init.write", "status": "FAIL", "reason": ".strict-delivery/state: cannot create '
                             '(Permission denied)"}\nwritten: \n', ""))

    def test_json_failure_migrate_apply(self):  # init.migrate (the status listing stays text); kills fb-32
        self.docs()
        self.trace_git(fail_on='*" mv -- docs/superpowers/specs"*')
        code, out, _ = self.mc("apply", migrate=True, js=True)
        want = ('{"id": "init.migrate", "status": "FAIL", "reason": "git mv failed (exit 1): docs/superpowers/specs/a.md '
                '-> docs/strict-delivery/specs/a.md; moved before it: docs/superpowers/plans/x/p.md -> '
                'docs/strict-delivery/plans/x/p.md"}\n')
        self.assertEqual((code, out), (1, want + "A  docs/strict-delivery/plans/x/p.md\nD  docs/superpowers/plans/x/p.md\n"
                                             "?? .claude/settings.json\n?? .gitignore\n?? .strict-delivery/config.yml\n"
                                             "?? .strict-delivery/context.yml\n?? CLAUDE.md\n"
                                             + "".join(json.dumps(o) + "\n" for o in self.doctor_objects(DOCTOR_FRESH))))

    def test_json_failure_status_apply(self):  # init.status after the writes (CD22); kills fb-40
        self.trace_git(fail_on='*"status --porcelain=v1 --untracked-files=all"*')
        self.assertEqual(self.mc("apply", js=True),
                         (1, '{"id": "init.status", "status": "FAIL", "reason": "git status --porcelain failed (exit 1)"}\n', ""))
        self.assertTrue(os.path.isfile(os.path.join(self.root, ".strict-delivery/config.yml")))  # the writes stay

    def test_json_failure_protection_plan(self):  # init.protection in plan --json (Q12, D2); kills fb-30
        self.remote("https://github.com/o/n.git")
        self.no_gh()
        self.assertEqual(self.mc("plan", protect=True, js=True),
                         (1, '{"id": "init.protection", "status": "FAIL", "reason": "gh api repos/o/n: gh not found on '
                             'PATH"}\n', ""))

    def test_plan_init_refuses_with_input_error_for_a_reader_failure(self):  # IN-Q5 at the API: InitError init.input; kills fb-39
        self.non_utf8_path(self.root)
        with self.assertRaises(init.InitError) as cm:
            init.plan_init(self.root, dict(answers(), migrate=True))
        self.assertEqual((cm.exception.ident, cm.exception.reason), ("init.input", "git ls-files gave output that is not valid UTF-8"))

    def test_no_host_read_while_the_plan_is_in_conflict(self):  # IN-P7 with IN-P6: ``and not conflicts``; kills fb-19
        self.write(SPEC_NEW, "exists\n")
        self.docs()
        self.remote("https://github.com/o/n.git")
        self.gh(unprot())
        before = snapshot(self.root)
        for sub in ("plan", "apply"):
            self.assertEqual(self.mc(sub, migrate=True, protect=True)[:2], (1, "FAIL init.conflict: %s: exists\n" % SPEC_NEW), sub)
        self.assertEqual((self.ghlog(), snapshot(self.root)), ([], before))

    # --- Q16: apply recomputes the moves after its writes; a change between the plan and the recompute is FAIL init.migrate
    def race_git(self, trigger, actions):
        """A ``git`` that, on its first call once ``trigger`` (a shell test) holds, runs ``actions`` and then the real git."""
        d = os.path.join(self.tmp, "racebin")
        os.makedirs(d, exist_ok=True)
        lines = ["#!/bin/sh", 'if %s && [ ! -f "%s/done" ]; then' % (trigger, d), "  : > '%s/done'" % d]
        lines += ["  " + a for a in actions] + ["fi", "exec '%s' \"$@\"" % self.real_git]
        with open(os.path.join(d, "git"), "w", encoding="utf-8") as fh:
            fh.write("\n".join(lines) + "\n")
        os.chmod(os.path.join(d, "git"), 0o755)
        self.prepend_path(d)

    def race_target(self):
        r = self.root
        return ['[ -f "%s/.strict-delivery/config.yml" ]' % r,
                ["mkdir -p '%s/docs/strict-delivery/specs'" % r, "echo x > '%s/docs/strict-delivery/specs/a.md'" % r]]

    def race_record(self):
        r, rec = self.root, ".strict-delivery/state/decisions/D-1.yml"
        return ['[ -d "%s/.strict-delivery/state/decisions" ]' % r,
                ["echo 'ref: docs/superpowers/specs/a.md' > '%s/%s'" % (r, rec), "'%s' -C '%s' add %s" % (self.real_git, r, rec)]]

    LISTING = ("?? .claude/settings.json\n?? .gitignore\n?? .strict-delivery/config.yml\n?? .strict-delivery/context.yml\n"
               "?? CLAUDE.md\n")

    def test_apply_recomputes_moves_after_writes_target(self):  # Q16: a target made after the plan; kills fb-37
        self.docs()
        self.race_git(*self.race_target())
        code, out, _ = self.mc("apply", migrate=True)
        before, tail = self.doc_split(out)  # plan :4787: doctor's lines follow the status listing; the tree is clean for doctor
        self.assertEqual((code, "".join(l + "\n" for l in before)),
                         (1, "FAIL init.migrate: %s: exists\n" % SPEC_NEW + self.LISTING + "?? docs/strict-delivery/specs/a.md\n"))
        self.assertEqual(tail, DOCTOR_FRESH)
        self.assertTrue(os.path.isfile(os.path.join(self.root, SPEC_OLD)) and os.path.isfile(os.path.join(self.root, PLAN_OLD)))
        self.assertTrue(os.path.isfile(os.path.join(self.root, ".strict-delivery/config.yml")))  # the file writes stay

    def test_apply_recompute_state_record_conflict(self):  # a tracked state record made after the plan; kills fb-36
        self.docs()
        self.race_git(*self.race_record())
        code, out, _ = self.mc("apply", migrate=True)
        before, tail = self.doc_split(out)  # plan :4787: doctor's lines follow; the staged record is no valid decision record
        self.assertEqual((code, "".join(l + "\n" for l in before)),
                         (1, "FAIL init.migrate: .strict-delivery/state/decisions/D-1.yml: a state record names "
                             "a moved path (docs/superpowers/specs/a.md); resolve it by hand before the migration\n"
                             "A  .strict-delivery/state/decisions/D-1.yml\n" + self.LISTING + NOTE_WRITTEN + "\n"))
        self.assertEqual(tail, DOCTOR_FRESH[:9] + [
            "FAIL doctor.registers: schema.decision..strict-delivery/state/decisions/D-1.yml",
            "FAIL doctor.indexes: .strict-delivery/state/decisions/D-1.yml: schema: expected decision/2, got (missing)",
            "FAIL doctor.generated-tracked: not checked: doctor.indexes failed"] + DOCTOR_FRESH[12:])
        self.assertTrue(os.path.isfile(os.path.join(self.root, SPEC_OLD)))

    def test_apply_recompute_reports_the_move_conflict_alone(self):  # a target and a record: the target only; kills fb-35
        self.docs()
        t_trigger, t_actions = self.race_target()
        _r_trigger, r_actions = self.race_record()
        self.race_git(t_trigger, t_actions + ["mkdir -p '%s/.strict-delivery/state/decisions'" % self.root] + r_actions)
        code, out, _ = self.mc("apply", migrate=True)
        self.assertEqual(out.splitlines()[0], "FAIL init.migrate: %s: exists" % SPEC_NEW, out)
        self.assertEqual(code, 1)

    # --- Version rows (both interpreters through the runner), Amendment H --------------------------------------------
    def test_vr1_numeral_in_rewritten_text(self):  # VR1 (b), (d): no int() on file text; line numbers are small ints
        digits = "1" * 4301
        for limit in helpers.INT_LIMITS:
            with self.subTest(limit=limit), helpers.int_limit(limit):
                root = os.path.join(self.tmp, "vr1-%s" % limit)
                shutil.copytree(self.root, root, symlinks=True)
                for rel, text in ((SPEC_OLD, "docs/superpowers/specs/a.md:%s\n" % digits), ("README.md", digits + "\n")):
                    p = os.path.join(root, rel)
                    os.makedirs(os.path.dirname(p), exist_ok=True)
                    with open(p, "w", encoding="utf-8") as fh:
                        fh.write(text)
                git(root, "add", "-A")
                git(root, "commit", "-q", "-m", "n%s" % limit)
                code, out, _ = self.mc("apply", migrate=True, root=root)
                self.assertEqual(code, 0, out[:200])
                with open(os.path.join(root, SPEC_NEW), encoding="utf-8") as fh:
                    self.assertEqual(fh.read(), "docs/strict-delivery/specs/a.md:%s\n" % digits)

    def test_vr1_numeral_gh_json_through_init(self):  # VR1 (a): 601 digits refused with HostError on both interpreters
        self.remote("https://github.com/o/n.git")
        for limit in helpers.INT_LIMITS:
            with self.subTest(limit=limit), helpers.int_limit(limit):
                big = '{"id": %s, "allow_merge_commit": true, "allow_squash_merge": false, "allow_rebase_merge": false}' % ("9" * 601)
                self.gh({G_REPO: (big, "", 0)})
                code, out, _ = self.mc("plan", protect=True)
                self.assertEqual(code, 1)
                self.assertIn("FAIL init.protection: gh api repos/o/n: invalid JSON (an integer of more than 600 digits is not allowed)",
                              out)

    def test_vr2_u2c2f_in_paths_refused(self):  # VR2 (4): print_table's pinned tables decide, on both interpreters; kills fb-6 (3.13)
        self.init_config(paths={"specs": "docs/Ⱟ"})
        before = snapshot(self.root)
        for sub in ("plan", "apply"):
            self.assertEqual(self.mc(sub)[:2], (1, "FAIL init.config: .strict-delivery/config.yml: paths.specs: must be a "
                                                   "non-empty normalised repo-relative path of printable characters; "
                                                   "run /strict-delivery:doctor and /strict-delivery:upgrade\n"), sub)
        self.assertEqual(snapshot(self.root), before)

    def test_matrix_migration_targets_are_planned_paths(self):  # Part B pair matrix, Q-RC14-1 (a): the migration targets
        self.docs()  # an uninitialised repository: ``cfg`` is the defaults, the one configuration the targets have
        code, out, _ = self.mc("plan", migrate=True)
        files, dirs = plan_paths(out, self.root)
        self.assertEqual((code, sorted(files), dirs, plan_moves_printed(out)), (0, sorted([
            ".strict-delivery/config.yml", "CLAUDE.md", ".gitignore", ".claude/settings.json", MATRIX_DEFAULT_CTX,
            ".git/hooks/pre-commit", ".git/hooks/pre-push"]), MATRIX_DIRS, DOC_MOVES), out)
        # the cross product, by hand: the 14 default keys against each target and its ancestors; the only relations are
        # that paths.specs and paths.plans lie above their own targets
        defaults = {"state": ".strict-delivery/state", "decisions": ".strict-delivery/state/decisions",
                    "findings": ".strict-delivery/state/findings", "claims": ".strict-delivery/state/claims",
                    "plan_state": ".strict-delivery/state/plans", "programs": ".strict-delivery/state/programs",
                    "playbooks": ".strict-delivery/playbooks", "receipts": ".strict-delivery/receipts",
                    "context": MATRIX_DEFAULT_CTX, "architecture": "docs/strict-delivery/architecture.md",
                    "index": "docs/strict-delivery/INDEX.md", "specs": "docs/strict-delivery/specs",
                    "plans": "docs/strict-delivery/plans", "reviews": "docs/strict-delivery/reviews"}
        found = []
        for key, value in sorted(defaults.items()):
            for _src, dst in DOC_MOVES:
                if value == dst or value.startswith(dst + "/"):
                    found.append((key, "equal-or-below", dst))
                elif dst.startswith(value + "/"):
                    found.append((key, "above", dst))
        self.assertEqual(found, [("plans", "above", DOC_PLAN_DST), ("specs", "above", DOC_SPEC_DST)])
        code, out, _ = self.mc("apply", migrate=True)  # the cell holds: plan 0, apply 0, every move made
        self.assertEqual(code, 0, out)
        for src, dst in DOC_MOVES:
            self.assertTrue(os.path.isfile(os.path.join(self.root, dst)) and not os.path.lexists(os.path.join(self.root, src)))

    def test_in_r2_initialised_no_migration(self):  # IN-R2 (Q13): the config exists, so nothing moves; kills b-17
        self.docs()
        self.init_config()
        code, out, _ = self.mc("apply", migrate=True)
        self.assertEqual(code, 0, out)
        self.assertIn("note: initialised repository: document migration and branch protection are not offered\n", out)
        self.assertTrue(os.path.isfile(os.path.join(self.root, SPEC_OLD)))  # the source stays, the target is not made
        self.assertFalse(os.path.lexists(os.path.join(self.root, SPEC_NEW)))

    def test_state_record_conflict_through_init(self):  # Q-CH10-1 (b) at the init level (RW-X1a); kills b-33, b-36
        self.docs(**{".strict-delivery__state__decisions__D-1.yml": "ref: docs/superpowers/specs/a.md\n"})
        before = snapshot(self.root)
        want = ("FAIL init.conflict: .strict-delivery/state/decisions/D-1.yml: a state record names a moved path "
                "(docs/superpowers/specs/a.md); resolve it by hand before the migration\n")
        for sub in ("plan", "apply"):
            self.assertEqual(self.mc(sub, migrate=True)[:2], (1, want), sub)
        self.assertEqual(snapshot(self.root), before)

    def test_h_rows_through_init(self):  # Amendment H, H1 H3 H4 H5 H7 at the init level; the rest cite table rows (report)
        self.docs()
        fifo_root = os.path.join(self.tmp, "fifo")
        shutil.copytree(self.root, fifo_root, symlinks=True)
        link = os.path.join(self.tmp, "outside.md")
        with open(link, "w", encoding="utf-8") as fh:
            fh.write("o\n")
        os.symlink(link, os.path.join(self.root, "docs/superpowers/specs/ln.md"))  # H1: a tracked symlink source
        git(self.root, "add", "-A")
        git(self.root, "commit", "-q", "-m", "ln")
        before = snapshot(self.root)
        self.assertEqual(self.mc("plan", migrate=True)[:2],
                         (1, "FAIL init.conflict: docs/superpowers/specs/ln.md: tracked symlink; not moved\n"))
        self.assertEqual(snapshot(self.root), before)
        tmp_fifo = os.path.join(fifo_root, "swap")  # H3: a tracked holder that became a FIFO is skipped, never opened
        os.mkfifo(tmp_fifo)
        os.replace(tmp_fifo, os.path.join(fifo_root, "README.md"))
        code, out, _ = helpers.within(lambda: self.mc("plan", migrate=True, root=fifo_root))
        self.assertEqual(code, 0, out)
        self.assertIn("note: README.md: not a regular file; not read\n", out)
        for value in ("../out", "/abs", "a/../b"):  # H7: a configured path outside the root is refused by the config
            self.init_config(paths={"specs": value})
            self.assertEqual(self.mc("plan", migrate=True)[0], 1, value)

    # --- RB-1 HIGH, RB-2 MEDIUM, RB-3 MEDIUM (Amendment H4, H2, H3 for the tracked sources): the init-level cells of
    # docmove's fix (``_source_state``); the expected lines are the D-Q3 (A) texts, written by hand --------------------
    def symlinked_parent(self, parent):
        """RB-1: ``parent`` (a directory of the committed tree) moves outside the root, a symlink to it takes its place."""
        self.docs()
        out = os.path.join(self.tmp, "outside-" + parent.replace("/", "_"))
        os.rename(os.path.join(self.root, parent), out)
        os.symlink(out, os.path.join(self.root, parent))
        outside, before = snapshot(out), snapshot(self.root)
        sources = [s for s in (PLAN_OLD, SPEC_OLD) if s.startswith(parent + "/")]  # the plan line sorts first
        if parent == "docs":  # the targets lie below ``docs`` too: their parent is the same fault (D-Q3 (A)), lines sort first
            sources = [PLAN_NEW, SPEC_NEW] + sources
        want = "".join("FAIL init.conflict: %s: parent %s is not a directory\n" % (s, parent) for s in sources)
        for sub in ("plan", "apply"):
            self.assertEqual(self.mc(sub, migrate=True)[:2], (1, want), (parent, sub))
        self.assertEqual((snapshot(out), snapshot(self.root)), (outside, before))

    def test_rb1_docs_symlink_to_outside(self):  # RB-1 HIGH, H4; kills the ``_source_state`` parent test (Part A)
        self.symlinked_parent("docs")

    def test_rb1_superpowers_symlink_to_outside(self):  # RB-1 HIGH, H4
        self.symlinked_parent("docs/superpowers")

    def test_rb1_specs_symlink_to_outside(self):  # RB-1 HIGH, H4
        self.symlinked_parent("docs/superpowers/specs")

    def test_rb1_plans_symlink_to_outside(self):  # RB-1 HIGH, H4
        self.symlinked_parent("docs/superpowers/plans")

    def special_source(self, kind):
        """A tracked source (``SPEC_OLD``) replaced in the work tree by a ``kind``; the plan and the apply refuse it."""
        self.docs()
        path = os.path.join(self.root, SPEC_OLD)
        os.unlink(path)
        if kind == "directory":
            os.mkdir(path)
        elif kind == "fifo":
            os.mkfifo(path)
        else:  # a socket: the whole path is too long for bind(2), so bind by its base name inside its directory
            here = os.getcwd()
            os.chdir(os.path.dirname(path))
            try:
                sock = socket.socket(socket.AF_UNIX)
                self.addCleanup(sock.close)
                sock.bind(os.path.basename(path))
            finally:
                os.chdir(here)
        before = snapshot(self.root)
        want = "FAIL init.conflict: %s: not a regular file; not moved\n" % SPEC_OLD
        for sub in ("plan", "apply"):
            self.assertEqual(helpers.within(lambda: self.mc(sub, migrate=True))[:2], (1, want), (kind, sub))
        self.assertEqual(snapshot(self.root), before)

    def test_rb2_source_replaced_by_a_directory(self):  # RB-2 MEDIUM, H2
        self.special_source("directory")

    def test_rb3_source_replaced_by_a_fifo(self):  # RB-3 MEDIUM, H3: no read blocks (``within``)
        self.special_source("fifo")

    def test_rb3_source_replaced_by_a_socket(self):  # RB-3 MEDIUM, H3
        self.special_source("socket")

    # --- Producer 21 (final review FR-1, Task 4d.3 rows IA1-IA15, F-B4p-16): ``apply`` ends with doctor's lines -----------
    def doc_split(self, out):
        """``(lines before doctor's, doctor's lines)``: the doctor part starts at the first ``PASS|FAIL doctor.`` line."""
        lines = out.splitlines()
        at = next((n for n, line in enumerate(lines) if line.startswith(("PASS doctor.", "FAIL doctor."))), len(lines))
        return lines[:at], lines[at:]

    def doctor_main(self, root=None):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            code = doctor.main(["--root", root or self.root])
        return code, buf.getvalue()

    def github_unprotected(self):
        """A GitHub origin and a ``gh`` whose branch protection lacks the pull request rule (plan test :4810)."""
        self.remote("https://github.com/o/n.git")
        self.gh({G_REPO: (repo_json(), "", 0), G_PROT: (prot_json(pr=False), "", 0)})

    def test_fresh_init_doctor_green(self):  # IA1 (the plan's name)
        code, out, _ = self.mc("apply")
        self.assertEqual(code, 0, out)
        before, tail = self.doc_split(out)
        self.assertEqual(before[-1], "?? CLAUDE.md")
        self.assertEqual(tail, DOCTOR_FRESH)
        self.assertTrue(all(line.startswith("PASS doctor.") for line in tail))

    def test_init_apply_ends_with_doctor(self):  # IA2 (the plan's name)
        code, out, _ = self.mc("apply")
        self.assertTrue(out.rstrip().splitlines()[-1].startswith(("PASS doctor.", "FAIL doctor.")))
        before, tail = self.doc_split(out)
        self.assertEqual(before, STATUS_FRESH)  # the status listing comes first (P:4631)
        self.assertEqual(len(tail), 15)

    def test_init_apply_doctor_fail_exit_1_files_stay(self):  # IA3 (P:4785, CD23)
        self.github_unprotected()
        code, out, _ = self.mc("apply")
        before, tail = self.doc_split(out)
        self.assertEqual(code, 1, out)
        self.assertEqual(before, STATUS_FRESH + [NOTE_WRITTEN])  # the note is directly before doctor's lines
        self.assertEqual(tail, DOCTOR_FRESH[:-1] + ["FAIL doctor.protection: pull request not required"])
        for rel in (".strict-delivery/config.yml", "CLAUDE.md", ".gitignore", ".claude/settings.json",
                    ".git/hooks/pre-commit", ".git/hooks/pre-push"):
            self.assertTrue(os.path.isfile(os.path.join(self.root, rel)), rel)  # the written files stay

    def test_green_apply_prints_no_written_note(self):  # IA3 control: the note belongs to a failing doctor only
        code, out, _ = self.mc("apply")
        self.assertEqual(code, 0)
        self.assertNotIn("files were written", out)

    def test_init_apply_exit_follows_doctor(self):  # IA4 (P:4785): 0 only when every doctor line passes
        code, out, _ = self.mc("apply")
        self.assertEqual((code, any(line.startswith("FAIL doctor.") for line in out.splitlines())), (0, False))
        self.github_unprotected()  # the same, initialised tree: a second apply changes nothing and doctor FAILs now
        code, out, _ = self.mc("apply")
        before, tail = self.doc_split(out)
        self.assertEqual((code, before[0]), (1, "no changes"), out)
        # F-20261206-yjxq: this second apply wrote nothing, so no "files were written" note; doctor's lines are unchanged
        self.assertEqual(before, ["no changes"] + STATUS_FRESH)
        self.assertEqual(tail, DOCTOR_FRESH[:-1] + ["FAIL doctor.protection: pull request not required"])

    def test_init_apply_host_calls_only_member(self):  # F-20261206-yjxq: the member "an apply whose only actions are host calls"
        # Host calls are planned on an uninitialised repository only (Q13), and an uninitialised one always writes
        # config.yml, so no apply has host calls and no write. The nearest write-free shape: protect_base answered on an
        # initialised tree plans no call (a note), the unprotected base FAILs doctor, and no note says files were written.
        self.assertEqual(self.mc("apply")[0], 0)
        self.github_unprotected()
        code, out, _ = self.mc("apply", protect=True)
        before, tail = self.doc_split(out)
        self.assertEqual(code, 1, out)
        self.assertEqual(before, ["no changes", "note: initialised repository: document migration and branch protection "
                                  "are not offered"] + STATUS_FRESH)
        self.assertEqual(tail, DOCTOR_FRESH[:-1] + ["FAIL doctor.protection: pull request not required"])
        self.assertEqual(self.ghlog(), [G_REPO, G_PROT])  # doctor's two reads; no PUT, no PATCH

    def test_init_apply_exit_1_when_init_failed_and_doctor_passes(self):  # IA4: the exit is not doctor's alone
        self.docs()
        self.trace_git(fail_on='*" mv -- docs/superpowers/specs"*')
        code, out, _ = self.mc("apply", migrate=True)
        before, tail = self.doc_split(out)
        self.assertEqual(code, 1, out)
        self.assertTrue(any(line.startswith("FAIL init.migrate: git mv failed") for line in before), out)
        self.assertEqual([line for line in tail if line.startswith("FAIL")], [])
        self.assertEqual(len(tail), 15)
        self.assertNotIn("files were written", out)

    def test_init_apply_conflict_no_doctor(self):  # IA5 (P:4631 "writes nothing")
        self.write(".github/workflows/strict-delivery.yml", "name: mine\n")
        self.write(".git/hooks/pre-commit", "#!/bin/sh\necho mine\n")
        before = snapshot(self.root)
        code, out, _ = self.mc("apply", ci=True)
        self.assertEqual(code, 1)
        self.assertEqual(out, "FAIL init.conflict: .github/workflows/strict-delivery.yml: exists and is not "
                              "framework-managed\nFAIL init.conflict: githooks.pre-commit: foreign\n")
        self.assertEqual(snapshot(self.root), before)

    def test_init_plan_and_questions_no_doctor(self):  # IA6 (P:4630, :4601)
        self.put_answers()
        before = snapshot(self.root)
        for argv in (("plan", "--root", self.root, "--answers", self.ans), ("questions", "--root", self.root),
                     ("questions", "--root", self.root, "--json")):
            code, out, _ = self.run_init(*argv)
            self.assertEqual(code, 0, argv)
            self.assertNotIn("doctor.", out, argv)
        self.assertEqual(snapshot(self.root), before)

    def test_init_apply_protection_error_then_doctor(self):  # IA7
        self.remote("https://github.com/o/n.git")
        self.gh({G_REPO: ("", "gh: not logged in\n", 1)})
        code, out, _ = self.mc("apply", protect=True)
        before, tail = self.doc_split(out)
        self.assertEqual(code, 1, out)
        self.assertEqual(before, ["FAIL init.protection: gh api repos/o/n: gh: not logged in (exit 1)"] + STATUS_FRESH
                         + [NOTE_WRITTEN])  # CD22: the FAIL line, the status listing, then doctor's lines
        self.assertEqual(len(tail), 15)
        self.assertEqual(tail[-1], "FAIL doctor.protection: cannot read o/n: gh api repos/o/n: gh: not logged in (exit 1)")

    def test_init_apply_twice_doctor_green(self):  # IA8
        self.assertEqual(self.mc("apply")[0], 0)
        git(self.root, "add", "-A")
        git(self.root, "commit", "-q", "-m", "init")
        self.assertEqual(self.mc("plan")[:2], (0, "no changes\n"))  # P:4661-4662
        code, out, _ = self.mc("apply")
        self.assertEqual((code, out), (0, "no changes\n" + "".join(line + "\n" for line in DOCTOR_FRESH)))

    def test_init_apply_doctor_after_moves_and_host_calls(self):  # IA9 (P:4711 "Both run after the file writes")
        self.docs()
        self.remote("https://github.com/o/n.git")
        self.gh(unprot())
        code, out, _ = self.mc("apply", migrate=True, protect=True)
        before, tail = self.doc_split(out)
        self.assertEqual(code, 0, out)  # the fake gh answers "protected" once the PUT ran: only a doctor run after it can PASS
        self.assertIn("A  " + SPEC_NEW, before)
        self.assertIn("D  " + SPEC_OLD, before)
        self.assertNotIn(NOTE_WRITTEN, before)  # a green doctor: no note
        self.assertEqual(tail[-1], "PASS doctor.protection: o/n main is protected")
        self.assertEqual(len(tail), 15)
        self.assertEqual([line for line in tail if line.startswith("FAIL")], [])
        log = self.ghlog()
        self.assertEqual((log[:3], sorted(log[3:])), ([G_REPO, G_PROT, G_PUT], sorted([G_REPO, G_PROT])))
        self.assertEqual(self.ghlog("state.log"), ["cfg=1 src=0 dst=1"])  # at the PUT the moves were done

    def test_init_apply_doctor_raises(self):  # IA10 (E3), PC1-c
        for exc, want in ((GateError("boom"), "FAIL doctor.input: boom"),
                          (RuntimeError("boom"), "FAIL doctor.input: RuntimeError: boom")):
            with self.subTest(exc=type(exc).__name__):
                root = os.path.join(self.tmp, "r-" + type(exc).__name__)
                shutil.copytree(self.root, root, symlinks=True)
                with mock.patch.object(doctor, "check", side_effect=exc):
                    code, out, _ = self.mc("apply", root=root)
                before, tail = self.doc_split(out)
                self.assertEqual((code, tail, before[-1]), (1, [want], NOTE_WRITTEN), out)
                self.assertTrue(os.path.isfile(os.path.join(root, ".strict-delivery/config.yml")))
        group = getattr(builtins, "BaseExceptionGroup", None)
        if group is None:
            self.skipTest("BaseExceptionGroup is absent before 3.11")
        root = os.path.join(self.tmp, "r-group")
        shutil.copytree(self.root, root, symlinks=True)
        with mock.patch.object(doctor, "check", side_effect=group("g", [KeyboardInterrupt()])):
            with self.assertRaises(group):
                self.mc("apply", root=root)

    def test_init_apply_doctor_lines_equal_doctor_main(self):  # IA11, PC1-a, PC1-b (one printing function)
        code, out, _ = self.mc("apply")
        want_code, want = self.doctor_main()
        self.assertEqual((code, want_code), (0, 0))
        self.assertEqual("".join(line + "\n" for line in self.doc_split(out)[1]), want)
        self.assertTrue(out.endswith(want))
        self.github_unprotected()
        code, out, _ = self.mc("apply")
        want_code, want = self.doctor_main()
        self.assertEqual((code, want_code), (1, 1))
        self.assertTrue(out.endswith(want))
        self.assertEqual("".join(line + "\n" for line in self.doc_split(out)[1]), want)

    def test_init_apply_never_commits_with_doctor(self):  # IA13 (P:4631): doctor adds nothing to the index
        count = git(self.root, "rev-list", "--count", "HEAD")
        code, out, _ = self.mc("apply")
        self.assertEqual(self.doc_split(out)[1], DOCTOR_FRESH)
        self.assertEqual(git(self.root, "rev-list", "--count", "HEAD"), count)
        self.assertEqual(git(self.root, "diff", "--cached", "--name-only"), "")

    def test_init_apply_linked_worktree_doctor(self):  # IA14 (P:4600): the hooks note, then doctor's lines
        wt = os.path.join(self.tmp, "wt")
        git(self.root, "worktree", "add", "-q", wt, "-b", "other")
        code, out, _ = self.mc("apply", root=wt)
        before, tail = self.doc_split(out)
        self.assertEqual(code, 0, out)
        self.assertEqual(before[0], "note: hooks go to %s, shared by every worktree of this repository"
                         % os.path.join(self.root, ".git", "hooks"))
        self.assertEqual(tail, DOCTOR_FRESH)
        self.assertTrue(os.path.isfile(os.path.join(self.root, ".git", "hooks", "pre-commit")))

    def test_init_apply_symlink_root_doctor(self):  # RT9 with doctor: a root given as a link to the top level (the real path)
        link = os.path.join(self.tmp, "link")
        os.symlink(self.root, link)
        code, out, _ = self.mc("apply", root=link)
        self.assertEqual((code, self.doc_split(out)[1]), (0, DOCTOR_FRESH), out)

    def test_init_apply_framework_dir_no_doctor(self):  # IA15
        fw = plugin.framework_dir()
        before = snapshot(os.path.join(fw, "profiles"))
        code, out, _ = self.mc("apply", root=fw)
        self.assertEqual(code, 1)
        self.assertIn("is the framework's own directory; pass the target repository's top level", out)
        self.assertNotIn("doctor.", out)
        self.assertEqual(snapshot(os.path.join(fw, "profiles")), before)

    def doctor_objects(self, lines):
        """The doctor lines as the ``--json`` objects: ``PASS id[: reason]`` -> ``{"id", "status", "reason"}``."""
        out = []
        for line in lines:
            status, rest = line.split(" ", 1)
            ident, _sep, reason = rest.partition(": ")
            out.append({"id": ident, "status": status, "reason": reason})
        return out

    def test_init_apply_json_has_doctor(self):  # IA12 (A, owner delegation run 22): one JSON object per doctor line, no note
        code, out, _ = self.mc("apply", js=True)
        lines = out.splitlines()
        self.assertEqual(code, 0, out)
        self.assertEqual(lines[:len(STATUS_FRESH)], STATUS_FRESH)  # the status listing stays text, first (P:4631)
        self.assertEqual([json.loads(line) for line in lines[len(STATUS_FRESH):]], self.doctor_objects(DOCTOR_FRESH), out)
        self.assertEqual(len(lines), len(STATUS_FRESH) + 15)
        self.github_unprotected()  # the same, initialised tree: doctor FAILs now; the exit follows doctor (plan :4787)
        code, out, _ = self.mc("apply", js=True)
        objects = [json.loads(line) for line in out.splitlines() if line.startswith("{")]
        self.assertEqual(code, 1, out)
        self.assertEqual(objects, self.doctor_objects(DOCTOR_FRESH[:-1]
                                                      + ["FAIL doctor.protection: pull request not required"]), out)
        self.assertNotIn("files were written", out)  # no note line under --json
        self.assertTrue(out.endswith(json.dumps(objects[-1]) + "\n"))

    def test_init_apply_json_exit_follows_init_and_doctor(self):  # IA4 under --json: init's own FAIL keeps the exit 1
        self.docs()
        self.trace_git(fail_on='*" mv -- docs/superpowers/specs"*')
        code, out, _ = self.mc("apply", migrate=True, js=True)
        objects = [json.loads(line) for line in out.splitlines() if line.startswith("{")]
        self.assertEqual(code, 1, out)
        self.assertEqual(objects[0]["id"], "init.migrate")
        self.assertEqual(self.doctor_objects(DOCTOR_FRESH), objects[1:])

    def test_init_apply_write_failure_no_doctor(self):  # unlisted flow (a) (controller, run 22): a partial write is not "after the writes"
        self.init_config()
        os.chmod(os.path.join(self.root, ".strict-delivery"), 0o555)
        self.addCleanup(os.chmod, os.path.join(self.root, ".strict-delivery"), 0o755)
        with mock.patch.object(doctor, "check", side_effect=AssertionError("doctor must not run")):
            code, out, _ = self.mc("apply")
        self.assertEqual((code, out), (1, "FAIL init.write: .strict-delivery/state: cannot create (Permission denied)\n"
                                          "written: \n"))

    def test_init_apply_status_failure_no_doctor(self):  # unlisted flow (a): the status listing failed, no doctor after it
        self.trace_git(fail_on='*"status --porcelain=v1 --untracked-files=all"*')
        with mock.patch.object(doctor, "check", side_effect=AssertionError("doctor must not run")):
            code, out, _ = self.mc("apply")
        self.assertEqual((code, out), (1, "FAIL init.status: git status --porcelain failed (exit 1)\n"))
        self.assertTrue(os.path.isfile(os.path.join(self.root, ".strict-delivery/config.yml")))  # the writes stay


class MigrateRootRefusalTest(ti.More):
    """F-20261213-w6ci: the x1 migrate test (16 cells) and its fixture, moved out of ``Mig`` into a leaf class that no other
    class inherits, so the cells run once (``TestFix2b(Mig)`` inherited them and ran them twice). It needs only the
    ``More`` base: ``put_answers``, ``run_init``, ``write_in`` and the sandbox ``self.tmp``."""

    def migrate_repo(self, name):
        """A repository of its own below the sandbox: README.md, a spec and a plan that name the spec's path, tracked, so
        the migrate step moves the two documents and rewrites three files (README.md, the moved plan, the moved spec)."""
        root = os.path.join(self.tmp, name)
        os.mkdir(root)
        git(root, "init", "-q", "-b", "main")
        git(root, "config", "user.email", "f@example.invalid")
        git(root, "config", "user.name", "F")
        git(root, "config", "commit.gpgsign", "false")
        self.write_in(root, "README.md", "ref docs/superpowers/specs/a.md\n")
        self.write_in(root, SPEC_OLD, "see docs/superpowers/specs/a.md here\n")
        self.write_in(root, PLAN_OLD, "plan docs/superpowers/specs/a.md\n")
        git(root, "add", "-A")
        git(root, "commit", "-q", "-m", "docs")
        return root

    def test_x1_migrate_refuses_the_root_at_a_managed_write(self):  # F-20261213-x5xp (X1, X2): init.py:1045, both moments
        expected = {"present": root_swap.ROOT_MSG, "absent": root_swap.LACKS_MSG}  # by hand, from managed.py's two messages
        # the rewrites docmove writes, in order (a run at the head): README.md, then the moved plan, then the moved spec
        old = {"README.md": b"ref docs/superpowers/specs/a.md\n", PLAN_NEW: b"plan docs/superpowers/specs/a.md\n",
               SPEC_NEW: b"see docs/superpowers/specs/a.md here\n"}
        cells = root_swap.new_cells("migrate")
        self.assertEqual([(c[1], c[2], c[3]) for c in cells],
                         [(m, k, d) for m in ("first", "later") for k in root_swap.ROOT_KINDS for d in root_swap.DIR_FD])
        for caller, moment, kind, dir_fd, reason in cells:
            with self.subTest(caller=caller, moment=moment, root=kind, dir_fd=dir_fd):
                if reason:
                    self.skipTest(reason)
                root = self.migrate_repo("repo-%s-%s-%s" % (moment, kind, dir_fd))
                out = tempfile.mkdtemp(dir=self.tmp)
                with open(os.path.join(out, "keep.txt"), "w") as fh:
                    fh.write("OUTSIDE\n")
                self.put_answers(dict(answers(), migrate=True))  # the answers file exists before the listing is taken
                outside, repo, names = root_swap.tree(out), root_swap.tree(root), sorted(os.listdir(self.tmp))
                swap = root_swap.RootSwap(kind, self.tmp, out)
                seam = root_swap.WriteSeam(swap, managed._write, moment, dir_fd)
                try:  # the seam counts only the writes of the migrate step: init's own writes come first
                    with mock.patch.object(managed, "_write", seam), \
                            mock.patch.object(docmove, "apply_moves", seam.scope(docmove.apply_moves)):
                        code, text, err = self.run_init("apply", "--root", root, "--answers", self.ans)
                finally:
                    swap.release()  # a FIFO's writer thread is joined and its descriptor closed
                tail = {"first": "", "later": "; written before it: README.md"}[moment]  # docmove.py:455
                self.assertEqual((code, err), (1, ""))
                lines = text.splitlines()
                self.assertEqual([ln for ln in lines if ln.startswith("FAIL init.migrate")],
                                 ["FAIL init.migrate: " + expected[dir_fd] + tail])  # the whole line, once
                self.assertEqual((seam.fired, seam.calls),
                                 ({"first": 1, "later": 2}[moment], ["README.md", PLAN_NEW][:{"first": 1, "later": 2}[moment]]))
                self.assertEqual(swap.swapped, [root])  # once, on the root init passed
                after = root_swap.tree(swap.aside)  # git mv ran first; exactly the earlier rewrites are written
                want =dict(old, **({"README.md": b"ref docs/strict-delivery/specs/a.md\n"} if moment == "later" else {}))
                self.assertEqual({p: after[p][1] for p in old}, want)
                self.assertEqual(root_swap.tree(out), outside)  # nothing was written outside the repository
                self.assertEqual(root_swap.temp_leftovers(self.tmp), [])
                self.assertEqual(sorted(os.listdir(self.tmp)), sorted(names + [os.path.basename(os.path.dirname(swap.aside))]))


class TestFix2b(Mig):
    """4d.2 fix round 2, init side (review 2b): R2B-1 (the conditions of ``_is_reported`` and ``_reported_names``),
    R2B-2 (``--json`` of ``init.config``), and OQ-4 (a source or a parent swapped between init's file writes and the
    recomputed ``plan_moves``). Expected lines are written by hand; the init-level path cells are in
    tests/test_init_path_matrix.py. Mutant ids: ch/4d2-fix2b-operand-mutants-table.py."""

    def make_fw(self, name="fw", **kw):  # ``faults`` makes its fake framework per call: one per test is enough
        fws = self.__dict__.setdefault("fws", {})
        if name not in fws:
            fws[name] = ti.More.make_fw(self, name, **kw)
        return fws[name]

    def faults(self, expect, ci=False, **paths):
        """``plan`` and ``apply`` print exactly the lines ``expect`` (one ``FAIL init.conflict`` line each) and leave the
        tree as it was; ``paths`` are the configured ``paths`` of an initialised repository."""
        # the config is written at the fake plugin's version (0.1.0, below): otherwise init's plan adds the doctor.version
        # conflict (framework_version differs from the plugin), which tests/test_init.py test_ci_workflow_states pins once
        self.init_config(framework_version="0.1.0", paths=paths)
        before = snapshot(self.root)
        fw = self.make_fw("tagged", version="0.1.0")
        for sub in ("plan", "apply"):
            with mock.patch.object(plugin, "framework_dir", return_value=fw), \
                    mock.patch.object(init.gitinfo, "head_sha", side_effect=init.GitNotFound("no git")):
                code, out, _ = helpers.within(lambda: self.mc(sub, ci=ci))
            self.assertEqual((code, out), (1, "".join("FAIL init.conflict: %s\n" % e for e in expect)), (paths, sub))
            self.assertEqual(snapshot(self.root), before, (paths, sub))

    # --- R2B-1: the conditions of ``_is_reported`` and ``_reported_names`` (a conflict is reported once, whatever the
    # case of its spelling; a string prefix is not a path prefix). Each case is independent of the file system's case
    # rule: no path of it exists in the repository, or it exists in exactly the spelling it is configured in -----------
    def test_r2b1_is_reported_folds_the_path_equal(self):  # kills: _is_reported fold of ``path`` in ``==``
        self.faults([SAME % "CLAUDE.md"], context="CLAUDE.MD", decisions="CLAUDE.md")

    def test_r2b1_is_reported_folds_the_path_below(self):  # kills: _is_reported fold of ``path`` in ``startswith``
        self.faults([SAME % "CLAUDE.md"], context="CLAUDE.MD/x", decisions="CLAUDE.md")

    def test_r2b1_reported_names_are_folded_equal(self):  # kills: _reported_names fold
        self.faults([SAME % "CLAUDE.MD"], context="CLAUDE.md", decisions="CLAUDE.MD")

    def test_r2b1_reported_names_are_folded_below(self):  # kills: _reported_names fold
        self.faults([SAME % "CLAUDE.MD"], context="CLAUDE.md/x", decisions="CLAUDE.MD")

    def test_r2b1_string_prefix_is_not_a_reported_path_state_site(self):  # kills: ``n + "/"`` (the state-overlap call)
        self.write("CLAUDE.m", "mine\n")  # claims: CLAUDE.m is a fault of its own; decisions: CLAUDE.md is another
        self.faults(["CLAUDE.m: exists and is not a directory", SAME % "CLAUDE.md"], claims="CLAUDE.m", decisions="CLAUDE.md")

    def test_r2b1_string_prefix_is_not_a_reported_path_context_site(self):  # kills: ``n + "/"`` (the context call)
        self.write("CLAUDE.m", "mine\n")
        self.faults(["CLAUDE.m: exists and is not a directory", SAME % "CLAUDE.md"], claims="CLAUDE.m", context="CLAUDE.md")

    def test_r2b1_a_path_below_any_one_reported_name_is_reported(self):  # kills: ``any`` -> ``all`` in _is_reported
        self.write("CLAUDE.m", "mine\n")
        self.write(".gitignore", "x\n")  # two faults of _dir_plan; playbooks lies below the second only
        self.faults(["CLAUDE.m: exists and is not a directory", ".gitignore: exists and is not a directory"],
                    claims="CLAUDE.m/x", playbooks=".gitignore/y")

    def test_r2b1_upper_case_state_value_with_an_existing_context_file(self):  # the review's reproducer, every key
        self.write(MATRIX_DEFAULT_CTX, CONTEXT_YML)
        upper = MATRIX_DEFAULT_CTX.upper()
        insensitive = os.path.exists(os.path.join(self.root, upper))  # the file system's own rule decides the one line
        for key in STATE_KEYS:
            for value in (upper, upper + "/X"):
                with self.subTest(key=key, value=value):
                    if insensitive:  # the state directory is the existing file: _dir_plan's line, and nothing else
                        one = "%s: exists and is not a directory" % upper
                    elif value == upper:  # a new directory the context file equals under H-1's map: it lies inside it
                        one = INSIDE % (MATRIX_DEFAULT_CTX, value)
                    else:  # a new directory below the context file: the file is its ancestor (``test_state_dir_below_ctx``)
                        one = SAME % MATRIX_DEFAULT_CTX
                    self.faults([one], **{key: value})

    def test_r2b1_upper_case_hook_path_with_installed_hooks(self):  # an installed hook as a state value, upper case
        fw = self.make_fw("tagged", version="0.1.0")
        with mock.patch.object(plugin, "framework_dir", return_value=fw), \
                mock.patch.object(init.gitinfo, "head_sha", side_effect=init.GitNotFound("no git")):
            self.assertEqual(self.mc("apply")[0], 0)  # the hooks now exist
        for name in ("PRE-COMMIT", "PRE-PUSH"):  # H-1: equal or nested under the map is refused, installed or not
            upper = ".GIT/HOOKS/" + name
            insensitive = os.path.exists(os.path.join(self.root, upper))  # the file system's own rule decides the text
            for value in (upper, upper + "/X"):
                with self.subTest(value=value):
                    if insensitive:  # the state directory is the installed hook: _dir_plan's line, and nothing else
                        one = "%s: exists and is not a directory" % upper
                    elif value == upper:
                        one = SAME % value
                    else:  # a new directory below the hook file
                        one = PARENT % (value, ".git/hooks/" + name.lower())
                    self.faults([one], claims=value)

    # --- R2B-2: the ``--json`` shape of ``init.config`` (plan and apply reach it; ``questions`` does not) ---------------
    def test_json_failure_config_plan_apply(self):  # init.config; kills the ``ns.json`` argument of ``_fail`` for this id
        helpers.write_record(self.root, ".strict-delivery/config.yml", {
            "schema": "config/2", "profile": "standard", "commands": answers()["commands"]})  # no framework_version
        before = snapshot(self.root)
        want = ('{"id": "init.config", "status": "FAIL", "reason": ".strict-delivery/config.yml: framework_version: '
                'required key is missing; run /strict-delivery:doctor and /strict-delivery:upgrade"}\n')
        for sub in ("plan", "apply"):
            self.assertEqual(self.mc(sub, js=True), (1, want, ""), sub)
        self.assertEqual(snapshot(self.root), before)

    # --- OQ-4: a source or a parent swapped after init's file writes and before the recomputed ``plan_moves`` (Q16) ----
    def swapped_after_writes(self, swap):
        """``apply`` with ``swap()`` run before the second ``docmove.plan_moves`` call (the recompute after the writes)."""
        self.docs()
        real, calls = init.docmove.plan_moves, []

        def hooked(root, cfg):
            calls.append(1)
            if len(calls) == 2:
                swap()
            return real(root, cfg)
        with mock.patch.object(init.docmove, "plan_moves", hooked):
            code, out, _ = self.mc("apply", migrate=True)
        self.assertEqual(len(calls), 2)
        fails = [l for l in out.splitlines() if l.startswith("FAIL ") and not l.startswith("FAIL doctor.")]  # init's lines
        self.assertEqual([l.split(" ", 1)[1].split(":", 1)[0] for l in self.doc_split(out)[1]],  # plan :4787: doctor follows
                         [l.split(" ", 1)[1].split(":", 1)[0] for l in DOCTOR_FRESH], out)
        self.assertTrue(os.path.isfile(os.path.join(self.root, ".strict-delivery/config.yml")))  # CD12: the writes stay
        for dst in (PLAN_NEW, SPEC_NEW):
            self.assertFalse(os.path.lexists(os.path.join(self.root, dst)), dst)  # nothing moved
        return code, fails

    def test_oq4_source_swapped_after_the_writes(self):  # init.py:865-869: the one migrate line, exit 1
        def swap():
            path = os.path.join(self.root, SPEC_OLD)
            os.unlink(path)
            os.mkdir(path)
        self.assertEqual(self.swapped_after_writes(swap),
                         (1, ["FAIL init.migrate: docs/superpowers/specs/a.md: not a regular file; not moved"]))

    def test_oq4_source_parent_swapped_after_the_writes(self):
        def swap():
            outside = os.path.join(self.tmp, "outside")
            os.rename(os.path.join(self.root, "docs/superpowers/specs"), outside)
            os.symlink(outside, os.path.join(self.root, "docs/superpowers/specs"))
        self.assertEqual(self.swapped_after_writes(swap), (1, [
            "FAIL init.migrate: docs/superpowers/specs/a.md: parent docs/superpowers/specs is not a directory"]))
        self.assertEqual(sorted(os.listdir(os.path.join(self.tmp, "outside"))), ["a.md"])  # never moved from

    def test_oq4_conflicts_are_joined_by_semicolons(self):  # every conflict of the recompute on the one line
        def swap():
            outside = os.path.join(self.tmp, "outside")
            os.rename(os.path.join(self.root, "docs"), outside)
            os.symlink(outside, os.path.join(self.root, "docs"))
        want = "FAIL init.migrate: " + "; ".join(
            "%s: parent docs is not a directory" % p for p in (PLAN_NEW, SPEC_NEW, PLAN_OLD, SPEC_OLD))
        self.assertEqual(self.swapped_after_writes(swap), (1, [want]))
