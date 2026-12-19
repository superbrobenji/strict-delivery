---
schema: handoff/1
block: program-controller
plan: docs/strict-delivery/plans/2026-10-31-strict-delivery-framework.md
specs:
  - docs/strict-delivery/specs/2026-10-31-strict-delivery-framework-design.md
  - docs/strict-delivery/specs/2026-10-31-programs-and-streams-design.md
  - docs/strict-delivery/specs/2026-11-02-session-resume-and-questions-design.md
branch: block/docs-resume
head: TBD_SET_AT_COMMIT
base: main at 89574d70
ledger: .strict-delivery/state/plans/2026-10-31-strict-delivery-framework/ledger.md
ledger_from: 2378
block_detail: program controller; no single block; coordinates hooks + config + docs + records + residual + release streams
next_task: hold until live subagents hand back; on hooks 36 DONE run `gh pr merge 91 --merge --admin --match-head-commit <new-head>` under Q-MERGE-95 (a) grant; on config 64 handback ledger + dispatch config 65 per the report's resume prompt; then dispatch docs 5 (D2 owed plan text) and records 37 (investigator against main 89574d70 then R1-R3 plan rows via superpowers:writing-plans).
findings_in_flight:
  - F-20261219-cmzk LOW v0.1.1 follow-ups (config)
  - F-20261219-umsk LOW Rq-7 investigation, umask 0o002 teardown, pre-existing in main (config)
  - G3 open HIGHs on main (9): w4im P3.2, 57w5 5b.1, 5hn2 5b.2, gbq9 + gn7w R2.1, nhwv residual-batch-1, ebuj + s5i8 CImut-T1, 33an 3b.3-G (per v01-remaining-work.md)
open_decisions: []
rulings: []
grant:
  - Q-MERGE-95 (a) 2026-12-19 owner "merge them": --admin merge for PR #95 (used, 89574d70) and PR #91 (pending rebase after hooks 36 DONE). Per-PR grant.
live_subagents:
  - agent: a2c6dd1099b8f4180
    task: hooks 36 rebase block/hooks-plg on main 89574d70 + conflict resolve + gate green + force-with-lease push + re-ready; no `gh pr merge` from this stream
    worktree: /home/benji/projects/personal/strict-delivery-worktrees/20261110-v01/hooks/plg-main
    transcript: /tmp/claude-1000/-home-benji-projects-personal-strict-delivery/78e38614-16b8-4663-896c-34ac55cb2df5/tasks/a2c6dd1099b8f4180.output
    last_record: (not re-read; harness notifies on handback)
    background_job_ids: []
  - agent: a3e42431a24138f5c
    task: config 64 — read v01-remaining-work.md against main 89574d70, decide stream-end (final_verifier over everything config delivered + PR-config) or batch-5-proposal (new batch plan via superpowers:writing-plans)
    worktree: /home/benji/projects/personal/strict-delivery-worktrees/20261110-v01/config/b4
    transcript: /tmp/claude-1000/-home-benji-projects-personal-strict-delivery/78e38614-16b8-4663-896c-34ac55cb2df5/tasks/a3e42431a24138f5c.output
    last_record: (not re-read)
    background_job_ids: []
worktrees:
  - path: /home/benji/projects/personal/strict-delivery
    branch: block/docs-resume
    head: TBD_SET_AT_COMMIT
    porcelain: (set by B7 before this commit)
  - path: /home/benji/projects/personal/strict-delivery-worktrees/20261110-v01/hooks/plg-main
    branch: block/hooks-plg
    head: f99136ec3919c40db5ddcb7e2be8cb298f43c39e (pre-rebase; hooks 36 will advance)
    porcelain: ""
  - path: /home/benji/projects/personal/strict-delivery-worktrees/20261110-v01/config/b4
    branch: block/config-b4
    head: 03e984e4bbc620ace2e9bfadd518e40aed5459d8 (now merged into main as 89574d70; worktree kept for config 64 stream-end work; wtclean will remove after config 64 handback)
    porcelain: ""
  - path: /home/benji/projects/personal/strict-delivery-worktrees/20261110-v01/hooks/hk33-kfix
    branch: hk33-kfix
    head: b087b6c856597f44c69487d8c03fd8b2f695f47f
    porcelain: ""
  - path: /home/benji/projects/personal/strict-delivery-worktrees/20261110-v01/hooks/hk33-s3b
    branch: hk33-s3b
    head: 75f8bc53050649ceca1ab984dba877ae77520690
    porcelain: ""
  - path: /home/benji/projects/personal/strict-delivery-worktrees/20261110-v01/hooks/hk33-s3b2
    branch: hk33-s3b2
    head: 96a9d79b46b3859724cfe3da6a1ddb40d1f085f3
    porcelain: ""
required_reads:
  - path: .superpowers/sdd/2026-10-31-strict-delivery-framework/v01-remaining-work.md
    why: v0.1 remaining work. Note the baseline is origin/main 0d48439a; PR #94 (86f45033) + PR #95 (89574d70) have since landed — re-derive state against main 89574d70 before dispatching (C3 commands/, C4 4e.3 files, C5 Rq-4-2/-3/-5 all now on main).
  - path: /home/benji/projects/personal/strict-delivery-worktrees/_program/stream-common.md
    why: common rules for every stream controller. Lines :75 review+CI parallel; :82 batch PRs; :99-111 cost estimating rules + shared-machine caps; :117 program-checkout reads by Read line range only; :120 one `python3 -m gates run_all`; :122 writing-plans skill before any new task's first dispatch.
  - path: /home/benji/projects/personal/strict-delivery-worktrees/_program/time-targets.md
    why: "time-use targets + tracking. After each merge and at least once a day, run timeuse.py + timeuse_flow.py and append `Time use <day>: <shares> | flow: <measures>` to the ledger; refresh time-use.html."
  - path: /home/benji/projects/personal/strict-delivery-worktrees/_program/cost-actuals.md
    why: every dispatch's estimate and actual, one row per child, appended by controller that ledgers the handback. Estimates from 85k + 1.2k x planned tool uses + touched-modules' run-minutes x runs; reviews x 1.25 till median falls below 1.1x.
  - path: /home/benji/projects/personal/strict-delivery/.superpowers/sdd/2026-10-31-strict-delivery-framework/owner-questions-pending.md
    why: open and answered owner questions. Q-MERGE-95 ANSWERED (a) 2026-12-19; Q-ENV-1 answered earlier (a pyenv). Remaining open questions below the ## Open head.
  - path: /home/benji/projects/personal/strict-delivery-worktrees/_program/par_suite.py
    why: Linux-adapted test runner. Default jobs=6 (8c/16t, leaves 4 threads for a second project). Two pinned interpreters at /home/benji/.pyenv/versions/3.9.25/bin/python3 and /home/benji/.pyenv/versions/3.13.18/bin/python3.
  - path: skills/strict-delivery/prompts/controller.md
    why: controller strict block (byte-for-byte source for every dispatch). Current origin/main copy; hash per `git show origin/main:skills/strict-delivery/prompts/controller.md | git hash-object --stdin`.
  - path: skills/strict-delivery/prompts/stream_controller.md
    why: stream controller strict block. Hash 97362e9f5a7eda4c71a5cf2984c30c4780e326cb.
  - path: skills/strict-delivery/prompts/investigator.md
    why: investigator strict block. Hash 1323fb0157d367ba90d13c070d1384dbc5cf2bf8.
skills:
  - strict-delivery
  - strict-delivery-repo
  - superpowers:subagent-driven-development
  - superpowers:writing-plans (invoke before any new task's first dispatch, e.g. hooks 37 ugj3, records 37 R1-R3, docs 5 D2)
  - superpowers:brainstorming (invoke for any new rule/feature/format with no settled design)
  - superpowers:verification-before-completion (invoke before claiming work complete; evidence before assertions)
batch_cut: none (owner batches by hand until decisions batch tool lands)
notes:
  - 2026-12-19 realignment: block/docs-resume merged origin/main (89574d70) in merge commit at commit of this handoff; gate.sh rewritten to `python3 -m gates run_all` (strict-profile 7 checks) with arm-a-check preamble (AC power + wall-clock deadline + setsid timeout); cost-actuals.md rows added for hooks 34, config 62, hooks 35, config 63; Time use 2026-12-19 ledger line + flow line appended; wtclean dry showed 20 removable worktrees (apply held until config 64 handback since it uses config/b4); tmpclean dry empty.
  - Known gaps still open: handoff.md field check (by hand until Task P1.3 gives `python3 -m gates check checkpoint --plan <plan>`); in-force.md missing (program unregistered 3.2); no status page (program unregistered); config.yml commands.test still names mac paths (works on CI via setup-python; pre-push hook would fail locally — not installed); dispatch briefs so far wrote ceilings (800k/340m) not itemized estimates (future dispatches should follow 85k + 1.2k x tool uses + run-minutes).
resume_prompt: |
  Program controller resume for 20261110-v01 after this handoff. Invoke strict-delivery, strict-delivery-repo, superpowers:subagent-driven-development. Read whole: this handoff; the v01-remaining-work.md (noting its 0d48439a baseline is 2 PRs stale against main 89574d70); stream-common.md :1-:123; time-targets.md; cost-actuals.md tail; owner-questions-pending.md. Dispatch a read-only program investigator (G1-G4) against the live state and ledger. Then: (1) check for live subagent handbacks (hooks 36 for PR #91 rebase; config 64 for stream-end vs batch-5 decision); (2) on hooks 36 DONE run `gh pr merge 91 --merge --admin --match-head-commit <new-head>` under Q-MERGE-95 (a) grant; (3) on config 64 handback ledger + dispatch config 65 per the report's resume prompt; (4) dispatch docs 5 (D2 owed plan text) and records 37 (investigator against main 89574d70 then write R1-R3 plan sections via superpowers:writing-plans) in parallel; (5) write `Time use <day>: ...` ledger line after each merge; (6) append cost-actuals.md row for each handback; (7) rewrite this handoff after each checkpoint commit.
---
