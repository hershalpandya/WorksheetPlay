<!-- Raw subagent report from the 2026-12-12 architecture review. Kept as evidence; the curated conclusions are in ../findings.html. Claims here were not all re-verified. -->

# WorksheetPlay architecture review: exploration report

Paths are relative to the worktree root. Java lives in `app/src/main/java/be/hershalpandya/appforkids/` (written `J/`). Scripts in `scripts/` (written `S/`).

## Hot spots (from `git log -150 --name-only`)

`MainActivity.java` is touched in 20 of the last 150 commits. Next are `S/smoke_test.py` (16), `docs/read-aloud.md` (16), `app/build.gradle` (15), `S/release.py` (12), `S/read_aloud.py` (12), `S/game_art.py` (8) and `GameDefinition.java` (7). Content files (games, audio, art) churn constantly but are data. The change pressure is on the screen layer, on read-aloud, and on game-definition shape.

## Ground facts used below

- The app has no network permission and reads everything from bundled assets. The APK assets are `games/*.json`, `audio/<key>.mp3` and `art/*.webp`. (`J/ReadAloudPlayer.java:45,63,124,158`, `J/Pictures.java:26-40`, `J/GameDefinition.java:75-85`. `AndroidManifest.xml` declares no INTERNET use.)
- Each app is a flavor with its own game JSON, audio and strings (ADR 0008). Art in `app/src/main/assets/art` is shared by all apps (`docs/game-art.md`). Game files for the same worksheet differ per flavor (for example `ecrire-et-decouper-les-fractions.json` has different content in the 3 apps).
- Petits Pas has 2492 approved clips (`app/src/petitsPas/assets/audio/manifest.json`) and 135 of them repeat an existing clip's text. Most are retry or instruction sentences, since clip keys are `game-<id>-…`.

---

## Candidate 1: Pull the "play session" out of MainActivity

**Strength: Strong**

**Files:** `J/MainActivity.java:136-185` (onCreate and resume), `:343-356` (show), `:875-920` (openGame, saveProgress, finishRound), `:1081-1087` (startRound), `:1088-1182` (renderRound); `J/PlayTimer.java`; `J/Round.java:8-41`; `J/LocalData.java:393-440`.

**Problem:** MainActivity is 2103 lines. It mixes five things:

1. Screen state machine: the `Screen` enum and `back()`, `:56-103`.
2. Screen builders: `render()` is a 200-line switch, `:383-583`.
3. A hand-rolled widget toolkit: `card`, `button`, `text`, `raised`, `paint`, `placeSpeaker`, `dp`, `:1693-2103`.
4. Child and profile dialogs: `:585-785`.
5. Play session orchestration: which round, which child, timer, when to persist, when to save the best score.

The session rules are not testable without an Activity. Concrete examples:

- `finishRound()` computes `maximum` via `GameRound.maximum(count)` and `timer.seconds(...)`, then calls `LocalData.finishRound` (`:902-920`).
- Leaving a round saves progress only if the timer is running (`:343-356`).
- Rotation restore re-reads progress and resets the timer (`:181-186`).
- `openGame()` decides resume vs. instructions (`:875-889`).
- `ExerciseScoreTest` (201 lines) and `LayoutScreenshotTest` exercise these only through the full Activity (`app/src/testCoverage/...`).

`Round` was already deepened (it hides the mechanic, `Round.java:8`), but the thing that drives a Round still lives in the Activity.

**Solution (plain English):** Give the "play session" its own module. It would own the selected game, the Round, the child, the timer, resume and save-on-leave, and finish and best-score recording. The Activity would ask it for state and tell it about taps. The widget toolkit and the individual screen builders are separate follow-up moves: they can leave the Activity one at a time, and the session module should come first.

**Benefits:**

- Locality: the rules "when do we save, when does the timer run, what counts as a finished best score" sit in one place. Today they are spread over `show()`, `openGame()`, `saveProgress()`, `finishRound()` and `onCreate`.
- Leverage: every later feature (locking Q8, online audio Q4) needs to know "what is the child doing now". They get one module to ask.
- Tests: JVM tests of save, resume and finish with a fake store, instead of screenshot or instrumented tests. Today only `RoundTest` (137 lines) and `LocalDataProgressTest` (125 lines) cover the halves separately.

**Before / after sketch:**

```
BEFORE  MainActivity ──► Round, PlayTimer, LocalData, ReadAloudPlayer, Look, views...   (one 2100-line class)
AFTER   MainActivity (views) ──► PlaySession ──► Round / PlayTimer / results+progress store
        MainActivity keeps: Screen state, view building
```

**ADR conflict:** None. ADR 0004 keeps the "play-loop symbols", not the code structure. ADR 0003 is JVM screenshot tests and would be unaffected.

**Future questions:** Q8 (locking needs a place that answers "may this child open this game"): helps. Q3 and Q6: indirect. Q1: indirect.

---

## Candidate 2: One module for read-aloud clip addressing (keys and texts)

**Strength: Strong**

**Files:** Java: `J/MainActivity.java:1645-1647` (`gameClip`), `:371-376` (retry key by position), `:820-827` (`outOf`: `number-N`, `out-of`), `J/CatalogueFilter.java:97-112` (filter clip slugs), `J/GamePresentation.java:26` (clip regex), `J/ReadAloudSpeakers.java`. Python: `S/release_snapshot.py:54-59` (which clips a game needs), `S/game_format.py:196-211` (clip pattern), `S/automatic_audio_suite.py:30,70,118`, `S/read_aloud_suite.py:206,211` (hard-coded key strings), `S/read_aloud.py:133-186` (manifest check).

**Problem:** The rule "which clip keys and which exact texts does a screen need" is encoded in several places, in two languages, and kept in sync by convention:

- Retry clips are addressed by position: `game-<id>-retry-N` (Java `:375`, Python `release_snapshot.py:59`).
- Filter clips: `year-p1` and `topic-<subject>-<topic>` (`CatalogueFilter.java:102-107`). A parallel list is in the manifest's `required` map.
- Number clips: `number-N` for the score reading (`MainActivity.java:820-827`).

A clip plays only when its key exists **and its text matches exactly** (`ReadAloudPlayer.java:60-68`). So any drift is silent: the 🔊 just vanishes. `canPlay` and the "required" mechanism (`:70-80`) are the guard rails. Two inferred consequences (from reading, not tested):

- Retry hints are keyed by position and not by text. A question variation (Q1) whose retry text differs from the base retry text would have no clip unless it has its own presentation entry.
- 135 of 2492 petitsPas clips have the same text as another clip, but each is a separate mp3, because keys follow the game id.

**Solution (plain English):** Make one module the owner of the "clip addressing" vocabulary: how a game, a filter choice or a number reading names its clips, and what text each must have. Java and Python would both consume that single definition. For example, the definition is a small generated or shared table that the Python tooling produces and the Java reads, or a shared fixture both test suites check against. Whether clips are keyed by id, by text hash, or both would be decided there and nowhere else.

**Benefits:**

- Locality: adding a screen element or a language means changing the addressing in one place. A bug "🔊 missing on the retry hint" is traced in one module.
- Leverage: the same addressing serves the parent-facing release check, `read_aloud.py` generation, the Java UI and the on-device suites.
- Tests: a conformance test replaces today's string-literal expectations in the on-device suites.
- It is the precondition for Q2-style sharing for audio: de-duplicating the 135 same-text clips needs a key scheme that is not tied to the game id.

**Before / after sketch:**

```
BEFORE  MainActivity:"game-"+id+"-title"   release_snapshot.py:f"game-{id}-title"   game_format.py:regex
        CatalogueFilter.clip()             read_aloud_suite.py:"game-compter-…-title"   (4+ copies, kept in sync by hand)
AFTER   Clip addressing  <── MainActivity, CatalogueFilter, release_snapshot, suites, game_format
```

**ADR conflict:** None. `docs/read-aloud.md` (16 touches in the last 150 commits) describes the current scheme and would need updating.

**Future questions:** Q1 (variations get their own audio keys: helps directly); Q2 (audio reuse across games/questions: needs it); Q4 and Q5 (the unit that is fetched or cached is a clip: helps); Q6 (hundreds more clips: de-duplication); Q9 (key slugging must work for non-ASCII labels, see candidate 8).

---

## Candidate 3: An "audio source" seam behind ReadAloudPlayer

**Strength: Worth exploring.** Only one adapter exists today (bundled assets), so the seam is hypothetical until Q4/Q5 are decided; the owner asking about both online storage and local cache makes two.

**Files:** `J/ReadAloudPlayer.java:34-51` (constructor takes an `AssetManager`, reads `audio/manifest.json`), `:60-68` (`available` calls `assets.openFd`), `:113-156` (`playNext` uses `openFd` and `setDataSource(fd, offset, length)`), `:158-160` (path `audio/<key>.mp3`); `J/ReadAloudSpeakers.java:121-130,150-200` (calls `canPlay` synchronously while laying out); `app/build.gradle:76-112` (audio staged into assets per flavor); `S/read_aloud.py:133-186` (manifest approval check).

**Problem:** `ReadAloudPlayer` fuses three concerns:

1. Which clips are approved (the manifest, `:44-51,55-58`).
2. Where the bytes come from (`AssetFileDescriptor`).
3. Playing a queue through `MediaPlayer` and reporting the step.

`available()` is a synchronous, in-process answer used while building views. The `canPlay` check in `speakers.add(...)` decides whether a 🔊 is drawn. Any non-bundled source (online storage, cache) makes "is this clip available right now" asynchronous or uncertain, and this synchronous contract leaks into `ReadAloudSpeakers.refresh`. Integrity also leans on the bundle: the approval sha256 is only checked at build time by Python (`read_aloud.py:164-168`), and the app trusts whatever is in `assets/audio`. An online source would need the app to verify on its own.

**Solution (plain English):** Split "approved clip list" (a lookup) from "audio bytes provider" (asset, cache, remote), with the player consuming only the provider. The first adapter is the bundled assets, which gives identical behaviour today. A second adapter (remote with a local cache) arrives only when Q4/Q5 are decided. Decide first what "available" means when the clip is not yet downloaded.

**Benefits:**

- Locality: network, cache and verification rules live behind one seam. MainActivity (which holds `readAloud` at `:79`) and speakers never learn where audio comes from.
- Leverage: the provider is a real test seam. Today there is no fake player for `ReadAloudPlayer`; `ReadAloudSpeakersTest` (195 lines) works by sitting above it.
- Tests: a fake provider allows testing "clip not downloaded, 🔊 greyed" without the Android MediaPlayer.

**Before / after sketch:**

```
BEFORE  ReadAloudPlayer { AssetManager, manifest JSON, MediaPlayer queue }    (1 module, asset-only)
AFTER   ReadAloudPlayer (queue + MediaPlayer) ──► ClipSource.approved(key,text) / bytes(key)
                                                     ├─ BundledAssets  (today)
                                                     └─ Cached/Remote  (later)
```

**ADR conflict:** None found, but ADR 0001 (single family tablet) and the "app never calls out" stance (`docs/game-art.md`: "The app never calls Gemini and works offline") would need an explicit decision before any remote adapter.

**Future questions:** Q4 and Q5 directly; Q6 (APK size grows with clips: 2492 mp3 files in one flavor today); Q2 (shared clips across flavors); Q10 and Q11 are unaffected, since the app never talks to a provider.

---

## Candidate 4: Persisted results and progress store (split LocalData)

**Strength: Strong**

**Files:** `J/LocalData.java` (454 lines: profiles `:104-176`, results `:178-208,369-440`, progress `:210-328`, recovery `:334-367`, a preference flag `:88-94`); `J/ExerciseProgress.java:130-214`; `J/GameRound.java:74-120` (restore); `J/MatchingRound.java:63-110` (restore); `J/Round.java:20-25`.

**Problem:**

- `LocalData` is three stores in one SharedPreferences file (`children`, `results`, `progress`, `automaticAudio`; `:15-18`). They are kept in one class "so deletion can commit atomically" (`:13`). The class works with raw `JSONObject` trees at every call (`readResults()` re-parses and revalidates the whole store on every `resultStatus`/`result` call; `:193-208,369-391`).
- The best-score rule is buried as a boolean inside `finishRound` (`:414-421`, ADR 0007).
- Validity of a saved place is checked three times: `ExerciseProgress.fromJson` (`:146-214`, including `isPermutation` `:216`), `GameRound.restore` (`:74-120`, re-checks order and permutation `:97-106`) and `MatchingRound.restore`. Variant bounds are hard-coded as `variant > 2` (`ExerciseProgress.java:171`), mirrored in `GameDefinition.java:162,271`.
- `ExerciseProgress` is a union of two mechanics' fields (`matchedPairs`, `selectedPair`, `matchingFeedback` next to `questionIndex`, `questionFeedback`; `:11-27`) built through three overloads of `questions(...)` and two of `matching(...)` (`:69-128`).
- No schema version exists on stored data. Results are keyed `(child, gameId)` with one stored `revision`. A new game revision replaces the old result outright: `old.getInt("revision") != revision` → replace (`:416`). The catalogue just shows « Ancienne version terminée » (`:375`).
- Results written by a future build with new fields would be read by `validGameResult` (`:178-191`) as unreadable if a field changed type, and the recovery path then drops entries (`:334-359`).

**Solution (plain English):**

- Make each store one deep module with its own typed interface: a profiles store, a results store (owns the best-score rule and what a new revision means), and a progress store (owns saved places). Keep one shared commit so deletion stays atomic.
- Make the saved-place module the single place that knows what a valid saved place is, so the rounds' restore code can trust it.
- Put an explicit version on persisted shapes.

**Benefits:**

- Locality: scoring-rule changes (ADR 0007), result history and revision handling concentrate in one module. Today they are spread over `LocalData`, `GameRound.maximum`, `MainActivity.finishRound`, and the display code (`MainActivity.java:787-870`).
- Leverage: Q3 and Q8 both ask "what has this child done" as a query. A typed results interface answers both.
- Tests: the store can be tested through a fake `SharedPreferences`. `LocalDataProgressTest` already exists, so this is cheap to test.

**Before / after sketch:**

```
BEFORE  MainActivity ─► LocalData{children, results JSON, progress JSON, prefs}
        GameRound.restore + MatchingRound.restore + ExerciseProgress.fromJson (3 validators)
AFTER   MainActivity/PlaySession ─► Profiles | Results(bestScore, revision history) | SavedPlace(validated)
                                    └─ shared atomic commit
```

**ADR conflict:** ADR 0007 defines the score rules. This is a restructure, not a change, unless "keep the best across revisions" is decided (Q3).

**Future questions:** Q3 directly (scores across app versions): today a revision bump hides the old score and replacing is the rule, and there is no migration path or version field. Same applicationId and signing key keep the SharedPreferences across APK updates (ADR 0010 requires the family certificate, `config/release-certificate.sha256`). Q8 (locking needs "has the child finished game X at score Y"). Q1 (variants stored per question index; max 2 hard-coded). Q6 (the progress summary loops over every game on every parent-screen render, `MainActivity.java:841-870`, each iteration re-reading and re-validating the JSON stores).

---

## Candidate 5: Catalogue (games + classification + filter + availability) as one module

**Strength: Strong** for Q7 and Q8, which both change exactly this area.

**Files:** `J/CatalogueFilter.java` (136 lines); `J/GameDefinition.java:193-206,333-383` (classification resolution; labels baked at load); `J/Symbols.java:6-48` (subject alias, per-subject symbol); `J/MainActivity.java:954-1080` (`renderFilters`, `filterButton`, `filterChoices`), `:492-518` (catalogue loop), `:1531-1534` (`gamePicture`); `Screen` enum `:56-103` (three filter screens); `app/src/*/assets/classification-v1..v6.json`; `S/game_format.py:42-117` (`AppVocabulary`).

**Problem:**

- Choices are not narrowed by other facets. `options(facet, games, grades)` (`CatalogueFilter.java:77-95`) lists every grade (from `AppProfile.GRADES`) and every subject and topic of every game, whatever the other facets say. `accepts()` (`:63-74`) is the only place the facets combine.
- A topic is a string-encoded pair `"subject\ntopic"` (`:32,70,89,116-134`). If the subject changes, the topic selection is not reset (`with()` `:42-48`).
- Which games appear (`accepts`), which filter choices exist (`options`) and what each choice's button clip key is (`clip`, `buttonClip` `:102-112`) are split across the filter class, `MainActivity.renderFilters` and the game loader.
- The vocabulary version is whitelisted in code: `Integer.valueOf(1)…(6)` (`GameDefinition.java:319-327`), so a new vocabulary version needs a Java edit even though ADR 0008 says "adding an app needs no Java change".
- Nothing models an ordering or prerequisite between games. The catalogue order is the list in `catalogue.json`. No code mentions "unlock", "prerequisite" or "level" (grep over `app/src/main/java`, `scripts/game_format.py` found none).
- Every grade is always offered even when no game exists for it (`:78-82`).

**Solution (plain English):** A deeper "Catalogue" module that takes the games, a filter state and (later) the child's results, and answers: which games are visible, in what order, which are open or locked, and what each facet may still offer given the others. The Activity would render what it returns and send in selection changes. The facet choice encoding would be internal.

**Benefits:**

- Locality: Q7 narrowing and Q8 locking are rule changes inside one module rather than edits across `CatalogueFilter`, the Activity's filter screens and `GameDefinition`.
- Leverage: with hundreds of games (Q6) the same module can page, sort and group.
- Tests: `CatalogueFilterTest` (97 lines) already shows the shape of tests that would grow; extending them is cheap.

**Before / after sketch:**

```
BEFORE  catalogue.json order + GameDefinition.classifications ─► CatalogueFilter.accepts / options
        MainActivity loops: for game: if filter.accepts(game) -> card
AFTER   Catalogue.view(filterState, childResults) -> {visibleGames(order, locked?), choicesPerFacet(narrowed)}
```

**ADR conflict:** None. `docs/classification-contract.md` governs vocabulary and would be consulted.

**Future questions:** Q7 and Q8 directly; Q6 (scale); Q9 (grade labels and the non-ASCII clip slug problem, see candidate 8).

---

## Candidate 6: Game definition: one schema, two validators

**Strength: Worth exploring**

**Files:** `J/GameDefinition.java` (401 lines); `J/GamePresentation.java`; `J/CakeDiagram.java`; `S/game_format.py` (413 lines); `S/release_snapshot.py`; `docs/game-mechanics.md`.

**Problem:**

- The JSON game format has two independent implementations: Python `validate_game` (`game_format.py:119-195`, gating release and draft) and Java `GameDefinition` constructor (`:87-141`, gating runtime). They are not generated from each other. Limits are written twice. For example "one or two variations": `GameDefinition.java:162,271` and the Python `validate_form_positions` (`game_format.py:278-293`). The clip pattern appears in `GamePresentation.java:26` and `game_format.py:210`. The picture regex appears in `GameDefinition.java:61` and `game_format.py:348`.
- A legacy dimension is threaded through everything: `schemaVersion` 1 vs 2 is passed down as `presentationId == null` (`GameDefinition.java:95,126,135,267`; `GamePresentation.java:24`). Schema 1 games have a `legacy` classification lookup (`:343-345`).
- The `Question` class is both the content and its own variation list (`:241-288`): each variation re-parses all fields with an `allowVariations=false` flag (`:248,267`). Nothing stops a variation of a question from having a different answer shape, since `forms()` just returns the list.
- `GameDefinition.loadCatalogue` does I/O, JSON parsing, classification label resolution through `Resources`, and validation in one constructor. `readJson` is static on `GameDefinition` and used by `ReadAloudPlayer.java:46`. That is a utility sitting in the wrong module.

**Solution (plain English):** Treat the game format as one contract with a single source of truth, for example a shared fixture set (valid and invalid JSON samples) that both validators must agree on, so the limits cannot drift. Separately, pull parsing and validation of one game away from the Android `Context`, so it can be tested on a plain JVM. The variation model is part of the same step: a question's "forms" become a first-class thing.

**Benefits:**

- Locality: a new rule (Q1: more than 2 variations per question) is stated once and the two checkers are forced to agree by a shared test.
- Leverage: preview, release, runtime and the answer-key generator all depend on the same contract.
- Tests: JVM-only tests for the Java loader, instead of `WorksheetPresentationTest` (309 lines), which needs the Android resources.

**Before / after sketch:**

```
BEFORE  game.json ─► Python validate_game   (limits: 2 variations, clip regex, art regex)
        game.json ─► Java GameDefinition(...) (limits: 2 variations, clip regex, art regex)   (can drift)
AFTER   game.json ─► shared fixtures/contract ─► both validators run the same cases
```

**ADR conflict:** None.

**Future questions:** Q1 (variation cap of 2 hard-coded in Java twice and in `ExerciseProgress.java:171`, plus Python): this candidate and candidate 4 together. Q2 (picture references already name art by `folder/name`, `GameDefinition.java:61`, and Python checks `approved_art`, so reuse across games already works; but Java does not check existence, `Pictures.java:35-37` returns null silently). Q6 (authoring volume). Q9 (nothing language-specific here; Java reads a text/clip key from the JSON).

---

## Candidate 7: Media providers behind seams in the Python tooling (Gemini)

**Strength: Worth exploring** (one adapter today, but the owner asks about it directly; start with the policy split, which is a pure win even with one adapter).

**Files:** `S/read_aloud.py` (767 lines: URL `:51`, models `:56-57`, synth `:219-269`, batch `:438-575`, transcription `:589-645`, pacing `:97-130`, approval check `:133-186`), `S/game_art.py` (461 lines: model `:29`, `draw :192-226`, approve/check `:336-407`), `S/gemini_limits.py` (176 lines; rate-limit table keyed by Gemini model name `:26-31`), `S/gemini_batch.py` (111 lines, host is hard-coded `:14`), `S/gemini_credentials.py` (29 lines), `S/audio_clip.py`, `S/diagram.py`, `.agents/skills/gemini-calls/SKILL.md`, `tests/test_read_aloud.py`, `tests/test_gemini_limits.py`.

**Problem:**

- Three roles (text-to-speech, speech-to-text/transcription, image generation) are implemented as Gemini-specific code inside two scripts. `read_aloud.py` holds TTS and STT (transcribe uses `generateContent` on a Gemini audio model, `:589-645`) and also owns the request pacing and the model chain (`TTS_CHAIN`, `:102-105`). `game_art.py` has its own pacing copy (`pace_request` `:184`).
- Provider settings live in module globals set once per run: `LANGUAGE` and `SETTINGS` (`read_aloud.py:54-66,86-90`) and `rpm_override`. The code calls this out as a deliberate shortcut (comment `:52-55`).
- The **approved manifest records Gemini's settings** (`model: gemini-3.8-flash-tts`, voice `Kore`, a style line, mp3 bitrate) in each clip, and `check()` rejects any clip whose settings are not one of `voice_settings(...)` (`read_aloud.py:74-83,155-156`). So switching or adding a TTS provider invalidates approval of all 2492 petitsPas clips by construction, and the allowed settings are hard-wired to two Gemini models. The art manifest likewise records `"model": "gemini-3.1-flash-image"` and the prompt per image (`app/src/main/assets/art/manifest.json`).
- Cost and rate policy is Gemini-only: `GEMINI_LIMITS` in `gemini_limits.py:26-31` is a dict keyed by Gemini model names, with `https://aistudio.google.com/rate-limit` hard-coded in an error (`:52`), and usage state stored per Gemini model (`:80-81`).
- The batch path (`gemini_batch.py`) is Gemini Batch API specific. The style line cannot be sent in batch, so batch and live voices are different "settings" (`BATCH_SETTINGS`, `:67-70`). So even within Gemini, a provider quirk leaks into the approval record.
- Credentials: `GEMINI_API_KEY` env var or a macOS Keychain item (`gemini_credentials.py`).

**Solution (plain English):** Give each role (speech synthesis, transcription, image generation) a small interface that returns bytes or text and hides auth, URL, retry, batching and pacing. Gemini would be the first adapter of each. Rate and cost policy would become its own module that any adapter can plug into. The approved-manifest "settings" record would become a provider-neutral description (provider name plus opaque settings) so a new provider is an approved change and not a schema break. Do not add a second provider until one is chosen; one adapter means the seam is only hypothetical.

**Benefits:**

- Locality: the Gemini quirks (batch has no style line, 429 retry, daily budgets) sit with the Gemini adapter and nowhere else.
- Leverage: `read_aloud.py generate`, batch, `transcribe`, `game_art.py`, `diagram.py` and the suites call one interface per role.
- Tests: fake providers allow offline tests of `generate`/`check`/`approve`. Today `tests/test_read_aloud.py` (514 lines) must patch module-level pieces of the Gemini implementation.

**Before / after sketch:**

```
BEFORE  read_aloud.py {TTS+STT+pacing+batch+manifest check}   game_art.py {image+pacing}   gemini_limits {Gemini table}
AFTER   Speech provider | Transcription provider | Image provider   (adapter: Gemini)
        Rate/cost policy (per provider) + provider-neutral approval record in the manifest
```

**ADR conflict:** ADR 0005 (selectable looks with generated pictures) is superseded by ADR 0009. No ADR fixes Gemini as the provider, so none conflicts.

**Future questions:** Q10 (independence from Gemini, any AI provider, rate and cost policy) and Q11 (separate TTS, STT and image providers) directly. Q4 and Q5 (online audio storage needs the clips' provenance to stay valid).

---

## Candidate 8: Language knowledge split between Java strings and Python packs, plus ASCII-only label slugs

**Strength: Speculative.** There is only one RTL or Devanagari adapter missing, and no pack for either yet. This is a readiness finding, not a pain being felt today.

**Files:** `J/LanguageText.java:11-43` (elision letters, `«de»/«d'»`, verb cue), `J/CatalogueFilter.java:102-107` (slug), `J/Symbols.java:6-48` (subject alias), `J/MainActivity.java:1299` (matching board forced LTR), `J/ReadAloudSpeakers.java`; `S/languages.py:12-47`, `S/language_packs/{fr,nl,en}.py`, `S/check_typography.py`, `S/typography.py`, `S/read_aloud.py:54-60` (single global `LANGUAGE`, voice `Kore`); `config/apps.json` (`locale`, `grades`); `app/src/main/AndroidManifest.xml` (`android:supportsRtl="true"`).

**Problem:**

- What the app knows about a language is spread across `strings.xml` keys read by `LanguageText` (`of_name`, `of_name_elided`, `elision_letters`, `verb_cue`) and the Python language packs (names, typography, speech voices and plural rule per locale). They describe the same language in two places.
- `CatalogueFilter.clip` makes a clip key by `toLowerCase(Locale.ROOT).replaceAll("[^a-z0-9]+", "-")` (`:104-106`). For a grade or topic name in Arabic or Devanagari (for example a grade label such as `कक्षा 1`) every non-ASCII run collapses to `-`, so different choices can produce the same key (`year-1` for two labels) or an empty part. The slug is derived from display text, so a translation changes the clip key.
- `LanguageText.of()` handles only the Latin elision case (`:33-37`).
- The matching board forces LTR (`MainActivity.java:1299`). `supportsRtl` is on, and the code uses `setMarginStart` (`:1672`), so the layout uses start/end margins, but nothing is tested for RTL: `LayoutScreenshotTest` / `Device` use fixed sizes (not verified for RTL).
- `read_aloud.py` has one `LANGUAGE`/voice per run (`:54-66`), already routed per app through `languages.speech_for_app` (`languages.py:44-47`). Hindi and Arabic voices need their own `SpeechLanguage` (style line, guard, transcription rules), but the voice name `Kore` is a single global (`:58`).

**Solution (plain English):** Define the "language" once as a record that both sides read (generated into the Android app like `AppProfile`, which already carries `LOCALE` and `GRADES` through `app_registry.java_profile`). Move clip-slug creation off display text, for example onto the stable id of the grade or topic. Add a right-to-left and a Devanagari fixture to the layout tests before adding any real language.

**Benefits:**

- Locality: adding a language is a pack plus an `AppProfile` record, not edits to `LanguageText`, `CatalogueFilter` and strings.
- Tests: a non-Latin fixture catches the slug collision immediately.

**Before / after sketch:**

```
BEFORE  strings.xml (of_name, elision_letters, verb_cue) ─► LanguageText     Python language_packs/*.py   (two sources)
        grade label ─► regex slug ─► clip key
AFTER   one language record generated for both; clip keys from ids, not labels
```

**ADR conflict:** ADR 0008 says every string must be translated per flavor; this is compatible.

**Future questions:** Q9 directly; Q2 and Q6 indirectly; Q11 (separate speech provider per language).

---

## Q1 to Q11 readiness table

| Q                                           | Verdict today                                                                                                                                                                                                                                                                                                                                                                                                | Where the pain sits                                                                                                                                       | Candidates |
| ------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | --------------------------------------------------------------------------------------------------------------------------------------------------------- | ---------- |
| Q1 more variations per question             | Partly ready. A question already has `variations`, but at most 2 (`GameDefinition.java:271`, `ExerciseProgress.java:171`, `game_format.py`); the retry clip is keyed by position (`MainActivity.java:375`)                                                                                                                                                                                                   | validators, saved variant index, clip keys                                                                                                                | 6, 4, 2    |
| Q2 reusing images across games or questions | Mostly ready for pictures. A picture is named `folder/name` and the art is shared across all apps (`GameDefinition.java:61`, `docs/game-art.md`). Audio is not reusable (keys follow the game id; 135 duplicate texts)                                                                                                                                                                                       | audio keys, no usage index of which art is used where, art manifest mixes provenance (prompt, model) with a per-question `asks` and `answer` for diagrams | 2, 6       |
| Q3 scores across app versions               | Partly ready. SharedPreferences survive updates (same applicationId and signing key, ADR 0010), but results are tied to one `revision` and replaced on a new one (`LocalData.java:416`); there is no schema version                                                                                                                                                                                          | results store                                                                                                                                             | 4          |
| Q4 audio from online storage                | Not ready. The app has no network use and `ReadAloudPlayer` takes an `AssetManager` (`:39-41,63,124`)                                                                                                                                                                                                                                                                                                        | audio source, trust and verification                                                                                                                      | 3, 2       |
| Q5 local audio caching                      | Not ready for the same reason; it is the second adapter that makes the seam real                                                                                                                                                                                                                                                                                                                             | audio source                                                                                                                                              | 3          |
| Q6 many more exercises                      | Works but the cost grows linearly. Whole catalogue is loaded at start (`GameDefinition.loadCatalogue`, `MainActivity.java:147`), results and progress are re-parsed from JSON on each query (`LocalData.java:193-208,369-391`), `render()` loops all games for the parent summary (`:841-870`), and `Pictures` caches every decoded bitmap forever (`Pictures.java:24`). APK size scales with per-flavor mp3 | store reads, catalogue, audio size                                                                                                                        | 4, 5, 3    |
| Q7 filters that narrow each other           | Not ready: `options()` ignores the other facets (`CatalogueFilter.java:77-95`) and stale topic is not reset (`:42-48`)                                                                                                                                                                                                                                                                                       | catalogue                                                                                                                                                 | 5          |
| Q8 locking harder levels                    | Not ready: no concept of order or prerequisite; the catalogue is just a list (`catalogue.json`)                                                                                                                                                                                                                                                                                                              | catalogue + results query                                                                                                                                 | 5, 4, 1    |
| Q9 language agnostic, RTL, Devanagari       | Latin-only assumptions in `CatalogueFilter.clip` slug (`:104-106`) and `LanguageText`; board forced LTR (`MainActivity.java:1299`); `supportsRtl=true` already; no RTL tests found                                                                                                                                                                                                                           | language record, slugs                                                                                                                                    | 8, 2       |
| Q10 independence from Gemini                | Not ready: Gemini host, models, rate table and manifest settings are hard-coded (`read_aloud.py:51-60`, `gemini_limits.py:26-31`, `gemini_batch.py:14`)                                                                                                                                                                                                                                                      | tooling                                                                                                                                                   | 7          |
| Q11 separate TTS, STT and image providers   | Not ready: TTS and STT are in the same script and share pacing globals; image is in `game_art.py` with a separate copy of pacing                                                                                                                                                                                                                                                                             | tooling                                                                                                                                                   | 7          |

## Top recommendation

Start with **Candidate 2 (read-aloud clip addressing)**, then **Candidate 4 (results and progress store)**.

**Why 2 first:**

- It is the most scattered concept in the repo (Java and Python, at least four places by hand).
- It sits on the hot path (`docs/read-aloud.md` and `read_aloud.py` are among the most-touched files).
- It is the precondition for four of the owner's questions (Q1 variation audio, Q2 sharing audio, Q4 and Q5 download and cache units).
- It is cheap and has no seam question: it is one module with one set of rules, not a seam waiting for a second adapter.

**Why 4 next:** Q3 and Q8 both need an interface to "what has this child done" that does not exist yet, and the persisted shapes need a version before another release changes them.

**Candidate 1** (play session out of MainActivity) is the best structural investment (MainActivity is the most edited file) and could go first if the owner wants less risk to the UI; it also gives Q8 a home.

**Do not start with Candidate 7** until a second provider is named. With one adapter the seam is hypothetical, but the rate and cost policy split (provider-neutral approval record, per-provider budgets) is safe to do first because it pays back with Gemini alone.

**Not recommended now:** Candidate 8, which is Speculative until a real RTL or Devanagari app exists.
