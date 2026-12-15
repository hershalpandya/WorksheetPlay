---
name: french-language-review
description: Write and check child-facing French in AppForKids. Use on every worksheet game draft and parent correction before preview, and when adding or editing the app's own buttons and messages.
---

Language accuracy matters as much as answer correctness: an error in a prompt, choice or hint teaches the child the wrong thing. Apply every rule below to every string in scope, then report each finding as **fixed** or **uncertain, for the parent**.

## 1. List the strings

- **Game draft:** every displayed string in the JSON: `title`, `objective`, `instructions`, `workedExample`, `completionMessage`, the `story` `intro` and `ending`, each `prompt`, `visualRows` entry and choice, or each `left` and `right` tile, and every `correctFeedback` and `retryFeedback`. Review the answer key's copies too: they must match the JSON exactly.
- **App strings:** every user-visible literal in `app/src/main/java/be/hershalpandya/appforkids/*.java` and `app/src/petitsPas/res/values/strings.xml`: headings, buttons, dialog titles and messages, input hints, filter labels, content descriptions and built-in default messages. Exception messages that never reach the screen are out of scope. Classification labels in `app/src/petitsPas/assets/classification-v1.json` are reviewed vocabulary: flag errors there instead of renaming them.

Done when each string has its field path (or file and line) next to it.

## 2. Set the level

Read the game's `year` and look up its French level or levels in the [level guidance](../../../docs/french-level-guidance.md). Apply that level's vocabulary, sentence length and instruction phrasing, staying with the worksheet's own wording and the FWB curriculum terms. When the year spans two levels, apply both levels' guidance and use the lower level's reading load for instructions, feedback and hints.

App strings on child screens use the reading load of the youngest year the app ships (P1). Text behind the parent check (dialogs reached through **Vérification pour les parents**) is written for adults, still in correct French.

## 3. Check

### Spelling and grammar

- Spelling and accents, including accents on capitals (**À**, **É**), the cedilla and **œ**.
- The FWB teaches the 1990 rectified spelling (_diner_, _boite_, _connaitre_, _s’il te plait_): use it in text you write. A traditional spelling taken from the worksheet stays and is reported **uncertain, for the parent**. When checking a child’s answer, both spellings are correct.
- Agreement in gender and number: determiners, adjectives, past participles with _être_ and with _avoir_ (preceding direct object), and the verb with its subject.
- Conjugation: the right person and a tense the level has met; imperatives in the « tu » form (_Touche_, _Compte_, _Choisis_, _Relis_).
- Elision: _l’_, _d’_, _qu’_, _j’_, _s’il_; none before an aspirated _h_ (_le hibou_, _la haie_). Complete negation (_ne… pas_).

### Typography

The convention is a narrow no-break space (U+202F) before `; ! ?`, a no-break space (U+00A0) before `:` and inside « guillemets », the typographic apostrophe ’ (U+2019) and « » instead of straight or curly quotes. These spaces are invisible, so write them as escapes and let the checker verify them.

| Where                     | Before `; ! ?` | Before `:` and inside « » | Apostrophe                                    |
| ------------------------- | -------------- | ------------------------- | --------------------------------------------- |
| Game JSON                 | `\u202f`       | `\u00a0`                  | `’`                                           |
| Java string literal       | `\u202F`       | `\u00A0`                  | `’`                                           |
| Android string resource   | `\u202F`       | `\u00A0`                  | `’` (a straight `'` would also need escaping) |
| Python installed-app test | `\u202f`       | `\u00a0`                  | `’`                                           |

A colon between digits (`10:30`) takes no space. For a draft, run the checker and get exit status 0 before preview:

```sh
python3 scripts/check_typography.py --language fr "$draft_path"
```

It shows U+202F as `⍽` and U+00A0 as `␣`. A finding on a symbol in `visualRows` (for example `? + 2 = 5`) is a judgement: keep the symbol and say so in the report. For app strings, read each literal for the same rules.

### Belgian French

Write Belgian French. Search every string for each row of the level guidance's **France-only forms to look for** table, and for any number from 70 to 99 written in words. Check the meaning in context: _règle_ is France-only only as the ruler (_la règle d’accord_ is correct), and _dîner_ only when it means the evening meal (Belgian _dîner_ is lunch). A France-only form in text you wrote becomes the Belgian form (**fixed**). A France-only form taken from the worksheet stays as written and is reported **uncertain, for the parent** with the Belgian form proposed.

### Address and tone

- « tu » in every child-facing string. Rewrite « vous » and infinitive instructions to « tu » and report them **fixed**: this is the maintainer's decision, even where the worksheet differs.
- Check every `retryFeedback`, `correctFeedback`, `completionMessage` and story line against the [feedback wording rules](../../../docs/feedback-wording.md). A message that breaks a rule in text you wrote is **fixed**; one taken from the worksheet or already approved by the parent is **uncertain, for the parent**, with the rewording proposed.

### Answers in language exercises

For synonyms, plurals, homophones, genders and similar exercises:

- **Tap-to-choose:** exactly one choice is correct for the prompt; read every distractor and confirm it is wrong in this context, not merely less likely.
- **Matching:** the pairing is one-to-one: test every left tile against every right tile, and confirm that no other pairing is also defensible (a second sense of a word, a near-synonym).
- The context sentence in prompts and hints selects the intended sense. A distractor that is also defensible and cannot be replaced without changing the exercise is **uncertain, for the parent**.
- A retry hint's cue (an ending, a letter) points only to the answer: check it against every distractor.
- Conjugation items: apply the [conjugation lessons](../../../docs/conjugation-games.md#lessons-learnt).
- The answer key's solution for each item matches the JSON `answer` or pair.

## 4. Fix or flag

- **Fixed:** clear errors in text you wrote, typography everywhere, « tu » address and France-only forms you wrote. Correct the draft, then rerun the checker.
- **Uncertain, for the parent:** judgement calls (word choice, level fit, a defensible distractor) and any change that would make the draft differ from the worksheet's wording, including errors on the worksheet itself. Keep the current wording and give the proposed correction.

Every change appears in the report; none is made silently.

## 5. Report

For a draft, add this section to both the private source review and the answer key of the revision:

```markdown
## Language review

Revision 2 · P3 → CE2 (level guidance) · checker: exit 0

| Field                  | Text reviewed | Finding                             | Status                    | Correction or proposal           |
| ---------------------- | ------------- | ----------------------------------- | ------------------------- | -------------------------------- |
| pairs[1].retryFeedback | …             | missing accent: « debuter »         | fixed                     | « débuter »                      |
| pairs[2].right         | …             | « joli » also pairs with « mignon » | uncertain, for the parent | replace « mignon » with « fort » |
```

Write **No findings** under the summary line only after every rule has been applied to every string. Repeat the review after each correction and replace the section for the new revision.

For app strings, put the same table in the pull request body. Fix the clear errors in the code, then search `scripts/*.py` for each changed literal: the installed-app tests match on-screen text exactly and must use the new text, with the escapes above.

## Read-aloud verification

Before approving French clips (alongside `read_aloud.py transcribe` and `language-check`), apply this checklist. The machine-readable source of truth for accepted homophones, other-language look-alikes, and risky lone words lives in [`scripts/language_packs/fr.py`](../../../scripts/language_packs/fr.py) (`FRENCH_HOMOPHONES`, `FRENCH_LOOKALIKES`, `FRENCH_RISKY_ALONE`).

- **Wrong-language look-alikes (must never pass):** When spoken without context, short French words can drift to English or another language. Reject any clip that `language-check` detects as non-`fr` or whose unhinted transcript hits a look-alike:
  - `elles` → _else_, _els_, _L’s_
  - `elle` → _el_, _ale_, _ell_
  - `est` → _it’s_, _its_, _east_
  - `il` / `ils` → _ill_, _eel_, _ills_, _eels_
  - `tu` → _to_, _two_, _too_, _chew_
  - `a` → _uh_, _ah_
  - `et` → _eight_, _eh_, _ate_
  - `vont` → _want_, _won’t_; `pour` → _poor_; `jour` → _your_; `as` → _ass_, _us_
  - Also check `risky_alone` words spelled identically in English (`on`, `son`, `ton`, `fin`, `pain`, `main`, `chat`, `vent`, `dire`, `font`, `en`) — verify `language-check` hears `fr`.
- **Homophones accepted by sound (do NOT regenerate for spelling alone):** A French-hinted transcript cannot distinguish words that sound identical; accept them when the spoken sound matches:
  - Verb endings: `-e / -es / -ent` (_chante / chantes / chantent_), `-ai / -ais / -ait / -ez / -er / -é` (_irai / irais / irez_, _jouer / joué_), `-a / -as / -à`, `-on / -ont`, `-son / -sont`, `-verra / -verras / -verrai`.
  - Grammatical homophones: `et / est / es / ai`, `ces / ses / c’est / s’est / sais / sait`, `ou / où`, `mes / mais / met / mets`, `ce / se`, `la / là / l’a / l’as`, `peu / peux / peut`, `elle / elles`, `il / ils`, `demi / demis`, `quart / quarts`.
- **Liaison and elision:** Liaison is mandatory between pronoun + vowel-initial verb or determiner + vowel-initial noun (_ils‿ont_ `/ilzɔ̃/` vs _ils sont_ `/ilsɔ̃/`, _les‿enfants_ `/lezɑ̃fɑ̃/`, _un‿arbre_). Check that liaison distinguishes _ils ont_ from _ils sont_; flag a missing or misplaced liaison that merges the two. Check elision (`l’`, `d’`, `qu’`, `j’`) flows cleanly with no inserted pause, and no liaison before aspirated _h_ (_le hibou_, _la haie_).
- **Silent final letters and nasal vowels:** Final `-s`, `-t`, `-d`, `-x`, `-e`, and verb `-ent` are silent (except in liaison); reject any English-style reading that pronounces a final `-s` (_elles_ as _else_, _est_ as _est/east_). Verify nasal vowels (`an`/`en`, `on`, `in`/`ain`/`ein`, `un`) are nasalized rather than read with an audible trailing `-n` consonant.
- **Digits, fractions, and blanks:** Small numbers (`un`, `deux`, `trois quarts` ↔ `3/4`) match by `french_comparable`. Mid-sentence `…` blanks must stay brief/silent and never be filled in by the voice (for example, « Toi, … danses » read as « Toi, tu danses » is a reject).
- **French-only vs Belgian French:** Standard metropolitan French pronunciation (`fr-FR`) is expected; do not reject a clip for lacking a Belgian accent, provided Belgian words (_septante_, _nonante_, _déjeuner_) are pronounced accurately in French.
- **Stubborn 1–2 word clips:** If a lone word still fails `language-check`, regenerate it with `read_aloud.py generate --carrier` (which anchors it behind `FRENCH.carrier_prefix` and slices out the target word). Only after `--carrier` plus hinted transcription may a genuinely ambiguous 1–2 word item (such as `16`=`seize`) carry `status: "ambiguous-short-word"` with an explanatory `note` for the parent's ear check.
