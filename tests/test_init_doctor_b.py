"""Task 4d.4 part B, FR1-c child 2a1 (owner answers Q-CFG30-1 (b), Q-CFG33-1 (a), Q-CFG33-2 (i), 2026-12-13): ``init plan`` runs
``doctor.existing`` after every kept judge, so it refuses each repository state that apply's doctor would FAIL on (F-20261210-58db,
F-20261211-4a2u, F-20261213-bpqs). The class is generated, two products, each printed with its seed and count:

* G-B (``b_cells``): every class-B site of c33 item 1 x the states that produce it (rows R1-R11): the 15 register kinds (the
  produced kinds without the context and the overview, which the path-key judges own, and the handoff) x 6 states x initialised and
  uninitialised; the version; the two managed blocks x 3 states x 2; the two hooks x 3 states x git_hooks false and true;
  ``core.hooksPath``; the CI workflow with ci true; settings.json x 13 states x two subagents answers; the tracked generated files; the
  A controls; one line per object; migrate. The filter: mode 000 is not built when the euid is 0 (``LOCKED``, as test_init_existing_objects).
* G-F is tests/test_init_doctor_b_f.py (the same ``Product`` runner; the members of the class statements of F-20261210-58db and
  F-20261211-4a2u, selected from tests/test_init_existing_objects.py): split off so that a call stays under 20 minutes.

The oracle is written by hand from doctor's text (the object, the check ids and the exit of every cell; the reason literal of one cell
per site family, ``REASON``); for the other cells the reason must be non-empty and the line is the form ``obj (what): reason; doctor
refuses this repository state (checks)``. I1 ties the rest: plan 0 implies apply's doctor holds no FAIL; plan 1 prints the same lines at
apply and writes nothing (RO: the snapshot of every path under the root, ``.git`` included, with its mode, size, bytes or link target).
I2: with ``doctor.existing`` patched to ``[]`` the plan accepts a refused cell of G-B and apply's doctor FAILs each check id the plan line
names (a class-A state would not).
"""
import ast
import contextlib
import io
import os
import random
import re
import shutil
import tempfile
from unittest import mock

from gates.lib import config, dispatch, managed, plugin, templates, yamlsub
from gates.tools import githooks, index, init
from tests import helpers
from tests import test_init_existing_objects as old
from tests.helpers import git

SEED = 20261214
LOCKED = old.LOCKED
CI = old.CI
CONFIG = old.CONFIG
SET = ".claude/settings.json"
PREFIX = old.PREFIX
LINE = "%s (%s): %s; doctor refuses this repository state (%s)"
REG, REGIDX = ("doctor.registers",), ("doctor.registers", "doctor.indexes")
STATE = ".strict-delivery/state"
# R1: (kind, path, format, the checks that FAIL): by hand from doctor.registers (gate_schema, every produced kind), doctor.indexes
# (index._records of the decisions and findings; index._tree_handoffs of the plan folders)
REC_KINDS = (
    ("decision", STATE + "/decisions/X1.yml", "yaml", REGIDX), ("finding", STATE + "/findings/X1.yml", "yaml", REGIDX),
    ("claim", STATE + "/claims/X1.yml", "yaml", REG), ("request", STATE + "/programs/p1/requests/r1.yml", "yaml", REG),
    ("streams", STATE + "/programs/p1/streams.yml", "yaml", REG), ("status", STATE + "/programs/p1/status.md", "md", REG),
    ("sync-log", STATE + "/programs/p1/sync-log.md", "md", REG), ("merged-log", STATE + "/programs/p1/merged.md", "md", REG),
    ("breakdown", STATE + "/plans/p1/breakdown.yml", "yaml", REG),
    ("mutation-transcript", STATE + "/plans/p1/mutations/t.md", "md", REG),
    ("review-report", "docs/strict-delivery/reviews/r1/rep.md", "md", REG),
    ("decision-index", STATE + "/decisions/index.yml", "yaml", REG), ("finding-index", STATE + "/findings/index.yml", "yaml", REG),
    ("in-force", STATE + "/decisions/in-force.md", "md", REG), ("handoff", STATE + "/plans/p1/handoff.md", "md", ("doctor.indexes",)))
LIT = {("decision", "invalid"): "schema: expected decision/2, got (missing)",
       ("claim", "wrong-tag"): "schema: expected claim/1, got claim/99; run /strict-delivery:upgrade",
       ("claim", "nonutf8"): "not valid UTF-8",
       ("claim", "link-file-in"): "is not a regular file (a directory, symlink or other entry is never followed)",
       ("review-report", "invalid"): "first line: expected '<!-- schema: review-report/1 -->'",
       ("handoff", "invalid"): "front matter: first line must be '---'",
       ("handoff", "fifo"): "cannot be read as a UTF-8 regular file (not a regular file)"}
BLK_LIT = {"older": "version 0.0.9 differs from the plugin 0.1.0", "other-body": "stale; run /strict-delivery:upgrade",
           "invalid": "malformed: schema: expected claude-block/1, got claude-block/2; run /strict-delivery:upgrade; "
                      "schema: expected claude-block/1, got claude-block/2; run /strict-delivery:upgrade"}  # 2ibm: the schema line shows twice
REC_STATES = ("invalid", "wrong-tag", "link-file-in", "fifo", "dir", "nonutf8")
HOOK_STATES = ("missing", "stale-bytes", "stale-mode")
BLOCKS = (("CLAUDE.md", "claude-block"), (".gitignore", "gitignore-block"))
BLOCK_STATES = ("older", "other-body", "invalid")
BLOCK_FILE_STATES = ("link-file-in", "fifo", "dir", "nonutf8")  # H1-H3 on the file itself: managed's own line stands
SET_STATES = ("invalid-json", "bom", "dup-key", "nan", "list-top", "env-list", "depth-0", "depth-x", "link-file-in", "fifo", "dir",
              "nonutf8", "parent-link")
SET_TEXT = {"invalid-json": "{", "bom": "﻿{}", "dup-key": '{"env": {}, "env": {}}', "nan": '{"env": {"A": NaN}}',
            "list-top": "[]", "env-list": '{"env": []}', "depth-0": '{"env": {"%s": "0"}}' % dispatch.ENV_DEPTH,
            "depth-x": '{"env": {"%s": "x"}}' % dispatch.ENV_DEPTH}
GEN_FILES = ("docs/strict-delivery/INDEX.md", ".strict-delivery/state/decisions/index.yml",
             ".strict-delivery/state/findings/index.yml", ".strict-delivery/state/decisions/in-force.md")


def cell(family, name, build, answers, want, init_=True, migrate=False):
    """One cell: ``want`` is ``None`` (plan 0 and apply 0), ``(object, what, checks[, reason])`` (one line), or ``("lines", [text...])``,
    ``("head", prefix)`` (one line that starts with ``prefix``)."""
    return {"family": family, "name": name, "build": build, "answers": answers, "want": want, "init": init_, "migrate": migrate}


class Product(old.Cases):
    """The fixtures of ``old.Cases`` and one runner of a cell."""

    def setUp(self):
        super().setUp()
        self.ans = {"off": self.answers("off", False, False, True), "on": self.answers("on", True, False, True),
                    "ci": self.answers("ci", False, True, True), "off0": self.answers("off0", False, False, False),
                    "all": self.answers("all", True, True, True), "mig": self.ans_mig}
        self.blocks = None
        self.tracked_cache = {}

    def answers(self, name, hooks, ci, depth):
        path = os.path.join(self.tmp, "ans-%s.yml" % name)
        data = {"schema": "init-answers/1", "profile": "standard",
                "models": {"tiers": {"tier1": "haiku", "tier2": "sonnet", "tier3": "opus"}}, "commands": old.COMMANDS,
                "git_hooks": hooks, "ci": ci, "merge_mode": "host", "protect_base": False, "base_branch": "main"}
        if depth:
            data["subagents"] = {"depth": 5, "concurrent": 30}
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(yamlsub.emit(data) + ("" if depth else "subagents:\n"))  # an empty mapping reads as ``subagents:`` (D-Q1 (a))
        return path

    # -- the repository of a cell --------------------------------------------------------------------------------------------
    def uninit_template(self):
        if "uninit" not in self.tpl:
            t = os.path.join(self.tmp, "tpl-uninit")
            os.mkdir(t)
            helpers.make_repo(t, {"schema": "config/2", "framework_version": "0.1.0", "profile": "standard", "commands": old.COMMANDS})
            git(t, "rm", "-q", "-r", "--", ".strict-delivery")
            git(t, "commit", "-q", "-m", "uninitialised")
            self.tpl["uninit"] = t
        return self.tpl["uninit"]

    def repo(self, d, c):
        root = os.path.join(d, "r")
        src = self.migrate_template() if c["migrate"] else (self.template("default") if c["init"] else self.uninit_template())
        shutil.copytree(src, root, symlinks=True)
        return root

    def put(self, root, rel, text, mode=None):
        path = os.path.join(root, *rel.split("/"))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)
        if mode is not None:
            os.chmod(path, mode)
        return path

    def block_text(self, rel, kind, state):
        """A managed block of the three states R3 names (by hand: another version, another body, a schema tag the schema refuses)."""
        cfg = config.load(self.template("default"))
        body = {"claude-block": templates.claude_block_body, "gitignore-block": templates.gitignore_block_body}[kind](cfg)
        style = managed._KIND_STYLE[kind]
        text = managed.put_block(None, style, kind, "0.0.9" if state == "older" else "0.1.0",
                                 body + "extra line\n" if state == "other-body" else body)
        return text.replace(kind + "/1", kind + "/2") if state == "invalid" else text

    def hook(self, root, name, state):
        """The hook ``name`` in ``state`` (``missing``: no file; ``stale-bytes``: the shim with a line more; ``stale-mode``: mode 0644)."""
        path = os.path.join(root, ".git", "hooks", name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        if state == "missing":
            return
        with mock.patch.object(plugin, "framework_dir", return_value=self.fw):
            data = githooks.shim(name, githooks.framework_dir())
        with open(path, "wb") as fh:
            fh.write(data + (b"# edited\n" if state == "stale-bytes" else b""))
        os.chmod(path, 0o644 if state == "stale-mode" else 0o755)

    def valid_shim(self, root, name):
        with mock.patch.object(plugin, "framework_dir", return_value=self.fw):
            self.shim(os.path.join(root, ".git", "hooks", name), name)

    # -- running one cell ----------------------------------------------------------------------------------------------------
    def run_cell(self, c, no_existing=False):
        key = (c["name"], no_existing)
        if key in CACHE:
            return CACHE[key]
        with tempfile.TemporaryDirectory(dir=self.tmp) as d:
            d = os.path.realpath(d)
            self.locked = []
            try:
                root = self.repo(d, c)
                c["build"](self, d, root)
                before = old.snapshot(d)
                ctx = mock.patch.object(init.doctor, "existing", return_value=[]) if no_existing else contextlib.nullcontext()
                with ctx:
                    plan = self.init("plan", root, self.ans[c["answers"]])
                    plan_same = old.snapshot(d) == before
                    applied = self.init("apply", root, self.ans[c["answers"]])
            finally:
                for path in reversed(self.locked):
                    os.chmod(path, 0o700)
            rec = {"plan": (plan[0], plan[1].replace(d, "<D>")), "apply": (applied[0], applied[1].replace(d, "<D>")),
                   "plan_same": plan_same}
        CACHE[key] = rec
        return rec

    @staticmethod
    def lines(out):
        return [ln[len(PREFIX):] for ln in out.splitlines() if ln.startswith(PREFIX)]

    def check_cell(self, c):
        """One cell against its hand verdict (and RO, I1)."""
        rec = self.run_cell(c)
        want, (pc, po), (ac, ao) = c["want"], rec["plan"], rec["apply"]
        with self.subTest(cell=c["name"]):
            self.assertTrue(rec["plan_same"], c["name"])  # RO: the plan writes nothing, ``.git`` included
            if want is None:
                self.assertEqual((pc, ac), (0, 0), (po, ao))
                self.assertNotIn("FAIL", ao)  # I1: plan 0 and apply's doctor holds no FAIL
                return
            self.assertEqual(pc, 1, po)
            self.assertEqual((ac, ao), (pc, po))  # I1: apply refuses with the same lines
            got = self.lines(po)
            if want[0] == "lines":
                self.assertEqual(got, want[1], po)
            elif want[0] == "head":
                self.assertEqual(len(got), 1, po)
                self.assertTrue(got[0].startswith(want[1]), got)
            elif want[0] == "heads":  # init's own judges: each line is about the object
                self.assertTrue(got and all(ln.startswith(want[1]) for ln in got), got)
            else:
                obj, what, checks = want[:3]
                head, tail = "%s (%s): " % (obj, what), "; doctor refuses this repository state (%s)" % ", ".join(checks)
                self.assertEqual(len(got), 1, po)
                if len(want) == 4:
                    self.assertEqual(got, [LINE % (obj, what, want[3], ", ".join(checks))], po)
                else:
                    self.assertTrue(got[0].startswith(head) and got[0].endswith(tail), got)
                    self.assertGreater(len(got[0]), len(head) + len(tail), got)


CACHE: dict = {}


# ================================================================ the cells of G-B
def b_cells():
    out = []
    for kind, rel, fmt, checks in REC_KINDS:
        for state in REC_STATES:
            for init_ in (True, False):
                def build(t, d, root, rel=rel, fmt=fmt, kind=kind, state=state):
                    text = "x: 1\n" if fmt == "yaml" else "x\n"
                    if state == "wrong-tag":
                        text = "schema: %s/99\n" % kind if fmt == "yaml" else "<!-- schema: %s/99 -->\nx\n" % kind
                    t.shape(d, root, os.path.join(root, *rel.split("/")), "file" if state in ("invalid", "wrong-tag") else state, text)
                lit = LIT.get((kind, state))  # the reason literal of one cell per site family, by hand from doctor's and gate_schema's text
                out.append(cell("R1", "rec-%s-%s-%s" % (kind, state, "init" if init_ else "uninit"), build, "off",
                                (rel, "%s record" % kind, checks) + ((lit,) if lit else ()), init_))
    # R2
    def old_version(t, d, root):
        t.put(root, CONFIG, yamlsub.emit({"schema": "config/2", "framework_version": "0.0.9", "profile": "standard",
                                          "commands": old.COMMANDS}))
    out.append(cell("R2", "ver-older-init", old_version, "off",
                    (CONFIG, "framework_version", ("doctor.version",),
                     "framework_version 0.0.9 differs from the plugin 0.1.0; run /strict-delivery:upgrade")))
    out.append(cell("R2", "ver-uninit-control", lambda t, d, root: None, "off", None, init_=False))
    # R3
    for rel, kind in BLOCKS:
        for state in BLOCK_STATES:
            # 2ibm (P:4115, P:4786): an invalid block is a produced kind, so `doctor.registers` re-reports it; the object names the record
            what, checks = (("managed block, %s record" % kind, ("doctor." + kind, "doctor.registers")) if state == "invalid"
                            else ("managed block", ("doctor." + kind,)))
            for init_ in (True, False):
                out.append(cell("R3", "blk-%s-%s-%s" % (kind, state, "init" if init_ else "uninit"),
                                lambda t, d, root, rel=rel, kind=kind, state=state: t.put(root, rel, t.block_text(rel, kind, state)),
                                "off", (rel, what, checks) + ((BLK_LIT[state],) if kind == "claude-block" else ()),
                                init_))
        for state in BLOCK_FILE_STATES:  # H1-H3: managed's own line names the file; ours adds none
            out.append(cell("R3", "blkfile-%s-%s" % (kind, state),
                            lambda t, d, root, rel=rel, state=state: t.shape(d, root, os.path.join(root, rel), state, "x\n"),
                            "off", ("head", rel + ": ")))
    # R4
    for name, other in (("pre-commit", "pre-push"), ("pre-push", "pre-commit")):
        for state in HOOK_STATES:
            for hooks in (False, True):
                def build(t, d, root, name=name, other=other, state=state):
                    t.valid_shim(root, other)
                    t.hook(root, name, state)
                want = None if (hooks and state == "missing") else (".git/hooks/" + name, "git hook", ("doctor.githooks." + name,),
                                                                   "missing" if state == "missing" else "stale")
                out.append(cell("R4", "hook-%s-%s-%s" % (name, state, "on" if hooks else "off"), build, "on" if hooks else "off", want))
    # R5
    def hooks_path(t, d, root):
        git(root, "config", "core.hooksPath", "elsewhere")
        for name in githooks.NAMES:
            t.valid_shim(root, name)
    tail = "; doctor refuses this repository state (doctor.githooks.%s)"  # one line per object: the setting and each hook of ``elsewhere``
    out.append(cell("R5", "hookspath-elsewhere", hooks_path, "off", (
        "lines", ["core.hooksPath (git config): core.hooksPath is set (elsewhere); unset it to install the hooks" + tail % "hooks-path",
                  "elsewhere/pre-commit (git hook): missing" + tail % "pre-commit",
                  "elsewhere/pre-push (git hook): missing" + tail % "pre-push"], True)))
    # R6
    for state, want in (("gen-oldpin", "pin v0.0.9 differs from v0.1.0"), ("gen-stale", "stale"),
                        ("gen-nopin", "pin not found differs from v0.1.0"), ("gen-current", None)):
        out.append(cell("R6", "ci-on-" + state, lambda t, d, root, state=state: t.generated(root, state), "ci",
                        None if want is None else (CI, "CI workflow", ("doctor.ci",), want)))
    # R7
    for state in SET_STATES:
        for sub in ("empty", "depth"):
            def build(t, d, root, state=state):
                path = os.path.join(root, *SET.split("/"))
                if state == "parent-link":
                    os.makedirs(os.path.join(d, "real-claude"))
                    t.put(d, "real-claude/settings.json", "{}")
                    os.symlink(os.path.join(d, "real-claude"), os.path.join(root, ".claude"))
                else:
                    t.shape(d, root, path, "file" if state in SET_TEXT else state, SET_TEXT.get(state, "{}"))
            want = (SET, "settings", ("doctor.subagents",)) if sub == "empty" else ("heads", SET + ": ")
            if sub == "empty" and state == "invalid-json":
                want += ("invalid JSON",)
            out.append(cell("R7", "set-%s-%s" % (state, sub), build, "off0" if sub == "empty" else "off", want))
    # R8
    for rel in GEN_FILES:
        def build(t, d, root, rel=rel):
            cfg = config.load(root)
            t.put(root, rel, index.render(root, cfg)[rel])
            git(root, "add", "-f", "--", rel)
        what = "paths.index" if rel.endswith("INDEX.md") else "generated file"
        out.append(cell("R8", "trk-" + rel, build, "off", (rel, what, ("doctor.generated-tracked",), rel)))
    def arch(t, d, root):
        t.put(root, old.DEFAULT["architecture"], old.ARCH_TEXT)
        git(root, "add", "-f", "--", old.DEFAULT["architecture"])
    out.append(cell("R8", "trk-architecture-control", arch, "off", None))
    # R9: everything absent
    out.append(cell("R9", "ctl-init-all-absent", lambda t, d, root: None, "all", None))
    out.append(cell("R9", "ctl-uninit-all-absent", lambda t, d, root: None, "all", None, init_=False))
    out.append(cell("R9", "ctl-init-off0", lambda t, d, root: None, "off0", None))
    # R10: one line per object
    def state_link(t, d, root):  # a state directory that is a link: ``_dir_plan``'s line names it; the record below it adds none
        t.shape(d, root, os.path.join(root, STATE, "decisions"), "link-dir-in", "")
        t.put(root, "target/X1.yml", "x: 1\n")
    out.append(cell("R10", "dup-statedir-link", state_link, "off", ("lines", [STATE + "/decisions: is a symlink"])))
    def parent_link(t, d, root):  # ``docs/strict-delivery`` a link: the keys below it are one object, one line (the report below adds none)
        t.shape(d, root, os.path.join(root, "docs", "strict-delivery"), "link-dir-in", "")
        t.put(root, "target/reviews/r1/rep.md", "x\n")
    out.append(cell("R10", "dup-parent-link", parent_link, "off", ("head", "docs/strict-delivery (")))
    # R11: migrate
    def mig_bad(t, d, root):
        t.put(root, STATE + "/decisions/X1.yml", "x: 1\n")
    out.append(cell("R11", "mig-with-record", mig_bad, "mig",
                    (STATE + "/decisions/X1.yml", "decision record", REGIDX), init_=False, migrate=True))
    out.append(cell("R11", "mig-healthy", lambda t, d, root: None, "mig", None, init_=False, migrate=True))
    return out


class TestB(Product):
    def family(self, fam, expect):
        cs = [c for c in b_cells() if c["family"] == fam]
        self.assertEqual(len(cs), expect, fam)
        for c in cs:
            self.check_cell(c)

    def test_generator(self):  # the product of the dimensions, counted by hand
        cs = b_cells()
        counts = {}
        for c in cs:
            counts[c["family"]] = counts.get(c["family"], 0) + 1
        self.assertEqual(counts, {"R1": 15 * 6 * 2, "R2": 2, "R3": 2 * 3 * 2 + 2 * 4, "R4": 2 * 3 * 2, "R5": 1, "R6": 4,
                                  "R7": 13 * 2, "R8": 5, "R9": 3, "R10": 2, "R11": 2})
        print("G-B seed %d, %d cells" % (SEED, len(cs)))

    def test_r1_records(self):
        self.family("R1", 180)

    def test_r2_version(self):
        self.family("R2", 2)

    def test_r3_blocks(self):
        self.family("R3", 20)

    def test_r4_hooks(self):
        self.family("R4", 12)

    def test_r5_hooks_path(self):
        self.family("R5", 1)

    def test_r6_ci_true(self):
        self.family("R6", 4)

    def test_r7_settings(self):
        self.family("R7", 26)

    def test_r8_tracked(self):
        self.family("R8", 5)

    def test_r9_controls(self):
        self.family("R9", 3)

    def test_r10_one_line_per_object(self):
        self.family("R10", 2)

    def test_r11_migrate(self):
        self.family("R11", 2)

    def test_invariant_plan_matches_apply(self):  # I1, RO, H1-H7: the whole product of G-B and G-F
        cs = b_cells()
        random.Random(SEED).shuffle(cs)
        for c in cs:
            self.check_cell(c)

    def test_invariant_no_false_refusal(self):  # I2: no class-A false refusal
        for c in b_cells():
            w = c["want"]
            if w is None or w[0] in ("head", "heads") or (w[0] == "lines" and len(w) < 3):
                continue  # init's own judges own those cells
            rec = self.run_cell(c, no_existing=True)
            checks = set(re.findall(r"\((doctor\.[^()]*)\)$", "\n".join(w[1]), re.M)) if w[0] == "lines" else set(w[2])
            with self.subTest(cell=c["name"]):
                self.assertEqual(rec["plan"][0], 0, rec["plan"])  # existing alone refused it
                fails = set(re.findall(r"^FAIL (doctor\.[^:]+):", rec["apply"][1], re.M))
                self.assertTrue(checks and checks <= fails, (checks, fails, rec["apply"]))

    def test_pc1_no_except_star(self):  # PC1: no ``except*`` (BaseExceptionGroup is absent on 3.9)
        with open(init.__file__, encoding="utf-8") as fh:
            tree = ast.parse(fh.read())
        self.assertFalse([n for n in ast.walk(tree) if type(n).__name__ == "TryStar"])


class TestPC1(Product):
    def test_digits_in_a_record_and_in_settings(self):  # PC1: 4300 and 4301 digits: one verdict and one text
        seen: dict = {}
        for n in (4300, 4301):
            digits = "9" * n
            rec_cell = cell("PC1", "pc1-rec-%d" % n,
                            lambda t, d, root, digits=digits: t.put(root, STATE + "/decisions/X1.yml", "schema: decision/2\nx: %s\n" % digits),
                            "off", (STATE + "/decisions/X1.yml", "decision record", REGIDX, "integer too large (line 2)"))
            set_cell = cell("PC1", "pc1-set-%d" % n,
                            lambda t, d, root, digits=digits: t.put(root, SET, '{"env": {"%s": %s}}' % (dispatch.ENV_DEPTH, digits)),
                            "off0", (SET, "settings", ("doctor.subagents",)))
            for c in (rec_cell, set_cell):
                rec = self.run_cell(c)
                with self.subTest(cell=c["name"]):
                    self.assertEqual(rec["plan"][0], 1, rec["plan"])
                    got = self.lines(rec["plan"][1])
                    self.assertEqual(len(got), 1, rec["plan"])
                    self.assertIn("(%s)" % ", ".join(c["want"][2]), got[0])
                    if len(c["want"]) == 4:
                        self.assertEqual(got, [LINE % (c["want"][0], c["want"][1], c["want"][3], ", ".join(c["want"][2]))])
                    seen.setdefault(c["name"][:7], []).append(got[0])
        self.assertTrue(all(len(v) == 2 and v[0] == v[1] for v in seen.values()), seen)  # 4300 and 4301 digits: one text

    def test_code_point_in_a_record_name(self):  # PC1: U+1FAE0 is a category the Unicode tables of 3.9 and 3.13 differ on
        name = "X\U0001fae0.yml"
        rel = STATE + "/decisions/" + name
        c = cell("PC1", "pc1-name", lambda t, d, root: t.put(root, rel, "x: 1\n"), "off", (rel, "decision record", REGIDX))
        rec = self.run_cell(c)
        got = [ln.replace("\\U0001fae0", "\U0001fae0") for ln in self.lines(rec["plan"][1])]
        self.assertEqual(rec["plan"][0], 1, rec["plan"])
        self.assertEqual(len(got), 1, rec["plan"])
        self.assertTrue(got[0].startswith("%s (decision record): " % rel) and got[0].endswith("(doctor.registers, doctor.indexes)"), got)


