---
name: capability-map
description: Create and keep up to date a business capability map of any product as one self-contained, clickable HTML page, plus a plain-language README. Each capability shows its parts, the share that is built, open questions, risks and screenshots, with tables of decisions, business rules and key points. Takes the project's own colours, fonts and logo as input. Use when asked for a capability map, business capability model, "how much is built", or to refresh such a page.
---

# Business capability map

One page that a business person understands in a minute: what the business must be able to do, and how much of each is built. Facts come from the code, tests, decision records and the author.

You do not draw and you do not calculate. You write `capability-map.json`; `gen_capmap.py` (next to this file) checks it, computes the percentages and writes `index.html` and `README.md`.

## Where the files go
`docs/capabilities/`, unless the project already has a folder for this. `index.html` and `README.md` are the script's output: change the model and run the script again.

## One simple view
- One map. Do not split it by branch, environment or team.
- Capabilities are what the business does ("Collect payments"), not systems or screens ("Payment service").
- Group them in layers, usually Customer, Core, Support. At most 16 capabilities and 10 parts each. Aim for about 10 capabilities.
- Simple must still be accurate: when you merge detail, keep every rule and open question that changes a decision.

## The model
Strict: a key that is not listed is refused. `example/capability-map.json` shows every key.

| Key | Holds |
|---|---|
| `project`, `as_of`, `measure` (needed) | Name, date (2026-01-31), and in one sentence how "built" was counted |
| `intro`, `links` | Two sentences for the header; links to other maps (`label`, `href`: relative or https) |
| `layers` (needed) | `name` and `capabilities`: `id`, `name`, `parts`; optional `screens`, `risks`, `in_total` (false leaves it out of the total) |
| part | `name`, `built` (0 to 100), `note` (what is there now); `id` such as `2.1`, needed for traceability |
| `questions` | `id` (Q1), `text`, `capability`, `until` (what you do until it is answered) |
| `decisions` | `date`, `text`, `capability` (or `all`) |
| `rules` | `text`, `capability` (or `all`) |
| `notes` | Key points, short |

A capability's percentage is the mean of its parts. The total is the mean of all parts that count.

## Build percentages
The default measure: the share of a part's rules and steps that have tested code; a half-built one counts half. Count from the code and tests, per part. A screen with a stand-in provider is not a working integration. If you did not check the code yourself, say whose report the figure comes from in `notes`.

## Styling (an input, never hard-coded)
`theme.json` in the docs folder, or `--theme <file>`: `name`, `logo`, `colors` (`bg`, `ink`, `muted`, `panel`, `line`, `brand`, `accent`, `link`) and `fonts`. All optional; `kit.py` has the full list. `brand` and `accent` set most of the look. Add `"mode": "dark"` for a dark page; its surfaces are worked out from `brand`. Ask for the project's styling, or read it from its stylesheet or brand files and say where you took it from. The same file styles the `architecture-docs` and `journey-map` skills.

## Run
`python3 -I <path to this skill>/gen_capmap.py docs/capabilities [--theme <file>] [--trace docs/traceability/trace.json] [--link-screens]`
Fix every fault it prints and run it again. Screenshots go in `screens/` next to the model (png, jpg, webp or svg, at most 2 MB each).

## Traceability
Give every part an `id` and keep it for life. The `traceability` skill links requirements and tests to those ids; `--trace` then shows them under each capability.

## Check the page
Open it in a browser at desktop and phone width: select each capability, each section in the bar, and a picture. If you have no browser, say that the page was not seen.

## Facts and safety
- Never invent a capability, percentage, rule, decision or answer. An unknown is an open question.
- No secrets, real personal data, host names or internal addresses. Look at every screenshot before you add it: made-up data only.
- Before you publish or update a shared copy, check who can open it. Tell the author if anyone outside their organisation can, before you add to it.

## Later runs
Read the model, then what changed since `as_of` (commits, decisions, answers). Change only what differs, move answered questions into `decisions`, set the new date, and run the script. Say what changed.
