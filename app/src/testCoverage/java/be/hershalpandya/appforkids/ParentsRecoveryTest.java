package be.hershalpandya.appforkids;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertTrue;

import android.content.Context;
import android.content.SharedPreferences;
import java.util.List;
import org.json.JSONArray;
import org.json.JSONObject;
import org.junit.Rule;
import org.junit.Test;
import org.junit.runner.RunWith;
import org.robolectric.RobolectricTestRunner;
import org.robolectric.RuntimeEnvironment;
import org.robolectric.annotation.Config;
import org.robolectric.annotation.GraphicsMode;

/**
 * Covers legacy store migration in MainActivity and Screen.PARENTS recovery/previous-revision UI.
 */
@RunWith(RobolectricTestRunner.class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(sdk = 35)
public final class ParentsRecoveryTest {
  @Rule public final TestHooks hooks = new TestHooks();

  @Test
  public void mainActivityMigratesLegacyPreferencesOnLaunch() throws Exception {
    Context context = RuntimeEnvironment.getApplication();
    context.getSharedPreferences("appforkids", Context.MODE_PRIVATE).edit().clear().commit();
    SharedPreferences legacy = context.getSharedPreferences("MainActivity", Context.MODE_PRIVATE);
    legacy
        .edit()
        .clear()
        .putString(
            "children",
            new JSONArray().put(new JSONObject().put("id", "c1").put("name", "Zoe")).toString())
        .commit();

    AppScreens app = new AppScreens(Device.TABLET_100).launch();

    assertTrue(app.visibleTexts().toString(), app.hasText("Zoe"));
    SharedPreferences appStore = context.getSharedPreferences("appforkids", Context.MODE_PRIVATE);
    assertEquals(1, appStore.getInt("schemaVersion", 0));
    assertTrue(appStore.getString("children", "").contains("Zoe"));
  }

  private static void seedZoeAppStore(Context context, String results, String progress)
      throws Exception {
    SharedPreferences.Editor editor =
        context
            .getSharedPreferences("appforkids", Context.MODE_PRIVATE)
            .edit()
            .clear()
            .putInt("schemaVersion", 1)
            .putString(
                "children",
                new JSONArray()
                    .put(new JSONObject().put("id", "c1").put("name", "Zoe"))
                    .toString());
    if (results != null) editor.putString("results", results);
    if (progress != null) editor.putString("progress", progress);
    editor.commit();
  }

  @Test
  public void parentsScreenShowsRecoveryButtonAndUnreadableResultsMessageAndRepairs()
      throws Exception {
    Context context = RuntimeEnvironment.getApplication();
    seedZoeAppStore(context, "{broken", null);

    AppScreens app = new AppScreens(Device.TABLET_100).launch();
    app.tap("Espace parents").passParentCheck();

    assertTrue(app.visibleTexts().toString(), app.hasText("Réparer les données endommagées"));
    assertTrue(
        app.visibleTexts().toString(),
        app.hasText("Impossible de lire les résultats enregistrés."));
    assertFalse(app.visibleTexts().toString(), app.hasText("Aucune partie commencée."));

    app.tap("Réparer les données endommagées").passParentCheck().confirmDialog();

    assertFalse(app.visibleTexts().toString(), app.hasText("Réparer les données endommagées"));
    assertFalse(
        app.visibleTexts().toString(),
        app.hasText("Impossible de lire les résultats enregistrés."));
    assertTrue(app.visibleTexts().toString(), app.hasText("Aucune partie commencée."));
  }

  @Test
  public void parentsScreenShowsRecoveryButtonWhenOnlyProgressIsDamaged() throws Exception {
    Context context = RuntimeEnvironment.getApplication();
    String damagedProgress =
        new JSONObject()
            .put("c1", new JSONObject().put("other", new JSONObject().put("type", "FUTURE")))
            .toString();
    seedZoeAppStore(context, null, damagedProgress);

    AppScreens app = new AppScreens(Device.TABLET_100).launch();
    app.tap("Espace parents").passParentCheck();

    assertTrue(app.visibleTexts().toString(), app.hasText("Réparer les données endommagées"));
    assertTrue(app.visibleTexts().toString(), app.hasText("Aucune partie commencée."));
  }

  @Test
  public void parentsScreenListsPreviousRevisionGamesInsteadOfNoGamesStarted() throws Exception {
    Context context = RuntimeEnvironment.getApplication();
    List<GameDefinition> catalogue = GameDefinition.loadCatalogue(context);
    GameDefinition stars =
        catalogue.stream()
            .filter(entry -> entry.id.equals("compter-les-etoiles"))
            .findFirst()
            .orElseThrow();
    int differentRevision = stars.revision == 1 ? 2 : stars.revision - 1;
    String resultsJson =
        new JSONObject()
            .put(
                "c1",
                new JSONObject()
                    .put(
                        stars.id,
                        new JSONObject()
                            .put("revision", differentRevision)
                            .put("count", 3)
                            .put("score", 6)
                            .put("maximum", 6)))
            .toString();

    seedZoeAppStore(context, resultsJson, null);

    AppScreens app = new AppScreens(Device.TABLET_100).launch();
    app.tap("Espace parents").passParentCheck();

    assertFalse(app.visibleTexts().toString(), app.hasText("Aucune partie commencée."));
    assertTrue(app.visibleTexts().toString(), app.hasText(stars.title));
    assertTrue(app.visibleTexts().toString(), app.hasText("★ Ancienne version terminée"));
  }

  @Test
  public void parentsScreenShowsInProgressAlongsideUnreadableResults() throws Exception {
    Context context = RuntimeEnvironment.getApplication();
    GameDefinition stars =
        GameDefinition.loadCatalogue(context).stream()
            .filter(entry -> entry.id.equals("compter-les-etoiles"))
            .findFirst()
            .orElseThrow();
    ExerciseProgress saved = Round.start(stars).progress();
    String progressJson =
        new JSONObject().put("c1", new JSONObject().put(stars.id, saved.toJson())).toString();

    seedZoeAppStore(context, "{broken", progressJson);

    AppScreens app = new AppScreens(Device.TABLET_100).launch();
    app.tap("Espace parents").passParentCheck();

    assertTrue(
        app.visibleTexts().toString(),
        app.hasText("Impossible de lire les résultats enregistrés."));
    assertTrue(app.visibleTexts().toString(), app.hasText(stars.title));
    assertTrue(app.visibleTexts().toString(), app.hasText("En cours\u00A0: 0/6 · 0/3 éléments"));
    assertFalse(app.visibleTexts().toString(), app.hasText("Aucune partie commencée."));
  }
}
