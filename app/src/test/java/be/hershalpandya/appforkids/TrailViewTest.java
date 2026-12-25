package be.hershalpandya.appforkids;

import static org.junit.Assert.assertEquals;

import android.view.View;
import android.view.ViewGroup;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import org.junit.Rule;
import org.junit.Test;
import org.junit.runner.RunWith;
import org.robolectric.RobolectricTestRunner;
import org.robolectric.annotation.Config;

/** The snail's trail above a round moves on with the child and is left to the eyes. */
@RunWith(RobolectricTestRunner.class)
@Config(sdk = 35)
public final class TrailViewTest {
  @Rule public final TestHooks hooks = new TestHooks();

  @Test
  public void theSnailMovesOnAfterAnAnsweredQuestion() throws Exception {
    ScreenRig rig = new ScreenRig();
    rig.host.game = rig.game("Les étoiles à compter");
    GameRound round = (GameRound) start(rig);
    GameScreens screens = new GameScreens(rig.activity, rig.host, rig.views, rig.pictures);
    screens.renderRoundScreen(rig.content, false);
    assertTrail(rig, 0, round.itemCount());

    rig.tap(round.question().answer);
    // The real host draws the screen again after an answer.
    screens.renderRoundScreen(rig.page(), true);

    assertTrail(rig, 1, round.itemCount());
  }

  @Test
  public void theSnailMovesOnAfterAMatchedPair() throws Exception {
    ScreenRig rig = new ScreenRig();
    try (InputStream input =
        Files.newInputStream(Path.of("..", "tests", "fixtures", "les-mots-classifies.json"))) {
      rig.host.game = GameDefinition.load(input, rig.activity);
    }
    BoardRound round = (BoardRound) start(rig);
    new GameScreens(rig.activity, rig.host, rig.views, rig.pictures)
        .renderRoundScreen(rig.content, false);
    assertTrail(rig, 0, round.itemCount());

    rig.tap(round.pairs().get(0).left);
    rig.tap(round.pairs().get(0).right);

    assertTrail(rig, 1, round.itemCount());
  }

  @Test
  public void theSnailStandsAtTheEndOfThePathWhenTheGameIsOver() throws Exception {
    ScreenRig rig = new ScreenRig();
    rig.host.game = rig.game("Les étoiles à compter");
    GameRound round = (GameRound) start(rig);
    while (!round.isComplete()) {
      round.answer(round.question().answer);
      if (!round.isLastQuestion()) round.advanceToNextQuestion();
    }
    rig.host.screen = Screen.COMPLETE;

    new GameScreens(rig.activity, rig.host, rig.views, rig.pictures).renderComplete(rig.content);

    assertTrail(rig, round.itemCount(), round.itemCount());
  }

  private static Round start(ScreenRig rig) {
    rig.host.round = Round.start(rig.host.game);
    rig.host.screen = Screen.ROUND;
    return rig.host.round;
  }

  private static void assertTrail(ScreenRig rig, int done, int steps) {
    TrailView trail = find(rig.content);
    assertEquals(done, trail.done());
    assertEquals(steps, trail.steps());
    assertEquals(View.IMPORTANT_FOR_ACCESSIBILITY_NO, trail.getImportantForAccessibility());
  }

  private static TrailView find(View view) {
    if (view instanceof TrailView trail) return trail;
    if (view instanceof ViewGroup group) {
      for (int i = 0; i < group.getChildCount(); i++) {
        TrailView found = find(group.getChildAt(i));
        if (found != null) return found;
      }
    }
    return null;
  }
}
