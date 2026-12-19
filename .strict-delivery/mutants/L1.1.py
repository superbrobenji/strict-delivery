# L1.1 mutant table (Task L1.1: delta final review, class-complete findings, the fold rule, the denial rule). CI table
# format: exactly the two literal assignments M and KILL (the retired CI mutation runner _literal_assignments); every killer is
# tests.test_prompt_learnings. Stream-common :70 as narrowed by the owner on 2026-11-28 and :72: the prompt, spec and
# playbook sentences L1.1 changes are not risky code, so this table keeps one hand-picked mutant per changed sentence
# (16 sentence texts, the A2 pair and the two DELTA_FR sentences each counted as two: DELTA_CTRL, DELTA_FR x2, A2_FIND,
# A2_REREVIEW, A2_IMPL, FOLD, DENIAL, SE-L1-1..4, PB-L1-1..4; each has at least one id below, 15 L1-* ids plus the R1-* ids),
# each the one most likely to survive: a mid-sentence word or clause of a sentence the tests pin as a whole. Every other id of
# the residual table (54 S, D and K ids) is dropped: not risky code, one hand-picked id per changed sentence (stream-common
# :70, 2026-11-28). The 59 T-* ids (on tests/test_prompt_learnings.py) stay out: test module, not mutated (owner Q-RS9-1,
# 2026-11-28). Kept ids and what each plants:
# L1-A1-ctrl-uses: DELTA_CTRL (stream_controller.md): the delta review no longer covers the branch's uses of the consumed modules
# L1-A1-fr-blocked: DELTA_FR (final_reviewer.md): a foreign commit after the reviewed head no longer blocks the delta review
# L1-A2-find-search: A2_FIND (task_reviewer.md): the report no longer records the search command, only that there was a search
# L1-A2-find-order: A2_REREVIEW (task_reviewer.md): the search is re-run after the fix is judged, not before
# L1-A2-impl-refused: A2_IMPL (implementer.md): a member the fix rule does not let you fix has its input accepted, not refused
# L1-A4-fold-new: FOLD (controller.md): a new task is recommended also when a planned task of the stream exists
# L1-D3-denial-agent: DENIAL (controller.md): the ban on asking another agent to run the denied action is gone
# L1-SE1-owner: SE-L1-1 (spec 10): the owner's date is dropped from the delta-review sentence
# L1-SE2-rereview: SE-L1-2 (spec 10): a re-review no longer runs each search again
# L1-SE3-planned: SE-L1-3 (spec 10): the recommended task is any task, not a planned task of the same stream
# L1-SE4-verbatim: SE-L1-4 (spec 10): the rule that the same effect by another tool is the same action loses its subject
# L1-PB1-delta: PB-L1-1 (review.md): the update after the review is reviewed as a whole, not as a delta
# L1-PB2-rerun: PB-L1-2 (review.md): the re-review no longer runs the search first
# L1-PB3-new: PB-L1-3 (review.md): a new task is recommended also when a planned task exists
# L1-PB4-waits: PB-L1-4 (sessions.md): the same effect by another tool no longer waits for the owner's answer
# Fix round 1 (PE-L1-1 consistency, owner Q-L-5 (c)) adds one R1-* id per sentence it edits (5 ids, none in a test module):
# R1-DELTA_CTRL-controller, R1-DELTA_CTRL-stream_controller, R1-SE-L1-1-gate, R1-PB-L1-1-gate: the clause ", or a gate is red"
# deleted; R1-DELTA_FR-suite: "one full suite on the new head" (DELTA_FR, final_reviewer.md; fix round 2 replaced the CI wording,
# F-20261129-5dfa) turned to "one full suite on the old head": re-pointed from its round 1 text, which is gone from the file.
# CImut T4 trim (V2-65): R1-DELTA_CTRL-stream_controller (same sentence as L1-A1-ctrl-uses), R1-SE-L1-1-gate (L1-SE1-owner) and
# R1-PB-L1-1-gate (L1-PB1-delta) are dropped, cut 1; R1-DELTA_FR-suite is dropped, cut 5 (F-20261129-5dfa has a transcript);
# R1-DELTA_CTRL-controller stays (its sentence is in controller.md, which has no other id for it). GUARD is empty: no id sits
# on a refusal, permission, path or safety condition of code.
M = {}
KILL = {}
GUARD = ()
# V2-65 trim (CImut T4, owner cuts 1, 2, 4 and 5 and the planted-bug drops list): 20 ids before, 16 kept, 4 dropped, 0 on a guard condition (GUARD)
# dropped R1-DELTA_CTRL-stream_controller: V2-65 cut 1 (non-guard condition; kept L1-A1-ctrl-uses) at skills/strict-delivery/prompts/stream_controller.md:23
# dropped R1-DELTA_FR-suite: V2-65 cut 5 (F-20261129-5dfa)
# dropped R1-SE-L1-1-gate: V2-65 cut 1 (non-guard condition; kept L1-SE1-owner) at docs/strict-delivery/specs/2026-10-31-strict-delivery-framework-design.md:583
# dropped R1-PB-L1-1-gate: V2-65 cut 1 (non-guard condition; kept L1-PB1-delta) at playbook/review.md:11
# dropped L1-A1-ctrl-uses: proven 5eaa641b, owner 3b / V2-64
# dropped L1-A1-fr-blocked: proven 5eaa641b, owner 3b / V2-64
# dropped L1-A2-find-order: proven e8a238e6, owner 3b / V2-64
# dropped L1-A2-find-search: proven 5eaa641b, owner 3b / V2-64
# dropped L1-A2-impl-refused: proven 5eaa641b, owner 3b / V2-64
# dropped L1-A4-fold-new: proven 5eaa641b, owner 3b / V2-64
# dropped L1-D3-denial-agent: proven 5eaa641b, owner 3b / V2-64
# dropped L1-PB1-delta: proven 5eaa641b, owner 3b / V2-64
# dropped L1-PB2-rerun: proven 5eaa641b, owner 3b / V2-64
# dropped L1-PB3-new: proven 5eaa641b, owner 3b / V2-64
# dropped L1-PB4-waits: proven e8a238e6, owner 3b / V2-64
# dropped L1-SE1-owner: proven 5eaa641b, owner 3b / V2-64
# dropped L1-SE2-rereview: proven e8a238e6, owner 3b / V2-64
# dropped L1-SE3-planned: proven 5eaa641b, owner 3b / V2-64
# dropped L1-SE4-verbatim: proven e8a238e6, owner 3b / V2-64
# dropped R1-DELTA_CTRL-controller: proven 5eaa641b, owner 3b / V2-64
