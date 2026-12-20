"""PreToolUse Bash handler (Task 3b.2): the text refusals, the git-write target check and the refusals of a git commit; (Task 3b.3)
the push, base and ref lists for a plain git command, and the ``gh`` list (``gh_refusals``: a text that names ``gh`` with ``api``,
``alias``, ``pr merge``, ``pr create`` (``pr new`` is gh's alias of it) or ``repo sync``; no git or state read but in the cd form of a passing ``gh pr merge``, and a failing
git there is a refusal, so a failing git never hides a gh line; its ``gh api`` rule reads the words of the call (ruling (3b));
its ``gh pr merge`` rule also reads ``merge.mode`` of the loaded config, P:3789, and in the ``cd <dir> &&`` form the config of
the directory's top level, decision Q16 (iii) (b)).

It reads only ``tool_input["command"]``, prints nothing but the context gate's warnings on a commit (Task R3.2), writes
nothing in the repository (the session store is the only write, entered once for a subagent) except the generated,
git-ignored files that ``index.regenerate`` writes at the commit's target root before the context gate (spec :236-237: "The
SessionStart hook, ``python3 -m gates index`` and CI (when installed) regenerate the generated files before use"; owner
Q-PLG-FIX (a), 2026-12-16; F-20261216-i7zq), and builds a
``bashpolicy.Policy`` first for the hook's own root, then for the target root that ``bashpolicy.target_root`` returns
(decision CD2). Stated limit (owner answer 2026-11-29):
``ssh host '<git write>'`` runs on another host and is outside the hook's scope. Standard library only."""
from __future__ import annotations

import os
from typing import Optional

from gates.hooks import pre_agent
from gates.lib import config, gitinfo, session, shellscan, transcript, worktrees
from gates.lib.bashpolicy import (INHERITED_GIT_ENV, LIST_SUBS, Policy, base_refusals, base_update_refusals, c_option_in_text,
                                  commit_refusals, effective_words, expansion_c_option, gh_refusals, git_call, is_git_write,
                                  push_refusals, ref_refusals, shell_alias_texts, target_root, text_refusals,
                                  write_text_refusals)
from gates.lib.hookio import HookContext, Outcome
from gates.lib.result import GateError, Result, safe_text
from gates.tools import githooks

_WAY = "run it with the ! prefix if you must, or ask the owner"
_C_OPTION = "FAIL hook.bash.global-option.-c: git option -c before the subcommand is refused; %s" % _WAY  # bashpolicy.py:386's format


def _state_access(ctx: HookContext):
    """The zero-argument callable of ``Policy.state_access``: ``(tops, fails, record)`` of the caller. The session store is
    entered only for a subagent (the main session's ``allowed`` ignores the state), and once per callable: the first answer
    is kept (Task R3.2 fix round 1, F-20261210-xpds), so the commit refusals and the context gate read one record."""
    def read() -> tuple:
        if ctx.agent_id is None:
            tops, fails = worktrees.allowed(ctx, ctx.root, ctx.cfg, None)
            return tops, fails, None
        try:
            with session.locked(ctx.env, ctx.session_id) as state:
                tops, fails = worktrees.allowed(ctx, ctx.root, ctx.cfg, state)
                prompt = transcript.first_prompt(transcript.own_transcript(ctx))
                record = session.lookup(state, session.prompt_sha(prompt)) if prompt is not None else None
        except session.SessionUnavailable as e:
            tops, fails = worktrees.allowed(ctx, ctx.root, ctx.cfg, None)
            return tops, fails + [safe_text(e)], None
        return tops, fails, record
    kept: list = []

    def access() -> tuple:
        if not kept:
            kept.append(read())
        return kept[0]
    return access


def _policy(ctx: HookContext, root: str, aliases: dict, access) -> Policy:
    """The ``Policy`` of ``root``. ``access`` is the call's one ``_state_access(ctx)`` callable, required (``handle`` builds it
    once, so every Policy of one Bash hook call shares it and the session store is entered at most once: F-20261213-83zn)."""
    if root == ctx.root:
        cfg, err = ctx.cfg, ctx.cfg_error
    else:
        cfg, err = None, None
        try:
            cfg = config.load(root)
        except GateError as e:
            err = safe_text(e)
    base = cfg["base_branch"] if cfg is not None else config.DEFAULTS["base_branch"]
    return Policy(root=root, cfg=cfg, cfg_error=err, env=ctx.env, aliases=aliases, branch=gitinfo.current_branch(root),
                  base=base, agent_key=ctx.agent_id if ctx.agent_id is not None else "session", cwd=ctx.cwd,
                  state_access=access)


def _gh_lines(ctx: HookContext, command: str, access) -> list:
    """The lines of the ``gh`` list (Task 3b.3 part 1c-A): the same for every actor. The policy holds no aliases and no branch
    (``gh_refusals`` reads no git or state but for the ``cd <dir> &&`` form of a passing ``gh pr merge``, where a git error is
    the config refusal; ``gh pr merge`` reads ``merge.mode`` of the loaded config), so no git error can hide a gh line (WH6)."""
    cfg = ctx.cfg
    base = config.DEFAULTS["base_branch"] if cfg is None else cfg["base_branch"]   # `gh_refusals` reads no base: a non-empty name
    p = Policy(root=ctx.root, cfg=cfg, cfg_error=ctx.cfg_error, env=ctx.env, aliases={}, branch=None, base=base,
               agent_key=ctx.agent_id if ctx.agent_id is not None else "session", cwd=ctx.cwd, state_access=access)
    return gh_refusals(command, p)


def _run_gates(ctx: HookContext):
    def run(root: str) -> Result:
        try:
            status = githooks.status_result(root, ctx.framework_dir)
            healthy = not any(ln.status == "FAIL" and ln.id == "githooks.pre-commit" for ln in status.lines)
        except GateError:
            healthy = False
        if healthy:
            return Result("hook.bash.gates", [])
        return githooks.pre_commit_result(root)
    return run


def _named_top(ctx: HookContext, named: Optional[str]) -> Optional[str]:
    """The git top level of the directory ``named`` (joined to ``cwd``), or ``None`` when it does not resolve (a path ``os``
    cannot encode, a lone high surrogate, resolves to none on every interpreter and platform: row LS4, F-20261212-7hkt)."""
    if not named or _nul_in(ctx, named):   # row N1 (R6a-3, F-20261210-uqx2): a NUL reaches no os call (3.13 raises ValueError)
        return None
    try:
        return gitinfo.toplevel(os.path.realpath(os.path.join(ctx.cwd, named)))
    except (GateError, UnicodeEncodeError):   # row LS4: realpath raises on a lone high surrogate on 3.13 and on 3.9 on Linux
        return None


def _nul_in(ctx: HookContext, named: Optional[str]) -> bool:
    """Whether the directory ``named`` (the ``-C`` or ``cd`` word), joined to ``cwd``, holds a NUL: no os call is made on it
    (row N1, the class of R6a-3); ``_git_lines`` gives the refusal line of ``bashpolicy.target_root`` for it."""
    return bool(named) and "\0" in os.path.join(ctx.cwd, named)


def _views(command: str) -> tuple:
    """The raw text and the space-joined quote-removed words (ruling R1: every text check reads both)."""
    return command, " ".join(shellscan.scan(command).words)


def _has(views: tuple, word: str, casefold: bool = False) -> bool:
    return any(shellscan.token_in(v, word, casefold) for v in views)


def _inherited_lines(ctx: HookContext) -> list:
    """Ruling R3-4 (F-20261126-xevm): a line for each of ``GIT_INDEX_FILE``, ``GIT_DIR`` and ``GIT_WORK_TREE`` the hook
    inherited (an inherited variable reaches the Bash tool too: the target of a write cannot be checked), on every branch
    that judges a git write."""
    return ["FAIL hook.bash.target: the hook inherited %s; %s" % (name, _WAY) for name in INHERITED_GIT_ENV if name in ctx.env]


def _c_option(scan, call, other_program: bool, command: str, aliases: dict) -> bool:
    """Ruling N1 (F-20261126-2z9y): whether ``git -c`` is in play. A plain git command: its global options (before the
    subcommand, after alias resolution) hold ``-c``, or a ``!`` body it reaches holds git's global ``-c``
    (``c_option_in_text``). Any other text (not plain, a program that is not git, or a plain scan with no program word,
    ``git_call`` None, such as ``LANG='git -c a=b push'``; F-20261215-z6cz): a whole token ``-c`` in the option run of a
    ``git`` word, either view, that is git's global ``-c`` before the subcommand, read fail closed where the words cannot tell
    (owner answer Q-PLG-FIX (a) 2026-12-16, plan :3335, F-20261216-k8mm): ``git grep -c x``, ``git log; wc -c f`` and
    ``cut -c 1-3`` do not hold it."""
    if scan.plain and call is not None and not other_program:
        return (any(ln.startswith("FAIL hook.bash.global-option.-c:") for ln in call.lines)
                or expansion_c_option(call)
                or any(c_option_in_text(t) for t in shell_alias_texts(call, aliases)))
    return c_option_in_text(command)


_CONTEXT = ("FAIL hook.bash.context: the session's required reads are missing, stale or could not be checked; "
            "read the files named above and commit again; %s" % _WAY)


def _context_lines(ctx: HookContext, pol: Policy, warns: list, access) -> list:
    """The refusal lines of ``gate_context`` for the commit judged at ``pol.root`` (Task R3.2, D-R32-T: the target root, with
    its own profile; the required reads and their paths are the target's too); the session's read receipts are the hook root's
    (``ctx.root``, ``ctx.cfg``), where ``post_read`` recorded them (F-20261213-7fef; spec section 9: the gate "checks the reads
    of the session making the dispatch or commit"). Under light and standard the gate's lines are appended to ``warns``
    (D-R32-W). The caller's role is
    its dispatch record's (D-R32-R: none for the main session or a missing record), read from ``access``, the hook root's
    ``Policy.state_access`` that the commit refusals used (one store entry, F-20261210-xpds). A target whose config did not
    load is already refused by the commit refusals' config line."""
    if pol.cfg is None:
        return []
    role = None
    if ctx.agent_id is not None:
        record = access()[2]
        role = record[0] if record is not None else None
    try:
        enforced, fails = pre_agent.context_gate(pol.cfg, pol.root, ctx.session_id, role, ctx.root, ctx.cfg)
    except ValueError as e:
        return ["FAIL hook.bash.context: %s; %s" % (safe_text(e), _WAY)]
    if not fails:
        return []
    if enforced:
        return fails + [_CONTEXT]
    warns += [pre_agent.WARNING + ln for ln in fails]
    return []


def _git_lines(ctx: HookContext, command: str, warns: list, access) -> list:
    scan = shellscan.scan(command)
    aliases = dict(gitinfo.aliases(ctx.root))
    p0 = _policy(ctx, ctx.root, aliases, access)
    call = git_call(scan, aliases) if scan.plain else None
    named = None
    if call is not None:
        named = call.argv_C if call.argv_C is not None else scan.cd
    top = _named_top(ctx, named)
    if top is not None and top != ctx.root:
        aliases = {**aliases, **dict(gitinfo.aliases(top))}
        call = git_call(scan, aliases)
        p0 = _policy(ctx, ctx.root, aliases, access)
    # A plain command whose program is not git (`bash -c 'git -C X reset --hard'`, `zsh -c '...'`, `env -S '...'`) runs a
    # text this hook cannot parse: its git words are read as the text of a non-plain command is (ruling (3b) on text
    # checks: "a command that mentions `git` with ... is refused unless it is exactly one plain simple command whose
    # program is `git`"; decision Q3 for the target of a non-plain write).
    other_program = scan.plain and call is not None and any(ln.startswith("FAIL hook.bash.not-git") for ln in call.lines)
    rule = write_text_refusals(command, aliases, p0.agent_key)
    if rule:
        # RULE-A (Q-HK5-1 (a), T:690): a git write in text that is not one plain git command is refused for every actor,
        # with no target step; the lines in the order of CDP2: the U1 not-git line of a refused env wrapper, the inherited
        # GIT_* lines (ruling R3-4), the -c line (ruling N1), the compound write line
        env_lines = []
        if call is not None and call.env_refused:
            env_lines = [ln for ln in call.lines if ln.startswith("FAIL hook.bash.not-git")]
        c_line = [_C_OPTION] if _c_option(scan, call, other_program, command, aliases) else []
        return env_lines + _inherited_lines(ctx) + c_line + [ln for ln in rule if ln != _C_OPTION]
    lines, root = _judged(ctx, command, scan, aliases, p0, call, warns)
    lines += _list_lines(ctx, command, scan, aliases, call, root, lines, access)
    if _nul_in(ctx, named):   # row N1 (R6a-3, F-20261210-uqx2): the line target_root gives a write, for every command
        lines.append("FAIL hook.bash.target: %s has no git top level; %s" % (safe_text(os.path.join(ctx.cwd, named)), _WAY))   # `handle` prints it once
    if _c_option(scan, call, other_program, command, aliases) and _C_OPTION not in lines:
        lines.append(_C_OPTION)   # N1: on every git command, after the lines it gets otherwise
    return lines


def _run_push_gates(ctx: HookContext):
    """The ``run_gates(root, updates)`` of ``push_refusals`` (plan :3774, owner answer Q-B3plan-1 (a)): git's own pre-push
    hook runs the gates at push time when the hooks are healthy; when ``pre-push`` is missing, foreign or stale (or the status
    cannot be read) the gates run here."""
    def run(root: str, updates: list) -> Result:
        try:
            status = githooks.status_result(root, ctx.framework_dir)
            healthy = not any(ln.status == "FAIL" and ln.id == "githooks.pre-push" for ln in status.lines)
        except GateError:
            healthy = False
        if healthy:
            return Result("hook.bash.gates", [])
        return githooks.pre_push_result(root, updates)
    return run


def _list_lines(ctx: HookContext, command: str, scan, aliases: dict, call, root: Optional[str], earlier: list,
                access) -> list:
    """The lines of the push, base-checked-out, base-update and ref lists (Task 3b.3), for one plain git command whose program is
    git (every other text is RULE-A's, the lists are not reached). ``root`` is the target root ``_judged`` found for a write;
    a write whose target was refused has none and gets no list (``earlier`` holds the target lines). The gates of a push run
    only when ``earlier`` is empty."""
    if not scan.plain or call is None or call.sub not in LIST_SUBS:
        return []
    if root is None:
        if is_git_write(call.sub, call.args):
            return []
        root = _named_top(ctx, call.argv_C if call.argv_C is not None else scan.cd) or ctx.root
    p = _policy(ctx, root, aliases, access)   # the call's one callable: the ref rule reads the record the commit refusals read
    run = _run_push_gates(ctx) if not earlier else (lambda _root, _updates: Result("hook.bash.gates", []))
    return (push_refusals(command, p, run) + base_refusals(command, p) + base_update_refusals(command, p)
            + ref_refusals(command, p))


def _judged(ctx: HookContext, command: str, scan, aliases: dict, p0: Policy, call, warns: list) -> tuple:
    """``(lines, root)``: the lines of the commit and write judgment of ``command`` (``[]`` for a command that is neither)
    and the target root it found (``None`` when it found none or the target was refused). A text that is not one plain git
    command is judged here for ``commit`` only: its writes are RULE-A's (``write_text_refusals``). The context gate's lines
    of a commit (Task R3.2) are added to the lines, or to ``warns`` under light and standard (``_context_lines``)."""
    words = effective_words(command, aliases)
    is_commit = "commit" in words
    is_write = scan.plain and call is not None and call.sub is not None and is_git_write(call.sub, call.args)
    if not (is_commit or is_write):
        return [], None
    run = _run_gates(ctx)
    if not scan.plain:
        return commit_refusals(command, p0, run) + _context_lines(ctx, p0, warns, p0.state_access), None
    if is_write and not is_commit:
        lines = list(call.lines)   # `is_write` holds only for a call with a subcommand: it has no not-git line
        lines += _inherited_lines(ctx)
        root, fails = target_root(scan, call.argv_C, p0)
        return lines + fails, root
    root, fails = target_root(scan, call.argv_C if call is not None else None, p0)
    if root is None:
        return fails + commit_refusals(command, p0, run, stop=True), None
    target = _policy(ctx, root, aliases, p0.state_access)
    lines = commit_refusals(command, target, run)
    # F-20261210-82nd: gated when the subcommand `commit_refusals` reads for its `-n` step is `commit`; F-20261211-5fct: also when
    # it cannot be resolved (`call.sub` None: a `!` alias, which `effective_words` counts as a commit, may run one), fail closed
    if call is not None and (call.sub is None or call.sub == "commit"):
        return lines + _context_lines(ctx, target, warns, p0.state_access), root
    return lines, root


def handle(ctx: HookContext) -> Outcome:
    if type(ctx) is not HookContext:   # row ET33 (Q-RS4-1 (A))
        raise TypeError("ctx must be a HookContext")
    if type(ctx.tool_input) is not dict:   # row ET34: the input line, never an exception
        return Outcome(deny=["FAIL hook.bash.input: command must be a string; %s" % _WAY])
    command = ctx.tool_input.get("command")
    if type(command) is not str:
        return Outcome(deny=["FAIL hook.bash.input: command must be a string; %s" % _WAY])
    deny = text_refusals(command, ctx.agent_id)
    warns: list = []   # the context gate's warnings (light, standard): printed whatever else the hook decides (D-R32-W)
    access = _state_access(ctx)   # one callable for every Policy this call builds: the session store is entered at most once (F-20261213-83zn)
    try:
        deny += _git_lines(ctx, command, warns, access)
    except GateError as e:
        # D3-1: the policy or the aliases cannot be read, so any git word may be a write: a command holding a `git`
        # token (raw or quote-removed) is refused; a command with no `git` token passes (spec §4 "fail closed")
        if _has(_views(command), "git", True):
            deny.append("FAIL hook.bash.git: %s; %s" % (safe_text(e), _WAY))
    deny += _gh_lines(ctx, command, access)   # CD9: after the git lines; it runs whatever the git lines did (its one git read, the cd form of a passing `gh pr merge`, turns a git error into a refusal line)
    deny = list(dict.fromkeys(deny))   # decision Q5 (a): identical lines are printed once
    if deny:
        return Outcome(deny=deny + warns)
    return Outcome(context=warns)
