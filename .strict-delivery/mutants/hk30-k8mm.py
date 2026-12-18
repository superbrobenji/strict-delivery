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

# dropped hk30-k8mm.K28: proven 6913bc73, KILLED on both interpreters (mutations/hk30-k8mm-r1b.md, /private/tmp/claude-501/hk32kc.7ltwWx/hk30-k8mm.K28.out); owner Q-CB-D1 (a), lines 118 and 121
# dropped hk30-k8mm.K29: proven 6913bc73, KILLED on both interpreters (mutations/hk30-k8mm-r1b.md, /private/tmp/claude-501/hk32kc.7ltwWx/hk30-k8mm.K29.out); owner Q-CB-D1 (a), lines 118 and 121
# dropped hk30-k8mm.K30: proven 6913bc73, KILLED on both interpreters (mutations/hk30-k8mm-r1b.md, /private/tmp/claude-501/hk32kc.7ltwWx/hk30-k8mm.K30.out); owner Q-CB-D1 (a), lines 118 and 121
# dropped hk30-k8mm.K31: proven 6913bc73, KILLED on both interpreters (mutations/hk30-k8mm-r1b.md, /private/tmp/claude-501/hk32kc.7ltwWx/hk30-k8mm.K31.out); owner Q-CB-D1 (a), lines 118 and 121
# dropped hk30-k8mm.K32: proven 6913bc73, KILLED on both interpreters (mutations/hk30-k8mm-r1b.md, /private/tmp/claude-501/hk32kc.7ltwWx/hk30-k8mm.K32.out); owner Q-CB-D1 (a), lines 118 and 121
# dropped hk30-k8mm.K33: proven 6913bc73, KILLED on both interpreters (mutations/hk30-k8mm-r1b.md, /private/tmp/claude-501/hk32kc.7ltwWx/hk30-k8mm.K33.out); owner Q-CB-D1 (a), lines 118 and 121
# dropped hk30-k8mm.K34: proven 6913bc73, KILLED on both interpreters (mutations/hk30-k8mm-r1b.md, /private/tmp/claude-501/hk32kc.7ltwWx/hk30-k8mm.K34.out); owner Q-CB-D1 (a), lines 118 and 121

# dropped hk30-k8mm.K35: proven b05bd76c, KILLED on both interpreters (mutations/hk30-k8mm-r1d.md, /private/tmp/claude-501/hk32k3.eQUKzT/hk30-k8mm.K35.out); owner Q-CB-D1 (a), lines 118 and 121
# dropped hk30-k8mm.K36: proven 25ec3d80, KILLED on both interpreters (mutations/hk30-k8mm-r1e.md, /tmp/hk34.x1HUrt/mut-r1e/hk30-k8mm.K36.out); owner Q-CB-D1 (a), lines 118 and 121
# dropped hk30-k8mm.K37: proven 25ec3d80, KILLED on both interpreters (mutations/hk30-k8mm-r1e.md, /tmp/hk34.x1HUrt/mut-r1e/hk30-k8mm.K37.out); owner Q-CB-D1 (a), lines 118 and 121

M = {}

KILL = {}

GUARD = ()
