package be.hershalpandya.appforkids;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertTrue;

import android.content.Context;
import android.view.View;
import android.view.ViewGroup;
import android.widget.TextView;
import java.util.HashSet;
import java.util.List;
import java.util.Set;
import org.junit.Test;
import org.junit.runner.RunWith;
import org.robolectric.Robolectric;
import org.robolectric.RobolectricTestRunner;
import org.robolectric.RuntimeEnvironment;
import org.robolectric.annotation.Config;

/**
 * Checks that every shipped and testOnly app starts with a usable generated profile and bundled
 * catalogue. It does not assume a language, so it runs for each app's variant, not only the French
 * Petits Pas screens.
 */
@RunWith(RobolectricTestRunner.class)
@Config(sdk = 35)
public final class ShippedAppSmokeTest {
  @Test
  public void profileHasConsistentFields() {
    assertFalse(AppProfile.ID.isEmpty());
    assertTrue(AppProfile.APPLICATION_ID.startsWith("be.hershalpandya.appforkids"));
    assertTrue(AppProfile.LOCALE, AppProfile.LOCALE.matches("[a-z]{2,3}(-[A-Z]{2})?"));
    assertFalse(AppProfile.SCHOOL_SYSTEM.isEmpty());
    assertFalse(AppProfile.GRADES.isEmpty());
    assertEquals(AppProfile.GRADES.size(), new HashSet<>(AppProfile.GRADES).size());
    for (String grade : AppProfile.GRADES) {
      assertFalse(grade.trim().isEmpty());
    }
    assertFalse(AppProfile.VOCABULARY_VERSIONS.isEmpty());
    int previous = 0;
    for (int version : AppProfile.VOCABULARY_VERSIONS) {
      assertTrue("versions ascend", version > previous);
      previous = version;
    }
  }

  @Test
  public void appNameIsSet() {
    Context context = RuntimeEnvironment.getApplication();
    assertFalse(context.getString(R.string.app_name).trim().isEmpty());
  }

  @Test
  public void appStartsWithItsCatalogue() {
    MainActivity activity = Robolectric.buildActivity(MainActivity.class).setup().get();
    assertFalse(activity.games().isEmpty());
    View screen = activity.getWindow().getDecorView();
    assertFalse(shows(screen, activity.getString(R.string.games_unavailable)));
    // The preview opens its catalogue; a release first asks who plays.
    if (!BuildConfig.PREVIEW) {
      assertTrue(shows(screen, activity.getString(R.string.who_plays)));
    }
  }

  private static boolean shows(View view, String text) {
    if (view instanceof TextView label && label.getText().toString().equals(text)) return true;
    if (view instanceof ViewGroup group) {
      for (int index = 0; index < group.getChildCount(); index++) {
        if (shows(group.getChildAt(index), text)) return true;
      }
    }
    return false;
  }

  @Test
  public void bundledCatalogueLoadsWithTitlesAndUniqueIds() throws Exception {
    Context context = RuntimeEnvironment.getApplication();
    List<GameDefinition> games = GameDefinition.loadCatalogue(context);
    assertFalse("catalogue is empty", games.isEmpty());
    Set<String> ids = new HashSet<>();
    for (GameDefinition game : games) {
      assertFalse(game.id.trim().isEmpty());
      assertTrue("duplicate id " + game.id, ids.add(game.id));
      assertFalse("no title for " + game.id, game.title.trim().isEmpty());
    }
  }
}
