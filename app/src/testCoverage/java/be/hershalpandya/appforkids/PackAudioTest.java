package be.hershalpandya.appforkids;

import static org.junit.Assert.assertArrayEquals;
import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertNull;
import static org.junit.Assert.assertTrue;
import static org.robolectric.Shadows.shadowOf;

import android.content.Context;
import android.content.res.AssetFileDescriptor;
import android.os.Looper;
import be.hershalpandya.appforkids.GameAudio.State;
import be.hershalpandya.appforkids.PackStore.Phase;
import java.io.File;
import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.time.Duration;
import java.util.List;
import org.json.JSONException;
import org.json.JSONObject;
import org.junit.Before;
import org.junit.Rule;
import org.junit.Test;
import org.junit.rules.TemporaryFolder;
import org.junit.runner.RunWith;
import org.robolectric.RobolectricTestRunner;
import org.robolectric.RuntimeEnvironment;
import org.robolectric.annotation.Config;

/** The Google Play version's recordings, over a fake pack store. */
@RunWith(RobolectricTestRunner.class)
@Config(sdk = 35)
public final class PackAudioTest {
  /** A real game, so that the app holds its title. */
  private static final String REAL = "compter-les-etoiles";

  @Rule public final TemporaryFolder temporary = new TemporaryFolder();

  private final FakePackStore store = new FakePackStore();
  private Context context;
  private JSONObject games;
  private PackAudio audio;
  private int changes;

  @Before
  public void openAudio() throws Exception {
    context = RuntimeEnvironment.getApplication();
    games = new JSONObject();
    for (String id : List.of("a", "a-b", REAL)) addGame(id);
    for (int number = 1; number <= 12; number++) addGame(numbered(number));
    audio = newAudio();
  }

  private void addGame(String id) throws JSONException {
    games.put(id, new JSONObject().put("pack", pack(id)).put("bytes", 100));
  }

  private static String pack(String id) {
    return "game_" + id.replace('-', '_');
  }

  private static String numbered(int number) {
    return "g" + number;
  }

  private PackAudio newAudio() throws JSONException {
    PackAudio opened = PackAudio.of(context, store, games);
    opened.listen(() -> changes++);
    return opened;
  }

  /** A pack's folder on disk, holding these clips; each clip's bytes are its own key. */
  private String folderWith(String... clips) throws IOException {
    File folder = temporary.newFolder();
    for (String clip : clips) {
      File file = new File(folder, "audio/" + clip + ".mp3");
      file.getParentFile().mkdirs();
      Files.write(file.toPath(), clip.getBytes(StandardCharsets.UTF_8));
    }
    return folder.getPath();
  }

  private byte[] read(String clip) throws IOException {
    try (AssetFileDescriptor recording = audio.open(clip);
        InputStream input = recording.createInputStream()) {
      return input.readAllBytes();
    }
  }

  private static void idleFor(long millis) {
    shadowOf(Looper.getMainLooper()).idleFor(Duration.ofMillis(millis));
  }

  private State state(String id) {
    return audio.status(id).state();
  }

  private void download(String id) throws IOException {
    store.arrive(pack(id), folderWith());
  }

  private void downloadAndPlay(String id) throws IOException {
    download(id);
    audio.played(id);
  }

  @Test
  public void aSharedClipComesFromTheAppAndAGamesClipFromItsPack() throws Exception {
    assertTrue(audio.has("next"));
    assertTrue(read("next").length > 0);
    assertFalse(audio.has("game-a-retry-1"));

    store.arrive("game_a", folderWith("game-a-retry-1"));

    assertArrayEquals("game-a-retry-1".getBytes(StandardCharsets.UTF_8), read("game-a-retry-1"));
  }

  @Test
  public void aClipThatWasMissingIsFoundAfterTheDownload() throws Exception {
    assertFalse(audio.has("game-a-retry-1"));
    assertFalse(audio.has("game-a-retry-1"));

    store.arrive("game_a", folderWith("game-a-retry-1"));

    assertTrue(audio.has("game-a-retry-1"));
  }

  @Test
  public void aClipThePackDoesNotHoldIsNotThere() throws Exception {
    store.arrive("game_a", folderWith("game-a-retry-1"));

    assertFalse(audio.has("game-a-retry-2"));
  }

  @Test
  public void aPackGamesTitleComesFromTheApp() throws Exception {
    String title = ClipKeys.title(REAL);
    assertTrue(audio.has(title));
    byte[] inApp = read(title);

    store.arrive(pack(REAL), folderWith(title));

    assertArrayEquals(inApp, read(title));
  }

  @Test
  public void aClipBelongsToTheGameWithTheLongestMatchingId() throws Exception {
    store.arrive("game_a", folderWith("game-a-b-retry-1"));
    assertFalse(audio.has("game-a-b-retry-1"));

    store.arrive("game_a_b", folderWith("game-a-b-retry-1"));

    assertTrue(audio.has("game-a-b-retry-1"));
  }

  @Test
  public void aGameWithoutAPackIsAlwaysReady() {
    assertEquals(GameAudio.Status.READY, audio.status("built-in"));

    audio.prepare("built-in");

    assertTrue(store.fetched.isEmpty());
  }

  @Test
  public void withoutAListOfPacksEveryGameIsReady() {
    // Only the Google Play build has audio/packs.json.
    GameAudio unlisted = PackAudio.open(context, store);

    assertEquals(State.READY, unlisted.status("a").state());
    assertTrue(unlisted.has("next"));
  }

  @Test
  public void aDownloadGoesFromAbsentThroughItsPercentToReady() throws Exception {
    assertEquals(State.ABSENT, state("a"));

    audio.prepare("a");
    assertEquals(new GameAudio.Status(State.DOWNLOADING, 0), audio.status("a"));
    assertEquals(List.of("game_a"), store.fetched);

    store.report("game_a", Phase.DOWNLOADING, 25, 100);
    assertEquals(new GameAudio.Status(State.DOWNLOADING, 25), audio.status("a"));
    store.report("game_a", Phase.DOWNLOADING, 10, 100);
    assertEquals(25, audio.status("a").percent());

    download("a");
    assertEquals(GameAudio.Status.READY, audio.status("a"));
    assertEquals(2, changes);
  }

  @Test
  public void askingAgainWhileDownloadingOrReadyFetchesNothing() throws Exception {
    audio.prepare("a");
    audio.prepare("a");
    download("a");
    audio.prepare("a");

    assertEquals(List.of("game_a"), store.fetched);
  }

  @Test
  public void eachRefusalHasItsOwnState() {
    Phase[] phases = {Phase.NEEDS_CONFIRMATION, Phase.OFFLINE, Phase.NO_SPACE, Phase.FAILED};
    for (Phase phase : phases) {
      audio.prepare("a");
      store.report("game_a", phase);
      assertEquals(phase.name(), state("a").name());
      // A refusal ends the wait: it does not turn into « offline » later.
      idleFor(PackAudio.STALLED_MS);
      assertEquals(phase.name(), state("a").name());
    }
  }

  @Test
  public void aStoppedDownloadIsAbsent() {
    audio.prepare("a");

    store.report("game_a", Phase.ABSENT);

    assertEquals(State.ABSENT, state("a"));
  }

  @Test
  public void afterTheMobileDataQuestionTheDownloadGoesOn() {
    audio.prepare("a");
    store.report("game_a", Phase.NEEDS_CONFIRMATION);

    store.report("game_a", Phase.WAITING);

    assertEquals(State.DOWNLOADING, state("a"));
  }

  @Test
  public void aDownloadThatStopsMovingIsOffline() {
    audio.prepare("a");
    idleFor(PackAudio.STALLED_MS - 1);
    assertEquals(State.DOWNLOADING, state("a"));
    changes = 0;

    idleFor(1);

    assertEquals(State.OFFLINE, state("a"));
    assertEquals(1, changes);
  }

  @Test
  public void progressGivesADownloadMoreTimeButWaitingDoesNot() {
    audio.prepare("a");
    idleFor(PackAudio.STALLED_MS - 1);
    store.report("game_a", Phase.DOWNLOADING, 10, 100);
    idleFor(PackAudio.STALLED_MS - 1);
    assertEquals(State.DOWNLOADING, state("a"));

    store.report("game_a", Phase.WAITING);
    idleFor(1);

    assertEquals(State.OFFLINE, state("a"));
  }

  @Test
  public void aStalledDownloadThatMovesAgainGoesOnToReady() throws Exception {
    audio.prepare("a");
    idleFor(PackAudio.STALLED_MS);
    // An answer without any bytes is no progress.
    store.report("game_a", Phase.DOWNLOADING, 0, 100);
    assertEquals(State.OFFLINE, state("a"));

    store.report("game_a", Phase.DOWNLOADING, 50, 100);
    assertEquals(new GameAudio.Status(State.DOWNLOADING, 50), audio.status("a"));
    download("a");

    assertEquals(State.READY, state("a"));
  }

  @Test
  public void aStalledDownloadThatRepeatsItselfStaysOffline() {
    audio.prepare("a");
    store.report("game_a", Phase.DOWNLOADING, 40, 100);
    idleFor(PackAudio.STALLED_MS);

    store.report("game_a", Phase.DOWNLOADING, 40, 100);

    assertEquals(State.OFFLINE, state("a"));
  }

  @Test
  public void unpackingAWholeDownloadIsNotAStall() {
    audio.prepare("a");
    store.report("game_a", Phase.DOWNLOADING, 100, 100);
    for (int report = 0; report < 3; report++) {
      idleFor(PackAudio.STALLED_MS - 1);
      store.report("game_a", Phase.DOWNLOADING, 100, 100);
    }

    assertEquals(State.DOWNLOADING, state("a"));
  }

  @Test
  public void readyWithoutAFolderIsAFailureAndARetryFetchesAgain() {
    audio.prepare("a");
    store.report("game_a", Phase.READY);
    assertEquals(State.FAILED, state("a"));

    audio.prepare("a");

    assertEquals(State.DOWNLOADING, state("a"));
    assertEquals(List.of("game_a", "game_a"), store.fetched);
  }

  @Test
  public void keepsTheTenMostRecentlyPlayedGames() throws Exception {
    for (int number = 1; number <= 10; number++) downloadAndPlay(numbered(number));
    assertTrue(store.removed.isEmpty());

    downloadAndPlay(numbered(11));
    assertEquals(List.of("game_g1"), store.removed);

    audio.played(numbered(2));
    downloadAndPlay(numbered(12));
    assertEquals(List.of("game_g1", "game_g3"), store.removed);
  }

  @Test
  public void builtInGamesNeitherCountNorGoAway() throws Exception {
    for (int number = 1; number <= 10; number++) downloadAndPlay(numbered(number));

    for (int number = 0; number < 12; number++) audio.played("built-in-" + number);

    assertTrue(store.removed.isEmpty());
  }

  @Test
  public void theOrderOfPlayOutlivesTheApp() throws Exception {
    for (int number = 1; number <= 10; number++) downloadAndPlay(numbered(number));
    audio.played(numbered(1));
    audio = newAudio();

    downloadAndPlay(numbered(11));

    assertEquals(List.of("game_g2"), store.removed);
  }

  @Test
  public void aDownloadNobodyPlayedGoesFirst() throws Exception {
    for (int number = 1; number <= 10; number++) downloadAndPlay(numbered(number));
    download(numbered(11));

    audio.played(numbered(10));

    assertEquals(List.of("game_g11"), store.removed);
  }

  @Test
  public void anOpenedGamesSoundThatArrivesLetsTheOldestGo() throws Exception {
    for (int number = 1; number <= 10; number++) downloadAndPlay(numbered(number));
    audio.played(numbered(11)); // Opened without its sound.

    download(numbered(11));

    assertEquals(List.of("game_g1"), store.removed);
    assertEquals(10, audio.downloadedGames());
  }

  @Test
  public void theOpenGameStaysWhenAnotherGamesSoundArrives() throws Exception {
    for (int number = 1; number <= 9; number++) downloadAndPlay(numbered(number));
    audio.played(numbered(11));
    downloadAndPlay(numbered(12)); // The open game.

    download(numbered(11));

    assertEquals(List.of("game_g1"), store.removed);
    assertEquals(State.READY, state(numbered(12)));
    assertEquals(State.READY, state(numbered(11)));
    assertEquals(10, audio.downloadedGames());
  }

  @Test
  public void anAwaitedGamePlayedLongAgoStaysWhenItsSoundArrives() throws Exception {
    audio.played(numbered(1)); // Long ago; its sound is gone since.
    for (int number = 2; number <= 11; number++) downloadAndPlay(numbered(number));

    download(numbered(1));

    assertEquals(List.of("game_g2"), store.removed);
    assertEquals(State.READY, state(numbered(1)));
    assertEquals(10, audio.downloadedGames());
  }

  @Test
  public void onArrivalADownloadNobodyPlayedGoesFirst() throws Exception {
    for (int number = 1; number <= 9; number++) downloadAndPlay(numbered(number));
    audio.played(numbered(12));
    download(numbered(11));

    download(numbered(12));

    assertEquals(List.of("game_g11"), store.removed);
  }

  @Test
  public void onArrivalBuiltInGamesDoNotCount() throws Exception {
    for (int number = 1; number <= 9; number++) downloadAndPlay(numbered(number));
    audio.played("built-in");
    audio.played(numbered(10));
    audio.played("built-in-too");

    download(numbered(10));

    assertTrue(store.removed.isEmpty());
    assertEquals(10, audio.downloadedGames());
  }

  @Test
  public void aSoundNobodyOpenedChangesNothingWhenItArrives() throws Exception {
    for (int number = 1; number <= 10; number++) downloadAndPlay(numbered(number));

    download(numbered(11));

    assertTrue(store.removed.isEmpty());
  }

  @Test
  public void aPackBeingDeletedDoesNotLookDownloaded() throws Exception {
    store.arrive("game_g1", folderWith("game-g1-retry-1"));
    audio.played(numbered(1));
    for (int number = 2; number <= 11; number++) downloadAndPlay(numbered(number));
    assertTrue(store.folders.containsKey("game_g1"));

    // Another pack's arrival must not bring the removed one back.
    download(numbered(12));

    assertEquals(State.ABSENT, state("g1"));
    assertFalse(audio.has("game-g1-retry-1"));
  }

  @Test
  public void countsTheDownloadedGamesAndTheirBytes() throws Exception {
    assertEquals(0, audio.downloadedGames());
    assertEquals(0, audio.downloadedBytes());

    download("a");
    download("a-b");
    audio.prepare(numbered(1));

    assertEquals(2, audio.downloadedGames());
    assertEquals(200, audio.downloadedBytes());
    assertTrue(audio.downloads());
  }

  @Test
  public void deletingRemovesEveryDownloadAndStopsThoseOnTheWay() throws Exception {
    download("a");
    audio.prepare("a-b");
    changes = 0;

    audio.deleteDownloads();
    idleFor(PackAudio.STALLED_MS);

    // Every pack, since a download may have started before this instance.
    assertEquals(15, store.removed.size());
    assertTrue(store.removed.containsAll(List.of("game_a", "game_a_b")));
    assertEquals(State.ABSENT, state("a"));
    assertEquals(State.ABSENT, state("a-b"));
    assertEquals(0, audio.downloadedGames());
    assertEquals(0, changes);
  }

  @Test
  public void aNewInstanceAsksWhereThePacksAreNow() throws Exception {
    store.arrive("game_a", folderWith("game-a-retry-1"));
    store.folders.put("game_a", folderWith("game-a-retry-2"));

    audio = newAudio();

    assertTrue(audio.has("game-a-retry-2"));
    assertFalse(audio.has("game-a-retry-1"));
  }

  @Test
  public void afterListeningStopsNothingCallsBack() {
    audio.prepare("a");
    changes = 0;

    audio.listen(null);
    idleFor(PackAudio.STALLED_MS);

    assertNull(store.listener);
    assertEquals(0, changes);
  }
}
