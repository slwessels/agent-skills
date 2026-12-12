---
name: process-journey-diagrams
description: Turn a rough idea for an application into first-draft, greyscale business process (swimlane), user journey (with low-fidelity wireframes) and record-state diagrams as one self-contained HTML page you can click through, then write a checkable spec from the approved diagrams. You write a small JSON model; the bundled Python script (standard library only, no network) checks it, places every box, routes every line and writes the page and the spec. Use when asked to draw, sketch or map how work flows, a business process, a user journey, customer steps or the statuses of a record, before anything is built, or to turn approved flow diagrams into a spec.
---

# Process and journey diagrams

These are drafts. They are rough on purpose: boxes, lines and plain labels. Nothing is built from them until the owner agrees.

You do not draw. You talk to the owner, write one model file, `flow.json`, and run the bundled script `gen_flow.py` (next to this file). The script checks the model, places every box, routes every line, checks its own layout and writes `index.html`. You cannot see the page, so the script is your eyes: fix what it reports.

## Say what you will do
Before each step, say in one or two short sentences what you are about to do and why. Use plain words. No jargon without a gloss.

## Step 1: interview (short)
Ask at most five questions in one go. Make each multiple choice, with a recommended answer marked, and room for "other". Cover:
1. Who takes part? (customer, back office, system, third party: which of these)
2. What starts it? (a customer request, a schedule, a message, other)
3. What is the happy path, step by step?
4. What goes wrong? (missing details, a check fails, a person says no, a timeout)
5. What must never happen?

If something is not answered, do not invent it. Put it in the model as `unknown` (see below). Never ask for, or write down, secrets, real customer data, personal names or addresses. Use roles ("the customer", "the back office") and made-up values.

## Step 2: draft the model
One JSON object. Strict: a key not listed here is refused. Never write coordinates (no x, y, width, height): the script places everything.
- `project`: a short name. `summary` (optional): one or two plain sentences. `never` (optional): a list of things that must never happen.
- `actors`: each has `id`, `name`, `kind` (`customer`, `back office`, `system` or `third party`).
- `lanes`: one row per actor in the process view. Each has `id`, `name` and `actor` (an actor id). A lane with no actor is refused.
- `steps`: the process. Each has `id`, `kind` (`start`, `step`, `decision`, `end`), `lane`, `label` (short; it must fit in a small box), optional `data_in` and `data_out` (what it needs and produces), `next` and optional `unknown` (a question you could not answer). `next` is a list of `{"to": "<step id>", "label": "<branch label>"}`. A start or step has exactly one next. A decision has two or more, and every branch has a label. An end has none.
- `journey`: `{"stages": [{"id", "name", "steps": [...]}]}`. A journey step has `id`, `label`, `touchpoint` (the screen or place), `wireframe` (a list of blocks `{"type", "label"}` with type one of heading, text, input, button, list, image, link), `goal`, `pain`, and optional `feeling` (good, okay, bad), `triggers` (a list of process step ids it sets off) and `unknown`.
- `states`: the statuses of one record. `{"record": "<name>", "statuses": [{"id", "name", "initial", "final", "unknown"}], "moves": [{"from", "to", "label", "by", "unknown"}]}`. `by` says who or what makes the move. Mark at least one status `initial` and one `final`.

`example/flow.json` is a small finished model (a customer applying for a bank account, made up). Look at it first.

## Step 3: check, then generate
Say you are about to check the model. Run, from this skill's folder or by its full path:

`python3 -I <path to this skill>/gen_flow.py check <folder>`

It prints one line per problem and exits 1. It checks: every step is reachable from a start and can reach an end; every decision has at least two labelled branches; every lane has an actor; every status has a way in (unless initial) and a way out (unless final); every journey trigger names a real process step; ids are unique; labels are not empty; and the layout is clean: no two boxes overlap, no label sits on a box or on another label, no label is crossed by a line other than its own, and no line passes through a box (labels vs boxes, labels vs lines, lines vs boxes). Anything malformed (for example a list where an id belongs) is reported as a problem line, never a crash. Fix the model and run it again until it is clean. Never loosen a rule, never edit `index.html` by hand, never write coordinates.

Then: `python3 -I <path to this skill>/gen_flow.py generate <folder>` writes `<folder>/index.html`.

Where the folder goes: `docs/flows/` unless the project already has a place for docs. Say which you used.

## Step 4: show and revise
Tell the owner to open `index.html` in a browser (GitHub shows only the source). It has three tabs: the process swimlane, the journey with a wireframe behind every screen, and the states. A click on a box opens its details. Links jump between a process step and the journey step that triggers it. The page works offline.

Describe what the owner will see, ask what is wrong or missing, change the model, check and generate again. Repeat until the owner says it is right. Keep the `unknown` notes for what is still open.

## Step 5: the spec (only on the owner's go)
Do not write the spec until the owner says the diagrams are approved. Then say what you will do and run:

`python3 -I <path to this skill>/gen_flow.py spec <folder>`

It writes `<folder>/spec.md`: one requirement per step with Given, When and Then; one test per decision branch; a status table; the journey; and the open questions (everything marked `unknown`). It has the same shape as a spec from the spec-interview skill, so the two work together. Offer to read it with the owner; the open questions still need answers before building.

## Rules
- The script reads and writes only the folder you name. It uses the Python standard library and no network.
- Never download or run code from the internet. Never write secrets, tokens, real customer data or personal details.
- Facts come from the owner. Mark a guess `unknown`; do not present it as settled.
- Keep the model small: at most 40 steps, 8 lanes, 16 journey steps and 14 statuses. If it needs more, split it into several folders, one per process.
