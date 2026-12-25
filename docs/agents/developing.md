# Developing Petits Pas as an agent

Gotchas the README and config don't state. For toolchain versions, quality gates and the `coverage` build, read the [README](../../README.md) and [quality practices](../quality-practices.md).

## Saved places across releases

Before a shipped game revision is replaced, retain its exact definition in that app's
`assets/game-archives/` as `game-id@revision.json` and add it to `index.json`. Archived games
are used only to finish a child's saved place; they do not appear in the catalogue. Keep their
explicitly referenced audio and art available in future releases, and record their shipped SHA-256
hashes in `media-sha256.json`. Release staging checks both source and packaged media against those
hashes. Removing an archived definition
can discard a child's saved place, including when a family skips intermediate updates. The one exception: when a game is
rewritten because its text matches a third-party source, its archived revisions are removed and the
replaced revision is not archived ([content provenance](../content-provenance.md#later-rewrites)).

## Branches and commits

- Cut branches from `origin/main` after `git fetch`. Local `main` is often checked out in another worktree and stale.
- Recordings are not in git. In a new worktree, and after `audio-bundles.json` changes, run `python3 scripts/audio_bundles.py pull` (outside the Claude Code sandbox) before building, testing or committing audio. Worktrees share the downloads in `~/.cache/appforkids/recordings`. See [where the recordings live](../read-aloud.md#where-the-recordings-live).
- Commit through the pre-commit hook, never `--no-verify`. If the hook can't run, fix the environment or ask the user.
- When every staged path is recognized prose (`README.md`, `SECURITY.md`, `AGENTS.md`, or a Markdown, HTML or CSS page under `docs/`), `scripts/prose-only.sh` stops the hook after formatting, and pull requests skip the Python quality job, multi-flavor Android lint, and the JVM screenshot tests. Other staged paths run only the matching fast checks via `scripts/pre-commit.sh`: Python lint, strict types, and `npm run test:fast` (one shuffled seed, skipping whole-corpus MP3/diagram re-audits) for Python and release metadata; staged-file Java formatting and single-flavor Debug lint for Java, resources, or Gradle config; targeted audio, art, or diagram checks when those assets change; and Prettier only for skill-only changes. Full Gate 1 (`npm test` with two seeds and 70% coverage, full Java formatting, and multi-flavor `:app:lintDebug :app:lintRelease`) still runs before opening a PR and in CI; a PR with only games, media, catalogue entries and prose leaves it to CI. Both Android emulator jobs run on every push to `main`, nightly and on manual runs of **Android APK smoke test**. To validate emulator-affecting work before merge, run `gh workflow run android-apk.yml --ref <branch>`. The installed-app 70% line-coverage threshold runs in the `app-coverage` job. Keep prose and app changes in separate commits only when that matches how they should be reviewed, not to dodge checks.
- On the maintainer's Mac, the JDK 17 and SDK sit outside the shell profile:

  ```bash
  export JAVA_HOME="$HOME/.local/jdk/jdk-17.0.21.1+2/Contents/Home" ANDROID_HOME=/usr/local/share/android-commandlinetools ANDROID_SDK_ROOT=/usr/local/share/android-commandlinetools
  export PATH="$JAVA_HOME/bin:$ANDROID_HOME/platform-tools:$PATH"
  ```

  Pass `npm_config_cache="$TMPDIR/npm-cache"` to `npm ci` and the commit, because the global npm cache has root-owned files.

- The Mac's `python3` has none of the quality tools. Run `uv sync` once per worktree, then commit as usual: the hook runs them through `uv run --locked` with the locked Python 3.14. Run uv outside the Claude Code sandbox, the commit included: it downloads Python and packages on first use, and even `uv run` needs `~/.cache/uv`.

- In the Claude Code sandbox, `gh` fails TLS verification, and Gradle needs the network and the SDK outside the worktree. Run both outside the sandbox.
- Apply the matching release-notes category label from `.github/release.yml` (`enhancement`, `bug`, `accessibility`, `documentation`, `dependencies`, `github_actions`, `python:uv`, or `ignore-for-release`) when opening a PR, and leave `v*` release tags to the maintainer unless explicitly asked ([release policy](../release-policy.md)).
- A PR closes an issue (`Closes #n`) only when every acceptance item is done, physical checks included. Otherwise write `Part of #n` and comment on the issue with what remains.

## Layout changes

- Check a layout change with the [screenshot tests](../quality-practices.md#screenshot-tests). Look at the pictures `verify` names in `app/build/outputs/screenshots/` (shrink them with `sips -Z 1000`). After an intended change, run `uv run --locked python scripts/screenshots.py record` and commit the new fingerprints in the same pull request.
- Iterate on the computer, then on the emulator. The `testing` skill lists what only the tablet can show, such as the Samsung keyboard, real touch and the cover sleep ([ADR 0003](../adr/0003-jvm-screenshot-tests.md#limits)), and when a tablet session is needed.
- The first run downloads Robolectric's SDK 35 and SDK 31 jars (about 200 MB each) into `~/.m2`. After that the whole suite takes under a minute.
- `sips` and Gradle can't write their temporary files inside the Claude Code sandbox, so run both outside it.

## Issues

Put each decision only the family can make as a numbered question in the issue: options, a recommendation, and the default if nobody replies. Everything an agent can run, including tablet checks, it runs itself. Then label the issue `ready-for-human` if a blocking question remains, or `ready-for-agent`.

## Agent gotchas

- `$TMPDIR` differs inside and outside the Claude Code sandbox. Write anything a later command
  needs, such as a review folder, under the session's scratchpad or the private folder instead.
- A default `coverage` APK includes the bundled game catalogue. To add privately approved games or
  newer approved revisions, pass
  `-PappforkidsReleaseSelection="$HOME/AppForKids-private/coverage-selection.json"` and list their
  `id@revision` selectors in that file.
- Signing a family APK needs the key password, which only the parent types. Write the
  `build_signed` call from the [parent handoff](../parent-handoff.md#build-the-family-apk) into a
  script and start it with the Terminal panel's `run_in_terminal`; the parent types the password
  there. The key's password is in Keychain Access under **AppForKids family APK signing**. Keep
  each signed APK in `~/AppForKids-private/apks/` and use the installed one as `--previous-apk`.

## GitHub Codespaces

For developing remotely from macOS with Antigravity or Claude Code over SSH
(strictly within GitHub Free's \$0 tier, with emulator runs dispatched to CI),
see [codespaces](codespaces.md).

## Gemini calls

Before any Gemini call, follow the `gemini-calls` skill: it finds each model's limits and price,
and sets `--rpm`.

## The family tablet

The family's Samsung Galaxy Tab A7 (SM-T500, Android 12, landscape 2000×1200 at 240 dpi) is attached by USB with USB debugging on. Use it only when the `testing` skill calls for a tablet check.

- Set the tablet's media volume to 0 and verify it before every test, with `scripts/test-devices.sh tablet-mute`. If a check needs audible playback, ask the parent before turning up the volume. Restore the original volume after the session.
- `be.hershalpandya.appforkids` on it is the family-signed release and holds the children's real profiles. Leave it exactly as it is. Test with the `coverage` build (`be.hershalpandya.appforkids.coverage`), which installs alongside it, and use synthetic names.
- `scripts/smoke_test.py` runs on the tablet with `APPFORKIDS_PACKAGE=be.hershalpandya.appforkids.coverage` and airplane mode on (`adb shell cmd connectivity airplane-mode enable`). `review_regression.py` and `installed_suites.py` need `adb root`, so they run only on emulators and in CI.
- The Samsung keyboard is in **floating** mode and sits over the middle of the screen. Its mode buttons are disabled in number fields; switch modes from a text field's toolbar ("Fixed keyboard" / "Floating keyboard"), and only with the user's permission.
- The tablet sleeps when its magnetic cover closes (`dumpsys power` shows `mLastSleepReason=cover_close`), whatever the stay-awake setting. It also reports USB charging as AC power. If screens go blank mid-test, ask for the cover to be opened.
- `adb shell input text` types ASCII only, so use names like `Zoe`.
- Read screens with `uiautomator dump` (add `--windows` to include the keyboard). Shrink screenshots before viewing them: `sips -Z 1000`.
- Leave the tablet awake while charging (`svc power stayon true`), so it doesn't lock between test runs. If it is locked, ask the parent to unlock it; never draw the pattern yourself.
- Restore everything else you changed before finishing: airplane mode, `screen_off_timeout` (120000), `font_scale` (1.0), the backup transport (`com.google.android.gms/.backup.BackupTransportService`) and keyboard mode. Then uninstall the coverage build. Dark mode and Eye comfort shield are the family's own settings.
