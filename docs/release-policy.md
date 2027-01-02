# Release Policy

WorksheetPlay publishes family-signed APKs for every built app in `config/apps.json`, except `testOnly` ones, via the
`publish` job in [`.github/workflows/android-apk.yml`](../.github/workflows/android-apk.yml) and
[`scripts/publish_apks.py`](../scripts/publish_apks.py). See
[ADR 0010](adr/0010-publish-signed-apks.md) for the signing decision.

## Tagging & Versioning

- **Tag format:** Versioned releases use strict Semantic Versioning tags `vMAJOR.MINOR.PATCH`
  (for example `v1.0.0`) with no leading zeroes, pre-release suffixes, or build metadata.
  - **MAJOR**: incompatible data or profile changes, or major milestone releases.
  - **MINOR**: new games, grade coverage, or user-facing features.
  - **PATCH**: bug fixes, audio/art corrections, or maintenance updates.
- **Historical tags:** `v1` and `v2` are kept as historical records and remain untouched.
- **Ref enforcement:** `scripts/publish_apks.py check-ref` rejects any tag that does not match
  `vMAJOR.MINOR.PATCH` or whose commit is not reachable on `main`, before the signing key is used.
- **Android `versionName`:**
  - Tagged `vMAJOR.MINOR.PATCH` builds set `versionName` to `MAJOR.MINOR.PATCH` (without `v`).
  - Rolling `main` builds set `versionName` to `main-<shortsha>` (7 lowercase hex characters).
  - Local `scripts/release.py build` and Gradle builds without `-PappforkidsVersionName` default
    to `<versionCode>.0`.
- **Android `versionCode`:** Monotonically increasing integer (`GITHUB_RUN_NUMBER + 100` in CI).
  Android prevents downgrading to an APK with a lower `versionCode`.

## Release Channels

| Channel               | Git ref                                    | GitHub Release status                           | Retention                                                                             |
| --------------------- | ------------------------------------------ | ----------------------------------------------- | ------------------------------------------------------------------------------------- |
| **Versioned release** | `refs/tags/vMAJOR.MINOR.PATCH` (on `main`) | **Latest** (`--prerelease=false --latest`)      | Kept permanently                                                                      |
| **Rolling build**     | `refs/heads/main` (tag `latest`)           | **Pre-release** (`--prerelease --latest=false`) | Replaced on every passing push to `main`                                              |
| **Recordings**        | none (tag `recordings`)                    | **Pre-release**                                 | Files are only added ([ADR 0017](adr/0017-keep-goldens-and-recordings-out-of-git.md)) |

## Google Play Version

Every run that publishes, for `main` or a `v*` tag, also builds an app bundle with the same version code, for
apps that have an `app/src/<flavor>/play-packs.json`. It is signed with the Google Play upload key, and Google
signs what families install. Until `bash scripts/setup-upload-key.sh` has created that key and
`config/upload-certificate.sha256` is on `main`, no signed bundle is built. The bundle is kept for 30 days as the run's
`google-play-bundle` artifact, not on the release page: the maintainer uploads it in Play Console ([ADR 0016](adr/0016-deliver-audio-with-play-asset-packs.md)).

The Google Play version downloads a game's sound when the game is first opened
([read-aloud](read-aloud.md#where-the-app-finds-a-recording)). Before the first upload, publish the
privacy policy that describes this ([child selection and privacy](child-selection-privacy.md#the-google-play-version)).

- **Asset packs:** `scripts/play_packs.py` gives each game in the catalogue its own on-demand pack.
  The base app keeps the shared sounds, every title and the built-in games. An archived revision's
  clips are in its game's pack.
- **Built-in games:** `play-packs.json` names exactly one for each school year with games. The build
  stops when a year has none.
- **Limit:** Google Play allows 100 packs. The build warns at 90 and stops above 100. Near the limit,
  group 2 to 5 games of one series, which needs a change to `play_packs.py`.
- **Checks:** every pull request builds the bundle and runs `play_packs.py check`: each approved clip
  is there once, in the right place, and no class is a Java record.
- **Several apps:** the Android plugin gives asset packs to the whole project, not to one flavor.
  `-PappforkidsPlayApp=<app>` therefore builds only that app, so no app carries another's recordings.
  It refuses to build an APK, whose games would have no sound.

- **Google's library:** `com.google.android.play:asset-delivery` and the permissions it adds are only
  in this version, through `app/src/play`. An APK has `app/src/apk` instead.
- **Permissions:** CI compares both versions with `config/permissions.json`
  (`scripts/app_permissions.py`). A change there also changes the privacy text.

To build one locally: `./gradlew :app:bundlePetitsPasCoverage -PappforkidsPlayApp=petits-pas`. To try
it, see [the testing skill](../.agents/skills/testing/SKILL.md#downloaded-sounds).

## Release Notes

Release notes are configured in [`.github/release.yml`](../.github/release.yml) and assembled by
`scripts/publish_apks.py`:

1. **Header & install warning:** Release ref/tag, `versionName`, Android `versionCode`, short
   commit SHA (plus UTC build date on rolling builds), and a reminder to install over the existing
   app so children's profiles are kept.
2. **Highlights (optional, tagged releases only):** Included from the annotated git tag message
   when an annotated tag (`git tag -a ...`) is pushed.
3. **What's Changed:** Auto-generated via GitHub's Release Notes API comparing against the previous
   published versioned `v*` release (ignoring `latest`, drafts, and pre-releases; preferring the
   newest SemVer tag and falling back to the highest legacy `vN` tag such as `v2`).
4. **Bundled games:** Collapsible `<details>` table per published app listing grade, game title, game
   ID, and revision from each app's `catalogue.json`.

If a tagged release already exists with non-empty custom release notes (for example a pre-written
draft), `publish_apks.py` uploads the APKs and publishes the release without overwriting the
custom body or title.

## Maintainer Release Checklist

Agents never push `v*` release tags unless explicitly instructed. To cut a versioned release:

When audio changed since the last release, first check every clip with `read_aloud.py audit`
([read-aloud](read-aloud.md)) and re-record what fails.

1. Ensure `main` is up to date and the latest **CI** run on `main` is green:
   ```bash
   git fetch origin
   git checkout main && git pull --ff-only
   ```
2. Choose the next `vMAJOR.MINOR.PATCH` version and create an annotated tag on `main`:
   ```bash
   git tag -a v1.0.0 main -m "Summary of key highlights for this release."
   ```
3. Push the tag to trigger CI signing and release publication:
   ```bash
   git push origin v1.0.0
   ```
4. Wait for the **Publish signed APKs** job in **CI** to finish and verify the GitHub
   Release page (`Latest` badge, APKs attached, and generated notes).

## Upgrade Caveats

- Published APKs contain only the games checked into this repository. If a tablet has privately
  approved games installed from a hand-built APK, installing a published APK removes those private
  games.
- Because `versionCode` rises with every CI run, Android refuses to update from a newer `latest`
  build back to an older tagged release (or from a newer CI build to a hand-built APK with a lower
  `versionCode`).
