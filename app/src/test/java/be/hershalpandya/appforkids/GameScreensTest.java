package be.hershalpandya.appforkids;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertTrue;

import java.util.List;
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
}
