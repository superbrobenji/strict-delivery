# Task hk30-3v92 (F-20261216-3v92, owner answer Q-PLG-FIX, 2026-12-16), CI table in the CI3 format (the retired CI mutation runner; stream-common :73).
# The four checks that refuse a commit or push because the work tree differs from the index or HEAD leave the exact path
# `.claude/settings.json` (gitinfo.HARNESS_SETTINGS) out of their lists. Guard conditions only (stream-common :84-90): one id per
# changed guard condition, the boundary swap `!=` -> `==` (rule 2), plus one id for the guard constant (line :100). No message is
# added or changed, so no message id. Refreshed older tables: none (git grep of the old texts of the changed lines in
# .strict-delivery/mutants/ finds only 6R.2.py T2, which targets scripts/release.py).
# All five ids were run once at c1cf5992 and are dropped below (owner Q-CB-D1 (a), stream-common line 118); no id needs a CI-only module.
M = {}
KILL = {}
GUARD = ()
# dropped hk30-3v92.M1: proven c1cf5992, KILLED on both interpreters (mutations/hk30-3v92.md); owner Q-CB-D1 (a), line 118
# dropped hk30-3v92.M2: proven c1cf5992, KILLED on both interpreters (mutations/hk30-3v92.md); owner Q-CB-D1 (a), line 118
# dropped hk30-3v92.M3: proven c1cf5992, KILLED on both interpreters (mutations/hk30-3v92.md); owner Q-CB-D1 (a), line 118
# dropped hk30-3v92.M4: proven c1cf5992, KILLED on both interpreters (mutations/hk30-3v92.md); owner Q-CB-D1 (a), line 118
# dropped hk30-3v92.C1: proven c1cf5992, KILLED on both interpreters (mutations/hk30-3v92.md); owner Q-CB-D1 (a), line 118
