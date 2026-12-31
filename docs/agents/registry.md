# Agent Registry

Committed inventory of agent harnesses, MCP servers, and scopes active for this repository. Records names and scopes only, never credential values.

## Harnesses

| Harness | Mechanical hooks enforced | Notes |
| --- | --- | --- |
| Antigravity | No (prose rules only) | Follow `docs/agents/governance.md` |
| Claude Code | Optional (`PreToolUse` tier-4 hook) | Not configured yet (`.claude/settings.json` absent) |
| Other harnesses | No (prose rules only) | Follow `docs/agents/governance.md` |

## MCP Servers

| Server | Status | Scope / Mode | Credential Name |
| --- | --- | --- | --- |
| Mycelium (`mycelium-mastering`) | Configured (`~/.gemini/config/mcp_config.json`) | Read-only (`query`, `status`, `fetch`) | None |
| Jira | Off | Not used | None |
| GitHub | Not configured (local-markdown tracker) | N/A | None |

## Sandbox

- Unattended runs: disabled
- Sandbox provider: none
