# Task R3.2 (gate_context in PreToolUse Agent and in the gated commit), CI3 format (tests/ci_mutants.py on main).
# Built to stream-common :84-92 and :100 (owner 2026-12-10): an id only on a condition or guard this change adds or changes
# (boundary variants for a comparison, one id for a single-operand guard) plus one id per distinct message; no id on a call,
# argument or constant that is not a condition (the argument list passed to gate_context.check, --root and --role values,
# dict(ctx, kinds={}), the Outcome fields). GUARD lists the guard ids; the message ids run in the sampled 25 % and at the
# stream-end full run. No id on a test-module line.

M = {
    # ---- gates/gate_context.py: the no-kind call (D-R32-K, Q-RS18-1 (A))
    # dropped R32-C1: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped R32-C3: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped R32-C4: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped R32-C5: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # ---- gates/hooks/pre_agent.py
    'R32-A2': ('gates/hooks/pre_agent.py', '    if type(ctx) is not HookContext:', '    if False:'),
    'R32-A3': ('gates/hooks/pre_agent.py', '    if role in dispatch.ROLES:', '    if role is not None:'),
    'R32-A6': ('gates/hooks/pre_agent.py', '    if not fails:\n        return [], []', '    if False:\n        return [], []'),
    'R32-A7': ('gates/hooks/pre_agent.py', '    except ValueError as e:\n        return ["FAIL hook.agent.context:', '    except KeyError as e:\n        return ["FAIL hook.agent.context:'),
    'R32-A8': ('gates/hooks/pre_agent.py', 'result.render(False).split("\\n") if ln.startswith("FAIL ")]', 'result.render(False).split("\\n") if True]'),
    # fix round 1, part A (F-20261210-ds5v: the message at :237 and the :264 variant; F-20261210-itej: context_gate's exact types)
    'R32-A20': ('gates/hooks/pre_agent.py', '    shellscan._check_str(session_id, "context_gate: session_id")', '    pass'),
    'R32-A21': ('gates/hooks/pre_agent.py', '    if role is not None:\n        shellscan._check_str(role,', '    if False:\n        shellscan._check_str(role,'),
    'R32-A22': ('gates/hooks/pre_agent.py', '    if role is not None:\n        shellscan._check_str(role,', '    if True:\n        shellscan._check_str(role,'),
    # fix round 1 of the batch final review (F-20261213-7fef: the receipts root and config of the hook that recorded the reads).
    # One id per new guard condition (refusal conditions of exact types and the named refusal of an unusable receipts config);
    # the call that passes the receipts root and config (the fix itself) has its red-on-parent transcript (stream-common :89.5)
    # and no id (:100).
    'R32-A24': ('gates/hooks/pre_agent.py', '    shellscan._check_str(receipts_root, "context_gate: receipts_root")', '    pass'),
    'R32-A25': ('gates/hooks/pre_agent.py', '    if receipts_cfg is not None and type(receipts_cfg) is not dict:', '    if False:'),
    # dropped R32-F1: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped R32-F2: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped R32-F3: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped R32-F4: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped R32-F6: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # ---- gates/hooks/pre_bash.py
    'R32-B1': ('gates/hooks/pre_bash.py', '    if pol.cfg is None:\n        return []', '    if False:\n        return []'),
    # B2 re-pointed (fix round 1, F-20261210-xpds): the record is read from the commit refusals' state access, `access()[2]`, no longer a second `_state_access(ctx)()` call
    # dropped R32-B4: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped R32-B6: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped R32-B8: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # fix round 1, Bash side (F-20261210-82nd, -xpds): the commit classifier of the context gate and the one-entry state access.
    # No id on the `call is not None` operand of B11's condition (recorded as R32-B15 in the round 2 comment below).
    # Fix round 2 (F-20261211-5fct) re-points B11 and B12 to the condition `call is not None and (call.sub is None or call.sub ==
    # "commit")`: B11 drops the whole subcommand test (every plain git text holding the word is gated again, as at 07d5fa3);
    # B12 swaps `==` for `!=` on the operand that resolves to commit.
    # dropped R32-B14: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # Fix round 2 (F-20261211-5fct), one id per operand of the new guard `call is not None and (call.sub is None or call.sub ==
    # "commit")` (boundary variants only, stream-common :84-:90):
    # R32-B15 (`call is not None` forced True) is dropped as equivalent: a text that reaches the plain branch is plain, and every
    # plain text has a program word (an assignment-only, redirect-only, grouped or negated text is not plain: probed over 12
    # such texts, all plain=False), so `call` is never None there and `True and ...` runs the same lines.
    # R32-B16: the `call.sub is None` operand dropped (a `!` alias gets no context gate again: the 5fct hole).
    # dropped R32-B17: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # R32-B18: the `call.sub == "commit"` operand dropped (a commit and `ci` get no context gate).
    # Dropped as equivalent: `call.sub == "commit"` forced True behaves as the dropped B17 (every call is gated), `call.sub is None` forced
    # False behaves as B16, `call.sub == "commit"` forced False behaves as B18; each is the same text change as the id it equals.
}
KILL = {
    'R32-A2': ('tests.test_hook_context_gate',),
    'R32-A3': ('tests.test_hook_context_gate',),
    'R32-A6': ('tests.test_hook_context_gate',),
    'R32-A7': ('tests.test_hook_context_gate',),
    'R32-A8': ('tests.test_hook_context_gate',),
    'R32-A20': ('tests.test_hook_context_gate',),
    'R32-A21': ('tests.test_hook_context_gate',),
    'R32-A22': ('tests.test_hook_context_gate',),
    'R32-B1': ('tests.test_hook_context_gate',),
    'R32-A24': ('tests.test_hook_context_gate',),
    'R32-A25': ('tests.test_hook_context_gate',),
}
GUARD = (
    'R32-A2', 'R32-A3', 'R32-A6', 'R32-A7', 'R32-A8',
    'R32-A20', 'R32-A21', 'R32-A22',
    'R32-B1',
    'R32-A24', 'R32-A25',
)
# dropped R32-A14: proven e8a238e6, owner 3b / V2-64
# dropped R32-A18: proven e8a238e6, owner 3b / V2-64
# dropped R32-A23: proven e8a238e6, owner 3b / V2-64
# dropped R32-A4: proven e8a238e6, owner 3b / V2-64
# dropped R32-A5: proven e8a238e6, owner 3b / V2-64
# dropped R32-A9: proven e8a238e6, owner 3b / V2-64
# dropped R32-B2: proven e8a238e6, owner 3b / V2-64
# dropped R32-B7: proven e8a238e6, owner 3b / V2-64
# dropped R32-B9: proven e8a238e6, owner 3b / V2-64
# dropped R32-C2: proven e8a238e6, owner 3b / V2-64
# dropped R32-F5: proven e8a238e6, owner 3b / V2-64
# dropped: proven f769e1f18a8675a44ec06410095f8594b7bf1f2d tests=tests.test_hook_context_gate.Misc.test_agent_handle_ctx_exact_type
# dropped: proven f769e1f18a8675a44ec06410095f8594b7bf1f2d tests=tests.test_hook_context_gate.AgentReview1.test_lock_exit_failure_drops_in_force_lines,tests.test_hook_context_gate.Misc.test_warnings_survive_a_failed_session_write
# dropped: proven f769e1f18a8675a44ec06410095f8594b7bf1f2d tests=tests.test_hook_context_gate.MatrixG1.test_context_matrix_g1,tests.test_hook_context_gate.Misc.test_store_down_still_gates_context,tests.test_hook_context_gate.PathG4.test_context_path_matrix_g4,tests.test_hook_context_gate.PathG4.test_context_unicode_name,tests.test_hook_context_gate.PathG4.test_outside_unread_read_fails,tests.test_hook_context_gate.PlanSteps.test_strict_missing_read_refuses_dispatch,tests.test_hook_context_gate.RaisingG2.test_context_raising_g2,tests.test_hook_context_gate.RaisingG2.test_context_session_digits
# dropped: proven f769e1f18a8675a44ec06410095f8594b7bf1f2d tests=tests.test_hook_context_gate.RaisingG2.test_context_raising_g2
# dropped: proven f769e1f18a8675a44ec06410095f8594b7bf1f2d tests=tests.test_hook_context_gate.AgentReview1.test_lock_exit_failure_drops_in_force_lines,tests.test_hook_context_gate.MatrixG1.test_context_matrix_g1,tests.test_hook_context_gate.Misc.test_light_context_warns_without_dispatch_gate,tests.test_hook_context_gate.Misc.test_warnings_survive_a_failed_session_write,tests.test_hook_context_gate.PathG4.test_context_path_matrix_g4,tests.test_hook_context_gate.PathG4.test_context_paths_overlap,tests.test_hook_context_gate.PathG4.test_outside_unread_read_fails,tests.test_hook_context_gate.PlanSteps.test_standard_missing_read_warns
# dropped: proven f769e1f18a8675a44ec06410095f8594b7bf1f2d tests=tests.test_hook_context_gate.AgentReview1.test_lock_exit_failure_drops_in_force_lines
# dropped: proven f769e1f18a8675a44ec06410095f8594b7bf1f2d tests=tests.test_hook_context_gate.AgentReview1.test_context_gate_cfg_exact
# dropped: proven f769e1f18a8675a44ec06410095f8594b7bf1f2d tests=tests.test_hook_context_gate.AgentReview1.test_context_gate_cfg_exact
# dropped: proven f769e1f18a8675a44ec06410095f8594b7bf1f2d tests=tests.test_hook_context_gate.AgentReview1.test_context_gate_root_exact
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_hook_context_gate.RaisingG2.test_context_raising_g2
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_hook_context_gate.RoleG3.test_commit_classification_f1a,tests.test_hook_context_gate.RoleG3.test_commit_unresolvable_subcommand_f1b,tests.test_hook_context_gate.RoleG3.test_commit_word_without_commit_is_not_gated_through_the_hook
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_hook_context_gate.MatrixG1.test_context_matrix_g1,tests.test_hook_context_gate.Misc.test_commit_record_lost_between_state_accesses,tests.test_hook_context_gate.Misc.test_commit_store_entered_once,tests.test_hook_context_gate.PathG4.test_context_path_matrix_g4,tests.test_hook_context_gate.PathG4.test_context_paths_overlap,tests.test_hook_context_gate.PathG4.test_context_unicode_name,tests.test_hook_context_gate.PathG4.test_outside_unread_read_fails,tests.test_hook_context_gate.PlanSteps.test_strict_missing_read_refuses_commit
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_hook_context_gate.Misc.test_commit_store_entered_once,tests.test_hook_context_gate.Misc.test_every_policy_of_a_call_shares_one_store_entry
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_hook_context_gate.RoleG3.test_commit_unresolvable_subcommand_f1b,tests.test_hook_context_gate.RoleG3.test_commit_wrapper_texts_f1b
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_hook_context_gate.MatrixG1.test_context_matrix_g1,tests.test_hook_context_gate.Misc.test_commit_record_lost_between_state_accesses,tests.test_hook_context_gate.Misc.test_commit_store_entered_once,tests.test_hook_context_gate.PathG4.test_context_path_matrix_g4,tests.test_hook_context_gate.PathG4.test_context_paths_overlap,tests.test_hook_context_gate.PathG4.test_context_unicode_name,tests.test_hook_context_gate.PathG4.test_outside_unread_read_fails,tests.test_hook_context_gate.PlanSteps.test_strict_missing_read_refuses_commit
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_hook_context_gate.RootG5.test_non_plain_commit_role_is_the_dispatch_records
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_hook_context_gate.MatrixG1.test_context_matrix_g1,tests.test_hook_context_gate.Misc.test_commit_record_lost_between_state_accesses,tests.test_hook_context_gate.PathG4.test_context_path_matrix_g4,tests.test_hook_context_gate.PlanSteps.test_strict_missing_read_refuses_commit,tests.test_hook_context_gate.ReceiptsRootF7fef.test_receipts_root_product_f7fef,tests.test_hook_context_gate.ReceiptsRootF7fef.test_session_key_forms_h5,tests.test_hook_context_gate.ReceiptsRootF7fef.test_two_configs_differ_h3,tests.test_hook_context_gate.RoleG3.test_commit_unresolvable_subcommand_f1b
