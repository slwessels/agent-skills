---
name: architecture-docs
description: Create and keep up to date the architecture documentation of a software project using the C4 model (https://c4model.com/). Writes Mermaid diagrams plus plain-language pages into the project's own repo, to a chosen depth (default level 3, level 4 Code only on request). Use when asked to document, draw or refresh a project's architecture, or to check whether the architecture docs are out of date.
---

# Architecture docs with the C4 model

Create the docs on the first run. On later runs, update only what changed. Facts come from the code.

## Depth (a setting)
Take the depth from the request. If none is given, use **3**. Write levels up to that depth and no further.
1. **System Context**: the system, its users, and the other systems it talks to.
2. **Containers**: the separately running or deployable parts (apps, services, databases, scripts) and how they talk.
3. **Components**: the main building blocks inside each container.
4. **Code**: classes or functions. Write it **only** when the depth is 4. At depth 3 or less, write no `4-code.md` and no code-level detail.

Deployment and request-flow (dynamic) diagrams are extras, not levels. Write them only if asked.

## Where the files go
`docs/architecture/`, unless the project already has an architecture folder. Then use that one and say so.
- `README.md`: index, the depth used, how to read the pages, how to refresh them.
- `1-system-context.md`, `2-containers.md`, `3-components.md`, and `4-code.md` only at depth 4.

Each level page has, in order:
1. A short plain-language part: what this level shows and who it is for. Short sentences, no unexplained jargon.
2. One Mermaid C4 diagram in a fenced `mermaid` block (`C4Context`, `C4Container`, `C4Component`). Split a crowded diagram, for example one per container.
3. A **Sources** list: each claim names the file or files it came from.
4. A last line: `Last checked against commit <full sha> on <date>` (the sha from `git rev-parse HEAD`).

Mermaid C4 is experimental on GitHub: layout is automatic and long labels can overlap. Keep labels short and put detail in the text under the diagram. Say this in `README.md`.

## Diagram rules
- Every element has a name, a type, a one-line description, and its technology where it has one.
- Label every arrow with an action and, where known, the protocol ("Reads orders from", "HTTPS/JSON"). Not just "uses".
- One direction per arrow. No bidirectional arrows.
- Aliases mean something (`orderService`, not `s1`). Every diagram has a title.
- At most about 20 elements per diagram. Split rather than shrink.
- A container is something that runs or holds data. A shared library or folder is not a container. A component lives inside a container and is not separately deployed. Do not invent other levels.
- Show message queues by their topics or queues, not as one box named after the broker.

## Facts
- Facts come from code, config and existing docs you read. Name the source.
- Anything you cannot verify from the code is marked `[UNVERIFIED]` where it appears. Never invent a user, system, link or reason.
- Never write secrets, tokens, keys, passwords, real data, personal names or addresses, host names, internal URLs, customer facts or private business facts. Describe a thing by its role ("the payment provider"). If you meet such a value while reading, leave it out.
- Do not download or run tools to render. The diagrams are text and render on GitHub.

## First run
Read entry points, build and run files, dependency files, config, folder layout and tests. Write the pages for the depth. Put every uncertain item under `[UNVERIFIED]`.

## Later runs
1. Read the existing pages and their "Last checked against commit" sha. See what changed in the code since then (`git diff --stat <sha> HEAD`, then the real files).
2. Change only what differs from the code. Do not rewrite true text for style.
3. Move the "Last checked" line on every page you checked, even if nothing else changed. A page you did not check keeps its old line, so drift stays visible.
4. If the depth is lower than before, leave the higher pages as they are and say so. If higher, add the new levels.
5. Remove things that no longer exist. Mark anything you can no longer verify `[UNVERIFIED]`.

## The change description
Say what changed and why: one line per page (changed or left alone, and the code change behind it), the depth used, the commit checked against, and the list of `[UNVERIFIED]` items. If only the "Last checked" lines moved, say that.

## Before you finish
Every diagram element appears in the code. Every page has the "Last checked" line. No secret-shaped text. No level 4 unless the depth is 4.

## If you run inside a review workflow
Make the change as a branch and pull request into the project's development branch. Never answer your own questions or merge your own work.
