---
description: Bring this repository's strict-delivery files to the installed plugin version (plan shown whole, applied only on the owner's word)
---

# strict-delivery upgrade

Bring the strict-delivery files of this repository, its config version, records, managed blocks and extras, to the installed plugin's version. Never commit: the owner reviews what this writes and commits it.

The owner's flags, as typed after the command: $ARGUMENTS

Pass only these flags, each with its one value, and the same flags to the plan and to the apply: `--profile` (`light`, `standard` or `strict`), `--hooks` (`yes` or `no`) and `--ci` (`yes` or `no`). Add them after `--root "$OLDPWD"`. When the owner gave none, add none.

Run every command with the shell in the repository's top level, the directory that holds `.git`. Each command line changes into the plugin directory and hands the repository back as `--root "$OLDPWD"`. If a command refuses because the root is the framework's own directory, change back to the repository's top level and run it again.

## Step 1: show the plan

```
cd "${CLAUDE_PLUGIN_ROOT}" && python3 -m gates upgrade plan --root "$OLDPWD"
```

Show its output whole, every line: the diffs, the removals, the hooks and the notes. `no changes` is an answer: show it. If it prints a conflict, show it whole and stop: nothing is written until the owner resolves the conflict.

## Step 2: apply, only on the owner's word

Ask the owner whether to apply. Run the next command only after the owner says so in chat. Without the owner's word, stop here.

```
cd "${CLAUDE_PLUGIN_ROOT}" && python3 -m gates upgrade apply --root "$OLDPWD"
```

Show its output whole, including any `newly failing` lines. If it exits non-zero, show why and stop. Then tell the owner which files changed and that the owner commits them.
