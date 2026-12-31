---
name: ask-holon
description: "Route by holon scale (epic, spec, issue, slice) and the five Commitments, building the grid live from each skill's frontmatter tags."
metadata:
  commitment: orient
  scale: any
---

# Ask Holon

Recommend the right skill or sequence for the user's situation, then **stop**. Never execute the skill you just recommended, and never restate a skill's internal procedure (point to its `SKILL.md` instead).

**Biomimetic model:** evaluate the user's prompt against `docs/agents/biomimicry.md` (or `docs/BIOMIMETIC-MODELS.md`), state which biomimetic model fits their situation on the first line (`> **Biomimetic model:** <Model>: <how it shapes this step>`, or `none (mechanical task)`), and factor it into your routing recommendation.

## Process

### 1. Ask which holon scale the user is at

If the user has not already named their scale, ask which holon they are working at:

- **`epic`** (multi-session strategic terrain, fog of war)
- **`spec`** (a settled design ready to freeze or slice)
- **`issue`** (a specific question, bug, or research item)
- **`slice`** (one vertical unit of implementation)

Users may enter at any scale; there are no separate on-ramps.

### 2. Build the scale-by-Commitment grid from frontmatter

Scan the promoted `SKILL.md` files (`skills/engineering/*/SKILL.md` and `skills/productivity/*/SKILL.md`) at invocation and read each skill's `name`, `description`, `metadata.commitment`, and `metadata.scale`. Build a grid organised by **scale first, then the five Commitments** (`Orient`, `Diversify`, `Probe`, `Regulate`, `Remember`), with:

- The four holon scales (`epic`, `spec`, `issue`, `slice`) as the main rows.
- **`repo`** (repo-wide skills such as `setup-holon-skills`, `wizard`, `deepen`) in a separate row beneath the four scales.
- **`any`** skills (`ask-holon`, `pulse`, `define`, `reflect`, `handoff`, `wait-what`, `writing-for-agents`, `codebase-design`) noted as scale-neutral / available at any scale.
- **Empty cells shown honestly:** write `"no dedicated skill at this scale"` and name the nearest generic skill (`inquire`, `define`, or `reflect`). Never invent skills to fill a gap.

### 3. Show the main descent, scale boundaries, and renames

- **Main descent through the grid:** `cartographer` → `interview` → `distill` → `slice` → `cultivate` → `vet` → `pr` (with `pulse` and `reflect` closing the loop).
- **Scale boundaries:** read [SCALE-BOUNDARIES.md](./SCALE-BOUNDARIES.md) when advising on moving between scales. Descending a scale starts a fresh session carrying only pointers to the traces above it (map, spec, slice issue), never a pasted summary.
- **Preconditions:** tracker-dependent skills (`cartographer`, `distill`, `slice`, `cultivate`, `triage`, `pulse`) assume `/setup-holon-skills` has configured `docs/agents/`.
- **Looking for an older name?** Point to [docs/RENAMES.md](../../../docs/RENAMES.md).
- **Note on non-Claude harnesses:** custom `metadata:` frontmatter behaviour in non-Claude harnesses is untested.
