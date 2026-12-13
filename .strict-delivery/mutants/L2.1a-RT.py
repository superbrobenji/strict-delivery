# CI mutant table of Task L2.1a-RT part A (the run-time git isolation guard, tests/git_guard.py; findings F-20261209-gp7c,
# F-20261210-6xrc, F-20261210-84ix). tests/git_guard.py is a shared test helper: it is mutated, but never its guards or refusals
# (stream-common :74). Kept: one hand-picked id per non-guard condition (:84.1): the install-once check, the restore of
# ``unguarded()``, its off switch in the Popen wrapper and in the other-spawn wrapper, the one-shot read of an iterator argv, and
# the error message (one id, :70). Calls, constants and arguments carry none (:84.1, :100). Every kept id is a non-guard condition,
# so GUARD is empty. The test modules' own lines are never mutated (Q-RS9-1).
M = {
    'GG01': ('tests/git_guard.py', '    if getattr(current, _MARK, False):\n        return\n', '    if False:\n        return\n'),
    'GG02': ('tests/git_guard.py', '    finally:\n        _local.off = previous\n', '    finally:\n        _local.off = False\n'),
    'GG03': ('tests/git_guard.py', 'super().__init__("git %s refused: %s" % (subcommand, reason))', 'super().__init__("git %s refused" % (subcommand,))'),
    'GG04': ('tests/git_guard.py', '    if getattr(_local, "off", False):\n        return original(self, *args, **kwargs)\n', '    if False:\n        return original(self, *args, **kwargs)\n'),
    'GG05': ('tests/git_guard.py', '        if not getattr(_local, "off", False):\n            target = where(args, kwargs, argv)[0]\n', '        if True:\n            target = where(args, kwargs, argv)[0]\n'),
    'GG06': ('tests/git_guard.py', '    if not isinstance(prog, (str, bytes, os.PathLike, list, tuple)):\n', '    if False:\n'),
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
    'GG01': ('tests.test_fixture_git_isolation',), 'GG02': ('tests.test_fixture_git_isolation',),
    'GG03': ('tests.test_fixture_git_isolation',), 'GG04': ('tests.test_fixture_git_isolation',),
    'GG05': ('tests.test_fixture_git_isolation',), 'GG06': ('tests.test_fixture_git_isolation',),
}
