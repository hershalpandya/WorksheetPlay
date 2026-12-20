package be.hershalpandya.appforkids;

import java.util.List;

/**
 * What the screen classes need from the app around them: the state they draw and the moves they ask
 * for. {@link MainActivity} is the real host; a test can hand a screen a small fake one, so each
 * screen is tested on its own (#283).
 */
interface ScreenHost {

  // The state a screen draws.

  /** The games in the catalogue, the worksheet preview's draft included. */
  List<GameDefinition> games();

  LocalData localData();

  ReadAloudPlayer readAloud();

  ReadAloudSpeakers speakers();

  /** The child who is playing; null on the chooser and in the worksheet preview. */
  LocalData.Child selectedChild();

  Screen screen();

  /** The open game; null outside a game. */
  GameDefinition game();

  /** The round being played; null before the first round of a game. */
  Round round();

  /** True only while a screen is drawn right after the child's own answer or finish (#221). */
  boolean cheerEarned();

  /** The app language's rules for names and worksheet rows. */
  LanguageText language();

  // The moves a screen asks for.

  /** Picks the child who plays and opens the catalogue. */
  void chooseChild(LocalData.Child child);

  void show(Screen next);

  /** Draws the current screen again, as a rebuild: no cheer, no announcement. */
  void render();

  /** Draws the current screen; {@code fresh} after the child's own answer or finish. */
  void render(boolean fresh);

  void openGame(GameDefinition entry);

  void startRound();

  void saveProgress();

  void finishRound();

  /** Reads a retry hint aloud by itself; a right answer stays quiet. */
  void readAnswer(boolean correct, int itemIndex, String feedback, GamePresentation presentation);

  /** The round a saved place resumes, from the archived revision it was played on if needed. */
  Round resumeRound(GameDefinition current, ExerciseProgress saved);

  /** Announces feedback to a screen reader. */
  void announce(String message);

  void openPrivacyPolicy();
}
