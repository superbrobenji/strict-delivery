# Task 3b.2 fix round 4 (review 4: R4-2 to R4-5; a test-only round), CI3 format (the retired CI mutation runner on main).
# Converted by the hooks stream controller 8 from the implementer's par_mutants table ch/hk7-3b2-fix4-mutants.py
# (the killing test classes per id are named there). M4-1..M4-3: one per pin of rows F4-1..F4-3 (R4-2, R4-3, R4-5).
# M4-4..M4-12: row F4-4 (R4-4), one per row with no red evidence in review 4: A2, A5, A8, A12 (hook level), B8, B9,
# V1 (A), V1 (B), V1 (C). M4-10..M4-12 are interpreter-dependent; tests.test_bashpolicy.ConstantsTest
# (test_no_unicode_db_calls) fails on both interpreters, so each is expected KILLED, not SPLIT.

M = {
    # re-pointed (Task 3b.3): `_judged` returns `(lines, root)`
    # dropped M4-5: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # M4-7 removed (stream-common line 76, controller 10): its line moved into _nested_views with R4-1 (3fb7e60), where
    # 3b.2-r41.py's R41-50 plants the same bug (the raw view replaced by the quote-removed one).
    # dropped M4-9: :84.1 and line 100 (call at gates/hooks/pre_bash.py:133, not a condition or guard)
    # dropped M4-10: :84.1 and line 100 (call at gates/hooks/pre_bash.py:133, not a condition or guard)
}
# dropped M4-12: V2-65 cut 1 (message text: bashpolicy.py:748 only picks the reason words printed in the RULE-A compound line, the
# refusal is decided by the lines above it); one id is kept for the line, hk5-fix3b.MB18 in 3b.2.py (F-20261205-4vhh)
KILL = {
    # Fix round 7b (R6c-3, F-20261129-i4mf): one killing module per id (the smallest that kills; ch/hk11-3b2-fix7b-kill.txt).
    # M4-1: tests.test_bashpolicy G3GrammarGeneratedTest.test_G3c_env_unwrap; M4-2: G2NonTokenAliasNameGeneratedTest;
    # M4-6: GlobalCRuleTest.test_c_option_in_text_false; M4-10, M4-11: ConstantsTest.test_no_unicode_db_calls (the mutant's text
    # holds `.isdigit(` / `.isalnum(`, which that test refuses in both modules, on both interpreters).
}
GUARD = (
)
# V2-65 trim (hk12-trim, owner cuts 1, 2, 4 and 5 and the planted-bug drops list): 11 ids before, 11 kept, 0 dropped, 11 on a guard condition (GUARD)
# dropped M4-1: proven 5eaa641b, owner 3b / V2-64
# dropped M4-6: proven 5eaa641b, owner 3b / V2-64
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_bashpolicy.ConstantsTest.test_no_unicode_db_calls,tests.test_bashpolicy.UnicodeEnvNameTest.test_env_operand_unicode_names_give_the_same_line
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_bashpolicy.FixRound4InterpreterRowsTest.test_code_point_as_an_alias_name,tests.test_bashpolicy.G2NonTokenAliasNameGeneratedTest.test_anchors,tests.test_bashpolicy.G2NonTokenAliasNameGeneratedTest.test_listed_names,tests.test_bashpolicy.G2NonTokenAliasNameGeneratedTest.test_seeded_names,tests.test_bashpolicy.WriteTextRefusalsTest.test_version_digits_and_code_points
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_hook_bash_rules.EmptyAliasSubcommandHookTest.test_alias_and_args_plain,tests.test_hook_bash_rules.EmptyAliasSubcommandHookTest.test_alias_plain,tests.test_hook_bash_rules.EmptyAliasSubcommandHookTest.test_chain_plain,tests.test_hook_bash_rules.EmptyAliasSubcommandHookTest.test_dash_C_plain,tests.test_hook_bash_rules.EmptyAliasSubcommandHookTest.test_no_pager_plain
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_hook_bash.CommitTest.test_inherited_env_non_commit_passes,tests.test_hook_bash_actors.InheritedEnvWriteTest.test_A2_0_00,tests.test_hook_bash_actors.InheritedEnvWriteTest.test_A2_0_01,tests.test_hook_bash_actors.InheritedEnvWriteTest.test_A2_0_02,tests.test_hook_bash_actors.InheritedEnvWriteTest.test_A2_0_03,tests.test_hook_bash_actors.InheritedEnvWriteTest.test_A2_1_00,tests.test_hook_bash_actors.InheritedEnvWriteTest.test_A2_1_01,tests.test_hook_bash_actors.InheritedEnvWriteTest.test_A2_1_02
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_hook_bash.InheritedClassesTest.test_LG1_05_agent,tests.test_hook_bash.InheritedClassesTest.test_LG1_05_session,tests.test_hook_bash.InheritedClassesTest.test_LG1_06_agent,tests.test_hook_bash.InheritedClassesTest.test_LG1_06_session,tests.test_hook_bash.InheritedClassesTest.test_LG1_07_agent,tests.test_hook_bash.InheritedClassesTest.test_LG1_07_session,tests.test_hook_bash_actors.StatedLimitHookTest.test_B8_pre_session_shell_alias_of_git
