"""Task 4d-mutants (stream-common :84, the host and init part): the tests that kill the planted bugs of ``init apply``'s
host step and its closing doctor call that survived the 4d full run (CI mutants run 48459094014 on ee8ca35), and the
two conditions of ``init.py`` that F-20261129-jgqm lists:

* d2-in-873-1: ``return False`` -> ``return True`` after ``_fail("init.protection", [plan.host_error], ...)`` in
  ``_migrate_and_protect`` (the plan could not read the host);
* d2-in-879-1: the same after ``_fail("init.protection", [str(e)], ...)`` (a ``gh`` write call failed);
* d3-ia-7: the doctor call that ends ``apply`` given ``["--root", root]`` instead of ``["--root", real]`` (F-B4p-16);
* 4dm-in-*: ``if plan.moves:`` and the ``_hook_overlap`` caller's ``if extra.hook_names:`` (4d-mutants-host.py).

``apply``'s exit is ``0 if ok and res.ok() else 1`` (init.py ``_run``), so the first two differ from the original only
when doctor passes after the host step failed. The fake ``gh`` below makes that happen as it does on a real host: the
first read fails once (a transient 502) while the repository is already fully protected, or the PUT fails after the
server applied it (the reply was lost), so doctor's own reads see the protection. A second test of each pair has doctor
FAIL too (the exit is 1 under the original and under the mutant: the control that pins the lines). The expected values
are written by hand from plan :4787 (doctor's result is part of the exit) and the init docstrings, never read back from
``init``.

A split from ``tests.test_init_migrate`` (stream-common :94: a module that runs over 20 minutes is not extended). The
fixtures are reused by module alias only (a TestCase imported by name would run again here)."""
import os

from tests import helpers, test_init as ti, test_init_migrate as tim

G_REPO = ti.G_REPO
G_PROT = ti.G_PROT
G_PUT = ti.G_PUT
FAIL_PUT = "FAIL init.protection: gh %s: gh: Forbidden (HTTP 403) (exit 1)" % G_PUT
FAIL_502 = "FAIL init.protection: gh api repos/o/n: gh: transient (HTTP 502) (exit 1)"
FAIL_503 = "FAIL init.protection: gh api repos/o/n: gh: down (HTTP 503) (exit 1)"
DOCTOR_LINES = 15  # a fresh apply with a GitHub remote prints doctor's fifteen lines (ti.DOCTOR_FRESH)


class Fixture(ti.More):
    """``init.main`` on a ``make_repo``-style fixture; the helpers of the migration module (``tests.test_init_migrate``)
    are bound here, its tests stay there."""

    def setUp(self):
        super().setUp()
        self.ghdir = os.path.join(self.tmp, "ghbin")
        os.makedirs(self.ghdir)

    remote = tim.Mig.remote
    mc = tim.Mig.mc
    prepend_path = tim.Mig.prepend_path
    ghlog = tim.Mig.ghlog
    doc_split = tim.Mig.doc_split

    def fails(self, lines):
        return [line for line in lines if line.startswith("FAIL ")]


class HostStep(Fixture):
    """``init.main apply`` with ``protect_base`` on a repository whose origin is GitHub ``o/n``, and a stateful ``gh``."""

    def setUp(self):
        super().setUp()
        self.remote("https://github.com/o/n.git")

    def fake_gh(self, protected=False, read_fails_once=False, put="ok", down=False):
        """A ``gh`` script: the repository is merge-commit only; the protection answers 404 until ``protected`` or a PUT
        took effect, then full protection. ``read_fails_once``: the very first call exits 1 (a 502). ``put``: ``ok`` (it
        applies), ``fail`` (a 403, nothing applied) or ``lost`` (a 403 after the protection was applied). ``down``: every
        call exits 1 with a 503."""
        d = self.ghdir
        for name, text in (("repo.json", ti.repo_json()), ("prot.json", ti.prot_json())):
            with open(os.path.join(d, name), "w", encoding="utf-8") as fh:
                fh.write(text)
        if protected:
            open(os.path.join(d, "put.done"), "w").close()
        lines = ["#!/bin/sh", "D='%s'" % d, 'echo "$*" >> "$D/argv.log"']
        if down:
            lines += ['echo "gh: down (HTTP 503)" >&2', "exit 1"]
        else:
            if read_fails_once:
                lines += ['if [ ! -f "$D/first.done" ]; then touch "$D/first.done"; '
                          'echo "gh: transient (HTTP 502)" >&2; exit 1; fi']
            put_arm = {"ok": 'touch "$D/put.done"; echo "{}"; exit 0',
                       "fail": 'echo "gh: Forbidden (HTTP 403)" >&2; exit 1',
                       "lost": 'touch "$D/put.done"; echo "gh: Forbidden (HTTP 403)" >&2; exit 1'}[put]
            lines += ['case "$*" in',
                      '"%s") /bin/cat "$D/repo.json"; exit 0;;' % G_REPO,
                      '"%s") if [ -f "$D/put.done" ]; then /bin/cat "$D/prot.json"; exit 0; fi; '
                      'echo "gh: Branch not protected (HTTP 404)" >&2; exit 1;;' % G_PROT,
                      '"%s") /bin/cat > /dev/null; %s;;' % (G_PUT, put_arm),
                      "esac", "echo unexpected >&2", "exit 99"]
        with open(os.path.join(d, "gh"), "w", encoding="utf-8") as fh:
            fh.write("\n".join(lines) + "\n")
        os.chmod(os.path.join(d, "gh"), 0o755)
        self.prepend_path(d)

    def apply(self):
        code, out, _ = self.mc("apply", protect=True)
        before, tail = self.doc_split(out)
        return code, out, before, tail

    # --- d2-in-873-1: the plan could not read the host -----------------------------------------------------------------
    def test_in_873_plan_host_error_doctor_passes_exit_is_1(self):  # d2-in-873-1
        self.fake_gh(protected=True, read_fails_once=True)
        code, out, before, tail = self.apply()
        self.assertEqual(before, [FAIL_502] + ti.STATUS_FRESH, out)  # the FAIL line, then the status listing (CD22)
        self.assertEqual(self.ghlog(), [G_REPO, G_REPO, G_PROT])  # init's one failed read, then doctor's two
        self.assertEqual(self.fails(tail), [], out)  # doctor itself passes: it reads a protected repository
        self.assertEqual(len(tail), DOCTOR_LINES, out)
        self.assertTrue(tail[-1].startswith("PASS doctor.protection: "), tail[-1])
        self.assertEqual(code, 1, out)  # the host step failed: apply fails although doctor passes

    def test_in_873_plan_host_error_doctor_fails(self):  # d2-in-873-1 (the control: both fail)
        self.fake_gh(down=True)
        code, out, before, tail = self.apply()
        self.assertEqual(before, [FAIL_503] + ti.STATUS_FRESH + [ti.NOTE_WRITTEN], out)
        self.assertEqual(len(tail), DOCTOR_LINES, out)
        self.assertEqual(tail[-1], "FAIL doctor.protection: cannot read o/n: gh api repos/o/n: gh: down (HTTP 503) (exit 1)")
        self.assertEqual(code, 1, out)

    # --- d2-in-879-1: a gh write call failed ---------------------------------------------------------------------------
    def test_in_879_put_fails_doctor_passes_exit_is_1(self):  # d2-in-879-1
        self.fake_gh(put="lost")
        code, out, before, tail = self.apply()
        self.assertEqual(before, [FAIL_PUT] + ti.STATUS_FRESH, out)
        log = self.ghlog()  # init's three calls (the PUT failed), then doctor's two reads
        self.assertEqual((log[:3], sorted(log[3:])), ([G_REPO, G_PROT, G_PUT], sorted([G_REPO, G_PROT])))
        self.assertEqual(self.fails(tail), [], out)  # the PUT took effect on the host: doctor passes
        self.assertEqual(len(tail), DOCTOR_LINES, out)
        self.assertEqual(code, 1, out)  # the PUT call failed: apply fails although doctor passes

    def test_in_879_put_fails_doctor_fails(self):  # d2-in-879-1 (the control: both fail)
        self.fake_gh(put="fail")
        code, out, before, tail = self.apply()
        self.assertEqual(before, [FAIL_PUT] + ti.STATUS_FRESH + [ti.NOTE_WRITTEN], out)
        self.assertEqual(tail[-1], "FAIL doctor.protection: pull request not required; administrators not enforced")
        self.assertEqual(code, 1, out)

    def test_in_host_step_succeeds_exit_is_0(self):  # the green control of d2-in-873-1 and d2-in-879-1
        self.fake_gh(put="ok")
        code, out, before, tail = self.apply()
        self.assertEqual(before, ti.STATUS_FRESH, out)
        self.assertEqual(self.fails(tail), [], out)
        self.assertEqual(code, 0, out)


class DoctorRoot(Fixture):
    """The doctor call that ends ``apply`` (F-B4p-16) on a root that is not its own real path."""

    def test_ia7_symlink_root_doctor_passes(self):  # d3-ia-7 (the control: a symlink root reads the same tree either way)
        link = os.path.join(self.tmp, "link")
        os.symlink(self.root, link)
        code, out, _ = self.mc("apply", root=link)
        self.assertEqual((code, out.splitlines()[-DOCTOR_LINES:]), (0, ti.DOCTOR_FRESH), out)

    def test_ia7_dotdot_after_symlink_doctor_reads_the_real_path(self):  # d3-ia-7
        """``<tmp>/lnk/../repo`` with ``lnk`` a symlink to ``<tmp>/deep/inner``: the kernel (git, ``realpath``) reads
        ``<tmp>/deep/repo``, the text of the path (``os.path.abspath``, which doctor applies to its ``--root``) reads
        ``<tmp>/repo``, a directory that does not exist. Doctor must be given the real path."""
        deep = os.path.join(self.tmp, "deep")
        os.makedirs(os.path.join(deep, "inner"))
        os.symlink(os.path.join(deep, "inner"), os.path.join(self.tmp, "lnk"))
        moved = os.path.join(deep, "repo")
        os.rename(self.root, moved)
        self.assertFalse(os.path.exists(os.path.join(self.tmp, "repo")))
        code, out, _ = self.mc("apply", root=os.path.join(self.tmp, "lnk", "..", "repo"))
        self.assertEqual((code, out.splitlines()[-DOCTOR_LINES:]), (0, ti.DOCTOR_FRESH), out)
        self.assertTrue(os.path.isfile(os.path.join(moved, ".strict-delivery", "config.yml")))
        self.assertFalse(os.path.exists(os.path.join(self.tmp, "repo")))  # nothing was written at the lexical path


class Conditions(Fixture):
    """The two ``init.py`` conditions of F-20261129-jgqm (4d-mutants-host.py, ids 4dm-in-*): ``if plan.moves:`` of
    ``_migrate_and_protect`` and ``if extra.hook_names:`` before the ``_hook_overlap`` call of the ``index`` and
    ``receipts`` keys in ``_build``."""

    docs = tim.Mig.docs

    def test_moves_run_when_planned(self):  # 4dm-in-moves: the migration step runs exactly when the plan holds moves
        self.docs()
        code, out, _ = self.mc("apply", migrate=True)
        self.assertEqual(code, 0, out)
        self.assertTrue(os.path.isfile(os.path.join(self.root, ti.SPEC_NEW)), out)
        self.assertTrue(os.path.isfile(os.path.join(self.root, ti.PLAN_NEW)), out)
        self.assertFalse(os.path.exists(os.path.join(self.root, ti.SPEC_OLD)), out)
        self.assertFalse(os.path.exists(os.path.join(self.root, ti.PLAN_OLD)), out)

    def test_moves_not_run_when_migrate_is_false(self):  # 4dm-in-moves (the control): a no-migrate answer moves nothing
        self.docs()
        code, out, _ = self.mc("apply", migrate=False)
        self.assertEqual(code, 0, out)
        self.assertTrue(os.path.isfile(os.path.join(self.root, ti.SPEC_OLD)), out)
        self.assertFalse(os.path.exists(os.path.join(self.root, ti.SPEC_NEW)), out)

    def index_at(self, value, git_hooks=True):
        """The conflict lines ``plan`` prints for ``paths.index: value`` (exit 1), or ``None`` when it exits 0."""
        helpers.write_record(self.root, ".strict-delivery/config.yml", {
            "schema": "config/2", "framework_version": "0.0.0", "profile": "standard",
            "commands": ti.answers()["commands"], "paths": {"index": value}})
        self.put_answers(git_hooks=git_hooks)
        code, out, _ = self.run_init("plan", "--root", self.root, "--answers", self.ans)
        return code, out

    def test_hook_overlap_for_index_when_hooks_are_planned(self):  # 4dm-in-hooks: the index key equals a planned hook file
        for hook in ("pre-commit", "pre-push"):
            value = ".git/hooks/" + hook
            code, out = self.index_at(value)
            self.assertEqual((code, out), (1, "FAIL init.conflict: %s: two writes name the same path\n" % value), hook)

    def test_no_hook_overlap_when_no_hooks_are_planned(self):  # 4dm-in-hooks (the control): git_hooks false plans no hook file
        os.rename(os.path.join(self.root, ".git", "hooks"), os.path.join(self.root, ".git", "hooks.old"))
        code, out = self.index_at(".git/hooks", git_hooks=False)
        self.assertEqual(code, 0, out)
