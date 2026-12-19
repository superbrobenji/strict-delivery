# Mutant table of Task R4.1 (Rq-6-5: the small re-review reads Rules N and T and the escape-cost value) in the CI3 format
# (the retired CI mutation runner; stream-common :73). The new reasons ("rule N fired", "rule T not converging", "expected next-round
# cost not below one round") decide whether a small re-review is allowed, so the conditions this task adds are guard
# conditions (owner's fewer-planted-bugs cuts, stream-common :84-90 and :92): per-operand ids on each condition, comparisons by
# their boundary variants only (`is not` for `is`, `>=` for `>`, `<` for `<=`), one id per distinct reason message; every
# other changed line has one hand-picked id. The ids covered `_exact`, `_narrowed_ids`, `_finding_errors` and `_line_keys` of
# gates/lib/dispatch.py and gates/gate_dispatch.py. Every id this table held was dropped as proven (the `# dropped` lines below
# record each one); M and KILL are empty.
# Dropped as equivalent: `type(value)` for `value.__class__` in `_exact` (the same class for every value; no test can tell them
# apart). The order of the three reason appends is not an id: the generated cells assert the reasons as one joined list in the
# plan's order, so a swap fails them without a planted bug. Lines inside the test modules are not mutated (owner Q-RS9-1; stream-common :74): the strength of the new tests is shown by
# their red run on the parent commit (report).
# Line 100 (owner 2026-12-10, "cut them"; residual controller 21): a call, constant or argument that is neither a condition
# nor a guard statement carries no planted bug of its own.
# dropped R41-NI-7: the int() conversion of an accepted id, a value computation, not a condition (:84.1, line 100)
# dropped R41-FE-15: small_signals' plan and task arguments, call arguments, not a condition (:84.1, line 100)
# dropped R41-FE-16: small_signals' round argument, a call argument, not a condition (:84.1, line 100)
# dropped R41-FE-17: small_signals' narrowings argument, a call argument, not a condition (:84.1, line 100)
# dropped R41-FE-18: small_signals' records argument, a call argument, not a condition (:84.1, line 100)
# dropped R41-KY-7: safe_text's argument in the unknown-key message, a call argument, not a condition (:84.1, line 100)
M = {
    # dropped R41-EX-2: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped R41-EX-C1: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped R41-EX-C2: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped R41-EX-C3: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped R41-EX-C4: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped R41-EX-C7: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped R41-EX-C8: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped R41-NI-1: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped R41-NI-2: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped R41-NI-3: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped R41-NI-4: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped R41-NI-6: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped R41-NI-8: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped R41-NI-9: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped R41-FE-1: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped R41-FE-2: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped R41-FE-3: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped R41-FE-5: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped R41-FE-7: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped R41-FE-8: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped R41-FE-9: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped R41-FE-10: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped R41-FE-13: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped R41-FE-14: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped R41-GD-1: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped R41-GD-2: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped R41-GD-3: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped R41-KY-1: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped R41-KY-2: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped R41-KY-3: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped R41-KY-4: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
}
KILL = {
}
GUARD = (
)
# dropped R41-EX-1: proven e8a238e6, owner 3b / V2-64
# dropped R41-EX-3: proven e8a238e6, owner 3b / V2-64
# dropped R41-EX-C5: proven e8a238e6, owner 3b / V2-64
# dropped R41-EX-C6: proven e8a238e6, owner 3b / V2-64
# dropped R41-FE-11: proven e8a238e6, owner 3b / V2-64
# dropped R41-FE-12: proven e8a238e6, owner 3b / V2-64
# dropped R41-FE-4: proven e8a238e6, owner 3b / V2-64
# dropped R41-FE-6: proven e8a238e6, owner 3b / V2-64
# dropped R41-KY-5: proven e8a238e6, owner 3b / V2-64
# dropped R41-KY-6: proven e8a238e6, owner 3b / V2-64
# dropped R41-NI-5: proven e8a238e6, owner 3b / V2-64
