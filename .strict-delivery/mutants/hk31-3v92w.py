# Task hk31-3v92w (F-20261216-3v92 widened by the program controller, owner answer Q-PLG-FIX, 2026-12-16), CI table in the CI3 format
# (tests/ci_mutants.py; stream-common :73). The checks that refuse because the work tree differs from the index or HEAD leave the
# exact path `.claude/settings.json` (gitinfo.HARNESS_SETTINGS) out of their lists: checkpoint.clean, the streams gate's unborn tree
# list (W2) and its tree_paths (W2b), and the release script's clean-tree refusal. Guard conditions only (stream-common :84-90): one id
# per changed guard condition, the boundary swap `!=` -> `==` (rule 2). No message is added or changed, so no message id; the constant
# gitinfo.HARNESS_SETTINGS is unchanged (its id hk30-3v92.C1 was proven and dropped at c1cf5992). Refreshed older tables: 6R.2.py R2-H5
# (the old text of the release.py line :508 changed; the id is re-pointed and run with this table's ids, see the transcript).
M = {
    'hk31-3v92w.M1': ('gates/gate_checkpoint.py', '    dirty = [path for path in gitinfo.dirty_paths(root) if path != gitinfo.HARNESS_SETTINGS]\n', '    dirty = [path for path in gitinfo.dirty_paths(root) if path == gitinfo.HARNESS_SETTINGS]\n'),
    'hk31-3v92w.M2': ('gates/gate_streams.py', '                                 if x != gitinfo.HARNESS_SETTINGS]\n', '                                 if x == gitinfo.HARNESS_SETTINGS]\n'),
    'hk31-3v92w.M3': ('gates/gate_streams.py', '            if x not in out and x != gitinfo.HARNESS_SETTINGS:\n', '            if x not in out and x == gitinfo.HARNESS_SETTINGS:\n'),
    'hk31-3v92w.M4': ('scripts/release.py', '    dirty = [path for path in gitinfo.dirty_paths(root) if path != gitinfo.HARNESS_SETTINGS]\n', '    dirty = [path for path in gitinfo.dirty_paths(root) if path == gitinfo.HARNESS_SETTINGS]\n'),
}
KILL = {
    'hk31-3v92w.M1': ('tests.test_gate_checkpoint',),
    'hk31-3v92w.M2': ('tests.test_gate_streams',),
    'hk31-3v92w.M3': ('tests.test_gate_streams',),
    'hk31-3v92w.M4': ('tests.test_release',),
}
GUARD = ('hk31-3v92w.M1', 'hk31-3v92w.M2', 'hk31-3v92w.M3', 'hk31-3v92w.M4')
