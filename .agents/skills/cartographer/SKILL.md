---
name: cartographer
description: Orchestrate a pod's epic as a shared asynchronous map of decision tickets on GitHub or the local tracker, using stigmergic trails, slime-mold foraging for alternatives, quorum sensing on one-way doors, and homeostatic pulse feedback.
metadata:
  commitment: orient
  scale: epic
---

# Cartographer

Follow the repo governance policy in `docs/agents/governance.md`: creating or updating map issues and decision tickets on GitHub is tier 3 (requires human approval unless pre-granted for the effort); writing local-markdown map files is tier 2; deleting issues is tier 4.

**Pod role:** normally driven by the product manager or pod lead (recorded as a convention at setup in `docs/agents/pod.md`, never enforced). Any pod member may claim and resolve a frontier decision ticket asynchronously in their own session. An optional live session with one driver is also supported.

**Where maps live:** maps and decision tickets **always** live in GitHub Issues or the local-markdown fallback (`docs/agents/issue-tracker.md`), never in Jira, even when slices are tracked in Jira.

**Context-first:** when orienting in the codebase, read `docs/agents/mycelium.md` if present and query Mycelium before scanning raw source files (fall back silently if absent; never probe for servers). Read `LEXICON.md` and relevant ADRs directly.

**Biomimetic model:** at the start of every response, evaluate the prompt against `docs/agents/biomimicry.md` (or `docs/BIOMIMETIC-MODELS.md`), apply the matching model's concrete operating rule, and state it visibly on the first line (`> **Biomimetic model:** <Model>: <how it shapes this step>`, or `none (mechanical task)`).

## Living-System Mechanics (How Cartographer Behaves)

These five mechanisms govern every session:

1. **Homeostatic feedback from `pulse` (session start):** before charting or claiming a ticket, read the latest snapshot in `docs/pulse/` if one exists.
   - If **Breadth** is low or one-option decisions are accumulating, push harder for genuine alternatives before closing any ticket.
   - If **Recurrence** is non-zero, read `docs/adr/` and `LEXICON.md` up front and surface any ADR touching the current frontier before proposing options.
2. **Trail freshness (pheromone decay):** when resuming an existing map, check `mycelium_status` (if active) and recent `git log` commits since the last closed decision. If code or docs have shifted underneath a prior decision, flag it as a **stale trail** and ask whether to reaffirm or reopen it before building new tickets on top of it.
3. **Foraging for alternatives (anti-monoculture):** on every non-trivial decision ticket, actively surface **at least two genuinely distinct alternatives** before converging. For high-uncertainty branches, proactively propose parallel `wayfinder:research` (`scout`) or `wayfinder:prototype` (`prototype`) tendrils to test against reality. If the human still chooses to close on a single option (`alternatives=1`), state plainly that it is a one-option decision and confirm before closing.
4. **Quorum sensing (one-way vs. two-way doors):** classify every frontier ticket before closing it:
   - **Two-way door (easily reversible):** resolve quickly with one driver.
   - **One-way door (hard to reverse, high blast radius):** require a **quorum signal** before closing, meaning at least one independent input beyond the driver's preference (a linked `scout` primary-source finding, a `prototype` verdict, a `consult` questionnaire from another pod role, or an explicit ADR written via `"define"`). If no quorum signal exists yet, pause and propose which one to gather rather than closing prematurely.
5. **Stall Sentinel (quiet stalls):** when loading the map, flag any open decision ticket with no activity or marker past its threshold (default: >3 days for two-way doors, >7 days for one-way doors or pending `consult` items) as a **quiet stall**, and propose a concrete unblock action (route to owner, spawn `scout`, or prune to **Out of scope**). Nothing silently stalls.

## Plan, do not execute

Cartographer produces decisions, not deliverables. Each child ticket resolves one question, and the map is done when the way to the destination is clear and ready for `/distill`. Refer to maps and tickets by their **title** (wrapped in links), never by bare issue numbers.

## The Map

One canonical issue labelled `wayfinder:map` acting as a stigmergic index (never restating full answers):

```markdown
## Destination

<one or two lines fixing the scope>

## Notes

<standing preferences, pod roles, skills to consult>

## Decisions so far

- [<closed ticket title>](link): <one-line gist of the answer>

## Not yet specified

<in-scope fog not yet sharp enough to ticket>

## Out of scope

<ruled beyond the destination; never graduates>
```

## Decision Ticket Types

Every child ticket carries one label (`wayfinder:research`, `wayfinder:prototype`, `wayfinder:grilling`, or `wayfinder:task`), never `ready-for-agent`. Claim a ticket by assigning it to the human driving the session before starting work so asynchronous sessions skip it. Blocking uses native tracker dependencies.

- **Research (AFK):** call the Skill tool with `"scout"` in a fresh-context sub-agent on a throwaway `research/<name>` branch.
- **Prototype (HITL):** call the Skill tool with `"prototype"` on a throwaway `prototype/<name>` branch.
- **Grilling (HITL):** default. Call the Skill tool twice, for `"inquire"` and `"define"`. Never answer HITL questions on the human's behalf.
- **Task (HITL or AFK):** prerequisite manual work that unblocks a decision.

## Modes

Never resolve more than one non-research decision ticket per session.

### 1. Chart the map (asynchronous by default)

1. Run the **Homeostatic feedback** check (`docs/pulse/`, `docs/adr/`, `LEXICON.md`) and query Mycelium if configured.
2. Name the **Destination** by calling `"inquire"` and `"define"`.
3. Map the frontier breadth-first, identifying which branches are one-way doors and which need parallel `scout` or `prototype` foraging tendrils. If there is no fog and the work fits one session, stop and suggest `/interview` + `/distill` instead.
4. Create the map issue (`wayfinder:map`) with Destination, Notes, empty Decisions so far, Not yet specified, and Out of scope.
5. Create sharp child tickets, then wire native blocking edges in a second pass.
6. Launch fresh-context `"scout"` sub-agents for any `wayfinder:research` tickets. Stop after charting.

### 2. Work through the map (async per member, or live with one driver)

1. Load the map's low-res body (not every ticket), run the **Homeostatic feedback** check (`docs/pulse/`), run the **Trail freshness** check against `mycelium_status` / recent `git log`, and surface any **Stall Sentinel** quiet stalls.
2. Pick the named ticket or the first unclaimed frontier ticket, and **claim it** before doing work.
3. Classify it as a **one-way** or **two-way door**, and resolve it according to its `wayfinder:<type>` label (zooming into closed tickets on demand). Apply **Foraging for alternatives** (push for >=2 genuine options; flag 1-option closes explicitly) and **Quorum sensing** (require an independent signal before closing a one-way door).
4. Record the resolution:
   - Post the answer on the ticket (noting door type and alternatives weighed).
   - Post a `decision` trace marker counting genuine options weighed, including linked `scout` or `prototype` tickets (following `docs/MARKERS.md`):
     `holon: decision alternatives=<N>`
   - Close the ticket and append a one-line gist with link to the map's **Decisions so far**.
5. Graduate any newly specifiable fog from **Not yet specified** into new tickets (create then wire), or close mis-scoped tickets into **Out of scope**.
