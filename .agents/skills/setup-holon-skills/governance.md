# Governance Rules

Standing governance policy for agent sessions working in this repository.

## Enforcement

This file states the policy as prose for every agent harness. In Claude Code, setup installs hook scripts (`PreToolUse`) and permission entries that mechanically block tier-4 commands. Other harnesses receive these rules as prose only; nothing mechanically enforces them there. No skill claims enforcement it cannot deliver.

## Action Tiers

| Tier | Scope | Rule |
| --- | --- | --- |
| 1 | Read-only (files, git status/log/diff, tracker reads, Mycelium queries) | Free. |
| 2 | Local and reversible (file edits inside the slice, local tests, local commits on the slice branch) | Free inside the slice. |
| 3 | Shared or outward (`git push`, opening a pull request, tracker writes, Jira writes) | Requires approval. Grantable once per effort by the human driving the session, and recorded below. |
| 4 | Destructive or admin (`git push --force`, `git reset --hard`, `git clean -f`, `git checkout .`, `git restore .`, deleting branches or issues, Jira project creation or `manage_jira` / `delete_jira` scopes, anything touching credentials) | Asked every time. The human must name the specific action; no blanket approval counts. Blocked by hooks where supported. |

### Defaults without setup

If this file is absent, the four tiers still apply: every tier-3 action asks each time, the stop-rule defaults apply, unattended runs are disabled, and Jira is read-only.

### Pre-granted Tier-3 Approvals

Record tier-3 approvals granted for the current effort (for example `research/*` and `prototype/*` pushes as shared traces). Every grant or decline is also recorded with a `holon: approval` trace marker.

- None recorded yet.

## Stop Rule

Halt and report instead of retrying when any of these conditions occur:

- Three failed probe cycles on one slice.
- Any edit outside the slice's declared area.
- The ticket's question or acceptance criteria changing underneath the agent.

When a stop triggers, emit a `holon: stop` marker on the slice and hand control back to the human with a plain summary of what happened. Token and step budgets are left to harness settings and are not enforced by this file.

## Sandbox Rule (Unattended Runs)

- A sandbox is required only for unattended (AFK) runs, via a sandboxed launch (Sandcastle with Docker, Podman, or WSL2, or a harness-level sandbox).
- Human-in-the-loop sessions rely on the four action tiers.
- If this machine has no sandbox available, unattended runs are not offered.
- In an unattended run, only pre-granted tier-3 actions may proceed. Tier-4 actions are never allowed. Any other tier-3 or tier-4 need halts and reports.

Recorded sandbox: `none (unattended runs disabled)`

## Credentials

- Least privilege: Jira defaults to read-only. Write scopes are enabled only per effort when explicitly requested.
- Never write secrets, tokens, or credentials into any artifact, issue, pull request, log, or `pulse` snapshot.
- Setup and the agent registry record credential names and scopes only, never values.

## Revoke Procedure

Note: this is a written procedure; no claim is made that it has been tested against your environment.

1. Revoke or rotate the affected token in its provider (GitHub personal access token or OAuth app, Jira OAuth grant or API token, CI repository secret).
2. Remove any pre-granted tier-3 approvals from this file and update `docs/agents/agent-registry.md`.
3. Inspect recent git pushes, pull requests, and tracker writes from the affected session and revert any unintended changes.
