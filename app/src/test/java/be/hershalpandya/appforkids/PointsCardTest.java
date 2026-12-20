package be.hershalpandya.appforkids;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertTrue;

import org.junit.Before;
import org.junit.Rule;
import org.junit.Test;
import org.junit.runner.RunWith;
import org.robolectric.RobolectricTestRunner;
import org.robolectric.annotation.Config;

/** The points card shows the points it is given, and describes them in words (#283). */
@RunWith(RobolectricTestRunner.class)
@Config(sdk = 35)
public final class PointsCardTest {
  @Rule public final TestHooks hooks = new TestHooks();

  private ScreenRig rig;
  private PointsCard card;

  @Before
  public void buildCard() throws Exception {
    rig = new ScreenRig();
    GameScreens screens = new GameScreens(rig.activity, rig.host, rig.views, rig.pictures);
    card = new PointsCard(rig.activity, rig.views, screens, rig.content);
  }

  @Test
  public void aWonQuestionShowsItsGainAndTheScore() {
    card.show(PointsLine.won(1, 2, 6), R.plurals.question_points);

    assertTrue(rig.hasText("+2"));
    assertTrue(rig.hasText("2/6"));
    assertEquals("+2 points · Score\u00A0: 2/6", card.card.getContentDescription().toString());
  }

  @Test
  public void aQuestionStillToAnswerHidesTheGain() {
    card.show(PointsLine.atStake(0, 2, 6), R.plurals.question_points);

    assertFalse(rig.hasText("+2"));
    assertTrue(rig.hasText("2/6"));
  }
}
