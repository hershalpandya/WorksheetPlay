package be.hershalpandya.appforkids;

import android.app.Activity;
import android.content.Context;
import android.content.SharedPreferences;
import android.content.res.AssetFileDescriptor;
import android.os.Handler;
import android.os.Looper;
import android.os.ParcelFileDescriptor;
import android.text.TextUtils;
import android.util.Log;
import java.io.File;
import java.io.IOException;
import java.io.InputStream;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashMap;
import java.util.Iterator;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import org.json.JSONException;
import org.json.JSONObject;

/**
 * The Google Play version's recordings: shared sounds, titles and the built-in games inside the
 * app, every other game in its own downloaded pack. Keeps the {@link #KEPT_GAMES} most recently
 * played games.
 */
final class PackAudio implements GameAudio {
  static final int KEPT_GAMES = 10;

  /** After this long without progress a child hears that the sound is not there. */
  static final long STALLED_MS = 20_000;

  private static final String TAG = "PackAudio";

  /** Game IDs, the last played first. No child, date or time is kept with them. */
  private static final String PLAYED = "playedGames";

  private static final class Pack {
    private final String name;
    private final long bytes;

    Pack(String name, long bytes) {
      this.name = name;
      this.bytes = bytes;
    }

    String name() {
      return name;
    }

    long bytes() {
      return bytes;
    }
  }

  private final InAppAudio inApp;
  private final PackStore store;
  private final SharedPreferences preferences;
  private final Map<String, Pack> packs;
  private final Map<String, Status> fetching = new HashMap<>();
  private final Map<String, Runnable> stalls = new HashMap<>();
  private final Handler handler = new Handler(Looper.getMainLooper());

  /** Pack name to assets folder, for the packs on the device. */
  private final Map<String, String> folders;

  private Runnable changed;

  private PackAudio(Context context, PackStore store, Map<String, Pack> packs) {
    this.inApp = new InAppAudio(context.getAssets());
    this.store = store;
    this.packs = packs;
    this.preferences = context.getSharedPreferences("sounds", Context.MODE_PRIVATE);
    this.folders = new HashMap<>(store.folders());
  }

  /** scripts/play_packs.py writes the list: every game whose sound is not inside the app. */
  static GameAudio open(Context context, PackStore store) {
    try (InputStream input = context.getAssets().open("audio/packs.json")) {
      return of(context, store, GameDefinition.readJson(input).getJSONObject("games"));
    } catch (IOException | JSONException error) {
      // The build checks the list, so this is a broken install. The titles still play.
      Log.e(TAG, "The list of packs is unreadable", error);
      return new PackAudio(context, store, Map.of());
    }
  }

  static PackAudio of(Context context, PackStore store, JSONObject games) throws JSONException {
    Map<String, Pack> packs = new HashMap<>();
    for (Iterator<String> ids = games.keys(); ids.hasNext(); ) {
      String id = ids.next();
      JSONObject pack = games.getJSONObject(id);
      packs.put(id, new Pack(pack.getString("pack"), pack.getLong("bytes")));
    }
    return new PackAudio(context, store, packs);
  }

  @Override
  public boolean has(String clip) {
    File file = downloadedFile(clip);
    return file == null ? inApp.has(clip) : file.length() > 0;
  }

  @Override
  public AssetFileDescriptor open(String clip) throws IOException {
    File file = downloadedFile(clip);
    if (file == null) return inApp.open(clip);
    ParcelFileDescriptor descriptor =
        ParcelFileDescriptor.open(file, ParcelFileDescriptor.MODE_READ_ONLY);
    return new AssetFileDescriptor(descriptor, 0, file.length());
  }

  /** A clip's file in its game's downloaded pack; null for one in the app or in no such pack. */
  private File downloadedFile(String clip) {
    if (inApp.has(clip)) return null;
    String owner = null;
    for (String id : packs.keySet()) {
      // One game's ID can start with another's: the longest match owns the clip.
      if (clip.startsWith(ClipKeys.game(id, "")) && (owner == null || id.length() > owner.length()))
        owner = id;
    }
    if (owner == null) return null;
    String folder = folders.get(packs.get(owner).name());
    return folder == null ? null : new File(folder, InAppAudio.path(clip));
  }

  @Override
  public Status status(String gameId) {
    Pack pack = packs.get(gameId);
    if (pack == null || folders.containsKey(pack.name())) return Status.READY;
    Status status = fetching.get(gameId);
    return status == null ? Status.of(State.ABSENT) : status;
  }

  @Override
  public void prepare(String gameId) {
    State state = status(gameId).state();
    if (state == State.READY || state == State.DOWNLOADING) return;
    fetching.put(gameId, Status.of(State.DOWNLOADING));
    waitForProgress(gameId);
    store.fetch(packs.get(gameId).name());
  }

  @Override
  public void askToDownload(Activity activity) {
    store.ask(activity);
  }

  private void packChanged(String name, PackStore.Phase phase, long done, long total) {
    String gameId = null;
    for (Map.Entry<String, Pack> entry : packs.entrySet()) {
      if (entry.getValue().name().equals(name)) gameId = entry.getKey();
    }
    if (gameId == null) return;
    Status before = status(gameId);
    if (phase == PackStore.Phase.WAITING) {
      // Not progress: the time to give up keeps running, and a stopped connection stays stopped.
      if (before.state() == State.NEEDS_CONFIRMATION || before.state() == State.ABSENT) {
        fetching.put(gameId, Status.of(State.DOWNLOADING));
        waitForProgress(gameId);
      }
    } else if (phase == PackStore.Phase.DOWNLOADING) {
      int percent = total <= 0 ? 0 : (int) Math.min(100, done * 100 / total);
      // All there, and Google's library is unpacking it.
      if (percent == 100 && before.percent() == 100) waitForProgress(gameId);
      // Not further than before: a stopped download stays stopped.
      if ((before.state() == State.DOWNLOADING || before.state() == State.OFFLINE)
          && percent <= before.percent()) return;
      fetching.put(gameId, new Status(State.DOWNLOADING, percent));
      waitForProgress(gameId);
    } else {
      stopWaiting(gameId);
      // Only this pack's folder: one being deleted can still be listed.
      String folder = phase == PackStore.Phase.READY ? store.folders().get(name) : null;
      if (folder != null) folders.put(name, folder);
      else if (phase == PackStore.Phase.READY) phase = PackStore.Phase.FAILED;
      if (phase == PackStore.Phase.READY || phase == PackStore.Phase.ABSENT) {
        fetching.remove(gameId);
      } else {
        fetching.put(gameId, Status.of(state(phase)));
      }
      // The sound of a game the child opened, perhaps to play without it, counts at once.
      List<String> order = playedGames();
      if (phase == PackStore.Phase.READY && order.contains(gameId)) keepRecent(order, gameId);
    }
    if (changed != null && !status(gameId).equals(before)) changed.run();
  }

  private static State state(PackStore.Phase phase) {
    return switch (phase) {
      case WAITING, DOWNLOADING -> State.DOWNLOADING;
      case NEEDS_CONFIRMATION -> State.NEEDS_CONFIRMATION;
      case READY -> State.READY;
      case OFFLINE -> State.OFFLINE;
      case NO_SPACE -> State.NO_SPACE;
      case FAILED -> State.FAILED;
      case ABSENT -> State.ABSENT;
    };
  }

  private void waitForProgress(String gameId) {
    stopWaiting(gameId);
    Runnable stalled =
        () -> {
          fetching.put(gameId, new Status(State.OFFLINE, status(gameId).percent()));
          if (changed != null) changed.run();
        };
    stalls.put(gameId, stalled);
    handler.postDelayed(stalled, STALLED_MS);
  }

  private void stopWaiting(String gameId) {
    Runnable stalled = stalls.remove(gameId);
    if (stalled != null) handler.removeCallbacks(stalled);
  }

  @Override
  public void played(String gameId) {
    List<String> order = playedGames();
    order.remove(gameId);
    order.add(0, gameId);
    preferences.edit().putString(PLAYED, TextUtils.join(",", order)).apply();
    keepRecent(order, gameId);
  }

  /**
   * Removes downloads beyond {@link #KEPT_GAMES}: those nobody opened first, then the least
   * recently played. The game opened last and {@code current}, which the child has just opened or
   * whose sound has just arrived, count among the kept and always stay.
   */
  private void keepRecent(List<String> order, String current) {
    Set<String> stay = new LinkedHashSet<>(List.of(order.get(0), current));
    int kept = 0;
    for (String id : stay) if (downloaded(id)) kept++;
    for (String id : order) {
      if (!stay.contains(id) && downloaded(id) && ++kept > KEPT_GAMES) remove(id);
    }
    for (String id : new ArrayList<>(packs.keySet())) {
      if (!order.contains(id) && downloaded(id) && ++kept > KEPT_GAMES) remove(id);
    }
  }

  private List<String> playedGames() {
    String saved = preferences.getString(PLAYED, "");
    return new ArrayList<>(saved.isEmpty() ? List.of() : Arrays.asList(saved.split(",")));
  }

  private boolean downloaded(String gameId) {
    Pack pack = packs.get(gameId);
    return pack != null && folders.containsKey(pack.name());
  }

  private void remove(String gameId) {
    String name = packs.get(gameId).name();
    folders.remove(name);
    store.remove(name);
  }

  @Override
  public boolean downloads() {
    return true;
  }

  @Override
  public int downloadedGames() {
    int games = 0;
    for (String id : packs.keySet()) if (downloaded(id)) games++;
    return games;
  }

  @Override
  public long downloadedBytes() {
    long bytes = 0;
    for (Map.Entry<String, Pack> entry : packs.entrySet()) {
      if (downloaded(entry.getKey())) bytes += entry.getValue().bytes();
    }
    return bytes;
  }

  @Override
  public void deleteDownloads() {
    fetching.clear();
    for (String id : packs.keySet()) {
      stopWaiting(id);
      // Every pack: a download that started before a rotation is not in the lists here.
      remove(id);
    }
  }

  @Override
  public void listen(Runnable changed) {
    this.changed = changed;
    store.listen(changed == null ? null : this::packChanged);
    if (changed == null) for (String id : new ArrayList<>(stalls.keySet())) stopWaiting(id);
  }
}
