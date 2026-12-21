package be.hershalpandya.appforkids;

import java.util.ArrayList;
import java.util.List;
import java.util.Random;

final class GameRound implements Round {
  enum Feedback {
    NONE,
    RETRY,
    CORRECT
  }

  /**
   * Shuffles a game's questions when it asks for it. A test hook: tests replace it for a fixed
   * order and restore it through {@code TestHooks}.
   */
  static Random shuffler = new Random();

  private final GameDefinition game;
  private int questionIndex;
  private Feedback feedback;
  private final int[] attempts;

  /** The choices already tried, wrongly, on the question in play: they cost nothing again. */
  private final ArrayList<Integer> tried;

  /** Which of the game's questions comes at each step of this round. */
  private final int[] order;

  /** Which form of each question this round asks: 0 is the question itself, then its variations. */
  private final int[] variants;

  GameRound(GameDefinition game) {
    this(
        game,
        0,
        Feedback.NONE,
        new int[game.questions.size()],
        newOrder(game),
        newVariants(game),
        new ArrayList<>());
  }

  private GameRound(
      GameDefinition game,
      int questionIndex,
      Feedback feedback,
      int[] attempts,
      int[] order,
      int[] variants,
      ArrayList<Integer> tried) {
    this.tried = tried;
    this.variants = variants;
    this.game = game;
    this.questionIndex = questionIndex;
    this.feedback = feedback;
    this.attempts = attempts;
    this.order = order;
  }

  private static int[] newOrder(GameDefinition game) {
    int[] order = identity(game.questions.size());
    if (!game.shuffled) return order;
    for (int i = order.length - 1; i > 0; i--) {
      int j = shuffler.nextInt(i + 1);
      int swap = order[i];
      order[i] = order[j];
      order[j] = swap;
    }
    return order;
  }

  private static int[] newVariants(GameDefinition game) {
    int[] variants = new int[game.questions.size()];
    for (int i = 0; i < variants.length; i++) {
      int forms = game.questions.get(i).variations.size() + 1;
      variants[i] = forms == 1 ? 0 : shuffler.nextInt(forms);
    }
    return variants;
  }

  private static int[] identity(int size) {
    int[] order = new int[size];
    for (int i = 0; i < size; i++) order[i] = i;
    return order;
  }

  static GameRound restore(GameDefinition game, ExerciseProgress progress) {
    if (progress == null
        || progress.type != GameDefinition.Type.TAP_TO_CHOOSE
        || progress.attempts.size() != game.questions.size()
        || progress.questionIndex < 0
        || progress.questionIndex >= game.questions.size()) return null;
    int[] attempts = new int[progress.attempts.size()];
    for (int i = 0; i < attempts.length; i++) {
      attempts[i] = progress.attempts.get(i);
      if (attempts[i] < 0 || (i < progress.questionIndex && attempts[i] == 0)) return null;
      if (i > progress.questionIndex && attempts[i] != 0) return null;
    }
    Feedback feedback = progress.questionFeedback;
    if ((feedback == Feedback.NONE && attempts[progress.questionIndex] != 0)
        || (feedback != Feedback.NONE && attempts[progress.questionIndex] == 0)) return null;
    int[] order = identity(attempts.length);
    if (!progress.order.isEmpty()) {
      if (progress.order.size() != attempts.length) return null;
      boolean[] seen = new boolean[attempts.length];
      for (int i = 0; i < order.length; i++) {
        int index = progress.order.get(i);
        if (index < 0 || index >= order.length || seen[index]) return null;
        seen[index] = true;
        order[i] = index;
      }
    }
    int[] variants = new int[attempts.length];
    if (!progress.variants.isEmpty()) {
      if (progress.variants.size() != attempts.length) return null;
      for (int i = 0; i < variants.length; i++) {
        variants[i] = progress.variants.get(i);
        if (variants[i] < 0 || variants[i] > game.questions.get(i).variations.size()) return null;
      }
    }
    GameRound round =
        new GameRound(
            game, progress.questionIndex, feedback, attempts, order, variants, new ArrayList<>());
    int choices = round.question().choices.size();
    int right = round.question().choices.indexOf(round.question().answer);
    if (progress.tried.size() > attempts[progress.questionIndex]) return null;
    for (int choice : progress.tried) {
      if (choice < 0 || choice >= choices || choice == right || round.tried.contains(choice)) {
        return null;
      }
      round.tried.add(choice);
    }
    return round;
  }

  GameDefinition.Question question() {
    return question(questionIndex);
  }

  /** The question asked at {@code position} of this round, in the form this round chose. */
  GameDefinition.Question question(int position) {
    int slot = order[position];
    return game.questions.get(slot).forms().get(variants[slot]);
  }

  /** How many tries the question at {@code position} took. */
  int attempts(int position) {
    return attempts[position];
  }

  /** The points the question at {@code position} won: 2, 1 or 0 (ADR 0007). */
  int pointsWon(int position) {
    return points(attempts[position]);
  }

  /** Whether choice {@code index} of the question in play was already tried, wrongly. */
  boolean isTried(int index) {
    return tried.contains(index);
  }

  /** The form chosen for each question, saved so a resumed round asks the same ones. */
  List<Integer> variants() {
    List<Integer> values = new ArrayList<>();
    for (int variant : variants) values.add(variant);
    return values;
  }

  /** The play order, saved so a resumed round asks the same questions in the same order. */
  List<Integer> order() {
    List<Integer> values = new ArrayList<>();
    for (int index : order) values.add(index);
    return values;
  }

  int questionIndex() {
    return questionIndex;
  }

  /** The 0-based index of the current question in {@code game.questions}, before shuffling. */
  int sourceIndex() {
    return order[questionIndex];
  }

  int questionCount() {
    return game.questions.size();
  }

  @Override
  public int itemCount() {
    return questionCount();
  }

  @Override
  public boolean isComplete() {
    return isLastQuestion() && isAnswered();
  }

  @Override
  public ExerciseProgress progress() {
    return ExerciseProgress.questions(
            game.revision, questionIndex, feedback, attemptCounts(), order(), variants())
        .withTried(tried);
  }

  Feedback feedback() {
    return feedback;
  }

  List<Integer> attemptCounts() {
    List<Integer> counts = new ArrayList<>();
    for (int attempt : attempts) counts.add(attempt);
    return counts;
  }

  @Override
  public int answeredCount() {
    return questionIndex + (isAnswered() ? 1 : 0);
  }

  @Override
  public int score() {
    int solved = answeredCount();
    int score = 0;
    for (int i = 0; i < solved; i++) score += points(attempts[i]);
    return score;
  }

  /** The points line under « Question n sur m »: this question's value, or what it just won. */
  @Override
  public PointsLine pointsLine() {
    int attemptsSoFar = attempts[questionIndex];
    int maximum = maximum(questionCount());
    return isAnswered()
        ? PointsLine.won(attemptsSoFar, score(), maximum)
        : PointsLine.atStake(attemptsSoFar, score(), maximum);
  }

  /** A game's maximum score: 2 points for each question or pair (ADR 0007). */
  static int maximum(int items) {
    return 2 * items;
  }

  static int points(int attempts) {
    if (attempts <= 0 || attempts >= 3) return 0;
    return attempts == 1 ? 2 : 1;
  }

  /**
   * Counts a try. False, with nothing counted, when the question is already answered or the choice
   * is a wrong one already tried: a repeated tap on it costs nothing.
   */
  boolean answer(String choice) {
    if (isAnswered()) return false;
    boolean right = question().answer.equals(choice);
    int index = question().choices.indexOf(choice);
    if (!right && tried.contains(index)) return false;
    attempts[questionIndex]++;
    if (right) {
      feedback = Feedback.CORRECT;
    } else {
      feedback = Feedback.RETRY;
      if (index >= 0) tried.add(index);
    }
    return true;
  }

  String feedbackMessage() {
    switch (feedback) {
      case RETRY:
        return question().retryFeedback;
      case CORRECT:
        return question().correctFeedback;
      default:
        return null;
    }
  }

  boolean isAnswered() {
    return feedback == Feedback.CORRECT;
  }

  boolean isLastQuestion() {
    return questionIndex + 1 == questionCount();
  }

  boolean advanceToNextQuestion() {
    if (!isAnswered()) {
      throw new IllegalStateException("Answer the question before moving on");
    }
    if (isLastQuestion()) {
      return false;
    }
    questionIndex++;
    feedback = Feedback.NONE;
    tried.clear();
    return true;
  }
}
