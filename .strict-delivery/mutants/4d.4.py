# Mutant table of Task 4d.4 part A1 (doctor's per-run read-once reader, config.load_read, the plugin manifest read once and
# non-blocking; stream-common :70, :73, :76, :84, :92, :100). Per-operand ids on every guard condition this part adds (a refusal,
# a type check, a path check), with boundary variants only (an exact-type check also gets the `isinstance` boundary: a subclass
# must be refused); one hand-picked id for every other condition; one id per distinct new message (the changed end of the text,
# so a test that matches the message by its start does not hide it). Calls, constants and arguments that are not conditions
# get no id (:100). Run by CI (the retired CI mutation runner), never by hand.
# Part A2 (ids 4d4-a2-*; the optional `read=` reader of gate_schema.check, index.render and Store.load, and the yamlsub helpers
# need_read, read_via and load_read): the same rules. The `read is None` selectors (by path or through the reader) are conditions
# that are not guards: one id each. doctor.py's A2 lines (the reader handed on, `_lib_read`) add no condition.
# Part A3 (ids 4d4-a3-*; the hook files and the architecture file read once through the run's reader: `_Reader.at`, `_hook_read`,
# githooks `_state` and status_result's `read=`, decisions `_regular_file_text`'s `read=`, index `_architecture`'s refusal): the
# same rules. Guard ids: the exact type of `base`, the hooks directory of neither base, the descriptor is a regular file, the exact
# type of the bytes, `read` is None or callable (five operand ids), the reader's refusal; the `read is None` selectors and the
# absent-file condition are conditions that are not guards: one id each. Old ids 4d4-a1-10 and -11 are re-pointed (the memo key
# is now `slot`); 4d.3 d3-dr-255-1 and 4d-mutants d3-dr-514-2 are re-pointed (`_has_header` and `_hooks_installed` take the reader).
# Part C1 (id 4d4-c1-1; the plan folders' handoffs of `index.render` read through the run's reader: `_tree_handoffs`' refusal of
# the reader, F-20261128-76jn; same rules): one guard id, the `YamlError` handler. The `read` passed on (`_specs_and_plans`,
# `_tree_handoffs`, `_regular_file_text`) is an argument, no condition (:100); the `read is None` selector and the exact-type
# checks are 4d4-a2-*/-a3-* (`need_read`, `_regular_file_text`); the handler's message equals the architecture read's (4d4-a3-20
# stands). The ck53 tests (doctor.context rows) add no production code and so no id. No old id changed text (git grep -F on
# index.py and doctor.py in .strict-delivery/mutants/: only 4d4-a2-21 and 4d4-a3-20, both still matching once).
M = {
    # doctor._Reader.bytes: the exact type of rel, the normalised path, the memo
    # dropped 4d4-a1-10: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped 4d4-a1-11: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # doctor._Reader.manifest
    # doctor._config_reason: the texts of the config read at the check
    # config.load_read
    # plugin.manifest: the descriptor is a regular file; plugin._require_dict
    # yamlsub.need_read: read is None or callable (operands, boundary variants), its message
    # yamlsub.read_via: an absent file, the exact type of the bytes, the two messages
    # Store.load, gate_schema: by path or through the reader
    # dropped 4d4-a2-12: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped 4d4-a2-13: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped 4d4-a2-17: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped 4d4-a2-18: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped 4d4-a2-19: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped 4d4-a2-20: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped 4d4-a2-21: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # Task 4d.4 part A3: hook files and the architecture file through the run's reader
    # dropped 4d4-a3-6: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped 4d4-a3-9: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped 4d4-a3-19: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # Task 4d.4 part C1: the plan folders' handoffs through the run's reader
    # Task 4d.4 LOW commit (reviews 2 and 3): exact types (F-20261212-mycy), the parent text (-pmdf), the reader's bases (-z4da), the hook handler (-68fb)
    # dropped 4d4-low-6: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped 4d4-low-7: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped 4d4-low-8: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped 4d4-low-12: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # round 6 (F-20261212-639t): yamlsub._need_callable, the refusal of a non-callable reader of read_via and load_read
}
KILL = {
}
GUARD = ()
# dropped 4d4-a1-1: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-a1-12: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-a1-14: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-a1-16: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-a1-17: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-a1-18: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-a1-2: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-a1-20: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-a1-21: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-a1-22: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-a1-23: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-a1-24: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-a1-25: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-a1-26: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-a1-27: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-a1-28: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-a1-29: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-a1-3: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-a1-30: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-a1-31: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-a1-32: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-a1-4: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-a1-5: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-a1-6: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-a1-7: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-a1-8: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-a2-1: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-a2-10: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-a2-11: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-a2-14: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-a2-15: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-a2-16: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-a2-2: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-a2-3: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-a2-4: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-a2-5: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-a2-6: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-a2-7: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-a2-8: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-a2-9: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-a3-1: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-a3-10: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-a3-11: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-a3-12: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-a3-13: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-a3-14: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-a3-15: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-a3-16: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-a3-17: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-a3-18: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-a3-20: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-a3-3: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-a3-4: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-a3-7: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-a3-8: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-c1-1: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-low-1: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-low-10: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-low-14: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-low-15: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-low-2: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-low-3: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-low-4: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-low-5: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-low-9: proven e8a238e6, owner 3b / V2-64
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_doctor_bytes.DoctorBytesTest.test_f4_a_str_subclass_framework_dir_goes_to_the_plugin_each_time_and_an_exact_str_is_read_once
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_doctor_bytes.DoctorBytesTest.test_a1_fifo_swapped_into_plugin_json_after_the_check_does_not_block,tests.test_doctor_bytes.DoctorBytesTest.test_a1_plugin_json_fifo_present_before_the_run_is_refused_by_the_stat,tests.test_doctor_bytes.DoctorBytesTest.test_a1_plugin_json_opened_once_per_run,tests.test_doctor_bytes.DoctorBytesTest.test_a1_reader_manifest_read_once_and_refusal_remembered,tests.test_doctor_bytes.DoctorBytesTest.test_a1_symlinked_plugin_json_is_still_followed,tests.test_doctor_bytes.DoctorBytesTest.test_a2_record_integers_of_4300_and_4301_digits_give_one_verdict,tests.test_doctor_bytes.DoctorBytesTest.test_a2_record_name_holding_u_a7c0_gives_one_verdict_and_is_opened_once,tests.test_doctor_bytes.DoctorBytesTest.test_c1_a_plan_folder_name_of_invalid_utf8_bytes_gives_one_verdict
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_doctor_bytes.DoctorBytesTest.test_a1_config_states_at_the_check
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_doctor_bytes.DoctorBytesTest.test_a1_reader_refuses_paths_that_are_not_normalised
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_doctor_bytes.DoctorBytesTest.test_a3_reader_at_reads_below_a_base_once_and_refuses_what_is_not_a_path
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_doctor_bytes.DoctorBytesTest.test_a3_the_hooks_reader_refuses_a_directory_that_is_neither_below_the_root_nor_the_common_dir
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_doctor_bytes.DoctorBytesTest.test_z4da_the_reader_takes_only_the_root_or_the_common_dir_as_a_base
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_doctor_path_matrix.DoctorPathMatrixTest.test_pm_matrix_failing_cells_are_the_open_cells,tests.test_doctor_path_matrix.DoctorPathMatrixTest.test_pm_matrix_windows_recorded
