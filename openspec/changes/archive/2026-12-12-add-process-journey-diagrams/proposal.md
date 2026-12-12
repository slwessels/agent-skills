## Why
The repo has a C4 skill for software structure but nothing for how work flows. People need first-draft business process and user journey diagrams from a rough idea, with a checkable spec after approval.

## What Changes
- New skill `process-journey-diagrams`: SKILL.md, one stdlib-only Python script (`gen_flow.py`) with three commands (`generate`, `check`, `spec`), an `example/` (a customer applying for a bank account, made-up) and eval cases.
- The agent writes one JSON model. The script checks it, lays out boxes and lines, and writes one offline HTML page: swimlane process, user journey with low-fidelity wireframes, and a state view. Greyscale, "draft" look, click-through between views.
- `spec` writes a markdown spec: one Given/When/Then requirement per step, one test per decision branch, a status table, open questions. Same shape as spec-interview output.
- README row and THIRD_PARTY_NOTICES entry (swimlane diagrams, BPMN, journey maps, state machines).

## How you will check it
1. Open `skills/process-journey-diagrams/example/index.html` in a browser. You see a grey draft page with a process swimlane, a journey and a state view.
2. Click a process step. A detail panel opens, with a link to its journey step; click it and the journey step opens, with a link back.
3. Click a journey screen. A grey wireframe with labelled blocks opens.
4. Narrow the window to phone width. Text stays whole; only the diagram scrolls sideways.
5. Run `python3 -I skills/process-journey-diagrams/gen_flow.py check <broken folder>`. Each fault is named.

## Impact
Adds files only. No change to existing skills.
