package be.hershalpandya.appforkids;

import static org.robolectric.Shadows.shadowOf;

import android.app.Activity;
import android.os.Looper;
import android.view.View;
import android.view.ViewGroup;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;
import java.util.ArrayList;
import java.util.List;
import java.util.function.Predicate;
import org.robolectric.Robolectric;

/**
 * One screen class's surroundings without {@link MainActivity}: a plain {@link Activity}, the real
 * view toolkit, the bundled catalogue and a {@link FakeScreenHost} (#283). A test builds the screen
 * it checks from these, draws it into {@link #content} and taps it like a child.
 */
final class ScreenRig {
  final Activity activity;
  final Pictures pictures;
  final Views views;
  final Dialogs dialogs;
  final FakeScreenHost host;

  /** The page a screen draws into, shown in the activity's window. */
  LinearLayout content;

  ScreenRig() throws Exception {
    // Still screens: the snail's cheer would move Robolectric's clock (see AppScreens).
    Cheer.enabled = false;
    activity = Robolectric.buildActivity(Activity.class).setup().get();
    pictures = new Pictures(activity.getAssets());
    views = new Views(activity, Look.COLORS, pictures);
    dialogs = new Dialogs(activity, views);
    host = new FakeScreenHost(activity);
    host.audio = new InAppAudio(activity.getAssets());
    host.readAloud = new ReadAloudPlayer(activity, host.audio);
    host.speakers =
        new ReadAloudSpeakers(
            host.readAloud,
            views.readAloudRing(),
            views.readAloudBand(),
            views::placeSpeaker,
            views.dp(4),
            () -> false);
    host.localData = LocalData.open(activity);
    host.localData.loadChildren();
    host.games = GameDefinition.loadCatalogue(activity);
    page();
  }

  /** Starts a fresh page, as {@code MainActivity} does before drawing each screen. */
  LinearLayout page() {
    host.speakers.clear();
    ScrollView scroll = new ScrollView(activity);
    content = new LinearLayout(activity);
    content.setOrientation(LinearLayout.VERTICAL);
    scroll.addView(content, new ScrollView.LayoutParams(-1, -2));
    activity.setContentView(scroll);
    views.pageRoot(content);
    return content;
  }

  /** The bundled game with this title. */
  GameDefinition game(String title) {
    for (GameDefinition entry : host.games) if (entry.title.equals(title)) return entry;
    throw new AssertionError("No bundled game « " + title + " »");
  }

  /** Taps the shown, clickable control whose label is exactly {@code label}. */
  void tap(String label) {
    idle();
    View control =
        find(
            activity.getWindow().getDecorView(),
            view ->
                view instanceof TextView
                    && view.isClickable()
                    && view.isEnabled()
                    && label.equals(((TextView) view).getText().toString()));
    if (control == null) {
      throw new AssertionError("No control « " + label + " » among " + visibleTexts());
    }
    control.performClick();
    idle();
  }

  boolean hasText(String label) {
    idle();
    return find(
            activity.getWindow().getDecorView(),
            view ->
                view instanceof TextView && label.equals(((TextView) view).getText().toString()))
        != null;
  }

  List<String> visibleTexts() {
    idle();
    List<String> texts = new ArrayList<>();
    find(
        activity.getWindow().getDecorView(),
        view -> {
          if (view instanceof TextView) texts.add(((TextView) view).getText().toString());
          return false;
        });
    return texts;
  }

  static void idle() {
    shadowOf(Looper.getMainLooper()).idle();
  }

  private static View find(View view, Predicate<View> match) {
    if (view.isShown() && match.test(view)) return view;
    if (view instanceof ViewGroup) {
      ViewGroup group = (ViewGroup) view;
      for (int i = 0; i < group.getChildCount(); i++) {
        View found = find(group.getChildAt(i), match);
        if (found != null) return found;
      }
    }
    return null;
  }
}
