package be.hershalpandya.appforkids;

import static be.hershalpandya.appforkids.AppScreens.P1_GAME;
import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertNotNull;
import static org.junit.Assert.assertNull;
import static org.junit.Assert.assertTrue;

import android.animation.ValueAnimator;
import java.util.Random;
import org.junit.After;
import org.junit.Before;
import org.junit.Test;
import org.junit.runner.RunWith;
import org.robolectric.RobolectricTestRunner;
import org.robolectric.annotation.Config;
import org.robolectric.annotation.GraphicsMode;
import org.robolectric.util.ReflectionHelpers;
import org.robolectric.util.ReflectionHelpers.ClassParameter;

/**
 * The clay snail hops once, briefly, after a right answer and at the end of a game (#221). It stays
 * still while a question waits, after a rebuild such as a rotation, and with animations off.
 */
@RunWith(RobolectricTestRunner.class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(sdk = 35)
public final class SnailCheerTest {
  private Random shuffler;

  /**
   * Every question in its first wording, so the right answers are 4, 6 and 8. The stub takes a
   * fixed seed: an unseeded Random would shift the seeds of the tests that run after this one.
   */
  @Before
  public void firstWordings() {
    shuffler = GameRound.shuffler;
    GameRound.shuffler =
        new Random(0) {
          @Override
          public int nextInt(int bound) {
            return 0;
          }
        };
  }

  @After
  public void restore() {
    animatorDurationScale(1f);
    GameRound.shuffler = shuffler;
  }

  /** What « Animator duration scale » in developer options sets; 0 turns animations off. */
  private static void animatorDurationScale(float scale) {
    ReflectionHelpers.callStaticMethod(
        ValueAnimator.class, "setDurationScale", ClassParameter.from(float.class, scale));
  }

  /** The first question, with animations on as the system's default, unless turned off. */
  private AppScreens firstQuestion(boolean animations) {
    AppScreens app = new AppScreens(Device.TABLET_100).launch();
    // The screen tests keep the cheer off; this test is about it.
    Cheer.enabled = true;
    animatorDurationScale(animations ? 1f : 0f);
    return app.addChild("Zoe").tap("Zoe").tap(P1_GAME).tap("Jouer");
  }

  /** Fails unless {@code cheer} is a single short movement that starts and ends at rest. */
  private static void assertBriefHop(AppScreens app, ValueAnimator cheer) {
    assertNotNull("The snail should cheer", cheer);
    assertTrue("Under one second: " + cheer.getDuration(), cheer.getDuration() < 1000);
    assertEquals("Plays once", 0, cheer.getRepeatCount());
    // Robolectric runs the whole cheer within one idle, so it has already come to rest.
    assertFalse("The snail rests after its cheer", app.pictureMoves());
    cheer.setCurrentFraction(0.3f);
    assertTrue("The snail moves mid-cheer", app.pictureMoves());
    cheer.setCurrentFraction(0f);
    assertFalse("The cheer starts at rest", app.pictureMoves());
    cheer.setCurrentFraction(1f);
    assertFalse("The cheer ends at rest", app.pictureMoves());
  }

  @Test
  public void rightAnswerHopsOnce() {
    AppScreens app = firstQuestion(true).tap("4");
    assertBriefHop(app, app.cheer());
  }

  @Test
  public void nothingMovesWhileAQuestionWaitsOrAfterAWrongAnswer() {
    AppScreens app = firstQuestion(true);
    assertNull(app.cheer());
    app.tap("3");
    assertNull("A retry keeps the waiting snail still", app.cheer());
    assertFalse(app.pictureMoves());
  }

  @Test
  public void rotationDoesNotReplayTheCheer() {
    AppScreens app = firstQuestion(true).tap("4").rotate();
    assertTrue(app.hasText("Suivant"));
    assertNull("A rebuilt feedback card keeps the snail still", app.cheer());
  }

  @Test
  public void completionHopsOnceAndNotAgainAfterRotation() {
    AppScreens app =
        firstQuestion(true)
            .tap("4")
            .tap("Suivant")
            .tap("6")
            .tap("Suivant")
            .tap("8")
            .tap("Terminer");
    assertTrue(app.hasText("Rejouer"));
    assertBriefHop(app, app.cheer());

    app.rotate();
    assertTrue(app.hasText("Rejouer"));
    assertNull("A rebuilt end screen keeps the snail still", app.cheer());
  }

  @Test
  public void animationsOffShowTheStillPictureInTheSameLayout() {
    AppScreens app = firstQuestion(false);
    assertFalse(ValueAnimator.areAnimatorsEnabled());
    app.tap("4");
    assertNull(app.cheer());
    assertFalse(app.pictureMoves());
    // The same golden as the right-answer screenshot: the feedback card's layout is unchanged.
    app.capture("p1-right-answer");
  }
}
