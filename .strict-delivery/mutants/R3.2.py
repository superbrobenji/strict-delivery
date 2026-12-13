# Task R3.2 (gate_context in PreToolUse Agent and in the gated commit), CI3 format (tests/ci_mutants.py on main).
# Built to stream-common :84-92 and :100 (owner 2026-12-10): an id only on a condition or guard this change adds or changes
# (boundary variants for a comparison, one id for a single-operand guard) plus one id per distinct message; no id on a call,
# argument or constant that is not a condition (the argument list passed to gate_context.check, --root and --role values,
# dict(ctx, kinds={}), the Outcome fields). GUARD lists the guard ids; the message ids run in the sampled 25 % and at the
# stream-end full run. No id on a test-module line.

M = {
    # ---- gates/gate_context.py: the no-kind call (D-R32-K, Q-RS18-1 (A))
    'R32-C1': ('gates/gate_context.py', '    if ns.kind is None:   # D-R32-K', '    if False:   # D-R32-K'),
    'R32-C2': ('gates/gate_context.py', '            if getattr(ns, flag) is not None:', '            if getattr(ns, flag):'),
    'R32-C3': ('gates/gate_context.py', '    if ns.kind is not None:\n        try:', '    if False:\n        try:'),
    'R32-C4': ('gates/gate_context.py', '        if kind is None:   # Q-RS18-1 (A)', '        if False:   # Q-RS18-1 (A)'),
    'R32-C5': ('gates/gate_context.py', 'raise GateError("--%s needs --kind" % flag)', 'raise GateError("--%s needs --kinds" % flag)'),
    # ---- gates/hooks/pre_agent.py
    'R32-A1': ('gates/hooks/pre_agent.py', '    if type(ctx) is not HookContext:', '    if not isinstance(ctx, HookContext):'),
    'R32-A2': ('gates/hooks/pre_agent.py', '    if type(ctx) is not HookContext:', '    if False:'),
    'R32-A3': ('gates/hooks/pre_agent.py', '    if role in dispatch.ROLES:', '    if role is not None:'),
    'R32-A4': ('gates/hooks/pre_agent.py', '    if enforced:\n        return fails + [_CONTEXT], []', '    if not enforced:\n        return fails + [_CONTEXT], []'),
    'R32-A5': ('gates/hooks/pre_agent.py', '    if enforced:\n        return fails + [_CONTEXT], []', '    if False:\n        return fails + [_CONTEXT], []'),
    'R32-A6': ('gates/hooks/pre_agent.py', '    if not fails:\n        return [], []', '    if False:\n        return [], []'),
    'R32-A7': ('gates/hooks/pre_agent.py', '    except ValueError as e:\n        return ["FAIL hook.agent.context:', '    except KeyError as e:\n        return ["FAIL hook.agent.context:'),
    'R32-A8': ('gates/hooks/pre_agent.py', 'result.render(False).split("\\n") if ln.startswith("FAIL ")]', 'result.render(False).split("\\n") if True]'),
    'R32-A9': ('gates/hooks/pre_agent.py', 'disp["id"] if disp is not None else None', 'disp["id"] if True else None'),
    'R32-A10': ('gates/hooks/pre_agent.py', 'if ln.startswith(WARNING)]', 'if False]'),
    'R32-A11': ('gates/hooks/pre_agent.py', '"read the files named above and dispatch again"', '"read the files named above and dispatch againX"'),
    'R32-A12': ('gates/hooks/pre_agent.py', '"FAIL hook.agent.context: %s%s" % (safe_text(e), WAY_OUT)', '"FAIL hook.agent.contextX: %s%s" % (safe_text(e), WAY_OUT)'),
    'R32-A13': ('gates/hooks/pre_agent.py', 'WARNING = "warning: "', 'WARNING = "warn: "'),
    # fix round 1, part A (F-20261210-ds5v: the message at :237 and the :264 variant; F-20261210-itej: context_gate's exact types)
    'R32-A14': ('gates/hooks/pre_agent.py', 'raise TypeError("ctx must be a HookContext")', 'raise TypeError("ctx must be a HookContextX")'),
    'R32-A15': ('gates/hooks/pre_agent.py', 'if ln.startswith(WARNING)]', 'if True]'),
    'R32-A16': ('gates/hooks/pre_agent.py', '    if cfg is not None and type(cfg) is not dict:', '    if True and type(cfg) is not dict:'),
    'R32-A17': ('gates/hooks/pre_agent.py', '    if cfg is not None and type(cfg) is not dict:', '    if cfg is not None and not isinstance(cfg, dict):'),
    'R32-A18': ('gates/hooks/pre_agent.py', '    if cfg is not None and type(cfg) is not dict:', '    if False:'),
    'R32-A19': ('gates/hooks/pre_agent.py', '    shellscan._check_str(root, "context_gate: root")', '    pass'),
    'R32-A20': ('gates/hooks/pre_agent.py', '    shellscan._check_str(session_id, "context_gate: session_id")', '    pass'),
    'R32-A21': ('gates/hooks/pre_agent.py', '    if role is not None:\n        shellscan._check_str(role,', '    if False:\n        shellscan._check_str(role,'),
    'R32-A22': ('gates/hooks/pre_agent.py', '    if role is not None:\n        shellscan._check_str(role,', '    if True:\n        shellscan._check_str(role,'),
    'R32-A23': ('gates/hooks/pre_agent.py', 'raise TypeError("context_gate: cfg must be dict or None, not %s"', 'raise TypeError("context_gate: cfg must be a dict or None, not %s"'),
    # fix round 1 of the batch final review (F-20261213-7fef: the receipts root and config of the hook that recorded the reads).
    # One id per new guard condition (refusal conditions of exact types and the named refusal of an unusable receipts config);
    # the call that passes the receipts root and config (the fix itself) has its red-on-parent transcript (stream-common :89.5)
    # and no id (:100).
    'R32-A24': ('gates/hooks/pre_agent.py', '    shellscan._check_str(receipts_root, "context_gate: receipts_root")', '    pass'),
    'R32-A25': ('gates/hooks/pre_agent.py', '    if receipts_cfg is not None and type(receipts_cfg) is not dict:', '    if False:'),
    'R32-F1': ('gates/gate_context.py', '    if receipts_at is not None:\n        _check_receipts_at(receipts_at)', '    if False:\n        _check_receipts_at(receipts_at)'),
    'R32-F2': ('gates/gate_context.py', '    if type(receipts_at) is not tuple:', '    if not isinstance(receipts_at, tuple):'),
    'R32-F3': ('gates/gate_context.py', '    if len(receipts_at) != 2:', '    if len(receipts_at) > 2:'),
    'R32-F4': ('gates/gate_context.py', '    if type(receipts_at[0]) is not str:', '    if not isinstance(receipts_at[0], str):'),
    'R32-F5': ('gates/gate_context.py', '    if receipts_at[1] is not None and type(receipts_at[1]) is not dict:', '    if False:'),
    'R32-F6': ('gates/gate_context.py', '    if receipts_cfg is None:\n        raise GateError("receipts root', '    if False:\n        raise GateError("receipts root'),
    # ---- gates/hooks/pre_bash.py
    'R32-B1': ('gates/hooks/pre_bash.py', '    if pol.cfg is None:\n        return []', '    if False:\n        return []'),
    # B2 re-pointed (fix round 1, F-20261210-xpds): the record is read from the commit refusals' state access, `access()[2]`, no longer a second `_state_access(ctx)()` call
    'R32-B2': ('gates/hooks/pre_bash.py', '    if ctx.agent_id is not None:\n        record = access()[2]', '    if False:\n        record = access()[2]'),
    'R32-B3': ('gates/hooks/pre_bash.py', 'role = record[0] if record is not None else None', 'role = record[0] if True else None'),
    'R32-B4': ('gates/hooks/pre_bash.py', '    except ValueError as e:\n        return ["FAIL hook.bash.context:', '    except KeyError as e:\n        return ["FAIL hook.bash.context:'),
    'R32-B5': ('gates/hooks/pre_bash.py', '    if not fails:\n        return []', '    if False:\n        return []'),
    'R32-B6': ('gates/hooks/pre_bash.py', '    if enforced:\n        return fails + [_CONTEXT]', '    if not enforced:\n        return fails + [_CONTEXT]'),
    'R32-B7': ('gates/hooks/pre_bash.py', '    if enforced:\n        return fails + [_CONTEXT]', '    if False:\n        return fails + [_CONTEXT]'),
    'R32-B8': ('gates/hooks/pre_bash.py', '    if deny:\n        return Outcome(deny=deny + warns)', '    if False:\n        return Outcome(deny=deny + warns)'),
    'R32-B9': ('gates/hooks/pre_bash.py', '"read the files named above and commit again; %s" % _WAY', '"read the files named above and commit againX; %s" % _WAY'),
    'R32-B10': ('gates/hooks/pre_bash.py', '"FAIL hook.bash.context: %s; %s" % (safe_text(e), _WAY)', '"FAIL hook.bash.contextX: %s; %s" % (safe_text(e), _WAY)'),
    # fix round 1, Bash side (F-20261210-82nd, -xpds): the commit classifier of the context gate and the one-entry state access.
    # No id on the `call is not None` operand of B11's condition (recorded as R32-B15 in the round 2 comment below).
    # Fix round 2 (F-20261211-5fct) re-points B11 and B12 to the condition `call is not None and (call.sub is None or call.sub ==
    # "commit")`: B11 drops the whole subcommand test (every plain git text holding the word is gated again, as at 07d5fa3);
    # B12 swaps `==` for `!=` on the operand that resolves to commit.
    'R32-B11': ('gates/hooks/pre_bash.py', '    if call is not None and (call.sub is None or call.sub == "commit"):', '    if call is not None:'),
    'R32-B12': ('gates/hooks/pre_bash.py', 'or call.sub == "commit"):', 'or call.sub != "commit"):'),
    'R32-B13': ('gates/hooks/pre_bash.py', '        if not kept:\n            kept.append(read())', '        if True:\n            kept.append(read())'),
    'R32-B14': ('gates/hooks/pre_bash.py', '        if not kept:\n            kept.append(read())', '        if False:\n            kept.append(read())'),
    # Fix round 2 (F-20261211-5fct), one id per operand of the new guard `call is not None and (call.sub is None or call.sub ==
    # "commit")` (boundary variants only, stream-common :84-:90):
    # R32-B15 (`call is not None` forced True) is dropped as equivalent: a text that reaches the plain branch is plain, and every
    # plain text has a program word (an assignment-only, redirect-only, grouped or negated text is not plain: probed over 12
    # such texts, all plain=False), so `call` is never None there and `True and ...` runs the same lines.
    # R32-B16: the `call.sub is None` operand dropped (a `!` alias gets no context gate again: the 5fct hole).
    'R32-B16': ('gates/hooks/pre_bash.py', '(call.sub is None or call.sub == "commit"):', '(call.sub == "commit"):'),
    # R32-B17: the `call.sub is None` operand forced True (every call is gated: log, show, config and the other subcommands too).
    'R32-B17': ('gates/hooks/pre_bash.py', '(call.sub is None or call.sub == "commit"):', '(True or call.sub == "commit"):'),
    # R32-B18: the `call.sub == "commit"` operand dropped (a commit and `ci` get no context gate).
    'R32-B18': ('gates/hooks/pre_bash.py', '(call.sub is None or call.sub == "commit"):', '(call.sub is None):'),
    # Dropped as equivalent: `call.sub == "commit"` forced True behaves as B17 (every call is gated), `call.sub is None` forced
    # False behaves as B16, `call.sub == "commit"` forced False behaves as B18; each is the same text change as the id it equals.
}
KILL = {
    'R32-C1': ('tests.test_gate_context',),
    'R32-C2': ('tests.test_gate_context',),
    'R32-C3': ('tests.test_gate_context',),
    'R32-C4': ('tests.test_gate_context',),
    'R32-C5': ('tests.test_gate_context',),
    'R32-A1': ('tests.test_hook_context_gate',),
    'R32-A2': ('tests.test_hook_context_gate',),
    'R32-A3': ('tests.test_hook_context_gate',),
    'R32-A4': ('tests.test_hook_context_gate',),
    'R32-A5': ('tests.test_hook_context_gate',),
    'R32-A6': ('tests.test_hook_context_gate',),
    'R32-A7': ('tests.test_hook_context_gate',),
    'R32-A8': ('tests.test_hook_context_gate',),
    'R32-A9': ('tests.test_hook_context_gate',),
    'R32-A10': ('tests.test_hook_context_gate',),
    'R32-A11': ('tests.test_hook_context_gate',),
    'R32-A12': ('tests.test_hook_context_gate',),
    'R32-A13': ('tests.test_hook_context_gate',),
    'R32-A14': ('tests.test_hook_context_gate',),
    'R32-A15': ('tests.test_hook_context_gate',),
    'R32-A16': ('tests.test_hook_context_gate',),
    'R32-A17': ('tests.test_hook_context_gate',),
    'R32-A18': ('tests.test_hook_context_gate',),
    'R32-A19': ('tests.test_hook_context_gate',),
    'R32-A20': ('tests.test_hook_context_gate',),
    'R32-A21': ('tests.test_hook_context_gate',),
    'R32-A22': ('tests.test_hook_context_gate',),
    'R32-A23': ('tests.test_hook_context_gate',),
    'R32-B1': ('tests.test_hook_context_gate',),
    'R32-B2': ('tests.test_hook_context_gate',),
    'R32-B3': ('tests.test_hook_context_gate',),
    'R32-B4': ('tests.test_hook_context_gate',),
    'R32-B5': ('tests.test_hook_context_gate',),
    'R32-B6': ('tests.test_hook_context_gate',),
    'R32-B7': ('tests.test_hook_context_gate',),
    'R32-B8': ('tests.test_hook_context_gate',),
    'R32-B9': ('tests.test_hook_context_gate',),
    'R32-B10': ('tests.test_hook_context_gate',),
    'R32-B11': ('tests.test_hook_context_gate',),
    'R32-B12': ('tests.test_hook_context_gate',),
    'R32-B13': ('tests.test_hook_context_gate',),
    'R32-B14': ('tests.test_hook_context_gate',),
    'R32-B16': ('tests.test_hook_context_gate',),
    'R32-B17': ('tests.test_hook_context_gate',),
    'R32-B18': ('tests.test_hook_context_gate',),
    'R32-A24': ('tests.test_hook_context_gate',),
    'R32-A25': ('tests.test_hook_context_gate',),
    'R32-F1': ('tests.test_gate_context',),
    'R32-F2': ('tests.test_gate_context',),
    'R32-F3': ('tests.test_gate_context',),
    'R32-F4': ('tests.test_gate_context',),
    'R32-F5': ('tests.test_gate_context',),
    'R32-F6': ('tests.test_gate_context',),
}
GUARD = (
    'R32-C1', 'R32-C2', 'R32-C3', 'R32-C4',
    'R32-A1', 'R32-A2', 'R32-A3', 'R32-A4', 'R32-A5', 'R32-A6', 'R32-A7', 'R32-A8', 'R32-A9', 'R32-A10',
    'R32-A15', 'R32-A16', 'R32-A17', 'R32-A18', 'R32-A19', 'R32-A20', 'R32-A21', 'R32-A22',
    'R32-B1', 'R32-B2', 'R32-B3', 'R32-B4', 'R32-B5', 'R32-B6', 'R32-B7', 'R32-B8', 'R32-B11', 'R32-B12', 'R32-B13', 'R32-B14',
    'R32-B16', 'R32-B17', 'R32-B18',
    'R32-A24', 'R32-A25', 'R32-F1', 'R32-F2', 'R32-F3', 'R32-F4', 'R32-F5', 'R32-F6',
)
