---
name: distill
description: "Turn the current conversation into a spec and publish it to the project issue tracker: no interview, just synthesis of what is already settled."
metadata:
  commitment: orient
  scale: spec
---

Follow the repo governance policy in `docs/agents/governance.md`: publishing a spec to a shared issue tracker (GitHub or Jira) is tier 3 and requires human approval unless pre-granted for the effort; writing a local-tracker spec file is tier 2.

This skill takes the current conversation context and codebase understanding and produces a spec. Do NOT interview the user or ask new design questions; synthesize what is already settled.

**Biomimetic model:** evaluate the prompt against `docs/agents/biomimicry.md` (or `docs/BIOMIMETIC-MODELS.md`), apply the fitting model's operating rule, and declare it on the first line of your output (`> **Biomimetic model:** <Model>: <how it shapes this step>`, or `none (mechanical task)`).

The issue tracker and triage label vocabulary should be recorded in `docs/agents/issue-tracker.md` and `docs/agents/triage-labels.md`. If not, tell the user to run `/setup-holon-skills`.

## Process

1. **Orient context-first.** Read `docs/agents/mycelium.md` if present and query Mycelium before scanning raw source files (fall back silently if absent; never probe for servers). Read `LEXICON.md` (or `LEXICON-MAP.md`) and relevant ADRs on disk directly so the spec uses the project's lexicon vocabulary and respects existing ADRs.

2. **Sketch testing seams.** Identify the seams at which the feature will be tested, preferring existing seams and the highest seam possible (the ideal number is one). Confirm those seams match expectations if they were not already settled in the thread.

3. **Coherence pass (LEXICON + ADRs).** Before publishing, cross-check the draft spec against `LEXICON.md` and `docs/adr/`. Surface any terminology drift or contradiction with an accepted ADR inline before asking for publish approval, so conflicts are resolved at spec time instead of leaking into slices.

4. **Write and publish the spec.** Draft the spec using the template below, then publish it to the configured issue tracker labelled `ready-for-agent` (no additional triage required).

<spec-template>

## Problem Statement

The problem that the user is facing, from the user's perspective.

## Solution

The solution to the problem, from the user's perspective.

## User Stories

A numbered list of user stories covering all aspects of the feature:

1. As an <actor>, I want <feature>, so that <benefit>.

## Implementation Decisions

Decisions already made:

- Modules built or modified and their public interfaces
- Technical clarifications and architectural decisions
- Schema changes, API contracts, and key interactions

Do not include fragile file paths or full code snippets. Exception: if a prototype produced a concise decision-rich artifact (state machine, schema, type shape), inline only the essential part and note that it came from a prototype.

## Testing Decisions

- What makes a good test (external behaviour at seams, not implementation details)
- Which modules and seams will be tested
- Prior art for tests in this codebase

## Out of Scope

What is explicitly excluded from this spec.

## Further Notes

Optional closing notes.

</spec-template>
