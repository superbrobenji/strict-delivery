# Mutant table of the FR-1 fix (F-20261129-4uxf; gates/tools/init.py: `_doctor_layout`, `_ascii_paths`, their calls, and the doctor run of `_run`).
# Owner answer Q-CFG21-1 (a) (2026-11-29); stream-common :84 (fewer planted bugs) and :73. Ids d3-fr1-*; KILL names the fast module that pins the line.
# Rule 1 (per-operand ids only on guard conditions): `_ascii_paths`' character test gets per-operand ids (its boundary operands ' ' and '~', `or`, `any`).
# Rule 4 (no per-operand ids on an operand a generated matrix enumerates): `_doctor_layout`'s pairs are enumerated by the 546-cell key-pair generator
# of tests/test_init_key_pairs.py, so each of its conditions has one id, and the `/` boundary of `inside` has one boundary id (the sibling-prefix cells).
# One id per distinct message (rule: stream-common :70). Rule 5 (a finding fixed with a red-on-parent transcript needs no extra id for the same line)
# is not used: every changed condition has its id.
# GUARD lists the ids of refusal conditions, calls and boundaries; the message ids are not guards.
# Part B (FR-1, apply ends with doctor): d3-ia-* (moved from the c21 patch, trimmed by stream-common :84) and the cause (b) ids
# d3-fr1-28..51 of `_doctor_planned` and its call. Rule 1: the json guard, the exit expression and the note condition are guards
# (per-operand ids); every other condition has one id; one id per distinct message. Rule 4: `_doctor_planned`'s pairs are
# enumerated by the generated rows of tests/test_init_key_pairs.py (test_planned_cells_are_refused and the sibling cells), one id each.
# Dropped from the c21 patch: d3-ia-2, -3, -4 (the json return lines are gone: one exit expression now serves both forms),
# d3-ia-12 (the same message as d3-ia-11, rule: one id per distinct message). Dropped as equivalent: the `"id": safe_text(ln.id)`
# variant (a doctor id holds no character safe_text changes).
# Refresh (stream-common :76): 4d.2's d2-in-930-1 and d2-in-930-2 point at the line `return 0 if ok else 1` of `_run`, which this change
# replaces by `return 0 if ok and res.ok() else 1`; d3-ia-17 and d3-ia-22 re-point them (the controller removes the two 4d.2 ids when it
# merges the trimmed tables). d3-fr1-28..57 follow `_doctor_planned` (57 with its `reported` argument and the `quiet` list).
# Final review round 2 (F-20261206-4nqs, -yjxq, -nx75): D1 no longer returns early, so d3-fr1-24 and -25 (the early return and its plan) are re-pointed
# at the lines that replace it (D1's lines head `conflicts`; `_d1_only`); d3-ia-8..10 are re-pointed at `if not res.ok() and written:` and get operand
# ids d3-fr1-58, -59; d3-fr1-61..63 are the three `if non_ascii:` of the handlers; d3-fr1-65 and -67 are the two changed conditions of the
# review (init.py `if d not in planned_dirs:` and the `hooks_rel` conditional); d3-fr1-66 is dropped as an equivalent (below).
# Final review round 3 (F-20261206-dzkm): `_ascii_paths` no longer raises inside its loop for a non-ASCII `context` beside another non-ASCII key; its
# character test is the helper `_outside_ascii` (also the guard that keeps a non-ASCII context out of the planned writes). Re-pointed (stream-common :76):
# d3-fr1-17..20 (the `if any(...)` line is now the helper's `return any(...)`), d3-fr1-21 (the `if key == "context":` line is now the operand
# `bad[0][0] == "context"`), d3-fr1-22 (the `managed._check_path(value)` line is now `managed._check_path(bad[0][1])`). Added guard ids, per operand with
# boundary variants (stream-common :84): d3-fr1-70..73 for `len(bad) == 1 and ...` (>=, <=, `or`, == 2), d3-fr1-74 and -75 for the context-write guard.
# Final review round 3 (F-20261206-uxf6): d3-fr1-80..92 are the lines of `_over_long` and its call (guards: the two boundary pairs `>`/`>=` and the off-by-one constants, the call, the out-of-root hook
# condition, the `elif`, the root in the joined length; one id per distinct message; one id per other condition); KILL is the generated class TestOverLongPaths of tests/test_init_over_long.py.
# Survivors round (PR #59, CI mutants run 48486205990 on 0dd9a29, pr mode): d3-fr1-46, -56 and -57 SURVIVED against tests.test_init_key_pairs (and tests.test_init,
# tests.test_init_over_long); their KILL is the new module tests.test_init_planned_guards (row G: `.git` without hooks; row C: the `index` cells U-1 refuses). No other id changes.
# tests.test_init_reviews also kills -56 and -57 (controller's step-1 par_mutants run at 0dd9a29: TestPairMatrix.test_pair_matrix on the 10 `index` cells that U-1 refuses and that equal a planned directory); -46 survives it.
# Split of tests/test_init_key_pairs.py (stream-common :94, config 27): All 59 KILL rows that named tests.test_init_key_pairs name the split modules that hold their killing tests (the planned family in tests.test_init_key_pairs_planned, the non-ASCII family in _ascii, test_key_pair_matrix as the three shards _matrix_a/_b/_c); evidence: the proof file for 20 ids, the pr summary of CI run 48486205990 for 36; d3-fr1-49, -50 and -51 had none and were run (par_mutants, both interpreters): all three KILLED by tests.test_init_key_pairs_planned (-51 is the `line()` message of `_doctor_planned`, which the matrix shards do not reach: SURVIVED there), and d3-fr1-85, -87, -89 KILLED by tests.test_init_over_long.
# CUT (stream-common :84.1 and :100, owner 2026-12-10 "cut them"; script ch/c27-scripts/c27_trim.py, run 27 child C33): 101 ids before, 88 kept, 13 dropped: every id whose unit is a call, constant or argument statement that is not a condition, not a guard statement and not a message. Kept per target file: init.py 88 of 101. Conditions, guard statements and message ids keep their ids.
# RESTORED (F-20261210-hs7g, run 28 child C35; D-F1): no id restored in this table; d3-fr1-27 (the argument order of a message) stays dropped, its reason is now :70, a duplicate of the kept d3-fr1-26 (D-27).
M = {
    'd3-fr1-2': ('gates/tools/init.py', '        if f[key] == f["architecture"]:', '        if f[key] != f["architecture"]:'),
    'd3-fr1-3': ('gates/tools/init.py', '        elif inside(key, "architecture"):', '        elif not inside(key, "architecture"):'),
    'd3-fr1-4': ('gates/tools/init.py', '    if inside("context", "architecture"):', '    if not inside("context", "architecture"):'),
    'd3-fr1-5': ('gates/tools/init.py', '    elif inside("architecture", "context"):', '    elif not inside("architecture", "context"):'),
    'd3-fr1-6': ('gates/tools/init.py', '    if f["context"] == f["reviews"]:', '    if f["context"] != f["reviews"]:'),
    'd3-fr1-8': ('gates/tools/init.py', '    if paths["specs"] == paths["plans"]:', '    if paths["specs"] != paths["plans"]:'),
    'd3-fr1-10': ('gates/tools/init.py', '_SAME = "the same path"', '_SAME = "Xhe same path"'),
    'd3-fr1-17': ('gates/tools/init.py', 'return any(c < " " or c > "~" for c in value)', 'return any(c <= " " or c > "~" for c in value)'),
    'd3-fr1-18': ('gates/tools/init.py', 'return any(c < " " or c > "~" for c in value)', 'return any(c < " " or c >= "~" for c in value)'),
    'd3-fr1-19': ('gates/tools/init.py', 'return any(c < " " or c > "~" for c in value)', 'return any(c < " " and c > "~" for c in value)'),
    'd3-fr1-20': ('gates/tools/init.py', 'return any(c < " " or c > "~" for c in value)', 'return all(c < " " or c > "~" for c in value)'),
    'd3-fr1-21': ('gates/tools/init.py', '    if len(bad) == 1 and bad[0][0] == "context":', '    if len(bad) == 1 and bad[0][0] != "context":'),
    'd3-fr1-22': ('gates/tools/init.py', '        managed._check_path(bad[0][1])  # raises ManagedError', '        pass  # raises ManagedError'),
    'd3-fr1-23': ('gates/tools/init.py', '        non_ascii = _ascii_paths(cfg["paths"])  # D1', '        non_ascii = _ascii_paths({})  # D1'),
    'd3-fr1-24': ('gates/tools/init.py', 'conflicts = non_ascii + config_c + dir_conflicts', 'conflicts = config_c + dir_conflicts'),
    'd3-fr1-26': ('gates/tools/init.py', 'holds a character outside ASCII space to \'~\'; init compares configured paths "', 'Xolds a character outside ASCII space to \'~\'; init compares configured paths "'),
    'd3-fr1-71': ('gates/tools/init.py', '    if len(bad) == 1 and bad[0][0] == "context":', '    if len(bad) <= 1 and bad[0][0] == "context":'),
    'd3-fr1-73': ('gates/tools/init.py', '    if len(bad) == 1 and bad[0][0] == "context":', '    if len(bad) == 2 and bad[0][0] == "context":'),
    'd3-fr1-75': ('gates/tools/init.py', '        elif not _outside_ascii(extra.context_path) and managed._inspect', '        elif not _outside_ascii(extra.context_path) or managed._inspect'),
    'd3-fr1-30': ('gates/tools/init.py', '("architecture", "doctor.indexes"), ("decisions", "doctor.indexes"),', '("architecture", "doctor.indexes"),'),
    'd3-fr1-31': ('gates/tools/init.py', '                       ("findings", "doctor.indexes"), ("index", "doctor.registers")):', '                       ("index", "doctor.registers")):'),
    'd3-fr1-32': ('gates/tools/init.py', '                       ("findings", "doctor.indexes"), ("index", "doctor.registers")):', '                       ("findings", "doctor.indexes")):'),
    'd3-fr1-34': ('gates/tools/init.py', '        if f["reviews"] == _fold(p) and "reviews" not in quiet:', '        if f["reviews"] != _fold(p) and "reviews" not in quiet:'),
    'd3-fr1-35': ('gates/tools/init.py', '        for key, check in (("architecture", "doctor.indexes"), ("reviews", "doctor.registers")):', '        for key, check in (("architecture", "doctor.indexes"),):'),
    'd3-fr1-36': ('gates/tools/init.py', '        for key, check in (("architecture", "doctor.indexes"), ("reviews", "doctor.registers")):', '        for key, check in (("reviews", "doctor.registers"),):'),
    'd3-fr1-37': ('gates/tools/init.py', '            if f[key].startswith(_fold(p) + "/") and key not in quiet:', '            if f[key].startswith(_fold(p)) and key not in quiet:'),
    'd3-fr1-38': ('gates/tools/init.py', '            if f[key].startswith(_fold(p) + "/") and key not in quiet:', '            if not f[key].startswith(_fold(p) + "/") and key not in quiet:'),
    'd3-fr1-39': ('gates/tools/init.py', '        if _fold(p).endswith(".yml") and _fold(p).rsplit("/", 1)[0] == f["claims"] and "claims" not in quiet:', '        if _fold(p).endswith(".yml") or _fold(p).rsplit("/", 1)[0] == f["claims"] and "claims" not in quiet:'),
    'd3-fr1-40': ('gates/tools/init.py', '.endswith(".yml")', '.endswith(".yX")'),
    'd3-fr1-41': ('gates/tools/init.py', '.rsplit("/", 1)[0] == f["claims"] and "claims" not in quiet:', '.rsplit("/", 1)[0] != f["claims"] and "claims" not in quiet:'),
    'd3-fr1-42': ('gates/tools/init.py', 'for i in range(1, len(parts) + (1 if p in dirs else 0)):', 'for i in range(1, len(parts) + 0):'),
    'd3-fr1-43': ('gates/tools/init.py', '(1 if p in dirs else 0)', '(1 if p not in dirs else 0)'),
    # re-pointed in FR1-c child 2b-2b (F-20261213-usck, stream-common :76: `_doctor_planned` takes `extra.labelled`, so the call text changed; same mutation): d3-fr1-44, -48, -56, -57
    # No id for the new skip condition `or f[k] in labels` of `quiet` (:84.1, :89): it attributes an object to the line that names it first, it refuses nothing; the red-on-parent transcript mutations/fr1c-usck.md proves it.
    'd3-fr1-44': ('gates/tools/init.py', 'conflicts.extend(_doctor_planned(cfg["paths"], planned_files + hook_files, git_dirs, conflicts, extra.labelled))', 'conflicts.extend([])'),
    'd3-fr1-45': ('gates/tools/init.py', 'if os.path.isdir(os.path.join(root, d))]', 'if not os.path.isdir(os.path.join(root, d))]'),
    'd3-fr1-46': ('gates/tools/init.py', '(".git", ".git/hooks") if', '(".git/hooks",) if'),
    'd3-fr1-47': ('gates/tools/init.py', 'for n in extra.hook_names if not hooks_rel.startswith("..")]', 'for n in extra.hook_names if hooks_rel.startswith("..")]'),
    'd3-fr1-48': ('gates/tools/init.py', 'planned_files + hook_files, git_dirs, conflicts, extra.labelled))', 'planned_files, git_dirs, conflicts, extra.labelled))'),
    'd3-fr1-49': ('gates/tools/init.py', '"planned directory", _SAME, check)', '"planned directorX", _SAME, check)'),
    'd3-fr1-50': ('gates/tools/init.py', '"planned file", _SAME, "doctor.registers")', '"planned filX", _SAME, "doctor.registers")'),
    'd3-fr1-51': ('gates/tools/init.py', 'out.append("%s (%s) and %s (%s): %s under the ASCII case map; doctor refuses this layout (%s)"', 'out.append("%s (%s) and %s (%s): %s under the ASCII case map; Xoctor refuses this layout (%s)"'),
    'd3-fr1-52': ('gates/tools/init.py', '            if f[key] == _fold(d) and key not in quiet:', '            if f[key] == _fold(d) and key in quiet:'),
    'd3-fr1-53': ('gates/tools/init.py', '        if f["reviews"] == _fold(p) and "reviews" not in quiet:', '        if f["reviews"] == _fold(p) and "reviews" in quiet:'),
    'd3-fr1-55': ('gates/tools/init.py', '== f["claims"] and "claims" not in quiet:', '== f["claims"] and "claims" in quiet:'),
    'd3-fr1-56': ('gates/tools/init.py', '    quiet = [k for k, v in paths.items() if _is_reported(v, seen) or f[k] in labels]', '    quiet = []'),
    'd3-fr1-57': ('gates/tools/init.py', 'git_dirs, conflicts, extra.labelled))', 'git_dirs, [], extra.labelled))'),
    'd3-fr1-58': ('gates/tools/init.py', '        if not res.ok() and written:', '        if not res.ok() or written:'),
    'd3-fr1-62': ('gates/tools/init.py', '    except GateError as e:\n        if non_ascii:', '    except GateError as e:\n        if not non_ascii:'),
    'd3-fr1-65': ('gates/tools/init.py', '            if d not in planned_dirs:', '            if d in planned_dirs:'),
    'd3-fr1-67': ('gates/tools/init.py', 'if extra.hook_names else ""', 'if not extra.hook_names else ""'),
    'd3-fr1-80': ('gates/tools/init.py', 'if max(len(c) for c in os.fsencode(path).split(b"/")) > _NAME_MAX:', 'if max(len(c) for c in os.fsencode(path).split(b"/")) >= _NAME_MAX:'),
    'd3-fr1-81': ('gates/tools/init.py', '_NAME_MAX = 255  #', '_NAME_MAX = 256  #'),
    'd3-fr1-82': ('gates/tools/init.py', 'elif len(os.fsencode(os.path.join(root, path))) > _JOINED_MAX:', 'elif len(os.fsencode(os.path.join(root, path))) >= _JOINED_MAX:'),
    # re-pointed in FR1-c child 2b-2c part 2 (F-20261215-yevn, stream-common :76: `_build` keeps the `_over_long` lines in `over_long` and extends `conflicts` with `_unlabelled(over_long, ...)`, so the old text is gone; same mutation, no over-long line): d3-fr1-84; d3-fr1-90 (its old text ended in `]))`, now `])`)
    # No id for the new function `_unlabelled`, its three calls and its comparison (:84.1, :89, :100): it attributes an object to the line that names it first, it refuses nothing; the red-on-parent transcript mutations/fr1c-yevn.md proves it (119 cells red at d49af71d, the same 119 with `_unlabelled` returning its input).
    'd3-fr1-84': ('gates/tools/init.py', '        over_long = _over_long(root, cfg["paths"], extra.dirs, planned_files + hook_files\n                               + [os.path.join(extra.hooks_dir, n) for n in extra.hook_names if hooks_rel.startswith("..")])', '        over_long = []'),
    'd3-fr1-85': ('gates/tools/init.py', 'fault = "a component holds more than 255 bytes"', 'fault = "X component holds more than 255 bytes"'),
    'd3-fr1-88': ('gates/tools/init.py', '            if p not in named:', '            if p in named:'),
}
# dropped d3-fr1-66: equivalent: `if True:` for d3-fr1-65's `if d not in planned_dirs:` lets a repeated planned directory into the list twice; _doctor_planned then
# repeats the same line, and _build's `conflicts[:] = dict.fromkeys(conflicts)` (PO2) removes a repeated line, so no test can tell; the `in` variant is the one id of the condition
# (F-20261206-nx75)
KILL = {
    'd3-fr1-2': ('tests.test_init_key_pairs_ascii', 'tests.test_init_key_pairs_matrix_a', 'tests.test_init_key_pairs_matrix_b', 'tests.test_init_key_pairs_matrix_c', 'tests.test_init_key_pairs_planned'),
    'd3-fr1-3': ('tests.test_init_key_pairs_ascii', 'tests.test_init_key_pairs_matrix_a', 'tests.test_init_key_pairs_matrix_b', 'tests.test_init_key_pairs_matrix_c', 'tests.test_init_key_pairs_planned'),
    'd3-fr1-4': ('tests.test_init_key_pairs_ascii', 'tests.test_init_key_pairs_matrix_a', 'tests.test_init_key_pairs_matrix_b', 'tests.test_init_key_pairs_matrix_c', 'tests.test_init_key_pairs_planned'),
    'd3-fr1-5': ('tests.test_init_key_pairs_ascii', 'tests.test_init_key_pairs_matrix_a', 'tests.test_init_key_pairs_matrix_b', 'tests.test_init_key_pairs_matrix_c', 'tests.test_init_key_pairs_planned'),
    'd3-fr1-6': ('tests.test_init_key_pairs_ascii', 'tests.test_init_key_pairs_matrix_a', 'tests.test_init_key_pairs_matrix_b', 'tests.test_init_key_pairs_matrix_c', 'tests.test_init_key_pairs_planned'),
    'd3-fr1-8': ('tests.test_init_key_pairs_ascii', 'tests.test_init_key_pairs_matrix_a', 'tests.test_init_key_pairs_matrix_b', 'tests.test_init_key_pairs_matrix_c', 'tests.test_init_key_pairs_planned'),
    'd3-fr1-10': ('tests.test_init_key_pairs_matrix_a', 'tests.test_init_key_pairs_matrix_b', 'tests.test_init_key_pairs_matrix_c', 'tests.test_init_key_pairs_planned'),
    'd3-fr1-17': ('tests.test_init_key_pairs_ascii',),
    'd3-fr1-18': ('tests.test_init_key_pairs_ascii',),
    'd3-fr1-19': ('tests.test_init_key_pairs_ascii',),
    'd3-fr1-20': ('tests.test_init_key_pairs_ascii',),
    'd3-fr1-21': ('tests.test_init_key_pairs_ascii',),
    'd3-fr1-22': ('tests.test_init_key_pairs_ascii',),
    'd3-fr1-23': ('tests.test_init_key_pairs_ascii',),
    'd3-fr1-24': ('tests.test_init_key_pairs_ascii',),
    'd3-fr1-26': ('tests.test_init_key_pairs_ascii',),
    'd3-fr1-71': ('tests.test_init_key_pairs', 'tests.test_init_key_pairs_ascii', 'tests.test_init_key_pairs_matrix_a', 'tests.test_init_key_pairs_matrix_b', 'tests.test_init_key_pairs_matrix_c', 'tests.test_init_key_pairs_planned'),
    'd3-fr1-73': ('tests.test_init_key_pairs_ascii',),
    'd3-fr1-75': ('tests.test_init', 'tests.test_init_reviews', 'tests.test_init_migrate'),
    'd3-fr1-30': ('tests.test_init_key_pairs_planned',),
    'd3-fr1-31': ('tests.test_init_key_pairs_planned',),
    'd3-fr1-32': ('tests.test_init_key_pairs_planned',),
    'd3-fr1-34': ('tests.test_init_key_pairs_ascii', 'tests.test_init_key_pairs_matrix_a', 'tests.test_init_key_pairs_matrix_b', 'tests.test_init_key_pairs_matrix_c', 'tests.test_init_key_pairs_planned'),
    'd3-fr1-35': ('tests.test_init_key_pairs_planned',),
    'd3-fr1-36': ('tests.test_init_key_pairs_planned',),
    'd3-fr1-37': ('tests.test_init_key_pairs_planned',),
    'd3-fr1-38': ('tests.test_init_key_pairs_ascii', 'tests.test_init_key_pairs_matrix_a', 'tests.test_init_key_pairs_matrix_b', 'tests.test_init_key_pairs_matrix_c', 'tests.test_init_key_pairs_planned'),
    'd3-fr1-39': ('tests.test_init_key_pairs_ascii', 'tests.test_init_key_pairs_matrix_a', 'tests.test_init_key_pairs_matrix_b', 'tests.test_init_key_pairs_matrix_c', 'tests.test_init_key_pairs_planned'),
    'd3-fr1-40': ('tests.test_init_key_pairs_planned',),
    'd3-fr1-41': ('tests.test_init_key_pairs_ascii', 'tests.test_init_key_pairs_matrix_a', 'tests.test_init_key_pairs_matrix_b', 'tests.test_init_key_pairs_matrix_c', 'tests.test_init_key_pairs_planned'),
    'd3-fr1-42': ('tests.test_init_key_pairs_planned',),
    'd3-fr1-43': ('tests.test_init_key_pairs_planned',),
    'd3-fr1-44': ('tests.test_init_key_pairs_planned',),
    'd3-fr1-45': ('tests.test_init_key_pairs_planned',),
    'd3-fr1-46': ('tests.test_init_planned_guards',),
    'd3-fr1-47': ('tests.test_init_key_pairs_planned',),
    'd3-fr1-48': ('tests.test_init_key_pairs_planned',),
    'd3-fr1-49': ('tests.test_init_key_pairs_planned',),
    'd3-fr1-50': ('tests.test_init_key_pairs_planned',),
    'd3-fr1-51': ('tests.test_init_key_pairs_planned',),
    'd3-fr1-52': ('tests.test_init_key_pairs_planned',),
    'd3-fr1-53': ('tests.test_init_key_pairs_planned',),
    'd3-fr1-55': ('tests.test_init_key_pairs_planned',),
    'd3-fr1-56': ('tests.test_init_planned_guards', 'tests.test_init_reviews'),
    'd3-fr1-57': ('tests.test_init_planned_guards', 'tests.test_init_reviews'),
    'd3-fr1-58': ('tests.test_init', 'tests.test_init_reviews', 'tests.test_init_migrate'),
    'd3-fr1-62': ('tests.test_init', 'tests.test_init_reviews', 'tests.test_init_migrate'),
    'd3-fr1-65': ('tests.test_init_key_pairs_planned',),
    'd3-fr1-67': ('tests.test_init_key_pairs_planned',),
    'd3-fr1-80': ('tests.test_init_over_long',),
    'd3-fr1-81': ('tests.test_init_over_long',),
    'd3-fr1-82': ('tests.test_init_over_long',),
    'd3-fr1-84': ('tests.test_init_over_long',),
    'd3-fr1-85': ('tests.test_init_over_long',),
    'd3-fr1-88': ('tests.test_init_over_long',),
}
GUARD = ('d3-fr1-2', 'd3-fr1-3', 'd3-fr1-4', 'd3-fr1-5', 'd3-fr1-6', 'd3-fr1-8', 'd3-fr1-17', 'd3-fr1-18', 'd3-fr1-19', 'd3-fr1-20', 'd3-fr1-21', 'd3-fr1-22', 'd3-fr1-71', 'd3-fr1-73', 'd3-fr1-75', 'd3-fr1-23', 'd3-fr1-24', 'd3-fr1-30', 'd3-fr1-31', 'd3-fr1-32', 'd3-fr1-34', 'd3-fr1-35', 'd3-fr1-36', 'd3-fr1-37', 'd3-fr1-38', 'd3-fr1-39', 'd3-fr1-40', 'd3-fr1-41', 'd3-fr1-42', 'd3-fr1-43', 'd3-fr1-44', 'd3-fr1-45', 'd3-fr1-46', 'd3-fr1-47', 'd3-fr1-48', 'd3-fr1-52', 'd3-fr1-53', 'd3-fr1-55', 'd3-fr1-56', 'd3-fr1-57', 'd3-fr1-58', 'd3-fr1-62', 'd3-fr1-80', 'd3-fr1-81', 'd3-fr1-82', 'd3-fr1-84')
# dropped d3-fr1-14: :84.1 and :100: constant statement, not a condition or a guard (_doctor_layout:583)
# dropped d3-fr1-15: :84.1 and :100: constant statement, not a condition or a guard (_doctor_layout:575)
# dropped d3-fr1-27: :70: duplicate message of d3-fr1-26 (the `%` argument order of the message of `_ascii_paths`:543, whose text d3-fr1-26 keeps; D-27 of F-20261210-hs7g, the argument order is no message of its own)
# dropped d3-ia-5: :84.1 and :100: constant statement, not a condition or a guard (_run:1108)
# dropped d3-ia-6: :84.1 and :100: constant statement, not a condition or a guard (_run:1108)
# dropped d3-ia-7: :84.1 and :100: call statement, not a condition or a guard (_run:1108)
# dropped d3-ia-13: :84.1 and :100: call statement, not a condition or a guard (_run:1115)
# dropped d3-ia-18: :84.1 and :100: loop header statement, not a condition or a guard (_run:1110)
# dropped d3-ia-19: :84.1 and :100: call statement, not a condition or a guard (_run:1111)
# dropped d3-ia-20: :84.1 and :100: call statement, not a condition or a guard (_run:1111)
# dropped d3-ia-21: :84.1 and :100: argument statement, not a condition or a guard (_run:1111)
# dropped d3-fr1-33: :84.1 and :100: constant statement, not a condition or a guard (_doctor_planned:619)
# dropped d3-fr1-89: :84.1 and :100: argument statement, not a condition or a guard (_over_long:650)
# dropped d3-fr1-1: proven e8a238e6, owner 3b / V2-64
# dropped d3-fr1-11: proven e8a238e6, owner 3b / V2-64
# dropped d3-fr1-13: proven e8a238e6, owner 3b / V2-64
# dropped d3-fr1-16: proven e8a238e6, owner 3b / V2-64
# dropped d3-fr1-28: proven e8a238e6, owner 3b / V2-64
# dropped d3-fr1-29: proven e8a238e6, owner 3b / V2-64
# dropped d3-fr1-54: proven e8a238e6, owner 3b / V2-64
# dropped d3-fr1-59: proven e8a238e6, owner 3b / V2-64
# dropped d3-fr1-61: proven e8a238e6, owner 3b / V2-64
# dropped d3-fr1-63: proven e8a238e6, owner 3b / V2-64
# dropped d3-fr1-7: proven e8a238e6, owner 3b / V2-64
# dropped d3-fr1-70: proven e8a238e6, owner 3b / V2-64
# dropped d3-fr1-72: proven e8a238e6, owner 3b / V2-64
# dropped d3-fr1-74: proven e8a238e6, owner 3b / V2-64
# dropped d3-fr1-83: proven e8a238e6, owner 3b / V2-64
# dropped d3-fr1-86: proven e8a238e6, owner 3b / V2-64
# dropped d3-fr1-87: proven e8a238e6, owner 3b / V2-64
# dropped d3-fr1-9: proven e8a238e6, owner 3b / V2-64
# dropped d3-fr1-91: proven ee8ca35f, owner 3b / V2-64
# dropped d3-ia-11: proven ee8ca35f, owner 3b / V2-64
# dropped d3-ia-9: proven ee8ca35f, owner 3b / V2-64
# Kept (not dropped; merge of origin/main a115e78f into config batch 2 (#78), config controller 49 child C138): d3-fr1-48 and d3-fr1-56 keep their M entry, KILL row and GUARD entry; main's `# dropped` lines for them (proven e8a238e6, owner 3b / V2-64) are removed: FR1-c 2b-2b (F-20261213-usck) changed their target lines on the branch after the proof at e8a238e6, so the proof does not cover the lines (fail closed)
# dropped: proven e8a238e6d1f77c9cab9f29ae95f19e9bb41b6931 tests=tests.test_init_key_pairs_matrix_a.TestKeyPairMatrixShardA.test_key_pair_matrix,tests.test_init_key_pairs_matrix_b.TestKeyPairMatrixShardB.test_key_pair_matrix,tests.test_init_key_pairs_matrix_c.TestKeyPairMatrixShardC.test_key_pair_matrix
# dropped: proven ee8ca35f3c8d7a7fcf1e2481c50b160fcc2177ea tests=tests.test_init_reviews.TestD1ListsEveryConflict.test_d1_with_a_raising_later_source_keeps_its_lines,tests.test_init_reviews.TestD1ListsEveryConflict.test_d1_with_an_error_of_a_later_source_keeps_its_lines
# dropped: proven ee8ca35f3c8d7a7fcf1e2481c50b160fcc2177ea tests=tests.test_init_over_long.TestOverLongPaths.test_ol_hook_files
# dropped: proven ee8ca35f3c8d7a7fcf1e2481c50b160fcc2177ea tests=tests.test_init_over_long.TestOverLongPaths.test_ol_matrix,tests.test_init_over_long.TestOverLongPaths.test_ol_planned_file_inside_a_configured_directory,tests.test_init_over_long.TestOverLongPaths.test_ol_probe_shapes
# dropped: proven ee8ca35f3c8d7a7fcf1e2481c50b160fcc2177ea tests=tests.test_init.TestPlanApplyRows.test_apply_prints_status_exactly,tests.test_init.TestStateDirs.test_dirs_existing_and_modes,tests.test_init_migrate.Mig.test_apply_recompute_state_record_conflict,tests.test_init_migrate.Mig.test_apply_recomputes_moves_after_writes_target,tests.test_init_migrate.Mig.test_fresh_init_doctor_green,tests.test_init_migrate.Mig.test_in_a10_workflow_holding_a_reference,tests.test_init_migrate.Mig.test_in_a4_no_host_call_when_false,tests.test_init_migrate.Mig.test_in_a8_protected_missing_note
# dropped: proven ee8ca35f3c8d7a7fcf1e2481c50b160fcc2177ea tests=tests.test_init.TestPlanApplyRows.test_apply_prints_status_exactly,tests.test_init_migrate.Mig.test_apply_recomputes_moves_after_writes_target,tests.test_init_migrate.Mig.test_fresh_init_doctor_green,tests.test_init_migrate.Mig.test_green_apply_prints_no_written_note,tests.test_init_migrate.Mig.test_init_apply_doctor_after_moves_and_host_calls,tests.test_init_migrate.Mig.test_init_apply_ends_with_doctor,tests.test_init_migrate.Mig.test_init_apply_exit_1_when_init_failed_and_doctor_passes,tests.test_init_migrate.Mig.test_init_apply_exit_follows_doctor
# dropped: proven ee8ca35f3c8d7a7fcf1e2481c50b160fcc2177ea tests=tests.test_init.TestStateDirs.test_dirs_existing_and_modes,tests.test_init_migrate.Mig.test_apply_recomputes_moves_after_writes_target,tests.test_init_migrate.Mig.test_in_a10_workflow_holding_a_reference,tests.test_init_migrate.Mig.test_in_a4_no_host_call_when_false,tests.test_init_migrate.Mig.test_in_a8_protected_missing_note,tests.test_init_migrate.Mig.test_in_h4_patch_fails_after_put,tests.test_init_migrate.Mig.test_in_h5_files_stay,tests.test_init_migrate.Mig.test_init_apply_doctor_fail_exit_1_files_stay
# dropped: proven e8a238e6d1f77c9cab9f29ae95f19e9bb41b6931 tests=tests.test_init_migrate.Mig.test_apply_recomputes_moves_after_writes_target,tests.test_init_migrate.Mig.test_init_apply_exit_1_when_init_failed_and_doctor_passes,tests.test_init_migrate.Mig.test_init_apply_json_exit_follows_init_and_doctor,tests.test_init_migrate.Mig.test_json_failure_migrate_apply,tests.test_init_migrate.TestFix2b.test_apply_recomputes_moves_after_writes_target,tests.test_init_migrate.TestFix2b.test_init_apply_exit_1_when_init_failed_and_doctor_passes,tests.test_init_migrate.TestFix2b.test_init_apply_json_exit_follows_init_and_doctor,tests.test_init_migrate.TestFix2b.test_json_failure_migrate_apply
# dropped: proven ee8ca35f3c8d7a7fcf1e2481c50b160fcc2177ea tests=tests.test_init.TestStateDirs.test_dirs_existing_and_modes,tests.test_init_migrate.Mig.test_in_a10_workflow_holding_a_reference,tests.test_init_migrate.Mig.test_in_a4_no_host_call_when_false,tests.test_init_migrate.Mig.test_in_a8_protected_missing_note,tests.test_init_migrate.Mig.test_in_h4_patch_fails_after_put,tests.test_init_migrate.Mig.test_in_h5_files_stay,tests.test_init_migrate.Mig.test_init_apply_doctor_fail_exit_1_files_stay,tests.test_init_migrate.Mig.test_init_apply_doctor_lines_equal_doctor_main
# dropped: proven ee8ca35f3c8d7a7fcf1e2481c50b160fcc2177ea tests=tests.test_init.TestAnswers.test_accepted_texts_kept,tests.test_init.TestAnswers.test_null_maps_mean_empty,tests.test_init.TestAnswersFile.test_answers_path_forms,tests.test_init.TestAnswersFile.test_apply_rereads_answers,tests.test_init.TestBlocks.test_blocks_malformed_variants,tests.test_init.TestBlocks.test_blocks_markers_and_bodies,tests.test_init.TestBlocks.test_blocks_text_states,tests.test_init.TestCiRows.test_ci_pin_states
# dropped: proven ee8ca35f3c8d7a7fcf1e2481c50b160fcc2177ea tests=tests.test_init.TestStateDirs.test_dirs_existing_and_modes,tests.test_init_migrate.Mig.test_apply_recompute_reports_the_move_conflict_alone,tests.test_init_migrate.Mig.test_apply_recompute_state_record_conflict,tests.test_init_migrate.Mig.test_apply_recomputes_moves_after_writes_target,tests.test_init_migrate.Mig.test_gh_missing_fails_closed,tests.test_init_migrate.Mig.test_in_a10_workflow_holding_a_reference,tests.test_init_migrate.Mig.test_in_a12_migrate_failure_exit_1,tests.test_init_migrate.Mig.test_in_a4_no_host_call_when_false
# dropped: proven ee8ca35f3c8d7a7fcf1e2481c50b160fcc2177ea tests=tests.test_init.TestPlanApplyRows.test_apply_prints_status_exactly,tests.test_init_migrate.Mig.test_apply_recompute_state_record_conflict,tests.test_init_migrate.Mig.test_apply_recomputes_moves_after_writes_target,tests.test_init_migrate.Mig.test_fresh_init_doctor_green,tests.test_init_migrate.Mig.test_green_apply_prints_no_written_note,tests.test_init_migrate.Mig.test_init_apply_doctor_after_moves_and_host_calls,tests.test_init_migrate.Mig.test_init_apply_doctor_fail_exit_1_files_stay,tests.test_init_migrate.Mig.test_init_apply_doctor_raises
