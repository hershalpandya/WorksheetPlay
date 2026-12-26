package be.hershalpandya.appforkids;

import android.app.Activity;
import android.content.res.AssetFileDescriptor;
import android.content.res.AssetManager;
import java.io.IOException;
import java.util.HashMap;
import java.util.Map;

/** Every recording is inside the app, as in the APK on GitHub. */
final class InAppAudio implements GameAudio {
  private final AssetManager assets;

  /** The app's own files never change while it runs, so each is looked for once. */
  private final Map<String, Boolean> present = new HashMap<>();

  int probes;

  InAppAudio(AssetManager assets) {
    this.assets = assets;
  }

  @Override
  public boolean has(String clip) {
    Boolean known = present.get(clip);
    if (known == null) {
      known = probe(clip);
      present.put(clip, known);
    }
    return known;
  }

  private boolean probe(String clip) {
    probes++;
    try (AssetFileDescriptor audio = open(clip)) {
      return audio.getLength() > 0;
    } catch (IOException error) {
      return false;
    }
  }

  @Override
  public AssetFileDescriptor open(String clip) throws IOException {
    return assets.openFd(path(clip));
  }

  /** A recording's place under the app's assets, and under a pack's. */
  static String path(String clip) {
    return "audio/" + clip + ".mp3";
  }

  @Override
  public Status status(String gameId) {
    return Status.READY;
  }

  @Override
  public void prepare(String gameId) {}

  @Override
  public void askToDownload(Activity activity) {}

  @Override
  public void played(String gameId) {}

  @Override
  public boolean downloads() {
    return false;
  }

  @Override
  public int downloadedGames() {
    return 0;
  }

  @Override
  public long downloadedBytes() {
    return 0;
  }

  @Override
  public void deleteDownloads() {}

  @Override
  public void listen(Runnable changed) {}
}
