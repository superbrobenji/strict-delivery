# Residual batch 2, F-20261213-ckxr: the planted bugs of the shared test helper tests/root_swap.py (the helper is mutated as
# tests/helpers.py is, stream-common :74), one hand-picked id per changed non-guard condition (:84.1); the calls, constants and
# arguments carry none (:84.1, :100). Every kept id is a non-guard condition, so GUARD is empty. The helper's own guard
# conditions (its refusals and skips) are never weakened; each is listed as a dropped id.
M = {
    # dropped RS01: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped RS03: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped RS05: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped RS06: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped RS07: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped RS08: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped RS10: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped RS12: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped RS13: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped RS27: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped RS14: guard of a shared test helper, not weakened (stream-common :74): _str, the exact-type check of every public parameter
    # dropped RS15: guard of a shared test helper, not weakened (stream-common :74): _below, the strict containment of a path in the sandbox
    # dropped RS16: guard of a shared test helper, not weakened (stream-common :74): unbuildable, the os.mkfifo reason
    # dropped RS17: guard of a shared test helper, not weakened (stream-common :74): unbuildable, the os.symlink reason
    # dropped RS18: guard of a shared test helper, not weakened (stream-common :74): RootSwap.__call__, the unknown kind
    # dropped RS19: guard of a shared test helper, not weakened (stream-common :74): RootSwap.__call__, a root that is not a real directory
    # dropped RS20: guard of a shared test helper, not weakened (stream-common :74): RootSwap.__call__, a root not strictly below the sandbox
    # dropped RS21: guard of a shared test helper, not weakened (stream-common :74): RootSwap.__call__, an out not below the sandbox
    # dropped RS22: guard of a shared test helper, not weakened (stream-common :74): FifoPeer.release, the second-call and never-started return
    # dropped RS23: guard of a shared test helper, not weakened (stream-common :74): FifoPeer.release, the writer alive or failed to open
    # dropped RS24: guard of a shared test helper, not weakened (stream-common :74): dir_fd_state, a state not in DIR_FD
    # dropped RS25: guard of a shared test helper, not weakened (stream-common :74): WriteSeam, a moment not in WRITE_AT
    # dropped RS26: guard of a shared test helper, not weakened (stream-common :74): WriteSeam, a dir_fd state not in DIR_FD
}
GUARD = ()
KILL = {
}
# dropped RS02: proven e8a238e6, owner 3b / V2-64
# dropped RS04: proven e8a238e6, owner 3b / V2-64
# dropped RS09: proven e8a238e6, owner 3b / V2-64
# dropped RS11: proven e8a238e6, owner 3b / V2-64
