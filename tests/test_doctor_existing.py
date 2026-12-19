"""Tests of ``doctor.existing`` (Task 4d.4 part B, FR1-c child 1; owner Q-CFG30-1 (b), Q-CFG33-1 (a), Q-CFG33-2 (i)).

``existing(root, planned, hooks)`` is the FAIL lines doctor prints after an init apply that writes ``planned`` and installs
``hooks``, restricted to the objects the apply leaves as they are, as ``(object, Line)`` pairs. Every test calls the production
function (or ``doctor.main`` for the parity cells) on a fixture repository; every ``gh`` is a fake first on PATH. The expected
values are written by hand from doctor's own message texts (the lines ``doctor.main`` prints for the same repository), never
read back from ``existing``. Rows: E1 (``STAGES``, a generated test per stage), E2, E3, E4, RO, X1, X2, H1-H7 (``HSLOTS`` x
``HSTATES``, the full product), PC1."""
import builtins
import errno
import os
import random
import shutil
import socket
import stat
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

from gates.lib import config, plugin
from gates.lib.result import GateError
from gates.tools import doctor, githooks, index
from tests import helpers
from tests.doctor_base import Base, CONTEXT, CONTEXT_OK, DEPTH, PV, SETTINGS, WF, put, snap
from tests.helpers import git, make_repo, minimal_config

CONFIG = ".strict-delivery/config.yml"
DEC = ".strict-delivery/state/decisions/DEC-20261031-k3f9.yml"
HANDOFF = ".strict-delivery/state/plans/p1/handoff.md"
INDEX_MD = "docs/strict-delivery/INDEX.md"
FILL = "docs/strict-delivery/INDEX.md"
SECS = 120


def fmt(pairs):
    """``[(object, "FAIL doctor.<id>: <reason>")]`` of the pairs ``existing`` returned."""
    return [(obj, "%s %s: %s" % (ln.status, ln.id, ln.reason)) for obj, ln in pairs]


def fail(id_, reason):
    return "FAIL doctor.%s: %s" % (id_, reason)


class S(str):
    pass


class B(bytes):
    pass


class D(dict):
    pass


class F(frozenset):
    pass


class Ex(Base):
    """``Base`` plus the call of ``existing`` under a time limit (a FIFO opened by name would hang) and fixture builders."""

    def ex(self, planned=None, hooks=frozenset(), root=None):
        return fmt(helpers.within(lambda: doctor.existing(root or self.r, {} if planned is None else planned, hooks), SECS))

    def doctor_fails(self, root=None):
        """The FAIL lines of ``doctor.check`` (the production ``_lines``) as ``{id: reason}``."""
        res = helpers.within(lambda: doctor.check(["--root", root or self.r]), SECS)
        return {ln.id: ln.reason for ln in res.lines if ln.status == "FAIL"}

    def full(self, root=None):
        """A repository doctor passes (apart from protection): blocks, both shims, a managed workflow, valid settings."""
        d = root if root is not None else tempfile.mkdtemp(dir=self.tmp)
        make_repo(d, dict(minimal_config(), framework_version=PV)) if root is None else None
        self.r = d
        put(os.path.join(d, CONTEXT), CONTEXT_OK)
        self.green()
        self.shims()
        self.managed_ci()
        self.settings({})
        return d

    def config_bytes(self):
        with open(os.path.join(self.r, CONFIG), "rb") as fh:
            return fh.read()


# ---------------------------------------------------------------------------------------------------- E1, generated
def _version(t):
    t.set_cfg(framework_version="9.9.9")


def _context(t):
    put(os.path.join(t.r, CONTEXT), b"\xff\xfe")


def _extras(t):
    t.managed_ci()
    path = os.path.join(t.r, WF)
    os.unlink(path)
    os.symlink("other.yml", path)


def _ci_pin(t):
    t.managed_ci(pin="v0.0.9")


def _ci_stale(t):
    t.write(WF, t.managed_ci() + "# extra\n")


def _ci_nopin(t):
    t.write(WF, t.managed_ci().replace("v" + PV, "main"))  # the one fetch line names a branch: no pin


def _hook_missing(t):
    t.shims()
    os.unlink(os.path.join(t.r, ".git", "hooks", "pre-push"))


def _hook_stale(t):
    t.shims()
    with open(os.path.join(t.r, ".git", "hooks", "pre-push"), "a") as fh:
        fh.write("# more\n")


def _hook_foreign(t):
    t.shims()
    t.write(".git/hooks/pre-commit", "#!/bin/sh\necho mine\n", mode=0o755)


def _hooks_path(t):
    t.shims()
    git(t.r, "config", "core.hooksPath", "elsewhere")


def _claude_missing(t):
    os.unlink(os.path.join(t.r, "CLAUDE.md"))


def _gitignore_missing(t):
    os.unlink(os.path.join(t.r, ".gitignore"))


def _registers(t):
    t.write(INDEX_MD, "not an overview\n")


def _bad_handoff(t):
    t.write(HANDOFF, "garbage\n")


def _tracked(t):
    text = index.render(t.r, t.cfg(), doctor._lib_read(doctor._Reader(t.r)))[INDEX_MD]
    t.write(INDEX_MD, text)
    git(t.r, "add", "-f", INDEX_MD)


def _settings(t):
    t.settings(raw="{")


_HERE = ".git/hooks"
_NOT_CHECKED = "not checked: doctor.indexes failed"
# (name, builder, gate: how the object is put in planned, expected pairs not planned, expected pairs planned/gated off)
STAGES = [
    ("version", _version, {CONFIG: None},
     [(CONFIG, fail("version", "framework_version 9.9.9 differs from the plugin 0.1.0; run /strict-delivery:upgrade"))], []),
    ("context", _context, {CONTEXT: None},
     [(CONTEXT, fail("context", ".strict-delivery/context.yml: is not valid UTF-8")),
      (CONTEXT, fail("registers", ".strict-delivery/context.yml: not valid UTF-8"))], []),
    ("extras", _extras, {WF: None}, [(WF, fail("extras", ".github/workflows/strict-delivery.yml: is a symlink"))], []),
    ("ci-pin", _ci_pin, {WF: None}, [(WF, fail("ci", "pin v0.0.9 differs from v0.1.0"))], []),
    ("ci-stale", _ci_stale, {WF: None}, [(WF, fail("ci", "stale"))], []),
    ("ci-nopin", _ci_nopin, {WF: None}, [(WF, fail("ci", "pin not found differs from v0.1.0"))], []),
    ("githooks-missing", _hook_missing, "hooks", [(_HERE + "/pre-push", fail("githooks.pre-push", "missing"))], []),
    ("githooks-stale", _hook_stale, None, [(_HERE + "/pre-push", fail("githooks.pre-push", "stale"))], None),
    ("githooks-foreign", _hook_foreign, None, [(_HERE + "/pre-commit", fail("githooks.pre-commit", "foreign"))], None),
    ("githooks-path", _hooks_path, None,
     [("elsewhere/pre-commit", fail("githooks.pre-commit", "missing")),
      ("elsewhere/pre-push", fail("githooks.pre-push", "missing")),
      ("core.hooksPath", fail("githooks.hooks-path", "core.hooksPath is set (elsewhere); unset it to install the hooks"))], None),
    ("claude-block", _claude_missing, {"CLAUDE.md": None}, [("CLAUDE.md", fail("claude-block", "missing"))], []),
    ("gitignore-block", _gitignore_missing, {".gitignore": None}, [(".gitignore", fail("gitignore-block", "missing"))], []),
    ("registers", _registers, {INDEX_MD: None},
     [(INDEX_MD, fail("registers", "first line: expected '<!-- schema: overview/2 -->'"))], []),
    ("indexes", _bad_handoff, None,
     [(HANDOFF, fail("indexes", ".strict-delivery/state/plans/p1/handoff.md: front matter: first line must be '---'")),
      (HANDOFF, fail("generated-tracked", _NOT_CHECKED))], None),
    ("generated-tracked", _tracked, None, [(INDEX_MD, fail("generated-tracked", INDEX_MD))], None),
    ("subagents", _settings, {SETTINGS: None}, [(SETTINGS, fail("subagents", ".claude/settings.json: invalid JSON"))], []),
]


class TestE1(Ex):
    """E1: each stage x {its object in ``planned`` (or its hook in ``hooks``), not}: gated stages give no pair when planned; the
    stages init never writes (``None`` gate) keep their pair, an object in ``planned`` being no reason to skip them."""

    def stage_cell(self, name, build, gate, expected, expected_gated):
        self.full()
        build(self)
        self.assertEqual(self.ex(), expected, "not planned")
        if gate == "hooks":
            self.assertEqual(self.ex(hooks=frozenset({"pre-push"})), expected_gated, "in hooks")
        elif gate is None:
            self.assertEqual(self.ex(planned={INDEX_MD: None, SETTINGS: None}), expected, "an object init does not write")
        else:
            self.assertEqual(self.ex(planned=dict(gate)), expected_gated, "planned")

    def test_e1_green_is_empty(self):
        self.full()
        self.assertEqual(self.ex(), [])
        self.assertEqual(self.ex(planned={"CLAUDE.md": None}, hooks=frozenset(githooks.NAMES)), [])


def _install(stage):
    def test(self):
        self.stage_cell(*stage)
    return test


for _stage in STAGES:
    setattr(TestE1, "test_e1_" + _stage[0].replace("-", "_"), _install(_stage))


class TestE1Hooks(Ex):
    def test_e1_hooks_drop_only_missing_of_the_named_hooks(self):  # the `missing`-drop condition, per name
        self.full()
        os.unlink(os.path.join(self.r, ".git", "hooks", "pre-push"))
        os.unlink(os.path.join(self.r, ".git", "hooks", "pre-commit"))
        self.write(".git/hooks/pre-commit", "#!/bin/sh\necho mine\n", mode=0o755)  # foreign; pre-push missing; no shim of ours
        foreign = (".git/hooks/pre-commit", fail("githooks.pre-commit", "foreign"))
        missing = (".git/hooks/pre-push", fail("githooks.pre-push", "missing"))
        self.assertEqual(self.ex(), [])  # no shim of ours stands and none is planned: no hook is judged, as doctor does
        # apply installs the named hooks, so the stage runs, and the missing hook it installs is dropped, the foreign one kept
        self.assertEqual(self.ex(hooks=frozenset({"pre-push"})), [foreign])
        self.assertEqual(self.ex(hooks=frozenset({"pre-commit", "pre-push"})), [foreign])
        self.assertEqual(self.ex(hooks=frozenset({"pre-commit"})), [foreign, missing])


# ---------------------------------------------------------------------------------------------------- E2
class TestE2(Ex):
    def uninit(self):
        d = os.path.join(self.tmp, "uninit")
        os.mkdir(d)
        git(d, "init")
        return d

    def test_e2_initialised_reads_the_file_on_disk(self):
        self.full()
        self.assertEqual(self.ex(), [])
        put(os.path.join(self.r, CONFIG), b"a: [\n")
        self.assertEqual(self.ex(), [(CONFIG, fail("input", ".strict-delivery/config.yml: unterminated flow sequence (line 1)"))])

    def test_e2_uninitialised_without_a_planned_config_is_one_input_pair(self):
        self.full()
        d = self.uninit()
        self.assertEqual(self.ex(root=d), [(CONFIG, fail("input", ".strict-delivery/config.yml: missing; run /strict-delivery:init"))])

    def test_e2_uninitialised_reads_the_planned_config(self):
        self.full()
        text = self.config_bytes()
        d = self.uninit()
        planned = {CONFIG: text, CONTEXT: CONTEXT_OK, "CLAUDE.md": None, ".gitignore": None}
        self.assertEqual(self.ex(planned=planned, root=d), [])
        # without the blocks and the context in planned the rest of the repository is judged
        self.assertEqual(self.ex(planned={CONFIG: text}, root=d),
                         [(CONTEXT, fail("context", ".strict-delivery/context.yml: missing; run /strict-delivery:init")),
                          ("CLAUDE.md", fail("claude-block", "missing")), (".gitignore", fail("gitignore-block", "missing")),
                          (CONTEXT, fail("registers", "missing"))])
        # a planned config at another version is not judged: init writes it at the plugin version
        stale = text.replace(b"framework_version: 0.1.0", b"framework_version: 9.9.9")
        self.assertNotEqual(stale, text)
        self.assertEqual(self.ex(planned=dict(planned, **{CONFIG: stale}), root=d), [])

    def test_e2_the_config_judged_is_the_planned_one(self):
        self.full()
        text = self.config_bytes()
        d = self.uninit()
        other = text + b"paths:\n  context: other/ctx.yml\n"
        self.assertEqual(self.ex(planned={CONFIG: other, "CLAUDE.md": None, ".gitignore": None}, root=d),
                         [("other/ctx.yml", fail("context", "other/ctx.yml: missing; run /strict-delivery:init")),
                          ("other/ctx.yml", fail("registers", "missing"))])

    def test_e2_a_refused_planned_config_is_one_input_pair(self):
        self.full()
        d = self.uninit()
        self.assertEqual(self.ex(planned={CONFIG: b"a: [\n"}, root=d),
                         [(CONFIG, fail("input", ".strict-delivery/config.yml: unterminated flow sequence (line 1)"))])
        self.assertEqual(self.ex(planned={CONFIG: b"\xff"}, root=d)[0][0], CONFIG)
        self.assertEqual(self.ex(planned={CONFIG: b"\xff"}, root=d)[0][1].split(":")[0], "FAIL doctor.input")

    def test_e2_uninitialised_with_a_symlinked_state_directory(self):  # H4 on the config: the parent is a link
        self.full()
        text = self.config_bytes()
        d = self.uninit()
        os.symlink(self.tmp, os.path.join(d, ".strict-delivery"))
        self.assertEqual(self.ex(planned={CONFIG: text}, root=d),
                         [(CONFIG, fail("input", ".strict-delivery/config.yml: parent .strict-delivery is a symlink"))])

    def test_e2_a_planned_config_overrides_the_file_on_disk(self):
        self.full()
        text = self.config_bytes()
        put(os.path.join(self.r, CONFIG), b"a: [\n")  # unreadable on disk, but init writes this one
        self.assertEqual(self.ex(planned={CONFIG: text}), [])


# ---------------------------------------------------------------------------------------------------- E3
def _blocks_cells():
    texts = {"claude": ("CLAUDE.md", "claude-block", lambda t, **kw: t.claude(**kw)),
             "gitignore": (".gitignore", "gitignore-block", lambda t, **kw: t.ignore(**kw))}
    for key, (rel, id_, make) in texts.items():
        yield key, rel, id_, make


class TestE3(Ex):
    """E3 (owner Q-CFG33-2 (i): a same-version block with another body is refused at plan): CLAUDE.md and .gitignore x {same version
    other body, older version, schema-invalid block}, not planned (one pair each) and planned (none)."""

    def cell(self, key, rel, id_, make, state, reason):
        self.full()
        kw = {"same-version-other-body": {"body": "other\n"}, "older-version": {"pv": "0.0.9"}, "schema-invalid": {}}[state]
        text = make(self, **kw)
        if state == "schema-invalid":
            text = text.replace("%s/1" % id_, "%s/9" % id_)
        self.write(rel, text)
        want = [(rel, fail(id_, reason))]
        if state == "schema-invalid":  # 2ibm (P:4115, P:4786): a produced kind, so `doctor.registers` lists the same schema fault
            want.append((rel, fail("registers", reason[len("malformed: "):])))
        self.assertEqual(self.ex(), want, (key, state))
        self.assertEqual(self.ex(planned={rel: None}), [], (key, state, "planned"))


def _e3(key, rel, id_, make, state, reason):
    def test(self):
        self.cell(key, rel, id_, make, state, reason)
    return test


for _key, _rel, _id, _make in _blocks_cells():
    for _state, _reason in (("same-version-other-body", "stale; run /strict-delivery:upgrade"),
                            ("older-version", "version 0.0.9 differs from the plugin 0.1.0"),
                            ("schema-invalid", "malformed: schema: expected %s/1, got %s/9; run /strict-delivery:upgrade" % (_id, _id))):
        setattr(TestE3, "test_e3_%s_%s" % (_key, _state.replace("-", "_")), _e3(_key, _rel, _id, _make, _state, _reason))


# ---------------------------------------------------------------------------------------------------- E4
class TestE4(Ex):
    """E4: the object of every stage (item 2's table); the stages E1 builds are checked there, the others here."""

    def test_e4_hooks_dir_below_the_root_is_shown_relative_and_a_symlinked_dir_is_the_object(self):
        self.full()
        hooks = os.path.join(self.r, ".git", "hooks")
        os.rename(hooks, hooks + "2")
        os.symlink("hooks2", hooks)
        self.assertEqual(self.ex(), [(".git/hooks", fail("githooks.pre-commit", "foreign")),
                                     (".git/hooks", fail("githooks.pre-push", "foreign"))])

    def test_e4_hooks_path_inside_the_root(self):
        self.full()
        git(self.r, "config", "core.hooksPath", "hk")
        self.assertEqual(self.ex(), [("hk/pre-commit", fail("githooks.pre-commit", "missing")),
                                     ("hk/pre-push", fail("githooks.pre-push", "missing")),
                                     ("core.hooksPath", fail("githooks.hooks-path",
                                                             "core.hooksPath is set (hk); unset it to install the hooks"))])

    def test_e4_hooks_path_is_the_root_itself(self):  # the hooks directory shown as "." gives the bare hook name
        self.full()
        with open(os.path.join(self.r, ".git", "hooks", "pre-push"), "rb") as fh:
            shim = fh.read()
        for name in githooks.NAMES:
            os.unlink(os.path.join(self.r, ".git", "hooks", name))
        put(os.path.join(self.r, "pre-commit"), shim)  # a shim of ours (line 2), another hook's bytes: stale
        os.chmod(os.path.join(self.r, "pre-commit"), 0o755)
        git(self.r, "config", "core.hooksPath", ".")
        self.assertEqual(self.ex(), [("pre-commit", fail("githooks.pre-commit", "stale")),
                                     ("pre-push", fail("githooks.pre-push", "missing")),
                                     ("core.hooksPath", fail("githooks.hooks-path",
                                                             "core.hooksPath is set (.); unset it to install the hooks"))])
        self.assertEqual(self.ex(hooks=frozenset({"pre-push"}))[1:], [("core.hooksPath", fail(
            "githooks.hooks-path", "core.hooksPath is set (.); unset it to install the hooks"))])

    def test_e4_hooks_dir_below_the_common_dir_of_a_linked_worktree_is_shown_absolute(self):
        self.full()
        main = self.r
        wt = os.path.join(self.tmp, "wt")
        git(main, "worktree", "add", "--detach", wt)
        self.full(root=wt)  # the worktree's own files; its hooks directory is the main repository's
        os.unlink(os.path.join(main, ".git", "hooks", "pre-push"))
        self.assertEqual(self.ex(), [(os.path.join(main, ".git", "hooks", "pre-push"), fail("githooks.pre-push", "missing"))])

    def test_e4_hooks_path_outside_the_repository_is_never_read(self):  # owner Q-RC14-3 (D-1, D-2), Q-RC14-2 (b)
        self.full()
        outside = os.path.join(self.tmp, "outhooks")
        os.mkdir(outside)
        git(self.r, "config", "core.hooksPath", outside)
        self.assertEqual(self.ex(), [])
        self.assertEqual(self.ex(hooks=frozenset(githooks.NAMES)), [])

    def test_e4_framework_path_error_is_the_hooks_dir(self):
        self.full()
        with mock.patch.object(githooks, "framework_dir", return_value="relative/fw"):
            self.assertEqual(self.ex(), [(".git/hooks", fail("githooks.framework",
                                                             "the framework path must be absolute and hold no control character"))])

    def test_e4_extras_exception_is_the_workflow(self):
        self.full()
        with mock.patch.object(doctor, "_hooks_installed", side_effect=RuntimeError("boom")):
            self.assertEqual(self.ex(), [(WF, fail("extras", "cannot be checked: RuntimeError: boom"))])

    def test_e4_manifest_error_is_the_version_of_the_config_and_follows_into_ci_and_blocks(self):
        self.full()
        fw = self.mkfw(None, name="fw2")
        with mock.patch.object(plugin, "framework_dir", return_value=fw):
            want = self.doctor_fails()
            got = self.ex()
            self.assertEqual([p[0] for p in got], [CONFIG, WF, "CLAUDE.md", ".gitignore"])
            self.assertEqual(got[0][1], "FAIL doctor.version: " + want["doctor.version"])
            self.assertEqual([p[1] for p in got[1:]], [fail("ci", "not checked: doctor.version failed"),
                                                       fail("claude-block", "not checked: doctor.version failed"),
                                                       fail("gitignore-block", "not checked: doctor.version failed")])
            self.assertEqual(self.ex(planned={WF: None, "CLAUDE.md": None, ".gitignore": None}), [got[0]])
            self.assertEqual(self.ex(planned={CONFIG: None, WF: None, "CLAUDE.md": None, ".gitignore": None}), [got[0]])

    def test_e4_indexes_objects(self):
        self.full()
        os.symlink(os.path.join(self.tmp), os.path.join(self.r, "decs"))
        self.set_cfg(paths={"decisions": "decs"})
        self.green()
        self.assertEqual([p for p in self.ex() if p[1].startswith("FAIL doctor.indexes")],
                         [("decs", fail("indexes", "decs: is a symlink; register paths must be real directories "
                                                   "(register directory decs)"))])
        self.set_cfg(paths={"plans": "same", "specs": "same"})
        self.green()
        self.assertEqual(self.ex(), [("same", fail("indexes", "cfg: paths.plans and paths.specs must be different directories")),
                                     ("same", fail("generated-tracked", _NOT_CHECKED))])
        self.set_cfg(paths={"decisions": "dec2", "findings": "dec2"})
        self.assertEqual([p for p in self.ex() if p[1].startswith("FAIL doctor.indexes")],
                         [(CONFIG, fail("indexes", "two generated files would share a path (dec2/index.yml, dec2/index.yml, "
                                                   "dec2/in-force.md, docs/strict-delivery/INDEX.md); configure distinct paths"))])

    def test_e4_indexes_object_drops_a_line_number_suffix(self):  # `<path>:<line>: ...` (a program's status.md) is about <path>
        self.full()
        self.write("plan.md", "x\n")
        self.write("12", "x\n")
        for reason, obj in (("plan.md:12: bad row", "plan.md"), ("plan.md:x: bad row", CONFIG), ("plan.md:: bad row", CONFIG),
                            ("12: bad row", "12"), (":12: bad row", CONFIG), ("nothing.md:12: bad row", CONFIG)):
            with self.subTest(reason=reason), mock.patch.object(doctor, "_rendered", side_effect=GateError(reason)):
                self.assertEqual(self.ex(), [(obj, fail("indexes", reason)), (obj, fail("generated-tracked", _NOT_CHECKED))])

    def test_e4_registers_kinds_and_config_ids_are_the_config(self):
        self.full()
        real = doctor.schema.scan_dir

        def scan():
            loaded, problems = real()
            return loaded, list(problems) + [("zzz", "bad schema")]
        with mock.patch.object(doctor.schema, "scan_dir", scan):
            self.assertEqual(self.ex(), [(CONFIG, fail("registers", "bad schema"))])

    def test_e4_registers_check_that_raises(self):
        self.full()
        with mock.patch.object(doctor.gate_schema, "check", side_effect=GateError("no way to read the registers")):
            self.assertEqual(self.ex(), [(CONFIG, fail("registers", "no way to read the registers"))])
        with mock.patch.object(doctor.gate_schema, "check", side_effect=RuntimeError("boom")):
            self.assertEqual(self.ex(), [(CONFIG, fail("registers", "cannot be checked: RuntimeError: boom"))])

    def test_e4_config_refusals_other_than_a_file_error(self):
        self.full()
        with mock.patch.object(doctor.config, "load_read", side_effect=OSError("boom")):
            self.assertEqual(self.ex(), [(CONFIG, fail("input", "OSError: boom"))])
        with mock.patch.object(doctor.config, "load_read", side_effect=ValueError("bad value")):
            self.assertEqual(self.ex(), [(CONFIG, fail("input", "ValueError: bad value"))])

    def test_e4_tracked_error_is_the_config(self):
        self.full()
        with mock.patch.dict(os.environ, {"GIT_INDEX_FILE": ".github"}):
            self.assertEqual(self.ex(), [(CONFIG, fail("generated-tracked",
                                                       "cannot be checked: GIT_INDEX_FILE .github is not a regular file"))])

    def test_e4_registers_one_pair_per_failing_id_with_every_reason(self):
        self.full()
        self.write(DEC, "schema: decision/1\nbad: [\n")
        self.write(".strict-delivery/state/decisions/DEC-20261031-zzzz.yml", "schema: decision/1\nbad: [\n")
        got = self.ex()
        self.assertEqual([p for p in got if "registers" in p[1]],
                         [(DEC, fail("registers", ".strict-delivery/state/decisions/DEC-20261031-k3f9.yml: unterminated flow "
                                                  "sequence (line 2)")),
                          (".strict-delivery/state/decisions/DEC-20261031-zzzz.yml",
                           fail("registers", ".strict-delivery/state/decisions/DEC-20261031-zzzz.yml: unterminated flow "
                                             "sequence (line 2)"))])
        self.assertEqual(self.ex(planned={DEC: None})[0][0], ".strict-delivery/state/decisions/DEC-20261031-zzzz.yml")


# ---------------------------------------------------------------------------------------------------- RO
def _subcommand(argv):
    i = 1
    while i < len(argv) and argv[i].startswith("-"):
        i += 2 if argv[i] in ("-C", "-c") else 1
    return argv[i] if i < len(argv) else None


class TestReadOnly(Ex):
    ALLOWED = {"rev-parse", "ls-files", "log", "ls-tree", "for-each-ref", "cat-file"}

    def guards(self, hits):
        real_open, real_bopen = os.open, builtins.open
        real_run, real_popen = subprocess.run, subprocess.Popen
        write_flags = os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND

        def refuse(what):
            def f(*a, **k):
                hits.append(what)
                raise AssertionError("a write or network call: " + what)
            return f

        def os_open(path, flags, *a, **k):
            if flags & write_flags and path != os.devnull:  # subprocess opens the null device read-write for stdin=DEVNULL
                hits.append("os.open %r %r" % (path, flags))
                raise AssertionError("os.open with a write flag")
            return real_open(path, flags, *a, **k)

        def bopen(file, mode="r", *a, **k):
            if any(c in str(mode) for c in "wax+"):
                hits.append("open %r %r" % (file, mode))
                raise AssertionError("open with a write mode")
            return real_bopen(file, mode, *a, **k)

        def check(argv):
            ok = (type(argv) is list and os.path.basename(argv[0]) == "git" and _subcommand(argv) in self.ALLOWED | {"config"}
                  and (_subcommand(argv) != "config" or "--get" in argv))
            if not ok:
                hits.append("subprocess %r" % (argv,))
                raise AssertionError("a subprocess outside the read-only git subcommands")

        def run(argv, *a, **k):
            check(argv)
            return real_run(argv, *a, **k)

        def popen(argv, *a, **k):
            check(argv)
            return real_popen(argv, *a, **k)
        stack = [mock.patch.object(os, "open", os_open), mock.patch.object(builtins, "open", bopen),
                 mock.patch.object(socket, "socket", refuse("socket.socket")),
                 mock.patch.object(subprocess, "run", run), mock.patch.object(subprocess, "Popen", popen)]
        stack += [mock.patch.object(os, n, refuse("os." + n)) for n in
                  ("mkdir", "makedirs", "rename", "replace", "unlink", "remove", "rmdir", "chmod", "symlink", "utime")]
        return stack

    def messy(self):
        """A repository with a FAIL of most stages."""
        self.full()
        _version(self)
        _hook_stale(self)
        self.write(WF, self.managed_ci(pin="v0.0.9"))
        self.write("CLAUDE.md", self.claude(body="other\n"))
        self.write(DEC, "schema: decision/1\nbad: [\n")
        self.settings(raw="{")

    def test_ro_snapshot_and_guards(self):  # RO (1) and (2); the producer modules are imported by the first call
        self.messy()
        d = os.path.join(self.tmp, "uninit")
        os.mkdir(d)
        git(d, "init")
        cfg = self.config_bytes()
        cases = [(self.r, {}, frozenset({"pre-push"})), (self.r, {"CLAUDE.md": None}, frozenset()),
                 (d, {CONFIG: cfg, "CLAUDE.md": None}, frozenset(githooks.NAMES))]
        for root, planned, hooks in cases:  # pre-import
            doctor.existing(root, planned, hooks)
        for root, planned, hooks in cases:
            before = snap(root)
            index_before = self.index_bytes(root)
            hits: list = []
            with contextlib_stack(self.guards(hits)):
                got = doctor.existing(root, planned, hooks)
            self.assertEqual(hits, [])
            self.assertEqual(snap(root), before)
            self.assertEqual(self.index_bytes(root), index_before)
            self.assertTrue(got or root == d, root)

    @staticmethod
    def index_bytes(root):
        """The bytes of ``.git/index`` (``None`` for a repository that has none yet)."""
        try:
            with open(os.path.join(root, ".git", "index"), "rb") as fh:
                return fh.read()
        except FileNotFoundError:
            return None

    def test_ro_guard_fires_on_a_write(self):  # the guard is armed: a write call is refused and recorded
        hits: list = []
        with contextlib_stack(self.guards(hits)):
            with self.assertRaises(AssertionError):
                os.open(os.path.join(self.tmp, "x"), os.O_WRONLY | os.O_CREAT)
            with self.assertRaises(AssertionError):
                subprocess.run(["git", "push"])
            with self.assertRaises(AssertionError):
                subprocess.run(["git", "config", "user.name", "x"])
            with self.assertRaises(AssertionError):
                socket.socket()
        self.assertEqual(len(hits), 4)
        self.assertFalse(os.path.exists(os.path.join(self.tmp, "x")))


class contextlib_stack:
    def __init__(self, patches):
        self.patches = patches

    def __enter__(self):
        for p in self.patches:
            p.start()
        return self

    def __exit__(self, *exc):
        for p in reversed(self.patches):
            p.stop()
        return False


# ---------------------------------------------------------------------------------------------------- X1, X2
class TestExactTypes(Ex):
    def test_x1_root(self):
        self.full()
        for root in (S(self.r), self.r.encode(), "", "a\x00b", None, 5, [self.r]):
            with self.subTest(root=repr(root)), self.assertRaises(GateError) as cm:
                doctor.existing(root, {}, frozenset())
            self.assertTrue(str(cm.exception).startswith("root: "), str(cm.exception))
        self.assertEqual(self.ex(), [])  # the exact type is accepted

    def test_x1_planned(self):
        self.full()
        bad = [D(), [], None, (), {S("CLAUDE.md"): None}, {b"CLAUDE.md": None}, {"": None}, {"/abs": None}, {"a//b": None},
               {"a/./b": None}, {"a/../b": None}, {"a\x00": None}, {"CLAUDE.md/": None}, {"CLAUDE.md": B(b"x")},
               {"CLAUDE.md": "text"}, {"CLAUDE.md": bytearray(b"x")}, {"CLAUDE.md": 5}]
        for planned in bad:
            with self.subTest(planned=repr(planned)), self.assertRaises(GateError) as cm:
                doctor.existing(self.r, planned, frozenset())
            self.assertTrue(str(cm.exception).startswith("planned: "), str(cm.exception))
        self.assertEqual(self.ex(planned={"CLAUDE.md": None, ".gitignore": b"x", "a/b c": None}), [])

    def test_x1_hooks(self):
        self.full()
        for hooks in (set(), set(githooks.NAMES), F(), F({"pre-commit"}), frozenset({"post-commit"}), frozenset({S("pre-commit")}),
                      frozenset({b"pre-commit"}), frozenset({""}), frozenset({None}), list(githooks.NAMES), None, "pre-commit"):
            with self.subTest(hooks=repr(hooks)), self.assertRaises(GateError) as cm:
                doctor.existing(self.r, {}, hooks)
            self.assertTrue(str(cm.exception).startswith("hooks: "), str(cm.exception))
        self.assertEqual(self.ex(hooks=frozenset({"pre-commit"})), [])
        self.assertEqual(self.ex(hooks=frozenset(githooks.NAMES)), [])

    def test_x2_registers_skip(self):
        self.full()
        read = doctor._lib_read(doctor._Reader(self.r))
        for skip in (set(), [], None, "a", F(), frozenset({S("a")}), frozenset({b"a"}), frozenset({""}), frozenset({"../a"}),
                     frozenset({"a/"}), frozenset({"a\x00"}), frozenset({5})):
            with self.subTest(skip=repr(skip)), self.assertRaises(GateError) as cm:
                doctor._registers(self.r, read, skip)
            self.assertTrue(str(cm.exception).startswith("skip: "), str(cm.exception))
        self.assertEqual(doctor._registers(self.r, read), doctor._pass("registers"))
        self.assertEqual(doctor._registers(self.r, read, frozenset({"a/b"})), doctor._pass("registers"))
        self.write(INDEX_MD, "not an overview\n")
        read = doctor._lib_read(doctor._Reader(self.r))
        self.assertEqual(doctor._registers(self.r, read).reason, "schema.overview." + INDEX_MD)
        self.assertEqual(doctor._registers(self.r, read, frozenset({INDEX_MD})), doctor._pass("registers"))
        self.assertEqual(doctor._registers(self.r, read, frozenset({"x"})).reason, "schema.overview." + INDEX_MD)

    def test_x2_planned_reader(self):
        self.full()
        for root, planned in ((S(self.r), {}), (self.r.encode(), {}), ("", {}), ("a\x00", {}), (None, {}),
                              (self.r, D()), (self.r, []), (self.r, {S("a"): None}), (self.r, {"a/../b": None}),
                              (self.r, {"a": B(b"x")}), (self.r, {"a": "x"})):
            with self.subTest(root=repr(root), planned=repr(planned)), self.assertRaises(GateError):
                doctor._Planned(root, planned)
        rd = doctor._Planned(self.r, {"x/y": b"bytes", "n": None})
        self.assertEqual(rd.bytes("x/y"), b"bytes")
        self.assertEqual(rd.at(os.path.abspath(self.r), "x/y"), b"bytes")
        self.assertIsNone(rd.bytes("n"))  # a None value: the file as it stands (absent)
        self.assertIsNone(rd.bytes("not-planned"))
        self.assertEqual(rd.bytes(CONFIG), self.config_bytes())
        for rel in (S("x/y"), b"x/y", "x/../y", ""):
            with self.assertRaises(GateError):
                rd.bytes(rel)
        rel_root = os.path.relpath(self.r)  # a relative root: both spellings of it are the root
        rd = doctor._Planned(rel_root, {"x/y": b"bytes"})
        self.assertEqual(rd.at(rel_root, "x/y"), b"bytes")
        self.assertEqual(rd.at(os.path.abspath(rel_root), "x/y"), b"bytes")
        rd = doctor._Planned(self.r, {"x/y": b"bytes"})
        with self.assertRaises(GateError):
            rd.at(S(self.r), "x/y")
        with self.assertRaises(GateError):
            rd.at(os.path.join(self.tmp, "elsewhere"), "x/y")


# ---------------------------------------------------------------------------------------------------- H1-H7
def _to_file_in(t, path, rel):
    with open(os.path.join(t.r, "other.txt"), "wb") as fh:
        fh.write(t.saved)
    os.symlink("other.txt" if "/" not in rel else os.path.relpath(os.path.join(t.r, "other.txt"), os.path.dirname(path)), path)


def _to_file_out(t, path, rel):
    out = os.path.join(t.tmp, "outside.txt")
    with open(out, "wb") as fh:
        fh.write(t.saved)
    os.symlink(out, path)


def _to_dir(t, path, rel):
    os.mkdir(path)


def _to_fifo(t, path, rel):
    os.mkfifo(path)


def _to_nonutf8(t, path, rel):
    put(path, b"\xff\xfe\n")


def _to_dangling(t, path, rel):
    os.symlink(os.path.join(t.tmp, "does-not-exist"), path)


# (slot name, object, the ids compared with the production ``_lines``)
HSLOTS = [
    ("config", CONFIG, ("doctor.input", "doctor.version", "doctor.context")),
    ("context", CONTEXT, ("doctor.context",)),
    ("workflow", WF, ("doctor.extras", "doctor.ci")),
    ("claude", "CLAUDE.md", ("doctor.claude-block",)),
    ("gitignore", ".gitignore", ("doctor.gitignore-block",)),
    ("settings", SETTINGS, ("doctor.subagents",)),
    ("hook", ".git/hooks/pre-commit", ("doctor.githooks.pre-commit", "doctor.githooks.pre-push", "doctor.extras")),
]
HSTATES = [("symlink-in", _to_file_in), ("symlink-out", _to_file_out), ("directory", _to_dir), ("fifo", _to_fifo),
           ("non-utf8", _to_nonutf8), ("dangling-symlink", _to_dangling)]
HPARENTS = {"config": ".strict-delivery", "context": ".strict-delivery", "workflow": ".github", "settings": ".claude",
            "hook": ".git/hooks"}
OTHERS = ("doctor.protection", "doctor.python", "doctor.merge-mode", "doctor.registers")


class TestHardening(Ex):
    """H1-H6: every object ``existing`` reads x {link inside, link outside, directory, FIFO, non-UTF-8 content, dangling link} and
    {its parent a symlink}: the verdict is the one ``_lines`` gives (the same ids and reasons), never a hang or an exception."""

    def verdict(self, ids):
        want = {i: r for i, r in self.doctor_fails().items() if i in ids}
        got = {}
        for obj, text in self.ex():
            id_ = text.split(":")[0].split(" ", 1)[1]
            if id_ in ids:
                got[id_] = text.split(": ", 1)[1]
        self.assertEqual(got, want)
        return got

    def cell(self, slot, rel, ids, state, fn):
        self.full()
        path = os.path.join(self.r, rel)
        with open(path, "rb") as fh:
            self.saved = fh.read()
        os.unlink(path)
        fn(self, path, rel)
        got = self.verdict(ids)
        if state not in ("symlink-in", "non-utf8") or slot in ("hook",):
            self.assertTrue(got or state == "symlink-in", (slot, state))
        return got

    def parent_cell(self, slot, rel, ids):
        self.full()
        parent = os.path.join(self.r, HPARENTS[slot])
        os.rename(parent, parent + "_real")
        os.symlink(os.path.basename(parent) + "_real", parent)
        return self.verdict(ids)


def _h_cell(slot, rel, ids, state, fn):
    def test(self):
        self.cell(slot, rel, ids, state, fn)
    return test


def _h_parent(slot, rel, ids):
    def test(self):
        self.parent_cell(slot, rel, ids)
    return test


for _slot, _rel, _ids in HSLOTS:
    for _state, _fn in HSTATES:
        setattr(TestHardening, "test_h_%s_%s" % (_slot, _state.replace("-", "_")), _h_cell(_slot, _rel, _ids, _state, _fn))
    if _slot in HPARENTS:
        setattr(TestHardening, "test_h_%s_parent_symlink" % _slot, _h_parent(_slot, _rel, _ids))


# ---------------------------------------------------------------------------------------------------- A: the object of a doctor.indexes FAIL
# F-20261214-a5ja. The rule is c33 item 2 (the `indexes` row): the head of the GateError before ": " when it is a repo path;
# `cfg: paths.<k> ...` -> cfg["paths"][k]; otherwise the config. Member (a): a configured path that itself holds ": " is named whole
# (the longest such path the head starts with), whatever follows it (`/...`, `:<digits>`, `: `). Member (b), the head that names no
# path on disk (absent, or reached through a symlinked or non-directory parent), as ruled by the controller (config 43, run 44):
# the head is the object when it equals a configured path or lies below one (exact str equality, or `head.startswith(path + "/")`:
# no case fold, no normpath); every other head that names no existing path (a record id, prose, a reason with no `: `) is the config.
_IDX_SEED = 20261215
_IDX_KINDS = ("exact", "case-changed", "basename-only", "prefix", "extra-leading-directory", "trailing-slash", "line-suffix",
              "line-suffix-U+0661", "descendant")
_IDX_STATES = ("present", "absent", "below-a-symlink")
_IDX_COLON = {k: "%s: dir/%s: leaf" % (k, k) for k in config.DEFAULTS["paths"]}  # every configured path holds ": " and a "/"
_IDX_FORMS = (("plain", config.DEFAULTS["paths"]), ("colon", _IDX_COLON))  # (form, the configured paths of the repository)


def _idx_on_config(named, paths):
    """The ruling of member (b), written from the plan text and the two Decisions (never read from doctor): ``named`` is a configured
    path (exact string equality) or lies below one (``startswith(path + "/")``; no case fold, no normpath)."""
    return named is not None and any(named == v or named.startswith(v + "/") for v in paths.values())


def _idx_cells(paths, rng):
    """The full product key x kind of one form: ``[(key, kind, head, suffix, message, named)]``. The reason of a cell is
    ``head + suffix + ": " + message``; ``named`` is the path the reason names, written by hand per kind from the rule above (never
    read from doctor; ``None``: no normalised path): a configured path (or a descendant of it, or it with an ASCII ``:<digits>``
    suffix) names itself; the same with a Unicode digit suffix names the suffixed name (the suffix is not cut); a head with a
    trailing ``/`` is no normalised path; every other head is the text before its first ": " (a normalised relative path). The
    object is ``named`` when that path exists or is a configured path or lies below one (``_idx_on_config``), else the config."""
    cells = []
    for key in sorted(paths):
        p = paths[key]
        by_kind = {
            "exact": (p, "", p),
            "case-changed": (p.upper(), "", p.upper().split(": ", 1)[0]),
            "basename-only": (p.split("/")[-1], "", p.split("/")[-1].split(": ", 1)[0]),
            "prefix": (p[:-1], "", p[:-1].split(": ", 1)[0]),
            "extra-leading-directory": ("x/" + p, "", ("x/" + p).split(": ", 1)[0]),
            "trailing-slash": (p + "/", "", None),
            "line-suffix": (p, ":" + rng.choice(("1", "12", "007", "4096")), p),
            "line-suffix-U+0661": (p, ":١", p + ":١"),
            "descendant": (p + "/child.md", "", p + "/child.md"),
        }
        assert set(by_kind) == set(_IDX_KINDS)
        for kind in _IDX_KINDS:
            head, suffix, named = by_kind[kind]
            cells.append((key, kind, head, suffix, rng.choice(("is a symlink", "bad row", "x", "missing: y")), named))
    return cells


class TestIndexObject(Ex):
    """Rows A-a1..A-a3, A-b1..A-b3, A-c, A-G, A-PV of FR1-c child 2b-1 (the object ``existing`` pairs with a ``doctor.indexes``
    FAIL). A-cfg: ``test_e4_indexes_objects`` (the ``cfg: paths.plans and paths.specs`` reason names ``same``) and the
    ``cfg: paths.`` cell of the generated test below."""

    def pairs(self, reason, root=None):
        """``[(object, text)]`` of the indexes and generated-tracked pairs ``existing`` gives for a refusal of ``index.render``."""
        with mock.patch.object(doctor, "_rendered", side_effect=GateError(reason)):
            return [p for p in self.ex(root=root) if p[1].startswith(("FAIL doctor.indexes", "FAIL doctor.generated-tracked"))]

    def only(self, obj, reason, root=None):
        self.assertEqual(self.pairs(reason, root), [(obj, fail("indexes", reason)), (obj, fail("generated-tracked", _NOT_CHECKED))])

    def test_index_object_configured_path_with_colon_space(self):  # A-a1, A-a2, A-a3: the production refusal, not a mock
        for with_a in (False, True):
            with self.subTest(directory_a_present=with_a):
                self.full()
                os.symlink(tempfile.mkdtemp(dir=self.tmp), os.path.join(self.r, "a: b"))  # the register directory is a link
                if with_a:
                    os.mkdir(os.path.join(self.r, "a"))
                self.set_cfg(paths={"decisions": "a: b"})
                self.green()
                want = [("a: b", fail("indexes", "a: b: is a symlink; register paths must be real directories (register directory a: b)")),
                        ("a: b", fail("generated-tracked", _NOT_CHECKED))]
                got = [p for p in self.ex() if p[1].startswith(("FAIL doctor.indexes", "FAIL doctor.generated-tracked"))]
                self.assertEqual(got, want)
                self.only("a: b", "a: b:12: bad row")  # A-a3: a line suffix after the configured path
                self.only("a: b", "a: b: bad row")

    def rows(self, rows):
        for obj, reason in rows:
            with self.subTest(reason=reason):
                self.only(obj, reason)

    def test_index_object_head_absent_or_below_a_link(self):  # B1-B12 (c33 :102 as narrowed; A-b1..A-b3, A-c), one sandbox per group
        rev = "docs/strict-delivery/reviews"  # paths.reviews: no stage of doctor reads it
        dec = ".strict-delivery/state/decisions"  # paths.decisions, below paths.state
        self.full()
        self.assertFalse(os.path.lexists(os.path.join(self.r, rev)))
        self.write("f", "x\n")
        self.write("plan.md", "x\n")
        self.rows((
            (rev, rev + ": bad row"),  # B1: a configured path, absent
            (rev, rev + ":12: bad row"),  # B8: with an ASCII line suffix (cut)
            (rev, rev + ":007: bad row"),
            (rev + "/DEC-x.yml", rev + "/DEC-x.yml: bad row"),  # B2: below a configured path, absent
            (rev + "/a/b.yml", rev + "/a/b.yml:7: bad row"),
            (dec + "/x/y.yml", dec + "/x/y.yml: bad row"),  # B10: below the inner of two nested configured paths
            (".strict-delivery/state/zzz/y.yml", ".strict-delivery/state/zzz/y.yml: bad row"),  # below the outer one only
            (rev + "/" + os.fsdecode(b"x\xff.yml"), rev + "/" + os.fsdecode(b"x\xff.yml") + ": bad row"),  # B12: a non-UTF-8 name, absent
            (CONFIG, "DEC-20261031-x: duplicate id"),  # B5: a record id, prose, a reason with no ": "; no configured path
            (CONFIG, "cfg: bad row"),
            (CONFIG, "schema: bad row"),
            (CONFIG, "two generated files would share a path (dec2/index.yml, dec3/index.yml); configure distinct paths"),
            (CONFIG, "docs/x/y.md: bad row"),  # absent, no configured path above it (A-b1)
            (CONFIG, "docs/x/y.md:7: bad row"),
            (CONFIG, rev.upper() + ": bad row"),  # B6: a case-changed spelling is no configured path (exact comparison)
            (CONFIG, rev.upper() + "/x.md: bad row"),
            (CONFIG, rev + "X: bad row"),  # B7: a string prefix, not a path prefix
            (CONFIG, rev + "X/y: bad row"),
            ("plan.md", "plan.md:12: bad row"),  # exists: the existing rule
            ("f", "f: bad row"),
            (CONFIG, "f/x: bad row"),  # below a regular file that is no configured path
        ))
        for reason in (": bad row", ".: bad row", "..: bad row", "../x: bad row", "a/./b: bad row", "a//b: bad row", "a/../b: bad row",
                       "/abs: bad row", "a\x00b: bad row", "plan.md/: bad row", ":12: bad row", "nothing",  # B9 (A-c): no normalised path
                       rev + "/: bad row", rev + "/../x: bad row", rev + "//x: bad row", rev + "/./x: bad row", "/" + rev + ": bad row",
                       rev + "/a\x00b: bad row"):
            with self.subTest(reason=reason):
                got = self.pairs(reason)
                self.assertEqual([o for o, _ in got], [CONFIG, CONFIG], got)
        # B3: the head is reached through a symlinked parent (the link dangling, or pointing outside the root)
        self.full()
        playbooks, receipts = ".strict-delivery/playbooks", ".strict-delivery/receipts"
        for rel in (playbooks, receipts):
            self.assertFalse(os.path.lexists(os.path.join(self.r, rel)))
        os.symlink(os.path.join(tempfile.mkdtemp(dir=self.tmp), "gone"), os.path.join(self.r, playbooks))  # dangling
        os.symlink(tempfile.mkdtemp(dir=self.tmp), os.path.join(self.r, receipts))  # a directory outside the root
        self.rows((
            (playbooks, playbooks + ": bad row"),
            (playbooks + "/x.md", playbooks + "/x.md: bad row"),
            (playbooks + "/a/b.md", playbooks + "/a/b.md:3: bad row"),
            (receipts, receipts + ": bad row"),
            (receipts + "/x.md", receipts + "/x.md: bad row"),
            (receipts + "/a/b.md", receipts + "/a/b.md: bad row"),
            (CONFIG, ".strict-delivery/other/x.md: bad row"),  # a link that is no configured path above it changes nothing
        ))
        # B4 (a non-directory parent) and B11 (a FIFO, a directory)
        self.full()
        arch = "docs/strict-delivery/architecture.md"  # paths.architecture, a regular file
        self.write(arch, "x\n")
        os.makedirs(os.path.join(self.r, rev, "sub"))
        os.mkfifo(os.path.join(self.r, rev, "ff"))
        self.rows((
            (arch + "/x.md", arch + "/x.md: bad row"),  # B4
            (arch + "/x/y.md", arch + "/x/y.md: bad row"),
            (arch, arch + ": bad row"),
            (rev + "/ff", rev + "/ff: bad row"),  # B11
            (rev + "/sub", rev + "/sub: bad row"),
            (rev, rev + ": bad row"),
            (rev + "/ff/x.md", rev + "/ff/x.md: bad row"),  # below a FIFO: absent, below a configured path
        ))

    def test_index_object_generated(self):  # A-G, A-PV, A-cfg (the cfg: paths.<k> cell): the lookup product, seeded
        rng = random.Random(_IDX_SEED)
        count, dropped = 0, {}
        # Each real `existing` call costs about 0.5 s (36 git runs in the registers and hooks stages); the product is a few hundred
        # cells, so the stages this test does not examine (registers, hooks) are patched out and every written object is planned:
        # the call is `existing` itself, through its own indexes stage and object attribution.
        planned = {CONTEXT: None, WF: None, "CLAUDE.md": None, ".gitignore": None, SETTINGS: None}
        with mock.patch.object(doctor, "_register_fails", return_value={}), \
                mock.patch.object(doctor, "_hooks_found", return_value=(None, False)):
            for form, paths in _IDX_FORMS:
                cells = _idx_cells(paths, rng)
                roots = {}
                for state in _IDX_STATES:  # one repository per file-system state: every head of the form is built in it once
                    self.full()
                    if form == "colon":
                        self.set_cfg(paths=paths)
                        self.green()
                    roots[state] = self.r
                usable = {}
                for state in _IDX_STATES:  # shallow names first: a link made for a parent never hides a name made before it
                    for cell in sorted(cells, key=lambda c: (self.name_of(c).count("/"), self.name_of(c))):
                        usable[(state, cell[0], cell[1])] = self.build_state(roots[state], state, cell, dropped)
                for state in _IDX_STATES:
                    for key, kind, head, suffix, msg, named in cells:
                        if usable[(state, key, kind)]:
                            count += 1
                            # present and below-a-symlink (the name is made through the link): the existing path; absent: a configured
                            # path or a descendant of one is itself the object (member (b)), every other head is the config
                            want = named if named is not None and (state != "absent" or _idx_on_config(named, paths)) else CONFIG
                            reason = head + suffix + ": " + msg
                            with self.subTest(form=form, state=state, key=key, kind=kind):
                                with mock.patch.object(doctor, "_rendered", side_effect=GateError(reason)):
                                    got = [p for p in self.ex(planned=planned, root=roots[state])
                                           if p[1].startswith(("FAIL doctor.indexes", "FAIL doctor.generated-tracked"))]
                                self.assertEqual(got, [(want, fail("indexes", reason)), (want, fail("generated-tracked", _NOT_CHECKED))])
                for key in sorted(paths):  # A-cfg: `cfg: paths.<k> ...` is the configured value of <k>
                    count += 1
                    with self.subTest(form=form, cfg_key=key):
                        got = self.pairs("cfg: paths.%s resolves outside the repository" % key, root=roots["absent"])
                        self.assertEqual([o for o, _ in got], [paths[key], paths[key]], got)
        sys.stderr.write("test_index_object_generated: seed=%d cells=%d dropped=%s\n"
                         % (_IDX_SEED, count, sorted((k, len(v)) for k, v in dropped.items())))
        self.assertGreater(count, 9 * len(config.DEFAULTS["paths"]) * 2 * 2)  # at least the absent and present states of every cell

    @staticmethod
    def name_of(cell):
        """The repository path a cell's object names (what the file-system state is built for)."""
        return cell[5] if cell[5] is not None else cell[2].rstrip("/")

    def build_state(self, root, state, cell, dropped):
        """Builds the object a cell names in the file-system ``state`` below ``root``. False (and the cell named in ``dropped``
        under its reason) when this file system cannot build it: ``below-a-symlink`` needs a parent that is no config holder."""
        name = self.name_of(cell)
        if state == "absent":
            if os.path.lexists(os.path.join(root, name)):  # the fixture holds the context file (and a name that folds onto it on macOS)
                dropped.setdefault("the fixture holds it", []).append((cell[0], cell[1]))
                return False
            return True
        parent = name.rsplit("/", 1)[0] if "/" in name else ""
        if state == "below-a-symlink" and (parent == "" or parent.lower() == ".strict-delivery"):
            dropped.setdefault("no link-able parent", []).append((cell[0], cell[1]))  # no parent, or the holder of the config
            return False
        try:
            if state == "present":
                if not os.path.lexists(os.path.join(root, name)):  # else the fixture holds it already (the context file)
                    os.makedirs(os.path.join(root, name))
                return True
            link = os.path.join(root, parent)
            if not os.path.lexists(link):
                os.makedirs(os.path.dirname(link), exist_ok=True)
                os.symlink(tempfile.mkdtemp(dir=self.tmp), link)
            os.makedirs(os.path.join(root, name), exist_ok=True)
        except (NotADirectoryError, FileExistsError):  # a regular file (the context file) holds a parent of the descendant cell
            dropped.setdefault("a regular file holds the parent", []).append((cell[0], cell[1]))
            return False
        parts = name.split("/")
        if not any(os.path.islink(os.path.join(root, *parts[:i])) for i in range(1, len(parts))):
            dropped.setdefault("a real directory holds the parent", []).append((cell[0], cell[1]))
            return False
        return True


class TestHardeningLayout(Ex):
    def test_h_two_configured_paths_equal_or_nested_and_outside_the_root(self):  # H5, H7
        self.full()
        self.set_cfg(paths={"plans": "docs/p", "specs": "docs/p/s"})
        self.green()
        self.assertEqual(self.ex(), [])  # nested: doctor accepts it
        self.set_cfg(paths={"context": "../c.yml"})
        self.assertEqual(self.ex(), [(CONFIG, fail("input", ".strict-delivery/config.yml: paths.context: must be a non-empty "
                                                            "normalised repo-relative path of printable characters"))])
        self.set_cfg(paths={"decisions": ".strict-delivery"})  # a register directory that holds the config: doctor's verdict
        self.green()
        want = {i for i in self.doctor_fails() if i not in OTHERS}
        self.assertEqual({t.split(":")[0].split(" ", 1)[1] for _, t in self.ex() if "doctor.registers" not in t}, want)

    def test_h_non_utf8_names(self):  # H6: record files whose names hold control and bidi characters (valid UTF-8 everywhere)
        self.full()
        folder = os.path.join(os.fsencode(self.r), b".strict-delivery/state/decisions")
        os.makedirs(folder, exist_ok=True)
        for name in (b"DEC-new\nline.yml", b"DEC-tab\there.yml", "DEC-é‮.yml".encode("utf-8")):
            with open(os.path.join(folder, name), "wb") as fh:
                fh.write(b"x: 1\n")
        got = self.ex()
        self.assertTrue(got, got)
        self.assertEqual(sorted({t.split(":")[0] for _, t in got}), ["FAIL doctor.generated-tracked", "FAIL doctor.indexes",
                                                                     "FAIL doctor.registers"])
        shown = {o for o, _ in got}
        self.assertIn(".strict-delivery/state/decisions/DEC-new\nline.yml", shown)
        self.assertEqual(self.ex(), got)  # the same verdict twice

    def test_h_invalid_utf8_name_is_its_own_object(self):  # H6: a file name that is not UTF-8 text (bytes \xff)
        self.full()
        folder = os.path.join(os.fsencode(self.r), b".strict-delivery/state/decisions")
        os.makedirs(folder, exist_ok=True)
        try:
            with open(os.path.join(folder, b"DEC-\xff.yml"), "wb") as fh:
                fh.write(b"x: 1\n")
        except OSError as e:
            if e.errno != errno.EILSEQ:
                raise
            self.skipTest("EILSEQ: this file system refuses a file name that is not UTF-8 (macOS); Linux CI runs the cell")
        own = ".strict-delivery/state/decisions/" + os.fsdecode(b"DEC-\xff.yml")
        got = self.ex()
        self.assertIn("FAIL doctor.registers", [t.split(":")[0] for o, t in got if o == own], got)  # the pair of its own object
        self.assertEqual(self.ex(), got)  # the same verdict twice


# H4, the moment W: the object is swapped for a symlink after its check, before the descriptor walk opens it. One cell per object
# `existing` reads from disk: (slot, repository-relative path, the final name the walk opens, prepare, the pairs `existing`
# returns, written by hand from doctor's texts). Each cell also compares the ids with the lines `doctor.check` gives for the same state.
_SW_HANDOFF = b"---\nschema: handoff/1\nplan: p\nblock: 2a\n---\nbody\n"
_SW_SYMLINK = ": is a symlink"
SWAPS = [
    ("config", CONFIG, "config.yml", None, [(CONFIG, fail("input", CONFIG + _SW_SYMLINK))]),
    ("context", CONTEXT, "context.yml", None, [(CONTEXT, fail("context", CONTEXT + _SW_SYMLINK)),
                                               (CONTEXT, fail("registers", CONTEXT + _SW_SYMLINK))]),
    ("workflow", WF, "strict-delivery.yml", None, [(WF, fail("extras", WF + _SW_SYMLINK))]),
    ("claude", "CLAUDE.md", "CLAUDE.md", None, [("CLAUDE.md", fail("claude-block", "CLAUDE.md" + _SW_SYMLINK))]),
    ("gitignore", ".gitignore", ".gitignore", None, [(".gitignore", fail("gitignore-block", ".gitignore" + _SW_SYMLINK))]),
    ("settings", SETTINGS, "settings.json", None, [(SETTINGS, fail("subagents", SETTINGS + _SW_SYMLINK))]),
    ("hook", ".git/hooks/pre-commit", "pre-commit", None, [(".git/hooks/pre-commit", fail("githooks.pre-commit", "foreign"))]),
    ("record", HANDOFF, "handoff.md", _SW_HANDOFF,
     [(HANDOFF, fail("indexes", HANDOFF + ": cannot be read as a UTF-8 regular file (is a symlink)")),
      (HANDOFF, fail("generated-tracked", _NOT_CHECKED))]),
]
_SW_ALIKE = ("registers", "generated-tracked")  # ids whose reason is the gate's own wording, not the one doctor.check prints
# F-20261213-4bst: the framework manifest `existing` reads at its version stage (doctor.py `rd.manifest(fw)`, memoised: its later read
# for the CI line is the same read) lives in the framework directory, not the repository, and is read by name, not through a
# descriptor walk; a symlink there is followed on purpose (FS6), so the swapped-in object is a FIFO, as in
# tests/test_doctor_bytes.py M3. doctor.check prints the same version line and the same "not checked" lines.
_SW_VERSION = "not checked: doctor.version failed"
SWAPS.append(("manifest", ".claude-plugin/plugin.json", "plugin.json", None,
              [(CONFIG, fail("version", ".claude-plugin/plugin.json: is not a regular file")), (WF, fail("ci", _SW_VERSION)),
               ("CLAUDE.md", fail("claude-block", _SW_VERSION)), (".gitignore", fail("gitignore-block", _SW_VERSION))],
              "framework"))


def _swap_cell(rel, leaf, record, want, framework=False):
    def test(self):
        self.full()
        path = os.path.join(self.fw if framework else self.r, rel)
        if record is not None:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            put(path, record)
        self.assertEqual(self.ex(), [])  # the state before the swap is green
        with open(path, "rb") as fh:
            saved = fh.read()
        outside = os.path.join(self.tmp, "outside.txt")  # the link leads to the very bytes the file held: a read through it would pass
        put(outside, saved)
        real, done = os.open, []

        def swap(name, flags, *a, **k):
            if framework and name == path and k.get("dir_fd") is None and not done:  # the manifest is opened by its full path
                done.append(1)
                os.rename(path, path + ".aside")
                os.mkfifo(path)
                try:
                    return real(name, flags, *a, **k)
                finally:  # only this one open meets the FIFO
                    os.unlink(path)
                    os.rename(path + ".aside", path)
            if not framework and name == leaf and k.get("dir_fd") is not None and not done:
                done.append(1)
                os.rename(path, path + ".aside")
                os.symlink(outside, path)
                try:
                    return real(name, flags, *a, **k)
                finally:  # only this one open meets the link: every check made by path (a hook's lstat) sees the file again
                    os.unlink(path)
                    os.rename(path + ".aside", path)
            return real(name, flags, *a, **k)
        with mock.patch.object(os, "open", swap):
            self.assertEqual(self.ex(), want)
        self.assertEqual(done, [1])  # the swap happened between the check and the open
        done.clear()
        with mock.patch.object(os, "open", swap):
            theirs = self.doctor_fails()
        self.assertEqual(done, [1])
        for _obj, text in want:
            id_ = text.split(":")[0].split(" ", 1)[1]
            if id_.split(".", 1)[1] not in _SW_ALIKE:
                self.assertEqual(theirs.get(id_), text.split(": ", 1)[1], id_)  # doctor's own line for the same state
    return test


for _slot, _rel, _leaf, _record, _want, *_framework in SWAPS:
    setattr(TestHardeningLayout, "test_h_swap_after_the_check_%s" % _slot, _swap_cell(_rel, _leaf, _record, _want, bool(_framework)))


# ---------------------------------------------------------------------------------------------------- P1 (K2)
class TestParity(Ex):
    """P1: ``_lines`` (doctor's own output) is byte-for-byte what f3090ca printed when ``_dir_safe`` raises after the shims are
    known to be installed: the extras line, then the githooks stage with its own line (the plan: "`_lines` (doctor's own output)
    stays byte-identical on every existing doctor test"; C33 item 2: the extractions are "called by both `_lines` and `existing`,
    with text unchanged"). The two expected lines are written by hand from the message texts of ``_extras`` and ``_guarded``."""

    def test_p1_dir_safe_raising_after_installed_is_known_prints_extras_then_githooks(self):
        self.full()
        with mock.patch.object(doctor, "_dir_safe", side_effect=RuntimeError("boom")):
            code, out, _err = self.run_doctor()
        got = [ln for ln in out.splitlines() if ln.startswith(("FAIL doctor.extras", "FAIL doctor.githooks"))]
        self.assertEqual(got, [fail("extras", "cannot be checked: RuntimeError: boom"),
                               fail("githooks", "cannot be checked: RuntimeError: boom")])
        self.assertEqual(code, 1)

    def test_p1_existing_keeps_its_one_extras_pair_for_that_raise(self):  # `existing`'s own documented behaviour, unchanged
        self.full()
        with mock.patch.object(doctor, "_dir_safe", side_effect=RuntimeError("boom")):
            self.assertEqual(self.ex(), [(WF, fail("extras", "cannot be checked: RuntimeError: boom"))])


# ---------------------------------------------------------------------------------------------------- PC1
class TestPC1(Ex):
    """PC1: numbers of 4300 and 4301 digits in a record and in the settings env, a code point of another Unicode category, and
    no ``except*``: one verdict on both interpreters (the expected values are literals, so the run on each decides)."""

    def test_pc1_digits_in_settings_env(self):
        self.full()
        for digits in (4300, 4301):
            with self.subTest(digits=digits):
                self.settings(raw='{"env": {"%s": %s}}' % (DEPTH, "1" * digits))  # a JSON number, not the text Claude Code reads
                self.assertEqual(self.ex(), [(SETTINGS, fail("subagents", ".claude/settings.json: %s=a value that is not a string "
                                                                          "must be a decimal integer of at least 1" % DEPTH))])
                for text, shown in (("1" * digits, "1" * 64), ("0" + "1" * digits, "0" + "1" * 63)):  # shown cut at 64 characters
                    self.settings(raw='{"env": {"%s": "%s"}}' % (DEPTH, text))
                    self.assertEqual(self.ex(), [(SETTINGS, fail("subagents", ".claude/settings.json: %s=%s... must be a decimal "
                                                                              "integer of at least 1" % (DEPTH, shown)))])

    def test_pc1_digits_in_a_record(self):
        self.full()
        for digits in (4300, 4301):
            with self.subTest(digits=digits):
                self.write(DEC, "schema: decision/1\nnumber: %s\n" % ("1" * digits))
                got = self.ex()
                why = DEC + ": integer too large (line 2)"  # the one reason on 3.9 and 3.13 (the number is never turned into an int)
                self.assertEqual(got, [(DEC, fail("registers", why)), (DEC, fail("indexes", why)),
                                       (DEC, fail("generated-tracked", _NOT_CHECKED))])
                self.assertEqual(got, self.ex())

    def test_pc1_code_point_of_another_unicode_version_in_a_record_name(self):
        self.full()
        name = ".strict-delivery/state/decisions/DEC-20261031-\U0001FAE0.yml"  # unassigned in Unicode 13 (3.9), a symbol in 15 (3.13)
        self.write(name, "schema: decision/1\n")
        why = "schema: expected decision/2, got decision/1; run /strict-delivery:upgrade"  # the record's own schema tag, whatever the name
        self.assertEqual(self.ex(), [(name, fail("registers", why)), (name, fail("indexes", name + ": " + why)),
                                     (name, fail("generated-tracked", _NOT_CHECKED))])

    def test_pc1_no_except_star_in_existing(self):
        import ast
        with open(doctor.__file__, encoding="utf-8") as fh:
            tree = ast.parse(fh.read())
        self.assertFalse([n for n in ast.walk(tree) if type(n).__name__ == "TryStar"])


if __name__ == "__main__":
    unittest.main()
