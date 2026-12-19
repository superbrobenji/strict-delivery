# Task 3b.2 whole-task mutant table (CI3 format), consolidated by the hooks stream controller 10 (script of controller 9,
# ch/hk9-cons.py, with gitinfo.py and githooks.py mapped) at block/bash-main 2bb298e from the earlier par_mutants tables
# of rounds 1-4 (ch/hk2-3b2-tb, hk3-3b2-fb, hk3-3b2-fp, hk4-3b2-all, hk4-3b2-fix2, hk4-3b2-fix3, hk4-3b2-x,
# hk5-3b2-batch1, hk5-3b2-fix3a, hk5-3b2-fix3b, hk6-3b2-fix3c, hk6-3b2-fix3d, hk6-round3, hk7-3b2-fix4). Kept: the old
# text occurs exactly once at that head and differs from the new text; an id equal (path, old, new) to an earlier one
# or to an id of 3b.2-fix4.py, 3b.2-fix4d.py, 3b.2-fix5.py or 3b.2-r41.py is dropped (listed below); an id whose text
# is gone is listed below. KILL: the path's own test module (bashpolicy: tests.test_bashpolicy, pre_bash: tests.test_hook_bash
# and the split modules tests.test_hook_bash_actors and tests.test_hook_bash_rules that hold a recorded killing test of the id,
# read in .strict-delivery/mutant-proofs/3b.2.py when the Task 3b.3 batch split tests/test_hook_bash.py by class; the base
# module stays in every such KILL because the recorded tests of the proof keep the module name tests.test_hook_bash and
# ci_proofs refuses a proof whose test is in no KILL module; gitinfo: tests.test_gitinfo, githooks: tests.test_githooks),
# except hk5-fix3a.G3 and hk5-fix3a.Y1 (fix round 7b, R6c-3: only hook tests kill them) and, by the re-run of
# the CI survivors on the importing modules (R6c-2, par_mutants at 086faa2): hk3-fb.E2, hk6-fix3d.MD2..MD9 and hk6-fix3d.MD37..MD39
# (tests.test_bashpolicy; MD37..MD39 survive on tests.test_hook_entry), hk3-fp.FP18 and hk4-fix3.P16 (hook tests); a CI
# SURVIVED id is re-run on the importing modules before it is argued (stream-common line 16).
# Task 3b.2-F narrowing, part 2b (F-20261129-48td, F-20261210-9fj2): hk3-fb.C1 is killed by tests.test_bashpolicy
# UnstagedNonUtf8Test.test_a_second_failure_of_the_bytes_read_gives_the_first_error and hk5-fix3a.F14 by tests.test_bashpolicy
# P2bKillingTest.test_the_c_line_is_added_once_when_the_call_already_holds_it (added to its KILL); hk5-fix3a.F20 is dropped
# as an equivalent (below).
# hk5-fix3a.F14's KILL is trimmed to tests.test_bashpolicy (hooks controller 24): that module holds its killing test, and a
# par_mutants run at 1487d52 with --modules tests.test_bashpolicy gave KILLED on both interpreters (P2bKillingTest, 4 cells).
# dropped hk5-fix3a.F20 equivalent: expansion_c_option skips a `!` alias value, but for a value that starts with `!` the first word of shellscan.scan(value).words starts with `!`, never `-`, so the loop body never runs and the skip changes nothing; probe over every value `!` + up to 5 characters of a 22-character alphabet (5399043 values) and `!` + up to 4 characters of a 30-character alphabet (837931 values, with NUL, no-break space, BOM, CR, U+2028, VT, FF, e-acute): 0 differ, on 3.9.6 and 3.13.18
# dropped hk4-fix3.P12: dead code: its line was in write_option_in_text, _simple_commands or _segment_writes, removed under stream-common line 77 (no production caller since ebbf297)
# dropped hk4-fix3.P13: dead code: its line was in write_option_in_text, _simple_commands or _segment_writes, removed under stream-common line 77 (no production caller since ebbf297)
# dropped hk4-fix3.P14: dead code: its line was in write_option_in_text, _simple_commands or _segment_writes, removed under stream-common line 77 (no production caller since ebbf297)
# dropped hk4-fix3.P15: dead code: its line was in write_option_in_text, _simple_commands or _segment_writes, removed under stream-common line 77 (no production caller since ebbf297)
# dropped hk6-fix3d.MD24: dead code: its line was in write_option_in_text, _simple_commands or _segment_writes, removed under stream-common line 77 (no production caller since ebbf297)
# dropped hk6-fix3d.MD25: dead code: its line was in write_option_in_text, _simple_commands or _segment_writes, removed under stream-common line 77 (no production caller since ebbf297)
# dropped hk6-fix3d.MD26: dead code: its line was in write_option_in_text, _simple_commands or _segment_writes, removed under stream-common line 77 (no production caller since ebbf297)
# dropped hk4-fix3.E1 equivalent: the filtered line of pre_bash.py is reached only when other_program is false, and other_program is true exactly when call.lines holds a `FAIL hook.bash.not-git` line, so the filter never drops a line and no input tells it from list(call.lines); source table ch/hk4-3b2-fix3-mutants.py:7-12 (docstring) and :74 (the entry, "expected SURVIVES")
# dropped hk5-fix3b.MB19: V2-65 cut 1 (message text: bashpolicy.py:748 only picks the reason words printed in the RULE-A compound line, the refusal is decided by the lines above it); one id is kept for the line, hk5-fix3b.MB18 (F-20261205-4vhh); the kept id is no longer in GUARD
# dropped M4-12 (3b.2-fix4.py): V2-65 cut 1, the same line as hk5-fix3b.MB19 and hk5-fix3b.MB18 (F-20261205-4vhh)
# dropped hk4-all.XB: V2-65 cut 1 (message text: bashpolicy.py:846 removes the repeated lines of the unstaged-path refusal, the refusal is decided by `if paths:` and `_unstaged_paths`); one id is kept for the line, hk2-tb.D1; the kept id is no longer in GUARD (F-20261205-4vhh)
# dropped hk5-fix3a.F15: dup-mutation: byte-identical to 3b.2-fix4.py M4-6 with the same KILL (since fix round 7b)
# dropped hk4-all.X9 equivalent: the same line as hk4-fix3.E1 (old text without its indentation), same reason; source tables ch/hk4-3b2-x-mutants.py:20 (the entry) and ch/hk4-3b2-fix3-mutants.py:7-12 (docstring naming X9 an EQUIVALENT mutant)
# No id mutates a line inside a test module (line 74).
# dropped hk4-all.A1 duplicate of hk3-fb.A1
# dropped hk4-all.A3 duplicate of hk3-fb.A3
# dropped hk4-all.A6 duplicate of hk3-fb.A6
# dropped hk4-all.A7 duplicate of hk3-fb.A7
# dropped hk4-all.A8 duplicate of hk3-fb.A8
# dropped hk4-all.A9 duplicate of hk3-fb.A9
# dropped hk4-all.B1 duplicate of hk3-fb.B1
# dropped hk4-all.B2 duplicate of hk3-fb.B2
# dropped hk4-all.B3 duplicate of hk3-fb.B3
# dropped hk4-all.C1 duplicate of hk3-fb.C1
# dropped hk4-all.C2 duplicate of hk3-fb.C2
# dropped hk4-all.C3 duplicate of hk3-fb.C3
# dropped hk4-all.C4 duplicate of hk3-fb.C4
# re-pointed hk3-fb.C3 and hk3-fb.C4 (part 2c, F-20261129-usi6): the non-UTF-8 fallback now reads `gitinfo._unstaged_raw` (git status); C3 drops its `--ignore-submodules=none` (killed by test_githooks U19), C4 its `-z`
# dropped hk4-all.C5 duplicate of hk3-fb.C5
# dropped hk4-all.D1 duplicate of hk3-fb.D1
# dropped hk4-all.D2 duplicate of hk3-fb.D2
# dropped hk4-all.D3 duplicate of hk3-fb.D3
# dropped hk4-all.D4 duplicate of hk3-fb.D4
# dropped hk4-all.D5 duplicate of hk3-fb.D5
# dropped hk4-all.D6 duplicate of hk3-fb.D6
# dropped hk4-all.E1 duplicate of hk3-fb.E1
# dropped hk4-all.E2 duplicate of hk3-fb.E2
# dropped hk4-all.E3 duplicate of hk3-fb.E3
# dropped hk4-all.FP1 duplicate of hk3-fp.FP1
# dropped hk4-all.FP2 duplicate of hk3-fp.FP2
# dropped hk4-all.FP13 duplicate of hk3-fp.FP13
# dropped hk4-all.FP14 duplicate of hk3-fp.FP14
# dropped hk4-all.FP15 duplicate of hk3-fp.FP15
# dropped hk4-all.FP16 duplicate of hk3-fp.FP16
# dropped hk4-all.FP17 duplicate of hk3-fp.FP17
# dropped hk4-all.FP18 duplicate of hk3-fp.FP18
# dropped hk4-fix2.H1 duplicate of hk4-all.H1
# dropped hk4-fix2.H2 duplicate of hk4-all.H2
# dropped hk4-fix2.H3 duplicate of hk4-all.H3
# dropped hk4-fix2.H4 duplicate of hk4-all.H4
# dropped hk4-fix2.H5 duplicate of hk4-all.H5
# dropped hk4-fix2.H6 duplicate of hk4-all.H6
# dropped hk4-fix2.H7 duplicate of hk4-all.H7
# dropped hk4-fix2.H8 duplicate of hk4-all.H8
# dropped hk4-fix2.H9 duplicate of hk4-all.H9
# dropped hk4-fix2.H10 duplicate of hk4-all.H10
# dropped hk4-fix2.N1 duplicate of hk4-all.N1
# dropped hk4-fix2.N2 duplicate of hk4-all.N2
# dropped hk4-fix2.N5 duplicate of hk4-all.N5
# dropped hk4-x.X1 duplicate of hk4-all.X1
# dropped hk4-x.X2 duplicate of hk4-all.X2
# dropped hk4-x.X3 duplicate of hk4-all.X3
# dropped hk4-x.X4 duplicate of hk4-all.X4
# dropped hk4-x.X5 duplicate of hk4-all.X5
# dropped hk4-x.X6 duplicate of hk4-all.X6
# dropped hk4-x.X7 duplicate of hk4-all.X7
# dropped hk4-x.X9 duplicate of hk4-all.X9
# dropped hk4-x.X10 duplicate of hk4-all.X10
# dropped hk5-batch1.X3 duplicate of hk4-all.X3
# dropped hk5-batch1.X4 duplicate of hk4-all.X4
# dropped hk5-batch1.X5 duplicate of hk4-all.X5
# dropped hk5-batch1.X10 duplicate of hk4-all.X10
# dropped hk5-batch1.R25 duplicate of hk4-all.R25
# dropped hk5-batch1.XA duplicate of hk4-all.XA
# dropped hk5-batch1.P1 duplicate of hk4-fix3.P1
# dropped hk5-batch1.P2 duplicate of hk4-fix3.P2
# dropped hk5-batch1.P3 duplicate of hk4-fix3.P3
# dropped hk5-batch1.P4 duplicate of hk4-fix3.P4
# dropped hk5-batch1.P5 duplicate of hk4-fix3.P5
# dropped hk5-batch1.P6 duplicate of hk4-fix3.P6
# dropped hk5-batch1.P7 duplicate of hk4-fix3.P7
# dropped hk5-batch1.P8 duplicate of hk4-fix3.P8
# dropped hk5-batch1.P10 duplicate of hk4-fix3.P10
# dropped hk5-batch1.P12 duplicate of hk4-fix3.P12
# dropped hk5-batch1.P13 duplicate of hk4-fix3.P13
# dropped hk5-batch1.P14 duplicate of hk4-fix3.P14
# dropped hk5-batch1.P15 duplicate of hk4-fix3.P15
# dropped hk5-batch1.P16 duplicate of hk4-fix3.P16
# dropped hk5-batch1.P17 duplicate of hk4-fix3.P17
# dropped hk5-batch1.P18 duplicate of hk4-fix3.P18
# dropped hk5-batch1.P19 duplicate of hk4-fix3.P19
# dropped hk5-batch1.P20 duplicate of hk4-fix3.P20
# dropped hk5-batch1.P23 duplicate of hk4-fix3.P23
# dropped hk5-batch1.Q1 duplicate of hk4-fix3.Q1 (hk4-fix3.Q1 is dropped below: V2-65 trim)
# dropped hk5-batch1.Q2 duplicate of hk4-fix3.Q2 (hk4-fix3.Q2 is dropped below: V2-65 trim)
# dropped hk5-batch1.Q3 duplicate of hk4-fix3.Q3 (hk4-fix3.Q3 is dropped below: V2-65 trim)
# dropped hk5-batch1.Q4 duplicate of hk4-fix3.Q4 (hk4-fix3.Q4 is dropped below: V2-65 trim)
# dropped hk5-batch1.Q5 duplicate of hk4-fix3.Q5 (hk4-fix3.Q5 is dropped below: V2-65 trim)
# dropped hk5-batch1.E1 duplicate of hk4-fix3.E1
# dropped hk6-round3.F2 duplicate of hk5-fix3a.F2
# dropped hk6-round3.F4 duplicate of hk5-fix3a.F4
# dropped hk6-round3.F8 duplicate of hk5-fix3a.F8
# dropped hk6-round3.F9 duplicate of hk5-fix3a.F9
# dropped hk6-round3.F10 duplicate of hk5-fix3a.F10
# dropped hk6-round3.F11 duplicate of hk5-fix3a.F11
# dropped hk6-round3.F12 duplicate of hk5-fix3a.F12
# dropped hk6-round3.F13 duplicate of hk5-fix3a.F13
# dropped hk6-round3.F14 duplicate of hk5-fix3a.F14
# dropped hk6-round3.F15 duplicate of hk5-fix3a.F15
# dropped hk6-round3.F16 duplicate of hk5-fix3a.F16
# dropped hk6-round3.F17 duplicate of hk5-fix3a.F17
# dropped hk6-round3.F18 duplicate of hk5-fix3a.F18
# dropped hk6-round3.F19 duplicate of hk5-fix3a.F19
# dropped hk6-round3.F20 duplicate of hk5-fix3a.F20
# dropped hk6-round3.G1 duplicate of hk5-fix3a.G1
# dropped hk6-round3.G2 duplicate of hk5-fix3a.G2
# dropped hk6-round3.G3 duplicate of hk5-fix3a.G3
# dropped hk6-round3.Y1 duplicate of hk5-fix3a.Y1
# dropped hk6-round3.MB1 duplicate of hk5-fix3b.MB1
# dropped hk6-round3.MB2 duplicate of hk5-fix3b.MB2
# dropped hk6-round3.MB5 duplicate of hk5-fix3b.MB5
# dropped hk6-round3.MB6 duplicate of hk5-fix3b.MB6
# dropped hk6-round3.MB7 duplicate of hk5-fix3b.MB7
# dropped hk6-round3.MB8 duplicate of hk5-fix3b.MB8
# dropped hk6-round3.MB9 duplicate of hk5-fix3b.MB9
# dropped hk6-round3.MB10 duplicate of hk5-fix3b.MB10
# dropped hk6-round3.MB11 duplicate of hk5-fix3b.MB11
# dropped hk6-round3.MB12 duplicate of hk5-fix3b.MB12
# dropped hk6-round3.MB13 duplicate of hk5-fix3b.MB13
# dropped hk6-round3.MB14 duplicate of hk5-fix3b.MB14
# dropped hk6-round3.MB15 duplicate of hk5-fix3b.MB15
# dropped hk6-round3.MB16 duplicate of hk5-fix3b.MB16
# dropped hk6-round3.MB17 duplicate of hk5-fix3b.MB17
# dropped hk6-round3.MB18 duplicate of hk5-fix3b.MB18
# dropped hk6-round3.MB19 duplicate of hk5-fix3b.MB19
# dropped hk6-round3.MB20 duplicate of hk5-fix3b.MB20
# dropped hk6-round3.MB21 duplicate of hk5-fix3b.MB21 (hk5-fix3b.MB21 is dropped below: V2-65 trim)
# dropped hk6-round3.MB22 duplicate of hk5-fix3b.MB22
# dropped hk6-round3.MB23 duplicate of hk5-fix3b.MB23
# dropped hk6-round3.MB24 duplicate of hk5-fix3b.MB24 (hk5-fix3b.MB24 is dropped below: V2-65 trim)
# dropped hk6-round3.MB25 duplicate of hk5-fix3b.MB25
# dropped hk6-round3.MB26 duplicate of hk5-fix3b.MB26
# dropped hk6-round3.MB27 duplicate of hk5-fix3b.MB27 (hk5-fix3b.MB27 is dropped below: V2-65 trim)
# dropped hk6-round3.MD1 duplicate of hk6-fix3d.MD1
# dropped hk6-round3.MD2 duplicate of hk6-fix3d.MD2
# dropped hk6-round3.MD3 duplicate of hk6-fix3d.MD3
# dropped hk6-round3.MD4 duplicate of hk6-fix3d.MD4
# dropped hk6-round3.MD5 duplicate of hk6-fix3d.MD5
# dropped hk6-round3.MD6 duplicate of hk6-fix3d.MD6
# dropped hk6-round3.MD7 duplicate of hk6-fix3d.MD7
# dropped hk6-round3.MD8 duplicate of hk6-fix3d.MD8
# dropped hk6-round3.MD9 duplicate of hk6-fix3d.MD9
# dropped hk6-round3.MD10 duplicate of hk6-fix3d.MD10
# dropped hk6-round3.MD11 duplicate of hk6-fix3d.MD11
# dropped hk6-round3.MD12 duplicate of hk6-fix3d.MD12
# dropped hk6-round3.MD13 duplicate of hk6-fix3d.MD13
# dropped hk6-round3.MD14 duplicate of hk6-fix3d.MD14
# dropped hk6-round3.MD15 duplicate of hk6-fix3d.MD15
# dropped hk6-round3.MD16 duplicate of hk6-fix3d.MD16
# dropped hk6-round3.MD17 duplicate of hk6-fix3d.MD17
# dropped hk6-round3.MD18 duplicate of hk6-fix3d.MD18
# dropped hk6-round3.MD19 duplicate of hk6-fix3d.MD19
# dropped hk6-round3.MD20 duplicate of hk6-fix3d.MD20
# dropped hk6-round3.MD21 duplicate of hk6-fix3d.MD21
# dropped hk6-round3.MD22 duplicate of hk6-fix3d.MD22
# dropped hk6-round3.MD23 duplicate of hk6-fix3d.MD23
# dropped hk6-round3.MD24 duplicate of hk6-fix3d.MD24
# dropped hk6-round3.MD25 duplicate of hk6-fix3d.MD25
# dropped hk6-round3.MD26 duplicate of hk6-fix3d.MD26
# dropped hk6-round3.MD27 duplicate of hk6-fix3d.MD27
# dropped hk6-round3.MD28 duplicate of hk6-fix3d.MD28
# dropped hk6-round3.MD29 duplicate of hk6-fix3d.MD29
# dropped hk6-round3.MD30 duplicate of hk6-fix3d.MD30
# dropped hk6-round3.MD31 duplicate of hk6-fix3d.MD31
# dropped hk6-round3.MD32 duplicate of hk6-fix3d.MD32
# dropped hk6-round3.MD33 duplicate of hk6-fix3d.MD33
# dropped hk6-round3.MD34 duplicate of hk6-fix3d.MD34
# dropped hk6-round3.MD35 duplicate of hk6-fix3d.MD35
# dropped hk6-round3.MD36 duplicate of hk6-fix3d.MD36
# dropped hk6-round3.MD37 duplicate of hk6-fix3d.MD37
# dropped hk6-round3.MD38 duplicate of hk6-fix3d.MD38
# dropped hk6-round3.MD39 duplicate of hk6-fix3d.MD39
# dropped hk7-fix4.M4-1 duplicate of 3b.2-fix4.py:M4-1
# dropped hk7-fix4.M4-2 duplicate of 3b.2-fix4.py:M4-2
# dropped hk7-fix4.M4-3 duplicate of 3b.2-fix4.py:M4-3
# dropped hk7-fix4.M4-4 duplicate of 3b.2-fix4.py:M4-4
# dropped hk7-fix4.M4-5 duplicate of 3b.2-fix4.py:M4-5
# dropped hk7-fix4.M4-6 duplicate of 3b.2-fix4.py:M4-6
# dropped hk7-fix4.M4-8 duplicate of 3b.2-fix4.py:M4-8
# dropped hk7-fix4.M4-9 duplicate of 3b.2-fix4.py:M4-9
# dropped hk7-fix4.M4-10 duplicate of 3b.2-fix4.py:M4-10
# dropped hk7-fix4.M4-11 duplicate of 3b.2-fix4.py:M4-11
# dropped hk7-fix4.M4-12 duplicate of 3b.2-fix4.py:M4-12
# gone (text no longer present) hk2-tb.G3 gates/lib/bashpolicy.py count=0
# gone (text no longer present) hk3-fb.A2 gates/lib/bashpolicy.py count=0
# gone (text no longer present) hk3-fb.A4 gates/lib/bashpolicy.py count=0
# gone (text no longer present) hk3-fb.A5 gates/lib/bashpolicy.py count=0
# gone (text no longer present) hk3-fp.FP3 gates/hooks/pre_bash.py count=0
# gone (text no longer present) hk3-fp.FP4 gates/hooks/pre_bash.py count=0
# gone (text no longer present) hk3-fp.FP5 gates/hooks/pre_bash.py count=0
# gone (text no longer present) hk3-fp.FP6 gates/hooks/pre_bash.py count=0
# gone (text no longer present) hk3-fp.FP7 gates/hooks/pre_bash.py count=0
# gone (text no longer present) hk3-fp.FP8 gates/hooks/pre_bash.py count=0
# gone (text no longer present) hk3-fp.FP9 gates/hooks/pre_bash.py count=0
# gone (text no longer present) hk3-fp.FP10 gates/hooks/pre_bash.py count=0
# gone (text no longer present) hk3-fp.FP11 gates/hooks/pre_bash.py count=0
# gone (text no longer present) hk3-fp.FP12 gates/hooks/pre_bash.py count=0
# gone (text no longer present) hk4-all.A2 gates/lib/bashpolicy.py count=0
# gone (text no longer present) hk4-all.A4 gates/lib/bashpolicy.py count=0
# gone (text no longer present) hk4-all.A5 gates/lib/bashpolicy.py count=0
# gone (text no longer present) hk4-all.FP3 gates/hooks/pre_bash.py count=0
# gone (text no longer present) hk4-all.FP4 gates/hooks/pre_bash.py count=0
# gone (text no longer present) hk4-all.FP5 gates/hooks/pre_bash.py count=0
# gone (text no longer present) hk4-all.FP6 gates/hooks/pre_bash.py count=0
# gone (text no longer present) hk4-all.FP7 gates/hooks/pre_bash.py count=0
# gone (text no longer present) hk4-all.FP8 gates/hooks/pre_bash.py count=0
# gone (text no longer present) hk4-all.FP9 gates/hooks/pre_bash.py count=0
# gone (text no longer present) hk4-all.FP10 gates/hooks/pre_bash.py count=0
# gone (text no longer present) hk4-all.FP11 gates/hooks/pre_bash.py count=0
# gone (text no longer present) hk4-all.FP12 gates/hooks/pre_bash.py count=0
# gone (text no longer present) hk4-all.N3 gates/hooks/pre_bash.py count=0
# gone (text no longer present) hk4-all.N4 gates/hooks/pre_bash.py count=0
# gone (text no longer present) hk4-fix2.N3 gates/hooks/pre_bash.py count=0
# gone (text no longer present) hk4-fix2.N4 gates/hooks/pre_bash.py count=0
# gone (text no longer present) hk4-fix3.P11 gates/hooks/pre_bash.py count=0
# gone (text no longer present) hk4-fix3.P21 gates/hooks/pre_bash.py count=0
# gone (text no longer present) hk4-fix3.P22 gates/hooks/pre_bash.py count=0
# gone (text no longer present) hk5-batch1.P11 gates/hooks/pre_bash.py count=0
# gone (text no longer present) hk5-batch1.P21 gates/hooks/pre_bash.py count=0
# gone (text no longer present) hk5-batch1.P22 gates/hooks/pre_bash.py count=0
# gone (text no longer present) hk5-fix3a.F1 gates/hooks/pre_bash.py count=0
# gone (text no longer present) hk5-fix3a.F3 gates/hooks/pre_bash.py count=0
# gone (text no longer present) hk5-fix3a.F5 gates/hooks/pre_bash.py count=0
# gone (text no longer present) hk5-fix3a.F6 gates/hooks/pre_bash.py count=0
# gone (text no longer present) hk5-fix3a.F7 gates/hooks/pre_bash.py count=0
# gone (text no longer present) hk5-fix3a.FP3 gates/hooks/pre_bash.py count=0
# gone (text no longer present) hk5-fix3b.MB3 gates/lib/bashpolicy.py count=0
# gone (text no longer present) hk5-fix3b.MB4 gates/lib/bashpolicy.py count=0
# gone (text no longer present) hk6-round3.F1 gates/hooks/pre_bash.py count=0
# gone (text no longer present) hk6-round3.F3 gates/hooks/pre_bash.py count=0
# gone (text no longer present) hk6-round3.F5 gates/hooks/pre_bash.py count=0
# gone (text no longer present) hk6-round3.F6 gates/hooks/pre_bash.py count=0
# gone (text no longer present) hk6-round3.F7 gates/hooks/pre_bash.py count=0
# gone (text no longer present) hk6-round3.FP3 gates/hooks/pre_bash.py count=0
# gone (text no longer present) hk6-round3.MB3 gates/lib/bashpolicy.py count=0
# gone (text no longer present) hk6-round3.MB4 gates/lib/bashpolicy.py count=0
# gone (text no longer present) hk7-fix4.M4-7 gates/lib/bashpolicy.py count=0
# re-pointed hk5-fix3a.F17 (hk30-k8mm, F-20261216-k8mm): c_option_in_text's loop over the two views was rewritten (one pass of words per view); the id now drops the second view at the new loop head; re-pointed again (hk31-kfix, F-20261216-s6ch, R8): the state line of that head gained the flag `loose`
M = {'hk5-fix3b.MB10': ('gates/lib/bashpolicy.py','    shellscan._check_str(agent_key, "agent_key")\n    call = git_call', '    call = git_call'), 'hk6-fix3d.MD1': ('gates/tools/githooks.py', '    gitinfo._need_root(root)   # row ET4 (Q-RS4-1 (A)): an exact non-empty str\n', ''), 'hk6-fix3d.MD17': ('gates/lib/bashpolicy.py', '        _check_aliases(self.aliases)\n', ''), 'hk6-fix3d.MD28': ('gates/lib/bashpolicy.py', '    _check_aliases(aliases)   # row ET18 (as ET12)\n', ''), }
# dropped hk4-fix3.P1: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
# dropped hk4-all.N2: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
KILL = {'hk5-fix3b.MB10': ('tests.test_bashpolicy',),'hk6-fix3d.MD1': ('tests.test_githooks',), 'hk6-fix3d.MD17': ('tests.test_bashpolicy',), 'hk6-fix3d.MD28': ('tests.test_bashpolicy',), }
GUARD = (
    'hk5-fix3b.MB10',
    'hk6-fix3d.MD1',
    'hk6-fix3d.MD17',
    'hk6-fix3d.MD28',
)
# V2-65 trim (hk12-trim, owner cuts 1, 2, 4 and 5 and the planted-bug drops list): 163 ids before, 155 kept, 8 dropped, 155 on a guard condition (GUARD)
# dropped hk4-fix3.Q1: planted-bug-drops.txt: mutated file byte-identical to 3b.2.py/hk4-all.R25, same KILL (dup-mutation)
# dropped hk4-fix3.Q2: planted-bug-drops.txt: mutated file byte-identical to 3b.2.py/hk4-all.R26, same KILL (dup-mutation)
# dropped hk4-fix3.Q3: planted-bug-drops.txt: mutated file byte-identical to 3b.2.py/hk3-fb.E1, same KILL (dup-mutation)
# dropped hk4-fix3.Q4: planted-bug-drops.txt: mutated file byte-identical to 3b.2.py/hk4-all.X4, same KILL (dup-mutation)
# dropped hk4-fix3.Q5: planted-bug-drops.txt: mutated file byte-identical to 3b.2.py/hk3-fb.A8, same KILL (dup-mutation)
# dropped hk5-fix3b.MB21: planted-bug-drops.txt: mutated file byte-identical to 3b.2.py/hk4-fix3.P20, same KILL (dup-mutation)
# dropped hk5-fix3b.MB23: equivalent since F-20261215-z6cz: `_C_OPTION in rule` implies c_line == [_C_OPTION] on every path of _c_option, and handle prints identical lines once (decision Q5 (a)); SURVIVED on tests.test_hook_bash, _actors and _rules (transcript .strict-delivery/state/plans/2026-11-10-v01-hooks/mutations/hk27-z6cz.txt)
# K hk27-z6cz.C1: tests.test_hook_bash_rules.PlainScanNoProgramWordCOptionHookTest (test_D3_generated_product, test_D3h_through_the_hook_entry)
# dropped hk5-fix3b.MB24: V2-65 cut 5 (F-20261126-xevm, transcript .strict-delivery/state/plans/2026-11-10-v01-hooks/mutations/3b.2-fix3a.txt (mutant R-xevm: the inherited GIT_* lines dropped from the return of _git_lines, red on the parent, same mutation); the line keeps hk5-fix3b.MB23 and hk5-fix3b.MB25)
# restored hk2-tb.M33 (gates/lib/bashpolicy.py:754) and hk5-fix3b.MB11 (gates/lib/bashpolicy.py:924), old text of cd86ff6^:
# review 4D1 F3, controller decision 17:47 (the 21:39 reading: a call that raises a refusal is a guard statement)
# dropped hk2-tb.M33a: one id per guard statement (:84.1); hk2-tb.M33 is the id of gates/lib/bashpolicy.py:754
# dropped hk2-tb.M33b: one id per guard statement (:84.1); hk2-tb.M33 is the id of gates/lib/bashpolicy.py:754
# dropped hk2-tb.D1: :84.1 and line 100 (call at gates/lib/bashpolicy.py:1011, not a condition or guard)
# dropped hk3-fb.A6: :84.1 and line 100 (call at gates/lib/bashpolicy.py:593, not a condition or guard)
# dropped hk3-fb.A9: :84.1 and line 100 (constant at gates/lib/bashpolicy.py:595, not a condition or guard)
# dropped hk3-fb.C2: :84.1 and line 100 (argument at gates/lib/bashpolicy.py:963, not a condition or guard)
# dropped hk3-fb.C3: :84.1 and line 100 (argument at gates/lib/gitinfo.py:438, not a condition or guard)
# dropped hk3-fb.C4: :84.1 and line 100 (argument at gates/lib/gitinfo.py:438, not a condition or guard)
# dropped hk3-fb.C5: :84.1 and line 100 (call at gates/lib/bashpolicy.py:1008, not a condition or guard)
# dropped hk3-fb.E2: :84.1 and line 100 (call at gates/lib/gitinfo.py:471, not a condition or guard)
# dropped hk4-all.H5: :84.1 and line 100 (constant at gates/lib/bashpolicy.py:237, not a condition or guard)
# dropped hk4-all.H8: :84.1 and line 100 (call at gates/lib/bashpolicy.py:232, not a condition or guard)
# dropped hk4-fix3.P8: :84.1 and line 100 (call at gates/lib/bashpolicy.py:769, not a condition or guard)
# dropped hk5-fix3a.F8: :84.1 and line 100 (call at gates/lib/bashpolicy.py:789, not a condition or guard)
# dropped hk5-fix3a.F16: :84.1 and line 100 (call at gates/lib/bashpolicy.py:800, not a condition or guard)
# dropped hk5-fix3a.G1: state update, not a condition (line 100): `seen.add(...)` of an alias cycle guard (controller 17:47)
# dropped hk5-fix3a.G2: state update, not a condition (line 100): `seen.add(...)` of an alias cycle guard (controller 17:47)
# dropped hk5-fix3a.G3: state update, not a condition (line 100): `seen.add(...)` of an alias cycle guard (controller 17:47)
# dropped hk5-fix3b.MB27: planted-bug-drops.txt: mutated file byte-identical to 3b.2.py/hk4-fix3.P19, same KILL (dup-mutation)
# dropped hk2-tb.G1: proven 5eaa641b, owner 3b / V2-64
# dropped hk3-fb.A1: proven 5eaa641b, owner 3b / V2-64
# dropped hk3-fb.A3: proven 7717261c, owner 3b / V2-64
# dropped hk3-fb.B1: proven 5eaa641b, owner 3b / V2-64
# dropped hk3-fb.B2: proven 5eaa641b, owner 3b / V2-64
# dropped hk3-fb.D1: proven 5eaa641b, owner 3b / V2-64
# dropped hk3-fb.D3: proven 5eaa641b, owner 3b / V2-64
# dropped hk3-fb.D4: proven 5eaa641b, owner 3b / V2-64
# dropped hk3-fb.E1: proven 5eaa641b, owner 3b / V2-64
# dropped hk3-fb.E3: proven 5eaa641b, owner 3b / V2-64
# dropped hk3-fp.FP14: proven 5eaa641b, owner 3b / V2-64
# dropped hk3-fp.FP15: proven 5eaa641b, owner 3b / V2-64
# dropped hk3-fp.FP2: proven 7717261c, owner 3b / V2-64
# dropped hk4-all.H1: proven 5eaa641b, owner 3b / V2-64
# dropped hk4-all.H10: proven 5eaa641b, owner 3b / V2-64
# dropped hk4-all.H2: proven 5eaa641b, owner 3b / V2-64
# dropped hk4-all.H3: proven 5eaa641b, owner 3b / V2-64
# dropped hk4-all.H4: proven 5eaa641b, owner 3b / V2-64
# dropped hk4-all.H7: proven 7717261c, owner 3b / V2-64
# dropped hk4-all.H9: proven 5eaa641b, owner 3b / V2-64
# dropped hk4-all.N5: proven 7717261c, owner 3b / V2-64
# dropped hk4-all.R25: proven 7717261c, owner 3b / V2-64
# dropped hk4-all.R26: proven 7717261c, owner 3b / V2-64
# dropped hk4-all.X1: proven 5eaa641b, owner 3b / V2-64
# dropped hk4-all.X2: proven 5eaa641b, owner 3b / V2-64
# dropped hk4-all.X3: proven 5eaa641b, owner 3b / V2-64
# dropped hk4-all.X4: proven 5eaa641b, owner 3b / V2-64
# dropped hk4-all.X5: proven 5eaa641b, owner 3b / V2-64
# dropped hk4-all.X7: proven 7717261c, owner 3b / V2-64
# dropped hk4-all.XA: proven 7717261c, owner 3b / V2-64
# dropped hk4-fix3.P17: proven 5eaa641b, owner 3b / V2-64
# dropped hk4-fix3.P19: proven 7717261c, owner 3b / V2-64
# dropped hk4-fix3.P3: proven 7717261c, owner 3b / V2-64
# dropped hk4-fix3.P4: proven 5eaa641b, owner 3b / V2-64
# dropped hk4-fix3.P5: proven 5eaa641b, owner 3b / V2-64
# dropped hk4-fix3.P6: proven 5eaa641b, owner 3b / V2-64
# dropped hk4-fix3.P7: proven 5eaa641b, owner 3b / V2-64
# dropped hk5-fix3a.F18: proven 5eaa641b, owner 3b / V2-64
# dropped hk5-fix3a.F9: proven 5eaa641b, owner 3b / V2-64
# dropped hk5-fix3b.MB11: proven 7717261c, owner 3b / V2-64
# dropped hk5-fix3b.MB13: proven 7717261c, owner 3b / V2-64
# dropped hk5-fix3b.MB15: proven 7717261c, owner 3b / V2-64
# dropped hk5-fix3b.MB16: proven 7717261c, owner 3b / V2-64
# dropped hk5-fix3b.MB17: proven 5eaa641b, owner 3b / V2-64
# dropped hk5-fix3b.MB5: proven 7717261c, owner 3b / V2-64
# dropped hk5-fix3b.MB6: proven 7717261c, owner 3b / V2-64
# dropped hk6-fix3d.MD11: proven 5eaa641b, owner 3b / V2-64
# dropped hk6-fix3d.MD13: proven 5eaa641b, owner 3b / V2-64
# dropped hk6-fix3d.MD16: proven 5eaa641b, owner 3b / V2-64
# dropped hk6-fix3d.MD19: proven 5eaa641b, owner 3b / V2-64
# dropped hk6-fix3d.MD2: proven 5eaa641b, owner 3b / V2-64
# dropped hk6-fix3d.MD21: proven 5eaa641b, owner 3b / V2-64
# dropped hk6-fix3d.MD23: proven 5eaa641b, owner 3b / V2-64
# dropped hk6-fix3d.MD30: proven 5eaa641b, owner 3b / V2-64
# dropped hk6-fix3d.MD32: proven 5eaa641b, owner 3b / V2-64
# dropped hk6-fix3d.MD33: proven 7717261c, owner 3b / V2-64
# dropped hk6-fix3d.MD35: proven 5eaa641b, owner 3b / V2-64
# dropped hk6-fix3d.MD36: proven 5eaa641b, owner 3b / V2-64
# dropped hk6-fix3d.MD39: proven 5eaa641b, owner 3b / V2-64
# dropped hk6-fix3d.MD5: proven 5eaa641b, owner 3b / V2-64
# dropped hk6-fix3d.MD6: proven 5eaa641b, owner 3b / V2-64
# dropped hk6-fix3d.MD7: proven 7717261c, owner 3b / V2-64
# dropped hk6-fix3d.MD8: proven 5eaa641b, owner 3b / V2-64
# dropped hk6-fix3d.MD9: proven 5eaa641b, owner 3b / V2-64
# dropped: proven 7717261caa64696305e972e441c3b6c8ffe79177 tests=tests.test_bashpolicy.GitWriteBadInputTest.test_git_writes_bad_input
# dropped: proven 4b1fadb584a52d43d680b1f8ac8ee392f9d32ebb tests=tests.test_bashpolicy.TargetRealpathTest.test_target_realpath_applied_to_the_path_and_to_the_top
# dropped: proven 7717261caa64696305e972e441c3b6c8ffe79177 tests=tests.test_bashpolicy.G1RuleAGeneratedTest.test_exhaustive_A_x_D,tests.test_bashpolicy.G1RuleAGeneratedTest.test_second_seed,tests.test_bashpolicy.G1RuleAGeneratedTest.test_seeded,tests.test_bashpolicy.GitWritesMembersTest.test_each_member_gets_the_target_check,tests.test_bashpolicy.GitWritesMembersTest.test_each_member_is_a_write,tests.test_bashpolicy.GitWritesMembersTest.test_the_thirteen_members,tests.test_bashpolicy.R41NestedOperandTest.test_G6_seeded,tests.test_bashpolicy.R41NestedOperandTest.test_N3_every_indicator_split_and_position
# dropped: proven 4b1fadb584a52d43d680b1f8ac8ee392f9d32ebb tests=tests.test_hook_bash_rules.G2AliasHookGeneratedTest.test_seeded_hook_calls,tests.test_hook_bash_rules.PlainScanNoProgramWordCOptionHookTest.test_D3_generated_product,tests.test_hook_bash_rules.PlainScanNoProgramWordCOptionHookTest.test_D3c_controls,tests.test_hook_bash_rules.PlainScanNoProgramWordCOptionHookTest.test_D3h_through_the_hook_entry,tests.test_hook_bash_rules.PlainScanNoProgramWordCOptionHookTest.test_D4_numeric_text,tests.test_hook_bash_rules.PlainScanNoProgramWordCOptionHookTest.test_D5_unicode_version
# dropped: proven f769e1f18a8675a44ec06410095f8594b7bf1f2d tests=tests.test_bashpolicy.AliasExpansionTest.test_alias_line_once_per_alias_and_not_doubled_with_the_command_text
# dropped: proven f769e1f18a8675a44ec06410095f8594b7bf1f2d tests=tests.test_bashpolicy.AliasExpansionTest.test_shell_alias_with_a_split_commit_word_or_alias_name
# dropped: proven f769e1f18a8675a44ec06410095f8594b7bf1f2d tests=tests.test_bashpolicy.UnicodeEnvNameTest.test_env_operand_ascii_names_are_unchanged
# dropped: proven f769e1f18a8675a44ec06410095f8594b7bf1f2d tests=tests.test_bashpolicy.UnstagedNonUtf8Test.test_a_second_failure_of_the_bytes_read_gives_the_first_error
# dropped: proven f769e1f18a8675a44ec06410095f8594b7bf1f2d tests=tests.test_bashpolicy.WayOutTailTest.test_every_hook_line_literal_names_a_way_out,tests.test_bashpolicy.WayOutTailTest.test_target_not_allowed_lines
# dropped: proven f769e1f18a8675a44ec06410095f8594b7bf1f2d tests=tests.test_bashpolicy.CommitRefusalsTest.test_run_gates_errors,tests.test_bashpolicy.WayOutTailTest.test_every_hook_line_literal_names_a_way_out
# dropped: proven f769e1f18a8675a44ec06410095f8594b7bf1f2d tests=tests.test_bashpolicy.WayOutTailTest.test_every_hook_line_literal_names_a_way_out,tests.test_bashpolicy.WayOutTailTest.test_gates_error_lines
# dropped: proven f769e1f18a8675a44ec06410095f8594b7bf1f2d tests=tests.test_hook_bash.ErrorPathTest.test_git_token_read_quote_removed
# dropped: proven f769e1f18a8675a44ec06410095f8594b7bf1f2d tests=tests.test_hook_bash.CommitShapeTest.test_git_error_refuses_commit,tests.test_hook_bash.ErrorPathTest.test_aliases_of_cwd_root_unreadable,tests.test_hook_bash.ErrorPathTest.test_aliases_of_target_root_unreadable,tests.test_hook_bash.ErrorPathTest.test_current_branch_unreadable,tests.test_hook_bash.ErrorPathTest.test_empty_git_subcommand,tests.test_hook_bash.ErrorPathTest.test_git_token_read_quote_removed,tests.test_hook_bash.ErrorPathTest.test_other_text_refusals_still_listed,tests.test_hook_bash_rules.EmptyAliasSubcommandHookTest.test_alias_and_args_plain
# dropped: proven f769e1f18a8675a44ec06410095f8594b7bf1f2d tests=tests.test_hook_bash.CommitShapeTest.test_git_error_refuses_commit,tests.test_hook_bash.ErrorPathTest.test_aliases_of_cwd_root_unreadable,tests.test_hook_bash.ErrorPathTest.test_aliases_of_target_root_unreadable,tests.test_hook_bash.ErrorPathTest.test_current_branch_unreadable,tests.test_hook_bash.ErrorPathTest.test_empty_git_subcommand,tests.test_hook_bash.ErrorPathTest.test_git_token_read_quote_removed,tests.test_hook_bash.ErrorPathTest.test_other_text_refusals_still_listed,tests.test_hook_bash_rules.EmptyAliasSubcommandHookTest.test_alias_and_args_plain
# dropped: proven f769e1f18a8675a44ec06410095f8594b7bf1f2d tests=tests.test_bashpolicy.G3GrammarGeneratedTest.test_G3b_target_matrix
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_hook_bash.CrossProductTest.test_every_cell
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_bashpolicy.LinearTimeTest.test_short_verdicts_unchanged
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_hook_bash_actors.GlobalCOptionTest.test_A7_other_program,tests.test_hook_bash_actors.GlobalCOptionTest.test_A7_other_program_nice,tests.test_hook_bash_actors.RefusedEnvWriteTest.test_every_git_write_behind_a_refused_env_is_refused
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_hook_bash.SubagentBindingTest.test_relative_worktree_record_refused_by_store
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_bashpolicy.AliasExpansionTest.test_shell_alias_through_an_alias_keeps_the_n_flag_and_is_refused,tests.test_bashpolicy.AliasExpansionTest.test_shell_alias_with_a_commit_word_is_refused_on_a_clean_tree,tests.test_bashpolicy.G2AliasGeneratedTest.test_seeded_chains
# dropped: proven 5eaa641bc529b36761dd1485df0655ca6299dd55 tests=tests.test_bashpolicy.UnstagedNonUtf8Test.test_fallback_only_for_the_not_utf8_error
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_hook_bash_actors.RefusedEnvWriteTest.test_every_git_write_behind_a_refused_env_is_refused,tests.test_hook_bash_actors.RefusedEnvWriteTest.test_the_target_lines_follow_the_env_line,tests.test_hook_bash_actors.RuleAInterpreterRowsTest.test_V1_code_point_in_an_env_operand
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_bashpolicy.EnvOperandThenOptionGeneratedTest.test_operands_off_the_list_stay_refused,tests.test_bashpolicy.EnvOperandsThenOptionGeneratedTest.test_anchors,tests.test_bashpolicy.EnvOperandsThenOptionGeneratedTest.test_refused_later_operand
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_bashpolicy.AliasExpansionTest.test_split_commit_alias_keeps_the_n_flag,tests.test_bashpolicy.EffectiveWordsTest.test_alias_expansion_read_through_both_views
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_hook_bash.InheritedClassesTest.test_LG4_22_agent,tests.test_hook_bash.InheritedClassesTest.test_LG4_22_session,tests.test_hook_bash_actors.RefusedEnvWriteTest.test_every_git_write_behind_a_refused_env_is_refused,tests.test_hook_bash_actors.RefusedEnvWriteTest.test_the_target_lines_follow_the_env_line,tests.test_hook_bash_actors.RefusedEnvWriteTest.test_unchanged_around_the_refused_wrapper,tests.test_hook_bash_actors.RuleAInterpreterRowsTest.test_V1_code_point_in_an_env_operand,tests.test_hook_bash_rules.EnvOperandThenOptionHookTest.test_operands_off_the_list,tests.test_hook_bash_rules.G3GrammarHookGeneratedTest.test_seeded_hook_calls
# dropped: proven 55de1359b034460e39280bd18e53f68ddeda655a tests=tests.test_hook_bash.InheritedClassesTest.test_LG4_22_agent,tests.test_hook_bash.InheritedClassesTest.test_LG4_22_session,tests.test_hook_bash_actors.RefusedEnvWriteTest.test_every_git_write_behind_a_refused_env_is_refused,tests.test_hook_bash_actors.RefusedEnvWriteTest.test_the_target_lines_follow_the_env_line,tests.test_hook_bash_actors.RefusedEnvWriteTest.test_unchanged_around_the_refused_wrapper,tests.test_hook_bash_actors.RuleAInterpreterRowsTest.test_V1_code_point_in_an_env_operand,tests.test_hook_bash_rules.EnvOperandThenOptionHookTest.test_operands_off_the_list,tests.test_hook_bash_rules.G3GrammarHookGeneratedTest.test_seeded_hook_calls
# dropped: proven 5eaa641bc529b36761dd1485df0655ca6299dd55 tests=tests.test_hook_bash.G1RuleAHookGeneratedTest.test_seeded_hook_calls,tests.test_hook_bash.G3GrammarHookGeneratedTest.test_seeded_hook_calls,tests.test_hook_bash.GlobalCOptionTest.test_A7_in_a_pipe,tests.test_hook_bash.GlobalCOptionTest.test_A7_non_plain_text,tests.test_hook_bash.GlobalCOptionTest.test_A7_other_program,tests.test_hook_bash.GlobalCOptionTest.test_A7_other_program_nice,tests.test_hook_bash.GlobalCOptionTest.test_A7_stated_cost_a_c_option_of_another_command_after_git,tests.test_hook_bash.GlobalCOptionTest.test_A7_with_a_commit
# dropped: proven 4b1fadb584a52d43d680b1f8ac8ee392f9d32ebb tests=tests.test_hook_bash_actors.GlobalCOptionTest.test_A6_after_dash_C,tests.test_hook_bash_actors.GlobalCOptionTest.test_A6_after_no_pager,tests.test_hook_bash_actors.GlobalCOptionTest.test_A6_color_option_on_a_read,tests.test_hook_bash_actors.GlobalCOptionTest.test_A6_command_line_alias_to_a_write,tests.test_hook_bash_actors.GlobalCOptionTest.test_A6_command_line_shell_alias,tests.test_hook_bash_actors.GlobalCOptionTest.test_A6_env_wrapper_unwrapped,tests.test_hook_bash_actors.GlobalCOptionTest.test_A6_include_if_path,tests.test_hook_bash_actors.GlobalCOptionTest.test_A6_include_path
# dropped: proven 4b1fadb584a52d43d680b1f8ac8ee392f9d32ebb tests=tests.test_hook_bash_actors.GlobalCOptionTest.test_A6_alias_chain_to_an_expansion_starting_with_the_option,tests.test_hook_bash_actors.GlobalCOptionTest.test_A6_alias_expansion_starting_with_the_option,tests.test_hook_bash_rules.G2AliasHookGeneratedTest.test_seeded_hook_calls
# dropped: proven 4b1fadb584a52d43d680b1f8ac8ee392f9d32ebb tests=tests.test_hook_bash_actors.GlobalCOptionTest.test_A7_shell_alias_body,tests.test_hook_bash_rules.G2AliasHookGeneratedTest.test_seeded_hook_calls
# dropped: proven 4b1fadb584a52d43d680b1f8ac8ee392f9d32ebb tests=tests.test_bashpolicy.P2bKillingTest.test_the_c_line_is_added_once_when_the_call_already_holds_it
# dropped: proven 4b1fadb584a52d43d680b1f8ac8ee392f9d32ebb tests=tests.test_bashpolicy.G1RuleAGeneratedTest.test_second_seed,tests.test_bashpolicy.G1RuleAGeneratedTest.test_seeded,tests.test_bashpolicy.GlobalCRuleTest.test_c_option_in_text_true
# dropped: proven 5eaa641bc529b36761dd1485df0655ca6299dd55 tests=tests.test_bashpolicy.GlobalCRuleTest.test_expansion_c_option
# dropped: proven 4b1fadb584a52d43d680b1f8ac8ee392f9d32ebb tests=tests.test_hook_bash_actors.InheritedEnvWriteTest.test_A1_1_00,tests.test_hook_bash_actors.InheritedEnvWriteTest.test_A1_1_01,tests.test_hook_bash_actors.InheritedEnvWriteTest.test_A1_1_02,tests.test_hook_bash_actors.InheritedEnvWriteTest.test_A1_1_03,tests.test_hook_bash_actors.InheritedEnvWriteTest.test_A1_1_04,tests.test_hook_bash_actors.InheritedEnvWriteTest.test_A1_1_05,tests.test_hook_bash_actors.InheritedEnvWriteTest.test_A1_1_06,tests.test_hook_bash_actors.InheritedEnvWriteTest.test_A1_1_07
# dropped: proven 7717261caa64696305e972e441c3b6c8ffe79177 tests=tests.test_hook_bash_actors.InheritedEnvWriteTest.test_A1_0_00,tests.test_hook_bash_actors.InheritedEnvWriteTest.test_A1_0_01,tests.test_hook_bash_actors.InheritedEnvWriteTest.test_A1_0_02,tests.test_hook_bash_actors.InheritedEnvWriteTest.test_A1_0_03,tests.test_hook_bash_actors.InheritedEnvWriteTest.test_A1_0_04,tests.test_hook_bash_actors.InheritedEnvWriteTest.test_A1_0_05,tests.test_hook_bash_actors.InheritedEnvWriteTest.test_A1_0_06,tests.test_hook_bash_actors.InheritedEnvWriteTest.test_A1_0_07
# dropped: proven 5eaa641bc529b36761dd1485df0655ca6299dd55 tests=tests.test_hook_bash.TargetTest.test_hardening_fifo
# dropped: proven 4b1fadb584a52d43d680b1f8ac8ee392f9d32ebb tests=tests.test_bashpolicy.G1RuleAGeneratedTest.test_exhaustive_A_x_D,tests.test_bashpolicy.G1RuleAGeneratedTest.test_second_seed,tests.test_bashpolicy.G1RuleAGeneratedTest.test_seeded,tests.test_bashpolicy.R41NestedOperandTest.test_G6_seeded,tests.test_bashpolicy.R41NestedOperandTest.test_N3_every_indicator_split_and_position,tests.test_bashpolicy.WriteTextRefusalsTest.test_every_indicator_in_every_form,tests.test_bashpolicy.WriteTextRefusalsTest.test_shell_alias_bodies
# dropped: proven 7717261caa64696305e972e441c3b6c8ffe79177 tests=tests.test_bashpolicy.G1RuleAGeneratedTest.test_exhaustive_A_x_D,tests.test_bashpolicy.G1RuleAGeneratedTest.test_second_seed,tests.test_bashpolicy.G1RuleAGeneratedTest.test_seeded,tests.test_bashpolicy.G2AliasGeneratedTest.test_V1_dicts_x_V4,tests.test_bashpolicy.G2AliasGeneratedTest.test_cycles_end,tests.test_bashpolicy.G2AliasGeneratedTest.test_seeded_chains,tests.test_bashpolicy.G2NonTokenAliasNameGeneratedTest.test_anchors,tests.test_bashpolicy.G2NonTokenAliasNameGeneratedTest.test_listed_names
# dropped: proven 7717261caa64696305e972e441c3b6c8ffe79177 tests=tests.test_bashpolicy.G2AliasGeneratedTest.test_seeded_chains,tests.test_bashpolicy.WriteTextRefusalsTest.test_shell_alias_bodies
# dropped: proven 4b1fadb584a52d43d680b1f8ac8ee392f9d32ebb tests=tests.test_bashpolicy.EnvOperandThenOptionGeneratedTest.test_operands_off_the_list_stay_refused,tests.test_bashpolicy.EnvOperandsThenOptionGeneratedTest.test_anchors,tests.test_bashpolicy.EnvOperandsThenOptionGeneratedTest.test_non_ascii_later_operand,tests.test_bashpolicy.FixRound4InterpreterRowsTest.test_code_point_as_an_alias_name,tests.test_bashpolicy.FixRound4InterpreterRowsTest.test_digits_as_an_alias_name,tests.test_bashpolicy.FixRound4InterpreterRowsTest.test_digits_as_an_env_value,tests.test_bashpolicy.G1RuleAGeneratedTest.test_V1_digits_in_a_command,tests.test_bashpolicy.G1RuleAGeneratedTest.test_exhaustive_A_x_D
# dropped: proven 5eaa641bc529b36761dd1485df0655ca6299dd55 tests=tests.test_bashpolicy.G1RuleAGeneratedTest.test_exhaustive_A_x_D,tests.test_bashpolicy.G1RuleAGeneratedTest.test_second_seed,tests.test_bashpolicy.G1RuleAGeneratedTest.test_seeded,tests.test_bashpolicy.G2AliasGeneratedTest.test_seeded_chains,tests.test_bashpolicy.R41NestedOperandTest.test_G6_seeded,tests.test_bashpolicy.R41NestedOperandTest.test_N3_every_indicator_split_and_position,tests.test_bashpolicy.WriteTextRefusalsTest.test_every_indicator_in_every_form,tests.test_bashpolicy.WriteTextRefusalsTest.test_shell_alias_bodies
# dropped: proven 4b1fadb584a52d43d680b1f8ac8ee392f9d32ebb tests=
# dropped: proven 5eaa641bc529b36761dd1485df0655ca6299dd55 tests=tests.test_hook_bash.G1RuleAHookGeneratedTest.test_seeded_hook_calls,tests.test_hook_bash.G2AliasHookGeneratedTest.test_seeded_hook_calls,tests.test_hook_bash.OptionWriteHookTest.test_forms_of_the_text,tests.test_hook_bash.OptionWriteHookTest.test_non_plain_write_options_as_the_session_in_its_worktree,tests.test_hook_bash.OptionWriteHookTest.test_non_plain_write_options_judged_as_the_plain_form,tests.test_hook_bash.OptionWriteHookTest.test_non_plain_write_options_with_a_named_directory,tests.test_hook_bash.OptionWriteHookTest.test_non_write_options_still_pass,tests.test_hook_bash.R6StdinShellHookTest.test_S1_ionice
# dropped: proven 7717261caa64696305e972e441c3b6c8ffe79177 tests=tests.test_hook_bash.InheritedClassesTest.test_LG4_22_agent,tests.test_hook_bash.InheritedClassesTest.test_LG4_22_session,tests.test_hook_bash_actors.InheritedEnvWriteTest.test_A1_0_00,tests.test_hook_bash_actors.InheritedEnvWriteTest.test_A1_0_01,tests.test_hook_bash_actors.InheritedEnvWriteTest.test_A1_0_02,tests.test_hook_bash_actors.InheritedEnvWriteTest.test_A1_0_03,tests.test_hook_bash_actors.InheritedEnvWriteTest.test_A1_0_04,tests.test_hook_bash_actors.InheritedEnvWriteTest.test_A1_0_05
# dropped: proven 4b1fadb584a52d43d680b1f8ac8ee392f9d32ebb tests=tests.test_hook_bash_actors.RuleAHookTest.test_commit_text_keeps_its_own_line,tests.test_hook_bash_rules.R41NestedOperandHookTest.test_N7_commit_family,tests.test_hook_bash_rules.Rows3b3HookTest.test_one_compound_line_for_a_non_plain_push_and_commit
# dropped: proven 5eaa641bc529b36761dd1485df0655ca6299dd55 tests=tests.test_bashpolicy.G2AliasGeneratedTest.test_V1_dicts_x_V4,tests.test_bashpolicy.G2AliasGeneratedTest.test_seeded_chains,tests.test_bashpolicy.G2NonTokenAliasNameGeneratedTest.test_anchors,tests.test_bashpolicy.G2NonTokenAliasNameGeneratedTest.test_listed_names,tests.test_bashpolicy.WriteTextRefusalsTest.test_alias_names_fold_ascii
# dropped: proven 5eaa641bc529b36761dd1485df0655ca6299dd55 tests=tests.test_bashpolicy.FixRound4InterpreterRowsTest.test_code_point_as_an_alias_name,tests.test_bashpolicy.FixRound4InterpreterRowsTest.test_digits_as_an_alias_name,tests.test_bashpolicy.G1RuleAGeneratedTest.test_exhaustive_A_x_D,tests.test_bashpolicy.G1RuleAGeneratedTest.test_second_seed,tests.test_bashpolicy.G1RuleAGeneratedTest.test_seeded,tests.test_bashpolicy.G2AliasGeneratedTest.test_V1_dicts_x_V4,tests.test_bashpolicy.G2AliasGeneratedTest.test_cycles_end,tests.test_bashpolicy.G2AliasGeneratedTest.test_seeded_chains
# dropped: proven 5eaa641bc529b36761dd1485df0655ca6299dd55 tests=tests.test_bashpolicy.WriteTextRefusalsTest.test_no_git_token_or_no_indicator
# dropped: proven 4b1fadb584a52d43d680b1f8ac8ee392f9d32ebb tests=tests.test_bashpolicy.ExactTypesPolicyTest.test_exact_types_policy_root_cwd,tests.test_bashpolicy.ExactTypesRound4dTest.test_policy_root_reader_relation
# dropped: proven 5eaa641bc529b36761dd1485df0655ca6299dd55 tests=tests.test_bashpolicy.ExactTypesPolicyTest.test_exact_types_policy_cfg_fields
# dropped: proven 5eaa641bc529b36761dd1485df0655ca6299dd55 tests=tests.test_bashpolicy.ExactTypesPolicyTest.test_exact_types_policy_env
# dropped: proven 7717261caa64696305e972e441c3b6c8ffe79177 tests=tests.test_bashpolicy.ExactTypesPolicyTest.test_exact_types_policy_accepted
# dropped: proven 5eaa641bc529b36761dd1485df0655ca6299dd55 tests=tests.test_bashpolicy.ExactTypesPolicyTest.test_exact_types_policy_base_agent_key,tests.test_bashpolicy.ExactTypesPolicyTest.test_exact_types_policy_v1,tests.test_bashpolicy.ExactTypesRound4dTest.test_policy_agent_key_reader_relation
# dropped: proven 5eaa641bc529b36761dd1485df0655ca6299dd55 tests=tests.test_bashpolicy.ExactTypesFunctionsTest.test_exact_types_text_refusals_agent_id,tests.test_bashpolicy.ExactTypesRound4dTest.test_policy_agent_key_reader_relation
# dropped: proven 5eaa641bc529b36761dd1485df0655ca6299dd55 tests=tests.test_bashpolicy.ExactTypesFunctionsTest.test_exact_types_is_git_write
# dropped: proven 5eaa641bc529b36761dd1485df0655ca6299dd55 tests=tests.test_bashpolicy.ExactTypesFunctionsTest.test_exact_types_git_call,tests.test_bashpolicy.V1Round4dTest.test_v1_git_call
# dropped: proven 5eaa641bc529b36761dd1485df0655ca6299dd55 tests=tests.test_bashpolicy.ExactTypesFunctionsTest.test_exact_types_n_flag
# dropped: proven 4b1fadb584a52d43d680b1f8ac8ee392f9d32ebb tests=tests.test_bashpolicy.ExactTypesGithooksTest.test_exact_types_pre_commit_result
# dropped: proven 7717261caa64696305e972e441c3b6c8ffe79177 tests=tests.test_bashpolicy.ExactTypesFunctionsTest.test_exact_types_target_root
# dropped: proven f769e1f18a8675a44ec06410095f8594b7bf1f2d tests=tests.test_bashpolicy.ExactTypesFunctionsTest.test_exact_types_commit_refusals
# dropped: proven f769e1f18a8675a44ec06410095f8594b7bf1f2d tests=tests.test_bashpolicy.ExactTypesHandleTest.test_exact_types_handle_ctx
# dropped: proven f769e1f18a8675a44ec06410095f8594b7bf1f2d tests=tests.test_bashpolicy.ExactTypesHandleTest.test_exact_types_handle_tool_input
# dropped: proven f769e1f18a8675a44ec06410095f8594b7bf1f2d tests=tests.test_bashpolicy.ExactTypesGithooksTest.test_exact_types_pre_push_result_root
