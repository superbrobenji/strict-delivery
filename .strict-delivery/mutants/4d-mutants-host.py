# Mutant table of Task 4d-mutants, host and init part (F-20261129-jgqm FR-4: conditions without a mutant id; stream-common :84, :100). One id per
# bare-expression condition (:84.1: the negation); a guard condition (here the protected-branch check of `calls` and the `_hook_overlap` caller of
# `_build`, which decide whether an action is allowed or an input refused) gets per-operand ids (the negation and each constant). Ids 4dm-ho-<line>-<n>
# are gates/lib/host.py, 4dm-in-<line>-<n> gates/tools/init.py (lines at the head that added this table). KILL names the fast module that pins the
# function through its production call path (tests/test_host_survivors.py, tests/test_init_host_step.py; stream-common :103); every id was shown red on both interpreters.
# The other conditions of jgqm (docmove.py, doctor.py) belong to other parts of Task 4d-mutants.
M = {
    # dropped 4dm-ho-234-1: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped 4dm-ho-253-1: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped 4dm-in-795-1: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
}
KILL = {
}
GUARD = ()
# dropped 4dm-ho-234-2: proven e8a238e6, owner 3b / V2-64
# dropped 4dm-ho-234-3: proven e8a238e6, owner 3b / V2-64
# dropped 4dm-ho-255-1: proven e8a238e6, owner 3b / V2-64
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_init_host_step.Conditions.test_moves_not_run_when_migrate_is_false,tests.test_init_host_step.Conditions.test_moves_run_when_planned
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_init_host_step.Conditions.test_hook_overlap_for_index_when_hooks_are_planned
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_init_host_step.Conditions.test_no_hook_overlap_when_no_hooks_are_planned
