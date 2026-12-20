# Task 6R.2-F (descriptor-rooted managed writes): the changed and added conditions of gates/lib/managed.py, planted per
# operand on the guard conditions (refusal, path and platform checks: owner rule 1 of 2026-11-29) and one id per distinct
# message; GUARD lists the guard ids (the message ids and the ASCII case table were dropped as proven).
# The lines of scripts/release.py this task changes are in 6R.2.py.
M = {
    # dropped F02: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped F03: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped F07: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped F08: the os.dup call, a descriptor copy that is neither a condition nor a guard statement (:84.1, line 100)
    # dropped F09: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped F10: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped F11: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped F16: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped F19: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped F20: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped F23: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped F25: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped F26: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped F27: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped F28: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped F29: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped F31: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped F32: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped F38: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped F40: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
}
GUARD = ()
KILL = {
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
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_managed.DescriptorTests.test_exact_types
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_managed.ApplyTests.test_apply_accepts_plan_output_other_style_lines,tests.test_managed.ApplyTests.test_apply_big_text,tests.test_managed.ApplyTests.test_apply_block_final_newline_rule,tests.test_managed.ApplyTests.test_apply_block_outside_kept,tests.test_managed.ApplyTests.test_apply_closes_descriptors,tests.test_managed.ApplyTests.test_apply_crash_leaves_no_partial,tests.test_managed.ApplyTests.test_apply_existing_mode_read_through_descriptor,tests.test_managed.ApplyTests.test_apply_fsyncs
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_managed.DescriptorTests.test_platform_without_dir_fd_is_refused_by_name
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_managed.ApplyTests.test_apply_accepts_plan_output_other_style_lines,tests.test_managed.ApplyTests.test_apply_big_text,tests.test_managed.ApplyTests.test_apply_block_final_newline_rule,tests.test_managed.ApplyTests.test_apply_block_outside_kept,tests.test_managed.ApplyTests.test_apply_closes_descriptors,tests.test_managed.ApplyTests.test_apply_crash_leaves_no_partial,tests.test_managed.ApplyTests.test_apply_existing_mode_read_through_descriptor,tests.test_managed.ApplyTests.test_apply_fsyncs
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_managed.DescriptorTests.test_write_refuses_a_root_that_is_not_a_directory_not_through_a_link,tests.test_managed.PlanTests.test_plan_symlinked_root
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_docmove.RootRefusalTest.test_m1_root_refused_at_the_write,tests.test_docmove.RootRefusalTest.test_x1_root_refused_at_a_later_write
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_managed.DescriptorTests.test_write_at_exact_refuses_a_variant_target_and_a_listed_variant_parent
# dropped: proven f769e1f18a8675a44ec06410095f8594b7bf1f2d tests=tests.test_managed.ApplyTests.test_apply_existing_mode_read_through_descriptor,tests.test_managed.ApplyTests.test_plan_absent_parent_not_created_under_race
