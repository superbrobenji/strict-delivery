# L2.1b mutant table (Task L2.1b: the PR_BODY sentence in controller.md and stream_controller.md, spec edits SE-L2-1, SE-L2-3 and
# SE-L2-4, playbook edits PB-L2-1 and PB-L2-2; process learnings B5, C3). CI table format: the literal assignments M, KILL and
# GUARD (tests/ci_mutants.py). Stream-common :70 as narrowed by the owner on 2026-11-28 and :72, and the planted-bug table under
# the five cuts: the prompt, spec and playbook lines L2.1b adds or changes are not risky code, so the table keeps hand-picked ids
# only: one per new sentence or doc edit (the sentence or edit deleted); the per-token ids are dropped under line 100 (below).
# No id sits on a line of a test module (tests/test_*.py, Q-RS9-1). GUARD is empty: no id sits on a refusal,
# permission, path or safety condition of code. Every killer is tests.test_prompt_learnings. Ids and what each plants:
# L2b-C3-ctl-sentence, L2b-C3-sc-sentence: PR_BODY deleted from controller.md and from stream_controller.md
# L2b-SE-L2-1: the spec section 8a bullet "Test fixtures" deleted
# L2b-SE-L2-3: the spec section 11 clause on the body file deleted
# L2b-SE-L2-4: `pr-body` taken out of the spec section 13 list of gates in no list
# L2b-PB-L2-1: the playbook/review.md bullet "Test fixtures" deleted
# L2b-PB-L2-2: the playbook/streams.md "Pull-request flow" bullet on the body file deleted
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
    'L2b-C3-ctl-sentence': ('skills/strict-delivery/prompts/controller.md', " Before `gh pr create`, write the pull request's body to a file, each value copied from its record (the ledger, the review reports, the suite logs) and each value you do not have yet written as `{{<name>}}`; run `python3 -m gates check pr-body --body-file <file>` and open the pull request only when it passes, with `--body-file <file>`, never with the body inline.", ''),
    'L2b-C3-sc-sentence': ('skills/strict-delivery/prompts/stream_controller.md', " Before `gh pr create`, write the pull request's body to a file, each value copied from its record (the ledger, the review reports, the suite logs) and each value you do not have yet written as `{{<name>}}`; run `python3 -m gates check pr-body --body-file <file>` and open the pull request only when it passes, with `--body-file <file>`, never with the body inline.", ''),
    'L2b-SE-L2-1': ('docs/strict-delivery/specs/2026-10-31-strict-delivery-framework-design.md', '\n- Test fixtures: a test fixture that creates a git repository (an init, a clone, a bare remote) runs every git command in it with `maintenance.auto` set to `false` and `gc.auto` to `0`, so no detached auto-maintenance or garbage collection writes into a repository while a test reads it (process learnings B5; owner 2026-11-24). `review.md`, "Review methods".', ''),
    'L2b-SE-L2-3': ('docs/strict-delivery/specs/2026-10-31-strict-delivery-framework-design.md', " every pull request's body is written to a file before `gh pr create`, each value copied from its record and each value not yet known written as `{{<name>}}`, `python3 -m gates check pr-body --body-file <file>` passes on that file first, and `gh pr create` reads it with `--body-file`, so no unresolved placeholder reaches the host (process learnings C3; owner 2026-11-24);", ''),
    'L2b-SE-L2-4': ('docs/strict-delivery/specs/2026-10-31-strict-delivery-framework-design.md', '`checkpoint`, `cleanup` and `pr-body` are in no list', '`checkpoint` and `cleanup` are in no list'),
    'L2b-PB-L2-1': ('playbook/review.md', '\n- Test fixtures: a test fixture that creates a git repository (an init, a clone, a bare remote) runs every git command in it with `maintenance.auto` set to `false` and `gc.auto` to `0`, so no detached auto-maintenance or garbage collection writes into the repository while a test reads it.', ''),
    'L2b-PB-L2-2': ('playbook/streams.md', "- The pull request's body is written to a file before `gh pr create`, each value copied from its record and each value not yet known written as `{{<name>}}`; `python3 -m gates check pr-body --body-file <file>` passes on it first, and `gh pr create` reads it with `--body-file`.\n", ''),
}
KILL = {
    'L2b-C3-ctl-sentence': ('tests.test_prompt_learnings',),
    'L2b-C3-sc-sentence': ('tests.test_prompt_learnings',),
    'L2b-SE-L2-1': ('tests.test_prompt_learnings',),
    'L2b-SE-L2-3': ('tests.test_prompt_learnings',),
    'L2b-SE-L2-4': ('tests.test_prompt_learnings',),
    'L2b-PB-L2-1': ('tests.test_prompt_learnings',),
    'L2b-PB-L2-2': ('tests.test_prompt_learnings',),
}
GUARD = ()
