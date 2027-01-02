# Practical quality checks for AppForKids

Research for Android Gradle plugin 9.5.3, Gradle 9.9.2, JaCoCo 0.8.16 and Java 17; 2026-11-28. Recommendations are engineering judgment, not claims that upstream mandates every setting. Existing CI already runs release lint, release unit tests, builds and offline emulator smoke tests; preserve those behavioral checks.

## Recommended gates

- **Android lint:** run both `./gradlew :app:lintDebug :app:lintRelease`, and `:app:lintPetitsPasRelease -PappforkidsPlayApp=petits-pas` for the Google Play version, so variant-specific code and resources are covered. Set `android { lint { abortOnError true; warningsAsErrors true } }` after resolving findings; keep default checks rather than replacing them with `checkOnly`. If an immediate cleanup is impractical, a reviewed, checked-in baseline can gate new findings, with a plan to reduce it. Release lint may require the existing generated release catalogue, so use the existing CI setup. [Android lint](https://developer.android.com/studio/write/lint.html), [Lint DSL](https://developer.android.com/reference/tools/gradle-api/9.5/com/android/build/api/dsl/Lint).
- **Java:** explicitly set `compileOptions { sourceCompatibility JavaVersion.VERSION_17; targetCompatibility JavaVersion.VERSION_17 }`; retain the Java 17 runner. The source setting controls language features, while Android API availability still depends on compile SDK and desugaring. Consider `tasks.withType(JavaCompile).configureEach { options.compilerArgs += ['-Xlint:all', '-Werror'] }` after inspecting generated/third-party warnings and fixing actionable issues: it is stricter, but toolchain upgrades can produce new warnings. [Android Java versions](https://developer.android.com/build/jdks), [JDK 17 javac](https://docs.oracle.com/en/java/javase/17/docs/specs/man/javac.html). Write a final class instead of a `record` in the app's own code: D8 gives records a stand-in parent for older Android versions, but run again on the finished bundle it renames that to `java.lang.Record`, which exists only from Android 14. Google Play probably does this after upload: build 988 crashed at launch that way. `scripts/play_packs.py check` refuses a bundle with a record, also from a library.
- **Python:** pin `ruff==0.16.8` in the `dev` dependency group of `pyproject.toml`, locked with hashes in `uv.lock`, and pin the Python minor version in `.python-version` to the project-supported minimum so the hook and CI use the same interpreter. Use explicit `target-version` matching that minimum and explicit `lint.select = ["E4", "E7", "E9", "F", "I", "B"]` in `pyproject.toml`; run `python -m ruff check scripts tests`, `python -m ruff format --check scripts tests`, and `python -m unittest discover -s tests`. Apply and review Ruff formatting and fixes once before enforcing. Ruff 0.16 expanded defaults, so explicit rules avoid silently changing scope upon upgrade. Formatting is a project choice; PEP 8 specifically values consistency and permits pragmatic exceptions. [Ruff configuration](https://docs.astral.sh/ruff/configuration/), [Ruff releases](https://github.com/astral-sh/ruff/releases/tag/0.16.8), [PEP 8](https://peps.python.org/pep-0008/), [unittest discovery](https://docs.python.org/3/library/unittest.html#test-discovery).
- **CI:** keep `permissions: contents: read`, timeout, failing artifact upload and separate emulator coverage. Pin each action, including first-party actions, to an independently verified full commit SHA with an update comment; avoid interpolating untrusted event data into shell code. Keep `pull_request` for PR execution and keep secrets and privileged `pull_request_target` away from untrusted checkout. [GitHub secure use](https://docs.github.com/en/actions/reference/security/secure-use), [workflow permissions](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax#permissions).
- **Gradle wrapper:** retain the pinned distribution and `distributionSha256Sum` already present; validate the wrapper JAR in CI using the Gradle wrapper-validation action pinned to a verified full SHA. Distribution verification and wrapper JAR validation address different artifacts. [Gradle wrapper](https://docs.gradle.org/9.9.2/userguide/gradle_wrapper.html), [Gradle GitHub Actions](https://docs.gradle.org/current/userguide/github-actions.html).

## Tradeoffs, not automatic gates

- **Typing:** the scripts are mostly unannotated and consume dynamic JSON. Mypy normally skips unannotated function bodies; `check_untyped_defs` checks bodies but arguments remain `Any`, so a green run is not comprehensive type safety. Adopt gradually, starting with stable release interfaces and explicit JSON validation, then enforce `disallow_untyped_defs` per completed module. Pin a chosen mypy version when actually adopting it; do not add a nominal `--strict` gate without making annotations meaningful. [Mypy existing code](https://mypy.readthedocs.io/en/stable/existing_code.html), [dynamic typing](https://mypy.readthedocs.io/en/stable/dynamic_typing.html).
- **Gradle warnings:** run `./gradlew --warning-mode all ...` to inspect deprecations; use `--warning-mode fail` as a gate only once AGP and project warnings are understood, since dependency/plugin warnings can block upgrades. `validatePlugins` validates authored Gradle plugin task classes and is not a general Android application validation task. Configuration-cache checks are optional and require compatibility verification; they do not substitute for lint and tests. [Gradle 9.9.2 CLI](https://docs.gradle.org/9.9.2/userguide/command_line_interface.html), [plugin validation](https://docs.gradle.org/current/userguide/validation_problems.html).
- **Dependency verification:** checksum/signature verification is useful supply-chain hardening but needs review of trusted artifacts and ongoing updates; bootstrapping checksums from the currently resolved graph alone does not establish authenticity. [Gradle dependency verification](https://docs.gradle.org/9.9.2/userguide/dependency_verification.html).

## Applied in this repository

- CI and the pre-commit hook run Ruff and strict mypy for the Python scripts and tests, with Python 3.14 as the minimum supported interpreter, pinned in `.python-version` and matched by the ruff and mypy targets. Dynamic JSON values are validated at the release-tool boundary.
- The Python scripts have a 70% line-coverage threshold. Their tests run in two reproducible shuffled orders, and coverage follows subprocesses. Only the drivers that need an installed APK on a device or emulator are left out of the denominator, listed in `pyproject.toml`. [Coverage.py subprocess measurement](https://coverage.readthedocs.io/en/latest/subprocess.html) · [Coverage thresholds](https://coverage.readthedocs.io/en/latest/commands/cmd_reporting.html)
- Java source formatting uses pinned [Google Java Format 1.28.0](https://github.com/google/google-java-format/tree/v1.28.0), with a verified release-asset checksum. Android lint checks debug and release, treats new warnings as errors, and tracks existing findings in `app/lint-baseline.xml`; version-update notices remain informational.
- Coverage and shuffled-order tests use real code and installed-app interactions; do not add mocks or fakes, apart from the exceptions here. In Android tests they stand in for what the JVM cannot run ([ADR 0013](adr/0013-screen-tests-behind-a-fake-host.md)): `FakeScreenHost` for `MainActivity` in the tests of a single screen class, `FakePackStore` for Google Play, `FakeGameAudio` for the state of a download in the screen, flow and screenshot tests, and `FoleyPlayer.Backend` (`FakeBackend`) for `SoundPool` in unit tests. `scripts/play_sounds_suite.py` checks real downloads, replay, removal and deletion on an emulator with Google's own library.
- In Python tests a small stand-in may replace a call to something outside the repository, a long build, or a clock or wait: for example `FakeRelease` for the GitHub release in `tests/test_audio_bundles.py`, and `Gradle` for the Gradle run in `tests/test_screenshots.py`. It replaces only that call; the script's own code runs for real.
- Android line coverage is measured on the installed app, not with JVM unit tests: most app code is the activity UI, and `SharedPreferences`, assets and views would otherwise need test doubles. The `coverage` build type (`initWith release`, so release assets and `BuildConfig.PREVIEW == false`; AGP 9 makes it debuggable, which is why preview behaviour is not tied to `BuildConfig.DEBUG`) is the test build type, which is the build type the Android Gradle plugin instruments with JaCoCo offline instrumentation. [AGP test coverage](https://developer.android.com/reference/tools/gradle-api/9.5/com/android/build/api/dsl/BuildType) · [JaCoCo offline instrumentation](https://www.jacoco.org/jacoco/trunk/doc/offline.html)
- JaCoCo keeps execution data in memory and Android stops processes without a JVM shutdown, so `jacoco-agent.properties` disables the automatic dump. A coverage-only `CoverageDumpReceiver` writes the data on request, and `scripts/app_coverage.py` saves it before every force-stop or data clear in the test scripts. The denominator is every class in `be.hershalpandya.appforkids` except generated `BuildConfig`/`R` classes and the receiver itself; preview-only (`BuildConfig.PREVIEW`) branches count as uncovered.
- Installed-app suites (review regressions and the starter smoke test) each start from cleared data and run in an order shuffled by `scripts/installed_suites.py`. CI seeds it with the run number and logs the order, so a failure caused by the order can be replayed. The signed-release job checks worksheet preview and release isolation, then plays one game in the signed starter to create the saved progress required by the in-place update check. Both emulator jobs log elapsed suite times. A third, `play-launch`, starts the Google Play version on Android 12 at a phone's size with animations on (`scripts/play_launch_test.py`).

## Recordings

The MP3s are not in git. `scripts/audio_bundles.py` keeps them in the `recordings` release and a
lock file in git names each bundle's SHA-256
([where the recordings live](read-aloud.md#where-the-recordings-live)). A build fails when a clip of
the manifest is missing or differs, and names the `pull` command. The commit hook and CI's `pull`
also fail when the lock does not list the clips, so a forgotten `push` cannot merge. CI caches the
bundles and watches the release's limit of 1,000 files.

## Screenshot tests

JVM screenshot tests check every screen's layout before an emulator or the tablet sees it. See [ADR 0003](adr/0003-jvm-screenshot-tests.md) for the tool, what it covers and what only a device can show. Other shipped apps and the test app `proef-app` run only `ShippedAppSmokeTest` (generated profile, app name, bundled catalogue, first screen) and, in Debug, `GameFormsLayoutTest` (every form of every bundled game at the tablet size).

The pictures are not in git ([ADR 0017](adr/0017-keep-goldens-and-recordings-out-of-git.md)), and CI and the commit hook fail on one that is, as on a tracked MP3 (`scripts/tracked_media.py`). A new game adds no picture and no fingerprint. The tests draw them into `app/build/outputs/screenshots/`, named `<state>-<device>.png`, and `app/src/test/screenshot-fingerprints.txt` holds one SHA-256 of each picture's decoded pixels. For example, `catalogue-end-tablet-200` is the end of the catalogue at the tablet size with 200% text. `tablet-largest` is the tablet at its largest display size with 200% text.

```bash
# Draw every screen and compare it with its fingerprint (CI runs this).
uv run --locked python scripts/screenshots.py verify

# After an intentional UI change: draw every screen and rewrite the fingerprints.
uv run --locked python scripts/screenshots.py record

# Before, after and difference of two folders of pictures, as one HTML page.
uv run --locked python scripts/screenshots.py report --before <folder> --after <folder> --output <file.html>
```

The script sets `APPFORKIDS_TEST_STARTERS=1`, empties the folder, then runs `./gradlew :app:renderScreenshots`. To see a change locally, copy `app/build/outputs/screenshots/` elsewhere before making it and pass both folders to `report`.

- `verify` names every changed, missing and extra screenshot. No pixel may differ: there is no colour tolerance.
- A failing test lists its layout and accessibility faults in words, for example `Button « Jouer » cuts off its text: needs 98 px of height, has 96` or `EditText is a 519×45 dp touch target, under 48 dp`. `verify` and `record` then fail too, and `record` leaves the file as it was, so recording can't hide a fault.
- A pull request that changes the UI on purpose commits the new fingerprints. `record` also drops the lines of renamed and deleted states. When two branches change the same screen, the file conflicts: update from `main`, then record again.
- On a pull request, CI comments with a link to a page showing before, after and difference for each screen the branch changes, whether or not `verify` passed. Reviewers open it and check that every change was intended. Forks and Dependabot get no comment: the job summary lists the screens and the run's artifacts hold the page.
- "Before" is the commit the branch started from. CI takes its pictures from the `screenshots-<commit>` artifact that each push to `main` saves for 90 days, or draws that commit again, after downloading its recordings.
- These tests add to the device checks and don't replace them. The emulator jobs stay, and the `testing` skill says when a change also needs the tablet.

## Game layout check

`GameFormsLayoutTest` plays every form of every question on the JVM, at the family tablet's size,
with a 🔊 beside every text and the hint of a wrong answer showing. Once a question is recorded,
choices left silent on purpose are checked without a 🔊, side by side in narrow tiles, so run it again
on the recorded game. It lists every prompt, choice or
hint that does not fit, by game, question, form and state (`heure-4-et-demie 3 b wrong: …`). An
emulator round shows one form of each question, so only this check sees them all.

```bash
# Drafts, before recording: pictures bundled, clips not needed. Absolute paths, comma-separated.
./gradlew :app:testPetitsPasDebugUnitTest --tests '*GameFormsLayoutTest' \
  -PappforkidsLayoutGames=/path/one.json,/path/two.json

# The bundled catalogue of an app, as CI runs it. Leave APPFORKIDS_TEST_STARTERS unset: with it,
# the app holds only the two starter games.
./gradlew :app:testPetitsPasDebugUnitTest --tests '*GameFormsLayoutTest'
```

- The report in `app/build/reports/game-forms/` also lists every text that wraps and where. Add
  `-PappforkidsLayoutShots=/folder` for a picture of each fault.
- `app/src/test/resources/known-layout-faults.txt` holds faults of games shipped before this check.
  It only shrinks: fix a new fault in the game, and remove a line once its fault is gone.
- It checks the tablet at normal text size. Large text and matching or sorting boards that scroll
  still need a look on the emulator.

## Game player

`scripts/play_games.py` plays bundled games or definition files on the muted, offline emulator and
checks each screen, the points and the clip that every 🔊 starts. Run it inside the emulator lock,
on an installed build that holds the games:

```bash
# A whole game: a wrong try on every question, every 🔊, the story, the end and a replay.
scripts/test-devices.sh locked -- python3 scripts/play_games.py --app petits-pas \
  --evidence "$evidence" heure-4-et-demie

# After a late fix: only the changed questions in full, the others answered straight through.
scripts/test-devices.sh locked -- python3 scripts/play_games.py --app petits-pas \
  --evidence "$evidence" --forms 3b,7a heure-4-et-demie
```

Use `--build preview` for the preview app. `--forms` starts new rounds until each named form was
shown; matching and sorting games take the set letter alone (`--forms b`). It writes screenshots and
`result.json`, and exits 1 when anything is wrong, so look at the screenshots too: it reads texts,
not pictures. Only when the forms of a question show the same words does it compare the picture on the
screen with theirs (`scripts/picture_match.py`), to know which form it is playing.
It also checks that the message after a choice is read by itself, so leave « Lecture audio
automatique » on, as it starts.
For P3 and later games it turns off the 15-second 🔊 wait in the parents’ area, since the app’s own
tests cover it. Add `--speaker-wait` when the wait itself is what you are testing: it then also checks
that the message’s 🔊 does not wait.

Choices and tiles that are silent on purpose, and a title without a recording, are listed under
`texts_without_clip`: compare that list with the one in the PR.

### On GitHub Actions

A manual run of **CI** that names games only plays them, one machine per Petits Pas game in
parallel, with the branch's version of the games and the player
([play-games.yml](../.github/workflows/play-games.yml)). The other jobs, publishing included, skip it.

```bash
gh workflow run android-apk.yml --ref <branch> -f games="heure-4-et-demie heure-5-et-quart-moins-le-quart"
# A replay takes one game: add -f questions=3,7 or -f forms=3b,7a.
gh run watch <run-id> --exit-status
gh run download <run-id> --pattern 'play-*' --dir "$evidence"
```

Each game's artifact, kept for 7 days, holds `play.log` (the result, `timings:` and wall time),
`play/result.json` and the screenshots, shrunk to 1000 px. Only bundled games can be named.

## Verification by change

Check a new or changed game with the [pre-publication checklist](pre-publication-checklist.md) before preview and publication.

The commit hook runs staged formatting first. Changes confined to recognized prose (`README.md`, `SECURITY.md`, `AGENTS.md`, and Markdown/HTML/CSS under `docs/`) can then finish locally; other commits run only the fast checks scoped to staged files via `scripts/pre-commit.sh` (`npm run test:fast`, staged Java formatting, single-flavor Debug lint, or targeted asset checks). The pull request gate runs change-scope, quality (including two-seed `npm test` with 70% coverage), Grype, SkillSpector, multi-flavor Android lint (`:app:lintDebug :app:lintRelease`), and JVM screenshots, with quality, Android lint, and screenshots skipped for prose-only pull requests. SkillSpector scans each agent skill statically with `scripts/scan-skills.sh` and fails a skill scored above 50 (DO NOT INSTALL), or with any new finding when it has a baseline; findings reviewed as intended sit in that skill's baseline under `.github/skillspector/`, with the reason. A baseline line `# allow-incomplete: <why>` also accepts files the scanner can only partly parse. A new commit cancels the older run for the same pull request. Every push to `main`, the nightly schedule and manual dispatch without `games` run the screenshot and emulator jobs, including the 70% installed-app line-coverage gate. Each of these runs has its own concurrency group so it can finish independently. See the [compatibility research and device-check triggers](android-compatibility-research.md). Agents test each change with the `testing` skill.
