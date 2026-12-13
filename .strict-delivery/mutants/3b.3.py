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
    'B3-N1': ('gates/lib/bashpolicy.py', '    if name.startswith("refs/"):\n        name = name[5:]\n', '    if False:\n        name = name[5:]\n'),
    'N74': ('gates/lib/bashpolicy.py', '    if name.startswith("heads/"):\n        name = name[6:]\n', '    if False:\n        name = name[6:]\n'),
    # dropped N75: cut 1 (the constant of the same statement as B3-N1/N74, killed by the same destination tests)
    'B3-N2': ('gates/lib/bashpolicy.py', '            dst = p.branch\n        if _is_base(dst, p.base):', '            dst = "HEAD"\n        if _is_base(dst, p.base):'),
    # re-pointed (merge of the part 1b diff): the text now also occurs in `_push_ref_refused`; context added so it occurs once
    'N76': ('gates/lib/bashpolicy.py', '        if dst in ("HEAD", "@"):\n            if p.branch is None:', '        if dst == "HEAD":\n            if p.branch is None:'),
    'N77': ('gates/lib/bashpolicy.py', '        if _is_base(dst, p.base):\n            hit = True\n', '        if dst == p.base:\n            hit = True\n'),
    'B3-N3': ('gates/lib/bashpolicy.py', '        x = word[1:] if word[:1] == "+" else word\n', '        x = word\n'),
    'N4': ('gates/lib/bashpolicy.py', '        gone = deletion or (colon and src == "")\n', '        gone = deletion\n'),
    'N78': ('gates/lib/bashpolicy.py', '        elif dst == "":\n            hit = True\n            continue\n', '        elif dst == "":\n            continue\n'),
    'N10': ('gates/lib/bashpolicy.py', '        if x[:1] == "^" or "*" in x or x.count(":") > 1:\n', '        if x[:1] == "^" or x.count(":") > 1:\n'),
    'N79': ('gates/lib/bashpolicy.py', '        if x[:1] == "^" or "*" in x or x.count(":") > 1:\n', '        if "*" in x or x.count(":") > 1:\n'),
    'N80': ('gates/lib/bashpolicy.py', '        if x[:1] == "^" or "*" in x or x.count(":") > 1:\n', '        if x[:1] == "^" or "*" in x or x.count(":") > 2:\n'),
    # dropped N81: cut 1 (rpartition for partition: the same refspec condition as N10/N79/N80)
    # --- _push_words, the closed option grammar (decision Q4 (a))
    'N5': ('gates/lib/bashpolicy.py', '            if name in ("--all", "--mirror", "--prune") and not eq:\n', '            if name in ("--mirror", "--prune") and not eq:\n'),
    'N6': ('gates/lib/bashpolicy.py', '            if name in ("--all", "--mirror", "--prune") and not eq:\n', '            if name in ("--all", "--prune") and not eq:\n'),
    'N7': ('gates/lib/bashpolicy.py', '            if name in ("--all", "--mirror", "--prune") and not eq:\n', '            if name in ("--all", "--mirror") and not eq:\n'),
    # dropped N82: cut 1 (`and not eq` of the condition whose names are N5-N7)
    'N8': ('gates/lib/bashpolicy.py', '            elif name == "--delete" and not eq:\n', '            elif False:\n'),
    'N9': ('gates/lib/bashpolicy.py', '            deletion = deletion or "d" in word\n', '            deletion = deletion\n'),
    # dropped N83: cut 1 (one id per `_PUSH_LETTERS` literal: N84 removes a letter)
    'N84': ('gates/lib/bashpolicy.py', '_PUSH_LETTERS = frozenset("fnvqu46d")', '_PUSH_LETTERS = frozenset("fnvqu46")'),
    'N85': ('gates/lib/bashpolicy.py', '            elif not ((name in _PUSH_LONG and (not eq or name in _PUSH_LONG_VALUE))\n                      or (name == "--recurse-submodules" and eq)):\n                unknown = True\n', '            elif not (name in _PUSH_LONG or name == "--recurse-submodules"):\n                unknown = True\n'),
    # dropped N86: cut 1 (one id per option condition: N85 covers the value options)
    'N87': ('gates/lib/bashpolicy.py', '    if after or word[:1] != "-" or word == "-":\n', '    if after or word[:1] != "-":\n'),
    # re-pointed (same reason: `_plain_words` and `_branch_refused` have the same two lines)
    'N88': ('gates/lib/bashpolicy.py', '            positionals.append(word)\n        elif word == "--":\n            after = True\n', '            positionals.append(word)\n        elif word == "--":\n            pass\n'),
    # --- the refspec-less cases (ruling P:3341; GP2, GP3)
    'N12': ('gates/lib/bashpolicy.py', '    if _on_base(p):\n        return True, None\n    merge = None\n', '    if False:\n        return True, None\n    merge = None\n'),
    'N13': ('gates/lib/bashpolicy.py', '        if merge is not None and _is_base(merge, p.base):\n', '        if merge is not None and merge == "refs/heads/" + p.base:\n'),
    'N14': ('gates/lib/bashpolicy.py', '_config(p, "push.default") == "matching":', '_config(p, "push.default") == "Matching":'),
    # re-pointed (the two lines now also occur in `_less_destination_ok`, which ends in `return False`): `return True, merge` added
    'N15': ('gates/lib/bashpolicy.py', '        for remote in _remotes(p):\n            if _config(p, "remote.%s.push" % remote) is not None or _config(p, "remote.%s.mirror" % remote) is not None:\n                return True, merge\n', '        for remote in _remotes(p):\n            if _config(p, "remote.%s.mirror" % remote) is not None:\n                return True, merge\n'),
    'N89': ('gates/lib/bashpolicy.py', '        for remote in _remotes(p):\n            if _config(p, "remote.%s.push" % remote) is not None or _config(p, "remote.%s.mirror" % remote) is not None:\n                return True, merge\n', '        for remote in _remotes(p):\n            if _config(p, "remote.%s.push" % remote) is not None:\n                return True, merge\n'),
    'N90': ('gates/lib/bashpolicy.py', '    if p.branch is None:\n        reasons.append("HEAD is detached; name the destination")\n        return False, None\n', '    if False:\n        reasons.append("HEAD is detached; name the destination")\n        return False, None\n'),
    'N91': ('gates/lib/bashpolicy.py', '        merge = _config(p, "branch.%s.merge" % p.branch)\n        if merge is not None', '        merge = _config(p, "branch.%s.remote" % p.branch)\n        if merge is not None'),
    'N92': ('gates/lib/bashpolicy.py', '        if n == 0:\n            continue\n        gone = ', '        gone = '),
    'N93': ('gates/lib/bashpolicy.py', '    if not refspecs and not modes and not deletion:\n', '    if not refspecs and not modes:\n'),
    # re-pointed (`_push_ref_refused` has the same line): `updates: list = []` added
    # dropped N94: :84.1 and line 100 (constant at gates/lib/bashpolicy.py:1230, not a condition or guard)
    'N95': ('gates/lib/bashpolicy.py', '    except GateError as e:\n        reasons.append(safe_text(e))\n    return False, merge\n', '    except GateError:\n        pass\n    return False, merge\n'),
    # --- part 1a continuation: the bypass option, the refspec-less merge value read once (WH5), a deletion with no ref
    'N145': ('gates/lib/bashpolicy.py', '            elif name.startswith("--no-v"):', '            elif False:'),
    # dropped N146: cut 1 (a constant of the same condition as N145 (`if False`), which the same tests kill)
    'N147': ('gates/lib/bashpolicy.py', '    return False, merge\n', '    return False, None\n'),
    'N148': ('gates/lib/bashpolicy.py', '        less, merge = _refspec_less(p, reasons)\n        hit = less or hit\n', '        less, merge = _refspec_less(p, reasons)\n        hit = less\n'),
    'N149': ('gates/lib/bashpolicy.py', '    if deletion and not refspecs:   # git itself', '    if deletion:   # git itself'),
    'N150': ('gates/lib/bashpolicy.py', '    if deletion and not refspecs:   # git itself', '    if not refspecs:   # git itself'),
    'N151': ('gates/lib/bashpolicy.py', 'reasons.append("a deletion names no ref; name it")', 'reasons.append("a deletion names no ref")'),
    # --- an alias name reaches the lists by its resolved word (BU14), and the UF-A index text of a push
    'N153': ('gates/lib/bashpolicy.py', ' or _alias_names(text, p, words)):\n', '):\n'),
    'N154': ('gates/lib/bashpolicy.py', '                    memo[tok] = _resolve(tok, [], p.aliases)[0] in words\n', '                    memo[tok] = _resolve(tok, [], p.aliases)[0] not in words\n'),
    # dropped as equivalent: `toks.index("git") + 1` -> `toks.index("git")` (the `git` token is no alias name that resolves to a
    # list word unless an alias is named `git`, which git itself refuses), and the `memo` cache -> none (a cache only).
    # dropped N157: cut 1 (the same non-guard condition as N137, one hand-picked id)
    'N158': ('gates/lib/bashpolicy.py', 'ln.replace("refused for a commit", "refused for a git push")', 'ln.replace("refused for a commit", "refused for a push")'),
    'N160': ('gates/lib/bashpolicy.py', '            for ln in result.lines if ln.status == "FAIL"]\n\n\ndef _remote_ref', '            for ln in result.lines if ln.status != "FAIL"]\n\n\ndef _remote_ref'),
    'N159': ('gates/lib/bashpolicy.py', 'BASE_PUSH_WHY = "FAIL hook.bash.base.push: %s; " + _WAY', 'BASE_PUSH_WHY = "FAIL hook.bash.base.push: %s. " + _WAY'),
    # --- push line text, push-source, the gated push (plan :3772-3774; CD3)
    'N96': ('gates/lib/bashpolicy.py', 'is protected; open a pull request"   # the plan', 'is protected; open a pull-request"   # the plan'),
    'N97': ('gates/lib/bashpolicy.py', 'PUSH_SOURCE = "FAIL hook.bash.push-source: push another branch from a checkout of it"', 'PUSH_SOURCE = "FAIL hook.bash.push-source: push another branch from a checkout"'),
    'N19': ('gates/lib/bashpolicy.py', '    if source_bad:\n        out.append(PUSH_SOURCE)\n', '    if False:\n        out.append(PUSH_SOURCE)\n'),
    # re-pointed (F-20261213-zv8j, the source tuple is now `own`, built once before the refspec loop): N98 drops the `@` of the
    # attached tuple at its new line, the same mutation as before
    'N98': ('gates/lib/bashpolicy.py', '    own = ("HEAD", "@") if p.branch is None else ("HEAD", "@", p.branch, "refs/heads/" + p.branch)\n', '    own = ("HEAD", "@") if p.branch is None else ("HEAD", p.branch, "refs/heads/" + p.branch)\n'),
    # dropped N99: cut 1 (the `refs/heads/` operand of the condition N98 and N100 already cover)
    # re-pointed (F-20261213-zv8j, the condition now reads `src not in own`): N100 drops `not gone and` at its new text, the same mutation
    'N100': ('gates/lib/bashpolicy.py', '        if not gone and src not in own:\n', '        if src not in own:\n'),
    'N20': ('gates/lib/bashpolicy.py', '    if out:\n        return out\n    try:\n        head = gitinfo.head_sha(p.root)\n', '    try:\n        head = gitinfo.head_sha(p.root)\n'),
    # dropped N21: :84.1 and line 100 (call at gates/lib/bashpolicy.py:1276, not a condition or guard)
    # dropped N22: cut 1 (the same hand-picked condition as N21: the old-sha column of the pre-push tuple)
    'N101': ('gates/lib/bashpolicy.py', '    return dst if dst.startswith("refs/") else "refs/heads/" + dst\n', '    return "refs/heads/" + dst\n'),
    'N102': ('gates/lib/bashpolicy.py', '            tuples = [("refs/heads/%s" % p.branch, head, _remote_ref(merge if merge else p.branch))]\n', '            tuples = [("refs/heads/%s" % p.branch, head, _remote_ref(p.branch))]\n'),
    'N103': ('gates/lib/bashpolicy.py', '    if call.expansions and call.expansion_words:   # decision Q9 (a)', '    if False:   # decision Q9 (a)'),
    'N104': ('gates/lib/bashpolicy.py', '    if p.cfg_error is not None:\n        return _config_line(p, "push")\n', '    if False:\n        return _config_line(p, "push")\n'),
    'N105': ('gates/lib/bashpolicy.py', '    if call is None or call.sub != "push":\n        return lines\n', '    if call is None:\n        return lines\n'),
    'N106': ('gates/lib/bashpolicy.py', '    if not callable(run_gates):   # row ET3\n        raise TypeError("run_gates must be callable")\n', '    if False:   # row ET3\n        raise TypeError("run_gates must be callable")\n'),
    'N107': ('gates/lib/bashpolicy.py', '    elif reasons:\n        out.append(BASE_PUSH_WHY % safe_text(reasons[0]))', '    elif False:\n        out.append(BASE_PUSH_WHY % safe_text(reasons[0]))'),
    # --- _reach and the shared compound line (decision Q5 (a)), exact types (Q-RS4-1 (A))
    'N108': ('gates/lib/bashpolicy.py', '    if not (_names_words(text, words) or set(words) & effective_words(text, p.aliases) or _alias_names(text, p, words)):\n        return None, []\n', '    if not (_names_words(text, words) or _alias_names(text, p, words)):\n        return None, []\n'),
    'N109': ('gates/lib/bashpolicy.py', '    if not (_names_words(text, words) or set(words) & effective_words(text, p.aliases) or _alias_names(text, p, words)):\n        return None, []\n', '    if False:\n        return None, []\n'),
    'N110': ('gates/lib/bashpolicy.py', '    if not scan.plain:\n        return None, [_compound(safe_text(scan.reason))]\n', '    if False:\n        return None, [_compound(safe_text(scan.reason))]\n'),
    'N112': ('gates/lib/bashpolicy.py', '        if "git" in toks and any(word in toks for word in words):\n', '        if any(word in toks for word in words):\n'),
    'N113': ('gates/lib/bashpolicy.py', '_COMPOUND_WRITE = "FAIL hook.bash.compound: a git write runs as its own command (%s); " + _WAY', '_COMPOUND_WRITE = "FAIL hook.bash.compound: a git write runs as its own commands (%s); " + _WAY'),
    'N114': ('gates/lib/bashpolicy.py', '    shellscan._check_str(text, "text")\n    if type(p) is not Policy:\n        raise TypeError("p must be Policy, not %s" % type(p).__name__)\n', '    shellscan._check_str(text, "text")\n    if not isinstance(p, Policy):\n        raise TypeError("p must be Policy, not %s" % type(p).__name__)\n'),
    'N115': ('gates/lib/bashpolicy.py', '    if p.base == "":\n        raise TypeError("Policy.base must be a non-empty str")\n', '    if False:\n        raise TypeError("Policy.base must be a non-empty str")\n'),
    'N116': ('gates/lib/bashpolicy.py', '    return ["FAIL hook.bash.config: %s; no %s runs until the config loads; fix the config file, or %s"\n            % (safe_text(p.cfg_error), what, _BANG)] if p.cfg_error is not None else []\n', '    return []\n'),
    # --- base_refusals (plan :3775-3777; Q-B3plan-3 (a), Q10 (a))
    'N23a': ('gates/lib/bashpolicy.py', 'BASE_WORDS = ("commit", "merge", "pull", "rebase", "cherry-pick", "revert", "am", "reset")', 'BASE_WORDS = ("merge", "pull", "rebase", "cherry-pick", "revert", "am", "reset")'),
    'N23b': ('gates/lib/bashpolicy.py', 'BASE_WORDS = ("commit", "merge", "pull", "rebase", "cherry-pick", "revert", "am", "reset")', 'BASE_WORDS = ("commit", "pull", "rebase", "cherry-pick", "revert", "am", "reset")'),
    'N23c': ('gates/lib/bashpolicy.py', 'BASE_WORDS = ("commit", "merge", "pull", "rebase", "cherry-pick", "revert", "am", "reset")', 'BASE_WORDS = ("commit", "merge", "rebase", "cherry-pick", "revert", "am", "reset")'),
    'N23d': ('gates/lib/bashpolicy.py', 'BASE_WORDS = ("commit", "merge", "pull", "rebase", "cherry-pick", "revert", "am", "reset")', 'BASE_WORDS = ("commit", "merge", "pull", "cherry-pick", "revert", "am", "reset")'),
    'N23e': ('gates/lib/bashpolicy.py', 'BASE_WORDS = ("commit", "merge", "pull", "rebase", "cherry-pick", "revert", "am", "reset")', 'BASE_WORDS = ("commit", "merge", "pull", "rebase", "revert", "am", "reset")'),
    'N23f': ('gates/lib/bashpolicy.py', 'BASE_WORDS = ("commit", "merge", "pull", "rebase", "cherry-pick", "revert", "am", "reset")', 'BASE_WORDS = ("commit", "merge", "pull", "rebase", "cherry-pick", "am", "reset")'),
    'N23g': ('gates/lib/bashpolicy.py', 'BASE_WORDS = ("commit", "merge", "pull", "rebase", "cherry-pick", "revert", "am", "reset")', 'BASE_WORDS = ("commit", "merge", "pull", "rebase", "cherry-pick", "revert", "reset")'),
    'N23h': ('gates/lib/bashpolicy.py', 'BASE_WORDS = ("commit", "merge", "pull", "rebase", "cherry-pick", "revert", "am", "reset")', 'BASE_WORDS = ("commit", "merge", "pull", "rebase", "cherry-pick", "revert", "am")'),
    'N24': ('gates/lib/bashpolicy.py', '    if call.sub == "pull" and args == ["--ff-only"]:\n        return []\n', '    if False:\n        return []\n'),
    'N25': ('gates/lib/bashpolicy.py', '(call.sub == "pull" and args == ["--ff-only", remote, p.base])', '(call.sub == "pull" and args[:1] == ["--ff-only"])'),
    'N26': ('gates/lib/bashpolicy.py', '(call.sub == "merge" and args == ["--ff-only", "%s/%s" % (remote, p.base)])', '(call.sub == "merge" and args[:1] == ["--ff-only"])'),
    # dropped N27: :84.1 and line 100 (call at gates/lib/bashpolicy.py:1319, not a condition or guard)
    'N28': ('gates/lib/bashpolicy.py', '    if call.expansion_words or call.sub not in ("pull", "merge") or not args or args[0] != "--ff-only":\n', '    if call.sub not in ("pull", "merge") or not args or args[0] != "--ff-only":\n'),
    'N117': ('gates/lib/bashpolicy.py', '    if call.sub != "commit" and p.cfg_error is not None:\n', '    if p.cfg_error is not None:\n'),
    'N118': ('gates/lib/bashpolicy.py', '    if remote and ((call.sub == "pull"', '    if ((call.sub == "pull"'),
    'N119': ('gates/lib/bashpolicy.py', '    if not _on_base(p):\n        return []\n', '    if _on_base(p):\n        return []\n'),
    'N120': ('gates/lib/bashpolicy.py', '    except GateError as e:\n        return ["FAIL hook.bash.base.checked-out: %s; %s" % (safe_text(e), _WAY)]\n', '    except GateError:\n        return []\n'),
    'N121': ('gates/lib/bashpolicy.py', '    line = "FAIL hook.bash.base.checked-out: %s is checked out; work on a branch and open a pull request" % safe_text(p.base)\n', '    line = "FAIL hook.bash.base.checked-out: %s is checked out; work on a branch and open a pull-request" % safe_text(p.base)\n'),
    # --- base_update_refusals (plan :3786; decisions Q11 (b), GP4, GP5)
    'N29': ('gates/lib/bashpolicy.py', '        if not is_git_write("branch", args):\n            return False\n', '        if False:\n            return False\n'),
    'N122': ('gates/lib/bashpolicy.py', '    return word == base or word == "refs/heads/" + base\n', '    return word == base\n'),
    # dropped N123: cut 1 (the `refs/heads/` operand of the condition N122 covers)
    'N30': ('gates/lib/bashpolicy.py', '        letter = "B" if sub == "checkout" else "C"\n', '        letter = "b" if sub == "checkout" else "C"\n'),
    'N31': ('gates/lib/bashpolicy.py', '        letter = "B" if sub == "checkout" else "C"\n', '        letter = "B" if sub == "checkout" else "c"\n'),
    'N124': ('gates/lib/bashpolicy.py', '                if _names_base(w[w.index(letter) + 1:], base):\n                    return True\n', '                if False:\n                    return True\n'),
    'N125': ('gates/lib/bashpolicy.py', '        return forced and any(_names_base(w, base) for w in words)\n', '        return any(_names_base(w, base) for w in words)\n'),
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
    'N136': ('gates/lib/bashpolicy.py', 'UPDATE_WORDS = ("branch", "checkout", "switch", "update-ref", "fetch", "pull", "worktree", "rebase", "symbolic-ref",', 'UPDATE_WORDS = ("branch", "checkout", "switch", "update-ref", "fetch", "worktree", "rebase", "symbolic-ref",'),
    # --- UF-A (the index line names the write)
    'N137': ('gates/lib/bashpolicy.py', '    if sub == "push":   # UF-A', '    if sub is not None:   # UF-A'),
    # dropped N138: one id per distinct message string (the text "refused for a git push" is mutated by N158)
    # --- pre_bash wiring (N72: one per list; the target and the gates)
    # dropped N72a: cut 5 (the whole `_list_lines` call absent is the part 1a red-on-parent run RUN 2 of 3b.3-part1a.txt: 780 tests fail)
    # re-pointed N72b-d (the return line is now two lines: it also adds `ref_refusals`); N72e is new: drops the ref list
    'N72b': ('gates/hooks/pre_bash.py', '    return (push_refusals(command, p, run) + base_refusals(command, p) + base_update_refusals(command, p)\n            + ref_refusals(command, p))\n', '    return (base_refusals(command, p) + base_update_refusals(command, p)\n            + ref_refusals(command, p))\n'),
    'N72c': ('gates/hooks/pre_bash.py', '    return (push_refusals(command, p, run) + base_refusals(command, p) + base_update_refusals(command, p)\n            + ref_refusals(command, p))\n', '    return (push_refusals(command, p, run) + base_update_refusals(command, p)\n            + ref_refusals(command, p))\n'),
    'N72d': ('gates/hooks/pre_bash.py', '    return (push_refusals(command, p, run) + base_refusals(command, p) + base_update_refusals(command, p)\n            + ref_refusals(command, p))\n', '    return (push_refusals(command, p, run) + base_refusals(command, p)\n            + ref_refusals(command, p))\n'),
    'N72e': ('gates/hooks/pre_bash.py', '    return (push_refusals(command, p, run) + base_refusals(command, p) + base_update_refusals(command, p)\n            + ref_refusals(command, p))\n', '    return push_refusals(command, p, run) + base_refusals(command, p) + base_update_refusals(command, p)\n'),
    'N140': ('gates/hooks/pre_bash.py', '        if is_git_write(call.sub, call.args):\n            return []\n        root = _named_top(', '        root = _named_top('),
    'N16': ('gates/hooks/pre_bash.py', '        root = _named_top(ctx, call.argv_C if call.argv_C is not None else scan.cd) or ctx.root\n', '        root = ctx.root\n'),
    'N141': ('gates/hooks/pre_bash.py', '    run = _run_push_gates(ctx) if not earlier else (lambda _root, _updates: Result("hook.bash.gates", []))\n', '    run = _run_push_gates(ctx)\n'),
    'N17': ('gates/hooks/pre_bash.py', 'ln.status == "FAIL" and ln.id == "githooks.pre-push" for ln in status.lines)\n        except GateError:\n            healthy = False\n        if healthy:\n            return Result("hook.bash.gates", [])\n        return githooks.pre_push_result', 'ln.status == "FAIL" and ln.id == "githooks.pre-commit" for ln in status.lines)\n        except GateError:\n            healthy = False\n        if healthy:\n            return Result("hook.bash.gates", [])\n        return githooks.pre_push_result'),
    'N18': ('gates/hooks/pre_bash.py', '        if healthy:\n            return Result("hook.bash.gates", [])\n        return githooks.pre_push_result', '        if not healthy:\n            return Result("hook.bash.gates", [])\n        return githooks.pre_push_result'),
    'N142': ('gates/hooks/pre_bash.py', '            healthy = not any(ln.status == "FAIL" and ln.id == "githooks.pre-push" for ln in status.lines)\n        except GateError:\n            healthy = False\n        if healthy:\n            return Result("hook.bash.gates", [])\n        return githooks.pre_push_result', '            healthy = not any(ln.status == "FAIL" and ln.id == "githooks.pre-push" for ln in status.lines)\n        except GateError:\n            healthy = True\n        if healthy:\n            return Result("hook.bash.gates", [])\n        return githooks.pre_push_result'),
    # re-pointed N143 (merge of main df22e07: Task R3.2 split the commit's target return; a commit returns its root with the context lines)
    'N143': ('gates/hooks/pre_bash.py', '        return lines + _context_lines(ctx, target, warns, p0.state_access), root\n', '        return lines + _context_lines(ctx, target, warns, p0.state_access), None\n'),
    # new N143b (MF-3, F-20261213-7mps): the other half of the split N143 return, the commit-word text whose subcommand is not `commit`
    # (`git push origin main:main commit`, `git branch -f main commit`); root -> None drops the base, push-source and update lines of the lists
    'N143b': ('gates/hooks/pre_bash.py', '    return lines, root\n', '    return lines, None\n'),
    # re-pointed N144 (merge: fix round 8 removed the dead `if call is not None` arm of this call, F-20261205-43fb)
    'N144': ('gates/hooks/pre_bash.py', '        root, fails = target_root(scan, call.argv_C, p0)\n        return lines + fails, root\n', '        root, fails = target_root(scan, call.argv_C, p0)\n        return lines + fails, None\n'),
    # --- part 1b: the ref list. Text and the words it reads (REF_WORDS, LIST_SUBS), the character classes of a group name
    'N161': ('gates/lib/bashpolicy.py', 'REF_LINE = "FAIL hook.bash.ref: this agent works only on %s; " + _WAY', 'REF_LINE = "FAIL hook.bash.ref: this agent works on %s; " + _WAY'),
    'N162': ('gates/lib/bashpolicy.py', 'and none is recorded; " + _WAY', 'and none recorded; " + _WAY'),
    # N163, N165, N166 re-pointed by narrowing round B (F-20261210-zfmb: the second "symbolic-ref" literal is gone from REF_WORDS), and
    # again by part 1c-A (F-20261210-yvhk: the comment moved above the line; the tuple is followed by the action words, one line reason)
    'N163': ('gates/lib/bashpolicy.py', '("branch", "checkout", "switch", "fetch") + tuple(dict', '("checkout", "switch", "fetch") + tuple(dict'),
    # dropped N164: cut 1 (`checkout` shares its chain branch with `switch`, N165)
    'N165': ('gates/lib/bashpolicy.py', '("branch", "checkout", "switch", "fetch") + tuple(dict', '("branch", "checkout", "fetch") + tuple(dict'),
    'N166': ('gates/lib/bashpolicy.py', '("branch", "checkout", "switch", "fetch") + tuple(dict', '("branch", "checkout", "switch") + tuple(dict'),
    # dropped N167 (F-20261210-zfmb): equivalent, `symbolic-ref` is a member of GIT_WRITES (bashpolicy.py:28), so REF_WORDS held it twice; the duplicate literal is removed
    'N168': ('gates/lib/bashpolicy.py', 'LIST_SUBS = frozenset(PUSH_WORDS + BASE_WORDS + UPDATE_WORDS + REF_WORDS + ("remote",))', 'LIST_SUBS = frozenset(PUSH_WORDS + BASE_WORDS + UPDATE_WORDS + ("remote",))'),
    'N170': ('gates/lib/bashpolicy.py', '_G_REST = _G_FIRST | frozenset("-")', '_G_REST = _G_FIRST | frozenset("")'),
    'N172': ('gates/lib/bashpolicy.py', '_BRANCH_LONG = frozenset(("--list", "--all",', '_BRANCH_LONG = frozenset(("--all",'),
    # --- _ref_state: a record that cannot be read or has the wrong shape reads as none (fail closed, row ET10)
    'N175': ('gates/lib/bashpolicy.py', '    if type(got) is not tuple or len(got) != 3:\n        return None\n', '    if len(got) != 3:\n        return None\n'),
    'N177': ('gates/lib/bashpolicy.py', '    if type(record) is not tuple or len(record) != 4 or type(record[0]) is not str or type(record[3]) is not str:\n', '    if len(record) != 4 or type(record[0]) is not str or type(record[3]) is not str:\n'),
    'N178': ('gates/lib/bashpolicy.py', '    if type(record) is not tuple or len(record) != 4 or type(record[0]) is not str or type(record[3]) is not str:\n', '    if type(record) is not tuple or type(record[0]) is not str or type(record[3]) is not str:\n'),
    # dropped N179: cut 1 (the exact type of record[0]: the same statement as N177 and N178; ET10 is one row)
    # dropped N180: cut 1 (the exact type of record[3]: the same statement as N177 and N178; ET10 is one row)
    # dropped N181: :84.1 and line 100 (constant at gates/lib/bashpolicy.py:1566, not a condition or guard)
    # --- _plain_words and _fetch_destination (rows RF22, RF31)
    'N182': ('gates/lib/bashpolicy.py', '        elif after or word[:1] != "-" or word == "-":\n            out.append(word)\n', '        elif after or word[:1] != "-":\n            out.append(word)\n'),
    # dropped N184: cut 4 (the `--` word of `_plain_words` is enumerated by RefGrammarTest's generated member tests)
    'N185': ('gates/lib/bashpolicy.py', '        elif word in values:\n            skip = True\n', '        elif False:\n            skip = True\n'),
    # dropped N186: :84.1 and line 100 (call at gates/lib/bashpolicy.py:1588, not a condition or guard)
    'N187': ('gates/lib/bashpolicy.py', 'if word.partition(":")[2] != "":', 'if word.partition(":")[2] == "":'),
    # --- _branch_refused: the closed grammar of `git branch` (rows RF13-RF16)
    'N190': ('gates/lib/bashpolicy.py', '            if name in ("--delete", "--move", "--copy"):\n', '            if False:\n'),
    'N191': ('gates/lib/bashpolicy.py', '            if name in ("--delete", "--move", "--copy"):\n', '            if name in ("--delete", "--move"):\n'),
    'N192': ('gates/lib/bashpolicy.py', '            elif name in ("--force", "--track", "--no-track"):\n', '            elif name in ("--force", "--no-track"):\n'),
    'N193': ('gates/lib/bashpolicy.py', '            elif name in _BRANCH_LONG or name in _BRANCH_FILTERS:\n', '            elif name in _BRANCH_LONG:\n'),
    'N195': ('gates/lib/bashpolicy.py', '                skip = name in _BRANCH_FILTERS and not eq\n', '                skip = name in _BRANCH_FILTERS\n'),
    'N196': ('gates/lib/bashpolicy.py', '            else:\n                return True\n        else:\n            for ch in word[1:]:\n', '            else:\n                pass\n        else:\n            for ch in word[1:]:\n'),
    'N197': ('gates/lib/bashpolicy.py', '                if ch in "dDmMcC":\n', '                if ch in "dmMcC":\n'),
    # dropped N198: cut 4 (the short letters are enumerated by RefGrammarTest's generated long/short agreement test; N197 is the one id)
    'N200': ('gates/lib/bashpolicy.py', '                elif ch == "l":\n                    listing = True\n', '                elif False:\n                    listing = True\n'),
    'N201': ('gates/lib/bashpolicy.py', '                elif ch not in "arvqi":\n', '                elif ch not in "arvqio":\n'),
    'N203': ('gates/lib/bashpolicy.py', '        return any(name != r for name in (names[:1] if mode == "force" else names))\n', '        return any(name == r for name in (names[:1] if mode == "force" else names))\n'),
    'N204': ('gates/lib/bashpolicy.py', '    return bool(names) and not listing\n', '    return not listing\n'),
    'N205': ('gates/lib/bashpolicy.py', '    return bool(names) and not listing\n', '    return bool(names)\n'),
    # --- _switch_refused (rows RF9-RF12)
    'N206': ('gates/lib/bashpolicy.py', '    if is_git_write(sub, args):\n        return True\n    words: list = []\n', '    if False:\n        return True\n    words: list = []\n'),
    'N207': ('gates/lib/bashpolicy.py', '        if word == "--":\n            return False\n', '        if word == "--":\n            return True\n'),
    'N209': ('gates/lib/bashpolicy.py', '    return bool(words) and words != [r]\n', '    return bool(words) and words != []\n'),
    # --- _less_destination_ok (row RF19, decision Q13 (a))
    'N211': ('gates/lib/bashpolicy.py', '        if default not in (None, "simple", "upstream", "current"):\n', '        if default not in ("simple", "upstream", "current"):\n'),
    # dropped N213: cut 1 (the `upstream` operand of the tuple condition N211 and N214 cover)
    'N214': ('gates/lib/bashpolicy.py', '        if default not in (None, "simple", "upstream", "current"):\n', '        if default not in (None, "simple", "upstream"):\n'),
    'N216': ('gates/lib/bashpolicy.py', '            if merge is not None and merge not in (r, "refs/heads/" + r):\n', '            if merge is not None and merge not in (r,):\n'),
    'N217': ('gates/lib/bashpolicy.py', '            if merge is not None and merge not in (r, "refs/heads/" + r):\n', '            if merge not in (r, "refs/heads/" + r):\n'),
    'N218': ('gates/lib/bashpolicy.py', '        for remote in _remotes(p):\n            if _config(p, "remote.%s.push" % remote) is not None or _config(p, "remote.%s.mirror" % remote) is not None:\n                return False\n', '        for remote in _remotes(p):\n            if _config(p, "remote.%s.mirror" % remote) is not None:\n                return False\n'),
    'N219': ('gates/lib/bashpolicy.py', '        for remote in _remotes(p):\n            if _config(p, "remote.%s.push" % remote) is not None or _config(p, "remote.%s.mirror" % remote) is not None:\n                return False\n', '        for remote in _remotes(p):\n            if _config(p, "remote.%s.push" % remote) is not None:\n                return False\n'),
    'N220': ('gates/lib/bashpolicy.py', '                return False\n    except GateError:\n        return False\n    return True\n', '                return False\n    except GateError:\n        return True\n    return True\n'),
    # --- _push_ref_refused (rows RF17-RF20)
    'N221': ('gates/lib/bashpolicy.py', '    if modes or unknown or "--tags" in args or "--follow-tags" in args:\n', '    if unknown or "--tags" in args or "--follow-tags" in args:\n'),
    'N222': ('gates/lib/bashpolicy.py', '    if modes or unknown or "--tags" in args or "--follow-tags" in args:\n', '    if modes or "--tags" in args or "--follow-tags" in args:\n'),
    'N223': ('gates/lib/bashpolicy.py', '    if modes or unknown or "--tags" in args or "--follow-tags" in args:\n', '    if modes or unknown or "--follow-tags" in args:\n'),
    # dropped N224: cut 1 (`--follow-tags`: the same condition as N223, `--tags`)
    'N225': ('gates/lib/bashpolicy.py', '        return not deletion and not _less_destination_ok(p, r)\n', '        return not _less_destination_ok(p, r)\n'),
    'N227': ('gates/lib/bashpolicy.py', '        if spec[:1] == "^" or "*" in spec:', '        if "*" in spec:'),
    'N228': ('gates/lib/bashpolicy.py', '        if spec[:1] == "^" or "*" in spec:', '        if spec[:1] == "^":'),
    # dropped N230: cut 1 (the `@` operand of the destination condition N231/N232 cover)
    'N231': ('gates/lib/bashpolicy.py', '        if dst != r and dst != "refs/heads/" + r:\n', '        if dst != r:\n'),
    'N232': ('gates/lib/bashpolicy.py', '        if dst != r and dst != "refs/heads/" + r:\n', '        if dst != "refs/heads/" + r:\n'),
    # --- _group_branch_ok (rows RF24-RF30; the group-name characters are enumerated by RF27's generated class: one id per condition, cut 4)
    'N233': ('gates/lib/bashpolicy.py', '    if role != "stream_controller" or len(parts) != 3 or parts[2] != "main":\n', '    if len(parts) != 3 or parts[2] != "main":\n'),
    # dropped N234: cut 1 (`len(parts) != 3`: the same RF24 rows as N233 and N235)
    'N235': ('gates/lib/bashpolicy.py', '    if role != "stream_controller" or len(parts) != 3 or parts[2] != "main":\n', '    if role != "stream_controller" or len(parts) != 3:\n'),
    # dropped N237: unreachable (`args[0] != "add"` of `_group_branch_ok` removed: its only caller checks `args[:1] == ["add"]`; review B F5)
    'N239': ('gates/lib/bashpolicy.py', 'if len(args) not in (4, 5) or args[1] != "-b" or args[3][:1] == "-"', 'if len(args) not in (4, 5) or args[1] != "-b"'),
    'N240': ('gates/lib/bashpolicy.py', ' or (len(args) == 5 and args[4][:1] == "-"):   # args[0] is "add"\n', ':   # args[0] is "add"\n'),
    'N241': ('gates/lib/bashpolicy.py', '    return (args[2].startswith(prefix) and g != "main" and g[:1] in _G_FIRST and all(ch in _G_REST for ch in g))\n', '    return (g != "main" and g[:1] in _G_FIRST and all(ch in _G_REST for ch in g))\n'),
    'N242': ('gates/lib/bashpolicy.py', '    return (args[2].startswith(prefix) and g != "main" and g[:1] in _G_FIRST and all(ch in _G_REST for ch in g))\n', '    return (args[2].startswith(prefix) and g[:1] in _G_FIRST and all(ch in _G_REST for ch in g))\n'),
    'N243': ('gates/lib/bashpolicy.py', '    return (args[2].startswith(prefix) and g != "main" and g[:1] in _G_FIRST and all(ch in _G_REST for ch in g))\n', '    return (args[2].startswith(prefix) and g != "main" and all(ch in _G_REST for ch in g))\n'),
    'N244': ('gates/lib/bashpolicy.py', '    return (args[2].startswith(prefix) and g != "main" and g[:1] in _G_FIRST and all(ch in _G_REST for ch in g))\n', '    return (args[2].startswith(prefix) and g != "main" and g[:1] in _G_FIRST)\n'),
    # --- the chain of ref_refusals
    'N245': ('gates/lib/bashpolicy.py', '    _check_list_args(text, p)\n    call, lines = _reach(text, p, REF_WORDS)\n', '    call, lines = _reach(text, p, REF_WORDS)\n'),
    'N246': ('gates/lib/bashpolicy.py', '    if p.agent_key == "session":\n        return []\n    sub, args = call.sub, call.args\n', '    if False:\n        return []\n    sub, args = call.sub, call.args\n'),
    'N248': ('gates/lib/bashpolicy.py', '    if is_git_write(sub, args):   # a recorded', '    if False:   # a recorded'),
    'N249': ('gates/lib/bashpolicy.py', '            away = worktrees.bound_branch(p.root) != r\n', '            away = worktrees.bound_branch(p.root) == r\n'),
    # dropped N250: :84.1 and line 100 (constant at gates/lib/bashpolicy.py:1725, not a condition or guard)
    'N252': ('gates/lib/bashpolicy.py', '    if sub in ("update-ref", "tag"):\n', '    if sub in ("tag",):\n'),
    'N253': ('gates/lib/bashpolicy.py', '    if sub in ("update-ref", "tag"):\n', '    if sub in ("update-ref",):\n'),
    'N254': ('gates/lib/bashpolicy.py', '        refused = args[:1] == ["add"] and not _group_branch_ok(role, r, args)\n', '        refused = not _group_branch_ok(role, r, args)\n'),
    'N256': ('gates/lib/bashpolicy.py', '        refused = len(_plain_words(args, _REBASE_VALUES)) >= 2\n', '        refused = len(_plain_words(args, _REBASE_VALUES)) >= 3\n'),
    'N257': ('gates/lib/bashpolicy.py', '        refused = _plain_words(args)[:1] == ["branch"]\n', '        refused = _plain_words(args)[:1] == ["pop"]\n'),
    'N258': ('gates/lib/bashpolicy.py', '        refused = len(_plain_words(args)) >= 2 or "-d" in args or "--delete" in args\n', '        refused = len(_plain_words(args)) >= 3 or "-d" in args or "--delete" in args\n'),
    'N259': ('gates/lib/bashpolicy.py', '        refused = len(_plain_words(args)) >= 2 or "-d" in args or "--delete" in args\n', '        refused = len(_plain_words(args)) >= 2 or "--delete" in args\n'),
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
    'F1-1': ('gates/lib/bashpolicy.py', '    if p.branch == "":   # row ET5', '    if False:   # row ET5'),
    'F1-2': ('gates/lib/bashpolicy.py', '"Policy.branch must be None or a non-empty str"', '"Policy.branch must be a str"'),
    'F1-3': ('gates/lib/bashpolicy.py', '    if isinstance(run_gates, _CALLABLE_WRAPPERS):   # row ET3, A2', '    if isinstance(None, _CALLABLE_WRAPPERS):   # row ET3, A2'),
    'F1-4': ('gates/lib/bashpolicy.py', '        if n == 0 and x[:1] != "^" and "*" not in x and x.count(":") > 1:', '        if x[:1] != "^" and "*" not in x and x.count(":") > 1:'),
    'F1-5': ('gates/lib/bashpolicy.py', 'and x.count(":") > 1:   # review A F4', 'and x.count(":") > 2:   # review A F4'),
    'F1-6': ('gates/lib/bashpolicy.py', '(a URL with a port); push to a configured remote name"', '(a URL); push to a configured remote name"'),
    'F1-7': ('gates/lib/bashpolicy.py', '        if n == 0 and x[:1] != "^" and "*" not in x and x.count(":") > 1:', '        if n == 0 and x[:1] != "^" and x.count(":") > 1:'),
    'F1-8': ('gates/lib/bashpolicy.py', '    if key not in cache:\n', '    if True:\n'),
    'F1-9': ('gates/lib/bashpolicy.py', '    if error is not None:\n        raise error\n', '    if False:\n        raise error\n'),
    'F1-10': ('gates/lib/bashpolicy.py', '    if type(tops) is not frozenset or any(type(top) is not str for top in tops):\n', '    if any(type(top) is not str for top in tops):\n'),
    'F1-11': ('gates/lib/bashpolicy.py', '    if type(tops) is not frozenset or any(type(top) is not str for top in tops):\n', '    if type(tops) is not frozenset:\n'),
    'F1-12': ('gates/lib/bashpolicy.py', '    if type(fails) is not list or any(type(fail) is not str for fail in fails):\n', '    if False:\n'),
    'F1-13': ('gates/lib/bashpolicy.py', '        if any(_names_base(w, base) or _long_option(w, "--stdin") for w in args):\n', '        if any(_names_base(w, base) for w in args):\n'),
    'F1-14': ('gates/lib/bashpolicy.py', '        return on_base and "--no-deref" not in args and any(', '        return "--no-deref" not in args and any('),
    'F1-15': ('gates/lib/bashpolicy.py', '        return on_base and "--no-deref" not in args and any(', '        return on_base and any('),
    'F1-16': ('gates/lib/bashpolicy.py', 'any(w in ("HEAD", "@") for w in args)', 'any(w in ("HEAD",) for w in args)'),
    'F1-17': ('gates/lib/bashpolicy.py', '    if sub == "fast-import":\n        return True\n', '    if sub == "fast-import":\n        return False\n'),
    'F1-18': ('gates/lib/bashpolicy.py', '        if "--" not in args:\n            return True\n', '        if "--" not in args:\n            return False\n'),
    'F1-19': ('gates/lib/bashpolicy.py', '        if not refs:   # no ref named: git rewrites HEAD\n            return on_base\n', '        if not refs:   # no ref named: git rewrites HEAD\n            return False\n'),
    'F1-20': ('gates/lib/bashpolicy.py', 'or _fold(ref) == "heads/" + _fold(base))', ')'),
    'F1-21': ('gates/lib/bashpolicy.py', '(on_base if ref in ("HEAD", "@") else', '(False if ref in ("HEAD", "@") else'),
    'F1-22': ('gates/lib/bashpolicy.py', 'word != "" and word[:1] not in "-./" and ".." not in word and', 'word != "" and word[:1] not in "-./" and'),
    'F1-23': ('gates/lib/bashpolicy.py', 'frozenset("._/-")', 'frozenset("._/")'),
    'F1-24': ('gates/lib/bashpolicy.py', '        return (any(_names_base(w, base) for w in words) or any(_long_option(w, "--update-refs") for w in args)\n                or _rebase_updates_refs(p))', '        return (any(_names_base(w, base) for w in words)\n                or _rebase_updates_refs(p))'),
    'F1-25': ('gates/lib/bashpolicy.py', '        return (any(_names_base(w, base) for w in words) or any(_long_option(w, "--update-refs") for w in args)\n                or _rebase_updates_refs(p))', '        return (any(_names_base(w, base) for w in words) or any(_long_option(w, "--update-refs") for w in args))'),
    'F1-26': ('gates/lib/bashpolicy.py', '    if sub == "pull" and (any(_long_option(w, "--update-refs") for w in args)\n                          or (not _ff_only_pull(args, p) and _rebase_updates_refs(p))):', '    if sub == "pull" and any(_long_option(w, "--update-refs") for w in args):'),
    'F1-27': ('gates/lib/bashpolicy.py', '    except GateError:\n        return True\n    return value is not None', '    except GateError:\n        return False\n    return value is not None'),
    'F1-28': ('gates/lib/bashpolicy.py', 'not in ("false", "no", "off", "0")', 'not in ("false", "no", "off")'),
    'F1-29': ('gates/lib/bashpolicy.py', '(on_base and renames and len(words) == 1)', '(on_base and renames and len(words) >= 1)'),
    'F1-30': ('gates/lib/bashpolicy.py', 'any(_long_option(w, "--move") or (w[:2]', 'any((w[:2]'),
    'F1-31': ('gates/lib/bashpolicy.py', '                if create and eq and _names_base(value, base):', '                if False:'),
    'F1-32': ('gates/lib/bashpolicy.py', '    return word[:2] == "--" and name != "" and full[2:].startswith(name)', '    return word[:2] == "--" and full[2:].startswith(name)'),
    'N169': ('gates/lib/bashpolicy.py', '_G_FIRST = frozenset("abcdefghijklmnopqrstuvwxyz0123456789")', '_G_FIRST = frozenset("abcdefghijklmnopqrstuvwxy0123456789")'),
    'N171': ('gates/lib/bashpolicy.py', '_BRANCH_FILTERS = frozenset(("--contains", "--no-contains",', '_BRANCH_FILTERS = frozenset(("--contains",'),
    'N173': ('gates/lib/bashpolicy.py', '_BRANCH_LISTING = frozenset(("--list", "--show-current", "--contains", "--no-contains",', '_BRANCH_LISTING = frozenset(("--list", "--show-current", "--contains",'),
    'N174': ('gates/lib/bashpolicy.py', '"-x", "--exec", "-C", "--whitespace"))', '"-x", "-C", "--whitespace"))'),
    'N262': ('gates/lib/bashpolicy.py', '                elif ch not in "arvqi":\n', '                elif ch not in "arvq":\n'),
    # dropped (fix round 1): N135 (the operand `call.sub not in UPDATE_WORDS` removed: every subcommand `_update_hit` accepts is in
    # UPDATE_WORDS); N111 (equivalent: a GitCall with a not-git line has `sub is None`, probe in the transcript); N139 (equivalent:
    # `call` is None for a text that is not plain, so `not scan.plain or call is None` equals `call is None`, probe in the transcript)
    # --- fix round 2 (F-20261210-yk69, -c9e9, -imfa, -s3k4, -qdry): ids F2-n. Re-pointed to the new text: B3-N2, N12, N13, N33, N77,
    # N119, N129, F1-20, F1-26. Equivalent, not written: `spec[1:]` of the `+` strip in `_fetch_config_hit` (the destination after
    # the colon is the same), the `GateError` -> False of `_ff_only_pull` (the fetch read of the same call fails with it). The
    # four conditions this comment called equivalent until narrowing round B (delta review 3A F-D) are not, and have ids NB-1 ..
    # NB-5 below: `_ff_only_pull`'s `args[1][:1] == "-"`, the `break` of `_fetch_sources` (and its `sub != "remote"` guard), and the
    # fold of `_on_base`.
    'F2-1': ('gates/lib/bashpolicy.py', '    return _strip_ref(_fold(name)) == _fold(base)\n', '    return _strip_ref(name) == base\n'),
    # dropped F2-4: :84.1 and line 100 (call at gates/lib/bashpolicy.py:1330, not a condition or guard)
    'F2-5': ('gates/lib/bashpolicy.py', 'or _fold(ref) == "heads/" + _fold(base))', 'or ref == "heads/" + base)'),
    'F2-6': ('gates/lib/bashpolicy.py', '    if args == ["--ff-only"]:\n        return True\n', '    if args == ["--ff-only"]:\n        return False\n'),
    'F2-8': ('gates/lib/bashpolicy.py', 'or args[1][:1] == "-" or args[2] != p.base:', 'or args[1][:1] == "-":'),
    'F2-9': ('gates/lib/bashpolicy.py', 'if len(args) != 3 or args[0] != "--ff-only"', 'if len(args) < 3 or args[0] != "--ff-only"'),
    'F2-10': ('gates/lib/bashpolicy.py', '    return remote is not None and remote != "" and args[1] == remote\n', '    return remote is not None and remote != ""\n'),
    'F2-11': ('gates/lib/bashpolicy.py', '(not _ff_only_pull(args, p) and _rebase_updates_refs(p))', '_rebase_updates_refs(p)'),
    'F2-12': ('gates/lib/bashpolicy.py', '        return _fetch_config_hit(sub, args, p)\n    if sub == "remote":', '        return False\n    if sub == "remote":'),
    'F2-13': ('gates/lib/bashpolicy.py', '        return (words[:1] == ["update"] or (words[:1]', '        return (False or (words[:1]'),   # re-pointed by narrowing round A: the `update` operand
    'F2-14': ('gates/lib/bashpolicy.py', '    if any(_long_option(w, "--all") or _long_option(w, "--multiple") for w in args) or (sub == "remote" and not words):\n', '    if False:\n'),
    'F2-15': ('gates/lib/bashpolicy.py', ' or (sub == "remote" and not words):\n        return list(remotes)', ':\n        return list(remotes)'),
    # dropped F2-16: :84.1 and line 100 (constant at gates/lib/bashpolicy.py:1389, not a condition or guard)
    'F2-17': ('gates/lib/bashpolicy.py', '    if not resolved and sub != "remote":\n', '    if False:\n'),
    'F2-18': ('gates/lib/bashpolicy.py', 'names.append(tracked if tracked else "origin")', 'names.append("origin")'),
    'F2-19': ('gates/lib/bashpolicy.py', '        elif _VARIABLE.fullmatch(word) is not None:\n', '        elif True:\n'),
    # dropped F2-20: :84.1 and line 100 (call at gates/lib/bashpolicy.py:1401, not a condition or guard)
    'F2-21': ('gates/lib/bashpolicy.py', '        return _is_base(dst, base)\n    fold, fb', '        return dst == base\n    fold, fb'),
    'F2-22': ('gates/lib/bashpolicy.py', '    if fold.startswith(("refs/heads/", "heads/")):\n        return True\n', '    if False:\n        return True\n'),
    'F2-23': ('gates/lib/bashpolicy.py', '    return any(re.fullmatch(', '    return False and any(re.fullmatch('),
    'F2-25': ('gates/lib/bashpolicy.py', '    except GateError:\n        return True\n    return False\n\n\ndef _options(', '    except GateError:\n        return False\n    return False\n\n\ndef _options('),   # re-pointed by narrowing round A (`_options` follows now)
    'F2-26': ('gates/lib/bashpolicy.py', '        if deletes and any(', '        if False and any('),
    'F2-27': ('gates/lib/bashpolicy.py', 'in ("head", "@") for w in args):', 'in ("@",) for w in args):'),
    'F2-28': ('gates/lib/bashpolicy.py', '_fold(w) in ("head", "@")', 'w in ("HEAD", "@")'),
    'F2-29': ('gates/lib/bashpolicy.py', ' or (w[:1] == "-" and w[:2] != "--" and "d" in w) for w in args)', ' for w in args)'),
    'F2-30': ('gates/lib/bashpolicy.py', 'deletes = any(_long_option(w, "--delete") or (', 'deletes = any(False or ('),
    # dropped F2-31: equivalent: "remote" is in REF_WORDS (through WRITE_ACTIONS), so LIST_SUBS is the same frozenset without the explicit entry (probe, both interpreters: LIST_SUBS == frozenset(PUSH_WORDS + BASE_WORDS + UPDATE_WORDS + REF_WORDS) is True)
    'F2-32': ('gates/lib/bashpolicy.py', '    if _names_words(text, ("update", "prune", "add")) or _alias_names(text, p, ("remote",)):', '    if False:'),   # re-pointed by narrowing round A
    'F2-33': ('gates/lib/bashpolicy.py', ' or _alias_names(text, p, ("remote",)):', ':'),
    # dropped F2-G1: :84.1 and line 100 (argument at gates/lib/gitinfo.py:544, not a condition or guard)
    # dropped F2-G2: :84.1 and line 100 (constant at gates/lib/gitinfo.py:549, not a condition or guard)
    'F2-G3': ('gates/lib/gitinfo.py', '        if p.stdout or p.stderr:\n            raise GateError("git config --get-all failed (exit 1)")\n', '        if False:\n            raise GateError("git config --get-all failed (exit 1)")\n'),
    # --- narrowing round A (F-20261210-jtu6 `remote prune`, -fbra `remote add -f --mirror`, -84kc `fetch.all`): ids NA-n, one per
    # guard operand. The unreadable branch of `fetch.all` is `_may_be_true`'s `except GateError` (F1-27, killed by the fetch.all
    # generated cases too). No ids on calls, constants or arguments: the tuple of `_update_words` (re-pointed F2-32 holds its guard).
    'NA-1': ('gates/lib/bashpolicy.py', '    return args[:args.index("--")] if "--" in args else args\n', '    return args[:args.index("--")] if False else args\n'),
    'NA-2': ('gates/lib/bashpolicy.py', '    return any(w == "-n" or _long_option(w, "--dry-run") for w in opts) and not any(', '    return any(False or _long_option(w, "--dry-run") for w in opts) and not any('),
    'NA-3': ('gates/lib/bashpolicy.py', '    return any(w == "-n" or _long_option(w, "--dry-run") for w in opts) and not any(', '    return any(w == "-n" or False for w in opts) and not any('),
    'NA-4': ('gates/lib/bashpolicy.py', ' for w in opts) and not any(w[:3] == "--n" for w in opts)\n', ' for w in opts)\n'),
    'NA-5': ('gates/lib/bashpolicy.py', '    return (any(_long_option(w, "--fetch") or (w[:1]', '    return (any(False or (w[:1]'),
    'NA-6': ('gates/lib/bashpolicy.py', ' or (w[:1] == "-" and w[:2] != "--" and "f" in w) for w in opts)\n', ' or False for w in opts)\n'),
    'NA-7': ('gates/lib/bashpolicy.py', '            and any(_long_option(w, "--mirror") and w.partition("=")[2] != "push" for w in opts))\n', '            and any(True and w.partition("=")[2] != "push" for w in opts))\n'),
    'NA-8': ('gates/lib/bashpolicy.py', '            and any(_long_option(w, "--mirror") and w.partition("=")[2] != "push" for w in opts))\n', '            and any(_long_option(w, "--mirror") and True for w in opts))\n'),
    'NA-9': ('gates/lib/bashpolicy.py', '        if words[:1] == ["add"]:\n            return _add_fetches_mirror(args)\n', '        if False:\n            return _add_fetches_mirror(args)\n'),
    'NA-10': ('gates/lib/bashpolicy.py', '(words[:1] == ["prune"] and not _prune_dry_run(args))) and', '(True and not _prune_dry_run(args))) and'),
    'NA-11': ('gates/lib/bashpolicy.py', '(words[:1] == ["prune"] and not _prune_dry_run(args))) and', '(words[:1] == ["prune"] and True)) and'),
    'NA-12': ('gates/lib/bashpolicy.py', '        if _may_be_true(p, "fetch.all"):\n', '        if False:\n'),
    # --- narrowing round B (delta review 3A F-D, F-20261211-6kbt): ids NB-n, the guard conditions of fix round 2 that had a false
    # "equivalent, not written" reason or no id. Boundary variants (stream-common line 84.2): the `break` of `_fetch_sources` removed
    # (NB-1), broadened to `remote update` (NB-2), broadened to an unresolved word (NB-3); `args[1][:1] == "-"` of `_ff_only_pull`
    # (NB-4); the ASCII fold of `_on_base` (NB-5, its tests are `NarrowBGuardsTest.test_d3_on_base_folds_ascii_case_only` and the
    # CURRENT_FORMS cases).
    'NB-1': ('gates/lib/bashpolicy.py', '        if resolved and sub != "remote":\n            break\n', '        if False:\n            break\n'),
    'NB-2': ('gates/lib/bashpolicy.py', '        if resolved and sub != "remote":\n            break\n', '        if resolved:\n            break\n'),
    'NB-3': ('gates/lib/bashpolicy.py', '        if resolved and sub != "remote":\n            break\n', '        if sub != "remote":\n            break\n'),
    'NB-4': ('gates/lib/bashpolicy.py', ' or args[1][:1] == "-" or args[2] != p.base:', ' or args[2] != p.base:'),
    'NB-5': ('gates/lib/bashpolicy.py', '    return p.branch is not None and _fold(p.branch) == _fold(p.base)\n', '    return p.branch is not None and p.branch == p.base\n'),
    # --- part 1c-A: the gh list (`_gh_named`, `gh_refusals`, its seven lines), the REF_WORDS additions (F-20261210-yvhk) and the hook
    # wiring; every id is killed by tests/test_hook_bash_rules.py (GhListTest, GhHookTest, YvhkHookTest, YvhkLibraryTest), GH-35..37 also
    # by tests/test_bashpolicy.py (`test_rw_ref_words_membership`).
    # GH-1..GH-6: the trigger `_gh_named` (R-GH, each operand and both views)
    'GH-1': ('gates/lib/bashpolicy.py', '        if "gh" in toks and ("api" in toks or', '        if True and ("api" in toks or'),
    'GH-2': ('gates/lib/bashpolicy.py', '("api" in toks or "alias" in toks', '(False or "alias" in toks'),
    'GH-3': ('gates/lib/bashpolicy.py', 'or "alias" in toks or {"pr", "merge"}', 'or False or {"pr", "merge"}'),
    'GH-4': ('gates/lib/bashpolicy.py', '{"pr", "merge"} <= toks', '{"pr"} <= toks'),
    'GH-5': ('gates/lib/bashpolicy.py', '{"repo", "sync"} <= toks', '{"repo"} <= toks'),
    # GH-6 re-pointed (hk22-fr F1, x6r7): `_gh_named` now reads the pairs of `_nested_views`; the mutant still drops the quote-removed view (`pair[:1]`) of every text
    # GH-6 re-pointed again (hk22-fc, bdzp): the loop text moved into the `sets` list (the stdin union of every view is added after it, the red-on-parent run covers that condition); the mutant is the same
    'GH-6': ('gates/lib/bashpolicy.py', '    sets = [set(_runs(_fold(view))) for pair in views for view in pair]\n', '    sets = [set(_runs(_fold(view))) for pair in views for view in pair[:1]]\n'),
    # GH-7..GH-12: the not-plain, program and shell refusals of `gh_refusals` (GT1-GT3, GT6)
    'GH-7': ('gates/lib/bashpolicy.py', '    if not _gh_named(text):\n        return []\n', '    if False:\n        return []\n'),
    'GH-8': ('gates/lib/bashpolicy.py', '    if not scan.plain:\n        return [GH_COMPOUND % safe_text(scan.reason)]\n', '    if False:\n        return [GH_COMPOUND % safe_text(scan.reason)]\n'),
    'GH-9': ('gates/lib/bashpolicy.py', '    if argv and _basename(argv[0]) == "env":\n        argv, _operands, refused', '    if argv and _basename(argv[0]) != "env":\n        argv, _operands, refused'),
    'GH-10': ('gates/lib/bashpolicy.py', '    if refused or not argv:\n        return [GH_NOT_GH]\n', '    if not argv:\n        return [GH_NOT_GH]\n'),
    'GH-11': ('gates/lib/bashpolicy.py', '    if _basename(argv[0]) in _SHELLS:\n', '    if False:\n'),
    'GH-12': ('gates/lib/bashpolicy.py', '    if _basename(argv[0]) != "gh":\n        return [GH_NOT_GH]\n', '    if _basename(argv[0]) == "gh":\n        return [GH_NOT_GH]\n'),
    # GH-13..GH-18: an option before the subcommand (GT5, decision Q16 (i) (a)), each operand
    'GH-13': ('gates/lib/bashpolicy.py', '    if group[:1] == "-" or (group in ("pr", "repo", "alias") and action[:1] == "-"):', '    if (group in ("pr", "repo", "alias") and action[:1] == "-"):'),
    'GH-14': ('gates/lib/bashpolicy.py', '    if group[:1] == "-" or (group in ("pr", "repo", "alias") and action[:1] == "-"):', '    if group[:1] == "-":'),
    'GH-15': ('gates/lib/bashpolicy.py', 'group in ("pr", "repo", "alias") and action[:1]', 'group in ("repo", "alias") and action[:1]'),
    'GH-16': ('gates/lib/bashpolicy.py', 'group in ("pr", "repo", "alias") and action[:1]', 'group in ("pr", "alias") and action[:1]'),
    'GH-17': ('gates/lib/bashpolicy.py', 'group in ("pr", "repo", "alias") and action[:1]', 'group in ("pr", "repo") and action[:1]'),
    'GH-18': ('gates/lib/bashpolicy.py', 'in ("pr", "repo", "alias") and action[:1] == "-"):', 'in ("pr", "repo", "alias") and True):'),
    # GH-20..GH-26: the word pairs of the three rules (`pr merge`, `repo sync`, `alias set|import`), each operand (GH-19, the `api` stub dispatch,
    # is removed by part 1c-B: `gh api` has its own ids GA-1 .. GA-25 below; GH-33, the text of the stub constant, is removed with it)
    'GH-20': ('gates/lib/bashpolicy.py', '    if group == "pr" and action == "merge":\n', '    if group == "pr":\n'),
    'GH-21': ('gates/lib/bashpolicy.py', '    if group == "pr" and action == "merge":\n', '    if action == "merge":\n'),
    'GH-22': ('gates/lib/bashpolicy.py', '    if group == "repo" and action == "sync":\n', '    if group == "repo":\n'),
    'GH-23': ('gates/lib/bashpolicy.py', '    if group == "repo" and action == "sync":\n', '    if action == "sync":\n'),
    'GH-24': ('gates/lib/bashpolicy.py', '    if group == "alias" and action in ("set", "import"):\n', '    if action in ("set", "import"):\n'),
    'GH-25': ('gates/lib/bashpolicy.py', '    if group == "alias" and action in ("set", "import"):\n', '    if group == "alias" and action in ("set",):\n'),
    'GH-26': ('gates/lib/bashpolicy.py', '    if group == "alias" and action in ("set", "import"):\n', '    if group == "alias" and action in ("import",):\n'),
    # GH-27..GH-34: one id per line (the seven texts and the shell reason)
    'GH-27': ('gates/lib/bashpolicy.py', 'GH_COMPOUND = "FAIL hook.bash.compound: gh runs as its own command (%s); "', 'GH_COMPOUND = "FAIL hook.bash.compound: gh runs by itself (%s); "'),
    'GH-28': ('gates/lib/bashpolicy.py', 'GH_NOT_GH = "FAIL hook.bash.not-gh: the program is not gh; "', 'GH_NOT_GH = "FAIL hook.bash.not-gh: the program is not the gh; "'),
    'GH-29': ('gates/lib/bashpolicy.py', 'GH_OPTION = "FAIL hook.bash.not-gh: a gh option before the subcommand is refused; "', 'GH_OPTION = "FAIL hook.bash.not-gh: a gh option before the subcommand; "'),
    'GH-30': ('gates/lib/bashpolicy.py', 'GH_SYNC = "FAIL hook.bash.gh-sync: gh repo sync can update the base branch on the host; "', 'GH_SYNC = "FAIL hook.bash.gh-sync: gh repo sync can update the base branch; "'),
    'GH-31': ('gates/lib/bashpolicy.py', 'GH_ALIAS = "FAIL hook.bash.gh-alias: gh alias set and gh alias import can hide a pull-request merge; "', 'GH_ALIAS = "FAIL hook.bash.gh-alias: gh alias set can hide a pull-request merge; "'),
    'GH-34': ('gates/lib/bashpolicy.py', '_NOT_GH = "the program is not gh"', '_NOT_GH = "the program is not git"'),
    # GH-35, GH-36: REF_WORDS (F-20261210-yvhk): the two sources of the added words
    'GH-35': ('gates/lib/bashpolicy.py', 'dict.fromkeys(tuple(WRITE_ACTIONS) + tuple(WRITE_UNLESS))', 'dict.fromkeys(tuple(WRITE_UNLESS))'),
    'GH-36': ('gates/lib/bashpolicy.py', 'dict.fromkeys(tuple(WRITE_ACTIONS) + tuple(WRITE_UNLESS))', 'dict.fromkeys(tuple(WRITE_ACTIONS))'),
    # dropped GH-37: non-condition statement (line 100; N167 precedent) (review 4B F4, F-20261212-bgjq: the dedupe changes no verdict)
    # GH-38: the wiring (WH1, WH7)
    # re-pointed by MF-2 (F-20261213-83zn, :76): `_gh_lines` now gets the call's one state-access callable as its third argument
    'GH-38': ('gates/hooks/pre_bash.py', '    deny += _gh_lines(ctx, command, access)', '    pass'),
    # part 1c-B, `gh pr merge` (`_merge_args_reason`, `_merge_line`; GM-1..GM-22), every id on a guard condition: GM-1, GM-2 the sha
    # option (repeat, no value), GM-3..GM-5 the sha shape (full match, case, length), GM-6, GM-7 the repeat and the missing value of
    # the other options, GM-8 an unknown option, GM-9..GM-11 the selector (count, empty), GM-12, GM-13 the two required options,
    # GM-14 host mode, GM-15..GM-17 the config error, GM-18..GM-22 the option classes (the `=` form, flags, value options).
    # GH-32 (the stub line's text) is removed: the stub no longer exists.
    'GM-1': ('gates/lib/bashpolicy.py', '            if "sha" in seen:\n                return _MERGE_REQUIRED\n', '            if False:\n                return _MERGE_REQUIRED\n'),
    'GM-2': ('gates/lib/bashpolicy.py', '                if i >= len(args):\n                    return _MERGE_REQUIRED\n', '                if False:\n                    return _MERGE_REQUIRED\n'),
    'GM-3': ('gates/lib/bashpolicy.py', '_SHA40.fullmatch(word) is None', '_SHA40.match(word) is None'),
    'GM-4': ('gates/lib/bashpolicy.py', '_SHA40 = re.compile(r"[0-9a-f]{40}")', '_SHA40 = re.compile(r"[0-9a-fA-F]{40}")'),
    'GM-5': ('gates/lib/bashpolicy.py', '_SHA40 = re.compile(r"[0-9a-f]{40}")', '_SHA40 = re.compile(r"[0-9a-f]{40,}")'),
    'GM-6': ('gates/lib/bashpolicy.py', '            if name in seen:\n                return _MERGE_OTHER\n', '            if False:\n                return _MERGE_OTHER\n'),
    'GM-7': ('gates/lib/bashpolicy.py', '                if i >= len(args):\n                    return _MERGE_OTHER\n', '                if False:\n                    return _MERGE_OTHER\n'),
    'GM-8': ('gates/lib/bashpolicy.py', '        elif word[:1] == "-":\n            return _MERGE_OTHER\n', '        elif False:\n            return _MERGE_OTHER\n'),
    'GM-9': ('gates/lib/bashpolicy.py', '            if selectors > 1 or word == "":', '            if selectors > 2 or word == "":'),
    'GM-10': ('gates/lib/bashpolicy.py', '            if selectors > 1 or word == "":', '            if selectors > 1:'),
    'GM-11': ('gates/lib/bashpolicy.py', '            if selectors > 1 or word == "":', '            if word == "":'),
    'GM-12': ('gates/lib/bashpolicy.py', '    if "merge" not in seen or "sha" not in seen:', '    if "sha" not in seen:'),
    'GM-13': ('gates/lib/bashpolicy.py', '    if "merge" not in seen or "sha" not in seen:', '    if "merge" not in seen:'),
    'GM-14': ('gates/lib/bashpolicy.py', '    if not allowed:\n        return [GH_MERGE % _MERGE_HOST]\n', '    if False:\n        return [GH_MERGE % _MERGE_HOST]\n'),
    'GM-15': ('gates/lib/bashpolicy.py', '    except GateError as e:\n        return [GH_MERGE % (_MERGE_CONFIG', '    except Exception as e:\n        return [GH_MERGE % (_MERGE_CONFIG'),
    'GM-16': ('gates/lib/bashpolicy.py', 'p.cfg_error if p.cfg is None and p.cfg_error is not None else e', 'p.cfg_error if p.cfg_error is not None else e'),
    'GM-17': ('gates/lib/bashpolicy.py', 'p.cfg_error if p.cfg is None and p.cfg_error is not None else e', 'p.cfg_error if p.cfg is None else e'),
    'GM-18': ('gates/lib/bashpolicy.py', '        if word == "--match-head-commit" or word.startswith(_SHA_EQUALS):', '        if word.startswith(_SHA_EQUALS):'),
    'GM-19': ('gates/lib/bashpolicy.py', '        if word == "--match-head-commit" or word.startswith(_SHA_EQUALS):', '        if word == "--match-head-commit":'),
    'GM-20': ('gates/lib/bashpolicy.py', '        elif word in _MERGE_FLAGS or word in _MERGE_VALUES:', '        elif word in _MERGE_VALUES:'),
    'GM-21': ('gates/lib/bashpolicy.py', '        elif word in _MERGE_FLAGS or word in _MERGE_VALUES:', '        elif word in _MERGE_FLAGS:'),
    'GM-22': ('gates/lib/bashpolicy.py', '            if word == "--match-head-commit":\n                if i >= len(args):', '            if True:\n                if i >= len(args):'),
    # fix round 4 group B (generated over the changed lines, line 79; transcript mutations/3b.3-fix4-b.txt): GM-23, GM-24 the two
    # guards of the gm diff without an id (review 4B F3, F-20261212-gavf); GM-25..GM-31 the `cd <dir> &&` form of Q16 (iii) (b)
    # (review 4B F1, F-20261212-ztya): both operands of the cd guard, the target refusal, the outside check, the config error, the
    # directory's mode and the call
    'GM-23': ('gates/lib/bashpolicy.py', '            if word in _MERGE_VALUES:\n', '            if False:\n'),
    'GM-24': ('gates/lib/bashpolicy.py', '    return [GH_MERGE % reason] if reason else []\n', '    return []\n'),
    'GM-25': ('gates/lib/bashpolicy.py', '    if not reason and scan.cd is not None:\n', '    if scan.cd is not None:\n'),
    'GM-26': ('gates/lib/bashpolicy.py', '    if not reason and scan.cd is not None:\n', '    if not reason:\n'),
    'GM-27': ('gates/lib/bashpolicy.py', '    if fails:\n        return _MERGE_CONFIG % _MERGE_CD\n', '    if False:\n        return _MERGE_CONFIG % _MERGE_CD\n'),
    'GM-28': ('gates/lib/bashpolicy.py', '    if os.path.commonpath([path, top]) != top:\n', '    if False:\n'),
    'GM-29': ('gates/lib/bashpolicy.py', '        allowed = agent_may_merge(config.load(top))\n    except GateError as e:\n', '        allowed = agent_may_merge(config.load(top))\n    except KeyError as e:\n'),
    'GM-30': ('gates/lib/bashpolicy.py', '    return "" if allowed else _MERGE_HOST\n', '    return ""\n'),
    'GM-31': ('gates/lib/bashpolicy.py', '        reason = _cd_merge_reason(scan, p)\n', '        reason = ""\n'),
    # --- part 1c-B, `gh api` (ruling (3b), O6b, Q17 (a), Q18 (a)): guard conditions only; per-operand ids only where the D9 generator does
    # not enumerate the operand (cut 4); the fold, the collapse and the prefix strip are statements, not conditions (line 100)
    'GA-1': ('gates/lib/bashpolicy.py', '    if group == "api":\n        reason = _api_reason(words[1:])\n', '    if False:\n        reason = _api_reason(words[1:])\n'),
    'GA-2': ('gates/lib/bashpolicy.py', '            if reason is None and len(segs) == 6 and (segs[0], segs[3], segs[5]) == ("repos", "pulls", "merge"):\n', '            if False:\n'),
    # dropped GA-3: one id per condition (:84.4) (review 4C F3: it sat on GA-2's condition, whose segment count D9 enumerates)
    'GA-4': ('gates/lib/bashpolicy.py', '        for _round in range(_API_ROUNDS + 1):\n', '        for _round in range(_API_ROUNDS):\n'),
    'GA-5': ('gates/lib/bashpolicy.py', '    except ValueError:   # UnicodeError', '    except KeyError:   # UnicodeError'),
    'GA-6': ('gates/lib/bashpolicy.py', 'any(ord(ch) < 32 or 127 <= ord(ch) < 160 for ch in path)', 'any(ord(ch) <= 32 or 127 <= ord(ch) < 160 for ch in path)'),
    'GA-7': ('gates/lib/bashpolicy.py', 'any(ord(ch) < 32 or 127 <= ord(ch) < 160 for ch in path)', 'any(ord(ch) < 32 or 128 <= ord(ch) < 160 for ch in path)'),
    'GA-8': ('gates/lib/bashpolicy.py', 'any(seg in (".", "..") for seg in path.split("/"))', 'any(seg in ("..",) for seg in path.split("/"))'),
    'GA-9': ('gates/lib/bashpolicy.py', 'any(seg in (".", "..") for seg in path.split("/"))', 'any(seg in (".",) for seg in path.split("/"))'),
    'GA-10': ('gates/lib/bashpolicy.py', '            if value[:1] == "=":\n                return "an option value that starts with = is refused"\n', '            if False:\n                return "an option value that starts with = is refused"\n'),
    'GA-11': ('gates/lib/bashpolicy.py', '        if name in _API_FLAGS:\n            if value is not None:\n', '        if name in _API_FLAGS:\n            if False:\n'),
    'GA-12': ('gates/lib/bashpolicy.py', '        if name not in _API_VALUED and name not in _API_METHOD and name not in _API_FIELD:\n', '        if False:\n'),
    'GA-13': ('gates/lib/bashpolicy.py', '        if value is None:\n            if i >= len(args):\n', '        if value is None:\n            if i > len(args):\n'),   # re-pointed at the merge (hooks 19): the gm side's deeper `if i >= len(args):` lines hold this text
    'GA-14': ('gates/lib/bashpolicy.py', '    if len(methods) > 1:\n', '    if len(methods) > 2:\n'),
    'GA-15': ('gates/lib/bashpolicy.py', '    if methods and methods[0] != "GET":\n', '    if methods and methods[0] not in ("GET", "get"):\n'),
    'GA-16': ('gates/lib/bashpolicy.py', '    if methods and graphql:\n', '    if False:\n'),
    'GA-17': ('gates/lib/bashpolicy.py', '    if len(endpoints) != 1:\n', '    if len(endpoints) < 1:\n'),
    'GA-18': ('gates/lib/bashpolicy.py', '    graphql = path == "graphql"\n', '    graphql = path != "graphql"\n'),
    'GA-19': ('gates/lib/bashpolicy.py', '        return "a field option is refused outside graphql" if fields else None\n', '        return None\n'),
    'GA-20': ('gates/lib/bashpolicy.py', '            if name not in _API_RAW:\n', '            if False:\n'),
    'GA-21': ('gates/lib/bashpolicy.py', '        if not eq:\n', '        if False:\n'),
    'GA-22': ('gates/lib/bashpolicy.py', '    if len(queries) != 1:\n', '    if len(queries) < 1:\n'),
    'GA-23': ('gates/lib/bashpolicy.py', 'token in ("mutation", "mergepullrequest")', 'token in ("mergepullrequest",)'),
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
    'GA-34': ('gates/lib/bashpolicy.py', '        if word[:1] != "-":\n            endpoints.append(word)\n', '        if True:\n            endpoints.append(word)\n'),
    'GA-35': ('gates/lib/bashpolicy.py', '            if decoded == text:\n', '            if False:\n'),
    'GA-36': ('gates/lib/bashpolicy.py', 'any(ord(ch) < 32 or 127 <= ord(ch) < 160 for ch in path)', 'any(ord(ch) < 31 or 127 <= ord(ch) < 160 for ch in path)'),
    'GA-37': ('gates/lib/bashpolicy.py', 'any(ord(ch) < 32 or 127 <= ord(ch) < 160 for ch in path)', 'any(ord(ch) < 32 or 126 <= ord(ch) < 160 for ch in path)'),
    'GA-38': ('gates/lib/bashpolicy.py', 'any(ord(ch) < 32 or 127 <= ord(ch) < 160 for ch in path)', 'any(ord(ch) < 32 or 127 <= ord(ch) < 159 for ch in path)'),
    'GA-39': ('gates/lib/bashpolicy.py', 'any(ord(ch) < 32 or 127 <= ord(ch) < 160 for ch in path)', 'any(ord(ch) < 32 or 127 <= ord(ch) < 161 for ch in path)'),
    # fix round 5 (F-20261212-7hkt, hk21/sur): one id per new except clause (a lone-surrogate -C or cd word gets the no-top-level refusal)
    'LS-1': ('gates/hooks/pre_bash.py', '    except (GateError, UnicodeEncodeError):   # row LS4: realpath raises on a lone', '    except GateError:   # row LS4: realpath raises on a lone'),
    'LS-2': ('gates/lib/bashpolicy.py', '    except (GateError, UnicodeEncodeError):   # row LS4: the same refusal', '    except GateError:   # row LS4: the same refusal'),
}

KILL = {
    'B3-N1': ('tests.test_bashpolicy',), 'N74': ('tests.test_bashpolicy',), 
    'B3-N2': ('tests.test_bashpolicy',), 'N76': ('tests.test_bashpolicy',), 'N77': ('tests.test_bashpolicy',),
    'B3-N3': ('tests.test_bashpolicy',), 'N4': ('tests.test_bashpolicy',), 'N78': ('tests.test_bashpolicy',),
    'N10': ('tests.test_bashpolicy',), 'N79': ('tests.test_bashpolicy',), 'N80': ('tests.test_bashpolicy',),
    'N5': ('tests.test_bashpolicy',), 'N6': ('tests.test_bashpolicy',), 'N7': ('tests.test_bashpolicy',),
    'N8': ('tests.test_bashpolicy',), 'N9': ('tests.test_bashpolicy',),
    'N84': ('tests.test_bashpolicy',), 'N85': ('tests.test_bashpolicy',),
    'N87': ('tests.test_bashpolicy',), 'N88': ('tests.test_bashpolicy',),
    'N12': ('tests.test_bashpolicy',), 'N13': ('tests.test_bashpolicy',), 'N14': ('tests.test_bashpolicy',),
    'N15': ('tests.test_bashpolicy',), 'N89': ('tests.test_bashpolicy',), 'N90': ('tests.test_bashpolicy',),
    'N91': ('tests.test_bashpolicy',), 'N92': ('tests.test_bashpolicy',), 'N93': ('tests.test_bashpolicy',),
    'N95': ('tests.test_bashpolicy',),
    'N96': ('tests.test_bashpolicy',), 'N97': ('tests.test_bashpolicy',), 'N19': ('tests.test_bashpolicy',),
    'N98': ('tests.test_bashpolicy',), 'N100': ('tests.test_bashpolicy',),
    'N20': ('tests.test_bashpolicy',),    'N101': ('tests.test_bashpolicy',), 'N102': ('tests.test_bashpolicy',), 'N103': ('tests.test_bashpolicy',),
    'N104': ('tests.test_bashpolicy',), 'N105': ('tests.test_bashpolicy',), 'N106': ('tests.test_bashpolicy',),
    'N107': ('tests.test_bashpolicy',),
    'N108': ('tests.test_bashpolicy',), 'N109': ('tests.test_bashpolicy',), 'N110': ('tests.test_bashpolicy',),
    'N112': ('tests.test_bashpolicy',), 'N113': ('tests.test_bashpolicy',),
    'N114': ('tests.test_bashpolicy',), 'N115': ('tests.test_bashpolicy',), 'N116': ('tests.test_bashpolicy',),
    'N23a': ('tests.test_bashpolicy',), 'N23b': ('tests.test_bashpolicy',), 'N23c': ('tests.test_bashpolicy',),
    'N23d': ('tests.test_bashpolicy',), 'N23e': ('tests.test_bashpolicy',), 'N23f': ('tests.test_bashpolicy',),
    'N23g': ('tests.test_bashpolicy',), 'N23h': ('tests.test_bashpolicy',),
    'N24': ('tests.test_bashpolicy',), 'N25': ('tests.test_bashpolicy',), 'N26': ('tests.test_bashpolicy',),
    'N28': ('tests.test_bashpolicy',), 'N117': ('tests.test_bashpolicy',),
    'N118': ('tests.test_bashpolicy',), 'N119': ('tests.test_bashpolicy',), 'N120': ('tests.test_bashpolicy',),
    'N121': ('tests.test_bashpolicy',),
    'N29': ('tests.test_bashpolicy',), 'N122': ('tests.test_bashpolicy',), 
    'N30': ('tests.test_bashpolicy',), 'N31': ('tests.test_bashpolicy',), 'N124': ('tests.test_bashpolicy',),
    'N125': ('tests.test_bashpolicy',), 'N126': ('tests.test_bashpolicy',), 'N32': ('tests.test_bashpolicy',),
    'N127': ('tests.test_bashpolicy',), 'N128': ('tests.test_bashpolicy',), 'N33': ('tests.test_bashpolicy',),
    'N129': ('tests.test_bashpolicy',), 'N130': ('tests.test_bashpolicy',), 
    'N134': ('tests.test_bashpolicy',),
    'N136': ('tests.test_bashpolicy',),
    'N137': ('tests.test_hook_bash_rules',),
    'N72b': ('tests.test_hook_bash_rules',), 'N72c': ('tests.test_hook_bash_rules',),
    'N72d': ('tests.test_hook_bash_rules',), 'N72e': ('tests.test_hook_bash_rules',), 'N140': ('tests.test_hook_bash_rules',),
    'N16': ('tests.test_hook_bash_rules',), 'N141': ('tests.test_hook_bash_rules',), 'N17': ('tests.test_hook_bash_rules',),
    'N18': ('tests.test_hook_bash_rules',), 'N142': ('tests.test_hook_bash_rules',), 'N143': ('tests.test_hook_bash_rules',),
    'N143b': ('tests.test_hook_bash_rules',), 'N144': ('tests.test_hook_bash_rules',),
    # part 1a continuation: killed by tests.test_bashpolicy Rows3b3Test (test_bypass_words_add_nothing_here,
    # test_deletion_without_a_ref) and PushRefspecLessTest.test_updates_of_a_refspec_less_push (N147)
    'N145': ('tests.test_bashpolicy',), 'N147': ('tests.test_bashpolicy',),
    'N148': ('tests.test_bashpolicy',), 'N149': ('tests.test_bashpolicy',), 'N150': ('tests.test_bashpolicy',),
    'N151': ('tests.test_bashpolicy',),
    'N153': ('tests.test_bashpolicy',), 'N154': ('tests.test_bashpolicy',),
    'N158': ('tests.test_hook_bash_rules',), 'N159': ('tests.test_bashpolicy',), 'N160': ('tests.test_bashpolicy',),
    # part 1b: killed by tests.test_bashpolicy RefWritesTest, RefSwitchBranchTest, RefPushTest, RefWorktreeTest,
    # RefNamesAndVersionsTest, RefGrammarTest, RefTargetFormsTest, RefExactTypesTest (N168: the hook, RefHookTest; the list
    # itself is never reached for a `git tag` unless the sub is in LIST_SUBS)
    'N161': ('tests.test_bashpolicy',), 'N162': ('tests.test_bashpolicy',), 'N163': ('tests.test_bashpolicy',),
    'N165': ('tests.test_bashpolicy',), 'N166': ('tests.test_bashpolicy',),
    'N168': ('tests.test_hook_bash_rules',), 'N170': ('tests.test_bashpolicy',),
    'N172': ('tests.test_bashpolicy',), 'N175': ('tests.test_bashpolicy',), 'N177': ('tests.test_bashpolicy',),
    'N178': ('tests.test_bashpolicy',), 
    'N182': ('tests.test_bashpolicy',), 
    'N185': ('tests.test_bashpolicy',), 'N187': ('tests.test_bashpolicy',),
    'N190': ('tests.test_bashpolicy',), 'N191': ('tests.test_bashpolicy',), 'N192': ('tests.test_bashpolicy',),
    'N193': ('tests.test_bashpolicy',), 'N195': ('tests.test_bashpolicy',), 'N196': ('tests.test_bashpolicy',),
    'N197': ('tests.test_bashpolicy',), 'N200': ('tests.test_bashpolicy',),
    'N201': ('tests.test_bashpolicy',), 'N203': ('tests.test_bashpolicy',), 'N204': ('tests.test_bashpolicy',),
    'N205': ('tests.test_bashpolicy',), 'N206': ('tests.test_bashpolicy',), 'N207': ('tests.test_bashpolicy',),
    'N209': ('tests.test_bashpolicy',), 'N211': ('tests.test_bashpolicy',), 
    'N214': ('tests.test_bashpolicy',), 'N216': ('tests.test_bashpolicy',), 'N217': ('tests.test_bashpolicy',),
    'N218': ('tests.test_bashpolicy',), 'N219': ('tests.test_bashpolicy',), 'N220': ('tests.test_bashpolicy',),
    'N221': ('tests.test_bashpolicy',), 'N222': ('tests.test_bashpolicy',), 'N223': ('tests.test_bashpolicy',),
    'N225': ('tests.test_bashpolicy',), 'N227': ('tests.test_bashpolicy',),
    'N228': ('tests.test_bashpolicy',), 'N231': ('tests.test_bashpolicy',),
    'N232': ('tests.test_bashpolicy',), 'N233': ('tests.test_bashpolicy',), 
    'N235': ('tests.test_bashpolicy',), 'N239': ('tests.test_bashpolicy',),
    'N240': ('tests.test_bashpolicy',), 'N241': ('tests.test_bashpolicy',), 'N242': ('tests.test_bashpolicy',),
    'N243': ('tests.test_bashpolicy',), 'N244': ('tests.test_bashpolicy',), 'N245': ('tests.test_bashpolicy',),
    'N246': ('tests.test_bashpolicy',), 'N248': ('tests.test_bashpolicy',), 'N249': ('tests.test_bashpolicy',),
    'N252': ('tests.test_bashpolicy',), 'N253': ('tests.test_bashpolicy',),
    'N254': ('tests.test_bashpolicy',), 'N256': ('tests.test_bashpolicy',), 'N257': ('tests.test_bashpolicy',),
    'N258': ('tests.test_bashpolicy',), 'N259': ('tests.test_bashpolicy',), 
    'N261': ('tests.test_bashpolicy',),
    'F1-1': ('tests.test_bashpolicy',),
    'F1-2': ('tests.test_bashpolicy',),
    'F1-3': ('tests.test_bashpolicy',),
    'F1-4': ('tests.test_bashpolicy',),
    'F1-5': ('tests.test_bashpolicy',),
    'F1-6': ('tests.test_bashpolicy',),
    'F1-7': ('tests.test_bashpolicy',),
    'F1-8': ('tests.test_bashpolicy',),
    'F1-9': ('tests.test_bashpolicy',),
    'F1-10': ('tests.test_bashpolicy',),
    'F1-11': ('tests.test_bashpolicy',),
    'F1-12': ('tests.test_bashpolicy',),
    'F1-13': ('tests.test_bashpolicy',),
    'F1-14': ('tests.test_bashpolicy',),
    'F1-15': ('tests.test_bashpolicy',),
    'F1-16': ('tests.test_bashpolicy',),
    'F1-17': ('tests.test_bashpolicy',),
    'F1-18': ('tests.test_bashpolicy',),
    'F1-19': ('tests.test_bashpolicy',),
    'F1-20': ('tests.test_bashpolicy',),
    'F1-21': ('tests.test_bashpolicy',),
    'F1-22': ('tests.test_bashpolicy',),
    'F1-23': ('tests.test_bashpolicy',),
    'F1-24': ('tests.test_bashpolicy',),
    'F1-25': ('tests.test_bashpolicy',),
    'F1-26': ('tests.test_bashpolicy',),
    'F1-27': ('tests.test_bashpolicy',),
    'F1-28': ('tests.test_bashpolicy',),
    'F1-29': ('tests.test_bashpolicy',),
    'F1-30': ('tests.test_bashpolicy',),
    'F1-31': ('tests.test_bashpolicy',),
    'F1-32': ('tests.test_bashpolicy',),
    'N169': ('tests.test_bashpolicy',),
    'N171': ('tests.test_bashpolicy',),
    'N173': ('tests.test_bashpolicy',),
    'N174': ('tests.test_bashpolicy',),
    'N262': ('tests.test_bashpolicy',),
    'F2-1': ('tests.test_bashpolicy',), 'F2-5': ('tests.test_bashpolicy',),
    'F2-6': ('tests.test_bashpolicy',), 'F2-8': ('tests.test_bashpolicy',), 'F2-9': ('tests.test_bashpolicy',),
    'F2-10': ('tests.test_bashpolicy',), 'F2-11': ('tests.test_bashpolicy',), 'F2-12': ('tests.test_bashpolicy',),
    'F2-13': ('tests.test_bashpolicy',), 'F2-14': ('tests.test_bashpolicy',), 'F2-15': ('tests.test_bashpolicy',),
    'F2-17': ('tests.test_bashpolicy',), 'F2-18': ('tests.test_bashpolicy',),
    'F2-19': ('tests.test_bashpolicy',), 'F2-21': ('tests.test_bashpolicy',),
    'F2-22': ('tests.test_bashpolicy',), 'F2-23': ('tests.test_bashpolicy',), 'F2-25': ('tests.test_bashpolicy',),
    'F2-26': ('tests.test_bashpolicy',), 'F2-27': ('tests.test_bashpolicy',), 'F2-28': ('tests.test_bashpolicy',),
    'F2-29': ('tests.test_bashpolicy',), 'F2-30': ('tests.test_bashpolicy',),
    'F2-32': ('tests.test_bashpolicy',), 'F2-33': ('tests.test_bashpolicy',),
    'F2-G3': ('tests.test_bashpolicy',),
    'NA-1': ('tests.test_bashpolicy',), 'NA-2': ('tests.test_bashpolicy',), 'NA-3': ('tests.test_bashpolicy',),
    'NA-4': ('tests.test_bashpolicy',), 'NA-5': ('tests.test_bashpolicy',), 'NA-6': ('tests.test_bashpolicy',),
    'NA-7': ('tests.test_bashpolicy',), 'NA-8': ('tests.test_bashpolicy',), 'NA-9': ('tests.test_bashpolicy',),
    'NA-10': ('tests.test_bashpolicy',), 'NA-11': ('tests.test_bashpolicy',), 'NA-12': ('tests.test_bashpolicy',),
    'NB-1': ('tests.test_bashpolicy',), 'NB-2': ('tests.test_bashpolicy',), 'NB-3': ('tests.test_bashpolicy',),
    'NB-4': ('tests.test_bashpolicy',), 'NB-5': ('tests.test_bashpolicy',),
    # part 1c-A
    'GH-1': ('tests.test_hook_bash_rules',), 'GH-2': ('tests.test_hook_bash_rules',), 'GH-3': ('tests.test_hook_bash_rules',),
    'GH-4': ('tests.test_hook_bash_rules',), 'GH-5': ('tests.test_hook_bash_rules',), 'GH-6': ('tests.test_hook_bash_rules',),
    'GH-7': ('tests.test_hook_bash_rules',), 'GH-8': ('tests.test_hook_bash_rules',), 'GH-9': ('tests.test_hook_bash_rules',),
    'GH-10': ('tests.test_hook_bash_rules',), 'GH-11': ('tests.test_hook_bash_rules',), 'GH-12': ('tests.test_hook_bash_rules',),
    'GH-13': ('tests.test_hook_bash_rules',), 'GH-14': ('tests.test_hook_bash_rules',), 'GH-15': ('tests.test_hook_bash_rules',),
    'GH-16': ('tests.test_hook_bash_rules',), 'GH-17': ('tests.test_hook_bash_rules',), 'GH-18': ('tests.test_hook_bash_rules',),
    'GH-20': ('tests.test_hook_bash_rules',), 'GH-21': ('tests.test_hook_bash_rules',),
    'GH-22': ('tests.test_hook_bash_rules',), 'GH-23': ('tests.test_hook_bash_rules',), 'GH-24': ('tests.test_hook_bash_rules',),
    'GH-25': ('tests.test_hook_bash_rules',), 'GH-26': ('tests.test_hook_bash_rules',), 'GH-27': ('tests.test_hook_bash_rules',),
    'GH-28': ('tests.test_hook_bash_rules',), 'GH-29': ('tests.test_hook_bash_rules',), 'GH-30': ('tests.test_hook_bash_rules',),
    'GH-31': ('tests.test_hook_bash_rules',),
    'GH-34': ('tests.test_hook_bash_rules',),
    'GH-35': ('tests.test_bashpolicy', 'tests.test_hook_bash_rules'), 'GH-36': ('tests.test_bashpolicy', 'tests.test_hook_bash_rules'),
    'GH-38': ('tests.test_hook_bash_rules',),
    # part 1c-B: the `gh pr merge` ids are killed by GhMergeListTest and GhMergeHookTest in tests/test_hook_bash_rules.py
    'GM-1': ('tests.test_hook_bash_rules',), 'GM-2': ('tests.test_hook_bash_rules',), 'GM-3': ('tests.test_hook_bash_rules',),
    'GM-4': ('tests.test_hook_bash_rules',), 'GM-5': ('tests.test_hook_bash_rules',), 'GM-6': ('tests.test_hook_bash_rules',),
    'GM-7': ('tests.test_hook_bash_rules',), 'GM-8': ('tests.test_hook_bash_rules',), 'GM-9': ('tests.test_hook_bash_rules',),
    'GM-10': ('tests.test_hook_bash_rules',), 'GM-11': ('tests.test_hook_bash_rules',), 'GM-12': ('tests.test_hook_bash_rules',),
    'GM-13': ('tests.test_hook_bash_rules',), 'GM-14': ('tests.test_hook_bash_rules',), 'GM-15': ('tests.test_hook_bash_rules',),
    'GM-16': ('tests.test_hook_bash_rules',), 'GM-17': ('tests.test_hook_bash_rules',), 'GM-18': ('tests.test_hook_bash_rules',),
    'GM-19': ('tests.test_hook_bash_rules',), 'GM-20': ('tests.test_hook_bash_rules',), 'GM-21': ('tests.test_hook_bash_rules',),
    'GM-22': ('tests.test_hook_bash_rules',),
    # fix round 4 group B: GhMergeHookTest (GM-23), GhListTest test_gt4 and GhMergeCdHookTest (GM-24..GM-31)
    'GM-23': ('tests.test_hook_bash_rules',), 'GM-24': ('tests.test_hook_bash_rules',), 'GM-25': ('tests.test_hook_bash_rules',),
    'GM-26': ('tests.test_hook_bash_rules',), 'GM-27': ('tests.test_hook_bash_rules',), 'GM-28': ('tests.test_hook_bash_rules',),
    'GM-29': ('tests.test_hook_bash_rules',), 'GM-30': ('tests.test_hook_bash_rules',), 'GM-31': ('tests.test_hook_bash_rules',),
    # part 1c-B, `gh api`
    'GA-1': ('tests.test_hook_bash_rules',), 'GA-2': ('tests.test_hook_bash_rules',),
    'GA-4': ('tests.test_hook_bash_rules',), 'GA-5': ('tests.test_hook_bash_rules',), 'GA-6': ('tests.test_hook_bash_rules',),
    'GA-7': ('tests.test_hook_bash_rules',), 'GA-8': ('tests.test_hook_bash_rules',), 'GA-9': ('tests.test_hook_bash_rules',),
    'GA-10': ('tests.test_hook_bash_rules',), 'GA-11': ('tests.test_hook_bash_rules',), 'GA-12': ('tests.test_hook_bash_rules',),
    'GA-13': ('tests.test_hook_bash_rules',), 'GA-14': ('tests.test_hook_bash_rules',), 'GA-15': ('tests.test_hook_bash_rules',),
    'GA-16': ('tests.test_hook_bash_rules',), 'GA-17': ('tests.test_hook_bash_rules',), 'GA-18': ('tests.test_hook_bash_rules',),
    'GA-19': ('tests.test_hook_bash_rules',), 'GA-20': ('tests.test_hook_bash_rules',), 'GA-21': ('tests.test_hook_bash_rules',),
    'GA-22': ('tests.test_hook_bash_rules',), 'GA-23': ('tests.test_hook_bash_rules',), 'GA-24': ('tests.test_hook_bash_rules',),
    'GA-25': ('tests.test_hook_bash_rules',),
    'GA-26': ('tests.test_hook_bash_rules',), 'GA-27': ('tests.test_hook_bash_rules',), 'GA-28': ('tests.test_hook_bash_rules',),
    'GA-29': ('tests.test_hook_bash_rules',), 'GA-30': ('tests.test_hook_bash_rules',), 'GA-31': ('tests.test_hook_bash_rules',),
    'GA-32': ('tests.test_hook_bash_rules',), 'GA-33': ('tests.test_hook_bash_rules',), 'GA-34': ('tests.test_hook_bash_rules',),
    'GA-35': ('tests.test_hook_bash_rules',), 'GA-36': ('tests.test_hook_bash_rules',), 'GA-37': ('tests.test_hook_bash_rules',),
    'GA-38': ('tests.test_hook_bash_rules',), 'GA-39': ('tests.test_hook_bash_rules',),
    'LS-1': ('tests.test_hook_bash_rules',), 'LS-2': ('tests.test_bashpolicy',),
}

# The ids that sit on a guard condition (a refusal, permission, path or safety check; stream-common line 92). The others
# are message strings and values handed on (23 ids, plus F1-2, F1-6 and F1-8 of fix round 1): N101, N102, N113, N116, N121, N134, N137, N141, N143, N143b, N144, N147, N148, N151, N158, N159, N161, N162, N181, N20, N21, N96, N97.
GUARD = (
    'B3-N1', 'N74', 'B3-N2', 'N76', 'N77', 'B3-N3', 'N4', 'N78', 'N10', 'N79', 'N80', 'N5', 'N6', 'N7', 'N8', 'N9', 'N84',
    'N85', 'N87', 'N88', 'N12', 'N13', 'N14', 'N15', 'N89', 'N90', 'N91', 'N92', 'N93', 'N95', 'N145', 'N149',
    'N150', 'N153', 'N154', 'N160', 'N19', 'N98', 'N100', 'N103', 'N104', 'N105', 'N106', 'N107', 'N108', 'N109', 'N110',
    'N112', 'N114', 'N115', 'N23a', 'N23b', 'N23c', 'N23d', 'N23e', 'N23f', 'N23g', 'N23h', 'N24', 'N25', 'N26',
    'N28', 'N117', 'N118', 'N119', 'N120', 'N29', 'N122', 'N30', 'N31', 'N124', 'N125', 'N126', 'N32', 'N127',
    'N128', 'N33', 'N129', 'N130', 'N136', 'N72b', 'N72c', 'N72d', 'N72e', 'N140', 'N16', 'N17', 'N18',
    'N142', 'N163', 'N165', 'N166', 'N168', 'N170', 'N172', 'N175', 'N177', 'N178', 'N182', 'N185', 'N187',
    'N190', 'N191', 'N192', 'N193', 'N195', 'N196', 'N197', 'N200', 'N201', 'N203', 'N204', 'N205', 'N206', 'N207', 'N209',
    'N211', 'N214', 'N216', 'N217', 'N218', 'N219', 'N220', 'N221', 'N222', 'N223', 'N225', 'N227', 'N228', 'N231', 'N232',
    'N233', 'N235', 'N239', 'N240', 'N241', 'N242', 'N243', 'N244', 'N245', 'N246', 'N248', 'N249', 'N252', 'N253',
    'N254', 'N256', 'N257', 'N258', 'N259', 'N261',
    'F1-1', 'F1-3', 'F1-4', 'F1-5', 'F1-7', 'F1-9', 'F1-10', 'F1-11', 'F1-12', 'F1-13', 'F1-14', 'F1-15', 'F1-16', 'F1-17', 'F1-18', 'F1-19', 'F1-20', 'F1-21', 'F1-22', 'F1-23', 'F1-24', 'F1-25', 'F1-26', 'F1-27', 'F1-28', 'F1-29', 'F1-30', 'F1-31',
    'F2-1', 'F2-5', 'F2-6', 'F2-8', 'F2-9', 'F2-10', 'F2-11', 'F2-12', 'F2-13', 'F2-14', 'F2-15', 'F2-17',
    'F2-18', 'F2-19', 'F2-21', 'F2-22', 'F2-23', 'F2-25', 'F2-26', 'F2-27', 'F2-28', 'F2-29', 'F2-30', 'F2-32', 'F2-33',
    'NA-1', 'NA-2', 'NA-3', 'NA-4', 'NA-5', 'NA-6', 'NA-7', 'NA-8', 'NA-9', 'NA-10', 'NA-11', 'NA-12',
    'NB-1', 'NB-2', 'NB-3', 'NB-4', 'NB-5',
    'F2-G3','F1-32', 'N169', 'N171', 'N173', 'N174', 'N262',
    # part 1c-A: every GH id but the seven message ids and the shell reason (GH-27 .. GH-34)
    'GH-1', 'GH-2', 'GH-3', 'GH-4', 'GH-5', 'GH-6', 'GH-7', 'GH-8', 'GH-9', 'GH-10', 'GH-11', 'GH-12', 'GH-13', 'GH-14', 'GH-15',
    'GH-16', 'GH-17', 'GH-18', 'GH-20', 'GH-21', 'GH-22', 'GH-23', 'GH-24', 'GH-25', 'GH-26', 'GH-35', 'GH-36',
    'GH-38',
    # part 1c-B, `gh pr merge`: every GM id is on a guard condition (GM-23..GM-31: fix round 4 group B)
    'GM-1', 'GM-2', 'GM-3', 'GM-4', 'GM-5', 'GM-6', 'GM-7', 'GM-8', 'GM-9', 'GM-10', 'GM-11', 'GM-12', 'GM-13', 'GM-14', 'GM-15',
    'GM-16', 'GM-17', 'GM-18', 'GM-19', 'GM-20', 'GM-21', 'GM-22', 'GM-23', 'GM-24', 'GM-25', 'GM-26', 'GM-27', 'GM-28', 'GM-29',
    'GM-30', 'GM-31',
    # part 1c-B: every GA id sits on a guard condition (GA-26..GA-39: fix round 4 group B)
    'GA-26', 'GA-27', 'GA-28', 'GA-29', 'GA-30', 'GA-31', 'GA-32', 'GA-33', 'GA-34', 'GA-35', 'GA-36', 'GA-37', 'GA-38', 'GA-39',
    'GA-1', 'GA-2', 'GA-4', 'GA-5', 'GA-6', 'GA-7', 'GA-8', 'GA-9', 'GA-10', 'GA-11', 'GA-12', 'GA-13', 'GA-14', 'GA-15', 'GA-16', 'GA-17', 'GA-18', 'GA-19', 'GA-20', 'GA-21', 'GA-22', 'GA-23', 'GA-24', 'GA-25',
    # fix round 5 (F-20261212-7hkt): both except clauses are refusal conditions
    'LS-1', 'LS-2',
)
