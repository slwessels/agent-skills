---
name: build-progress
description: Keep build status apart from the reference docs. One page that overlays built and tested status, gaps, open questions, decisions and wording to fix on the same capability and journey-step ids as the architecture, capability and journey maps, from one status file. Private by default; it and the three maps link to each other. Use when asked how much is built or tested, for a build map, status or progress page, a gap list, or to take status, old versions and rollout notes out of the architecture, capability or journey docs.
---

# Build progress

The three maps are the technical reference: what the system is, in its agreed design. This page is the only place that says how far the build is.

| Reference (`architecture-docs`, `capability-map`, `journey-map`) | Progress (this skill) |
|---|---|
| Agreed scope, built or not | Which of it is built and tested |
| No status, percentages, old versions, rollout notes or open questions | Status, gaps, open questions, decisions, wording to fix |
| Safe to hand to a reader of the product | Internal. The reference pages link to it but carry none of its status |

You write `docs/progress/progress.json`; `gen_progress.py` (next to this file) checks every id against the three models and writes `index.html` and `README.md` beside it.

## The four maps link to each other
Architecture, capabilities, journeys and build progress each carry a switcher to the other three. Keep the folders side by side as `docs/architecture`, `docs/capabilities`, `docs/journeys` and `docs/progress` and it finds them. Rerun the others after you add a map. When the pages are published at their own addresses, write them once in `docs/maps.json` and rebuild all four:

```json
{"architecture": "https://example.com/architecture", "capabilities": "https://example.com/capabilities",
 "journeys": "https://example.com/journeys", "progress": "https://example.com/progress"}
```

`null` leaves a map out of every switcher. An `https` link opens in a new tab. The switcher names the build progress page; that page stays private, so if outside readers can open a reference page, tell the owner they will see a link they cannot open.

## The file
`example/docs/progress/progress.json` shows the shape. Strict: a key that is not listed is refused.

| Key | Holds |
|---|---|
| `project`, `as_of`, `measure` (needed) | Name, date, and in one or two sentences how "built" and "tested" were counted and from what commit or report |
| `intro`, `pages` | Header text; addresses of the `architecture`, `capabilities` and `journeys` pages when they are not in `../<name>/index.html` |
| `parts` | Capability part id to `built` (0 to 100), optional `tested` (0 to 100), `note` |
| `steps` | `journey.step` to `status` (`built`, `partial`, `designed`, `none`), optional `note` |
| `boxes` | Optional, architecture status: `level/node` to `built`, `planned`, `note` |
| `gaps` | `text`, `on`, optional `severity` (`high`, `medium`, `low`) |
| `questions` | `id` (Q1), `text`, `on`, optional `until` |
| `decisions` | `date`, `text`, `on` |
| `wording` | `says`, `rule`, optional `ref`: where the product's own words and the rules differ |
| `not_in_total`, `notes` | Ids left out of the totals; anything else |

`on` is a capability id, part id, `journey.step`, `level/node` or `all`. An id that is not in a model is refused, so progress cannot drift from the reference.

## Run
```
python3 -I <this skill>/gen_progress.py docs/progress [--trace docs/traceability/trace.json] [--theme <file>]
```
With `--trace` each part and step also shows its test state (`traceability` skill). That check reads this file too, so it asks no running test of something not yet built.

## Older models that still hold progress
The reference generators refuse progress keys. Move them once:
```
python3 -I <this skill>/gen_progress.py --split docs
```
It writes `docs/progress/progress.json` and rewrites the models without those keys. It never overwrites a progress file. Commit first, so the change can be reviewed. Then:
1. Give each capability a `purpose`, and each part `does` and `detail`: what it does and what is inside it, not how far it is.
2. Remove what no script can find: previous versions and their languages, migration steps, work packages, notes about the build. The reference describes one current design.
3. Run the three generators and read their `check` lines: they point at text that still reads like progress or history.

## How to fill it
- Every figure comes from code, tests or a named report. Say which in `measure`. A part you did not check has no figure; the page says "not recorded". Never write 0 for unknown.
- A screen with a stand-in provider is not a working integration: say so in a gap.
- Remove a gap when it is closed and a question when it is answered; a decision stays.

## Keep it private
It names what is missing. Publish it only to its owner unless told otherwise, check who can open it before each update, and never add its address to a reference page or model. If you have no browser, say that the page was not seen.
