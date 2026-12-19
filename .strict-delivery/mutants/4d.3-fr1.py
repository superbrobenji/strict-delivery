# Mutant table of the FR-1 fix (F-20261129-4uxf; gates/tools/init.py: `_doctor_layout`, `_ascii_paths`, their calls, and the doctor run of `_run`).
# Owner answer Q-CFG21-1 (a) (2026-11-29); stream-common :84 (fewer planted bugs) and :73. Ids d3-fr1-*; KILL names the fast module that pins the line.
# Rule 1 (per-operand ids only on guard conditions): `_ascii_paths`' character test gets per-operand ids (its boundary operands ' ' and '~', `or`, `any`).
# Rule 4 (no per-operand ids on an operand a generated matrix enumerates): `_doctor_layout`'s pairs are enumerated by the 546-cell key-pair generator
# of tests/test_init_key_pairs.py, so each of its conditions has one id, and the `/` boundary of `inside` has one boundary id (the sibling-prefix cells).
# One id per distinct message (rule: stream-common :70). Rule 5 (a finding fixed with a red-on-parent transcript needs no extra id for the same line)
# is not used: every changed condition has its id.
# GUARD lists the ids of refusal conditions, calls and boundaries; the message ids are not guards.
# Part B (FR-1, apply ends with doctor): d3-ia-* (moved from the c21 patch, trimmed by stream-common :84) and the cause (b) ids
# d3-fr1-28..51 of `_doctor_planned` and its call. Rule 1: the json guard, the exit expression and the note condition are guards
# (per-operand ids); every other condition has one id; one id per distinct message. Rule 4: `_doctor_planned`'s pairs are
# enumerated by the generated rows of tests/test_init_key_pairs.py (test_planned_cells_are_refused and the sibling cells), one id each.
# Dropped from the c21 patch: d3-ia-2, -3, -4 (the json return lines are gone: one exit expression now serves both forms),
# d3-ia-12 (the same message as d3-ia-11, rule: one id per distinct message). Dropped as equivalent: the `"id": safe_text(ln.id)`
# variant (a doctor id holds no character safe_text changes).
# Refresh (stream-common :76): 4d.2's d2-in-930-1 and d2-in-930-2 point at the line `return 0 if ok else 1` of `_run`, which this change
# replaces by `return 0 if ok and res.ok() else 1`; d3-ia-17 and d3-ia-22 re-point them (the controller removes the two 4d.2 ids when it
# merges the trimmed tables). d3-fr1-28..57 follow `_doctor_planned` (57 with its `reported` argument and the `quiet` list).
# Final review round 2 (F-20261206-4nqs, -yjxq, -nx75): D1 no longer returns early, so d3-fr1-24 and -25 (the early return and its plan) are re-pointed
# at the lines that replace it (D1's lines head `conflicts`; `_d1_only`); d3-ia-8..10 are re-pointed at `if not res.ok() and written:` and get operand
# ids d3-fr1-58, -59; d3-fr1-61..63 are the three `if non_ascii:` of the handlers; d3-fr1-65 and -67 are the two changed conditions of the
# review (init.py `if d not in planned_dirs:` and the `hooks_rel` conditional); d3-fr1-66 is dropped as an equivalent (below).
# Final review round 3 (F-20261206-dzkm): `_ascii_paths` no longer raises inside its loop for a non-ASCII `context` beside another non-ASCII key; its
# character test is the helper `_outside_ascii` (also the guard that keeps a non-ASCII context out of the planned writes). Re-pointed (stream-common :76):
# d3-fr1-17..20 (the `if any(...)` line is now the helper's `return any(...)`), d3-fr1-21 (the `if key == "context":` line is now the operand
# `bad[0][0] == "context"`), d3-fr1-22 (the `managed._check_path(value)` line is now `managed._check_path(bad[0][1])`). Added guard ids, per operand with
# boundary variants (stream-common :84): d3-fr1-70..73 for `len(bad) == 1 and ...` (>=, <=, `or`, == 2), d3-fr1-74 and -75 for the context-write guard.
# Final review round 3 (F-20261206-uxf6): d3-fr1-80..92 are the lines of `_over_long` and its call (guards: the two boundary pairs `>`/`>=` and the off-by-one constants, the call, the out-of-root hook
# condition, the `elif`, the root in the joined length; one id per distinct message; one id per other condition); KILL is the generated class TestOverLongPaths of tests/test_init_over_long.py.
# Survivors round (PR #59, CI mutants run 48486205990 on 0dd9a29, pr mode): d3-fr1-46, -56 and -57 SURVIVED against tests.test_init_key_pairs (and tests.test_init,
# tests.test_init_over_long); their KILL is the new module tests.test_init_planned_guards (row G: `.git` without hooks; row C: the `index` cells U-1 refuses). No other id changes.
# tests.test_init_reviews also kills -56 and -57 (controller's step-1 par_mutants run at 0dd9a29: TestPairMatrix.test_pair_matrix on the 10 `index` cells that U-1 refuses and that equal a planned directory); -46 survives it.
# Split of tests/test_init_key_pairs.py (stream-common :94, config 27): All 59 KILL rows that named tests.test_init_key_pairs name the split modules that hold their killing tests (the planned family in tests.test_init_key_pairs_planned, the non-ASCII family in _ascii, test_key_pair_matrix as the three shards _matrix_a/_b/_c); evidence: the proof file for 20 ids, the pr summary of CI run 48486205990 for 36; d3-fr1-49, -50 and -51 had none and were run (par_mutants, both interpreters): all three KILLED by tests.test_init_key_pairs_planned (-51 is the `line()` message of `_doctor_planned`, which the matrix shards do not reach: SURVIVED there), and d3-fr1-85, -87, -89 KILLED by tests.test_init_over_long.
# CUT (stream-common :84.1 and :100, owner 2026-12-10 "cut them"; script ch/c27-scripts/c27_trim.py, run 27 child C33): 101 ids before, 88 kept, 13 dropped: every id whose unit is a call, constant or argument statement that is not a condition, not a guard statement and not a message. Kept per target file: init.py 88 of 101. Conditions, guard statements and message ids keep their ids.
# RESTORED (F-20261210-hs7g, run 28 child C35; D-F1): no id restored in this table; d3-fr1-27 (the argument order of a message) stays dropped, its reason is now :70, a duplicate of the kept d3-fr1-26 (D-27).
M = {
    # re-pointed in FR1-c child 2b-2b (F-20261213-usck, stream-common :76: `_doctor_planned` takes `extra.labelled`, so the call text changed; same mutation): d3-fr1-44, -48, -56, -57
    # No id for the new skip condition `or f[k] in labels` of `quiet` (:84.1, :89): it attributes an object to the line that names it first, it refuses nothing; the red-on-parent transcript mutations/fr1c-usck.md proves it.
    # re-pointed in FR1-c child 2b-2c part 2 (F-20261215-yevn, stream-common :76: `_build` keeps the `_over_long` lines in `over_long` and extends `conflicts` with `_unlabelled(over_long, ...)`, so the old text is gone; same mutation, no over-long line): d3-fr1-84; d3-fr1-90 (its old text ended in `]))`, now `])`)
    # No id for the new function `_unlabelled`, its three calls and its comparison (:84.1, :89, :100): it attributes an object to the line that names it first, it refuses nothing; the red-on-parent transcript mutations/fr1c-yevn.md proves it (119 cells red at d49af71d, the same 119 with `_unlabelled` returning its input).
}
# dropped d3-fr1-66: equivalent: `if True:` for d3-fr1-65's `if d not in planned_dirs:` lets a repeated planned directory into the list twice; _doctor_planned then
# repeats the same line, and _build's `conflicts[:] = dict.fromkeys(conflicts)` (PO2) removes a repeated line, so no test can tell; the `in` variant is the one id of the condition
# (F-20261206-nx75)
KILL = {
}
GUARD = ()
# dropped d3-fr1-14: :84.1 and :100: constant statement, not a condition or a guard (_doctor_layout:583)
# dropped d3-fr1-15: :84.1 and :100: constant statement, not a condition or a guard (_doctor_layout:575)
# dropped d3-fr1-27: :70: duplicate message of d3-fr1-26 (the `%` argument order of the message of `_ascii_paths`:543, whose text d3-fr1-26 keeps; D-27 of F-20261210-hs7g, the argument order is no message of its own)
# dropped d3-ia-5: :84.1 and :100: constant statement, not a condition or a guard (_run:1108)
# dropped d3-ia-6: :84.1 and :100: constant statement, not a condition or a guard (_run:1108)
# dropped d3-ia-7: :84.1 and :100: call statement, not a condition or a guard (_run:1108)
# dropped d3-ia-13: :84.1 and :100: call statement, not a condition or a guard (_run:1115)
# dropped d3-ia-18: :84.1 and :100: loop header statement, not a condition or a guard (_run:1110)
# dropped d3-ia-19: :84.1 and :100: call statement, not a condition or a guard (_run:1111)
# dropped d3-ia-20: :84.1 and :100: call statement, not a condition or a guard (_run:1111)
# dropped d3-ia-21: :84.1 and :100: argument statement, not a condition or a guard (_run:1111)
# dropped d3-fr1-33: :84.1 and :100: constant statement, not a condition or a guard (_doctor_planned:619)
# dropped d3-fr1-89: :84.1 and :100: argument statement, not a condition or a guard (_over_long:650)
# dropped d3-fr1-1: proven e8a238e6, owner 3b / V2-64
# dropped d3-fr1-11: proven e8a238e6, owner 3b / V2-64
# dropped d3-fr1-13: proven e8a238e6, owner 3b / V2-64
# dropped d3-fr1-16: proven e8a238e6, owner 3b / V2-64
# dropped d3-fr1-28: proven e8a238e6, owner 3b / V2-64
# dropped d3-fr1-29: proven e8a238e6, owner 3b / V2-64
# dropped d3-fr1-54: proven e8a238e6, owner 3b / V2-64
# dropped d3-fr1-59: proven e8a238e6, owner 3b / V2-64
# dropped d3-fr1-61: proven e8a238e6, owner 3b / V2-64
# dropped d3-fr1-63: proven e8a238e6, owner 3b / V2-64
# dropped d3-fr1-7: proven e8a238e6, owner 3b / V2-64
# dropped d3-fr1-70: proven e8a238e6, owner 3b / V2-64
# dropped d3-fr1-72: proven e8a238e6, owner 3b / V2-64
# dropped d3-fr1-74: proven e8a238e6, owner 3b / V2-64
# dropped d3-fr1-83: proven e8a238e6, owner 3b / V2-64
# dropped d3-fr1-86: proven e8a238e6, owner 3b / V2-64
# dropped d3-fr1-87: proven e8a238e6, owner 3b / V2-64
# dropped d3-fr1-9: proven e8a238e6, owner 3b / V2-64
# dropped d3-fr1-91: proven ee8ca35f, owner 3b / V2-64
# dropped d3-ia-11: proven ee8ca35f, owner 3b / V2-64
# dropped d3-ia-9: proven ee8ca35f, owner 3b / V2-64
# Kept (not dropped; merge of origin/main a115e78f into config batch 2 (#78), config controller 49 child C138): d3-fr1-48 and d3-fr1-56 keep their M entry, KILL row and GUARD entry; main's `# dropped` lines for them (proven e8a238e6, owner 3b / V2-64) are removed: FR1-c 2b-2b (F-20261213-usck) changed their target lines on the branch after the proof at e8a238e6, so the proof does not cover the lines (fail closed)
# dropped: proven e8a238e6d1f77c9cab9f29ae95f19e9bb41b6931 tests=tests.test_init_key_pairs_matrix_a.TestKeyPairMatrixShardA.test_key_pair_matrix,tests.test_init_key_pairs_matrix_b.TestKeyPairMatrixShardB.test_key_pair_matrix,tests.test_init_key_pairs_matrix_c.TestKeyPairMatrixShardC.test_key_pair_matrix
# dropped: proven ee8ca35f3c8d7a7fcf1e2481c50b160fcc2177ea tests=tests.test_init_reviews.TestD1ListsEveryConflict.test_d1_with_a_raising_later_source_keeps_its_lines,tests.test_init_reviews.TestD1ListsEveryConflict.test_d1_with_an_error_of_a_later_source_keeps_its_lines
# dropped: proven ee8ca35f3c8d7a7fcf1e2481c50b160fcc2177ea tests=tests.test_init_over_long.TestOverLongPaths.test_ol_hook_files
# dropped: proven ee8ca35f3c8d7a7fcf1e2481c50b160fcc2177ea tests=tests.test_init_over_long.TestOverLongPaths.test_ol_matrix,tests.test_init_over_long.TestOverLongPaths.test_ol_planned_file_inside_a_configured_directory,tests.test_init_over_long.TestOverLongPaths.test_ol_probe_shapes
# dropped: proven ee8ca35f3c8d7a7fcf1e2481c50b160fcc2177ea tests=tests.test_init.TestPlanApplyRows.test_apply_prints_status_exactly,tests.test_init.TestStateDirs.test_dirs_existing_and_modes,tests.test_init_migrate.Mig.test_apply_recompute_state_record_conflict,tests.test_init_migrate.Mig.test_apply_recomputes_moves_after_writes_target,tests.test_init_migrate.Mig.test_fresh_init_doctor_green,tests.test_init_migrate.Mig.test_in_a10_workflow_holding_a_reference,tests.test_init_migrate.Mig.test_in_a4_no_host_call_when_false,tests.test_init_migrate.Mig.test_in_a8_protected_missing_note
# dropped: proven ee8ca35f3c8d7a7fcf1e2481c50b160fcc2177ea tests=tests.test_init.TestPlanApplyRows.test_apply_prints_status_exactly,tests.test_init_migrate.Mig.test_apply_recomputes_moves_after_writes_target,tests.test_init_migrate.Mig.test_fresh_init_doctor_green,tests.test_init_migrate.Mig.test_green_apply_prints_no_written_note,tests.test_init_migrate.Mig.test_init_apply_doctor_after_moves_and_host_calls,tests.test_init_migrate.Mig.test_init_apply_ends_with_doctor,tests.test_init_migrate.Mig.test_init_apply_exit_1_when_init_failed_and_doctor_passes,tests.test_init_migrate.Mig.test_init_apply_exit_follows_doctor
# dropped: proven ee8ca35f3c8d7a7fcf1e2481c50b160fcc2177ea tests=tests.test_init.TestStateDirs.test_dirs_existing_and_modes,tests.test_init_migrate.Mig.test_apply_recomputes_moves_after_writes_target,tests.test_init_migrate.Mig.test_in_a10_workflow_holding_a_reference,tests.test_init_migrate.Mig.test_in_a4_no_host_call_when_false,tests.test_init_migrate.Mig.test_in_a8_protected_missing_note,tests.test_init_migrate.Mig.test_in_h4_patch_fails_after_put,tests.test_init_migrate.Mig.test_in_h5_files_stay,tests.test_init_migrate.Mig.test_init_apply_doctor_fail_exit_1_files_stay
# dropped: proven e8a238e6d1f77c9cab9f29ae95f19e9bb41b6931 tests=tests.test_init_migrate.Mig.test_apply_recomputes_moves_after_writes_target,tests.test_init_migrate.Mig.test_init_apply_exit_1_when_init_failed_and_doctor_passes,tests.test_init_migrate.Mig.test_init_apply_json_exit_follows_init_and_doctor,tests.test_init_migrate.Mig.test_json_failure_migrate_apply,tests.test_init_migrate.TestFix2b.test_apply_recomputes_moves_after_writes_target,tests.test_init_migrate.TestFix2b.test_init_apply_exit_1_when_init_failed_and_doctor_passes,tests.test_init_migrate.TestFix2b.test_init_apply_json_exit_follows_init_and_doctor,tests.test_init_migrate.TestFix2b.test_json_failure_migrate_apply
# dropped: proven ee8ca35f3c8d7a7fcf1e2481c50b160fcc2177ea tests=tests.test_init.TestStateDirs.test_dirs_existing_and_modes,tests.test_init_migrate.Mig.test_in_a10_workflow_holding_a_reference,tests.test_init_migrate.Mig.test_in_a4_no_host_call_when_false,tests.test_init_migrate.Mig.test_in_a8_protected_missing_note,tests.test_init_migrate.Mig.test_in_h4_patch_fails_after_put,tests.test_init_migrate.Mig.test_in_h5_files_stay,tests.test_init_migrate.Mig.test_init_apply_doctor_fail_exit_1_files_stay,tests.test_init_migrate.Mig.test_init_apply_doctor_lines_equal_doctor_main
# dropped: proven ee8ca35f3c8d7a7fcf1e2481c50b160fcc2177ea tests=tests.test_init.TestAnswers.test_accepted_texts_kept,tests.test_init.TestAnswers.test_null_maps_mean_empty,tests.test_init.TestAnswersFile.test_answers_path_forms,tests.test_init.TestAnswersFile.test_apply_rereads_answers,tests.test_init.TestBlocks.test_blocks_malformed_variants,tests.test_init.TestBlocks.test_blocks_markers_and_bodies,tests.test_init.TestBlocks.test_blocks_text_states,tests.test_init.TestCiRows.test_ci_pin_states
# dropped: proven ee8ca35f3c8d7a7fcf1e2481c50b160fcc2177ea tests=tests.test_init.TestStateDirs.test_dirs_existing_and_modes,tests.test_init_migrate.Mig.test_apply_recompute_reports_the_move_conflict_alone,tests.test_init_migrate.Mig.test_apply_recompute_state_record_conflict,tests.test_init_migrate.Mig.test_apply_recomputes_moves_after_writes_target,tests.test_init_migrate.Mig.test_gh_missing_fails_closed,tests.test_init_migrate.Mig.test_in_a10_workflow_holding_a_reference,tests.test_init_migrate.Mig.test_in_a12_migrate_failure_exit_1,tests.test_init_migrate.Mig.test_in_a4_no_host_call_when_false
# dropped: proven ee8ca35f3c8d7a7fcf1e2481c50b160fcc2177ea tests=tests.test_init.TestPlanApplyRows.test_apply_prints_status_exactly,tests.test_init_migrate.Mig.test_apply_recompute_state_record_conflict,tests.test_init_migrate.Mig.test_apply_recomputes_moves_after_writes_target,tests.test_init_migrate.Mig.test_fresh_init_doctor_green,tests.test_init_migrate.Mig.test_green_apply_prints_no_written_note,tests.test_init_migrate.Mig.test_init_apply_doctor_after_moves_and_host_calls,tests.test_init_migrate.Mig.test_init_apply_doctor_fail_exit_1_files_stay,tests.test_init_migrate.Mig.test_init_apply_doctor_raises
# dropped: d3-fr1-2: unproven at R-PB cut-over
# dropped: d3-fr1-3: unproven at R-PB cut-over
# dropped: d3-fr1-4: unproven at R-PB cut-over
# dropped: d3-fr1-5: unproven at R-PB cut-over
# dropped: d3-fr1-6: unproven at R-PB cut-over
# dropped: d3-fr1-8: unproven at R-PB cut-over
# dropped: d3-fr1-10: unproven at R-PB cut-over
# dropped: d3-fr1-17: unproven at R-PB cut-over
# dropped: d3-fr1-18: unproven at R-PB cut-over
# dropped: d3-fr1-19: unproven at R-PB cut-over
# dropped: d3-fr1-20: unproven at R-PB cut-over
# dropped: d3-fr1-21: unproven at R-PB cut-over
# dropped: d3-fr1-22: unproven at R-PB cut-over
# dropped: d3-fr1-23: unproven at R-PB cut-over
# dropped: d3-fr1-24: unproven at R-PB cut-over
# dropped: d3-fr1-26: unproven at R-PB cut-over
# dropped: d3-fr1-71: unproven at R-PB cut-over
# dropped: d3-fr1-73: unproven at R-PB cut-over
# dropped: d3-fr1-75: unproven at R-PB cut-over
# dropped: d3-fr1-30: unproven at R-PB cut-over
# dropped: d3-fr1-31: unproven at R-PB cut-over
# dropped: d3-fr1-32: unproven at R-PB cut-over
# dropped: d3-fr1-34: unproven at R-PB cut-over
# dropped: d3-fr1-35: unproven at R-PB cut-over
# dropped: d3-fr1-36: unproven at R-PB cut-over
# dropped: d3-fr1-37: unproven at R-PB cut-over
# dropped: d3-fr1-38: unproven at R-PB cut-over
# dropped: d3-fr1-39: unproven at R-PB cut-over
# dropped: d3-fr1-40: unproven at R-PB cut-over
# dropped: d3-fr1-41: unproven at R-PB cut-over
# dropped: d3-fr1-42: unproven at R-PB cut-over
# dropped: d3-fr1-43: unproven at R-PB cut-over
# dropped: d3-fr1-44: unproven at R-PB cut-over
# dropped: d3-fr1-45: unproven at R-PB cut-over
# dropped: d3-fr1-46: unproven at R-PB cut-over
# dropped: d3-fr1-47: unproven at R-PB cut-over
# dropped: d3-fr1-48: unproven at R-PB cut-over
# dropped: d3-fr1-49: unproven at R-PB cut-over
# dropped: d3-fr1-50: unproven at R-PB cut-over
# dropped: d3-fr1-51: unproven at R-PB cut-over
# dropped: d3-fr1-52: unproven at R-PB cut-over
# dropped: d3-fr1-53: unproven at R-PB cut-over
# dropped: d3-fr1-55: unproven at R-PB cut-over
# dropped: d3-fr1-56: unproven at R-PB cut-over
# dropped: d3-fr1-57: unproven at R-PB cut-over
# dropped: d3-fr1-58: unproven at R-PB cut-over
# dropped: d3-fr1-62: unproven at R-PB cut-over
# dropped: d3-fr1-65: unproven at R-PB cut-over
# dropped: d3-fr1-67: unproven at R-PB cut-over
# dropped: d3-fr1-80: unproven at R-PB cut-over
# dropped: d3-fr1-81: unproven at R-PB cut-over
# dropped: d3-fr1-82: unproven at R-PB cut-over
# dropped: d3-fr1-84: unproven at R-PB cut-over
# dropped: d3-fr1-85: unproven at R-PB cut-over
# dropped: d3-fr1-88: unproven at R-PB cut-over
