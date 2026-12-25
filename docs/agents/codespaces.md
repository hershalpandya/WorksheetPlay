# Developing WorksheetPlay on GitHub Codespaces

Agent instructions for running WorksheetPlay development on GitHub Codespaces
from macOS (Antigravity / Claude Code) via SSH (`gh codespace ssh`), with no VS
Code and strictly within GitHub Free's **\$0** allowance.

The devcontainer lives in
[`.devcontainer/`](../../.devcontainer/devcontainer.json) and installs Ubuntu
24.04, `sshd`, JDK 17 (Temurin), Node.js 22, `gh`, `uv` 0.12.17 (`uv sync --locked`), `npm ci`, and Android SDK 37 (`platforms;android-37.0`,
`build-tools;36.0.0`, `platform-tools`) with **no emulator or system image**.

## Operating rules (\$0 GitHub Free tier)

- Spend **\$0**: GitHub Free includes **120 core-hours/month** (60 hrs on
  `basicLinux32gb` 2-core, 30 hrs on `standardLinux32gb` 4-core) and **15
  GB-month** of storage.
- Always use the default **`basicLinux32gb`** machine unless the user explicitly
  asks for `standardLinux32gb`.
- Keep **at most one** Codespace at a time. Run `scripts/codespace.sh status`
  before creating a new one and reuse an existing Codespace when possible.
- Run all `scripts/codespace.sh` and `gh` commands **outside the macOS
  sandbox** (they require network and macOS keyring access).
- Never install or boot an Android emulator inside a Codespace.

## Agent lifecycle procedure

1. **Check or create a Codespace:**
   - Run `scripts/codespace.sh status`.
   - If one already exists for your task, reuse it (or check out your branch
     inside it).
   - If none exists, make sure `.devcontainer/` is pushed to `<branch>` on
     GitHub, then run:

     ```bash
     scripts/codespace.sh create <branch>
     ```

     `create` defaults to `--machine basicLinux32gb`, `--idle-timeout 15m`, and
     `--retention-period 3d`.

2. **Run commands remotely via SSH:**
   - Use non-interactive SSH through the helper:

     ```bash
     scripts/codespace.sh ssh [name] -- <command>
     ```

   - `setup.sh` writes `ANDROID_HOME`, `ANDROID_SDK_ROOT`, `UV_LINK_MODE=copy`,
     and tool paths to `/etc/environment` and `/etc/profile.d/worksheetplay.sh`,
     so `uv`, `adb`, and the Android SDK are on `PATH` for non-interactive SSH
     commands without sourcing `~/.bashrc`.

3. **SSH config (only when requested):**
   - Only run `scripts/codespace.sh ssh-config >> ~/.ssh/config` if the user
     asks for an interactive Remote-SSH host alias.
   - Remove stale `Host cs.*` blocks from `~/.ssh/config` after deleting a
     Codespace.

4. **Stop and clean up:**
   - Before ending a session: push all commits from the Codespace, then run:

     ```bash
     scripts/codespace.sh stop
     ```

   - Once the pull request has merged or the work is dropped: confirm commits
     are pushed, then run:

     ```bash
     scripts/codespace.sh delete
     ```

   - Use `scripts/codespace.sh stop --all` if multiple running Codespaces are
     ever found.

## Testing split (what to run where)

- **Inside the Codespace:**
  - Recordings, which the setup script fetches and a later change to `audio-bundles.json` needs
    again: `python3 scripts/audio_bundles.py pull`
  - Gate 1 deterministic checks:
    `npm run lint:python && npm run typecheck && npm run lint:java && npm test`
  - Android lint: `./gradlew :app:lintDebug :app:lintRelease`
  - Roborazzi JVM screenshot tests: `uv run --locked python scripts/screenshots.py verify`
  - APK builds: `./gradlew :app:assemblePetitsPasDebug`
- **On GitHub Actions (emulator):**
  - Dispatch emulator smoke tests before merge:

    ```bash
    scripts/codespace.sh test-ci <branch>
    # Equivalent to: gh workflow run android-apk.yml --ref <branch>
    ```

## Gemini credentials in Codespaces

Before running `scripts/read_aloud.py` or `scripts/game_art.py` inside a
Codespace, check whether a key is injected without printing its value:

```bash
scripts/codespace.sh ssh -- 'test -n "${GEMINI_FREE_API_KEY:-}${GEMINI_API_KEY:-}"'
```

If this exits non-zero, stop and ask the user to add `GEMINI_FREE_API_KEY`
(tried first) and/or `GEMINI_API_KEY` at
[GitHub Codespaces secrets](https://github.com/settings/codespaces) scoped to
`hershalpandya/WorksheetPlay`, then restart the Codespace. See
[`scripts/gemini_credentials.py`](../../scripts/gemini_credentials.py) for Linux
credential resolution.

## Human-only prerequisites

Stop and ask the user if you are blocked on any of these:

- `gh` is missing the `codespace` scope (user runs
  `gh auth refresh -h github.com -s codespace`).
- GitHub's Codespaces spending limit needs to be kept at **\$0** in billing
  settings.
- Creating or rotating `GEMINI_FREE_API_KEY` / `GEMINI_API_KEY` in GitHub
  Codespaces secrets.
