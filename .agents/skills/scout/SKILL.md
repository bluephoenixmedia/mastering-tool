---
name: scout
description: Investigate a question against high-trust primary sources and capture cited findings on a throwaway research branch linked to the decision ticket they inform.
metadata:
  commitment: diversify
  scale: spec,issue
---

Spin up a **background agent** with a fresh context window to do the research while you keep working.

Its job:

1. **Primary sources only.** Investigate the question against official docs, source code, specs, and first-party APIs, never secondary write-ups. Cite the owning primary source for every claim.
2. **Capture on a throwaway `research/<name>` branch.** Cut a `research/<name>` branch from the base branch (never merge it to the base branch), write the cited findings to a single Markdown file (matching the repo's convention, e.g. `research/<name>.md`), and commit it.
3. **Link to the decision ticket.** Record the `research/<name>` branch name, commit sha, and file path on the originating decision ticket or issue so the options weighed can be counted for Breadth (`holon: decision`).
4. **Push rules.** Push the `research/<name>` branch only if covered by a pre-granted tier-3 approval in `docs/agents/governance.md`; otherwise note on the ticket that the finding is local only and which machine holds it.
