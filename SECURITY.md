# Security policy

> Draft: finalised in the open-source setup after the v0.1 tag.

strict-delivery is a framework whose job is to refuse unsafe work: its gates, hooks and prompt
blocks stop an agent or a person from skipping checks, bypassing review or changing what they
may not. A security issue here is therefore a way around one of those guards, or a way to make
the framework itself do harm.

## What counts as a security issue

- A bypass of a guard or refusal: a command, path, option or input that a gate, a Claude Code
  hook or a git hook is meant to refuse (for example a forbidden Bash command, a protected path,
  a write outside the repository root, a push or merge the rules forbid) and that is accepted.
- A gate that reports PASS when its check should fail, for a case the specs say it must refuse.
- Writing, moving or deleting a file outside the places the framework is allowed to write, or
  following a symlink or a swapped path component out of the repository.
- Running code from input the framework should only read as data: a decision, finding, claim,
  config, handoff, ledger or plan file, a branch name or a commit message.
- Leaking a secret or personal data through a framework output, record or CI log.
- A weakness in the CI workflows or the release script that lets an outside change run with
  more rights than it should.

Not a security issue: a bug that makes a gate refuse something it should accept, a typo, a
missing feature, or a disagreement with a rule; report those as ordinary issues.

## Supported versions

None yet: the framework is pre-release and has no tagged version (see the
[status](docs/status.md) page). Once v0.1.0 is tagged, the supported versions will be listed here.

## Reporting a vulnerability

Use GitHub's private vulnerability reporting for this repository: open the repository's
"Security" tab and choose "Report a vulnerability". Do not open a public issue or pull request
for a vulnerability. Include what you did, what you expected and what happened, and the commit
or version you tested.

You will get a reply on the same report. How quickly, and how fixes and disclosure are handled,
will be set in the open-source setup after the v0.1 tag; until then reports are handled on a
best-effort basis.
