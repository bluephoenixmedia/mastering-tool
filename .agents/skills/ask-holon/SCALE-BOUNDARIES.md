# Scale Boundaries

Descending from a larger holon to a smaller one (`epic` → `spec` → `slice`) is a **scale boundary**. Treat every scale boundary as a fresh session boundary.

## Core rule

**Carry pointers, never summaries.** When descending a scale, start a fresh context window carrying only durable pointers to the artifacts above it:

- From `epic` to `spec`: point to the `cartographer` map issue and its closed decision tickets, then run `/distill`.
- From `spec` to `slice`: point to the published spec issue, then run `/slice`.
- From `slice` planning to implementation: open a fresh session pointing only to the single slice issue, then run `/cultivate`.

## Options at a boundary

| Move | When to choose it |
| --- | --- |
| **Fresh session with pointers** (default) | Descending a scale (`epic` → `spec` → `slice`) or starting a new slice. Keeps the new session focused on primary-source artifacts instead of stale conversation history. |
| **Continue in place** | The next step directly consumes the current thread verbatim (for example `/interview` → `/distill` on a small feature) and the session is still clean and short. |
| **`/handoff`** | Context must travel to another harness, another directory, a colleague, or a background Claude session (`--claude`). |
| **Fresh-context subagent** | A bounded read-only lookup or research step (`scout`, `vet` axes) that can run away from the keyboard without polluting the main thread. |
