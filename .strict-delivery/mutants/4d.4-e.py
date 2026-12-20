# Mutant table of Task 4d.4 part B, FR1-c child 1 (doctor.existing, doctor._Planned, doctor._registers(skip); stream-common :70, :73, :84, :92, :100).
# Guard conditions per operand, boundary variants only; one id per condition where the generated E1/E3/E4 tests enumerate it (:84.4); one id per
# distinct new message; none on calls, constants or arguments (:100) except the `hooks` operand of the githooks gate (an operand of the guard).
# Not run locally (the PR's CI runs the guard ids). Killing module: tests.test_doctor_existing.
M = {
    # existing: stage gates
    # re-pointed (fix round 1, K2): `_hooks_state` is now `_hooks_found` and `_hooks_unsafe`, same mutation on the same call
    # fix round 1 (K3): the `extra_installed` operand of `_hooks_found`
    # fix round 1 (K3): the FAIL-only filter of `_fails_of`, boundary variant
    # existing: object helpers
    # re-pointed (F-20261214-a5ja, child 2b-1): `_index_object` now cuts the head after the longest configured path, so the line-suffix condition reads `line != "" and all(...) and (base != "" or cut > 0)`; same mutation on the same operand
    # dropped 4d4e-obj-base: the `base != ""` operand of a non-guard condition (:84.1; planted-bug-audit-2026-12-15.md)
    # dropped 4d4e-obj-lineno: the `line != ""` operand of a non-guard condition (:84.1; planted-bug-audit-2026-12-15.md)
    # re-pointed (F-20261214-a5ja member (b), child 2b-1b): the head's return line is now `return head if _normalised(head) and (os.path.lexists(...) or on_config) else CONFIG`; same mutation (`and` -> `or` on the normalised operand)
    # no new id for the `on_config` condition (head equals a configured path or lies below one): it is object attribution, not a refusal (:84.1), and its red-on-parent transcript (mutations/fr1c-2b1b.md) stands in for a planted bug (:89)
    # exact-type guards
    # F-20261213-b5k9: the three members of the component guard of `_normalised` (one id per member removed, :84.1) and its `in`/`not in` swap (:84.2)
    # 4d4e-x-at-root is NOT equivalent for an absolute root (fix round 1, K3; C81's report said it was): the relative-root cell of test_x2_planned_reader kills it (C82's spot mutant of the same text: KILLED on both interpreters)
    # messages (one id each)
    # F-20261213-b5k9: the message of the registers stage's `except GateError` (the GateError's own text, one id, :100)
}
KILL = {
}
GUARD = (
)
# dropped: 4d4e-ver-planned: unproven at R-PB cut-over
# dropped: 4d4e-ver-status: unproven at R-PB cut-over
# dropped: 4d4e-ctx-planned: unproven at R-PB cut-over
# dropped: 4d4e-wf-planned: unproven at R-PB cut-over
# dropped: 4d4e-extras-ci: unproven at R-PB cut-over
# dropped: 4d4e-extras-kind: unproven at R-PB cut-over
# dropped: 4d4e-gh-found: unproven at R-PB cut-over
# dropped: 4d4e-gh-or: unproven at R-PB cut-over
# dropped: 4d4e-gh-hooks: unproven at R-PB cut-over
# dropped: 4d4e-hs-extra: unproven at R-PB cut-over
# dropped: 4d4e-gh-hookspath: unproven at R-PB cut-over
# dropped: 4d4e-gh-framework: unproven at R-PB cut-over
# dropped: 4d4e-gh-drop-name: unproven at R-PB cut-over
# dropped: 4d4e-gh-drop-reason: unproven at R-PB cut-over
# dropped: 4d4e-gh-unsafe: unproven at R-PB cut-over
# dropped: 4d4e-gh-dot: unproven at R-PB cut-over
# dropped: 4d4e-ci-managed-ci: unproven at R-PB cut-over
# dropped: 4d4e-ci-managed-kind: unproven at R-PB cut-over
# dropped: 4d4e-ci-pv: unproven at R-PB cut-over
# dropped: 4d4e-blk-planned: unproven at R-PB cut-over
# dropped: 4d4e-blk-pv: unproven at R-PB cut-over
# dropped: 4d4e-reg-len: unproven at R-PB cut-over
# dropped: 4d4e-reg-kinds: unproven at R-PB cut-over
# dropped: 4d4e-reg-skip: unproven at R-PB cut-over
# dropped: 4d4e-reg-obj: unproven at R-PB cut-over
# dropped: 4d4e-fails-filter: unproven at R-PB cut-over
# dropped: 4d4e-idx-got: unproven at R-PB cut-over
# dropped: 4d4e-idx-obj: unproven at R-PB cut-over
# dropped: 4d4e-set-planned: unproven at R-PB cut-over
# dropped: 4d4e-input-gate: unproven at R-PB cut-over
# dropped: 4d4e-obj-cfg: unproven at R-PB cut-over
# dropped: 4d4e-obj-str: unproven at R-PB cut-over
# dropped: 4d4e-obj-line: unproven at R-PB cut-over
# dropped: 4d4e-obj-path: unproven at R-PB cut-over
# dropped: 4d4e-shown-root: unproven at R-PB cut-over
# dropped: 4d4e-x-root-type: unproven at R-PB cut-over
# dropped: 4d4e-x-root-empty: unproven at R-PB cut-over
# dropped: 4d4e-x-root-nul: unproven at R-PB cut-over
# dropped: 4d4e-x-path-type: unproven at R-PB cut-over
# dropped: 4d4e-x-path-norm: unproven at R-PB cut-over
# dropped: 4d4e-x-norm-nul: unproven at R-PB cut-over
# dropped: 4d4e-x-norm-parts: unproven at R-PB cut-over
# dropped: 4d4e-x-norm-empty: unproven at R-PB cut-over
# dropped: 4d4e-x-norm-dot: unproven at R-PB cut-over
# dropped: 4d4e-x-norm-dotdot: unproven at R-PB cut-over
# dropped: 4d4e-x-norm-in: unproven at R-PB cut-over
# dropped: 4d4e-x-planned-type: unproven at R-PB cut-over
# dropped: 4d4e-x-value-none: unproven at R-PB cut-over
# dropped: 4d4e-x-value-type: unproven at R-PB cut-over
# dropped: 4d4e-x-hooks-type: unproven at R-PB cut-over
# dropped: 4d4e-x-hook-str: unproven at R-PB cut-over
# dropped: 4d4e-x-hook-name: unproven at R-PB cut-over
# dropped: 4d4e-x-skip-type: unproven at R-PB cut-over
# dropped: 4d4e-x-at-base: unproven at R-PB cut-over
# dropped: 4d4e-x-at-rel: unproven at R-PB cut-over
# dropped: 4d4e-x-at-root: unproven at R-PB cut-over
# dropped: 4d4e-x-at-abs: unproven at R-PB cut-over
# dropped: 4d4e-x-at-bytes: unproven at R-PB cut-over
# dropped: 4d4e-m-root: unproven at R-PB cut-over
# dropped: 4d4e-m-path: unproven at R-PB cut-over
# dropped: 4d4e-m-planned: unproven at R-PB cut-over
# dropped: 4d4e-m-value: unproven at R-PB cut-over
# dropped: 4d4e-m-hooks: unproven at R-PB cut-over
# dropped: 4d4e-m-hook: unproven at R-PB cut-over
# dropped: 4d4e-m-skip: unproven at R-PB cut-over
# dropped: 4d4e-m-extras: unproven at R-PB cut-over
# dropped: 4d4e-m-registers: unproven at R-PB cut-over
# dropped: 4d4e-m-registers-gate: unproven at R-PB cut-over
