package be.hershalpandya.appforkids;

import java.util.ArrayList;
import java.util.List;

/**
 * The state and rules a matching round and a sorting round share: tiles the child picks one at a
 * time, each tried until it is done, scored 2, 1 or 0 by its tries (ADR 0007). A tile is a pair's
 * left word or a sorting item; the round on top decides what counts as the right answer and passes
 * it to {@link #attempt}.
 *
 * <p>This class also owns the one check that decides whether a saved place fits a board.
 */
final class BoardRound {
  static final int NO_SELECTION = -1;

  /**
   * The messages a tile shows, which the games keep per pair or per item. A plain interface rather
   * than java.util.function, which needs API 24 (the app supports 23).
   */
  interface Hints {
    /** The target that is the right answer for {@code tile}: a right-hand word or a basket. */
    int target(int tile);

    /** The hint for {@code tile} after a wrong answer. */
    String retry(int tile);

    /** The message for {@code tile} after a right answer. */
    String correct(int tile);

    /**
     * How {@code tile}'s message is shown, for {@code role} "retryFeedback" or "correctFeedback".
     */
    GamePresentation presentation(int tile, String role);
  }

  private final int revision;
  private final int variant;
  private final int size;

  /** How many targets a tile can be tried on: right-hand words or baskets. */
  private final int targets;

  private final Hints hints;

  /** The tiles done, in the order they were done. */
  private final ArrayList<Integer> done;

  private final int[] attempts;
  private int selected;
  private String feedback;

  /** The wrong targets the chosen tile was already tried on: they cost nothing again. */
  private final ArrayList<Integer> tried;

  private BoardRound(
      int revision,
      int variant,
      int size,
      int targets,
      Hints hints,
      ArrayList<Integer> done,
      int[] attempts,
      int selected,
      String feedback,
      ArrayList<Integer> tried) {
    this.revision = revision;
    this.variant = variant;
    this.size = size;
    this.targets = targets;
    this.tried = tried;
    this.hints = hints;
    this.done = done;
    this.attempts = attempts;
    this.selected = selected;
    this.feedback = feedback;
  }

  /** A board of {@code size} tiles and {@code targets} targets with nothing done or chosen. */
  static BoardRound start(int revision, int variant, int size, int targets, Hints hints) {
    return new BoardRound(
        revision,
        variant,
        size,
        targets,
        hints,
        new ArrayList<>(),
        new int[size],
        NO_SELECTION,
        null,
        new ArrayList<>());
  }

  /**
   * The board a saved place describes, or null when it does not fit: a wrong count of tries, a
   * negative one, a tile done twice or without a try, a chosen tile that is done, or a message that
   * is not the one the board would show.
   */
  static BoardRound restore(
      int revision,
      int variant,
      int size,
      int targets,
      Hints hints,
      List<Integer> savedDone,
      List<Integer> savedAttempts,
      int selected,
      String feedback,
      List<Integer> savedTried) {
    if (size == 0 || savedAttempts.size() != size || selected < NO_SELECTION || selected >= size) {
      return null;
    }
    int[] attempts = new int[size];
    for (int i = 0; i < size; i++) {
      attempts[i] = savedAttempts.get(i);
      if (attempts[i] < 0) return null;
    }
    ArrayList<Integer> restored = new ArrayList<>();
    for (Integer index : savedDone) {
      if (index == null
          || index < 0
          || index >= size
          || index == selected
          || restored.contains(index)
          || attempts[index] == 0) {
        return null;
      }
      restored.add(index);
    }
    if (feedback != null) {
      String expected =
          selected != NO_SELECTION
              ? hints.retry(selected)
              : restored.isEmpty() ? null : hints.correct(restored.get(restored.size() - 1));
      if (!feedback.equals(expected)) return null;
      if (selected != NO_SELECTION && attempts[selected] == 0) return null;
    }
    ArrayList<Integer> triedTargets = new ArrayList<>();
    if (!savedTried.isEmpty()) {
      // Only the chosen tile has tried targets, and never more than it has tries, nor the right
      // one.
      if (selected == NO_SELECTION || savedTried.size() > attempts[selected]) return null;
      for (Integer target : savedTried) {
        if (target == null
            || target < 0
            || target >= targets
            || target == hints.target(selected)
            || triedTargets.contains(target)) {
          return null;
        }
        triedTargets.add(target);
      }
    }
    return new BoardRound(
        revision,
        variant,
        size,
        targets,
        hints,
        restored,
        attempts,
        selected,
        feedback,
        triedTargets);
  }

  /** The place to save for a board of {@code type}, in the fields both boards save in. */
  ExerciseProgress progress(GameDefinition.Type type) {
    ArrayList<Integer> counts = attemptCounts();
    ArrayList<Integer> doneNow = doneItems();
    ExerciseProgress place =
        type == GameDefinition.Type.SORTING
            ? ExerciseProgress.sorting(revision, doneNow, counts, selected, feedback, variant)
            : ExerciseProgress.matching(revision, doneNow, counts, selected, feedback, variant);
    return place.withTried(tried);
  }

  int variant() {
    return variant;
  }

  int selected() {
    return selected;
  }

  ArrayList<Integer> doneItems() {
    return new ArrayList<>(done);
  }

  ArrayList<Integer> attemptCounts() {
    ArrayList<Integer> counts = new ArrayList<>();
    for (int attempt : attempts) counts.add(attempt);
    return counts;
  }

  boolean isDone(int tile) {
    return done.contains(tile);
  }

  /** The tile done last, or {@link #NO_SELECTION} before any. */
  int lastDone() {
    return done.isEmpty() ? NO_SELECTION : done.get(done.size() - 1);
  }

  /** Whether the chosen tile was already tried, wrongly, on {@code target}. */
  boolean isTried(int target) {
    return tried.contains(target);
  }

  /** Chooses a tile still waiting, which clears the last message. */
  void select(int tile) {
    if (!isDone(tile)) {
      if (tile != selected) tried.clear();
      selected = tile;
      feedback = null;
    }
  }

  /**
   * Counts a try of the chosen tile on {@code target}: done and no longer chosen when it is the
   * right one, still chosen with its hint when not. False, with nothing counted, when no tile is
   * chosen or the chosen tile was already tried on this wrong target.
   */
  boolean attempt(int target) {
    if (selected == NO_SELECTION) return false;
    int tile = selected;
    boolean right = target == hints.target(tile);
    if (!right && tried.contains(target)) return false;
    attempts[tile]++;
    if (right) {
      tried.clear();
      done.add(tile);
      selected = NO_SELECTION;
      feedback = hints.correct(tile);
    } else {
      tried.add(target);
      feedback = hints.retry(tile);
    }
    return true;
  }

  int score() {
    int score = 0;
    for (int index : done) score += GameRound.points(attempts[index]);
    return score;
  }

  /**
   * The points line on the board: the chosen tile and its value, the tile just done and what it
   * won, or only the score while no tile is chosen.
   */
  PointsLine pointsLine() {
    int maximum = GameRound.maximum(size);
    if (selected != NO_SELECTION) return PointsLine.atStake(attempts[selected], score(), maximum);
    if (feedback != null && !done.isEmpty()) {
      return PointsLine.won(attempts[lastDone()], score(), maximum);
    }
    return PointsLine.scoreOnly(score(), maximum);
  }

  String feedbackMessage() {
    return feedback;
  }

  GamePresentation feedbackPresentation() {
    if (feedback == null) return GamePresentation.NONE;
    if (selected != NO_SELECTION) return hints.presentation(selected, "retryFeedback");
    if (done.isEmpty()) return GamePresentation.NONE;
    return hints.presentation(lastDone(), "correctFeedback");
  }

  int answeredCount() {
    return done.size();
  }

  int itemCount() {
    return size;
  }

  boolean isComplete() {
    return done.size() == size;
  }
}
