---
name: journey-map
description: Create and keep up to date user and customer journey maps of any product as one self-contained HTML page that links the screenshots in the order a person meets them, plus a plain-language README. One tab per kind of person, phases of numbered steps, build status, open questions, warnings and a viewer that walks the screens. Takes the project's own colours, fonts and logo as input. Use when asked for a user journey, customer journey map, screen flow, or to map screenshots into a journey of a product that exists. To draft flows before anything is built, use process-journey-diagrams instead.
---

# Journey map

What each kind of person does, step by step, with the screen for each step. A reader must see at once where the journey works, where it stops and what is still to decide.

You write `journey-map.json`; `gen_journey.py` (next to this file) checks it and writes `index.html` and `README.md`. Do not edit those by hand.

## Where the files go
`docs/journeys/`, unless the project already has a folder for this. Screenshots go in `screens/` next to the model (png, jpg, webp or svg, at most 2 MB each).

## How to build it
1. List the kinds of person (customer, partner, staff and so on). Each gets one journey.
2. For each, write the whole journey from first contact to the end, including steps with no screen and steps outside the system. A map of only the built screens hides the gaps.
3. Group steps into phases (Find out, Apply, Use, Pay, Leave). At most 40 steps in a journey.
4. Attach screenshots: at most 4 to a step; one screen can appear in more than one step. Reuse existing screenshots. Take new ones only with made-up data.
5. Read the product's own wording (website, help, portal) against the business rules. Record each difference in `mismatches`.
6. Run the script. It lists steps without a screen and screenshots no step uses: place each unused one or say why not.

## The model
Strict: a key that is not listed is refused. `example/journey-map.json` shows the shape.

| Key | Holds |
|---|---|
| `project`, `as_of`, `journeys` (needed) | Name, date (2026-01-31), at most 8 journeys |
| `intro`, `links`, `measure` | Header text; links to other maps; how "built" was judged |
| `questions` | Shared open questions: `id` (Q1), `text`. Use the same numbers as the capability map |
| `mismatches` | `says`, `rule`, optional `ref` |
| journey | `id`, `name`, `who`, `phases` (each `name`, `steps`) |
| step (needed) | `id`, `name`, `action` (what the person does), `status`: `built`, `partial`, `designed` or `none` |
| step (optional) | `screens` (`file`, `caption`, `channel` such as "Staff screen"), `ref` (procedure number), `actions` (buttons of a designed screen), `questions` (ids), `open`, `warnings`, `next` (`to`, `when`) for branches |

## Styling (an input, never hard-coded)
`theme.json` in the docs folder, or `--theme <file>`: `name`, `logo`, `colors` (`bg`, `ink`, `muted`, `panel`, `line`, `brand`, `accent`, `link`) and `fonts`. All optional; `kit.py` has the full list. Ask for the project's styling, or read it from its stylesheet or brand files and say where you took it from. The same file styles the `architecture-docs` and `capability-map` skills.

## Run
`python3 -I <path to this skill>/gen_journey.py docs/journeys [--theme <file>] [--link-screens]`

## Facts and safety
- Never invent a step, feeling, pain point or promise. Pain points and feelings come from research or the author; put them in `open` or `warnings` with their source.
- No secrets, real personal data, host names or internal addresses. Look at every screenshot before you add it.
- Before you publish or update a shared copy, check who can open it.

## Later runs
Compare the model with the screens and rules since `as_of`. Replace changed screenshots, move status forward only on evidence, remove answered questions, set the new date and run the script.
