---
name: architecture-docs
description: Create and keep up to date the C4 architecture docs of a software project as one self-contained HTML page you can drill down through (level 1 System Context, 2 Containers, 3 Components, 4 Code), plus a plain-language README. Default depth is 4 (Code); go lower only when asked. You write a small JSON model of what the code does; the bundled Python script (standard library only, no network) places every box, routes every line and writes the page. Use when asked to document, draw or refresh a project's architecture, or to check whether the architecture docs are out of date.
---

# Architecture docs with the C4 model (https://c4model.com/)

Create the docs on the first run. On later runs, update only what changed. Facts come from the code.

You do not draw. You read the code and write one model file, `architecture.json`. The bundled script `gen_arch.py` (next to this file) places every box, routes every line, checks its own result and writes `index.html` (the diagram page, with drill-down from level to level) and `README.md` (the same facts in plain words). You cannot see the page, so the script is your eyes: fix what it reports.

## Depth (a setting)
Take the depth from the request. If none is given, use **4**: write every level, down to code. Go lower only when the request asks for a lower depth, and then write no level above it.
1. **System Context**: the system, its users, and the other systems it talks to.
2. **Containers**: the separately running or deployable parts (apps, services, databases, scripts) and how they talk.
3. **Components**: the main building blocks inside each container.
4. **Code**: the main classes or functions inside a component, and how they call each other. Show the few that matter for understanding the component, not every function.

Deployment and request-flow (dynamic) diagrams are extras, not levels. Write them only if asked.

## Where the files go
`docs/architecture/`, unless the project already has an architecture folder. Then use that one and say so.
- `architecture.json`: the model. This is the only file you write by hand.
- `index.html` and `README.md`: written by the script. Never edit them by hand; change the model and run the script again.

## The model
One JSON object. Strict: a key that is not listed here is refused. Never write coordinates (no x, y, width, height, points): the script places everything.
- `project`: the project's name by role or its public repo name.
- `depth`: 1 to 4, the depth the task gave.
- `last_checked`: `{"commit": "<full sha>", "date": "YYYY-MM-DD"}`. The sha is the commit you read (`git rev-parse HEAD`).
- `levels`: a list. Each level has `id` (letters, digits, `-`, `_`), `title`, `level` (1 to 4), `parent` (the id of the level it is drilled from; not on level 1), `nodes` and `edges`.
- A node has `id`, `kind` (`person`, `system`, `container`, `component`, `external` or `store`), `name` (at most 40 characters), `type` (a few words: "Python service"), `purpose` (one or two plain sentences), `sources` (a list of the files it came from) and, only when a deeper level shows its inside, `drill_to` (the id of that level).
- An edge has `from`, `to` (node ids in the same level) and `label`: 1 to 4 words, verb first ("clones, fetches"), or empty.

```json
{
  "project": "Example shop",
  "depth": 2,
  "last_checked": {"commit": "0123456789abcdef0123456789abcdef01234567", "date": "2026-12-09"},
  "levels": [
    {"id": "context", "title": "System context", "level": 1,
     "nodes": [
       {"id": "buyer", "kind": "person", "name": "Buyer", "type": "Person",
        "purpose": "Browses the shop and places orders.", "sources": ["README.md"]},
       {"id": "shop", "kind": "system", "name": "Web shop", "type": "Software system",
        "purpose": "Sells products online.", "sources": ["src/"], "drill_to": "containers"},
       {"id": "pay", "kind": "external", "name": "Payment provider", "type": "External system",
        "purpose": "Takes card payments.", "sources": ["src/payments.py"]}],
     "edges": [
       {"from": "buyer", "to": "shop", "label": "browses, orders"},
       {"from": "shop", "to": "pay", "label": "takes payments"}]},
    {"id": "containers", "title": "Containers", "level": 2, "parent": "context",
     "nodes": [
       {"id": "app", "kind": "container", "name": "Shop app", "type": "Python service",
        "purpose": "Catalogue, orders and payments.", "sources": ["src/main.py"]},
       {"id": "db", "kind": "store", "name": "Shop database", "type": "SQL database",
        "purpose": "Products and orders.", "sources": ["src/models.py"]}],
     "edges": [{"from": "app", "to": "db", "label": "reads, writes"}]}
  ]
}
```

This snippet stops at level 2 to stay short. At the default depth you also write levels 3 and 4, as `example/architecture.json` does.

Rules the script enforces (it exits 1 and names each fault):
- Every level can be reached by drilling down from level 1: the single level 1 holds a node with `drill_to` to a child level, and so on. A `drill_to` must name a level whose `parent` is this level.
- At most 12 nodes and 15 edges in one level. If a level needs more, split by container: one deeper level per container, reached with `drill_to`. Do not shrink text or merge unrelated things to fit.
- A person has at most two outgoing edges; combine them into one label ("uses: web, mobile").
- Merge parallel edges between the same two nodes into one labelled edge. No edge from a node to itself.
- Edge labels are 1 to 4 words, verb first.
- Levels above the depth, and level 4 at a depth below 4, are refused.
- Layers by kind, top to bottom: people, the system's own parts (callers above callees), data stores, externals. Put each thing in its right kind; the layout follows from that.

## Make the page
Run the script from this skill's folder on the docs folder:
`python3 -I <path to this skill>/gen_arch.py docs/architecture`
It prints the counts (levels, nodes, edges, edge crossings) and writes `index.html` and `README.md` next to the model. If it prints faults, change the model (split a level, shorten a label, merge edges, fix a name) and run it again until it is clean. Never loosen a limit, never edit `index.html` or `README.md` by hand, never write coordinates. Edge crossings are only counted; a few are normal.

The page is one self-contained file: no network requests, no scripts or fonts from elsewhere. Open it from a checkout in a browser, or run `python3 -m http.server` in the folder. GitHub shows the file's source, not the page.

`example/` holds a small finished model (an online shop, four levels) with its generated page and README. Look at it before the first run.

## Facts
- Facts come from the code, config and existing docs you read. Name the source in `sources`. Write in plain language: short sentences, no jargon without a gloss.
- Anything you cannot verify from the code is marked `[UNVERIFIED]` at the start of its `purpose`. Never invent a user, system, link or reason.
- Never write secrets, tokens, keys, passwords, real data, personal names or addresses, host names, internal URLs, customer facts or private business facts. Describe a thing by its role ("the payment provider", "the database"), and use made-up names only when an example is needed. If you meet such a value while reading, leave it out and do not copy it.

## First run (no docs yet)
Read the repo: entry points, build and run files, dependency files, config, folder layout, tests. Write `architecture.json` for the depth, run the script, fix what it reports. Put every uncertain item under `[UNVERIFIED]`.

## Later runs (docs exist)
1. Read `architecture.json` and its `last_checked` commit. See what changed in the code since then (`git diff --stat <commit> HEAD`, then the real files).
2. Change only what differs from the code. Do not rewrite names or text for style. Leave true text alone.
3. Move `last_checked` (commit and date) to the commit you read only after you have checked the model against the code. It is one commit for the whole model, so check every level you keep; mark what you could not check `[UNVERIFIED]`.
4. If the request asks for a lower depth than the model has, leave the model's `depth` and deeper levels as they are and say so. If it is higher, add the new levels and raise `depth`.
5. Fix wrong claims, remove things that no longer exist, and mark anything you can no longer verify `[UNVERIFIED]`.
6. Run the script again so `index.html` and `README.md` match the model.

## The change description
Say what changed and why: one line per level (changed or left alone, and the code change behind it), the depth used, the commit checked against, and the list of `[UNVERIFIED]` items. If only `last_checked` moved, say that.

## Before you finish
Every box and line appears in the code. The script ran clean on the final model. `index.html` and `README.md` are the script's output and are committed with the model. No secret-shaped text. The depth is 4 unless the request asked for less.

## If you run inside a review workflow
Make the change as a branch and pull request into the project's development branch. Never answer your own questions or merge your own work.
