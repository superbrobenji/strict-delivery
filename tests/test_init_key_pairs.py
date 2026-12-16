"""Owner answer Q-CFG21-1 (a) (2026-11-29: "init refuses up front the path configs that doctor would FAIL (fail closed), with
its matrix cells. Then land FR-1 (init apply ends with doctor's lines and exit code) from the parked patch."), final
review FR-1 (F-20261129-4uxf): the generated key-against-key matrix of ``init``.

The product: every pair of the 14 ``paths.*`` keys (the state keys and the record directories among them) x the relation
(equal, ``a`` below ``b``, ``a`` above ``b``) x the spelling (exact, upper case by the one explicit ASCII table of Note H-1),
91 x 3 x 2 = 546 cells. A cell sets the two keys, every other key stays at its default, on the ``missing`` hooks layout of
``tests.test_init_reviews.TestPairMatrix`` with the config's ``framework_version`` equal to the framework's (so ``doctor.version``
is no fixture artifact). Each cell runs ``init plan`` and ``init apply`` through ``init.main``; an accepted cell then runs
``doctor.check`` and every line must PASS; a cell ``init`` refuses for the doctor reason is checked against ``doctor``:
the same cell with that refusal switched off writes the tree ``init`` would have written, and ``doctor`` FAILs on it
with the check the refusal names.

``DOCTOR_REFUSED`` is the hand-written oracle (read off the doctor FAIL lines of the first run of this product, written
here by hand); nothing is read from init. ``SEED`` orders the execution. The cell count and digest are pinned.

Split (stream-common :94: a module that runs over 20 minutes per run is not extended): this module keeps the shared fixture ``KeyPairFixture``
(no test method of its own; the other modules reach it as ``tkp.KeyPairFixture``) and the four small matrix tests (generator, seed,
sibling prefix, refused cells). ``test_key_pair_matrix`` (546 cells, about 28 minutes alone at load 16-35) is the one method that is
not moved byte for byte: it runs as three shards, ``tests.test_init_key_pairs_matrix_a``, ``_b`` and ``_c``, each the cells whose
generator index is congruent to 0, 1 or 2 modulo ``SHARDS`` (``shard_of``), in the shuffled order of the one seed; every per-cell
assertion is unchanged, and ``test_shards_cover_the_generator_once`` pins that the three slices are disjoint and complete.
``tests.test_init_key_pairs_planned`` holds the key against planned path family (FR-1 cause (b)) and ``tests.test_init_key_pairs_ascii``
the non-ASCII family (A2, D1). Every other test method moved byte for byte."""
import contextlib
import hashlib
import os
import shutil
import sys
import tempfile
from unittest import mock

from gates.lib import plugin
from gates.tools import doctor, init
from tests import helpers, test_init as ti, test_init_reviews as tir

SEED = 20261129
KEYS = ti.MATRIX_ROWS  # the 14 keys of paths, written out by hand in tests.test_init
FW_VERSION = "0.1.0"
BASE = "pp/q"
RELATIONS = (("equal", BASE, BASE), ("a_below_b", BASE + "/x", BASE), ("a_above_b", BASE, BASE + "/x"))
UP = ti._MATRIX_UP
COUNT = 546
DIGEST = "41333214a5cc31aa7460a759e824cddad7ab3130ba7d7c184c272b90d8b9e554"
REFUSED_GROUPS, REFUSED_CELLS = 27, 53  # 27 (pair, relation) groups; 53 = 2 spellings each, minus the folded specs/plans cell
SAME, INSIDE = "the same path", "one lies inside the other"
IND, REG = "doctor.indexes", "doctor.registers"
RECORD_KEYS = ("decisions", "findings", "claims", "plan_state", "programs", "playbooks")


def _oracle():
    """``{(a, b, relation): (outer key, inner key, relation text, doctor check)}``: by hand, ``a`` before ``b`` in KEYS."""
    out = {}
    # a store directory (a register read by listing: only ``<id>.yml`` records may be in it) holds another state directory
    for store in ("decisions", "findings"):
        for other in ("claims", "plan_state", "programs", "playbooks"):
            out[(store, other, "a_above_b")] = (store, other, INSIDE, IND)
    out[("decisions", "findings", "a_above_b")] = ("decisions", "findings", INSIDE, IND)
    out[("decisions", "findings", "a_below_b")] = ("findings", "decisions", INSIDE, IND)
    # architecture is read as a regular file: no state directory may be at it or below it, nor context nested with it
    for k in RECORD_KEYS:
        out[(k, "architecture", "equal")] = ("architecture", k, SAME, IND)
        out[(k, "architecture", "a_below_b")] = ("architecture", k, INSIDE, IND)
    out[("context", "architecture", "a_below_b")] = ("architecture", "context", INSIDE, IND)
    out[("context", "architecture", "a_above_b")] = ("context", "architecture", INSIDE, IND)
    # reviews is a directory of reports: the context file may not be it, nor above it
    out[("context", "reviews", "equal")] = ("context", "reviews", SAME, REG)
    out[("context", "reviews", "a_above_b")] = ("context", "reviews", INSIDE, REG)
    # doctor compares specs and plans exactly (a case-folded pair passes it); its refusal is for the exact spelling only
    out[("specs", "plans", "equal")] = ("specs", "plans", SAME, IND)
    return out


DOCTOR_REFUSED = _oracle()


def cells():
    """``[(a, b, relation, fold, value of a, value of b)]`` in generator order."""
    out = []
    for i, a in enumerate(KEYS):
        for b in KEYS[i + 1:]:
            for rel, va, vb in RELATIONS:
                for fold in ("exact", "upper"):
                    out.append((a, b, rel, fold, va, vb if fold == "exact" else vb.translate(UP)))
    return out


def digest(cs):
    h = hashlib.sha256()
    for c in cs:
        h.update(("|".join(c) + "\n").encode("utf-8"))
    return h.hexdigest()


def expected_for(cell):
    """The refusal line the oracle gives for ``cell``, or ``None`` when doctor passes the cell or ``init`` refuses it for
    another, older reason."""
    a, b, rel, fold, va, vb = cell
    hit = DOCTOR_REFUSED.get((a, b, rel))
    if hit is None or (fold == "upper" and (a, b) == ("specs", "plans")):
        return None
    outer, inner, relation, check = hit
    val = {a: va, b: vb}
    exact = " (exact spelling)" if (a, b) == ("specs", "plans") else " under the ASCII case map"
    return "%s (%s) and %s (%s): %s%s; doctor refuses this layout (%s)" % (val[outer], outer, val[inner], inner,
                                                                         relation, exact, check)


SHARDS = 3  # test_key_pair_matrix runs as this many shard modules (tests.test_init_key_pairs_matrix_a, _b, _c)
SHARD_REFUSED = (16, 18, 19)  # refused cells (of the 53) in the slices of generator index mod 3 = 0, 1, 2; pinned by the cover test


def shard_of(order, k):
    """The members of ``order`` (generator indexes) whose index is congruent to ``k`` modulo ``SHARDS``, in ``order``'s order."""
    return [i for i in order if i % SHARDS == k]


class KeyPairFixture(ti.More):
    """The shared fixture of the four key pair modules: ``layouts``, ``setUp``, ``sandbox`` and ``case_insensitive``. It holds no
    ``test_`` method (and ``ti.More`` holds none), so a module that subclasses it runs only its own tests."""
    layouts = tir.TestPairMatrix.layouts

    def setUp(self):
        super().setUp()
        self.fw, self.lay, self.ans = self.layouts()

    def sandbox(self, paths, force=False, raw=None):
        """Run ``plan`` and ``apply`` on a fresh copy of the ``missing`` layout holding ``paths``; ``(plan, apply, tree before,
        tree after, doctor FAIL lines or None)``. ``force`` switches the doctor refusal off (the tree init would write): ``True``
        switches off the hand judge ``_doctor_layout`` and the catch-all ``doctor.existing`` (FR1-c 2a1: plan runs it after the kept
        judges, and it refuses the equal specs/plans cell too); ``"hand"`` switches off the hand judge only, so the catch-all
        stands (F-20261215-ejbf); ``raw`` is the config text to write instead of ``paths``."""
        with tempfile.TemporaryDirectory(dir=self.tmp) as d:  # its own cleanup removes the copy
            root = os.path.join(d, "r")
            shutil.copytree(self.lay["missing"], root, symlinks=True)
            if raw is not None:
                with open(os.path.join(root, ".strict-delivery/config.yml"), "w", encoding="utf-8") as fh:
                    fh.write(raw)
            else:
                helpers.write_record(root, ".strict-delivery/config.yml", {
                    "schema": "config/2", "framework_version": FW_VERSION, "profile": "standard",
                    "commands": ti.answers()["commands"], "paths": paths})
            before = ti.snapshot(root)
            with contextlib.ExitStack() as st:
                st.enter_context(mock.patch.object(plugin, "framework_dir", return_value=self.fw))
                st.enter_context(mock.patch.object(init.gitinfo, "head_sha", side_effect=init.GitNotFound("no git")))
                if force:
                    st.enter_context(mock.patch.object(init, "_doctor_layout", return_value=[]))
                if force is True:  # not "hand": the catch-all is the judge that test_refused_cells_refused_at_plan_by_existing shows
                    st.enter_context(mock.patch.object(init.doctor, "existing", return_value=[]))
                plan =self.run_init("plan", "--root", root, "--answers", self.ans[False])[:2]
                apply = self.run_init("apply", "--root", root, "--answers", self.ans[False])[:2]
                fails = None
                if apply[0] == 0 or force:  # FR-1 part B: a forced apply of a doctor-FAIL tree exits 1 (plan :4787)
                    res = doctor.check(["--root", root])
                    fails = [(ln.id, ln.reason) for ln in res.lines if ln.status == "FAIL"]
            return plan, apply, before, ti.snapshot(root), fails

    def case_insensitive(self):
        probe = os.path.join(self.tmp, "CaseProbe")
        with open(probe, "w", encoding="utf-8") as fh:
            fh.write("x")
        return os.path.exists(os.path.join(self.tmp, "caseprobe"))


class TestKeyPairMatrix(KeyPairFixture):
    def test_generator_count_and_digest(self):  # the product is the one pinned: 91 pairs x 3 relations x 2 spellings
        cs = cells()
        self.assertEqual((len(cs), len(set(cs)), len(KEYS)), (COUNT, COUNT, 14))
        self.assertEqual(sorted(KEYS), sorted(ti.config.DEFAULTS["paths"]))
        self.assertEqual(digest(cs), DIGEST)
        self.assertEqual(len(DOCTOR_REFUSED), REFUSED_GROUPS)
        self.assertEqual(sum(1 for c in cs if expected_for(c)), REFUSED_CELLS)

    def test_matrix_seed_printed(self):  # the controller compares the line across the two interpreters
        line = "init key pair matrix seed %d cells %d digest %s" % (SEED, len(cells()), digest(cells()))
        sys.stderr.write(line + "\n")
        self.assertEqual(line, "init key pair matrix seed %d cells %d digest %s" % (SEED, COUNT, DIGEST))

    def test_shards_cover_the_generator_once(self):  # the three shard modules run these slices: disjoint, their union the generator
        cs = cells()
        slices = [shard_of(range(len(cs)), k) for k in range(SHARDS)]
        self.assertEqual(SHARDS, 3)
        self.assertEqual([len(s) for s in slices], [182, 182, 182])  # 546 / 3, written by hand from the count pin
        self.assertEqual(sorted(i for s in slices for i in s), list(range(546)))  # disjoint and complete: each index once
        refused = [sum(1 for i in s if expected_for(cs[i])) for s in slices]
        self.assertEqual(refused, [16, 18, 19])  # the refused cells of each shard, pinned for the shard modules
        self.assertEqual((tuple(refused), sum(refused)), (SHARD_REFUSED, REFUSED_CELLS))

    def test_shard_modules_slice_with_their_own_index(self):  # F-20261210-chmx: the call sites of shard_of, not only its slices
        """Each shard module's ``SHARD`` is its letter's index (a 0, b 1, c 2) and its ``test_key_pair_matrix`` slices the one shuffled
        order with ``order = shard_of(order, SHARD)`` before its first loop. Read from the module source with ``ast`` (a module is
        imported, no cell of the generator runs), so a copied module that keeps another module's ``SHARD``, or drops the slicing call,
        fails here instead of running one third of the generator twice and one third never."""
        import ast
        import importlib
        want = ast.dump(ast.parse("order = shard_of(order, SHARD)").body[0])
        for letter, index in (("a", 0), ("b", 1), ("c", 2)):  # written by hand: the letter's position in the alphabet minus one
            with self.subTest(module="tests.test_init_key_pairs_matrix_" + letter):
                mod = importlib.import_module("tests.test_init_key_pairs_matrix_" + letter)
                with open(mod.__file__, encoding="utf-8") as fh:
                    tree = ast.parse(fh.read())
                consts = [n.value.value for n in tree.body if isinstance(n, ast.Assign) and isinstance(n.value, ast.Constant)
                          and [t.id for t in n.targets if isinstance(t, ast.Name)] == ["SHARD"]]
                self.assertEqual(consts, [index])  # one module-level ``SHARD = <int>``, the index of the module's letter
                self.assertEqual((mod.SHARD, mod.shard_of is shard_of), (index, True))  # the generator's own slicing function
                methods = [m for c in tree.body if isinstance(c, ast.ClassDef) for m in c.body
                           if isinstance(m, ast.FunctionDef) and m.name == "test_key_pair_matrix"]
                self.assertEqual(len(methods), 1)
                body = methods[0].body
                slices = [k for k, s in enumerate(body) if ast.dump(s) == want]
                loops = [k for k, s in enumerate(body) if isinstance(s, ast.For)]
                self.assertEqual(len(slices), 1)  # the slicing call is there, once
                self.assertTrue(loops and slices[0] < loops[0], (slices, loops))  # and runs before the cells are looped over

    def test_sibling_prefix_is_accepted(self):
        """The ``/`` boundary of the doctor refusal: ``pp/q`` and ``pp/qx`` (the first a prefix of the second's text, not a
        parent) are two paths for every one of the 91 key pairs; init accepts the layout and doctor passes every line."""
        n = 0
        for i, a in enumerate(KEYS):
            for b in KEYS[i + 1:]:
                with self.subTest(a=a, b=b):
                    plan, apply, _before, _after, fails = self.sandbox({a: BASE, b: BASE + "x"})
                    self.assertEqual((plan[0], apply[0]), (0, 0), (plan, apply))
                    self.assertEqual(fails, [], (a, b, fails))
                    n += 1
        self.assertEqual(n, 91)

    def test_refused_cells_are_doctor_fails(self):  # the contradiction: the tree init would write FAILs the named check
        ci = self.case_insensitive()
        n = 0
        for cell in cells():
            if expected_for(cell) is None:
                continue
            a, b, rel, fold, va, vb = cell
            check = DOCTOR_REFUSED[(a, b, rel)][3]
            with self.subTest(a=a, b=b, relation=rel, fold=fold):
                plan, apply, _before, _after, fails = self.sandbox({a: va, b: vb}, force=True)
                if fold == "exact" or ci:  # an upper-case spelling is the same path only on a case-insensitive file system
                    # plan :4787: apply exits 1 when any doctor line FAILs, and the files stay
                    self.assertEqual((plan[0], apply[0]), (0, 1), (plan, apply))
                    self.assertIn(check, [fid for fid, _reason in fails], (cell, fails))
                else:
                    self.assertEqual((plan[0], apply[0]), (0, 0), (plan, apply))
                    self.assertEqual(fails, [], (cell, fails))  # a case-sensitive file system: doctor passes, init refuses
                n += 1
        self.assertEqual(n, REFUSED_CELLS)

    def test_refused_cells_refused_at_plan_by_existing(self):
        """F-20261215-ejbf: with only the hand judge off (``force="hand"``) the catch-all ``doctor.existing`` still refuses, at plan,
        the one cell of the 53 whose state is on disk as the config alone: ``specs`` = ``plans`` (exact). The line is doctor's own
        text (``index.py``: "cfg: paths.plans and paths.specs must be different directories", the check ``doctor.indexes``) under the
        key labels, written by hand; plan and apply both exit 1 with it and write nothing. The other 52 cells stay plan 0 (the hand
        judge is their only refuser), so the test above shows apply's doctor FAIL for them."""
        want = ("pp/q (paths.specs, paths.plans): cfg: paths.plans and paths.specs must be different directories; "
                "doctor refuses this repository state (doctor.indexes)")
        plan, apply, before, after, fails = self.sandbox({"specs": BASE, "plans": BASE}, force="hand")
        self.assertEqual((plan[0], apply[0]), (1, 1), (plan, apply))
        for out in (plan[1], apply[1]):
            got = [ln[len("FAIL init.conflict: "):] for ln in out.splitlines() if ln.startswith("FAIL init.conflict: ")]
            self.assertEqual(got, [want], out)
        self.assertEqual(after, before)  # the plan wrote nothing and neither did the apply
        self.assertIn(IND, [fid for fid, _reason in fails], fails)  # and doctor FAILs the same state with the same check
