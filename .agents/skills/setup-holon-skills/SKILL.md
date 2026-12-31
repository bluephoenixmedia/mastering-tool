---
name: setup-holon-skills
description: Configure a repository for holon-skills (tracker, pod and branches, governance, Mycelium, lexicon layout, and pulse folder). Run once per repo, or re-run to inspect diffs without overwriting hand edits.
metadata:
  commitment: regulate
  scale: repo
---

# Setup Holon Skills

Follow the repo governance policy in `docs/agents/governance.md` (local repo setup files are tier 2; never write to Jira; never push without approval).

Scaffold the per-repo configuration that `holon-skills` expects, writing **one small file per concern** under `docs/agents/` so each skill loads only what it needs.

## Phase 1: Explore before asking

Inspect the repository silently first:

- Git remotes and default base branch (`git remote -v`, `git symbolic-ref refs/remotes/origin/HEAD`).
- Existing `docs/agents/` files (`issue-tracker.md`, `triage-labels.md`, `pod.md`, `lexicon.md`, `governance.md`, `registry.md`, `mycelium.md`), `docs/pulse/`, and `AGENTS.md` / `CLAUDE.md`.
- Domain files: `LEXICON.md` / `LEXICON-MAP.md`, and legacy `GLOSSARY.md` / `GLOSSARY-MAP.md` or `CONTEXT.md` / `CONTEXT-MAP.md`. If any legacy file exists, offer to `git mv` it to `LEXICON.md` / `LEXICON-MAP.md` and update `docs/agents/lexicon.md`.
- Whether the `triage` skill is installed (decides whether the triage-labels yes/no question runs).
- Monorepo signals (`pnpm-workspace.yaml`, `workspaces` in `package.json`, or populated `packages/*/src`).

## Phase 2: Opening question (Fast defaults vs Walk through)

Open with **one question**:

> **Accept the safe defaults, or walk through each section?**
> Safe defaults: GitHub Issues (or local-markdown if no GitHub remote), detected base branch in `branch` mode, safe governance defaults (tier-3 asks, unattended runs off, Jira off), Mycelium off unless detected, single-context `LEXICON.md`, `pulse` threshold 5.

If the user accepts the safe defaults, draft the files and confirm in one pass. Otherwise walk through the sections below in order, leading every question with a recommended answer.

## Phase 3: Sections

### Section A: Issue Tracker

- Default: **GitHub Issues** via `gh` ([issue-tracker-github.md](./issue-tracker-github.md)).
- Fallback: **Local-markdown tracker** under `issues/` ([issue-tracker-local.md](./issue-tracker-local.md)) or GitLab ([issue-tracker-gitlab.md](./issue-tracker-gitlab.md)).
- If `triage` is installed, ask one yes/no question to adopt the canonical triage labels ([triage-labels.md](./triage-labels.md)).
- **Jira opt-in (default no):** ask "Does this pod use Jira?" Only if the user answers **yes**, record in `docs/agents/issue-tracker.md` and `docs/agents/registry.md`:
  - Which Jira MCP server is in use (official Rovo server or community local server).
  - The existing Jira project key.
  - Where slices live (enforcing the **one tracker per effort** rule; maps and decision tickets always stay in GitHub or local-markdown).
  - Whether Jira comment-write is enabled for trace markers (default **off**, using a local trace file fallback read by `pulse`).
  - **Never write to Jira and never create a Jira project** (tier 4). Hand human-only steps (OAuth/token auth, enabling write scopes, creating a project) over via the Skill tool with `"wizard"`.

### Section B: Pod, Branches and Pulse

- Record pod role conventions (never enforced), base branch name, work mode (`branch` default, or `stream`), and whether pushing `research/*` and `prototype/*` branches is pre-granted for the effort (if declined, record that findings stay local with machine name on the ticket).
- Write `docs/agents/pod.md` from [pod.md](./pod.md) with `pulse` defaults (`docs/pulse/`, `min_sample_size: 5`, never asked unless user changes it).

### Section C: Governance, Registry and Harness Settings

- Draft `docs/agents/governance.md` from [governance.md](./governance.md), recording:
  - The four action tiers and any tier-3 approvals pre-granted for the effort.
  - The stop-rule defaults (3 failed probe cycles, edit outside declared Area, ticket question changing).
  - The sandbox available on this machine (Sandcastle with Docker/Podman/WSL2, harness sandbox, or `none` with unattended runs disabled).
  - Credential names and scopes only (**never** secret values) and the written revoke procedure.
- Draft `docs/agents/registry.md` from [registry.md](./registry.md) listing harnesses in use, MCP servers, and scopes. State plainly that **other harnesses receive the rules as prose only** and nothing mechanically enforces them there.
- **Claude Code shared settings (`.claude/settings.json` and `.claude/hooks/block-tier4.mjs`):**
  - Copy the enforcing hook script from `scripts/hooks/block-tier4.mjs` into `.claude/hooks/block-tier4.mjs`.
  - Show the **exact diff** to project-level `.claude/settings.json` and write it **only after explicit confirmation**.
  - **Additive only:** never remove, replace, or loosen any existing permission or hook entry.
  - **Never touch user-level settings (`~/.claude/settings.json`)** unless the user explicitly asks.
  - **Unparseable settings fallback:** if `.claude/settings.json` cannot be parsed cleanly as JSON, write nothing and print the paste-able snippet from [claude-hooks-snippet.json](./claude-hooks-snippet.json) for the human to apply manually.

### Section D: Mycelium

- Check available MCP tools once during setup (never probe outside setup).
- If a Mycelium server is present, map the three capabilities (`query`, `status`, optional `fetch`) to the server's real tool names, call `status` once to verify connectivity and components, and write `docs/agents/mycelium.md` from [mycelium.md](./mycelium.md) with `mode: on`, server name, capability-to-tool map, indexed paths, and `last-verified` timestamp.
- If no Mycelium server is present, record `mode: off` (or omit) and note that registering a private server for a pod means committing `.mcp.json` or sharing a `claude mcp add` command.

### Section E: Lexicon Layout

- Default: **single-context** (`LEXICON.md` + `docs/adr/` at repo root), written from [lexicon.md](./lexicon.md) without asking unless monorepo signals were found.
- Offer **multi-context** (`LEXICON-MAP.md`) only when monorepo signals exist.
- If legacy `GLOSSARY.md` / `GLOSSARY-MAP.md` or `CONTEXT.md` / `CONTEXT-MAP.md` exists, offer to `git mv` it to its `LEXICON` name.

## Phase 4: Write files and update `AGENTS.md` / `CLAUDE.md`

1. Write one small file per concern under `docs/agents/`:
   - `docs/agents/issue-tracker.md`
   - `docs/agents/triage-labels.md` (when `triage` is installed)
   - `docs/agents/pod.md`
   - `docs/agents/governance.md`
   - `docs/agents/registry.md`
   - `docs/agents/mycelium.md`
   - `docs/agents/biomimicry.md` (copied from [biomimicry.md](./biomimicry.md))
   - `docs/agents/lexicon.md`
2. Create `docs/pulse/` (with a `.gitkeep` if empty).
3. Update or append the `## Agent skills` block in `AGENTS.md` (or `CLAUDE.md`) pointing to each file under `docs/agents/`. Never overwrite unrelated sections.

## Re-running safely and drift verification

On a re-run (or when the user asks to "just verify"), read every existing file under `docs/agents/` and `AGENTS.md` first:

- Check for detectable **drift**: a mapped Mycelium tool in `docs/agents/mycelium.md` that has vanished, a Jira scope or read-only mode that changed, or missing hook files referenced by `.claude/settings.json`. Report every drift finding plainly.
- Show **only what would change** as a diff, and **never overwrite hand edits** without explicit confirmation.
