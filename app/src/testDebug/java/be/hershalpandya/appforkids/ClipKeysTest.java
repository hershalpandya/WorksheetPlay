package be.hershalpandya.appforkids;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertTrue;

import org.junit.Test;

public class ClipKeysTest {
  private static final String ID = "compter-les-etoiles";

  @Test
  public void buildsTheExactGameKeys() {
    assertEquals("game-compter-les-etoiles-title", ClipKeys.title(ID));
    assertEquals("game-compter-les-etoiles-instructions", ClipKeys.instructions(ID));
    assertEquals("game-compter-les-etoiles-worked-example", ClipKeys.workedExample(ID));
    assertEquals("game-compter-les-etoiles-retry-1", ClipKeys.retry(ID, 1));
    assertEquals("game-compter-les-etoiles-story-intro", ClipKeys.story(ID, false));
    assertEquals("game-compter-les-etoiles-story-ending", ClipKeys.story(ID, true));
    assertEquals("game-compter-les-etoiles-custom", ClipKeys.game(ID, "custom"));
  }

  @Test
  public void sharedKeysKeepTheirNames() {
    assertEquals("out-of", ClipKeys.OUT_OF);
    assertEquals("best-score", ClipKeys.BEST_SCORE);
    assertEquals("game-done", ClipKeys.GAME_DONE);
    assertEquals("game-previous-done", ClipKeys.GAME_PREVIOUS_DONE);
    assertEquals("game-over", ClipKeys.GAME_OVER);
    assertEquals("in-progress", ClipKeys.IN_PROGRESS);
  }

  @Test
  public void patternAcceptsOnlyThisGamesWellFormedKeys() {
    assertTrue(ClipKeys.isGameClip(ID, ClipKeys.retry(ID, 3)));
    assertTrue(ClipKeys.isGameClip(ID, "game-compter-les-etoiles-a"));
    assertFalse(ClipKeys.isGameClip(ID, "game-autre-title"));
    assertFalse(ClipKeys.isGameClip(ID, "game-compter-les-etoiles-"));
    assertFalse(ClipKeys.isGameClip(ID, "game-compter-les-etoiles-Title"));
    assertFalse(ClipKeys.isGameClip(ID, "game-compter-les-etoiles-a-"));
    assertFalse(ClipKeys.isGameClip("a.b", "game-axb-title"));
  }
}
