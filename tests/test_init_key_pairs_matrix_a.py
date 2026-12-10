"""Shard A of 3 of ``tests.test_init_key_pairs.TestKeyPairMatrix.test_key_pair_matrix`` (DF1, DF2): the cells of the one 546-cell generator
whose generator index is congruent to 0 modulo 3 (``tkp.shard_of``: the 182 cells 0, 3, 6, ... of the generator), run in the order the one seeded
shuffle gives the whole product. Every per-cell assertion is the unchanged one; the sums are the shard's own (its cell count and
``tkp.SHARD_REFUSED[0]``), and ``tests.test_init_key_pairs.test_shards_cover_the_generator_once`` pins that the three slices are
disjoint and complete.

A split from ``tests.test_init_key_pairs`` (stream-common :94: a module that runs over 20 minutes per run is not extended; the method
alone ran about 28 minutes at load 16-35). The fixture stays defined once, in that module (``tkp.KeyPairFixture``, which holds no
test), and the class does not import another module's test class, so no test runs twice."""
import random
import sys

from tests import test_init_key_pairs as tkp

SEED = tkp.SEED
SHARD = 0
SHARD_REFUSED = tkp.SHARD_REFUSED
cells = tkp.cells
expected_for = tkp.expected_for
shard_of = tkp.shard_of


class TestKeyPairMatrixShardA(tkp.KeyPairFixture):
    def test_key_pair_matrix(self):  # DF1, DF2: every cell of this shard; refused iff doctor would FAIL the tree (class (i))
        cs = cells()
        order = list(range(len(cs)))
        random.Random(SEED).shuffle(order)
        order = shard_of(order, SHARD)  # this shard's cells, in the one seeded order
        counts = {"doctor_refused": 0, "older_refusal": 0, "accepted": 0}
        for i in order:
            cell = cs[i]
            a, b, rel, fold, va, vb = cell
            with self.subTest(a=a, b=b, relation=rel, fold=fold):
                plan, apply, before, after, fails = self.sandbox({a: va, b: vb})
                want = expected_for(cell)
                if want is not None:
                    counts["doctor_refused"] += 1
                    line = "FAIL init.conflict: %s\n" % want
                    self.assertEqual((plan, apply), ((1, line), (1, line)))
                    self.assertEqual(after, before)
                elif plan[0] != 0:  # an older refusal (conflict, input error): no doctor reason, nothing written
                    counts["older_refusal"] += 1
                    self.assertNotEqual(apply[0], 0, (plan, apply))
                    self.assertNotIn("doctor refuses this layout", plan[1] + apply[1])
                    self.assertEqual(after, before)
                else:
                    counts["accepted"] += 1
                    self.assertEqual((plan[0], apply[0]), (0, 0), (plan, apply))
                    self.assertEqual(fails, [], (cell, fails))  # class (i) is empty: nothing doctor FAILs is accepted
        self.assertEqual(sum(counts.values()), len(order))
        self.assertEqual(counts["doctor_refused"], SHARD_REFUSED[SHARD])
        sys.stderr.write("init key pair matrix shard %d counts %s\n" % (SHARD, sorted(counts.items())))
