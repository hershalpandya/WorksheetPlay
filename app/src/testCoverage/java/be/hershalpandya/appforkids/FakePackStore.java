package be.hershalpandya.appforkids;

import android.app.Activity;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

/**
 * Asset packs a test moves along by hand. A removed pack stays listed, as one Google Play is still
 * deleting does, until the test takes it out of {@link #folders}.
 */
final class FakePackStore implements PackStore {
  final Map<String, String> folders = new HashMap<>();
  final List<String> fetched = new ArrayList<>();
  final List<String> removed = new ArrayList<>();
  Listener listener;

  @Override
  public Map<String, String> folders() {
    return new HashMap<>(folders);
  }

  @Override
  public void fetch(String pack) {
    fetched.add(pack);
  }

  @Override
  public void ask(Activity activity) {}

  @Override
  public void remove(String pack) {
    removed.add(pack);
  }

  @Override
  public void listen(Listener listener) {
    this.listener = listener;
  }

  void report(String pack, Phase phase) {
    report(pack, phase, 0, 0);
  }

  void report(String pack, Phase phase, long done, long total) {
    if (listener != null) listener.changed(pack, phase, done, total);
  }

  /** The pack arrives on the device, in {@code folder}. */
  void arrive(String pack, String folder) {
    folders.put(pack, folder);
    report(pack, Phase.READY);
  }
}
