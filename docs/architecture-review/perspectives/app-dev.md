<!-- Raw subagent report from the 2026-12-12 architecture review. Kept as evidence; the curated conclusions are in ../findings.html. Claims here were not all re-verified. -->

# WorksheetPlay: app-dev readiness review

Read-only review of the Java app (`app/src/main/java/be/hershalpandya/appforkids/`, "AF/" below), the Gradle build, and the Python tools in `scripts/`.

**Overall.** The engine is small and mostly clean. About 3,000 lines of Java plus a 2,100-line `MainActivity`. Data is JSON, one flavor per app (ADR 0008). Several seams already exist: `Round`, `LocalData`, `CatalogueFilter`, `LanguageText` and the Python `language_packs`. Most requested extensions are one or two classes of work. Three need real attention before growth: score storage (Q3), catalogue scale (Q6) and the Gemini-only tooling (Q10, Q11).

| Q   | Topic                                      | Verdict                                                   |
| --- | ------------------------------------------ | --------------------------------------------------------- |
| 1   | More variations per question               | Needs small refactor                                      |
| 2   | Reuse images                               | Ready (small gaps)                                        |
| 3   | Scores kept across versions                | Needs small refactor (high value)                         |
| 4   | Audio from online storage                  | Needs small refactor, plus a product and privacy decision |
| 5   | Buffering and caching audio                | Needs small refactor (it is new code)                     |
| 6   | Many more exercises                        | Needs significant refactor beyond about 100 games         |
| 7   | Filters that narrow each other             | Needs small refactor                                      |
| 8   | Lock harder levels                         | Needs small refactor (medium effort)                      |
| 9   | Language-agnostic (nl/fr/en/hi/ar/es, RTL) | es: ready. hi/ar: needs small-to-significant refactor     |
| 10  | Independent of Gemini                      | Needs significant refactor (tools only)                   |
| 11  | Separate TTS, STT and image providers      | Needs significant refactor (same work as Q10)             |

---

## Q1. More variations per question: Needs small refactor

**What exists.** A tap-to-choose question can carry `variations`, and a round asks one of the forms at random.

- Loading is in `GameDefinition.Question` (AF/GameDefinition.java:244-288). A variation is a full `Question`, one level deep only.
- The form is drawn in `GameRound.newVariants` (AF/GameRound.java:59-66) and saved in `ExerciseProgress.variants`.
- Matching games use `pairVariations` (AF/GameDefinition.java:155-174, `MatchingRound.java:25`).

**Limits.**

- The "at most two variations" cap is hard-coded in 4 places:
  - Java `GameDefinition.java:162` (pair variations)
  - Java `GameDefinition.java:271` (question variations)
  - Java `ExerciseProgress.java:171` (`variant > 2`)
  - Python `scripts/game_format.py:233`
- Each variation repeats all text, choices and feedback. Each one also needs its own read-aloud clips. Clip keys are per game text (`game-<id>-variation-audio-N`; 2,391 of Petits Pas's 2,492 clips are game clips). So variations multiply Gemini calls and APK megabytes (Q6).
- There are no generated or parameterised variations (for example "7 × N" from a template). Everything is authored.
- Variant choice is uniform random per round. It is not adaptive and not tied to the child's history.

**Where a change lands.**

- Raise or remove the cap: 4 places, no data migration. `ExerciseProgress.variants` is already a list of ints with optional presence, so saved places stay valid.
- Add template-based variations: a new loader in `GameDefinition`, the Python validator and `smoke_test.py:576`. This needs a schema bump (`schemaVersion` 2 to 3). Only versions 1 and 2 are accepted today (`GameDefinition.java:92`).

**Migration risk: low.** The edit is additive, and `variants` is optional in saved places.

**First step.** Move the "2" into one named constant per language side, or drop it. Decide whether variation audio can be shared.

---

## Q2. Reuse images across games and questions: Ready (small gaps)

**What exists.**

- Pictures are referenced by path, `"art": "diagrams/assiettes-2-de-3"`. Format and loading are in `GameDefinition.GamePicture` (AF/GameDefinition.java:49-66). Question-level pictures are supported (line 253).
- The same path in many games or questions already works. `Pictures.get` caches decoded bitmaps by path (AF/Pictures.java:24-40).
- All art lives in shared `app/src/main/assets/art/` (109 files, 4.3 MB) with a hash-and-prompt manifest. `game_art.py check` verifies it.
- The alt text (`description`) is stored at each use site, so it is localised per app. That is right for language independence.

**Gaps.**

- Game-card pictures are 1:1 with the game ID by naming convention (`Look.java:60`, `art/games/<id>.webp`). The authoring map `GAME_CARD_PICTURES` in `scripts/game_art.py:135` is also hard-coded per game ID. Sharing one card picture between games means a copy or a new indirection.
- `Pictures` has no size bound and no downsampling. It decodes full bitmaps and keeps them for the process lifetime (`Pictures.java:24`). That is fine for about 100 images and risky for thousands.
- Every flavor stages all shared art, because `stageArt` is shared across flavors (`app/build.gradle` `stageArt`). There is no per-app pruning of unused art.
- There is no registry of "which games use this image". Deleting or replacing an image has no impact analysis.

**Verdict: Ready.** Optional hardening: a `card` field in the game JSON, an LRU cache with `inSampleSize`, and per-app art pruning.

---

## Q3. Store scores and keep them across app versions: Needs small refactor (the item to do before advertising)

**What exists.**

- `LocalData` (AF/LocalData.java) stores everything as three JSON strings inside one `SharedPreferences` file:
  - `children` (id as a UUID, name)
  - `results` (`{childId: {gameId: {revision, count, score, maximum, seconds?}}}`)
  - `progress` (`{childId: {gameId: ExerciseProgress.toJson()}}`)
- Writes use `commit()` and are atomic per blob. Corrupt data is recovered by a parent-gated "recovery" flow (`prepareRecovery`, `recoverResults`).
- Scoring is ADR 0007: best score kept per game revision. `GameRound.points` lives in `GameRound.java`.

**Risks, with evidence.**

1. **Revision bump silently demotes and later destroys the best score.** `resultStatus` returns `PREVIOUS` when `revision` differs (`LocalData.java:375`). On the next finish, `finishRound` replaces the old entry whenever `old.getInt("revision") != revision` (`LocalData.java:416`), even if the old score was higher. The best result is lost. History is single-slot per `(child, game)`. Any parent correction creates a new revision (GLOSSARY: "a correction is a new revision").
2. **Saved places are deleted on revision change.** `dropStaleProgress` runs in `onCreate` (`MainActivity.java:156`, `LocalData.java:308-328`). It also deletes progress for games that disappeared from the catalogue. If a catalogue shrinks in a later release (for example a subset build), mid-game places are lost.
3. **Games removed from the catalogue keep their results but can never be shown.** Results are never pruned or surfaced, which is harmless but untidy. Parent screens only list current games (`MainActivity.java:843`).
4. **No schema version in the store.** There is no `"v": 1` key. Evolution is by optional fields (`seconds`). Any shape change, such as per-attempt history or multiple children per tablet, needs a migration with no version marker to key on.
5. **The preferences file is named after the activity class.** `getPreferences(MODE_PRIVATE)` (`MainActivity.java:142`) writes `MainActivity.xml`. Renaming or splitting `MainActivity` would orphan every child's data. The refactor in "General concerns" must not do that.
6. **No backup or restore.** `allowBackup=false` and `data_extraction_rules.xml` exclude everything, which is correct for privacy. The consequence is that uninstalling or changing tablets loses all scores. Same application ID and same signing key are required for in-place updates (ADR 0010, `config/release-certificate.sha256`). A key change loses data.
7. **The whole results blob is parsed on every read.** See Q6.
8. **Age and time.** A fresh install on a new tablet cannot import old scores. An export or import (parent-gated, file-based) would be the only option compatible with "no personal data collected".

**Verdict: Needs small refactor.** Concretely:

- Add a `schema` key.
- Extract a `ResultStore` interface that `LocalData` implements, hiding the JSON.
- Make `finishRound` keep the old best (tagged with its revision) when the revision changes.
- Persist the stable game identity as `gameId` plus `revision`, with an "equivalent revision" rule (a revision that only fixes a typo should not discard results).
- Rename the preferences file explicitly (`getSharedPreferences("appforkids", …)` with a one-time copy from `MainActivity`).

**Migration risk: medium today** (lost bests on any corrected game), **low after the changes**.

---

## Q4. Play audio from online storage: Needs small refactor, plus a product and privacy decision

**What exists.** `ReadAloudPlayer` takes an `AssetManager` (AF/ReadAloudPlayer.java:39). Two places read it:

- Availability: `assets.openFd(path(clip))` in `available()` (line 63).
- Playback: `assets.openFd(path(clip))` plus `MediaPlayer.setDataSource(fd, offset, length)` in `playNext` (lines 124-130).

The clip is "approved" only if its manifest text equals the on-screen text (`available`, lines 60-68).

**Where it lands.** One class. Introduce a `ClipSource` seam with `exists(key)` and `open(key, MediaPlayer)`. Back it with `AssetClipSource` today and a `HttpClipSource` or cache source later. Everything else (`ReadAloudSpeakers`, `MainActivity.outOf`, `gameClip`) already speaks clip keys only.

**Needed beyond code.**

- The manifest has no `INTERNET` permission (`app/src/main/AndroidManifest.xml`). Adding it changes the app's privacy posture ("free, offline, no data"). It needs a decision, a `networkSecurityConfig` (HTTPS only), and probably a parent opt-in switch in "Espace parents".
- Integrity: each clip's approval records a `sha256` (`scripts/read_aloud.py:151,431`). The runtime does not check it. Downloaded audio must be verified against the manifest hash. Otherwise the "verified recordings" guarantee is gone.
- The manifest stays in the APK (2.1 MB for Petits Pas). It must also carry a base URL or version.
- `canPlay()` calls `available()` for every clip on every render (`ReadAloudSpeakers.java:129-160`). Today that is a cheap local file check. Over the network it must come from the manifest and the cache index, never from the socket.
- Kids' devices and parental-control concerns: behaviour with no connectivity must equal today's (bundled clips only).

**Verdict: Needs small refactor** in the code, but treat it as a product decision first.

## Q5. Buffering and caching audio locally: Needs small refactor (new code)

**What exists.** Nothing for networked audio. For local audio:

- One `MediaPlayer` per clip, `prepareAsync()` (`ReadAloudPlayer.java:121-151`).
- The next clip is not prepared until the previous one completes (`playNext` runs on completion). A chain of several clips (`outOf`: label, number, "out of", number) therefore has a prepare gap per step.
- No cache, no prefetch, no retry or backoff.

**Where it lands.**

- A `ClipCache` (disk, size-bounded LRU, sha256-verified) behind the same `ClipSource` seam as Q4.
- A prefetch of the next clip in `playNext`. The sequence model already knows the upcoming steps (`steps` iterator).
- A worker thread for download and verification. The player is documented as main-thread only (class comment, line 18), so the `Listener` callbacks need a clear threading rule.
- Cache location is `getCacheDir()`, which the OS can clear. That is fine because the manifest is the source of truth.
- Eviction should never remove clips used by the current screen.

**Migration risk: none.** It is additive.

---

## Q6. Number of exercises grows a lot: Needs significant refactor beyond about 100 games

**Current size (Petits Pas):** 29 games (868 KB JSON, up to 53 KB each), 2,492 audio clips (73 MB, about 29 KB each, about 2.5 MB per game), a 2.1 MB audio manifest, 109 art files (4.3 MB). Extrapolating, 500 games would be about 1.3 GB of audio in the APK.

**Hot spots, with evidence.**

1. **APK size is the first wall.** All audio is bundled in assets (`app/build.gradle` staging). A Play app bundle has a 200 MB base-module limit and needs asset packs beyond that. APKs on GitHub Releases (ADR 0010) become unusable on a family tablet long before that. This is the real driver for Q4 and Q5.
2. **Startup does all the work on the main thread.** `onCreate` calls `GameDefinition.loadCatalogue(this)` (`MainActivity.java:145`). That opens and fully parses every game JSON, validates the classification and builds every `Question` object (`GameDefinition.java:75-85`). It also parses the 2.1 MB audio manifest in `ReadAloudPlayer`'s constructor (`ReadAloudPlayer.java:41,44-51`), and runs `dropStaleProgress`. At 500 games that is about 15 MB of JSON plus about 20 MB of manifest on the UI thread. Expect an ANR on low-end tablets.
3. **A single bad game disables the whole app.** `loadCatalogue` catches only `IOException` and `JSONException` for the whole loop (`MainActivity.java:145-150`). One malformed game shows "games unavailable" for everything. An `IllegalArgumentException` would crash. Release tooling probably catches this, but the app should not be all-or-nothing.
4. **The catalogue is built as one tall `LinearLayout`.** `render()` rebuilds the whole screen on each state change, with about 10 views per card (`MainActivity.java:503-514`, `gameCard` at line 1860). No RecyclerView and no paging.
5. **Catalogue cost is O(games x data) per render.** For each visible game `showResult` calls `localData.resultStatus`, `localData.result` and `localData.progress` (`MainActivity.java:513,787-808`). Each re-parses and re-validates the whole results blob (`LocalData.readResults`, lines 193-208) or the whole progress blob (`scanProgress`, lines 213-248, which runs `ExerciseProgress.fromJson` on every saved game). With N games and M children, that is O(N x N x M) work per render.
6. **Audio availability checks open an asset descriptor per clip per refresh** (`ReadAloudSpeakers.canPlayAll`, `ReadAloudPlayer.available`).
7. **Filter option lists are rebuilt from all games each time** (`CatalogueFilter.options`, lines 77-95). That is fine to about 1,000 games.
8. **There is no search, sort or pagination.** The filter screens are the only navigation (year/subject/topic).

**What to do first.**

- Cache the parsed results and progress in memory in `LocalData` and invalidate on write.
- Load a lightweight game index (`id`, `revision`, `year`, classifications, title) eagerly. Parse the full game lazily when opened.
- Move the manifest to a lazy lookup or a compact format (text and hash only).
- Use a RecyclerView or at least pagination for the catalogue.
- Plan audio as downloadable packs (Q4 and Q5).

---

## Q7. Filters that narrow each other: Needs small refactor

**What exists.** `CatalogueFilter` (AF/CatalogueFilter.java) holds three independent choices (year, subject, topic). `accepts()` combines them (lines 63-74). But `options(facet, games, grades)` ignores the other facets (lines 77-95).

- Year options are all of the app's grades (`AppProfile.GRADES`), not the grades that have games.
- Subject and topic options come from all games.
- So choosing P1 still offers P3-only subjects. Picking one gives an empty catalogue and the "no games for this filter" message (`MainActivity.java` render CATALOGUE).

**Where it lands.**

- `CatalogueFilter.options`: pass the current filter and compute each facet's options from the games accepted by the filter with that facet cleared.
- Call sites: `MainActivity.java:1029` (`filterButton`) and `:1041` (`filterChoices`). That is 1 class and 2 call sites.
- `with()` (lines 42-48) should also drop a now-invalid dependent choice. For example, changing the subject should clear a topic from another subject.
- Read-aloud keys (`clip()`, `buttonClip()`, lines 102-112) are stable and unaffected, because each option keeps its key.
- Tests: `CatalogueFilterTest` (6 tests) are the natural place.

**Risks.**

- `clip()` squashes non-`[a-z0-9]` into `-` (line 105), so non-Latin option names collide (Q9).
- Counts per option ("Maths (4)") would help children and are cheap once `options` takes the filter.

**Migration risk: none.** The filter state is saved only in instance state (`CatalogueFilter.saved`).

---

## Q8. Lock harder levels behind lower ones: Needs small refactor (medium effort)

**What exists.** No notion of level, prerequisite or lock. The only ordering is `year` (`GameDefinition.year`, `gradeIndex`) and the order in `catalogue.json`. Series are encoded only in game names (`multiplication-1-…-9`).

**Where it lands.**

1. **Schema.** An optional `requires` or `after` field on a game (a game ID plus a minimum score). It needs a `schemaVersion` bump or an optional field in `GameDefinition` (AF/GameDefinition.java:87-141) and `scripts/game_format.py` (which rejects unknown keys, around lines 299-305).
2. **Rule.** A new method on `LocalData`, something like `unlocked(child, game)`, using `result()`. That method only returns a result for the exact current revision (`LocalData.java:383`). A revised prerequisite would re-lock the child. The lock should accept any revision (`resultStatus != NONE`) or define "equivalent revision" (Q3).
3. **UI.** The catalogue loop (`MainActivity.java:503-514`) and `openGame` (line 875) need a locked state, plus a locked-card design and strings in every flavor (and read-aloud clips for the "locked" message).
4. **Parent override.** The parent area should be able to unlock (the app already has a parent check). Safety valve: a child who is stuck should not be stuck forever.
5. **Smoke tests and release tooling** (`smoke_test.py`, `release.py`) pick starter games to play. A locked game must not become unreachable there.
6. Per ADR 0007, points are 2/1/0 per question. The unlock threshold should use the stored `score` and `maximum`, which exist only for scored results (`Result.scored`). Old unscored results pass vacuously.

**Risk.** A hard lock in a free kids' app can frustrate a child. Soft alternatives, such as a "recommended next" badge, need none of the data changes.

---

## Q9. Truly language agnostic (nl, fr, en, hi, ar, es): fr/nl/en/es fine; hi and ar need work

**What is already language-neutral.**

- One flavor per language. All app text is in `app/src/<flavor>/res/values/strings.xml`, none in `main` (ADR 0008).
- The locale is forced at startup (`attachBaseContext`, `MainActivity.java:128-134`). The manifest sets `supportsRtl="true"`.
- Layout mostly uses start/end, `setMarginStart` (`ReadAloudSpeakers` placement, `MainActivity.java:1678`) and relative compound drawables (`setCompoundDrawablesRelative`, line 2016).
- The matching board forces LTR (`MainActivity.java:1299`), which is a deliberate and sensible choice for math boards.
- The Python side has the right shape: `language_packs/{fr,nl,en}.py` with names, typography, speech settings, and `plural`. Adding Spanish means copying `nl.py` and listing the pack in `languages.py`.

**Problems, with evidence.**

1. **Plurals.** `one_only_for_one` (`scripts/language_packs/__init__.py`) returns only `one` or `other`. French says `many` (`fr.py:115`). Arabic needs `zero/one/two/few/many/other`, Hindi `one/other` with 0 as singular. `LanguageText` and `getQuantityString` (`MainActivity.java:832,1258`) rely on Android resources and handle this, but the Python side (`AppStrings.quantity`) and the string tables must reproduce each language's CLDR rules.
2. **Non-Latin text breaks clip keys.** `CatalogueFilter.clip()` does `replaceAll("[^a-z0-9]+","-")` (`CatalogueFilter.java:105`). Hindi or Arabic grade, subject and topic names become `year--`, `topic--`, so every option collides on one key. Read-aloud then plays the wrong clip, or none. Keys must come from IDs, not labels.
3. **Digits.** The parent check compares text to `String.valueOf(answer)` (`MainActivity.java:675`) with `TYPE_CLASS_NUMBER`. Arabic-Indic or Devanagari keyboards produce non-ASCII digits and fail. Parse via `NumberFormat` or `Character.digit`. `PlayTimer.format` hard-codes `" s"`, `" min"`, `" h"` (`PlayTimer.java:40-47`), which are not localised. `ParentQuestion.text` hard-codes `×` and `+` in Java.
4. **Fonts.** There is no bundled app font. The theme uses `sans-serif` (`styles.xml`) with a few `sans-serif-black/medium` families (`MainActivity.java:1728,1951,2026`). Hindi and Arabic rely on the device having the script. The sans-serif-black and medium families do not exist for those scripts. Drawn diagrams use Andika Bold (`scripts/clay.py:19`), which has no Devanagari or Arabic glyphs.
5. **RTL leftovers.**
   - `symbol_back.xml` has no `autoMirrored` (checked: 0 matches), so the back arrow points the wrong way.
   - Directional tests such as "number lines" in diagrams and the `CakeDiagramView` are not mirrored.
   - `Gravity.END` for the parents button (`MainActivity.java:602`) is correct.
   - Any hard-coded left/right padding is symmetric today.
6. **French-isms in the engine.**
   - `LanguageText.elision`, `verb_cue` ("Verbe :") are French conjugation features in shared code (`LanguageText.java`, `MainActivity.java:1782`).
   - `Symbols.SUBJECT_ALIASES` maps `french` to `language` (frozen vocabulary, harmless).
   - `FIRST_READ_FIRST_GRADE = 2` (`MainActivity.java:60,337-341`) assumes a grade index meaning for all apps.
   - Profile names use `toLowerCase(Locale.ROOT)`, which is fine, and a 40-char limit with no grapheme handling.
7. **Tooling.** `typography` checks are curly-quote and punctuation rules (`scripts/typography.py`), which suit Latin scripts only. `SpeechLanguage.comparable` normalisers exist only for fr, nl and en (digit and number-word normalisation per language). Hindi or Arabic need real work here, as the transcription check is the verification gate.
8. **Registry.** `config/apps.json` has `sourceLanguage` routes and a `locale` per app. That is language-agnostic by design. One app is one language, by ADR 0008 (rejected: runtime language switching).

**Verdict.** Spanish and other left-to-right Latin languages: **ready** (add a language pack, a flavor and strings). Hindi and Arabic: **needs a small-to-significant refactor.** Fix the clip-key derivation, digit handling, mirrored assets, bundled fonts, `PlayTimer` strings and the Python normalisers first.

---

## Q10. Independent of the Gemini API (pluggable providers, rate, call-count and cost policy): Needs significant refactor (tools only)

The Android app itself never calls Gemini (`game_art.py` docstring: "The app never calls Gemini"). The dependency is in the authoring tools.

**What exists.**

- Three scripts call Gemini directly with `urllib`:
  - `scripts/read_aloud.py` has the TTS endpoint (`GEMINI`, line 51), transcription at `generativelanguage.googleapis.com/…:generateContent` (line 616) and the Batch API (`gemini_batch.py`, hard-coded `HOST`).
  - `scripts/game_art.py` has the image endpoint (`ENDPOINT`, line 30).
  - `scripts/gemini_batch.py` is the batch client.
- Credentials: `gemini_credentials.py` (env var or macOS Keychain; item `GEMINI_KEYCHAIN_ITEM`).
- Policy: `gemini_limits.py`.
  - Per-model `GEMINI_LIMITS` table (rpm, tpm, rpd), `PACING_SHARE 0.6`, `DAILY_SHARE 0.9`, a stale-limits guard (7 days), a file-locked shared pace slot and a per-day request counter in `~/.cache/appforkids`.
- Models are constants (`DEFAULT_MODEL`, `FLASH_MODEL`, `TRANSCRIBE_MODEL`, env `GEMINI_IMAGE_MODEL`). The manifest records the model per clip and per image (`"model": "gemini-3.8-flash-tts"`, `"voice": "Kore"`).

**Gaps against the requested policy.**

- Request-rate and daily-count policy exist, but only for Gemini model names. A non-Gemini model raises `LimitError` (`known_limits`).
- **No cost policy.** There are no token or character budgets in currency, no per-run or per-project spend cap, and no price table. The counter counts requests, not tokens (the `tpm` value is stored but unused for budgeting), and not money.
- **No total-call cap across days or per project.** Only per-day, per-machine, per-model.
- The usage cache is per machine, so another agent or machine on the same key is invisible (the code says so).
- Provider logic (request shape, audio format handling, retry and quota parsing, WAV to MP3) is interleaved with orchestration in `read_aloud.py` (767 lines) and `game_art.py` (461 lines).

**What to do.**

- Define interfaces `SpeechProvider.synthesize(text, language, voice) -> audio`, `SpeechToText.transcribe(clips) -> texts`, `ImageProvider.draw(prompt, aspect) -> bytes`.
- Define a `Budget`/`Policy` object (rpm, daily calls, total calls, max currency) that any provider uses.
- Move Gemini to `providers/gemini_*.py` and name the provider in the manifest and in `config`.
- Keep the manifest's `model` and `voice` fields as they are, adding a `provider` key. That is backward compatible if absent means Gemini.

**Migration risk.** Existing approved clips and art carry `settings` including the model. Changing a provider must not invalidate them. `check` validates hashes, which is provider-independent. Manifest fields should stay additive.

## Q11. Separate providers for TTS, STT and images: Needs significant refactor (same work as Q10)

Today all three capabilities share one vendor, one key, one limits table and one usage file keyed by model name:

- TTS: `read_aloud.synthesize` (line 219), chain `TTS_CHAIN` with fallback between two Gemini TTS models (`pick_model`, line 122).
- STT: `read_aloud.transcribe_group` (line 593) uses the Gemini text model to check recordings against approved text. This is the safety gate for "verified recordings".
- Images: `game_art.draw` (line 192).

Different providers per capability need:

- A config such as `providers: {tts: ..., stt: ..., image: ...}` in `config/` (per app is also possible, since the voice and language differ).
- Per-provider credentials. `gemini_credentials.api_key` has no provider argument.
- Provider-specific voices in `SpeechLanguage` (today it carries Gemini-style annotations, such as "style sent as speech_metadata", and a "voice_instruction" guard written against Gemini's habit of reading instructions aloud).
- Normalisers for the STT result (`comparable`) are already per language and provider-neutral. That part is reusable.

One useful property already in place: an independent STT check on the TTS output. If one vendor did both, a shared failure mode would go undetected. Keep them separate, preferably from different vendors.

---

## General app-dev concerns

**Structure and size**

- **`MainActivity.java` is 2,103 lines.** It holds screen state, navigation (`Screen` enum), every screen's rendering (`render()` alone is about 200 lines, `renderRound` is about 170), the matching board, dialogs, parent check, profile management, styling helpers, and persistence orchestration. Views are built in code, with no XML layouts and no `Fragment`s or `ViewModel`s.
- Suggested split, none of which changes behaviour: `CatalogueScreen`, `FilterScreens`, `ParentsScreen`, `RoundScreen`, `MatchingBoard`, `UiKit` (card, button, tag, heading helpers), and a small `AppState` holder. Keep the preferences file name stable (Q3).
- State lives in the activity and survives rotation via `onSaveInstanceState` plus a dummy `onRetainNonConfigurationInstance` (`MainActivity.java:206`), a pattern that works but is deprecated-adjacent. A `ViewModel` would be cleaner.
- **`onBackPressed` is deprecated** and the manifest sets `enableOnBackInvokedCallback="false"` (an opt-out that will not last past Android 16 for targetSdk 36).
- `targetSdk 35`, `minSdk 23`. Lint treats warnings as errors with a baseline of 125 lines (`app/lint-baseline.xml`). Java 17, AGP 9.5.3, `androidx.core` 1.16.

**Testing seams**

- Good: `Round`, `GameRound`, `MatchingRound`, `CatalogueFilter`, `ExerciseProgress`, `PlayTimer` and `ParentQuestion` are pure and unit-tested, and Robolectric screenshot goldens exist (ADR 0003).
- Weak: `LocalData` takes `SharedPreferences`, which is testable, but has no interface. `ReadAloudPlayer` is bound to `AssetManager` and `MediaPlayer` (Q4, Q5). `GameDefinition.load` needs a `Context` (it reads assets and resources), so game parsing cannot run as a plain JUnit test.
- Global mutable test hooks: `MainActivity.parentQuestions` (line ~110) and `GameRound.shuffler` are `static` and replaced by tests. This is easy to leak between tests.
- JVM tests and goldens run only for Petits Pas (`jvmTestedApps` in `app/build.gradle`). The nl-BE and en-IN apps are verified by Python string checks and lint only. No RTL or non-Latin screenshot coverage.

**Build variants and versioning**

- Flavor per app plus `debug` (preview, `.preview` suffix), `release` and `coverage`. Clean, and registry-driven.
- `versionCode` comes from a Gradle property that defaults to `1` and `versionName` is `"<code>.0"` (`app/build.gradle:147-149`). A local `assembleRelease` without the property yields version 1, which cannot update an installed higher build. CI passes it (`publish_apks.py`, `release.py:253`). No semantic versioning is shown to users or parents.
- No shrinker or R8 configured. That is fine for an app this small. Revisit when adding a networking library.
- Release signing is by one family key stored as CI secrets (ADR 0010). Keep a documented recovery path. Losing the key means no in-place updates and loss of all children's data (Q3).

**Crash handling and robustness**

- There is no crash reporting, which is consistent with "no data collected". A failure shows only `Log.e`.
- `loadCatalogue` is all-or-nothing and catches only two exception types (Q6.3). `Screen.valueOf` in `restoreScreen` (`MainActivity.java:212`) can throw on a stale saved state after an upgrade.
- Consider a local "crash log" the parent can view or share by choice, instead of remote reporting.

**Accessibility**

- Positives: headings marked (`setAccessibilityHeading`), content descriptions on pictures, diagrams, stars, tiles and score cards, `announceForAccessibility` for feedback, 48dp touch targets for the speaker button, font-scale handling in the counting stars (`MainActivity.java:1825`), contrast helper in `Look`, a tested layout at 100% and 130% font scale.
- Gaps: only 5 `setContentDescription` sites in `MainActivity` and some `IMPORTANT_FOR_ACCESSIBILITY_NO` on decorative images. A large share of accessible names come from default text. No `accessibilityTraversalOrder` tuning. The custom read-aloud ring and band are drawables with no accessible state. TalkBack plus 🔊 buttons may double-announce (the project avoids TalkBack in testing, per team notes). Back arrow not mirrored in RTL. Colour-only cues (correct/incorrect) should also have a symbol or text, which it appears to have.

**Privacy and safety posture**

- No `INTERNET` permission, backup disabled, and a parent check (it is not security, by its own docs). These are strengths worth advertising. Q4 and Q5 would change them.
- Child profile names are stored locally in plain JSON. That is fine, but the Play Console Data Safety form and a privacy policy are needed before any store listing (`docs/google-play-research.md` exists).

---

## What I would fix first, before advertising

1. **Scores (Q3).** Stop discarding the old best on a revision change (`LocalData.java:416`). Add a `schema` marker and rename the preferences file explicitly. Add a parent-gated export and import. Nothing else matters if a family loses a child's progress after an update.
2. **Catalogue load robustness (Q6.3).** Make loading per-game tolerant (skip and log a bad game, catch `RuntimeException`) and guard `restoreScreen` against stale state.
3. **Cheap performance wins (Q6).** Cache parsed results and progress in `LocalData`. Move manifest and catalogue parsing off the main thread or make them lazy. This is a few hours of work and removes the O(N²) risk.
4. **Split `MainActivity`** into screen classes, before adding locks (Q8), progressive filters (Q7) or audio sources (Q4 and Q5). Keep behaviour and screenshot goldens identical.
5. **Make Q7 filters narrow each other.** It is small and visibly improves the kid UX.
6. **Language readiness (Q9).** Derive clip keys from IDs, not labels. Parse digits robustly. Localise `PlayTimer`. Mirror the back arrow. Do this before any hi or ar work.
7. **Provider seam in tools (Q10 and Q11).** Do this before the next big content push, so cost and call policy exist before generating hundreds of clips.
8. **Policy decision for audio/online (Q4, Q5).** Decide the privacy and APK-size strategy first (asset packs versus online). The code change is small once decided.

Defer: parameterised variations (Q1) and level locks (Q8) until the above is done.
