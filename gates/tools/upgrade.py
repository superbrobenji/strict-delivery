"""Tool ``upgrade``: ``python3 -m gates.tools.upgrade <plan|apply> --root R [--profile P] [--hooks yes|no] [--ci yes|no]``
(Task 4e.1; child P1 builds the plan side of steps 1 and 6, ``main`` and the ``plan`` output).

``plan`` shows every change as a diff, a removal or a note, and writes nothing. ``apply`` is not built yet (child A).
The plan steps (plan :4872-4891): 1 the config, 2 records, 3 managed blocks, 4 the CI workflow, 5 the hook shims, 6 the
profile. This module holds steps 1 and 6; steps 2-5 add their rows to the ``UpgradePlan`` fields below.
Standard library only; Python 3.9 or newer.

Exit codes: 0 success, 1 a refusal or a conflict (``FAIL <id>: <reason>`` on stdout), 2 a usage error (stderr).
"""
from __future__ import annotations

import sys
from dataclasses import dataclass
from typing import Optional

from gates.lib import config, managed, migrations, plugin, profiles, schema, yamlsub
from gates.lib.result import GateError, safe_text
from gates.tools import init

USAGE = ("usage: python3 -m gates.tools.upgrade <plan|apply> --root R [--profile light|standard|strict] "
         "[--hooks yes|no] [--ci yes|no]\n")
ARGV_TEXT = "upgrade: argv: must be a list of str\n"
ROOT_TEXT = "root: must be a non-empty path without NUL"
COMMENT_TEXT = "migration changes more than the tag and the file has comments; migrate by hand"
FLAGS = ("--root", "--profile", "--hooks", "--ci")
YES_NO = ("yes", "no")
CHOICES = {"profile": profiles.PROFILES, "hooks": YES_NO, "ci": YES_NO}


class UpgradeError(GateError):
    """A refusal with the id of the ``FAIL`` line it prints."""

    def __init__(self, ident: str, reason: str) -> None:
        super().__init__(reason)
        self.ident = ident
        self.reason = reason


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


# ----------------------------------------------------------------------------------------------------------- the plan
def plan_upgrade(root: str, opts: dict) -> UpgradePlan:
    """The plan of ``upgrade`` for the repository at ``root`` (steps 1 and 6); writes nothing. ``root`` is an exact
    ``str`` and ``opts`` an exact ``dict`` of ``profile``, ``hooks`` and ``ci`` (``None`` or an exact ``str`` in its
    choices). ``UpgradeError`` carries the id of a refusal; a conflict is listed in ``conflicts``."""
    _exact("root", root, str)
    opts = _check_opts(opts)
    real = _root(root)
    try:
        version = plugin.version(plugin.framework_dir())
    except GateError as e:
        raise _input(str(e)) from None
    old, new, cfg, conflicts = _plan_config(real, version, opts.get("profile"))
    writes = ((config.CONFIG_PATH, old, new),) if new != old and not conflicts else ()
    return UpgradePlan(writes=writes, conflicts=tuple(conflicts), cfg=cfg)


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
    if sub == "apply":  # child A builds it
        _fail("upgrade.input", ["apply: not built yet"])
        return 1
    try:
        plan = plan_upgrade(root, opts)
    except UpgradeError as e:
        _fail(e.ident, [e.reason])
        return 1
    except GateError as e:
        _fail("upgrade.input", [str(e)])
        return 1
    if plan.conflicts:
        _fail("upgrade.conflict", list(plan.conflicts))
        return 1
    sys.stdout.write(render_plan(plan))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
