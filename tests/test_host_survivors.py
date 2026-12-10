"""Task 4d-mutants (stream-common :84, :103; the host part): the tests that kill the planted bugs of gates/lib/host.py that
survived the 4d full run (CI mutants run 48459094014 on ee8ca35), pin the host refusal reasons (F-20261129-wy4u) and kill the
three jgqm conditions of host.py (4d-mutants-host.py, ids 4dm-ho-*):

* github_remote: d2-ho-78-2 (the label of git's own failure of ``remote get-url``);
* read_state: d2-ho-144-2, -150-2, -162-2 (the three refusal reasons, F-20261129-wy4u), d2-ho-154-1, -3 (MAX_DIGITS with and
  without a leading ``-``), d2-ho-161-4, -6, -8 (a finite float is accepted);
* run: d2-ho-266-2, -5, -7, -10 (argv length 2 and 3, exact types); d2-ho-266-4 is equivalent (dropped in 4d.2.py);
* calls and missing: 4dm-ho-234-*, 4dm-ho-253-1, 4dm-ho-255-1.

A new module (stream-common :103: tests/test_host.py is not made slower). The fakes of tests/test_host.py are reused by name
(``FakeGh`` and the constants are no TestCase); no TestCase of that module is imported, so none of its tests run again here.
Expected values are written by hand from host.py's original text."""
import os

from gates.lib import host
from gates.lib.host import HostError
from gates.lib.result import GateError
from tests.helpers import INT_LIMITS, GitIsolatedTestCase, git, int_limit, make_repo
from tests.test_host import PROT, PROT_OK, REPO, REPO_OK, STATE_KEYS, UNPROT, FakeGh, j


class RemoteSurvivors(GitIsolatedTestCase):
    def setUp(self):
        super().setUp()
        self.r = make_repo(self.work)

    def test_gr_git_failure_names_the_command(self):  # d2-ho-78-2: git's own failure of ``remote get-url`` shows its label
        git(self.r, "config", "remote.origin.url", "https://github.com/o/n")
        git(self.r, "config", "remote.origin.fetch", "a*:b")  # an invalid refspec: the top level reads, get-url dies (128)
        with self.assertRaisesRegex(GateError, r"^git remote get-url failed \(exit 128\)$"):
            host.github_remote(self.r)


class StateSurvivors(GitIsolatedTestCase):
    def setUp(self):
        super().setUp()
        self.r = self.work

    def state(self, rules, slug="o/n", branch="main"):
        return host.read_state(self.r, slug, branch)

    def reason(self, repo_raw=None, prot_raw=None):
        """The text of the ``HostError`` for a body ``gh`` answered (the other body is the valid one)."""
        FakeGh(self, {REPO: (repo_raw if repo_raw is not None else j(REPO_OK), b"", 0),
                      PROT: (prot_raw if prot_raw is not None else j(PROT_OK), b"", 0)})
        with self.assertRaises(HostError) as cm:
            self.state(None)
        return str(cm.exception)

    def test_wy4u_refusal_reasons_exact(self):  # F-20261129-wy4u (RS-J5, RS-J7, J8): each reason as the caller reads it
        flags = '"allow_merge_commit": true, "allow_squash_merge": false, "allow_rebase_merge": false'
        repo_cmd, prot_cmd = "gh api repos/o/n", "gh api repos/o/n/branches/main/protection"
        dup = b'{"allow_merge_commit": true, "allow_merge_commit": false}'
        self.assertEqual(self.reason(repo_raw=dup), repo_cmd + ": invalid JSON (duplicate key)")
        nested = b'{"enforce_admins": {"enabled": true, "enabled": true}}'
        self.assertEqual(self.reason(prot_raw=nested), prot_cmd + ": invalid JSON (duplicate key)")
        for const in ("NaN", "Infinity", "-Infinity"):
            body = ('{"id": %s, %s}' % (const, flags)).encode()
            self.assertEqual(self.reason(repo_raw=body), repo_cmd + ": invalid JSON (the constant %s is not allowed)" % const)
            self.assertEqual(self.reason(prot_raw=('{"enforce_admins": {"enabled": true}, "x": [%s]}' % const).encode()),
                             prot_cmd + ": invalid JSON (the constant %s is not allowed)" % const)
        for num in ("1e999", "-1e999", "1.5e999"):
            body = ('{"id": %s, %s}' % (num, flags)).encode()
            self.assertEqual(self.reason(repo_raw=body),
                             repo_cmd + ": invalid JSON (a number that is not finite is not allowed)", num)
            self.assertEqual(self.reason(prot_raw=('{"enforce_admins": {"enabled": true}, "x": %s}' % num).encode()),
                             prot_cmd + ": invalid JSON (a number that is not finite is not allowed)", num)

    def test_finite_floats_are_accepted(self):  # d2-ho-161-4, -6, -8: a number with a fraction or exponent that is finite
        flags = '"allow_merge_commit": true, "allow_squash_merge": false, "allow_rebase_merge": false'
        for num in ("1.5", "-2.5e3", "0.0", "-0.0", "1e308", "1e-999", "123456789.123456789"):
            with self.subTest(num=num):
                FakeGh(self, {REPO: (('{"score": %s, %s}' % (num, flags)).encode(), b"", 0),
                              PROT: (j(dict(PROT_OK, ratio=1.25)), b"", 0)})
                self.assertEqual(self.state(None), dict(zip(STATE_KEYS, (True, True, True, True, False, False))))

    def test_integer_digit_bound_with_and_without_a_minus(self):  # d2-ho-154-1, -3 (MAX_DIGITS = 600; the - is not a digit)
        flags = '"allow_merge_commit": true, "allow_squash_merge": false, "allow_rebase_merge": false'
        for limit in INT_LIMITS:
            for sign in ("", "-"):
                for digits in (1, 599, 600, 601, 4300, 4301):
                    with self.subTest(limit=limit, sign=sign, digits=digits), int_limit(limit):
                        body = ('{"id": %s%s, %s}' % (sign, "7" * digits, flags)).encode()
                        FakeGh(self, {REPO: (body, b"", 0), PROT: (j(PROT_OK), b"", 0)})
                        if digits <= 600:
                            self.assertTrue(self.state(None)["merge_commit"])
                        else:
                            with self.assertRaisesRegex(HostError, r"^gh api repos/o/n: invalid JSON \(an integer of more "
                                                        r"than 600 digits is not allowed\)$"):
                                self.state(None)

    def test_u_a7c0_in_a_string_passes_unchanged(self):  # PC1: U+A7C0 changes category between 3.9 and 3.13; no check reads it
        flags = '"allow_merge_commit": true, "allow_squash_merge": false, "allow_rebase_merge": false'
        for text in ('"\\ua7c0"', '"Ꟁ"', '"a\\ua7c0bꟁ"'):
            with self.subTest(text=text):
                body = ('{"name": %s, %s}' % (text, flags)).encode("utf-8")
                FakeGh(self, {REPO: (body, b"", 0), PROT: (j(PROT_OK), b"", 0)})
                self.assertEqual(self.state(None)["protected"], True)


class RunSurvivors(GitIsolatedTestCase):
    def test_run_argv_length_and_exact_types(self):  # d2-ho-266-2, -4 (equivalent), -5, -7, -10; X1, B1
        class L(list):
            pass

        class S(str):
            pass
        FakeGh(self, {"api": (b"bare", b"", 0), "api x": (b"one", b"", 0), "api x y": (b"two", b"", 0)})
        self.assertEqual(host.run(self.work, ["gh", "api"]), "bare")  # length 2 passes the length check
        self.assertEqual(host.run(self.work, ["gh", "api", "x"]), "one")  # length 3
        self.assertEqual(host.run(self.work, ["gh", "api", "x", "y"]), "two")
        want = "^argv: must be a list of strings that starts with gh api$"
        for bad in ([], ["gh"], ["api"], L(["gh", "api"]), L(["gh", "api", "x"]), ["gh", "api", S("x")],
                    [S("gh"), "api"], ["gh", S("api")], ("gh", "api"), ["gh", "api", b"x"]):
            with self.subTest(bad=bad), self.assertRaisesRegex(GateError, want):
                host.run(self.work, bad)

    def test_run_root_not_a_directory(self):  # H: the root of ``run`` is a directory (a link to one is read through)
        FakeGh(self, {"api": (b"bare", b"", 0)})
        link = os.path.join(self.tmp, "link")
        os.symlink(self.work, link)
        self.assertEqual(host.run(link, ["gh", "api"]), "bare")
        plain = os.path.join(self.work, "file.txt")
        with open(plain, "w") as fh:
            fh.write("x\n")
        for bad in (os.path.join(self.work, "missing"), plain):
            with self.assertRaisesRegex(GateError, "^root: not a directory$"):
                host.run(bad, ["gh", "api"])
        with self.assertRaisesRegex(GateError, "^root must be a string$"):
            host.run(None, ["gh", "api"])


class ConditionSurvivors(GitIsolatedTestCase):
    """F-20261129-jgqm: the three bare-expression conditions of ``calls`` and ``missing`` (ids 4dm-ho-*)."""

    def test_calls_protected_branch_makes_no_call(self):  # 4dm-ho-234-1, -2, -3
        put = ["gh", "api", "-X", "PUT", "repos/o/n/branches/main/protection", "--input", "-"]
        protected = dict(zip(STATE_KEYS, (True, False, False, True, False, False)))
        self.assertEqual(host.calls(protected, "o/n", "main"), [])  # a protected branch is never written over
        self.assertEqual(host.calls(dict(protected, squash=True, rebase=True), "o/n", "main"), [])
        self.assertEqual(host.calls(UNPROT, "o/n", "main"), [put])  # the control: an unprotected one gets the PUT

    def test_missing_squash_and_rebase_are_each_named(self):  # 4dm-ho-253-1, 4dm-ho-255-1
        everything = dict(zip(STATE_KEYS, (True, True, True, True, False, False)))
        self.assertEqual(host.missing(everything), [])
        self.assertEqual(host.missing(dict(everything, squash=True)), ["squash merge allowed"])
        self.assertEqual(host.missing(dict(everything, rebase=True)), ["rebase merge allowed"])
        self.assertEqual(host.missing(dict(everything, squash=True, rebase=True)),
                         ["squash merge allowed", "rebase merge allowed"])
