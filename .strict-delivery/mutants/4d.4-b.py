# Mutant table of Task 4d.4 part B (F-20261210-58db; gates/tools/init.py: `_walk_fault`, `_read_data`, `_hooks_fault`, the `_architecture_fault`,
# `_overview_fault`, `_reviews_fault` and `_escape_fault` judges, `_doctor_existing` and its call in `_build`). Owner answer Q-CFG21-1 (a), 2026-12-10:
# init's plan refuses every existing object that apply's doctor would FAIL on (one conflict line per object naming the path and the doctor check).
# Rules: stream-common :84 (per-operand ids with boundary variants only, on the guard conditions this change adds; one id per other condition),
# :70 (one id per distinct message), :100 (calls, constants and arguments that are not conditions get none), :73 (CI runs the table; par_mutants is not run here).
# Ids 4d4-b-<n>. KILL is the generated member product tests/test_init_existing_objects.py (every id but 4d4-b-112, whose pin test lives in tests/test_init_fifo_open.py).
# Equivalent or unobservable variants, not planted: `if fd >= 0:` -> `if fd > 0:` (a descriptor is never 0 here), `if fd >= 0:` -> `if False:` (a leaked
# descriptor is no output), the second operand `plans in faults` of the pair guard (the guard is one set test: both keys fault together or not at all),
# the repeated message "cannot be read (%s)" of `_read_data`'s second handler (one id per distinct message: the first stands for it), `range(1, len(parts))` of
# `_escape_fault` as `range(0, len(parts))` or `range(1, len(parts) + 1)` (the empty prefix resolves to the root, which lies inside; the whole path is outside already: the same result).
# Since the fix of F-20261211-y6iv and -ijdr (round 1 of Task 4d.4 part B): `_named_objects` (the names a plan line holds) and `_escape_fault`'s object; ids 4d4-b-46 to -52 (-46 is dropped below).
# Since the fix of F-20261211-4a2u (round 1 part b1, review 1 F3): `_unreadable_fault`, `_directory_fault`, `_overview_fault`'s and `_context_fault`'s content judges and the
# workflow block of `_doctor_existing`; ids 4d4-b-53 to -69 (-53, -67, -68 and -69 are dropped below). Not planted: the constants (`_REASON_MAX`, the doctor check names of `_EXISTING`), the lambda of the context row.
# Since the fix of F-20261211-4a2u (round 1 part b2): `_hooks_fault` (base from `doctor._locate`, the `_dir_safe` open check), `_shown`, `_hook_entry_faults`, `_workflow_fault`
# and the three new branches of `_doctor_existing`; ids 4d4-b-70 to -91 (-70 is dropped below). Not planted: `"/".join(parts) or "."` (the root itself unopenable: unreachable), the arguments of the calls.
# Since the merge of part A (b763146): `_hooks_installed` and `_ci_line` are called with doctor's reader and manifest (ids 4d4-b-74 and -75 re-pointed to the new text; the
# arguments are no condition, :100) and `_overview_fault` refuses a link, as doctor's reader does (`<rel>: is a symlink`); ids 4d4-b-92 (the condition) and -93 (the message).
# Since the review 5 fixes (F-20261212-4gip, -itq8, -mnwe): `_load_config` refuses a parent link and a last-component link that resolves (ids 4d4-b-97 to -101, -97 dropped below; -94 and -95
# were two operand ids on one condition the generated ci-off matrix enumerates: -95 dropped, :84.4); `_overview_fault` refuses a symlinked parent (ids 4d4-b-102 to -105).
M = {
    '4d4-b-1': ('gates/tools/init.py', '            if e.errno == errno.ENAMETOOLONG:\n', '            if e.errno != errno.ENAMETOOLONG:\n'),
    # dropped 4d4-b-2: it shifted the operand of `i == len(parts) - 1` (-2); stream-common :84.2 plants only `!=` for `==` (review 1 F6, F-20261211-ijdr); 4d4-b-46, its `!=` id, is dropped too (below)
    # re-pointed in the fix of F-20261211-4a2u (`_read_fault` became `_read_data`, which returns the bytes with the fault; the call of `_doctor_existing` takes `cfg`): 4d4-b-14, -15, -19, -29, -45
    # dropped 4d4-b-3: it shifted the operand of `i == len(parts) - 1` (+0); the same rule; its replacement 4d4-b-46 is dropped too (below)
    # re-pointed in the fix of F-20261211-y6iv, -ijdr (their old text changed with `_walk_fault`'s `where` and the judges' `(object, reason)` result; same mutation): 4d4-b-12, -13, -26 to -32, -37 to -43
    # dropped 4d4-b-4: `last == "file"` -> `last != "file"` on `_walk_fault`'s last-component test (stream-common :84.5: F-20261210-58db, whose fix added the line, has the red-on-parent transcript mutations/4d4-b.md, red at 2f9b4e4; planted-bug-audit-2026-12-15.md; 4d4-b-5 stays on the line)
    '4d4-b-9': ('gates/tools/init.py', '"%s cannot be read (%s)" % (sub,', '"%s cannot be reading (%s)" % (sub,'),
    '4d4-b-12': ('gates/tools/init.py', 'else "is not a regular file", sub\n', 'else "is no regular file", sub\n'),
    '4d4-b-13': ('gates/tools/init.py', 'return obj, "resolves outside the repository"', 'return obj, "resolves out of the repository"'),
    '4d4-b-14': ('gates/tools/init.py', 'return None, "is not valid UTF-8"', 'return None, "is not valid utf-8"'),
    '4d4-b-15': ('gates/tools/init.py', '        return None, "cannot be read (%s)" % (e.strerror or type(e).__name__)\n    try:\n        if not stat.S_ISREG', '        return None, "cannot be reading (%s)" % (e.strerror or type(e).__name__)\n    try:\n        if not stat.S_ISREG'),
    '4d4-b-16': ('gates/tools/init.py', '"%s (git hooks directory): %s; doctor refuses this repository state (%s)"', '"%s (git hook directory): %s; doctor refuses this repository state (%s)"'),
    '4d4-b-17': ('gates/tools/init.py', '        out.append("%s (%s): %s; doctor refuses this repository state (%s)"', '        out.append("%s (%s): %s; doctor refuses this repository condition (%s)"'),
    '4d4-b-18': ('gates/tools/init.py', 'one directory; doctor refuses this layout (doctor.indexes)', 'one folder; doctor refuses this layout (doctor.indexes)'),
    # re-pointed in the fix of F-20261211-4a2u (fix round 1 part b2: `_hooks_fault` takes its base from `doctor._locate`; the inside-or-outside test is now `_shown`'s): 4d4-b-22, -23, -25, -45 (4d4-b-21 is dropped below)
    # dropped 4d4-b-21: `rel == ".."` -> `rel != ".."` in `_shown` (stream-common :84.5: F-20261211-4a2u, whose fix round 1 part b2 (812a9b30) added the line, has the red-on-parent transcript mutations/4d4-b-fr1c.md; planted-bug-audit-2026-12-15.md)
    '4d4-b-22': ('gates/tools/init.py', 'rel.startswith(".." + os.sep) else rel', 'rel.startswith("..") else rel'),
    # dropped 4d4-b-24: `githooks._hooks_path(root) is not None` is gone (a hooks path outside the root is judged when it lies in the common git directory, U2); 4d4-b-70, the `found is None` id, is dropped too (below)
    '4d4-b-37': ('gates/tools/init.py', '        if _outside_ascii(value) or _is_reported(value, names):\n            continue\n        fault = judge', '        if _is_reported(value, names):\n            continue\n        fault = judge'),
    # re-pointed in final review fix round 4 (F-20261213-7aw3: the call passes `extra.labelled`, the objects `_plan_hooks` names by a label; same mutation): 4d4-b-45
    # re-pointed in FR1-c child 2a1 (the call passes `writes, extra.hooks` after `extra.labelled`, so the old text is a prefix of the line; same mutation): 4d4-b-45
    '4d4-b-45': ('gates/tools/init.py', '_doctor_existing(root, cfg, version, answers, not extra.hooks_refused, conflicts, extra.labelled,', '_doctor_existing(root, cfg, version, answers, extra.hooks_refused, conflicts, extra.labelled,'),
    # F-20261211-ijdr F6 (the `!=` id of `_walk_fault`'s last-component guard) and the guards added by the fix of F-20261211-y6iv, -ijdr F5
    # dropped 4d4-b-46: `i == len(parts) - 1` -> `!=` on the same `_walk_fault` line as 4d4-b-5 (4d4-b-4, on the same line, is dropped too; stream-common :84.5: F-20261210-58db added the line, red-on-parent transcript mutations/4d4-b.md; F-20261211-y6iv, which re-planted this id, has mutations/4d4-b-fr1.md; planted-bug-audit-2026-12-15.md)
    '4d4-b-47': ('gates/tools/init.py', '        if pair is not None:\n', '        if pair is None:\n'),
    '4d4-b-48': ('gates/tools/init.py', '        if parent is not None:\n', '        if parent is None:\n'),
    '4d4-b-50': ('gates/tools/init.py', '    for i in range(1, len(parts)):\n', '    for i in range(2, len(parts)):\n'),
    # F-20261211-4a2u (review 1 F3, the non-hooks members): the listing judge, the content judges of INDEX.md and context.yml and the workflow file
    # dropped 4d4-b-53: `if reason is None:` -> `is not None` before `schema.validate_markdown` in `_context_fault` (stream-common :84.5: F-20261211-4a2u, whose fix round 1 part b1 added the line, has the red-on-parent transcript mutations/4d4-b-fr1b.md; planted-bug-audit-2026-12-15.md)
    '4d4-b-57': ('gates/tools/init.py', '"cannot be checked: %s: %s" % (type(e).__name__, e)', '"cannot be check: %s: %s" % (type(e).__name__, e)'),
    '4d4-b-60': ('gates/tools/init.py', '    except (FileNotFoundError, NotADirectoryError):\n        return None\n    except OSError as e:\n        return rel, ', '    except (FileNotFoundError,):\n        return None\n    except OSError as e:\n        return rel, '),
    '4d4-b-61': ('gates/tools/init.py', '"cannot read the directory (%s)" % (e.strerror', '"cannot read the directories (%s)" % (e.strerror'),
    '4d4-b-65': ('gates/tools/init.py', '    return _escape_fault(root, rel) or _unreadable_fault(root, rel)', '    return _escape_fault(root, rel)'),
    # dropped 4d4-b-67: its operand `fault[0] == CI_PATH` is gone (a parent of the workflow that is no directory is refused, F-20261211-4a2u fix round 1 part b2); 4d4-b-91 is the `fault is not None` id
    # dropped 4d4-b-69: the same operand `fault[0] == CI_PATH` (the `!=` variant); gone with it
    # dropped 4d4-b-68: the label "CI workflow" -> "CI workflows" in the workflow block (stream-common :84.5: F-20261211-4a2u, whose fix round 1 part b1 added the line, has the red-on-parent transcript mutations/4d4-b-fr1b.md; planted-bug-audit-2026-12-15.md)
    # fix round 1 part b2 (F-20261211-4a2u: W, K1, K2, U2, D): `_hooks_fault`'s base from `doctor._locate` and its open check, `_hook_entry_faults`, `_workflow_fault`, their calls in `_doctor_existing`; ids 4d4-b-70 to -91 (-70 is dropped below)
    # dropped 4d4-b-70: `if found is None:` -> `is not None` in `_hooks_fault` (stream-common :84.5: F-20261211-4a2u, whose fix round 1 part b2 added the line, has the red-on-parent transcript mutations/4d4-b-fr1c.md; planted-bug-audit-2026-12-15.md)
    '4d4-b-73': ('gates/tools/init.py', '"%s cannot be opened as a directory"', '"%s cannot be open as a directory"'),
    '4d4-b-78': ('gates/tools/init.py', '"%s (git hook): not a hook shim of this framework; doctor refuses this repository state "', '"%s (git hook): not a hook shim of this framework; doctor refuses this repository condition "'),
    '4d4-b-79': ('gates/tools/init.py', '    except GateError as e:\n        raise _input(e) from None\n    for line in res.lines:', '    except KeyError as e:\n        raise _input(e) from None\n    for line in res.lines:'),
    '4d4-b-88': ('gates/tools/init.py', '    except GateError as e:\n        return CI_PATH, str(e), "doctor.ci"', '    except KeyError as e:\n        return CI_PATH, str(e), "doctor.ci"'),
    '4d4-b-89': ('gates/tools/init.py', '"cannot be checked: %s" % doctor._why(e)', '"cannot be check: %s" % doctor._why(e)'),
    '4d4-b-90': ('gates/tools/init.py', '    return (CI_PATH, line.reason, "doctor.ci") if line.status == "FAIL" else None', '    return (CI_PATH, line.reason, "doctor.ci") if line.status != "FAIL" else None'),
    '4d4-b-93': ('gates/tools/init.py', '        return rel, "is a symlink"', '        return rel, "is a symlnk"'),
    # the LOW commit (F-20261212-9vpq): the workflow file's link reads as doctor.extras' text
    # dropped 4d4-b-95: :84.4 one id per condition the generated matrix enumerates (C58, ch/c31-review-5a.md); 4d4-b-94 stands for the condition `link is not None and stat.S_ISLNK(mode)`
    '4d4-b-96': ('gates/tools/init.py', 'link="is a symlink")', 'link="is a symlnk")'),
    # fix round 2 (F-20261212-4gip): `_load_config` refuses a parent link and a last-component link that resolves, as doctor's reader does (`init.config`)
    # dropped 4d4-b-97: `os.path.islink(...parent)` -> `not` in `_load_config` (stream-common :84.5: F-20261212-4gip, whose fix added the line, has the red-on-parent transcript mutations/4d4-narrow-i.md, red at 34f6490 with 9 failures; planted-bug-audit-2026-12-15.md)
    '4d4-b-99': ('gates/tools/init.py', '    if os.path.islink(path) and os.path.exists(path):', '    if os.path.islink(path) and not os.path.exists(path):'),
    '4d4-b-100': ('gates/tools/init.py', '"%s: parent %s is a symlink; run /strict-delivery:doctor', '"%s: parent %s is a symlnk; run /strict-delivery:doctor'),
    '4d4-b-101': ('gates/tools/init.py', '"%s: is a symlink; run /strict-delivery:doctor', '"%s: is a symlnk; run /strict-delivery:doctor'),
    # fix round 2 (F-20261212-mnwe): `_overview_fault` walks the parents of `paths.index` below the root (`_linked_parent`) and refuses a link as doctor's reader does
    '4d4-b-105': ('gates/tools/init.py', '"parent %s is a symlink" % linked', '"parent %s is a symlnk" % linked'),
    # final review fix round 1 (C67 A2, :84.1: one hand-picked id per changed condition that is no guard): the ternaries `None if ... is None else (object, reason)` of the three file judges and of
    # `_architecture_fault`'s walk, `_load_config`'s absent-config test and the `p is not None` filter of `_named_objects`; and (Decision (controller)) the open flag of `_read_data`
    # (a path-safety guard statement, the class of F-20261210-hs7g: a FIFO is never opened blocking), pinned by test_fifo_is_opened_nonblocking (id 4d4-b-112; fix round 2, D3: the test moved to
# tests/test_init_fifo_open.py, its own KILL module, because the mutant blocks every FIFO member of tests.test_init_existing_objects until the runner's limit, a TIMEOUT that fails the CI summary); A3's `_spaced` filter (:89 needs no id for the fix itself)
    '4d4-b-106': ('gates/tools/init.py', '    if not os.path.lexists(path):\n        return copy.deepcopy(config.DEFAULTS), False', '    if os.path.lexists(path):\n        return copy.deepcopy(config.DEFAULTS), False'),
    '4d4-b-107': ('gates/tools/init.py', '        return None if fault is None else (where, fault)', '        return None if fault is not None else (where, fault)'),
    '4d4-b-108': ('gates/tools/init.py', '[1]\n    return None if reason is None else (rel, reason)', '[1]\n    return None if reason is not None else (rel, reason)'),
    '4d4-b-109': ('gates/tools/init.py', 'if errs else None\n    return None if reason is None else (rel, reason)', 'if errs else None\n    return None if reason is not None else (rel, reason)'),
    '4d4-b-110': ('gates/tools/init.py', '[:_REASON_MAX]\n    return None if reason is None else (rel, reason)', '[:_REASON_MAX]\n    return None if reason is not None else (rel, reason)'),
    '4d4-b-111': ('gates/tools/init.py', 'for p in pair.groups() if p is not None)', 'for p in pair.groups() if p is None)'),
    '4d4-b-112': ('gates/tools/init.py', '        fd = os.open(path, os.O_RDONLY | getattr(os, "O_NONBLOCK", 0))', '        fd = os.open(path, os.O_RDONLY)'),
    '4d4-b-113': ('gates/tools/init.py', 'for k in found if " " in k)', 'for k in found if ": " in k)'),
    # final review fix round 2 (D1, :84.1 one hand-picked id per changed regex piece of `_mask`'s lookahead; the red-on-parent run of mutations/fr2-d1-d3.md covers the pair, :89):
    # the exclusion of managed's own `": managed block malformed: <field>: "` separator (the condition of `own`), and the end of the line as the end of a name (`|$`, removed)
    '4d4-b-114': ('gates/tools/init.py', 'if k.endswith(_MALFORMED) else ""', 'if not k.endswith(_MALFORMED) else ""'),
    '4d4-b-115': ('gates/tools/init.py', '| \\(| is not a directory)" % (re.escape(k), own)', '| \\(| is not a directory|$)" % (re.escape(k), own)'),
    # final review fix round 5 (F-20261213-uyxs, :84.1 one hand-picked id): `note` drops a fault only when its own object is one a `_plan_hooks` label names
    # dropped 4d4-b-116: `note`'s label test `_fold(where) in labels` -> `not in` (stream-common :84.5: F-20261213-uyxs has the red-on-parent transcript mutations/fr5-uyxs.md; planted-bug-audit-2026-12-15.md)
    # FR1-c child 2a1 (Q-CFG30-1 (b), Q-CFG33-1 (a): `_existing_lines`, the call of `doctor.existing`; :84.1 guards per operand with boundary variants, :70 one id per
    # message, none on calls, constants or arguments (:100); the 15 record kinds, the hook names and the fixed labels are enumerated by G-B (:84.4), so only the conditions are planted)
    '4d4-b-117': ('gates/tools/init.py', 'ln.reason == doctor.FAILED_INDEXES:', 'ln.reason != doctor.FAILED_INDEXES:'),
    '4d4-b-118': ('gates/tools/init.py', '        if (not judged and ln.id.startswith("doctor.githooks.")) or _fold(obj) in labels:', '        if (judged and ln.id.startswith("doctor.githooks.")) or _fold(obj) in labels:'),
    '4d4-b-119': ('gates/tools/init.py', '        if faulted and ln.id == "doctor.githooks.hooks-path":', '        if not faulted and ln.id == "doctor.githooks.hooks-path":'),
    # dropped 4d4-b-120: `len(full) > len(cut)` -> `<` (stream-common :84.2: `>` -> `<` is not a boundary variant; planted-bug-audit-2026-12-15.md; its line is gone: the `full` branch of init.py `_existing_lines` was dead after the a5ja fix, 84f832e3, member b, and child 2b-2a removed it)
    # re-pointed in FR1-c child 2b-2a (the `elif` is an `if` and the `cut in keys or` operand is removed with the dead `full` branch; same mutation): 4d4-b-121
    '4d4-b-121': ('gates/tools/init.py', '            if obj == doctor.CONFIG and any(cut.startswith(v + "/") for v in keys):', '            if obj != doctor.CONFIG and any(cut.startswith(v + "/") for v in keys):'),
    '4d4-b-122': ('gates/tools/init.py', '            obj = where if fault is not None and where else head', '            obj = where if fault is None and where else head'),
    '4d4-b-123': ('gates/tools/init.py', '        if _fold(obj) in labels:  # the object a', '        if _fold(obj) not in labels:  # the object a'),
    '4d4-b-124': ('gates/tools/init.py', '        if _is_reported(obj, names):\n            continue\n        what, reasons, checks = grouped[obj]', '        if not _is_reported(obj, names):\n            continue\n        what, reasons, checks = grouped[obj]'),
    '4d4-b-125': ('gates/tools/init.py', '        reasons.append(ln.reason[len(head) + 2:] if ln.reason.startswith(head + ": ") else ln.reason)', '        reasons.append(ln.reason[len(head) + 2:] if not ln.reason.startswith(head + ": ") else ln.reason)'),
    '4d4-b-126': ('gates/tools/init.py', '    planned = {w.path: (w.text.encode("utf-8") if w.kind == "file" else None) for w in writes}', '    planned = {w.path: (w.text.encode("utf-8") if w.kind != "file" else None) for w in writes}'),
    '4d4-b-127': ('gates/tools/init.py', '        lines.append("%s (%s): %s; doctor refuses this repository state (%s)" % (', '        lines.append("%s (%s): %s; doctor refuses this repository state (%s" % ('),
    '4d4-b-128': ('gates/tools/init.py', '        return "%s record" % kind if kind is not None', '        return "%s recrd" % kind if kind is not None'),
    '4d4-b-129': ('gates/tools/init.py', 'head in keys or head == CI_PATH or any(head.startswith(v + "/") for v in keys)):', 'head in keys or head != CI_PATH or any(head.startswith(v + "/") for v in keys)):'),
}
KILL = {
    '4d4-b-1': ('tests.test_init_existing_objects',),
    '4d4-b-9': ('tests.test_init_existing_objects',),
    '4d4-b-12': ('tests.test_init_existing_objects',),
    '4d4-b-13': ('tests.test_init_existing_objects',),
    '4d4-b-14': ('tests.test_init_existing_objects',),
    '4d4-b-15': ('tests.test_init_existing_objects',),
    '4d4-b-16': ('tests.test_init_existing_objects',),
    '4d4-b-17': ('tests.test_init_existing_objects',),
    '4d4-b-18': ('tests.test_init_existing_objects',),
    '4d4-b-22': ('tests.test_init_existing_objects',),
    '4d4-b-37': ('tests.test_init_existing_objects',),
    '4d4-b-45': ('tests.test_init_existing_objects',),
    '4d4-b-47': ('tests.test_init_existing_objects',),
    '4d4-b-48': ('tests.test_init_existing_objects',),
    '4d4-b-50': ('tests.test_init_existing_objects',),
    '4d4-b-57': ('tests.test_init_existing_objects',),
    '4d4-b-60': ('tests.test_init_existing_objects',),
    '4d4-b-61': ('tests.test_init_existing_objects',),
    '4d4-b-65': ('tests.test_init_existing_objects',),
    '4d4-b-73': ('tests.test_init_existing_objects',),
    '4d4-b-78': ('tests.test_init_existing_objects',),
    '4d4-b-79': ('tests.test_init_existing_objects',),
    '4d4-b-88': ('tests.test_init_existing_objects',),
    '4d4-b-89': ('tests.test_init_existing_objects',),
    '4d4-b-90': ('tests.test_init_existing_objects',),
    '4d4-b-93': ('tests.test_init_existing_objects',),
    '4d4-b-96': ('tests.test_init_existing_objects',),
    '4d4-b-99': ('tests.test_init_existing_objects',),
    '4d4-b-100': ('tests.test_init_existing_objects',),
    '4d4-b-101': ('tests.test_init_existing_objects',),
    '4d4-b-105': ('tests.test_init_existing_objects',),
    '4d4-b-106': ('tests.test_init_existing_objects',),
    '4d4-b-107': ('tests.test_init_existing_objects',),
    '4d4-b-108': ('tests.test_init_existing_objects',),
    '4d4-b-109': ('tests.test_init_existing_objects',),
    '4d4-b-110': ('tests.test_init_existing_objects',),
    '4d4-b-111': ('tests.test_init_existing_objects',),
    '4d4-b-112': ('tests.test_init_fifo_open',),
    '4d4-b-113': ('tests.test_init_existing_objects',),
    '4d4-b-114': ('tests.test_init_existing_objects',),
    '4d4-b-115': ('tests.test_init_existing_objects',),
    '4d4-b-117': ('tests.test_init_doctor_b',),
    '4d4-b-118': ('tests.test_init_existing_objects',),
    '4d4-b-119': ('tests.test_init_doctor_b', 'tests.test_init_existing_objects'),
    '4d4-b-121': ('tests.test_init_doctor_b',),
    '4d4-b-122': ('tests.test_init_existing_objects',),
    '4d4-b-123': ('tests.test_init_existing_objects',),
    '4d4-b-124': ('tests.test_init_doctor_b',),
    '4d4-b-125': ('tests.test_init_doctor_b',),
    '4d4-b-126': ('tests.test_init_doctor_b',),
    '4d4-b-127': ('tests.test_init_doctor_b',),
    '4d4-b-128': ('tests.test_init_doctor_b',),
    '4d4-b-129': ('tests.test_init_existing_objects',),
}
# FR1-c child 2a1: no old id is dropped (planted-bug-drops.txt lists none of this table); 4d4-b-117 to -119 and -121 to -129 are new (-120 is dropped, see its `# dropped` line). FR1-c child 2a2-a (F-20261215-2u8j): the guards among them are -117, -118, -119, -123, -124 and -126;
# -127 and -128 are messages, so not in GUARD. 4d4-b-121, -122, -125 and -129 are one hand-picked id each, outside GUARD (stream-common :84.1, the reading of -113 to -115 below): -121 and -122 and -129 pick the head and the
# object a refusal line names (gates/tools/init.py `_existing_lines`, the `if obj == doctor.CONFIG` branch, the `_walk_fault` object, the `head in keys` test), -125 strips the reason's prefix; none decides whether a state is refused.
# 4d4-b-113 to -115 are not in GUARD (stream-common :84.1, the controller's reading of F-20261213 E2): `_spaced`'s filter (gates/tools/init.py:511) and `_mask`'s lookahead pieces (:525-526) only pick
# the names of a conflict line's head out of its text; none of them refuses input, checks a permission, a path or safety, so each is one hand-picked id.
# 4d4-b-47, -48 left GUARD in final review fix round 5 (F-20261213-tz95, the same reading): `_named_objects`'s pair and parent tests (gates/tools/init.py:978, :981) only pick names out of a line.
# FR1-c child 2a2-a (planted-bug audit 2026-12-15): 4d4-b-4, -21, -46, -53, -68, -70, -97 and -116 are dropped above (:84.5), 4d4-b-120 too (:84.2); each had a finding with a red-on-parent transcript or a non-boundary operator.
# (4d4-b-116, when it stood, was not in GUARD for the same reading): `note`'s label test (F-20261213-uyxs) decides which line names an object, not whether input is refused (exit 1 stands by the label line).
# FR1-c child 2b-2c part 1 (U1, owner answer Q-CFG43-1 (a)): gates/tools/init.py `_planned_config` and its call in `_build` (`cfg = extra.cfg = _planned_config(root, text)`) change the config every later step reads
# (a value source, not a condition) and add no condition and no message of their own (the loader's refusal is the loader's, `config.load_read`); no id (stream-common :84.1, :100), and the finding's red-on-parent
# transcript mutations/fr1c-u1.md stands for the line (:89). No existing id's text changed: every `old` snippet of this table and of the other tables that target init.py occurs once at the head as before (scan, RF row).
GUARD = (
    '4d4-b-1',
    '4d4-b-22',
    '4d4-b-37',
    '4d4-b-45',
    '4d4-b-50',
    '4d4-b-60',
    '4d4-b-65',
    '4d4-b-79',
    '4d4-b-88',
    '4d4-b-90',
    '4d4-b-99',
    '4d4-b-112',
    '4d4-b-117',
    '4d4-b-118',
    '4d4-b-119',
    '4d4-b-123',
    '4d4-b-124',
    '4d4-b-126',
)
# dropped 4d4-b-10: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-b-102: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-b-103: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-b-104: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-b-11: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-b-19: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-b-20: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-b-23: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-b-25: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-b-26: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-b-27: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-b-28: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-b-29: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-b-30: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-b-31: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-b-32: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-b-33: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-b-34: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-b-35: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-b-36: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-b-38: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-b-39: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-b-40: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-b-41: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-b-42: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-b-43: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-b-44: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-b-49: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-b-5: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-b-51: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-b-52: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-b-54: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-b-55: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-b-56: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-b-58: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-b-59: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-b-6: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-b-62: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-b-63: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-b-64: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-b-66: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-b-7: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-b-71: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-b-72: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-b-74: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-b-75: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-b-76: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-b-77: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-b-8: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-b-80: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-b-81: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-b-82: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-b-83: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-b-84: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-b-85: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-b-86: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-b-87: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-b-91: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-b-92: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-b-94: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-b-98: proven e8a238e6, owner 3b / V2-64
# Kept (merge of origin/main a115e78f into config batch 2 (#78), config controller 49 child C138): 4d4-b-45 keeps its M entry, KILL row and GUARD entry; main's `# dropped` line for it (proven e8a238e6, owner 3b / V2-64) is removed: FR1-c child 2a1 (the re-pointed comment above its entry) changed its target line on the branch after the proof at e8a238e6, so the proof does not cover the line (fail closed). Main's `# dropped` lines for 4d4-b-4, -21, -46, -53, -68, -70, -97 and -116 are removed too: the branch dropped those eight itself (the `# dropped` lines above, one dropped line per id)
