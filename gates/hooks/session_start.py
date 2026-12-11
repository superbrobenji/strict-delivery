"""SessionStart handler (Task 3a.2, plan P:3474-3484): the session's context lines and the reset of the live subagent
counts. It refuses nothing: every problem is a ``FAIL hook.session-start.<what>: <reason>`` line, and the hook exits 0.

The ``text`` lines, in order: the reset FAIL line (when there is one); the header; ``regenerate: PASS`` or its FAIL line;
the handoff lines (sorted by path); the resume lines (handoff order, then each live program); the open decisions; the
active overrides; the load line; the required-read lines of Task R3.1; the skill line. With a config error the lines are
the reset FAIL line (when there is one), the config FAIL line and the skill line.

The required reads (Task R3.1, owner answer Q-RS13-1 (b)): the hook input carries no session kind, so the list of every
kind present in ``context.yml`` is printed, each under ``context <kind>:`` (``context every:`` when only ``every`` is
there), in the order of ``context.KINDS``, in ``context_cli``'s form ``read <abs path> lines <a>-<b> blob <sha> -- <why>``.
No placeholder has a value at SessionStart, so an entry that names one is one
``FAIL hook.session-start.context.<kind>: unresolved <path>: needs {<placeholder>}`` line; a missing file is
``FAIL hook.session-start.context.<kind>: missing <abs path> -- <why>``; any other refusal (a symlink, a path outside the
tree, a range past the end, no blob id) is ``FAIL hook.session-start.context.<kind>: <reason>``; an absent or invalid
``context.yml`` is ``FAIL hook.session-start.context: <reason>``. The ``required_reads`` of each valid handoff join the
list of the kinds that have a handoff (``context.HANDOFFS``); a handoff whose reads are refused is one
``FAIL hook.session-start.handoff.<path>: <reason>`` line, and so is a valid handoff whose ``n > 0`` reads no printed
kind takes (``<n> required reads not printed: context.yml lists no kind that takes this handoff``, first among the
required-read lines). Standard library only."""
from __future__ import annotations

import os
import re
import stat

from gates import gate_checkpoint
from gates.lib import checkpoints, context, decisions, gitinfo, programs, schema, session
from gates.lib.hookio import HookContext, Outcome
from gates.lib.result import GateError, safe_text
from gates.lib.store import Store
from gates.tools import index

SKILL_REL = "skills/strict-delivery/SKILL.md"
DOCTOR = "; run /strict-delivery:doctor"
_NAME = re.compile(r"[a-z0-9][a-z0-9-]*\Z")
_KEEP_SOURCES = ("clear", "compact")   # every other source, absent and unknown included, resets (plan P:3484)


class _Checked(Exception):
    """Raised inside ``session.locked`` so that the state is read and checked but never written back."""


def why(e: BaseException) -> str:
    """The escaped one-line reason of ``e``."""
    if isinstance(e, GateError):
        return safe_text(e)
    return safe_text("%s: %s" % (type(e).__name__, e))


def skill_name(framework_dir: str) -> tuple:
    """``(name, reason)``: line 2 of ``<framework_dir>/skills/strict-delivery/SKILL.md`` after ``name: ``, or ``None``
    and the (already escaped) reason when the file is missing or malformed."""
    path = os.path.join(framework_dir, *SKILL_REL.split("/"))
    try:
        mode = os.stat(path).st_mode
    except FileNotFoundError:
        return None, "%s is missing" % SKILL_REL
    except OSError as e:
        return None, "%s cannot be read (%s)" % (SKILL_REL, safe_text(e.strerror or type(e).__name__))
    if not stat.S_ISREG(mode):
        return None, "%s is not a regular file" % SKILL_REL
    try:
        with open(path, "rb") as fh:
            data = fh.read()
    except OSError as e:
        return None, "%s cannot be read (%s)" % (SKILL_REL, safe_text(e.strerror or type(e).__name__))
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        return None, "%s is not valid UTF-8" % SKILL_REL
    lines = text.split("\n")
    if len(lines) < 2:
        return None, "%s has no line 2" % SKILL_REL
    if not lines[1].startswith("name: "):
        return None, "line 2 of %s does not start with 'name: '" % SKILL_REL
    name = lines[1][len("name: "):]
    if name == "":
        return None, "the skill name in %s is empty" % SKILL_REL
    if _NAME.match(name) is None:
        return None, "the skill name '%s' in %s does not match [a-z0-9][a-z0-9-]*" % (safe_text(name), SKILL_REL)
    return name, ""


def _reset_lines(ctx: HookContext) -> list:
    source = ctx.raw.get("source")
    try:
        if type(source) is str and source in _KEEP_SOURCES:
            try:
                with session.locked(ctx.env, ctx.session_id):
                    raise _Checked()
            except _Checked:
                pass
            return []
        moved = session.reset(ctx.env, ctx.session_id)
    except session.SessionUnavailable as e:
        return ["FAIL hook.session-start.session: " + safe_text(e)]
    if moved is None:
        return []
    path = os.path.join(session.session_dir(ctx.env), ctx.session_id + ".yml")
    return ["FAIL hook.session-start.session: %s was unreadable and was moved to %s; live subagent counts restart at "
            "zero" % (safe_text(path), safe_text(moved))]


def _handoffs(root: str, cfg: dict) -> tuple:
    """``(lines, parsed, reads, counts)``: the handoff or FAIL line of each ``<plan_state>/*/handoff.md`` in path order,
    ``[(rel, row)]`` of the valid ones, the ``required_reads`` entries of the valid ones (a handoff whose reads
    ``context.handoff_reads`` refuses is one FAIL line, never valid), and ``[(rel, n)]``, the count of each valid one."""
    plan_state = cfg["paths"]["plan_state"]
    try:
        names = os.listdir(os.path.join(root, *plan_state.split("/")))
    except (FileNotFoundError, NotADirectoryError):
        return [], [], [], []
    except OSError as e:
        return ["FAIL hook.session-start.handoff.%s: cannot list the directory (%s)"
                % (safe_text(plan_state), safe_text(e.strerror or type(e).__name__))], [], [], []
    lines, parsed, reads, counts, sch = [], [], [], [], None
    for rel in sorted("%s/%s/handoff.md" % (plan_state, n) for n in names):
        try:
            mode = os.lstat(os.path.join(root, *rel.split("/")[:-1])).st_mode
        except OSError:
            continue
        if not (stat.S_ISDIR(mode) or stat.S_ISLNK(mode)):
            continue
        text, problem = gate_checkpoint._read_text(root, rel)
        if text is None:
            if problem != "%s: missing" % rel:
                lines.append("FAIL hook.session-start.handoff.%s: %s" % (safe_text(rel), safe_text(problem)))
            continue
        if sch is None:
            sch = schema.load_schema(os.path.join(schema.SCHEMAS_DIR, "handoff.yml"))
        reasons = list(schema.validate_front_matter(sch, text, cfg))
        row = None
        try:
            row = checkpoints.parse_handoff(text)
        except ValueError as e:
            reasons = reasons or [str(e)]
        if row is not None:
            reasons += checkpoints.handoff_errors(row, cfg)
        found = []
        if not reasons:
            try:
                found = context.handoff_reads(context.absolute(root, rel), cfg)
            except (GateError, ValueError) as e:
                reasons.append(str(e))
        if reasons:
            lines.append("FAIL hook.session-start.handoff.%s: %s" % (safe_text(rel), safe_text("; ".join(reasons))))
            continue
        lines.append("handoff %s: %s" % (safe_text(rel), safe_text(row["resume"])))
        parsed.append((rel, row))
        reads.extend(found)
        counts.append((rel, len(found)))
    return lines, parsed, reads, counts


def _read_lines(top: str, cfg: dict, resolved: str, entry: dict) -> list:
    """The ``read`` lines of one resolved entry, as ``gates.tools.context_cli`` prints them; a ``GateError`` naming
    the path when it cannot be read: missing, a symlink, outside the tree, a range past the end, no blob id."""
    path = os.path.join(top, resolved)
    abs_path = context.absolute(top, resolved)
    try:
        regular = stat.S_ISREG(os.stat(abs_path).st_mode)
    except OSError:
        regular = False
    if not regular:
        raise GateError("missing %s -- %s" % (abs_path, entry["why"]))
    if stat.S_ISLNK(os.lstat(path).st_mode):   # the path as given, before any realpath
        raise GateError("%s: is a symbolic link; no blob id can be taken (gitinfo.blob_ids refuses it)" % path)
    if not abs_path.startswith(top.rstrip("/") + "/"):
        raise GateError("%s: outside this repository's tree; no blob id can be taken" % path)
    rel = abs_path[len(top.rstrip("/")) + 1:]
    try:
        blob = gitinfo.blob_ids(top, [rel])[rel]
    except GateError as e:   # the library texts do not all name the file (review 1 F7)
        raise GateError("%s: %s" % (path, e)) from None
    return ["read %s lines %d-%d blob %s -- %s" % (safe_text(abs_path), a, b, blob, safe_text(entry["why"]))
            for a, b in context.split(abs_path, entry.get("lines"), cfg)]


def _context_lines(root: str, cfg: dict, reads: list, counts: list) -> list:
    """The required reads of every kind present in ``context.yml``, each list under ``context <kind>:`` (the hook
    input carries no session kind: owner answer Q-RS13-1 (b)). When no kind printed takes a handoff, each valid handoff
    with ``n > 0`` required reads (``counts``: ``[(rel, n)]``) is one ``FAIL hook.session-start.handoff.<path>``
    line first, before any heading (ruling R16-6: the extras are never dropped silently). No placeholder has a value here, so an entry that names
    one is a ``FAIL hook.session-start.context.<kind>: unresolved <path>: needs {<placeholder>}`` line; a read that
    cannot be printed is one ``FAIL`` line of its own and the rest still print."""
    try:
        row = context.load(root, cfg)
    except GateError as e:
        return ["FAIL hook.session-start.context: " + why(e)]
    kinds = row.get("kinds", {})   # context.load refuses a `kinds` that is not a map
    names = [k for k in context.KINDS if k in kinds]
    out = []
    if not any(n in context.HANDOFFS for n in names):   # no printed kind takes a handoff's reads: never dropped silently
        out = ["FAIL hook.session-start.handoff.%s: %d required reads not printed: context.yml lists no kind that takes "
               "this handoff" % (safe_text(rel), n) for rel, n in counts if n > 0]
    if not names:
        if not row.get("every"):
            return out
        names = ["every"]
    top = os.path.realpath(gitinfo.toplevel(root))
    for name in names:
        kind = "plan" if name == "every" else name
        out.append("context %s:" % name)
        fail = "FAIL hook.session-start.context.%s: " % name
        try:
            pairs = context.required(row, kind, None, {}, reads if name in context.HANDOFFS else [], cfg)
        except Exception as e:
            out.append(fail + why(e))
            continue
        for entry, resolved in pairs:
            if resolved is None:
                out.append("%sunresolved %s: needs {%s}" % (fail, safe_text(entry["path"]),
                                                            context.needs(entry["path"], {})))
                continue
            try:
                out.extend(_read_lines(top, cfg, resolved, entry))
            except GateError as e:
                out.append(fail + why(e))
    return out


def _resume_line(rel: str, row: dict) -> str:
    reads = row.get("required_reads")
    return ("resume %s: before any edit or dispatch, invoke the skills %s; read the default load and the context list, "
            "the %d required reads and the ledger from line %d; dispatch the read-only investigator check; ledger the "
            "Resume check line; report, and stop on any difference (session-resume design §3.1)"
            % (safe_text(rel), safe_text(", ".join(row["skills"])), len(reads) if reads is not None else 0,
               row["ledger_from"]))


def _first_line(value: object) -> str:
    return safe_text(value.split("\n")[0]) if type(value) is str else ""


def _decision_lines(root: str, cfg: dict) -> list:
    try:
        records = Store(root, "decision", cfg).load()
    except Exception as e:
        return ["FAIL hook.session-start.decisions: " + why(e)]
    gone = decisions.superseded_ids(records)
    rows = sorted(((r.id, r.row) for r in records if type(r.id) is str and type(r.row) is dict), key=lambda t: t[0])
    lines = ["open decision %s: %s" % (safe_text(i), _first_line(row.get("question")))
             for i, row in rows if row.get("status") == "open"]
    for i, row in rows:
        target = row.get("overrides")
        if (row.get("class") == decisions.CLASS_OVERRIDE and row.get("status") == "answered"
                and type(target) is str and target != "" and i not in gone):
            rule = row.get("rule")
            lines.append("override %s by %s: %s" % (safe_text(target), safe_text(i),
                                                    _first_line(rule if type(rule) is str and rule != "" else row.get("question"))))
    return lines


def handle(ctx: HookContext) -> Outcome:
    if type(ctx) is not HookContext:
        raise TypeError("ctx must be HookContext, got %s" % type(ctx).__name__)
    lines = _reset_lines(ctx)
    name, reason = skill_name(ctx.framework_dir)
    skill = "Invoke the %s skill before any change." % name if name is not None else "FAIL hook.session-start.skill: " + reason
    if ctx.cfg is None:
        lines.append("FAIL hook.session-start.config: %s%s" % (ctx.cfg_error or "the config is unavailable", DOCTOR))
        lines.append(skill)
        return Outcome(text=lines)
    cfg, fails = ctx.cfg, []
    try:
        current = gitinfo.current_branch(ctx.root)
        branch = "detached" if current is None else safe_text(current)
    except Exception as e:
        branch = "unknown"
        fails.append("FAIL hook.session-start.branch: " + why(e))
    live = []
    try:
        live = programs.live_programs(ctx.root, cfg)
        names = ", ".join(safe_text(p) for p in live) if live else "none"
    except Exception as e:
        names = "unknown"
        fails.append("FAIL hook.session-start.programs: " + why(e))
    lines.append("strict-delivery: profile %s; branch %s; base %s; live programs: %s"
                 % (safe_text(cfg["profile"]), branch, safe_text(cfg["base_branch"]), names))
    lines.extend(fails)
    try:
        index.regenerate(ctx.root, cfg)
        lines.append("regenerate: PASS")
    except Exception as e:
        lines.append("FAIL hook.session-start.index: " + why(e))
    handoff_lines, parsed, reads, counts = _handoffs(ctx.root, cfg)
    lines.extend(handoff_lines)
    lines.extend(_resume_line(rel, row) for rel, row in parsed)
    lines.extend("resume program %s: before any edit or dispatch, re-read the overview and the status page on %s/integration "
                 "and dispatch the read-only investigator check of the program facts" % (safe_text(p), safe_text(p))
                 for p in live)
    lines.extend(_decision_lines(ctx.root, cfg))
    lines.append("load: %s/in-force.md and the open decisions above" % safe_text(cfg["paths"]["decisions"]))
    lines.extend(_context_lines(ctx.root, cfg, reads, counts))
    lines.append(skill)
    return Outcome(text=lines)
