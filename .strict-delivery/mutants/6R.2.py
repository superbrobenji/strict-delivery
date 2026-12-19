# Task 6R.2, refreshed and trimmed by Task 6R.2-F (stream-common :84-90, the five cuts of 2026-11-29, rules 1-5; the list of
# planted-bug-drops.txt names no 6R.2 id). Ids removed by a cut are `# dropped` lines with the rule number; ids re-pointed
# because the line moved are kept under their id with the new text. The ids RF-* are the hand-picked ids of the lines
# this task changes in scripts/release.py (gates/lib/managed.py has 6R.2-F.py); the R3-16, R3-19, R3-20 and R3-21 ids are
# the message parts of F-20261129-ppru.
M = {
    # dropped A5: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped A6: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped C2: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped C3: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped C4: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped C8: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped D1: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped D2: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped G1: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped H1: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped H2: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped H6: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped H7: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped H8: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped P1: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped P2: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped P3: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped R1-02: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # R1-03, R1-09, R1-15, R1-16, R1-22 and R2-01 stay dropped (the reasons of fix round 2b: equivalent, or an extra id of a
    # message whose other id stays); R2-15 too (R2-17 stays)
    # dropped R1-05: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    'R1-06': ('scripts/release.py', '                          object_pairs_hook=_no_repeated_key(rel))\n', '                          object_pairs_hook=None)\n'),
    # dropped S1: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped S10: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped S12: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped S6: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped S9: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped T1: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped T2: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped T5: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    'X1': ('scripts/release.py', '    if type(argv) is not list:\n', '    if not isinstance(argv, list):\n'),
    'X3': ('scripts/release.py', '    for i, arg in enumerate(argv):\n        if type(arg)', '    for i, arg in enumerate([]):\n        if type(arg)'),
    # fix round 2 ids that stay (R2-05 the message, R2-12 and R2-13 the parse hooks, R2-14 is RF-D below, R2-17 the message,
    # R2-H2..R2-H7 by hand); R2-H1 is re-pointed at the comparison before each write
    # fix round 3 (F-20261129-b7rp): one id per distinct message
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
    # dropped RF-I3: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped RF-J2: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped RF-J3: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped RF-K1: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped RF-K2: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped RF-K3: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped RF-K4: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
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
    'R1-06': ('tests.test_release',), 
    'X1': ('tests.test_release',),
    'X3': ('tests.test_release',),
    'R3-06': ('tests.test_release',),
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
# dropped: proven f769e1f18a8675a44ec06410095f8594b7bf1f2d tests=tests.test_release.HardeningRows.test_non_ascii_digits_refused,tests.test_release.VersionRows.test_bad_version_refused,tests.test_release.VersionRows.test_runs_as_a_script
# dropped: proven f769e1f18a8675a44ec06410095f8594b7bf1f2d tests=tests.test_release.VersionRows.test_not_greater_refused,tests.test_release.VersionRows.test_second_run_with_the_same_version_refused
# dropped: proven f769e1f18a8675a44ec06410095f8594b7bf1f2d tests=tests.test_release.ChangelogRows.test_changelog_rolled,tests.test_release.ChangelogRows.test_lines_that_are_not_near_misses_are_ignored,tests.test_release.ChangelogRows.test_unreleased_last_section,tests.test_release.DescriptorEntry.test_platform_without_dir_fd_is_refused_by_name,tests.test_release.DescriptorEntry.test_release_opens_the_root_descriptor_once_for_the_writes,tests.test_release.GeneratedChangelogs.test_generated_changelogs,tests.test_release.HardeningRows.test_base_exception_propagates,tests.test_release.HardeningRows.test_generated_environments_start_no_fsmonitor_daemon
# dropped: proven f769e1f18a8675a44ec06410095f8594b7bf1f2d tests=tests.test_release.ChangelogRows.test_changelog_rolled,tests.test_release.ChangelogRows.test_empty_unreleased_refused,tests.test_release.ChangelogRows.test_lines_that_are_not_near_misses_are_ignored,tests.test_release.ChangelogRows.test_near_miss_refused_with_the_line_number,tests.test_release.ChangelogRows.test_no_unreleased_refused,tests.test_release.ChangelogRows.test_two_unreleased_refused,tests.test_release.ChangelogRows.test_unreleased_last_section,tests.test_release.DescriptorEntry.test_platform_without_dir_fd_is_refused_by_name
# dropped: proven f769e1f18a8675a44ec06410095f8594b7bf1f2d tests=tests.test_release.TreeBranchDateRows.test_branch_names_printable_ascii_refused,tests.test_release.TreeBranchDateRows.test_branch_names_printable_ascii_refused_in_process
# dropped: proven f769e1f18a8675a44ec06410095f8594b7bf1f2d tests=tests.test_release.TreeBranchDateRows.test_branch_names_printable_ascii_refused,tests.test_release.TreeBranchDateRows.test_branch_names_printable_ascii_refused_in_process
# dropped: proven f769e1f18a8675a44ec06410095f8594b7bf1f2d tests=tests.test_release.SiteRows.test_json_key_repeated_refused,tests.test_release.SiteRows.test_json_repeated_key_refused
# dropped: proven f769e1f18a8675a44ec06410095f8594b7bf1f2d tests=tests.test_release.TreeBranchDateRows.test_branch_names_printable_ascii_refused,tests.test_release.TreeBranchDateRows.test_branch_names_printable_ascii_refused_in_process
# dropped: proven f769e1f18a8675a44ec06410095f8594b7bf1f2d tests=tests.test_release.TreeBranchDateRows.test_branch_names_printable_ascii_refused,tests.test_release.TreeBranchDateRows.test_branch_names_printable_ascii_refused_in_process
# dropped: proven f769e1f18a8675a44ec06410095f8594b7bf1f2d tests=tests.test_release.SiteRows.test_json_huge_integer_in_a_child_process,tests.test_release.SiteRows.test_json_huge_integer_in_process,tests.test_release.SiteRows.test_json_integer_band_under_a_lowered_limit
# dropped: proven f769e1f18a8675a44ec06410095f8594b7bf1f2d tests=tests.test_release.SiteRows.test_json_finite_numbers_accepted,tests.test_release.SiteRows.test_json_non_finite_numbers_refused
# dropped: proven f769e1f18a8675a44ec06410095f8594b7bf1f2d tests=tests.test_release.SiteRows.test_json_non_finite_numbers_refused
# dropped: proven f769e1f18a8675a44ec06410095f8594b7bf1f2d tests=tests.test_release.SiteRows.test_json_non_finite_numbers_refused
# dropped: proven f769e1f18a8675a44ec06410095f8594b7bf1f2d tests=tests.test_release.SiteRows.test_json_non_finite_numbers_refused
# dropped: proven f769e1f18a8675a44ec06410095f8594b7bf1f2d tests=tests.test_release.SiteRows.test_json_non_finite_numbers_refused
# dropped: proven f769e1f18a8675a44ec06410095f8594b7bf1f2d tests=tests.test_release.SiteRows.test_json_huge_integer_in_a_child_process,tests.test_release.SiteRows.test_json_huge_integer_in_process,tests.test_release.SiteRows.test_json_integer_band_under_a_lowered_limit
# dropped: proven f769e1f18a8675a44ec06410095f8594b7bf1f2d tests=tests.test_release.TreeBranchDateRows.test_refusal_order_after_base
# dropped: proven f769e1f18a8675a44ec06410095f8594b7bf1f2d tests=tests.test_release.SiteRows.test_malformed_or_foreign_block_refused
# dropped: proven f769e1f18a8675a44ec06410095f8594b7bf1f2d tests=tests.test_release.HardeningRows.test_huge_component
# dropped: proven f769e1f18a8675a44ec06410095f8594b7bf1f2d tests=tests.test_release.HardeningRows.test_outside_root_refused
# dropped: proven f769e1f18a8675a44ec06410095f8594b7bf1f2d tests=tests.test_release.HardeningRows.test_outside_root_refused,tests.test_release.HardeningRows.test_root_not_toplevel_refused,tests.test_release.HardeningRows.test_toplevel_not_utf8_refused,tests.test_release.PathMatrix.test_generated_path_matrix
