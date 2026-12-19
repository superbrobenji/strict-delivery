# Task 3b.2-F narrowing, part 2b (killing-test group; stream bash, hooks controller 18, implementer hk18-p1): the planted bugs of the
# input checks, bool nodes and message nodes that no table of Task 3b.2 held (F-20261210-aqtb, F-20261205-ezmy, F-20261205-zgmy).
# CImut format (tests/ci_mutants.py docstring): M, KILL and GUARD (every id on a condition or a refusal; the four message ids are
# not guard ids). The old text of each id occurs once at 8ef7cbf and differs from its new text; every id is unique across the
# tables.
# Node -> id map of F-20261205-zgmy (bashpolicy.py lines of 1bc094b -> text; the ids are of this table unless named):
#   :383 todo.extend(... _fold(seen_view) ...)  -> hk4-fix3.P2 (3b.2.py; its mutation changes that node)
#   :490 n += 2 if words[n] in _VALUE_OPTIONS   -> F2b.G1
#   :571 n_flag's `word.startswith("-")`       -> F2b.B1 (F-20261205-ezmy)
#   :595 named = argv_C if argv_C is not None   -> F2b.G2
#   :598 where = p.cwd if named is None ...     -> CV-task-M34 (3b.2-cover.py; its mutation changes that node)
#   :620 if "git" in toks / :621 ... if t in aliases (_alias_names_after_git) -> F2b.G3, F2b.G4
#   :657 if value.startswith("!") (shell_alias_texts) -> F2b.G5 (the two other `if value.startswith("!")` nodes: _reached_texts has
#        CV-B638-1; expansion_c_option's is the equivalent hk5-fix3a.F20, dropped in 3b.2.py)
#   :734 call = git_call(scan, aliases) if scan.plain else None -> F2b.G6
#   :765 shell = value.startswith("!")          -> F2b.B2 (F-20261205-ezmy)
#   :800 the surrogateescape comprehension      -> no node at 8ef7cbf (the comprehension has no condition since F-20261129-usi6)
#   :853 if not isinstance(result, Result) (commit_refusals) -> F2b.G7 (the push list's copy of the line is Task 3b.3's)
#   pre_bash.py :148 if not (is_commit or is_write) -> F2b.G9;  :94 `if name in ctx.env` -> hk5-fix3a.F2 (3b.2.py; its mutation changes it)
#   messages :461 env option -> F2b.G12; :466 env operand -> F2b.G13; :608 target comprehension -> hk3-fb.D2 (3b.2.py);
#   :747 the -c line -> F2b.G10; :821 the commit compound line -> F2b.G11; :845 the gates line -> hk3-fb.D4 and hk3-fb.D5 (3b.2.py)
# The input checks of F-20261210-aqtb: _check_aliases in effective_words -> F2b.CA1 (the ids of _check_framework were dropped as proven).
# dropped F2b.CS1 equivalent: shellscan._check_str(text, "text") in text_refusals; with only `text` bad (bytes, None, int, list, a str subclass) the next use of text (_nested_views, shellscan.scan) raises the same TypeError("text must be str, not <type>"); probe on both interpreters: 0 of 10 cases differ
# dropped F2b.CS2 equivalent: shellscan._check_str(text, "text") in effective_words, the same probe (0 of 5 cases differ)
# dropped F2b.CS3 equivalent: shellscan._check_str(text, "text") in c_option_in_text (the tuple of views calls shellscan.scan(text) first), 0 of 5 cases differ
# dropped F2b.CS4 equivalent: shellscan._check_str(text, "text") in commit_refusals (effective_words, reached after the Policy, run_gates and stop checks, raises the same error), 0 of 5 cases differ
M = {
 # dropped F2b.CF1: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
 # dropped F2b.CF2: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
 'F2b.G3': ('gates/lib/bashpolicy.py',
            '        toks = _runs(view)\n        if "git" in toks:\n            out.extend(',
            '        toks = _runs(view)\n        if True:\n            out.extend('),
 'F2b.G4': ('gates/lib/bashpolicy.py',
            'out.extend(t for t in toks[toks.index("git") + 1:] if t in aliases)',
            'out.extend(t for t in toks[toks.index("git") + 1:])'),
 'F2b.G13': ('gates/lib/bashpolicy.py',
             '"FAIL hook.bash.not-git: env operand %s is refused; %s" % (safe_text(name), _WAY))',
             '"FAIL hook.bash.not-git: env operand %s is refused; %s" % ("", _WAY))')}
KILL = {
 'F2b.G3': ('tests.test_bashpolicy',),
 'F2b.G4': ('tests.test_bashpolicy',),
 'F2b.G13': ('tests.test_bashpolicy',)}
GUARD = ('F2b.G3', 'F2b.G4')
# dropped F2b.G10: proven 7717261c, owner 3b / V2-64
# dropped F2b.G2: proven 7717261c, owner 3b / V2-64
# dropped F2b.G5: proven 7717261c, owner 3b / V2-64
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_bashpolicy.P2bKillingTest.test_n_flag_reads_only_words_that_start_with_a_dash
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_bashpolicy.AliasExpansionTest.test_shell_alias_members,tests.test_bashpolicy.AliasExpansionTest.test_shell_alias_through_an_alias_cycle_ends,tests.test_bashpolicy.AliasExpansionTest.test_shell_alias_through_an_alias_is_read_by_the_text_checks,tests.test_bashpolicy.AliasExpansionTest.test_shell_alias_through_an_alias_keeps_the_n_flag_and_is_refused,tests.test_bashpolicy.AliasExpansionTest.test_shell_alias_with_a_commit_word_is_refused_on_a_clean_tree,tests.test_bashpolicy.AliasExpansionTest.test_shell_alias_with_a_split_commit_word_or_alias_name
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_bashpolicy.EffectiveWordsTest.test_bad_aliases,tests.test_bashpolicy.ExactTypesFunctionsTest.test_exact_types_yes_row_pins,tests.test_bashpolicy.ExactTypesRound4dTest.test_policy_aliases_reader_relation,tests.test_bashpolicy.V1Round4dTest.test_v1_effective_words
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_bashpolicy.P2bKillingTest.test_a_value_option_of_an_alias_expansion_skips_its_value
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_bashpolicy.CommitRefusalsTest.test_compound,tests.test_bashpolicy.WcProgramsRunningAStringTest.test_WC_generated_git_members
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_bashpolicy.EnvOperandsThenOptionGeneratedTest.test_anchors,tests.test_bashpolicy.EnvOperandsThenOptionGeneratedTest.test_option_after_an_operand
# dropped: proven 4b1fadb584a52d43d680b1f8ac8ee392f9d32ebb tests=tests.test_bashpolicy.EnvOperandThenOptionGeneratedTest.test_anchors,tests.test_bashpolicy.G1RuleAGeneratedTest.test_exhaustive_A_x_D,tests.test_bashpolicy.G1RuleAGeneratedTest.test_second_seed,tests.test_bashpolicy.G1RuleAGeneratedTest.test_seeded,tests.test_bashpolicy.G2AliasGeneratedTest.test_V1_dicts_x_V4,tests.test_bashpolicy.G2AliasGeneratedTest.test_cycles_end,tests.test_bashpolicy.G2AliasGeneratedTest.test_seeded_chains,tests.test_bashpolicy.P2aRefWritesTest.test_W1_plain_forms_are_not_refused_by_rule_a
# dropped: proven 4b1fadb584a52d43d680b1f8ac8ee392f9d32ebb tests=tests.test_bashpolicy.WayOutTailTest.test_gates_error_lines
# dropped: proven 4b1fadb584a52d43d680b1f8ac8ee392f9d32ebb tests=tests.test_bashpolicy.P2bKillingTest.test_a_command_that_is_neither_a_commit_nor_a_write_has_no_lines_and_no_root,tests.test_bashpolicy.ScCdStdinHookTest.test_SC5_through_the_hook
