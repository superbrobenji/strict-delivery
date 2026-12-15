# Task 4e.1 child M (managed.overwrite and managed.remove, owner Q-RC13-2; F-20261124-gh2i): the lines gates/lib/managed.py gains
# or changes, planted per operand on the guard conditions only (refusal, permission, path and identity checks: stream-common :84.1),
# boundary variants only (:84.2: a test negated, a clause that stops matching, a boolean operand dropped), one id per distinct new
# message (:70) and one hand-picked id for the one changed condition that is not a guard (4e1m-13). Where the generated hardening
# product (test_hardening_generated) enumerates the target and parent states, one id stands for a condition (:84.4).
# GUARD lists the guard ids: the six message ids (4e1m-30 to -35) and 4e1m-13 (the read loop's end test) are not guards.
# Dropped, none planted (:100 and the equivalence rule): the `os.dup`-style calls and flag arguments of the new opens (`O_NONBLOCK`,
# `O_NOFOLLOW`, `dir_fd=`), the `fsync` and `fchmod` calls, the `memoryview` write loop's `while len(view)` test (a short write
# is not producible on a regular file in a test; the loop is the same as `_write_at`'s), `_at_root`'s root open (its lines are
# `_write`'s old lines moved unchanged, and 6R.2-F.py F21-F26, F30 still target them), `GENERATED`'s `__repr__`.
# 6R.2-F.py (the other table on this target): every old text still occurs exactly once after this change; no id is re-pointed.
# Child M part 2 (OQ-M8 (a), `check_overwrite` and `check_remove`; the two functions and the checks share `_judged`, `_equals`,
# `_matching`, `_root_path` and `_check_match`): re-pointed because the shared helper moved their old text: 4e1m-18 (the compare
# is now `_equals`' lambda), 4e1m-19 (the temp cleanup is now `_replace`, one indent level less), 4e1m-24 and -27 (`_root_path`
# replaces the `_check_root`/`_check_path` pair), 4e1m-17 (the text after `_on_root` is now `def _equals`), 4e1m-25 (`_str(expected, ...)` now also stands in `check_overwrite`: a longer
# old text keeps it unique). Added, all guards, one per condition or guard statement the checks add: 4e1m-36 (`if not holds(data)`,
# the judgement `_judged` now gives both functions and both checks), 4e1m-37 (`_answer`'s raise-or-return test), 4e1m-38 to -40
# (`check_overwrite`'s root and path, `expected` type and `expected` encodability refusals), 4e1m-41 and -42 (`check_remove`'s root
# and path, and `match` refusals). Not planted (:100): the `_nothing` step, the `_judged`/`_on_root` call arguments, `return None`.
# Task review R1 fix round 1 (F-20261214-8x96): `_absent` wrote `parent %s is not a directory` and `%s: cannot read (%s)` a second
# time; it now uses `_PARENT` and `_cannot`, so 4e1m-02 and 4e1m-04 are re-pointed to the new text of the same clauses (the clause
# mutated is the same, the old text moved), and 4e1m-32 (`_PARENT`) and 4e1m-34 (the `_cannot` template) now also stand for `_absent`'s texts.
# Fix round 1 (F-20261214-p5ni): one id per guard clause the change added without one, all in GUARD, on the table's convention
# (`except X` to `except KeyError`: the clause stops matching): 4e1m-43 `_parent_at` OSError, 4e1m-44 `_read_target` stat OSError,
# 4e1m-46 its read OSError, 4e1m-47 `_still` OSError, 4e1m-48 `_unlink` FileNotFoundError, 4e1m-49 `_unlink` OSError, 4e1m-50 `_replace`
# OSError around `_temp`, 4e1m-51 `_replace` OSError around the write and the replace, 4e1m-52 `_check` ManagedError. 4e1m-45 is
# `_read_target`'s open clause: that clause also holds the ELOOP test (4e1m-11), so a `KeyError` there would be killed by the symlink
# tests whatever its `cannot read` line does; 4e1m-45 therefore changes only that line (`raise _cannot(...)` to a bare `raise`).
# Owner answer Q-DEN-C91 (a), 2026-12-14: 4e1m-43, -44, -45, -46 and -47 are the five `cannot read` clauses next to `_on_root`'s
# (4e1m-17); the CI mutants run decides whether they are dead code, and a survivor among them is removed as dead code later (:77).
# Child A2b-F (F-20261214-8myv): the `try/except ManagedError` around `_recheck` in `apply`'s write loop maps a raise to `_fail(str(e),
# written)`. It is error mapping, not a guard (:84.1), and a finding fixed with a red-on-parent transcript needs no planted bug for the
# same line (:89.5): none planted. No old text of this table, of 6R.2-F.py or of 6R.2.py is on those lines (`git grep -n -i recheck` is empty).
# Task 4e.1 child G part 1a-3 (F-20261214-xn2s, the `_replace` cleanup): the `if not replaced:` condition already has 4e1m-19 (its old
# text, `        if not replaced:`, occurs once; test_identity_changed_refused and test_write_failures_clean_the_temp kill it); one id is
# enough for it (:100). 4e1m-53 is the `except OSError: pass` guard statement of that cleanup (the clause stops matching, the
# table's convention); its old text carries the comment line of the condition because `os.unlink(tmp, dir_fd=d)` and
# `except OSError: pass` also occur, at the same indent, in `_write_at` (a reviewer spot mutant failed on that match). Killed by
# test_cleanup_unlink_failure_keeps_the_identity_refusal and test_cleanup_unlink_failure_keeps_the_write_error. Not planted
# (:100, calls and not conditions): the `finally: os.close(...)` calls of `_read_target`, `_judged` and `_replace`.
M = {
    '4e1m-01': ('gates/lib/managed.py', '            return _absent(root, path, parts[:i])\n', '            return ("absent",)\n'),
    '4e1m-02': ('gates/lib/managed.py', '    except _NotDirectory as e:\n        return ("conflict", _PARENT % e.args[0])\n    except FileNotFoundError:\n        pass\n', '    except KeyError as e:\n        return ("conflict", _PARENT % e.args[0])\n    except FileNotFoundError:\n        pass\n'),
    '4e1m-03': ('gates/lib/managed.py', '    except FileNotFoundError:\n        pass\n    except OSError as e:\n', '    except KeyError:\n        pass\n    except OSError as e:\n'),
    '4e1m-04': ('gates/lib/managed.py', '        pass\n    except OSError as e:\n        raise _cannot(path, "read", e) from None\n    return ("absent",)\n', '        pass\n    except KeyError as e:\n        raise _cannot(path, "read", e) from None\n    return ("absent",)\n'),
    '4e1m-05': ('gates/lib/managed.py', '    except _NotDirectory as e:\n        raise _refused(path, _PARENT % e.args[0]) from None\n', '    except KeyError as e:\n        raise _refused(path, _PARENT % e.args[0]) from None\n'),
    '4e1m-06': ('gates/lib/managed.py', '_PARENT % e.args[0]) from None\n    except FileNotFoundError:\n', '_PARENT % e.args[0]) from None\n    except KeyError:\n'),
    '4e1m-07': ('gates/lib/managed.py', '        pre = os.stat(name, dir_fd=d, follow_symlinks=False)\n    except FileNotFoundError:\n', '        pre = os.stat(name, dir_fd=d, follow_symlinks=False)\n    except KeyError:\n'),
    '4e1m-08': ('gates/lib/managed.py', '    if stat.S_ISLNK(pre.st_mode):\n', '    if False:\n'),
    '4e1m-09': ('gates/lib/managed.py', '    if not stat.S_ISREG(pre.st_mode):\n', '    if False:\n'),
    '4e1m-10': ('gates/lib/managed.py', '        fd = os.open(name, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW, dir_fd=d)\n    except FileNotFoundError:\n', '        fd = os.open(name, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW, dir_fd=d)\n    except KeyError:\n'),
    '4e1m-11': ('gates/lib/managed.py', '        if e.errno == errno.ELOOP:  # a symlink put in place after the check\n', '        if e.errno != errno.ELOOP:  # a symlink put in place after the check\n'),
    '4e1m-12': ('gates/lib/managed.py', '        if not stat.S_ISREG(st.st_mode):\n            raise _refused(path, _NOT_MANAGED)\n', '        if False:\n            raise _refused(path, _NOT_MANAGED)\n'),
    '4e1m-13': ('gates/lib/managed.py', '            if not chunk:\n                break\n            chunks.append(chunk)\n    except OSError as e:\n        raise _cannot(', '            if chunk:\n                break\n            chunks.append(chunk)\n    except OSError as e:\n        raise _cannot('),
    '4e1m-14': ('gates/lib/managed.py', '        now = os.stat(name, dir_fd=d, follow_symlinks=False)\n    except FileNotFoundError:\n', '        now = os.stat(name, dir_fd=d, follow_symlinks=False)\n    except KeyError:\n'),
    '4e1m-15': ('gates/lib/managed.py', '    if now.st_dev != st.st_dev or now.st_ino != st.st_ino:\n', '    if False or now.st_ino != st.st_ino:\n'),
    '4e1m-16': ('gates/lib/managed.py', '    if now.st_dev != st.st_dev or now.st_ino != st.st_ino:\n', '    if now.st_dev != st.st_dev or False:\n'),
    '4e1m-17': ('gates/lib/managed.py', '    except OSError as e:\n        raise _cannot(path, "read", e) from None\n\n\ndef _equals', '    except KeyError as e:\n        raise _cannot(path, "read", e) from None\n\n\ndef _equals'),
    '4e1m-18': ('gates/lib/managed.py', '    return lambda data: data == expected.encode("utf-8")\n', '    return lambda data: data != expected.encode("utf-8")\n'),
    '4e1m-19': ('gates/lib/managed.py', '        if not replaced:', '        if False:'),
    '4e1m-20': ('gates/lib/managed.py', '    if match is GENERATED:\n        try:\n', '    if match is not GENERATED:\n        try:\n'),
    '4e1m-21': ('gates/lib/managed.py', '        except UnicodeDecodeError:\n            return False\n', '        except KeyError:\n            return False\n'),
    '4e1m-22': ('gates/lib/managed.py', '    if match is not GENERATED:\n        if type(match) is not str:\n', '    if match is GENERATED:\n        if type(match) is not str:\n'),
    '4e1m-23': ('gates/lib/managed.py', '        if type(match) is not str:\n            raise ManagedError("match', '        if False:\n            raise ManagedError("match'),
    '4e1m-24': ('gates/lib/managed.py', '    _root_path(root, path)\n    _str(expected, "expected")\n    _str(new, "new")\n', '    _str(expected, "expected")\n    _str(new, "new")\n'),
    '4e1m-25': ('gates/lib/managed.py', '    _str(expected, "expected")\n    _str(new', '    pass\n    _str(new'),
    '4e1m-26': ('gates/lib/managed.py', '    _str(new, "new")\n', '    pass\n'),
    '4e1m-27': ('gates/lib/managed.py', '    _root_path(root, path)\n    _check_match(path, match)\n', '    _check_match(path, match)\n'),
    '4e1m-28': ('gates/lib/managed.py', '    _encodable(path, expected)\n    _encodable(path, new)\n', '    pass\n'),
    '4e1m-29': ('gates/lib/managed.py', '        _encodable(path, match)\n', '        pass\n'),
    '4e1m-30': ('gates/lib/managed.py', '_ABSENT = "does not exist"\n', '_ABSENT = "does not existX"\n'),
    '4e1m-31': ('gates/lib/managed.py', '_SYMLINK = "is a symlink"\n', '_SYMLINK = "is a symlinkX"\n'),
    '4e1m-32': ('gates/lib/managed.py', '_PARENT = "parent %s is not a directory"\n', '_PARENT = "parent %s is not a directoryX"\n'),
    '4e1m-33': ('gates/lib/managed.py', 'return ManagedError("apply refused: %s: %s" % (path, reason))', 'return ManagedError("apply refused: %s: %sX" % (path, reason))'),
    '4e1m-34': ('gates/lib/managed.py', '"%s: cannot %s (%s)" % (path, verb, e.strerror)', '"%s: cannot %s (%s)X" % (path, verb, e.strerror)'),
    '4e1m-35': ('gates/lib/managed.py', '"match: must be a string or managed.GENERATED"', '"match: must be a string or managed.GENERATEDX"'),
    '4e1m-36': ('gates/lib/managed.py', '        if not holds(data):\n', '        if False:\n'),
    '4e1m-37': ('gates/lib/managed.py', '    if _MUST in str(e):\n', '    if _MUST not in str(e):\n'),
    '4e1m-38': ('gates/lib/managed.py', '        _root_path(root, path)\n        _str(expected, "expected")\n', '        _str(expected, "expected")\n'),
    '4e1m-39': ('gates/lib/managed.py', '        _str(expected, "expected")\n        _encodable(path, expected)\n', '        _encodable(path, expected)\n'),
    '4e1m-40': ('gates/lib/managed.py', '        _encodable(path, expected)\n    return', '        pass\n    return'),
    '4e1m-41': ('gates/lib/managed.py', '        _root_path(root, path)\n        _check_match(path, match)\n', '        _check_match(path, match)\n'),
    '4e1m-42': ('gates/lib/managed.py', '        _check_match(path, match)\n    return', '        pass\n    return'),
    '4e1m-43': ('gates/lib/managed.py', '    except FileNotFoundError:\n        raise _refused(path, _ABSENT) from None\n    except OSError as e:\n        raise _cannot(path, "read", e) from None\n\n\ndef _read_target', '    except FileNotFoundError:\n        raise _refused(path, _ABSENT) from None\n    except KeyError as e:\n        raise _cannot(path, "read", e) from None\n\n\ndef _read_target'),
    '4e1m-44': ('gates/lib/managed.py', '    except OSError as e:\n        raise _cannot(path, "read", e) from None\n    if stat.S_ISLNK(pre.st_mode):\n', '    except KeyError as e:\n        raise _cannot(path, "read", e) from None\n    if stat.S_ISLNK(pre.st_mode):\n'),
    '4e1m-45': ('gates/lib/managed.py', '            raise _refused(path, _SYMLINK) from None\n        raise _cannot(path, "read", e) from None\n    try:\n        st = os.fstat(fd)\n', '            raise _refused(path, _SYMLINK) from None\n        raise\n    try:\n        st = os.fstat(fd)\n'),
    '4e1m-46': ('gates/lib/managed.py', '    except OSError as e:\n        raise _cannot(path, "read", e) from None\n    finally:\n        os.close(fd)\n    return b"".join(chunks), st\n', '    except KeyError as e:\n        raise _cannot(path, "read", e) from None\n    finally:\n        os.close(fd)\n    return b"".join(chunks), st\n'),
    '4e1m-47': ('gates/lib/managed.py', '    except OSError as e:\n        raise _cannot(path, "read", e) from None\n    if now.st_dev != st.st_dev', '    except KeyError as e:\n        raise _cannot(path, "read", e) from None\n    if now.st_dev != st.st_dev'),
    '4e1m-48': ('gates/lib/managed.py', '        os.unlink(name, dir_fd=d)\n    except FileNotFoundError:\n', '        os.unlink(name, dir_fd=d)\n    except KeyError:\n'),
    '4e1m-49': ('gates/lib/managed.py', '    except OSError as e:\n        raise _cannot(path, "remove", e) from None\n', '    except KeyError as e:\n        raise _cannot(path, "remove", e) from None\n'),
    '4e1m-50': ('gates/lib/managed.py', '        fd, tmp = _temp(d)\n    except OSError as e:\n', '        fd, tmp = _temp(d)\n    except KeyError as e:\n'),
    '4e1m-51': ('gates/lib/managed.py', '        except OSError as e:\n            raise _cannot(path, "write", e) from None\n    finally:\n', '        except KeyError as e:\n            raise _cannot(path, "write", e) from None\n    finally:\n'),
    '4e1m-52': ('gates/lib/managed.py', '    except ManagedError as e:\n        return _answer(e)\n', '    except KeyError as e:\n        return _answer(e)\n'),
    '4e1m-53': ('gates/lib/managed.py', '        if not replaced:  # a refusal, an error or an interrupt: the temporary file never stays\n            try:\n                os.unlink(tmp, dir_fd=d)\n            except OSError:\n                pass\n', '        if not replaced:  # a refusal, an error or an interrupt: the temporary file never stays\n            try:\n                os.unlink(tmp, dir_fd=d)\n            except KeyError:\n                pass\n'),
}
KILL = {
    '4e1m-01': ('tests.test_managed_overwrite',),
    '4e1m-02': ('tests.test_managed_overwrite',),
    '4e1m-03': ('tests.test_managed_overwrite',),
    '4e1m-04': ('tests.test_managed_overwrite',),
    '4e1m-05': ('tests.test_managed_overwrite',),
    '4e1m-06': ('tests.test_managed_overwrite',),
    '4e1m-07': ('tests.test_managed_overwrite',),
    '4e1m-08': ('tests.test_managed_overwrite',),
    '4e1m-09': ('tests.test_managed_overwrite',),
    '4e1m-10': ('tests.test_managed_overwrite',),
    '4e1m-11': ('tests.test_managed_overwrite',),
    '4e1m-12': ('tests.test_managed_overwrite',),
    '4e1m-13': ('tests.test_managed_overwrite',),
    '4e1m-14': ('tests.test_managed_overwrite',),
    '4e1m-15': ('tests.test_managed_overwrite',),
    '4e1m-16': ('tests.test_managed_overwrite',),
    '4e1m-17': ('tests.test_managed_overwrite',),
    '4e1m-18': ('tests.test_managed_overwrite',),
    '4e1m-19': ('tests.test_managed_overwrite',),
    '4e1m-20': ('tests.test_managed_overwrite',),
    '4e1m-21': ('tests.test_managed_overwrite',),
    '4e1m-22': ('tests.test_managed_overwrite',),
    '4e1m-23': ('tests.test_managed_overwrite',),
    '4e1m-24': ('tests.test_managed_overwrite',),
    '4e1m-25': ('tests.test_managed_overwrite',),
    '4e1m-26': ('tests.test_managed_overwrite',),
    '4e1m-27': ('tests.test_managed_overwrite',),
    '4e1m-28': ('tests.test_managed_overwrite',),
    '4e1m-29': ('tests.test_managed_overwrite',),
    '4e1m-30': ('tests.test_managed_overwrite',),
    '4e1m-31': ('tests.test_managed_overwrite',),
    '4e1m-32': ('tests.test_managed_overwrite',),
    '4e1m-33': ('tests.test_managed_overwrite',),
    '4e1m-34': ('tests.test_managed_overwrite',),
    '4e1m-35': ('tests.test_managed_overwrite',),
    '4e1m-36': ('tests.test_managed_overwrite',),
    '4e1m-37': ('tests.test_managed_overwrite',),
    '4e1m-38': ('tests.test_managed_overwrite',),
    '4e1m-39': ('tests.test_managed_overwrite',),
    '4e1m-40': ('tests.test_managed_overwrite',),
    '4e1m-41': ('tests.test_managed_overwrite',),
    '4e1m-42': ('tests.test_managed_overwrite',),
    '4e1m-43': ('tests.test_managed_overwrite',),
    '4e1m-44': ('tests.test_managed_overwrite',),
    '4e1m-45': ('tests.test_managed_overwrite',),
    '4e1m-46': ('tests.test_managed_overwrite',),
    '4e1m-47': ('tests.test_managed_overwrite',),
    '4e1m-48': ('tests.test_managed_overwrite',),
    '4e1m-49': ('tests.test_managed_overwrite',),
    '4e1m-50': ('tests.test_managed_overwrite',),
    '4e1m-51': ('tests.test_managed_overwrite',),
    '4e1m-52': ('tests.test_managed_overwrite',),
    '4e1m-53': ('tests.test_managed_overwrite',),
}
GUARD = (
    '4e1m-01',
    '4e1m-02',
    '4e1m-03',
    '4e1m-04',
    '4e1m-05',
    '4e1m-06',
    '4e1m-07',
    '4e1m-08',
    '4e1m-09',
    '4e1m-10',
    '4e1m-11',
    '4e1m-12',
    '4e1m-14',
    '4e1m-15',
    '4e1m-16',
    '4e1m-17',
    '4e1m-18',
    '4e1m-19',
    '4e1m-20',
    '4e1m-21',
    '4e1m-22',
    '4e1m-23',
    '4e1m-24',
    '4e1m-25',
    '4e1m-26',
    '4e1m-27',
    '4e1m-28',
    '4e1m-29',
    '4e1m-36',
    '4e1m-37',
    '4e1m-38',
    '4e1m-39',
    '4e1m-40',
    '4e1m-41',
    '4e1m-42',
    '4e1m-43',
    '4e1m-44',
    '4e1m-45',
    '4e1m-46',
    '4e1m-47',
    '4e1m-48',
    '4e1m-49',
    '4e1m-50',
    '4e1m-51',
    '4e1m-52',
    '4e1m-53',
)
