# Status

Where the build of strict-delivery stands on 2026-11-30 (main at 288019f, the merge of pull request
#70). The repository builds itself with its own process, so the history, ledger and plan are
public on purpose, including what has gone slower than planned and why. The ledger is under
`.strict-delivery/state/plans/2026-10-31-strict-delivery-framework/`. Back to the [README](../README.md).

Nothing is installable yet: `init`, `doctor` and `upgrade` are not merged. The plugin will be
enabled in this repository once its Bash hook lands (see "Where v0.1 stands").

## Done so far

- Schemas and the YAML subset parser; the shared gate library
- Gates: `schema`, `decisions`, `register`, `cites`, `claims`, `dispatch`, `streams`, `context`, `index`, `drift`, `checkpoint`, evidence and mutation-transcript checks; `run_all` runs every enabled gate in one command
- Record tools: decisions, findings (with loop fields), claims; `loopstats`, the fix-loop stopping math
- Stack command detection (the input for `init`); config profiles, presets, overrides and their checks (#38)
- Base playbook, the skill and the agent prompt blocks, with a checker for their text, and the process learnings rolled into them (L1.1, #56)
- Programs of parallel streams: vocabulary, handoff and ledger schemas, the `program` command, owner questions, automatic continuation, merge policy and clean-up pull requests (#29-#35)
- Context, overview and drift: context files and read receipts, the generated overview, checkpoints, drift facts (#33, #37, #39, #43), and the drift hardening (5c.4, #54)
- Claude Code hooks: the stream runtime, the Edit/Write and Agent hooks (#36, #42); the Bash hook is in its pull request (#58)
- Registry requests from the residual stream (#44); the `load` rel guard (#55)
- Plugin packaging: `plugin.json`, `marketplace.json`, the version check (#26)
- Gate output and command-line text identical on Python 3.9 and 3.13 (frozen Unicode and case-fold tables, a restricted argument parser)
- Plan rows for every task added during the build (#61)
- CI, rebuilt during the build to cut waiting:
  - the test suite split into parallel shard jobs (#40), with shard weights from measured CI times (#51);
  - mutation tests per pull request on CI, from tables in `.strict-delivery/mutants/` (#46), in 12 parallel jobs (#49), then 20 parts of up to 330 minutes each for the larger tables (#63, merged as a stopgap);
  - pull requests run Python 3.13 only, on Ubuntu alone while a draft (#79); a `full-matrix` label on a ready pull request adds Python 3.9, and every push to `main` runs all four cells (#51);
  - a newer push to a pull request cancels the older run (#51);
  - the test sandbox fixes git's whole environment (home, global config, no system or XDG config, no inherited `GIT_*`), so every test sees the same git (#52);
  - faster local fixtures through shared templates (#50);
  - a pull request that changes only documentation runs only a docs workflow (`docs.yml`: the gates and the test suite on ubuntu with Python 3.13), and the main workflow (the shards and the mutation jobs) does not start, chosen by path filters; the gates jobs of the main workflow now run on ubuntu, so they no longer wait for a macOS slot (#64);
  - on pull requests, a failing test shard now cancels the other shards of that run (fail-fast, #69); the gates job is unchanged, and pushes to `main` keep running every cell to the end.
- Documentation: the README is a front page, with the status, architecture and roadmap pages split out of it, and first drafts of `CONTRIBUTING.md` and `SECURITY.md` (#65); a test that checks every relative link and heading anchor in those six documents (#65), made to refuse symlinked paths and headings with characters outside a stated set (#68), and to check every path component, with identical messages on Python 3.9 and 3.13 (#70)
- Flaky test checks: on 2026-11-29 a test on `main` failed once on a random decision id that happened to contain `q3` (see "Main CI flake" below); #66 fixed that class of checks (four bare short-id absence checks moved to one helper, with a test that forces the colliding id), and #67 hardened two similar checks in `tests/test_context_lib.py` (a review had named them as a possible flake; the task found they could not collide, and hardened them anyway)

Merged pull requests: #1-#52, #54-#56 and #61-#70.

Since the previous update of this page (2026-11-29, main at 34ff9aa): #65 to #70 merged (the README split, two flaky-test fixes, two rounds of the docs link checker, and fail-fast for pull-request shards).

### Main CI flake

On 2026-11-29 the CI run on `main` for the merge of #64 failed in one test, `tests.test_questions_cli.AskTests.test_ask_failure_stops_after_reporting` (macOS, Python 3.9): its check that the text `q3` was absent matched the random suffix of a decision id. #64 had not touched that test or the code it runs; the ledger put the odds at about 1 in a few hundred runs. #66 fixed it, and the CI runs on `main` for the merges of #65, #66, #67 and #68 all succeeded.

### Repository branches

On 2026-11-29 the repository had 152 remote branches. The owner asked for merged branches to be deleted and for GitHub to delete a pull request's branch when it merges: 120 remote branches already merged into `main` were deleted, and delete-on-merge was turned on. 32 remote branches were left (`main`, 31 unmerged: open pull requests, `block/docs-resume`, paused stream work and three old branches to review at the open-source setup). Local branches and worktrees were not touched. A branch whose pull request has merged is never pushed to again; work continues on a new branch from `main`.

## Where v0.1 stands

The work runs as five parallel streams. Every code pull request gets task reviews, a final
review, mutation evidence for its pinned findings and a green CI run on its exact head before
it merges.

| Stream | Done | Open pull request | Still to come |
|---|---|---|---|
| config | config profiles (#38) | `init`, the superpowers migration and `doctor` (PR-4d, #59): paused with a high finding open (`init` does not yet end with `doctor`), its fix in progress | one batch: `upgrade` (4e.1), the `init` follow-ups (4d.2-F), git hooks and `doctor` reading files from bytes (4d.4) and the rest of PR-4d's mutants; then this repository's adoption, fixtures and the `init` end-to-end tests |
| hooks | runtime, Edit/Write and Agent hooks (#36, #42) | the Bash hook (3b.2, #58): paused before its final review; dead-code removal and an update from main remain | the push, base, ref and `gh` refusal lists (3b.3) as a later pull request, with the 3b.2 follow-ups; then the plugin is enabled here |
| records | overview, checkpoints, drift (#37, #39, #41, #43), drift hardening (5c.4, #54) | none | the 5c.4 follow-ups and the tip-reader hardening, as one batch |
| residual | registry requests (#44), process learnings (#56), the `load` rel guard (#55) | the release script (6R.2, #57), the pull-request placeholder gate and git-quiet fixtures (L2.1a, #60) | one batch: L2.1b, L2.2, the release-script write race (6R.2-F), the rel-guard follow-up and the registry rows |
| ci | everything listed under CI above, including larger mutation jobs (CIcap2, #63), docs-only CI (#64), the flaky test checks (#66, #67) and fail-fast for pull-request shards (#69) | none | CImut first (see "Pause and run order"), with the CI review's items 2, 3 and 5; wave 2 after v0.1: cheaper fixtures in the heaviest test modules, batched git queries in the gates, a mutation split by expected run time |
| docs | the plan rows for every task added during the build (#61), the README status (#62), the README split and first open-source documents (#65), the docs link checker (#68, #70) | this status refresh | the open-source docs batch, with the link checker's queued low findings (a FIFO in place of a tracked file blocks its reader; a parent directory swapped between the check and the open is not caught, as its docstring states) |

After the streams: one adversarial verifier pass over everything each stream delivered,
then the `release` stream (end-to-end tests of the three profiles, the release script,
the changelog) and the 0.1.0 tag.

Estimate (program controller, 2026-11-29): the plugin enabled in this repository around 2026-12-04
to 2026-12-05, and the v0.1.0 tag around 2026-12-07 to 2026-12-09. Work pauses until the weekly
usage limit resets on 2026-12-03; no date is committed. Progress and every decision are in the
ledger under `.strict-delivery/state/plans/`.

### Pause and run order

All five streams are paused until the weekly usage limit resets on 2026-12-03. After the reset,
by the order recorded in the ledger on 2026-11-29: CImut first (the planted-bug work below), then
the streams one at a time (hooks #58, then residual, then config #59), not in parallel.

On 2026-11-29 the owner allowed a few more small tasks on the last few percent of the weekly
limit; they are #67 to #70 and this status refresh, all in the ci and docs streams (#66 fixed the
main CI flake and was dispatched by the controller). The pull
requests of the other streams (#57 to #60) are still open.

### Planted bugs: fewer, and cheaper to run

A "planted bug" is a deliberate defect put into the code to prove that a test can fail. A review
of every table in the repository (the ledger entry "Planted-bug table review", 2026-11-29) counted
17 tables with 2087 ids, and found that the old rules dropped only 40 of them, so the cost levers are elsewhere. The
owner adopted these cuts on 2026-11-29 and they are now framework rules in the v0.2 design
(V2-64, V2-65); the aim is a few hundred ids, not a measured figure yet:

- each planted bug runs only the tests that cover its line;
- it runs only when one of the files it depends on has changed since its last recorded proof (the
  module it changes, the test module that caught it, that test's helpers, the modules the changed
  function calls), and is otherwise reported as "proven at <commit>";
- every planted bug runs once in full at the end of a stream, with the final verifier;
- per-operand planted bugs only on guard conditions (refusal, permission, path and safety checks),
  and only the boundary variants of a comparison;
- on a pull request, CI runs a fixed 25 % sample of each table the pull request adds or changes,
  chosen by a seed recorded in the run, plus every id of a changed guard condition;
- no per-operand ids where a generated test matrix already enumerates the operand;
- a finding fixed with a red-on-parent transcript needs no extra planted bug for the same line.

Split CI workflows (V2-66) are also a framework rule now: the CI the framework installs is
several workflows, one per kind of check, each started by path filters so GitHub skips a whole
workflow before any runner starts. This repository follows it with the docs workflow (#64); the
mutation workflow comes with CImut.

### CI review: ranked wins

A read-only review of the CI workflow on 2026-11-29 (the ledger entry "CI workflow review"; run 46279152583 as the baseline: 18.4
minutes wall time uncontended, the macOS shards the critical path) ranked these:

1. Gates jobs on ubuntu instead of macOS (they waited 12 to 28 minutes for a macOS slot and held
   slots on cancelled runs): done in #64.
2. Parallel workers inside the macOS shards: about 8 minutes of wall time per pull request, an
   estimate not yet verified; CImut (the controller's decision, ledger 2026-11-29).
3. Recomputed shard weights: 1.9 to 3.3 minutes; CImut.
4. Fail fast on pull requests only: saves time on red runs only; done in #69 (the gates job is
   unchanged; when one shard fails first, the gate steps of another shard may be cancelled, so a
   gate failure can show only after the first failure is fixed).
5. Mutation jobs as a planned job with a dynamic matrix, so a pull request with no table runs none:
   CImut.
6. Shallower checkouts and caching: not worth doing now.

Main has no required status checks, so the path-filtered workflows do not leave a pull request
waiting for a check that never runs.

## How the build is going: where agent time goes

The build measures where its agents' time goes (a session-log reader; it becomes `gates
timeuse` in v0.2). It has gone much slower than planned: the original target was four days of
work, and the build was in its ninth when this was last measured (2026-11-29). The measurements
say why.

Share of agent time, against the targets, as last measured on 2026-11-29 (69.7 agent-hours so far
that day; these are the figures of the previous update, not re-measured on 2026-11-30):

| Where the time goes | 2026-11-28 | 2026-11-29 | Target |
|---|---|---|---|
| Gates, git, files and other tooling | 44.4 % | 40.7 % | at most 12 % |
| Running tests locally | 35.2 % | 35.5 % | at most 15 % |
| Coordinating | 5.9 % | 6.7 % | at most 20 % |
| Waiting for CI | 1.8 % | 5.9 % | at most 8 % with slot waits |
| Writing code | 7.0 % | 5.7 % | at least 35 % with reviewing |
| Reviewing | 2.5 % | 4.0 % | (in the 35 % above) |
| Waiting for test or mutation slots | 1.6 % | 0.5 % | (in the 8 % above) |
| Mutation runs locally | 1.4 % | 0.5 % | at most 3 % |
| Waiting for owner answers | under 1 % | 0.1 % | at most 5 % |

Writing code and reviewing together are under 10 % of agent time, against a target of 35 %.

### Causes

- **Waiting that looks like work.** Local test runs queued behind one another for 30-60 minutes
  at a time on a 10-core machine, and agents waited for CI and locks in polling loops, which the
  log reader counts as tooling. A large part of the 40 % "tooling" is waiting.
- **Too little code per review and CI round.** Tasks were small and each carried a fixed cost:
  a task review, a fix loop, finding records, mutation transcripts, mutant tables and a CI
  round. Several pull requests needed three to five review rounds for a few dozen changed lines.
- **Rounds spent on low findings.** When the fix loop reached its "low plateau", controllers
  often ran another round rather than recording the remaining low findings for a follow-up.
- **Findings that kept arriving.** Lists of cases (path pairs, name spellings, mutant operands)
  were written by hand, so each review found the next missing member.
- **Controller churn and limits.** Controllers ran out of budget every four to six hours and the
  next one re-read the state; there were three five-hour usage-limit stops in one day, and the
  weekly limit.
- **CI sized for less.** Mutation jobs hit their time limits when the tables grew.

### Done to improve it

- CI: parallel shards, mutation tests on CI, Python 3.13-only pull requests (Ubuntu alone while a
  draft, #79) with a `full-matrix` label, cancelled stale runs and measured shard weights: a typical
  pull-request CI run went from 44 to 18 minutes (#40, #46, #49, #51); docs-only pull requests run a
  docs workflow only (#64).
- Local tests: up to three small test runs now run at once instead of one; the test sandbox
  fixes git's environment so fixture templates can be shared safely (#50, #52).
- Rules adopted on 2026-11-28 and 2026-11-29:
  - review and CI run in parallel on the same head;
  - pull requests are batched, about one per stream per group of tasks, each task still reviewed;
  - at "low plateau" the open low findings are recorded for a named follow-up and the pull
    request goes to merge;
  - case lists are generated by a script, and reviews check the generator;
  - no polling: one waiting command that notifies;
  - local runs cover only the modules a change touches, wider checks run on CI;
  - an old mutant table is refreshed when its code changes, and code a change leaves dead is
    removed in the same pull request;
  - a decision that costs 1.5 times its estimate or more is raised to the owner at once;
  - planted bugs are cut as described under "Planted bugs" above.

### In progress and planned

- How big a task and a block should be, measured from every pull request so far (lines, tasks,
  review rounds, CI runs), so that each review and CI round covers far more code without
  lowering the quality or safety bar; the block cap per profile (see the profiles table in the
  [architecture](architecture.md) page) is under review (v0.2, V2-63).
- CImut (planted bugs that run only the tests that cover their line, only when their dependencies
  changed, sampled on pull requests; plus the CI review's items 2, 3 and 5: parallel workers in the macOS
  shards, recomputed shard weights, a planning job for the mutation jobs; item 4, fail fast on
  pull requests, is done in #69), then wave 2 after v0.1: cheaper fixtures in the heaviest
  test modules, batched git queries in the gates, and a mutation split by expected run time.
- A monitor that reads these shares during a build and adjusts safe settings (how many test runs
  and streams run at once) toward the targets; in v0.2, `gates timeuse` compares each share with
  its target and warns when a decision's cost passes its estimate.

What comes after v0.1 is on the [roadmap](roadmap.md).
