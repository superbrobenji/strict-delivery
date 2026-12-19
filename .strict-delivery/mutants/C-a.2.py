# CI mutant table of Task C-a.2 (the docs suite runs only when strict-delivery.yml does not; tests/ci_changes.py is not a protected path).
# Sized by stream-common lines 84-90 and 100. The rule the table follows: every id is on a guard condition of tests/ci_changes.py (a
# refusal, a fall-back to suite=true or a decision that a path is included; line 84 rule 1). A guard condition of more than one operand has
# one id per operand (a boundary variant or the dropped operand, rule 2); a guard condition of one operand has one id; every distinct
# message the tests compare has one id (line 100). The conditions: the matcher, _matches (:99 one operand, :101 two, :103 two), the empty or special entry of
# _form (:82, two operands, one id each), the include decision of included (:144, one operand), the tail and the stem of an X/** entry (:92, three), the two elifs of read_patterns (:124 and :129, two
# operands each) and its key and entry refusals (:126, :131), the git calls (:178, :181, :184, :189 one operand each, :186 two) and
# the shape of a git result (:167, four), the changed-set guards of _changed that fix round 7 (F-cadr-1, F-cadr-2) made read the whole
# --name-status listing: whole pairs (:191, one operand), the status set (:195, one operand, plus the READ_STATUSES constant, a guard constant: one id
# that widens it), the UTF-8 decode of every entry, a deleted one too (:198), the 3000-entry limit (:201: its boundary and its count of the
# full listing, two ids), the drop of the D entries (:203, two ids: the swapped operand and no drop) and the check that an entry is left after
# the drop (:204); the argv grammar of _parse (:222, :224, :226, :231, :233, one operand each), the exact-type
# refusals of main (:244 two operands, :248 two, :252 five: env is None, env is os.environ, an exact dict, an exact str key, an exact str
# value; :257 two) and the refusal report of main (:280). Not planted, by line 100 (a call, constant, argument or statement that is not
# a condition): the SPECIAL character set, the REF and COMMIT patterns, the git timeout, the loop order and `keep = not negated` of
# included and `negated = entry.startswith("!")` of _form (dropped below). No operand of the conditions above is in the generated matrix of
# test_matcher_generated (its entries are the accepted forms). The killer of each id, read from the test that fails under it:
# test_matcher_generated and test_hand_cases kill the ids of _matches and test_hand_cases ci-ca2-included-match (its row
# `(["**"], "a/b", True)` returns False under the mutation); the hand-written BAD list of test_unknown_pattern_runs_suite the ids
# of _form and ci-ca2-message-unsupported; test_supported_forms_and_the_generator ci-ca2-read-block-on, -read-indent-key, -read-block-paths
# and -read-indent-entry; test_read_patterns_reads_only_the_shape_it_knows ci-ca2-read-key and ci-ca2-read-entry; test_git_failure_runs_suite
# ci-ca2-merge-base-exit, -diff-exit, -merge-base-commit and the four ci-ca2-call-* ids and, by its rows 5.4 (the NUL-termination rows), ci-ca2-diff-nul and
# ci-ca2-diff-nul-end; test_suite_decision ci-ca2-names-empty (row 2.4: an empty listing
# says "no file changed") and the argv pin E10; test_each_status_is_read_or_dropped_as_its_name_decides (E9, E6) ci-ca2-drop-deleted,
# ci-ca2-drop-none (also RealGitTest's deletion and move rows D1, D3 and D7: fix round 6, F-ca2r-1, a deleted name and the old name of a
# rename are never read, so GitHub's undocumented listing of them cannot decide a skip), ci-ca2-names-dropped-empty and
# ci-ca2-message-dropped; test_a_listing_that_is_not_whole_pairs_runs_the_suite (E8) ci-ca2-pairs and ci-ca2-message-pairs;
# test_every_other_status_runs_the_suite (E7) ci-ca2-status-set-in, ci-ca2-status-set-wide and ci-ca2-message-status;
# test_a_deleted_name_that_is_not_utf8_runs_the_suite (E4) ci-ca2-decode-deleted; test_more_than_3000_files_run_the_suite
# ci-ca2-changed-limit (K.1) and ci-ca2-changed-limit-full (K.6, with RealGitTest's E1 and E2) and ci-ca2-message-limit;
# removed ci-ca2-diff-filter (fix round 7): its old text, the `--diff-filter=d` argument, is gone (the diff call has no filter now); the guard
# it stood for, that a deleted name never reaches decide, is the drop of :203, with ci-ca2-drop-none as its id;
# test_output_refusal_fails_closed ci-ca2-main-problem; test_argv_refusals the ids of _parse (ci-ca2-parse-*); of the type refusals of main,
# test_ci_changes_pc1_and_types ci-ca2-main-argv-list, -argv-items, -root-type, -env-none, -env-environ, -env-dict, -env-key, -env-value and
# -git-callable, test_the_default_root_is_the_repository ci-ca2-main-root-none and test_docs_only_and_code_branches ci-ca2-main-git-none.
# dropped ci-ca2-included-order: not a condition (stream-common :84.1, line 100)
# dropped ci-ca2-included-keep: not a condition (stream-common :84.1, line 100)
# dropped ci-ca2-form-negation: not a condition (stream-common :84.1, line 100)
# dropped ci-ca2-form-refusal: every kill is a kill of ci-ca2-form-empty or ci-ca2-form-special (stream-common :83, :84 rule 2)
M = {
    'ci-ca2-matches-exact': ('tests/ci_changes.py', '    if form == "exact":\n        return path == stem\n', '    if form != "exact":\n        return path == stem\n'),
    'ci-ca2-matches-prefix-slash': ('tests/ci_changes.py', 'not path.startswith(stem + "/")', 'not path.startswith(stem)'),
    'ci-ca2-matches-prefix-form': ('tests/ci_changes.py', 'if form.startswith("X/") and', 'if form.endswith("/**") and'),
    'ci-ca2-matches-md-path': ('tests/ci_changes.py', 'not path.endswith(".md")', 'not path.endswith("md")'),
    'ci-ca2-matches-md-form': ('tests/ci_changes.py', 'if form.endswith(".md") and', 'if form.startswith("**") and'),
    'ci-ca2-included-match': ('tests/ci_changes.py', '        if _matches(form, stem, path):\n', '        if not _matches(form, stem, path):\n'),
    'ci-ca2-merge-base-exit': ('tests/ci_changes.py', '    if code != 0:\n        raise _Fallback("git merge-base failed', '    if code == 0:\n        raise _Fallback("git merge-base failed'),
    'ci-ca2-merge-base-commit': ('tests/ci_changes.py', 'if COMMIT.fullmatch(mergebase) is None:', 'if COMMIT.match(mergebase) is None:'),
    'ci-ca2-diff-exit': ('tests/ci_changes.py', '    if code != 0:\n        raise _Fallback("git diff failed', '    if code == 0:\n        raise _Fallback("git diff failed'),
    'ci-ca2-diff-nul': ('tests/ci_changes.py', 'if out and not out.endswith(b"\\0"):', 'if not out.endswith(b"\\0"):'),
    'ci-ca2-diff-nul-end': ('tests/ci_changes.py', 'if out and not out.endswith(b"\\0"):', 'if out:'),
    'ci-ca2-message-unsupported': ('tests/ci_changes.py', '"unsupported pattern %s (it is empty', '"unsupported entry %s (it is empty'),
    'ci-ca2-form-empty': ('tests/ci_changes.py', '    if not body or SPECIAL_RE.search(body):\n', '    if SPECIAL_RE.search(body):\n'),
    'ci-ca2-form-special': ('tests/ci_changes.py', '    if not body or SPECIAL_RE.search(body):\n', '    if not body:\n'),
    'ci-ca2-form-tail': ('tests/ci_changes.py', 'if body.endswith(tail) and stem and', 'if stem and'),
    'ci-ca2-form-stem': ('tests/ci_changes.py', 'body.endswith(tail) and stem and "*"', 'body.endswith(tail) and "*"'),
    'ci-ca2-form-star-stem': ('tests/ci_changes.py', 'and stem and "*" not in stem:', 'and stem:'),
    'ci-ca2-call-tuple': ('tests/ci_changes.py', 'if type(result) is not tuple or len(', 'if len('),
    'ci-ca2-call-length': ('tests/ci_changes.py', 'or len(result) != 2 or', 'or len(result) == 2 or'),
    'ci-ca2-call-shape': ('tests/ci_changes.py', 'or type(result[0]) is not int or', 'or not isinstance(result[0], int) or'),
    'ci-ca2-call-bytes': ('tests/ci_changes.py', ' or type(result[1]) is not bytes:', ':'),
    'ci-ca2-names-empty': ('tests/ci_changes.py', '    if not fields:\n', '    if fields is None:\n'),
    'ci-ca2-pairs': ('tests/ci_changes.py', 'if len(fields) % 2 != 0:', 'if len(fields) % 2 == 0:'),
    'ci-ca2-message-pairs': ('tests/ci_changes.py', '"git diff listed a status without a path or a path without a status"', '"git diff listed a status without a path"'),
    'ci-ca2-message-status': ('tests/ci_changes.py', '"git diff printed the status %s, which is not one of A, D, M or T"', '"git diff printed the status %s, which is not one of A, D, M, T"'),
    'ci-ca2-decode-deleted': ('tests/ci_changes.py', 'listed = [(status, raw.decode("utf-8")) for status, raw in entries]', 'listed = [(status, raw.decode("utf-8", "replace" if status == b"D" else "strict")) for status, raw in entries]'),
    'ci-ca2-changed-limit': ('tests/ci_changes.py', 'if len(listed) > 3000:', 'if len(listed) >= 3000:'),
    'ci-ca2-changed-limit-full': ('tests/ci_changes.py', 'if len(listed) > 3000:', 'if len([entry for entry in listed if entry[0] != b"D"]) > 3000:'),
    'ci-ca2-message-limit': ('tests/ci_changes.py', '"more than 3000 files changed (GitHub\'s', '"more than 3000 files were changed (GitHub\'s'),
    'ci-ca2-drop-deleted': ('tests/ci_changes.py', 'names = [name for status, name in listed if status != b"D"]', 'names = [name for status, name in listed if status == b"D"]'),
    'ci-ca2-drop-none': ('tests/ci_changes.py', 'names = [name for status, name in listed if status != b"D"]', 'names = [name for status, name in listed]'),
    'ci-ca2-names-dropped-empty': ('tests/ci_changes.py', '    if not names:\n', '    if names is None:\n'),
    'ci-ca2-message-dropped': ('tests/ci_changes.py', '"no added, modified or type-changed file (every changed file was deleted)"', '"no added, modified or type-changed file"'),
    # dropped ci-ca2-parse-unknown: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped ci-ca2-parse-twice: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    'ci-ca2-parse-needs-value': ('tests/ci_changes.py', 'if position + 1 >= len(argv):', 'if position + 1 > len(argv):'),
    # dropped ci-ca2-parse-ref: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    'ci-ca2-main-argv-list': ('tests/ci_changes.py', 'if type(argv) is not list or any(', 'if not isinstance(argv, list) or any('),
    'ci-ca2-main-argv-items': ('tests/ci_changes.py', 'any(type(item) is not str for item in argv)', 'any(not isinstance(item, str) for item in argv)'),
    'ci-ca2-main-root-none': ('tests/ci_changes.py', 'if root is not None and type(root) is not str:', 'if type(root) is not str:'),
    'ci-ca2-main-root-type': ('tests/ci_changes.py', 'and type(root) is not str:', 'and not isinstance(root, str):'),
    'ci-ca2-main-env-none': ('tests/ci_changes.py', 'if env is not None and env is not os.environ and not (', 'if env is not os.environ and not ('),
    'ci-ca2-main-env-environ': ('tests/ci_changes.py', 'and env is not os.environ and not (', 'and not ('),
    'ci-ca2-main-env-dict': ('tests/ci_changes.py', 'type(env) is dict and all(', 'isinstance(env, dict) and all('),
    'ci-ca2-main-env-key': ('tests/ci_changes.py', 'all(type(k) is str and', 'all(isinstance(k, str) and'),
    'ci-ca2-main-env-value': ('tests/ci_changes.py', 'and type(v) is str for', 'and isinstance(v, str) for'),
    'ci-ca2-main-git-none': ('tests/ci_changes.py', 'if git is not None and not callable(git):', 'if not callable(git):'),
    'ci-ca2-main-git-callable': ('tests/ci_changes.py', 'and not callable(git):', 'and callable(git):'),
    'ci-ca2-main-problem': ('tests/ci_changes.py', '    if problem:\n', '    if problem is None:\n'),
}
KILL = {
    'ci-ca2-matches-exact': ('tests.test_ci_changes',),
    'ci-ca2-matches-prefix-slash': ('tests.test_ci_changes',),
    'ci-ca2-matches-prefix-form': ('tests.test_ci_changes',),
    'ci-ca2-matches-md-path': ('tests.test_ci_changes',),
    'ci-ca2-matches-md-form': ('tests.test_ci_changes',),
    'ci-ca2-included-match': ('tests.test_ci_changes',),
    'ci-ca2-merge-base-exit': ('tests.test_ci_changes',),
    'ci-ca2-merge-base-commit': ('tests.test_ci_changes',),
    'ci-ca2-diff-exit': ('tests.test_ci_changes',),
    'ci-ca2-diff-nul': ('tests.test_ci_changes',),
    'ci-ca2-diff-nul-end': ('tests.test_ci_changes',),
    'ci-ca2-message-unsupported': ('tests.test_ci_changes',),
    'ci-ca2-form-empty': ('tests.test_ci_changes',),
    'ci-ca2-form-special': ('tests.test_ci_changes',),
    'ci-ca2-form-tail': ('tests.test_ci_changes',),
    'ci-ca2-form-stem': ('tests.test_ci_changes',),
    'ci-ca2-form-star-stem': ('tests.test_ci_changes',),
    'ci-ca2-call-tuple': ('tests.test_ci_changes',),
    'ci-ca2-call-length': ('tests.test_ci_changes',),
    'ci-ca2-call-shape': ('tests.test_ci_changes',),
    'ci-ca2-call-bytes': ('tests.test_ci_changes',),
    'ci-ca2-names-empty': ('tests.test_ci_changes',),
    'ci-ca2-pairs': ('tests.test_ci_changes',),
    'ci-ca2-message-pairs': ('tests.test_ci_changes',),
    'ci-ca2-message-status': ('tests.test_ci_changes',),
    'ci-ca2-decode-deleted': ('tests.test_ci_changes',),
    'ci-ca2-changed-limit': ('tests.test_ci_changes',),
    'ci-ca2-changed-limit-full': ('tests.test_ci_changes',),
    'ci-ca2-message-limit': ('tests.test_ci_changes',),
    'ci-ca2-drop-deleted': ('tests.test_ci_changes',),
    'ci-ca2-drop-none': ('tests.test_ci_changes',),
    'ci-ca2-names-dropped-empty': ('tests.test_ci_changes',),
    'ci-ca2-message-dropped': ('tests.test_ci_changes',),
    'ci-ca2-parse-needs-value': ('tests.test_ci_changes',),
    'ci-ca2-main-argv-list': ('tests.test_ci_changes',),
    'ci-ca2-main-argv-items': ('tests.test_ci_changes',),
    'ci-ca2-main-root-none': ('tests.test_ci_changes',),
    'ci-ca2-main-root-type': ('tests.test_ci_changes',),
    'ci-ca2-main-env-none': ('tests.test_ci_changes',),
    'ci-ca2-main-env-environ': ('tests.test_ci_changes',),
    'ci-ca2-main-env-dict': ('tests.test_ci_changes',),
    'ci-ca2-main-env-key': ('tests.test_ci_changes',),
    'ci-ca2-main-env-value': ('tests.test_ci_changes',),
    'ci-ca2-main-git-none': ('tests.test_ci_changes',),
    'ci-ca2-main-git-callable': ('tests.test_ci_changes',),
    'ci-ca2-main-problem': ('tests.test_ci_changes',),
}
GUARD = ('ci-ca2-matches-exact', 'ci-ca2-matches-prefix-slash', 'ci-ca2-matches-prefix-form', 'ci-ca2-matches-md-path', 'ci-ca2-matches-md-form', 'ci-ca2-included-match', 'ci-ca2-merge-base-exit', 'ci-ca2-merge-base-commit', 'ci-ca2-diff-exit', 'ci-ca2-diff-nul', 'ci-ca2-diff-nul-end', 'ci-ca2-form-empty', 'ci-ca2-form-special', 'ci-ca2-form-tail', 'ci-ca2-form-stem', 'ci-ca2-form-star-stem', 'ci-ca2-call-tuple', 'ci-ca2-call-length', 'ci-ca2-call-shape', 'ci-ca2-call-bytes', 'ci-ca2-names-empty', 'ci-ca2-pairs', 'ci-ca2-decode-deleted', 'ci-ca2-changed-limit', 'ci-ca2-changed-limit-full', 'ci-ca2-drop-deleted', 'ci-ca2-drop-none', 'ci-ca2-names-dropped-empty', 'ci-ca2-parse-needs-value', 'ci-ca2-main-argv-list', 'ci-ca2-main-argv-items', 'ci-ca2-main-root-none', 'ci-ca2-main-root-type', 'ci-ca2-main-env-none', 'ci-ca2-main-env-environ', 'ci-ca2-main-env-dict', 'ci-ca2-main-env-key', 'ci-ca2-main-env-value', 'ci-ca2-main-git-none', 'ci-ca2-main-git-callable', 'ci-ca2-main-problem')
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_ci_changes.TypesTest.test_argv_refusals
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_ci_changes.GitFailureTest.test_a_sha256_merge_base_is_accepted,tests.test_ci_changes.GitFailureTest.test_git_failure_runs_suite,tests.test_ci_changes.MatcherTest.test_supported_forms_and_the_generator,tests.test_ci_changes.NamesTest.test_a_deleted_name_that_is_not_utf8_runs_the_suite,tests.test_ci_changes.NamesTest.test_a_name_that_is_not_utf8_runs_the_suite,tests.test_ci_changes.NamesTest.test_names_generated,tests.test_ci_changes.OutputRefusalTest.test_a_relative_output_path_is_refused,tests.test_ci_changes.OutputRefusalTest.test_output_refusal_fails_closed
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_ci_changes.GitFailureTest.test_a_sha256_merge_base_is_accepted,tests.test_ci_changes.MatcherTest.test_supported_forms_and_the_generator,tests.test_ci_changes.NamesTest.test_a_deleted_name_that_is_not_utf8_runs_the_suite,tests.test_ci_changes.NamesTest.test_names_generated,tests.test_ci_changes.RealGitTest.test_a_code_file_made_a_symlink_skips_the_suite,tests.test_ci_changes.RealGitTest.test_a_deletion_next_to_a_modified_code_file_skips_the_suite,tests.test_ci_changes.RealGitTest.test_a_modified_code_file_skips_the_suite,tests.test_ci_changes.RealGitTest.test_a_move_from_docs_into_a_code_root_skips_the_suite
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_ci_changes.GitFailureTest.test_a_sha256_merge_base_is_accepted,tests.test_ci_changes.MatcherTest.test_supported_forms_and_the_generator,tests.test_ci_changes.NamesTest.test_a_deleted_name_that_is_not_utf8_runs_the_suite,tests.test_ci_changes.NamesTest.test_names_generated,tests.test_ci_changes.RealGitTest.test_a_code_file_made_a_symlink_skips_the_suite,tests.test_ci_changes.RealGitTest.test_a_deletion_next_to_a_modified_code_file_skips_the_suite,tests.test_ci_changes.RealGitTest.test_a_modified_code_file_skips_the_suite,tests.test_ci_changes.RealGitTest.test_a_move_from_docs_into_a_code_root_skips_the_suite
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_ci_changes.GitFailureTest.test_a_sha256_merge_base_is_accepted,tests.test_ci_changes.GitFailureTest.test_git_failure_runs_suite,tests.test_ci_changes.MatcherTest.test_supported_forms_and_the_generator,tests.test_ci_changes.NamesTest.test_a_deleted_name_that_is_not_utf8_runs_the_suite,tests.test_ci_changes.NamesTest.test_a_name_that_is_not_utf8_runs_the_suite,tests.test_ci_changes.NamesTest.test_names_generated,tests.test_ci_changes.OutputRefusalTest.test_a_relative_output_path_is_refused,tests.test_ci_changes.OutputRefusalTest.test_output_refusal_fails_closed
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_ci_changes.GitFailureTest.test_a_sha256_merge_base_is_accepted,tests.test_ci_changes.NamesTest.test_a_deleted_name_that_is_not_utf8_runs_the_suite,tests.test_ci_changes.NamesTest.test_a_name_that_is_not_utf8_runs_the_suite,tests.test_ci_changes.NamesTest.test_names_generated,tests.test_ci_changes.OutputRefusalTest.test_a_relative_output_path_is_refused,tests.test_ci_changes.OutputRefusalTest.test_output_refusal_fails_closed,tests.test_ci_changes.RealGitTest.test_a_code_file_made_a_symlink_skips_the_suite,tests.test_ci_changes.RealGitTest.test_a_deletion_in_a_code_root_runs_the_suite
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_ci_changes.StatusTest.test_every_other_status_runs_the_suite
