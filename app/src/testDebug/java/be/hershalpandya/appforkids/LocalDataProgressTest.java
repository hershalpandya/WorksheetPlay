package be.hershalpandya.appforkids;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertNotNull;
import static org.junit.Assert.assertNull;
import static org.junit.Assert.assertTrue;

import android.content.Context;
import android.content.SharedPreferences;
import java.util.List;
import java.util.Map;
import org.json.JSONObject;
import org.junit.Before;
import org.junit.Test;
import org.junit.runner.RunWith;
import org.robolectric.RobolectricTestRunner;
import org.robolectric.RuntimeEnvironment;
import org.robolectric.annotation.Config;

/** A saved place is a convenience: one unreadable entry must not stop play or results (#92). */
@RunWith(RobolectricTestRunner.class)
@Config(sdk = 35)
public final class LocalDataProgressTest {
  private static final LocalData.Child ZOE = new LocalData.Child("z", "Zoe");
  private static final ExerciseProgress FIRST_QUESTION =
      ExerciseProgress.questions(1, 0, GameRound.Feedback.NONE, List.of(0, 0, 0));

  private SharedPreferences preferences;
  private LocalData data;

  @Before
  public void openStore() {
    preferences =
        RuntimeEnvironment.getApplication().getSharedPreferences("test", Context.MODE_PRIVATE);
    preferences.edit().clear().commit();
    data = new LocalData(preferences);
  }

  @Test
  public void anUnreadableEntryIsKeptForRepairWithoutBlockingPlay() throws Exception {
    JSONObject future =
        new JSONObject(FIRST_QUESTION.toJson().toString()).put("type", "FROM_A_NEWER_BUILD");
    String damaged = new JSONObject().put("z", new JSONObject().put("other", future)).toString();
    preferences.edit().putString("progress", damaged).commit();

    assertFalse(data.progressReadable());
    assertTrue(data.saveProgress(ZOE, "game", FIRST_QUESTION));
    assertNotNull(data.progress(ZOE, "game"));
    assertTrue(data.finishRound(ZOE, "game", 1, 3, 6, 6));
    assertNull(data.progress(ZOE, "game"));
    assertTrue(data.resetResults(new LocalData.Child("y", "Yan")));

    // Only the parent's repair, which warns that unreadable data is lost, removes the entry.
    assertFalse(data.progressReadable());
    assertTrue(preferences.getString("progress", "").contains("FROM_A_NEWER_BUILD"));
    LocalData.Recovery recovery = data.prepareRecovery();
    assertTrue(recovery.progressUnreadable);
    assertTrue(data.recoverResults(recovery));
    assertTrue(data.progressReadable());
  }

  @Test
  public void placesInRemovedGamesOrOlderRevisionsAreForgotten() {
    assertTrue(data.saveProgress(ZOE, "current", FIRST_QUESTION));
    assertTrue(data.saveProgress(ZOE, "revised", FIRST_QUESTION));
    assertTrue(data.saveProgress(ZOE, "removed", FIRST_QUESTION));

    data.dropStaleProgress(Map.of("current", 1, "revised", 2));

    assertNotNull(data.progress(ZOE, "current"));
    assertNull(data.progress(ZOE, "revised"));
    assertNull(data.progress(ZOE, "removed"));
    assertEquals(1, data.progress(ZOE, "current").revision);
  }

  @Test
  public void archivedPlacesSurviveAnUpdateAndResumeTheOriginalRound() throws Exception {
    Context context = RuntimeEnvironment.getApplication();
    GameDefinition.Archives archives = GameDefinition.loadArchives(context);
    GameDefinition old = archives.get("conjugaison-4-retrouve-l-infinitif", 6);
    Round started = Round.start(old);
    ExerciseProgress saved = started.progress().withSeconds(42);
    assertTrue(data.saveProgress(ZOE, old.id, saved));
    assertTrue(data.saveProgress(ZOE, "removed", FIRST_QUESTION));

    data.dropStaleProgress(Map.of(old.id, 7), archives);

    ExerciseProgress restored = data.progress(ZOE, old.id);
    assertNotNull(restored);
    assertEquals(42, restored.seconds);
    assertEquals(saved.variants, restored.variants);
    assertNotNull(Round.resume(old, restored));
    assertNull(data.progress(ZOE, "removed"));
  }

  @Test
  public void savedPlayTimeSurvivesAReload() {
    assertTrue(data.saveProgress(ZOE, "game", FIRST_QUESTION.withSeconds(75)));
    assertEquals(75, data.progress(ZOE, "game").seconds);
    assertEquals(0, FIRST_QUESTION.seconds);
  }

  @Test
  public void finishingAnArchivedRoundDoesNotReplaceANewerResult() {
    assertTrue(data.finishRound(ZOE, "game", 2, 3, 5, 6, 90));
    assertTrue(data.saveProgress(ZOE, "game", FIRST_QUESTION));
    assertTrue(data.finishRound(ZOE, "game", 1, 3, 6, 6, 30));
    assertEquals(5, data.result(ZOE, "game", 2).score);
    assertNull(data.progress(ZOE, "game"));
  }

  @Test
  public void aNegativePlayTimeMakesTheEntryUnreadable() throws Exception {
    JSONObject bad = new JSONObject(FIRST_QUESTION.toJson().toString()).put("seconds", -3);
    preferences
        .edit()
        .putString("progress", new JSONObject().put("z", new JSONObject().put("g", bad)).toString())
        .commit();
    assertNull(data.progress(ZOE, "g"));
  }

  @Test
  public void theBestResultKeepsTheTimeOfThatGame() {
    assertTrue(data.finishRound(ZOE, "game", 1, 3, 4, 6, 100));
    assertEquals(100, data.result(ZOE, "game", 1).seconds);

    // Lower score: neither the score nor the time changes.
    assertTrue(data.finishRound(ZOE, "game", 1, 3, 3, 6, 20));
    assertEquals(4, data.result(ZOE, "game", 1).score);
    assertEquals(100, data.result(ZOE, "game", 1).seconds);

    // Same score, faster: the time improves.
    assertTrue(data.finishRound(ZOE, "game", 1, 3, 4, 6, 60));
    assertEquals(60, data.result(ZOE, "game", 1).seconds);

    // Same score, slower: kept.
    assertTrue(data.finishRound(ZOE, "game", 1, 3, 4, 6, 90));
    assertEquals(60, data.result(ZOE, "game", 1).seconds);

    // Higher score: replaces, even if slower.
    assertTrue(data.finishRound(ZOE, "game", 1, 3, 6, 6, 200));
    assertEquals(6, data.result(ZOE, "game", 1).score);
    assertEquals(200, data.result(ZOE, "game", 1).seconds);
  }

  @Test
  public void anUntimedResultGainsATimeFromAnEqualScore() {
    assertTrue(data.finishRound(ZOE, "game", 1, 3, 4, 6));
    assertEquals(0, data.result(ZOE, "game", 1).seconds);
    assertTrue(data.finishRound(ZOE, "game", 1, 3, 4, 6, 45));
    assertEquals(45, data.result(ZOE, "game", 1).seconds);
  }

  @Test
  public void firstAttemptRecordsCountAndHistory() {
    assertTrue(data.finishRound(ZOE, "game", 1, 3, 4, 6, 42, 1_700_000_000_000L));
    LocalData.Result result = data.result(ZOE, "game", 1);
    assertNotNull(result);
    assertEquals(1, result.attempts);
    assertEquals(1, result.history.size());
    LocalData.Attempt first = result.history.get(0);
    assertEquals(4, first.score);
    assertEquals(6, first.maximum);
    assertEquals(42, first.seconds);
    assertEquals(1_700_000_000_000L, first.completedAtMillis);
  }

  @Test
  public void replaysIncrementAttemptsAndPrependHistoryWithoutLosingBest() {
    assertTrue(data.finishRound(ZOE, "game", 1, 3, 4, 6, 100, 1000L));

    // Lower score keeps best score and time.
    assertTrue(data.finishRound(ZOE, "game", 1, 3, 2, 6, 25, 2000L));
    LocalData.Result afterLower = data.result(ZOE, "game", 1);
    assertEquals(4, afterLower.score);
    assertEquals(100, afterLower.seconds);
    assertEquals(2, afterLower.attempts);
    assertEquals(2, afterLower.history.size());
    assertEquals(2, afterLower.history.get(0).score);
    assertEquals(2000L, afterLower.history.get(0).completedAtMillis);
    assertEquals(4, afterLower.history.get(1).score);

    // Equal score, faster updates best time.
    assertTrue(data.finishRound(ZOE, "game", 1, 3, 4, 6, 60, 3000L));
    LocalData.Result afterFaster = data.result(ZOE, "game", 1);
    assertEquals(4, afterFaster.score);
    assertEquals(60, afterFaster.seconds);
    assertEquals(3, afterFaster.attempts);
    assertEquals(3, afterFaster.history.size());
    assertEquals(60, afterFaster.history.get(0).seconds);
    assertEquals(3000L, afterFaster.history.get(0).completedAtMillis);

    // Higher score updates best score and time even if slower.
    assertTrue(data.finishRound(ZOE, "game", 1, 3, 6, 6, 150, 4000L));
    LocalData.Result afterHigher = data.result(ZOE, "game", 1);
    assertEquals(6, afterHigher.score);
    assertEquals(150, afterHigher.seconds);
    assertEquals(4, afterHigher.attempts);
    assertEquals(4, afterHigher.history.size());
    assertEquals(6, afterHigher.history.get(0).score);
    assertEquals(150, afterHigher.history.get(0).seconds);
    assertEquals(4000L, afterHigher.history.get(0).completedAtMillis);
  }

  @Test
  public void attemptHistoryIsCappedWhileAttemptCountKeepsGrowing() {
    for (int i = 1; i <= 25; i++) {
      assertTrue(data.finishRound(ZOE, "game", 1, 3, i % 7, 6, 10 + i, 1000L * i));
    }
    LocalData.Result result = data.result(ZOE, "game", 1);
    assertEquals(25, result.attempts);
    assertEquals(LocalData.MAX_ATTEMPT_HISTORY, result.history.size());
    assertEquals(25_000L, result.history.get(0).completedAtMillis);
    assertEquals(6_000L, result.history.get(LocalData.MAX_ATTEMPT_HISTORY - 1).completedAtMillis);
  }

  @Test
  public void legacyResultWithoutAttemptsOrHistoryParsesAndNextFinishCountsTwo() throws Exception {
    JSONObject legacy =
        new JSONObject().put("revision", 1).put("count", 3).put("score", 4).put("maximum", 6);
    preferences
        .edit()
        .putString(
            "results", new JSONObject().put("z", new JSONObject().put("game", legacy)).toString())
        .commit();

    assertTrue(data.resultsReadable());
    LocalData.Result parsed = data.result(ZOE, "game", 1);
    assertNotNull(parsed);
    assertEquals(1, parsed.attempts);
    assertTrue(parsed.history.isEmpty());

    assertTrue(data.finishRound(ZOE, "game", 1, 3, 5, 6, 33, 5000L));
    LocalData.Result updated = data.result(ZOE, "game", 1);
    assertEquals(2, updated.attempts);
    assertEquals(1, updated.history.size());
    assertEquals(5, updated.history.get(0).score);
    assertEquals(33, updated.history.get(0).seconds);
    assertEquals(5000L, updated.history.get(0).completedAtMillis);
  }

  @Test
  public void corruptAttemptsOrHistoryMarkResultsUnreadableAndAreSkippedByRecovery()
      throws Exception {
    List<JSONObject> invalidEntries =
        List.of(
            new JSONObject()
                .put("revision", 1)
                .put("count", 3)
                .put("score", 4)
                .put("maximum", 6)
                .put("attempts", 0),
            new JSONObject()
                .put("revision", 1)
                .put("count", 3)
                .put("score", 4)
                .put("maximum", 6)
                .put("attempts", -1),
            new JSONObject()
                .put("revision", 1)
                .put("count", 3)
                .put("score", 4)
                .put("maximum", 6)
                .put("attempts", "2"),
            new JSONObject()
                .put("revision", 1)
                .put("count", 3)
                .put("score", 4)
                .put("maximum", 6)
                .put("history", "not-an-array"),
            new JSONObject()
                .put("revision", 1)
                .put("count", 3)
                .put("score", 4)
                .put("maximum", 6)
                .put(
                    "history",
                    new org.json.JSONArray()
                        .put(new JSONObject().put("score", 7).put("maximum", 6))),
            new JSONObject()
                .put("revision", 1)
                .put("count", 3)
                .put("score", 4)
                .put("maximum", 6)
                .put(
                    "history",
                    new org.json.JSONArray()
                        .put(
                            new JSONObject().put("score", 4).put("maximum", 6).put("seconds", -1))),
            new JSONObject()
                .put("revision", 1)
                .put("count", 3)
                .put("score", 4)
                .put("maximum", 6)
                .put(
                    "history",
                    new org.json.JSONArray()
                        .put(
                            new JSONObject()
                                .put("score", 4)
                                .put("maximum", 6)
                                .put("completedAt", -5L))));

    for (JSONObject bad : invalidEntries) {
      JSONObject good =
          new JSONObject().put("revision", 1).put("count", 3).put("score", 4).put("maximum", 6);
      JSONObject games = new JSONObject().put("bad", bad).put("good", good);
      preferences.edit().putString("results", new JSONObject().put("z", games).toString()).commit();

      assertFalse(data.resultsReadable());
      LocalData.Recovery recovery = data.prepareRecovery();
      assertTrue(data.recoverResults(recovery));
      assertTrue(data.resultsReadable());
      assertNull(data.result(ZOE, "bad", 1));
      assertNotNull(data.result(ZOE, "good", 1));
    }
  }

  @Test
  public void finishingAnOlderRevisionLeavesNewerRevisionAttemptsAndHistoryUntouched() {
    assertTrue(data.finishRound(ZOE, "game", 2, 3, 5, 6, 90, 2000L));
    assertTrue(data.finishRound(ZOE, "game", 1, 3, 6, 6, 30, 3000L));

    LocalData.Result newer = data.result(ZOE, "game", 2);
    assertNotNull(newer);
    assertEquals(5, newer.score);
    assertEquals(1, newer.attempts);
    assertEquals(1, newer.history.size());
    assertEquals(2000L, newer.history.get(0).completedAtMillis);
  }
}
