package be.hershalpandya.appforkids;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertNotNull;
import static org.junit.Assert.assertTrue;
import static org.robolectric.Shadows.shadowOf;

import android.content.Context;
import android.media.AudioManager;
import android.media.MediaPlayer;
import android.os.Build;
import android.os.Looper;
import java.util.ArrayList;
import java.util.List;
import org.junit.After;
import org.junit.Before;
import org.junit.Test;
import org.junit.runner.RunWith;
import org.robolectric.RobolectricTestRunner;
import org.robolectric.RuntimeEnvironment;
import org.robolectric.annotation.Config;
import org.robolectric.shadows.ShadowAudioManager;
import org.robolectric.shadows.ShadowMediaPlayer;
import org.robolectric.util.ReflectionHelpers;

/**
 * Audio focus, defensive MediaPlayer startup, and cached clip checks in {@link ReadAloudPlayer}.
 */
@RunWith(RobolectricTestRunner.class)
public final class ReadAloudPlayerTest {
  private static final ReadAloudPlayer.Clip NEXT = new ReadAloudPlayer.Clip("next", "Suivant");
  private static final ReadAloudPlayer.Clip FINISH = new ReadAloudPlayer.Clip("finish", "Terminer");

  private Context context;
  private ShadowAudioManager shadowAudio;
  private InAppAudio audio;
  private ReadAloudPlayer player;

  @Before
  public void setUp() {
    context = RuntimeEnvironment.getApplication();
    AudioManager audioManager = (AudioManager) context.getSystemService(Context.AUDIO_SERVICE);
    shadowAudio = shadowOf(audioManager);
    audio = new InAppAudio(context.getAssets());
    player = new ReadAloudPlayer(context, audio);
  }

  @After
  public void resetMediaPlayerShadows() {
    ShadowMediaPlayer.resetStaticState();
  }

  private static ReadAloudPlayer.Listener recordEvents(List<String> events) {
    return new ReadAloudPlayer.Listener() {
      @Override
      public void naming(int step) {
        events.add("naming:" + step);
      }

      @Override
      public void stopped() {
        events.add("stopped");
      }
    };
  }

  @Test
  @Config(sdk = 35)
  public void requestsAndAbandonsTransientAudioFocusOnApi26Plus() {
    ShadowMediaPlayer.setMediaInfoProvider(ds -> new ShadowMediaPlayer.MediaInfo(500, 0));
    List<String> events = new ArrayList<>();
    player.play(List.of(NEXT), recordEvents(events));

    ShadowAudioManager.AudioFocusRequest requested = shadowAudio.getLastAudioFocusRequest();
    assertNotNull(requested);
    assertEquals(AudioManager.AUDIOFOCUS_GAIN_TRANSIENT, requested.durationHint);
    assertEquals(List.of("naming:0"), events);

    player.stop();
    assertNotNull(shadowAudio.getLastAbandonedAudioFocusRequest());
    assertEquals(List.of("naming:0", "stopped"), events);
  }

  @Test
  @Config(sdk = 35)
  public void requestsAndAbandonsLegacyAudioFocusBeforeApi26() {
    ShadowMediaPlayer.setMediaInfoProvider(ds -> new ShadowMediaPlayer.MediaInfo(500, 0));
    int originalSdk = Build.VERSION.SDK_INT;
    ReflectionHelpers.setStaticField(Build.VERSION.class, "SDK_INT", 23);
    try {
      ReadAloudPlayer legacyPlayer = new ReadAloudPlayer(context, audio);
      legacyPlayer.play(List.of(NEXT), null);
      ShadowAudioManager.AudioFocusRequest requested = shadowAudio.getLastAudioFocusRequest();
      assertNotNull(requested);
      assertEquals(AudioManager.AUDIOFOCUS_GAIN_TRANSIENT, requested.durationHint);

      legacyPlayer.stop();
      assertNotNull(shadowAudio.getLastAbandonedAudioFocusListener());
    } finally {
      ReflectionHelpers.setStaticField(Build.VERSION.class, "SDK_INT", originalSdk);
    }
  }

  @Test
  @Config(sdk = 35)
  public void stopsPlaybackAndAbandonsFocusOnFocusLoss() {
    ShadowMediaPlayer.setMediaInfoProvider(ds -> new ShadowMediaPlayer.MediaInfo(500, 0));
    for (int loss :
        new int[] {AudioManager.AUDIOFOCUS_LOSS, AudioManager.AUDIOFOCUS_LOSS_TRANSIENT}) {
      List<String> events = new ArrayList<>();
      player.play(List.of(NEXT), recordEvents(events));

      assertEquals(List.of("naming:0"), events);
      ShadowAudioManager.AudioFocusRequest requested = shadowAudio.getLastAudioFocusRequest();
      assertNotNull(requested);
      requested.listener.onAudioFocusChange(loss);
      assertEquals(List.of("naming:0", "stopped"), events);
      assertNotNull(shadowAudio.getLastAbandonedAudioFocusRequest());
    }
  }

  @Test
  @Config(sdk = 35)
  public void doesNotStartPlaybackWhenAudioFocusIsDenied() {
    shadowAudio.setNextFocusRequestResponse(AudioManager.AUDIOFOCUS_REQUEST_FAILED);
    List<String> events = new ArrayList<>();
    player.play(List.of(NEXT), recordEvents(events));
    assertTrue(events.isEmpty());
  }

  @Test
  @Config(sdk = 35)
  public void skipsClipWhenPreparedStartThrowsIllegalStateException() {
    ShadowMediaPlayer.setMediaInfoProvider(ds -> new ShadowMediaPlayer.MediaInfo(500, 0));
    List<MediaPlayer> created = new ArrayList<>();
    ShadowMediaPlayer.setCreateListener(
        (mp, shadow) -> {
          created.add(mp);
          shadow.setInvalidStateBehavior(ShadowMediaPlayer.InvalidStateBehavior.EMULATE);
        });
    List<Integer> steps = new ArrayList<>();
    player.play(
        List.of(NEXT, FINISH),
        new ReadAloudPlayer.Listener() {
          @Override
          public void naming(int step) {
            steps.add(step);
          }

          @Override
          public void stopped() {}
        });

    assertFalse(created.isEmpty());
    MediaPlayer first = created.get(0);
    // Force IllegalStateException inside OnPreparedListener when ready.start() is invoked.
    shadowOf(first).setState(ShadowMediaPlayer.State.IDLE);
    shadowOf(first).getOnPreparedListener().onPrepared(first);
    shadowOf(Looper.getMainLooper()).idle();

    assertEquals(List.of(0, 1), steps);
  }

  @Test
  @Config(sdk = 35)
  public void cachesAssetAvailabilityAcrossRepeatedCanPlayChecks() {
    assertTrue(player.canPlay(List.of(NEXT)));
    assertTrue(player.canPlay(List.of(NEXT)));
    assertTrue(player.canPlay(List.of(NEXT)));
    assertEquals(1, audio.probes);

    assertFalse(player.canPlay(List.of(new ReadAloudPlayer.Clip("next", "Wrong text"))));
    assertFalse(player.canPlay(List.of(new ReadAloudPlayer.Clip("missing-clip", "Missing"))));
    assertEquals(1, audio.probes);
  }
}
