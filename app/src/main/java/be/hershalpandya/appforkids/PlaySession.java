package be.hershalpandya.appforkids;

/**
 * One child's play of one game: the game, its {@link Round}, the {@link PlayTimer} for that round
 * and the position of the question being reviewed. It is the one place that writes a saved place or
 * a result to {@link LocalData}, so the rules live here and not in the screens (#285):
 *
 * <ul>
 *   <li>A new round writes nothing. A saved place is first written after the child's first move.
 *   <li>The move that completes the round records the result at once, keeps the best score (ADR
 *       0007) and clears the saved place. « Terminer » only shows the end screen.
 *   <li>Once the round is complete, nothing writes a saved place again.
 *   <li>With no child, as in the worksheet preview, nothing is saved.
 * </ul>
 *
 * It holds no Android views, so it is tested on the JVM.
 */
final class PlaySession {
  /** Milliseconds from any steady clock; replaced in tests. */
  interface Clock {
    long millis();
  }

  /** What a write did: it worked, or which kind of write failed, so the app can say so. */
  enum Save {
    OK,
    PROGRESS_FAILED,
    RESULT_FAILED
  }

  /** The review position while no earlier question is shown. */
  static final int NOT_REVIEWING = -1;

  private final LocalData data;
  private final Clock clock;
  private final PlayTimer timer = new PlayTimer();
  private LocalData.Child child;
  private GameDefinition game;
  private Round round;

  /** Whether the round has a saved place, or the child has made a move that would create one. */
  private boolean moved;

  /** Whether the result of the complete round is stored. */
  private boolean recorded;

  private int reviewPosition = NOT_REVIEWING;

  PlaySession(LocalData data, Clock clock) {
    this.data = data;
    this.clock = clock;
  }

  void setChild(LocalData.Child child) {
    this.child = child;
  }

  GameDefinition game() {
    return game;
  }

  Round round() {
    return round;
  }

  /** Opens a game at its instructions: no round yet. */
  void open(GameDefinition game) {
    this.game = game;
    clearRound();
  }

  /** Starts a new round of {@code game}. Nothing is saved until the child's first move. */
  void start(GameDefinition game) {
    this.game = game;
    round = Round.start(game);
    moved = false;
    recorded = false;
    reviewPosition = NOT_REVIEWING;
    timer.reset(0);
  }

  /**
   * Continues {@code round}, which came from a saved place (or, after a rotation, from the one kept
   * in memory), with the {@code savedSeconds} already played. {@code saved} says whether the child
   * has a saved place for it: a round restored after a rotation before the first move has none, and
   * still writes nothing until that move.
   */
  void attach(GameDefinition definition, Round round, int savedSeconds, boolean saved) {
    game = definition;
    this.round = round;
    moved = saved;
    recorded = false;
    reviewPosition = NOT_REVIEWING;
    timer.reset(savedSeconds);
  }

  /** Lets go of the game and its round, as when the child changes. */
  void close() {
    game = null;
    clearRound();
  }

  private void clearRound() {
    round = null;
    moved = false;
    recorded = false;
    reviewPosition = NOT_REVIEWING;
    timer.reset(0);
  }

  // The clock.

  /** Counts play time, unless the round is already complete. */
  void startTimer() {
    if (round != null && !round.isComplete()) timer.start(clock.millis());
  }

  void stopTimer() {
    timer.stop(clock.millis());
  }

  boolean timing() {
    return timer.running();
  }

  int seconds() {
    return timer.seconds(clock.millis());
  }

  // The child's moves.

  /**
   * Records the child's move (an answer, a match, a sort). The move that completes the round stores
   * the result and clears the saved place; any other saves the place.
   */
  Save recordMove() {
    if (round == null) return Save.OK;
    moved = true;
    if (round.isComplete()) return finish();
    return savePlace();
  }

  /**
   * Stores the result of the complete round, once. Safe to call again: it retries a write that
   * failed and does nothing when the result is already stored.
   */
  Save finish() {
    if (round == null || !round.isComplete()) return Save.OK;
    timer.stop(clock.millis());
    if (child == null || recorded) return Save.OK;
    int count = round.itemCount();
    boolean stored =
        data.finishRound(
            child,
            game.id,
            game.revision,
            count,
            round.score(),
            GameRound.maximum(count),
            timer.seconds(clock.millis()));
    recorded = stored;
    return stored ? Save.OK : Save.RESULT_FAILED;
  }

  /** The child leaves the round for another screen: the time stops and the place is kept. */
  Save leave() {
    timer.stop(clock.millis());
    return keep();
  }

  /** The app leaves the screen: as {@link #leave()}. */
  Save pause() {
    return leave();
  }

  /**
   * Keeps what the child has done: the place of a round in progress, or the result of a complete
   * round whose result was not stored (say, a place saved before results were stored on the last
   * answer). A round without a move, or a complete one that is stored, writes nothing.
   */
  private Save keep() {
    if (round == null || !moved) return Save.OK;
    return round.isComplete() ? finish() : savePlace();
  }

  private Save savePlace() {
    if (child == null || round.isComplete()) return Save.OK;
    ExerciseProgress place = round.progress().withSeconds(timer.seconds(clock.millis()));
    return data.saveProgress(child, game.id, place) ? Save.OK : Save.PROGRESS_FAILED;
  }

  // Reviewing earlier questions.

  /** The position of the earlier question being reviewed, or {@link #NOT_REVIEWING}. */
  int reviewPosition() {
    return reviewPosition;
  }

  /** Shows the earlier question at {@code position}; ignored outside a questions round. */
  void review(int position) {
    if (!(round instanceof GameRound questions)) return;
    reviewPosition =
        position >= 0 && position < questions.questionIndex() ? position : NOT_REVIEWING;
  }

  void endReview() {
    reviewPosition = NOT_REVIEWING;
  }
}
