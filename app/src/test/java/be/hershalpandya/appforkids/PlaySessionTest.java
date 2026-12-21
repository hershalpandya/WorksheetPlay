package be.hershalpandya.appforkids;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertNotNull;
import static org.junit.Assert.assertNull;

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
  private LocalData.Child child;
  private GameDefinition game;
  private PlaySession session;
  private long now;

  @Before
  public void openSession() throws Exception {
    rig = new ScreenRig();
    data = rig.host.localData;
    assertEquals(LocalData.AddResult.ADDED, data.addChild("Zoe"));
    child = data.children().get(0);
    game = rig.game(AppScreens.P1_GAME);
    session = new PlaySession(data, () -> now);
    session.setChild(child);
    session.open(game);
  }

  private GameRound round() {
    return (GameRound) session.round();
  }

  private PlaySession.Save answerRight() {
    round().answer(round().question().answer);
    PlaySession.Save saved = session.recordMove();
    if (!round().isComplete()) round().advanceToNextQuestion();
    return saved;
  }

  private PlaySession.Save answerWrongThenRight() {
    for (String choice : round().question().choices) {
      if (!choice.equals(round().question().answer)) {
        round().answer(choice);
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
    assertEquals(0, place().questionIndex);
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
  public void leavingOrPausingACompleteRoundWritesNoPlace() {
    session.start(game);
    for (int i = 0; i < round().questionCount(); i++) answerRight();

    assertEquals(PlaySession.Save.OK, session.pause());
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
}
