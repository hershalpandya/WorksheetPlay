package be.hershalpandya.appforkids;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertNotNull;
import static org.junit.Assert.assertNull;
import static org.junit.Assert.assertThrows;
import static org.junit.Assert.assertTrue;

import android.view.View;
import android.view.ViewGroup;
import android.widget.ScrollView;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.Random;
import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;
import org.junit.Before;
import org.junit.Rule;
import org.junit.Test;
import org.junit.runner.RunWith;
import org.robolectric.RobolectricTestRunner;
import org.robolectric.annotation.Config;
import org.robolectric.annotation.GraphicsMode;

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

  /** The syllables game with {@code variations} other sets, each with other item texts. */
  private GameDefinition withVariations(int variations) throws Exception {
    JSONObject data =
        new JSONObject(
            new String(
                Files.readAllBytes(
                    Path.of("..", "tests", "fixtures", "les-syllabes-a-ranger.json")),
                "UTF-8"));
    JSONArray sets = new JSONArray();
    for (int set = 1; set <= variations; set++) {
      JSONArray items = new JSONArray(data.getJSONArray("items").toString());
      for (int i = 0; i < items.length(); i++) {
        JSONObject item = items.getJSONObject(i);
        item.put("text", item.getString("text") + set);
      }
      sets.put(items);
    }
    data.put("itemVariations", sets);
    try (InputStream input = new java.io.ByteArrayInputStream(data.toString().getBytes("UTF-8"))) {
      return GameDefinition.load(input, rig.activity);
    }
  }

  @Test
  public void aSortingGameHasOneToFourItemVariations() throws Exception {
    assertEquals(2, withVariations(1).itemForms.size());
    assertEquals(5, withVariations(4).itemForms.size());
    assertThrows(JSONException.class, () -> withVariations(5));
    assertThrows(JSONException.class, () -> withVariations(0));
  }

  @Test
  public void aSavedRoundOnTheFifthSetRestores() throws Exception {
    GameDefinition five = withVariations(4);
    Random chosen =
        new Random() {
          @Override
          public int nextInt(int bound) {
            return bound - 1;
          }
        };
    Random before = GameRound.shuffler;
    GameRound.shuffler = chosen;
    SortingRound started;
    try {
      started = (SortingRound) Round.start(five);
    } finally {
      GameRound.shuffler = before;
    }
    assertEquals(4, started.variant());

    ExerciseProgress saved = ExerciseProgress.fromJson(started.progress().toJson());
    SortingRound restored = (SortingRound) Round.resume(five, saved);

    assertNotNull(restored);
    assertEquals(4, restored.variant());
    assertEquals(five.itemForms.get(4).get(0).text, restored.items().get(0).text);
    // A game that lost its fifth set no longer fits the saved place.
    assertNull(Round.resume(withVariations(3), saved));
  }

  @Test
  public void aSavedRoundOnASixthSetIsRefused() throws Exception {
    String json = round.progress().toJson().toString();
    JSONObject place = new JSONObject(json);
    place.put("variants", new JSONArray().put(5));
    assertThrows(JSONException.class, () -> ExerciseProgress.fromJson(place));
    place.put("variants", new JSONArray().put(4));
    assertNotNull(ExerciseProgress.fromJson(place));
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

  @Test
  // The rig has no side margins, so a narrower screen gives the cards their width on the tablet.
  @Config(qualifiers = "w1100dp-h800dp-land-hdpi", shadows = ShadowSpeakersAlwaysReady.class)
  @GraphicsMode(GraphicsMode.Mode.NATIVE)
  public void nineCardsAllShowOnTheTabletWithTheirSpeakers() throws Exception {
    JSONObject data =
        new JSONObject(
            new String(
                Files.readAllBytes(
                    Path.of("..", "tests", "fixtures", "les-syllabes-a-ranger.json")),
                "UTF-8"));
    data.remove("itemVariations");
    JSONArray items = data.getJSONArray("items");
    for (int i = 0; items.length() < 9; i++) {
      JSONObject item = new JSONObject(items.getJSONObject(i).toString());
      items.put(item.put("text", item.getString("text") + " bis"));
    }
    // Short words on two lines beside their 🔊: the tallest rows a board of short cards has.
    for (int i = 0; i < 9; i++) {
      JSONObject clip = new JSONObject().put("clip", "game-les-syllabes-a-ranger-item-" + i);
      items
          .getJSONObject(i)
          .put("text", "les pierres " + (char) ('a' + i))
          .put("presentation", new JSONObject().put("text", clip));
    }
    try (InputStream input = new java.io.ByteArrayInputStream(data.toString().getBytes("UTF-8"))) {
      rig.host.game = GameDefinition.load(input, rig.activity);
    }
    rig.host.round = Round.start(rig.host.game);
    GameScreens gameScreens = new GameScreens(rig.activity, rig.host, rig.views, rig.pictures);
    new SortingBoard(rig.activity, rig.host, rig.views, gameScreens, rig.page());
    ScreenRig.idle();

    ScrollView cards = firstBoundedScroll(rig.content);
    assertNotNull(cards);
    assertTrue(cards.getHeight() > 0);
    assertTrue(
        "Cards need " + cards.getChildAt(0).getHeight() + " px of " + cards.getHeight(),
        cards.getChildAt(0).getHeight() <= cards.getHeight());
  }

  private static ScrollView firstBoundedScroll(ViewGroup group) {
    for (int i = 0; i < group.getChildCount(); i++) {
      View child = group.getChildAt(i);
      if (child instanceof ScrollView) return (ScrollView) child;
      if (child instanceof ViewGroup) {
        ScrollView found = firstBoundedScroll((ViewGroup) child);
        if (found != null) return found;
      }
    }
    return null;
  }
}
