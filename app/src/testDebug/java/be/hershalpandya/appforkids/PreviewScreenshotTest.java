package be.hershalpandya.appforkids;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Arrays;
import java.util.List;
import org.junit.Rule;
import org.junit.Test;
import org.junit.runner.RunWith;
import org.robolectric.ParameterizedRobolectricTestRunner;
import org.robolectric.ParameterizedRobolectricTestRunner.Parameters;
import org.robolectric.RuntimeEnvironment;
import org.robolectric.annotation.Config;
import org.robolectric.annotation.GraphicsMode;

/** The worksheet preview's first screen, which only the debug build (PREVIEW on) shows. */
@RunWith(ParameterizedRobolectricTestRunner.class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(sdk = 35)
public final class PreviewScreenshotTest {
  @Rule public final TestHooks hooks = new TestHooks();

  @Parameters(name = "{0}")
  public static List<Object[]> devices() {
    return Arrays.stream(Device.values())
        .filter(device -> device != Device.TABLET_MAX_ZOOM)
        .map(device -> new Object[] {device})
        .toList();
  }

  private final Device device;

  public PreviewScreenshotTest(Device device) {
    this.device = device;
  }

  @Test
  public void previewEntryPoint() {
    new AppScreens(device).launch().capture("preview");
  }

  @Test
  public void unclassifiedDraft() throws IOException {
    captureDraft("les-jetons-a-reunir.json", "preview-unclassified");
  }

  @Test
  public void multiTopicReplacement() throws IOException {
    captureDraft("les-mots-classifies.json", "preview-multi-topic");
  }

  /** The sorting board (#223): three baskets and six cards, with a hint, then a sorted card. */
  @Test
  public void sortingBoard() throws IOException {
    GameRound.shuffler = new java.util.Random(0);
    Path draft =
        RuntimeEnvironment.getApplication().getFilesDir().toPath().resolve("worksheet-draft.json");
    Files.copy(Path.of("..", "tests", "fixtures", "les-syllabes-a-ranger.json"), draft);
    try {
      AppScreens app = new AppScreens(device).launch().tap("Les syllabes à ranger").tap("Jouer");
      String word = app.hasText("chat") ? "chat" : "lit";
      app.tap(word).tap("2 syllabes").capture("sorting-hint");
      app.tap("1 syllabe").capture("sorting-sorted");
    } finally {
      Files.delete(draft);
    }
  }

  /** Two cards sorted into one basket show whole, not cut off at the board's edge (#285). */
  @Test
  public void fullBasket() throws IOException {
    Path draft =
        RuntimeEnvironment.getApplication().getFilesDir().toPath().resolve("worksheet-draft.json");
    Files.copy(Path.of("..", "tests", "fixtures", "les-nombres-a-ranger.json"), draft);
    try {
      AppScreens app = new AppScreens(device).launch().tap("Les nombres à ranger").tap("Jouer");
      app.tap("7").tap("5 ou plus").tap("5").tap("5 ou plus");
      if (device == Device.TABLET_100 || device == Device.TABLET_130) {
        app.textOnFirstScreen("✓ 7").textOnFirstScreen("✓ 5");
      }
      app.capture("sorting-full-basket");
    } finally {
      Files.delete(draft);
    }
  }

  /** A picture above the way back and the way out, which stay in sight at normal text (#285). */
  @Test
  public void pictureQuestion() throws IOException {
    Path draft =
        RuntimeEnvironment.getApplication().getFilesDir().toPath().resolve("worksheet-draft.json");
    Files.copy(Path.of("..", "tests", "fixtures", "les-pronoms-en-images.json"), draft);
    try {
      AppScreens app = new AppScreens(device).launch().tap("Les pronoms en images").tap("Jouer");
      app.tap("je").tap("Suivant");
      if (device == Device.TABLET_100) {
        app.onFirstScreen("tu", "je", "elles", "Question précédente", "Retour au catalogue");
      }
      app.capture("picture-question");
    } finally {
      Files.delete(draft);
    }
  }

  private void captureDraft(String fixture, String state) throws IOException {
    Path draft =
        RuntimeEnvironment.getApplication().getFilesDir().toPath().resolve("worksheet-draft.json");
    Files.copy(Path.of("..", "tests", "fixtures", fixture), draft);
    try {
      new AppScreens(device).launch().scrollToEnd().capture(state);
    } finally {
      Files.delete(draft);
    }
  }
}
