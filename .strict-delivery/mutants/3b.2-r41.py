M = {
    # Task 3b.2 R4-1 (F-20261128-pqc4; owner answer Q-HK6-1 (a); controller decisions D1, D2, N7), gates/lib/bashpolicy.py.
    # One entry per operand of every changed production line (stream-common line 70: bashpolicy parses user command
    # text). The killing test class follows each entry as "K tests.<module>.<Class> (<test>)"; KILL names the module.
    # No new message string: the RULE-A line is the existing one (decision D6).
    # --- the depth bound (D2)
    "R41-1": ("gates/lib/bashpolicy.py", "NESTED_C_DEPTH = 4\n", "NESTED_C_DEPTH = 3\n"),
    # K tests.test_bashpolicy.R41NestedOperandTest (test_N5_depths: `ls` at depth 4 refused)
    "R41-2": ("gates/lib/bashpolicy.py", "NESTED_C_DEPTH = 4\n", "NESTED_C_DEPTH = 5\n"),
    # K tests.test_bashpolicy.R41NestedOperandTest (test_N5_depths: `ls` at depth 5 passes)
    "R41-3": ("gates/lib/bashpolicy.py", "range(NESTED_C_DEPTH + 1)", "range(NESTED_C_DEPTH + 0)"),
    # K tests.test_bashpolicy.R41NestedOperandTest (test_N5_depths)
    "R41-4": ("gates/lib/bashpolicy.py", "range(NESTED_C_DEPTH + 1)", "range(NESTED_C_DEPTH + 2)"),
    # K tests.test_bashpolicy.R41NestedOperandTest (test_N5_depths)
    # --- the command boundaries (D1: one simple command at a time), one per member
    "R41-5": ("gates/lib/bashpolicy.py", '_COMMAND_ENDS = frozenset((";", ";;",', '_COMMAND_ENDS = frozenset(("x;", ";;",'),
    # K tests.test_bashpolicy.R41NestedOperandTest (test_boundaries)
    "R41-6": ("gates/lib/bashpolicy.py", '_COMMAND_ENDS = frozenset((";", ";;",', '_COMMAND_ENDS = frozenset((";", "x;;",'),
    # K tests.test_bashpolicy.R41NestedOperandTest (test_boundaries)
    "R41-7": ("gates/lib/bashpolicy.py", '";;", "&&", "||",', '";;", "x&&", "||",'),
    # K tests.test_bashpolicy.R41NestedOperandTest (test_boundaries)
    "R41-8": ("gates/lib/bashpolicy.py", '"&&", "||", "|", "|&",', '"&&", "x||", "|", "|&",'),
    # K tests.test_bashpolicy.R41NestedOperandTest (test_boundaries)
    "R41-9": ("gates/lib/bashpolicy.py", '"||", "|", "|&", "&", "(",', '"||", "x|", "|&", "&", "(",'),
    # K tests.test_bashpolicy.R41NestedOperandTest (test_boundaries)
    "R41-10": ("gates/lib/bashpolicy.py", '"|", "|&", "&", "(",', '"|", "x|&", "&", "(",'),
    # K tests.test_bashpolicy.R41NestedOperandTest (test_boundaries)
    "R41-11": ("gates/lib/bashpolicy.py", '"|&", "&", "(", ")", "\\n"))', '"|&", "x&", "(", ")", "\\n"))'),
    # K tests.test_bashpolicy.R41NestedOperandTest (test_boundaries)
    "R41-12": ("gates/lib/bashpolicy.py", '"&", "(", ")", "\\n"))', '"&", "x(", ")", "\\n"))'),
    # K tests.test_bashpolicy.R41NestedOperandTest (test_boundaries)
    "R41-13": ("gates/lib/bashpolicy.py", '"(", ")", "\\n"))', '"(", "x)", "\\n"))'),
    # K tests.test_bashpolicy.R41NestedOperandTest (test_boundaries)
    "R41-14": ("gates/lib/bashpolicy.py", '")", "\\n"))   # shellscan', '")", "x\\n"))   # shellscan'),
    # K tests.test_bashpolicy.R41NestedOperandTest (test_boundaries)
    "R41-15": ("gates/lib/bashpolicy.py", '_SPLIT_STRING = "split-string"', '_SPLIT_STRING = "split-strinx"'),
    # K tests.test_bashpolicy.R41NestedOperandTest (test_N10_other_text_taking_forms: --split-string=)
    # --- _operands (D1)
    # R41-16 to R41-18 re-pointed with more context: _stdin_shell (D10) held the same two lines until D11 (R6-35, R6-36)
    "R41-16": ("gates/lib/bashpolicy.py", '    joined = None\n    for word in words + (";",):\n', '    joined = None\n    for word in words + ("x",):\n'),
    # K tests.test_bashpolicy.R41NestedOperandTest (test_N10_other_text_taking_forms: the last eval join is not flushed)
    "R41-17": ("gates/lib/bashpolicy.py", '(";",):\n        if word in _COMMAND_ENDS:\n            if joined', '(";",):\n        if word not in _COMMAND_ENDS:\n            if joined'),
    # K tests.test_bashpolicy.R41NestedOperandTest (test_N3_record_anchors)
    "R41-18": ("gates/lib/bashpolicy.py", '(";",):\n        if word in _COMMAND_ENDS:\n            if joined', '(";",):\n        if False:\n            if joined'),
    # K tests.test_bashpolicy.R41NestedOperandTest (test_boundaries, test_N10_other_text_taking_forms)
    "R41-19": ("gates/lib/bashpolicy.py", "            if joined is not None:\n                out.append", "            if joined is None:\n                out.append"),
    # K tests.test_bashpolicy.R41NestedOperandTest (test_N10_other_text_taking_forms; None is joined: TypeError elsewhere)
    "R41-20": ("gates/lib/bashpolicy.py", '                out.append(" ".join(joined))\n', '                out.append("".join(joined))\n'),
    # K tests.test_bashpolicy.R41NestedOperandTest (test_N10_other_text_taking_forms: eval git 'p""ush')
    "R41-21": ("gates/lib/bashpolicy.py", "            armed, joined = False, None\n", "            armed, joined = True, None\n"),
    # K tests.test_bashpolicy.R41NestedOperandTest (test_boundaries)
    "R41-22": ("gates/lib/bashpolicy.py", "            armed, joined = False, None\n", "            armed, joined = False, []\n"),
    # K tests.test_bashpolicy.R41NestedOperandTest (test_boundaries: the next command is joined)
    "R41-23": ("gates/lib/bashpolicy.py", "        elif joined is not None:\n", "        elif joined is None:\n"),
    # K tests.test_bashpolicy.R41NestedOperandTest (test_N3_record_anchors: None.append raises)
    "R41-24": ("gates/lib/bashpolicy.py", "            joined.append(word)\n", "            pass\n"),
    # K tests.test_bashpolicy.R41NestedOperandTest (test_N10_other_text_taking_forms)
    "R41-25": ("gates/lib/bashpolicy.py", "        elif armed:\n            out.append(word)\n", "        elif not armed:\n            out.append(word)\n"),
    # K tests.test_bashpolicy.R41NestedOperandTest (test_N3_record_anchors, test_N6_negatives)
    "R41-26": ("gates/lib/bashpolicy.py", "        elif armed:\n            out.append(word)\n", "        elif armed:\n            pass\n"),
    # K tests.test_bashpolicy.R41NestedOperandTest (test_N3_record_anchors)
    # R41-27 and R41-28 re-pointed (D10 replaced `word == "eval"` by `word in _JOINERS`): the comparison, the members below
    "R41-27": ("gates/lib/bashpolicy.py", "        elif word in _JOINERS:\n", "        elif word not in _JOINERS:\n"),
    # K tests.test_bashpolicy.R41NestedOperandTest (test_N3_record_anchors: every first word starts a join)
    "R41-28": ("gates/lib/bashpolicy.py", '_JOINERS = ("eval", "watch",', '_JOINERS = ("evax", "watch",'),
    # K tests.test_bashpolicy.R41NestedOperandTest (test_N10_other_text_taking_forms)
    "R41-29": ("gates/lib/bashpolicy.py", "            joined = []\n", "            joined = None\n"),
    # K tests.test_bashpolicy.R41NestedOperandTest (test_N10_other_text_taking_forms)
    "R41-30": ("gates/lib/bashpolicy.py", '        elif word[:1] == "-" and word[1:2] != "-":\n', '        elif word[:1] != "-" and word[1:2] != "-":\n'),
    # K tests.test_bashpolicy.R41NestedOperandTest (test_N3_record_anchors)
    "R41-31": ("gates/lib/bashpolicy.py", '        elif word[:1] == "-" and word[1:2] != "-":\n', '        elif word[:1] == "-" or word[1:2] != "-":\n'),
    # K tests.test_bashpolicy.R41NestedOperandTest (test_N10_other_text_taking_forms: --split-string never reached)
    "R41-32": ("gates/lib/bashpolicy.py", '        elif word[:1] == "-" and word[1:2] != "-":\n', '        elif word[:1] == "-" and word[1:2] == "-":\n'),
    # K tests.test_bashpolicy.R41NestedOperandTest (test_N3_record_anchors)
    "R41-33": ("gates/lib/bashpolicy.py", '        elif word[:1] == "-" and word[1:2] != "-":\n', '        elif word[:1] == "-":\n'),
    # K tests.test_bashpolicy.R41NestedOperandTest (test_N10_other_text_taking_forms: --split-string never reached)
    "R41-34": ("gates/lib/bashpolicy.py", '            armed = "c" in word or "S" in word\n', '            armed = "x" in word or "S" in word\n'),
    # K tests.test_bashpolicy.R41NestedOperandTest (test_N3_record_anchors)
    "R41-35": ("gates/lib/bashpolicy.py", '            armed = "c" in word or "S" in word\n', '            armed = "c" in word or "x" in word\n'),
    # K tests.test_bashpolicy.R41NestedOperandTest (test_N10_other_text_taking_forms: env -S)
    "R41-36": ("gates/lib/bashpolicy.py", '            armed = "c" in word or "S" in word\n', '            armed = "c" in word and "S" in word\n'),
    # K tests.test_bashpolicy.R41NestedOperandTest (test_N3_record_anchors)
    "R41-37": ("gates/lib/bashpolicy.py", '            armed = "c" in word or "S" in word\n', '            armed = "c" not in word or "S" in word\n'),
    # K tests.test_bashpolicy.R41NestedOperandTest (test_boundaries: bash -x; test_N3_record_anchors)
    "R41-38": ("gates/lib/bashpolicy.py", '            if "S" in word:\n', '            if "S" not in word:\n'),
    # K tests.test_bashpolicy.R41NestedOperandTest (test_N10_other_text_taking_forms: env -S'...'; word.index raises)
    "R41-39": ("gates/lib/bashpolicy.py", '                out.append(word[word.index("S") + 1:])\n', '                out.append(word[word.index("S") + 0:])\n'),
    # K tests.test_bashpolicy.R41NestedOperandTest (test_N10_other_text_taking_forms: env -S'git p""ush')
    "R41-40": ("gates/lib/bashpolicy.py", '                out.append(word[word.index("S") + 1:])\n', '                out.append(word[word.index("S") + 2:])\n'),
    # K tests.test_bashpolicy.R41NestedOperandTest (test_N10_other_text_taking_forms: env -S'git p""ush')
    # re-pointed (Task 3b.3): `_push_words` has the same `elif word[:2] == "--":` line; the line before pins the original
    "R41-41": ("gates/lib/bashpolicy.py", '                out.append(word[word.index("S") + 1:])\n        elif word[:2] == "--":\n',
               '                out.append(word[word.index("S") + 1:])\n        elif word[:2] != "--":\n'),
    # K tests.test_bashpolicy.R41NestedOperandTest (test_N10_other_text_taking_forms)
    "R41-42": ("gates/lib/bashpolicy.py", '            name, _eq, value = word[2:].partition("=")\n', '            name, _eq, value = word[3:].partition("=")\n'),
    # K tests.test_bashpolicy.R41NestedOperandTest (test_N10_other_text_taking_forms: --split-string= no longer a prefix)
    "R41-43": ("gates/lib/bashpolicy.py", '            name, _eq, value = word[2:].partition("=")\n', '            name, _eq, value = word[2:].partition("x")\n'),
    # K tests.test_bashpolicy.R41NestedOperandTest (test_N10_other_text_taking_forms: --split-string=...)
    "R41-44": ("gates/lib/bashpolicy.py", "            if name and _SPLIT_STRING.startswith(name):\n", "            if _SPLIT_STRING.startswith(name):\n"),
    # K tests.test_bashpolicy.R41NestedOperandTest (test_boundaries: bash -- 'git p""ush' passes)
    "R41-45": ("gates/lib/bashpolicy.py", "            if name and _SPLIT_STRING.startswith(name):\n", "            if name or _SPLIT_STRING.startswith(name):\n"),
    # K tests.test_bashpolicy.R41NestedOperandTest (test_N10_other_text_taking_forms: env --chdir passes)
    "R41-46": ("gates/lib/bashpolicy.py", "            if name and _SPLIT_STRING.startswith(name):\n", "            if name and name.startswith(_SPLIT_STRING):\n"),
    # K tests.test_bashpolicy.R41NestedOperandTest (test_N10_other_text_taking_forms: env --split)
    "R41-47": ("gates/lib/bashpolicy.py", "                armed = True\n                out.append(value)\n", "                armed = False\n                out.append(value)\n"),
    # K tests.test_bashpolicy.R41NestedOperandTest (test_N10_other_text_taking_forms: env --split-string 'git p""ush')
    "R41-48": ("gates/lib/bashpolicy.py", "                armed = True\n                out.append(value)\n", "                armed = True\n"),
    # K tests.test_bashpolicy.R41NestedOperandTest (test_N10_other_text_taking_forms: --split-string='git p""ush')
    # --- _nested_views (D1, D2, D4)
    "R41-49": ("gates/lib/bashpolicy.py", "            views.append((one, \" \".join(words)))\n", "            views.append((one, \"\".join(words)))\n"),
    # K tests.test_bashpolicy.R41NestedOperandTest (test_N3_record_anchors)
    "R41-50": ("gates/lib/bashpolicy.py", "            views.append((one, \" \".join(words)))\n", "            views.append((\" \".join(words), \" \".join(words)))\n"),
    # K tests.test_bashpolicy.WriteTextRefusalsTest (test_the_git_token_spellings: the raw view of '"git"x')
    # R41-51 re-pointed: D9 split the call into `nested = _operands(words)` and `below.extend(nested)`
    "R41-51": ("gates/lib/bashpolicy.py", "            nested = _operands(words)\n", "            nested = []\n"),
    # R41-166 removed (D11): `shell = operand = forced = skip = after_option = False` is gone; R6-35 holds its `(";",)` operand
    # R41-167 removed (D11): the `if shell and ...` test is gone; R6-36 holds its `in _COMMAND_ENDS` operand
    "R41-168": ("gates/lib/bashpolicy.py", "            below.extend(nested)\n", "            pass\n"),
    # K tests.test_bashpolicy.R41NestedOperandTest (test_N3_record_anchors)
    # K tests.test_bashpolicy.R41NestedOperandTest (test_N3_record_anchors)
    "R41-52": ("gates/lib/bashpolicy.py", "        level = below\n", "        level = []\n"),
    # K tests.test_bashpolicy.R41NestedOperandTest (test_N3_record_anchors)
    # R41-53 to R41-57 re-pointed (D9, D10 changed the return of _nested_views and _write_indicated's lines)
    "R41-53": ("gates/lib/bashpolicy.py", "    return views, refused or bool(level), stdin\n", "    return views, refused or False, stdin\n"),
    # K tests.test_bashpolicy.R41NestedOperandTest (test_N5_depths: depth 5 refused)
    "R41-54": ("gates/lib/bashpolicy.py", "    return views, refused or bool(level), stdin\n", "    return views, refused or True, stdin\n"),
    # K tests.test_bashpolicy.R41NestedOperandTest (test_N6_negatives)
    # --- _write_indicated (D1, D2, D9, D10)
    "R41-55": ("gates/lib/bashpolicy.py", "    if refused or (stdin and any(", "    if refused and (stdin and any("),
    # K tests.test_bashpolicy.R41NestedOperandTest (test_D9_ansi_c_nested_text, test_N5_depths)
    "R41-56": ("gates/lib/bashpolicy.py", "    if refused or (stdin and any(", "    if (stdin and any("),
    # K tests.test_bashpolicy.R41NestedOperandTest (test_N5_depths: `ls` at depth 5)
    "R41-57": ("gates/lib/bashpolicy.py", "    return any(_views_indicated(pair, aliases) for pair in views)\n", "    return any(_views_indicated(pair, aliases) for pair in views[:1])\n"),
    # K tests.test_bashpolicy.R41NestedOperandTest (test_N3_record_anchors)
    # --- effective_words (N7)
    "R41-58": ("gates/lib/bashpolicy.py", "    for raw in [view for pair in _nested_views(text, extended)[0] for view in pair]:", "    for raw in [view for pair in _nested_views(text, extended)[0][:1] for view in pair]:"),
    # K tests.test_bashpolicy.R41NestedOperandTest (test_N7_commit_family)
    "R41-59": ("gates/lib/bashpolicy.py", "    for raw in [view for pair in _nested_views(text, extended)[0] for view in pair]:", "    for raw in [view for pair in _nested_views(text, extended)[0] for view in pair[:1]]:"),
    # K tests.test_bashpolicy.R41NestedOperandTest (test_N7_commit_family: `gi""t commit` only in the quote-removed view)
    "R41-60": ("gates/lib/bashpolicy.py", "        toks = _runs(_fold(raw))\n", "        toks = _runs(raw)\n"),
    # K tests.test_bashpolicy.R41NestedOperandTest (test_boundaries: GIT co""mmit)
    "R41-61": ("gates/lib/bashpolicy.py", "    armed = False\n    joined = None\n", "    armed = True\n    joined = None\n"),
    # K tests.test_bashpolicy.R41NestedOperandTest (test_boundaries: echo 'git p""ush' passes)
    "R41-62": ("gates/lib/bashpolicy.py", "    armed = False\n    joined = None\n", "    armed = False\n    joined = []\n"),
    # K tests.test_bashpolicy.R41NestedOperandTest (test_boundaries: echo 'git p""ush' passes)
    # --- D10: the joiners, the shells, the wrappers, the redirections, the value options (one per member)
    "R41-63": ("gates/lib/bashpolicy.py", '"eval", "watch", "parallel")', '"eval", "watcx", "parallel")'),
    # K tests.test_bashpolicy.R41NestedOperandTest (test_N12_watch_and_parallel)
    "R41-64": ("gates/lib/bashpolicy.py", '"watch", "parallel")   # D1', '"watch", "parallex")   # D1'),
    # K tests.test_bashpolicy.R41NestedOperandTest (test_N12_watch_and_parallel)
    "R41-65": ("gates/lib/bashpolicy.py", '_SHELLS = frozenset(("bash",', '_SHELLS = frozenset(("basx",'),
    # K (R41-65; R41-66 to R41-74 are dropped under V2-65 cut 4, see the end of the file) tests.test_bashpolicy.R41NestedOperandTest (test_N11_shell_reading_stdin: the shell loop)
    # R41-75 removed (D11): the `_WRAPPERS` frozenset is gone (no caller; a shell word is found after any prefix)
    # R41-76 removed (D11): its member "env" went with `_WRAPPERS`
    # R41-77 removed (D11): its member "exec" went with `_WRAPPERS`
    # R41-78 removed (D11): its member "command" went with `_WRAPPERS`
    # R41-79 removed (D11): its member "nohup" went with `_WRAPPERS`
    # R41-80 removed (D11): its member "xargs" went with `_WRAPPERS`
    # R41-81 removed (D11): its member "sudo" and "busybox" went with `_WRAPPERS`
    "R41-82": ("gates/lib/bashpolicy.py", '_REDIRECTS = frozenset(("<",', '_REDIRECTS = frozenset(("x<",'),
    "R41-83": ("gates/lib/bashpolicy.py", '("<", ">", ">>",', '("<", "x>", ">>",'),
    "R41-84": ("gates/lib/bashpolicy.py", '"<", ">", ">>", "<<",', '"<", ">", "x>>", "<<",'),
    "R41-85": ("gates/lib/bashpolicy.py", '">>", "<<", "<<<",', '">>", "x<<", "<<<",'),
    "R41-86": ("gates/lib/bashpolicy.py", '"<<", "<<<", "<<-",', '"<<", "x<<<", "<<-",'),
    "R41-87": ("gates/lib/bashpolicy.py", '"<<<", "<<-", "<>",', '"<<<", "x<<-", "<>",'),
    "R41-88": ("gates/lib/bashpolicy.py", '"<<-", "<>", "<&",', '"<<-", "x<>", "<&",'),
    "R41-89": ("gates/lib/bashpolicy.py", '"<>", "<&", ">&",', '"<>", "x<&", ">&",'),
    "R41-90": ("gates/lib/bashpolicy.py", '"<&", ">&", ">|",', '"<&", "x>&", ">|",'),
    "R41-91": ("gates/lib/bashpolicy.py", '">&", ">|", "&>",', '">&", "x>|", "&>",'),
    "R41-92": ("gates/lib/bashpolicy.py", '">|", "&>", "&>>"))', '">|", "x&>", "&>>"))'),
    "R41-93": ("gates/lib/bashpolicy.py", '"&>", "&>>"))', '"&>", "x&>>"))'),
    # K (R41-82 to R41-93) tests.test_bashpolicy.R41NestedOperandTest (test_N11_shell_reading_stdin: the redirection loop)
    "R41-94": ("gates/lib/bashpolicy.py", '_SHELL_VALUE_OPTIONS = frozenset(("-o",', '_SHELL_VALUE_OPTIONS = frozenset(("-x",'),
    # K (R41-94; R41-95 to R41-99 are dropped under V2-65 cut 4, see the end of the file) tests.test_bashpolicy.R41NestedOperandTest (test_N11_shell_reading_stdin: the value-option loop)
    # --- D10: _stdin_shell. D11 rewrote its body (a shell word at any position; `_after_shell`): ids R41-100 to R41-142 and
    #     R41-163 to R41-165 name lines that are gone and are removed, one line of reason each; the new lines are R6-1 to R6-58.
    # R41-100 removed (D11): `lead` is gone (a shell word is found at any position)
    # R41-101 removed (D11): `shell = True` start state is gone with `shell`
    # R41-102 removed (D11): the start state of `operand` is now the state tuple of R6-34, R6-53 to R6-56
    # R41-103 removed (D11): the start state of `forced` is now the state tuple (R6-55)
    # R41-104 removed (D11): the start state of `skip` is now the state tuple (R6-53)
    # R41-105 removed (D11): `after_option` is gone (the word after an option is no program word: no program word is sought)
    # R41-106 removed (D11): `shell and (...)` is now `any(forced or not operand ...)` (R6-37, R6-38)
    # R41-107 removed (D11): `shell and (forced and ...)` is now R6-38
    # R41-108 removed (D11): `shell and (forced or operand)` is now R6-39
    # R41-109 removed (D11): `shell and (not operand)` is now R6-40
    # R41-110 removed (D11): the `return True` of the old test is now R6-43
    # R41-111 removed (D11): `lead = True` at a command end is gone
    # R41-112 removed (D11): the reset `shell = ...` at a command end is now `states = set()` (R6-44, R6-45)
    # R41-113 removed (D11): the reset of `operand` at a command end is now `states = set()` (R6-44, R6-45)
    # R41-114 removed (D11): the reset of `forced` at a command end is now `states = set()` (R6-44, R6-45)
    # R41-115 removed (D11): the reset of `skip` at a command end is now `states = set()` (R6-44, R6-45)
    # R41-116 removed (D11): the reset of `after_option` at a command end is gone with `after_option`
    # R41-117 removed (D11): `elif skip: skip = False` is now the first branch of `_after_shell` (R6-1 to R6-6)
    # R41-118 removed (D11): `elif word in _REDIRECTS` is now `if word in _REDIRECTS` of `_after_shell` (R6-7)
    # R41-119 removed (D11): `skip = True` after a redirection is now the return of R6-8
    # R41-120 removed (D11): `elif lead:` is gone
    # R41-121 removed (D11): `word in _WRAPPERS` is gone (D11 drops the wrapper list)
    # R41-122 removed (D11): `word in _WRAPPERS` is gone (D11 drops the wrapper list)
    # R41-123 removed (D11): the `"=" in word` skip of an assignment prefix is now the assignment rule of `_shell_word` (R6-62 to R6-68)
    # R41-124 removed (D11): same skip, now R6-62 to R6-68
    # R41-125 removed (D11): the `word[:1] == "-"` skip of a prefix option is gone
    # R41-126 removed (D11): the `word[:1] == "-"` skip of a prefix option is gone
    # R41-127 removed (D11): the `after_option` skip is gone
    # R41-128 removed (D11): `shell = _basename(word) in _SHELLS ...` is now the return of `_shell_word` (R6-69)
    # R41-129 removed (D11): same line, now R6-70
    # R41-130 removed (D11): same line, now R6-71
    # R41-131 removed (D11): same line, now R6-72
    # R41-131 had been re-pointed: `word[:1] == "$"` became `word in _SHELL_VARIABLES` (a `$x` argument is no shell; G1 cells)
    "R41-161": ("gates/lib/bashpolicy.py", '_SHELL_VARIABLES = ("$SHELL", "${SHELL}")', '_SHELL_VARIABLES = ("$SHELX", "${SHELL}")'),
    # K (R41-161; R41-162 is dropped under V2-65 cut 4, see the end of the file) tests.test_bashpolicy.R41NestedOperandTest (test_N11_shell_reading_stdin, test_D10_state_resets:
    #     "$SHELL", ${SHELL})
    # R41-163 removed (D11): the `operand = operand or (...)` line is now the option return of `_after_shell` (R6-18 to R6-25)
    # R41-164 removed (D11): same line, now R6-23
    # R41-165 removed (D11): same line, now R6-21 to R6-25
    # R41-132 removed (D11): `lead = False` after the program word is gone
    # R41-133 removed (D11): `after_option = word[:1] == "-"` is gone
    # R41-134 removed (D11): `elif word[:1] in ("-", "+")` is now `if word[:1] in ("-", "+")` of `_after_shell` (R6-13, R6-15, R6-16)
    # R41-135 removed (D11): same line, now R6-14
    # R41-136 removed (D11): the `"c" in word` operand is now R6-20 (and R6-21)
    # R41-137 removed (D11): the `operand = (...)` drop of `operand or` is now R6-19
    # R41-138 removed (D11): the `"s" in word` operand is now R6-27
    # R41-139 removed (D11): the `forced = ...` drop of `forced or` is now R6-29
    # R41-140 removed (D11): `skip = word in _SHELL_VALUE_OPTIONS` is now the first value of the option return (R6-17)
    # R41-141 removed (D11): `else: operand = True` is now the last return of `_after_shell` (R6-30 to R6-33)
    # R41-142 removed (D11): the final `return False` is now R6-57
    # --- D9: _ansi_escape
    "R41-143": ("gates/lib/bashpolicy.py", "    at = text.find(\"$'\")\n", "    at = text.find(\"$x\")\n"),
    "R41-144": ("gates/lib/bashpolicy.py", "    return at >= 0 and text.find(\"\\\\\", at) >= 0\n", "    return at > 0 and text.find(\"\\\\\", at) >= 0\n"),
    "R41-145": ("gates/lib/bashpolicy.py", "    return at >= 0 and text.find(\"\\\\\", at) >= 0\n", "    return at >= 0 or text.find(\"\\\\\", at) >= 0\n"),
    "R41-146": ("gates/lib/bashpolicy.py", "    return at >= 0 and text.find(\"\\\\\", at) >= 0\n", "    return at >= 0 and text.find(\"\\\\\") >= 0\n"),
    "R41-147": ("gates/lib/bashpolicy.py", "    return at >= 0 and text.find(\"\\\\\", at) >= 0\n", "    return at >= 0 and text.find(\"x\", at) >= 0\n"),
    # K (R41-143 to R41-147) tests.test_bashpolicy.R41NestedOperandTest (test_D9_ansi_c_nested_text)
    # --- D9, D10: _nested_views and _write_indicated
    "R41-148": ("gates/lib/bashpolicy.py", "    refused = stdin = False\n", "    refused = True\n    stdin = False\n"),
    "R41-149": ("gates/lib/bashpolicy.py", "    refused = stdin = False\n", "    stdin = True\n    refused = False\n"),
    "R41-150": ("gates/lib/bashpolicy.py", "            refused = refused or (bool(nested) and _ansi_escape(one))\n", "            refused = (bool(nested) and _ansi_escape(one))\n"),
    "R41-151": ("gates/lib/bashpolicy.py", "            refused = refused or (bool(nested) and _ansi_escape(one))\n", "            refused = refused or (_ansi_escape(one))\n"),
    "R41-152": ("gates/lib/bashpolicy.py", "            refused = refused or (bool(nested) and _ansi_escape(one))\n", "            refused = refused or (bool(nested) or _ansi_escape(one))\n"),
    "R41-153": ("gates/lib/bashpolicy.py", "            stdin = stdin or _stdin_shell(words)\n", "            stdin = _stdin_shell(words)\n"),
    "R41-154": ("gates/lib/bashpolicy.py", "            stdin = stdin or _stdin_shell(words)\n", "            stdin = stdin or _stdin_shell(())\n"),
    "R41-155": ("gates/lib/bashpolicy.py", "    return views, refused or bool(level), stdin\n", "    return views, refused or bool(level), False\n"),
    "R41-156": ("gates/lib/bashpolicy.py", "    return views, refused or bool(level), stdin\n", "    return views, bool(level), stdin\n"),
    "R41-157": ("gates/lib/bashpolicy.py", "    if refused or (stdin and any(", "    if refused or (stdin or any("),
    "R41-158": ("gates/lib/bashpolicy.py", 'shellscan.token_in(view, "git", True) for pair in views for view in pair)):', 'shellscan.token_in(view, "gix", True) for pair in views for view in pair)):'),
    "R41-159": ("gates/lib/bashpolicy.py", 'shellscan.token_in(view, "git", True) for pair in views for view in pair)):', 'shellscan.token_in(view, "git", False) for pair in views for view in pair)):'),
    "R41-160": ("gates/lib/bashpolicy.py", 'for pair in views for view in pair)):\n        return True\n', 'for pair in views for view in pair)):\n        return False\n'),
    # K (R41-148 to R41-160) tests.test_bashpolicy.R41NestedOperandTest (test_D9_ansi_c_nested_text, test_N11_shell_reading_stdin, test_D10_state_resets)
    # NOT equivalent (review 6b R6b-2, corrected in fix round 7a): `_ansi_escape(one)` -> `_ansi_escape(text)` was dropped with the
    #     reason "the outer text holds the deeper text's `$'` and backslash". It does not: quote removal builds `$'` from `$\'`,
    #     `"$"\'` and the like, so the outer raw text holds no `$'` (`bash -c bash\ -c\ \$\'git\ p\\x75sh`); the id is R7-95 of
    #     3b.2-F.py (Task 3b.2-F part 1), killed by tests.test_bashpolicy.R7AnsiTest (test_B2_c_form0 to 6, test_B2_eval_form0 to 6)
    # dropped `text.find("\\", at) >= 0` -> `> 0`: a backslash found from `at` is at index at + 2 or later, never 0
    # dropped `_eq` of the partition: an unused name, no behaviour reads it
    # dropped the `out: list = []`, `views: list = []`, `below: list = []` annotations: no runtime effect
    # dropped `_depth` of the range loop: an unused name
}

KILL = {
    "R41-1": ("tests.test_bashpolicy",), "R41-2": ("tests.test_bashpolicy",), "R41-3": ("tests.test_bashpolicy",),
    "R41-4": ("tests.test_bashpolicy",), "R41-5": ("tests.test_bashpolicy",), "R41-6": ("tests.test_bashpolicy",),
    "R41-7": ("tests.test_bashpolicy",), "R41-8": ("tests.test_bashpolicy",), "R41-9": ("tests.test_bashpolicy",),
    "R41-10": ("tests.test_bashpolicy",), "R41-11": ("tests.test_bashpolicy",), "R41-12": ("tests.test_bashpolicy",),
    "R41-13": ("tests.test_bashpolicy",), "R41-14": ("tests.test_bashpolicy",), "R41-15": ("tests.test_bashpolicy",),
    "R41-16": ("tests.test_bashpolicy",), "R41-17": ("tests.test_bashpolicy",), "R41-18": ("tests.test_bashpolicy",),
    "R41-19": ("tests.test_bashpolicy",), "R41-20": ("tests.test_bashpolicy",), "R41-21": ("tests.test_bashpolicy",),
    "R41-22": ("tests.test_bashpolicy",), "R41-23": ("tests.test_bashpolicy",), "R41-24": ("tests.test_bashpolicy",),
    "R41-25": ("tests.test_bashpolicy",), "R41-26": ("tests.test_bashpolicy",), "R41-27": ("tests.test_bashpolicy",),
    "R41-28": ("tests.test_bashpolicy",), "R41-29": ("tests.test_bashpolicy",), "R41-30": ("tests.test_bashpolicy",),
    "R41-31": ("tests.test_bashpolicy",), "R41-32": ("tests.test_bashpolicy",), "R41-33": ("tests.test_bashpolicy",),
    "R41-34": ("tests.test_bashpolicy",), "R41-35": ("tests.test_bashpolicy",), "R41-36": ("tests.test_bashpolicy",),
    "R41-37": ("tests.test_bashpolicy",), "R41-38": ("tests.test_bashpolicy",), "R41-39": ("tests.test_bashpolicy",),
    "R41-40": ("tests.test_bashpolicy",), "R41-41": ("tests.test_bashpolicy",), "R41-42": ("tests.test_bashpolicy",),
    "R41-43": ("tests.test_bashpolicy",), "R41-44": ("tests.test_bashpolicy",), "R41-45": ("tests.test_bashpolicy",),
    "R41-46": ("tests.test_bashpolicy",), "R41-47": ("tests.test_bashpolicy",), "R41-48": ("tests.test_bashpolicy",),
    "R41-49": ("tests.test_bashpolicy",), "R41-50": ("tests.test_bashpolicy",), "R41-51": ("tests.test_bashpolicy",),
    "R41-52": ("tests.test_bashpolicy",), "R41-53": ("tests.test_bashpolicy",), "R41-54": ("tests.test_bashpolicy",),
    "R41-55": ("tests.test_bashpolicy",), "R41-56": ("tests.test_bashpolicy",), "R41-57": ("tests.test_bashpolicy",),
    "R41-58": ("tests.test_bashpolicy",), "R41-59": ("tests.test_bashpolicy",), "R41-60": ("tests.test_bashpolicy",),
    "R41-61": ("tests.test_bashpolicy",), "R41-62": ("tests.test_bashpolicy",), "R41-63": ("tests.test_bashpolicy",),
    "R41-64": ("tests.test_bashpolicy",), "R41-65": ("tests.test_bashpolicy",),
    "R41-82": ("tests.test_bashpolicy",), "R41-83": ("tests.test_bashpolicy",), "R41-84": ("tests.test_bashpolicy",),
    "R41-85": ("tests.test_bashpolicy",), "R41-86": ("tests.test_bashpolicy",), "R41-87": ("tests.test_bashpolicy",),
    "R41-88": ("tests.test_bashpolicy",), "R41-89": ("tests.test_bashpolicy",), "R41-90": ("tests.test_bashpolicy",),
    "R41-91": ("tests.test_bashpolicy",), "R41-92": ("tests.test_bashpolicy",), "R41-93": ("tests.test_bashpolicy",),
    "R41-94": ("tests.test_bashpolicy",),
    "R41-143": ("tests.test_bashpolicy",), "R41-144": ("tests.test_bashpolicy",),
    "R41-145": ("tests.test_bashpolicy",), "R41-146": ("tests.test_bashpolicy",), "R41-147": ("tests.test_bashpolicy",),
    "R41-148": ("tests.test_bashpolicy",), "R41-149": ("tests.test_bashpolicy",), "R41-150": ("tests.test_bashpolicy",),
    "R41-151": ("tests.test_bashpolicy",), "R41-152": ("tests.test_bashpolicy",), "R41-153": ("tests.test_bashpolicy",),
    "R41-154": ("tests.test_bashpolicy",), "R41-155": ("tests.test_bashpolicy",), "R41-156": ("tests.test_bashpolicy",),
    "R41-157": ("tests.test_bashpolicy",), "R41-158": ("tests.test_bashpolicy",), "R41-159": ("tests.test_bashpolicy",),
    "R41-160": ("tests.test_bashpolicy",), "R41-161": ("tests.test_bashpolicy",),
    "R41-168": ("tests.test_bashpolicy",),
}
GUARD = (
    "R41-1",
    "R41-10",
    "R41-11",
    "R41-12",
    "R41-13",
    "R41-14",
    "R41-143",
    "R41-144",
    "R41-145",
    "R41-146",
    "R41-147",
    "R41-148",
    "R41-149",
    "R41-15",
    "R41-150",
    "R41-151",
    "R41-152",
    "R41-153",
    "R41-154",
    "R41-155",
    "R41-156",
    "R41-157",
    "R41-158",
    "R41-159",
    "R41-16",
    "R41-160",
    "R41-161",
    "R41-168",
    "R41-17",
    "R41-18",
    "R41-19",
    "R41-2",
    "R41-20",
    "R41-21",
    "R41-22",
    "R41-23",
    "R41-24",
    "R41-25",
    "R41-26",
    "R41-27",
    "R41-28",
    "R41-29",
    "R41-3",
    "R41-30",
    "R41-31",
    "R41-32",
    "R41-33",
    "R41-34",
    "R41-35",
    "R41-36",
    "R41-37",
    "R41-38",
    "R41-39",
    "R41-4",
    "R41-40",
    "R41-41",
    "R41-42",
    "R41-43",
    "R41-44",
    "R41-45",
    "R41-46",
    "R41-47",
    "R41-48",
    "R41-49",
    "R41-5",
    "R41-50",
    "R41-51",
    "R41-52",
    "R41-53",
    "R41-54",
    "R41-55",
    "R41-56",
    "R41-57",
    "R41-58",
    "R41-59",
    "R41-6",
    "R41-60",
    "R41-61",
    "R41-62",
    "R41-63",
    "R41-64",
    "R41-65",
    "R41-7",
    "R41-8",
    "R41-82",
    "R41-83",
    "R41-84",
    "R41-85",
    "R41-86",
    "R41-87",
    "R41-88",
    "R41-89",
    "R41-9",
    "R41-90",
    "R41-91",
    "R41-92",
    "R41-93",
    "R41-94",
)
# V2-65 trim (hk12-trim, owner cuts 1, 2, 4 and 5 and the planted-bug drops list): 113 ids before, 98 kept, 15 dropped, 98 on a guard condition (GUARD)
# dropped R41-66: V2-65 cut 4 (operand enumerated by tests.test_bashpolicy.R6StdinShellTest.test_S2_every_shell_word_after_a_prefix (exhaustive: every _SHELLS name x 6 path forms x 16 option forms) and test_S2_generated_prefix_chains (seeded G7, 2400 draws, at least 100 per shell word); kept R41-65) at gates/lib/bashpolicy.py:252
# dropped R41-67: V2-65 cut 4 (operand enumerated by tests.test_bashpolicy.R6StdinShellTest.test_S2_every_shell_word_after_a_prefix (exhaustive: every _SHELLS name x 6 path forms x 16 option forms) and test_S2_generated_prefix_chains (seeded G7, 2400 draws, at least 100 per shell word); kept R41-65) at gates/lib/bashpolicy.py:252
# dropped R41-68: V2-65 cut 4 (operand enumerated by tests.test_bashpolicy.R6StdinShellTest.test_S2_every_shell_word_after_a_prefix (exhaustive: every _SHELLS name x 6 path forms x 16 option forms) and test_S2_generated_prefix_chains (seeded G7, 2400 draws, at least 100 per shell word); kept R41-65) at gates/lib/bashpolicy.py:252
# dropped R41-69: V2-65 cut 4 (operand enumerated by tests.test_bashpolicy.R6StdinShellTest.test_S2_every_shell_word_after_a_prefix (exhaustive: every _SHELLS name x 6 path forms x 16 option forms) and test_S2_generated_prefix_chains (seeded G7, 2400 draws, at least 100 per shell word); kept R41-65) at gates/lib/bashpolicy.py:252
# dropped R41-70: V2-65 cut 4 (operand enumerated by tests.test_bashpolicy.R6StdinShellTest.test_S2_every_shell_word_after_a_prefix (exhaustive: every _SHELLS name x 6 path forms x 16 option forms) and test_S2_generated_prefix_chains (seeded G7, 2400 draws, at least 100 per shell word); kept R41-65) at gates/lib/bashpolicy.py:252
# dropped R41-71: V2-65 cut 4 (operand enumerated by tests.test_bashpolicy.R6StdinShellTest.test_S2_every_shell_word_after_a_prefix (exhaustive: every _SHELLS name x 6 path forms x 16 option forms) and test_S2_generated_prefix_chains (seeded G7, 2400 draws, at least 100 per shell word); kept R41-65) at gates/lib/bashpolicy.py:252
# dropped R41-72: V2-65 cut 4 (operand enumerated by tests.test_bashpolicy.R6StdinShellTest.test_S2_every_shell_word_after_a_prefix (exhaustive: every _SHELLS name x 6 path forms x 16 option forms) and test_S2_generated_prefix_chains (seeded G7, 2400 draws, at least 100 per shell word); kept R41-65) at gates/lib/bashpolicy.py:252
# dropped R41-73: V2-65 cut 4 (operand enumerated by tests.test_bashpolicy.R6StdinShellTest.test_S2_every_shell_word_after_a_prefix (exhaustive: every _SHELLS name x 6 path forms x 16 option forms) and test_S2_generated_prefix_chains (seeded G7, 2400 draws, at least 100 per shell word); kept R41-65) at gates/lib/bashpolicy.py:252
# dropped R41-74: V2-65 cut 4 (operand enumerated by tests.test_bashpolicy.R6StdinShellTest.test_S2_every_shell_word_after_a_prefix (exhaustive: every _SHELLS name x 6 path forms x 16 option forms) and test_S2_generated_prefix_chains (seeded G7, 2400 draws, at least 100 per shell word); kept R41-65) at gates/lib/bashpolicy.py:252
# dropped R41-95: V2-65 cut 4 (operand enumerated by tests.test_bashpolicy.R6StdinShellTest.test_S2_every_shell_word_after_a_prefix (exhaustive: every _SHELL_VALUE_OPTIONS member, R6_OPTIONS, x every shell word) and test_S2_generated_prefix_chains (seeded G7); kept R41-94) at gates/lib/bashpolicy.py:255
# dropped R41-96: V2-65 cut 4 (operand enumerated by tests.test_bashpolicy.R6StdinShellTest.test_S2_every_shell_word_after_a_prefix (exhaustive: every _SHELL_VALUE_OPTIONS member, R6_OPTIONS, x every shell word) and test_S2_generated_prefix_chains (seeded G7); kept R41-94) at gates/lib/bashpolicy.py:255
# dropped R41-97: V2-65 cut 4 (operand enumerated by tests.test_bashpolicy.R6StdinShellTest.test_S2_every_shell_word_after_a_prefix (exhaustive: every _SHELL_VALUE_OPTIONS member, R6_OPTIONS, x every shell word) and test_S2_generated_prefix_chains (seeded G7); kept R41-94) at gates/lib/bashpolicy.py:255
# dropped R41-98: V2-65 cut 4 (operand enumerated by tests.test_bashpolicy.R6StdinShellTest.test_S2_every_shell_word_after_a_prefix (exhaustive: every _SHELL_VALUE_OPTIONS member, R6_OPTIONS, x every shell word) and test_S2_generated_prefix_chains (seeded G7); kept R41-94) at gates/lib/bashpolicy.py:255
# dropped R41-99: V2-65 cut 4 (operand enumerated by tests.test_bashpolicy.R6StdinShellTest.test_S2_every_shell_word_after_a_prefix (exhaustive: every _SHELL_VALUE_OPTIONS member, R6_OPTIONS, x every shell word) and test_S2_generated_prefix_chains (seeded G7); kept R41-94) at gates/lib/bashpolicy.py:255
# dropped R41-162: V2-65 cut 4 (operand enumerated by tests.test_bashpolicy.R6StdinShellTest.test_S2_every_shell_word_after_a_prefix (exhaustive: $SHELL and ${SHELL} x 16 option forms) and test_S2_generated_prefix_chains (seeded G7); kept R41-161) at gates/lib/bashpolicy.py:253
