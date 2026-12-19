# Mutant table of Task 4d-mutants (stream-common :100 trim; the whole-task ids PR-4d did not hold): the 372 ids of the scratch tables
# ch/4d-mutants-4d.2.py (94 ids: `_build` and the module-level constants of docmove.py, host.py and init.py) and ch/4d-mutants-4d.3.py (278 ids: the lines, settings,
# protection, registers and githooks checks, check, main and the module constants of doctor.py), trimmed to the rules of .strict-delivery/mutants/4d.2.py and 4d.3.py:
# TRIM (stream-common :76, :83, :70, :84 rules 1, 2, 4 and 5, and :100; script ch/c27-scripts/c27_new.py on c23_trim.py, run 27 child C33): 372 ids before, 123 kept, 249 dropped, 33 kept ids sit on a guard condition or a guard statement (GUARD).
# Dropped per rule: :76 0, same 0, :83 0, :70 1, :84.1 77, :84.2 0, :84.4 0, :84.5 0, :84.1 and :100 171. Kept per target file: docmove.py 3 of 8, host.py 5 of 23, init.py 10 of 63, doctor.py 105 of 278.
# Rule sources: :76 old text exactly once at the head (3 ids re-pointed, listed below); `same mutation` = same (path, old, new) as an id of 4d.2.py, 4d.3.py or 4d.3-fr1.py; :83 = planted-bug-drops.txt rows of these ids;
# :70 one id per distinct message in a function; :84.1 per-operand ids only on guard conditions, every other condition keeps one id; :84.2 only boundary comparison variants stay; :84.4 operands enumerated by a generated path
# matrix keep one id per condition; :84.5 lines with a red-on-parent mutation transcript keep one id per condition; :100 (owner 2026-12-10, "cut them") a call, constant or argument statement that is not a condition,
# not a guard statement and not a message carries no id (`:84.1 and :100` lines: the id would otherwise have kept one id of its unit under :84.1).
# GUARD lists the kept ids that sit on a guard condition or on a guard statement (a message id is never on a condition). KILL as in the scratch tables.
# re-pointed (:76): d2-in-625-1 now mutates init.py:790 (old text `hooks_rel + "/"` occurs twice at the head (init.py:790 and :799); the id's line 625 of the scratch build is :790 (`_state_overlap` call), so the text names that call); then dropped under :84.1 and :100 (its dropped line below).
# re-pointed (:76): d2-in-625-3 now mutates init.py:790 (init.py renamed `extra.hooks` to `extra.hook_names`: the same line (init.py:790) with the new attribute name); then dropped under :84.1 and :100 (its dropped line below).
# re-pointed (:76): d2-in-626-2 now mutates init.py:791 (old text `"index"` occurs twice at the head (init.py:620 and :791); the id's line 626 of the scratch build is :791 (`for key in ("index", "receipts")`)); then dropped under :84.1 and :100 (its dropped line below).
# RESTORED (F-20261210-hs7g, task review C34 of 9b6587f, run 28 child C35; stream-common :100, controller decision D-F1; scripts ch/c28-scripts/c28_classify.py and c28_restore.py): 5 of the ids cut above are guard statements under :100 and are back in M, KILL and GUARD, rows byte for byte as before the cut (the counts of the CUT comment are before this restore). (d) exit-code constant: d3-dr-591-1 d3-dr-601-1 d3-dr-604-1 d3-dr-607-1 d3-dr-607-2.
# KEPT against main's drops (merge of origin/main 1e343f0a): d3-dr-348-2 d3-dr-500-3 d3-dr-519-4 d3-dr-519-6 d3-dr-519-7 d3-dr-532-1 stay in M, KILL and GUARD (GUARD where they were): the target line changed on the branch (FR1-c re-point) after main's proof 55de1359, so that proof does not cover them (fail closed).
M = {
    # dropped d2-dm-24-3: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped d2-dm-26-2: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped d2-dm-27-2: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped d2-ho-21-1: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped d2-ho-28-2: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped d2-ho-29-2: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped d2-ho-30-2: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped d2-in-561-5: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    'd2-in-562-2': ('gates/tools/init.py', '"migrate: required key is missing (superpowers documents are tracked)"', "'Xigrate: required key is missing (superpowers documents are tracked)'"),
    'd2-in-571-4': ('gates/tools/init.py', '        extra.migrate = answers.get("migrate") is True and not initialised  # Q13: no migration on an initialised repository', '        extra.migrate = answers.get("migrate") is not True and not initialised  # Q13: no migration on an initialised repository'),
    'd2-in-643-1': ('gates/tools/init.py', '                if not move_conflicts:  # a name ``plan_moves`` refused, ``rewrites`` refuses too: that is reported alone', '                if move_conflicts:  # a name ``plan_moves`` refused, ``rewrites`` refuses too: that is reported alone'),
    'd2-in-650-4': ('gates/tools/init.py', '                extra.rewrite_diffs.append((src_of.get(path, path), path, old[1] if old[0] == "text" else "", new))', '                extra.rewrite_diffs.append((src_of.get(path, path), path, old[1] if old[0] != "text" else "", new))'),
    'd2-in-656-2': ('gates/tools/init.py', '"initialised repository: document migration and branch protection are not offered"', "'Xnitialised repository: document migration and branch protection are not offered'"),
    'd2-in-657-4': ('gates/tools/init.py', '        elif answers["protect_base"] and not conflicts:', '        elif answers["protect_base"] and conflicts:'),
    'd3-dr-31-2': ('gates/tools/doctor.py', '"unset (Claude Code default)"', "'Xnset (Claude Code default)'"),
    # dropped d3-dr-158-1: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped d3-dr-268-2: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped d3-dr-269-3: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped d3-dr-275-1: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped d3-dr-278-1: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped d3-dr-286-1: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped d3-dr-299-1: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped d3-dr-307-1: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped d3-dr-308-4: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped d3-dr-308-7: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped d3-dr-309-1: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped d3-dr-320-1: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped d3-dr-326-1: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped d3-dr-331-1: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped d3-dr-337-1: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    'd3-dr-348-2': ('gates/tools/doctor.py', '        if ln.status != "FAIL":\n            continue\n        parts = ln.id.split', '        if ln.status == "FAIL":\n            continue\n        parts = ln.id.split'),  # re-pointed (FR1-c child 1): the FAIL filter moved into _register_fails, shared by _registers and existing; the same mutation, the filter inverted
    'd3-dr-364-1': ('gates/tools/doctor.py', '        if k in out:', '        if k not in out:'),
    'd3-dr-365-2': ('gates/tools/doctor.py', '"duplicate key"', "'Xuplicate key'"),
    'd3-dr-376-1': ('gates/tools/doctor.py', 'value != value', 'False'),
    'd3-dr-376-2': ('gates/tools/doctor.py', '    if value != value or value in (float("inf"), float("-inf")):', '    if value == value or value in (float("inf"), float("-inf")):'),
    'd3-dr-376-3': ('gates/tools/doctor.py', 'value in (float("inf"), float("-inf"))', 'False'),
    'd3-dr-376-4': ('gates/tools/doctor.py', '    if value != value or value in (float("inf"), float("-inf")):', '    if value != value or value not in (float("inf"), float("-inf")):'),
    'd3-dr-376-6': ('gates/tools/doctor.py', '"inf"', "'Xnf'"),
    'd3-dr-376-8': ('gates/tools/doctor.py', '"-inf"', "'Xinf'"),
    'd3-dr-377-2': ('gates/tools/doctor.py', '"not finite"', "'Xot finite'"),
    # dropped d3-dr-387-1: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped d3-dr-390-3: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped d3-dr-395-2: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped d3-dr-396-2: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped d3-dr-402-2: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped d3-dr-410-2: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped d3-dr-411-2: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped d3-dr-414-1: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped d3-dr-420-4: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped d3-dr-431-1: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped d3-dr-438-4: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped d3-dr-439-1: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped d3-dr-441-1: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped d3-dr-442-2: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped d3-dr-445-4: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped d3-dr-450-11: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped d3-dr-464-2: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped d3-dr-471-3: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped d3-dr-474-3: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped d3-dr-475-4: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    'd3-dr-500-3': ('gates/tools/doctor.py', '    if cfg["framework_version"] == pv:', '    if cfg["framework_version"] != pv:'),  # re-pointed (FR1-c child 1): the comparison moved into _version_line
    # dropped d3-dr-503-4: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
# re-pointed (FR1-c child 1): the line moved into _hooks_state; fix round 1 (K2) split that into _hooks_found, which holds this line unchanged
# 519-1 to 519-4, 519-6, 519-7 re-pointed (FR1-c child 1): the line moved into _hooks_state, one indent level less; fix round 1 (K2) moved it into _hooks_unsafe, text unchanged
    'd3-dr-519-4': ('gates/tools/doctor.py', '    unsafe = found is not None and not _dir_safe(found[0], found[1])', '    unsafe = found is not None and _dir_safe(found[0], found[1])'),
    # dropped d3-dr-519-5: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    'd3-dr-519-6': ('gates/tools/doctor.py', '    unsafe = found is not None and not _dir_safe(found[0], found[1])', '    unsafe = found is not None and not _dir_safe(found[1], found[1])'),
    'd3-dr-519-7': ('gates/tools/doctor.py', '    unsafe = found is not None and not _dir_safe(found[0], found[1])', '    unsafe = found is not None and not _dir_safe(found[0], found[2])'),
    'd3-dr-522-4': ('gates/tools/doctor.py', '        lines.append(_fail("extras", "cannot be checked: %s" % _why(e)))', '        lines.append(_fail("extras", \'Xannot be checked: %s\' % _why(e)))'),
    # dropped d3-dr-525-1: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    'd3-dr-532-1': ('gates/tools/doctor.py', '    for id_, rel, style, render in _blocks():\n        if pv is None:', '    for id_, rel, style, render in _blocks():\n        if pv is not None:'),  # re-pointed (FR1-c child 1): the tuple of the two blocks moved into _blocks()
    'd3-dr-545-2': ('gates/tools/doctor.py', '"GIT_INDEX_FILE"', "'XIT_INDEX_FILE'"),
# 546-1 to 551-1 re-pointed (FR1-c child 1): the closure _tracked became the function _tracked_hits, one indent level less
    'd3-dr-548-1': ('gates/tools/doctor.py', '            regular = stat.S_ISREG(os.lstat(os.path.join(root, idx)).st_mode)', '            regular = stat.S_ISREG(os.stat(os.path.join(root, idx)).st_mode)'),
    'd3-dr-548-2': ('gates/tools/doctor.py', ', idx', ''),
    'd3-dr-550-1': ('gates/tools/doctor.py', '            regular = False', '            regular = True'),
    'd3-dr-551-1': ('gates/tools/doctor.py', '        if not regular:', '        if regular:'),
# re-pointed (FR1-c child 1): the hit list is _tracked_hits' return
    'd3-dr-569-2': ('gates/tools/doctor.py', '"args: must be a list of str"', "'Xrgs: must be a list of str'"),
    'd3-dr-572-2': ('gates/tools/doctor.py', '"--root is required"', "'X-root is required'"),
    'd3-dr-590-2': ('gates/tools/doctor.py', '    if type(argv) is not list or any(type(a) is not str for a in argv):\n        sys.stderr.write("usage: python3 -m gates.tools.doctor --root R [--json]\\n")', "    if type(argv) is not list or any(type(a) is not str for a in argv):\n        sys.stderr.write('Xsage: python3 -m gates.tools.doctor --root R [--json]\\n')"),
    'd3-dr-607-2': ('gates/tools/doctor.py', '    return 0 if res.ok() else 1', '    return 0 if res.ok() else 2'),
    'd3-dr-610-1': ('gates/tools/doctor.py', 'if __name__ == "__main__":', 'if __name__ != "__main__":'),
}
KILL = {
    'd2-in-562-2': ('tests.test_init',),
    'd2-in-571-4': ('tests.test_init',),
    'd2-in-643-1': ('tests.test_init',),
    'd2-in-650-4': ('tests.test_init',),
    'd2-in-656-2': ('tests.test_init',),
    'd2-in-657-4': ('tests.test_init',),
    'd3-dr-31-2': ('tests.test_doctor',),
    'd3-dr-348-2': ('tests.test_doctor_registers',),
    'd3-dr-364-1': ('tests.test_doctor',),
    'd3-dr-365-2': ('tests.test_doctor',),
    'd3-dr-376-1': ('tests.test_doctor',),
    'd3-dr-376-2': ('tests.test_doctor',),
    'd3-dr-376-3': ('tests.test_doctor',),
    'd3-dr-376-4': ('tests.test_doctor',),
    'd3-dr-376-6': ('tests.test_doctor',),
    'd3-dr-376-8': ('tests.test_doctor',),
    'd3-dr-377-2': ('tests.test_doctor',),
    'd3-dr-500-3': ('tests.test_doctor',),
    'd3-dr-519-4': ('tests.test_doctor',),
    'd3-dr-519-6': ('tests.test_doctor',),
    'd3-dr-519-7': ('tests.test_doctor',),
    'd3-dr-522-4': ('tests.test_doctor',),
    'd3-dr-532-1': ('tests.test_doctor',),
    'd3-dr-545-2': ('tests.test_doctor_registers',),  # the same (main run 49659709935 survivor; #78 moves the GIT_INDEX_FILE block), :76
    'd3-dr-548-1': ('tests.test_doctor_registers',),  # the same (main run 49659709935 survivor), :76
    'd3-dr-548-2': ('tests.test_doctor_registers',),  # killer moved by 3cab3c2c's split (TestRowsLate.test_doctor_generated_git_index_file), :76
    'd3-dr-550-1': ('tests.test_doctor_registers',),  # the same
    'd3-dr-551-1': ('tests.test_doctor_registers',),  # the same (main run 49659709935 survivor), :76
    'd3-dr-569-2': ('tests.test_doctor',),
    'd3-dr-572-2': ('tests.test_doctor',),
    'd3-dr-590-2': ('tests.test_doctor',),
    'd3-dr-607-2': ('tests.test_doctor',),
    'd3-dr-610-1': ('tests.test_doctor',),
}
GUARD = (
    'd3-dr-364-1',
    'd3-dr-376-1',
    'd3-dr-376-2',
    'd3-dr-376-3',
    'd3-dr-376-4',
    'd3-dr-376-6',
    'd3-dr-376-8',
    'd3-dr-519-4',
    'd3-dr-519-6',
    'd3-dr-519-7',
    'd3-dr-545-2',
    'd3-dr-548-1',
    'd3-dr-548-2',
    'd3-dr-550-1',
    'd3-dr-551-1',
    'd3-dr-607-2',
)
# dropped d2-dm-21-2: :84.1 and :100: constant statement, not a condition or a guard (<module>:21)
# dropped d2-dm-21-4: :84.1 and :100: constant statement, not a condition or a guard (<module>:21)
# dropped d2-dm-22-2: :84.1 and :100: constant statement, not a condition or a guard (<module>:22)
# dropped d2-dm-23-2: :84.1 and :100: constant statement, not a condition or a guard (<module>:23)
# dropped d2-dm-23-4: :84.1 and :100: constant statement, not a condition or a guard (<module>:23)
# dropped d2-ho-20-1: :84.1 and :100: constant statement, not a condition or a guard (<module>:20)
# dropped d2-ho-22-2: :84.1 and :100: constant statement, not a condition or a guard (<module>:22)
# dropped d2-ho-22-3: :84.1 and :100: constant statement, not a condition or a guard (<module>:22)
# dropped d2-ho-22-5: :84.1 and :100: constant statement, not a condition or a guard (<module>:22)
# dropped d2-ho-22-6: :84.1 and :100: constant statement, not a condition or a guard (<module>:22)
# dropped d2-ho-23-2: :84.1 and :100: constant statement, not a condition or a guard (<module>:22)
# dropped d2-ho-23-4: :84.1 and :100: constant statement, not a condition or a guard (<module>:22)
# dropped d2-ho-23-5: :84.1 and :100: constant statement, not a condition or a guard (<module>:22)
# dropped d2-ho-23-7: :84.1 and :100: constant statement, not a condition or a guard (<module>:22)
# dropped d2-ho-23-8: :84.1 and :100: constant statement, not a condition or a guard (<module>:22)
# dropped d2-ho-24-10: :84.1 and :100: constant statement, not a condition or a guard (<module>:24)
# dropped d2-ho-24-12: :84.1 and :100: constant statement, not a condition or a guard (<module>:24)
# dropped d2-ho-24-2: :84.1 and :100: constant statement, not a condition or a guard (<module>:24)
# dropped d2-ho-24-4: :84.1 and :100: constant statement, not a condition or a guard (<module>:24)
# dropped d2-ho-24-6: :84.1 and :100: constant statement, not a condition or a guard (<module>:24)
# dropped d2-ho-24-8: :84.1 and :100: constant statement, not a condition or a guard (<module>:24)
# dropped d2-ho-25-2: :84.1 and :100: constant statement, not a condition or a guard (<module>:25)
# dropped d2-ho-26-2: :84.1 and :100: constant statement, not a condition or a guard (<module>:25)
# dropped d2-in-66-1: :84.1 and :100: constant statement, not a condition or a guard (<module>:69)
# dropped d2-in-80-1: :84.1 and :100: argument statement, not a condition or a guard (<module>:83)
# dropped d2-in-81-1: :84.1 and :100: constant statement, not a condition or a guard (<module>:84)
# dropped d2-in-82-1: :84.1 and :100: constant statement, not a condition or a guard (<module>:85)
# dropped d2-in-560-2: :84.1 not a guard condition: one id kept (d2-in-560-3) at gates/tools/init.py:721 _build
# dropped d2-in-560-4: :84.1 not a guard condition: one id kept (d2-in-560-3) at gates/tools/init.py:721 _build
# dropped d2-in-561-4: :84.1 not a guard condition: one id kept (d2-in-561-5) at gates/tools/init.py:722 _build
# dropped d2-in-563-2: :84.1 and :100: constant statement, not a condition or a guard (_build:724)
# dropped d2-in-571-1: :84.1 not a guard condition: one id kept (d2-in-571-4) at gates/tools/init.py:734 _build
# dropped d2-in-571-3: :84.1 not a guard condition: one id kept (d2-in-571-4) at gates/tools/init.py:734 _build
# dropped d2-in-571-5: :84.1 not a guard condition: one id kept (d2-in-571-4) at gates/tools/init.py:734 _build
# dropped d2-in-571-6: :84.1 not a guard condition: one id kept (d2-in-571-4) at gates/tools/init.py:734 _build
# dropped d2-in-571-7: :84.1 not a guard condition: one id kept (d2-in-571-4) at gates/tools/init.py:734 _build
# dropped d2-in-608-1: :84.1 and :100: constant statement, not a condition or a guard (_build:771)
# dropped d2-in-625-1: :84.1 and :100: argument statement, not a condition or a guard (_build:790)
# dropped d2-in-625-3: :84.1 and :100: constant statement, not a condition or a guard (_build:790)
# dropped d2-in-626-2: :84.1 and :100: constant statement, not a condition or a guard (_build:791)
# dropped d2-in-626-4: :84.1 and :100: constant statement, not a condition or a guard (_build:791)
# dropped d2-in-627-2: :84.1 and :100: constant statement, not a condition or a guard (_build:792)
# dropped d2-in-629-2: :84.1 and :100: constant statement, not a condition or a guard (_build:793)
# dropped d2-in-629-4: :84.1 and :100: constant statement, not a condition or a guard (_build:793)
# dropped d2-in-633-1: :84.1 and :100: call statement, not a condition or a guard (_build:805)
# dropped d2-in-636-10: :84.1 and :100: constant statement, not a condition or a guard (_build:808)
# dropped d2-in-636-12: :84.1 and :100: constant statement, not a condition or a guard (_build:808)
# dropped d2-in-636-2: :84.1 and :100: constant statement, not a condition or a guard (_build:808)
# dropped d2-in-636-4: :84.1 and :100: constant statement, not a condition or a guard (_build:808)
# dropped d2-in-636-6: :84.1 and :100: constant statement, not a condition or a guard (_build:808)
# dropped d2-in-636-8: :84.1 and :100: constant statement, not a condition or a guard (_build:808)
# dropped d2-in-649-1: :84.1 and :100: argument statement, not a condition or a guard (_build:821)
# dropped d2-in-650-1: :84.1 and :100: argument statement, not a condition or a guard (_build:822)
# dropped d2-in-650-2: :84.1 and :100: constant statement, not a condition or a guard (_build:822)
# dropped d2-in-650-3: :84.1 not a guard condition: one id kept (d2-in-650-4) at gates/tools/init.py:822 _build
# dropped d2-in-650-6: :84.1 not a guard condition: one id kept (d2-in-650-4) at gates/tools/init.py:822 _build
# dropped d2-in-650-7: :84.1 and :100: constant statement, not a condition or a guard (_build:822)
# dropped d2-in-654-1: :84.1 and :100: constant statement, not a condition or a guard (_build:826)
# dropped d2-in-655-1: :84.1 not a guard condition: one id kept (d2-in-655-9) at gates/tools/init.py:827 _build
# dropped d2-in-655-10: :84.1 not a guard condition: one id kept (d2-in-655-9) at gates/tools/init.py:827 _build
# dropped d2-in-655-2: :84.1 not a guard condition: one id kept (d2-in-655-9) at gates/tools/init.py:827 _build
# dropped d2-in-655-3: :84.1 not a guard condition: one id kept (d2-in-655-9) at gates/tools/init.py:827 _build
# dropped d2-in-655-5: :84.1 not a guard condition: one id kept (d2-in-655-9) at gates/tools/init.py:827 _build
# dropped d2-in-655-6: :84.1 not a guard condition: one id kept (d2-in-655-9) at gates/tools/init.py:827 _build
# dropped d2-in-655-8: :84.1 not a guard condition: one id kept (d2-in-655-9) at gates/tools/init.py:827 _build
# dropped d2-in-657-1: :84.1 not a guard condition: one id kept (d2-in-657-4) at gates/tools/init.py:829 _build
# dropped d2-in-657-3: :84.1 not a guard condition: one id kept (d2-in-657-4) at gates/tools/init.py:829 _build
# dropped d2-in-657-5: :84.1 not a guard condition: one id kept (d2-in-657-4) at gates/tools/init.py:829 _build
# dropped d2-in-658-2: :84.1 and :100: constant statement, not a condition or a guard (_build:830)
# dropped d2-in-675-1: :84.1 and :100: argument statement, not a condition or a guard (_build:853)
# dropped d2-in-675-2: :84.1 and :100: argument statement, not a condition or a guard (_build:853)
# dropped d2-in-675-3: :84.1 and :100: argument statement, not a condition or a guard (_build:853)
# dropped d2-in-675-4: :84.1 and :100: argument statement, not a condition or a guard (_build:853)
# dropped d2-in-675-5: :84.1 and :100: argument statement, not a condition or a guard (_build:853)
# dropped d2-in-676-1: :84.1 and :100: argument statement, not a condition or a guard (_build:853)
# dropped d2-in-676-2: :84.1 and :100: argument statement, not a condition or a guard (_build:853)
# dropped d3-dr-28-2: :84.1 and :100: constant statement, not a condition or a guard (<module>:28)
# dropped d3-dr-29-2: :84.1 and :100: constant statement, not a condition or a guard (<module>:29)
# dropped d3-dr-30-2: :84.1 and :100: constant statement, not a condition or a guard (<module>:30)
# dropped d3-dr-37-1: :84.1 and :100: constant statement, not a condition or a guard (<module>:37)
# dropped d3-dr-153-1: :84.1 and :100: constant statement, not a condition or a guard (_framework_sha:153)
# dropped d3-dr-262-1: :84.1 and :100: constant statement, not a condition or a guard (_Ci.__init__:262)
# dropped d3-dr-263-1: :84.1 and :100: constant statement, not a condition or a guard (_Ci.__init__:263)
# dropped d3-dr-267-2: :84.1 and :100: constant statement, not a condition or a guard (_Ci.__init__:267)
# dropped d3-dr-268-1: :84.1 not a guard condition: one id kept (d3-dr-268-2) at gates/tools/doctor.py:268 _Ci.__init__
# dropped d3-dr-268-3: :84.1 not a guard condition: one id kept (d3-dr-268-2) at gates/tools/doctor.py:268 _Ci.__init__
# dropped d3-dr-268-4: :84.1 not a guard condition: one id kept (d3-dr-268-2) at gates/tools/doctor.py:268 _Ci.__init__
# dropped d3-dr-268-5: :84.1 not a guard condition: one id kept (d3-dr-268-2) at gates/tools/doctor.py:268 _Ci.__init__
# dropped d3-dr-268-6: :84.1 not a guard condition: one id kept (d3-dr-268-2) at gates/tools/doctor.py:268 _Ci.__init__
# dropped d3-dr-269-2: :84.1 and :100: constant statement, not a condition or a guard (_Ci.__init__:269)
# dropped d3-dr-269-4: :84.1 not a guard condition: one id kept (d3-dr-269-3) at gates/tools/doctor.py:269 _Ci.__init__
# dropped d3-dr-269-6: :84.1 and :100: constant statement, not a condition or a guard (_Ci.__init__:269)
# dropped d3-dr-271-2: :84.1 and :100: constant statement, not a condition or a guard (_Ci.__init__:271)
# dropped d3-dr-271-4: :84.1 and :100: constant statement, not a condition or a guard (_Ci.__init__:271)
# dropped d3-dr-289-2: :84.1 and :100: constant statement, not a condition or a guard (_githooks:289)
# dropped d3-dr-289-3: :84.1 and :100: argument statement, not a condition or a guard (_githooks:289)
# dropped d3-dr-289-5: :84.1 and :100: constant statement, not a condition or a guard (_githooks:289)
# dropped d3-dr-294-2: :84.1 and :100: constant statement, not a condition or a guard (_githooks:294)
# dropped d3-dr-297-2: :84.1 and :100: constant statement, not a condition or a guard (_githooks:297)
# dropped d3-dr-297-3: :84.1 and :100: argument statement, not a condition or a guard (_githooks:297)
# dropped d3-dr-299-2: :84.1 not a guard condition: one id kept (d3-dr-299-1) at gates/tools/doctor.py:299 _githooks
# dropped d3-dr-300-2: :84.1 and :100: constant statement, not a condition or a guard (_githooks:300)
# dropped d3-dr-308-2: :84.1 and :100: constant statement, not a condition or a guard (_ci_line:308)
# dropped d3-dr-308-8: :84.1 not a guard condition: one id kept (d3-dr-308-7) at gates/tools/doctor.py:308 _ci_line
# dropped d3-dr-310-2: :84.1 and :100: constant statement, not a condition or a guard (_ci_line:310)
# dropped d3-dr-310-4: :84.1 and :100: constant statement, not a condition or a guard (_ci_line:310)
# dropped d3-dr-311-2: :84.1 and :100: constant statement, not a condition or a guard (_ci_line:311)
# dropped d3-dr-319-2: :84.1 and :100: constant statement, not a condition or a guard (_block_line:319)
# dropped d3-dr-320-2: :84.1 not a guard condition: one id kept (d3-dr-320-1) at gates/tools/doctor.py:320 _block_line
# dropped d3-dr-321-2: :84.1 and :100: constant statement, not a condition or a guard (_block_line:321)
# dropped d3-dr-326-2: :84.1 not a guard condition: one id kept (d3-dr-326-1) at gates/tools/doctor.py:326 _block_line
# dropped d3-dr-327-2: :84.1 and :100: constant statement, not a condition or a guard (_block_line:327)
# dropped d3-dr-328-1: :84.1 and :100: argument statement, not a condition or a guard (_block_line:328)
# dropped d3-dr-328-2: :84.1 and :100: argument statement, not a condition or a guard (_block_line:328)
# dropped d3-dr-328-4: :84.1 and :100: constant statement, not a condition or a guard (_block_line:328)
# dropped d3-dr-330-2: :70 same message as d3-dr-325-2 in _block_line (stream-common :70, one id per distinct message in a risky function; owner 2026-11-28)
# dropped d3-dr-330-3: :84.1 and :100: constant statement, not a condition or a guard (_block_line:330)
# dropped d3-dr-343-2: :84.1 and :100: constant statement, not a condition or a guard (_registers:343)
# dropped d3-dr-345-2: :84.1 and :100: constant statement, not a condition or a guard (_registers:345)
# dropped d3-dr-348-1: :84.1 not a guard condition: one id kept (d3-dr-348-2) at gates/tools/doctor.py:348 _registers
# dropped d3-dr-348-4: :84.1 not a guard condition: one id kept (d3-dr-348-2) at gates/tools/doctor.py:348 _registers
# dropped d3-dr-348-5: :84.1 not a guard condition: one id kept (d3-dr-348-2) at gates/tools/doctor.py:348 _registers
# dropped d3-dr-348-6: :84.1 not a guard condition: one id kept (d3-dr-348-2) at gates/tools/doctor.py:348 _registers
# dropped d3-dr-350-2: :84.1 and :100: constant statement, not a condition or a guard (_registers:350)
# dropped d3-dr-350-4: :84.1 and :100: constant statement, not a condition or a guard (_registers:350)
# dropped d3-dr-371-2: :84.1 and :100: constant statement, not a condition or a guard (_constant:371)
# dropped d3-dr-386-2: :84.1 and :100: constant statement, not a condition or a guard (_settings:386)
# dropped d3-dr-386-3: :84.1 and :100: constant statement, not a condition or a guard (_settings:386)
# dropped d3-dr-387-2: :84.1 not a guard condition: one id kept (d3-dr-387-1) at gates/tools/doctor.py:387 _settings
# dropped d3-dr-391-2: :84.1 and :100: constant statement, not a condition or a guard (_settings:391)
# dropped d3-dr-392-1: :84.1 and :100: argument statement, not a condition or a guard (_settings:392)
# dropped d3-dr-392-2: :84.1 and :100: argument statement, not a condition or a guard (_settings:392)
# dropped d3-dr-392-3: :84.1 and :100: argument statement, not a condition or a guard (_settings:392)
# dropped d3-dr-393-1: :84.1 and :100: argument statement, not a condition or a guard (_settings:392)
# dropped d3-dr-395-3: :84.1 and :100: constant statement, not a condition or a guard (_settings:395)
# dropped d3-dr-396-1: :84.1 not a guard condition: one id kept (d3-dr-396-2) at gates/tools/doctor.py:396 _settings
# dropped d3-dr-409-2: :84.1 and :100: constant statement, not a condition or a guard (_subagents:409)
# dropped d3-dr-409-3: :84.1 and :100: argument statement, not a condition or a guard (_subagents:409)
# dropped d3-dr-410-1: :84.1 not a guard condition: one id kept (d3-dr-410-2) at gates/tools/doctor.py:410 _subagents
# dropped d3-dr-415-2: :84.1 and :100: constant statement, not a condition or a guard (_subagents:415)
# dropped d3-dr-420-2: :84.1 and :100: constant statement, not a condition or a guard (_subagents:420)
# dropped d3-dr-422-2: :84.1 and :100: constant statement, not a condition or a guard (_subagents:422)
# dropped d3-dr-423-2: :84.1 and :100: constant statement, not a condition or a guard (_subagents:423)
# dropped d3-dr-423-4: :84.1 and :100: constant statement, not a condition or a guard (_subagents:423)
# dropped d3-dr-430-2: :84.1 and :100: constant statement, not a condition or a guard (_protection:430)
# dropped d3-dr-431-2: :84.1 not a guard condition: one id kept (d3-dr-431-1) at gates/tools/doctor.py:431 _protection
# dropped d3-dr-432-2: :84.1 and :100: constant statement, not a condition or a guard (_protection:432)
# dropped d3-dr-433-2: :84.1 and :100: constant statement, not a condition or a guard (_protection:433)
# dropped d3-dr-436-1: :84.1 and :100: constant statement, not a condition or a guard (_protection:436)
# dropped d3-dr-438-2: :84.1 and :100: constant statement, not a condition or a guard (_protection:438)
# dropped d3-dr-439-2: :84.1 not a guard condition: one id kept (d3-dr-439-1) at gates/tools/doctor.py:439 _protection
# dropped d3-dr-440-2: :84.1 and :100: constant statement, not a condition or a guard (_protection:440)
# dropped d3-dr-441-2: :84.1 not a guard condition: one id kept (d3-dr-441-1) at gates/tools/doctor.py:441 _protection
# dropped d3-dr-441-4: :84.1 not a guard condition: one id kept (d3-dr-441-1) at gates/tools/doctor.py:441 _protection
# dropped d3-dr-441-5: :84.1 not a guard condition: one id kept (d3-dr-441-1) at gates/tools/doctor.py:441 _protection
# dropped d3-dr-441-6: :84.1 not a guard condition: one id kept (d3-dr-441-1) at gates/tools/doctor.py:441 _protection
# dropped d3-dr-444-2: :84.1 and :100: constant statement, not a condition or a guard (_protection:444)
# dropped d3-dr-444-4: :84.1 and :100: constant statement, not a condition or a guard (_protection:444)
# dropped d3-dr-445-2: :84.1 and :100: constant statement, not a condition or a guard (_protection:445)
# dropped d3-dr-470-2: :84.1 and :100: constant statement, not a condition or a guard (_lines:470)
# dropped d3-dr-471-1: :84.1 not a guard condition: one id kept (d3-dr-471-3) at gates/tools/doctor.py:471 _lines
# dropped d3-dr-471-2: :84.1 not a guard condition: one id kept (d3-dr-471-3) at gates/tools/doctor.py:471 _lines
# dropped d3-dr-471-4: :84.1 not a guard condition: one id kept (d3-dr-471-3) at gates/tools/doctor.py:471 _lines
# dropped d3-dr-471-5: :84.1 not a guard condition: one id kept (d3-dr-471-3) at gates/tools/doctor.py:471 _lines
# dropped d3-dr-471-6: :84.1 not a guard condition: one id kept (d3-dr-471-3) at gates/tools/doctor.py:471 _lines
# dropped d3-dr-472-2: :84.1 and :100: constant statement, not a condition or a guard (_lines:472)
# dropped d3-dr-475-2: :84.1 and :100: constant statement, not a condition or a guard (_lines:475)
# dropped d3-dr-480-2: :84.1 and :100: constant statement, not a condition or a guard (_lines:480)
# dropped d3-dr-485-2: :84.1 and :100: constant statement, not a condition or a guard (_lines:485)
# dropped d3-dr-485-4: :84.1 and :100: constant statement, not a condition or a guard (_lines:485)
# dropped d3-dr-489-2: :84.1 and :100: constant statement, not a condition or a guard (_lines:489)
# dropped d3-dr-489-4: :84.1 and :100: constant statement, not a condition or a guard (_lines:489)
# dropped d3-dr-491-2: :84.1 and :100: constant statement, not a condition or a guard (_lines:491)
# dropped d3-dr-492-2: :84.1 and :100: constant statement, not a condition or a guard (_lines:492)
# dropped d3-dr-494-1: :84.1 and :100: constant statement, not a condition or a guard (_lines:494)
# dropped d3-dr-498-2: :84.1 and :100: constant statement, not a condition or a guard (_lines:498)
# dropped d3-dr-500-2: :84.1 not a guard condition: one id kept (d3-dr-500-3) at gates/tools/doctor.py:500 _lines
# dropped d3-dr-501-2: :84.1 and :100: constant statement, not a condition or a guard (_lines:501)
# dropped d3-dr-503-2: :84.1 and :100: constant statement, not a condition or a guard (_lines:503)
# dropped d3-dr-504-2: :84.1 and :100: constant statement, not a condition or a guard (_lines:503)
# dropped d3-dr-506-1: :84.1 and :100: constant statement, not a condition or a guard (_lines:506)
# dropped d3-dr-507-1: :84.1 and :100: constant statement, not a condition or a guard (_lines:507)
# dropped d3-dr-514-1: :84.1 not a guard condition: one id kept (d3-dr-514-2) at gates/tools/doctor.py:514 _lines
# dropped d3-dr-514-3: :84.1 not a guard condition: one id kept (d3-dr-514-2) at gates/tools/doctor.py:514 _lines
# dropped d3-dr-514-4: :84.1 not a guard condition: one id kept (d3-dr-514-2) at gates/tools/doctor.py:514 _lines
# dropped d3-dr-522-2: :84.1 and :100: constant statement, not a condition or a guard (_lines:522)
# dropped d3-dr-523-2: :84.1 not a guard condition: one id kept (d3-dr-523-1) at gates/tools/doctor.py:523 _lines
# dropped d3-dr-524-2: :84.1 and :100: constant statement, not a condition or a guard (_lines:524)
# dropped d3-dr-525-3: :84.1 not a guard condition: one id kept (d3-dr-525-1) at gates/tools/doctor.py:525 _lines
# dropped d3-dr-526-2: :84.1 not a guard condition: one id kept (d3-dr-526-1) at gates/tools/doctor.py:526 _lines
# dropped d3-dr-527-2: :84.1 and :100: constant statement, not a condition or a guard (_lines:527)
# dropped d3-dr-529-2: :84.1 and :100: constant statement, not a condition or a guard (_lines:529)
# dropped d3-dr-530-2: :84.1 and :100: constant statement, not a condition or a guard (_lines:530)
# dropped d3-dr-530-4: :84.1 and :100: constant statement, not a condition or a guard (_lines:530)
# dropped d3-dr-531-2: :84.1 and :100: constant statement, not a condition or a guard (_lines:530)
# dropped d3-dr-531-4: :84.1 and :100: constant statement, not a condition or a guard (_lines:530)
# dropped d3-dr-532-2: :84.1 not a guard condition: one id kept (d3-dr-532-1) at gates/tools/doctor.py:532 _lines
# dropped d3-dr-536-2: :84.1 and :100: constant statement, not a condition or a guard (_lines:536)
# dropped d3-dr-541-2: :84.1 and :100: constant statement, not a condition or a guard (_lines._indexes:541)
# dropped d3-dr-542-2: :84.1 not a guard condition: one id kept (d3-dr-542-3) at gates/tools/doctor.py:542 _lines
# dropped d3-dr-542-4: :84.1 not a guard condition: one id kept (d3-dr-542-3) at gates/tools/doctor.py:542 _lines
# dropped d3-dr-554-1: :84.1 and :100: assignment statement, not a condition or a guard (_lines._tracked:554)
# dropped d3-dr-555-2: :84.1 and :100: constant statement, not a condition or a guard (_lines._tracked:555)
# dropped d3-dr-555-4: :84.1 and :100: constant statement, not a condition or a guard (_lines._tracked:555)
# dropped d3-dr-555-6: :84.1 and :100: constant statement, not a condition or a guard (_lines._tracked:555)
# dropped d3-dr-557-2: :84.1 and :100: constant statement, not a condition or a guard (_lines:557)
# dropped d3-dr-559-2: :84.1 and :100: constant statement, not a condition or a guard (_lines:559)
# dropped d3-dr-560-2: :84.1 and :100: constant statement, not a condition or a guard (_lines:560)
# dropped d3-dr-561-2: :84.1 and :100: constant statement, not a condition or a guard (_lines:561)
# dropped d3-dr-561-6: :84.1 and :100: constant statement, not a condition or a guard (_lines:561)
# dropped d3-dr-561-8: :84.1 and :100: constant statement, not a condition or a guard (_lines:561)
# dropped d3-dr-562-2: :84.1 and :100: constant statement, not a condition or a guard (_lines:562)
# dropped d3-dr-568-1: :84.1 not a guard condition: one id kept (d3-dr-568-3) at gates/tools/doctor.py:568 check
# dropped d3-dr-568-2: :84.1 not a guard condition: one id kept (d3-dr-568-3) at gates/tools/doctor.py:568 check
# dropped d3-dr-568-4: :84.1 not a guard condition: one id kept (d3-dr-568-3) at gates/tools/doctor.py:568 check
# dropped d3-dr-568-5: :84.1 not a guard condition: one id kept (d3-dr-568-3) at gates/tools/doctor.py:568 check
# dropped d3-dr-568-6: :84.1 not a guard condition: one id kept (d3-dr-568-3) at gates/tools/doctor.py:568 check
# dropped d3-dr-568-7: :84.1 not a guard condition: one id kept (d3-dr-568-3) at gates/tools/doctor.py:568 check
# dropped d3-dr-570-2: :84.1 and :100: constant statement, not a condition or a guard (check:570)
# dropped d3-dr-571-2: :84.1 not a guard condition: one id kept (d3-dr-571-1) at gates/tools/doctor.py:571 check
# dropped d3-dr-573-2: :84.1 and :100: constant statement, not a condition or a guard (check:573)
# dropped d3-dr-581-5: :84.1 and :100: argument statement, not a condition or a guard (format_lines:581)
# dropped d3-dr-589-1: :84.1 not a guard condition: one id kept (d3-dr-589-3) at gates/tools/doctor.py:589 main
# dropped d3-dr-589-2: :84.1 not a guard condition: one id kept (d3-dr-589-3) at gates/tools/doctor.py:589 main
# dropped d3-dr-589-4: :84.1 not a guard condition: one id kept (d3-dr-589-3) at gates/tools/doctor.py:589 main
# dropped d3-dr-589-5: :84.1 not a guard condition: one id kept (d3-dr-589-3) at gates/tools/doctor.py:589 main
# dropped d3-dr-589-6: :84.1 not a guard condition: one id kept (d3-dr-589-3) at gates/tools/doctor.py:589 main
# dropped d3-dr-589-7: :84.1 not a guard condition: one id kept (d3-dr-589-3) at gates/tools/doctor.py:589 main
# dropped d3-dr-592-1: :84.1 and :100: call statement, not a condition or a guard (main:592)
# dropped d3-dr-593-1: :84.1 and :100: constant statement, not a condition or a guard (main:593)
# dropped d3-dr-594-1: :84.1 not a guard condition: one id kept (d3-dr-594-2) at gates/tools/doctor.py:594 main
# dropped d3-dr-594-4: :84.1 not a guard condition: one id kept (d3-dr-594-2) at gates/tools/doctor.py:594 main
# dropped d3-dr-595-1: :84.1 and :100: constant statement, not a condition or a guard (main:595)
# dropped d3-dr-595-2: :84.1 and :100: constant statement, not a condition or a guard (main:595)
# dropped d3-dr-596-1: :84.1 not a guard condition: one id kept (d3-dr-596-2) at gates/tools/doctor.py:596 main
# dropped d3-dr-596-4: :84.1 not a guard condition: one id kept (d3-dr-596-2) at gates/tools/doctor.py:596 main
# dropped d3-dr-597-1: :84.1 and :100: constant statement, not a condition or a guard (main:597)
# dropped d3-dr-597-2: :84.1 and :100: constant statement, not a condition or a guard (main:597)
# dropped d3-dr-599-2: :84.1 and :100: constant statement, not a condition or a guard (main:599)
# dropped d3-dr-602-2: :84.1 not a guard condition: one id kept (d3-dr-602-1) at gates/tools/doctor.py:602 main
# dropped d3-dr-605-2: :84.1 and :100: constant statement, not a condition or a guard (main:605)
# dropped d3-dr-606-1: :84.1 and :100: constant statement, not a condition or a guard (main:606)
# dropped d3-dr-610-3: :84.1 not a guard condition: one id kept (d3-dr-610-1) at gates/tools/doctor.py:610 <module>
# dropped d3-dr-611-1: :84.1 and :100: constant statement, not a condition or a guard (<module>:611)
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_init.RootRefusalTest.test_m1_root_refused_at_the_write,tests.test_init.RootRefusalTest.test_x1_root_refused_at_a_later_write,tests.test_init.TestAnswerValues.test_base_branch,tests.test_init.TestAnswerValues.test_booleans,tests.test_init.TestAnswerValues.test_command_texts_round_trip,tests.test_init.TestAnswerValues.test_commands_shape_and_types,tests.test_init.TestAnswerValues.test_merge_mode,tests.test_init.TestAnswerValues.test_migrate_and_key_order
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_init.TestAnswerValues.test_migrate_and_key_order,tests.test_init.TestAnswers.test_values
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_init.TestCiRows.test_ci_workflow_states,tests.test_init.TestPieces.test_blocks_keep_text,tests.test_init.TestPlanApplyRows.test_apply_prints_status_exactly,tests.test_init.TestStateDirs.test_dirs_existing_and_modes,tests.test_init.TestStep1.test_second_apply_is_noop
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_doctor_extras.TestExtras.test_doctor_extras_foreign_and_stale_hooks,tests.test_doctor_extras.TestExtras.test_doctor_extras_project_workflow_named
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_doctor_extras.TestExtras.test_doctor_hooks_path_bypass_and_set
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_doctor_extras.TestExtras.test_ci_pin_mismatch
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_doctor.TestArgv.test_doctor_root_forms_equal_abbrev_json,tests.test_doctor.TestHooksDirParents.test_h4_default_hooks_directory_symlinked_is_foreign,tests.test_doctor.TestHooksDirParents.test_h4_git_directory_symlinked_is_foreign,tests.test_doctor.TestHooksDirParents.test_h4_hooks_path_absolute_through_a_link_is_foreign,tests.test_doctor.TestHooksDirParents.test_h4_hooks_path_through_a_symlinked_parent_not_installed,tests.test_doctor.TestHooksDirParents.test_h4_symlinked_hooks_directory_lines_are_foreign,tests.test_doctor.TestHooksDirParents.test_h7_hooks_path_outside_the_root_not_installed,tests.test_doctor.TestHooksDirParents.test_hooks_header_must_be_a_complete_line_two
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_doctor_extras.TestBlocks.test_blocks_current_missing_malformed,tests.test_doctor_extras.TestBlocks.test_blocks_stale_when_body_differs_only_at_its_end,tests.test_doctor_extras.TestBlocks.test_blocks_version_text_extension_differs
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_doctor.TestRoot.test_doctor_framework_dir_refused,tests.test_doctor.TestRoot.test_doctor_framework_symlinked_both_ways,tests.test_doctor.TestRoot.test_doctor_real_framework_dir_refused
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_doctor_extras.TestBlocks.test_blocks_schema_tag_version_stale,tests.test_doctor_extras.TestBlocks.test_blocks_version_text_extension_differs
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_doctor_extras.TestBlocks.test_blocks_file_states_and_render_refused
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_doctor.TestPythonInputVersion.test_doctor_version_equal_different_absent
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_doctor_registers.TestRegisters.test_doctor_registers
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_doctor_extras.TestBlocks.test_blocks_schema_tag_version_stale,tests.test_doctor_extras.TestBlocks.test_blocks_stale_when_body_differs_at_its_start,tests.test_doctor_extras.TestBlocks.test_blocks_stale_when_body_differs_only_at_its_end,tests.test_doctor_extras.TestBlocks.test_stale_block_fails_naming_upgrade
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_doctor.TestHooksDirParents.test_h4_default_hooks_directory_symlinked_is_foreign,tests.test_doctor.TestHooksDirParents.test_h4_git_directory_symlinked_is_foreign,tests.test_doctor.TestHooksDirParents.test_h4_hooks_path_absolute_through_a_link_is_foreign,tests.test_doctor.TestHooksDirParents.test_h4_hooks_path_through_a_symlinked_parent_not_installed,tests.test_doctor.TestHooksDirParents.test_linked_worktree_common_hooks_symlinked_is_foreign,tests.test_doctor.TestSwapAfterCheck.test_final_component_swapped_to_a_symlink_refused,tests.test_doctor.TestSwapAfterCheck.test_hook_shim_swapped_after_check_not_read,tests.test_doctor.TestSwapAfterCheck.test_parent_swapped_to_a_symlink_refused
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_doctor.TestSwapAfterCheck.test_final_component_swapped_to_a_fifo_never_blocks,tests.test_doctor.TestSwapAfterCheck.test_hook_shim_swapped_after_check_not_read
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_doctor_registers.TestSubagents.test_doctor_subagents_bom_refused_by_the_reader_itself
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_doctor_registers.TestSubagents.test_doctor_subagents_invalid_json_and_shapes
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_doctor.TestHooksDirParents.test_r21_unusable_hooks_directory_hooks_are_foreign_safe_one_is_missing,tests.test_doctor.TestHooksDirParents.test_r4_1_hooks_path_a_regular_file_default_empty
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_doctor_registers.TestSubagents.test_doctor_subagents_shown_value_cut_at_64
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_doctor_registers.TestProtection.test_doctor_protection_cannot_read
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_doctor_registers.TestProtection.test_no_github_remote_protection_not_checked
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_doctor_registers.TestProtection.test_doctor_protection_matrix
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_doctor.TestArgv.test_doctor_root_empty
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_doctor.TestArgv.test_doctor_root_nul_and_long
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_doctor.TestHardening.test_h6_hook_bytes,tests.test_doctor.TestHooksDirParents.test_h4_base_of_the_hooks_walk_unopenable_is_foreign,tests.test_doctor.TestHooksDirParents.test_h4_symlinked_hooks_directory_lines_are_foreign,tests.test_doctor.TestHooksDirParents.test_h7_hooks_path_outside_the_root_not_installed,tests.test_doctor.TestHooksDirParents.test_hooks_path_absent_directory_lines_are_missing,tests.test_doctor.TestHooksDirParents.test_q_rc14_3_outside_empty_directory,tests.test_doctor.TestHooksDirParents.test_q_rc14_3_outside_holding_the_shims,tests.test_doctor.TestHooksDirParents.test_q_rc14_3_outside_parent_of_the_root
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_doctor.TestHooksDirParents.test_h4_symlinked_hooks_directory_lines_are_foreign,tests.test_doctor.TestHooksDirParents.test_h7_hooks_path_outside_the_root_not_installed,tests.test_doctor.TestHooksDirParents.test_q_rc14_2_outside_the_root_empty_or_through_a_link_not_installed,tests.test_doctor.TestHooksDirParents.test_q_rc14_3_outside_empty_directory,tests.test_doctor.TestHooksDirParents.test_q_rc14_3_outside_holding_the_shims,tests.test_doctor.TestHooksDirParents.test_q_rc14_3_outside_parent_of_the_root,tests.test_doctor.TestHooksDirParents.test_q_rc14_3_outside_through_a_link,tests.test_doctor.TestHooksDirParents.test_q_rc14_3_outside_through_a_link_and_sub
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_doctor.TestHooksDirParents.test_h4_default_hooks_directory_symlinked_is_foreign,tests.test_doctor.TestHooksDirParents.test_h4_git_directory_symlinked_is_foreign,tests.test_doctor.TestHooksDirParents.test_h4_hooks_path_absolute_through_a_link_is_foreign,tests.test_doctor.TestHooksDirParents.test_h4_hooks_path_through_a_symlinked_parent_not_installed,tests.test_doctor.TestHooksDirParents.test_h4_symlinked_hooks_directory_lines_are_foreign,tests.test_doctor.TestHooksDirParents.test_h7_hooks_path_outside_the_root_not_installed,tests.test_doctor.TestHooksDirParents.test_linked_worktree_common_hooks_symlinked_is_foreign,tests.test_doctor.TestHooksDirParents.test_q_rc14_2_outside_the_root_empty_or_through_a_link_not_installed
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_doctor.TestHooksDirParents.test_h4_symlinked_hooks_directory_lines_are_foreign,tests.test_doctor.TestHooksDirParents.test_h7_hooks_path_outside_the_root_not_installed,tests.test_doctor.TestHooksDirParents.test_q_rc14_2_outside_the_root_empty_or_through_a_link_not_installed,tests.test_doctor.TestHooksDirParents.test_q_rc14_3_outside_empty_directory,tests.test_doctor.TestHooksDirParents.test_q_rc14_3_outside_holding_the_shims,tests.test_doctor.TestHooksDirParents.test_q_rc14_3_outside_parent_of_the_root,tests.test_doctor.TestHooksDirParents.test_q_rc14_3_outside_through_a_link,tests.test_doctor.TestHooksDirParents.test_q_rc14_3_outside_through_a_link_and_sub
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_doctor.TestHardening.test_h6_hook_bytes,tests.test_doctor.TestHooksDirParents.test_h7_hooks_path_outside_the_root_not_installed,tests.test_doctor.TestHooksDirParents.test_hooks_path_absent_directory_lines_are_missing,tests.test_doctor.TestHooksDirParents.test_r21_unusable_hooks_directory_hooks_are_foreign_safe_one_is_missing,tests.test_doctor.TestRoot.test_doctor_linked_worktree
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_doctor.TestPythonInputVersion.test_doctor_numeric_text_4300_4301
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_doctor.TestArgv.test_doctor_streams_exit_codes_text_form
# dropped: proven f769e1f18a8675a44ec06410095f8594b7bf1f2d tests=tests.test_doctor.TestArgv.test_doctor_streams_exit_codes_text_form
# dropped: proven f769e1f18a8675a44ec06410095f8594b7bf1f2d tests=tests.test_doctor.TestArgv.test_doctor_streams_exit_codes_text_form
# dropped: proven f769e1f18a8675a44ec06410095f8594b7bf1f2d tests=tests.test_doctor_registers.TestRowsLate.test_doctor_generated_git_index_file,tests.test_doctor_registers.TestRowsLate.test_doctor_generated_git_index_file_not_regular,tests.test_doctor_registers.TestRowsLate.test_doctor_generated_git_index_file_relative
# dropped: proven f769e1f18a8675a44ec06410095f8594b7bf1f2d tests=tests.test_doctor.TestArgv.test_doctor_streams_exit_codes_text_form
# dropped: proven f769e1f18a8675a44ec06410095f8594b7bf1f2d tests=tests.test_doctor_registers.TestSubagents.test_doctor_merge_mode
# dropped: proven f769e1f18a8675a44ec06410095f8594b7bf1f2d tests=tests.test_doctor.TestArgv.test_doctor_check_contract,tests.test_doctor.TestArgv.test_doctor_root_empty,tests.test_doctor.TestArgv.test_doctor_root_forms_equal_abbrev_json,tests.test_doctor.TestArgv.test_doctor_root_nul_and_long,tests.test_doctor.TestArgv.test_doctor_root_odd_names,tests.test_doctor.TestArgv.test_doctor_streams_exit_codes_text_form,tests.test_doctor.TestConfigParent.test_h4_config_parent_symlink_or_file_refused,tests.test_doctor.TestContext.test_a2wx_context_file_is_opened_once
# dropped: proven f769e1f18a8675a44ec06410095f8594b7bf1f2d tests=tests.test_doctor.TestArgv.test_doctor_check_contract,tests.test_doctor.TestArgv.test_doctor_root_empty,tests.test_doctor.TestArgv.test_doctor_root_forms_equal_abbrev_json,tests.test_doctor.TestArgv.test_doctor_root_nul_and_long,tests.test_doctor.TestArgv.test_doctor_root_odd_names,tests.test_doctor.TestArgv.test_doctor_streams_exit_codes_text_form,tests.test_doctor.TestConfigParent.test_h4_config_parent_symlink_or_file_refused,tests.test_doctor.TestContext.test_a2wx_context_file_is_opened_once
# dropped: proven f769e1f18a8675a44ec06410095f8594b7bf1f2d tests=tests.test_doctor.TestArgv.test_doctor_root_empty,tests.test_doctor.TestArgv.test_doctor_root_nul_and_long,tests.test_doctor.TestArgv.test_doctor_root_odd_names,tests.test_doctor.TestArgv.test_doctor_streams_exit_codes_text_form,tests.test_doctor.TestConfigParent.test_h4_config_parent_symlink_or_file_refused,tests.test_doctor.TestContext.test_a2wx_context_file_is_opened_once,tests.test_doctor.TestContext.test_a2wx_context_swapped_after_the_read_judges_the_bytes_read,tests.test_doctor.TestContext.test_cx1_context_missing
# dropped: proven f769e1f18a8675a44ec06410095f8594b7bf1f2d tests=tests.test_doctor.TestArgv.test_doctor_argv_types,tests.test_doctor.TestArgv.test_doctor_root_empty,tests.test_doctor.TestArgv.test_doctor_root_forms_equal_abbrev_json,tests.test_doctor.TestArgv.test_doctor_root_nul_and_long,tests.test_doctor.TestArgv.test_doctor_root_odd_names,tests.test_doctor.TestArgv.test_doctor_streams_exit_codes_text_form,tests.test_doctor.TestConfigParent.test_h4_config_parent_symlink_or_file_refused,tests.test_doctor.TestContext.test_a2wx_context_file_is_opened_once
# dropped: proven f769e1f18a8675a44ec06410095f8594b7bf1f2d tests=tests.test_doctor.TestArgv.test_doctor_argv_types
# dropped: proven f769e1f18a8675a44ec06410095f8594b7bf1f2d tests=tests.test_doctor.TestArgv.test_doctor_relative_root_cwd_and_project_dir,tests.test_doctor.TestArgv.test_doctor_root_empty,tests.test_doctor.TestArgv.test_doctor_root_forms_equal_abbrev_json,tests.test_doctor.TestArgv.test_doctor_root_nul_and_long,tests.test_doctor.TestArgv.test_doctor_root_odd_names,tests.test_doctor.TestArgv.test_doctor_root_required,tests.test_doctor.TestArgv.test_doctor_streams_exit_codes_text_form,tests.test_doctor.TestConfigParent.test_h4_config_parent_symlink_or_file_refused
# dropped: proven f769e1f18a8675a44ec06410095f8594b7bf1f2d tests=tests.test_doctor.TestArgv.test_doctor_root_empty,tests.test_doctor.TestArgv.test_doctor_root_forms_equal_abbrev_json,tests.test_doctor.TestArgv.test_doctor_root_nul_and_long,tests.test_doctor.TestArgv.test_doctor_root_odd_names,tests.test_doctor.TestArgv.test_doctor_root_required,tests.test_doctor.TestArgv.test_doctor_streams_exit_codes_text_form,tests.test_doctor.TestConfigParent.test_h4_config_parent_symlink_or_file_refused,tests.test_doctor.TestContext.test_a2wx_context_file_is_opened_once
# dropped: proven f769e1f18a8675a44ec06410095f8594b7bf1f2d tests=tests.test_doctor.TestArgv.test_doctor_root_required
# dropped: proven f769e1f18a8675a44ec06410095f8594b7bf1f2d tests=tests.test_doctor.TestArgv.test_doctor_relative_root_cwd_and_project_dir,tests.test_doctor.TestArgv.test_doctor_root_empty,tests.test_doctor.TestArgv.test_doctor_root_forms_equal_abbrev_json,tests.test_doctor.TestArgv.test_doctor_root_nul_and_long,tests.test_doctor.TestArgv.test_doctor_root_odd_names,tests.test_doctor.TestArgv.test_doctor_root_required,tests.test_doctor.TestArgv.test_doctor_streams_exit_codes_text_form,tests.test_doctor.TestConfigParent.test_h4_config_parent_symlink_or_file_refused
# dropped: proven f769e1f18a8675a44ec06410095f8594b7bf1f2d tests=tests.test_doctor.TestArgv.test_doctor_relative_root_cwd_and_project_dir,tests.test_doctor.TestArgv.test_doctor_root_required,tests.test_doctor.TestOutput.test_doctor_usage_text_same_and_python_module_main
# dropped: proven f769e1f18a8675a44ec06410095f8594b7bf1f2d tests=tests.test_doctor.TestArgv.test_doctor_streams_exit_codes_text_form
