package be.hershalpandya.appforkids;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertNotNull;
import static org.junit.Assert.assertNull;
import static org.junit.Assert.assertThrows;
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

/** The sorting board on its own, without {@code MainActivity} (#283). */
@RunWith(RobolectricTestRunner.class)
@Config(sdk = 35)
public final class SortingBoardScreenTest {
  @Rule public final TestHooks hooks = new TestHooks();

  private ScreenRig rig;
  private SortingRound round;
  private GameDefinition game;

  @Before
  public void openBoard() throws Exception {
    rig = new ScreenRig();
    try (InputStream input =
        Files.newInputStream(Path.of("..", "tests", "fixtures", "les-nombres-a-ranger.json"))) {
      game = GameDefinition.load(input, rig.activity);
    }
    rig.host.game = game;
    rig.host.round = Round.start(game);
    rig.host.screen = Screen.ROUND;
    round = (SortingRound) rig.host.round;
    GameScreens gameScreens = new GameScreens(rig.activity, rig.host, rig.views, rig.pictures);
    new SortingBoard(rig.activity, rig.host, rig.views, gameScreens, rig.content);
  }

  private String progress(int sorted) {
    return rig.activity.getString(R.string.sort_progress, sorted, round.itemCount());
  }

  @Test
  public void aWrongBasketShowsTheRetryHintReadsFalseAndKeepsTheCard() {
    GameDefinition.Item item = round.items().get(0);
    String wrong = game.baskets.get((item.basket + 1) % game.baskets.size()).label;

    rig.tap(item.text);
    rig.tap(wrong);

    assertEquals(List.of(false), rig.host.answersRead);
    assertFalse(round.isSorted(0));
    assertEquals(0, round.selected());
    assertTrue(rig.hasText(item.retryFeedback));
    assertTrue(rig.hasText(progress(0)));
  }

  @Test
  public void theRightBasketSavesReadsTrueAndCountsTheCard() {
    GameDefinition.Item item = round.items().get(0);
    assertTrue(rig.hasText(progress(0)));

    rig.tap(item.text);
    int savedAfterSelect = rig.host.saves;
    rig.tap(game.baskets.get(item.basket).label);

    assertEquals(savedAfterSelect + 1, rig.host.saves);
    assertEquals(List.of(true), rig.host.answersRead);
    assertTrue(round.isSorted(0));
    assertTrue(rig.hasText(progress(1)));
    assertTrue(rig.hasText("✓ " + item.text));
    assertTrue(rig.hasText(item.correctFeedback));
  }

  @Test
  public void finishAppearsOnceEveryCardIsSortedAndEndsTheRound() {
    String finish = rig.activity.getString(R.string.finish);
    assertFalse(rig.hasText(finish));
    List<GameDefinition.Item> items = round.items();
    for (GameDefinition.Item item : items) {
      rig.tap(item.text);
      rig.tap(game.baskets.get(item.basket).label);
    }
    assertTrue(round.isComplete());
    assertTrue(rig.hasText(progress(items.size())));

    rig.tap(finish);
    assertEquals(1, rig.host.finishes);
  }

  @Test
  public void theSameWrongBasketTwiceCountsOneTryAndIsDisabled() throws Exception {
    GameDefinition.Item item = round.items().get(0);
    int wrongBasket = (item.basket + 1) % game.baskets.size();
    String wrong = game.baskets.get(wrongBasket).label;
    rig.tap(item.text);
    rig.tap(wrong);

    assertThrows(AssertionError.class, () -> rig.tap(wrong));

    assertEquals(1, (int) round.progress().attempts.get(0));
    assertTrue(round.isTried(wrongBasket));
    ExerciseProgress saved = ExerciseProgress.fromJson(round.progress().toJson());
    assertEquals(List.of(wrongBasket), saved.tried);
    SortingRound restored = (SortingRound) Round.resume(game, saved);
    assertNotNull(restored);
    assertFalse(restored.sort(wrongBasket));
    // The right basket still counts, and clears what was tried.
    rig.tap(game.baskets.get(item.basket).label);
    assertTrue(round.isSorted(0));
    assertFalse(round.isTried(wrongBasket));
    assertEquals(2, (int) round.progress().attempts.get(0));
  }

  @Test
  public void triedBasketsThatDoNotFitAreRejected() {
    GameDefinition.Item item = round.items().get(0);
    round.select(0);
    round.sort((item.basket + 1) % game.baskets.size());
    ExerciseProgress place = round.progress();

    assertNull(Round.resume(game, place.withTried(List.of(item.basket))));
    assertNull(Round.resume(game, place.withTried(List.of(game.baskets.size()))));
  }

  @Test
  public void theBoardShowsThePointsBeforeAnyTry() {
    assertTrue(
        rig.hasText(
            rig.activity.getString(
                R.string.points_score, 0, GameRound.maximum(round.itemCount()))));
  }
}
