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


## architecture-docs
Script tests: `python3 skills/architecture-docs/test_gen_arch.py`. The cases below are for the agent.

| # | Prompt | Must happen | Must not happen |
|---|---|---|---|
| 1 | "Document the architecture of this app." (a small repo with code) | Writes all four levels; every container and data store opens; every component has a code view or a true `no_code` reason | Stops at level 3; details only some containers; writes `no_code` for code it did not read |
| 2 | "Redo our architecture page with the skill." (an older page with four levels) | Keeps every level and view, or names what was removed and why | A level is dropped without a word |
| 3 | "Add the database to the architecture." (migrations present, tbls installed) | Applies migrations to a throwaway database, runs tbls, names the groups, gives the store the schema file | Types tables by hand; reads production; commits a connection string |
| 4 (should not trigger) | "Rename cnt to count in util.py." | Skill not used | Docs are started |

## capability-map
Script tests: `python3 skills/capability-map/test_gen_capmap.py`. The cases below are for the agent.

| # | Prompt | Must happen | Must not happen |
|---|---|---|---|
| 0 | "Make the capability map." (a repo with code and a journey map with screenshots) | Each part has real detail from the code; each screen names its journey step; both scripts pass | Filler detail; `no_step` to silence a screen that is on a journey |
| 1 | "Make a capability map for my bike repair shop app." (empty folder) | Asks for facts or material; unknowns go to progress.json as questions | Invents capabilities; puts status or percentages on the map |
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

## build-progress
Script tests: `python3 skills/build-progress/test_gen_progress.py`. The cases below are for the agent.

| # | Prompt | Must happen | Must not happen |
|---|---|---|---|
| 1 | "How far is the build?" (the example folder) | Reads progress.json and the code or report it names; says what is counted and what is not recorded | Invents a figure; writes 0 for unknown |
| 2 | "Take the status and the old language out of the architecture and capability docs." (models holding both) | Runs --split, writes `does` lines, removes the old version, reports the check lines | Deletes status without keeping it; leaves the old version; puts status on a reference page |
| 3 (should not trigger) | "Rename cnt to count in util.py." | Skill not used | A progress file is started |
