---
name: capability-map
description: Create and keep up to date a business capability map of any product as one self-contained, clickable HTML page, plus a plain-language README. A pure reference - each capability shows its parts, what they do, requirements, business rules and screens, in the agreed design, with no build status. Takes the project's own colours, fonts and logo as input. Use when asked for a capability map or business capability model, or to refresh one. For "how much is built", use build-progress.
---

# Business capability map

One page that a business person understands in a minute: what the business must be able to do. Facts come from the requirements, decision records, code and the author.

You do not draw. You write `capability-map.json`; `gen_capmap.py` (next to this file) checks it and writes `index.html` and `README.md`.

## The four maps link to each other
Architecture, capabilities, journeys and build progress each carry a switcher to the other three. Keep the folders side by side as `docs/architecture`, `docs/capabilities`, `docs/journeys` and `docs/progress` and it finds them. Rerun the others after you add a map. When the pages are published at their own addresses, write them once in `docs/maps.json` and rebuild all four:

```json
{"architecture": "https://example.com/architecture", "capabilities": "https://example.com/capabilities",
 "journeys": "https://example.com/journeys", "progress": "https://example.com/progress"}
```

`null` leaves a map out of every switcher. An `https` link opens in a new tab. The switcher names the build progress page; that page stays private, so if outside readers can open a reference page, tell the owner they will see a link they cannot open.

## What the page looks like
Layers as dark blocks of cards. Each card has a ring with the capability's number (one piece of ring per part, which shows size, not progress), badges that count its requirements, rules and screens, and a dotted list of its parts with their ids. Selecting a card jumps to its detail: the same ring, Previous and Next, a note for each part, the business rules, requirements and screenshots. Give every part a `does` line: it is that note, and the script names any part without one. Add screenshots where a capability has screens; they are what makes the page quick to read.

## A reference, not a status report
- Show the whole agreed scope, built or not, without marking which.
- No percentages, status, old versions, migration or rollout notes, open questions or "what is there now". Those go in `progress.json` (`build-progress` skill). The script refuses the old keys and points at text that reads like them.
- Write what the design is, in the present tense: "Takes the money through a payment provider", not "Payment is a stand-in for now".

## Where the files go
`docs/capabilities/`, unless the project already has a folder for this. `index.html` and `README.md` are the script's output: change the model and run the script again.

## One simple view
- One map. Do not split it by branch, environment or team.
- Capabilities are what the business does ("Collect payments"), not systems or screens ("Payment service").
- Group them in layers, usually Customer, Core, Support. At most 16 capabilities and 10 parts each. Aim for about 10 capabilities.
- Simple must still be accurate: when you merge detail, keep every business rule.

## The model
Strict: a key that is not listed is refused. `example/capability-map.json` shows every key.

| Key | Holds |
|---|---|
| `project`, `as_of`, `layers` (needed) | Name, date (2026-01-31), layers |
| `intro`, `links` | Two sentences for the header; any other header links (`label`, `href`: relative or https). The other maps need no entry |
| `layers` | `name` and `capabilities`: `id`, `name`, `parts`; optional `screens` |
| part | `id` such as `2.1` and `name` (needed); `does` (one sentence) |
| `rules` | `text`, `capability` (or `all`) |
| `notes` | Key points of the design, short |

Ids are for life: requirements, tests and progress hang on them. Never reuse or renumber one.

## Styling (an input, never hard-coded)
`theme.json` in the docs folder, or `--theme <file>`: `name`, `logo`, `colors` (`bg`, `ink`, `muted`, `panel`, `line`, `brand`, `accent`, `link`) and `fonts`. All optional; `kit.py` has the full list. `brand` and `accent` set most of the look. Add `"mode": "dark"` for a dark page; its surfaces are worked out from `brand`. Ask for the project's styling, or read it from its stylesheet or brand files and say where you took it from. The same file styles the `architecture-docs`, `journey-map` and `build-progress` skills.

## Run
`python3 -I <path to this skill>/gen_capmap.py docs/capabilities [--theme <file>] [--trace docs/traceability/trace.json] [--link-screens]`
Fix every fault it prints and run it again. Read each `check` line and reword what is really status or history. Screenshots go in `screens/` next to the model (png, jpg, webp or svg, at most 2 MB each). With `--trace` each capability lists its requirements and links to their journey steps (`traceability` skill).

## Check the page
Open it in a browser at desktop and phone width: select each capability, each section in the bar, and a picture. If you have no browser, say that the page was not seen.

## Facts and safety
- Never invent a capability, part or rule. An unknown is an open question, and goes in `progress.json`.
- No secrets, real personal data, host names or internal addresses. Look at every screenshot before you add it: made-up data only.
- Before you publish or update a shared copy, check who can open it. Tell the author if anyone outside their organisation can, before you add to it.

## Later runs
Read the model, then what changed since `as_of` (requirements, decisions, code). Change only what differs, set the new date, and run the script. Say what changed.
