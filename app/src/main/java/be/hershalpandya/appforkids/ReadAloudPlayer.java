package be.hershalpandya.appforkids;

import android.content.Context;
import android.content.res.AssetFileDescriptor;
import android.content.res.AssetManager;
import android.media.AudioAttributes;
import android.media.AudioFocusRequest;
import android.media.AudioManager;
import android.media.MediaPlayer;
import android.os.Build;
import android.os.Handler;
import android.os.Looper;
import android.util.Log;
import androidx.annotation.RequiresApi;
import java.io.IOException;
import java.io.InputStream;
import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;
import java.util.Objects;
import org.json.JSONException;
import org.json.JSONObject;

/**
 * Plays a screen's approved read-aloud clips in order through one {@link MediaPlayer} at a time,
 * and says which step is playing so the screen can mark it. Call on the activity's main thread.
 */
final class ReadAloudPlayer {
  private static final String TAG = "ReadAloud";
  private static final AudioAttributes SPEECH_ATTRIBUTES =
      new AudioAttributes.Builder()
          .setUsage(AudioAttributes.USAGE_MEDIA)
          .setContentType(AudioAttributes.CONTENT_TYPE_SPEECH)
          .build();

  static final class Clip {
    private final String key;
    private final String text;

    Clip(String key, String text) {
      this.key = key;
      this.text = text;
    }

    String key() {
      return key;
    }

    String text() {
      return text;
    }

    @Override
    public boolean equals(Object other) {
      return other instanceof Clip that
          && Objects.equals(key, that.key)
          && Objects.equals(text, that.text);
    }

    @Override
    public int hashCode() {
      return Objects.hash(key, text);
    }
  }

  /** Told which step of the sequence is playing, so the screen can mark its view. */
  interface Listener {
    /** The clip at this index of the sequence passed to {@link #play} has started. */
    void naming(int step);

    /** Playback ended, was stopped or was replaced. Called once per {@link #play}. */
    void stopped();
  }

  private final GameAudio audio;
  private final AudioManager audioManager;
  private final JSONObject clips;
  private final AudioManager.OnAudioFocusChangeListener focusListener =
      focusChange -> {
        if (focusChange == AudioManager.AUDIOFOCUS_LOSS
            || focusChange == AudioManager.AUDIOFOCUS_LOSS_TRANSIENT) {
          stop();
        }
      };
  private MediaPlayer playing;
  private Listener listener;
  private Object focusRequest;
  private boolean hasAudioFocus;

  ReadAloudPlayer(Context context, GameAudio audio) {
    this.audio = audio;
    this.audioManager = (AudioManager) context.getSystemService(Context.AUDIO_SERVICE);
    this.clips = loadClips(context.getAssets());
  }

  private static JSONObject loadClips(AssetManager assets) {
    try (InputStream input = assets.open("audio/manifest.json")) {
      return GameDefinition.readJson(input).getJSONObject("clips");
    } catch (IOException | JSONException error) {
      Log.w(TAG, "Read-aloud manifest unavailable", error);
      return new JSONObject();
    }
  }

  /** The clip for {@code key} with its approved words, for readings built from parts. */
  Clip approved(String key) {
    JSONObject entry = clips.optJSONObject(key);
    return new Clip(key, entry == null ? "" : entry.optString("text", ""));
  }

  /** Whether someone approved this clip for exactly this text. It may not be on the device. */
  boolean isApproved(Clip clip) {
    JSONObject entry = clips.optJSONObject(clip.key());
    return entry != null && clip.text().equals(entry.optString("text", null));
  }

  private boolean available(Clip clip) {
    return isApproved(clip) && audio.has(clip.key());
  }

  /**
   * Whether at least one step can be played now: its clip is approved and on the device. The play
   * loop's own texts are all listed under {@code required} in the manifest, so the build fails if
   * one is missing; a skipped step is a game's text that has no clip yet, or a recording that is
   * not on the device.
   */
  boolean canPlay(List<Clip> sequence) {
    for (Clip clip : sequence) {
      if (available(clip)) return true;
    }
    return false;
  }

  /**
   * Whether the game's text has an approved clip, on the device or not, so that a screen is laid
   * out the same before and after the game's sound arrives.
   */
  boolean hasApprovedClip(GamePresentation presentation, String text) {
    return presentation.clip() != null && isApproved(new Clip(presentation.clip(), text));
  }

  /** Plays one automatic clip without marking a view. */
  void play(Clip clip) {
    play(List.of(clip), null);
  }

  /**
   * Replaces any current playback with this sequence, skipping steps without an approved clip on
   * the device. The listener hears the index of each step in {@code sequence} as it starts.
   */
  void play(List<Clip> sequence, Listener listener) {
    stop();
    List<Integer> steps = new ArrayList<>();
    for (int i = 0; i < sequence.size(); i++) {
      if (available(sequence.get(i))) steps.add(i);
    }
    if (steps.isEmpty()) return;
    if (!requestAudioFocus()) return;
    this.listener = listener;
    playNext(sequence, steps.iterator());
  }

  void stop() {
    abandonAudioFocus();
    if (playing != null) {
      MediaPlayer previous = playing;
      playing = null;
      previous.release();
    }
    Listener previous = listener;
    listener = null;
    if (previous != null) previous.stopped();
  }

  private boolean requestAudioFocus() {
    if (audioManager == null) return true;
    int result;
    if (Build.VERSION.SDK_INT >= 26) {
      focusRequest = AudioFocus26.buildRequest(focusListener);
      result = AudioFocus26.request(audioManager, focusRequest);
    } else {
      result = requestLegacyAudioFocus();
    }
    hasAudioFocus = result == AudioManager.AUDIOFOCUS_REQUEST_GRANTED;
    if (!hasAudioFocus) focusRequest = null;
    return hasAudioFocus;
  }

  private void abandonAudioFocus() {
    if (!hasAudioFocus || audioManager == null) return;
    hasAudioFocus = false;
    if (Build.VERSION.SDK_INT >= 26) {
      if (focusRequest != null) {
        AudioFocus26.abandon(audioManager, focusRequest);
        focusRequest = null;
      }
    } else {
      abandonLegacyAudioFocus();
    }
  }

  @SuppressWarnings("deprecation")
  private int requestLegacyAudioFocus() {
    return audioManager.requestAudioFocus(
        focusListener, AudioManager.STREAM_MUSIC, AudioManager.AUDIOFOCUS_GAIN_TRANSIENT);
  }

  @SuppressWarnings("deprecation")
  private void abandonLegacyAudioFocus() {
    audioManager.abandonAudioFocus(focusListener);
  }

  @RequiresApi(26)
  private static final class AudioFocus26 {
    private AudioFocus26() {}

    static Object buildRequest(AudioManager.OnAudioFocusChangeListener listener) {
      return new AudioFocusRequest.Builder(AudioManager.AUDIOFOCUS_GAIN_TRANSIENT)
          .setAudioAttributes(SPEECH_ATTRIBUTES)
          .setOnAudioFocusChangeListener(listener, new Handler(Looper.getMainLooper()))
          .build();
    }

    static int request(AudioManager audioManager, Object request) {
      return audioManager.requestAudioFocus((AudioFocusRequest) request);
    }

    static void abandon(AudioManager audioManager, Object request) {
      audioManager.abandonAudioFocusRequest((AudioFocusRequest) request);
    }
  }

  private void playNext(List<Clip> sequence, Iterator<Integer> steps) {
    if (!steps.hasNext()) {
      stop();
      return;
    }
    int step = steps.next();
    Clip clip = sequence.get(step);
    if (playing != null) playing.release();
    MediaPlayer player = new MediaPlayer();
    playing = player;
    if (listener != null) listener.naming(step);
    try (AssetFileDescriptor recording = audio.open(clip.key())) {
      player.setAudioAttributes(SPEECH_ATTRIBUTES);
      player.setDataSource(
          recording.getFileDescriptor(), recording.getStartOffset(), recording.getLength());
      player.setOnPreparedListener(
          ready -> {
            if (ready == playing) {
              try {
                ready.start();
                // The installed-app suites use this to identify the clip that started.
                Log.i(TAG, "Naming " + clip.key());
              } catch (IllegalStateException error) {
                Log.w(TAG, "Could not start " + clip.key(), error);
                playNext(sequence, steps);
              }
            }
          });
      player.setOnCompletionListener(
          done -> {
            if (done == playing) playNext(sequence, steps);
          });
      player.setOnErrorListener(
          (failed, what, extra) -> {
            if (failed == playing) {
              Log.w(TAG, "Could not play " + clip.key() + " (" + what + ", " + extra + ")");
              playNext(sequence, steps);
            }
            return true;
          });
      player.prepareAsync();
    } catch (IOException | IllegalArgumentException | IllegalStateException error) {
      Log.w(TAG, "Could not open " + clip.key(), error);
      playNext(sequence, steps);
    }
  }
}
