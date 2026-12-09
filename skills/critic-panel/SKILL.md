---
name: critic-panel
description: Reviews a piece of work (a spec, plan, document, copy or decision) with several independent, read-only critics who each look from a different angle, then has a separate verifier try to disprove every finding before the author sees it. Bounded rounds with a clear stopping rule. Use when the user asks to pressure-test, review, tear apart or make solid a substantial deliverable before it is finalised.
---

# Critic panel

Goal: find the problems that matter, and only the real ones. A critic asked for problems will always find some, so every finding must survive a second pass that tries to prove it wrong.

## Settings (override in the request)
| Setting | Default |
|---|---|
| Critics per round | 3 to 5, chosen for the work |
| Maximum rounds | 3 |
| Critic tools | Read, search, list. Read-only. No web, no shell, no writing. |
| Who edits | Only you, the main skill, and only after the author agrees |
| Critic and verifier model | The latest Haiku, by passing `model: haiku` when you start each sub-agent. Use a larger one only for work that needs it, and say so. |
| Your own model | Run this skill in a mid-size model or larger. Small models tend to skip the sub-agents and review alone, which breaks the method. |

## Steps

### 1. Review contract
Write four lines before anything starts, and show them to the author if any is unclear:
- **Target:** what is being reviewed (a path or text).
- **Bar:** what "good enough" means (for example: a coding agent can build milestone 1 without guessing).
- **Out of scope:** what critics must ignore (style, wording taste).
- **Severity:** P0 stuck or wrong build; P1 likely wrong or missing; P2 weak; P3 nit. Report P3 only if asked.
If the bar is unclear, ask one question. Do not guess it.

### 2. Choose the critics
Pick 3 to 5 roles from `references/critic-roles.md`, matched to the work. Always include one critic who tries to use or build the thing as written. Roles must differ in what they look for. Do not run two critics with the same angle.
Never review alone, however small the work: the minimum is two critics and one verifier. Scale up from there: a short note gets two critics and one round, a spec for a risky change gets five.

Start the critics with the sub-agent tool. If you cannot start sub-agents, say so plainly and stop; do not substitute a review of your own, and do not describe a review you did alone as a panel.

### 3. Brief each critic
Each critic starts with fresh context and gets only: the target, the bar, its role, its out-of-scope list, and the finding format. Do not give them your own view of the work's problems.
Tell every critic: finding nothing is an acceptable result; do not pad; quote the exact text; say what is wrong, not that it "could be clearer".
Finding format: `id`, `severity`, `where` (quote and location), `problem`, `fix or NEEDS AUTHOR`, `verify by` (the check that would prove it).

### 4. Verify
For each finding of P2 or higher, a separate verifier agent gets the finding and the target, and tries to prove it wrong: is the quote real, is the claim true, is it in scope, is the severity fair? Verdicts: CONFIRMED, WEAKENED (changed severity), or REFUTED. The verifier's severity stands: you may lower a finding's severity on its word but never raise it. Drop refuted findings and list them in one line each so the author can see what was dropped. Check any claim about code or files yourself before acting on it.

### 5. Triage
Merge duplicates. Lead with findings that two or more critics reached independently. Give the author **one numbered list** of questions only they can answer, each with your recommendation. Fix what the files can settle without asking.

### 6. Apply and repeat
Apply the agreed fixes. Keep the original copy beside the improved one. Run the next round with the critics who had confirmed findings plus one critic who has not seen the work before. Stop when any of these is true: a round has no confirmed finding of P1 or higher; the round limit is reached; the author says stop.

### 7. Report
Finish with a short table: finding, who raised it, verdict, what changed. For every confirmed finding keep the **quoted text and its location**; do not paraphrase the evidence away. State how many findings were refuted or dropped, and list them, or say "none were refuted". Say plainly if the last fixes were not re-reviewed.
If no finding of P1 or higher was confirmed, say so plainly: finding nothing serious is a valid result, not a failure of the review.

## Never
- Review alone, or skip the verifier because the work is short.
- Let a critic edit, run commands, or reach the web.
- Count a finding that was not verified.
- Let the author's own agent grade work that agent produced, when a fresh critic is available.
- Run past the round limit.
