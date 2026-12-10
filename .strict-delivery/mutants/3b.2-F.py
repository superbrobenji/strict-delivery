M = {
    # Task 3b.2-F part 1 (fix round 7a ported, R6a-2, R6a-3, R6b-1..3, U-1, U-2), gates/lib/bashpolicy.py: _CALLABLE_WRAPPERS and its two
    # uses (R6a-2), target_root's NUL refusal (R6a-3), _DIGITS, _expands, _no_operand, _after_shell, _stdin_shell (U-2), _nested_views
    # (U-1) and `_ansi_escape(one)` (B2). Cuts of stream-common lines 84-90 applied (cut 1: per-operand ids only on guard conditions, one
    # id for every other changed condition; cut 2: comparisons only as boundary variants; cut 3: GUARD; cut 4: no per-operand id on an
    # operand a generated test matrix enumerates; cut 5: no extra id for a finding fixed with a red-on-parent transcript; message
    # rule: one id per distinct message). Every id is killed by tests.test_bashpolicy (the K comment names the tests).
    # SPLIT on 3.9 (expected, equivalent there): R7-1, R7-2 and R7-6 (a staticmethod object is not callable on 3.9, so the plain
    #     `not callable` refusal already gives the text; they are killed on 3.13 only).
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
    'R7-5': ('gates/lib/bashpolicy.py', '_CALLABLE_WRAPPERS):   # row A2 (R6a-2): the same text on 3.9 and 3.13\n            raise TypeError("Policy.state_access must be callable")', '_CALLABLE_WRAPPERS):   # row A2 (R6a-2): the same text on 3.9 and 3.13\n            raise TypeError("Policy.state_access must be callable.")'),
    # K tests.test_bashpolicy.R7CallableTest (test_A2_state_access_staticmethod_*: 3.13)
    'R7-6': ('gates/lib/bashpolicy.py', 'if isinstance(run_gates, _CALLABLE_WRAPPERS):   # row A2 (R6a-2)', 'if isinstance(None, _CALLABLE_WRAPPERS):   # row A2 (R6a-2)'),
    # K tests.test_bashpolicy.R7CallableTest (test_A2_run_gates_staticmethod_*: 3.13 only; SPLIT expected, equivalent on 3.9)
    'R7-7': ('gates/lib/bashpolicy.py', 'if isinstance(run_gates, _CALLABLE_WRAPPERS):   # row A2 (R6a-2)', 'if not isinstance(run_gates, _CALLABLE_WRAPPERS):   # row A2 (R6a-2)'),
    # K tests.test_bashpolicy.R7CallableTest (test_A2_run_gates_function_of_one_argument)
    'R7-9': ('gates/lib/bashpolicy.py', '_CALLABLE_WRAPPERS):   # row A2 (R6a-2): the same text on 3.9 and 3.13\n        raise TypeError("run_gates must be callable")', '_CALLABLE_WRAPPERS):   # row A2 (R6a-2): the same text on 3.9 and 3.13\n        raise TypeError("run_gates must be callable.")'),
    # K tests.test_bashpolicy.R7CallableTest (test_A2_run_gates_staticmethod_*: 3.13)
    'R7-10': ('gates/lib/bashpolicy.py', '    for path in (where, p.cwd):', '    for path in (where,):'),
    # K tests.test_bashpolicy.R7NulTest (test_A3_cwd_with_a_clean_absolute_argv_C), R7NulGeneratedTest
    'R7-13': ('gates/lib/bashpolicy.py', '    for path in (where, p.cwd):', '    for path in (p.cwd,):'),
    # K tests.test_bashpolicy.R7NulTest (test_A3_argv_C_relative_middle)
    'R7-14': ('gates/lib/bashpolicy.py', '        if "\\0" in path:', '        if "\\0" not in path:'),
    # K tests.test_bashpolicy.R7NulTest (test_A3_cwd_middle, test_A3_without_a_nul_the_verdict_is_unchanged)
    'R7-15': ('gates/lib/bashpolicy.py', '        if "\\0" in path:', '        if "\\1" in path:'),
    # K tests.test_bashpolicy.R7NulTest (test_A3_cwd_middle)
    'R7-16': ('gates/lib/bashpolicy.py', '            return None, ["FAIL hook.bash.target: %s has no git top level; %s" % (safe_text(path), _WAY)]', '            return where, ["FAIL hook.bash.target: %s has no git top level; %s" % (safe_text(path), _WAY)]'),
    # K tests.test_bashpolicy.R7NulTest (test_A3_cwd_middle)
    'R7-17': ('gates/lib/bashpolicy.py', '            return None, ["FAIL hook.bash.target: %s has no git top level; %s" % (safe_text(path), _WAY)]', '            return None, ["FAIL hook.bash.target: %s has no git top level; %s" % (safe_text(where), _WAY)]'),
    # K tests.test_bashpolicy.R7NulTest (test_A3_cwd_with_a_clean_absolute_argv_C)
    'R7-18': ('gates/lib/bashpolicy.py', '            return None, ["FAIL hook.bash.target: %s has no git top level; %s" % (safe_text(path), _WAY)]', '            return None, ["FAIL hook.bash.target: %s has no git top level; %s" % (safe_text(p.cwd), _WAY)]'),
    # K tests.test_bashpolicy.R7NulTest (test_A3_argv_C_relative_middle)
    'R7-20': ('gates/lib/bashpolicy.py', '            return None, ["FAIL hook.bash.target: %s has no git top level; %s" % (safe_text(path), _WAY)]', '            return None, ["FAIL hook.bash.target: %s has no git top level %s" % (safe_text(path), _WAY)]'),
    # K tests.test_bashpolicy.R7NulTest (test_A3_cwd_middle)
    'R7-21': ('gates/lib/bashpolicy.py', '_DIGITS = frozenset("0123456789")\n', '_DIGITS = frozenset("123456789")\n'),
    # K tests.test_bashpolicy.R7FdRedirectTest (test_U2_every_ascii_digit_is_an_fd_word: 0)
    'R7-24': ('gates/lib/bashpolicy.py', '    if ahead in _REDIRECTS and (word[:1] == "{" and word[-1:] == "}" and len(word) > 2 or word and _DIGITS.issuperset(word)):\n', '    if ahead not in _REDIRECTS and (word[:1] == "{" and word[-1:] == "}" and len(word) > 2 or word and _DIGITS.issuperset(word)):\n'),
    # K tests.test_bashpolicy.R7FdRedirectTest (test_U2_generated_fd_forms)
    'R7-27': ('gates/lib/bashpolicy.py', '    if ahead in _REDIRECTS and (word[:1] == "{" and word[-1:] == "}" and len(word) > 2 or word and _DIGITS.issuperset(word)):\n', '    if ahead in _REDIRECTS and (word[:1] != "{" and word[-1:] == "}" and len(word) > 2 or word and _DIGITS.issuperset(word)):\n'),
    # K tests.test_bashpolicy.R7FdRedirectTest (test_U2_named_fd)
    'R7-30': ('gates/lib/bashpolicy.py', '    if ahead in _REDIRECTS and (word[:1] == "{" and word[-1:] == "}" and len(word) > 2 or word and _DIGITS.issuperset(word)):\n', '    if ahead in _REDIRECTS and (word[:1] == "{" and word[-1:] != "}" and len(word) > 2 or word and _DIGITS.issuperset(word)):\n'),
    # K tests.test_bashpolicy.R7FdRedirectTest (test_U2_named_fd)
    'R7-33': ('gates/lib/bashpolicy.py', '    if ahead in _REDIRECTS and (word[:1] == "{" and word[-1:] == "}" and len(word) > 2 or word and _DIGITS.issuperset(word)):\n', '    if ahead in _REDIRECTS and (word[:1] == "{" and word[-1:] == "}" and len(word) >= 2 or word and _DIGITS.issuperset(word)):\n'),
    # K tests.test_bashpolicy.R7FdRedirectTest (test_U2_braces_that_name_nothing: `{}`)
    'R7-35': ('gates/lib/bashpolicy.py', '    if ahead in _REDIRECTS and (word[:1] == "{" and word[-1:] == "}" and len(word) > 2 or word and _DIGITS.issuperset(word)):\n', '    if ahead in _REDIRECTS and (word[:1] == "{" and word[-1:] == "}" and len(word) > 2 and word and _DIGITS.issuperset(word)):\n'),
    # K tests.test_bashpolicy.R7FdRedirectTest (test_U2_named_fd, test_U2_generated_fd_forms)
    'R7-37': ('gates/lib/bashpolicy.py', '    if ahead in _REDIRECTS and (word[:1] == "{" and word[-1:] == "}" and len(word) > 2 or word and _DIGITS.issuperset(word)):\n', '    if ahead in _REDIRECTS and (word[:1] == "{" and word[-1:] == "}" and len(word) > 2 or _DIGITS.issuperset(word)):\n'),
    # K tests.test_bashpolicy.R7FdRedirectTest (test_U2_empty_word_before_a_redirection_is_an_operand)
    'R7-38': ('gates/lib/bashpolicy.py', '    if ahead in _REDIRECTS and (word[:1] == "{" and word[-1:] == "}" and len(word) > 2 or word and _DIGITS.issuperset(word)):\n', '    if ahead in _REDIRECTS and (word[:1] == "{" and word[-1:] == "}" and len(word) > 2 or word and _DIGITS.issubset(word)):\n'),
    # K tests.test_bashpolicy.R7FdRedirectTest (test_U2_generated_fd_forms)
    'R7-40': ('gates/lib/bashpolicy.py', '        return True\n    return _expands(word)\n', '        return False\n    return _expands(word)\n'),
    # K tests.test_bashpolicy.R7FdRedirectTest (test_U2_generated_fd_forms)
    'R7-41': ('gates/lib/bashpolicy.py', '    return _expands(word)\n', '    return not _expands(word)\n'),
    # K tests.test_bashpolicy.R7FdRedirectTest (test_U2_expansion_form0)
    'R7-43': ('gates/lib/bashpolicy.py', '_DOLLAR_SPECIALS = frozenset("@*?$!#-")', '_DOLLAR_SPECIALS = frozenset("*?$!#-")'),
    # K tests.test_bashpolicy.R7FdRedirectTest (test_U2_expansion_form11: `$@`)
    'R7-46': ('gates/lib/bashpolicy.py', '    if word[:1] == "`":\n        return word[-1:] == "`"\n', '    if word[:1] != "`":\n        return word[-1:] == "`"\n'),
    # K tests.test_bashpolicy.R7FdRedirectTest (test_U2_expansion_form5: the backtick form)
    'R7-47': ('gates/lib/bashpolicy.py', '    if word[:1] == "`":\n        return word[-1:] == "`"\n', '    if word[:1] == "`":\n        return word[-1:] != "`"\n'),
    # K tests.test_bashpolicy.R7FdRedirectTest (test_U2_expansion_form5)
    'R7-51': ('gates/lib/bashpolicy.py', '    if word[:1] != "$":\n        return False\n', '    if word[:1] == "$":\n        return False\n'),
    # K tests.test_bashpolicy.R7FdRedirectTest (test_U2_expansion_form0)
    'R7-54': ('gates/lib/bashpolicy.py', '    tail = word[1:]\n', '    tail = word[2:]\n'),
    # K tests.test_bashpolicy.R7FdRedirectTest (test_U2_expansion_form0)
    'R7-55': ('gates/lib/bashpolicy.py', '    if tail[:1] == "{":\n', '    if tail[:1] != "{":\n'),
    # K tests.test_bashpolicy.R7FdRedirectTest (test_U2_expansion_form2: `${x}`)
    'R7-57': ('gates/lib/bashpolicy.py', '        return tail[-1:] == "}" and "}" not in tail[:-1]\n', '        return tail[-1:] != "}" and "}" not in tail[:-1]\n'),
    # K tests.test_bashpolicy.R7FdRedirectTest (test_U2_expansion_form2)
    'R7-60': ('gates/lib/bashpolicy.py', '        return tail[-1:] == "}" and "}" not in tail[:-1]\n', '        return tail[-1:] == "}" and "}" in tail[:-1]\n'),
    # K tests.test_bashpolicy.R7FdRedirectTest (test_U2_expansion_form2)
    'R7-62': ('gates/lib/bashpolicy.py', '    return tail == "" or tail in _DOLLAR_SPECIALS or _ASCII_ALNUM.issuperset(tail.replace("_", ""))\n', '    return tail != "" or tail in _DOLLAR_SPECIALS or _ASCII_ALNUM.issuperset(tail.replace("_", ""))\n'),
    # K tests.test_bashpolicy.R7FdRedirectTest (test_U2_expansion_form3: the lone `$` of `$(echo)`)
    'R7-64': ('gates/lib/bashpolicy.py', '    return tail == "" or tail in _DOLLAR_SPECIALS or _ASCII_ALNUM.issuperset(tail.replace("_", ""))\n', '    return tail == "" or tail not in _DOLLAR_SPECIALS or _ASCII_ALNUM.issuperset(tail.replace("_", ""))\n'),
    # K tests.test_bashpolicy.R7FdRedirectTest (test_U2_expansion_form7: `$?`)
    'R7-67': ('gates/lib/bashpolicy.py', '    return tail == "" or tail in _DOLLAR_SPECIALS or _ASCII_ALNUM.issuperset(tail.replace("_", ""))\n', '    return tail == "" or tail in _DOLLAR_SPECIALS or _ASCII_ALNUM.issuperset(tail)\n'),
    # K tests.test_bashpolicy.R7FdRedirectTest (test_U2_expansion_form6: `$_`)
    'R7-69': ('gates/lib/bashpolicy.py', '    if _no_operand(word, ahead):   # row U2\n        return False, operand, forced\n', '    if not _no_operand(word, ahead):   # row U2\n        return False, operand, forced\n'),
    # K tests.test_bashpolicy.R7FdRedirectTest (test_U2_expansion_form0)
    'R7-71': ('gates/lib/bashpolicy.py', '    if _no_operand(word, ahead):   # row U2\n        return False, operand, forced\n', '    if _no_operand(word, ""):   # row U2\n        return False, operand, forced\n'),
    # K tests.test_bashpolicy.R7FdRedirectTest (test_U2_generated_fd_forms)
    'R7-72': ('gates/lib/bashpolicy.py', '    if _no_operand(word, ahead):   # row U2\n        return False, operand, forced\n', '    if _no_operand(word, ahead):   # row U2\n        return False, True, forced\n'),
    # K tests.test_bashpolicy.R7FdRedirectTest (test_U2_expansion_form0)
    'R7-76': ('gates/lib/bashpolicy.py', '    padded = words + (";",)\n', '    padded = words + ("",)\n'),
    # K tests.test_bashpolicy.R6StdinShellTest (test_S1_env)
    'R7-77': ('gates/lib/bashpolicy.py', '    for at, word in enumerate(padded):\n', '    for at, word in enumerate(padded, 1):\n'),
    # K tests.test_bashpolicy.R7FdRedirectTest (test_U2_generated_fd_forms)
    'R7-78': ('gates/lib/bashpolicy.py', '            states = {_after_shell(state, word, padded[at + 1]) for state in states}\n', '            states = {_after_shell(state, word, padded[at]) for state in states}\n'),
    # K tests.test_bashpolicy.R7FdRedirectTest (test_U2_generated_fd_forms)
    'R7-80': ('gates/lib/bashpolicy.py', '            states = {_after_shell(state, word, padded[at + 1]) for state in states}\n', '            states = {_after_shell(state, word, padded[at + 2]) for state in states}\n'),
    # K tests.test_bashpolicy.R6StdinShellTest (test_invariants_of_the_replaced_code: IndexError)
    'R7-82': ('gates/lib/bashpolicy.py', '            quoted.extend(word for word in words if any(ch in word for ch in "\\"\'\\\\"))\n', '            quoted.extend(word for word in words if all(ch in word for ch in "\\"\'\\\\"))\n'),
    # K tests.test_bashpolicy.R7SplitFeedTest (test_U1_reproducers)
    'R7-84': ('gates/lib/bashpolicy.py', '            quoted.extend(word for word in words if any(ch in word for ch in "\\"\'\\\\"))\n', '            quoted.extend(word for word in words if any(ch in word for ch in "\\"\\\\"))\n'),
    # K tests.test_bashpolicy.R7SplitFeedTest (test_U1_reproducers: `g''it`)
    'R7-87': ('gates/lib/bashpolicy.py', '            quoted.extend(word for word in words if any(ch in word for ch in "\\"\'\\\\"))\n', '            quoted.extend(word for word in () if any(ch in word for ch in "\\"\'\\\\"))\n'),
    # K tests.test_bashpolicy.R7SplitFeedTest (test_U1_reproducers)
    'R7-89': ('gates/lib/bashpolicy.py', '    if stdin:   # row U1', '    if not stdin:   # row U1'),
    # K tests.test_bashpolicy.R7SplitFeedTest (test_U1_reproducers)
    'R7-90': ('gates/lib/bashpolicy.py', '    if stdin:   # row U1', '    if True:   # row U1'),
    # K tests.test_bashpolicy.R7SplitFeedTest (test_U1_no_stdin_shell_no_new_view)
    'R7-93': ('gates/lib/bashpolicy.py', '        views.extend((word, " ".join(shellscan.scan(word).words)) for word in quoted)\n', '        views.extend((word, word) for word in quoted)\n'),
    # K tests.test_bashpolicy.R7SplitFeedTest (test_U1_reproducers)
    'R7-95': ('gates/lib/bashpolicy.py', '            refused = refused or (bool(nested) and _ansi_escape(one))\n', '            refused = refused or (bool(nested) and _ansi_escape(text))\n'),
    # K tests.test_bashpolicy.R7AnsiTest (test_B2_c_form0..6, test_B2_eval_form0..6: the outer text holds `$\'`, not `$'`)
    # dropped R7-4: cut 1: `issubclass` instead of `isinstance` is an operand variant of the condition held by the isinstance negation id (R7-3 for state_access, R7-7 for run_gates) and the None id (R7-2, R7-6)
    # dropped R7-8: cut 1: `issubclass` instead of `isinstance` is an operand variant of the condition held by the isinstance negation id (R7-3 for state_access, R7-7 for run_gates) and the None id (R7-2, R7-6)
    # dropped R7-11: cut 4: the path role of target_root's NUL loop is enumerated by tests.test_bashpolicy.R7NulGeneratedTest (path role x file state x NUL position); R7-10 and R7-13 hold the loop's operands, one id per condition
    # dropped R7-12: cut 4: the path role of target_root's NUL loop is enumerated by tests.test_bashpolicy.R7NulGeneratedTest (path role x file state x NUL position); R7-10 and R7-13 hold the loop's operands, one id per condition
    # dropped R7-19: message rule: one id per distinct message; R7-20 holds the `has no git top level` text
    # dropped R7-22: cut 4: the digits of _DIGITS are enumerated by test_U2_every_ascii_digit_is_an_fd_word (R7FdRedirectTest); R7-21 holds the set, one id per condition
    # dropped R7-23: cut 4: the digits of _DIGITS are enumerated by test_U2_every_ascii_digit_is_an_fd_word (R7FdRedirectTest); R7-21 holds the set, one id per condition
    # dropped R7-25: cut 4: an operand of the fd-word condition of _no_operand, enumerated by test_U2_generated_fd_forms (the ten fd forms x shell x prefix x option, exhaustive); R7-24, R7-27, R7-30, R7-33, R7-35, R7-37 and R7-38 hold the condition
    # dropped R7-26: cut 4: an operand of the fd-word condition of _no_operand, enumerated by test_U2_generated_fd_forms (the ten fd forms x shell x prefix x option, exhaustive); R7-24, R7-27, R7-30, R7-33, R7-35, R7-37 and R7-38 hold the condition
    # dropped R7-28: cut 4: an operand of the fd-word condition of _no_operand, enumerated by test_U2_generated_fd_forms (the ten fd forms x shell x prefix x option, exhaustive); R7-24, R7-27, R7-30, R7-33, R7-35, R7-37 and R7-38 hold the condition
    # dropped R7-29: cut 4: an operand of the fd-word condition of _no_operand, enumerated by test_U2_generated_fd_forms (the ten fd forms x shell x prefix x option, exhaustive); R7-24, R7-27, R7-30, R7-33, R7-35, R7-37 and R7-38 hold the condition
    # dropped R7-31: cut 4: an operand of the fd-word condition of _no_operand, enumerated by test_U2_generated_fd_forms (the ten fd forms x shell x prefix x option, exhaustive); R7-24, R7-27, R7-30, R7-33, R7-35, R7-37 and R7-38 hold the condition
    # dropped R7-32: cut 4: an operand of the fd-word condition of _no_operand, enumerated by test_U2_generated_fd_forms (the ten fd forms x shell x prefix x option, exhaustive); R7-24, R7-27, R7-30, R7-33, R7-35, R7-37 and R7-38 hold the condition
    # dropped R7-34: cut 4: an operand of the fd-word condition of _no_operand, enumerated by test_U2_generated_fd_forms (the ten fd forms x shell x prefix x option, exhaustive); R7-24, R7-27, R7-30, R7-33, R7-35, R7-37 and R7-38 hold the condition
    # dropped R7-36: cut 4: an operand of the fd-word condition of _no_operand, enumerated by test_U2_generated_fd_forms (the ten fd forms x shell x prefix x option, exhaustive); R7-24, R7-27, R7-30, R7-33, R7-35, R7-37 and R7-38 hold the condition
    # dropped R7-39: cut 4: an operand of the fd-word condition of _no_operand, enumerated by test_U2_generated_fd_forms (the ten fd forms x shell x prefix x option, exhaustive); R7-24, R7-27, R7-30, R7-33, R7-35, R7-37 and R7-38 hold the condition
    # dropped R7-42: cut 1: `return False` and `return not _expands(word)` change the same return of _no_operand; R7-41 holds it
    # dropped R7-44: cut 4: the one-character parameters of _DOLLAR_SPECIALS are enumerated by test_U2_expansion_form0..14; R7-43 holds the set
    # dropped R7-45: cut 4: the one-character parameters of _DOLLAR_SPECIALS are enumerated by test_U2_expansion_form0..14; R7-43 holds the set
    # dropped R7-48: cut 1: operand variants of the backtick condition of _expands; R7-46 and R7-47 hold it (== to !=)
    # dropped R7-49: cut 1: operand variants of the backtick condition of _expands; R7-46 and R7-47 hold it (== to !=)
    # dropped R7-50: cut 1: operand variants of the backtick condition of _expands; R7-46 and R7-47 hold it (== to !=)
    # dropped R7-52: cut 1: operand variants of `if word[:1] != "$"` of _expands; R7-51 holds it
    # dropped R7-53: cut 1: operand variants of `if word[:1] != "$"` of _expands; R7-51 holds it
    # dropped R7-56: cut 1 and cut 2: operand variants of the `${x}` condition of _expands; R7-55, R7-57 and R7-60 hold it (== to !=)
    # dropped R7-58: cut 1 and cut 2: operand variants of the `${x}` condition of _expands; R7-55, R7-57 and R7-60 hold it (== to !=)
    # dropped R7-59: cut 1 and cut 2: operand variants of the `${x}` condition of _expands; R7-55, R7-57 and R7-60 hold it (== to !=)
    # dropped R7-61: cut 1 and cut 2: operand variants of the `${x}` condition of _expands; R7-55, R7-57 and R7-60 hold it (== to !=)
    # dropped R7-63: cut 4: operands of the name return of _expands, enumerated by test_U2_expansion_form0..14; R7-62, R7-64 and R7-67 hold the condition
    # dropped R7-65: cut 4: operands of the name return of _expands, enumerated by test_U2_expansion_form0..14; R7-62, R7-64 and R7-67 hold the condition
    # dropped R7-66: cut 4: operands of the name return of _expands, enumerated by test_U2_expansion_form0..14; R7-62, R7-64 and R7-67 hold the condition
    # dropped R7-68: cut 4: operands of the name return of _expands, enumerated by test_U2_expansion_form0..14; R7-62, R7-64 and R7-67 hold the condition
    # dropped R7-70: cut 1: return-operand variants of the _no_operand branch of _after_shell; R7-69 and R7-72 hold it
    # dropped R7-73: cut 1: return-operand variants of the _no_operand branch of _after_shell; R7-69 and R7-72 hold it
    # dropped R7-74: cut 1: return-operand variants of the _no_operand branch of _after_shell; R7-69 and R7-72 hold it
    # dropped R7-75: cut 1: return-operand variants of the _no_operand branch of _after_shell; R7-69 and R7-72 hold it
    # dropped R7-79: cut 4: index variants of `padded[at + 1]`, enumerated by test_U2_generated_fd_forms; R7-78 and R7-80 hold the call
    # dropped R7-81: cut 4: index variants of `padded[at + 1]`, enumerated by test_U2_generated_fd_forms; R7-78 and R7-80 hold the call
    # dropped R7-83: cut 4: operand variants of the quoted-word filter and of the added views, enumerated by test_U1_generated and test_U1_reproducers (the split classes `""`, `''`, backslash); R7-82, R7-84, R7-87, R7-89, R7-90 and R7-93 hold the lines
    # dropped R7-85: cut 4: operand variants of the quoted-word filter and of the added views, enumerated by test_U1_generated and test_U1_reproducers (the split classes `""`, `''`, backslash); R7-82, R7-84, R7-87, R7-89, R7-90 and R7-93 hold the lines
    # dropped R7-86: cut 4: operand variants of the quoted-word filter and of the added views, enumerated by test_U1_generated and test_U1_reproducers (the split classes `""`, `''`, backslash); R7-82, R7-84, R7-87, R7-89, R7-90 and R7-93 hold the lines
    # dropped R7-88: cut 4: operand variants of the quoted-word filter and of the added views, enumerated by test_U1_generated and test_U1_reproducers (the split classes `""`, `''`, backslash); R7-82, R7-84, R7-87, R7-89, R7-90 and R7-93 hold the lines
    # dropped R7-91: cut 4: operand variants of the quoted-word filter and of the added views, enumerated by test_U1_generated and test_U1_reproducers (the split classes `""`, `''`, backslash); R7-82, R7-84, R7-87, R7-89, R7-90 and R7-93 hold the lines
    # dropped R7-92: cut 4: operand variants of the quoted-word filter and of the added views, enumerated by test_U1_generated and test_U1_reproducers (the split classes `""`, `''`, backslash); R7-82, R7-84, R7-87, R7-89, R7-90 and R7-93 hold the lines
    # dropped R7-94: cut 4: operand variants of the quoted-word filter and of the added views, enumerated by test_U1_generated and test_U1_reproducers (the split classes `""`, `''`, backslash); R7-82, R7-84, R7-87, R7-89, R7-90 and R7-93 hold the lines
}

KILL = {
    'R7-1': ('tests.test_bashpolicy',), 'R7-2': ('tests.test_bashpolicy',), 'R7-3': ('tests.test_bashpolicy',),
    'R7-5': ('tests.test_bashpolicy',), 'R7-6': ('tests.test_bashpolicy',), 'R7-7': ('tests.test_bashpolicy',),
    'R7-9': ('tests.test_bashpolicy',), 'R7-10': ('tests.test_bashpolicy',), 'R7-13': ('tests.test_bashpolicy',),
    'R7-14': ('tests.test_bashpolicy',), 'R7-15': ('tests.test_bashpolicy',), 'R7-16': ('tests.test_bashpolicy',),
    'R7-17': ('tests.test_bashpolicy',), 'R7-18': ('tests.test_bashpolicy',), 'R7-20': ('tests.test_bashpolicy',),
    'R7-21': ('tests.test_bashpolicy',), 'R7-24': ('tests.test_bashpolicy',), 'R7-27': ('tests.test_bashpolicy',),
    'R7-30': ('tests.test_bashpolicy',), 'R7-33': ('tests.test_bashpolicy',), 'R7-35': ('tests.test_bashpolicy',),
    'R7-37': ('tests.test_bashpolicy',), 'R7-38': ('tests.test_bashpolicy',), 'R7-40': ('tests.test_bashpolicy',),
    'R7-41': ('tests.test_bashpolicy',), 'R7-43': ('tests.test_bashpolicy',), 'R7-46': ('tests.test_bashpolicy',),
    'R7-47': ('tests.test_bashpolicy',), 'R7-51': ('tests.test_bashpolicy',), 'R7-54': ('tests.test_bashpolicy',),
    'R7-55': ('tests.test_bashpolicy',), 'R7-57': ('tests.test_bashpolicy',), 'R7-60': ('tests.test_bashpolicy',),
    'R7-62': ('tests.test_bashpolicy',), 'R7-64': ('tests.test_bashpolicy',), 'R7-67': ('tests.test_bashpolicy',),
    'R7-69': ('tests.test_bashpolicy',), 'R7-71': ('tests.test_bashpolicy',), 'R7-72': ('tests.test_bashpolicy',),
    'R7-76': ('tests.test_bashpolicy',), 'R7-77': ('tests.test_bashpolicy',), 'R7-78': ('tests.test_bashpolicy',),
    'R7-80': ('tests.test_bashpolicy',), 'R7-82': ('tests.test_bashpolicy',), 'R7-84': ('tests.test_bashpolicy',),
    'R7-87': ('tests.test_bashpolicy',), 'R7-89': ('tests.test_bashpolicy',), 'R7-90': ('tests.test_bashpolicy',),
    'R7-93': ('tests.test_bashpolicy',), 'R7-95': ('tests.test_bashpolicy',),
}

# Guard conditions (cut 3): the refusal conditions this port adds or changes: the A2 wrapper tests, the A3 NUL test, the U2 fd-word and
# expansion predicates and the branch that uses them, the U1 quoted-word filter and its `if stdin` test; the CI sample covers the others at 25 %.
GUARD = (
    'R7-2', 'R7-3', 'R7-6', 'R7-7', 'R7-10', 'R7-13',
    'R7-14', 'R7-15', 'R7-24', 'R7-27', 'R7-30', 'R7-33',
    'R7-35', 'R7-37', 'R7-38', 'R7-41', 'R7-46', 'R7-47',
    'R7-51', 'R7-55', 'R7-57', 'R7-60', 'R7-62', 'R7-64',
    'R7-69', 'R7-82', 'R7-89', 'R7-90',
)
