package be.hershalpandya.appforkids;

import static be.hershalpandya.appforkids.AppScreens.P1_GAME;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertNotNull;
import static org.junit.Assert.assertTrue;

import android.app.AlertDialog;
import android.app.Dialog;
import android.content.Context;
import android.content.SharedPreferences;
import android.os.Bundle;
import android.view.View;
import android.widget.TextView;
import java.io.IOException;
import java.lang.reflect.Proxy;
import java.util.concurrent.atomic.AtomicBoolean;
import org.junit.After;
import org.junit.Rule;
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
  @Rule public final TestHooks hooks = new TestHooks();

  @After
  public void resetTestHooks() {
    MainActivity.localDataFactory = LocalData::open;
    MainActivity.catalogueLoader = GameDefinition::loadCatalogue;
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
    AppScreens app = launchRoundWithFailingPreferences(failCommit);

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
    AppScreens app = launchRoundWithFailingPreferences(failCommit);

    failCommit.set(true);
    app.controller().pause().stop().destroy();
    app.noDialogOpen();
  }

  @Test
  public void gamesUnavailableScreenSurvivesSaveStateRotationAndBack() {
    MainActivity.catalogueLoader =
        context -> {
          throw new IOException("corrupt catalogue");
        };
    AppScreens app = new AppScreens(Device.TABLET_100).launch();
    String unavailable = app.activity().getString(R.string.games_unavailable);
    assertTrue(app.hasText(unavailable));

    app.controller().pause();
    app.controller().saveInstanceState(new Bundle());
    app.controller().resume();
    app.rotate();
    assertTrue(app.hasText(unavailable));

    app.activity().onBackPressed();
    assertTrue(app.activity().isFinishing());
  }

  private static AppScreens launchRoundWithFailingPreferences(AtomicBoolean failCommit) {
    MainActivity.localDataFactory =
        activity ->
            new LocalData(
                failingCommitPreferences(
                    activity.getSharedPreferences(LocalData.PREFERENCES_NAME, Context.MODE_PRIVATE),
                    failCommit));
    AppScreens app = new AppScreens(Device.TABLET_100);
    // A round is saved from the child's first move on, so answer once before the writes fail.
    return app.launch().addChild("Zoe").tap("Zoe").tap(P1_GAME).tap("Jouer").tap("4");
  }

  private static SharedPreferences failingCommitPreferences(
      SharedPreferences delegate, AtomicBoolean failCommit) {
    return (SharedPreferences)
        Proxy.newProxyInstance(
            SharedPreferences.class.getClassLoader(),
            new Class<?>[] {SharedPreferences.class},
            (proxy, method, args) -> {
              if ("edit".equals(method.getName())) {
                SharedPreferences.Editor inner = delegate.edit();
                return Proxy.newProxyInstance(
                    SharedPreferences.Editor.class.getClassLoader(),
                    new Class<?>[] {SharedPreferences.Editor.class},
                    (editorProxy, editorMethod, editorArgs) -> {
                      if ("commit".equals(editorMethod.getName()) && failCommit.get()) {
                        return false;
                      }
                      Object result = editorMethod.invoke(inner, editorArgs);
                      return result == inner ? editorProxy : result;
                    });
              }
              return method.invoke(delegate, args);
            });
  }
}
