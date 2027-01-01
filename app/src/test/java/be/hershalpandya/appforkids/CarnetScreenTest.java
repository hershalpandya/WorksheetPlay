package be.hershalpandya.appforkids;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertNotNull;
import static org.junit.Assert.assertTrue;

import android.content.Context;
import android.graphics.Bitmap;
import android.graphics.drawable.BitmapDrawable;
import android.graphics.drawable.Drawable;
import android.view.View;
import android.view.ViewGroup;
import android.widget.ImageView;
import java.util.List;
import java.util.Map;
import java.util.regex.Pattern;
import org.junit.Rule;
import org.junit.Test;
import org.junit.runner.RunWith;
import org.robolectric.RobolectricTestRunner;
import org.robolectric.annotation.Config;
import org.robolectric.annotation.GraphicsMode;

/**
 * Tests for {@link CarnetScreen}: empty state, retrospective completed-game cards with stamp, score
 * and play count, per-child isolation, and navigation back to the catalogue or into a game.
 */
@RunWith(RobolectricTestRunner.class)
@Config(sdk = 35)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
public final class CarnetScreenTest {

  @Rule public final TestHooks hooks = new TestHooks();

  private static CarnetScreen screen(ScreenRig rig) {
    return new CarnetScreen(rig.activity, rig.host, rig.views);
  }

  private static LocalData.Child addChild(ScreenRig rig, String name) {
    assertEquals(LocalData.AddResult.ADDED, rig.host.localData.addChild(name));
    List<LocalData.Child> children = rig.host.localData.children();
    return children.get(children.size() - 1);
  }

  private static boolean hasImageWithBitmap(ViewGroup root, Bitmap expected) {
    if (expected == null) return false;
    for (int i = 0; i < root.getChildCount(); i++) {
      View child = root.getChildAt(i);
      if (child instanceof ImageView image) {
        Drawable drawable = image.getDrawable();
        if (drawable instanceof BitmapDrawable bitmapDrawable
            && expected.sameAs(bitmapDrawable.getBitmap())) {
          return true;
        }
      } else if (child instanceof ViewGroup nested && hasImageWithBitmap(nested, expected)) {
        return true;
      }
    }
    return false;
  }

  private static void assertNoRatios(ScreenRig rig) {
    int total = rig.host.games.size();
    Pattern ratio = Pattern.compile("\\b\\d+\\s*(/|sur)\\s*" + total + "\\b");
    for (String text : rig.visibleTexts()) {
      assertFalse("Carnet must not show ratio: " + text, ratio.matcher(text).find());
    }
  }

  @Test
  public void emptyStateShowsSnailAndNoGamesOrRatios() throws Exception {
    ScreenRig rig = new ScreenRig();
    rig.host.selectedChild = addChild(rig, "Léa");

    screen(rig).render(rig.content);

    assertTrue(rig.hasText(rig.activity.getString(R.string.carnet_title)));
    assertTrue(
        rig.hasText(rig.activity.getString(R.string.carnet_cover, rig.host.language.of("Léa"))));
    assertTrue(rig.hasText(rig.activity.getString(R.string.carnet_empty)));
    assertFalse(rig.hasText(AppScreens.P1_GAME));
    assertFalse(rig.hasText(AppScreens.P3_GAME));

    Bitmap snail = rig.pictures.get(Look.mascot(false));
    assertNotNull("Expected clay snail bitmap", snail);
    assertTrue("Expected clay snail on empty Carnet", hasImageWithBitmap(rig.content, snail));

    assertNoRatios(rig);
  }

  @Test
  public void completedGamesShowBestScorePlayCountAndStampOnlyForCompletedGames() throws Exception {
    ScreenRig rig = new ScreenRig();
    LocalData.Child child = addChild(rig, "Léa");
    rig.host.selectedChild = child;

    GameDefinition done = rig.game(AppScreens.P1_GAME);
    GameDefinition pending = rig.game(AppScreens.P3_GAME);
    assertTrue(
        rig.host.localData.finishRound(
            child, done.id, done.revision, done.questions.size(), 4, 6, 0, 1_000L));
    assertTrue(
        rig.host.localData.finishRound(
            child, done.id, done.revision, done.questions.size(), 5, 6, 0, 2_000L));

    screen(rig).render(rig.content);

    assertTrue(rig.hasText(done.title));
    assertFalse(rig.hasText(pending.title));
    assertTrue(rig.hasText(rig.activity.getString(R.string.best_score, 5, 6)));
    assertTrue(
        rig.hasText(
            rig.activity.getResources().getQuantityString(R.plurals.carnet_play_count, 2, 2)));

    Bitmap expectedStamp = rig.pictures.get(Stamps.path(done));
    assertNotNull("Expected deterministic stamp bitmap", expectedStamp);
    assertTrue(
        "Expected deterministic stamp on completed game card",
        hasImageWithBitmap(rig.content, expectedStamp));
    assertNoRatios(rig);
  }

  @Test
  public void siblingsCompletedGamesNeverLeakIntoAnotherChildsCarnet() throws Exception {
    ScreenRig rig = new ScreenRig();
    LocalData.Child alice = addChild(rig, "Alice");
    LocalData.Child bob = addChild(rig, "Bob");
    GameDefinition aliceGame = rig.game(AppScreens.P1_GAME);
    GameDefinition bobGame = rig.game(AppScreens.P3_GAME);

    assertTrue(
        rig.host.localData.finishRound(
            alice,
            aliceGame.id,
            aliceGame.revision,
            Round.start(aliceGame).itemCount(),
            6,
            6,
            0,
            1_000L));
    assertTrue(
        rig.host.localData.finishRound(
            bob, bobGame.id, bobGame.revision, Round.start(bobGame).itemCount(), 5, 6, 0, 1_500L));

    rig.host.selectedChild = alice;
    screen(rig).render(rig.content);
    assertTrue(rig.hasText(aliceGame.title));
    assertFalse(rig.hasText(bobGame.title));

    rig.host.selectedChild = bob;
    rig.page();
    screen(rig).render(rig.content);
    assertTrue(rig.hasText(bobGame.title));
    assertFalse(rig.hasText(aliceGame.title));
  }

  @Test
  public void tappingCompletedGameOpensItAndBackReturnsToCatalogue() throws Exception {
    ScreenRig rig = new ScreenRig();
    LocalData.Child child = addChild(rig, "Léa");
    rig.host.selectedChild = child;
    rig.host.screen = Screen.CARNET;

    GameDefinition done = rig.game(AppScreens.P1_GAME);
    assertTrue(
        rig.host.localData.finishRound(
            child, done.id, done.revision, done.questions.size(), 6, 6, 0, 1_000L));

    screen(rig).render(rig.content);

    rig.tap(done.title);
    assertEquals(List.of(done), rig.host.opened);

    rig.tap(rig.activity.getString(R.string.back_to_games));
    assertEquals(Screen.CATALOGUE, rig.host.screen);
    assertNotNull(rig.host.localData.completedResults(child).get(done.id));
  }

  @Test
  public void completedGamesSortNewestFirstAndIgnoreDeletedGameIds() throws Exception {
    ScreenRig rig = new ScreenRig();
    LocalData.Child child = addChild(rig, "Léa");
    rig.host.selectedChild = child;

    GameDefinition older = rig.game(AppScreens.P1_GAME);
    GameDefinition newer = rig.game(AppScreens.P3_GAME);
    assertTrue(
        rig.host.localData.finishRound(
            child, older.id, older.revision, Round.start(older).itemCount(), 5, 6, 0, 1_000L));
    assertTrue(
        rig.host.localData.finishRound(
            child, newer.id, newer.revision, Round.start(newer).itemCount(), 6, 6, 0, 5_000L));
    assertTrue(rig.host.localData.finishRound(child, "removed-old-game", 1, 4, 4, 4, 0, 9_000L));

    screen(rig).render(rig.content);

    List<String> texts = rig.visibleTexts();
    int newerPos = texts.indexOf(newer.title);
    int olderPos = texts.indexOf(older.title);
    assertTrue("Expected newer game in Carnet", newerPos >= 0);
    assertTrue("Expected older game in Carnet", olderPos >= 0);
    assertTrue("Expected newest completed game first", newerPos < olderPos);
    assertNoRatios(rig);
  }

  @Test
  public void unscoredAndPreviousRevisionCompletedGamesRenderTruthfully() throws Exception {
    ScreenRig rig = new ScreenRig();
    LocalData.Child child = addChild(rig, "Léa");
    rig.host.selectedChild = child;

    GameDefinition unscored = rig.game(AppScreens.P1_GAME);
    GameDefinition revised = rig.game(AppScreens.P3_GAME);
    // Write a legacy unscored result (no score/maximum) alongside a previous-revision result.
    String legacyJson =
        String.format(
            "{\"%s\":{\"%s\":{\"revision\":%d,\"count\":%d},\"%s\":{\"revision\":%d,\"count\":%d,\"score\":5,\"maximum\":6,\"attempts\":2}}}",
            child.id,
            unscored.id,
            unscored.revision,
            unscored.questions.size(),
            revised.id,
            revised.revision + 99,
            Round.start(revised).itemCount());
    rig.activity
        .getSharedPreferences(LocalData.PREFERENCES_NAME, Context.MODE_PRIVATE)
        .edit()
        .putString("results", legacyJson)
        .commit();
    rig.host.localData = LocalData.open(rig.activity);
    rig.host.localData.loadChildren();

    screen(rig).render(rig.content);

    assertTrue(rig.hasText(unscored.title));
    assertTrue(rig.hasText(rig.activity.getString(R.string.game_done)));
    assertFalse(rig.hasText(rig.activity.getString(R.string.best_score, 0, 0)));

    assertTrue(rig.hasText(revised.title));
    assertTrue(rig.hasText(rig.activity.getString(R.string.previous_version_done)));
    assertFalse(rig.hasText(rig.activity.getString(R.string.best_score, 5, 6)));
  }

  @Test
  public void unreadableResultsShowsNoticeInsteadOfEmptyCarnet() throws Exception {
    ScreenRig rig = new ScreenRig();
    LocalData.Child child = addChild(rig, "Léa");
    rig.host.selectedChild = child;

    assertEquals(Map.of(), rig.host.localData.completedResults(null));

    rig.activity
        .getSharedPreferences(LocalData.PREFERENCES_NAME, Context.MODE_PRIVATE)
        .edit()
        .putString("results", "{corrupt-json")
        .commit();
    rig.host.localData = LocalData.open(rig.activity);
    rig.host.localData.loadChildren();

    assertEquals(Map.of(), rig.host.localData.completedResults(child));

    screen(rig).render(rig.content);

    assertTrue(rig.hasText(rig.activity.getString(R.string.results_unreadable)));
    assertFalse(rig.hasText(rig.activity.getString(R.string.carnet_empty)));
  }
}
