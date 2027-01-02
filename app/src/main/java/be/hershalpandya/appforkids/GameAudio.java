package be.hershalpandya.appforkids;

import android.app.Activity;
import android.content.res.AssetFileDescriptor;
import java.io.IOException;
import java.util.Objects;

/**
 * Where the recordings are: all inside the app ({@link InAppAudio}), or partly in the games'
 * downloaded asset packs ({@link PackAudio}, docs/adr/0016). The screens ask about a game and never
 * about a pack. Call on the main thread.
 */
interface GameAudio {
  /** What a game's sound is doing. */
  enum State {
    /** Every recording is on the device. */
    READY,
    /** Not on the device, and nothing is fetching it. */
    ABSENT,
    DOWNLOADING,
    /** Google Play asks before it uses mobile data: see {@link #askToDownload}. */
    NEEDS_CONFIRMATION,
    /** No connection, or one that stopped moving. The download goes on if it comes back. */
    OFFLINE,
    NO_SPACE,
    FAILED
  }

  /** {@code percent} is how far a download got. */
  static final class Status {
    static final Status READY = new Status(State.READY, 100);

    private final State state;
    private final int percent;

    Status(State state, int percent) {
      this.state = state;
      this.percent = percent;
    }

    State state() {
      return state;
    }

    int percent() {
      return percent;
    }

    @Override
    public boolean equals(Object other) {
      return other instanceof Status that
          && Objects.equals(state, that.state)
          && percent == that.percent;
    }

    @Override
    public int hashCode() {
      return Objects.hash(state, percent);
    }

    static Status of(State state) {
      return new Status(state, 0);
    }
  }

  /** Whether a recording is on the device now. A download or a deletion changes the answer. */
  boolean has(String clip);

  /** Opens a recording; throws when it is not on the device. */
  AssetFileDescriptor open(String clip) throws IOException;

  Status status(String gameId);

  /** Starts, or retries, fetching a game's sound. Does nothing when it is ready. */
  void prepare(String gameId);

  /** Shows Google Play's own question about using mobile data. */
  void askToDownload(Activity activity);

  /** The child opened this game: keeps its sound, and lets go of the least recently played. */
  void played(String gameId);

  /** False when every recording is in the app, so there is nothing to download or delete. */
  boolean downloads();

  /** How many games have downloaded sounds on the device. */
  int downloadedGames();

  long downloadedBytes();

  void deleteDownloads();

  /** Runs {@code changed} after a game's status changes; null stops that. */
  void listen(Runnable changed);
}
