"""PreToolUse handler for the Agent tool (Task 3c.2, plan P:3897-3970): runs ``gate_dispatch`` for one dispatch with the
dispatcher, the live counts and ``program_live`` the hook measured, binds the child's worktree (ruling (3c)), and records
the dispatch in the session store so a later dispatch from that child finds its depth and worktree.

The hook holds the session lock for the whole call. It refuses with exit 2 (the entry renders ``Outcome.deny``); a pass
prints the ``PASS dispatch.in-force.*`` lines and, under light and standard, the ``warning: FAIL context...`` lines of
``gate_context`` as context (Task R3.2: spec section 9, D-R32-W: the warnings print whatever else the hook decides, on
every path that reaches the context gate). The two input refusals that return before it, ``hook.agent.config`` (no loaded
config, so the gate cannot run) and ``hook.agent.prompt`` (no usable prompt, before any session read), print their one
line only, as pre_bash's config refusal does (R32-B1). Every hook-originated FAIL line ends with its way out (Ruling R2,
spec section 4); the gate's own lines pass through verbatim. The one write the hook makes in the repository is the
generated, git-ignored files that ``context_gate`` has ``index.regenerate`` write before the context gate (spec :235-237;
owner Q-PLG-FIX (a), 2026-12-16; F-20261216-i7zq). Standard library only."""
from __future__ import annotations

import json
import os
import stat
import tempfile
from typing import Optional

from gates import gate_context, gate_dispatch
from gates.lib import context, dispatch, programs, session, shellscan, transcript, worktrees
from gates.lib.hookio import HookContext, Outcome
from gates.lib.result import GateError, run_check, safe_text
from gates.tools import index

WAY_OUT = "; the human can disable the plugin with /plugin until a fix merges, and !-prefixed commands still run"
_IN_FORCE = "PASS dispatch.in-force."
_PREFIX = "worktree: "
WARNING = "warning: "
_CONTEXT = ("FAIL hook.agent.context: the session's required reads are missing, stale or could not be checked; "
            "read the files named above and dispatch again" + WAY_OUT)


_ROOT_GONE = "%s: the target root is gone or changed"


def _root_identity(root: str) -> tuple:
    """``(dev, inode)`` of ``root`` and of its ``.git`` entry (``None`` when it has none), for a ``root`` that is an existing
    directory and not a symbolic link; any other state is the ``GateError`` ``_ROOT_GONE`` (F-20261216-xtyi: ``regenerate``
    creates the missing parents of the generated files, so a root that vanished would be created again, and one replaced by a
    link or another repository would take the writes). ``lstat``, never ``stat``: a root that is a link to another directory is
    refused, as ``index._check_target`` refuses a link among the parents below the root. That the root is the git top level is
    ``index.render``'s check (``gitinfo._require_toplevel``)."""
    try:
        st = os.lstat(root)
    except OSError:
        raise GateError(_ROOT_GONE % root) from None
    if not stat.S_ISDIR(st.st_mode):
        raise GateError(_ROOT_GONE % root)
    try:
        git_entry = os.lstat(os.path.join(root, ".git"))
    except OSError:
        return (st.st_dev, st.st_ino, None)
    return (st.st_dev, st.st_ino, (git_entry.st_dev, git_entry.st_ino))


def _same_root(root: str, seen: tuple) -> None:
    """The guard ``index.regenerate`` runs after it has rendered, before it checks the targets and writes: ``root`` is
    still the directory ``_root_identity`` saw at the start of the call (the render reads the register through git, so the
    window is real); a root that is gone, replaced by a file or a link, or by another repository's top level (another inode) is
    the ``GateError`` ``_ROOT_GONE`` and nothing is written. Stated limit: a change in the instants between this check and the
    writes themselves is not seen (the writes go through paths, not a held descriptor; ``index.regenerate``'s write step itself
    never creates the root or anything above it, F-20261216-kviw), and a replaced root that gets the same inode for itself and
    for its ``.git`` entry is not seen either. Stated limit (registered, F-20261216-uaby): ``seen`` is the identity at the entry
    of ``context_gate``, not at the instant the hook resolved the root, so a root replaced by another repository's top level
    between the hook's resolution and that entry is not seen."""
    if _root_identity(root) != seen:
        raise GateError(_ROOT_GONE % root)


def context_gate(cfg: Optional[dict], root: str, session_id: str, role: Optional[str], receipts_root: str,
                 receipts_cfg: Optional[dict]) -> tuple:
    """``(enforced, fails)`` of ``gate_context`` for the session ``session_id`` at ``root`` (Task R3.2; owner answer
    Q-RS18-1 (A)): the hook input carries no session kind, so the call has the ``every`` list and the caller's role list
    only (``--role`` is given only for a role in ``dispatch.ROLES``; the main session and an unknown dispatcher have none,
    D-R32-R). ``fails`` are the gate's ``FAIL`` lines verbatim. A ``ValueError`` of ``context.enforced`` (the profile
    cannot be read) is the caller's to refuse: it fails closed (D-Q1 (b)). A gate that raises is a ``FAIL context.input``
    line, as ``run_check`` makes it; an interrupt propagates.

    Before the gate, after the type checks and ``context.enforced`` (a ``cfg`` of ``None`` writes nothing), the call runs
    ``index.regenerate(root, cfg)`` at its target ``root`` with its target ``cfg``: the generated, git-ignored files
    (``in-force.md``, the two ``index.yml``, ``INDEX.md``) are the gate's required reads, and nothing else wrote them at a root
    that no SessionStart reached (F-20261216-i7zq; spec :235-237: "The SessionStart hook, ``python3 -m gates index`` and CI
    (when installed) regenerate the generated files before use"; plan :3334, ruling (3a): "``in-force.md``, regenerated
    first"; owner Q-PLG-FIX (a), 2026-12-16, "the plan's form"). An ``Exception`` of it (a ``GateError`` or any other; an interrupt
    or ``SystemExit`` propagates, F-20261216-r8by) is one line ``FAIL context.index: <reason>`` placed before the gate's own
    lines in ``fails``; the gate still runs, and the caller's handling (strict refuses, light and standard warn) is unchanged.
    The call writes only under a ``root`` that is an existing directory, not a link, at the start and again once the files are
    rendered, before any check of the targets or write (``_root_identity``, ``_same_root`` through the ``guard`` of
    ``index.regenerate``); otherwise nothing is
    written and the line is ``FAIL context.index: <root>: the target root is gone or changed`` (F-20261216-xtyi).
    SessionStart is unchanged; nothing else regenerates. Exact types (owner Q-RS4-1 (A), stream-common :63): ``cfg`` is
    exactly a ``dict`` or ``None`` (``None`` is then the ``ValueError`` of ``context.enforced``), ``root`` and ``session_id``
    exactly ``str``, ``role`` exactly ``str`` or ``None``; any other type, a subclass included, is a ``TypeError``.

    ``cfg`` and ``root`` are the commit's or dispatch's target (its required reads, their paths and its profile, D-R32-T).
    ``receipts_root`` and ``receipts_cfg`` are the root and config of the hook that recorded the session's Read receipts
    (F-20261213-7fef; spec section 9: the gate "checks the reads of the session making the dispatch or commit"): the receipts are
    loaded from there, never from ``root``. Both are required, with no default that could fall back to ``root``;
    ``receipts_root`` is exactly ``str``, ``receipts_cfg`` exactly a ``dict`` or ``None`` (``None``: that config did not
    load, nothing was recorded there, and the gate's ``FAIL context.input`` line is the refusal)."""
    if cfg is not None and type(cfg) is not dict:
        raise TypeError("context_gate: cfg must be dict or None, not %s" % type(cfg).__name__)
    shellscan._check_str(root, "context_gate: root")
    shellscan._check_str(session_id, "context_gate: session_id")
    if role is not None:
        shellscan._check_str(role, "context_gate: role")
    shellscan._check_str(receipts_root, "context_gate: receipts_root")
    if receipts_cfg is not None and type(receipts_cfg) is not dict:
        raise TypeError("context_gate: receipts_cfg must be dict or None, not %s" % type(receipts_cfg).__name__)
    enforced = context.enforced(cfg)
    lines = []
    try:
        seen = _root_identity(root)
        index.regenerate(root, cfg, guard=lambda: _same_root(root, seen))
    except Exception as e:   # never a bare except: an interrupt or SystemExit propagates (r8by; as session_start.py and gate_index.py)
        lines.append("FAIL context.index: %s" % safe_text(e))
    args = ["--root", root, "--session", session_id]
    if role in dispatch.ROLES:
        args += ["--role", role]
    result = run_check("context", lambda a: gate_context.check(a, (receipts_root, receipts_cfg)), args)
    return enforced, lines + [ln for ln in result.render(False).split("\n") if ln.startswith("FAIL ")]


def _context(ctx: HookContext, role: Optional[str]) -> tuple:
    """``(refuse, warn)``: strict refuses with the gate's lines and one way-out line, light and standard warn."""
    try:
        enforced, fails = context_gate(ctx.cfg, ctx.root, ctx.session_id, role, ctx.root, ctx.cfg)
    except ValueError as e:
        return ["FAIL hook.agent.context: %s%s" % (safe_text(e), WAY_OUT)], []
    if not fails:
        return [], []
    if enforced:
        return fails + [_CONTEXT], []
    return [], [WARNING + ln for ln in fails]


def _record(ctx: HookContext, state: Optional[dict]) -> Optional[tuple]:
    """``(role, depth, worktree, branch)`` of the record for the subagent this hook fires in (found by the SHA of the
    first prompt of its own transcript, M3), else ``None``: no store, no readable prompt, no record, an ambiguous one."""
    if type(state) is not dict or ctx.agent_id is None:
        return None
    prompt = transcript.first_prompt(transcript.own_transcript(ctx))
    if prompt is None:
        return None
    try:
        sha = session.prompt_sha(prompt)
    except (TypeError, UnicodeEncodeError):
        return None
    return session.lookup(state, sha)


def dispatcher(ctx: HookContext, state: Optional[dict]) -> Optional[dict]:
    """The dispatcher the gate input names (``id``, ``depth``, ``live_children``, ``live_total``), or ``None`` when
    the store is unavailable (``state`` ``None``) or the agent's record is missing or ambiguous. The counts are built
    from ``len`` so each is a plain ``int``."""
    if type(state) is not dict:
        return None
    if ctx.agent_id is None:
        who, role, depth = "session", "session", 0
    else:
        found = _record(ctx, state)
        if found is None:
            return None
        who, role, depth = ctx.agent_id, found[0], found[1]
    return {"id": role, "depth": depth, "live_children": session.live_children(state, who),
            "live_total": session.live_total(state)}


def _program_live(ctx: HookContext) -> Optional[bool]:
    try:
        return bool(programs.live_programs(ctx.root, ctx.cfg))
    except GateError:
        return None


def _role(prompt: str) -> Optional[str]:
    try:
        return dispatch.role_of(dispatch.parse(prompt)[0]["Role"])
    except (ValueError, KeyError):
        return None


def _task_lines(prompt: str) -> tuple:
    """``(matching, malformed)``: the lines of the ``## Task`` body (split on LF only) that read ``worktree: /...``,
    and those that start ``worktree:`` but do not (Q2)."""
    body = dispatch.parse(prompt)[0].get("Task")
    if body is None:
        return [], []
    match, bad = [], []
    for line in body.split("\n"):
        if line.startswith(_PREFIX + "/"):
            match.append(line[len(_PREFIX):])
        elif line.startswith("worktree:"):
            bad.append(line)
    return match, bad


def _in_group(ctx: HookContext, dispatcher_: Optional[dict], state: Optional[dict], branch: Optional[str]) -> bool:
    """Whether ``branch`` is a group branch ``<p>/<s>/<g>`` of the stream the dispatcher's record is bound to, read
    from the record's own ``branch`` field, never from the worktree now (F-B3p-20; CD7, CD8)."""
    if dispatcher_ is None or ctx.agent_id is None or not branch:
        return False
    found = _record(ctx, state)
    if found is None or not found[3]:
        return False
    try:
        mine, theirs = programs.parse_branch(found[3]), programs.parse_branch(branch)
    except ValueError:
        return False
    return (mine is not None and theirs is not None and mine[0] == "stream" and theirs[0] == "group"
            and mine[1] == theirs[1] and mine[2] == theirs[2])


def _bind(ctx: HookContext, text: str, dispatcher_: Optional[dict], state: Optional[dict]) -> tuple:
    shown = safe_text(text)
    refused = ["hook.agent.worktree: %s is not the top level of a worktree of this repository (the first line of '## Task' "
               "must read 'worktree: <absolute path>')" % shown]
    try:
        text.encode("utf-8")
    except UnicodeEncodeError:
        return "", None, refused
    if "\0" in text:                       # before realpath: 3.9 returns a string for it, 3.13 raises (CD14)
        return "", None, refused
    real = os.path.realpath(text)
    if not worktrees.same_repository(ctx.root, real):
        return "", None, refused
    try:
        branch = worktrees.bound_branch(real)
    except GateError:
        return "", None, refused
    tops, notes = worktrees.allowed(ctx, ctx.root, ctx.cfg, state)
    if real in tops or _in_group(ctx, dispatcher_, state, branch):
        return real, branch or "", []
    named = sorted(tops)[:3]
    listed = ", ".join(safe_text(t) for t in named) + (", ..." if len(tops) > 3 else "")
    fails = ["hook.agent.worktree: %s is not one of the dispatcher's worktrees (the first line of '## Task' must read "
             "'worktree: <absolute path>' naming one of %s)" % (shown, listed)]
    return "", None, fails + ["hook.agent.worktree: %s" % safe_text(n) for n in notes]


def _worktree(ctx: HookContext, prompt: str, dispatcher: Optional[dict], state: Optional[dict]) -> tuple:
    """``(path, branch, fails)`` for the dispatch ``prompt``: ``path`` the ``realpath`` of the worktree bound to the child (or
    ``""`` for none) and ``fails`` the ``hook.agent.worktree: <reason>`` lines (no ``FAIL`` prefix, no way out).

    The ``worktree:`` line is the first ``## Task`` line reading ``worktree: /<path>``; it must be the top level of a
    worktree of this repository and one of the dispatcher's allowed worktrees (or a group worktree of its stream).
    With no line and no program live the main checkout is bound when the dispatcher may hold it, else nothing; with
    a program live a worker is refused and a controller binds nothing."""
    match, bad = _task_lines(prompt)
    if len(match) > 1:
        return "", None, ["hook.agent.worktree: two worktree: lines in ## Task"]
    if bad:
        return "", None, ["hook.agent.worktree: the line must read 'worktree: <absolute path>'"]
    if match:
        return _bind(ctx, match[0], dispatcher, state)
    live = _program_live(ctx)
    if live is None or live:
        role = _role(prompt)
        if role is None or role not in dispatch.CONTROLLER_ROLES:
            return "", None, ["hook.agent.worktree: a worker in a live program names its worktree (the first line of '## Task' "
                             "must read 'worktree: <absolute path>')"]
        return "", None, []
    main = os.path.realpath(ctx.root)
    tops, _ = worktrees.allowed(ctx, ctx.root, ctx.cfg, state)
    return (main, None, []) if main in tops else ("", None, [])


def worktree_of(ctx: HookContext, prompt: str, dispatcher: Optional[dict], state: Optional[dict]) -> tuple:
    """``(path, fails)`` of ``_worktree``: ``path`` the ``realpath`` of the worktree bound to the child (or ``""``)
    and ``fails`` the ``hook.agent.worktree: <reason>`` lines (no ``FAIL`` prefix, no way out)."""
    path, _, fails = _worktree(ctx, prompt, dispatcher, state)
    return path, fails


def _gate(ctx: HookContext, prompt: str, disp: Optional[dict], live: Optional[bool]) -> tuple:
    """``(fail_lines, context_lines)`` of the gate run for this dispatch."""
    data = {"prompt": prompt}
    for name in ("subagent_type", "model"):
        if name in ctx.tool_input:
            data[name] = ctx.tool_input[name]
    if disp is not None:
        data["dispatcher"] = disp
    if live is not None:
        data["program_live"] = live
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "dispatch.json")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(json.dumps(data))
        result = run_check("dispatch", gate_dispatch.check, ["--root", ctx.root, "--input", path])
    lines = [ln for ln in result.render(False).split("\n") if ln != ""]
    return [ln for ln in lines if ln.startswith("FAIL ")], [ln for ln in lines if ln.startswith(_IN_FORCE)]


def _decide(ctx: HookContext, prompt: str, required: bool, state: Optional[dict], store_error: Optional[str]) -> Outcome:
    disp = dispatcher(ctx, state)
    fails, in_force = [], []
    if required:
        fails, in_force = _gate(ctx, prompt, disp, _program_live(ctx))
    path, branch, wfails = _worktree(ctx, prompt, disp, state)
    deny = list(fails) + ["FAIL %s%s" % (f, WAY_OUT) for f in wfails]
    if store_error is not None and required:
        deny.append("FAIL hook.agent.session: %s%s" % (safe_text(store_error), WAY_OUT))
    refuse, warn = _context(ctx, disp["id"] if disp is not None else None)   # D-R32-R: no role without a known dispatcher
    deny += refuse
    if deny:
        return Outcome(deny=deny + warn)   # D-R32-W: the warnings print whatever else the hook decides
    if disp is None:
        if required:
            return Outcome(deny=["FAIL hook.agent.dispatcher: the dispatcher is unknown and the gate passed it%s" % WAY_OUT]
                           + warn)
        return Outcome(context=warn)       # no gate applies and no count to base a record on (plan step 5)
    role = _role(prompt) or "unknown"
    if path and branch is None:            # no line: the main checkout is read here; with a line it was read in _bind
        branch = worktrees.bound_branch(path) or ""   # the branch is read once per dispatch, never again (F-B3p-20)
    branch = branch or ""
    session.add_dispatch(state, session.prompt_sha(prompt), role, disp["depth"] + 1, ctx.agent_id or "session", path,
                         branch)
    return Outcome(context=in_force + warn)


def handle(ctx: HookContext) -> Outcome:
    if type(ctx) is not HookContext:   # as pre_bash's row ET33 (Q-RS4-1 (A))
        raise TypeError("ctx must be a HookContext")
    if ctx.cfg_error is not None or ctx.cfg is None:
        return Outcome(deny=["FAIL hook.agent.config: %s; fix .strict-delivery/config.yml%s"
                             % (ctx.cfg_error, WAY_OUT)])
    prompt = ctx.tool_input.get("prompt")
    usable = type(prompt) is str
    if usable:
        try:
            prompt.encode("utf-8")
        except UnicodeEncodeError:
            usable = False
    if not usable:
        return Outcome(deny=["FAIL hook.agent.prompt: the Agent call has no usable prompt (a str that encodes as UTF-8)%s"
                             % WAY_OUT])
    required = dispatch.required(ctx.root, ctx.cfg)
    entered = done = False
    outcome = None
    try:
        with session.locked(ctx.env, ctx.session_id) as state:
            entered = True
            outcome = _decide(ctx, prompt, required, state, None)
            done = True
    except session.SessionUnavailable as e:
        if entered and not done:
            raise
        if done:                           # the write on lock exit failed: the count would be lost (Q5); every FAIL line stays
            return Outcome(deny=list(outcome.deny) + ["FAIL hook.agent.session: %s%s" % (safe_text(e), WAY_OUT)]
                           + [ln for ln in outcome.context if ln.startswith(WARNING)])   # D-R32-W
        return _decide(ctx, prompt, required, None, str(e))
    return outcome
