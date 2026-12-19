# Task 3b.3 parts 1, 1a, 1b (push list, base-checked-out list, base-update list, wiring, the bound agent's ref list), CI3
# format (tests/ci_mutants.py on main). Ids N1..N73 of task-3b.3-domain.md line 401 are kept where their text exists
# (N1-N10, N12-N15, N17-N19, N21, N23 (BASE_WORDS, one per word), N24-N28, N30-N33, N72 for the lists); N74..N160 are
# operands of the part 1 and 1a code; N161.. are the part 1b ref list (`ref_refusals` and its helpers). "tb" =
# tests/test_bashpolicy.py, "th" = the 3b.3 hook classes (Lists3b3HookTest, Rows3b3HookTest, RefHookTest), now in
# tests/test_hook_bash_rules.py (the Task 3b.3 batch split tests/test_hook_bash.py by class). Part 1c-A (the gh list's trigger, program and option rules, `gh repo sync`, `gh alias`; REF_WORDS and the wiring) is GH-1..GH-38 at the end of M; part 1c-B (`gh pr merge`, `gh api`) and part 2 (generators H1-H8) append later.
# Trimmed by the owner's rules of 2026-11-29 (stream-common lines 83-92), cut numbers as in line 84: (1) per-operand ids only on
# guard conditions, one hand-picked id for every other changed condition; (2) comparisons only their boundary variants;
# (3) not a table rule (CI sampling); (4) one id per condition where a generated test matrix enumerates the operand; (5) no
# extra id for a line a red-on-parent transcript already proves. GUARD below lists the ids that sit on a guard condition.
# The ids N1, N2 and N3 of part 1 clashed with the ids of the same names in 6R.2.py (ids are unique across tables) and are
# renamed B3-N1, B3-N2 and B3-N3.
# Dropped (cannot change behaviour, one reason each): `p.branch is None or p.branch != p.base` -> `p.branch != p.base`
# (None != base is True, same verdict); the `list(dict.fromkeys(deny))` dedupe in pre_bash.handle (no text reaches both
# 3b.2's compound line and a list's identical line: the lists run only for plain git programs, so removal is unobservable);
# `_push_words` `word == "-"` positional guard (a lone `-` is also a letter-less cluster: `all(...)` of an empty tail is true
# and the word would be a no-op option, the refspec check of `-` as a destination never matches the base); `n == 0` source
# skip of a remote slot -> equivalent only for deletions (kept as N92).

M = {
    # --- _strip_ref, destination reading (decision Q3 (b), GP1)
    # dropped N75: cut 1 (the constant of the same statement as B3-N1/N74, killed by the same destination tests)
    # re-pointed (merge of the part 1b diff): the text now also occurs in `_push_ref_refused`; context added so it occurs once
    'N4': ('gates/lib/bashpolicy.py', '        gone = deletion or (colon and src == "")\n', '        gone = deletion\n'),
    'N78': ('gates/lib/bashpolicy.py', '        elif dst == "":\n            hit = True\n            continue\n', '        elif dst == "":\n            continue\n'),
    'N79': ('gates/lib/bashpolicy.py', '        if x[:1] == "^" or "*" in x or x.count(":") > 1:\n', '        if "*" in x or x.count(":") > 1:\n'),
    # dropped N81: cut 1 (rpartition for partition: the same refspec condition as N10/N79/N80)
    # --- _push_words, the closed option grammar (decision Q4 (a))
    'N5': ('gates/lib/bashpolicy.py', '            if name in ("--all", "--mirror", "--prune") and not eq:\n', '            if name in ("--mirror", "--prune") and not eq:\n'),
    'N6': ('gates/lib/bashpolicy.py', '            if name in ("--all", "--mirror", "--prune") and not eq:\n', '            if name in ("--all", "--prune") and not eq:\n'),
    'N7': ('gates/lib/bashpolicy.py', '            if name in ("--all", "--mirror", "--prune") and not eq:\n', '            if name in ("--all", "--mirror") and not eq:\n'),
    # dropped N82: cut 1 (`and not eq` of the condition whose names are N5-N7)
    'N8': ('gates/lib/bashpolicy.py', '            elif name == "--delete" and not eq:\n', '            elif False:\n'),
    # dropped N83: cut 1 (one id per `_PUSH_LETTERS` literal: N84 removes a letter)
    # dropped N86: cut 1 (one id per option condition: N85 covers the value options)
    # re-pointed (same reason: `_plain_words` and `_branch_refused` have the same two lines)
    # --- the refspec-less cases (ruling P:3341; GP2, GP3)
    'N12': ('gates/lib/bashpolicy.py', '    if _on_base(p):\n        return True, None\n    merge = None\n', '    if False:\n        return True, None\n    merge = None\n'),
    'N13': ('gates/lib/bashpolicy.py', '        if merge is not None and _is_base(merge, p.base):\n', '        if merge is not None and merge == "refs/heads/" + p.base:\n'),
    'N14': ('gates/lib/bashpolicy.py', '_config(p, "push.default") == "matching":', '_config(p, "push.default") == "Matching":'),
    # re-pointed (the two lines now also occur in `_less_destination_ok`, which ends in `return False`): `return True, merge` added
    'N89': ('gates/lib/bashpolicy.py', '        for remote in _remotes(p):\n            if _config(p, "remote.%s.push" % remote) is not None or _config(p, "remote.%s.mirror" % remote) is not None:\n                return True, merge\n', '        for remote in _remotes(p):\n            if _config(p, "remote.%s.push" % remote) is not None:\n                return True, merge\n'),
    'N90': ('gates/lib/bashpolicy.py', '    if p.branch is None:\n        reasons.append("HEAD is detached; name the destination")\n        return False, None\n', '    if False:\n        reasons.append("HEAD is detached; name the destination")\n        return False, None\n'),
    'N91': ('gates/lib/bashpolicy.py', '        merge = _config(p, "branch.%s.merge" % p.branch)\n        if merge is not None', '        merge = _config(p, "branch.%s.remote" % p.branch)\n        if merge is not None'),
    'N92': ('gates/lib/bashpolicy.py', '        if n == 0:\n            continue\n        gone = ', '        gone = '),
    'N93': ('gates/lib/bashpolicy.py', '    if not refspecs and not modes and not deletion:\n', '    if not refspecs and not modes:\n'),
    # re-pointed (`_push_ref_refused` has the same line): `updates: list = []` added
    # dropped N94: :84.1 and line 100 (constant at gates/lib/bashpolicy.py:1230, not a condition or guard)
    'N95': ('gates/lib/bashpolicy.py', '    except GateError as e:\n        reasons.append(safe_text(e))\n    return False, merge\n', '    except GateError:\n        pass\n    return False, merge\n'),
    # --- part 1a continuation: the bypass option, the refspec-less merge value read once (WH5), a deletion with no ref
    # dropped N146: cut 1 (a constant of the same condition as N145 (`if False`), which the same tests kill)
    'N147': ('gates/lib/bashpolicy.py', '    return False, merge\n', '    return False, None\n'),
    'N148': ('gates/lib/bashpolicy.py', '        less, merge = _refspec_less(p, reasons)\n        hit = less or hit\n', '        less, merge = _refspec_less(p, reasons)\n        hit = less\n'),
    'N149': ('gates/lib/bashpolicy.py', '    if deletion and not refspecs:   # git itself', '    if deletion:   # git itself'),
    'N150': ('gates/lib/bashpolicy.py', '    if deletion and not refspecs:   # git itself', '    if not refspecs:   # git itself'),
    'N151': ('gates/lib/bashpolicy.py', 'reasons.append("a deletion names no ref; name it")', 'reasons.append("a deletion names no ref")'),
    # --- an alias name reaches the lists by its resolved word (BU14), and the UF-A index text of a push
    'N153': ('gates/lib/bashpolicy.py', ' or _alias_names(text, p, words)):\n', '):\n'),
    # dropped as equivalent: `toks.index("git") + 1` -> `toks.index("git")` (the `git` token is no alias name that resolves to a
    # list word unless an alias is named `git`, which git itself refuses), and the `memo` cache -> none (a cache only).
    # dropped N157: cut 1 (the same non-guard condition as N137, one hand-picked id)
    'N158': ('gates/lib/bashpolicy.py', 'ln.replace("refused for a commit", "refused for a git push")', 'ln.replace("refused for a commit", "refused for a push")'),
    'N160': ('gates/lib/bashpolicy.py', '            for ln in result.lines if ln.status == "FAIL"]\n\n\ndef _remote_ref', '            for ln in result.lines if ln.status != "FAIL"]\n\n\ndef _remote_ref'),
    'N159': ('gates/lib/bashpolicy.py', 'BASE_PUSH_WHY = "FAIL hook.bash.base.push: %s; " + _WAY', 'BASE_PUSH_WHY = "FAIL hook.bash.base.push: %s. " + _WAY'),
    # --- push line text, push-source, the gated push (plan :3772-3774; CD3)
    'N97': ('gates/lib/bashpolicy.py', 'PUSH_SOURCE = "FAIL hook.bash.push-source: push another branch from a checkout of it"', 'PUSH_SOURCE = "FAIL hook.bash.push-source: push another branch from a checkout"'),
    'N19': ('gates/lib/bashpolicy.py', '    if source_bad:\n        out.append(PUSH_SOURCE)\n', '    if False:\n        out.append(PUSH_SOURCE)\n'),
    # re-pointed (F-20261213-zv8j, the source tuple is now `own`, built once before the refspec loop): N98 drops the `@` of the
    # attached tuple at its new line, the same mutation as before
    'N98': ('gates/lib/bashpolicy.py', '    own = ("HEAD", "@") if p.branch is None else ("HEAD", "@", p.branch, "refs/heads/" + p.branch)\n', '    own = ("HEAD", "@") if p.branch is None else ("HEAD", p.branch, "refs/heads/" + p.branch)\n'),
    # dropped N99: cut 1 (the `refs/heads/` operand of the condition N98 and N100 already cover)
    # re-pointed (F-20261213-zv8j, the condition now reads `src not in own`): N100 drops `not gone and` at its new text, the same mutation
    # dropped N21: :84.1 and line 100 (call at gates/lib/bashpolicy.py:1276, not a condition or guard)
    # dropped N22: cut 1 (the same hand-picked condition as N21: the old-sha column of the pre-push tuple)
    'N101': ('gates/lib/bashpolicy.py', '    return dst if dst.startswith("refs/") else "refs/heads/" + dst\n', '    return "refs/heads/" + dst\n'),
    'N102': ('gates/lib/bashpolicy.py', '            tuples = [("refs/heads/%s" % p.branch, head, _remote_ref(merge if merge else p.branch))]\n', '            tuples = [("refs/heads/%s" % p.branch, head, _remote_ref(p.branch))]\n'),
    'N103': ('gates/lib/bashpolicy.py', '    if call.expansions and call.expansion_words:   # decision Q9 (a)', '    if False:   # decision Q9 (a)'),
    # --- _reach and the shared compound line (decision Q5 (a)), exact types (Q-RS4-1 (A))
    'N108': ('gates/lib/bashpolicy.py', '    if not (_names_words(text, words) or set(words) & effective_words(text, p.aliases) or _alias_names(text, p, words)):\n        return None, []\n', '    if not (_names_words(text, words) or _alias_names(text, p, words)):\n        return None, []\n'),
    'N109': ('gates/lib/bashpolicy.py', '    if not (_names_words(text, words) or set(words) & effective_words(text, p.aliases) or _alias_names(text, p, words)):\n        return None, []\n', '    if False:\n        return None, []\n'),
    'N110': ('gates/lib/bashpolicy.py', '    if not scan.plain:\n        return None, [_compound(safe_text(scan.reason))]\n', '    if False:\n        return None, [_compound(safe_text(scan.reason))]\n'),
    'N112': ('gates/lib/bashpolicy.py', '        if "git" in toks and any(word in toks for word in words):\n', '        if any(word in toks for word in words):\n'),
    'N114': ('gates/lib/bashpolicy.py', '    shellscan._check_str(text, "text")\n    if type(p) is not Policy:\n        raise TypeError("p must be Policy, not %s" % type(p).__name__)\n', '    shellscan._check_str(text, "text")\n    if not isinstance(p, Policy):\n        raise TypeError("p must be Policy, not %s" % type(p).__name__)\n'),
    'N115': ('gates/lib/bashpolicy.py', '    if p.base == "":\n        raise TypeError("Policy.base must be a non-empty str")\n', '    if False:\n        raise TypeError("Policy.base must be a non-empty str")\n'),
    'N116': ('gates/lib/bashpolicy.py', '    return ["FAIL hook.bash.config: %s; no %s runs until the config loads; fix the config file, or %s"\n            % (safe_text(p.cfg_error), what, _BANG)] if p.cfg_error is not None else []\n', '    return []\n'),
    # --- base_refusals (plan :3775-3777; Q-B3plan-3 (a), Q10 (a))
    'N26': ('gates/lib/bashpolicy.py', '(call.sub == "merge" and args == ["--ff-only", "%s/%s" % (remote, p.base)])', '(call.sub == "merge" and args[:1] == ["--ff-only"])'),
    # dropped N27: :84.1 and line 100 (call at gates/lib/bashpolicy.py:1319, not a condition or guard)
    'N28': ('gates/lib/bashpolicy.py', '    if call.expansion_words or call.sub not in ("pull", "merge") or not args or args[0] != "--ff-only":\n', '    if call.sub not in ("pull", "merge") or not args or args[0] != "--ff-only":\n'),
    'N117': ('gates/lib/bashpolicy.py', '    if call.sub != "commit" and p.cfg_error is not None:\n', '    if p.cfg_error is not None:\n'),
    'N119': ('gates/lib/bashpolicy.py', '    if not _on_base(p):\n        return []\n', '    if _on_base(p):\n        return []\n'),
    'N120': ('gates/lib/bashpolicy.py', '    except GateError as e:\n        return ["FAIL hook.bash.base.checked-out: %s; %s" % (safe_text(e), _WAY)]\n', '    except GateError:\n        return []\n'),
    # dropped N121: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # --- base_update_refusals (plan :3786; decisions Q11 (b), GP4, GP5)
    'N29': ('gates/lib/bashpolicy.py', '        if not is_git_write("branch", args):\n            return False\n', '        if False:\n            return False\n'),
    # dropped N122: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped N123: cut 1 (the `refs/heads/` operand of the condition N122 covers)
    'N30': ('gates/lib/bashpolicy.py', '        letter = "B" if sub == "checkout" else "C"\n', '        letter = "b" if sub == "checkout" else "C"\n'),
    'N31': ('gates/lib/bashpolicy.py', '        letter = "B" if sub == "checkout" else "C"\n', '        letter = "B" if sub == "checkout" else "c"\n'),
    'N126': ('gates/lib/bashpolicy.py', '                create = sub == "switch" and name[:6] == "force-" and "force-create".startswith(name)', '                create = sub == "switch" and name[:6] == "force-"'),
    'N32': ('gates/lib/bashpolicy.py', '        if any(_names_base(w, base) or _long_option(w, "--stdin") for w in args):\n            return True\n', '        if any(_long_option(w, "--stdin") for w in args):\n            return True\n'),
    'N127': ('gates/lib/bashpolicy.py', '    if sub == "symbolic-ref":\n        return any(_names_base(w, base) for w in args)\n', '    if False:\n        return any(_names_base(w, base) for w in args)\n'),
    'N128': ('gates/lib/bashpolicy.py', '    if sub == "rebase":\n        return (any(_names_base(w, base) for w in words)', '    if False:\n        return (any(_names_base(w, base) for w in words)'),
    'N33': ('gates/lib/bashpolicy.py', '            if ":" in w and (_is_base(dst, base) or "*" in dst):\n', '            if ":" in w and _is_base(dst, base):\n'),
    'N129': ('gates/lib/bashpolicy.py', '            if ":" in w and (_is_base(dst, base) or "*" in dst):\n', '            if ":" in w and (dst == base or "*" in dst):\n'),
    'N130': ('gates/lib/bashpolicy.py', '    if sub in ("fetch", "pull"):\n', '    if sub == "fetch":\n'),
    # dropped N131: cut 1/2 (the `-B` operand of the condition N132's option letters share)
    # dropped N132: cut 1 (the attached-value form of the condition N131 shared; N124/N30/N31 cover the letters)
    # dropped N133: cut 1 (the config line of the base-update list: the same refusal as N104, N117 and N116's message)
    'N134': ('gates/lib/bashpolicy.py', '"FAIL hook.bash.base.update: %s is protected; do not move it locally, merge a pull request"', '"FAIL hook.bash.base.update: %s is protected; do not move it locally, merge a pull-request"'),
    # --- UF-A (the index line names the write)
    # dropped N138: one id per distinct message string (the text "refused for a git push" is mutated by N158)
    # --- pre_bash wiring (N72: one per list; the target and the gates)
    # dropped N72a: cut 5 (the whole `_list_lines` call absent is the part 1a red-on-parent run RUN 2 of 3b.3-part1a.txt: 780 tests fail)
    # re-pointed N72b-d (the return line is now two lines: it also adds `ref_refusals`); N72e is new: drops the ref list
    'N72b': ('gates/hooks/pre_bash.py', '    return (push_refusals(command, p, run) + base_refusals(command, p) + base_update_refusals(command, p)\n            + ref_refusals(command, p))\n', '    return (base_refusals(command, p) + base_update_refusals(command, p)\n            + ref_refusals(command, p))\n'),
    'N72d': ('gates/hooks/pre_bash.py', '    return (push_refusals(command, p, run) + base_refusals(command, p) + base_update_refusals(command, p)\n            + ref_refusals(command, p))\n', '    return (push_refusals(command, p, run) + base_refusals(command, p)\n            + ref_refusals(command, p))\n'),
    'N72e': ('gates/hooks/pre_bash.py', '    return (push_refusals(command, p, run) + base_refusals(command, p) + base_update_refusals(command, p)\n            + ref_refusals(command, p))\n', '    return push_refusals(command, p, run) + base_refusals(command, p) + base_update_refusals(command, p)\n'),
    'N140': ('gates/hooks/pre_bash.py', '        if is_git_write(call.sub, call.args):\n            return []\n        root = _named_top(', '        root = _named_top('),
    'N16': ('gates/hooks/pre_bash.py', '        root = _named_top(ctx, call.argv_C if call.argv_C is not None else scan.cd) or ctx.root\n', '        root = ctx.root\n'),
    'N141': ('gates/hooks/pre_bash.py', '    run = _run_push_gates(ctx) if not earlier else (lambda _root, _updates: Result("hook.bash.gates", []))\n', '    run = _run_push_gates(ctx)\n'),
    'N17': ('gates/hooks/pre_bash.py', 'ln.status == "FAIL" and ln.id == "githooks.pre-push" for ln in status.lines)\n        except GateError:\n            healthy = False\n        if healthy:\n            return Result("hook.bash.gates", [])\n        return githooks.pre_push_result', 'ln.status == "FAIL" and ln.id == "githooks.pre-commit" for ln in status.lines)\n        except GateError:\n            healthy = False\n        if healthy:\n            return Result("hook.bash.gates", [])\n        return githooks.pre_push_result'),
    'N142': ('gates/hooks/pre_bash.py', '            healthy = not any(ln.status == "FAIL" and ln.id == "githooks.pre-push" for ln in status.lines)\n        except GateError:\n            healthy = False\n        if healthy:\n            return Result("hook.bash.gates", [])\n        return githooks.pre_push_result', '            healthy = not any(ln.status == "FAIL" and ln.id == "githooks.pre-push" for ln in status.lines)\n        except GateError:\n            healthy = True\n        if healthy:\n            return Result("hook.bash.gates", [])\n        return githooks.pre_push_result'),
    # dropped N143: :84.1 and line 100 (a return value `root` -> None, not a condition or guard)
    # dropped N143b: :84.1 and line 100 (a return value `root` -> None, not a condition or guard)
    # dropped N144: :84.1 and line 100 (a return value `root` -> None, not a condition or guard)
    # --- part 1b: the ref list. Text and the words it reads (REF_WORDS, LIST_SUBS), the character classes of a group name
    'N161': ('gates/lib/bashpolicy.py', 'REF_LINE = "FAIL hook.bash.ref: this agent works only on %s; " + _WAY', 'REF_LINE = "FAIL hook.bash.ref: this agent works on %s; " + _WAY'),
    'N162': ('gates/lib/bashpolicy.py', 'and none is recorded; " + _WAY', 'and none recorded; " + _WAY'),
    # N163, N165, N166 re-pointed by narrowing round B (F-20261210-zfmb: the second "symbolic-ref" literal is gone from REF_WORDS), and
    # again by part 1c-A (F-20261210-yvhk: the comment moved above the line; the tuple is followed by the action words, one line reason)
    'N163': ('gates/lib/bashpolicy.py', '("branch", "checkout", "switch", "fetch") + tuple(dict', '("checkout", "switch", "fetch") + tuple(dict'),
    # dropped N164: cut 1 (`checkout` shares its chain branch with `switch`, N165)
    'N166': ('gates/lib/bashpolicy.py', '("branch", "checkout", "switch", "fetch") + tuple(dict', '("branch", "checkout", "switch") + tuple(dict'),
    # dropped N167 (F-20261210-zfmb): equivalent, `symbolic-ref` is a member of GIT_WRITES (bashpolicy.py:28), so REF_WORDS held it twice; the duplicate literal is removed
    'N168': ('gates/lib/bashpolicy.py', 'LIST_SUBS = frozenset(PUSH_WORDS + BASE_WORDS + UPDATE_WORDS + REF_WORDS + ("remote",))', 'LIST_SUBS = frozenset(PUSH_WORDS + BASE_WORDS + UPDATE_WORDS + ("remote",))'),
    'N170': ('gates/lib/bashpolicy.py', '_G_REST = _G_FIRST | frozenset("-")', '_G_REST = _G_FIRST | frozenset("")'),
    # --- _ref_state: a record that cannot be read or has the wrong shape reads as none (fail closed, row ET10)
    'N177': ('gates/lib/bashpolicy.py', '    if type(record) is not tuple or len(record) != 4 or type(record[0]) is not str or type(record[3]) is not str:\n', '    if len(record) != 4 or type(record[0]) is not str or type(record[3]) is not str:\n'),
    'N178': ('gates/lib/bashpolicy.py', '    if type(record) is not tuple or len(record) != 4 or type(record[0]) is not str or type(record[3]) is not str:\n', '    if type(record) is not tuple or type(record[0]) is not str or type(record[3]) is not str:\n'),
    # dropped N179: cut 1 (the exact type of record[0]: the same statement as N177 and N178; ET10 is one row)
    # dropped N180: cut 1 (the exact type of record[3]: the same statement as N177 and N178; ET10 is one row)
    # dropped N181: :84.1 and line 100 (constant at gates/lib/bashpolicy.py:1566, not a condition or guard)
    # --- _plain_words and _fetch_destination (rows RF22, RF31)
    'N182': ('gates/lib/bashpolicy.py', '        elif after or word[:1] != "-" or word == "-":\n            out.append(word)\n', '        elif after or word[:1] != "-":\n            out.append(word)\n'),
    # dropped N184: cut 4 (the `--` word of `_plain_words` is enumerated by RefGrammarTest's generated member tests)
    # dropped N186: :84.1 and line 100 (call at gates/lib/bashpolicy.py:1588, not a condition or guard)
    'N187': ('gates/lib/bashpolicy.py', 'if word.partition(":")[2] != "":', 'if word.partition(":")[2] == "":'),
    # --- _branch_refused: the closed grammar of `git branch` (rows RF13-RF16)
    'N190': ('gates/lib/bashpolicy.py', '            if name in ("--delete", "--move", "--copy"):\n', '            if False:\n'),
    'N191': ('gates/lib/bashpolicy.py', '            if name in ("--delete", "--move", "--copy"):\n', '            if name in ("--delete", "--move"):\n'),
    'N192': ('gates/lib/bashpolicy.py', '            elif name in ("--force", "--track", "--no-track"):\n', '            elif name in ("--force", "--no-track"):\n'),
    # dropped N198: cut 4 (the short letters are enumerated by RefGrammarTest's generated long/short agreement test; N197 is the one id)
    # --- _switch_refused (rows RF9-RF12)
    # --- _less_destination_ok (row RF19, decision Q13 (a))
    # dropped N213: cut 1 (the `upstream` operand of the tuple condition N211 and N214 cover)
    # --- _push_ref_refused (rows RF17-RF20)
    # dropped N224: cut 1 (`--follow-tags`: the same condition as N223, `--tags`)
    # dropped N230: cut 1 (the `@` operand of the destination condition N231/N232 cover)
    # --- _group_branch_ok (rows RF24-RF30; the group-name characters are enumerated by RF27's generated class: one id per condition, cut 4)
    # dropped N234: cut 1 (`len(parts) != 3`: the same RF24 rows as N233 and N235)
    # dropped N237: unreachable (`args[0] != "add"` of `_group_branch_ok` removed: its only caller checks `args[:1] == ["add"]`; review B F5)
    # --- the chain of ref_refusals
    # dropped N250: :84.1 and line 100 (constant at gates/lib/bashpolicy.py:1725, not a condition or guard)
    # dropped N253: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped N256: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped N257: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped N260: cut 1 (`--delete`: the same condition as N259, `-d`)
    'N261': ('gates/lib/bashpolicy.py', '    else:\n        refused = False\n    return [line] if refused else []\n', '    else:\n        refused = True\n    return [line] if refused else []\n'),
    # Ids of the N161..N261 range not written (the number is kept so the operand list stays whole), one reason each:
    # dropped N176, N183 (cut 1: the exact-type and `-` operands of the same statements as N175 and N182);
    # dropped N188, N189, N194, N199, N202 (cut 4: the `-`/`--` words, the `-l` listing flag, the `ft` letters and the force-name
    # slice of `_branch_refused` are enumerated by RefGrammarTest's generated long/short agreement test);
    # dropped N208, N210 (cut 1: the `-` operand and the comparison of N209's condition; N206, N207, N209 are its guard ids);
    # dropped N212, N215, N226, N229 (cut 1/2: `simple` is the default of N211's tuple, `!=` -> `==` of `default != "current"` and
    # `return not deletion` are the same conditions as N213/N214, N225 and N227); `dst if colon else src` -> `dst` (N229) is
    # killed with N231 (a refspec with no colon is its own destination);
    # dropped N236, N238 (cut 1: `len(args) not in (4, 5)` and `args[1] != "-b"` are killed with N237/N239/N240 by the same RF24 rows);
    # dropped N247, N251, N255 (cut 1: the text choice of REF_NONE is N162's; `if away: return [line]` is N248's whole branch;
    # `not` of the worktree rule is N254's).
    # Equivalent mutants, not written: `mode if mode == "delete" else "move"` -> `"move"` (delete and move check the same names),
    # `+` strip of `_fetch_destination` (the destination after the colon is the same), `"branch.%s.merge" % r` -> `% p.branch` in
    # `_less_destination_ok` (equal when the worktree is not away; an away worktree is refused first), `r == ""` clauses.
    # --- fix round 1 (F-20261210-*): ids F1-n and the restored N169, N171, N173, N174, N262 (letters)
    # dropped F1-29: :84.2 (`==` -> `>=` is a non-boundary comparison variant); F1-29b is its boundary variant
    'F1-29b': ('gates/lib/bashpolicy.py', '(on_base and renames and len(words) == 1)', '(on_base and renames and len(words) != 1)'),
    # K tests.test_bashpolicy.Fix1BaseMoversTest (test_u1_generated_class_seeded)
    'N171': ('gates/lib/bashpolicy.py', '_BRANCH_FILTERS = frozenset(("--contains", "--no-contains",', '_BRANCH_FILTERS = frozenset(("--contains",'),
    # dropped (fix round 1): N135 (the operand `call.sub not in UPDATE_WORDS` removed: every subcommand `_update_hit` accepts is in
    # UPDATE_WORDS); N111 (equivalent: a GitCall with a not-git line has `sub is None`, probe in the transcript); N139 (equivalent:
    # `call` is None for a text that is not plain, so `not scan.plain or call is None` equals `call is None`, probe in the transcript)
    # --- fix round 2 (F-20261210-yk69, -c9e9, -imfa, -s3k4, -qdry): ids F2-n. Re-pointed to the new text: B3-N2, N12, N13, N33, N77,
    # N119, N129, F1-20, F1-26. Equivalent, not written: `spec[1:]` of the `+` strip in `_fetch_config_hit` (the destination after
    # the colon is the same), the `GateError` -> False of `_ff_only_pull` (the fetch read of the same call fails with it). The
    # four conditions this comment called equivalent until narrowing round B (delta review 3A F-D) are not, and have ids NB-1 ..
    # NB-5 below: `_ff_only_pull`'s `args[1][:1] == "-"`, the `break` of `_fetch_sources` (and its `sub != "remote"` guard), and the
    # fold of `_on_base`.
    # dropped F2-4: :84.1 and line 100 (call at gates/lib/bashpolicy.py:1330, not a condition or guard)
    # dropped F2-9: :84.2 (`!=` -> `<` is a non-boundary comparison variant); F2-9b is its boundary variant
    # dropped F2-9b: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # K tests.test_bashpolicy.Fix2MoversTest (test_f1_ff_only_pulls_under_rebase_update_refs)
    # re-pointed by narrowing round A: the `update` operand
    # dropped F2-16: :84.1 and line 100 (constant at gates/lib/bashpolicy.py:1389, not a condition or guard)
    # dropped F2-20: :84.1 and line 100 (call at gates/lib/bashpolicy.py:1401, not a condition or guard)
    # re-pointed by narrowing round A (`_options` follows now)
    # dropped F2-31: equivalent: "remote" is in REF_WORDS (through WRITE_ACTIONS), so LIST_SUBS is the same frozenset without the explicit entry (probe, both interpreters: LIST_SUBS == frozenset(PUSH_WORDS + BASE_WORDS + UPDATE_WORDS + REF_WORDS) is True)
    # re-pointed by narrowing round A
    # dropped F2-G1: :84.1 and line 100 (argument at gates/lib/gitinfo.py:544, not a condition or guard)
    # dropped F2-G2: :84.1 and line 100 (constant at gates/lib/gitinfo.py:549, not a condition or guard)
    # --- narrowing round A (F-20261210-jtu6 `remote prune`, -fbra `remote add -f --mirror`, -84kc `fetch.all`): ids NA-n, one per
    # guard operand. The unreadable branch of `fetch.all` is `_may_be_true`'s `except GateError` (F1-27, killed by the fetch.all
    # generated cases too). No ids on calls, constants or arguments: the tuple of `_update_words` (re-pointed F2-32 holds its guard).
    'NA-1': ('gates/lib/bashpolicy.py', '    return args[:args.index("--")] if "--" in args else args\n', '    return args[:args.index("--")] if False else args\n'),
    'NA-2': ('gates/lib/bashpolicy.py', '    return any(w == "-n" or _long_option(w, "--dry-run") for w in opts) and not any(', '    return any(False or _long_option(w, "--dry-run") for w in opts) and not any('),
    'NA-3': ('gates/lib/bashpolicy.py', '    return any(w == "-n" or _long_option(w, "--dry-run") for w in opts) and not any(', '    return any(w == "-n" or False for w in opts) and not any('),
    'NA-10': ('gates/lib/bashpolicy.py', '(words[:1] == ["prune"] and not _prune_dry_run(args))) and', '(True and not _prune_dry_run(args))) and'),
    'NA-11': ('gates/lib/bashpolicy.py', '(words[:1] == ["prune"] and not _prune_dry_run(args))) and', '(words[:1] == ["prune"] and True)) and'),
    'NA-12': ('gates/lib/bashpolicy.py', '        if _may_be_true(p, "fetch.all"):\n', '        if False:\n'),
    # --- narrowing round B (delta review 3A F-D, F-20261211-6kbt): ids NB-n, the guard conditions of fix round 2 that had a false
    # "equivalent, not written" reason or no id. Boundary variants (stream-common line 84.2): the `break` of `_fetch_sources` removed
    # (NB-1), broadened to `remote update` (NB-2), broadened to an unresolved word (NB-3); `args[1][:1] == "-"` of `_ff_only_pull`
    # (NB-4); the ASCII fold of `_on_base` (NB-5, its tests are `NarrowBGuardsTest.test_d3_on_base_folds_ascii_case_only` and the
    # CURRENT_FORMS cases).
    # --- part 1c-A: the gh list (`_gh_named`, `gh_refusals`, its seven lines), the REF_WORDS additions (F-20261210-yvhk) and the hook
    # wiring; every id is killed by tests/test_hook_bash_rules.py (GhListTest, GhHookTest, YvhkHookTest, YvhkLibraryTest), GH-35..37 also
    # by tests/test_bashpolicy.py (`test_rw_ref_words_membership`).
    # GH-1..GH-6: the trigger `_gh_named` (R-GH, each operand and both views)
    'GH-1': ('gates/lib/bashpolicy.py', '        if "gh" in toks and ("api" in toks or', '        if True and ("api" in toks or'),
    'GH-2': ('gates/lib/bashpolicy.py', '("api" in toks or "alias" in toks', '(False or "alias" in toks'),
    'GH-5': ('gates/lib/bashpolicy.py', '{"repo", "sync"} <= toks', '{"repo"} <= toks'),
    # GH-6 re-pointed (hk22-fr F1, x6r7): `_gh_named` now reads the pairs of `_nested_views`; the mutant still drops the quote-removed view (`pair[:1]`) of every text
    # GH-6 re-pointed again (hk22-fc, bdzp): the loop text moved into the `sets` list (the stdin union of every view is added after it, the red-on-parent run covers that condition); the mutant is the same
    'GH-6': ('gates/lib/bashpolicy.py', '    sets = [set(_runs(_fold(view))) for pair in views for view in pair]\n', '    sets = [set(_runs(_fold(view))) for pair in views for view in pair[:1]]\n'),
    # GH-7..GH-12: the not-plain, program and shell refusals of `gh_refusals` (GT1-GT3, GT6)
    'GH-7': ('gates/lib/bashpolicy.py', '    if not _gh_named(text):\n        return []\n', '    if False:\n        return []\n'),
    'GH-8': ('gates/lib/bashpolicy.py', '    if not scan.plain:\n        return [GH_COMPOUND % safe_text(scan.reason)]\n', '    if False:\n        return [GH_COMPOUND % safe_text(scan.reason)]\n'),
    'GH-9': ('gates/lib/bashpolicy.py', '    if argv and _basename(argv[0]) == "env":\n        argv, _operands, refused', '    if argv and _basename(argv[0]) != "env":\n        argv, _operands, refused'),
    'GH-10': ('gates/lib/bashpolicy.py', '    if refused or not argv:\n        return [GH_NOT_GH]\n', '    if not argv:\n        return [GH_NOT_GH]\n'),
    'GH-12': ('gates/lib/bashpolicy.py', '    if _basename(argv[0]) != "gh":\n        return [GH_NOT_GH]\n', '    if _basename(argv[0]) == "gh":\n        return [GH_NOT_GH]\n'),
    # GH-13..GH-18: an option before the subcommand (GT5, decision Q16 (i) (a)), each operand
    'GH-13': ('gates/lib/bashpolicy.py', '    if group[:1] == "-" or (group in ("pr", "repo", "alias") and action[:1] == "-"):', '    if (group in ("pr", "repo", "alias") and action[:1] == "-"):'),
    'GH-14': ('gates/lib/bashpolicy.py', '    if group[:1] == "-" or (group in ("pr", "repo", "alias") and action[:1] == "-"):', '    if group[:1] == "-":'),
    'GH-17': ('gates/lib/bashpolicy.py', 'group in ("pr", "repo", "alias") and action[:1]', 'group in ("pr", "repo") and action[:1]'),
    # GH-20..GH-26: the word pairs of the three rules (`pr merge`, `repo sync`, `alias set|import`), each operand (GH-19, the `api` stub dispatch,
    # is removed by part 1c-B: `gh api` has its own ids GA-1 .. GA-25 below; GH-33, the text of the stub constant, is removed with it)
    'GH-21': ('gates/lib/bashpolicy.py', '    if group == "pr" and action == "merge":\n', '    if action == "merge":\n'),
    'GH-24': ('gates/lib/bashpolicy.py', '    if group == "alias" and action in ("set", "import"):\n', '    if action in ("set", "import"):\n'),
    'GH-25': ('gates/lib/bashpolicy.py', '    if group == "alias" and action in ("set", "import"):\n', '    if group == "alias" and action in ("set",):\n'),
    'GH-26': ('gates/lib/bashpolicy.py', '    if group == "alias" and action in ("set", "import"):\n', '    if group == "alias" and action in ("import",):\n'),
    # GH-27..GH-34: one id per line (the seven texts and the shell reason)
    'GH-27': ('gates/lib/bashpolicy.py', 'GH_COMPOUND = "FAIL hook.bash.compound: gh runs as its own command (%s); "', 'GH_COMPOUND = "FAIL hook.bash.compound: gh runs by itself (%s); "'),
    'GH-28': ('gates/lib/bashpolicy.py', 'GH_NOT_GH = "FAIL hook.bash.not-gh: the program is not gh; "', 'GH_NOT_GH = "FAIL hook.bash.not-gh: the program is not the gh; "'),
    'GH-30': ('gates/lib/bashpolicy.py', 'GH_SYNC = "FAIL hook.bash.gh-sync: gh repo sync can update the base branch on the host; "', 'GH_SYNC = "FAIL hook.bash.gh-sync: gh repo sync can update the base branch; "'),
    'GH-31': ('gates/lib/bashpolicy.py', 'GH_ALIAS = "FAIL hook.bash.gh-alias: gh alias set and gh alias import can hide a pull-request merge; "', 'GH_ALIAS = "FAIL hook.bash.gh-alias: gh alias set can hide a pull-request merge; "'),
    'GH-34': ('gates/lib/bashpolicy.py', '_NOT_GH = "the program is not gh"', '_NOT_GH = "the program is not git"'),
    # GH-35, GH-36: REF_WORDS (F-20261210-yvhk): the two sources of the added words
    # dropped GH-37: non-condition statement (line 100; N167 precedent) (review 4B F4, F-20261212-bgjq: the dedupe changes no verdict)
    # GH-38: the wiring (WH1, WH7)
    # re-pointed by MF-2 (F-20261213-83zn, :76): `_gh_lines` now gets the call's one state-access callable as its third argument
    # part 1c-B, `gh pr merge` (`_merge_args_reason`, `_merge_line`; GM-1..GM-22), every id on a guard condition: GM-1, GM-2 the sha
    # option (repeat, no value), GM-3..GM-5 the sha shape (full match, case, length), GM-6, GM-7 the repeat and the missing value of
    # the other options, GM-8 an unknown option, GM-9..GM-11 the selector (count, empty), GM-12, GM-13 the two required options,
    # GM-14 host mode, GM-15..GM-17 the config error, GM-18..GM-22 the option classes (the `=` form, flags, value options).
    # GH-32 (the stub line's text) is removed: the stub no longer exists.
    'GM-1': ('gates/lib/bashpolicy.py', '            if "sha" in seen:\n                return _MERGE_REQUIRED\n', '            if False:\n                return _MERGE_REQUIRED\n'),
    'GM-2': ('gates/lib/bashpolicy.py', '                if i >= len(args):\n                    return _MERGE_REQUIRED\n', '                if False:\n                    return _MERGE_REQUIRED\n'),
    'GM-5': ('gates/lib/bashpolicy.py', '_SHA40 = re.compile(r"[0-9a-f]{40}")', '_SHA40 = re.compile(r"[0-9a-f]{40,}")'),
    'GM-6': ('gates/lib/bashpolicy.py', '            if name in seen:\n                return _MERGE_OTHER\n', '            if False:\n                return _MERGE_OTHER\n'),
    'GM-7': ('gates/lib/bashpolicy.py', '                if i >= len(args):\n                    return _MERGE_OTHER\n', '                if False:\n                    return _MERGE_OTHER\n'),
    'GM-8': ('gates/lib/bashpolicy.py', '        elif word[:1] == "-":\n            return _MERGE_OTHER\n', '        elif False:\n            return _MERGE_OTHER\n'),
    'GM-9': ('gates/lib/bashpolicy.py', '            if selectors > 1 or word == "":', '            if selectors > 2 or word == "":'),
    'GM-11': ('gates/lib/bashpolicy.py', '            if selectors > 1 or word == "":', '            if word == "":'),
    'GM-13': ('gates/lib/bashpolicy.py', '    if "merge" not in seen or "sha" not in seen:', '    if "merge" not in seen:'),
    'GM-14': ('gates/lib/bashpolicy.py', '    if not allowed:\n        return [GH_MERGE % _MERGE_HOST]\n', '    if False:\n        return [GH_MERGE % _MERGE_HOST]\n'),
    'GM-15': ('gates/lib/bashpolicy.py', '    except GateError as e:\n        return [GH_MERGE % (_MERGE_CONFIG', '    except Exception as e:\n        return [GH_MERGE % (_MERGE_CONFIG'),
    'GM-16': ('gates/lib/bashpolicy.py', 'p.cfg_error if p.cfg is None and p.cfg_error is not None else e', 'p.cfg_error if p.cfg_error is not None else e'),
    'GM-17': ('gates/lib/bashpolicy.py', 'p.cfg_error if p.cfg is None and p.cfg_error is not None else e', 'p.cfg_error if p.cfg is None else e'),
    'GM-18': ('gates/lib/bashpolicy.py', '        if word == "--match-head-commit" or word.startswith(_SHA_EQUALS):', '        if word.startswith(_SHA_EQUALS):'),
    'GM-19': ('gates/lib/bashpolicy.py', '        if word == "--match-head-commit" or word.startswith(_SHA_EQUALS):', '        if word == "--match-head-commit":'),
    'GM-21': ('gates/lib/bashpolicy.py', '        elif word in _MERGE_FLAGS or word in _MERGE_VALUES:', '        elif word in _MERGE_FLAGS:'),
    'GM-22': ('gates/lib/bashpolicy.py', '            if word == "--match-head-commit":\n                if i >= len(args):', '            if True:\n                if i >= len(args):'),
    # fix round 4 group B (generated over the changed lines, line 79; transcript mutations/3b.3-fix4-b.txt): GM-23, GM-24 the two
    # guards of the gm diff without an id (review 4B F3, F-20261212-gavf); GM-25..GM-31 the `cd <dir> &&` form of Q16 (iii) (b)
    # (review 4B F1, F-20261212-ztya): both operands of the cd guard, the target refusal, the outside check, the config error, the
    # directory's mode and the call
    'GM-23': ('gates/lib/bashpolicy.py', '            if word in _MERGE_VALUES:\n', '            if False:\n'),
    'GM-24': ('gates/lib/bashpolicy.py', '    return [GH_MERGE % reason] if reason else []\n', '    return []\n'),
    'GM-26': ('gates/lib/bashpolicy.py', '    if not reason and scan.cd is not None:\n', '    if not reason:\n'),
    'GM-28': ('gates/lib/bashpolicy.py', '    if os.path.commonpath([path, top]) != top:\n', '    if False:\n'),
    'GM-29': ('gates/lib/bashpolicy.py', '        allowed = agent_may_merge(config.load(top))\n    except GateError as e:\n', '        allowed = agent_may_merge(config.load(top))\n    except KeyError as e:\n'),
    # --- part 1c-B, `gh api` (ruling (3b), O6b, Q17 (a), Q18 (a)): guard conditions only; per-operand ids only where the D9 generator does
    # not enumerate the operand (cut 4); the fold, the collapse and the prefix strip are statements, not conditions (line 100)
    # dropped GA-3: one id per condition (:84.4) (review 4C F3: it sat on GA-2's condition, whose segment count D9 enumerates)
    'GA-4': ('gates/lib/bashpolicy.py', '        for _round in range(_API_ROUNDS + 1):\n', '        for _round in range(_API_ROUNDS):\n'),
    'GA-6': ('gates/lib/bashpolicy.py', 'any(ord(ch) < 32 or 127 <= ord(ch) < 160 for ch in path)', 'any(ord(ch) <= 32 or 127 <= ord(ch) < 160 for ch in path)'),
    'GA-8': ('gates/lib/bashpolicy.py', 'any(seg in (".", "..") for seg in path.split("/"))', 'any(seg in ("..",) for seg in path.split("/"))'),
    'GA-9': ('gates/lib/bashpolicy.py', 'any(seg in (".", "..") for seg in path.split("/"))', 'any(seg in (".",) for seg in path.split("/"))'),
    # re-pointed at the merge (hooks 19): the gm side's deeper `if i >= len(args):` lines hold this text
    # dropped GA-17: :84.2 (`!=` -> `<` is a non-boundary comparison variant); GA-17b is its boundary variant
    # K tests.test_hook_bash_rules.GhApiTest (test_ga14_other_options)
    # dropped GA-19: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped GA-21: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped GA-22: :84.2 (`!=` -> `<` is a non-boundary comparison variant); GA-22b is its boundary variant
    # dropped GA-22b: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # K tests.test_hook_bash_rules.GhApiTest (test_ga12_query_source, test_ga13_graphql_beyond_the_query)
    # dropped GA-23: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    'GA-24': ('gates/lib/bashpolicy.py', 'token in ("mutation", "mergepullrequest")', 'token in ("mutation",)'),
    'GA-25': ('gates/lib/bashpolicy.py', '_API_TOKEN = re.compile(r"[A-Za-z0-9_]+")', '_API_TOKEN = re.compile(r"[A-Za-z0-9]+")'),
    # fix round 4 group B (generated over the changed lines, line 79): GA-26..GA-35 the guard conditions of the gh api code without
    # an id (review 4C F3, F-20261212-9ba7; 4B F3's sibling); GA-36..GA-39 with GA-6 and GA-7 both sides of each end of the control
    # ranges [0, 32) and [127, 160) (review 4C F2, F-20261212-34uy). The probe of each (in memory, 370 gh texts of the two test
    # modules plus four scratch repositories, both interpreters) is in the transcript.
    # equivalent GA-26: `if reason is not None` for `if reason` (_api_reason returns None or a non-empty fixed text; probe: 0 of 370 texts change)
    # equivalent GA-33: `if True` for the first loop's `word[:1] != "-"` (an option word starts with `-`, so its path is never six segments from `repos`; probe: 0 of 370)
    'GA-26': ('gates/lib/bashpolicy.py', '        return [GH_API % reason] if reason else []\n', '        return []\n'),
    'GA-27': ('gates/lib/bashpolicy.py', '            if "=" in word:\n', '            if False:\n'),
    'GA-28': ('gates/lib/bashpolicy.py', '        elif len(word) > 2:\n', '        elif len(word) > 3:\n'),
    'GA-29': ('gates/lib/bashpolicy.py', '        if name == "--input":\n', '        if False:\n'),
    'GA-30': ('gates/lib/bashpolicy.py', '    if reason is not None:\n        return reason\n    if path', '    if False:\n        return reason\n    if path'),
    'GA-31': ('gates/lib/bashpolicy.py', '    if path == "":\n', '    if False:\n'),
    'GA-32': ('gates/lib/bashpolicy.py', '        if key == "query":\n', '        if False:\n'),
    'GA-33': ('gates/lib/bashpolicy.py', '        if word[:1] != "-":\n            path, reason = _api_path(word)\n', '        if False:\n            path, reason = _api_path(word)\n'),
    'GA-38': ('gates/lib/bashpolicy.py', 'any(ord(ch) < 32 or 127 <= ord(ch) < 160 for ch in path)', 'any(ord(ch) < 32 or 127 <= ord(ch) < 159 for ch in path)'),
    'GA-39': ('gates/lib/bashpolicy.py', 'any(ord(ch) < 32 or 127 <= ord(ch) < 160 for ch in path)', 'any(ord(ch) < 32 or 127 <= ord(ch) < 161 for ch in path)'),
    # fix round 5 (F-20261212-7hkt, hk21/sur): one id per new except clause (a lone-surrogate -C or cd word gets the no-top-level refusal)
    'LS-1': ('gates/hooks/pre_bash.py', '    except (GateError, UnicodeEncodeError):   # row LS4: realpath raises on a lone', '    except GateError:   # row LS4: realpath raises on a lone'),
    'LS-2': ('gates/lib/bashpolicy.py', '    except (GateError, UnicodeEncodeError):   # row LS4: the same refusal', '    except GateError:   # row LS4: the same refusal'),
}

KILL = {
    'N4': ('tests.test_bashpolicy',), 'N78': ('tests.test_bashpolicy',),
    'N79': ('tests.test_bashpolicy',),
    'N5': ('tests.test_bashpolicy',), 'N6': ('tests.test_bashpolicy',), 'N7': ('tests.test_bashpolicy',),
    'N8': ('tests.test_bashpolicy',),
    'N12': ('tests.test_bashpolicy',), 'N13': ('tests.test_bashpolicy',), 'N14': ('tests.test_bashpolicy',),
    'N89': ('tests.test_bashpolicy',), 'N90': ('tests.test_bashpolicy',),
    'N91': ('tests.test_bashpolicy',), 'N92': ('tests.test_bashpolicy',), 'N93': ('tests.test_bashpolicy',),
    'N95': ('tests.test_bashpolicy',),
    'N97': ('tests.test_bashpolicy',), 'N19': ('tests.test_bashpolicy',),
    'N98': ('tests.test_bashpolicy',),
    'N101': ('tests.test_bashpolicy',), 'N102': ('tests.test_bashpolicy',), 'N103': ('tests.test_bashpolicy',),
    'N108': ('tests.test_bashpolicy',), 'N109': ('tests.test_bashpolicy',), 'N110': ('tests.test_bashpolicy',),
    'N112': ('tests.test_bashpolicy',),
    'N114': ('tests.test_bashpolicy',), 'N115': ('tests.test_bashpolicy',), 'N116': ('tests.test_bashpolicy',),
    'N26': ('tests.test_bashpolicy',),
    'N28': ('tests.test_bashpolicy',), 'N117': ('tests.test_bashpolicy',),
    'N119': ('tests.test_bashpolicy',), 'N120': ('tests.test_bashpolicy',),
    'N29': ('tests.test_bashpolicy',),
    'N30': ('tests.test_bashpolicy',), 'N31': ('tests.test_bashpolicy',),
    'N126': ('tests.test_bashpolicy',), 'N32': ('tests.test_bashpolicy',),
    'N127': ('tests.test_bashpolicy',), 'N128': ('tests.test_bashpolicy',), 'N33': ('tests.test_bashpolicy',),
    'N129': ('tests.test_bashpolicy',), 'N130': ('tests.test_bashpolicy',),
    'N134': ('tests.test_bashpolicy',),
    'N72b': ('tests.test_hook_bash_rules',),
    'N72d': ('tests.test_hook_bash_rules',), 'N72e': ('tests.test_hook_bash_rules',), 'N140': ('tests.test_hook_bash_rules',),
    'N16': ('tests.test_hook_bash_rules',), 'N141': ('tests.test_hook_bash_rules',), 'N17': ('tests.test_hook_bash_rules',),
    'N142': ('tests.test_hook_bash_rules',),
    # part 1a continuation: killed by tests.test_bashpolicy Rows3b3Test (test_bypass_words_add_nothing_here,
    # test_deletion_without_a_ref) and PushRefspecLessTest.test_updates_of_a_refspec_less_push (N147)
    'N147': ('tests.test_bashpolicy',),
    'N148': ('tests.test_bashpolicy',), 'N149': ('tests.test_bashpolicy',), 'N150': ('tests.test_bashpolicy',),
    'N151': ('tests.test_bashpolicy',),
    'N153': ('tests.test_bashpolicy',),
    'N158': ('tests.test_hook_bash_rules',), 'N159': ('tests.test_bashpolicy',), 'N160': ('tests.test_bashpolicy',),
    # part 1b: killed by tests.test_bashpolicy RefWritesTest, RefSwitchBranchTest, RefPushTest, RefWorktreeTest,
    # RefNamesAndVersionsTest, RefGrammarTest, RefTargetFormsTest, RefExactTypesTest (N168: the hook, RefHookTest; the list
    # itself is never reached for a `git tag` unless the sub is in LIST_SUBS)
    'N161': ('tests.test_bashpolicy',), 'N162': ('tests.test_bashpolicy',), 'N163': ('tests.test_bashpolicy',),
    'N166': ('tests.test_bashpolicy',),
    'N168': ('tests.test_hook_bash_rules',), 'N170': ('tests.test_bashpolicy',),
    'N177': ('tests.test_bashpolicy',),
    'N178': ('tests.test_bashpolicy',),
    'N182': ('tests.test_bashpolicy',),
    'N187': ('tests.test_bashpolicy',),
    'N190': ('tests.test_bashpolicy',), 'N191': ('tests.test_bashpolicy',), 'N192': ('tests.test_bashpolicy',),
    'N261': ('tests.test_bashpolicy',),
    'F1-29b': ('tests.test_bashpolicy',),
    'N171': ('tests.test_bashpolicy',),
    'NA-1': ('tests.test_bashpolicy',), 'NA-2': ('tests.test_bashpolicy',), 'NA-3': ('tests.test_bashpolicy',),
    'NA-10': ('tests.test_bashpolicy',), 'NA-11': ('tests.test_bashpolicy',), 'NA-12': ('tests.test_bashpolicy',),
    # part 1c-A
    'GH-1': ('tests.test_hook_bash_rules',), 'GH-2': ('tests.test_hook_bash_rules',),
    'GH-5': ('tests.test_hook_bash_rules',), 'GH-6': ('tests.test_hook_bash_rules',),
    'GH-7': ('tests.test_hook_bash_rules',), 'GH-8': ('tests.test_hook_bash_rules',), 'GH-9': ('tests.test_hook_bash_rules',),
    'GH-10': ('tests.test_hook_bash_rules',), 'GH-12': ('tests.test_hook_bash_rules',),
    'GH-13': ('tests.test_hook_bash_rules',), 'GH-14': ('tests.test_hook_bash_rules',),
    'GH-17': ('tests.test_hook_bash_rules',),
    'GH-21': ('tests.test_hook_bash_rules',),
    'GH-24': ('tests.test_hook_bash_rules',),
    'GH-25': ('tests.test_hook_bash_rules',), 'GH-26': ('tests.test_hook_bash_rules',), 'GH-27': ('tests.test_hook_bash_rules',),
    'GH-28': ('tests.test_hook_bash_rules',), 'GH-30': ('tests.test_hook_bash_rules',),
    'GH-31': ('tests.test_hook_bash_rules',),
    'GH-34': ('tests.test_hook_bash_rules',),
    # part 1c-B: the `gh pr merge` ids are killed by GhMergeListTest and GhMergeHookTest in tests/test_hook_bash_rules.py
    'GM-1': ('tests.test_hook_bash_rules',), 'GM-2': ('tests.test_hook_bash_rules',),
    'GM-5': ('tests.test_hook_bash_rules',), 'GM-6': ('tests.test_hook_bash_rules',),
    'GM-7': ('tests.test_hook_bash_rules',), 'GM-8': ('tests.test_hook_bash_rules',), 'GM-9': ('tests.test_hook_bash_rules',),
    'GM-11': ('tests.test_hook_bash_rules',),
    'GM-13': ('tests.test_hook_bash_rules',), 'GM-14': ('tests.test_hook_bash_rules',), 'GM-15': ('tests.test_hook_bash_rules',),
    'GM-16': ('tests.test_hook_bash_rules',), 'GM-17': ('tests.test_hook_bash_rules',), 'GM-18': ('tests.test_hook_bash_rules',),
    'GM-19': ('tests.test_hook_bash_rules',), 'GM-21': ('tests.test_hook_bash_rules',),
    'GM-22': ('tests.test_hook_bash_rules',),
    # fix round 4 group B: GhMergeHookTest (GM-23), GhListTest test_gt4 and GhMergeCdHookTest (GM-24..GM-31)
    'GM-23': ('tests.test_hook_bash_rules',), 'GM-24': ('tests.test_hook_bash_rules',),
    'GM-26': ('tests.test_hook_bash_rules',), 'GM-28': ('tests.test_hook_bash_rules',),
    'GM-29': ('tests.test_hook_bash_rules',),
    # part 1c-B, `gh api`
    'GA-4': ('tests.test_hook_bash_rules',), 'GA-6': ('tests.test_hook_bash_rules',),
    'GA-8': ('tests.test_hook_bash_rules',), 'GA-9': ('tests.test_hook_bash_rules',),
    'GA-24': ('tests.test_hook_bash_rules',),
    'GA-25': ('tests.test_hook_bash_rules',),
    'GA-26': ('tests.test_hook_bash_rules',), 'GA-27': ('tests.test_hook_bash_rules',), 'GA-28': ('tests.test_hook_bash_rules',),
    'GA-29': ('tests.test_hook_bash_rules',), 'GA-30': ('tests.test_hook_bash_rules',), 'GA-31': ('tests.test_hook_bash_rules',),
    'GA-32': ('tests.test_hook_bash_rules',), 'GA-33': ('tests.test_hook_bash_rules',),
    'GA-38': ('tests.test_hook_bash_rules',), 'GA-39': ('tests.test_hook_bash_rules',),
    'LS-1': ('tests.test_hook_bash_rules',), 'LS-2': ('tests.test_bashpolicy',),
}

# The ids that sit on a guard condition (a refusal, permission, path or safety check; stream-common line 92). The others
# are message strings and values handed on (22 ids, plus F1-2, F1-6 and F1-8 of fix round 1): N101, N102, N113, N116, N134, N137, N141, N143, N143b, N144, N147, N148, N151, N158, N159, N161, N162, N181, N20, N21, N96, N97.
GUARD = (
    'N4', 'N78', 'N79', 'N5', 'N6', 'N7', 'N8',
    'N12', 'N13', 'N14', 'N89', 'N90', 'N91', 'N92', 'N93', 'N95', 'N149',
    'N150', 'N153', 'N160', 'N19', 'N98', 'N103', 'N108', 'N109', 'N110',
    'N112', 'N114', 'N115', 'N26',
    'N28', 'N117', 'N119', 'N120', 'N29', 'N30', 'N31', 'N126', 'N32', 'N127',
    'N128', 'N33', 'N129', 'N130', 'N72b', 'N72d', 'N72e', 'N140', 'N16', 'N17',
    'N142', 'N163', 'N166', 'N168', 'N170', 'N177', 'N178', 'N182', 'N187',
    'N190', 'N191', 'N192',
    'N261',
    'F1-29b',
    'NA-1', 'NA-2', 'NA-3', 'NA-10', 'NA-11', 'NA-12',
    'N171',
    # part 1c-A: every GH id but the seven message ids and the shell reason (GH-27 .. GH-34)
    'GH-1', 'GH-2', 'GH-5', 'GH-6', 'GH-7', 'GH-8', 'GH-9', 'GH-10', 'GH-12', 'GH-13', 'GH-14',
    'GH-17', 'GH-21', 'GH-24', 'GH-25', 'GH-26',
    # part 1c-B, `gh pr merge`: every GM id is on a guard condition (GM-23..GM-31: fix round 4 group B)
    'GM-1', 'GM-2', 'GM-5', 'GM-6', 'GM-7', 'GM-8', 'GM-9', 'GM-11', 'GM-13', 'GM-14', 'GM-15',
    'GM-16', 'GM-17', 'GM-18', 'GM-19', 'GM-21', 'GM-22', 'GM-23', 'GM-24', 'GM-26', 'GM-28', 'GM-29',
    # part 1c-B: every GA id sits on a guard condition (GA-26..GA-39: fix round 4 group B)
    'GA-26', 'GA-27', 'GA-28', 'GA-29', 'GA-30', 'GA-31', 'GA-32', 'GA-33', 'GA-38', 'GA-39',
    'GA-4', 'GA-6', 'GA-8', 'GA-9', 'GA-24', 'GA-25',
    # fix round 5 (F-20261212-7hkt): both except clauses are refusal conditions
    'LS-1', 'LS-2',
)
# dropped B3-N1: proven 7717261c, owner 3b / V2-64
# dropped F1-11: proven 7717261c, owner 3b / V2-64
# dropped F1-12: proven 7717261c, owner 3b / V2-64
# dropped F1-13: proven 7717261c, owner 3b / V2-64
# dropped F1-14: proven 7717261c, owner 3b / V2-64
# dropped F1-16: proven 7717261c, owner 3b / V2-64
# dropped F1-17: proven 7717261c, owner 3b / V2-64
# dropped F1-18: proven 7717261c, owner 3b / V2-64
# dropped F1-19: proven 7717261c, owner 3b / V2-64
# dropped F1-2: proven 7717261c, owner 3b / V2-64
# dropped F1-20: proven 7717261c, owner 3b / V2-64
# dropped F1-21: proven 7717261c, owner 3b / V2-64
# dropped F1-22: proven 7717261c, owner 3b / V2-64
# dropped F1-23: proven 7717261c, owner 3b / V2-64
# dropped F1-24: proven 7717261c, owner 3b / V2-64
# dropped F1-25: proven 7717261c, owner 3b / V2-64
# dropped F1-26: proven 7717261c, owner 3b / V2-64
# dropped F1-27: proven 7717261c, owner 3b / V2-64
# dropped F1-30: proven 7717261c, owner 3b / V2-64
# dropped F1-31: proven 7717261c, owner 3b / V2-64
# dropped F1-32: proven 7717261c, owner 3b / V2-64
# dropped F1-4: proven 7717261c, owner 3b / V2-64
# dropped F1-6: proven 7717261c, owner 3b / V2-64
# dropped F1-7: proven 7717261c, owner 3b / V2-64
# dropped F1-9: proven 7717261c, owner 3b / V2-64
# dropped F2-1: proven 7717261c, owner 3b / V2-64
# dropped F2-10: proven 7717261c, owner 3b / V2-64
# dropped F2-11: proven 7717261c, owner 3b / V2-64
# dropped F2-12: proven 7717261c, owner 3b / V2-64
# dropped F2-13: proven 7717261c, owner 3b / V2-64
# dropped F2-14: proven 7717261c, owner 3b / V2-64
# dropped F2-15: proven 7717261c, owner 3b / V2-64
# dropped F2-17: proven 7717261c, owner 3b / V2-64
# dropped F2-19: proven 7717261c, owner 3b / V2-64
# dropped F2-21: proven 7717261c, owner 3b / V2-64
# dropped F2-23: proven 7717261c, owner 3b / V2-64
# dropped F2-25: proven 7717261c, owner 3b / V2-64
# dropped F2-26: proven 7717261c, owner 3b / V2-64
# dropped F2-27: proven 7717261c, owner 3b / V2-64
# dropped F2-28: proven 7717261c, owner 3b / V2-64
# dropped F2-29: proven 7717261c, owner 3b / V2-64
# dropped F2-30: proven 7717261c, owner 3b / V2-64
# dropped F2-32: proven 7717261c, owner 3b / V2-64
# dropped F2-33: proven 7717261c, owner 3b / V2-64
# dropped F2-6: proven 7717261c, owner 3b / V2-64
# dropped F2-G3: proven 7717261c, owner 3b / V2-64
# dropped GA-10: proven 7717261c, owner 3b / V2-64
# dropped GA-12: proven 7717261c, owner 3b / V2-64
# dropped GA-13: proven 7717261c, owner 3b / V2-64
# dropped GA-15: proven 7717261c, owner 3b / V2-64
# dropped N193: proven 7717261c, owner 3b / V2-64
# dropped N196: proven 7717261c, owner 3b / V2-64
# dropped N20: proven 7717261c, owner 3b / V2-64
# dropped N200: proven 7717261c, owner 3b / V2-64
# dropped N203: proven 7717261c, owner 3b / V2-64
# dropped N204: proven 7717261c, owner 3b / V2-64
# dropped N205: proven 7717261c, owner 3b / V2-64
# dropped N214: proven 7717261c, owner 3b / V2-64
# dropped N216: proven 7717261c, owner 3b / V2-64
# dropped N217: proven 7717261c, owner 3b / V2-64
# dropped N218: proven 7717261c, owner 3b / V2-64
# dropped N219: proven 7717261c, owner 3b / V2-64
# dropped N223: proven 7717261c, owner 3b / V2-64
# dropped N225: proven 7717261c, owner 3b / V2-64
# dropped N228: proven 7717261c, owner 3b / V2-64
# dropped N232: proven 7717261c, owner 3b / V2-64
# dropped N235: proven 7717261c, owner 3b / V2-64
# dropped N239: proven 7717261c, owner 3b / V2-64
# dropped N23a: proven 7717261c, owner 3b / V2-64
# dropped N23b: proven 7717261c, owner 3b / V2-64
# dropped N23c: proven 7717261c, owner 3b / V2-64
# dropped N23d: proven 7717261c, owner 3b / V2-64
# dropped N23e: proven 7717261c, owner 3b / V2-64
# dropped N23g: proven 7717261c, owner 3b / V2-64
# dropped N23h: proven 7717261c, owner 3b / V2-64
# dropped N24: proven 7717261c, owner 3b / V2-64
# dropped N241: proven 7717261c, owner 3b / V2-64
# dropped N243: proven 7717261c, owner 3b / V2-64
# dropped N244: proven 7717261c, owner 3b / V2-64
# dropped N245: proven 7717261c, owner 3b / V2-64
# dropped N248: proven 7717261c, owner 3b / V2-64
# dropped N249: proven 7717261c, owner 3b / V2-64
# dropped NA-7: proven 7717261c, owner 3b / V2-64
# dropped NA-8: proven 7717261c, owner 3b / V2-64
# dropped NA-9: proven 7717261c, owner 3b / V2-64
# dropped NB-3: proven 7717261c, owner 3b / V2-64
# dropped: proven f769e1f18a8675a44ec06410095f8594b7bf1f2d tests=tests.test_bashpolicy.Fix2MoversTest.test_u1_ascii_case_aliases_generated,tests.test_bashpolicy.PushRefspecsTest.test_base_options_and_on_the_base,tests.test_bashpolicy.PushRefspecsTest.test_updates_shape,tests.test_bashpolicy.Rows3b3Test.test_unusual_names
# dropped: proven f769e1f18a8675a44ec06410095f8594b7bf1f2d tests=tests.test_bashpolicy.Fix1PushTest.test_f3_detached_head_names_only_head_and_at,tests.test_bashpolicy.PushRefspecsTest.test_refused_forms
# dropped: proven f769e1f18a8675a44ec06410095f8594b7bf1f2d tests=tests.test_bashpolicy.Fix1ExactTypesTest.test_et5_empty_branch_one_test_per_list
# dropped: proven f769e1f18a8675a44ec06410095f8594b7bf1f2d tests=tests.test_bashpolicy.Fix1RefTest.test_et10_six_wrong_shapes_of_state_access
# dropped: proven f769e1f18a8675a44ec06410095f8594b7bf1f2d tests=tests.test_bashpolicy.Fix1BaseMoversTest.test_u1_generated_class_seeded
# dropped: proven f769e1f18a8675a44ec06410095f8594b7bf1f2d tests=tests.test_bashpolicy.Fix1BaseMoversTest.test_u1_rebase_update_refs_config,tests.test_bashpolicy.NarrowAMoversTest.test_fa_fetch_all_members
# dropped: proven f769e1f18a8675a44ec06410095f8594b7bf1f2d tests=tests.test_bashpolicy.Fix1ExactTypesTest.test_c2_push_run_gates_callable_staticmethod_subclass
# dropped: proven f769e1f18a8675a44ec06410095f8594b7bf1f2d tests=tests.test_bashpolicy.Fix1PushTest.test_rs_remote_slot_colons_generated
# dropped: proven f769e1f18a8675a44ec06410095f8594b7bf1f2d tests=tests.test_bashpolicy.Fix1ReadOnceTest.test_w5_four_lists_read_each_key_once
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_bashpolicy.Fix2MoversTest.test_f2_generated_fetch_refspecs,tests.test_bashpolicy.Fix2MoversTest.test_v1_runtime_rows,tests.test_bashpolicy.NarrowAMoversTest.test_fa_generated_fetch_all_and_prune
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_bashpolicy.Fix2MoversTest.test_f2_destinations_and_other_remote_subcommands
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_bashpolicy.Fix1BaseMoversTest.test_f2_5_filter_branch_heads_prefix_ref_folds_ascii_case
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_bashpolicy.Fix2MoversTest.test_f1_ff_only_pulls_under_rebase_update_refs
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_hook_bash_rules.GhApiGeneratedTest.test_d9_endpoint_name_comparison,tests.test_hook_bash_rules.GhApiHookTest.test_wh_cc1_cc6_control_range_ends_and_v2,tests.test_hook_bash_rules.GhApiHookTest.test_wh_merge_endpoint_exit_2_for_every_actor,tests.test_hook_bash_rules.GhApiHookTest.test_wh_refused_writes_and_mutations,tests.test_hook_bash_rules.GhApiTest.test_actor_independent,tests.test_hook_bash_rules.GhApiTest.test_ga10_graphql_mutation_token,tests.test_hook_bash_rules.GhApiTest.test_ga11_merge_pull_request_token,tests.test_hook_bash_rules.GhApiTest.test_ga12_query_source
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_hook_bash_rules.GhApiTest.test_ga14_other_options
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_hook_bash_rules.GhApiTest.test_ga2_write_methods
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_hook_bash_rules.GhApiTest.test_ga13_graphql_beyond_the_query
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_hook_bash_rules.GhApiGeneratedTest.test_d9_endpoint_name_comparison,tests.test_hook_bash_rules.GhApiHookTest.test_wh_cc1_cc6_control_range_ends_and_v2,tests.test_hook_bash_rules.GhApiHookTest.test_wh_passing_reads_print_no_line,tests.test_hook_bash_rules.GhApiHookTest.test_wh_refused_writes_and_mutations,tests.test_hook_bash_rules.GhApiTest.test_actor_independent,tests.test_hook_bash_rules.GhApiTest.test_ga10_graphql_mutation_token,tests.test_hook_bash_rules.GhApiTest.test_ga11_merge_pull_request_token,tests.test_hook_bash_rules.GhApiTest.test_ga12_query_source
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_hook_bash_rules.GhApiGeneratedTest.test_d9_endpoint_name_comparison,tests.test_hook_bash_rules.GhApiHookTest.test_wh_cc1_cc6_control_range_ends_and_v2,tests.test_hook_bash_rules.GhApiHookTest.test_wh_passing_reads_print_no_line,tests.test_hook_bash_rules.GhApiHookTest.test_wh_refused_writes_and_mutations,tests.test_hook_bash_rules.GhApiTest.test_actor_independent,tests.test_hook_bash_rules.GhApiTest.test_ga10_graphql_mutation_token,tests.test_hook_bash_rules.GhApiTest.test_ga11_merge_pull_request_token,tests.test_hook_bash_rules.GhApiTest.test_ga12_query_source
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_hook_bash_rules.GhApiGeneratedTest.test_d9_endpoint_name_comparison,tests.test_hook_bash_rules.GhApiHookTest.test_wh_cc1_cc6_control_range_ends_and_v2,tests.test_hook_bash_rules.GhApiHookTest.test_wh_merge_endpoint_exit_2_for_every_actor,tests.test_hook_bash_rules.GhApiTest.test_actor_independent,tests.test_hook_bash_rules.GhApiTest.test_ga16_line_text,tests.test_hook_bash_rules.GhApiTest.test_ga4_merge_endpoint_every_spelling_every_method,tests.test_hook_bash_rules.GhApiTest.test_ga5_unquoted_question_mark_is_not_plain,tests.test_hook_bash_rules.GhApiTest.test_ga6_normalisation
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_hook_bash_rules.GhApiTest.test_ga12_query_source,tests.test_hook_bash_rules.GhApiTest.test_ga16_line_text
# dropped: proven 4b1fadb584a52d43d680b1f8ac8ee392f9d32ebb tests=tests.test_hook_bash_rules.GhApiGeneratedTest.test_d9_endpoint_name_comparison,tests.test_hook_bash_rules.GhApiHookTest.test_wh_passing_reads_print_no_line,tests.test_hook_bash_rules.GhApiHookTest.test_wh_refused_writes_and_mutations,tests.test_hook_bash_rules.GhApiTest.test_ga10_graphql_mutation_token,tests.test_hook_bash_rules.GhApiTest.test_ga11_merge_pull_request_token,tests.test_hook_bash_rules.GhApiTest.test_ga12_query_source,tests.test_hook_bash_rules.GhApiTest.test_ga13_graphql_beyond_the_query,tests.test_hook_bash_rules.GhApiTest.test_ga14_other_options
# dropped: proven 4b1fadb584a52d43d680b1f8ac8ee392f9d32ebb tests=tests.test_hook_bash_rules.GhApiGeneratedTest.test_d9_endpoint_name_comparison,tests.test_hook_bash_rules.GhApiHookTest.test_wh_cc1_cc6_control_range_ends_and_v2,tests.test_hook_bash_rules.GhApiHookTest.test_wh_merge_endpoint_exit_2_for_every_actor,tests.test_hook_bash_rules.GhApiHookTest.test_wh_passing_reads_print_no_line,tests.test_hook_bash_rules.GhApiHookTest.test_wh_refused_writes_and_mutations,tests.test_hook_bash_rules.GhApiTest.test_actor_independent,tests.test_hook_bash_rules.GhApiTest.test_ga10_graphql_mutation_token,tests.test_hook_bash_rules.GhApiTest.test_ga11_merge_pull_request_token
# dropped: proven 4b1fadb584a52d43d680b1f8ac8ee392f9d32ebb tests=tests.test_hook_bash_rules.GhApiHookTest.test_wh_cc1_cc6_control_range_ends_and_v2,tests.test_hook_bash_rules.GhApiTest.test_ga7_percent_edge
# dropped: proven 4b1fadb584a52d43d680b1f8ac8ee392f9d32ebb tests=tests.test_hook_bash_rules.GhApiHookTest.test_wh_cc1_cc6_control_range_ends_and_v2,tests.test_hook_bash_rules.GhApiTest.test_ga7_percent_edge
# dropped: proven 4b1fadb584a52d43d680b1f8ac8ee392f9d32ebb tests=tests.test_hook_bash_rules.GhApiTest.test_ga16_line_text,tests.test_hook_bash_rules.GhApiTest.test_ga7_percent_edge,tests.test_hook_bash_rules.GhApiTest.test_hr9_endpoint_characters,tests.test_hook_bash_rules.GhListTest.test_v4_percent_forms
# dropped: proven 4b1fadb584a52d43d680b1f8ac8ee392f9d32ebb tests=tests.test_hook_bash_rules.GhApiHookTest.test_wh_cc1_cc6_control_range_ends_and_v2,tests.test_hook_bash_rules.GhApiTest.test_ga7_percent_edge
# dropped: proven 4b1fadb584a52d43d680b1f8ac8ee392f9d32ebb tests=tests.test_hook_bash_rules.GhHookTest.test_d6_np1_texts_naming_both_kinds_of_word,tests.test_hook_bash_rules.GhHookTest.test_gt2_gt3_gt5_gt6_the_refused_shapes,tests.test_hook_bash_rules.GhHookTest.test_n1_n2_nested_split_gh_words,tests.test_hook_bash_rules.GhHookTest.test_s1_s6_stdin_feed_split_gh_words,tests.test_hook_bash_rules.GhListTest.test_gt3_program_word,tests.test_hook_bash_rules.GhListTest.test_n1_nested_wrappers_split_gh_words,tests.test_hook_bash_rules.GhListTest.test_n2_depth,tests.test_hook_bash_rules.GhListTest.test_n3_nested_reads_and_other_gh_words
# dropped: proven 4b1fadb584a52d43d680b1f8ac8ee392f9d32ebb tests=tests.test_hook_bash_rules.GhListTest.test_gt5_option_before_the_subcommand
# dropped: proven 4b1fadb584a52d43d680b1f8ac8ee392f9d32ebb tests=tests.test_hook_bash_rules.GhListTest.test_gt5_option_before_the_subcommand
# dropped: proven 4b1fadb584a52d43d680b1f8ac8ee392f9d32ebb tests=tests.test_hook_bash_rules.GhHookTest.test_d6_np1_texts_naming_both_kinds_of_word,tests.test_hook_bash_rules.GhHookTest.test_gt1_wh8_every_actor_gets_the_same_lines,tests.test_hook_bash_rules.GhHookTest.test_gt4_cd_form,tests.test_hook_bash_rules.GhHookTest.test_gt7_config_error,tests.test_hook_bash_rules.GhHookTest.test_v1_digits_4300_and_4301_through_the_hook,tests.test_hook_bash_rules.GhHookTest.test_wh1_wh4_text_refusals_come_first_without_a_config,tests.test_hook_bash_rules.GhHookTest.test_wh2_wh6_a_failing_git_does_not_touch_a_gh_text,tests.test_hook_bash_rules.GhListTest.test_et5_et6_policy_branch_and_base
# dropped: proven f769e1f18a8675a44ec06410095f8594b7bf1f2d tests=tests.test_hook_bash_rules.GhHookTest.test_gt1_wh8_every_actor_gets_the_same_lines,tests.test_hook_bash_rules.GhListTest.test_gt1_trigger_forms,tests.test_hook_bash_rules.GhListTest.test_v2_code_points_judged_as_ascii_only,tests.test_hook_bash_rules.GhMergeHookTest.test_wh_gm14_gm16_compound_refused_and_others_pass,tests.test_hook_bash_rules.GhMergeListTest.test_gm13_subcommand_exact,tests.test_hook_bash_rules.GhMergeListTest.test_gm16_other_pr_subcommands_pass,tests.test_hook_bash_rules.PrCreateHookTest.test_pr_create_through_the_hook,tests.test_hook_bash_rules.PrCreateListTest.test_pr_create_body_file_rows
# dropped: proven 4b1fadb584a52d43d680b1f8ac8ee392f9d32ebb tests=tests.test_hook_bash_rules.GhListTest.test_gt1_trigger_forms
# dropped: proven 4b1fadb584a52d43d680b1f8ac8ee392f9d32ebb tests=tests.test_hook_bash_rules.GhListTest.test_gt1_trigger_forms
# dropped: proven 4b1fadb584a52d43d680b1f8ac8ee392f9d32ebb tests=tests.test_hook_bash_rules.GhHookTest.test_gt2_gt3_gt5_gt6_the_refused_shapes,tests.test_hook_bash_rules.GhListTest.test_gt5_option_before_the_subcommand,tests.test_hook_bash_rules.GhMergeListTest.test_gt7_the_config_is_read_for_pr_merge_only,tests.test_hook_bash_rules.PrCreateListTest.test_pr_create_shapes
# dropped: proven 4b1fadb584a52d43d680b1f8ac8ee392f9d32ebb tests=tests.test_hook_bash_rules.GhHookTest.test_d6_np1_texts_naming_both_kinds_of_word,tests.test_hook_bash_rules.GhHookTest.test_gs3_sync_and_alias_not_plain,tests.test_hook_bash_rules.GhHookTest.test_gt1_wh8_every_actor_gets_the_same_lines,tests.test_hook_bash_rules.GhHookTest.test_gt7_config_error,tests.test_hook_bash_rules.GhHookTest.test_n1_n2_nested_split_gh_words,tests.test_hook_bash_rules.GhHookTest.test_s1_s6_stdin_feed_split_gh_words,tests.test_hook_bash_rules.GhHookTest.test_wh1_wh4_text_refusals_come_first_without_a_config,tests.test_hook_bash_rules.GhHookTest.test_wh2_wh6_a_failing_git_does_not_touch_a_gh_text
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_bashpolicy.NarrowBGuardsTest.test_rw_ref_words_membership,tests.test_bashpolicy.RefFetchLocalTest.test_aqp2_ref_list_non_ascii_configured_generated,tests.test_bashpolicy.RefFetchLocalTest.test_p3_configured_local_destination_refused,tests.test_bashpolicy.RefFetchLocalTest.test_p3_second_value_and_other_remotes,tests.test_bashpolicy.RefFetchLocalTest.test_p5_config_read_that_fails_refuses,tests.test_bashpolicy.RefFetchLocalTest.test_p5_config_value_not_utf8_refuses,tests.test_bashpolicy.RefFetchLocalTest.test_rv1_1_remote_prune,tests.test_bashpolicy.RefFetchLocalTest.test_rv1_3_case_variants_generated
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_bashpolicy.NarrowBGuardsTest.test_rw_ref_words_membership,tests.test_hook_bash_rules.YvhkHookTest.test_yv_unless_forms_refused_when_switched_away,tests.test_hook_bash_rules.YvhkLibraryTest.test_forms_refused_when_switched_away_and_passing_when_not,tests.test_hook_bash_rules.YvhkLibraryTest.test_ref_words_hold_every_action_subcommand
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_hook_bash_rules.GhApiHookTest.test_wh_cc1_cc6_control_range_ends_and_v2,tests.test_hook_bash_rules.GhApiHookTest.test_wh_ga5_unquoted_question_mark_gives_the_compound_line_alone,tests.test_hook_bash_rules.GhApiHookTest.test_wh_merge_endpoint_exit_2_for_every_actor,tests.test_hook_bash_rules.GhApiHookTest.test_wh_refused_writes_and_mutations,tests.test_hook_bash_rules.GhHookTest.test_d6_np1_texts_naming_both_kinds_of_word,tests.test_hook_bash_rules.GhHookTest.test_gs3_sync_and_alias_not_plain,tests.test_hook_bash_rules.GhHookTest.test_gt1_wh8_every_actor_gets_the_same_lines,tests.test_hook_bash_rules.GhHookTest.test_gt2_gt3_gt5_gt6_the_refused_shapes
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_hook_bash_rules.GhHookTest.test_gt2_gt3_gt5_gt6_the_refused_shapes,tests.test_hook_bash_rules.GhHookTest.test_n1_n2_nested_split_gh_words,tests.test_hook_bash_rules.GhHookTest.test_s1_s6_stdin_feed_split_gh_words,tests.test_hook_bash_rules.GhListTest.test_gt1_trigger_forms,tests.test_hook_bash_rules.GhListTest.test_gt5_option_before_the_subcommand,tests.test_hook_bash_rules.GhListTest.test_n2_depth,tests.test_hook_bash_rules.GhListTest.test_n3_nested_reads_and_other_gh_words,tests.test_hook_bash_rules.GhListTest.test_s4_stdin_feed_reads_and_other_words
# dropped: proven 4b1fadb584a52d43d680b1f8ac8ee392f9d32ebb tests=tests.test_hook_bash_rules.GhMergeListTest.test_gm9_selectors
# dropped: proven 4b1fadb584a52d43d680b1f8ac8ee392f9d32ebb tests=tests.test_hook_bash_rules.GhMergeHookTest.test_wh_gm5_gm7_gm9_the_refused_shapes,tests.test_hook_bash_rules.GhMergeListTest.test_gm11_option_values,tests.test_hook_bash_rules.GhMergeListTest.test_gm5_flags_missing
# dropped: proven 4b1fadb584a52d43d680b1f8ac8ee392f9d32ebb tests=tests.test_hook_bash_rules.GhListTest.test_every_actor_gets_the_same_lines,tests.test_hook_bash_rules.GhListTest.test_gt1_trigger_forms,tests.test_hook_bash_rules.GhListTest.test_gt4_cd_form,tests.test_hook_bash_rules.GhListTest.test_gt7_config_error_and_no_config,tests.test_hook_bash_rules.GhListTest.test_v1_digits_4300_and_4301,tests.test_hook_bash_rules.GhMergeCdHookTest.test_cd3_the_same_top_level_and_its_subdirectory,tests.test_hook_bash_rules.GhMergeCdHookTest.test_cd6_a_directory_the_hook_cannot_use,tests.test_hook_bash_rules.GhMergeCdHookTest.test_cd_matrix_path_role_by_file_state
# dropped: proven 4b1fadb584a52d43d680b1f8ac8ee392f9d32ebb tests=tests.test_hook_bash_rules.GhListTest.test_gt4_cd_form
# dropped: proven 4b1fadb584a52d43d680b1f8ac8ee392f9d32ebb tests=tests.test_hook_bash_rules.GhMergeCdHookTest.test_cd6_a_directory_the_hook_cannot_use,tests.test_hook_bash_rules.GhMergeCdHookTest.test_ls2_a_lone_surrogate_in_any_position_of_the_cd_word,tests.test_hook_bash_rules.GhMergeCdHookTest.test_ls5_v1_v2_a_word_that_names_no_worktree_gets_g_cd
# dropped: proven 4b1fadb584a52d43d680b1f8ac8ee392f9d32ebb tests=tests.test_hook_bash_rules.GhListTest.test_v1_digits_4300_and_4301,tests.test_hook_bash_rules.GhMergeHookTest.test_wh_v1_digits_4300_and_4301,tests.test_hook_bash_rules.GhMergeListTest.test_gm6_sha_shapes,tests.test_hook_bash_rules.GhMergeListTest.test_v1_digits_and_the_word_limit
# dropped: proven 4b1fadb584a52d43d680b1f8ac8ee392f9d32ebb tests=tests.test_hook_bash_rules.GhMergeCdHookTest.test_cd_matrix_path_role_by_file_state,tests.test_hook_bash_rules.GhMergeCdHookTest.test_v1_digits_4300_and_4301_in_the_cd_form
# dropped: proven 4b1fadb584a52d43d680b1f8ac8ee392f9d32ebb tests=tests.test_hook_bash_rules.GhMergeCdHookTest.test_cd6_a_directory_the_hook_cannot_use,tests.test_hook_bash_rules.GhMergeCdHookTest.test_cd_matrix_path_role_by_file_state,tests.test_hook_bash_rules.GhMergeCdHookTest.test_ls2_a_lone_surrogate_in_any_position_of_the_cd_word,tests.test_hook_bash_rules.GhMergeCdHookTest.test_ls5_v1_v2_a_word_that_names_no_worktree_gets_g_cd,tests.test_hook_bash_rules.GhMergeCdHookTest.test_v1_digits_4300_and_4301_in_the_cd_form
# dropped: proven 4b1fadb584a52d43d680b1f8ac8ee392f9d32ebb tests=tests.test_hook_bash_rules.GhMergeListTest.test_gm6_sha_shapes
# dropped: proven 4b1fadb584a52d43d680b1f8ac8ee392f9d32ebb tests=tests.test_bashpolicy.PushRefspecsTest.test_refused_forms
# dropped: proven 4b1fadb584a52d43d680b1f8ac8ee392f9d32ebb tests=tests.test_bashpolicy.PushRefspecsTest.test_refused_forms,tests.test_bashpolicy.PushRefspecsTest.test_updates_shape,tests.test_bashpolicy.Rows3b3Test.test_unresolvable_sources
# dropped: proven f769e1f18a8675a44ec06410095f8594b7bf1f2d tests=tests.test_bashpolicy.PushRefspecsTest.test_config_error
# dropped: proven f769e1f18a8675a44ec06410095f8594b7bf1f2d tests=tests.test_bashpolicy.Fix1PushTest.test_survivors_n87_n88_n93_n105
# dropped: proven f769e1f18a8675a44ec06410095f8594b7bf1f2d tests=tests.test_bashpolicy.ExactTypes3b3Test.test_et3_run_gates,tests.test_bashpolicy.Fix1ExactTypesTest.test_c2_push_run_gates_cached_property,tests.test_bashpolicy.Fix1ExactTypesTest.test_c2_push_run_gates_partialmethod,tests.test_bashpolicy.Fix1ExactTypesTest.test_c2_push_run_gates_property
# dropped: proven 4b1fadb584a52d43d680b1f8ac8ee392f9d32ebb tests=tests.test_bashpolicy.Fix1ExactTypesTest.test_et5_empty_branch_is_not_a_detached_head,tests.test_bashpolicy.Fix1PushTest.test_rs_remote_slot_colons_generated,tests.test_bashpolicy.Fix1PushTest.test_survivors_n87_n88_n93_n105,tests.test_bashpolicy.PushRefspecLessTest.test_four_cases_and_the_two_added,tests.test_bashpolicy.PushRefspecLessTest.test_unreadable_config_refuses,tests.test_bashpolicy.PushRefspecsTest.test_detached_and_unknown_option_and_alias,tests.test_bashpolicy.Rows3b3Test.test_bypass_words_add_nothing_here,tests.test_bashpolicy.Rows3b3Test.test_deletion_without_a_ref
# dropped: proven 4b1fadb584a52d43d680b1f8ac8ee392f9d32ebb tests=tests.test_bashpolicy.BaseListsTest.test_aliases_match_on_the_text_only,tests.test_bashpolicy.NotReachedTest.test_the_lists_return_the_shared_compound_line,tests.test_bashpolicy.RefFetchLocalTest.test_p1_hardening_destination_names,tests.test_bashpolicy.RefFetchLocalTest.test_rv1_h_refmap_destination_names,tests.test_bashpolicy.RefFetchLocalTest.test_v2_code_point_category_same_on_both_interpreters,tests.test_bashpolicy.RefWritesTest.test_rf34_not_plain,tests.test_bashpolicy.Rows3b3Test.test_alias_names_reach_by_their_resolved_word
# dropped: proven 4b1fadb584a52d43d680b1f8ac8ee392f9d32ebb tests=tests.test_bashpolicy.Fix1BaseTest.test_n118_fast_forward_with_no_remote_recorded
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_bashpolicy.BaseUpdateTest.test_refused_forms,tests.test_bashpolicy.Fix2MoversTest.test_u1_ascii_case_aliases_generated
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_bashpolicy.BaseUpdateTest.test_passing_forms,tests.test_bashpolicy.Fix1BaseMoversTest.test_u1_generated_class_seeded,tests.test_bashpolicy.Fix1BaseTest.test_n126_force_create_abbreviations
# dropped: proven 4b1fadb584a52d43d680b1f8ac8ee392f9d32ebb tests=tests.test_bashpolicy.BaseUpdateTest.test_refused_forms,tests.test_bashpolicy.Fix1BaseMoversTest.test_u1_generated_class_seeded,tests.test_bashpolicy.Fix1BaseMoversTest.test_u1_rebase_update_refs_config,tests.test_bashpolicy.Fix2MoversTest.test_f1_ff_only_pulls_under_rebase_update_refs,tests.test_bashpolicy.Fix2MoversTest.test_f2_generated_fetch_refspecs,tests.test_bashpolicy.Fix2MoversTest.test_h_config_path_matrix,tests.test_bashpolicy.Fix2MoversTest.test_u1_ascii_case_aliases_generated,tests.test_bashpolicy.Fix2MoversTest.test_v1_runtime_rows
# dropped: proven 4b1fadb584a52d43d680b1f8ac8ee392f9d32ebb tests=tests.test_hook_bash_rules.EnvOperandThenOptionHookTest.test_allowed_names_judged_as_git
# dropped: proven 4b1fadb584a52d43d680b1f8ac8ee392f9d32ebb tests=tests.test_bashpolicy.Rows3b3Test.test_bypass_words_add_nothing_here
# dropped: proven 4b1fadb584a52d43d680b1f8ac8ee392f9d32ebb tests=tests.test_bashpolicy.Fix1ReadOnceTest.test_w5_four_lists_read_each_key_once,tests.test_bashpolicy.PushRefspecLessTest.test_four_cases_and_the_two_added,tests.test_bashpolicy.Rows3b3Test.test_policy_read_once
# dropped: proven 4b1fadb584a52d43d680b1f8ac8ee392f9d32ebb tests=tests.test_bashpolicy.BaseUpdateTest.test_config_error_and_alias,tests.test_bashpolicy.RefWritesTest.test_rf33_aliases,tests.test_bashpolicy.Rows3b3Test.test_alias_names_reach_by_their_resolved_word
# dropped: proven 4b1fadb584a52d43d680b1f8ac8ee392f9d32ebb tests=tests.test_bashpolicy.NarrowBGuardsTest.test_rw_ref_words_membership,tests.test_bashpolicy.RefSwitchBranchTest.test_rf10_create,tests.test_bashpolicy.RefSwitchBranchTest.test_rf9_switch_to_others,tests.test_bashpolicy.RefTargetFormsTest.test_rf32_target_forms,tests.test_bashpolicy.RefWritesTest.test_rf33_aliases
# dropped: proven 4b1fadb584a52d43d680b1f8ac8ee392f9d32ebb tests=tests.test_bashpolicy.Fix1GrammarTest.test_group_name_characters_literal
# dropped: proven 4b1fadb584a52d43d680b1f8ac8ee392f9d32ebb tests=tests.test_bashpolicy.Fix1GrammarTest.test_branch_option_members_literal,tests.test_bashpolicy.RefGrammarTest.test_branch_option_members,tests.test_bashpolicy.RefSwitchBranchTest.test_rf14_branch_list_forms
# dropped: proven f769e1f18a8675a44ec06410095f8594b7bf1f2d tests=tests.test_bashpolicy.Fix1GrammarTest.test_branch_option_members_literal
# dropped: proven f769e1f18a8675a44ec06410095f8594b7bf1f2d tests=tests.test_bashpolicy.Fix1GrammarTest.test_rebase_value_members_literal
# dropped: proven f769e1f18a8675a44ec06410095f8594b7bf1f2d tests=tests.test_bashpolicy.RefWritesTest.test_rf7_no_record_and_bad_returns
# dropped: proven 4b1fadb584a52d43d680b1f8ac8ee392f9d32ebb tests=tests.test_hook_bash_rules.Fix1HookTest.test_pg3_push_hooks_foreign_and_stale,tests.test_hook_bash_rules.Lists3b3HookTest.test_feature_push_runs_the_gates_when_hooks_missing_not_when_healthy,tests.test_hook_bash_rules.Lists3b3HookTest.test_push_other_source_and_dirty_tree,tests.test_hook_bash_rules.Rows3b3HookTest.test_dry_run,tests.test_hook_bash_rules.Rows3b3HookTest.test_global_options_and_assignments,tests.test_hook_bash_rules.Rows3b3HookTest.test_hooks_missing_foreign_stale_unreadable,tests.test_hook_bash_rules.Rows3b3HookTest.test_raising_stand_in_in_the_gated_push,tests.test_hook_bash_rules.Rows3b3HookTest.test_target_checks_for_a_push
# dropped: proven 4b1fadb584a52d43d680b1f8ac8ee392f9d32ebb tests=tests.test_bashpolicy.Fix1GrammarTest.test_rebase_value_members_literal,tests.test_bashpolicy.RefGrammarTest.test_plain_words_rebase_stash_fetch_symbolic_ref,tests.test_bashpolicy.RefWritesTest.test_rf31_other_writes
# dropped: proven 7717261caa64696305e972e441c3b6c8ffe79177 tests=tests.test_bashpolicy.Fix1GrammarTest.test_branch_option_members_literal,tests.test_bashpolicy.RefGrammarTest.test_branch_option_members
# dropped: proven 7717261caa64696305e972e441c3b6c8ffe79177 tests=tests.test_bashpolicy.RefGrammarTest.test_branch_long_and_short_forms_agree,tests.test_bashpolicy.RefSwitchBranchTest.test_rf16_branch_options_on_own
# dropped: proven 7717261caa64696305e972e441c3b6c8ffe79177 tests=tests.test_bashpolicy.Fix1GrammarTest.test_branch_short_letters_literal
# dropped: proven 4b1fadb584a52d43d680b1f8ac8ee392f9d32ebb tests=tests.test_bashpolicy.RefSwitchBranchTest.test_rf10_create,tests.test_bashpolicy.RefSwitchBranchTest.test_rf9_switch_to_others
# dropped: proven 4b1fadb584a52d43d680b1f8ac8ee392f9d32ebb tests=tests.test_bashpolicy.RefSwitchBranchTest.test_rf12_file_restore
# dropped: proven 4b1fadb584a52d43d680b1f8ac8ee392f9d32ebb tests=tests.test_bashpolicy.RefSwitchBranchTest.test_rf11_to_own,tests.test_bashpolicy.RefTargetFormsTest.test_rf32_target_forms,tests.test_bashpolicy.RefWritesTest.test_rf33_aliases
# dropped: proven 7717261caa64696305e972e441c3b6c8ffe79177 tests=tests.test_bashpolicy.RefPushTest.test_rf19_refspec_less
# dropped: proven 7717261caa64696305e972e441c3b6c8ffe79177 tests=tests.test_bashpolicy.RefGrammarTest.test_refspec_less_push_configs
# dropped: proven 4b1fadb584a52d43d680b1f8ac8ee392f9d32ebb tests=tests.test_bashpolicy.RefPushTest.test_rf20_all_mirror_tags
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_bashpolicy.Fix1RefTest.test_n190_n222_own_branch_forms
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_bashpolicy.RefGrammarTest.test_push_exclusions_and_globs_with_the_own_destination
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_bashpolicy.Fix1DestinationNamesTest.test_d9_exhaustive_with_the_recorded_spelling,tests.test_bashpolicy.RefNamesAndVersionsTest.test_d9_destination_names_seeded,tests.test_bashpolicy.RefWritesTest.test_rf2_own_branch
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_bashpolicy.RefWorktreeTest.test_rf29_role
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_bashpolicy.BaseListsTest.test_each_subcommand_on_the_base
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_bashpolicy.RefWorktreeTest.test_rf28_forms
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_bashpolicy.RefWorktreeTest.test_rf27_group_name_shapes
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_bashpolicy.RefFetchLocalTest.test_p6_main_session_unchanged,tests.test_bashpolicy.RefFetchLocalTest.test_rv1_1_remote_prune,tests.test_bashpolicy.RefTargetFormsTest.test_rf32_target_forms,tests.test_bashpolicy.RefWritesTest.test_rf1_session_not_limited
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_bashpolicy.BaseListsTest.test_fast_forward_exceptions
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_bashpolicy.RefWritesTest.test_rf21_update_ref_and_tag
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_bashpolicy.RefWorktreeTest.test_rf23_every_add_form_refused
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_bashpolicy.RefWritesTest.test_rf31_other_writes
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_bashpolicy.RefGrammarTest.test_plain_words_rebase_stash_fetch_symbolic_ref
# dropped: proven 4b1fadb584a52d43d680b1f8ac8ee392f9d32ebb tests=tests.test_bashpolicy.Fix1GrammarTest.test_branch_short_letters_literal,tests.test_bashpolicy.RefGrammarTest.test_branch_option_members
# dropped: proven 4b1fadb584a52d43d680b1f8ac8ee392f9d32ebb tests=tests.test_hook_bash_rules.Fix1HookTest.test_bc12_fast_forward_target_forms,tests.test_hook_bash_rules.Fix1HookTest.test_bc18_bc20_commit_target_branch_decides,tests.test_hook_bash_rules.Lists3b3HookTest.test_push_to_the_base_refused_before_the_gates,tests.test_hook_bash_rules.Rows3b3HookTest.test_bypass_words_with_push
# dropped: proven 4b1fadb584a52d43d680b1f8ac8ee392f9d32ebb tests=tests.test_bashpolicy.BaseUpdateTest.test_refused_forms,tests.test_bashpolicy.Fix2MoversTest.test_f2_destinations_and_other_remote_subcommands,tests.test_bashpolicy.Fix2MoversTest.test_f2_generated_fetch_refspecs,tests.test_bashpolicy.Fix2MoversTest.test_u1_ascii_case_aliases_generated,tests.test_bashpolicy.Fix2MoversTest.test_u1_named_members_and_the_stated_limit,tests.test_bashpolicy.Fix2MoversTest.test_v1_runtime_rows,tests.test_bashpolicy.NarrowAMoversTest.test_rp_prune_members,tests.test_bashpolicy.PushRefspecLessTest.test_four_cases_and_the_two_added
# dropped: proven 4b1fadb584a52d43d680b1f8ac8ee392f9d32ebb tests=tests.test_bashpolicy.PushRefspecsTest.test_base_options_and_on_the_base
# dropped: proven 4b1fadb584a52d43d680b1f8ac8ee392f9d32ebb tests=tests.test_bashpolicy.Fix2MoversTest.test_u1_ascii_case_aliases_generated,tests.test_bashpolicy.Fix2MoversTest.test_u1_named_members_and_the_stated_limit,tests.test_bashpolicy.PushRefspecsTest.test_refused_forms,tests.test_bashpolicy.Rows3b3Test.test_stated_limits_pass
# dropped: proven f769e1f18a8675a44ec06410095f8594b7bf1f2d tests=tests.test_bashpolicy.Fix1PushTest.test_rs_remote_slot_colons_generated,tests.test_bashpolicy.PushRefspecsTest.test_refused_forms
# dropped: proven f769e1f18a8675a44ec06410095f8594b7bf1f2d tests=tests.test_bashpolicy.Fix1PushTest.test_survivors_n87_n88_n93_n105,tests.test_bashpolicy.PushRefspecsTest.test_refused_forms,tests.test_bashpolicy.RefGrammarTest.test_refspec_less_push_configs,tests.test_bashpolicy.RefPushTest.test_rf18_own_deletion,tests.test_bashpolicy.Rows3b3Test.test_deletion_without_a_ref
# dropped: proven f769e1f18a8675a44ec06410095f8594b7bf1f2d tests=tests.test_bashpolicy.PushRefspecsTest.test_detached_and_unknown_option_and_alias
# dropped: proven f769e1f18a8675a44ec06410095f8594b7bf1f2d tests=tests.test_bashpolicy.Fix1PushTest.test_survivors_n87_n88_n93_n105,tests.test_bashpolicy.Fix1RefTest.test_n190_n222_own_branch_forms
# dropped: proven 4b1fadb584a52d43d680b1f8ac8ee392f9d32ebb tests=tests.test_bashpolicy.Fix1PushTest.test_survivors_n87_n88_n93_n105
# dropped: proven 4b1fadb584a52d43d680b1f8ac8ee392f9d32ebb tests=tests.test_bashpolicy.Fix1PushTest.test_survivors_n87_n88_n93_n105,tests.test_bashpolicy.PushRefspecsTest.test_refused_forms,tests.test_bashpolicy.RefGrammarTest.test_refspec_less_push_configs,tests.test_bashpolicy.Rows3b3Test.test_deletion_without_a_ref
# dropped: proven 4b1fadb584a52d43d680b1f8ac8ee392f9d32ebb tests=tests.test_bashpolicy.Fix1PushTest.test_pl3_global_config_sources,tests.test_bashpolicy.Fix1PushTest.test_rs_remote_slot_colons_generated,tests.test_bashpolicy.Fix2MoversTest.test_u1_named_members_and_the_stated_limit,tests.test_bashpolicy.PushRefspecLessTest.test_four_cases_and_the_two_added,tests.test_bashpolicy.PushRefspecsTest.test_base_options_and_on_the_base,tests.test_bashpolicy.PushRefspecsTest.test_detached_and_unknown_option_and_alias,tests.test_bashpolicy.PushRefspecsTest.test_refused_forms,tests.test_bashpolicy.Rows3b3Test.test_ascii_fold_only
# dropped: proven 4b1fadb584a52d43d680b1f8ac8ee392f9d32ebb tests=tests.test_bashpolicy.NarrowAMoversTest.test_rp_prune_members,tests.test_bashpolicy.RefFetchLocalTest.test_rv1_1_remote_prune
# dropped: proven 4b1fadb584a52d43d680b1f8ac8ee392f9d32ebb tests=tests.test_bashpolicy.NarrowAMoversTest.test_ra_generated_remote_add_forms,tests.test_bashpolicy.NarrowAMoversTest.test_ra_remote_add_members
# dropped: proven 7717261caa64696305e972e441c3b6c8ffe79177 tests=tests.test_bashpolicy.NarrowAMoversTest.test_ra_generated_remote_add_forms,tests.test_bashpolicy.NarrowAMoversTest.test_ra_remote_add_members
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_bashpolicy.NarrowBGuardsTest.test_d1_fetch_walk_ends_at_the_first_resolved_word
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_bashpolicy.NarrowAMoversTest.test_fa_generated_fetch_all_and_prune,tests.test_bashpolicy.NarrowAMoversTest.test_rp_prune_members,tests.test_bashpolicy.NarrowBGuardsTest.test_d1_remote_update_reads_every_named_remote,tests.test_bashpolicy.RefFetchLocalTest.test_rv1_1_remote_prune
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_bashpolicy.NarrowBGuardsTest.test_d2_ff_only_pull_with_a_dash_remote_is_not_the_plan_form
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_bashpolicy.Fix2MoversTest.test_u1_ascii_case_aliases_generated,tests.test_bashpolicy.Fix2MoversTest.test_u1_named_members_and_the_stated_limit,tests.test_bashpolicy.NarrowBGuardsTest.test_d3_on_base_folds_ascii_case_only
