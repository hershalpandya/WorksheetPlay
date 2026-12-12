#!/usr/bin/env bash
# Run a command and rerun it when it failed only because a download was refused or cut off.
# Maven Central often answers GitHub runners with HTTP 429 (Too Many Requests); Gradle's own
# retries (gradle.properties) cover short refusals, and this covers the longer ones.
#
# Usage: scripts/retry-on-network-error.sh <command> [args...]
# RETRY_ATTEMPTS (default 3) runs in total; RETRY_DELAY_SECONDS (default 60) before the first
# rerun, doubled before each later one. Any other failure exits at once with its own status.
set -uo pipefail

if [[ $# == 0 ]]; then
    echo "usage: $0 <command> [args...]" >&2
    exit 2
fi

attempts=${RETRY_ATTEMPTS:-3}
delay=${RETRY_DELAY_SECONDS:-60}
# Plugin lookups hide the status: a refused download of a published plugin reads as
# "could not resolve plugin artifact" (Roborazzi 1.81.0 failed so in several runs and passed in others).
# A plugin that truly does not exist prints the same line, so it fails only after the retries.
network_error='Received status code (408|429|5[0-9][0-9])|Could not (GET|HEAD) '"'"'https?://|could not resolve plugin artifact|Read timed out|Connect timed out|Connection reset|Remote host terminated the handshake'
log=$(mktemp)
trap 'rm -f "$log"' EXIT

for ((attempt = 1; ; attempt++)); do
    "$@" 2>&1 | tee "$log"
    status=${PIPESTATUS[0]}
    if ((status == 0)); then
        exit 0
    fi
    if ((attempt >= attempts)) || ! grep -Eq "$network_error" "$log"; then
        exit "$status"
    fi
    echo "::warning::Download failed (attempt $attempt of $attempts); retrying in ${delay}s." >&2
    sleep "$delay"
    delay=$((delay * 2))
done
