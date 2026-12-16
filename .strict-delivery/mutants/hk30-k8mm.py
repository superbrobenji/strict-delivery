# Task hk30-k8mm (F-20261216-k8mm; owner answer Q-PLG-FIX (a) 2026-12-16; plan :3335), CI table of the planted bugs of the changed lines of
# gates/lib/bashpolicy.py: c_option_in_text, its helpers _c_step and _keeps_run_open (git's global -c and --config-env read only before the
# subcommand; fix round 1, F-20261216-s6ch: a construct keeps the run open, R8-R10). Rules (stream-common lines 84-90, 100, 118, 121): one
# hand-picked id per changed condition; comparisons by their boundary swap only (84.2: ==/!=, in/not in, is/is not); no id for a statement
# that is no condition. KILL: the module that holds the killing test (tests.test_bashpolicy, class GlobalCRuleTest). GUARD lists the ids:
# every condition here decides whether a text is refused with the -c line. Planted bugs run only locally (line 121).
# dropped hk30-k8mm.K1: proven 9750ac9c, KILLED on both interpreters (mutations/hk30-k8mm.md, mut1.out; confirmed by ch/hk31-ra.md); owner Q-CB-D1 (a), lines 118 and 121 (not a boundary swap: F-20261216-9mfs)
# dropped hk30-k8mm.K2: proven 9750ac9c, KILLED on both interpreters (mutations/hk30-k8mm.md, mut1.out; confirmed by ch/hk31-ra.md); owner Q-CB-D1 (a), lines 118 and 121 (not a boundary swap: F-20261216-9mfs)
# dropped hk30-k8mm.K3: proven 9750ac9c, KILLED on both interpreters (mutations/hk30-k8mm.md, mut1.out; confirmed by ch/hk31-ra.md); owner Q-CB-D1 (a), lines 118 and 121 (not a boundary swap: F-20261216-9mfs)
# dropped hk30-k8mm.K4: proven 9750ac9c, KILLED on both interpreters (mutations/hk30-k8mm.md, mut1.out; confirmed by ch/hk31-ra.md); owner Q-CB-D1 (a), lines 118 and 121
# dropped hk30-k8mm.K5: proven 9750ac9c, KILLED on both interpreters (mutations/hk30-k8mm.md, mut1.out; confirmed by ch/hk31-ra.md); owner Q-CB-D1 (a), lines 118 and 121 (not a boundary swap: F-20261216-9mfs)
# dropped hk30-k8mm.K6: proven 9750ac9c, KILLED on both interpreters (mutations/hk30-k8mm.md, mut1.out; confirmed by ch/hk31-ra.md); owner Q-CB-D1 (a), lines 118 and 121
# dropped hk30-k8mm.K7: proven 9750ac9c, KILLED on both interpreters (mutations/hk30-k8mm.md, mut1.out; confirmed by ch/hk31-ra.md); owner Q-CB-D1 (a), lines 118 and 121 (not a boundary swap: F-20261216-9mfs)
# dropped hk30-k8mm.K8: proven 9750ac9c, KILLED on both interpreters (mutations/hk30-k8mm.md, mut1.out; confirmed by ch/hk31-ra.md); owner Q-CB-D1 (a), lines 118 and 121 (not a boundary swap: F-20261216-9mfs)
# dropped hk30-k8mm.K9: proven 9750ac9c, KILLED on both interpreters (mutations/hk30-k8mm.md, mut1.out; confirmed by ch/hk31-ra.md); owner Q-CB-D1 (a), lines 118 and 121
# dropped hk30-k8mm.K10: proven 9750ac9c, KILLED on both interpreters (mutations/hk30-k8mm.md, mut1.out; confirmed by ch/hk31-ra.md); owner Q-CB-D1 (a), lines 118 and 121
# dropped hk30-k8mm.K11: proven 9750ac9c, KILLED on both interpreters (mutations/hk30-k8mm.md, mut1.out; confirmed by ch/hk31-ra.md); owner Q-CB-D1 (a), lines 118 and 121
# dropped hk30-k8mm.K12: proven 9750ac9c, KILLED on both interpreters (mutations/hk30-k8mm.md, mut1.out; confirmed by ch/hk31-ra.md); owner Q-CB-D1 (a), lines 118 and 121
# dropped hk30-k8mm.K13: proven 9750ac9c, KILLED on both interpreters (mutations/hk30-k8mm.md, mut1.out; confirmed by ch/hk31-ra.md); owner Q-CB-D1 (a), lines 118 and 121 (not a boundary swap: F-20261216-9mfs)
# dropped hk30-k8mm.K14: proven 9750ac9c, KILLED on both interpreters (mutations/hk30-k8mm.md, mut1.out; confirmed by ch/hk31-ra.md); owner Q-CB-D1 (a), lines 118 and 121 (not a boundary swap: F-20261216-9mfs)
# dropped hk30-k8mm.K15: proven 9750ac9c, KILLED on both interpreters (mutations/hk30-k8mm.md, mut1.out; confirmed by ch/hk31-ra.md); owner Q-CB-D1 (a), lines 118 and 121 (not a boundary swap: F-20261216-9mfs)
# dropped hk30-k8mm.K16: proven 9750ac9c, KILLED on both interpreters (mutations/hk30-k8mm.md, mut1.out; confirmed by ch/hk31-ra.md); owner Q-CB-D1 (a), lines 118 and 121
# dropped hk30-k8mm.K17: proven 9750ac9c, KILLED on both interpreters (mutations/hk30-k8mm.md, mut1.out; confirmed by ch/hk31-ra.md); owner Q-CB-D1 (a), lines 118 and 121 (not a boundary swap: F-20261216-9mfs)
# dropped hk30-k8mm.K18: proven 9750ac9c, KILLED on both interpreters (mutations/hk30-k8mm.md, mut1.out; confirmed by ch/hk31-ra.md); owner Q-CB-D1 (a), lines 118 and 121
# dropped hk30-k8mm.K19: proven 9750ac9c, KILLED on both interpreters (mutations/hk30-k8mm.md, mut1.out; confirmed by ch/hk31-ra.md); owner Q-CB-D1 (a), lines 118 and 121
# dropped K5b (n > first_git -> n >= first_git): equivalent: at n == first_git the state own_awaiting, own_opened is (False, False), and _c_step then returns (False, False, False, False) whatever the token, so the step changes nothing
# dropped (F-20261216-3msz) the `unit == "-C"` and `unit in _VALUE_OPTIONS` operands of the value-option condition: dead (equivalent mutants), removed from _c_step: -C and every member of _VALUE_OPTIONS are outside _OK_OPTIONS and hold no `=`
# dropped hk30-k8mm.K20: proven 088f2206, KILLED on both interpreters (mutations/hk30-k8mm-r1.md, mut1.out); lines 118 and 121
# dropped hk30-k8mm.K21: proven 088f2206, KILLED on both interpreters (mutations/hk30-k8mm-r1.md, mut1.out); lines 118 and 121
# dropped hk30-k8mm.K22: proven 088f2206, KILLED on both interpreters (mutations/hk30-k8mm-r1.md, mut1.out); lines 118 and 121
# dropped hk30-k8mm.K23: proven 088f2206, KILLED on both interpreters (mutations/hk30-k8mm-r1.md, mut1.out); lines 118 and 121
# dropped hk30-k8mm.K24: proven 088f2206, KILLED on both interpreters (mutations/hk30-k8mm-r1.md, mut1.out); lines 118 and 121
# dropped hk30-k8mm.K25: proven 088f2206, KILLED on both interpreters (mutations/hk30-k8mm-r1.md, mut1.out); lines 118 and 121
# dropped hk30-k8mm.K26: proven 088f2206, KILLED on both interpreters (mutations/hk30-k8mm-r1.md, mut1.out); lines 118 and 121

# Fix round 1b ids (hk32 implementer K1B, F-20261216-s6ch's side effect: `/` opens no construct), one per changed condition of _keeps_run_open; run locally in
# one par_mutants call, recorded in mutations/hk30-k8mm-r1b.md, dropped there when KILLED.
# Fix round 2 ids (hk32 implementer KR2, F-20261216-5w6c: git's global options as a closed grammar, R11): K30 the no-value test, K31 the value test, K32 the
# unknown -> loose branch; K33 and K34 the two lines that carry an unknown option of a git word's own tokens (found by the first green run); the same call and transcript.

M = {
    # _keeps_run_open (R8, round 1b): the plain-word set with `/` put back to the old plain-name set
    'hk30-k8mm.K28': ('gates/lib/bashpolicy.py', 'if all(ch in _PLAIN_WORD for ch in unit.rstrip(";|&")):', 'if all(ch in _PLAIN_NAME for ch in unit.rstrip(";|&")):'),   # a bare path is no construct
    'hk30-k8mm.K29': ('gates/lib/bashpolicy.py', 'all(ch in _PLAIN_WORD for ch in name + value))', 'all(ch in _PLAIN_NAME for ch in name + value))'),   # an option with = and a path value is no construct
    # _c_step (R11, round 2, F-20261216-5w6c): git's global options as three kinds; one id per changed condition
    'hk30-k8mm.K30': ('gates/lib/bashpolicy.py', 'elif norm in _NO_VALUE_OPTIONS or (equals and name in _EQUALS_OPTIONS):', 'elif norm not in _NO_VALUE_OPTIONS or (equals and name in _EQUALS_OPTIONS):'),   # the no-value test
    'hk30-k8mm.K31': ('gates/lib/bashpolicy.py', 'if not equals and norm in _SEPARATE_VALUE_OPTIONS:', 'if not equals and norm not in _SEPARATE_VALUE_OPTIONS:'),   # the value test
    'hk30-k8mm.K32': ('gates/lib/bashpolicy.py', 'loose = True   # R11: an option this reader does not know', 'now_opened = True   # R11: an option this reader does not know'),   # unknown -> loose: the old reading (consumes nothing)
    # c_option_in_text (R11 in the tokens of a git word, found by the first green run of Task 1c's tests: `GIT,--frob,log,-c,3`)
    'hk30-k8mm.K33': ('gates/lib/bashpolicy.py', 'loose = loose or own_loose   # R11', 'loose = loose   # R11'),   # the word's unknown option does not reach the later words
    'hk30-k8mm.K34': ('gates/lib/bashpolicy.py', 'own_opened, own_loose = _c_step(gtoks[n], own_awaiting, own_opened, own_loose)', 'own_opened, own_loose = _c_step(gtoks[n], own_awaiting, own_opened, False)'),   # the word's own tokens forget the unknown option
}

KILL = {
    'hk30-k8mm.K28': ("tests.test_bashpolicy",),
    'hk30-k8mm.K29': ("tests.test_bashpolicy",),
    'hk30-k8mm.K30': ("tests.test_bashpolicy",),
    'hk30-k8mm.K31': ("tests.test_bashpolicy",),
    'hk30-k8mm.K32': ("tests.test_bashpolicy",),
    'hk30-k8mm.K33': ("tests.test_bashpolicy",),
    'hk30-k8mm.K34': ("tests.test_bashpolicy",),
}

GUARD = ('hk30-k8mm.K28', 'hk30-k8mm.K29', 'hk30-k8mm.K30', 'hk30-k8mm.K31', 'hk30-k8mm.K32', 'hk30-k8mm.K33', 'hk30-k8mm.K34')
