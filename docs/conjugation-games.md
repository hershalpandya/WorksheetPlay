# Conjugation games for P3

How children learn French conjugation, how the P3 « Conjugaison » games are built, and the lessons learnt while making them on 1 December 2026. Read this before drafting or correcting a conjugation game. The general level rules are in the [French level guidance](french-level-guidance.md#evidence-by-domain), and the authoring steps are in the `create-game` skill.

## Scope for P3

The FWB référentiel (p. 71) sets P3 conjugation as the présent, futur simple, futur proche and passé composé, with no past-participle agreement. The imparfait comes in P4. French CE1 workbooks, including the family's, already show the imparfait. On 1 December 2026 the family decided:

- no imparfait game for now;
- no passé composé with _être_ for now (_je suis allé(e)_, _ils sont parti(e)s_), because it needs participle agreement;
- 12 questions per tap-to-choose part.

On 13 December 2026 ([#219](https://github.com/hershalpandya/AppForKids/issues/219)) the family narrowed P3 to the présent: the children are still learning the _je_, _nous_ and _vous_ forms. The futur, passé composé and « hier, aujourd'hui, demain » games moved to P4 unchanged, and the P3 series grew to eight parts on the présent alone.

The topic is « Français → Conjugaison » (`french`/`conjugation`), added in [classification vocabulary v4](classification-contract.md).

## How children learn conjugation

French and Belgian teaching material works on the same forms in several ways, rather than by reciting tables:

| Activity              | What the child does                                                                                                                                    | Source                     |
| --------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------ | -------------------------- |
| Complete the sentence | Choose or write the form that fits a subject and a time word.                                                                                          | [Pass Éducation CE1][pass] |
| Find the subject      | Link the ending to its subject (« -ent va avec ils »). Teach the verb, then its link to the subject.                                                   | [Eduscol][eduscol]         |
| Find the infinitive   | Put « il faut » in front: _Tu manges_ → _il faut manger_. The infinitive is the verb's label, as in a dictionary.                                      | [Chez Monsieur Paul][paul] |
| One → several         | _La fille saute_ → _les filles sautent_: changing the subject changes the verb.                                                                        | [Eduscol][eduscol]         |
| Change the time       | Change _aujourd'hui_ to _hier_ or _demain_ and watch the verb change. Eduscol's two checks for spotting a verb are « ne… pas » and changing the tense. | [Eduscol][eduscol]         |
| Sort by tense         | Sort sentences into présent, futur or passé composé.                                                                                                   | [Pass Éducation CE1][pass] |
| Card draws            | Draw a subject, a verb and a tense, then conjugate. Takes about 10 minutes, from CP to CM2.                                                            | [IEN Montélimar][cartes]   |
| Card games            | Bataille, rami and similar games with conjugated forms (présent, futur, passé composé at CE1).                                                         | [Conjudingo CE1][dingo]    |

None of these sources measures how well the activities work. They are institutional guidance and teaching material, not research results.

## What children who don't speak French at home need

The children hear French only at school, so they cannot check a form by ear the way a francophone child does (« nous chantons » sounds right to them only once they have heard it often). The series therefore:

- starts with the pronouns alone (who speaks, who is spoken to, one or several, boys, girls or a mix) before any verb;
- teaches _être_ and _avoir_ by heart first, as the classroom does, then the regular -er verbs as one pattern, then the irregular verbs in small groups;
- uses five forms per question, rotating verbs and persons. In Part 1, every round has two questions for each grammatical person. The bank groups _il_ with _elle_ and _ils_ with _elles_;
- reads every text aloud, choices included, so the child hears the form while reading it;
- gives hints that show a strategy the child can reuse: a model -er form with the same ending, or the verb's row with the asked form blanked (« je vais, tu vas, il va, nous …, vous allez, ils vont »);
- shows a picture of the people or the place, so the sentence has a meaning before it has a grammar.

## The P3 présent series

| Part | Game ID                              | Type                 | What it teaches                                                    |
| ---- | ------------------------------------ | -------------------- | ------------------------------------------------------------------ |
| 1    | `le-present-1-qui-parle`             | tap-to-choose, 12    | the six pronouns: who speaks, one or several, mixed groups → ils   |
| 2    | `le-present-2-etre-et-avoir`         | tap-to-choose, 12    | _être_ and _avoir_: table with a gap, complete, find the subject   |
| 3    | `le-present-3-verbes-en-er`          | tap-to-choose, 12    | -er verbs as one pattern; _j’_ before a vowel; silent -ent         |
| 4    | `le-present-4-qui-va-avec-qui`       | matching, 6 pairs ×5 | pronoun ↔ form for _être_, _avoir_ and -er verbs                   |
| 5    | `le-present-5-aller-faire-dire`      | tap-to-choose, 12    | _aller_, _faire_, _dire_ (_vous faites_, _vous dites_)             |
| 6    | `le-present-6-prendre-vouloir-voir`  | tap-to-choose, 12    | _prendre_, _vouloir_, _pouvoir_, _venir_, _voir_                   |
| 7    | `conjugaison-4-retrouve-l-infinitif` | matching, 6 pairs ×5 | présent form ↔ infinitive (« il faut … »)                          |
| 8    | `conjugaison-1-le-present`           | tap-to-choose, 12    | review of all the above in the kinds of question of the first game |

The P4 games (`conjugaison-2`, `-3`, `-5`) keep their titles and the same learning tasks. A saved place for a bundled earlier revision resumes with that revision's question forms or matching board, including its attempts and elapsed time. The catalogue still shows the current title and year. After finishing, a replay starts the current version. This works for saved places still stored on the device when it updates.

The games are generated by a Python script kept in the family's private folder (`~/AppForKids-private/petits-pas/le-present/generator/`), so a correction is made there and the games are rebuilt rather than edited by hand.

## Lessons learnt

- **A time word alone does not exclude the présent.** _Demain, je vois mes grands-parents_ and _Demain, tu peux jouer_ are correct French. With _demain_, use distractors in the right tense but the wrong person. To force the présent, use _en ce moment_. _Aujourd'hui_ also fits the futur and the passé composé.
- **A hint's cue must not fit a distractor.** « Avec tu, le verbe finit par un s » also points to _faites_, and « n'oublie pas le s » also points to _pourrons_. Name the full ending (-as, -ons, -ont) or point to a model form (« pense à je fais »).
- **Some wrong choices are still grammatical.** _J'ai voulu un arc-en-ciel_ is a correct sentence. Naming the verb above the sentence (« Verbe : voir ») makes the participle question unambiguous. Prefer a distractor that cannot make a sentence. The family kept « voulu » in the first games on 1 December 2026.
- **« Quelle phrase est bien écrite ? » shows misspellings.** It is a classic exercise, but the child reads _Je veut_. Keep such items few. The family kept three in the first games on 1 December 2026.
- **Every question needs a line above its choices.** A tap-to-choose question with an empty `visualRows` shows an empty box on screen. Put the verb there (« Verbe : vouloir »).
- **Gemini does not read a « … » blank reliably.** Mid-sentence blanks passed the transcript check (« nous … à la piscine »). A blank at the start of a sentence, or after « ils / elles », was filled in or garbled (« … as un chat » read as « Tu as un chat », which gives the answer away). Word those questions so no blank is read: « Quel sujet va avec « as un chat » ? », « Il peut jouer. Avec ils, que devient « peut » ? ».
- **Hints that list endings are read as sounds.** « Cherche une fin de futur : « ai », « as », « ons », « ont » » came out as « É, a, on, on », which only confuses. Say what to do instead: « Peux-tu dire demain devant la phrase ? Alors c'est le futur. »
- **One text can hang.** A hint about « nous faisons » timed out twice on Flash TTS and worked on Flash-Lite. A timed-out request still counts against the daily budget, so retry on the other model rather than the same one.
- **A transcript cannot tell « a » from « as ».** Spelled-out endings (« ent » read as e-n-t) and sound-alike words are read by the person checking, then accepted when the sound is right.
- **Spoken choices are often homophones.** _verra / verras / verrai_ and _chante / chantes / chantent_ sound the same. On 13 December 2026 the family chose to read the choices aloud anyway: the child hears the word while reading its spelling, and the spelling decides.
- **A hint that names a model must not fit a distractor either.** « Pense à « nous voulons » : cherche l’infinitif qui commence de la même façon » also fits _voir_. Name the letters (« par « voul » ») or blank the asked form in the verb's row.
- **Layout.** Six matching pairs fit the tablet board without scrolling. Full-sentence choices (« Je voulons du pain. ») fit on one line.
- **Order of work.** Write the questions, have independent reviewers check grammar, level and hints, play every part in the emulator, and only then generate Gemini audio and pictures (the family's process since 13 December 2026). `tests/test_game_assets.py` fails when a conjugation game lacks a clip for any text, or any game lacks its card picture.
- **Misspelled choices stay silent.** Gemini reads « Nous veulons jouer » as « Nous voulons jouer » and « Vous êtez prêts » as « Vous étiez prêts »: speech cannot carry a misspelling, and the correct-sounding reading gives the answer away. « Quelle phrase est … ? » questions voice their prompt and feedback but none of their choices; `tests/test_game_assets.py` enforces both halves.
- **Lone words need Flash TTS.** In the 13 December 2026 batch, Flash-Lite turned one-word choices into English (« est » → « It's »), music or another word (« tu » → « tout »). Re-recording them live on Flash fixed most; a transcript of a single word is itself unreliable, so homophones (« chante / chantes », « irai / irez ») were accepted by reading, and two unclear clips were bundled with an approval naming the parent's listen as outstanding.
- **Lone words need an explicit language parameter and an unhinted language check.** On 14 December 2026 the parent played _Conjugaison 1 : le présent_ and heard question 1's « Elles » spoken like English _else_ (and an audit also caught Batch-recorded « est » spoken as English _east_). Batch rows previously sent bare text with no `languageCode`, while the French-prompted transcript check still wrote « elles » and `french_sound` stripped silent endings. Passing `speech_code` (`fr-FR`) on every TTS call and gating bundles on an unhinted `language-check` fixes this structurally ([#264](https://github.com/hershalpandya/WorksheetPlay/issues/264)).
- **A blank after « Toi, » is filled in.** « Toi, … danses bien ! » was read « Toi, tu danses » or « Toi, on danse » until a recording left the blank silent. Check every quote-initial blank in the transcripts.
- **A voice instruction in a hint is read as one.** « Lis le tableau à voix basse » was refused by the read-aloud script as an instruction to the voice; write « dans ta tête ».

[eduscol]: https://eduscol.education.fr/document/31180/download
[cartes]: https://ien-montelimar.web.ac-grenoble.fr/sites/default/files/Media/document/etude_de_la_langue_des_cartes_a_conjuguer.pdf
[dingo]: https://www.ludum.fr/avec-des-enfants-5-7-ans/conjudingo-ce1-9466
[pass]: https://www.pass-education.fr/tdm-conjugaison-francais-ce1-jeux-educatifs-jpd/
[paul]: https://chezmonsieurpaul.org/wp-content/uploads/2022/03/CM1-Le-verbe-et-son-infinitif-Exercices.pdf

Sources accessed on 1 December 2026, through search results and their summaries; none of the documents was read in full.
