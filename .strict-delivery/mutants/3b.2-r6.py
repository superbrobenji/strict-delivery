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
    "R6-1": ("gates/lib/bashpolicy.py", "    if skip:\n        return False, operand, forced\n", "    if not skip:\n        return False, operand, forced\n"),
    # K tests.test_bashpolicy.R6StdinShellTest (test_invariants_of_the_replaced_code, test_V1_digits)
    # R6-2 to R6-6 re-pointed with more context (fix round 7a): the U2 branch added a second `return False, operand, forced`
    "R6-2": ("gates/lib/bashpolicy.py", "    if skip:\n        return False, operand, forced\n", "    if skip:\n        return True, operand, forced\n"),
    # K tests.test_bashpolicy.R6StdinShellTest (test_invariants_of_the_replaced_code: `bash > g x`)
    "R6-3": ("gates/lib/bashpolicy.py", "    if skip:\n        return False, operand, forced\n", "    if skip:\n        return False, True, forced\n"),
    # K tests.test_bashpolicy.R6StdinShellTest (test_invariants_of_the_replaced_code: `bash > g`; test_S5_option_with_a_value)
    "R6-4": ("gates/lib/bashpolicy.py", "    if skip:\n        return False, operand, forced\n", "    if skip:\n        return False, False, forced\n"),
    # K tests.test_bashpolicy.R6StdinShellTest (test_invariants_of_the_replaced_code: `bash x > g`)
    "R6-5": ("gates/lib/bashpolicy.py", "    if skip:\n        return False, operand, forced\n", "    if skip:\n        return False, operand, True\n"),
    # K tests.test_bashpolicy.R6StdinShellTest (test_invariants_of_the_replaced_code: `bash x > g`)
    "R6-6": ("gates/lib/bashpolicy.py", "    if skip:\n        return False, operand, forced\n", "    if skip:\n        return False, operand, False\n"),
    # K tests.test_bashpolicy.R6StdinShellTest (test_invariants_of_the_replaced_code: `bash -s x > g`)
    # --- _after_shell: a redirection
    "R6-7": ("gates/lib/bashpolicy.py", "    if word in _REDIRECTS:\n        return True, operand, forced\n", "    if word not in _REDIRECTS:\n        return True, operand, forced\n"),
    # K tests.test_bashpolicy.R6StdinShellTest (test_invariants_of_the_replaced_code, test_V1_digits)
    "R6-8": ("gates/lib/bashpolicy.py", "        return True, operand, forced\n", "        return False, operand, forced\n"),
    # K tests.test_bashpolicy.R6StdinShellTest (test_invariants_of_the_replaced_code: `bash > g`)
    "R6-9": ("gates/lib/bashpolicy.py", "        return True, operand, forced\n", "        return True, True, forced\n"),
    # K tests.test_bashpolicy.R6StdinShellTest (test_invariants_of_the_replaced_code: `bash > g`)
    "R6-10": ("gates/lib/bashpolicy.py", "        return True, operand, forced\n", "        return True, False, forced\n"),
    # K tests.test_bashpolicy.R6StdinShellTest (test_invariants_of_the_replaced_code: `bash x > g`)
    "R6-11": ("gates/lib/bashpolicy.py", "        return True, operand, forced\n", "        return True, operand, True\n"),
    # K tests.test_bashpolicy.R6StdinShellTest (test_invariants_of_the_replaced_code: `bash x > g`)
    "R6-12": ("gates/lib/bashpolicy.py", "        return True, operand, forced\n", "        return True, operand, False\n"),
    # K tests.test_bashpolicy.R6StdinShellTest (test_invariants_of_the_replaced_code: `bash -s x > g`)
    # --- _after_shell: an option word
    "R6-13": ("gates/lib/bashpolicy.py", '    if word[:1] in ("-", "+"):\n', '    if word[:1] in ("x", "+"):\n'),
    # K tests.test_bashpolicy.R6StdinShellTest (test_S5_dash_s, test_S2_generated_prefix_chains)
    "R6-14": ("gates/lib/bashpolicy.py", '    if word[:1] in ("-", "+"):\n', '    if word[:1] in ("-", "x"):\n'),
    # K tests.test_bashpolicy.R6StdinShellTest (test_S2_generated_prefix_chains: `+o pipefail`)
    "R6-15": ("gates/lib/bashpolicy.py", '    if word[:1] in ("-", "+"):\n', '    if word[:2] in ("-", "+"):\n'),
    # K tests.test_bashpolicy.R6StdinShellTest (test_S5_dash_s)
    "R6-16": ("gates/lib/bashpolicy.py", '    if word[:1] in ("-", "+"):\n', '    if word[:1] not in ("-", "+"):\n'),
    # K tests.test_bashpolicy.R6StdinShellTest (test_S5_dash_s)
    "R6-17": ("gates/lib/bashpolicy.py", "        return word in _SHELL_VALUE_OPTIONS, operand or", "        return word not in _SHELL_VALUE_OPTIONS, operand or"),
    # K tests.test_bashpolicy.R6StdinShellTest (test_S5_option_with_a_value: `bash -o pipefail`)
    "R6-18": ("gates/lib/bashpolicy.py", 'operand or ("c" in word and word[:2] != "--"), forced', 'operand and ("c" in word and word[:2] != "--"), forced'),
    # K tests.test_bashpolicy.R6StdinShellTest (test_invariants_of_the_replaced_code: `bash -c x`)
    "R6-19": ("gates/lib/bashpolicy.py", 'operand or ("c" in word and word[:2] != "--"), forced', '("c" in word and word[:2] != "--"), forced'),
    # K tests.test_bashpolicy.R6StdinShellTest (test_invariants_of_the_replaced_code: `bash x -e`)
    "R6-20": ("gates/lib/bashpolicy.py", 'operand or ("c" in word and word[:2] != "--"), forced', 'operand or ("x" in word and word[:2] != "--"), forced'),
    # K tests.test_bashpolicy.R6StdinShellTest (test_S2_generated_prefix_chains: `-xc`, `-c 3`)
    "R6-21": ("gates/lib/bashpolicy.py", 'operand or ("c" in word and word[:2] != "--"), forced', 'operand or ("c" not in word and word[:2] != "--"), forced'),
    # K tests.test_bashpolicy.R6StdinShellTest (test_S5_option_with_a_value, test_S2_generated_prefix_chains)
    "R6-22": ("gates/lib/bashpolicy.py", 'operand or ("c" in word and word[:2] != "--"), forced', 'operand or ("c" in word or word[:2] != "--"), forced'),
    # K tests.test_bashpolicy.R6StdinShellTest (test_S5_option_with_a_value: `-o pipefail`)
    "R6-23": ("gates/lib/bashpolicy.py", 'operand or ("c" in word and word[:2] != "--"), forced', 'operand or ("c" in word and word[:2] == "--"), forced'),
    # K tests.test_bashpolicy.R6StdinShellTest (test_S5_rcfile: `--rcfile f`)
    "R6-24": ("gates/lib/bashpolicy.py", 'operand or ("c" in word and word[:2] != "--"), forced', 'operand or ("c" in word and word[:2] != "-x"), forced'),
    # K tests.test_bashpolicy.R6StdinShellTest (test_S5_rcfile: `--rcfile f`)
    "R6-25": ("gates/lib/bashpolicy.py", 'operand or ("c" in word and word[:2] != "--"), forced', 'operand or ("c" in word and word[:1] != "--"), forced'),
    # K tests.test_bashpolicy.R6StdinShellTest (test_S5_rcfile: `--rcfile f`)
    "R6-26": ("gates/lib/bashpolicy.py", 'word[:2] != "--"), forced or "s" in word\n', 'word[:2] != "--"), forced and "s" in word\n'),
    # K tests.test_bashpolicy.R6StdinShellTest (test_invariants_of_the_replaced_code: `bash -s x`)
    "R6-27": ("gates/lib/bashpolicy.py", 'word[:2] != "--"), forced or "s" in word\n', 'word[:2] != "--"), forced or "x" in word\n'),
    # K tests.test_bashpolicy.R6StdinShellTest (test_invariants_of_the_replaced_code: `bash -s x`)
    "R6-28": ("gates/lib/bashpolicy.py", 'word[:2] != "--"), forced or "s" in word\n', 'word[:2] != "--"), forced or "s" not in word\n'),
    # K tests.test_bashpolicy.R6StdinShellTest (test_invariants_of_the_replaced_code: `bash -e x`)
    "R6-29": ("gates/lib/bashpolicy.py", 'word[:2] != "--"), forced or "s" in word\n', 'word[:2] != "--"), "s" in word\n'),
    # K tests.test_bashpolicy.R6StdinShellTest (test_invariants_of_the_replaced_code: `bash -s -e x`)
    # --- _after_shell: an operand word
    "R6-30": ("gates/lib/bashpolicy.py", "    return False, True, forced\n", "    return True, True, forced\n"),
    # K tests.test_bashpolicy.R6StdinShellTest (test_invariants_of_the_replaced_code: `bash x -s`)
    "R6-31": ("gates/lib/bashpolicy.py", "    return False, True, forced\n", "    return False, False, forced\n"),
    # K tests.test_bashpolicy.R6StdinShellTest (test_invariants_of_the_replaced_code, test_V1_digits: `bash script.sh`)
    "R6-32": ("gates/lib/bashpolicy.py", "    return False, True, forced\n", "    return False, True, True\n"),
    # K tests.test_bashpolicy.R6StdinShellTest (test_invariants_of_the_replaced_code, test_V1_digits: `bash script.sh`)
    "R6-33": ("gates/lib/bashpolicy.py", "    return False, True, forced\n", "    return False, True, False\n"),
    # K tests.test_bashpolicy.R6StdinShellTest (test_invariants_of_the_replaced_code: `bash -s x`)
    # --- _stdin_shell
    "R6-34": ("gates/lib/bashpolicy.py", "    states: set = set()\n", "    states: set = {(False, False, False)}\n"),
    # K tests.test_bashpolicy.R6StdinShellTest (test_invariants_of_the_replaced_code: `; echo git`, an empty first command)
    # R6-35 and R6-36 re-pointed (fix round 7a): the loop is now `padded = words + (";",)` and `enumerate(padded)`
    "R6-35": ("gates/lib/bashpolicy.py", '    padded = words + (";",)\n', '    padded = words + ("x",)\n'),
    # K tests.test_bashpolicy.R6StdinShellTest (test_S1_<prefix>: the last command of the text is not judged)
    "R6-36": ("gates/lib/bashpolicy.py", '    for at, word in enumerate(padded):\n        if word in _COMMAND_ENDS:\n            if any(', '    for at, word in enumerate(padded):\n        if word not in _COMMAND_ENDS:\n            if any('),
    # K tests.test_bashpolicy.R6StdinShellTest (test_S1_<prefix>)
    "R6-37": ("gates/lib/bashpolicy.py", "            if any(forced or not operand for _skip, operand, forced in states):\n", "            if all(forced or not operand for _skip, operand, forced in states):\n"),
    # K tests.test_bashpolicy.R6StdinShellTest (test_unstated_shell_word_as_an_argument: `bash bash`, two states at the end)
    "R6-38": ("gates/lib/bashpolicy.py", "            if any(forced or not operand for _skip, operand, forced in states):\n", "            if any(forced and not operand for _skip, operand, forced in states):\n"),
    # K tests.test_bashpolicy.R6StdinShellTest (test_S1_<prefix>, test_S5_dash_s: `bash -s x`)
    "R6-39": ("gates/lib/bashpolicy.py", "            if any(forced or not operand for _skip, operand, forced in states):\n", "            if any(forced or operand for _skip, operand, forced in states):\n"),
    # K tests.test_bashpolicy.R6StdinShellTest (test_S1_<prefix>: `nice -n 5 bash` has no operand)
    "R6-40": ("gates/lib/bashpolicy.py", "            if any(forced or not operand for _skip, operand, forced in states):\n", "            if any(not operand for _skip, operand, forced in states):\n"),
    # K tests.test_bashpolicy.R6StdinShellTest (test_invariants_of_the_replaced_code: `bash -s x`)
    "R6-41": ("gates/lib/bashpolicy.py", "            if any(forced or not operand for _skip, operand, forced in states):\n", "            if any(forced for _skip, operand, forced in states):\n"),
    # K tests.test_bashpolicy.R6StdinShellTest (test_S1_<prefix>: `nice -n 5 bash` has no operand)
    "R6-42": ("gates/lib/bashpolicy.py", "for _skip, operand, forced in states):\n", "for operand, _skip, forced in states):\n"),
    # K tests.test_bashpolicy.R6StdinShellTest (test_invariants_of_the_replaced_code, test_V1_digits: `bash script.sh`)
    "R6-43": ("gates/lib/bashpolicy.py", "                return True\n            states = set()\n", "                return False\n            states = set()\n"),
    # K tests.test_bashpolicy.R6StdinShellTest (test_S1_<prefix>)
    "R6-44": ("gates/lib/bashpolicy.py", "            states = set()\n        else:\n", "            states = states\n        else:\n"),
    # K tests.test_bashpolicy.R6StdinShellTest (test_invariants_of_the_replaced_code: `bash x; ls -s; git log`)
    "R6-45": ("gates/lib/bashpolicy.py", "            states = set()\n        else:\n", "            states = {(False, False, False)}\n        else:\n"),
    # K tests.test_bashpolicy.R6StdinShellTest (test_invariants_of_the_replaced_code: `bash x && ls`)
    # R6-46 to R6-48 and R6-58 re-pointed (fix round 7a): the call passes the next word, `padded[at + 1]`
    "R6-46": ("gates/lib/bashpolicy.py", "            states = {_after_shell(state, word, padded[at + 1]) for state in states}\n", "            states = {_after_shell(state, \"\", padded[at + 1]) for state in states}\n"),
    # K tests.test_bashpolicy.R6StdinShellTest (test_S5_dash_s: `bash -s`, test_S2_generated_prefix_chains)
    "R6-47": ("gates/lib/bashpolicy.py", "            states = {_after_shell(state, word, padded[at + 1]) for state in states}\n", "            states = {_after_shell((False, False, False), word, padded[at + 1]) for state in states}\n"),
    # K tests.test_bashpolicy.R6StdinShellTest (test_S5_option_with_a_value, test_S2_generated_prefix_chains)
    "R6-48": ("gates/lib/bashpolicy.py", "            states = {_after_shell(state, word, padded[at + 1]) for state in states}\n", "            states = states\n"),
    # K tests.test_bashpolicy.R6StdinShellTest (test_invariants_of_the_replaced_code, test_V1_digits: `bash script.sh`)
    # R6-49 to R6-52 removed: they mutated `if _basename(word) in _SHELLS or word in _SHELL_VARIABLES:`, which moved into
    #     `_shell_word` (assignments are no shell word); the same operands are R6-69 to R6-72 below
    "R6-53": ("gates/lib/bashpolicy.py", "                states.add((False, False, False))\n", "                states.add((True, False, False))\n"),
    # K tests.test_bashpolicy.R6StdinShellTest (test_S5_option_with_a_value, test_S2_generated_prefix_chains)
    "R6-54": ("gates/lib/bashpolicy.py", "                states.add((False, False, False))\n", "                states.add((False, True, False))\n"),
    # K tests.test_bashpolicy.R6StdinShellTest (test_S1_<prefix>: `nice -n 5 bash` has no operand)
    "R6-55": ("gates/lib/bashpolicy.py", "                states.add((False, False, False))\n", "                states.add((False, False, True))\n"),
    # K tests.test_bashpolicy.R6StdinShellTest (test_invariants_of_the_replaced_code, test_V1_digits: `bash script.sh`)
    "R6-56": ("gates/lib/bashpolicy.py", "                states.add((False, False, False))\n", "                pass\n"),
    # K tests.test_bashpolicy.R6StdinShellTest (test_S1_<prefix>)
    "R6-57": ("gates/lib/bashpolicy.py", "                states.add((False, False, False))\n    return False\n", "                states.add((False, False, False))\n    return True\n"),
    # K tests.test_bashpolicy.R6StdinShellTest (test_invariants_of_the_replaced_code, test_V1_code_point: every negative)
    "R6-58": ("gates/lib/bashpolicy.py", "            states = {_after_shell(state, word, padded[at + 1]) for state in states}\n            if _shell_word(word):\n                states.add((False, False, False))\n", "            if _shell_word(word):\n                states.add((False, False, False))\n            states = {_after_shell(state, word, padded[at + 1]) for state in states}\n"),
    # K tests.test_bashpolicy.R6StdinShellTest (test_S1_<prefix>: the shell word itself would step as an operand)
    # --- _shell_word and its call (the assignment rule)
    "R6-59": ("gates/lib/bashpolicy.py", "            if _shell_word(word):\n", "            if not _shell_word(word):\n"),
    # K tests.test_bashpolicy.R6StdinShellTest (test_invariants_of_the_replaced_code, test_V1_code_point: the negatives)
    "R6-60": ("gates/lib/bashpolicy.py", "            if _shell_word(word):\n", "            if _shell_word(\"\"):\n"),
    # K tests.test_bashpolicy.R6StdinShellTest (test_S1_<prefix>)
    "R6-61": ("gates/lib/bashpolicy.py", '    name, equals, _value = word.partition("=")\n', '    equals, name, _value = word.partition("=")\n'),
    # K tests.test_bashpolicy.R6StdinShellTest (test_S1_<prefix>)
    "R6-62": ("gates/lib/bashpolicy.py", '    name, equals, _value = word.partition("=")\n', '    name, equals, _value = word.partition("x")\n'),
    # K tests.test_bashpolicy.R6StdinShellTest (test_invariants_of_the_replaced_code: `A=/bin/bash; git log`)
    "R6-63": ("gates/lib/bashpolicy.py", '    return not (equals and "/" not in name) and (', '    return (equals and "/" not in name) and ('),
    # K tests.test_bashpolicy.R6StdinShellTest (test_S1_<prefix>)
    "R6-64": ("gates/lib/bashpolicy.py", '    return not (equals and "/" not in name) and (', '    return not (equals or "/" not in name) and ('),
    # K tests.test_bashpolicy.R6StdinShellTest (test_S1_<prefix>: a word with no `=` is a shell word)
    "R6-65": ("gates/lib/bashpolicy.py", '    return not (equals and "/" not in name) and (', '    return not ("/" not in name) and ('),
    # K tests.test_bashpolicy.R6StdinShellTest (test_S1_<prefix>)
    "R6-66": ("gates/lib/bashpolicy.py", '"/" not in name) and (_basename', '"/" in name) and (_basename'),
    # K tests.test_bashpolicy.R6StdinShellTest (test_invariants_of_the_replaced_code: `/tmp/a=b/bash`, `A=/bin/bash`)
    "R6-67": ("gates/lib/bashpolicy.py", '"/" not in name) and (_basename', '"x" not in name) and (_basename'),
    # K tests.test_bashpolicy.R6StdinShellTest (test_invariants_of_the_replaced_code: `/tmp/a=b/bash`, `A=/bin/bash`)
    "R6-68": ("gates/lib/bashpolicy.py", '"/" not in name) and (_basename', '"/" not in name) or (_basename'),
    # K tests.test_bashpolicy.R6StdinShellTest (test_invariants_of_the_replaced_code: `A=/bin/bash; git log`)
    "R6-69": ("gates/lib/bashpolicy.py", "(_basename(word) in _SHELLS or word in _SHELL_VARIABLES)\n", "(word in _SHELLS or word in _SHELL_VARIABLES)\n"),
    # K tests.test_bashpolicy.R6StdinShellTest (test_S2_every_shell_word_after_a_prefix: `/bin/bash`; test_V1_code_point)
    "R6-70": ("gates/lib/bashpolicy.py", "(_basename(word) in _SHELLS or word in _SHELL_VARIABLES)\n", "(_basename(word) not in _SHELLS or word in _SHELL_VARIABLES)\n"),
    # K tests.test_bashpolicy.R6StdinShellTest (test_invariants_of_the_replaced_code, test_V1_code_point: the negatives)
    "R6-71": ("gates/lib/bashpolicy.py", "(_basename(word) in _SHELLS or word in _SHELL_VARIABLES)\n", "(_basename(word) in _SHELLS and word in _SHELL_VARIABLES)\n"),
    # K tests.test_bashpolicy.R6StdinShellTest (test_S1_<prefix>)
    "R6-72": ("gates/lib/bashpolicy.py", "(_basename(word) in _SHELLS or word in _SHELL_VARIABLES)\n", "(_basename(word) in _SHELLS or word not in _SHELL_VARIABLES)\n"),
    # K tests.test_bashpolicy.R6StdinShellTest (test_invariants_of_the_replaced_code: `$x` is no shell)
}

KILL = {
    "R6-1": ("tests.test_bashpolicy",), "R6-2": ("tests.test_bashpolicy",), "R6-3": ("tests.test_bashpolicy",),
    "R6-4": ("tests.test_bashpolicy",), "R6-5": ("tests.test_bashpolicy",), "R6-6": ("tests.test_bashpolicy",),
    "R6-7": ("tests.test_bashpolicy",), "R6-8": ("tests.test_bashpolicy",), "R6-9": ("tests.test_bashpolicy",),
    "R6-10": ("tests.test_bashpolicy",), "R6-11": ("tests.test_bashpolicy",), "R6-12": ("tests.test_bashpolicy",),
    "R6-13": ("tests.test_bashpolicy",), "R6-14": ("tests.test_bashpolicy",), "R6-15": ("tests.test_bashpolicy",),
    "R6-16": ("tests.test_bashpolicy",), "R6-17": ("tests.test_bashpolicy",), "R6-18": ("tests.test_bashpolicy",),
    "R6-19": ("tests.test_bashpolicy",), "R6-20": ("tests.test_bashpolicy",), "R6-21": ("tests.test_bashpolicy",),
    "R6-22": ("tests.test_bashpolicy",), "R6-23": ("tests.test_bashpolicy",), "R6-24": ("tests.test_bashpolicy",),
    "R6-25": ("tests.test_bashpolicy",), "R6-26": ("tests.test_bashpolicy",), "R6-27": ("tests.test_bashpolicy",),
    "R6-28": ("tests.test_bashpolicy",), "R6-29": ("tests.test_bashpolicy",), "R6-30": ("tests.test_bashpolicy",),
    "R6-31": ("tests.test_bashpolicy",), "R6-32": ("tests.test_bashpolicy",), "R6-33": ("tests.test_bashpolicy",),
    "R6-34": ("tests.test_bashpolicy",), "R6-35": ("tests.test_bashpolicy",), "R6-36": ("tests.test_bashpolicy",),
    "R6-37": ("tests.test_bashpolicy",), "R6-38": ("tests.test_bashpolicy",), "R6-39": ("tests.test_bashpolicy",),
    "R6-40": ("tests.test_bashpolicy",), "R6-41": ("tests.test_bashpolicy",), "R6-42": ("tests.test_bashpolicy",),
    "R6-43": ("tests.test_bashpolicy",), "R6-44": ("tests.test_bashpolicy",), "R6-45": ("tests.test_bashpolicy",),
    "R6-46": ("tests.test_bashpolicy",), "R6-47": ("tests.test_bashpolicy",), "R6-48": ("tests.test_bashpolicy",),
    "R6-53": ("tests.test_bashpolicy",), "R6-54": ("tests.test_bashpolicy",),
    "R6-55": ("tests.test_bashpolicy",), "R6-56": ("tests.test_bashpolicy",), "R6-57": ("tests.test_bashpolicy",),
    "R6-58": ("tests.test_bashpolicy",), "R6-59": ("tests.test_bashpolicy",), "R6-60": ("tests.test_bashpolicy",),
    "R6-61": ("tests.test_bashpolicy",), "R6-62": ("tests.test_bashpolicy",), "R6-63": ("tests.test_bashpolicy",),
    "R6-64": ("tests.test_bashpolicy",), "R6-65": ("tests.test_bashpolicy",), "R6-66": ("tests.test_bashpolicy",),
    "R6-67": ("tests.test_bashpolicy",), "R6-68": ("tests.test_bashpolicy",), "R6-69": ("tests.test_bashpolicy",),
    "R6-70": ("tests.test_bashpolicy",), "R6-71": ("tests.test_bashpolicy",), "R6-72": ("tests.test_bashpolicy",),
}
GUARD = (
    "R6-1",
    "R6-10",
    "R6-11",
    "R6-12",
    "R6-13",
    "R6-14",
    "R6-15",
    "R6-16",
    "R6-17",
    "R6-18",
    "R6-19",
    "R6-2",
    "R6-20",
    "R6-21",
    "R6-22",
    "R6-23",
    "R6-24",
    "R6-25",
    "R6-26",
    "R6-27",
    "R6-28",
    "R6-29",
    "R6-3",
    "R6-30",
    "R6-31",
    "R6-32",
    "R6-33",
    "R6-34",
    "R6-35",
    "R6-36",
    "R6-37",
    "R6-38",
    "R6-39",
    "R6-4",
    "R6-40",
    "R6-41",
    "R6-42",
    "R6-43",
    "R6-44",
    "R6-45",
    "R6-46",
    "R6-47",
    "R6-48",
    "R6-5",
    "R6-53",
    "R6-54",
    "R6-55",
    "R6-56",
    "R6-57",
    "R6-58",
    "R6-59",
    "R6-6",
    "R6-60",
    "R6-61",
    "R6-62",
    "R6-63",
    "R6-64",
    "R6-65",
    "R6-66",
    "R6-67",
    "R6-68",
    "R6-69",
    "R6-7",
    "R6-70",
    "R6-71",
    "R6-72",
    "R6-8",
    "R6-9",
)
# V2-65 trim (hk12-trim, owner cuts 1, 2, 4 and 5 and the planted-bug drops list): 68 ids before, 68 kept, 0 dropped, 68 on a guard condition (GUARD)
