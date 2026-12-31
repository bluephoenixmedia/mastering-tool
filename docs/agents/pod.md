# Pod, Branches and Pulse

Standing conventions for this repository's pod, git branch flow, and `pulse` snapshots.

## Pod Roster (Convention, Not Enforced)

- **Cartographer driver:** product manager or pod lead
- **Cultivate driver:** engineer
- **Review / merge:** human pod member

## Git Conventions

- **Base branch:** `main`
- **Work mode:** `branch` (`slice/<issue-number>-<slug>` per slice; `stream` commits locally to base with push still tier 3)
- **Merge rule:** merge base in at session start and before `/pr`; never rebase a pushed branch; halt on judgement conflicts and restrict edits to conflicted hunks.
- **Shared trace branches (`research/*`, `prototype/*`):** never merged to base. Push pre-grant: `not granted (local only; record machine name on ticket)`.

## Pulse Settings

- **Snapshot folder:** `docs/pulse/`
- **Small-sample threshold (`min_sample_size`):** `5` (readings with `n < 5` display `insufficient data`)
