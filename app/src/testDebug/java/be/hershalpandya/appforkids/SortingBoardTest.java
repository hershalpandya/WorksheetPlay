package be.hershalpandya.appforkids;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertNotNull;
import static org.junit.Assert.assertNull;
import static org.junit.Assert.assertTrue;

import android.animation.ValueAnimator;
import android.graphics.Rect;
import android.view.View;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import org.json.JSONArray;
import org.json.JSONObject;
import org.junit.After;
import org.junit.Rule;
import org.junit.Test;
import org.junit.runner.RunWith;
import org.robolectric.RobolectricTestRunner;
import org.robolectric.RuntimeEnvironment;
import org.robolectric.annotation.Config;

/** The sorting board played through the preview, as a child taps it (#223). */
@RunWith(RobolectricTestRunner.class)
@Config(sdk = 35)
public final class SortingBoardTest {
  @Rule public final TestHooks hooks = new TestHooks();

  private static final String TITLE = "Les nombres à ranger";
  private static final String SMALL = "moins de 5";
  private static final String LARGE = "5 ou plus";

  @Test
  public void aChildSortsEveryCardAfterAHintAndReplaysFromNothing() throws Exception {
    JSONObject draft = SortingRoundTest.fixture("les-nombres-a-ranger");
    JSONObject seven = draft.getJSONArray("items").getJSONObject(1);
    AppScreens app = preview(draft);
    assertTrue(app.hasText("Touche une carte, puis son panier."));
    assertTrue(app.hasText("1. Touche une carte. 2. Touche son panier."));
    assertTrue(app.hasText("Cartes rangées : 0 sur 4"));

    app.tap("7");
    assertTrue(app.hasText("Carte choisie : 7"));
    assertTrue("a chosen card shows a shape too", app.hasText("● 7"));
    app.tap(SMALL);
    assertTrue(app.hasText(seven.getString("retryFeedback")));

    app.rotate();
    assertTrue("a rotation keeps the hint", app.hasText(seven.getString("retryFeedback")));
    assertTrue("and the chosen card", app.hasText("● 7"));

    app.tap(LARGE);
    assertTrue(app.hasText(seven.getString("correctFeedback")));
    assertTrue(app.hasDescription("7, dans le panier 5 ou plus"));
    assertTrue(app.hasText("Cartes rangées : 1 sur 4"));

    app.tap("2").tap(SMALL).tap("4").tap(SMALL).tap("5").tap(LARGE);
    app.tap("Terminer");
    assertTrue(app.hasText("Bravo, tu as rangé tous les nombres !"));
    assertTrue(app.hasText("Tes points : 7/8"));
    app.tap("Rejouer");
    assertTrue(app.hasText("Cartes rangées : 0 sur 4"));
    assertFalse(app.hasDescription("7, dans le panier 5 ou plus"));
  }

  @Test
  public void aSortedCardMakesTheSnailCheerOnceAndAHintDoesNot() throws Exception {
    AppScreens app = preview(SortingRoundTest.fixture("les-nombres-a-ranger"));
    // The screen tests keep the cheer off; this test is about it (#221).
    Cheer.enabled = true;
    app.tap("7").tap(SMALL);
    assertNull("a hint keeps the waiting snail still", app.cheer());

    app.tap(LARGE);
    ValueAnimator cheer = app.cheer();
    assertNotNull("a sorted card makes the snail cheer", cheer);
    assertTrue(cheer.getDuration() < 1000);
    assertEquals(0, cheer.getRepeatCount());

    app.rotate();
    assertTrue(app.hasText("Cartes rangées\u00A0: 1 sur 4"));
    assertNull("a rotation does not replay the cheer", app.cheer());
  }

  @Test
  @Config(sdk = 31)
  public void longWaitingListStillLeavesTheBasketsReachableAtMaximumZoom() throws Exception {
    JSONObject draft = SortingRoundTest.fixture("les-nombres-a-ranger");
    for (int number = 10; number < 22; number++) {
      draft
          .getJSONArray("items")
          .put(
              new JSONObject()
                  .put("text", String.valueOf(number))
                  .put("basket", LARGE)
                  .put("correctFeedback", "Tu as trouvé son panier.")
                  .put("retryFeedback", "Compare le nombre à 5."));
    }
    Files.write(draftFile(), draft.toString().getBytes(StandardCharsets.UTF_8));
    AppScreens app = new AppScreens(Device.TABLET_MAX_ZOOM).launch().tap(TITLE).tap("Jouer");
    app.onFirstScreen(SMALL, LARGE).tap("7").onFirstScreen(SMALL, LARGE).tap(LARGE);
    assertTrue(app.hasDescription("7, dans le panier 5 ou plus"));
  }

  @Test
  public void cardsAndHintsReadTheirApprovedClipsLikeMatching() throws Exception {
    JSONObject synonyms = starter("les-mots-de-meme-sens");
    String retry = synonyms.getJSONArray("pairs").getJSONObject(0).getString("retryFeedback");
    JSONObject draft = SortingRoundTest.fixture("les-nombres-a-ranger");
    draft.put("id", "les-mots-de-meme-sens");
    JSONObject first = draft.getJSONArray("items").getJSONObject(0);
    first
        .put("text", AppScreens.P3_GAME)
        .put("retryFeedback", retry)
        .put(
            "presentation",
            new JSONObject()
                .put("text", clip("title"))
                .put("retryFeedback", clip("retry-1"))
                .put("correctFeedback", clip("title")));

    AppScreens app = preview(draft);
    app.speakerBeside(AppScreens.P3_GAME);
    app.tap(AppScreens.P3_GAME).tap(LARGE).speakerBeside(retry);
    app.tap(SMALL);
    assertFalse("a clip whose words differ is not offered", app.speakers().contains(retry));
    assertEquals(0, app.speakers().stream().filter(s -> s.startsWith("Oui")).count());
  }

  @Test
  public void itemsWithApprovedClipsKeepEqualColumnsAndStayStillWhenSorted() throws Exception {
    assertReadAloudGridStaysEqualAndStill(Device.TABLET_100);
    assertReadAloudGridStaysEqualAndStill(Device.PHONE_100);
  }

  private static void assertReadAloudGridStaysEqualAndStill(Device device) throws Exception {
    JSONObject draft = SortingRoundTest.fixture("les-nombres-a-ranger");
    draft.put("id", "compter-les-etoiles");
    JSONArray items = draft.getJSONArray("items");
    String[] clips = {
      "variation-audio-7", "variation-audio-10", null, "variation-audio-5",
    };
    for (int i = 0; i < clips.length; i++) {
      if (clips[i] != null) {
        items
            .getJSONObject(i)
            .put(
                "presentation",
                new JSONObject().put("text", gameClip("compter-les-etoiles", clips[i])));
      }
    }

    AppScreens app = preview(draft, device);
    String[] labels = {"2", "7", "4", "5"};
    View[] tiles = new View[labels.length];
    int[] cellWidths = new int[labels.length];
    for (int i = 0; i < labels.length; i++) {
      tiles[i] = app.control(labels[i]);
      View cell = clips[i] != null ? (View) tiles[i].getParent() : tiles[i];
      cellWidths[i] = cell.getWidth();
    }
    for (int i = 1; i < cellWidths.length; i++) {
      assertEquals(
          "equal column widths on " + device + " for item " + labels[i],
          cellWidths[0],
          cellWidths[i],
          1.0);
    }

    View cell0 = (View) tiles[0].getParent();
    View row0 = (View) cell0.getParent();
    View waiting = (View) row0.getParent();
    int row0HeightBefore = row0.getHeight();
    int waitingHeightBefore = waiting.getHeight();

    String[] stableLabels = {"7", "4", "5", SMALL, LARGE};
    TrackedView[] tracked = new TrackedView[stableLabels.length];
    for (int i = 0; i < stableLabels.length; i++) {
      View view = app.control(stableLabels[i]);
      tracked[i] =
          new TrackedView(stableLabels[i], relativeTo(view, waiting), LayoutChecks.onScreen(view));
    }

    sortAndVerifyStable(
        app, device, "2", SMALL, row0, waiting, row0HeightBefore, waitingHeightBefore, tracked, 0);
    sortAndVerifyStable(
        app, device, "7", LARGE, row0, waiting, row0HeightBefore, waitingHeightBefore, tracked, 1);
  }

  private record TrackedView(String label, Rect gridBounds, Rect screenBounds) {}

  private static void sortAndVerifyStable(
      AppScreens app,
      Device device,
      String item,
      String basket,
      View row0,
      View waiting,
      int row0HeightBefore,
      int waitingHeightBefore,
      TrackedView[] tracked,
      int startIndex) {
    app.tap(item).tap(basket);
    assertFalse("sorted item " + item + " speaker is hidden", app.speakers().contains(item));
    assertEquals("row 0 height unchanged on " + device, row0HeightBefore, row0.getHeight());
    assertEquals(
        "waiting grid height unchanged on " + device, waitingHeightBefore, waiting.getHeight());
    for (int i = startIndex; i < tracked.length; i++) {
      TrackedView entry = tracked[i];
      View view = app.control(entry.label());
      assertEquals(
          "unchanged grid-relative bounds on " + device + " for « " + entry.label() + " »",
          entry.gridBounds(),
          relativeTo(view, waiting));
      if (device.landscape()) {
        assertEquals(
            "unchanged screen bounds on " + device + " for « " + entry.label() + " »",
            entry.screenBounds(),
            LayoutChecks.onScreen(view));
      }
    }
  }

  private static Rect relativeTo(View view, View ancestor) {
    Rect bounds = LayoutChecks.onScreen(view);
    Rect origin = LayoutChecks.onScreen(ancestor);
    bounds.offset(-origin.left, -origin.top);
    return bounds;
  }

  private static JSONObject clip(String suffix) throws Exception {
    return gameClip("les-mots-de-meme-sens", suffix);
  }

  private static JSONObject gameClip(String gameId, String suffix) throws Exception {
    return new JSONObject().put("clip", "game-" + gameId + "-" + suffix);
  }

  private static JSONObject starter(String id) throws Exception {
    Path source = Path.of("..", "tests", "fixtures", "starter-catalogue", id + ".json");
    return new JSONObject(new String(Files.readAllBytes(source), StandardCharsets.UTF_8));
  }

  /** The draft stays until the test ends: a rotation reloads the catalogue, draft included. */
  private static Path draftFile() {
    return RuntimeEnvironment.getApplication()
        .getFilesDir()
        .toPath()
        .resolve("worksheet-draft.json");
  }

  @After
  public void removeDraft() throws Exception {
    Files.deleteIfExists(draftFile());
  }

  private static AppScreens preview(JSONObject draft) throws Exception {
    return preview(draft, Device.TABLET_100);
  }

  private static AppScreens preview(JSONObject draft, Device device) throws Exception {
    Files.write(draftFile(), draft.toString().getBytes(StandardCharsets.UTF_8));
    return new AppScreens(device).launch().tap(TITLE).tap("Jouer");
  }
}
