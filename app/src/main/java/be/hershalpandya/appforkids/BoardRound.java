package be.hershalpandya.appforkids;

import java.util.ArrayList;
import java.util.List;

/**
 * One play of a board game, matching or sorting: tiles the child picks one at a time, each tried
 * until it is done, scored 2, 1 or 0 by its tries (ADR 0007). A tile is a pair's left word or a
 * sorting item; its right target is the matching right-hand word or the item's basket.
 *
 * <p>This class owns the single check that decides whether a saved place fits a board.
 */
final class BoardRound implements Round {
  static final int NO_SELECTION = -1;

  /** What the message now showing says about the last try. */
  enum Verdict {
    /** No message shows. */
    NONE,
    /** The message is for a tile just done. */
    RIGHT,
    /** The message is the chosen tile's hint after a wrong target. */
    RETRY
  }

  /**
   * The messages a tile shows, which games keep per pair or per item. A plain interface rather than
   * java.util.function, which needs API 24 (the app supports 23).
   */
  private interface Hints {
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

  private final GameDefinition.Type type;
  private final List<GameDefinition.Pair> pairs;
  private final List<GameDefinition.Item> items;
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
      GameDefinition.Type type,
      List<GameDefinition.Pair> pairs,
      List<GameDefinition.Item> items,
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
    this.type = type;
    this.pairs = pairs;
    this.items = items;
    this.revision = revision;
    this.variant = variant;
    this.size = size;
    this.targets = targets;
    this.hints = hints;
    this.done = done;
    this.attempts = attempts;
    this.selected = selected;
    this.feedback = feedback;
    this.tried = tried;
  }

  /** Starts a matching or sorting round on one set of the game's tiles, chosen at random. */
  static BoardRound start(GameDefinition game) {
    if (game.type == GameDefinition.Type.SORTING) {
      int variant = pickVariant(game.itemForms.size());
      List<GameDefinition.Item> items = game.itemForms.get(variant);
      return new BoardRound(
          game.type,
          List.of(),
          items,
          game.revision,
          variant,
          items.size(),
          game.baskets.size(),
          itemHints(items),
          new ArrayList<>(),
          new int[items.size()],
          NO_SELECTION,
          null,
          new ArrayList<>());
    }
    int variant = pickVariant(game.pairForms.size());
    List<GameDefinition.Pair> pairs = game.pairForms.get(variant);
    return new BoardRound(
        game.type,
        pairs,
        List.of(),
        game.revision,
        variant,
        pairs.size(),
        pairs.size(),
        pairHints(pairs),
        new ArrayList<>(),
        new int[pairs.size()],
        NO_SELECTION,
        null,
        new ArrayList<>());
  }

  /**
   * The board round {@code progress} describes, or null when it does not fit {@code game}: a wrong
   * mechanic or revision, wrong count of tries, negative count, tile done twice or without a try,
   * chosen tile that is done, message that is not the one the board would show, or invalid tried
   * targets.
   */
  static BoardRound restore(GameDefinition game, ExerciseProgress progress) {
    if (progress == null || progress.type != game.type) return null;
    if (game.type != GameDefinition.Type.MATCHING && game.type != GameDefinition.Type.SORTING) {
      return null;
    }
    int variant = progress.variants.isEmpty() ? 0 : progress.variants.get(0);
    List<GameDefinition.Pair> pairs = List.of();
    List<GameDefinition.Item> items = List.of();
    int size;
    int targets;
    Hints hints;
    if (game.type == GameDefinition.Type.SORTING) {
      items = game.itemsFor(variant);
      size = items.size();
      targets = game.baskets.size();
      hints = itemHints(items);
    } else {
      pairs = game.pairsFor(variant);
      size = pairs.size();
      targets = size;
      hints = pairHints(pairs);
    }
    List<Integer> savedDone = progress.boardDone;
    List<Integer> savedAttempts = progress.attempts;
    int selected = progress.boardSelected;
    String feedback = progress.boardFeedback;
    List<Integer> savedTried = progress.tried;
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
        game.type,
        pairs,
        items,
        progress.revision,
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

  private static int pickVariant(int forms) {
    return forms == 1 ? 0 : GameRound.shuffler.nextInt(forms);
  }

  private static Hints pairHints(List<GameDefinition.Pair> pairs) {
    return new Hints() {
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

  private static Hints itemHints(List<GameDefinition.Item> items) {
    return new Hints() {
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

  GameDefinition.Type type() {
    return type;
  }

  List<GameDefinition.Pair> pairs() {
    return pairs;
  }

  List<GameDefinition.Item> items() {
    return items;
  }

  /** The place to save for this board, in the fields both board mechanics share. */
  @Override
  public ExerciseProgress progress() {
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
   * chosen, a matching target is already done, or the chosen tile was already tried on this wrong
   * target.
   */
  boolean attempt(int target) {
    if (selected == NO_SELECTION || (type == GameDefinition.Type.MATCHING && isDone(target))) {
      return false;
    }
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

  @Override
  public int score() {
    int score = 0;
    for (int index : done) score += GameRound.points(attempts[index]);
    return score;
  }

  /**
   * The points line on the board: the chosen tile and its value, the tile just done and what it
   * won, or only the score while no tile is chosen.
   */
  @Override
  public PointsLine pointsLine() {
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

  /** A retry hint keeps its tile chosen and a right try clears it, so a restored board agrees. */
  Verdict verdict() {
    if (feedback == null) return Verdict.NONE;
    return selected == NO_SELECTION ? Verdict.RIGHT : Verdict.RETRY;
  }

  GamePresentation feedbackPresentation() {
    Verdict verdict = verdict();
    if (verdict == Verdict.NONE) return GamePresentation.NONE;
    if (verdict == Verdict.RETRY) return hints.presentation(selected, "retryFeedback");
    if (done.isEmpty()) return GamePresentation.NONE;
    return hints.presentation(lastDone(), "correctFeedback");
  }

  @Override
  public int answeredCount() {
    return done.size();
  }

  @Override
  public int itemCount() {
    return size;
  }

  @Override
  public boolean isComplete() {
    return done.size() == size;
  }
}
