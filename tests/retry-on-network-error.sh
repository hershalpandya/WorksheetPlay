#!/usr/bin/env bash
set -euo pipefail
retry="$PWD/scripts/retry-on-network-error.sh"
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
export RETRY_DELAY_SECONDS=0

# A fake build that fails with the given message until its counter reaches the given run.
cat > "$work/build" <<'EOF'
#!/usr/bin/env bash
count_file=$1 succeed_on=$2 message=$3
count=$(($(cat "$count_file" 2>/dev/null || echo 0) + 1))
echo "$count" > "$count_file"
if ((count >= succeed_on)); then echo "BUILD SUCCESSFUL"; exit 0; fi
echo "$message"
exit 7
EOF
chmod +x "$work/build"

runs() { cat "$work/count"; }
check() {
    local expected_status=$1 expected_runs=$2 succeed_on=$3 message=$4 status=0
    rm -f "$work/count"
    "$retry" "$work/build" "$work/count" "$succeed_on" "$message" > /dev/null 2>&1 || status=$?
    if [[ $status != "$expected_status" || $(runs) != "$expected_runs" ]]; then
        echo "For '$message' expected status $expected_status after $expected_runs runs," \
            "got $status after $(runs)" >&2
        exit 1
    fi
}

rate_limited="> Could not GET 'https://repo.maven.apache.org/maven2/a.pom'. Received status code 429 from server: Too Many Requests"
check 0 1 1 "$rate_limited"
check 0 2 2 "$rate_limited"
check 0 3 3 "$rate_limited"
check 7 3 9 "$rate_limited"
check 7 1 9 "> Could not resolve com.example:missing:1.0. Could not find com.example:missing:1.0."
check 7 1 9 "Compilation failed; see the compiler error output for details."
check 0 2 2 "Could not HEAD 'https://dl.google.com/x.pom'. Read timed out"
check 0 2 2 "Received status code 503 from server: Service Unavailable"
check 0 2 2 "Received status code 429 from server: Too Many Requests"
check 0 2 2 "- Plugin Repositories (could not resolve plugin artifact 'io.github.takahirom.roborazzi:io.github.takahirom.roborazzi.gradle.plugin:1.81.0')"
RETRY_ATTEMPTS=1 check 7 1 9 "$rate_limited"
