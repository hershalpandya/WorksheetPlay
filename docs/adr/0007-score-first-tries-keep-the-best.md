---
status: accepted
---

# Score first tries and keep each child's best score

PR #89 (issue #88) added scores. On 30 November 2026 the parent confirmed how they work (#92).

Each question or matching pair is worth 2 points on the first try and 1 point on the second. A
third or later try earns 0 points. A game's maximum is 2 points per question or pair. A finished
game stores its score for that game revision. A replay replaces it only with a higher score, so
the app keeps the child's best. A result saved before scoring has no score and is replaced by the
next finished game.

The child sees « ★ Jeu terminé » and « Meilleur score : x/y » on the game's card (no play time, no
attempt history). A game in progress shows « En cours : points/maximum · answered/total éléments ».
Espace parents lists both for every child. Scores stay on the tablet with the profiles.

During play, the child sees how many questions, pairs or cards are left to work through. Every
round screen shows the available or awarded points and the score so far, before a try too
([ADR 0014](0014-play-session-owns-saving.md)). A game counts as finished on its last answer. Two blossoms
(`symbol_point`) show what the question or chosen item is still worth after a wrong try. A right
answer adds « +2 », « +1 » or « 0 ». TalkBack reads the full score description. The completion
screen shows the round's total. The scoring controls use blossoms so they are distinct from the
stars children count in the games. This display follows the usability review in #238.

Play time (#107) is the seconds the game spends on screen, paused when the app leaves the
foreground or the child returns to the catalogue, and resumed from the saved place. Espace parents
adds it to « Meilleur score » and « En cours »; the child's card does not show it. The time belongs
to the best score: an equal score replaces the stored best only when it was faster (or when the
previous best was untimed). A result or saved place from before timing has no time and shows none.

Espace parents also records and displays each child's completed attempt count and recent attempt
history alongside the best score:

- Up to the 20 most recent completed attempts are kept, ordered newest first, with each attempt's
  score, play time if timed, and completion timestamp when recorded.
- For each finished game, the parent sees the best score, play time, total completed attempts, the
  latest attempt when more than one attempt was completed, and an expandable recent attempt history.
- Legacy results saved before attempt tracking remain valid and display as 1 attempt with no stored
  history details.
- Retries still never lower the best score, and the child's card continues to show only the best
  score.

As [ADR 0005](0005-selectable-looks-with-generated-pictures.md) says, a look never changes how a
game is scored.

## Consequences

- A retry never lowers what a child has already shown. The child's card shows only the best result;
  the parent now sees both the best result and recent completed attempts (without changing the 2/1/0
  scoring rule).
- The 2/1/0 rule lives in `GameRound.points`, which `BoardRound` also uses. A change to the rule
  needs a new ADR.
- Score lines have no 🔊 until their number clips are recorded and approved.
