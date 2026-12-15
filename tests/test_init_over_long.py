"""Final review FR-1, round 3, F-20261206-uxf6 (U1): ``init`` refuses an over-long configured or planned path (a component
over 255 bytes, a joined length over 1023 bytes) as conflict lines, with nothing written. Split from ``tests.test_init``,
which had reached the runner's 2400 s limit under load (stream-common :94); the class builds on ``tests.test_init.More`` the
way ``tests.test_init_key_pairs`` does."""
import errno
import hashlib
import os
import random
import shutil
import sys
import tempfile
import unittest
from unittest import mock

from gates.lib import config, plugin, yamlsub
from gates.tools import doctor, init
from tests import helpers, test_init as ti, test_init_reviews as tir

# Final review FR-1, round 3, F-20261206-uxf6 (U1; owner answer Q-CFG21-1 (a), 2026-11-29: "init refuses up front the path
# configs that doctor would FAIL (fail closed)"; plan :4094, spec section 4: init lists every conflict and writes nothing).
# The class: a configured or planned path that the file system refuses (a component over NAME_MAX, a joined path over
# PATH_MAX). The rule (controller decision, run 24; written by hand here, one portable rule for every platform): every
# configured ``paths.*`` value and every directory or file the plan creates or writes (hook files included), joined to the
# root, with a component over 255 bytes or a joined length over 1023 bytes is a conflict line. The product: the 14 path keys
# (generated from ``config.DEFAULTS["paths"]``) x shape (one long component; a whole path of 100-byte components) x size (at
# the limit: a 255-byte component, a joined length of 1023; one over: 256, 1024), 56 cells.
OL_SEED = 20261210
OL_SHAPES = ("component", "whole")
OL_SIZES = (("at_limit", 0), ("one_over", 1))
OL_COUNT = 56
OL_DIGEST = "413f5d5321d43c34c54164abaf78907a61c32e0a8044333f8758594e9b01583d"
OL_RECORD_KEYS = ("decisions", "findings", "claims", "plan_state", "programs", "playbooks")  # the keys ``_dir_plan`` walks
OL_NAME_CHARS = "abcdefghijklmnopqrstuvwxyz"
OL_COMPONENT = "a component holds more than 255 bytes; init refuses the path on every platform (NAME_MAX)"
OL_JOINED = "the path joined to the root holds more than 1023 bytes; init refuses the path on every platform (PATH_MAX)"
OL_LIMITS = (255, 1023)  # NAME_MAX of a component; PATH_MAX 1024 less its NUL of the joined path


def ol_cells():
    """``[(key, shape, size)]``: the full product, in generator order."""
    return [(key, shape, size) for key in config.DEFAULTS["paths"] for shape in OL_SHAPES for size, _over in OL_SIZES]


def ol_digest(cs):
    h = hashlib.sha256()
    for c in cs:
        h.update(("|".join(c) + "\n").encode("ascii"))
    return h.hexdigest()


def ol_name(rng, size):
    return "".join(rng.choice(OL_NAME_CHARS) for _ in range(size))


def ol_chain(rng, total):
    """A ``/``-joined path of exactly ``total`` bytes (``total`` of at least 1): components of 100 bytes, the last one of
    100 to 200 bytes (the whole path when ``total`` is 200 or less)."""
    parts = []
    while total > 200:
        parts.append(ol_name(rng, 100))
        total -= 101
    parts.append(ol_name(rng, total))
    return "/".join(parts)


def ol_value(rng, shape, over, root):
    """The path a cell configures: ``pp/`` and one component of 255 + ``over`` bytes, or a chain whose join to ``root``
    holds 1023 + ``over`` bytes."""
    if shape == "component":
        return "pp/" + ol_name(rng, 255 + over)
    return ol_chain(rng, 1023 + over - len(os.fsencode(root)) - 1)


def ol_line(path, what, joined=False):
    """The conflict line (with its ``FAIL init.conflict: `` prefix and newline) for ``path``, by hand."""
    return "FAIL init.conflict: %s (%s): %s\n" % (path, what, OL_JOINED if joined else OL_COMPONENT)


class TestOverLongPaths(ti.More):
    """F-20261206-uxf6 (U1): ``init`` refuses, as conflict lines listed with every other conflict and with nothing written, a
    configured ``paths.*`` value or a planned directory, file or hook file whose component is over 255 bytes or whose join to
    the root is over 1023 bytes; a path at the limit is accepted as before (plan and apply exit 0, doctor passes). The
    expected verdicts are written by hand from that rule. Invariants held by the code around it, each kept by a test here or
    in ``TestD1ListsEveryConflict``: nothing is written on any conflict; every conflict source still runs and is listed; D1's
    lines head the list; ``apply`` ends with doctor's lines and exits by its verdict."""
    layouts = tir.TestPairMatrix.layouts
    matrix_main = tir.TestPairMatrix.matrix_main

    def setUp(self):
        super().setUp()
        self.fw, self.lay, self.ans = self.layouts()

    def run_both(self, root, ci=False):
        """``(plan, apply)`` as ``(exit, output)`` on ``root``, and the tree before and after (apply included)."""
        before = ti.snapshot(root)
        plan = self.matrix_main(self.fw, self.ans, "plan", root, ci)
        apply = self.matrix_main(self.fw, self.ans, "apply", root, ci)
        return plan, apply, before, ti.snapshot(root)

    def write_config(self, root, paths):
        helpers.write_record(root, ".strict-delivery/config.yml", {
            "schema": "config/2", "framework_version": "0.1.0", "profile": "standard",
            "commands": ti.answers()["commands"], "paths": paths})

    def sandbox(self, build):
        """Run plan and apply on a fresh copy of the ``missing`` layout whose config holds ``build(root)`` (a ``paths``
        dict): ``(root, paths, plan, apply, tree before, tree after, doctor FAIL ids or None)``."""
        with tempfile.TemporaryDirectory(dir=self.tmp) as d:  # its own cleanup removes the copy; ``self.tmp`` is a real path
            root = os.path.join(d, "r")
            shutil.copytree(self.lay["missing"], root, symlinks=True)
            paths = build(root)
            self.write_config(root, paths)
            plan, apply, before, after = self.run_both(root)
            fails = None
            if apply[0] == 0:
                with mock.patch.object(plugin, "framework_dir", return_value=self.fw):
                    fails = [ln.id for ln in doctor.check(["--root", root]).lines if ln.status == "FAIL"]
            return root, paths, plan, apply, before, after, fails

    def kernel_too_long(self, root, rel):
        """The kernel's own answer for ``lstat(root/rel)``, the call ``_dir_plan`` makes on each prefix of a record key's
        value: ``ENAMETOOLONG`` or not (``ENOENT`` for an absent path)."""
        try:
            os.lstat(os.path.join(root, rel))
        except OSError as e:
            return e.errno == errno.ENAMETOOLONG
        return False

    def refusal(self, key, root, value, joined):
        """The output a refused ``key`` = ``value`` gets, by hand, on the kernel at hand. A key that is not a record key
        gets the one ``paths.<key>`` line. A record key's value is walked by ``_dir_plan`` prefix by prefix (shortest
        first): if the kernel itself refuses the ``lstat`` of a prefix (macOS, for a path over 1023 bytes), the plan stops
        there with ``init.input``, an existing check that names that first prefix; if it refuses none (Linux, PATH_MAX
        4096), every prefix is a planned directory, so the ``paths.<key>`` line is followed by one ``planned directory``
        line for each proper ancestor prefix whose join to the root is over 1023 bytes (F-20261210-7na3)."""
        if key not in OL_RECORD_KEYS:
            return ol_line(value, "paths." + key, joined)
        parts = value.split("/")
        prefixes = ["/".join(parts[:i]) for i in range(1, len(parts) + 1)]
        for rel in prefixes:
            if self.kernel_too_long(root, rel):
                return "FAIL init.input: %s: cannot read (File name too long)\n" % rel
        want = ol_line(value, "paths." + key, joined)
        for rel in prefixes[:-1]:  # the proper ancestors, shortest first
            self.assertLessEqual(max(len(os.fsencode(c)) for c in rel.split("/")), OL_LIMITS[0])  # the callers' ancestors
            if len(os.fsencode(os.path.join(root, rel))) > OL_LIMITS[1]:
                want += ol_line(rel, "planned directory", joined=True)
        return want

    def test_ol_generator_count_and_digest(self):  # the product is the one pinned: 14 keys x 2 shapes x 2 sizes
        cs = ol_cells()
        self.assertEqual((len(cs), len(set(cs)), len(config.DEFAULTS["paths"])), (OL_COUNT, OL_COUNT, 14))
        self.assertEqual(sorted(config.DEFAULTS["paths"]), sorted(ti.MATRIX_ROWS))  # the hand list of the other matrices
        self.assertEqual(ol_digest(cs), OL_DIGEST)
        sys.stderr.write("init over-long path matrix seed %d cells %d digest %s\n" % (OL_SEED, len(cs), ol_digest(cs)))

    def test_ol_matrix(self):
        """L1, L2 and L5 (U1's reproducer cells): each of the 56 cells through ``init.main`` plan and apply. At the limit:
        both exit 0, doctor passes every line (accepted and doctor-FAIL is empty). One over: exit 1, the one line, the tree
        byte for byte unchanged. Filtered members (each listed, its reason): none is unbuildable here; the record keys' one-over
        cells whose last ``lstat`` the kernel itself refuses (``kernel_too_long``) keep the existing ``init.input`` refusal of
        ``_dir_plan`` (an earlier check refuses first, still before any write). probe2's ``long-ascii-*`` cells are the
        ``component`` / ``one_over`` cells (a 256-byte component; the probe's 300 is in ``test_ol_probe_shapes``) and its
        ``deep-ascii-*`` cells the ``whole`` / ``one_over`` cells (1024 bytes; the probe's 1211 in ``test_ol_probe_shapes``)."""
        cs = ol_cells()
        order = list(range(len(cs)))
        random.Random(OL_SEED).shuffle(order)
        counts = {"accepted": 0, "refused": 0, "earlier": 0}
        earlier = []
        for i in order:
            key, shape, size = cs[i]
            over = dict(OL_SIZES)[size]
            rng = random.Random("%d|%s|%s|%s" % (OL_SEED, key, shape, size))
            with self.subTest(key=key, shape=shape, size=size):
                root, paths, plan, apply, before, after, fails = self.sandbox(
                    lambda r: {key: ol_value(rng, shape, over, r)})
                value = paths[key]
                if shape == "component":  # by hand: the cell holds the 255- or 256-byte component and a short join
                    self.assertEqual(max(len(os.fsencode(c)) for c in value.split("/")), 255 + over)
                else:
                    self.assertEqual(len(os.fsencode(os.path.join(root, value))), 1023 + over)
                    self.assertLessEqual(max(len(c) for c in value.split("/")), 200)
                if over == 0:
                    counts["accepted"] += 1
                    self.assertEqual((plan[0], apply[0]), (0, 0), (plan, apply))
                    self.assertEqual(fails, [], (key, shape, fails))
                    self.assertNotEqual(after, before)  # apply wrote
                    continue
                want = self.refusal(key, root, value, shape == "whole")
                if want.startswith("FAIL init.input"):
                    counts["earlier"] += 1
                    earlier.append((key, shape))
                else:
                    counts["refused"] += 1
                self.assertEqual((plan, apply), ((1, want), (1, want)))
                self.assertEqual(after, before)
        self.assertEqual(sum(counts.values()), OL_COUNT)
        if sys.platform == "darwin":  # macOS: lstat of a 256-byte component says ENOENT, a path over 1023 bytes ENAMETOOLONG
            self.assertEqual(counts, {"accepted": 28, "refused": 22, "earlier": 6})
            self.assertEqual(sorted(earlier), sorted((k, "whole") for k in OL_RECORD_KEYS))
        else:  # every other kernel (CI's is Linux, PATH_MAX 4096) refuses no prefix: all 28 one-over cells get the new lines
            self.assertEqual(counts, {"accepted": 28, "refused": 28, "earlier": 0})
            self.assertEqual(earlier, [])
        self.assertTrue(all(k in OL_RECORD_KEYS for k, _s in earlier))
        sys.stderr.write("init over-long path matrix counts %s earlier %s\n" % (sorted(counts.items()), sorted(earlier)))

    def test_ol_probe_shapes(self):
        """The reviewer's own shapes (probe2.py): ``pp/`` and 300 bytes, and 12 components of 100 bytes (1211 bytes), for each
        of the 14 keys: refused, nothing written, the first as a NAME_MAX line and the second as a PATH_MAX line."""
        for key in config.DEFAULTS["paths"]:
            for shape, value in (("long", "pp/" + "a" * 300), ("deep", "/".join(["a" * 100] * 12))):
                with self.subTest(key=key, shape=shape):
                    root, paths, plan, apply, before, after, _fails = self.sandbox(lambda r: {key: value})
                    want = self.refusal(key, root, value, shape == "deep")
                    self.assertEqual((plan, apply), ((1, want), (1, want)))
                    self.assertEqual(after, before)

    def test_ol_one_line_per_path_and_one_reason(self):  # a path with both faults gets one line (the component reason)
        value = "/".join(["a" * 100] * 9 + ["b" * 256])
        for key in ("specs", "plans"):
            with self.subTest(key=key):
                _root, _paths, plan, apply, before, after, _fails = self.sandbox(lambda r: {key: value})
                self.assertEqual((plan, apply), ((1, ol_line(value, "paths." + key)),) * 2)
                self.assertEqual(after, before)

    def test_ol_each_over_long_key_has_its_line(self):  # two keys: a line each, in the order of the paths
        long_a, long_b = "pp/" + "a" * 256, "qq/" + "b" * 256
        _root, _paths, plan, apply, before, after, _fails = self.sandbox(lambda r: {"specs": long_a, "plans": long_b})
        want = ol_line(long_a, "paths.specs") + ol_line(long_b, "paths.plans")
        self.assertEqual((plan, apply), ((1, want), (1, want)))
        self.assertEqual(after, before)

    def test_ol_planned_directory(self):
        """A planned directory (an ancestor of a configured state directory) that is over-long is named too, after the
        configured paths; the configured value itself is one line only (no second line for the directory it creates).
        ``pp`` is absent, so the kernel answers ``ENOENT`` below it on every platform and ``_dir_plan`` plans both."""
        outer = "pp/" + "a" * 256
        value = outer + "/x"
        _root, _paths, plan, apply, before, after, _fails = self.sandbox(lambda r: {"playbooks": value})
        want = ol_line(value, "paths.playbooks") + ol_line(outer, "planned directory")
        self.assertEqual((plan, apply), ((1, want), (1, want)))
        self.assertEqual(after, before)

    def deep_root(self, length, name):
        """A fresh git repository (no template, no commit) whose real path holds exactly ``length`` bytes."""
        base = os.path.join(self.tmp, name)
        root = os.path.join(base, ol_chain(random.Random(OL_SEED), length - len(os.fsencode(base)) - 1))
        os.makedirs(root)
        helpers.git(root, "init", "-q", "-b", "main", "--template=")
        self.assertEqual(len(os.fsencode(os.path.realpath(root))), length)
        return root

    def test_ol_planned_file_inside_a_configured_directory(self):
        """L3: ``.github/workflows`` (a configured directory, ``paths.specs``, within the limit) and the CI workflow file the
        plan writes inside it, which passes the limit: the planned file is named, once. The root holds 986 bytes, so the file
        (``.github/workflows/strict-delivery.yml``, 38 bytes) joins to 1025 and every other path (the longest, the default
        ``docs/strict-delivery/architecture.md``, 36 bytes) joins to 1023 or less. A limit-sized configured directory around
        a planned file cannot be built: the config file itself (``.strict-delivery/config.yml``) would join to over 1023."""
        for n, paths in enumerate(({"specs": "docs/strict-delivery/specs"}, {"specs": ".github/workflows"})):
            with self.subTest(paths=paths):
                root = self.deep_root(986, "deep986-%d" % n)
                self.write_config(root, paths)
                want = ol_line(".github/workflows/strict-delivery.yml", "planned file", joined=True)
                before = ti.snapshot(root)
                for sub in ("plan", "apply"):
                    self.assertEqual(self.matrix_main(self.fw, self.ans, sub, root, True), (1, want), sub)
                    self.assertEqual(ti.snapshot(root), before, sub)
                # the control, ci answered false: every path is within the limit, both accepted (as before)
                self.assertEqual(self.matrix_main(self.fw, self.ans, "plan", root, False)[0], 0)
                code, out = self.matrix_main(self.fw, self.ans, "apply", root, False)
                self.assertEqual(code, 0, out)
                with mock.patch.object(plugin, "framework_dir", return_value=self.fw):
                    self.assertEqual([ln.id for ln in doctor.check(["--root", root]).lines if ln.status == "FAIL"], [])

    def test_ol_hook_files(self):
        """The hook files init plans (or keeps) are planned files: ``git`` decides where they go, so a hooks directory with
        a 256-byte component is made by patching ``gitinfo.hooks_dir`` (the answer of ``rev-parse --git-path hooks``), inside
        the root (named by its path below the root) and outside it (a linked worktree's common directory, named by its
        absolute path); one line per hook file, the directory itself is not a planned file. A directory ``pp`` that is absent
        keeps the kernel's answer below it ``ENOENT``, so ``githooks.status`` sees the hooks as missing, not foreign."""
        root = self.repo("hk-root", commit=False)
        self.write_config(root, {"specs": "docs/strict-delivery/specs"})
        other = os.path.join(self.tmp, "hk-other")
        os.makedirs(other)
        for where, hooks, shown in (("inside", os.path.join(root, "hk", "a" * 256), "hk/" + "a" * 256),
                                    ("outside", os.path.join(other, "pp", "a" * 256), os.path.join(other, "pp", "a" * 256))):
            with self.subTest(where=where), mock.patch.object(init.gitinfo, "hooks_dir", return_value=hooks):
                want = "".join(ol_line(shown + "/" + n, "planned file") for n in ("pre-commit", "pre-push"))
                before = ti.snapshot(root)
                for sub in ("plan", "apply"):
                    self.assertEqual(self.matrix_main(self.fw, self.ans, sub, root, False), (1, want), sub)
                    self.assertEqual(ti.snapshot(root), before, sub)

    D1_SPECS = ("FAIL init.conflict: pp/%s (paths.specs): holds a character outside ASCII space to '~'; init compares "
                "configured paths under the ASCII case map only (Note H-1)\n")

    def test_ol_beside_non_ascii(self):
        """L4: D1's line heads the list; the over-long lines follow, one for the non-ASCII value too (its 260 bytes in UTF-8
        are over the limit: the length is counted in bytes) and one for the ASCII key; nothing is written."""
        long_na = "é" * 130
        long_a = "qq/" + "a" * 256
        _root, _paths, plan, apply, before, after, _fails = self.sandbox(lambda r: {"specs": "pp/" + long_na, "plans": long_a})
        want = (self.D1_SPECS % long_na + ol_line("pp/" + long_na, "paths.specs") + ol_line(long_a, "paths.plans"))
        self.assertEqual((plan, apply), ((1, want), (1, want)))
        self.assertEqual(after, before)

    def test_ol_beside_doctor_layout(self):  # L4: a _doctor_layout pair (a store holding a state directory), then an over-long line
        long_r = "rr/" + "b" * 256
        _root, _paths, plan, apply, before, after, _fails = self.sandbox(
            lambda r: {"decisions": "rec/x", "claims": "rec/x/y", "reviews": long_r})
        want = ("FAIL init.conflict: rec/x (decisions) and rec/x/y (claims): one lies inside the other under the ASCII case "
                "map; doctor refuses this layout (doctor.indexes)\n" + ol_line(long_r, "paths.reviews"))
        self.assertEqual((plan, apply), ((1, want), (1, want)))
        self.assertEqual(after, before)

    def test_ol_beside_doctor_planned(self):  # L4: a _doctor_planned line (reviews equal to CLAUDE.md), then the over-long line
        _root, _paths, plan, apply, before, after, _fails = self.sandbox(
            lambda r: {"reviews": "CLAUDE.md", "specs": "ss/" + "c" * 256})
        want = ("CLAUDE.md (paths.reviews) and CLAUDE.md (planned file): the same path under the ASCII case map; doctor "
                "refuses this layout (doctor.registers)")
        want = "FAIL init.conflict: %s\n" % want + ol_line("ss/" + "c" * 256, "paths.specs")
        self.assertEqual((plan, apply), ((1, want), (1, want)))
        self.assertEqual(after, before)

    def test_ol_beside_a_symlinked_parent(self):  # H1: the check reads path text only; a symlinked parent keeps its own line
        long_v = "lnk/" + "a" * 256
        with tempfile.TemporaryDirectory(dir=self.tmp) as d:
            root = os.path.join(d, "r")
            shutil.copytree(self.lay["missing"], root, symlinks=True)
            os.mkdir(os.path.join(d, "outside"))
            os.symlink(os.path.join(d, "outside"), os.path.join(root, "lnk"))
            self.write_config(root, {"decisions": long_v})
            plan, apply, before, after = self.run_both(root)
            want = "FAIL init.conflict: lnk: is a symlink\n" + ol_line(long_v, "paths.decisions")
            self.assertEqual((plan, apply), ((1, want), (1, want)))
            self.assertEqual(after, before)
            self.assertEqual(os.listdir(os.path.join(d, "outside")), [])

    def test_ol_numeric_text_component(self):
        """PC1: a quoted 4301-digit component is text, over 255 bytes, refused by the new line with no ``int()`` of it (the
        unquoted 4301 digits stay config's ``integer too large``, ``test_numeric_text_in_a_path_key``)."""
        digits = "1" * 4301
        with tempfile.TemporaryDirectory(dir=self.tmp) as d:
            root = os.path.join(d, "r")
            shutil.copytree(self.lay["missing"], root, symlinks=True)
            base = yamlsub.emit({"schema": "config/2", "framework_version": "0.1.0", "profile": "standard",
                                 "commands": ti.answers()["commands"]})
            with open(os.path.join(root, ".strict-delivery/config.yml"), "w", encoding="utf-8") as fh:
                fh.write(base + "paths:\n  specs: '%s'\n" % digits)
            plan, apply, before, after = self.run_both(root)
            want = ol_line(digits, "paths.specs")
            self.assertEqual((plan, apply), ((1, want), (1, want)))
            self.assertEqual(after, before)


if __name__ == "__main__":
    unittest.main()
