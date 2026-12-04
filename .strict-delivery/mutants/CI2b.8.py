# CI2b.8 mutant table (stream-common :70 as narrowed by the owner on 2026-11-28; Q-RS9-1): per-operand ids on the lines
# CI2b.8 adds or changes in tests/helpers.py, all risky code (_in_sandbox and _fast_path_ok read the environment and walk
# paths, fixture_gitconfig writes a path, GitIsolatedTestCase.setUp sets the environment, make_repo and cached_history
# key their templates); one mutant per distinct message. SAFETY (stream-common :65, :74): no id weakens a guard or
# refusal of tests/helpers.py, and none lets a write leave the sandbox; each guard's strength is red-on-parent instead
# (task-CI2b8-impl-report.md). Most ids refuse more (the slow path, or a refusal, where the code took the fast path or
# wrote); nine changed a key or the output instead, none of them a guard when the task was written: the six key ids
# (ci2b8-make-repo-key-*, ci2b8-ch-key-*: a template or history shared across a config text, key, PATH or umask, still
# copied only inside a sandbox; CImut T4 keeps ci2b8-make-repo-key-path and ci2b8-ch-key-path, one per key line, V2-65
# cut 1, the other four are dropped below; CImut T4 fix 1 reads ci2b8-gitconfig-target-name (a path written) and
# ci2b8-gitconfig-mode (a permission) as guards, so both are in GUARD), ci2b8-gitconfig-target-name (the file written beside home under another name, still O_EXCL | O_NOFOLLOW),
# ci2b8-gitconfig-mode (0644 for 0600, the same file) and ci2b8-gitconfig-text-newline (one extra newline, the same two
# keys; it replaces ci2b8-gitconfig-write-empty, below).
# Refuse-more ids of review fix round 1 (R1, R2): ci2b8-setup-leave-is-not, -range-start and -range-step leave a stale
# entry on the stack or remove another test's (the next check of that test refuses); ci2b8-names-unsorted refuses
# every sandbox (setUp sets GIT_CONFIG_NOSYSTEM before GIT_CONFIG_GLOBAL); ci2b8-names-prefix-git refuses a sandbox
# that holds any name starting GIT without the underscore (GITHUB_* on every CI runner, where the table runs; it can
# survive in a shell that has none) and never lets an inherited name past setUp's clearing, which is another line.
# dropped ci2b8-gitconfig-write-empty: weakens a guard: an empty fixture file drops maintenance.auto=false and gc.auto=0, the sandbox's guard against auto-maintenance writes (process learnings B5)
# Excluded operands (each weakens a guard, a refusal or the sandbox): in GitIsolatedTestCase.setUp the "GIT_" prefix
# of the clearing loop, its CLEARED_ENV and "XDG_CONFIG_HOME" members, the `pop` call, and the three values set
# (HOME, "1", the fixture path); in fixture_gitconfig `O_EXCL` and `O_NOFOLLOW` dropped, the `not` of the isabs check,
# `or` for `and`, `not trimmed`, the (".", "..") names, the rstrip argument (each lets a refused home or an existing
# target through); in _in_sandbox each `!=` for `==` and `or` for `and` (each accepts a changed member), the
# "XDG_CONFIG_HOME" name and `in` for `not in`, the `or os.listdir(home)` operand, `len(want) + 1` for `len(want)`
# (accepts a file with trailing bytes), `O_NOFOLLOW` and `O_NONBLOCK` dropped (a link followed, a FIFO opened), the
# "GIT_" prefix for a longer one (accepts other GIT_ names).
# dropped ci2b8-read-plus-two: equivalent: `len(want) + 2` reads the same bytes as `+ 1` for a file of the right text, and a longer file is still unequal
# dropped ci2b8-open-cloexec: equivalent: no exec runs while the fd is open (subprocess closes inherited fds by default, close_fds=True)
# dropped ci2b8-gitconfig-cloexec: equivalent: as ci2b8-open-cloexec
# dropped ci2b8-gitconfig-newline: equivalent: newline="" and the default write the same bytes on POSIX ("\n" is not translated)
# dropped ci2b8-gitconfig-encoding: equivalent: GITCONFIG_TEXT is ASCII, the same bytes in any ASCII-compatible encoding
# dropped ci2b8-leave-range-stop: equivalent: an entry left at index 0 is never the last entry while a test runs (each test pushes its own on top), and the environment outside a test never equals a stale entry's paths
M = {
    "ci2b8-sandbox-empty-always": ("tests/helpers.py", "    if not _SANDBOX:\n        return False", "    if True:\n        return False"),
    "ci2b8-sandbox-first-entry": ("tests/helpers.py", "home, cfg, ident = _SANDBOX[-1]", "home, cfg, ident = _SANDBOX[0]"),
    "ci2b8-names-list-short": ("tests/helpers.py", "!= [\"GIT_CONFIG_GLOBAL\", \"GIT_CONFIG_NOSYSTEM\"]:", "!= [\"GIT_CONFIG_GLOBAL\"]:"),
    "ci2b8-home-compare": ("tests/helpers.py", "env.get(\"HOME\") != home or", "env.get(\"HOME\") != home + \"/\" or"),
    "ci2b8-global-compare": ("tests/helpers.py", "env.get(\"GIT_CONFIG_GLOBAL\") != cfg or", "env.get(\"GIT_CONFIG_GLOBAL\") != cfg + \"x\" or"),
    "ci2b8-nosystem-value": ("tests/helpers.py", "env.get(\"GIT_CONFIG_NOSYSTEM\") != \"1\":", "env.get(\"GIT_CONFIG_NOSYSTEM\") != \"11\":"),
    "ci2b8-want-encoding": ("tests/helpers.py", "want = GITCONFIG_TEXT.encode(\"utf-8\")", "want = GITCONFIG_TEXT.encode(\"utf-16\")"),
    "ci2b8-realpath-home": ("tests/helpers.py", "os.path.realpath(home) != home or", "os.path.realpath(home) != home + \"/\" or"),
    "ci2b8-realpath-cfg": ("tests/helpers.py", "os.path.realpath(cfg) != cfg:", "os.path.realpath(cfg) != cfg + \"/\":"),
    "ci2b8-home-isdir": ("tests/helpers.py", "stat.S_ISDIR(os.lstat(home).st_mode)", "stat.S_ISREG(os.lstat(home).st_mode)"),
    "ci2b8-home-listdir-parent": ("tests/helpers.py", "or os.listdir(home):", "or os.listdir(os.path.dirname(home)):"),
    "ci2b8-cfg-lstat-isreg": ("tests/helpers.py", "st = os.lstat(cfg)\n        if not stat.S_ISREG(st.st_mode)", "st = os.lstat(cfg)\n        if not stat.S_ISDIR(st.st_mode)"),
    "ci2b8-cfg-lstat-ident": ("tests/helpers.py", "if not stat.S_ISREG(st.st_mode) or (st.st_dev, st.st_ino) != ident:\n            return False\n        fd", "if not stat.S_ISREG(st.st_mode) or (st.st_ino, st.st_dev) != ident:\n            return False\n        fd"),
    "ci2b8-cfg-lstat-call": ("tests/helpers.py", "st = os.lstat(cfg)\n        if not", "st = os.lstat(home)\n        if not"),
    "ci2b8-cfg-open-directory": ("tests/helpers.py", "os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC)", "os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC | os.O_DIRECTORY)"),
    "ci2b8-cfg-fstat-isreg": ("tests/helpers.py", "st = os.fstat(fd)\n            if not stat.S_ISREG(st.st_mode)", "st = os.fstat(fd)\n            if not stat.S_ISDIR(st.st_mode)"),
    "ci2b8-cfg-fstat-ident": ("tests/helpers.py", "if not stat.S_ISREG(st.st_mode) or (st.st_dev, st.st_ino) != ident:\n                return False", "if not stat.S_ISREG(st.st_mode) or (st.st_ino, st.st_dev) != ident:\n                return False"),
    "ci2b8-read-one-byte": ("tests/helpers.py", "data = os.read(fd, len(want) + 1)", "data = os.read(fd, 1)"),
    "ci2b8-return-compare": ("tests/helpers.py", "    return data == want", "    return data == want + b\"x\""),
    "ci2b8-oserror-raises": ("tests/helpers.py", "    except OSError:\n        return False\n    return data == want", "    except OSError:\n        raise\n    return data == want"),
    "ci2b8-fast-path-not-in-sandbox": ("tests/helpers.py", "    if not _in_sandbox():\n        return False", "    if True:\n        return False"),
    "ci2b8-fast-path-dev-ino": ("tests/helpers.py", "return os.stat(tmp).st_dev == os.stat(root).st_dev", "return os.stat(tmp).st_ino == os.stat(root).st_ino"),
    "ci2b8-make-repo-key-path": ("tests/helpers.py", "key = (text, os.environ.get(\"PATH\", \"\"), _umask())", "key = (text, _umask())"),
    "ci2b8-ch-key-path": ("tests/helpers.py", "full = (key, os.environ.get(\"PATH\", \"\"), _umask())", "full = (key, _umask())"),
    "ci2b8-gitconfig-type-always": ("tests/helpers.py", "    if type(home) is not str:\n        raise TypeError", "    if True:\n        raise TypeError"),
    "ci2b8-gitconfig-type-msg": ("tests/helpers.py", "\"home must be an exact str, got %s\"", "\"home must be exactly str, got %s\""),
    "ci2b8-gitconfig-type-class": ("tests/helpers.py", "raise TypeError(\"home must be an exact str", "raise ValueError(\"home must be an exact str"),
    "ci2b8-gitconfig-name-msg": ("tests/helpers.py", "\"home must be an absolute path with a name of its own: %s\"", "\"home must be absolute: %s\""),
    "ci2b8-gitconfig-name-class": ("tests/helpers.py", "raise FixtureGitConfigRefused(\"home must be", "raise ValueError(\"home must be"),
    "ci2b8-gitconfig-target-name": ("tests/helpers.py", "path = os.path.join(holder, \"gitconfig\")", "path = os.path.join(holder, \"gitconfig2\")"),
    "ci2b8-gitconfig-no-creat": ("tests/helpers.py", "os.O_WRONLY | os.O_CREAT | os.O_EXCL", "os.O_WRONLY | os.O_EXCL"),
    "ci2b8-gitconfig-rdonly": ("tests/helpers.py", "os.O_WRONLY | os.O_CREAT | os.O_EXCL", "os.O_RDONLY | os.O_CREAT | os.O_EXCL"),
    "ci2b8-gitconfig-mode": ("tests/helpers.py", "os.O_CLOEXEC, 0o600)", "os.O_CLOEXEC, 0o644)"),
    "ci2b8-gitconfig-target-msg": ("tests/helpers.py", "(\"%s: %s\" % (path, e.strerror))", "(\"%s - %s\" % (path, e.strerror))"),
    "ci2b8-gitconfig-target-class": ("tests/helpers.py", "raise FixtureGitConfigRefused(\"%s: %s\"", "raise ValueError(\"%s: %s\""),
    "ci2b8-gitconfig-text-newline": ("tests/helpers.py", "fh.write(GITCONFIG_TEXT)", "fh.write(GITCONFIG_TEXT + \"\\n\")"),
    "ci2b8-gitconfig-text-maintenance": ("tests/helpers.py", "GITCONFIG_TEXT = \"[maintenance]\\n\\tauto = false\\n", "GITCONFIG_TEXT = \"[maintenance]\\n\\tauto = False\\n"),
    "ci2b8-gitconfig-text-gc": ("tests/helpers.py", "[gc]\\n\\tauto = 0\\n\"", "[gc]\\n\\tauto = 00\\n\""),
    "ci2b8-setup-no-record": ("tests/helpers.py", "        _SANDBOX.append(entry)\n", "        pass\n"),
    "ci2b8-setup-ident-swapped": ("tests/helpers.py", "entry = (home, cfg, (st.st_dev, st.st_ino))", "entry = (home, cfg, (st.st_ino, st.st_dev))"),
    "ci2b8-setup-lstat-home": ("tests/helpers.py", "st = os.lstat(cfg)\n        patcher", "st = os.lstat(home)\n        patcher"),
    "ci2b8-setup-leave-keeps": ("tests/helpers.py", "                    del _SANDBOX[i]\n", "                    pass\n"),
    "ci2b8-setup-leave-is-not": ("tests/helpers.py", "if _SANDBOX[i] is entry:", "if _SANDBOX[i] is not entry:"),
    "ci2b8-setup-leave-range-start": ("tests/helpers.py", "range(len(_SANDBOX) - 1, -1, -1)", "range(len(_SANDBOX) - 2, -1, -1)"),
    "ci2b8-setup-leave-range-step": ("tests/helpers.py", "range(len(_SANDBOX) - 1, -1, -1)", "range(len(_SANDBOX) - 1, -1, 1)"),
    "ci2b8-names-unsorted": ("tests/helpers.py", "if sorted(k for k in env if k.startswith(\"GIT_\")) !=", "if list(k for k in env if k.startswith(\"GIT_\")) !="),
    "ci2b8-names-prefix-git": ("tests/helpers.py", "if sorted(k for k in env if k.startswith(\"GIT_\")) !=", "if sorted(k for k in env if k.startswith(\"GIT\")) !="),
}
KILL = {
    "ci2b8-sandbox-empty-always": ("tests.test_helpers_fixture",),
    "ci2b8-sandbox-first-entry": ("tests.test_helpers_fixture",),
    "ci2b8-names-list-short": ("tests.test_helpers_fixture",),
    "ci2b8-home-compare": ("tests.test_helpers_fixture",),
    "ci2b8-global-compare": ("tests.test_helpers_fixture",),
    "ci2b8-nosystem-value": ("tests.test_helpers_fixture",),
    "ci2b8-want-encoding": ("tests.test_helpers_fixture",),
    "ci2b8-realpath-home": ("tests.test_helpers_fixture",),
    "ci2b8-realpath-cfg": ("tests.test_helpers_fixture",),
    "ci2b8-home-isdir": ("tests.test_helpers_fixture",),
    "ci2b8-home-listdir-parent": ("tests.test_helpers_fixture",),
    "ci2b8-cfg-lstat-isreg": ("tests.test_helpers_fixture",),
    "ci2b8-cfg-lstat-ident": ("tests.test_helpers_fixture",),
    "ci2b8-cfg-lstat-call": ("tests.test_helpers_fixture",),
    "ci2b8-cfg-open-directory": ("tests.test_helpers_fixture",),
    "ci2b8-cfg-fstat-isreg": ("tests.test_helpers_fixture",),
    "ci2b8-cfg-fstat-ident": ("tests.test_helpers_fixture",),
    "ci2b8-read-one-byte": ("tests.test_helpers_fixture",),
    "ci2b8-return-compare": ("tests.test_helpers_fixture",),
    "ci2b8-oserror-raises": ("tests.test_helpers_fixture",),
    "ci2b8-fast-path-not-in-sandbox": ("tests.test_helpers_fixture",),
    "ci2b8-fast-path-dev-ino": ("tests.test_helpers_fixture",),
    "ci2b8-make-repo-key-path": ("tests.test_helpers_fixture",),
    "ci2b8-ch-key-path": ("tests.test_helpers_fixture",),
    "ci2b8-gitconfig-type-always": ("tests.test_helpers_fixture",),
    "ci2b8-gitconfig-type-msg": ("tests.test_helpers_fixture",),
    "ci2b8-gitconfig-type-class": ("tests.test_helpers_fixture",),
    "ci2b8-gitconfig-name-msg": ("tests.test_helpers_fixture",),
    "ci2b8-gitconfig-name-class": ("tests.test_helpers_fixture",),
    "ci2b8-gitconfig-target-name": ("tests.test_helpers_fixture",),
    "ci2b8-gitconfig-no-creat": ("tests.test_helpers_fixture",),
    "ci2b8-gitconfig-rdonly": ("tests.test_helpers_fixture",),
    "ci2b8-gitconfig-mode": ("tests.test_helpers_fixture",),
    "ci2b8-gitconfig-target-msg": ("tests.test_helpers_fixture",),
    "ci2b8-gitconfig-target-class": ("tests.test_helpers_fixture",),
    "ci2b8-gitconfig-text-newline": ("tests.test_helpers_fixture",),
    "ci2b8-gitconfig-text-maintenance": ("tests.test_helpers_fixture",),
    "ci2b8-gitconfig-text-gc": ("tests.test_helpers_fixture",),
    "ci2b8-setup-no-record": ("tests.test_helpers_fixture",),
    "ci2b8-setup-ident-swapped": ("tests.test_helpers_fixture",),
    "ci2b8-setup-lstat-home": ("tests.test_helpers_fixture",),
    "ci2b8-setup-leave-keeps": ("tests.test_helpers_fixture",),
    "ci2b8-setup-leave-is-not": ("tests.test_helpers_fixture",),
    "ci2b8-setup-leave-range-start": ("tests.test_helpers_fixture",),
    "ci2b8-setup-leave-range-step": ("tests.test_helpers_fixture",),
    "ci2b8-names-unsorted": ("tests.test_helpers_fixture",),
    "ci2b8-names-prefix-git": ("tests.test_helpers_fixture",),
}
GUARD = (
    "ci2b8-cfg-fstat-ident",
    "ci2b8-cfg-fstat-isreg",
    "ci2b8-cfg-lstat-call",
    "ci2b8-cfg-lstat-ident",
    "ci2b8-cfg-lstat-isreg",
    "ci2b8-cfg-open-directory",
    "ci2b8-fast-path-dev-ino",
    "ci2b8-fast-path-not-in-sandbox",
    "ci2b8-gitconfig-mode",
    "ci2b8-gitconfig-name-class",
    "ci2b8-gitconfig-name-msg",
    "ci2b8-gitconfig-no-creat",
    "ci2b8-gitconfig-rdonly",
    "ci2b8-gitconfig-target-class",
    "ci2b8-gitconfig-target-msg",
    "ci2b8-gitconfig-target-name",
    "ci2b8-gitconfig-text-gc",
    "ci2b8-gitconfig-text-maintenance",
    "ci2b8-gitconfig-type-always",
    "ci2b8-gitconfig-type-class",
    "ci2b8-gitconfig-type-msg",
    "ci2b8-global-compare",
    "ci2b8-home-compare",
    "ci2b8-home-isdir",
    "ci2b8-home-listdir-parent",
    "ci2b8-names-list-short",
    "ci2b8-names-prefix-git",
    "ci2b8-names-unsorted",
    "ci2b8-nosystem-value",
    "ci2b8-oserror-raises",
    "ci2b8-read-one-byte",
    "ci2b8-realpath-cfg",
    "ci2b8-realpath-home",
    "ci2b8-return-compare",
    "ci2b8-sandbox-empty-always",
    "ci2b8-sandbox-first-entry",
    "ci2b8-setup-ident-swapped",
    "ci2b8-setup-leave-is-not",
    "ci2b8-setup-leave-keeps",
    "ci2b8-setup-leave-range-start",
    "ci2b8-setup-leave-range-step",
    "ci2b8-setup-lstat-home",
    "ci2b8-setup-no-record",
    "ci2b8-want-encoding",
)
# V2-65 trim (CImut T4, owner cuts 1, 2, 4 and 5 and the planted-bug drops list): 51 ids before, 47 kept, 4 dropped, 44 on a guard condition (GUARD)
# dropped ci2b8-make-repo-key-text: V2-65 cut 1 (non-guard condition; kept ci2b8-make-repo-key-path) at tests/helpers.py:289
# dropped ci2b8-make-repo-key-umask: V2-65 cut 1 (non-guard condition; kept ci2b8-make-repo-key-path) at tests/helpers.py:289
# dropped ci2b8-ch-key-key: V2-65 cut 1 (non-guard condition; kept ci2b8-ch-key-path) at tests/helpers.py:329
# dropped ci2b8-ch-key-umask: V2-65 cut 1 (non-guard condition; kept ci2b8-ch-key-path) at tests/helpers.py:329
