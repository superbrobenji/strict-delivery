"""Init end to end on fixture repositories (Task 4e.3; plan P:5008-5076; spec section 14 "Init end-to-end").

CI-only: this module is named ``test_init*`` and is never run locally; the draft CI run is its evidence. Every failure
names the layout (or the violation), the step and the output of the step.

The flow of one layout: a fresh repository, the layout's builder, ``init questions --json``, an answers file, ``init
apply``, a real ``git commit`` through the installed shim, ``doctor``, ``run_all``. The repository starts without
framework files (``repo_fixtures.fresh_repo``): ``helpers.make_repo`` commits a config, which makes ``init`` read the
repository as initialised (it then requires every answer to equal that config and offers no migration).
"""
import ast
import contextlib
import hashlib
import inspect
import io
import json
import os
import shutil
import stat
import subprocess
import tempfile
import unittest

from gates import run_all
from gates.lib import detect, managed, plugin
from gates.tools import decisions_cli, doctor, index, init
from tests import helpers, hookrun, repo_fixtures
from tests.helpers import git

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LAYOUT_NAMES = ("node", "rust", "go", "python", "c_make", "empty", "monorepo")
STEPS = ("init apply", "git commit through the installed shim", "doctor", "run_all")
GREEN_KEY = ("init-e2e", "green", "node")
DECISIONS_DIR = ".strict-delivery/state/decisions"
GENERATED_INDEX = "docs/strict-delivery/INDEX.md"
AGENT = {"agent_id": "a1", "agent_type": "implementer"}
GIT_DIR_NAME = ".git"
GIT_INDEX_NAME = "index"
# Every public function of tests/repo_fixtures.py, each with a test of its exact-type rule (stream-common :63): the roots
# of the builders in test_builders_exact_str_root, the other two in test_answers_exact_types and
# test_answers_text_exact_types. A new public function fails test_public_functions_are_all_pinned until it has a row.
ANSWER_FUNCTIONS = ("answers", "answers_text")
PUBLIC_FUNCTIONS = LAYOUT_NAMES + ("fresh_repo", "superpowers", "colliding") + ANSWER_FUNCTIONS


class Str(str):
    pass


class DictSub(dict):
    pass


class BoolLike(object):
    """Truthy, and equal to True, but not a bool (``bool`` cannot be subclassed)."""

    def __bool__(self):
        return True

    def __eq__(self, other):
        return other is True

    __hash__ = None


def call(main, argv):
    """``(exit code, stdout and stderr)`` of ``main(argv)`` run in this process."""
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(argv)
    return code, out.getvalue() + err.getvalue()


def commit(root, message):
    """``(exit code, output)`` of a real ``git commit``: the installed pre-commit shim runs, nothing is skipped."""
    env = dict(os.environ)
    env.update(helpers._IDENTITY)
    env["LC_ALL"] = "C"
    p = subprocess.run(["git", "-C", root, "commit", "-q", "-m", message], env=env, stdin=subprocess.DEVNULL,
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, check=False)
    return p.returncode, p.stdout.decode("utf-8", "replace")


def proposals_of(root):
    """``(list of (slot, (command, source)), the whole questions object)`` of ``init questions --json``."""
    code, out = call(init.main, ["questions", "--json", "--root", root])
    if code != 0:
        raise AssertionError("init questions --json exited %d:\n%s" % (code, out))
    data = json.loads(out)
    return [(p["slot"], (p["command"], p["source"])) for p in data["proposals"]], data


def add_and_commit(root, message):
    git(root, "add", "-A")
    return commit(root, message)


def flow(root, answers_file):
    """Run apply, commit, doctor and run_all in order; the list of ``(step, exit code, output)`` stops at the first
    step that does not exit 0. The step names are ``STEPS``."""
    results = []
    steps = (("init apply", lambda: call(init.main, ["apply", "--root", root, "--answers", answers_file])),
             ("git commit through the installed shim", lambda: add_and_commit(root, "adopt strict-delivery")),
             ("doctor", lambda: call(doctor.main, ["--root", root])),
             ("run_all", lambda: call(run_all.main, ["--root", root])))
    for step, run in steps:
        code, out = run()
        results.append((step, code, out))
        if code != 0:
            break
    return results


def report(results):
    return "\n".join("step %s: exit %d\n%s" % (step, code, out.rstrip()) for step, code, out in results)


def green_build(dest):
    """The green node fixture: ``dest`` after init apply and the first commit (the build of ``cached_history``)."""
    repo_fixtures.fresh_repo(dest)
    expected = repo_fixtures.LAYOUTS["node"](dest)
    with tempfile.TemporaryDirectory() as d:
        path = os.path.join(d, "answers.yml")
        with open(path, "w", encoding="ascii") as fh:
            fh.write(repo_fixtures.answers_text(repo_fixtures.answers(expected)))
        results = flow(dest, path)
    if [code for _step, code, _out in results] != [0] * len(STEPS):
        raise AssertionError("the green node fixture is not green:\n" + report(results))
    return {}


def porcelain(root):
    return git(root, "status", "--porcelain", "--untracked-files=all")


def tree_hash(root):
    """A hash of every directory and file below ``root`` (name, mode, bytes), the git directory included (a hook, a
    config or a ref written there changes it; F-20261216-fzpk). One path is left out: the index file of the git directory
    (``GIT_DIR_NAME``/``GIT_INDEX_NAME``). A plain ``git status`` rewrites it to refresh its stat cache without any
    write by the command under test (measured: a plain status of a stat-dirty repository changes that file and no other
    file under the git directory; ``rev-parse`` and ``ls-files -s`` change none, and neither does a status with optional
    locks off, which is how ``helpers.git`` runs git). Its content is hashed instead, as the text of ``git ls-files -s`` (modes, blob ids, stages,
    paths; no stat data), so a staged or unstaged-from-index change still moves the hash."""
    digest = hashlib.sha256()
    skipped = os.path.join(root, GIT_DIR_NAME, GIT_INDEX_NAME)
    for base, dirs, files in os.walk(root):
        dirs.sort()
        for name in dirs + sorted(files):
            path = os.path.join(base, name)
            if path == skipped:
                continue
            mode = os.lstat(path).st_mode
            digest.update(("%s\0%o\0" % (os.path.relpath(path, root), mode)).encode("utf-8"))
            if stat.S_ISLNK(mode):
                digest.update(os.readlink(path).encode("utf-8"))
            elif stat.S_ISREG(mode):
                with open(path, "rb") as fh:
                    digest.update(fh.read())
            digest.update(b"\0")
    digest.update(("staged\0" + git(root, "ls-files", "-s")).encode("utf-8", "surrogateescape"))
    return digest.hexdigest()


def checkout_hashes(top):
    """``{path: sha256}`` of every file git tracks in ``top`` (the checkout) and of every untracked file that is not
    ignored (``ls-files --others --exclude-standard``), read without writing anything (F-20261216-fzpk). A path that is
    not a regular file or a link (a tracked file deleted, a directory) maps to ``-``."""
    out = {}
    for flags in ((), ("--others", "--exclude-standard")):
        for rel in git(top, "ls-files", "-z", *flags).split("\0"):
            if rel == "":
                continue
            path = os.path.join(top, rel)
            if os.path.islink(path):
                out[rel] = hashlib.sha256(os.readlink(path).encode("utf-8", "surrogateescape")).hexdigest()
            elif os.path.isfile(path):
                with open(path, "rb") as fh:
                    out[rel] = hashlib.sha256(fh.read()).hexdigest()
            else:
                out[rel] = "-"
    return out


class InitE2ETest(repo_fixtures.FreshRepoCase):
    # new_dir and fresh come from FreshRepoCase: its fresh_repo call is the one creation the isolation scan accepts
    # (F-20261216-wx5j); this module creates a repository nowhere else (helpers.cached_history in green_copy is a
    # creation inside this class, which is a GitIsolatedTestCase)
    def answers_file(self, data):
        path = os.path.join(self.new_dir(), "answers.yml")
        with open(path, "w", encoding="ascii") as fh:
            fh.write(repo_fixtures.answers_text(data))
        return path

    def green_copy(self):
        """A fresh copy of the green node fixture, in a directory of this test."""
        dest, _facts = helpers.cached_history(GREEN_KEY, self.new_dir(), green_build)
        return dest

    def assert_flow_green(self, label, results):
        self.assertEqual([(step, code) for step, code, _out in results], [(step, 0) for step in STEPS],
                         "%s:\n%s" % (label, report(results)))

    def read(self, root, rel):
        with open(os.path.join(root, *rel.split("/")), encoding="utf-8") as fh:
            return fh.read()

    def ask(self, root):
        """The id of a new open decision, made through ``decisions ask``."""
        code, out = call(decisions_cli.main, [
            "ask", "--class", "scope", "--question", "Keep the fixture rule?", "--option", "yes::none",
            "--option", "no::rework", "--recommend", "yes", "--effect", "one-off", "--by", "e2e", "--root", root])
        self.assertEqual(code, 0, "decisions ask exited %d:\n%s" % (code, out))
        return out.strip().splitlines()[-1]

    def hook(self, root, **fields):
        """The PreToolUse hook (``python3 -m gates hook PreToolUse``) answering ``fields`` for the repository ``root``."""
        env = {"CLAUDE_PLUGIN_DATA": self.new_dir(), "PATH": os.environ["PATH"], "HOME": os.environ["HOME"],
               "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.environ["GIT_CONFIG_GLOBAL"]}
        return hookrun.run_hook("PreToolUse", hookrun.payload("PreToolUse", root, **fields), env, hookrun.FW, timeout=300)

    # ---- B1-B7: the proposals of each layout ----
    def test_layouts_are_exactly_the_seven(self):
        self.assertEqual(tuple(repo_fixtures.LAYOUTS), LAYOUT_NAMES)
        for name, build in repo_fixtures.LAYOUTS.items():
            with self.subTest(layout=name):
                root = self.new_dir()
                expected = build(root)
                self.assertIs(type(expected), dict)
                for slot, (command, source) in expected.items():
                    self.assertIn(slot, detect.SLOTS)
                    self.assertNotEqual(slot, "test_one")  # detection never proposes it (owner DC-2)
                    self.assertIn(source.split(" ")[0].split(":")[0], detect.SOURCES)
                    self.assertTrue(command)
        with open(repo_fixtures.__file__, encoding="ascii") as fh:  # the literals are written, never computed by detect
            tree = ast.parse(fh.read())
        imported = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imported.update(a.name for a in node.names)
            elif isinstance(node, ast.ImportFrom):
                imported.add(node.module or "")
                imported.update(a.name for a in node.names)
        self.assertFalse([n for n in imported if "detect" in n], sorted(imported))

    def test_layout_proposals_match_table(self):
        for name in LAYOUT_NAMES:
            with self.subTest(layout=name):
                root = self.fresh()
                expected = repo_fixtures.LAYOUTS[name](root)
                got, data = proposals_of(root)
                self.assertEqual(got, list(expected.items()), "layout %s: init questions --json" % name)
                self.assertEqual(data["problems"], [], "layout %s: problems" % name)
                self.assertTrue(data["ask_test_one"], "layout %s" % name)

    # ---- B8-B14, B24: init, a commit through the shim, doctor and run_all, on each layout ----
    def test_layout_init_doctor_run_all_green(self):
        version = plugin.version(plugin.framework_dir())
        for name in LAYOUT_NAMES:
            with self.subTest(layout=name):
                root = self.fresh()
                expected = repo_fixtures.LAYOUTS[name](root)
                results = flow(root, self.answers_file(repo_fixtures.answers(expected)))
                self.assert_flow_green("layout %s" % name, results)
                # B24: the shim runs the python3 found on PATH (the interpreter of the CI cell)
                shim = self.read(root, GIT_DIR_NAME + "/hooks/pre-commit")
                self.assertTrue(shim.startswith("#!/bin/sh\n"), shim)
                self.assertIn("exec python3 -m gates githook pre-commit", shim)
                # the managed blocks init wrote: what the run_all.version line of Rq-4-3 will read
                block = managed.find_block(self.read(root, "CLAUDE.md"), managed.HTML)
                self.assertIsNotNone(block, "layout %s: CLAUDE.md holds no managed block" % name)
                self.assertEqual(block.version, version, "layout %s: CLAUDE.md block version" % name)
                self.assertIsNotNone(managed.find_block(self.read(root, ".gitignore"), managed.HASH),
                                     "layout %s: .gitignore holds no managed block" % name)

    # ---- B15-B19: seeded violations, each on a fresh copy of the green node fixture ----
    def seed_open_ref(self, root):
        # gates/gate_decisions.py:94-96: an unanswered id found in a tracked file under decisions.scan (docs/**)
        rid = self.ask(root)
        os.makedirs(os.path.join(root, "docs"), exist_ok=True)
        with open(os.path.join(root, "docs", "ref.md"), "w", encoding="ascii") as fh:
            fh.write("Pending: %s\n" % rid)
        git(root, "add", "--", "docs/ref.md")
        code, out = call(run_all.main, ["--root", root])
        return code, out, ["FAIL decisions.open-ref.docs/ref.md:1: docs/ref.md:1 references unanswered %s; "
                           "the human answers it first" % rid]

    def seed_duplicate_id(self, root):
        # gates/lib/store.py:236-239 (the duplicate.<id> pair), printed as decisions.store.<suffix> by
        # gates/gate_decisions.py:194 and :104-106
        rid = self.ask(root)
        record = os.path.join(root, DECISIONS_DIR, rid + ".yml")
        shutil.copyfile(record, os.path.join(root, DECISIONS_DIR, "copy-of-" + rid + ".yml"))
        code, out = call(run_all.main, ["--root", root])
        return code, out, ["FAIL decisions.store.duplicate.%s: id %s appears in 2 files: " % (rid, rid)]

    def seed_base_deleted(self, root):
        # gates/lib/store.py:318-320: a record at the merge base with the base branch is missing from the tree;
        # printed as decisions.base.<suffix> by gates/gate_decisions.py:195 and :104-106
        rid = self.ask(root)
        git(root, "add", "-A")
        code, out = commit(root, "record a decision")
        self.assertEqual(code, 0, "committing the decision record exited %d:\n%s" % (code, out))
        git(root, "checkout", "-q", "-b", "feat")
        rel = "%s/%s.yml" % (DECISIONS_DIR, rid)
        git(root, "rm", "-q", "--", rel)
        code, out = call(run_all.main, ["--root", root])
        return code, out, ["FAIL decisions.base.deleted.%s: %s exists on main; "
                           "records on the base branch are never deleted" % (rid, rel)]

    def seed_generated_tracked(self, root):
        # gates/tools/doctor.py:712-714 (the FAIL), with the doctor. prefix from doctor.py:287-288
        code, out = call(index.main, ["--root", root])
        self.assertEqual(code, 0, "index exited %d:\n%s" % (code, out))
        git(root, "add", "-f", "--", GENERATED_INDEX)
        code, out = call(doctor.main, ["--root", root])
        return code, out, ["FAIL doctor.generated-tracked: %s" % GENERATED_INDEX]

    # Ruling (4e), plan P:4151, quoted with the section sign spelled out: "Controller ruling: the seeded violations of
    # spec section 14 that need block 3's hook (an agent's `--no-verify`, an agent-run `decisions decide`, a bad dispatch
    # through PreToolUse Agent) join Task 4e.3 only if block 3's hook entry is on `main` when 4e.3 starts. Otherwise block
    # 6's profile end-to-end tests add them (cross-block note). The gate-only violations always land in 4e.3."
    # The hook entry is on main at 5ade9ef4 (gates/__main__.py registers "hook"; gates/hook.py exists), so the three
    # hook cases are here. Each is the production call `python3 -m gates hook PreToolUse` (tests/hookrun.py).
    def seed_hook_no_verify(self, root):
        # gates/lib/bashpolicy.py:256-258, reached by gates/hooks/pre_bash.py:284
        r = self.hook(root, tool_input={"command": "git commit --no-verify -m x", "description": "d"}, **AGENT)
        return r.returncode, r.stderr, [
            "FAIL hook.bash.bypass.no-verify: --no-verify and its abbreviations are refused; "
            "the human can run the command with the ! prefix"]

    def seed_hook_decide(self, root):
        # gates/lib/bashpolicy.py:269-272: an agent id and `decisions decide` in the command text
        command = "python3 -m gates decisions decide DEC-20260101-aaaa --answer yes"
        main_session = self.hook(root, tool_input={"command": command, "description": "d"})
        self.assertEqual(main_session.returncode, 0,
                         "the main session may run the command:\n%s%s" % (main_session.stdout, main_session.stderr))
        r = self.hook(root, tool_input={"command": command, "description": "d"}, **AGENT)
        return r.returncode, r.stderr, ["FAIL hook.bash.decide: decisions decide and withdraw come only from the human"]

    def seed_hook_dispatch(self, root):
        # gates/gate_dispatch.py:264 (dispatch.fork), printed through gates/hooks/pre_agent.py:228 and :237
        r = self.hook(root, tool_name="Agent",
                      tool_input={"description": "d", "prompt": "do the work", "subagent_type": "fork"})
        return r.returncode, r.stderr, ["FAIL dispatch.fork: subagent_type is fork"]

    def test_seeded_violation_turns_red(self):
        cases = (("open-ref", self.seed_open_ref, True), ("duplicate-id", self.seed_duplicate_id, True),
                 ("base-branch-record-deleted", self.seed_base_deleted, True),
                 ("generated-index-tracked", self.seed_generated_tracked, True),
                 ("hook: --no-verify", self.seed_hook_no_verify, False),
                 ("hook: decisions decide by an agent", self.seed_hook_decide, False),
                 ("hook: bad dispatch", self.seed_hook_dispatch, False))
        for name, seed, gate in cases:
            with self.subTest(violation=name):
                root = self.green_copy()
                if gate:  # the copy is green before it is seeded: the red below is the seed's
                    code, out = call(doctor.main if name == "generated-index-tracked" else run_all.main, ["--root", root])
                    self.assertEqual(code, 0, "%s: the unseeded copy is not green:\n%s" % (name, out))
                code, text, wants = seed(root)
                self.assertNotEqual(code, 0, "%s: exit %d, output:\n%s" % (name, code, text))
                lines = text.splitlines()
                for want in wants:
                    self.assertTrue(any(line.startswith(want) for line in lines),
                                    "%s: no line starts with:\n%s\noutput:\n%s" % (name, want, text))

    # ---- B20-B22: the migration fixtures ----
    def test_superpowers_migration_end_to_end(self):
        root = self.fresh()
        info = repo_fixtures.superpowers(root)
        code, out = call(init.main, ["apply", "--root", root, "--answers",
                                     self.answers_file(repo_fixtures.answers({}, migrate=True))])
        self.assertEqual(code, 0, "init apply exited %d:\n%s" % (code, out))
        for rel in (info["spec_target"], info["plan_target"]):
            self.assertTrue(os.path.isfile(os.path.join(root, *rel.split("/"))), "%s is missing:\n%s" % (rel, out))
        for rel in (info["spec"], info["plan"]):
            self.assertFalse(os.path.lexists(os.path.join(root, *rel.split("/"))), "%s is still there:\n%s" % (rel, out))
        readme = self.read(root, info["readme"])
        self.assertIn("docs/strict-delivery/specs/a.md", readme)
        self.assertIn("docs/strict-delivery/plans/x/p.md", readme)
        self.assertNotIn("docs/superpowers", readme)
        git(root, "add", "-A")
        code, out = commit(root, "adopt strict-delivery and move the documents")
        self.assertEqual(code, 0, "git commit exited %d:\n%s" % (code, out))
        for rel in (info["spec_target"], info["plan_target"]):
            history = git(root, "log", "--follow", "--format=%H", "--", rel).splitlines()
            self.assertIn(info["sha"], history, "git log --follow %s does not reach the original commit:\n%s" % (rel, history))

    def test_superpowers_no_migration(self):
        root = self.fresh()
        info = repo_fixtures.superpowers(root)
        before = {rel: self.read(root, rel) for rel in (info["spec"], info["plan"], info["readme"])}
        data = repo_fixtures.answers({})
        data["migrate"] = False
        code, out = call(init.main, ["apply", "--root", root, "--answers", self.answers_file(data)])
        self.assertEqual(code, 0, "init apply exited %d:\n%s" % (code, out))
        self.assertEqual({rel: self.read(root, rel) for rel in before}, before)
        for rel in (info["spec_target"], info["plan_target"]):
            self.assertFalse(os.path.lexists(os.path.join(root, *rel.split("/"))), "%s exists:\n%s" % (rel, out))
        lines = porcelain(root).splitlines()
        self.assertTrue(lines and all(line.startswith("?? ") for line in lines),
                        "a tracked file changed or moved:\n%s" % "\n".join(lines))

    def test_collision_writes_nothing(self):
        root = self.fresh()
        info = repo_fixtures.colliding(root)
        answers = self.answers_file(repo_fixtures.answers({}, migrate=True))
        before = (porcelain(root), tree_hash(root), git(root, "rev-parse", "HEAD"))
        code, out = call(init.main, ["apply", "--root", root, "--answers", answers])
        self.assertEqual(code, 1, "init apply exited %d:\n%s" % (code, out))
        self.assertIn("FAIL init.conflict: %s: exists" % info["existing"], out.splitlines(), out)
        self.assertEqual((porcelain(root), tree_hash(root), git(root, "rev-parse", "HEAD")), before, out)
        self.assertEqual(porcelain(root), "")

    # ---- B23: isolation ----
    def test_fixture_runs_stay_in_temp(self):
        before = checkout_hashes(REPO)
        root = self.fresh()
        expected = repo_fixtures.LAYOUTS["node"](root)
        results = flow(root, self.answers_file(repo_fixtures.answers(expected)))
        self.assert_flow_green("layout node", results)
        top = os.path.realpath(self.tmp)
        for path in (root, os.environ["HOME"], os.environ["GIT_CONFIG_GLOBAL"]):
            self.assertTrue(os.path.realpath(path).startswith(top + os.sep), path)
        self.assertEqual(os.environ["GIT_CONFIG_NOSYSTEM"], "1")
        self.assertFalse(os.path.realpath(root).startswith(os.path.realpath(REPO) + os.sep), root)
        self.assertEqual(checkout_hashes(REPO), before)

    def test_checkout_hashes_see_untracked_and_changed_files(self):
        """X7 (F-20261216-fzpk): a new untracked file of a checkout, and a changed tracked file, change the result. The
        checkout of this repository is never written: the checks run on a fixture repository."""
        root = self.fresh()
        self.assertEqual(checkout_hashes(root), {})
        with open(os.path.join(root, "new.txt"), "w", encoding="ascii") as fh:
            fh.write("untracked\n")
        untracked = checkout_hashes(root)
        self.assertEqual(sorted(untracked), ["new.txt"])
        helpers.commit_all(root, "track new.txt")
        tracked = checkout_hashes(root)
        self.assertEqual(tracked, untracked)  # the same bytes are the same hash, tracked or not
        with open(os.path.join(root, "new.txt"), "w", encoding="ascii") as fh:
            fh.write("changed\n")
        self.assertNotEqual(checkout_hashes(root), tracked)
        with open(os.path.join(root, ".gitignore"), "w", encoding="ascii") as fh:
            fh.write("ignored.txt\n")
        before = checkout_hashes(root)
        with open(os.path.join(root, "ignored.txt"), "w", encoding="ascii") as fh:
            fh.write("ignored\n")
        self.assertEqual(checkout_hashes(root), before)  # an ignored file is not part of the state

    def test_tree_hash_covers_the_git_directory_but_not_the_stat_cache(self):
        """X6 (F-20261216-fzpk): a file written under the git directory changes the hash; so does a change of what the index
        holds; the stat cache refresh of a plain ``git status`` does not (and it really happens in this test)."""
        root = self.fresh()
        with open(os.path.join(root, "a.txt"), "w", encoding="ascii") as fh:
            fh.write("a\n")
        helpers.commit_all(root, "add a.txt")
        before = tree_hash(root)
        hooks = os.path.join(root, GIT_DIR_NAME, "hooks")
        os.makedirs(hooks, exist_ok=True)
        with open(os.path.join(hooks, "pre-commit"), "w", encoding="ascii") as fh:
            fh.write("#!/bin/sh\nexit 0\n")
        hooked = tree_hash(root)
        self.assertNotEqual(hooked, before, "a hook written under the git directory is not seen")
        os.remove(os.path.join(hooks, "pre-commit"))
        before = tree_hash(root)  # the hooks directory may be new, so the hash of the cleaned tree is the new baseline
        # the stat cache: a tracked file made stat-dirty with equal bytes, then a plain status (the sandbox sets no
        # option that stops git from rewriting its index file, as the production tools' own reads do)
        os.utime(os.path.join(root, "a.txt"), (1, 1))
        index_file = os.path.join(root, GIT_DIR_NAME, GIT_INDEX_NAME)
        with open(index_file, "rb") as fh:
            index_before = fh.read()
        subprocess.run(["git", "-C", root, "status", "--porcelain"], env=dict(os.environ), stdin=subprocess.DEVNULL,
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, check=True)
        with open(index_file, "rb") as fh:
            self.assertNotEqual(fh.read(), index_before, "the plain status did not refresh the stat cache")
        self.assertEqual(tree_hash(root), before)
        # what the index holds: dropping a path from the index writes no object and leaves the work tree as it is, so only
        # the text of ``ls-files -s`` in the hash can see it
        git(root, "rm", "--cached", "-q", "--", "a.txt")
        self.assertNotEqual(tree_hash(root), before, "a change of what the index holds is not seen")

    # ---- B25-B27: the shared PC1 rows ----
    def test_pc1_numeric_script_text(self):
        root = self.fresh()
        for limit in helpers.INT_LIMITS:
            for digits in (4300, 4301):
                run = "9" * digits
                for kind, body, want in (
                        ("text", '{"scripts": {"test": "%s"}}' % run, [("test", ("npm run test", "package.json scripts.test"))]),
                        ("number", '{"scripts": {"test": %s}}' % run, [])):
                    with self.subTest(int_limit=limit, digits=digits, kind=kind):
                        with open(os.path.join(root, "package.json"), "w", encoding="ascii") as fh:
                            fh.write(body)
                        with helpers.int_limit(limit):
                            got, data = proposals_of(root)
                        self.assertEqual(got, want)
                        self.assertEqual(data["problems"], [])

    def test_pc1_fixtures_ascii(self):
        for path in (repo_fixtures.__file__, os.path.abspath(__file__)):
            with open(path, "rb") as fh:
                data = fh.read()
            data.decode("ascii")  # a UnicodeDecodeError names the byte offset
        for name, build in repo_fixtures.LAYOUTS.items():
            root = self.new_dir()
            build(root)
            for base, _dirs, files in os.walk(root):
                for fname in files:
                    with self.subTest(layout=name, file=fname):
                        with open(os.path.join(base, fname), "rb") as fh:
                            fh.read().decode("ascii")

    def test_pc1_no_exception_group_e2e(self):
        needles = ("Exception" + "Group", "except" + "*")
        try_star = getattr(ast, "TryStar", None)
        for path in (repo_fixtures.__file__, os.path.abspath(__file__)):
            with self.subTest(module=os.path.basename(path)):
                with open(path, encoding="ascii") as fh:
                    text = fh.read()
                for needle in needles:
                    self.assertNotIn(needle, text)
                if try_star is not None:
                    self.assertFalse([n for n in ast.walk(ast.parse(text)) if isinstance(n, try_star)])

    # ---- B28: exact-type roots ----
    def public_functions(self):
        """The names of the functions repo_fixtures defines and does not start with an underscore (a generated list)."""
        return sorted(name for name, obj in vars(repo_fixtures).items()
                      if inspect.isfunction(obj) and obj.__module__ == repo_fixtures.__name__ and not name.startswith("_"))

    def test_public_functions_are_all_pinned(self):
        """X5 (F-20261216-sr76): every public function of repo_fixtures has an exact-type row; a new one fails here."""
        self.assertEqual(self.public_functions(), sorted(PUBLIC_FUNCTIONS))

    def test_builders_exact_str_root(self):
        builders = [(name, getattr(repo_fixtures, name)) for name in self.public_functions() if name not in ANSWER_FUNCTIONS]
        self.assertEqual(sorted(name for name, _build in builders),
                         sorted(list(repo_fixtures.LAYOUTS) + ["superpowers", "colliding", "fresh_repo"]))
        for name, build in builders:
            for kind in ("bytes", "str subclass", "None", "int", "list"):
                with self.subTest(builder=name, root=kind):
                    d = self.new_dir()
                    bad = {"bytes": d.encode("utf-8"), "str subclass": Str(d), "None": None, "int": 1, "list": [d]}[kind]
                    with self.assertRaises(TypeError):
                        build(bad)
                    self.assertEqual(os.listdir(d), [])

    def test_answers_exact_types(self):
        """X2, X3 (F-20261216-sr76): ``answers`` refuses a ``proposals`` that is not exactly a dict (the guard on
        repo_fixtures.py ``type(proposals) is not dict``) and a ``migrate`` that is not exactly a bool (``type(migrate)
        is not bool``), each with a TypeError, a subclass and an unrelated type alike."""
        self.assertEqual(repo_fixtures.answers({})["schema"], "init-answers/1")  # the valid call passes both guards
        self.assertEqual(repo_fixtures.answers({}, migrate=True)["migrate"], True)
        for kind, bad in (("dict subclass", DictSub()), ("list", []), ("None", None), ("tuple", ())):
            with self.subTest(proposals=kind), self.assertRaises(TypeError):
                repo_fixtures.answers(bad)
        for kind, bad in (("int 1", 1), ("int 0", 0), ("None", None), ("str", "True"), ("bool-like object", BoolLike())):
            with self.subTest(migrate=kind), self.assertRaises(TypeError):
                repo_fixtures.answers({}, migrate=bad)

    def test_answers_text_exact_types(self):
        """X4 (F-20261216-sr76): ``answers_text`` refuses a ``data`` that is not exactly a dict (``type(data) is not
        dict``), with a TypeError, a subclass and an unrelated type alike."""
        self.assertIn("schema:", repo_fixtures.answers_text({"schema": "init-answers/1"}))  # the valid call passes
        for kind, bad in (("dict subclass", DictSub(schema="init-answers/1")), ("str", "schema: init-answers/1"),
                          ("list", []), ("None", None)):
            with self.subTest(data=kind), self.assertRaises(TypeError):
                repo_fixtures.answers_text(bad)


if __name__ == "__main__":
    unittest.main()
