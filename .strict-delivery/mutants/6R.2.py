# Task 6R.2, refreshed and trimmed by Task 6R.2-F (stream-common :84-90, the five cuts of 2026-11-29, rules 1-5; the list of
# planted-bug-drops.txt names no 6R.2 id). Ids removed by a cut are `# dropped` lines with the rule number; ids re-pointed
# because the line moved are kept under their id with the new text. The ids RF-* are the hand-picked ids of the lines
# this task changes in scripts/release.py (gates/lib/managed.py has 6R.2-F.py); the R3-16, R3-19, R3-20 and R3-21 ids are
# the message parts of F-20261129-ppru.
M = {
    'A1': ('scripts/release.py', '    if plugin.VERSION.match(text) is None:\n', '    if False:\n'),
    'A3': ('scripts/release.py', '    if not new_t > cur_t:\n', '    if new_t < cur_t:\n'),
    'A5': ('scripts/release.py', '    if not new_t > cur_t:\n', '    if not new_t[0] > cur_t[0]:\n'),
    'A6': ('scripts/release.py', '            if (date if arg == "--date" else root) is not None:\n', '            if False:\n'),
    'C2': ('scripts/release.py', '    if len(heads) > 1:\n', '    if len(heads) > 2:\n'),
    'C3': ('scripts/release.py', '    if not any(ln.strip() != "" for ln in lines[start + 1:end]):\n', '    if False:\n'),
    'C4': ('scripts/release.py', '        if lines[j].startswith("## ") or lines[j].startswith("# "):\n', '        if lines[j].startswith("## "):\n'),
    'C8': ('scripts/release.py', '        if line == UNRELEASED:\n', '        if line.strip() == UNRELEASED:\n'),
    'D1': ('scripts/release.py', '_DATE = re.compile(r"([0-9]{4})-([0-9]{2})-([0-9]{2})\\Z")', '_DATE = re.compile(r"([0-9]{4})-([0-9]{2})-([0-9]{2})")'),
    'D2': ('scripts/release.py', '            datetime.date(int(m.group(1)), int(m.group(2)), int(m.group(3)))\n', '            pass\n'),
    'G1': ('scripts/release.py', '    dirty = gitinfo.dirty_paths(root)\n', '    dirty = __import__("subprocess").run(["git", "-C", root, "status", "--porcelain"], stdout=-1).stdout.decode().split()\n'),
    'H1': ('scripts/release.py', '        if stat.S_ISLNK(st.st_mode):\n', '        if False:\n'),
    'H2': ('scripts/release.py', '        if stat.S_ISDIR(st.st_mode):\n', '        if False:\n'),
    'H6': ('scripts/release.py', '    if not same:\n', '    if False:\n'),
    'H7': ('scripts/release.py', '        return b"".join(chunks).decode("utf-8")\n', '        return b"".join(chunks).decode("utf-8", "replace")\n'),
    'H8': ('scripts/release.py', 'json.loads(text[1:] if text.startswith(_BOM) else text,', 'json.loads(text,'),
    'P1': ('scripts/release.py', '    if plugin.VERSION.match(text) is None:\n', '    if re.match(r"\\d+\\.\\d+\\.\\d+\\Z", text) is None:\n'),
    'P2': ('scripts/release.py', '    except _Refusal as e:\n        sys.stderr', '    except BaseException as e:\n        sys.stderr'),
    'P3': ('scripts/release.py', '    except GateError as e:\n        sys.stderr.write("release: %s\\n" % _safe(str(e)))\n        return 1\n', '    except Exception as e:\n        sys.stderr.write("release: %s\\n" % _safe(str(e)))\n        return 1\n'),
    'R1-02': ('scripts/release.py', '        if len(literal.lstrip("-")) > plugin.MAX_DIGITS:\n', '        if len(literal.lstrip("-")) >= plugin.MAX_DIGITS:\n'),
    # R1-03, R1-09, R1-15, R1-16, R1-22 and R2-01 stay dropped (the reasons of fix round 2b: equivalent, or an extra id of a
    # message whose other id stays); R2-15 too (R2-17 stays)
    'R1-05': ('scripts/release.py', '        data = json.loads(text[1:] if text.startswith(_BOM) else text, parse_int=_parse_int(rel),\n', '        data = json.loads(text[1:] if text.startswith(_BOM) else text, parse_int=None,\n'),
    'R1-06': ('scripts/release.py', '                          object_pairs_hook=_no_repeated_key(rel))\n', '                          object_pairs_hook=None)\n'),
    'R1-07': ('scripts/release.py', '        if _PRINTABLE_ASCII.fullmatch(name) is None:\n', '        if _PRINTABLE_ASCII.fullmatch(name) is not None:\n'),
    'R1-10': ('scripts/release.py', '            if key in out:\n', '            if key not in out:\n'),
    'R1-11': ('scripts/release.py', '    for what, name in (("the current branch", branch), ("base_branch", base)):\n', '    for what, name in (("the current branchX", branch), ("base_branch", base)):\n'),
    'R1-12': ('scripts/release.py', '    for what, name in (("the current branch", branch), ("base_branch", base)):\n', '    for what, name in (("the current branch", branch), ("base_branchX", base)):\n'),
    'R1-23': ('scripts/release.py', '                raise _Refusal(\'%s: repeated key "%s"\' % (rel, key))\n', '                raise _Refusal(\'%s: repeated key "%s"X\' % (rel, key))\n'),
    'R1-25': ('scripts/release.py', '            raise _Refusal("%s %s holds a character outside printable ASCII (U+0020-U+007E)" % (what, _shown(name)))\n', '            raise _Refusal("%s %s holds a character outside printable ASCII (U+0020-U+007E)" % (what, _shown(None)))\n'),
    'R1-27': ('scripts/release.py', '    for what, name in (("the current branch", branch), ("base_branch", base)):\n', '    for what, name in (("the current branch", base), ("base_branch", base)):\n'),
    'R1-28': ('scripts/release.py', '        return _IntText(literal)\n', '        return int(literal)\n'),
    'S1': ('scripts/release.py', '    if len(counts) == 1:\n', '    if True:\n'),
    'S10': ('scripts/release.py', "    if m is None:\n        raise _Refusal('%s: the framework_version", "    if False:\n        raise _Refusal('%s: the framework_version"),
    'S12': ('scripts/release.py', 'p.get("name") == PLUGIN_NAME]', 'p.get("name") is not None]'),
    'S6': ('scripts/release.py', '    if block is None:\n', '    if False:\n'),
    'S9': ('scripts/release.py', '        if ln.startswith(_CONFIG_KEY):\n            lines[i]', '        if False:\n            lines[i]'),
    'T1': ('scripts/release.py', '    if dirty:\n', '    if False:\n'),
    'T2': ('scripts/release.py', '    dirty = gitinfo.dirty_paths(root)\n', '    dirty = gitinfo.unstaged_paths(root)\n'),
    'T5': ('scripts/release.py', '    if branch is None:\n', '    if False:\n'),
    'X1': ('scripts/release.py', '    if type(argv) is not list:\n', '    if not isinstance(argv, list):\n'),
    'X3': ('scripts/release.py', '    for i, arg in enumerate(argv):\n        if type(arg)', '    for i, arg in enumerate([]):\n        if type(arg)'),
    # fix round 2 ids that stay (R2-05 the message, R2-12 and R2-13 the parse hooks, R2-14 is RF-D below, R2-17 the message,
    # R2-H2..R2-H7 by hand); R2-H1 is re-pointed at the comparison before each write
    'R2-05': ('scripts/release.py', '    return _Refusal("%s: holds a non-finite number" % rel)\n', '    return _Refusal("%s: holds a non-finite numberX" % rel)\n'),
    'R2-04': ('scripts/release.py', '        value = float(literal)\n', '        value = float(None)\n'),
    'R2-12': ('scripts/release.py', '                          parse_float=_parse_float(rel), parse_constant=_parse_constant(rel),\n', '                          parse_float=_parse_float(None), parse_constant=_parse_constant(rel),\n'),
    'R2-H2': ('scripts/release.py', '                          parse_float=_parse_float(rel), parse_constant=_parse_constant(rel),\n', '                          parse_float=_parse_float(rel),\n'),
    'R2-H3': ('scripts/release.py', '                          parse_float=_parse_float(rel), parse_constant=_parse_constant(rel),\n', '                          parse_constant=_parse_constant(rel),\n'),
    'R2-H4': ('scripts/release.py', '        if len(literal.lstrip("-")) > plugin.MAX_DIGITS:\n', '        if len(literal.lstrip("-")) > 640:\n'),
    'R2-H5': ('scripts/release.py', '    dirty = gitinfo.dirty_paths(root)\n    if dirty:\n        raise _Refusal("the tree is not clean: %s" % ", ".join(_safe(p) for p in dirty[:10]))\n    for what, name in (("the current branch", branch), ("base_branch", base)):\n        if _PRINTABLE_ASCII.fullmatch(name) is None:\n            raise _Refusal("%s %s holds a character outside printable ASCII (U+0020-U+007E)" % (what, _shown(name)))\n', '    for what, name in (("the current branch", branch), ("base_branch", base)):\n        if _PRINTABLE_ASCII.fullmatch(name) is None:\n            raise _Refusal("%s %s holds a character outside printable ASCII (U+0020-U+007E)" % (what, _shown(name)))\n    dirty = gitinfo.dirty_paths(root)\n    if dirty:\n        raise _Refusal("the tree is not clean: %s" % ", ".join(_safe(p) for p in dirty[:10]))\n'),
    'R2-H7': ('scripts/release.py', '    if block.kind != kind:\n', '    if block.kind != kind and False:\n'),
    # fix round 3 (F-20261129-b7rp): one id per distinct message
    'R3-02': ('scripts/release.py', 'a component of more than %d digits is refused', 'a component of more than %d digits is refusedX'),
    'R3-04': ('scripts/release.py', 'must be a non-empty path without a NUL character', 'must be a non-empty path without a NUL characterX'),
    'R3-05': ('scripts/release.py', '_Refusal("--root: %s" % e)', '_Refusal("--root: %sX" % e)'),
    'R3-06': ('scripts/release.py', 'is not a regular file', 'is not a regular fileX'),
    'R3-07': ('scripts/release.py', '"%s needs a value; %s"', '"%s needs a valueX; %s"'),
    'R3-08': ('scripts/release.py', '"%s is given twice"', '"%s is given twiceX"'),
    'R3-09': ('scripts/release.py', '"unknown option %s; %s"', '"unknown optionX %s; %s"'),
    'R3-10': ('scripts/release.py', '"one version only; %s"', '"one version onlyX; %s"'),
    'R3-11': ('scripts/release.py', '"the version is missing; %s"', '"the version is missingX; %s"'),
    'R3-12': ('scripts/release.py', '[--root R]"', '[--root R]X"'),
    'R3-13': ('scripts/release.py', 'changed after it was read; nothing written', 'changed after it was read; nothing writtenX'),
    'R3-14': ('scripts/release.py', 'raise fail("%s: changed after it was read" % rel)', 'raise fail("%s: changed after it was readX" % rel)'),
    'R3-15': ('scripts/release.py', '"; written before it: "', '"; written before itX: "'),
    'R3-17': ('scripts/release.py', '_version_tuple(current, "the current version")', '_version_tuple(current, "the current versionX")'),
    'R3-18': ('scripts/release.py', '_version_tuple(version, "the version")', '_version_tuple(version, "the versionX")'),
    # F-20261129-ppru: the message parts that had no id, one id per distinct message (the tail of the write-phase refusals,
    # "cannot be read (%s)" at its stat site, "changed while it was being read", "cannot be written (%s)"); the whole-line
    # tests of WriteSideRows, PathMatrix and RootSwapMatrix read the tail, and the others are read whole by the tests of H1-H3
    'R3-16': ('scripts/release.py', '"; nothing written"', '"; nothing writtenX"'),
    'R3-19': ('scripts/release.py', '        except OSError as e:\n            raise _Refusal("%s: cannot be read (%s)" % (rel, e.strerror)) from None\n        if stat.S_ISLNK(st.st_mode):\n', '        except OSError as e:\n            raise _Refusal("%s: cannot be read (%s)X" % (rel, e.strerror)) from None\n        if stat.S_ISLNK(st.st_mode):\n'),
    'R3-20': ('scripts/release.py', '"%s: changed while it was being read"', '"%s: changed while it was being readX"'),
    # F-20261129-6mhc: the spot mutant of review 4 (release.py:79, the index of an argv item in the TypeError reason)
    'R6-01': ('scripts/release.py', '            raise TypeError("argv[%d] must be a str, got %s" % (i, _type_name(arg)))\n', '            raise TypeError("argv[%d] must be a str, got %s" % (i + 1, _type_name(arg)))\n'),
    # Task 6R.2-F: one hand-picked id per changed condition and one per distinct new message of scripts/release.py
    'RF-A': ('scripts/release.py', '        d = managed._open_parents_at(root_fd, parts[:-1], False, True)\n', '        d = managed._open_parents_at(root_fd, parts[:-1], False, False)\n'),
    'RF-D': ('scripts/release.py', '                if _root_identity(root) != first:\n', '                if _root_identity(root) == first:\n'),
    'RF-E': ('scripts/release.py', '                managed._write_at(root_fd, rel, new, True)\n', '                managed._write_at(root_fd, rel, new, False)\n'),
    'RF-F': ('scripts/release.py', '            except managed.ManagedError as e:\n', '            except KeyError as e:\n'),
    'RF-G': ('scripts/release.py', '"--root: %s cannot be opened (%s)"', '"--root: %s cannot be opened (%s)X"'),
    'RF-H2': ('scripts/release.py', '    if text.count("\\r") == crlf and text.count("\\n") == crlf:\n', '    if text.count("\\r") == crlf or text.count("\\n") == crlf:\n'),
    'RF-H3': ('scripts/release.py', '    if "\\n" not in text:\n        return "lone CR"\n', '    if False:\n        return "lone CR"\n'),
    'RF-I2': ('scripts/release.py', '    if found not in allowed:\n', '    if False:\n'),
    'RF-I3': ('scripts/release.py', '"%s: holds %s line ends; only %s are accepted"', '"%s: holds %s line ends; only %s are acceptedX"'),
    'RF-J2': ('scripts/release.py', 're.compile(r" {0,3}#+[ \\t]*\\[?unreleased"', 're.compile(r" {0,3}#+ *\\[?unreleased"'),
    'RF-J3': ('scripts/release.py', 're.compile(r" {0,3}#+[ \\t]*\\[?unreleased"', 're.compile(r" {0,3}#+[ \\t]*unreleased"'),
    'RF-K1': ('scripts/release.py', 'elif _NEAR_MISS.match(line) or (_SETEXT_TEXT', 'elif _NEAR_MISS.match(line) and (_SETEXT_TEXT'),
    'RF-K2': ('scripts/release.py', '_SETEXT_RULE = re.compile(r" {0,3}(?:=+|-+)[ \\t]*")', '_SETEXT_RULE = re.compile(r" {0,3}(?:=+)[ \\t]*")'),
    'RF-K3': ('scripts/release.py', '_SETEXT_RULE = re.compile(r" {0,3}(?:=+|-+)[ \\t]*")', '_SETEXT_RULE = re.compile(r"(?:=+|-+)[ \\t]*")'),
    'RF-K4': ('scripts/release.py', '_SETEXT_TEXT = re.compile(r" {0,3}\\[?unreleased\\]?[ \\t]*", re.ASCII | re.IGNORECASE)', '_SETEXT_TEXT = re.compile(r" {0,3}unreleased[ \\t]*", re.ASCII | re.IGNORECASE)'),
    # dropped, rule 1 (a per-operand id on a condition that is not a guard; the id of the same condition that stays is named):
    # dropped R1-04 (R1-05 stays), R1-08 (R1-02 stays), R1-13 and R1-14 (R1-07 stays), R1-17 and R1-24 (H8 stays), R1-18 and R1-19 (R1-06 stays), R2-03 and R2-07 (R2-12 stays), R2-06 (R2-04 stays), W2 W3 W4 W5 (W1 stays)
    # dropped, rule 2 (a comparison variant that is not the boundary variant): S3, S4, S11 (`!=` and `<`/`>` of a count that the boundary id S1 and the tests of S2 cover), R2-11
    # dropped, rule 4 (an operand of the root path identity, which the generated matrices PM and RootSwapMatrix enumerate): R2-02, R2-08, R2-09, R2-10, R2-16; R2-14 is RF-D, re-pointed
    # dropped, rule 5 (a line a finding of this task fixes with a red-on-parent transcript): H4 (the descriptor walk of _read, F-20261128-wvga), H5 and N3 (the reads of _write_all moved below the descriptor), HM1 (the write call, now managed._write_at), C5 and C6 (the near-miss test and its pattern, F-20261205-znrx), CR1 (the CR check moved to _line_end_kind, F-20261205-4u7q)
    # dropped A4: the int() conversion of a version component, a value computation that is neither a condition nor a guard statement (:84.1, line 100)
    # dropped T3: the base branch read from cfg, a config value the branch check compares, not a condition (:84.1, line 100; residual controller 21 after 6R.2-F review 2; R1-28 and R1-29 stay: each breaks a stated safety property of _IntText, no int() on file text and a number never taken for a version string)
    # dropped C7: the heading format constant of the rolled changelog, output text that is neither a condition nor a refusal message (:84.1, line 100)
    # dropped D3: the UTC call of the default date, a value computation that is neither a condition nor a guard statement (:84.1, line 100)
    # dropped HM2: the tag text constant of the printed next commands, output text that is neither a condition nor a refusal message (:84.1, line 100)
    # dropped S7: the CRLF-preserving call of the JSON edit, a value computation that is neither a condition nor a guard statement (:84.1, line 100)
    # dropped S8: the body argument of put_block, a value passed through that is neither a condition nor a guard statement (:84.1, line 100)
    # dropped W1: the composition of the plan list, a value computation that is neither a condition nor a guard statement (:84.1, line 100)
    # dropped W6: the changelog entry appended to the plan, a value computation that is neither a condition nor a guard statement (:84.1, line 100)
}
KILL = {
    'A1': ('tests.test_release',), 'A3': ('tests.test_release',),
    'A5': ('tests.test_release',), 'A6': ('tests.test_release',),
    'C2': ('tests.test_release',), 'C3': ('tests.test_release',),
    'C4': ('tests.test_release',), 'C8': ('tests.test_release',),
    'D1': ('tests.test_release',), 'D2': ('tests.test_release',),
    'G1': ('tests.test_release',), 'H1': ('tests.test_release',),
    'H2': ('tests.test_release',), 'H6': ('tests.test_release',),
    'H7': ('tests.test_release',), 'H8': ('tests.test_release',),
    'P1': ('tests.test_release',),
    'P2': ('tests.test_release',), 'P3': ('tests.test_release',),
    'R1-02': ('tests.test_release',), 'R1-05': ('tests.test_release',),
    'R1-06': ('tests.test_release',), 'R1-07': ('tests.test_release',), 'R1-10': ('tests.test_release',),
    'R1-11': ('tests.test_release',), 'R1-12': ('tests.test_release',),
    'R1-23': ('tests.test_release',), 'R1-25': ('tests.test_release',),
    'R1-27': ('tests.test_release',), 'R1-28': ('tests.test_release',),
    'S1': ('tests.test_release',), 'S10': ('tests.test_release',), 'S12': ('tests.test_release',),
    'S6': ('tests.test_release',),
    'S9': ('tests.test_release',),
    'T1': ('tests.test_release',), 'T2': ('tests.test_release',),
    'T5': ('tests.test_release',),
    'X1': ('tests.test_release',),
    'X3': ('tests.test_release',),
    'R2-04': ('tests.test_release',), 'R2-05': ('tests.test_release',), 'R2-12': ('tests.test_release',),
    'R2-H2': ('tests.test_release',), 'R2-H3': ('tests.test_release',), 'R2-H4': ('tests.test_release',),
    'R2-H5': ('tests.test_release',), 'R2-H7': ('tests.test_release',),
    'R3-02': ('tests.test_release',),
    'R3-04': ('tests.test_release',), 'R3-05': ('tests.test_release',), 'R3-06': ('tests.test_release',),
    'R3-07': ('tests.test_release',), 'R3-08': ('tests.test_release',), 'R3-09': ('tests.test_release',),
    'R3-10': ('tests.test_release',), 'R3-11': ('tests.test_release',), 'R3-12': ('tests.test_release',),
    'R3-13': ('tests.test_release',), 'R3-14': ('tests.test_release',), 'R3-15': ('tests.test_release',),
    'R3-16': ('tests.test_release',), 'R3-17': ('tests.test_release',), 'R3-18': ('tests.test_release',),
    'R3-19': ('tests.test_release',), 'R3-20': ('tests.test_release',),
    'R6-01': ('tests.test_release',),
    'RF-A': ('tests.test_release',),
    'RF-D': ('tests.test_release',), 'RF-E': ('tests.test_release',), 'RF-F': ('tests.test_release',),
    'RF-G': ('tests.test_release',), 'RF-H2': ('tests.test_release',),
    'RF-H3': ('tests.test_release',), 'RF-I2': ('tests.test_release',),
    'RF-I3': ('tests.test_release',), 'RF-J2': ('tests.test_release',),
    'RF-J3': ('tests.test_release',), 'RF-K1': ('tests.test_release',), 'RF-K2': ('tests.test_release',),
    'RF-K3': ('tests.test_release',), 'RF-K4': ('tests.test_release',),
}
# dropped A2: proven e8a238e6, owner 3b / V2-64
# dropped C1: proven e8a238e6, owner 3b / V2-64
# dropped G2: proven e8a238e6, owner 3b / V2-64
# dropped H3: proven e8a238e6, owner 3b / V2-64
# dropped N1: proven e8a238e6, owner 3b / V2-64
# dropped N2: proven e8a238e6, owner 3b / V2-64
# dropped R1-01: proven e8a238e6, owner 3b / V2-64
# dropped R1-20: proven e8a238e6, owner 3b / V2-64
# dropped R1-21: proven e8a238e6, owner 3b / V2-64
# dropped R1-26: proven e8a238e6, owner 3b / V2-64
# dropped R1-29: proven e8a238e6, owner 3b / V2-64
# dropped R1-30: proven e8a238e6, owner 3b / V2-64
# dropped R2-13: proven e8a238e6, owner 3b / V2-64
# dropped R2-17: proven e8a238e6, owner 3b / V2-64
# dropped R2-H1: proven e8a238e6, owner 3b / V2-64
# dropped R2-H6: proven e8a238e6, owner 3b / V2-64
# dropped R3-01: proven e8a238e6, owner 3b / V2-64
# dropped R3-03: proven e8a238e6, owner 3b / V2-64
# dropped R3-21: proven e8a238e6, owner 3b / V2-64
# dropped RF-B: proven e8a238e6, owner 3b / V2-64
# dropped RF-C: proven e8a238e6, owner 3b / V2-64
# dropped RF-H1: proven e8a238e6, owner 3b / V2-64
# dropped RF-I1: proven e8a238e6, owner 3b / V2-64
# dropped RF-J1: proven e8a238e6, owner 3b / V2-64
# dropped S2: proven e8a238e6, owner 3b / V2-64
# dropped S5: proven e8a238e6, owner 3b / V2-64
# dropped T4: proven e8a238e6, owner 3b / V2-64
# dropped X2: proven e8a238e6, owner 3b / V2-64
