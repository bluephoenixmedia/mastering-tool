---
name: cultivate
description: Implement one vertical slice per session, test-first, writing Holon-Slice commit trailers, emitting a probe marker, and halting on stop-rule conditions.
metadata:
  commitment: probe
  scale: slice
---

# Cultivate

Follow the repo governance policy in `docs/agents/governance.md`: local edits, tests, and commits inside the slice's declared area are tier 2; pushing, opening a PR, and tracker writes are tier 3 (require human approval unless pre-granted for the effort); force push, branch deletion, and destructive resets are tier 4 (asked every time).

**One slice per session, engineer-driven.** `cultivate` implements exactly one slice from start to finish in a fresh session, test-first, and stops cleanly when the slice is ready for `/vet` and `/pr` (or earlier if a stop condition fires).

**Biomimetic model:** evaluate the slice against `docs/agents/biomimicry.md` (or `docs/BIOMIMETIC-MODELS.md`), apply the fitting model's operating rule, and declare it on the first line of your output (`> **Biomimetic model:** <Model>: <how it shapes this step>`, or `none (mechanical task)`).

## Process

### 1. Read the slice and orient context-first

1. Read the target slice issue (from GitHub, Jira, or local `issues/` per `docs/agents/issue-tracker.md`). Note its **Area** (the bounded directories or modules it may edit) and acceptance criteria.
2. Read `docs/agents/mycelium.md` if present and query Mycelium for orientation (fall back silently if absent; never probe for servers). **Always read every file you will edit or test straight from disk** before making changes.
3. Read `LEXICON.md` (or `LEXICON-MAP.md`) and relevant ADRs under `docs/adr/` directly.

### 2. Follow recorded branch conventions

Read `docs/agents/git.md` (or `docs/agents/pod.md`) for the recorded base branch and work mode:

- **`branch` mode (default):** cut one short-lived `slice/<issue-number>-<slug>` branch from the base branch. Merge the base branch in at session start (never rebase a pushed branch). Resolve trivial conflicts in place; halt and ask on any conflict needing judgement, limiting edits strictly to conflicted hunks.
- **`stream` mode:** commit locally to the base branch (`git push` remains tier 3).

### 3. Build test-first (`tdd`)

Call the Skill tool with `"tdd"` to confirm seams and work the red-green loop one vertical tracer bullet at a time.

Write the git trailer `Holon-Slice: #<issue-number>` on **every commit** in the slice:

```bash
git commit -m "<concise summary>" -m "Holon-Slice: #<issue-number>"
```

### 4. Enforce the Stop Rule (halt and report, never retry)

Stop immediately, do **not** retry, emit a `holon: stop` marker on the slice issue (following `docs/MARKERS.md`), and hand control back to the engineer with a plain report if any of these occur:

- **Three failed probe cycles** on this slice (`holon: stop slice=#<N> reason=failed-probes`).
- **Any edit needed outside the slice's declared Area** (`holon: stop slice=#<N> reason=out-of-area`).
- **The slice's question or acceptance criteria changed underneath you** (`holon: stop slice=#<N> reason=question-changed`).

### 5. Emit the probe marker and close out

When the slice's tests are green (or if stopping after probe failures), post **one** `probe` marker on the slice issue using the cycle count and first-pass status reported by `tdd` (following `docs/MARKERS.md`):

`holon: probe slice=#<N> result=pass|fail cycles=<K> first-pass=yes|no`

Then call the Skill tool with `"vet"` for the two-axis review before handing off to `/pr` (never push or open a PR without tier-3 approval, and never merge a PR yourself).
