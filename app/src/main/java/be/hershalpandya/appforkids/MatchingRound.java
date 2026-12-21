package be.hershalpandya.appforkids;

import java.util.ArrayList;
import java.util.List;

/** One play of a matching game: tap a left word, then its right partner. */
final class MatchingRound implements Round {
  static final int NO_SELECTION = BoardRound.NO_SELECTION;

  private final List<GameDefinition.Pair> pairs;
  private final BoardRound board;

  /** Starts a round on one set of the game's pairs, chosen at random. */
  static MatchingRound start(GameDefinition game) {
    int forms = game.pairForms.size();
    int variant = forms == 1 ? 0 : GameRound.shuffler.nextInt(forms);
    List<GameDefinition.Pair> pairs = game.pairForms.get(variant);
    return new MatchingRound(
        pairs, BoardRound.start(game.revision, variant, pairs.size(), pairs.size(), hints(pairs)));
  }

  private MatchingRound(List<GameDefinition.Pair> pairs, BoardRound board) {
    this.pairs = pairs;
    this.board = board;
  }

  private static BoardRound.Hints hints(List<GameDefinition.Pair> pairs) {
    return new BoardRound.Hints() {
      @Override
      public int target(int tile) {
        return tile;
      }

      @Override
      public String retry(int tile) {
        return pairs.get(tile).retryFeedback;
      }

      @Override
      public String correct(int tile) {
        return pairs.get(tile).correctFeedback;
      }

      @Override
      public GamePresentation presentation(int tile, String role) {
        return pairs.get(tile).presentation(role);
      }
    };
  }

  /** The round {@code progress} saved for {@code game}, or null when it does not fit the game. */
  static MatchingRound restore(GameDefinition game, ExerciseProgress progress) {
    if (progress == null || progress.type != GameDefinition.Type.MATCHING) return null;
    int variant = progress.variants.isEmpty() ? 0 : progress.variants.get(0);
    List<GameDefinition.Pair> pairs = game.pairsFor(variant);
    BoardRound board =
        BoardRound.restore(
            progress.revision,
            variant,
            pairs.size(),
            pairs.size(),
            hints(pairs),
            progress.boardDone,
            progress.attempts,
            progress.boardSelected,
            progress.boardFeedback,
            progress.tried);
    return board == null ? null : new MatchingRound(pairs, board);
  }

  List<GameDefinition.Pair> pairs() {
    return pairs;
  }

  int variant() {
    return board.variant();
  }

  @Override
  public ExerciseProgress progress() {
    return board.progress(GameDefinition.Type.MATCHING);
  }

  ArrayList<Integer> attemptCounts() {
    return board.attemptCounts();
  }

  @Override
  public int score() {
    return board.score();
  }

  /**
   * The points line on the board: the chosen word's pair and its value, the pair just matched and
   * what it won, or only the score while no word is chosen.
   */
  @Override
  public PointsLine pointsLine() {
    return board.pointsLine();
  }

  int selected() {
    return board.selected();
  }

  ArrayList<Integer> matchedPairs() {
    return board.doneItems();
  }

  int matchedCount() {
    return board.answeredCount();
  }

  @Override
  public int answeredCount() {
    return board.answeredCount();
  }

  @Override
  public int itemCount() {
    return board.itemCount();
  }

  /** Whether the chosen word was already tried, wrongly, with this right-hand word. */
  boolean isTried(int pair) {
    return board.isTried(pair);
  }

  boolean isMatched(int pair) {
    return board.isDone(pair);
  }

  @Override
  public boolean isComplete() {
    return board.isComplete();
  }

  String feedbackMessage() {
    return board.feedbackMessage();
  }

  GamePresentation feedbackPresentation() {
    return board.feedbackPresentation();
  }

  void select(int pair) {
    board.select(pair);
  }

  boolean match(int pair) {
    if (board.selected() == NO_SELECTION || isMatched(pair)) return false;
    return board.attempt(pair);
  }
}
