#!/usr/bin/env bash
# Helper for managing WorksheetPlay GitHub Codespaces from macOS (Antigravity / Claude Code).
set -euo pipefail

REPO="${CODESPACE_REPO:-hershalpandya/WorksheetPlay}"
DEFAULT_MACHINE="basicLinux32gb"
DEFAULT_IDLE_TIMEOUT="15m"
DEFAULT_RETENTION="3d"

usage() {
  cat <<'EOF'
Usage: scripts/codespace.sh <command> [options]

Commands:
  create [branch] [--machine <type>]
      Create a Codespace for <branch> (default: current git branch or main).
      Defaults: --machine basicLinux32gb, --idle-timeout 15m,
                --retention-period 3d (strict $0 GitHub Free-tier friendly).
  status
      List WorksheetPlay Codespaces.
  ssh [name] [-- <cmd...>]
      Connect interactively or run a command via SSH (auto-selects if only one exists).
  ssh-config [name]
      Print SSH config snippet for Antigravity Remote-SSH / Claude Code SSH.
  stop [name|--all]
      Stop one Codespace (auto-selects if only one exists) or all running ones.
  delete [name]
      Delete a Codespace (push any commits first).
  test-ci [branch]
      Dispatch android-apk.yml emulator smoke tests on GitHub Actions.
  -h, --help
      Show this help message.

Environment:
  CODESPACE_REPO   Override repository (default: hershalpandya/WorksheetPlay).
EOF
}

current_branch() {
  local branch
  branch="$(git branch --show-current 2>/dev/null || true)"
  if [[ -n "$branch" ]]; then
    printf '%s\n' "$branch"
  else
    printf 'main\n'
  fi
}

list_names() {
  gh codespace list -R "$REPO" --json name -q '.[].name'
}

resolve_codespace() {
  local requested="${1:-}"
  if [[ -n "$requested" ]]; then
    printf '%s\n' "$requested"
    return 0
  fi

  local names=()
  local line
  while IFS= read -r line; do
    [[ -n "$line" ]] && names+=("$line")
  done < <(list_names)

  if [[ ${#names[@]} -eq 0 ]]; then
    echo "Error: no Codespaces found for $REPO. Create one with: scripts/codespace.sh create" >&2
    exit 1
  elif [[ ${#names[@]} -gt 1 ]]; then
    echo "Error: multiple Codespaces found for $REPO. Pass one explicitly:" >&2
    printf '  %s\n' "${names[@]}" >&2
    exit 1
  fi
  printf '%s\n' "${names[0]}"
}

cmd_create() {
  local branch=""
  local machine="$DEFAULT_MACHINE"

  while [[ $# -gt 0 ]]; do
    case "$1" in
      --machine)
        [[ $# -ge 2 ]] || { echo "Error: --machine requires a value" >&2; exit 2; }
        machine="$2"
        shift 2
        ;;
      --machine=*)
        machine="${1#--machine=}"
        shift
        ;;
      -h|--help)
        usage
        exit 0
        ;;
      -*)
        echo "Error: unknown option '$1'" >&2
        exit 2
        ;;
      *)
        if [[ -z "$branch" ]]; then
          branch="$1"
          shift
        else
          echo "Error: unexpected argument '$1'" >&2
          exit 2
        fi
        ;;
    esac
  done

  if [[ -z "$branch" ]]; then
    branch="$(current_branch)"
  fi

  local existing=()
  local line
  while IFS= read -r line; do
    [[ -n "$line" ]] && existing+=("$line")
  done < <(list_names)
  if [[ ${#existing[@]} -gt 0 ]]; then
    echo "Error: a Codespace already exists for $REPO (max 1 on GitHub Free):" >&2
    printf '  %s\n' "${existing[@]}" >&2
    echo "Reuse it with 'scripts/codespace.sh ssh' or delete it first with 'scripts/codespace.sh delete'." >&2
    exit 1
  fi

  if [[ "$machine" != "$DEFAULT_MACHINE" ]]; then
    echo "Warning: '$machine' uses more GitHub Free core-hours than '$DEFAULT_MACHINE'." >&2
  fi

  local safe_branch="${branch//\//-}"
  local display_name="worksheetplay-${safe_branch}"

  gh codespace create \
    -R "$REPO" \
    --branch "$branch" \
    --machine "$machine" \
    --idle-timeout "$DEFAULT_IDLE_TIMEOUT" \
    --retention-period "$DEFAULT_RETENTION" \
    --display-name "$display_name"
}

cmd_status() {
  gh codespace list -R "$REPO"
}

cmd_ssh() {
  local name=""
  local remote_cmd=()

  while [[ $# -gt 0 ]]; do
    case "$1" in
      --)
        shift
        remote_cmd=("$@")
        break
        ;;
      -h|--help)
        usage
        exit 0
        ;;
      *)
        if [[ -z "$name" ]]; then
          name="$1"
          shift
        else
          echo "Error: unexpected argument '$1' (use '--' before remote commands)" >&2
          exit 2
        fi
        ;;
    esac
  done

  name="$(resolve_codespace "$name")"
  if [[ ${#remote_cmd[@]} -gt 0 ]]; then
    gh codespace ssh -c "$name" -- "${remote_cmd[@]}"
  else
    gh codespace ssh -c "$name"
  fi
}

cmd_ssh_config() {
  local name
  name="$(resolve_codespace "${1:-}")"
  echo "# Append this output to ~/.ssh/config for Antigravity Remote-SSH or Claude Code SSH." >&2
  echo "# Example: scripts/codespace.sh ssh-config $name >> ~/.ssh/config" >&2
  gh codespace ssh -c "$name" --config
}

cmd_stop() {
  local target="${1:-}"
  if [[ "$target" == "--all" ]]; then
    local running=()
    local line
    while IFS= read -r line; do
      [[ -n "$line" ]] && running+=("$line")
    done < <(gh codespace list -R "$REPO" --json name,state -q '.[] | select(.state == "Available") | .name')

    if [[ ${#running[@]} -eq 0 ]]; then
      echo "No running Codespaces found for $REPO."
      return 0
    fi
    for cs in "${running[@]}"; do
      echo "Stopping $cs..."
      gh codespace stop -c "$cs"
    done
    return 0
  fi

  local name
  name="$(resolve_codespace "$target")"
  gh codespace stop -c "$name"
}

cmd_delete() {
  local name
  name="$(resolve_codespace "${1:-}")"
  echo "Reminder: push any uncommitted or unpushed work from $name before deleting." >&2
  gh codespace delete -c "$name"
}

cmd_test_ci() {
  local branch="${1:-}"
  if [[ -z "$branch" ]]; then
    branch="$(current_branch)"
  fi
  gh workflow run android-apk.yml -R "$REPO" --ref "$branch"
}

if [[ $# -eq 0 ]]; then
  usage
  exit 1
fi

command_name="$1"
shift

case "$command_name" in
  create) cmd_create "$@" ;;
  status) cmd_status "$@" ;;
  ssh) cmd_ssh "$@" ;;
  ssh-config) cmd_ssh_config "$@" ;;
  stop) cmd_stop "$@" ;;
  delete) cmd_delete "$@" ;;
  test-ci) cmd_test_ci "$@" ;;
  -h|--help) usage ;;
  *)
    echo "Error: unknown command '$command_name'" >&2
    usage >&2
    exit 2
    ;;
esac
