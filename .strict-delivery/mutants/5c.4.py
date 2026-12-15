M = {
    "5c.4-M3": ("gates/lib/drift.py", 'if prunable or not os.path.isdir(path):', 'if not os.path.isdir(path):'),
    "5c.4-M9": ("gates/lib/drift.py", 'if prunable or not os.path.isdir(path):\n            continue\n', 'if prunable or not os.path.isdir(path):\n            return None\n'),
    "5c.4-own-none": ("gates/lib/drift.py", 'if own is None or not _same_dir(own, common):', 'if not _same_dir(own, common):'),
    "5c.4-own-rstrip": ("gates/lib/drift.py", 'return text[:-1] if text.endswith("\\n") else text', 'return text.rstrip("\\n")'),
    "5c.4-G-text-const": ("gates/lib/drift.py", 'names %s, not refs/remotes/%s/%s, so no update', 'named %s, not refs/remotes/%s/%s, so no update'),
    "5c.4-G-flag-eoo": ("gates/lib/drift.py", '"--end-of-options", "%s/%s" % (remote, bb)]', '"%s/%s" % (remote, bb)]'),
    "5c.4-Z-guard": ("gates/lib/drift.py", 'if remote is None or remote == ".":', 'if remote == ".":'),
    "5c.4-own-msg-run": ("gates/lib/drift.py", 'p = gitinfo._run(path, "rev-parse " + what, ["rev-parse", "--path-format=absolute", what], ok=ok)', 'p = gitinfo._run(path, "rev-parse", ["rev-parse", "--path-format=absolute", what], ok=ok)'),
}
KILL = {
    "5c.4-M3": ("tests.test_drift_lib",),
    "5c.4-M9": ("tests.test_drift_lib",),
    "5c.4-own-none": ("tests.test_drift_lib",),
    "5c.4-own-rstrip": ("tests.test_drift_lib",),
    "5c.4-G-text-const": ("tests.test_drift_lib",),
    "5c.4-G-flag-eoo": ("tests.test_drift_lib",),
    "5c.4-Z-guard": ("tests.test_drift_lib",),
    "5c.4-own-msg-run": ("tests.test_drift_lib",),
}
GUARD = (
    "5c.4-G-flag-eoo",
    "5c.4-M3",
    "5c.4-M9",
    "5c.4-Z-guard",
    "5c.4-own-none",
    "5c.4-own-rstrip",
)
# dropped 5c.4-head-rc-drop (`p.returncode == 0 and` removed in _is_checkout): equivalent, exit 1 or 128 of `symbolic-ref -q HEAD` prints nothing on stdout and "" != refs/heads/<bb>
# dropped 5c.4-own-else (`else text` of _own_path): equivalent, git always ends the printed path with a line end
# dropped 5c.4-is-checkout-branch (`_is_checkout(path, branch, common)` for bb): equivalent, `branch != bb: continue` precedes, so branch == bb
# dropped 5c.4-remote-dot-drop (`or remote == "."` removed in _same_name_upstream): equivalent, the resolved upstream of a `.` remote is never refs/remotes/./<bb>
# dropped 5c.4-same-exception (`except OSError` -> `except Exception` in _same_dir): equivalent, samefile of two git-printed paths raises only OSError (a path cannot hold NUL, both are str)
# dropped 5c.4-same-real (`os.path.samefile(a, b)` -> `os.path.realpath(a) == os.path.realpath(b)` in _same_dir): equivalent on the CI mutant platform (ubuntu-24.04, a case- and normalization-sensitive filesystem), where samefile and realpath equality differ only for a vanished, unsearchable or looping path, after which the next `git -C <path>` exits 128 and both skip the entry; killed on macOS APFS by tests.test_drift_lib.Fresh.test_base_worktree_name_generated, test_base_worktree_pair_matrix, test_base_worktree_name_forms and test_base_worktree_respelled, which run on the macOS CI cells
# V2-65 trim (CImut T4, owner cuts 1, 2, 4 and 5 and the planted-bug drops list): 91 ids before, 72 kept, 19 dropped, 68 on a guard condition (GUARD)
# dropped 5c.4-G-cmp-eq: V2-65 cut 4 (operand enumerated by tests.test_drift_lib.Fresh.test_base_short_name_generated; kept 5c.4-G-cmp-op) at gates/lib/drift.py:134
# dropped 5c.4-G-off: V2-65 cut 4 (operand enumerated by tests.test_drift_lib.Fresh.test_base_short_name_generated; kept 5c.4-G-cmp-op) at gates/lib/drift.py:134
# dropped 5c.4-G-cmp-const: V2-65 cut 4 (operand enumerated by tests.test_drift_lib.Fresh.test_base_short_name_generated; kept 5c.4-G-cmp-op) at gates/lib/drift.py:134
# dropped 5c.4-G-cmp-args: V2-65 cut 4 (operand enumerated by tests.test_drift_lib.Fresh.test_base_short_name_generated; kept 5c.4-G-cmp-op) at gates/lib/drift.py:134
# dropped 5c.4-G-text-amb: V2-65 cut 1 (non-guard condition; kept 5c.4-G-text-const) at gates/lib/drift.py:137
# dropped 5c.4-G-text-full: V2-65 cut 1 (non-guard condition; kept 5c.4-G-text-const) at gates/lib/drift.py:137
# dropped 5c.4-G-text-neg: V2-65 cut 1 (non-guard condition; kept 5c.4-G-text-const) at gates/lib/drift.py:137
# dropped 5c.4-G-text-arg: V2-65 cut 1 (non-guard condition; kept 5c.4-G-text-const) at gates/lib/drift.py:137
# dropped 5c.4-G-arg1: V2-65 cut 1 (non-guard condition; kept 5c.4-G-text-const) at gates/lib/drift.py:137
# dropped 5c.4-G-arg2: V2-65 cut 1 (non-guard condition; kept 5c.4-G-text-const) at gates/lib/drift.py:137
# dropped 5c.4-G-arg3: V2-65 cut 1 (non-guard condition; kept 5c.4-G-text-const) at gates/lib/drift.py:137
# dropped 5c.4-G-arg5: V2-65 cut 1 (non-guard condition; kept 5c.4-G-text-const) at gates/lib/drift.py:137
# dropped 5c.4-G-arg6: V2-65 cut 1 (non-guard condition; kept 5c.4-G-text-const) at gates/lib/drift.py:137
# dropped 5c.4-Z-text: V2-65 cut 1 (non-guard condition; kept 5c.4-Z-text-lit) at gates/lib/drift.py:132
# dropped 5c.4-Z-text-const: V2-65 cut 1 (non-guard condition; kept 5c.4-Z-text-lit) at gates/lib/drift.py:132
# dropped 5c.4-Z-text-isnot: V2-65 cut 1 (non-guard condition; kept 5c.4-Z-text-lit) at gates/lib/drift.py:132
# dropped 5c.4-B-arg1: V2-65 cut 1 (non-guard condition; kept 5c.4-Z-text-lit) at gates/lib/drift.py:131
# dropped 5c.4-B-strip: V2-65 cut 1 (non-guard condition; kept 5c.4-Z-text-lit) at gates/lib/drift.py:131
# dropped 5c.4-B-arg4: V2-65 cut 1 (non-guard condition; kept 5c.4-Z-text-lit) at gates/lib/drift.py:132
# dropped 5c.4-G-call-swap: proven 78ff3181, owner 3b / V2-64
# dropped 5c.4-G-cmp-op: proven e8a238e6, owner 3b / V2-64
# dropped 5c.4-G-flag-full: proven 78ff3181, owner 3b / V2-64
# dropped 5c.4-G-flag-quiet: proven 78ff3181, owner 3b / V2-64
# dropped 5c.4-G-flag-verify: proven 78ff3181, owner 3b / V2-64
# dropped 5c.4-G-fmt: proven e8a238e6, owner 3b / V2-64
# dropped 5c.4-G-name: proven 78ff3181, owner 3b / V2-64
# dropped 5c.4-G-ok: proven 78ff3181, owner 3b / V2-64
# dropped 5c.4-G-rstrip: proven 78ff3181, owner 3b / V2-64
# dropped 5c.4-M4: proven 78ff3181, owner 3b / V2-64
# dropped 5c.4-X1: proven 78ff3181, owner 3b / V2-64
# dropped 5c.4-Z-guard-and: proven 78ff3181, owner 3b / V2-64
# dropped 5c.4-Z-guard-isnot: proven 78ff3181, owner 3b / V2-64
# dropped 5c.4-Z-name-neg: proven 78ff3181, owner 3b / V2-64
# dropped 5c.4-Z-name-none: proven 78ff3181, owner 3b / V2-64
# dropped 5c.4-Z-sentinel: proven 78ff3181, owner 3b / V2-64
# dropped 5c.4-Z-text-lit: proven 78ff3181, owner 3b / V2-64
# dropped 5c.4-abs-flag: proven 78ff3181, owner 3b / V2-64
# dropped 5c.4-branch: proven 78ff3181, owner 3b / V2-64
# dropped 5c.4-common-const: proven 78ff3181, owner 3b / V2-64
# dropped 5c.4-common-guard: proven 78ff3181, owner 3b / V2-64
# dropped 5c.4-common-init: proven 78ff3181, owner 3b / V2-64
# dropped 5c.4-common-path: proven 78ff3181, owner 3b / V2-64
# dropped 5c.4-head-and: proven 78ff3181, owner 3b / V2-64
# dropped 5c.4-head-cmp: proven e8a238e6, owner 3b / V2-64
# dropped 5c.4-head-eq: proven 78ff3181, owner 3b / V2-64
# dropped 5c.4-head-heads: proven 78ff3181, owner 3b / V2-64
# dropped 5c.4-head-ok: proven e8a238e6, owner 3b / V2-64
# dropped 5c.4-head-ok-0: proven 78ff3181, owner 3b / V2-64
# dropped 5c.4-head-ok-128: proven 78ff3181, owner 3b / V2-64
# dropped 5c.4-head-ok-const: proven e8a238e6, owner 3b / V2-64
# dropped 5c.4-head-rc: proven 78ff3181, owner 3b / V2-64
# dropped 5c.4-head-ref: proven e8a238e6, owner 3b / V2-64
# dropped 5c.4-head-strip: proven 78ff3181, owner 3b / V2-64
# dropped 5c.4-is-common: proven 78ff3181, owner 3b / V2-64
# dropped 5c.4-ok-default: proven 78ff3181, owner 3b / V2-64
# dropped 5c.4-own-arg: proven e8a238e6, owner 3b / V2-64
# dropped 5c.4-own-cut: proven e8a238e6, owner 3b / V2-64
# dropped 5c.4-own-end: proven e8a238e6, owner 3b / V2-64
# dropped 5c.4-own-end-const: proven 78ff3181, owner 3b / V2-64
# dropped 5c.4-own-eq: proven 78ff3181, owner 3b / V2-64
# dropped 5c.4-own-isnot: proven 78ff3181, owner 3b / V2-64
# dropped 5c.4-own-msg-text: proven 78ff3181, owner 3b / V2-64
# dropped 5c.4-own-not: proven e8a238e6, owner 3b / V2-64
# dropped 5c.4-own-ok: proven e8a238e6, owner 3b / V2-64
# dropped 5c.4-own-or: proven 78ff3181, owner 3b / V2-64
# dropped 5c.4-own-rc: proven 78ff3181, owner 3b / V2-64
# dropped 5c.4-own-rc-const: proven 78ff3181, owner 3b / V2-64
# dropped 5c.4-own-strip: proven 78ff3181, owner 3b / V2-64
# dropped 5c.4-root-ok: proven 78ff3181, owner 3b / V2-64
# dropped 5c.4-same-arg-a: proven 78ff3181, owner 3b / V2-64
# dropped 5c.4-same-arg-b: proven 78ff3181, owner 3b / V2-64
# dropped 5c.4-same-eq: proven 78ff3181, owner 3b / V2-64
# dropped 5c.4-same-except: proven e8a238e6, owner 3b / V2-64
# dropped 5c.4-same-type: proven 78ff3181, owner 3b / V2-64
# dropped 5c.4-skip-and: proven e8a238e6, owner 3b / V2-64
# dropped 5c.4-skip-not: proven 78ff3181, owner 3b / V2-64
# dropped 5c.4-sym-q: proven e8a238e6, owner 3b / V2-64
# dropped 5c.4-top-arg: proven 78ff3181, owner 3b / V2-64
# dropped 5c.4-top-eq: proven 78ff3181, owner 3b / V2-64
# dropped 5c.4-top-isnot: proven e8a238e6, owner 3b / V2-64
# dropped 5c.4-top-none: proven 78ff3181, owner 3b / V2-64
# dropped 5c.4-top-not: proven 78ff3181, owner 3b / V2-64
# dropped 5c.4-top-or: proven e8a238e6, owner 3b / V2-64
