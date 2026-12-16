"""Tool ``init``: ``python3 -m gates.tools.init <questions|plan|apply> --root R [--answers F] [--json]`` (Task 4d.1).

``questions`` prints what the owner is asked; ``plan`` shows every write as a diff and writes nothing; ``apply`` re-plans
and writes config, directories, blocks, CI, settings, hooks, in that order. Any conflict writes nothing. Nothing here
runs ``git add``, ``git commit`` or ``git push``. After its writes, moves and host calls ``apply`` prints the git status
and then doctor's lines (F-B4p-16). Standard library only; Python 3.9 or newer.

Exit codes: 0 success, 1 a conflict or a refusal (``FAIL <id>: <reason>`` on stdout) or, for ``apply``, a ``FAIL`` line of
doctor's, 2 a usage error (stderr).
"""
from __future__ import annotations

import copy
import difflib
import errno
import json
import os
import re
import shlex
import stat
import sys
from dataclasses import dataclass, field
from typing import Optional

from gates.lib import (config, context, detect, dispatch, docmove, gitinfo, host, managed, migrations, plugin, print_table,
                       profiles, schema, templates, yamlsub)
from gates.lib.result import GateError, GitNotFound, _GateParser, run_check, safe_text
from gates.tools import doctor, githooks

PRODUCES = ("claude-block", "gitignore-block")
USAGE = "usage: python3 -m gates init <questions|plan|apply> --root R [--answers F] [--json]\n"
DOCTOR_NOTE = "files were written; the failures below describe the tree as written\n"  # CD23, plan :4787
SETTINGS = ".claude/settings.json"
CI_PATH = ".github/workflows/strict-delivery.yml"
CONTEXT_TEMPLATE = "context.yml"  # templates/context.yml (Amendment C, plan :5102, owner answer Q-RC13-1)
STATE_KEYS = ("decisions", "findings", "claims", "plan_state", "programs", "playbooks")
SLOTS = detect.SLOTS
TIERS = ("tier1", "tier2", "tier3", "tier4")
ENV_NAMES = (("depth", dispatch.ENV_DEPTH), ("concurrent", dispatch.ENV_CONCURRENT))
_BRANCH = re.compile(r"[A-Za-z0-9][A-Za-z0-9._/-]*", re.ASCII)
_HEX_RUN = re.compile(r"[0-9a-fA-F]{41}", re.ASCII)
_ANSWERS_SCHEMA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "schemas",
                               "init-answers.yml")
_STATUS_ARGS = ["status", "--porcelain=v1", "--untracked-files=all", "--ignored=no", "--no-renames",
                "--ignore-submodules=none"]


class InitError(GateError):
    """A refusal with the id of the ``FAIL`` line it prints."""

    def __init__(self, ident: str, reason: str, parts: Optional[list] = None) -> None:
        super().__init__(reason)
        self.ident = ident
        self.reason = reason
        self.parts = list(parts) if parts is not None else [reason]  # one FAIL line each, escaped once when printed


def _input(reason: object) -> InitError:
    return InitError("init.input", str(reason))


@dataclass(frozen=True)
class InitPlan:
    writes: list
    conflicts: list
    settings: Optional[tuple]
    moves: list
    host_calls: list
    notes: list
    host_error: Optional[str] = None  # Q12: a ``HostError`` of the reads; ``plan`` and ``apply`` print it as FAIL


@dataclass
class _Extra:
    """What ``plan_init`` keeps beside the six public fields."""
    config_path: Optional[str] = None
    dirs: list = field(default_factory=list)
    hooks: list = field(default_factory=list)
    hooks_dir: Optional[str] = None
    hooks_refused: bool = False  # ``_plan_hooks`` already refused the hooks directory (a conflict line of its own)
    hook_names: list = field(default_factory=list)  # every hook init plans or keeps there: missing, stale, ok
    labelled: list = field(default_factory=list)  # F-20261213-7aw3: the object (as ``_shown`` gives it) a ``_plan_hooks`` line names by a label (the line itself is left out when an earlier line names the object: F-20261213-usck; a later step's line for it is left out too: F-20261215-yevn)
    context_path: Optional[str] = None
    diffs: list = field(default_factory=list)  # (path, old, new)
    actions: list = field(default_factory=list)  # (path, new) from managed.plan
    rewrite_diffs: list = field(default_factory=list)  # (old path, new path, old text, new text) of the migration
    cfg: Optional[dict] = None
    migrate: bool = False  # the migration runs: ``migrate`` answered true on an uninitialised repository


# ---------------------------------------------------------------------------------------------------- the root
def _check_root(root: object) -> str:
    """The real path of ``root`` when it is the top level of a repository outside the framework; else ``init.input``."""
    if type(root) is not str:
        raise _input("root: must be a str")
    try:
        real = os.path.realpath(root)
        fw = os.path.realpath(plugin.framework_dir())
    except ValueError:
        raise _input("%s: unusable path" % root) from None
    if real == fw or real.startswith(fw.rstrip(os.sep) + os.sep):
        raise _input("%s is the framework's own directory; pass the target repository's top level" % root)
    try:
        top = gitinfo.toplevel(root)
    except GateError as e:
        raise _input("%s: %s" % (root, e)) from None
    if top != real:
        raise _input("%s: not the repository top level (%s)" % (root, top))
    return real


def _load_config(root: str):
    """``(cfg, initialised)``: the loaded config, or a copy of the defaults when the config is absent. The config is read as
    ``doctor`` reads it (Task 4d.4 part A: ``doctor._parents`` and ``_config_reason``, ``FAIL doctor.input``), so a parent link
    (``<config>: parent <dir> is a symlink``) and a last component that is a link which resolves (``<config>: is a symlink``,
    inside or outside the root, to a file or a directory) are refused here, in doctor's words, whatever the config holds
    (F-20261212-4gip); a link that does not resolve keeps the text ``config.load`` gives (the same as doctor's)."""
    path = os.path.join(root, config.CONFIG_PATH)
    if not os.path.lexists(path):
        return copy.deepcopy(config.DEFAULTS), False
    parent = os.path.dirname(config.CONFIG_PATH)
    if os.path.islink(os.path.join(root, parent)):
        raise InitError("init.config", "%s: parent %s is a symlink; run /strict-delivery:doctor and /strict-delivery:upgrade"
                        % (config.CONFIG_PATH, parent))
    if os.path.islink(path) and os.path.exists(path):
        raise InitError("init.config", "%s: is a symlink; run /strict-delivery:doctor and /strict-delivery:upgrade"
                        % config.CONFIG_PATH)
    try:
        return config.load(root), True
    except GateError as e:
        raise InitError("init.config", "%s; run /strict-delivery:doctor and /strict-delivery:upgrade" % e) from None


# ---------------------------------------------------------------------------------------------- settings reader
def _read_settings(root: str):
    """``("absent",)``, ``("ok", data)`` or ``("bad", reason)``; the one reader of ``.claude/settings.json``."""
    try:
        state = managed._inspect(root, SETTINGS)
    except GateError as e:
        raise _input(e) from None
    if state[0] == "absent":
        return ("absent",)
    if state[0] == "conflict":
        reason = state[1]
        if reason == managed._NOT_MANAGED:  # a directory, FIFO or socket, or a regular file that is not UTF-8
            try:
                regular = stat.S_ISREG(os.lstat(os.path.join(root, SETTINGS)).st_mode)
            except OSError:
                regular = False
            return ("bad", "is not valid UTF-8" if regular else "exists and is not a regular file")
        return ("bad", reason)
    try:
        data = json.loads(state[1], object_pairs_hook=plugin._pairs, parse_constant=plugin._constant,
                          parse_int=plugin._integer, parse_float=plugin._float)
    except plugin._Refused as e:
        return ("bad", e.args[0])
    except RecursionError:
        return ("bad", "nesting is too deep")
    except ValueError:
        return ("bad", "is not valid JSON")
    if type(data) is not dict:
        return ("bad", "top level is not an object")
    if "env" in data and type(data["env"]) is not dict:
        return ("bad", "env is not an object")
    return ("ok", data)


def _wanted_env(subagents: dict) -> dict:
    return {name: str(subagents[key]) for key, name in ENV_NAMES if key in subagents}


def _settings_change(root: str, subagents: dict):
    """``(settings, conflicts, write)``: ``settings`` is None, ``("create", text)`` or ``("conflict", reason)``."""
    wanted = _wanted_env(subagents)
    if not wanted:
        return None, [], None
    state = _read_settings(root)
    if state[0] == "absent":
        text = json.dumps({"env": wanted}, indent=2, sort_keys=True) + "\n"
        return ("create", text), [], managed.Write(SETTINGS, text, "file")
    if state[0] == "bad":
        reason = "%s: %s" % (SETTINGS, state[1])
        return ("conflict", reason), [reason], None
    env = state[1].get("env", {})
    notes = []
    for name in sorted(wanted):
        if name not in env:
            notes.append('%s: add "env"."%s": "%s"' % (SETTINGS, name, wanted[name]))
        elif env[name] != wanted[name] or type(env[name]) is not str:
            notes.append('%s: set "env"."%s" to "%s"' % (SETTINGS, name, wanted[name]))
    if notes:
        return ("conflict", "; ".join(notes)), notes, None
    return None, [], None


# ---------------------------------------------------------------------------------------------------- questions
def _problem_dicts(det) -> list:
    return [{"source": p.source, "reason": p.reason} for p in det.problems]


def questions(root: str) -> dict:
    """What the owner is asked; writes nothing."""
    real = _check_root(root)
    cfg, initialised = _load_config(real)
    docs = _doc_plan(real, cfg)[0]
    try:
        det = detect.detect(real)
        names = {}
        for slot_name in profiles.PROFILES:
            loaded = profiles.load(slot_name)
            names[slot_name] = {"name": slot_name, "defaults": loaded["defaults"], "policy": loaded["policy"]}
    except GateError as e:
        raise _input(e) from None
    problems = _problem_dicts(det)
    current = None
    try:
        state = _read_settings(real)
    except InitError as e:  # QS11: the problem's reason does not repeat the source it names
        state = ("bad", e.reason[len(SETTINGS) + 2:] if e.reason.startswith(SETTINGS + ": ") else e.reason)
    if state[0] == "bad":
        problems.append({"source": SETTINGS, "reason": state[1]})
    elif state[0] == "ok":
        env = state[1].get("env", {})
        found = {}
        for _key, name in ENV_NAMES:
            if name in env:
                if type(env[name]) is not str:
                    problems.append({"source": SETTINGS, "reason": "env.%s: is not a string" % name})
                    continue
                found[name] = env[name]
                if re.fullmatch(r"[0-9]+", env[name], re.ASCII) is None:
                    problems.append({"source": SETTINGS, "reason": "env.%s: is not a decimal string" % name})
        current = found or None
    return {
        "proposals": [{"slot": p.slot, "command": p.command, "source": p.source} for p in det.proposals],
        "problems": problems,
        "ask_test_one": True,
        "profiles": [names[n] for n in profiles.PROFILES],
        "default_profile": "standard",
        "models": copy.deepcopy(config.DEFAULTS["models"]["tiers"]),
        "defaults": {"git_hooks": True, "ci": False, "merge_mode": "host", "protect_base": True},
        "subagents": {"current": current},
        "superpowers_docs": [[src, dst] for src, dst in docs],  # Q15: the moves, sorted by source
        "initialised": initialised,
    }


def _doc_plan(root: str, cfg: dict) -> tuple:
    """``docmove.plan_moves`` with a ``GateError`` of a reader as ``init.input`` (CD23)."""
    try:
        return docmove.plan_moves(root, cfg)
    except GateError as e:
        raise _input(e) from None


def _questions_text(q: dict) -> str:
    return "".join("%s: %s\n" % (k, safe_text(json.dumps(v))) for k, v in q.items())


# --------------------------------------------------------------------------------------------------- the answers
def _line_ok(value: object) -> bool:
    return (type(value) is str and value.replace(" ", "") != "" and print_table.is_printable(value))


def _branch_ok(value: str) -> bool:
    return (_BRANCH.fullmatch(value) is not None and ".." not in value and "//" not in value
            and not value.endswith("/") and not value.endswith(".lock") and _HEX_RUN.search(value) is None)


def _answer_errors(answers: dict, framework_schema) -> list:
    errs = schema.validate(framework_schema, answers, {})
    bad = {e.split(":", 1)[0].split(".")[0] for e in errs}
    for key in ("schema", "profile", "merge_mode", "base_branch"):
        if key not in bad and key in answers and type(answers[key]) is not str:
            errs.append("%s: must be a string" % key)
            bad.add(key)
    for key in ("git_hooks", "ci", "protect_base", "migrate"):
        if key not in bad and key in answers and type(answers[key]) is not bool:
            errs.append("%s: must be true or false" % key)
            bad.add(key)
    if "commands" not in bad and "commands" in answers:
        for slot in SLOTS:
            if slot in answers["commands"] and not _line_ok(answers["commands"][slot]) \
                    and ("commands." + slot) not in {e.split(":", 1)[0] for e in errs}:
                errs.append("commands.%s: must be one line of printable characters" % slot)
    if "models" not in bad and "models" in answers:
        errs.extend(_model_errors(answers["models"]))
    if "subagents" not in bad and "subagents" in answers:
        for key, _name in ENV_NAMES:
            if key in answers["subagents"]:
                v = answers["subagents"][key]
                if type(v) is not int:
                    errs.append("subagents.%s: must be an integer" % key)
                elif v < 1:
                    errs.append("subagents.%s: must be at least 1" % key)
                elif v >= 10 ** dispatch.MAX_DIGITS:
                    errs.append("subagents.%s: must be an integer of at most %d digits" % (key, dispatch.MAX_DIGITS))
    if "base_branch" not in bad and "base_branch" in answers and not _branch_ok(answers["base_branch"]):
        errs.append("base_branch: must be a branch name of letters, digits, '.', '_', '-' and '/'")
    return errs  # ``migrate`` against the tracked documents is ``_build``'s check (it needs the repository)


def _model_errors(models: object) -> list:
    errs = []
    if type(models) is not dict:
        return ["models: must be a mapping"]
    for key in models:
        if key != "tiers":
            errs.append("models.%s: unknown key" % key)
    if "tiers" not in models:
        return errs + ["models.tiers: required key is missing"]
    tiers = models["tiers"]
    if type(tiers) is not dict or not tiers:
        return errs + ["models.tiers: must be a non-empty mapping"]
    for key, value in tiers.items():
        if key not in TIERS:
            errs.append("models.tiers.%s: unknown key" % key)
        elif not _line_ok(value):
            errs.append("models.tiers.%s: must be one line of printable characters" % key)
    return errs


def _validated(answers: object, cfg: dict, initialised: bool) -> dict:
    if type(answers) is not dict:
        raise InitError("init.answers", "answers: must be a mapping")
    try:
        sch = schema.load_schema(_ANSWERS_SCHEMA)
    except (GateError, schema.SchemaError) as e:
        raise _input(e) from None
    errs = _answer_errors(answers, sch)
    if errs:
        raise InitError("init.answers", "; ".join(errs), errs)
    if initialised:
        errs = _config_differences(answers, cfg)
        if errs:
            raise InitError("init.answers", "; ".join(errs), errs)
    return answers


def _config_differences(answers: dict, cfg: dict) -> list:
    """D-Q4 (b): on an initialised repository an answer for a config key must equal the loaded config."""
    errs = []

    def differ(key: str, got: object, have: object) -> None:
        errs.append("%s: differs from the config (answer %s, config %s)" % (key, json.dumps(got), json.dumps(have)))
    if answers["profile"] != cfg["profile"]:
        differ("profile", answers["profile"], cfg["profile"])
    if answers["merge_mode"] != cfg["merge"]["mode"]:
        differ("merge_mode", answers["merge_mode"], cfg["merge"]["mode"])
    if answers["base_branch"] != cfg["base_branch"]:
        differ("base_branch", answers["base_branch"], cfg["base_branch"])
    for tier, value in answers["models"]["tiers"].items():
        if cfg["models"]["tiers"].get(tier) != value:
            differ("models.tiers." + tier, value, cfg["models"]["tiers"].get(tier))
    for slot, value in answers["commands"].items():
        if cfg.get("commands", {}).get(slot) != value:
            differ("commands." + slot, value, cfg.get("commands", {}).get(slot))
    return errs


def load_answers(path: str) -> dict:
    """The parsed and checked answers file; an error is ``init.answers: <dotted key>: <reason>``."""
    if type(path) is not str:
        raise InitError("init.answers", "path: must be a string")
    try:
        data = yamlsub.load(path, path)
    except yamlsub.YamlError as e:
        raise InitError("init.answers", "%s%s" % (e.reason, " (line %d)" % e.line if e.line else "")) from None
    if type(data) is not dict:
        raise InitError("init.answers", "top level: must be a mapping")
    for key in ("commands", "subagents"):  # D-Q1 (a): the subset cannot write an empty mapping
        if key in data and data[key] is None:
            data[key] = {}
    try:
        sch = schema.load_schema(_ANSWERS_SCHEMA)
    except (GateError, schema.SchemaError) as e:
        raise _input(e) from None
    errs = _answer_errors(data, sch)
    if errs:
        raise InitError("init.answers", "; ".join(errs), errs)
    return data


# ---------------------------------------------------------------------------------------------------- the plan
def _framework_sha() -> Optional[str]:
    """The framework checkout's commit (``None`` when it is not a git top level)."""
    try:
        return gitinfo.head_sha(plugin.framework_dir())
    except (GateError, GitNotFound):
        return None


def _config_text(answers: dict, version: str) -> str:
    out: dict = {"schema": "config/%d" % migrations.current_version("config"), "framework_version": version,
                 "profile": answers["profile"]}
    commands = {s: answers["commands"][s] for s in SLOTS if s in answers["commands"]}
    if commands:
        out["commands"] = commands
    tiers = answers["models"]["tiers"]
    if tiers != config.DEFAULTS["models"]["tiers"]:
        out["models"] = {"tiers": {t: tiers[t] for t in TIERS if t in tiers}}
    if answers["base_branch"] != "main":
        out["base_branch"] = answers["base_branch"]
    out["merge"] = {"mode": answers["merge_mode"]}
    try:
        return yamlsub.emit(out)
    except yamlsub.EmitError as e:
        raise _input("config: %s" % e) from None


def _planned_config(root: str, text: str) -> dict:
    """The config ``doctor`` reads after ``apply`` on an uninitialised repository: ``text`` (``_config_text``'s output) through the
    config loader (``config.load_read``), never a merge of the defaults by hand (U1, owner answer Q-CFG43-1 (a)). A text the
    loader refuses is a ``GateError``: the plan refuses it as ``init.input``, where ``doctor`` would FAIL ``doctor.input`` after apply."""
    return config.load_read(root, lambda: text.encode("utf-8"))


def _dir_plan(root: str, paths: list):
    """``(to_create, conflicts)`` for the state directories: every component is looked at with ``lstat``."""
    create: list = []
    conflicts: list = []
    for path in paths:
        cur = root
        parts = path.split("/")
        for i, part in enumerate(parts):
            cur = os.path.join(cur, part)
            rel = "/".join(parts[:i + 1])
            try:
                st = os.lstat(cur)
            except FileNotFoundError:
                if rel not in create:
                    create.append(rel)
                continue
            except OSError as e:
                raise _input("%s: cannot read (%s)" % (rel, e.strerror)) from None
            if stat.S_ISLNK(st.st_mode):
                conflicts.append("%s: is a symlink" % rel)
                break
            if not stat.S_ISDIR(st.st_mode):
                conflicts.append("%s: exists and is not a directory" % rel)
                break
    return create, conflicts


def _plan_block(root: str, kind: str, body: str, writes: list) -> None:
    path = managed._KIND_FILE[kind]
    state = managed._inspect(root, path)
    if state[0] == "text":
        try:
            found = managed.find_block(state[1], managed._KIND_STYLE[kind])
        except GateError:
            found = None  # malformed: managed.plan reports it as a conflict
        if found is not None and found.kind == kind:  # another kind: managed.plan reports it as malformed
            return  # a present block is never rewritten; at another version or body ``doctor.existing`` refuses it (FR1-c 2a1)
    writes.append(managed.Write(path, body, kind))


_ASCII_FOLD = str.maketrans("ABCDEFGHIJKLMNOPQRSTUVWXYZ", "abcdefghijklmnopqrstuvwxyz")  # Note H-1: the one map


def _fold(path: str) -> str:
    """Note H-1 (VR4 amended for the H5 compare only): ``path`` with ``A``-``Z`` mapped to ``a``-``z`` by one explicit
    table, the same on every Unicode version; every other character is kept (a non-ASCII path never gets here:
    ``_ascii_paths`` (D1) refuses it first, ``managed`` refuses it for ``context``)."""
    return path.translate(_ASCII_FOLD)


def _context_overlap(ctx: str, dirs: list, files: list, state: str) -> list:
    """H5: conflicts for ``paths.context`` ``ctx`` equal to, or nested with, another path init plans: a state directory
    (``dirs``), an ancestor directory of a planned directory or file (so a state directory below ``ctx`` is this case),
    or a planned file (``files``). Texts are managed's own: ``<path>: two writes name the same path`` and
    ``<path>: parent <p> is not a directory`` (``ctx`` below a planned file). Every path is compared under the ASCII
    map (Note H-1, F-20261125-5x5w); a conflict names the configured spellings."""
    shown, ctx = ctx, _fold(ctx)
    dir_name, file_name = {}, {_fold(f): f for f in files}
    for p in [*dirs, state]:
        dir_name.setdefault(_fold(p), p)  # the first configured spelling of a folded directory
    dirs, files, state = [_fold(d) for d in dirs], [_fold(f) for f in files], _fold(state)
    for d in dirs + [state]:  # controller decision (owner delegation 2026-11-09): equal to or inside a state directory
        if ctx == d or ctx.startswith(d + "/"):
            return ["%s: inside the state directory %s" % (shown, dir_name[d])]
    taken = set(files)
    for p in dirs + files:
        parts = p.split("/")
        taken.update("/".join(parts[:i]) for i in range(1, len(parts)))
    if ctx in taken:
        return ["%s: two writes name the same path" % shown]
    return ["%s: parent %s is not a directory" % (shown, file_name[f]) for f in files if ctx.startswith(f + "/")]


def _hook_overlap(root: str, ctx: str, hooks: str, names: list) -> list:
    """H5 (F-20261125-ninr, controller decision): the hook files init plans (``names`` in ``hooks``) are planned files.
    ``ctx`` equal to one, or to the hooks directory when init creates it (absent), is ``two writes name the same
    path``; below one is ``parent <f> is not a directory``. A present hooks directory or git directory is managed's own
    conflict for the context write. Hooks outside ``root`` (a linked worktree's common git directory) get a ``..``
    path, which ``ctx`` never names (config: no ``..`` component). Compared under the ASCII map (Note H-1)."""
    rel = os.path.relpath(hooks, root)
    hook_files = [rel + "/" + n for n in names]
    hook_name = {_fold(h): h for h in hook_files}
    shown, ctx, rel = ctx, _fold(ctx), _fold(rel)
    hook_files = [_fold(h) for h in hook_files]
    if ctx in hook_files + ([] if os.path.lexists(hooks) else [rel]):
        return ["%s: two writes name the same path" % shown]
    return ["%s: parent %s is not a directory" % (shown, hook_name[h]) for h in hook_files if ctx.startswith(h + "/")]


def _spaced(paths) -> list:
    """The paths of ``paths`` and every ancestor of one that holds a space, longest first (final review fix round 1, A3 and U1,
    F-20261211-y6iv: one line per object). A configured path may hold ``": "``, ``" ("`` or ``" and "``, which a conflict line's
    head grammar (``X``, ``X (what)``, ``A (what) and B (what)``, then ``": "``) reads as its own separators; these are the
    names ``_mask`` keeps whole."""
    found = set()
    for p in paths:
        parts = p.split("/")
        found.update("/".join(parts[:i]) for i in range(1, len(parts) + 1))
    return sorted((k for k in found if " " in k), key=len, reverse=True)


_MALFORMED = ": managed block malformed"  # ``managed.plan``'s separator (gates/lib/managed.py): its reason ``<field>: <text>`` holds a ": " too


def _mask(line: str, spaced: list) -> str:
    """``line`` with each name of ``spaced`` that stands where a plan line puts an object (the start, after ``" and "``, after
    ``"parent "``) and is followed by the separator its producer writes after an object (``": "``, ``" ("`` or ``" is not a
    directory"``) replaced by a token without a space. Never at the end of a line (final review fix round 2, D1: a line
    ``a: is a symlink`` is the line of ``a``, not of a configured path spelled so). A name that ends in ``_MALFORMED`` and is
    followed by ``": <field>: "`` is the path of ``managed.plan``'s line ``<path>: managed block malformed: <field>: <text>``
    plus its separator, not a name: that line's object is the path before the separator."""
    for i, k in enumerate(spaced):
        own = r"(?!: [a-z]+: )" if k.endswith(_MALFORMED) else ""
        pattern = r"(?:^|(?<= and )|(?<=parent ))%s%s(?=: | \(| is not a directory)" % (re.escape(k), own)
        line = re.sub(pattern, lambda _m, i=i: "\0%d\0" % i, line)
    return line


def _unmask(text: str, spaced: list) -> str:
    """The inverse of ``_mask``."""
    for i, k in enumerate(spaced):
        text = text.replace("\0%d\0" % i, k)
    return text


def _head_of(line: str, spaced: list) -> str:
    """The text of ``line`` before its first ``": "``, a name of ``spaced`` at the start counted whole."""
    return _unmask(_mask(line, spaced).split(": ", 1)[0], spaced)


def _reported_names(reported: list, spaced: list) -> list:
    """The folded paths that the conflict lines ``reported`` name (the text before the first ``": "``, a name of ``spaced``
    counted whole)."""
    return [_fold(_head_of(c, spaced)) for c in reported]


def _is_reported(path: str, names: list) -> bool:
    """``path`` is, or lies below, a path an earlier conflict line already names (F-20261125-iu7y)."""
    return any(_fold(path) == n or _fold(path).startswith(n + "/") for n in names)


def _state_overlap(dirs: list, files: list, reported: list = ()) -> list:
    """H5 (F-20261125-5bb3): a configured state directory (``dirs``) equal to a planned file (``files``) is
    ``<dir>: two writes name the same path``; below one is ``<dir>: parent <f> is not a directory`` (managed's texts).
    Compared under the ASCII map (Note H-1); the configured spellings are shown. One line per fault
    (F-20261125-iu7y): a directory that is, or lies below, a path an earlier conflict line (``reported``) already
    names is not reported again."""
    out = []
    names = _reported_names(reported, _spaced([*dirs, *files]))
    for d in dirs:
        if _is_reported(d, names):
            continue
        for f in files:
            if _fold(d) == _fold(f):
                out.append("%s: two writes name the same path" % d)
            elif _fold(d).startswith(_fold(f) + "/"):
                out.append("%s: parent %s is not a directory" % (d, f))
    return out


_SAME = "the same path"
_INSIDE = "one lies inside the other"


def _outside_ascii(value: str) -> bool:
    """D1's character test: ``value`` holds a character outside U+0020..U+007E."""
    return any(c < " " or c > "~" for c in value)


def _ascii_paths(paths: dict) -> list:
    """D1 (controller decision, run 23, class "non-ASCII spellings of configured paths"; owner answer Q-CFG21-1 (a)): one
    conflict line for each ``paths.*`` value that holds a character outside U+0020..U+007E, the rule ``managed``'s
    ``_check_path`` applies to the files it writes. A file system may equate such spellings (macOS APFS folds U+212A to
    ``k``, and canonically equivalent or case-paired non-ASCII spellings), which the one ASCII map of Note H-1 cannot see,
    so ``doctor`` could FAIL a layout whose compare passed; refusing them makes Note H-1's premise "non-ASCII paths never
    reach the compare" true for every key. ``context`` keeps ``managed``'s own refusal (``init.input``) when it is the one
    non-ASCII value; beside another non-ASCII key the refusal does not end the loop: every key's line is listed,
    ``context``'s included (F-20261206-dzkm; plan :4094 "list every conflict")."""
    bad = []
    for key, value in paths.items():
        if _outside_ascii(value):
            bad.append((key, value))
    if len(bad) == 1 and bad[0][0] == "context":
        managed._check_path(bad[0][1])  # raises ManagedError: the line the written file would get
    out = []
    for key, value in bad:
        out.append("%s (paths.%s): holds a character outside ASCII space to '~'; init compares configured paths "
                   "under the ASCII case map only (Note H-1)" % (value, key))
    return out


def _doctor_layout(paths: dict) -> list:
    """Q-CFG21-1 (a) (owner answer, 2026-11-29: "init refuses up front the path configs that doctor would FAIL (fail
    closed), with its matrix cells"; F-20261129-4uxf): one conflict line for each pair of configured paths whose written
    tree ``doctor`` FAILs. The pairs are the ones the generated matrix of ``tests/test_init_key_pairs.py`` found, each
    with the doctor check that FAILs on it: a record directory read by a store (``decisions``, ``findings``) with another
    state directory inside it (``doctor.indexes``: not a regular file named ``<id>.yml``); ``architecture`` (read as a
    file) equal to or above a state directory, or nested with ``context`` (``doctor.indexes``); ``context`` equal to
    ``reviews`` or ``reviews`` inside ``context`` (``doctor.registers``); ``specs`` equal to ``plans``, spelled exactly
    as doctor compares them (``doctor.indexes``). The others compare under the ASCII map of Note H-1 on every file
    system, so a layout whose FAIL depends on the file system's case rule is refused on both kinds. The line names the
    outer path first, each with its key."""
    f = {k: _fold(v) for k, v in paths.items()}
    out = []

    def add(outer: str, inner: str, relation: str, check: str, exact: bool = False) -> None:
        out.append("%s (%s) and %s (%s): %s%s; doctor refuses this layout (%s)"
                   % (paths[outer], outer, paths[inner], inner, relation,
                      " (exact spelling)" if exact else " under the ASCII case map", check))

    def inside(inner: str, outer: str) -> bool:
        return f[inner].startswith(f[outer] + "/")
    for store in ("decisions", "findings"):
        for key in STATE_KEYS:
            if key != store and inside(key, store):
                add(store, key, _INSIDE, "doctor.indexes")
    for key in STATE_KEYS:
        if f[key] == f["architecture"]:
            add("architecture", key, _SAME, "doctor.indexes")
        elif inside(key, "architecture"):
            add("architecture", key, _INSIDE, "doctor.indexes")
    if inside("context", "architecture"):
        add("architecture", "context", _INSIDE, "doctor.indexes")
    elif inside("architecture", "context"):
        add("context", "architecture", _INSIDE, "doctor.indexes")
    if f["context"] == f["reviews"]:
        add("context", "reviews", _SAME, "doctor.registers")
    elif inside("reviews", "context"):
        add("context", "reviews", _INSIDE, "doctor.registers")
    if paths["specs"] == paths["plans"]:  # doctor compares these two exactly: a case-folded pair passes it
        add("specs", "plans", _SAME, "doctor.indexes", exact=True)
    return out


def _doctor_planned(paths: dict, files: list, dirs: list, reported: list, labelled: list) -> list:
    """Q-CFG21-1 (a) (the same owner answer; F-20261129-4uxf, cause (b): a configured path against init's own planned
    paths): one conflict line for each configured path whose written tree ``doctor`` FAILs because of a file or a
    directory init plans. ``files`` are the planned files, ``dirs`` the directories git keeps there (``.git``,
    ``.git/hooks``); a planned directory is one of ``dirs`` or a proper ancestor of a planned file. The rules were
    classified from the 2380-cell key-against-planned-path matrix of ``tests/test_init_reviews.py`` (every accepted cell
    that ``doctor`` FAILs; hand oracle ``planned_refusals`` in ``test_init.py``): ``architecture`` (read as a file) equal
    to a planned directory or below a planned file (``doctor.indexes``); ``decisions`` and ``findings`` (stores that read
    every entry) equal to a planned directory (``doctor.indexes``); ``index`` (read as a file) equal to a planned
    directory, ``reviews`` equal to a planned file or below one, and ``claims`` holding a planned ``.yml`` file directly
    (``doctor.registers``). Compared under the ASCII map (Note H-1), the configured spelling shown, the outer path first.
    One line per fault (F-20261125-iu7y): a configured path that an earlier conflict line (``reported``) already names, or
    lies below, gets no line here (``index`` equal to ``.claude`` is ``_context_overlap``'s line already). F-20261213-usck (the same
    rule): nor does a configured path equal to an object a ``_plan_hooks`` line labels (``labelled``, as ``_doctor_existing`` reads it:
    the hooks directory a link to a directory, ``architecture`` equal to ``.git/hooks``); that line runs before this one and stands. The steps
    that run after this one (``_context_overlap`` for ``index`` and ``receipts``, ``_over_long``, the migrate move lines) leave out their line
    for such an object too (F-20261215-yevn, ``_unlabelled``)."""
    f = {k: _fold(v) for k, v in paths.items()}
    seen = _reported_names(reported, _spaced([*paths.values(), *files]))
    labels = [_fold(p) for p in labelled]
    quiet = [k for k, v in paths.items() if _is_reported(v, seen) or f[k] in labels]
    planned_dirs = []
    for p in dirs + files:
        parts = p.split("/")
        for i in range(1, len(parts) + (1 if p in dirs else 0)):
            d = "/".join(parts[:i])
            if d not in planned_dirs:
                planned_dirs.append(d)
    out = []

    def line(outer: str, outer_what: str, inner: str, inner_what: str, relation: str, check: str) -> None:
        out.append("%s (%s) and %s (%s): %s under the ASCII case map; doctor refuses this layout (%s)"
                   % (outer, outer_what, inner, inner_what, relation, check))
    for key, check in (("architecture", "doctor.indexes"), ("decisions", "doctor.indexes"),
                       ("findings", "doctor.indexes"), ("index", "doctor.registers")):
        for d in planned_dirs:
            if f[key] == _fold(d) and key not in quiet:
                line(paths[key], "paths." + key, d, "planned directory", _SAME, check)
    for p in files:
        if f["reviews"] == _fold(p) and "reviews" not in quiet:
            line(paths["reviews"], "paths.reviews", p, "planned file", _SAME, "doctor.registers")
        for key, check in (("architecture", "doctor.indexes"), ("reviews", "doctor.registers")):
            if f[key].startswith(_fold(p) + "/") and key not in quiet:
                line(p, "planned file", paths[key], "paths." + key, _INSIDE, check)
        if _fold(p).endswith(".yml") and _fold(p).rsplit("/", 1)[0] == f["claims"] and "claims" not in quiet:
            line(paths["claims"], "paths.claims", p, "planned file", _INSIDE, "doctor.registers")
    return out


def _walk_fault(base: str, parts: list, last: str, link: Optional[str] = None) -> tuple:
    """``(present, fault, where)`` of the components ``parts`` below ``base``, each looked at with ``lstat`` from the first, the
    walk ``doctor`` makes (``index._architecture`` for a file, ``schema.entries_of`` for a directory, ``doctor._dir_safe``
    for the hooks directory). The walk ends at the first absent component: ``(False, None, None)``, doctor reads nothing there. A
    symlink or a non-directory on the way is a fault in doctor's words, as is the last component when ``last`` is
    ``"directory"``; when ``last`` is ``"file"`` a last component that is not a regular file is (``link``, when given, is the
    reason of a last component that is a symlink, dangling or not: the text of the doctor read that faults on it). ``where`` is the component
    (``parts`` joined up to it) the fault is in: the object a conflict line names (F-20261211-ijdr F5, one line per object).
    A path ``lstat`` refuses as too long is no fault of this walk: ``_over_long`` refuses it with its own line (one line per
    fault)."""
    cur = base
    for i, part in enumerate(parts):
        cur = os.path.join(cur, part)
        sub = "/".join(parts[:i + 1])
        try:
            mode = os.lstat(cur).st_mode
        except FileNotFoundError:
            return False, None, None
        except OSError as e:
            if e.errno == errno.ENAMETOOLONG:
                return False, None, None
            return True, "%s cannot be read (%s)" % (sub, e.strerror or type(e).__name__), sub
        if i == len(parts) - 1 and last == "file":
            if link is not None and stat.S_ISLNK(mode):
                return True, link, sub
            return True, None if stat.S_ISREG(mode) else "is not a regular file", sub
        if stat.S_ISLNK(mode):
            return True, "%s is a symlink; directories must be real directories" % sub, sub
        if not stat.S_ISDIR(mode):
            return True, "%s is not a directory" % sub, sub
    return True, None, None


_REASON_MAX = 200  # characters of a validator's reason shown in a conflict line (a content problem can echo the file)


def _read_data(path: str) -> tuple:
    """``(data, fault)`` of reading ``path`` as a UTF-8 regular file: the bytes and ``None``, or ``None`` and the fault. The open
    follows a link (no ``O_NOFOLLOW``), so a caller refuses a link on the last component first: ``_architecture_fault`` and
    ``_workflow_fault`` through ``_walk_fault``, ``_overview_fault`` with ``os.path.islink``. ``_context_fault`` reaches it with
    a link only for a path no plan line named (``managed.plan`` names a link ``is a symlink``, and ``_doctor_existing`` skips a
    named path). The descriptor is opened non-blocking and ``fstat``ed, so a FIFO is never blocked on and never read. The file
    is read once: the content judges (``_overview_fault``, ``_context_fault``) take the bytes this read returns (F-20261211-4a2u)."""
    try:
        fd = os.open(path, os.O_RDONLY | getattr(os, "O_NONBLOCK", 0))
    except OSError as e:
        return None, "cannot be read (%s)" % (e.strerror or type(e).__name__)
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            return None, "is not a regular file"
        with os.fdopen(fd, "rb") as fh:
            fd = -1
            data = fh.read()
    except OSError as e:
        return None, "cannot be read (%s)" % (e.strerror or type(e).__name__)
    finally:
        if fd >= 0:
            os.close(fd)
    try:
        data.decode("utf-8")
    except UnicodeDecodeError:
        return None, "is not valid UTF-8"
    return data, None


_HOOKS_CHECK = "doctor.githooks.pre-commit and doctor.githooks.pre-push: foreign"


def _hooks_fault(root: str) -> Optional[tuple]:
    """F-20261210-58db (i), owner answer Q-CFG21-1 (a): ``(path shown, conflict line)`` for a hooks directory ``doctor``
    reports ``foreign`` (``doctor._githooks``: ``_dir_safe`` fails), or ``None``. The directory is the one git runs hooks from, judged as
    doctor judges it: below the root, or, for git's own default outside the root (a linked worktree), below the common
    git directory, whatever sets the hooks path (``doctor._locate``: U2, a ``core.hooksPath`` inside the common git directory of a
    linked worktree); a hooks path outside both is never read by doctor (Note H-2). Every component is ``lstat``ed;
    a link, a non-directory or a FIFO on the way is a fault; an absent one is not. A directory that ``doctor._dir_safe`` cannot open
    (mode 000) is a fault too: ``doctor`` opens each component with ``O_DIRECTORY`` (F-20261211-4a2u, fix round 1 part b2, (a))."""
    hooks = gitinfo.hooks_dir(root)
    found = doctor._locate(root, hooks)  # the two bases doctor judges: the root and the git common directory
    if found is None:
        return None
    base, parts = found
    shown = _shown(root, hooks)
    fault = _walk_fault(base, parts, "directory")[1]
    if fault is None and not doctor._dir_safe(base, parts):
        fault = "%s cannot be opened as a directory" % ("/".join(parts) or ".")
    if fault is None:
        return None
    return shown, "%s (git hooks directory): %s; doctor refuses this repository state (%s)" % (shown, fault, _HOOKS_CHECK)


def _shown(root: str, path: str) -> str:
    """``path`` as a conflict line shows it: relative to ``root`` when it lies below it, else as it is."""
    rel = os.path.relpath(path, root)
    return path if rel == ".." or rel.startswith(".." + os.sep) else rel


def _hook_entry_faults(root: str) -> list:
    """K2 (F-20261211-4a2u, fix round 1 part b2, (b)): ``[(path shown, conflict line)]`` for each hook that ``doctor`` calls
    ``foreign`` when ``git_hooks`` is false: ``doctor`` runs ``githooks.status`` when a valid shim is installed
    (``doctor._hooks_installed``) in a hooks directory it reads (``_locate``), and a hook that is no shim of this framework (not a
    regular file, or no header on line 2) is ``FAIL doctor.githooks.<name>: foreign``. The calls are doctor's own, so the verdict is
    its verdict; a hook that is ``missing`` or ``stale`` is not judged here."""
    hooks = gitinfo.hooks_dir(root)
    if doctor._locate(root, hooks) is None or not doctor._hooks_installed(doctor._Reader(root), root):
        return []
    out = []
    try:
        res = githooks.status(root, githooks.framework_dir())
    except GateError as e:
        raise _input(e) from None
    for line in res.lines:
        if line.status == "FAIL" and line.reason == "foreign":
            name = line.id.split(".", 1)[1]
            shown = _shown(root, os.path.join(hooks, name))
            out.append((shown, "%s (git hook): not a hook shim of this framework; doctor refuses this repository state "
                               "(doctor.githooks.%s: foreign)" % (shown, name)))
    return out


def _workflow_fault(root: str, cfg: dict, version: str, ci: bool) -> Optional[tuple]:
    """The CI workflow as ``doctor`` reads it, whatever ``ci`` says (``doctor._Ci``, F-20261211-4a2u): ``(object, reason, doctor
    check)``, or ``None``. The walk to the file and the read are ``_architecture_fault``'s (``doctor.extras``: the object is the
    component the walk faults in, or the file). A generated workflow (``managed.is_generated``) that ``doctor._ci_line`` FAILs on
    (``doctor.ci``: another pin, stale, no pin line) is a fault when ``ci`` is false (D), judged against ``cfg``: the planned config
    (``_planned_config``, U1), the one ``doctor`` reads after apply; with ``ci`` true init plans the file itself and its own note
    stands (``/strict-delivery:upgrade``)."""
    parts = CI_PATH.split("/")
    present, fault, where = _walk_fault(root, parts, "file", link="is a symlink")  # doctor.extras: ``_read_bytes``' text for a link
    if fault is not None:
        return where, fault, "doctor.extras"
    if not present:
        return None
    data, reason = _read_data(os.path.join(root, *parts))
    if reason is not None:
        return CI_PATH, reason, "doctor.extras"
    text = data.decode("utf-8")
    if ci or not managed.is_generated(text):
        return None
    try:
        line = doctor._ci_line(cfg, version, text, doctor._Reader(root).manifest(plugin.framework_dir()))
    except GateError as e:
        return CI_PATH, str(e), "doctor.ci"
    except Exception as e:
        return CI_PATH, "cannot be checked: %s" % doctor._why(e), "doctor.ci"
    return (CI_PATH, line.reason, "doctor.ci") if line.status == "FAIL" else None


def _architecture_fault(root: str, rel: str) -> Optional[tuple]:
    """``paths.architecture`` as ``doctor.indexes`` reads it (``index._architecture``): every parent a real directory, the file
    a UTF-8 regular file; absent is no fault. The file is read once. The fault is ``(object, reason)``: the object is the
    component the walk faults in, or ``rel`` for a file that cannot be read."""
    present, fault, where = _walk_fault(root, rel.split("/"), "file")
    if fault is not None or not present:
        return None if fault is None else (where, fault)
    reason = _read_data(os.path.join(root, *rel.split("/")))[1]
    return None if reason is None else (rel, reason)


def _linked_parent(root: str, rel: str) -> Optional[str]:
    """The first component of ``rel`` above its last, from the root, that is a symlink (``doctor._read_bytes`` refuses it as
    ``parent <shown> is a symlink``), as the path of that component below the root; ``None`` when there is none."""
    parts = rel.split("/")
    for i in range(len(parts) - 1):
        shown = "/".join(parts[:i + 1])
        if os.path.islink(os.path.join(root, shown)):
            return shown
    return None


def _overview_fault(root: str, rel: str) -> Optional[tuple]:
    """``paths.index`` as ``doctor.registers`` reads it (``schema.overview``, through the run's reader, Task 4d.4 part A2: a link
    on the last component is refused, ``<rel>: is a symlink``, whatever it points to or whether it resolves); an existing path
    must be a UTF-8 regular file whose text the validator ``doctor`` calls (``schema.validate_markdown`` with the schema
    ``overview``, ``gate_schema._check_file``) accepts (F-20261211-4a2u, U1): its first problem is the reason. The fault is
    ``(rel, reason)``; for a symlinked parent below the root it is ``(parent, "parent <parent> is a symlink")``, the text of
    doctor's reader (``_read_bytes``), which reads the path whenever it exists through the link and refuses the first link
    on the way, before the last component (F-20261212-mnwe)."""
    path = os.path.join(root, *rel.split("/"))
    linked = _linked_parent(root, rel) if os.path.lexists(path) else None
    if linked is not None:
        return linked, "parent %s is a symlink" % linked
    if os.path.islink(path):
        return rel, "is a symlink"
    if not os.path.lexists(path):
        return None
    data, reason = _read_data(path)
    if reason is None:
        errs = schema.validate_markdown(schema.load_schema(os.path.join(schema.SCHEMAS_DIR, "overview.yml")), data.decode("utf-8"))
        reason = errs[0][:_REASON_MAX] if errs else None
    return None if reason is None else (rel, reason)


def _context_fault(root: str, rel: str, cfg: dict) -> Optional[tuple]:
    """``paths.context`` as ``doctor.context`` reads it (``doctor._context``): a present file whose bytes the validator
    ``context.load_text`` refuses with a ``GateError`` (or with any other exception: ``doctor._guarded`` reports that as
    ``cannot be checked``). The path is judged only when a plan line has not named it already: ``managed`` refuses a link, a
    non-regular file and non-UTF-8 bytes for the context write (F-20261211-4a2u, U1). The fault is ``(rel, reason)``."""
    path = os.path.join(root, *rel.split("/"))
    if not os.path.lexists(path):
        return None
    data, reason = _read_data(path)
    if reason is None:
        try:
            context.load_text(data, rel, cfg)
        except GateError as e:
            reason = str(e).removeprefix(rel + ": ")[:_REASON_MAX]
        except Exception as e:
            reason = ("cannot be checked: %s: %s" % (type(e).__name__, e))[:_REASON_MAX]
    return None if reason is None else (rel, reason)


def _unreadable_fault(root: str, rel: str) -> Optional[tuple]:
    """A directory ``doctor`` lists (``schema.entries_of`` ``_names``, ``index._md_files``, ``index._tree_handoffs``, the register
    stores) that cannot be listed (mode 000): ``(rel, reason)``. An absent path or a file is no fault of this listing (the
    walks and ``_dir_plan`` judge them). A link is followed, as the listing follows it (F-20261211-4a2u, E1)."""
    try:
        os.listdir(os.path.join(root, *rel.split("/")))
    except (FileNotFoundError, NotADirectoryError):
        return None
    except OSError as e:
        return rel, "cannot read the directory (%s)" % (e.strerror or type(e).__name__)
    return None


def _reviews_fault(root: str, rel: str) -> Optional[tuple]:
    """``paths.reviews`` as ``doctor.registers`` walks it (``schema.entries_of``, kind ``review-report``): every component a
    real directory that can be listed; absent is no fault. The fault is ``(object, reason)``, the object the component the walk
    faults in, or the directory that cannot be listed (F-20261211-4a2u, E1)."""
    _present, fault, where = _walk_fault(root, rel.split("/"), "directory")
    return _unreadable_fault(root, rel) if fault is None else (where, fault)


def _within(real: str, base: str) -> bool:
    """``real`` is ``base`` or lies below it (both resolved)."""
    return real == base or real.startswith(base.rstrip(os.sep) + os.sep)


def _escape_fault(root: str, rel: str) -> Optional[tuple]:
    """``paths.specs`` and ``paths.plans`` as ``doctor.indexes`` reads them (``index._inside_root``): the directory with every
    link resolved lies in the resolved root. The fault is ``(object, reason)``: the object is the first component whose own
    resolved path lies outside the root (a link above ``rel`` is the one object of every key below it), or ``rel`` when no
    component above it does."""
    base = os.path.realpath(root)
    parts = rel.split("/")
    if _within(os.path.realpath(os.path.join(root, *parts)), base):
        return None
    obj = rel
    for i in range(1, len(parts)):
        if not _within(os.path.realpath(os.path.join(root, *parts[:i])), base):
            obj = "/".join(parts[:i])
            break
    return obj, "resolves outside the repository"


def _directory_fault(root: str, rel: str) -> Optional[tuple]:
    """``paths.specs`` and ``paths.plans``: ``_escape_fault``, then the listing ``index._md_files`` makes (F-20261211-4a2u, E1)."""
    return _escape_fault(root, rel) or _unreadable_fault(root, rel)


# (key, the doctor checks that FAIL, the judge): the path keys doctor reads from the file system. The state directories
# (``decisions``, ``findings``, ``plan_state``: registers and the index render; ``claims``, ``programs``: registers) are judged for
# the one fault ``_dir_plan`` does not see, a listing that fails; ``receipts`` and ``playbooks`` are never read by doctor.
_EXISTING = (("architecture", ("doctor.indexes",), _architecture_fault), ("index", ("doctor.registers",), _overview_fault),
             ("reviews", ("doctor.registers",), _reviews_fault), ("specs", ("doctor.indexes",), _directory_fault),
             ("plans", ("doctor.indexes",), _directory_fault),
             ("decisions", ("doctor.registers", "doctor.indexes"), _unreadable_fault),
             ("findings", ("doctor.registers", "doctor.indexes"), _unreadable_fault),
             ("claims", ("doctor.registers",), _unreadable_fault),
             ("plan_state", ("doctor.registers", "doctor.indexes"), _unreadable_fault),
             ("programs", ("doctor.registers",), _unreadable_fault))


_OBJECT_HEAD = re.compile(r"(.+?) \([^()]*\)(?: and (.+?) \([^()]*\))?")
_PARENT_TEXT = re.compile(r"parent (.+) is not a directory")


def _named_objects(reported: list, spaced: list) -> list:
    """The folded paths that the conflict lines ``reported`` name, for ``_doctor_existing`` (F-20261211-y6iv): the head before
    the first ``": "`` (``X``, ``X (what)``, or both paths of ``A (what) and B (what)``: ``_dir_plan``, ``_doctor_planned``,
    ``_doctor_layout``, ``_over_long`` and the managed lines) and the ``P`` of a ``parent P is not a directory`` text (the
    migrate lines, ``<target>: parent P is not a directory``, name ``P`` in their text, not in their head). A configured path
    that holds ``": "``, ``" ("`` or ``" and "`` (``spaced``) is one name (``_mask``), not cut at those separators."""
    names = []
    for line in reported:
        head, _, text = _mask(line, spaced).partition(": ")
        names.append(_fold(_unmask(head, spaced)))
        pair = _OBJECT_HEAD.fullmatch(head)
        if pair is not None:
            names.extend(_fold(_unmask(p, spaced)) for p in pair.groups() if p is not None)
        parent = _PARENT_TEXT.fullmatch(text)
        if parent is not None:
            names.append(_fold(_unmask(parent.group(1), spaced)))
    return names


def _unlabelled(lines: list, labelled: list, spaced: list) -> list:
    """F-20261215-yevn (the rest of F-20261213-usck's class; one line per object, F-20261211-y6iv; plan :8: "a line is dropped when the object is
    already named"; the step that runs first in ``_build`` keeps its line): ``lines`` (what a plan step that runs after ``_plan_hooks`` gives:
    ``_context_overlap`` for ``index`` and ``receipts``, ``_over_long``, the migrate move lines) without the lines that name an object a
    ``_plan_hooks`` line labels (``labelled``, ``_Extra.labelled``). A line names what ``_named_objects`` reads from it (its head, both paths of a
    pair head, and the ``P`` of ``parent P is not a directory``, as for the migrate lines); the objects are equal under ``_fold``, as
    ``_doctor_existing`` compares a labelled object (a label names its own object only, F-20261213-uyxs: a line of a different object below the
    labelled one stands). No line is dropped when no label was made (``git_hooks`` false, or ``_plan_hooks`` made none)."""
    labels = [_fold(p) for p in labelled]
    return [ln for ln in lines if not any(n in labels for n in _named_objects([ln], spaced))]


def _record_kind(root: str, cfg: dict, rel: str) -> Optional[str]:
    """The kind of the register file ``rel`` as ``gate_schema`` files it (the kind whose ``files`` items list it, or whose listing
    faults in ``rel``); ``None`` when no kind does or the schemas cannot be read."""
    try:
        loaded = schema.schemas()
        for kind in schema.KNOWN_KINDS:
            if kind not in loaded:
                continue
            try:
                found = [r for r, _ in schema.entries_of(loaded[kind], root, cfg)] + schema.expected_paths(loaded[kind], cfg)
            except schema.LayoutError as e:
                if e.rel == rel:
                    return kind
                continue
            if rel in found:
                return kind
    except (GateError, OSError):
        pass
    return None


_FIXED_WHAT = {"doctor.version": "framework_version", "doctor.ci": "CI workflow", "doctor.extras": "CI workflow",
               "doctor.claude-block": "managed block", "doctor.gitignore-block": "managed block",
               "doctor.generated-tracked": "generated file", "doctor.subagents": "settings", "doctor.input": "config",
               "doctor.context": "context"}  # the label of an object no ``paths.<k>`` names, by doctor check (Task 4d.4 part B, child 2a)


def _what(root: str, cfg: dict, obj: str, ln) -> str:
    """The label of the line ``ln`` of ``doctor.existing`` about ``obj`` in the conflict line: a record by its kind, a hook by its
    name, the fixed label of the check otherwise."""
    if ln.id in ("doctor.registers", "doctor.indexes"):
        kind = _record_kind(root, cfg, obj)
        return "%s record" % kind if kind is not None else ("register" if ln.id == "doctor.registers" else "index input")
    if ln.id == "doctor.githooks.hooks-path":
        return "git config"
    name = ln.id[len("doctor.githooks."):]
    if ln.id.startswith("doctor.githooks."):
        return "git hook" if name in githooks.NAMES and obj.rsplit("/", 1)[-1] == name else "git hooks directory"
    return _FIXED_WHAT.get(ln.id, ln.id)


def _existing_lines(root: str, cfg: dict, writes: list, installs: list, judged: bool, faulted: bool, out: list, reported: list,
                    labelled: list) -> list:
    """Q-CFG30-1 (b), Q-CFG33-1 (a) (FR1-c child 2a1): the conflict lines for the FAIL lines ``doctor.existing`` gives on the tree
    as ``apply`` will leave it (``writes``: the files init writes; ``installs``: the hooks init installs), after every kept judge.
    One line per object, ``"%s (%s): %s; doctor refuses this repository state (%s)"``: the label is each ``paths.<k>`` key whose
    value is the object, else the fixed label of the doctor check; the reason is doctor's with a leading ``<object>: `` removed;
    both and the checks are joined after a dedup. Objects go by ascending path depth; an object an earlier line names (``reported``
    and ``out``, the lines so far), or lies below, or whose line ``_plan_hooks`` labels (``labelled``), gets none. The follow-on
    ``generated-tracked`` line of a failing index render is dropped (its object has the ``indexes`` line), and with the hooks
    refused (``judged`` false: ``_plan_hooks`` has its line) so are the hook lines, and the ``core.hooksPath`` line when a kept judge
    refused the hooks directory (``faulted``). An ``indexes`` or ``extras`` read that doctor attributes to a path below a link or a
    non-directory is the object the walk faults in, as the kept judges name it."""
    planned = {w.path: (w.text.encode("utf-8") if w.kind == "file" else None) for w in writes}
    grouped: dict = {}
    keys: dict = {}
    for key, value in cfg["paths"].items():
        keys.setdefault(value, []).append("paths." + key)
    labels = [_fold(p) for p in labelled]
    for obj, ln in doctor.existing(root, planned, frozenset(installs)):
        if ln.id == "doctor.generated-tracked" and ln.reason == doctor.FAILED_INDEXES:
            continue
        if (not judged and ln.id.startswith("doctor.githooks.")) or _fold(obj) in labels:
            continue
        if faulted and ln.id == "doctor.githooks.hooks-path":
            continue  # the hooks directory the path names has its line already: one fault, one line
        head = obj
        if ln.id == "doctor.indexes":  # an unnormalised head below a configured path (``p/``, ``p//x``, ``p/./x``, ``p/../x``) is no path on disk: doctor maps it to the config, and the line names it by its head
            cut = ln.reason.split(": ", 1)[0]
            if obj == doctor.CONFIG and any(cut.startswith(v + "/") for v in keys):
                head = cut
        if ln.id in ("doctor.indexes", "doctor.registers", "doctor.extras") and (
                head in keys or head == CI_PATH or any(head.startswith(v + "/") for v in keys)):
            present, fault, where = _walk_fault(root, head.split("/"), "file")  # the component the read faults in is the object
            obj = where if fault is not None and where else head
        if _fold(obj) in labels:  # the object a ``_plan_hooks`` line names by a label (7aw3): that line stands
            continue
        what, reasons, checks = grouped.setdefault(obj, ([], [], []))
        what.extend(keys.get(obj) or [_what(root, cfg, obj, ln)])
        reasons.append(ln.reason[len(head) + 2:] if ln.reason.startswith(head + ": ") else ln.reason)
        checks.append(ln.id)
    spaced = _spaced(cfg["paths"].values())
    names = _named_objects(reported + out, spaced)
    lines: list = []
    for obj in sorted(grouped, key=lambda o: o.count("/")):  # stable: doctor's order within a depth
        if _is_reported(obj, names):
            continue
        what, reasons, checks = grouped[obj]
        lines.append("%s (%s): %s; doctor refuses this repository state (%s)" % (
            obj, ", ".join(dict.fromkeys(what)), "; ".join(dict.fromkeys(reasons)), ", ".join(dict.fromkeys(checks))))
        names.extend(_named_objects(lines[-1:], spaced))
    return lines


def _doctor_existing(root: str, cfg: dict, version: str, answers: dict, hooks: bool, reported: list, labelled: list,
                     writes: list = (), installs: list = ()) -> list:
    """F-20261210-58db (owner answer Q-CFG21-1 (a), 2026-12-10: "init refuses up front what doctor would FAIL, with its
    matrix cells"): one conflict line for each existing object ``apply``'s doctor FAILs on although the plan accepted it. The
    objects are the hooks directory (``hooks`` true: judged here; false: ``_plan_hooks`` refused it already) and the path keys
    doctor reads from the file system (``_EXISTING``: the doctor check named in the line). One line per object
    (F-20261211-y6iv, F-20261211-ijdr F5): ``reported`` is every conflict line the plan already holds, the migrate lines
    included; a path that ``_named_objects`` finds named there, or that lies below such a path, or that holds a character
    outside ASCII (D1's line), gets none, and the hooks directory counts as named once its line is out. A fault is named by
    its object: the component the file system walk faults in (a symlinked parent of several keys is one object, one line
    naming the keys below it and every doctor check) or the path itself. ``specs`` and ``plans`` of two spellings that are
    one directory through a link, and fault in no other way, get one line (``doctor.indexes``: ``index._same_dir``). An
    object ``doctor`` does not FAIL on is not named. F-20261211-4a2u (review 1 F3, the non-hooks members): the state
    directories ``doctor`` lists, the content of ``context.yml`` and ``INDEX.md`` (judged by the validators ``doctor`` calls on
    the same bytes) and the CI workflow file (``doctor.extras``, whatever ``ci`` says) are objects too, and so is a parent of
    the workflow that is a link or no directory (fix round 1 part b2: the object is the parent). Also part b2: a hooks directory
    ``doctor`` cannot open (mode 000) or finds in the common git directory (``core.hooksPath`` of a linked worktree), a hook entry
    that is no shim beside a valid one when ``git_hooks`` is false (``_hook_entry_faults``), and a generated workflow that
    ``doctor.ci`` FAILs on when ``ci`` is false (``_workflow_fault``). F-20261213-7aw3: ``labelled`` holds the objects a line of
    ``_plan_hooks`` names by a label, not by its path (``githooks.<name>: foreign``: the hook file; ``core.hooksPath is set`` and the
    absolute ``<hooks>: exists and is not a directory``: the hooks directory); a fault whose object is one of them gets no line.
    F-20261213-uyxs: the label names that object only; a different object below it keeps its own line."""
    out = []
    paths = cfg["paths"]
    names = _named_objects(reported, _spaced(paths.values()))
    labels = [_fold(p) for p in labelled]
    found = None
    if hooks:
        found = _hooks_fault(root)
        if found is not None and not _is_reported(found[0], names):  # ``_dir_plan`` names ``.git`` or ``.git/hooks`` itself
            out.append(found[1])
            names.append(_fold(found[0]))  # a key below the hooks directory is no second line
        elif found is None and not answers["git_hooks"]:  # with git_hooks true ``_plan_hooks`` already refuses a foreign hook
            for shown, line in _hook_entry_faults(root):
                if not _is_reported(shown, names):  # ``_dir_plan`` may name the entry (a state directory configured there)
                    out.append(line)
                    names.append(_fold(shown))
    faults: dict = {}
    faulted = set()

    def note(where: str, label: str, reason: str, checks: tuple) -> None:
        if _fold(where) in labels:  # the fault's own object is the one a ``_plan_hooks`` label names (7aw3, uyxs)
            return
        keys, reasons, names_ = faults.setdefault(where, ([], [], []))
        keys.append(label)
        reasons.append(reason)
        names_.extend(checks)
    context_row = ("context", ("doctor.context",), lambda r, v: _context_fault(r, v, cfg))  # its judge reads the plan's config
    for key, check, judge in _EXISTING + (context_row,):
        value = paths[key]
        if _outside_ascii(value) or _is_reported(value, names):
            continue
        fault = judge(root, value)
        if fault is not None:
            note(fault[0], "paths." + key, fault[1], check)
            faulted.add(value)
    if not _is_reported(CI_PATH, names):  # ``doctor._Ci`` reads the workflow whatever ``ci`` says (F-20261211-4a2u, E2)
        fault = _workflow_fault(root, cfg, version, answers["ci"])
        if fault is not None:  # the file itself or the parent the walk faults in (``doctor._read_bytes`` refuses both), or D
            note(fault[0], "CI workflow", fault[1], (fault[2],))
    for where, (keys, reasons, checks) in faults.items():
        out.append("%s (%s): %s; doctor refuses this repository state (%s)"
                   % (where, ", ".join(keys), "; ".join(dict.fromkeys(reasons)), ", ".join(dict.fromkeys(checks))))
    specs, plans = paths["specs"], paths["plans"]
    if specs != plans and not faulted & {specs, plans}:  # equal spellings are ``_doctor_layout``'s line
        try:
            same = os.path.samefile(os.path.join(root, *specs.split("/")), os.path.join(root, *plans.split("/")))
        except OSError:
            same = False  # one is absent: not the same as anything (``index._same_dir``)
        if same:
            out.append("%s (paths.specs) and %s (paths.plans): one directory; doctor refuses this layout (doctor.indexes)"
                       % (specs, plans))
    out.extend(_existing_lines(root, cfg, writes, installs, hooks, found is not None, out, reported, labelled))  # Q-CFG33-1 (a): the catch-all, last
    return out


_NAME_MAX = 255  # bytes in a component: macOS NAME_MAX, the same limit on every platform
_JOINED_MAX = 1023  # bytes in a path joined to the root: macOS PATH_MAX 1024 less its NUL, the same limit on every platform


def _over_long(root: str, paths: dict, dirs: list, files: list) -> list:
    """Q-CFG21-1 (a) (owner answer 2026-11-29: "init refuses up front the path configs that doctor would FAIL (fail
    closed)"; plan :4094: init lists every conflict and writes nothing; F-20261206-uxf6, controller decision, run 24): one
    conflict line for each configured ``paths.*`` value (``paths``) and each directory (``dirs``) or file (``files``, the
    hook files too) the plan creates or writes whose path has a component over 255 bytes or, joined to ``root``, is over
    1023 bytes: a file system refuses it (``ENAMETOOLONG``) at the first ``lstat`` or ``mkdir``, after ``plan`` accepted it
    and ``apply`` wrote the rest. One closed rule for every platform, so a layout accepted on Linux is accepted on macOS.
    Lengths are the bytes of the file system encoding. A planned path equal to a configured value, or already named, is not
    named again; a path with both faults gets the component line. The configured spelling is shown, the key or the
    planned kind in parentheses."""
    items = [(v, "paths." + k) for k, v in paths.items()]
    named = set(paths.values())
    for planned, what in ((dirs, "planned directory"), (files, "planned file")):
        for p in planned:
            if p not in named:
                named.add(p)
                items.append((p, what))
    out = []
    for path, what in items:
        if max(len(c) for c in os.fsencode(path).split(b"/")) > _NAME_MAX:
            fault = "a component holds more than 255 bytes"
            why = "NAME_MAX"
        elif len(os.fsencode(os.path.join(root, path))) > _JOINED_MAX:
            fault = "the path joined to the root holds more than 1023 bytes"
            why = "PATH_MAX"
        else:
            continue
        out.append("%s (%s): %s; init refuses the path on every platform (%s)" % (path, what, fault, why))
    return out


def _hooks_dir_blocked(hooks: str) -> bool:
    """CD17: the hooks directory exists as a link or as anything but a directory (``lstat``, never followed)."""
    return os.path.lexists(hooks) and (os.path.islink(hooks) or not os.path.isdir(hooks))


def _plan_hooks(root: str, answers: dict, conflicts: list, notes: list, extra: _Extra) -> None:
    fw = githooks.framework_dir()
    hooks = gitinfo.hooks_dir(root)
    extra.hooks_dir = hooks
    named = _named_objects(conflicts, _spaced(extra.cfg["paths"].values()))  # the objects the steps before this one name (``_dir_plan``, managed)

    def label(text: str, obj: str) -> None:
        """F-20261213-usck (one line per object, F-20261211-y6iv; the step that runs first in ``_build`` keeps its line): ``text`` labels
        ``obj`` (a hook file or the hooks directory) and stands unless an earlier line names that very object (equal, as ``_doctor_existing``
        compares the labelled objects: a label names its own object only, F-20261213-uyxs, so the line of a hook file or of the hooks
        directory below a named parent stands). The object is labelled for the steps that run after this one either way: ``_context_overlap``
        for ``index`` and ``receipts``, ``_doctor_planned``, ``_over_long``, the migrate move lines (F-20261215-yevn, ``_unlabelled``) and
        ``_doctor_existing`` leave out their line for it."""
        shown = _shown(root, obj)
        if _fold(shown) not in named:
            conflicts.append(text)
        extra.labelled.append(shown)
    value = githooks._hooks_path(root)
    if value is not None:
        label("core.hooksPath is set (%s); unset it to install the hooks" % value, hooks)  # the hooks directory (git's ``--git-path hooks``), by its setting
        extra.hooks_refused = True
        return
    if _hooks_dir_blocked(hooks):
        label("%s: exists and is not a directory" % hooks, hooks)  # the line shows the absolute path
        extra.hooks_refused = True
        return
    try:
        res = githooks.status(root, fw)
    except GateError as e:
        raise _input(e) from None
    foreign = []
    for line in res.lines:
        if line.status == "FAIL":
            state = line.reason
            name = line.id.split(".", 1)[1]
            if state == "foreign":
                label("githooks.%s: foreign" % name, os.path.join(hooks, name))
                foreign.append(name)
            elif state == "missing":
                extra.hooks.append(name)
            # any other FAIL state (stale): no write and no note here; ``doctor.existing`` refuses it (FR1-c 2a1)
    extra.hook_names = [n for n in githooks.NAMES if n not in foreign]
    try:
        main = gitinfo.main_worktree(root)
    except GateError:
        main = None
    if main is not None and os.path.realpath(main) != os.path.realpath(root):
        notes.append("hooks go to %s, shared by every worktree of this repository" % hooks)


def _d1_only(lines: list) -> InitPlan:
    """The plan of D1's lines alone, for a later source that refused (raised) on a layout D1 already refuses."""
    return InitPlan(writes=[], conflicts=lines, settings=None, moves=[], host_calls=[], notes=[])


def _build(root: str, answers: dict) -> tuple:
    """``(InitPlan, _Extra)``; ``root`` is a checked real top level."""
    cfg, initialised = _load_config(root)
    answers = _validated(answers, cfg, initialised)
    all_moves, move_conflicts, move_notes = _doc_plan(root, cfg)
    if ("migrate" in answers) != bool(all_moves):  # P:4132: ``migrate`` is asked exactly when documents are tracked
        reason = ("migrate: no superpowers documents are tracked" if "migrate" in answers
                  else "migrate: required key is missing (superpowers documents are tracked)")
        raise InitError("init.answers", reason)
    non_ascii: list = []
    try:
        version = plugin.version(plugin.framework_dir())
        writes: list = []
        notes: list = []
        conflicts: list = []
        extra = _Extra()
        extra.cfg = cfg
        non_ascii = _ascii_paths(cfg["paths"])  # D1: its lines head the list; every other source still runs (plan :4094)
        extra.migrate = answers.get("migrate") is True and not initialised  # Q13: no migration on an initialised repository
        if not initialised:
            text = _config_text(answers, version)
            writes.append(managed.Write(config.CONFIG_PATH, text, "file"))
            extra.config_path = config.CONFIG_PATH
            cfg = extra.cfg = _planned_config(root, text)  # U1: every step below reads the config ``doctor`` reads after apply
        paths = []
        for key in STATE_KEYS:
            if cfg["paths"][key] not in paths:
                paths.append(cfg["paths"][key])
        extra.dirs, dir_conflicts = _dir_plan(root, paths)
        if extra.config_path:
            extra.dirs = [d for d in extra.dirs if d != ".strict-delivery"]
        _plan_block(root, "claude-block", templates.claude_block_body(cfg), writes)
        _plan_block(root, "gitignore-block", templates.gitignore_block_body(cfg), writes)
        if _fold(cfg["paths"]["decisions"]) == _fold(cfg["paths"]["findings"]):  # decision U-3 (a), F-20261125-38fh
            raise _input("two ignore lines are equal: %s/index.yml" % cfg["paths"]["findings"])
        if answers["ci"]:  # U1: the body, and the note that compares a present workflow with it, come from the planned config
            fw = plugin.framework_dir()
            try:
                pin = templates.ci_pin(version, _framework_sha())
            except GateError as e:
                raise InitError("init.answers", "ci: %s; answer ci: false until v0.1.0" % e) from None
            body = templates.ci_workflow(cfg, pin, plugin.repository_slug(fw))
            state = managed._inspect(root, CI_PATH)
            if state[0] == "text" and managed.is_generated(state[1]):
                if state[1] != body:
                    notes.append("%s: present at version %s; run /strict-delivery:upgrade"
                                 % (CI_PATH, templates.pin_of(state[1]) or "unknown"))
            else:
                writes.append(managed.Write(CI_PATH, body, "file"))
        settings, set_conflicts, set_write = _settings_change(root, answers["subagents"])
        if set_write is not None:
            writes.append(set_write)
        extra.context_path = cfg["paths"]["context"]
        planned_files = [config.CONFIG_PATH, "CLAUDE.md", ".gitignore", SETTINGS] + ([CI_PATH] if answers["ci"] else [])
        # H5 (F-20261125-5bb3): a state directory equal to or below a planned file; config.yml is _dir_plan's own
        # conflict (a present file when initialised; the defaults never overlap it otherwise)
        dir_conflicts = dir_conflicts + _state_overlap(paths, planned_files[1:], dir_conflicts)
        overlap = _context_overlap(extra.context_path, paths, planned_files, cfg["paths"]["state"])
        if overlap:  # H5: no write is planned for a path equal to or nested with another planned path
            spaced = _spaced([*paths, extra.context_path])
            names = _reported_names(dir_conflicts, spaced)  # iu7y: an existing context file under a state key is _dir_plan's line
            dir_conflicts = dir_conflicts + [c for c in overlap if not _is_reported(_head_of(c, spaced), names)]
        elif not _outside_ascii(extra.context_path) and managed._inspect(root, extra.context_path)[0] != "text":
            # CX1, CX2: a present file is never rewritten; a non-ASCII context is D1's line (managed.plan would raise on its
            # path and end the sources after it: F-20261206-dzkm, plan :4094)
            writes.append(managed.Write(extra.context_path, templates.render(CONTEXT_TEMPLATE, {}), "file"))
        actions, m_conflicts = managed.plan(root, writes, version)
        # write order: config, directories, blocks, CI, settings, hooks (PL3)
        config_c = [c for c in m_conflicts if c.startswith(config.CONFIG_PATH + ": ")]
        conflicts = non_ascii + config_c + dir_conflicts + [c for c in m_conflicts if c not in config_c] + set_conflicts
        conflicts = list(dict.fromkeys(conflicts))  # PO2: one line per conflict, first place kept
        if answers["git_hooks"]:
            _plan_hooks(root, answers, conflicts, notes, extra)
            if extra.hook_names:  # H5: every hook init plans or keeps is a planned file (ninr; jmqe: installed too)
                conflicts.extend(_hook_overlap(root, extra.context_path, extra.hooks_dir, extra.hook_names))
                hooks_rel = os.path.relpath(extra.hooks_dir, root)
                conflicts.extend(_state_overlap(paths, [hooks_rel + "/" + n for n in extra.hook_names], conflicts))
        cfg_spaced = _spaced(cfg["paths"].values())
        for key in ("index", "receipts"):  # U-1: the two keys that only feed .gitignore are compared like the context
            value = cfg["paths"][key]
            conflicts.extend(_unlabelled(_context_overlap(value, paths, planned_files + ([] if overlap else [extra.context_path]),
                                                          cfg["paths"]["state"]), extra.labelled, cfg_spaced))  # a context in conflict is no planned file; F-20261215-yevn: one line per object
            if extra.hook_names:
                conflicts.extend(_hook_overlap(root, value, extra.hooks_dir, extra.hook_names))
        conflicts.extend(_doctor_layout(cfg["paths"]))  # Q-CFG21-1 (a): a layout whose written tree doctor FAILs
        hooks_rel = os.path.relpath(extra.hooks_dir, root) if extra.hook_names else ""
        hook_files = [hooks_rel + "/" + n for n in extra.hook_names if not hooks_rel.startswith("..")]
        git_dirs = [d for d in (".git", ".git/hooks") if os.path.isdir(os.path.join(root, d))]
        conflicts.extend(_doctor_planned(cfg["paths"], planned_files + hook_files, git_dirs, conflicts, extra.labelled))  # the same, cause (b)
        over_long = _over_long(root, cfg["paths"], extra.dirs, planned_files + hook_files
                               + [os.path.join(extra.hooks_dir, n) for n in extra.hook_names if hooks_rel.startswith("..")])
        conflicts.extend(_unlabelled(over_long, extra.labelled, cfg_spaced))  # F-20261215-yevn: one line per object
        if extra.migrate:
            moves = list(all_moves)
            conflicts.extend(_unlabelled(move_conflicts, extra.labelled, cfg_spaced))  # F-20261215-yevn: one line per object
            notes.extend(move_notes)
            state_dirs = [cfg["paths"][k] for k in ("decisions", "findings", "claims", "plan_state", "programs")]
            changes = []
            try:
                changes, rewrite_notes, rewrite_conflicts = docmove.rewrites(root, moves, state_dirs)
                conflicts.extend(rewrite_conflicts)
                notes.extend(rewrite_notes)
            except GateError:
                if not move_conflicts:  # a name ``plan_moves`` refused, ``rewrites`` refuses too: that is reported alone
                    raise
            # No target-versus-planned-path compare: ``migrate`` runs only on an uninitialised repository (Q13), whose
            # ``cfg`` is the planned config, whose paths are the defaults', so no target equals, holds or lies below a path init
            # plans (the matrix's "docs" cell)
            src_of = {dst: src for src, dst in moves}
            for path, new in changes:
                old = docmove._read_text(root, src_of.get(path, path))
                extra.rewrite_diffs.append((src_of.get(path, path), path, old[1] if old[0] == "text" else "", new))
        else:
            moves = []
        # F-20261210-58db, last: it judges the existing objects against every line above, the migrate lines included (y6iv)
        conflicts.extend(_doctor_existing(root, cfg, version, answers, not extra.hooks_refused, conflicts, extra.labelled,
                                          writes, extra.hooks))
        conflicts[:] = dict.fromkeys(conflicts)  # PO2 after the hook, key and move compares
        host_calls, host_error = [], None
        if initialised and (answers["protect_base"] or answers.get("migrate") is True):
            notes.append("initialised repository: document migration and branch protection are not offered")  # Q13
        elif answers["protect_base"] and not conflicts:
            host_calls, host_error = _host_plan(root, answers["base_branch"], notes)
    except InitError:
        if non_ascii:  # a later source refused (its own error, not a conflict line): D1's lines stay, nothing is accepted
            return _d1_only(non_ascii), extra
        raise
    except GateError as e:
        if non_ascii:
            return _d1_only(non_ascii), extra
        raise _input(e) from None
    except schema.SchemaError as e:
        if non_ascii:
            return _d1_only(non_ascii), extra
        raise _input(e) from None
    order = {w.path: i for i, w in enumerate(writes)}
    if conflicts:
        actions = []
        writes = []
        extra.dirs = []
        extra.hooks = []
    extra.actions = sorted(actions, key=lambda a: order[a[0]])
    for path, new in extra.actions:
        state = managed._inspect(root, path)
        extra.diffs.append((path, state[1] if state[0] == "text" else "", new))
    plan = InitPlan(writes=writes, conflicts=conflicts, settings=settings, moves=moves, host_calls=host_calls,
                    notes=notes, host_error=host_error)
    return plan, extra


def _host_plan(root: str, branch: str, notes: list) -> tuple:
    """``(calls, host_error)`` for ``protect_base`` true on an uninitialised repository: no GitHub remote is a note and
    no call (P:4712); a ``HostError`` of the reads is returned, not raised (Q12); a protected base gets no call and a
    note per missing setting (owner Q-4d2-9 (1)). A branch ``host`` refuses is its ``GateError`` (Q14), no ``gh`` call."""
    slug = host.github_remote(root)
    if slug is None:
        notes.append("no GitHub remote recognised; branch protection is not offered")  # CD16: never the URL
        return [], None
    try:
        state = host.read_state(root, slug, branch)
        calls = host.calls(state, slug, branch)
    except host.HostError as e:
        return [], str(e)
    if state["protected"]:
        notes.extend("protection of %s on %s: %s" % (branch, slug, text) for text in host.missing(state))
    return calls, None


def plan_init(root: str, answers: dict) -> InitPlan:
    """The plan for ``root`` and ``answers``; writes nothing."""
    if type(answers) is not dict:
        raise InitError("init.answers", "answers: must be a mapping")
    return _build(_check_root(root), answers)[0]


# ----------------------------------------------------------------------------------------------------- output
def _lines_kept(text: str) -> list:
    """Lines split on ``"\\n"`` only, each keeping its newline, so a last line without one differs from the same line
    with one (PO5); difflib invents no ``\\ No newline`` marker."""
    parts = text.split("\n")
    out = [p + "\n" for p in parts[:-1]]
    if parts[-1] != "":
        out.append(parts[-1])
    return out


def _diff_text(path: str, old: str, new: str, old_path: Optional[str] = None) -> str:
    out = []
    for i, line in enumerate(difflib.unified_diff(_lines_kept(old), _lines_kept(new),
                                                  "a/" + (path if old_path is None else old_path), "b/" + path,
                                                  lineterm="")):
        if i >= 2 and line[:1] in (" ", "+", "-"):
            line = line[:-1] if line.endswith("\n") else line
        out.append(safe_text(line) + "\n")
    return "".join(out)


def _out(text: str) -> None:
    sys.stdout.write(text)


def _idle(plan: InitPlan, extra: _Extra) -> bool:
    return not (extra.actions or extra.dirs or extra.hooks or plan.moves or extra.rewrite_diffs or plan.host_calls)


def _call_lines(argv: list) -> list:
    """CD23: a host call as one ``shlex.join`` line, then the PUT's body as a second line."""
    out = ["call: %s\n" % safe_text(shlex.join(argv))]
    if argv[2:4] == ["-X", "PUT"]:
        out.append("body: %s\n" % safe_text(host.body_text()))
    return out


def _plan_json(plan: InitPlan, extra: _Extra) -> str:
    """``plan --json`` (CD23): the facts of the text form. ``moves`` is a list of ``[src, dst]``, ``rewrites`` of
    ``{path, diff}``, ``notes`` of ``str``, ``host_calls`` of argv lists."""
    doc = {"writes": [{"path": p, "diff": _diff_text(p, old, new)} for p, old, new in extra.diffs],
           "mkdirs": list(extra.dirs), "hooks": [os.path.join(extra.hooks_dir, n) for n in extra.hooks],
           "moves": [[src, dst] for src, dst in plan.moves],
           "rewrites": [{"path": new_path, "diff": _diff_text(new_path, old, new, old_path)}
                        for old_path, new_path, old, new in extra.rewrite_diffs],
           "notes": list(plan.notes), "host_calls": [list(c) for c in plan.host_calls],
           "host_error": plan.host_error}
    return json.dumps(doc, indent=2) + "\n"


def _show_plan(plan: InitPlan, extra: _Extra) -> None:
    if _idle(plan, extra):
        _out("no changes\n")
        for n in plan.notes:
            _out("note: %s\n" % safe_text(n))
        return
    for path, old, new in extra.diffs:
        if path == config.CONFIG_PATH:
            _out(_diff_text(path, old, new))
    for d in extra.dirs:
        _out("mkdir %s/\n" % safe_text(d))
    for path, old, new in extra.diffs:
        if path != config.CONFIG_PATH:
            _out(_diff_text(path, old, new))
    for name in extra.hooks:
        _out("hook %s\n" % safe_text(os.path.join(extra.hooks_dir, name)))
    for src, dst in plan.moves:
        _out("move %s -> %s\n" % (safe_text(src), safe_text(dst)))
    for old_path, new_path, old, new in extra.rewrite_diffs:
        _out(_diff_text(new_path, old, new, old_path))
    for argv in plan.host_calls:
        for line in _call_lines(argv):
            _out(line)
    for n in plan.notes:
        _out("note: %s\n" % safe_text(n))


def _fail(ident: str, parts: list, as_json: bool = False) -> None:
    for part in parts:
        if as_json:  # CD23: the same fact as ``FAIL <id>: <reason>``
            _out(json.dumps({"id": ident, "status": "FAIL", "reason": safe_text(part)}) + "\n")
        else:
            _out("FAIL %s: %s\n" % (ident, safe_text(part)))


# ------------------------------------------------------------------------------------------------------- apply
def _apply(root: str, plan: InitPlan, extra: _Extra, written: list) -> list:
    def group(paths: tuple) -> None:
        for act in [a for a in extra.actions if a[0] in paths]:  # one at a time: ``written`` keeps every file written
            written.extend(managed.apply(root, [act]))

    def failed(path: str, verb: str, e: OSError) -> GateError:
        return GateError("%s: %s (%s)" % (path, verb, e.strerror or type(e).__name__))
    problems = []  # AP3: every block action is re-checked before the first write, and again before its own write
    for path, new in [a for a in extra.actions if a[0] in ("CLAUDE.md", ".gitignore")]:
        reason = managed._recheck(root, path, new)
        if reason is not None:
            problems.append("%s: %s" % (path, reason))
    if problems:
        raise GateError("apply refused: " + "; ".join(problems))
    group((config.CONFIG_PATH,))
    for d in extra.dirs:
        path = os.path.join(root, d)
        _, conflicts = _dir_plan(root, [d])  # H4: a component may have turned into a link since the plan
        if conflicts:
            raise GateError(conflicts[0])
        if os.path.lexists(path):
            continue
        try:
            os.mkdir(path)
        except OSError as e:
            raise failed(d, "cannot create", e) from None
        written.append(d + "/")
    group(("CLAUDE.md", ".gitignore"))
    group((CI_PATH,))
    group((SETTINGS,))
    group((extra.context_path,))
    fw = githooks.framework_dir()
    for name in extra.hooks:
        hook = os.path.join(extra.hooks_dir, name)
        if _hooks_dir_blocked(extra.hooks_dir):  # H4: the hooks directory may have turned into a link
            raise GateError("%s: exists and is not a directory" % extra.hooks_dir)
        try:
            os.makedirs(extra.hooks_dir, exist_ok=True)
        except OSError as e:
            raise failed(extra.hooks_dir, "cannot create", e) from None
        try:
            githooks._write(hook, githooks.shim(name, fw))
        except OSError as e:
            raise failed(hook, "cannot write", e) from None
        written.append(hook)
    return written


def _status(root: str) -> str:
    p = gitinfo._run(root, "status --porcelain", _STATUS_ARGS, opts=gitinfo.FSMONITOR_OFF,
                     extra_env={"GIT_OPTIONAL_LOCKS": "0"})
    return gitinfo._text(p.stdout, "status --porcelain")


# -------------------------------------------------------------------------------------------------------- main
def _parser(sub: str) -> _GateParser:
    p = _GateParser(prog="init " + sub, add_help=True)
    for f in ("--root", "--answers"):
        p.add_argument(f, default=None, action="append")
    p.add_argument("--json", action="store_true")
    return p


def _migrate_and_protect(root: str, plan: InitPlan, extra: _Extra, as_json: bool) -> bool:
    """After the file writes: the moves and rewrites (Q16: recomputed from the written texts), then the host calls
    (CD21), stopping at the first failure. ``False`` after a ``FAIL`` line, which is printed here."""
    if plan.moves:
        try:
            state_dirs = [extra.cfg["paths"][k] for k in ("decisions", "findings", "claims", "plan_state", "programs")]
            moves, conflicts, _notes = docmove.plan_moves(root, extra.cfg)
            changes, rconf = [], []
            if not conflicts:
                changes, _rnotes, rconf = docmove.rewrites(root, moves, state_dirs)
            if conflicts or rconf:
                raise GateError("; ".join(conflicts + rconf))
            docmove.apply_moves(root, moves, changes)
        except GateError as e:
            _fail("init.migrate", [str(e)], as_json)
            return False
    if plan.host_error is not None:
        _fail("init.protection", [plan.host_error], as_json)
        return False
    for argv in plan.host_calls:
        try:
            host.run(root, argv)
        except GateError as e:
            _fail("init.protection", [str(e)], as_json)
            return False
    return True


def _run(sub: str, ns) -> int:
    root = ns.root[0]
    try:
        real = _check_root(root)
        if sub == "questions":
            q = questions(real)
            _out(json.dumps(q, indent=2) + "\n" if ns.json else _questions_text(q))
            return 0
        _cfg, _init = _load_config(real)
        answers = load_answers(ns.answers[0])
        plan, extra = _build(real, answers)
    except InitError as e:
        _fail(e.ident, e.parts, ns.json)
        return 1
    except GateError as e:
        _fail("init.input", [str(e)], ns.json)
        return 1
    if plan.conflicts:
        _fail("init.conflict", plan.conflicts, ns.json)
        return 1
    if sub == "plan":
        if plan.host_error is not None:  # Q12: ``plan`` cannot offer protection; nothing is written
            _fail("init.protection", [plan.host_error], ns.json)
            return 1
        if ns.json:
            _out(_plan_json(plan, extra))
        else:
            _show_plan(plan, extra)
        return 0
    if _idle(plan, extra):
        _out("no changes\n")  # PO6, IN3; the Q13 note of an initialised repository (``protect_base`` or ``migrate`` asked) follows it, as on ``plan`` (PO7)
    for n in plan.notes:
        _out("note: %s\n" % safe_text(n))
    written: list = []
    try:
        _apply(real, plan, extra, written)
    except (GateError, OSError) as e:
        _fail("init.write", [str(e) if isinstance(e, GateError) else "%s: %s" % (type(e).__name__, e.strerror)],
              ns.json)
        _out("written: %s\n" % safe_text(", ".join(written)))
        return 1
    ok = _migrate_and_protect(real, plan, extra, bool(ns.json))
    try:
        _out(_status(real))  # CD22: after a FAIL the listing still shows what stays
    except GateError as e:
        _fail("init.status", [str(e)], ns.json)
        return 1
    res = run_check("doctor", doctor.check, ["--root", real])  # F-B4p-16: after the writes, moves and host calls
    if ns.json:  # IA12 (A): one JSON object per doctor line, the ``_fail`` shape, no note; the exit is doctor's too
        for ln in res.lines:
            _out(json.dumps({"id": safe_text(ln.id), "status": ln.status, "reason": safe_text(ln.reason)}) + "\n")
    else:
        if not res.ok() and written:  # plan :4799: the note reports files this run wrote; none written, none reported
            _out(DOCTOR_NOTE)
        _out(doctor.format_lines(res))  # one printing function, as ``doctor.main`` (CD23, Q1)
    return 0 if ok and res.ok() else 1


def main(argv: list) -> int:
    """``python3 -m gates.tools.init``: 2 on a usage error, 1 on a refusal or conflict, 0 otherwise."""
    if type(argv) is list and all(type(a) is str for a in argv):
        args = list(argv)
    else:
        sys.stderr.write("init: argv must be a list of str\n")
        return 2
    sub = args[0] if args else ""
    if sub not in ("questions", "plan", "apply"):
        sys.stderr.write(USAGE)
        return 2
    try:
        ns = _parser(sub).parse_args(args[1:])
    except GateError:
        return 2
    if ns.root is None or len(ns.root) != 1 or (sub != "questions") != (ns.answers is not None) \
            or (ns.answers is not None and len(ns.answers) != 1):
        sys.stderr.write(USAGE)
        return 2
    return _run(sub, ns)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
