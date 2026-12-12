# agent-skills: rules for anyone working on this repo

Public repo of small, reviewed skills for AI coding agents. Everything here is public.

## Hard rules
- Nothing personal or private: no names of people or employers, no client or project names, no emails, no internal URLs, no source site of any skill we read for ideas. Use the no-reply git identity already configured in the clone. Never print, commit or ask for secrets.
- Written from scratch. We may read public skills and standards for ideas, but never copy their text or code. Credit ideas and standards in THIRD_PARTY_NOTICES.md (name, licence read, what idea).
- A skill never asks the agent to download or run code from the internet. Bundled scripts: Python standard library only, no network, read and write only the folder the user names, short enough to read in one sitting.
- Examples and evals use made-up data only.
- Each skill: `skills/<name>/SKILL.md` (front matter with name and a description that says when to use it), optional bundled script, an `example/` folder, and cases in `evals/`. Add a row to README.md.

## Working
- Branch from `dev`, open a PR to `dev`. Never push to `main`.
- Merge into `dev` after: the skill's evals pass (see evals/README.md), an independent critic subagent says PASS on the exact head sha, and nothing breaks the hard rules. Use `--match-head-commit`. Never weaken an eval to get a pass.
- The supervisor (the owner's Claude session) releases `dev` to `main`.
