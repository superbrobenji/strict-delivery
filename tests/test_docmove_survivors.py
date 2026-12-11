"""Tests that kill the docmove.py planted bugs outside the three refusal conditions that survived the 4d full run
(CI mutants 48459094014 on ee8ca35) and the two docmove conditions of F-20261129-jgqm (Task 4d-mutants, part DOCMOVE-B).
Every test goes through ``plan_moves`` or ``rewrites`` on a fixture repository in its own sandbox
(tests/test_docmove.py's ``Repo``); expected values are written by hand from the code's original text and the plan,
and nothing here reads the code under test back. This file is an exempt site of the old-path literal (spec section 4).

Ids and the test that kills each (table .strict-delivery/mutants/4d.2.py, 4d-mutants-docmove.py):
  d2-dm-73-8, -73-10, -73-11    ListingTest.test_a1_listing_argv (the exact argv git receives) and test_a1_extra_name
  d2-dm-73-2                    ListingTest.test_a1_listing_failure_label
  d2-dm-104-10                  OverlapProductTest.test_b1_target_against_the_sources (the generated product)
  d2-dm-159-9                   TargetOrderTest.test_b1_adjacent_targets
  4dm-dm-248-1                  FoundTest.test_j1_directory_candidate
  4dm-dm-336-1, -2, -3          ConflictsTest.test_j1_state_record_conflicts and test_j1_no_conflict
Equivalent (dropped, with the check in the transcript): d2-dm-104-1, -104-6, -104-8 (the three conditions of :104 are
covered by each other at ``target == bare``), dm-129-1 (no caller reads the token), fa2-175-1 (``os.O_RDONLY`` is 0).
"""
import itertools
import os
import subprocess
import unittest
from unittest import mock

from gates.lib import docmove
from gates.lib.result import GateError
from tests import test_docmove as T
from tests.helpers import commit_all

S, PL, D, DP = T.S, T.PL, T.D, T.DP
SPECS_BARE, PLANS_BARE = S[:-1], PL[:-1]
BARES = {"specs": SPECS_BARE, "plans": PLANS_BARE}
FIXED = {"specs": "docs/strict-delivery/specs", "plans": "docs/strict-delivery/plans"}


def comps(path):
    return path.split("/")


def related(target, bare):
    """Hand-written oracle (path components, never a string prefix): a target equal to the source directory, below it,
    or above it (a proper ancestor) overlaps it."""
    a, b = comps(target), comps(bare)
    n = min(len(a), len(b))
    return a[:n] == b[:n]


def targets_for(bare):
    """The full product of relations of a target to one source directory (its dimensions: equal, below, above,
    a string prefix that is no path prefix, an extension that is no path below, unrelated)."""
    parent, last = bare.rsplit("/", 1)
    return [
        ("equal", bare),
        ("below", bare + "/new"), ("below-deep", bare + "/new/deep"),
        ("above", "docs"), ("above-near", parent),
        ("prefix-of-name", bare[:-1]), ("prefix-of-parent", parent[:-3]), ("prefix-short", "doc"),
        ("prefix-one", "d"), ("prefix-in-name", parent + "/" + last[:2]),
        ("extended", bare + "2"), ("extended-dash", bare + "-x"), ("extended-dot", bare + ".d"),
        ("unrelated", "elsewhere"), ("unrelated-deep", "docs/strict-delivery"),
    ]


class ListingTest(T.ApplyBase):
    def test_a1_listing_argv(self):  # A1: the exact argv of the two listings (-z, --stage / --others, --, SOURCES, literal)
        self.files([S + "a.md"])
        calls = self.trace()
        self.assertEqual(self.pm(), ([(S + "a.md", D + "a.md")], [], []))
        got = [c for c in calls() if "ls-files" in c]
        self.assertEqual(got, [
            ["-C", self.r, "ls-files", "-z", "--stage"],  # gitinfo.tracked_files (not under test)
            ["--literal-pathspecs", "-C", self.r, "ls-files", "-z", "--stage", "--", S, PL],
            ["--literal-pathspecs", "-C", self.r, "ls-files", "-z", "--others", "--", S, PL],
        ])

    def test_a1_extra_name_untracked(self):  # A1: a top-level file named X- is outside both sources: no note names it
        self.files([S + "a.md"])
        self.put("X-")
        self.assertEqual(self.pm(), ([(S + "a.md", D + "a.md")], [], []))

    def test_a1_extra_name_symlink(self):  # A1: a tracked top-level symlink named X- is outside both sources: no conflict
        self.files([S + "a.md"])
        os.symlink("elsewhere", os.path.join(self.r, "X-"))
        commit_all(self.r, "c")
        self.assertEqual(self.pm(), ([(S + "a.md", D + "a.md")], [], []))

    def test_a1_listing_failure_label(self):  # A1: a listing that git fails is named `ls-files` (the label of the error)
        self.files([S + "a.md"])
        real = subprocess.run
        for mode in ("--stage", "--others"):
            def fake(argv, *a, **k):
                if "--" in argv and mode in argv:
                    return subprocess.CompletedProcess(argv, 1, b"", b"")
                return real(argv, *a, **k)
            with self.subTest(mode=mode), mock.patch("subprocess.run", side_effect=fake):
                with self.assertRaisesRegex(GateError, "^git ls-files failed \\(exit 1\\)$"):
                    self.pm()


class OverlapProductTest(T.Repo):
    def test_b1_target_against_the_sources(self):  # B1: key x relation of the target to the sources, the full product
        self.files([S + "a.md", PL + "b.md"])
        seen = set()
        for key in ("specs", "plans"):
            for relation, target in targets_for(BARES[key]) + targets_for(BARES["plans" if key == "specs" else "specs"]):
                if (key, target) in seen:
                    continue
                seen.add((key, target))
                cfg = {"paths": dict(FIXED)}
                cfg["paths"][key] = target
                want = sorted("paths.%s: overlaps the superpowers source %s" % (key, source)
                              for source in (S, PL) if related(target, source[:-1]))
                with self.subTest(key=key, relation=relation, target=target):
                    moves, conflicts, notes = self.pm(cfg)
                    self.assertEqual(conflicts, want)  # a refused target names no other conflict; an accepted one none
                    self.assertEqual(notes, [])
                    self.assertEqual(len(moves), 2)
        self.assertEqual(len(seen), 2 * 23)  # the generator's size: 15 targets per source, 7 shared by the two lists

    def test_b1_equal_and_sibling_named(self):  # B1: the equal target and the nearest string-prefix sibling, by name
        self.files([S + "a.md", PL + "b.md"])
        self.assertEqual(self.pm({"paths": {"specs": SPECS_BARE, "plans": "p"}})[1],
                         ["paths.specs: overlaps the superpowers source " + S])
        self.assertEqual(self.pm({"paths": {"specs": "docs/superpowers/spec", "plans": "p"}})[1], [])
        self.assertEqual(self.pm({"paths": {"specs": "docs/superpowers/specs2", "plans": "p"}})[1], [])


class TargetOrderTest(T.Repo):
    def test_b1_adjacent_targets(self):  # B1: dst + "/": a name that merely starts with another is no second move onto it
        for first, second in itertools.product(("a", "a.md"), ("ab", "a.md", "a.mdx", "a-b", "a0", "aZ")):
            if second == first or not second.startswith(first):
                continue
            with self.subTest(first=first, second=second):
                top = self.new([S + first, S + second])
                moves, conflicts, notes = docmove.plan_moves(top, T.CFG)
                self.assertEqual(moves, sorted([(S + first, D + first), (S + second, D + second)]))
                self.assertEqual((conflicts, notes), ([], []))

    def test_b1_below_is_refused(self):  # B1: a target that is the directory of another target is one conflict, on the file
        top = self.new([S + "a", PL + "b.md"])
        cfg = {"paths": {"specs": "docs/strict-delivery/specs", "plans": "docs/strict-delivery/specs/a"}}
        moves, conflicts, notes = docmove.plan_moves(top, cfg)
        self.assertEqual(moves, [(PL + "b.md", "docs/strict-delivery/specs/a/b.md"),
                                 (S + "a", "docs/strict-delivery/specs/a")])  # sorted by source: plans before specs
        self.assertEqual(conflicts, ["docs/strict-delivery/specs/a: two moves name the same target"])
        self.assertEqual(notes, [])


class FoundTest(T.Rw):
    def test_j1_directory_candidate(self):  # J1 (:248): the source directory is a candidate only where moves name its target
        self.put("docs/h.md", "dir " + S + " and " + PL + "\n")
        commit_all(self.r, "h")
        got = docmove.rewrites(self.r, [T.M1], [])  # moves under specs only: found is empty for plans
        self.assertEqual(got, ([("docs/h.md", "dir " + D + " and " + PL + "\n")], ["docs/h.md:1: mentions docs/superpowers; not rewritten"], []))
        both = docmove.rewrites(self.r, [T.M1, (PL + "b.md", DP + "b.md")], [])
        self.assertEqual(both, ([("docs/h.md", "dir " + D + " and " + DP + "\n")], [], []))


class ConflictsTest(T.Rw):
    def test_j1_state_record_conflicts(self):  # J1 (:336): with a conflict, no change is returned; the notes and conflicts are
        self.put("docs/h.md", "see " + S + "a.md\n")
        self.put("docs/n.md", "mentions a.md only\n")
        self.put("st/r.yml", "ref: " + S + "a.md\n")
        commit_all(self.r, "c")
        self.assertEqual(docmove.rewrites(self.r, [T.M1], ["st"]),
                         ([], ["docs/n.md:1: mentions a.md; not rewritten"],
                          ["st/r.yml: a state record names a moved path (" + S + "a.md); resolve it by hand before the migration"]))

    def test_j1_no_conflict(self):  # J1 (:336): with no conflict the changes (sorted) and the notes are returned
        self.put("docs/h.md", "see " + S + "a.md\n")
        self.put("docs/n.md", "mentions a.md only\n")
        self.put("st/r.yml", "nothing\n")
        commit_all(self.r, "c")
        self.assertEqual(docmove.rewrites(self.r, [T.M1], ["st"]),
                         ([("docs/h.md", "see " + D + "a.md\n")], ["docs/n.md:1: mentions a.md; not rewritten"], []))


class VersionRowsTest(T.Repo):
    def digits(self, n):
        return "/".join(["9" * 100] * (n // 100) + (["9" * (n % 100)] if n % 100 else []))

    def test_pc1_digits_and_unassigned_code_point(self):  # PC1: 4300 and 4301 digits give one verdict; U+A7C0 is refused
        self.files([S + "a.md"])
        verdicts = []
        for n in (4300, 4301):
            cfg = {"paths": {"specs": "d/" + self.digits(n), "plans": "p"}}
            try:
                verdicts.append(("plan", self.pm(cfg)[1]))
            except GateError as e:
                verdicts.append(("refused", str(e)))
        self.assertEqual(verdicts[0], verdicts[1])
        self.assertEqual(verdicts[0][0], "plan")
        self.assertEqual(verdicts[0][1], [])
        # U+A7C0 is unassigned at Unicode 13.0.0 (the table of print_table) and assigned in 3.13's database: refused on both
        with self.assertRaisesRegex(GateError, "^cfg: paths.specs must be a normalised repo-relative path$"):
            self.pm({"paths": {"specs": "docs/Ꟁ", "plans": "p"}})


if __name__ == "__main__":
    unittest.main()
