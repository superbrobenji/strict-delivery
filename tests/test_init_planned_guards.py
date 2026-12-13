"""FR-1 cause (b) guards of ``_doctor_planned`` and its call in ``init`` (F-20261129-4uxf; owner answer Q-CFG21-1 (a)):
the tests that kill the three planted bugs that survived every other module (CI mutants run 48486205990 on 0dd9a29, pr
mode, against ``tests.test_init_key_pairs``; local runs against ``tests.test_init`` and ``tests.test_init_over_long``):

* d3-fr1-46, ``git_dirs = [d for d in (".git", ".git/hooks") ...]`` with ``(".git/hooks",)``: ``.git`` is no planned
  directory unless ``.git/hooks`` is a directory or a hook file is planned, so a key equal to ``.git`` is not refused
  although ``doctor`` FAILs the written tree. Row G (``TestGitDirsPlanned``): ``.git`` is a directory or a symlink to one;
  ``.git/hooks`` is a directory, absent, a regular file, a FIFO, a symlink to a directory (inside the root, outside it) or
  a dangling symlink; ``git_hooks`` is false or true; the keys are ``decisions`` and ``architecture`` (``doctor.indexes``).
* d3-fr1-56 (``quiet = []``) and d3-fr1-57 (the call's ``reported`` argument ``[]``): the one-line-per-fault rule
  (F-20261125-iu7y) inside ``_doctor_planned``. Row C (``TestOneLinePerFault``): the ``index`` cells that U-1 refuses (its
  ``_context_overlap`` or ``_hook_overlap`` line comes first) and whose value folds to a planned directory or file get no
  second ``(planned directory)`` / ``(planned file)`` line. The hand oracle ``ti.planned_refusals`` returns ``[]`` for them,
  so ``test_init_key_pairs_planned.test_planned_cells_are_refused`` (which runs only the cells whose oracle is not empty) never ran
  them. Row G meets the same rule through ``_dir_plan``: for the key ``decisions`` (a state directory) a symlink or a
  non-directory on the path is that function's conflict line, which names the path, so no planned line follows it.

A split from ``tests.test_init_key_pairs`` (stream-common :94: a module that runs over 20 minutes per run is not extended).
The fixtures are reused by module alias only (a TestCase imported by name would run again here). The expected lines are
written by hand from the oracle of ``tests.test_init`` and the tables below, never read back from ``_doctor_planned``."""
import os
import random
import shutil
import stat
import tempfile
from unittest import mock

from gates.lib import plugin, yamlsub
from gates.tools import init
from tests import helpers, test_init as ti, test_init_reviews as tir, test_init_key_pairs as tkp

SEED = 20261210
# --- row G: the cells, as a product of its dimensions ------------------------------------------------------------------
GIT_KINDS = ("dir", "link")  # ``.git`` itself: a directory; a symlink to a directory inside the root (``.git`` -> ``gitdir``)
HOOKS_KINDS = ("dir", "absent", "file", "fifo", "link-dir", "link-dangling")  # ``.git/hooks`` when git_hooks is false
HOOKS_KINDS_PLANNED = ("dir", "absent")  # ``.git/hooks`` when git_hooks is true: the kinds ``init`` can plan hooks into
OUTSIDE_KIND = "link-outside"  # a symlink to a directory outside the root: one cell
KEYS = ("decisions", "architecture")  # doctor.indexes: a state directory (read as one) and the index read as a file
VALUES = (".git", ".git/hooks")
# By hand: what ``os.path.isdir`` reports for ``.git/hooks`` of each kind (a symlink to a directory is a directory to it,
# a dangling one is not). ``test_kinds_are_what_the_kernel_reports`` checks the table against the real file system.
HOOKS_IS_DIR = {"dir": True, "absent": False, "file": False, "fifo": False, "link-dir": True, "link-dangling": False,
                OUTSIDE_KIND: True}
# By hand: 2 git kinds x 6 hooks kinds x 2 keys x 2 values = 48 (git_hooks false); 2 x 2 x 2 x 2 = 16 (git_hooks true);
# plus the one outside-the-root cell.
G_COUNT = 48 + 16 + 1
# By hand, by what init prints (``g_expected``): the cells with the planned-directory line, those whose line the state
# directory walk's conflict line replaces (one line per fault), and those with neither.
#   git_hooks false, decisions: ``.git``: git dir 6 lines, git link 6 conflicts; ``.git/hooks``: git dir: directory 1 line,
#     absent 1 neither, file and FIFO 2 conflicts, link-dir and dangling 2 conflicts; git link 6 conflicts; outside 1 conflict
#     = 7 lines, 17 conflicts, 1 neither (25 cells);
#   git_hooks false, architecture: ``.git`` 12 lines; ``.git/hooks``: kinds dir and link-dir 4 lines, the other 4 kinds
#     8 neither = 16 lines, 8 neither (24 cells);
#   git_hooks true: decisions: 4 lines, 4 conflicts (``.git`` link); architecture 8 lines (16 cells).
G_LINES, G_CONFLICTS, G_NEITHER = 7 + 16 + 4 + 8, 17 + 4, 1 + 8


def g_cells():
    """``[(git_hooks, git_kind, hooks_kind, key, value)]``: the full product, the outside-the-root cell last."""
    out = []
    for git_hooks, kinds in ((False, HOOKS_KINDS), (True, HOOKS_KINDS_PLANNED)):
        for git_kind in GIT_KINDS:
            for hooks_kind in kinds:
                for key in KEYS:
                    for value in VALUES:
                        out.append((git_hooks, git_kind, hooks_kind, key, value))
    out.append((False, "dir", OUTSIDE_KIND, "decisions", ".git/hooks"))
    return out


def g_expected(git_hooks, git_kind, hooks_kind, key, value):
    """By hand: ``(planned lines, conflict lines)`` init prints for a cell, as text without ``FAIL init.conflict: ``.
    ``decisions`` is a state directory, which ``_dir_plan`` walks with ``lstat``: a symlink on the way (``.git``, or
    ``.git/hooks``) or a non-directory at ``.git/hooks`` is its conflict line, named by the path; the one-line-per-fault
    rule then leaves the configured path (equal to it, or below it) without a planned line. Otherwise ``.git`` is a planned
    directory in every cell (a directory to the kernel) and ``.git/hooks`` is one exactly when the kernel reports a directory
    there at plan time, or when git_hooks is true (both are ancestors of the planned hook files)."""
    if key == "decisions":
        if git_kind == "link":
            return [], [".git: is a symlink"]
        if value == ".git/hooks" and hooks_kind in ("file", "fifo"):
            return [], [".git/hooks: exists and is not a directory"]
        if value == ".git/hooks" and hooks_kind.startswith("link"):
            return [], [".git/hooks: is a symlink"]
    if git_hooks or value == ".git" or HOOKS_IS_DIR[hooks_kind]:
        return ["%s (paths.%s) and %s (planned directory): the same path%s" % (value, key, value, ti.B_TAIL % "doctor.indexes")], []
    return [], []


class Fixture(ti.More):
    layouts = tir.TestPairMatrix.layouts
    matrix_main = tir.TestPairMatrix.matrix_main

    def setUp(self):
        super().setUp()
        self.fw, self.lay, self.ans = self.layouts()
        self.ans_off = os.path.join(self.tmp, "answers-nohooks.yml")  # git_hooks false: no hook file is planned
        with open(self.ans_off, "w", encoding="utf-8") as fh:
            fh.write(yamlsub.emit(ti.answers(git_hooks=False)))

    def configure(self, root, key, value):
        helpers.write_record(root, ".strict-delivery/config.yml", {
            "schema": "config/2", "framework_version": tkp.FW_VERSION, "profile": "standard",
            "commands": ti.answers()["commands"], "paths": {key: value}})

    def run_cell(self, sub, root, answers):
        with mock.patch.object(plugin, "framework_dir", return_value=self.fw), \
                mock.patch.object(init.gitinfo, "head_sha", side_effect=init.GitNotFound("no git")):
            return self.run_init(sub, "--root", root, "--answers", answers)[:2]


class TestGitDirsPlanned(Fixture):
    """Row G (d3-fr1-46): ``.git`` and ``.git/hooks`` as planned directories, by the kind of each."""

    def shape(self, root, git_kind, hooks_kind, outside):
        """Make ``.git`` and ``.git/hooks`` of the copy of the ``missing`` layout of the given kinds (renames only)."""
        git = os.path.join(root, ".git")
        real = git
        if git_kind == "link":
            real = os.path.join(root, "gitdir")
            os.rename(git, real)
            os.symlink("gitdir", git)
        hooks = os.path.join(real, "hooks")
        if hooks_kind == "dir":
            return
        os.rename(hooks, os.path.join(real, "hooks.old"))  # the hooks directory is gone from its name
        if hooks_kind == "file":
            with open(hooks, "w", encoding="utf-8") as fh:
                fh.write("x\n")
        elif hooks_kind == "fifo":
            os.mkfifo(hooks)
        elif hooks_kind == "link-dir":
            os.symlink("hooks.old", hooks)
        elif hooks_kind == "link-dangling":
            os.symlink("no-such-directory", hooks)
        elif hooks_kind == OUTSIDE_KIND:
            os.symlink(outside, hooks)
        else:
            self.assertEqual(hooks_kind, "absent")

    def test_generator_count(self):  # the product of the dimensions, counted by hand above
        cells = g_cells()
        self.assertEqual((len(cells), len(set(cells))), (G_COUNT, G_COUNT))
        self.assertEqual(G_COUNT, 65)
        self.assertEqual(sum(1 for c in cells if not c[0]), 49)
        got = [g_expected(*c) for c in cells]
        self.assertEqual((sum(1 for p, c in got if p), sum(1 for p, c in got if c), sum(1 for p, c in got if not p and not c)),
                         (G_LINES, G_CONFLICTS, G_NEITHER))
        self.assertEqual((G_LINES, G_CONFLICTS, G_NEITHER), (35, 21, 9))
        self.assertEqual(G_LINES + G_CONFLICTS + G_NEITHER, G_COUNT)

    def test_kinds_are_what_the_kernel_reports(self):  # the hand table HOOKS_IS_DIR against the real file system
        for hooks_kind in HOOKS_KINDS + (OUTSIDE_KIND,):
            for git_kind in GIT_KINDS:
                with self.subTest(git_kind=git_kind, hooks_kind=hooks_kind), tempfile.TemporaryDirectory(dir=self.tmp) as d:
                    root = os.path.join(d, "r")
                    outside = os.path.join(d, "outside")
                    os.mkdir(outside)
                    shutil.copytree(self.lay["missing"], root, symlinks=True)
                    self.shape(root, git_kind, hooks_kind, outside)
                    self.assertTrue(os.path.isdir(os.path.join(root, ".git")))
                    self.assertEqual(os.path.islink(os.path.join(root, ".git")), git_kind == "link")
                    hooks = os.path.join(root, ".git", "hooks")
                    self.assertEqual(os.path.isdir(hooks), HOOKS_IS_DIR[hooks_kind])
                    mode = os.lstat(hooks).st_mode if os.path.lexists(hooks) else None
                    self.assertEqual(mode is not None, hooks_kind != "absent")
                    self.assertEqual(mode is not None and stat.S_ISFIFO(mode), hooks_kind == "fifo")
                    self.assertEqual(mode is not None and stat.S_ISREG(mode), hooks_kind == "file")
                    self.assertEqual(mode is not None and stat.S_ISLNK(mode), hooks_kind.startswith("link"))

    def test_git_dirs_are_planned_directories(self):  # G1-G4, H: every cell, plan and apply
        cells = g_cells()
        random.Random(SEED).shuffle(cells)
        counts = {"line": 0, "conflict": 0, "neither": 0}
        for git_hooks, git_kind, hooks_kind, key, value in cells:
            label = dict(git_hooks=git_hooks, git_kind=git_kind, hooks_kind=hooks_kind, key=key, value=value)
            with self.subTest(**label), tempfile.TemporaryDirectory(dir=self.tmp) as d:
                root = os.path.join(d, "r")
                outside = os.path.join(d, "outside")
                os.mkdir(outside)
                shutil.copytree(self.lay["missing"], root, symlinks=True)
                self.shape(root, git_kind, hooks_kind, outside)
                self.configure(root, key, value)
                before = ti.snapshot(root)
                answers = self.ans[False] if git_hooks else self.ans_off
                planned, conflicts = g_expected(git_hooks, git_kind, hooks_kind, key, value)
                for sub in ("plan", "apply"):
                    code, out = self.run_cell(sub, root, answers)
                    self.assertEqual(ti.planned_lines(out), planned, (sub, out))
                    if planned:
                        self.assertEqual(code, 1, (sub, out))
                        self.assertEqual(ti.snapshot(root), before, sub)
                    elif conflicts:  # the state-directory conflict is the one line, and nothing is written
                        self.assertEqual(out.splitlines(), ["FAIL init.conflict: " + c for c in conflicts], sub)
                        self.assertEqual(code, 1, (sub, out))
                        self.assertEqual(ti.snapshot(root), before, sub)
                counts["line" if planned else "conflict" if conflicts else "neither"] += 1
        self.assertEqual(counts, {"line": G_LINES, "conflict": G_CONFLICTS, "neither": G_NEITHER})


# --- row C: the ``index`` cells U-1 refuses that are also a planned path -------------------------------------------------
# By hand, per (layout, ci) the values of ``ti.matrix_cells()`` (the column paths and their proper ancestors) that fold to a
# planned path and that U-1 (``ti.u1_refused``) refuses, each in 2 spellings (exact, upper case):
#   (missing, no ci): config.yml, CLAUDE.md, .gitignore, .claude/settings.json, .git/hooks/pre-commit, .git/hooks/pre-push
#       (planned files) and .strict-delivery, .claude (planned directories) = 8 values; ``.git`` and ``.git/hooks`` are no
#       U-1 cells on this layout (the hooks directory exists);
#   (missing, ci): the workflow file, ``.github/workflows`` and ``.github`` = 3 values;
#   (installed, no ci): the two hook files = 2 values (``.git/hooks`` exists);
#   (nodir, no ci): the two hook files and ``.git/hooks`` (the hooks directory is absent: U-1 refuses it) = 3 values.
# 16 values x 2 spellings = 32 runs, of which 10 are planned directories (.strict-delivery, .claude; .github/workflows,
# .github; .git/hooks on nodir: 5 values x 2) and 22 are planned files (the rule for ``index`` reads directories only).
C_BY_LAYOUT = {("missing", False): 16, ("missing", True): 6, ("installed", False): 4, ("nodir", False): 6}
C_COUNT, C_DIRECTORIES = 32, 10


def c_runs():
    """``[(value, layout, ci, planned kind)]``: the runs of ``ti.matrix_cells()`` with row ``index`` that ``ti.u1_refused``
    refuses and whose value folds, under the ASCII map, to a planned directory or a planned file of that layout."""
    down = ti._MATRIX_DOWN
    out = []
    for (row, value, layout, ci), _labels in sorted(ti.matrix_cells().items()):
        if row != "index" or not ti.u1_refused(value, layout, ci):
            continue
        folded = value.translate(down)
        directories = [d.translate(down) for d in ti.B_DIRS + (ti.B_CI_DIRS if ci else ())]
        files = [f.translate(down) for f in ti.B_FILES + ((ti.MATRIX_CI,) if ci else ())]  # CLAUDE.md folds to claude.md
        if folded in directories:
            out.append((value, layout, ci, "directory"))
        elif folded in files:
            out.append((value, layout, ci, "file"))
    return out


class TestOneLinePerFault(Fixture):
    """Row C (d3-fr1-56, d3-fr1-57): U-1's line names the path, so ``_doctor_planned`` adds none."""

    def test_members_and_hand_oracle(self):
        runs = c_runs()
        self.assertEqual((len(runs), len(set(runs))), (C_COUNT, C_COUNT))
        self.assertEqual(sum(1 for r in runs if r[3] == "directory"), C_DIRECTORIES)
        per_layout = {}
        for _value, layout, ci, _kind in runs:
            per_layout[(layout, ci)] = per_layout.get((layout, ci), 0) + 1
        self.assertEqual(per_layout, C_BY_LAYOUT)
        for value, layout, ci, kind in runs:
            with self.subTest(value=value, layout=layout, ci=ci):
                self.assertEqual(ti.planned_refusals("index", value, layout, ci), [])  # why no other test ran these runs
                # what a second line would be: the oracle on the path as spelled names the planned directory (an upper-case
                # spelling is another path to it; a planned file is no rule for ``index``)
                again = ti.planned_refusals("index", value, layout, ci, exact=True)
                self.assertEqual(len(again), 1 if kind == "directory" and value == value.lower() else 0, again)

    def test_u1_line_alone(self):  # every member: plan and apply exit 1, U-1's line, no planned line, nothing written
        runs = c_runs()
        random.Random(SEED).shuffle(runs)
        for value, layout, ci, kind in runs:
            with self.subTest(value=value, layout=layout, ci=ci, kind=kind), tempfile.TemporaryDirectory(dir=self.tmp) as d:
                root = os.path.join(d, "r")
                shutil.copytree(self.lay[layout], root, symlinks=True)
                self.configure(root, "index", value)
                before = ti.snapshot(root)
                for sub in ("plan", "apply"):
                    code, out = self.matrix_main(self.fw, self.ans, sub, root, ci)
                    self.assertEqual(code, 1, (sub, out))
                    self.assertIn("FAIL init.conflict: %s: two writes name the same path" % value, out.splitlines())
                    self.assertEqual(ti.planned_lines(out), [], (sub, out))
                    self.assertEqual([ln for ln in out.splitlines() if "(paths.index)" in ln], [], (sub, out))
                    self.assertEqual(ti.snapshot(root), before, sub)


class TestQuestionsConfigLink(ti.Base):
    """F-20261212-4gip through the ``questions`` entry point (final review A1, 4d4-b-98 and 4d4-b-99): since 4cb7bcd
    ``_load_config`` refuses a ``.strict-delivery/config.yml`` that is a symlink resolving to a valid config outside the root,
    as ``doctor.input`` does (``FAIL doctor.input: ... is a symlink``), and ``init.questions`` calls it. The root and the
    target lie in the test's own sandbox (``self.tmp``, a mkdtemp). The expected text is written by hand from the record."""

    TEXT = ".strict-delivery/config.yml: is a symlink; run /strict-delivery:doctor and /strict-delivery:upgrade"

    def valid_config(self, directory, name):
        return helpers.write_record(directory, name, {"schema": "config/2", "framework_version": "0.0.0",
                                                      "profile": "standard", "commands": ti.answers()["commands"]})

    def test_link_to_valid_config_is_refused(self):
        real = self.valid_config(self.tmp, "cfg.yml")  # outside the root
        os.mkdir(os.path.join(self.root, ".strict-delivery"))
        link = os.path.join(self.root, ".strict-delivery", "config.yml")
        os.symlink(real, link)
        with open(real, "rb") as fh:
            target_before = fh.read()
        before = ti.snapshot(self.root)
        with self.assertRaises(init.InitError) as caught:
            init.questions(self.root)
        self.assertEqual(caught.exception.ident, "init.config")
        self.assertEqual(caught.exception.parts, [self.TEXT])
        self.assertEqual(ti.snapshot(self.root), before)
        with open(real, "rb") as fh:
            self.assertEqual(fh.read(), target_before)

    def test_regular_config_is_accepted(self):  # the control cell: the same content as a regular file
        self.valid_config(self.root, ".strict-delivery/config.yml")
        self.assertIs(init.questions(self.root)["initialised"], True)
