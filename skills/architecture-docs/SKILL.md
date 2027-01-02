---
name: architecture-docs
description: Create and keep up to date the C4 architecture docs of a software project as one self-contained HTML page you can drill down through (level 1 System Context, 2 Containers, 3 Components, 4 Code), plus a plain-language README. A pure reference of the agreed design with no build status; boxes can carry screenshots, and the page takes the project's own colours, fonts and logo. Default depth is 4 (Code); go lower only when asked. You write a small JSON model of what the code does; the bundled Python script (standard library only, no network) checks it and writes a page that places the boxes to fit the screen, zooms into a box on one click, and works on a phone. Use when asked to document, draw or refresh a project's architecture, for a C4 diagram, or to check whether the architecture docs are out of date. For a build map or status, use build-progress.
---

# Architecture docs with the C4 model (https://c4model.com/)

Create the docs on the first run. On later runs, update only what changed. Facts come from the code and the agreed design.

You do not draw. You read the code and write one model file, `architecture.json`. The bundled script `gen_arch.py` (next to this file) checks it and writes `index.html` (the diagram page) and `README.md` (the same facts in plain words). The page places the boxes itself.

On the page, one click on a box marked `zoom in` opens its inside, with the neighbours from the level above around it; `Up one level`, the breadcrumbs, Escape and the Back button go up. Pointing at or tapping any other box shows its details, screens and connections beside the diagram.

## The four maps link to each other
Architecture, capabilities, journeys and build progress each carry a switcher to the other three. Keep the folders side by side as `docs/architecture`, `docs/capabilities`, `docs/journeys` and `docs/progress` and it finds them. Rerun the others after you add a map. When the pages are published at their own addresses, write them once in `docs/maps.json` and rebuild all four:

```json
{"architecture": "https://example.com/architecture", "capabilities": "https://example.com/capabilities",
 "journeys": "https://example.com/journeys", "progress": "https://example.com/progress"}
```

`null` leaves a map out of every switcher. An `https` link opens in a new tab. The switcher names the build progress page; that page stays private, so if outside readers can open a reference page, tell the owner they will see a link they cannot open.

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

## One simple view
Make one model that a new reader understands in a minute. Do not make a second model for the same system (for example one per branch). Keep names and purposes short and exact; simple must not mean wrong.

## A reference, not a status report
- Show the agreed current design: parts that are agreed but not yet built appear like any other.
- No build percentages, planned marks, open points, previous versions (such as the language or system that is being replaced), migration steps or rollout notes. Those go in `progress.json` (`build-progress` skill). A part that the design still uses stays, whatever it is written in.
- The script refuses the old keys and prints a `check` line for text that reads like progress or history.

## The model
One JSON object. Strict: a key that is not listed here is refused. Never write coordinates (no x, y, width, height, points): the script places everything.
- `links` (optional): at most 6 other links for the header, `{"label": "Glossary", "href": "https://example.com/glossary"}`. The other maps need no entry.
- `project`: the project's name by role or its public repo name.
- `depth`: 1 to 4, the depth the task gave.
- `last_checked`: `{"commit": "<full sha>", "date": "YYYY-MM-DD"}`. The sha is the commit you read (`git rev-parse HEAD`).
- `levels`: a list. Each level has `id` (letters, digits, `-`, `_`), `title`, `level` (1 to 4), `parent` (the id of the level it is drilled from; not on level 1), `nodes` and `edges`.
- A node has `id`, `kind` (`person`, `system`, `container`, `component`, `external` or `store`), `name` (at most 40 characters), `type` (a few words: "Python service"), `purpose` (one or two plain sentences), `sources` (a list of the files it came from) and, only when a deeper level shows its inside, `drill_to` (the id of that level).
- An edge has `from`, `to` (node ids in the same level) and `label`: 1 to 4 words, verb first ("clones, fetches"), or empty.

Optional keys (add them only when you have the fact):
- On the model: `intro` (one or two sentences shown in the header).
- On a node: `screens` (at most 8 of `{"file": "screens/login.png", "caption": "Sign-in"}`), `capabilities` (ids from the capability map that this box serves; with `--trace` they show as links), `no_code` (only on a level 3 component with no code view: why, in one sentence), `schema` and `groups` (only on a level 2 `store`: see the database drill-down).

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
- From depth 3, every `container` and `store` on level 2 has `drill_to` to its own level 3 view, and that view holds at least one `component`. There is no way to skip one.
- At depth 4 the code level is not optional: every level 3 `component` has `drill_to` to its level 4 view, or a `no_code` reason, and under each container or store at least one component opens code.
- Layers by kind, top to bottom: people, the system's own parts (callers above callees), data stores, externals. Put each thing in its right kind; the layout follows from that.

## Every box opens (3)
A reader expects to open any container or data store and find what is inside. Do them all, not the interesting ones: a web front end opens into its screens and client, a database into its table groups and then its tables, an off-the-shelf server into what you configured in it. If the levels get large, that is the design; split the work by container. For a page made by another script from the same `architecture.json`, run `gen_arch.py <folder> --check` to hold it to the same rules.

## Database drill-down: from the real schema
Never type a database's tables by hand. Give the level 2 `store` a schema file written by [tbls](https://github.com/k1LoW/tbls), and the script draws its levels 3 and 4: table groups, then each group's tables with their foreign-key lines and a list of columns, types, keys, checks, triggers and indexes under the diagram.

1. Use a database you may read: a local or throwaway one with the project's migrations applied. Do not point at production unless the author says so. If tbls is not installed, ask the author to install it; do not download it yourself.
2. `tbls out "<connection string>" -t json -o docs/architecture/db.schema.json`. Keep the connection string out of the repo.
3. On the store: `"schema": "db.schema.json"`, no `drill_to`, and name the groups by what the business calls them:

```json
"groups": [{"name": "Orders", "tables": ["orders", "order_lines", "payments"]},
           {"name": "Catalogue", "tables": ["products", "discount_codes"]}]
```

Every table is in exactly one group, at most 12 tables a group and 12 groups; the script names a table you missed or invented. Without `groups` it groups by foreign keys, which is a first look, not the finished page. `capabilities`, `purpose` and the rest of the store stay as they are. Run tbls again after a migration.

The page shows names, types, keys, comments, check rules, trigger names and index names, never default values, trigger bodies or rows. The schema file itself holds more (defaults, view and trigger code): read it before you commit it. `example/db.schema.json` is a small one.

## The code level (4)
This is the design level, and people miss it when it is gone. One view per component: the files, classes or main functions inside it, the tables it writes, and the calls between them, each with its `sources`. Read them from the code. If you only have a report and no code, get the code; do not stop at level 3 without saying so. `no_code` is for a component with nothing of its own inside (a route table, a wrapper round a library), never for "not read yet". A view over 12 boxes: group by file.

When you update older docs or a hand-made page, compare levels first: every level and view the old one had is still there, or you say which one you removed and why.

## Screenshots in the levels
Put the pictures in a `screens/` folder next to the model (png, jpg, webp or svg, at most 2 MB each). Attach each to the box that shows that screen, at the level where a reader looks for it. Use only screens with made-up data: look at every picture before you add it, and leave out one that shows a real person, account, key or internal address. The script embeds the pictures in the page; `--link-screens` links the files instead (smaller page, but keep the folder with it).

## Styling (an input, never hard-coded)
The project's look comes from `theme.json` in the docs folder, or `--theme <file>`. Ask for the colours, fonts and logo, or take them from the project's own stylesheet or brand files, and say where you took them from. All keys are optional. `brand` (the header and dark blocks) and `accent` (highlights) set most of the look. For a dark page add `"mode": "dark"`: the dark surfaces are worked out from `brand`, or set them under `"dark"`. Text colours are adjusted until they can be read. See `kit.py` for the full list.

## Make the page
Run the script from this skill's folder on the docs folder:
`python3 -I <path to this skill>/gen_arch.py docs/architecture [--theme <file>] [--trace docs/traceability/trace.json] [--link-screens]`
It prints the counts (levels, nodes, edges) and writes `index.html` and `README.md` next to the model. If it prints faults, change the model (split a level, shorten a label, merge edges, fix a name) and run it again until it is clean. Never loosen a limit, never edit `index.html` or `README.md` by hand, never write coordinates.

The page is one self-contained file: no network requests, no scripts or fonts from elsewhere (unless you used `--link-screens`). Open it from a checkout in a browser, or run `python3 -m http.server` in the folder. GitHub shows the file's source, not the page.

`example/` holds a small finished model (an online shop, four levels) with its generated page and README. Look at it before the first run.

## Check the page
Open `index.html` in a browser at desktop width and at phone width. Zoom into every box marked `zoom in`, go up again, and open a picture. Read each level: can a new reader tell what calls what? If not, split the level or shorten names. If you have no browser, say that the page was not seen.

## Facts
- Facts come from the code, config and existing docs you read. Name the source in `sources`. Write in plain language: short sentences, no jargon without a gloss.
- What you cannot verify from the code or the agreed design does not go in the model: record it as a gap in `progress.json`. Never invent a user, system, link or reason.
- Never write secrets, tokens, keys, passwords, real data, personal names or addresses, host names, internal URLs, customer facts or private business facts. Describe a thing by its role ("the payment provider", "the database"), and use made-up names only when an example is needed. If you meet such a value while reading, leave it out and do not copy it.

## First run (no docs yet)
Read the repo: entry points, build and run files, dependency files, config, folder layout, tests. Write `architecture.json` for the depth, run the script, fix what it reports. Put every uncertain item in `progress.json` as a gap or a question.

## Later runs (docs exist)
1. Read `architecture.json` and its `last_checked` commit. See what changed in the code since then (`git diff --stat <commit> HEAD`, then the real files).
2. Change only what differs from the code. Do not rewrite names or text for style. Leave true text alone.
3. Move `last_checked` (commit and date) to the commit you read only after you have checked the model against the code. It is one commit for the whole model, so check every level you keep; record what you could not check as a gap in `progress.json`.
4. If the request asks for a lower depth than the model has, leave the model's `depth` and deeper levels as they are and say so. If it is higher, add the new levels and raise `depth`.
5. Fix wrong claims, remove things that no longer exist, and record anything you can no longer verify as a gap in `progress.json`.
6. Run the script again so `index.html` and `README.md` match the model.

## The change description
Say what changed and why: one line per level (changed or left alone, and the code change behind it), the depth used, the commit checked against, and what went to `progress.json` as unverified. If only `last_checked` moved, say that.

## Before you finish
Every box and line appears in the code, or in a source that states the agreed design. The script ran clean on the final model. `index.html` and `README.md` are the script's output and are committed with the model. No secret-shaped text. The depth is 4 unless the request asked for less.

## If you run inside a review workflow
Make the change as a branch and pull request into the project's development branch. Never answer your own questions or merge your own work.
