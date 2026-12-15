# Architecture

What is in this repository, what lands in a project that installs the plugin, and how the parts
fit. Status at v0.1 is on the [status](status.md) page; back to the [README](../README.md).

## Repository layout

The product (what ships in the plugin):

- `gates/`: the gates engine (`gate_*.py`), its library (`lib/`), record tools (`tools/`) and schemas (`schemas/`)
- `playbook/`: the base rules people and agents follow
- `skills/strict-delivery/`: the Claude Code skill and one prompt block per agent role
- `hooks/`, `.claude-plugin/`: the Claude Code hook registrations and the plugin and marketplace manifests
- `profiles/`, `templates/`: the three profile presets and the files `init` writes into a project
- `tests/`: the framework's test suite (run on Python 3.9 and 3.13)

How the framework is being built (process for this repository only):

- `docs/strict-delivery/specs/`: the design specs, the source of truth
- `docs/strict-delivery/plans/`: the implementation plan (blocks and tasks)
- `.strict-delivery/`: this repository's own config and run state (ledger, handoffs, mutation transcripts, mutant tables)
- `CLAUDE.md`, `.claude/`: rules and settings for agents working here
- `docs/`: these pages ([status](status.md), [roadmap](roadmap.md)) and, for the open-source setup, [CONTRIBUTING.md](../CONTRIBUTING.md) and [SECURITY.md](../SECURITY.md) at the root

`main` is protected: every change lands by pull request, administrators included, as a merge commit.

## What lands in a project (v0.1)

This section is the design for v0.1, not what is on `main` today: `init` and `doctor` are in progress (#59, open) and
`upgrade` is not merged (see [status](status.md)). When `init` ships it will write these files into the
target repository (it never overwrites yours; see the [README](../README.md) for how it is used):

```
.strict-delivery/config.yml      settings: profile, commands, model tiers, budgets
.strict-delivery/context.yml     what each session and role must read
.strict-delivery/state/          decisions, findings, claims; plan and program records while live
docs/strict-delivery/            architecture overview; specs, plans, reviews per effort
CLAUDE.md, .gitignore            a managed block each; your own text is untouched
.git/hooks/, .github/workflows/  optional extras
```

By the same design `init` can move existing superpowers docs under `docs/strict-delivery/` (with `git mv`,
rewriting references to them), refuses path settings that `doctor` would then report as broken, and ends
by running `doctor`; the last step is the open high finding in #59.

The gates engine, base playbook, agent prompt blocks and Claude Code hooks stay inside the
plugin and update with it. Gates run as `python3 -m gates` (Python 3.9+, standard library
only), so the target project can be in any language.

## How the parts fit

- The skill and the prompt blocks tell an agent how to work: its role, the contract it is
  dispatched under, and the rules of the playbook.
- The Claude Code hooks (`hooks/hooks.json`) run `python3 -m gates hook <event>` from the plugin
  directory at session start, on each prompt, before agent, Bash and edit tool calls, after reads
  and when a subagent stops; they refuse what the rules refuse. On `main` the agent, edit, prompt,
  session, read and subagent hooks are merged; the Bash hook is in progress (#58, open), so until it
  merges `main` has no Bash handler (`gates/hook.py` names `gates.hooks.pre_bash`, which is not in `gates/hooks/`).
- The gates (`python3 -m gates check <gate>`) read the project's records and files and report
  PASS or FAIL; `python3 -m gates run_all` runs every gate the profile enables. The same command
  runs in a Claude session, in an optional git hook and in an optional CI workflow, so the three
  agree.
- The record tools write the project's decisions, findings and claims under `.strict-delivery/state/`
  in a fixed, schema-checked format; the gates read them back.
- The profile (`light`, `standard`, `strict`) chooses which gates and checks are enabled.
- Large efforts run as programs of parallel streams: a program controller, one stream controller
  per stream, and workers dispatched by role under a fixed contract.

### Known limits of the Bash hook

The Bash hook reads the text of a command; it does not run the command and does not read every file git reads. These limits are
known, each with its record or row:

- The command-text checks have gaps:
  - Git's legacy remote sources (`.git/remotes/<name>` and `.git/branches/<name>`) and `url.<base>.insteadOf` are not read, so a fetch
    or pull whose refspec destination comes from one of them is not seen (finding F-20261210-xuaj, Task 3b.4, planned for v0.1.1).
  - A non-ASCII case alias of the base branch name is compared exactly, not folded. Only the ASCII case is folded: `Main` and
    `MAIN` count as `main`.
  - The plan's stated limits ("Stated limits (narrow promise)" in the Task 3b.3 row of
    [the framework plan](strict-delivery/plans/2026-10-31-strict-delivery-framework.md), line 3794): a host call that is not `git`
    or `gh` (`curl` with a token) passes; a `gh` alias or extension made before the session passes; a git external subcommand
    (`git mypush`, `git-push` on `PATH`) passes; a script file or interpreter whose command text names none of the checked words
    (`sh c.sh`, `python3 x.py`) passes, because its text is not in the command; host branch protection on the base branch is the
    backstop for a push the checks miss. One more limit is the code's, not the plan's: a command word split by an expansion
    (`git ${P}ush origin main`) passes. Words of a git write inside an interpreter's text (`python3 -c '...git push...'`) are
    refused, so they are not a limit.
  - Local base-branch moves outside these checks are covered by the host's branch rules where they are set; Task 3b.4 follows in v0.1.1.
- The commit hook's unstaged check (finding F-20261129-usi6) reads `git status`, not a content diff. A file under line-ending
  normalisation (`core.autocrlf` set to `true` or `input`, or `text` or `eol` attributes) can therefore be listed as unstaged, and the
  commit is refused until `git add` stages it again.

### Profiles

| | light | standard | strict |
|---|---|---|---|
| register row per change, binding decisions, no gate bypass | yes | yes | yes |
| claims register (doc statements checked) | no | yes | yes |
| dispatch contract and model tiers enforced | no | yes | yes |
| adversarial top-tier verifier per stream | no | no | yes |
| mutation proof that tests can fail | no | per finding | every pin |
| pre-commit | schema, register, decisions gates | `run_all` (every gate) | `run_all`, then `commands.test` |
| tasks per block | no cap | 5 | 3 (under review, see [status](status.md)) |

This repository is configured as `strict`. `run_all`, the git hooks and CI already enforce it
here; the Claude Code hooks are being finished (the Bash hook is the last one), and until the
plugin is enabled the agents follow the remaining rules by hand.
