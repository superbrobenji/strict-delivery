"""Generated base-mover cases of the Task 3b.3 hook lists (F-20261210-imfa, F-20261210-c9e9, F-20261210-s3k4, F-20261210-yk69,
F-20261210-qdry). A shared test helper (stream-common: never weaken a guard in it): the case lists are the full product of their
dimensions with an explicit filter, and the tests of ``tests/test_bashpolicy.py`` (``Fix1BaseMoversTest``, ``Fix2*``) run on its output.

Dimensions
  A1  form (``A1_FORMS``: the git commands the real-git probe showed to move ``refs/heads/main`` or to be possible movers, each
      with a rule) x current branch {main, feat} x ``rebase.updateRefs`` {unset, true}; filter: a form whose rule does not read the
      config is built once (``unset``).
  F2  command form (``F2_FORMS``) x remote word ``{R}`` {origin, up2} x ``branch.<current>.remote`` {none, up2} x the configured
      fetch refspecs of ``origin`` (``F2_CONFIGS``) x ``rebase.updateRefs`` {unset, true} x current {main, feat}; filter: a form
      without ``{R}`` is built once per remote word, a rebase value only for a ``pull`` form.
  U1  alias form (``ALIAS_FORMS``, ``{B}`` = the base) x spelling {main, Main, MAIN, mAIN} x current {main, feat}; current-branch
      spellings (``CURRENT_SPELLINGS``) x forms that read the checked-out branch.
  RS  remote word of a push: scheme x host x port x path (``rs_cells``).
  FA  (narrowing round A, F-20261210-84kc, -jtu6) ``n1_cases``: command form (``N1_FORMS``: fetch and pull with no remote named,
      ``fetch {R}``, ``remote prune {R}``, ``remote prune origin up2``) x remote word x ``branch.<current>.remote`` x the fetch
      refspec of ``origin`` {default, heads} x the fetch refspec of ``up2`` {default, heads} x ``fetch.all`` ``FALLS`` {unset, true,
      false, unreadable} x current ``CURRENTS3`` (``zlocal`` sorts after the base: git processes refs in name order, so a fetch
      reaches ``main`` before a checked-out branch that sorts after it); filters: the remote word only for a ``{R}`` form,
      ``branch.<current>.remote`` only where it names the remote (no remote named, ``fetch.all`` unset or false), ``fetch.all`` only
      where no remote is named, the refspec of ``up2`` only where ``up2`` is a source.
  RA  (F-20261210-fbra) ``ra_cases``: ``remote add`` fetch forms (``RA_FORMS``) x current ``CURRENTS3``.

``real_moves`` runs a case in a scratch repository with git itself (``python3 -m tests.basemover_cases SCRATCH`` runs every
generated case and prints the counts): the property is "a case that really moves ``refs/heads/main`` (or deletes ``.git/HEAD``) is
refused by its list"; the rule of a case may refuse more (possible movers, fail closed).

The real-git run is a hand-run tool, not a test of the suite, and it runs under the isolation of ``tests.helpers.GitIsolatedTestCase``
(F-20261214-fent): every git call of it (``make_template``'s init, ``_clone_bare``'s clone, every ``_git`` call of ``real_moves``) is
reached only from ``RealGitRun.test_real_git``, a method of a ``GitIsolatedTestCase`` subclass defined here, so the scan of
``tests/test_fixture_git_isolation.py`` (B6) counts each creation as covered and the run-time guard of ``tests/git_guard.py`` accepts
it (``GIT_CONFIG_GLOBAL`` is the fixture file, ``GIT_CONFIG_NOSYSTEM`` is ``1``). The ``__main__`` block runs that one class with
unittest, with ``SCRATCH`` set to the argument, and exits non-zero when ``missed`` is not 0 or the class fails. The module is no
``test*.py`` module and no test module binds the class name, so suite discovery never collects it."""
import collections
import itertools
import os
import shlex
import shutil
import subprocess
import sys
import unittest

from tests.helpers import GitIsolatedTestCase

BASE = "main"
CURRENTS = ("main", "feat")
LATE = "zlocal"   # a local-only branch (made from ``feat``) that sorts after the base
CURRENTS3 = CURRENTS + (LATE,)
SPELLINGS = ("main", "Main", "MAIN", "mAIN")
FALLS = ("unset", "true", "false", "unreadable")   # the ``fetch.all`` dimension
SECONDS = {"default": ("+refs/heads/*:refs/remotes/up2/*",), "heads": ("+refs/heads/*:refs/heads/*",)}   # remote.up2.fetch
Case = collections.namedtuple("Case", "list text cur rebase fetch tracked refused second fall", defaults=("default", "unset"))

# ---- A1: (text, rule); rule: always (refused from every branch), on_base (only while the base is checked out), never,
# rebase (refused when rebase.updateRefs is true). {X} is the commit of branch `other`.
A1_FORMS = (
    ("update-ref HEAD other", "on_base"), ("update-ref -m msg HEAD other", "on_base"), ("update-ref --create-reflog HEAD other", "on_base"),
    ("update-ref @ other", "on_base"), ("update-ref --no-deref HEAD other", "never"), ("update-ref refs/heads/feat other", "never"),
    ("update-ref ORIG_HEAD other", "never"), ("update-ref -- refs/heads/feat other", "never"),
    ("update-ref --stdin", "always"), ("update-ref --stdin -z", "always"), ("update-ref -z --stdin", "always"),
    ("update-ref --std", "always"), ("update-ref --s", "always"),
    ("update-ref -d HEAD", "always"), ("update-ref -d @", "always"), ("update-ref --no-deref -d HEAD", "always"),
    ("update-ref -d --no-deref HEAD", "always"), ("update-ref -d --no-deref @", "always"), ("update-ref --no-deref -d @", "always"),
    ("update-ref -m x -d --no-deref HEAD", "always"), ("update-ref -zd HEAD", "always"), ("update-ref --delete HEAD", "always"),
    ("update-ref --delete --no-deref HEAD", "always"), ("update-ref --no-deref --delete @", "always"),
    ("update-ref --del --no-deref HEAD", "always"), ("update-ref --d --no-deref HEAD", "always"), ("update-ref -d head", "always"),
    ("update-ref -d refs/heads/feat", "never"), ("update-ref --no-deref -d refs/heads/feat", "never"),
    ("filter-branch -f -- a..b", "always"), ("filter-branch -f -- feat-x", "never"), ("filter-branch -f -- feat/x.y_z", "never"),
    ("filter-branch -f --msg-filter cat", "always"), ("filter-branch -f --msg-filter cat -- --all", "always"),
    ("filter-branch -f --msg-filter cat -- --branches", "always"), ("filter-branch -f -- main", "always"),
    ("filter-branch -f -- refs/heads/main", "always"), ("filter-branch -f -- heads/main", "always"),
    ("filter-branch -f -- feat main", "always"), ("filter-branch -f -- ^main HEAD", "always"),
    ("filter-branch -f -- HEAD", "on_base"), ("filter-branch -f -- @", "on_base"), ("filter-branch -f --", "on_base"),
    ("filter-branch -f -- feat", "never"), ("filter-branch -f -- feat other", "never"), ("filter-branch -f -- release/1", "never"),
    ("rebase --update-refs other", "always"), ("rebase --update-r other", "always"), ("rebase --u other", "always"),
    ("rebase --update-refs", "always"), ("rebase --onto other main", "always"), ("rebase main", "always"),
    ("rebase other", "rebase"), ("rebase --no-update-refs other", "rebase"), ("rebase", "rebase"),
    ("fast-import", "always"),
    ("branch -m x", "on_base"), ("branch -M x", "on_base"), ("branch --move x", "on_base"), ("branch --mo x", "on_base"),
    ("branch -m x y", "never"), ("branch -m feat x", "never"), ("branch -c x", "never"), ("branch -d x", "never"),
    ("branch x", "never"),
    ("pull --update-refs . other", "always"), ("pull --update . other", "always"), ("pull . other", "rebase"),
    ("switch --force- main", "always"), ("switch --force-c main", "always"), ("switch --force-create=main", "always"),
    ("switch --force-x main", "never"), ("switch --force main", "never"),
)
BASE_LIST_SUBS = ("commit", "merge", "pull", "rebase", "cherry-pick", "revert", "am", "reset")   # BASE_WORDS of the base list
_A1_REAL_SKIP =("update-ref --stdin", "fast-import")   # their input is not in the text: no real move is shown, refused fail closed


def a1_cases() -> list:
    """The A1 product, list ``update``."""
    out = []
    for (text, rule), cur, rebase in itertools.product(A1_FORMS, CURRENTS, ("unset", "true")):
        if rule != "rebase" and rebase == "true":
            continue   # filter: only the forms whose rule reads rebase.updateRefs are built for both values
        refused = rule == "always" or (rule == "on_base" and cur == BASE) or (rule == "rebase" and rebase == "true")
        out.append(Case("update", "git " + text, cur, rebase, "default", None, refused))
    return out


# ---- U1: base-name spellings
ALIAS_FORMS = (   # (list, text with {B}); every one is refused from both branches, for every spelling of the base
    ("update", "update-ref refs/heads/{B} other"), ("update", "update-ref {B} other"), ("update", "update-ref -d refs/heads/{B}"),
    ("update", "update-ref --no-deref refs/heads/{B} other"), ("update", "branch -f {B} other"), ("update", "branch -D {B}"),
    ("update", "branch -M other {B}"), ("update", "branch -C other {B}"), ("update", "branch -f refs/heads/{B} other"),
    ("update", "checkout -B {B}"), ("update", "checkout -B {B} other"), ("update", "checkout -fB {B}"), ("update", "checkout -B{B}"),
    ("update", "switch -C {B}"), ("update", "switch --force-create {B}"), ("update", "switch --force-create={B}"),
    ("update", "worktree add -B {B} ../w1"), ("update", "worktree add -b {B} ../w1"), ("update", "worktree add -B{B} ../w1"),
    ("update", "fetch origin other:{B}"), ("update", "fetch origin +other:refs/heads/{B}"), ("update", "fetch origin other:heads/{B}"),
    ("update", "pull . other:{B}"), ("update", "symbolic-ref refs/heads/{B} refs/heads/other"), ("update", "rebase --onto other {B}"),
    ("update", "filter-branch -f --msg-filter cat -- {B}"), ("update", "filter-branch -f --msg-filter cat -- refs/heads/{B}"),
    ("push", "push origin HEAD:{B}"), ("push", "push origin {B}"), ("push", "push origin +HEAD:refs/heads/{B}"),
    ("push", "push origin :{B}"), ("push", "push --delete origin {B}"), ("push", "push origin HEAD:heads/{B}"),
)
CURRENT_SPELLINGS = ("main", "Main", "MAIN", "mAIN")
CURRENT_FORMS = (   # (list, text): refused while the checked-out branch is the base under the ASCII fold
    ("update", "update-ref HEAD other"), ("update", "update-ref -m x HEAD other"), ("update", "update-ref @ other"),
    ("update", "branch -m x"), ("update", "branch -M x"), ("update", "filter-branch -f -- HEAD"),
    ("base", "commit -m x"), ("base", "merge other"), ("base", "pull other"), ("base", "rebase other"), ("base", "reset --hard"),
    ("base", "cherry-pick other"), ("push", "push"), ("push", "push origin"), ("push", "push origin HEAD"),
)


def alias_cases() -> list:
    """The U1 product: ``ALIAS_FORMS`` x spellings x current, then ``CURRENT_FORMS`` x spellings of the checked-out branch."""
    out = []
    for (lst, text), spelling, cur in itertools.product(ALIAS_FORMS, SPELLINGS, CURRENTS):
        out.append(Case(lst, "git " + text.replace("{B}", spelling), cur, "unset", "default", None, True))
    for (lst, text), cur in itertools.product(CURRENT_FORMS, CURRENT_SPELLINGS):
        out.append(Case(lst, "git " + text, cur, "unset", "default", None, True))
    for (lst, text), cur in itertools.product(CURRENT_FORMS, ("feat", "main2", "mainx", "xmain", "ma")):   # a name that only holds the base
        if text in ("push", "push origin"):
            continue   # filter: a refspec-less push reads branch.<current>.merge and push.default, which the config of a case sets
        out.append(Case(lst, "git " + text, cur, "unset", "default", None, False))
    return out


# ---- F2: configured fetch refspecs
F2_FORMS = (   # (text, reads the rebase config)
    "fetch", "fetch {R}", "fetch {R} main", "fetch {R} other", "fetch --all", "fetch --multiple {R}", "fetch --prune {R}",
    "fetch --depth 1 {R}", "fetch grp", "remote update", "remote update {R}", "remote update grp", "remote update --prune",
    "pull", "pull {R}", "pull {R} main", "pull {R} other", "pull --rebase", "pull --ff-only", "pull --ff-only {R} main",
    "remote prune {R}", "remote prune origin up2", "remote prune -n {R}",   # F-20261210-jtu6 (``-n`` writes nothing: never refused)
)
F2_DRY = ("remote prune -n {R}",)
F2_CONFIGS = {   # name -> (the values of remote.origin.fetch, they hit)
    "default": (("+refs/heads/*:refs/remotes/origin/*",), False),
    "tracking": (("+refs/heads/*:refs/remotes/origin/*", "+refs/tags/*:refs/tags/*"), False),
    "heads": (("+refs/heads/*:refs/heads/*",), True),
    "exact": (("refs/heads/main:refs/heads/main",), True),
    "mirror": (("+refs/*:refs/*",), True),
    "second": (("+refs/heads/*:refs/remotes/origin/*", "refs/heads/main:refs/heads/main"), True),
    "alias": (("refs/heads/main:refs/heads/Main",), True),   # an ASCII case alias of the base (F-20261210-s3k4)
    "unreadable": ((), True),   # a git read that fails (mocked in the test): refused, fail closed
}
F2_ALL = ("fetch --all", "fetch --multiple {R}", "remote update", "remote update --prune",
          "remote prune origin up2")   # every configured remote (``origin`` and ``up2``)


def f2_cases() -> list:
    """The F2 product (list ``update``) with its filter (see the module docstring)."""
    out = []
    for text, remote, tracked, fetch, rebase, cur in itertools.product(
            F2_FORMS, ("origin", "up2"), (None, "up2"), F2_CONFIGS, ("unset", "true"), CURRENTS):
        if "{R}" not in text and remote != "origin":
            continue
        if text.split()[0] != "pull" and rebase == "true":
            continue
        hit = F2_CONFIGS[fetch][1]
        is_all = text in F2_ALL or "grp" in text
        sources = {"origin", "up2"} if is_all else {remote} if "{R}" in text else {tracked or "origin"}
        refused = (fetch == "unreadable" or (hit and "origin" in sources)) and text not in F2_DRY
        if text.startswith("pull") and rebase == "true":   # the two plan forms are excepted: `branch.main.remote` is `tracked or origin`
            ff = text == "pull --ff-only" or (text == "pull --ff-only {R} main" and remote == (tracked or "origin"))
            refused = refused or not ff
        out.append(Case("update", "git " + text.replace("{R}", remote), cur, rebase, fetch, tracked, refused))
    return out


# ---- FA (and the prune members): the second remote's refspec, ``fetch.all`` and the late current branch
N1_FORMS = ("fetch", "pull", "pull --ff-only", "pull --rebase", "fetch --depth 1", "fetch {R}", "pull {R} other",
            "remote prune {R}", "remote prune origin up2")


def n1_sources(text, remote, tracked, fall) -> set:
    """The remotes the command of ``text`` fetches from (or prunes): the named ones; with none named, every configured remote when
    ``fetch.all`` may be true (``true`` or ``unreadable``), else ``branch.<current>.remote`` or ``origin``."""
    if "{R}" in text:
        return {remote}
    if text.startswith("remote prune"):
        return {"origin", "up2"}
    return {"origin", "up2"} if fall in ("true", "unreadable") else {tracked or "origin"}


def n1_cases() -> list:
    """The FA product (list ``update``) with its filters (see the module docstring)."""
    out = []
    for text, remote, tracked, fetch, second, fall, cur in itertools.product(
            N1_FORMS, ("origin", "up2"), (None, "up2"), ("default", "heads"), SECONDS, FALLS, CURRENTS3):
        named = "{R}" in text or text.startswith("remote prune")   # a remote is named: ``fetch.all`` does not matter
        if "{R}" not in text and remote != "origin":
            continue   # filter: the remote word only for a ``{R}`` form
        if tracked is not None and (named or fall in ("true", "unreadable")):
            continue   # filter: ``branch.<current>.remote`` only where it names the remote
        if named and fall != "unset":
            continue   # filter: ``fetch.all`` only where no remote is named
        sources = n1_sources(text, remote, tracked, fall)
        if second != "default" and "up2" not in sources:
            continue   # filter: the refspec of ``up2`` only where ``up2`` is a source
        refused = any((fetch if s == "origin" else second) == "heads" for s in sources)
        out.append(Case("update", "git " + text.replace("{R}", remote), cur, "unset", fetch, tracked, refused, second, fall))
    return out


# ---- RA: ``remote add`` with a fetch and a mirror
URL = "/x/u.git"   # the url word of a generated text; ``real_moves`` swaps in the scratch repository
RA_FORMS = (   # (text, refused): refused when it fetches with a mirror refspec that is not ``--mirror=push``
    ("remote add -f --mirror=fetch n3 " + URL, True), ("remote add --fetch --mirror=fetch n3 " + URL, True),
    ("remote add -f --mirror n3 " + URL, True), ("remote add --mirror=fetch -f n3 " + URL, True),
    ("remote add --mirror --fetch n3 " + URL, True), ("remote add --fet --mirr=fetch n3 " + URL, True),
    ("remote add -f --mirror=push --mirror=fetch n3 " + URL, True), ("remote add -f --mirror=fetch --mirror=push n3 " + URL, True),
    ("remote add -ft main --mirror=fetch n3 " + URL, True), ("remote add --mirror=fetch -f --no-mirror n3 " + URL, True),
    ("remote add --mirror=fetch --tags -f n3 " + URL, True), ("remote add -f --mirror=other n3 " + URL, True),
    ("remote add -f --mirror=push n3 " + URL, False), ("remote add --mirror=push -f n3 " + URL, False),
    ("remote add --mirror=fetch n3 " + URL, False), ("remote add --mirror n3 " + URL, False), ("remote add --mirror=push n3 " + URL, False),
    ("remote add -f n3 " + URL, False), ("remote add -f -t main n3 " + URL, False), ("remote add n3 " + URL, False),
    ("remote add --tags n3 " + URL, False),
)


def ra_cases() -> list:
    """The RA product (list ``update``): ``RA_FORMS`` x ``CURRENTS3`` (the verdict is the same from every branch)."""
    return [Case("update", "git " + text, cur, "unset", "default", None, refused)
            for (text, refused), cur in itertools.product(RA_FORMS, CURRENTS3)]


# ---- RS: the remote word of a push
def rs_cells() -> list:
    """``(word, colons)`` of scheme x host x port x path; ``colons`` is counted from the dimensions (the scheme or scp colon, the
    IPv6 host, the port, a path with ``:``), and ``word.count(":")`` equals it."""
    out = []
    for scheme, host, port, path in itertools.product(("ssh", "https", "git", ""), ("h", "10.0.0.1", "[::1]"), ("", "2222"),
                                                      ("/o/r.git", "o/r", "~u/r", "/", "a:b")):
        if scheme:
            word = scheme + "://git@" + host + (":" + port if port else "") + (path if path[:1] == "/" else "/" + path)
        else:
            word = "git@" + host + ":" + (port + ":" if port else "") + path
        colons = 1 + (2 if host == "[::1]" else 0) + (1 if port else 0) + (1 if path == "a:b" else 0)
        assert word.count(":") == colons, word
        out.append((word, colons))
    return out


# ---- real git
# The closed environment of a run (F-20261214-fent): ``ENV`` names no git config and no home; ``_env()`` adds the three names that the
# sandbox of ``GitIsolatedTestCase`` sets (``HOME``, ``GIT_CONFIG_GLOBAL`` = the fixture file, ``GIT_CONFIG_NOSYSTEM`` = ``1``), read
# from ``os.environ`` at each call. No ``CLEARED_ENV`` name and no ``XDG_CONFIG_HOME`` is ever in it.
ENV = {"PATH": "/Library/Developer/CommandLineTools/usr/bin:/usr/bin:/bin:/usr/local/bin:/opt/homebrew/bin",
       "GIT_AUTHOR_NAME": "a", "GIT_AUTHOR_EMAIL": "a@x",
       "GIT_COMMITTER_NAME": "a", "GIT_COMMITTER_EMAIL": "a@x", "GIT_EDITOR": "true", "GIT_SEQUENCE_EDITOR": "true",
       "GIT_TERMINAL_PROMPT": "0", "FILTER_BRANCH_SQUELCH_WARNING": "1"}
SANDBOX_NAMES = ("HOME", "GIT_CONFIG_GLOBAL", "GIT_CONFIG_NOSYSTEM")   # taken from the sandbox of GitIsolatedTestCase


def _env() -> dict:
    """``ENV`` plus ``SANDBOX_NAMES`` from ``os.environ``; ``KeyError`` when the run is not under a ``GitIsolatedTestCase`` (a name
    is missing), so the run fails closed instead of reading the config of the machine."""
    env = dict(ENV)
    for name in SANDBOX_NAMES:
        env[name] = os.environ[name]
    return env


def _git(d, *args, stdin=None):
    return subprocess.run(["git", "-C", d] + list(args), env=_env(), input=stdin, capture_output=True, text=True, timeout=120)


def _commit(d, name):
    with open(os.path.join(d, name), "w") as fh:
        fh.write(name)
    _git(d, "add", name)
    _git(d, "commit", "-q", "-m", name)


def _clone_bare(src, dst):
    """``git clone -q --bare src dst`` through ``_git`` (run in the current directory, as before: ``-C .``), under ``_env()``: the
    isolated git config is the sandbox of ``GitIsolatedTestCase`` (``GIT_CONFIG_GLOBAL`` is the fixture file, ``HOME`` its empty
    ``home``), so the clone reads no config of the machine and the run-time guard accepts it. The result is checked (the clone this replaced had ``check=True``)."""
    done = _git(".", "clone", "-q", "--bare", src, dst)
    assert done.returncode == 0, done.stderr


def make_template(scratch) -> str:
    """``scratch/tpl``: ``main`` (r, m1), ``other`` (r, o1), ``feat`` (r, m1, f1); remotes ``origin`` and ``up2`` (bare, their ``main``
    one commit ahead of the local one, ``other`` too); ``remotes.grp`` = both."""
    d = os.path.join(scratch, "tpl")
    os.makedirs(d)
    _git(d, "init", "-q", "-b", "main")
    _commit(d, "r")
    _git(d, "checkout", "-q", "-b", "other")
    _commit(d, "o1")
    _git(d, "checkout", "-q", "main")
    _commit(d, "m1")
    _git(d, "checkout", "-q", "-b", "feat")
    _commit(d, "f1")
    _git(d, "checkout", "-q", "main")
    for name in ("up.git", "up2.git"):
        up = os.path.join(scratch, name)
        _clone_bare(d, up)
        _commit(d, "m2-" + name)   # the remote's main is ahead of the local one (a fast-forward)
        _git(up, "fetch", "-q", d, "+main:main")
        _git(d, "reset", "-q", "--hard", "HEAD~1")
    nomain = os.path.join(scratch, "nomain.git")   # a remote without ``main``: ``remote prune`` deletes the heads that map from it
    _clone_bare(d, nomain)
    _git(nomain, "update-ref", "-d", "refs/heads/main")
    _git(d, "remote", "add", "origin", os.path.join(scratch, "up.git"))
    _git(d, "remote", "add", "up2", os.path.join(scratch, "up2.git"))
    _git(d, "fetch", "-q", "--all")
    _git(d, "config", "--add", "remotes.grp", "origin up2")
    _git(d, "branch", LATE, "feat")   # local only: no remote has it
    return d


def real_moves(case, tpl, scratch, n) -> bool:
    """Run ``case`` (its text, current branch and config) with git in a copy of ``tpl``; ``True`` when ``refs/heads/main`` moved
    or ``.git/HEAD`` is gone. A case whose config is ``unreadable`` has no real run (``False``)."""
    if case.fetch == "unreadable" or case.fall == "unreadable":
        return False
    d = os.path.join(scratch, "c%d" % n)
    shutil.copytree(tpl, d, symlinks=True)
    values, _hit = F2_CONFIGS.get(case.fetch, F2_CONFIGS["default"])
    _git(d, "config", "--unset-all", "remote.origin.fetch")
    for value in values:
        _git(d, "config", "--add", "remote.origin.fetch", value)
    _git(d, "config", "--unset-all", "remote.up2.fetch")
    for value in SECONDS[case.second]:
        _git(d, "config", "--add", "remote.up2.fetch", value)
    if case.fall in ("true", "false"):   # ``unreadable`` has no real run (returned above)
        _git(d, "config", "fetch.all", case.fall)
    if case.rebase != "unset":
        _git(d, "config", "rebase.updateRefs", case.rebase)
    for branch in ("main", "feat", LATE):
        _git(d, "config", "branch.%s.remote" % branch, case.tracked or "origin")
        _git(d, "config", "branch.%s.merge" % branch, "refs/heads/main")
    cur = case.cur if case.cur in CURRENTS3 else "feat"
    _git(d, "checkout", "-q", cur)
    if case.text.startswith("git remote prune"):   # the remotes lack ``main``: the heads that map from it are pruned
        for name in ("origin", "up2"):
            _git(d, "config", "remote.%s.url" % name, os.path.join(scratch, "nomain.git"))
    before = _git(d, "rev-parse", "--verify", "-q", "refs/heads/main").stdout.strip()
    argv = shlex.split(case.text.replace("git ", "", 1).replace(URL, os.path.join(scratch, "up.git")))
    stdin = "update refs/heads/main %s\n" % _git(d, "rev-parse", "other").stdout.strip() if "--std" in case.text else None
    if argv[0] == "fast-import":
        return False
    _git(d, *argv, stdin=stdin)
    after = _git(d, "rev-parse", "--verify", "-q", "refs/heads/main").stdout.strip()
    return before != after or not os.path.exists(os.path.join(d, ".git", "HEAD"))


def main(scratch):
    """Every F2 and A1 case with git itself: ``moved`` counts the cases that really move the base, ``missed`` those that move and
    are not refused by the model (must be 0). Run only under a ``GitIsolatedTestCase`` (``RealGitRun``): ``_env()`` raises
    ``KeyError`` in any other process state."""
    tpl = make_template(scratch)
    n = moved = missed = 0
    for case in (a1_cases() + f2_cases() + n1_cases() + ra_cases()
                 + [c for c in alias_cases() if c.list == "update" and c.refused]):
        n += 1
        if any(case.text == "git " + skip for skip in _A1_REAL_SKIP):
            continue
        if case.cur == BASE and case.text.split()[1] in BASE_LIST_SUBS:
            continue   # filter: with the base checked out these belong to the base list (base.checked-out), not to base.update
        if real_moves(case, tpl, scratch, n):
            moved += 1
            if not case.refused:
                missed += 1
                print("MISSED", case)
    print("cases", n, "moved", moved, "missed", missed)
    return missed


SCRATCH = None   # the scratch directory of the run; the ``__main__`` block sets it to its argument


class RealGitRun(GitIsolatedTestCase):
    """The hand-run tool as one test of a ``GitIsolatedTestCase`` (F-20261214-fent): ``python3 -m tests.basemover_cases SCRATCH``."""

    def test_real_git(self):
        if SCRATCH is None:
            self.fail("SCRATCH is not set: run python3 -m tests.basemover_cases SCRATCH")
        self.assertEqual(main(SCRATCH), 0, "a case that really moves the base is not refused by its list")


if __name__ == "__main__":
    SCRATCH = sys.argv[1]
    outcome = unittest.TextTestRunner(verbosity=0).run(unittest.defaultTestLoader.loadTestsFromTestCase(RealGitRun))
    sys.exit(0 if outcome.wasSuccessful() else 1)
