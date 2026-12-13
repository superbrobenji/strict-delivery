# Residual batch 2, F-20261213-ckxr: the planted bugs of the shared test helper tests/root_swap.py (the helper is mutated as
# tests/helpers.py is, stream-common :74), one hand-picked id per changed non-guard condition (:84.1); the calls, constants and
# arguments carry none (:84.1, :100). Every kept id is a non-guard condition, so GUARD is empty. The helper's own guard
# conditions (its refusals and skips) are never weakened; each is listed as a dropped id.
M = {
    'RS01': ('tests/root_swap.py', '        dns[:] = [d for d in dns if d != ".git"]\n', '        dns[:] = [d for d in dns if d == ".git"]\n'),
    'RS02': ('tests/root_swap.py', '            if os.path.islink(p):\n', '            if not os.path.islink(p):\n'),
    'RS03': ('tests/root_swap.py', '            elif os.path.isfile(p):\n', '            elif not os.path.isfile(p):\n'),
    'RS04': ('tests/root_swap.py', 'for n in dns + fns if n.startswith(".sd-managed-"))', 'for n in dns + fns if not n.startswith(".sd-managed-"))'),
    'RS05': ('tests/root_swap.py', '        if self.kind == "symlink-in":\n', '        if self.kind != "symlink-in":\n'),
    'RS06': ('tests/root_swap.py', '        elif self.kind == "symlink-out":\n', '        elif self.kind != "symlink-out":\n'),
    'RS07': ('tests/root_swap.py', '        elif self.kind == "file":\n', '        elif self.kind != "file":\n'),
    'RS08': ('tests/root_swap.py', '        if self.peer is not None:\n', '        if self.peer is None:\n'),
    'RS09': ('tests/root_swap.py', '    if state == "absent":\n', '    if state != "absent":\n'),
    'RS10': ('tests/root_swap.py', '        if not self.inside:\n', '        if self.inside:\n'),
    'RS11': ('tests/root_swap.py', '        if len(self.calls) != WRITE_AT[self.moment]:\n', '        if len(self.calls) == WRITE_AT[self.moment]:\n'),
    'RS12': ('tests/root_swap.py', '            if WRITE_AT[moment] > FIXTURE_WRITES[caller]:\n', '            if WRITE_AT[moment] >= FIXTURE_WRITES[caller]:\n'),
    'RS13': ('tests/root_swap.py', 'if c[0] == caller and (c[0], c[1]) not in PINNED]', 'if c[0] == caller and (c[0], c[1]) in PINNED]'),
    'RS27': ('tests/root_swap.py', 'dir_fd, short or unbuildable(kind)))', 'dir_fd, short and unbuildable(kind)))'),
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
    'RS01': ('tests.test_managed',), 'RS02': ('tests.test_managed',), 'RS03': ('tests.test_managed',),
    'RS04': ('tests.test_managed',), 'RS05': ('tests.test_managed',), 'RS06': ('tests.test_managed',),
    'RS07': ('tests.test_managed',), 'RS08': ('tests.test_managed',), 'RS09': ('tests.test_managed',),
    'RS10': ('tests.test_managed',), 'RS11': ('tests.test_managed',), 'RS12': ('tests.test_managed',),
    'RS13': ('tests.test_managed',), 'RS27': ('tests.test_managed',),
}
