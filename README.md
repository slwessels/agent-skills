# agent-skills

Small, reviewed skills for AI coding agents (the `SKILL.md` format used by Claude Code and compatible tools).

| Skill | What it does |
|---|---|
| [architecture-docs](skills/architecture-docs/SKILL.md) | Creates and updates a project's C4-model architecture docs as one HTML page you drill down through (default depth 4, down to code), made by a bundled script from a small JSON model |
| [process-journey-diagrams](skills/process-journey-diagrams/SKILL.md) | Turns a rough idea into first-draft greyscale diagrams of a business process (swimlanes), a user journey (with wireframes) and a record's states, as one clickable offline HTML page made by a bundled script from a small JSON model; then writes a checkable spec from the approved diagrams |
| [spec-interview](skills/spec-interview/SKILL.md) | Interviews you and writes a short, checkable spec with decisions, boundaries, a pre-mortem and milestones |
| [critic-panel](skills/critic-panel/SKILL.md) | Reviews work with independent read-only critics; a verifier tries to disprove each finding; bounded rounds |

## Install
Copy a skill folder into your agent's skills folder (for Claude Code: `~/.claude/skills/` for you, or `.claude/skills/` in a project). Read the `SKILL.md` first: a skill's text is instructions your agent will follow.

## Notes
- Skills never ask the agent to download code. `architecture-docs` and `process-journey-diagrams` each bundle one short Python script (standard library only, no network, reads and writes only the docs folder you name) that you can read before you run it.
- See THIRD_PARTY_NOTICES.md for ideas acknowledged and licences read.
- The C4 model is by Simon Brown (https://c4model.com/). These skills were written after reading several public C4 skills; none of their text is copied.
