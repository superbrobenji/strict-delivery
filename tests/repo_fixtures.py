"""Synthetic fixture repositories for the init end-to-end tests (Task 4e.3; Task 6R.1 reads this module and changes nothing).

Every builder takes ``root`` of exactly type ``str`` (anything else, a ``str`` subclass included, is a ``TypeError`` before
anything is written) and writes synthetic ASCII files only. The expected proposals of ``LAYOUTS`` are literals written
from the source table of the plan (Task C1.2, P:7639-7669, and Task C1.1, P:7541 and P:7565): this module never imports the
detection library, so a test that compares ``init questions --json`` with a literal compares two independent sources.

Proposal shape. Each layout builder returns ``{slot: (command, source)}`` in the order ``init questions --json`` prints the
proposals (source order, then slot order). The shape of the plan (P:5021) is a mapping from a slot to its command and
its source; a test turns the printed list of ``{"slot", "command", "source"}`` objects into it. Slots a layout does not
propose are absent (``test_one`` is never proposed: owner DC-2).
"""
import copy
import os
import tempfile

from gates.lib import config, yamlsub
from tests import helpers

SPEC_SOURCE = "docs/superpowers/specs/a.md"
PLAN_SOURCE = "docs/superpowers/plans/x/p.md"
SPEC_TARGET = "docs/strict-delivery/specs/a.md"
PLAN_TARGET = "docs/strict-delivery/plans/x/p.md"
README = "README.md"

NODE_PACKAGE_JSON = """{
  "name": "fixture-node",
  "version": "0.0.0",
  "scripts": {
    "test": "true",
    "lint": "true",
    "build": "true"
  }
}
"""

RUST_CARGO_TOML = """[package]
name = "fixture-rust"
version = "0.0.0"
edition = "2021"
"""

GO_MOD = """module example.invalid/fixture

go 1.21
"""

# Line 5 holds [tool.pytest.ini_options] and line 8 holds [tool.ruff]: the literals of python() name them.
PYTHON_PYPROJECT = """[project]
name = "fixture-python"
version = "0.0.0"

[tool.pytest.ini_options]
addopts = "-q"

[tool.ruff]
line-length = 100
"""

# Line 1 holds test: and line 4 holds build: (one TAB before each recipe).
C_MAKE_MAKEFILE = "test:\n\t@echo test\n\nbuild:\n\t@echo build\n"

MONOREPO_PACKAGE_JSON = """{
  "name": "fixture-a",
  "version": "0.0.0",
  "scripts": {
    "test": "true"
  }
}
"""

MONOREPO_CARGO_TOML = """[package]
name = "fixture-b"
version = "0.0.0"
edition = "2021"
"""


def _need_root(root):
    if type(root) is not str:
        raise TypeError("root must be exactly a str, not %s" % type(root).__name__)


def _write(root, rel, text):
    """Write ``text`` at ``rel`` below ``root``; ``ascii`` makes a non-ASCII character an error here, not in a fixture."""
    path = os.path.join(root, *rel.split("/"))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="ascii", newline="\n") as fh:
        fh.write(text)


def node(root):
    _need_root(root)
    _write(root, "package.json", NODE_PACKAGE_JSON)
    return {"test": ("npm run test", "package.json scripts.test"),
            "lint": ("npm run lint", "package.json scripts.lint"),
            "build": ("npm run build", "package.json scripts.build")}


def rust(root):
    _need_root(root)
    _write(root, "Cargo.toml", RUST_CARGO_TOML)
    return {"test": ("cargo test", "Cargo.toml"), "build": ("cargo build", "Cargo.toml")}


def go(root):
    _need_root(root)
    _write(root, "go.mod", GO_MOD)
    return {"test": ("go test ./...", "go.mod"), "build": ("go build ./...", "go.mod")}


def python(root):
    _need_root(root)
    _write(root, "pyproject.toml", PYTHON_PYPROJECT)
    return {"test": ("python3 -m pytest", "pyproject.toml:5 tool.pytest.ini_options"),
            "lint": ("ruff check .", "pyproject.toml:8 tool.ruff")}


def c_make(root):
    _need_root(root)
    _write(root, "Makefile", C_MAKE_MAKEFILE)
    return {"test": ("make test", "Makefile:1 test"), "build": ("make build", "Makefile:4 build")}


def empty(root):
    _need_root(root)
    return {}


def monorepo(root):
    """Only sub-directory manifests: detection reads the top level only, so nothing is proposed (owner DC-3)."""
    _need_root(root)
    _write(root, "packages/a/package.json", MONOREPO_PACKAGE_JSON)
    _write(root, "packages/b/Cargo.toml", MONOREPO_CARGO_TOML)
    return {}


LAYOUTS = {"node": node, "rust": rust, "go": go, "python": python, "c_make": c_make, "empty": empty,
           "monorepo": monorepo}


def fresh_repo(root):
    """``root`` (an empty directory) as a git repository on ``main`` with one commit and no framework files.

    ``helpers.make_repo`` commits ``.strict-delivery/config.yml``, so ``init`` reads its repository as initialised: it
    then requires every answer to equal that config and offers no migration (init.py: ``_validated``, ``_build``). The
    end-to-end flow starts from the state a real adopter has, so the config and the context file are removed again and
    that removal is committed. Returns ``root``.

    This function creates a repository, so it runs only inside a ``helpers.GitIsolatedTestCase`` (the isolated HOME and
    ``GIT_CONFIG_*`` of the fixture git configuration), or inside a ``helpers.cached_history`` build that such a test
    runs. The isolation scan of ``tests/test_fixture_git_isolation.py`` (F-20261216-wx5j) finds the creation here and
    accepts it at its call site in ``FreshRepoCase.fresh`` below, a ``GitIsolatedTestCase``; a test class that needs a
    fresh repository derives from ``FreshRepoCase``."""
    _need_root(root)
    helpers.make_repo(root)
    helpers.git(root, "rm", "-r", "-q", "--", ".strict-delivery")
    helpers.commit_all(root, "fixture: no framework files")
    return root


class FreshRepoCase(helpers.GitIsolatedTestCase):
    """Base class of the tests that build fixture repositories: ``new_dir`` is a new directory under the test's sandbox
    (``self.tmp``), ``fresh`` a ``fresh_repo`` in one. The class has no test of its own."""

    def new_dir(self):
        return tempfile.mkdtemp(dir=self.tmp)

    def fresh(self):
        return fresh_repo(self.new_dir())


def superpowers(root):
    """Two tracked superpowers documents and a README that names both, committed once. ``root`` is a repository
    (``fresh_repo``). Returns the paths, the targets of the migration and the sha of the commit that added the files."""
    _need_root(root)
    _write(root, SPEC_SOURCE, "# Fixture spec\n\nA design document the migration moves.\n")
    _write(root, PLAN_SOURCE, "# Fixture plan\n\nA plan the migration moves.\n")
    _write(root, README, "# Fixture\n\n- spec: %s\n- plan: %s\n" % (SPEC_SOURCE, PLAN_SOURCE))
    sha = helpers.commit_all(root, "add superpowers documents")
    return {"spec": SPEC_SOURCE, "plan": PLAN_SOURCE, "readme": README, "sha": sha,
            "spec_target": SPEC_TARGET, "plan_target": PLAN_TARGET}


def colliding(root):
    """``superpowers(root)`` plus a tracked file already at the spec's target, so the migration must refuse. The result
    adds ``existing`` (that path) and ``existing_sha`` (the commit that added it)."""
    info = superpowers(root)
    _write(root, SPEC_TARGET, "# Existing spec\n\nAlready here; the migration must not overwrite it.\n")
    info["existing"] = SPEC_TARGET
    info["existing_sha"] = helpers.commit_all(root, "add a document at the migration target")
    return info


def answers(proposals, migrate=False):
    """The init answers of Task 4e.3 (P:5036-5042) for ``proposals`` (``{slot: (command, source)}``): every proposal
    accepted plus ``test_one``, profile ``standard`` (strict would run ``commands.test`` at every commit and the fixtures'
    commands are not runnable here), the default model tiers, git hooks on, CI off, merge mode host, base protection off,
    no subagent limits, base branch main. ``migrate=True`` adds ``migrate: true``; the default adds no ``migrate`` key
    (a caller that answers ``migrate: false`` sets that key on the result itself)."""
    if type(proposals) is not dict:
        raise TypeError("proposals must be exactly a dict, not %s" % type(proposals).__name__)
    if type(migrate) is not bool:
        raise TypeError("migrate must be exactly a bool, not %s" % type(migrate).__name__)
    commands = {slot: command for slot, (command, _source) in proposals.items()}
    commands["test_one"] = "true {id}"
    out = {"schema": "init-answers/1", "profile": "standard",
           "models": {"tiers": copy.deepcopy(config.DEFAULTS["models"]["tiers"])},
           "commands": commands, "git_hooks": True, "ci": False, "merge_mode": "host", "protect_base": False,
           "subagents": {}, "base_branch": "main"}
    if migrate:
        out["migrate"] = True
    return out


def answers_text(data):
    """The text of an answers file for ``data``. The YAML subset cannot write an empty mapping, so an empty mapping is
    written as a key with no value, which ``init`` reads as an empty mapping (init.py: ``load_answers``)."""
    if type(data) is not dict:
        raise TypeError("data must be exactly a dict, not %s" % type(data).__name__)
    empties = [key for key, value in data.items() if type(value) is dict and not value]
    rest = {key: value for key, value in data.items() if key not in empties}
    return yamlsub.emit(rest) + "".join("%s:\n" % key for key in empties)
