package be.hershalpandya.appforkids;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertNotEquals;
import static org.junit.Assert.assertNotNull;

import android.graphics.drawable.Drawable;
import android.graphics.drawable.GradientDrawable;
import android.graphics.drawable.LayerDrawable;
import android.view.View;
import android.view.ViewGroup;
import android.widget.TextView;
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

/** The matching board's feedback card keeps its colour when the screen is rebuilt. */
@RunWith(RobolectricTestRunner.class)
@Config(sdk = 35)
public final class MatchingBoardTest {
  @Rule public final TestHooks hooks = new TestHooks();

  private static final String ID = "les-mots-de-meme-sens";

  @Test
  public void aRetryHintKeepsItsWarmColourAfterARotation() throws Exception {
    JSONObject draft = draft();
    String retry = draft.getJSONArray("pairs").getJSONObject(0).getString("retryFeedback");
    AppScreens app = preview(draft);

    app.tap("content").tap("débuter");
    assertEquals(Look.ATTENTION, feedbackFace(app, retry));

    app.rotate();
    assertEquals("after a rotation", Look.ATTENTION, feedbackFace(app, retry));
  }

  @Test
  public void aCorrectPairKeepsItsGoodColourAfterARotation() throws Exception {
    JSONObject draft = draft();
    String correct = draft.getJSONArray("pairs").getJSONObject(0).getString("correctFeedback");
    AppScreens app = preview(draft);

    app.tap("content").tap("heureux");
    int before = feedbackFace(app, correct);
    assertNotEquals("a right pair is not the retry colour", Look.ATTENTION, before);

    app.rotate();
    assertEquals("after a rotation", before, feedbackFace(app, correct));
  }

  /** The colour of the card that holds {@code message}, as a child sees it. */
  private static int feedbackFace(AppScreens app, String message) {
    View text = find(app.activity().getWindow().getDecorView(), message);
    assertNotNull("No feedback « " + message + " » on screen", text);
    for (View view = text; view != null; view = (View) view.getParent()) {
      Drawable background = view.getBackground();
      // A flat card is one shape; a tile standing up from the page is layers.
      if (background instanceof GradientDrawable) {
        return ((GradientDrawable) background).getColor().getDefaultColor();
      }
      if (background instanceof LayerDrawable) {
        LayerDrawable layers = (LayerDrawable) background;
        Drawable top = layers.getDrawable(layers.getNumberOfLayers() - 1);
        if (top instanceof GradientDrawable) {
          return ((GradientDrawable) top).getColor().getDefaultColor();
        }
      }
      if (!(view.getParent() instanceof View)) break;
    }
    throw new AssertionError("The feedback « " + message + " » has no card");
  }

  private static View find(View view, String message) {
    if (view instanceof TextView && message.equals(((TextView) view).getText().toString())) {
      return view;
    }
    if (view instanceof ViewGroup) {
      ViewGroup group = (ViewGroup) view;
      for (int i = 0; i < group.getChildCount(); i++) {
        View found = find(group.getChildAt(i), message);
        if (found != null) return found;
      }
    }
    return null;
  }

  private static JSONObject draft() throws Exception {
    Path source = Path.of("..", "tests", "fixtures", "starter-catalogue", ID + ".json");
    return new JSONObject(new String(Files.readAllBytes(source), StandardCharsets.UTF_8))
        .put("schemaVersion", 2)
        .put("revision", 2)
        .put("vocabularyVersion", 1)
        .put(
            "classification",
            new JSONArray()
                .put(
                    new JSONObject()
                        .put("subject", "french")
                        .put("topics", new JSONArray().put("synonyms"))));
  }

  private static AppScreens preview(JSONObject draft) throws Exception {
    Files.write(draftFile(), draft.toString().getBytes(StandardCharsets.UTF_8));
    return new AppScreens(Device.TABLET_100).launch().tap(AppScreens.P3_GAME).tap("Jouer");
  }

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
}
