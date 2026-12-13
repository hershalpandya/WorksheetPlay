<!-- Raw subagent report from the 2026-12-12 architecture review. Kept as evidence; the curated conclusions are in ../findings.html. Claims here were not all re-verified. -->

# WorksheetPlay: security and children's-privacy review

References to the former worksheet authoring skill describe the workflow before create-game.

Scope: read-only review of the repo at the worktree root. Paths are relative to it. Not legal advice. Items marked VERIFY were not checked against live policy or a device.

## 1. Verdict

Today's posture is unusually strong for a kids' app. The app has no INTERNET permission, no SDKs, no analytics and no backup. Its single runtime dependency is `androidx.core`. The posture holds because the app cannot talk to the network at all. Every extension that adds network, user-supplied content or a second AI provider removes that structural guarantee. Each would then need a deliberate guardrail, listed in section 4.

Top gaps before advertising:

1. `SECURITY.md` is an unedited GitHub template (no reporting contact). No privacy policy exists yet.
2. The family signing key signs public releases from a public repository. The ADR admits a workflow edit on `main` can use it.
3. There is no Gradle dependency verification or lockfile.
4. `docs/child-selection-privacy-proposal.md` is stale. It says "no child profiles yet", but profiles are implemented.
5. Child names are stored as plaintext and the app is aimed at a wider audience. Play Families, GDPR-K and COPPA readiness is not yet audited (section 3).

## 2. Today's posture, with evidence

### Manifest and permissions

- `app/src/main/AndroidManifest.xml` contains no `<uses-permission>` at all. There is no INTERNET, no storage and no audio-record permission. The app cannot open a socket. This is the strongest control in the repo.
- Line 4: `allowBackup="false"`. Line 5: `dataExtractionRules="@xml/data_extraction_rules"`.
- `app/src/main/res/xml/data_extraction_rules.xml:3-16` excludes root, file, database, sharedpref and external for both `cloud-backup` and `device-transfer`. This closes the Android 12+ gap that the privacy proposal warns about (`allowBackup=false` alone does not stop device-to-device transfer there). minSdk is 23, so API 23-30 relies on `allowBackup=false` and API 31+ on the rules. That is coherent.
- Exported components in the main manifest: only `MainActivity` (`exported=true`, launcher intent filter, lines 10-18). It has no custom actions. There are no services, receivers or providers, and no FileProvider.
- `app/src/coverage/AndroidManifest.xml` adds an exported `CoverageDumpReceiver` with `tools:ignore="ExportedReceiver"`. It is debug-signed with its own ID (`.coverage` suffix, `app/build.gradle:~211-218`) and is "never a family or published artifact". Keep that invariant: if a coverage APK reached the tablet, any app could trigger a file dump.
- Debug builds have the `.preview` ID suffix and `BuildConfig.PREVIEW=true` (`app/build.gradle:~205-208`). `MainActivity.loadWorksheetPreview` (`MainActivity.java:~274-310`) reads `worksheet-draft*.json` from app-private files, with the token regex-validated (`[a-zA-Z0-9]{6,32}`). It returns early in release builds (line 274). Good.
- The target audience is children, and there is no R8/minify. That is acceptable, because the code is open source.

### Data stored

- `LocalData.java:14-20, 160-175`: child display names (max 40 chars, control characters rejected, `addChild` ~line 125), a random UUID per child, best results and progress. All of it sits as JSON strings in `SharedPreferences`, which is app-private but plaintext. The ID is not derived from the device, and no timestamps or answer history are kept.
- Deletion is atomic: `deleteChild` removes the profile, results and progress in one `commit()`.
- `ADR 0001` (single family tablet) says real device transfer is untested and tracked in issue #32. The extraction rules should make it safe, but it remains an unverified claim.
- The parent gate (`ParentQuestion.java`) is a sum or times-table check and is honestly documented as "not security".
- I found no logging of names. Only `Log.*` with TAG "ReadAloud" turned up in a quick look; a full grep for names in logs is still worth doing.

### Network surface in code

- `grep` for `http`, `INTERNET` and `urlopen` in `app/src/main/java` finds nothing. All `urlopen` calls are in maintainer scripts (`scripts/gemini_batch.py:14,30`, `scripts/game_art.py:30,204`, `scripts/read_aloud.py:51,241`), never in the APK.
- Audio (about 124 MB across three apps) and art are bundled assets. `scripts/read_aloud.py:151-164` checks a per-clip approval record with a `sha256` of the audio before it is staged (`app/build.gradle` `checkReadAloud`/`stageReadAloud`). That is a good integrity model to reuse for online clips.

### Signing and release integrity

- ADR 0010 and `config/release-certificate.sha256` (single pinned SHA-256). `scripts/publish_apks.py:29-38` refuses to publish an APK whose certificate differs from the pin. `scripts/setup-release-signing.sh:~28-36` re-checks the fingerprint before storing secrets and writes nothing to disk.
- The workflow `.github/workflows/android-apk.yml:341-405`:
  - The `publish` job uses the `release-signing` environment, limited to `main` and `v*` tags.
  - Secrets are passed through `env:` only.
  - The keystore is decoded with `umask 077` and removed by a `trap` (lines 394-396).
  - `persist-credentials: false` on checkout. No Gradle cache in the signed build. The publish job `needs` all test jobs.
  - Default `permissions: contents: read`; only `publish` has `contents: write`.
- No `pull_request_target` anywhere. PR runs from forks get no secrets.
- Residual risk, which ADR 0010 states itself: anyone who can merge to `main` or push a `v*` tag can use the family key. The key is also the app's identity for updates, so rotating it is hard. Play App Signing would separate this (section 4).
- Public family-signed APKs on GitHub Releases are fine for the family, but they are a bypass channel if the app is later distributed on Play. The two channels must never carry different data contracts.

### CI secrets and supply chain

- Every action is pinned to a full commit SHA with a version comment (`checkout`, `setup-java`, `setup-uv`, `upload-artifact`, `gradle/actions/wrapper-validation`, `anchore/scan-action`). Dependabot covers gradle, github-actions and uv (`.github/dependabot.yml`). Good.
- `gradle/actions/wrapper-validation` plus `distributionSha256Sum` in `gradle-wrapper.properties:4`. Grype fails the build at severity medium or above (`android-apk.yml:126-132`). `setup-uv` has `require-checksums` and a pinned uv version. `uv sync --locked` uses `uv.lock`, and `package-lock.json` exists.
- Gaps:
  - No `gradle/verification-metadata.xml` (artifact checksum and signature verification) and no dependency lockfiles. The Android Gradle Plugin, Roborazzi, Robolectric and `androidx.core` resolve from Maven at build time. Pinned versions help, but the artifact hashes are not verified. Transitive plugin dependencies are patched by hand through the `buildscript` constraints (`app/build.gradle:3-15`).
  - The signed build runs `scripts/install-android-sdk.sh` (SDK download). VERIFY it checks hashes.
  - `npm ci` in a hook, with husky: dev-only, but a postinstall script in a compromised dev dependency runs on the maintainer's Mac, which also holds the Gemini key and the signing keystore (`~/AppForKids-signing`). Consider `--ignore-scripts`.
  - Outside the signed job, Gradle caching is enabled (`cache: gradle`) in the screenshots, tablet and coverage jobs. These jobs do not hold the key.
- `targetSdk 35` and `compileSdk 35` are pinned by ADR 0002. VERIFY against Play's current target-API deadline. As of late 2026 Play probably requires API 36 for new apps and updates. That is a release blocker if so, and the reason for the pin should be revisited.

### API key handling (Gemini)

- `scripts/gemini_credentials.py:10-29`: `GEMINI_API_KEY` from the environment, otherwise the macOS Keychain via `security find-generic-password -s <item> -w`. The key is sent as the `x-goog-api-key` header, not in the URL. There are no keys in the repo (`git grep AIza` and `git log -S` find nothing). `.gitignore` excludes `*.jks`, `*.keystore` and `*.p12`.
- Weaknesses:
  - The key lives on a laptop where an agent also runs. The memory notes say to use the MemeTheSheep Keychain item (a shared key across projects). A key shared with another project means a leak anywhere is a leak everywhere. A key scoped to this repo, with a quota, is better.
  - There is no spend cap in code. A `scripts/gemini_limits.py` exists for pacing, but a hard budget is something only the Google Cloud console or billing can enforce. VERIFY a budget alert is set.
  - No `.env` handling and no `gitleaks` or secret scanning in CI. GitHub secret scanning and push protection should be turned on (free for public repos).

### Content integrity

- Games and approvals: the build runs `scripts/release.py package-catalogue` and `read_aloud.py check`. The parent approves each game (approvals directory outside the checkout). Clips are bound to their text and settings by hash.
- Third-party content: OpenMoji CC BY-SA 4.0, and Gemini-generated art and audio. `docs/third-party-notices.md` relies on Google's terms saying Google does not claim ownership. That is not a warranty of non-infringement or of uniqueness, and it is not an IP clearance.

## 3. Compliance readiness

Source: `docs/google-play-research.md:8-9,21-24` and `docs/child-selection-privacy-proposal.md`. This is not legal advice.

| Area                                                                                       | Today                                                                                                                         | Gap                                                                                                                                                                                                                                                                           |
| ------------------------------------------------------------------------------------------ | ----------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Google Play Families policy                                                                | No ads, no SDKs, no identifiers, no network. Content is all curated.                                                          | Target-audience and content-rating questionnaires not yet filed. Families policy applies if children are in the target group, so the "Designed for Families" self-certification and a review of every string, picture and audio clip apply.                                   |
| Play Data safety                                                                           | Nothing leaves the device, so likely "no data collected". Google counts only off-device transmission.                         | Must be re-answered at every release that adds INTERNET. Child names are on-device only and not declared as collected.                                                                                                                                                        |
| Privacy policy                                                                             | None. `SECURITY.md` is placeholder text.                                                                                      | Needs a public, non-PDF URL with a contact. Also needed for Play, and good practice regardless.                                                                                                                                                                               |
| COPPA (US)                                                                                 | No collection, so mostly inapplicable. The parent check is a gate, not "verifiable parental consent".                         | If online features collect even IP addresses (persistent identifiers), COPPA and the Play Families rules apply. Keep every future feature at zero collection.                                                                                                                 |
| GDPR and GDPR-K (Belgium: digital age of consent 13)                                       | Names are personal data, processed on-device only, by the family. The household exemption plausibly covers the family tablet. | A public release makes the developer a distributor, not a controller, only while no data reaches the developer. Any server, CDN log or crash report changes that. A DPIA-style note is prudent for the child profiles. Belgium's DPA (APD/GBA) publishes children's guidance. |
| AADC-like duties (UK/EU best interests, high privacy by default, no nudging, no profiling) | Non-addictive, no streaks or ads by design (see the values). Local results show only the child's own best.                    | Document design choices as evidence. Keep "no leaderboards, no variable rewards, no notifications".                                                                                                                                                                           |
| Account deletion                                                                           | Local profiles are deletable in-app (`deleteChild`).                                                                          | Decide whether Play treats local profiles as "accounts". Likely not, since nothing is server-side, but record the reasoning.                                                                                                                                                  |
| Security reporting                                                                         | Template only.                                                                                                                | Add a contact and GitHub private vulnerability reporting.                                                                                                                                                                                                                     |

## 4. Extensions: implications and guardrails

### Q3. Scores persisting across app versions (backup and restore)

- Same-device update: `SharedPreferences` survives an in-place update when the signing key and applicationId are unchanged. This is why ADR 0010 pins the family certificate. Losing the key means losing every child's progress, because Android refuses the update install. Back up the keystore (offline, two places) and document it. This is the single largest "persistence" risk.
- Cross-device backup and restore would mean removing exclusions from `data_extraction_rules.xml`. Implications: names and results then go to Google's backup and onto a new device (and potentially into Google's servers). That conflicts with "no personal info collected" only if the developer receives it; Google Drive backup is end-to-end encrypted only when the user has a screen lock (VERIFY).
- Guardrails:
  - Opt-in only. Keep the default exclusion. If ever allowed, include only a minimal results file, not names. Prefer a nickname-only model or an explicit parent "export" file.
  - Version the stored schema (`revision` is already stored per result, `LocalData.validGameResult`). Add a `schemaVersion` key and a migration test that loads old fixtures.
  - Never add `android:allowBackup="true"` globally. Use `<include>` rules, not `<exclude>`, so new files are excluded by default.
  - Test with `bmgr` / `adb shell bmgr` on Android 12 and 15, and a real device transfer (issue #32).
  - Scores for revised games must not silently misrepresent old results (the proposal already notes this).
  - Consider encrypting names at rest (Keystore-backed) only if device transfer is permitted. It adds little against a rooted or ADB-backup attacker otherwise.

### Q4/Q5. Audio from online storage plus caching (the one accepted online exception)

This means adding `android.permission.INTERNET`. From then on, every Play Data safety and Families answer must be redone, and the "cannot reach network" guarantee disappears. Guardrails:

1. **Minimise the capability.** Put the network code in one class (a "ClipFetcher") that can fetch only from one pinned HTTPS origin. Never use a WebView, a third-party HTTP client or an SDK. Use `HttpsURLConnection` with a timeout, no redirects to other hosts, and no cookies (`CookieHandler.setDefault(null)`), and send no custom headers. No `Referer` and no `User-Agent` that identifies the child, the device or the app version beyond what the platform adds. A fixed generic UA is better.
2. **Network security config** (`res/xml/network_security_config.xml`): `cleartextTrafficPermitted="false"`, a `<domain-config>` for the single host, and optional certificate pinning of the SPKI with a backup pin (pins expire, so build a rotation plan or the audio breaks). `targetSdk 35` already blocks cleartext by default, but write it explicitly so a later change cannot reopen it.
3. **Integrity from a signed manifest.** Ship a manifest listing `clip id -> SHA-256 and length`, signed with a key whose public half is baked into the APK (Ed25519 or the existing release key), or embed the manifest in the APK. Never trust the host. The existing `read_aloud.py` approval records already hold SHA-256, so extend them. Verify hash and size before writing the file to the cache. Reject and delete mismatches. Verify before playing, not only on download. Do not use a MediaPlayer URL stream: download to a temp file, verify, then play from local storage, so a swapped file cannot be played.
4. **Fail offline.** The app must work with no network. The base set stays bundled (at least the current clips). Online clips are an enhancement. A missing clip falls back to text only, with no spinner and no error to the child. This keeps the stated value "offline-first".
5. **Parent-controlled and visible.** Fetching happens only after a parent action ("download extra audio"), over Wi-Fi, never in the background. No automatic polling. A child must not trigger a request just by playing. Show what will be downloaded and its size.
6. **Caching.** App-private `cache` or `files/` directories (not external storage), size-capped, with eviction. Keep the cache out of backup (already excluded). Do not name cache files after child names, or after anything that identifies a child.
7. **No tracking by construction.** Request only static clip files by hash-named paths (for example `/v1/<sha256>.mp3`). No query strings carrying IDs, no per-user URLs, no analytics endpoints. A hash-addressed path also leaks nothing about which child asked. A child's selection of "which clip is needed" leaks only the game and clip, not who.
8. **Hosting and logs.** Even a static host sees IP addresses. IP addresses are personal data under GDPR. Choose a host (for example GitHub Releases, Cloudflare R2 or an EU bucket) where access logs can be disabled or truncated and retention is short, and document it in the privacy policy. Avoid ad-tech CDNs. A GitHub Releases or Pages origin reveals the IP to GitHub (Microsoft), which should be disclosed. Prefer an EU origin. Disable CDN analytics and real-user monitoring. Do not enable "bot" or "security" features that set cookies or fingerprint.
9. **Data safety and Families.** After this change the form moves from "no network" to "network used, no data collected or shared" (provided the above hold). Declare it. The Families policy forbids transmitting persistent identifiers (advertising ID, Android ID, IMEI). A plain HTTPS GET carries no such identifier. Add a CI test that fails if the code uses `Settings.Secure.ANDROID_ID`, an ad-ID API or any hostname other than the allowed one.
10. **CI guard.** A test that asserts the manifest permission set equals `{INTERNET}` (and `ACCESS_NETWORK_STATE` only if really needed), and that the code makes outbound calls only through ClipFetcher.
11. **Offline emulator tests exist** (`offline-tablet` job). Keep an "airplane mode" run as the primary path, plus a new "hostile server" test (wrong hash, truncated file, redirect, oversized body, slow loris).
12. **Publishing path.** Audio uploads follow the same human-approved route as today, so no automation can push a clip to the bucket without a parent's approval and a re-signed manifest. Protect the bucket credentials as a separate CI secret, scoped to write-only to one prefix.

### Q10/Q11. Multiple AI providers

- **Key isolation.** Keys are for maintainer tooling only and must never reach the APK or the runtime. Today that is true by construction (no network in the app). Keep generation entirely in `scripts/`, produce reviewed static files, and ship only those.
  - A per-provider credential module modelled on `scripts/gemini_credentials.py`: Keychain items per provider and per project (not the shared MemeTheSheep key), never positional CLI arguments (process list exposure), never logged. Redact `x-goog-api-key`-style headers in every error path (check that `urlopen` HTTPError messages and any request dumps do not echo headers).
  - Add secret scanning (gitleaks as a pre-commit hook and in CI) and GitHub push protection.
  - Keys separate by provider, with restricted API scope, an IP restriction where offered, and rotation after any agent run on a shared machine.
  - Do not run generation in GitHub Actions unless the key is an environment secret limited to `workflow_dispatch` on `main`. A PR must never be able to run a script that sends a key anywhere.
- **Cost caps.** Provider-side hard budgets plus alert thresholds, per key. In code, a ledger file (calls, characters, estimated cost) that `gemini_limits.py` style pacing consults, with a per-run ceiling and a `--max-cost` flag, refusing to start above it. Batch APIs make costs bursty, so cap before submit. The `gemini-calls` skill already covers pacing and pricing. Extend it to be provider-agnostic.
- **Content safety for kids.** Every generated item is untrusted until a human has approved it. Today that is the parent approval and the transcribe-and-compare step for audio. Add:
  - a provider-neutral "approval receipt" recording provider, model, version, prompt hash and output hash (the `approval` record in `read_aloud.py:151` already has `text/settings/by/date/sha256`; add `provider` and `model`);
  - automated pre-screens (blocklist, language check, reading level, image classifier or the provider's safety settings left at their strictest) before human review, never instead of it;
  - for images, check for text artefacts, faces of real people and logos. Generated art can resemble real people or characters;
  - for audio, the transcription round-trip and a listen. A TTS model can misread silently or inject odd content;
  - for a new provider, rerun a fixed regression set of prompts and compare, since behaviour shifts between versions.
- **Licensing and provenance.** Terms differ per provider (ownership, commercial use, whether outputs may be redistributed in an app, restrictions on training competing models, and indemnities). Record per asset: provider, model and version, date, terms version and the licence conclusion, in a machine-readable file (for example `provenance.json` beside the approvals), and update `docs/third-party-notices.md`. Review the terms for each new provider before first use. Copyright in AI output is uncertain or absent in several jurisdictions, so state honestly that the project can grant only the rights it holds (the notices already say this). A voice that imitates a real person is out. Keep to stock voices.
- **Data going to providers.** Prompts and worksheets sent to a provider must contain no child data. A parent-supplied worksheet photo (for the former worksheet authoring skill flow) may contain a child's name or handwriting. Strip or crop before upload, and check provider data-retention and training terms (paid tier versus free tier differ). Never send a child profile or results.

### Q9. Language packs from outside contributors

- `scripts/language_packs/{en,fr,nl}.py` are Python modules that run at build time (`languages.py`). That means a contributed pack is **executable code in the build**, run on the maintainer's Mac and in CI, where the keystore, Keychain and Gemini key are reachable. A malicious or careless pack could exfiltrate them. This is the biggest new risk of Q9.
- Guardrails:
  - Make packs **data, not code** (JSON or TOML validated against a schema with explicit types, lengths and character classes). The typography and review rules (the regexes in `fr.py`) stay in maintainer-owned code. Use strict parsing (`jsonio.fields`-style closed-field checks already exist).
  - If a pack must contain code, run its checks in a throwaway container with no network and no secrets, never on the signing machine, and never in a job that can reach the `release-signing` environment. PR workflows already lack secrets, which helps.
  - Contributors never get write access to `main` or the tag rule. CODEOWNERS on `scripts/`, `.github/`, `app/src/*/assets/audio` and `config/`. Require review and branch protection ("require approval of the most recent push", no self-approval).
  - **Content injection review.** Treat every string as hostile: strip control and bidirectional characters (U+202A-202E, U+2066-2069) and zero-width characters, normalise Unicode, and flag confusables. Disallow URLs, email addresses, phone numbers and "contact" strings, markup and format specifiers (`%s`, `{0}`) that are not in the template. Check that strings cannot become intent actions or links (the app has no WebView, which helps; keep it that way). The existing typography check already looks for hidden characters in French, so generalise it.
  - Child-safety review per pack by a fluent adult (the repo already has per-language review skills for French, Flemish and Indian English). A contributed language needs a named reviewer, and the reviewer approves the same commit that is built.
  - Audio for a contributed pack is generated by the maintainer from the approved text, so a contributor never supplies audio or images, which could hide payloads (steganography, oversized files, malformed MP3 frames that exploit a decoder). If contributor media is ever accepted, re-encode it, strip metadata, and cap the size and duration.
  - Attribution and licence: a contributor licence statement (DCO or CLA) so the app may be distributed under its licence.
  - Reproducible check: the release job rebuilds from the reviewed commit and compares the asset hash list with the approved manifest.

### Q6. A lot of content

- APK size already rises with audio (73 MB for one app). Play's base module limit is 200 MB for APKs (AAB base 200 MB, with Play Asset Delivery up to larger). More content means either splitting per app (already done by flavour) or Play Asset Delivery, which Google serves, with no developer server, and which keeps "offline after install". It is a privacy-friendlier alternative to a self-hosted CDN for Q4/Q5 (still Play-only, and the GitHub APK route needs another plan).
- Quality, safety and review throughput matter more than size: more content means more chances for a wrong answer, an offensive generated image or a bad translation to reach children. Keep the human approval gate and make it measurable (approval coverage in CI: every shipped asset has a valid receipt, which `check` already does for audio and art).
- Test time grows: the Python quality job already hit a 20-minute limit (commit a6b4f1c). Keep the checks tiered, so the security checks (hash and receipt verification) are never skipped for speed.
- The attack surface grows with the number of parsers: game JSON is loaded by `GameDefinition.load`. Fuzz or property-test it with malformed and oversized input, since online or contributed content would feed it.

## 5. Prioritised guardrails (cheap first)

1. Fill in `SECURITY.md` and enable GitHub private vulnerability reporting, secret scanning and push protection. Write and host a privacy policy.
2. Update the stale `child-selection-privacy-proposal.md` status, and finish issue #32 (backup, transfer and `bmgr` verification on Android 12 and 15).
3. Add a CI test pinning the manifest: no permissions, one exported activity, no unexpected receivers or providers, and `allowBackup=false` with the extraction rules unchanged. Turn it into an explicit decision record for adding INTERNET.
4. Add a Gradle `verification-metadata.xml` (`./gradlew --write-verification-metadata sha256`) and dependency locking. Pin the SDK package hashes in `install-android-sdk.sh`.
5. Back up the family keystore, then consider Play App Signing with an upload key, so a leaked CI secret does not equal the app's identity.
6. Add CODEOWNERS, branch protection on `main` and tag protection on `v*`.
7. Settle the target-API question (API 36) before the Play submission.
8. Give this project its own Gemini key, with a budget alert and a hard quota. Add a provider-neutral credential layer and a cost ledger before the second provider.
9. Convert language packs to validated data before accepting outside contributions.
10. Write the "online audio" design record (ADR) before any INTERNET permission is added. It should cover host, signed manifest, network security config, no-log hosting, parent opt-in and the CI guard tests.

## 6. Can the architecture safely take these extensions?

Yes, with conditions. The app is structurally sound: everything is bundled, approvals are hash-bound, and signing is pinned and checked. Three changes widen the attack surface in kind, not degree: adding INTERNET (Q4/Q5), executable contributor code (Q9), and multiple provider keys (Q10/Q11). Q3 and Q6 are mostly engineering care. Do the section 5 items 1-4 and 10 before advertising, since advertising brings both scrutiny and a first review by Play.
