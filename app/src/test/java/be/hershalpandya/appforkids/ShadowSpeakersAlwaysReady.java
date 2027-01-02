package be.hershalpandya.appforkids;

import java.util.List;
import org.robolectric.annotation.Implementation;
import org.robolectric.annotation.Implements;

/**
 * Makes {@link ReadAloudPlayer} report an approved clip for every text, so the 🔊 buttons that
 * narrow the choices show beside every text that has a clip key.
 *
 * <p>A game checked before it is recorded has no clips yet. {@link GameFormsLayout} gives every
 * text of such a game a clip key, and this shadow says each key is approved and playable, so the
 * screens look as they will once the game is recorded. Only a test class that lists it in
 * {@code @Config(shadows)} gets it; nothing else changes.
 */
@Implements(ReadAloudPlayer.class)
public final class ShadowSpeakersAlwaysReady {
  @Implementation
  protected boolean isApproved(ReadAloudPlayer.Clip clip) {
    return true;
  }

  @Implementation
  protected boolean canPlay(List<?> sequence) {
    return !sequence.isEmpty();
  }
}
