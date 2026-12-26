package be.hershalpandya.appforkids;

import android.app.Activity;
import java.util.Map;

/** The asset packs on this device. Google Play's is in src/play; a test has a small fake one. */
interface PackStore {
  enum Phase {
    /** Asked for, but nothing moves yet. */
    WAITING,
    DOWNLOADING,
    NEEDS_CONFIRMATION,
    READY,
    OFFLINE,
    NO_SPACE,
    FAILED,
    /** Stopped or removed. */
    ABSENT
  }

  interface Listener {
    /** {@code done} and {@code total} are bytes; the total is 0 while it is unknown. */
    void changed(String pack, Phase phase, long done, long total);
  }

  /**
   * The assets folder of every pack on the device. It can move, so it is asked for at each launch
   * and after each download, and never saved.
   */
  Map<String, String> folders();

  void fetch(String pack);

  void ask(Activity activity);

  /** Deletes a pack, or stops its download. */
  void remove(String pack);

  /** Null stops listening. */
  void listen(Listener listener);
}
