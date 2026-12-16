# Task hk30-k8mm (F-20261216-k8mm; owner answer Q-PLG-FIX (a) 2026-12-16; plan :3335), CI table of the planted bugs of the changed lines of
# gates/lib/bashpolicy.py: c_option_in_text and its helper _c_step (git's global -c read only before the subcommand), the constants _WORD_RE,
# _PLAIN_NAME and _QUOTE_CHARS. Rules (stream-common lines 84-90, 100): one hand-picked id per changed condition (the generated product
# GlobalCRuleTest.test_c_option_in_text_generated enumerates the options, the spellings, the glues and the placements, so cut 84.4 holds:
# one id per condition there, not one per operand); comparisons by their boundary swap only (84.2: ==/!=, in/not in, is/is not); no id for a
# statement that is no condition. KILL: the module that holds the killing test (tests.test_bashpolicy, class GlobalCRuleTest). GUARD lists
# the ids: every condition here decides whether a text is refused with the -c line.
# dropped K5b (n > first_git -> n >= first_git): equivalent: at n == first_git the state own_awaiting, own_opened is (False, False), and _c_step then returns (False, False, False) whatever the token, so the step changes nothing
# dropped (not generated) the `unit == "-C"` and `unit in _VALUE_OPTIONS` operands of the value-option condition: stream-common line 84.4 (one id per condition: the generated product enumerates -C, --git-dir, --no-pager, -p, --frob, --git-dir=x); K18 stands for the condition

M = {
    # c_option_in_text
    'hk30-k8mm.K1': ('gates/lib/bashpolicy.py', '[^ \\t\\n])+")', '\\S)+")'),   # R2: a word splits on ASCII space, tab, newline only (the unicode_space row)
    'hk30-k8mm.K2': ('gates/lib/bashpolicy.py', '{".", "_", "-"})', '{"_", "-"})'),   # R4: `.` is a plain-name character (the python3.13 row)
    'hk30-k8mm.K3': ('gates/lib/bashpolicy.py', '_runs(word.translate(_QUOTE_CHARS))', '_runs(word)'),   # R3': quotes and backslashes dropped before the git tokens
    'hk30-k8mm.K4': ('gates/lib/bashpolicy.py', 'if first_git is not None:', 'if first_git is None:'),   # R3: a word with a git token opens a run
    'hk30-k8mm.K5': ('gates/lib/bashpolicy.py', 'for n in range(first_git, len(gtoks)):', 'for n in range(first_git + 1, len(gtoks)):'),   # R7: the git token itself opens the run
    'hk30-k8mm.K6': ('gates/lib/bashpolicy.py', 'if _fold(gtoks[n]) == "git":\n                        own_opened = True', 'if _fold(gtoks[n]) != "git":\n                        own_opened = True'),   # R3 for the tokens of a word
    'hk30-k8mm.K7': ('gates/lib/bashpolicy.py', 'now_awaiting = now_awaiting or own_awaiting', 'now_awaiting = now_awaiting'),   # R7: a run of the word still awaits a value at its end
    'hk30-k8mm.K8': ('gates/lib/bashpolicy.py', 'now_opened = now_opened or own_opened', 'now_opened = now_opened'),   # R3: the run of the git word is open after it
    'hk30-k8mm.K9': ('gates/lib/bashpolicy.py', 'bool(toks) and toks[0] == "-c"', 'bool(toks) and toks[0] != "-c"'),   # R5: -c as the first token of a word
    'hk30-k8mm.K10': ('gates/lib/bashpolicy.py', 'gtoks[n] == "-c", own_awaiting', 'gtoks[n] != "-c", own_awaiting'),   # R5 for a token after the git token (R7)
    'hk30-k8mm.K11': ('gates/lib/bashpolicy.py', '            if hit:\n                return True\n            gtoks', '            if not hit:\n                return True\n            gtoks'),   # R5: a hit of a word is the answer
    'hk30-k8mm.K12': ('gates/lib/bashpolicy.py', '                        if hit:\n                            return True\n                    if _fold(gtoks[n])', '                        if not hit:\n                            return True\n                    if _fold(gtoks[n])'),   # R5: a hit of a token after the git token (R7) is the answer
    'hk30-k8mm.K13': ('gates/lib/bashpolicy.py', 'awaiting, opened = now_awaiting, now_opened', 'awaiting, opened = False, False'),   # R4, R6: the state of the runs carries to the next word
    # _c_step
    'hk30-k8mm.K14': ('gates/lib/bashpolicy.py', '    if awaiting:   # the unit is a consumed value\n        if first_c:\n', '    if awaiting:   # the unit is a consumed value\n        if False:\n'),   # R5: a consumed -c counts
    'hk30-k8mm.K15': ('gates/lib/bashpolicy.py', '            return True, False, False\n        now_opened = True\n    if opened:', '            return True, False, False\n        now_opened = False\n    if opened:'),   # R4: a run goes on after its consumed value
    'hk30-k8mm.K16': ('gates/lib/bashpolicy.py', '        if unit[0] == "-":', '        if unit[0] != "-":'),   # R4: a word that starts with - is an option
    'hk30-k8mm.K17': ('gates/lib/bashpolicy.py', '        if unit[0] == "-":\n            if first_c:\n', '        if unit[0] == "-":\n            if False:\n'),   # R5: an option -c
    'hk30-k8mm.K18': ('gates/lib/bashpolicy.py', '(unit not in _OK_OPTIONS and "=" not in unit)', '(unit not in _OK_OPTIONS and "=" in unit)'),   # R4: an option with no = outside _OK_OPTIONS consumes the next word
    'hk30-k8mm.K19': ('gates/lib/bashpolicy.py', 'elif not all(ch in _PLAIN_NAME for ch in unit):', 'elif all(ch in _PLAIN_NAME for ch in unit):'),   # R4: only a plain name ends the run
}

KILL = {
    'hk30-k8mm.K1': ("tests.test_bashpolicy",),
    'hk30-k8mm.K2': ("tests.test_bashpolicy",),
    'hk30-k8mm.K3': ("tests.test_bashpolicy",),
    'hk30-k8mm.K4': ("tests.test_bashpolicy",),
    'hk30-k8mm.K5': ("tests.test_bashpolicy",),
    'hk30-k8mm.K6': ("tests.test_bashpolicy",),
    'hk30-k8mm.K7': ("tests.test_bashpolicy",),
    'hk30-k8mm.K8': ("tests.test_bashpolicy",),
    'hk30-k8mm.K9': ("tests.test_bashpolicy",),
    'hk30-k8mm.K10': ("tests.test_bashpolicy",),
    'hk30-k8mm.K11': ("tests.test_bashpolicy",),
    'hk30-k8mm.K12': ("tests.test_bashpolicy",),
    'hk30-k8mm.K13': ("tests.test_bashpolicy",),
    'hk30-k8mm.K14': ("tests.test_bashpolicy",),
    'hk30-k8mm.K15': ("tests.test_bashpolicy",),
    'hk30-k8mm.K16': ("tests.test_bashpolicy",),
    'hk30-k8mm.K17': ("tests.test_bashpolicy",),
    'hk30-k8mm.K18': ("tests.test_bashpolicy",),
    'hk30-k8mm.K19': ("tests.test_bashpolicy",),
}

GUARD = ('hk30-k8mm.K1', 'hk30-k8mm.K2', 'hk30-k8mm.K3', 'hk30-k8mm.K4', 'hk30-k8mm.K5', 'hk30-k8mm.K6', 'hk30-k8mm.K7',
         'hk30-k8mm.K8', 'hk30-k8mm.K9', 'hk30-k8mm.K10', 'hk30-k8mm.K11', 'hk30-k8mm.K12', 'hk30-k8mm.K13', 'hk30-k8mm.K14',
         'hk30-k8mm.K15', 'hk30-k8mm.K16', 'hk30-k8mm.K17', 'hk30-k8mm.K18', 'hk30-k8mm.K19')
