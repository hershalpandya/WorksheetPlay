# Pre-publication checklist: mathematics games

Run this list after the [all-games list](pre-publication-checklist.md) on every game whose
`classification` has the subject `mathematics`, in every app. Item numbers start with **M**.
Answer **yes** or **no** with the evidence named; one **no** is a REJECT.

The evidence is the Game file (`app/src/$flavor/assets/games/$id.json`), the Key, the clip
transcripts (`transcripts.json` in the review folder), `picture` and `cakeDiagrams` fields, and
screenshots. [Game mechanics](game-mechanics.md) defines the fields.

## Correct mathematics

- [ ] **M1** Did you recompute every answer yourself, for every form of every question? Write the
      calculation next to each: do not trust `answer`.
- [ ] **M2** Is every expression in a prompt, choice, feedback and worked example true when written
      out? Check `=` signs and every number inside `correctFeedback` and `retryFeedback`
      (« Oui, 3 assiettes de 4 : 3 × 4 » needs 3 plates of 4).
- [ ] **M3** Is exactly one choice correct? Compare values, not writing: 2 × 3, 3 × 2 and 3 + 3 are
      all 6, and a choice with the same value as the answer is a **no**. A multiplication that the
      prompt does not fix (« quelle multiplication fait 15 ? ») has several answers: **no**.
- [ ] **M4** Is each distractor a real mistake a child makes (wrong operation, swapped numbers, one
      too many) and wrong in this question?
- [ ] **M5** Does a retry hint name the method (count again, group, compare the parts) and give no
      number from the answer?
- [ ] **M6** For word problems: is the situation possible, with whole objects, one unit, and one
      question the numbers answer?

## The level

- [ ] **M7** Are the numbers, operations and tables in the range of the year, as the app's level
      guidance and curriculum say ([French](french-level-guidance.md),
      [Flemish](flemish-level-guidance.md), [Indian English](indian-english-level-guidance.md))?
      Note the largest number and the largest table used.
- [ ] **M8** Does each part of a series teach what the earlier parts taught, with a worked example
      before the practice and picture problems before text-only problems?
- [ ] **M9** Do the three forms of a question use different numbers or contexts but the same kind of
      calculation and the same difficulty (a form with 2 × 10 beside one with 7 × 8 is a **no**)?
- [ ] **M10** Is every term used in the text one the curriculum uses (« multiplication »,
      « fois », « addition », « fraction », « dénominateur ») and one the earlier games taught?

## Spoken notation

The transcript is what the child hears. Open the transcript of every clip whose text has a symbol
or digit. The words below are what a child of each app says.

| Written                         | Petits Pas (`fr`)                   | Kleine Stapjes (`nl`)            | Little Steps (`en`)               |
| ------------------------------- | ----------------------------------- | -------------------------------- | --------------------------------- |
| `×`                             | « fois »                            | « keer »                         | « times »                         |
| `+` / `−`                       | « plus » / « moins »                | « plus » / « min »               | « plus » / « minus »              |
| `=`                             | « égale » or « font »               | « is » or « is gelijk aan »      | « equals » or « is »              |
| `÷`                             | « divisé par »                      | « gedeeld door »                 | « divided by »                    |
| `1/8`, `3/4`                    | « un huitième », « trois quarts »   | « een achtste », « drie vierde » | « one eighth », « three fourths » |
| `2,5`                           | « deux virgule cinq »               | « twee komma vijf »              | « two point five »                |
| 70, 90                          | « septante », « nonante » (Belgian) | « zeventig », « negentig »       | « seventy », « ninety »           |
| `?` or `…` for a missing number | a pause, never a number             | a pause, never a number          | a pause, never a number           |

- [ ] **M11** Does each transcript say each symbol and number with the words in the row for the
      app's language? A symbol read out letter by letter, skipped, or said in another language is a
      **no**. (The French pack counts « 3/4 » and « trois quarts » as the same; `×` has no entry, so
      read the transcript yourself.)
- [ ] **M12** Do the spoken numbers keep their value: « 12 » not « 1 2 », « 3/4 » not « trois sur
      quatre » unless the level teaches « sur », no digit dropped?
- [ ] **M13** Is a number in a prompt said as a number word (« trois »), and not as the article or
      pronoun it sounds like (« un » for 1)? Check lone `1`, `un`, `a`, `an`.
- [ ] **M14** Is a symbol-only choice (`2 × 3`, `3 + 4`) read by its clip the way M11 says, and does
      each choice sound different from the others?

## A question that makes sense read aloud

- [ ] **M15** Does the spoken prompt leave out the answer? Say the written prompt the way M11 does
      and look for any choice in it. « Comment lit-on 3 × 5 ? » with « 3 fois 5 » is a **no**, since
      the audio says « trois fois cinq ». « Quel mot complète « un … » pour lire 1/8 ? » is a **no**
      for the same reason: the audio says « un huitième ».
- [ ] **M16** Does the prompt avoid giving the answer in another form? « 5 + 5 + 5 = 15. Quelle
      multiplication fait 15 ? » gives « 3 fois 5 » away by counting the fives. Cover the choices:
      if copying or counting from the prompt finds the answer without doing the maths, **no**.
- [ ] **M17** Does the spoken prompt hold everything needed to answer (every number, the operation,
      the unit)? A prompt that only says « Combien ? » over a picture is a **no** unless the picture
      description gives the numbers without the answer.
- [ ] **M18** For a question about reading or writing a symbol, is the thing the child must do
      different from what the audio does? Prefer « Quel signe veut dire « fois » ? » (choices `+`,
      `×`, `−`) over reading `3 × 5` aloud and asking how to read it.
- [ ] **M19** Does the question stay a maths question when the child cannot see the picture and
      listens only, or is the picture the only way to answer? A needed picture must have a
      `description` that states the quantities without the answer.

## Pictures and diagrams

- [ ] **M20** Does the picture show exactly the numbers of the prompt? Open the file named by
      `picture.art` (`assets/art/<folder>/<name>.webp`) and count objects, plates, parts and rows.
- [ ] **M21** For `cakeDiagrams`: is `parts` 2, 4 or 8, `highlighted` between 0 and `parts`, the
      `description` right for those numbers, and `shape` as the prompt says?
- [ ] **M22** For diagrams that the child measures, counts or reads off a scale: does
      `python3 scripts/diagram.py verify --bundled` exit 0 and the [diagram review
      brief](../.agents/skills/create-game/diagram-review.md) pass?
- [ ] **M23** Is the picture the same in every form that uses the same numbers, and different when
      the numbers differ?

## Matching and sorting in maths

- [ ] **M24** For matching: is each pair true (an addition with its multiplication, a picture with
      its fraction), and is no left tile equal in value to two right tiles (3 × 2 and 2 × 3)?
- [ ] **M25** For sorting: is each item's basket a matter of calculation or definition (« moins de 5 »
      and « 5 ou plus », odd and even), with no item on the edge (the 5 in « moins de 5 »)?

## Layout of maths text

- [ ] **M26** At 1333×800 dp landscape and at font scale 2.0, do expressions (`12 × 12 = 144`), long
      additions (`2 + 2 + 2 + 2 + 2 + 2`) and fractions fit on one line or wrap at an operator, with
      no clipped digit? Check the longest expression of each form in the screenshot.
- [ ] **M27** Is the `×` the sign `×` (U+00D7) and not the letter `x`, and the minus `−` or `-`
      consistent in the whole game?
