#!/usr/bin/env bash
# Run staged-file-scoped pre-commit checks, or print them with --dry-run.
set -euo pipefail

dry_run=0
case "${1:-}" in
  "") ;;
  --dry-run) dry_run=1 ;;
  *) echo "Usage: $0 [--dry-run]" >&2; exit 2 ;;
esac

script_dir=$(cd "$(dirname "$0")" && pwd)
if bash "$script_dir/prose-only.sh" --cached; then
  exit 0
fi

run_cmd() {
  if [[ $dry_run == 1 ]]; then
    printf '%s\n' "$*"
  else
    "$@"
  fi
}

contains() {
  local needle=$1 item
  shift
  for item in "$@"; do
    [[ $item == "$needle" ]] && return 0
  done
  return 1
}

flavor_from_dir() {
  local dir=$1
  case "$dir" in
    main | apk | play | debug | release | coverage | test | testDebug | testRelease | testCoverage | androidTest*)
      return 1
      ;;
  esac
  dir=${dir%Debug}
  dir=${dir%Release}
  dir=${dir%Coverage}
  [[ -n $dir ]] || return 1
  printf '%s\n' "$dir"
}

src_dir_of() {
  local rest=${1#app/src/}
  printf '%s\n' "${rest%%/*}"
}

app_id_from_flavor() {
  local flavor=$1
  printf '%s\n' "$flavor" | sed -E 's/([A-Z])/-\1/g' | tr '[:upper:]' '[:lower:]'
}

# The recordings check reads the files on disk, so a lock file that is not staged would pass it.
require_staged() {
  local path
  for path in "$@"; do
    if [[ $(git status --porcelain --untracked-files=all -- "$path") == ?[!\ ]* ]]; then
      echo "$path has changes that are not staged. Run: git add $path" >&2
      exit 1
    fi
  done
}

gradle_lint_task() {
  local flavor=$1
  local first rest
  first=$(printf '%s' "${flavor:0:1}" | tr '[:lower:]' '[:upper:]')
  rest=${flavor:1}
  printf ':app:lint%s%sDebug\n' "$first" "$rest"
}

run_python=0
java_files=()
run_android_lint=0
shared_android_lint=0
touched_flavors=()
audio_apps=()
run_game_art_check=0
run_diagram_verify=0
run_prose_only_test=0
run_pre_commit_scope_test=0
run_retry_test=0
run_scan_skills_test=0
run_media_check=0

while IFS= read -r -d '' path; do
  case "$path" in
    scripts/* | tests/* | pyproject.toml | uv.lock | config/* | \
    app/src/*/assets/games/* | app/src/*/assets/game-archives/* | \
    app/src/*/play-packs.json | app/src/*/starter-approvals.json | app/src/*/vocabulary-digests.json | \
    app/src/*/classification-v*.json)
      run_python=1
      ;;
  esac

  case "$path" in
    app/src/*.java)
      if [[ -f $path ]]; then
        java_files+=("$path")
      fi
      ;;
  esac

  case "$path" in
    app/src/*.java | app/src/*/res/* | app/src/*/AndroidManifest.xml | \
    app/build.gradle | app/lint-baseline.xml | build.gradle | gradle/*.gradle | settings.gradle | gradle.properties | config/apps.json)
      run_android_lint=1
      case "$path" in
        app/src/*/*)
          dir=$(src_dir_of "$path")
          if flavor=$(flavor_from_dir "$dir"); then
            # A removed app has no tasks left to run: check the shared build instead.
            if [[ ! -d app/src/$flavor ]]; then
              shared_android_lint=1
            elif [[ ${#touched_flavors[@]} -eq 0 ]] || ! contains "$flavor" "${touched_flavors[@]}"; then
              touched_flavors+=("$flavor")
            fi
          else
            shared_android_lint=1
          fi
          ;;
        *)
          shared_android_lint=1
          ;;
      esac
      ;;
  esac

  case "$path" in
    app/src/*/assets/audio/* | app/src/*/audio-bundles.json | app/src/*/heard-clips.json)
      dir=$(src_dir_of "$path")
      if flavor=$(flavor_from_dir "$dir") && [[ -d app/src/$flavor ]]; then
        app_id=$(app_id_from_flavor "$flavor")
        if [[ ${#audio_apps[@]} -eq 0 ]] || ! contains "$app_id" "${audio_apps[@]}"; then
          require_staged "app/src/$flavor/audio-bundles.json" "app/src/$flavor/assets/audio/manifest.json"
          audio_apps+=("$app_id")
        fi
      fi
      ;;
    app/src/main/assets/art/*)
      run_game_art_check=1
      ;;
    app/src/main/diagrams/*)
      run_game_art_check=1
      run_diagram_verify=1
      ;;
  esac

  case "$path" in
    app/src/*/assets/audio/* | app/src/test/screenshots/*)
      # A deletion cannot add media back.
      [[ -f $path ]] && run_media_check=1
      ;;
  esac

  case "$path" in
    scripts/prose-only.sh | tests/prose-only.sh)
      run_prose_only_test=1
      ;;
    scripts/pre-commit.sh | .husky/pre-commit | tests/pre-commit-scope.sh)
      run_pre_commit_scope_test=1
      ;;
    scripts/retry-on-network-error.sh | tests/retry-on-network-error.sh)
      run_retry_test=1
      ;;
    scripts/scan-skills.sh | tests/scan-skills.sh)
      run_scan_skills_test=1
      ;;
  esac
done < <(git diff --cached --name-only --no-renames -z)

if [[ $run_media_check == 1 ]]; then
  run_cmd uv run --locked python scripts/tracked_media.py
fi
if [[ $run_prose_only_test == 1 ]]; then
  run_cmd bash tests/prose-only.sh
fi
if [[ $run_pre_commit_scope_test == 1 ]]; then
  run_cmd bash tests/pre-commit-scope.sh
fi
if [[ $run_retry_test == 1 ]]; then
  run_cmd bash tests/retry-on-network-error.sh
fi
if [[ $run_scan_skills_test == 1 ]]; then
  run_cmd bash tests/scan-skills.sh
fi

if [[ $run_python == 1 ]]; then
  run_cmd npm run lint:python
  run_cmd npm run typecheck
  run_cmd npm run test:fast
fi

if [[ ${#java_files[@]} -gt 0 ]]; then
  run_cmd bash scripts/format-java.sh --check "${java_files[@]}"
fi

if [[ $run_game_art_check == 1 ]]; then
  run_cmd uv run --locked python scripts/game_art.py check
fi
if [[ $run_diagram_verify == 1 ]]; then
  run_cmd uv run --locked python scripts/diagram.py verify --bundled
fi

if [[ ${#audio_apps[@]} -gt 0 ]]; then
  for app_id in "${audio_apps[@]}"; do
    # Refuses a manifest whose recordings are not pushed, and names the command for missing ones.
    run_cmd uv run --locked python scripts/audio_bundles.py check --app "$app_id"
    run_cmd uv run --locked python scripts/read_aloud.py check --app "$app_id"
  done
fi

if [[ $run_android_lint == 1 ]]; then
  lint_tasks=()
  if [[ $shared_android_lint == 1 || ${#touched_flavors[@]} -eq 0 ]]; then
    lint_tasks+=(:app:lintPetitsPasDebug)
  fi
  if [[ ${#touched_flavors[@]} -gt 0 ]]; then
    for flavor in "${touched_flavors[@]}"; do
      task=$(gradle_lint_task "$flavor")
      if [[ ${#lint_tasks[@]} -eq 0 ]] || ! contains "$task" "${lint_tasks[@]}"; then
        lint_tasks+=("$task")
      fi
    done
  fi
  run_cmd ./gradlew "${lint_tasks[@]}"
fi
