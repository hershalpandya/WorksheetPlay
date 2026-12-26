# Add an app

An app is one registry entry plus one flavor folder. The shared engine, clay art, symbols, looks
and game mechanics come for free. See [ADR 0008](adr/0008-one-flavor-per-app.md) for why.

For a first app based on the invented French sample, use the
[guided walkthrough](customize-your-own-app.md).

## 1. Register it

Add an entry to [`config/apps.json`](../config/apps.json) with a lower-case hyphenated `id`, a
display `name`, an `applicationId` no other app uses, its `locale` (`ll-CC`), `schoolSystem`,
`grades` and `draftGrades` (a subset of `grades`; empty until drafting is ready). Add an enabled
route for the app's own language. Check it:

```sh
uv run --locked python scripts/app_registry.py get my-app flavor
```

That prints the flavor name: the app ID in camelCase (`my-app` → `myApp`).

## 2. Create the flavor folder

Gradle builds an app only once `app/src/<flavor>/` exists:

```text
app/src/myApp/
├── res/values/strings.xml        # every string the French flavor defines, translated
├── assets/games/catalogue.json   # the games to bundle (may start empty: {"games": []})
├── assets/audio/manifest.json    # read-aloud clips; with none: {"required": {}, "clips": {}}
└── assets/classification-v1.json # the subject/topic vocabulary
app/src/myAppDebug/
└── res/values/strings.xml        # app_name only: the preview's name, e.g. "My App · Preview"
```

An app without recordings needs nothing more. Once it has clips, their MP3s stay out of git: run
`python3 scripts/audio_bundles.py push --app my-app` and commit the `audio-bundles.json` it writes
in the flavor folder ([where the recordings live](read-aloud.md#where-the-recordings-live)). A
build of an app with clips and no such file fails.

`strings.xml` must define every name in
[`app/src/petitsPas/res/values/strings.xml`](../app/src/petitsPas/res/values/strings.xml),
including the plurals: the shared engine has no fallback text, and
`tests/test_app_registry.py` fails if a name is missing or if text is put in a shared folder
(`main`, `debug`, `release`, `coverage`), where it would leak into every app. Keep the language's own typography
(spaces before punctuation, quotation marks, elision) in the strings, not in Java.

## 3. Build and test

```sh
./gradlew :app:assembleMyAppDebug :app:lintMyAppDebug
```

The JVM unit and screenshot tests run only for the apps in `jvmTestedApps` in `app/build.gradle`:
they drive the French flavor’s screens. Add the app there once it has its own tests and
screenshot fingerprints.

## 4. Take worksheet drafts

An app accepts drafts for the grades in its `draftGrades`. Before listing any, give its language
what drafting and review need (the [test app](../app/src/proefApp/) is a minimal Dutch example):

- `vocabulary-digests.json` in the flavor folder, with the SHA-256 of each
  `classification-v<n>.json`. Name the app's own language subject `language`, with the language's
  name as its label.
- A language pack, if the language has none yet: one module in
  [`scripts/language_packs/`](../scripts/language_packs/) (copy `nl.py`) exporting `LANGUAGE`,
  with the names a parent may give it, its typography rules if it has any a reader cannot see,
  a `plural` rule if its small counts don't follow English (French says « 0 point »), and, before recording read-aloud clips, a `SpeechLanguage` for the app's locale. Add it to
  `LANGUAGES` in `scripts/languages.py`. `scripts/check_typography.py --language <code>` then
  checks drafts in it.
- A language review skill named in the route's review requirements, and a level-guidance entry in the
  [create-game skill](../.agents/skills/create-game/SKILL.md).

## Release your app

Gradle picks up a flavor's `starter-approvals.json` automatically. Before you add it,
you can preview the checked-in games. To release the app with `scripts/release.py`,
add at least one reviewed starter to the catalogue, its hash to `starter-approvals.json`,
and the vocabulary hashes to `vocabulary-digests.json` in the flavor folder.
See the [sample starter and signing walkthrough](customize-your-own-app.md).

Name the starters the APK smoke test plays in `smoke-test.json` in the flavor folder: a
tap-to-choose starter, a matching starter, and a grade with no starters:

```json
{ "choices": "<game id>", "pairs": "<game id>", "emptyYear": "<grade>" }
```

To have CI start the app and check its catalogue, add its ID to `shippedApps` in
`app/build.gradle`.

For a Google Play version, name one built-in game for each school year that has games in
`play-packs.json` in the flavor folder
([Google Play version](release-policy.md#google-play-version)).

## The test app

[`proef-app`](../app/src/proefApp/) is a very small app in Flemish Dutch that only the tests use. It
shows in CI that another language builds, starts and needs no Java change. Its registry entry has
`"testOnly": true`: it is checked like a shipped app, but `scripts/publish_apks.py` never publishes
it, and it needs no read-aloud recordings. Leave `testOnly` out for an app that someone will use.

## Testing and preview limits

These tools read the Petits Pas profile today and refuse or ignore other apps. Each has an issue:

| Tool                           | Limitation                                                        | Issues |
| ------------------------------ | ----------------------------------------------------------------- | ------ |
| `scripts/preview-worksheet.sh` | Drafts for an app without a typography check skip that check      | #152   |
| Coverage gate                  | Measured on Petits Pas                                            | —      |
| JVM unit and screenshot tests  | Drive the Petits Pas screens in French, with one fingerprint file | —      |

CI runs the emulator jobs on Petits Pas's APKs only, builds the test app's preview APK and runs
its smoke and game-layout tests, and checks screenshots for the apps in `jvmTestedApps`; `lint*`
covers every flavor.

For private display names and privacy-policy setup for a distribution build, see
[Publisher setup](publisher-setup.md).
