package be.hershalpandya.appforkids;

import android.app.Activity;
import android.content.Context;
import android.content.res.AssetFileDescriptor;
import java.io.IOException;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

/** Downloaded sounds a test sets by hand. The recordings themselves are the app's own. */
final class FakeGameAudio implements GameAudio {
  private final InAppAudio recordings;
  private final Map<String, Status> statuses = new HashMap<>();

  /** What a game no test has set is doing. */
  Status other = Status.READY;

  boolean downloads = true;
  int downloadedGames;
  long downloadedBytes;
  int deletions;
  int asked;
  Runnable changed;

  /** Recordings that are not there although their game's sound is. */
  final Set<String> missing = new HashSet<>();

  /** What asking for a sound leads to at once: offline, for example. */
  State answer = State.DOWNLOADING;

  final List<String> prepared = new ArrayList<>();
  final List<String> playedGames = new ArrayList<>();

  FakeGameAudio(Context context) {
    recordings = new InAppAudio(context.getAssets());
  }

  /** Changes a game's status and tells whoever listens, as a download does. */
  void set(String gameId, Status status) {
    statuses.put(gameId, status);
    if (changed != null) changed.run();
  }

  void set(String gameId, State state) {
    set(gameId, Status.of(state));
  }

  @Override
  public boolean has(String clip) {
    if (missing.contains(clip)) return false;
    // As in the Google Play version: a game's title is in the app, the rest comes with its pack.
    for (String id : statuses.keySet()) {
      if (status(id).state() != State.READY
          && clip.startsWith(ClipKeys.game(id, ""))
          && !clip.equals(ClipKeys.title(id))) return false;
    }
    return recordings.has(clip);
  }

  @Override
  public AssetFileDescriptor open(String clip) throws IOException {
    return recordings.open(clip);
  }

  @Override
  public Status status(String gameId) {
    return statuses.getOrDefault(gameId, other);
  }

  @Override
  public void prepare(String gameId) {
    prepared.add(gameId);
    State state = status(gameId).state();
    if (state != State.READY && state != State.DOWNLOADING) {
      statuses.put(gameId, Status.of(State.DOWNLOADING));
      if (answer != State.DOWNLOADING) set(gameId, answer);
    }
  }

  @Override
  public void askToDownload(Activity activity) {
    asked++;
  }

  @Override
  public void played(String gameId) {
    playedGames.add(gameId);
  }

  @Override
  public boolean downloads() {
    return downloads;
  }

  @Override
  public int downloadedGames() {
    return downloadedGames;
  }

  @Override
  public long downloadedBytes() {
    return downloadedBytes;
  }

  @Override
  public void deleteDownloads() {
    deletions++;
    downloadedGames = 0;
    downloadedBytes = 0;
  }

  @Override
  public void listen(Runnable changed) {
    this.changed = changed;
  }
}
