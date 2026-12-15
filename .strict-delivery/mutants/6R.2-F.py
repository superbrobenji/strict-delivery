# Task 6R.2-F (descriptor-rooted managed writes): the changed and added conditions of gates/lib/managed.py, planted per
# operand on the guard conditions (refusal, path and platform checks: owner rule 1 of 2026-11-29) and one id per distinct
# message; GUARD lists the guard ids (the three message ids F03, F20 and F26 are not guards; F37 is the ASCII case table).
# The lines of scripts/release.py this task changes are in 6R.2.py.
M = {
    'F01': ('gates/lib/managed.py', '    if type(value) is not kind:\n', '    if False:\n'),
    'F02': ('gates/lib/managed.py', '    if type(value) is not kind:\n', '    if not isinstance(value, kind):\n'),
    'F03': ('gates/lib/managed.py', '"%s must be %s, got %s"', '"%s must be %s, got %sX"'),
    'F07': ('gates/lib/managed.py', '    _need(exact, bool, "exact")\n', '    pass\n'),
    # dropped F08: the os.dup call, a descriptor copy that is neither a condition nor a guard statement (:84.1, line 100)
    'F09': ('gates/lib/managed.py', '                if exact:\n                    _exact_name(d, name)\n', '                if False:\n                    _exact_name(d, name)\n'),
    'F10': ('gates/lib/managed.py', '    if name not in os.listdir(d):\n', '    if name in os.listdir(d):\n'),
    'F11': ('gates/lib/managed.py', '    if name not in os.listdir(d):\n', '    if False:\n'),
    'F14': ('gates/lib/managed.py', 'if f not in os.supports_dir_fd]\n', 'if f in os.supports_dir_fd]\n'),
    'F15': ('gates/lib/managed.py', '("stat", os.stat), ("unlink", os.unlink))\n', '("stat", os.stat))\n'),
    'F16': ('gates/lib/managed.py', '_DIR_FD_CALLS = (("open", os.open), ', '_DIR_FD_CALLS = ('),
    'F17': ('gates/lib/managed.py', '    if _LISTDIR not in os.supports_fd:\n', '    if _LISTDIR in os.supports_fd:\n'),
    'F19': ('gates/lib/managed.py', '    if missing:\n', '    if False:\n'),
    'F20': ('gates/lib/managed.py', '"this platform lacks descriptor-relative file calls (%s)"', '"this platform lacks descriptor-relative file calls (%s)X"'),
    'F21': ('gates/lib/managed.py', '        d = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)\n', '        d = os.open(root, os.O_RDONLY | os.O_DIRECTORY)\n'),
    'F23': ('gates/lib/managed.py', '    except OSError as e:\n        if e.errno in (errno.ELOOP, errno.ENOTDIR):\n', '    except OSError as e:\n        if False:\n'),
    'F25': ('gates/lib/managed.py', '    except OSError as e:\n        if e.errno in (errno.ELOOP, errno.ENOTDIR):\n', '    except OSError as e:\n        if e.errno in (errno.ELOOP,):\n'),
    'F26': ('gates/lib/managed.py', '"root: is a symbolic link or not a directory"', '"root: is a symbolic link or not a directoryX"'),
    'F27': ('gates/lib/managed.py', '    _need(path, str, "path")\n', '    pass\n'),
    'F28': ('gates/lib/managed.py', '    _need(text, str, "text")\n', '    pass\n'),
    'F29': ('gates/lib/managed.py', '    _need_dir_fd()\n    parts = path.split("/")\n', '    parts = path.split("/")\n'),
    'F30': ('gates/lib/managed.py', '    _need_dir_fd()\n    try:\n        d = os.open(root,', '    try:\n        d = os.open(root,'),
    'F31': ('gates/lib/managed.py', '        if exact:\n            names = os.listdir(d)\n', '        if False:\n            names = os.listdir(d)\n'),
    'F32': ('gates/lib/managed.py', '            if parts[-1] not in names and parts[-1].translate', '            if parts[-1] in names and parts[-1].translate'),
    'F35': ('gates/lib/managed.py', 'in [n.translate(_ASCII_LOWER) for n in names]:\n', 'in [n for n in names]:\n'),
    'F38': ('gates/lib/managed.py', '        except ManagedError as e:  # the root is a symlink or not a directory, or dir_fd is not supported (W2, W3)\n', '        except KeyError as e:  # the root is a symlink or not a directory, or dir_fd is not supported (W2, W3)\n'),
    'F40': ('gates/lib/managed.py', '    d = _open_parents_at(root_fd, parts[:-1], True, exact)\n', '    d = _open_parents_at(root_fd, parts[:-1], True)\n'),
    'F41': ('gates/lib/managed.py', '        return _open_parents_at(d, parents, create)\n', '        return _open_parents_at(d, parents, True)\n'),
}
GUARD = (
    'F01', 'F02', 'F07', 'F09', 'F10', 'F11', 'F14', 'F15', 'F16', 'F17', 'F19',
    'F21', 'F23', 'F25', 'F27', 'F28', 'F29', 'F30', 'F31', 'F32', 'F35', 'F38',
    'F40', 'F41',
)
KILL = {
    'F01': ('tests.test_managed',), 'F02': ('tests.test_managed',), 'F03': ('tests.test_managed',),
    'F07': ('tests.test_managed',), 'F09': ('tests.test_managed', 'tests.test_release'),
    'F10': ('tests.test_managed', 'tests.test_release'), 'F11': ('tests.test_managed', 'tests.test_release'),
    'F14': ('tests.test_managed',), 'F15': ('tests.test_managed',), 'F16': ('tests.test_managed',),
    'F17': ('tests.test_managed',), 'F19': ('tests.test_managed',),
    'F20': ('tests.test_managed',), 'F21': ('tests.test_managed',),
    'F23': ('tests.test_managed',), 'F25': ('tests.test_managed',),
    'F26': ('tests.test_managed',), 'F27': ('tests.test_managed',), 'F28': ('tests.test_managed',),
    'F29': ('tests.test_managed', 'tests.test_release'), 'F30': ('tests.test_docmove',),
    'F31': ('tests.test_managed', 'tests.test_release'), 'F32': ('tests.test_managed',),
    'F35': ('tests.test_managed',),
    'F38': ('tests.test_managed',),
    'F40': ('tests.test_managed', 'tests.test_release'), 'F41': ('tests.test_managed', 'tests.test_release'),
}
# dropped F04: proven e8a238e6, owner 3b / V2-64
# dropped F05: proven e8a238e6, owner 3b / V2-64
# dropped F06: proven e8a238e6, owner 3b / V2-64
# dropped F18: proven e8a238e6, owner 3b / V2-64
# dropped F22: proven e8a238e6, owner 3b / V2-64
# dropped F24: proven e8a238e6, owner 3b / V2-64
# dropped F33: proven e8a238e6, owner 3b / V2-64
# dropped F34: proven e8a238e6, owner 3b / V2-64
# dropped F37: proven e8a238e6, owner 3b / V2-64
