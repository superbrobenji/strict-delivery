"""Tests of Task CIdocs (owner 2026-11-29: a pull request that changes only docs runs only the CI it needs; detection by path,
not by a label). Design (coordinator, 2026-11-29): GitHub's own path filters, no script. ``strict-delivery.yml`` runs on a pull
request only when a changed file is not a docs path; ``docs.yml`` runs on a pull request only when a changed file is a docs
path. A pull request that changes both runs both.

The workflows are read as text (as in test_self_adoption). ``runs`` below models the part of GitHub's documented path-filter
semantics that the two lists use: the patterns are read in order, a pattern starting with ``!`` removes the files it matches, any
other pattern adds them, ``**`` matches any characters including ``/``, ``*`` any characters but ``/``; the workflow runs when at
least one changed file is left included, and not at all when no file changed. It does NOT model ``?``, ``+``, ``[]`` (documented
as special), a ``!`` inside a pattern, the documented cap on the files the filter reads (3,000 on github.com: a larger pull
request whose non-matching files lie beyond it may skip the workflow) or how GitHub lists a rename (not documented). Fail closed:
the model refuses a pattern with ``?``, ``+``, ``[``, ``]`` or an inner ``!``, and a test pins that neither workflow has one.
The live check of GitHub's own evaluator is the first docs-only pull request after this merges. The oracle ``is_docs`` is
written by hand from the brief and the controller's fix-round ruling (F1) and never reads the workflows.

Input-domain table (row: input -> verdict -> test):
  P1  every docs path (README.md, LICENSE, each docs root, an *.md elsewhere), generated -> only docs.yml runs -> DocsPathsTest
  P2  every code root (gates/ tests/ skills/ playbook/ profiles/ hooks/ templates/ .claude-plugin/ .claude/ .github/
      .strict-delivery/ except its state/plans/) with an *.md, a non-md, nested, including templates/claude-block.md and
      .claude/skills/strict-delivery-repo/SKILL.md -> only strict-delivery.yml -> ExcludedPathsTest, NearMissTest (F1)
  P3  mixed lists, every docs path with every code path in every order -> both run -> MixedListsTest
  P4  empty change list -> neither runs (GitHub's own rule, nothing to filter); no path is covered by neither workflow, so a
      path nobody tests cannot exist -> test_no_path_is_covered_by_neither_workflow
  P5  a change list holding two paths from different roots (as a move across roots would be, if GitHub lists both names: not
      documented) -> both run; only docs paths -> docs.yml only -> MixedListsTest
  P6  a path with spaces, quotes, a newline -> by its root -> SpacesTest
  P7  case and near-miss names (readme.md, README.MD, Docs/, docsx/, a file named docs, a docs root nested under another
      directory) -> not docs unless the *.md rule says so -> NearMissTest
  P8  the two lists agree: what strict-delivery.yml removes is what docs.yml adds, what it puts back is what docs.yml removes
      -> ListsAgreeTest
  P9  exact text of both trigger blocks and of docs.yml; a push is not filtered; no paths-ignore -> TextPinsTest
  P10 docs.yml's job: the five shards, gates in shard 3, the pull-request job; the brief's modules are in the shards -> DocsJobTest
  F3  no pattern uses ? + [ ] or an inner ! -> test_no_pattern_uses_a_character_the_model_does_not_cover
  T1-T3 (Task C-a.1) every job of both workflows has a literal timeout-minutes within its ceiling; the helper's value rows, K1 and
      K2 (K3 has no exception path) -> TimeoutPinTest
  T1, T2 (Task CI30.4a) the pin reads every workflow file of the directory (three now: mutants.yml has plan, run and summary at
      30 minutes), so a fourth file fails it until its jobs are in CEILING -> TimeoutPinTest
  PC1 numeric text of 4300 and 4301 digits, Unicode look-alikes (no str.lower, int() or exception group here) and BaseException-
      Group (absent on 3.9) -> PC1Test
  H1  path-reading rows (symlink, FIFO, parent swapped, outside the root): the listing of the workflow directory
      (workflow_entries) refuses a symlink to a file, to a directory or to nothing, and a FIFO, named like a workflow, and lists
      a hidden name ``.yml`` -> test_timeout_pin_workflow_file_rule; a workflow file whose bytes are not UTF-8 is a named
      problem, not an unnamed UnicodeDecodeError (F-20261215-tciy) -> the same test
  H2  (F-20261215-f9pa) the real-tree readers of this module and of test_ci_shards (file_text, file_bytes, checked_listing,
      module_problems, workflow_entries) look at every part of the path below the root with ``os.lstat``: a link, a FIFO, a
      directory or a file of the wrong kind, an absent entry and a link as ``.github`` or ``.github/workflows`` are named problems,
      nothing listed or read -> RealTreeReadsTest; a source scan pins that no other read of a path built from REPO or TESTS is left.
      The other hardening rows (two paths equal or nested, a swap between the check and the use, a path outside the root) are not
      applicable: every path is one of the repository's own files, below REPO, and no test writes there."""
import ast
import functools
import itertools
import os
import re
import stat
import tempfile
import unittest

from tests import ci_shards
from tests import test_self_adoption as sa

REPO = sa.REPO
MAIN_WF = sa.WORKFLOW
DOCS_WF = ".github/workflows/docs.yml"
MUTANTS_WF = ".github/workflows/mutants.yml"
WORKFLOW_DIR = ".github/workflows"

# F-20261215-f9pa (stream-common line 49): a test that reads a real directory looks at every entry below the root with os.lstat,
# never following a link, before it lists or opens it. ``file_text``, ``file_bytes`` and ``checked_listing`` are the only readers of
# the real tree in this module and in test_ci_shards (a source scan, RealTreeReadsTest, pins it); each takes the root and a relative
# path with ``/`` between the parts.
NOT_DIRECTORY = "%s: not a real directory (a symbolic link, a file or another entry; no link is followed)"
NOT_FILE = "%s: not a regular file reached without a link (a symbolic link, a directory, a FIFO or another special file)"
CANNOT_LOOK = "%s: cannot be looked at (%s)"


class UnsafePath(ValueError):
    """A path below a root that is not what the reader needs, reached without a link: the message names it."""


def path_problems(root, rel, kind):
    """The first problem of the path ``rel`` below ``root`` as a list of one named message (the root itself is not looked at), or
    []. Every part, the last included, is looked at with ``os.lstat``: each part but the last must be a real directory, the last a
    regular file (``kind`` "file") or a real directory (``kind`` "directory"). A symbolic link (to anything, or to nothing), a FIFO,
    a socket, a device, an entry of the wrong kind and an absent entry are problems, named by the part of the path that failed."""
    parts, walked = rel.split("/"), root
    for i, part in enumerate(parts):
        walked = os.path.join(walked, part)
        label = ascii("/".join(parts[: i + 1]))
        try:
            mode = os.lstat(walked).st_mode
        except OSError as err:
            return [CANNOT_LOOK % (label, type(err).__name__)]
        if i == len(parts) - 1 and kind == "file":
            if not stat.S_ISREG(mode):
                return [NOT_FILE % label]
        elif not stat.S_ISDIR(mode):
            return [NOT_DIRECTORY % label]
    return []


def file_text(root, rel):
    """The UTF-8 text of the regular file ``rel`` below ``root`` (see ``path_problems``); UnsafePath, naming the part, otherwise."""
    problems = path_problems(root, rel, "file")
    if problems:
        raise UnsafePath(problems[0])
    return sa.read_text(os.path.join(root, rel))


def file_bytes(root, rel):
    """The bytes of the regular file ``rel`` below ``root`` (see ``path_problems``); UnsafePath, naming the part, otherwise."""
    problems = path_problems(root, rel, "file")
    if problems:
        raise UnsafePath(problems[0])
    with open(os.path.join(root, rel), "rb") as fh:
        return fh.read()


def checked_listing(root, rel):
    """The sorted entry names of the real directory ``rel`` below ``root`` (see ``path_problems``); UnsafePath otherwise."""
    problems = path_problems(root, rel, "directory")
    if problems:
        raise UnsafePath(problems[0])
    return sorted(os.listdir(os.path.join(root, rel)))


def module_problems(root, names):
    """The named problems of the test modules ``names``: each ``tests/<name>.py`` below ``root`` must be a regular file reached
    without a link (``path_problems``; ``os.path.isfile`` followed a link)."""
    return [problem for name in names for problem in path_problems(root, "tests/%s.py" % name, "file")]


# the owner's list (brief): docs paths, written by hand
DOCS_FILES = ("README.md", "LICENSE")
DOCS_ROOTS = ("docs/", ".strict-delivery/state/plans/", ".superpowers/")
# Fix round 1 (controller ruling F1, 2026-11-29, fail closed): every root that holds code, templates or files that code or tests read
# runs the full workflow, its *.md files included; only .strict-delivery/state/plans/ inside .strict-delivery/ is docs
CODE_ROOTS = ("gates/", "tests/", "skills/", "playbook/", "profiles/", "hooks/", "templates/", ".claude-plugin/", ".claude/", ".github/",
              ".strict-delivery/")

MAIN_ON = [
    "  push:",
    "    branches: [main]",
    "  pull_request:",
    "    types: [opened, synchronize, reopened, ready_for_review]",  # Task C-a.1 (edited on purpose): a draft turned ready runs again
    "    paths:",
    "      - '**'",
    "      - '!README.md'",
    "      - '!LICENSE'",
    "      - '!docs/**'",
    "      - '!.strict-delivery/state/plans/**'",
    "      - '!.superpowers/**'",
    "      - '!**.md'",
    "      - 'gates/**'",
    "      - 'tests/**'",
    "      - 'skills/**'",
    "      - 'playbook/**'",
    "      - 'profiles/**'",
    "      - 'hooks/**'",
    "      - 'templates/**'",
    "      - '.claude-plugin/**'",
    "      - '.claude/**'",
    "      - '.github/**'",
    "      - '.strict-delivery/**'",
    "      - '!.strict-delivery/state/plans/**'",
]
DOCS_ON = [
    "  pull_request:",
    "    paths:",
    "      - 'README.md'",
    "      - 'LICENSE'",
    "      - 'docs/**'",
    "      - '.strict-delivery/state/plans/**'",
    "      - '.superpowers/**'",
    "      - '**.md'",
    "      - '!gates/**.md'",
    "      - '!tests/**.md'",
    "      - '!skills/**.md'",
    "      - '!playbook/**.md'",
    "      - '!profiles/**.md'",
    "      - '!hooks/**.md'",
    "      - '!templates/**.md'",
    "      - '!.claude-plugin/**.md'",
    "      - '!.claude/**.md'",
    "      - '!.github/**.md'",
    "      - '!.strict-delivery/**.md'",
    "      - '.strict-delivery/state/plans/**'",
]
# the brief's test modules that pin docs text: the five shards of the whole suite run them (and the rest), so no list is kept
BRIEF_MODULES = ["test_playbook", "test_breakdown", "test_prompt_learnings", "test_checkpoints_lib", "test_index"]

# docs.yml up to the end of its docs job; the rest of the file is the pull-request job of strict-delivery.yml (a comment and the job)
DOCS_HEAD = (
    "name: strict-delivery-docs\n"
    "\n"
    "# Task CIdocs (owner 2026-11-29): a pull request that changes a docs path runs the gates, the whole test suite on ubuntu with Python 3.13\n"
    "# (the same five shards as strict-delivery.yml, so no list of test modules can drift) and the pull-request job. The list below is the\n"
    "# one strict-delivery.yml removes from its own pull_request filter (a test pins that the two agree); a pull request that changes both\n"
    "# docs and code runs both workflows. A push is never filtered here: it has no trigger.\n"
    "on:\n" + "\n".join(DOCS_ON) + "\n"
    "\n"
    "permissions:\n"
    "  contents: read\n"
    "\n"
    "concurrency:\n"
    "  group: ${{ github.workflow }}-${{ github.event.pull_request.number }}\n"
    "  cancel-in-progress: true\n"
    "\n"
    "jobs:\n"
    "  docs:\n"
    "    runs-on: ubuntu-24.04\n"
    "    timeout-minutes: 30\n"  # Task C-a.1 (edited on purpose; owner D1 (a) 2026-12-14): a literal timeout on the job
    "    strategy:\n"
    # Task CIfailfast (edited on purpose): was fail-fast: false, as in strict-delivery.yml's shard job
    "      fail-fast: ${{ github.event_name == 'pull_request' }}\n"
    "      matrix:\n"
    "        shard: [1, 2, 3, 4, 5]\n"
    "    steps:\n"
    "      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1  # v7.0.1\n"
    "        with:\n"
    "          fetch-depth: 0\n"
    "      - uses: actions/setup-python@6d4fd22b20465ccc0f7354476588e8df7c9ca0e0  # v7.1.0\n"
    "        with:\n"
    "          python-version: \"3.13\"\n"
    "      - run: " + sa.SUITE_UBUNTU + "\n"  # Task CImut.T5 (edited on purpose): this job is ubuntu only: one worker
    "      # the gates run in the lightest shard, as in strict-delivery.yml\n"
    "      - name: Index the generated files\n"
    "        if: ${{ !cancelled() && matrix.shard == 3 }}\n"
    "        run: python -m gates index\n"
    "      - name: Create the local base branch\n"
    "        if: ${{ !cancelled() && matrix.shard == 3 }}\n"
    "        env:\n"
    "          BASE_REF: ${{ github.base_ref }}\n"
    "        run: |\n"
    "          git rev-parse --verify --quiet \"refs/heads/$BASE_REF\" > /dev/null || git branch \"$BASE_REF\" \"origin/$BASE_REF\"\n"
    "      - name: Run the gates\n"
    "        if: ${{ !cancelled() && matrix.shard == 3 }}\n"
    "        run: python -m gates run_all --base origin/${{ github.base_ref }}\n"
    "\n"
    "  # Task P3.1: a pull request is also checked at its head sha, with every integration branch of a program present.\n"
    "  # (the job of strict-delivery.yml, byte for byte: a docs-only pull request that edits the ledger or the plans is still checked)\n")


def is_docs(path):
    """The rule by hand (brief, as ruled in fix round 1): README.md, LICENSE, anything under a docs root (docs/, .superpowers/ and
    .strict-delivery/state/plans/, which wins over the code root .strict-delivery/), any other *.md outside the eleven code roots."""
    if path in DOCS_FILES or path.startswith(DOCS_ROOTS):
        return True
    return path.endswith(".md") and not path.startswith(CODE_ROOTS)


@functools.lru_cache(maxsize=None)
def glob(pattern):
    """GitHub's filter pattern as a full-match regex: ``**`` any characters, ``*`` any but ``/``. The model covers nothing else: GitHub
    documents ``?``, ``+`` and ``[]`` as special, so a pattern that holds one of them, or a ``!`` (the leading negation is removed by
    the caller), is refused here and a test pins that no pattern of either workflow has one (fail closed, no model needed)."""
    if re.search(r"[?+\[\]!]", pattern):
        raise ValueError("the model does not cover %r" % pattern)
    out, i = [], 0
    while i < len(pattern):
        if pattern.startswith("**", i):
            out.append(".*")
            i += 2
        elif pattern[i] == "*":
            out.append("[^/]*")
            i += 1
        else:
            out.append(re.escape(pattern[i]))
            i += 1
    return re.compile("".join(out), re.DOTALL)


def included(patterns, path):
    """Is ``path`` left in by the ordered list ``patterns``."""
    keep = False
    for pat in patterns:
        if pat.startswith("!"):
            if glob(pat[1:]).fullmatch(path):
                keep = False
        elif glob(pat).fullmatch(path):
            keep = True
    return keep


def runs(patterns, changed):
    """Does a workflow with this paths list run for a pull request that changes ``changed``."""
    return any(included(patterns, p) for p in changed)


def patterns_of(text, key="pull_request"):
    """The quoted ``paths`` entries of the ``key:`` trigger, as written (the quotes removed)."""
    out, inside, listing = [], False, False
    for ln in sa.code_lines(text):
        if ln == "  %s:" % key:
            inside = True
        elif inside and re.fullmatch(r"  \S.*", ln):
            break
        elif inside and ln == "    paths:":
            listing = True
        elif inside and listing:
            m = re.fullmatch(r"      - '([^']*)'", ln)
            if not m:
                break
            out.append(m.group(1))
    return out


def trigger_lines(text):
    return sa.top_block(text, "on")


MAIN = patterns_of("\n".join(MAIN_ON) + "\n")
DOCS = patterns_of("\n".join(DOCS_ON) + "\n")

# generated: every directory form x every name form (the full product; no member is unbuildable: these are only strings)
DIRS = (["", "a/", "a/b/", "docsx/", "xdocs/", "Docs/", "DOCS/", "docs /", "my dir/", "a/gates/", "a/docs/", "docs/gates/", "docs/tests/"]
        + list(DOCS_ROOTS) + list(CODE_ROOTS) + [r + "sub/deep/" for r in DOCS_ROOTS + CODE_ROOTS]
        + [r.rstrip("/") + "x/" for r in DOCS_ROOTS + CODE_ROOTS] + [".strict-delivery/state/", ".strict-delivery/playbooks/",
                                                                       ".strict-delivery/mutants/", ".claude/skills/x/",
                                                                       ".claude/skills/strict-delivery-repo/", ".superpowersx/"])
NAMES = ["README.md", "LICENSE", "x.md", "x.py", "x", "x.yml", "my file.md", "my file.py", ".md", "x.MD", "x.md.bak", "x.markdown",
         "readme.md", "License", "LICENSE.md", "a\nb.md", 'q"uote.py', "é.md", "РEADME.md", "x.mdx"]
ALL_PATHS = sorted({d + n for d, n in itertools.product(DIRS, NAMES)})
ALL_PATHS += ["docs", ".superpowers", ".strict-delivery/state/plans", "gates", "tests"]


class ModelTest(unittest.TestCase):
    """The glob model is checked against hand-written cases, so a wrong model cannot pass the rest vacuously."""

    def test_glob_cases(self):
        for pat, path, want in (("**", "a/b.c", True), ("**", "", True), ("docs/**", "docs/a", True), ("docs/**", "docs/a/b/c", True),
                                ("docs/**", "docs", False), ("docs/**", "xdocs/a", False), ("docs/**", "a/docs/x", False),
                                ("**.md", "README.md", True), ("**.md", "a/b/c.md", True), ("**.md", ".md", True),
                                ("**.md", "a.md.bak", False), ("**.md", "a.MD", False), ("**.md", "a\nb.md", True),
                                ("gates/**.md", "gates/x.md", True), ("gates/**.md", "gates/a/x.md", True),
                                ("gates/**.md", "a/gates/x.md", False), ("gates/**.md", "gatesx/x.md", False),
                                ("README.md", "README.md", True), ("README.md", "a/README.md", False),
                                ("README.md", "READMExmd", False), ("a*b", "a/b", False), ("a*b", "axxb", True),
                                (".strict-delivery/**", ".strict-delivery/state/plans/x.md", True),
                                (".claude/**", ".claude-plugin/x.md", False), (".claude-plugin/**", ".claude/x.md", False)):
            self.assertEqual(bool(glob(pat).fullmatch(path)), want, (pat, path))

    def test_the_model_refuses_what_it_does_not_cover(self):  # F3
        for pat in ("a?b", "a+b", "a[b]", "a]", "[a", "a!b", "!a", "a?", "+", "docs/**?"):
            with self.subTest(pat):
                with self.assertRaises(ValueError):
                    glob(pat)
        with self.assertRaises(ValueError):
            included(["**", "!a?"], "a")

    def test_ordered_semantics(self):
        self.assertTrue(included(["**", "!docs/**"], "a.py"))
        self.assertFalse(included(["**", "!docs/**"], "docs/a.py"))
        self.assertTrue(included(["**", "!**.md", "gates/**"], "gates/x.md"))  # put back by a later line
        self.assertFalse(included(["**", "gates/**", "!**.md"], "gates/x.md"))  # a later removal wins
        self.assertFalse(included([], "a"))
        self.assertTrue(runs(["**"], ["a", "b"]))
        self.assertFalse(runs(["**"], []))
        self.assertTrue(runs(["a"], ["b", "a"]))

    def test_the_oracle_cases(self):  # the hand-written rule, on hand-picked paths
        for path, want in (("README.md", True), ("LICENSE", True), ("docs/x.py", True), (".superpowers/a/b", True),
                           (".strict-delivery/state/plans/p/ledger.md", True), ("notes.md", True), ("gates/x.md", False),
                           ("tests/a/x.md", False), ("skills/x/SKILL.md", False), ("playbook/rules.md", False),
                           ("profiles/p.md", False), ("gates/x.py", False), ("docs", False), ("x.py", False), ("readme.md.x", False),
                           ("templates/claude-block.md", False), (".claude/skills/strict-delivery-repo/SKILL.md", False),
                           ("hooks/x.md", False), (".claude-plugin/x.md", False), (".github/x.md", False),
                           (".strict-delivery/x.md", False), (".strict-delivery/playbooks/p.md", False),
                           (".strict-delivery/state/ledger.md", False), (".strict-delivery/state/plans/x.py", True),
                           (".strict-delivery/state/plansx/a.md", False), ("CLAUDE.md", True), ("claude/x.md", True)):
            self.assertIs(is_docs(path), want, path)


class DocsPathsTest(unittest.TestCase):
    def test_docs_paths_run_docs_yml_only(self):  # P1
        docs = [p for p in ALL_PATHS if is_docs(p)]
        for root in DOCS_ROOTS:
            self.assertTrue([p for p in docs if p.startswith(root)], root)
        for p in ("README.md", "LICENSE"):
            self.assertIn(p, docs)
        for p in docs:
            self.assertIs(runs(DOCS, [p]), True, p)
            self.assertIs(runs(MAIN, [p]), False, p)

    def test_all_docs_paths_together(self):  # P1
        docs = [p for p in ALL_PATHS if is_docs(p)]
        self.assertEqual((runs(MAIN, docs), runs(DOCS, docs)), (False, True))


class ExcludedPathsTest(unittest.TestCase):
    def test_code_paths_run_strict_delivery_only(self):  # P2
        code = [p for p in ALL_PATHS if not is_docs(p)]
        for root in CODE_ROOTS:
            self.assertTrue([p for p in code if p.startswith(root) and p.endswith(".md")], root)  # an *.md inside the root
            self.assertTrue([p for p in code if p.startswith(root) and not p.endswith(".md")], root)
        for p in code:
            self.assertIs(runs(MAIN, [p]), True, p)
            self.assertIs(runs(DOCS, [p]), False, p)

    def test_an_md_in_a_code_root_is_code_and_one_beside_it_is_docs(self):  # P2
        for root in CODE_ROOTS:
            self.assertEqual((runs(MAIN, [root + "x.md"]), runs(DOCS, [root + "x.md"])), (True, False), root)
            self.assertEqual((runs(MAIN, [root + "a/b/x.md"]), runs(DOCS, [root + "a/b/x.md"])), (True, False), root)
            sibling = root.rstrip("/") + "x/y.md"
            self.assertEqual((runs(MAIN, [sibling]), runs(DOCS, [sibling])), (False, True), root)
        self.assertEqual((runs(MAIN, ["docs/gates/x.md"]), runs(DOCS, ["docs/gates/x.md"])), (False, True))


class MixedListsTest(unittest.TestCase):
    def test_a_list_with_docs_and_code_runs_both(self):  # P3: the product of every directory form with every directory form
        pairs = 0
        for d1, d2 in itertools.product(DIRS, DIRS):  # the docs member from d1, the code member from d2
            docs = [d1 + n for n in NAMES if is_docs(d1 + n)][:3]
            code = [d2 + n for n in NAMES if not is_docs(d2 + n)][:3]
            for d, c in itertools.product(docs, code):
                pairs += 1
                for order in ([d, c], [c, d], [d, d, c], [d, c, d], [c, d, d]):
                    self.assertEqual((runs(MAIN, order), runs(DOCS, order)), (True, True), order)
        self.assertGreater(pairs, 10000)

    def test_every_root_has_a_mixed_pair(self):  # P3
        for root in DOCS_ROOTS + CODE_ROOTS:
            pair = [root + "x.md", "README.md" if root in CODE_ROOTS else "gates/x.py"]
            self.assertEqual((runs(MAIN, pair), runs(DOCS, pair)), (True, True), pair)

    # P5 (fix round 1, F3): GitHub documents that the filter matches each changed path of the pull request; how it lists a RENAME
    # (both names or only the new one) is not documented, so these two tests assert only the documented part: a change list that
    # holds a docs path and a code path runs both workflows, and one that holds only docs paths runs docs.yml only. The rename
    # question stays an open point of the pull request.
    def test_a_list_holding_a_docs_path_and_a_code_path_from_different_roots_runs_both(self):  # P5
        for old, new in (("docs/a.md", "gates/a.md"), ("gates/g.py", "docs/g.py"), ("README.md", "tests/README.md"),
                         ("docs/a.md", "src/a.py"), (".superpowers/a.md", "playbook/a.md"), ("docs/a.md", "templates/a.md"),
                         (".strict-delivery/state/plans/a.md", ".strict-delivery/a.md")):
            self.assertEqual((runs(MAIN, [old, new]), runs(DOCS, [old, new])), (True, True), (old, new))

    def test_a_list_holding_only_docs_paths_runs_docs_only(self):  # P5
        for old, new in (("docs/a.md", "docs/b.md"), ("docs/a.md", ".superpowers/a.md"), ("README.md", "docs/README.md"),
                         ("a.md", "b/a.md"), (".strict-delivery/state/plans/a.md", "docs/a.md")):
            self.assertEqual((runs(MAIN, [old, new]), runs(DOCS, [old, new])), (False, True), (old, new))

    def test_an_empty_change_list_runs_neither(self):  # P4
        self.assertEqual((runs(MAIN, []), runs(DOCS, [])), (False, False))


class SpacesTest(unittest.TestCase):
    def test_paths_with_spaces_quotes_and_newlines(self):  # P6
        for path, docs in (("docs/my file.md", True), ("my notes.md", True), ("docs/dir with space/x y.py", True),
                           ("gates/my file.md", False), ("gates dir/x.py", False), ("docs /a.py", False),
                           ('docs/we"ird\nname.md', True), ('gates/we"ird\nname.md', False), ("docs/é.md", True)):
            with self.subTest(ascii(path)):
                self.assertIs(is_docs(path), docs)
                self.assertEqual((runs(MAIN, [path]), runs(DOCS, [path])), (not docs, docs))


class NearMissTest(unittest.TestCase):
    def test_case_and_prefix_near_misses(self):  # P7
        for path in ("readme.md.txt", "README.MD", "readme", "License", "LICENSE.txt", "Docs/a.py", "DOCS/a.py", "docsx/a.py", "docs",
                     ".superpowers", ".superpowersx/a.py", ".strict-delivery/state/plans", ".strict-delivery/state/plansx/a.py",
                     ".strict-delivery/state/other.py", ".strict-delivery/config.yml", "a.MD", "a.md.bak", "a.markdown", "a/docs/x.py",
                     "src/docs/x.py"):
            with self.subTest(path):
                self.assertEqual((runs(MAIN, [path]), runs(DOCS, [path])), (True, False))

    def test_the_md_rule_is_for_any_directory_outside_the_code_roots(self):  # P7
        for path in ("a/README.md", "notes/todo.md", "CLAUDE.md", "a/gates/x.md", "docs/tests/x.md", "gatesx/x.md", "claude/x.md",
                     ".githubx/x.md", ".claude-pluginx/x.md", "hooksx/x.md", ".strict-deliveryx/x.md"):
            with self.subTest(path):
                self.assertEqual((runs(MAIN, [path]), runs(DOCS, [path])), (False, True))

    def test_every_code_root_runs_the_full_workflow_even_for_an_md(self):  # F1 (controller ruling): fail closed
        for path in ("templates/claude-block.md", ".claude/skills/strict-delivery-repo/SKILL.md"):  # the two tracked files named by F1
            self.assertEqual((runs(MAIN, [path]), runs(DOCS, [path])), (True, False), path)
        self.assertEqual(len(CODE_ROOTS), 11)
        for root in CODE_ROOTS:  # each root, each of an *.md, a nested *.md, SKILL.md, README.md and a non-md
            for tail in ("x.md", "a/b/x.md", "SKILL.md", "README.md", "x.py", "x.json"):
                with self.subTest(root + tail):
                    self.assertEqual((runs(MAIN, [root + tail]), runs(DOCS, [root + tail])), (True, False))
        for path in (".strict-delivery/playbooks/p.md", ".strict-delivery/state/ledger.md", ".strict-delivery/mutants/t.py"):
            self.assertEqual((runs(MAIN, [path]), runs(DOCS, [path])), (True, False), path)  # only state/plans/ is docs in there
        for path in (".strict-delivery/state/plans/p/ledger.md", ".strict-delivery/state/plans/p/x.py"):
            self.assertEqual((runs(MAIN, [path]), runs(DOCS, [path])), (False, True), path)

    def test_no_pattern_uses_a_character_the_model_does_not_cover(self):  # F3: fail closed
        for name, patterns in (("strict-delivery.yml", MAIN), ("docs.yml", DOCS)):
            for pat in patterns:
                body = pat[1:] if pat.startswith("!") else pat  # `!` only as the leading negation
                self.assertNotRegex(body, r"[?+\[\]!]", (name, pat))
                glob(body)  # the model accepts it (it raises on any character it does not cover)
        for text_pat in MAIN_ON + DOCS_ON:
            if text_pat.startswith("      - "):
                self.assertNotRegex(text_pat[len("      - '"):-1].lstrip("!"), r"[?+\[\]!]", text_pat)

    def test_no_path_is_covered_by_neither_workflow(self):  # P4: the fail-closed default: a path that is not docs runs the full CI
        for p in ALL_PATHS:
            self.assertEqual(runs(MAIN, [p]) or runs(DOCS, [p]), True, p)
            self.assertEqual(runs(MAIN, [p]), not is_docs(p), p)
            self.assertEqual(runs(DOCS, [p]), is_docs(p), p)
        self.assertGreater(len(ALL_PATHS), 800)


class ListsAgreeTest(unittest.TestCase):
    """P8: the two lists are the same list: what strict-delivery.yml removes is what docs.yml adds, and what it puts back
    (the code roots) is what docs.yml removes (their *.md files)."""

    def test_the_lists_are_read_from_the_files(self):
        main = file_text(REPO, MAIN_WF)
        docs = file_text(REPO, DOCS_WF)
        self.assertEqual(patterns_of(main), MAIN)
        self.assertEqual(patterns_of(docs), DOCS)
        self.assertEqual(len(MAIN), 19)  # include all, six removals, eleven put-backs, the plans removal
        self.assertEqual(len(DOCS), 18)  # six additions, eleven removals, the plans addition

    def test_what_main_removes_is_what_docs_adds(self):
        removed = [p[1:] for p in MAIN if p.startswith("!")]
        added = [p for p in DOCS if not p.startswith("!")]
        self.assertEqual(removed, added)
        # in order: the two files, the three docs roots, every *.md, and the plans root again after the .strict-delivery/ put-back
        self.assertEqual(removed, list(DOCS_FILES) + [r + "**" for r in DOCS_ROOTS] + ["**.md", ".strict-delivery/state/plans/**"])

    def test_what_main_puts_back_is_what_docs_removes(self):
        back = [p for p in MAIN if not p.startswith("!") and p != "**"]
        removed = [p[1:] for p in DOCS if p.startswith("!")]
        self.assertEqual(back, [r + "**" for r in CODE_ROOTS])
        self.assertEqual(removed, [r + "**.md" for r in CODE_ROOTS])
        self.assertEqual([p[: -len("**.md")] for p in removed], [p[: -len("**")] for p in back])

    def test_the_order_of_main_is_include_all_remove_docs_put_back(self):
        self.assertEqual(MAIN[0], "**")
        kinds = ["-" if p.startswith("!") else "+" for p in MAIN]
        # include all, remove the six docs patterns, put back the eleven code roots, remove the plans root again (order matters)
        self.assertEqual("".join(kinds), "+" + "-" * 6 + "+" * 11 + "-")
        self.assertEqual(MAIN[-1], "!.strict-delivery/state/plans/**")
        self.assertEqual(MAIN.index(".strict-delivery/**") + 1, len(MAIN) - 1)  # directly after the put-back it narrows


class TextPinsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.main = file_text(REPO, MAIN_WF)
        cls.docs = file_text(REPO, DOCS_WF)

    def test_the_trigger_blocks_byte_for_byte(self):  # P9
        self.assertEqual(trigger_lines(self.main), MAIN_ON)
        self.assertEqual(trigger_lines(self.docs), DOCS_ON)
        self.assertEqual(MAIN_ON, sa.ON_BLOCK)  # the pin in test_self_adoption is the same text

    def test_docs_yml_byte_for_byte(self):  # P9: its own text, then the pull-request job of strict-delivery.yml as it stands
        self.assertEqual(self.docs, DOCS_HEAD + sa.job_text(self.main, "pull-request"))

    def test_a_push_is_not_filtered_and_docs_yml_has_no_push(self):  # P9
        on = trigger_lines(self.main)
        self.assertEqual(on[:2], ["  push:", "    branches: [main]"])  # nothing between the branch line and the pull_request key
        self.assertEqual(on[2], "  pull_request:")
        self.assertNotIn("push", "\n".join(trigger_lines(self.docs)))

    def test_no_paths_ignore_and_no_branches_filter_on_a_pull_request(self):  # P9: paths-ignore cannot re-include a root
        for text in (self.main, self.docs):
            self.assertNotIn("paths-ignore", text)
            self.assertNotIn("tags", "\n".join(trigger_lines(text)))
        self.assertEqual(self.main.count("    paths:\n"), 1)
        self.assertEqual(self.docs.count("    paths:\n"), 1)

    def test_every_pattern_is_quoted_text(self):  # P9: an unquoted * or ! starts a YAML alias or tag
        for lines in (MAIN_ON, DOCS_ON):
            for ln in lines:
                if ln.startswith("      - "):
                    self.assertRegex(ln, r"      - '[^']+'")

    def test_the_two_workflows_do_not_share_a_name(self):  # P9: a group, a check name and a name each
        self.assertEqual(self.main.split("\n")[0], "name: strict-delivery")
        self.assertEqual(self.docs.split("\n")[0], "name: strict-delivery-docs")

    def test_the_pull_request_trigger_is_the_one_both_workflows_use(self):  # P9
        self.assertEqual(sa.top_block(self.docs, "permissions"), ["  contents: read"])
        self.assertEqual(sa.top_block(self.docs, "concurrency"), [
            "  group: ${{ github.workflow }}-${{ github.event.pull_request.number }}", "  cancel-in-progress: true"])


class DocsJobTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.docs = file_text(REPO, DOCS_WF)
        cls.job = sa.job_text(cls.docs, "docs")

    def test_the_job_runs_on_ubuntu_with_python_313(self):  # P10
        self.assertIn("    runs-on: ubuntu-24.04", sa.code_lines(self.job))
        self.assertEqual([st["python-version"] for st in sa.steps(self.job) if "python-version" in st], ['"3.13"'])
        self.assertEqual(sa.flow_items(self.job, "os"), [])  # no OS matrix: no macOS slot
        self.assertEqual(sa.flow_items(self.job, "python-version"), [])
        self.assertEqual(self.docs.count("  docs:\n"), 1)

    def test_the_job_runs_the_same_five_shards_as_the_main_workflow(self):  # P10 (owner addition 2): no module list
        main = file_text(REPO, MAIN_WF)
        self.assertEqual(sa.flow_items(self.job, "shard"), sa.flow_items(sa.job_text(main, "shard"), "shard"))
        self.assertEqual(sa.flow_items(self.job, "shard"), [["1", "2", "3", "4", "5"]])
        runs_ = [st["run"] for st in sa.steps(self.job) if "run" in st]
        # Task CImut.T5 (edited on purpose): the command of the main workflow's shard job, with the workers expression (3 on macOS, 1 on
        # ubuntu) replaced by the ubuntu value 1: this job runs on ubuntu only and has no matrix.os
        main_run = [st["run"] for st in sa.steps(sa.job_text(main, "shard")) if "run" in st][0]
        self.assertEqual(main_run, sa.SUITE)
        self.assertEqual(main_run.replace("${{ " + sa.WORKERS_EXPRESSION + " }}", "1"), runs_[0])
        self.assertEqual(runs_[0], sa.SUITE_UBUNTU)
        self.assertNotIn("matrix.os", self.docs)
        self.assertNotIn("unittest", self.docs)  # no hand-picked list of modules that could drift
        self.assertNotIn("tests.test_", self.docs)

    def test_the_gates_run_in_the_lightest_shard_after_the_suite(self):  # P10 (owner addition 1 for this file too)
        main_shard = sa.job_text(file_text(REPO, MAIN_WF), "shard")
        runs_ = [st["run"] for st in sa.steps(self.job) if "run" in st]
        self.assertEqual(runs_, [sa.SUITE_UBUNTU, "python -m gates index", "|", "python -m gates run_all --base origin/${{ github.base_ref }}"])
        self.assertEqual([st["if"] for st in sa.steps(self.job) if "if" in st], ["${{ !cancelled() && matrix.shard == 3 }}"] * 3)
        self.assertEqual([st["if"] for st in sa.steps(main_shard) if "if" in st][0], "${{ !cancelled() && matrix.shard == 3 }}")  # the same shard
        self.assertEqual(sa.step_order(self.job), ["checkout", "setup-python", "shard", "index", "base", "run_all"])

    def test_the_pull_request_job_is_the_one_of_the_main_workflow(self):  # P10 (owner addition 3)
        main = file_text(REPO, MAIN_WF)
        self.assertEqual(sa.job_text(self.docs, "pull-request"), sa.job_text(main, "pull-request"))
        self.assertIn("python -m gates check streams --branch", sa.job_text(self.docs, "pull-request"))
        self.assertIn("gates check cleanup --plan", sa.job_text(self.docs, "pull-request"))

    def test_the_brief_modules_exist_and_are_in_the_shards(self):  # P10
        listed = ci_shards.list_modules(os.path.join(REPO, "tests"))
        for name in BRIEF_MODULES:
            self.assertIn(name, listed)
        self.assertEqual(module_problems(REPO, BRIEF_MODULES), [])  # each is a regular file reached without a link
        placed = [m for shard in ci_shards.split({n: ci_shards.weight(os.path.join(REPO, "tests"), n) for n in listed}, 5) for m in shard]
        self.assertEqual(sorted(placed), sorted(listed))  # every module, once: the five shards are the whole suite

    def test_actions_are_the_pinned_ones(self):  # P10
        expect = ["%s@%s" % (repo, sa.PINS[repo][0]) for repo in ("actions/checkout", "actions/setup-python")] * 2  # docs job, pr job
        self.assertEqual(sa.uses(self.docs), expect)
        for repo, (sha, tag) in sa.PINS.items():
            self.assertIn("uses: %s@%s  # %s\n" % (repo, sha, tag), self.docs)
        self.assertEqual(sa.steps(self.job)[0]["fetch-depth"], "0")

    def test_the_lightest_shard_is_a_shard_of_the_split(self):  # P10: shard 3 exists; its load is within one module of the lightest
        root = os.path.join(REPO, "tests")
        weights = {n: ci_shards.weight(root, n) for n in ci_shards.list_modules(root)}
        loads = [sum(weights[n] for n in shard) for shard in ci_shards.split(weights, 5)]
        self.assertEqual(len(loads), 5)
        self.assertLessEqual(loads[2] - min(loads), max(weights.values()))  # the greedy split keeps every shard within one module


# ---- Task C-a.1: every job of the two suite workflows has a literal timeout within its ceiling (C-a.2 and CI30.4a reuse these) ----
# The ceilings are written by hand (owner D1 (a), 2026-12-14: the shard job 75 minutes now, 30 after Task CI30.3b; the three jobs of
# mutants.yml 30 minutes each, Task CI30.4a)
CEILING = {(MAIN_WF, "shard"): 75, (MAIN_WF, "gates"): 10, (MAIN_WF, "pull-request"): 15,
           (DOCS_WF, "docs"): 30, (DOCS_WF, "pull-request"): 15,
           (MUTANTS_WF, "plan"): 30, (MUTANTS_WF, "run"): 30, (MUTANTS_WF, "summary"): 30}
TIMEOUT_KEY = "timeout-minutes"
TIMEOUT_LINE = "    timeout-minutes: "  # a job's own key, at four spaces; the text after it is the raw value


def job_names(text):
    """The job names under ``jobs:`` (the keys at two-space indent), in order, as written."""
    rest = text.partition("\njobs:\n")[2]
    return re.findall(r"(?m)^  ([^\s#:][^:\n]*):[ \t]*$", rest)


def job_timeouts(text):
    """Job name -> the raw text after ``    timeout-minutes: `` (comments and quotes kept), or None when the job has no such line."""
    out = {}
    for name in job_names(text):
        raws = [ln[len(TIMEOUT_LINE):] for ln in sa.job_text(text, name).split("\n") if ln.startswith(TIMEOUT_LINE)]
        out[name] = raws[0] if raws else None
    return out


def timeout_problems(path, text, ceiling):
    """One message per problem of the workflow ``text`` of ``path`` against ``ceiling`` (a map of (path, job) to a number of
    minutes), each naming the job (escaped to ASCII): a job with no ceiling, a ceiling with no job, a job defined twice, a job
    whose timeout is absent, repeated or not on its own line, a value that is not a literal ``[1-9][0-9]{0,2}`` (no expression,
    quote, comment or sign), and a number above the ceiling. The digits are read only after the shape is checked, so a value of
    4300 or 4301 digits is only text."""
    problems, names = [], job_names(text)
    want = {job: limit for (p, job), limit in ceiling.items() if p == path}
    for job in sorted(set(n for n in names if names.count(n) > 1)):
        problems.append("%s: job %s is defined more than once" % (ascii(path), ascii(job)))
    for job in sorted(set(names) - set(want)):
        problems.append("%s: job %s has no ceiling" % (ascii(path), ascii(job)))
    for job in sorted(set(want) - set(names)):
        problems.append("%s: job %s is in the ceilings but not in the workflow" % (ascii(path), ascii(job)))
    raws = job_timeouts(text)
    for job in sorted(set(names) & set(want)):
        mentions = [ln for ln in sa.job_text(text, job).split("\n") if TIMEOUT_KEY in ln and not ln.lstrip().startswith("#")]
        raw = raws[job]
        if not mentions:
            problems.append("%s: job %s has no timeout-minutes" % (ascii(path), ascii(job)))
        elif len(mentions) > 1:
            problems.append("%s: job %s names timeout-minutes %d times" % (ascii(path), ascii(job), len(mentions)))
        elif raw is None:
            problems.append("%s: job %s: timeout-minutes is not a line of its own at four spaces of indent" % (ascii(path), ascii(job)))
        elif not re.fullmatch(r"[1-9][0-9]{0,2}", raw):
            problems.append("%s: job %s: timeout-minutes is %s, not a literal number of one to three digits"
                            % (ascii(path), ascii(job), ascii(raw[:20])))
        elif int(raw) > want[job]:
            problems.append("%s: job %s: timeout-minutes %s is above the ceiling %d" % (ascii(path), ascii(job), raw, want[job]))
    return problems


def timeout_fixture(value, job="shard"):
    """A workflow text with one job whose timeout line holds ``value`` (None: no such line)."""
    lines = ["name: fixture", "", "jobs:", "  %s:" % job, "    runs-on: ubuntu-24.04"]
    if value is not None:
        lines.append(TIMEOUT_LINE + value)
    return "\n".join(lines + ["    steps:", "      - run: true", ""])


REFUSED_ENTRY = "%s: workflow entry is not a regular file reached without a link (a symbolic link, a FIFO or another special file)"


def workflow_entries(root):
    """(the workflow files, the refused entries) under ``root``, each as ``.github/workflows/<name>`` sorted. The entries looked
    at are those of the directory itself (GitHub reads none below it) whose name ends in ``.yml`` or ``.yaml`` (GitHub reads
    both; a hidden name ``.yml`` is such a name and is listed like any other). The suffix is read without regard to case
    (``re.I``), so a name that only some reader might take for a workflow (``x.YML``) is covered too (fail closed). Each entry is
    looked at without following a link (``os.lstat``): a regular file is a workflow file; a real directory is neither listed nor
    refused (its files are not read); anything else (a symbolic link to a file, to a directory or to nothing, a FIFO, a socket, a
    device) is refused: it is not a regular file reached without a link, so it is neither read nor ignored and
    ``workflow_problems`` fails on it, naming it. F-20261215-f9pa: the directory itself and its parent (``.github``) are looked at
    with ``os.lstat`` first, before the listing: a link, a file or an absent entry in their place raises UnsafePath, naming it."""
    problems = path_problems(root, WORKFLOW_DIR, "directory")
    if problems:
        raise UnsafePath(problems[0])
    directory = os.path.join(root, WORKFLOW_DIR)
    files, refused = [], []
    for name in sorted(os.listdir(directory)):
        if not re.search(r"\.ya?ml\Z", name, re.I):
            continue
        mode = os.lstat(os.path.join(directory, name)).st_mode
        if stat.S_ISREG(mode):
            files.append("%s/%s" % (WORKFLOW_DIR, name))
        elif not stat.S_ISDIR(mode):
            refused.append("%s/%s" % (WORKFLOW_DIR, name))
    return files, refused


def workflow_files(root):
    """The workflow files under ``root``, as ``.github/workflows/<name>`` sorted: the regular files of the directory itself, reached
    without a link, whose name ends in ``.yml`` or ``.yaml`` (see ``workflow_entries``). A link of that name, to anything, and a
    FIFO or other special file of that name are not listed: ``workflow_problems`` refuses them, naming them (they are neither
    read nor ignored)."""
    return workflow_entries(root)[0]


def workflow_problems(root, ceiling):
    """The problems of every workflow file under ``root`` against ``ceiling``: ``timeout_problems`` of each file, a file that no
    ceiling names (even one with no job), an entry named like a workflow that is not a regular file reached without a link (a
    symbolic link, a FIFO or another special file: refused, naming it), a file that is not UTF-8 (named; ``timeout_problems`` is
    not run on it), a path of the ceilings that has no file, and (alone, nothing
    listed) a workflow directory or a parent of it that is a link, a file or absent (UnsafePath of ``workflow_entries``)."""
    try:
        (files, refused), problems = workflow_entries(root), []
    except UnsafePath as err:
        return [str(err)]
    named = {path for (path, _job) in ceiling}
    for path in files:
        try:
            text = sa.read_text(os.path.join(root, path))
        except UnicodeDecodeError:  # F-20261215-tciy: named, not an unnamed exception (the jobs of an unreadable file are unknown)
            problems.append("%s: workflow file is not UTF-8" % ascii(path))
        else:
            problems.extend(timeout_problems(path, text, ceiling))
        if path not in named:
            problems.append("%s: workflow file has no ceiling" % ascii(path))
    for path in refused:
        problems.append(REFUSED_ENTRY % ascii(path))
    for path in sorted(named - set(files)):
        problems.append("%s: in the ceilings but not a workflow file" % ascii(path))
    return problems


def sandbox(tmp, extra):
    """Fill the directory ``tmp`` (a fresh temporary one: nothing outside it is written) with ``.github/workflows`` holding a
    copy of every real workflow file and the files of ``extra`` ({name: text})."""
    os.makedirs(os.path.join(tmp, WORKFLOW_DIR))
    for path in workflow_files(REPO):
        with open(os.path.join(tmp, path), "w", encoding="utf-8", newline="") as fh:
            fh.write(file_text(REPO, path))
    for name, text in extra.items():
        with open(os.path.join(tmp, WORKFLOW_DIR, name), "w", encoding="utf-8", newline="") as fh:
            fh.write(text)


class TimeoutPinTest(unittest.TestCase):
    def test_every_job_has_a_literal_timeout_within_its_ceiling(self):  # T1: the real files, every workflow the directory holds
        files = workflow_files(REPO)
        self.assertEqual(files, sorted({path for (path, _job) in CEILING}))  # the files and the ceilings name the same workflows
        self.assertEqual(workflow_problems(REPO, CEILING), [])
        for path in files:
            with self.subTest(path):
                text = file_text(REPO, path)
                self.assertEqual(timeout_problems(path, text, CEILING), [])
                self.assertEqual(set(job_timeouts(text)), {job for (p, job) in CEILING if p == path})  # the jobs, both ways
                self.assertNotIn(None, job_timeouts(text).values())
        for job in ("plan", "run", "summary"):  # CI30.4a: the three mutation jobs hold the literal 30
            self.assertEqual(job_timeouts(file_text(REPO, MUTANTS_WF))[job], "30", job)

    def test_timeout_pin_covers_new_workflow(self):  # T1, T2 (CI30.4a rows 2.1-2.3 and H): each fixture directory is its own sandbox
        extra, name = timeout_fixture("5", job="extra"), "extra.yml"
        path = "%s/%s" % (WORKFLOW_DIR, name)
        with tempfile.TemporaryDirectory() as tmp:  # control: a copy of the real directory agrees with CEILING
            sandbox(tmp, {})
            self.assertEqual(workflow_files(tmp), workflow_files(REPO))
            self.assertEqual(workflow_problems(tmp, CEILING), [])
        with tempfile.TemporaryDirectory() as tmp:  # 2.1: a fourth file fails the pin, naming it, until its job is in CEILING
            sandbox(tmp, {name: extra})
            self.assertEqual(workflow_files(tmp), sorted(workflow_files(REPO) + [path]))
            self.assertEqual(workflow_problems(tmp, CEILING),
                             ["'%s': job 'extra' has no ceiling" % path, "'%s': workflow file has no ceiling" % path])
            self.assertEqual(workflow_problems(tmp, {**CEILING, (path, "extra"): 30}), [])  # 2.2: the job is in CEILING
            self.assertEqual(workflow_problems(tmp, {**CEILING, (path, "extra"): 4}),  # (and its ceiling is held to)
                             ["'%s': job 'extra': timeout-minutes 5 is above the ceiling 4" % path])
        with tempfile.TemporaryDirectory() as tmp:  # 2.1: a fourth file with no job at all is a problem too (no ceiling names it)
            sandbox(tmp, {name: "name: fixture\n"})
            self.assertEqual(workflow_problems(tmp, CEILING), ["'%s': workflow file has no ceiling" % path])
        with tempfile.TemporaryDirectory() as tmp:  # a ceiling whose file is gone fails
            sandbox(tmp, {})
            self.assertEqual(workflow_problems(tmp, {**CEILING, (path, "extra"): 30}),
                             ["'%s': in the ceilings but not a workflow file" % path])

    def test_timeout_pin_workflow_file_rule(self):  # T1 (CI30.4a row 2.3): the rule of workflow_files, pinned by what it lists
        # The rule: the regular files of .github/workflows itself, reached without a link, whose name ends in .yml or .yaml
        # (GitHub reads both), case ignored (fail closed); a file of another name, and a real subdirectory (GitHub reads none
        # there), is not a workflow file; a link or special file named like one is refused (below).
        real = workflow_files(REPO)
        for name in ("extra.yaml", "extra.YML", "extra.Yaml"):  # each is covered: its job has no ceiling
            with self.subTest(name), tempfile.TemporaryDirectory() as tmp:
                sandbox(tmp, {name: timeout_fixture("5", job="extra")})
                self.assertEqual(workflow_files(tmp), sorted(real + ["%s/%s" % (WORKFLOW_DIR, name)]))
                problems = workflow_problems(tmp, CEILING)
                self.assertEqual(len(problems), 2, problems)
                self.assertTrue(all("%s/%s" % (WORKFLOW_DIR, name) in m for m in problems), problems)
        for name in ("README.md", "extra.yml.bak", "yml", "extra.yml~"):  # not workflow files: ignored
            with self.subTest(name), tempfile.TemporaryDirectory() as tmp:
                sandbox(tmp, {name: "no jobs here\n"})
                self.assertEqual(workflow_files(tmp), real)
                self.assertEqual(workflow_problems(tmp, CEILING), [])
        with tempfile.TemporaryDirectory() as tmp:  # a subdirectory (even one named like a workflow) and a file below it
            sandbox(tmp, {})
            os.makedirs(os.path.join(tmp, WORKFLOW_DIR, "sub.yml"))
            with open(os.path.join(tmp, WORKFLOW_DIR, "sub.yml", "inner.yml"), "w", encoding="utf-8") as fh:
                fh.write(timeout_fixture("5", job="inner"))
            self.assertEqual(workflow_files(tmp), real)
            self.assertEqual(workflow_problems(tmp, CEILING), [])
        # F-20261215-tciy (stream-common line 49, hardening rows): an entry named like a workflow that is not a regular file
        # reached without a link is refused, naming it, and is neither read nor ignored; a hidden name `.yml` is listed. Each member
        # is built in its own sandbox; the verdicts are written by hand.
        real_name = os.path.basename(real[0])

        def link_to_file(directory, name):
            os.symlink(real_name, os.path.join(directory, name))

        def link_to_directory(directory, name):
            os.makedirs(os.path.join(directory, "sub"))
            os.symlink("sub", os.path.join(directory, name))

        def broken_link(directory, name):
            os.symlink("no-such-target", os.path.join(directory, name))

        def fifo(directory, name):
            os.mkfifo(os.path.join(directory, name))
        for label, name, build in (("symlink to a regular file", "link.yml", link_to_file),
                                   ("symlink to a directory", "dirlink.yml", link_to_directory),
                                   ("broken symlink", "broken.yml", broken_link), ("FIFO", "pipe.yml", fifo)):
            with self.subTest(label), tempfile.TemporaryDirectory() as tmp:
                if build is fifo and not hasattr(os, "mkfifo"):
                    self.skipTest("os.mkfifo is absent on this platform")
                sandbox(tmp, {})
                build(os.path.join(tmp, WORKFLOW_DIR), name)
                self.assertEqual(workflow_files(tmp), real)  # not listed (so not read)
                self.assertEqual(workflow_problems(tmp, CEILING),
                                 ["'.github/workflows/%s': workflow entry is not a regular file reached without a link "
                                  "(a symbolic link, a FIFO or another special file)" % name])
        with self.subTest("hidden name .yml"), tempfile.TemporaryDirectory() as tmp:  # an ordinary name: listed, its job has no ceiling
            sandbox(tmp, {".yml": timeout_fixture("5", job="extra")})
            self.assertEqual(workflow_files(tmp), sorted(real + [".github/workflows/.yml"]))
            self.assertEqual(workflow_problems(tmp, CEILING), ["'.github/workflows/.yml': job 'extra' has no ceiling",
                                                               "'.github/workflows/.yml': workflow file has no ceiling"])
        # non-UTF-8 content (0xff is no byte of UTF-8, so it fails to decode the same on 3.9 and 3.13): a listed file, a named problem
        bad = ".github/workflows/bad.yml"
        with self.subTest("non-UTF-8 content"), tempfile.TemporaryDirectory() as tmp:
            sandbox(tmp, {})
            write_file(os.path.join(tmp, bad), b"\xff\xfe jobs:\n")
            self.assertEqual(workflow_files(tmp), sorted(real + [bad]))
            self.assertEqual(workflow_problems(tmp, CEILING),
                             ["'%s': workflow file is not UTF-8" % bad, "'%s': workflow file has no ceiling" % bad])
            self.assertEqual(workflow_problems(tmp, {**CEILING, (bad, "x"): 30}), ["'%s': workflow file is not UTF-8" % bad])

    def test_the_ceilings_are_the_owner_approved_ones(self):  # T1: D1 (a), 2026-12-14, by hand; CI30.4a: the mutants jobs, 30 each
        self.assertEqual(CEILING, {(".github/workflows/strict-delivery.yml", "shard"): 75,
                                   (".github/workflows/strict-delivery.yml", "gates"): 10,
                                   (".github/workflows/strict-delivery.yml", "pull-request"): 15,
                                   (".github/workflows/docs.yml", "docs"): 30, (".github/workflows/docs.yml", "pull-request"): 15,
                                   (".github/workflows/mutants.yml", "plan"): 30, (".github/workflows/mutants.yml", "run"): 30,
                                   (".github/workflows/mutants.yml", "summary"): 30})

    def test_timeout_pin_accepts_a_literal_within_the_ceiling(self):  # T2
        for value, ceiling in (("1", 30), ("29", 30), ("30", 30), ("75", 75), ("999", 999)):
            with self.subTest(value):
                self.assertEqual(timeout_problems("p.yml", timeout_fixture(value), {("p.yml", "shard"): ceiling}), [])
        self.assertEqual(job_timeouts(timeout_fixture("30")), {"shard": "30"})
        self.assertEqual(job_timeouts(timeout_fixture(None)), {"shard": None})

    def test_timeout_pin_rejects(self):  # T2 and K1: each fixture value through the helper, the problem names the job
        for value, ceiling in ((None, 30), ("0", 30), ("031", 30), ("31", 30), ("76", 75), ("${{ 30 }}", 30), ('"30"', 30),
                               ("30 # x", 30), ("-1", 30), ("+30", 30), ("1e1", 30), ("", 30), ("30 ", 30), ("0x1e", 30),
                               ("٣٠", 30), ("1000", 5000), ("9" * 4300, 30), ("9" * 4301, 30)):
            with self.subTest(value if value is None or len(value) < 40 else "%d digits" % len(value)):
                problems = timeout_problems("p.yml", timeout_fixture(value), {("p.yml", "shard"): ceiling})
                self.assertEqual(len(problems), 1, problems)
                self.assertIn("'shard'", problems[0])
                self.assertTrue(problems[0].isascii())
                self.assertLess(len(problems[0]), 300)  # a long value is cut, not copied

    def test_timeout_pin_rejects_a_job_that_is_not_in_step_with_the_ceilings(self):  # T1: both directions, a repeated key, a nested one
        path = "p.yml"
        self.assertEqual(len(timeout_problems(path, timeout_fixture("5", job="other"), {(path, "shard"): 30})), 2)  # no ceiling, no job
        self.assertEqual(len(timeout_problems(path, timeout_fixture("5"), {(path, "shard"): 30, (path, "gates"): 30})), 1)  # gates: absent
        self.assertEqual(timeout_problems(path, timeout_fixture("5"), {("q.yml", "shard"): 30}),
                         ["'p.yml': job 'shard' has no ceiling"])  # another path's ceiling does not count
        twice = timeout_fixture("5").replace("    steps:", "    timeout-minutes: 6\n    steps:")
        nested = timeout_fixture(None).replace("      - run: true", "      - run: true\n        timeout-minutes: 5")
        for name, text in (("a repeated key", twice), ("a step-level key", nested)):
            with self.subTest(name):
                problems = timeout_problems(path, text, {(path, "shard"): 30})
                self.assertEqual(len(problems), 1, problems)
                self.assertIn("'shard'", problems[0])
        twin = timeout_fixture("5") + "  shard:\n    runs-on: x\n    timeout-minutes: 5\n"
        self.assertTrue(any("more than once" in m for m in timeout_problems(path, twin, {(path, "shard"): 30})))

    def test_timeout_pin_pc1(self):  # T3: K2 (U+1E030 in a job name: escaped in the message); K3 has no exception path here (row noted)
        name = "sh\U0001e030ard"
        for value in (None, "0", "99"):
            with self.subTest(value):
                problems = timeout_problems("p.yml", timeout_fixture(value, job=name), {("p.yml", name): 30})
                self.assertEqual(len(problems), 1, problems)
                self.assertIn(ascii(name), problems[0])
                self.assertIn("\\U0001e030", problems[0])
                self.assertTrue(problems[0].isascii())
        self.assertEqual(timeout_problems("p.yml", timeout_fixture("5", job=name), {("p.yml", name): 30}), [])


READERS = ("open", "os.listdir", "os.scandir", "os.walk", "glob.glob", "os.path.isfile", "os.path.exists", "sa.read_text", "read_text")
REAL_ROOTS = {"REPO", "TESTS"}


def call_name(node):
    """The dotted name of a call's function (``os.path.join``), or just the attribute when the object is no plain name."""
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        base = call_name(node.value)
        return base + "." + node.attr if base else node.attr
    return ""


def real_tree_reads(source):
    """(line, reader) of every call of a file-system reader of READERS whose function or arguments name REPO or TESTS, by an
    ``ast`` scan of ``source``: a read of a path built from the repository root that does not go through ``file_text``,
    ``file_bytes`` or ``checked_listing``."""
    found = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Call) and call_name(node.func) in READERS:
            if REAL_ROOTS & {n.id for n in ast.walk(node) if isinstance(n, ast.Name)}:
                found.append((node.lineno, call_name(node.func)))
    return sorted(found)


def write_file(path, data=b"x\n"):
    with open(path, "wb") as fh:
        fh.write(data)


class RealTreeReadsTest(unittest.TestCase):
    """F-20261215-f9pa (stream-common line 49): the real-tree readers of this module and of test_ci_shards look at every part of
    the path with os.lstat first. Every fixture is built in its own temporary directory (line 65: nothing outside it is touched)."""

    def test_no_read_of_a_path_built_from_the_repository_root_is_left(self):  # H2: the class, by scan (lines 48 and 79)
        for rel in ("tests/test_ci_changes.py", "tests/test_ci_shards.py"):
            with self.subTest(rel):
                self.assertEqual(real_tree_reads(file_text(REPO, rel)), [])

    def test_the_scan_finds_each_form_of_read(self):  # H2: the contradiction of the scan above
        for text in ("os.listdir(os.path.join(REPO, 'x'))", "os.listdir(TESTS)", "open(os.path.join(REPO, 'x'))",
                     "sa.read_text(os.path.join(REPO, p))", "os.path.isfile(os.path.join(TESTS, n))", "os.path.exists(REPO)",
                     "os.walk(REPO)", "glob.glob(REPO + '/*')", "pathlib.Path(REPO).read_text()", "os.scandir(TESTS)"):
            self.assertEqual(len(real_tree_reads(text)), 1, text)
        for text in ("file_text(REPO, 'x')", "file_bytes(REPO, 'x')", "checked_listing(REPO, 'tests')", "open(os.path.join(tmp, 'x'))",
                     "os.listdir(directory)", "x = REPO", "os.path.join(REPO, 'x')"):
            self.assertEqual(real_tree_reads(text), [], text)

    def test_the_workflow_directory_and_its_parent_are_looked_at_without_a_link(self):  # H2: B4a-B4c, the directory and .github
        not_dir = "'%s': not a real directory (a symbolic link, a file or another entry; no link is followed)"
        gone = "'%s': cannot be looked at (FileNotFoundError)"

        def link_workflows(root, copy):  # .github is real, .github/workflows links to a copy that holds every real workflow
            os.makedirs(os.path.join(root, ".github"))
            os.symlink(os.path.join(copy, WORKFLOW_DIR), os.path.join(root, WORKFLOW_DIR))

        def link_github(root, copy):
            os.symlink(os.path.join(copy, ".github"), os.path.join(root, ".github"))

        def broken_workflows(root, copy):
            os.makedirs(os.path.join(root, ".github"))
            os.symlink(os.path.join(copy, "no-such"), os.path.join(root, WORKFLOW_DIR))

        def file_workflows(root, copy):
            os.makedirs(os.path.join(root, ".github"))
            write_file(os.path.join(root, WORKFLOW_DIR))

        def file_github(root, copy):
            write_file(os.path.join(root, ".github"))

        def absent_workflows(root, copy):
            os.makedirs(os.path.join(root, ".github"))

        def absent_github(root, copy):
            pass
        for label, build, want in (("workflows a link", link_workflows, not_dir % ".github/workflows"),
                                   (".github a link", link_github, not_dir % ".github"),
                                   ("workflows a broken link", broken_workflows, not_dir % ".github/workflows"),
                                   ("workflows a regular file", file_workflows, not_dir % ".github/workflows"),
                                   (".github a regular file", file_github, not_dir % ".github"),
                                   ("workflows absent", absent_workflows, gone % ".github/workflows"),
                                   (".github absent", absent_github, gone % ".github")):
            with self.subTest(label), tempfile.TemporaryDirectory() as tmp:
                copy, root = os.path.join(tmp, "copy"), os.path.join(tmp, "root")
                sandbox(copy, {})  # the real workflows: a followed link would list them and find no problem
                os.makedirs(root)
                build(root, copy)
                self.assertEqual(workflow_problems(root, CEILING), [want])  # named, nothing listed
                for call in (workflow_files, workflow_entries):
                    with self.assertRaises(UnsafePath) as caught:
                        call(root)
                    self.assertEqual(str(caught.exception), want)
        with tempfile.TemporaryDirectory() as tmp:  # control: a real .github/workflows is looked at and listed
            sandbox(tmp, {})
            self.assertEqual(workflow_problems(tmp, CEILING), [])

    def test_a_brief_module_that_is_a_link_or_not_a_regular_file_is_refused(self):  # H2: B4d, the fixture twin of the real-tree check
        not_file = "'tests/test_x.py': not a regular file reached without a link (a symbolic link, a directory, a FIFO or another special file)"

        def regular(tests):
            write_file(os.path.join(tests, "test_x.py"))

        def link_to_file(tests):
            os.symlink("test_ok.py", os.path.join(tests, "test_x.py"))

        def broken_link(tests):
            os.symlink("no-such.py", os.path.join(tests, "test_x.py"))

        def directory(tests):
            os.makedirs(os.path.join(tests, "test_x.py"))

        def fifo(tests):
            os.mkfifo(os.path.join(tests, "test_x.py"))

        def absent(tests):
            pass
        for label, build, want in (("a regular file", regular, []), ("a link to a file", link_to_file, [not_file]),
                                   ("a broken link", broken_link, [not_file]), ("a directory", directory, [not_file]),
                                   ("a FIFO", fifo, [not_file]),
                                   ("absent", absent, ["'tests/test_x.py': cannot be looked at (FileNotFoundError)"])):
            with self.subTest(label), tempfile.TemporaryDirectory() as tmp:
                if build is fifo and not hasattr(os, "mkfifo"):
                    self.skipTest("os.mkfifo is absent on this platform")
                tests = os.path.join(tmp, "tests")
                os.makedirs(tests)
                write_file(os.path.join(tests, "test_ok.py"))
                build(tests)
                self.assertEqual(module_problems(tmp, ["test_ok", "test_x"]), want)  # test_ok is fine and names nothing
        with tempfile.TemporaryDirectory() as tmp:  # a link as the tests directory itself
            os.makedirs(os.path.join(tmp, "elsewhere"))
            write_file(os.path.join(tmp, "elsewhere", "test_x.py"))
            os.symlink(os.path.join(tmp, "elsewhere"), os.path.join(tmp, "tests"))
            self.assertEqual(module_problems(tmp, ["test_x"]),
                             ["'tests': not a real directory (a symbolic link, a file or another entry; no link is followed)"])

    def test_the_readers_refuse_every_state_of_a_part_of_the_path(self):  # H2: B4e, reader x state, generated; the verdicts by hand
        not_file = "'d/t': not a regular file reached without a link (a symbolic link, a directory, a FIFO or another special file)"
        not_dir = "'d/t': not a real directory (a symbolic link, a file or another entry; no link is followed)"
        parent = "'d': not a real directory (a symbolic link, a file or another entry; no link is followed)"
        gone = "'d/t': cannot be looked at (FileNotFoundError)"
        readers = (("file_text", lambda root: file_text(root, "d/t"), "file", "x\n"),
                   ("file_bytes", lambda root: file_bytes(root, "d/t"), "file", b"x\n"),
                   ("checked_listing", lambda root: checked_listing(root, "d/t"), "directory", []))
        states = ("regular file", "real directory", "link to a file", "link to a directory", "broken link", "FIFO", "absent",
                  "parent is a link")
        for (name, read, kind, ok), state in itertools.product(readers, states):
            if state == "FIFO" and not hasattr(os, "mkfifo"):  # the filter of the unbuildable members
                continue
            with self.subTest((name, state)), tempfile.TemporaryDirectory() as tmp:
                root, d, t = os.path.join(tmp, "root"), os.path.join(tmp, "root", "d"), os.path.join(tmp, "root", "d", "t")
                os.makedirs(root)
                if state == "parent is a link":  # d links to a real directory that holds a sound t
                    os.makedirs(os.path.join(tmp, "real-d"))
                    if kind == "file":
                        write_file(os.path.join(tmp, "real-d", "t"))
                    else:
                        os.makedirs(os.path.join(tmp, "real-d", "t"))
                    os.symlink(os.path.join(tmp, "real-d"), d)
                else:
                    os.makedirs(d)
                    write_file(os.path.join(tmp, "a-file"))
                    os.makedirs(os.path.join(tmp, "a-directory"))
                    if state == "regular file":
                        write_file(t)
                    elif state == "real directory":
                        os.makedirs(t)
                    elif state == "link to a file":
                        os.symlink(os.path.join(tmp, "a-file"), t)
                    elif state == "link to a directory":
                        os.symlink(os.path.join(tmp, "a-directory"), t)
                    elif state == "broken link":
                        os.symlink(os.path.join(tmp, "no-such"), t)
                    elif state == "FIFO":
                        os.mkfifo(t)
                sound = (kind, state) in (("file", "regular file"), ("directory", "real directory"))
                if sound:
                    self.assertEqual(read(root), ok)
                    continue
                want = parent if state == "parent is a link" else gone if state == "absent" else not_file if kind == "file" else not_dir
                with self.assertRaises(UnsafePath) as caught:
                    read(root)
                self.assertEqual(str(caught.exception), want)


class PC1Test(unittest.TestCase):
    def test_numeric_text_of_4300_and_4301_digits_is_only_text(self):  # PC1
        for digits in (4300, 4301):
            name = "9" * digits
            self.assertEqual((runs(MAIN, ["docs/" + name + ".md"]), runs(DOCS, ["docs/" + name + ".md"])), (False, True))
            self.assertEqual((runs(MAIN, ["gates/" + name + ".md"]), runs(DOCS, ["gates/" + name + ".md"])), (True, False))

    def test_unicode_look_alikes_are_not_docs_by_name(self):  # PC1
        for path in ("РEADME.md.x", "K.py", "docs∕a.py", "dоcs/a.py", "LІCENSE", "a/docs​/x.py"):
            with self.subTest(ascii(path)):
                self.assertEqual((runs(MAIN, [path]), runs(DOCS, [path])), (True, False))
        for path in ("docs/İ.md", "docs/K.py", "K.md", "docs/​"):
            with self.subTest(ascii(path)):
                self.assertEqual((runs(MAIN, [path]), runs(DOCS, [path])), (False, True))

    def test_the_workflows_are_ascii_and_name_no_exception_group(self):  # PC1: BaseExceptionGroup is absent on 3.9
        for rel in (MAIN_WF, DOCS_WF):
            data = file_bytes(REPO, rel)
            self.assertNotIn(b"Exception" + b"Group", data, rel)
            data.decode("ascii")
        self.assertNotIn(b"except " + b"*", file_bytes(REPO, "tests/test_ci_changes.py"))  # this module's own code (not its comments)


if __name__ == "__main__":
    unittest.main()
