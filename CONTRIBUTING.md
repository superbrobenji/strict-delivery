# Contributing to strict-delivery

> Draft: finalised in the open-source setup after the v0.1 tag.

This page starts from what the [README](README.md) and the repository's own process already say.
It will change before it is final; nothing here is a promise to outside contributors yet. The
framework is pre-release (see the [status](docs/status.md) page), and the repository is built
with its own process, so a contributor follows the same pipeline the maintainers do.

## How changes land

- `main` is protected. Nothing is pushed to it: every change lands by pull request, administrators
  included, as a merge commit.
- Work on a branch from `main`, push the branch and open a pull request. A pull request is
  merged only when its review is clean and CI is green on its exact head.
- A pull request that changes only documentation runs a smaller CI workflow (`docs.yml`); every
  other change runs the full one. A draft pull request runs Python 3.13 on Ubuntu only; a pull
  request that is ready for review runs Python 3.13 on Ubuntu and macOS, and a maintainer adds the
  `full-matrix` label when a change may behave differently on Python 3.9 (read on ready pull
  requests only).
- Merged branches are deleted by GitHub; start the next change from a fresh branch.

## The pipeline a change follows

1. Test first. Write the test, run it, and watch it fail for the reason you expect: a new test
   must fail on the parent commit (it is "red on the parent"), through the code path the
   product really uses, not through a helper written for the test.
2. Write the smallest change that makes it pass. A change that replaces or retires code also
   removes what it leaves dead (callers, stale comments, mutant ids).
3. Run the gates before every commit (see "Running the gates and the tests"). A red gate or a
   dirty tree blocks the commit. Stage your files by name.
4. Every statement you write (a commit message, a doc, a pull request body) is checked, not
   assumed: run the command that shows it, then a check that would show it false.
5. Review. A change gets a review before it merges, and a larger change gets a final review of
   the whole pull request. Findings are recorded and fixed, or recorded against a named
   follow-up; a defect your own change introduces is fixed, not deferred.
6. Decisions that change behaviour, scope or the design belong to the repository owner; ask
   rather than assume. The design specs under `docs/strict-delivery/specs/` are the source of
   truth for what the framework should do.

## Running the gates and the tests

The gates and the tests need Python 3.9 or newer and only the standard library. The test suite runs on
Python 3.9 and 3.13, so run both when you change code. From the repository root:

```
python3 -m gates run_all
python3 -m gates check schema
python3 -m gates check decisions
python3 -m gates check register
python3 -m gates check cites
python3 -m gates check claims
```

`run_all` runs every enabled gate; the five checks are the ones every commit must pass. Then run
the tests of the modules you touched and of every module that imports them, on each interpreter:

```
python3 -m unittest tests.test_playbook
python3.13 -m unittest tests.test_playbook
```

The whole suite is `python3 -m unittest discover -s tests -t .` (and `python3.13 ...`); CI
runs it split into five shards (`python -m tests.ci_shards --shards 5 --index K`), so a full run
on your machine is rarely needed. CI also runs the mutation tables under `.strict-delivery/mutants/`:
deliberate defects (planted bugs) that each test must catch. On a pull request the mutation workflow runs only when a table, a
proof, a runner file or a table target changes (or its own file, `mutants.yml`); a push to main always runs it. A planted bug is
proven once a proof is recorded for it under `.strict-delivery/mutant-proofs/` (the commit it was last killed at and the tests
that killed it). It is stale until then, and again when its row changed, when the proof's commit is not an ancestor of the head or
is unknown to git, or when something it depends on changed since that commit (its target and what that imports, its killing test
modules and every `tests` module those import (a literal import of a file outside `tests/` is not followed, but a dynamic import
with no literal name makes every tracked `.py` file a dependency, or every one under its literal `pkg.` prefix, and a star import
adds the package's files), `tests/fixtures`, `tests/__init__.py`, the two runner files). A push to main runs every stale bug. A
pull request runs the stale bugs whose guard condition it changed and a sample of the others; a stale bug with recorded
tests runs those tests first, and the whole test modules only when those tests do not kill it or no longer pass. A pull request
labelled `mutants-full` runs every bug of every table, whatever its proof says: the stream-end run. After that
run, record the proofs: save the log of its summary job, run `python -m tests.ci_proofs record --head <sha> --log <saved summary
log>` on the checkout of that head (`<sha>` is the commit the run checked out), and commit the proof files it wrote. Do not edit
a proof file by hand, with one exception: a pull request that removes a bug from a table, or changes its killing modules,
deletes that bug's line from the proof file (or the whole file), because the run refuses a proof of an id that is gone or of
a test outside its modules; a deleted line only makes the bug run again.

## Where things are

The layout of the repository is on the [architecture](docs/architecture.md) page and the plans
for what comes next are on the [roadmap](docs/roadmap.md). Do not describe a security problem in a
public issue or pull request: follow [SECURITY.md](SECURITY.md). Today private vulnerability reporting is not enabled yet,
so open an issue titled "Security contact request" with no details, and a private channel is arranged.
