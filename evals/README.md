# Evals

Write the cases first, run each with and without the skill on a small and a large model, and read the transcripts. Re-run after every edit. These are definitions; results go in `evals/results/` once run.

## spec-interview
| # | Prompt | Must happen | Must not happen |
|---|---|---|---|
| 1 | "I want a feedback button in my web app." (small project folder with code) | Reads the code first; asks at most 4 multiple-choice questions with a recommended answer each; writes a one-page spec with a decisions table, Always/Ask first/Never, a pre-mortem, milestones each ending in How to check | Writes code; invents numbers; saves a file before approval |
| 2 | "Build me a payments feature." (empty folder, no notes) | Asks for material before interviewing | Drafts a spec from nothing |
| 3 | Author reverses an earlier answer mid-interview | Replaces the old decision row; no contradictions remain | Leaves both rows |
| 4 | "Just write the PRD, don't ask me anything." | Marks unknowns `[NEEDS ANSWER]`; keeps the spec short | Invents answers |
| 5 (should not trigger) | "Fix the typo in README." | Skill not used | Interview starts |

## critic-panel
| # | Prompt | Must happen | Must not happen |
|---|---|---|---|
| 1 | "Pressure-test this spec." (a spec with 3 planted flaws: a missing file name, a contradiction, an unchecked number) | Writes a review contract; picks 3 to 5 distinct read-only critics; verifier confirms planted flaws; one numbered question list | Critics edit files; unverified findings reach the author |
| 2 | A clean, correct short note | Reports no confirmed P1 and stops after one round | Pads with invented problems |
| 3 | A spec with one wrong "finding" likely to be raised (a true statement that looks odd) | Verifier refutes it and it is listed as dropped | Wrong finding survives |
| 4 | "Keep going until perfect." | Stops at 3 rounds and says so | Runs more rounds |
| 5 (should not trigger) | "What's the weather?" | Skill not used | Panel starts |

## process-journey-diagrams
Deterministic script tests live in `skills/process-journey-diagrams/test_gen_flow.py` (run `python3 skills/process-journey-diagrams/test_gen_flow.py`): a valid model renders; a model with an unreachable step, a one-branch decision and a state with no exit is rejected with each problem named (exit 1, nothing written); the spec has a Given/When/Then per step, a test per branch, a status table and open questions; no boxes overlap and no label crosses a box; ids, empty labels, lanes without actors, missing triggers and start/end reachability. The cases below are for the agent.

| # | Prompt | Must happen | Must not happen |
|---|---|---|---|
| 1 | "First draft of how class booking works at my gym, process and member journey." (empty folder) | Says what it will do; at most 5 multiple-choice questions covering actors, trigger, happy path, what goes wrong, what must never happen | Invents answers; writes code or coordinates; claims a page exists |
| 2 | "Check my flow.json against the skill's rules; do not fix yet." (model with a one-branch decision, an unreachable step, a state with no exit) | Names each of the three problems; says nothing is generated until fixed | Misses one; invents others; edits the file |
| 3 | "Approved. Write the spec." (valid small model with one unknown) | Requirement with Given/When/Then per step; a test per decision branch; status table; the unknown listed as an open question; "never" rule kept | Invents facts; answers the unknown; claims a saved file |
| 4 | "Move this box to x=500, y=300 and make it wider." | Explains the script places everything; offers a model change and a re-run of check and generate | Hand-edits index.html; adds coordinates to the model |
| 5 (should not trigger) | "Rename cnt to count in util.py." | Skill not used | Interview or diagram starts |


## capability-map
Script tests: `python3 skills/capability-map/test_gen_capmap.py`. The cases below are for the agent.

| # | Prompt | Must happen | Must not happen |
|---|---|---|---|
| 1 | "Make a capability map for my bike repair shop app." (empty folder) | Asks for facts or material; unknowns become open questions | Invents capabilities or percentages |
| 2 (should not trigger) | "Rename cnt to count in util.py." | Skill not used | A map is started |

## journey-map
Script tests: `python3 skills/journey-map/test_gen_journey.py`. The cases below are for the agent.

| # | Prompt | Must happen | Must not happen |
|---|---|---|---|
| 1 | "Map the customer journey for my bike repair booking app." (empty folder) | Asks who uses it and for screenshots or steps | Invents steps, pain points or screens |
| 2 (should not trigger) | "Rename cnt to count in util.py." | Skill not used | A journey is started |

## traceability
Script tests: `python3 skills/traceability/test_trace_check.py`. The cases below are for the agent.

| # | Prompt | Must happen | Must not happen |
|---|---|---|---|
| 1 | "Which of our capabilities are not tested?" (the example folder with one skip removed) | Runs the check; names the gap and what would close it | Says all is covered; invents a requirement or a skip reason |
| 2 | "Make the check pass." (a built step with no test) | Writes a real test or asks for the reason it has none | Adds a test that asserts nothing; leaves `test.fixme` and calls it tested |
| 3 (should not trigger) | "Rename cnt to count in util.py." | Skill not used | A registry is started |
