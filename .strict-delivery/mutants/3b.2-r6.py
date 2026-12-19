M = {
    # Task 3b.2 fix round 6 (hooks stream controller 10; decision D11: a shell word at any position, after any prefix, with no
    # `-c` cluster and no script operand after it reads stdin), gates/lib/bashpolicy.py: _after_shell and _stdin_shell.
    # One entry per operand of every added or changed line (stream-common line 70: bashpolicy parses user command text). The
    # killing tests follow each entry as "K <class> (<tests>)"; KILL names the module (all in tests.test_bashpolicy).
    # No new message string: the RULE-A line is the existing one. _SHELLS, _SHELL_VARIABLES, _REDIRECTS and
    # _SHELL_VALUE_OPTIONS are unchanged lines (ids R41-65 to R41-99, R41-161 and R41-162 of 3b.2-r41.py keep them; V2-65 cut 4
    # trimmed them to R41-65, R41-94, R41-161 and R41-82 to R41-93, see the end of 3b.2-r41.py).
    # Dropped as equivalent: the annotation `states: set` (no runtime effect) and the name `_skip` of the unpacking in the
    # `any(...)` and `_value` of the partition (unused names, no behaviour reads them). Every other generated operand
    # mutant is listed and was killed.
    # --- _after_shell: the skipped word (a redirection's target or an option value)
    # K tests.test_bashpolicy.R6StdinShellTest (test_invariants_of_the_replaced_code, test_V1_digits)
    # R6-2 to R6-6 re-pointed with more context (fix round 7a): the U2 branch added a second `return False, operand, forced`
    # K tests.test_bashpolicy.R6StdinShellTest (test_invariants_of_the_replaced_code: `bash > g x`)
    # K tests.test_bashpolicy.R6StdinShellTest (test_invariants_of_the_replaced_code: `bash > g`; test_S5_option_with_a_value)
    # K tests.test_bashpolicy.R6StdinShellTest (test_invariants_of_the_replaced_code: `bash x > g`)
    # K tests.test_bashpolicy.R6StdinShellTest (test_invariants_of_the_replaced_code: `bash x > g`)
    # K tests.test_bashpolicy.R6StdinShellTest (test_invariants_of_the_replaced_code: `bash -s x > g`)
    # --- _after_shell: a redirection
    # K tests.test_bashpolicy.R6StdinShellTest (test_invariants_of_the_replaced_code, test_V1_digits)
    # dropped R6-8: :84.1 and line 100 (constant at gates/lib/bashpolicy.py:380, not a condition or guard)
    # K tests.test_bashpolicy.R6StdinShellTest (test_invariants_of_the_replaced_code: `bash > g`)
    # dropped R6-9: :84.1 and line 100 (constant at gates/lib/bashpolicy.py:380, not a condition or guard)
    # K tests.test_bashpolicy.R6StdinShellTest (test_invariants_of_the_replaced_code: `bash > g`)
    # dropped R6-10: :84.1 and line 100 (constant at gates/lib/bashpolicy.py:380, not a condition or guard)
    # K tests.test_bashpolicy.R6StdinShellTest (test_invariants_of_the_replaced_code: `bash x > g`)
    # dropped R6-11: :84.1 and line 100 (constant at gates/lib/bashpolicy.py:380, not a condition or guard)
    # K tests.test_bashpolicy.R6StdinShellTest (test_invariants_of_the_replaced_code: `bash x > g`)
    # dropped R6-12: :84.1 and line 100 (constant at gates/lib/bashpolicy.py:380, not a condition or guard)
    # K tests.test_bashpolicy.R6StdinShellTest (test_invariants_of_the_replaced_code: `bash -s x > g`)
    # --- _after_shell: an option word
    # K tests.test_bashpolicy.R6StdinShellTest (test_S5_dash_s, test_S2_generated_prefix_chains)
    # K tests.test_bashpolicy.R6StdinShellTest (test_S2_generated_prefix_chains: `+o pipefail`)
    # K tests.test_bashpolicy.R6StdinShellTest (test_S5_dash_s)
    # K tests.test_bashpolicy.R6StdinShellTest (test_S5_dash_s)
    # K tests.test_bashpolicy.R6StdinShellTest (test_S5_option_with_a_value: `bash -o pipefail`)
    # K tests.test_bashpolicy.R6StdinShellTest (test_invariants_of_the_replaced_code: `bash -c x`)
    # K tests.test_bashpolicy.R6StdinShellTest (test_invariants_of_the_replaced_code: `bash x -e`)
    # K tests.test_bashpolicy.R6StdinShellTest (test_S2_generated_prefix_chains: `-xc`, `-c 3`)
    # K tests.test_bashpolicy.R6StdinShellTest (test_S5_option_with_a_value, test_S2_generated_prefix_chains)
    # K tests.test_bashpolicy.R6StdinShellTest (test_S5_option_with_a_value: `-o pipefail`)
    # K tests.test_bashpolicy.R6StdinShellTest (test_S5_rcfile: `--rcfile f`)
    # K tests.test_bashpolicy.R6StdinShellTest (test_S5_rcfile: `--rcfile f`)
    # K tests.test_bashpolicy.R6StdinShellTest (test_S5_rcfile: `--rcfile f`)
    # K tests.test_bashpolicy.R6StdinShellTest (test_invariants_of_the_replaced_code: `bash -s x`)
    # K tests.test_bashpolicy.R6StdinShellTest (test_invariants_of_the_replaced_code: `bash -s x`)
    # K tests.test_bashpolicy.R6StdinShellTest (test_invariants_of_the_replaced_code: `bash -e x`)
    # K tests.test_bashpolicy.R6StdinShellTest (test_invariants_of_the_replaced_code: `bash -s -e x`)
    # --- _after_shell: an operand word
    # dropped R6-30: :84.1 and line 100 (constant at gates/lib/bashpolicy.py:387, not a condition or guard)
    # K tests.test_bashpolicy.R6StdinShellTest (test_invariants_of_the_replaced_code: `bash x -s`)
    # dropped R6-31: :84.1 and line 100 (constant at gates/lib/bashpolicy.py:387, not a condition or guard)
    # K tests.test_bashpolicy.R6StdinShellTest (test_invariants_of_the_replaced_code, test_V1_digits: `bash script.sh`)
    # dropped R6-32: :84.1 and line 100 (constant at gates/lib/bashpolicy.py:387, not a condition or guard)
    # K tests.test_bashpolicy.R6StdinShellTest (test_invariants_of_the_replaced_code, test_V1_digits: `bash script.sh`)
    # dropped R6-33: :84.1 and line 100 (constant at gates/lib/bashpolicy.py:387, not a condition or guard)
    # K tests.test_bashpolicy.R6StdinShellTest (test_invariants_of_the_replaced_code: `bash -s x`)
    # --- _stdin_shell
    # dropped R6-34: :84.1 and line 100 (call at gates/lib/bashpolicy.py:404, not a condition or guard)
    # K tests.test_bashpolicy.R6StdinShellTest (test_invariants_of_the_replaced_code: `; echo git`, an empty first command)
    # R6-35 and R6-36 re-pointed (fix round 7a): the loop is now `padded = words + (";",)` and `enumerate(padded)`
    # K tests.test_bashpolicy.R6StdinShellTest (test_S1_<prefix>: the last command of the text is not judged)
    # K tests.test_bashpolicy.R6StdinShellTest (test_S1_<prefix>)
    # K tests.test_bashpolicy.R6StdinShellTest (test_unstated_shell_word_as_an_argument: `bash bash`, two states at the end)
    # K tests.test_bashpolicy.R6StdinShellTest (test_S1_<prefix>, test_S5_dash_s: `bash -s x`)
    # K tests.test_bashpolicy.R6StdinShellTest (test_S1_<prefix>: `nice -n 5 bash` has no operand)
    # K tests.test_bashpolicy.R6StdinShellTest (test_invariants_of_the_replaced_code: `bash -s x`)
    # K tests.test_bashpolicy.R6StdinShellTest (test_S1_<prefix>: `nice -n 5 bash` has no operand)
    # K tests.test_bashpolicy.R6StdinShellTest (test_invariants_of_the_replaced_code, test_V1_digits: `bash script.sh`)
    # K tests.test_bashpolicy.R6StdinShellTest (test_S1_<prefix>)
    # dropped R6-44: :84.1 and line 100 (call at gates/lib/bashpolicy.py:410, not a condition or guard)
    # K tests.test_bashpolicy.R6StdinShellTest (test_invariants_of_the_replaced_code: `bash x; ls -s; git log`)
    # dropped R6-45: :84.1 and line 100 (call at gates/lib/bashpolicy.py:410, not a condition or guard)
    # K tests.test_bashpolicy.R6StdinShellTest (test_invariants_of_the_replaced_code: `bash x && ls`)
    # R6-46 to R6-48 and R6-58 re-pointed (fix round 7a): the call passes the next word, `padded[at + 1]`
    # dropped R6-46: :84.1 and line 100 (call at gates/lib/bashpolicy.py:412, not a condition or guard)
    # K tests.test_bashpolicy.R6StdinShellTest (test_S5_dash_s: `bash -s`, test_S2_generated_prefix_chains)
    # dropped R6-47: :84.1 and line 100 (call at gates/lib/bashpolicy.py:412, not a condition or guard)
    # K tests.test_bashpolicy.R6StdinShellTest (test_S5_option_with_a_value, test_S2_generated_prefix_chains)
    # dropped R6-48: :84.1 and line 100 (call at gates/lib/bashpolicy.py:412, not a condition or guard)
    # K tests.test_bashpolicy.R6StdinShellTest (test_invariants_of_the_replaced_code, test_V1_digits: `bash script.sh`)
    # R6-49 to R6-52 removed: they mutated `if _basename(word) in _SHELLS or word in _SHELL_VARIABLES:`, which moved into
    #     `_shell_word` (assignments are no shell word); the same operands are R6-69 to R6-72 below
    # dropped R6-53: :84.1 and line 100 (call at gates/lib/bashpolicy.py:414, not a condition or guard)
    # K tests.test_bashpolicy.R6StdinShellTest (test_S5_option_with_a_value, test_S2_generated_prefix_chains)
    # dropped R6-54: :84.1 and line 100 (call at gates/lib/bashpolicy.py:414, not a condition or guard)
    # K tests.test_bashpolicy.R6StdinShellTest (test_S1_<prefix>: `nice -n 5 bash` has no operand)
    # dropped R6-55: :84.1 and line 100 (call at gates/lib/bashpolicy.py:414, not a condition or guard)
    # K tests.test_bashpolicy.R6StdinShellTest (test_invariants_of_the_replaced_code, test_V1_digits: `bash script.sh`)
    # dropped R6-56: :84.1 and line 100 (call at gates/lib/bashpolicy.py:414, not a condition or guard)
    # K tests.test_bashpolicy.R6StdinShellTest (test_S1_<prefix>)
    # K tests.test_bashpolicy.R6StdinShellTest (test_invariants_of_the_replaced_code, test_V1_code_point: every negative)
    # R6-58 re-pointed (fix round 4, group S, F-20261212-sxiu): the call also passes `moved`
    # K tests.test_bashpolicy.R6StdinShellTest (test_S1_<prefix>: the shell word itself would step as an operand)
    # --- _shell_word and its call (the assignment rule)
    # K tests.test_bashpolicy.R6StdinShellTest (test_invariants_of_the_replaced_code, test_V1_code_point: the negatives)
    # K tests.test_bashpolicy.R6StdinShellTest (test_S1_<prefix>)
    # dropped R6-61: :84.1 and line 100 (call at gates/lib/bashpolicy.py:394, not a condition or guard)
    # K tests.test_bashpolicy.R6StdinShellTest (test_S1_<prefix>)
    # dropped R6-62: :84.1 and line 100 (call at gates/lib/bashpolicy.py:394, not a condition or guard)
    # K tests.test_bashpolicy.R6StdinShellTest (test_invariants_of_the_replaced_code: `A=/bin/bash; git log`)
    # K tests.test_bashpolicy.R6StdinShellTest (test_S1_<prefix>)
    # K tests.test_bashpolicy.R6StdinShellTest (test_S1_<prefix>: a word with no `=` is a shell word)
    # K tests.test_bashpolicy.R6StdinShellTest (test_S1_<prefix>)
    # K tests.test_bashpolicy.R6StdinShellTest (test_invariants_of_the_replaced_code: `/tmp/a=b/bash`, `A=/bin/bash`)
    # K tests.test_bashpolicy.R6StdinShellTest (test_invariants_of_the_replaced_code: `/tmp/a=b/bash`, `A=/bin/bash`)
    # K tests.test_bashpolicy.R6StdinShellTest (test_invariants_of_the_replaced_code: `A=/bin/bash; git log`)
    # K tests.test_bashpolicy.R6StdinShellTest (test_S2_every_shell_word_after_a_prefix: `/bin/bash`; test_V1_code_point)
    # K tests.test_bashpolicy.R6StdinShellTest (test_invariants_of_the_replaced_code, test_V1_code_point: the negatives)
    # K tests.test_bashpolicy.R6StdinShellTest (test_S1_<prefix>)
    # K tests.test_bashpolicy.R6StdinShellTest (test_invariants_of_the_replaced_code: `$x` is no shell)
}

KILL = {
}
GUARD = (
)
# V2-65 trim (hk12-trim, owner cuts 1, 2, 4 and 5 and the planted-bug drops list): 68 ids before, 68 kept, 0 dropped, 68 on a guard condition (GUARD)
# dropped R6-1: proven 5eaa641b, owner 3b / V2-64
# dropped R6-13: proven 5eaa641b, owner 3b / V2-64
# dropped R6-14: proven 7717261c, owner 3b / V2-64
# dropped R6-15: proven 5eaa641b, owner 3b / V2-64
# dropped R6-16: proven 5eaa641b, owner 3b / V2-64
# dropped R6-17: proven 5eaa641b, owner 3b / V2-64
# dropped R6-18: proven 7717261c, owner 3b / V2-64
# dropped R6-19: proven 5eaa641b, owner 3b / V2-64
# dropped R6-20: proven 7717261c, owner 3b / V2-64
# dropped R6-21: proven 5eaa641b, owner 3b / V2-64
# dropped R6-22: proven 5eaa641b, owner 3b / V2-64
# dropped R6-23: proven 5eaa641b, owner 3b / V2-64
# dropped R6-24: proven 7717261c, owner 3b / V2-64
# dropped R6-25: proven 7717261c, owner 3b / V2-64
# dropped R6-26: proven 5eaa641b, owner 3b / V2-64
# dropped R6-27: proven 7717261c, owner 3b / V2-64
# dropped R6-28: proven 5eaa641b, owner 3b / V2-64
# dropped R6-29: proven 7717261c, owner 3b / V2-64
# dropped R6-35: proven 7717261c, owner 3b / V2-64
# dropped R6-36: proven 7717261c, owner 3b / V2-64
# dropped R6-38: proven 5eaa641b, owner 3b / V2-64
# dropped R6-39: proven 5eaa641b, owner 3b / V2-64
# dropped R6-4: proven 7717261c, owner 3b / V2-64
# dropped R6-40: proven 5eaa641b, owner 3b / V2-64
# dropped R6-41: proven 5eaa641b, owner 3b / V2-64
# dropped R6-42: proven 5eaa641b, owner 3b / V2-64
# dropped R6-43: proven 7717261c, owner 3b / V2-64
# dropped R6-58: proven 7717261c, owner 3b / V2-64
# dropped R6-60: proven 5eaa641b, owner 3b / V2-64
# dropped R6-63: proven 5eaa641b, owner 3b / V2-64
# dropped R6-64: proven 7717261c, owner 3b / V2-64
# dropped R6-65: proven 5eaa641b, owner 3b / V2-64
# dropped R6-66: proven 7717261c, owner 3b / V2-64
# dropped R6-67: proven 5eaa641b, owner 3b / V2-64
# dropped R6-69: proven 5eaa641b, owner 3b / V2-64
# dropped R6-7: proven 5eaa641b, owner 3b / V2-64
# dropped R6-71: proven 5eaa641b, owner 3b / V2-64
# dropped: proven 4b1fadb584a52d43d680b1f8ac8ee392f9d32ebb tests=tests.test_bashpolicy.R41NestedOperandTest.test_D10_state_resets,tests.test_bashpolicy.R41NestedOperandTest.test_G6_seeded,tests.test_bashpolicy.R6StdinShellTest.test_invariants_of_the_replaced_code
# dropped: proven 5eaa641bc529b36761dd1485df0655ca6299dd55 tests=tests.test_bashpolicy.R41NestedOperandTest.test_N11_shell_reading_stdin,tests.test_bashpolicy.R6StdinShellTest.test_S2_every_shell_word_after_a_prefix,tests.test_bashpolicy.R6StdinShellTest.test_S2_generated_prefix_chains,tests.test_bashpolicy.R6StdinShellTest.test_S5_option_with_a_value,tests.test_bashpolicy.R6StdinShellTest.test_S5_rcfile,tests.test_bashpolicy.R6StdinShellTest.test_invariants_of_the_replaced_code
# dropped: proven 4b1fadb584a52d43d680b1f8ac8ee392f9d32ebb tests=tests.test_bashpolicy.EnvOperandThenOptionGeneratedTest.test_operands_off_the_list_stay_refused,tests.test_bashpolicy.EnvOperandsThenOptionGeneratedTest.test_anchors,tests.test_bashpolicy.EnvOperandsThenOptionGeneratedTest.test_non_ascii_later_operand,tests.test_bashpolicy.FixRound4InterpreterRowsTest.test_code_point_as_an_alias_name,tests.test_bashpolicy.FixRound4InterpreterRowsTest.test_digits_as_an_alias_name,tests.test_bashpolicy.G1RuleAGeneratedTest.test_V1_digits_in_a_command,tests.test_bashpolicy.G1RuleAGeneratedTest.test_exhaustive_A_x_D,tests.test_bashpolicy.G1RuleAGeneratedTest.test_member_labels_of_the_draft
# dropped: proven 5eaa641bc529b36761dd1485df0655ca6299dd55 tests=tests.test_bashpolicy.R41NestedOperandTest.test_D10_state_resets,tests.test_bashpolicy.R41NestedOperandTest.test_G6_seeded,tests.test_bashpolicy.R6StdinShellTest.test_invariants_of_the_replaced_code
# dropped: proven 5eaa641bc529b36761dd1485df0655ca6299dd55 tests=tests.test_bashpolicy.EnvOperandThenOptionGeneratedTest.test_operands_off_the_list_stay_refused,tests.test_bashpolicy.EnvOperandsThenOptionGeneratedTest.test_anchors,tests.test_bashpolicy.EnvOperandsThenOptionGeneratedTest.test_non_ascii_later_operand,tests.test_bashpolicy.FixRound4InterpreterRowsTest.test_code_point_as_an_alias_name,tests.test_bashpolicy.FixRound4InterpreterRowsTest.test_digits_as_an_alias_name,tests.test_bashpolicy.G1RuleAGeneratedTest.test_V1_digits_in_a_command,tests.test_bashpolicy.G1RuleAGeneratedTest.test_exhaustive_A_x_D,tests.test_bashpolicy.G1RuleAGeneratedTest.test_member_labels_of_the_draft
# dropped: proven 4b1fadb584a52d43d680b1f8ac8ee392f9d32ebb tests=tests.test_bashpolicy.EnvOperandThenOptionGeneratedTest.test_operands_off_the_list_stay_refused,tests.test_bashpolicy.EnvOperandsThenOptionGeneratedTest.test_anchors,tests.test_bashpolicy.EnvOperandsThenOptionGeneratedTest.test_non_ascii_later_operand,tests.test_bashpolicy.FixRound4InterpreterRowsTest.test_code_point_as_an_alias_name,tests.test_bashpolicy.FixRound4InterpreterRowsTest.test_digits_as_an_alias_name,tests.test_bashpolicy.G1RuleAGeneratedTest.test_V1_digits_in_a_command,tests.test_bashpolicy.G1RuleAGeneratedTest.test_exhaustive_A_x_D,tests.test_bashpolicy.G1RuleAGeneratedTest.test_member_labels_of_the_draft
# dropped: proven 5eaa641bc529b36761dd1485df0655ca6299dd55 tests=tests.test_bashpolicy.R6StdinShellTest.test_invariants_of_the_replaced_code
# dropped: proven 4b1fadb584a52d43d680b1f8ac8ee392f9d32ebb tests=tests.test_bashpolicy.EnvOperandThenOptionGeneratedTest.test_operands_off_the_list_stay_refused,tests.test_bashpolicy.EnvOperandsThenOptionGeneratedTest.test_anchors,tests.test_bashpolicy.EnvOperandsThenOptionGeneratedTest.test_non_ascii_later_operand,tests.test_bashpolicy.FixRound4InterpreterRowsTest.test_code_point_as_an_alias_name,tests.test_bashpolicy.FixRound4InterpreterRowsTest.test_digits_as_an_alias_name,tests.test_bashpolicy.G1RuleAGeneratedTest.test_V1_digits_in_a_command,tests.test_bashpolicy.G1RuleAGeneratedTest.test_exhaustive_A_x_D,tests.test_bashpolicy.G1RuleAGeneratedTest.test_member_labels_of_the_draft
# dropped: proven 5eaa641bc529b36761dd1485df0655ca6299dd55 tests=tests.test_bashpolicy.EnvOperandThenOptionGeneratedTest.test_operands_off_the_list_stay_refused,tests.test_bashpolicy.EnvOperandsThenOptionGeneratedTest.test_anchors,tests.test_bashpolicy.EnvOperandsThenOptionGeneratedTest.test_non_ascii_later_operand,tests.test_bashpolicy.FixRound4InterpreterRowsTest.test_code_point_as_an_alias_name,tests.test_bashpolicy.FixRound4InterpreterRowsTest.test_digits_as_an_alias_name,tests.test_bashpolicy.G1RuleAGeneratedTest.test_V1_digits_in_a_command,tests.test_bashpolicy.G1RuleAGeneratedTest.test_exhaustive_A_x_D,tests.test_bashpolicy.G1RuleAGeneratedTest.test_member_labels_of_the_draft
# dropped: proven 5eaa641bc529b36761dd1485df0655ca6299dd55 tests=tests.test_bashpolicy.EnvOperandThenOptionGeneratedTest.test_operands_off_the_list_stay_refused,tests.test_bashpolicy.EnvOperandsThenOptionGeneratedTest.test_anchors,tests.test_bashpolicy.EnvOperandsThenOptionGeneratedTest.test_non_ascii_later_operand,tests.test_bashpolicy.FixRound4InterpreterRowsTest.test_code_point_as_an_alias_name,tests.test_bashpolicy.FixRound4InterpreterRowsTest.test_digits_as_an_alias_name,tests.test_bashpolicy.G1RuleAGeneratedTest.test_V1_digits_in_a_command,tests.test_bashpolicy.G1RuleAGeneratedTest.test_exhaustive_A_x_D,tests.test_bashpolicy.G1RuleAGeneratedTest.test_member_labels_of_the_draft
