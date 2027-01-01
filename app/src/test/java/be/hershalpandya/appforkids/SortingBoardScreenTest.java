package be.hershalpandya.appforkids;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertNotNull;
import static org.junit.Assert.assertNull;
import static org.junit.Assert.assertThrows;
import static org.junit.Assert.assertTrue;

import android.graphics.drawable.BitmapDrawable;
import android.view.View;
import android.view.ViewGroup;
import android.widget.Button;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;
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
  private BoardRound round;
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
    round = (BoardRound) rig.host.round;
    GameScreens gameScreens = new GameScreens(rig.activity, rig.host, rig.views, rig.pictures);
    new SortingBoard(rig.activity, rig.host, rig.views, gameScreens, rig.content);
  }

  private String progress(int sorted) {
    return rig.activity.getString(R.string.sort_progress, sorted, round.itemCount());
  }

  private static JSONObject syllables() throws Exception {
    Path source = Path.of("..", "tests", "fixtures", "les-syllabes-a-ranger.json");
    return new JSONObject(new String(Files.readAllBytes(source), "UTF-8"));
  }

  /** The syllables game with {@code variations} other sets, each with other item texts. */
  private GameDefinition withVariations(int variations) throws Exception {
    JSONObject data = syllables();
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
    BoardRound started;
    try {
      started = (BoardRound) Round.start(five);
    } finally {
      GameRound.shuffler = before;
    }
    assertEquals(4, started.variant());

    ExerciseProgress saved = ExerciseProgress.fromJson(started.progress().toJson());
    BoardRound restored = (BoardRound) Round.resume(five, saved);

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
    assertEquals(List.of(FoleyPlayer.Sound.TAP), rig.host.foleySounds);
    assertFalse(round.isDone(0));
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
    assertEquals(List.of(FoleyPlayer.Sound.TAP, FoleyPlayer.Sound.CHIME), rig.host.foleySounds);
    assertTrue(round.isDone(0));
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
    BoardRound restored = (BoardRound) Round.resume(game, saved);
    assertNotNull(restored);
    assertFalse(restored.attempt(wrongBasket));
    // The right basket still counts, and clears what was tried.
    rig.tap(game.baskets.get(item.basket).label);
    assertTrue(round.isDone(0));
    assertFalse(round.isTried(wrongBasket));
    assertEquals(2, (int) round.progress().attempts.get(0));
  }

  @Test
  public void triedBasketsThatDoNotFitAreRejected() {
    GameDefinition.Item item = round.items().get(0);
    round.select(0);
    round.attempt((item.basket + 1) % game.baskets.size());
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
    JSONObject data = syllables();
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

  @Test
  public void aWrongBasketNudgesThatBasketTile() {
    Cheer.enabled = true;
    GameDefinition.Item item = round.items().get(0);
    String wrong = game.baskets.get((item.basket + 1) % game.baskets.size()).label;

    rig.tap(item.text);
    Button wrongBasket = findButton(rig.content, wrong);
    assertNotNull(wrongBasket);
    wrongBasket.performClick();

    assertNotNull(wrongBasket.getTag(R.id.nudge));
    for (GameDefinition.Basket basket : game.baskets) {
      if (basket.label.equals(wrong)) continue;
      Button other = findButton(rig.content, basket.label);
      assertNull("other baskets must not nudge", other.getTag(R.id.nudge));
    }
  }

  @Test
  public void sortingSlidesInOnlyTheNewlyLandedChip() {
    Cheer.enabled = true;
    GameDefinition.Item first = round.items().get(0);
    GameDefinition.Item second = round.items().get(1);

    rig.tap(first.text);
    Button firstBasket = findButton(rig.content, game.baskets.get(first.basket).label);
    assertNotNull(firstBasket);
    firstBasket.performClick();
    TextView firstChip = findText(rig.content, "✓ " + first.text);
    assertNotNull(firstChip);
    assertNotNull(firstChip.getTag(R.id.slide));

    // Sorting the second card rebuilds the chips; only the new one slides in.
    rig.tap(second.text);
    Button secondBasket = findButton(rig.content, game.baskets.get(second.basket).label);
    assertNotNull(secondBasket);
    secondBasket.performClick();
    TextView firstChipAfter = findText(rig.content, "✓ " + first.text);
    TextView secondChipAfter = findText(rig.content, "✓ " + second.text);
    assertNotNull(firstChipAfter);
    assertNotNull(secondChipAfter);
    assertNull("previously landed chip must not re-animate", firstChipAfter.getTag(R.id.slide));
    assertNotNull("newly landed chip must slide in", secondChipAfter.getTag(R.id.slide));
  }

  @Test
  @GraphicsMode(GraphicsMode.Mode.NATIVE)
  public void basketsShowClayArtWhenNoCustomPictureAndSkipItWhenPresent() throws Exception {
    for (int b = 0; b < game.baskets.size(); b++) {
      Button tile = findButton(rig.content, game.baskets.get(b).label);
      assertNotNull(tile);
      LinearLayout column = (LinearLayout) tile.getParent();
      assertTrue(column.getChildAt(0) instanceof ImageView);
      ImageView art = (ImageView) column.getChildAt(0);
      assertEquals(
          rig.pictures.get(Look.basket(b)), ((BitmapDrawable) art.getDrawable()).getBitmap());
    }

    // With a custom basket picture, the custom picture is shown and the generic clay basket is
    // skipped.
    JSONObject data = syllables();
    data.getJSONArray("baskets")
        .getJSONObject(0)
        .put(
            "picture",
            new JSONObject().put("art", "argile/star").put("description", "Custom basket picture"));
    try (InputStream input = new java.io.ByteArrayInputStream(data.toString().getBytes("UTF-8"))) {
      rig.host.game = GameDefinition.load(input, rig.activity);
    }
    rig.host.round = Round.start(rig.host.game);
    rig.page();
    GameScreens gameScreens = new GameScreens(rig.activity, rig.host, rig.views, rig.pictures);
    new SortingBoard(rig.activity, rig.host, rig.views, gameScreens, rig.content);

    Button firstTile = findButton(rig.content, rig.host.game.baskets.get(0).label);
    assertNotNull(firstTile);
    LinearLayout firstColumn = (LinearLayout) firstTile.getParent();
    assertTrue(firstColumn.getChildAt(0) instanceof ImageView);
    ImageView firstArt = (ImageView) firstColumn.getChildAt(0);
    assertEquals(
        rig.pictures.get(Look.star()), ((BitmapDrawable) firstArt.getDrawable()).getBitmap());
    // Exactly one ImageView above the label button (no extra generic clay basket).
    assertEquals(1, firstColumn.indexOfChild(firstTile));
  }

  private static Button findButton(ViewGroup group, String label) {
    for (int i = 0; i < group.getChildCount(); i++) {
      View child = group.getChildAt(i);
      if (child instanceof Button button && label.contentEquals(button.getText())) return button;
      if (child instanceof ViewGroup nested) {
        Button found = findButton(nested, label);
        if (found != null) return found;
      }
    }
    return null;
  }

  private static TextView findText(ViewGroup group, String label) {
    for (int i = 0; i < group.getChildCount(); i++) {
      View child = group.getChildAt(i);
      if (child instanceof TextView text
          && !(child instanceof Button)
          && label.contentEquals(text.getText())) return text;
      if (child instanceof ViewGroup nested) {
        TextView found = findText(nested, label);
        if (found != null) return found;
      }
    }
    return null;
  }
}
