package be.hershalpandya.appforkids;

import static be.hershalpandya.appforkids.AppScreens.P1_GAME;
import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertNull;
import static org.junit.Assert.assertTrue;
import static org.robolectric.Shadows.shadowOf;

import android.os.Looper;
import android.text.format.Formatter;
import android.view.View;
import android.view.ViewGroup;
import android.widget.ImageButton;
import android.widget.ImageView;
import android.widget.ScrollView;
import android.widget.TextView;
import androidx.core.view.ViewCompat;
import be.hershalpandya.appforkids.GameAudio.State;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;
import java.util.ArrayList;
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
import org.robolectric.shadows.ShadowLog;
import org.robolectric.shadows.ShadowMediaPlayer;

/**
 * Opening games, playing before the sound is there and when it arrives, leaving and coming back,
 * and the parents' area when sounds are downloaded.
 */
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
    ShadowMediaPlayer.setMediaInfoProvider(source -> new ShadowMediaPlayer.MediaInfo(60_000, 0));
    MainActivity.audioFactory = context -> audio;
  }

  @After
  public void resetTestHooks() {
    MainActivity.audioFactory = AudioSource::open;
    ShadowMediaPlayer.resetStaticState();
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
  public void aWholeGameWorksWithoutItsSoundOrAConnection() {
    audio.answer = State.OFFLINE;
    AppScreens app = waiting().tap(text(R.string.play_without_sound));
    assertGameOpen(app);
    // The 🔊 of a sound that is not there is in its place, dimmed.
    assertDimmed(app, "Compte les étoiles. Touche le bon nombre.", R.string.listen_no_sound);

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
    AppScreens app = waiting().tap(text(R.string.play_without_sound));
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

  private static final String INSTRUCTIONS = "Compte les étoiles. Touche le bon nombre.";
  private static final Path SHIPPED = Path.of("src", "petitsPas", "assets", "games");
  private static final String CHOICES = "conjugaison-1-le-present";
  private static final String MATCHING = "le-present-4-qui-va-avec-qui";
  private static final String SORTING = "pluriel-4-s-x-ou-rien";

  private static void assertDimmed(AppScreens app, String label, int state) {
    View speaker = app.speaker(label);
    assertFalse("🔊 « " + label + " » can be tapped", speaker.isEnabled());
    assertEquals(text(state), String.valueOf(ViewCompat.getStateDescription(speaker)));
    assertTrue(((ImageView) speaker).getImageAlpha() < 255);
    assertNull(speaker.getForeground());
  }

  private static void assertWorks(AppScreens app, String label) {
    View speaker = app.speaker(label);
    assertTrue("🔊 « " + label + " » cannot be tapped", speaker.isEnabled());
    assertNull(ViewCompat.getStateDescription(speaker));
    assertEquals(255, ((ImageView) speaker).getImageAlpha());
    assertNull(speaker.getForeground());
  }

  private static void idleFor(long millis) {
    shadowOf(Looper.getMainLooper()).idleFor(Duration.ofMillis(millis));
  }

  /** The compter starter, opened without its sound, on its instructions; nothing is fetching it. */
  private AppScreens silentInstructions() {
    AppScreens app = waiting().tap(text(R.string.play_without_sound));
    audio.set(P1_ID, State.ABSENT);
    return app;
  }

  /** A shipped game on a fresh launch, its sound there or not. */
  private AppScreens shipped(Device device, String id, boolean sound) throws Exception {
    audio.set(id, sound ? State.READY : State.ABSENT);
    AppScreens app = new AppScreens(device).launch();
    GameDefinition game;
    try (InputStream input = Files.newInputStream(SHIPPED.resolve(id + ".json"))) {
      game = GameDefinition.load(input, app.activity());
    }
    app.activity().games().clear();
    app.activity().games().add(game);
    app.activity().openGame(game);
    if (!sound) {
      app.tap(text(R.string.play_without_sound));
      audio.set(id, State.ABSENT); // Nothing is fetching it.
    }
    return app;
  }

  private static GameDefinition.Question question(AppScreens app) {
    return ((GameRound) app.activity().round()).question();
  }

  /** Plays on until every choice is short: only their 🔊 then decides how the choices lie. */
  private static AppScreens atShortChoices(AppScreens app) {
    app.tap(text(R.string.play));
    while (!question(app).choices.stream().allMatch(choice -> choice.length() <= 4)) {
      app.tap(question(app).answer).tap(text(R.string.next));
    }
    return app;
  }

  private static List<View> views(AppScreens app) {
    app.visibleTexts();
    List<View> all = new ArrayList<>();
    collect(app.activity().getWindow().getDecorView(), all);
    return all;
  }

  private static void collect(View view, List<View> all) {
    if (!view.isShown()) return;
    all.add(view);
    if (view instanceof ViewGroup group) {
      for (int i = 0; i < group.getChildCount(); i++) collect(group.getChildAt(i), all);
    }
  }

  /** Where every text, answer and 🔊 lies on the screen. */
  private static List<String> places(AppScreens app) {
    List<String> places = new ArrayList<>();
    for (View view : views(app)) {
      if (view instanceof TextView words) {
        places.add(words.getText() + " " + LayoutChecks.onScreen(view));
      } else if (view instanceof ImageButton) {
        places.add(view.getContentDescription() + " " + LayoutChecks.onScreen(view));
      }
    }
    return places;
  }

  @Test
  public void aMissingSoundShowsEveryApprovedSpeakerDimmed() {
    List<String> withSound = catalogue().tap(P1_GAME).speakers();

    AppScreens app = silentInstructions();

    // The same texts: one without a recording still has no 🔊.
    assertEquals(withSound, app.speakers());
    assertDimmed(app, INSTRUCTIONS, R.string.listen_no_sound);
    assertWorks(app, text(R.string.play));
    app.tap(text(R.string.play));
    assertEquals(List.of(text(R.string.back_to_catalogue)), app.speakers());
  }

  @Test
  public void aDimmedSpeakerSaysWhetherTheSoundIsOnItsWay() {
    AppScreens app = silentInstructions();

    audio.set(P1_ID, State.DOWNLOADING);
    assertDimmed(app, INSTRUCTIONS, R.string.listen_soon);
    for (State state :
        new State[] {
          State.OFFLINE, State.FAILED, State.NO_SPACE, State.NEEDS_CONFIRMATION, State.ABSENT
        }) {
      audio.set(P1_ID, state);
      assertDimmed(app, INSTRUCTIONS, R.string.listen_no_sound);
    }
  }

  @Test
  public void aRecordingMissingFromAReadyGameStaysDimmed() {
    audio.missing.add(ClipKeys.instructions(P1_ID));

    AppScreens app = catalogue().tap(P1_GAME);

    assertDimmed(app, INSTRUCTIONS, R.string.listen_no_sound);
    assertWorks(app, text(R.string.play));
  }

  @Test
  public void nothingMovesWhenTheSoundOfAQuestionArrives() throws Exception {
    List<String> withSound = places(atShortChoices(shipped(Device.TABLET_100, CHOICES, true)));
    AppScreens app = atShortChoices(shipped(Device.TABLET_100, CHOICES, false));
    String choice = question(app).choices.get(0);
    assertDimmed(app, choice, R.string.listen_no_sound);
    assertEquals(withSound, places(app));

    audio.set(CHOICES, State.READY);

    assertEquals(withSound, places(app));
  }

  @Test
  public void nothingMovesWhenTheSoundOfABoardArrives() throws Exception {
    for (String id : List.of(MATCHING, SORTING)) {
      AppScreens ready = shipped(Device.TABLET_100, id, true).tap(text(R.string.play));
      List<String> withSound = places(ready);
      List<String> speakers = ready.speakers();

      AppScreens app = shipped(Device.TABLET_100, id, false).tap(text(R.string.play));
      assertEquals(id, speakers, app.speakers());
      assertEquals(id, withSound, places(app));
      List<View> shown = views(app);
      audio.set(id, State.READY);

      assertEquals(id, withSound, places(app));
      assertEquals(id, shown, views(app));
    }
  }

  @Test
  public void anArrivalLeavesTheQuestionAsItWasAndTheNextAnswerIsReadAloud() throws Exception {
    AppScreens app = atShortChoices(shipped(Device.PHONE_100, CHOICES, false));
    GameDefinition.Question question = question(app);
    String wrong =
        question.choices.stream()
            .filter(choice -> !choice.equals(question.answer))
            .findFirst()
            .orElseThrow();
    app.tap(wrong).scrollToEnd();
    View focused = app.control(question.answer);
    focused.setFocusableInTouchMode(true);
    assertTrue(focused.requestFocus());
    List<View> shown = views(app);
    ScrollView scroll =
        (ScrollView) shown.stream().filter(v -> v instanceof ScrollView).findFirst().orElseThrow();
    int scrolled = scroll.getScrollY();
    assertTrue(scrolled > 0);
    int score = app.activity().round().score();
    List<ShadowMediaPlayer> players = new ArrayList<>();
    ShadowMediaPlayer.setCreateListener((player, shadow) -> players.add(shadow));
    idleFor(15_000); // P3: a 🔊 waits before it can be tapped.
    app.speaker(text(R.string.back_to_catalogue)).performClick();
    read(); // Lets the tapped clip start before the log is emptied.
    ShadowLog.clear();
    assertEquals(scrolled, scroll.getScrollY());

    audio.set(CHOICES, State.READY);

    assertEquals(shown, views(app));
    assertTrue(focused.hasFocus());
    assertEquals(scrolled, scroll.getScrollY());
    assertEquals(score, app.activity().round().score());
    assertFalse("the tried answer stays tried", app.control(wrong).isEnabled());
    assertEquals(1, players.size());
    assertTrue("the clip goes on", players.get(0).isReallyPlaying());
    assertTrue(read().isEmpty());
    assertWorks(app, wrong);

    app.tap(question.answer);
    assertEquals(List.of(question.presentation("correctFeedback").clip()), read());
  }

  @Test
  public void anArrivalReadsNothingOnP1Instructions() {
    AppScreens app = silentInstructions();
    ShadowLog.clear();

    audio.set(P1_ID, State.READY);

    assertWorks(app, INSTRUCTIONS);
    assertTrue(read().isEmpty());
  }

  private static List<String> read() {
    shadowOf(Looper.getMainLooper()).idle();
    return ShadowLog.getLogsForTag("ReadAloud").stream()
        .filter(item -> item.msg.startsWith("Naming "))
        .map(item -> item.msg.substring("Naming ".length()))
        .toList();
  }

  @Test
  public void aP3WaitRunsWhileTheSoundIsStillMissing() throws Exception {
    AppScreens app = shipped(Device.TABLET_100, CHOICES, false);
    String example = app.activity().games().get(0).workedExample;
    assertDimmed(app, example, R.string.listen_no_sound);

    idleFor(7_500);
    assertDimmed(app, example, R.string.listen_no_sound);
    audio.set(CHOICES, State.READY);

    View speaker = app.speaker(example);
    assertFalse(speaker.isEnabled());
    assertEquals(text(R.string.listen_soon), ViewCompat.getStateDescription(speaker).toString());
    assertEquals(5_000, speaker.getForeground().getLevel(), 500);
    idleFor(7_400);
    assertFalse(speaker.isEnabled());
    idleFor(100);
    assertWorks(app, example);
  }

  @Test
  public void aSoundThatArrivesAfterTheWaitWorksAtOnce() throws Exception {
    AppScreens app = shipped(Device.TABLET_100, CHOICES, false);
    String example = app.activity().games().get(0).workedExample;
    idleFor(15_000);
    assertDimmed(app, example, R.string.listen_no_sound);

    audio.set(CHOICES, State.READY);

    assertWorks(app, example);
  }

  @Test
  public void aMessageShownWithoutSoundCanBeHeardAsSoonAsItArrives() throws Exception {
    AppScreens app = atShortChoices(shipped(Device.TABLET_100, CHOICES, false));
    GameDefinition.Question question = question(app);
    app.tap(question.answer);
    assertDimmed(app, question.correctFeedback, R.string.listen_no_sound);

    audio.set(CHOICES, State.READY);

    assertWorks(app, question.correctFeedback);
  }

  @Test
  public void rotationOnEveryGameScreenAsksForTheMissingSoundAgain() {
    AppScreens app = silentInstructions();
    rotateWithoutSound(app);
    assertGameOpen(app);
    assertDimmed(app, INSTRUCTIONS, R.string.listen_soon);

    app.tap(text(R.string.play));
    app.tap("4");
    List<String> question = app.visibleTexts();
    rotateWithoutSound(app);
    assertEquals(question, app.visibleTexts());

    app.tap(text(R.string.next));
    for (String next : new String[] {text(R.string.next), text(R.string.finish)}) {
      for (String choice : List.copyOf(app.visibleTexts())) {
        if (!app.hasText(next) && choice.matches("\\d+")) app.tap(choice);
      }
      app.tap(next);
    }
    assertTrue(app.hasText(text(R.string.game_over)));
    List<String> end = app.visibleTexts();
    rotateWithoutSound(app);
    assertEquals(end, app.visibleTexts());
  }

  private void rotateWithoutSound(AppScreens app) {
    audio.set(P1_ID, State.OFFLINE);
    audio.prepared.clear();
    app.rotate();
    assertEquals(List.of(P1_ID), audio.prepared);
  }

  @Test
  public void aSoundThatArrivesInTheBackgroundWorksOnReturn() {
    AppScreens app = silentInstructions();
    app.controller().pause();

    audio.set(P1_ID, State.READY);
    assertDimmed(app, INSTRUCTIONS, R.string.listen_no_sound);
    app.controller().resume();

    assertWorks(app, INSTRUCTIONS);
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

  @Test
  public void theCatalogueTakesTheMarkFromAGameWhoseSoundIsRemoved() {
    AppScreens app = catalogue();
    long ready = readyTags(app);
    assertTrue(ready > 0);

    audio.set(P1_ID, State.ABSENT);
    assertEquals(ready - 1, readyTags(app));

    audio.set(P1_ID, State.READY);
    assertEquals(ready, readyTags(app));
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
