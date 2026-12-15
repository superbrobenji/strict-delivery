"""Tests of Task CIdocs (owner 2026-11-29: a pull request that changes only docs runs only the CI it needs; detection by path,
not by a label). Design (coordinator, 2026-11-29): GitHub's own path filters, no script. ``strict-delivery.yml`` runs on a pull
request only when a changed file is not a docs path; ``docs.yml`` runs on a pull request only when a changed file is a docs
path. A pull request that changes both runs both.

The workflows are read as text (as in test_self_adoption). ``runs`` below models the part of GitHub's documented path-filter
semantics that the two lists use: the patterns are read in order, a pattern starting with ``!`` removes the files it matches, any
other pattern adds them, ``**`` matches any characters including ``/``, ``*`` any characters but ``/``; the workflow runs when at
least one changed file is left included, and not at all when no file changed. It does NOT model ``?``, ``+``, ``[]`` (documented
as special), a ``!`` inside a pattern, the documented cap on the files the filter reads (3,000 on github.com: a larger pull
request whose non-matching files lie beyond it may skip the workflow) or how GitHub lists a rename (not documented; tests.ci_changes no
longer reads the old name of a rename or a deleted name, --diff-filter=d, so that gap cannot cause a skip). Fail closed:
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
  P10 docs.yml's jobs: changes, the docs job (the five shards, after changes), docs-gates (the gates, always), the pull-request job;
      the brief's modules are in the shards -> DocsJobTest (Task C-a.2: the gates left shard 3 for their own job)
  F3  no pattern uses ? + [ ] or an inner ! -> test_no_pattern_uses_a_character_the_model_does_not_cover
  T1-T3 (Task C-a.1) every job of both workflows has a literal timeout-minutes within its ceiling; the helper's value rows, K1 and
      K2 (K3 has no exception path) -> TimeoutPinTest
  PC1 numeric text of 4300 and 4301 digits, Unicode look-alikes (no str.lower, int() or exception group here) and BaseException-
      Group (absent on 3.9) -> PC1Test
  H1  path-reading rows (symlink, FIFO, parent swapped, outside the root): not applicable to the models above, nothing there opens
      a path: the workflows hold patterns and the test models read the workflow text. The one path tests.ci_changes reads from
      its input is GITHUB_OUTPUT (row C6 below).

Task C-a.2 (tests of tests/ci_changes.py; each row is run on 3.9 and 3.13 by CI; the generators of C1 and C3 are the dimension
tuples GEN_* and NAME_* below, their member counts are asserted):
  C1  path x pattern, generated: every supported form (each optionally negated) x ALL_PATHS -> the model ``included`` above, and
      the hand oracle ``is_docs`` for the real lists -> test_matcher_generated
  C2  changed sets (docs only, code only, mixed, empty, only the plans root) -> true, false, false, true, true -> test_suite_decision
  C2b more than 3000 changed paths (GitHub's path filter reads only the first 3000) -> true and a stderr line; 3000 or fewer unchanged
      -> test_more_than_3000_files_run_the_suite
  C3  names, generated (spaces, quotes, newline, non-UTF-8, surrogate-escaped, case variants, pathspec magic) -> exact and
      case-sensitive; non-UTF-8 -> true -> test_names_generated
  C4  unsupported patterns and shapes of the list -> true and a stderr line naming the entry -> test_unknown_pattern_runs_suite
  C5  git failures (the git seam, and a real git) -> true -> test_git_failure_runs_suite, RealGitTest
  C6  GITHUB_OUTPUT refused (a symbolic link) -> exit 1, nothing written; the docs job still runs -> test_output_refusal_fails_closed
      (a relative path: exit 1, the ERROR line, under a tripwire on the writer's os.open -> test_a_relative_output_path_is_refused,
      test_the_tripwire_refuses_a_create_outside_the_sandbox)
  C7  exact types and K1-K3 -> exit 2, refused, literal, true -> test_ci_changes_pc1_and_types
  C8  wiring of docs.yml -> DocsJobTest, TextPinsTest
  C9  timeouts of the two new jobs -> TimeoutPinTest
  The shared writer ci_mutants._write_output has its own path and type rows in tests/test_ci_mutants.py (the line-69 matrix for
  GITHUB_OUTPUT); row C6 is the one row that proves this command refuses and reports its refusal."""
import builtins
import contextlib
import functools
import io
import itertools
import os
import re
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

from tests import ci_changes
from tests import ci_mutants
from tests import ci_shards
from tests import helpers as h
from tests import test_self_adoption as sa

REPO = sa.REPO
MAIN_WF = sa.WORKFLOW
DOCS_WF = ".github/workflows/docs.yml"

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
    # Task C-a.2 (edited on purpose): the suite waits for the job changes, and the gates have a job of their own
    "# Task C-a.2 (owner approval 2026-12-14): the suite (the job docs) runs only when strict-delivery.yml does not run for the pull request:\n"
    "# the job changes decides (python -m tests.ci_changes prints suite=false only when it is certain that strict-delivery.yml runs), and the\n"
    "# condition of the job docs is fail closed (!= 'false': a changes job that failed or printed nothing still runs the suite). The gates run\n"
    "# in a job of their own, docs-gates, which always runs.\n"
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
    "  changes:\n"
    "    runs-on: ubuntu-24.04\n"
    "    timeout-minutes: 10\n"
    "    outputs:\n"
    "      suite: ${{ steps.c.outputs.suite }}\n"
    "    steps:\n"
    "      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1  # v7.0.1\n"
    "        with:\n"
    "          fetch-depth: 0\n"
    "      - uses: actions/setup-python@6d4fd22b20465ccc0f7354476588e8df7c9ca0e0  # v7.1.0\n"
    "        with:\n"
    "          python-version: \"3.13\"\n"
    "      - id: c\n"
    "        env:\n"
    "          BASE_REF: ${{ github.base_ref }}\n"
    "          HEAD_SHA: ${{ github.event.pull_request.head.sha }}\n"
    "        run: python -m tests.ci_changes --base \"origin/$BASE_REF\" --head \"$HEAD_SHA\"\n"
    "\n"
    "  docs:\n"
    "    needs: changes\n"
    "    if: ${{ !cancelled() && needs.changes.outputs.suite != 'false' }}\n"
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
    "\n"
    # Task C-a.2 (edited on purpose): the gates left shard 3 for a job of their own (the three steps lost their `if`)
    "  # the gates of a docs pull request: they run whether or not the suite does\n"
    "  docs-gates:\n"
    "    runs-on: ubuntu-24.04\n"
    "    timeout-minutes: 15\n"
    "    steps:\n"
    "      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1  # v7.0.1\n"
    "        with:\n"
    "          fetch-depth: 0\n"
    "      - uses: actions/setup-python@6d4fd22b20465ccc0f7354476588e8df7c9ca0e0  # v7.1.0\n"
    "        with:\n"
    "          python-version: \"3.13\"\n"
    "      - name: Index the generated files\n"
    "        run: python -m gates index\n"
    "      - name: Create the local base branch\n"
    "        env:\n"
    "          BASE_REF: ${{ github.base_ref }}\n"
    "        run: |\n"
    "          git rev-parse --verify --quiet \"refs/heads/$BASE_REF\" > /dev/null || git branch \"$BASE_REF\" \"origin/$BASE_REF\"\n"
    "      - name: Run the gates\n"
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
    # listing stays undocumented, but tests.ci_changes no longer reads the old name of a rename or a deleted name (--diff-filter=d),
    # so it cannot cause a skip of the docs suite (RealGitTest D1-D7).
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
        main = sa.read_text(os.path.join(REPO, MAIN_WF))
        docs = sa.read_text(os.path.join(REPO, DOCS_WF))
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
        cls.main = sa.read_text(os.path.join(REPO, MAIN_WF))
        cls.docs = sa.read_text(os.path.join(REPO, DOCS_WF))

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
        cls.docs = sa.read_text(os.path.join(REPO, DOCS_WF))
        cls.job = sa.job_text(cls.docs, "docs")

    def test_the_job_runs_on_ubuntu_with_python_313(self):  # P10
        self.assertIn("    runs-on: ubuntu-24.04", sa.code_lines(self.job))
        self.assertEqual([st["python-version"] for st in sa.steps(self.job) if "python-version" in st], ['"3.13"'])
        self.assertEqual(sa.flow_items(self.job, "os"), [])  # no OS matrix: no macOS slot
        self.assertEqual(sa.flow_items(self.job, "python-version"), [])
        self.assertEqual(self.docs.count("  docs:\n"), 1)

    def test_the_job_runs_the_same_five_shards_as_the_main_workflow(self):  # P10 (owner addition 2): no module list
        main = sa.read_text(os.path.join(REPO, MAIN_WF))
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

    def test_the_gates_run_in_their_own_job(self):  # P10 (Task C-a.2, edited on purpose; was test_the_gates_run_in_the_lightest_shard_after_the_suite)
        # the docs job holds the suite only: its three gates steps left for the job docs-gates, which has no `if` and no `needs`
        runs_ = [st["run"] for st in sa.steps(self.job) if "run" in st]
        self.assertEqual(runs_, [sa.SUITE_UBUNTU])
        self.assertEqual([st["if"] for st in sa.steps(self.job) if "if" in st], [])
        self.assertEqual(sa.step_order(self.job), ["checkout", "setup-python", "shard"])
        gates = sa.job_text(self.docs, "docs-gates")
        self.assertNotEqual(gates, "")
        self.assertEqual([st["run"] for st in sa.steps(gates) if "run" in st],
                         ["python -m gates index", "|", "python -m gates run_all --base origin/${{ github.base_ref }}"])
        self.assertEqual(sa.step_order(gates), ["checkout", "setup-python", "index", "base", "run_all"])
        self.assertEqual([st for st in sa.steps(gates) if "if" in st], [])  # no step has an `if`
        self.assertEqual([ln for ln in gates.split("\n") if re.match(r"    (if|needs):", ln)], [])  # nor does the job: it always runs
        self.assertEqual(sa.steps(gates)[0]["fetch-depth"], "0")  # the gates read the base branch and the history
        self.assertEqual([st["python-version"] for st in sa.steps(gates) if "python-version" in st], ['"3.13"'])
        self.assertIn("    runs-on: ubuntu-24.04", sa.code_lines(gates))
        self.assertEqual(self.docs.count("  docs-gates:\n"), 1)

    def test_the_docs_job_waits_for_changes_with_a_fail_closed_condition(self):  # P10 (Task C-a.2, row 8.1)
        # != 'false', not == 'true': a changes job that failed or printed nothing has an empty output, and the suite still runs
        lines = self.job.split("\n")
        self.assertIn("    needs: changes", lines)
        self.assertIn("    if: ${{ !cancelled() && needs.changes.outputs.suite != 'false' }}", lines)
        self.assertNotIn("== 'true'", self.docs)
        changes = sa.job_text(self.docs, "changes")
        self.assertEqual(sa.steps(changes)[2]["id"], "c")
        self.assertEqual(sa.steps(changes)[2]["run"], 'python -m tests.ci_changes --base "origin/$BASE_REF" --head "$HEAD_SHA"')
        self.assertIn("      suite: ${{ steps.c.outputs.suite }}", changes.split("\n"))
        self.assertEqual(sa.steps(changes)[0]["fetch-depth"], "0")
        self.assertEqual([st["python-version"] for st in sa.steps(changes) if "python-version" in st], ['"3.13"'])
        self.assertEqual(self.docs.count("  changes:\n"), 1)

    def test_the_pull_request_job_is_the_one_of_the_main_workflow(self):  # P10 (owner addition 3)
        main = sa.read_text(os.path.join(REPO, MAIN_WF))
        self.assertEqual(sa.job_text(self.docs, "pull-request"), sa.job_text(main, "pull-request"))
        self.assertIn("python -m gates check streams --branch", sa.job_text(self.docs, "pull-request"))
        self.assertIn("gates check cleanup --plan", sa.job_text(self.docs, "pull-request"))

    def test_the_brief_modules_exist_and_are_in_the_shards(self):  # P10
        listed = ci_shards.list_modules(os.path.join(REPO, "tests"))
        for name in BRIEF_MODULES:
            self.assertIn(name, listed)
            self.assertTrue(os.path.isfile(os.path.join(REPO, "tests", name + ".py")), name)
        placed = [m for shard in ci_shards.split({n: ci_shards.weight(os.path.join(REPO, "tests"), n) for n in listed}, 5) for m in shard]
        self.assertEqual(sorted(placed), sorted(listed))  # every module, once: the five shards are the whole suite

    def test_actions_are_the_pinned_ones(self):  # P10
        # Task C-a.2 (edited on purpose): four jobs hold the pair (changes, docs, docs-gates, pull-request); was two
        expect = ["%s@%s" % (repo, sa.PINS[repo][0]) for repo in ("actions/checkout", "actions/setup-python")] * 4
        self.assertEqual(sa.uses(self.docs), expect)
        for repo, (sha, tag) in sa.PINS.items():
            self.assertIn("uses: %s@%s  # %s\n" % (repo, sha, tag), self.docs)
        self.assertEqual(sa.steps(self.job)[0]["fetch-depth"], "0")

# ---- Task C-a.1: every job of the two suite workflows has a literal timeout within its ceiling (C-a.2 and CI30.4a reuse these) ----
# The ceilings are written by hand (owner D1 (a), 2026-12-14: the shard job 75 minutes now, 30 after Task CI30.3b)
CEILING = {(MAIN_WF, "shard"): 75, (MAIN_WF, "gates"): 10, (MAIN_WF, "pull-request"): 15,
           (DOCS_WF, "changes"): 10, (DOCS_WF, "docs"): 30, (DOCS_WF, "docs-gates"): 15, (DOCS_WF, "pull-request"): 15}  # C-a.2: two jobs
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


class TimeoutPinTest(unittest.TestCase):
    def test_every_job_has_a_literal_timeout_within_its_ceiling(self):  # T1: the real files
        for path in (MAIN_WF, DOCS_WF):
            with self.subTest(path):
                text = sa.read_text(os.path.join(REPO, path))
                self.assertEqual(timeout_problems(path, text, CEILING), [])
                self.assertEqual(set(job_timeouts(text)), {job for (p, job) in CEILING if p == path})
                self.assertNotIn(None, job_timeouts(text).values())

    def test_the_ceilings_are_the_owner_approved_ones(self):  # T1: D1 (a), 2026-12-14, by hand
        self.assertEqual(CEILING, {(".github/workflows/strict-delivery.yml", "shard"): 75,
                                   (".github/workflows/strict-delivery.yml", "gates"): 10,
                                   (".github/workflows/strict-delivery.yml", "pull-request"): 15,
                                   # Task C-a.2 (edited on purpose): the two jobs it adds to docs.yml, by hand (plan C-a.2)
                                   (".github/workflows/docs.yml", "changes"): 10, (".github/workflows/docs.yml", "docs-gates"): 15,
                                   (".github/workflows/docs.yml", "docs"): 30, (".github/workflows/docs.yml", "pull-request"): 15})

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
            with open(os.path.join(REPO, rel), "rb") as fh:
                data = fh.read()
            self.assertNotIn(b"Exception" + b"Group", data, rel)
            data.decode("ascii")
        with open(os.path.join(REPO, "tests", "test_ci_changes.py"), "rb") as fh:  # this module's own code (not its comments)
            self.assertNotIn(b"except " + b"*", fh.read())


# ---- Task C-a.2: tests/ci_changes.py decides whether the docs suite must run ----
REAL_MAIN_TEXT = sa.read_text(os.path.join(REPO, MAIN_WF))
BASE = "origin/main"
HEAD = "89abcdef0123456789abcdef0123456789abcdef"
MERGE_BASE = "0123456789abcdef0123456789abcdef01234567"

# C1 generator (dimensions, then the full product, no filter: every member is only a string): form x stem x negation
GEN_FORMS = (("**", ("",)),
             ("X/**", ("docs", "gates", ".strict-delivery/state/plans", "a b", ".superpowers")),
             ("**.md", ("",)),
             ("X/**.md", ("gates", ".strict-delivery", "docs", "a/b")),
             ("exact", ("README.md", "LICENSE", "docs", "x.md", "a/b.md", "my file.md")))
GEN_NEGATION = ("", "!")
GEN_PAIR = ("**", "!**", "docs/**", "!docs/**", "**.md", "!**.md", "gates/**.md", "!gates/**.md", "README.md", "!README.md")  # ordered pairs
GEN_EXTRA = ("xmd", "docs/xmd", "gates/xmd", "a b/x", "a b/x.md", "a b", "a/b.md", "a/b.md/c", "a/b", "docs/", "gates/", ".md", "docs/.md",
             "gates/.md", "docs/a.md/", "README.md/", "README.md/x", "gates", "gatesx.md", "LICENSE/x", "x/README.md", "my file.md.x")
# C3 generator: directory part x name part; the filter drops the empty name and any name with a NUL (git cannot print one)
NAME_DIRS = ("", "docs/", "gates/", "Gates/", "TESTS/", "tests/", "Docs/", "DOCS/", ".strict-delivery/state/plans/", ".Strict-Delivery/",
             "a/", "a b/", 'q"u/', "n\nl/", ":(top)", ":(top)gates/", "docs /")
NAME_STEMS = ("x.py", "x.md", "README.md", "readme.md", "LICENSE", "License", "my file.md", 'q"uote.py', "a\nb.md", ":(top)x", ":(top)x.md",
              ":(glob)*.py", "-x", "x y.md", "xmd")
# C3 bytes members that are not UTF-8 (the last two: a surrogate-escaped name and a lone surrogate written with surrogatepass)
NAME_NON_UTF8 = (b"\xff", b"a\xffb.md", b"docs/\xc3(.md", b"gates/\xfe\xff.py", b"\xed\xa0\x80", b"gates/\xc0\xaf.py",
                 "docs/a\udcffb.md".encode("utf-8", "surrogateescape"), "docs/\ud800x.md".encode("utf-8", "surrogatepass"))


def pattern_text(form, stem):
    return {"**": "**", "X/**": stem + "/**", "**.md": "**.md", "X/**.md": stem + "/**.md", "exact": stem}[form]


def gen_patterns():
    return [neg + pattern_text(form, stem) for form, stems in GEN_FORMS for stem in stems for neg in GEN_NEGATION]


def gen_names():
    return sorted({d + s for d in NAME_DIRS for s in NAME_STEMS if d + s and "\0" not in d + s})


class Str(str):
    pass


class Dict(dict):
    pass


class List(list):
    pass


def git_seam(changed=(), merge_base=None, diff=None):
    """A git seam: ``merge_base`` and ``diff`` are each a result (exit code, bytes) or an exception to raise; the default answers a
    clean merge base and the NUL-terminated names of ``changed``. ``.calls`` holds every command list it was given."""
    calls = []

    def git(argv):
        calls.append(list(argv))
        answer = merge_base if argv[3] == "merge-base" else diff
        if answer is None:
            answer = (0, (MERGE_BASE + "\n").encode()) if argv[3] == "merge-base" else (
                0, b"".join(name.encode("utf-8") + b"\0" for name in changed))
        if isinstance(answer, BaseException):
            raise answer
        return answer
    git.calls = calls
    return git


class CaseBase(unittest.TestCase):
    """A root holding the real strict-delivery.yml, an output file path and ``run_main``, which calls the production ``main``."""

    def setUp(self):
        holder = tempfile.TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        self.tmp = os.path.realpath(holder.name)
        self.root = os.path.join(self.tmp, "root")
        self.output = os.path.join(self.tmp, "github_output")  # a file a test makes itself; run_main uses a fresh one per call
        self.calls = 0
        self.put_workflow(REAL_MAIN_TEXT.encode("utf-8"))

    def put_workflow(self, data, root=None):
        path = os.path.join(self.root if root is None else root, MAIN_WF)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as fh:
            fh.write(data)

    def run_main(self, git, argv=None, env=None, root=None):
        """(exit code, stdout, stderr, text of the output file or None) of ``ci_changes.main``. Without ``env`` the output file is a
        fresh path of this test's directory, so the text written is that of this call alone."""
        argv = ["--base", BASE, "--head", HEAD] if argv is None else argv
        self.calls += 1
        env = {"GITHUB_OUTPUT": os.path.join(self.tmp, "github_output_%d" % self.calls)} if env is None else env
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = ci_changes.main(argv, root=self.root if root is None else root, env=env, git=git)
        written, path = None, env.get("GITHUB_OUTPUT") if isinstance(env, dict) else None
        if type(path) is str and os.path.isfile(path):
            with open(path, encoding="utf-8") as fh:
                written = fh.read()
        return code, out.getvalue(), err.getvalue(), written

    @contextlib.contextmanager
    def creates_only_in_the_sandbox(self):
        """A tripwire on ``os.open`` as ``tests.ci_mutants`` calls it (the shared writer opens ``/`` and creates the output with
        ``dir_fd``, so a relative path is never resolved against the working directory): an open that creates a file
        (``O_CREAT``) in a directory that is not ``self.tmp`` or one of its subdirectories raises AssertionError before anything is
        created. The directories are compared by device and inode (``/dev/fd/N`` is not portable). Yields the names of the
        creating opens that were let through (all inside the sandbox), as the writer passes them: bytes."""
        real_open, let_through = os.open, []

        def guarded(path, flags, mode=0o777, *, dir_fd=None):
            if dir_fd is not None and flags & os.O_CREAT:
                inside = {(st.st_dev, st.st_ino) for st in [os.stat(self.tmp)] + [
                    os.stat(os.path.join(top, name)) for top, names, _ in os.walk(self.tmp) for name in names]}
                here = os.fstat(dir_fd)
                if (here.st_dev, here.st_ino) not in inside:
                    raise AssertionError("an open would create %r outside the sandbox %s" % (path, self.tmp))
                let_through.append(path)
            return real_open(path, flags, mode, dir_fd=dir_fd)
        with mock.patch.object(ci_mutants.os, "open", guarded):
            yield let_through

    def assert_suite(self, result, suite, reason=None):
        """Exit 0, ``suite=<suite>`` printed and written, and stderr holding exactly the one fallback line ``reason`` (None: nothing)."""
        code, out, err, written = result
        self.assertEqual((code, out, written), (0, "suite=%s\n" % suite, "suite=%s\n" % suite), result)
        if reason is None:
            self.assertEqual(err, "")
        else:
            self.assertEqual(err, "ci_changes: suite=true because %s\n" % reason)


def workflow_with(entries, before="", after=""):
    """A workflow text whose pull_request trigger lists ``entries`` (each quoted as written)."""
    return ("name: fixture\n\non:\n  push:\n    branches: [main]\n  pull_request:\n" + before + "    paths:\n"
            + "".join("      - '%s'\n" % entry for entry in entries) + after + "\njobs: {}\n")


class MatcherTest(unittest.TestCase):
    PATHS = sorted(set(ALL_PATHS) | set(GEN_EXTRA))

    def test_supported_forms_and_the_generator(self):  # C1
        self.assertEqual(ci_changes.SUPPORTED, ("**", "X/**", "**.md", "X/**.md", "exact"))
        self.assertEqual([form for form, _ in GEN_FORMS], list(ci_changes.SUPPORTED))  # the generator has every form, in order
        self.assertEqual(len(gen_patterns()), 34)
        self.assertEqual(len(set(gen_patterns())), 34)
        self.assertEqual((len(ALL_PATHS), len(self.PATHS)), (1185, 1203))  # the 1185 paths of the model's tests and 18 more
        self.assertEqual(ci_changes.read_patterns("on:\n" + "\n".join(MAIN_ON) + "\n"), MAIN)  # every entry of both real lists is a supported form
        self.assertEqual(ci_changes.read_patterns("on:\n" + "\n".join(DOCS_ON) + "\n"), DOCS)
        self.assertEqual(ci_changes.read_patterns(REAL_MAIN_TEXT), MAIN)  # and the real file is read as the pinned list

    def test_matcher_generated(self):  # C1: rows 1.1-1.11
        bad = []
        for pattern in gen_patterns():  # 1.1-1.10: each form, plain and negated, single-form lists
            for path in self.PATHS:
                if ci_changes.included([pattern], path) is not included([pattern], path):
                    bad.append((pattern, path))
        for first, second in itertools.product(GEN_PAIR, GEN_PAIR):  # the order rule: every ordered pair of lists of two
            for path in self.PATHS:
                if ci_changes.included([first, second], path) is not included([first, second], path):
                    bad.append(([first, second], path))
        self.assertEqual(bad[:5], [])
        for path in self.PATHS:  # 1.11: the real lists against the hand oracle
            self.assertIs(ci_changes.included(MAIN, path), not is_docs(path), path)
            self.assertIs(ci_changes.included(DOCS, path), is_docs(path), path)

    def test_hand_cases(self):  # C1: a hand-written verdict per form, so the model cannot make the generated rows vacuous
        for patterns, path, want in ((["**"], "a/b", True), (["**"], "", True), (["**", "!**"], "a", False), (["!**", "**"], "a", True),
                                     (["docs/**"], "docs/a/b", True), (["docs/**"], "docsx/a", False), (["docs/**"], "docs", False),
                                     (["docs/**"], "a/docs/x", False), (["**.md"], "a\nb.md", True), (["**.md"], "xmd", False),
                                     (["**.md"], "x.md.bak", False), (["gates/**.md"], "gates/a/x.md", True),
                                     (["gates/**.md"], "gates/x.py", False), (["gates/**.md"], "x.md", False),
                                     (["gates/**.md"], "gatesx/x.md", False), (["gates/**.md"], "gates/xmd", False),
                                     (["README.md"], "README.md", True), (["README.md"], "README.md/x", False),
                                     (["README.md"], "readme.md", False), (["**", "!docs/**", "docs/a/**"], "docs/a/b", True),
                                     (["**", "docs/a/**", "!docs/**"], "docs/a/b", False), ([], "a", False)):
            self.assertIs(ci_changes.included(patterns, path), want, (patterns, path))
        for patterns, changed, want in ((["**"], ["a"], False), (["**"], [], True), (["docs/**"], ["a", "b"], True),
                                        (["docs/**"], ["a", "docs/b"], False), ([], ["a"], True)):
            self.assertIs(ci_changes.decide(changed, patterns), want, (patterns, changed))


class SuiteDecisionTest(CaseBase):
    def test_suite_decision(self):  # C2: rows 2.1-2.5
        cases = ((["docs/a.md", "README.md"], "true"),  # 2.1 docs only
                 (["gates/x.py"], "false"),  # 2.2 code only
                 (["docs/a.md", "gates/x.py"], "false"),  # 2.3 mixed
                 ([], "true"),  # 2.4 empty (fail closed, with its stderr line)
                 ([".strict-delivery/state/plans/p/ledger.md"], "true"))  # 2.5 only the plans root
        for changed, want in cases:
            with self.subTest(changed):
                git = git_seam(changed)
                result = self.run_main(git)
                self.assert_suite(result, want, None if changed else "no file changed")
                self.assertEqual(git.calls, [["git", "-C", self.root, "merge-base", BASE, HEAD],
                                             ["git", "-C", self.root, "diff", "--name-only", "-z", "--no-renames", "--diff-filter=d", MERGE_BASE, HEAD]])  # D8
                self.assertIs(ci_changes.decide(changed, MAIN), want == "true")

    def test_more_than_3000_files_run_the_suite(self):  # C2b: rows K.1-K.5; GitHub's path filter reads only the first 3,000 files of a pull request
        reason = "more than 3000 files changed (GitHub's path filter reads only the first 3000)"
        code = ["gates/f%04d.py" % number for number in range(3001)]
        docs = ["docs/f%04d.md" % number for number in range(3001)]
        for name, changed, want, why in (
                ("K.1 3000 code paths", code[:3000], "false", None),
                ("K.2 3001 code paths", code, "true", reason),
                ("K.3 3001 docs paths", docs, "true", reason),
                ("K.4 2999 docs paths then one code path", docs[:2999] + code[:1], "false", None),
                ("K.5 3000 docs paths then one code path (the case the limit hides)", docs[:3000] + code[:1], "true", reason)):
            with self.subTest(name):
                self.assertEqual(len(set(changed)), len(changed))
                self.assert_suite(self.run_main(git_seam(changed)), want, why)

    def test_the_default_root_is_the_repository(self):  # C2: root None reads this repository's strict-delivery.yml
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = ci_changes.main(["--base", BASE, "--head", HEAD], env={}, git=git_seam(["gates/x.py"]))
        self.assertEqual((code, out.getvalue(), err.getvalue()), (0, "suite=false\n", ""))

    def test_the_output_is_one_line_appended(self):  # C2: the writer appends: an earlier line stays, no multi-line form
        with open(self.output, "w", encoding="utf-8") as fh:
            fh.write("earlier=1\n")
        result = self.run_main(git_seam(["gates/x.py"]), env={"GITHUB_OUTPUT": self.output})
        self.assertEqual(result, (0, "suite=false\n", "", "earlier=1\nsuite=false\n"))


class NamesTest(CaseBase):
    def test_names_generated(self):  # C3: rows 3.1-3.7
        names = gen_names()
        self.assertEqual(len(names), 254)  # 17 directory forms x 15 name forms = 255; the filter drops one (":(top)" + "x.md" is ":(top)x.md")
        for name in names:
            want = is_docs(name)  # the hand oracle: docs -> the suite must run
            self.assertIs(ci_changes.included(MAIN, name), not want, ascii(name))  # exact and case-sensitive
            result = self.run_main(git_seam([name]), env={})
            self.assertEqual(result, (0, "suite=%s\n" % ("true" if want else "false"), "", None), ascii(name))
        # 3.6 case variants: the roots are case-sensitive (the first line of the list includes the name, an .md is removed again)
        self.assertIs(ci_changes.included(MAIN, "Gates/x.md"), False)
        self.assertIs(ci_changes.included(MAIN, "TESTS/x.md"), False)
        self.assertIs(ci_changes.included(MAIN, "gates/x.md"), True)
        self.assertIs(ci_changes.included(MAIN, "Gates/x.py"), True)
        # 3.7 pathspec magic is only text: no name is a pathspec, and :(top)x is an ordinary file name
        self.assertIs(ci_changes.included(["!:(top)x", "**"], ":(top)x"), True)
        self.assertIs(ci_changes.included([":(top)x"], "x"), False)
        self.assertIs(ci_changes.included([":(top)x"], ":(top)x"), True)
        self.assertEqual(self.run_main(git_seam([":(top)x.md"]), env={})[1], "suite=true\n")

    def test_a_name_that_is_not_utf8_runs_the_suite(self):  # C3: rows 3.4-3.5, alone and next to a name that would make it false
        reason = "a changed path is not UTF-8"
        for raw in NAME_NON_UTF8:
            for before in (b"", b"gates/x.py\0", b"README.md\0"):
                with self.subTest(ascii(raw), before=before):
                    git = git_seam(diff=(0, before + raw + b"\0"))
                    self.assert_suite(self.run_main(git), "true", reason)


class UnsupportedPatternTest(CaseBase):
    BAD = ("*.py", "?", "[a]", "{a,b}", "a!b", "*", "a?b", "a+b", "a]", "!!x", "!a!b", "\\a", "", "!", "**/x", "a/**/b", "docs/*", "a**.md",
           "/**", "x/**.mdx", "**.MD", "***", "docs/**/", "*.md", "a/*.md", "X/**{", "**.md?",
           "*/**", "**/**", "a*/**", "*/**.md", "**/**.md",  # a star in the stem of X/** and X/**.md (the operand `"*" not in stem`)
           "a[", "a}", "a{",  # the specials `[`, `}` and `{` alone (the other specials have a lone entry above)
           "*a/**", "a*b/**", "docs/*/**", "*a/**.md", "a*b/**.md", "docs/*/**.md")  # a star in the stem, not at its end: leading, inner, a whole component

    def test_unknown_pattern_runs_suite(self):  # C4: rows 4.1-4.5 and the rest of the class
        for bad in self.BAD:
            with self.subTest(bad):
                self.put_workflow(workflow_with(["**", bad]).encode("utf-8"))
                result = self.run_main(git_seam(["gates/x.py"]))  # would be false with the supported entry alone
                code, out, err, written = result
                self.assertEqual((code, out, written), (0, "suite=true\n", "suite=true\n"), result)
                self.assertEqual(err.count("\n"), 1, err)
                self.assertTrue(err.startswith("ci_changes: suite=true because unsupported pattern %s" % ascii(bad)), err)
                with self.assertRaises(ValueError) as caught:  # the library functions refuse it too, naming the entry
                    ci_changes.read_patterns(workflow_with(["**", bad]))
                self.assertIn(ascii(bad), str(caught.exception))
                with self.assertRaises(ValueError):
                    ci_changes.included(["**", bad], "a")
                with self.assertRaises(ValueError):
                    ci_changes.decide(["a"], ["**", bad])

    def test_read_patterns_reads_only_the_shape_it_knows(self):  # C4
        self.assertEqual(ci_changes.read_patterns(workflow_with(["**", "!docs/**"])), ["**", "!docs/**"])
        self.assertEqual(ci_changes.read_patterns(workflow_with(["a"], before="    types: [opened]\n")), ["a"])
        self.assertEqual(ci_changes.read_patterns(workflow_with(["a", "!b"], after="      # a comment\n\n      - 'c'  # kept\n")), ["a", "!b", "c"])
        self.assertEqual(ci_changes.read_patterns("name: x\n"), [])  # no trigger: nothing included, so the suite runs
        self.assertEqual(ci_changes.read_patterns("on:\n  push:\n    paths:\n      - 'x'\n"), [])  # only pull_request is read
        for text in (workflow_with(["a"], before="    branches: [main]\n"), workflow_with(["a"], before="    paths-ignore:\n      - 'b'\n"),
                     workflow_with(["a"], after="      - \"b\"\n"), workflow_with(["a"], after="      - b\n"),
                     workflow_with(["a"], after="      - 'b' 'c'\n")):
            with self.subTest(text):
                with self.assertRaises(ValueError):
                    ci_changes.read_patterns(text)
                self.put_workflow(text.encode("utf-8"))
                result = self.run_main(git_seam(["gates/x.py"]))
                self.assertEqual(result[:2], (0, "suite=true\n"), result)
                self.assertTrue(result[2].startswith("ci_changes: suite=true because unsupported "), result)

    def test_an_unreadable_workflow_runs_the_suite(self):  # C4: an unreadable strict-delivery.yml
        git = git_seam(["gates/x.py"])
        result = self.run_main(git, root=os.path.join(self.tmp, "no_such_root"))
        self.assert_suite(result, "true", "%s cannot be read (No such file or directory)" % MAIN_WF)
        self.assertEqual(git.calls, [])  # nothing is asked of git before the list is known
        bad = os.path.join(self.tmp, "bad_root")
        self.put_workflow(b"on:\n  pull_request:\n    paths:\n      - '\xff'\n", root=bad)  # not UTF-8
        self.assert_suite(self.run_main(git_seam(["gates/x.py"]), root=bad), "true", "%s cannot be read (UnicodeDecodeError)" % MAIN_WF)


class GitFailureTest(CaseBase):
    def test_git_failure_runs_suite(self):  # C5: rows 5.1-5.4 and the odd outputs; each would make the suite false if it were believed
        names = b"gates/x.py\0"
        ok = (0, (MERGE_BASE + "\n").encode())
        cases = (
            ("merge-base fails, prints a commit id", git_seam(merge_base=(128, ok[1]), diff=(0, names)), "git merge-base failed (exit 128)"),  # 5.1
            ("no shared history", git_seam(merge_base=(1, b""), diff=(0, names)), "git merge-base failed (exit 1)"),  # 5.2
            ("diff fails, prints a name", git_seam(diff=(128, names)), "git diff failed (exit 128)"),  # 5.3
            ("diff output is not NUL-terminated", git_seam(diff=(0, b"gates/x.py\0docs/a.md")), "git diff output is not NUL-terminated"),  # 5.4
            ("one name, no NUL", git_seam(diff=(0, b"gates/x.py")), "git diff output is not NUL-terminated"),
            ("merge-base prints nothing", git_seam(merge_base=(0, b""), diff=(0, names)), "git merge-base printed no commit id"),
            ("merge-base prints an option", git_seam(merge_base=(0, b"--output=x\n"), diff=(0, names)), "git merge-base printed no commit id"),
            ("merge-base prints a short id", git_seam(merge_base=(0, b"abc123\n"), diff=(0, names)), "git merge-base printed no commit id"),
            ("merge-base prints two lines", git_seam(merge_base=(0, ok[1] * 2), diff=(0, names)), "git merge-base printed no commit id"),
            ("git cannot start", git_seam(merge_base=OSError("no git")), "git could not run (OSError)"),
            ("git raises in diff", git_seam(diff=RuntimeError("x")), "git could not run (RuntimeError)"),
            ("a list, not a tuple", git_seam(diff=[0, names]), "git returned a result that is not (exit code, bytes)"),
            ("text, not bytes", git_seam(diff=(0, "gates/x.py\0")), "git returned a result that is not (exit code, bytes)"),
            ("a bool exit code", git_seam(merge_base=(True, ok[1])), "git returned a result that is not (exit code, bytes)"),
            ("three items", git_seam(diff=(0, names, b"")), "git returned a result that is not (exit code, bytes)"),
            ("None", git_seam(diff=(None, None)), "git returned a result that is not (exit code, bytes)"))
        for name, git, reason in cases:
            with self.subTest(name):
                self.assert_suite(self.run_main(git), "true", reason)

    def test_a_sha256_merge_base_is_accepted(self):  # C5: the merge base may be 64 hex digits
        git = git_seam(["gates/x.py"], merge_base=(0, ("a" * 64 + "\n").encode()))
        self.assert_suite(self.run_main(git), "false")
        self.assertEqual(git.calls[1][-2], "a" * 64)


class OutputRefusalTest(CaseBase):
    def test_output_refusal_fails_closed(self):  # C6: row 6.1
        target = os.path.join(self.tmp, "target")
        with open(target, "w", encoding="utf-8") as fh:
            fh.write("")
        link = os.path.join(self.tmp, "link")
        os.symlink(target, link)
        result = self.run_main(git_seam(["README.md"]), env={"GITHUB_OUTPUT": link})
        code, out, err, _ = result
        self.assertEqual(code, 1)
        self.assertEqual(out, "suite=true\n")  # the value is still printed
        self.assertTrue(err.startswith("ERROR output: cannot write GITHUB_OUTPUT ("), err)
        self.assertEqual(err.count("\n"), 1, err)
        with open(target, encoding="utf-8") as fh:
            self.assertEqual(fh.read(), "")  # nothing was written through the link
        self.assertTrue(os.path.islink(link))
        # the job `changes` fails and its output stays empty, and the docs job still runs: its condition is != 'false'
        job = sa.job_text(sa.read_text(os.path.join(REPO, DOCS_WF)), "docs")
        condition = [ln for ln in job.split("\n") if ln.startswith("    if: ")]
        self.assertEqual(condition, ["    if: ${{ !cancelled() && needs.changes.outputs.suite != 'false' }}"])
        for output, runs_suite in (("", True), ("true", True), ("false", False)):  # (the condition, read by hand)
            self.assertIs(output != "false", runs_suite)

    def test_a_relative_output_path_is_refused(self):  # C6: the writer's own refusal of a relative path, reported the same way
        # If the guard accepted it, the writer would create ``out.txt`` in ``/`` (it opens ``/`` and creates with ``dir_fd``; the working
        # directory plays no part): the tripwire raises AssertionError before that file is created, so this test never writes outside self.tmp
        with self.creates_only_in_the_sandbox() as let_through:
            code, out, err, _ = self.run_main(git_seam(["README.md"]), env={"GITHUB_OUTPUT": "out.txt"})
        self.assertEqual((code, out), (1, "suite=true\n"))
        self.assertEqual(err, "ERROR output: GITHUB_OUTPUT must be an absolute path, got 'out.txt'\n")
        self.assertEqual(let_through, [])  # refused before any file was opened for creation

    def test_the_tripwire_refuses_a_create_outside_the_sandbox(self):  # C6: the seam of the test above works (it is test code too)
        other = tempfile.TemporaryDirectory()  # a second mkdtemp directory: where a broken tripwire would put the file, not `/`
        self.addCleanup(other.cleanup)
        outside = os.path.join(os.path.realpath(other.name), "out.txt")
        with self.creates_only_in_the_sandbox() as let_through:
            with self.assertRaises(AssertionError):
                ci_mutants._write_output({"GITHUB_OUTPUT": outside}, [("suite", "true", False)])
        self.assertEqual(let_through, [])
        self.assertFalse(os.path.exists(outside))  # raised before the file was created
        os.makedirs(os.path.join(self.tmp, "sub", "deeper"))
        for inside in (os.path.join(self.tmp, "x.txt"), os.path.join(self.tmp, "sub", "deeper", "y.txt")):  # the sandbox and a subdirectory
            with self.creates_only_in_the_sandbox() as let_through:
                self.assertEqual(ci_mutants._write_output({"GITHUB_OUTPUT": inside}, [("suite", "true", False)]), "")
            self.assertEqual(let_through, [os.fsencode(os.path.basename(inside))])  # the writer passes the name as bytes (os.fsencode of the path)
            with open(inside, encoding="utf-8") as fh:
                self.assertEqual(fh.read(), "suite=true\n")


class TypesTest(CaseBase):
    def refused(self, git, **kwargs):
        argv = kwargs.pop("argv", ["--base", BASE, "--head", HEAD])
        result = self.run_main(git, argv=argv, **kwargs)
        self.assertEqual((result[0], result[1], result[3]), (2, "", None), result)  # nothing printed, nothing written
        self.assertTrue(result[2].startswith("ci_changes: refused: "), result)
        self.assertEqual(result[2].count("\n"), 1, result)
        self.assertLess(len(result[2]), 500)  # a long value is cut, not copied
        return result

    def test_ci_changes_pc1_and_types(self):  # C7: rows 7.1-7.7
        git = git_seam(["gates/x.py"])
        self.refused(git, argv=("--base", BASE, "--head", HEAD))  # 7.1 a tuple
        self.refused(git, argv=List(["--base", BASE, "--head", HEAD]))  # a list subclass
        self.refused(git, argv=["--base", Str(BASE), "--head", HEAD])  # 7.2 a str subclass item
        self.refused(git, argv=["--base", BASE, "--head", b"abc"])  # a bytes item
        self.refused(git, root=Str(self.root))  # 7.7 root a str subclass
        self.refused(git, root=self.root.encode())  # root bytes
        self.refused(git, env=Dict({"GITHUB_OUTPUT": self.output}))  # env a dict subclass
        self.refused(git, env={"GITHUB_OUTPUT": Str(self.output)})  # a str-subclass value
        self.refused(git, env={"A": 1})  # a non-str value
        self.refused(git, env={Str("A"): "b"})  # a str-subclass key
        self.refused(git, env={1: "b"})  # a non-str key
        self.refused(git, env=[("A", "b")])  # not a mapping
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):  # git not callable
            code = ci_changes.main(["--base", BASE, "--head", HEAD], root=self.root, env={}, git=5)
        self.assertEqual((code, out.getvalue()), (2, ""))
        self.assertTrue(err.getvalue().startswith("ci_changes: refused: git must be None or a callable"), err.getvalue())
        self.assertEqual(git.calls, [])  # nothing ran before the refusal
        # os.environ itself and None are accepted as env (the real mapping; GITHUB_OUTPUT is set here to a file of this test)
        with mock.patch.dict(os.environ, {"GITHUB_OUTPUT": self.output}):
            for env in (None, os.environ):
                with contextlib.redirect_stdout(io.StringIO()):
                    self.assertEqual(ci_changes.main(["--base", BASE, "--head", HEAD], root=self.root, env=env, git=git_seam(["gates/x.py"])), 0)
        with open(self.output, encoding="utf-8") as fh:
            self.assertEqual(fh.read(), "suite=false\nsuite=false\n")

    def test_k1_digits_in_a_ref_are_refused_and_in_a_name_are_text(self):  # C7: rows 7.3-7.4, under every int limit of this interpreter
        for limit in h.INT_LIMITS:
            with h.int_limit(limit):
                for digits in (4300, 4301):
                    with self.subTest(limit=limit, digits=digits):
                        git = git_seam(["gates/x.py"])
                        self.refused(git, argv=["--base", "9" * digits, "--head", HEAD])  # 7.3, 7.4
                        self.refused(git, argv=["--base", BASE, "--head", "9" * digits])
                        self.assertEqual(git.calls, [])
                        name = "9" * digits
                        self.assertEqual(self.run_main(git_seam(["gates/" + name + ".md"]), env={})[1], "suite=false\n")
                        self.assertEqual(self.run_main(git_seam(["docs/" + name + ".md"]), env={})[1], "suite=true\n")

    def test_k2_a_supplementary_code_point_in_a_name_is_literal(self):  # C7: row 7.5
        for name, suite in (("docs/\U0001e030.md", "true"), ("gates/\U0001e030.py", "false"), ("\U0001e030.md", "true"),
                            ("\U0001e030/x.py", "false"), ("Gates/\U0001e030.md", "true")):
            with self.subTest(ascii(name)):
                self.assertEqual(self.run_main(git_seam([name]), env={}), (0, "suite=%s\n" % suite, "", None))
        self.assertIs(ci_changes.included(["\U0001e030.md"], "\U0001e030.md"), True)
        self.assertIs(ci_changes.included(["\U0001e030/**"], "\U0001e030/a"), True)
        self.assertIs(ci_changes.included(["\U0001e030/**"], "\U0001e031/a"), False)

    def test_k3_an_exception_group_from_the_git_seam_runs_the_suite(self):  # C7: row 7.6
        if hasattr(builtins, "BaseExceptionGroup"):
            group = getattr(builtins, "BaseExceptionGroup")
            errors = (group("g", [KeyboardInterrupt(), ValueError("x")]), group("g", [ValueError("x"), OSError("y")]))
            reason = "git could not run (%s)"
            members = [(errors[0], reason % "BaseExceptionGroup"), (errors[1], reason % "ExceptionGroup")]
        else:  # 3.9 has no exception group: the member that stands for it is a plain OSError
            members = [(OSError("y"), "git could not run (OSError)")]
        for error, reason in members:
            for where in ("merge-base", "diff"):
                with self.subTest(type(error).__name__, where=where):
                    seam = {"merge_base": error} if where == "merge-base" else {"diff": error}
                    self.assert_suite(self.run_main(git_seam(["gates/x.py"], **seam)), "true", reason)

    def test_argv_refusals(self):  # C7: the grammar of the two options
        git = git_seam(["gates/x.py"])
        for argv in ([], ["--base", "a"], ["--head", "b"], ["--base", "a", "--head", "b", "--extra"], ["--base", "a", "--base", "b", "--head", "c"],
                     ["--base", "-x", "--head", "b"], ["--base", "a b", "--head", "b"], ["--base", "", "--head", "b"], ["--base", "a", "--head"],
                     ["--base", "é", "--head", "b"], ["--base", "a", "--head", "b", "c"], ["--base", "a" * 201, "--head", "b"],
                     ["--base", "a", "--head", "--base"], ["--base", "a\n", "--head", "b"], ["--head", "b", "--head", "c", "--base", "a"],
                     ["-base", "a", "--head", "b"], ["--base=a", "--head", "b"], ["--base", "a", "--head", "b\0"],
                     ["--base", "a", "--head", "b", "--extra", "x"]):  # an unknown option with a value (the other rows end in a missing value)
            with self.subTest(argv):
                self.refused(git, argv=argv)
        self.assertEqual(git.calls, [])
        for argv in (["--base", "a" * 200, "--head", HEAD], ["--head", HEAD, "--base", BASE], ["--base", "origin/release/1.0+x@y_z-w", "--head", "0"]):
            with self.subTest(argv):
                self.assertEqual(self.run_main(git_seam(["gates/x.py"]), argv=argv, env={})[:2], (0, "suite=false\n"))

    def test_the_command_line_is_wired(self):  # C7: `python -m tests.ci_changes` through the real interpreter, a refused argument
        env = dict(os.environ)
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        done = subprocess.run([sys.executable, "-m", "tests.ci_changes", "--base", "-x", "--head", "y"], cwd=REPO, env=env, check=False,
                              stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        self.assertEqual((done.returncode, done.stdout), (2, b""))
        self.assertTrue(done.stderr.startswith(b"ci_changes: refused: --base needs a ref or sha"), done.stderr)


class RealGitTest(h.GitIsolatedTestCase):
    """The same decisions through a real git (the default seam): a base branch, a feature branch, the changed set of `git diff -z`."""

    def setUp(self):
        super().setUp()
        self.repo = self.work
        h.git(self.repo, "init", "-q", "-b", "main")
        h.git(self.repo, "config", "user.email", "fixture@example.invalid")
        h.git(self.repo, "config", "user.name", "Fixture")
        h.git(self.repo, "config", "commit.gpgsign", "false")
        self.put(MAIN_WF, REAL_MAIN_TEXT)
        self.put("gates/g.py", "g\n")
        self.put("README.md", "r\n")
        self.base = h.commit_all(self.repo, "base")
        h.git(self.repo, "checkout", "-q", "-b", "feature")

    def put(self, rel, text):
        path = os.path.join(self.repo, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)

    def decide(self, base="main", head=None):
        head = head or h.git(self.repo, "rev-parse", "HEAD")
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = ci_changes.main(["--base", base, "--head", head], root=self.repo, env={})
        self.assertEqual(code, 0)
        return out.getvalue(), err.getvalue()

    def test_docs_only_and_code_branches(self):  # C2 through a real git
        self.put("docs/a.md", "a\n")
        self.put("notes/n.md", "n\n")
        h.commit_all(self.repo, "docs")
        self.assertEqual(self.decide(), ("suite=true\n", ""))
        self.put("gates/x.py", "x\n")
        h.commit_all(self.repo, "code")
        self.assertEqual(self.decide(), ("suite=false\n", ""))

    def test_names_with_spaces_quotes_and_newlines_are_read_with_nul(self):  # C3 through a real git
        self.put('docs/we"ird\nname b.md', "a\n")
        h.commit_all(self.repo, "docs")
        self.assertEqual(self.decide(), ("suite=true\n", ""))
        self.put('gates/we"ird\nname b.py', "a\n")
        h.commit_all(self.repo, "code")
        self.assertEqual(self.decide(), ("suite=false\n", ""))

    def in_base(self, *files):
        """Put each ``(rel, text)`` of ``files`` into the base: a commit on main, then the feature branch is reset to it."""
        h.git(self.repo, "checkout", "-q", "main")
        for rel, text in files:
            self.put(rel, text)
        h.commit_all(self.repo, "more base")
        h.git(self.repo, "checkout", "-q", "-B", "feature")

    # D1-D7 (fix round 6, F-ca2r-1; ca2 final review 1): GitHub's listing of a rename and of a deletion is not documented, so the
    # changed set (--no-renames --diff-filter=d) holds only added, copied, modified, type-changed and renamed-to names, and a
    # decision never reads the old name of a rename or a deleted name.
    def test_a_move_out_of_a_code_root_into_docs_runs_the_suite(self):  # D1: only docs/g.py is listed, docs/** is not included
        os.makedirs(os.path.join(self.repo, "docs"))
        h.git(self.repo, "mv", "gates/g.py", "docs/g.py")
        h.commit_all(self.repo, "move")
        self.assertEqual(self.decide(), ("suite=true\n", ""))

    def test_a_move_from_docs_into_a_code_root_skips_the_suite(self):  # D2: the new name gates/a.md is included
        self.in_base(("docs/a.md", "a\n"))
        h.git(self.repo, "mv", "docs/a.md", "gates/a.md")
        h.commit_all(self.repo, "move")
        self.assertEqual(self.decide(), ("suite=false\n", ""))

    def test_a_deletion_in_a_code_root_runs_the_suite(self):  # D3: no listed name
        h.git(self.repo, "rm", "-q", "gates/g.py")
        h.commit_all(self.repo, "delete")
        self.assertEqual(self.decide(), ("suite=true\n", "ci_changes: suite=true because no file changed\n"))

    def test_a_deletion_next_to_a_modified_code_file_skips_the_suite(self):  # D4: gates/h.py is listed and included
        self.in_base(("gates/h.py", "h\n"))
        h.git(self.repo, "rm", "-q", "gates/g.py")
        self.put("gates/h.py", "h2\n")
        h.commit_all(self.repo, "delete one, modify one")
        self.assertEqual(self.decide(), ("suite=false\n", ""))

    def test_a_deletion_in_docs_runs_the_suite(self):  # D5: no listed name
        self.in_base(("docs/x.md", "x\n"))
        h.git(self.repo, "rm", "-q", "docs/x.md")
        h.commit_all(self.repo, "delete")
        self.assertEqual(self.decide(), ("suite=true\n", "ci_changes: suite=true because no file changed\n"))

    def test_a_modified_code_file_skips_the_suite(self):  # D6: status M
        self.put("gates/g.py", "g2\n")
        h.commit_all(self.repo, "modify")
        self.assertEqual(self.decide(), ("suite=false\n", ""))

    def test_a_code_file_made_a_symlink_skips_the_suite(self):  # D6: status T (the added file is D6's A row: test_docs_only_and_code_branches)
        link = os.path.join(self.repo, "gates", "g.link")
        os.symlink("../README.md", link)
        os.replace(link, os.path.join(self.repo, "gates", "g.py"))
        h.commit_all(self.repo, "type change")
        self.assertEqual(h.git(self.repo, "diff", "--name-status", "main", "HEAD"), "T\tgates/g.py")
        self.assertEqual(self.decide(), ("suite=false\n", ""))

    def test_a_move_with_a_content_change_out_of_a_code_root_runs_the_suite(self):  # D7: similarity under 100 %
        self.in_base(("gates/big.py", "".join("line %d\n" % number for number in range(40))))
        os.makedirs(os.path.join(self.repo, "docs"))
        h.git(self.repo, "mv", "gates/big.py", "docs/big.py")
        self.put("docs/big.py", "".join("line %d\n" % number for number in range(30)) + "changed\n")
        h.commit_all(self.repo, "move and change")
        self.assertEqual(self.decide(), ("suite=true\n", ""))

    def test_a_missing_base_and_no_shared_history_run_the_suite(self):  # C5 through a real git
        self.put("gates/x.py", "x\n")
        sha = h.commit_all(self.repo, "code")
        out, err = self.decide(base="nosuch", head=sha)
        self.assertEqual(out, "suite=true\n")
        self.assertTrue(err.startswith("ci_changes: suite=true because git merge-base failed (exit "), err)
        self.assertEqual(err.count("\n"), 1)
        h.git(self.repo, "checkout", "-q", "--orphan", "other")
        other = h.commit_all(self.repo, "unrelated")
        self.assertEqual(self.decide(base="main", head=other), ("suite=true\n", "ci_changes: suite=true because git merge-base failed (exit 1)\n"))


if __name__ == "__main__":
    unittest.main()
