package be.hershalpandya.appforkids;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertNotNull;
import static org.junit.Assert.assertNull;
import static org.junit.Assert.assertTrue;

import android.content.Context;
import android.content.SharedPreferences;
import java.util.List;
import org.json.JSONArray;
import org.json.JSONObject;
import org.junit.Before;
import org.junit.Test;
import org.junit.runner.RunWith;
import org.robolectric.RobolectricTestRunner;
import org.robolectric.RuntimeEnvironment;
import org.robolectric.annotation.Config;

/** Storage migration, schema versioning, profile lifecycle, and snapshot consistency. */
@RunWith(RobolectricTestRunner.class)
@Config(sdk = 35)
public final class LocalDataTest {
  private static final ExerciseProgress SAVED_PLACE =
      ExerciseProgress.questions(1, 0, GameRound.Feedback.NONE, List.of(0, 0, 0));

  private Context context;
  private SharedPreferences appStore;
  private SharedPreferences legacyStore;

  @Before
  public void clearStores() {
    context = RuntimeEnvironment.getApplication();
    appStore = context.getSharedPreferences("appforkids", Context.MODE_PRIVATE);
    legacyStore = context.getSharedPreferences("MainActivity", Context.MODE_PRIVATE);
    appStore.edit().clear().commit();
    legacyStore.edit().clear().commit();
    context
        .getSharedPreferences("be.hershalpandya.appforkids.MainActivity", Context.MODE_PRIVATE)
        .edit()
        .clear()
        .commit();
  }

  @Test
  public void opensNamedStoreAndMigratesLegacyPreferencesOnce() throws Exception {
    String childrenJson =
        new JSONArray().put(new JSONObject().put("id", "c1").put("name", "Zoe")).toString();
    String resultsJson =
        new JSONObject()
            .put(
                "c1",
                new JSONObject()
                    .put(
                        "stars",
                        new JSONObject()
                            .put("revision", 1)
                            .put("count", 3)
                            .put("score", 6)
                            .put("maximum", 6)))
            .toString();
    String progressJson =
        new JSONObject().put("c1", new JSONObject().put("other", SAVED_PLACE.toJson())).toString();
    legacyStore
        .edit()
        .putString("children", childrenJson)
        .putString("results", resultsJson)
        .putString("progress", progressJson)
        .putBoolean("automaticAudio", false)
        .commit();

    LocalData data = LocalData.open(context);
    data.loadChildren();

    assertEquals(1, appStore.getInt("schemaVersion", 0));
    assertEquals(1, data.children().size());
    assertEquals("Zoe", data.children().get(0).name);
    assertEquals(6, data.result(data.children().get(0), "stars", 1).score);
    assertNotNull(data.progress(data.children().get(0), "other"));
    assertFalse(data.automaticAudioEnabled());
    assertEquals(childrenJson, legacyStore.getString("children", ""));

    // Once schemaVersion >= 1 is committed, later changes in legacy MainActivity are ignored.
    legacyStore.edit().putString("children", "[]").putBoolean("automaticAudio", true).commit();
    LocalData reopened = LocalData.open(context);
    reopened.loadChildren();
    assertEquals(1, reopened.children().size());
    assertEquals("Zoe", reopened.children().get(0).name);
    assertFalse(reopened.automaticAudioEnabled());
  }

  @Test
  public void migrationPreservesExistingKeysInAppStoreAndSupportsQualifiedLegacyName()
      throws Exception {
    String existingChildren =
        new JSONArray().put(new JSONObject().put("id", "a1").put("name", "Alice")).toString();
    String legacyChildren =
        new JSONArray().put(new JSONObject().put("id", "b1").put("name", "Bob")).toString();
    String qualifiedResults =
        new JSONObject()
            .put(
                "a1",
                new JSONObject().put("g", new JSONObject().put("revision", 1).put("count", 2)))
            .toString();

    appStore.edit().putString("children", existingChildren).commit();
    legacyStore
        .edit()
        .putString("children", legacyChildren)
        .putBoolean("automaticAudio", false)
        .commit();
    context
        .getSharedPreferences("be.hershalpandya.appforkids.MainActivity", Context.MODE_PRIVATE)
        .edit()
        .putString("results", qualifiedResults)
        .commit();

    LocalData data = LocalData.open(context);
    data.loadChildren();

    assertEquals(1, appStore.getInt("schemaVersion", 0));
    assertEquals(1, data.children().size());
    assertEquals("Alice", data.children().get(0).name);
    assertFalse(data.automaticAudioEnabled());
    assertEquals(LocalData.ResultStatus.CURRENT, data.resultStatus(data.children().get(0), "g", 1));
  }

  @Test
  public void profileLifecycleValidationDuplicateDeleteAndDamagedRecovery() {
    LocalData data = LocalData.open(context);
    data.loadChildren();

    assertEquals(LocalData.AddResult.INVALID, data.addChild("   "));
    assertEquals(LocalData.AddResult.INVALID, data.addChild("a".repeat(41)));
    assertEquals(LocalData.AddResult.INVALID, data.addChild("Zoe\nName"));
    assertEquals(LocalData.AddResult.ADDED, data.addChild("  Zoe  "));
    assertEquals(LocalData.AddResult.DUPLICATE, data.addChild("zoe"));
    assertEquals(LocalData.AddResult.ADDED, data.addChild("Noah"));

    LocalData.Child zoe = data.children().get(0);
    LocalData.Child noah = data.children().get(1);
    assertEquals("Zoe", zoe.name);
    assertTrue(data.finishRound(zoe, "g1", 1, 3, 5, 6));
    assertTrue(data.saveProgress(zoe, "g2", SAVED_PLACE));
    assertTrue(data.finishRound(noah, "g1", 1, 3, 6, 6));

    assertEquals(LocalData.DeleteResult.DELETED, data.deleteChild(zoe));
    assertEquals(1, data.children().size());
    assertEquals("Noah", data.children().get(0).name);
    assertEquals(LocalData.ResultStatus.NONE, data.resultStatus(zoe, "g1", 1));
    assertTrue(data.progressFor(zoe).isEmpty());
    assertEquals(6, data.result(noah, "g1", 1).score);

    // Corrupt profiles JSON; loadChildren marks profiles damaged without wiping results yet.
    appStore.edit().putString("children", "{damaged").commit();
    data.loadChildren();
    assertTrue(data.profilesDamaged());
    assertTrue(data.children().isEmpty());

    assertTrue(data.eraseDamagedProfiles());
    assertFalse(data.profilesDamaged());
    assertTrue(data.children().isEmpty());
    assertEquals(LocalData.ResultStatus.NONE, data.resultStatus(noah, "g1", 1));
  }

  @Test
  public void cachedSnapshotsStayConsistentAcrossWritesAndReloads() {
    LocalData data = LocalData.open(context);
    data.loadChildren();
    assertEquals(LocalData.AddResult.ADDED, data.addChild("Zoe"));
    assertEquals(LocalData.AddResult.ADDED, data.addChild("Noah"));
    LocalData.Child zoe = data.children().get(0);
    LocalData.Child noah = data.children().get(1);

    // Unscored / scored results, previous revision, and in-progress updates.
    assertTrue(data.resultsReadable());
    assertTrue(data.progressReadable());
    assertEquals(LocalData.ResultStatus.NONE, data.resultStatus(zoe, "stars", 1));

    assertTrue(data.saveProgress(zoe, "stars", SAVED_PLACE));
    assertNotNull(data.progress(zoe, "stars"));
    assertEquals(1, data.progressFor(zoe).size());

    assertTrue(data.finishRound(zoe, "stars", 1, 3, 4, 6, 50));
    assertEquals(LocalData.ResultStatus.CURRENT, data.resultStatus(zoe, "stars", 1));
    assertEquals(4, data.result(zoe, "stars", 1).score);
    assertEquals(LocalData.ResultStatus.PREVIOUS, data.resultStatus(zoe, "stars", 2));
    assertEquals(null, data.result(zoe, "stars", 2));
    assertEquals(null, data.progress(zoe, "stars"));

    // A second game saved in progress gets dropped when marked stale.
    assertTrue(data.saveProgress(zoe, "stale", SAVED_PLACE));
    assertTrue(data.saveProgress(noah, "stars", SAVED_PLACE));
    data.dropStaleProgress(java.util.Map.of("stars", 1));
    assertEquals(null, data.progress(zoe, "stale"));
    assertNotNull(data.progress(noah, "stars"));

    // Resetting one child clears only that child's cached results and progress.
    assertTrue(data.finishRound(noah, "stars", 1, 3, 6, 6, 30));
    assertTrue(data.resetResults(zoe));
    assertEquals(LocalData.ResultStatus.NONE, data.resultStatus(zoe, "stars", 1));
    assertEquals(LocalData.ResultStatus.CURRENT, data.resultStatus(noah, "stars", 1));
    assertEquals(6, data.result(noah, "stars", 1).score);

    // Reopening from the same SharedPreferences reflects all persisted writes.
    LocalData reopened = LocalData.open(context);
    reopened.loadChildren();
    assertEquals(6, reopened.result(noah, "stars", 1).score);
    assertEquals(LocalData.ResultStatus.NONE, reopened.resultStatus(zoe, "stars", 1));
  }

  @Test
  public void damagedResultsBlockWritesUntilRecoveredAndPreserveReadableEntries() throws Exception {
    LocalData data = LocalData.open(context);
    data.loadChildren();
    assertEquals(LocalData.AddResult.ADDED, data.addChild("Zoe"));
    LocalData.Child zoe = data.children().get(0);

    String partiallyDamaged =
        new JSONObject()
            .put(
                "z1",
                new JSONObject().put("stars", new JSONObject().put("revision", 1).put("count", 3)))
            .put(
                zoe.id,
                new JSONObject().put("valid", new JSONObject().put("revision", 1).put("count", 3)))
            .put("bad", "not-an-object")
            .toString();
    appStore.edit().putString("results", partiallyDamaged).commit();

    assertFalse(data.resultsReadable());
    assertEquals(LocalData.ResultStatus.UNREADABLE, data.resultStatus(zoe, "valid", 1));
    assertEquals(LocalData.DeleteResult.UNREADABLE, data.deleteChild(zoe));
    assertFalse(data.finishRound(zoe, "valid", 1, 3, 6, 6));
    assertFalse(data.resetResults(zoe));

    LocalData.Recovery recovery = data.prepareRecovery();
    assertFalse(recovery.unreadable);
    assertTrue(data.recoverResults(recovery));
    assertTrue(data.resultsReadable());
    assertEquals(LocalData.ResultStatus.CURRENT, data.resultStatus(zoe, "valid", 1));
    assertFalse(data.result(zoe, "valid", 1).scored);
  }

  @Test
  public void childAvatarsMigratePersistAndIgnoreUnknownValues() throws Exception {
    String existing =
        new JSONArray()
            .put(new JSONObject().put("id", "c1").put("name", "Léa"))
            .put(new JSONObject().put("id", "c2").put("name", "Noé").put("avatar", "unknown-id"))
            .toString();
    appStore.edit().putInt("schemaVersion", 1).putString("children", existing).commit();

    LocalData data = LocalData.open(context);
    data.loadChildren();

    assertFalse(data.profilesDamaged());
    assertEquals(2, data.children().size());
    assertNull(data.children().get(0).avatar);
    assertNull(data.children().get(1).avatar);

    LocalData.Child lea = data.childById("c1");
    assertNotNull(lea);
    assertFalse(data.setChildAvatar(lea, "not-a-real-avatar"));
    assertNull(data.childById("c1").avatar);

    assertTrue(data.setChildAvatar(lea, "fox"));
    assertEquals("fox", data.childById("c1").avatar);

    LocalData reopened = LocalData.open(context);
    reopened.loadChildren();
    assertEquals("fox", reopened.childById("c1").avatar);
    assertNull(reopened.childById("c2").avatar);

    assertTrue(reopened.setChildAvatar(reopened.childById("c1"), null));
    assertNull(reopened.childById("c1").avatar);
  }

  @Test
  public void softSoundsDefaultOnPersistAcrossReopenAndAreIndependent() {
    LocalData data = LocalData.open(context);
    assertTrue(data.softSoundsEnabled());
    assertTrue(data.automaticAudioEnabled());
    assertTrue(data.speakerWaitEnabled());

    data.setSoftSoundsEnabled(false);
    assertFalse(data.softSoundsEnabled());
    assertTrue(data.automaticAudioEnabled());
    assertTrue(data.speakerWaitEnabled());

    LocalData reopened = LocalData.open(context);
    assertFalse(reopened.softSoundsEnabled());
    assertTrue(reopened.automaticAudioEnabled());
    assertTrue(reopened.speakerWaitEnabled());
  }
}
