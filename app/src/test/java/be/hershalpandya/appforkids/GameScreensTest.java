package be.hershalpandya.appforkids;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertNotNull;
import static org.junit.Assert.assertNull;
import static org.junit.Assert.assertThrows;
import static org.junit.Assert.assertTrue;

import java.util.List;
import org.json.JSONObject;
import org.junit.Before;
import org.junit.Rule;
import org.junit.Test;
import org.junit.runner.RunWith;
import org.robolectric.RobolectricTestRunner;
import org.robolectric.annotation.Config;

/**
 * The instructions, round and end screens of a game, drawn on their own with a fake host (#283).
 */
@RunWith(RobolectricTestRunner.class)
@Config(sdk = 35)
public final class GameScreensTest {
  @Rule public final TestHooks hooks = new TestHooks();

  private ScreenRig rig;
  private GameScreens screens;
  private GameRound round;

  @Before
  public void openGame() throws Exception {
    rig = new ScreenRig();
    screens = new GameScreens(rig.activity, rig.host, rig.views, rig.pictures);
    rig.host.game = rig.game("Les étoiles à compter");
    round = (GameRound) Round.start(rig.host.game);
    rig.host.round = round;
    rig.host.screen = Screen.ROUND;
  }

  @Test
  public void theInstructionsShowTheTitleAndPlayStartsARound() {
    screens.renderInstructions(rig.content);

    assertTrue(rig.hasText("Les étoiles à compter"));
    assertEquals(0, rig.host.roundsStarted);
    rig.tap("Jouer");
    assertEquals(1, rig.host.roundsStarted);
  }

  @Test
  public void aRightAnswerSavesRendersFreshAndIsRead() {
    screens.renderRoundScreen(rig.content, false);

    rig.tap(round.question().answer);

    assertTrue(round.isAnswered());
    assertEquals(1, rig.host.saves);
    assertEquals(List.of(true), rig.host.renders);
    assertEquals(List.of(true), rig.host.answersRead);
  }

  @Test
  public void aWrongAnswerIsReadAsARetryHint() {
    screens.renderRoundScreen(rig.content, false);
    String answer = round.question().answer;
    String wrong = null;
    for (String choice : round.question().choices) if (!choice.equals(answer)) wrong = choice;

    rig.tap(wrong);

    assertFalse(round.isAnswered());
    assertEquals(List.of(false), rig.host.answersRead);
    assertEquals(List.of(true), rig.host.renders);
  }

  @Test
  public void nextMovesOnAndFinishEndsTheRound() {
    round.answer(round.question().answer);
    screens.renderRoundScreen(rig.content, false);
    rig.tap("Suivant");
    assertEquals(1, round.questionIndex());
    assertEquals(List.of(Screen.ROUND), rig.host.shown);
    assertEquals(0, rig.host.finishes);

    while (!round.isLastQuestion()) {
      round.answer(round.question().answer);
      round.advanceToNextQuestion();
    }
    round.answer(round.question().answer);
    rig.page();
    screens.renderRoundScreen(rig.content, false);
    rig.tap("Terminer");

    assertEquals(1, rig.host.finishes);
  }

  @Test
  public void feedbackIsAnnouncedOnAFreshRenderButNotOnARebuild() {
    round.answer(round.question().answer);

    screens.renderRoundScreen(rig.content, false);
    assertTrue(rig.host.announced.isEmpty());

    rig.page();
    screens.renderRoundScreen(rig.content, true);
    assertEquals(List.of(round.feedbackMessage()), rig.host.announced);
  }

  @Test
  public void theEndScreenShowsTheScoreAndLeadsBackToTheCatalogue() {
    while (!round.isComplete()) {
      round.answer(round.question().answer);
      if (!round.isLastQuestion()) round.advanceToNextQuestion();
    }

    screens.renderComplete(rig.content);

    int maximum = GameRound.maximum(round.itemCount());
    assertTrue(rig.hasText("Tes points : " + maximum + "/" + maximum));
    rig.tap("Retour au catalogue");
    assertEquals(List.of(Screen.CATALOGUE), rig.host.shown);
  }

  private String wrongChoice() {
    for (String choice : round.question().choices) {
      if (!choice.equals(round.question().answer)) return choice;
    }
    throw new AssertionError("No wrong choice");
  }

  private String points(int score) {
    return rig.activity.getString(
        R.string.points_score, score, GameRound.maximum(round.questionCount()));
  }

  private void nextQuestion() {
    round.answer(round.question().answer);
    round.advanceToNextQuestion();
  }

  @Test
  public void theSameWrongChoiceTwiceCountsOneTry() {
    screens.renderRoundScreen(rig.content, false);
    String wrong = wrongChoice();

    rig.tap(wrong);
    // The host redraws after a try; a double tap lands on the redrawn, disabled button.
    rig.page();
    screens.renderRoundScreen(rig.content, true);
    assertThrows(AssertionError.class, () -> rig.tap(wrong));

    assertEquals(List.of(1), round.attemptCounts().subList(0, 1));
    assertEquals(1, rig.host.saves);
    assertFalse(round.answer(wrong));
    assertEquals(List.of(1), round.attemptCounts().subList(0, 1));
    // A different wrong choice, or the right one, is still counted.
    assertTrue(round.answer(round.question().answer));
    assertEquals(List.of(2), round.attemptCounts().subList(0, 1));
  }

  @Test
  public void aTriedChoiceIsSavedAndRestored() throws Exception {
    round.answer(wrongChoice());

    ExerciseProgress saved = ExerciseProgress.fromJson(round.progress().toJson());
    GameRound restored = (GameRound) Round.resume(rig.host.game, saved);

    assertNotNull(restored);
    int tried = round.question().choices.indexOf(wrongChoice());
    assertEquals(List.of(tried), saved.tried);
    assertTrue(restored.isTried(tried));
    assertFalse(restored.answer(wrongChoice()));
  }

  @Test
  public void aSavedPlaceWithoutTriedAnswersStillLoads() throws Exception {
    round.answer(wrongChoice());
    round.answer(round.question().answer);
    nextQuestion();
    JSONObject json = round.progress().toJson();
    assertFalse(json.has("tried"));

    GameRound restored = (GameRound) Round.resume(rig.host.game, ExerciseProgress.fromJson(json));

    assertNotNull(restored);
    assertEquals(round.questionIndex(), restored.questionIndex());
  }

  @Test
  public void triedAnswersThatDoNotFitTheQuestionAreRejected() throws Exception {
    round.answer(wrongChoice());
    ExerciseProgress place = round.progress();
    int right = round.question().choices.indexOf(round.question().answer);
    int outside = round.question().choices.size();

    assertNull(Round.resume(rig.host.game, place.withTried(List.of(right))));
    assertNull(Round.resume(rig.host.game, place.withTried(List.of(outside))));
    assertNull(Round.resume(rig.host.game, place.withTried(List.of(-1))));
    assertNull(Round.resume(rig.host.game, place.withTried(List.of(0, 1, 2))));
  }

  @Test
  public void theQuestionScreenShowsThePointsBeforeAnyTry() {
    screens.renderRoundScreen(rig.content, false);

    assertTrue(rig.visibleTexts().toString(), rig.hasText(points(0)));
    assertFalse(round.feedbackMessage() != null);
  }

  @Test
  public void thePreviousQuestionButtonAppearsFromTheSecondQuestion() {
    screens.renderRoundScreen(rig.content, false);
    assertFalse(rig.hasText(rig.activity.getString(R.string.previous_question)));

    nextQuestion();
    rig.page();
    screens.renderRoundScreen(rig.content, false);

    assertTrue(rig.hasText(rig.activity.getString(R.string.previous_question)));
    rig.tap(rig.activity.getString(R.string.previous_question));
    assertEquals(0, rig.host.reviewPosition);
    assertEquals(0, rig.host.saves);
  }

  @Test
  public void aReviewedQuestionShowsItsRightAnswerAndDisablesItsChoices() {
    GameDefinition.Question first = round.question();
    round.answer(wrongChoice());
    round.answer(first.answer);
    round.advanceToNextQuestion();
    ExerciseProgress before = round.progress();
    rig.host.reviewPosition = 0;

    screens.renderRoundScreen(rig.content, false);

    assertTrue(
        rig.hasText(rig.activity.getString(R.string.question_progress, 1, round.questionCount())));
    assertTrue(rig.hasText(first.prompt));
    assertTrue(rig.hasText(rig.activity.getString(R.string.right_answer, first.answer)));
    // The right choice is marked, and no choice can be tapped.
    assertTrue(rig.hasText(rig.activity.getString(R.string.matched_tile, first.answer)));
    for (String choice : first.choices) {
      assertThrows(AssertionError.class, () -> rig.tap(choice));
      assertThrows(
          AssertionError.class,
          () -> rig.tap(rig.activity.getString(R.string.matched_tile, choice)));
    }
    // One try wrong, one right: the question won 1 point.
    assertTrue(rig.hasText(rig.activity.getString(R.string.points_gain, 1)));
    assertTrue(rig.hasText(points(1)));
    assertFalse(rig.hasText(rig.activity.getString(R.string.previous_question)));
    assertEquals(0, rig.host.saves);
    assertEquals(before.attempts, round.progress().attempts);
  }

  @Test
  public void reviewMovesForwardAndBackToTheQuestionInPlay() {
    nextQuestion();
    nextQuestion();
    ExerciseProgress before = round.progress();
    rig.host.reviewPosition = 0;
    screens.renderRoundScreen(rig.content, false);

    rig.tap(rig.activity.getString(R.string.next_question));
    assertEquals(1, rig.host.reviewPosition);

    rig.page();
    screens.renderRoundScreen(rig.content, false);
    assertTrue(rig.hasText(rig.activity.getString(R.string.previous_question)));
    rig.tap(rig.activity.getString(R.string.back_to_question));
    assertEquals(-1, rig.host.reviewPosition);

    assertEquals(0, rig.host.saves);
    assertEquals(before.questionIndex, round.progress().questionIndex);
    assertEquals(before.attempts, round.progress().attempts);
  }
}
