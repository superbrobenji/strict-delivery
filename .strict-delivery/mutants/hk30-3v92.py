# Task hk30-3v92 (F-20261216-3v92, owner answer Q-PLG-FIX, 2026-12-16), CI table in the CI3 format (tests/ci_mutants.py; stream-common :73).
# The four checks that refuse a commit or push because the work tree differs from the index or HEAD leave the exact path
# `.claude/settings.json` (gitinfo.HARNESS_SETTINGS) out of their lists. Guard conditions only (stream-common :84-90): one id per
# changed guard condition, the boundary swap `!=` -> `==` (rule 2), plus one id for the guard constant (line :100). No message is
# added or changed, so no message id. The bashpolicy and githooks files are risky code, but these four conditions are one operand each.
# Killing tests: tests.test_bashpolicy.HarnessSettingsTest (M1, C1), tests.test_githooks.HarnessSettingsTest (M2, M3, M4, C1),
# plus tests.test_bashpolicy.UnstagedNonUtf8Test.test_unstaged_fallback_leaves_harness_settings_alone (M1).
# Refreshed older tables: none (git grep of the old texts of the changed lines in .strict-delivery/mutants/ finds only
# 6R.2.py T2, which targets scripts/release.py).
M = {
    # M1: hook.bash.unstaged, gates/lib/bashpolicy.py commit_refusals
    'hk30-3v92.M1': ('gates/lib/bashpolicy.py', '    paths = [path for path in paths if path != gitinfo.HARNESS_SETTINGS]\n', '    paths = [path for path in paths if path == gitinfo.HARNESS_SETTINGS]\n'),
    # M2: githook.unstaged, gates/tools/githooks.py _pre_commit_core
    'hk30-3v92.M2': ('gates/tools/githooks.py', 'gitinfo.unstaged_paths(root)\n                if path != gitinfo.HARNESS_SETTINGS]', 'gitinfo.unstaged_paths(root)\n                if path == gitinfo.HARNESS_SETTINGS]'),
    # M3: githook.dirty, gates/tools/githooks.py _pre_push_core (staged and unstaged)
    'hk30-3v92.M3': ('gates/tools/githooks.py', 'changed = [p for p in changed if p != gitinfo.HARNESS_SETTINGS]', 'changed = [p for p in changed if p == gitinfo.HARNESS_SETTINGS]'),
    # M4: githook.flagged, gates/tools/githooks.py _flagged_lines (pre-commit and pre-push)
    'hk30-3v92.M4': ('gates/tools/githooks.py', 'gitinfo.flagged_paths(root)\n            if path != gitinfo.HARNESS_SETTINGS]', 'gitinfo.flagged_paths(root)\n            if path == gitinfo.HARNESS_SETTINGS]'),
    # C1: the guard constant (one id): a different spelling exempts no path
    'hk30-3v92.C1': ('gates/lib/gitinfo.py', 'HARNESS_SETTINGS = ".claude/settings.json"\n', 'HARNESS_SETTINGS = ".claude/settings.jsoN"\n'),
}
KILL = {
    'hk30-3v92.M1': ('tests.test_bashpolicy',),
    'hk30-3v92.M2': ('tests.test_githooks',),
    'hk30-3v92.M3': ('tests.test_githooks',),
    'hk30-3v92.M4': ('tests.test_githooks',),
    'hk30-3v92.C1': ('tests.test_bashpolicy', 'tests.test_githooks'),
}
GUARD = (
    'hk30-3v92.M1',
    'hk30-3v92.M2',
    'hk30-3v92.M3',
    'hk30-3v92.M4',
    'hk30-3v92.C1',
)
