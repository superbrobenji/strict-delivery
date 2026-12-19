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

from gates.lib import config, gitinfo, managed, migrations, plugin, schema, templates, yamlsub
from gates.lib.result import GateError
from gates.lib.yamlsub import emit
from gates.tools import init, upgrade
from gates.tools import githooks
from tests.helpers import (INT_LIMITS, GitIsolatedTestCase, commit_all, git, int_limit, make_repo, minimal_config,
                           root_forms, within)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PV = "0.1.0"
MANIFEST = {"name": "x", "version": PV, "repository": "https://github.com/acme/framework"}
CLAUDE_MD = "CLAUDE.md"
GITIGNORE = ".gitignore"
WF = ".github/workflows/strict-delivery.yml"
CL_BODY = (
    "## strict-delivery\n\nThis repository follows the strict-delivery process. Invoke the `strict-delivery` skill at the "
    "start of every session, after a compaction and before every change of any size.\n\n"
    "Document locations. These override superpowers' default save paths:\n\n"
    "- Specs: `docs/strict-delivery/specs`\n- Plans: `docs/strict-delivery/plans`\n"
    "- Reviews: `docs/strict-delivery/reviews`\n- Architecture: `docs/strict-delivery/architecture.md`\n"
    "- Project playbooks: `.strict-delivery/playbooks`\n\n"
    "The base playbook of the strict-delivery plugin is read in place from the plugin; the project playbooks add to it and "
    "never replace it.\n\nPrecedence, highest first. Where two layers disagree, the higher layer wins:\n\n"
    "1. This CLAUDE.md: the managed block and the project text.\n"
    "2. The strict-delivery skill and its prompt blocks.\n3. The project playbook.\n"
    "4. The base playbook of the strict-delivery plugin.\n5. superpowers, unmodified.\n")
GI_LINES = [".strict-delivery/state/decisions/index.yml", ".strict-delivery/state/decisions/in-force.md",
            ".strict-delivery/state/findings/index.yml", "docs/strict-delivery/INDEX.md", ".strict-delivery/receipts/"]
GI_BODY = "".join(line + "\n" for line in GI_LINES)


def claude_block(version=PV, body=CL_BODY):
    return ("<!-- strict-delivery:begin schema=claude-block/1 version=%s -->\n%s<!-- strict-delivery:end -->\n"
            % (version, body))


def ignore_block(version=PV, body=GI_BODY):
    return "# strict-delivery:begin schema=gitignore-block/1 version=%s\n%s# strict-delivery:end\n" % (version, body)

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


def read_text(path):
    with open(path, encoding="utf-8") as fh:
        return fh.read()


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
        put(os.path.join(self.fw, ".claude-plugin", "plugin.json"), json.dumps(MANIFEST))
        p = mock.patch.object(plugin, "framework_dir", return_value=self.fw)
        p.start()
        self.addCleanup(p.stop)
        self.r = make_repo(self.work, dict(minimal_config(), framework_version=PV))
        self.blocks(self.r)

    def blocks(self, top):
        """Both managed blocks at the plugin version, committed: the state in which steps 2-5 plan nothing (P2 fixture)."""
        put(os.path.join(top, CLAUDE_MD), claude_block())
        put(os.path.join(top, GITIGNORE), ignore_block())
        commit_all(top, "blocks")

    def fresh(self, name):
        """A new repository ``name`` in the test's sandbox, with the config at the plugin version and both blocks."""
        top = os.path.join(self.tmp, name)
        os.mkdir(top)
        make_repo(top, dict(minimal_config(), framework_version=PV))
        self.blocks(top)
        return top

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
        self.assertEqual(self.run_main("apply", "--root", self.r), (0, "no changes\n", ""))  # child A1 built apply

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
                    code, out, err = self.plan(flag, good)  # P2: steps 4 and 5 plan the workflow and the hooks under "yes"
                    self.assertEqual((code, err), (0, ""))
                    self.assertEqual(out == "no changes\n", good == "no")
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
        # P2: "--hooks yes" now plans the shims; "no" with none installed plans nothing, so the one-run check keeps its form
        self.assertEqual(self.plan("--hooks", "no", "--ci", "no", "--profile", "strict"), (0, "no changes\n", ""))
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

    def test_fake_migration_unemittable_row_refused(self):  # CF9, HR-CF6: the migrated row that yamlsub.emit refuses (F-20261215-bz5p)
        # A registered step that leaves a lone surrogate in a value. The text is the library's, gates/lib/yamlsub.py:658
        # (EmitError "string contains a lone surrogate"), behind the config path as every step-1 refusal is (D: CF9, :93).
        self.cfg_text("schema: config/2\nframework_version: 0.0.0\nprofile: strict\n")
        step = {("config", 2): lambda row: dict(row, schema="config/3", base_branch="\ud800")}
        with FakeConfig3(), mock.patch.dict(migrations.MIGRATIONS, step):
            self.refused("FAIL upgrade.config: .strict-delivery/config.yml: string contains a lone surrogate")

    def test_config_unreadable_refused(self):  # HR-CF6 (mode 000), D: :342 `<path>: cannot read (<strerror>)` (F-20261215-bz5p)
        path = os.path.join(self.r, CFG)
        before = snap(self.r)
        mode = stat.S_IMODE(os.lstat(path).st_mode)  # the fixture's mode follows the umask: restore what was recorded
        os.chmod(path, 0)
        self.addCleanup(os.chmod, path, mode)
        if os.access(path, os.R_OK):
            self.skipTest("the process reads a mode-000 file")
        got = self.plan()
        os.chmod(path, mode)  # snap reads every file
        self.assertEqual(got, (1, "FAIL upgrade.config: .strict-delivery/config.yml: cannot read (Permission denied)\n", ""))
        self.assertEqual(snap(self.r), before)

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
                          ("config/\u0661", bad), ("config/00", bad), ("config/01", bad), ("config/-1", bad),  # K-M
                          ("config/" + "9" * 4300, newer.replace("config/3", "config/" + "9" * 4300))):  # PC1
            for limit in INT_LIMITS:
                with self.subTest(tag=tag[:16], limit=limit), int_limit(limit):
                    self.cfg_text("schema: %s\nframework_version: 0.0.0\nprofile: strict\n" % tag)
                    self.refused(line)

    def test_config_gap_refused(self):  # plan :4847 for the config file; D: CF12 (the row's test_upgrade_config_gap_refused)
        gap0 = "FAIL upgrade.migrate..strict-delivery/config.yml: no registered migration from config/0"
        self.cfg_text("schema: config/0\nframework_version: 0.0.0\nprofile: strict\n")  # D: CF12, no ("config", 0) step
        self.refused(gap0)
        with FakeConfig3():
            self.cfg_text("schema: config/0\nframework_version: 0.0.0\nprofile: strict\n")
            self.refused(gap0)
            for tag in ("config/1", "config/2"):
                with self.subTest(tag=tag), mock.patch.dict(migrations.MIGRATIONS, {}, clear=False):
                    migrations.MIGRATIONS.pop(("config", 2), None)
                    self.cfg_text("schema: %s\nframework_version: 0.0.0\nprofile: strict\n" % tag)
                    self.refused("FAIL upgrade.migrate..strict-delivery/config.yml: no registered migration from %s" % tag)

    def test_config_zero_texts_differ_by_design(self):  # F-20261215-nvdr: plan :2001 "as gate_schema does", D: CF12
        # rows N1, N2: config.load gives the upgrade hint for the tags gate_schema gives it for (schema._TAG: config/<n>, n from
        # 1); config/0 has no registered step, so upgrade calls it a gap, and a hint to run upgrade would send the owner to
        # that second refusal. Both refuse; each text is pinned, the load line without the hint.
        self.cfg_text("schema: config/0\nframework_version: 0.0.0\nprofile: strict\n")
        with self.assertRaises(GateError) as cm:
            config.load(self.r)
        self.assertEqual(str(cm.exception), ".strict-delivery/config.yml: schema: must be 'config/2'")
        self.refused("FAIL upgrade.migrate..strict-delivery/config.yml: no registered migration from config/0")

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
            writes=((".gitignore", "a\n", "b\n"), (CFG, "x: 1\n", "x: 2\n"), ("CLAUDE.md", None, "c\n")),  # None: absent at the plan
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
        with mock.patch.object(upgrade, "_plan_at", return_value=pl):  # main plans through _plan_at (qft5)
            self.assertEqual(self.plan(), (0, want, ""))
        idle = upgrade.UpgradePlan(notes=("only a note",))
        with mock.patch.object(upgrade, "_plan_at", return_value=idle):
            self.assertEqual(self.plan(), (0, "no changes\nnote: only a note\n", ""))

    def test_render_plan_old_text_none_or_empty(self):  # P1-P3 (F-20261215-pa5t): UpgradePlan docstring, `old` is None when the file was absent at the first read
        head = "--- a/.strict-delivery/config.yml\n+++ b/.strict-delivery/config.yml\n"
        git_head = "--- a/.gitignore\n+++ b/.gitignore\n"
        for name, row, want in (
                ("config row, None", (CFG, None, "x: 1\n"), head + "@@ -0,0 +1 @@\n+x: 1\n"),  # P1
                ("config row, empty file", (CFG, "", "x: 1\n"), head + "@@ -0,0 +1 @@\n+x: 1\n"),  # P3 (a present empty file is "")
                ("config row, text", (CFG, "a: 1\n", "a: 2\n"), head + "@@ -1 +1 @@\n-a: 1\n+a: 2\n"),  # P2
                ("other row, None", (".gitignore", None, "b\n"), git_head + "@@ -0,0 +1 @@\n+b\n"),  # P3
                ("other row, empty file", (".gitignore", "", "b\n"), git_head + "@@ -0,0 +1 @@\n+b\n")):  # P3
            pl = upgrade.UpgradePlan(writes=(row,))
            with self.subTest(row=name):
                self.assertEqual(upgrade.render_plan(pl), want)
                with mock.patch.object(upgrade, "_plan_at", return_value=pl):
                    self.assertEqual(self.plan(), (0, want, ""))

    def test_plan_conflicts_listed_whole(self):  # PO6
        pl = upgrade.UpgradePlan(writes=((CFG, "a\n", "b\n"),), conflicts=("one", "two\n"), notes=("n",))
        with mock.patch.object(upgrade, "_plan_at", return_value=pl):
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

    def test_render_plan_exact_type(self):  # T1-T3 (F-20261215-pa5t, owner Q-RS4-1 (A)): the form of plan_upgrade's `root` check
        class SubPlan(upgrade.UpgradePlan):
            pass
        self.assertEqual(upgrade.render_plan(upgrade.UpgradePlan()), "no changes\n")  # T1
        self.assertEqual(upgrade.render_plan(upgrade.UpgradePlan(notes=("n",))), "no changes\nnote: n\n")
        for plan in (SubPlan(), SubPlan(notes=("n",)), (), ((CFG, None, "x: 1\n"),), None, 0, "no changes"):  # T2, T3
            with self.subTest(plan=repr(plan)):
                with self.assertRaises(GateError) as cm:
                    upgrade.render_plan(plan)
                self.assertEqual(str(cm.exception), "plan: must be exactly UpgradePlan")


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


class FakeStep:
    """The kind's current version raised to ``frm + 1`` with a registered step ``frm`` -> ``frm + 1`` (a fake migration); the
    step changes the tag and, when given, sets ``extra`` keys. The kind's schema (``schema.schemas()``) gets the same
    version, so a migrated row is validated against the migrated (current) schema (D: MG14): the fields stay the on-disk
    ones and the expected tag is ``<kind>/<frm + 1>``."""

    def __init__(self, kind, frm, extra=None):
        self.kind, self.frm, self.extra = kind, frm, extra or {}

    def __enter__(self):
        real, kind, frm, extra = migrations.current_version, self.kind, self.frm, self.extra
        real_schemas = schema.schemas
        self.stack = contextlib.ExitStack()
        step = lambda row: dict(row, schema="%s/%d" % (kind, frm + 1), **extra)  # noqa: E731

        def schemas(*args, **kwargs):
            loaded = real_schemas(*args, **kwargs)
            loaded[kind].version = frm + 1
            return loaded

        self.stack.enter_context(mock.patch.dict(migrations.MIGRATIONS, {(kind, frm): step}))
        self.stack.enter_context(mock.patch.object(schema, "schemas", side_effect=schemas))
        self.stack.enter_context(mock.patch.object(migrations, "current_version",
                                                   side_effect=lambda k: frm + 1 if k == kind else real(k)))

    def __exit__(self, *exc):
        self.stack.close()


ID_D = "DEC-20261111-abcd"
ID_F = "F-20261111-abcd"
STATE = ".strict-delivery/state"
DEC_DIR = STATE + "/decisions"
FIND_DIR = STATE + "/findings"
HANDOFF = STATE + "/plans/p1/handoff.md"
LEDGER = STATE + "/plans/p1/ledger.md"
OVERVIEW = "docs/strict-delivery/INDEX.md"
SHA7 = "a1b2c3d"
# Rows written by hand that are valid at the version the migrated row is validated against (D: MG14): a decision (tag
# decision/1, carried to decision/2), a finding (finding/1) and a handoff (handoff/1).
DEC_ROW = {"schema": "decision/1", "id": ID_D, "status": "open", "class": "scope", "question": "Keep X?",
           "options": [{"label": "yes", "cost": "none"}, {"label": "no", "cost": "some"}], "asked_at": SHA7,
           "asked_by": "agent", "topics": ["ids"], "applies_to": ["src/*"], "checked_against": [], "effect": "lasting"}
FIND_ROW = {"schema": "finding/1", "id": ID_F, "status": "open", "source": "review", "severity": "HIGH", "class": "bug",
            "siblings": [], "cites": [{"file": "src/x.py", "lines": "1-2", "sha": SHA7}], "repro": None,
            "owner": {"kind": "plan", "plan": "p", "task": "1a.2"}, "pin": None, "ruling": None, "evidence": [],
            "history": [{"status": "open", "sha": SHA7, "by": "agent"}]}
HAND_ROW = {"schema": "handoff/1", "plan": "docs/strict-delivery/plans/x.md", "spec": ["docs/strict-delivery/specs/s.md"],
            "branch": "block/p1", "head": "abcdef1", "base": "0123456789abcdef0123456789abcdef01234567",
            "ledger": ".strict-delivery/state/plans/x/ledger.md",
            "resume": "Resume strict-delivery plan docs/strict-delivery/plans/x.md at P1.3; branch block/p1; head abcdef1; "
                      "open questions: none.",
            "block": "P1", "next_task": "P1.3", "findings_in_flight": [], "open_decisions": [], "rulings": 0, "grant": None,
            "live_subagents": [], "role": "controller", "budget": {"tokens": 300000, "minutes": 150},
            "worktrees": [{"path": ".", "branch": "block/p1", "head": "abcdef1", "porcelain": ""}],
            "skills": ["strict-delivery"], "ledger_from": 3, "batch_cut": None, "questions": []}
VALID_ROW = {"decision": DEC_ROW, "finding": FIND_ROW, "handoff": HAND_ROW}


def row_text(kind, **over):
    """The valid row of ``kind`` with ``over`` applied (a value ``...`` drops the key), as the file text."""
    row = {k: v for k, v in dict(VALID_ROW[kind], **over).items() if v is not ...}
    return "---\n" + emit(row) + "---\nbody\n" if kind == "handoff" else emit(row)


class Records(Base):
    def put_in(self, top, rel, text):
        put(os.path.join(top, rel), text)

    def fail_line(self, rel, reason):
        return "FAIL upgrade.migrate.%s: %s\n" % (rel, reason)

    def refuse_with(self, top, lines, *flags, code=1):
        """``plan`` prints exactly ``lines`` (FAIL lines), exit ``code``; the tree is unchanged."""
        before = snap(top)
        self.assertEqual(self.plan(*flags, root=top), (code, "".join(lines), ""))
        self.assertEqual(snap(top), before)

    def records_of(self, top, *flags):
        opts = {"profile": None, "hooks": None, "ci": None}
        for f, v in zip(flags[::2], flags[1::2]):
            opts[f[2:]] = v
        before = snap(top)
        pl = upgrade.plan_upgrade(top, opts)
        self.assertEqual(snap(top), before)
        return pl


class TestRecordTags(Records):
    """Rows MG2 (the generated product G1, Q-PROC-1 (a)), MG3 and MG1's registered step."""

    SEED = 20261216
    KINDS = ("breakdown", "claim", "config", "context", "decision", "decision-index", "finding", "finding-index",
             "handoff", "receipt", "request", "streams")  # D: E9, the 12 kinds with non-empty files, yaml or front-matter
    TAGS = ("current", "below_step", "below_gap", "newer", "malformed", "missing", "other_kind", "non_str", "digits4300",
            "digits4301")
    VERSION = {"decision": 2}  # the current versions (D: E8); every other kind is at 1
    PATHS = {
        "breakdown": STATE + "/plans/p1/breakdown.yml", "claim": STATE + "/claims/C-20261111-abcd.yml",
        "context": ".strict-delivery/context.yml", "decision": DEC_DIR + "/" + ID_D + ".yml",
        "decision-index": DEC_DIR + "/index.yml", "finding": FIND_DIR + "/" + ID_F + ".yml",
        "finding-index": FIND_DIR + "/index.yml", "handoff": HANDOFF, "receipt": ".strict-delivery/receipts/r1.yml",
        "request": STATE + "/programs/prog/requests/R-20261111-abcd.yml", "streams": STATE + "/programs/prog/streams.yml"}
    ROW_ID = {"decision": ID_D, "finding": ID_F}

    @staticmethod
    def buildable(kind, tag):
        """The explicit filter: the config kind is handled once, by step 1 (CD-4), and its file is the repository's own
        config, which cannot hold a bad tag without step 1 refusing first; every other member can be built."""
        return kind != "config"

    @classmethod
    def product(cls):
        full = list(itertools.product(cls.KINDS, cls.TAGS))
        keep = [c for c in full if cls.buildable(*c)]
        random.Random(cls.SEED).shuffle(keep)
        print("MG2 seed=%d dimensions=kind%d x tag%d product=%d buildable=%d"
              % (cls.SEED, len(cls.KINDS), len(cls.TAGS), len(full), len(keep)))
        return keep

    def tag_of(self, kind, cls):
        cur = self.VERSION.get(kind, 1)
        return {"current": "%s/%d" % (kind, cur), "below_step": "%s/%d" % (kind, cur), "below_gap": kind + "/0",
                "newer": "%s/%d" % (kind, cur + 1), "malformed": "%s/0%d" % (kind, cur), "missing": None,
                "other_kind": "zzz/1", "non_str": 1, "digits4300": kind + "/" + "9" * 4300,
                "digits4301": kind + "/" + "9" * 4301}[cls]

    def text_of(self, kind, tag, to=None):
        # the three kinds a plan can write (decision, finding, handoff) hold a row valid at the migrated version (D: MG14);
        # every other kind is refused before any validation, so its body stays the two-key row
        base = VALID_ROW.get(kind, {"id": self.ROW_ID.get(kind, "X1"), "x": 1})
        row = {k: v for k, v in base.items() if k != "schema"}
        if tag is not None:
            row = dict(schema=tag, **row)
        text = emit(row)
        return "---\n" + text + "---\nbody\n" if kind == "handoff" else text

    def verdict(self, kind, cls, tag):
        """The hand-written table: ("idle",), ("write", new text) or ("fail", reason)."""
        cur = self.VERSION.get(kind, 1)
        want = "%s/%d" % (kind, cur)
        if cls == "current":
            return ("idle",)
        if cls == "below_step":
            if kind in ("decision", "finding", "handoff"):
                return ("write", "schema: %s/%d\n" % (kind, cur + 1))  # only the tag line changes: the valid row's other lines stay
            return ("fail", "no writer for kind %s" % kind)
        if cls == "below_gap":
            return ("fail", "no registered migration from %s/0" % kind)
        if cls in ("newer", "digits4300", "digits4301"):
            return ("fail", "schema: tag %s is newer than this plugin's %s" % (tag, want))
        return ("fail", "schema: must be '%s'" % want)

    def test_tag_classes_generated(self):
        cells = self.product()
        self.assertEqual(len(cells), 110)
        self.assertEqual(len(self.KINDS) * len(self.TAGS), 120)
        for n, (kind, cls) in enumerate(cells):
            for limit in (INT_LIMITS if cls.startswith("digits") else (None,)):
                with self.subTest(kind=kind, tag=cls, limit=limit), int_limit(limit):
                    self.cell("g%d-%s" % (n, limit), kind, cls)

    def cell(self, name, kind, cls):
        top = self.fresh(name)
        rel = self.PATHS[kind]
        tag = self.tag_of(kind, cls)
        text = self.text_of(kind, tag)
        self.put_in(top, rel, text)
        before = snap(top)
        what = self.verdict(kind, cls, tag)
        step = FakeStep(kind, self.VERSION.get(kind, 1)) if cls == "below_step" else contextlib.nullcontext()
        with step:
            got = self.plan(root=top)
            if what[0] == "idle":
                self.assertEqual(got, (0, "no changes\n", ""))
            elif what[0] == "fail":
                self.assertEqual(got, (1, self.fail_line(rel, what[1]), ""))
            else:
                self.assertEqual(got[0], 0)
                self.assertEqual(got[2], "")
                pl = upgrade.plan_upgrade(top, {"profile": None, "hooks": None, "ci": None})
                new = text.replace("schema: %s/%d\n" % (kind, self.VERSION.get(kind, 1)), what[1], 1)
                self.assertEqual((pl.records, pl.writes, pl.conflicts), (((rel, text, new),), (), ()))
        self.assertEqual(snap(top), before)  # plan writes nothing, and nothing is planned on a FAIL

    def test_gap_refused_writes_nothing(self):  # the plan's name; D: MG5, MG6
        top = self.fresh("gap")
        self.cfg_text(OLD, root=top)  # an old config would be written if anything were
        gap = DEC_DIR + "/" + ID_D + ".yml"
        good = DEC_DIR + "/DEC-20261111-wxyz.yml"
        self.put_in(top, gap, "schema: decision/0\nid: %s\nx: 1\n" % ID_D)
        self.put_in(top, good, row_text("decision", id="DEC-20261111-wxyz"))  # valid after the step (D: MG14)
        before = snap(top)
        code, out, err = self.plan(root=top)
        self.assertEqual((code, out, err), (1, self.fail_line(gap, "no registered migration from decision/0"), ""))
        self.assertIn("FAIL upgrade.migrate.", out)
        self.assertEqual(snap(top), before)

    def test_gap_lists_every_refused_file(self):
        top = self.fresh("gaps")
        a, b = DEC_DIR + "/DEC-20261111-aaaa.yml", DEC_DIR + "/DEC-20261111-bbbb.yml"
        self.put_in(top, b, "schema: decision/0\nid: DEC-20261111-bbbb\n")
        self.put_in(top, a, "schema: decision/9\nid: DEC-20261111-aaaa\n")
        self.refuse_with(top, [self.fail_line(a, "schema: tag decision/9 is newer than this plugin's decision/2"),
                               self.fail_line(b, "no registered migration from decision/0")])

    def test_writer_registered_decision_step_all_statuses(self):  # D: MG1-MG4 with the registered decision/1 step
        top = self.fresh("dec")
        rows = {}
        for i, status in enumerate(("open", "answered", "withdrawn")):
            rid = "DEC-20261111-a%d%d%d" % ((i + 2,) * 3)
            more = {"open": {}, "answered": {"answer": "Yes", "answered_at": {"at": "b2c3d4e", "by": "agent"},
                                             "rule": "Keep X.", "landed_in": ["CLAUDE.md"]},
                    "withdrawn": {"withdrawn": {"at": "b2c3d4e", "by": "agent", "reason": "asked twice"}}}[status]
            rows[rid] = row_text("decision", id=rid, status=status, **more)  # valid after the step (D: MG14)
            self.put_in(top, "%s/%s.yml" % (DEC_DIR, rid), rows[rid])
        self.put_in(top, DEC_DIR + "/DEC-20261111-cur2.yml", row_text("decision", id="DEC-20261111-cur2", schema="decision/2"))
        pl = self.records_of(top)
        want = tuple(("%s/%s.yml" % (DEC_DIR, rid), old, old.replace("decision/1", "decision/2"))
                     for rid, old in sorted(rows.items()))
        self.assertEqual(pl.records, want)
        self.assertEqual(self.plan(root=top)[1].count("-schema: decision/1\n+schema: decision/2\n"), 3)

    def test_writer_finding_through_fake_step(self):
        top = self.fresh("find")
        rel = "%s/%s.yml" % (FIND_DIR, ID_F)
        old = row_text("finding")  # a valid finding row (D: MG14)
        self.put_in(top, rel, old)
        with FakeStep("finding", 1):
            self.assertEqual(self.records_of(top).records, ((rel, old, old.replace("finding/1", "finding/2")),))

    def test_writer_name_differs_from_id(self):  # Q2 (a): Store.replace writes <id>.yml only
        top = self.fresh("name")
        for name, row_id in (("DEC-20261111-wxyz", ID_D), ("DEC-20261111-wxyz", "nope"), ("DEC-20261111-wxyz", None)):
            with self.subTest(row_id=row_id):
                rel = "%s/%s.yml" % (DEC_DIR, name)
                self.put_in(top, rel, "schema: decision/1\n" + ("" if row_id is None else "id: %s\n" % row_id) + "x: 1\n")
                self.refuse_with(top, [self.fail_line(rel, "no writer for kind decision")])
                os.unlink(os.path.join(top, rel))

    def test_writer_no_writer_for_other_kinds(self):  # Q2 (a): reached through a fake migration
        top = self.fresh("nowriter")
        for kind, rel in (("claim", STATE + "/claims/C-20261111-abcd.yml"), ("receipt", ".strict-delivery/receipts/r1.yml"),
                          ("streams", STATE + "/programs/prog/streams.yml"), ("breakdown", STATE + "/plans/p1/breakdown.yml")):
            with self.subTest(kind=kind), FakeStep(kind, 1):
                self.put_in(top, rel, "schema: %s/1\nx: 1\n" % kind)
                self.refuse_with(top, [self.fail_line(rel, "no writer for kind " + kind)])
                os.unlink(os.path.join(top, rel))

    def test_pc1_record_name_code_point(self):
        # U+1FAE0 is assigned from Unicode 14 (3.13) and unassigned in 13 (3.9.6): one verdict and one text on both
        rel = DEC_DIR + "/DEC-20261111-\U0001FAE0.yml"
        shown = DEC_DIR + "/DEC-20261111-\\U0001fae0.yml"  # safe_text: the frozen table does not print it, on both
        top = self.fresh("cp")
        self.put_in(top, rel, "schema: decision/1\nid: DEC-20261111-abcd\n")
        self.refuse_with(top, [self.fail_line(shown, "no writer for kind decision")])
        self.put_in(top, rel, "schema: decision/0\nid: x\n")
        self.refuse_with(top, [self.fail_line(shown, "no registered migration from decision/0")])


class TestMigratedRows(Records):
    """Rows MG14-Y, MG14-F (D: MG14: a migrated row that does not validate is ``FAIL upgrade.migrate.<file>: <first
    reason>``, nothing written) and K0 (D: MG5, CF12: ``kind/0`` is a gap for every kind of file). The reasons are
    literals from the schema's own rules (``schema.validate``, ``schema.validate_front_matter``)."""

    def test_upgrade_migrated_row_invalid_refused(self):  # D: MG14, MG14-Y
        cases = (
            ("decision unknown key", "decision", {"bogus": 1}, "bogus: unknown key"),
            ("decision bad status", "decision", {"status": "bogus"}, "status: must be one of open, answered, withdrawn"),
            ("decision missing key", "decision", {"question": ...}, "question: required key is missing"),
            ("decision two reasons, the first", "decision", {"bogus": 1, "status": "bogus"},
             "status: must be one of open, answered, withdrawn"),
            ("finding unknown key", "finding", {"bogus": 1}, "bogus: unknown key"),
            ("finding bad severity", "finding", {"severity": "URGENT"},
             "severity: must be one of CRITICAL, HIGH, MEDIUM, LOW, INFO"),
            ("finding missing key", "finding", {"history": ...}, "history: required key is missing"))
        for n, (name, kind, over, reason) in enumerate(cases):
            rel = "%s/%s.yml" % (DEC_DIR if kind == "decision" else FIND_DIR, ID_D if kind == "decision" else ID_F)
            # decision: the registered step 1 -> 2; finding: a fake step 1 -> 2 (no finding step is registered)
            with self.subTest(case=name), (FakeStep("finding", 1) if kind == "finding" else contextlib.nullcontext()):
                top = self.fresh("mg14y%d" % n)
                self.cfg_text(OLD, root=top)  # an old config would be written if anything were
                self.put_in(top, rel, row_text(kind, **over))
                self.refuse_with(top, [self.fail_line(rel, reason)])

    def test_upgrade_migrated_front_matter_invalid_refused(self):  # D: MG14, MG14-F, through a fake handoff step 1 -> 2
        # (a step from 0 can never run: migrations.migrate reads a tag with schema._TAG, whose version is [1-9][0-9]*)
        cases = (("unknown key", {"bogus": 1}, "bogus: unknown key"),
                 ("missing key", {"block": ...}, "block: required key is missing"),
                 ("below the minimum", {"rulings": -1}, "rulings: must be at least 0"),
                 ("two reasons, the first", {"bogus": 1, "rulings": -1}, "rulings: must be at least 0"))
        for n, (name, over, reason) in enumerate(cases):
            with self.subTest(case=name), FakeStep("handoff", 1):
                top = self.fresh("mg14f%d" % n)
                self.put_in(top, HANDOFF, row_text("handoff", **over))
                self.refuse_with(top, [self.fail_line(HANDOFF, reason)])
        with self.subTest(case="valid control"), FakeStep("handoff", 1):
            top = self.fresh("mg14fv")
            old = row_text("handoff")
            self.put_in(top, HANDOFF, old)
            self.assertEqual(self.records_of(top).records, ((HANDOFF, old, old.replace("handoff/1", "handoff/2")),))

    def test_upgrade_kind_zero_is_a_gap(self):  # D: MG5, CF12: the class of kind/0 readers (the config's is in the gap test)
        gap = "no registered migration from %s/0"
        for name, rel, text, reason in (
                ("yaml record", "%s/%s.yml" % (DEC_DIR, ID_D), row_text("decision", schema="decision/0"), gap % "decision"),
                ("finding record", "%s/%s.yml" % (FIND_DIR, ID_F), row_text("finding", schema="finding/0"), gap % "finding"),
                ("front matter", HANDOFF, row_text("handoff", schema="handoff/0"), gap % "handoff"),
                ("markdown ledger", LEDGER, "<!-- schema: ledger/0 -->\n# ledger\n", gap % "ledger"),
                ("markdown overview", OVERVIEW, "<!-- schema: overview/0 -->\n# Index\n",
                 gap % "overview" + "; run python3 -m gates index regenerate")):
            with self.subTest(case=name):
                top = self.fresh("k0-" + name.replace(" ", "-"))
                self.put_in(top, rel, text)
                self.refuse_with(top, [self.fail_line(rel, reason)])


class TestFrontMatterAndMarkdown(Records):
    """Rows MG4 (front matter), MG5 (markdown kinds), MG6 (layout) and the record-file reads."""

    HEAD = "---\nschema: handoff/1\nx: 1\n---\n"
    VALID_HEAD = "---\n" + emit(HAND_ROW) + "---\n"  # a valid handoff front matter (D: MG14), tag handoff/1

    def test_front_matter_current_untouched(self):
        top = self.fresh("fmcur")
        self.put_in(top, HANDOFF, self.HEAD + "body \r\n---\n\xe9\n")
        before = snap(top)
        with mock.patch.object(managed, "_inspect", wraps=managed._inspect) as spy:
            self.assertEqual(self.plan(root=top), (0, "no changes\n", ""))
        self.assertIn(HANDOFF, [c.args[1] for c in spy.call_args_list])  # it was read and classified, then left alone
        self.assertEqual(snap(top), before)

    def test_front_matter_fake_step_body_identical(self):  # Q-CFG36-2 (a)
        bodies = ("", "text", "a\n---\nb\n", "crlf\r\nline\r\n", "﻿bom\n", "no final newline", "é\U0001F600\n",
                  "0123456789abcdef" * 65536, "---\n", "\n\n")
        for i, body in enumerate(bodies):
            with self.subTest(body=body[:12]), FakeStep("handoff", 1, {"program": "two"}):  # a valid optional key (D: MG14)
                top = self.fresh("fm%d" % i)
                self.put_in(top, HANDOFF, self.VALID_HEAD + body)
                pl = self.records_of(top)
                self.assertEqual(pl.records, ((HANDOFF, self.VALID_HEAD + body,
                                               self.VALID_HEAD.replace("handoff/1", "handoff/2")[:-4] + "program: two\n---\n" + body),))
                self.assertEqual((pl.writes, pl.conflicts, pl.removals, pl.hooks), ((), (), (), ()))

    def test_front_matter_without_body_and_without_final_newline(self):
        with FakeStep("handoff", 1):
            top = self.fresh("fmend")
            old = self.VALID_HEAD[:-1]  # the closing fence is the last line, no final newline
            self.put_in(top, HANDOFF, old)
            self.assertEqual(self.records_of(top).records, ((HANDOFF, old, old.replace("handoff/1", "handoff/2")),))

    def test_front_matter_path_outside_the_grammar_is_a_conflict(self):  # PO6, HR-RC6, D: :342 `<path>: <reason>` (F-20261215-bz5p)
        # A migrated front-matter file is replaced by managed.overwrite, whose check refuses a path outside managed's grammar
        # (a `:` below the root); the refusal is the library's text, gates/lib/managed.py:40 (_PATH_MSG), behind the path as
        # every conflict of a managed-planned path is, one FAIL upgrade.conflict line, nothing written.
        rel = STATE + "/plans/p:1/handoff.md"
        with FakeStep("handoff", 1):
            top = self.fresh("fmgr")
            self.put_in(top, rel, row_text("handoff"))
            before = snap(top)
            self.assertEqual(self.plan(root=top), (1, "FAIL upgrade.conflict: %s: path: must be a relative path inside the "
                                                      "root\n" % rel, ""))
            self.assertEqual(snap(top), before)

    def test_front_matter_refusals(self):
        non_utf8 = b"---\nschema: handoff/1\n---\n\xff\xfe\n"
        for name, data, reason in (
                ("no fence", "schema: handoff/1\n", "front matter: first line must be '---'"),
                ("bom first line", "﻿---\nschema: handoff/1\n---\n", "front matter: first line must be '---'"),
                ("crlf fence", "---\r\nschema: handoff/1\r\n---\r\n", "front matter: first line must be '---'"),
                ("not closed", "---\nschema: handoff/1\n", "front matter: no closing '---' line"),
                ("not a mapping", "---\n- a\n---\n", "front matter: must be a mapping"),
                ("yaml error", "---\nschema: handoff/1\nschema: handoff/1\n---\n", "%s: duplicate key 'schema' (line 3)" % HANDOFF),
                ("non-utf8", non_utf8, NOT_MANAGED)):
            with self.subTest(case=name):
                top = self.fresh("fmr-" + name.replace(" ", "-"))
                self.put_in(top, HANDOFF, data)
                self.refuse_with(top, [self.fail_line(HANDOFF, reason)])

    def test_markdown_kind_ledger_old_first_line(self):  # the plan's "a markdown kind (ledger) with an old first line"
        top = self.fresh("mdl")
        self.put_in(top, LEDGER, "<!-- schema: ledger/0 -->\n# ledger\n")
        self.refuse_with(top, [self.fail_line(LEDGER, "no registered migration from ledger/0")])

    def test_markdown_kind_overview_names_the_regeneration(self):  # OQ-R5 (a)
        top = self.fresh("mdo")
        self.put_in(top, OVERVIEW, "<!-- schema: overview/1 -->\n# Index\n")
        self.refuse_with(top, [self.fail_line(OVERVIEW, "no registered migration from overview/1; "
                                              "run python3 -m gates index regenerate")])

    def test_markdown_kind_tag_classes(self):  # D: MG11, MG12 (Q4 (a))
        want = "first line: expected '<!-- schema: ledger/1 -->'"
        cases = (("current", "<!-- schema: ledger/1 -->\nx\n", None),
                 ("newer", "<!-- schema: ledger/2 -->\n", "first line: tag ledger/2 is newer than this plugin's ledger/1"),
                 ("newer 4301 digits", "<!-- schema: ledger/%s -->\n" % ("9" * 4301),
                  "first line: tag ledger/%s is newer than this plugin's ledger/1" % ("9" * 4301)),
                 ("no spaces", "<!--schema: ledger/1-->\n", want), ("other kind", "<!-- schema: status/1 -->\n", want),
                 ("leading zero", "<!-- schema: ledger/01 -->\n", want), ("empty", "", want),
                 ("crlf", "<!-- schema: ledger/1 -->\r\nx\n", want), ("bom", "﻿<!-- schema: ledger/1 -->\n", want),
                 ("old with trailing text", "<!-- schema: ledger/0 --> x\n", want))
        for i, (name, text, reason) in enumerate(cases):
            with self.subTest(case=name):
                top = self.fresh("mdc%d" % i)
                self.put_in(top, LEDGER, text)
                if reason is None:
                    self.assertEqual(self.plan(root=top), (0, "no changes\n", ""))
                else:
                    self.refuse_with(top, [self.fail_line(LEDGER, reason)])

    def test_markdown_kind_not_a_regular_file(self):
        top = self.fresh("mdd")
        os.makedirs(os.path.join(top, STATE, "plans", "p1", "ledger.md"))
        self.refuse_with(top, [self.fail_line(LEDGER, NOT_MANAGED)])

    def test_layout_error_symlinked_register(self):  # MG6
        top = self.fresh("lay1")
        outside = os.path.join(self.tmp, "outside1")
        os.mkdir(outside)
        os.makedirs(os.path.join(top, STATE))
        os.symlink(outside, os.path.join(top, DEC_DIR))
        self.refuse_with(top, [self.fail_line(DEC_DIR, "is a symlink; directories must be real directories")])
        self.assertEqual(os.listdir(outside), [])

    def test_layout_error_register_is_a_file(self):
        top = self.fresh("lay2")
        put(os.path.join(top, STATE, "claims"), "x")
        self.refuse_with(top, [self.fail_line(STATE + "/claims", "is not a directory")])

    def test_layout_error_symlinked_glob_parent(self):
        top = self.fresh("lay3")
        outside = os.path.join(self.tmp, "outside3")
        os.mkdir(outside)
        put(os.path.join(outside, "streams.yml"), "schema: streams/0\n")
        os.makedirs(os.path.join(top, STATE, "programs"))
        os.symlink(outside, os.path.join(top, STATE, "programs", "prog"))
        self.refuse_with(top, [self.fail_line(STATE + "/programs/prog", "is a symlink; directories must be real directories")])

    def test_layout_error_state_is_a_symlink_lists_once(self):
        top = self.fresh("lay4")
        outside = os.path.join(self.tmp, "outside4")
        os.mkdir(outside)
        os.symlink(outside, os.path.join(top, STATE))
        self.refuse_with(top, [self.fail_line(STATE, "is a symlink; directories must be real directories")])

    def test_record_file_unreadable(self):  # a mode-000 record: managed's own text, never a traceback
        top = self.fresh("unr")
        rel = DEC_DIR + "/DEC-20261111-abcd.yml"
        self.put_in(top, rel, "schema: decision/1\nid: DEC-20261111-abcd\n")
        os.chmod(os.path.join(top, rel), 0)
        self.assertEqual(self.plan(root=top), (1, self.fail_line(rel, "cannot read (Permission denied)"), ""))

    def test_record_schema_and_emit_errors(self):  # a broken schema directory and an unwritable row are named refusals
        top = self.fresh("sch")
        with mock.patch.object(schema, "schemas", side_effect=schema.SchemaError("schemas: boom")):
            self.assertEqual(self.plan(root=top), (1, "FAIL upgrade.input: schemas: boom\n", ""))
        with mock.patch.object(schema, "files_of", side_effect=schema.SchemaError("files: boom")):
            self.assertEqual(self.plan(root=top), (1, "FAIL upgrade.input: files: boom\n", ""))
        rel = DEC_DIR + "/DEC-20261111-abcd.yml"
        self.put_in(top, rel, "schema: decision/1\nid: DEC-20261111-abcd\n")
        with mock.patch.object(yamlsub, "emit", side_effect=yamlsub.EmitError("boom")):
            self.assertEqual(self.plan(root=top), (1, self.fail_line(rel, "cannot emit the record (boom)"), ""))

    def test_record_file_unparsable(self):  # D: MG15
        top = self.fresh("unp")
        rel = DEC_DIR + "/DEC-20261111-abcd.yml"
        for name, text, reason in (("duplicate key", "schema: decision/1\nschema: decision/1\n",
                                    "%s: duplicate key 'schema' (line 2)" % rel),
                                   ("list", "- a\n", "top level: must be a mapping"),
                                   ("empty", "", "top level: must be a mapping")):
            with self.subTest(case=name):
                self.put_in(top, rel, text)
                self.refuse_with(top, [self.fail_line(rel, reason)])


class TestBlocks(Records):
    """Rows BK1 (the two managed blocks) and BK2 (plain duplicate lines)."""

    FILES = ((CLAUDE_MD, claude_block, CL_BODY, "<!-- strict-delivery:begin schema=claude-block/1 version=0.1.0 -->\n",
              "<!-- strict-delivery:end -->\n", "more than one begin marker"),
             (GITIGNORE, ignore_block, GI_BODY, "# strict-delivery:begin schema=gitignore-block/1 version=0.1.0\n",
              "# strict-delivery:end\n", "more than one begin marker"))

    def write_of(self, pl, path):
        found = [w for w in pl.writes if w[0] == path]
        self.assertEqual(len(found), 1, pl)
        return found[0]

    def test_blocks_matrix(self):  # BK1: absent (a new file, a file with other text), old version, other body, equal, malformed
        for path, block, body, begin, end, _ in self.FILES:
            edited = body.replace(body.split("\n")[0], "edited line", 1)
            cells = (("file absent", None, block()),
                     ("block absent", "mine\n", "mine\n" + block()),
                     ("block absent, no final newline", "mine", "mine\n" + block()),
                     ("old version", "head\n" + block("0.0.9") + "tail\n", "head\n" + block() + "tail\n"),
                     ("current, other body", block(body=edited), block()),
                     ("current and equal", block(), block()))
            for name, old, new in cells:
                with self.subTest(path=path, state=name):
                    top = self.fresh("b-%s-%s" % (path.strip("."), name.replace(" ", "-").replace(",", "")))
                    if old is None:
                        os.unlink(os.path.join(top, path))
                    else:
                        put(os.path.join(top, path), old)
                    git(top, "add", "-A")
                    pl = self.records_of(top)
                    if old == new:
                        self.assertEqual((pl.writes, pl.conflicts, pl.notes), ((), (), ()))
                        self.assertEqual(self.plan(root=top), (0, "no changes\n", ""))
                    else:
                        self.assertEqual(pl.writes, ((path, old, new),))  # old is None for the absent file
                        self.assertEqual((pl.conflicts, pl.removals), ((), ()))
                        self.assertTrue(self.plan(root=top)[1].startswith("--- a/%s\n+++ b/%s\n" % (path, path)))

    def test_blocks_malformed_is_a_conflict(self):
        for path, block, body, begin, end, why in self.FILES:
            for name, text, reason in (("two begins", block() + begin, "block: more than one begin marker"),
                                       ("no end", begin + body, "block: no end marker"),
                                       ("other kind", block().replace("-block/1", "-nope/1"), None)):
                with self.subTest(path=path, state=name):
                    top = self.fresh("m-%s-%s" % (path.strip("."), name.replace(" ", "-")))
                    put(os.path.join(top, path), text)
                    before = snap(top)
                    code, out, err = self.plan(root=top)
                    self.assertEqual((code, err), (1, ""))
                    self.assertEqual(out.count("\n"), 1)
                    self.assertTrue(out.startswith("FAIL upgrade.conflict: %s: managed block malformed: " % path), out)
                    if reason:
                        self.assertEqual(out, "FAIL upgrade.conflict: %s: managed block malformed: %s\n" % (path, reason))
                    self.assertEqual(snap(top), before)

    def test_blocks_conflict_writes_nothing(self):  # BK15: one conflict, no write for either block nor the config
        top = self.fresh("bc")
        self.cfg_text(OLD, root=top)
        put(os.path.join(top, CLAUDE_MD), claude_block() + "<!-- strict-delivery:end -->\n")
        os.unlink(os.path.join(top, GITIGNORE))
        pl = self.records_of(top)
        self.assertEqual((pl.writes, pl.records, pl.removals, pl.hooks, pl.notes), ((), (), (), (), ()))
        self.assertEqual(pl.conflicts, ("CLAUDE.md: managed block malformed: block: more than one end marker",))
        self.assertEqual(self.plan(root=top)[1], "FAIL upgrade.conflict: CLAUDE.md: managed block malformed: "
                                                 "block: more than one end marker\n")

    def test_blocks_unreadable_file(self):  # managed.plan raises its own text; it is a conflict, never a traceback
        top = self.fresh("bu")
        os.chmod(os.path.join(top, CLAUDE_MD), 0)
        self.assertEqual(self.plan(root=top), (1, "FAIL upgrade.conflict: CLAUDE.md: cannot read (Permission denied)\n", ""))

    def test_blocks_renderer_refusal(self):  # D: BK13
        top = self.fresh("bt")
        self.cfg_text("schema: config/2\nframework_version: 0.1.0\nprofile: strict\npaths:\n  receipts: \"#x\"\n", root=top)
        code, out, err = self.plan(root=top)
        self.assertEqual((code, err), (1, ""))
        self.assertTrue(out.startswith("FAIL upgrade.input: "), out)
        self.assertIn("paths.receipts", out)

    def test_plain_gitignore_lines_kept_and_noted(self):  # the plan's name; CD7
        top = self.fresh("pg")
        plain = ".strict-delivery/state/decisions/index.yml\n__pycache__/\n.strict-delivery/receipts/\n"
        put(os.path.join(top, GITIGNORE), plain)
        pl = self.records_of(top)
        path, old, new = self.write_of(pl, GITIGNORE)
        self.assertEqual((old, new), (plain, plain + ignore_block()))
        self.assertTrue(new.startswith(plain))
        self.assertEqual(pl.notes, (".gitignore:1: .strict-delivery/state/decisions/index.yml duplicates a block entry",
                                    ".gitignore:3: .strict-delivery/receipts/ duplicates a block entry"))
        out = self.plan(root=top)[1]
        self.assertTrue(out.endswith("note: .gitignore:1: .strict-delivery/state/decisions/index.yml duplicates a block "
                                     "entry\nnote: .gitignore:3: .strict-delivery/receipts/ duplicates a block entry\n"), out)
        self.assertIn("duplicates a block entry", out)

    def test_plain_gitignore_notes_every_run_and_near_forms(self):  # BK2, D: BK7, BK8, BK9
        top = self.fresh("pn")
        text = ("tmp/\n.strict-delivery/state/findings/index.yml\n" + ignore_block() +
                "docs/strict-delivery/INDEX.md\n.strict-delivery/receipts/ \n/.strict-delivery/receipts/\n"
                ".strict-delivery/receipts/\r\n# docs/strict-delivery/INDEX.md\n\ndocs/strict-delivery/INDEX.md\n")
        put(os.path.join(top, GITIGNORE), text)
        before = snap(top)
        self.assertEqual(self.plan(root=top), (0, "no changes\nnote: .gitignore:2: .strict-delivery/state/findings/index.yml "
                                                 "duplicates a block entry\nnote: .gitignore:10: docs/strict-delivery/INDEX.md "
                                                 "duplicates a block entry\nnote: .gitignore:16: docs/strict-delivery/INDEX.md "
                                                 "duplicates a block entry\n", ""))
        self.assertEqual(snap(top), before)

    def test_claude_md_plain_lines_are_no_notes(self):  # D: BK9
        top = self.fresh("pc")
        put(os.path.join(top, CLAUDE_MD), "- Specs: `docs/strict-delivery/specs`\n" + claude_block())
        put(os.path.join(top, GITIGNORE), "docs/strict-delivery/INDEX.md\n" + ignore_block())  # the same line IS a note here
        self.assertEqual(self.plan(root=top), (0, "no changes\nnote: .gitignore:1: docs/strict-delivery/INDEX.md "
                                                  "duplicates a block entry\n", ""))


SHA = "a" * 40
FOREIGN = "name: ci\non: push\n"
NOTE_FOREIGN = WF + ": a project workflow, not the framework template; left as is"


def workflow(pin):
    """The generated workflow at ``pin``: a fixture, and the oracle only of the "equal to the render" cells."""
    return templates.ci_workflow({"base_branch": "main"}, pin, "acme/framework")


class Extras(Records):
    def set_version(self, top, pv):
        put(os.path.join(self.fw, ".claude-plugin", "plugin.json"), json.dumps(dict(MANIFEST, version=pv)))
        self.cfg_text("schema: config/2\nframework_version: %s\nprofile: strict\n" % pv, root=top)

    def put_wf(self, top, text):
        put(os.path.join(top, WF), text)

    def pl(self, top, *flags):
        return self.records_of(top, *flags)

    NAMES = ("pre-commit", "pre-push")

    def hooks(self, top):
        return os.path.join(os.path.realpath(top), ".git", "hooks")

    def shim(self, name):
        return githooks.shim(name, githooks.framework_dir())

    def put_hook(self, top, name, state):
        path = os.path.join(self.hooks(top), name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        if state == "ok":
            put(path, self.shim(name))
        elif state == "stale":
            put(path, self.shim(name) + b"# older\n")
        elif state == "foreign":
            put(path, b"#!/bin/sh\necho mine\n")
        if state != "missing":
            os.chmod(path, 0o755)


class TestCi(Extras):
    """Rows CI1 (12 cells), CI2 (the pin moves to a tag), CI3 (no pin)."""

    def cell(self, state, flag):
        """The hand-written verdict of one (workflow state, --ci) cell: writes, removals, notes, conflicts."""
        other = workflow("v0.0.9")
        rerendered = other.replace("v0.0.9", "v0.1.0")
        table = {
            ("absent", None): ((), (), (), ()), ("absent", "no"): ((), (), (), ()),
            ("absent", "yes"): (((WF, None, workflow("v0.1.0")),), (), (), ()),  # None: absent at the plan
            ("managed equal", None): ((), (), (), ()), ("managed equal", "yes"): ((), (), (), ()),
            ("managed equal", "no"): ((), (WF,), (), ()),
            ("managed other pin", None): (((WF, other, rerendered),), (), (), ()),
            ("managed other pin", "yes"): (((WF, other, rerendered),), (), (), ()),
            ("managed other pin", "no"): ((), (WF,), (), ()),
            ("foreign", None): ((), (), (), ()), ("foreign", "no"): ((), (), (NOTE_FOREIGN,), ()),
            ("foreign", "yes"): ((), (), (), (WF + ": exists and is not framework-managed",))}
        return table[(state, flag)]

    def test_ci_matrix(self):  # 4 states x 3 flags = 12 cells
        self.assertEqual(workflow("v0.0.9").count("v0.0.9"), 1)
        for state in ("absent", "managed equal", "managed other pin", "foreign"):
            for flag in (None, "yes", "no"):
                with self.subTest(state=state, ci=flag):
                    top = self.fresh("ci-%s-%s" % (state.replace(" ", "-"), flag))
                    text = {"absent": None, "managed equal": workflow("v0.1.0"), "managed other pin": workflow("v0.0.9"),
                            "foreign": FOREIGN}[state]
                    if text is not None:
                        self.put_wf(top, text)
                    before = snap(top)
                    flags = () if flag is None else ("--ci", flag)
                    writes, removals, notes, conflicts = self.cell(state, flag)
                    pl = self.pl(top, *flags)
                    self.assertEqual((pl.writes, pl.removals, pl.notes, pl.conflicts, pl.records, pl.hooks),
                                     (writes, removals, notes, conflicts, (), ()))
                    code, out, err = self.plan(*flags, root=top)
                    self.assertEqual((code, err), (1 if conflicts else 0, ""))
                    if conflicts:
                        self.assertEqual(out, "FAIL upgrade.conflict: %s\n" % conflicts[0])
                    elif writes:
                        self.assertTrue(out.startswith("--- a/%s\n+++ b/%s\n" % (WF, WF)), out)
                    elif removals:
                        self.assertEqual(out, "remove %s\n" % WF)
                    else:
                        self.assertEqual(out, "no changes\n" + "".join("note: %s\n" % n for n in notes))
                    self.assertEqual(snap(top), before)

    def test_ci_no_removes_managed_only(self):  # the plan's name (plan side: the removal is planned)
        top = self.fresh("cirm")
        self.put_wf(top, workflow("v0.1.0"))
        self.assertEqual(self.plan("--ci", "no", root=top), (0, "remove %s\n" % WF, ""))
        self.assertEqual(read_text(os.path.join(top, WF)), workflow("v0.1.0"))  # plan removes nothing
        top = self.fresh("cirm2")
        self.put_wf(top, FOREIGN)
        self.assertNotIn("remove", self.plan("--ci", "no", root=top)[1])

    def test_ci_no_leaves_foreign_workflow(self):  # the plan's name
        top = self.fresh("cifo")
        self.put_wf(top, FOREIGN)
        code, out, _ = self.plan("--ci", "no", root=top)
        self.assertEqual(code, 0)
        self.assertEqual(read_text(os.path.join(top, WF)), FOREIGN)
        self.assertIn("a project workflow, not the framework template; left as is", out)

    def test_ci_yes_foreign_workflow_conflict(self):  # the plan's name
        top = self.fresh("ciyf")
        self.put_wf(top, FOREIGN)
        code, out, _ = self.plan("--ci", "yes", root=top)
        self.assertEqual(code, 1)
        self.assertEqual(out, "FAIL upgrade.conflict: %s: exists and is not framework-managed\n" % WF)
        self.assertEqual(read_text(os.path.join(top, WF)), FOREIGN)

    def test_ci_managed_header_decides(self):  # D: CI15, CI16
        for i, (name, text, managed_) in enumerate((("hand-edited body", workflow("v0.1.0") + "extra: 1\n", True),
                                                     ("shebang then header", "#!/bin/sh\n" + workflow("v0.1.0"), True),
                                                     ("header on line 3", "x\ny\n" + workflow("v0.1.0"), False),
                                                     ("header trailing space", workflow("v0.1.0").replace("edit\n", "edit \n", 1), False),
                                                     ("bom before header", "﻿" + workflow("v0.1.0"), False),
                                                     ("crlf header", workflow("v0.1.0").replace("edit\n", "edit\r\n", 1), False))):
            with self.subTest(case=name):
                top = self.fresh("cih%d" % i)
                self.put_wf(top, text)
                self.assertEqual(bool(self.pl(top, "--ci", "no").removals), managed_)
                self.assertEqual(bool(self.pl(top, "--ci", "yes").conflicts), not managed_)

    def test_ci_pin_release(self):  # CI2: the pin moves from a sha to v<x> once the plugin version is a release
        top = self.fresh("cipr")
        self.put_wf(top, workflow(SHA))
        pl = self.pl(top)
        self.assertEqual(pl.writes, ((WF, workflow(SHA), workflow(SHA).replace(SHA, "v0.1.0")),))
        self.set_version(top, "0.0.0")  # and back before a release: the sha of the framework checkout
        self.put_wf(top, workflow("v0.0.0"))
        with mock.patch.object(init, "_framework_sha", return_value=SHA):
            wf_writes = [w for w in self.pl(top).writes if w[0] == WF]
        self.assertEqual(wf_writes, [(WF, workflow("v0.0.0"), workflow("v0.0.0").replace("v0.0.0", SHA))])

    def test_ci_pin_error(self):  # CI3
        top = self.fresh("cipe")
        self.set_version(top, "0.0.0")
        text = "FAIL upgrade.input: ci: no release tag and no framework commit to pin\n"
        with mock.patch.object(init, "_framework_sha", return_value=None):
            self.assertEqual(self.plan("--ci", "yes", root=top), (1, text, ""))
            self.put_wf(top, workflow("v0.0.0"))
            self.assertEqual(self.plan(root=top), (1, text, ""))  # a managed workflow is re-rendered, so it needs the pin
            self.assertEqual(self.plan("--ci", "no", root=top)[0], 0)  # removal needs none
            self.put_wf(top, FOREIGN)
            self.assertEqual(self.plan(root=top)[0], 0)

    def test_ci_unreadable_file(self):  # mode 000: a conflict under yes and no, left alone when --ci is omitted
        top = self.fresh("ciu")
        self.put_wf(top, workflow("v0.1.0"))
        os.chmod(os.path.join(top, WF), 0)
        for flag in ("yes", "no"):
            self.assertEqual(self.plan("--ci", flag, root=top),
                             (1, "FAIL upgrade.conflict: %s: cannot read (Permission denied)\n" % WF, ""))
        self.assertEqual(self.plan(root=top), (0, "no changes\n", ""))

    def test_ci_manifest_without_repository(self):
        top = self.fresh("cimr")
        put(os.path.join(self.fw, ".claude-plugin", "plugin.json"), json.dumps({"name": "x", "version": PV}))
        code, out, _ = self.plan("--ci", "yes", root=top)
        self.assertEqual(code, 1)
        self.assertTrue(out.startswith("FAIL upgrade.input: .claude-plugin/plugin.json: "), out)
        before = snap(top)  # CI18-a: D: "the plugin.py message (E3), nothing written", the whole line
        self.refused("FAIL upgrade.input: .claude-plugin/plugin.json: repository is missing", "--ci", "yes", root=top)
        self.assertEqual(snap(top), before)

    def test_ci_pin_ref_digits(self):  # PC1: a 4301-digit pin ref in a managed workflow is replaced like any other
        digits = "9" * 4301
        for limit in INT_LIMITS:
            with self.subTest(limit=limit), int_limit(limit):
                top = self.fresh("cid%s" % limit)
                self.put_wf(top, workflow("v0.1.0").replace("v0.1.0", "v1.0." + digits))
                self.assertEqual(self.pl(top).writes, ((WF, workflow("v1.0." + digits), workflow("v0.1.0")),))


class TestHooks(Extras):
    """Row HK1: 5 hook states x 3 flags, and core.hooksPath."""

    def test_hooks_matrix(self):
        h = lambda top, *names: tuple(os.path.join(self.hooks(top), n) for n in names)  # noqa: E731
        fail = "githooks.pre-commit: foreign"
        states = {"both ok": ("ok", "ok"), "one ok one missing": ("ok", "missing"), "absent": ("missing", "missing"),
                  "foreign": ("foreign", "missing"), "stale": ("stale", "stale")}
        want = {  # (state, flag) -> (hooks, removals, conflicts), as names of the two hooks
            ("both ok", None): ((), (), ()), ("both ok", "yes"): ((), (), ()),
            ("both ok", "no"): ((), ("pre-commit", "pre-push"), ()),
            ("one ok one missing", None): (("pre-push",), (), ()), ("one ok one missing", "yes"): (("pre-push",), (), ()),
            ("one ok one missing", "no"): ((), ("pre-commit",), ()),
            ("absent", None): ((), (), ()), ("absent", "yes"): (("pre-commit", "pre-push"), (), ()),
            ("absent", "no"): ((), (), ()),
            ("foreign", None): ((), (), ()), ("foreign", "yes"): ((), (), (fail,)), ("foreign", "no"): ((), (), (fail,)),
            ("stale", None): (("pre-commit", "pre-push"), (), ()), ("stale", "yes"): (("pre-commit", "pre-push"), (), ()),
            ("stale", "no"): ((), ("pre-commit", "pre-push"), ())}
        for state, pair in states.items():
            for flag in (None, "yes", "no"):
                with self.subTest(state=state, hooks=flag):
                    top = self.fresh("hk-%s-%s" % (state.replace(" ", "-"), flag))
                    for name, st in zip(self.NAMES, pair):
                        self.put_hook(top, name, st)
                    before = snap(top)
                    flags = () if flag is None else ("--hooks", flag)
                    hooks, removals, conflicts = want[(state, flag)]
                    pl = self.pl(top, *flags)
                    self.assertEqual((pl.hooks, pl.removals, pl.conflicts, pl.writes, pl.records),
                                     (h(top, *hooks), h(top, *removals), conflicts, (), ()))
                    code, out, err = self.plan(*flags, root=top)
                    self.assertEqual((code, err), (1 if conflicts else 0, ""))
                    if conflicts:
                        self.assertEqual(out, "FAIL upgrade.conflict: %s\n" % fail)
                    elif hooks or removals:
                        self.assertEqual(out, "".join("remove %s\n" % p for p in h(top, *removals))
                                         + "".join("hook %s\n" % p for p in h(top, *hooks)))
                    else:
                        self.assertEqual(out, "no changes\n")
                    self.assertEqual(snap(top), before)

    def test_hooks_path_set(self):  # HK1 with core.hooksPath
        top = self.fresh("hkp")
        git(top, "config", "core.hooksPath", ".githooks")
        self.assertEqual(self.plan("--hooks", "yes", root=top),
                         (1, "FAIL upgrade.conflict: core.hooksPath is set (.githooks); unset it to install the hooks\n", ""))
        self.assertEqual(self.plan(root=top), (0, "no changes\n", ""))  # nothing installed: nothing to re-install
        self.put_hook(top, "pre-commit", "ok")  # in the default directory, with the path set elsewhere
        # re-installing is install's refusal as well (fail closed; reported as an unstated case)
        self.assertEqual(self.plan(root=top)[0:2], (1, "FAIL upgrade.conflict: core.hooksPath is set (.githooks); unset it "
                                                       "to install the hooks\n"))
        # removal is not blocked by the path, and reaches the default directory
        self.assertEqual(self.plan("--hooks", "no", root=top),
                         (0, "remove %s\n" % os.path.join(self.hooks(top), "pre-commit"), ""))

    def test_hooks_path_outside_the_repository_is_never_read(self):
        top = self.fresh("hko")
        outside = os.path.join(self.tmp, "elsewhere")
        os.makedirs(outside)
        put(os.path.join(outside, "pre-commit"), self.shim("pre-commit"))
        git(top, "config", "core.hooksPath", outside)
        self.assertEqual(self.plan("--hooks", "no", root=top), (0, "no changes\n", ""))
        self.assertEqual(self.plan(root=top), (0, "no changes\n", ""))
        self.assertEqual(self.plan("--hooks", "yes", root=top)[0], 1)

    def test_hooks_framework_path_refused(self):  # D: HK16
        top = self.fresh("hkf")
        with mock.patch.object(githooks, "framework_dir", return_value="relative/fw"):
            code, out, _ = self.plan("--hooks", "yes", root=top)
        self.assertEqual(code, 1)
        self.assertTrue(out.startswith("FAIL upgrade.input: "), out)


class TestHookRows(Extras):
    """Step 5, the rows of D: task-4e.1-domain.md :199-:212 that TestHooks does not pin (HK3, HK8, HK11, HK15, HK16), the
    hooks-directory product of Q7 (a) (HK13, HR-HK5, RN11) and the descriptor read of the shims (F-20261214-2z3k). Each
    expected text is a literal written from the row."""

    def outside_shims(self, name):
        """A directory outside the repository holding a valid, executable ``pre-commit`` shim (``pre-push`` is absent)."""
        outside = os.path.join(self.tmp, name)
        put(os.path.join(outside, "pre-commit"), self.shim("pre-commit"))
        os.chmod(os.path.join(outside, "pre-commit"), 0o755)
        return outside

    def test_upgrade_hooks_shim_read_by_descriptor(self):  # 2z3k: a swap after the check never reads the outside object
        real_lstat = os.lstat
        cells = [("equal", "primary", "file"), ("equal", "primary", "dir"), ("different", "primary", "file"),
                 ("different", "primary", "dir"), ("different", "common", "file"), ("different", "common", "dir")]
        for n, (layout, which, kind) in enumerate(cells):
            for flag in ("no", None, "yes"):
                if flag == "yes" and layout != "equal":
                    continue  # a set core.hooksPath is the HK8 conflict under yes (tested by the HK8 rows)
                with self.subTest(layout=layout, swapped=which, kind=kind, hooks=flag):
                    top = self.fresh("sw%d%s" % (n, flag))
                    common = os.path.join(os.path.realpath(top), ".git", "hooks")
                    primary = common
                    if layout == "different":
                        git(top, "config", "core.hooksPath", ".githooks")
                        primary = os.path.join(os.path.realpath(top), ".githooks")
                    target = primary if which == "primary" else common
                    outside = self.outside_shims("out%d%s" % (n, flag))
                    links = set()
                    if kind == "file":
                        os.makedirs(target, exist_ok=True)
                        os.symlink(os.path.join(outside, "pre-commit"), os.path.join(target, "pre-commit"))
                        links.add(os.path.join(target, "pre-commit"))
                    else:
                        if os.path.lexists(target):
                            os.rename(target, target + "-moved")
                        os.symlink(outside, target)
                    seen = []

                    def lstat(path, *a, **kw):  # the object was a regular file when it was checked: the swap follows
                        if path in links and not a and not kw:
                            seen.append(path)
                            return os.stat(path)
                        return real_lstat(path, *a, **kw)
                    flags = () if flag is None else ("--hooks", flag)
                    with mock.patch.object(os, "lstat", side_effect=lstat), \
                            mock.patch.object(upgrade.doctor, "_dir_safe", return_value=True):
                        pl = self.pl(top, *flags)
                    want = ("githooks.pre-commit: foreign",) if flag in ("no", "yes") else ()
                    self.assertEqual((pl.conflicts, pl.hooks, pl.removals, pl.writes), (want, (), (), ()))
                    if kind == "file":  # the check was swapped for the shim: the patch did take effect
                        self.assertTrue(seen, "the lstat patch was never used")


    HEAD = "# strict-delivery: generated by python3 -m gates githooks install; do not edit"
    NOTDIR = "%s: exists and is not a directory"

    def lit_shim(self, name, quoted):
        """The shim text of the plan (Q-B2plan-13 (a)) for a framework path already quoted by hand."""
        return ("#!/bin/sh\n%s\ncd %s && exec python3 -m gates githook %s --root \"$OLDPWD\" \"$@\"\n"
                % (self.HEAD, quoted, name)).encode("utf-8")

    def lay(self, directory, files):
        """``files``: name -> ok | stale | foreign, each written executable into ``directory``."""
        for name, state in files.items():
            path = os.path.join(directory, name)
            put(path, {"ok": lambda: self.shim(name), "stale": lambda: self.shim(name) + b"# older\n",
                       "foreign": lambda: b"#!/bin/sh\necho mine\n"}[state]())
            os.chmod(path, 0o755)

    def aside(self, path):
        if os.path.lexists(path):
            os.rename(path, path + "-aside")

    def test_upgrade_hooks_stale_reinstalled(self):  # HK3-a, HK3-b, HK3-c
        for variant in ("another body", "mode 0644", "another framework path"):
            with self.subTest(variant=variant):
                top = self.fresh("hk3-%s" % variant.split()[-1])
                self.lay(self.hooks(top), {"pre-push": "ok"})
                path = os.path.join(self.hooks(top), "pre-commit")
                if variant == "another body":
                    put(path, self.shim("pre-commit") + b"echo more\n")
                elif variant == "mode 0644":
                    put(path, self.shim("pre-commit"))
                else:
                    put(path, self.lit_shim("pre-commit", "'/elsewhere/framework'"))
                os.chmod(path, 0o644 if variant == "mode 0644" else 0o755)
                before = snap(top)
                self.assertEqual(self.plan(root=top), (0, "hook %s\n" % path, ""))
                self.assertEqual(self.plan("--hooks", "no", root=top),
                                 (0, "remove %s\nremove %s\n" % (path, os.path.join(self.hooks(top), "pre-push")), ""))
                self.assertEqual(snap(top), before)

    def test_upgrade_hooks_yes_hookspath_conflict(self):  # HK8-b to HK8-e (HK8-a: test_hooks_path_set)
        outside = os.path.join(self.tmp, "hp-outside")  # never read
        self.assertTrue(os.environ["GIT_CONFIG_GLOBAL"].startswith(self.tmp))
        line = "FAIL upgrade.conflict: core.hooksPath is set (%s); unset it to install the hooks\n"
        for source, value in (("local, empty", ""), ("global", outside), ("system", outside), ("-c", outside)):
            with self.subTest(source=source):
                top = self.fresh("hk8-%s" % source.split()[0].strip(","))
                env = {}
                if source == "local, empty":
                    git(top, "config", "core.hooksPath", "")
                elif source == "global":
                    env["GIT_CONFIG_GLOBAL"] = os.path.join(self.tmp, "hk8-global.cfg")
                    put(env["GIT_CONFIG_GLOBAL"], "[core]\n\thooksPath = %s\n" % outside)
                elif source == "system":
                    env["GIT_CONFIG_SYSTEM"] = os.path.join(self.tmp, "hk8-system.cfg")
                    put(env["GIT_CONFIG_SYSTEM"], "[core]\n\thooksPath = %s\n" % outside)
                else:
                    env.update({"GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": "core.hooksPath",
                                "GIT_CONFIG_VALUE_0": outside})
                before = snap(top)
                with mock.patch.dict(os.environ, env):
                    if source == "system":
                        os.environ.pop("GIT_CONFIG_NOSYSTEM")
                    self.assertEqual(self.plan("--hooks", "yes", root=top), (1, line % value, ""))
                    self.assertEqual(self.plan("--hooks", "no", root=top), (0, "no changes\n", ""))  # HK13: no block
                    self.assertEqual(self.plan(root=top), (0, "no changes\n", ""))
                self.assertEqual(snap(top), before)
        top = self.fresh("hk8-control")  # the control: the sandbox's own config holds no core.hooksPath
        self.assertEqual(self.plan("--hooks", "yes", root=top)[0], 0)

    def test_upgrade_hooks_no_mixed_all_or_nothing(self):  # HK11
        for managed_name, foreign_name in (("pre-commit", "pre-push"), ("pre-push", "pre-commit")):
            with self.subTest(foreign=foreign_name):
                top = self.fresh("hk11-%s" % foreign_name)
                self.lay(self.hooks(top), {managed_name: "ok", foreign_name: "foreign"})
                before = snap(top)
                self.assertEqual(self.plan("--hooks", "no", root=top),
                                 (1, "FAIL upgrade.conflict: githooks.%s: foreign\n" % foreign_name, ""))
                pl = self.pl(top, "--hooks", "no")
                self.assertEqual((pl.removals, pl.hooks, pl.conflicts),
                                 ((), (), ("githooks.%s: foreign" % foreign_name,)))
                self.assertEqual(snap(top), before)  # the managed shim is still there

    def test_upgrade_hooks_directory_states(self):  # HK15-a to HK15-d
        planned = lambda hooks: (0, "".join("hook %s\n" % os.path.join(hooks, n) for n in self.NAMES), "")  # noqa: E731
        nothing = (0, "no changes\n", "")
        for state in ("absent", "symlink", "file", "mode 0500"):
            for flag in ("yes", "no", None):
                with self.subTest(directory=state, hooks=flag):
                    top = self.fresh("hk15-%s-%s" % (state.replace(" ", ""), flag))
                    hooks = self.hooks(top)
                    self.aside(hooks)
                    if state == "symlink":  # the target holds stale shims: re-planned if the link were followed
                        target = os.path.join(self.tmp, "hk15-target-%s" % flag)
                        self.lay(target, {"pre-commit": "stale", "pre-push": "stale"})
                        os.symlink(target, hooks)
                    elif state == "file":
                        put(hooks, "not a directory\n")
                    elif state == "mode 0500":
                        os.makedirs(hooks)
                        os.chmod(hooks, 0o500)
                        self.addCleanup(os.chmod, hooks, 0o700)
                    before = snap(top)
                    flags = () if flag is None else ("--hooks", flag)
                    if state in ("symlink", "file"):
                        want = (1, "FAIL upgrade.conflict: " + self.NOTDIR % hooks + "\n", "") if flag else nothing
                    else:  # an absent directory is made, and a 0500 one refused, at apply (the apply half's FAIL upgrade.write)
                        want = planned(hooks) if flag == "yes" else nothing
                    self.assertEqual(self.plan(*flags, root=top), want)
                    self.assertEqual(snap(top), before)

    def test_upgrade_hooks_framework_path_classes(self):  # HK16-a to HK16-d (HK16-c for a relative path: test_hooks_framework_path_refused)
        classes = (("quote", "/tmp/it's here", "'/tmp/it'\"'\"'s here'"), ("space", "/tmp/a b", "'/tmp/a b'"),
                   ("non-ascii", "/tmp/café テ", "'/tmp/café テ'"))
        for label, fw, quoted in classes:
            with self.subTest(framework=label), mock.patch.object(githooks, "framework_dir", return_value=fw):
                top = self.fresh("hk16-%s" % label)
                self.assertEqual(self.plan("--hooks", "yes", root=top),
                                 (0, "".join("hook %s\n" % os.path.join(self.hooks(top), n) for n in self.NAMES), ""))
                for n in self.NAMES:
                    put(os.path.join(self.hooks(top), n), self.lit_shim(n, quoted))
                    os.chmod(os.path.join(self.hooks(top), n), 0o755)
                self.assertEqual(self.plan("--hooks", "yes", root=top), (0, "no changes\n", ""))
                self.assertEqual(self.plan(root=top), (0, "no changes\n", ""))
                put(os.path.join(self.hooks(top), "pre-commit"), self.lit_shim("pre-commit", "'" + fw + "'"))
                os.chmod(os.path.join(self.hooks(top), "pre-commit"), 0o755)
                if "'" in fw:  # the naive quoting is another text: stale, re-installed
                    self.assertEqual(self.plan(root=top), (0, "hook %s\n" % os.path.join(self.hooks(top), "pre-commit"), ""))
        with self.subTest(framework="newline"), mock.patch.object(githooks, "framework_dir", return_value="/tmp/a\nb"):
            top = self.fresh("hk16-newline")
            for flags in (("--hooks", "yes"), ("--hooks", "no"), ()):
                before = snap(top)
                self.assertEqual(self.plan(*flags, root=top),
                                 (1, "FAIL upgrade.input: the framework path must be absolute and hold no control "
                                     "character\n", ""))
                self.assertEqual(snap(top), before)

    SEED = 20261218
    KINDS = ("unset", "abs", "rel", "inside", "outside")  # how the hooks directory of git is spelled (RN11)
    CONTENTS = ("none", "shim", "foreign")

    def test_upgrade_hooks_dirs_product(self):  # F-20261214-x8gc: Q7 (a), HK13, HR-HK5, RN11 (D: test_upgrade_hooks_no_both_dirs, _dirs_equal)
        hp = "core.hooksPath is set (%s); unset it to install the hooks"
        outside = os.path.join(self.tmp, "hd-outside")  # a hooks directory below neither base: never read
        full = list(itertools.product(self.KINDS, self.CONTENTS, self.CONTENTS, (None, "yes", "no")))

        def buildable(kind, primary, common):
            """The explicit filter: git's hooks directory and the common one are the same directory for unset, abs and rel
            (one content); an outside one is never read, so it holds nothing."""
            if kind in ("unset", "abs", "rel"):
                return primary == common
            return primary == "none" if kind == "outside" else True
        cells = [c for c in full if buildable(*c[:3])]
        print("HKD seed=%d dimensions=kind%d x primary%d x common%d x hooks%d product=%d buildable=%d"
              % (self.SEED, len(self.KINDS), len(self.CONTENTS), len(self.CONTENTS), 3, len(full), len(cells)))
        self.assertEqual((len(full), len(cells)), (135, 63))
        rng = random.Random(self.SEED)

        def files(content):
            if content == "none":
                return {}
            names = rng.choice([("pre-commit",), ("pre-push",), self.NAMES])
            return {n: (rng.choice(("ok", "stale")) if content == "shim" else "foreign") for n in names}
        overlap = 0
        for n, (kind, primary_content, common_content) in enumerate(
                dict.fromkeys(c[:3] for c in cells)):
            top = self.fresh("hd%d" % n)
            common = os.path.join(os.path.realpath(top), ".git", "hooks")
            primary_files = files(primary_content)
            common_files = primary_files if kind in ("unset", "abs", "rel") else files(common_content)
            where = {"unset": common, "abs": common, "rel": common, "inside": os.path.join(os.path.realpath(top), ".githooks"),
                     "outside": outside}[kind]
            value = {"unset": None, "abs": common, "rel": ".git/hooks", "inside": ".githooks", "outside": outside}[kind]
            if value is not None:
                git(top, "config", "core.hooksPath", value)
            self.aside(common)
            self.lay(common, common_files)
            if kind == "inside":
                self.lay(where, primary_files)
                if primary_content == common_content == "foreign" and set(primary_files) & set(common_files):
                    overlap += 1
            for flag in (None, "yes", "no"):
                with self.subTest(kind=kind, primary=primary_content, common=common_content, hooks=flag, files=(
                        primary_files, common_files)):
                    examined = [(where, primary_files), (common, common_files)] if kind == "inside" else [
                        (common, common_files)]
                    installed = any(s in ("ok", "stale") for _, f in examined for s in f.values())
                    removals = hooks = ()
                    conflicts = []
                    if flag == "no":
                        for _, f in examined:
                            conflicts += ["githooks.%s: foreign" % m for m in self.NAMES
                                          if f.get(m) == "foreign" and "githooks.%s: foreign" % m not in conflicts]
                        if not conflicts:
                            removals = tuple(os.path.join(d, m) for d, f in examined for m in self.NAMES if m in f)
                    elif flag == "yes" or installed:
                        if value is not None:
                            conflicts.append(hp % value)
                        conflicts += ["githooks.%s: foreign" % m for m in self.NAMES if primary_files.get(m) == "foreign"]
                        if not conflicts:
                            hooks = tuple(os.path.join(where, m) for m in self.NAMES if primary_files.get(m) != "ok")
                    pl = self.pl(top, *(() if flag is None else ("--hooks", flag)))
                    self.assertEqual((sorted(pl.conflicts), pl.hooks, pl.writes, pl.records, pl.notes),
                                     (sorted(conflicts), hooks, (), (), ()))
                    self.assertEqual(sorted(pl.removals), sorted(removals))
                    self.assertEqual(len(set(pl.removals)), len(pl.removals))  # one row per file, never two
        self.assertEqual(overlap, 1)  # the cell that tells a deduplicated conflict from a repeated one exists


class TestExtrasHardening(Extras):
    """Row HD for the objects steps 2-5 read: each object x its states, refused with the owner's own text, never followed."""

    def states(self, top, path):
        """Make ``path`` (below ``top``) each of the hostile states; yields (name, reason of a regular-file reader)."""
        outside = os.path.join(self.tmp, "outside-" + os.path.basename(path).strip("."))
        put(outside, workflow("v0.1.0"))
        target = os.path.join(top, path)
        os.makedirs(os.path.dirname(target), exist_ok=True)
        return outside, target

    def test_extras_hardening_blocks(self):
        for path in (CLAUDE_MD, GITIGNORE):
            for name, reason in (("symlink", "is a symlink"), ("directory", NOT_MANAGED), ("fifo", NOT_MANAGED),
                                 ("non-utf8", NOT_MANAGED)):
                with self.subTest(path=path, state=name):
                    top = self.fresh("hb-%s-%s" % (path.strip("."), name))
                    outside, target = self.states(top, path)
                    os.unlink(target)
                    if name == "symlink":
                        os.symlink(outside, target)
                    elif name == "directory":
                        os.mkdir(target)
                    elif name == "fifo":
                        os.mkfifo(target)
                    else:
                        put(target, b"\xff\xfe not utf8\n")
                    before = snap(top)
                    got = within(lambda: self.plan(root=top))
                    self.assertEqual(got, (1, "FAIL upgrade.conflict: %s: %s\n" % (path, reason), ""))
                    self.assertEqual(snap(top), before)
                    self.assertEqual(read_text(outside), workflow("v0.1.0"))

    def test_extras_hardening_workflow(self):
        for flag in ("yes", "no"):
            for name, reason in (("symlink", "is a symlink"), ("directory", NOT_MANAGED), ("fifo", NOT_MANAGED),
                                 ("parent symlink", "parent .github is not a directory"), ("non-utf8", NOT_MANAGED)):
                with self.subTest(ci=flag, state=name):
                    top = self.fresh("hw-%s-%s" % (flag, name.replace(" ", "-")))
                    outside, target = self.states(top, WF)
                    if name == "symlink":
                        os.symlink(outside, target)
                    elif name == "directory":
                        os.mkdir(target)
                    elif name == "fifo":
                        os.mkfifo(target)
                    elif name == "parent symlink":
                        outdir = os.path.join(self.tmp, "outdir-%s" % flag)
                        os.makedirs(os.path.join(outdir, "workflows"))
                        put(os.path.join(outdir, "workflows", "strict-delivery.yml"), workflow("v0.1.0"))
                        os.rename(os.path.join(top, ".github"), os.path.join(top, ".github-moved"))
                        os.symlink(outdir, os.path.join(top, ".github"))
                    else:
                        put(target, b"\xff\xfe\n")
                    before = snap(top)
                    got = within(lambda: self.plan("--ci", flag, root=top))
                    self.assertEqual(got, (1, "FAIL upgrade.conflict: %s: %s\n" % (WF, reason), ""))
                    self.assertEqual(snap(top), before)
                    self.assertEqual(within(lambda: self.plan(root=top))[0:2], (0, "no changes\n"))  # omitted: left alone

    def test_extras_hardening_hooks(self):
        names = ("pre-commit", "pre-push")
        for flag in ("yes", "no"):
            for name in ("symlink", "directory", "fifo", "non-utf8"):
                with self.subTest(hooks=flag, state=name):
                    top = self.fresh("hh-%s-%s" % (flag, name))
                    hooks = os.path.join(os.path.realpath(top), ".git", "hooks")
                    os.makedirs(hooks, exist_ok=True)
                    target = os.path.join(hooks, names[0])
                    if name == "symlink":
                        put(os.path.join(self.tmp, "mine-" + flag), githooks.shim(names[0], githooks.framework_dir()))
                        os.symlink(os.path.join(self.tmp, "mine-" + flag), target)
                    elif name == "directory":
                        os.mkdir(target)
                    elif name == "fifo":
                        os.mkfifo(target)
                    else:
                        put(target, b"#!/bin/sh\n\xff\xfe\n")
                    before = snap(top)
                    got = within(lambda: self.plan("--hooks", flag, root=top))
                    self.assertEqual(got, (1, "FAIL upgrade.conflict: githooks.pre-commit: foreign\n", ""))
                    self.assertEqual(snap(top), before)
            with self.subTest(hooks=flag, state="parent symlink"):
                top = self.fresh("hh-%s-parent" % flag)
                hooks = os.path.join(os.path.realpath(top), ".git", "hooks")
                moved = os.path.join(self.tmp, "hooks-elsewhere-" + flag)
                os.makedirs(hooks, exist_ok=True)
                os.rename(hooks, moved)
                put(os.path.join(moved, names[0]), githooks.shim(names[0], githooks.framework_dir()))
                os.symlink(moved, hooks)
                got = within(lambda: self.plan("--hooks", flag, root=top))
                self.assertEqual(got, (1, "FAIL upgrade.conflict: %s: exists and is not a directory\n" % hooks, ""))
                self.assertEqual(within(lambda: self.plan(root=top)), (0, "no changes\n", ""))  # never read: not installed
                with open(os.path.join(moved, names[0]), "rb") as fh:  # never written through the link
                    self.assertEqual(fh.read(), githooks.shim(names[0], githooks.framework_dir()))
                self.assertNotIn(names[1], os.listdir(moved))

    def test_extras_hardening_records(self):
        rel = DEC_DIR + "/DEC-20261111-abcd.yml"
        for name, reason in (("symlink", "is a symlink"), ("directory", NOT_MANAGED), ("fifo", NOT_MANAGED),
                             ("non-utf8", NOT_MANAGED)):
            with self.subTest(state=name):
                top = self.fresh("hr-" + name)
                outside = os.path.join(self.tmp, "rec-" + name)
                put(outside, "schema: decision/1\nid: DEC-20261111-abcd\n")
                target = os.path.join(top, rel)
                os.makedirs(os.path.dirname(target))
                if name == "symlink":
                    os.symlink(outside, target)
                elif name == "directory":
                    os.mkdir(target)
                elif name == "fifo":
                    os.mkfifo(target)
                else:
                    put(target, b"schema: decision/1\n\xff\n")
                before = snap(top)
                got = within(lambda: self.plan(root=top))
                self.assertEqual(got, (1, "FAIL upgrade.migrate.%s: %s\n" % (rel, reason), ""))
                self.assertEqual(snap(top), before)
                self.assertEqual(read_text(outside), "schema: decision/1\nid: DEC-20261111-abcd\n")
        with self.subTest(state="parent symlink"):
            top = self.fresh("hr-parent")
            outdir = os.path.join(self.tmp, "recdir")
            os.makedirs(outdir)
            put(os.path.join(outdir, "DEC-20261111-abcd.yml"), "schema: decision/1\nid: DEC-20261111-abcd\n")
            os.makedirs(os.path.join(top, STATE))
            os.symlink(outdir, os.path.join(top, DEC_DIR))
            got = within(lambda: self.plan(root=top))
            self.assertEqual(got, (1, "FAIL upgrade.migrate.%s: is a symlink; directories must be real directories\n" % DEC_DIR, ""))


class TestSharedHooks(Extras):
    """Row HK14 (D: task-4e.1-domain.md :210): in a linked worktree the hooks directory is the main repository's, shared by
    every worktree; the plan writes or removes the shims there and says so, in the words of init.py:1137."""

    def note(self, directory):
        return "note: hooks go to %s, shared by every worktree of this repository\n" % directory

    def test_upgrade_hooks_shared_worktree_note(self):  # HK14, HK14-C
        common = os.path.join(os.path.realpath(self.r), ".git", "hooks")
        wt = os.path.join(self.tmp, "wt")
        git(self.r, "worktree", "add", "-q", wt, "-b", "other")
        hook_lines = "".join("hook %s\n" % os.path.join(common, n) for n in self.NAMES)
        remove_lines = "".join("remove %s\n" % os.path.join(common, n) for n in self.NAMES)
        with self.subTest(root="linked", hooks="yes"):
            before = snap(wt)
            self.assertEqual(self.plan("--hooks", "yes", root=wt), (0, hook_lines + self.note(common), ""))
            self.assertEqual(snap(wt), before)
        with self.subTest(root="main", hooks="yes"):  # the control: no note in the main worktree
            self.assertEqual(self.plan("--hooks", "yes", root=self.r), (0, hook_lines, ""))
        for name in self.NAMES:
            self.put_hook(self.r, name, "ok")
        with self.subTest(root="linked", hooks="no"):
            self.assertEqual(self.plan("--hooks", "no", root=wt), (0, remove_lines + self.note(common), ""))
        with self.subTest(root="main", hooks="no"):
            self.assertEqual(self.plan("--hooks", "no", root=self.r), (0, remove_lines, ""))
        with self.subTest(root="linked", hooks="yes", planned="nothing"):  # both shims already ok: nothing is written
            self.assertEqual(self.plan("--hooks", "yes", root=wt), (0, "no changes\n", ""))

    def test_upgrade_hooks_note_only_for_the_shared_directory(self):  # HK14 with core.hooksPath inside the worktree
        common = os.path.join(os.path.realpath(self.r), ".git", "hooks")
        wt = os.path.join(self.tmp, "wt2")
        git(self.r, "worktree", "add", "-q", wt, "-b", "other2")
        git(self.r, "config", "core.hooksPath", ".githooks")  # a relative path: each worktree's own directory, not shared
        put(os.path.join(wt, ".githooks", "pre-commit"), self.shim("pre-commit"))
        os.chmod(os.path.join(wt, ".githooks", "pre-commit"), 0o755)
        put(os.path.join(common, "pre-push"), self.shim("pre-push"))
        os.chmod(os.path.join(common, "pre-push"), 0o755)
        got = self.plan("--hooks", "no", root=wt)
        want = ("remove %s\nremove %s\n" % (os.path.join(os.path.realpath(wt), ".githooks", "pre-commit"),
                                           os.path.join(common, "pre-push")) + self.note(common))
        self.assertEqual(got, (0, want, ""))

    def test_upgrade_git_failure_after_the_hook_rows_is_an_input_refusal(self):  # RT5 (FAIL upgrade.input with the git reason), F-20261215-bz5p
        # The linked worktree's note asks git for the common directory after the rows are planned; a git failure there is the
        # one refusal line of main, with the reason shown whole, never a traceback.
        wt = os.path.join(self.tmp, "wtf")
        git(self.r, "worktree", "add", "-q", wt, "-b", "otherf")
        real = upgrade.doctor._common_dir

        def common_dir(root):
            if sys._getframe(1).f_code.co_name == "_hook_notes":
                raise GateError("git: rev-parse --git-common-dir failed (exit 128)")
            return real(root)

        before = snap(wt)
        with mock.patch.object(upgrade.doctor, "_common_dir", common_dir):  # a plain function: its caller is frame 1
            self.assertEqual(self.plan("--hooks", "yes", root=wt),
                             (1, "FAIL upgrade.input: git: rev-parse --git-common-dir failed (exit 128)\n", ""))
        self.assertEqual(snap(wt), before)

    def test_upgrade_hooks_note_no_main_worktree(self):  # HK14: a repository with no main worktree gets no note (F-20261215-e3s3)
        top = os.path.join(self.tmp, "sep")
        gitdir = os.path.join(self.tmp, "sep-gitdir.git")  # git init --separate-git-dir: the common directory is not named .git
        os.mkdir(top)
        git(self.tmp, "init", "-q", "-b", "main", "--separate-git-dir", gitdir, top)
        self.cfg_text(CURRENT, root=top)
        self.blocks(top)
        with self.assertRaises(GateError):  # the fixture reaches the branch: there is no main worktree to compare with
            gitinfo.main_worktree(top)
        hooks = os.path.join(gitdir, "hooks")
        before = snap(top)
        with self.subTest(hooks="yes"):  # e3s3-a: the two hook rows are planned, no note
            want = "".join("hook %s\n" % os.path.join(hooks, n) for n in self.NAMES)
            self.assertEqual(self.plan("--hooks", "yes", root=top), (0, want, ""))
        for name in self.NAMES:
            put(os.path.join(hooks, name), self.shim(name))
            os.chmod(os.path.join(hooks, name), 0o755)
        with self.subTest(hooks="no"):  # e3s3-b: the two removal rows, no note
            want = "".join("remove %s\n" % os.path.join(hooks, n) for n in self.NAMES)
            self.assertEqual(self.plan("--hooks", "no", root=top), (0, want, ""))
        self.assertEqual(snap(top), before)


class TestTwoRoles(Extras):
    """Rows R11, R11-R, MG23, CF5 and FOLD: a file that is two things at once (D: OQ-R11 (a) at :986, MG23 at :133,
    HR-CF5 at :350) is refused with a conflict line before anything is planned. Every expected line is a literal."""

    SEED = 20261217
    KEYS = ("context", "architecture", "index")
    FILES = (CLAUDE_MD, GITIGNORE, WF, CFG, ".git/hooks/pre-commit", ".git/hooks/pre-push")
    HOOKS = (None, "yes")
    SPELLINGS = ("exact", "folded")
    RECORD_DIRS = {"decisions": ".strict-delivery/state/decisions", "findings": ".strict-delivery/state/findings",
                   "claims": ".strict-delivery/state/claims", "plan_state": ".strict-delivery/state/plans",
                   "programs": ".strict-delivery/state/programs", "receipts": ".strict-delivery/receipts",
                   "reviews": "docs/strict-delivery/reviews"}

    def with_paths(self, **paths):
        return CURRENT + "paths:\n" + "".join("  %s: %s\n" % kv for kv in paths.items())

    def clean(self, top, *flags):
        """A control cell plans without a conflict (the rendered blocks may differ for a changed layout: the plan can write)."""
        before = snap(top)
        code, out, err = self.plan(*flags, root=top)
        self.assertEqual((code, err), (0, ""))
        self.assertNotIn("FAIL", out)
        self.assertEqual(snap(top), before)

    def named_line(self, value, key):
        return "FAIL upgrade.conflict: %s: named by paths.%s and managed" % (value, key)

    def buildable(self, top, key, value):
        """The explicit filter: a member whose config the loader itself refuses cannot be built (config.load_read)."""
        text = self.with_paths(**{key: value}).encode("utf-8")
        try:
            config.load_read(top, lambda: text)
        except GateError:
            return False
        return True

    def test_upgrade_named_and_managed_refused(self):  # R11, FOLD, PC1
        top = self.fresh("r11probe")
        full = list(itertools.product(self.KEYS, self.FILES, self.HOOKS, self.SPELLINGS))
        cells = [c for c in full if self.buildable(top, c[0], c[1] if c[3] == "exact" else c[1].upper())]
        random.Random(self.SEED).shuffle(cells)
        print("R11 seed=%d dimensions=key%d x file%d x hooks%d x spelling%d product=%d buildable=%d"
              % (self.SEED, len(self.KEYS), len(self.FILES), len(self.HOOKS), len(self.SPELLINGS), len(full), len(cells)))
        self.assertEqual(len(full), 72)
        conflicts = controls = 0
        for n, (key, rel, hooks, spelling) in enumerate(cells):
            with self.subTest(key=key, file=rel, hooks=hooks, spelling=spelling):
                value = rel if spelling == "exact" else rel.upper()
                shim = rel.startswith(".git/hooks/")
                flags = () if hooks is None else ("--hooks", hooks)
                top = self.fresh("r11-%d" % n)
                self.cfg_text(self.with_paths(**{key: value}), root=top)
                if shim and hooks is None:  # a shim nothing plans is not managed here: the control cell
                    controls += 1
                    self.clean(top, *flags)
                    continue
                conflicts += 1
                self.refused(self.named_line(value, key), *flags, root=top)
                pl = self.pl(top, *flags)
                self.assertEqual((pl.writes, pl.records, pl.removals, pl.hooks, pl.notes), ((), (), (), (), ()))
                self.assertEqual(pl.conflicts, (self.named_line(value, key)[len("FAIL upgrade.conflict: "):],))
        self.assertEqual((len(cells), conflicts, controls), (72, 60, 12))  # 3 keys x 2 shims x 2 spellings are the controls

    def test_upgrade_named_and_managed_removed_shim(self):  # R11 with a shim planned for removal, inside the repository
        top = self.fresh("r11rm")
        for name in self.NAMES:
            self.put_hook(top, name, "ok")
        self.cfg_text(self.with_paths(context=".git/hooks/pre-push"), root=top)
        self.refused(self.named_line(".git/hooks/pre-push", "context"), "--hooks", "no", root=top)
        git(top, "config", "core.hooksPath", ".githooks")  # the shim in a directory below the root, named by a key
        put(os.path.join(top, ".githooks", "pre-commit"), self.shim("pre-commit"))
        os.chmod(os.path.join(top, ".githooks", "pre-commit"), 0o755)
        self.cfg_text(self.with_paths(index=".githooks/pre-commit"), root=top)
        self.refused(self.named_line(".githooks/pre-commit", "index"), "--hooks", "no", root=top)

    def test_upgrade_hooks_no_conflict_keeps_no_removal(self):  # HK11 with R11 (F-20261215-iees)
        # --hooks no with a managed pre-commit and a foreign pre-push in a directory below the root: the conflict refuses
        # the whole run (HK11, plan :4859: pre-commit is not removed either), so the shim is neither removed nor written and
        # a key naming it is not a second role (D: OQ-R11 (a): "named by <key> and managed" needs a file that is managed)
        top = self.fresh("hk11-key")
        git(top, "config", "core.hooksPath", ".githooks")
        put(os.path.join(top, ".githooks", "pre-commit"), self.shim("pre-commit"))
        put(os.path.join(top, ".githooks", "pre-push"), b"#!/bin/sh\necho mine\n")
        for name in self.NAMES:
            os.chmod(os.path.join(top, ".githooks", name), 0o755)
        # architecture, not index: the index file is read as a record (an overview), and the shim is no overview
        self.cfg_text(self.with_paths(architecture=".githooks/pre-commit"), root=top)
        self.refused("FAIL upgrade.conflict: githooks.pre-push: foreign", "--hooks", "no", root=top)
        pl = self.pl(top, "--hooks", "no")
        self.assertEqual((pl.writes, pl.records, pl.removals, pl.hooks, pl.notes), ((), (), (), (), ()))
        self.assertEqual(pl.conflicts, ("githooks.pre-push: foreign",))

    def test_upgrade_named_and_managed_two_keys_listed(self):  # R11: every conflict is listed, none twice
        top = self.fresh("r11two")
        self.cfg_text(self.with_paths(context=CLAUDE_MD, architecture=GITIGNORE, index=CLAUDE_MD), root=top)
        self.refused(self.named_line(CLAUDE_MD, "context") + "\n" + self.named_line(GITIGNORE, "architecture") + "\n"
                     + self.named_line(CLAUDE_MD, "index"), root=top)

    def test_upgrade_named_and_managed_record_dir(self):  # R11-R, FOLD
        n = 0
        for key, directory in self.RECORD_DIRS.items():
            parent = directory.rsplit("/", 1)[0]
            cells = (("equal", directory, True), ("inside", directory + "/ctx.yml", True),
                     ("deeper", directory + "/a/b/ctx.yml", True), ("folded equal", directory.upper(), True),
                     ("folded inside", directory.upper() + "/ctx.yml", True),
                     ("shares the prefix only", directory + "x/ctx.yml", False), ("the parent", parent + "/ctx.yml", False))
            for name, value, refused in cells:
                with self.subTest(dir=key, cell=name):
                    n += 1
                    top = self.fresh("r11r-%d" % n)
                    self.cfg_text(self.with_paths(**{key: directory, "context": value}), root=top)
                    if refused:
                        self.refused(self.named_line(value, "context"), root=top)
                    else:
                        self.clean(top)

    def test_upgrade_named_and_managed_record_dir_other_keys(self):  # D: Q2: architecture is no record; MG23 finds index
        top = self.fresh("r11o")
        self.cfg_text(self.with_paths(architecture=DEC_DIR + "/arch.md"), root=top)
        self.put_in(top, DEC_DIR + "/arch.md", "x\n")
        self.clean(top)

    def test_upgrade_named_and_managed_path_characters(self):  # PC1: configured paths with non-ASCII characters
        directory = "déc-\U0001F600"
        for name, value, refused in (("inside", directory + "/ctx.yml", True),
                                     ("folded by ASCII only", "DéC-\U0001F600/ctx.yml", True),
                                     ("another accent is no fold", "dÉc-\U0001F600/ctx.yml", False)):
            with self.subTest(cell=name):
                top = self.fresh("pc1-" + str(len(name)))
                self.cfg_text(self.with_paths(decisions=directory, context=value), root=top)
                if refused:
                    self.refused(self.named_line(value, "context"), root=top)
                else:
                    self.clean(top)

    def overlap(self, top, **paths):
        self.cfg_text(self.with_paths(**paths), root=top)

    def inspected(self, top, *flags):
        """``(plan, rels)``: the plan and every path ``managed._inspect`` read while planning."""
        seen = []
        real = managed._inspect

        def spy(root, rel):
            seen.append(rel)
            return real(root, rel)
        with mock.patch.object(managed, "_inspect", side_effect=spy):
            pl = self.pl(top, *flags)
        return pl, seen

    def lines(self, *pairs):
        return "".join("FAIL upgrade.conflict: %s: listed by %s\n" % p for p in pairs)

    def test_upgrade_overlapping_record_dirs(self):  # MG23, I1
        dec = "%s/%s.yml" % (DEC_DIR, ID_D)
        fnd = "%s/%s.yml" % (FIND_DIR, ID_F)
        with self.subTest(cell="control: the default layout, paths.state holds both"):
            top = self.fresh("mg23c")
            self.put_in(top, dec, row_text("decision"))
            self.put_in(top, fnd, row_text("finding"))
            pl, seen = self.inspected(top)
            self.assertEqual(pl.records, ((dec, row_text("decision"), row_text("decision").replace("decision/1", "decision/2")),))
            self.assertEqual((pl.conflicts, seen.count(dec), seen.count(fnd)), ((), 1, 1))  # each file read once
        with self.subTest(cell="control: one directory inside the other, no file listed twice"):
            top = self.fresh("mg23n")
            inner = FIND_DIR + "/d"
            self.overlap(top, decisions=inner)
            self.put_in(top, inner + "/" + ID_D + ".yml", row_text("decision"))
            self.put_in(top, fnd, row_text("finding"))
            pl, seen = self.inspected(top)
            self.assertEqual((len(pl.records), pl.conflicts), (1, ()))
            self.assertEqual((seen.count(inner + "/" + ID_D + ".yml"), seen.count(fnd)), (1, 1))
        with self.subTest(cell="decisions equal to findings"):
            top = self.fresh("mg23e")
            self.overlap(top, findings=DEC_DIR)
            self.put_in(top, dec, row_text("decision"))
            self.put_in(top, DEC_DIR + "/index.yml", "x: 1\n")
            want = self.lines((dec, "decision and finding"), (DEC_DIR + "/index.yml", "decision-index and finding-index"))
            self.assertEqual(self.plan(root=top), (1, want, ""))
            pl, seen = self.inspected(top)
            self.assertEqual((pl.writes, pl.records, seen.count(dec), seen.count(DEC_DIR + "/index.yml")), ((), (), 0, 0))
            self.assertEqual(len(pl.conflicts), 2)
        with self.subTest(cell="one directory inside the other, a file listed twice (breakdown and decision)"):
            top = self.fresh("mg23i")
            plans = STATE + "/plans"
            self.overlap(top, decisions=plans + "/p1")
            self.put_in(top, plans + "/p1/breakdown.yml", "x: 1\n")
            self.refuse_with(top, [self.lines((plans + "/p1/breakdown.yml", "breakdown and decision"))])
        with self.subTest(cell="a file-valued key equal to a file another kind lists (index and in-force)"):
            top = self.fresh("mg23x")
            self.overlap(top, index=DEC_DIR + "/in-force.md")
            self.put_in(top, DEC_DIR + "/in-force.md", "x\n")
            self.refuse_with(top, [self.lines((DEC_DIR + "/in-force.md", "in-force and overview"))])
        with self.subTest(cell="HR-WF5: a record directory above the workflow"):
            top = self.fresh("mg23w")
            self.overlap(top, decisions=".github/workflows")
            self.put_in(top, WF, workflow("v0.1.0"))
            self.refuse_with(top, [self.lines((WF, "decision and workflow"))])

    def test_upgrade_overlapping_record_dirs_folded(self):  # MG23, FOLD (CD-5): the same lines, on either kind of volume
        top = self.fresh("mg23f")
        upper = ".STRICT-DELIVERY/STATE/DECISIONS"
        insensitive = os.path.exists(os.path.join(top, ".STRICT-DELIVERY"))  # the volume probe (RU8)
        self.overlap(top, findings=upper)
        dec = "%s/%s.yml" % (DEC_DIR, ID_D)
        self.put_in(top, dec, row_text("decision"))
        self.put_in(top, DEC_DIR + "/index.yml", "x: 1\n")
        if not insensitive:  # a case-sensitive volume: a second directory with the same names is the folded twin
            self.put_in(top, upper + "/" + ID_D + ".yml", row_text("finding"))
            self.put_in(top, upper + "/index.yml", "x: 1\n")
        want = self.lines((dec, "decision and finding"), (DEC_DIR + "/index.yml", "decision-index and finding-index"))
        self.assertEqual(self.plan(root=top), (1, want, ""))

    def test_upgrade_config_inside_record_dir(self):  # CF5, MG22, I4: the config is written once and never as a record
        old = "schema: config/1\nframework_version: 0.0.0\nprofile: strict\n"
        cfg_line = "%s: listed by config and %%s\n" % CFG
        for key, kind in (("decisions", "decision"), ("findings", "finding"), ("receipts", "receipt")):
            with self.subTest(key=key, context="moved away"):
                top = self.fresh("cf5-" + key)
                self.cfg_text(old + "paths:\n  %s: .strict-delivery\n  context: ctx/context.yml\n" % key, root=top)
                self.refuse_with(top, ["FAIL upgrade.conflict: " + cfg_line % kind])
                pl = self.pl(top)
                self.assertEqual((pl.writes, pl.records), ((), ()))
        with self.subTest(key="decisions", context="the default, inside the same directory"):
            top = self.fresh("cf5-ctx")
            self.cfg_text(old + "paths:\n  decisions: .strict-delivery\n", root=top)
            self.refuse_with(top, [self.named_line(".strict-delivery/context.yml", "context") + "\n",
                                   "FAIL upgrade.conflict: " + cfg_line % "decision"])


class TestExtrasTypes(Extras):
    """Row XR: no new public function; the plan rows are exact tuples."""

    def test_exact_types_plan_fields(self):
        top = self.fresh("xr")
        self.cfg_text(OLD, root=top)
        put(os.path.join(top, DEC_DIR, "DEC-20261111-abcd.yml"), row_text("decision"))
        os.unlink(os.path.join(top, GITIGNORE))
        put(os.path.join(top, WF), workflow("v0.1.0"))
        pl = upgrade.plan_upgrade(top, {"profile": None, "hooks": "yes", "ci": "no"})
        for field in ("writes", "records", "removals", "hooks", "conflicts", "notes"):
            self.assertIs(type(getattr(pl, field)), tuple, field)
        self.assertTrue(pl.writes and pl.records and pl.removals and pl.hooks)
        self.assertIs(type(pl.cfg), dict)
        for row in pl.writes + pl.records:
            self.assertIs(type(row), tuple)
            absent = row[0] == GITIGNORE  # the one file of this plan that is absent: its old text is None, not ""
            self.assertEqual([type(x) for x in row], [str, type(None) if absent else str, str])


# ---------------------------------------------------------------------------------------------------------------------
# Fix round 1 part PF2a (F-20261214-p6bb, part 1): the D: per-value rows that had no test. Every expected text below is a
# literal written from the row of task-4e.1-domain.md it names, never read back from upgrade.py.
# ---------------------------------------------------------------------------------------------------------------------
class TestRootRows(Base):
    """Rows RT3, RT5 and RT9."""

    def test_upgrade_framework_via_link_or_case(self):  # RT3-a, RT3-b
        git(self.fw, "init", "-q", "-b", "main")  # the real framework is a checkout: the case variant reaches git's verdict
        link = os.path.join(self.r, "fwlink")  # RT3-a: a symlink inside the root, to the framework and to a directory in it
        os.symlink(self.fw, link)
        sublink = os.path.join(self.r, "gateslink")
        os.symlink(os.path.join(self.fw, "gates"), sublink)
        before_fw, before_r = snap(self.fw), snap(self.r)
        for path in (link, link + "/", sublink):
            with self.subTest(link=path):
                self.assertEqual(self.run_main("plan", "--root", path), (1, TestRoot.FW_TEXT % path, ""))
        upper = os.path.join(self.tmp, "FW")  # RT3-b: a case variant of the framework path
        insensitive = os.path.exists(upper)  # the volume probe, as test_upgrade_overlapping_record_dirs_folded does
        for path in (upper, upper + "/", upper + "/gates"):
            with self.subTest(case_variant=path, insensitive=insensitive):
                code, out, err = self.run_main("plan", "--root", path)
                self.assertEqual((code, err, out.count("\n")), (1, "", 1))
                if insensitive:  # the realpath compare does not fold case; git gives the top level in the real case
                    self.assertEqual(out, "FAIL upgrade.input: %s: not the repository top level (%s)\n" % (path, self.fw))
                else:  # the variant is no directory on a case-sensitive volume: git refuses it
                    self.assertTrue(out.startswith("FAIL upgrade.input: %s: " % path), out)
        self.assertEqual((snap(self.fw), snap(self.r)), (before_fw, before_r))

    def test_upgrade_root_text_classes(self):  # RT5-a to RT5-f (RT5-g is test_root_nul_and_empty)
        nowhere = self.tmp + "/nowhere/"  # no such directory: git has no top level there
        git_text = "git rev-parse --show-toplevel failed (exit 128)"
        # (name, argv value of --root, the text shown in the FAIL line); one text on both interpreters (U+1FAE0 is assigned
        # from Unicode 14 and unassigned in 13: the frozen table of safe_text prints neither)
        cases = (("5000 characters", "x" * 5000, "x" * 5000),
                 ("non-ASCII", nowhere + "d\u00e9\U0001FAE0", nowhere + "d\u00e9\\U0001fae0"),
                 ("leading dash", "-x", "-x"),
                 ("newline", nowhere + "a\nb", nowhere + "a\\nb"),
                 ("escape character", nowhere + "a\x1bb", nowhere + "a\\x1bb"),
                 ("lone surrogate", nowhere + os.fsdecode(b"\xff"), nowhere + "\\udcff"))
        for name, root, shown in cases:
            with self.subTest(root=name):
                argv = ["plan", "--root=" + root] if root.startswith("-") else ["plan", "--root", root]
                self.assertEqual(self.run_main(*argv), (1, "FAIL upgrade.input: %s: %s\n" % (shown, git_text), ""))

    def test_upgrade_cwd_ignored(self):  # RT9-a, RT9-b, RT9-c
        self.cfg_text(OLD)
        sub = os.path.join(self.r, "sub")
        os.mkdir(sub)
        other = self.bare_repo("other")  # another repository with its own refusing config
        put(os.path.join(other, CFG), "- a\n")
        bare = self.bare_repo("noconfig")

        def at(cwd, root):
            here = os.getcwd()
            os.chdir(cwd)
            try:
                return self.run_main("plan", "--root", root)
            finally:
                os.chdir(here)
        want = (0, OLD_DIFF, "")
        refusal = (1, "FAIL upgrade.config: .strict-delivery/config.yml: missing; run /strict-delivery:init\n", "")
        self.assertEqual(at(self.tmp, self.r), want)  # the neutral directory
        self.assertEqual(at(self.tmp, bare), refusal)
        for name, cwd in (("framework directory", self.fw), ("R/sub", sub), ("another repository", other)):
            with self.subTest(cwd=name):
                self.assertEqual(at(cwd, self.r), want)
                self.assertEqual(at(cwd, bare), refusal)


class TestConfigRows(Base):
    """Rows CF6, CF8 and CF11 (the rows the older CF tests do not pin: CF6 `0.0.0 # pin` is test_edited_key_with_trailing_comment_refused,
    `1` is test_config_refused_invalid, the empty value is test_config_framework_version_empty, the 4300 and 4301 digit
    components are test_pc1_numeric_text_4300_4301)."""

    HEAD = "schema: config/2\nframework_version: %s\nprofile: strict\n"
    REASON = "FAIL upgrade.config: .strict-delivery/config.yml: framework_version: must be a non-empty string"

    def test_upgrade_framework_version_shapes(self):  # CF6-a, CF6-d, CF6-e, CF6-g
        for shape in ("0.0.0", "latest", "v1"):  # any non-empty str is replaced (config.load accepts it)
            with self.subTest(replaced=shape):
                self.cfg_text(self.HEAD % shape)
                self.assertEqual(self.new_text(), (self.HEAD % shape, CURRENT))
        # D: CF6 names `1.0` "a float"; the yaml subset has no float type (yamlsub: plain scalars are int, bool, null or str),
        # so `1.0` is the str "1.0": replaced like any str (config.load accepts it too). Decided point, reported.
        self.cfg_text(self.HEAD % "1.0")
        self.assertEqual(self.new_text(), (self.HEAD % "1.0", CURRENT))
        for shape in ("~", "[0.0.0]", "true"):  # a null, a list and a bool are not a str
            with self.subTest(refused=shape):
                self.cfg_text(self.HEAD % shape)
                self.refused(self.REASON)

    def test_upgrade_config_lookalike_lines(self):  # CF8-a to CF8-e
        base = "schema: config/1\nframework_version: 0.0.0\nprofile: strict\n"
        done = "schema: config/2\nframework_version: 0.1.0\nprofile: strict\n"
        pfx = "FAIL upgrade.config: .strict-delivery/config.yml: "
        tiers = "models:\n  tiers:\n    schema: config/1\n"  # a valid member of an open map, indented
        block = "commands:\n  test: |\n    schema: config/1\n"  # a block scalar line that starts `schema:`
        for name, text, new in (("CF8-b comment line", "# schema: config/1\n" + base, "# schema: config/1\n" + done),
                                ("CF8-c indented under a map", base + tiers, done + tiers),
                                ("CF8-e block scalar line", base + block, done + block)):
            with self.subTest(edited=name):
                self.cfg_text(text)
                self.assertEqual(self.new_text(), (text, new))
        for name, text, line in (("CF8-a schema_x", base + "schema_x: config/1\n", pfx + "unknown key 'schema_x'"),
                                 ("CF8-c indented, invalid", base + "budgets:\n  schema: config/1\n",
                                  pfx + "budgets.schema: must be a mapping"),
                                 # CF8-d: the parser reads `schema : config/1` as the key schema, but the line is no `schema:`
                                 # key line at column 0, so a tag that needs an edit is refused, never guessed (CF4's rule)
                                 ("CF8-d space before the colon", "schema : config/1\nframework_version: 0.0.0\nprofile: strict\n",
                                  "FAIL upgrade.config: schema: expected exactly one line at column 0, found 0")):
            with self.subTest(refused=name):
                self.cfg_text(text)
                self.refused(line)
        self.cfg_text("schema : config/2\nframework_version: 0.1.0\nprofile: strict\n")  # CF8-d with nothing to edit
        self.assertEqual(self.plan(), (0, "no changes\n", ""))

    def test_upgrade_config_comment_definition(self):  # CF11-a to CF11-e
        head = "schema: config/2\nframework_version: 0.0.0\nprofile: strict\n"
        comment = ("FAIL upgrade.config: migration changes more than the tag and the file has comments; migrate by hand")
        # a migration that changes a key re-emits the file, so any `#` anywhere refuses it (Q3 (a): no quote scanner)
        for name, text in (("CF11-a full-line comment", "# c\n" + head),
                           ("CF11-a indented comment, no space", head + "commands:\n  #c\n  test: make\n"),
                           ("CF11-b # in a quoted value", head + 'commands:\n  test: "make # x"\n'),
                           ("CF11-c inline comment", head + "commands:\n  test: make # c\n"),
                           ("CF11-d # in a key", head + "commands:\n  te#st: x\n")):
            with self.subTest(comment=name), FakeConfig3():
                self.cfg_text(text)
                self.refused(comment)
        with self.subTest(comment="CF11-e blank lines only"), FakeConfig3():  # not a comment: re-emitted
            self.cfg_text("\n" + head + "\n\n")
            self.assertEqual(self.new_text(), ("\n" + head + "\n\n",
                                               "schema: config/3\nframework_version: 0.1.0\nprofile: strict\nbase_branch: trunk\n"))


class TestMigratedConfigUse(Extras):
    """Rows CF14, CI6 and CI7: the merged config of the migrated text is what steps 2 to 5 use."""

    def test_upgrade_uses_migrated_config(self):  # CF14-a, CF14-b
        top = self.fresh("cf14")
        text = ("schema: config/1\nframework_version: 0.0.0\nprofile: strict\nbase_branch: develop\n"
                "paths:\n  decisions: rec/d\n")
        self.cfg_text(text, root=top)
        rel = "rec/d/%s.yml" % ID_D
        self.put_in(top, rel, row_text("decision"))
        self.put_wf(top, workflow("v0.1.0"))  # rendered for `main`
        pl = self.pl(top)
        self.assertEqual(pl.conflicts, ())
        self.assertEqual(pl.records, ((rel, row_text("decision"), row_text("decision").replace("decision/1", "decision/2")),))
        wf_new = workflow("v0.1.0").replace("branches: [main]", "branches: [develop]")
        self.assertIn("branches: [develop]", wf_new)
        ignored = ignore_block(body=GI_BODY.replace(".strict-delivery/state/decisions/", "rec/d/"))
        self.assertEqual(pl.writes, ((CFG, text, text.replace("config/1", "config/2").replace("0.0.0", "0.1.0")),
                                     (GITIGNORE, ignore_block(), ignored), (WF, workflow("v0.1.0"), wf_new)))
        self.assertEqual(pl.cfg["paths"]["decisions"], "rec/d")
        self.assertEqual(pl.cfg["base_branch"], "develop")

    def test_upgrade_ci_framework_moved(self):  # CI6
        top = self.fresh("ci6")
        self.set_version(top, "0.0.0")  # a pre-release plugin: the workflow pins the framework commit
        moved = "b" * 40
        self.put_wf(top, workflow(SHA))
        for sha, want in ((moved, [(WF, workflow(SHA), workflow(moved))]), (SHA, [])):  # the second is the control
            with self.subTest(framework_head=sha[:4]), mock.patch.object(init, "_framework_sha", return_value=sha):
                self.assertEqual([w for w in self.pl(top).writes if w[0] == WF], want)
        self.assertEqual(workflow(moved).count(moved), 1)  # the new sha is the one pin of the rendered text

    def test_upgrade_ci_base_branch_rerendered(self):  # CI7
        top = self.fresh("ci7")
        base = "schema: config/2\nframework_version: 0.1.0\nprofile: strict\nbase_branch: %s\n"
        old = workflow("v0.1.0")  # rendered for `main`
        self.assertIn("branches: [main]", old)
        self.put_wf(top, old)
        self.cfg_text(base % "main", root=top)
        self.assertEqual([w for w in self.pl(top).writes if w[0] == WF], [])  # the control: equal to the render
        self.cfg_text(base % "develop", root=top)
        for flags in ((), ("--ci", "yes")):
            with self.subTest(flags=flags):
                self.assertEqual([w for w in self.pl(top, *flags).writes if w[0] == WF],
                                 [(WF, old, old.replace("branches: [main]", "branches: [develop]"))])


class TestProfileRows(Base):
    """Rows PF5, PF6 and PF9 (PF11 is the apply half's row: see the report)."""

    PFX = "FAIL upgrade.config: .strict-delivery/config.yml: "
    HEAD = "schema: config/2\nframework_version: 0.1.0\nprofile: strict\n"

    def entry(self, key="block.max_tasks", body="    value: 4\n    decision: %s\n" % DEC):
        return "overrides:\n  %s:\n%s" % (key, body)

    def test_upgrade_profile_override_unknown_key(self):  # PF5
        # D: PF5 says "conflict"; the file is already invalid under config.load, so the refusal is upgrade.config (as the
        # PF6 rows say: "the file is already invalid under config.load; upgrade refuses with the config.load reason")
        for key in ("nonsense.key", "limits.nonsense", "block", "1"):
            for flags in ((), ("--profile", "light")):
                with self.subTest(key=key, flags=flags):
                    self.cfg_text(self.HEAD + self.entry(key))
                    self.refused(self.PFX + "overrides.%s: not a policy key of profile strict and not a limits key" % key, *flags)

    def test_upgrade_profile_override_shapes(self):  # PF6-a to PF6-f
        entry = "    value: 4\n    decision: %s\n" % DEC
        cases = (("PF6-a a list", "overrides: [a]\n", "overrides: must be a mapping"),
                 ("PF6-a a str", "overrides: x\n", "overrides: must be a mapping"),
                 ("PF6-a empty", "overrides:\n", "overrides: must be a mapping"),
                 ("PF6-b entry is an int", "overrides:\n  block.max_tasks: 4\n", "overrides.block.max_tasks: must be a mapping"),
                 ("PF6-b entry is a list", "overrides:\n  block.max_tasks: [4]\n", "overrides.block.max_tasks: must be a mapping"),
                 ("PF6-c no value", self.entry(body="    decision: %s\n" % DEC), "overrides.block.max_tasks.value: required key is missing"),
                 ("PF6-d no decision", self.entry(body="    value: 4\n"), "overrides.block.max_tasks.decision: required key is missing"),
                 ("PF6-e unknown member", self.entry(body=entry + "    x: 1\n"), "overrides.block.max_tasks.x: unknown key"),
                 # PF6-f: a yaml key is always a str (an int-looking key is the str "1"), so a key that is no str cannot be
                 # written in the file: the str "1" is refused as no policy key
                 ("PF6-f int-looking key", self.entry("1"), "overrides.1: not a policy key of profile strict and not a limits key"))
        for name, text, reason in cases:
            for flags in ((), ("--profile", "light")):
                with self.subTest(case=name, flags=flags):
                    self.cfg_text(self.HEAD + text)
                    self.refused(self.PFX + reason, *flags)

    def test_upgrade_profile_defaults_via_load(self):  # PF9
        put(os.path.join(self.fw, "profiles", "standard.yml"),
            "schema: profile/1\nprofile: standard\ndefaults:\n  top_tier_roles: [final_verifier]\npolicy:\n  block:\n    max_tasks: 5\n")
        by_hand = "schema: config/2\nframework_version: 0.1.0\nprofile: standard\n"
        self.assertEqual(config.load_read(self.r, lambda: by_hand.encode())["top_tier_roles"], ["final_verifier"])
        for name, tail, roles in (("omitted", "", ["final_verifier"]),
                                  ("set by the file", "top_tier_roles: [exception_reviewer]\n", ["exception_reviewer"])):
            with self.subTest(top_tier_roles=name):
                self.cfg_text(CURRENT + tail)
                pl = upgrade.plan_upgrade(self.r, {"profile": "standard"})
                self.assertEqual(pl.writes, ((CFG, CURRENT + tail, by_hand + tail),))  # only the profile line changes
                self.assertEqual(pl.cfg, config.load_read(self.r, lambda: (by_hand + tail).encode()))
                self.assertEqual(pl.cfg["top_tier_roles"], roles)
        self.cfg_text(CURRENT)  # the control: the profile left as it is keeps strict's own defaults
        self.assertEqual(upgrade.plan_upgrade(self.r, {}).cfg["top_tier_roles"], ["final_verifier", "exception_reviewer"])


class TestOutputRows(Extras):
    """Rows PO7, PO8, PO9 and PO10."""

    def test_upgrade_output_escaped(self):  # PO7-a to PO7-e
        # one repository whose directory name holds the three characters a name can hold (no NUL, no lone surrogate), so the
        # hook lines show the path and the shared-directory note of a linked worktree shows the main repository's; the same
        # four characters (NUL too) are in a line of CLAUDE.md that the diff shows as context
        chars = (("PO7-a", "\x1b", "\\x1b"), ("PO7-b", "\r", "\\r"), ("PO7-e", "\u200f", "\\u200f"), ("PO7-c", "\x00", "\\x00"))
        top = self.fresh("po7-\x1b\r\u200fq")
        linked = os.path.join(self.tmp, "po7wt")
        git(top, "worktree", "add", "-q", linked, "-b", "po7b")
        put(os.path.join(top, CLAUDE_MD), "a" + "".join(c[1] for c in chars) + "b\n" + claude_block(version="0.0.9"))
        hooks = self.hooks(top).replace("\x1b", "\\x1b").replace("\r", "\\r").replace("\u200f", "\\u200f")
        code, out, err = self.plan("--hooks", "yes", root=top)
        self.assertEqual((code, err), (0, ""))
        self.assertIn("\n a\\x1b\\r\\u200f\\x00b\n-<!-- strict-delivery:begin", out)  # the diff's context line
        self.assertTrue(out.endswith("hook %s/pre-commit\nhook %s/pre-push\n" % (hooks, hooks)), out)  # the hook lines
        code, note, err = self.plan("--hooks", "yes", root=linked)  # the note names the main repository's directory
        self.assertEqual((code, note, err), (0, "hook %s/pre-commit\nhook %s/pre-push\nnote: hooks go to %s, shared by every "
                                                "worktree of this repository\n" % (hooks, hooks, hooks), ""))
        for name, raw, shown in chars:
            with self.subTest(char=name):
                self.assertIn(shown, out)
                self.assertNotIn(raw, out)
                self.assertNotIn(raw, note)
        # PO7-d: a lone surrogate is no file content (UTF-8 refuses its bytes), so it is refused earlier, naming the file;
        # as a root text it is escaped (test_upgrade_root_text_classes)
        put(os.path.join(top, CLAUDE_MD), b"a\xed\xa0\x80b\n" + claude_block(version="0.0.9").encode())
        self.assertEqual(self.plan(root=top), (1, "FAIL upgrade.conflict: CLAUDE.md: " + NOT_MANAGED + "\n", ""))

    def test_upgrade_plan_large_file(self):  # PO8
        top = self.fresh("po8")
        n = 111000
        user = "".join("line %08d %s\n" % (i, "y" * 80) for i in range(n))  # 10.5 MB: more than 10 MiB
        self.assertGreater(len(user), 10 * 1024 * 1024)
        put(os.path.join(top, CLAUDE_MD), user + claude_block(version="0.0.9"))
        code, out, err = self.plan(root=top)
        body = CL_BODY.split("\n")
        want = ("--- a/CLAUDE.md\n+++ b/CLAUDE.md\n@@ -%d,7 +%d,7 @@\n" % (n - 2, n - 2)  # only the hunk of the changed line
                + "".join(" line %08d %s\n" % (i, "y" * 80) for i in (n - 3, n - 2, n - 1))
                + "-<!-- strict-delivery:begin schema=claude-block/1 version=0.0.9 -->\n"
                + "+<!-- strict-delivery:begin schema=claude-block/1 version=0.1.0 -->\n"
                + " %s\n %s\n %s\n" % (body[0], body[1], body[2]))
        self.assertEqual((code, err, out), (0, "", want))
        self.assertLess(len(out), 2000)  # the diff's size bound, not a time

    def test_upgrade_plan_git_calls(self):  # PO9
        allowed = {"rev-parse", "ls-files", "log", "ls-tree", "for-each-ref", "cat-file"}  # the read-only subcommands
        seen = []
        real_run, real_popen = subprocess.run, subprocess.Popen

        def subcommand(argv):
            i = 1
            while i < len(argv) and argv[i].startswith("-"):
                i += 2 if argv[i] in ("-C", "-c") else 1
            return argv[i] if i < len(argv) else None

        def run(argv, *a, **k):
            seen.append(list(argv))
            return real_run(argv, *a, **k)

        def popen(argv, *a, **k):
            seen.append(list(argv))
            return real_popen(argv, *a, **k)
        linked = os.path.join(self.tmp, "po9wt")
        git(self.r, "worktree", "add", "-q", linked, "-b", "po9")
        git(self.r, "config", "core.hooksPath", ".githooks")
        self.cfg_text(OLD)
        with mock.patch.object(subprocess, "run", run), mock.patch.object(subprocess, "Popen", popen):
            for root, flags in ((self.r, ()), (self.r, ("--hooks", "yes", "--ci", "yes", "--profile", "light")),
                                (linked, ("--hooks", "no")), (self.tmp, ())):
                self.plan(*flags, root=root)
        self.assertGreater(len(seen), 4)
        for argv in seen:
            with self.subTest(argv=argv[3:]):
                self.assertEqual(os.path.basename(argv[0]), "git")
                sub = subcommand(argv)
                self.assertTrue(sub in allowed or (sub == "config" and "--get" in argv), argv)

    def test_upgrade_plan_order(self):  # PO10 through the real plan (test_plan_order stays: it patches the plan)
        shown = ("--- a/", "remove ", "hook ", "note: ")

        def sections(out):
            return [line for line in out.split("\n") if line.startswith(shown)]
        cfg = "schema: config/1\nframework_version: 0.0.0\nprofile: strict\npaths:\n  decisions: zzz/d\n"
        dec = "zzz/d/%s.yml" % ID_D  # the kind order is decision < finding; the path order is the other way round
        fnd = "%s/%s.yml" % (FIND_DIR, ID_F)
        dup = ".gitignore:1: .strict-delivery/receipts/ duplicates a block entry"
        for name, flags, tail in (("install", ("--hooks", "yes"), ["hook %s/pre-commit", "hook %s/pre-push"]),
                                  ("remove", ("--ci", "no", "--hooks", "no"),
                                   ["remove " + WF, "remove %s/pre-commit", "remove %s/pre-push"])):
            with self.subTest(cell=name), FakeStep("finding", 1):
                top = self.fresh("po10-" + name)
                self.cfg_text(cfg, root=top)
                self.put_in(top, dec, row_text("decision"))
                self.put_in(top, fnd, row_text("finding"))
                put(os.path.join(top, CLAUDE_MD), claude_block(version="0.0.9"))
                put(os.path.join(top, GITIGNORE), ".strict-delivery/receipts/\n" + ignore_block(version="0.0.9"))
                self.put_wf(top, workflow("v0.0.9"))
                if name == "remove":
                    for hook in self.NAMES:
                        self.put_hook(top, hook, "ok")
                hooks = self.hooks(top)
                code, out, err = self.plan(*flags, root=top)
                self.assertEqual((code, err), (0, ""))
                want = ["--- a/" + CFG, "--- a/" + fnd, "--- a/" + dec, "--- a/" + CLAUDE_MD, "--- a/" + GITIGNORE]
                want += ["--- a/" + WF] if name == "install" else []
                want += [t % hooks if "%s" in t else t for t in tail] + ["note: " + dup]
                self.assertEqual(sections(out), want)


class TestRecordRows(Records):
    """Rows MG10, MG11, MG16 and MG21."""

    MARKDOWN_KINDS = {  # the six markdown kinds the older tests leave out (ledger and overview are tested above), one path each
        "in-force": DEC_DIR + "/in-force.md", "merged-log": STATE + "/programs/p1/merged.md",
        "mutation-transcript": STATE + "/plans/p1/mutations/t1.md", "review-report": "docs/strict-delivery/reviews/r1/report.md",
        "status": STATE + "/programs/p1/status.md", "sync-log": STATE + "/programs/p1/sync-log.md"}

    def test_upgrade_record_bytes_and_names(self):  # MG16-a to MG16-h
        # (one plan lists every refused file, so the refusals of the first repository are read from one run)
        top = self.fresh("mg16-refused")
        refused = {}  # the file -> (its bytes, the reason shown after the colon)
        refused[DEC_DIR + "/nonutf8.yml"] = (b"schema: decision/1\n\xff\n", NOT_MANAGED)  # MG16-a
        nul = DEC_DIR + "/nul.yml"  # MG16-d: the control character is on line 3
        refused[nul] = ("schema: decision/1\nid: x\nstatus: o\x00pen\n", nul + ": control character not allowed (line 3)")
        for name, spelled in (("MG16-e non-ASCII", "caf\u00e9"), ("MG16-e a code point of Unicode 14", "a\U0001FAE0b"),
                              ("MG16-e right-to-left mark", "a\u200fb"), ("MG16-e escape character", "a\x1bb"),
                              ("MG16-f newline", "a\nb"), ("MG16-f carriage return", "a\rb"),
                              ("MG16-g leading dot", ".hidden"), ("MG16-g two leading dots", "..x")):
            # D: gives no verdict for a leading dot: files_of lists the name like any other, so it is read and refused
            refused["%s/%s.yml" % (DEC_DIR, spelled)] = ("- a\n", "top level: must be a mapping")
        for rel, (data, reason) in refused.items():
            self.put_in(top, rel, data)
        shown = {rel: rel.replace("\U0001FAE0", "\\U0001fae0").replace("\u200f", "\\u200f").replace("\x1b", "\\x1b")
                 .replace("\n", "\\n").replace("\r", "\\r") for rel in refused}
        before = snap(top)
        code, out, err = self.plan(root=top)
        self.assertEqual((code, err, snap(top)), (1, "", before))
        lines = out.split("\n")[:-1]
        for rel, (data, reason) in refused.items():
            with self.subTest(file=shown[rel]):
                self.assertIn(self.fail_line(shown[rel], reason)[:-1], lines)
        self.assertEqual(len(lines), len(refused))  # and no other line
        # the second repository: old tags with a BOM (MG16-b) and CRLF (MG16-c) are migrated and re-emitted by the production
        # emit (LF, no BOM); the same two with the current tag are never written; a 10 MB record (MG16-h; D: gives no verdict)
        # is planned like any record, with only its tag line changed
        top = self.fresh("mg16-bytes")
        ids = {"bom": ID_D, "crlf": "DEC-20261111-bbbb", "bom current": "DEC-20261111-cccc",
               "crlf current": "DEC-20261111-dddd", "10 MB": "DEC-20261111-eeee"}
        texts = {}
        for name, rid in ids.items():
            row = row_text("decision", id=rid, schema="decision/2" if "current" in name else "decision/1",
                           **({"question": "x" * (10 * 1024 * 1024 + 1)} if name == "10 MB" else {}))
            texts[name] = "\ufeff" + row if name.startswith("bom") else row.replace("\n", "\r\n") if name.startswith("crlf") else row
            self.put_in(top, "%s/%s.yml" % (DEC_DIR, rid), texts[name])
        pl = self.records_of(top)
        self.assertEqual((pl.writes, pl.conflicts), ((), ()))
        self.assertEqual(len(pl.records), 3)  # the two with the current tag are not among them
        for (name, rid), got in zip((("bom", ids["bom"]), ("crlf", ids["crlf"]), ("10 MB", ids["10 MB"])), pl.records):
            with self.subTest(bytes=name):
                new = emit(dict(DEC_ROW, id=rid, schema="decision/2"))
                if name == "10 MB":  # the emit of the same row: only the tag line differs from the file
                    new = texts[name].replace("schema: decision/1", "schema: decision/2", 1)
                self.assertEqual(got[0], "%s/%s.yml" % (DEC_DIR, rid))
                self.assertTrue(got[1] == texts[name] and got[2] == new, "old text, new text")  # a 10 MB text is never printed
                self.assertNotIn("\ufeff", new[:20])
                self.assertNotIn("\r", new[:5000])

    def test_upgrade_kinds_without_files(self):  # MG21-a, MG21-b
        sch = schema.schemas()
        self.assertEqual(sorted(k for k in sch if not sch[k].files), ["init-answers", "profile"])
        top = self.fresh("mg21")
        for rel in ("init-answers.yml", "profile.yml", ".strict-delivery/init-answers.yml", ".strict-delivery/profile.yml"):
            self.put_in(top, rel, "- a\n")  # files no kind lists: never read as records
        listed = []
        real = schema.files_of

        def spy(s, root, cfg):
            listed.append(s.kind)
            return real(s, root, cfg)
        with mock.patch.object(schema, "files_of", side_effect=spy):
            self.assertEqual(self.plan(root=top), (0, "no changes\n", ""))
        self.assertTrue(listed)
        for kind in ("init-answers", "profile"):
            self.assertNotIn(kind, listed)

    def test_upgrade_markdown_kinds_old_and_current(self):  # MG10, MG11 for the markdown kinds not yet tested
        sch = schema.schemas()
        every = sorted(k for k in sch if sch[k].format == "markdown")
        keep = [k for k in every if k not in ("ledger", "overview")]  # explicit filter: tested by the tests of their own
        print("MDK markdown kinds=%d filtered out=%d tested here=%d" % (len(every), len(every) - len(keep), len(keep)))
        self.assertEqual(keep, sorted(self.MARKDOWN_KINDS))
        self.assertEqual((len(every), len(keep)), (8, 6))
        top = self.fresh("mdk")  # one plan lists every refused file, so the six kinds share a repository and a run
        for kind, rel in self.MARKDOWN_KINDS.items():
            self.put_in(top, rel, "<!-- schema: %s/0 -->\nx\n" % kind)  # MG10: an older tag has no migration
        before = snap(top)
        code, out, err = self.plan(root=top)
        self.assertEqual((code, err, snap(top)), (1, "", before))
        lines = out.split("\n")[:-1]
        for kind, rel in sorted(self.MARKDOWN_KINDS.items()):
            with self.subTest(old=kind):
                self.assertIn(self.fail_line(rel, "no registered migration from %s/0" % kind)[:-1], lines)
        self.assertEqual(len(lines), 6)
        for kind, rel in self.MARKDOWN_KINDS.items():
            self.put_in(top, rel, "<!-- schema: %s/1 -->\nx\n" % kind)  # MG11: the current tag is left alone
        read = []
        real = managed._inspect

        def spy(root, rel):
            read.append(rel)
            return real(root, rel)
        with mock.patch.object(managed, "_inspect", side_effect=spy):
            self.assertEqual(self.plan(root=top), (0, "no changes\n", ""))
        for kind, rel in sorted(self.MARKDOWN_KINDS.items()):
            with self.subTest(current=kind):
                self.assertIn(rel, read)  # the file was read and classified, then left alone


class TestBlockRows(Extras):
    """Rows BK10 (the marker forms; BK10-a and BK10-b are test_blocks_malformed_is_a_conflict), BK11, BK14 of
    task-4e.1-domain.md (:153, :154, :157). Every oracle is a literal written from the D: row."""

    def test_upgrade_block_malformed_conflict(self):  # BK10-c to BK10-h
        user = "mine\n"
        begin = "<!-- strict-delivery:begin schema=claude-block/1 version=0.1.0 -->"
        for name, text, reason in (
                # BK10-c: D: lists "a BOM on line 1 before a marker" as a structural problem; managed.plan reads the
                # marker line whole (the BOM is not part of the begin pattern), so the line is a malformed begin
                ("BK10-c bom on line 1", "﻿" + claude_block(), "block: begin marker malformed: line 1"),
                # BK10-d: "\r" ends the begin line, so the pattern does not match it (the line number is the user line's + 1)
                ("BK10-d crlf markers", user + claude_block().replace("\n", "\r\n"), "block: begin marker malformed: line 2"),
                ("BK10-d crlf, begin only", user + begin + "\r\n" + CL_BODY + "<!-- strict-delivery:end -->\n",
                 "block: begin marker malformed: line 2"),
                # BK10-e: the kind is lower-case letters and hyphens
                ("BK10-e upper-case kind", user + claude_block().replace("schema=claude-block", "schema=Claude-block"),
                 "block: begin marker malformed: line 2"),
                # BK10-h: D: "schema: expected claude-block/1, got gitignore-block/1; run /strict-delivery:upgrade"
                ("BK10-h gitignore-block kind", claude_block().replace("claude-block/1", "gitignore-block/1"),
                 "schema: expected claude-block/1, got gitignore-block/1; run /strict-delivery:upgrade")):
            with self.subTest(case=name):
                top = self.fresh("bm-%s" % name.replace(" ", "-").replace(",", ""))
                put(os.path.join(top, CLAUDE_MD), text)
                self.refused("FAIL upgrade.conflict: CLAUDE.md: managed block malformed: %s" % reason, root=top)
                pl = self.records_of(top)
                self.assertEqual((pl.writes, pl.records, pl.removals, pl.hooks, pl.notes), ((), (), (), (), ()))
                self.assertEqual(pl.conflicts, ("CLAUDE.md: managed block malformed: %s" % reason,))
        for n in ("0", "7"):  # BK10-f, BK10-g: E5, find_block does not read the number; the block is re-rendered at /1
            with self.subTest(number=n):
                top = self.fresh("bn%s" % n)
                old = "mine\n" + claude_block().replace("claude-block/1", "claude-block/" + n)
                put(os.path.join(top, CLAUDE_MD), old)
                pl = self.records_of(top)
                self.assertEqual(pl.writes, ((CLAUDE_MD, old, "mine\n" + claude_block()),))  # re-rendered at claude-block/1
                self.assertEqual((pl.conflicts, pl.records, pl.removals, pl.hooks, pl.notes), ((), (), (), (), ()))
                out = self.plan(root=top)
                self.assertEqual((out[0], out[2]), (0, ""))
                changed = [line for line in out[1].split("\n")[2:] if line[:1] in ("-", "+")]
                self.assertEqual(changed, ["-<!-- strict-delivery:begin schema=claude-block/%s version=0.1.0 -->" % n,
                                           "+<!-- strict-delivery:begin schema=claude-block/1 version=0.1.0 -->"])

    QUOTED = ("Example of the ignore block, quoted:\n\n```\n# strict-delivery:begin schema=gitignore-block/1 version=0.0.1\n"
              ".strict-delivery/state/decisions/index.yml\n# strict-delivery:end\n```\n")
    QUOTED_BEGIN = "```\n# strict-delivery:begin schema=gitignore-block/1 version=0.0.1\n```\n"

    def test_upgrade_quoted_marker_in_claude_md(self):  # BK11: the style comes from the path's kind, never from the text
        for name, user in (("whole example", self.QUOTED), ("begin only", self.QUOTED_BEGIN), ("no example", "mine\n")):
            for state, old, new in (("block absent", user, user + claude_block()),
                                    ("old version", user + claude_block("0.0.9"), user + claude_block()),
                                    ("current", user + claude_block(), user + claude_block())):
                with self.subTest(text=name, state=state):
                    top = self.fresh("bq-%s-%s" % (name.replace(" ", "-"), state.replace(" ", "-")))
                    put(os.path.join(top, CLAUDE_MD), old)
                    pl = self.records_of(top)
                    self.assertEqual((pl.conflicts, pl.records, pl.removals, pl.hooks, pl.notes), ((), (), (), (), ()))
                    self.assertEqual(pl.writes, () if old == new else ((CLAUDE_MD, old, new),))
                    if old == new:
                        self.assertEqual(self.plan(root=top), (0, "no changes\n", ""))

    def test_upgrade_block_version_digits(self):  # BK14-a, BK14-b: the marker text is the manifest's text, no int()
        for limit in INT_LIMITS:
            for n in (4300, 4301):
                pv = "1.0." + "7" * n
                with self.subTest(limit=limit, digits=n), int_limit(limit):
                    top = self.fresh("bv%s-%d" % (limit, n))
                    self.set_version(top, pv)
                    put(os.path.join(top, CLAUDE_MD), claude_block(PV))
                    put(os.path.join(top, GITIGNORE), ignore_block(PV))
                    pl = self.records_of(top)
                    self.assertEqual(pl.writes, ((CLAUDE_MD, claude_block(PV), claude_block(pv)),
                                                 (GITIGNORE, ignore_block(PV), ignore_block(pv))))
                    self.assertEqual((pl.conflicts, pl.records, pl.removals, pl.hooks, pl.notes), ((), (), (), (), ()))
                    self.assertIn("+<!-- strict-delivery:begin schema=claude-block/1 version=%s -->\n" % pv,
                                  self.plan(root=top)[1])
                    put(os.path.join(top, CLAUDE_MD), claude_block(pv))  # the marker already holds the text: equal, no change
                    put(os.path.join(top, GITIGNORE), ignore_block(pv))
                    self.assertEqual(self.plan(root=top), (0, "no changes\n", ""))


class TestCiRows(Extras):
    """Rows CI18, CI21, CI23, CI24 of task-4e.1-domain.md (:183, :186, :188, :189); CI18-a is also pinned, with the whole
    line, in test_ci_manifest_without_repository."""

    def manifest(self, **over):
        data = dict(MANIFEST)
        data.update(over)
        put(os.path.join(self.fw, ".claude-plugin", "plugin.json"), json.dumps(data))

    def test_upgrade_ci_plugin_unreadable(self):  # CI18-b, CI18-c (CI18-a: test_ci_manifest_without_repository)
        for k, (name, over, flags, line) in enumerate((
                ("CI18-b http repository", {"repository": "http://x"}, ("--ci", "yes"),
                 "FAIL upgrade.input: .claude-plugin/plugin.json: repository http://x is not https://github.com/<owner>/<name>"),
                ("CI18-b, managed workflow, no flag", {"repository": "http://x"}, (),
                 "FAIL upgrade.input: .claude-plugin/plugin.json: repository http://x is not https://github.com/<owner>/<name>"),
                ("CI18-c version 01.0.0", {"version": "01.0.0"}, ("--ci", "yes"),
                 "FAIL upgrade.input: .claude-plugin/plugin.json: version 01.0.0 is not of the form X.Y.Z"),
                ("CI18-c, no flag", {"version": "01.0.0"}, (),
                 "FAIL upgrade.input: .claude-plugin/plugin.json: version 01.0.0 is not of the form X.Y.Z"))):
            with self.subTest(case=name):
                top = self.fresh("cp%d" % k)
                if "managed" in name:
                    self.put_wf(top, workflow("v0.0.9"))
                self.manifest(**over)
                self.refused(line, *flags, root=top)

    def test_upgrade_ci_long_version(self):  # CI21-a, CI21-b: the workflow is compared as text, no int()
        for limit in INT_LIMITS:
            for n in (4300, 4301):
                pv = "1.0." + "9" * n
                fetch = "          git fetch --depth 1 https://github.com/acme/framework v%s\n" % pv
                with self.subTest(limit=limit, digits=n), int_limit(limit):
                    top = self.fresh("cl%s-%d" % (limit, n))
                    self.set_version(top, pv)
                    put(os.path.join(top, CLAUDE_MD), claude_block(pv))
                    put(os.path.join(top, GITIGNORE), ignore_block(pv))
                    self.put_wf(top, workflow("v" + pv))  # pinned at the version: equal as text
                    self.assertEqual(self.plan(root=top), (0, "no changes\n", ""))
                    self.put_wf(top, workflow("v0.1.0"))  # an older pin is rewritten to v<PV>, the text of the manifest
                    pl = self.records_of(top)
                    self.assertEqual([w[0] for w in pl.writes], [WF])
                    self.assertEqual(pl.writes[0][1], workflow("v0.1.0"))
                    self.assertEqual(pl.writes[0][2].count(fetch), 1)
                    self.assertEqual(pl.writes[0][2].count(pv), 1)
                    os.unlink(os.path.join(top, WF))
                    pl = self.records_of(top, "--ci", "yes")  # absent under yes: rendered at v<PV>
                    self.assertEqual([(w[0], w[1]) for w in pl.writes], [(WF, None)])
                    self.assertEqual(pl.writes[0][2].count(fetch), 1)

    def test_upgrade_extras_independent_conflict_all_or_nothing(self):  # CI23-a, CI23-b
        none = ((), (), (), (), ())
        with self.subTest(case="CI23-a control: no conflict"):
            top = self.fresh("ex-a0")
            for name in self.NAMES:
                self.put_hook(top, name, "ok")
            pl = self.records_of(top, "--ci", "yes", "--hooks", "no")
            self.assertEqual(pl.writes, ((WF, None, workflow("v0.1.0")),))
            self.assertEqual(pl.removals, tuple(os.path.join(self.hooks(top), n) for n in self.NAMES))
            self.assertEqual(pl.conflicts, ())
        with self.subTest(case="CI23-a: conflict in the hooks extra only"):
            top = self.fresh("ex-a1")
            self.put_hook(top, "pre-commit", "foreign")
            put(os.path.join(top, CLAUDE_MD), claude_block("0.0.9"))  # a block row is not planned either
            self.refused("FAIL upgrade.conflict: githooks.pre-commit: foreign", "--ci", "yes", "--hooks", "no", root=top)
            pl = self.records_of(top, "--ci", "yes", "--hooks", "no")
            self.assertEqual((pl.writes, pl.records, pl.removals, pl.hooks, pl.notes), none)
            self.assertEqual(pl.conflicts, ("githooks.pre-commit: foreign",))
        with self.subTest(case="CI23-b control: no conflict"):
            top = self.fresh("ex-b0")
            pl = self.records_of(top, "--ci", "no", "--hooks", "yes")
            self.assertEqual(pl.hooks, tuple(os.path.join(self.hooks(top), n) for n in self.NAMES))
            self.assertEqual((pl.writes, pl.removals, pl.conflicts), ((), (), ()))
        with self.subTest(case="CI23-b: conflict in the workflow extra only"):
            top = self.fresh("ex-b1")
            os.makedirs(os.path.join(top, ".github", "workflows"))
            os.symlink("nowhere", os.path.join(top, WF))
            put(os.path.join(top, CLAUDE_MD), claude_block("0.0.9"))
            self.refused("FAIL upgrade.conflict: %s: is a symlink" % WF, "--ci", "no", "--hooks", "yes", root=top)
            pl = self.records_of(top, "--ci", "no", "--hooks", "yes")
            self.assertEqual((pl.writes, pl.records, pl.removals, pl.hooks, pl.notes), none)
            self.assertEqual(pl.conflicts, (WF + ": is a symlink",))

    def test_upgrade_ci_diff_shape(self):  # CI24: the diff is the lines that differ; no other workflow is planned
        top = self.fresh("cd")
        self.put_wf(top, workflow("v0.0.9"))
        put(os.path.join(top, ".github", "workflows", "other.yml"), FOREIGN)
        put(os.path.join(top, ".github", "workflows", "older.yml"), workflow("v0.0.8"))  # managed header, not the framework's path
        diff = ("--- a/.github/workflows/strict-delivery.yml\n+++ b/.github/workflows/strict-delivery.yml\n"
                "@@ -23,7 +23,7 @@\n"
                "         run: |\n"
                "           git init \"$RUNNER_TEMP/strict-delivery\"\n"
                "           cd \"$RUNNER_TEMP/strict-delivery\"\n"
                "-          git fetch --depth 1 https://github.com/acme/framework v0.0.9\n"
                "+          git fetch --depth 1 https://github.com/acme/framework v0.1.0\n"
                "           git checkout --detach FETCH_HEAD\n"
                "       - name: Index the generated files\n"
                "         working-directory: ${{ runner.temp }}/strict-delivery\n")
        for flags in ((), ("--ci", "yes")):
            with self.subTest(flags=flags):
                before = snap(top)
                self.assertEqual(self.plan(*flags, root=top), (0, diff, ""))
                pl = self.records_of(top, *flags)
                self.assertEqual([w[0] for w in pl.writes], [WF])
                self.assertEqual((pl.removals, pl.conflicts, pl.records, pl.hooks, pl.notes), ((), (), (), (), ()))
                self.assertEqual(snap(top), before)
        with self.subTest(flags=("--ci", "no")):  # the removal names the one path too
            self.assertEqual(self.plan("--ci", "no", root=top), (0, "remove %s\n" % WF, ""))


if __name__ == "__main__":
    import unittest
    unittest.main()
