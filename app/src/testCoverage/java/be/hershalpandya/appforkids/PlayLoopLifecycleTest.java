package be.hershalpandya.appforkids;

import static be.hershalpandya.appforkids.AppScreens.P1_GAME;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertNotNull;
import static org.junit.Assert.assertTrue;

import android.app.AlertDialog;
import android.app.Dialog;
import android.content.Context;
import android.content.SharedPreferences;
import android.view.View;
import android.widget.TextView;
import java.util.Map;
import java.util.Set;
import java.util.concurrent.atomic.AtomicBoolean;
import org.junit.After;
import org.junit.Test;
import org.junit.runner.RunWith;
import org.robolectric.RobolectricTestRunner;
import org.robolectric.annotation.Config;
import org.robolectric.annotation.GraphicsMode;
import org.robolectric.shadows.ShadowDialog;

/** Lifecycle and rapid-input safety across the Android play loop (#246). */
@RunWith(RobolectricTestRunner.class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(sdk = 35)
public final class PlayLoopLifecycleTest {
  @After
  public void resetTestHooks() {
    MainActivity.localDataFactory = LocalData::open;
  }

  @Test
  public void doubleTappingNextOrFinishNeverCrashesOrRestartsCompletion() {
    AppScreens app = new AppScreens(Device.TABLET_100);
    app.launch().addChild("Zoe").tap("Zoe").tap(P1_GAME).tap("Jouer");

    // Question 1: answer and double-tap « Suivant » on the same button instance.
    app.tap("4");
    View next = app.control("Suivant");
    next.performClick();
    next.performClick();
    assertTrue(app.hasText("Question 2 sur 3"));

    // Question 2 -> Question 3 -> double-tap « Terminer ».
    app.tap("6").tap("Suivant").tap("8");
    View finish = app.control("Terminer");
    finish.performClick();
    finish.performClick();
    assertTrue(app.hasText("Partie terminée\u202F!"));
  }

  @Test
  public void openDialogIsDismissedOnRotationWithoutLeaking() {
    AppScreens app = new AppScreens(Device.TABLET_100);
    app.launch().tap("Ajouter un enfant");

    Dialog first = ShadowDialog.getLatestDialog();
    assertNotNull(first);
    assertTrue(first.isShowing());

    app.rotate();
    assertFalse(first.isShowing());
  }

  @Test
  public void saveFailureDuringPauseDefersDialogUntilResume() {
    AtomicBoolean failCommit = new AtomicBoolean(false);
    MainActivity.localDataFactory =
        activity ->
            new LocalData(
                failingCommitPreferences(
                    activity.getSharedPreferences(LocalData.PREFERENCES_NAME, Context.MODE_PRIVATE),
                    failCommit));

    AppScreens app = new AppScreens(Device.TABLET_100);
    app.launch().addChild("Zoe").tap("Zoe").tap(P1_GAME).tap("Jouer");

    failCommit.set(true);
    app.controller().pause();
    app.noDialogOpen();

    failCommit.set(false);
    app.controller().resume();
    Dialog open = ShadowDialog.getLatestDialog();
    assertTrue(open instanceof AlertDialog && open.isShowing());
    TextView message = open.findViewById(android.R.id.message);
    assertTrue(
        message
            .getText()
            .toString()
            .contains(app.activity().getString(R.string.progress_save_failed)));
  }

  @Test
  public void saveFailureDuringPauseFollowedByDestroyShowsNoDialog() {
    AtomicBoolean failCommit = new AtomicBoolean(false);
    MainActivity.localDataFactory =
        activity ->
            new LocalData(
                failingCommitPreferences(
                    activity.getSharedPreferences(LocalData.PREFERENCES_NAME, Context.MODE_PRIVATE),
                    failCommit));

    AppScreens app = new AppScreens(Device.TABLET_100);
    app.launch().addChild("Zoe").tap("Zoe").tap(P1_GAME).tap("Jouer");

    failCommit.set(true);
    app.controller().pause().stop().destroy();
    app.noDialogOpen();
  }

  private static SharedPreferences failingCommitPreferences(
      SharedPreferences delegate, AtomicBoolean failCommit) {
    return new SharedPreferences() {
      @Override
      public Map<String, ?> getAll() {
        return delegate.getAll();
      }

      @Override
      public String getString(String key, String defValue) {
        return delegate.getString(key, defValue);
      }

      @Override
      public Set<String> getStringSet(String key, Set<String> defValues) {
        return delegate.getStringSet(key, defValues);
      }

      @Override
      public int getInt(String key, int defValue) {
        return delegate.getInt(key, defValue);
      }

      @Override
      public long getLong(String key, long defValue) {
        return delegate.getLong(key, defValue);
      }

      @Override
      public float getFloat(String key, float defValue) {
        return delegate.getFloat(key, defValue);
      }

      @Override
      public boolean getBoolean(String key, boolean defValue) {
        return delegate.getBoolean(key, defValue);
      }

      @Override
      public boolean contains(String key) {
        return delegate.contains(key);
      }

      @Override
      public Editor edit() {
        Editor inner = delegate.edit();
        return new Editor() {
          @Override
          public Editor putString(String key, String value) {
            inner.putString(key, value);
            return this;
          }

          @Override
          public Editor putStringSet(String key, Set<String> values) {
            inner.putStringSet(key, values);
            return this;
          }

          @Override
          public Editor putInt(String key, int value) {
            inner.putInt(key, value);
            return this;
          }

          @Override
          public Editor putLong(String key, long value) {
            inner.putLong(key, value);
            return this;
          }

          @Override
          public Editor putFloat(String key, float value) {
            inner.putFloat(key, value);
            return this;
          }

          @Override
          public Editor putBoolean(String key, boolean value) {
            inner.putBoolean(key, value);
            return this;
          }

          @Override
          public Editor remove(String key) {
            inner.remove(key);
            return this;
          }

          @Override
          public Editor clear() {
            inner.clear();
            return this;
          }

          @Override
          public boolean commit() {
            if (failCommit.get()) return false;
            return inner.commit();
          }

          @Override
          public void apply() {
            inner.apply();
          }
        };
      }

      @Override
      public void registerOnSharedPreferenceChangeListener(
          OnSharedPreferenceChangeListener listener) {
        delegate.registerOnSharedPreferenceChangeListener(listener);
      }

      @Override
      public void unregisterOnSharedPreferenceChangeListener(
          OnSharedPreferenceChangeListener listener) {
        delegate.unregisterOnSharedPreferenceChangeListener(listener);
      }
    };
  }
}
