# agent-skills

Small, reviewed skills for AI coding agents (the `SKILL.md` format used by Claude Code and compatible tools).

| Skill | What it does |
|---|---|
| [architecture-docs](skills/architecture-docs/SKILL.md) | Creates and updates a project's C4-model architecture docs as one HTML page you drill down through (default depth 4, down to code), made by a bundled script from a small JSON model. Draws a database from a schema file that [tbls](https://github.com/k1LoW/tbls) writes, if you install it. Takes screenshots and your own styling |
| [capability-map](skills/capability-map/SKILL.md) | Draws a business capability map by layer, with a drill-down view per capability (parts and what is inside them, rules, requirements, screens linked to the journey map), with no build status, made by a bundled script from a small JSON model |
| [journey-map](skills/journey-map/SKILL.md) | Links screenshots into user and customer journeys, each linked to the capability that shows it, as a pure reference, made by a bundled script from a small JSON model |
| [build-progress](skills/build-progress/SKILL.md) | One private page that says what is built and tested, with gaps and open questions, on the same ids as the three maps, so the maps stay a pure reference. All four link to each other |
| [traceability](skills/traceability/SKILL.md) | Traces capabilities to requirements to tests, fails on broken or missing links, writes a matrix and Playwright skeletons, and shows the links on the three maps |
| [process-journey-diagrams](skills/process-journey-diagrams/SKILL.md) | Turns a rough idea into first-draft greyscale diagrams of a business process (swimlanes), a user journey (with wireframes) and a record's states, as one clickable offline HTML page made by a bundled script from a small JSON model; then writes a checkable spec from the approved diagrams |
| [spec-interview](skills/spec-interview/SKILL.md) | Interviews you and writes a short, checkable spec with decisions, boundaries, a pre-mortem and milestones |
| [critic-panel](skills/critic-panel/SKILL.md) | Reviews work with independent read-only critics; a verifier tries to disprove each finding; bounded rounds |

## Install
Copy a skill folder into your agent's skills folder (for Claude Code: `~/.claude/skills/` for you, or `.claude/skills/` in a project). Read the `SKILL.md` first: a skill's text is instructions your agent will follow.

## Notes
- Skills never ask the agent to download code. `architecture-docs`, `capability-map`, `journey-map`, `build-progress`, `traceability` and `process-journey-diagrams` each bundle Python scripts (standard library only, no network) that you can read before you run them. They write only in the docs folder you name; the three maps and `build-progress` also read the theme file you give them and the logo and fonts beside it, `docs/maps.json` and whether the sibling map folders hold a model, and share one `theme.json` format, so a project's styling is written once. `build-progress` also reads the three models, and rewrites them only when you ask it to move old progress out. `traceability` also reads the test folders and the two models, and writes a new test file only when you ask for one.
- See THIRD_PARTY_NOTICES.md for ideas acknowledged and licences read.
- The C4 model is by Simon Brown (https://c4model.com/). These skills were written after reading several public C4 skills; none of their text is copied.
