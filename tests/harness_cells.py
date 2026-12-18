"""The generated product of plan Task 3b (F-20261216-g832, owner Q-FRS-1 (a), 2026-12-16; stream-common lines 79 and 113):
index state x work-tree state x merge state, built by git into a copy of a base repository, for every check that reads dirty
paths. The owner's sentence, written by hand and used as the one oracle: ``.claude/settings.json`` is left out only when it
is the work tree's own unstaged, deleted or untracked edit; a staged change (any state of the index that differs from HEAD
at that exact name), merge or not, is judged. So the exact name is in a check's own list of refused paths exactly when
``is_staged(index)``; every other cell leaves it out (or git never lists it).

Nothing here imports the code under test: the module needs only the standard library and git, so a scratch driver can run
the same cells against another tree (the comparison with origin/main). The expectation is never read back from the code.

Index states (7): ``none`` (the file is in HEAD and the index, unchanged), ``none-absent`` (in neither), ``staged-modify``,
``staged-add``, ``staged-delete``, ``assume-unchanged`` and ``skip-worktree`` (the flag set on the unchanged entry). The plan's
eighth cell, "staged and then modified again", is the product cell (``staged-modify``, ``modified``) and is not a state of
its own. Work-tree states (7): ``clean`` (the file is as the index says; absent when the index has no entry), ``modified``,
``deleted``, ``untracked`` (a file the index does not hold), ``symlink``, ``directory`` (a directory at the path, holding one
file) and ``fifo``. Merge states (5): ``none``, ``merge`` (``git merge --no-commit``, MERGE_HEAD), ``cherry-pick-n``
(``git cherry-pick -n``, no marker), ``merge-squash`` (``git merge --squash``, no MERGE_HEAD) and ``sequencer-stop``
(``git cherry-pick a b`` stopped on a conflict).

Unbuildable cells, filtered (``FILTERED``): ``modified`` and ``deleted`` need an index entry, so they are filtered for
``none-absent`` and ``staged-delete``; ``untracked`` needs no index entry, so it is filtered for ``none``, ``staged-modify``,
``staged-add``, ``assume-unchanged`` and ``skip-worktree``. The base repository holding the file in HEAD serves every index
state but ``staged-add`` and ``none-absent`` (``base_for``)."""
import os
import shutil
import subprocess

HARNESS = ".claude/settings.json"   # typed by hand: never read from gitinfo.HARNESS_SETTINGS

INDEX_STATES = ("none", "none-absent", "staged-modify", "staged-add", "staged-delete", "assume-unchanged", "skip-worktree")
WORK_STATES = ("clean", "modified", "deleted", "untracked", "symlink", "directory", "fifo")
MERGE_STATES = ("none", "merge", "cherry-pick-n", "merge-squash", "sequencer-stop")

STAGED = ("staged-modify", "staged-add", "staged-delete")
HAS_ENTRY = ("none", "staged-modify", "staged-add", "assume-unchanged", "skip-worktree")   # the index holds the path
IN_HEAD = ("none", "staged-modify", "staged-delete", "assume-unchanged", "skip-worktree")   # the base repository's HEAD holds it

FILTERED = tuple(
    [(i, w, "no index entry: nothing to modify or delete") for i in ("none-absent", "staged-delete") for w in ("modified", "deleted")]
    + [(i, "untracked", "the index holds the path") for i in HAS_ENTRY])


# The name members plan Task 3b adds to ``harness_spellings`` (tests/test_githooks.py, part 2's file; stream-common line 72):
# encodings, pathspec magic and a trailing slash, as ``(kind, spelling, buildable)`` like that generator's (``buildable`` is
# False for a spelling git cannot hold in an index: ``os.path.normpath(spelling) != spelling``, or a name the file system
# refuses, here the lone surrogate of a byte that is not UTF-8). A check's tests iterate ``harness_spellings() +
# list(EXTRA_SPELLINGS)``; every spelling but the exact name is judged.
EXTRA_SPELLINGS = (
    ("encoding: surrogate-escaped byte", ".claude/settings\udcff.json", False),
    ("encoding: latin-1 letter", ".claude/settings.jsÿon", True),
    ("encoding: zero-width joiner", ".claude/settings.js‍on", True),
    ("pathspec magic: literal", ":(literal).claude/settings.json", True),
    ("pathspec magic: top", ":/.claude/settings.json", True),
    ("trailing slash", ".claude/settings.json/", False),
)


def shown(spelling, who):
    """How a refusal prints ``spelling`` (typed by hand: ``who`` is ``checkpoint``, whose frozen table prints a printable
    character raw and escapes the rest, or ``release``, whose ``_safe`` escapes every non-ASCII character); ASCII is raw."""
    if spelling.isascii():
        return spelling
    table = {
        ".claude/settings\udcff.json": ".claude/settings\\udcff.json",
        ".claude/settings.jsÿon": ".claude/settings.jsÿon" if who == "checkpoint" else ".claude/settings.js\\xffon",
        ".claude/settings.js‍on": ".claude/settings.js\\u200don",
    }
    return table[spelling]


def is_staged(index):
    """The oracle: a staged change of the exact name exists (the owner's sentence: judged everywhere, merge or not)."""
    return index in STAGED


def base_for(index):
    """``"head"`` when the base repository must hold the file in HEAD, else ``"absent"``."""
    return "head" if index in IN_HEAD else "absent"


def cells():
    """Every buildable ``(index, work, merge)``, in a fixed order, the filtered ones left out."""
    skip = {(i, w) for i, w, _why in FILTERED}
    return [(i, w, m) for m in MERGE_STATES for i in INDEX_STATES for w in WORK_STATES if (i, w) not in skip]


def _git(root, *args, check=True):
    env = dict(os.environ)
    env.update({"GIT_AUTHOR_NAME": "Cell", "GIT_AUTHOR_EMAIL": "cell@example.invalid", "GIT_COMMITTER_NAME": "Cell",
                "GIT_COMMITTER_EMAIL": "cell@example.invalid", "GIT_AUTHOR_DATE": "2026-12-16T00:00:00+0000",
                "GIT_COMMITTER_DATE": "2026-12-16T00:00:00+0000"})
    p = subprocess.run(["git", "-C", root] + list(args), env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if check and p.returncode != 0:
        raise AssertionError("cell setup: git %s failed (%d): %s" % (" ".join(args), p.returncode, p.stderr.decode("utf-8", "replace")))
    return p.stdout.decode("utf-8", "surrogateescape")


def _write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)


def _merge_state(dst, merge):
    """Put ``dst`` (a clean checkout on a branch) into ``merge``; the changes are to other files than the settings."""
    branch = _git(dst, "symbolic-ref", "--short", "HEAD").strip()
    _write(os.path.join(dst, "hc_conf.txt"), "base\n")
    _git(dst, "add", "-A")
    _git(dst, "commit", "-q", "-m", "cell base")
    _git(dst, "checkout", "-q", "-b", "hcell-s1")
    _write(os.path.join(dst, "hc_side1.txt"), "side one\n")
    _git(dst, "add", "-A")
    _git(dst, "commit", "-q", "-m", "cell s1")
    _git(dst, "checkout", "-q", "-b", "hcell-s2")
    _write(os.path.join(dst, "hc_conf.txt"), "side two\n")
    _git(dst, "add", "-A")
    _git(dst, "commit", "-q", "-m", "cell s2")
    _git(dst, "checkout", "-q", branch)
    git_dir = os.path.join(dst, ".git")
    if merge == "merge":
        _git(dst, "merge", "--no-commit", "--no-ff", "hcell-s1")
        assert os.path.exists(os.path.join(git_dir, "MERGE_HEAD")), "cell setup: no MERGE_HEAD"
    elif merge == "cherry-pick-n":
        _git(dst, "cherry-pick", "-n", "hcell-s1")
        assert not os.path.exists(os.path.join(git_dir, "MERGE_HEAD")), "cell setup: MERGE_HEAD present"
        assert not os.path.exists(os.path.join(git_dir, "CHERRY_PICK_HEAD")), "cell setup: CHERRY_PICK_HEAD present"
    elif merge == "merge-squash":
        _git(dst, "merge", "--squash", "hcell-s1")
        assert not os.path.exists(os.path.join(git_dir, "MERGE_HEAD")), "cell setup: MERGE_HEAD present"
        assert os.path.exists(os.path.join(git_dir, "SQUASH_MSG")), "cell setup: no SQUASH_MSG"
    elif merge == "sequencer-stop":
        _write(os.path.join(dst, "hc_conf.txt"), "mine\n")
        _git(dst, "add", "-A")
        _git(dst, "commit", "-q", "-m", "cell mine")
        _git(dst, "cherry-pick", "hcell-s1", "hcell-s2", check=False)
        assert os.path.exists(os.path.join(git_dir, "CHERRY_PICK_HEAD")), "cell setup: the cherry-pick did not stop"
        assert not os.path.exists(os.path.join(git_dir, "MERGE_HEAD")), "cell setup: MERGE_HEAD present"
    else:
        raise ValueError(merge)


def make_cell(src, dst, index, work, merge):
    """Copy the base repository ``src`` to ``dst`` and put it into the cell; ``dst`` must not exist."""
    if (index, work) in {(i, w) for i, w, _why in FILTERED}:
        raise ValueError("filtered cell: %s x %s" % (index, work))
    shutil.copytree(src, dst, symlinks=True)
    path = os.path.join(dst, *HARNESS.split("/"))
    if merge != "none":
        _merge_state(dst, merge)
    if index in ("staged-modify", "staged-add"):
        _write(path, "staged\n")
        _git(dst, "add", "--", HARNESS)
    elif index == "staged-delete":
        _git(dst, "rm", "--cached", "-q", "--", HARNESS)
    elif index == "assume-unchanged":
        _git(dst, "update-index", "--assume-unchanged", "--", HARNESS)
    elif index == "skip-worktree":
        _git(dst, "update-index", "--skip-worktree", "--", HARNESS)
    entry = index in HAS_ENTRY
    if work == "clean":
        if not entry and os.path.lexists(path):
            os.remove(path)
    elif work == "modified":
        _write(path, "changed in the work tree\n")
    elif work == "deleted":
        os.remove(path)
    elif work == "untracked":
        if not os.path.lexists(path):
            _write(path, "untracked\n")
    else:
        if os.path.lexists(path):
            os.remove(path)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        if work == "symlink":
            os.symlink("elsewhere.json", path)
        elif work == "directory":
            os.makedirs(path)
            _write(os.path.join(path, "inner.txt"), "inner\n")
        elif work == "fifo":
            os.mkfifo(path)
        else:
            raise ValueError(work)


def status_of_name(dst):
    """Git's own porcelain lines (``XY path``) for the exact name, in git's order; ``[]`` when git lists none."""
    out = _git(dst, "status", "--porcelain=v1", "-z", "--untracked-files=all", "--no-renames", "--ignore-submodules=none")
    return [e for e in out.split("\0") if e and e[3:] == HARNESS]
