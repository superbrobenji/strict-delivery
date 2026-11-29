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
    # R41-16 to R41-18 re-pointed with more context: _stdin_shell (D10) holds the same two lines (R41-166, R41-167)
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
    "R41-166": ("gates/lib/bashpolicy.py", '    shell = operand = forced = skip = after_option = False\n    for word in words + (";",):\n', '    shell = operand = forced = skip = after_option = False\n    for word in words + ("x",):\n'),
    # K tests.test_bashpolicy.R41NestedOperandTest (test_N11_shell_reading_stdin: the last command is never judged)
    "R41-167": ("gates/lib/bashpolicy.py", '(";",):\n        if word in _COMMAND_ENDS:\n            if shell', '(";",):\n        if word not in _COMMAND_ENDS:\n            if shell'),
    # K tests.test_bashpolicy.R41NestedOperandTest (test_N11_shell_reading_stdin)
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
    "R41-58": ("gates/lib/bashpolicy.py", "    for raw in [view for pair in _nested_views(text)[0] for view in pair]:", "    for raw in [view for pair in _nested_views(text)[0][:1] for view in pair]:"),
    # K tests.test_bashpolicy.R41NestedOperandTest (test_N7_commit_family)
    "R41-59": ("gates/lib/bashpolicy.py", "    for raw in [view for pair in _nested_views(text)[0] for view in pair]:", "    for raw in [view for pair in _nested_views(text)[0] for view in pair[:1]]:"),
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
    "R41-66": ("gates/lib/bashpolicy.py", '"bash", "sh", "zsh",', '"bash", "sx", "zsh",'),
    "R41-67": ("gates/lib/bashpolicy.py", '"sh", "zsh", "dash",', '"sh", "zsx", "dash",'),
    "R41-68": ("gates/lib/bashpolicy.py", '"zsh", "dash", "ksh",', '"zsh", "dasx", "ksh",'),
    "R41-69": ("gates/lib/bashpolicy.py", '"dash", "ksh", "mksh",', '"dash", "ksx", "mksh",'),
    "R41-70": ("gates/lib/bashpolicy.py", '"ksh", "mksh", "ash",', '"ksh", "mksx", "ash",'),
    "R41-71": ("gates/lib/bashpolicy.py", '"mksh", "ash", "fish",', '"mksh", "asx", "fish",'),
    "R41-72": ("gates/lib/bashpolicy.py", '"ash", "fish", "csh",', '"ash", "fisx", "csh",'),
    "R41-73": ("gates/lib/bashpolicy.py", '"fish", "csh", "tcsh"))', '"fish", "csx", "tcsh"))'),
    "R41-74": ("gates/lib/bashpolicy.py", '"csh", "tcsh"))', '"csh", "tcsx"))'),
    # K (R41-65 to R41-74) tests.test_bashpolicy.R41NestedOperandTest (test_N11_shell_reading_stdin: the shell loop)
    "R41-75": ("gates/lib/bashpolicy.py", '_WRAPPERS = frozenset(("env",', '_WRAPPERS = frozenset(("enx",'),
    "R41-76": ("gates/lib/bashpolicy.py", '"env", "exec", "command",', '"env", "exex", "command",'),
    "R41-77": ("gates/lib/bashpolicy.py", '"exec", "command", "nohup",', '"exec", "commanx", "nohup",'),
    "R41-78": ("gates/lib/bashpolicy.py", '"command", "nohup", "xargs",', '"command", "nohux", "xargs",'),
    "R41-79": ("gates/lib/bashpolicy.py", '"nohup", "xargs", "sudo",', '"nohup", "xargx", "sudo",'),
    "R41-80": ("gates/lib/bashpolicy.py", '"xargs", "sudo", "busybox"))', '"xargs", "sudx", "busybox"))'),
    "R41-81": ("gates/lib/bashpolicy.py", '"sudo", "busybox"))', '"sudo", "busyboxx"))'),
    # K (R41-75 to R41-81) tests.test_bashpolicy.R41NestedOperandTest (test_N11_shell_reading_stdin: the wrapper loop)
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
    "R41-95": ("gates/lib/bashpolicy.py", '("-o", "-O", "+o",', '("-o", "-X", "+o",'),
    "R41-96": ("gates/lib/bashpolicy.py", '"-O", "+o", "+O",', '"-O", "+x", "+O",'),
    "R41-97": ("gates/lib/bashpolicy.py", '"+o", "+O", "--rcfile",', '"+o", "+X", "--rcfile",'),
    "R41-98": ("gates/lib/bashpolicy.py", '"+O", "--rcfile", "--init-file"))', '"+O", "--rcfilx", "--init-file"))'),
    "R41-99": ("gates/lib/bashpolicy.py", '"--rcfile", "--init-file"))', '"--rcfile", "--init-filx"))'),
    # K (R41-94 to R41-99) tests.test_bashpolicy.R41NestedOperandTest (test_N11_shell_reading_stdin: the value-option loop)
    # --- D10: _stdin_shell
    "R41-100": ("gates/lib/bashpolicy.py", "    lead = True   # still before the program word\n", "    lead = False   # still before the program word\n"),
    "R41-101": ("gates/lib/bashpolicy.py", "    shell = operand = forced = skip = after_option = False\n    for word in words + (\";\",):\n        if word in _COMMAND_ENDS:\n            if shell", "    shell = True\n    operand = forced = skip = after_option = False\n    for word in words + (\";\",):\n        if word in _COMMAND_ENDS:\n            if shell"),
    "R41-102": ("gates/lib/bashpolicy.py", "    shell = operand = forced = skip = after_option = False\n    for word in words + (\";\",):\n        if word in _COMMAND_ENDS:\n            if shell", "    operand = True\n    shell = forced = skip = after_option = False\n    for word in words + (\";\",):\n        if word in _COMMAND_ENDS:\n            if shell"),
    "R41-103": ("gates/lib/bashpolicy.py", "    shell = operand = forced = skip = after_option = False\n    for word in words + (\";\",):\n        if word in _COMMAND_ENDS:\n            if shell", "    forced = True\n    shell = operand = skip = after_option = False\n    for word in words + (\";\",):\n        if word in _COMMAND_ENDS:\n            if shell"),
    "R41-104": ("gates/lib/bashpolicy.py", "    shell = operand = forced = skip = after_option = False\n    for word in words + (\";\",):\n        if word in _COMMAND_ENDS:\n            if shell", "    skip = True\n    shell = operand = forced = after_option = False\n    for word in words + (\";\",):\n        if word in _COMMAND_ENDS:\n            if shell"),
    "R41-105": ("gates/lib/bashpolicy.py", "    shell = operand = forced = skip = after_option = False\n    for word in words + (\";\",):\n        if word in _COMMAND_ENDS:\n            if shell", "    after_option = True\n    shell = operand = forced = skip = False\n    for word in words + (\";\",):\n        if word in _COMMAND_ENDS:\n            if shell"),
    "R41-106": ("gates/lib/bashpolicy.py", "            if shell and (forced or not operand):\n", "            if shell or (forced or not operand):\n"),
    "R41-107": ("gates/lib/bashpolicy.py", "            if shell and (forced or not operand):\n", "            if shell and (forced and not operand):\n"),
    "R41-108": ("gates/lib/bashpolicy.py", "            if shell and (forced or not operand):\n", "            if shell and (forced or operand):\n"),
    "R41-109": ("gates/lib/bashpolicy.py", "            if shell and (forced or not operand):\n", "            if shell and (not operand):\n"),
    "R41-110": ("gates/lib/bashpolicy.py", "            if shell and (forced or not operand):\n                return True\n", "            if shell and (forced or not operand):\n                return False\n"),
    "R41-111": ("gates/lib/bashpolicy.py", "            lead = True\n            shell = operand", "            lead = False\n            shell = operand"),
    "R41-112": ("gates/lib/bashpolicy.py", "            shell = operand = forced = skip = after_option = False\n        elif skip:", "            operand = forced = skip = after_option = False\n        elif skip:"),
    "R41-113": ("gates/lib/bashpolicy.py", "            shell = operand = forced = skip = after_option = False\n        elif skip:", "            shell = forced = skip = after_option = False\n        elif skip:"),
    "R41-114": ("gates/lib/bashpolicy.py", "            shell = operand = forced = skip = after_option = False\n        elif skip:", "            shell = operand = skip = after_option = False\n        elif skip:"),
    "R41-115": ("gates/lib/bashpolicy.py", "            shell = operand = forced = skip = after_option = False\n        elif skip:", "            shell = operand = forced = after_option = False\n        elif skip:"),
    "R41-116": ("gates/lib/bashpolicy.py", "            shell = operand = forced = skip = after_option = False\n        elif skip:", "            shell = operand = forced = skip = False\n        elif skip:"),
    "R41-117": ("gates/lib/bashpolicy.py", "        elif skip:\n            skip = False\n", "        elif skip:\n            skip = True\n"),
    "R41-118": ("gates/lib/bashpolicy.py", "        elif word in _REDIRECTS:\n", "        elif word not in _REDIRECTS:\n"),
    "R41-119": ("gates/lib/bashpolicy.py", "        elif word in _REDIRECTS:\n            skip = True\n", "        elif word in _REDIRECTS:\n            skip = False\n"),
    "R41-120": ("gates/lib/bashpolicy.py", "        elif lead:\n            if not (", "        elif not lead:\n            if not ("),
    "R41-121": ("gates/lib/bashpolicy.py", "            if not (word in _WRAPPERS or", "            if (word in _WRAPPERS or"),
    "R41-122": ("gates/lib/bashpolicy.py", "            if not (word in _WRAPPERS or", "            if not (word not in _WRAPPERS or"),
    "R41-123": ("gates/lib/bashpolicy.py", ' or "=" in word or word[:1] == "-" or after_option):', ' or "x" in word or word[:1] == "-" or after_option):'),
    "R41-124": ("gates/lib/bashpolicy.py", ' or "=" in word or word[:1] == "-" or after_option):', ' or word[:1] == "-" or after_option):'),
    "R41-125": ("gates/lib/bashpolicy.py", ' or "=" in word or word[:1] == "-" or after_option):', ' or "=" in word or word[:1] != "-" or after_option):'),
    "R41-126": ("gates/lib/bashpolicy.py", ' or "=" in word or word[:1] == "-" or after_option):', ' or "=" in word or after_option):'),
    "R41-127": ("gates/lib/bashpolicy.py", ' or "=" in word or word[:1] == "-" or after_option):', ' or "=" in word or word[:1] == "-"):'),
    "R41-128": ("gates/lib/bashpolicy.py", "                shell = _basename(word) in _SHELLS or word in _SHELL_VARIABLES\n", "                shell = word in _SHELLS or word in _SHELL_VARIABLES\n"),
    "R41-129": ("gates/lib/bashpolicy.py", "                shell = _basename(word) in _SHELLS or word in _SHELL_VARIABLES\n", "                shell = _basename(word) not in _SHELLS or word in _SHELL_VARIABLES\n"),
    "R41-130": ("gates/lib/bashpolicy.py", "                shell = _basename(word) in _SHELLS or word in _SHELL_VARIABLES\n", "                shell = _basename(word) in _SHELLS and word in _SHELL_VARIABLES\n"),
    "R41-131": ("gates/lib/bashpolicy.py", "                shell = _basename(word) in _SHELLS or word in _SHELL_VARIABLES\n", "                shell = _basename(word) in _SHELLS or word not in _SHELL_VARIABLES\n"),
    # R41-131 re-pointed: `word[:1] == "$"` became `word in _SHELL_VARIABLES` (a `$x` argument is no shell; G1 cells)
    "R41-161": ("gates/lib/bashpolicy.py", '_SHELL_VARIABLES = ("$SHELL", "${SHELL}")', '_SHELL_VARIABLES = ("$SHELX", "${SHELL}")'),
    "R41-162": ("gates/lib/bashpolicy.py", '_SHELL_VARIABLES = ("$SHELL", "${SHELL}")', '_SHELL_VARIABLES = ("$SHELL", "${SHELX}")'),
    "R41-163": ("gates/lib/bashpolicy.py", '            operand = operand or ("c" in word and word[:2] != "--")\n', '            operand = operand or ("c" in word or word[:2] != "--")\n'),
    "R41-164": ("gates/lib/bashpolicy.py", '            operand = operand or ("c" in word and word[:2] != "--")\n', '            operand = operand or ("c" in word and word[:2] == "--")\n'),
    "R41-165": ("gates/lib/bashpolicy.py", '            operand = operand or ("c" in word and word[:2] != "--")\n', '            operand = operand or ("c" in word)\n'),
    # K (R41-161 to R41-165) tests.test_bashpolicy.R41NestedOperandTest (test_N11_shell_reading_stdin, test_D10_state_resets:
    #     "$SHELL", ${SHELL}, --rcfile, --norc, sh -c)
    "R41-132": ("gates/lib/bashpolicy.py", "                lead = False\n            after_option", "                lead = True\n            after_option"),
    "R41-133": ("gates/lib/bashpolicy.py", '            after_option = word[:1] == "-"\n', '            after_option = word[:1] != "-"\n'),
    "R41-134": ("gates/lib/bashpolicy.py", '        elif word[:1] in ("-", "+"):\n', '        elif word[:1] in ("x", "+"):\n'),
    "R41-135": ("gates/lib/bashpolicy.py", '        elif word[:1] in ("-", "+"):\n', '        elif word[:1] in ("-", "x"):\n'),
    "R41-136": ("gates/lib/bashpolicy.py", '            operand = operand or ("c" in word and', '            operand = operand or ("x" in word and'),
    "R41-137": ("gates/lib/bashpolicy.py", '            operand = operand or ("c" in word and', '            operand = ("c" in word and'),
    "R41-138": ("gates/lib/bashpolicy.py", '            forced = forced or "s" in word\n', '            forced = forced or "x" in word\n'),
    "R41-139": ("gates/lib/bashpolicy.py", '            forced = forced or "s" in word\n', '            forced = "s" in word\n'),
    "R41-140": ("gates/lib/bashpolicy.py", "            skip = word in _SHELL_VALUE_OPTIONS\n", "            skip = word not in _SHELL_VALUE_OPTIONS\n"),
    "R41-141": ("gates/lib/bashpolicy.py", "        else:\n            operand = True\n    return False\n", "        else:\n            operand = False\n    return False\n"),
    "R41-142": ("gates/lib/bashpolicy.py", "            operand = True\n    return False\n", "            operand = True\n    return True\n"),
    # K (R41-100 to R41-142) tests.test_bashpolicy.R41NestedOperandTest (test_N11_shell_reading_stdin, test_D10_state_resets)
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
    # dropped `_ansi_escape(one)` -> `_ansi_escape(text)`: a deeper text exists only when the outer text holds a nested
    #     text, and the outer text holds the deeper text's `$'` and backslash, so the outer check already refuses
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
    "R41-64": ("tests.test_bashpolicy",), "R41-65": ("tests.test_bashpolicy",), "R41-66": ("tests.test_bashpolicy",),
    "R41-67": ("tests.test_bashpolicy",), "R41-68": ("tests.test_bashpolicy",), "R41-69": ("tests.test_bashpolicy",),
    "R41-70": ("tests.test_bashpolicy",), "R41-71": ("tests.test_bashpolicy",), "R41-72": ("tests.test_bashpolicy",),
    "R41-73": ("tests.test_bashpolicy",), "R41-74": ("tests.test_bashpolicy",), "R41-75": ("tests.test_bashpolicy",),
    "R41-76": ("tests.test_bashpolicy",), "R41-77": ("tests.test_bashpolicy",), "R41-78": ("tests.test_bashpolicy",),
    "R41-79": ("tests.test_bashpolicy",), "R41-80": ("tests.test_bashpolicy",), "R41-81": ("tests.test_bashpolicy",),
    "R41-82": ("tests.test_bashpolicy",), "R41-83": ("tests.test_bashpolicy",), "R41-84": ("tests.test_bashpolicy",),
    "R41-85": ("tests.test_bashpolicy",), "R41-86": ("tests.test_bashpolicy",), "R41-87": ("tests.test_bashpolicy",),
    "R41-88": ("tests.test_bashpolicy",), "R41-89": ("tests.test_bashpolicy",), "R41-90": ("tests.test_bashpolicy",),
    "R41-91": ("tests.test_bashpolicy",), "R41-92": ("tests.test_bashpolicy",), "R41-93": ("tests.test_bashpolicy",),
    "R41-94": ("tests.test_bashpolicy",), "R41-95": ("tests.test_bashpolicy",), "R41-96": ("tests.test_bashpolicy",),
    "R41-97": ("tests.test_bashpolicy",), "R41-98": ("tests.test_bashpolicy",), "R41-99": ("tests.test_bashpolicy",),
    "R41-100": ("tests.test_bashpolicy",), "R41-101": ("tests.test_bashpolicy",), "R41-102": ("tests.test_bashpolicy",),
    "R41-103": ("tests.test_bashpolicy",), "R41-104": ("tests.test_bashpolicy",), "R41-105": ("tests.test_bashpolicy",),
    "R41-106": ("tests.test_bashpolicy",), "R41-107": ("tests.test_bashpolicy",), "R41-108": ("tests.test_bashpolicy",),
    "R41-109": ("tests.test_bashpolicy",), "R41-110": ("tests.test_bashpolicy",), "R41-111": ("tests.test_bashpolicy",),
    "R41-112": ("tests.test_bashpolicy",), "R41-113": ("tests.test_bashpolicy",), "R41-114": ("tests.test_bashpolicy",),
    "R41-115": ("tests.test_bashpolicy",), "R41-116": ("tests.test_bashpolicy",), "R41-117": ("tests.test_bashpolicy",),
    "R41-118": ("tests.test_bashpolicy",), "R41-119": ("tests.test_bashpolicy",), "R41-120": ("tests.test_bashpolicy",),
    "R41-121": ("tests.test_bashpolicy",), "R41-122": ("tests.test_bashpolicy",), "R41-123": ("tests.test_bashpolicy",),
    "R41-124": ("tests.test_bashpolicy",), "R41-125": ("tests.test_bashpolicy",), "R41-126": ("tests.test_bashpolicy",),
    "R41-127": ("tests.test_bashpolicy",), "R41-128": ("tests.test_bashpolicy",), "R41-129": ("tests.test_bashpolicy",),
    "R41-130": ("tests.test_bashpolicy",), "R41-131": ("tests.test_bashpolicy",), "R41-132": ("tests.test_bashpolicy",),
    "R41-133": ("tests.test_bashpolicy",), "R41-134": ("tests.test_bashpolicy",), "R41-135": ("tests.test_bashpolicy",),
    "R41-136": ("tests.test_bashpolicy",), "R41-137": ("tests.test_bashpolicy",), "R41-138": ("tests.test_bashpolicy",),
    "R41-139": ("tests.test_bashpolicy",), "R41-140": ("tests.test_bashpolicy",), "R41-141": ("tests.test_bashpolicy",),
    "R41-142": ("tests.test_bashpolicy",), "R41-143": ("tests.test_bashpolicy",), "R41-144": ("tests.test_bashpolicy",),
    "R41-145": ("tests.test_bashpolicy",), "R41-146": ("tests.test_bashpolicy",), "R41-147": ("tests.test_bashpolicy",),
    "R41-148": ("tests.test_bashpolicy",), "R41-149": ("tests.test_bashpolicy",), "R41-150": ("tests.test_bashpolicy",),
    "R41-151": ("tests.test_bashpolicy",), "R41-152": ("tests.test_bashpolicy",), "R41-153": ("tests.test_bashpolicy",),
    "R41-154": ("tests.test_bashpolicy",), "R41-155": ("tests.test_bashpolicy",), "R41-156": ("tests.test_bashpolicy",),
    "R41-157": ("tests.test_bashpolicy",), "R41-158": ("tests.test_bashpolicy",), "R41-159": ("tests.test_bashpolicy",),
    "R41-160": ("tests.test_bashpolicy",), "R41-161": ("tests.test_bashpolicy",), "R41-162": ("tests.test_bashpolicy",),
    "R41-163": ("tests.test_bashpolicy",), "R41-164": ("tests.test_bashpolicy",), "R41-165": ("tests.test_bashpolicy",),
    "R41-166": ("tests.test_bashpolicy",), "R41-167": ("tests.test_bashpolicy",), "R41-168": ("tests.test_bashpolicy",),
}
