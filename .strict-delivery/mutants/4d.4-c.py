# Mutant table of Task 4d.4 part C2 (planted-bug survivors and the records that close by a table; stream-common :70, :73, :76, :84, :92, :100).
# Owner decision 2026-12-11 (planted-bug and CI rules are being redesigned): the rules stay in force, the table is sized minimally: a new id only
# for a condition no recorded proof and no existing id covers.
# F-20261129-jgqm, the members that sit in gates/tools/doctor.py (the other members closed under 4d.2): the eleven bare-expression conditions
# (record line numbers are those of 20b8c08; the lines are those of 034e709): doctor.py :83 -> 94 (4d4-c-j2), :119 -> 130 (4d4-c-j3), :133 -> 144
# (4d4-c-j4), :329 -> 432 (4d4-c-j7), :344 -> 458 (4d4-c-j8), :443 -> 557 (4d4-c-j9), :479 -> 594 (4d4-c-j10), :556 -> 672 (4d4-c-j11), and the
# ternaries :48 -> 59 (4d4-c-j1), :134 -> 145 (4d4-c-j5), :281 -> 383 (4d4-c-j6). None of the eleven was covered by an id of any table at 034e709
# (checked by line against every id of every table with target gates/tools/doctor.py). One hand-picked id each (negation); the three that
# sit on a symlink refusal (j2, j3, j4) and the one on the framework-directory refusal (j10) are in GUARD.
# F-20261125-fqg3, the round-4 conditions of gates/tools/init.py (table 8 of Task 4d.1, ch/4d1-mutants-8-table.py, outside git, put here under
# the same ids): t8-r1 (`[*dirs, state]`), t8-r2 (file_name key fold), t8-r3 (hook_name key fold); GUARD (a configured path that folds to a
# planned path is a refused conflict). The fourth member, the stale header comment of the scratch table 7 ("5x5w is not built"), is text in a
# file outside git: that table's header was rewritten at e369e6e (ch/4d1-fix-5.md C7) and the phrase is in no file at 034e709.
# F-20261125-ju85 D139 and D140 (argued equivalent in ch/4d3-fix-2.md): see the `# dropped` lines below; probe output: ch/c30-c2-probe-d139-py39.txt and ch/c30-c2-probe-d139-py313.txt (framework .superpowers/sdd directory).
# dropped D139: equivalent: `_common_dir` returns os.path.join(root, text) instead of os.path.abspath(os.path.join(root, text)); root is already os.path.abspath(root) (doctor._lines) and `git rev-parse --git-common-dir` prints `.git` (main repository) or a clean absolute path (linked worktree, submodule); every use of the result (`_locate`'s os.path.relpath, os.open of the base) normalises or accepts the same string; probe ch/c30-c2-probe-d139-py39.txt and -py313.txt: `_common_dir`, `_locate` and doctor.main output equal (180 pairs, 0 different, both interpreters) for the plain repository, a linked worktree, a submodule, core.hooksPath inside and outside the root, a symlinked root and five spellings of each root; a control mutant that is not equivalent differs on 2 of the 6 roots
# dropped D140: equivalent: `_locate` iterates (root, _common_dir(root)) instead of (os.path.abspath(root), _common_dir(root)); its only callers (`_has_header`, `_hook_read`, `_hooks_dir_safe`, `_lines`) get the root os.path.abspath'ed by doctor._lines, so the call is a no-op; same probe files: the same equality for every fixture and spelling
M = {
    # doctor._why: a GateError shows its own text
    "4d4-c-j1": ("gates/tools/doctor.py", '    return str(e) if isinstance(e, GateError) else "%s: %s" % (type(e).__name__, e)', '    return str(e) if not isinstance(e, GateError) else "%s: %s" % (type(e).__name__, e)'),
    # doctor._read_bytes: a symlink component is refused
    # doctor._parents: a symlinked parent is refused
    "4d4-c-j3": ("gates/tools/doctor.py", '        if stat.S_ISLNK(st.st_mode):\n            raise _Unreadable("parent %s is a symlink" % shown)', '        if not stat.S_ISLNK(st.st_mode):\n            raise _Unreadable("parent %s is a symlink" % shown)'),
    # doctor._open_reason: a symlink put in place after the lstat is named as one
    "4d4-c-j5": ("gates/tools/doctor.py", '        return "is a symlink" if last else "parent %s is a symlink" % shown\n    if e.errno', '        return "is a symlink" if not last else "parent %s is a symlink" % shown\n    if e.errno'),
    # doctor._extras: the hooks word of the line
    "4d4-c-j6": ("gates/tools/doctor.py", '"installed" if hooks else "not installed"', '"installed" if not hooks else "not installed"'),
    # doctor._block_line: a schema error of the block
    "4d4-c-j7": ("gates/tools/doctor.py", '    if errs:\n        return _fail(id_, "malformed: %s" % errs[0])', '    if not errs:\n        return _fail(id_, "malformed: %s" % errs[0])'),
    # doctor._registers: a passing register check
    "4d4-c-j8": ("gates/tools/doctor.py", '    if not fails:\n        return _pass("registers")', '    if fails:\n        return _pass("registers")'),  # re-pointed (FR1-c child 1): `res.ok()` became `not fails` (the ids left after skip) in _registers; the same passing-register condition inverted
    # doctor._protection: a missing protection setting
    # doctor._lines: the root inside the framework directory is refused
    "4d4-c-j10": ("gates/tools/doctor.py", '        if _inside_framework(root):\n            lines.append(_fail("input", NOT_FW % root))', '        if not _inside_framework(root):\n            lines.append(_fail("input", NOT_FW % root))'),
    # doctor._lines: the indexes rendered, so generated-tracked is checked
    # init.py, round-4 conditions of Task 4d.1 (table 8, ids kept)
    "t8-r2": ("gates/tools/init.py", 'dir_name, file_name = {}, {_fold(f): f for f in files}', 'dir_name, file_name = {}, {f: f for f in files}'),
}
KILL = {
    "4d4-c-j1": ("tests.test_doctor_survivors",),
    "4d4-c-j3": ("tests.test_doctor",),
    "4d4-c-j5": ("tests.test_doctor",),
    "4d4-c-j6": ("tests.test_doctor",),
    "4d4-c-j7": ("tests.test_doctor",),
    "4d4-c-j8": ("tests.test_doctor",),
    "4d4-c-j10": ("tests.test_doctor",),
    "t8-r2": ("tests.test_init_reviews",),
}
GUARD = ('4d4-c-j3', '4d4-c-j10', 't8-r2')
# dropped: proven e8a238e6d1f77c9cab9f29ae95f19e9bb41b6931 tests=tests.test_doctor.TestArgv.test_doctor_streams_exit_codes_text_form
# dropped: proven e8a238e6d1f77c9cab9f29ae95f19e9bb41b6931 tests=tests.test_doctor.TestArgv.test_doctor_root_forms_equal_abbrev_json,tests.test_doctor.TestArgv.test_doctor_root_odd_names,tests.test_doctor.TestArgv.test_doctor_streams_exit_codes_text_form,tests.test_doctor.TestContext.test_a2wx_context_file_is_opened_once,tests.test_doctor.TestContext.test_a2wx_context_swapped_after_the_read_judges_the_bytes_read,tests.test_doctor.TestContext.test_cx1_context_missing,tests.test_doctor.TestContext.test_cx2_context_file_states,tests.test_doctor.TestContext.test_cx2_context_invalid
# dropped: proven e8a238e6d1f77c9cab9f29ae95f19e9bb41b6931 tests=tests.test_doctor.TestSwapAfterCheck.test_final_component_swapped_to_a_symlink_refused,tests.test_doctor.TestSwapAfterCheck.test_parent_swapped_to_a_symlink_refused
# dropped: proven e8a238e6d1f77c9cab9f29ae95f19e9bb41b6931 tests=tests.test_doctor_registers.TestProtection.test_doctor_protection_all_set_forms_read_only,tests.test_doctor_registers.TestProtection.test_doctor_protection_branch_and_single_read,tests.test_doctor_registers.TestProtection.test_doctor_protection_matrix,tests.test_doctor_registers.TestProtection.test_doctor_writes_nothing,tests.test_doctor_registers.TestProtection.test_github_remote_unprotected_fails,tests.test_doctor_registers.TestRowsLate.test_doctor_protection_branch_passed_verbatim
# dropped: proven e8a238e6d1f77c9cab9f29ae95f19e9bb41b6931 tests=tests.test_init_reviews.TestPairMatrix.test_pair_matrix,tests.test_init_reviews.TestPartBFindings.test_u1_index_and_receipts_pairs,tests.test_init_reviews.TestReview2.test_ctx_equals_state_parent,tests.test_init_reviews.TestReview2.test_ctx_inside_configured_state_parent,tests.test_init_reviews.TestReview2.test_ctx_inside_state_parent,tests.test_init_reviews.TestReview3.test_configured_state_parent_folds_to_ctx,tests.test_init_reviews.TestReview3.test_ctx_folds_to_state_parent
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_init_reviews.TestReview3.test_ctx_folds_below_hook_in_upper_case_git_dir
