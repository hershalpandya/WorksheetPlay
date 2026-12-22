---
name: create-game
description: Create AppForKids games or series from worksheets or researched topics, improve games from feedback, port games between apps, or move games between school years.
---

# Create a game

## 1. Resolve the request and get Go

Keep kickoff read-only. Read the supplied pages, feedback or existing games and resolve the app(s),
school year(s), mode, topic and learning goal. Reuse answers already given. Identify the source
language from the material when clear. Resolve the target app independently of the source language.

Use [worksheet intake](../../../scripts/worksheet_intake.py) for each app and grade. Pass UTF-8 JSON
on stdin with `sourceLanguage`, `targetApp`, `grade` and `learningGoal`, using `null` for unresolved fields.
Set `adaptationRequested` to true when the parent requests adaptation. For a port, record the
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
pick-up-github-issue skill counts, and that run's delegation plan covers this one. After Go, own the
work through merge and resolve ordinary choices through research and reviews. Go authorizes the
media plan within the 2 USD Gemini cap for this game run.

## Orchestration

You are the **orchestrator** for steps 2–5. Before dispatching the first subagent, read
[Orchestration in pick-up-github-issue](../pick-up-github-issue/SKILL.md#orchestration) and follow
it: the models and effort for each tier, and how to delegate, escalate and assimilate. In a game run
the tiers take:

| Tier             | Game tasks                                                                                                                                                           |
| ---------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Low**          | Inventory the displayed text and clip keys, find reusable art and clips, run the deterministic checks, read logs and CI output                                       |
| **Medium**       | Gather sources, draft one game from a settled brief, every review in steps 3–5, generate pictures and recordings, play a game on the emulator against its answer key |
| **Orchestrator** | Scope, the teaching sequence and split across parts, settling unsupported claims and review findings, the shared files, recording approvals, the merge               |

- **Parallel by game.** Drafts and content reviews of separate games run in parallel. The files games
  share (catalogue, audio and art manifests, `starter-approvals.json`) have one writer: you.
- **One at a time.** Emulator tasks take turns on the device lock. Tasks that call Gemini run one
  after another, each briefed with the budget left under the run's cap and reporting what it spent.
- **Independent reviews.** Each reviewer is a fresh subagent that did not write or make what it
  reviews.
- **Private material.** Brief subagents with private workspace paths, and have them write drafts and
  evidence there.

## 2. Research and draft for the selected mode

| Mode               | Work                                                                                                                                                                                                                                                                                                                                                                                                                                              |
| ------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| New game or series | Read each supplied JPG, PNG or PDF and record page and item references in the source review. With no worksheet, research the topic online at the target year in the app's curriculum. Set aside unreadable items and record the reason.                                                                                                                                                                                                           |
| Improve            | Trace the parent or child feedback back to the original worksheet material. Find similar exercises online for that year and use them to check the revision. Rewrite any form that still matches a page item. Keep the app and game ID and increment the revision.                                                                                                                                                                                 |
| Port               | Start independent drafts for Kleine Stapjes or Little Steps from Petits Pas. Adapt meaning, terminology and level to the local curriculum. Reuse the same pictures and omit material that has no equivalent in the target language. Verify that every retained activity still tests the intended skill.                                                                                                                                           |
| Move between years | Map existing IDs to destination years and part numbers. Update year, titles, series order and catalogue placement as needed. Keep every game and its ID, and increment each changed revision. Resolve intake for the destination grade. The private revise command uses the grade saved in the original intake. For a moved private draft, save the new revision under a separate private root with the new intake and keep the original history. |

Use the language review skill and other review requirements returned by intake. Check the
target app's level guidance and curriculum.

| App            | Level guidance and curriculum                                                                                                     |
| -------------- | --------------------------------------------------------------------------------------------------------------------------------- |
| Petits Pas     | [French level guidance](../../../docs/french-level-guidance.md) and FWB référentiels                                              |
| Kleine Stapjes | [Flemish level guidance](../../../docs/flemish-level-guidance.md) and Flemish minimumdoelen and leerplannen                       |
| Little Steps   | [Indian English level guidance](../../../docs/indian-english-level-guidance.md) and CBSE and NCERT frameworks and class materials |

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

Read the [game mechanics](../../../docs/game-mechanics.md), [classification contract](../../../docs/classification-contract.md)
and [visual direction](../../../docs/proposed-visual-direction.md). Author schema 2 definitions
with each applicable reviewed subject and topic. Follow [conjugation games](../../../docs/conjugation-games.md)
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
  two `itemVariations` sets with as many items, sorted into the same baskets. The engine picks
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
- **Picture plan.** Check the proposed card and question pictures for teaching fit, age
  appropriateness, accessibility and accidental answer clues.

Ask each reviewer for APPROVE or REJECT and specific findings. Resolve all blocking findings and
get the affected evidence reviewed again. Record reviewer names, verdicts and dispositions in the
source review, including the **Language review** section. This is the approval gate for making
pictures and recordings. Keep any later approvals tied to the exact assets and fingerprint.

## 4. Make media and play each game twice

Follow the testing skill. Prepare the muted emulator and run every device action inside
`scripts/test-devices.sh locked -- …`. Keep airplane mode on. Use the private draft command to
save an immutable revision for each game definition played and generate its answer key. Save only
after the referenced assets are bundled and confirm the key against the game. Prepare
[review evidence](../../../docs/worksheet-drafts.md#review-before-each-preview) for each exact build
and preview with:

```bash
scripts/test-devices.sh locked -- bash scripts/preview-worksheet.sh \
  --review "$review_path" --snapshot "$snapshot_path" --build "$draft_path"
```

Use a new private snapshot path and matching review evidence for each build. For changed game
JSON, save a new revision. For changed assets or JSON, prepare fresh evidence and rebuild.

Run the text and audio sections of the
[pre-publication checklist](../../../docs/pre-publication-checklist.md) before each preview build.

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
2. **Before audio.** Save and play each game with its approved pictures bundled. Leave new clip
   references out of this revision. Check the title, card, year and classification in the catalogue. Open through the normal entry point and play each
   game against its answer key through the story intro, wrong answers, retries, correct feedback,
   completion with the story ending, and replay. Check picture legibility and accessibility, and that
   the hint after a wrong answer shows without scrolling: shorten choices that wrap to two lines.
   The 🔊 buttons added with the audio narrow each choice, so check every form's length for that
   width now, before recording: a round shows only one form of each question. For moves, check the old and new year
   filters and confirm every moved ID is still present exactly once.
3. **Record and review.** Inventory the exact displayed text and clip keys for every form,
   including all answer choices and matching tiles. Include instructions, worked examples and
   feedback where supported. Reuse approved clips when app language and text match exactly.
   Follow [read-aloud](../../../docs/read-aloud.md#generate-and-approve) for generation, word-for-word
   transcription (`transcribe`) and the unhinted spoken-language check (`language-check`). Give an
   independent reviewer the exact text, clips, transcripts, language-check results, any timing
   flags, and the app's language review skill (_Read-aloud verification_ section). Fix discrepancies
   and record the approving agent in
   the audio manifest and source review. Bundle the approved clips, then use the [presentation fields](../../../docs/read-aloud.md#worksheet-presentation)
   to bind the approved clips to their exact text, including choice keys in displayed order.
4. **After audio.** Save the definition with the new clip references as a new revision. Rebuild and
   replay every game, still muted, against the new answer key. Use media state and logs to verify
   offline playback of the approved clips for prompts, choices or tiles, and feedback. Cover all forms in the answer and media reviews and exercise replay on the emulator.
   Record both playthroughs and the exact fingerprint. Have a fresh reviewer approve the final
   fingerprint with the source review, answer key and media and emulator evidence. Record the
   reviewer and approve the frozen revision with
   `python3 scripts/release.py approve --app "$app_id" --store "$approval_store" --fingerprint "$fingerprint" "$snapshot_path"`.
   Keep the approval store private.

## 5. Bundle, review and merge

Add approved definitions to the target flavor's catalogue and record their approved definition digests (the SHA-256 from `release.receipt(game)`) in
`starter-approvals.json`. Bundle the reviewed media and manifests. Verify the catalogue with
`python3 scripts/release.py package-catalogue --app "$app_id" --with-media "$output"`. Keep the prior private
revisions and approval snapshots.

Before opening the PR, run the [pre-publication checklist](../../../docs/pre-publication-checklist.md)
(plus its [maths](../../../docs/pre-publication-checklist-maths.md) or
[French](../../../docs/pre-publication-checklist-french.md) list) on every game and fix each REJECT.
Confirm every game has at least three forms per question, a card picture and approved read-aloud including
choices; all review blockers are fixed and every review has approved; and both muted emulator
passes are complete. Run code-review, use the pr skill, apply the `enhancement` label to the PR
so new games appear under **New features & games** in release notes, and follow testing through green CI on the
merge candidate. Test on the family tablet only if the parent asks. Main CI builds the signed
family APK. Leave `v*` tags and tablet installation outside the run; see `docs/release-policy.md`.

In the same PR, report Gemini spend and list what the parent had to correct, including when nothing
needed correction. Propose corresponding create-game skill edits in that PR so the next run
handles those corrections by default. Merge when the reviews and CI are green and confirm the
merge. Report the PR, the games and revisions, which tier and model did which task, and the evidence
for each completion item.
