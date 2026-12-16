# strict-delivery

A Claude Code plugin that brings a strict way of delivering software to any repository:
every change is tracked, every claim is checked, owner decisions are logged and binding,
agents are dispatched by role under a fixed contract, and gates enforce all of it in Claude
sessions and, optionally, in git hooks and CI. Large efforts run as programs of parallel
streams.

**Status (2026-11-29): pre-release, under active development toward v0.1. Not installable yet.**

- `init`, `doctor` and `upgrade` are not merged, so there is nothing to install today; the
  plugin will be enabled in this repository once its Bash hook (#58) lands.
- Merged: the gates engine and `run_all`, the record tools, the base playbook, the skill and the
  agent prompt blocks, programs of parallel streams, context and drift checks, most Claude Code
  hooks, plugin packaging, and the CI pipeline (parallel shards, docs-only runs). CI runs no planted bugs: each is proved locally while its test is written, then dropped.
- Open: five streams (config, hooks, records, residual, ci), all paused until the weekly usage
  limit resets on 2026-12-03. After it: CImut (cheaper planted-bug runs), then the streams one at
  a time.
- Estimate: the plugin enabled here around 2026-12-04 to 2026-12-05, the v0.1.0 tag around
  2026-12-07 to 2026-12-09; no date is committed.
- The build has gone much slower than planned (four days of work targeted, now in its ninth),
  and the repository says so openly: writing code and reviewing were under 10 % of agent time
  on 2026-11-29, against a target of 35 %. The causes and the fixes are on the status page.

The repository builds itself with its own process, so its history, ledger and plan are public on
purpose.

## What it enforces

Three profiles, `light`, `standard` and `strict`, choose how much (the table is on the
[architecture](docs/architecture.md) page):

- every profile: a register row per change, binding owner decisions, no gate bypass;
- standard and strict: doc statements checked as claims, agents dispatched by role under a
  contract with model tiers, `run_all` before every commit, and
  mutation proof that tests can fail (per finding in standard, for every pin in strict);
- strict only: an adversarial top-tier verifier per stream.

## What it will look like in your project (v0.1)

Install once per machine, then once per repository:

```
/plugin marketplace add superbrobenji/strict-delivery
/plugin install strict-delivery@strict-delivery
/strict-delivery:init
```

`init` proposes your existing test, lint and build commands, asks for a profile (`light`,
`standard`, `strict`), a model map, whether to install git hooks and a CI workflow, and who merges
pull requests, and offers to set up branch protection on the base branch. It never overwrites your
files: it writes its own files and managed blocks, adds the subagent limits to
`.claude/settings.json`, can move existing superpowers docs under `docs/strict-delivery/`, and
ends by running `doctor`. The gates run as `python3 -m gates` (Python 3.9+, standard library only),
so your project can be in any language. The files it writes are listed on the
[architecture](docs/architecture.md) page.

## Install and quick start

These commands are the plan for v0.1; they do not work yet, because `init`, `doctor` and `upgrade`
are not merged and the plugin is not published as a release. Until the v0.1.0 tag:

- To follow the build, read the [status](docs/status.md) page and the ledger under
  `.strict-delivery/state/plans/`.
- To try the gates, clone this repository and run `python3 -m gates run_all` from its root. They
  are configured for this repository only; there is no installer for another project yet.
- To work on the framework, read [CONTRIBUTING.md](CONTRIBUTING.md) (a draft).

## Documentation

- [Status](docs/status.md): where v0.1 stands, what is done, the per-stream table, the estimate
  and where the agents' time goes.
- [Architecture](docs/architecture.md): the repository layout, what lands in a project, how the
  parts fit, and the three profiles.
- [Roadmap](docs/roadmap.md): v0.2, v0.3 and the open-source setup.
- [Contributing](CONTRIBUTING.md) and [Security](SECURITY.md): first drafts, finalised after the
  v0.1 tag.
- The design specs and the plan: `docs/strict-delivery/specs/` and `docs/strict-delivery/plans/`.

## License

MIT, see [LICENSE](LICENSE).
