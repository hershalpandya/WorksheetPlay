#!/usr/bin/env bash
# Run scripts/scan-skills.sh against a stub skillspector: it passes clean skills, applies each
# skill's own baseline, accepts an incomplete scan only with a stated reason, and fails a skill the
# scanner flags, can't scan or writes no report for.
set -euo pipefail
script="$PWD/scripts/scan-skills.sh"
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
cd "$work"

mkdir -p bin .github/skillspector .agents/skills/notes
for skill in clean accepted risky broken silent partial excused drifted; do
    mkdir -p ".agents/skills/$skill"
    echo "# $skill" > ".agents/skills/$skill/SKILL.md"
done
touch .github/skillspector/accepted.yaml
# A new finding in a baselined skill, with a score too low to fail on its own.
touch .github/skillspector/drifted.yaml
# Both are scanned incompletely; only one has a stated reason.
touch .github/skillspector/partial.yaml
echo '# allow-incomplete: large scripts' > .github/skillspector/excused.yaml

# The stub fails "accepted" unless its baseline is passed, and records every skill it scans.
cat > bin/skillspector <<'EOF'
#!/usr/bin/env bash
skill=$(basename "$2")
echo "$skill" >> scanned.txt
[[ " $* " == *" --fail-on-incomplete "* ]] && strict=1 || strict=0
[[ " $* " == *" --fail-on-findings "* ]] && findings=1 || findings=0
while [[ $# -gt 0 && $1 != --output ]]; do shift; done
output=$2
case "$skill:$*" in
    clean:* | accepted:*--baseline*) score=0 code=0 ;;
    partial:* | excused:*) score=0 code=$strict ;;
    drifted:*) score=24 code=$findings ;;
    broken:*) echo "unreadable source"; exit 2 ;;
    silent:*) exit 0 ;;
    *) score=62 code=1 ;;
esac
printf '{"risk_assessment": {"score": %s, "recommendation": "X"}}\n' "$score" > "$output"
exit "$code"
EOF
chmod +x bin/skillspector

if PATH="$work/bin:$PATH" bash "$script" reports > out.txt 2>&1; then
    echo "scan-skills.sh passed although some skills failed" >&2
    exit 1
fi
expected="SkillSpector failed for: broken drifted partial risky silent"
grep -qx "$expected" out.txt || { cat out.txt; echo "expected: $expected" >&2; exit 1; }
# notes/ has no SKILL.md, so it is not a skill.
[[ $(sort scanned.txt | tr '\n' ' ') == "accepted broken clean drifted excused partial risky silent " ]] || {
    echo "unexpected skills scanned: $(cat scanned.txt)" >&2
    exit 1
}

rm -rf .agents/skills/risky .agents/skills/broken .agents/skills/silent .agents/skills/partial .agents/skills/drifted
PATH="$work/bin:$PATH" bash "$script" reports > out.txt 2>&1 || {
    cat out.txt
    echo "scan-skills.sh failed on clean and baselined skills" >&2
    exit 1
}

rm -rf .agents/skills
if PATH="$work/bin:$PATH" bash "$script" reports > out.txt 2>&1; then
    echo "scan-skills.sh passed without finding any skill" >&2
    exit 1
fi
