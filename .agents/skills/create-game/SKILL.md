---
name: create-game
description: Create AppForKids games or series from worksheets or researched topics, improve games from feedback, or move games between school years.
---

# Create a game

## 1. Resolve the request and get Go

Work on Petits Pas only. The Dutch and English apps are retired
([ADR 0018](../../../docs/adr/0018-retire-the-dutch-and-english-apps.md)), and `proef-app` is a test
app that gets no games. If a request targets any other app, say so and stop there.

Keep kickoff read-only. Read the supplied pages, feedback or existing games and resolve the app(s),
school year(s), mode, topic and learning goal. Reuse answers already given. Identify the source
language from the material when clear. Resolve the target app independently of the source language.

Use [worksheet intake](../../../scripts/worksheet_intake.py) for each app and grade. Pass UTF-8 JSON
on stdin with `sourceLanguage`, `targetApp`, `grade` and `learningGoal`, using `null` for unresolved fields.
Set `adaptationRequested` to true when the parent requests adaptation. For a port (paused until a second app ships), record the
original game and its language in the source review. The registry currently has same-language
worksheet routes, so use a target-language adaptation brief as the source for the new intake.
Translate the teaching goal into that brief and record how the activity changes for the new app.
A raw worksheet still uses its actual source language. Use the returned
field issues and options to resolve missing choices. For existing drafts, start from saved
intake and locate the app and game ID with the [private draft tools](../../../docs/worksheet-drafts.md).
Explain unsupported routes using the intake result and settle scope before promising a draft.

Ask one round of clickable questions for unresolved choices, with recommended defaults. Include
source pages, existing game identities, destination grades or ambiguous curriculum choices when
they affect the run. Use a single bundled question if the interface limits the number of questions.
Draft the **delegation plan** (see [Orchestration](#orchestration)) and show it with your questions,
as a short table: the tasks this run breaks into, each with its tier and whether it runs in parallel.
State the agreed scope and wait for Go or an explicit instruction to start. Go accepts the defaults
and the delegation plan you stated. A Go already given for this game scope through the
pickup-issue skill counts, and that run's delegation plan covers this one. After Go, own the
work through merge and resolve ordinary choices through research and reviews. Go authorizes the
media plan within the 2 USD Gemini cap for this game run.

## Orchestration

You are the **orchestrator** for sections 2–6. Before dispatching the first subagent, read
[Delegate in orchestrate](../orchestrate/SKILL.md#3-delegate) and follow
it: the models and effort for each tier, and how to delegate, escalate and assimilate. In a game run
the tiers take:

| Tier             | Game tasks                                                                                                                                                                   |
| ---------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Low**          | Inventory the displayed text and clip keys, find reusable art and clips, run the deterministic checks and the layout check, read logs and CI output                          |
| **Medium**       | Gather sources, draft one game from a settled brief, every review in steps 3–5, generate pictures and recordings, check a game's playthrough evidence against its answer key |
| **Orchestrator** | Scope, the teaching sequence and split across parts, settling unsupported claims and review findings, the shared files, recording approvals, the merge                       |

- **Parallel by game.** Drafts and content reviews of separate games run in parallel. The files games
  share (catalogue, audio and art manifests, `audio-bundles.json`, `starter-approvals.json`) have one
  writer: you.
- **One at a time.** Emulator tasks take turns on the device lock. Tasks that call Gemini run one
  after another, each briefed with the budget left under the run's cap and reporting what it spent.
- **Independent reviews.** Each reviewer is a fresh subagent that did not write or make what it
  reviews.
- **Early CI.** Commit and push shared drawing code (`scripts/diagram*.py`, `clay.py`) and its
  pictures as soon as they pass locally, and open a draft PR so CI runs while you continue. Linux
  rounds differently from the Mac, so a picture can fail only there.
- **Your window is the largest cost.** Over half of a run's price is the orchestrator re-reading its
  own context on every call. Let the subagent that needs a doc read it; read the verdicts and findings of a
  report, not its evidence; send long command output to a file and read its last lines; and use the
  committed scripts instead of writing your own.
- **Small briefs.** Give each low-tier agent one game: Haiku costs five times as much per token once
  its prompt passes 100,000 tokens. Send a re-review the changed lines and the finding, in a new
  agent, rather than resuming one with a long history.
- **Private material.** Brief subagents with private workspace paths, and have them write drafts and
  evidence there.

## 2. Research and draft for the selected mode

| Mode               | Work                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                           |
| ------------------ | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| New game or series | Read each supplied JPG, PNG or PDF and record page and item references in the source review. With no worksheet, research the topic online at the target year in the app's curriculum. Set aside unreadable items and record the reason.                                                                                                                                                                                                                                                                                                                                                                                                                        |
| Improve            | Trace the parent or child feedback back to the original worksheet material. Find similar exercises online for that year and use them to check the revision. Rewrite any form that still matches a page item. Keep the app and game ID and increment the revision.                                                                                                                                                                                                                                                                                                                                                                                              |
| Port (paused)      | Only once a second app ships. Start independent drafts for it from Petits Pas. Adapt meaning, terminology and level to the local curriculum. Reuse the same pictures and omit material that has no equivalent in the target language. Verify that every retained activity still tests the intended skill.                                                                                                                                                                                                                                                                                                                                                      |
| Move between years | Map existing IDs to destination years and part numbers. Update year, titles, series order and catalogue placement as needed. When a game listed in the app's `play-packs.json` moves, or a year gets its first game or loses its last, update that list so each year with games has exactly one built-in game: the build stops otherwise. Keep every game and its ID, and increment each changed revision. Resolve intake for the destination grade. The private revise command uses the grade saved in the original intake. For a moved private draft, save the new revision under a separate private root with the new intake and keep the original history. |

Use the language review skill and other review requirements returned by intake. Check the
target app's level guidance and curriculum.

| App            | Level guidance and curriculum                                                                                                     |
| -------------- | --------------------------------------------------------------------------------------------------------------------------------- |
| Petits Pas     | [French level guidance](../../../docs/french-level-guidance.md) and FWB référentiels                                              |
| A Dutch app    | [Flemish level guidance](../../../docs/flemish-level-guidance.md) and Flemish minimumdoelen and leerplannen                       |
| An English app | [Indian English level guidance](../../../docs/indian-english-level-guidance.md) and CBSE and NCERT frameworks and class materials |

For online research, use primary sources where available and record each claim with its URL. Have
a medium-tier subagent gather the sources. Resolve unsupported claims before drafting
questions. Record the resolved intake, exercises and sources in the private source review, with the
curriculum source and year-level guidance under **Grade guidance**. Keep raw worksheets, identifying
details, working drafts and review evidence in the private workspace. Publish only original or
releasable game content and references that contain no private information.

**Rewrite from photos.** This applies in every mode. A worksheet in any form (photo, scan, PDF,
screenshot or an attachment to feedback) is a prompt, never a source of text. Take from it only
the skill, the year level and the kinds of task; its page and item references stay in the private
source review. Write everything the game shows or says new: instructions, questions, sentences,
word lists, numbers, answers and distractors, stories, and the descriptions and prompts for
pictures and recordings. A form **matches** a page item when it keeps that item's wording,
sentence pattern, numbers, word list or context. Give each covered page item a different context,
different numbers or words and your own wording, and record per game, in the source review, each
covered page item with one line on how the new form differs. Ports and moves carry the source
game's text, so rewrite any form there that matches a page item. See
[content provenance](../../../docs/content-provenance.md) for why.

Have each drafter read the [game mechanics](../../../docs/game-mechanics.md), [classification contract](../../../docs/classification-contract.md),
[visual direction](../../../docs/proposed-visual-direction.md) and the app's level guidance, and
author schema 2 definitions with each applicable reviewed subject and topic. Follow [conjugation games](../../../docs/conjugation-games.md)
for verb practice and the [feedback wording rules](../../../docs/feedback-wording.md) for all feedback.

- Teach first, then practise. For a series, default to parts 1–5 with about 12 questions per part,
  spread across grades by difficulty. Begin with explanations and worked examples that link
  methods, such as equal plates of chocolates leading to a times table. Introduce word problems
  with a picture and revisit them later with text alone.
- Ask an explicit question in every prompt. Teach unfamiliar words earlier or gloss them in
  context. Show a new verb form's link to its infinitive before asking the child to recognise it.
- Vary the task for each concept. Use fill-the-gap, picture-to-answer, matching or a verb table
  with a gap through the supported mechanics. Use [sorting](../../../docs/game-mechanics.md#sorting)
  when the child puts each item into one of two or three groups (masculine or feminine, odd or
  even, living or not).
- Give each game a short snail `story`: an `intro` the clay snail tells before play and an `ending`
  after it, tied to the task and written to the [story-line rules](../../../docs/feedback-wording.md#story-lines).
  Its lines go through the language review with the rest of the game; recordings for them are
  optional.
- Give every question at least three forms with different wording. Tap-to-choose questions may have
  five: when the topic has enough values (times, sums), recommend five forms from P2 up in the
  kickoff questions. For tap-to-choose, write the base
  question and two to four variations, with equivalent skill and difficulty. For matching, provide the
  base set and two equally sized `pairVariations` sets with different words. For sorting, provide
  two to four `itemVariations` sets with as many items, sorted into the same baskets. The engine picks
  forms at random for each new round, per question or per set. Shuffle question order only
  when questions stand alone. Check answer positions across forms and use picture descriptions
  that keep the answer hidden.

## 3. Review the content and media plan

Dispatch independent fresh-context medium-tier agents in parallel. Give them the draft, its
sources, target year and proposed pictures and recordings. Keep worksheet pages and page items in
the private workspace when you pass them on.

- **Language and grade fit.** Apply the target app's language review skill to every form, tile,
  choice, hint and piece of feedback. Review reading load and progression against year guidance.
- **Subject and answers.** Check every answer, distractor, explanation and variation against cited
  sources. Add a phonetics and reading pedagogy reviewer when the game teaches syllables or sounds.
- **Rewritten, not copied.** For any game whose source or history includes a worksheet, give this
  reviewer the page items it covers and the source review's per-item lines. Apply the **matches**
  test from _Rewrite from photos_ to every form, choice, tile, story line and picture or recording
  prompt, and REJECT any that matches.
- **Sound-alikes.** Read every text as the voice will say it and list each phrase a child could hear
  as another, such as « cette heure » as « sept heures ». Apply the _Read-aloud verification_
  section of the app's language review skill to the text now, while a rewrite costs no recording.
  Reword a sentence that starts with a « … » blank: the voice may fill it in.
- **Picture plan.** Check the proposed card and question pictures for teaching fit, age
  appropriateness, accessibility and accidental answer clues.

Ask each reviewer for APPROVE or REJECT and specific findings. Resolve all blocking findings and
get the affected evidence reviewed again. Record reviewer names, verdicts and dispositions in the
source review, including the **Language review** section. This is the approval gate for making
pictures and recordings. Keep any later approvals tied to the exact assets and fingerprint.

## 4. Make the media

Settle in this order: texts and layout, recordings, checklists and code review, then the emulator.
A text changed after recording costs new clips and a new review; one changed after the play costs a
replay too.

Before any Gemini call for pictures, generation or transcription, follow the gemini-calls skill
and estimate the spend. Prefer free options and reuse approved assets. Cap total Gemini spend at
**2 USD per run**, including retries. Track cumulative spend and keep each call within the remaining cap.

1. **Pictures.** Give every game a card picture at `games/<game-id>.webp`. Reuse suitable approved
   art, including the original picture for a port. For new clay art, use `scripts/game_art.py card`
   with a short English description. Add pictures to questions where they help. Use
   [code-drawn diagrams](../../../docs/diagrams.md) and `scripts/diagram.py verify` for what the
   child measures, counts or reads off a scale. For other pictures, prefer existing assets or
   [OpenMoji](../../../docs/symbols.md) rasterized to WebP with its source and license in the art review record,
   then use `scripts/game_art.py` where needed.
   Have a medium-tier picture reviewer inspect the actual files with their questions and answers.
   Apply the [diagram review brief](diagram-review.md) where applicable. Record the approval and
   bundle reviewed WebPs with the [art manifest workflow](../../../docs/game-art.md#draw-and-approve-pictures).
2. **Layout, before recording.** Run the [layout check](../../../docs/quality-practices.md#game-layout-check)
   on every draft, on the computer. It draws every form with the 🔊 buttons and the wrong-answer hint
   showing. Fix every fault, usually by shortening a choice that wraps, and read its report for line
   breaks that split a time or a number from its unit. Have changed texts reviewed again as in
   [section 3](#3-review-the-content-and-media-plan). Done when the check passes on every draft and no text is waiting for a change.
3. **Record.** Give every displayed text its clip key and list the ones to record:

   ```sh
   python3 scripts/game_clips.py bind --texts "$texts" part*/game.json
   ```

   It covers every form with its choices, tiles, cards and feedback, and keeps the game's own
   approved clips where the text matches exactly. A game can bind only clips named `game-<id>-…`, so
   a line it shares with another game gets its own recording. Name what the checklist's A10 lets stay
   silent with `--silent <game-id>:3b`. Then follow
   [read-aloud](../../../docs/read-aloud.md#generate-and-approve): `batch-submit` and `batch-collect`,
   then both hearings side by side as Batch jobs, `transcribe-batch-submit` and
   `language-check-batch-submit`, the latter collected with `--second-model`. A job takes about ten
   minutes; collect again when it is ready. Live hearings wait on the per-minute limit, for hours
   above a few dozen clips, so keep them for five clips or fewer.

4. **Retake once.** `python3 scripts/game_clips.py doubts --texts "$retakes" "$review"` lists the
   clips whose hearings differ from the text and saves them to record again. Add `--exact` when the
   game teaches endings or agreement: the tools read « petit » and « petite » as the same word. Take
   out of `$retakes` the differences that only spell the same sound another way, then record the
   rest, for the whole run in one batch, with the stronger voice model
   (`--model gemini-3.8-flash-tts`), two takes each in two folders, and hear those by Batch too.
   `game_clips.py pick --texts "$texts" "$final" "$review" "$take1" "$take2"` gathers the best take of
   each clip with its hearings. A clip that still fails gets other words, reviewed again as in
   [section 3](#3-review-the-content-and-media-plan), or stays silent where A10 allows it.
5. **Review and bundle the recordings.** Give an independent reviewer the `doubts` list of the final
   folder, the folder itself, any timing flags and the app's language review skill (_Read-aloud
   verification_ section). They judge every listed clip and read the rest of the transcripts beside
   their texts. Record the approving agent in the source review. Bundle the approved clips with
   `read_aloud.py bundle --by`, naming that agent.

## 5. Finish the change, then play each game once

1. **Bundle.** Save each definition with its clip references as a new revision with the private draft
   command once its assets are bundled, confirm the answer key it writes against the game, and run the
   layout check on it again. Add the definitions to
   the target flavor's catalogue and record their digests (the SHA-256 from `release.receipt(game)`) in
   `starter-approvals.json`. Verify with
   `python3 scripts/release.py package-catalogue --app "$app_id" --with-media "$output"`. Keep the
   prior private revisions and approval snapshots.
   Then, before the PR opens, upload the new recordings with
   `python3 scripts/audio_bundles.py push --app "$app_id"` and commit the `audio-bundles.json` it
   updates with the audio manifest: the MP3s are not in git, so CI and every other checkout get them
   only from [that release](../../../docs/read-aloud.md#where-the-recordings-live). Push again after
   a later retake, before pushing the commit. A published bundle is never deleted, so push only
   reviewed clips.
   For Google Play the new game gets its own asset pack from the catalogue, with nothing to add. Only
   two cases need a choice ([Google Play version](../../../docs/release-policy.md#google-play-version)):
   the first game of a school year becomes that year's built-in game, and at 90 packs the build
   warns that games of a series must be grouped. `python3 scripts/play_packs.py names --app "$app_id"`
   checks both, for an app that has a `play-packs.json`.
   A new game adds no golden picture and no fingerprint: the screenshot tests draw two fixed test
   games, and the [game layout check](../../../docs/quality-practices.md#game-layout-check) covers the
   new game. Leave `screenshot-fingerprints.txt` alone unless the app's own screens change.
2. **Checklists.** Run sections 1 to 5 of the
   [pre-publication checklist](../../../docs/pre-publication-checklist.md), with its
   [maths](../../../docs/pre-publication-checklist-maths.md) or
   [French](../../../docs/pre-publication-checklist-french.md) list, on every game: the scripts first,
   then one low-tier agent per game for the items left. Fix each REJECT.
3. **PR and code review.** Merge the latest `origin/main`. If another game changed
   `audio-bundles.json` or the shared sounds, follow
   [after merging main](../../../docs/read-aloud.md#after-merging-main): resolve, `pull`, then `push`.
   Commit through the hook, and open the PR
   with the pr skill and the `enhancement` label, so new games appear under **New features & games**
   in release notes. CI runs while you continue. Run code-review, and give the Standards reviewer the
   two extra files that [pickup-issue](../pickup-issue/SKILL.md#3-review-and-test) names. When the PR adds only games, media
   and catalogue entries, its Spec review is part of _Approve_ below: run the Standards review alone here.
4. **Play each game once,** when no text, clip or finding is waiting for a change. Push the
   commit and play every game in full
   [on GitHub Actions](../../../docs/quality-practices.md#on-github-actions), all in one run: each game
   gets its own machine, so a series takes as long as its slowest game. The
   [game player](../../../docs/quality-practices.md#game-player) opens each game through its normal
   entry point, muted and offline, and taps every 🔊, with a wrong try on every question, the story,
   the completion screen and replay. Wait for the run with one background command. Then have one
   medium-tier agent per game check `result.json` against the final answer key and look at every
   screenshot for picture legibility, the title, card, year and classification. For moves, check the
   old and new year filters on the laptop's emulator and confirm every moved ID is still present
   exactly once. When Actions is unavailable, play on the laptop's emulator inside
   `scripts/test-devices.sh locked -- …`. This pass is the proof that the
   finished app opens each game, scores it and plays the right recordings. Answer the checklist's A22,
   A76 and sections 6 to 8 from its evidence.
   For an app with a `play-packs.json`, also prove that the new game plays from its downloaded pack:
   run `play_sounds_suite.py` with its ID ([downloaded sounds](../testing/SKILL.md#downloaded-sounds)).
   The Actions run plays the APK, which holds every recording. Skip this for a built-in game, one that
   `play-packs.json` lists: it has no pack, and the suite refuses its ID.
5. **After a late fix, replay what changed.** Collect every fix first. Save and review the new
   revision, run the layout check, then replay only the changed questions and forms (`questions`,
   `forms`; one game per run), which also takes the game from start to finish. Play the whole game again only when the
   fix touches every question. When `main` moves after the play, the play stands unless the merge
   changes app code (`app/src/main`, Gradle files) or these games' own files; then replay one form of
   each game.
6. **Approve.** Prepare [review evidence](../../../docs/worksheet-drafts.md#review-before-each-preview)
   for the exact revision and take its snapshot:

   ```bash
   scripts/test-devices.sh locked -- bash scripts/preview-worksheet.sh \
     --review "$review_path" --snapshot "$snapshot_path" --build "$draft_path"
   ```

   Use a new private snapshot path and matching evidence for each revision. Record the playthrough,
   any replays and the exact fingerprint. Have a fresh reviewer approve the final fingerprint with the
   source review, answer key, layout report and media and emulator evidence, cover all forms, and,
   when the code review left it here, answer the Spec review's brief: what the agreed scope asks that is
   missing, partial, wrong or extra. Record the reviewer and approve the frozen revision with
   `python3 scripts/release.py approve --app "$app_id" --store "$approval_store" --fingerprint "$fingerprint" "$snapshot_path"`.
   Keep the approval store private.

## 6. Merge

Confirm every game has at least three forms per question, a card picture and approved read-aloud including
choices (silent only as A10 allows); all review blockers are fixed and every review has approved; the layout check
passes and the muted playthrough of every game is complete. Follow testing through green CI on the merge
candidate. When the run adds only games, media and catalogue entries, leave `installed_suites.py`,
the full two-seed `npm test` and `lint:android` to CI: beside an emulator they take up to an hour on
the laptop. Test on the family tablet only if the parent asks. Main CI builds the signed
family APK. Leave `v*` tags and tablet installation outside the run; see `docs/release-policy.md`.

**Log the cost.** Before the merge, follow [Log the cost](../orchestrate/SKILL.md#4-finish) and
add to the same comment the Gemini spend against the cap, by kind (pictures, recordings, checks), and
the time spent on emulator play, recording and reviews. Post it on the issue the run came from, or on
the PR when there is none. When pickup-issue started this run, one comment covers both.

**Improve this skill, briefly.** As the last change before the merge, look back over the run once: what
the parent had to correct, what was redone, and what took longest. Put a **clear win** into this skill
in the same PR. A win is clear when all of these hold:

- This run showed the cause and that the change works, so it needs no further test or research.
- It is a small edit: sharpen or replace an existing line before adding one.
- It holds for every mode, app, school year and game type here, or names the case it is for.
- Every review, check, approval and spending cap stays as strong as it was.

This is a by-product of the run: one pass from what you already know, two edits at most. Have the
code-review Standards reviewer check the edit against this list, and let CI pass on it. List the
parent's corrections in the PR, including when there were none, with each promising idea that is not a
clear win on one line. When nothing qualifies, say so and leave the skill as it is.

Merge when the reviews and CI are green and confirm the merge.

**Clean up.** Follow [Clean up](../orchestrate/SKILL.md#4-finish) and the repo's [cleanup settings](../../../docs/agents/delivery.md#cleanup). In the private workspace, delete
only what this run made and can make again: superseded renders, preview builds and screenshots of
earlier revisions. Keep the source reviews, revisions, answer keys, approval snapshots, approved
clips with their transcripts, and the final playthrough's evidence.

Report the PR, the games and revisions, which tier and model did which task, the evidence for each
completion item, and what you cleaned up or kept.
