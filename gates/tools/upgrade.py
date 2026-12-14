"""Tool ``upgrade``: ``python3 -m gates.tools.upgrade <plan|apply> --root R [--profile P] [--hooks yes|no] [--ci yes|no]``
(Task 4e.1; child P1 built the plan side of steps 1 and 6, ``main`` and the ``plan`` output; child P2 steps 2-5).

``plan`` shows every change as a diff, a removal or a note, and writes nothing. ``apply`` (child A1) plans, refuses on a
conflict before anything runs (Q11 (a)), runs ``doctor`` and ``run_all``, writes, runs them again, prints the notes, the
git diff of what it wrote and the lines that are newly failing (plan :4853-4859).
The plan steps (plan :4872-4891): 1 the config, 2 records, 3 managed blocks, 4 the CI workflow, 5 the hook shims, 6 the
profile. Each step adds its rows to the ``UpgradePlan`` fields below.
Standard library only; Python 3.9 or newer.

Exit codes: 0 success, 1 a refusal or a conflict (``FAIL <id>: <reason>`` on stdout), 2 a usage error (stderr).
"""
from __future__ import annotations

import os
import re
import sys
from dataclasses import dataclass
from typing import Optional

from gates import run_all
from gates.lib import config, gitinfo, managed, migrations, plugin, profiles, schema, templates, yamlsub
from gates.lib.result import GateError, Result, run_check, safe_text
from gates.lib.store import Store
from gates.tools import doctor, githooks, init

USAGE = ("usage: python3 -m gates.tools.upgrade <plan|apply> --root R [--profile light|standard|strict] "
         "[--hooks yes|no] [--ci yes|no]\n")
ARGV_TEXT = "upgrade: argv: must be a list of str\n"
ROOT_TEXT = "root: must be a non-empty path without NUL"
COMMENT_TEXT = "migration changes more than the tag and the file has comments; migrate by hand"
FLAGS = ("--root", "--profile", "--hooks", "--ci")
YES_NO = ("yes", "no")
CHOICES = {"profile": profiles.PROFILES, "hooks": YES_NO, "ci": YES_NO}


class UpgradeError(GateError):
    """A refusal with the id of the ``FAIL`` line it prints; ``more`` holds the further ``(id, reason)`` lines of the
    same refusal (step 2 lists every file it refuses), ``lines`` all of them."""

    def __init__(self, ident: str, reason: str, more: tuple = ()) -> None:
        super().__init__(reason)
        self.ident = ident
        self.reason = reason
        self.lines = ((ident, reason),) + tuple(more)


def _input(reason: str) -> UpgradeError:
    return UpgradeError("upgrade.input", reason)


def _config(reason: str) -> UpgradeError:
    return UpgradeError("upgrade.config", reason)


@dataclass(frozen=True)
class UpgradePlan:
    """What ``upgrade`` would do. Every row is a tuple, so a step adds rows without reshaping the type:
    ``writes`` are ``(path, old, new)`` files written whole, in output order after the config (step 1 puts the config
    first; steps 3 and 4 add ``CLAUDE.md``, ``.gitignore`` and the workflow); ``records`` are ``(path, old, new)`` of step 2;
    ``removals`` are paths (steps 4 and 5); ``hooks`` are shim paths to install (step 5); ``conflicts`` and ``notes`` are
    texts. ``cfg`` is the merged config of the migrated file (what steps 2-5 read): with a conflict of step 6 it is the
    config as the file's profile loads it. A plan with a conflict writes nothing: its other rows are empty."""
    writes: tuple = ()
    records: tuple = ()
    removals: tuple = ()
    hooks: tuple = ()
    conflicts: tuple = ()
    notes: tuple = ()
    cfg: Optional[dict] = None


# ------------------------------------------------------------------------------------------------------ the arguments
def _exact(name: str, value: object, typ: type) -> None:
    if type(value) is not typ:
        raise GateError("%s: must be exactly %s" % (name, typ.__name__))


def _check_opts(opts: object) -> dict:
    """``opts`` when it is an exact ``dict`` of the keys ``profile``, ``hooks`` and ``ci`` with exact-``str`` or ``None``
    values inside their choices; else ``GateError`` (owner Q-RS4-1 (A))."""
    _exact("opts", opts, dict)
    for key, value in opts.items():
        if type(key) is not str:
            raise GateError("opts: keys must be exactly str")
        if key not in CHOICES:
            raise GateError("opts: unknown key '%s'" % safe_text(key))
        if value is None:
            continue
        if type(value) is not str:
            raise GateError("opts.%s: must be exactly str or None" % key)
        if value not in CHOICES[key]:
            raise GateError("opts.%s: must be one of %s" % (key, ", ".join(CHOICES[key])))
    return opts


def _parse(args: list):
    """``(sub, root, opts)``, or ``None`` for a usage error: the subcommand first and exact, then each of the four long
    options once, spelled in full, with one value (``--name value`` or ``--name=value``; a separate value does not start
    with ``-``)."""
    if not args or args[0] not in ("plan", "apply"):
        return None
    seen: dict = {}
    i = 1
    while i < len(args):
        token = args[i]
        if token.startswith("--") and "=" in token:
            name, value = token.split("=", 1)
            i += 1
        elif i + 1 < len(args) and not args[i + 1].startswith("-"):
            name, value = token, args[i + 1]
            i += 2
        else:
            return None
        if name not in FLAGS or name in seen:
            return None
        seen[name] = value
    if "--root" not in seen:
        return None
    opts = {key: seen.get("--" + key) for key in CHOICES}
    for key, value in opts.items():
        if value is not None and value not in CHOICES[key]:
            return None
    return args[0], seen["--root"], opts


# ---------------------------------------------------------------------------------------------------------- the root
def _root(root: str) -> str:
    """The real path of ``root`` when it is the top level of a repository outside the framework (init's check)."""
    if root == "" or "\x00" in root:
        raise _input(ROOT_TEXT)
    try:
        return init._check_root(root)
    except init.InitError as e:
        raise _input(e.reason) from None


# ------------------------------------------------------------------------------------------------ step 1: the config
def _core(line: str, first: bool) -> tuple:
    """``(bom, body, cr)`` of one line (split on ``"\\n"`` only): a BOM on the first line and a CR before the newline are
    set apart, so an edit keeps the line's own terminator (CD4)."""
    bom = "\ufeff" if first and line.startswith("\ufeff") else ""
    body = line[len(bom):]
    cr = "\r" if body.endswith("\r") else ""
    return bom, body[:len(body) - len(cr)], cr


def _is_key_line(body: str, key: str) -> bool:
    return body.startswith(key + ":") and body[len(key) + 1:len(key) + 2] in ("", " ", "\t")


def _edit_lines(text: str, edits: dict) -> str:
    """``text`` with the one column-0 line of each key in ``edits`` replaced by ``key: value``, the value's quote kept
    (CD5, CD6); every other byte stays. A key on no line at column 0 (a second one is a duplicate key, refused at the
    parse), or a line that holds a ``#`` after it (Q3 (a)), is refused ``upgrade.config``."""
    lines = text.split("\n")
    for key, value in edits.items():
        hits = [i for i, line in enumerate(lines) if _is_key_line(_core(line, i == 0)[1], key)]
        if len(hits) != 1:
            raise _config("%s: expected exactly one line at column 0, found %d" % (key, len(hits)))
        bom, body, cr = _core(lines[hits[0]], hits[0] == 0)
        rest = body[len(key) + 1:].strip(" \t")
        if "#" in rest:
            raise _config("%s: line holds a comment; edit it by hand" % key)
        quote = rest[0] if len(rest) >= 2 and rest[0] == rest[-1] and rest[0] in "\"'" else ""
        lines[hits[0]] = "%s%s: %s%s%s%s" % (bom, key, quote, value, quote, cr)
    return "\n".join(lines)


def _tag_error(tag: object, current: int, want: str) -> UpgradeError:
    """The refusal for a config tag that ``migrate`` did not carry to ``want`` (Q4 (a); plan :4881 for a gap)."""
    m = schema._TAG.fullmatch(tag) if type(tag) is str else None
    if m is None or m.group(1) != "config":
        return _config(str(config._bad("schema", "must be '%s'" % want)))
    digits = m.group(2)
    if len(digits) > len(str(current)) or int(digits) > current:  # int() only on text no longer than the current version
        return _config(str(config._bad("schema", "tag %s is newer than this plugin's %s" % (tag, want))))
    return UpgradeError("upgrade.migrate." + config.CONFIG_PATH, "no registered migration from %s" % tag)


def _load(root: str, text: str) -> dict:
    """The merged config of ``text`` as ``config.load`` merges and checks it (Q9 (a)); else ``upgrade.config``."""
    raw = text.encode("utf-8")
    try:
        return config.load_read(root, lambda: raw)
    except GateError as e:
        raise _config(str(e)) from None


def _emit(row: dict) -> str:
    try:
        return yamlsub.emit(row)
    except yamlsub.EmitError as e:
        raise _config("%s: %s" % (config.CONFIG_PATH, e)) from None


def _conflicts_of_profile(data: dict, keys: frozenset, profile: str) -> list:
    """Step 6 (plan :4885): a file key the new profile presets (``config.load``'s text, Q10 (a)); an ``overrides`` key
    that is not a policy key of the new profile, ``limits.*`` keys included (Q8 (a))."""
    found = []
    try:
        config._refuse_file_policy_keys(data, keys, profile)
    except GateError as e:
        found.append(str(e))
    overrides = data.get("overrides")
    if type(overrides) is dict:
        for key in overrides:
            if key not in keys:
                found.append("overrides.%s: not a policy key of profile %s" % (safe_text(key), profile))
    return found


def _plan_config(root: str, version: str, profile: Optional[str]) -> tuple:
    """``(old, new, cfg, conflicts)`` of step 1 (the config) and step 6 (``--profile``)."""
    try:
        state = managed._inspect(root, config.CONFIG_PATH)
    except managed.ManagedError as e:
        raise _config(str(e)) from None
    if state[0] == "absent":
        raise _config(config.MISSING)
    if state[0] == "conflict":
        raise _config("%s: %s" % (config.CONFIG_PATH, state[1]))
    text = state[1]
    raw = text.encode("utf-8")
    try:
        row = config._parsed(lambda: yamlsub.load_bytes(raw, config.CONFIG_PATH))
    except GateError as e:
        raise _config(str(e)) from None
    if type(row) is not dict:
        raise _config("%s: the top level must be a mapping" % config.CONFIG_PATH)
    for key in ("schema", "framework_version", "profile"):
        if key not in row:
            raise _config(str(config._bad(key, "required key is missing")))
    pinned = row["framework_version"]
    if type(pinned) is not str or pinned == "":
        raise _config(str(config._bad("framework_version", "must be a non-empty string")))
    current = migrations.current_version("config")
    want = "config/%d" % current
    migrated = migrations.migrate("config", row)
    if migrated["schema"] != want:
        raise _tag_error(row["schema"], current, want)
    reemit = {k: v for k, v in migrated.items() if k != "schema"} != {k: v for k, v in row.items() if k != "schema"}
    emitted = None
    if reemit:  # plan :4150: a migration that changes more than the tag; any "#" counts as a comment (Q3 (a))
        if "#" in text:
            raise _config(COMMENT_TEXT)
        emitted = dict(migrated, framework_version=version)
        pre = _emit(emitted)
    else:
        edits = {}
        if row["schema"] != want:
            edits["schema"] = want
        if pinned != version:
            edits["framework_version"] = version
        pre = _edit_lines(text, edits) if edits else text
    cfg = _load(root, pre)
    if profile is None or profile == cfg["profile"]:  # CD13: an equal profile is no edit and no note
        return text, pre, cfg, []
    try:
        keys = profiles.policy_keys(profiles.load(profile))
    except GateError as e:
        raise _input(str(e)) from None
    found = _conflicts_of_profile(migrated, keys, profile)
    if found:
        return text, pre, cfg, found
    new = _emit(dict(emitted, profile=profile)) if emitted is not None else _edit_lines(pre, {"profile": profile})
    return text, new, _load(root, new), []


# ----------------------------------------------------------------------------------------------- step 2: the records
MIGRATE = "upgrade.migrate."
SKIP_KINDS = ("config", "profile", "init-answers")  # CD-4: step 1 owns the config; the other two list no files
RECORD_FORMATS = ("yaml", "front-matter", "markdown")
RECORD_TAG = re.compile(r"([a-z][a-z-]*)/(0|[1-9][0-9]*)")
MARKDOWN_TAG = re.compile(r"<!-- schema: ([a-z][a-z-]*)/(0|[1-9][0-9]*) -->")
INDEX_HINT = "; run python3 -m gates index regenerate"  # OQ-R5 (a)
FRONT = "---"


def _newer(digits: str, current: int) -> bool:
    """True when the numeral ``digits`` (no leading zero) is above ``current``; ``int()`` only on text no longer than the
    current version's (a longer numeral is above it, decided on length)."""
    return len(digits) > len(str(current)) or int(digits) > current


def _tag_reason(kind: str, tag: object, current: int) -> str:
    """Why a tag that ``migrate`` did not carry to the current version is refused (Q4 (a); plan :4847 for a gap)."""
    want = "%s/%d" % (kind, current)
    m = RECORD_TAG.fullmatch(tag) if type(tag) is str else None
    if m is None or m.group(1) != kind:
        return "schema: must be '%s'" % want
    if _newer(m.group(2), current):
        return "schema: tag %s is newer than this plugin's %s" % (tag, want)
    return "no registered migration from %s" % tag


def _markdown_reason(kind: str, text: str, current: int) -> Optional[str]:
    """``None`` for a markdown file whose first line is the current tag, else why it is refused (no markdown kind has a
    migration, so every older tag is a gap)."""
    first = text.split("\n")[0]
    want = "<!-- schema: %s/%d -->" % (kind, current)
    if first == want:
        return None
    m = MARKDOWN_TAG.fullmatch(first)
    if m is None or m.group(1) != kind:
        return "first line: expected '%s'" % want
    tag = "%s/%s" % (kind, m.group(2))
    if _newer(m.group(2), current):
        return "first line: tag %s is newer than this plugin's %s/%d" % (tag, kind, current)
    return "no registered migration from %s%s" % (tag, INDEX_HINT if kind == "overview" else "")


def _parse_record(fmt: str, rel: str, text: str) -> tuple:
    """``(row, lines, end)`` of a yaml or front-matter file (``lines`` and ``end`` are ``None`` for yaml), or a ``str``
    reason. Front matter: line 1 is exactly ``---`` and it runs to the next such line."""
    lines = end = None
    body = text
    if fmt == "front-matter":
        lines = text.split("\n")
        if lines[0] != FRONT:
            return "front matter: first line must be '---'"
        try:
            end = lines.index(FRONT, 1)
        except ValueError:
            return "front matter: no closing '---' line"
        body = "\n".join(lines[1:end])
    try:
        row = yamlsub.load_bytes(body.encode("utf-8"), rel)
    except yamlsub.YamlError as e:
        line = e.line + 1 if e.line and fmt == "front-matter" else e.line  # the file's line, as validate_front_matter says
        return "%s (line %d)" % (e.reason, line) if line else e.reason
    if type(row) is not dict:
        return "front matter: must be a mapping" if fmt == "front-matter" else "top level: must be a mapping"
    return row, lines, end


def _record_row(root: str, cfg: dict, kind: str, fmt: str, rel: str, text: str, row: dict, lines, end) -> tuple:
    """``(old, new)`` of the file ``rel`` carried to the current version, ``None`` when it needs no write; a ``str``
    reason when it is refused. A tag that is not the current one is carried by ``migrate`` or refused by ``_tag_reason``."""
    current = migrations.current_version(kind)
    want = "%s/%d" % (kind, current)
    tag = row.get("schema")
    if type(tag) is str and tag == want:
        return None
    migrated = migrations.migrate(kind, row)
    if type(migrated) is not dict or migrated.get("schema") != want:
        return _tag_reason(kind, tag, current)
    if fmt == "yaml":
        try:  # Q2 (a): Store.replace writes <directory>/<id>.yml of a decision or a finding, so the name must be the id
            writable = kind in ("decision", "finding") and Store(root, kind, cfg).path_for(migrated.get("id")) == rel
        except GateError:
            writable = False
        if not writable:
            return "no writer for kind %s" % kind
    try:
        emitted = yamlsub.emit(migrated)
    except yamlsub.EmitError as e:
        return "cannot emit the record (%s)" % e
    if fmt == "yaml":
        return text, emitted
    return text, "\n".join(["---\n" + emitted + "---"] + lines[end + 1:])  # Q-CFG36-2 (a): the body is byte-identical


def _plan_records(root: str, cfg: dict) -> tuple:
    """Step 2 (plan :4844-4847): the ``(path, old, new)`` of every file ``files_of`` lists that migrates, sorted by path.
    Every file is classified; one that cannot be carried to the current version is a refusal, listed with the others as
    ``upgrade.migrate.<file>`` lines, and then nothing at all is written."""
    try:
        schemas = schema.schemas()
    except schema.SchemaError as e:
        raise _input(str(e)) from None
    records: dict = {}
    failures: list = []

    def refuse(rel: str, reason: str) -> None:
        if (MIGRATE + rel, reason) not in failures:
            failures.append((MIGRATE + rel, reason))

    for kind in sorted(schemas):
        sch = schemas[kind]
        if kind in SKIP_KINDS or sch.format not in RECORD_FORMATS or not sch.files:
            continue
        try:
            files = schema.files_of(sch, root, cfg)
        except schema.LayoutError as e:
            refuse(e.rel, str(e))
            continue
        except schema.SchemaError as e:
            raise _input(str(e)) from None
        for rel in files:
            try:
                state = managed._inspect(root, rel)
            except managed.ManagedError as e:
                refuse(rel, str(e)[len(rel) + 2:] if str(e).startswith(rel + ": ") else str(e))
                continue
            if state[0] == "absent":
                continue
            if state[0] == "conflict":
                refuse(rel, state[1])
                continue
            text = state[1]
            if sch.format == "markdown":
                reason = _markdown_reason(kind, text, migrations.current_version(kind))
                if reason is not None:
                    refuse(rel, reason)
                continue
            parsed = _parse_record(sch.format, rel, text)
            if type(parsed) is str:
                refuse(rel, parsed)
                continue
            got = _record_row(root, cfg, kind, sch.format, rel, text, *parsed)
            if type(got) is str:
                refuse(rel, got)
            elif got is not None:
                records[rel] = (rel,) + got
    if failures:
        raise UpgradeError(failures[0][0], failures[0][1], tuple(failures[1:]))
    return tuple(records[rel] for rel in sorted(records))


# ------------------------------------------------------------------------------------------ step 3: the managed blocks
def _duplicate_notes(text: str, body: str) -> list:
    """Plain ``.gitignore`` lines outside the block that equal a non-empty line of the block's body (CD7)."""
    entries = {line for line in body.split("\n") if line != ""}
    try:
        block = managed.find_block(text, managed._KIND_STYLE["gitignore-block"])
    except managed.ManagedError:
        return []  # malformed: managed.plan reports it as a conflict
    found = []
    for n, line in enumerate(text.split("\n"), 1):
        inside = block is not None and block.begin < n <= block.end + 1
        if not inside and line in entries:
            found.append(".gitignore:%d: %s duplicates a block entry" % (n, line))
    return found


def _plan_blocks(root: str, cfg: dict, version: str) -> tuple:
    """Step 3 (plan :4848): ``(writes, conflicts, notes)`` of the two managed blocks, each re-rendered at ``version`` or
    inserted when absent (``managed.plan``); with any conflict, no write."""
    try:
        bodies = {"claude-block": templates.claude_block_body(cfg), "gitignore-block": templates.gitignore_block_body(cfg)}
    except GateError as e:
        raise _input(str(e)) from None
    writes = [managed.Write(managed._KIND_FILE[k], bodies[k], k) for k in ("claude-block", "gitignore-block")]
    try:
        actions, conflicts = managed.plan(root, writes, version)
    except managed.ManagedError as e:
        return (), [str(e)], []
    out = []
    for path, new in actions:
        state = managed._inspect(root, path)
        out.append((path, state[1] if state[0] == "text" else "", new))
    notes = []
    state = managed._inspect(root, managed._KIND_FILE["gitignore-block"])
    if state[0] == "text":
        notes = _duplicate_notes(state[1], bodies["gitignore-block"])
    return tuple(out), list(conflicts), notes


# ----------------------------------------------------------------------------------------------- step 4: the workflow
def _ci_text(cfg: dict, version: str) -> str:
    """The workflow rendered at ``ci_pin(version, sha)`` (Q-B4plan-7 (a)); a refusal is ``upgrade.input``."""
    try:
        pin = templates.ci_pin(version, init._framework_sha())
    except GateError as e:
        raise _input("ci: %s" % e) from None
    try:
        return templates.ci_workflow(cfg, pin, plugin.repository_slug(plugin.framework_dir()))
    except GateError as e:
        raise _input(str(e)) from None


def _plan_ci(root: str, cfg: dict, version: str, ci: Optional[str]) -> tuple:
    """Step 4 (plan :4849): ``(writes, removals, conflicts, notes)`` for the workflow at ``init.CI_PATH``. It is rendered
    when it is managed (header on line 1) or ``--ci yes``; under ``yes`` a foreign one is a conflict; under ``no`` a managed
    one is removed and a foreign one is left with a note. An object that is not a readable text file is a conflict under
    ``yes`` or ``no`` and is left alone when ``--ci`` is omitted."""
    path = init.CI_PATH
    try:
        state = managed._inspect(root, path)
    except managed.ManagedError as e:
        state = ("conflict", str(e)[len(path) + 2:] if str(e).startswith(path + ": ") else str(e))
    if state[0] == "conflict":
        return (), (), ([] if ci is None else ["%s: %s" % (path, state[1])]), []
    if state[0] == "absent":
        return (((path, "", _ci_text(cfg, version)),) if ci == "yes" else ()), (), [], []
    text = state[1]
    if not managed.is_generated(text):
        if ci == "yes":
            return (), (), ["%s: exists and is not framework-managed" % path], []
        if ci == "no":
            return (), (), [], ["%s: a project workflow, not the framework template; left as is" % path]
        return (), (), [], []
    if ci == "no":
        return (), (path,), [], []
    new = _ci_text(cfg, version)
    return (((path, text, new),) if new != text else ()), (), [], []


# ------------------------------------------------------------------------------------------------ step 5: the hooks
def _hook_dirs(root: str) -> list:
    """``[(directory, safe)]``: ``gitinfo.hooks_dir`` and ``<git common dir>/hooks`` (the two directories ``doctor`` looks in,
    Q7 (a)), each only when it lies below the root or the common directory (``doctor._locate``); ``safe`` is false when a
    component below that base is a symlink or not a directory."""
    out = []
    for directory in (gitinfo.hooks_dir(root), os.path.join(doctor._common_dir(root), "hooks")):
        where = doctor._locate(root, directory)
        if where is not None and directory not in [d for d, _ in out]:
            out.append((directory, doctor._dir_safe(where[0], where[1])))
    return out


def _plan_hooks(root: str, hooks: Optional[str]) -> tuple:
    """Step 5 (plan :4850): ``(hooks, removals, conflicts)``. Installed means a shim with the header in either directory.
    The shims are installed (``hook <path>``) when installed or ``--hooks yes``: ``githooks.install``'s conflicts apply
    (``core.hooksPath`` set, a foreign file). ``--hooks no`` removes the shims with the header in both directories; a
    foreign file there is a conflict."""
    try:
        fw = githooks.framework_dir()
        githooks._check_framework(fw)
        dirs = _hook_dirs(root)
        states = {d: {n: githooks._state(os.path.join(d, n), githooks.shim(n, fw)) for n in githooks.NAMES}
                  for d, safe in dirs if safe}
        installed = any(s in ("ok", "stale") for per in states.values() for s in per.values())
        if hooks == "yes" or (hooks is None and installed):
            primary = gitinfo.hooks_dir(root)
            conflicts = []
            value = githooks._hooks_path(root)
            if value is not None:
                conflicts.append("core.hooksPath is set (%s); unset it to install the hooks" % value)
            if (primary, False) in dirs:
                conflicts.append("%s: exists and is not a directory" % primary)
            for n in githooks.NAMES:  # a primary outside the root and the common directory is set by core.hooksPath: refused
                if states.get(primary, {}).get(n) == "foreign":
                    conflicts.append("githooks.%s: foreign" % n)
            if conflicts:
                return (), (), conflicts
            return tuple(os.path.join(primary, n) for n in githooks.NAMES if states[primary][n] != "ok"), (), []
        if hooks == "no":
            removals, conflicts = [], []
            for d, safe in dirs:
                if not safe:
                    conflicts.append("%s: exists and is not a directory" % d)
                    continue
                for n in githooks.NAMES:
                    if states[d][n] in ("ok", "stale"):
                        removals.append(os.path.join(d, n))
                    elif states[d][n] == "foreign" and "githooks.%s: foreign" % n not in conflicts:
                        conflicts.append("githooks.%s: foreign" % n)
            return (), (() if conflicts else tuple(removals)), conflicts
    except GateError as e:
        raise _input(str(e)) from None
    return (), (), []


# ----------------------------------------------------------------------------------------------------------- the plan
def plan_upgrade(root: str, opts: dict) -> UpgradePlan:
    """The plan of ``upgrade`` for the repository at ``root`` (steps 1 to 6); writes nothing. ``root`` is an exact
    ``str`` and ``opts`` an exact ``dict`` of ``profile``, ``hooks`` and ``ci`` (``None`` or an exact ``str`` in its
    choices). ``UpgradeError`` carries the id of a refusal; a conflict is listed in ``conflicts``, and then no row is."""
    _exact("root", root, str)
    opts = _check_opts(opts)
    real = _root(root)
    try:
        version = plugin.version(plugin.framework_dir())
    except GateError as e:
        raise _input(str(e)) from None
    old, new, cfg, conflicts = _plan_config(real, version, opts.get("profile"))
    conflicts = list(conflicts)
    writes = [(config.CONFIG_PATH, old, new)] if new != old and not conflicts else []
    records = _plan_records(real, cfg)
    block_writes, block_conflicts, notes = _plan_blocks(real, cfg, version)
    ci_writes, removals, ci_conflicts, ci_notes = _plan_ci(real, cfg, version, opts.get("ci"))
    hooks, hook_removals, hook_conflicts = _plan_hooks(real, opts.get("hooks"))
    conflicts += block_conflicts + ci_conflicts + hook_conflicts
    if conflicts:
        return UpgradePlan(conflicts=tuple(conflicts), cfg=cfg)
    return UpgradePlan(writes=tuple(writes) + block_writes + ci_writes, records=records,
                       removals=tuple(removals) + hook_removals, hooks=hooks, notes=tuple(notes + ci_notes), cfg=cfg)


def render_plan(plan: UpgradePlan) -> str:
    """The ``plan`` text (CD10): the config diff, the records (sorted by path), the other writes, the removals, the hooks,
    the notes; ``no changes`` first when nothing is written, removed or installed."""
    notes = ["note: %s\n" % safe_text(n) for n in plan.notes]
    if not (plan.writes or plan.records or plan.removals or plan.hooks):
        return "".join(["no changes\n"] + notes)
    out = [init._diff_text(p, o, n) for p, o, n in plan.writes if p == config.CONFIG_PATH]
    out += [init._diff_text(p, o, n) for p, o, n in sorted(plan.records, key=lambda r: r[0])]
    out += [init._diff_text(p, o, n) for p, o, n in plan.writes if p != config.CONFIG_PATH]
    out += ["remove %s\n" % safe_text(p) for p in plan.removals]
    out += ["hook %s\n" % safe_text(p) for p in plan.hooks]
    return "".join(out + notes)


def _fail(ident: str, reasons: list) -> None:
    for reason in reasons:
        sys.stdout.write("FAIL %s: %s\n" % (safe_text(ident), safe_text(reason)))


# ------------------------------------------------------------------------------------------------------------- apply
WRITE_ID = "upgrade.write"
DIFF_ID = "upgrade.diff"
DIFF_OPTS = ["--no-color", "--no-ext-diff", "--no-textconv"]  # Q12 (a); every git call is literal (OQ-R10 (a))
BLOCK_FILES = tuple(managed._KIND_FILE.values())
NEWLY = "newly failing:\n"
NONE_WRITTEN = "nothing"


def _idle(plan: UpgradePlan) -> bool:
    return not (plan.writes or plan.records or plan.removals or plan.hooks)


def _checks(root: str) -> list:
    """The lines of ``doctor.check`` and then ``run_all.check``, each through ``run_check`` (CD-3): a check that cannot run
    (a ``config/1`` file) is one ``<gate>.input`` FAIL line, never a traceback."""
    lines: list = []
    for name, check in (("doctor", doctor.check), ("run_all", run_all.check)):
        lines.extend(run_check(name, check, ["--root=" + root]).lines)
    return lines


def _put_record(root: str, cfg: dict, rel: str, old: str, new: str) -> None:
    """A record of step 2: front matter through ``managed.overwrite`` (Q-CFG36-2 (a)), a decision or finding through
    ``Store.replace`` (OQ-R13 (a): its check-then-write window stays)."""
    if new.startswith(FRONT + "\n"):
        managed.overwrite(root, rel, old, new)
        return
    row = yamlsub.load_bytes(new.encode("utf-8"), rel)
    Store(root, row["schema"].partition("/")[0], cfg).replace(row)


def _put(root: str, path: str, old: str, new: str) -> None:
    """A file of ``plan.writes``: a block file or a new file through ``managed.apply``; the config and a present workflow
    through ``managed.overwrite``, which re-reads the file and refuses a change since the plan (Q5 (a))."""
    if path in BLOCK_FILES or old == "":
        managed.apply(root, [(path, new)])
    else:
        managed.overwrite(root, path, old, new)


def _drop(root: str, path: str) -> None:
    """A removal: the workflow below the root, or a shim, which is removed from its own directory (it need not lie below
    the root: a linked worktree's hooks are in the common directory)."""
    if os.path.isabs(path):
        managed.remove(os.path.dirname(path), os.path.basename(path), managed.GENERATED)
    else:
        managed.remove(root, path, managed.GENERATED)


def _install(root: str, hooks: tuple, written: list) -> None:
    """``githooks.install`` (it writes both shims); a line it returns is a refusal. The shims that are current after a
    failure are listed as written."""
    fw = githooks.framework_dir()
    lines = githooks.install(root, fw)
    if not lines:
        written.extend(hooks)
        return
    written.extend(p for p in hooks if githooks._state(p, githooks.shim(os.path.basename(p), fw)) == "ok")
    shims = [os.path.join(os.path.dirname(hooks[0]), n) for n in githooks.NAMES]  # the two files install writes
    texts = []
    for ln in lines:
        path = next((p for p in shims if ln.reason.startswith(p + ": ")), None)
        if ln.id == "githooks.write" and path is not None:  # "<path>: <strerror>" as the managed writers say it
            texts.append("%s: cannot write (%s)" % (path, ln.reason[len(path) + 2:]))
        else:
            texts.append("%s: %s" % (ln.id, ln.reason))
    raise GateError("; ".join(texts))


def _write_plan(root: str, plan: UpgradePlan, written: list) -> None:
    """The writes in CD10's order: records (sorted by path), the files of ``writes`` (the config, ``CLAUDE.md``,
    ``.gitignore``, the workflow), the removals, the shims. ``written`` gains each path once it is done, so a refusal
    leaves the list of what was done before it (CD12: no rollback)."""
    for rel, old, new in plan.records:
        _put_record(root, plan.cfg, rel, old, new)
        written.append(rel)
    for path, old, new in plan.writes:
        _put(root, path, old, new)
        written.append(path)
    for path in plan.removals:
        _drop(root, path)
        written.append(path)
    if plan.hooks:
        _install(root, plan.hooks, written)


def _lines_of(text: str) -> str:
    """``text`` line by line through ``safe_text`` (as ``init._diff_text`` prints a diff line)."""
    lines = text.split("\n")
    if lines[-1] == "":
        lines.pop()
    return "".join(safe_text(line) + "\n" for line in lines)


def _git_diff(root: str, paths: list) -> str:
    """The ``git diff`` of the paths ``apply`` changed below the root, then the names of those that are untracked (Q12 (a)).
    No path means no git call (``_chunks`` of nothing is nothing), never a diff of the whole tree."""
    fixed = ["diff"] + DIFF_OPTS + ["--"]
    opts = gitinfo.FSMONITOR_OFF
    out = []
    for chunk in gitinfo._chunks(gitinfo._argv(root, fixed, True, opts), paths):
        p = gitinfo._run(root, "diff", fixed + chunk, literal=True, opts=opts)
        out.append(_lines_of(gitinfo._text(p.stdout, "diff")))
    ls = ["ls-files", "--others", "--exclude-standard", "-z", "--"]
    for chunk in gitinfo._chunks(gitinfo._argv(root, ls, True, None), paths):
        p = gitinfo._run(root, "ls-files", ls + chunk, literal=True)
        out.extend("untracked: %s\n" % safe_text(gitinfo._text(raw, "ls-files"))
                   for raw in p.stdout.split(b"\0") if raw)
    return "".join(out)


def _newly_failing(before: list, after: list) -> list:
    """The ``after`` lines that FAIL under an id that has no FAIL line in ``before`` (CD9, Q13 (a)), in the order of ``after``."""
    failed = {ln.id for ln in before if ln.status == "FAIL"}
    return [ln for ln in after if ln.status == "FAIL" and ln.id not in failed]


def _apply(root: str, plan: UpgradePlan) -> int:
    """``apply`` for a plan without a conflict (Q11 (a)): nothing to change prints ``no changes`` and the notes and runs no
    check (CD11); else the checks, the writes, the checks again, then the notes, the diff and ``newly failing:`` (CD10);
    1 when that list is not empty or the diff cannot be made."""
    if _idle(plan):
        sys.stdout.write(render_plan(plan))
        return 0
    before = _checks(root)
    written: list = []
    try:
        _write_plan(root, plan, written)
    except GateError as e:  # CD12: no after-run and no rollback
        _fail(WRITE_ID, [str(e)])
        sys.stdout.write("written: %s\n" % (", ".join(safe_text(p) for p in written) or NONE_WRITTEN))
        return 1
    out = ["note: %s\n" % safe_text(n) for n in plan.notes]
    paths = [p for p in [r[0] for r in plan.records] + [w[0] for w in plan.writes] + list(plan.removals)
             if not os.path.isabs(p)]
    code = 0
    try:  # no path below the root (only shims were installed or removed): no git call
        out.append(_git_diff(root, paths))
    except GateError as e:
        out.append("FAIL %s: %s\n" % (DIFF_ID, safe_text(e)))
        code = 1
    newly = _newly_failing(before, _checks(root))
    if newly:
        out.append(NEWLY + doctor.format_lines(Result("upgrade", newly)))
        code = 1
    sys.stdout.write("".join(out))
    return code


def main(argv: list) -> int:
    """``python3 -m gates.tools.upgrade``: 2 on a usage error, 1 on a refusal or a conflict, 0 otherwise."""
    if type(argv) is not list or any(type(a) is not str for a in argv):
        sys.stderr.write(ARGV_TEXT + USAGE)
        return 2
    parsed = _parse(argv)
    if parsed is None:
        sys.stderr.write(USAGE)
        return 2
    sub, root, opts = parsed
    try:
        plan = plan_upgrade(root, opts)
        real = _root(root) if sub == "apply" else root
    except UpgradeError as e:
        for ident, reason in e.lines:
            _fail(ident, [reason])
        return 1
    except GateError as e:
        _fail("upgrade.input", [str(e)])
        return 1
    if plan.conflicts:
        _fail("upgrade.conflict", list(plan.conflicts))
        return 1
    if sub == "apply":
        return _apply(real, plan)
    sys.stdout.write(render_plan(plan))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
