# Task 3b.2 fix round 5 (review 5 half f4: R5f-1 to R5f-3; a test-only round, no production line changed), CI3 format
# (the retired CI mutation runner on main). One production mutant per new pin: M5-1 for row F5-1 (R5f-1,
# tests.test_bashpolicy.EnvOperandsThenOptionGeneratedTest), M5-2 for row F5-2 (R5f-2,
# tests.test_hook_bash_rules.EnvOperandThenOptionHookTest.test_allowed_names_judged_as_git). Row F5-3 (R5f-3) is a test-module
# assertion: its strength is shown on a scratch copy of the test module (transcript 3b.2-fix5.txt), not by a mutant here.

M = {
    # dropped M5-2: :84.1 and line 100 (assignment at gates/hooks/pre_bash.py:198, not a condition or guard)
}
KILL = {
}
GUARD = (
)
# Re-pointed M5-2 (F-20261205-43fb, stream-common line 76): its old text was the dead not-git filter of pre_bash._judged, removed
# as dead code (line 77); it now mutates the line that replaced it (`lines = list(call.lines)`): the same test kills it.
# V2-65 trim (hk12-trim, owner cuts 1, 2, 4 and 5 and the planted-bug drops list): 2 ids before, 2 kept, 0 dropped, 2 on a guard condition (GUARD)
# dropped: proven 4b1fadb584a52d43d680b1f8ac8ee392f9d32ebb tests=tests.test_bashpolicy.EnvOperandsThenOptionGeneratedTest.test_anchors,tests.test_bashpolicy.EnvOperandsThenOptionGeneratedTest.test_exhaustive_counts_positions_names,tests.test_bashpolicy.EnvOperandsThenOptionGeneratedTest.test_option_after_an_operand,tests.test_bashpolicy.EnvOperandsThenOptionGeneratedTest.test_refused_later_operand,tests.test_bashpolicy.EnvOperandsThenOptionGeneratedTest.test_seeded_values
