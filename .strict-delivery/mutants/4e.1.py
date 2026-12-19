# Task 4e.1 child G, part 1a-1 (gates/tools/upgrade.py lines 1-510, from the top of the file through `_duplicate_notes`): the planted
# bugs of the conditions, guard statements and distinct messages the generator ch/c50-g1a-gen.py prints for that range (the classification
# is ch/c50-g1a-class.md: one row per candidate). Part 1a-2 adds `_plan_blocks` (:511) and below, part 1a-3 managed.py (xn2s).
# Rules (stream-common): r84.1 per-operand ids only on guard conditions (refusal, permission, path and safety checks), one hand-picked
# id for every other condition; r84.2 boundary variants only (`>`/`>=`, `<`/`<=`, `==`/`!=`, `in`/`not in`, `is`/`is not`; for `!=` the
# variant is `==` only); r84.4 one id per condition where an existing generated test matrix enumerates the operand (the tag matrix
# test_tag_classes_generated of tests/test_upgrade.py :986 enumerates the tag classes of `_tag_reason` and `_newer` only: its KINDS (:925) hold no markdown kind
# and `buildable` (:942) drops the config kind, so `_tag_error` and `_markdown_reason` are not enumerated, see the FX1 paragraph below); r89.5 no id on a line whose finding was fixed with a red-on-parent transcript; r100 no id for a call, constant or argument
# that is not a condition or guard statement, one id per distinct message (duplicates dropped); an `if` or `except` that guards a refusal
# is one id (its test negated or neutralised, or the clause stops matching: the table's convention of 4e.1-m.py), and that id is also the
# guard statement's (the same mutation, so a second id is dropped as identical); a guard statement with no condition of its own (the
# `else` of `_parse`) has its own id. GUARD lists the guard ids: the 34 message ids and the 35 other hand-picked ids are not guards.
# Not planted (line: rule, reason):
#   r100 constants and builders: :49 :53 (the ids `upgrade.input` and `upgrade.config` are constants of UpgradeError), :273 (MIGRATE) :279 (FRONT) (id
#     prefix and delimiter, no message), :468 (the `": "` of the strip `str(e)[len(rel) + 2:]`, a constant of no condition since FX2a: 4e1u-123 dropped below), :222 (the text is config.MISSING, a message of config.py).
#   r100 guard statements that are the statement of a planted condition or clause (the identical mutation, dropped): :77 :86 :88 :92 :94
#     :103 :117 :120 :124 :132 :136 :161 :165 :176 :179 :180 :189 :196 :220 :224 :230 :232 :235 :238 :243 :248 :264 :267 :293 :295 :305 :308
#     :311 :312 :323 :327 :333 :335 :348 :351 :358 :362 :441 :459 :491 (each is the raise or return under the condition or clause whose id is on the
#     same or the previous line; the message of each is its own id).
#   r70 duplicate message: :296 (the text of :180).
#   r84.2 equivalent: `int(digits) > current` to `>=` at :178 and :285 (equality cannot reach `_tag_error` or `_newer`: a tag equal to the current
#     version is the current tag, `migrate` and `_record_row` / `_markdown_reason` take it before), `block.begin < n <= block.end + 1` at :505
#     (the begin and end marker lines are no body entries; 4e1u-134 stands for the condition).
#   r89.5 fixed with a red-on-parent transcript (.strict-delivery/state/plans/2026-10-31-strict-delivery-framework/mutations/4e1-upgrade.md): :174
#     (RECORD_TAG for the config tag, F-20261214-dyap, red at the parent: line 7 and line 10), :368 :369 (the migrated row validated, F-20261214-392q,
#     lines 5, 6, 10 and PF1A-2, -3, -4), :374 :375 :386 :394 :404 :409 :410 :411 :412 :425 :428 :461 :462 (`_managed_files`, `_joined`,
#     `_named_and_managed`, `_listed_twice`, the two-roles conflicts of `_plan_records`, all added by c320cc1d for F-20261214-yha3 (b) and (c), red at the parent:
#     lines 22 to 26 and PF1B-1 to PF1B-6). The other four transcripts of the brief (4e1-a2br.md, 4e1-a2bc.md, 4e1-a2bf.md, 4e1-g1b.md) hold no line of 1-510.
# Hand-picked, not guard (r84.1): the non-refusal conditions, one id each: 4e1u-011, -018, -019, -031 to -034, -037, -040, -066 to -069, -071 to -074, -077,
# -091, -092, -098, -099, -102, -105, -108, -116, -118, -119, -124, -126, -130, -132 to -135.
# Observation for the CI run (closed by FX2a, below): `_emit`'s except clause (4e1u-047 and -048) is reached only when a migrated config row cannot be emitted;
# test_fake_migration_unemittable_row_refused now makes it so (a registered step that leaves a lone surrogate), the clause is not dead code (stream-common :77).
# Part 1a-2 (upgrade.py lines 511-955, from `_plan_blocks` to the end of the file): ids 4e1u-137 to 4e1u-220, the classification is ch/c50-g1a2-class.md
# (174 candidates of the same generator, whose whole-file output is unchanged by the qkvh docstring edits: no line moved). The rules above apply.
# 83 ids: 45 guard (in GUARD), 12 message, 26 hand-picked non-guard. Five message ids (4e1u-195, -196, -218, -219, -220) are refusal, conflict and note
# texts the generator does not list (an `append` to `texts`, or a text inside a returned list): added by reading the code (one id per distinct message, r100).
# Not planted in :511-955 (line: rule, reason):
#   r89.5 fixed with a red-on-parent transcript: F-20261215-jrbh (mutations/4e1-g1b.md lines 2-7, commit 2a200961, red at the parent dc62f3ee, and its planted G1B-1 is
#     the condition of :677): :543 :579 (the `None` of an absent file; the condition of :543 is on the changed line) :677 (`_file_writer`) :764 :766 (`render_plan` prints
#     None as the empty old text); F-20261215-shge (mutations/4e1-shge.md, commit of config run 56, red at the parent 2a19f308: the conflict arm :532-:534, the re-read of an absent
#     file :535-:542 and the refusal :544-:545 of `_plan_blocks`, whose conditions have no id); F-20261214-yha3 (mutations/4e1-upgrade.md lines 4 and 20-21, commit c320cc1d, red at the parent 96879be, PF1B-7 and PF1B-8 are planted
#     there): :656 :660 :662 :666 (`_hook_notes`) and :740 (the two-roles refusal of `plan_upgrade`).
#   r100 guard statements that are the statement of a planted condition or clause (the identical mutation, dropped): :522 :563 :633 :648 :734 (each is the raise or
#     return under the condition or clause whose id is on the same or the previous line; the message of each is its own id).
#   r100 constants: :778 :779 (WRITE_ID and DIFF_ID are the ids of the FAIL lines, as :49 and :53), :842 (`"; "`, the separator of the joined texts, as :468).
#   r70 duplicate message: :645 (the text of :631).
# r84.4: :601 and :644 are one id each (the generated product test_upgrade_hooks_dirs_product of tests/test_upgrade.py enumerates the directory and the foreign
# operands); r84.1: the other operands of the non-guard conditions :621 :762 :786 :838 :890 :906 are covered by the one hand id of the line.
# Hand-picked, not guard (r84.1): 4e1u-140, -148, -151, -153, -156, -157, -165, -166, -175, -177, -182, -185, -188, -192 to -194, -198 to -203, -205, -206, -212, -217 (-216 is a guard since FX1, below).
# Round-3 fix FX1 (config run 52; F-20261215-e84k, -jyif, -vjee): the generator is now ch/c52-g1a-gen-fx.py and its output ch/c52-g1a-gen-fx.out (whole file: 560 candidates).
# The 513 candidates of ch/c50-g1a-gen.out are unchanged (their sha256 4287629a...0610 holds); the new generator adds two kinds: `text` (every str expression outside a docstring
# that holds a space, a % or ends in a newline: output formats, refusal and note texts, separators, templates; the same text again is marked dup:N: one id per distinct text,
# r70) and `id text` (the first argument of UpgradeError(...) and _fail(...), the id of a FAIL line): 47 new candidates, 42 text and 5 id text. Ids 4e1u-221 to 4e1u-241 are
# added (21 ids; M and KILL 241, GUARD 119); no id of 001-220 is changed or dropped. GUARD gains: 4e1u-216 (`sub == "apply"` decides whether anything is written: Decision
# (controller), run 51); the two guard operands `m is None` of :175 and :307, 4e1u-240 and -241 (r84.4 does not reach them: the generated tag matrix test_tag_classes_generated
# of tests/test_upgrade.py :986 builds no config kind, `buildable` :942, and no markdown kind, KINDS :925; a scratch script found every other r84.4 operand, :285 :292 of the tag matrix and :601
# :644 of the hooks product test_upgrade_hooks_dirs_product :1869, taking both values over its cells); and the ids of the guard statements and guard constants that are FAIL-line ids (r100: :49 :53 :180 -> 4e1u-221,
# -222, -223; WRITE_ID and DIFF_ID -> 4e1u-233, -234; :946 -> 4e1u-239). Message and output-format ids are not guards.
# The 47 new candidates, each with its id or its reason (r70 duplicate, r100 not printed or not a condition or guard statement, r89.5 as above):
#   planted: :49 4e1u-221, :53 -222, :180 -223 (the FAIL-line ids upgrade.input, upgrade.config, upgrade.migrate.), :665 -226 (the note: r89.5 would allow none, one id per distinct
#     message, r70), :705 -227 (ask's refusal text), :761 -228 (`note: %s\n`), :763 -229 (`no changes\n`), :767 -230, :768 -231, :774 -232 (`FAIL %s: %s\n`), :867 -235 (the `"\n"` that ends
#     a printed diff line; the generator's dup:157 mark is the text alone: :157 splits file text), :882 -236, :906 -237, :915 -238 (the FAIL line of the diff, another template than
#     :774), :946 -239 (upgrade.conflict); already planted (the generator now lists them as text): :577 -218, :583 -219, :585 -220, :839 -195, :841 -196.
#   old candidates the review class names, now planted (one id per distinct message): :374 NAMED_TEXT -224 and :375 LISTED_TEXT -225 (listed r89.5 above: the red-on-parent transcript
#     names the texts, an id is added all the same), :778 WRITE_ID -233 and :779 DIFF_ID -234 (listed r100 above, the ids of the FAIL lines).
#   r70 duplicate of a planted text: :943 (`_fail("upgrade.input", ...)`: the text of :49, -221), :273 MIGRATE (the text `upgrade.migrate.` of :180, -223; listed r100 above), :908 (dup:761,
#     -228), :644 (dup:631, -163).
#   r100 not printed, or not a condition or guard statement: :167 (the line written into the config file), :303 :240 :290 :309 :345 (the tag values compared with the tag and passed as
#     the arguments of the planted messages), :277 (a pattern), :366 `"---\n"` (the delimiter of the written file), the `"\n"` split and join separators of file text :157 :168 :302
#     :321 :328 :366 :498 :504 :864 and the one of `FRONT + "\n"` :683 (not printed), :150 `" "` (an operand of 4e1u-033's tuple), :163 `" \t"` (the strip characters), the `": "` of
#     :575 and :837 (since FX2a the :468 and :575 `": "` strips are gone, as 4e1u-123 and -145 below; the one left is the `": "` of the condition `ln.reason.startswith(p + ": ")`, now :837,
#     a comparison constant inside the condition 4e1u-193; its row in the generator's output is classed `comparison constant`, not a duplicate).
#   r89.5 as above: :394 `" and "` and `", "` (the joiners of LISTED_TEXT, whose texts are 4e1u-225's).
# Round-3 fix FX2a (config run 52; F-20261215-bz5p, -cdei, -a954): three dead arms of upgrade.py are removed (stream-common :77; git grep of the raises of
# managed._inspect in gates/lib/managed.py: every ManagedError it raises is `"%s: cannot read (%s)" % (path, e.strerror)`, so the text always starts with the
# path and `": "`; the config row of plan.writes always has a str old text, `_plan_config` returns the file's text), and the ids of the removed conditions go
# (stream-common :76), M 239, KILL 239, GUARD 119 (neither id was a guard):
# dropped 4e1u-123: the condition `str(e).startswith(rel + ": ")` of `_plan_records` (:468) is removed: the else arm was dead, the strip `str(e)[len(rel) + 2:]` is the only code left and
#   tests.test_upgrade.test_record_file_unreadable asserts its result (`cannot read (Permission denied)`).
# Merge of origin/main 1e343f0a (config batch 2, #78; tests/test_mutant_tables.py arrived with it): ids 4e1u-067, -068 and -237 are dropped, 4e1u-184 is re-pointed (M and KILL 240, GUARD 122; F-20261216-cp5i):
# dropped 4e1u-067: second id on the non-guard line gates/tools/upgrade.py :244 (the lint keeps the first, 4e1u-066, the swap of the condition `!=` that decides `reemit`; this id and 4e1u-068 swap a comprehension filter, a per-operand id of a non-guard condition) (:84.1, :100)
# dropped 4e1u-068: third id on the non-guard line gates/tools/upgrade.py :244, the row-side comprehension filter, same reason as 4e1u-067 (:84.1, :100)
# dropped 4e1u-237: second id on the non-guard line gates/tools/upgrade.py :906 (the lint keeps the first, 4e1u-205, the `or NONE_WRITTEN` operand of the line's one condition); the template `"written: %s\n"` is a constant of no condition on a line that already holds an id (:84.1, :100)
# 4e1u-184 (`if refused:` of `plan_upgrade`, :750, the refusals of `_refusals`, PO6) is re-pointed: its old text `    if refused:\n` also occurs at :544 (`_plan_blocks`, whose refusal is r89.5, F-20261215-shge), so it now holds the return under the condition too (same line :750, same mutation `if False:`).
# 4e1u-212 is re-pointed (config run 60, F-20261216-qft5, mutations/4e1-b2fr-fx1.md): the condition `if sub == "apply"` of `real = _root(root) if sub == "apply" else root` in `main` is removed, `main` resolves the root once for both subcommands (`real = _root(root)  # once per run`) and gives that value to `_plan_at` and `_apply`; the mutation is the same bug, the root left unresolved (`real = root`), killed by test_apply_root_forms as before.
# dropped 4e1u-145: the condition `str(e).startswith(path + ": ")` of `_plan_ci` (:575) is removed for the same reason; test_ci_unreadable_file asserts its result.
# 4e1u-047, -048 (`_emit`'s except clause) and -053 (`_plan_config`'s) are no longer unreached: tests.test_upgrade.test_fake_migration_unemittable_row_refused and
# test_config_unreadable_refused kill them (the observation of the 1a-1 header above is closed).
# Round-3 fix FX3a (config run 53; F-20261215-vxu4, -952c, -h53w): the generator is now ch/c53-g1a-gen-fx3.py and its output ch/c53-g1a-gen-fx3.out, a total classification of
# gates/tools/upgrade.py (lines 1-955): every str constant outside a docstring (316), every condition (if, elif, while, ifexp test, comprehension if, and/or operand, comparison operator,
# except clause: 101 + 23 + 18 + 84 + 144 + 29 = 399 rows, `and`/`or` operands and comparisons counted as the file's ast holds them) and every call of a FAIL-id builder (9) is one row, 724 in all, and
# each row is an `id NNN` of this table (the id's changed region lies in the row's node, or the node in the region) or a reason of the closed list printed in the output's header (docstring,
# duplicate text of id N, dict key, comparison constant, git argument, codec name, r100 argument, r84.1, r84.2 equivalent, r84.4 enumerated by a generated matrix, r89.5 reading, id flows
# from callers); no row is suppressed by where it stands (a constant below a `%` template's arguments, in a tuple, in a loop's literal is its own row: DRA-1). The FAIL-id rule is derived by
# reading result.py and upgrade.py (the callee list is printed: UpgradeError, _fail, run_check, _input_fail, _own_result, run_gate, Line, Result.fail, Result.passed), not a hand list: DRA-2.
# Counts per class: id 382, r100 argument 81, comparison constant 67, r89.5 reading 47, docstring 46, r84.1 36, dict key 29, git argument 14, duplicate text of id 6, r84.4 6, r84.2 equivalent 4,
# codec name 4, id flows from callers 2 (UNCLASSIFIED 0); the sha256 of the printed rows is 67839f5a...6ec3, identical on /usr/bin/python3 (3.9) and /opt/homebrew/bin/python3.13 (ids 244 and 245
# are the only new ids: the check names `"doctor"` and `"run_all"` of `_checks`, in GUARD, KILL tests.test_upgrade_apply). FX3b (a3e83dd0) added two lines to upgrade.py between :757 and :760 (a docstring
# sentence and `_exact("plan", plan, UpgradePlan)` at :760): every `:NNN` of upgrade.py in this header is the line at the head of this commit (the cites below :757 did not
# move for FX3b; config run 55 moved every older cite past :758 by two, each checked by script against the old line's text; the generator's rows carry the same lines; ids 242 and 243 are the two FX3b ids).
# Config run 56 (F-20261215-shge, mutations/4e1-shge.md) added 16 lines to `_plan_blocks` (3 in its docstring at :515-:518, 13 in its rows at :529-:545): every cite of upgrade.py past :515 in this
# header moved by script, by 3 up to :528 and by 16 after it, each checked against the old line's text; the printed rows of the generator (ch/c53-g1a-gen-fx3.out) keep the lines of the parent
# 2a19f308 and are not regenerated. The printed members of DRA-1 and
# their asserting tests are in the output (r100 argument rows): `", "` :94 test_exact_types_opts, `", "` :906 test_apply_write_failure_lists_two_written_paths, `"schema"` :176/:179 and
# `"framework_version"` :238 test_config_refused_tag_classes, test_config_refused_invalid, test_config_framework_version_empty, the role names of :382-387 and FILE_KEYS :373 (the roles
# `claude-block`, `gitignore-block`, `hook` and the three-role joiner `", "` of :394 have NO asserting test: reported to the controller as a proposed task, not planted here).
M = {
    # Round-3 fix FX3b (config run 53, F-20261215-pa5t): 4e1u-242 is the restored arm of the config row of render_plan (:764), not a guard (it picks the old text
    # of a diff: no refusal, permission or safety check); 4e1u-243 is the new exact-type refusal of render_plan's `plan` (the guard statement; its message is the one of 4e1u-006).
    # Round-3 fix FX3a (config run 53, F-20261215-952c): the FAIL-id rule over the calls finds `run_check(name, ...)` in `_checks`: its `name` makes the ids `<name>.input` and
    # `<name>.empty` of a check that cannot run. Both names are guard constants that are FAIL-line ids (:100), so both ids are in GUARD; one id per string token (lint rule 70).
}
KILL = {
}
GUARD = (
)
# dropped: 4e1u-001: unproven at R-PB cut-over
# dropped: 4e1u-002: unproven at R-PB cut-over
# dropped: 4e1u-003: unproven at R-PB cut-over
# dropped: 4e1u-004: unproven at R-PB cut-over
# dropped: 4e1u-005: unproven at R-PB cut-over
# dropped: 4e1u-006: unproven at R-PB cut-over
# dropped: 4e1u-007: unproven at R-PB cut-over
# dropped: 4e1u-008: unproven at R-PB cut-over
# dropped: 4e1u-009: unproven at R-PB cut-over
# dropped: 4e1u-010: unproven at R-PB cut-over
# dropped: 4e1u-011: unproven at R-PB cut-over
# dropped: 4e1u-012: unproven at R-PB cut-over
# dropped: 4e1u-013: unproven at R-PB cut-over
# dropped: 4e1u-014: unproven at R-PB cut-over
# dropped: 4e1u-015: unproven at R-PB cut-over
# dropped: 4e1u-016: unproven at R-PB cut-over
# dropped: 4e1u-017: unproven at R-PB cut-over
# dropped: 4e1u-018: unproven at R-PB cut-over
# dropped: 4e1u-019: unproven at R-PB cut-over
# dropped: 4e1u-020: unproven at R-PB cut-over
# dropped: 4e1u-021: unproven at R-PB cut-over
# dropped: 4e1u-022: unproven at R-PB cut-over
# dropped: 4e1u-023: unproven at R-PB cut-over
# dropped: 4e1u-024: unproven at R-PB cut-over
# dropped: 4e1u-025: unproven at R-PB cut-over
# dropped: 4e1u-026: unproven at R-PB cut-over
# dropped: 4e1u-027: unproven at R-PB cut-over
# dropped: 4e1u-028: unproven at R-PB cut-over
# dropped: 4e1u-029: unproven at R-PB cut-over
# dropped: 4e1u-030: unproven at R-PB cut-over
# dropped: 4e1u-031: unproven at R-PB cut-over
# dropped: 4e1u-032: unproven at R-PB cut-over
# dropped: 4e1u-033: unproven at R-PB cut-over
# dropped: 4e1u-034: unproven at R-PB cut-over
# dropped: 4e1u-035: unproven at R-PB cut-over
# dropped: 4e1u-036: unproven at R-PB cut-over
# dropped: 4e1u-037: unproven at R-PB cut-over
# dropped: 4e1u-038: unproven at R-PB cut-over
# dropped: 4e1u-039: unproven at R-PB cut-over
# dropped: 4e1u-040: unproven at R-PB cut-over
# dropped: 4e1u-041: unproven at R-PB cut-over
# dropped: 4e1u-042: unproven at R-PB cut-over
# dropped: 4e1u-043: unproven at R-PB cut-over
# dropped: 4e1u-044: unproven at R-PB cut-over
# dropped: 4e1u-045: unproven at R-PB cut-over
# dropped: 4e1u-046: unproven at R-PB cut-over
# dropped: 4e1u-047: unproven at R-PB cut-over
# dropped: 4e1u-048: unproven at R-PB cut-over
# dropped: 4e1u-049: unproven at R-PB cut-over
# dropped: 4e1u-050: unproven at R-PB cut-over
# dropped: 4e1u-051: unproven at R-PB cut-over
# dropped: 4e1u-052: unproven at R-PB cut-over
# dropped: 4e1u-053: unproven at R-PB cut-over
# dropped: 4e1u-054: unproven at R-PB cut-over
# dropped: 4e1u-055: unproven at R-PB cut-over
# dropped: 4e1u-056: unproven at R-PB cut-over
# dropped: 4e1u-057: unproven at R-PB cut-over
# dropped: 4e1u-058: unproven at R-PB cut-over
# dropped: 4e1u-059: unproven at R-PB cut-over
# dropped: 4e1u-060: unproven at R-PB cut-over
# dropped: 4e1u-061: unproven at R-PB cut-over
# dropped: 4e1u-062: unproven at R-PB cut-over
# dropped: 4e1u-063: unproven at R-PB cut-over
# dropped: 4e1u-064: unproven at R-PB cut-over
# dropped: 4e1u-065: unproven at R-PB cut-over
# dropped: 4e1u-066: unproven at R-PB cut-over
# dropped: 4e1u-069: unproven at R-PB cut-over
# dropped: 4e1u-070: unproven at R-PB cut-over
# dropped: 4e1u-071: unproven at R-PB cut-over
# dropped: 4e1u-072: unproven at R-PB cut-over
# dropped: 4e1u-073: unproven at R-PB cut-over
# dropped: 4e1u-074: unproven at R-PB cut-over
# dropped: 4e1u-075: unproven at R-PB cut-over
# dropped: 4e1u-076: unproven at R-PB cut-over
# dropped: 4e1u-077: unproven at R-PB cut-over
# dropped: 4e1u-078: unproven at R-PB cut-over
# dropped: 4e1u-079: unproven at R-PB cut-over
# dropped: 4e1u-080: unproven at R-PB cut-over
# dropped: 4e1u-081: unproven at R-PB cut-over
# dropped: 4e1u-082: unproven at R-PB cut-over
# dropped: 4e1u-083: unproven at R-PB cut-over
# dropped: 4e1u-084: unproven at R-PB cut-over
# dropped: 4e1u-085: unproven at R-PB cut-over
# dropped: 4e1u-086: unproven at R-PB cut-over
# dropped: 4e1u-087: unproven at R-PB cut-over
# dropped: 4e1u-088: unproven at R-PB cut-over
# dropped: 4e1u-089: unproven at R-PB cut-over
# dropped: 4e1u-090: unproven at R-PB cut-over
# dropped: 4e1u-091: unproven at R-PB cut-over
# dropped: 4e1u-092: unproven at R-PB cut-over
# dropped: 4e1u-093: unproven at R-PB cut-over
# dropped: 4e1u-094: unproven at R-PB cut-over
# dropped: 4e1u-095: unproven at R-PB cut-over
# dropped: 4e1u-096: unproven at R-PB cut-over
# dropped: 4e1u-097: unproven at R-PB cut-over
# dropped: 4e1u-098: unproven at R-PB cut-over
# dropped: 4e1u-099: unproven at R-PB cut-over
# dropped: 4e1u-100: unproven at R-PB cut-over
# dropped: 4e1u-101: unproven at R-PB cut-over
# dropped: 4e1u-102: unproven at R-PB cut-over
# dropped: 4e1u-103: unproven at R-PB cut-over
# dropped: 4e1u-104: unproven at R-PB cut-over
# dropped: 4e1u-105: unproven at R-PB cut-over
# dropped: 4e1u-106: unproven at R-PB cut-over
# dropped: 4e1u-107: unproven at R-PB cut-over
# dropped: 4e1u-108: unproven at R-PB cut-over
# dropped: 4e1u-109: unproven at R-PB cut-over
# dropped: 4e1u-110: unproven at R-PB cut-over
# dropped: 4e1u-111: unproven at R-PB cut-over
# dropped: 4e1u-112: unproven at R-PB cut-over
# dropped: 4e1u-113: unproven at R-PB cut-over
# dropped: 4e1u-114: unproven at R-PB cut-over
# dropped: 4e1u-115: unproven at R-PB cut-over
# dropped: 4e1u-116: unproven at R-PB cut-over
# dropped: 4e1u-117: unproven at R-PB cut-over
# dropped: 4e1u-118: unproven at R-PB cut-over
# dropped: 4e1u-119: unproven at R-PB cut-over
# dropped: 4e1u-120: unproven at R-PB cut-over
# dropped: 4e1u-121: unproven at R-PB cut-over
# dropped: 4e1u-122: unproven at R-PB cut-over
# dropped: 4e1u-124: unproven at R-PB cut-over
# dropped: 4e1u-125: unproven at R-PB cut-over
# dropped: 4e1u-126: unproven at R-PB cut-over
# dropped: 4e1u-127: unproven at R-PB cut-over
# dropped: 4e1u-128: unproven at R-PB cut-over
# dropped: 4e1u-129: unproven at R-PB cut-over
# dropped: 4e1u-130: unproven at R-PB cut-over
# dropped: 4e1u-131: unproven at R-PB cut-over
# dropped: 4e1u-132: unproven at R-PB cut-over
# dropped: 4e1u-133: unproven at R-PB cut-over
# dropped: 4e1u-134: unproven at R-PB cut-over
# dropped: 4e1u-135: unproven at R-PB cut-over
# dropped: 4e1u-136: unproven at R-PB cut-over
# dropped: 4e1u-137: unproven at R-PB cut-over
# dropped: 4e1u-138: unproven at R-PB cut-over
# dropped: 4e1u-139: unproven at R-PB cut-over
# dropped: 4e1u-140: unproven at R-PB cut-over
# dropped: 4e1u-141: unproven at R-PB cut-over
# dropped: 4e1u-142: unproven at R-PB cut-over
# dropped: 4e1u-143: unproven at R-PB cut-over
# dropped: 4e1u-144: unproven at R-PB cut-over
# dropped: 4e1u-146: unproven at R-PB cut-over
# dropped: 4e1u-147: unproven at R-PB cut-over
# dropped: 4e1u-148: unproven at R-PB cut-over
# dropped: 4e1u-149: unproven at R-PB cut-over
# dropped: 4e1u-150: unproven at R-PB cut-over
# dropped: 4e1u-151: unproven at R-PB cut-over
# dropped: 4e1u-152: unproven at R-PB cut-over
# dropped: 4e1u-153: unproven at R-PB cut-over
# dropped: 4e1u-154: unproven at R-PB cut-over
# dropped: 4e1u-155: unproven at R-PB cut-over
# dropped: 4e1u-156: unproven at R-PB cut-over
# dropped: 4e1u-157: unproven at R-PB cut-over
# dropped: 4e1u-158: unproven at R-PB cut-over
# dropped: 4e1u-159: unproven at R-PB cut-over
# dropped: 4e1u-160: unproven at R-PB cut-over
# dropped: 4e1u-161: unproven at R-PB cut-over
# dropped: 4e1u-162: unproven at R-PB cut-over
# dropped: 4e1u-163: unproven at R-PB cut-over
# dropped: 4e1u-164: unproven at R-PB cut-over
# dropped: 4e1u-165: unproven at R-PB cut-over
# dropped: 4e1u-166: unproven at R-PB cut-over
# dropped: 4e1u-167: unproven at R-PB cut-over
# dropped: 4e1u-168: unproven at R-PB cut-over
# dropped: 4e1u-169: unproven at R-PB cut-over
# dropped: 4e1u-170: unproven at R-PB cut-over
# dropped: 4e1u-171: unproven at R-PB cut-over
# dropped: 4e1u-172: unproven at R-PB cut-over
# dropped: 4e1u-173: unproven at R-PB cut-over
# dropped: 4e1u-174: unproven at R-PB cut-over
# dropped: 4e1u-175: unproven at R-PB cut-over
# dropped: 4e1u-176: unproven at R-PB cut-over
# dropped: 4e1u-177: unproven at R-PB cut-over
# dropped: 4e1u-178: unproven at R-PB cut-over
# dropped: 4e1u-179: unproven at R-PB cut-over
# dropped: 4e1u-180: unproven at R-PB cut-over
# dropped: 4e1u-181: unproven at R-PB cut-over
# dropped: 4e1u-182: unproven at R-PB cut-over
# dropped: 4e1u-183: unproven at R-PB cut-over
# dropped: 4e1u-184: unproven at R-PB cut-over
# dropped: 4e1u-185: unproven at R-PB cut-over
# dropped: 4e1u-186: unproven at R-PB cut-over
# dropped: 4e1u-187: unproven at R-PB cut-over
# dropped: 4e1u-188: unproven at R-PB cut-over
# dropped: 4e1u-189: unproven at R-PB cut-over
# dropped: 4e1u-190: unproven at R-PB cut-over
# dropped: 4e1u-191: unproven at R-PB cut-over
# dropped: 4e1u-192: unproven at R-PB cut-over
# dropped: 4e1u-193: unproven at R-PB cut-over
# dropped: 4e1u-194: unproven at R-PB cut-over
# dropped: 4e1u-195: unproven at R-PB cut-over
# dropped: 4e1u-196: unproven at R-PB cut-over
# dropped: 4e1u-197: unproven at R-PB cut-over
# dropped: 4e1u-198: unproven at R-PB cut-over
# dropped: 4e1u-199: unproven at R-PB cut-over
# dropped: 4e1u-200: unproven at R-PB cut-over
# dropped: 4e1u-201: unproven at R-PB cut-over
# dropped: 4e1u-202: unproven at R-PB cut-over
# dropped: 4e1u-203: unproven at R-PB cut-over
# dropped: 4e1u-204: unproven at R-PB cut-over
# dropped: 4e1u-205: unproven at R-PB cut-over
# dropped: 4e1u-206: unproven at R-PB cut-over
# dropped: 4e1u-207: unproven at R-PB cut-over
# dropped: 4e1u-208: unproven at R-PB cut-over
# dropped: 4e1u-209: unproven at R-PB cut-over
# dropped: 4e1u-210: unproven at R-PB cut-over
# dropped: 4e1u-211: unproven at R-PB cut-over
# dropped: 4e1u-212: unproven at R-PB cut-over
# dropped: 4e1u-213: unproven at R-PB cut-over
# dropped: 4e1u-214: unproven at R-PB cut-over
# dropped: 4e1u-215: unproven at R-PB cut-over
# dropped: 4e1u-216: unproven at R-PB cut-over
# dropped: 4e1u-217: unproven at R-PB cut-over
# dropped: 4e1u-218: unproven at R-PB cut-over
# dropped: 4e1u-219: unproven at R-PB cut-over
# dropped: 4e1u-220: unproven at R-PB cut-over
# dropped: 4e1u-221: unproven at R-PB cut-over
# dropped: 4e1u-222: unproven at R-PB cut-over
# dropped: 4e1u-223: unproven at R-PB cut-over
# dropped: 4e1u-224: unproven at R-PB cut-over
# dropped: 4e1u-225: unproven at R-PB cut-over
# dropped: 4e1u-226: unproven at R-PB cut-over
# dropped: 4e1u-227: unproven at R-PB cut-over
# dropped: 4e1u-228: unproven at R-PB cut-over
# dropped: 4e1u-229: unproven at R-PB cut-over
# dropped: 4e1u-230: unproven at R-PB cut-over
# dropped: 4e1u-231: unproven at R-PB cut-over
# dropped: 4e1u-232: unproven at R-PB cut-over
# dropped: 4e1u-233: unproven at R-PB cut-over
# dropped: 4e1u-234: unproven at R-PB cut-over
# dropped: 4e1u-235: unproven at R-PB cut-over
# dropped: 4e1u-236: unproven at R-PB cut-over
# dropped: 4e1u-238: unproven at R-PB cut-over
# dropped: 4e1u-239: unproven at R-PB cut-over
# dropped: 4e1u-240: unproven at R-PB cut-over
# dropped: 4e1u-241: unproven at R-PB cut-over
# dropped: 4e1u-242: unproven at R-PB cut-over
# dropped: 4e1u-243: unproven at R-PB cut-over
# dropped: 4e1u-244: unproven at R-PB cut-over
# dropped: 4e1u-245: unproven at R-PB cut-over
