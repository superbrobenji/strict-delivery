# R2.2 mutant table (Task R2.2: Rq-5-1 the `index` and `drift` registry rows, Rq-5-3 `index` in the standard and strict
# profiles). CI table format: exactly the literal assignments M, KILL and GUARD (the retired CI mutation runner _literal_assignments).
# Stream-common :84-90 and :92 (owner delegation, controller 13): the task adds only registry lines, which are no guard
# condition (no refusal, permission, path or safety check). Under stream-common line 100 (owner 2026-12-10, "cut them") a
# call, constant or argument that is neither a condition nor a guard statement carries no planted bug of its own, so every
# id of this table is dropped and the table holds none (residual controller 21; the tests that pin these lines stay, and
# their strength is shown by red-on-parent, stream-common :74). No id sits on a test-module line (owner Q-RS9-1).
# dropped r22-gates-drift-module: GATES["drift"] module name, a registry constant, not a condition (:84.1, line 100)
# dropped r22-gates-index-module: GATES["index"] module name, a registry constant, not a condition (:84.1, line 100)
# dropped r22-commands-drift-removed: the COMMANDS["drift"] dict entry, a registry constant, not a condition (:84.1, line 100)
# dropped r22-drift-args-forwarded: the argument passed to drift_cli.main, a call argument, not a condition (:84.1, line 100)
# dropped r22-standard-index-removed: a member of the standard PROFILE_GATES tuple, a constant, not a condition (:84.1, line 100)
# dropped r22-strict-index-removed: a member of the strict PROFILE_GATES tuple, a constant, not a condition (:84.1, line 100)
M = {
}
KILL = {
}
GUARD = ()
