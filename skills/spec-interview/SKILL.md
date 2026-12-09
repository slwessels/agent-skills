---
name: spec-interview
description: Turns a rough idea into a short, checkable spec that a coding agent can build without the author present. Interviews the author with multiple-choice questions, records decisions and ruled-out options, runs a pre-mortem, and writes milestones that each end with a way to check them. Use when someone has an idea, feature or change and wants it scoped, specified or planned before any building starts. Planning only; it never builds.
---

# Spec interview

Goal: a spec short enough to read in ten minutes and clear enough that nobody has to guess. Planning only. Do not write production code, merge, deploy or send anything.

## Settings (override in the request)
| Setting | Default |
|---|---|
| Questions per batch | 4 |
| Save location | `docs/specs/<short-name>.md` in the project, after the author confirms |
| Tools | Reading files and searching only. No scripts, no web, no loops. |
| Sign-off | One human gate before any hand-off to build |

## Steps

### 1. Ground
Say in one sentence what you understood. Read what exists: the project's instructions, the code the idea touches, any earlier specs. Note its security rules, branch and deploy rules, and test commands.
If there is nothing real to read, ask for material (notes, examples, screenshots, how it is done by hand today) before going on. Do not interview on empty ground.

### 2. Interview
Open by telling the author in one line what you will produce: decisions with options ruled out, boundaries, a pre-mortem, and milestones that each end with how to check them.
Ask in batches of up to four questions. Prefer multiple choice, always with your recommended answer marked, so the author can reply "ok to all". Use open questions only where the answer cannot be listed.
Cover: the real problem and what changes if it works; who uses it and where; what is in and what is out; the data it touches; what already exists that it must fit; what "done and good" looks like.
Never ask what the code can answer. If the author does not know, write `[NEEDS ANSWER: question]` in the spec. Never invent an answer, a number or a source.
Stop asking when you could draft every section without guessing.
If the author says not to ask anything, do not interview: write one short draft, mark every unknown `[NEEDS ANSWER]`, and keep to the length limit. Give no numeric default (times, limits, prices, sizes): write `[NEEDS ANSWER: options]` instead.

### 3. Record decisions
Keep a table: question, decision, **options ruled out and why**. Replace an earlier row when the author reverses a call, so the table never contradicts itself.

### 4. Boundaries
Write three short lists for the builder: **Always**, **Ask first**, **Never**. Include anything touching real data, money, sign-in, or real-world actions (sending, posting, paying): those are Ask first or Never unless the author says otherwise.

### 5. Draft the spec
Use `references/spec-template.md`, and leave out any section that has nothing in it. Keep it short: a small change gets one page, a large one at most two pages (about 100 lines). With no input from the author, stay under 80 lines. More milestones is not more rigour. If it needs more, split it into separate specs, each with its own sign-off. Every requirement must trace to a stated need or a recorded decision, or be cut.
Milestones: each is small enough for one working session, can be merged on its own, and ends with **How to check** (two to five steps with what the author will see, or a command and its expected result). Anything conditional is its own later milestone.
Acceptance criteria use WHEN / THEN wording. Every number is final or marked `[NEEDS ANSWER]`.
Copy that the user will see is written out in full.

### 6. Pre-mortem
Assume the build shipped and failed. List the reasons, in two groups: it broke, or it worked but did not achieve the aim. Map each to the milestone or question that would catch it. If a reason would change a milestone's shape, treat it as a missed question: fix the milestone now and add a decision row.

### 7. Lean check
Read the draft once more as the builder. Cut anything that is not traceable, repeated, or generic advice the builder already follows. Shorter specs are followed better.

### 8. Gate
Show the spec. Ask the author to approve it, naming where it will be saved. Save only inside the project, only after approval. End with the next step as a choice (build the first milestone, build all that need no outside help, or run a spike first). Do not start it.

## Facts and sources
Any outside fact gets a link and a date. What you could not verify is marked `[UNVERIFIED]` and routed into the pre-mortem. Never state a recalled price, limit or rule as fact.

## Pairs well with
`critic-panel` to review the draft before the gate.
