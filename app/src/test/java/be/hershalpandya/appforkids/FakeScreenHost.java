package be.hershalpandya.appforkids;

import android.app.Activity;
import java.util.ArrayList;
import java.util.List;

/**
 * A {@link ScreenHost} without {@link MainActivity}: it holds the state a test sets and records
 * every move a screen asks for, so each screen class is tested on its own (#283).
 */
final class FakeScreenHost implements ScreenHost {
  List<GameDefinition> games = new ArrayList<>();
  List<GameSeries.Series> series = new ArrayList<>();
  LocalData localData;
  ReadAloudPlayer readAloud;
  ReadAloudSpeakers speakers;
  GameAudio audio;
  LocalData.Child selectedChild;
  Screen screen = Screen.CATALOGUE;
  GameDefinition game;
  Round round;
  boolean cheerEarned;
  LanguageText language;

  /** Every screen asked for through {@link #show}, in order. */
  final List<Screen> shown = new ArrayList<>();

  /** Every avatar ID passed to {@link #chooseAvatar}, in order. */
  final List<String> chosenAvatars = new ArrayList<>();

  /** When false, {@link #chooseAvatar} simulates a save failure. */
  boolean avatarSaveSucceeds = true;

  /** Every game asked for through {@link #openGame}, in order. */
  final List<GameDefinition> opened = new ArrayList<>();

  /** Every game asked for through {@link #fetchSound} and {@link #playWithoutSound}, in order. */
  final List<GameDefinition> fetched = new ArrayList<>();

  final List<GameDefinition> openedSilently = new ArrayList<>();

  /** Every screen-reader announcement, in order. */
  final List<String> announced = new ArrayList<>();

  /** Every foley sound requested through {@link #playFoley}, in order. */
  final List<FoleyPlayer.Sound> foleySounds = new ArrayList<>();

  /** Every {@code fresh} flag passed to a render, in order; {@link #render()} records false. */
  final List<Boolean> renders = new ArrayList<>();

  /** Every {@link #readAnswer} call's {@code correct} flag, in order. */
  final List<Boolean> answersRead = new ArrayList<>();

  /** How many moves were recorded, and how many times the end screen was asked for. */
  int saves;

  int finishes;

  /** The position of the earlier question under review, or -1. */
  int reviewPosition = -1;

  int roundsStarted;
  int privacyPolicyOpened;

  private final GameDefinition.Archives archives;
  private PlaySession session;

  FakeScreenHost(Activity activity) {
    language = new LanguageText(activity.getResources());
    archives = GameDefinition.loadArchives(activity);
  }

  private PlaySession sessionForRound() {
    if (session == null) session = new PlaySession(localData, archives, false, () -> 0L);
    if (session.round() != round || session.game() != game) session.attach(game, round, 0, false);
    return session;
  }

  @Override
  public List<GameDefinition> games() {
    return games;
  }

  @Override
  public List<GameSeries.Series> series() {
    return series;
  }

  @Override
  public LocalData localData() {
    return localData;
  }

  @Override
  public ReadAloudPlayer readAloud() {
    return readAloud;
  }

  @Override
  public ReadAloudSpeakers speakers() {
    return speakers;
  }

  @Override
  public GameAudio audio() {
    return audio;
  }

  @Override
  public LocalData.Child selectedChild() {
    return selectedChild;
  }

  @Override
  public Screen screen() {
    return screen;
  }

  @Override
  public GameDefinition game() {
    return game;
  }

  @Override
  public int currentGameAttempts() {
    if (selectedChild == null || game == null || localData == null) return 0;
    LocalData.Result result = localData.result(selectedChild, game.id, game.revision);
    return result == null ? 0 : result.attempts;
  }

  @Override
  public Round round() {
    return round;
  }

  @Override
  public boolean cheerEarned() {
    return cheerEarned;
  }

  @Override
  public LanguageText language() {
    return language;
  }

  @Override
  public void chooseChild(LocalData.Child child) {
    selectedChild = child;
    show(Screen.CATALOGUE);
  }

  @Override
  public boolean chooseAvatar(String avatarId) {
    chosenAvatars.add(avatarId);
    if (!avatarSaveSucceeds || selectedChild == null) return false;
    selectedChild = new LocalData.Child(selectedChild.id, selectedChild.name, avatarId);
    return true;
  }

  @Override
  public void show(Screen next) {
    screen = next;
    shown.add(next);
  }

  @Override
  public void render() {
    render(false);
  }

  @Override
  public void render(boolean fresh) {
    renders.add(fresh);
  }

  @Override
  public void openGame(GameDefinition entry) {
    opened.add(entry);
  }

  @Override
  public void fetchSound(GameDefinition entry) {
    fetched.add(entry);
  }

  @Override
  public void playWithoutSound(GameDefinition entry) {
    openedSilently.add(entry);
  }

  @Override
  public void startRound() {
    roundsStarted++;
  }

  @Override
  public boolean answer(String choice) {
    if (!sessionForRound().answer(choice).accepted()) return false;
    saves++;
    return true;
  }

  @Override
  public boolean advance() {
    if (!sessionForRound().advance().moved()) return false;
    saves++;
    return true;
  }

  @Override
  public void selectTile(int tile) {
    sessionForRound().selectTile(tile);
    saves++;
  }

  @Override
  public boolean attemptTarget(int target) {
    if (!sessionForRound().attemptTarget(target).accepted()) return false;
    saves++;
    return true;
  }

  @Override
  public void showEnd() {
    finishes++;
  }

  @Override
  public int reviewPosition() {
    return reviewPosition;
  }

  @Override
  public void review(int position) {
    reviewPosition = position;
  }

  @Override
  public void endReview() {
    reviewPosition = -1;
  }

  @Override
  public void readAnswer(
      boolean correct, int itemIndex, String feedback, GamePresentation presentation) {
    answersRead.add(correct);
  }

  @Override
  public Round resumeRound(GameDefinition current, ExerciseProgress saved) {
    return saved == null ? null : Round.resume(current, saved);
  }

  @Override
  public void announce(String message) {
    announced.add(message);
  }

  @Override
  public void playFoley(FoleyPlayer.Sound sound) {
    foleySounds.add(sound);
  }

  @Override
  public void openPrivacyPolicy() {
    privacyPolicyOpened++;
  }
}
