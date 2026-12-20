package be.hershalpandya.appforkids;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertTrue;

import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import org.junit.Before;
import org.junit.Rule;
import org.junit.Test;
import org.junit.runner.RunWith;
import org.robolectric.RobolectricTestRunner;
import org.robolectric.annotation.Config;

/** The matching board on its own, without {@code MainActivity} (#283). */
@RunWith(RobolectricTestRunner.class)
@Config(sdk = 35)
public final class MatchingBoardScreenTest {
  @Rule public final TestHooks hooks = new TestHooks();

  private ScreenRig rig;
  private MatchingRound round;

  @Before
  public void openBoard() throws Exception {
    rig = new ScreenRig();
    GameDefinition game;
    try (InputStream input =
        Files.newInputStream(Path.of("..", "tests", "fixtures", "les-mots-classifies.json"))) {
      game = GameDefinition.load(input, rig.activity);
    }
    rig.host.game = game;
    rig.host.round = Round.start(game);
    rig.host.screen = Screen.ROUND;
    round = (MatchingRound) rig.host.round;
    GameScreens gameScreens = new GameScreens(rig.activity, rig.host, rig.views, rig.pictures);
    new MatchingBoard(rig.activity, rig.host, rig.views, gameScreens, rig.content);
  }

  @Test
  public void aRightPairIsSavedReadAsRightAndCounted() {
    List<GameDefinition.Pair> pairs = round.pairs();
    assertTrue(rig.hasText(rig.activity.getString(R.string.pair_progress, 0, pairs.size())));
    assertFalse(rig.hasText(rig.activity.getString(R.string.finish)));

    rig.tap(pairs.get(0).left);
    assertEquals(1, rig.host.saves);
    rig.tap(pairs.get(0).right);

    assertEquals(2, rig.host.saves);
    assertEquals(List.of(true), rig.host.answersRead);
    assertTrue(round.isMatched(0));
    assertTrue(rig.hasText(rig.activity.getString(R.string.pair_progress, 1, pairs.size())));
  }

  @Test
  public void aWrongPairIsReadAsWrongAndNothingIsMatched() {
    List<GameDefinition.Pair> pairs = round.pairs();
    rig.tap(pairs.get(0).left);
    rig.tap(pairs.get(1).right);

    assertEquals(List.of(false), rig.host.answersRead);
    assertFalse(round.isMatched(0));
    assertFalse(round.isMatched(1));
    assertEquals(0, round.matchedCount());
    assertTrue(rig.hasText(round.feedbackMessage()));
  }

  @Test
  public void finishAppearsOnlyWhenEveryPairIsMatchedAndEndsTheRound() {
    String finish = rig.activity.getString(R.string.finish);
    List<GameDefinition.Pair> pairs = round.pairs();
    for (int i = 0; i < pairs.size(); i++) {
      assertFalse(rig.hasText(finish));
      rig.tap(pairs.get(i).left);
      rig.tap(pairs.get(i).right);
    }
    assertEquals(List.of(true, true, true), rig.host.answersRead.subList(0, 3));
    assertTrue(round.isComplete());
    assertEquals(0, rig.host.finishes);

    rig.tap(finish);
    assertEquals(1, rig.host.finishes);
  }
}
