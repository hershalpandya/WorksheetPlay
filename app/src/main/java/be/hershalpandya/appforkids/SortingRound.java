package be.hershalpandya.appforkids;

import java.util.ArrayList;
import java.util.List;

/**
 * One play of a sorting game: the child picks an item, then the basket it belongs in. A right
 * basket sorts the item; a wrong one keeps it chosen and shows its hint. Each item scores 2, 1 or 0
 * points by its tries (ADR 0007).
 */
final class SortingRound implements Round {
  static final int NO_SELECTION = -1;

  private final int revision;
  private final List<GameDefinition.Item> items;

  /** Which set of items this round sorts: 0 is the game's items, then its item variations. */
  private final int variant;

  /** Sorted items, in the order they were sorted. */
  private final ArrayList<Integer> sorted;

  private final int[] attempts;
  private int selected;
  private String feedback;

  private SortingRound(
      int revision,
      List<GameDefinition.Item> items,
      int variant,
      ArrayList<Integer> sorted,
      int[] attempts,
      int selected,
      String feedback) {
    this.revision = revision;
    this.items = items;
    this.variant = variant;
    this.sorted = sorted;
    this.attempts = attempts;
    this.selected = selected;
    this.feedback = feedback;
  }

  /** A round on one set of the game's items, chosen at random, with nothing sorted. */
  static SortingRound start(GameDefinition game) {
    int forms = game.itemForms.size();
    int variant = forms == 1 ? 0 : GameRound.shuffler.nextInt(forms);
    List<GameDefinition.Item> items = game.itemForms.get(variant);
    return new SortingRound(
        game.revision,
        items,
        variant,
        new ArrayList<>(),
        new int[items.size()],
        NO_SELECTION,
        null);
  }

  /** The round {@code progress} saved for {@code game}, or null when it does not fit the game. */
  static SortingRound restore(GameDefinition game, ExerciseProgress progress) {
    if (progress == null || progress.type != GameDefinition.Type.SORTING) return null;
    int variant = progress.variants.isEmpty() ? 0 : progress.variants.get(0);
    List<GameDefinition.Item> items = game.itemsFor(variant);
    int selected = progress.selectedPair;
    if (items.isEmpty()
        || progress.attempts.size() != items.size()
        || selected < NO_SELECTION
        || selected >= items.size()) {
      return null;
    }
    int[] attempts = new int[items.size()];
    for (int i = 0; i < attempts.length; i++) attempts[i] = progress.attempts.get(i);
    ArrayList<Integer> sorted = new ArrayList<>();
    for (Integer index : progress.matchedPairs) {
      if (index == null
          || index < 0
          || index >= items.size()
          || index == selected
          || sorted.contains(index)
          || attempts[index] == 0) {
        return null;
      }
      sorted.add(index);
    }
    String feedback = progress.matchingFeedback;
    if (feedback != null) {
      String expected =
          selected != NO_SELECTION
              ? items.get(selected).retryFeedback
              : sorted.isEmpty() ? null : items.get(sorted.get(sorted.size() - 1)).correctFeedback;
      if (!feedback.equals(expected)) return null;
      if (selected != NO_SELECTION && attempts[selected] == 0) return null;
    }
    return new SortingRound(
        progress.revision, items, variant, sorted, attempts, selected, feedback);
  }

  @Override
  public ExerciseProgress progress() {
    ArrayList<Integer> counts = new ArrayList<>();
    for (int attempt : attempts) counts.add(attempt);
    return ExerciseProgress.sorting(
        revision, new ArrayList<>(sorted), counts, selected, feedback, variant);
  }

  List<GameDefinition.Item> items() {
    return items;
  }

  int variant() {
    return variant;
  }

  int selected() {
    return selected;
  }

  boolean isSorted(int item) {
    return sorted.contains(item);
  }

  /** The item sorted last, or {@link #NO_SELECTION} before any. */
  int lastSorted() {
    return sorted.isEmpty() ? NO_SELECTION : sorted.get(sorted.size() - 1);
  }

  String feedbackMessage() {
    return feedback;
  }

  GamePresentation feedbackPresentation() {
    if (feedback == null) return GamePresentation.NONE;
    if (selected != NO_SELECTION) return items.get(selected).presentation("retryFeedback");
    if (sorted.isEmpty()) return GamePresentation.NONE;
    return items.get(lastSorted()).presentation("correctFeedback");
  }

  /** Chooses an item still waiting, which clears the last hint. */
  void select(int item) {
    if (!isSorted(item)) {
      selected = item;
      feedback = null;
    }
  }

  /**
   * Puts the chosen item in {@code basket}: sorted when it belongs there, still chosen with its
   * hint when not. False when no item is chosen, so nothing happened.
   */
  boolean sort(int basket) {
    if (selected == NO_SELECTION) return false;
    GameDefinition.Item item = items.get(selected);
    attempts[selected]++;
    if (item.basket == basket) {
      sorted.add(selected);
      selected = NO_SELECTION;
      feedback = item.correctFeedback;
    } else {
      feedback = item.retryFeedback;
    }
    return true;
  }

  /**
   * The points line on the board: the chosen item and its value, the item just sorted and what it
   * won, or only the score while no item is chosen.
   */
  PointsLine pointsLine() {
    int maximum = GameRound.maximum(items.size());
    if (selected != NO_SELECTION) return PointsLine.atStake(attempts[selected], score(), maximum);
    if (feedback != null && !sorted.isEmpty()) {
      return PointsLine.won(attempts[lastSorted()], score(), maximum);
    }
    return PointsLine.scoreOnly(score(), maximum);
  }

  @Override
  public int score() {
    int score = 0;
    for (int index : sorted) score += GameRound.points(attempts[index]);
    return score;
  }

  @Override
  public int answeredCount() {
    return sorted.size();
  }

  @Override
  public int itemCount() {
    return items.size();
  }

  @Override
  public boolean isComplete() {
    return sorted.size() == items.size();
  }
}
