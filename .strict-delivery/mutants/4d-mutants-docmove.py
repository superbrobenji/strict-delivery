# Mutant table of Task 4d-mutants, docmove part (F-20261129-jgqm FR-4: conditions without a mutant id; stream-common :84, :100). One id per
# bare-expression condition (:84.1: the negation); a guard condition (here the `if conflicts:` of `rewrites`, which decides whether the
# changes are returned or refused with the state-record conflicts) gets per-operand ids (the negation and each constant). The `if found:` of
# `_candidates` only registers a directory candidate and is no guard: one id. Ids 4dm-dm-<line>-<n> are gates/lib/docmove.py (lines at the head
# that added this table). KILL names the fast module that pins the function through its production call path (tests/test_docmove_survivors.py;
# stream-common :103); every id was shown red on both interpreters. The other conditions of jgqm (host.py, init.py, doctor.py) belong to other
# parts of Task 4d-mutants.
M = {
    '4dm-dm-248-1': ('gates/lib/docmove.py', '        if found:\n            cands[source] = found.pop()', '        if not found:\n            cands[source] = found.pop()'),
    '4dm-dm-336-1': ('gates/lib/docmove.py', '    if conflicts:\n        return [], [n[3] for n in sorted(notes)], sorted(conflicts)', '    if not conflicts:\n        return [], [n[3] for n in sorted(notes)], sorted(conflicts)'),
    '4dm-dm-336-2': ('gates/lib/docmove.py', '    if conflicts:\n        return [], [n[3] for n in sorted(notes)], sorted(conflicts)', '    if False:\n        return [], [n[3] for n in sorted(notes)], sorted(conflicts)'),
    '4dm-dm-336-3': ('gates/lib/docmove.py', '    if conflicts:\n        return [], [n[3] for n in sorted(notes)], sorted(conflicts)', '    if True:\n        return [], [n[3] for n in sorted(notes)], sorted(conflicts)'),
}
KILL = {
    '4dm-dm-248-1': ('tests.test_docmove_survivors',),
    '4dm-dm-336-1': ('tests.test_docmove_survivors',),
    '4dm-dm-336-2': ('tests.test_docmove_survivors',),
    '4dm-dm-336-3': ('tests.test_docmove_survivors',),
}
GUARD = (
    '4dm-dm-336-1',
    '4dm-dm-336-2',
    '4dm-dm-336-3',
)
