# Mutant table of finding F-20261216-i7zq (the context gate regenerates the generated files before use; hooks stream, task
# hk30-i7zq) in the CI3 format (tests/ci_mutants.py; stream-common :73). gates/hooks/pre_agent.py `context_gate` runs
# index.regenerate at the target root before the gate and turns a GateError of it into one `FAIL context.index: <reason>` line.
# One id for the new refusal condition (the `except GateError` clause: a guard) and one for its message (stream-common :84, :100);
# a boundary swap only (:84.2): the clause names another exception class, so a GateError of the regeneration escapes the gate.
# The other lines of the change carry no id of their own: the call and the list concatenation are non-condition statements
# (:100), and the finding has a red-on-parent transcript (:84.5; mutations/hk30-i7zq.md). The refreshed older tables
# (.strict-delivery/mutants/R3.2.py names pre_agent.py's `result.render(False)...` return line, R32-A8) still apply: their old
# text occurs once in the changed file.
# Both ids were run once at 3c642407 (par_mutants, tests.test_hook_context_gate.RegenerateI7zq) and are dropped in the commit that
# records the run (stream-common :118; owner Q-CB-D1 (a): "remove the planted bug tests once the test is proven to catch them").
M = {}
KILL = {}
GUARD = ()
# dropped I7ZQ-1: proven 3c642407, KILLED on both interpreters (mutations/hk30-i7zq.md); owner Q-CB-D1 (a), line 118
# dropped I7ZQ-2: proven 3c642407, KILLED on both interpreters (mutations/hk30-i7zq.md); owner Q-CB-D1 (a), line 118
