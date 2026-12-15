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
# The input checks of F-20261210-aqtb: _check_aliases in effective_words -> F2b.CA1; _check_framework at install -> F2b.CF1 and at
# status_result -> F2b.CF2.
# dropped F2b.CS1 equivalent: shellscan._check_str(text, "text") in text_refusals; with only `text` bad (bytes, None, int, list, a str subclass) the next use of text (_nested_views, shellscan.scan) raises the same TypeError("text must be str, not <type>"); probe on both interpreters: 0 of 10 cases differ
# dropped F2b.CS2 equivalent: shellscan._check_str(text, "text") in effective_words, the same probe (0 of 5 cases differ)
# dropped F2b.CS3 equivalent: shellscan._check_str(text, "text") in c_option_in_text (the tuple of views calls shellscan.scan(text) first), 0 of 5 cases differ
# dropped F2b.CS4 equivalent: shellscan._check_str(text, "text") in commit_refusals (effective_words, reached after the Policy, run_gates and stop checks, raises the same error), 0 of 5 cases differ
M = {'F2b.CA1': ('gates/lib/bashpolicy.py',
             '    _check_aliases(aliases)\n    return _effective_words(text, aliases, True)\n',
             '    return _effective_words(text, aliases, True)\n'),
 'F2b.CF1': ('gates/tools/githooks.py',
             '    _check_framework(framework)\n    hooks = gitinfo.hooks_dir(root)\n    fails',
             '    hooks = gitinfo.hooks_dir(root)\n    fails'),
 'F2b.CF2': ('gates/tools/githooks.py', '    _check_framework(framework)\n    gitinfo._need_root(root)', '    gitinfo._need_root(root)'),
 'F2b.B1': ('gates/lib/bashpolicy.py', '        elif word.startswith("-") and len(word) > 1:\n', '        elif True and len(word) > 1:\n'),
 'F2b.B2': ('gates/lib/bashpolicy.py', '        shell = value.startswith("!")\n', '        shell = False\n'),
 'F2b.G1': ('gates/lib/bashpolicy.py', '            n += 2 if words[n] in _VALUE_OPTIONS else 1\n', '            n += 1\n'),
 'F2b.G2': ('gates/lib/bashpolicy.py',
            '    named = argv_C if argv_C is not None else scan.cd\n    if named == "":',
            '    named = argv_C\n    if named == "":'),
 'F2b.G3': ('gates/lib/bashpolicy.py',
            '        toks = _runs(view)\n        if "git" in toks:\n            out.extend(',
            '        toks = _runs(view)\n        if True:\n            out.extend('),
 'F2b.G4': ('gates/lib/bashpolicy.py',
            'out.extend(t for t in toks[toks.index("git") + 1:] if t in aliases)',
            'out.extend(t for t in toks[toks.index("git") + 1:])'),
 'F2b.G5': ('gates/lib/bashpolicy.py',
            '    for value in call.expansions:\n        if value.startswith("!"):\n            out.append(value[1:])\n',
            '    for value in call.expansions:\n        if not value.startswith("!"):\n            out.append(value[1:])\n'),
 'F2b.G6': ('gates/lib/bashpolicy.py',
            '    call = git_call(scan, aliases) if scan.plain else None\n    if scan.plain and call is not None and not any(',
            '    call = git_call(scan, aliases) if not scan.plain else None\n    if scan.plain and call is not None and not any('),
 'F2b.G7': ('gates/lib/bashpolicy.py',
            '        result = run_gates(p.root)\n'
            '    except GateError as e:\n'
            '        return ["FAIL hook.bash.gates: %s; %s" % (safe_text(e), _BANG)]\n'
            '    if not isinstance(result, Result):\n',
            '        result = run_gates(p.root)\n'
            '    except GateError as e:\n'
            '        return ["FAIL hook.bash.gates: %s; %s" % (safe_text(e), _BANG)]\n'
            '    if False:\n'),
 'F2b.G9': ('gates/hooks/pre_bash.py',
            '    if not (is_commit or is_write):\n        return [], None\n    run = _run_gates(ctx)',
            '    if False:\n        return [], None\n    run = _run_gates(ctx)'),
 'F2b.G10': ('gates/lib/bashpolicy.py',
             'git option -c before the subcommand is refused; %s" % _WAY)\n    reason = safe_text(scan.reason) if not scan.plain',
             'git option -c before the subcommand is refused; %s" % "")\n    reason = safe_text(scan.reason) if not scan.plain'),
 'F2b.G11': ('gates/lib/bashpolicy.py',
             '"FAIL hook.bash.compound: git commit runs as its own command (%s); %s" % (safe_text(scan.reason), _WAY)]',
             '"FAIL hook.bash.compound: git commit runs as its own command (%s); %s" % ("", _WAY)]'),
 'F2b.G12': ('gates/lib/bashpolicy.py',
             '"FAIL hook.bash.not-git: env option %s is refused; %s" % (safe_text(_option_word(word)), _WAY))',
             '"FAIL hook.bash.not-git: env option %s is refused; %s" % ("", _WAY))'),
 'F2b.G13': ('gates/lib/bashpolicy.py',
             '"FAIL hook.bash.not-git: env operand %s is refused; %s" % (safe_text(name), _WAY))',
             '"FAIL hook.bash.not-git: env operand %s is refused; %s" % ("", _WAY))')}
KILL = {'F2b.CA1': ('tests.test_bashpolicy',),
 'F2b.CF1': ('tests.test_githooks',),
 'F2b.CF2': ('tests.test_bashpolicy',),
 'F2b.B1': ('tests.test_bashpolicy',),
 'F2b.B2': ('tests.test_bashpolicy',),
 'F2b.G1': ('tests.test_bashpolicy',),
 'F2b.G2': ('tests.test_bashpolicy',),
 'F2b.G3': ('tests.test_bashpolicy',),
 'F2b.G4': ('tests.test_bashpolicy',),
 'F2b.G5': ('tests.test_bashpolicy',),
 'F2b.G6': ('tests.test_bashpolicy',),
 'F2b.G7': ('tests.test_bashpolicy',),
 'F2b.G9': ('tests.test_bashpolicy',),
 'F2b.G10': ('tests.test_bashpolicy',),
 'F2b.G11': ('tests.test_bashpolicy',),
 'F2b.G12': ('tests.test_bashpolicy',),
 'F2b.G13': ('tests.test_bashpolicy',)}
GUARD = ('F2b.CA1', 'F2b.CF1', 'F2b.CF2', 'F2b.B1', 'F2b.B2', 'F2b.G1', 'F2b.G2', 'F2b.G3', 'F2b.G4', 'F2b.G5', 'F2b.G6', 'F2b.G7', 'F2b.G9')
