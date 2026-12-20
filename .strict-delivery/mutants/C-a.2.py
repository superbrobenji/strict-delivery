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
    # dropped ci-ca2-parse-unknown: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped ci-ca2-parse-twice: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped ci-ca2-parse-ref: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
}
KILL = {
}
GUARD = ()
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_ci_changes.TypesTest.test_argv_refusals
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_ci_changes.GitFailureTest.test_a_sha256_merge_base_is_accepted,tests.test_ci_changes.GitFailureTest.test_git_failure_runs_suite,tests.test_ci_changes.MatcherTest.test_supported_forms_and_the_generator,tests.test_ci_changes.NamesTest.test_a_deleted_name_that_is_not_utf8_runs_the_suite,tests.test_ci_changes.NamesTest.test_a_name_that_is_not_utf8_runs_the_suite,tests.test_ci_changes.NamesTest.test_names_generated,tests.test_ci_changes.OutputRefusalTest.test_a_relative_output_path_is_refused,tests.test_ci_changes.OutputRefusalTest.test_output_refusal_fails_closed
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_ci_changes.GitFailureTest.test_a_sha256_merge_base_is_accepted,tests.test_ci_changes.MatcherTest.test_supported_forms_and_the_generator,tests.test_ci_changes.NamesTest.test_a_deleted_name_that_is_not_utf8_runs_the_suite,tests.test_ci_changes.NamesTest.test_names_generated,tests.test_ci_changes.RealGitTest.test_a_code_file_made_a_symlink_skips_the_suite,tests.test_ci_changes.RealGitTest.test_a_deletion_next_to_a_modified_code_file_skips_the_suite,tests.test_ci_changes.RealGitTest.test_a_modified_code_file_skips_the_suite,tests.test_ci_changes.RealGitTest.test_a_move_from_docs_into_a_code_root_skips_the_suite
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_ci_changes.GitFailureTest.test_a_sha256_merge_base_is_accepted,tests.test_ci_changes.MatcherTest.test_supported_forms_and_the_generator,tests.test_ci_changes.NamesTest.test_a_deleted_name_that_is_not_utf8_runs_the_suite,tests.test_ci_changes.NamesTest.test_names_generated,tests.test_ci_changes.RealGitTest.test_a_code_file_made_a_symlink_skips_the_suite,tests.test_ci_changes.RealGitTest.test_a_deletion_next_to_a_modified_code_file_skips_the_suite,tests.test_ci_changes.RealGitTest.test_a_modified_code_file_skips_the_suite,tests.test_ci_changes.RealGitTest.test_a_move_from_docs_into_a_code_root_skips_the_suite
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_ci_changes.GitFailureTest.test_a_sha256_merge_base_is_accepted,tests.test_ci_changes.GitFailureTest.test_git_failure_runs_suite,tests.test_ci_changes.MatcherTest.test_supported_forms_and_the_generator,tests.test_ci_changes.NamesTest.test_a_deleted_name_that_is_not_utf8_runs_the_suite,tests.test_ci_changes.NamesTest.test_a_name_that_is_not_utf8_runs_the_suite,tests.test_ci_changes.NamesTest.test_names_generated,tests.test_ci_changes.OutputRefusalTest.test_a_relative_output_path_is_refused,tests.test_ci_changes.OutputRefusalTest.test_output_refusal_fails_closed
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_ci_changes.GitFailureTest.test_a_sha256_merge_base_is_accepted,tests.test_ci_changes.NamesTest.test_a_deleted_name_that_is_not_utf8_runs_the_suite,tests.test_ci_changes.NamesTest.test_a_name_that_is_not_utf8_runs_the_suite,tests.test_ci_changes.NamesTest.test_names_generated,tests.test_ci_changes.OutputRefusalTest.test_a_relative_output_path_is_refused,tests.test_ci_changes.OutputRefusalTest.test_output_refusal_fails_closed,tests.test_ci_changes.RealGitTest.test_a_code_file_made_a_symlink_skips_the_suite,tests.test_ci_changes.RealGitTest.test_a_deletion_in_a_code_root_runs_the_suite
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_ci_changes.StatusTest.test_every_other_status_runs_the_suite
# dropped: ci-ca2-matches-exact: unproven at R-PB cut-over
# dropped: ci-ca2-matches-prefix-slash: unproven at R-PB cut-over
# dropped: ci-ca2-matches-prefix-form: unproven at R-PB cut-over
# dropped: ci-ca2-matches-md-path: unproven at R-PB cut-over
# dropped: ci-ca2-matches-md-form: unproven at R-PB cut-over
# dropped: ci-ca2-included-match: unproven at R-PB cut-over
# dropped: ci-ca2-merge-base-exit: unproven at R-PB cut-over
# dropped: ci-ca2-merge-base-commit: unproven at R-PB cut-over
# dropped: ci-ca2-diff-exit: unproven at R-PB cut-over
# dropped: ci-ca2-diff-nul: unproven at R-PB cut-over
# dropped: ci-ca2-diff-nul-end: unproven at R-PB cut-over
# dropped: ci-ca2-message-unsupported: unproven at R-PB cut-over
# dropped: ci-ca2-form-empty: unproven at R-PB cut-over
# dropped: ci-ca2-form-special: unproven at R-PB cut-over
# dropped: ci-ca2-form-tail: unproven at R-PB cut-over
# dropped: ci-ca2-form-stem: unproven at R-PB cut-over
# dropped: ci-ca2-form-star-stem: unproven at R-PB cut-over
# dropped: ci-ca2-call-tuple: unproven at R-PB cut-over
# dropped: ci-ca2-call-length: unproven at R-PB cut-over
# dropped: ci-ca2-call-shape: unproven at R-PB cut-over
# dropped: ci-ca2-call-bytes: unproven at R-PB cut-over
# dropped: ci-ca2-names-empty: unproven at R-PB cut-over
# dropped: ci-ca2-pairs: unproven at R-PB cut-over
# dropped: ci-ca2-message-pairs: unproven at R-PB cut-over
# dropped: ci-ca2-message-status: unproven at R-PB cut-over
# dropped: ci-ca2-decode-deleted: unproven at R-PB cut-over
# dropped: ci-ca2-changed-limit: unproven at R-PB cut-over
# dropped: ci-ca2-changed-limit-full: unproven at R-PB cut-over
# dropped: ci-ca2-message-limit: unproven at R-PB cut-over
# dropped: ci-ca2-drop-deleted: unproven at R-PB cut-over
# dropped: ci-ca2-drop-none: unproven at R-PB cut-over
# dropped: ci-ca2-names-dropped-empty: unproven at R-PB cut-over
# dropped: ci-ca2-message-dropped: unproven at R-PB cut-over
# dropped: ci-ca2-parse-needs-value: unproven at R-PB cut-over
# dropped: ci-ca2-main-argv-list: unproven at R-PB cut-over
# dropped: ci-ca2-main-argv-items: unproven at R-PB cut-over
# dropped: ci-ca2-main-root-none: unproven at R-PB cut-over
# dropped: ci-ca2-main-root-type: unproven at R-PB cut-over
# dropped: ci-ca2-main-env-none: unproven at R-PB cut-over
# dropped: ci-ca2-main-env-environ: unproven at R-PB cut-over
# dropped: ci-ca2-main-env-dict: unproven at R-PB cut-over
# dropped: ci-ca2-main-env-key: unproven at R-PB cut-over
# dropped: ci-ca2-main-env-value: unproven at R-PB cut-over
# dropped: ci-ca2-main-git-none: unproven at R-PB cut-over
# dropped: ci-ca2-main-git-callable: unproven at R-PB cut-over
# dropped: ci-ca2-main-problem: unproven at R-PB cut-over
