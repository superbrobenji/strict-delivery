# CI mutant table of Task L2.1a-RT part A (the run-time git isolation guard, tests/git_guard.py; findings F-20261209-gp7c,
# F-20261210-6xrc, F-20261210-84ix). tests/git_guard.py is a shared test helper: it is mutated, but never its guards or refusals
# (stream-common :74). Kept: one hand-picked id per non-guard condition (:84.1): the install-once check, the restore of
# ``unguarded()``, its off switch in the Popen wrapper and in the other-spawn wrapper, the one-shot read of an iterator argv, and
# the error message (one id, :70). Calls, constants and arguments carry none (:84.1, :100). Every kept id is a non-guard condition,
# so GUARD is empty. The test modules' own lines are never mutated (Q-RS9-1).
# Fix round 1 (F-20261213-aq99): GG18 and GG19 (where the checked env goes: `key is not None`, `positional`) and the dropped lines
# GG20-GG25 close every `if/elif/while/for/try/except` line of tests/git_guard.py: each is under an id (GG01-GG06, GG18, GG19), a
# dropped guard line (GG07-GG17, GG24, GG25: stream-common :74) or a dropped equivalent (GG20-GG23: :84.1).
M = {
    # dropped GG01: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped GG02: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped GG03: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped GG04: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped GG05: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped GG06: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped GG18: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped GG19: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # Fix round 2 (F-20261213-qswr): GG26-GG29 are the module-level defaults that a reload of tests.git_guard must keep (:59, :61, :62) and
    # the module choice of the install loop (:302); GG30-GG32 are dropped lines of the same round (a guard line of a shared helper, :74, and an equivalent)
    # dropped GG26: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped GG27: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped GG28: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped GG29: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped GG30: guard of a shared test helper, not weakened (stream-common :74): GitIsolationError.__init__, the exact-str check of the subcommand and the reason
    # dropped GG31: guard of a shared test helper, not weakened (stream-common :74): _arg, the check that a path-like argument reads as exactly str
    # dropped GG32: equivalent (:84.1): install loop `real = getattr(module, attr, None) if module is not None else None` (:304): `module` is None only on a platform with no pty module, which runs none of these tests
    # dropped GG20: equivalent (:84.1, :100): `try: import pty` and its `except ImportError`, the arm runs only on a platform with no pty module (none that runs these tests)
    # dropped GG21: equivalent (:84.1): _popen_init `except TypeError` after `_SIG.bind`, and the `prog is None` early return: either way the caller gets Python's own TypeError of the original __init__ (same type, the message is Python's)
    # dropped GG22: equivalent (:84.1): _popen_init `try: list(prog)` / `except TypeError` for a non-iterable args: the original raises its own TypeError either way
    # dropped GG23: equivalent (:84.1): install loop `real is not None and not getattr(real, _MARK, False)`: redundant with the install-once check of GG01 (install is all or nothing), and a missing function exists on no platform that runs these tests
    # dropped GG24: guard of a shared test helper, not weakened (stream-common :74): _text and _arg, the readable-type conditions and the unreadable-path arm
    # dropped GG25: guard of a shared test helper, not weakened (stream-common :74): _spawn_wrapper, the `target is not None and (...)` type gate and the `label is not None` check
    # dropped GG07: guard of a shared test helper, not weakened (stream-common :74): _is, the basename test that says a program is git or a shell
    # dropped GG08: guard of a shared test helper, not weakened (stream-common :74): _arg, the exact-type rule of an argument element
    # dropped GG09: guard of a shared test helper, not weakened (stream-common :74): _subcommand, the global-option grammar, the unknown option and the creation list
    # dropped GG10: guard of a shared test helper, not weakened (stream-common :74): _classify, the shell text scan and the program/executable test
    # dropped GG11: guard of a shared test helper, not weakened (stream-common :74): _fixture_file_ok, the path, lstat, realpath, regular file and exact bytes checks
    # dropped GG12: guard of a shared test helper, not weakened (stream-common :74): _checked_env, the exact types of env, its keys and values
    # dropped GG13: guard of a shared test helper, not weakened (stream-common :74): _checked_env, GIT_CONFIG_GLOBAL absent or not the fixture file
    # dropped GG14: guard of a shared test helper, not weakened (stream-common :74): _checked_env, GIT_CONFIG_NOSYSTEM not exactly 1
    # dropped GG15: guard of a shared test helper, not weakened (stream-common :74): _checked_env, a listed name or a GIT_CONFIG_KEY_/VALUE_ prefix set
    # dropped GG16: guard of a shared test helper, not weakened (stream-common :74): _popen_init and _spawn_wrapper, the check of a call classified as a creation
    # dropped GG17: guard of a shared test helper, not weakened (stream-common :74): _spawn_wrapper, the keyword fallback of the program, vector and env
}
GUARD = ()
KILL = {
}
