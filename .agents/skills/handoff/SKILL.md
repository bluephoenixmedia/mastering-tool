---
name: handoff
description: Compact the current conversation into a handoff document for another agent to pick up, or launch a fresh background Claude session seeded with it.
argument-hint: "What will the next session be used for? (add --claude to launch a background Claude session)"
metadata:
  commitment: remember
  scale: any
---

Write a handoff document summarising the current conversation so a fresh agent can continue the work. Save to the temporary directory of the user's OS (`$TMPDIR`, else `/tmp`; `%TEMP%` on Windows), not the current workspace.

Include a "suggested skills" section in the document, naming which skills the next agent should call the Skill tool for.

Do not duplicate content already captured in other artifacts (specs, plans, ADRs, issues, commits, diffs). Reference them by path or URL instead.

Redact any sensitive information, such as API keys, passwords, or personally identifiable information.

If the user passed arguments, treat them as a description of what the next session will focus on and tailor the doc accordingly.

## Claude mode (`--claude`)

When the user passes `--claude` or asks to hand off directly into a background Claude Code session:

1. Save the handoff summary to the OS temporary directory as above.
2. Launch a fresh background agent seeded with that file as its prompt:
   ```bash
   claude --bg --name "<descriptive name>" -- "$(cat <summary file>)"
   ```
   Passing the file avoids shell expansion of backticks or `$` in the summary.
3. Always pass `--name` with a clear descriptive name (for example `--name "Fix login bug"`). The background agent starts in the current working directory and returns immediately; the user manages it with `claude agents`.
