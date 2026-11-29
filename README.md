# strict-delivery

A Claude Code plugin that brings a strict way of delivering software to any repository:
every change is tracked, every claim is checked, owner decisions are logged and binding,
agents are dispatched by role under a fixed contract, and gates enforce all of it in Claude
sessions and, optionally, in git hooks and CI. Large efforts run as programs of parallel
streams.

Status (2026-11-29): **pre-release, under active development toward v0.1.** Nothing here is
installable yet: `init`, `doctor` and `upgrade` are not merged. The plugin will be enabled in
this repository once its Bash hook lands (see "Where v0.1 stands"). The repository builds
itself with its own process, so the history, ledger and plan are public on purpose, including
what has gone slower than planned and why (see "How the build is going").

## What it will look like in your project (v0.1)

Install once per machine, then once per repository:

```
/plugin marketplace add superbrobenji/strict-delivery
/plugin install strict-delivery@strict-delivery
/strict-delivery:init
```

`init` proposes your existing test, lint and build commands, asks for a profile
(`light`, `standard`, `strict`), a model map, whether to install git hooks and a CI
workflow, and who merges pull requests, and offers to set up branch protection on the base
branch. It never overwrites your files; it writes its own files and managed blocks, adds the
subagent limits to `.claude/settings.json`, and can move existing superpowers docs under
`docs/strict-delivery/` (with `git mv`, rewriting references to them). It refuses path
settings that `doctor` would then report as broken, and it ends by running `doctor`:

```
.strict-delivery/config.yml      settings: profile, commands, model tiers, budgets
.strict-delivery/context.yml     what each session and role must read
.strict-delivery/state/          decisions, findings, claims; plan and program records while live
docs/strict-delivery/            architecture overview; specs, plans, reviews per effort
CLAUDE.md, .gitignore            a managed block each; your own text is untouched
.git/hooks/, .github/workflows/  optional extras
```

The gates engine, base playbook, agent prompt blocks and Claude Code hooks stay inside the
plugin and update with it. Gates run as `python3 -m gates` (Python 3.9+, standard library
only), so the target project can be in any language.

### Profiles

| | light | standard | strict |
|---|---|---|---|
| register row per change, binding decisions, no gate bypass | yes | yes | yes |
| claims register (doc statements checked) | no | yes | yes |
| dispatch contract and model tiers enforced | no | yes | yes |
| adversarial top-tier verifier per stream | no | no | yes |
| mutation proof that tests can fail | no | per finding | every pin |
| pre-commit | schema, register, decisions gates | `run_all` (every gate) | `run_all`, then `commands.test` |
| tasks per block | no cap | 5 | 3 (under review, see below) |

This repository is configured as `strict`. `run_all`, the git hooks and CI already enforce it
here; the Claude Code hooks are being finished (the Bash hook is the last one), and until the
plugin is enabled the agents follow the remaining rules by hand.

## Repository layout

The product (what ships in the plugin):

- `gates/`: the gates engine (`gate_*.py`), its library (`lib/`), record tools (`tools/`) and schemas (`schemas/`)
- `playbook/`: the base rules people and agents follow
- `skills/strict-delivery/`: the Claude Code skill and one prompt block per agent role
- `tests/`: the framework's test suite (run on Python 3.9 and 3.13)

How the framework is being built (process for this repository only):

- `docs/strict-delivery/specs/`: the design specs, the source of truth
- `docs/strict-delivery/plans/`: the implementation plan (blocks and tasks)
- `.strict-delivery/`: this repository's own config and run state (ledger, handoffs, mutation transcripts, mutant tables)
- `CLAUDE.md`, `.claude/`: rules and settings for agents working here

`main` is protected: every change lands by pull request, administrators included, as a merge commit.

## Done so far

- Schemas and the YAML subset parser; the shared gate library
- Gates: `schema`, `decisions`, `register`, `cites`, `claims`, `dispatch`, `streams`, `context`, `index`, `drift`, `checkpoint`, evidence and mutation-transcript checks; `run_all` runs every enabled gate in one command
- Record tools: decisions, findings (with loop fields), claims; `loopstats`, the fix-loop stopping math
- Stack command detection (the input for `init`); config profiles, presets, overrides and their checks (#38)
- Base playbook, the skill and the agent prompt blocks, with a checker for their text, and the process learnings rolled into them (L1.1, #56)
- Programs of parallel streams: vocabulary, handoff and ledger schemas, the `program` command, owner questions, automatic continuation, merge policy and clean-up pull requests (#29-#35)
- Context, overview and drift: context files and read receipts, the generated overview, checkpoints, drift facts (#33, #37, #39, #43)
- Claude Code hooks: the stream runtime, the Edit/Write and Agent hooks (#36, #42); the Bash hook is in its pull request (#58)
- Registry requests from the residual stream (#44)
- Plugin packaging: `plugin.json`, `marketplace.json`, the version check (#26)
- Gate output and command-line text identical on Python 3.9 and 3.13 (frozen Unicode and case-fold tables, a restricted argument parser)
- CI, rebuilt during the build to cut waiting:
  - the test suite split into parallel shard jobs (#40), with shard weights from measured CI times (#51);
  - mutation tests per pull request on CI, from tables in `.strict-delivery/mutants/` (#46), in 12 parallel jobs (#49);
  - pull requests run Python 3.13 only; a `full-matrix` label adds Python 3.9, and every push to `main` runs all four cells (#51);
  - a newer push to a pull request cancels the older run (#51);
  - the test sandbox fixes git's whole environment (home, global config, no system or XDG config, no inherited `GIT_*`), so every test sees the same git (#52);
  - faster local fixtures through shared templates (#50).

Merged pull requests: #1-#52 and #56.

## Where v0.1 stands

The work runs as five parallel streams. Every code pull request gets task reviews, a final
review, mutation evidence for its pinned findings and a green CI run on its exact head before
it merges.

| Stream | Done | Open pull request | Still to come |
|---|---|---|---|
| config | config profiles (#38) | `init`, the superpowers migration and `doctor` (PR-4d, #59): its last planned step (`init` ending with `doctor`) is in progress | one batch: `upgrade` (4e.1), the `init` follow-ups (4d.2-F), git hooks and `doctor` reading files from bytes (4d.4) and the rest of PR-4d's mutants; then this repository's adoption, fixtures and the `init` end-to-end tests |
| hooks | runtime, Edit/Write and Agent hooks (#36, #42) | the Bash hook (3b.2, #58), in its final round | the push, base, ref and `gh` refusal lists (3b.3) with the 3b.2 follow-ups, as one pull request; then the plugin is enabled here |
| records | overview, checkpoints, drift (#37, #39, #41, #43) | drift hardening (5c.4, #54), at merge | the 5c.4 follow-ups and the tip-reader hardening, as one batch |
| residual | registry requests (#44), process learnings (#56) | the release script (6R.2, #57), the `load` rel guard (#55), the pull-request placeholder gate and git-quiet fixtures (L2.1a, #60) | one batch: L2.1b, L2.2, the release-script write race (6R.2-F), the rel-guard follow-up, registry rows |
| ci | everything listed under CI above | larger mutation jobs (CIcap2) | wave 2 after v0.1: cheaper fixtures in the heaviest test modules, batched git queries in the gates, a mutation split by expected run time |
| docs | | the plan rows for every task added during the build (#61) | |

After the streams: one adversarial verifier pass over everything each stream delivered,
then the `release` stream (end-to-end tests of the three profiles, the release script,
the changelog) and the 0.1.0 tag.

Estimate (ledger, 2026-11-29 17:00): the plugin enabled in this repository around 2026-12-04
to 2026-12-05, and the v0.1.0 tag around 2026-12-07 to 2026-12-09. Work pauses until the weekly
usage limit resets on 2026-12-03; no date is committed. Progress and every decision are in the
ledger under `.strict-delivery/state/plans/`.

## How the build is going: where agent time goes

The build measures where its agents' time goes (a session-log reader; it becomes `gates
timeuse` in v0.2). It has gone much slower than planned: the original target was four days of
work, and the build is now in its ninth. The measurements say why.

Share of agent time, against the targets (2026-11-29: 69.7 agent-hours so far that day):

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

- CI: parallel shards, mutation tests on CI, Python 3.13-only pull requests with a `full-matrix`
  label, cancelled stale runs and measured shard weights: a typical pull-request CI run went from
  44 to 18 minutes (#40, #46, #49, #51).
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
  - a decision that costs 1.5 times its estimate or more is raised to the owner at once.

### In progress and planned

- How big a task and a block should be, measured from every pull request so far (lines, tasks,
  review rounds, CI runs), so that each review and CI round covers far more code without
  lowering the quality or safety bar; the block cap per profile above is under review (v0.2,
  V2-63).
- Larger CI mutation jobs (CIcap2), then wave 2 after v0.1: cheaper fixtures in the heaviest
  test modules, batched git queries in the gates, and a mutation split by expected run time.
- A monitor that reads these shares during a build and adjusts safe settings (how many test runs
  and streams run at once) toward the targets; in v0.2, `gates timeuse` compares each share with
  its target and warns when a decision's cost passes its estimate.

## v0.2 (designed, planning in progress)

v0.2 makes the framework faster to deliver with, without lowering the quality bar. Its
design is approved: `docs/strict-delivery/specs/2026-11-26-v02-design.md`, on the
`block/docs-resume` branch until it merges. Work starts after the v0.1.0 tag, with a target
of under one week from the start of v0.2 work to the v0.2 tag (one more week of leeway). It
is built in stages, each merged before the next:

1. Stage B, the tool gaps that slowed v0.1 down: who found a finding and in which round;
   loop statistics that count only a task's own review findings; findings that close
   automatically once the fix is merged and its test pinned; briefs with empty sections refused.
2. Stage A, records and process tooling: a finding records every member of its class; a fixed
   hardening section in every input-domain table, with generated path matrices; a schema for
   every record kind; handoffs written only by a tool; `gates timeuse` against targets, with
   cost-overrun warnings; review and CI in parallel; batch sizing.
3. Stage C, the recorded fixes: one shared safe-read helper and the open findings left from
   v0.1; git 2.30 as the minimum version.
4. Stage F, CI and mutation rules: mutation tests per pull request, per operand in risky code;
   old mutant tables refreshed and dead code removed with each change; the full suite on a pull
   request is CI on its exact head; a CI template that runs the newest runtime on pull requests,
   every runtime on the base branch and cancels stale runs; CI optional, with local `gates
   suite` and `gates mutants` as the fallback.
5. Stage D (v0.2.1), gates, views and stated limits: automatic clean-up of merged work; role and
   method rules turned into gates; required config keys; pressure-test scenarios for agents;
   checks on merge, cherry-pick, revert and rebase commits; a program status view; re-run claims;
   an interactive `init`; drift checks for single plans; detection of orphaned agents.

## v0.3 (candidates)

Tracked in `docs/strict-delivery/specs/2026-11-26-v03-candidates.md` (on `block/docs-resume`
until it merges); none of these is designed yet:

- Windows support
- agent harnesses other than Claude Code
- CI systems other than GitHub Actions
- optional language-specific lint adapters
- a strict pre-commit cell that also runs the touched tests
- starter tests for projects that have none

## License

See [LICENSE](LICENSE).
