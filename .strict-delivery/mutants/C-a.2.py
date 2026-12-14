# CI mutant table of Task C-a.2 (the docs suite runs only when strict-delivery.yml does not; tests/ci_changes.py is not a protected path).
# Sized by stream-common lines 84-90 and 100: per-operand ids only on the matcher's guard conditions (the order of include and exclude, the
# `!` handling, the `**` prefix and suffix tests, the `.md` suffix), boundary variants only; one id on each of the three fallback conditions
# that decide the exit of a git call or the shape of its output; one id for the refusal message. Not planted, by line 100 (a call, constant
# or argument that is not a condition) and line 84 rule 4 (the generated matrix of test_matcher_generated already enumerates the refusal
# condition of _form and the forms of the real lists): the SPECIAL character set, the REF and COMMIT patterns, the git timeout, the argv
# grammar and the type checks of main (tests.test_ci_changes TypesTest holds their rows).
M = {
    'ci-ca2-included-order': ('tests/ci_changes.py', '    for entry in patterns:\n        negated, form, stem = _form(entry)\n', '    for entry in reversed(patterns):\n        negated, form, stem = _form(entry)\n'),
    'ci-ca2-included-keep': ('tests/ci_changes.py', '            keep = not negated\n', '            keep = negated\n'),
    'ci-ca2-form-negation': ('tests/ci_changes.py', 'negated = entry.startswith("!")', 'negated = entry.endswith("!")'),
    'ci-ca2-matches-exact': ('tests/ci_changes.py', '    if form == "exact":\n        return path == stem\n', '    if form != "exact":\n        return path == stem\n'),
    'ci-ca2-matches-prefix-slash': ('tests/ci_changes.py', 'not path.startswith(stem + "/")', 'not path.startswith(stem)'),
    'ci-ca2-matches-prefix-form': ('tests/ci_changes.py', 'if form.startswith("X/") and', 'if form.endswith("/**") and'),
    'ci-ca2-matches-md-path': ('tests/ci_changes.py', 'not path.endswith(".md")', 'not path.endswith("md")'),
    'ci-ca2-matches-md-form': ('tests/ci_changes.py', 'if form.endswith(".md") and', 'if form.startswith("**") and'),
    'ci-ca2-merge-base-exit': ('tests/ci_changes.py', '    if code != 0:\n        raise _Fallback("git merge-base failed', '    if code < 0:\n        raise _Fallback("git merge-base failed'),
    'ci-ca2-diff-exit': ('tests/ci_changes.py', '    if code != 0:\n        raise _Fallback("git diff failed', '    if code < 0:\n        raise _Fallback("git diff failed'),
    'ci-ca2-diff-nul': ('tests/ci_changes.py', 'if out and not out.endswith(b"\\0"):', 'if not out.endswith(b"\\0"):'),
    'ci-ca2-message-unsupported': ('tests/ci_changes.py', '"unsupported pattern %s (it is empty', '"unsupported entry %s (it is empty'),
}
KILL = {
    'ci-ca2-included-order': ('tests.test_ci_changes',),
    'ci-ca2-included-keep': ('tests.test_ci_changes',),
    'ci-ca2-form-negation': ('tests.test_ci_changes',),
    'ci-ca2-matches-exact': ('tests.test_ci_changes',),
    'ci-ca2-matches-prefix-slash': ('tests.test_ci_changes',),
    'ci-ca2-matches-prefix-form': ('tests.test_ci_changes',),
    'ci-ca2-matches-md-path': ('tests.test_ci_changes',),
    'ci-ca2-matches-md-form': ('tests.test_ci_changes',),
    'ci-ca2-merge-base-exit': ('tests.test_ci_changes',),
    'ci-ca2-diff-exit': ('tests.test_ci_changes',),
    'ci-ca2-diff-nul': ('tests.test_ci_changes',),
    'ci-ca2-message-unsupported': ('tests.test_ci_changes',),
}
GUARD = (
    'ci-ca2-included-order',
    'ci-ca2-included-keep',
    'ci-ca2-form-negation',
    'ci-ca2-matches-exact',
    'ci-ca2-matches-prefix-slash',
    'ci-ca2-matches-prefix-form',
    'ci-ca2-matches-md-path',
    'ci-ca2-matches-md-form',
    'ci-ca2-merge-base-exit',
    'ci-ca2-diff-exit',
    'ci-ca2-diff-nul',
)
