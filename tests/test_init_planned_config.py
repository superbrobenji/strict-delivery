"""U1 (owner answer Q-CFG43-1 (a), FR1-c 2b-2c part 1): ``init`` renders and judges the CI workflow from the planned config.

On an uninitialised repository the config ``init`` writes is ``_config_text(answers)``; ``doctor`` reads that config after
``apply``. A plan step that renders or judges a value the answers write must read the same config, so the plan's verdict is
doctor's verdict. Expected lines are written by hand from ``templates/ci/strict-delivery.yml`` and ``doctor``'s texts.

Rows: U1-a and U1-b (``test_ci_true_renders_planned_base_branch``), U1-d (``test_ci_note_absent_when_present_workflow_is_the_planned_
body``), U1-e (``test_ci_note_present_when_workflow_is_another_base``), U1-f (``test_workflow_fault_passes_the_planned_base`` and the
pin ``test_workflow_fault_refuses_another_base``), U1-g (``test_initialised_repository_unchanged``), U1-c (the generated product
``test_every_key_and_step_plan_equals_doctor``). U1-h is pinned by tests/test_init_reviews.py ``TestSurvivors.
test_initialised_base_branch_must_match``."""
import contextlib
import io
import itertools
import os
from unittest import mock

from gates.lib import plugin, templates
from gates.tools import doctor, init
from tests.test_init import More, answers, snapshot

WF = ".github/workflows/strict-delivery.yml"
PIN = "v0.1.0"  # the fake plugin's tag (``make_fw(version="0.1.0")``, no git checkout, so the pin is the tag)
STALE = "%s (CI workflow): stale; doctor refuses this repository state (doctor.ci)" % WF
NOTE_TAIL = "run /strict-delivery:upgrade"
BAD_BASES = ("true", "1.5", "release.")  # accepted as answers; ``templates.ci_workflow`` refuses them (YAML scalar, trailing dot)


def short(*outs):
    """The FAIL lines of the outputs, for an assertion message (a whole plan diff is some 10 KB)."""
    return [line for out in outs for line in out.split("\n") if line.startswith("FAIL")][:3]


class Planned(More):
    def has(self, needle, hay):
        self.assertTrue(needle in hay, "%r missing from the output (FAIL lines: %s)" % (needle, short(hay)))

    def lacks(self, needle, hay):
        self.assertTrue(needle not in hay, "%r is in the output (FAIL lines: %s)" % (needle, short(hay)))

    def setUp(self):
        super().setUp()
        self.fw = self.make_fw("fwp", version="0.1.0")
        patcher = mock.patch.object(plugin, "framework_dir", return_value=self.fw)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.cells = 0

    def doctor(self, root):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            code = doctor.main(["--root", root])
        return code, out.getvalue()

    def workflow(self, base):
        return templates.ci_workflow({"base_branch": base}, PIN, "o/r")

    def fresh(self):
        self.cells += 1
        return self.repo("cell%d" % self.cells)

    def plan_apply_doctor(self, root, **over):
        """``(plan code, plan out, apply code, apply out, doctor code, doctor out)``; apply and doctor only after a plan of 0."""
        pc, pout, _ = self.cmd("plan", root=root, **over)
        if pc != 0:
            return pc, pout, None, "", None, ""
        ac, aout, _ = self.cmd("apply", root=root, **over)
        dc, dout = self.doctor(root)
        return pc, pout, ac, aout, dc, dout


class TestCiTrueRendersPlannedBase(Planned):
    def test_ci_true_renders_planned_base_branch(self):  # U1-a (git_hooks false), U1-b (git_hooks true)
        for hooks, extras in ((False, "PASS doctor.extras: git hooks: not installed; CI: installed"),
                              (True, "PASS doctor.extras: git hooks: installed; CI: installed")):
            with self.subTest(git_hooks=hooks):
                root = self.fresh()
                before = snapshot(root)
                pc, pout, _ = self.cmd("plan", root=root, ci=True, base_branch="develop", git_hooks=hooks)
                self.assertEqual(pc, 0, short(pout))
                self.assertEqual(snapshot(root), before)  # plan writes nothing
                self.has("+    branches: [develop]\n", pout)
                self.lacks("branches: [main]", pout)
                ac, aout, _ = self.cmd("apply", root=root, ci=True, base_branch="develop", git_hooks=hooks)
                self.assertEqual(ac, 0, short(aout))
                text = self.read_in(root, WF)
                self.has("on:\n  push:\n    branches: [develop]\n  pull_request:\n", text)
                self.has("git fetch --depth 1 https://github.com/o/r %s\n" % PIN, text)
                dc, dout = self.doctor(root)
                self.assertEqual(dc, 0, short(dout))
                self.lacks("FAIL", dout)
                self.has("PASS doctor.ci\n", dout)
                self.has(extras + "\n", dout)

    def read_in(self, root, rel):
        with open(os.path.join(root, rel), encoding="utf-8") as fh:
            return fh.read()


class TestCiNoteAndFault(Planned):
    def test_ci_note_absent_when_present_workflow_is_the_planned_body(self):  # U1-d
        # a present generated workflow rendered for the answered base is the body the plan would write: no note, no write
        root = self.fresh()
        self.write_in(root, WF, self.workflow("develop"))
        plan = init.plan_init(root, answers(ci=True, base_branch="develop", git_hooks=False))
        self.assertEqual(plan.notes, [])
        self.assertEqual(plan.conflicts, [])
        self.assertNotIn(WF, [w.path for w in plan.writes])
        pc, pout, _ = self.cmd("plan", root=root, ci=True, base_branch="develop", git_hooks=False)
        self.assertEqual(pc, 0, short(pout))
        self.lacks(NOTE_TAIL, pout)
        self.lacks(WF, pout)

    def test_ci_note_present_when_workflow_is_another_base(self):  # U1-e
        # the present workflow rendered for main is not the planned body: the note, and the plan refuses as doctor would
        # FAIL it after apply (``doctor.ci: stale``), as today
        root = self.fresh()
        self.write_in(root, WF, self.workflow("main"))
        plan = init.plan_init(root, answers(ci=True, base_branch="develop", git_hooks=False))
        self.assertEqual(plan.notes, ["%s: present at version %s; run /strict-delivery:upgrade" % (WF, PIN)])
        self.assertEqual(plan.conflicts, [STALE])
        pc, pout, _ = self.cmd("plan", root=root, ci=True, base_branch="develop", git_hooks=False)
        self.assertEqual((pc, pout), (1, "FAIL init.conflict: %s\n" % STALE))
        ac, aout, _ = self.cmd("apply", root=root, ci=True, base_branch="develop", git_hooks=False)
        self.assertEqual((ac, aout), (1, "FAIL init.conflict: %s\n" % STALE))

    def test_workflow_fault_passes_the_planned_base(self):  # U1-f
        # ci false, answers base develop: the generated workflow present is judged against the planned config, the one
        # doctor reads after apply
        root = self.fresh()
        self.write_in(root, WF, self.workflow("develop"))
        pc, pout, ac, aout, dc, dout = self.plan_apply_doctor(root, ci=False, base_branch="develop", git_hooks=False)
        self.assertEqual((pc, ac, dc), (0, 0, 0), short(pout, aout, dout))
        self.lacks("doctor.ci", pout)
        self.has("PASS doctor.ci\n", dout)

    def test_workflow_fault_refuses_another_base(self):  # U1-f (the pin: the parent refuses this cell too)
        root = self.fresh()
        self.write_in(root, WF, self.workflow("main"))
        pc, pout, _ = self.cmd("plan", root=root, ci=False, base_branch="develop", git_hooks=False)
        self.assertEqual((pc, pout), (1, "FAIL init.conflict: %s\n" % STALE))

    def test_initialised_repository_unchanged(self):  # U1-g
        # the config says develop and the answers equal it: the loaded config is the planned one, nothing differs
        self.init_config(framework_version="0.1.0", base_branch="develop")
        pc, pout, ac, aout, dc, dout = self.plan_apply_doctor(self.root, ci=True, base_branch="develop", git_hooks=False)
        self.assertEqual((pc, ac, dc), (0, 0, 0), short(pout, aout, dout))
        self.has("+    branches: [develop]\n", pout)
        self.lacks("config.yml", pout)  # nothing is planned for the config of an initialised repository
        self.has("on:\n  push:\n    branches: [develop]\n", self.read(WF))
        self.has("PASS doctor.ci\n", dout)
        self.lacks("FAIL", dout)


# --- U1-c: the class (keys the config text writes from the answers) x (plan steps that read the config) x ci ------------
# the generator of scratch/gen_class.py, as the full product; ``base_branch`` is the one key a step reads from the config
KEYS = (("profile", "light", {"profile": "light"}),
        ("profile", "strict", {"profile": "strict"}),
        ("merge_mode", "controller", {"merge_mode": "controller"}),
        ("base_branch", "develop", {"base_branch": "develop"}),
        ("base_branch", "release/1.x", {"base_branch": "release/1.x"}),
        ("base_branch", "true", {"base_branch": "true"}),
        ("base_branch", "1.5", {"base_branch": "1.5"}),
        ("base_branch", "release.", {"base_branch": "release."}),
        ("models.tiers", "changed", {"models": {"tiers": {"tier1": "h2", "tier2": "s2", "tier3": "o2"}}}),
        ("commands", "changed", {"commands": {"test": "make check", "lint": "ruff ."}}),
        ("none", "default", {}))
STEPS = ("empty", "blocks", "context", "wf_main", "wf_answer")  # nothing present; CLAUDE.md and .gitignore blocks; context.yml;
# a generated workflow rendered for main; one rendered for the answered base (unbuildable when no workflow renders for it)
CIS = (True, False)


def expected(key, val, step, ci):
    """The verdict by rule, written by hand: ``("ok",)`` (plan, apply and doctor exit 0), or ``("refused", text)`` (plan
    exits 1 and its output holds ``text``; the same text names what ``doctor`` would FAIL after apply)."""
    base = val if key == "base_branch" else "main"
    if ci and base in BAD_BASES:  # the workflow cannot render for this base: doctor.ci FAILs it after apply
        return ("refused", "base_branch '%s'" % base)
    if step == "wf_main" and base in BAD_BASES:  # ci false: the present workflow cannot be judged for this base
        return ("refused", "base_branch '%s'" % base)
    if step == "wf_main" and base != "main":  # present at main, planned base differs: stale after apply, ci true or false
        return ("refused", STALE)
    return ("ok",)


class TestGeneratedClass(Planned):
    def pre_state(self):
        """The files a prior default apply left (blocks, context, workflow), taken from one twin repository."""
        twin = self.repo("twin")
        code, out, _ = self.cmd("apply", root=twin, ci=True, git_hooks=False)
        self.assertEqual(code, 0, out)
        pre = {}
        for rel in ("CLAUDE.md", ".gitignore", ".strict-delivery/context.yml", WF):
            with open(os.path.join(twin, rel), encoding="utf-8") as fh:
                pre[rel] = fh.read()
        return pre

    def test_every_key_and_step_plan_equals_doctor(self):  # U1-c
        pre = self.pre_state()
        built = 0
        for (key, val, over), step, ci in itertools.product(KEYS, STEPS, CIS):
            base = val if key == "base_branch" else "main"
            if step == "wf_answer" and base in BAD_BASES:
                continue  # unbuildable: no workflow renders for this base, so none can be present
            with self.subTest(key=key, value=val, step=step, ci=ci):
                built += 1
                root = self.fresh()
                files = {"blocks": {k: pre[k] for k in ("CLAUDE.md", ".gitignore")},
                         "context": {".strict-delivery/context.yml": pre[".strict-delivery/context.yml"]},
                         "wf_main": {WF: pre[WF]},
                         "wf_answer": {WF: self.workflow(base) if base not in BAD_BASES else ""},
                         "empty": {}}[step]
                for rel, text in files.items():
                    self.write_in(root, rel, text)
                pc, pout, ac, aout, dc, dout = self.plan_apply_doctor(root, ci=ci, git_hooks=False, **over)
                want = expected(key, val, step, ci)
                if want[0] == "ok":
                    self.assertEqual((pc, ac, dc), (0, 0, 0), short(pout, aout, dout))
                    self.lacks("FAIL", dout)
                    self.lacks(NOTE_TAIL, pout)
                else:
                    self.assertEqual((pc, ac, dc), (1, None, None), short(pout))
                    self.has(want[1], pout)
        self.assertEqual(built, len(KEYS) * len(CIS) * len(STEPS) - len([k for k in KEYS if k[1] in BAD_BASES]) * len(CIS))
