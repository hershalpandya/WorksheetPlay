#!/usr/bin/env bash
# Scan every agent skill in .agents/skills with NVIDIA SkillSpector's static analysis (no LLM).
# A skill fails when its risk score is above 50 (DO NOT INSTALL) or its analysis is incomplete.
# Findings reviewed and accepted for a skill live in .github/skillspector/<skill>.yaml, made with
# `skillspector baseline .agents/skills/<skill> --no-llm --reason "<why>" -o <that file>`; each
# skill gets its own because SkillSpector can't apply a baseline to a recursive scan.
# Usage: scripts/scan-skills.sh [report-dir]. Needs `skillspector` and `jq` on PATH.
set -u

reports=${1:-build/skillspector}
mkdir -p "$reports"
failed=()

for skill_dir in .agents/skills/*/; do
    skill=$(basename "$skill_dir")
    [[ -f $skill_dir/SKILL.md ]] || continue
    args=(scan "$skill_dir" --no-llm --fail-on-incomplete --format json --output "$reports/$skill.json")
    baseline=.github/skillspector/$skill.yaml
    [[ -f $baseline ]] && args+=(--baseline "$baseline")

    skillspector "${args[@]}" > "$reports/$skill.log" 2>&1
    status=$?
    if [[ -s $reports/$skill.json ]]; then
        summary=$(jq -r '"\(.risk_assessment.score)/100 \(.risk_assessment.recommendation)"' "$reports/$skill.json")
    else
        summary="no report"
        status=2
    fi
    printf '%-32s %s\n' "$skill" "$summary"
    if [[ $status != 0 ]]; then
        failed+=("$skill")
        cat "$reports/$skill.log"
    fi
done

if [[ ${#failed[@]} != 0 ]]; then
    echo "SkillSpector failed for: ${failed[*]}" >&2
    echo "Rerun one with: skillspector scan .agents/skills/<skill> --no-llm" >&2
    exit 1
fi
