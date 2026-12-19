# CI2 mutant table (stream-common :70 as narrowed by the owner on 2026-11-28). Per-operand ids only in risky code of
# tests/helpers.py (git, make_repo, cached_history, _make_repo_slow, _fast_path_ok, _private_root and _template_root,
# _overlaps, _umask; the env checks of _fast_path_ok are gone since CI2b.8), one mutant per distinct message there; elsewhere
# (_exact, _key_ok, the lock objects) one hand-picked mutant per condition. Refuse-more only (SAFETY, stream-common :65).
# Excluded operands (each lets a refused input through), F-20261128-jkth's new lines in git: the `str` type and the
# `k`/`v` value arguments of the two new _exact calls, `env.items()` and the `for` loop over it. The operands excluded
# before this round are listed in task-CI2-table-report.md (SAFETY RULE: operands left out).
# Excluded operands, F-20261128-n9fa's changed lines: in make_repo's `tempfile.mkdtemp(prefix="t", dir=root)` the `dir`
# argument dropped or pointed elsewhere (the template would lie outside the template root, so the overlap refusal no
# longer covers it: a refused target let through); in _fast_path_ok's PATH check the `not`, `all` (for `any`), the `""`
# default (for an absolute text), `os.pathsep` (for another separator) and its `return False` (each lets a PATH whose
# lookup is not in the key through to the fast path). _umask is risky code: its lock keeps ci2-umask-lock-null (not an
# equivalent mutant: UmaskThreadTest kills it).
# F-20261128-fwtc's lines (_user_git_files_absent, _USER_GIT_FILES and its call in _fast_path_ok) and F-20261128-w5wd's
# line in GitIsolatedTestCase.setUp were removed by CI2b.8 (the sandbox identity check, .strict-delivery/mutants/CI2b.8.py,
# covers both jobs); their excluded operands went with them. F-20261128-2srf's line in _key_ok: `bool` put back in the
# type set (it would accept a refused key).
# Refreshed by CI2b.8 (stream-common :76): ids whose line is gone are dropped below, each with its reason; one is re-pointed.
# dropped ci2-ch-key-git-dropped: its line is gone (CI2b.8: the GIT_* environment left the history key)
# dropped ci2-ch-key-git-unsorted: its line is gone (CI2b.8: the GIT_* environment left the history key)
# dropped ci2-ch-key-git-values-dropped: its line is gone (CI2b.8: the GIT_* environment left the history key)
# dropped ci2-ch-key-key-dropped: its line changed (CI2b.8); the same mutant on the new line is ci2b8-ch-key-key
# dropped ci2-ch-key-path-dropped: its line changed (CI2b.8); the same mutant on the new line is ci2b8-ch-key-path
# dropped ci2-ch-key-umask-dropped: its line changed (CI2b.8); the same mutant on the new line is ci2b8-ch-key-umask
# dropped ci2-make-repo-key-git-dropped: its line is gone (CI2b.8: the GIT_* environment left the template key)
# dropped ci2-make-repo-key-git-unsorted: its line is gone (CI2b.8: the GIT_* environment left the template key)
# dropped ci2-make-repo-key-git-values-dropped: its line is gone (CI2b.8: the GIT_* environment left the template key)
# dropped ci2-make-repo-key-path-dropped: its line changed (CI2b.8); the same mutant on the new line is ci2b8-make-repo-key-path
# dropped ci2-make-repo-key-text-dropped: its line changed (CI2b.8); the same mutant on the new line is ci2b8-make-repo-key-text
# dropped ci2-make-repo-key-umask-dropped: its line changed (CI2b.8); the same mutant on the new line is ci2b8-make-repo-key-umask
# dropped ci2-fast-path-env-always-slow: its line is gone (CI2b.8: _ISOLATED_GIT_ENV removed); the same job, the sandbox check always refusing, is ci2b8-fast-path-not-in-sandbox
# dropped ci2-fast-path-shaping-always-slow: its line is gone (CI2b.8: _REPO_SHAPING removed); the same job is ci2b8-fast-path-not-in-sandbox and ci2b8-names-list-short
# dropped ci2-isolated-global-key: its line is gone (CI2b.8: _ISOLATED_GIT_ENV removed); the GIT_CONFIG_GLOBAL check is ci2b8-global-compare
# dropped ci2-isolated-global-value: its line is gone (CI2b.8: _ISOLATED_GIT_ENV removed); the GIT_CONFIG_GLOBAL check is ci2b8-global-compare
# dropped ci2-isolated-nosystem-key: its line is gone (CI2b.8: _ISOLATED_GIT_ENV removed); the GIT_CONFIG_NOSYSTEM check is ci2b8-nosystem-value
# dropped ci2-isolated-nosystem-value: its line is gone (CI2b.8: _ISOLATED_GIT_ENV removed); the same mutant on the new check is ci2b8-nosystem-value
# dropped ci2-user-files-absent-slow: its function is gone (CI2b.8: _user_git_files_absent removed; a file in HOME is ci2b8-home-listdir-parent's check)
# dropped ci2-user-files-always-slow: its line is gone (CI2b.8: the _user_git_files_absent() call removed from _fast_path_ok)
# dropped ci2-user-files-attributes-name: its line is gone (CI2b.8: _USER_GIT_FILES removed)
# dropped ci2-user-files-final-slow: its function is gone (CI2b.8: _user_git_files_absent removed)
# dropped ci2-user-files-home-unset-slow: its function is gone (CI2b.8: _user_git_files_absent removed; HOME unset is refused by ci2b8-home-compare's check)
# dropped ci2-user-files-ignore-name: its line is gone (CI2b.8: _USER_GIT_FILES removed)
# dropped ci2-user-files-isabs-arg: its function is gone (CI2b.8: _user_git_files_absent removed; a relative HOME is refused by ci2b8-home-compare's check)
# dropped ci2-user-files-xdg-always: its function is gone (CI2b.8: _user_git_files_absent removed; the XDG_CONFIG_HOME check in _in_sandbox has no refuse-more operand, see CI2b.8.py's excluded operands)
# re-pointed ci2-fast-path-oserror-class: its old text now also occurs in _in_sandbox (2 occurrences); the old text now starts at _fast_path_ok's device check, so it names the same handler only
# dropped ci2-ch-dest-fn: same message as ci2-ch-dest-name (owner 2026-11-28: one mutant per distinct message in a risky function)
# dropped ci2-ch-mkdtemp-prefix: equivalent: no code reads a history directory's name (cached_history reaches it only through the path _HISTORIES holds, by os.listdir and os.path.join), and mkdtemp makes a fresh name whatever the prefix inside the private history root, which holds nothing else
# dropped ci2-exact-msg-actual-type: _exact is not risky code: one hand-picked mutant for its one condition (ci2-exact-raises-valueerror)
# dropped ci2-exact-msg-expected-type: _exact is not risky code: one hand-picked mutant for its one condition (ci2-exact-raises-valueerror)
# dropped ci2-exact-msg-fn-dropped: _exact is not risky code: one hand-picked mutant for its one condition (ci2-exact-raises-valueerror)
# dropped ci2-exact-msg-name-dropped: _exact is not risky code: one hand-picked mutant for its one condition (ci2-exact-raises-valueerror)
# dropped ci2-fast-path-path-default-relative: equivalent: the `""` default for "x" is relative too, so an unset PATH is refused either way
# dropped ci2-git-arg-fn: same message as ci2-git-arg-name (owner 2026-11-28: one mutant per distinct message in a risky function)
# dropped ci2-git-arg-index: same message as ci2-git-arg-name (owner 2026-11-28: one mutant per distinct message in a risky function)
# dropped ci2-git-check-fn: same message as ci2-git-check-name (owner 2026-11-28: one mutant per distinct message in a risky function)
# dropped ci2-git-env-fn: same message as ci2-git-env-name (owner 2026-11-28: one mutant per distinct message in a risky function)
# dropped ci2-git-env-key-fn: same message as ci2-git-env-key-name (owner 2026-11-28: one mutant per distinct message in a risky function; ci2-git-env-key-name is itself dropped by CImut T4, cut 5, below)
# dropped ci2-git-env-value-fn: same message as ci2-git-env-value-name (owner 2026-11-28: one mutant per distinct message in a risky function; ci2-git-env-value-name is itself dropped by CImut T4, cut 5, below)
# dropped ci2-git-root-fn: same message as ci2-git-root-name (owner 2026-11-28: one mutant per distinct message in a risky function)
# dropped ci2-history-lock-null: lock objects are not risky code and hold no condition: one hand-picked lock mutant (ci2-template-lock-null)
# dropped ci2-key-ok-bool-dropped: its operand is gone (F-20261128-2srf: bool is no longer in the type set)
# dropped ci2-key-ok-int-dropped: _key_ok is not risky code: its type-set condition keeps ci2-key-ok-str-dropped
# dropped ci2-key-ok-none-dropped: _key_ok is not risky code: its type-set condition keeps ci2-key-ok-str-dropped
# dropped ci2-key-ok-or-and: _key_ok is not risky code: its two conditions keep ci2-key-ok-str-dropped and ci2-key-ok-tuple-only-empty
# dropped ci2-make-repo-config-fn: same message as ci2-make-repo-config-name (owner 2026-11-28: one mutant per distinct message in a risky function)
# dropped ci2-make-repo-copy-symlinks: equivalent: a template is made only by _make_repo_slow inside a test's sandbox (_in_sandbox: no GIT_* name but GIT_CONFIG_NOSYSTEM=1 and GIT_CONFIG_GLOBAL, the fixture file holding only maintenance.auto=false and gc.auto=0, so no GIT_TEMPLATE_DIR and no system config; HOME empty), and git init plus the two records hold no symlink, so symlinks=True and False copy the same tree
# dropped ci2-make-repo-template-mkdir-dropped: its line is gone (F-20261128-n9fa: the template directory is made by mkdtemp)
# dropped ci2-make-repo-template-mkdtemp-prefix: equivalent: no code reads a template's name, and mkdtemp makes a fresh name whatever the prefix
# dropped ci2-make-repo-template-name: its line is gone (F-20261128-n9fa); the old naming was ci2-make-repo-template-name-reused (itself dropped by CImut T4, cut 5, below)
# dropped ci2-make-repo-tmp-fn: same message as ci2-make-repo-tmp-name (owner 2026-11-28: one mutant per distinct message in a risky function)
# dropped ci2-private-root-chmod-path: equivalent: for every entry the handler can remove its fn is os.unlink or os.rmdir, which need write permission on the parent only, never on the entry; for an unreadable directory fn is os.open or os.scandir and the handler fails the same way whatever mode it sets (a finding of its own)
# dropped ci2-umask-probe-value: equivalent: the probe value is in force only between the two os.umask calls under _UMASK_LOCK; _umask returns the first call's value and puts it back with the second whatever the probe is, and no helper creates a file inside that window
# dropped ci2-user-files-oserror-dropped: no subject: _user_git_files_absent was removed by CI2b.8 (90bd86e)
# dropped ci2-user-files-valueerror-dropped: no subject: _user_git_files_absent was removed by CI2b.8 (90bd86e)
M = {
}
KILL = {
}
GUARD = (
)
# V2-65 trim (CImut T4, owner cuts 1, 2, 4 and 5 and the planted-bug drops list): 75 ids before, 68 kept, 7 dropped, 43 on a guard condition (GUARD)
# dropped ci2-ch-facts-index: V2-65 cut 1 (non-guard condition; kept ci2-ch-facts-shared) at tests/helpers.py:342
# dropped ci2-git-env-key-name: V2-65 cut 5 (F-20261128-jkth)
# dropped ci2-git-env-value-name: V2-65 cut 5 (F-20261128-jkth)
# dropped ci2-make-repo-template-mkdtemp-dir-missing: V2-65 cut 5 (F-20261128-n9fa)
# dropped ci2-make-repo-template-name-reused: V2-65 cut 5 (F-20261128-n9fa)
# dropped ci2-make-repo-text-default: V2-65 cut 1 (non-guard condition; kept ci2-make-repo-text-none-case) at tests/helpers.py:283
# dropped ci2-overlaps-eq-le: V2-65 cut 2 (non-boundary comparison ==-><=)
# dropped ci2-ch-build-raise-class: proven 5eaa641b, owner 3b / V2-64
# dropped ci2-ch-copy-file-follows: proven 5eaa641b, owner 3b / V2-64
# dropped ci2-ch-copy-first-name-only: proven e8a238e6, owner 3b / V2-64
# dropped ci2-ch-copy-isdir-always: proven 5eaa641b, owner 3b / V2-64
# dropped ci2-ch-histories-get: proven 5eaa641b, owner 3b / V2-64
# dropped ci2-ch-histories-stored: proven 5eaa641b, owner 3b / V2-64
# dropped ci2-ch-hit-check: proven 5eaa641b, owner 3b / V2-64
# dropped ci2-ch-key-raise-class: proven e8a238e6, owner 3b / V2-64
# dropped ci2-ch-mkdtemp-dir: proven 5eaa641b, owner 3b / V2-64
# dropped ci2-ch-overlap-always: proven e8a238e6, owner 3b / V2-64
# dropped ci2-ch-slow-facts: proven 5eaa641b, owner 3b / V2-64
# dropped ci2-exact-raises-valueerror: proven 5eaa641b, owner 3b / V2-64
# dropped ci2-history-root-initial: proven 5eaa641b, owner 3b / V2-64
# dropped ci2-key-ok-str-dropped: proven e8a238e6, owner 3b / V2-64
# dropped ci2-key-ok-tuple-only-empty: proven 5eaa641b, owner 3b / V2-64
# dropped ci2-make-repo-copy-names: proven 5eaa641b, owner 3b / V2-64
# dropped ci2-make-repo-overlap-always: proven 5eaa641b, owner 3b / V2-64
# dropped ci2-make-repo-template-check: proven 5eaa641b, owner 3b / V2-64
# dropped ci2-make-repo-template-config: proven e8a238e6, owner 3b / V2-64
# dropped ci2-make-repo-template-get: proven 5eaa641b, owner 3b / V2-64
# dropped ci2-private-root-atexit-dropped: proven 5eaa641b, owner 3b / V2-64
# dropped ci2-private-root-first-call: proven 5eaa641b, owner 3b / V2-64
# dropped ci2-private-root-holder-append: proven 5eaa641b, owner 3b / V2-64
# dropped ci2-private-root-prefix-arg: proven 5eaa641b, owner 3b / V2-64
# dropped ci2-private-root-rmtree-onerror: proven 5eaa641b, owner 3b / V2-64
# dropped ci2-template-root-holder: proven e8a238e6, owner 3b / V2-64
# dropped ci2-template-root-initial: proven e8a238e6, owner 3b / V2-64
# dropped ci2-umask-restore-dropped: proven 5eaa641b, owner 3b / V2-64
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_helpers_fixture.ExactTypeTest.test_e3_bool_key_never_shares_an_int_keys_history,tests.test_helpers_fixture.HistoryTemplateTest.test_f11_builds_once_per_key,tests.test_helpers_fixture.HistoryTemplateTest.test_f5_copies_share_nothing,tests.test_helpers_fixture.HistoryTemplateTest.test_f5_mutating_a_copy_leaves_the_template_and_others,tests.test_helpers_fixture.HistoryTemplateTest.test_f6_f7_order_free_and_removed_at_exit,tests.test_helpers_fixture.HistoryTemplateTest.test_h5_history_and_template_directories_are_never_a_target,tests.test_helpers_fixture.SandboxTest.test_f4_two_tests_in_one_process_share_one_template_and_one_history,tests.test_helpers_fixture.SandboxTest.test_s2_f_3cbb_members_pass_under_inherited_git_names
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_helpers_fixture.HistoryTemplateTest.test_f11_builds_once_per_key,tests.test_helpers_fixture.HistoryTemplateTest.test_f5_copies_share_nothing,tests.test_helpers_fixture.HistoryTemplateTest.test_f5_mutating_a_copy_leaves_the_template_and_others,tests.test_helpers_fixture.HistoryTemplateTest.test_f6_f7_order_free_and_removed_at_exit,tests.test_helpers_fixture.HistoryTemplateTest.test_h5_history_and_template_directories_are_never_a_target,tests.test_helpers_fixture.SandboxTest.test_f4_two_tests_in_one_process_share_one_template_and_one_history,tests.test_helpers_fixture.SandboxTest.test_s2_f_3cbb_members_pass_under_inherited_git_names,tests.test_helpers_fixture.SandboxTest.test_s2_the_fast_path_runs_under_every_documented_name_inherited
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_helpers_fixture.ExactTypeTest.test_e3_cached_history_build_message_names_the_type
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_helpers_fixture.HistoryTemplateTest.test_f11_keeps_mtimes_and_a_same_size_edit_is_seen
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_helpers_fixture.HistorySymlinkTest.test_nested_symlink_to_a_directory
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_helpers_fixture.ExactTypeTest.test_e3_cached_history_dest
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_helpers_fixture.HistoryTemplateTest.test_f11_facts_are_a_copy
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_helpers_fixture.ExactTypeTest.test_e3_bool_key_never_shares_an_int_keys_history,tests.test_helpers_fixture.ExactTypeTest.test_e3_cached_history_key
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_helpers_fixture.HistoryTemplateTest.test_h5_history_and_template_directories_are_never_a_target,tests.test_helpers_fixture.OverlapMatrixTest.test_h5_filesystem_root_contains_every_root,tests.test_helpers_fixture.OverlapMatrixTest.test_h5_pair_matrix
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_helpers_fixture.EquivalenceTest.test_f4_path_is_part_of_the_template_key,tests.test_helpers_fixture.ExactTypeTest.test_e3_bool_key_never_shares_an_int_keys_history,tests.test_helpers_fixture.FailedBuildTest.test_f1_a_failed_build_under_another_key_leaves_the_next_builds_alone,tests.test_helpers_fixture.FailedBuildTest.test_f1_a_failed_build_under_the_same_key_leaves_the_next_builds_alone,tests.test_helpers_fixture.FailedBuildTest.test_f7_the_root_with_a_half_built_template_is_removed_at_exit,tests.test_helpers_fixture.FailedBuildTest.test_h8_an_entry_at_the_old_name_is_never_written_into_or_copied_from,tests.test_helpers_fixture.FastPathProbeTest.test_print_fast_path_verdict,tests.test_helpers_fixture.HistoryTemplateTest.test_f11_builds_once_per_key
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_helpers_fixture.EquivalenceTest.test_f4_path_is_part_of_the_template_key,tests.test_helpers_fixture.ExactTypeTest.test_e3_bool_key_never_shares_an_int_keys_history,tests.test_helpers_fixture.FailedBuildTest.test_f1_a_failed_build_under_another_key_leaves_the_next_builds_alone,tests.test_helpers_fixture.FailedBuildTest.test_f1_a_failed_build_under_the_same_key_leaves_the_next_builds_alone,tests.test_helpers_fixture.FailedBuildTest.test_f7_the_root_with_a_half_built_template_is_removed_at_exit,tests.test_helpers_fixture.FailedBuildTest.test_h8_an_entry_at_the_old_name_is_never_written_into_or_copied_from,tests.test_helpers_fixture.FastPathProbeTest.test_print_fast_path_verdict,tests.test_helpers_fixture.HistoryTemplateTest.test_f11_builds_once_per_key
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_helpers_fixture.SurvivorTest.test_g1_an_oserror_of_the_probes_ends_as_the_slow_path
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_helpers_fixture.EquivalenceTest.test_f4_path_is_part_of_the_template_key,tests.test_helpers_fixture.ExactTypeTest.test_e3_bool_key_never_shares_an_int_keys_history,tests.test_helpers_fixture.FailedBuildTest.test_f1_a_failed_build_under_another_key_leaves_the_next_builds_alone,tests.test_helpers_fixture.FailedBuildTest.test_f1_a_failed_build_under_the_same_key_leaves_the_next_builds_alone,tests.test_helpers_fixture.FailedBuildTest.test_f7_the_root_with_a_half_built_template_is_removed_at_exit,tests.test_helpers_fixture.FailedBuildTest.test_h8_an_entry_at_the_old_name_is_never_written_into_or_copied_from,tests.test_helpers_fixture.FastPathProbeTest.test_print_fast_path_verdict,tests.test_helpers_fixture.HistoryTemplateTest.test_f11_builds_once_per_key
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_helpers_fixture.EquivalenceTest.test_f4_path_is_part_of_the_template_key,tests.test_helpers_fixture.ExactTypeTest.test_e3_bool_key_never_shares_an_int_keys_history,tests.test_helpers_fixture.FailedBuildTest.test_f1_a_failed_build_under_another_key_leaves_the_next_builds_alone,tests.test_helpers_fixture.FailedBuildTest.test_f1_a_failed_build_under_the_same_key_leaves_the_next_builds_alone,tests.test_helpers_fixture.FailedBuildTest.test_f7_the_root_with_a_half_built_template_is_removed_at_exit,tests.test_helpers_fixture.FailedBuildTest.test_h8_an_entry_at_the_old_name_is_never_written_into_or_copied_from,tests.test_helpers_fixture.FastPathProbeTest.test_print_fast_path_verdict,tests.test_helpers_fixture.HistoryTemplateTest.test_f11_builds_once_per_key
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_helpers_fixture.EquivalenceTest.test_f4_path_is_part_of_the_template_key,tests.test_helpers_fixture.ExactTypeTest.test_e3_bool_key_never_shares_an_int_keys_history,tests.test_helpers_fixture.FailedBuildTest.test_f1_a_failed_build_under_another_key_leaves_the_next_builds_alone,tests.test_helpers_fixture.FailedBuildTest.test_f1_a_failed_build_under_the_same_key_leaves_the_next_builds_alone,tests.test_helpers_fixture.FailedBuildTest.test_f7_the_root_with_a_half_built_template_is_removed_at_exit,tests.test_helpers_fixture.FailedBuildTest.test_h8_an_entry_at_the_old_name_is_never_written_into_or_copied_from,tests.test_helpers_fixture.FastPathProbeTest.test_print_fast_path_verdict,tests.test_helpers_fixture.HistoryTemplateTest.test_f11_builds_once_per_key
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_helpers_fixture.ExactTypeTest.test_e1_git_args
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_helpers_fixture.ExactTypeTest.test_e1_git_check
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_helpers_fixture.ExactTypeTest.test_e1_git_env
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_helpers_fixture.OptionalLocksTest.test_l1_explicit_env_wins
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_helpers_fixture.MemberOracleTest.test_member10_gate_streams_real_index_bytes,tests.test_helpers_fixture.MemberOracleTest.test_member12_drift_lib_probe,tests.test_helpers_fixture.MemberOracleTest.test_member13_drift_cli_snapshot,tests.test_helpers_fixture.MemberOracleTest.test_member14_gate_drift_rows_snapshot,tests.test_helpers_fixture.MemberOracleTest.test_member1_gate_index_snapshot,tests.test_helpers_fixture.MemberOracleTest.test_member2_hook_entry_snapshot,tests.test_helpers_fixture.MemberOracleTest.test_member3_claims_lib_index_state,tests.test_helpers_fixture.MemberOracleTest.test_member4_gitinfo_dirty_paths_index_bytes
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_helpers_fixture.MemberOracleTest.test_member10_gate_streams_real_index_bytes,tests.test_helpers_fixture.MemberOracleTest.test_member12_drift_lib_probe,tests.test_helpers_fixture.MemberOracleTest.test_member13_drift_cli_snapshot,tests.test_helpers_fixture.MemberOracleTest.test_member14_gate_drift_rows_snapshot,tests.test_helpers_fixture.MemberOracleTest.test_member1_gate_index_snapshot,tests.test_helpers_fixture.MemberOracleTest.test_member2_hook_entry_snapshot,tests.test_helpers_fixture.MemberOracleTest.test_member3_claims_lib_index_state,tests.test_helpers_fixture.MemberOracleTest.test_member4_gitinfo_dirty_paths_index_bytes
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_helpers_fixture.MemberOracleTest.test_member10_gate_streams_real_index_bytes,tests.test_helpers_fixture.MemberOracleTest.test_member12_drift_lib_probe,tests.test_helpers_fixture.MemberOracleTest.test_member13_drift_cli_snapshot,tests.test_helpers_fixture.MemberOracleTest.test_member14_gate_drift_rows_snapshot,tests.test_helpers_fixture.MemberOracleTest.test_member1_gate_index_snapshot,tests.test_helpers_fixture.MemberOracleTest.test_member2_hook_entry_snapshot,tests.test_helpers_fixture.MemberOracleTest.test_member3_claims_lib_index_state,tests.test_helpers_fixture.MemberOracleTest.test_member4_gitinfo_dirty_paths_index_bytes
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_helpers_fixture.ExactTypeTest.test_e1_git_root
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_helpers_fixture.HistoryTemplateTest.test_h7_history_root_is_private_and_outside_the_checkout
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_helpers_fixture.EquivalenceTest.test_f4_path_is_part_of_the_template_key,tests.test_helpers_fixture.FailedBuildTest.test_f1_a_failed_build_under_another_key_leaves_the_next_builds_alone,tests.test_helpers_fixture.FailedBuildTest.test_f1_a_failed_build_under_the_same_key_leaves_the_next_builds_alone,tests.test_helpers_fixture.FailedBuildTest.test_f7_the_root_with_a_half_built_template_is_removed_at_exit,tests.test_helpers_fixture.FailedBuildTest.test_h8_an_entry_at_the_old_name_is_never_written_into_or_copied_from,tests.test_helpers_fixture.FastPathProbeTest.test_print_fast_path_verdict,tests.test_helpers_fixture.InheritedEnvTest.test_g1_generated_environments_equal_a_slow_build,tests.test_helpers_fixture.InputDomainTest.test_h5_template_directory_is_never_a_target
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_helpers_fixture.ExactTypeTest.test_e2_make_repo_config
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_helpers_fixture.InputDomainTest.test_h5_template_directory_is_never_a_target,tests.test_helpers_fixture.OverlapMatrixTest.test_h5_filesystem_root_contains_every_root,tests.test_helpers_fixture.OverlapMatrixTest.test_h5_pair_matrix
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_helpers_fixture.IsolationTest.test_f5_mutating_a_copy_leaves_the_template_and_others,tests.test_helpers_fixture.IsolationTest.test_f8_same_size_edit_right_after_is_seen,tests.test_helpers_fixture.IsolationTest.test_f9_maintenance_on_both_paths,tests.test_helpers_fixture.MemberOracleTest.test_member10_gate_streams_real_index_bytes,tests.test_helpers_fixture.MemberOracleTest.test_member11_self_adoption_hooks_listing,tests.test_helpers_fixture.MemberOracleTest.test_member12_drift_lib_probe,tests.test_helpers_fixture.MemberOracleTest.test_member13_drift_cli_snapshot,tests.test_helpers_fixture.MemberOracleTest.test_member14_gate_drift_rows_snapshot
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_helpers_fixture.SurvivorTest.test_f3_the_slow_path_commits_the_callers_config
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_helpers_fixture.EquivalenceTest.test_f4_path_is_part_of_the_template_key,tests.test_helpers_fixture.FailedBuildTest.test_f1_a_failed_build_under_another_key_leaves_the_next_builds_alone,tests.test_helpers_fixture.FailedBuildTest.test_f1_a_failed_build_under_the_same_key_leaves_the_next_builds_alone,tests.test_helpers_fixture.FailedBuildTest.test_h8_an_entry_at_the_old_name_is_never_written_into_or_copied_from,tests.test_helpers_fixture.FastPathProbeTest.test_print_fast_path_verdict,tests.test_helpers_fixture.InputDomainTest.test_h5_template_directory_is_never_a_target,tests.test_helpers_fixture.SandboxTest.test_f1_a_copy_starts_no_git_and_equals_the_slow_build,tests.test_helpers_fixture.SandboxTest.test_f4_two_tests_in_one_process_share_one_template_and_one_history
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_helpers_fixture.EquivalenceTest.test_f2_config_variants,tests.test_helpers_fixture.HistoryTemplateTest.test_k1_numeric_text_4300_and_4301_digits,tests.test_helpers_fixture.HistoryTemplateTest.test_k2_unicode_code_point_whose_category_differs,tests.test_helpers_fixture.InputDomainTest.test_k1_numeric_text_4300_and_4301_digits,tests.test_helpers_fixture.InputDomainTest.test_k2_unicode_code_point_whose_category_differs
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_helpers_fixture.ExactTypeTest.test_e2_make_repo_tmp
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_helpers_fixture.FastPathProbeTest.test_print_fast_path_verdict,tests.test_helpers_fixture.SandboxTest.test_s2_the_fast_path_runs_under_every_documented_name_inherited,tests.test_helpers_fixture.UmaskTest.test_f4_umask_is_part_of_both_keys,tests.test_helpers_fixture.XdgIsolationTest.test_w1_inherited_xdg_config_home_is_absent_and_both_fast_paths_run
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_helpers_fixture.SurvivorTest.test_h5_a_sibling_sharing_a_roots_name_is_not_an_overlap
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_helpers_fixture.PrivateRootRemoveTest.test_f7_a_read_only_directory_with_a_file_is_removed_at_exit
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_helpers_fixture.SurvivorTest.test_f7_h7_a_tempdir_reached_through_a_link_keeps_the_real_roots
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_helpers_fixture.SurvivorTest.test_f6_two_threads_making_the_first_repository_of_one_key_build_it_once
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_helpers_fixture.InputDomainTest.test_h7_template_lives_in_a_private_temp_directory
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_helpers_fixture.UmaskThreadTest.test_umask_reads_from_threads_leave_the_umask_alone
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_helpers_fixture.UmaskTest.test_f4_umask_cached_history_both_orders,tests.test_helpers_fixture.UmaskTest.test_f4_umask_is_part_of_both_keys,tests.test_helpers_fixture.UmaskTest.test_f4_umask_make_repo_both_orders
