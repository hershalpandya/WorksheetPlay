package be.hershalpandya.appforkids;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertTrue;

import java.util.ArrayList;
import java.util.EnumMap;
import java.util.List;
import java.util.Map;
import org.junit.Test;

/** Unit tests for {@link FoleyPlayer} gating, load readiness, and release lifecycle. */
public final class FoleyPlayerTest {
  private static final class FakeBackend implements FoleyPlayer.Backend {
    private FoleyPlayer.LoadListener listener;
    private int nextId = 1;
    final Map<FoleyPlayer.Sound, Integer> loadedSampleIds = new EnumMap<>(FoleyPlayer.Sound.class);
    final List<Integer> played = new ArrayList<>();
    int releaseCount;

    @Override
    public void setOnLoadCompleteListener(FoleyPlayer.LoadListener listener) {
      this.listener = listener;
    }

    @Override
    public int load(FoleyPlayer.Sound sound) {
      int id = nextId++;
      loadedSampleIds.put(sound, id);
      return id;
    }

    void completeLoad(FoleyPlayer.Sound sound, int status) {
      listener.onLoaded(loadedSampleIds.get(sound), status);
    }

    @Override
    public void play(int sampleId) {
      played.add(sampleId);
    }

    @Override
    public void release() {
      releaseCount++;
    }
  }

  @Test
  public void playsOnlyWhenLoadedEnabledAudibleAndNotReleased() {
    FakeBackend backend = new FakeBackend();
    boolean[] enabled = {true};
    boolean[] audible = {true};
    FoleyPlayer player = new FoleyPlayer(backend, () -> enabled[0], () -> audible[0]);

    // Unloaded sound is a safe no-op.
    player.play(FoleyPlayer.Sound.TAP);
    assertTrue(backend.played.isEmpty());

    // Failed load status (!= 0) keeps the sound unavailable.
    backend.completeLoad(FoleyPlayer.Sound.CHIME, -1);
    player.play(FoleyPlayer.Sound.CHIME);
    assertTrue(backend.played.isEmpty());

    // Successful load enables playback when enabled and media is audible.
    backend.completeLoad(FoleyPlayer.Sound.TAP, 0);
    backend.completeLoad(FoleyPlayer.Sound.PAGE, 0);
    player.play(FoleyPlayer.Sound.TAP);
    assertEquals(List.of(backend.loadedSampleIds.get(FoleyPlayer.Sound.TAP)), backend.played);

    // Disabled switch suppresses playback.
    enabled[0] = false;
    player.play(FoleyPlayer.Sound.PAGE);
    assertEquals(1, backend.played.size());

    // Muted media volume suppresses playback even when enabled.
    enabled[0] = true;
    audible[0] = false;
    player.play(FoleyPlayer.Sound.PAGE);
    assertEquals(1, backend.played.size());

    // Restoring media volume allows playback again.
    audible[0] = true;
    player.play(FoleyPlayer.Sound.PAGE);
    assertEquals(
        List.of(
            backend.loadedSampleIds.get(FoleyPlayer.Sound.TAP),
            backend.loadedSampleIds.get(FoleyPlayer.Sound.PAGE)),
        backend.played);

    // Null sound is ignored.
    player.play(null);
    assertEquals(2, backend.played.size());

    // Release is idempotent and silences all subsequent plays.
    player.release();
    player.release();
    assertEquals(1, backend.releaseCount);
    player.play(FoleyPlayer.Sound.TAP);
    assertEquals(2, backend.played.size());

    // Late load callbacks after release are ignored.
    backend.completeLoad(FoleyPlayer.Sound.COMPLETE, 0);
    player.play(FoleyPlayer.Sound.COMPLETE);
    assertEquals(2, backend.played.size());
  }
}
