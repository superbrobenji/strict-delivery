# Task 3b.2 fix round 5 (review 5 half f4: R5f-1 to R5f-3; a test-only round, no production line changed), CI3 format
# (tests/ci_mutants.py on main). One production mutant per new pin: M5-1 for row F5-1 (R5f-1,
# tests.test_bashpolicy.EnvOperandsThenOptionGeneratedTest), M5-2 for row F5-2 (R5f-2,
# tests.test_hook_bash.EnvOperandThenOptionHookTest.test_allowed_names_judged_as_git). Row F5-3 (R5f-3) is a test-module
# assertion: its strength is shown on a scratch copy of the test module (transcript 3b.2-fix5.txt), not by a mutant here.

M = {
    'M5-1': ('gates/lib/bashpolicy.py', '        if word == "-i":\n', '        if word == "-i" and len(operands) < 2:\n'),
    'M5-2': ('gates/hooks/pre_bash.py', '        lines = [ln for ln in call.lines if not ln.startswith("FAIL hook.bash.not-git")] if call is not None else []\n', '        lines = [ln for ln in call.lines if not ln.startswith(("FAIL hook.bash.not-git", "FAIL hook.bash.target: GIT", "FAIL hook.bash.index"))] if call is not None else []\n'),
}
KILL = {
    'M5-1': ('tests.test_bashpolicy',),
    'M5-2': ('tests.test_hook_bash',),
}
GUARD = (
    'M5-1',
    'M5-2',
)
# V2-65 trim (hk12-trim, owner cuts 1, 2, 4 and 5 and the planted-bug drops list): 2 ids before, 2 kept, 0 dropped, 2 on a guard condition (GUARD)
