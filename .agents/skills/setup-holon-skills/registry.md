# Agent Registry

Committed inventory of agent harnesses, MCP servers, and scopes active for this repository. Records names and scopes only, never credential values.

## Harnesses

| Harness | Mechanical hooks enforced | Notes |
| --- | --- | --- |
| Claude Code | Yes (`PreToolUse` tier-4 hook) | Installed via `.claude/settings.json` |
| Other harnesses | No (prose rules only) | Follow `docs/agents/governance.md` |

## MCP Servers

| Server | Status | Scope / Mode | Credential Name |
| --- | --- | --- | --- |
| Mycelium | Not configured | Read-only (query, status) | None |
| Jira | Not configured | Read-only by default | None |
| GitHub | CLI (`gh`) | Standard repo access | Local `gh` auth |

## Sandbox

- Unattended runs: disabled
- Sandbox provider: none
