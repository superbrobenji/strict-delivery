"""Task 4e.1 child M, fix round 1 (F-20261214-xc2b): the callers of ``managed._inspect`` that reach an absent target below a
directory with no read bit.

The change of F-20261124-gh2i makes ``managed._inspect`` open the directories above an absent component by descriptor, so a
directory with search permission but no read permission (mode 0o300, 0o311 or 0o100) raises ``<path>: cannot read
(Permission denied)`` where the old code said "absent". ``tests.test_managed_overwrite`` runs ``managed.plan`` and
``managed.apply``; this module runs the other callers through their production entry: ``init.main(["plan", ...])`` for
init's five call sites and ``docmove.plan_moves`` for docmove's one.

One generated list (``cells()``): every site variant x each of the three modes, shuffled with ``random.Random(SEED)``. Each
cell builds its own repository in its own ``mkdtemp`` directory below the test's sandbox, sets the mode on the directory
named, runs the production call and checks the exact result. The expected texts are written by hand. Skipped when the
effective user is root (root reads a mode 0o100 directory)."""
import contextlib
import copy
import os
import random
import stat
import tempfile
from unittest import mock

from gates.lib import config, docmove, plugin
from gates.lib.result import GateError
from gates.tools import init
from tests import helpers, test_init as ti
from tests.helpers import git

SEED = 20261214
MODES = (0o300, 0o311, 0o100)
CI = ".github/workflows/strict-delivery.yml"
SETTINGS = ".claude/settings.json"
CONTEXT = ".strict-delivery/context.yml"
SPEC = "docs/superpowers/specs/a.md"
DST = "docs/strict-delivery/specs/a.md"
DEFAULTS = copy.deepcopy(config.DEFAULTS)

# (entry, site, directories to make, directory that gets the mode ("" is the root), path in the line, answers)
# entry "init": init.main(["plan", ...]); "init-late": the same, the mode set just before init's last read of the planned
# paths (the diff loop, init.py :1283: ``managed.plan`` has read every planned path already, so only a change between the two
# reads reaches it); "docmove": docmove.plan_moves.
SITES = (
    ("init", "init.py:138 _read_settings", (".claude",), ".claude", SETTINGS, {}),
    ("init", "init.py:440 _plan_block", (), "", "CLAUDE.md", {}),
    ("init", "init.py:1186 CI_PATH, parent", (".github/workflows",), ".github/workflows", CI, {"ci": True}),
    ("init", "init.py:1186 CI_PATH, grandparent", (".github/workflows",), ".github", CI, {"ci": True}),
    ("init", "init.py:1206 context path", (".strict-delivery",), ".strict-delivery", CONTEXT, {}),
    ("init-late", "init.py:1283 diff loop", (), "", ".strict-delivery/config.yml", {}),
    ("docmove", "docmove.py:146 target, parent", ("docs/strict-delivery/specs",), "docs/strict-delivery/specs", DST, {}),
    ("docmove", "docmove.py:146 target, grandparent", ("docs/strict-delivery/specs",), "docs/strict-delivery", DST, {}),
)
SITE_COUNT = 8  # written by hand: five init sites (the CI site in two depths) plus the late hook and docmove's two depths


def cells():
    out = [(site, mode) for site in SITES for mode in MODES]
    random.Random(SEED).shuffle(out)
    return out


def tree(root):
    """Every path below ``root`` but ``.git``: type, mode and the bytes of a regular file or the text of a link."""
    out = {}
    for d, dirs, files in os.walk(root):
        dirs[:] = sorted(n for n in dirs if n != ".git")
        for n in sorted(dirs + files):
            p = os.path.join(d, n)
            st = os.lstat(p)
            if stat.S_ISLNK(st.st_mode):
                body = os.readlink(p)
            elif stat.S_ISREG(st.st_mode):
                with open(p, "rb") as fh:
                    body = fh.read()
            else:
                body = None
            out[os.path.relpath(p, root)] = (stat.S_IFMT(st.st_mode), stat.S_IMODE(st.st_mode), body)
    return out


class InspectCallers(ti.More):
    def build(self, directories, spec):
        """A repository of its own in its own ``mkdtemp`` directory, with ``directories`` made (empty) and, for docmove, a
        tracked spec file; the first commit is made after the directories exist."""
        root = tempfile.mkdtemp(dir=self.tmp)
        git(root, "init", "-q", "-b", "main")
        self.write_in(root, "r.txt", "x\n")
        if spec:
            self.write_in(root, SPEC, "spec\n")
        for rel in directories:
            os.makedirs(os.path.join(root, rel), exist_ok=True)
            parts = rel.split("/")   # F-20261221-zerofail: every directory makedirs made, not only the leaf, so a umask of 002 leaves no 0o775 parent for the restore to 0o755 to change
            for k in range(1, len(parts) + 1):
                os.chmod(os.path.join(root, *parts[:k]), 0o755)
        helpers.commit_all(root, "c")
        return root

    def run_cell(self, entry, directories, held, path, answers, mode):
        root = self.build(directories, entry == "docmove")
        target = os.path.join(root, held) if held else root
        before = tree(root)
        if entry == "docmove":
            os.chmod(target, mode)
            try:
                with self.assertRaises(GateError) as cm:
                    docmove.plan_moves(root, DEFAULTS)
            finally:
                os.chmod(target, 0o755)
            self.assertEqual(str(cm.exception), "%s: cannot read (Permission denied)" % path)
        else:
            self.put_answers(git_hooks=False, **answers)
            fw = None
            if answers.get("ci"):
                fw = self.make_fw("fw-%s" % os.path.basename(root))
                git(fw, "init", "-q", "-b", "main")
                helpers.commit_all(fw, "c")
            real = init._doctor_existing

            def late(*args, **kwargs):  # the last read of the plan's own state before the diff loop
                got = real(*args, **kwargs)
                os.chmod(target, mode)
                return got
            if entry == "init":
                os.chmod(target, mode)
            try:
                with mock.patch.object(plugin, "framework_dir", return_value=fw) if fw else contextlib.nullcontext():
                    if entry == "init-late":
                        with mock.patch.object(init, "_doctor_existing", side_effect=late):
                            code, out, err = self.run_init("plan", "--root", root, "--answers", self.ans)
                    else:
                        code, out, err = self.run_init("plan", "--root", root, "--answers", self.ans)
            finally:
                os.chmod(target, 0o755)
            self.assertEqual((code, out, err), (1, "FAIL init.input: %s: cannot read (Permission denied)\n" % path, ""))
        self.assertEqual(tree(root), before)  # nothing written, no directory made

    def test_absent_target_below_search_only_directory(self):  # GH-C (F-20261214-xc2b): six init and docmove members x 3 modes
        if os.geteuid() == 0:
            self.skipTest("root reads a directory of mode 0o100, 0o300 and 0o311: the refusal is not reachable")
        cs = cells()
        print("test_managed_inspect_callers: seed %d, %d sites x %d modes = %d cells"
              % (SEED, len(SITES), len(MODES), len(cs)))
        self.assertEqual((len(SITES), len(cs)), (SITE_COUNT, SITE_COUNT * len(MODES)))
        self.assertEqual({m for _, m in cs}, set(MODES))
        for (entry, site, directories, held, path, answers), mode in cs:
            with self.subTest(site=site, mode=oct(mode)):
                self.run_cell(entry, directories, held, path, answers, mode)
