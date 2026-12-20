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
  LocalData localData;
  ReadAloudPlayer readAloud;
  ReadAloudSpeakers speakers;
  LocalData.Child selectedChild;
  Screen screen = Screen.CATALOGUE;
  GameDefinition game;
  Round round;
  boolean cheerEarned;
  LanguageText language;

  /** Every screen asked for through {@link #show}, in order. */
  final List<Screen> shown = new ArrayList<>();

  /** Every game asked for through {@link #openGame}, in order. */
  final List<GameDefinition> opened = new ArrayList<>();

  /** Every screen-reader announcement, in order. */
  final List<String> announced = new ArrayList<>();

  /** Every {@code fresh} flag passed to a render, in order; {@link #render()} records false. */
  final List<Boolean> renders = new ArrayList<>();

  /** Every {@link #readAnswer} call's {@code correct} flag, in order. */
  final List<Boolean> answersRead = new ArrayList<>();

  int saves;
  int finishes;
  int roundsStarted;
  int privacyPolicyOpened;

  FakeScreenHost(Activity activity) {
    language = new LanguageText(activity.getResources());
  }

  @Override
  public List<GameDefinition> games() {
    return games;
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
  public void startRound() {
    roundsStarted++;
  }

  @Override
  public void saveProgress() {
    saves++;
  }

  @Override
  public void finishRound() {
    finishes++;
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
  public void openPrivacyPolicy() {
    privacyPolicyOpened++;
  }
}
