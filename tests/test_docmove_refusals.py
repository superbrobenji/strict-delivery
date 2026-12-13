"""Tests of the three path-refusal conditions of gates/lib/docmove.py (Task 4d-mutants, part DOCMOVE-A): ``_cfg_text``
(the ``paths.specs`` and ``paths.plans`` texts, reached through ``plan_moves``), ``_pair_list`` (the moves, reached
through ``rewrites`` and ``apply_moves``) and ``_changes_list`` (the changes, reached through ``apply_moves``).

Every test goes through the production call path on a fixture repository in the test's own mkdtemp sandbox; no
helper of the code under test is called. Expected verdicts and message texts are written by hand from the plan and the
original text of the code; nothing is read back from the code.

Generator of the member values (stream-common :79): ``values()`` is the full product
``PREFIXES x MIDS x SUFFIXES`` plus ``SPECIAL``, without duplicates; the empty string is filtered out (a different
message, own row). Dimensions: PREFIXES ("", "/", "//", "./", "../") x MIDS (the clean relative paths "a", "x", "X",
"d/b", "e.f", "..g", "h.." and the unclean "a//b", "a/./b", "a/../b", "a<newline>b", "a<NUL>b") x SUFFIXES ("", "/",
"/.", "/.."); SPECIAL are ".", "..", "/", "//", "./.", "a/b/". Every member is buildable as a string; the members
that are not buildable as a file (the ones holding NUL) are only ever refused, never created. The expected verdict
comes from ``_spec_refused``, written from the rule "a normalised relative path: no leading, trailing or doubled
slash, no component ``.`` or ``..``, no NUL; no newline either, except in a change path, whose rule has no newline
clause". Operand coverage: each operand of ``_cfg_text``'s condition is the only one to refuse at least one member.
In ``_pair_list`` the newline, NUL, empty-component, ``.`` and ``..`` operands each refuse a member that no other
operand refuses, and its leading-slash and trailing-slash operands refuse nothing its empty-component clause does
not; in ``_changes_list`` the NUL, empty-component, ``.`` and ``..`` operands each do, and its empty-path and
leading-slash operands refuse nothing its empty-component clause does not (those ids are dropped as equivalent in
4d.2.py; F-20261211-689n). The clean
members (the ones with no prefix and no suffix) pin the over-refusing operands (a start or end character, a letter).
"""
import copy
import itertools
import os
import tempfile
import unittest

from gates.lib import config, docmove
from gates.lib.result import GateError
from tests.helpers import GitIsolatedTestCase, commit_all, make_repo

CFG = copy.deepcopy(config.DEFAULTS)
PREFIXES = ("", "/", "//", "./", "../")
MIDS = ("a", "x", "X", "d/b", "e.f", "..g", "h..", "a//b", "a/./b", "a/../b", "a\nb", "a\0b")
SUFFIXES = ("", "/", "/.", "/..")
SPECIAL = (".", "..", "/", "//", "./.", "a/b/")
CFG_MSG = "cfg: paths.%s must be a normalised repo-relative path"
PAIR_MSG = "moves: item %d holds a path that is not a normalised repo-relative path"
SAME_MSG = "moves: item %d repeats a path or moves a file onto itself"
CHG_MSG = "changes: item %d path must be a relative path inside the root"


def values():
    out = []
    for p, m, s in itertools.product(PREFIXES, MIDS, SUFFIXES):
        if p + m + s not in out:
            out.append(p + m + s)
    for v in SPECIAL:
        if v not in out:
            out.append(v)
    return out


def _spec_refused(v, newline_refused=True):
    comps = v.split("/")
    return (v == "" or v.startswith("/") or v.endswith("/") or "//" in v or "." in comps or ".." in comps
            or "\0" in v or (newline_refused and "\n" in v))


def accepted(newline_refused=True):
    return [v for v in values() if not _spec_refused(v, newline_refused)]


class Sandboxed(GitIsolatedTestCase):
    def setUp(self):
        super().setUp()
        self.r = make_repo(self.work)
        commit_all(self.r, "c")

    def fresh(self, files=()):
        """A new repository in the test's own sandbox with the tracked files ``files`` (name, text)."""
        top = tempfile.mkdtemp(dir=self.tmp)
        make_repo(top)
        for name, text in files:
            p = os.path.join(top, *name.split("/"))
            os.makedirs(os.path.dirname(p), exist_ok=True)
            with open(p, "w") as fh:
                fh.write(text)
        commit_all(top, "c")
        return top

    def refused(self, fn, text):
        with self.assertRaises(GateError) as cm:
            fn()
        self.assertEqual(str(cm.exception), text)


class CfgTextTest(Sandboxed):
    def cfg(self, key, value):
        c = copy.deepcopy(CFG)
        c["paths"][key] = value
        return c

    def test_generated_operand_by_value(self):  # G1 (_cfg_text :41), M1 (d2-dm-43-2)
        n_ok = 0
        for key in ("specs", "plans"):
            for v in values():
                with self.subTest(key=key, value=v):
                    if _spec_refused(v):
                        self.refused(lambda: docmove.plan_moves(self.r, self.cfg(key, v)), CFG_MSG % key)
                    else:
                        self.assertEqual(docmove.plan_moves(self.r, self.cfg(key, v)), ([], [], []))
                        n_ok += 1
        self.assertEqual(n_ok, 2 * len(accepted()))
        self.assertEqual(len(accepted()), 7)

    def test_empty_has_its_own_message(self):  # G1 empty string
        for key in ("specs", "plans"):
            self.refused(lambda: docmove.plan_moves(self.r, self.cfg(key, "")),
                         "cfg: paths.%s must be a non-empty string" % key)

    def test_non_utf8_and_outside_root(self):  # H: a lone surrogate (is_printable), outside the root (.. / leading /)
        for key in ("specs", "plans"):
            for v in ("a\udc80b", "\udc80", "../x", "x/../../y", "/tmp/outside", "../.."):
                with self.subTest(key=key, value=v):
                    self.refused(lambda: docmove.plan_moves(self.r, self.cfg(key, v)), CFG_MSG % key)

    def test_equal_and_contained_are_not_this_condition(self):  # H: the condition judges text only
        for specs, plans in (("docs/x", "docs/x"), ("docs/x", "docs/x/y"), ("docs/x/y", "docs/x")):
            with self.subTest(specs=specs, plans=plans):
                c = copy.deepcopy(CFG)
                c["paths"]["specs"], c["paths"]["plans"] = specs, plans
                moves, conflicts, notes = docmove.plan_moves(self.r, c)
                self.assertEqual(moves, [])
        c = copy.deepcopy(CFG)
        c["paths"]["specs"] = c["paths"]["plans"] = "docs/x"
        self.assertIn("paths.specs: equals paths.plans", docmove.plan_moves(self.r, c)[1])

    def test_pc1_digits_and_a7c0(self):  # PC1: 4300/4301 digits, U+A7C0 (frozen Unicode 13 table: unassigned on both)
        for n in (4300, 4301):
            self.assertEqual(docmove.plan_moves(self.r, self.cfg("specs", "1" * n)), ([], [], []))
            self.refused(lambda: docmove.plan_moves(self.r, self.cfg("specs", "/" + "1" * n)), CFG_MSG % "specs")
            self.refused(lambda: docmove.plan_moves(self.r, self.cfg("plans", "1" * n + "/..")), CFG_MSG % "plans")
        self.refused(lambda: docmove.plan_moves(self.r, self.cfg("specs", "aꟀb")), CFG_MSG % "specs")


class PairListTest(Sandboxed):
    def moves_at(self, idx, pos, v):
        """``idx`` clean items, then one item holding ``v`` as its source (pos 0) or target (pos 1)."""
        clean = [("c%d/s" % i, "c%d/d" % i) for i in range(idx)]
        return clean + [(v, "zz/ok") if pos == 0 else ("zz/ok", v)]

    def test_generated_operand_by_value(self):  # G1 (_pair_list :58-59), M1 (d2-dm-60-2)
        n_ok = 0
        for v, pos, idx in itertools.product(values(), (0, 1), (0, 1)):
            moves = self.moves_at(idx, pos, v)
            with self.subTest(value=v, pos=pos, idx=idx):
                if _spec_refused(v):
                    self.refused(lambda: docmove.rewrites(self.r, moves, []), PAIR_MSG % idx)
                    self.refused(lambda: docmove.apply_moves(self.r, moves, []), PAIR_MSG % idx)
                else:
                    self.assertEqual(docmove.rewrites(self.r, moves, [])[2], [])
                    n_ok += 1
        self.assertEqual(n_ok, 4 * len(accepted()))

    def test_accepted_values_move_for_real(self):  # G1 clean members through apply_moves, both positions
        for v in accepted():
            for pos in (0, 1):
                with self.subTest(value=v, pos=pos):
                    top = self.fresh([(v, "t\n")] if pos == 0 else [("s0", "t\n")])
                    move = (v, "mv/f") if pos == 0 else ("s0", v)
                    docmove.apply_moves(top, [move], [])
                    self.assertTrue(os.path.isfile(os.path.join(top, *move[1].split("/"))))
                    self.assertFalse(os.path.lexists(os.path.join(top, *move[0].split("/"))))

    def test_empty_has_its_own_message(self):  # G1 empty string
        for moves in ([("", "b")], [("a", "")]):
            self.refused(lambda: docmove.rewrites(self.r, moves, []),
                         "moves: item 0 must be a (src, dst) pair of non-empty strings")

    def test_same_message(self):  # M1 (d2-dm-66-2): equal, repeated source, repeated target
        for idx, moves in ((0, [("a", "a")]), (1, [("a", "b"), ("a", "c")]), (1, [("a", "c"), ("b", "c")]),
                           (2, [("p", "q"), ("r", "s"), ("t", "t")])):
            with self.subTest(moves=moves):
                self.refused(lambda: docmove.rewrites(self.r, moves, []), SAME_MSG % idx)
                self.refused(lambda: docmove.apply_moves(self.r, moves, []), SAME_MSG % idx)

    def test_non_utf8_and_outside_root(self):  # H: a lone surrogate passes the text condition, its own check refuses it
        for v in ("a\udc80b", "\udc80"):
            for moves in ([(v, "b")], [("a", v)]):
                with self.subTest(moves=moves):
                    text = "moves: item 0 holds a path that is not encodable as UTF-8"
                    self.refused(lambda: docmove.rewrites(self.r, moves, []), text)
                    self.refused(lambda: docmove.apply_moves(self.r, moves, []), text)
        for v in ("../x", "x/../../y", "/tmp/outside", "../.."):  # outside the root: the text condition
            for moves in ([(v, "b")], [("a", v)]):
                with self.subTest(moves=moves):
                    self.refused(lambda: docmove.rewrites(self.r, moves, []), PAIR_MSG % 0)
                    self.refused(lambda: docmove.apply_moves(self.r, moves, []), PAIR_MSG % 0)

    def test_contained_is_not_this_condition(self):  # H: one path inside the other is accepted by the text condition
        self.assertEqual(docmove.rewrites(self.r, [("a", "a/b")], [])[2], [])
        self.assertEqual(docmove.rewrites(self.r, [("a/b", "a")], [])[2], [])

    def test_pc1_digits_and_a7c0(self):  # PC1: the condition never reads digits as a number; U+A7C0 is just text
        for n in (4300, 4301):
            long = "d/" + "1" * n
            self.assertEqual(docmove.rewrites(self.r, [(long, "zz")], [])[2], [])
            self.assertEqual(docmove.rewrites(self.r, [("zz", long)], [])[2], [])
            self.refused(lambda: docmove.rewrites(self.r, [("/" + "1" * n, "zz")], []), PAIR_MSG % 0)
            self.refused(lambda: docmove.apply_moves(self.r, [("zz", "1" * n + "/")], []), PAIR_MSG % 0)
        self.assertEqual(docmove.rewrites(self.r, [("aꟀb", "zz")], [])[2], [])
        self.assertEqual(docmove.rewrites(self.r, [("zz", "aꟀb")], [])[2], [])


class ChangesListTest(Sandboxed):
    def changes_at(self, idx, v):
        return [("ok%d" % i, "t\n") for i in range(idx)] + [(v, "t\n")]

    def test_generated_operand_by_value(self):  # G1 (_changes_list :352), M1 (the changes message)
        for v, idx in itertools.product(values() + [""], (0, 1)):
            with self.subTest(value=v, idx=idx):
                if v == "" or _spec_refused(v, newline_refused=False):
                    self.refused(lambda: docmove.apply_moves(self.r, [], self.changes_at(idx, v)), CHG_MSG % idx)

    def test_accepted_values_are_written(self):  # G1 clean members (a newline is not refused in a change path)
        names = accepted(newline_refused=False)
        self.assertEqual(sorted(set(names) - set(accepted())), ["a\nb"])
        for v in names:
            with self.subTest(value=v):
                top = self.fresh([(v, "old\n")])
                docmove.apply_moves(top, [], [(v, "new\n")])
                with open(os.path.join(top, *v.split("/"))) as fh:
                    self.assertEqual(fh.read(), "new\n")

    def test_non_utf8_and_outside_root(self):  # H
        text = "changes: item 0 holds a path that is not encodable as UTF-8"
        for v in ("a\udc80b", "\udc80"):
            self.refused(lambda: docmove.apply_moves(self.r, [], [(v, "t")]), text)
        for v in ("../x", "x/../../y", "/tmp/outside", "../.."):
            self.refused(lambda: docmove.apply_moves(self.r, [], [(v, "t")]), CHG_MSG % 0)

    def test_pc1_digits_and_a7c0(self):  # PC1: a 4300 and a 4301 digit component pass the condition, then are missing
        for n in (4300, 4301):
            v = "1" * n
            self.refused(lambda: docmove.apply_moves(self.r, [], [(v, "t")]), v + ": missing")
            self.refused(lambda: docmove.apply_moves(self.r, [], [("/" + v, "t")]), CHG_MSG % 0)
        self.refused(lambda: docmove.apply_moves(self.r, [], [("aꟀb", "t")]), "aꟀb: missing")
        top = self.fresh([("aꟀb", "old\n")])
        docmove.apply_moves(top, [], [("aꟀb", "new\n")])
        with open(os.path.join(top, "aꟀb")) as fh:
            self.assertEqual(fh.read(), "new\n")


if __name__ == "__main__":
    unittest.main()
