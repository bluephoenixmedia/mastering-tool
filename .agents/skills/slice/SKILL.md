---
name: slice
description: Break a spec or plan into vertical tracer-bullet slices, each declaring its area and blocking edges, published as native sub-issues and links in the single configured tracker.
metadata:
  commitment: regulate
  scale: spec,slice
---

# Slice

Follow the repo governance policy in `docs/agents/governance.md`: publishing slices to a shared tracker (GitHub or Jira) is tier 3 and requires human approval unless pre-granted for the effort; writing local-tracker slice files is tier 2.

Break a spec, plan, or conversation into **slices**: vertical tracer-bullet issues, each sized for one session, each declaring its **area** (the bounded modules or directories it may edit) and the slices that **block** it.

**Biomimetic model:** evaluate the prompt against `docs/agents/biomimicry.md` (or `docs/BIOMIMETIC-MODELS.md`), apply the fitting model's operating rule, and declare it on the first line of your output (`> **Biomimetic model:** <Model>: <how it shapes this step>`, or `none (mechanical task)`).

The issue tracker and triage label vocabulary live in `docs/agents/issue-tracker.md` and `docs/agents/triage-labels.md`. If missing, tell the user to run `/setup-holon-skills`. **One tracker per effort:** publish every slice for an effort to that single configured tracker, never split across two trackers.

## Process

### 1. Gather context

Work from the conversation context or fetch the referenced spec issue (body and comments).

### 2. Orient context-first

Read `docs/agents/mycelium.md` if present and query Mycelium before scanning raw source files (fall back silently if absent; never probe for servers). Read `LEXICON.md` (or `LEXICON-MAP.md`) and relevant ADRs on disk directly so slice titles and descriptions use the project's lexicon vocabulary.

Look for prefactoring opportunities that make the real change easy, and place them as early slices.

### 3. Draft vertical slices with areas and blocking edges

- **Morphogenesis (viable local increments):** each slice cuts a narrow, complete vertical path through every layer it needs (schema, logic, UI, tests), growing global capability while keeping the organism CI-green after every step.
- A completed slice is independently verifiable and fits in one fresh context window.
- Every slice declares its **Area** (the bounded directories or modules it owns; `cultivate` stops and reports if an edit crosses outside the declared area).
- Every slice declares its **Blocked by** edges (only genuine prerequisites).
- **Metamorphosis (expand-contract for wide changes):** for wide mechanical refactors, renames, or schema/API migrations, structure slices in three phases instead of a big-bang cut: (1) expand the new seam alongside the old, (2) migrate callers in bounded CI-green batches sized by blast radius, (3) contract and delete the old seam once zero callers remain.

### 4. Confirm the breakdown

Present the proposed slices as a numbered list showing **Title**, **Area**, **Blocked by**, and **What it delivers**. Confirm granularity, areas, and blocking edges with the user before publishing.

### 5. Publish to the single configured tracker

Publish in dependency order (blockers first) so real IDs exist before wiring edges:

- **GitHub (default) or Jira (opt-in):** create each slice as a child/sub-issue of the parent spec, wire blocking edges using **native tracker blocking links**, and apply the `ready-for-agent` label.
- **Local-markdown tracker:** write one file per slice under `issues/<NN>-<slug>.md` (or `.scratch/<feature-slug>/issues/<NN>-<slug>.md`) with **Area**, **Blocked by**, **Status: ready-for-agent**, acceptance criteria, and an empty `## Trace` section.

Do not close or modify the parent spec issue.

<slice-template>

## Parent

#<spec-number>

## Area

Bounded modules or directories this slice may edit.

## What to build

The end-to-end behaviour this slice delivers from the user's perspective.

## Acceptance criteria

- [ ] Criterion 1
- [ ] Criterion 2

## Blocked by

Native tracker blocking links (or explicit slice IDs in local-markdown mode, or "None").

## Trace

</slice-template>
