# Roadmap

What comes after v0.1. Where v0.1 stands is on the [status](status.md) page; back to the
[README](../README.md).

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

Added to the design on 2026-11-29 (stage F, with the rules above): planted bugs that run only the
tests that cover their line and only when their dependencies changed, with a sampled run on each
pull request and a full run at the end of a stream (V2-64, V2-65); and a CI template that is
several path-triggered workflows, one per kind of check, instead of one large workflow (V2-66).
Task and block sizing, which would raise how much code each review and CI round covers, is a
proposal for the owner to decide (V2-63).

## v0.3 (candidates)

Tracked in `docs/strict-delivery/specs/2026-11-26-v03-candidates.md` (on `block/docs-resume`
until it merges); none of these is designed yet:

- Windows support
- agent harnesses other than Claude Code
- CI systems other than GitHub Actions
- optional language-specific lint adapters
- a strict pre-commit cell that also runs the touched tests
- starter tests for projects that have none

## Open source

After the v0.1.0 tag the repository is set up for outside contributors. First drafts of the
[contributing guide](../CONTRIBUTING.md) and the [security policy](../SECURITY.md) exist; the rest
(a code of conduct, governance, issue and pull request templates, code owners, branch protection
and required checks, secret scanning, dependency updates) waits for the owner's decisions after v0.1.
