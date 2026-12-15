M = {
    "5c.4-F-short-msg-run": ("gates/lib/drift.py", 'p = gitinfo._run(root, "rev-parse --symbolic-full-name", ["rev-parse", "--verify",', 'p = gitinfo._run(root, "rev-parse", ["rev-parse", "--verify",'),
}
KILL = {
    "5c.4-F-short-msg-run": ("tests.test_drift_lib",),
}
GUARD = ()
# dropped 5c.4-F-head-rc-const (the constant 0 of `p.returncode == 0` in _is_checkout changed to 1): V2-65 rule 2 (comparisons: only the boundary variant `!=`, which is 5c.4-head-rc in .strict-delivery/mutants/5c.4.py)
# dropped 5c.4-F-head-arg: proven 78ff3181, owner 3b / V2-64
# dropped 5c.4-F-is-path: proven 78ff3181, owner 3b / V2-64
# dropped 5c.4-F-own-path: proven e8a238e6, owner 3b / V2-64
# dropped 5c.4-F-own-what: proven 78ff3181, owner 3b / V2-64
# dropped 5c.4-F-remote-dot-ne: proven 78ff3181, owner 3b / V2-64
# dropped 5c.4-F-short-msg-text: proven e8a238e6, owner 3b / V2-64
# dropped 5c.4-F-symref-msg-run: proven e8a238e6, owner 3b / V2-64
# dropped 5c.4-F-symref-msg-text: proven 78ff3181, owner 3b / V2-64
# dropped 5c.4-F-top-path: proven 78ff3181, owner 3b / V2-64
# dropped 5c.4-F-top-what: proven 78ff3181, owner 3b / V2-64
