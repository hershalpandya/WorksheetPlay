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

  /** Optional series definitions grouping related games into folder cards. */
  List<GameSeries.Series> series();

  LocalData localData();

  ReadAloudPlayer readAloud();

  ReadAloudSpeakers speakers();

  /** Which games have their sound on the device, and the downloads. */
  GameAudio audio();

  /** The child who is playing; null on the chooser and in the worksheet preview. */
  LocalData.Child selectedChild();

  Screen screen();

  /** The open game; null outside a game. */
  GameDefinition game();

  /** How many times the active child has completed the current game's revision, or 0. */
  int currentGameAttempts();

  /** The round being played; null before the first round of a game. */
  Round round();

  /** True only while a screen is drawn right after the child's own answer or finish (#221). */
  boolean cheerEarned();

  /** The app language's rules for names and worksheet rows. */
  LanguageText language();

  // The moves a screen asks for.

  /** Picks the child who plays and opens the catalogue. */
  void chooseChild(LocalData.Child child);

  /** Updates the selected child's avatar; returns false if saving failed. */
  boolean chooseAvatar(String avatarId);

  void show(Screen next);

  /** Draws the current screen again, as a rebuild: no cheer, no announcement. */
  void render();

  /** Draws the current screen; {@code fresh} after the child's own answer or finish. */
  void render(boolean fresh);

  /** Opens a game, after fetching its sound if that is not on the device. */
  void openGame(GameDefinition entry);

  /** Shows the waiting page and fetches a game's sound, the first time or again after a failure. */
  void fetchSound(GameDefinition entry);

  /** Opens a game whose sound is not on the device. */
  void playWithoutSound(GameDefinition entry);

  void startRound();

  /** Answers the current question and records the move; false when ignored. */
  boolean answer(String choice);

  /** Moves to the next question and records the move; false when the round is on its last. */
  boolean advance();

  /** Selects a waiting tile on a board round and records the move. */
  void selectTile(int tile);

  /**
   * Attempts {@code target} for the chosen tile on a board round and records it; false if ignored.
   */
  boolean attemptTarget(int target);

  /** Shows the end screen of a complete round, after retrying its result if that was not stored. */
  void showEnd();

  /**
   * The position of the earlier question being reviewed, or -1 while the question in play shows.
   */
  int reviewPosition();

  /** Shows the earlier question at {@code position}, view-only: nothing is tried or saved. */
  void review(int position);

  /** Goes back from a reviewed question to the question in play. */
  void endReview();

  /** Reads the message after an answer aloud by itself, right or wrong. */
  void readAnswer(boolean correct, int itemIndex, String feedback, GamePresentation presentation);

  /** The round a saved place resumes, from the archived revision it was played on if needed. */
  Round resumeRound(GameDefinition current, ExerciseProgress saved);

  /** Announces feedback to a screen reader. */
  void announce(String message);

  /** Plays a soft tactile sound effect when enabled and media volume is audible. */
  void playFoley(FoleyPlayer.Sound sound);

  void openPrivacyPolicy();
}
