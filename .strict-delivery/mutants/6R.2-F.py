# Task 6R.2-F (descriptor-rooted managed writes): the changed and added conditions of gates/lib/managed.py, planted per
# operand on the guard conditions (refusal, path and platform checks: owner rule 1 of 2026-11-29) and one id per distinct
# message; GUARD lists the guard ids (the three message ids F03, F20 and F26 are not guards; F37 is the ASCII case table).
# The lines of scripts/release.py this task changes are in 6R.2.py.
M = {
    'F01': ('gates/lib/managed.py', '    if type(value) is not kind:\n', '    if False:\n'),
    # dropped F02: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped F03: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped F07: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped F08: the os.dup call, a descriptor copy that is neither a condition nor a guard statement (:84.1, line 100)
    # dropped F09: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped F10: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped F11: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    'F14': ('gates/lib/managed.py', 'if f not in os.supports_dir_fd]\n', 'if f in os.supports_dir_fd]\n'),
    'F15': ('gates/lib/managed.py', '("stat", os.stat), ("unlink", os.unlink))\n', '("stat", os.stat))\n'),
    # dropped F16: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    'F17': ('gates/lib/managed.py', '    if _LISTDIR not in os.supports_fd:\n', '    if _LISTDIR in os.supports_fd:\n'),
    # dropped F19: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped F20: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    'F21': ('gates/lib/managed.py', '        d = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)\n', '        d = os.open(root, os.O_RDONLY | os.O_DIRECTORY)\n'),
    # dropped F23: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped F25: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped F26: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped F27: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped F28: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped F29: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    'F30': ('gates/lib/managed.py', '    _need_dir_fd()\n    try:\n        d = os.open(root,', '    try:\n        d = os.open(root,'),
    # dropped F31: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped F32: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    'F35': ('gates/lib/managed.py', 'in [n.translate(_ASCII_LOWER) for n in names]:\n', 'in [n for n in names]:\n'),
    # dropped F38: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped F40: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    'F41': ('gates/lib/managed.py', '        return _open_parents_at(d, parents, create)\n', '        return _open_parents_at(d, parents, True)\n'),
}
GUARD = (
    'F01', 'F14', 'F15', 'F17',
    'F21', 'F30', 'F35',
    'F41',
)
KILL = {
    'F01': ('tests.test_managed',),
    'F14': ('tests.test_managed',), 'F15': ('tests.test_managed',),
    'F17': ('tests.test_managed',),
    'F21': ('tests.test_managed',),
    'F30': ('tests.test_docmove',),
    'F35': ('tests.test_managed',),
    'F41': ('tests.test_managed', 'tests.test_release'),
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
