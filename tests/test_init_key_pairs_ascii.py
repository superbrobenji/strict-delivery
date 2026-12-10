"""The non-ASCII family of ``tests.test_init_key_pairs`` (A2, D1, Note H-1): a configured path with a character outside U+0020..U+007E is
refused for every one of the 14 ``paths.*`` keys before the overlap compares, with D1's line (or the earlier check's line); the controls
(ASCII space and tilde accepted, a lone non-ASCII key unchanged, the Kelvin and long s spellings never reaching the compare) and the
numeric text of DF6.

A split from ``tests.test_init_key_pairs`` (stream-common :94: a module that runs over 20 minutes per run is not extended). The fixture
stays defined once, in that module (``tkp.KeyPairFixture``, which holds no test); every method below moved byte for byte, and the
class does not import another module's test class, so no test runs twice."""
import contextlib
import hashlib
import os
import random
import shutil
import sys
import tempfile
from unittest import mock

from gates.lib import plugin, print_table, yamlsub
from gates.tools import init
from tests import helpers, test_init as ti, test_init_key_pairs as tkp

SEED = tkp.SEED
KEYS = tkp.KEYS
FW_VERSION = tkp.FW_VERSION

# A2 (D1): a configured path with a character outside U+0020..U+007E. The eleven fixed characters are written by hand:
# U+212A and U+017F fold to k and s on macOS APFS, U+212B, U+00E9, e + U+0301 (NFD), U+00C9 and U+0130 are the
# canonically equivalent and case-paired spellings, U+00A0, U+0085 and U+FEFF are not printable (config refuses them
# first), U+1F600 is outside the BMP. The sample is 64 printable non-ASCII code points per key, seeded.
FIXED_NON_ASCII = ("K", "ſ", "Å", "é", "é", "É", "İ", " ", "\u0085", "﻿",
                   "\U0001f600")
CONFIG_REFUSED = (" ", "\u0085", "﻿")  # by hand: gates.lib.print_table does not call these printable
SAMPLE_SIZE = 64
A2_COUNT = 14 * (len(FIXED_NON_ASCII) + SAMPLE_SIZE)
A2_DIGEST = "85aadc68c24cbbb7d2dc0e99a4fa2638732069364202412d2ab384ba79c2c3dd"
D1_TEXT = ("%s (paths.%s): holds a character outside ASCII space to '~'; init compares configured paths under the ASCII "
           "case map only (Note H-1)")
CONFIG_TEXT = ("FAIL init.config: .strict-delivery/config.yml: paths.%s: must be a non-empty normalised repo-relative path "
               "of printable characters; run /strict-delivery:doctor and /strict-delivery:upgrade\n")
CONTEXT_TEXT = "FAIL init.input: path: must be a relative path inside the root\n"
# the 14 keys of config.DEFAULTS["paths"] in its order, by hand: D1 lists its lines in this order (config.load merges in place)
DEFAULTS_ORDER = ("state", "decisions", "findings", "claims", "plan_state", "programs", "playbooks", "receipts", "context",
                  "architecture", "index", "specs", "plans", "reviews")


def non_ascii_cells():
    """``[(key, character)]``: per key the eleven fixed characters, then 64 sampled printable non-ASCII code points
    (``print_table.is_printable`` over U+00A1..U+10FFFF, ``random.Random(SEED)`` in key order)."""
    pool = [chr(cp) for cp in range(0xA1, 0x110000) if print_table.is_printable(chr(cp))]
    rng = random.Random(SEED)
    out = []
    for key in KEYS:
        out.extend((key, ch) for ch in FIXED_NON_ASCII)
        out.extend((key, ch) for ch in rng.sample(pool, SAMPLE_SIZE))
    return out


def non_ascii_digest(cs):
    h = hashlib.sha256()
    for key, ch in cs:
        h.update(("%s|%s\n" % (key, ch.encode("unicode_escape").decode("ascii"))).encode("ascii"))
    return h.hexdigest()


def non_ascii_expected(key, ch):
    """The line (with its ``FAIL <id>: `` prefix and newline) a path ``pp/r<ch>x`` under ``key`` gets, by hand: config
    refuses the three not printable ones; ``context`` keeps managed's ``init.input``; every other key gets D1's line."""
    value = "pp/r" + ch + "x"
    if ch in CONFIG_REFUSED:
        return CONFIG_TEXT % key
    if key == "context":
        return CONTEXT_TEXT
    return "FAIL init.conflict: " + D1_TEXT % (value, key) + "\n"


class TestKeyPairAscii(tkp.KeyPairFixture):
    def refuse_in_one_root(self, key, values):
        """``[(value, plan, apply, tree equal)]``: one copy of the ``missing`` layout, its config rewritten for each value;
        every value is refused, so the tree stays the one the rewrite made."""
        out = []
        with tempfile.TemporaryDirectory(dir=self.tmp) as d:  # its own cleanup removes the copy
            root = os.path.join(d, "r")
            shutil.copytree(self.lay["missing"], root, symlinks=True)
            with contextlib.ExitStack() as st:
                st.enter_context(mock.patch.object(plugin, "framework_dir", return_value=self.fw))
                st.enter_context(mock.patch.object(init.gitinfo, "head_sha", side_effect=init.GitNotFound("no git")))
                for value in values:
                    helpers.write_record(root, ".strict-delivery/config.yml", {
                        "schema": "config/2", "framework_version": FW_VERSION, "profile": "standard",
                        "commands": ti.answers()["commands"], "paths": {key: value}})
                    before = ti.snapshot(root)
                    plan = self.run_init("plan", "--root", root, "--answers", self.ans[False])[:2]
                    apply = self.run_init("apply", "--root", root, "--answers", self.ans[False])[:2]
                    out.append((value, plan, apply, ti.snapshot(root) == before))
        return out

    def test_non_ascii_generator_count_and_digest(self):  # A2: 14 keys x (11 fixed + 64 sampled)
        cs = non_ascii_cells()
        self.assertEqual((len(cs), len(KEYS)), (A2_COUNT, 14))
        self.assertTrue(all(any(c < " " or c > "~" for c in ch) for _key, ch in cs))
        self.assertEqual(non_ascii_digest(cs), A2_DIGEST)
        sys.stderr.write("init non-ascii path matrix seed %d cells %d digest %s\n" % (SEED, len(cs), non_ascii_digest(cs)))

    def test_non_ascii_path_refused_for_every_key(self):
        """D1 (controller decision, run 23): init refuses, before the overlap compares, every ``paths.*`` value holding a
        character outside U+0020..U+007E, with ``FAIL init.conflict: <value> (paths.<key>): holds a character outside ASCII
        space to '~'; init compares configured paths under the ASCII case map only (Note H-1)``; nothing is written. A key an
        earlier check refuses keeps its line: config's for a character that is not printable, managed's ``init.input`` for
        ``context``. Note H-1: "Non-ASCII paths never reach the compare" holds for every key."""
        by_key = {}
        for key, ch in non_ascii_cells():
            by_key.setdefault(key, []).append(ch)
        n = refused = 0
        for key in KEYS:
            values = ["pp/r" + ch + "x" for ch in by_key[key]]
            for ch, (value, plan, apply, same) in zip(by_key[key], self.refuse_in_one_root(key, values)):
                with self.subTest(key=key, ch=ch.encode("unicode_escape").decode("ascii")):
                    want = non_ascii_expected(key, ch)
                    self.assertEqual((plan, apply), ((1, want), (1, want)))
                    self.assertTrue(same)
                    refused += want.startswith("FAIL init.conflict: ")
                    n += 1
        self.assertEqual(n, A2_COUNT)
        self.assertEqual(refused, 13 * (len(FIXED_NON_ASCII) - len(CONFIG_REFUSED) + SAMPLE_SIZE))  # every key but context

    def test_non_ascii_context_beside_every_other_non_ascii_key(self):
        """F-20261206-dzkm (U2), round 3 of the FR-1 final review: ``context`` keeps managed's ``init.input`` only when it is
        the one non-ASCII value (the lone control below); beside any other non-ASCII key, ``init`` lists every non-ASCII
        key's D1 line, ``context``'s included, in the order of ``config.DEFAULTS["paths"]`` (written out by hand in
        ``DEFAULTS_ORDER``); exit 1, nothing written, ``plan`` and ``apply`` alike. Members: ``context`` with each of the
        other 13 keys (the list is ``KEYS``, pinned equal to the 14 keys of DEFAULTS) and ``context`` with three keys. The
        expected lines are built from ``D1_TEXT``, not read from ``init``."""
        self.assertEqual(sorted(DEFAULTS_ORDER), sorted(KEYS))
        others = [k for k in KEYS if k != "context"]
        self.assertEqual(len(others), 13)
        members = [(k,) for k in others] + [("specs", "plans", "reviews")]
        for extra in members:
            values = {"context": "ctx/é.md"}
            values.update({k: "pp/%s/é" % k for k in extra})
            with self.subTest(keys=("context",) + extra):
                want = "".join("FAIL init.conflict: " + D1_TEXT % (values[k], k) + "\n" for k in DEFAULTS_ORDER if k in values)
                self.assertEqual(want.count("\n"), 1 + len(extra))
                plan, apply, before, after, _fails = self.sandbox(values)
                self.assertEqual((plan, apply), ((1, want), (1, want)))
                self.assertEqual(after, before)

    def test_lone_non_ascii_context_and_lone_other_keys_are_unchanged(self):  # U2c and U2a controls
        plan, apply, before, after, _fails = self.sandbox({"context": "ctx/é.md"})
        self.assertEqual((plan, apply), ((1, CONTEXT_TEXT), (1, CONTEXT_TEXT)))
        self.assertEqual(after, before)
        for keys in (("specs",), ("specs", "plans")):  # context stays ASCII: D1's line for each key, as before
            values = {k: "pp/%s/é" % k for k in keys}
            want = "".join("FAIL init.conflict: " + D1_TEXT % (values[k], k) + "\n" for k in DEFAULTS_ORDER if k in values)
            plan, apply, before, after, _fails = self.sandbox(values)
            self.assertEqual((plan, apply), ((1, want), (1, want)), keys)
            self.assertEqual(after, before)

    def test_ascii_space_and_tilde_are_accepted_in_every_key(self):  # A2 controls: the two ends of the rule
        for key in KEYS:
            for ch in (" ", "~"):
                with self.subTest(key=key, ch=ch):
                    value = "pp/r" + ch + "x"
                    plan, apply, _before, _after, fails = self.sandbox({key: value})
                    self.assertEqual((plan[0], apply[0]), (0, 0), (plan, apply))
                    self.assertEqual(fails, [], (key, ch, fails))
                    self.assertNotIn("holds a character outside", plan[1] + apply[1])

    def test_non_ascii_never_reaches_the_compare(self):  # Note H-1: the pair a Unicode fold would equate gets D1's line only
        # decisions rec/k with claims rec/<KELVIN SIGN>/x: on macOS APFS doctor FAILs this (the Kelvin sign folds to k)
        # while the ASCII map sees two paths; init now refuses the Kelvin spelling instead of accepting it
        for ch, ascii_letter in (("K", "k"), ("ſ", "s")):
            with self.subTest(char=hex(ord(ch))):
                self.assertEqual(init._fold("rec/" + ch), "rec/" + ch)  # the one ASCII table leaves the character alone
                plan, apply, before, after, _fails = self.sandbox({"decisions": "rec/" + ascii_letter,
                                                                   "claims": "rec/%s/x" % ch})
                want = "FAIL init.conflict: " + D1_TEXT % ("rec/%s/x" % ch, "claims") + "\n"
                self.assertEqual((plan, apply), ((1, want), (1, want)))
                self.assertEqual(after, before)

    def test_numeric_text_in_a_path_key(self):  # DF6: 4300 and 4301 digits: one verdict, no int() runs in the new code
        base = yamlsub.emit({"schema": "config/2", "framework_version": FW_VERSION, "profile": "standard",
                             "commands": ti.answers()["commands"]})
        for n in (4300, 4301):
            with self.subTest(digits=n):
                plan, apply, before, after, _fails = self.sandbox(None, raw=base + "paths:\n  decisions: " + "1" * n + "\n")
                want = ("FAIL init.config: .strict-delivery/config.yml: integer too large (line 10); "
                        "run /strict-delivery:doctor and /strict-delivery:upgrade\n")
                self.assertEqual((plan, apply), ((1, want), (1, want)))
                self.assertEqual(after, before)