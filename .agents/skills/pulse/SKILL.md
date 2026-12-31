---
name: pulse
description: Compute and commit a dated snapshot of the pod's verified throughput and five vital signs from tracker markers and git history.
metadata:
  commitment: all
  scale: any
---

Produce a dated `pulse` snapshot of this pod's verified throughput and five vital signs on demand. You gather the data, pass it to the bundled computation script, present the readings, write the snapshot, and commit it locally. **Never compute the arithmetic yourself, never invent a composite score, and never push.**

**Biomimetic model:** evaluate the run against `docs/agents/biomimicry.md` (or `docs/BIOMIMETIC-MODELS.md`) (typically **Homeostasis**), apply its rule, and declare it on the first line of your output (`> **Biomimetic model:** <Model>: <how it shapes this step>`).

## Steps

### 1. Identify the tracker and repo metadata

Read `docs/agents/issue-tracker.md` if present to see which tracker is active (`github`, `local`, or `jira` opt-in). Collect:

- `headSha`: `git rev-parse --short HEAD`
- `date`: current UTC date (`YYYY-MM-DD`)
- `adrCount`: count of ADR files under `docs/adr/` (and `src/*/docs/adr/` if multi-context)
- `tracker`: active tracker name (`github`, `local`, `jira`, or `unknown`)

### 2. Gather issue facts and markers

Collect every relevant issue and its `holon:` trace markers from the active sources:

- **GitHub (`gh`):** fetch issues, sub-issue parent links, state, close reason (`completed` vs `not_planned`), `closedAt`, reopen events, and comment bodies via `gh`.
- **Local-markdown tracker:** read ticket files under `issues/` (status, close reason, closed date, and lines under `## Trace`).
- **Jira / local trace fallback:** read Jira comments when comment-write is enabled, and also read any local trace file in the repo if present.

Assemble a single JSON payload matching the input schema of `scripts/pulse-readings.mjs`:

```json
{
  "meta": {
    "date": "YYYY-MM-DD",
    "headSha": "<sha>",
    "tracker": "github|local|jira",
    "adrCount": 0
  },
  "issues": [],
  "traceMarkers": []
}
```

### 3. Run the bundled readings script

Pipe the JSON payload to the bundled script so all arithmetic, ISO-week bucketing, parent rollup, `n < 5` (`insufficient data`), zero-ADR (`no basis yet`), and same-day suffixing (`YYYY-MM-DD-2.md`, `YYYY-MM-DD-3.md`) are computed deterministically:

```bash
node scripts/pulse-readings.mjs --write docs/pulse < /path/to/exported-pulse-input.json
```

The script prints the written snapshot path and **never overwrites** an existing snapshot on the same day.

### 4. Commit locally (never push)

Stage and commit the newly written snapshot file on the current branch:

```bash
git add <snapshot-path>
git commit -m "chore(pulse): record vital signs snapshot for <YYYY-MM-DD>"
```

Committing a snapshot on the current branch is tier 2 (local and reversible). **Do not run `git push`.**

### 5. Present the readings, Stall Sentinel, and Living Memory validation

Show the user:

- The committed snapshot path.
- Verified throughput (weekly series by scale and trailing four-week view) **always paired beside** the Probe (escaped defects) and Regulate (intervention rate, rework rate) readings.
- All five vital signs with their value, numerator, denominator, and `n`.
- Supplementary counts (one-option decisions, unattributed escapes, granted approvals volume, and `not_planned` children excluded from rollup).
- **Stall Sentinel (quiet stalls):** flag any open `ready-for-agent` spec, active slice, or open decision ticket with no activity or marker past threshold (default: >3 days for slices / two-way doors, >7 days for specs / one-way doors) so quiet stalls surface alongside loud failures.
- **Evidence Validator (`docs/pulse/memory.md`, see `docs/LIVING-MEMORY.md`):** if `docs/pulse/memory.md` exists, evaluate every open `Hypothesis` entry against the new vital signs and recommend `Promote`, `Hold`, or `Demote/Retire` (flagging any dependent rule or steering instruction for pruning when an insight weakens).
- Never combine the vital signs into a single composite score.
