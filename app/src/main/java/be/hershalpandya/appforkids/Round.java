package be.hershalpandya.appforkids;

/**
 * One play of one game, whatever its mechanic: a {@link GameRound} of questions, a {@link
 * MatchingRound} of pairs or a {@link SortingRound} of items to sort into baskets. A round knows
 * its score and turns itself into the saved place a child comes back to, so callers never branch on
 * the mechanic to save, resume, count or score it.
 */
interface Round {
  /** A new round of {@code game}, with its question order and forms or its set of pairs drawn. */
  static Round start(GameDefinition game) {
    switch (game.type) {
      case MATCHING:
        return MatchingRound.start(game);
      case SORTING:
        return SortingRound.start(game);
      default:
        return new GameRound(game);
    }
  }

  /**
   * The round {@code saved} describes, or null when there is nothing to resume: no saved place, a
   * place saved for another revision or mechanic of the game, or one that does not fit it.
   */
  static Round resume(GameDefinition game, ExerciseProgress saved) {
    if (saved == null || saved.revision != game.revision || saved.type != game.type) return null;
    switch (game.type) {
      case MATCHING:
        return MatchingRound.restore(game, saved);
      case SORTING:
        return SortingRound.restore(game, saved);
      default:
        return GameRound.restore(game, saved);
    }
  }

  /** Points won so far: 2 for each item right on the first try, 1 on the second (ADR 0007). */
  int score();

  /** Questions answered, pairs matched or items sorted. */
  int answeredCount();

  /** Questions, pairs or items in the round. */
  int itemCount();

  /** Whether every question is answered, every pair matched or every item sorted. */
  boolean isComplete();

  /**
   * What the points card shows now: what the question, chosen pair or chosen item is still worth,
   * what it just won, or only the score (ADR 0007).
   */
  PointsLine pointsLine();

  /** The saved place this round resumes from, without its play time. */
  ExerciseProgress progress();
}
