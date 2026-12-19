# Mutant table of Task 4d-mutants, docmove part (F-20261129-jgqm FR-4: conditions without a mutant id; stream-common :84, :100). One id per
# bare-expression condition (:84.1: the negation); a guard condition (here the `if conflicts:` of `rewrites`, which decides whether the
# changes are returned or refused with the state-record conflicts) gets per-operand ids (the negation and each constant). The `if found:` of
# `_candidates` only registers a directory candidate and is no guard: one id. Ids 4dm-dm-<line>-<n> are gates/lib/docmove.py (lines at the head
# that added this table). KILL names the fast module that pins the function through its production call path (tests/test_docmove_survivors.py;
# stream-common :103); every id was shown red on both interpreters. The other conditions of jgqm (host.py, init.py, doctor.py) belong to other
# parts of Task 4d-mutants.
M = {
    # dropped 4dm-dm-248-1: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped 4dm-dm-336-1: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped 4dm-dm-336-2: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
}
KILL = {
}
GUARD = (
)
# dropped 4dm-dm-336-3: proven e8a238e6, owner 3b / V2-64
