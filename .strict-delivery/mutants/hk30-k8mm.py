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
# Fix round 1 ids (hk31-kfix, F-20261216-s6ch, 3msz), one per changed condition; run locally in one par_mutants call, recorded in mutations/hk30-k8mm-r1.md, dropped there when KILLED.

M = {
    # _keeps_run_open (R8)
    'hk30-k8mm.K20': ('gates/lib/bashpolicy.py', 'if all(ch in _PLAIN_NAME for ch in unit.rstrip(";|&")):', 'if all(ch not in _PLAIN_NAME for ch in unit.rstrip(";|&")):'),   # R8: a plain name (with trailing ; | &) holds no construct
    'hk30-k8mm.K21': ('gates/lib/bashpolicy.py', 'return not (unit[0] == "-" and equals and', 'return not (unit[0] != "-" and equals and'),   # R8: an option with = and a plain value holds no construct
    # _c_step
    'hk30-k8mm.K22': ('gates/lib/bashpolicy.py', 'if (awaiting or opened) and _keeps_run_open(unit):', 'if (awaiting or opened) and not _keeps_run_open(unit):'),   # R8: a construct in a run keeps it open to the end
    'hk30-k8mm.K23': ('gates/lib/bashpolicy.py', 'unit[:2] in ("$\'", \'$"\')', 'unit[:2] not in ("$\'", \'$"\')'),   # R9: a $ before a quote is dropped
    'hk30-k8mm.K24': ('gates/lib/bashpolicy.py', 'first_c = _runs(norm)[:1] in (["-c"], ["--config-env"])', 'first_c = _runs(norm)[:1] not in (["-c"], ["--config-env"])'),   # R5, R10: -c or --config-env as the first token
    'hk30-k8mm.K25': ('gates/lib/bashpolicy.py', 'if norm[:1] == "-":', 'if norm[:1] != "-":'),   # R9: a word that starts with - once quotes are dropped is an option
    'hk30-k8mm.K26': ('gates/lib/bashpolicy.py', 'if norm not in _OK_OPTIONS and "=" not in norm:', 'if norm in _OK_OPTIONS and "=" not in norm:'),   # R4, F3: an option outside _OK_OPTIONS with no = consumes the next word
}

KILL = {
    'hk30-k8mm.K20': ("tests.test_bashpolicy",),
    'hk30-k8mm.K21': ("tests.test_bashpolicy",),
    'hk30-k8mm.K22': ("tests.test_bashpolicy",),
    'hk30-k8mm.K23': ("tests.test_bashpolicy",),
    'hk30-k8mm.K24': ("tests.test_bashpolicy",),
    'hk30-k8mm.K25': ("tests.test_bashpolicy",),
    'hk30-k8mm.K26': ("tests.test_bashpolicy",),
}

GUARD = ('hk30-k8mm.K20', 'hk30-k8mm.K21', 'hk30-k8mm.K22', 'hk30-k8mm.K23', 'hk30-k8mm.K24', 'hk30-k8mm.K25', 'hk30-k8mm.K26')
