---
name: define
description: Build and sharpen a project's domain model. Use when discussing codebase terminology, writing or editing LEXICON.md, or recording an ADR.
metadata:
  commitment: remember
  scale: any
---

# Define

Actively build and sharpen the project's domain model as you design. This is the *active* discipline: challenging terms, inventing edge-case scenarios, and writing lexicon entries and architectural decisions down the moment they crystallise. (Merely *reading* `LEXICON.md` for vocabulary is not this skill: any skill can do that. This skill is for when you are changing the model, not just consuming it.)

## File structure

Single-domain repos keep one `LEXICON.md` and `docs/adr/` at the repo root. Multi-domain repos keep a root `LEXICON-MAP.md` pointing to per-domain `LEXICON.md` and `docs/adr/` folders.

Create files lazily: only when you have something to write. If no `LEXICON.md` exists, create one when the first term is resolved. If no `docs/adr/` exists, create it when the first ADR is needed.

## During the session

### Challenge against the lexicon

When the user uses a term that conflicts with the existing language in `LEXICON.md`, call it out immediately. "Your lexicon defines 'cancellation' as X, but you seem to mean Y. Which is it?"

### Sharpen fuzzy language

When the user uses vague or overloaded terms, propose a precise canonical term. "You're saying 'account': do you mean Customer or User? Those are different things."

### Discuss concrete scenarios

When domain relationships are being discussed, stress-test them with specific scenarios that probe edge cases and force precision about boundaries between concepts.

### Cross-reference with code

When the user states how something works, check whether the code agrees. If you find a contradiction, surface it immediately.

### Update LEXICON.md inline

When a term is resolved, update `LEXICON.md` right there. Do not batch updates: capture them as they happen using [LEXICON-FORMAT.md](./LEXICON-FORMAT.md).

`LEXICON.md` must stay free of implementation details. Do not treat `LEXICON.md` as a spec, scratch pad, or repository for implementation decisions. It is a lexicon of domain terms and nothing else.

### Offer ADRs sparingly and emit a decision marker

Only offer to create an ADR when all three are true:

1. **Hard to reverse:** the cost of changing your mind later is meaningful.
2. **Surprising without context:** a future reader will wonder why this choice was made.
3. **The result of a real trade-off:** there were genuine alternatives weighed.

If any of the three is missing, skip the ADR. Use [ADR-FORMAT.md](./ADR-FORMAT.md).

Whenever you write an ADR, emit a `decision` trace marker recording the number of genuine alternatives weighed (following `docs/MARKERS.md`):

`holon: decision alternatives=<N>`

Post the marker on the active issue or decision ticket (or under `## Trace` / the local trace file).
