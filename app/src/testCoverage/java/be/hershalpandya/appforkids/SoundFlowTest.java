package be.hershalpandya.appforkids;

import static be.hershalpandya.appforkids.AppScreens.P1_GAME;
import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertTrue;

import android.text.format.Formatter;
import be.hershalpandya.appforkids.GameAudio.State;
import java.util.List;
import org.junit.After;
import org.junit.Before;
import org.junit.Rule;
import org.junit.Test;
import org.junit.runner.RunWith;
import org.robolectric.RobolectricTestRunner;
import org.robolectric.RuntimeEnvironment;
import org.robolectric.annotation.Config;
import org.robolectric.annotation.GraphicsMode;
import org.robolectric.shadows.ShadowDialog;

/** Opening games, leaving and coming back, and the parents' area when sounds are downloaded. */
@RunWith(RobolectricTestRunner.class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(sdk = 35)
public final class SoundFlowTest {
  private static final String P1_ID = "compter-les-etoiles";

  @Rule public final TestHooks hooks = new TestHooks();

  private FakeGameAudio audio;

  @Before
  public void fakeTheSounds() {
    ShadowDialog.reset();
    audio = new FakeGameAudio(RuntimeEnvironment.getApplication());
    MainActivity.audioFactory = context -> audio;
  }

  @After
  public void resetTestHooks() {
    MainActivity.audioFactory = AudioSource::open;
  }

  private AppScreens catalogue() {
    AppScreens app = new AppScreens(Device.TABLET_100);
    return app.launch().addChild("Zoe").tap("Zoe");
  }

  private AppScreens waiting() {
    audio.set(P1_ID, State.ABSENT);
    return catalogue().tap(P1_GAME);
  }

  private static String text(AppScreens app, int id) {
    return app.activity().getString(id);
  }

  private static String text(int id) {
    return RuntimeEnvironment.getApplication().getString(id);
  }

  private static void assertWaiting(AppScreens app) {
    assertTrue(app.visibleTexts().toString(), app.hasText(text(app, R.string.sound_coming)));
    assertFalse(app.hasText(text(app, R.string.play)));
  }

  private static void assertGameOpen(AppScreens app) {
    assertTrue(app.visibleTexts().toString(), app.hasText(text(app, R.string.play)));
    assertFalse(app.hasText(text(app, R.string.sound_coming)));
  }

  @Test
  public void aReadyGameOpensAtOnce() {
    AppScreens app = catalogue().tap(P1_GAME);

    assertGameOpen(app);
    assertTrue(audio.prepared.isEmpty());
    assertEquals(List.of(P1_ID), audio.playedGames);
  }

  @Test
  public void aGameWithoutItsSoundWaitsAndThenOpensByItself() {
    AppScreens app = waiting();
    assertWaiting(app);
    assertEquals(List.of(P1_ID), audio.prepared);
    assertTrue(audio.playedGames.isEmpty());

    audio.set(P1_ID, State.READY);

    assertGameOpen(app);
    assertEquals(List.of(P1_ID), audio.playedGames);
  }

  @Test
  public void aFailedDownloadIsDrawnAndCanBeRetried() {
    AppScreens app = waiting();
    audio.set(P1_ID, State.FAILED);
    assertTrue(app.hasText(text(app, R.string.sound_missing)));

    app.tap(text(app, R.string.retry_sound));

    assertWaiting(app);
    assertEquals(List.of(P1_ID, P1_ID), audio.prepared);
  }

  @Test
  public void backReturnsToTheCatalogueAndTheSoundNoLongerOpensTheGame() {
    AppScreens app = waiting();

    app.activity().onBackPressed();
    assertTrue(app.hasText(P1_GAME));
    audio.set(P1_ID, State.READY);

    assertFalse(app.hasText(text(app, R.string.play)));
    assertTrue(audio.playedGames.isEmpty());
  }

  @Test
  public void rotationKeepsTheWaitingPageAndAsksAgain() {
    AppScreens app = waiting();

    app.rotate();

    assertWaiting(app);
    assertEquals(List.of(P1_ID, P1_ID), audio.prepared);
    audio.set(P1_ID, State.READY);
    assertGameOpen(app);
  }

  @Test
  public void rotationWhileOfflineStillSaysThatThereIsNoSound() {
    audio.answer = State.OFFLINE;
    AppScreens app = waiting();
    assertTrue(app.hasText(text(app, R.string.sound_missing)));

    audio.set(P1_ID, State.ABSENT);
    app.rotate();

    assertTrue(app.visibleTexts().toString(), app.hasText(text(app, R.string.sound_missing)));
  }

  @Test
  public void aSoundThatArrivesDuringTheParentCheckOpensTheGameWithoutIt() {
    audio.answer = State.OFFLINE;
    AppScreens app = waiting().tap("Jouer sans le son");
    assertTrue(ShadowDialog.getLatestDialog().isShowing());

    audio.set(P1_ID, State.READY);

    assertGameOpen(app);
    app.noDialogOpen();
    assertEquals(List.of(P1_ID), audio.playedGames);
  }

  @Test
  public void aWholeGameWorksWithoutItsSoundOrAConnection() {
    audio.answer = State.OFFLINE;
    AppScreens app = waiting().tap(text(R.string.play_without_sound)).passParentCheck();
    assertGameOpen(app);
    // Nothing on the page promises a sound that is not there.
    assertFalse(app.speakers().contains("Compte les étoiles. Touche le bon nombre."));

    app.tap(text(R.string.play));
    for (String next : new String[] {"Suivant", "Suivant", "Terminer"}) {
      for (String choice : List.copyOf(app.visibleTexts())) {
        if (!app.hasText(next) && choice.matches("\\d+")) app.tap(choice);
      }
      app.tap(next);
    }

    assertTrue(app.visibleTexts().toString(), app.hasText(text(R.string.game_over)));
    assertTrue(app.hasText(text(R.string.replay)));
  }

  @Test
  public void aSilentRoundGoesOnWhenItsDownloadEndsOrTheTabletTurns() {
    AppScreens app = waiting().tap(text(R.string.play_without_sound)).passParentCheck();
    app.tap(text(R.string.play));
    List<String> question = app.visibleTexts();

    audio.set(P1_ID, State.READY);
    assertEquals(question, app.visibleTexts());

    audio.set(P1_ID, State.OFFLINE);
    app.rotate();
    assertEquals(question, app.visibleTexts());
  }

  @Test
  public void aSoundThatArrivesInTheBackgroundOpensTheGameOnReturn() {
    AppScreens app = waiting();
    app.controller().pause();

    audio.set(P1_ID, State.READY);
    assertTrue(audio.playedGames.isEmpty());
    app.controller().resume();

    assertGameOpen(app);
  }

  @Test
  public void theCatalogueMarksOnlyTheReadyGames() {
    audio.other = GameAudio.Status.of(State.ABSENT);
    AppScreens app = catalogue();
    assertFalse(app.hasText(text(app, R.string.plays_offline)));

    audio.set(P1_ID, State.READY);
    assertEquals(1, readyTags(app));
    // Once, however often the sounds change.
    audio.set(P1_ID, State.READY);
    assertEquals(1, readyTags(app));

    app.rotate();
    assertEquals(1, readyTags(app));
  }

  private static long readyTags(AppScreens app) {
    return app.visibleTexts().stream().filter(text(app, R.string.plays_offline)::equals).count();
  }

  @Test
  public void theCatalogueMarksNothingWhenEverySoundIsInTheApp() {
    audio.downloads = false;

    AppScreens app = catalogue();

    assertFalse(app.hasText(text(app, R.string.plays_offline)));
  }

  private AppScreens parentsArea() {
    AppScreens app = new AppScreens(Device.TABLET_100).launch();
    return app.tap(text(app, R.string.parents_area)).passParentCheck();
  }

  @Test
  public void theParentsAreaShowsTheSpaceUsedAndDeletesAfterConfirmation() {
    audio.downloadedGames = 3;
    audio.downloadedBytes = 2_500_000;
    AppScreens app = parentsArea();
    String used =
        app.activity()
            .getResources()
            .getQuantityString(
                R.plurals.sounds_used,
                3,
                3,
                Formatter.formatShortFileSize(app.activity(), 2_500_000));
    assertTrue(app.visibleTexts().toString(), app.hasText(used));

    app.tap(text(app, R.string.delete_sounds));
    assertEquals(0, audio.deletions);
    app.confirmDialog();

    assertEquals(1, audio.deletions);
    assertTrue(app.hasText(text(app, R.string.sounds_none)));
    assertFalse(app.hasText(text(app, R.string.delete_sounds)));
  }

  @Test
  public void theParentsAreaSaysNothingOfSoundsThatAreInTheApp() {
    MainActivity.audioFactory = context -> new InAppAudio(context.getAssets());

    AppScreens app = parentsArea();

    assertFalse(app.hasText(text(app, R.string.parents_sounds_section)));
    assertFalse(app.hasText(text(app, R.string.delete_sounds)));
  }
}
