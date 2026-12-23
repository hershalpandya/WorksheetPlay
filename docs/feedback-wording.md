# Feedback wording for worksheet games

Feedback in a game helps the child learn how to succeed, not only whether they were right. Apply these rules to every `retryFeedback`, `correctFeedback` and `completionMessage` in a new draft or a parent correction. The family adopted them in [#42](https://github.com/hershalpandya/AppForKids/issues/42) from recommendation R8 and conflict C5 of the [design research](kids-app-design-research.md#recommendations). Feedback about the task and the process works better than feedback about the child, and praising intelligence lowers persistence after failure ([research findings](kids-app-design-research.md#3-feedback-motivation-and-rewards)).

| Field               | It names                                                          | Example                                             |
| ------------------- | ----------------------------------------------------------------- | --------------------------------------------------- |
| `retryFeedback`     | A strategy the child can use on the next try, without the answer. | « Compte chaque étoile une fois, puis réessaie. »   |
| `correctFeedback`   | The answer, and what the child did to find it.                    | « Oui, tu as compté 4 étoiles ! »                   |
| `completionMessage` | The work done in the round.                                       | « Bravo, tu as compté tous les groupes d’étoiles. » |

## Retry hints

- Give an action the child can do now: count, point, compare, reread the sentence, try the word in the sentence. « Compte la première ligne, puis continue sur la suivante. »
- In a language exercise, put the word back in its context and ask about its meaning. « Le spectacle va commencer. Quel mot dit aussi qu’il va se mettre en route ? »
- Make the hint clear to a child who only hears it once: it is about the choice they must make now, and a question in it has a useful answer, not « none of these » ([A74](pre-publication-checklist.md#5-a-question-that-makes-sense-read-aloud)).
- Keep the hint short, encouraging and specific to the item, so a second wrong answer brings the same useful strategy.

## Praise

- Describe what the child did: « Tu as compté chaque étoile. », « Tu as trouvé le mot de même sens. » A short « Bravo » or « Oui ! » before it is fine.
- Keep praise about the task, never the child's ability: « Tu as compté chaque étoile. » rather than « Tu es très intelligent ».
- Keep each message about this child's play in this round. Results are information only, the child's own ★ and best result shown after play, so messages promise nothing in advance and leave other children out.

## Story lines

A game's optional `story` ([game mechanics](game-mechanics.md)) follows the same rules. The clay snail tells the `intro` before play and the `ending` after it.

- Frame the task as something to do together: « Aide l’escargot à traverser la rivière : chaque bonne réponse pose une pierre. »
- Never pressure, hurry or guilt-trip: no « vite », no countdown, no « ne déçois pas l’escargot ».
- Promise nothing. The ending describes what was done, like a `completionMessage`, never a prize, a gift or a next level: « Bravo, l’escargot est de l’autre côté ! »
- Call it « l’escargot », « de slak » or "the snail". It has no name.

## Level

Keep each message within the year's sentence length in the [French level guidance](french-level-guidance.md#practical-guidance-per-level-for-app-text). Naming what the child did uses « tu as » with a past participle (« tu as compté », « tu as trouvé »), which the approved P1 starter already uses in its completion message.
