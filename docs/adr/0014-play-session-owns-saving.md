---
status: accepted
---

# One play session saves the round, and a game finishes on its last answer

On 20 December 2026 the parent saw a finished game still marked « En cours » on the family tablet,
and a question screen with no score (#285). The cause was in how the screens shared one round.
Each screen saved the round itself. The result was written only when the child tapped « Terminer ».
« Jouer » and « Rejouer » saved an empty place before the first answer. And the questions screen
showed the points only after a try.

## Decision

1. **A `PlaySession` is the only writer of saved places and results.** It holds one child's play of
   one game: the round, its play time and the question being reviewed. Every screen reports the
   child's move to it, whatever the mechanic, and never saves the round itself. All three apps
   share it.
2. **A game finishes on its last answer.** The session saves the result as soon as the round is
   complete, keeping the best score as [ADR 0007](0007-score-first-tries-keep-the-best.md) says, and
   clears the saved place. « Terminer » only shows the end screen. Once a round is complete, nothing
   writes a saved place for it again.
3. **A new round saves nothing until the child's first move.** Opening or replaying a finished game
   shows its instructions and its best score, never an empty « En cours ».
4. **A wrong answer already tried costs nothing again.** The questions screen disables a tried
   wrong choice. A board disables the wrong targets tried by the chosen tile, until another tile is
   chosen. The saved place keeps these tries, so a resumed round disables the same controls.
5. **The score shows on every round screen.** Before a try, the points card shows what the
   question, pair or item is worth and the score so far. `Round` gives one points line for every
   mechanic.
6. **A child can review earlier questions, view-only.** From the second question on, « Question
   précédente » shows an earlier question with its right answer marked and its choices disabled.
   Nothing in a review counts as a try or saves anything. Matching and sorting boards need no review,
   because the done pairs and items stay on the board.
7. **The catalogue keeps its order.** A game in progress keeps its « En cours » line where it is,
   instead of moving to the top.

## Consequences

- A child who leaves after the last answer keeps the result. The parent sees « Meilleur score » for
  every game that was answered to the end.
- `PlaySession` has no Android views and takes a `Clock`, so its JVM tests set the time and use the
  real `LocalData`. The clock is the only stand-in, beside
  [ADR 0013](0013-screen-tests-behind-a-fake-host.md)'s fake host.
- A new screen or mechanic reports moves to the session. It does not call `LocalData` to save a
  round.
- With only two choices or two baskets, an item now scores at least 1, since its one wrong answer
  can be tried only once. Three or more choices can still reach 0, as ADR 0007 says.
- « Question précédente » reuses the back symbol, as
  [ADR 0004](0004-keep-current-play-loop-symbols.md) keeps the current play-loop pictures.
- The review position is not saved, so a rotation during a review returns to the question in play.
- The review buttons and the right-answer line need their own read-aloud clips in each app.
