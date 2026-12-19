# R3.1 mutant table (Task R3.1: the PostToolUse Read handler writes read receipts; the SessionStart handler prints the
# required reads). CI table format: exactly the literal assignments M, KILL and GUARD (the retired CI mutation runner
# _literal_assignments). Stream-common :84-90 and :92 as narrowed by the owner's delegation (controller 13): both handlers
# read paths or write the receipts file, so this is risky code: per-operand ids only on the guard conditions the task adds
# (a refusal, the never-block catch, a path or input check), each comparison by its boundary variants only, one id per
# distinct message; every other changed line one hand-picked id; no per-operand id on an operand the generated path matrix
# (test_path_matrix, rows 21 and 26) already enumerates. No id sits on a line of a test module, none on tests/helpers.py.
# Ids PR-* mutate gates/hooks/post_read.py and are killed by tests.test_hook_entry; ids SS-* mutate
# gates/hooks/session_start.py and are killed by tests.test_hook_session_start. GUARD lists the ids that sit on a refusal,
# the never-block catch or a path or input check.
M = {
    # dropped PR-exact-isinstance: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped PR-exact-off: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped PR-exact-msg: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped PR-config-off: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped PR-config-return: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped PR-input-isinstance: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped PR-input-off: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped PR-input-dict: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped PR-input-label: the check name of the one input message, which PR-input-msg already mutates (duplicate message, line 70) (:84.1, line 100)
    # dropped PR-input-return: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped PR-record-args: swaps the arguments of the receipts.record call; an argument, not a condition (:84.1, line 100)
    # dropped PR-record-agent: replaces an argument of the receipts.record call; an argument, not a condition (:84.1, line 100)
    # dropped PR-record-removed: removes the receipts.record call statement; a call, not a condition (:84.1, line 100)
    # dropped PR-catch-base: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped PR-catch-escape: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped PR-line-stream: swaps the stream of the one sys.stderr.write call; a call, not a condition (:84.1, line 100)
    # dropped SS-exact-isinstance: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped SS-exact-msg: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped SS-handoff-reads-guard: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped SS-handoff-reads-abs: replaces the path argument of the context.handoff_reads call; an argument, not a condition (:84.1, line 100)
    # dropped SS-handoff-reads-text: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped SS-handoff-reads-extend: removes the reads.extend(found) call statement; a call, not a condition (:84.1, line 100)
    # removed SS-reads-passed: its line (the _context_lines call) gained the counts argument (line 76); the id was a call argument, not a condition (line 100, :84.1)
    # removed SS-lines-wired: its line (the _context_lines call) gained the counts argument (line 76); the id was a call statement, not a condition (line 100, :84.1)
    # dropped SS-ctx-load-catch: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped SS-ctx-load-label: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # re-pointed SS-no-kinds-every (line 76): its return value became `out` (the handoff lines, F1)
    # dropped SS-no-kinds-every: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped SS-every-name: replaces the constant "every" in names = ["every"]; a constant, not a condition (:84.1, line 100)
    # dropped SS-kinds-order: reorders the names comprehension (its filter is unchanged); not a condition (:84.1, line 100)
    # dropped SS-every-kind: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped SS-heading: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped SS-fail-prefix: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped SS-extras-all: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped SS-extras-none: the other end of the one condition `name in context.HANDOFFS`, whose id SS-extras-all stays (one id per non-guard condition, line 70 and :84.1)
    # dropped SS-values-empty: replaces the values argument {} of the context.required call; an argument, not a condition (:84.1, line 100)
    # F5: the catch of that stat (F-20261210-q7cz); no id on the gitinfo.blob_ids call or the os.path.realpath call of session_start.py (calls, not conditions: :84.1, line 100)
    # dropped SS-read-rel: shifts the slice offset of rel = abs_path[...]; a constant in an expression, not a condition (:84.1, line 100)
    # dropped SS-read-why: replaces an argument of the read-line format; an argument, not a condition (:84.1, line 100)
    # dropped SS-read-lines: replaces the lines argument of the context.split call; an argument, not a condition (:84.1, line 100)
    # fix round 1, child 1 (F1 handoff reads never dropped silently, F7 blob-id line names the entry); F6 removed a line with no id
    # round 2 (mrjt): re-pointed, the message says `not added` since controller 23 (a read an `every` or non-taking entry prints is printed)
    # dropped SS-blob-catch: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped SS-blob-msg: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
}
KILL = {
}
GUARD = (
)
# dropped PR-catch-gateerror: proven e8a238e6, owner 3b / V2-64
# dropped PR-catch-label: proven e8a238e6, owner 3b / V2-64
# dropped PR-catch-typed: proven e8a238e6, owner 3b / V2-64
# dropped PR-config-label: proven e8a238e6, owner 3b / V2-64
# dropped PR-input-msg: proven e8a238e6, owner 3b / V2-64
# dropped PR-line-newline: proven e8a238e6, owner 3b / V2-64
# dropped SS-entry-catch: proven e8a238e6, owner 3b / V2-64
# dropped SS-exact-off: proven e8a238e6, owner 3b / V2-64
# dropped SS-handoff-reads-except: proven e8a238e6, owner 3b / V2-64
# dropped SS-np-always: proven e8a238e6, owner 3b / V2-64
# dropped SS-read-missing-text: proven e8a238e6, owner 3b / V2-64
# dropped SS-read-outside-off: proven e8a238e6, owner 3b / V2-64
# dropped SS-read-stat: proven e8a238e6, owner 3b / V2-64
# dropped: proven f769e1f18a8675a44ec06410095f8594b7bf1f2d tests=tests.test_hook_session_start.RequiredReadsTest.test_handoff_reads_taking_and_non_taking_kinds
# dropped: proven f769e1f18a8675a44ec06410095f8594b7bf1f2d tests=tests.test_hook_session_start.HandoffTest.test_handoff_lines,tests.test_hook_session_start.HandoffTest.test_handoff_lines_changed_plan_state,tests.test_hook_session_start.HandoffTest.test_malformed_beside_good_handoff,tests.test_hook_session_start.HandoffTest.test_program_resume_line,tests.test_hook_session_start.HandoffTest.test_resume_line_by_source,tests.test_hook_session_start.RequiredReadsTest.test_handoff_reads_taken_or_none
# dropped: proven f769e1f18a8675a44ec06410095f8594b7bf1f2d tests=tests.test_hook_session_start.RequiredReadsTest.test_handoff_reads_every_entry_equals_a_read,tests.test_hook_session_start.RequiredReadsTest.test_handoff_reads_every_only,tests.test_hook_session_start.RequiredReadsTest.test_handoff_reads_kinds_without_plan_and_stream_block,tests.test_hook_session_start.RequiredReadsTest.test_handoff_reads_no_kinds_no_every,tests.test_hook_session_start.RequiredReadsTest.test_handoff_reads_two_handoffs_counts,tests.test_hook_session_start.RequiredReadsTest.test_session_start_prints_required_reads,tests.test_hook_session_start.RequiredReadsTest.test_unicode_printed_escape_not_added_line
# dropped: proven f769e1f18a8675a44ec06410095f8594b7bf1f2d tests=tests.test_hook_session_start.RequiredReadsTest.test_handoff_reads_every_entry_equals_a_read,tests.test_hook_session_start.RequiredReadsTest.test_handoff_reads_every_only,tests.test_hook_session_start.RequiredReadsTest.test_handoff_reads_kinds_without_plan_and_stream_block,tests.test_hook_session_start.RequiredReadsTest.test_handoff_reads_no_kinds_no_every,tests.test_hook_session_start.RequiredReadsTest.test_handoff_reads_two_handoffs_counts,tests.test_hook_session_start.RequiredReadsTest.test_session_start_prints_required_reads,tests.test_hook_session_start.RequiredReadsTest.test_unicode_printed_escape_not_added_line
# dropped: proven f769e1f18a8675a44ec06410095f8594b7bf1f2d tests=tests.test_hook_session_start.RequiredReadsTest.test_blob_id_failure_unreadable_file,tests.test_hook_session_start.RequiredReadsTest.test_handoff_reads_every_entry_equals_a_read,tests.test_hook_session_start.RequiredReadsTest.test_handoff_reads_every_only,tests.test_hook_session_start.RequiredReadsTest.test_handoff_reads_kinds_without_plan_and_stream_block,tests.test_hook_session_start.RequiredReadsTest.test_handoff_reads_refused,tests.test_hook_session_start.RequiredReadsTest.test_handoff_reads_taken_or_none,tests.test_hook_session_start.RequiredReadsTest.test_handoff_reads_taking_and_non_taking_kinds,tests.test_hook_session_start.RequiredReadsTest.test_session_start_entry_problems
# dropped: proven f769e1f18a8675a44ec06410095f8594b7bf1f2d tests=tests.test_hook_session_start.RequiredReadsTest.test_session_start_entry_problems
# dropped: proven f769e1f18a8675a44ec06410095f8594b7bf1f2d tests=tests.test_hook_session_start.RequiredReadsTest.test_session_start_entry_problems
# dropped: proven f769e1f18a8675a44ec06410095f8594b7bf1f2d tests=tests.test_hook_session_start.RequiredReadsTest.test_session_start_entry_problems
# dropped: proven f769e1f18a8675a44ec06410095f8594b7bf1f2d tests=tests.test_hook_session_start.RequiredReadsTest.test_session_start_entry_problems
# dropped: proven f769e1f18a8675a44ec06410095f8594b7bf1f2d tests=tests.test_hook_session_start.RequiredReadsTest.test_session_start_entry_problems
# dropped: proven f769e1f18a8675a44ec06410095f8594b7bf1f2d tests=tests.test_hook_session_start.RequiredReadsTest.test_session_start_required_argument_types,tests.test_hook_session_start.RequiredReadsTest.test_session_start_required_raises
# dropped: proven f769e1f18a8675a44ec06410095f8594b7bf1f2d tests=tests.test_hook_session_start.RequiredReadsTest.test_base_exception_group_never_blocks
# dropped: proven f769e1f18a8675a44ec06410095f8594b7bf1f2d tests=tests.test_hook_session_start.RequiredReadsTest.test_session_start_every_kind,tests.test_hook_session_start.RequiredReadsTest.test_session_start_prints_required_reads
# dropped: proven f769e1f18a8675a44ec06410095f8594b7bf1f2d tests=tests.test_hook_session_start.RequiredReadsTest.test_session_start_every_kind,tests.test_hook_session_start.RequiredReadsTest.test_session_start_prints_required_reads
