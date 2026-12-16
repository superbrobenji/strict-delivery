---
description: Check this repository's strict-delivery setup and show every line
---

# strict-delivery doctor

Check that this repository is set up as strict-delivery expects. It reads the repository and writes nothing.

This command takes no arguments: if the owner typed any text after the command, run nothing, show the owner the typed text whole, and ask.

Run the command with the shell in the repository's top level, the directory that holds `.git`. It changes into the plugin directory and hands the repository back as `--root "$OLDPWD"`. If it refuses because the root is the framework's own directory, change back to the repository's top level and run it again.

```
cd "${CLAUDE_PLUGIN_ROOT}" && python3 -m gates doctor --root "$OLDPWD"
```

Show the lines whole, every `PASS` and every `FAIL`, in the order printed. Do not summarise them and do not drop a line. For each `FAIL`, say what its reason asks the owner to run, such as `/strict-delivery:upgrade`. Never commit, and never fix a `FAIL` unless the owner asks; the owner commits whatever a fix changes.
