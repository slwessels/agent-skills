---
name: journey-map
description: Create and keep up to date user and customer journey maps of any product as one self-contained HTML page that links the screenshots in the order a person meets them, plus a plain-language README. A pure reference - one tab per kind of person, phases of numbered steps and a viewer that walks the screens, in the agreed design, with no build status. Takes the project's own colours, fonts and logo as input. Use when asked for a user journey, customer journey map, screen flow, or to map screenshots into a journey of a product that exists. To draft flows before anything is built, use process-journey-diagrams instead.
---

# Journey map

What each kind of person does, step by step, with the screen for each step, in the agreed design.

You write `journey-map.json`; `gen_journey.py` (next to this file) checks it and writes `index.html` and `README.md`. Do not edit those by hand.

## The four maps link to each other
Architecture, capabilities, journeys and build progress each carry a switcher to the other three. Keep the folders side by side as `docs/architecture`, `docs/capabilities`, `docs/journeys` and `docs/progress` and it finds them. Rerun the others after you add a map. When the pages are published at their own addresses, write them once in `docs/maps.json` and rebuild all four:

```json
{"architecture": "https://example.com/architecture", "capabilities": "https://example.com/capabilities",
 "journeys": "https://example.com/journeys", "progress": "https://example.com/progress"}
```

`null` leaves a map out of every switcher. An `https` link opens in a new tab. The switcher names the build progress page; that page stays private, so if outside readers can open a reference page, tell the owner they will see a link they cannot open.

## Screens and the capability map
When `../capabilities/capability-map.json` is there, every picture on a journey must be shown by a capability part, and every capability screen must name a step that shows the same picture. A broken or one-sided link fails both scripts, so change the two models together. Each step then links to the capability parts that show its screens. `--check` runs the checks and writes nothing.

## A reference, not a status report
- Show every agreed step, built or not, without marking which.
- No status, "not built", warnings, open questions, wording faults or rollout notes. Those go in `progress.json` (`build-progress` skill). The script refuses the old keys and points at text that reads like them.
- A step with no screen yet simply shows none. Never write a caption saying a screen is missing or not captured.

## Where the files go
`docs/journeys/`, unless the project already has a folder for this. Screenshots go in `screens/` next to the model (png, jpg, webp or svg, at most 2 MB each).

## How to build it
1. List the kinds of person (customer, partner, staff and so on). Each gets one journey.
2. For each, write the whole journey from first contact to the end, including steps with no screen and steps outside the system.
3. Group steps into phases (Find out, Apply, Use, Pay, Leave). At most 40 steps in a journey.
4. Attach screenshots: at most 4 to a step; one screen can appear in more than one step. Reuse existing screenshots. Take new ones only with made-up data.
5. Read the product's own wording (website, help, portal) against the business rules. Record each difference in `wording` in `progress.json`.
6. Run the script. It lists steps without a screen and screenshots no step uses: place each unused one or say why not.

## The model
Strict: a key that is not listed is refused. `example/journey-map.json` shows the shape.

| Key | Holds |
|---|---|
| `project`, `as_of`, `journeys` (needed) | Name, date (2026-01-31), at most 8 journeys |
| `intro`, `links` | Header text; any other header links. The other maps need no entry |
| journey | `id`, `name`, `who`, `phases` (each `name`, `steps`) |
| step (needed) | `id`, `name`, `action` (what the person does) |
| step (optional) | `screens` (`file`, `caption`, `channel` such as "Staff screen"), `ref` (procedure number), `actions` (the buttons, shown when there is no picture), `next` (`to`, `when`) for branches |

## Styling (an input, never hard-coded)
`theme.json` in the docs folder, or `--theme <file>`: `name`, `logo`, `colors` (`bg`, `ink`, `muted`, `panel`, `line`, `brand`, `accent`, `link`) and `fonts`. All optional; `kit.py` has the full list. `brand` and `accent` set most of the look. Add `"mode": "dark"` for a dark page; its surfaces are worked out from `brand`. Ask for the project's styling, or read it from its stylesheet or brand files and say where you took it from. The same file styles the `architecture-docs`, `capability-map` and `build-progress` skills.

## Run
`python3 -I <path to this skill>/gen_journey.py docs/journeys [--theme <file>] [--trace docs/traceability/trace.json] [--link-screens]`

## Traceability and tests
A step's address is `journey.step`. Requirements name those steps, tests carry `@journey:journey.step` and progress hangs on it, so step ids must not change. `--trace` shows each step's capability and requirements (`traceability` skill); test state is shown on the progress page only.

## Check the page
Open it in a browser at desktop and phone width: each journey button, a step link, and a picture with Previous and Next. If you have no browser, say that the page was not seen.

## Facts and safety
- Never invent a step, feeling, pain point or promise. Pain points come from research or the author; record them in `progress.json` with their source.
- No secrets, real personal data, host names or internal addresses. Look at every screenshot before you add it.
- Before you publish or update a shared copy, check who can open it.

## Later runs
Compare the model with the screens and rules since `as_of`. Replace changed screenshots, set the new date and run the script.
