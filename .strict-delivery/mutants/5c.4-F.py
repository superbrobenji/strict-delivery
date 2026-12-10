M = {
    "5c.4-F-remote-dot-ne": ("gates/lib/drift.py", 'if remote is None or remote == ".":', 'if remote is None or remote != ".":'),
    "5c.4-F-head-arg": ("gates/lib/drift.py", '["symbolic-ref", "-q", "HEAD"], ok=(0, 1, 128))', '["symbolic-ref", "-q", "ORIG_HEAD"], ok=(0, 1, 128))'),
    "5c.4-F-top-path": ("gates/lib/drift.py", 'top = _own_path(path, "--show-toplevel")', 'top = _own_path(common, "--show-toplevel")'),
    "5c.4-F-top-what": ("gates/lib/drift.py", 'top = _own_path(path, "--show-toplevel")', 'top = _own_path(path, "--git-common-dir")'),
    "5c.4-F-own-path": ("gates/lib/drift.py", 'own = _own_path(path, "--git-common-dir")', 'own = _own_path(common, "--git-common-dir")'),
    "5c.4-F-own-what": ("gates/lib/drift.py", 'own = _own_path(path, "--git-common-dir")', 'own = _own_path(path, "--show-toplevel")'),
    "5c.4-F-is-path": ("gates/lib/drift.py", 'if _is_checkout(path, bb, common):', 'if _is_checkout(root, bb, common):'),
    "5c.4-F-symref-msg-run": ("gates/lib/drift.py", 'p = gitinfo._run(path, "symbolic-ref", ["symbolic-ref", "-q", "HEAD"]', 'p = gitinfo._run(path, "symbolic", ["symbolic-ref", "-q", "HEAD"]'),
    "5c.4-F-symref-msg-text": ("gates/lib/drift.py", 'gitinfo._text(p.stdout, "symbolic-ref")', 'gitinfo._text(p.stdout, "symbolic")'),
    "5c.4-F-short-msg-run": ("gates/lib/drift.py", 'p = gitinfo._run(root, "rev-parse --symbolic-full-name", ["rev-parse", "--verify",', 'p = gitinfo._run(root, "rev-parse", ["rev-parse", "--verify",'),
    "5c.4-F-short-msg-text": ("gates/lib/drift.py", '"rev-parse").rstrip("\\n")\n\n\ndef _own_path', '"rev-pars").rstrip("\\n")\n\n\ndef _own_path'),
}
KILL = {
    "5c.4-F-remote-dot-ne": ("tests.test_drift_lib",),
    "5c.4-F-head-arg": ("tests.test_drift_lib",),
    "5c.4-F-top-path": ("tests.test_drift_lib",),
    "5c.4-F-top-what": ("tests.test_drift_lib",),
    "5c.4-F-own-path": ("tests.test_drift_lib",),
    "5c.4-F-own-what": ("tests.test_drift_lib",),
    "5c.4-F-is-path": ("tests.test_drift_lib",),
    "5c.4-F-symref-msg-run": ("tests.test_drift_lib",),
    "5c.4-F-symref-msg-text": ("tests.test_drift_lib",),
    "5c.4-F-short-msg-run": ("tests.test_drift_lib",),
    "5c.4-F-short-msg-text": ("tests.test_drift_lib",),
}
GUARD = (
    "5c.4-F-head-arg",
    "5c.4-F-is-path",
    "5c.4-F-own-path",
    "5c.4-F-own-what",
    "5c.4-F-remote-dot-ne",
    "5c.4-F-top-path",
    "5c.4-F-top-what",
)
# dropped 5c.4-F-head-rc-const (the constant 0 of `p.returncode == 0` in _is_checkout changed to 1): V2-65 rule 2 (comparisons: only the boundary variant `!=`, which is 5c.4-head-rc in .strict-delivery/mutants/5c.4.py)
