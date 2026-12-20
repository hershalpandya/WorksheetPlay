package be.hershalpandya.appforkids;

import java.util.Random;
import org.junit.rules.ExternalResource;

/**
 * Saves the app's static test hooks before each test and puts them back after it, so one test's
 * fixed seed or switched-off cheer cannot leak into the next.
 *
 * <p>The hooks are {@link GameRound#shuffler}, {@link Dialogs#parentQuestions} and {@link
 * Cheer#enabled}. Besides saving and restoring them, the rule installs a shuffler that always draws
 * 0, so tests that do not seed their own get every question in its first wording. Every test class
 * that changes them, directly or through {@link AppScreens} or {@link ScreenRig}, declares
 * {@code @Rule public final TestHooks hooks = new TestHooks();}.
 */
final class TestHooks extends ExternalResource {
  private Random shuffler;
  private Random parentQuestions;
  private boolean cheerEnabled;

  @Override
  protected void before() {
    shuffler = GameRound.shuffler;
    parentQuestions = Dialogs.parentQuestions;
    cheerEnabled = Cheer.enabled;
    // A test that does not seed its own shuffler gets every question in its first wording, so a
    // run never depends on the draws an earlier test left behind.
    GameRound.shuffler = new FirstWordingShuffler();
  }

  /** Always draws 0, so every question shows its first wording. */
  private static final class FirstWordingShuffler extends Random {
    FirstWordingShuffler() {
      super(0);
    }

    @Override
    public int nextInt(int bound) {
      return 0;
    }
  }

  @Override
  protected void after() {
    GameRound.shuffler = shuffler;
    Dialogs.parentQuestions = parentQuestions;
    Cheer.enabled = cheerEnabled;
  }
}
