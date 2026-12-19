# Mutant table of finding F-20261216-i7zq (the context gate regenerates the generated files before use; hooks stream, task
# hk30-i7zq) in the CI3 format (the retired CI mutation runner; stream-common :73). gates/hooks/pre_agent.py `context_gate` runs
# index.regenerate at the target root before the gate and turns an exception of it into one `FAIL context.index: <reason>` line.
# Every id of the finding's rounds 0 to 2 was proven (mutations/hk30-i7zq.md, mutations/hk30-i7zq-r1.md) and is dropped below
# (stream-common :118, :121); the planted bugs of gates/tools/index.py (I7ZQ-11 to I7ZQ-19) ran from a local table only, as
# gates/tools/index.py is not a target path of the retired mutation workflow.
M = {}
KILL = {}
GUARD = ()
# dropped I7ZQ-1: proven 3c642407, KILLED on both interpreters (mutations/hk30-i7zq.md); owner Q-CB-D1 (a), line 118
# dropped I7ZQ-2: proven 3c642407, KILLED on both interpreters (mutations/hk30-i7zq.md); owner Q-CB-D1 (a), line 118
# dropped I7ZQ-3: proven 76deba80, KILLED on both interpreters (mutations/hk30-i7zq-r1.md, /private/tmp/claude-501/hk32tcm.COp2NI/I7ZQ-3.out); owner Q-CB-D1 (a), lines 118 and 121
# dropped I7ZQ-4: proven 76deba80, KILLED on both interpreters (mutations/hk30-i7zq-r1.md, /private/tmp/claude-501/hk32tcm.COp2NI/I7ZQ-4.out); owner Q-CB-D1 (a), lines 118 and 121
# dropped I7ZQ-5: proven 76deba80, KILLED on both interpreters (mutations/hk30-i7zq-r1.md, /private/tmp/claude-501/hk32tcm.COp2NI/I7ZQ-5.out); owner Q-CB-D1 (a), lines 118 and 121
# dropped I7ZQ-6: proven 76deba80, KILLED on both interpreters (mutations/hk30-i7zq-r1.md, /private/tmp/claude-501/hk32tcm.COp2NI/I7ZQ-6.out); owner Q-CB-D1 (a), lines 118 and 121
# dropped I7ZQ-7: proven 76deba80, KILLED on both interpreters (mutations/hk30-i7zq-r1.md, /private/tmp/claude-501/hk32tcm.COp2NI/I7ZQ-7.out); owner Q-CB-D1 (a), lines 118 and 121
# dropped I7ZQ-8: proven 76deba80, KILLED on both interpreters (mutations/hk30-i7zq-r1.md, /private/tmp/claude-501/hk32tcm.COp2NI/I7ZQ-8.out); owner Q-CB-D1 (a), lines 118 and 121
# dropped I7ZQ-9: proven 76deba80, KILLED on both interpreters (mutations/hk30-i7zq-r1.md, /private/tmp/claude-501/hk32tcm.COp2NI/I7ZQ-9.out); owner Q-CB-D1 (a), lines 118 and 121
# dropped I7ZQ-10: proven 76deba80, KILLED on both interpreters (mutations/hk30-i7zq-r1.md, /private/tmp/claude-501/hk32tcm.COp2NI/I7ZQ-10.out); owner Q-CB-D1 (a), lines 118 and 121
# dropped I7ZQ-20: proven 76deba80, KILLED on both interpreters (mutations/hk30-i7zq-r1.md, /private/tmp/claude-501/hk32tcm.COp2NI/I7ZQ-20.out); owner Q-CB-D1 (a), lines 118 and 121
