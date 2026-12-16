# Task hk31-3v92w (F-20261216-3v92 widened by the program controller, owner answer Q-PLG-FIX, 2026-12-16), CI table in the CI3 format
# (tests/ci_mutants.py; stream-common :73). The checks that refuse because the work tree differs from the index or HEAD leave the
# exact path `.claude/settings.json` (gitinfo.HARNESS_SETTINGS) out of their lists: checkpoint.clean, the streams gate's unborn tree
# list (W2) and its tree_paths (W2b), and the release script's clean-tree refusal. Guard conditions only (stream-common :84-90): one id
# per changed guard condition, the boundary swap `!=` -> `==` (rule 2). No message is added or changed, so no message id; the constant
# gitinfo.HARNESS_SETTINGS is unchanged (its id hk30-3v92.C1 was proven and dropped at c1cf5992). Refreshed older tables: 6R.2.py R2-H5
# (the old text of the release.py line :508 changed; the id was re-pointed and run at aeefba50, KILLED on both interpreters, see the
# transcript; it stays in 6R.2.py, not dropped: that table has a proof file, whose R2-H5 line only `tests.ci_proofs record` may rewrite).
# All four ids were run once at aeefba50 and are dropped below (owner Q-CB-D1 (a), stream-common line 118); no id needs a CI-only module.
M = {}
KILL = {}
GUARD = ()
# dropped hk31-3v92w.M1: proven aeefba50, KILLED on both interpreters (mutations/hk31-3v92w.md); owner Q-CB-D1 (a), line 118
# dropped hk31-3v92w.M2: proven aeefba50, KILLED on both interpreters (mutations/hk31-3v92w.md); owner Q-CB-D1 (a), line 118
# dropped hk31-3v92w.M3: proven aeefba50, KILLED on both interpreters (mutations/hk31-3v92w.md); owner Q-CB-D1 (a), line 118
# dropped hk31-3v92w.M4: proven aeefba50, KILLED on both interpreters (mutations/hk31-3v92w.md); owner Q-CB-D1 (a), line 118
# Fix round 1 (D1, F-20261216-7uu9, F-20261216-r7rh; owner Q-PLG-FIX, 2026-12-16): nine planted bugs R1-R9, one per changed condition or
# call of c9b08bfe (the merge check and the path test of gate_streams.leave_settings_out, its two call sites, the porcelain path, status
# and newline tests of gate_checkpoint._root_porcelain_ok, the call condition of _worktree, and one id that pins the four kinds), run once
# at c9b08bfe (tree 713354b0) from a scratch table (a live table naming these targets must also be listed in .github/workflows/mutants.yml,
# which no change of this task edits; stream-common line 121), all KILLED on both interpreters and dropped here in the same commit.
# dropped hk31-3v92w.R1: proven c9b08bfe, KILLED on both interpreters (mutations/hk31-3v92w-r1.md, /private/tmp/claude-501/hk32cm.feYqL1/hk31-3v92w.R1.out); owner Q-CB-D1 (a), lines 118 and 121
# dropped hk31-3v92w.R2: proven c9b08bfe, KILLED on both interpreters (mutations/hk31-3v92w-r1.md, /private/tmp/claude-501/hk32cm.feYqL1/hk31-3v92w.R2.out); owner Q-CB-D1 (a), lines 118 and 121
# dropped hk31-3v92w.R3: proven c9b08bfe, KILLED on both interpreters (mutations/hk31-3v92w-r1.md, /private/tmp/claude-501/hk32cm.feYqL1/hk31-3v92w.R3.out); owner Q-CB-D1 (a), lines 118 and 121
# dropped hk31-3v92w.R4: proven c9b08bfe, KILLED on both interpreters (mutations/hk31-3v92w-r1.md, /private/tmp/claude-501/hk32cm.feYqL1/hk31-3v92w.R4.out); owner Q-CB-D1 (a), lines 118 and 121
# dropped hk31-3v92w.R5: proven c9b08bfe, KILLED on both interpreters (mutations/hk31-3v92w-r1.md, /private/tmp/claude-501/hk32cm.feYqL1/hk31-3v92w.R5.out); owner Q-CB-D1 (a), lines 118 and 121
# dropped hk31-3v92w.R6: proven c9b08bfe, KILLED on both interpreters (mutations/hk31-3v92w-r1.md, /private/tmp/claude-501/hk32cm.feYqL1/hk31-3v92w.R6.out); owner Q-CB-D1 (a), lines 118 and 121
# dropped hk31-3v92w.R7: proven c9b08bfe, KILLED on both interpreters (mutations/hk31-3v92w-r1.md, /private/tmp/claude-501/hk32cm.feYqL1/hk31-3v92w.R7.out); owner Q-CB-D1 (a), lines 118 and 121
# dropped hk31-3v92w.R8: proven c9b08bfe, KILLED on both interpreters (mutations/hk31-3v92w-r1.md, /private/tmp/claude-501/hk32cm.feYqL1/hk31-3v92w.R8.out); owner Q-CB-D1 (a), lines 118 and 121
# dropped hk31-3v92w.R9: proven c9b08bfe, KILLED on both interpreters (mutations/hk31-3v92w-r1.md, /private/tmp/claude-501/hk32cm.feYqL1/hk31-3v92w.R9.out); owner Q-CB-D1 (a), lines 118 and 121
