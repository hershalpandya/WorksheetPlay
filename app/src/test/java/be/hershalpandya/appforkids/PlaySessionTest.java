package be.hershalpandya.appforkids;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertNotNull;
import static org.junit.Assert.assertNull;
import static org.junit.Assert.assertTrue;

import org.junit.Before;
import org.junit.Rule;
import org.junit.Test;
import org.junit.runner.RunWith;
import org.robolectric.RobolectricTestRunner;
import org.robolectric.annotation.Config;

/** When a play of a game writes its saved place and its result (#285), on the JVM. */
@RunWith(RobolectricTestRunner.class)
@Config(sdk = 35)
public final class PlaySessionTest {
  @Rule public final TestHooks hooks = new TestHooks();

  private ScreenRig rig;
  private LocalData data;
  private GameDefinition.Archives archives;
  private LocalData.Child child;
  private GameDefinition game;
  private PlaySession session;
  private long now;

  @Before
  public void openSession() throws Exception {
    rig = new ScreenRig();
    data = rig.host.localData;
    archives = GameDefinition.loadArchives(rig.activity);
    assertEquals(LocalData.AddResult.ADDED, data.addChild("Zoe"));
    child = data.children().get(0);
    game = rig.game(AppScreens.P1_GAME);
    session = new PlaySession(data, archives, false, () -> now);
    session.setChild(child);
    session.open(game);
  }

  private GameRound round() {
    return (GameRound) session.round();
  }

  private PlaySession.Save answerRight() {
    PlaySession.MoveOutcome outcome = session.answer(round().question().answer);
    if (!round().isComplete()) session.advance();
    return outcome.save();
  }

  private PlaySession.Save answerWrongThenRight() {
    for (String choice : round().question().choices) {
      if (!choice.equals(round().question().answer)) {
        session.answer(choice);
        break;
      }
    }
    return answerRight();
  }

  private ExerciseProgress place() {
    return data.progress(child, game.id);
  }

  @Test
  public void aNewRoundWritesNothing() {
    session.start(game);

    assertNull(place());
    assertEquals(LocalData.ResultStatus.NONE, data.resultStatus(child, game.id, game.revision));
    // Leaving before the first move writes nothing either.
    assertEquals(PlaySession.Save.OK, session.leave());
    assertNull(place());
  }

  @Test
  public void theFirstMoveWritesAPlace() {
    session.start(game);

    assertEquals(PlaySession.Save.OK, answerRight());

    assertNotNull(place());
    assertEquals(1, place().questionIndex);
  }

  @Test
  public void theLastAnswerRecordsTheResultAndClearsThePlaceWithoutFinish() {
    session.start(game);
    for (int i = 0; i < round().questionCount() - 1; i++) answerRight();
    assertNotNull(place());

    assertEquals(PlaySession.Save.OK, answerRight());

    assertNull(place());
    LocalData.Result result = data.result(child, game.id, game.revision);
    assertNotNull(result);
    assertEquals(GameRound.maximum(round().questionCount()), result.score);
  }

  @Test
  public void leavingACompleteRoundWritesNoPlace() {
    session.start(game);
    for (int i = 0; i < round().questionCount(); i++) answerRight();

    assertEquals(PlaySession.Save.OK, session.leave());
    assertEquals(PlaySession.Save.OK, session.finish());

    assertNull(place());
    assertNotNull(data.result(child, game.id, game.revision));
  }

  @Test
  public void aReplayWritesNoPlaceUntilItsFirstMove() {
    session.start(game);
    for (int i = 0; i < round().questionCount(); i++) answerRight();
    assertNull(place());

    session.start(game);
    assertEquals(PlaySession.Save.OK, session.leave());
    assertNull(place());
    answerRight();
    assertNotNull(place());
  }

  @Test
  public void aRoundRestoredBeforeItsFirstMoveWritesNoPlace() {
    session.start(game);
    Round kept = session.round();
    // A rotation brings the unplayed round back from memory, with no saved place behind it.
    session.attach(game, kept, 0, false);
    assertEquals(PlaySession.Save.OK, session.leave());
    assertNull(place());
  }

  @Test
  public void theBestScoreIsKept() {
    session.start(game);
    for (int i = 0; i < round().questionCount(); i++) answerRight();
    int best = GameRound.maximum(round().questionCount());

    session.start(game);
    answerWrongThenRight();
    for (int i = 1; i < round().questionCount(); i++) answerRight();

    assertEquals(best, data.result(child, game.id, game.revision).score);
  }

  @Test
  public void aCompleteRoundWhoseResultWasNotStoredIsStoredWhenTheChildLeaves() {
    // A place saved by an older version can hold a round with every question answered.
    session.start(game);
    for (int i = 0; i < round().questionCount() - 1; i++) answerRight();
    round().answer(round().question().answer);
    session.attach(game, round(), 0, true);

    assertEquals(PlaySession.Save.OK, session.leave());

    assertNull(place());
    assertNotNull(data.result(child, game.id, game.revision));
  }

  @Test
  public void theTimeStopsWithTheLastAnswer() {
    session.start(game);
    session.startTimer();
    now = 5_000;
    for (int i = 0; i < round().questionCount(); i++) answerRight();
    now = 60_000;

    assertEquals(5, data.result(child, game.id, game.revision).seconds);
    assertFalse(session.timing());
  }

  @Test
  public void withNoChildNothingIsSaved() {
    session.setChild(null);
    session.start(game);

    for (int i = 0; i < round().questionCount(); i++) answerRight();

    assertEquals(PlaySession.Save.OK, session.leave());
    assertNull(place());
    assertEquals(LocalData.ResultStatus.NONE, data.resultStatus(child, game.id, game.revision));
  }

  @Test
  public void reviewingMovesNothingAndOnlyEarlierQuestionsCanBeReviewed() {
    session.start(game);
    answerRight();
    answerRight();
    ExerciseProgress before = place();

    session.review(2);
    assertEquals(PlaySession.NOT_REVIEWING, session.reviewPosition());
    session.review(0);
    assertEquals(0, session.reviewPosition());
    session.endReview();

    assertEquals(PlaySession.NOT_REVIEWING, session.reviewPosition());
    assertEquals(before.questionIndex, place().questionIndex);
    assertEquals(before.attempts, place().attempts);
  }

  @Test
  public void openGameResumesASavedPlaceAndReturnsFalseWhenNoneExists() {
    assertFalse(session.openGame(game));
    session.start(game);
    answerRight();

    PlaySession reopened = new PlaySession(data, archives, false, () -> now);
    reopened.setChild(child);
    assertTrue(reopened.openGame(game));
    assertNotNull(reopened.round());
    assertEquals(1, ((GameRound) reopened.round()).questionIndex());
  }

  @Test
  public void restoreRoundKeepsSavedSecondsAndRejectsIncompleteWhenCompleteExpected() {
    session.start(game);
    session.startTimer();
    now = 4_000;
    answerRight();
    ExerciseProgress saved = place();

    PlaySession restored = new PlaySession(data, archives, false, () -> now);
    restored.setChild(child);
    assertFalse(restored.restoreRound(game, saved, true));
    assertTrue(restored.restoreRound(game, saved, false));
    assertEquals(4, restored.seconds());
  }

  @Test
  public void boardMovesSelectAndAttemptAtomically() throws Exception {
    GameDefinition boardGame;
    try (java.io.InputStream input =
        java.nio.file.Files.newInputStream(
            java.nio.file.Path.of("..", "tests", "fixtures", "les-mots-classifies.json"))) {
      boardGame = GameDefinition.load(input, rig.activity);
    }
    session.start(boardGame);
    assertEquals(PlaySession.Save.OK, session.selectTile(0));
    PlaySession.MoveOutcome outcome = session.attemptTarget(0);
    assertTrue(outcome.accepted());
    assertTrue(((BoardRound) session.round()).isDone(0));
    assertEquals(PlaySession.Save.OK, outcome.save());
    assertNotNull(data.progress(child, boardGame.id));
  }

  @Test
  public void openGameAndResumeRoundUseArchivedRevisionUnlessInPreview() {
    GameDefinition archived = archives.get("compter-les-etoiles", 2);
    assertNotNull(archived);
    assertTrue(archived.revision != game.revision);
    Round archivedRound = Round.start(archived);
    ExerciseProgress archivedProgress = archivedRound.progress();
    assertTrue(data.saveProgress(child, game.id, archivedProgress));

    PlaySession resumed = new PlaySession(data, archives, false, () -> now);
    resumed.setChild(child);
    assertTrue(resumed.openGame(game));
    assertEquals(2, resumed.game().revision);
    assertEquals(2, resumed.resumeRound(game, archivedProgress).progress().revision);

    PlaySession preview = new PlaySession(data, archives, true, () -> now);
    preview.setChild(child);
    assertNull(preview.resumeRound(game, archivedProgress));
  }

  @Test
  public void wallClockTimestampAndAttemptsAreRecordedAcrossCompletedRounds() {
    long[] wallTime = {1_700_000_000_000L};
    PlaySession timed = new PlaySession(data, archives, false, () -> now, () -> wallTime[0]);
    timed.setChild(child);

    timed.start(game);
    timed.startTimer();
    now = 5_000;
    GameRound first = (GameRound) timed.round();
    for (int i = 0; i < first.questionCount(); i++) {
      timed.answer(first.question().answer);
      if (!first.isComplete()) timed.advance();
    }

    wallTime[0] = 1_700_000_060_000L;
    timed.start(game);
    timed.startTimer();
    now = 12_000;
    GameRound second = (GameRound) timed.round();
    for (String choice : second.question().choices) {
      if (!choice.equals(second.question().answer)) {
        timed.answer(choice);
        break;
      }
    }
    for (int i = 0; i < second.questionCount(); i++) {
      timed.answer(second.question().answer);
      if (!second.isComplete()) timed.advance();
    }

    LocalData.Result result = data.result(child, game.id, game.revision);
    assertNotNull(result);
    assertEquals(2, result.attempts);
    assertEquals(2, result.history.size());
    assertEquals(1_700_000_060_000L, result.history.get(0).completedAtMillis);
    assertEquals(7, result.history.get(0).seconds);
    assertEquals(1_700_000_000_000L, result.history.get(1).completedAtMillis);
    assertEquals(5, result.history.get(1).seconds);
  }
}
