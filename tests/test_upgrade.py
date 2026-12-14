"""Task 4e.1 child P1: ``gates.tools.upgrade`` plan side, steps 1 (config) and 6 (profile), ``main``, the root, the output.

Every expected text is a literal written from the plan sentence or the domain table row it cites (task-4e.1-domain.md,
c36-4e1-inv.md item 2), never read back from upgrade.py. The ``config`` step is exercised through ``upgrade.main`` and
``upgrade.plan_upgrade`` on fixture repositories with no remote.
"""
import contextlib
import hashlib
import io
import itertools
import json
import os
import random
import re
import shutil
import stat
import subprocess
import sys
from unittest import mock

from gates.lib import config, migrations, plugin
from gates.lib.result import GateError
from gates.tools import init, upgrade
from tests.helpers import INT_LIMITS, GitIsolatedTestCase, git, int_limit, make_repo, minimal_config, root_forms, within

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PV = "0.1.0"
CFG = ".strict-delivery/config.yml"
USAGE = ("usage: python3 -m gates.tools.upgrade <plan|apply> --root R [--profile light|standard|strict] "
         "[--hooks yes|no] [--ci yes|no]\n")
OLD = "schema: config/1\n# my comment\nframework_version: 0.0.0\nprofile: strict\n"
NEW = "schema: config/2\n# my comment\nframework_version: 0.1.0\nprofile: strict\n"
OLD_DIFF = ("--- a/.strict-delivery/config.yml\n+++ b/.strict-delivery/config.yml\n@@ -1,4 +1,4 @@\n"
            "-schema: config/1\n+schema: config/2\n # my comment\n-framework_version: 0.0.0\n+framework_version: 0.1.0\n"
            " profile: strict\n")
CURRENT = "schema: config/2\nframework_version: 0.1.0\nprofile: strict\n"
DEC = "DEC-20261111-abcd"
NOT_MANAGED = "exists and is not framework-managed"


def snap(path):
    """Tree snapshot, links not followed: (relative path, mode, size, sha256 or link target, mtime_ns)."""
    out = []
    for dp, dns, fns in os.walk(path, followlinks=False):
        for n in sorted(dns + fns):
            p = os.path.join(dp, n)
            st = os.lstat(p)
            digest = None
            if stat.S_ISREG(st.st_mode):
                with open(p, "rb") as fh:
                    digest = hashlib.sha256(fh.read()).hexdigest()
            elif stat.S_ISLNK(st.st_mode):
                digest = os.readlink(p)
            out.append((os.path.relpath(p, path), st.st_mode, st.st_size, digest, st.st_mtime_ns))
    return sorted(out)


def put(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as fh:
        fh.write(data if type(data) is bytes else data.encode("utf-8"))


class S(str):
    pass


class L(list):
    pass


class D(dict):
    pass


class Base(GitIsolatedTestCase):
    def setUp(self):
        super().setUp()
        self.fw = os.path.join(self.tmp, "fw")
        os.makedirs(os.path.join(self.fw, ".claude-plugin"))
        os.makedirs(os.path.join(self.fw, "gates"))
        shutil.copytree(os.path.join(ROOT, "profiles"), os.path.join(self.fw, "profiles"))
        put(os.path.join(self.fw, ".claude-plugin", "plugin.json"), json.dumps({"name": "x", "version": PV}))
        p = mock.patch.object(plugin, "framework_dir", return_value=self.fw)
        p.start()
        self.addCleanup(p.stop)
        self.r = make_repo(self.work, dict(minimal_config(), framework_version=PV))

    def cfg_text(self, text, root=None):
        put(os.path.join(root or self.r, CFG), text)

    def bare_repo(self, name):
        """A repository with no config file and no commit, in its own directory of the sandbox."""
        top = os.path.join(self.tmp, name)
        os.mkdir(top)
        git(top, "init", "-q", "-b", "main")
        return top

    def run_main(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = upgrade.main(list(argv))
        return code, out.getvalue(), err.getvalue()

    def plan(self, *flags, root=None):
        return self.run_main("plan", "--root", root or self.r, *flags)

    def refused(self, line, *flags, root=None, code=1):
        """``plan`` prints exactly the one FAIL line ``line`` and exit ``code``; the tree is unchanged."""
        top = root or self.r
        before = snap(top)
        got = self.plan(*flags, root=top)
        self.assertEqual(got, (code, line + "\n", ""))
        self.assertEqual(snap(top), before)

    def new_text(self, *flags, root=None):
        opts = {"profile": None, "hooks": None, "ci": None}
        for f, v in zip(flags[::2], flags[1::2]):
            opts[f[2:]] = v
        pl = upgrade.plan_upgrade(root or self.r, opts)
        self.assertEqual(len(pl.writes), 1)
        self.assertEqual(pl.writes[0][0], CFG)
        return pl.writes[0][1], pl.writes[0][2]


class FakeConfig3:
    """A registered ``("config", 2)`` step that changes a key, current version 3 (the fake migration of row CF3)."""

    def __enter__(self):
        real = migrations.current_version
        self.stack = contextlib.ExitStack()
        self.stack.enter_context(mock.patch.dict(migrations.MIGRATIONS,
                                                 {("config", 2): lambda row: dict(row, schema="config/3",
                                                                                   base_branch="trunk")}))
        self.stack.enter_context(mock.patch.object(migrations, "current_version",
                                                   side_effect=lambda k: 3 if k == "config" else real(k)))
        self.stack.enter_context(mock.patch.object(config, "CONFIG_TAG", "config/3"))

    def __exit__(self, *exc):
        self.stack.close()


class TestArgv(Base):
    """Row AV (D: AV1-AV15): exit 2, usage on stderr only, nothing read."""

    def usage(self, argv, label=None):
        with mock.patch.object(init, "_check_root", side_effect=AssertionError("the root was read")):
            code, out, err = self.run_main(*argv) if type(argv) is list else self.run_argv(argv)
        self.assertEqual((code, out), (2, ""), label)
        self.assertTrue(err.endswith(USAGE), (label, err))

    def run_argv(self, argv):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = upgrade.main(argv)
        return code, out.getvalue(), err.getvalue()

    def test_argv_type(self):  # AV1, XR
        for argv in (None, ("plan", "--root", self.r), "plan", [None], [b"plan"], [S("plan"), "--root", self.r], 1,
                     L(["plan", "--root", self.r]), ["plan", "--root", S(self.r)]):
            with self.subTest(argv=repr(argv)):
                self.usage(argv, repr(argv))
        code, out, err = self.run_argv(None)
        self.assertTrue(err.startswith("upgrade: argv: must be a list of str\n"), err)

    def test_argv_subcommand_exact(self):  # AV2
        for sub in ([], [""], ["Plan"], ["PLAN"], ["plan "], [" plan"], ["plan\n"], ["plans"], ["pla"],
                    ["--root", self.r], ["apply\x00"], ["\ufeffplan"], ["plan\u0000"]):
            with self.subTest(argv=sub):
                self.usage(sub + (["--root", self.r] if sub[:1] != ["--root"] else []), repr(sub))

    def test_argv_plan_apply_dispatch(self):  # AV3
        self.assertEqual(self.run_main("plan", "--root", self.r), (0, "no changes\n", ""))
        self.assertEqual(self.run_main("apply", "--root", self.r), (1, "FAIL upgrade.input: apply: not built yet\n", ""))

    def test_argv_root_required(self):  # AV4
        for argv in (["plan"], ["apply"], ["plan", "--hooks", "yes"]):
            with self.subTest(argv=argv):
                self.usage(argv)

    def test_argv_root_shapes(self):  # AV5
        for argv in (["plan", "--root"], ["plan", "--root", "a", "--root", "b"], ["plan", "--root=a", "--root=b"],
                     ["plan", "--root", "-x"], ["plan", "--roo", self.r], ["plan", "--roo=" + self.r],
                     ["plan", "--root", self.r, "extra"], ["plan", self.r], ["plan", "--root", self.r, "--root", self.r]):
            with self.subTest(argv=argv):
                self.usage(argv)
        empty = "FAIL upgrade.input: root: must be a non-empty path without NUL\n"
        for argv in (["plan", "--root", ""], ["plan", "--root="]):
            with self.subTest(argv=argv):
                self.assertEqual(self.run_main(*argv), (1, empty, ""))
        code, out, err = self.run_main("plan", "--root=-x")
        self.assertEqual((code, err), (1, ""))
        self.assertTrue(out.startswith("FAIL upgrade.input: -x: "), out)
        self.assertEqual(self.run_main("plan", "--root=" + self.r), (0, "no changes\n", ""))

    def test_argv_profile_choices(self):  # AV6, AV7
        for p in ("light", "standard", "strict"):
            with self.subTest(profile=p):
                self.assertEqual(self.plan("--profile", p)[0], 0)
                self.assertEqual(self.run_main("plan", "--root", self.r, "--profile=" + p)[0], 0)
        for bad in ("", "Strict", "STRICT", "strict ", "\u200bstrict", "extreme", "strict\n", "1", "x" * 5000, "a\x00b"):
            with self.subTest(profile=bad[:12]):
                self.usage(["plan", "--root", self.r, "--profile", bad])
        self.assertEqual(self.plan()[1], "no changes\n")  # absent leaves the profile as it is

    def test_argv_extras_choices(self):  # AV8, AV9
        for flag in ("--hooks", "--ci"):
            for good in ("yes", "no"):
                with self.subTest(flag=flag, value=good):
                    self.assertEqual(self.plan(flag, good), (0, "no changes\n", ""))
            for bad in ("Yes", "YES", "y", "true", "1", "on", "", "yes ", "no\n", "\ufeffyes", "\uff39\uff25\uff33"):
                with self.subTest(flag=flag, value=bad):
                    self.usage(["plan", "--root", self.r, flag, bad])

    def test_argv_repeated_flag(self):  # AV10
        for argv in (["--ci", "yes", "--ci", "no"], ["--hooks", "yes", "--hooks", "yes"],
                     ["--profile", "light", "--profile", "light"], ["--ci=yes", "--ci", "no"]):
            with self.subTest(argv=argv):
                self.usage(["plan", "--root", self.r] + argv)

    def test_argv_no_json_no_unknown_option(self):  # AV11
        for extra in (["--json"], ["--verbose"], ["-h"], ["--help"], ["--ci"], ["--answers", "x"], ["--hook", "yes"],
                      ["--prof", "light"], ["-"], ["--"], ["-r", self.r]):
            with self.subTest(extra=extra):
                self.usage(["plan", "--root", self.r] + extra)
                self.usage(["plan"] + extra + ["--root", self.r])

    def test_argv_flags_before_subcommand(self):  # AV12
        for argv in (["--root", self.r, "plan"], ["--ci", "no", "plan", "--root", self.r]):
            with self.subTest(argv=argv):
                self.usage(argv)

    def test_argv_plan_takes_flags(self):  # AV13
        before = snap(self.r)
        self.assertEqual(self.plan("--hooks", "yes", "--ci", "no", "--profile", "strict"), (0, "no changes\n", ""))
        self.assertEqual(snap(self.r), before)

    def test_argv_usage_stderr_only(self):  # AV14
        for argv in (["plan"], ["nope"], ["plan", "--json", "--root", self.r]):
            code, out, err = self.run_main(*argv)
            self.assertEqual((code, out, err), (2, "", err))
            self.assertEqual(err, USAGE)

    def test_argv_module_main_guard(self):  # AV15
        env = dict(os.environ)
        env.pop("PYTHONPATH", None)
        p = subprocess.run([sys.executable, "-m", "gates.tools.upgrade", "plan", "--root", self.r], cwd=ROOT, env=env,
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        # the real plugin version is not PV: the fixture config differs by its framework_version line only
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertTrue(p.stdout.decode().startswith("--- a/.strict-delivery/config.yml\n"), p.stdout)
        p = subprocess.run([sys.executable, "-m", "gates.tools.upgrade"], cwd=ROOT, env=env, stdout=subprocess.PIPE,
                           stderr=subprocess.PIPE)
        self.assertEqual((p.returncode, p.stdout, p.stderr.decode()), (2, b"", USAGE))


class TestRoot(Base):
    """Row RT (D: RT1-RT9): the root is refused before anything is read."""

    FW_TEXT = "FAIL upgrade.input: %s is the framework's own directory; pass the target repository's top level\n"

    def test_framework_dir_refused_as_root(self):  # F-B4p-1
        fw = self.fw
        before = snap(fw)
        sym = os.path.join(self.tmp, "sym")
        os.symlink(fw, sym)
        symsub = os.path.join(self.tmp, "symsub")
        os.symlink(os.path.join(fw, "gates"), symsub)
        for path in (fw, fw + "/", fw + "/gates", fw + "/nonexistent/x", sym, symsub):
            with self.subTest(path=path):
                self.assertEqual(self.run_main("plan", "--root", path), (1, self.FW_TEXT % path, ""))
        self.assertEqual(snap(fw), before)

    def test_root_framework_config_not_read(self):  # RT6
        put(os.path.join(self.fw, CFG), OLD)
        before = snap(self.fw)
        with mock.patch.object(upgrade.managed, "_inspect", side_effect=AssertionError("the config was read")):
            self.assertEqual(self.run_main("plan", "--root", self.fw), (1, self.FW_TEXT % self.fw, ""))
        self.assertEqual(snap(self.fw), before)

    def test_root_real_framework_checkout_refused(self):
        with mock.patch.object(plugin, "framework_dir", return_value=ROOT):
            code, out, err = self.run_main("plan", "--root", ROOT)
        self.assertEqual((code, out, err), (1, self.FW_TEXT % ROOT, ""))

    def test_root_ancestor_of_framework_is_not_the_framework(self):  # RT4
        code, out, _ = self.run_main("plan", "--root", self.tmp)
        self.assertEqual(code, 1)
        self.assertNotIn("framework's own", out)

    def test_root_forms(self):  # RT1
        forms = root_forms(self.tmp, self.r)
        top_real = os.path.realpath(self.r)
        for name, path, verdict in forms:
            with self.subTest(form=name):
                code, out, err = self.run_main("plan", "--root", path)
                self.assertEqual(err, "")
                if verdict == "ok":  # the root passes; the nested repository has no config
                    self.assertFalse(out.startswith("FAIL upgrade.input"), out)
                    self.assertEqual(code, 1 if name == "nested" else 0, out)
                else:
                    self.assertEqual(code, 1)
                    self.assertTrue(out.startswith("FAIL upgrade.input: %s: " % path), out)
                    self.assertEqual(out.count("\n"), 1)
        sub = [p for n, p, v in forms if n == "sub"][0]
        self.assertEqual(self.run_main("plan", "--root", sub)[1],
                         "FAIL upgrade.input: %s: not the repository top level (%s)\n" % (sub, top_real))

    def test_root_nul_and_empty(self):  # RT5
        text = "FAIL upgrade.input: root: must be a non-empty path without NUL\n"
        for root in ("", "a\x00b", self.r + "\x00"):
            with self.subTest(root=root[-4:]):
                self.assertEqual(self.run_main("plan", "--root", root), (1, text, ""))

    def test_root_not_a_repository(self):
        plain = os.path.join(self.tmp, "plain")
        os.mkdir(plain)
        code, out, _ = self.run_main("plan", "--root", plain)
        self.assertEqual(code, 1)
        self.assertTrue(out.startswith("FAIL upgrade.input: %s: " % plain), out)

    def test_root_non_str(self):  # RT, XR
        for root in (S(self.r), self.r.encode(), None, 5):
            with self.subTest(root=repr(root)[:20]):
                with self.assertRaises(GateError) as cm:
                    upgrade.plan_upgrade(root, {})
                self.assertEqual(str(cm.exception), "root: must be exactly str")


class TestConfig(Base):
    """Rows CF1-CF7: step 1."""

    def test_config_tag_line_edit_keeps_comments(self):  # CF1, the plan's name
        self.cfg_text(OLD)
        before = snap(self.r)
        self.assertEqual(self.plan(), (0, OLD_DIFF, ""))
        self.assertEqual(snap(self.r), before)
        old, new = self.new_text()
        self.assertEqual((old, new), (OLD, NEW))
        self.assertEqual(new.splitlines()[1], "# my comment")
        self.assertIn("config/2", new)

    def test_config_tag_line_edit_per_terminator(self):  # CF1, CD4
        variants = {
            "lf": lambda t: t,
            "crlf": lambda t: t.replace("\n", "\r\n"),
            "no final newline": lambda t: t[:-1],
            "bom": lambda t: "\ufeff" + t,
            "bom crlf no final newline": lambda t: "\ufeff" + t.replace("\n", "\r\n")[:-2],
            "mixed": lambda t: t.replace("\n", "\r\n", 1),
        }
        for name, f in variants.items():
            with self.subTest(variant=name):
                self.cfg_text(f(OLD))
                self.assertEqual(self.new_text(), (f(OLD), f(NEW)))

    def test_config_version_pin_only(self):  # tag current, version older
        self.cfg_text("schema: config/2\n# keep\nframework_version: 0.0.0\nprofile: strict\n")
        self.assertEqual(self.new_text()[1], "schema: config/2\n# keep\nframework_version: 0.1.0\nprofile: strict\n")

    def test_config_other_keys_untouched(self):  # CF1, plan :4920
        text = ("schema: config/1\n\n# a\nframework_version: 0.0.0\nprofile: strict\ncommands:\n  test:   make  test\n"
                "base_branch: develop\n# end\n")
        self.cfg_text(text)
        want = text.replace("config/1", "config/2").replace("framework_version: 0.0.0", "framework_version: 0.1.0")
        self.assertEqual(self.new_text()[1], want)

    def test_framework_version_quote_kept(self):  # CF2, CD6
        for old, new in (("0.0.0", "0.1.0"), ('"0.0.0"', '"0.1.0"'), ("'0.0.0'", "'0.1.0'"),
                         ("   0.0.0", "0.1.0"), ('"0.0.0"   ', '"0.1.0"')):
            with self.subTest(old=old):
                self.cfg_text("schema: config/2\nframework_version:%s%s\nprofile: strict\n"
                              % ("" if old[0] == " " else " ", old))
                self.assertEqual(self.new_text()[1], "schema: config/2\nframework_version: %s\nprofile: strict\n" % new)

    def test_fake_key_migration_commented_refused(self):  # CF3
        self.cfg_text("schema: config/2\n# my comment\nframework_version: 0.0.0\nprofile: strict\n")
        with FakeConfig3():
            self.refused("FAIL upgrade.config: migration changes more than the tag and the file has comments; "
                         "migrate by hand")
        self.cfg_text("schema: config/2\nframework_version: 0.0.0\nprofile: strict\nnote: 'a # b'\n")  # any "#" (Q3 (a))
        with FakeConfig3():
            self.refused("FAIL upgrade.config: migration changes more than the tag and the file has comments; "
                         "migrate by hand")

    def test_fake_key_migration_without_comment_reemitted(self):  # CF3
        self.cfg_text("schema: config/2\nframework_version: 0.0.0\nprofile: strict\n")
        with FakeConfig3():
            self.assertEqual(self.new_text()[1],
                             "schema: config/3\nframework_version: 0.1.0\nprofile: strict\nbase_branch: trunk\n")
            self.assertEqual(self.new_text("--profile", "standard")[1],
                             "schema: config/3\nframework_version: 0.1.0\nprofile: standard\nbase_branch: trunk\n")

    def test_fake_migration_tag_only_keeps_comments(self):  # CF1 with a fake step that changes the tag only
        self.cfg_text("schema: config/2\n# my comment\nframework_version: 0.0.0\nprofile: strict\n")
        with FakeConfig3(), mock.patch.dict(migrations.MIGRATIONS, {("config", 2): lambda r: dict(r, schema="config/3")}):
            self.assertEqual(self.new_text()[1], "schema: config/3\n# my comment\nframework_version: 0.1.0\nprofile: strict\n")

    def test_edited_key_zero_lines_refused(self):  # CF4
        self.cfg_text('"schema": config/1\nframework_version: 0.1.0\nprofile: strict\n')
        self.refused("FAIL upgrade.config: schema: expected exactly one line at column 0, found 0")
        self.cfg_text("  schema: config/1\n  framework_version: 0.0.0\n  profile: strict\n")
        self.refused("FAIL upgrade.config: schema: expected exactly one line at column 0, found 0")
        self.cfg_text("schema: config/2\nframework_version: 0.0.0\n# profile: strict\nprofile: strict\n")
        self.assertEqual(self.new_text()[1], "schema: config/2\nframework_version: 0.1.0\n# profile: strict\nprofile: strict\n")

    def test_edited_key_with_trailing_comment_refused(self):  # CF4, Q3 (a)
        self.cfg_text("schema: config/2\nframework_version: 0.0.0 # pin\nprofile: strict\n")
        self.refused("FAIL upgrade.config: framework_version: line holds a comment; edit it by hand")
        self.cfg_text("schema: config/1 # old\nframework_version: 0.1.0\nprofile: strict\n")
        self.refused("FAIL upgrade.config: schema: line holds a comment; edit it by hand")
        self.cfg_text("schema: config/2\nframework_version: 0.1.0\nprofile: strict # p\n")
        self.refused("FAIL upgrade.config: profile: line holds a comment; edit it by hand", "--profile", "light")
        self.assertEqual(self.plan()[1], "no changes\n")  # a line that is not edited may hold a comment

    def test_config_framework_version_empty(self):
        self.cfg_text("schema: config/1\nframework_version:\nprofile: strict\n")
        self.refused("FAIL upgrade.config: .strict-delivery/config.yml: framework_version: must be a non-empty string")

    def test_config_refused_tag_classes(self):  # CF5, Q4 (a)
        newer = "FAIL upgrade.config: .strict-delivery/config.yml: schema: tag config/3 is newer than this plugin's config/2"
        bad = "FAIL upgrade.config: .strict-delivery/config.yml: schema: must be 'config/2'"
        digits = "9" * 4301
        for tag, line in (("config/3", newer), ("config/" + digits, newer.replace("config/3", "config/" + digits)),
                          ("config/02", bad), ("config", bad),
                          ("config/", bad), ("decision/1", bad), ("2", bad), ("'config/1 '", bad), ("Config/1", bad),
                          ("config/\u0661", bad)):
            for limit in INT_LIMITS:
                with self.subTest(tag=tag[:16], limit=limit), int_limit(limit):
                    self.cfg_text("schema: %s\nframework_version: 0.0.0\nprofile: strict\n" % tag)
                    self.refused(line)

    def test_config_gap_refused(self):  # plan :4847 for the config file
        with FakeConfig3():
            for tag in ("config/1", "config/2"):
                with self.subTest(tag=tag), mock.patch.dict(migrations.MIGRATIONS, {}, clear=False):
                    migrations.MIGRATIONS.pop(("config", 2), None)
                    self.cfg_text("schema: %s\nframework_version: 0.0.0\nprofile: strict\n" % tag)
                    self.refused("FAIL upgrade.migrate..strict-delivery/config.yml: no registered migration from %s" % tag)

    def test_config_refused_invalid(self):  # CF5, Q9 (a)
        pfx = "FAIL upgrade.config: .strict-delivery/config.yml: "
        for body, text in (("base_branch: ''\n", "base_branch: must be a non-empty string"),
                           ("colour: red\n", "unknown key 'colour'"),
                           ("limits:\n  max_depth: 0\n", "limits.max_depth: must be an integer of at least 1"),):
            with self.subTest(body=body):
                self.cfg_text("schema: config/1\nframework_version: 0.0.0\nprofile: strict\n" + body)
                self.refused(pfx + text)
        self.cfg_text("schema: config/1\nprofile: strict\n")
        self.refused(pfx + "framework_version: required key is missing")
        self.cfg_text("schema: config/1\nframework_version: 1\nprofile: strict\n")
        self.refused(pfx + "framework_version: must be a non-empty string")
        self.cfg_text("framework_version: 0.0.0\nprofile: strict\n")
        self.refused(pfx + "schema: required key is missing")
        self.cfg_text("schema: config/1\nframework_version: 0.0.0\n")
        self.refused(pfx + "profile: required key is missing")
        self.cfg_text("- a\n- b\n")
        self.refused(pfx + "the top level must be a mapping")
        self.cfg_text("schema: config/1\nschema: config/1\n")
        self.refused("FAIL upgrade.config: .strict-delivery/config.yml: duplicate key 'schema' (line 2)")
        for profile in ("Strict", "extreme", "1"):
            for flags in ((), ("--profile", "light")):
                with self.subTest(profile=profile, flags=flags):
                    self.cfg_text("schema: config/2\nframework_version: 0.1.0\nprofile: %s\n" % profile)
                    self.refused(pfx + "profile: must be one of light, standard, strict", *flags)

    def test_config_missing(self):  # CF6
        top = self.bare_repo("nocfg")
        self.refused("FAIL upgrade.config: .strict-delivery/config.yml: missing; run /strict-delivery:init", root=top)
        os.mkdir(os.path.join(top, ".strict-delivery"))
        self.refused("FAIL upgrade.config: .strict-delivery/config.yml: missing; run /strict-delivery:init", root=top)

    def test_config_hardening_states(self):  # CF7, :49
        pfx = "FAIL upgrade.config: .strict-delivery/config.yml: "
        outside = os.path.join(self.tmp, "outside")
        os.mkdir(outside)
        put(os.path.join(outside, "config.yml"), CURRENT)
        put(os.path.join(self.tmp, "real.yml"), CURRENT)

        def link(top):
            os.mkdir(os.path.join(top, ".strict-delivery"))
            os.symlink(os.path.join(self.tmp, "real.yml"), os.path.join(top, CFG))

        def dangling(top):
            os.mkdir(os.path.join(top, ".strict-delivery"))
            os.symlink(os.path.join(self.tmp, "nowhere.yml"), os.path.join(top, CFG))

        def directory(top):
            os.makedirs(os.path.join(top, CFG))

        def fifo(top):
            os.mkdir(os.path.join(top, ".strict-delivery"))
            os.mkfifo(os.path.join(top, CFG))

        def parent_link(top):
            os.symlink(outside, os.path.join(top, ".strict-delivery"))

        def parent_file(top):
            put(os.path.join(top, ".strict-delivery"), "x")

        def non_utf8(top):
            put(os.path.join(top, CFG), b"schema: config/1\n\xff\xfe\n")

        for name, make, reason in (("symlink", link, "is a symlink"), ("dangling", dangling, "is a symlink"),
                                   ("directory", directory, NOT_MANAGED), ("fifo", fifo, NOT_MANAGED),
                                   ("parent symlink", parent_link, "parent .strict-delivery is not a directory"),
                                   ("parent file", parent_file, "parent .strict-delivery is not a directory"),
                                   ("non-utf8", non_utf8, NOT_MANAGED)):
            with self.subTest(state=name):
                top = self.bare_repo(name.replace(" ", "-"))
                make(top)
                before = snap(top)
                got = within(lambda: self.plan(root=top))
                self.assertEqual(got, (1, pfx + reason + "\n", ""))
                self.assertEqual(snap(top), before)
        self.assertEqual(snap(outside)[0][3], hashlib.sha256(CURRENT.encode()).hexdigest())


class TestProfile(Base):
    """Row PF1: step 6, over the generated product (profile x overrides x file key)."""

    SEED = 20261215
    PROFILES = ("light", "standard", "strict")
    OVERRIDES = (None, "block.max_tasks", "limits.max_depth")
    FILE_KEY = (False, True)

    @staticmethod
    def buildable(profile, override, file_key):
        """The explicit filter: a file key ``block: {max_tasks: 4}`` is valid only under the starting profile ``light`` and
        an override of ``block.max_tasks`` only under ``strict``, so the pair cannot be built into one valid file."""
        return not (file_key and override == "block.max_tasks")

    @classmethod
    def product(cls):
        full = list(itertools.product(cls.PROFILES, cls.OVERRIDES, cls.FILE_KEY))
        keep = [c for c in full if cls.buildable(*c)]
        random.Random(cls.SEED).shuffle(keep)
        print("PF1 seed=%d dimensions=profile%d x overrides%d x filekey%d product=%d buildable=%d"
              % (cls.SEED, len(cls.PROFILES), len(cls.OVERRIDES), len(cls.FILE_KEY), len(full), len(keep)))
        return keep

    @staticmethod
    def fixture(profile, override, file_key):
        start = "light" if file_key else "strict"
        lines = ["schema: config/2", "framework_version: 0.1.0", "profile: " + start]
        if file_key:
            lines += ["block:", "  max_tasks: 4"]
        if override:
            lines += ["overrides:", "  %s:" % override, "    value: 4", "    decision: " + DEC]
        return start, lines

    @staticmethod
    def verdict(profile, override, file_key):
        """The hand-written rule table: ("idle",), ("edit",) or ("conflict", [lines])."""
        start = "light" if file_key else "strict"
        if profile == start:
            return ("idle",)
        lines = []
        if file_key:  # config.load's order: the preset file key first, then the overrides
            lines.append(".strict-delivery/config.yml: block.max_tasks: preset by profile %s; change it under overrides "
                         "with the authorising decision" % profile)
        if override == "limits.max_depth" or (override == "block.max_tasks" and profile == "light"):
            lines.append("overrides.%s: not a policy key of profile %s" % (override, profile))
        return ("conflict", lines) if lines else ("edit",)

    def test_profile_product(self):
        cases = self.product()
        self.assertEqual(len(cases), 15)
        for profile, override, file_key in cases:
            with self.subTest(profile=profile, override=override, file_key=file_key):
                start, lines = self.fixture(profile, override, file_key)
                text = "\n".join(lines) + "\n"
                self.cfg_text(text)
                before = snap(self.r)
                code, out, err = self.plan("--profile", profile)
                self.assertEqual((err, snap(self.r)), ("", before))
                v = self.verdict(profile, override, file_key)
                if v[0] == "idle":
                    self.assertEqual((code, out), (0, "no changes\n"))
                elif v[0] == "conflict":
                    self.assertEqual((code, out), (1, "".join("FAIL upgrade.conflict: %s\n" % x for x in v[1])))
                else:
                    self.assertEqual(code, 0, out)
                    old, new = self.new_text("--profile", profile)
                    self.assertEqual((old, new), (text, text.replace("profile: " + start, "profile: " + profile)))

    def test_profile_edit_keeps_comments_and_tag_edits(self):
        self.cfg_text(OLD)
        self.assertEqual(self.new_text("--profile", "light")[1], NEW.replace("profile: strict", "profile: light"))

    def test_profile_equal_is_no_edit_no_note(self):  # CD13
        self.assertEqual(self.plan("--profile", "strict"), (0, "no changes\n", ""))

    def test_profile_file_states(self):  # PF10
        os.symlink(os.path.join(self.fw, "profiles", "light.yml"), os.path.join(self.fw, "profiles", "x"))
        put(os.path.join(self.fw, "profiles", "standard.yml"), "schema: profile/1\nprofile: strict\ndefaults:\n  a: 1\npolicy:\n")
        code, out, _ = self.plan("--profile", "standard")
        self.assertEqual(code, 1)
        self.assertTrue(out.startswith("FAIL upgrade.input: profiles/standard.yml: "), out)
        self.assertEqual(out.count("\n"), 1)

    def test_profile_unreadable_framework_manifest(self):  # PO11
        put(os.path.join(self.fw, ".claude-plugin", "plugin.json"), "{")
        code, out, _ = self.plan()
        self.assertEqual(code, 1)
        self.assertTrue(out.startswith("FAIL upgrade.input: .claude-plugin/plugin.json: "), out)


class TestPlanOutput(Base):
    """Rows PO1 and CD10."""

    def test_plan_writes_nothing(self):  # PO1
        for text in (OLD, CURRENT, "schema: config/1\nframework_version: 0.0.0\nprofile: strict\n"):
            with self.subTest(text=text[:20]):
                self.cfg_text(text)
                before = snap(self.r)
                before_fw = snap(self.fw)
                self.assertEqual(self.plan("--profile", "light", "--hooks", "yes", "--ci", "yes")[2], "")
                self.assertEqual((snap(self.r), snap(self.fw)), (before, before_fw))

    def test_plan_idle_prints_no_changes(self):  # the second run of plan :4927
        self.assertEqual(self.plan(), (0, "no changes\n", ""))

    def test_plan_order(self):  # CD10: config, records (sorted by path), the other writes, removals, hooks, notes
        pl = upgrade.UpgradePlan(
            writes=((".gitignore", "a\n", "b\n"), (CFG, "x: 1\n", "x: 2\n"), ("CLAUDE.md", "", "c\n")),
            records=(("r/b.yml", "p: 1\n", "p: 2\n"), ("r/a.yml", "q: 1\n", "q: 2\n")),
            removals=(".github/workflows/strict-delivery.yml",), hooks=(".git/hooks/pre-commit", ".git/hooks/pre-push"),
            notes=("n1", "n2"))
        want = ("--- a/.strict-delivery/config.yml\n+++ b/.strict-delivery/config.yml\n@@ -1 +1 @@\n-x: 1\n+x: 2\n"
                "--- a/r/a.yml\n+++ b/r/a.yml\n@@ -1 +1 @@\n-q: 1\n+q: 2\n"
                "--- a/r/b.yml\n+++ b/r/b.yml\n@@ -1 +1 @@\n-p: 1\n+p: 2\n"
                "--- a/.gitignore\n+++ b/.gitignore\n@@ -1 +1 @@\n-a\n+b\n"
                "--- a/CLAUDE.md\n+++ b/CLAUDE.md\n@@ -0,0 +1 @@\n+c\n"
                "remove .github/workflows/strict-delivery.yml\nhook .git/hooks/pre-commit\nhook .git/hooks/pre-push\n"
                "note: n1\nnote: n2\n")
        with mock.patch.object(upgrade, "plan_upgrade", return_value=pl):
            self.assertEqual(self.plan(), (0, want, ""))
        idle = upgrade.UpgradePlan(notes=("only a note",))
        with mock.patch.object(upgrade, "plan_upgrade", return_value=idle):
            self.assertEqual(self.plan(), (0, "no changes\nnote: only a note\n", ""))

    def test_plan_conflicts_listed_whole(self):  # PO6
        pl = upgrade.UpgradePlan(writes=((CFG, "a\n", "b\n"),), conflicts=("one", "two\n"), notes=("n",))
        with mock.patch.object(upgrade, "plan_upgrade", return_value=pl):
            self.assertEqual(self.plan(), (1, "FAIL upgrade.conflict: one\nFAIL upgrade.conflict: two\\n\n", ""))

    def test_plan_dataclass_is_frozen(self):
        pl = upgrade.plan_upgrade(self.r, {})
        self.assertEqual((pl.writes, pl.records, pl.removals, pl.hooks, pl.conflicts, pl.notes),
                         ((), (), (), (), (), ()))
        with self.assertRaises(Exception):
            pl.writes = ()


class TestExactTypes(Base):
    """Row XR: ``plan_upgrade(root, opts)``; ``main`` is covered by ``test_argv_type``."""

    def test_exact_types_opts(self):
        for opts, text in ((D(), "opts: must be exactly dict"), (None, "opts: must be exactly dict"),
                           ([], "opts: must be exactly dict"), ({"x": None}, "opts: unknown key 'x'"),
                           ({1: None}, "opts: keys must be exactly str"),
                           ({"profile": S("light")}, "opts.profile: must be exactly str or None"),
                           ({"hooks": b"yes"}, "opts.hooks: must be exactly str or None"),
                           ({"ci": 1}, "opts.ci: must be exactly str or None"),
                           ({"profile": "Strict"}, "opts.profile: must be one of light, standard, strict"),
                           ({"hooks": "maybe"}, "opts.hooks: must be one of yes, no"),
                           ({"ci": ""}, "opts.ci: must be one of yes, no")):
            with self.subTest(opts=repr(opts)):
                before = snap(self.r)
                with self.assertRaises(GateError) as cm:
                    upgrade.plan_upgrade(self.r, opts)
                self.assertEqual(str(cm.exception), text)
                self.assertEqual(snap(self.r), before)

    def test_exact_types_accepted(self):
        for opts in ({}, {"profile": None, "hooks": None, "ci": None}, {"profile": "strict", "hooks": "yes", "ci": "no"}):
            with self.subTest(opts=opts):
                self.assertIs(type(upgrade.plan_upgrade(self.r, opts)), upgrade.UpgradePlan)
        self.assertIs(type(upgrade.plan_upgrade(self.r, {"profile": "light"}).writes), tuple)


class TestVersionRows(Base):
    """Row PC1: one verdict and one text on both interpreters."""

    def test_pc1_numeric_text_4300_4301(self):
        for limit in INT_LIMITS:
            for n in (4300, 4301):
                digits = "1" * n
                with self.subTest(limit=limit, n=n), int_limit(limit):
                    self.cfg_text("schema: config/2\nframework_version: 1.0.%s\nprofile: strict\n" % digits)
                    self.assertEqual(self.new_text(), ("schema: config/2\nframework_version: 1.0.%s\nprofile: strict\n"
                                                       % digits, CURRENT))
                    self.cfg_text("schema: config/2\nframework_version: 0.1.0\nprofile: strict\nbase_branch: %s\n" % digits)
                    self.refused("FAIL upgrade.config: .strict-delivery/config.yml: integer too large (line 4)")
                    self.cfg_text("schema: config/2\nframework_version: %s\nprofile: strict\n" % digits)
                    self.refused("FAIL upgrade.config: .strict-delivery/config.yml: integer too large (line 2)")
                    self.cfg_text("schema: config/2\nframework_version: 0.1.0\nprofile: strict\noverrides:\n"
                                  "  block.max_tasks:\n    value: %s\n    decision: %s\n" % (digits, DEC))
                    self.refused("FAIL upgrade.config: .strict-delivery/config.yml: integer too large (line 6)")

    def test_pc1_configured_path_code_point(self):
        # U+1FAE0 is assigned from Unicode 14 (3.13) and unassigned in 13 (3.9.6): the verdict is the frozen table's on both
        self.cfg_text("schema: config/2\nframework_version: 0.1.0\nprofile: strict\npaths:\n  decisions: x\U0001FAE0y\n")
        self.refused("FAIL upgrade.config: .strict-delivery/config.yml: paths.decisions: must be a non-empty normalised "
                     "repo-relative path of printable characters")

    def test_pc1_no_except_star(self):  # BaseExceptionGroup does not exist on 3.9: no ``except*`` in the module
        with open(upgrade.__file__, encoding="utf-8") as fh:
            src = fh.read()
        self.assertIsNone(re.search(r"except\s*\*", src))
        self.assertNotIn("ExceptionGroup", src)


if __name__ == "__main__":
    import unittest
    unittest.main()
