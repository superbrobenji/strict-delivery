# Task 4e.1 child M (managed.overwrite and managed.remove, owner Q-RC13-2; F-20261124-gh2i): the lines gates/lib/managed.py gains
# or changes, planted per operand on the guard conditions only (refusal, permission, path and identity checks: stream-common :84.1),
# boundary variants only (:84.2: a test negated, a clause that stops matching, a boolean operand dropped), one id per distinct new
# message (:70) and one hand-picked id for the one changed condition that is not a guard (4e1m-13). Where the generated hardening
# product (test_hardening_generated) enumerates the target and parent states, one id stands for a condition (:84.4).
# GUARD lists the guard ids: the six message ids (4e1m-30 to -35) and 4e1m-13 (the read loop's end test) are not guards.
# Dropped, none planted (:100 and the equivalence rule): the `os.dup`-style calls and flag arguments of the new opens (`O_NONBLOCK`,
# `O_NOFOLLOW`, `dir_fd=`), the `fsync` and `fchmod` calls, the `memoryview` write loop's `while len(view)` test (a short write
# is not producible on a regular file in a test; the loop is the same as `_write_at`'s), `_at_root`'s root open (its lines are
# `_write`'s old lines moved unchanged, and 6R.2-F.py F21-F26, F30 still target them), `GENERATED`'s `__repr__`.
# 6R.2-F.py (the other table on this target): every old text still occurs exactly once after this change; no id is re-pointed.
# Child M part 2 (OQ-M8 (a), `check_overwrite` and `check_remove`; the two functions and the checks share `_judged`, `_equals`,
# `_matching`, `_root_path` and `_check_match`): re-pointed because the shared helper moved their old text: 4e1m-18 (the compare
# is now `_equals`' lambda), 4e1m-19 (the temp cleanup is now `_replace`, one indent level less), 4e1m-24 and -27 (`_root_path`
# replaces the `_check_root`/`_check_path` pair), 4e1m-17 (the text after `_on_root` is now `def _equals`), 4e1m-25 (`_str(expected, ...)` now also stands in `check_overwrite`: a longer
# old text keeps it unique). Added, all guards, one per condition or guard statement the checks add: 4e1m-36 (`if not holds(data)`,
# the judgement `_judged` now gives both functions and both checks), 4e1m-37 (`_answer`'s raise-or-return test), 4e1m-38 to -40
# (`check_overwrite`'s root and path, `expected` type and `expected` encodability refusals), 4e1m-41 and -42 (`check_remove`'s root
# and path, and `match` refusals). Not planted (:100): the `_nothing` step, the `_judged`/`_on_root` call arguments, `return None`.
# Task review R1 fix round 1 (F-20261214-8x96): `_absent` wrote `parent %s is not a directory` and `%s: cannot read (%s)` a second
# time; it now uses `_PARENT` and `_cannot`, so 4e1m-02 and 4e1m-04 are re-pointed to the new text of the same clauses (the clause
# mutated is the same, the old text moved), and 4e1m-32 (`_PARENT`) and 4e1m-34 (the `_cannot` template) now also stand for `_absent`'s texts.
# Fix round 1 (F-20261214-p5ni): one id per guard clause the change added without one, all in GUARD, on the table's convention
# (`except X` to `except KeyError`: the clause stops matching): 4e1m-43 `_parent_at` OSError, 4e1m-44 `_read_target` stat OSError,
# 4e1m-46 its read OSError, 4e1m-47 `_still` OSError, 4e1m-48 `_unlink` FileNotFoundError, 4e1m-49 `_unlink` OSError, 4e1m-50 `_replace`
# OSError around `_temp`, 4e1m-51 `_replace` OSError around the write and the replace, 4e1m-52 `_check` ManagedError. 4e1m-45 is
# `_read_target`'s open clause: that clause also holds the ELOOP test (4e1m-11), so a `KeyError` there would be killed by the symlink
# tests whatever its `cannot read` line does; 4e1m-45 therefore changes only that line (`raise _cannot(...)` to a bare `raise`).
# Owner answer Q-DEN-C91 (a), 2026-12-14: 4e1m-43, -44, -45, -46 and -47 are the five `cannot read` clauses next to `_on_root`'s
# (4e1m-17); the CI mutants run decides whether they are dead code, and a survivor among them is removed as dead code later (:77).
# Child A2b-F (F-20261214-8myv): the `try/except ManagedError` around `_recheck` in `apply`'s write loop maps a raise to `_fail(str(e),
# written)`. It is error mapping, not a guard (:84.1), and a finding fixed with a red-on-parent transcript needs no planted bug for the
# same line (:89.5): none planted. No old text of this table, of 6R.2-F.py or of 6R.2.py is on those lines (`git grep -n -i recheck` is empty).
# Task 4e.1 child G part 1a-3 (F-20261214-xn2s, the `_replace` cleanup): the `if not replaced:` condition already has 4e1m-19 (its old
# text, `        if not replaced:`, occurs once; test_identity_changed_refused and test_write_failures_clean_the_temp kill it); one id is
# enough for it (:100). 4e1m-53 is the `except OSError: pass` guard statement of that cleanup (the clause stops matching, the
# table's convention); its old text carries the comment line of the condition because `os.unlink(tmp, dir_fd=d)` and
# `except OSError: pass` also occur, at the same indent, in `_write_at` (a reviewer spot mutant failed on that match). Killed by
# test_cleanup_unlink_failure_keeps_the_identity_refusal and test_cleanup_unlink_failure_keeps_the_write_error. Not planted
# (:100, calls and not conditions): the `finally: os.close(...)` calls of `_read_target`, `_judged` and `_replace`.
M = {
}
KILL = {
}
GUARD = (
)
# dropped: 4e1m-01: unproven at R-PB cut-over
# dropped: 4e1m-02: unproven at R-PB cut-over
# dropped: 4e1m-03: unproven at R-PB cut-over
# dropped: 4e1m-04: unproven at R-PB cut-over
# dropped: 4e1m-05: unproven at R-PB cut-over
# dropped: 4e1m-06: unproven at R-PB cut-over
# dropped: 4e1m-07: unproven at R-PB cut-over
# dropped: 4e1m-08: unproven at R-PB cut-over
# dropped: 4e1m-09: unproven at R-PB cut-over
# dropped: 4e1m-10: unproven at R-PB cut-over
# dropped: 4e1m-11: unproven at R-PB cut-over
# dropped: 4e1m-12: unproven at R-PB cut-over
# dropped: 4e1m-13: unproven at R-PB cut-over
# dropped: 4e1m-14: unproven at R-PB cut-over
# dropped: 4e1m-15: unproven at R-PB cut-over
# dropped: 4e1m-16: unproven at R-PB cut-over
# dropped: 4e1m-17: unproven at R-PB cut-over
# dropped: 4e1m-18: unproven at R-PB cut-over
# dropped: 4e1m-19: unproven at R-PB cut-over
# dropped: 4e1m-20: unproven at R-PB cut-over
# dropped: 4e1m-21: unproven at R-PB cut-over
# dropped: 4e1m-22: unproven at R-PB cut-over
# dropped: 4e1m-23: unproven at R-PB cut-over
# dropped: 4e1m-24: unproven at R-PB cut-over
# dropped: 4e1m-25: unproven at R-PB cut-over
# dropped: 4e1m-26: unproven at R-PB cut-over
# dropped: 4e1m-27: unproven at R-PB cut-over
# dropped: 4e1m-28: unproven at R-PB cut-over
# dropped: 4e1m-29: unproven at R-PB cut-over
# dropped: 4e1m-30: unproven at R-PB cut-over
# dropped: 4e1m-31: unproven at R-PB cut-over
# dropped: 4e1m-32: unproven at R-PB cut-over
# dropped: 4e1m-33: unproven at R-PB cut-over
# dropped: 4e1m-34: unproven at R-PB cut-over
# dropped: 4e1m-35: unproven at R-PB cut-over
# dropped: 4e1m-36: unproven at R-PB cut-over
# dropped: 4e1m-37: unproven at R-PB cut-over
# dropped: 4e1m-38: unproven at R-PB cut-over
# dropped: 4e1m-39: unproven at R-PB cut-over
# dropped: 4e1m-40: unproven at R-PB cut-over
# dropped: 4e1m-41: unproven at R-PB cut-over
# dropped: 4e1m-42: unproven at R-PB cut-over
# dropped: 4e1m-43: unproven at R-PB cut-over
# dropped: 4e1m-44: unproven at R-PB cut-over
# dropped: 4e1m-45: unproven at R-PB cut-over
# dropped: 4e1m-46: unproven at R-PB cut-over
# dropped: 4e1m-47: unproven at R-PB cut-over
# dropped: 4e1m-48: unproven at R-PB cut-over
# dropped: 4e1m-49: unproven at R-PB cut-over
# dropped: 4e1m-50: unproven at R-PB cut-over
# dropped: 4e1m-51: unproven at R-PB cut-over
# dropped: 4e1m-52: unproven at R-PB cut-over
# dropped: 4e1m-53: unproven at R-PB cut-over
