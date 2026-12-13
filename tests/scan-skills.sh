#!/usr/bin/env bash
# Run scripts/scan-skills.sh against a stub skillspector: it passes clean skills, applies each
# skill's own baseline, and fails a skill the scanner flags, can't scan or writes no report for.
set -euo pipefail
script="$PWD/scripts/scan-skills.sh"
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
cd "$work"

mkdir -p bin .github/skillspector .agents/skills/notes
for skill in clean accepted risky broken silent; do
    mkdir -p ".agents/skills/$skill"
    echo "# $skill" > ".agents/skills/$skill/SKILL.md"
done
touch .github/skillspector/accepted.yaml

# The stub fails "accepted" unless its baseline is passed, and records every skill it scans.
cat > bin/skillspector <<'EOF'
#!/usr/bin/env bash
skill=$(basename "$2")
echo "$skill" >> scanned.txt
while [[ $# -gt 0 && $1 != --output ]]; do shift; done
output=$2
case "$skill:$*" in
    clean:* | accepted:*--baseline*) score=0 code=0 ;;
    broken:*) echo "unreadable source"; exit 2 ;;
    silent:*) exit 0 ;;
    *) score=62 code=1 ;;
esac
printf '{"risk_assessment": {"score": %s, "recommendation": "X"}}\n' "$score" > "$output"
exit "$code"
EOF
chmod +x bin/skillspector

if PATH="$work/bin:$PATH" bash "$script" reports > out.txt 2>&1; then
    echo "scan-skills.sh passed although risky, broken and silent skills failed" >&2
    exit 1
fi
expected="SkillSpector failed for: broken risky silent"
grep -qx "$expected" out.txt || { cat out.txt; echo "expected: $expected" >&2; exit 1; }
# notes/ has no SKILL.md, so it is not a skill.
[[ $(sort scanned.txt | tr '\n' ' ') == "accepted broken clean risky silent " ]] || {
    echo "unexpected skills scanned: $(cat scanned.txt)" >&2
    exit 1
}

rm -rf .agents/skills/risky .agents/skills/broken .agents/skills/silent
PATH="$work/bin:$PATH" bash "$script" reports > out.txt 2>&1 || {
    cat out.txt
    echo "scan-skills.sh failed on clean and baselined skills" >&2
    exit 1
}
