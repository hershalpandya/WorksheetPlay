# Offline read-aloud clips

New read-aloud clips default to Gemini 3.8 Flash-Lite TTS (`gemini-3.8-flash-lite-tts`) with the
**Kore** voice, which the family chose by ear on 29 November 2026 ([#70](https://github.com/hershalpandya/AppForKids/issues/70)).
Approved Gemini 3.8 Flash TTS recordings can share the bundle with Flash-Lite recordings.
Pass `--model gemini-3.8-flash-tts` to generate with Flash TTS for comparison.
Good French pronunciation matters, not a Belgian accent. `scripts/read_aloud.py` runs on the
maintainer's Mac and sends only the child-facing text, never names or profiles.

Every command takes `--app` (default `APPFORKIDS_APP`, else `petits-pas`) and `--engine`
(default `gemini`, via `SpeechEngine` in `scripts/speech_engine.py`), and works in that app's
language and audio folder. What the script knows about a language (`speech_code`, style line,
voice-instruction guard, transcription prompt, homophones, cross-language look-alikes, and
`risky_alone` words) is one `SpeechLanguage` in its language pack in `scripts/language_packs/`:
Belgian French (`speech_code="fr-FR"`) for Petits Pas, and ready for another app, Flemish Dutch
(`speech_code="nl-NL"`) and Indian English (`speech_code="en-IN"`).
`scripts/languages.py` picks it from the app's locale.
Every TTS call and `gemini-transcribe-1` STT call sends `speech_code` as an API parameter
(`speechConfig.languageCode` on Batch, `speech_config[].language` on live Interactions,
`audioTranscriptionConfig.languageCodes` on `gemini-transcribe-1`; see
[Speech engines](speech-engines.md) and [ADR 0012](adr/0012-speech-language-is-a-parameter.md)),
never left to TTS prompt text (`gemini-3.5-flash-lite` transcription falls back to
`transcribe_prompt`, and unhinted `language-check` omits all language hints).
A clip's approved settings carry its `engine`, `language` and style line, so a clip recorded for
one app does not pass another app's check. The app
itself never calls Gemini: it plays the approved MP3s on the device ([where they are](#where-the-app-finds-a-recording)). The maintainer
read Gemini's API terms as allowing this, since an adult uses the API on their own computer and
only the finished audio ships.

The script uses a **Free-tier-first, Paid-tier-fallback** ladder: for live generation and
transcription it reads `GEMINI_FREE_API_KEY` (or macOS Keychain `GEMINI FREE API KEY`) first, then
falls back to `GEMINI_API_KEY` (or macOS Keychain `GEMINI API KEY`) when Free daily quota is spent
or a `429` reports daily RPD/TPD exhaustion. Any Paid call requires `--max-budget-usd <USD>` (or
`GEMINI_MAX_BUDGET_USD`; pass `0` for Free-only). Batch jobs use the Paid key. See
[Gemini API key setup](customize-your-own-app.md#set-up-a-gemini-api-key) for the macOS Keychain
wizard (`scripts/setup-gemini-keys.sh`) and Windows commands, and
[Gemini cost conservation](gemini-cost-research.md) for the pricing and tier process.

## Which texts get a clip

**P1 to P3:** every text, except the choices and tiles that item A10 of the
[pre-publication checklist](pre-publication-checklist.md) lets stay silent.

**From the fourth grade (P4):** a new game gets no clips, for any of its text. The exception is an
[audio-based game](../GLOSSARY.md#games-and-content), confirmed by the parent in the brief and marked
with [`"audioBased": true`](game-mechanics.md#portable-game-definitions). It gets only the groups the
child must hear: `game_clips.py bind --voice <game-id>:<prompt|choices|tiles|cards>`. Every form needs
at least one complete voiced group of those; basket labels and feedback do not count. Give `--voice`
again for a revision: without it, a changed group goes silent while another group still serves the form.

A new revision keeps the clips whose text did not change. New text gets none, unless an approved clip
of the same game already says it exactly.

These groups are voiced together or not at all, so a missing 🔊 never hints at the answer:

- the choices of one form;
- all tiles of a matching game, over all its variations;
- all cards of a sorting game, over all its variations;
- the basket labels of a sorting game.

So changing one text of a group to one without a clip silences the whole group.

Questions starting « Quelle phrase est » never voice their choices. Before P4, name those forms with
`--silent`; from P4, `bind` leaves their choices out itself. For any other form, `bind` refuses
`--silent` from P4 when every choice has an approved clip, because the check below would fail.

For all other groups, the checks decide like this from P4:

| Clips named in the group                       | Result |
| ---------------------------------------------- | ------ |
| Some texts named, some not                     | Fails  |
| None, and a text has no approved clip          | Passes |
| None, and every text has an approved clip      | Fails  |
| A text on its own, its approved clip not named | Fails  |

A named clip also fails when it is not approved, says another text or is not bundled. An approved
clip found by name that says its text fails too when it is not bundled.

**Moving a game:** from P3 to P4, run `bind`: it keeps the clips of complete groups and of texts that
stand alone. From P4 to P3, the game must meet the P3 rule.

**What the checks cannot prove:**

- The app finds the clips of the title, instructions and story lines by name, as it does the worked
  example's unless the definition names its clip. A changed text and a wrongly changed or deleted
  manifest entry therefore look the same: the text is silent and the check passes.
- When the manifest entry of a text that stands alone is deleted together with its reference, nothing
  is left to compare, so the check passes. The same goes for a whole group. It still fails when that
  leaves a form of an audio-based game without a voiced group.
- Whether silence on purpose is justified. The reviewer of item A10 compares with the previous
  revision, and the pull request lists the silent texts.

[`scripts/clip_rule.py`](../scripts/clip_rule.py) decides; `game_clips.py bind` and
`tests/test_game_assets.py` use it.

## Generate and approve

Set `app` to the registered app ID for the recording, such as `petits-pas`. Use the same ID
and review folder through generation, collection and transcription.

1. Put the clips' keys and exact texts in a JSON file, such as `{"play": "Jouer"}`, and choose a
   durable review folder outside the app's asset directory. For bulk recordings that can wait,
   submit once with the Batch API and collect the same job later:

   ```sh
   uv run --with lameenc python scripts/read_aloud.py batch-submit --app "$app" --max-budget-usd "$budget" texts.json "$review"
   uv run --with lameenc python scripts/read_aloud.py batch-collect --app "$app" "$review"
   ```

   Batch is the default for anything more than a screenful of texts: each text is its own
   request, so there are no cuts to go wrong, and it costs half the live price. On 4 December 2026
   two jobs of 464 and 435 clips each finished within about ten minutes. The default model is
   Flash-Lite TTS; pass `--model gemini-3.8-flash-tts` for the clips Flash-Lite garbles. The review
   folder keeps the job name and texts in `batch.json`: keep it until the clips are approved. Run
   `batch-collect` again while the job is pending; never submit the same folder twice. Exact
   duplicate texts are sent once and copied to each key.

   A Batch row carries the bare text plus `speechConfig.languageCode` and the Kore voice — no
   style line and no `systemInstruction`. (`generateContent` has no style annotation: Flash-Lite TTS
   read a style line placed before the text aloud in 435 of 464 clips, and it rejects a
   `systemInstruction`.) Batch clips are therefore recorded with `"style": ""` and
   `"language": "<speech_code>"` in their settings, in the same Kore voice. Always run both
   `transcribe` and `language-check` on a batch before bundling it.

   [Google's Batch API documentation](https://ai.google.dev/gemini-api/docs/batch-api) gives a
   24-hour target, not a deadline, and a separate quota. Follow the `gemini-calls` skill before
   calling Gemini.

   For an immediate preview, use live generation instead:

   ```sh
   uv run --with lameenc python scripts/read_aloud.py generate --app "$app" --max-budget-usd "$budget" texts.json "$review"
   ```

   Live generation combines up to 600 characters per call and cuts the pauses between texts.
   An ending written with a hyphen is spelled for the voice: « -eau » is sent as « E, A, U », and the
   saved text stays « -eau » ([`word_endings.py`](../scripts/word_endings.py)).
   In French, a whole number ending in 70–79 or 90–99 is sent in Belgian words (« 293 » as « deux
   cent nonante-trois »), live and in batches; the saved text keeps the digits
   ([`french_numbers.py`](../scripts/language_packs/french_numbers.py)). French comparisons read number words up to
   9999 and digits as the same numbers.
   Failed cuts split in halves; a text with an ending, a « … » blank, several sentences, a worked example, or a short `risky_alone`
   word (such as a lone pronoun) is sent alone. When an isolated 1–2 word clip still drifts or fails
   `language-check`, pass `--carrier` (`read_aloud.py generate --carrier ...`) to anchor each word
   behind the pack's `carrier_prefix` (for example « Bonjour, les amis. ») in the same call and
   slice out the target word without falling back to an un-anchored call. Do not
   raise the cap: a 1,468-character batch failed to cut and cost more requests than 600-character
   batches. Live runs start on Free tier (when configured) and fall back to Paid Flex (50% off
   Standard while keeping `speech_metadata.style`; pass `--service-tier standard` for immediate
   latency) once Free quota is exhausted, gated by `--max-budget-usd` (`0` for Free-only).
   `read_aloud.py plan --app "$app" texts.json` shows Free/Paid remaining requests and estimated
   Paid USD cost; live runs pace at 60% of documented RPM
   (<https://aistudio.google.com/docs/rate-limits#current-rate-limits>) and stop at 90% of RPD,
   including retries. `--rpm` overrides the pace. Resume a stopped live run with the same command
   and folder. Both paths write MP3s and `review.json` for approval.

2. Run `uv run python scripts/read_aloud.py transcribe --app "$app" --max-budget-usd "$budget" "$review"`.
   It defaults to `gemini-3.5-flash-lite` (auto-stepping to `gemini-3.8-flash` on daily exhaustion),
   starts on Free tier and falls back to Paid Flex (50% off Standard), sends 8 clips per request,
   saves `transcripts.json` after each, and resumes from it if stopped. For large paid transcription
   runs that can wait, use Paid Batch (50% off, separate quota, one clip per row, so no answer can
   shift to its neighbour):
   `read_aloud.py transcribe-batch-submit --app "$app" --max-budget-usd "$budget" "$review"` and
   `read_aloud.py transcribe-batch-collect --app "$app" "$review"`. It marks words
   that differ from the exact text with `≠` and exits 1 if any differ. Read each difference before
   regenerating: the transcript can flag homophones such as « ses » and « ces », or digits. For
   actual errors, regenerate alone or with `--model gemini-3.8-flash-tts`; Flash-Lite can garble a
   lone short word such as « un ». A transcript that writes digits, such as « 6/8 », does not show
   how the number was read: read the spoken words in the `language-check` transcript. A transcriber
   can also fill the « … » blank of a well-known phrase by itself. When the two hearings disagree on
   whether the missing word is spoken, record the clip again, and have a person listen if they still
   disagree. It also flags with `⏱` a clip more than 6 s longer than its
   text needs: a transcript can leave out extra speech. In
   [#137](https://github.com/hershalpandya/AppForKids/issues/137), 29 clips spoke a style line put
   before their text (« Parle doucement… à un enfant de six ans ») and 7 held a sentence from
   another clip, all with clean transcripts. The generator guards against both before review:
   `generate` and `batch-submit` refuse a text that holds an instruction to the voice (« parle
   doucement », « lis seulement… », « enfant de six ans »), live `generate` re-cuts or retries a
   clip that is too long and stops after a second long reading, and `batch-collect` keeps no
   too-long clip and names it for resubmission. When the parent has delegated listening (30 November 2026), a
   clean transcript is the approval: put `Claude (transcript check delegated by the parent)` in `by`.
   In a [create-game run](../.agents/skills/create-game/SKILL.md), record the independent reviewer as
   the approver (`--by` in step 4) after they review the clip. For manual approvals, have the parent listen to the entire
   file and confirm the text, pronunciation and absence of noise or music.
3. **Run the spoken-language check (required before bundling).** A French-hinted transcriber will
   write « elles » even when the audio says English _else_. Run the unhinted 1-clip check:

   ```sh
   uv run python scripts/read_aloud.py language-check --app "$app" --max-budget-usd "$budget" "$review"
   ```

   (Or `language-check-batch-submit` / `language-check-batch-collect` for bulk Paid runs.) It
   transcribes each clip 1 per request with **no language hint**, verbatim, returning
   `{transcript, language, numbers}`, and flags any clip heard in another language (`🌐`), with a
   number or symbol spoken in another language, with another number than the text's (up to 20; French
   up to 9999; a list heard without commas passes when `numbers` matches the text and accounts for
   every number heard), with a French 70–79 or 90–99 said the way France says it, without one of
   its sentences, or matching a cross-language look-alike in the
   language pack. The transcript writes numbers and symbols as spoken words and `numbers` lists
   each with its language; passing records carry `check: "spoken-words-v2"`. A clip whose text has a
   digit or maths symbol (`[0-9×÷=+−/]`) is refused by `check` without that stamp. To re-check
   only those clips in an app's folder and stamp passes:

   ```sh
   uv run python scripts/read_aloud.py language-check --app "$app" --needs-number-check \
     --state-dir "$state" --record-manifest "$audio/manifest.json" --max-budget-usd "$budget" "$audio"
   ```

   Add `--second-model` to either check (`language-check` or `language-check-batch-collect`, with a
   budget): clips that fail, or get no answer, are heard once more by `gemini-3.8-flash`, whose
   verdict counts. With a Paid budget, more than five of them go to a second Batch job: run the same
   command again to collect it. Until then they stay flagged. The cheap model fails some good clips
   ([audit](read-aloud-audit.md)). « No verdict » means neither model could hear the clip.

   Every answer is saved in the app's `app/src/<flavor>/heard-clips.json`, one line per clip: the
   SHA-256 of the recording, the transcript, the model and the time. `transcribe`,
   `language-check`, their Batch commands and `audit` read it first, so Gemini hears a recording
   once and a clip again only after it is re-recorded. Only the latest answer is kept. Commit the
   file with the clips: `check` refuses a bundled recording without a saved answer. When the check
   itself changes, judge the saved transcripts again instead of paying for new ones; to hear a clip
   again anyway, delete its line.

   Before a release, check every bundled clip of every app. When all of them have a saved answer,
   this scores them at once. Otherwise it queues the new recordings; run it again with the same new
   folder to collect them:

   ```sh
   uv run python scripts/read_aloud.py audit --max-budget-usd 0.60 "$new_folder"
   ```

   Failing keys print with the heard words; re-record exactly those. For a review folder,
   `python3 scripts/game_clips.py doubts "$review"` puts both hearings beside each text that needs
   judgment, and `game_clips.py pick` gathers the best take of each clip from several folders. Apply the app's language review skill
   (_Read-aloud verification_ section) alongside `transcribe` and `language-check`.

4. **Bundle the approved clips.** Use lowercase, hyphen-separated keys. This copies the MP3s into
   the app's `assets/audio/` folder, writes their entries and approvals in `manifest.json` and saves
   the hearings of exactly those recordings:

   ```sh
   uv run python scripts/read_aloud.py bundle --app "$app" --by "$approver" "$review"
   uv run python scripts/read_aloud.py prune-heard --app "$app"
   ```

   It writes nothing when a clip lacks `transcribe`, lacks or fails `language-check`, or would be
   refused by `check`. It does not judge `≠` differences: settle those in the review. A clip of one
   or two words that still fails `language-check` after a clean retake is the exception: enter it in
   `manifest.json` by hand, with `"status": "ambiguous-short-word"` and a `note` in its
   `languageCheck`. Add `--only <key>` (repeatable) for part of a folder, such as a clip that
   someone else approved. Every take that was heard leaves a line in `heard-clips.json`:
   `prune-heard` drops those of recordings the app does not bundle. Run it before committing. A
   review folder keeps its own copy of its hearings, so its clips can still be bundled later.

5. For each clip used by a screen, put its key and exact displayed text in `required` in the same
   manifest. Pass the text's view and that same key to `ReadAloudSpeakers.add`, which puts a 🔊
   beside it only while it shows the approved text. Any text, settings or audio change requires a
   new listen and approval.

6. **Upload the recordings** with `python3 scripts/audio_bundles.py push --app "$app"` once the
   clips are final, and commit the `audio-bundles.json` it updates with `manifest.json` and
   `heard-clips.json`. See [where the recordings live](#where-the-recordings-live).

Run `python3 scripts/read_aloud.py check --app <app-id>` before committing. Gradle runs it for every app build.
The check detects missing approved clips, mismatched approvals, missing or wrong-language
`languageCheck` records, mismatched `settings.language`, clips too long for their text and
sources left in the asset directory. The app reads the approved bundle entirely offline. Its copy of the
manifest holds only each clip's text: the app parses it at every launch, and approvals and settings stay in git.

## Where the recordings live

Git holds `manifest.json`, the approvals and the saved hearings, but no MP3. The recordings are in
the `recordings` pre-release of this repository: one bundle per game (`game-<id>-…` clips) and one
for shared sounds, each named after its content
([ADR 0017](adr/0017-keep-goldens-and-recordings-out-of-git.md)). `audio-bundles.json` in the
flavor folder lists the bundles of that commit with their SHA-256.

| Command (`python3 scripts/audio_bundles.py …`) | What it does                                                                |
| ---------------------------------------------- | --------------------------------------------------------------------------- |
| `pull`                                         | Downloads missing bundles (no account needed) and unpacks the clips         |
| `check`                                        | Without a network: the clips on disk are exactly the manifest's and locked  |
| `push --app <app-id>`                          | Uploads changed bundles with `gh`, verifies them and updates the lock file  |
| `count`                                        | With `gh`: how many of the release's 1,000 files are used (CI warns at 900) |

- Downloads are shared by every checkout on the computer, in `~/.cache/appforkids/recordings`
  (or `$APPFORKIDS_RECORDINGS_DIR`).
- A build accepts clips that are not pushed yet, so you can try them first. The commit hook and CI
  do not.
- A published bundle is never replaced or deleted, so older commits still build. Push when the
  clips are final rather than after each retake.
- `pull` makes `assets/audio/` match the manifest. A recording it would overwrite or delete that no
  locked bundle holds is first copied to `replaced/` in the download folder.
- A fork that uploads to its own releases sets `APPFORKIDS_RECORDINGS_REPOSITORY=owner/name`, on
  the computer and as a repository variable on GitHub, which CI reads.

### After merging main

Two branches that both record change `audio-bundles.json`, always so when both add a shared sound.

1. **Resolve.** In `manifest.json`, `heard-clips.json` and the other files, keep both sides' entries.
   In `audio-bundles.json`, take either side whole (`git checkout --theirs -- <path>`): never edit
   its names or hashes.
2. **`pull`** before committing the merge. It adds the other branch's clips to yours, reading the
   locks of both sides, and says that the lock does not list them all yet.
3. **`push`**, which packs the merged clips into new bundles and rewrites the lock. Stage the lock and
   commit through the hook.

No recording is lost: `push` refuses a manifest clip that is missing from disk, published bundles
stay, and `pull` copies any other recording it would replace to `replaced/`.

## Where the app finds a recording

`GameAudio` answers for every screen which recordings are on the device. It has two sources:

- **`InAppAudio`:** an APK holds every recording and plays them all offline.
- **`PackAudio`:** the version on Google Play holds the shared sounds, every title and the built-in
  games. Each other game's recordings are in its asset pack
  ([Google Play version](release-policy.md#google-play-version)).

Being approved and being on the device are two checks: a clip that is missing now can be there after a
download, so only the app's own files are remembered.

Opening a game whose pack is not there shows a page that downloads it and opens the game when it is
ready. Google Play asks before it uses mobile data. When the sound can't come (no connection, 20
seconds without progress, no space), the page says so aloud and offers a game that is ready. Every
game also works without its sound, from the first question to the score, and can start so at any time,
even while a slow download is on its way. From P3 the child does that alone; before P3 a parent has to
allow it, so a child who can't read is never left with a silent question.

The device keeps the 10 most recently played games, besides the built-in ones. The game being opened
is never removed. Games that are ready have « Prêt sans Internet » on their card. **Espace parents**
shows the space used and has a button that deletes the downloaded sounds. A pack can move, so the app
asks Google Play where each one is at every launch.

## A 🔊 beside each text and button

On the play-loop screens (chooser, catalogue, instructions, round and end of game), each text and
button with an approved clip has its own small 🔊 just after it on the same row
([#75](https://github.com/hershalpandya/AppForKids/issues/75)). It replaced the single « Écouter »
per screen from [#70](https://github.com/hershalpandya/AppForKids/issues/70), after the P1 child
couldn't tell which button was being read. Tapping a 🔊 reads only its own text. The 🔊 sits outside
the button, 8 dp away, and has a 48 dp touch target. Its icon uses the look's muted edge colour
without a raised circle, so it stays easy to find among many labels without dominating the page.
Its accessible name is « Écouter : » followed by what it reads, such as « Écouter : Jouer ».
On the instructions, round and end screens of P3 and later games, each 🔊 stays dimmed
and disabled for the first 15 seconds its text is shown, so the child tries to read first.
A thin ring around the dimmed 🔊 fills clockwise from the top while it waits; when it is full,
the ring goes and the 🔊 can be tapped. The ring has no numbers, and nothing plays when it fills
(#191). One 🔊 does not wait: the one beside the message after a choice can be tapped at once
while « Lecture audio automatique » is on, so the child can hear the message again (#339). With
that setting off, it waits like the others. A parent can turn the wait off in the parents’ area; it
is on by default.

While a clip plays, a ring is drawn around its button, or plain text gets a light highlighter tint
and an underline. Only one clip plays at a time: any tap, on another 🔊 or anywhere else, stops it,
and so do leaving the screen and turning the tablet. Tapping the same 🔊 again starts it over.
Apart from the automatic instructions and feedback below, nothing plays by itself.

Every bundled app text in the table below is listed under `required` in the manifest, so the build
fails if one has no approved clip. Worked examples use `game-<id>-worked-example` and get a 🔊 when
that exact clip is approved. A game's own text without a clip, such as a new worksheet's title, gets
no 🔊. So does a text whose words change away from its clip, such as the P3 board's
« Touche un mot à gauche. » once a word is chosen.

Child names stay on the device. A worksheet can opt in to symbols and approved clips for its game
text through the [worksheet presentation fields](#worksheet-presentation).

| Screen            | Keys                                                                                                                                                                     |
| ----------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| Chooser           | `who-plays`, `ask-parent-to-add-child` (no child yet), `add-child`, `parents-area`                                                                                       |
| Catalogue         | `games`, `no-games` (empty filter), `change-child`, `filters`, each game's title, `clear-filters`                                                                        |
| Filters           | `filters`, `filter-year-<value>`, `filter-subject-<value>`, `filter-topic-<value>` (`all` when none), `clear-filters`, `back-to-catalogue`                               |
| Filter choices    | `year`, `subject` or `topic`; `all-years`, `all-subjects` or `all-topics`; `year-<value>`, `subject-<value>` or `topic-<value>`; `back-to-filters`                       |
| Game card         | `game-done`, `game-previous-done` or `results-unreadable`, after the title; `best-score` and `in-progress` lines, read in parts (below)                                  |
| Instructions      | the game's title, instructions and worked example, `play`, `back-to-catalogue`                                                                                           |
| Round (P1)        | `previous-question` once a question is answered, `next` or `finish` once answered, `back-to-catalogue`                                                                   |
| Earlier question  | `next-question` or `back-to-question`, `previous-question` while there is an earlier one                                                                                 |
| Round (P3)        | `pick-left-word` while no word is chosen, `finish` when done, `back-to-catalogue`                                                                                        |
| Sorting round     | `finish` when done, `back-to-catalogue`; « Touche une carte, puis son panier. » has no clip yet                                                                          |
| Waiting for sound | the game's title; `sound-coming`, `sound-missing`, `sound-no-space` or `sound-mobile-data`; `retry-sound` or `download-sound`; `play-without-sound`; `back-to-catalogue` |
| End of game       | `game-over`, `replay`, `back-to-catalogue`                                                                                                                               |

A score line is read in parts: « Meilleur score » or « En cours », the number, « sur », then the
total, from `best-score`, `in-progress`, `number-0` to `number-40` and `out-of`. « En cours » reads
only the answered count, never the points, at the parent's request (#92). A line whose numbers have
no clip gets no 🔊. The number clips were checked by Gemini transcript rather than by ear, at the
parent's request; `number-1` uses Flash TTS because Flash-Lite garbles a lone « un ».

A game's own clips are keyed `game-<id>-title`, `game-<id>-instructions` and
`game-<id>-worked-example`. A game with a `story` may add `game-<id>-story-intro` and
`game-<id>-story-ending`; each line without an approved clip gets no 🔊.

A filter value is keyed by its lowercase ID (`p1`, `mathematics`). A topic uses its subject and
ID (`mathematics-counting`). A new filter value gets a 🔊 once its clip is recorded and approved.

## Automatic instructions and feedback

Opening the instructions of a P1 or P2 game reads just the instructions once. P3 and later games
do not read their instructions by themselves (#191). Starting the round or moving to the next
question is silent in every year.

After a choice in a question, matching or sorting game, the message on screen is read once, for a
right or a wrong answer, in every school year (#339). This replaces the decision of 29 November
2026 that right answers stay silent. A message with no approved recording stays silent.
The same player handles both automatic audio and 🔊, so clips replace one another. Leaving, turning
the tablet or tapping elsewhere stops playback.

« Lecture audio automatique » in Espace parents starts enabled and is saved on the device.
Turning it off stops all automatic audio and leaves 🔊 available. The written feedback stays
visible in either setting.
The starter games' corrections use `game-<id>-retry-<number>`, numbered from 1 in game order.
The player checks the exact text against the approved clip, so a new worksheet message stays
silent until it has a matching recording.

## Worksheet presentation

A schema 2 game can add an optional `presentation` object to its root, questions or pairs. Each
entry adds a symbol, a clip, or both to the text named by its role. The French text stays visible
and accessible. Existing definitions work without these fields.

| Where       | Roles                                                                                         |
| ----------- | --------------------------------------------------------------------------------------------- |
| Game        | `workedExample`, `completionMessage`                                                          |
| P1 question | `prompt`, `choice-1`, `choice-2`, and so on in JSON order, `correctFeedback`, `retryFeedback` |
| P3 pair     | `left`, `right`, `correctFeedback`, `retryFeedback`                                           |

For example, put this on a question of a game with ID `compter-les-etoiles`.

```json
{
  "presentation": {
    "prompt": { "symbol": "mathematics" },
    "retryFeedback": { "clip": "game-compter-les-etoiles-retry-1" }
  }
}
```

Use a symbol from the app's set (`game`, `mathematics`, `language`, `finish` or `replay`) only
where it helps the child recognise the task or understand its state. For clips, use lowercase
hyphenated keys prefixed with `game-<id>-`, such as `game-<id>-prompt-1`. Keep each clip tied to
the precise displayed text. `python3 scripts/game_clips.py bind --texts "$texts" game.json` writes
the entries that [Which texts get a clip](#which-texts-get-a-clip) calls for and lists the texts still
to record. A 🔊 appears only when the bundled manifest and MP3 match that text.
Recheck any `choice-N` entries if the choice order changes.

The worksheet format allows drafts without recordings. For an agent-led game run, follow the
[create-game skill](../.agents/skills/create-game/SKILL.md) for independent review, and
[Which texts get a clip](#which-texts-get-a-clip) for the required coverage. After clip approval, bundle the MP3 and manifest entry
using [Generate and approve](#generate-and-approve), then rebuild the preview. Approved worksheet
feedback clips take precedence when automatic audio is enabled. Prompts, choices and completion audio
play on tap. On narrow matching boards the 🔊 sits below its tile to leave room for the word.

Game approval happens after the reviewed clips are in the preview APK. The [frozen preview
workflow](parent-handoff.md#validate-and-approve-the-exact-revision) binds the game to those exact
recordings. A replacement recording requires a fresh game preview and approval. Release packaging
uses the recordings saved with the selected approval.
