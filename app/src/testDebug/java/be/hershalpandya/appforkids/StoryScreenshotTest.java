package be.hershalpandya.appforkids;

import static be.hershalpandya.appforkids.AppScreens.P3_GAME;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertTrue;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Arrays;
import java.util.List;
import org.json.JSONException;
import org.json.JSONObject;
import org.junit.After;
import org.junit.Before;
import org.junit.Rule;
import org.junit.Test;
import org.junit.runner.RunWith;
import org.robolectric.ParameterizedRobolectricTestRunner;
import org.robolectric.ParameterizedRobolectricTestRunner.Parameters;
import org.robolectric.RuntimeEnvironment;
import org.robolectric.annotation.Config;
import org.robolectric.annotation.GraphicsMode;

/**
 * The snail's optional story (#222): the intro beside the waiting snail before play, the ending
 * beside the cheering snail after it. A synthetic preview draft adds a story to the P3 starter.
 */
@RunWith(ParameterizedRobolectricTestRunner.class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(sdk = 35)
public final class StoryScreenshotTest {
  @Rule public final TestHooks hooks = new TestHooks();

  static final String INTRO =
      "L’escargot a mélangé ses mots : aide-le à retrouver ceux qui ont le même sens.";
  static final String ENDING = "Tous les mots ont retrouvé leur ami. L’escargot est content.";

  @Parameters(name = "{0}")
  public static List<Object[]> devices() {
    return Arrays.stream(Device.values())
        .filter(device -> device != Device.TABLET_MAX_ZOOM)
        .map(device -> new Object[] {device})
        .toList();
  }

  private final AppScreens app;
  private Path draft;

  public StoryScreenshotTest(Device device) {
    app = new AppScreens(device);
  }

  @Before
  public void writeDraft() throws IOException, JSONException {
    Path starter = Path.of("src", "petitsPas", "assets", "games", "les-mots-de-meme-sens.json");
    JSONObject game =
        new JSONObject(new String(Files.readAllBytes(starter), StandardCharsets.UTF_8));
    // One set of pairs, so every round shows the same words.
    game.remove("pairVariations");
    game.put("story", new JSONObject().put("intro", INTRO).put("ending", ENDING));
    draft =
        RuntimeEnvironment.getApplication().getFilesDir().toPath().resolve("worksheet-draft.json");
    Files.write(draft, game.toString().getBytes(StandardCharsets.UTF_8));
  }

  @After
  public void removeDraft() throws IOException {
    Files.deleteIfExists(draft);
  }

  @Test
  public void introBeforePlay() {
    app.launch().tap(P3_GAME).onFirstScreen("Jouer");
    assertTrue(app.visibleTexts().contains(INTRO));
    // Without an approved clip the line gets no 🔊, and nothing else breaks.
    assertFalse(app.hasDescription(AppScreens.SPEAKER + INTRO));
    app.capture("story-intro");
  }

  @Test
  public void endingAfterPlay() {
    app.launch()
        .tap(P3_GAME)
        .tap("Jouer")
        .tap("content")
        .tap("heureux")
        .tap("commencer")
        .tap("débuter")
        .tap("joli")
        .tap("beau")
        .tap("Terminer")
        .onFirstScreen("Rejouer");
    List<String> texts = app.visibleTexts();
    assertTrue(texts.contains(ENDING));
    assertTrue(texts.contains("Bravo, tu as retrouvé toutes les paires de synonymes\u202F!"));
    app.capture("story-ending");
  }
}
