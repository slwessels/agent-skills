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
