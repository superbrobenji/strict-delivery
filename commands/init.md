---
description: Set up strict-delivery in this repository (one batch of questions, a plan shown whole, applied only on the owner's word)
---

# strict-delivery init

Set up the strict-delivery process in the repository this session works in. Never commit: the owner reviews what this writes and commits it.

This command takes no arguments: if the owner typed any text after the command, run nothing, show the owner the typed text whole, and ask.

Run every command below with the shell in the repository's top level, the directory that holds `.git`. Each command line changes into the plugin directory and hands the repository back as `--root "$OLDPWD"`. If a command refuses because the root is the framework's own directory, change back to the repository's top level and run it again.

## Step 1: read the questions

```
cd "${CLAUDE_PLUGIN_ROOT}" && python3 -m gates init questions --json --root "$OLDPWD"
```

Read the JSON whole. It holds `proposals` (each with its `source`), `problems`, `ask_test_one`, `profiles`, `default_profile`, `models`, `defaults`, `subagents`, `superpowers_docs` and `initialised`. Show the owner every entry of `problems`. Detection only proposes: nothing is written for the owner until the owner keeps it.

## Step 2: ask the owner, one batch in chat

Ask everything below in one batch, one numbered item each, with the default stated. Do not ask one item at a time.

1. Each command slot, `test`, `lint` and `build`: show each proposal with its source and let the owner keep it, change it, or drop it. A slot with no proposal is asked with no default.
2. `test_one`: always asked, never proposed. It is the command that runs one test, with `{id}` where the test id goes.
3. The profile: `light`, `standard` or `strict`, the default from `default_profile`. Show each profile's `defaults` and `policy` from `profiles`.
4. The model map: one model for each tier, defaulting to the tiers in `models` and to what the chosen profile's `defaults` set. Never invent a model name: only the owner's answers are written.
5. The two extras: local git hooks (default yes) and the GitHub Actions workflow, CI (default no). Both can be added or removed later with `/strict-delivery:upgrade`.
6. The subagent limits, offered and written to `.claude/settings.json`: the depth and the concurrency. Show the current values from `subagents.current`. When the owner gives neither, write `subagents: {}`.
7. `merge.mode`: `host` or `controller`, default `host`.
8. The base-branch protection offer (default yes), for the base branch (default `main`): a pull request required for everyone including administrators, and merge commits as the only merge method. Write `protect_base: true` when the owner keeps the default or says yes, and `protect_base: false` on a no. Never edit the host settings by hand.
9. The migration, only when `superpowers_docs` lists documents: show each source and its target, and ask whether to move them. Write `migrate: true` only on a yes, and leave the key out otherwise.

## Step 3: write the answers file

Make a fresh directory. The answers file goes only there, never into the repository:

```
mktemp -d
```

Write `answers.yml` in the directory it printed, with the Write tool. Every key below is required except `migrate`:

```
schema: init-answers/1
profile: standard
models:
  tiers:
    tier1: <the owner's model for tier1>
    tier2: <the owner's model for tier2>
    tier3: <the owner's model for tier3>
commands:
  test: <the kept command>
  test_one: <the owner's command, with {id}>
  lint: <the kept command, or leave the line out>
  build: <the kept command, or leave the line out>
git_hooks: true
ci: false
merge_mode: host
subagents:
  depth: <integer, or leave the line out>
  concurrent: <integer, or leave the line out>
protect_base: true
base_branch: main
migrate: true
```

## Step 4: show the plan

Run the plan with the answers file from step 3. Replace `<dir>` with the directory `mktemp -d` printed. Show its output whole, every line, and say which files it would write.

```
cd "${CLAUDE_PLUGIN_ROOT}" && python3 -m gates init plan --answers "<dir>/answers.yml" --root "$OLDPWD"
```

If it prints a conflict, show it whole and stop: nothing is written until the owner resolves the conflict. Fix the answers with the owner and run the plan again.

## Step 5: apply, only on the owner's word

Ask the owner whether to apply. Run the next command only after the owner says so in chat. Without the owner's word, stop here.

```
cd "${CLAUDE_PLUGIN_ROOT}" && python3 -m gates init apply --answers "<dir>/answers.yml" --root "$OLDPWD"
```

Show its output whole, including the doctor lines it ends with. If it exits non-zero, show why and stop.

## Step 6: stop

Never commit, stage or push. Tell the owner which files changed and that the owner commits them.
