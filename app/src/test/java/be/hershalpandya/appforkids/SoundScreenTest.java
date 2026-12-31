package be.hershalpandya.appforkids;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertSame;
import static org.junit.Assert.assertTrue;

import android.view.View;
import android.view.ViewGroup;
import android.widget.Button;
import android.widget.ProgressBar;
import be.hershalpandya.appforkids.GameAudio.State;
import java.io.ByteArrayInputStream;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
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
    rig = new ScreenRig();
    audio = new FakeGameAudio(rig.activity);
    audio.other = GameAudio.Status.of(State.ABSENT);
    rig.host.audio = audio;
    rig.host.games =
        List.of(copy("P1", 0), copy("P1", 1), copy("P2", 0), copy("P3", 0), copy("P3", 1));
    screen = new SoundScreen(rig.activity, rig.host, rig.views);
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
    assertPrimary(text(R.string.play_without_sound));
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
      assertPrimary(text(R.string.play_without_sound));
      assertSecondary(text(R.string.retry_sound));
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
    assertPrimary(text(R.string.play_without_sound));
    assertSecondary(text(R.string.download_sound));
    assertFalse(rig.hasText(text(R.string.retry_sound)));
    rig.tap(text(R.string.download_sound));
    assertEquals(1, audio.asked);
    assertTrue(rig.host.fetched.isEmpty());
  }

  @Test
  public void everyYearPlaysWithoutSoundAtOnce() {
    for (String year : new String[] {"P1", "P2", "P3"}) {
      GameDefinition game = game(year, 0);
      rig.host.openedSilently.clear();
      rig.page();
      screen.render(rig.content, game);

      rig.tap(text(R.string.play_without_sound));

      assertEquals(year, List.of(game), rig.host.openedSilently);
      assertTrue(year, ShadowDialog.getLatestDialog() == null);
    }
  }

  @Test
  public void offersNoOtherGameEvenWhenOthersAreReady() {
    GameDefinition wanted = game("P3", 0);
    GameDefinition otherYear = game("P1", 0);
    GameDefinition sameYear = game("P3", 1);
    audio.set(wanted.id, State.OFFLINE);
    audio.set(otherYear.id, State.READY);
    audio.set(sameYear.id, State.READY);

    screen.render(rig.content, wanted);

    assertFalse(rig.hasText(otherYear.title));
    assertFalse(rig.hasText(sameYear.title));
    assertPrimary(text(R.string.play_without_sound));
    assertTrue(rig.host.opened.isEmpty());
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
    String id = year.toLowerCase(Locale.ROOT) + "-" + index;
    JSONObject data;
    try (InputStream input = rig.activity.getAssets().open("games/compter-les-etoiles.json")) {
      String raw = new String(input.readAllBytes(), StandardCharsets.UTF_8);
      data = new JSONObject(raw.replace("game-compter-les-etoiles-", "game-" + id + "-"));
    }
    data.put("id", id);
    data.put("year", year).put("title", year + " " + index);
    byte[] json = data.toString().getBytes(StandardCharsets.UTF_8);
    return GameDefinition.load(new ByteArrayInputStream(json), rig.activity);
  }

  private void assertPrimary(String label) {
    assertEquals(label, Look.COLORS.onPrimary(), button(label).getCurrentTextColor());
  }

  private void assertSecondary(String label) {
    assertEquals(label, Look.COLORS.ink(), button(label).getCurrentTextColor());
  }

  private Button button(String label) {
    Button found = findButton(rig.content, label);
    assertTrue("Missing button: " + label, found != null);
    return found;
  }

  private static Button findButton(View view, String label) {
    if (view instanceof Button button && label.contentEquals(button.getText())) return button;
    if (view instanceof ViewGroup group) {
      for (int i = 0; i < group.getChildCount(); i++) {
        Button found = findButton(group.getChildAt(i), label);
        if (found != null) return found;
      }
    }
    return null;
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
}
