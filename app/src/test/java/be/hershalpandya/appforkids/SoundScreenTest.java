package be.hershalpandya.appforkids;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertSame;
import static org.junit.Assert.assertTrue;

import android.app.AlertDialog;
import android.view.View;
import android.view.ViewGroup;
import android.widget.ProgressBar;
import android.widget.TextView;
import be.hershalpandya.appforkids.GameAudio.State;
import java.io.ByteArrayInputStream;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.Random;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import org.json.JSONObject;
import org.junit.Before;
import org.junit.Rule;
import org.junit.Test;
import org.junit.runner.RunWith;
import org.robolectric.RobolectricTestRunner;
import org.robolectric.annotation.Config;
import org.robolectric.shadows.ShadowDialog;

/** The page between tapping a game and playing it, while its sound is not on the device. */
@RunWith(RobolectricTestRunner.class)
@Config(sdk = 35)
public final class SoundScreenTest {
  @Rule public final TestHooks hooks = new TestHooks();

  private ScreenRig rig;
  private FakeGameAudio audio;
  private SoundScreen screen;

  @Before
  public void openRig() throws Exception {
    ShadowDialog.reset();
    Dialogs.parentQuestions = new Random(52);
    rig = new ScreenRig();
    audio = new FakeGameAudio(rig.activity);
    audio.other = GameAudio.Status.of(State.ABSENT);
    rig.host.audio = audio;
    rig.host.games =
        List.of(copy("P1", 0), copy("P1", 1), copy("P2", 0), copy("P3", 0), copy("P3", 1));
    screen = new SoundScreen(rig.activity, rig.host, rig.views, rig.dialogs);
  }

  @Test
  public void whileTheSoundComesThereIsABarAndTheGameCanStartWithoutIt() {
    GameDefinition game = game("P1", 0);
    audio.set(game.id, new GameAudio.Status(State.DOWNLOADING, 40));

    screen.render(rig.content, game);

    assertTrue(rig.hasText(game.title));
    assertTrue(rig.hasText(text(R.string.sound_coming)));
    assertEquals(40, bar().getProgress());
    assertTrue(rig.hasText(text(R.string.back_to_catalogue)));
    assertFalse(rig.hasText(text(R.string.retry_sound)));
    assertFalse(rig.hasText(text(R.string.download_sound)));
    assertTrue(rig.hasText(text(R.string.play_without_sound)));
  }

  @Test
  public void everyWayOfFailingSaysWhyAndOffersARetry() {
    GameDefinition game = game("P1", 0);
    State[] states = {State.ABSENT, State.OFFLINE, State.FAILED, State.NO_SPACE};
    for (State state : states) {
      audio.set(game.id, state);
      rig.page();
      screen.render(rig.content, game);

      int message = state == State.NO_SPACE ? R.string.sound_no_space : R.string.sound_missing;
      assertTrue(state.name(), rig.hasText(text(message)));
      assertTrue(state.name(), rig.hasText(text(R.string.play_without_sound)));
      assertTrue(state.name(), rig.hasText(text(R.string.back_to_catalogue)));
      assertTrue(state.name(), bars().isEmpty());
      rig.tap(text(R.string.retry_sound));
    }
    assertEquals(List.of(game, game, game, game), rig.host.fetched);
    assertEquals(0, audio.asked);
  }

  @Test
  public void mobileDataAsksGooglePlaysQuestion() {
    GameDefinition game = game("P1", 0);
    audio.set(game.id, State.NEEDS_CONFIRMATION);

    screen.render(rig.content, game);

    assertTrue(rig.hasText(text(R.string.sound_mobile_data)));
    assertTrue(rig.hasText(text(R.string.play_without_sound)));
    assertFalse(rig.hasText(text(R.string.retry_sound)));
    rig.tap(text(R.string.download_sound));
    assertEquals(1, audio.asked);
    assertTrue(rig.host.fetched.isEmpty());
  }

  @Test
  public void beforeP3PlayingWithoutSoundNeedsAParent() {
    for (String year : new String[] {"P1", "P2"}) {
      GameDefinition game = game(year, 0);
      rig.host.openedSilently.clear();
      rig.page();
      screen.render(rig.content, game);

      rig.tap(text(R.string.play_without_sound));
      assertTrue(year, rig.host.openedSilently.isEmpty());
      passParentCheck();
      assertEquals(year, List.of(game), rig.host.openedSilently);
    }
  }

  @Test
  public void fromP3AChildPlaysWithoutSoundAtOnce() {
    GameDefinition game = game("P3", 0);
    screen.render(rig.content, game);

    rig.tap(text(R.string.play_without_sound));

    assertEquals(List.of(game), rig.host.openedSilently);
    assertTrue(ShadowDialog.getLatestDialog() == null);
  }

  @Test
  public void offersAReadyGameOfTheSameYearBeforeAnyOther() {
    GameDefinition wanted = game("P3", 0);
    GameDefinition otherYear = game("P1", 0);
    GameDefinition sameYear = game("P3", 1);
    audio.set(otherYear.id, State.READY);
    audio.set(sameYear.id, State.READY);

    screen.render(rig.content, wanted);

    assertTrue(rig.hasText(text(R.string.play_ready_game)));
    assertFalse(rig.hasText(otherYear.title));
    rig.tap(sameYear.title);
    assertEquals(List.of(sameYear), rig.host.opened);
  }

  @Test
  public void offersTheNearestYearWhenNoneOfTheSameIsReady() {
    GameDefinition wanted = game("P1", 0);
    GameDefinition near = game("P2", 0);
    GameDefinition far = game("P3", 0);
    audio.set(far.id, State.READY);
    audio.set(near.id, State.READY);

    screen.render(rig.content, wanted);

    assertFalse(rig.hasText(far.title));
    rig.tap(near.title);
    assertEquals(List.of(near), rig.host.opened);
  }

  @Test
  public void offersNoGameWhenNoneIsReady() {
    screen.render(rig.content, game("P1", 0));

    assertFalse(rig.hasText(text(R.string.play_ready_game)));
  }

  @Test
  public void progressMovesTheBarWithoutDrawingThePageAgain() {
    GameDefinition game = game("P1", 0);
    audio.set(game.id, new GameAudio.Status(State.DOWNLOADING, 10));
    screen.render(rig.content, game);
    ProgressBar bar = bar();

    audio.set(game.id, new GameAudio.Status(State.DOWNLOADING, 70));

    assertTrue(screen.refresh(game));
    assertSame(bar, bar());
    assertEquals(70, bar.getProgress());
  }

  @Test
  public void aNewStateAsksForThePageToBeDrawnAgain() {
    GameDefinition game = game("P1", 0);
    audio.set(game.id, State.DOWNLOADING);
    screen.render(rig.content, game);

    audio.set(game.id, State.OFFLINE);

    assertFalse(screen.refresh(game));
  }

  private String text(int id) {
    return rig.activity.getString(id);
  }

  /** The {@code index}th game of this school year. */
  private GameDefinition game(String year, int index) {
    return rig.game(year + " " + index);
  }

  /** The counting game under another ID, year and title: the test build bundles only two games. */
  private GameDefinition copy(String year, int index) throws Exception {
    JSONObject data;
    try (InputStream input = rig.activity.getAssets().open("games/compter-les-etoiles.json")) {
      data = new JSONObject(new String(input.readAllBytes(), StandardCharsets.UTF_8));
    }
    data.put("id", year.toLowerCase(Locale.ROOT) + "-" + index);
    data.put("year", year).put("title", year + " " + index);
    byte[] json = data.toString().getBytes(StandardCharsets.UTF_8);
    return GameDefinition.load(new ByteArrayInputStream(json), rig.activity);
  }

  private ProgressBar bar() {
    List<ProgressBar> bars = bars();
    assertEquals(1, bars.size());
    return bars.get(0);
  }

  private List<ProgressBar> bars() {
    List<ProgressBar> bars = new ArrayList<>();
    collectBars(rig.content, bars);
    return bars;
  }

  private static void collectBars(View view, List<ProgressBar> bars) {
    if (view instanceof ProgressBar bar) bars.add(bar);
    if (view instanceof ViewGroup group) {
      for (int i = 0; i < group.getChildCount(); i++) collectBars(group.getChildAt(i), bars);
    }
  }

  private void passParentCheck() {
    AlertDialog dialog = (AlertDialog) ShadowDialog.getLatestDialog();
    ScreenRig.idle();
    TextView message = dialog.findViewById(android.R.id.message);
    Matcher asked = Pattern.compile("(\\d+)\\D*?([+×])\\D*?(\\d+)").matcher(message.getText());
    assertTrue(asked.find());
    int left = Integer.parseInt(asked.group(1));
    int right = Integer.parseInt(asked.group(3));
    int answer = asked.group(2).equals("×") ? left * right : left + right;
    android.widget.EditText field = findField(dialog.getWindow().getDecorView());
    field.setText(String.valueOf(answer));
    dialog.getButton(AlertDialog.BUTTON_POSITIVE).performClick();
    ScreenRig.idle();
  }

  private static android.widget.EditText findField(View view) {
    if (view instanceof android.widget.EditText field) return field;
    if (view instanceof ViewGroup group) {
      for (int i = 0; i < group.getChildCount(); i++) {
        android.widget.EditText found = findField(group.getChildAt(i));
        if (found != null) return found;
      }
    }
    return null;
  }
}
