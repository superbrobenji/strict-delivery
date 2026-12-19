# L2.1b mutant table (Task L2.1b: the PR_BODY sentence in controller.md and stream_controller.md, spec edits SE-L2-1, SE-L2-3 and
# SE-L2-4, playbook edits PB-L2-1 and PB-L2-2; process learnings B5, C3). CI table format: the literal assignments M, KILL and
# GUARD (the retired CI mutation runner). Stream-common :70 as narrowed by the owner on 2026-11-28 and :72, and the planted-bug table under
# the five cuts: the prompt, spec and playbook lines L2.1b adds or changes are not risky code, so the table keeps hand-picked ids
# only: one per new sentence or doc edit (the sentence or edit deleted); the per-token ids are dropped under line 100 (below).
# No id sits on a line of a test module (tests/test_*.py, Q-RS9-1). GUARD is empty: no id sits on a refusal,
# permission, path or safety condition of code. Every killer was tests.test_prompt_learnings.
# Every id this table held was dropped as proven (the `# dropped` lines record each one); M and KILL are empty.
# Line 100 (owner 2026-12-10, "cut them"; residual controller 21, decision kept by the program controller): each sentence or
# doc edit keeps its one id, as a message keeps one (line 70); a second id on a token of the same sentence is dropped.
# dropped L2b-C3-ctl-tok-check: the token `check pr-body` in controller.md, a second id on the PR_BODY sentence (:84.1, line 100)
# dropped L2b-C3-sc-tok-check: the token `check pr-body` in stream_controller.md, a second id on the PR_BODY sentence (:84.1, line 100)
# dropped L2b-C3-ctl-tok-file: the token `--body-file` in controller.md, a second id on the PR_BODY sentence (:84.1, line 100)
# dropped L2b-C3-sc-tok-file: the token `--body-file` in stream_controller.md, a second id on the PR_BODY sentence (:84.1, line 100)
# dropped L2b-C3-ctl-tok-slot: the token `{{<name>}}` in controller.md, a second id on the PR_BODY sentence (:84.1, line 100)
# dropped L2b-C3-sc-tok-slot: the token `{{<name>}}` in stream_controller.md, a second id on the PR_BODY sentence (:84.1, line 100)
# dropped L2b-C3-ctl-tok-inline: the token `never with the body inline` in controller.md, a second id on the PR_BODY sentence (:84.1, line 100)
# dropped L2b-C3-sc-tok-inline: the token `never with the body inline` in stream_controller.md, a second id on the PR_BODY sentence (:84.1, line 100)
M = {
    # dropped L2b-C3-ctl-sentence: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped L2b-C3-sc-sentence: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped L2b-SE-L2-1: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped L2b-SE-L2-3: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped L2b-PB-L2-1: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
}
KILL = {
}
GUARD = ()
# dropped L2b-PB-L2-2: proven e8a238e6, owner 3b / V2-64
# dropped L2b-SE-L2-4: proven e8a238e6, owner 3b / V2-64
