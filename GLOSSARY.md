# Glossary

Terms used in code, tests, issues and docs. Use these words; flag any new term that a decision
depends on.

## Apps and builds

- **AppForKids** — this repository: the framework (shared engine, tools and docs) that builds the
  apps. Not an app itself.
- **App** — one installable learning app for one language and school system, identified by its _app ID_ (for example `petits-pas`).
- **Test app** — an app marked `testOnly` in the registry: built and checked in CI, never published,
  with no recordings. `proef-app` is one, in Flemish Dutch
  ([ADR 0018](docs/adr/0018-retire-the-dutch-and-english-apps.md)).
- **Publisher** — the person or organisation responsible for a distributed app, including its display name, signing key and published privacy policy.
- **Registry** — `config/apps.json`: the list of apps and routes. The only source of an app's
  identity; read through `scripts/app_registry.py`.
- **App profile** — one registry entry: app ID, name, application ID, locale, school system,
  grades and draft grades. Android gets it as the generated `AppProfile` class.
- **Application ID** — the Android package an app installs under. Fixed once a family has the app
  installed; changing it breaks in-place updates.
- **Flavor** — the Android product flavor that builds one app, named after the app ID in camelCase
  (`petitsPas`). Its folder, `app/src/<flavor>/`, holds everything specific to that app.
- **Shared engine** — `app/src/main/`: code, layouts, clay art and symbols used by every app. It
  holds no text a child or parent reads.
- **Build type** — `release` (family), `debug` (_preview_, `.preview` suffix) or `coverage`
  (instrumented, `.coverage` suffix). Combined with a flavor to make a variant such as
  `petitsPasDebug`.
- **Grade** — a school year as the app's school system names it (`P1`, `Leerjaar 1`, `Class 1`).
- **Draft grades** — the grades for which an app accepts new worksheet drafts.
- **Route** — a registry rule saying which app a worksheet in a given source language goes to,
  whether it needs adaptation, and which reviews it needs.

## Games and content

- **Game** — one playable activity, defined by a JSON _game definition_ in the portable format.
- **Mechanic** — the kind of interaction a game uses: tap-to-choose, matching or sorting.
  Mechanics belong to the shared engine; games belong to an app.
- **Audio-based game** — a game where the child must hear something to answer, such as telling sounds
  apart. From P4 it is the only kind of new game that gets **read-aloud clips**, and only those needed
  to answer; the parent confirms it in the game's brief.
- **Sorting** — the mechanic where the child taps an item, then the _basket_ it belongs in (two or
  three baskets, such as « moins de 5 » and « 5 ou plus »). A wrong basket keeps the item chosen.
- **Round** — one play of one game, whatever its mechanic: questions (`GameRound`), or a board of
  pairs or items to sort (`BoardRound`). A round scores itself and turns into the _saved place_
  (`ExerciseProgress`) a child resumes from, after a rotation or from the catalogue.
- **Play session** — one child's play of one game (`PlaySession`): the _round_, its play time and
  the question being reviewed. The only writer of saved places and results; a game finishes on its
  last answer ([ADR 0014](docs/adr/0014-play-session-owns-saving.md)).
- **Review** — looking back at an earlier question of the round in play, view-only: its right
  answer is marked and nothing can be changed.
- **Board round** — what a matching round and a sorting round share (`BoardRound`): _tiles_ (a
  pair's left word, or an item to sort) chosen one at a time and tried until done, each scored by
  its tries. Its saved fields keep matching's JSON names (`matchedPairs`, `selectedPair`,
  `matchingFeedback`) so older saved places still load.
- **Story** — a game's optional `intro` and `ending` lines told by the clay snail, before and after
  play. It frames the task, has no name for the snail and promises no reward. Same in every app.
- **Catalogue** — the games bundled in an app, listed in `assets/games/catalogue.json`.
- **Series** — an optional ordered group of related games in `assets/series.json`, shown as a
  folder card in the catalogue that opens a flat Series screen listing its games.
- **Starter** — a game bundled with a fresh install; approved in `starter-approvals.json`.
- **Classification** — a game's subject and topics, chosen from an approved, versioned
  _vocabulary_ (`classification-v<n>.json`).
- **Language subject** — the subject ID `language`: the app's own language (« Français »,
  « Nederlands »), whatever the app. Petits Pas's frozen vocabularies call it `french`.
- **Built-in game** — a game whose read-aloud clips always ship inside the Google Play base app. Not the
  same as a _starter_ ([ADR 0016](docs/adr/0016-deliver-audio-with-play-asset-packs.md)).
- **Asset pack** — one game's read-aloud clips as Google Play downloads them. `scripts/play_packs.py`
  makes one for each game that is not built in.
- **Audio bundle** — one game's read-aloud clips, or the shared ones, as a file in GitHub Releases
  ([ADR 0017](docs/adr/0017-keep-goldens-and-recordings-out-of-git.md)). Not an Android App Bundle.
- **Read-aloud clip** — a verified recording of one piece of on-screen text. An APK holds all
  of them; in the Google Play version most are in an **Asset pack**.
- **Sound indicator** — the small sign of how an open game's **Asset pack** download is going:
  downloading, downloaded, or why it is waiting. It is on the instructions screen, which a plan may
  call the opening screen, and in the round. Nothing shows when the sound was already there.
- **Speech engine** — a pluggable synthesis and transcription backend behind the `SpeechEngine`
  contract (`scripts/speech_engine.py`), initialized from each app's `SpeechLanguage.speech_code`.
  Gemini is the first engine; self-hosted models (such as Qwen TTS) fit the same seam.
- **Language check** — the unhinted, verbatim 1-clip spoken-language check
  (`read_aloud.py language-check`) that verifies each clip's spoken pronunciation matches the app's
  `primary_language` and avoids cross-language look-alikes before bundling (`approval.languageCheck`).
- **Carrier phrase** — a short natural phrase (`SpeechLanguage.carrier_prefix`) prepended in
  `generate --carrier` to anchor stubborn lone words in the target language before slicing out only
  the trailing target clip without falling back to an un-anchored call.
- **Ambiguous short word** — a guarded `approval.languageCheck.status = "ambiguous-short-word"`
  exception limited to `<= 2` word clips recorded with `settings.language == speech_code` whose
  hinted transcription passes after `--carrier` and whose unhinted language tag remains ambiguous.
- **Speech language** — what read-aloud knows about one language: its engine `speech_code`, style
  line, voice-instruction guard, transcription rules, homophones, look-alikes, and `risky_alone`
  words. Part of its language pack.
- **Language** — what the tools know about one language: the names a parent may give it, its
  typography check, its speech languages by regional locale and its plural rule. Found through
  `scripts/languages.py`.
- **Language pack** — one language's module in `scripts/language_packs/` (`fr.py`, `nl.py`,
  `en.py`), holding all of its **Language**. Adding a language is a new pack.
- **Look** — the app's one colour palette, button shape and clay art, Pâte à modeler
  ([ADR 0009](docs/adr/0009-retire-selectable-looks.md)). Parents no longer choose it.

## Drafting and release

- **Worksheet** — the school material a parent provides; the source for a game.
- **Intake** — the resolved request for one worksheet: app, grade, route and source language.
- **Draft** — one app's private, unreleased game, kept outside the checkout.
- **Revision** — one saved version of a draft: game definition, source review, answer key and
  manifest. Never edited after saving; a correction is a new revision.
- **Source review** — the reviewer's notes for a revision, including its grade guidance and
  language review.
- **Answer key** — the readable record of every question, its answer and feedback, generated from
  the game definition.
- **Preview** — the `debug` build used to play a draft on the tablet before approval.
- **Approval** — the parent's sign-off on one exact revision; saves a snapshot of it.
- **Release** — a signed APK built from approved revisions.
