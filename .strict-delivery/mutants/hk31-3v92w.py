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
