#!/usr/bin/env bash
# Set up WorksheetPlay tools inside a GitHub Codespace (no emulator or system image).
set -euo pipefail

repo_root="$(cd "$(dirname "$0")/.." && pwd)"
android_home="${ANDROID_HOME:-/usr/local/android-sdk}"
uv_version="0.12.17"
local_bin="$HOME/.local/bin"
tools_dir="$android_home/cmdline-tools/latest/bin"

export PATH="$local_bin:$tools_dir:$android_home/platform-tools:$PATH"

# 1. Install pinned uv matching .github/workflows/android-apk.yml.
if ! command -v uv >/dev/null 2>&1; then
  mkdir -p "$local_bin"
  curl -LsSf "https://astral.sh/uv/${uv_version}/install.sh" \
    | env UV_UNMANAGED_INSTALL="$local_bin" sh
fi

# 2. Install pinned Android command-line tools and SDK 37 (no emulator/system image).
sudo mkdir -p "$android_home"
sudo chown -R "$(id -u):$(id -g)" "$android_home"

if [[ ! -x "$tools_dir/sdkmanager" ]]; then
  tmp_dir="$(mktemp -d)"
  trap 'rm -rf "$tmp_dir"' EXIT
  archive="$tmp_dir/commandlinetools-linux-11076708_latest.zip"
  curl --fail --silent --show-error --retry 3 --location \
    --output "$archive" "https://dl.google.com/android/repository/${archive##*/}"
  printf '%s  %s\n' \
    '2d2d50857e4eb553af5a6dc3ad507a17adf43d115264b1afc116f95c92e5e258' "$archive" \
    | sha256sum --check
  unpack_dir="$tmp_dir/android-tools"
  mkdir -p "$unpack_dir"
  unzip -q "$archive" -d "$unpack_dir"
  mkdir -p "$android_home/cmdline-tools/latest"
  cp -R "$unpack_dir/cmdline-tools/." "$android_home/cmdline-tools/latest/"
  rm -rf "$tmp_dir"
  trap - EXIT
fi

# sdkmanager closes stdin once it finishes reading license responses.
(set +o pipefail; yes | "$tools_dir/sdkmanager" --sdk_root="$android_home" --licenses)
"$tools_dir/sdkmanager" --sdk_root="$android_home" --install \
  "platforms;android-37.0" "build-tools;36.0.0" "platform-tools"

# 3. Persist env vars for interactive login shells and non-interactive SSH commands.
q_android_home=$(printf '%q' "$android_home")
q_local_bin=$(printf '%q' "$local_bin")
q_tools_dir=$(printf '%q' "$tools_dir")
q_platform_tools=$(printf '%q' "$android_home/platform-tools")
tmp_profile="$(mktemp)"
tmp_env="$(mktemp)"
trap 'rm -f "$tmp_profile" "$tmp_env"' EXIT

cat >"$tmp_profile" <<EOF
export ANDROID_HOME=${q_android_home}
export ANDROID_SDK_ROOT=${q_android_home}
export UV_LINK_MODE="copy"
case ":\$PATH:" in
  *":${local_bin}:"*) ;;
  *) export PATH=${q_local_bin}:"\$PATH" ;;
esac
case ":\$PATH:" in
  *":${tools_dir}:"*) ;;
  *) export PATH=${q_tools_dir}:"\$PATH" ;;
esac
case ":\$PATH:" in
  *":${android_home}/platform-tools:"*) ;;
  *) export PATH=${q_platform_tools}:"\$PATH" ;;
esac
EOF
sudo install -m 0644 "$tmp_profile" /etc/profile.d/worksheetplay.sh

python3 - "$android_home" "$local_bin" "$tools_dir" "$tmp_env" <<'PY'
import pathlib
import sys

android_home, local_bin, tools_dir, out_path = sys.argv[1:5]
platform_tools = f"{android_home}/platform-tools"
extra_paths = [local_bin, tools_dir, platform_tools]
updates = {
    "ANDROID_HOME": android_home,
    "ANDROID_SDK_ROOT": android_home,
    "UV_LINK_MODE": "copy",
}

env_path = pathlib.Path("/etc/environment")
lines = env_path.read_text().splitlines() if env_path.exists() else []
out = []
seen = set()
path_found = False

for line in lines:
    stripped = line.strip()
    if not stripped or stripped.startswith("#") or "=" not in line:
        out.append(line)
        continue
    key, value = line.split("=", 1)
    key = key.strip()
    if key == "PATH":
        path_found = True
        unquoted = value.strip().strip('"')
        parts = [p for p in unquoted.split(":") if p]
        for entry in reversed(extra_paths):
            if entry not in parts:
                parts.insert(0, entry)
        out.append(f'PATH="{":".join(parts)}"')
    elif key in updates:
        seen.add(key)
        out.append(f'{key}="{updates[key]}"')
    else:
        out.append(line)

if not path_found:
    default_parts = extra_paths + [
        "/usr/local/sbin",
        "/usr/local/bin",
        "/usr/sbin",
        "/usr/bin",
        "/sbin",
        "/bin",
    ]
    out.append(f'PATH="{":".join(default_parts)}"')

for key, value in updates.items():
    if key not in seen:
        out.append(f'{key}="{value}"')

pathlib.Path(out_path).write_text("\n".join(out) + "\n")
PY
sudo install -m 0644 "$tmp_env" /etc/environment
rm -f "$tmp_profile" "$tmp_env"
trap - EXIT

# 4. Install locked Python 3.14 tools and Node dev dependencies (Husky/Prettier).
cd "$repo_root"
uv sync --locked
npm ci

# 5. Download the recordings, which are not in git.
uv run --locked python scripts/audio_bundles.py pull
