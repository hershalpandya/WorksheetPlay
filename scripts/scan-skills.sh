#!/usr/bin/env bash
# Scan every agent skill in .agents/skills with NVIDIA SkillSpector's static analysis (no LLM).
# A skill fails when its risk score is above 50 (DO NOT INSTALL) or its analysis is incomplete.
# A skill with a baseline also fails on any finding the baseline does not accept, whatever the score.
# Findings reviewed and accepted for a skill live in .github/skillspector/<skill>.yaml, made with
# `skillspector baseline .agents/skills/<skill> --no-llm --reason "<why>" -o <that file>`; each
# skill gets its own because SkillSpector can't apply a baseline to a recursive scan.
# A baseline with a line `# allow-incomplete: <why>` also accepts files the scanner can only
# partly parse.
# Usage: scripts/scan-skills.sh [report-dir]. Needs `skillspector` and `jq` on PATH.
set -u

skills_dir=.agents/skills
export reports=${1:-build/skillspector}
mkdir -p "$reports"

scan() {
    local skill_dir=$1 skill baseline args
    skill=$(basename "$skill_dir")
    baseline=.github/skillspector/$skill.yaml
    args=(scan "$skill_dir" --no-llm --format json --output "$reports/$skill.json")
    [[ -f $baseline ]] && args+=(--baseline "$baseline" --fail-on-findings)
    grep -qs '^# allow-incomplete: .' "$baseline" || args+=(--fail-on-incomplete)
    rm -f "$reports/$skill.json"
    skillspector "${args[@]}" > "$reports/$skill.log" 2>&1
    echo $? > "$reports/$skill.status"
}
export -f scan

skills=()
for skill_dir in "$skills_dir"/*/; do
    [[ -f $skill_dir/SKILL.md ]] && skills+=("$skill_dir")
done
if [[ ${#skills[@]} == 0 ]]; then
    echo "No skills found in $skills_dir/. Run this from the repository root." >&2
    exit 2
fi
printf '%s\0' "${skills[@]}" | xargs -0 -n 1 -P "$(getconf _NPROCESSORS_ONLN)" bash -c 'scan "$1"' _

failed=()
for skill_dir in "${skills[@]}"; do
    skill=$(basename "$skill_dir")
    status=$(cat "$reports/$skill.status" 2>/dev/null || echo 2)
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
    echo "Rerun one with: skillspector scan $skills_dir/<skill> --no-llm" >&2
    exit 1
fi
