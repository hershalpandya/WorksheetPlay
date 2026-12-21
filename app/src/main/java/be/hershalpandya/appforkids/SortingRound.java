package be.hershalpandya.appforkids;

import java.util.List;

/**
 * One play of a sorting game: the child picks an item, then the basket it belongs in. A right
 * basket sorts the item; a wrong one keeps it chosen and shows its hint. Each item scores 2, 1 or 0
 * points by its tries (ADR 0007).
 */
final class SortingRound implements Round {
  static final int NO_SELECTION = BoardRound.NO_SELECTION;

  private final List<GameDefinition.Item> items;
  private final BoardRound board;

  private SortingRound(List<GameDefinition.Item> items, BoardRound board) {
    this.items = items;
    this.board = board;
  }

  private static BoardRound.Hints hints(List<GameDefinition.Item> items) {
    return new BoardRound.Hints() {
      @Override
      public int target(int tile) {
        return items.get(tile).basket;
      }

      @Override
      public String retry(int tile) {
        return items.get(tile).retryFeedback;
      }

      @Override
      public String correct(int tile) {
        return items.get(tile).correctFeedback;
      }

      @Override
      public GamePresentation presentation(int tile, String role) {
        return items.get(tile).presentation(role);
      }
    };
  }

  /** A round on one set of the game's items, chosen at random, with nothing sorted. */
  static SortingRound start(GameDefinition game) {
    int forms = game.itemForms.size();
    int variant = forms == 1 ? 0 : GameRound.shuffler.nextInt(forms);
    List<GameDefinition.Item> items = game.itemForms.get(variant);
    return new SortingRound(
        items,
        BoardRound.start(game.revision, variant, items.size(), game.baskets.size(), hints(items)));
  }

  /** The round {@code progress} saved for {@code game}, or null when it does not fit the game. */
  static SortingRound restore(GameDefinition game, ExerciseProgress progress) {
    if (progress == null || progress.type != GameDefinition.Type.SORTING) return null;
    int variant = progress.variants.isEmpty() ? 0 : progress.variants.get(0);
    List<GameDefinition.Item> items = game.itemsFor(variant);
    BoardRound board =
        BoardRound.restore(
            progress.revision,
            variant,
            items.size(),
            game.baskets.size(),
            hints(items),
            progress.boardDone,
            progress.attempts,
            progress.boardSelected,
            progress.boardFeedback,
            progress.tried);
    return board == null ? null : new SortingRound(items, board);
  }

  @Override
  public ExerciseProgress progress() {
    return board.progress(GameDefinition.Type.SORTING);
  }

  List<GameDefinition.Item> items() {
    return items;
  }

  int variant() {
    return board.variant();
  }

  int selected() {
    return board.selected();
  }

  boolean isSorted(int item) {
    return board.isDone(item);
  }

  /** The item sorted last, or {@link #NO_SELECTION} before any. */
  int lastSorted() {
    return board.lastDone();
  }

  String feedbackMessage() {
    return board.feedbackMessage();
  }

  GamePresentation feedbackPresentation() {
    return board.feedbackPresentation();
  }

  /** Whether the chosen item was already tried, wrongly, in this basket. */
  boolean isTried(int basket) {
    return board.isTried(basket);
  }

  /** Chooses an item still waiting, which clears the last hint. */
  void select(int item) {
    board.select(item);
  }

  /**
   * Puts the chosen item in {@code basket}: sorted when it belongs there, still chosen with its
   * hint when not. False when no item is chosen, so nothing happened.
   */
  boolean sort(int basket) {
    int selected = board.selected();
    if (selected == NO_SELECTION) return false;
    return board.attempt(basket);
  }

  /**
   * The points line on the board: the chosen item and its value, the item just sorted and what it
   * won, or only the score while no item is chosen.
   */
  @Override
  public PointsLine pointsLine() {
    return board.pointsLine();
  }

  @Override
  public int score() {
    return board.score();
  }

  @Override
  public int answeredCount() {
    return board.answeredCount();
  }

  @Override
  public int itemCount() {
    return board.itemCount();
  }

  @Override
  public boolean isComplete() {
    return board.isComplete();
  }
}
