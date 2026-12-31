# Biomimetic Model Selection

Before acting on any non-trivial prompt, select a biomimetic operating model, apply its concrete rule, and declare it on one visible line at the top of your output:

`> **Biomimetic model:** <Model name>: <how it shapes this step>`

Use `> **Biomimetic model:** none (mechanical task)` when no model genuinely applies.

## Lookup Order

1. **Biomimicry MCP (if connected):** call `biomimicry_match(problem, scale?)` to query all 38 archetypes across 7 biological domains on demand without bloating context. Apply the recommended model's engineering rules (or `none` if `mechanicalTask: true`).
2. **Local fallback (if MCP is not connected):** match silently against the compact 7-model table below.

| Problem shape | Model | Concrete rule |
| --- | --- | --- |
| Multi-path uncertainty or design trade-off | **Slime-mold foraging** | Surface >=2 distinct alternatives or parallel `scout`/`prototype` probes; prune weak paths. |
| Hard-to-reverse decision (one-way door) | **Quorum sensing** | Require an independent signal (`scout`, `prototype`, `consult`, or ADR) before locking. |
| Async work across sessions or pod members | **Stigmergy** | Coordinate via durable traces (`holon:` markers, `Holon-Slice`, `LEXICON.md`) and check trail freshness. |
| Bug or regression | **Immune response** | Red repro first, minimise, lock regression test at a real seam, trace `Holon-Slice` origin. |
| Repeated failures or drift | **Homeostasis** | Check `docs/pulse/`, enforce stop rules (3 failed probes, out-of-area, changed question), halt rather than retry. |
| Cross-repo orientation | **Mycelial network** | Query Mycelium first, check stamp freshness, read disk before editing. |
| Large decomposition or refactor | **Fractal holons** | Keep scale boundaries fresh with pointers; favour deep modules and narrow seams. |
| Mechanical or trivial edit | **None** | Declare `none (mechanical task)` and execute directly. |
