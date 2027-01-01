#!/usr/bin/env bash
# CI: install the Google Play version on a disposable emulator and check that it launches.
set -euo pipefail

source "$(dirname "$0")/ci-emulator.sh"
boot_ci_emulator

./gradlew --no-daemon :app:installPlayCoverage -PappforkidsPlayApp=petits-pas 2>&1 \
    | tee "$reports/play-install.log"
python3 -u scripts/play_launch_test.py 2>&1 | tee "$reports/play-launch.log"
