# L1.1 mutant table (Task L1.1: delta final review, class-complete findings, the fold rule, the denial rule). CI table
# format: exactly the two literal assignments M and KILL (tests/ci_mutants.py _literal_assignments); every killer is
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
M = {
    'L1-A1-ctrl-uses': ('skills/strict-delivery/prompts/stream_controller.md', "names and the branch's uses of them, and one full suite on the new head; dispatch a fresh review", 'names, and one full suite on the new head; dispatch a fresh review'),
    'L1-A1-fr-blocked': ('skills/strict-delivery/prompts/final_reviewer.md', 'otherwise report BLOCKED naming the commit', 'otherwise report DONE naming the commit'),
    'L1-A2-find-search': ('skills/strict-delivery/prompts/task_reviewer.md', 'record the search command in the report', 'record the search in the report'),
    'L1-A2-find-order': ('skills/strict-delivery/prompts/task_reviewer.md', "run each finding's search again before you judge the fix", "run each finding's search again after you judge the fix"),
    'L1-A2-impl-refused': ('skills/strict-delivery/prompts/implementer.md', 'is narrowed, its input refused, or reported', 'is narrowed, its input accepted, or reported'),
    'L1-A4-fold-new': ('skills/strict-delivery/prompts/controller.md', 'and a new task only when no such task exists or the fix is too large', 'and a new task when no such task exists or the fix is too large'),
    'L1-D3-denial-agent': ('skills/strict-delivery/prompts/controller.md', 'so you never run it another way and never ask another agent to run it.', 'so you never run it another way.'),
    'L1-SE1-owner': ('docs/strict-delivery/specs/2026-10-31-strict-delivery-framework-design.md', 'reviewed as a delta (process learnings A1; owner 2026-11-24)', 'reviewed as a delta (process learnings A1)'),
    'L1-SE2-rereview': ('docs/strict-delivery/specs/2026-10-31-strict-delivery-framework-design.md', 'a re-review first runs each search again and reports a missing member as a finding', 'a re-review reports a missing member as a finding'),
    'L1-SE3-planned': ('docs/strict-delivery/specs/2026-10-31-strict-delivery-framework-design.md', 'recommends a planned task of the same stream whose files include a path the findings name', 'recommends a task whose files include a path the findings name'),
    'L1-SE4-verbatim': ('docs/strict-delivery/specs/2026-10-31-strict-delivery-framework-design.md', 'surfaces the denial to the owner, quoted verbatim; the same effect', 'surfaces the denial to the owner, quoted verbatim; the effect'),
    'L1-PB1-delta': ('playbook/review.md', 'An update from the base branch after this review is reviewed as a delta:', 'An update from the base branch after this review is reviewed as a whole:'),
    'L1-PB2-rerun': ('playbook/review.md', 'the fix tests each member, and a re-review first runs the search again', 'the fix tests each member, and a re-review runs the search again'),
    'L1-PB3-new': ('playbook/review.md', 'and a new task only when no such task exists or the fix is too large for that task', 'and a new task when no such task exists or the fix is too large for that task'),
    'L1-PB4-waits': ('playbook/sessions.md', "is the same action and waits for the owner's answer too; a resumed agent", 'is the same action; a resumed agent'),
    'R1-DELTA_CTRL-controller': ('skills/strict-delivery/prompts/controller.md', 'changed beyond fix diffs that were reviewed, or a gate is red. Write the ledger', 'changed beyond fix diffs that were reviewed. Write the ledger'),
    'R1-DELTA_CTRL-stream_controller': ('skills/strict-delivery/prompts/stream_controller.md', 'changed beyond fix diffs that were reviewed, or a gate is red. Write the ledger', 'changed beyond fix diffs that were reviewed. Write the ledger'),
    'R1-DELTA_FR-suite': ('skills/strict-delivery/prompts/final_reviewer.md', 'and one full suite on the new head. First check', 'and one full suite on the old head. First check'),
    'R1-SE-L1-1-gate': ('docs/strict-delivery/specs/2026-10-31-strict-delivery-framework-design.md', 'changed beyond fix diffs that were reviewed, or a gate is red. A defect the stream-end', 'changed beyond fix diffs that were reviewed. A defect the stream-end'),
    'R1-PB-L1-1-gate': ('playbook/review.md', 'changed beyond reviewed fix diffs, or a gate is red. A branch ends', 'changed beyond reviewed fix diffs. A branch ends'),
}
KILL = {
    'L1-A1-ctrl-uses': ('tests.test_prompt_learnings',),
    'L1-A1-fr-blocked': ('tests.test_prompt_learnings',),
    'L1-A2-find-search': ('tests.test_prompt_learnings',),
    'L1-A2-find-order': ('tests.test_prompt_learnings',),
    'L1-A2-impl-refused': ('tests.test_prompt_learnings',),
    'L1-A4-fold-new': ('tests.test_prompt_learnings',),
    'L1-D3-denial-agent': ('tests.test_prompt_learnings',),
    'L1-SE1-owner': ('tests.test_prompt_learnings',),
    'L1-SE2-rereview': ('tests.test_prompt_learnings',),
    'L1-SE3-planned': ('tests.test_prompt_learnings',),
    'L1-SE4-verbatim': ('tests.test_prompt_learnings',),
    'L1-PB1-delta': ('tests.test_prompt_learnings',),
    'L1-PB2-rerun': ('tests.test_prompt_learnings',),
    'L1-PB3-new': ('tests.test_prompt_learnings',),
    'L1-PB4-waits': ('tests.test_prompt_learnings',),
    'R1-DELTA_CTRL-controller': ('tests.test_prompt_learnings',),
    'R1-DELTA_CTRL-stream_controller': ('tests.test_prompt_learnings',),
    'R1-DELTA_FR-suite': ('tests.test_prompt_learnings',),
    'R1-SE-L1-1-gate': ('tests.test_prompt_learnings',),
    'R1-PB-L1-1-gate': ('tests.test_prompt_learnings',),
}
