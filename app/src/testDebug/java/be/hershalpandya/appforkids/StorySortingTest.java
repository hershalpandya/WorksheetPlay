package be.hershalpandya.appforkids;

import static org.junit.Assert.assertNotNull;
import static org.junit.Assert.assertNull;
import static org.junit.Assert.assertTrue;

import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import org.json.JSONObject;
import org.junit.After;
import org.junit.Rule;
import org.junit.Test;
import org.junit.runner.RunWith;
import org.robolectric.RobolectricTestRunner;
import org.robolectric.RuntimeEnvironment;
import org.robolectric.annotation.Config;

/** The snail's story (#222) on a sorting game (#223), played through the preview. */
@RunWith(RobolectricTestRunner.class)
@Config(sdk = 35)
public final class StorySortingTest {
  @Rule public final TestHooks hooks = new TestHooks();

  private static final String INTRO = "L’escargot range ses nombres dans deux paniers.";
  private static final String ENDING = "Tous les nombres sont dans leur panier.";

  @Test
  public void theIntroComesBeforePlayAndTheEndingAfterIt() throws Exception {
    JSONObject draft = SortingRoundTest.fixture("les-nombres-a-ranger");
    draft.put("story", new JSONObject().put("intro", INTRO).put("ending", ENDING));
    Files.write(draftFile(), draft.toString().getBytes(StandardCharsets.UTF_8));

    AppScreens app = new AppScreens(Device.TABLET_100).launch().tap("Les nombres à ranger");
    assertTrue(app.hasText(INTRO));
    app.tap("Jouer");
    app.tap("2").tap("moins de 5").tap("7").tap("5 ou plus");
    app.tap("4").tap("moins de 5").tap("5").tap("5 ou plus");
    app.tap("Terminer");
    assertTrue(app.hasText(draft.getString("completionMessage")));
    assertTrue(app.hasText(ENDING));
  }

  @Test
  public void theSnailTellingTheEndingCheersOnceAndNotAfterRotation() throws Exception {
    JSONObject draft = SortingRoundTest.fixture("les-nombres-a-ranger");
    draft.put("story", new JSONObject().put("intro", INTRO).put("ending", ENDING));
    Files.write(draftFile(), draft.toString().getBytes(StandardCharsets.UTF_8));

    AppScreens app = new AppScreens(Device.TABLET_100).launch().tap("Les nombres à ranger");
    // The screen tests keep the cheer off; this test is about it (#221).
    Cheer.enabled = true;
    app.tap("Jouer");
    app.tap("2").tap("moins de 5").tap("7").tap("5 ou plus");
    app.tap("4").tap("moins de 5").tap("5").tap("5 ou plus");
    app.tap("Terminer");
    assertTrue(app.hasText(ENDING));
    assertNotNull("the story's snail cheers at the end", app.cheer());

    app.rotate();
    assertTrue(app.hasText(ENDING));
    assertNull("a rotation does not replay the cheer", app.cheer());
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
