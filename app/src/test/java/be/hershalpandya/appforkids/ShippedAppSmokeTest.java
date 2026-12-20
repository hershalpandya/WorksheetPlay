package be.hershalpandya.appforkids;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertTrue;

import android.content.Context;
import java.util.HashSet;
import java.util.List;
import java.util.Set;
import org.junit.Test;
import org.junit.runner.RunWith;
import org.robolectric.RobolectricTestRunner;
import org.robolectric.RuntimeEnvironment;
import org.robolectric.annotation.Config;

/**
 * Checks that every shipped app's generated profile and bundled catalogue are usable. It does not
 * assume a language, so it runs for each app's variant, not only the French Petits Pas screens.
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
