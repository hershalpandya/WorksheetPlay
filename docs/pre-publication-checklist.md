# Pre-publication checklist: all games

Run this list on every new or changed game, in every app (Petits Pas, Kleine Stapjes, Little
Steps), before the game goes to preview approval or into a pull request. It is the single runnable
list: the skills and docs it links to define the rules, and this page says what to look at.
Add the [mathematics list](pre-publication-checklist-maths.md) for a maths game and the
[French list](pre-publication-checklist-french.md) for a game that teaches French grammar,
spelling or vocabulary.

## How to run it

Answer every item **yes** or **no**. One **no** is a REJECT: write the item number, the field or
screen, and what is wrong. Never answer from memory: open the evidence named in the item. Done
when every item has an answer and every REJECT is fixed and rechecked.

Set these first (`$app` is the app ID, such as `petits-pas`; `$id` the game ID):

| Name       | Value                                                                                                  |
| ---------- | ------------------------------------------------------------------------------------------------------ |
| `$flavor`  | `python3 scripts/app_registry.py get "$app" flavor` (`petitsPas`, `kleineStapjes`, `littleSteps`)      |
| `$assets`  | `app/src/$flavor/assets`                                                                               |
| **Game**   | `$assets/games/$id.json`, listed in `$assets/games/catalogue.json`                                     |
| **Audio**  | `$assets/audio/manifest.json` (`clips.<key>.text`, `.settings`, `.approval`) and `<key>.mp3`           |
| **Review** | the private review folder of the clips: `review.json` (texts) and `transcripts.json` (what is said)    |
| **Key**    | the answer key saved with the revision (`scripts/worksheet_drafts.py`)                                 |
| **Screen** | the muted emulator: `scripts/test-devices.sh emulator`, then `adb shell uiautomator dump`, `screencap` |

A transcript is the evidence for what the clip _says_. The manifest and the Game file are the
evidence for what the screen _shows_. Compare the two; do not trust either alone.

## 1. The game file

- [ ] **A1** Does `python3 scripts/release.py validate --app "$app" <game file>` exit 0?
- [ ] **A2** Is `revision` higher than the shipped one, and is the shipped revision saved as
      `$assets/game-archives/$id@<revision>.json` and listed in that folder's `index.json`
      ([developing](agents/developing.md#saved-places-across-releases))? Skip for a new game.
- [ ] **A3** Does every question have three forms (itself plus two `variations`), every matching game
      two `pairVariations` of equal size, every sorting game two `itemVariations` of equal size
      ([game mechanics](game-mechanics.md))?
- [ ] **A4** Do the forms of one question test the same skill at the same difficulty? Read all three
      side by side; a form that is easier, harder or about another skill is a **no**.
- [ ] **A5** Is `year` the grade the app uses, and does `classification` name a subject and topics
      from the app's approved vocabulary (`$assets/classification-v<n>.json`, `vocabularyVersion`)?
- [ ] **A6** Does `objective` name one skill, and does every question test that skill?
- [ ] **A7** Has the game a `story` (`intro`, `ending`) that follows the
      [story-line rules](feedback-wording.md#story-lines): no name for the snail, no hurry, no prize?
- [ ] **A8** Is the game in `catalogue.json` once, with a card picture `app/src/main/assets/art/games/$id.webp`, and its
      definition digest in `starter-approvals.json`?
- [ ] **A9** Does the Key list the same texts, answers and feedback as the Game file, form by form?
      Regenerate it rather than compare by hand when they differ.

## 2. Audio and read-aloud text

Every key below is in `presentation` (`prompt`, `choice-1`…, `correctFeedback`, `retryFeedback`,
`workedExample`, `completionMessage`) or follows `game-<id>-title`, `-instructions`,
`-worked-example`, `-story-intro`, `-story-ending`
([read-aloud](read-aloud.md#worksheet-presentation)). Check every form, not only the first.

- [ ] **A10** Does every displayed text of the game have a clip key: title, instructions, worked
      example, story lines, completion message, and for each form the prompt, every choice (or tile,
      basket and card), `correctFeedback` and `retryFeedback`?
- [ ] **A11** Is each key in the Audio manifest under `clips`, with `<key>.mp3` in the same folder?
- [ ] **A12** Is `clips.<key>.text` identical, character for character (including U+00A0, U+202F
      and ’), to the Game file's text it is bound to? Look at forms 2 and 3: a clip reused from form
      1 for a different text is a **no**.
- [ ] **A13** Is the `choice-N` order in `presentation` the order of `choices` in the file?
- [ ] **A14** Does `python3 scripts/read_aloud.py check --app "$app"` exit 0?
- [ ] **A15** Has each clip an `approval` with `by`, `date`, `sha256`, and `text` equal to the clip's
      `text`?
- [ ] **A16** Is `approval.languageCheck.heard` the app's language code (`fr` Petits Pas, `nl`
      Kleine Stapjes, `en` Little Steps) for every clip, and is `settings.language` (when present)
      the app's speech code (`fr-FR`, `nl-NL`, `en-IN`; [ADR 0012](adr/0012-speech-language-is-a-parameter.md))?
- [ ] **A17** In `transcripts.json`, does each clip's `text` say the same words as the clip's text,
      allowing the same-sound spellings and number words the app's language review lists? The
      `read_aloud.py transcribe` output marks other words `≠`, long clips `⏱` and noise `[PROBLÈME`;
      none may remain.
- [ ] **A18** Does the transcript contain only the text, with no extra sentence, instruction to the
      voice (« parle doucement… ») or words from another clip?
- [ ] **A19** Is each notation said the way a child of the app's language reads it? Read the
      transcript of every clip whose text holds a symbol or digits (`×`, `+`, `−`, `=`, `÷`,
      `3/4`, `1/8`, `12:30`, `2,5`, dates, ordinals, `€`) and check against the app's spoken
      words, for example « 3 × 5 » → « trois fois cinq »; « 1/8 » → « un huitième »;
      « 12:30 » → « douze heures trente ». Also see the [maths list](pre-publication-checklist-maths.md#spoken-notation).
- [ ] **A20** Is every « … » blank in a text spoken as a short pause, never filled in with the
      answer or a placeholder word?
- [ ] **A21** Does the app's language review skill's _Read-aloud verification_ section pass for
      every clip ([French](../.agents/skills/french-language-review/SKILL.md#read-aloud-verification),
      [Flemish Dutch](../.agents/skills/flemish-dutch-language-review/SKILL.md#read-aloud-verification),
      [Indian English](../.agents/skills/indian-english-language-review/SKILL.md#read-aloud-verification))?
      Lone short words need an extra look.
- [ ] **A22** On the emulator, offline (airplane mode on), muted, does tapping each 🔊 log
      `Naming <key>` for the right key (`adb logcat -d | grep "Naming "`)?
- [ ] **A23** Does every text with a clip show a 🔊 whose name is « Écouter : » plus that text in
      the `uiautomator dump`, and does a text without a clip show none? For P3 and later games, is
      the 🔊 disabled for the first 15 seconds and enabled after?

## 3. Language

- [ ] **A24** Is every child-facing string in the app's language: no word of another language, no
      untranslated placeholder, no text pasted from the worksheet or the issue? List the strings as
      the language review skill's step 1 does, with their field paths.
- [ ] **A25** Did the app's language review skill run on the final revision, with its report in the
      private source review and the Key ([French](../.agents/skills/french-language-review/SKILL.md),
      [Flemish Dutch](../.agents/skills/flemish-dutch-language-review/SKILL.md),
      [Indian English](../.agents/skills/indian-english-language-review/SKILL.md))?
- [ ] **A26** Does `python3 scripts/check_typography.py --language <fr|nl|en> <game file>` exit 0?
- [ ] **A27** Do the sentences match the reading load of the year in the level guidance
      ([French](french-level-guidance.md), [Flemish](flemish-level-guidance.md),
      [Indian English](indian-english-level-guidance.md))? Count the words of the longest
      instruction and hint against the guidance table.
- [ ] **A28** Does every prompt contain an explicit question or instruction to the child, and is each
      unfamiliar word taught earlier or glossed in the same prompt?
- [ ] **A29** Is every `retryFeedback`, `correctFeedback`, `completionMessage` and story line within
      the [feedback wording rules](feedback-wording.md)? A retry hint gives a strategy and not the
      answer; a correct message names what the child did; none praises ability.
- [ ] **A30** Does the text follow the worksheet-rewrite rule: no form keeps a page item's wording,
      numbers, word list or context ([content provenance](content-provenance.md))? Read the source
      review's per-item lines.

## 4. Answer correctness

- [ ] **A31** For tap-to-choose: does `answer` equal exactly one string in `choices` for every form?
- [ ] **A32** Is exactly one choice correct for the prompt as written? Test every distractor against
      the prompt; a second defensible choice is a **no**.
- [ ] **A33** For matching: is every `left` paired with one `right` only, and can no other pairing be
      defended? Test each left tile against each right tile.
- [ ] **A34** For sorting: has every item exactly one basket, every basket at least one item, and
      distinct item texts?
- [ ] **A35** Does each `correctFeedback` agree with the answer, and does each `retryFeedback` hint
      point to the answer and to no distractor?
- [ ] **A36** Does the answer move between positions, so no position is correct in every question
      (`release.py validate` checks this; confirm in the Key)?
- [ ] **A37** Are choice labels, tile texts and basket labels distinct after trimming?

## 5. A question that makes sense read aloud

A child may only listen. Take the transcript of the prompt clip (and the text of the picture
`description`, which TalkBack reads), and the transcripts of the choice clips.

- [ ] **A38** Does the spoken prompt leave out the answer? Search the transcript for the answer's
      words and for the spoken form of the answer's notation. « Comment lit-on 3 × 5 ? » with the
      choice « 3 fois 5 » is a **no**: the audio says « trois fois cinq ». « Quel mot complète
      « un … » pour lire 1/8 ? » with « huitième » is a **no**: the audio says « un huitième ».
- [ ] **A39** Does the prompt avoid stating what the child must find, as with
      « 5 + 5 + 5 = 15. Quelle multiplication fait 15 ? » (the prompt shows the answer's
      repeated addition, and 3 × 5, 5 × 3 and 15 × 1 all « font 15 »)? Cover the choices and ask:
      can the child pick the answer by copying a number or word from the prompt, without the skill in
      `objective`? If yes, **no**.
- [ ] **A40** Does the prompt make sense by sound alone: no « regarde la flèche » for a picture the
      question does not need, no reliance on a symbol the voice cannot say, no blank that hides the
      question?
- [ ] **A41** Do the choices, read aloud one by one, differ in a way the child can hear or see on
      screen? Same-sounding choices are fine only when the task is written spelling (see the
      [French list](pre-publication-checklist-french.md)); the prompt must then not depend on sound.
- [ ] **A42** Does each `retryFeedback` and `correctFeedback` transcript avoid reading the answer
      before the child has answered (a hint after a wrong try may point; it may not state)?
- [ ] **A43** Does the picture `description` and each `cakeDiagrams` description say what is drawn
      without naming the answer?
- [ ] **A44** Does the worked example (`workedExample`) show a different item from every question?

## 6. Navigation and saved places

Run on the emulator with a synthetic child, in `scripts/test-devices.sh locked -- …`, using the
`coverage` build ([testing skill](../.agents/skills/testing/SKILL.md)). Read each screen with
`uiautomator dump`; look for the app's labels in `app/src/$flavor/res/values/strings.xml`.

- [ ] **A45** Does the card open the instructions screen, with the title, instructions, worked
      example, story intro, **Jouer** and **Retour au catalogue**?
- [ ] **A46** Does **Jouer** open the first question, and does each answer show feedback and then
      **Suivant** (or **Terminer** on the last)?
- [ ] **A47** Review back button: from question 2 on, does the back button open the earlier
      question, with the child's own choices marked, every choice disabled (`enabled="false"` or
      `clickable="false"` in the dump) and the score unchanged after tapping them? Is the way
      forward back to the current question clear?
- [ ] **A48** In review, can the child go back step by step to question 1, and is there no back
      button on question 1?
- [ ] **A49** After **Retour au catalogue** in the middle of a round, does the card show
      « En cours : x/y · a/b éléments », and does opening the game resume the same question, with
      the same forms, the same answers and the same score?
- [ ] **A50** After rotating the emulator and after `adb shell am force-stop`, then reopening, is
      the saved place the same (question, forms, score, feedback)?
- [ ] **A51** Does the game count as finished on the last answer, so the card shows « ★ Jeu terminé »
      and « Meilleur score : x/y » after returning to the catalogue, even before **Terminer** is
      tapped ([#285](https://github.com/hershalpandya/WorksheetPlay/issues/285))?
- [ ] **A52** Does the completion screen show « Tes points : x/y », the completion message and the
      story ending, with **Rejouer** and **Retour au catalogue**?
- [ ] **A53** Does **Rejouer** start with nothing answered and score 0, and does a lower score on a
      replay keep the earlier best ([ADR 0007](adr/0007-score-first-tries-keep-the-best.md))?
- [ ] **A54** Do the cards of the catalogue keep their order from `catalogue.json` before, during and
      after the round?
- [ ] **A55** Does the game work with airplane mode on and no crash or ANR in
      `adb logcat -d -b crash`?

## 7. Scoring on every screen

- [ ] **A56** Is the maximum 2 points per question, pair or card (not per form)? Compare « /y » with
      twice the number of questions in the Key.
- [ ] **A57** Play question 1 right first time, question 2 right second time, question 3 wrong twice.
      Does the score read 2, then 3, then 3, and does the end score equal the Key's expectation?
- [ ] **A58** On every screen of the round (each question before and after an answer, review of an
      earlier question, the completion screen), does the dump contain a score text such as
      « Score : x/y » or « Tes points : x/y »?
- [ ] **A59** Does each question screen show what it is still worth (« Cette question : n point(s) »;
      « Cette paire » or « Cette carte » for matching and sorting) and each right answer « +n »?
- [ ] **A60** Does the score line stay on screen, not cut off or hidden by the feedback, at 1333×800
      dp and at font scale 2.0?

## 8. Layout, text size and art

Set the emulator to the tablet's size with `scripts/test-devices.sh emulator` (2000×1200 px at
240 dpi, so 1333×800 dp), landscape. Take `adb exec-out screencap -p > shot.png` and shrink with
`sips -Z 1000`. Check every screen of one full round, and the longest prompt, choice and feedback
of each form. Repeat at `adb shell settings put system font_scale 2.0`, then put it back to `1.0`.

- [ ] **A61** Is the screen 2000×1200 px in landscape (`adb shell wm size`)?
- [ ] **A62** Does every `uiautomator dump` node with text have `bounds` inside
      `[0,0][2000,1200]`, and is no button's text cut off or ellipsized (`…` at the end of a
      `text` value, or a button shorter than its text in the screenshot)?
- [ ] **A63** Are the prompt, choices and feedback readable at normal size: choices at least 18 sp
      and tap targets at least 48 dp (72 px) high in the dump?
- [ ] **A64** At font scale 2.0, is all text still visible and the choices and **Suivant** still
      reachable (scroll counts, a hidden control does not)?
- [ ] **A65** Does the longest feedback fit without covering the choices or the score?
- [ ] **A66** Does each question that needs a picture show it, with its `picture.art` in the approved
      art manifest and its `description` filled in? Run `python3 scripts/game_art.py check`; for
      drawn diagrams run `python3 scripts/diagram.py verify --bundled`.
- [ ] **A67** Does the picture match the text: the count of objects, the numbers and the labels it
      shows are the ones the prompt and the answer use? Open the picture and count.
- [ ] **A68** Is the card picture clear, free of text, and fitting the topic, in the catalogue at
      tablet size?
- [ ] **A69** Does the instructions screen, the worked example and the completion screen fit with no
      clipped text?
- [ ] **A70** On the matching and sorting boards, do all tiles, cards and baskets fit without
      overlap, and does a chosen tile look different from the others?
