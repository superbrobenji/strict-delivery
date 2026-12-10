# R2.2 mutant table (Task R2.2: Rq-5-1 the `index` and `drift` registry rows, Rq-5-3 `index` in the standard and strict
# profiles). CI table format: exactly the literal assignments M, KILL and GUARD (tests/ci_mutants.py _literal_assignments).
# Stream-common :84-90 and :92 (owner delegation, controller 13): the task adds only registry lines, which are no guard
# condition (no refusal, permission, path or safety check), so the table keeps one hand-picked id per registry line added and
# GUARD is empty. No id sits on a test-module line (owner Q-RS9-1, 2026-11-28). The ids and what each plants:
# r22-gates-drift-module: GATES["drift"] names a misspelled module (gates.gate_drif)
# r22-gates-index-module: GATES["index"] names a misspelled module (gates.gate_indx)
# r22-commands-drift-removed: the COMMANDS["drift"] member is removed
# r22-drift-args-forwarded: _drift forwards args[1:] to drift_cli.main instead of args
# r22-standard-index-removed: "index" is removed from the standard tuple of PROFILE_GATES
# r22-strict-index-removed: "index" is removed from the strict tuple of PROFILE_GATES
M = {
    'r22-gates-drift-module': ('gates/__main__.py', '"drift": "gates.gate_drift"', '"drift": "gates.gate_drif"'),
    'r22-gates-index-module': ('gates/__main__.py', '"index": "gates.gate_index"', '"index": "gates.gate_indx"'),
    'r22-commands-drift-removed': ('gates/__main__.py', '"decisions": _decisions, "drift": _drift,', '"decisions": _decisions,'),
    'r22-drift-args-forwarded': ('gates/__main__.py', 'return drift_cli.main(args)', 'return drift_cli.main(args[1:])'),
    'r22-standard-index-removed': ('gates/run_all.py', '"standard": ("schema", "register", "decisions", "claims", "cites", "evidence", "index"),', '"standard": ("schema", "register", "decisions", "claims", "cites", "evidence"),'),
    'r22-strict-index-removed': ('gates/run_all.py', '"strict": ("schema", "register", "decisions", "claims", "cites", "evidence", "index"),', '"strict": ("schema", "register", "decisions", "claims", "cites", "evidence"),'),
}
KILL = {
    'r22-gates-drift-module': ('tests.test_gate_schema', 'tests.test_gate_drift'),
    'r22-gates-index-module': ('tests.test_gate_schema', 'tests.test_gate_index'),
    'r22-commands-drift-removed': ('tests.test_gate_schema', 'tests.test_drift_cli'),
    'r22-drift-args-forwarded': ('tests.test_gate_schema', 'tests.test_drift_cli'),
    'r22-standard-index-removed': ('tests.test_run_all', 'tests.test_gate_index'),
    'r22-strict-index-removed': ('tests.test_run_all', 'tests.test_gate_index'),
}
GUARD = ()
