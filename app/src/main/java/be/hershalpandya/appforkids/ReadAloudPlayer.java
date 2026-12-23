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
import java.util.HashMap;
import java.util.Iterator;
import java.util.List;
import java.util.Map;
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

  record Clip(String key, String text) {}

  /** Told which step of the sequence is playing, so the screen can mark its view. */
  interface Listener {
    /** The clip at this index of the sequence passed to {@link #play} has started. */
    void naming(int step);

    /** Playback ended, was stopped or was replaced. Called once per {@link #play}. */
    void stopped();
  }

  private final AssetManager assets;
  private final AudioManager audioManager;
  private final JSONObject clips;
  private final Map<String, Boolean> assetAvailable = new HashMap<>();
  int assetProbeCount;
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

  ReadAloudPlayer(Context context) {
    this.assets = context.getAssets();
    this.audioManager = (AudioManager) context.getSystemService(Context.AUDIO_SERVICE);
    this.clips = loadClips(assets);
  }

  private static JSONObject loadClips(AssetManager assets) {
    try (InputStream input = assets.open("audio/manifest.json")) {
      return GameDefinition.readJson(input).getJSONObject("clips");
    } catch (IOException | JSONException error) {
      Log.w(TAG, "Read-aloud manifest unavailable", error);
      return new JSONObject();
    }
  }

  /** A clip plays only if it was approved for exactly this text and its audio is bundled. */
  /** The clip for {@code key} with its approved words, for readings built from parts. */
  Clip approved(String key) {
    JSONObject entry = clips.optJSONObject(key);
    return new Clip(key, entry == null ? "" : entry.optString("text", ""));
  }

  private boolean available(Clip clip) {
    JSONObject entry = clips.optJSONObject(clip.key());
    if (entry == null || !clip.text().equals(entry.optString("text", null))) return false;
    return hasAudioAsset(clip);
  }

  private boolean hasAudioAsset(Clip clip) {
    Boolean cached = assetAvailable.get(clip.key());
    if (cached != null) return cached;
    assetProbeCount++;
    boolean exists;
    try (AssetFileDescriptor audio = assets.openFd(path(clip))) {
      exists = audio.getLength() > 0;
    } catch (IOException error) {
      exists = false;
    }
    assetAvailable.put(clip.key(), exists);
    return exists;
  }

  /**
   * A screen shows its 🔊 if at least one of its steps has an approved clip. The play loop's own
   * texts are all listed under {@code required} in the manifest, so the build fails if one is
   * missing; a skipped step can only be a game's text that has no clip yet.
   */
  boolean canPlay(List<Clip> sequence) {
    for (Clip clip : sequence) {
      if (available(clip)) return true;
    }
    return false;
  }

  boolean hasApprovedClip(GamePresentation presentation, String text) {
    return presentation.clip() != null && canPlay(List.of(new Clip(presentation.clip(), text)));
  }

  /** Plays one automatic clip without marking a view. */
  void play(Clip clip) {
    play(List.of(clip), null);
  }

  /**
   * Replaces any current playback with this sequence, skipping steps without an approved clip. The
   * listener hears the index of each step in {@code sequence} as it starts.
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
    try (AssetFileDescriptor audio = assets.openFd(path(clip))) {
      player.setAudioAttributes(SPEECH_ATTRIBUTES);
      player.setDataSource(audio.getFileDescriptor(), audio.getStartOffset(), audio.getLength());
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

  private static String path(Clip clip) {
    return "audio/" + clip.key() + ".mp3";
  }
}
