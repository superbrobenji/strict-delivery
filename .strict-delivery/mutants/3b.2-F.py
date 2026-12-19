M = {
    # Task 3b.2-F part 1 (fix round 7a ported, R6a-2, R6a-3, R6b-1..3, U-1, U-2), gates/lib/bashpolicy.py: _CALLABLE_WRAPPERS and its two
    # uses (R6a-2), target_root's NUL refusal (R6a-3), _DIGITS, _expands, _no_operand, _after_shell, _stdin_shell (U-2), _nested_views
    # (U-1) and `_ansi_escape(one)` (B2). Cuts of stream-common lines 84-90 applied (cut 1: per-operand ids only on guard conditions, one
    # id for every other changed condition; cut 2: comparisons only as boundary variants; cut 3: GUARD; cut 4: no per-operand id on an
    # operand a generated test matrix enumerates; cut 5: no extra id for a finding fixed with a red-on-parent transcript; message
    # rule: one id per distinct message). Every id is killed by tests.test_bashpolicy (the K comment names the tests).
    # Part 2a (fix round 1 of the part 1 review, hooks stream controller 15): F-20261210-b3ka: the 19 kept ids of a changed guard condition
    # the review lists are in GUARD (R7-95, the D9 `_ansi_escape(one)` condition the part left unchanged, stays out). F-20261210-hfpq (a): the 23
    # dropped ids whose cited rule did not hold are restored (R7-4, 8, 28, 29, 31, 32, 34, 36, 39, 42, 48, 49, 50, 52, 53, 56, 58, 59, 61, 70, 73,
    # 74, 75: all guard conditions, so in GUARD; R7-42 re-pointed to the changed return of `_no_operand`). R7-40, R7-41, R7-89 and R7-90 are
    # re-pointed to the lines part 2a changed (`_no_operand`'s return, `if stdin and extended`). P2A-1..P2A-20: the conditions part 2a adds or
    # changes beside the lines its red-on-parent transcript covers (cut 5): row K1 `and not operand`, row E1 `_only_expansions`, row W1
    # (`GIT_WRITES`, `is_git_write`, `_action_indicated`), row D1 (nested views of the no-verify check) and row N1 (`pre_bash._nul_in`).
    # R7-1, R7-2 and R7-6 were SPLIT on acec65f (a staticmethod object is not callable on 3.9, so the plain `not callable` refusal
    #     gave the text there; killed on 3.13 only). Since b9ad104 (F-20261210-gey3) the callable staticmethod subclass of `R7_WRAPPERS`
    #     (callable on 3.9 and 3.13) is refused only by the `isinstance(..., _CALLABLE_WRAPPERS)` line, so R7CallableTest
    #     test_A2_state_access_callable_staticmethod_subclass (R7-1, R7-2) and test_A2_run_gates_callable_staticmethod_subclass (R7-1, R7-6)
    #     kill them on both (F-20261210-jggz; the 3.9 messages of each mutant are quoted in the transcript 3b.2-F-part2b-stdin.txt).
    # Dropped as equivalent: `_CALLABLE_WRAPPERS = (staticmethod, staticmethod)` (a classmethod object is not callable on 3.9 or 3.13);
    #     the annotation `quoted: list = []` (no runtime effect); `for word in words if` -> `if True` of the quoted filter (a word with
    #     no quote and no backslash adds no view its text does not hold; the differential of the report shows 0 verdicts differ); the
    #     tuple order of `(word, " ".join(...))` (both views are read as a set).
    'R7-1': ('gates/lib/bashpolicy.py', '_CALLABLE_WRAPPERS = (staticmethod, classmethod)\n', '_CALLABLE_WRAPPERS = (classmethod, classmethod)\n'),
    # K tests.test_bashpolicy.R7CallableTest (test_A2_state_access_staticmethod_*, test_A2_run_gates_staticmethod_*: 3.13 only; SPLIT expected, the mutant is equivalent on 3.9 where a staticmethod object is not callable)
    'R7-2': ('gates/lib/bashpolicy.py', 'if isinstance(self.state_access, _CALLABLE_WRAPPERS):', 'if isinstance(None, _CALLABLE_WRAPPERS):'),
    # K tests.test_bashpolicy.R7CallableTest (test_A2_state_access_staticmethod_*: 3.13 only; SPLIT expected, equivalent on 3.9)
    'R7-3': ('gates/lib/bashpolicy.py', 'if isinstance(self.state_access, _CALLABLE_WRAPPERS):', 'if not isinstance(self.state_access, _CALLABLE_WRAPPERS):'),
    # K tests.test_bashpolicy.R7CallableTest (test_A2_state_access_function_of_no_arguments)
    # K tests.test_bashpolicy.R7CallableTest (test_A2_state_access_staticmethod_*: 3.13)
    # K tests.test_bashpolicy.R7CallableTest (test_A2_run_gates_staticmethod_*: 3.13 only; SPLIT expected, equivalent on 3.9)
    # K tests.test_bashpolicy.R7CallableTest (test_A2_run_gates_function_of_one_argument)
    'R7-9': ('gates/lib/bashpolicy.py', '_CALLABLE_WRAPPERS):   # row A2 (R6a-2): the same text on 3.9 and 3.13\n        raise TypeError("run_gates must be callable")', '_CALLABLE_WRAPPERS):   # row A2 (R6a-2): the same text on 3.9 and 3.13\n        raise TypeError("run_gates must be callable.")'),
    # K tests.test_bashpolicy.R7CallableTest (test_A2_run_gates_staticmethod_*: 3.13)
    # K tests.test_bashpolicy.R7NulTest (test_A3_cwd_with_a_clean_absolute_argv_C), R7NulGeneratedTest
    'R7-13': ('gates/lib/bashpolicy.py', '    for path in (where, p.cwd):', '    for path in (p.cwd,):'),
    # K tests.test_bashpolicy.R7NulTest (test_A3_argv_C_relative_middle)
    'R7-14': ('gates/lib/bashpolicy.py', '        if "\\0" in path:', '        if "\\0" not in path:'),
    # K tests.test_bashpolicy.R7NulTest (test_A3_cwd_middle, test_A3_without_a_nul_the_verdict_is_unchanged)
    'R7-15': ('gates/lib/bashpolicy.py', '        if "\\0" in path:', '        if "\\1" in path:'),
    # K tests.test_bashpolicy.R7NulTest (test_A3_cwd_middle)
    'R7-16': ('gates/lib/bashpolicy.py', '            return None, ["FAIL hook.bash.target: %s has no git top level; %s" % (safe_text(path), _WAY)]', '            return where, ["FAIL hook.bash.target: %s has no git top level; %s" % (safe_text(path), _WAY)]'),
    # K tests.test_bashpolicy.R7NulTest (test_A3_cwd_middle)
    # dropped R7-17: message rule (line 70, :100): a message argument; R7-20 holds the `has no git top level` message
    # dropped R7-18: message rule (line 70, :100): a message argument; R7-20 holds the `has no git top level` message
    'R7-20': ('gates/lib/bashpolicy.py', '            return None, ["FAIL hook.bash.target: %s has no git top level; %s" % (safe_text(path), _WAY)]', '            return None, ["FAIL hook.bash.target: %s has no git top level %s" % (safe_text(path), _WAY)]'),
    # K tests.test_bashpolicy.R7NulTest (test_A3_cwd_middle)
    'R7-21': ('gates/lib/bashpolicy.py', '_DIGITS = frozenset("0123456789")\n', '_DIGITS = frozenset("123456789")\n'),
    # K tests.test_bashpolicy.R7FdRedirectTest (test_U2_every_ascii_digit_is_an_fd_word: 0)
    'R7-24': ('gates/lib/bashpolicy.py', '    return ahead in _REDIRECTS and bool(word) and _DIGITS.issuperset(word)\n', '    return ahead not in _REDIRECTS and bool(word) and _DIGITS.issuperset(word)\n'),
    # K tests.test_bashpolicy.R7FdRedirectTest (test_U2_named_fd, test_U2_generated_fd_forms)
    # K tests.test_bashpolicy.R7FdRedirectTest (test_U2_empty_word_before_a_redirection_is_an_operand)
    # K tests.test_bashpolicy.R7FdRedirectTest (test_U2_generated_fd_forms)
    # K tests.test_bashpolicy.R7FdRedirectTest (test_U2_expansion_form6: `$_`)
    # K tests.test_bashpolicy.R7FdRedirectTest (test_U2_expansion_form0)
    # dropped R7-71: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # K tests.test_bashpolicy.R7FdRedirectTest (test_U2_generated_fd_forms)
    'R7-72': ('gates/lib/bashpolicy.py', '    if _no_operand(word, ahead):   # row U2\n        return False, operand, forced\n', '    if _no_operand(word, ahead):   # row U2\n        return False, True, forced\n'),
    # K tests.test_bashpolicy.R7FdRedirectTest (test_U2_expansion_form0)
    # K tests.test_bashpolicy.R6StdinShellTest (test_S1_env)
    # dropped R7-77: :84.1 and line 100 (call at gates/lib/bashpolicy.py:406, not a condition or guard)
    # K tests.test_bashpolicy.R7FdRedirectTest (test_U2_generated_fd_forms)
    # dropped R7-78: :84.1 and line 100 (call at gates/lib/bashpolicy.py:412, not a condition or guard)
    # K tests.test_bashpolicy.R7FdRedirectTest (test_U2_generated_fd_forms)
    # dropped R7-80: :84.1 and line 100 (call at gates/lib/bashpolicy.py:412, not a condition or guard)
    # K tests.test_bashpolicy.R6StdinShellTest (test_invariants_of_the_replaced_code: IndexError)
    'R7-82': ('gates/lib/bashpolicy.py', '            quoted.extend(word for word in words if any(ch in word for ch in "\\"\'\\\\"))\n', '            quoted.extend(word for word in words if all(ch in word for ch in "\\"\'\\\\"))\n'),
    # K tests.test_bashpolicy.R7SplitFeedTest (test_U1_reproducers)
    'R7-84': ('gates/lib/bashpolicy.py', '            quoted.extend(word for word in words if any(ch in word for ch in "\\"\'\\\\"))\n', '            quoted.extend(word for word in words if any(ch in word for ch in "\\"\\\\"))\n'),
    # K tests.test_bashpolicy.R7SplitFeedTest (test_U1_reproducers: `g''it`)
    'R7-87': ('gates/lib/bashpolicy.py', '            quoted.extend(word for word in words if any(ch in word for ch in "\\"\'\\\\"))\n', '            quoted.extend(word for word in () if any(ch in word for ch in "\\"\'\\\\"))\n'),
    # K tests.test_bashpolicy.R7SplitFeedTest (test_U1_reproducers)
    # K tests.test_bashpolicy.R7SplitFeedTest (test_U1_reproducers)
    'R7-90': ('gates/lib/bashpolicy.py', '    if stdin and extended:   # row U1', '    if extended:   # row U1'),
    # K tests.test_bashpolicy.R7SplitFeedTest (test_U1_no_stdin_shell_no_new_view)
    'R7-93': ('gates/lib/bashpolicy.py', '        views.extend((word, " ".join(shellscan.scan(word).words)) for word in quoted)\n', '        views.extend((word, word) for word in quoted)\n'),
    # K tests.test_bashpolicy.R7SplitFeedTest (test_U1_reproducers)
    'R7-95': ('gates/lib/bashpolicy.py', '            refused = refused or (bool(nested) and _ansi_escape(one))\n', '            refused = refused or (bool(nested) and _ansi_escape(text))\n'),
    # K tests.test_bashpolicy.R7AnsiTest (test_B2_c_form0..6, test_B2_eval_form0..6: the outer text holds `$\'`, not `$'`)
    # dropped R7-11: cut 4: the path role of target_root's NUL loop is enumerated by tests.test_bashpolicy.R7NulGeneratedTest (path role x file state x NUL position); R7-10 and R7-13 hold the loop's operands, one id per condition
    # dropped R7-12: cut 4: the path role of target_root's NUL loop is enumerated by tests.test_bashpolicy.R7NulGeneratedTest (path role x file state x NUL position); R7-10 and R7-13 hold the loop's operands, one id per condition
    # dropped R7-19: message rule: one id per distinct message; R7-20 holds the `has no git top level` text
    # dropped R7-22: cut 4: the digits of _DIGITS are enumerated by test_U2_every_ascii_digit_is_an_fd_word (R7FdRedirectTest); R7-21 holds the set, one id per condition
    # dropped R7-23: cut 4: the digits of _DIGITS are enumerated by test_U2_every_ascii_digit_is_an_fd_word (R7FdRedirectTest); R7-21 holds the set, one id per condition
    # dropped R7-25: cut 4: an operand of the fd-word condition of _no_operand, enumerated by test_U2_generated_fd_forms (the ten fd forms x shell x prefix x option, exhaustive); R7-24, R7-27, R7-30, R7-33, R7-35, R7-37 and R7-38 hold the condition
    # dropped R7-26: cut 4: an operand of the fd-word condition of _no_operand, enumerated by test_U2_generated_fd_forms (the ten fd forms x shell x prefix x option, exhaustive); R7-24, R7-27, R7-30, R7-33, R7-35, R7-37 and R7-38 hold the condition
    # dropped R7-44: cut 4: the one-character parameters of _DOLLAR_SPECIALS are enumerated by test_U2_expansion_form0..14; R7-43 holds the set
    # dropped R7-45: cut 4: the one-character parameters of _DOLLAR_SPECIALS are enumerated by test_U2_expansion_form0..14; R7-43 holds the set
    # dropped R7-63: cut 4: operands of the name return of _expands, enumerated by test_U2_expansion_form0..14; R7-62, R7-64 and R7-67 hold the condition
    # dropped R7-65: cut 4: operands of the name return of _expands, enumerated by test_U2_expansion_form0..14; R7-62, R7-64 and R7-67 hold the condition
    # dropped R7-66: cut 4: operands of the name return of _expands, enumerated by test_U2_expansion_form0..14; R7-62, R7-64 and R7-67 hold the condition
    # dropped R7-68: cut 4: operands of the name return of _expands, enumerated by test_U2_expansion_form0..14; R7-62, R7-64 and R7-67 hold the condition
    # K tests.test_bashpolicy (restored in part 2a, F-20261210-hfpq a: a guard condition of the part 1 port, cut 1 keeps its per-operand ids)
    # K tests.test_bashpolicy (restored in part 2a, F-20261210-hfpq a: a guard condition of the part 1 port, cut 1 keeps its per-operand ids)
    # K tests.test_bashpolicy (restored in part 2a, F-20261210-hfpq a: a guard condition of the part 1 port, cut 1 keeps its per-operand ids)
    'R7-36': ('gates/lib/bashpolicy.py', '    return ahead in _REDIRECTS and bool(word) and _DIGITS.issuperset(word)\n', '    return ahead in _REDIRECTS and not bool(word) and _DIGITS.issuperset(word)\n'),
    # K tests.test_bashpolicy (restored in part 2a, F-20261210-hfpq a: a guard condition of the part 1 port, cut 1 keeps its per-operand ids)
    # K tests.test_bashpolicy (restored in part 2a, F-20261210-hfpq a: a guard condition of the part 1 port, cut 1 keeps its per-operand ids)
    # K tests.test_bashpolicy (restored in part 2a, F-20261210-hfpq a: a guard condition of the part 1 port, cut 1 keeps its per-operand ids)
    'R7-73': ('gates/lib/bashpolicy.py', '    if _no_operand(word, ahead):   # row U2\n        return False, operand, forced\n', '    if _no_operand(word, ahead):   # row U2\n        return True, operand, forced\n'),
    # K tests.test_bashpolicy (restored in part 2a, F-20261210-hfpq a: a guard condition of the part 1 port, cut 1 keeps its per-operand ids)
    # K tests.test_bashpolicy (restored in part 2a, F-20261210-hfpq a: a guard condition of the part 1 port, cut 1 keeps its per-operand ids)
    'R7-75': ('gates/lib/bashpolicy.py', '    if _no_operand(word, ahead):   # row U2\n        return False, operand, forced\n', '    if _no_operand(word, ahead):   # row U2\n        return False, operand, True\n'),
    # K tests.test_bashpolicy.P2aStdinPathTest (test_K1_negatives_keep_their_verdict: `x.sh /dev/stdin`)
    # K tests.test_bashpolicy.P2aRefWritesTest (test_W1_members_of_GIT_WRITES, test_W1_generated_forms)
    # K tests.test_bashpolicy.P2aRefWritesTest (test_W1_actions_are_writes_and_reads_are_not)
    # K tests.test_bashpolicy.P2aRefWritesTest (test_W1_actions_are_writes_and_reads_are_not)
    # K tests.test_bashpolicy.P2aRefWritesTest (test_W1_read_forms_keep_their_verdict)
    # K tests.test_bashpolicy.P2aRefWritesTest (test_W1_read_forms_keep_their_verdict: `git add notes`)
    # K tests.test_bashpolicy.P2aRefWritesTest (test_W1_generated_forms)
    # K tests.test_bashpolicy.P2aNestedNoVerifyTest (test_D1_generated)
    # dropped P2A-13: :84.1 and line 100 (call at gates/lib/bashpolicy.py:253, not a condition or guard)
    # K tests.test_bashpolicy.P2aNestedNoVerifyTest (test_D1_generated: the pipe and here-string nestings)
    # dropped P2A-14: :84.1 and line 100 (call at gates/lib/bashpolicy.py:253, not a condition or guard)
    # K tests.test_hook_bash_rules.P2aNulTest (test_N1_generated)
    # K tests.test_hook_bash_rules.P2aNulTest (test_N1_named_top_with_a_nul_word_makes_no_os_call)
    # K tests.test_hook_bash_rules.P2aNulTest (test_N1_generated)
    # K tests.test_hook_bash_rules.P2aNulTest (test_N1_generated)
    'P2A-18': ('gates/hooks/pre_bash.py', '"FAIL hook.bash.target: %s has no git top level; %s" % (safe_text(os.path.join(ctx.cwd, named)), _WAY)', '"FAIL hook.bash.target: %s has no git top level %s" % (safe_text(os.path.join(ctx.cwd, named)), _WAY)'),
    # K tests.test_hook_bash_rules.P2aNulTest (test_N1_generated: the shown path is the joined one)
    # dropped P2A-19: message rule (line 70, :100): a message argument; P2A-18 holds the `has no git top level` message
    # dropped R7-79: cut 4: index variants of `padded[at + 1]`, enumerated by test_U2_generated_fd_forms; R7-78 and R7-80 hold the call
    # dropped R7-81: cut 4: index variants of `padded[at + 1]`, enumerated by test_U2_generated_fd_forms; R7-78 and R7-80 hold the call
    # dropped R7-83: cut 4: operand variants of the quoted-word filter and of the added views, enumerated by test_U1_generated and test_U1_reproducers (the split classes `""`, `''`, backslash); R7-82, R7-84, R7-87, R7-89, R7-90 and R7-93 hold the lines
    # dropped R7-85: cut 4: operand variants of the quoted-word filter and of the added views, enumerated by test_U1_generated and test_U1_reproducers (the split classes `""`, `''`, backslash); R7-82, R7-84, R7-87, R7-89, R7-90 and R7-93 hold the lines
    # dropped R7-86: cut 4: operand variants of the quoted-word filter and of the added views, enumerated by test_U1_generated and test_U1_reproducers (the split classes `""`, `''`, backslash); R7-82, R7-84, R7-87, R7-89, R7-90 and R7-93 hold the lines
    # dropped R7-88: cut 4: operand variants of the quoted-word filter and of the added views, enumerated by test_U1_generated and test_U1_reproducers (the split classes `""`, `''`, backslash); R7-82, R7-84, R7-87, R7-89, R7-90 and R7-93 hold the lines
    # dropped R7-91: cut 4: operand variants of the quoted-word filter and of the added views, enumerated by test_U1_generated and test_U1_reproducers (the split classes `""`, `''`, backslash); R7-82, R7-84, R7-87, R7-89, R7-90 and R7-93 hold the lines
    # dropped R7-92: cut 4: operand variants of the quoted-word filter and of the added views, enumerated by test_U1_generated and test_U1_reproducers (the split classes `""`, `''`, backslash); R7-82, R7-84, R7-87, R7-89, R7-90 and R7-93 hold the lines
    # dropped R7-94: cut 4: operand variants of the quoted-word filter and of the added views, enumerated by test_U1_generated and test_U1_reproducers (the split classes `""`, `''`, backslash); R7-82, R7-84, R7-87, R7-89, R7-90 and R7-93 hold the lines
    # Part 2c (hooks stream controller 16): F-20261210-4tcy (row S1), -m3ru/-fu89 (rows B1, R1, W1), -m87c (row N1), -xvnb (row T1),
    # F-20261129-usi6 (row I1). P2C-1..P2C-29 below; every id is killed by the module its K comment names; a `#` line names each id removed or re-pointed.
    # removed R7-27: removed (part 2c, row S1): `_expands`, `_only_expansions`, `_PARAMETERS`, `_DOLLAR_SPECIALS` and the `{name}` branch of `_no_operand` are dead code, every word they judged holds `$`, a backtick or a brace that `_run_time` refuses first (git grep on the head: no use)
    # removed R7-28: removed (part 2c, row S1): `_expands`, `_only_expansions`, `_PARAMETERS`, `_DOLLAR_SPECIALS` and the `{name}` branch of `_no_operand` are dead code, every word they judged holds `$`, a backtick or a brace that `_run_time` refuses first (git grep on the head: no use)
    # removed R7-29: removed (part 2c, row S1): `_expands`, `_only_expansions`, `_PARAMETERS`, `_DOLLAR_SPECIALS` and the `{name}` branch of `_no_operand` are dead code, every word they judged holds `$`, a backtick or a brace that `_run_time` refuses first (git grep on the head: no use)
    # removed R7-30: removed (part 2c, row S1): `_expands`, `_only_expansions`, `_PARAMETERS`, `_DOLLAR_SPECIALS` and the `{name}` branch of `_no_operand` are dead code, every word they judged holds `$`, a backtick or a brace that `_run_time` refuses first (git grep on the head: no use)
    # removed R7-31: removed (part 2c, row S1): `_expands`, `_only_expansions`, `_PARAMETERS`, `_DOLLAR_SPECIALS` and the `{name}` branch of `_no_operand` are dead code, every word they judged holds `$`, a backtick or a brace that `_run_time` refuses first (git grep on the head: no use)
    # removed R7-32: removed (part 2c, row S1): `_expands`, `_only_expansions`, `_PARAMETERS`, `_DOLLAR_SPECIALS` and the `{name}` branch of `_no_operand` are dead code, every word they judged holds `$`, a backtick or a brace that `_run_time` refuses first (git grep on the head: no use)
    # removed R7-33: removed (part 2c, row S1): `_expands`, `_only_expansions`, `_PARAMETERS`, `_DOLLAR_SPECIALS` and the `{name}` branch of `_no_operand` are dead code, every word they judged holds `$`, a backtick or a brace that `_run_time` refuses first (git grep on the head: no use)
    # removed R7-34: removed (part 2c, row S1): `_expands`, `_only_expansions`, `_PARAMETERS`, `_DOLLAR_SPECIALS` and the `{name}` branch of `_no_operand` are dead code, every word they judged holds `$`, a backtick or a brace that `_run_time` refuses first (git grep on the head: no use)
    # removed R7-35: removed (part 2c, row S1): `_expands`, `_only_expansions`, `_PARAMETERS`, `_DOLLAR_SPECIALS` and the `{name}` branch of `_no_operand` are dead code, every word they judged holds `$`, a backtick or a brace that `_run_time` refuses first (git grep on the head: no use)
    # removed R7-41: removed (part 2c, row S1): `_expands`, `_only_expansions`, `_PARAMETERS`, `_DOLLAR_SPECIALS` and the `{name}` branch of `_no_operand` are dead code, every word they judged holds `$`, a backtick or a brace that `_run_time` refuses first (git grep on the head: no use)
    # removed R7-42: removed (part 2c, row S1): `_expands`, `_only_expansions`, `_PARAMETERS`, `_DOLLAR_SPECIALS` and the `{name}` branch of `_no_operand` are dead code, every word they judged holds `$`, a backtick or a brace that `_run_time` refuses first (git grep on the head: no use)
    # removed R7-43: removed (part 2c, row S1): `_expands`, `_only_expansions`, `_PARAMETERS`, `_DOLLAR_SPECIALS` and the `{name}` branch of `_no_operand` are dead code, every word they judged holds `$`, a backtick or a brace that `_run_time` refuses first (git grep on the head: no use)
    # removed R7-46: removed (part 2c, row S1): `_expands`, `_only_expansions`, `_PARAMETERS`, `_DOLLAR_SPECIALS` and the `{name}` branch of `_no_operand` are dead code, every word they judged holds `$`, a backtick or a brace that `_run_time` refuses first (git grep on the head: no use)
    # removed R7-47: removed (part 2c, row S1): `_expands`, `_only_expansions`, `_PARAMETERS`, `_DOLLAR_SPECIALS` and the `{name}` branch of `_no_operand` are dead code, every word they judged holds `$`, a backtick or a brace that `_run_time` refuses first (git grep on the head: no use)
    # removed R7-48: removed (part 2c, row S1): `_expands`, `_only_expansions`, `_PARAMETERS`, `_DOLLAR_SPECIALS` and the `{name}` branch of `_no_operand` are dead code, every word they judged holds `$`, a backtick or a brace that `_run_time` refuses first (git grep on the head: no use)
    # removed R7-49: removed (part 2c, row S1): `_expands`, `_only_expansions`, `_PARAMETERS`, `_DOLLAR_SPECIALS` and the `{name}` branch of `_no_operand` are dead code, every word they judged holds `$`, a backtick or a brace that `_run_time` refuses first (git grep on the head: no use)
    # removed R7-50: removed (part 2c, row S1): `_expands`, `_only_expansions`, `_PARAMETERS`, `_DOLLAR_SPECIALS` and the `{name}` branch of `_no_operand` are dead code, every word they judged holds `$`, a backtick or a brace that `_run_time` refuses first (git grep on the head: no use)
    # removed R7-51: removed (part 2c, row S1): `_expands`, `_only_expansions`, `_PARAMETERS`, `_DOLLAR_SPECIALS` and the `{name}` branch of `_no_operand` are dead code, every word they judged holds `$`, a backtick or a brace that `_run_time` refuses first (git grep on the head: no use)
    # removed R7-52: removed (part 2c, row S1): `_expands`, `_only_expansions`, `_PARAMETERS`, `_DOLLAR_SPECIALS` and the `{name}` branch of `_no_operand` are dead code, every word they judged holds `$`, a backtick or a brace that `_run_time` refuses first (git grep on the head: no use)
    # removed R7-53: removed (part 2c, row S1): `_expands`, `_only_expansions`, `_PARAMETERS`, `_DOLLAR_SPECIALS` and the `{name}` branch of `_no_operand` are dead code, every word they judged holds `$`, a backtick or a brace that `_run_time` refuses first (git grep on the head: no use)
    # removed R7-54: removed (part 2c, row S1): `_expands`, `_only_expansions`, `_PARAMETERS`, `_DOLLAR_SPECIALS` and the `{name}` branch of `_no_operand` are dead code, every word they judged holds `$`, a backtick or a brace that `_run_time` refuses first (git grep on the head: no use)
    # removed R7-55: removed (part 2c, row S1): `_expands`, `_only_expansions`, `_PARAMETERS`, `_DOLLAR_SPECIALS` and the `{name}` branch of `_no_operand` are dead code, every word they judged holds `$`, a backtick or a brace that `_run_time` refuses first (git grep on the head: no use)
    # removed R7-56: removed (part 2c, row S1): `_expands`, `_only_expansions`, `_PARAMETERS`, `_DOLLAR_SPECIALS` and the `{name}` branch of `_no_operand` are dead code, every word they judged holds `$`, a backtick or a brace that `_run_time` refuses first (git grep on the head: no use)
    # removed R7-57: removed (part 2c, row S1): `_expands`, `_only_expansions`, `_PARAMETERS`, `_DOLLAR_SPECIALS` and the `{name}` branch of `_no_operand` are dead code, every word they judged holds `$`, a backtick or a brace that `_run_time` refuses first (git grep on the head: no use)
    # removed R7-58: removed (part 2c, row S1): `_expands`, `_only_expansions`, `_PARAMETERS`, `_DOLLAR_SPECIALS` and the `{name}` branch of `_no_operand` are dead code, every word they judged holds `$`, a backtick or a brace that `_run_time` refuses first (git grep on the head: no use)
    # removed R7-59: removed (part 2c, row S1): `_expands`, `_only_expansions`, `_PARAMETERS`, `_DOLLAR_SPECIALS` and the `{name}` branch of `_no_operand` are dead code, every word they judged holds `$`, a backtick or a brace that `_run_time` refuses first (git grep on the head: no use)
    # removed R7-60: removed (part 2c, row S1): `_expands`, `_only_expansions`, `_PARAMETERS`, `_DOLLAR_SPECIALS` and the `{name}` branch of `_no_operand` are dead code, every word they judged holds `$`, a backtick or a brace that `_run_time` refuses first (git grep on the head: no use)
    # removed R7-61: removed (part 2c, row S1): `_expands`, `_only_expansions`, `_PARAMETERS`, `_DOLLAR_SPECIALS` and the `{name}` branch of `_no_operand` are dead code, every word they judged holds `$`, a backtick or a brace that `_run_time` refuses first (git grep on the head: no use)
    # removed R7-62: removed (part 2c, row S1): `_expands`, `_only_expansions`, `_PARAMETERS`, `_DOLLAR_SPECIALS` and the `{name}` branch of `_no_operand` are dead code, every word they judged holds `$`, a backtick or a brace that `_run_time` refuses first (git grep on the head: no use)
    # removed R7-64: removed (part 2c, row S1): `_expands`, `_only_expansions`, `_PARAMETERS`, `_DOLLAR_SPECIALS` and the `{name}` branch of `_no_operand` are dead code, every word they judged holds `$`, a backtick or a brace that `_run_time` refuses first (git grep on the head: no use)
    # removed R7-67: removed (part 2c, row S1): `_expands`, `_only_expansions`, `_PARAMETERS`, `_DOLLAR_SPECIALS` and the `{name}` branch of `_no_operand` are dead code, every word they judged holds `$`, a backtick or a brace that `_run_time` refuses first (git grep on the head: no use)
    # removed P2A-2: removed (part 2c, row S1): `_expands`, `_only_expansions`, `_PARAMETERS`, `_DOLLAR_SPECIALS` and the `{name}` branch of `_no_operand` are dead code, every word they judged holds `$`, a backtick or a brace that `_run_time` refuses first (git grep on the head: no use)
    # removed P2A-3: removed (part 2c, row S1): `_expands`, `_only_expansions`, `_PARAMETERS`, `_DOLLAR_SPECIALS` and the `{name}` branch of `_no_operand` are dead code, every word they judged holds `$`, a backtick or a brace that `_run_time` refuses first (git grep on the head: no use)
    # removed P2A-4: removed (part 2c, row S1): `_expands`, `_only_expansions`, `_PARAMETERS`, `_DOLLAR_SPECIALS` and the `{name}` branch of `_no_operand` are dead code, every word they judged holds `$`, a backtick or a brace that `_run_time` refuses first (git grep on the head: no use)
    # removed P2A-5: removed (part 2c, row S1): `_expands`, `_only_expansions`, `_PARAMETERS`, `_DOLLAR_SPECIALS` and the `{name}` branch of `_no_operand` are dead code, every word they judged holds `$`, a backtick or a brace that `_run_time` refuses first (git grep on the head: no use)
    # removed P2A-6: removed (part 2c, row S1): `_expands`, `_only_expansions`, `_PARAMETERS`, `_DOLLAR_SPECIALS` and the `{name}` branch of `_no_operand` are dead code, every word they judged holds `$`, a backtick or a brace that `_run_time` refuses first (git grep on the head: no use)
    # re-pointed R7-24: fd-word condition of `_no_operand` (the `{name}` branch is gone)
    # re-pointed R7-36: as R7-24
    # re-pointed R7-37: as R7-24
    # re-pointed R7-38: as R7-24
    # re-pointed R7-39: as R7-24
    # re-pointed R7-40: as R7-24 (the old `return True` is the whole expression now)
    # re-pointed P2A-1: the condition of `_after_shell` now reads `(_stdin_path(word) or _run_time(word)) and not operand`
    # re-pointed P2A-7: `GIT_WRITES` has nine more names after `fast-import`
    # re-pointed P2A-8: the first condition of `is_git_write`'s WRITE_ACTIONS test (the old text now guards `return False`)
    # re-pointed P2A-9: the first condition of `is_git_write`'s WRITE_ACTIONS test
    # K tests.test_bashpolicy.P2cRunTimeStdinTest (test_S1_generated_class)
    # K tests.test_bashpolicy.P2cRunTimeStdinTest (test_S1_generated_class)
    # K tests.test_bashpolicy.P2cRunTimeStdinTest (test_S1_generated_class, test_S1_the_review_spellings)
    'P2C-3': ('gates/lib/bashpolicy.py', '    return any(ch in _RUN_TIME for ch in word)\n', '    return all(ch in _RUN_TIME for ch in word)\n'),
    # K tests.test_bashpolicy.P2cBisectRefsTest, P2cGitWritesTest (test_W1_is_git_write_by_kind)
    'P2C-4': ('gates/lib/bashpolicy.py', '    if sub in WRITE_UNLESS:   # F-20261210-m3ru', '    if False:   # F-20261210-m3ru'),
    # K tests.test_bashpolicy.P2cBisectRefsTest (test_B1_custom_term_slow, test_B1_read_only_log)
    'P2C-5': ('gates/lib/bashpolicy.py', '        return first is not None and first not in WRITE_UNLESS[sub]\n', '        return first is not None and first in WRITE_UNLESS[sub]\n'),
    # K tests.test_bashpolicy.P2cBisectRefsTest (test_B1_custom_term_slow: an option before the word)
    'P2C-6': ('gates/lib/bashpolicy.py', '        first = next((word for word in args if word[:1] != "-"), None)\n', '        first = next((word for word in args if word[:1] == "-"), None)\n'),
    # K tests.test_bashpolicy.P2cBisectRefsTest (test_B1_no_word_and_help_are_usage, test_R1_no_word_and_help_are_usage)
    # dropped P2C-7: :84.1 (a second id on bashpolicy.py:551, a line the table does not declare GUARD; P2C-5 keeps it)
    'P2C-8': ('gates/lib/bashpolicy.py', '    if sub in WRITE_ACTIONS:\n        return False\n', '    if sub in WRITE_ACTIONS:\n        return True\n'),
    # K tests.test_bashpolicy.P2cBisectRefsTest (test_B1_custom_term_slow, test_R1_the_reproducer: a text)
    'P2C-9': ('gates/lib/bashpolicy.py', '    return _unless_indicated(view)\n', '    return False\n'),
    # K tests.test_bashpolicy.P2cGitWritesTest (test_W1_read_forms_of_the_action_members_stay_reads: bare `bisect`, `refs`)
    # K tests.test_bashpolicy.P2cBisectRefsTest (test_B1_read_only_log, test_B1_custom_term_slow)
    # K tests.test_bashpolicy.P2cGitWritesTest (test_W1_a_ref_name_is_no_subcommand_word: `origin/refs/x`)
    # K tests.test_bashpolicy.P2cGitWritesTest (test_W1_a_ref_name_is_no_subcommand_word: `refs/heads/x`)
    # K tests.test_bashpolicy.P2cBisectRefsTest (test_B1_custom_term_slow: `bisect --term-old=fast slow`)
    'P2C-14': ('gates/lib/bashpolicy.py', '        if tok[:1] != "-":\n            nxt = tok\n', '        if True:\n            nxt = tok\n'),
    # K tests.test_bashpolicy.P2cBisectRefsTest (test_D1_an_option_between_the_subcommand_and_its_word_in_a_text; the earlier K, P2cNestedOptionsTest, did not kill it)
    # dropped P2C-15: :84.1 and line 100 (constant at gates/lib/bashpolicy.py:257, not a condition or guard)
    # K tests.test_bashpolicy.P2cTargetShapeTest (test_T1_wrong_shape_*)
    # K tests.test_bashpolicy.P2cTargetShapeTest (test_T1_wrong_shape_two_tuple, _four_tuple)
    # K tests.test_bashpolicy.P2cTargetShapeTest (test_T1_wrong_shape_frozenset_subclass)
    # K tests.test_bashpolicy.P2cTargetShapeTest (test_T1_wrong_shape_non_str_member)
    # K tests.test_bashpolicy.P2cTargetShapeTest (test_T1_wrong_shape_list_subclass)
    # K tests.test_bashpolicy.P2cTargetShapeTest (test_T1_wrong_shape_record_three)
    # K tests.test_bashpolicy.P2cTargetShapeTest (the refusal line)
    # K tests.test_githooks.UnstagedPathsTest (test_I1_index_bytes_and_paths_matrix: the empty last entry)
    # K tests.test_githooks.UnstagedPathsTest (test_I1_index_bytes_and_paths_matrix: the staged state)
    'P2C-24': ('gates/lib/gitinfo.py', 'entry[1:2] != b" "]', 'entry[0:1] != b" "]'),
    # K tests.test_githooks.UnstagedPathsTest (test_I1_index_bytes_and_paths_matrix: the untracked state)
    # dropped P2C-25: :84.1 and line 100 (argument at gates/lib/gitinfo.py:438, not a condition or guard)
    # K tests.test_githooks.UnstagedPathsTest (test_I1_index_bytes_and_paths_matrix: the renamed state)
    # dropped P2C-26: :84.1 and line 100 (argument at gates/lib/gitinfo.py:438, not a condition or guard)
    # K tests.test_githooks.UnstagedPathsTest (test_I1_index_bytes_and_paths_matrix: the stat-dirty cells)
    # dropped P2C-27: :84.1 and line 100 (argument at gates/lib/gitinfo.py:439, not a condition or guard)
    # K tests.test_githooks.UnstagedPathsTest (test_unstaged_paths_git_failure: the message names the command)
    # dropped P2C-28: :84.1 and line 100 (call at gates/lib/gitinfo.py:438, not a condition or guard)
    # K tests.test_bashpolicy.UnstagedNonUtf8Test (the fallback is taken only for this message)
    'P2C-29': ('gates/lib/bashpolicy.py', '_NOT_UTF8 = "git status --porcelain gave output that is not valid UTF-8"', '_NOT_UTF8 = "git diff --name-only gave output that is not valid UTF-8"'),
    # Part 2b, gitinfo group (hooks stream controller 18, review 3 of Task 3b.2-F; the guard statements of this round, one id each:
    # the seven exact-type refusals of F-20261211-vuva (row ET, Q-RS4-1 (A)) and the time-bound refusal of F-20261210-gbf7). The line-ending
    # limit of F-20261211-jkn8 (owner Q-HK17-1 (A)) changes no production behaviour (a docstring and the CR tests), so it has no id.
    # K tests.test_gitinfo.ExactRootTypeTest (test_ET_toplevel_subclass, _bytes, _empty)
    # K tests.test_gitinfo.ExactRootTypeTest (test_ET_head_sha_subclass, _bytes, _empty)
    # K tests.test_gitinfo.ExactRootTypeTest (test_ET_tracked_files_subclass, _bytes, _empty)
    # K tests.test_gitinfo.ExactRootTypeTest (test_ET_user_email_subclass, _bytes, _empty)
    # K tests.test_gitinfo.ExactRootTypeTest (test_ET_flagged_paths_subclass, _bytes, _empty)
    # K tests.test_gitinfo.ExactRootTypeTest (test_ET_hooks_dir_subclass, _bytes, _empty)
    # K tests.test_gitinfo.ExactRootTypeTest (test_ET_unstaged_paths_subclass, _bytes, _empty)
    # Task 3b.3 part 1c, F-20261210-gbf7 (the time bound of `_run`: the timeout refusal; a FIFO .git/config no writer feeds)
    # K tests.test_gitinfo.GitTimeoutTest (test_TO_fifo_config_without_a_writer_times_out: the TimeoutExpired is no GateError)
    # Part 2b, stdin group (hooks stream controller 18, review 3 of Task 3b.2-F): F-20261211-ky9a and -jf9g (rows SP, SL: `_stdin_path`),
    # F-20261211-nz23 (row PS: the process-substitution openers in `_run_time` and `_after_shell`). One id per changed condition; no
    # per-operand id on the openers, the dot forms or the case letters (cut 4: the generated tests SpStdinPathTest.test_SP_generated_class
    # and PsProcessSubstitutionTest.test_PS_generated_class enumerate them); the ASCII fold table is a constant, no condition. The
    # `bounded` helper of tests/test_bashpolicy.py (F-20261210-t6fa) is a test line (never mutated).
    # K tests.test_bashpolicy.SpStdinPathTest (test_SP_generated_class: `/x/../dev/stdin`, `x/../../dev/stdin`; test_SP_dot_segments_of_other_words)
    # K tests.test_bashpolicy.SpStdinPathTest (test_SL_literal_paths_keep_their_verdict: `./run.sh`, `a/./b`, `./a`)
    # K tests.test_bashpolicy.SpStdinPathTest (test_SP_generated_class: `/./dev/stdin`, `//./dev//stdin`)
    # K tests.test_bashpolicy.SpStdinPathTest (test_SL_literal_paths_keep_their_verdict: `a..b`, `...`)
    'SN-4': ('gates/lib/bashpolicy.py', '    if ".." in parts or (path[:1] == "/" and "." in parts):', '    if ".." in path or (path[:1] == "/" and "." in parts):'),
    # K tests.test_bashpolicy.SpStdinPathTest (test_SP_generated_class, test_SP_the_review_members: `/DEV/stdin`, `/Proc/self/fd/0`)
    'SN-5': ('gates/lib/bashpolicy.py', '    return path.translate(_ASCII_FOLD).startswith(("/dev/", "/proc/"))', '    return path.startswith(("/dev/", "/proc/"))'),
    # K tests.test_bashpolicy.PsProcessSubstitutionTest (test_PS_a_quoted_word_that_starts_with_an_opener)
    'SN-6': ('gates/lib/bashpolicy.py', '    if word.startswith(_OPENERS):', '    if False:'),
    # dropped SN-7: its branch is removed (dead since 7fd8907; line 77)
    # dropped SN-8: its branch is removed; a return value, not a condition (line 100)
    # Narrowing eq (hooks stream controller 19, review 3 of Task 3b.2-F; F-20261211-nz23's `=word` member, row EQ): the one condition added,
    # `_run_time`'s leading-`=` test. One id for the condition and its boundary variant (cut 2); no per-operand id (cut 4: the generated test
    # EqEqualsExpansionTest.test_EQ_generated_class enumerates the tails). F-20261129-wc8r changed no production line: no id.
    # K tests.test_bashpolicy.EqEqualsExpansionTest (test_EQ_the_named_members, test_EQ_generated_class), PsProcessSubstitutionTest (test_PS_command_path_expansion_is_refused)
    # K tests.test_bashpolicy.EqEqualsExpansionTest (test_EQS_not_leading_or_after_an_operand_keeps_the_verdict: `a=b`, `x.sh a=b`, `a=`)
    # Fix round 4, group S (hooks stream controller 20; F-20261212-sxiu, review 4D3 U1, row SC): a relative script word of a stdin
    # shell in a text that holds a directory word (`_CHDIR_WORDS`) at any level. One id per part of the two changed conditions and
    # one for the branch (cut 2); no per-member id on the words or the forms (cut 4: ScCdStdinTest.test_SC2_generated_class
    # enumerates them); `_CHDIR_WORDS` is a constant and the `moved` arguments are arguments (line 100).
    # K tests.test_bashpolicy.SpStdinPathTest (test_SL_literal_paths_keep_their_verdict: `./run.sh`), ScCdStdinTest (test_SC4_no_directory_word_keeps_the_verdict)
    'SC-1': ('gates/lib/bashpolicy.py', '    if moved and word[:1] != "/" and not operand:', '    if word[:1] != "/" and not operand:'),
    # K tests.test_bashpolicy.ScCdStdinTest (test_SC3_an_absolute_script_word_keeps_its_verdict: `/x/run.sh`)
    'SC-2': ('gates/lib/bashpolicy.py', '    if moved and word[:1] != "/" and not operand:', '    if moved and not operand:'),
    # K tests.test_bashpolicy.ScCdStdinTest (test_SC3_an_absolute_script_word_keeps_its_verdict: `/x/run.sh arg`, `/x/run.sh ./a`)
    'SC-3': ('gates/lib/bashpolicy.py', '    if moved and word[:1] != "/" and not operand:', '    if moved and word[:1] != "/":'),
    # K tests.test_bashpolicy.ScCdStdinTest (test_SC1_the_review_members, test_SC2_generated_class)
    # K tests.test_bashpolicy.ScCdStdinTest (test_SC1_the_review_members, test_SC4_no_directory_word_keeps_the_verdict)
    'SC-5': ('gates/lib/bashpolicy.py', '    moved = any(not _CHDIR_WORDS.isdisjoint(words) for words in scanned)', '    moved = any(_CHDIR_WORDS.isdisjoint(words) for words in scanned)'),
    # K tests.test_bashpolicy.ScCdStdinTest (test_SC2_a_cd_at_another_level_of_the_text: `(eval 'cd /dev'; bash stdin)`)
    'SC-6': ('gates/lib/bashpolicy.py', '    moved = any(not _CHDIR_WORDS.isdisjoint(words) for words in scanned)', '    moved = any(not _CHDIR_WORDS.isdisjoint(words) for words in scanned[:1])'),
}

KILL = {
    'R7-1': ('tests.test_bashpolicy',), 'R7-2': ('tests.test_bashpolicy',), 'R7-3': ('tests.test_bashpolicy',),
    'R7-9': ('tests.test_bashpolicy',), 'R7-13': ('tests.test_bashpolicy',), 'R7-14': ('tests.test_bashpolicy',), 'R7-15': ('tests.test_bashpolicy',), 'R7-16': ('tests.test_bashpolicy',),
    'R7-20': ('tests.test_bashpolicy',),
    'R7-21': ('tests.test_bashpolicy',), 'R7-24': ('tests.test_bashpolicy',), 
'R7-72': ('tests.test_bashpolicy',),
    'R7-82': ('tests.test_bashpolicy',), 'R7-84': ('tests.test_bashpolicy',),
    'R7-87': ('tests.test_bashpolicy',), 'R7-90': ('tests.test_bashpolicy',), 'R7-93': ('tests.test_bashpolicy',),
    'R7-95': ('tests.test_bashpolicy',),
    'R7-36': ('tests.test_bashpolicy',),
    'R7-73': ('tests.test_bashpolicy',),
    'R7-75': ('tests.test_bashpolicy',),
    'P2A-18': ('tests.test_hook_bash_rules',),
    'P2C-3': ('tests.test_bashpolicy',),
    'P2C-4': ('tests.test_bashpolicy',),
    'P2C-5': ('tests.test_bashpolicy',),
    'P2C-6': ('tests.test_bashpolicy',),
    'P2C-8': ('tests.test_bashpolicy',),
    'P2C-9': ('tests.test_bashpolicy',),
    'P2C-14': ('tests.test_bashpolicy',),
    'P2C-24': ('tests.test_githooks',),
    'P2C-29': ('tests.test_bashpolicy',),
    'SN-4': ('tests.test_bashpolicy',), 'SN-5': ('tests.test_bashpolicy',), 'SN-6': ('tests.test_bashpolicy',),
    'SC-1': ('tests.test_bashpolicy',), 'SC-2': ('tests.test_bashpolicy',), 'SC-3': ('tests.test_bashpolicy',),
'SC-5': ('tests.test_bashpolicy',), 'SC-6': ('tests.test_bashpolicy',),
}

# Guard conditions (cut 3): the refusal conditions this port adds or changes: the A2 wrapper tests, the A3 NUL test, the U2 fd-word and
# expansion predicates and the branch that uses them, the U1 quoted-word filter and its `if stdin` test; the CI sample covers the others at 25 %.
GUARD = (
    'R7-2',
    'R7-3',
    'R7-14',
    'R7-15',
    'R7-24',
    'R7-82',
    'R7-90',
    'R7-13',
    'R7-93',
    'R7-1',
    'R7-16',
    'R7-20',
    'R7-21',
    'R7-72',
    'R7-84',
    'R7-87',
    'R7-36',
    'R7-73',
    'R7-75',
    'P2C-4',
    'P2C-24',
    'SN-4',
    'SN-5',
    'SN-6',
    'SC-1',
    'SC-2',
    'SC-3',
    'SC-5',
    'SC-6',
)
# dropped P2A-15: proven 7717261c, owner 3b / V2-64
# dropped P2A-16: proven 7717261c, owner 3b / V2-64
# dropped P2A-9: proven 7717261c, owner 3b / V2-64
# dropped P2B-1: proven 7717261c, owner 3b / V2-64
# dropped P2B-2: proven 7717261c, owner 3b / V2-64
# dropped P2B-3: proven 7717261c, owner 3b / V2-64
# dropped P2B-4: proven 7717261c, owner 3b / V2-64
# dropped P2B-5: proven 7717261c, owner 3b / V2-64
# dropped P2B-6: proven 7717261c, owner 3b / V2-64
# dropped P2B-7: proven 7717261c, owner 3b / V2-64
# dropped P2B-8: proven 7717261c, owner 3b / V2-64
# dropped P2C-16: proven 7717261c, owner 3b / V2-64
# dropped P2C-19: proven 7717261c, owner 3b / V2-64
# dropped P2C-22: proven 7717261c, owner 3b / V2-64
# dropped P2C-23: proven 7717261c, owner 3b / V2-64
# dropped: proven 7717261caa64696305e972e441c3b6c8ffe79177 tests=tests.test_bashpolicy.EqEqualsExpansionTest.test_EQ_V1_code_point,tests.test_bashpolicy.EqEqualsExpansionTest.test_EQ_V1_digits,tests.test_bashpolicy.EqEqualsExpansionTest.test_EQ_generated_class,tests.test_bashpolicy.EqEqualsExpansionTest.test_EQ_the_named_members,tests.test_bashpolicy.EqEqualsExpansionTest.test_ET_run_time_is_private_and_takes_one_word,tests.test_bashpolicy.P2cRunTimeStdinTest.test_S1_generated_class,tests.test_bashpolicy.PsProcessSubstitutionTest.test_PS_V1_code_point,tests.test_bashpolicy.PsProcessSubstitutionTest.test_PS_V1_digits
# dropped: proven 7717261caa64696305e972e441c3b6c8ffe79177 tests=tests.test_bashpolicy.EqEqualsExpansionTest.test_EQS_not_leading_or_after_an_operand_keeps_the_verdict,tests.test_bashpolicy.EqEqualsExpansionTest.test_EQ_V1_code_point,tests.test_bashpolicy.EqEqualsExpansionTest.test_EQ_V1_digits,tests.test_bashpolicy.EqEqualsExpansionTest.test_ET_run_time_is_private_and_takes_one_word
# dropped: proven 4b1fadb584a52d43d680b1f8ac8ee392f9d32ebb tests=tests.test_bashpolicy.EqEqualsExpansionTest.test_EQS_not_leading_or_after_an_operand_keeps_the_verdict,tests.test_bashpolicy.EqEqualsExpansionTest.test_EQ_V1_digits,tests.test_bashpolicy.G1RuleAGeneratedTest.test_second_seed,tests.test_bashpolicy.G1RuleAGeneratedTest.test_seeded,tests.test_bashpolicy.P2aExpansionOnlyTest.test_E1_negatives_keep_their_verdict,tests.test_bashpolicy.P2aStdinPathTest.test_K1_negatives_keep_their_verdict,tests.test_bashpolicy.P2cRunTimeStdinTest.test_S1_a_real_operand_first_keeps_the_verdict,tests.test_bashpolicy.PsProcessSubstitutionTest.test_PS_V1_code_point
# dropped: proven 7717261caa64696305e972e441c3b6c8ffe79177 tests=tests.test_bashpolicy.G1RuleAGeneratedTest.test_exhaustive_A_x_D,tests.test_bashpolicy.G1RuleAGeneratedTest.test_second_seed,tests.test_bashpolicy.G1RuleAGeneratedTest.test_seeded,tests.test_bashpolicy.P2aRefWritesTest.test_W1_read_forms_keep_their_verdict,tests.test_bashpolicy.P2cBisectRefsTest.test_B1_no_word_and_help_are_usage,tests.test_bashpolicy.P2cBisectRefsTest.test_B1_read_only_help,tests.test_bashpolicy.P2cBisectRefsTest.test_B1_read_only_log,tests.test_bashpolicy.P2cBisectRefsTest.test_B1_read_only_terms
# dropped: proven 7717261caa64696305e972e441c3b6c8ffe79177 tests=tests.test_bashpolicy.P2aRefWritesTest.test_W1_generated_forms,tests.test_bashpolicy.P2aRefWritesTest.test_W1_read_forms_keep_their_verdict,tests.test_bashpolicy.P2cGitWritesTest.test_W1_write_members_are_refused_in_text_and_read_members_keep_their_verdict
# dropped: proven 7717261caa64696305e972e441c3b6c8ffe79177 tests=tests.test_bashpolicy.P2aRefWritesTest.test_W1_generated_forms,tests.test_bashpolicy.P2cBisectRefsTest.test_B1_action_bad,tests.test_bashpolicy.P2cBisectRefsTest.test_B1_action_good,tests.test_bashpolicy.P2cBisectRefsTest.test_B1_action_new,tests.test_bashpolicy.P2cBisectRefsTest.test_B1_action_old,tests.test_bashpolicy.P2cBisectRefsTest.test_B1_action_replay,tests.test_bashpolicy.P2cBisectRefsTest.test_B1_action_run,tests.test_bashpolicy.P2cBisectRefsTest.test_B1_action_skip
# dropped: proven 7717261caa64696305e972e441c3b6c8ffe79177 tests=tests.test_hook_bash_rules.P2aNulTest.test_N1_generated
# dropped: proven 7717261caa64696305e972e441c3b6c8ffe79177 tests=tests.test_hook_bash_rules.CommitWordListHookTest.test_commit_word_does_not_hide_the_base_lines,tests.test_hook_bash_rules.EnvOperandThenOptionHookTest.test_V1_digits_as_an_env_value,tests.test_hook_bash_rules.EnvOperandThenOptionHookTest.test_allowed_names_judged_as_git,tests.test_hook_bash_rules.EnvOperandThenOptionHookTest.test_operands_off_the_list,tests.test_hook_bash_rules.ExactTypesHookTest.test_exact_types_tool_input_through_the_hook,tests.test_hook_bash_rules.ExactTypesHookTest.test_input_line_for_a_tool_input_that_is_not_a_dict,tests.test_hook_bash_rules.Fix1HookTest.test_a1_base_movers_through_the_hook,tests.test_hook_bash_rules.Fix1HookTest.test_a4_remote_with_a_port
# dropped: proven 4b1fadb584a52d43d680b1f8ac8ee392f9d32ebb tests=tests.test_bashpolicy.GitWritesMembersTest.test_the_thirteen_members,tests.test_bashpolicy.P2aRefWritesTest.test_W1_generated_forms,tests.test_bashpolicy.P2aRefWritesTest.test_W1_members_of_GIT_WRITES,tests.test_bashpolicy.P2cGitWritesTest.test_W1_each_kind_is_the_policy,tests.test_bashpolicy.P2cGitWritesTest.test_W1_is_git_write_by_kind,tests.test_bashpolicy.P2cGitWritesTest.test_W1_the_diff_to_GIT_WRITES,tests.test_bashpolicy.P2cGitWritesTest.test_W1_write_members_are_refused_in_text_and_read_members_keep_their_verdict
# dropped: proven 7717261caa64696305e972e441c3b6c8ffe79177 tests=tests.test_bashpolicy.P2aRefWritesTest.test_W1_actions_are_writes_and_reads_are_not,tests.test_bashpolicy.P2cBisectRefsTest.test_B1_a_word_after_a_read_only_word_does_not_make_a_write,tests.test_bashpolicy.P2cGitWritesTest.test_W1_is_git_write_by_kind
# dropped: proven 7717261caa64696305e972e441c3b6c8ffe79177 tests=tests.test_bashpolicy.EqEqualsExpansionTest.test_EQ_V1_code_point,tests.test_bashpolicy.EqEqualsExpansionTest.test_EQ_V1_digits,tests.test_bashpolicy.EqEqualsExpansionTest.test_EQ_generated_class,tests.test_bashpolicy.EqEqualsExpansionTest.test_EQ_the_named_members,tests.test_bashpolicy.P2aExpansionOnlyTest.test_E1_V1_code_point_in_an_expansion_name,tests.test_bashpolicy.P2aExpansionOnlyTest.test_E1_V1_digits,tests.test_bashpolicy.P2aExpansionOnlyTest.test_E1_generated,tests.test_bashpolicy.P2aExpansionOnlyTest.test_E1_negatives_keep_their_verdict
# dropped: proven 7717261caa64696305e972e441c3b6c8ffe79177 tests=tests.test_bashpolicy.P2cBisectRefsTest.test_B1_no_word_and_help_are_usage,tests.test_bashpolicy.P2cBisectRefsTest.test_R1_no_word_and_help_are_usage,tests.test_bashpolicy.P2cGitWritesTest.test_W1_read_forms_of_the_action_members_stay_reads
# dropped: proven 7717261caa64696305e972e441c3b6c8ffe79177 tests=tests.test_bashpolicy.P2aRefWritesTest.test_W1_read_forms_keep_their_verdict,tests.test_bashpolicy.P2cBisectRefsTest.test_B1_custom_term_Bad,tests.test_bashpolicy.P2cBisectRefsTest.test_B1_custom_term_fast,tests.test_bashpolicy.P2cBisectRefsTest.test_B1_custom_term_good2,tests.test_bashpolicy.P2cBisectRefsTest.test_B1_custom_term_old2,tests.test_bashpolicy.P2cBisectRefsTest.test_B1_custom_term_slow,tests.test_bashpolicy.P2cBisectRefsTest.test_B1_read_only_help,tests.test_bashpolicy.P2cBisectRefsTest.test_B1_read_only_log
# dropped: proven 4b1fadb584a52d43d680b1f8ac8ee392f9d32ebb tests=tests.test_bashpolicy.P2cBisectRefsTest.test_B1_custom_term_Bad,tests.test_bashpolicy.P2cBisectRefsTest.test_B1_custom_term_fast,tests.test_bashpolicy.P2cBisectRefsTest.test_B1_custom_term_good2,tests.test_bashpolicy.P2cBisectRefsTest.test_B1_custom_term_old2,tests.test_bashpolicy.P2cBisectRefsTest.test_B1_custom_term_slow,tests.test_bashpolicy.P2cBisectRefsTest.test_B1_the_terms_option_form,tests.test_bashpolicy.P2cBisectRefsTest.test_R1_the_reproducer,tests.test_bashpolicy.P2cBisectRefsTest.test_R1_write_migrate
# dropped: proven 4b1fadb584a52d43d680b1f8ac8ee392f9d32ebb tests=tests.test_bashpolicy.P2aRefWritesTest.test_W1_read_forms_keep_their_verdict,tests.test_bashpolicy.P2cBisectRefsTest.test_B1_custom_term_Bad,tests.test_bashpolicy.P2cBisectRefsTest.test_B1_custom_term_fast,tests.test_bashpolicy.P2cBisectRefsTest.test_B1_custom_term_good2,tests.test_bashpolicy.P2cBisectRefsTest.test_B1_custom_term_old2,tests.test_bashpolicy.P2cBisectRefsTest.test_B1_custom_term_slow,tests.test_bashpolicy.P2cBisectRefsTest.test_B1_the_terms_option_form,tests.test_bashpolicy.P2cBisectRefsTest.test_R1_the_reproducer
# dropped: proven 4b1fadb584a52d43d680b1f8ac8ee392f9d32ebb tests=tests.test_bashpolicy.P2cTargetShapeTest.test_T1_wrong_shape_empty_tuple,tests.test_bashpolicy.P2cTargetShapeTest.test_T1_wrong_shape_four_tuple,tests.test_bashpolicy.P2cTargetShapeTest.test_T1_wrong_shape_two_tuple
# dropped: proven 4b1fadb584a52d43d680b1f8ac8ee392f9d32ebb tests=tests.test_bashpolicy.P2cTargetShapeTest.test_T1_wrong_shape_frozenset_subclass
# dropped: proven 7717261caa64696305e972e441c3b6c8ffe79177 tests=tests.test_bashpolicy.EqEqualsExpansionTest.test_EQ_V1_code_point,tests.test_bashpolicy.EqEqualsExpansionTest.test_EQ_V1_digits,tests.test_bashpolicy.EqEqualsExpansionTest.test_EQ_generated_class,tests.test_bashpolicy.EqEqualsExpansionTest.test_EQ_the_named_members,tests.test_bashpolicy.P2aExpansionOnlyTest.test_E1_V1_code_point_in_an_expansion_name,tests.test_bashpolicy.P2aExpansionOnlyTest.test_E1_V1_digits,tests.test_bashpolicy.P2aExpansionOnlyTest.test_E1_generated,tests.test_bashpolicy.P2aExpansionOnlyTest.test_E1_negatives_keep_their_verdict
# dropped: proven 7717261caa64696305e972e441c3b6c8ffe79177 tests=tests.test_bashpolicy.P2cTargetShapeTest.test_T1_wrong_shape_list_subclass
# dropped: proven 4b1fadb584a52d43d680b1f8ac8ee392f9d32ebb tests=tests.test_bashpolicy.P2cTargetShapeTest.test_T1_wrong_shape_record_three
# dropped: proven 4b1fadb584a52d43d680b1f8ac8ee392f9d32ebb tests=tests.test_bashpolicy.R7NulTest.test_A3_cwd_with_a_clean_absolute_argv_C,tests.test_bashpolicy.R7NulTest.test_A3_no_os_call
# dropped: proven 4b1fadb584a52d43d680b1f8ac8ee392f9d32ebb tests=tests.test_bashpolicy.R7FdRedirectTest.test_U2_empty_word_before_a_redirection_is_an_operand
# dropped: proven 4b1fadb584a52d43d680b1f8ac8ee392f9d32ebb tests=tests.test_bashpolicy.PsProcessSubstitutionTest.test_PS_generated_class,tests.test_bashpolicy.R7FdRedirectTest.test_U2_every_ascii_digit_is_an_fd_word,tests.test_bashpolicy.R7FdRedirectTest.test_U2_generated_fd_forms,tests.test_bashpolicy.R7FdRedirectTest.test_U2_spaced_forms,tests.test_bashpolicy.R7FdRedirectTest.test_U2_the_target_of_a_redirection_is_not_an_operand,tests.test_bashpolicy.R7V1Test.test_V1_digits_as_the_fd_of_a_redirection
# dropped: proven f769e1f18a8675a44ec06410095f8594b7bf1f2d tests=tests.test_bashpolicy.PsProcessSubstitutionTest.test_PS_after_an_operand_keeps_the_verdict,tests.test_bashpolicy.PsProcessSubstitutionTest.test_PS_generated_class,tests.test_bashpolicy.R6StdinShellTest.test_invariants_of_the_replaced_code,tests.test_bashpolicy.R7FdRedirectTest.test_U2_braces_that_name_nothing,tests.test_bashpolicy.R7FdRedirectTest.test_U2_every_ascii_digit_is_an_fd_word,tests.test_bashpolicy.R7FdRedirectTest.test_U2_generated_fd_forms,tests.test_bashpolicy.R7FdRedirectTest.test_U2_spaced_forms,tests.test_bashpolicy.R7FdRedirectTest.test_U2_the_target_of_a_redirection_is_not_an_operand
# dropped: proven f769e1f18a8675a44ec06410095f8594b7bf1f2d tests=tests.test_bashpolicy.AliasExpansionTest.test_alias_line_once_per_alias_and_not_doubled_with_the_command_text,tests.test_bashpolicy.AliasExpansionTest.test_plain_alias_decide_is_for_agents_only,tests.test_bashpolicy.AliasExpansionTest.test_plain_alias_members,tests.test_bashpolicy.AliasExpansionTest.test_shell_alias_members,tests.test_bashpolicy.AliasExpansionTest.test_shell_alias_through_an_alias_cycle_ends,tests.test_bashpolicy.AliasExpansionTest.test_shell_alias_through_an_alias_is_read_by_the_text_checks,tests.test_bashpolicy.AliasExpansionTest.test_shell_alias_through_an_alias_keeps_the_n_flag_and_is_refused,tests.test_bashpolicy.AliasExpansionTest.test_shell_alias_through_an_alias_without_commit_is_unchanged
# dropped: proven f769e1f18a8675a44ec06410095f8594b7bf1f2d tests=tests.test_bashpolicy.PsProcessSubstitutionTest.test_PS_generated_class,tests.test_bashpolicy.R7FdRedirectTest.test_U2_every_ascii_digit_is_an_fd_word,tests.test_bashpolicy.R7FdRedirectTest.test_U2_generated_fd_forms,tests.test_bashpolicy.R7FdRedirectTest.test_U2_spaced_forms,tests.test_bashpolicy.R7FdRedirectTest.test_U2_the_target_of_a_redirection_is_not_an_operand,tests.test_bashpolicy.R7V1Test.test_V1_digits_as_the_fd_of_a_redirection
# dropped: proven f769e1f18a8675a44ec06410095f8594b7bf1f2d tests=tests.test_bashpolicy.R7CallableTest.test_A2_state_access_abstractstaticmethod,tests.test_bashpolicy.R7CallableTest.test_A2_state_access_callable_staticmethod_subclass,tests.test_bashpolicy.R7CallableTest.test_A2_state_access_classmethod_of_a_function_of_no_arguments,tests.test_bashpolicy.R7CallableTest.test_A2_state_access_classmethod_of_a_function_of_one_argument,tests.test_bashpolicy.R7CallableTest.test_A2_state_access_classmethod_subclass,tests.test_bashpolicy.R7CallableTest.test_A2_state_access_staticmethod_of_a_function_of_no_arguments,tests.test_bashpolicy.R7CallableTest.test_A2_state_access_staticmethod_of_a_function_of_one_argument,tests.test_bashpolicy.R7CallableTest.test_A2_state_access_staticmethod_of_a_staticmethod
# dropped: proven f769e1f18a8675a44ec06410095f8594b7bf1f2d tests=tests.test_bashpolicy.R7CallableTest.test_A2_run_gates_callable_staticmethod_subclass
# dropped: proven f769e1f18a8675a44ec06410095f8594b7bf1f2d tests=tests.test_bashpolicy.EqEqualsExpansionTest.test_EQS_not_leading_or_after_an_operand_keeps_the_verdict,tests.test_bashpolicy.EqEqualsExpansionTest.test_EQ_V1_code_point,tests.test_bashpolicy.EqEqualsExpansionTest.test_EQ_V1_digits,tests.test_bashpolicy.P2aExpansionOnlyTest.test_E1_negatives_keep_their_verdict,tests.test_bashpolicy.P2aStdinPathTest.test_K1_V1_code_point_in_the_path,tests.test_bashpolicy.P2aStdinPathTest.test_K1_V1_digits_in_the_path,tests.test_bashpolicy.P2aStdinPathTest.test_K1_negatives_keep_their_verdict,tests.test_bashpolicy.P2aStdinPathTest.test_K1_the_limit_a_relative_path_to_stdin_is_not_listed
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_bashpolicy.AliasExpansionTest.test_alias_line_once_per_alias_and_not_doubled_with_the_command_text,tests.test_bashpolicy.AliasExpansionTest.test_plain_alias_decide_is_for_agents_only,tests.test_bashpolicy.AliasExpansionTest.test_plain_alias_members,tests.test_bashpolicy.AliasExpansionTest.test_shell_alias_members,tests.test_bashpolicy.AliasExpansionTest.test_shell_alias_through_an_alias_cycle_ends,tests.test_bashpolicy.AliasExpansionTest.test_shell_alias_through_an_alias_is_read_by_the_text_checks,tests.test_bashpolicy.AliasExpansionTest.test_shell_alias_through_an_alias_keeps_the_n_flag_and_is_refused,tests.test_bashpolicy.AliasExpansionTest.test_shell_alias_through_an_alias_without_commit_is_unchanged
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_bashpolicy.PsProcessSubstitutionTest.test_PS_generated_class,tests.test_bashpolicy.R7FdRedirectTest.test_U2_every_ascii_digit_is_an_fd_word,tests.test_bashpolicy.R7FdRedirectTest.test_U2_generated_fd_forms,tests.test_bashpolicy.R7FdRedirectTest.test_U2_spaced_forms,tests.test_bashpolicy.R7FdRedirectTest.test_U2_the_target_of_a_redirection_is_not_an_operand,tests.test_bashpolicy.R7V1Test.test_V1_digits_as_the_fd_of_a_redirection
# dropped: proven 4b1fadb584a52d43d680b1f8ac8ee392f9d32ebb tests=tests.test_bashpolicy.R7FdRedirectTest.test_U2_digit_word_is_an_operand_without_a_redirection,tests.test_bashpolicy.R7FdRedirectTest.test_U2_empty_word_before_a_redirection_is_an_operand,tests.test_bashpolicy.R7FdRedirectTest.test_U2_every_ascii_digit_is_an_fd_word,tests.test_bashpolicy.R7FdRedirectTest.test_U2_script_operand_before_the_redirection_keeps_its_verdict,tests.test_bashpolicy.R7V1Test.test_V1_digits_as_the_fd_of_a_redirection
# dropped: proven 4b1fadb584a52d43d680b1f8ac8ee392f9d32ebb tests=tests.test_bashpolicy.EqEqualsExpansionTest.test_EQS_not_leading_or_after_an_operand_keeps_the_verdict,tests.test_bashpolicy.EqEqualsExpansionTest.test_EQ_V1_base_exception_group,tests.test_bashpolicy.EqEqualsExpansionTest.test_EQ_V1_code_point,tests.test_bashpolicy.EqEqualsExpansionTest.test_EQ_V1_digits,tests.test_bashpolicy.EqEqualsExpansionTest.test_EQ_generated_class,tests.test_bashpolicy.EqEqualsExpansionTest.test_EQ_no_git_token_is_not_refused,tests.test_bashpolicy.EqEqualsExpansionTest.test_EQ_the_named_members,tests.test_bashpolicy.G1RuleAGeneratedTest.test_exhaustive_A_x_D
# dropped: proven 4b1fadb584a52d43d680b1f8ac8ee392f9d32ebb tests=tests.test_bashpolicy.AliasExpansionTest.test_alias_line_once_per_alias_and_not_doubled_with_the_command_text,tests.test_bashpolicy.AliasExpansionTest.test_plain_alias_decide_is_for_agents_only,tests.test_bashpolicy.AliasExpansionTest.test_plain_alias_members,tests.test_bashpolicy.AliasExpansionTest.test_shell_alias_members,tests.test_bashpolicy.AliasExpansionTest.test_shell_alias_through_an_alias_cycle_ends,tests.test_bashpolicy.AliasExpansionTest.test_shell_alias_through_an_alias_is_read_by_the_text_checks,tests.test_bashpolicy.AliasExpansionTest.test_shell_alias_through_an_alias_keeps_the_n_flag_and_is_refused,tests.test_bashpolicy.AliasExpansionTest.test_shell_alias_through_an_alias_without_commit_is_unchanged
# dropped: proven 4b1fadb584a52d43d680b1f8ac8ee392f9d32ebb tests=tests.test_bashpolicy.EqEqualsExpansionTest.test_EQS_not_leading_or_after_an_operand_keeps_the_verdict,tests.test_bashpolicy.EqEqualsExpansionTest.test_EQ_V1_code_point,tests.test_bashpolicy.EqEqualsExpansionTest.test_EQ_V1_digits,tests.test_bashpolicy.G1RuleAGeneratedTest.test_second_seed,tests.test_bashpolicy.G1RuleAGeneratedTest.test_seeded,tests.test_bashpolicy.P2aExpansionOnlyTest.test_E1_negatives_keep_their_verdict,tests.test_bashpolicy.P2aNestedNoVerifyTest.test_D1_generated,tests.test_bashpolicy.P2aNestedNoVerifyTest.test_D1_negatives_and_the_other_checks_keep_their_verdict
# dropped: proven 4b1fadb584a52d43d680b1f8ac8ee392f9d32ebb tests=tests.test_bashpolicy.ScCdStdinHookTest.test_SC1_through_the_hook,tests.test_bashpolicy.ScCdStdinTest.test_SC1_the_review_members,tests.test_bashpolicy.ScCdStdinTest.test_SC2_a_cd_at_another_level_of_the_text,tests.test_bashpolicy.ScCdStdinTest.test_SC2_generated_class,tests.test_bashpolicy.ScCdStdinTest.test_SC2_other_directory_words,tests.test_bashpolicy.ScCdStdinTest.test_SC5_a_git_token_after_the_shell_gets_the_line_a_dev_stdin_operand_gets,tests.test_bashpolicy.ScCdStdinTest.test_SC_V1_digits,tests.test_bashpolicy.ScCdStdinTest.test_SC_V2_code_point
# dropped: proven 4b1fadb584a52d43d680b1f8ac8ee392f9d32ebb tests=tests.test_bashpolicy.SpStdinPathTest.test_SP_V1_code_point,tests.test_bashpolicy.SpStdinPathTest.test_SP_V1_digits,tests.test_bashpolicy.SpStdinPathTest.test_SP_dot_segments_of_other_words,tests.test_bashpolicy.SpStdinPathTest.test_SP_generated_class,tests.test_bashpolicy.SpStdinPathTest.test_SP_option_and_position,tests.test_bashpolicy.SpStdinPathTest.test_SP_the_review_members
# dropped: proven 4b1fadb584a52d43d680b1f8ac8ee392f9d32ebb tests=tests.test_bashpolicy.P2aStdinPathTest.test_K1_negatives_keep_their_verdict,tests.test_bashpolicy.P2aStdinPathTest.test_K1_the_limit_a_relative_path_to_stdin_is_not_listed,tests.test_bashpolicy.P2cRunTimeStdinTest.test_S1_negatives_keep_their_verdict,tests.test_bashpolicy.R7FdRedirectTest.test_U2_script_operand_before_the_redirection_keeps_its_verdict,tests.test_bashpolicy.ScCdStdinTest.test_SC4_no_directory_word_keeps_the_verdict,tests.test_bashpolicy.SpStdinPathTest.test_ET_the_private_helpers_and_public_signatures,tests.test_bashpolicy.SpStdinPathTest.test_SL_literal_paths_keep_their_verdict,tests.test_bashpolicy.SpStdinPathTest.test_SP_V1_code_point
# dropped: proven 4b1fadb584a52d43d680b1f8ac8ee392f9d32ebb tests=tests.test_bashpolicy.SpStdinPathTest.test_ET_the_private_helpers_and_public_signatures,tests.test_bashpolicy.SpStdinPathTest.test_SP_V1_code_point,tests.test_bashpolicy.SpStdinPathTest.test_SP_V1_digits,tests.test_bashpolicy.SpStdinPathTest.test_SP_dot_segments_of_other_words,tests.test_bashpolicy.SpStdinPathTest.test_SP_generated_class,tests.test_bashpolicy.SpStdinPathTest.test_SP_option_and_position,tests.test_bashpolicy.SpStdinPathTest.test_SP_the_review_members
