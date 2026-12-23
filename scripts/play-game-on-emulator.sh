#!/usr/bin/env bash
# Play one bundled Petits Pas game on a CI runner's own emulator, as .github/workflows/play-games.yml
# does. PLAY_GAME names the game; PLAY_QUESTIONS and PLAY_FORMS are play_games.py's options for a
# replay. The evidence, with screenshots shrunk to 1000 px, ends up in build/ci/play.
set -euo pipefail

if [[ $# != 1 || -z "${PLAY_GAME:-}" ]]; then
    echo 'Usage: PLAY_GAME=id play-game-on-emulator.sh COVERAGE_APK' >&2
    exit 2
fi
apk=$1
started=$SECONDS

source "$(dirname "$0")/ci-emulator.sh"
boot_ci_emulator
# The tablet's size and density, the mute and the offline mode of the local test emulator.
bash scripts/test-devices.sh emulator
adb install "$apk" 2>&1 | tee "$reports/install.log"
booted=$SECONDS

options=(--app petits-pas --build coverage --evidence "$reports/play" --timings)
if [[ -n "${PLAY_QUESTIONS:-}" ]]; then
    options+=("--questions=$PLAY_QUESTIONS")
fi
if [[ -n "${PLAY_FORMS:-}" ]]; then
    options+=("--forms=$PLAY_FORMS")
fi
result=0
python3 -u scripts/play_games.py "${options[@]}" -- "$PLAY_GAME" 2>&1 | tee "$reports/play.log" ||
    result=$?
echo "Wall time: emulator ready after $((booted - started)) s, play $((SECONDS - booted)) s" |
    tee -a "$reports/play.log"

# Full-size screenshots are slow to download and too large to read.
if command -v mogrify > /dev/null; then
    find "$reports/play" -name '*.png' -exec mogrify -resize '1000x1000>' {} + ||
        echo 'Some screenshots stayed at full size.' >&2
fi
exit "$result"
