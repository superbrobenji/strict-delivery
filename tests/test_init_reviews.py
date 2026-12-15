"""The review, survivor, context, pair-matrix and part-B classes of tests/test_init.py, moved whole and unchanged by the split of tests/test_init.py (source sha d7dc0a5; test runner limit).

Base classes and helpers are reached through ``ti`` so that no class is bound by name here and the loader
collects each test once."""
import json
import os
import shutil
import stat
from unittest import mock

from gates.lib import config, managed, plugin, schema, yamlsub
from gates.lib.result import GateError
from gates.tools import githooks, init
from tests import helpers, test_init as ti
from tests.helpers import git

CONTEXT_YML = ti.CONTEXT_YML
CTX = ti.CTX
ENV_C = ti.ENV_C
ENV_D = ti.ENV_D
ENV_NOT_OBJ = ti.ENV_NOT_OBJ
HELP_BODY = ti.HELP_BODY
HOOKS_PATH = ti.HOOKS_PATH
INSIDE = ti.INSIDE
MATRIX_CI = ti.MATRIX_CI
MATRIX_COLUMNS = ti.MATRIX_COLUMNS
MATRIX_COUNT = ti.MATRIX_COUNT
MATRIX_DEFAULT_CTX = ti.MATRIX_DEFAULT_CTX
MATRIX_DIRS = ti.MATRIX_DIRS
MATRIX_FILES = ti.MATRIX_FILES
MATRIX_HOOKS = ti.MATRIX_HOOKS
MATRIX_ROWS = ti.MATRIX_ROWS
NOTE_WRITTEN = ti.NOTE_WRITTEN
NOT_MANAGED = ti.NOT_MANAGED
PARENT = ti.PARENT
REPO = ti.REPO
SAME = ti.SAME
SPEC_NEW = ti.SPEC_NEW
SPEC_OLD = ti.SPEC_OLD
STATE_KEYS = ti.STATE_KEYS
STATUS_FRESH = ti.STATUS_FRESH
TOP = ti.TOP
_MATRIX_DOWN = ti._MATRIX_DOWN
answers = ti.answers
matrix_cells = ti.matrix_cells
named_paths = ti.named_paths
plan_moves_printed = ti.plan_moves_printed
plan_paths = ti.plan_paths
planned_lines = ti.planned_lines
planned_refusals = ti.planned_refusals
snapshot = ti.snapshot
touch = ti.touch
u1_refused = ti.u1_refused
umask = ti.umask


class TestReview1(ti.More):
    """Round 1 of the 4d.1 review: findings F-20261124-x78m azfq 4vka i5nc 9vua 6b3i rda6 zs4z 4xja."""

    # --- R1-1 (x78m): ST11 -------------------------------------------------------------------------------------
    def test_settings_shape_conflicts(self):  # ST11
        for text, want in (("[]", TOP), ('"x"', TOP), ("5", TOP), ("null", TOP), ("true", TOP),
                           ('{"env": null}', ENV_NOT_OBJ), ('{"env": []}', ENV_NOT_OBJ),
                           ('{"env": "x"}', ENV_NOT_OBJ), ('{"env": 5}', ENV_NOT_OBJ)):
            self.write(".claude/settings.json", text)
            before = snapshot(self.root)
            for sub in ("plan", "apply"):
                code, out, _ = self.cmd(sub, git_hooks=False)
                self.assertEqual((code, out), (1, "FAIL init.conflict: .claude/settings.json: %s\n" % want),
                                 (sub, text))
            self.assertEqual(snapshot(self.root), before, text)

    # --- R1-2 (azfq) and R1-3 (4vka): QS11/ST19 through questions ----------------------------------------------
    def test_questions_settings_unusable_states(self):  # QS11, ST19
        src = ".claude/settings.json"
        cases = (
            (b"{", "is not valid JSON"),
            (b'{"env": {}, "env": {}}', "duplicate key 'env'"),
            (b'{"a": NaN}', "the constant NaN is not allowed"),
            (b"\xef\xbb\xbf{}", "is not valid JSON"),
            (b'{"a": %s}' % (b"1" * 4301), "an integer of more than 4300 digits is not allowed"),
        )
        p = os.path.join(self.root, ".claude", "settings.json")
        for lim in helpers.INT_LIMITS:
            with helpers.int_limit(lim):
                for data, reason in cases:
                    self.write(".claude/settings.json", data, "wb")
                    q = init.questions(self.root)
                    self.assertEqual((q["subagents"], q["problems"]),
                                     ({"current": None}, [{"source": src, "reason": reason}]), (lim, data[:20]))
        self.write(".claude/settings.json", b"{}", "wb")
        os.chmod(p, 0)
        self.addCleanup(os.chmod, p, 0o644)
        q = init.questions(self.root)
        self.assertEqual((q["subagents"], q["problems"]),
                         ({"current": None}, [{"source": src, "reason": "cannot read (Permission denied)"}]))
        os.chmod(p, 0o644)
        self.write(".claude/settings.json", json.dumps({"env": {ENV_D: "5"}}))
        q = init.questions(self.root)
        self.assertEqual((q["subagents"], q["problems"]), ({"current": {ENV_D: "5"}}, []))

    def test_questions_detect_reasons_repeat_no_path(self):  # R1-3 class: detect problems
        p = os.path.join(self.root, "package.json")
        self.write("package.json", b'{"scripts": {}}', "wb")
        os.chmod(p, 0)
        self.addCleanup(os.chmod, p, 0o644)
        q = init.questions(self.root)
        self.assertEqual(q["problems"], [{"source": "package.json", "reason": "Permission denied"}])

    # --- R1-4 (i5nc): one line per conflict --------------------------------------------------------------------
    def test_conflicts_listed_once(self):  # PL3, PO2
        os.symlink(self.tmp, os.path.join(self.root, ".strict-delivery"))
        want = [".strict-delivery/config.yml: parent .strict-delivery is not a directory", ".strict-delivery: is a symlink",
                ".strict-delivery/context.yml: parent .strict-delivery is not a directory"]
        self.assertEqual(init.plan_init(self.root, answers()).conflicts, want)
        code, out, _ = self.cmd("plan")
        self.assertEqual((code, out), (1, "".join("FAIL init.conflict: %s\n" % c for c in want)))

    def test_conflicts_listed_once_file_parent(self):  # PL3, PO2 (non-directory branch)
        self.write(".strict-delivery/state", "f")
        self.init_config()
        want = [".strict-delivery/state: exists and is not a directory"]
        self.assertEqual(init.plan_init(self.root, answers()).conflicts, want)
        code, out, _ = self.cmd("apply")
        self.assertEqual((code, out), (1, "FAIL init.conflict: .strict-delivery/state: exists and is not a directory\n"))

    def test_conflicts_two_distinct_children_kept(self):  # PL3: distinct conflicts are all kept
        self.init_config()
        os.makedirs(os.path.join(self.root, ".strict-delivery", "state"))
        self.write(".strict-delivery/state/decisions", "f")
        os.symlink(self.tmp, os.path.join(self.root, ".strict-delivery", "state", "claims"))
        self.assertEqual(init.plan_init(self.root, answers()).conflicts,
                         [".strict-delivery/state/decisions: exists and is not a directory",
                          ".strict-delivery/state/claims: is a symlink"])

    # --- R1-5 (9vua): init.write names the path ---------------------------------------------------------------
    def test_mkdir_failure_names_path(self):  # AP4 (a)
        self.init_config()
        os.chmod(os.path.join(self.root, ".strict-delivery"), 0o555)
        self.addCleanup(os.chmod, os.path.join(self.root, ".strict-delivery"), 0o755)
        code, out, _ = self.cmd("apply")
        self.assertEqual((code, out), (1, "FAIL init.write: .strict-delivery/state: cannot create (Permission denied)\n"
                                          "written: \n"))

    def test_hooks_dir_create_failure_names_path(self):  # AP4 (c)
        r = self.repo("nohooks", commit=False, flags=("--template=",))
        self.put_answers()
        hooks = os.path.join(r, ".git", "hooks")
        os.chmod(os.path.join(r, ".git"), 0o555)
        self.addCleanup(os.chmod, os.path.join(r, ".git"), 0o755)
        code, out, _ = self.run_init("apply", "--root", r, "--answers", self.ans)
        self.assertEqual(code, 1)
        self.assertIn("FAIL init.write: %s: cannot create (Permission denied)\nwritten: " % hooks, out)

    def test_hook_write_failure_names_path(self):  # AP4 (c), HK12
        hook = os.path.join(self.root, ".git", "hooks", "pre-commit")
        os.makedirs(os.path.dirname(hook), exist_ok=True)
        os.chmod(os.path.dirname(hook), 0o555)
        self.addCleanup(os.chmod, os.path.dirname(hook), 0o755)
        code, out, _ = self.cmd("apply")
        self.assertEqual(code, 1)
        self.assertIn("FAIL init.write: %s: cannot write (Permission denied)\nwritten: " % hook, out)
        os.chmod(os.path.dirname(hook), 0o755)
        for err, reason in ((OSError(28, "No space left on device"), "No space left on device"), (OSError("boom"), "OSError")):
            with mock.patch.object(githooks, "_write", side_effect=err):
                code, out, _ = self.cmd("apply")
            self.assertEqual(code, 1)
            self.assertIn("FAIL init.write: %s: cannot write (%s)\nwritten: " % (hook, reason), out)

    # --- R1-6 (6b3i): written: lists every file written ---------------------------------------------------------
    def test_written_lists_files_of_a_failed_group(self):  # AP4 (b), CD18
        real = managed._write

        def fail_gitignore(root, path, text):
            if path == ".gitignore":
                raise OSError(13, "Permission denied")
            return real(root, path, text)
        with mock.patch.object(managed, "_write", fail_gitignore):
            code, out, _ = self.cmd("apply")
        self.assertEqual(code, 1)
        dirs = ", ".join(".strict-delivery/%s/" % d for d in ("state", "state/decisions", "state/findings", "state/claims",
                                                              "state/plans", "state/programs", "playbooks"))
        self.assertEqual(out, "FAIL init.write: .gitignore: cannot write (Permission denied)\n"
                              "written: .strict-delivery/config.yml, %s, CLAUDE.md\n" % dirs)
        self.assertTrue(os.path.exists(os.path.join(self.root, "CLAUDE.md")))

    # --- R1-7 (rda6): notes after no changes -------------------------------------------------------------------
    NOTE_INITIALISED = "note: initialised repository: document migration and branch protection are not offered\n"

    def settled(self):
        """FR1-c 2a2-b: an initialised repository whose second run changes nothing; ``protect_base`` true then adds the one note
        of an initialised repository (Q13), which stays whatever doctor says (the notes of a stale block and of a stale hook went
        with their states: those are refused, ``test_stale_block_is_refused``)."""
        self.assertEqual(self.cmd("apply")[0], 0)

    def test_plan_no_changes_then_notes(self):  # PO6, PO7, D-Q5 (a)
        self.settled()
        before = snapshot(self.root)
        self.assertEqual(self.cmd("plan", protect_base=True), (0, "no changes\n" + self.NOTE_INITIALISED, ""))
        self.assertEqual(snapshot(self.root), before)

    def test_apply_no_changes_then_notes(self):  # PO6, PO7, D-Q5 (a)
        self.settled()
        before = snapshot(self.root)
        note = self.NOTE_INITIALISED
        code, out, _ = self.cmd("apply", protect_base=True)
        self.assertEqual(code, 0, out)  # the written tree is the one the first apply left: every doctor check passes
        self.assertTrue(out.startswith("no changes\n" + note + "?? "), out)
        self.assertEqual(out.count("note:"), 1)
        self.assertNotIn("FAIL doctor.", out)
        self.assertEqual(snapshot(self.root), before)
        # F-20261206-yjxq (plan :4799 "The written files stay either way, and the report says so"): nothing was written
        # by this run, so the report does not say "files were written"
        lines = out.splitlines()
        at = next(n for n, line in enumerate(lines) if line.startswith(("PASS doctor.", "FAIL doctor.")))
        self.assertEqual(lines[:at], ["no changes", note.rstrip("\n")] + STATUS_FRESH)
        self.assertNotIn(NOTE_WRITTEN, lines)

    def test_stale_block_is_refused(self):  # FR1-c 2a2-b: PO6/PO7's former state, now a conflict (doctor.claude-block: R3)
        self.settled()
        text = self.read("CLAUDE.md")
        version = plugin.version(plugin.framework_dir())
        self.assertIn(version, text)
        self.write("CLAUDE.md", text.replace(version, "90.0.0"))
        before = snapshot(self.root)
        want = ("FAIL init.conflict: CLAUDE.md (managed block): version 90.0.0 differs from the plugin %s; "
                "doctor refuses this repository state (doctor.claude-block)\n" % version)
        for sub in ("plan", "apply"):
            self.assertEqual(self.cmd(sub)[:2], (1, want), sub)
            self.assertEqual(snapshot(self.root), before, sub)

    def test_second_run_prints_exactly_no_changes(self):  # PO6, IN3: no note, nothing else
        self.assertEqual(self.cmd("apply")[0], 0)
        self.assertEqual(self.cmd("plan"), (0, "no changes\n", ""))

    # --- R1-8 (zs4z): VR8 --help text ---------------------------------------------------------------------------
    def test_help_text_same_on_both(self):  # VR8
        for sub, want in HELP_BODY.items():
            code, out, err = self.run_init(sub, "--help")
            # "options:" on 3.10+, "optional arguments:" on 3.9: _GateParser's, family-wide (tests/test_argparse_text.py)
            text = err.replace("\noptions:\n", "\noptional arguments:\n")
            self.assertEqual((code, out, text), (2, "", want), sub)

    # --- R1-9 (4xja): H7 outside the root, and the other Amendment H cells --------------------------------------
    def test_every_configured_path_outside_the_root_refused(self):  # H7: all 14 cfg["paths"] keys (the six state dirs and the rest)
        keys = tuple(config.DEFAULTS["paths"])
        self.assertEqual(len(keys), 14)
        for key in keys:
            for value in ("../escape", "/abs/escape", "a/../../escape", "a//b"):
                self.init_config(paths={key: value})
                before = snapshot(self.root)
                for sub in ("plan", "apply"):
                    code, out, _ = self.cmd(sub)
                    self.assertEqual(code, 1, (key, value, sub))
                    self.assertTrue(out.startswith("FAIL init.config: "), (key, value, out))
                    self.assertIn("paths.%s" % key, out)
                self.assertEqual(snapshot(self.root), before, (key, value))
        self.assertFalse(os.path.exists(os.path.join(self.tmp, "escape")))

    def test_block_files_each_kind(self):  # H1-H3: CLAUDE.md and .gitignore, a link, a directory, a FIFO
        for name in ("CLAUDE.md", ".gitignore"):
            p = os.path.join(self.root, name)
            for setup, want in ((lambda: os.symlink(os.path.join(self.root, "README.md"), p), "is a symlink"),
                                (lambda: os.mkdir(p), "exists and is not framework-managed"),
                                (lambda: os.mkfifo(p), "exists and is not framework-managed")):
                setup()
                before = snapshot(self.root)
                for sub in ("plan", "apply"):
                    code, out, _ = helpers.within(lambda: self.cmd(sub))
                    self.assertEqual((code, out), (1, "FAIL init.conflict: %s: %s\n" % (name, want)), (name, sub))
                self.assertEqual(snapshot(self.root), before)
                os.rmdir(p) if os.path.isdir(p) and not os.path.islink(p) else os.unlink(p)

    def test_ci_parents_are_links(self):  # H4: .github and .github/workflows as links
        for parent in (".github", ".github/workflows"):
            os.makedirs(os.path.join(self.root, ".github"), exist_ok=True)
            p = os.path.join(self.root, parent)
            if parent == ".github":
                os.rmdir(p)
            else:
                os.makedirs(os.path.join(self.root, ".github"), exist_ok=True)
            os.symlink(self.tmp, p)
            code, out, _ = self.cmd("plan", ci=True)
            self.assertEqual(code, 1, parent)
            self.assertIn("FAIL init.conflict: .github/workflows/strict-delivery.yml: parent %s is not a directory\n" % parent, out)
            os.unlink(p)
            if parent == ".github/workflows":
                os.rmdir(os.path.join(self.root, ".github"))
        self.assertEqual(os.listdir(self.tmp).count("strict-delivery.yml"), 0)

    def test_answers_through_a_linked_parent(self):  # H4: the answers path is the owner's argument, read as given
        real_dir = os.path.join(self.tmp, "real-answers")
        os.mkdir(real_dir)
        self.put_answers()
        os.rename(self.ans, os.path.join(real_dir, "a.yml"))
        os.symlink(real_dir, os.path.join(self.tmp, "linked"))
        self.assertEqual(self.run_init("plan", "--root", self.root, "--answers",
                                       os.path.join(self.tmp, "linked", "a.yml"))[0], 0)

    def test_unusual_characters_in_a_configured_path(self):  # H6; D1 changes the non-ASCII half
        # D1 (controller decision, run 23, "non-ASCII spellings of configured paths"): "init refuses, before the overlap
        # compares, every `paths.*` value that holds a character outside U+0020..U+007E". The accented spelling was
        # accepted before; it is refused now, with nothing written. The ASCII sibling (spaces) is still accepted.
        self.init_config(paths={"decisions": "rec é/ü x"})
        before = snapshot(self.root)
        want = ("FAIL init.conflict: rec é/ü x (paths.decisions): holds a character outside ASCII space to '~'; init "
                "compares configured paths under the ASCII case map only (Note H-1)\n")
        for sub in ("plan", "apply"):
            self.assertEqual(self.cmd(sub)[:2], (1, want), sub)
            self.assertEqual(snapshot(self.root), before, sub)
        self.assertFalse(os.path.exists(os.path.join(self.root, "rec é")))
        self.init_config(paths={"decisions": "rec e/u x"})
        code, out, _ = self.cmd("apply")
        self.assertEqual(code, 0, out)
        self.assertTrue(os.path.isdir(os.path.join(self.root, "rec e", "u x")))

    def test_state_dir_each_key_symlink_fifo_parent(self):  # H1, H3, H4 for each of the six paths
        for key in STATE_KEYS:
            parent = "rec_%s" % key
            self.init_config(paths={key: parent + "/leaf"})
            target = os.path.join(self.root, parent)
            for label, setup, want in (
                    ("link", lambda: (os.makedirs(target), os.symlink(self.tmp, os.path.join(target, "leaf"))),
                     "%s/leaf: is a symlink" % parent),
                    ("fifo", lambda: (os.makedirs(target), os.mkfifo(os.path.join(target, "leaf"))),
                     "%s/leaf: exists and is not a directory" % parent),
                    ("parentlink", lambda: os.symlink(self.tmp, target), "%s: is a symlink" % parent),
                    ("parentfile", lambda: self.write(parent, "f"), "%s: exists and is not a directory" % parent)):
                if os.path.lexists(target):
                    if os.path.isdir(target) and not os.path.islink(target):
                        shutil.rmtree(target)
                    else:
                        os.unlink(target)
                setup()
                before = snapshot(self.root)
                for sub in ("plan", "apply"):
                    code, out, _ = helpers.within(lambda: self.cmd(sub))
                    self.assertEqual(code, 1, (key, label, sub))
                    self.assertIn("FAIL init.conflict: %s\n" % want, out, (key, label))
                self.assertEqual(snapshot(self.root), before, (key, label))
                self.assertNotIn("leaf", os.listdir(self.tmp))

    def test_state_dir_pairs_equal_or_nested(self):  # H5, DR8: every pair of the six keys
        for i, a in enumerate(STATE_KEYS):
            for b in STATE_KEYS[i + 1:]:
                self.init_config(paths={a: "rec/x", b: "rec/x"})
                code, out, _ = self.cmd("plan")
                if (a, b) == ("decisions", "findings"):  # 4c.2: the two gitignore lines would be equal
                    self.assertEqual(code, 1, (a, b, out))
                    self.assertTrue(out.startswith("FAIL init.input: two ignore lines are equal: "), (a, b, out))
                else:  # DR8: created once, no conflict
                    self.assertEqual(code, 0, (a, b, out))
                    self.assertEqual(out.count("mkdir rec/x/\n"), 1, (a, b, out))
                self.init_config(paths={a: "rec/x", b: "rec/x/y"})
                code, out, _ = self.cmd("plan")
                if a in ("decisions", "findings"):  # Q-CFG21-1 (a): a store lists its directory; doctor FAILs on b inside it
                    self.assertEqual((code, out), (1, "FAIL init.conflict: rec/x (%s) and rec/x/y (%s): one lies inside "
                                                      "the other under the ASCII case map; doctor refuses this layout "
                                                      "(doctor.indexes)\n" % (a, b)), (a, b))
                    continue
                self.assertEqual(code, 0, (a, b, out))
                self.assertEqual(out.count("mkdir rec/x/y/\n"), 1, (a, b, out))

    def test_hooks_dir_fifo_is_a_conflict(self):  # H3 (hooks directory)
        r = self.repo("hfifo", commit=False, flags=("--template=",))
        h = os.path.join(r, ".git", "hooks")
        os.mkfifo(h)
        self.put_answers()
        before = snapshot(r)
        code, out, _ = helpers.within(lambda: self.run_init("plan", "--root", r, "--answers", self.ans))
        self.assertEqual(code, 1)
        self.assertIn("FAIL init.conflict: %s: exists and is not a directory\n" % h, out)
        self.assertEqual(helpers.within(lambda: self.run_init("apply", "--root", r, "--answers", self.ans))[0], 1)
        self.assertEqual(snapshot(r), before)

    def test_hook_files_fifo_dir_symlink_each(self):  # H1-H3 (each of the two hook files)
        os.makedirs(os.path.join(self.root, ".git", "hooks"), exist_ok=True)
        for name in ("pre-commit", "pre-push"):
            p = os.path.join(self.root, ".git", "hooks", name)
            for setup in (lambda: os.mkfifo(p), lambda: os.mkdir(p), lambda: os.symlink(self.tmp, p)):
                setup()
                code, out, _ = helpers.within(lambda: self.cmd("plan"))
                self.assertEqual((code, out), (1, "FAIL init.conflict: githooks.%s: foreign\n" % name))
                os.rmdir(p) if os.path.isdir(p) and not os.path.islink(p) else os.unlink(p)

    def test_state_dir_swapped_to_link_after_plan(self):  # H4: a parent turns into a link between plan and write
        outside = os.path.join(self.tmp, "outside")
        os.mkdir(outside)
        real = managed.apply

        def swap(root, actions):
            res = real(root, actions)
            state = os.path.join(root, ".strict-delivery", "state")
            if not os.path.lexists(state) and any(a[0] == ".strict-delivery/config.yml" for a in actions):
                os.symlink(outside, state)
            return res
        with mock.patch.object(managed, "apply", swap):
            code, out, _ = self.cmd("apply")
        self.assertEqual(code, 1)
        self.assertIn("FAIL init.write: .strict-delivery/state: is a symlink\n", out)
        self.assertEqual(os.listdir(outside), [])

    def test_hooks_dir_swapped_to_link_after_plan(self):  # H4: the hooks directory turns into a link
        outside = os.path.join(self.tmp, "outside-hooks")
        os.mkdir(outside)
        hooks = os.path.join(self.root, ".git", "hooks")
        real = managed.apply

        def swap(root, actions):
            res = real(root, actions)
            if any(a[0] == "CLAUDE.md" for a in actions) and os.path.isdir(hooks) and not os.path.islink(hooks):
                os.rename(hooks, hooks + ".old")
                os.symlink(outside, hooks)
            return res
        with mock.patch.object(managed, "apply", swap):
            code, out, _ = self.cmd("apply")
        self.assertEqual(code, 1)
        self.assertIn("FAIL init.write: %s: exists and is not a directory\n" % hooks, out)
        self.assertEqual(os.listdir(outside), [])


class TestSurvivors(ti.More):
    """Round 2: a surviving mutant is a missing test. Each test names the mutant ids (ch/4d1-mutants-5-table.py) it kills."""

    def only_differs(self, expected_line, **cfg_extra):
        """An initialised repository (config as ``init_config`` plus ``cfg_extra``); plan and apply refuse with exactly
        ``expected_line``, writing nothing (D-Q4 (b))."""
        self.init_config(**cfg_extra)
        before = snapshot(self.root)
        for sub in ("plan", "apply"):
            code, out, _ = self.cmd(sub)
            self.assertEqual((code, out), (1, "FAIL init.answers: %s\n" % expected_line), sub)
            self.assertEqual(snapshot(self.root), before, sub)

    # --- D-Q4 (b): each of the five config keys, one test each (members of _config_differences) ------------------
    def test_initialised_merge_mode_must_match(self):  # D-Q4 (b); kills s-a14
        self.only_differs('merge_mode: differs from the config (answer "host", config "controller")',
                          merge={"mode": "controller"})

    def test_initialised_base_branch_must_match(self):  # D-Q4 (b); kills s-a15
        self.only_differs('base_branch: differs from the config (answer "main", config "develop")',
                          base_branch="develop")

    def test_initialised_tier_value_must_match(self):  # D-Q4 (b); kills s-a16
        self.only_differs('models.tiers.tier2: differs from the config (answer "sonnet", config "mine")',
                          models={"tiers": {"tier2": "mine"}})

    def test_initialised_tier_absent_from_config_differs(self):  # D-Q4 (b); kills s-a16
        self.init_config()
        a = answers(models={"tiers": {"tier1": "haiku", "tier2": "sonnet", "tier3": "opus", "tier4": "x"}})
        self.put_answers(a)
        code, out, _ = self.run_init("plan", "--root", self.root, "--answers", self.ans)
        self.assertEqual((code, out), (1, 'FAIL init.answers: models.tiers.tier4: differs from the config '
                                          '(answer "x", config null)\n'))

    def test_initialised_equal_answers_pass(self):  # D-Q4 (b) "equal values pass": the other branch of every key
        self.init_config(merge={"mode": "controller"}, base_branch="develop", models={"tiers": {"tier2": "mine"}})
        a = answers(merge_mode="controller", base_branch="develop",
                    models={"tiers": {"tier1": "haiku", "tier2": "mine", "tier3": "opus"}})
        self.put_answers(a)
        self.assertEqual(self.run_init("plan", "--root", self.root, "--answers", self.ans)[0], 0)

    # --- D-Q5 (a), changed by Q-CFG33-2 (i) (FR1-c 2a2-b): a block present at this version with another body is refused ------
    def test_block_same_version_other_body_is_refused(self):  # D-Q5 (a), Q-CFG33-2 (i); test_init_doctor_b R3 is the matrix cell
        self.assertEqual(self.cmd("apply")[0], 0)
        self.write("CLAUDE.md", self.read("CLAUDE.md").replace("- Plans:", "- My plans:"))
        before = snapshot(self.root)
        want = ("FAIL init.conflict: CLAUDE.md (managed block): stale; run /strict-delivery:upgrade; "
                "doctor refuses this repository state (doctor.claude-block)\n")
        for sub in ("plan", "apply"):  # one line and exit 1 on both, nothing written, no note beside it
            self.assertEqual(self.cmd(sub)[:2], (1, want), sub)
            self.assertEqual(snapshot(self.root), before, sub)
        self.assertIn("- My plans:", self.read("CLAUDE.md"))

    def test_gitignore_block_same_version_other_body_is_refused(self):  # D-Q5 (a), Q-CFG33-2 (i); R3
        self.assertEqual(self.cmd("apply")[0], 0)
        self.write(".gitignore", self.read(".gitignore").replace("/in-force.md", "/mine.md"))
        before = snapshot(self.root)
        want = ("FAIL init.conflict: .gitignore (managed block): stale; run /strict-delivery:upgrade; "
                "doctor refuses this repository state (doctor.gitignore-block)\n")
        for sub in ("plan", "apply"):
            self.assertEqual(self.cmd(sub)[:2], (1, want), sub)
            self.assertEqual(snapshot(self.root), before, sub)

    # --- CD13: the direct-call argument checks -------------------------------------------------------------------
    def test_load_answers_path_type_message(self):  # AF17; kills s-a33
        import pathlib
        for bad in (None, 5, b"x", pathlib.Path(self.ans), ti.S(self.ans)):
            with self.assertRaises(init.InitError) as cm:
                init.load_answers(bad)
            self.assertEqual((cm.exception.ident, cm.exception.reason), ("init.answers", "path: must be a string"),
                             repr(bad))

    def test_plan_init_schema_error_is_init_input(self):  # PL5 (SchemaError while loading init-answers.yml); kills s-a8
        from gates.lib import schema
        with mock.patch.object(schema, "load_schema", side_effect=schema.SchemaError("boom")):
            with self.assertRaises(init.InitError) as cm:
                init.plan_init(self.root, answers())
        self.assertEqual((cm.exception.ident, cm.exception.reason), ("init.input", "boom"))

    # --- AP4, CD18: a hook written before a later write fails stays and is listed ------------------------------------
    def test_written_lists_hook_written_before_failure(self):  # AP4, CD18; kills s-g2, s-x7
        hooks = os.path.join(self.root, ".git", "hooks")
        real = githooks._write

        def second_fails(path, text):
            if path.endswith("pre-push"):
                raise OSError(28, "No space left on device")
            return real(path, text)
        with mock.patch.object(githooks, "_write", second_fails):
            code, out, _ = self.cmd("apply")
        dirs = ", ".join(".strict-delivery/%s/" % d for d in ("state", "state/decisions", "state/findings", "state/claims",
                                                              "state/plans", "state/programs", "playbooks"))
        self.assertEqual(out, "FAIL init.write: %s: cannot write (No space left on device)\n"
                              "written: .strict-delivery/config.yml, %s, CLAUDE.md, .gitignore, .claude/settings.json, "
                              ".strict-delivery/context.yml, %s\n"
                              % (os.path.join(hooks, "pre-push"), dirs, os.path.join(hooks, "pre-commit")))
        self.assertEqual(code, 1)
        self.assertTrue(os.path.exists(os.path.join(hooks, "pre-commit")))
        self.assertFalse(os.path.exists(os.path.join(hooks, "pre-push")))


class TestContextYml(ti.More):
    """Amendment C (plan :5102, owner answer Q-RC13-1): init writes the default .strict-delivery/context.yml. The
    expected text is hand-written above: origin/main's entries except the four ``playbook/review.md`` entries."""

    def ctx_path(self):
        return os.path.join(self.root, CTX)

    # --- the template pin -------------------------------------------------------------------------------------
    def test_template_is_the_expected_text(self):  # Q-RC13-1 (Note C-3)
        from gates.lib import templates
        with open(os.path.join(REPO, "templates", "context.yml"), "rb") as fh:
            self.assertEqual(fh.read().decode("utf-8"), CONTEXT_YML)
        self.assertEqual(templates.render("context.yml", {}), CONTEXT_YML)
        self.assertNotIn("playbook/review.md", CONTEXT_YML)
        self.assertEqual(CONTEXT_YML.count("{brief}"), 4)

    # --- CX1: a fresh repository -------------------------------------------------------------------------------
    def test_cx1_plan_lists_an_add(self):  # CX1; kills s-x1, s-x4
        before = snapshot(self.root)
        plan = init.plan_init(self.root, answers())
        adds = [w for w in plan.writes if w.path == CTX]
        self.assertEqual([(w.kind, w.text) for w in adds], [("file", CONTEXT_YML)])
        code, out, _ = self.cmd("plan")
        self.assertEqual(code, 0)
        self.assertIn("--- a/%s\n+++ b/%s\n@@ -0,0 +1,%d @@\n" % (CTX, CTX, CONTEXT_YML.count("\n")), out)
        self.assertIn("".join("+%s\n" % l for l in CONTEXT_YML.split("\n")[:-1]), out)
        self.assertEqual(snapshot(self.root), before)

    def test_cx1_apply_writes_the_default(self):  # CX1; kills s-x1, s-x4, s-x6
        code, out, _ = self.cmd("apply")
        self.assertEqual(code, 0, out)
        self.assertEqual(self.read(CTX), CONTEXT_YML)
        self.assertIn("?? %s\n" % CTX, out)
        self.assertEqual(os.lstat(self.ctx_path()).st_mode & 0o777, 0o666 & ~umask())

    def test_cx1_written_file_passes_check_schema(self):  # CX1: check schema, kind context
        # ``context`` is in no producer list yet (it joins with block 5, plan :5102), so ``check schema`` does not look
        # at the kind on this head; the test makes it produced, as it will be, and shows the gate then looks.
        from gates import gate_schema
        from gates.lib import schema
        with mock.patch.object(schema, "produced_kinds", return_value=schema.produced_kinds() | {"context"}):
            self.assertEqual(self.cmd("apply")[0], 0)
            os.unlink(self.ctx_path())  # the fixture's own file: the gate must then name it missing
            missing = gate_schema.check(["--root", self.root])
            self.assertIn(("FAIL", "schema.context." + CTX), [(l.status, l.id) for l in missing.lines])
            self.assertEqual(self.cmd("apply")[0], 0)
            res = gate_schema.check(["--root", self.root])
        self.assertIn(("PASS", "schema.context"), [(l.status, l.id) for l in res.lines])
        self.assertEqual([l for l in res.lines if l.status == "FAIL"], [])

    def test_cx1_configured_path_is_used(self):  # CX1 with paths.context set (config.py:30 key); kills s-x5
        self.init_config(paths={"context": "ctx/context.yml"})
        code, out, _ = self.cmd("apply")
        self.assertEqual(code, 0, out)
        self.assertEqual(self.read("ctx/context.yml"), CONTEXT_YML)
        self.assertFalse(os.path.exists(self.ctx_path()))

    # --- CX2: present ------------------------------------------------------------------------------------------
    def test_cx2_present_and_equal_is_no_change(self):  # CX2 equal; kills s-x2
        self.assertEqual(self.cmd("apply")[0], 0)
        before = snapshot(self.root)
        self.assertEqual(self.cmd("plan")[:2], (0, "no changes\n"))
        code, out, _ = self.cmd("apply")
        self.assertEqual(code, 0)
        self.assertTrue(out.startswith("no changes\n"), out)  # apply then prints the git status
        self.assertEqual(snapshot(self.root), before)
        self.assertEqual(self.read(CTX), CONTEXT_YML)

    def test_cx2_present_and_different_is_left_alone(self):  # CX2 different (no-overwrite rule); kills s-x2
        mine = "schema: context/1\nevery: []\n"
        self.write(CTX, mine)
        plan = init.plan_init(self.root, answers())
        self.assertEqual((plan.conflicts, [w.path for w in plan.writes if w.path == CTX]), ([], []))
        code, out, _ = self.cmd("plan")
        self.assertEqual(code, 0)
        self.assertNotIn(CTX, out)
        code, out, _ = self.cmd("apply")
        self.assertEqual(code, 0, out)
        self.assertEqual(self.read(CTX), mine)
        self.assertTrue(os.path.exists(os.path.join(self.root, "CLAUDE.md")))  # the other pieces are still written
        self.assertEqual(self.cmd("plan")[:2], (0, "no changes\n"))

    def conflict(self, setup, text, sub_list=("plan", "apply")):
        setup()
        before = snapshot(self.root)
        for sub in sub_list:
            code, out, _ = helpers.within(lambda: self.cmd(sub))
            self.assertEqual(code, 1, (sub, out))
            self.assertIn("FAIL init.conflict: %s: %s\n" % (CTX, text), out)
            self.assertEqual(snapshot(self.root), before, sub)
        self.assertFalse(os.path.exists(os.path.join(self.root, "CLAUDE.md")))

    def test_cx2_malformed_non_utf8_is_a_conflict(self):  # CX2 malformed; H6; kills s-x3
        self.conflict(lambda: self.write(CTX, b"schema: context/1\n\xff\xfe", mode="wb"),
                      "exists and is not framework-managed")

    def test_cx2_symlink_is_a_conflict(self):  # CX2 symlink, H1; kills s-x3
        def setup():
            os.makedirs(os.path.dirname(self.ctx_path()))
            os.symlink(os.path.join(self.root, "README.md"), self.ctx_path())
        self.conflict(setup, "is a symlink")

    def test_cx2_dangling_symlink_is_a_conflict(self):  # CX2 symlink (dangling), H1; kills s-x3
        def setup():
            os.makedirs(os.path.dirname(self.ctx_path()))
            os.symlink(os.path.join(self.tmp, "nowhere"), self.ctx_path())
        self.conflict(setup, "is a symlink")

    def test_cx2_directory_is_a_conflict(self):  # CX2 directory, H2; kills s-x3
        self.conflict(lambda: os.makedirs(self.ctx_path()), "exists and is not framework-managed")

    def test_cx2_fifo_is_a_conflict(self):  # CX2 FIFO, H3; kills s-x3
        def setup():
            os.makedirs(os.path.dirname(self.ctx_path()))
            os.mkfifo(self.ctx_path())
        self.conflict(setup, "exists and is not framework-managed")

    def test_cx2_parent_link_is_a_conflict(self):  # H4: .strict-delivery is a symlink to a directory
        outside = os.path.join(self.tmp, "outside")
        os.mkdir(outside)
        os.symlink(outside, os.path.join(self.root, ".strict-delivery"))
        before = snapshot(self.root)
        for sub in ("plan", "apply"):
            code, out, _ = self.cmd(sub)
            self.assertEqual(code, 1, sub)
            self.assertIn("FAIL init.conflict: %s: parent .strict-delivery is not a directory\n" % CTX, out)
            self.assertEqual(snapshot(self.root), before, sub)
        self.assertEqual(os.listdir(outside), [])

    def test_cx2_unreadable_is_init_input(self):  # H6: mode 0 (as BK8 for CLAUDE.md)
        p = self.write(CTX, "x: y\n")
        os.chmod(p, 0)
        self.addCleanup(os.chmod, p, 0o644)
        code, out, _ = self.cmd("plan")
        self.assertEqual((code, out), (1, "FAIL init.input: %s: cannot read (Permission denied)\n" % CTX))

    def test_cx_write_failure_names_the_path(self):  # AP4: the context write fails after the others; kills s-x6
        real = managed._write

        def fail_ctx(root, path, text):
            if path == CTX:
                raise OSError(28, "No space left on device")
            return real(root, path, text)
        with mock.patch.object(managed, "_write", fail_ctx):
            code, out, _ = self.cmd("apply", git_hooks=False)
        self.assertEqual(code, 1)
        self.assertIn("FAIL init.write: %s: cannot write (No space left on device)\nwritten: " % CTX, out)
        self.assertIn("CLAUDE.md, .gitignore, .claude/settings.json\n", out)


class TestReview2(ti.More):
    """Fix round 3 (review 2): R2-1 (H5, ``paths.context`` against every other path init plans), R2-2 (H4 swaps of the
    context file), R2-3 (AP3 up-front recheck). Mutant ids: ch/4d1-mutants-6-table.py."""

    def overlap(self, ctx, expect, ci=False, **paths):
        """``plan`` and ``apply`` print exactly the one conflict ``expect`` and leave the tree as it was."""
        # the config is written at the fake plugin's version (0.1.0, below): otherwise init's plan adds the doctor.version
        # conflict (framework_version differs from the plugin), which tests/test_init.py test_ci_workflow_states pins once
        self.init_config(framework_version="0.1.0", paths=dict(paths, context=ctx))
        before = snapshot(self.root)
        fw = self.make_fw("tagged", version="0.1.0")
        for sub in ("plan", "apply"):
            with mock.patch.object(plugin, "framework_dir", return_value=fw), \
                    mock.patch.object(init.gitinfo, "head_sha", side_effect=init.GitNotFound("no git")):
                code, out, _ = helpers.within(lambda: self.cmd(sub, ci=ci))
            self.assertEqual((code, out), (1, "FAIL init.conflict: %s\n" % expect), (ctx, sub))
            self.assertEqual(snapshot(self.root), before, (ctx, sub))

    # --- R2-1: equal to a state directory (STATE_KEYS), to the state parent, to an ancestor directory ------------
    # Decision (controller, owner delegation 2026-11-09): equal to or inside a state directory is one conflict line
    # ``<ctx>: inside the state directory <dir>``.
    def test_ctx_equals_state_decisions(self):  # H5; kills r-i1
        d = ".strict-delivery/state/decisions"
        self.overlap(d, INSIDE % (d, d))

    def test_ctx_equals_state_findings(self):  # H5; kills r-i1
        d = ".strict-delivery/state/findings"
        self.overlap(d, INSIDE % (d, d))

    def test_ctx_equals_state_claims(self):  # H5; kills r-i1
        d = ".strict-delivery/state/claims"
        self.overlap(d, INSIDE % (d, d))

    def test_ctx_equals_state_plans(self):  # H5; kills r-i1
        d = ".strict-delivery/state/plans"
        self.overlap(d, INSIDE % (d, d))

    def test_ctx_equals_state_programs(self):  # H5; kills r-i1
        d = ".strict-delivery/state/programs"
        self.overlap(d, INSIDE % (d, d))

    def test_ctx_equals_playbooks(self):  # H5; kills r-i1
        d = ".strict-delivery/playbooks"
        self.overlap(d, INSIDE % (d, d))

    def test_ctx_equals_state_parent(self):  # H5; kills r-i2
        d = ".strict-delivery/state"
        self.overlap(d, INSIDE % (d, d))

    def test_ctx_inside_state_decisions(self):  # H5; kills r-i1, r-i3
        d = ".strict-delivery/state/decisions"
        self.overlap(d + "/ctx.yml", INSIDE % (d + "/ctx.yml", d))

    def test_ctx_inside_state_findings(self):  # H5; kills r-i1, r-i3
        d = ".strict-delivery/state/findings"
        self.overlap(d + "/ctx.yml", INSIDE % (d + "/ctx.yml", d))

    def test_ctx_inside_state_claims(self):  # H5; kills r-i1, r-i3
        d = ".strict-delivery/state/claims"
        self.overlap(d + "/ctx.yml", INSIDE % (d + "/ctx.yml", d))

    def test_ctx_inside_state_plans(self):  # H5; kills r-i1, r-i3
        d = ".strict-delivery/state/plans"
        self.overlap(d + "/ctx.yml", INSIDE % (d + "/ctx.yml", d))

    def test_ctx_inside_state_programs(self):  # H5; kills r-i1, r-i3
        d = ".strict-delivery/state/programs"
        self.overlap(d + "/ctx.yml", INSIDE % (d + "/ctx.yml", d))

    def test_ctx_inside_playbooks(self):  # H5; kills r-i1, r-i3
        d = ".strict-delivery/playbooks"
        self.overlap(d + "/ctx.yml", INSIDE % (d + "/ctx.yml", d))

    def test_ctx_inside_state_parent(self):  # H5; kills r-i2, r-i3
        d = ".strict-delivery/state"
        self.overlap(d + "/ctx.yml", INSIDE % (d + "/ctx.yml", d))

    def test_ctx_deep_inside_state_dir(self):  # H5; kills r-i3 (two levels down)
        d = ".strict-delivery/state/claims"
        self.overlap(d + "/a/b.yml", INSIDE % (d + "/a/b.yml", d))

    def test_ctx_sibling_of_state_dir_name_passes(self):  # H5; kills r-i3 (a name that only shares the prefix)
        self.init_config(paths={"context": ".strict-delivery/state-x.yml"})
        self.assertEqual(self.cmd("plan")[0], 0)

    def test_ctx_equals_strict_delivery_dir(self):  # H5; kills r-o2
        d = ".strict-delivery"
        self.overlap(d, SAME % d)

    def test_ctx_equals_claude_dir(self):  # H5; kills r-o2
        self.overlap(".claude", SAME % ".claude")

    def test_ctx_equals_github_dir(self):  # H5; kills r-o2 (ci true)
        self.overlap(".github", SAME % ".github", ci=True)

    def test_ctx_equals_github_workflows_dir(self):  # H5; kills r-o2 (ci true)
        self.overlap(".github/workflows", SAME % ".github/workflows", ci=True)

    def test_ctx_equals_configured_state_dir(self):  # H5; kills r-i1 (a configured, not a default, directory)
        self.overlap("rec/dec", INSIDE % ("rec/dec", "rec/dec"), decisions="rec/dec")

    def test_ctx_inside_configured_state_dir(self):  # H5; kills r-i1 (a configured directory)
        self.overlap("rec/dec/c.yml", INSIDE % ("rec/dec/c.yml", "rec/dec"), decisions="rec/dec")

    def test_ctx_inside_configured_state_parent(self):  # H5; kills r-i2 (paths.state configured)
        self.overlap("st/c.yml", INSIDE % ("st/c.yml", "st"), state="st")

    # --- R2-1: equal to, or below, a planned file --------------------------------------------------------------
    def test_ctx_equals_claude_md(self):  # H5; kills r-o1, r-o9
        self.overlap("CLAUDE.md", SAME % "CLAUDE.md")

    def test_ctx_equals_claude_md_present(self):  # H5; kills r-o1, r-o9 (the file exists with the block: no write is planned)
        self.assertEqual(self.cmd("apply", git_hooks=False)[0], 0)
        self.init_config(paths={"context": "CLAUDE.md"})
        before = snapshot(self.root)
        for sub in ("plan", "apply"):
            code, out, _ = self.cmd(sub, git_hooks=False)
            self.assertEqual((code, out), (1, "FAIL init.conflict: %s\n" % (SAME % "CLAUDE.md")), sub)
            self.assertEqual(snapshot(self.root), before, sub)

    def test_ctx_below_claude_md(self):  # H5; kills r-o4
        self.overlap("CLAUDE.md/x.yml", PARENT % ("CLAUDE.md/x.yml", "CLAUDE.md"))

    def test_ctx_equals_gitignore(self):  # H5; kills r-o1, r-o9
        self.overlap(".gitignore", SAME % ".gitignore")

    def test_ctx_below_gitignore(self):  # H5; kills r-o4
        self.overlap(".gitignore/x.yml", PARENT % (".gitignore/x.yml", ".gitignore"))

    def test_ctx_equals_settings(self):  # H5; kills r-o1, r-o9
        self.overlap(".claude/settings.json", SAME % ".claude/settings.json")

    def test_ctx_below_settings(self):  # H5; kills r-o4
        self.overlap(".claude/settings.json/x.yml", PARENT % (".claude/settings.json/x.yml", ".claude/settings.json"))

    def test_ctx_equals_ci_workflow(self):  # H5; kills r-o1, r-o9 (ci true)
        p = ".github/workflows/strict-delivery.yml"
        self.overlap(p, SAME % p, ci=True)

    def test_ctx_below_ci_workflow(self):  # H5; kills r-o4 (ci true)
        p = ".github/workflows/strict-delivery.yml"
        self.overlap(p + "/x.yml", PARENT % (p + "/x.yml", p), ci=True)

    def test_ctx_equals_config(self):  # H5; kills r-o1, r-o9
        p = ".strict-delivery/config.yml"
        self.overlap(p, SAME % p)

    def test_ctx_below_config(self):  # H5; kills r-o4
        p = ".strict-delivery/config.yml"
        self.overlap(p + "/x.yml", PARENT % (p + "/x.yml", p))

    # --- R2-1: the reverse nesting, a state directory below paths.context -----------------------------------------
    def test_state_dir_below_ctx(self):  # H5; kills r-o2 (the ancestors of a state directory)
        self.overlap("rec", SAME % "rec", decisions="rec/dec")

    def test_state_dir_below_ctx_other_key(self):  # H5; kills r-o2 (a key other than the first)
        self.overlap("rec", SAME % "rec", playbooks="rec/pb")

    def test_state_dir_deep_below_ctx(self):  # H5; kills r-o2 (two levels below)
        self.overlap("rec/a", SAME % "rec/a", claims="rec/a/b/c")

    # --- R2-1: a ``paths.context`` that overlaps nothing is still accepted ----------------------------------------
    def test_ctx_unrelated_paths_pass(self):  # H5: the default and siblings of planned paths
        for ctx in (".strict-delivery/context.yml", ".strict-delivery/statex.yml", "ctx/context.yml",
                    ".github/ctx.yml", ".claude/ctx.yml"):
            self.init_config(paths={"context": ctx})
            code, out, _ = self.cmd("plan")
            self.assertEqual(code, 0, (ctx, out))

    # --- R2-2: H4 swap after plan; each member passes on the parent commit and is killed by r-s1 or r-s2 --------
    def swap_after(self, trigger_path, swap):
        """Run ``apply``; ``swap`` runs once, right after the write of ``trigger_path``."""
        real = managed.apply

        def wrapper(root, actions):
            res = real(root, actions)
            if any(a[0] == trigger_path for a in actions):
                swap(root)
            return res
        with mock.patch.object(managed, "apply", wrapper):
            return self.cmd("apply", git_hooks=False)

    def test_ctx_file_swapped_to_symlink_after_plan(self):  # H4, H1; kills r-s1
        outside = os.path.join(self.tmp, "outside.yml")
        code, out, _ = self.swap_after(".claude/settings.json", lambda r: os.symlink(outside, os.path.join(r, CTX)))
        self.assertEqual(code, 1)
        self.assertIn("FAIL init.write: apply refused: %s: is a symlink\n" % CTX, out)
        self.assertFalse(os.path.exists(outside))

    def test_ctx_file_swapped_to_directory_after_plan(self):  # H4, H2; kills r-s1
        code, out, _ = self.swap_after(".claude/settings.json", lambda r: os.mkdir(os.path.join(r, CTX)))
        self.assertEqual(code, 1)
        self.assertIn("FAIL init.write: apply refused: %s: exists and is not framework-managed\n" % CTX, out)
        self.assertEqual(os.listdir(os.path.join(self.root, CTX)), [])

    def test_ctx_file_swapped_to_fifo_after_plan(self):  # H4, H3; kills r-s1
        code, out, _ = self.swap_after(".claude/settings.json", lambda r: os.mkfifo(os.path.join(r, CTX)))
        self.assertEqual(code, 1)
        self.assertIn("FAIL init.write: apply refused: %s: exists and is not framework-managed\n" % CTX, out)
        self.assertTrue(stat.S_ISFIFO(os.lstat(os.path.join(self.root, CTX)).st_mode))

    def test_ctx_parent_swapped_to_symlink_after_plan(self):  # H4; kills r-s1
        outside = os.path.join(self.tmp, "outside-sd")
        os.mkdir(outside)

        def swap(r):
            os.rename(os.path.join(r, ".strict-delivery"), os.path.join(r, ".strict-delivery.old"))
            os.symlink(outside, os.path.join(r, ".strict-delivery"))
        code, out, _ = self.swap_after(".claude/settings.json", swap)
        self.assertEqual(code, 1)
        self.assertIn("FAIL init.write: apply refused: %s: parent .strict-delivery is not a directory\n" % CTX, out)
        self.assertEqual(os.listdir(outside), [])

    def test_state_dir_swapped_to_file_after_plan(self):  # H4 (the non-directory branch of the recheck); kills r-s2
        def swap(r):
            with open(os.path.join(r, ".strict-delivery", "state"), "w", encoding="utf-8") as fh:
                fh.write("x")
        code, out, _ = self.swap_after(".strict-delivery/config.yml", swap)
        self.assertEqual(code, 1)
        self.assertIn("FAIL init.write: .strict-delivery/state: exists and is not a directory\n", out)
        self.assertEqual(self.read(".strict-delivery/state"), "x")
        self.assertFalse(os.path.exists(os.path.join(self.root, "CLAUDE.md")))

    # --- R2-3: AP3, the group (CLAUDE.md, .gitignore) is checked before the first write, and again before each ----
    def swapped_after_build(self, name):
        outside = os.path.join(self.tmp, "outside.txt")
        real_build = init._build
        snap = []

        def build(root, answers):
            res = real_build(root, answers)
            os.symlink(outside, os.path.join(root, name))  # after the plan, before the first write
            snap.append(snapshot(root))
            return res
        with mock.patch.object(init, "_build", build):
            code, out, _ = self.cmd("apply")
        self.assertEqual((code, out), (1, "FAIL init.write: apply refused: %s: is a symlink\nwritten: \n" % name))
        self.assertEqual(snapshot(self.root), snap[0])
        self.assertFalse(os.path.exists(os.path.join(self.root, ".strict-delivery")))
        self.assertFalse(os.path.exists(outside))

    def test_gitignore_swapped_after_plan_nothing_is_written(self):  # AP3; red on the parent, kills r-a1
        self.swapped_after_build(".gitignore")
        self.assertFalse(os.path.exists(os.path.join(self.root, "CLAUDE.md")))

    def test_claude_md_swapped_after_plan_nothing_is_written(self):  # AP3; red on the parent, kills r-a1 (the other action)
        self.swapped_after_build("CLAUDE.md")
        self.assertFalse(os.path.exists(os.path.join(self.root, ".gitignore")))

    def test_gitignore_swapped_between_the_two_writes_is_refused(self):  # AP3; kills r-s1
        outside = os.path.join(self.tmp, "outside.txt")
        code, out, _ = self.swap_after("CLAUDE.md", lambda r: os.symlink(outside, os.path.join(r, ".gitignore")))
        self.assertEqual(code, 1)
        self.assertIn("FAIL init.write: apply refused: .gitignore: is a symlink\nwritten: ", out)
        self.assertTrue(out.rstrip("\n").endswith("CLAUDE.md"), out)
        self.assertFalse(os.path.exists(outside))


class TestReview3(ti.More):
    """Fix round 4 (review 3): R3-1 (F-20261125-ninr, the hook files init plans are planned files for H5), R3-2
    (F-20261125-4fji, the ``/`` boundary: a sibling name is accepted), R3-3 (F-20261125-5x5w, the H5 compare under
    one explicit ASCII map of ``A``-``Z`` to ``a``-``z``, Note H-1). Mutant ids: ch/4d1-mutants-7-table.py (t7-*)."""

    overlap = TestReview2.overlap

    def refused_at(self, root, ctx, lines, **paths):
        """``plan`` and ``apply`` on ``root`` print exactly the conflict ``lines`` and change nothing in ``root`` or in
        the main repository ``self.root`` (which holds the common git directory)."""
        rec = {"schema": "config/2", "framework_version": "0.0.0", "profile": "standard",
               "commands": answers()["commands"], "paths": dict(paths, context=ctx)}
        helpers.write_record(root, ".strict-delivery/config.yml", rec)
        before = (snapshot(root), snapshot(self.root))
        for sub in ("plan", "apply"):
            code, out, _ = self.cmd(sub, root=root)
            self.assertEqual((code, out), (1, "".join("FAIL init.conflict: %s\n" % l for l in lines)), (ctx, sub))
            self.assertEqual((snapshot(root), snapshot(self.root)), before, (ctx, sub))

    def accepted_ctx(self, ctx, ci=False):
        """``plan`` exits 0 and ``apply`` exits 0 and writes the default context file at ``ctx``."""
        self.init_config(paths={"context": ctx}, framework_version="0.1.0")  # class (ii): the fake framework below is 0.1.0
        fw = self.make_fw("tagged", version="0.1.0")
        for sub in ("plan", "apply"):
            with mock.patch.object(plugin, "framework_dir", return_value=fw), \
                    mock.patch.object(init.gitinfo, "head_sha", side_effect=init.GitNotFound("no git")):
                code, out, _ = helpers.within(lambda: self.cmd(sub, ci=ci))
            self.assertEqual(code, 0, (ctx, sub, out))
        self.assertEqual(self.read(ctx), CONTEXT_YML)

    def hide_hooks_dir(self):
        os.rename(os.path.join(self.root, ".git", "hooks"), os.path.join(self.root, ".git", "hooks.old"))

    # --- R3-1 (ninr): equal to, or below, a hook file init plans (default .git/hooks) ------------------------------
    def test_ctx_equals_pre_commit_hook(self):  # H5; red on the parent; kills t7-h1, t7-h2
        self.overlap(".git/hooks/pre-commit", SAME % ".git/hooks/pre-commit")

    def test_ctx_equals_pre_push_hook(self):  # H5; red on the parent; kills t7-h1, t7-h2
        self.overlap(".git/hooks/pre-push", SAME % ".git/hooks/pre-push")

    def test_ctx_below_pre_commit_hook(self):  # H5; red on the parent; kills t7-h1, t7-h4
        p = ".git/hooks/pre-commit"
        self.overlap(p + "/x", PARENT % (p + "/x", p))

    def test_ctx_below_pre_push_hook(self):  # H5; red on the parent; kills t7-h1, t7-h4
        p = ".git/hooks/pre-push"
        self.overlap(p + "/x", PARENT % (p + "/x", p))

    def test_ctx_equals_hook_hooks_dir_absent(self):  # H5; red on the parent; kills t7-h1, t7-h2
        self.hide_hooks_dir()
        self.overlap(".git/hooks/pre-commit", SAME % ".git/hooks/pre-commit")

    def test_ctx_below_hook_hooks_dir_absent(self):  # H5; red on the parent; kills t7-h1, t7-h4
        self.hide_hooks_dir()
        p = ".git/hooks/pre-push"
        self.overlap(p + "/x", PARENT % (p + "/x", p))

    def test_ctx_equals_absent_hooks_dir(self):  # H5 (the directory init creates); red on the parent; kills t7-h3
        self.hide_hooks_dir()
        self.overlap(".git/hooks", SAME % ".git/hooks")

    def test_ctx_equals_present_hooks_dir_keeps_existing_text(self):  # H5 pin (passes on the parent); kills t7-h5
        self.overlap(".git/hooks", NOT_MANAGED % ".git/hooks")

    def test_ctx_equals_git_dir_keeps_existing_text(self):  # H5 pin (passes on the parent); kills t7-h5
        self.overlap(".git", NOT_MANAGED % ".git")

    # --- R3-1: core.hooksPath (init installs no hook there: its conflict is the one line) --------------------------
    def test_ctx_equals_hook_in_hooks_path(self):  # H5 pin (passes on the parent)
        git(self.root, "config", "core.hooksPath", "hk")
        self.refused_at(self.root, "hk/pre-commit", [HOOKS_PATH % "hk"])

    def test_ctx_below_hook_in_hooks_path(self):  # H5 pin (passes on the parent)
        git(self.root, "config", "core.hooksPath", "hk")
        self.refused_at(self.root, "hk/pre-push/x", [HOOKS_PATH % "hk"])

    def test_ctx_equals_hooks_path_dir(self):  # H5 pin (passes on the parent); kills t7-h6
        git(self.root, "config", "core.hooksPath", "hk")
        self.refused_at(self.root, "hk", [HOOKS_PATH % "hk"])

    # --- R3-1: a linked worktree (hooks in the common git directory, outside its root) -----------------------------
    def test_ctx_hook_path_in_linked_worktree(self):  # H5 pin (passes on the parent): .git is a file there
        wt = os.path.join(self.tmp, "wt")
        git(self.root, "worktree", "add", "-q", "--detach", "--", wt)
        self.refused_at(wt, ".git/hooks/pre-commit", [PARENT % (".git/hooks/pre-commit", ".git")])

    # --- R3-1: a separate git directory inside the root (its hooks are below the root) ----------------------------
    def sep_repo(self):
        p = os.path.join(self.tmp, "sep")
        return self.repo("sep", flags=("--separate-git-dir", os.path.join(p, "gd")))

    def test_ctx_equals_hook_in_separate_git_dir(self):  # H5; red on the parent; kills t7-h1, t7-h2
        root = self.sep_repo()
        self.refused_at(root, "gd/hooks/pre-commit", [SAME % "gd/hooks/pre-commit"])

    def test_ctx_below_hook_in_separate_git_dir(self):  # H5; red on the parent; kills t7-h1, t7-h4
        root = self.sep_repo()
        self.refused_at(root, "gd/hooks/pre-push/x", [PARENT % ("gd/hooks/pre-push/x", "gd/hooks/pre-push")])

    # --- R3-2 (4fji): the ``/`` boundary; a name that only shares a planned file's prefix is accepted -------------
    def test_ctx_sibling_of_claude_md_passes(self):  # pin (passes on the parent); kills t7-b1
        self.accepted_ctx("CLAUDE.mdx")

    def test_ctx_sibling_of_gitignore_passes(self):  # pin (passes on the parent); kills t7-b1
        self.accepted_ctx(".gitignorex")

    def test_ctx_sibling_of_settings_passes(self):  # pin (passes on the parent); kills t7-b1
        self.accepted_ctx(".claude/settings.jsonx")

    def test_ctx_sibling_of_ci_workflow_passes(self):  # pin (passes on the parent); kills t7-b1 (ci true)
        self.accepted_ctx(".github/workflows/strict-delivery.ymlx", ci=True)

    def test_ctx_sibling_of_config_passes(self):  # pin (passes on the parent); kills t7-b1
        self.accepted_ctx(".strict-delivery/config.ymlx")

    def test_ctx_sibling_of_pre_commit_hook_passes(self):  # pin (passes on the parent); kills t7-b2
        self.accepted_ctx(".git/hooks/pre-commitx")

    def test_ctx_sibling_of_pre_push_hook_passes(self):  # pin (passes on the parent); kills t7-b2
        self.accepted_ctx(".git/hooks/pre-pushx")

    # --- R3-3 (5x5w, Note H-1): equal under the ASCII map to a planned file -----------------------------------------
    def test_ctx_folds_to_claude_md(self):  # H5; red on the parent; kills t7-f1, t7-f4
        self.overlap("claude.md", SAME % "claude.md")

    def test_ctx_folds_to_gitignore(self):  # H5; red on the parent; kills t7-f1, t7-f2
        self.overlap(".GITIGNORE", SAME % ".GITIGNORE")

    def test_ctx_folds_to_settings(self):  # H5; red on the parent; kills t7-f1, t7-f2
        self.overlap(".claude/Settings.json", SAME % ".claude/Settings.json")

    def test_ctx_folds_to_ci_workflow(self):  # H5; red on the parent; kills t7-f1, t7-f2 (ci true)
        p = ".github/workflows/STRICT-delivery.yml"
        self.overlap(p, SAME % p, ci=True)

    def test_ctx_folds_to_config(self):  # H5; red on the parent; kills t7-f1, t7-f2
        p = ".strict-delivery/Config.yml"
        self.overlap(p, SAME % p)

    def test_ctx_folds_to_pre_commit_hook(self):  # H5; red on the parent; kills t7-f1, t7-f8
        p = ".GIT/hooks/PRE-COMMIT"
        self.overlap(p, SAME % p)

    def test_ctx_folds_to_pre_push_hook(self):  # H5; red on the parent; kills t7-f1, t7-f8
        p = ".git/hooks/Pre-Push"
        self.overlap(p, SAME % p)

    def test_ctx_folds_to_ancestor_dir(self):  # H5; red on the parent; kills t7-f1, t7-f2
        self.overlap(".CLAUDE", SAME % ".CLAUDE")

    # --- R3-3: equal under the map to each state directory and to the state parent -----------------------------------
    def test_ctx_folds_to_state_decisions(self):  # H5; red on the parent; kills t7-f1, t7-f2
        self.overlap(".strict-delivery/state/DECISIONS",
                     INSIDE % (".strict-delivery/state/DECISIONS", ".strict-delivery/state/decisions"))

    def test_ctx_folds_to_state_findings(self):  # H5; red on the parent; kills t7-f1, t7-f2
        self.overlap(".strict-delivery/state/Findings",
                     INSIDE % (".strict-delivery/state/Findings", ".strict-delivery/state/findings"))

    def test_ctx_folds_to_state_claims(self):  # H5; red on the parent; kills t7-f1, t7-f2
        self.overlap(".strict-delivery/state/CLAIMS",
                     INSIDE % (".strict-delivery/state/CLAIMS", ".strict-delivery/state/claims"))

    def test_ctx_folds_to_state_plans(self):  # H5; red on the parent; kills t7-f1, t7-f2
        self.overlap(".strict-delivery/state/Plans",
                     INSIDE % (".strict-delivery/state/Plans", ".strict-delivery/state/plans"))

    def test_ctx_folds_to_state_programs(self):  # H5; red on the parent; kills t7-f1, t7-f2
        self.overlap(".strict-delivery/state/PROGRAMS",
                     INSIDE % (".strict-delivery/state/PROGRAMS", ".strict-delivery/state/programs"))

    def test_ctx_folds_to_playbooks(self):  # H5; red on the parent; kills t7-f1, t7-f2
        self.overlap(".strict-delivery/PLAYBOOKS", INSIDE % (".strict-delivery/PLAYBOOKS", ".strict-delivery/playbooks"))

    def test_ctx_folds_to_state_parent(self):  # H5; red on the parent; kills t7-f1, t7-f2
        self.overlap(".strict-delivery/STATE", INSIDE % (".strict-delivery/STATE", ".strict-delivery/state"))

    # --- R3-3: nested under the map; the configured side in upper case -----------------------------------------------
    def test_ctx_folds_below_claude_md(self):  # H5; red on the parent; kills t7-f1, t7-f7
        self.overlap("Claude.md/x.yml", PARENT % ("Claude.md/x.yml", "CLAUDE.md"))

    def test_ctx_folds_inside_state_dir(self):  # H5; red on the parent; kills t7-f1, t7-f2
        p = ".strict-delivery/STATE/decisions/c.yml"
        self.overlap(p, INSIDE % (p, ".strict-delivery/state/decisions"))

    def test_configured_state_dir_folds_to_ctx(self):  # H5; red on the parent; kills t7-f3, t7-f6
        self.overlap("rec/dec/c.yml", INSIDE % ("rec/dec/c.yml", "Rec/Dec"), decisions="Rec/Dec")

    def test_configured_state_dir_ancestor_folds_to_ctx(self):  # H5; red on the parent; kills t7-f3
        self.overlap("rec", SAME % "rec", decisions="Rec/Dec")

    def test_configured_state_parent_folds_to_ctx(self):  # H5; red on the parent; kills t7-f5
        self.overlap("rec", INSIDE % ("rec", "Rec"), state="Rec")

    def test_ctx_inside_two_state_dirs_equal_under_the_map(self):  # H5; the first configured spelling; kills t7-f13
        self.overlap("rec/x/c.yml", INSIDE % ("rec/x/c.yml", "Rec/X"), claims="Rec/X", plan_state="rec/x")

    # --- R3-3: the hook side in upper case (a separate git directory named GD inside the root) ----------------------
    def sep_repo_upper(self):
        p = os.path.join(self.tmp, "sepu")
        return self.repo("sepu", flags=("--separate-git-dir", os.path.join(p, "GD")))

    def test_ctx_folds_to_hook_in_upper_case_git_dir(self):  # H5; red on the parent; kills t7-f1, t7-f9
        root = self.sep_repo_upper()
        self.refused_at(root, "gd/hooks/pre-commit", [SAME % "gd/hooks/pre-commit"])

    def test_ctx_folds_below_hook_in_upper_case_git_dir(self):  # H5; red on the parent; kills t7-f9, t7-f11
        root = self.sep_repo_upper()
        self.refused_at(root, "gd/hooks/pre-push/x", [PARENT % ("gd/hooks/pre-push/x", "GD/hooks/pre-push")])

    def test_ctx_folds_to_absent_hooks_dir_in_upper_case_git_dir(self):  # H5; red on the parent; kills t7-f10
        root = self.sep_repo_upper()
        os.rename(os.path.join(root, "GD", "hooks"), os.path.join(root, "GD", "hooks.old"))
        self.refused_at(root, "gd/hooks", [SAME % "gd/hooks"])

    # --- R3-3: what the map leaves apart, and what never reaches it -------------------------------------------------
    def test_ctx_differing_after_fold_passes(self):  # control (passes on the parent); kills t7-f12
        self.accepted_ctx("Claude.mdx")

    def test_ctx_nfd_refused_before_the_compare(self):  # Note H-1: non-ASCII never reaches the compare; pin
        # an NFD-spelled context against an NFC state directory: both are non-ASCII, so neither reaches the compare; D1 lists
        # both (decisions, then context: the order of paths), exit 1, nothing written (F-20261206-dzkm, round 3: before it,
        # managed's init.input for the context was the only line; that line stays for a context that is the one non-ASCII
        # value: tests/test_init_key_pairs_ascii.py test_lone_non_ascii_context_and_lone_other_keys_are_unchanged)
        self.init_config(paths={"decisions": "réc", "context": "réc/c.yml"})
        before = snapshot(self.root)
        want = ("FAIL init.conflict: réc (paths.decisions): holds a character outside ASCII space to '~'; init compares "
                "configured paths under the ASCII case map only (Note H-1)\n"
                "FAIL init.conflict: réc/c.yml (paths.context): holds a character outside ASCII space to '~'; init "
                "compares configured paths under the ASCII case map only (Note H-1)\n")
        for sub in ("plan", "apply"):
            code, out, _ = self.cmd(sub)
            self.assertEqual((code, out), (1, want), sub)
            self.assertEqual(snapshot(self.root), before, sub)

    def test_ua7c0_path_refused_before_the_compare(self):  # PC1, VR4, VR5 (both interpreters); pin
        # U+A7C0 is not printable at Unicode 13 (print_table): config refuses it in every path the compare reads.
        for key in ("state",) + STATE_KEYS + ("context",):
            self.init_config(paths={key: "Ꟁ/c"})
            before = snapshot(self.root)
            for sub in ("plan", "apply"):
                code, out, _ = self.cmd(sub)
                self.assertEqual((code, out), (1, "FAIL init.config: .strict-delivery/config.yml: paths.%s: must be a "
                                                  "non-empty normalised repo-relative path of printable characters; "
                                                  "run /strict-delivery:doctor and /strict-delivery:upgrade\n" % key),
                                 (key, sub))
                self.assertEqual(snapshot(self.root), before, (key, sub))


class TestPairMatrix(ti.More):
    """Fix round 5 (F-20261125-jmqe, -fqg3, -38fh, -5bb3; owner answer Q-RC14-1 (a)): every cell of the H5 pair matrix
    holds the invariant: plan exit 0 implies apply exit 0 with every planned file written with its planned content and
    every planned directory made; plan exit not 0 implies apply exit not 0 and a byte-identical tree. Mutant ids:
    ch/4d1-mutants-8-table.py (t8-*)."""

    def layouts(self):
        fw = self.make_fw("tagged", version="0.1.0")
        out = {}
        for layout in ("missing", "installed", "nodir"):
            t = os.path.join(self.tmp, "layout-" + layout)
            os.mkdir(t)
            helpers.make_repo(t, {"schema": "config/2", "framework_version": "0.1.0", "profile": "standard",
                                  "commands": answers()["commands"]})
            # main's make_repo (tests/helpers.py, Rq-5-2) also commits a minimal context.yml; init never rewrites a
            # present file (CX2), so every layout drops it and every cell meets the default-write path (plan :5102);
            # test_present_context_file_is_never_planned is the present-file cell
            git(t, "rm", "-q", "--", MATRIX_DEFAULT_CTX)
            git(t, "commit", "-q", "-m", "no context.yml")
            os.makedirs(os.path.join(t, MATRIX_HOOKS), exist_ok=True)
            if layout == "installed":
                for n in ("pre-commit", "pre-push"):
                    githooks._write(os.path.join(t, MATRIX_HOOKS, n), githooks.shim(n, githooks.framework_dir()))
            elif layout == "nodir":
                os.rename(os.path.join(t, MATRIX_HOOKS), os.path.join(t, ".git", "hooks.old"))
            out[layout] = t
        ans = {}
        for ci in (False, True):
            ans[ci] = os.path.join(self.tmp, "answers-%s.yml" % ci)
            with open(ans[ci], "w", encoding="utf-8") as fh:
                fh.write(yamlsub.emit(answers(ci=ci)))
        return fw, out, ans

    def matrix_main(self, fw, ans, sub, root, ci):
        with mock.patch.object(plugin, "framework_dir", return_value=fw), \
                mock.patch.object(init.gitinfo, "head_sha", side_effect=init.GitNotFound("no git")):
            return self.run_init(sub, "--root", root, "--answers", ans[ci])[:2]

    def test_matrix_columns_hold_every_planned_path(self):  # completeness: a planned path outside the columns fails
        fw, lay, ans = self.layouts()
        cols = set()
        for col, _layout, _ci in MATRIX_COLUMNS:
            parts = col.split("/")
            cols.update("/".join(parts[:i]) for i in range(1, len(parts) + 1))
        for layout, tmpl in sorted(lay.items()):
            for ci in (False, True):
                root = os.path.join(self.tmp, "c-%s-%s" % (layout, ci))
                shutil.copytree(tmpl, root, symlinks=True)
                code, out = self.matrix_main(fw, ans, "plan", root, ci)
                files, dirs = plan_paths(out, root)
                want = MATRIX_FILES[layout] + [MATRIX_DEFAULT_CTX] + ([MATRIX_CI] if ci else [])
                self.assertEqual((code, sorted(files), dirs), (0, sorted(want), MATRIX_DIRS), (layout, ci, out))
                self.assertEqual(plan_moves_printed(out), [], (layout, ci, out))  # an initialised repository: no moves
                for p in list(files) + dirs:
                    parts = p.split("/")
                    self.assertEqual(["/".join(parts[:i]) for i in range(1, len(parts) + 1)
                                      if "/".join(parts[:i]) not in cols], [], (layout, ci, p))

    def test_present_context_file_is_never_planned(self):  # CX2: a present context.yml is never rewritten; every layout
        fw, lay, ans = self.layouts()
        mine = "schema: context/1\n"  # what main's make_repo commits; it differs from the default text
        self.assertNotEqual(mine, CONTEXT_YML)
        for layout, tmpl in sorted(lay.items()):
            for ci in (False, True):
                with self.subTest(layout=layout, ci=ci):
                    root = os.path.join(self.tmp, "p-%s-%s" % (layout, ci))
                    shutil.copytree(tmpl, root, symlinks=True)
                    with open(os.path.join(root, MATRIX_DEFAULT_CTX), "w", encoding="utf-8") as fh:
                        fh.write(mine)
                    code, out = self.matrix_main(fw, ans, "plan", root, ci)
                    files, dirs = plan_paths(out, root)
                    want = MATRIX_FILES[layout] + ([MATRIX_CI] if ci else [])  # no default-context write
                    self.assertEqual((code, sorted(files), dirs), (0, sorted(want), MATRIX_DIRS), out)
                    self.assertNotIn(MATRIX_DEFAULT_CTX, out)
                    code, out = self.matrix_main(fw, ans, "apply", root, ci)
                    self.assertEqual(code, 0, out)
                    with open(os.path.join(root, MATRIX_DEFAULT_CTX), encoding="utf-8") as fh:
                        self.assertEqual(fh.read(), mine)  # left alone
                    for p in want:
                        self.assertTrue(os.path.isfile(os.path.join(root, p)), p)

    def test_matrix_rows_are_every_configured_path_key(self):  # RB-4: the 14 keys of paths, written out by hand
        self.assertEqual(sorted(MATRIX_ROWS), sorted([
            "state", "decisions", "findings", "claims", "plan_state", "programs", "playbooks", "receipts", "context",
            "architecture", "index", "specs", "plans", "reviews"]))
        self.assertEqual(sorted(MATRIX_ROWS), sorted(config.DEFAULTS["paths"]))

    def test_pair_matrix(self):  # H5, every cell; the red cells on 118ccec are listed in ch/4d1-fix-5.md
        fw, lay, ans = self.layouts()
        cells = matrix_cells()
        self.assertEqual((sum(len(v) for v in cells.values()), len(cells)), MATRIX_COUNT)
        shim = {n: githooks.shim(n, githooks.framework_dir()) for n in ("pre-commit", "pre-push")}
        for i, ((row, value, layout, ci), labels) in enumerate(sorted(cells.items())):
            with self.subTest(row=row, value=value, layout=layout, ci=ci, cells=len(labels)):
                root = os.path.join(self.tmp, "m%d" % i)
                shutil.copytree(lay[layout], root, symlinks=True)
                helpers.write_record(root, ".strict-delivery/config.yml", {
                    "schema": "config/2", "framework_version": "0.1.0", "profile": "standard",
                    "commands": answers()["commands"], "paths": {row: value}})
                before = snapshot(root)
                pcode, pout = self.matrix_main(fw, ans, "plan", root, ci)
                acode, aout = self.matrix_main(fw, ans, "apply", root, ci)
                if row in ("index", "receipts"):  # U-1: the hand-written oracle of the refused cells (red on 9390daf)
                    # FR-1 cause (b) widens it for ``index`` by the cells doctor FAILs (Q-CFG21-1 (a)): .git, .git/hooks
                    self.assertEqual(pcode != 0, u1_refused(value, layout, ci)
                                     or (row == "index" and bool(planned_refusals(row, value, layout, ci))), (pout, aout))
                # FR-1 cause (b), Q-CFG21-1 (a): the cells doctor FAILs because of a planned path are refused, with the
                # line the hand oracle gives (red on 6352143: these cells were accepted)
                want_b = sorted(planned_refusals(row, value, layout, ci))
                self.assertEqual((sorted(planned_lines(pout)), sorted(planned_lines(aout))), (want_b, want_b), (pout, aout))
                if want_b:
                    self.assertTrue(pcode != 0 and acode != 0, (pout, aout))
                if pcode != 0:
                    self.assertNotEqual(acode, 0, (pout, aout))
                    self.assertEqual(snapshot(root), before, aout)
                    named = named_paths(pout)  # RB-5: every line names a path, and one is this cell's value or column
                    want = {value.translate(_MATRIX_DOWN)} | {c.translate(_MATRIX_DOWN) for c, _r, _f in labels}
                    self.assertTrue(named and None not in named, pout)
                    self.assertTrue(any(n.translate(_MATRIX_DOWN) in want for n in named), (sorted(want), pout))
                    continue
                self.assertEqual(acode, 0, (pout, aout))
                files, dirs = plan_paths(pout, root)
                ctx = value if row == "context" else MATRIX_DEFAULT_CTX
                want = MATRIX_FILES[layout] + [ctx] + ([MATRIX_CI] if ci else [])
                self.assertEqual(sorted(files), sorted(want), pout)
                for p, text in files.items():
                    path = os.path.join(root, p)
                    self.assertFalse(os.path.islink(path), p)
                    with open(path, "rb") as fh:
                        got = fh.read()
                    self.assertEqual(got, shim[os.path.basename(p)] if text is None else text.encode("utf-8"), p)
                self.assertEqual(files[ctx], CONTEXT_YML)
                for d in dirs:
                    path = os.path.join(root, d)
                    self.assertTrue(os.path.isdir(path) and not os.path.islink(path), d)

    # --- the texts of the members the matrix found red on 118ccec (one test per shape) ------------------------------
    overlap = TestReview2.overlap

    def install_hooks(self, mode=0o755, only=None):
        """Both shims at ``mode``; with ``only`` (a hook name) just that hook gets ``mode`` and the other keeps 0o755."""
        for n in ("pre-commit", "pre-push"):
            p = os.path.join(self.root, MATRIX_HOOKS, n)
            githooks._write(p, githooks.shim(n, githooks.framework_dir()))
            os.chmod(p, mode if only in (None, n) else 0o755)

    def test_ctx_equals_installed_pre_commit_hook(self):  # R4-1 (jmqe); red on 118ccec; kills t8-h1, t8-h2
        self.install_hooks()
        self.overlap(".git/hooks/pre-commit", SAME % ".git/hooks/pre-commit")

    def test_ctx_equals_installed_pre_push_hook(self):  # R4-1 (jmqe); red on 118ccec; kills t8-h1, t8-h2
        self.install_hooks()
        self.overlap(".git/hooks/pre-push", SAME % ".git/hooks/pre-push")

    def test_ctx_folds_to_installed_hook(self):  # R4-1 under the map; red on 118ccec; kills t8-h1
        self.install_hooks()
        self.overlap(".GIT/HOOKS/PRE-PUSH", SAME % ".GIT/HOOKS/PRE-PUSH")

    def test_ctx_equals_stale_hook(self):  # R4-1 sibling (a present hook, stale mode); red on 118ccec; kills t8-h1
        # FR1-c 2a1: init's plan refuses every hook doctor FAILs, so only the configured hook is stale (mode 0o644); a stale
        # pre-push would add its own line (``.git/hooks/pre-push (git hook): stale; ...``, doctor.githooks.pre-push)
        self.install_hooks(mode=0o644, only="pre-commit")
        self.overlap(".git/hooks/pre-commit", SAME % ".git/hooks/pre-commit")

    def test_ctx_equals_foreign_hook_keeps_existing_text(self):  # pin: a foreign hook is its own conflict, one line
        self.write(".git/hooks/pre-commit", "#!/bin/sh\necho mine\n")
        self.overlap(".git/hooks/pre-commit", "githooks.pre-commit: foreign")

    def test_ctx_below_installed_hook_keeps_existing_text(self):  # pin: managed's own text, one line (PO2)
        self.install_hooks()
        p = ".git/hooks/pre-commit"
        self.overlap(p + "/x", PARENT % (p + "/x", p))

    def test_state_equals_claude_md(self):  # R4-4 (5bb3); red on 118ccec; kills t8-s1, t8-s2
        self.overlap(MATRIX_DEFAULT_CTX, SAME % "CLAUDE.md", claims="CLAUDE.md")

    def test_state_below_gitignore(self):  # R4-4; red on 118ccec; kills t8-s1, t8-s3
        self.overlap(MATRIX_DEFAULT_CTX, PARENT % (".gitignore/x", ".gitignore"), decisions=".gitignore/x")

    def test_state_equals_settings(self):  # R4-4; red on 118ccec; kills t8-s1
        self.overlap(MATRIX_DEFAULT_CTX, SAME % ".claude/settings.json", playbooks=".claude/settings.json")

    def test_state_equals_ci_workflow(self):  # R4-4 (ci true); red on 118ccec; kills t8-s1
        self.overlap(MATRIX_DEFAULT_CTX, SAME % MATRIX_CI, ci=True, programs=MATRIX_CI)

    def test_state_folds_to_claude_md(self):  # R4-4 under the map; red on 118ccec; kills t8-s4
        self.overlap(MATRIX_DEFAULT_CTX, SAME % "claude.md", findings="claude.md")

    def test_state_equals_planned_hook(self):  # R4-4; red on 118ccec; kills t8-s5
        self.overlap(MATRIX_DEFAULT_CTX, SAME % ".git/hooks/pre-commit", plan_state=".git/hooks/pre-commit")

    def test_state_below_planned_hook_no_hooks_dir(self):  # R4-4; red on 118ccec; kills t8-s5, t8-s3
        self.hide_hooks_dir()
        p = ".git/hooks/pre-push"
        self.overlap(MATRIX_DEFAULT_CTX, PARENT % (p + "/x", p), claims=p + "/x")

    def test_state_folds_to_planned_hook(self):  # R4-4 under the map; red on 118ccec; kills t8-s5, t8-s4
        self.overlap(MATRIX_DEFAULT_CTX, SAME % ".GIT/HOOKS/PRE-PUSH", claims=".GIT/HOOKS/PRE-PUSH")

    def test_state_equals_installed_hook_keeps_existing_text(self):  # pin: _dir_plan's own text, one line
        self.install_hooks()
        p = ".git/hooks/pre-commit"
        self.overlap(MATRIX_DEFAULT_CTX, "%s: exists and is not a directory" % p, claims=p)

    def test_state_above_planned_file_passes(self):  # control (passes on 118ccec): a state directory holds a file
        self.init_config(paths={"claims": ".claude"})
        code, out = self.cmd("apply")[:2]
        self.assertEqual(code, 0, out)
        self.assertTrue(os.path.isfile(os.path.join(self.root, ".claude/settings.json")))

    hide_hooks_dir = TestReview3.hide_hooks_dir

    def ignore_pair(self, decisions, findings, line):
        self.init_config(paths={"decisions": decisions, "findings": findings})
        before = snapshot(self.root)
        for sub in ("plan", "apply"):
            code, out, _ = self.cmd(sub)
            self.assertEqual((code, out), (1, "FAIL init.input: two ignore lines are equal: %s\n" % line), sub)
            self.assertEqual(snapshot(self.root), before, sub)

    def test_decisions_folds_to_findings(self):  # R4-3 (38fh), decision U-3 (a); red on 118ccec; kills t8-u1
        self.ignore_pair(".strict-delivery/state/Findings", ".strict-delivery/state/findings",
                         ".strict-delivery/state/findings/index.yml")

    def test_findings_folds_to_decisions(self):  # R4-3; red on 118ccec; kills t8-u1, t8-u2
        self.ignore_pair("rec/dec", "REC/Dec", "REC/Dec/index.yml")

    def test_decisions_equals_findings_keeps_existing_text(self):  # pin: the exact pair (templates' own check)
        self.ignore_pair("rec/dec", "rec/dec", "rec/dec/index.yml")

    def test_decisions_nested_in_findings_under_the_map_is_refused(self):  # DR8 under the map, changed by Q-CFG21-1 (a)
        # owner answer, 2026-11-29: "init refuses up front the path configs that doctor would FAIL (fail closed), with its
        # matrix cells." The test passed before (created once); decisions REC/x holds findings rec/x/y under the map.
        self.init_config(paths={"decisions": "REC/x", "findings": "rec/x/y"})
        before = snapshot(self.root)
        want = ("FAIL init.conflict: REC/x (decisions) and rec/x/y (findings): one lies inside the other under the "
                "ASCII case map; doctor refuses this layout (doctor.indexes)\n")
        for sub in ("plan", "apply"):
            self.assertEqual(self.cmd(sub)[:2], (1, want), sub)
            self.assertEqual(snapshot(self.root), before, sub)


class TestD1ListsEveryConflict(ti.More):
    """Final review FR-1, round 2, F-20261206-4nqs (plan :4094, spec §4: init "list[s] every conflict and write[s] nothing"):
    D1's line for a non-ASCII ``paths.*`` value is listed together with every other conflict the build finds, first; the
    refusal itself, the exit and the unchanged tree are D1's as before. One test per source of the class; each plants a
    ``paths.specs`` value ``docs/spéc`` (D1) and that source's own conflict, and writes the expected lines by hand."""
    D1 = ("FAIL init.conflict: docs/spéc (paths.specs): holds a character outside ASCII space to '~'; init compares "
          "configured paths under the ASCII case map only (Note H-1)\n")

    def listed_at(self, root, others, ci=False, **paths):
        """``plan`` and ``apply`` on ``root`` (config of ``paths`` plus the D1 value) print D1's line, then exactly the
        ``others``; exit 1; the tree and the main repository are unchanged; no ``docs`` directory appears."""
        rec = {"schema": "config/2", "framework_version": "0.0.0", "profile": "standard",
               "commands": answers()["commands"], "paths": dict(paths, specs="docs/spéc")}
        helpers.write_record(root, ".strict-delivery/config.yml", rec)
        before = (snapshot(root), snapshot(self.root))
        for sub in ("plan", "apply"):
            code, out, _ = helpers.within(lambda: self.cmd(sub, root=root, ci=ci))
            self.assertEqual((code, out), (1, self.D1 + "".join("FAIL init.conflict: %s\n" % o for o in others)), sub)
            self.assertEqual((snapshot(root), snapshot(self.root)), before, sub)
        self.assertFalse(os.path.lexists(os.path.join(root, "docs")))

    def listed(self, others, ci=False, **paths):
        self.listed_at(self.root, others, ci=ci, **paths)

    def test_d1_alone_is_unchanged(self):  # the D1 control: no other conflict, D1's line alone
        self.listed([])

    def test_d1_with_state_dir_conflict(self):  # _dir_plan: a state directory's parent is a file
        self.write("rec_d", "f")
        self.listed(["rec_d: exists and is not a directory"], decisions="rec_d/leaf")

    def test_d1_with_state_overlap(self):  # _state_overlap: a state directory equal to a planned file
        self.listed([".gitignore: two writes name the same path"], playbooks=".gitignore")

    def test_d1_with_no_overwrite_conflict(self):  # managed.plan: a present file that is not framework-managed
        self.write(".github/workflows/strict-delivery.yml", "name: mine\n")
        self.listed([".github/workflows/strict-delivery.yml: exists and is not framework-managed"], ci=True)

    def test_d1_with_settings_conflict(self):  # _settings_change
        self.write(".claude/settings.json", "{")
        self.listed([".claude/settings.json: is not valid JSON"])

    def test_d1_with_foreign_hook(self):  # _plan_hooks: the reviewer's reproducer
        self.write(".git/hooks/pre-commit", "#!/bin/sh\necho mine\n")
        self.listed(["githooks.pre-commit: foreign"])

    def test_d1_with_hooks_path(self):  # _plan_hooks: core.hooksPath is set
        git(self.root, "config", "core.hooksPath", "elsewhere")
        self.listed(["core.hooksPath is set (elsewhere); unset it to install the hooks"])

    def test_d1_with_blocked_hooks_dir(self):  # _plan_hooks: the hooks directory is a file
        r = self.repo("blocked", commit=False, flags=("--template=",))
        touch(os.path.join(r, ".git", "hooks"))
        self.listed_at(r, ["%s: exists and is not a directory" % os.path.join(r, ".git", "hooks")])

    def test_d1_with_context_overlap(self):  # _context_overlap: the context file equal to a planned file
        self.listed(["CLAUDE.md: two writes name the same path"], context="CLAUDE.md")

    def test_d1_with_index_overlap(self):  # _context_overlap, U-1: the index key equal to a planned file
        self.listed([".gitignore: two writes name the same path"], index=".gitignore")

    def test_d1_with_hook_overlap(self):  # _hook_overlap: the context file equal to an installed hook
        self.listed([".git/hooks/pre-commit: two writes name the same path"], context=".git/hooks/pre-commit")

    def test_d1_with_doctor_layout(self):  # _doctor_layout: a store with another state directory inside it
        self.listed(["rec/x (decisions) and rec/x/y (claims): one lies inside the other under the ASCII case map; "
                     "doctor refuses this layout (doctor.indexes)"], decisions="rec/x", claims="rec/x/y")

    def test_d1_with_doctor_planned(self):  # _doctor_planned: reviews equal to a planned file
        self.listed(["CLAUDE.md (paths.reviews) and CLAUDE.md (planned file): the same path under the ASCII case map; "
                     "doctor refuses this layout (doctor.registers)"], reviews="CLAUDE.md")

    def test_d1_lines_then_the_other_sources_in_build_order(self):  # two D1 lines, a hook line, a cause (b) line
        self.write(".git/hooks/pre-commit", "#!/bin/sh\necho mine\n")
        self.init_config(paths={"specs": "docs/spéc", "plans": "docs/plàns", "reviews": "CLAUDE.md"})
        before = snapshot(self.root)
        want = ("FAIL init.conflict: docs/spéc (paths.specs): holds a character outside ASCII space to '~'; init compares "
                "configured paths under the ASCII case map only (Note H-1)\n"
                "FAIL init.conflict: docs/plàns (paths.plans): holds a character outside ASCII space to '~'; init compares "
                "configured paths under the ASCII case map only (Note H-1)\n"
                "FAIL init.conflict: githooks.pre-commit: foreign\n"
                "FAIL init.conflict: CLAUDE.md (paths.reviews) and CLAUDE.md (planned file): the same path under the ASCII "
                "case map; doctor refuses this layout (doctor.registers)\n")
        for sub in ("plan", "apply"):
            self.assertEqual(self.cmd(sub)[:2], (1, want), sub)
            self.assertEqual(snapshot(self.root), before, sub)

    def test_d1_with_a_non_ascii_context_lists_a_later_source(self):  # U2s (F-20261206-dzkm): context's line, and the sources after it
        self.write(".git/hooks/pre-commit", "#!/bin/sh\necho mine\n")
        self.init_config(paths={"context": "ctx/é.md", "specs": "docs/spéc"})
        before = snapshot(self.root)
        want = ("FAIL init.conflict: ctx/é.md (paths.context): holds a character outside ASCII space to '~'; init compares "
                "configured paths under the ASCII case map only (Note H-1)\n"
                "FAIL init.conflict: docs/spéc (paths.specs): holds a character outside ASCII space to '~'; init compares "
                "configured paths under the ASCII case map only (Note H-1)\n"
                "FAIL init.conflict: githooks.pre-commit: foreign\n")
        for sub in ("plan", "apply"):
            self.assertEqual(self.cmd(sub)[:2], (1, want), sub)
            self.assertEqual(snapshot(self.root), before, sub)

    def test_d1_with_an_error_of_a_later_source_keeps_its_lines(self):  # a later source that raises: D1's lines alone
        # decisions and findings on one non-ASCII value: D1 lists both; the later "two ignore lines are equal" input
        # error (decision U-3 (a)) does not replace them
        self.init_config(paths={"decisions": "rec/é", "findings": "rec/é"})
        before = snapshot(self.root)
        want = "".join("FAIL init.conflict: rec/é (paths.%s): holds a character outside ASCII space to '~'; init compares "
                       "configured paths under the ASCII case map only (Note H-1)\n" % k for k in ("decisions", "findings"))
        for sub in ("plan", "apply"):
            self.assertEqual(self.cmd(sub)[:2], (1, want), sub)
            self.assertEqual(snapshot(self.root), before, sub)

    def test_d1_with_a_raising_later_source_keeps_its_lines(self):  # GateError and SchemaError of a later source
        # No source raises on a non-ASCII value today; one that did must not replace D1's line (fail closed, never accept).
        # Control: the same raise on an ASCII layout is the ``init.input`` refusal it always was.
        for exc in (GateError("boom"), schema.SchemaError("boom")):
            with mock.patch.object(init, "_doctor_layout", side_effect=exc):
                self.init_config(paths={"specs": "docs/spec"})
                self.assertEqual(self.cmd("plan")[:2], (1, "FAIL init.input: boom\n"), type(exc).__name__)
                self.init_config(paths={"specs": "docs/spéc"})
                before = snapshot(self.root)
                for sub in ("plan", "apply"):
                    self.assertEqual(self.cmd(sub)[:2], (1, self.D1), (type(exc).__name__, sub))
                    self.assertEqual(snapshot(self.root), before, (type(exc).__name__, sub))

    def test_d1_with_move_conflict_is_unreachable(self):  # moves are planned on an uninitialised repository only (Q13)
        # An uninitialised repository has the ASCII default paths, so no D1 line can meet a move or rewrite conflict;
        # on an initialised one (a configured non-ASCII value) the target conflict is not reported (no migration).
        self.write(SPEC_OLD, "spec a\n")
        self.write(SPEC_NEW, "exists\n")
        git(self.root, "add", "-A")
        git(self.root, "commit", "-q", "-m", "docs")
        self.assertEqual(self.cmd("plan", migrate=True)[:2], (1, "FAIL init.conflict: %s: exists\n" % SPEC_NEW))
        self.init_config(paths={"specs": "docs/spéc"})
        before = snapshot(self.root)
        for sub in ("plan", "apply"):
            self.assertEqual(self.cmd(sub, migrate=True)[:2], (1, self.D1), sub)
            self.assertEqual(snapshot(self.root), before, sub)


class TestPartBFindings(ti.More):
    """The folded findings of 4d.1's code: F-20261125-iu7y (one conflict line per fault), -m638 (the ``/`` boundary),
    and U-1 (``paths.index`` and ``paths.receipts``)."""

    overlap = TestReview2.overlap

    def make_fw(self, name="fw", **kw):  # ``overlap`` makes its fake framework per call: one per test is enough
        fws = self.__dict__.setdefault("fws", {})
        if name not in fws:
            fws[name] = ti.More.make_fw(self, name, **kw)
        return fws[name]

    def test_iu7y_one_line_per_fault(self):  # R5-1; kills b-21r, b-22r, fb-10, fb-12; CLAUDE.md, .gitignore, settings, CI, a hook
        fw = self.make_fw("tagged", version="0.1.0")
        self.write("CLAUDE.md", "mine\n")
        self.write(".gitignore", "x\n")
        self.write(".claude/settings.json", json.dumps({"env": {ENV_C: "30", ENV_D: "5"}}, indent=2, sort_keys=True) + "\n")
        with mock.patch.object(plugin, "framework_dir", return_value=fw), \
                mock.patch.object(init.gitinfo, "head_sha", side_effect=init.GitNotFound("no git")):
            self.assertEqual(self.cmd("apply", ci=True)[0], 0)  # the CI workflow and the hooks now exist
        # FR1-c 2a2-b: a managed block whose body names the key's new path is stale (the first apply rendered it for the default
        # path), which doctor FAILs (test_stale_block_is_refused), so that is a second true fault: one more line, after the key's own.
        # By hand from the block templates: claude_block_body names specs, plans, reviews, architecture and playbooks
        # (templates/claude-block.md); gitignore_block_body names decisions, findings, index and receipts
        # (templates/gitignore-block.txt). claims and programs are in neither block.
        stale = "\nFAIL init.conflict: %s (managed block): stale; run /strict-delivery:upgrade; doctor refuses this repository state (%s)"
        claude_stale = stale % ("CLAUDE.md", "doctor.claude-block")
        gitignore_stale = stale % (".gitignore", "doctor.gitignore-block")
        for key, path, more in (("claims", "CLAUDE.md", ""), ("playbooks", ".gitignore", claude_stale),
                                ("programs", ".claude/settings.json", ""), ("findings", MATRIX_CI, gitignore_stale),
                                ("decisions", ".git/hooks/pre-commit", gitignore_stale)):
            for value in (path, path + "/x"):
                with self.subTest(key=key, value=value):
                    self.overlap(MATRIX_DEFAULT_CTX, "%s: exists and is not a directory%s" % (path, more), ci=True, **{key: value})

    def accepted_pair(self, root, ci=False):
        fw = self.make_fw("tagged", version="0.1.0")
        for sub in ("plan", "apply"):
            with mock.patch.object(plugin, "framework_dir", return_value=fw), \
                    mock.patch.object(init.gitinfo, "head_sha", side_effect=init.GitNotFound("no git")):
                self.put_answers(ci=ci)
                code, out, _ = self.run_init(sub, "--root", root, "--answers", self.ans)
            self.assertEqual(code, 0, (sub, out))

    def test_m638_slash_boundary(self):  # R5-3; kills b-23: a sibling name of a planned file is accepted by every key
        count = 0
        for path, ci in (("CLAUDE.mdx", False), (".gitignorex", False), (".claude/settings.jsonx", False),
                         (MATRIX_CI + "x", True), (".git/hooks/pre-commitx", False), (".git/hooks/pre-pushx", False)):
            for key in STATE_KEYS:
                with self.subTest(key=key, path=path):
                    root = os.path.join(self.tmp, "r%d" % count)
                    count += 1
                    shutil.copytree(self.root, root, symlinks=True)
                    helpers.write_record(root, ".strict-delivery/config.yml", {
                        "schema": "config/2", "framework_version": "0.1.0", "profile": "standard",
                        "commands": answers()["commands"], "paths": {key: path}})
                    self.accepted_pair(root, ci)

    def test_u1_index_and_receipts_pairs(self):  # U-1 (Q-RC14-5 (a)): the context's existing texts; red on the parent
        cases = [("CLAUDE.md", SAME % "CLAUDE.md"), ("CLAUDE.MD", SAME % "CLAUDE.MD"),
                 ("CLAUDE.md/x", PARENT % ("CLAUDE.md/x", "CLAUDE.md")), (".gitignore", SAME % ".gitignore"),
                 (".claude", SAME % ".claude"), (MATRIX_DEFAULT_CTX, SAME % MATRIX_DEFAULT_CTX),
                 (".strict-delivery", SAME % ".strict-delivery"),
                 (".strict-delivery/state/claims", INSIDE % (".strict-delivery/state/claims", ".strict-delivery/state/claims")),
                 (".strict-delivery/state/claims/x", INSIDE % (".strict-delivery/state/claims/x", ".strict-delivery/state/claims")),
                 (".strict-delivery/state", INSIDE % (".strict-delivery/state", ".strict-delivery/state")),
                 (".git/hooks/pre-commit", SAME % ".git/hooks/pre-commit"),
                 (".GIT/HOOKS/PRE-PUSH", SAME % ".GIT/HOOKS/PRE-PUSH")]
        for key in ("index", "receipts"):
            for value, expect in cases:
                with self.subTest(key=key, value=value):
                    self.overlap(MATRIX_DEFAULT_CTX, expect, **{key: value})

    # --- F-20261125-iu7y, the member review 1 found open: an existing paths.context file equal to or below a state key ---
    def ctx_file_under(self, key):
        """``plan`` and ``apply`` print one line (``_dir_plan``'s) for the existing context file as, or below, ``key``."""
        self.write(MATRIX_DEFAULT_CTX, CONTEXT_YML)
        for value in (MATRIX_DEFAULT_CTX, MATRIX_DEFAULT_CTX + "/x"):
            with self.subTest(key=key, value=value):
                self.overlap(MATRIX_DEFAULT_CTX, "%s: exists and is not a directory" % MATRIX_DEFAULT_CTX, **{key: value})

    def test_iu7y_context_file_under_decisions(self):  # red on 44528c0; kills fb-8, fb-9, b-22r
        self.ctx_file_under("decisions")

    def test_iu7y_context_file_under_findings(self):  # red on 44528c0; kills fb-8, fb-9, b-22r
        self.ctx_file_under("findings")

    def test_iu7y_context_file_under_claims(self):  # red on 44528c0; kills fb-8, fb-9, b-22r
        self.ctx_file_under("claims")

    def test_iu7y_context_file_under_plan_state(self):  # red on 44528c0; kills fb-8, fb-9, b-22r
        self.ctx_file_under("plan_state")

    def test_iu7y_context_file_under_programs(self):  # red on 44528c0; kills fb-8, fb-9, b-22r
        self.ctx_file_under("programs")

    def test_iu7y_context_file_under_playbooks(self):  # red on 44528c0; kills fb-8, fb-9, b-22r
        self.ctx_file_under("playbooks")

    def test_iu7y_state_below_the_hook_the_context_equals(self):  # the hook call's ``reported``; kills fb-11
        self.overlap(".git/hooks/pre-commit", SAME % ".git/hooks/pre-commit", claims=".git/hooks/pre-commit/x")

    def test_index_and_receipts_on_one_path_one_line(self):  # PO2 after the U-1 compares: two keys, one fault; kills fb-20
        self.overlap(MATRIX_DEFAULT_CTX, SAME % "CLAUDE.md", index="CLAUDE.md", receipts="CLAUDE.md")

    def test_u1_sibling_paths_accepted(self):  # U-1 control: a path that merely shares a prefix is not refused; kills fb-7
        for key in ("index", "receipts"):
            root = os.path.join(self.tmp, "u1-" + key)
            shutil.copytree(self.root, root, symlinks=True)
            helpers.write_record(root, ".strict-delivery/config.yml", {
                "schema": "config/2", "framework_version": "0.1.0", "profile": "standard",
                "commands": answers()["commands"], "paths": {key: "CLAUDE.mdx"}})
            self.accepted_pair(root)
