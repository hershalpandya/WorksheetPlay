# Pre-publication checklist: French-language games

Run this list after the [all-games list](pre-publication-checklist.md) on every Petits Pas game
that teaches French: grammar, spelling, conjugation, vocabulary, syllables or sentences.
Item numbers start with **F**. Answer **yes** or **no** with the evidence named; one **no** is a
REJECT.

The [french-language-review skill](../.agents/skills/french-language-review/SKILL.md) defines the
rules and the report. This list makes it runnable: every item names the field to open.
Evidence: the Game file (`app/src/petitsPas/assets/games/$id.json`), the Key, the clip transcripts
(`transcripts.json` in the review folder), the audio manifest
(`app/src/petitsPas/assets/audio/manifest.json`), and `scripts/language_packs/fr.py`.

## Spelling and grammar

- [ ] **F1** Does `python3 scripts/check_typography.py --language fr <game file>` exit 0?
- [ ] **F2** Are all accents right, including on capitals (**À**, **É**), the cedilla and **œ**, in
      every string of every form (`title`, `objective`, `instructions`, `workedExample`,
      `completionMessage`, `story`, `prompt`, `choices`, `answer`, tiles, baskets, feedback)?
- [ ] **F3** Is text we wrote in the 1990 rectified spelling (_diner_, _boite_, _connaitre_), and a
      spelling kept from the worksheet reported **uncertain, for the parent**?
- [ ] **F4** Do the nouns, adjectives, participles and verbs agree in gender and number in every
      sentence, including the sentence of a blank exercise once the blank is filled with the
      answer?
- [ ] **F5** Is every verb in the right person and a tense the level has met, and every instruction
      in the « tu » imperative (_Touche_, _Compte_, _Choisis_, _Relis_)?
- [ ] **F6** Are elisions right (_l’_, _d’_, _qu’_, _j’_, _s’il_), none before an aspirated _h_, and
      are negations complete (_ne… pas_)?
- [ ] **F7** Is the apostrophe ’ (U+2019), and are « » used with U+00A0 inside and U+202F before
      `; ! ?` (F1 checks this; look at the screenshot too)?

## Belgian French and address

- [ ] **F8** Does no string hold a form of the level guidance's **France-only forms to look for**
      table ([French level guidance](french-level-guidance.md))? Search each row, and the numbers 70
      to 99 in words: _septante_ and _nonante_, never _soixante-dix_ or _quatre-vingt-dix_.
- [ ] **F9** Is each word with a Belgian and a French sense used in the Belgian one (_dîner_ is the
      midday meal, _déjeuner_ the morning meal, _souper_ the evening meal)?
- [ ] **F10** Does every child-facing string address the child as « tu », and none as « vous » or with
      an infinitive instruction?
- [ ] **F11** Does every `retryFeedback`, `correctFeedback`, `completionMessage` and story line pass
      [A29](pre-publication-checklist.md#3-language)? Add the French rule: « tu as » plus a
      participle in a correct message.

## Level

- [ ] **F12** Is the vocabulary within the year's word list and the sentences within the year's length
      ([level guidance](french-level-guidance.md#practical-guidance-per-level-for-app-text))? Count
      the words of the longest instruction, prompt and hint; use the lower level's load when the
      year spans two.
- [ ] **F13** Is every grammar term (_nom_, _verbe_, _sujet_, _infinitif_, _synonyme_) one the FWB
      référentiel teaches at that level, and is a new term taught before it is asked?
- [ ] **F14** Is a verb form shown with its infinitive before the child must recognise it
      ([conjugation games](conjugation-games.md#lessons-learnt) for verb games)?

## Answers in language exercises

- [ ] **F15** Is exactly one choice correct in the context of the prompt sentence? Read every
      distractor in that sentence and say why it is wrong, not only less likely.
- [ ] **F16** For synonyms, antonyms and word families: does the context sentence select one sense
      of the word, and is no distractor a defensible synonym (_joli_ also pairs with _mignon_)?
- [ ] **F17** For plurals, genders and agreements: is the rule the level teaches enough to choose,
      with no exception word the level has not met?
- [ ] **F18** For conjugation: is each form checked against a conjugation table, for the pronoun
      and tense named, and does the pronoun balance hold (see `tests/test_pronoun_balance.py`)?
- [ ] **F19** For matching: does every left tile pair with one right tile only; for sorting: does
      every item belong to one basket only (a noun that is masculine _and_ feminine, such as
      _un/une enseignant(e)_, is a **no**)?
- [ ] **F20** Does a retry hint's cue (an ending, a letter, the infinitive) point only to the
      answer? Check it against every distractor.
- [ ] **F21** Do the three forms of a question practise the same rule with different words, and does
      no form use the worksheet's word list or sentence?

## Spoken French

The transcript (`transcripts.json[key].text`) is what the child hears; the manifest entry's
`approval.languageCheck.heard` must be `fr`.

- [ ] **F22** Is every clip heard as French, with no English reading of a short word? Look first at
      the lone words and pronouns: _elles_ (not « else »), _est_, _il_, _ils_, _tu_, _a_, _et_,
      _on_, _son_, _fin_, _main_, _pain_ (`FRENCH_LOOKALIKES` and `FRENCH_RISKY_ALONE` in
      `fr.py`). The clip's `languageCheck.heard` is `fr` and `read_aloud.py check` exits 0.
- [ ] **F23** Does the transcript differ from the text only by same-sound spellings (_elle/elles_,
      _ces/ses_, _a/à_, endings _-e/-es/-ent_) and by number words for digits? Any other word is a
      **no**.
- [ ] **F24** Is liaison right where the exercise depends on it (_ils ont_ with a /z/, _ils sont_
      without) and absent before an aspirated _h_?
- [ ] **F25** Is every blank « … » silent in the audio, never filled in with the answer? « Toi, …
      danses » heard as « Toi, tu danses » is a **no**.
- [ ] **F26** Are digits said as French numbers, Belgian for 70 to 99 (« septante », « nonante »),
      and fractions as « un demi », « un tiers », « un quart », « un huitième »?
- [ ] **F27** Is each isolated one- or two-word clip (a syllable, a pronoun, a lone verb) recorded
      with `--carrier` when it first failed, and does a clip with
      `languageCheck.status: "ambiguous-short-word"` carry a `note` for the parent?

## A question that makes sense read aloud

- [ ] **F28** Apply [A38 and A39](pre-publication-checklist.md#5-a-question-that-makes-sense-read-aloud)
      with French cases: a context sentence that holds the synonym asked for, a prompt that says
      the plural it asks for, and a hint that names the missing ending are each a **no**.
- [ ] **F29** For a blank sentence, does the prompt still read as a question when the blank is a
      pause, with the sentence and the question in the right order?
- [ ] **F30** Does the question test reading or writing, not hearing? Same-sounding choices (_elle_
      and _elles_, _a_ and _à_) are written-French spelling practice, not an error; the prompt then
      must not say « Quel mot entends-tu ? » and the choice clips may sound alike.
- [ ] **F31** For a game on sounds, syllables or letters: does the clip say the sound, not the letter
      name (a spelling ending is the opposite: [A71](pre-publication-checklist.md#2-audio-and-read-aloud-text)), and does the choice clip say the syllable the choice shows? Ask a phonetics reviewer
      ([create-game](../.agents/skills/create-game/SKILL.md#3-review-the-content-and-media-plan)).
- [ ] **F32** Does the question have one task: read, choose, then the hint, not two questions in one
      prompt?
- [ ] **F33** Does the prompt end with an explicit question or order to the child (_Touche…_,
      _Quel mot…_ ?)?
- [ ] **F36** In a game on time or numbers, can no spoken text be heard as another answer? « cette
      heure » sounds like « sept heures »: write « ce moment » or « la même heure ».

## On the screen

- [ ] **F34** At 1333×800 dp landscape and at font scale 2.0, does a long word (_extraordinairement_),
      a sentence with a blank and a verb table fit with no clipped letters? Look at the longest of
      each in the screenshot and the `uiautomator dump` bounds.
- [ ] **F35** Is the blank shown as « … » and the chosen answer shown in the sentence after the right
      answer, with the same accents and spaces as the Game file?
