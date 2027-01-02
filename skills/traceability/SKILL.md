---
name: traceability
description: Trace every business capability to its requirements and every requirement to a test, and fail when a link is broken or missing. One registry file, test tags, a check script, a matrix, Playwright skeletons for user journeys, and links shown on the capability map, journey map and architecture pages, with test state on the build progress page. Use when asked for traceability, a requirements matrix, referential integrity between docs and tests, "which capabilities are tested", or to turn user journeys into Playwright tests.
---

# Traceability: capability, requirement, test

The check answers three questions with evidence: what must the business do, which requirement says so, and which test proves it.

## The chain
| Link | Written where | Id |
|---|---|---|
| Capability and part | `capability-map.json` (the `capability-map` skill). Give every part an `id` such as `2.1` | Never reuse or renumber an id |
| Journey step | `journey-map.json` (the `journey-map` skill) | `journey.step`, such as `buyer.pay` |
| Requirement | `docs/traceability/registry.json` | Such as `REQ-ORD-1` |
| Test | A tag on the test | `@req:REQ-ORD-1`, `@cap:2.2`, `@journey:buyer.pay` |

```ts
test('pays for the basket', { tag: ['@journey:buyer.pay', '@req:REQ-ORD-2'] }, async ({ page }) => { ... });
```

A tag in the test title or on a `test.describe` block also counts. `test.skip` and `test.fixme` are plans, not tests.

## The registry
`example/docs/traceability/registry.json` shows the shape.

| Key | Holds |
|---|---|
| `requirements` | `id`, `text` (one checkable sentence), `capability` (a capability or part id); optional `steps` (journey step ids) and `source` (the document or rule it comes from) |
| `skips` | `id` (capability, part, requirement or step) and `reason`: why it has no requirement or test. Not needed for "not built yet": that is read from `progress.json` |
| `pages` | Optional addresses of the `capabilities`, `journeys` and `architecture` pages, relative or https |
| `project` | Name |

Sections the script does not know (decisions, rules, and so on) are kept, and the matrix says they are not checked.

## Screen links
Screens are traced by the map scripts, not by this one: `gen_capmap.py` and `gen_journey.py` fail on a screen link that is broken or one-sided. In CI, run both with `--check` beside this check.

## Run
```
python3 -I <this skill>/trace_check.py docs/traceability --tests tests
```
It writes `trace.json` and `matrix.md`. Then rebuild the pages with `--trace docs/traceability/trace.json`: the three reference pages show requirements and links between each other; the build progress page also shows test state.

When `docs/progress/progress.json` exists (`build-progress` skill), a part at `built: 0` or a `designed` or `none` step needs its requirement but no running test. Without that file everything counts as built. The links between pages are relative, so keep the `docs/` folders together. If each page is published at its own address, give those `https` addresses in `pages`; some hosts drop the part after `#`, so a link may open the top of the page.

| Option | Use |
|---|---|
| `--tests <folder>` | Where the test files are; repeat it for unit and browser tests |
| `--results <file>` | Playwright's JSON report, so pages show passed and failed: run the tests with `--reporter=json` |
| `--stubs <new.spec.ts>` | Writes one `test.fixme` for each built step without a test. It never overwrites a file |
| `--check` | For CI: writes nothing, and also fails when `trace.json` or `matrix.md` is out of date. Leave `--results` out of the committed files or `--check` will differ |
| `--capabilities`, `--journeys`, `--progress` | When the files are not in the default folders |

It exits 1 on: an id used twice; a requirement or tag that names nothing; a test with no tag; a capability or part with no requirement; a step that no requirement or test names; anything built with no running test. The last three pass only with a reason in `skips`. A broken reference writes nothing.

## How to work
1. Read the capability map, journey map, requirement documents and existing tests.
2. Write requirements from what those sources say. Never invent one to make the check pass. An unknown is an open question for the author.
3. Tag the tests that really check a requirement. Read the assertion first: a test that only opens a page does not prove a rule.
4. Run the check. Fix broken links. For each gap, write the test, or record the real reason in `skips`.
5. `matrix.md` holds test state: keep it internal, like the progress page.
6. For journeys, use `--stubs`, then fill in each test with the steps and assertions and change `test.fixme` to `test`.

## Facts and safety
A passing check means the links are whole, not that the product is right. Say which tests ran and which are only written. No secrets or real personal data in the registry, tags or test data.
