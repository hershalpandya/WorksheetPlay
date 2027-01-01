package be.hershalpandya.appforkids;

import android.content.Context;
import android.media.AudioAttributes;
import android.media.AudioManager;
import android.media.SoundPool;
import java.util.EnumMap;
import java.util.HashSet;
import java.util.Map;
import java.util.Set;
import java.util.function.BooleanSupplier;

/**
 * Plays short, soft tactile sound effects through {@link SoundPool} without requesting audio focus,
 * so they never interrupt, duck, or conflict with {@link ReadAloudPlayer}. Call on the main thread.
 */
final class FoleyPlayer {
  static final int MAX_STREAMS = 4;

  enum Sound {
    TAP(R.raw.foley_tap),
    CHIME(R.raw.foley_chime),
    PAGE(R.raw.foley_page),
    COMPLETE(R.raw.foley_complete);

    final int resId;

    Sound(int resId) {
      this.resId = resId;
    }
  }

  /** Receives load completion notifications from a {@link Backend}. */
  @FunctionalInterface
  interface LoadListener {
    void onLoaded(int sampleId, int status);
  }

  /** Minimal seam over {@link SoundPool} so unit tests can verify gating and lifecycle cleanly. */
  interface Backend {
    void setOnLoadCompleteListener(LoadListener listener);

    int load(Sound sound);

    void play(int sampleId);

    void pause();

    void resume();

    void release();
  }

  private final Backend backend;
  private final BooleanSupplier enabled;
  private final BooleanSupplier mediaAudible;
  private final Map<Sound, Integer> sampleIds = new EnumMap<>(Sound.class);
  private final Set<Integer> loadedIds = new HashSet<>();
  private boolean released;

  FoleyPlayer(Context context, BooleanSupplier enabled) {
    this(
        new SoundPoolBackend(context.getApplicationContext()),
        enabled,
        mediaAudibleSupplier(context.getApplicationContext()));
  }

  private static BooleanSupplier mediaAudibleSupplier(Context appContext) {
    AudioManager audioManager = (AudioManager) appContext.getSystemService(Context.AUDIO_SERVICE);
    return () -> isMediaAudible(audioManager);
  }

  FoleyPlayer(Backend backend, BooleanSupplier enabled, BooleanSupplier mediaAudible) {
    this.backend = backend;
    this.enabled = enabled;
    this.mediaAudible = mediaAudible;
    backend.setOnLoadCompleteListener(
        (sampleId, status) -> {
          if (!released && status == 0) {
            loadedIds.add(sampleId);
          }
        });
    for (Sound sound : Sound.values()) {
      sampleIds.put(sound, backend.load(sound));
    }
  }

  static boolean isMediaAudible(AudioManager audioManager) {
    return audioManager != null && audioManager.getStreamVolume(AudioManager.STREAM_MUSIC) > 0;
  }

  /**
   * Plays {@code sound} if it has finished loading, soft sounds are enabled, media volume is not
   * muted, and this player has not been released. Otherwise does nothing.
   */
  void play(Sound sound) {
    if (sound == null || released || !enabled.getAsBoolean() || !mediaAudible.getAsBoolean()) {
      return;
    }
    Integer sampleId = sampleIds.get(sound);
    if (sampleId == null || !loadedIds.contains(sampleId)) {
      return;
    }
    backend.play(sampleId);
  }

  /** Pauses any active foley streams when the activity goes to the background. */
  void pause() {
    if (!released) backend.pause();
  }

  /** Resumes paused foley streams when the activity returns to the foreground. */
  void resume() {
    if (!released) backend.resume();
  }

  /** Releases the underlying {@link SoundPool}; safe to call more than once. */
  void release() {
    if (released) return;
    released = true;
    loadedIds.clear();
    sampleIds.clear();
    backend.release();
  }

  private static final class SoundPoolBackend implements Backend {
    private final Context context;
    private final SoundPool soundPool;

    SoundPoolBackend(Context context) {
      this.context = context;
      AudioAttributes attributes =
          new AudioAttributes.Builder()
              .setUsage(AudioAttributes.USAGE_MEDIA)
              .setContentType(AudioAttributes.CONTENT_TYPE_SONIFICATION)
              .build();
      this.soundPool =
          new SoundPool.Builder().setAudioAttributes(attributes).setMaxStreams(MAX_STREAMS).build();
    }

    @Override
    public void setOnLoadCompleteListener(LoadListener listener) {
      soundPool.setOnLoadCompleteListener(
          (pool, sampleId, status) -> listener.onLoaded(sampleId, status));
    }

    @Override
    public int load(Sound sound) {
      return soundPool.load(context, sound.resId, 1);
    }

    @Override
    public void play(int sampleId) {
      soundPool.play(sampleId, 1f, 1f, 0, 0, 1f);
    }

    @Override
    public void pause() {
      soundPool.autoPause();
    }

    @Override
    public void resume() {
      soundPool.autoResume();
    }

    @Override
    public void release() {
      soundPool.release();
    }
  }
}
