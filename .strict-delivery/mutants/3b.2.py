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
# Open at LOW_PLATEAU (F-20261129-48td, no test added): hk3-fb.C1 and hk5-fix3a.F20 survive on both
# importing modules (tests.test_bashpolicy, tests.test_hook_bash); their KILL stays the path's own module.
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
M = {'hk2-tb.M33': ('gates/lib/bashpolicy.py', 'top = os.path.realpath(gitinfo.toplevel(os.path.realpath(where)))', 'top = gitinfo.toplevel(where)'), 'hk2-tb.M33a': ('gates/lib/bashpolicy.py', 'top = os.path.realpath(gitinfo.toplevel(os.path.realpath(where)))', 'top = os.path.realpath(gitinfo.toplevel(where))'), 'hk2-tb.M33b': ('gates/lib/bashpolicy.py', 'top = os.path.realpath(gitinfo.toplevel(os.path.realpath(where)))', 'top = gitinfo.toplevel(os.path.realpath(where))'), 'hk2-tb.M36': ('gates/lib/bashpolicy.py', '"tag", "stash", "worktree", "symbolic-ref"', '"stash", "worktree", "symbolic-ref"'), 'hk2-tb.D1': ('gates/lib/bashpolicy.py', '    paths = list(dict.fromkeys(paths))  # an unmerged path is listed twice by git diff: one line per path (CD10)\n', ''), 'hk2-tb.G1': ('gates/lib/bashpolicy.py', '    if type(sub) is not str:\n        raise TypeError("subcommand must be a str")\n', ''), 'hk2-tb.G2': ('gates/lib/bashpolicy.py', '    if sub == "":\n        raise GateError("an empty git subcommand")\n', ''), 'hk3-fb.A1': ('gates/lib/bashpolicy.py', '    out = out + _alias_lines(call, p, out)\n', ''), 'hk3-fb.A3': ('gates/lib/bashpolicy.py', '    agent = None if p.agent_key == "session" else p.agent_key\n', '    agent = None\n'), 'hk3-fb.A6': ('gates/lib/bashpolicy.py', '        followed.append(expansion)\n', ''), 'hk3-fb.A7': ('gates/lib/bashpolicy.py', '                if not any("no-verify" in ln for ln in out):\n', '                if True:\n'), 'hk3-fb.A8': ('gates/lib/bashpolicy.py', '    return any(word in _runs(view) for view in _views(text))\n', '    return any(word in _runs(view) for view in _views(text)[:1])\n'), 'hk3-fb.A9': ('gates/lib/bashpolicy.py', '        return None, extra + rest, followed\n        words = ', '        return None, extra + rest, []\n        words = '), 'hk3-fb.B1': ('gates/lib/bashpolicy.py', 'all(ch in _ASCII_ALNUM or ch == "_" for ch in word.split("=", 1)[0])', 'word.split("=", 1)[0].replace("_", "a").isalnum()'), 'hk3-fb.B2': ('gates/lib/bashpolicy.py', 'all(ch in _ASCII_ALNUM or ch == "_" for ch in word.split("=", 1)[0])', 'all(ch in _ASCII_ALNUM for ch in word.split("=", 1)[0])'), 'hk3-fb.B3': ('gates/lib/bashpolicy.py', 'word[0] != "=" and all(', 'all('), 'hk3-fb.C1': ('gates/lib/bashpolicy.py', '            raise first from None\n', '            return []\n'), 'hk3-fb.C2': ('gates/lib/bashpolicy.py', 'raw.decode("utf-8", "surrogateescape")', 'raw.decode("utf-8", "replace")'), 'hk3-fb.C3': ('gates/lib/gitinfo.py', '"-uno", "--no-renames", "--ignore-submodules=none"],', '"-uno", "--no-renames"],'), 'hk3-fb.C4': ('gates/lib/gitinfo.py', '"status", "--porcelain=v1", "-z", "-uno", "--no-renames"', '"status", "--porcelain=v1", "-uno", "--no-renames"'), 'hk3-fb.C5': ('gates/lib/bashpolicy.py', '        paths = _unstaged_paths(p.root)\n', '        paths = gitinfo.unstaged_paths(p.root)\n'), 'hk3-fb.D1': ('gates/lib/bashpolicy.py', 'or "none", _WAY)]\n', 'or "none", "")]\n'), 'hk3-fb.D2': ('gates/lib/bashpolicy.py', '["FAIL hook.bash.target: %s; %s" % (safe_text(w), _WAY) for w in why]', '["FAIL hook.bash.target: %s; %s" % (safe_text(w), "") for w in why]'), 'hk3-fb.D3': ('gates/lib/bashpolicy.py', '% (safe_text(p.cfg_error), _BANG))', '% (safe_text(p.cfg_error), ""))'), 'hk3-fb.D4': ('gates/lib/bashpolicy.py', '(safe_text(e), _BANG)]\n    paths = list(', '(safe_text(e), "")]\n    paths = list('), 'hk3-fb.D5': ('gates/lib/bashpolicy.py', '        result = run_gates(p.root)\n    except GateError as e:\n        return ["FAIL hook.bash.gates: %s; %s" % (safe_text(e), _BANG)]\n    if not isinstance(result, Result):', '        result = run_gates(p.root)\n    except GateError as e:\n        return ["FAIL hook.bash.gates: %s; %s" % (safe_text(e), "")]\n    if not isinstance(result, Result):'), 'hk3-fb.D6': ('gates/lib/bashpolicy.py', '        result = run_gates(p.root)\n    except GateError as e:\n        return ["FAIL hook.bash.gates: %s; %s" % (safe_text(e), _BANG)]\n    if not isinstance(result, Result):\n        return ["FAIL hook.bash.gates: the gate runner returned no result; " + _BANG]', '        result = run_gates(p.root)\n    except GateError as e:\n        return ["FAIL hook.bash.gates: %s; %s" % (safe_text(e), _BANG)]\n    if not isinstance(result, Result):\n        return ["FAIL hook.bash.gates: the gate runner returned no result"]'), 'hk3-fb.E1': ('gates/tools/githooks.py', '    if not stat.S_ISREG(st.st_mode):\n        return "foreign"\n', '    if False:\n        return "foreign"\n'), 'hk3-fb.E2': ('gates/lib/gitinfo.py', '    return os.path.abspath(os.path.join(root, path))\n', '    return os.path.join(root, ".git", "hooks")\n'), 'hk3-fb.E3': ('gates/lib/bashpolicy.py', '            for ln in result.lines if ln.status == "FAIL"]', '            for ln in result.lines if False]'), 'hk3-fp.FP1': ('gates/hooks/pre_bash.py', '    return command, " ".join(shellscan.scan(command).words)', '    return command, command'), 'hk3-fp.FP2': ('gates/hooks/pre_bash.py', '    return any(shellscan.token_in(v, word, casefold) for v in views)', '    return shellscan.token_in(views[0], word, casefold)'), 'hk3-fp.FP13': ('gates/hooks/pre_bash.py', '        if _has(_views(command), "git", True):', '        if _has(_views(command), "git", True) and _has(_views(command), "commit"):'), 'hk3-fp.FP14': ('gates/hooks/pre_bash.py', '        if _has(_views(command), "git", True):', '        if _has((command,), "git", True):'), 'hk3-fp.FP15': ('gates/hooks/pre_bash.py', '        if _has(_views(command), "git", True):', '        if _has(_views(command), "git"):'), 'hk3-fp.FP16': ('gates/hooks/pre_bash.py', '        if _has(_views(command), "git", True):', '        if False:'), 'hk3-fp.FP17': ('gates/lib/bashpolicy.py', '    if top in tops:', '    if any(top.startswith(t) for t in tops):'), 'hk3-fp.FP18': ('gates/lib/bashpolicy.py', '    if top in tops:', '    if any(t.startswith(top) for t in tops):'), 'hk4-all.X1': ('gates/lib/bashpolicy.py', '(tok in _BINDERS and name_after)', '(False and name_after)'), 'hk4-all.X2': ('gates/lib/bashpolicy.py', '(tok == "env" and env_after)', '(tok == "envx" and env_after)'), 'hk4-all.X3': ('gates/lib/bashpolicy.py', 'HOME_NAMES = ("home", "xdg_config_home")', 'HOME_NAMES = ("home",)'), 'hk4-all.X4': ('gates/lib/bashpolicy.py', '        elif word.startswith("-"):', '        elif False:'), 'hk4-all.X5': ('gates/lib/bashpolicy.py', '_ASSIGN_TARGET = ("GIT_DIR", "GIT_WORK_TREE", "GIT_COMMON_DIR", "GIT_OBJECT_DIRECTORY")', '_ASSIGN_TARGET = ("GIT_DIR", "GIT_WORK_TREE", "GIT_OBJECT_DIRECTORY")'), 'hk4-all.X6': ('gates/lib/bashpolicy.py', 'while sub != "commit" and _fold(sub) in aliases and _fold(sub) not in seen:', 'while sub != "commit" and sub in aliases and _fold(sub) not in seen:'), 'hk4-all.X7': ('gates/hooks/pre_bash.py', '    if top is not None and top != ctx.root:', '    if False:'), 'hk4-all.X10': ('gates/hooks/pre_bash.py', '            return tops, fails + [safe_text(e)], None', '            return tops, fails, None'), 'hk4-all.H1': ('gates/lib/bashpolicy.py', '(view.startswith("=", end) or view.startswith("+=", end))', 'view.startswith("=", end)'), 'hk4-all.H2': ('gates/lib/bashpolicy.py', '(tok in _BINDERS and name_after)', '(tok in _BINDERS and False)'), 'hk4-all.H3': ('gates/lib/bashpolicy.py', '(tok == "printf" and printf_after)', '(tok == "printf" and name_after)'), 'hk4-all.H4': ('gates/lib/bashpolicy.py', '(tok == "env" and env_after)', '(tok == "env" and name_after)'), 'hk4-all.H5': ('gates/lib/bashpolicy.py', 'name_after = env_after = True', 'name_after = True'), 'hk4-all.H6': ('gates/lib/bashpolicy.py', 'elif tok.startswith("-u") and tok[2:] in HOME_NAMES:', 'elif tok.startswith("-u"):'), 'hk4-all.H7': ('gates/lib/bashpolicy.py', 'printf_after = n + 1 < len(seg) and seg[n + 1] in HOME_NAMES', 'printf_after = n + 1 < len(seg)'), 'hk4-all.H8': ('gates/lib/bashpolicy.py', 'for n in range(len(seg) - 1, -1, -1):', 'for n in range(len(seg)):'), 'hk4-all.H9': ('gates/lib/bashpolicy.py', 'view.startswith("=", end)', 'view.startswith("=", at)'), 'hk4-all.H10': ('gates/lib/bashpolicy.py', 'if tok == "-v":', 'if tok == "-u":'), 'hk4-all.N1': ('gates/hooks/pre_bash.py', 'other_program = scan.plain and call is not None and any(ln.startswith("FAIL hook.bash.not-git") for ln in call.lines)', 'other_program = False'), 'hk4-all.N2': ('gates/hooks/pre_bash.py', 'if scan.plain and not other_program:', 'if scan.plain:'), 'hk4-all.N5': ('gates/hooks/pre_bash.py', 'any(ln.startswith("FAIL hook.bash.not-git") for ln in call.lines)', 'any(ln.startswith("FAIL hook.bash.index") for ln in call.lines)'), 'hk4-all.R25': ('gates/lib/bashpolicy.py', '"0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"', '"012345678ABCDEFGHIJKLMNOPQRSTUVWXYabcdefghijklmnopqrstuvwxy"'), 'hk4-all.R26': ('gates/hooks/pre_bash.py', 'healthy = not any(ln.status == "FAIL" and ln.id == "githooks.pre-commit" for ln in status.lines)', 'healthy = not any(ln.status == "FAIL" for ln in status.lines)'), 'hk4-all.XA': ('gates/lib/bashpolicy.py', '            if line.split(":", 1)[0].endswith(".no-verify"):', '            if False:'), 'hk4-fix3.P1': ('gates/lib/bashpolicy.py', '            for seen_view in (expansion, " ".join(shellscan.scan(expansion).words)):', '            for seen_view in (expansion,):'), 'hk4-fix3.P2': ('gates/lib/bashpolicy.py', 'todo.extend(t for t in _runs(_fold(seen_view)) if t in aliases)', 'todo.extend(t for t in _runs(_fold(expansion)) if t in aliases)'), 'hk4-fix3.P3': ('gates/lib/bashpolicy.py', '    for view in _views(text):\n        toks = _runs(view)\n        if "git" in toks:\n            out.extend(', '    for view in _views(text)[:1]:\n        toks = _runs(view)\n        if "git" in toks:\n            out.extend('), 'hk4-fix3.P4': ('gates/lib/bashpolicy.py', '            for view in _views(value):\n                todo.extend(t for t in reversed(_runs(view)) if t in aliases)', '            pass'), 'hk4-fix3.P5': ('gates/lib/bashpolicy.py', '        texts = [body] + (_reached_texts(body, p.aliases) if shell else [])', '        texts = [body]'), 'hk4-fix3.P6': ('gates/lib/bashpolicy.py', 'if shell and any(_has_word(text, "commit") for text in texts):', 'if shell and _has_word(body, "commit"):'), 'hk4-fix3.P7': ('gates/lib/bashpolicy.py', 'if any(n_flag(list(shellscan.scan(text).words)) for text in texts):', 'if n_flag(list(shellscan.scan(body).words)):'), 'hk4-fix3.P8': ('gates/lib/bashpolicy.py', '            out.append(value[1:])\n            todo.extend(reversed(_alias_names_after_git(value[1:], aliases)))', '            out.append(value[1:])'), 'hk4-fix3.P10': ('gates/lib/bashpolicy.py', '        if str(first) != _NOT_UTF8:\n            raise\n', '        if False:\n            raise\n'), 'hk4-fix3.P16': ('gates/lib/bashpolicy.py', '            return argv[n:], operands, "=" in word and word[0] != "="', '            return argv[n:], operands, False'), 'hk4-fix3.P17': ('gates/lib/bashpolicy.py', '"FAIL hook.bash.not-git: env option %s is refused; %s" % (safe_text(_option_word(word)), _WAY))\n            return (), operands, True', '"FAIL hook.bash.not-git: env option %s is refused; %s" % (safe_text(_option_word(word)), _WAY))\n            return (), operands, False'), 'hk4-fix3.P18': ('gates/lib/bashpolicy.py', '"FAIL hook.bash.not-git: env operand %s is refused; %s" % (safe_text(name), _WAY))\n                return (), operands, True', '"FAIL hook.bash.not-git: env operand %s is refused; %s" % (safe_text(name), _WAY))\n                return (), operands, False'), 'hk4-fix3.P19': ('gates/lib/bashpolicy.py', '    return argv[n:], operands, False\n', '    return argv[n:], operands, True\n'), 'hk4-fix3.P20': ('gates/hooks/pre_bash.py', '        if call is not None and call.env_refused:', '        if False:'), 'hk4-fix3.P23': ('gates/hooks/pre_bash.py', '            env_lines = [ln for ln in call.lines if ln.startswith("FAIL hook.bash.not-git")]', '            env_lines = []'), 'hk5-fix3a.F2': ('gates/hooks/pre_bash.py', 'if name in ctx.env]', "if name in ctx.env and name != 'GIT_WORK_TREE']"), 'hk5-fix3a.F4': ('gates/hooks/pre_bash.py', '        lines += _inherited_lines(ctx)\n', '        pass\n'), 'hk5-fix3a.F8': ('gates/lib/bashpolicy.py', '            out.extend(_reached_texts(value[1:], aliases))\n    return out', '            pass\n    return out'), 'hk5-fix3a.F9': ('gates/lib/bashpolicy.py', '        if value.startswith("!"):\n            out.append(value[1:])\n            out.extend(', '        if value.startswith("!"):\n            out.extend('), 'hk5-fix3a.F10': ('gates/hooks/pre_bash.py', '    return c_option_in_text(command)\n', '    return False\n'), 'hk5-fix3a.F11': ('gates/hooks/pre_bash.py', '        return call is not None and (any(ln.startswith("FAIL hook.bash.global-option.-c:") for ln in call.lines)\n', '        return call is not None and (False\n'), 'hk5-fix3a.F12': ('gates/hooks/pre_bash.py', '                                     or expansion_c_option(call)\n', '                                     or False\n'), 'hk5-fix3a.F13': ('gates/hooks/pre_bash.py', '                                     or any(c_option_in_text(t) for t in shell_alias_texts(call, aliases)))', '                                     or False)'), 'hk5-fix3a.F14': ('gates/hooks/pre_bash.py', '_C_OPTION not in lines:', 'True:'), 'hk5-fix3a.F16': ('gates/lib/bashpolicy.py', '        folded = [_fold(tok) for tok in toks]', '        folded = list(toks)'), 'hk5-fix3a.F17': ('gates/lib/bashpolicy.py', '    for view in (text, " ".join(shellscan.scan(text).words)):\n        toks = _runs(view)\n        folded', '    for view in (text,):\n        toks = _runs(view)\n        folded'), 'hk5-fix3a.F18': ('gates/lib/bashpolicy.py', '            if words[n] == "-c":\n                return True', '            if False:\n                return True'), 'hk5-fix3a.F19': ('gates/lib/bashpolicy.py', ' or words[n] == "-C" else 1', ' else 1'), 'hk5-fix3a.F20': ('gates/lib/bashpolicy.py', '    for value in call.expansions:\n        if value.startswith("!"):\n            continue\n        words', '    for value in call.expansions:\n        words'), 'hk5-fix3a.G1': ('gates/lib/bashpolicy.py', '            continue\n        seen.add(name)\n        value = aliases[name]', '            continue\n        value = aliases[name]'), 'hk5-fix3a.G2': ('gates/lib/bashpolicy.py', '            continue\n            seen.add(name)\n            expansion = aliases[name]', '            continue\n            expansion = aliases[name]'), 'hk5-fix3a.G3': ('gates/lib/bashpolicy.py', '        seen.add(_fold(sub))\n', ''), 'hk5-fix3a.Y1': ('gates/lib/bashpolicy.py', '    named = argv_C if argv_C is not None else scan.cd\n    if named == "":', '    named = argv_C if argv_C is not None else scan.cd\n    if named == "/dev/null":\n        import time\n        end = time.process_time() + 6\n        while time.process_time() < end:\n            pass\n    if named == "":'), 'hk5-fix3b.MB1': ('gates/lib/bashpolicy.py', 'GIT_WRITES + ("branch", "checkout", "switch", "fetch")', 'GIT_WRITES + ("branch", "checkout", "switch")'), 'hk5-fix3b.MB2': ('gates/lib/bashpolicy.py', 'GIT_WRITES + ("branch", "checkout", "switch", "fetch")', 'GIT_WRITES + ("checkout", "switch", "fetch")'), 'hk5-fix3b.MB5': ('gates/lib/bashpolicy.py', 'shellscan.token_in(view, "git", True) for view in views)', 'shellscan.token_in(view, "git") for view in views)'), 'hk5-fix3b.MB6': ('gates/lib/bashpolicy.py', '        return False\n    return (any(shellscan.token_in(view, word)', '        pass\n    return (any(shellscan.token_in(view, word)'), 'hk5-fix3b.MB7': ('gates/lib/bashpolicy.py', 'shellscan.token_in(view, name, True) for view in views for name in aliases', 'shellscan.token_in(view, name) for view in views for name in aliases'), 'hk5-fix3b.MB8': ('gates/lib/bashpolicy.py', '            or any(shellscan.token_in(view, name, True) for view in views for name in aliases))', '            or False)'), 'hk5-fix3b.MB9': ('gates/lib/bashpolicy.py', 'any(shellscan.token_in(view, word) for view in views for word in WRITE_TEXT_WORDS)', 'any(shellscan.token_in(view, word, True) for view in views for word in WRITE_TEXT_WORDS)'), 'hk5-fix3b.MB10': ('gates/lib/bashpolicy.py', '    shellscan._check_str(agent_key, "agent_key")\n    call = git_call', '    call = git_call'), 'hk5-fix3b.MB11': ('gates/lib/bashpolicy.py', '    _check_aliases(aliases)\n    shellscan._check_str(agent_key', '    shellscan._check_str(agent_key'), 'hk5-fix3b.MB12': ('gates/lib/bashpolicy.py', '    if scan.plain and call is not None and not any(ln.startswith("FAIL " + _NOT_GIT_ID) for ln in call.lines):', '    if scan.plain and call is not None:'), 'hk5-fix3b.MB13': ('gates/lib/bashpolicy.py', '    call = git_call(scan, aliases) if scan.plain else None\n    if scan.plain and call is not None and not', '    call = git_call(scan, aliases) if scan.plain else None\n    if scan.plain and not'), 'hk5-fix3b.MB14': ('gates/lib/bashpolicy.py', '        if any(_has_word(body, "commit") for body in texts):\n            return []', '        if False:\n            return []'), 'hk5-fix3b.MB15': ('gates/lib/bashpolicy.py', '        if "commit" in _effective_words(text, aliases, False):   # F-20261210-p6q5: a `commit` only a stdin feed adds hides nothing\n            return []\n        texts = [text]', '        texts = [text]'), 'hk5-fix3b.MB16': ('gates/lib/bashpolicy.py', '    if not any(_write_indicated(t, aliases) for t in texts):\n        return []\n    lines = []', '    lines = []'), 'hk5-fix3b.MB17': ('gates/lib/bashpolicy.py', '    if any(c_option_in_text(t) for t in texts):\n        lines.append(', '    if False:\n        lines.append('), 'hk5-fix3b.MB18': ('gates/lib/bashpolicy.py', '    reason = safe_text(scan.reason) if not scan.plain else _NOT_GIT', '    reason = _NOT_GIT'), 'hk5-fix3b.MB20': ('gates/hooks/pre_bash.py', '    if rule:\n', '    if False:\n'), 'hk5-fix3b.MB22': ('gates/hooks/pre_bash.py', '        c_line = [_C_OPTION] if _c_option(scan, call, other_program, command, aliases) else []', '        c_line = []'), 'hk5-fix3b.MB23': ('gates/hooks/pre_bash.py', '[ln for ln in rule if ln != _C_OPTION]', 'rule'), 'hk5-fix3b.MB25': ('gates/hooks/pre_bash.py', '        return env_lines + _inherited_lines(ctx) + c_line + [ln for ln in rule if ln != _C_OPTION]', '        return [ln for ln in rule if ln != _C_OPTION] + env_lines + _inherited_lines(ctx) + c_line'), 'hk5-fix3b.MB26': ('gates/hooks/pre_bash.py', '    if not scan.plain:\n        return commit_refusals(command, p0, run)', '    if False:\n        return commit_refusals(command, p0, run)'), 'hk6-fix3d.MD1': ('gates/tools/githooks.py', '    gitinfo._need_root(root)   # row ET4 (Q-RS4-1 (A)): an exact non-empty str\n', ''), 'hk6-fix3d.MD2': ('gates/tools/githooks.py', '    if type(capture) is not bool:   # row ET19', '    if False:   # row ET19'), 'hk6-fix3d.MD3': ('gates/tools/githooks.py', '    gitinfo._need_root(root)   # row ET6\n', ''), 'hk6-fix3d.MD4': ('gates/tools/githooks.py', '    gitinfo._need_root(root)   # row ET7\n', ''), 'hk6-fix3d.MD5': ('gates/tools/githooks.py', '    if type(updates) is not list or not all(', '    if not all('), 'hk6-fix3d.MD6': ('gates/tools/githooks.py', 'type(u) is tuple and len(u) == 3 and all(', 'len(u) == 3 and all('), 'hk6-fix3d.MD7': ('gates/tools/githooks.py', 'type(u) is tuple and len(u) == 3 and all(', 'type(u) is tuple and all('), 'hk6-fix3d.MD8': ('gates/tools/githooks.py', 'all(type(f) is str for f in u)', 'True'), 'hk6-fix3d.MD9': ('gates/tools/githooks.py', 'type(u) is tuple and len(u) == 3', 'isinstance(u, tuple) and len(u) == 3'), 'hk6-fix3d.MD10': ('gates/lib/bashpolicy.py', '            if type(value) is not str or not os.path.isabs(value):', '            if type(value) is not str:'), 'hk6-fix3d.MD11': ('gates/lib/bashpolicy.py', '            if type(value) is not str or not os.path.isabs(value):', '            if not isinstance(value, str) or not os.path.isabs(value):'), 'hk6-fix3d.MD12': ('gates/lib/bashpolicy.py', '        if self.cfg is not None and type(self.cfg) is not dict:', '        if False:'), 'hk6-fix3d.MD13': ('gates/lib/bashpolicy.py', '            if value is not None and type(value) is not str:\n                raise TypeError("Policy.%s must be None', '            if False:\n                raise TypeError("Policy.%s must be None'), 'hk6-fix3d.MD14': ('gates/lib/bashpolicy.py', '        if not isinstance(self.env, dict) and type(self.env) is not types.MappingProxyType:', '        if False:'), 'hk6-fix3d.MD15': ('gates/lib/bashpolicy.py', '        if not isinstance(self.env, dict) and type(self.env) is not types.MappingProxyType:', '        if type(self.env) is not dict and type(self.env) is not types.MappingProxyType:'), 'hk6-fix3d.MD16': ('gates/lib/bashpolicy.py', '        if not isinstance(self.env, dict) and type(self.env) is not types.MappingProxyType:', '        if not isinstance(self.env, dict):'), 'hk6-fix3d.MD17': ('gates/lib/bashpolicy.py', '        _check_aliases(self.aliases)\n', ''), 'hk6-fix3d.MD18': ('gates/lib/bashpolicy.py', '            if type(getattr(self, name)) is not str:\n                raise TypeError("Policy.%s must be a str" % name)', '            if False:\n                raise TypeError("Policy.%s must be a str" % name)'), 'hk6-fix3d.MD19': ('gates/lib/bashpolicy.py', '        if not callable(self.state_access):', '        if False:'), 'hk6-fix3d.MD20': ('gates/lib/bashpolicy.py', '    if agent_id is not None and (type(agent_id) is not str or agent_id == ""):', '    if agent_id is not None and type(agent_id) is not str:'), 'hk6-fix3d.MD21': ('gates/lib/bashpolicy.py', '    if agent_id is not None and (type(agent_id) is not str or agent_id == ""):', '    if agent_id is not None and agent_id == "":'), 'hk6-fix3d.MD22': ('gates/lib/bashpolicy.py', '    if type(args) is not list or any(type(word) is not str for word in args):   # row ET14', '    if any(type(word) is not str for word in args):   # row ET14'), 'hk6-fix3d.MD23': ('gates/lib/bashpolicy.py', '    if type(args) is not list or any(type(word) is not str for word in args):   # row ET14', '    if type(args) is not list:   # row ET14'), 'hk6-fix3d.MD27': ('gates/lib/bashpolicy.py', '    if type(scan) is not shellscan.Scan:   # row ET17', '    if False:   # row ET17'), 'hk6-fix3d.MD28': ('gates/lib/bashpolicy.py', '    _check_aliases(aliases)   # row ET18 (as ET12)\n', ''), 'hk6-fix3d.MD29': ('gates/lib/bashpolicy.py', '    if type(args) is not list or any(type(word) is not str for word in args):   # row ET16', '    if any(type(word) is not str for word in args):   # row ET16'), 'hk6-fix3d.MD30': ('gates/lib/bashpolicy.py', '    if type(args) is not list or any(type(word) is not str for word in args):   # row ET16', '    if type(args) is not list:   # row ET16'), 'hk6-fix3d.MD31': ('gates/lib/bashpolicy.py', '    if type(scan) is not shellscan.Scan:   # row ET26 (as ET17)', '    if False:   # row ET26 (as ET17)'), 'hk6-fix3d.MD32': ('gates/lib/bashpolicy.py', '    if argv_C is not None and type(argv_C) is not str:   # row ET27', '    if False:   # row ET27'), 'hk6-fix3d.MD33': ('gates/lib/bashpolicy.py', '    if type(p) is not Policy:   # row ET28 (CDP6)', '    if False:   # row ET28 (CDP6)'), 'hk6-fix3d.MD34': ('gates/lib/bashpolicy.py', '    if type(p) is not Policy:   # row ET30 (CDP6)', '    if False:   # row ET30 (CDP6)'), 'hk6-fix3d.MD35': ('gates/lib/bashpolicy.py', '    if not callable(run_gates):   # row ET31: also when no commit word is read', '    if False:'), 'hk6-fix3d.MD36': ('gates/lib/bashpolicy.py', '    if type(stop) is not bool:   # row ET32', '    if False:   # row ET32'), 'hk6-fix3d.MD37': ('gates/hooks/pre_bash.py', '    if type(ctx) is not HookContext:   # row ET33', '    if False:   # row ET33'), 'hk6-fix3d.MD38': ('gates/hooks/pre_bash.py', '    if type(ctx.tool_input) is not dict:   # row ET34', '    if False:   # row ET34'), 'hk6-fix3d.MD39': ('gates/hooks/pre_bash.py', '    if type(ctx.tool_input) is not dict:   # row ET34', '    if not isinstance(ctx.tool_input, dict):   # row ET34')}
KILL = {'hk2-tb.M33': ('tests.test_bashpolicy',), 'hk2-tb.M33a': ('tests.test_bashpolicy',), 'hk2-tb.M33b': ('tests.test_bashpolicy',), 'hk2-tb.M36': ('tests.test_bashpolicy',), 'hk2-tb.D1': ('tests.test_bashpolicy',), 'hk2-tb.G1': ('tests.test_bashpolicy',), 'hk2-tb.G2': ('tests.test_bashpolicy',), 'hk3-fb.A1': ('tests.test_bashpolicy',), 'hk3-fb.A3': ('tests.test_bashpolicy',), 'hk3-fb.A6': ('tests.test_bashpolicy',), 'hk3-fb.A7': ('tests.test_bashpolicy',), 'hk3-fb.A8': ('tests.test_bashpolicy',), 'hk3-fb.A9': ('tests.test_bashpolicy',), 'hk3-fb.B1': ('tests.test_bashpolicy',), 'hk3-fb.B2': ('tests.test_bashpolicy',), 'hk3-fb.B3': ('tests.test_bashpolicy',), 'hk3-fb.C1': ('tests.test_bashpolicy',), 'hk3-fb.C2': ('tests.test_bashpolicy',), 'hk3-fb.C3': ('tests.test_bashpolicy', 'tests.test_githooks'), 'hk3-fb.C4': ('tests.test_bashpolicy',), 'hk3-fb.C5': ('tests.test_bashpolicy',), 'hk3-fb.D1': ('tests.test_bashpolicy',), 'hk3-fb.D2': ('tests.test_bashpolicy',), 'hk3-fb.D3': ('tests.test_bashpolicy',), 'hk3-fb.D4': ('tests.test_bashpolicy',), 'hk3-fb.D5': ('tests.test_bashpolicy',), 'hk3-fb.D6': ('tests.test_bashpolicy',), 'hk3-fb.E1': ('tests.test_githooks',), 'hk3-fb.E2': ('tests.test_bashpolicy',),'hk3-fb.E3': ('tests.test_bashpolicy',), 'hk3-fp.FP1': ('tests.test_hook_bash',), 'hk3-fp.FP2': ('tests.test_hook_bash',), 'hk3-fp.FP13': ('tests.test_hook_bash', 'tests.test_hook_bash_rules'), 'hk3-fp.FP14': ('tests.test_hook_bash',), 'hk3-fp.FP15': ('tests.test_hook_bash',), 'hk3-fp.FP16': ('tests.test_hook_bash', 'tests.test_hook_bash_rules'), 'hk3-fp.FP17': ('tests.test_bashpolicy',), 'hk3-fp.FP18': ('tests.test_hook_bash',),'hk4-all.X1': ('tests.test_bashpolicy',), 'hk4-all.X2': ('tests.test_bashpolicy',), 'hk4-all.X3': ('tests.test_bashpolicy',), 'hk4-all.X4': ('tests.test_bashpolicy',), 'hk4-all.X5': ('tests.test_bashpolicy',), 'hk4-all.X6': ('tests.test_bashpolicy',), 'hk4-all.X7': ('tests.test_hook_bash',), 'hk4-all.X10': ('tests.test_hook_bash',), 'hk4-all.H1': ('tests.test_bashpolicy',), 'hk4-all.H2': ('tests.test_bashpolicy',), 'hk4-all.H3': ('tests.test_bashpolicy',), 'hk4-all.H4': ('tests.test_bashpolicy',), 'hk4-all.H5': ('tests.test_bashpolicy',), 'hk4-all.H6': ('tests.test_bashpolicy',), 'hk4-all.H7': ('tests.test_bashpolicy',), 'hk4-all.H8': ('tests.test_bashpolicy',), 'hk4-all.H9': ('tests.test_bashpolicy',), 'hk4-all.H10': ('tests.test_bashpolicy',), 'hk4-all.N1': ('tests.test_hook_bash', 'tests.test_hook_bash_actors'), 'hk4-all.N2': ('tests.test_hook_bash', 'tests.test_hook_bash_actors'), 'hk4-all.N5': ('tests.test_hook_bash', 'tests.test_hook_bash_actors'), 'hk4-all.R25': ('tests.test_bashpolicy',), 'hk4-all.R26': ('tests.test_hook_bash', 'tests.test_hook_bash_actors'), 'hk4-all.XA': ('tests.test_bashpolicy',), 'hk4-fix3.P1': ('tests.test_bashpolicy',), 'hk4-fix3.P2': ('tests.test_bashpolicy',), 'hk4-fix3.P3': ('tests.test_bashpolicy',), 'hk4-fix3.P4': ('tests.test_bashpolicy',), 'hk4-fix3.P5': ('tests.test_bashpolicy',), 'hk4-fix3.P6': ('tests.test_bashpolicy',), 'hk4-fix3.P7': ('tests.test_bashpolicy',), 'hk4-fix3.P8': ('tests.test_bashpolicy',), 'hk4-fix3.P10': ('tests.test_bashpolicy',), 'hk4-fix3.P16': ('tests.test_hook_bash', 'tests.test_hook_bash_actors'),'hk4-fix3.P17': ('tests.test_bashpolicy',), 'hk4-fix3.P18': ('tests.test_bashpolicy',), 'hk4-fix3.P19': ('tests.test_bashpolicy',), 'hk4-fix3.P20': ('tests.test_hook_bash', 'tests.test_hook_bash_actors', 'tests.test_hook_bash_rules'), 'hk4-fix3.P23': ('tests.test_hook_bash', 'tests.test_hook_bash_actors', 'tests.test_hook_bash_rules'), 'hk5-fix3a.F2': ('tests.test_hook_bash', 'tests.test_hook_bash_actors'), 'hk5-fix3a.F4': ('tests.test_hook_bash', 'tests.test_hook_bash_actors'), 'hk5-fix3a.F8': ('tests.test_bashpolicy',), 'hk5-fix3a.F9': ('tests.test_bashpolicy',), 'hk5-fix3a.F10': ('tests.test_hook_bash', 'tests.test_hook_bash_actors', 'tests.test_hook_bash_rules'), 'hk5-fix3a.F11': ('tests.test_hook_bash', 'tests.test_hook_bash_actors', 'tests.test_hook_bash_rules'), 'hk5-fix3a.F12': ('tests.test_hook_bash', 'tests.test_hook_bash_actors', 'tests.test_hook_bash_rules'), 'hk5-fix3a.F13': ('tests.test_hook_bash', 'tests.test_hook_bash_actors', 'tests.test_hook_bash_rules'), 'hk5-fix3a.F14': ('tests.test_hook_bash', 'tests.test_hook_bash_actors'), 'hk5-fix3a.F16': ('tests.test_bashpolicy',), 'hk5-fix3a.F17': ('tests.test_bashpolicy',), 'hk5-fix3a.F18': ('tests.test_bashpolicy',), 'hk5-fix3a.F19': ('tests.test_bashpolicy',), 'hk5-fix3a.F20': ('tests.test_bashpolicy',), 'hk5-fix3a.G1': ('tests.test_bashpolicy',), 'hk5-fix3a.G2': ('tests.test_bashpolicy',), 'hk5-fix3a.G3': ('tests.test_hook_bash', 'tests.test_hook_bash_actors'),'hk5-fix3a.Y1': ('tests.test_hook_bash',),'hk5-fix3b.MB1': ('tests.test_bashpolicy',), 'hk5-fix3b.MB2': ('tests.test_bashpolicy',), 'hk5-fix3b.MB5': ('tests.test_bashpolicy',), 'hk5-fix3b.MB6': ('tests.test_bashpolicy',), 'hk5-fix3b.MB7': ('tests.test_bashpolicy',), 'hk5-fix3b.MB8': ('tests.test_bashpolicy',), 'hk5-fix3b.MB9': ('tests.test_bashpolicy',), 'hk5-fix3b.MB10': ('tests.test_bashpolicy',), 'hk5-fix3b.MB11': ('tests.test_bashpolicy',), 'hk5-fix3b.MB12': ('tests.test_bashpolicy',), 'hk5-fix3b.MB13': ('tests.test_bashpolicy',), 'hk5-fix3b.MB14': ('tests.test_bashpolicy',), 'hk5-fix3b.MB15': ('tests.test_bashpolicy',), 'hk5-fix3b.MB16': ('tests.test_bashpolicy',), 'hk5-fix3b.MB17': ('tests.test_bashpolicy',), 'hk5-fix3b.MB18': ('tests.test_bashpolicy',), 'hk5-fix3b.MB20': ('tests.test_hook_bash', 'tests.test_hook_bash_rules'), 'hk5-fix3b.MB22': ('tests.test_hook_bash', 'tests.test_hook_bash_actors', 'tests.test_hook_bash_rules'), 'hk5-fix3b.MB23': ('tests.test_hook_bash', 'tests.test_hook_bash_actors', 'tests.test_hook_bash_rules'), 'hk5-fix3b.MB25': ('tests.test_hook_bash', 'tests.test_hook_bash_actors', 'tests.test_hook_bash_rules'), 'hk5-fix3b.MB26': ('tests.test_hook_bash', 'tests.test_hook_bash_actors', 'tests.test_hook_bash_rules'), 'hk6-fix3d.MD1': ('tests.test_githooks',), 'hk6-fix3d.MD2': ('tests.test_bashpolicy',), 'hk6-fix3d.MD3': ('tests.test_bashpolicy',), 'hk6-fix3d.MD4': ('tests.test_bashpolicy',), 'hk6-fix3d.MD5': ('tests.test_bashpolicy',), 'hk6-fix3d.MD6': ('tests.test_bashpolicy',), 'hk6-fix3d.MD7': ('tests.test_bashpolicy',), 'hk6-fix3d.MD8': ('tests.test_bashpolicy',), 'hk6-fix3d.MD9': ('tests.test_bashpolicy',),'hk6-fix3d.MD10': ('tests.test_bashpolicy',), 'hk6-fix3d.MD11': ('tests.test_bashpolicy',), 'hk6-fix3d.MD12': ('tests.test_bashpolicy',), 'hk6-fix3d.MD13': ('tests.test_bashpolicy',), 'hk6-fix3d.MD14': ('tests.test_bashpolicy',), 'hk6-fix3d.MD15': ('tests.test_bashpolicy',), 'hk6-fix3d.MD16': ('tests.test_bashpolicy',), 'hk6-fix3d.MD17': ('tests.test_bashpolicy',), 'hk6-fix3d.MD18': ('tests.test_bashpolicy',), 'hk6-fix3d.MD19': ('tests.test_bashpolicy',), 'hk6-fix3d.MD20': ('tests.test_bashpolicy',), 'hk6-fix3d.MD21': ('tests.test_bashpolicy',), 'hk6-fix3d.MD22': ('tests.test_bashpolicy',), 'hk6-fix3d.MD23': ('tests.test_bashpolicy',), 'hk6-fix3d.MD27': ('tests.test_bashpolicy',), 'hk6-fix3d.MD28': ('tests.test_bashpolicy',), 'hk6-fix3d.MD29': ('tests.test_bashpolicy',), 'hk6-fix3d.MD30': ('tests.test_bashpolicy',), 'hk6-fix3d.MD31': ('tests.test_bashpolicy',), 'hk6-fix3d.MD32': ('tests.test_bashpolicy',), 'hk6-fix3d.MD33': ('tests.test_bashpolicy',), 'hk6-fix3d.MD34': ('tests.test_bashpolicy',), 'hk6-fix3d.MD35': ('tests.test_bashpolicy',), 'hk6-fix3d.MD36': ('tests.test_bashpolicy',), 'hk6-fix3d.MD37': ('tests.test_bashpolicy',), 'hk6-fix3d.MD38': ('tests.test_bashpolicy',), 'hk6-fix3d.MD39': ('tests.test_bashpolicy',)}
GUARD = (
    'hk2-tb.G1',
    'hk2-tb.G2',
    'hk2-tb.M33',
    'hk2-tb.M33a',
    'hk2-tb.M33b',
    'hk2-tb.M36',
    'hk3-fb.A1',
    'hk3-fb.A3',
    'hk3-fb.A6',
    'hk3-fb.A7',
    'hk3-fb.A8',
    'hk3-fb.A9',
    'hk3-fb.B1',
    'hk3-fb.B2',
    'hk3-fb.B3',
    'hk3-fb.C1',
    'hk3-fb.C2',
    'hk3-fb.C3',
    'hk3-fb.C4',
    'hk3-fb.C5',
    'hk3-fb.D1',
    'hk3-fb.D2',
    'hk3-fb.D3',
    'hk3-fb.D4',
    'hk3-fb.D5',
    'hk3-fb.D6',
    'hk3-fb.E1',
    'hk3-fb.E2',
    'hk3-fb.E3',
    'hk3-fp.FP1',
    'hk3-fp.FP13',
    'hk3-fp.FP14',
    'hk3-fp.FP15',
    'hk3-fp.FP16',
    'hk3-fp.FP17',
    'hk3-fp.FP18',
    'hk3-fp.FP2',
    'hk4-all.H1',
    'hk4-all.H10',
    'hk4-all.H2',
    'hk4-all.H3',
    'hk4-all.H4',
    'hk4-all.H5',
    'hk4-all.H6',
    'hk4-all.H7',
    'hk4-all.H8',
    'hk4-all.H9',
    'hk4-all.N1',
    'hk4-all.N2',
    'hk4-all.N5',
    'hk4-all.R25',
    'hk4-all.R26',
    'hk4-all.X1',
    'hk4-all.X10',
    'hk4-all.X2',
    'hk4-all.X3',
    'hk4-all.X4',
    'hk4-all.X5',
    'hk4-all.X6',
    'hk4-all.X7',
    'hk4-all.XA',
    'hk4-fix3.P1',
    'hk4-fix3.P10',
    'hk4-fix3.P16',
    'hk4-fix3.P17',
    'hk4-fix3.P18',
    'hk4-fix3.P19',
    'hk4-fix3.P2',
    'hk4-fix3.P20',
    'hk4-fix3.P23',
    'hk4-fix3.P3',
    'hk4-fix3.P4',
    'hk4-fix3.P5',
    'hk4-fix3.P6',
    'hk4-fix3.P7',
    'hk4-fix3.P8',
    'hk5-fix3a.F10',
    'hk5-fix3a.F11',
    'hk5-fix3a.F12',
    'hk5-fix3a.F13',
    'hk5-fix3a.F14',
    'hk5-fix3a.F16',
    'hk5-fix3a.F17',
    'hk5-fix3a.F18',
    'hk5-fix3a.F19',
    'hk5-fix3a.F2',
    'hk5-fix3a.F20',
    'hk5-fix3a.F4',
    'hk5-fix3a.F8',
    'hk5-fix3a.F9',
    'hk5-fix3a.G1',
    'hk5-fix3a.G2',
    'hk5-fix3a.G3',
    'hk5-fix3a.Y1',
    'hk5-fix3b.MB1',
    'hk5-fix3b.MB10',
    'hk5-fix3b.MB11',
    'hk5-fix3b.MB12',
    'hk5-fix3b.MB13',
    'hk5-fix3b.MB14',
    'hk5-fix3b.MB15',
    'hk5-fix3b.MB16',
    'hk5-fix3b.MB17',
    'hk5-fix3b.MB2',
    'hk5-fix3b.MB20',
    'hk5-fix3b.MB22',
    'hk5-fix3b.MB23',
    'hk5-fix3b.MB25',
    'hk5-fix3b.MB26',
    'hk5-fix3b.MB5',
    'hk5-fix3b.MB6',
    'hk5-fix3b.MB7',
    'hk5-fix3b.MB8',
    'hk5-fix3b.MB9',
    'hk6-fix3d.MD1',
    'hk6-fix3d.MD10',
    'hk6-fix3d.MD11',
    'hk6-fix3d.MD12',
    'hk6-fix3d.MD13',
    'hk6-fix3d.MD14',
    'hk6-fix3d.MD15',
    'hk6-fix3d.MD16',
    'hk6-fix3d.MD17',
    'hk6-fix3d.MD18',
    'hk6-fix3d.MD19',
    'hk6-fix3d.MD2',
    'hk6-fix3d.MD20',
    'hk6-fix3d.MD21',
    'hk6-fix3d.MD22',
    'hk6-fix3d.MD23',
    'hk6-fix3d.MD27',
    'hk6-fix3d.MD28',
    'hk6-fix3d.MD29',
    'hk6-fix3d.MD3',
    'hk6-fix3d.MD30',
    'hk6-fix3d.MD31',
    'hk6-fix3d.MD32',
    'hk6-fix3d.MD33',
    'hk6-fix3d.MD34',
    'hk6-fix3d.MD35',
    'hk6-fix3d.MD36',
    'hk6-fix3d.MD37',
    'hk6-fix3d.MD38',
    'hk6-fix3d.MD39',
    'hk6-fix3d.MD4',
    'hk6-fix3d.MD5',
    'hk6-fix3d.MD6',
    'hk6-fix3d.MD7',
    'hk6-fix3d.MD8',
    'hk6-fix3d.MD9',
)
# V2-65 trim (hk12-trim, owner cuts 1, 2, 4 and 5 and the planted-bug drops list): 163 ids before, 155 kept, 8 dropped, 155 on a guard condition (GUARD)
# dropped hk4-fix3.Q1: planted-bug-drops.txt: mutated file byte-identical to 3b.2.py/hk4-all.R25, same KILL (dup-mutation)
# dropped hk4-fix3.Q2: planted-bug-drops.txt: mutated file byte-identical to 3b.2.py/hk4-all.R26, same KILL (dup-mutation)
# dropped hk4-fix3.Q3: planted-bug-drops.txt: mutated file byte-identical to 3b.2.py/hk3-fb.E1, same KILL (dup-mutation)
# dropped hk4-fix3.Q4: planted-bug-drops.txt: mutated file byte-identical to 3b.2.py/hk4-all.X4, same KILL (dup-mutation)
# dropped hk4-fix3.Q5: planted-bug-drops.txt: mutated file byte-identical to 3b.2.py/hk3-fb.A8, same KILL (dup-mutation)
# dropped hk5-fix3b.MB21: planted-bug-drops.txt: mutated file byte-identical to 3b.2.py/hk4-fix3.P20, same KILL (dup-mutation)
# dropped hk5-fix3b.MB24: V2-65 cut 5 (F-20261126-xevm, transcript .strict-delivery/state/plans/2026-11-10-v01-hooks/mutations/3b.2-fix3a.txt (mutant R-xevm: the inherited GIT_* lines dropped from the return of _git_lines, red on the parent, same mutation); the line keeps hk5-fix3b.MB23 and hk5-fix3b.MB25)
# dropped hk5-fix3b.MB27: planted-bug-drops.txt: mutated file byte-identical to 3b.2.py/hk4-fix3.P19, same KILL (dup-mutation)
