package be.hershalpandya.appforkids;

import java.util.regex.Pattern;

/**
 * How read-aloud clip keys are built and recognised; the keys match scripts/release_snapshot.py.
 */
final class ClipKeys {
  /** Shared number-sequence clips, see {@code CatalogueScreens.outOf}. */
  static final String OUT_OF = "out-of";

  static final String BEST_SCORE = "best-score";
  static final String IN_PROGRESS = "in-progress";
  static final String GAME_DONE = "game-done";
  static final String GAME_PREVIOUS_DONE = "game-previous-done";
  static final String GAME_OVER = "game-over";
  static final String SHOW_EXAMPLE = "show-example";
  static final String HIDE_EXAMPLE = "hide-example";
  static final String MY_CARNET = "my-carnet";
  static final String CARNET_TITLE = "carnet-title";
  static final String CARNET_EMPTY = "carnet-empty";
  static final String SOFT_SOUNDS = "soft-sounds";

  private ClipKeys() {}

  /** A game's own clip key, such as {@code game-compter-les-etoiles-title}. */
  static String game(String gameId, String part) {
    return gamePrefix(gameId) + part;
  }

  static String title(String gameId) {
    return game(gameId, "title");
  }

  static String instructions(String gameId) {
    return game(gameId, "instructions");
  }

  static String workedExample(String gameId) {
    return game(gameId, "worked-example");
  }

  /** The feedback after a wrong answer to the item with this one-based number. */
  static String retry(String gameId, int itemNumber) {
    return game(gameId, "retry-" + itemNumber);
  }

  static String story(String gameId, boolean ending) {
    return game(gameId, ending ? "story-ending" : "story-intro");
  }

  /** Matches every well-formed clip key of this game, and only this game. */
  static Pattern gameClipPattern(String gameId) {
    return Pattern.compile(Pattern.quote(gamePrefix(gameId)) + "[a-z0-9]+(?:-[a-z0-9]+)*");
  }

  static boolean isGameClip(String gameId, String clip) {
    return gameClipPattern(gameId).matcher(clip).matches();
  }

  private static String gamePrefix(String gameId) {
    return "game-" + gameId + "-";
  }
}
