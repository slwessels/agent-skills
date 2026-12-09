# agent-skills

Small, reviewed skills for AI coding agents (the `SKILL.md` format used by Claude Code and compatible tools).

| Skill | What it does |
|---|---|
| [architecture-docs](skills/architecture-docs/SKILL.md) | Creates and updates a project's C4-model architecture docs (Mermaid, default depth 3) |

## Install
Copy a skill folder into your agent's skills folder (for Claude Code: `~/.claude/skills/` for you, or `.claude/skills/` in a project). Read the `SKILL.md` first: a skill's text is instructions your agent will follow.

## Notes
- Skills never ask the agent to download or run code.
- The C4 model is by Simon Brown (https://c4model.com/). These skills were written after reading several public C4 skills; none of their text is copied.
