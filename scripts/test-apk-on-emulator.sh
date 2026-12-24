#!/usr/bin/env bash
set -euo pipefail

if [[ $# == 0 || ( -z "${APPFORKIDS_SUITE_SEED:-}" && $# == 1 ) ]]; then
    echo 'Usage: APPFORKIDS_SUITE_SEED=seed test-apk-on-emulator.sh COVERAGE_APK' >&2
    echo '       test-apk-on-emulator.sh RELEASE_APK PREVIEW_APK [UPDATE_APK]' >&2
    exit 2
fi

apk=$1
preview_apk=${2:-}
update_apk=${3:-}
source "$(dirname "$0")/ci-emulator.sh"
boot_ci_emulator

adb install "$apk" 2>&1 | tee "$reports/install.log"
if [[ -n "${APPFORKIDS_SUITE_SEED:-}" ]]; then
    # Only the coverage suites need root to seed corrupt private preferences.
    if ! timeout 90s bash -c '
    while true; do
        # adbd can close the connection while restarting; the response to root
        # alone does not establish whether the restarted daemon is ready.
        timeout 10s adb wait-for-device || true
        timeout 10s adb root || true
        if timeout 10s adb wait-for-device &&
           [[ "$(timeout 10s adb shell id -u 2>/dev/null | tr -d "\r")" == 0 ]]; then
            exit 0
        fi
        sleep 2
    done
'; then
        echo "Could not obtain a root adb connection on the disposable emulator within 90 seconds." >&2
        exit 1
    fi
    # Independent suites from cleared data, in a reproducible shuffled order.
    python3 scripts/installed_suites.py --seed "$APPFORKIDS_SUITE_SEED" "$reports" \
        2>&1 | tee "$reports/installed-suites.log"
fi

if [[ -n "$preview_apk" ]]; then
    adb install "$preview_apk" 2>&1 | tee "$reports/preview-install.log"
    time python3 -u scripts/worksheet_smoke_test.py "$apk" 2>&1 | tee "$reports/worksheet-smoke.log"
fi

if [[ -n "$update_apk" ]]; then
    time python3 -u scripts/release_smoke_test.py "$update_apk" 2>&1 | tee "$reports/release-smoke.log"
fi
