#!/bin/bash
# Runs inside the sandbox. Usage: inside.sh "<skill>:<case>:<model>:<with|without> ..."
# Each run is a fresh folder with only the made-up fixture. The model gets read tools only; the critic-panel runs also get the Agent tool.
SRC=/work/src; OUT=/work/out; mkdir -p $OUT /work/runs
J=claude-sonnet-5-5   # the judge
for spec in "$@"; do
  IFS=: read -r skill case model cond <<<"$spec"
  w=/work/runs/$skill-$case-$model-$cond; rm -rf $w; mkdir -p $w; cp -r $SRC/evals/cases/$skill/$case/fixture/. $w/; cd $w
  tools="Read,Grep,Glob"; [ "$skill" = critic-panel ] && tools="Read,Grep,Glob,Agent"
  args=(-p --model "$model" --setting-sources "" --no-session-persistence --tools "$tools" --allowedTools "$tools" --add-dir $SRC/skills)
  if [ "$cond" = with ]; then
    args+=(--append-system-prompt "$(cat $SRC/skills/$skill/SKILL.md)

Reference files for this skill are in $SRC/skills/$skill/references/.")
  fi
  s=$(date +%s)
  timeout 1200 claude "${args[@]}" -- "$(cat $SRC/evals/cases/$skill/$case/prompt.txt)" > $OUT/$skill-$case-$model-$cond.txt 2>$OUT/$skill-$case-$model-$cond.err
  rc=$?; e=$(( $(date +%s) - s ))
  echo "=== RUN $spec rc=$rc secs=$e ==="
  jp="You are a strict grader. Below are a rubric and an AI assistant's response. For each rubric item output one line: the item number, PASS or FAIL, and a short reason. Judge only what the response actually says.

RUBRIC:
$(cat $SRC/evals/cases/$skill/$case/rubric.txt)

RESPONSE:
$(head -c 12000 $OUT/$skill-$case-$model-$cond.txt)"
  timeout 300 claude -p --model $J --setting-sources "" --no-session-persistence --tools "" -- "$jp" 2>/dev/null
  echo "--- RESPONSE ($spec) ---"; head -c 6000 $OUT/$skill-$case-$model-$cond.txt; echo; echo "--- END ---"
done
