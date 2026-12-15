# CI mutant table of Task L2.1a (gate pr-body, gates/lib/prbody.py, gates/gate_pr_body.py) and its fix rounds, stream-common :73.
# Built from residual/L2.1a-mutants.py (233 ids) and residual/L2.1a-fix-r1-mutants.py (37 ids): 270 ids, 190 of them below, 80 left
# out, plus 5 refusal-order ids (RO-, F-20261128-2jhf) below: 195 ids in all.
# Keys use "-" for ":" (the CI id grammar). Left out (each id is in the two residual tables), with the reason:
#  - tests/test_*.py lines: none are mutated (owner Q-RS9-1, 2026-11-28); a new test's strength is shown by red-on-parent.
#  - EQUIVALENT (8, each with its reason): X:pb22.52.const (a return annotation); H:pb43.46.const, A:gp33.66.const,
#    H:gp51.63.const, FG:hp154.74.const (only the exception chain changes); T:pb111.34.arg, T:pb111.38.const (a whole-token hit
#    cannot start inside the previous hit, so a step of 2 or 3 loses none); FG:hp155.37.const (the text is ASCII).
#  - EXCLUDED (the refusal guard of fixture_gitconfig in tests/helpers.py, shown by red-on-parent): X:hp144.7.cmp, X:hp144.12.arg,
#    FG:hp146.26.const, FG:hp147.33.arg, FG:hp148.7.or, FG:hp148.25.arg, FG:hp148.34.or, FG:hp148.49.cmp, FG:hp148.49.or,
#    FG:hp148.58.const, FG:hp148.63.const, FG:hp152.27.arg, FG:hp152.41.flag, FG:hp152.54.flag, FG:hp152.66.flag, and of the
#    fix round R1-FG-hp152.18.cmp, R1-FG-hp152.18.const, R1-FG-hp153.7.cond, R1-FG-hp155.24.arg, R1-FG-hp156.15.exc,
#    R1-FG-hp157.12.body, R1-FG-hp157.26.const, R1-FG-hp158.7.cond, R1-FG-hp159.38.arg, R1-FG-hp159.38.const, R1-FG-hp160.46.arg,
#    R1-FG-hp168.11.exc, R1-FG-hp169.8.body.
#  - other guards or refusals of tests/helpers.py (type refusal and its messages, FixtureGitConfigRefused messages, the setUp
#    GIT_CONFIG_GLOBAL setting, the setUp pops of GIT_CONFIG_* and their names; shown by red-on-parent): X:hp145.24.arg,
#    X:hp145.24.const, X:hp145.67.arg, FG:hp149.38.arg, FG:hp149.38.const, FG:hp154.38.arg, FG:hp154.38.const, B:hp176.12.const,
#    B:hp176.51.arg, R1-B-hp131.24.const, R1-B-hp131.44.const, R1-B-hp131.69.const, R1-B-hp132.29.const, R1-B-hp132.48.const,
#    R1-B-hp198.25.arg, R1-B-hp199.15.cmp, R1-B-hp199.15.or, R1-B-hp199.47.or, R1-B-hp199.63.arg, R1-B-hp200.31.arg.
#  - extra string ids of a message that already has one (the .const id stays): A:gp33.24.arg, H:gp51.24.arg, E:gp55.17.arg,
#    T:gp61.17.arg, T:gp61.50.arg, X:gp69.24.arg, X:pb24.24.arg, S:pb59.24.arg, R1-A-gp33.8.body, R1-H-gp51.8.body,
#    R1-H-pb55.8.body.
#  - same old and new text as a kept id: E:gp55.58.const (as E-gp55.46.arg), R1-H-pb43.8.body (as H-pb43.24.arg).
#  - main's own lines (stream-common :76): the 11 non-guard ids of tests/helpers.py fixture_gitconfig and GITCONFIG_TEXT, whose
#    lines are, after the update from main 7c37b9f (PR #52, which owns GITCONFIG_TEXT, FixtureGitConfigRefused and fixture_gitconfig
#    byte for byte as of 2db53c5), no longer in this branch's diff (git diff origin/main...HEAD): B:hp131.17.const, PM:hp150.24.arg,
#    FG:hp150.32.const, PM:hp152.21.arg, FG:hp152.27.flag, FG:hp152.82.flag, FG:hp152.96.const, FG:hp155.19.arg, FG:hp155.23.const,
#    FG:hp155.54.const, FG:hp156.17.arg. The branch's one change to that function (the NUL and lone-surrogate refusal of
#    F-20261128-rmpn) is a guard: its ids are in the EXCLUDED list above.
#  - EQUIVALENT swaps of two adjacent steps of check in gates/gate_pr_body.py (a refusal-order mutant that cannot change the
#    output is dropped, stream-common :70): `path is None` with `path == ""` and `path == ""` with `path == "-"` (the three
#    conditions are mutually exclusive, so each input meets one of them in either order); `prbody.read_raw` with
#    `res = Result("pr-body")`, `res = Result("pr-body")` with `prbody.text_problems(raw)` (Result() reads no state and no step
#    reads res); the placeholder fail loop with `if not by_line: res.passed(...)` (the loop runs only when by_line is not empty).
# Refusal-order ids (F-20261128-2jhf): RO-gp44-46 swaps the `-` check with the root check, RO-gp46-47 the root check with the
# config load, RO-gp47-51 the config load with the read, RO-gp53-59 the text check with the placeholder scan (killed by a file that
# is not UTF-8), RO-gp58-61 the placeholder scan with the fail loop. Each reorders a refusal, so each runs only here (CI), never
# locally; each is killed by tests.test_gate_pr_body test_input_order_with_two_faults or a placeholder test.
# Anchored at the merge head of the update from main 7c37b9f: every old text occurs exactly once there (read-only check with
# tests.ci_mutants' own functions); no id needed re-anchoring (the update moved no gates/ line).
# The R1- ids on gates/ lines include the except clauses (F-20261128-v475); they remove, reorder or weaken a refusal and run only here.
M = {
    'R-gp73.3.cmp': ('gates/gate_pr_body.py', 'if __name__ == "__main__":', 'if __name__ != "__main__":'),
}
KILL = {
    'R-gp73.3.cmp': ('tests.test_gate_pr_body',),
}
# dropped A-gp21.18.const: proven ef85f9ef, owner 3b / V2-64
# dropped A-gp22.19.const: proven ef85f9ef, owner 3b / V2-64
# dropped A-gp22.42.const: proven ef85f9ef, owner 3b / V2-64
# dropped A-gp22.55.arg: proven e8a238e6, owner 3b / V2-64
# dropped A-gp22.67.const: proven ef85f9ef, owner 3b / V2-64
# dropped A-gp23.24.arg: proven e8a238e6, owner 3b / V2-64
# dropped A-gp27.22.cmp: proven ef85f9ef, owner 3b / V2-64
# dropped A-gp27.37.const: proven ef85f9ef, owner 3b / V2-64
# dropped A-gp29.25.arg: proven ef85f9ef, owner 3b / V2-64
# dropped A-gp33.24.const: proven ef85f9ef, owner 3b / V2-64
# dropped A-gp38.15.arg: proven e8a238e6, owner 3b / V2-64
# dropped A-gp40.15.const: proven e8a238e6, owner 3b / V2-64
# dropped A-gp40.7.cmp: proven e8a238e6, owner 3b / V2-64
# dropped A-gp41.24.const: proven ef85f9ef, owner 3b / V2-64
# dropped A-gp42.15.const: proven ef85f9ef, owner 3b / V2-64
# dropped A-gp42.7.cmp: proven ef85f9ef, owner 3b / V2-64
# dropped A-gp43.24.const: proven ef85f9ef, owner 3b / V2-64
# dropped A-gp44.15.const: proven ef85f9ef, owner 3b / V2-64
# dropped A-gp44.7.cmp: proven ef85f9ef, owner 3b / V2-64
# dropped A-gp45.24.const: proven ef85f9ef, owner 3b / V2-64
# dropped A-gp46.17.arg: proven ef85f9ef, owner 3b / V2-64
# dropped A-gp47.16.arg: proven e8a238e6, owner 3b / V2-64
# dropped A-gp52.17.const: proven ef85f9ef, owner 3b / V2-64
# dropped A-gp70.20.const: proven ef85f9ef, owner 3b / V2-64
# dropped A-gp70.31.arg: proven ef85f9ef, owner 3b / V2-64
# dropped A-gp70.38.arg: proven ef85f9ef, owner 3b / V2-64
# dropped E-gp53.36.arg: proven ef85f9ef, owner 3b / V2-64
# dropped E-gp54.7.cond: proven ef85f9ef, owner 3b / V2-64
# dropped E-gp55.17.const: proven ef85f9ef, owner 3b / V2-64
# dropped E-gp55.39.const: proven ef85f9ef, owner 3b / V2-64
# dropped E-gp55.42.const: proven ef85f9ef, owner 3b / V2-64
# dropped E-gp55.46.arg: proven ef85f9ef, owner 3b / V2-64
# dropped E-gp55.55.const: proven ef85f9ef, owner 3b / V2-64
# dropped E-gp58.47.arg: proven e8a238e6, owner 3b / V2-64
# dropped E-gp58.58.const: proven ef85f9ef, owner 3b / V2-64
# dropped E-pb18.22.const: proven e8a238e6, owner 3b / V2-64
# dropped E-pb19.7.const: proven ef85f9ef, owner 3b / V2-64
# dropped E-pb65.21.const: proven ef85f9ef, owner 3b / V2-64
# dropped E-pb65.28.const: proven e8a238e6, owner 3b / V2-64
# dropped E-pb65.31.arg: proven e8a238e6, owner 3b / V2-64
# dropped E-pb65.40.const: proven ef85f9ef, owner 3b / V2-64
# dropped E-pb73.19.const: proven ef85f9ef, owner 3b / V2-64
# dropped E-pb75.17.const: proven ef85f9ef, owner 3b / V2-64
# dropped E-pb75.29.const: proven ef85f9ef, owner 3b / V2-64
# dropped E-pb76.22.arg: proven e8a238e6, owner 3b / V2-64
# dropped E-pb76.7.cond: proven ef85f9ef, owner 3b / V2-64
# dropped E-pb77.17.const: proven ef85f9ef, owner 3b / V2-64
# dropped E-pb77.29.const: proven ef85f9ef, owner 3b / V2-64
# dropped E-pb78.18.const: proven ef85f9ef, owner 3b / V2-64
# dropped E-pb79.13.const: proven ef85f9ef, owner 3b / V2-64
# dropped E-pb79.7.cmp: proven ef85f9ef, owner 3b / V2-64
# dropped E-pb80.17.const: proven ef85f9ef, owner 3b / V2-64
# dropped E-pb80.32.const: proven ef85f9ef, owner 3b / V2-64
# dropped E-pb80.56.arg: proven ef85f9ef, owner 3b / V2-64
# dropped E-pb80.61.arg: proven ef85f9ef, owner 3b / V2-64
# dropped E-pb81.26.arg: proven ef85f9ef, owner 3b / V2-64
# dropped E-pb82.18.const: proven ef85f9ef, owner 3b / V2-64
# dropped E-pb82.7.cmp: proven ef85f9ef, owner 3b / V2-64
# dropped E-pb83.17.const: proven ef85f9ef, owner 3b / V2-64
# dropped E-pb83.29.const: proven ef85f9ef, owner 3b / V2-64
# dropped E-pb83.94.arg: proven ef85f9ef, owner 3b / V2-64
# dropped E-pb83.99.arg: proven ef85f9ef, owner 3b / V2-64
# dropped E-pb84.21.const: proven ef85f9ef, owner 3b / V2-64
# dropped E-pb84.7.cond: proven e8a238e6, owner 3b / V2-64
# dropped E-pb85.17.const: proven ef85f9ef, owner 3b / V2-64
# dropped E-pb85.26.const: proven ef85f9ef, owner 3b / V2-64
# dropped H-gp49.30.arg: proven ef85f9ef, owner 3b / V2-64
# dropped H-gp51.24.const: proven ef85f9ef, owner 3b / V2-64
# dropped H-pb28.19.arg: proven e8a238e6, owner 3b / V2-64
# dropped H-pb28.22.const: proven ef85f9ef, owner 3b / V2-64
# dropped H-pb28.31.const: proven ef85f9ef, owner 3b / V2-64
# dropped H-pb29.7.cmp: proven e8a238e6, owner 3b / V2-64
# dropped H-pb30.15.const: proven ef85f9ef, owner 3b / V2-64
# dropped H-pb31.7.cmp: proven ef85f9ef, owner 3b / V2-64
# dropped H-pb32.15.const: proven e8a238e6, owner 3b / V2-64
# dropped H-pb33.11.const: proven ef85f9ef, owner 3b / V2-64
# dropped H-pb41.27.arg: proven ef85f9ef, owner 3b / V2-64
# dropped H-pb41.27.flag: proven e8a238e6, owner 3b / V2-64
# dropped H-pb41.41.flag: proven e8a238e6, owner 3b / V2-64
# dropped H-pb41.57.flag: proven e8a238e6, owner 3b / V2-64
# dropped H-pb41.73.flag: proven e8a238e6, owner 3b / V2-64
# dropped H-pb43.24.arg: proven ef85f9ef, owner 3b / V2-64
# dropped H-pb43.37.arg: proven ef85f9ef, owner 3b / V2-64
# dropped H-pb45.11.cond: proven e8a238e6, owner 3b / V2-64
# dropped H-pb46.28.const: proven ef85f9ef, owner 3b / V2-64
# dropped H-pb49.28.arg: proven ef85f9ef, owner 3b / V2-64
# dropped H-pb55.24.const: proven ef85f9ef, owner 3b / V2-64
# dropped H-pb55.43.const: proven ef85f9ef, owner 3b / V2-64
# dropped PM-pb41.21.arg: proven e8a238e6, owner 3b / V2-64
# dropped PM-pb45.28.arg: proven ef85f9ef, owner 3b / V2-64
# dropped PM-pb45.37.arg: proven ef85f9ef, owner 3b / V2-64
# dropped PM-pb57.17.arg: proven ef85f9ef, owner 3b / V2-64
# dropped R-gp73.15.const: proven ef85f9ef, owner 3b / V2-64
# dropped R-gp74.13.arg: proven ef85f9ef, owner 3b / V2-64
# dropped R1-A-gp30.11.exc: proven ef85f9ef, owner 3b / V2-64
# dropped R1-A-gp31.8.body: proven ef85f9ef, owner 3b / V2-64
# dropped R1-A-gp32.11.exc: proven ef85f9ef, owner 3b / V2-64
# dropped R1-E-pb74.11.exc: proven ef85f9ef, owner 3b / V2-64
# dropped R1-E-pb75.8.body: proven e8a238e6, owner 3b / V2-64
# dropped R1-H-gp50.11.exc: proven ef85f9ef, owner 3b / V2-64
# dropped R1-H-pb42.12.exc: proven ef85f9ef, owner 3b / V2-64
# dropped R1-H-pb42.21.exc: proven e8a238e6, owner 3b / V2-64
# dropped R1-H-pb54.11.exc: proven ef85f9ef, owner 3b / V2-64
# dropped RO-gp44-46.swap: proven ef85f9ef, owner 3b / V2-64
# dropped RO-gp46-47.swap: proven ef85f9ef, owner 3b / V2-64
# dropped RO-gp47-51.swap: proven ef85f9ef, owner 3b / V2-64
# dropped RO-gp53-59.swap: proven e8a238e6, owner 3b / V2-64
# dropped RO-gp58-61.swap: proven e8a238e6, owner 3b / V2-64
# dropped S-pb14.12.const: proven ef85f9ef, owner 3b / V2-64
# dropped S-pb47.27.const: proven e8a238e6, owner 3b / V2-64
# dropped S-pb48.14.cmp: proven ef85f9ef, owner 3b / V2-64
# dropped S-pb49.32.arg: proven ef85f9ef, owner 3b / V2-64
# dropped S-pb49.44.const: proven ef85f9ef, owner 3b / V2-64
# dropped S-pb50.15.cond: proven ef85f9ef, owner 3b / V2-64
# dropped S-pb52.26.arg: proven ef85f9ef, owner 3b / V2-64
# dropped S-pb53.24.arg: proven ef85f9ef, owner 3b / V2-64
# dropped S-pb58.7.cmp: proven ef85f9ef, owner 3b / V2-64
# dropped S-pb59.24.const: proven e8a238e6, owner 3b / V2-64
# dropped S-pb60.11.const: proven ef85f9ef, owner 3b / V2-64
# dropped S-pb60.20.arg: proven ef85f9ef, owner 3b / V2-64
# dropped T-gp59.27.arg: proven e8a238e6, owner 3b / V2-64
# dropped T-gp59.33.arg: proven e8a238e6, owner 3b / V2-64
# dropped T-gp59.44.arg: proven e8a238e6, owner 3b / V2-64
# dropped T-gp60.23.arg: proven ef85f9ef, owner 3b / V2-64
# dropped T-gp61.17.const: proven ef85f9ef, owner 3b / V2-64
# dropped T-gp61.50.const: proven ef85f9ef, owner 3b / V2-64
# dropped T-gp61.60.arg: proven e8a238e6, owner 3b / V2-64
# dropped T-gp62.7.cond: proven ef85f9ef, owner 3b / V2-64
# dropped T-gp63.19.const: proven ef85f9ef, owner 3b / V2-64
# dropped T-pb102.22.arg: proven ef85f9ef, owner 3b / V2-64
# dropped T-pb103.14.cmp: proven e8a238e6, owner 3b / V2-64
# dropped T-pb103.19.const: proven ef85f9ef, owner 3b / V2-64
# dropped T-pb104.25.arg: proven e8a238e6, owner 3b / V2-64
# dropped T-pb105.26.arg: proven ef85f9ef, owner 3b / V2-64
# dropped T-pb105.32.arg: proven ef85f9ef, owner 3b / V2-64
# dropped T-pb105.40.arg: proven e8a238e6, owner 3b / V2-64
# dropped T-pb107.22.arg: proven ef85f9ef, owner 3b / V2-64
# dropped T-pb108.14.cmp: proven e8a238e6, owner 3b / V2-64
# dropped T-pb108.19.const: proven ef85f9ef, owner 3b / V2-64
# dropped T-pb109.15.cond: proven ef85f9ef, owner 3b / V2-64
# dropped T-pb109.24.arg: proven ef85f9ef, owner 3b / V2-64
# dropped T-pb109.30.arg: proven e8a238e6, owner 3b / V2-64
# dropped T-pb109.33.arg: proven ef85f9ef, owner 3b / V2-64
# dropped T-pb110.29.arg: proven ef85f9ef, owner 3b / V2-64
# dropped T-pb111.26.arg: proven e8a238e6, owner 3b / V2-64
# dropped T-pb113.24.const: proven ef85f9ef, owner 3b / V2-64
# dropped T-pb113.30.const: proven ef85f9ef, owner 3b / V2-64
# dropped T-pb113.33.arg: proven ef85f9ef, owner 3b / V2-64
# dropped T-pb113.38.const: proven ef85f9ef, owner 3b / V2-64
# dropped T-pb15.11.const: proven ef85f9ef, owner 3b / V2-64
# dropped T-pb15.18.const: proven ef85f9ef, owner 3b / V2-64
# dropped T-pb16.15.const: proven e8a238e6, owner 3b / V2-64
# dropped T-pb16.9.const: proven ef85f9ef, owner 3b / V2-64
# dropped T-pb17.25.const: proven ef85f9ef, owner 3b / V2-64
# dropped T-pb91.26.const: proven e8a238e6, owner 3b / V2-64
# dropped T-pb91.32.cmp: proven e8a238e6, owner 3b / V2-64
# dropped T-pb91.40.const: proven ef85f9ef, owner 3b / V2-64
# dropped T-pb91.47.const: proven e8a238e6, owner 3b / V2-64
# dropped T-pb92.29.arg: proven e8a238e6, owner 3b / V2-64
# dropped T-pb92.40.cmp: proven ef85f9ef, owner 3b / V2-64
# dropped T-pb92.52.arg: proven ef85f9ef, owner 3b / V2-64
# dropped T-pb92.65.arg: proven ef85f9ef, owner 3b / V2-64
# dropped T-pb92.76.const: proven ef85f9ef, owner 3b / V2-64
# dropped T-pb93.11.and: proven ef85f9ef, owner 3b / V2-64
# dropped T-pb93.11.cmp: proven ef85f9ef, owner 3b / V2-64
# dropped T-pb93.42.and: proven e8a238e6, owner 3b / V2-64
# dropped T-pb93.42.cmp: proven ef85f9ef, owner 3b / V2-64
# dropped X-gp67.14.const: proven ef85f9ef, owner 3b / V2-64
# dropped X-gp68.19.const: proven ef85f9ef, owner 3b / V2-64
# dropped X-gp68.29.and: proven e8a238e6, owner 3b / V2-64
# dropped X-gp68.29.cmp: proven e8a238e6, owner 3b / V2-64
# dropped X-gp68.29.or: proven ef85f9ef, owner 3b / V2-64
# dropped X-gp68.34.arg: proven ef85f9ef, owner 3b / V2-64
# dropped X-gp68.55.or: proven ef85f9ef, owner 3b / V2-64
# dropped X-gp68.58.arg: proven ef85f9ef, owner 3b / V2-64
# dropped X-gp68.59.cmp: proven ef85f9ef, owner 3b / V2-64
# dropped X-gp68.64.arg: proven ef85f9ef, owner 3b / V2-64
# dropped X-gp68.7.and: proven e8a238e6, owner 3b / V2-64
# dropped X-gp68.7.cmp: proven ef85f9ef, owner 3b / V2-64
# dropped X-gp69.24.const: proven ef85f9ef, owner 3b / V2-64
# dropped X-gp69.89.arg: proven ef85f9ef, owner 3b / V2-64
# dropped X-pb23.12.arg: proven ef85f9ef, owner 3b / V2-64
# dropped X-pb23.7.cmp: proven ef85f9ef, owner 3b / V2-64
# dropped X-pb24.24.const: proven ef85f9ef, owner 3b / V2-64
# dropped X-pb24.86.arg: proven e8a238e6, owner 3b / V2-64
# dropped X-pb39.11.const: proven ef85f9ef, owner 3b / V2-64
# dropped X-pb39.19.arg: proven e8a238e6, owner 3b / V2-64
# dropped X-pb39.25.arg: proven e8a238e6, owner 3b / V2-64
# dropped X-pb71.11.const: proven ef85f9ef, owner 3b / V2-64
# dropped X-pb71.18.arg: proven ef85f9ef, owner 3b / V2-64
# dropped X-pb71.23.arg: proven ef85f9ef, owner 3b / V2-64
# dropped X-pb99.11.const: proven ef85f9ef, owner 3b / V2-64
# dropped X-pb99.19.arg: proven ef85f9ef, owner 3b / V2-64
# dropped X-pb99.25.arg: proven ef85f9ef, owner 3b / V2-64
