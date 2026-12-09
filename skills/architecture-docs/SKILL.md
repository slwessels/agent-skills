---
name: architecture-docs
description: Create and keep up to date the architecture documentation of a software project using the C4 model (https://c4model.com/). Draws Mermaid flowcharts in C4 style plus plain-language pages into the project's own repo, to a chosen depth (default level 3, level 4 Code only on request). Use when asked to document, draw or refresh a project's architecture, or to check whether the architecture docs are out of date.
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
2. One Mermaid `flowchart` in a fenced `mermaid` block, styled like C4 (see Diagram rules). Split a crowded diagram, for example one per container.
3. A **Sources** list: each claim names the file or files it came from.
4. A last line: `Last checked against commit <full sha> on <date>` (the sha from `git rev-parse HEAD`).

Say in `README.md`: the diagrams are Mermaid flowcharts in C4 style; layout is automatic, so if a line looks odd, the text under it is the source of truth.

## Diagram rules
Draw every level as a Mermaid `flowchart` styled like C4, with `classDef` shapes and colours: person (rounded, dark blue), system, container or component (blue), external (grey), data store (cylinder `[( )]`). Do not use the `C4Context`, `C4Container` or `C4Component` syntax: Mermaid lays those out in one row, runs lines through boxes and overlaps labels.
- One flowchart per level page. Level 1 flows left to right (`flowchart LR`). Levels 2 and 3 flow top to bottom (`flowchart TB`) with layers in subgraphs: people on top, the system's own parts in the middle (code and processes first, data stores below), externals in one row at the bottom. Hide helper subgraph borders (`style <id> fill:none,stroke:none`).
- At most about 12 nodes and 15 edges per diagram. If more, split by container (one diagram per container at level 3). Split rather than shrink.
- Merge parallel edges between the same two nodes into one labelled edge. A person gets at most two outgoing edges; combine them ("uses: web, mobile").
- Edge labels: 1 to 4 words, verb first ("clones, fetches"). One direction per arrow; no bidirectional arrows.
- Node text: bold name, type line, short purpose, at most about 40 characters per line, joined with `<br/>`. Add the technology where it has one.
- Never draw an edge that must cross a container boundary twice. Place externals so edges go straight.
- Use only syntax GitHub renders by default: no ELK, no required init directive. Every diagram has a title in the text above it. Node ids mean something (`orderService`, not `s1`).
- A container is something that runs or holds data. A shared library or folder is not a container. A component lives inside a container and is not separately deployed. Do not invent other levels.
- Show message queues by their topics or queues, not as one box named after the broker.

Level 1 pattern (the shop is only an example):
```mermaid
flowchart LR
  classDef person fill:#08427b,stroke:#052e56,color:#fff
  classDef system fill:#1168bd,stroke:#0b4884,color:#fff
  classDef ext fill:#999,stroke:#6b6b6b,color:#fff
  customer(["<b>Customer</b><br/>Person<br/>Browses and orders"]):::person
  shop["<b>Online shop</b><br/>Software system<br/>Catalogue, basket, orders"]:::system
  pay["<b>Payment provider</b><br/>External system<br/>Takes card payments"]:::ext
  mail["<b>Email service</b><br/>External system<br/>Sends receipts"]:::ext
  customer -- "uses: web" --> shop
  shop -- "takes payment" --> pay
  shop -- "sends receipts" --> mail
```

Level 2 pattern (top to bottom, layers in subgraphs with hidden borders):
```mermaid
flowchart TB
  classDef person fill:#08427b,stroke:#052e56,color:#fff
  classDef cont fill:#438dd5,stroke:#2e6295,color:#fff
  classDef ext fill:#999,stroke:#6b6b6b,color:#fff
  customer(["<b>Customer</b><br/>Person"]):::person
  subgraph sys["Online shop"]
    direction TB
    subgraph top[" "]
      direction LR
      web["<b>Web app</b><br/>Browser front end"]:::cont
      api["<b>API</b><br/>Order and catalogue logic"]:::cont
    end
    subgraph data[" "]
      direction LR
      db[("<b>Database</b><br/>Orders, products")]:::cont
    end
  end
  subgraph outside[" "]
    direction LR
    pay["<b>Payment provider</b><br/>Card payments"]:::ext
  end
  customer -- "uses" --> web
  web -- "calls" --> api
  api -- "reads, writes" --> db
  api -- "takes payment" --> pay
  style top fill:none,stroke:none
  style data fill:none,stroke:none
  style outside fill:none,stroke:none
```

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
Every diagram element appears in the code. Every diagram follows the rules above (no C4 syntax, within the size limits). Every page has the "Last checked" line. No secret-shaped text. No level 4 unless the depth is 4.

## If you run inside a review workflow
Make the change as a branch and pull request into the project's development branch. Never answer your own questions or merge your own work.
