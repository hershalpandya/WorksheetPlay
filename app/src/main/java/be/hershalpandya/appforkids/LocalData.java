package be.hershalpandya.appforkids;

import android.content.Context;
import android.content.SharedPreferences;
import android.util.Log;
import java.util.ArrayList;
import java.util.Collections;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.UUID;
import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

/** Profiles and completed results share one local store so deletion can commit atomically. */
final class LocalData {
  static final String PREFERENCES_NAME = "appforkids";
  static final String LEGACY_PREFERENCES_NAME = "MainActivity";
  static final String SCHEMA_VERSION = "schemaVersion";
  static final int CURRENT_SCHEMA_VERSION = 1;
  static final int MAX_ATTEMPT_HISTORY = 20;
  private static final String PROFILES = "children";
  private static final String RESULTS = "results";
  private static final String PROGRESS = "progress";
  private static final String AUTOMATIC_AUDIO = "automaticAudio";
  private static final String SPEAKER_WAIT = "speakerWait";
  private static final String SOFT_SOUNDS = "softSounds";
  private final SharedPreferences preferences;
  private final List<Child> children = new ArrayList<>();
  private boolean profilesDamaged;
  private final SnapshotCache<ResultsSnapshot> resultsCache = new SnapshotCache<>();
  private final SnapshotCache<ProgressSnapshot> progressCache = new SnapshotCache<>();

  static final class Child {
    final String id, name, avatar;

    Child(String id, String name) {
      this(id, name, null);
    }

    Child(String id, String name, String avatar) {
      this.id = id;
      this.name = name;
      this.avatar = avatar;
    }
  }

  enum AddResult {
    ADDED,
    INVALID,
    DUPLICATE,
    FAILED
  }

  enum DeleteResult {
    DELETED,
    UNREADABLE,
    FAILED
  }

  enum ResultStatus {
    NONE,
    CURRENT,
    PREVIOUS,
    UNREADABLE
  }

  static final class Attempt {
    final int score, maximum, seconds;
    final long completedAtMillis;

    Attempt(int score, int maximum, int seconds, long completedAtMillis) {
      this.score = score;
      this.maximum = maximum;
      this.seconds = seconds;
      this.completedAtMillis = completedAtMillis;
    }
  }

  static final class Result {
    final int revision, count, score, maximum;
    final boolean scored;

    /** Seconds the best game took; 0 when it was not timed. */
    final int seconds;

    /** Total completed plays of this revision (at least 1). */
    final int attempts;

    /** Most recent attempts, newest first, capped at {@link #MAX_ATTEMPT_HISTORY}. */
    final List<Attempt> history;

    Result(int revision, int count, int score, int maximum, boolean scored, int seconds) {
      this(revision, count, score, maximum, scored, seconds, 1, List.of());
    }

    Result(
        int revision,
        int count,
        int score,
        int maximum,
        boolean scored,
        int seconds,
        int attempts,
        List<Attempt> history) {
      this.revision = revision;
      this.count = count;
      this.score = score;
      this.maximum = maximum;
      this.scored = scored;
      this.seconds = seconds;
      this.attempts = attempts;
      this.history = history == null ? List.of() : List.copyOf(history);
    }
  }

  static final class Recovery {
    final boolean unreadable;
    final boolean progressUnreadable;
    private final JSONObject results;
    private final JSONObject progress;

    Recovery(
        boolean unreadable, boolean progressUnreadable, JSONObject results, JSONObject progress) {
      this.unreadable = unreadable;
      this.progressUnreadable = progressUnreadable;
      this.results = results;
      this.progress = progress;
    }
  }

  LocalData(SharedPreferences preferences) {
    this.preferences = preferences;
  }

  /**
   * Opens the named app store and runs a one-time lossless migration from legacy activity
   * preferences when {@code schemaVersion} is not yet current.
   */
  static LocalData open(Context context) {
    SharedPreferences preferences =
        context.getSharedPreferences(PREFERENCES_NAME, Context.MODE_PRIVATE);
    migrateLegacyPreferences(context, preferences);
    return new LocalData(preferences);
  }

  private static void migrateLegacyPreferences(Context context, SharedPreferences preferences) {
    if (readSchemaVersion(preferences) >= CURRENT_SCHEMA_VERSION) return;
    SharedPreferences.Editor editor = preferences.edit();
    Set<String> copiedKeys = new HashSet<>();
    for (String legacyName : List.of(LEGACY_PREFERENCES_NAME, MainActivity.class.getName())) {
      SharedPreferences legacy = context.getSharedPreferences(legacyName, Context.MODE_PRIVATE);
      for (Map.Entry<String, ?> entry : legacy.getAll().entrySet()) {
        String key = entry.getKey();
        if (SCHEMA_VERSION.equals(key) || preferences.contains(key) || !copiedKeys.add(key)) {
          continue;
        }
        putPreference(editor, key, entry.getValue());
      }
    }
    editor.putInt(SCHEMA_VERSION, CURRENT_SCHEMA_VERSION);
    if (!editor.commit()) {
      Log.w("AppForKids", "Could not commit migrated preferences");
    }
  }

  private static int readSchemaVersion(SharedPreferences preferences) {
    try {
      return preferences.getInt(SCHEMA_VERSION, 0);
    } catch (ClassCastException error) {
      return 0;
    }
  }

  private static void putPreference(SharedPreferences.Editor editor, String key, Object value) {
    if (value instanceof String text) {
      editor.putString(key, text);
    } else if (value instanceof Boolean flag) {
      editor.putBoolean(key, flag);
    } else if (value instanceof Integer number) {
      editor.putInt(key, number);
    } else if (value instanceof Long number) {
      editor.putLong(key, number);
    } else if (value instanceof Float number) {
      editor.putFloat(key, number);
    } else if (value instanceof Set<?> rawSet) {
      Set<String> strings = new HashSet<>();
      for (Object item : rawSet) {
        if (!(item instanceof String text)) return;
        strings.add(text);
      }
      editor.putStringSet(key, strings);
    }
  }

  boolean automaticAudioEnabled() {
    return preferences.getBoolean(AUTOMATIC_AUDIO, true);
  }

  void setAutomaticAudioEnabled(boolean enabled) {
    preferences.edit().putBoolean(AUTOMATIC_AUDIO, enabled).apply();
  }

  /** Whether each 🔊 of a P3 or later game waits, so the child tries to read first. */
  boolean speakerWaitEnabled() {
    return preferences.getBoolean(SPEAKER_WAIT, true);
  }

  void setSpeakerWaitEnabled(boolean enabled) {
    preferences.edit().putBoolean(SPEAKER_WAIT, enabled).apply();
  }

  /** Whether soft tactile sound effects play for taps, right answers, pages and completion. */
  boolean softSoundsEnabled() {
    return preferences.getBoolean(SOFT_SOUNDS, true);
  }

  void setSoftSoundsEnabled(boolean enabled) {
    preferences.edit().putBoolean(SOFT_SOUNDS, enabled).apply();
  }

  List<Child> children() {
    return Collections.unmodifiableList(children);
  }

  Child childById(String id) {
    if (id == null) return null;
    for (Child child : children) {
      if (child.id.equals(id)) return child;
    }
    return null;
  }

  boolean profilesDamaged() {
    return profilesDamaged;
  }

  void loadChildren() {
    invalidateSnapshots();
    children.clear();
    profilesDamaged = false;
    try {
      JSONArray list = new JSONArray(preferences.getString(PROFILES, "[]"));
      for (int i = 0; i < list.length(); i++) {
        JSONObject item = list.getJSONObject(i);
        String id = item.getString("id"), name = item.getString("name");
        if (id.isEmpty() || name.isEmpty()) throw new JSONException("Invalid profile");
        for (Child existing : children) {
          if (existing.id.equals(id) || sameName(existing.name, name))
            throw new JSONException("Duplicate profile");
        }
        String rawAvatar = item.optString("avatar", "");
        String avatar = Avatars.byId(rawAvatar) != null ? rawAvatar : null;
        children.add(new Child(id, name, avatar));
      }
    } catch (JSONException | ClassCastException error) {
      children.clear();
      profilesDamaged = true;
    }
  }

  private static boolean sameName(String first, String second) {
    return first.toLowerCase(Locale.ROOT).equals(second.toLowerCase(Locale.ROOT));
  }

  AddResult addChild(String input) {
    String value = input.trim();
    if (value.isEmpty() || value.length() > 40) return AddResult.INVALID;
    for (int i = 0; i < value.length(); i++)
      if (Character.isISOControl(value.charAt(i))) return AddResult.INVALID;
    for (Child child : children) if (sameName(child.name, value)) return AddResult.DUPLICATE;
    List<Child> updated = new ArrayList<>(children);
    updated.add(new Child(UUID.randomUUID().toString(), value));
    return saveChildren(updated, null, null) ? AddResult.ADDED : AddResult.FAILED;
  }

  boolean setChildAvatar(Child child, String avatarId) {
    if (child == null) return false;
    if (avatarId != null && Avatars.byId(avatarId) == null) return false;
    List<Child> updated = new ArrayList<>(children);
    for (int i = 0; i < updated.size(); i++) {
      Child existing = updated.get(i);
      if (existing.id.equals(child.id)) {
        updated.set(i, new Child(existing.id, existing.name, avatarId));
        return saveChildren(updated, null, null);
      }
    }
    return false;
  }

  boolean eraseDamagedProfiles() {
    if (!saveChildren(new ArrayList<>(), new JSONObject(), new JSONObject())) return false;
    profilesDamaged = false;
    return true;
  }

  DeleteResult deleteChild(Child child) {
    JSONObject results = readResults();
    JSONObject progress = storedProgress();
    if (results == null) return DeleteResult.UNREADABLE;
    List<Child> updated = new ArrayList<>(children);
    updated.remove(child);
    results.remove(child.id);
    progress.remove(child.id);
    return saveChildren(updated, results, progress) ? DeleteResult.DELETED : DeleteResult.FAILED;
  }

  private boolean saveChildren(List<Child> updated, JSONObject results, JSONObject progress) {
    JSONArray list = new JSONArray();
    try {
      for (Child child : updated) {
        JSONObject item = new JSONObject();
        item.put("id", child.id);
        item.put("name", child.name);
        if (child.avatar != null) item.put("avatar", child.avatar);
        list.put(item);
      }
    } catch (JSONException error) {
      return false;
    }
    SharedPreferences.Editor editor = preferences.edit().putString(PROFILES, list.toString());
    if (results != null) editor.putString(RESULTS, results.toString());
    if (progress != null) editor.putString(PROGRESS, progress.toString());
    if (!editor.commit()) return false;
    children.clear();
    children.addAll(updated);
    if (results != null) resultsCache.invalidate();
    if (progress != null) progressCache.invalidate();
    return true;
  }

  private void invalidateSnapshots() {
    resultsCache.invalidate();
    progressCache.invalidate();
  }

  private boolean commitResultsAndProgress(JSONObject results, JSONObject progress) {
    if (!preferences
        .edit()
        .putString(RESULTS, results.toString())
        .putString(PROGRESS, progress.toString())
        .commit()) {
      return false;
    }
    invalidateSnapshots();
    return true;
  }

  private interface Parser<T> {
    T parse(String raw);
  }

  private static final class SnapshotCache<T> {
    private String raw;
    private T value;

    void invalidate() {
      raw = null;
      value = null;
    }

    T get(SharedPreferences preferences, String key, Parser<T> parser, T onCastError) {
      String current;
      try {
        current = preferences.getString(key, "{}");
      } catch (ClassCastException error) {
        invalidate();
        return onCastError;
      }
      if (value != null && current.equals(raw)) return value;
      T parsed = parser.parse(current);
      raw = current;
      value = parsed;
      return parsed;
    }
  }

  private static <T> T lookup(Map<String, Map<String, T>> byChild, String childId, String gameId) {
    Map<String, T> games = byChild.get(childId);
    return games == null ? null : games.get(gameId);
  }

  private static final class ResultsSnapshot {
    static final ResultsSnapshot UNREADABLE = new ResultsSnapshot(false, Map.of());

    private final boolean readable;
    private final Map<String, Map<String, Result>> byChild;

    ResultsSnapshot(boolean readable, Map<String, Map<String, Result>> byChild) {
      this.readable = readable;
      this.byChild = byChild;
    }

    boolean readable() {
      return readable;
    }

    Map<String, Map<String, Result>> byChild() {
      return byChild;
    }

    Result get(String childId, String gameId) {
      return lookup(byChild, childId, gameId);
    }
  }

  private static final class ProgressSnapshot {
    static final ProgressSnapshot UNREADABLE = new ProgressSnapshot(true, Map.of());

    private final boolean damaged;
    private final Map<String, Map<String, ExerciseProgress>> byChild;

    ProgressSnapshot(boolean damaged, Map<String, Map<String, ExerciseProgress>> byChild) {
      this.damaged = damaged;
      this.byChild = byChild;
    }

    boolean damaged() {
      return damaged;
    }

    Map<String, Map<String, ExerciseProgress>> byChild() {
      return byChild;
    }

    ExerciseProgress get(String childId, String gameId) {
      return lookup(byChild, childId, gameId);
    }

    Map<String, ExerciseProgress> forChild(String childId) {
      Map<String, ExerciseProgress> games = byChild.get(childId);
      return games == null ? Map.of() : games;
    }
  }

  private static Integer strictInt(JSONObject object, String key) throws JSONException {
    Object value = object.get(key);
    return value instanceof Integer number ? number : null;
  }

  private static Long strictLong(JSONObject object, String key) throws JSONException {
    Object value = object.get(key);
    if (value instanceof Integer number) return number.longValue();
    if (value instanceof Long number) return number;
    return null;
  }

  private static Result parseResult(JSONObject result) {
    if (result == null) return null;
    try {
      int revision = result.getInt("revision"), count = result.getInt("count");
      boolean hasScore = result.has("score"), hasMaximum = result.has("maximum");
      int seconds = result.optInt("seconds", 0);
      if (seconds < 0 || hasScore != hasMaximum || revision < 1 || count < 1) return null;
      int attempts = 1;
      if (result.has("attempts")) {
        Integer parsedAttempts = strictInt(result, "attempts");
        if (parsedAttempts == null || parsedAttempts < 1) return null;
        attempts = parsedAttempts;
      }
      List<Attempt> history = List.of();
      if (result.has("history")) {
        Object rawHistory = result.get("history");
        if (!(rawHistory instanceof JSONArray array) || array.length() > MAX_ATTEMPT_HISTORY) {
          return null;
        }
        List<Attempt> entries = new ArrayList<>(array.length());
        for (int i = 0; i < array.length(); i++) {
          Object item = array.get(i);
          if (!(item instanceof JSONObject entry)) return null;
          Integer entryScore = strictInt(entry, "score");
          Integer entryMaximum = strictInt(entry, "maximum");
          if (entryScore == null || entryMaximum == null) return null;
          int entrySeconds = 0;
          if (entry.has("seconds")) {
            Integer parsedSeconds = strictInt(entry, "seconds");
            if (parsedSeconds == null) return null;
            entrySeconds = parsedSeconds;
          }
          long completedAt = 0L;
          if (entry.has("completedAt")) {
            Long parsedCompletedAt = strictLong(entry, "completedAt");
            if (parsedCompletedAt == null) return null;
            completedAt = parsedCompletedAt;
          }
          if (entryMaximum < 2
              || entryScore < 0
              || entryScore > entryMaximum
              || entrySeconds < 0
              || completedAt < 0) {
            return null;
          }
          entries.add(new Attempt(entryScore, entryMaximum, entrySeconds, completedAt));
        }
        history = Collections.unmodifiableList(entries);
      }
      if (!hasScore) return new Result(revision, count, 0, 0, false, seconds, attempts, history);
      int score = result.getInt("score"), maximum = result.getInt("maximum");
      if (maximum < 2 || score < 0 || score > maximum) return null;
      return new Result(revision, count, score, maximum, true, seconds, attempts, history);
    } catch (JSONException error) {
      return null;
    }
  }

  private static boolean validGameResult(JSONObject result) {
    return parseResult(result) != null;
  }

  private ResultsSnapshot resultsSnapshot() {
    return resultsCache.get(
        preferences, RESULTS, LocalData::parseResultsSnapshot, ResultsSnapshot.UNREADABLE);
  }

  private static ResultsSnapshot parseResultsSnapshot(String raw) {
    try {
      JSONObject results = new JSONObject(raw);
      Map<String, Map<String, Result>> byChild = new HashMap<>();
      java.util.Iterator<String> ids = results.keys();
      while (ids.hasNext()) {
        String childId = ids.next();
        JSONObject games = results.optJSONObject(childId);
        if (games == null) return ResultsSnapshot.UNREADABLE;
        Map<String, Result> parsedGames = new HashMap<>();
        java.util.Iterator<String> gameIds = games.keys();
        while (gameIds.hasNext()) {
          String gameId = gameIds.next();
          Result parsed = parseResult(games.optJSONObject(gameId));
          if (parsed == null) return ResultsSnapshot.UNREADABLE;
          parsedGames.put(gameId, parsed);
        }
        byChild.put(childId, Collections.unmodifiableMap(parsedGames));
      }
      return new ResultsSnapshot(true, Collections.unmodifiableMap(byChild));
    } catch (JSONException error) {
      return ResultsSnapshot.UNREADABLE;
    }
  }

  private JSONObject readResults() {
    try {
      JSONObject results = new JSONObject(preferences.getString(RESULTS, "{}"));
      java.util.Iterator<String> ids = results.keys();
      while (ids.hasNext()) {
        JSONObject games = results.optJSONObject(ids.next());
        if (games == null) return null;
        java.util.Iterator<String> gameIds = games.keys();
        while (gameIds.hasNext())
          if (!validGameResult(games.optJSONObject(gameIds.next()))) return null;
      }
      return results;
    } catch (JSONException | ClassCastException error) {
      return null;
    }
  }

  /** Saved places are a convenience: an unreadable entry is skipped, never a reason to block. */
  private static final class ProgressScan {
    private final JSONObject readable;
    private final Map<String, Map<String, ExerciseProgress>> byChild;
    private final boolean damaged;

    ProgressScan(
        JSONObject readable, Map<String, Map<String, ExerciseProgress>> byChild, boolean damaged) {
      this.readable = readable;
      this.byChild = byChild;
      this.damaged = damaged;
    }

    JSONObject readable() {
      return readable;
    }

    Map<String, Map<String, ExerciseProgress>> byChild() {
      return byChild;
    }

    boolean damaged() {
      return damaged;
    }
  }

  private ProgressSnapshot progressSnapshot() {
    return progressCache.get(
        preferences, PROGRESS, LocalData::parseProgressSnapshot, ProgressSnapshot.UNREADABLE);
  }

  private static ProgressSnapshot parseProgressSnapshot(String raw) {
    ProgressScan scan = scanProgress(raw);
    return new ProgressSnapshot(scan.damaged(), scan.byChild());
  }

  private ProgressScan scanProgress() {
    try {
      return scanProgress(preferences.getString(PROGRESS, "{}"));
    } catch (ClassCastException error) {
      return new ProgressScan(new JSONObject(), Map.of(), true);
    }
  }

  private static ProgressScan scanProgress(String raw) {
    JSONObject stored;
    try {
      stored = new JSONObject(raw);
    } catch (JSONException error) {
      return new ProgressScan(new JSONObject(), Map.of(), true);
    }
    JSONObject readable = new JSONObject();
    Map<String, Map<String, ExerciseProgress>> byChild = new HashMap<>();
    boolean damaged = false;
    for (java.util.Iterator<String> ids = stored.keys(); ids.hasNext(); ) {
      String id = ids.next();
      JSONObject games = stored.optJSONObject(id);
      if (games == null) {
        damaged = true;
        continue;
      }
      JSONObject validGames = new JSONObject();
      Map<String, ExerciseProgress> parsedGames = new HashMap<>();
      for (java.util.Iterator<String> gameIds = games.keys(); gameIds.hasNext(); ) {
        String gameId = gameIds.next();
        JSONObject item = games.optJSONObject(gameId);
        try {
          if (item == null) throw new JSONException("Invalid game progress");
          ExerciseProgress parsed = ExerciseProgress.fromJson(item);
          validGames.put(gameId, item);
          parsedGames.put(gameId, parsed);
        } catch (JSONException | IllegalArgumentException error) {
          damaged = true;
        }
      }
      try {
        if (validGames.length() > 0) {
          readable.put(id, validGames);
          byChild.put(id, Collections.unmodifiableMap(parsedGames));
        }
      } catch (JSONException error) {
        damaged = true;
      }
    }
    return new ProgressScan(readable, Collections.unmodifiableMap(byChild), damaged);
  }

  /**
   * The stored places as they are, for writing. Unreadable entries stay until the parent repairs
   * them, so only the repair loses data. A store that is not JSON at all has nothing to keep.
   */
  private JSONObject storedProgress() {
    try {
      return new JSONObject(preferences.getString(PROGRESS, "{}"));
    } catch (JSONException | ClassCastException error) {
      return new JSONObject();
    }
  }

  boolean progressReadable() {
    return !progressSnapshot().damaged;
  }

  ExerciseProgress progress(Child child, String gameId) {
    return progressSnapshot().get(child.id, gameId);
  }

  java.util.Map<String, ExerciseProgress> progressFor(Child child) {
    return progressSnapshot().forChild(child.id);
  }

  boolean saveProgress(Child child, String gameId, ExerciseProgress value) {
    JSONObject progress = storedProgress();
    try {
      JSONObject games = progress.optJSONObject(child.id);
      if (games == null) {
        games = new JSONObject();
        progress.put(child.id, games);
      }
      games.put(gameId, value.toJson());
      if (!preferences.edit().putString(PROGRESS, progress.toString()).commit()) return false;
      progressCache.invalidate();
      return true;
    } catch (JSONException error) {
      return false;
    }
  }

  private static void clearProgress(JSONObject progress, String childId, String gameId) {
    JSONObject games = progress.optJSONObject(childId);
    if (games != null) {
      games.remove(gameId);
      if (games.length() == 0) progress.remove(childId);
    }
  }

  /**
   * Forgets saved places that can no longer resume: a game no longer in the catalogue, or an older
   * revision. Results are kept, since the catalogue still shows « ★ Ancienne version terminée ».
   */
  void dropStaleProgress(java.util.Map<String, Integer> currentRevisions) {
    dropStaleProgress(currentRevisions, null);
  }

  void dropStaleProgress(
      java.util.Map<String, Integer> currentRevisions, GameDefinition.Archives archives) {
    ProgressSnapshot snapshot = progressSnapshot();
    if (snapshot.byChild.isEmpty()) return;
    JSONObject progress = null;
    boolean changed = false;
    for (Map.Entry<String, Map<String, ExerciseProgress>> childEntry :
        snapshot.byChild.entrySet()) {
      String childId = childEntry.getKey();
      for (Map.Entry<String, ExerciseProgress> gameEntry : childEntry.getValue().entrySet()) {
        String gameId = gameEntry.getKey();
        Integer revision = currentRevisions.get(gameId);
        int savedRevision = gameEntry.getValue().revision;
        // Only a definition that still opens can finish the place; otherwise it starts afresh.
        boolean archived = archives != null && archives.get(gameId, savedRevision) != null;
        if (revision == null || (savedRevision != revision && !archived)) {
          if (progress == null) progress = storedProgress();
          clearProgress(progress, childId, gameId);
          changed = true;
        }
      }
    }
    if (changed) {
      preferences.edit().putString(PROGRESS, progress.toString()).apply();
      progressCache.invalidate();
    }
  }

  boolean resultsReadable() {
    return resultsSnapshot().readable;
  }

  Recovery prepareRecovery() {
    JSONObject recovered = new JSONObject();
    boolean unreadable = false;
    try {
      JSONObject stored = new JSONObject(preferences.getString(RESULTS, "{}"));
      java.util.Iterator<String> ids = stored.keys();
      while (ids.hasNext()) {
        String id = ids.next();
        JSONObject games = stored.optJSONObject(id);
        if (games == null) continue;
        JSONObject validGames = new JSONObject();
        java.util.Iterator<String> gameIds = games.keys();
        while (gameIds.hasNext()) {
          String gameId = gameIds.next();
          JSONObject result = games.optJSONObject(gameId);
          if (validGameResult(result)) validGames.put(gameId, result);
        }
        recovered.put(id, validGames);
      }
    } catch (JSONException | ClassCastException error) {
      unreadable = true;
      recovered = new JSONObject();
    }
    ProgressScan progress = scanProgress();
    return new Recovery(unreadable, progress.damaged(), recovered, progress.readable());
  }

  boolean recoverResults(Recovery recovery) {
    return commitResultsAndProgress(recovery.results, recovery.progress);
  }

  ResultStatus resultStatus(Child child, String gameId, int revision) {
    ResultsSnapshot snapshot = resultsSnapshot();
    if (!snapshot.readable) return ResultStatus.UNREADABLE;
    Result stored = snapshot.get(child.id, gameId);
    if (stored == null) return ResultStatus.NONE;
    return stored.revision == revision ? ResultStatus.CURRENT : ResultStatus.PREVIOUS;
  }

  Result result(Child child, String gameId, int revision) {
    ResultsSnapshot snapshot = resultsSnapshot();
    if (!snapshot.readable) return null;
    Result stored = snapshot.get(child.id, gameId);
    if (stored == null || stored.revision != revision) return null;
    return stored;
  }

  /**
   * Unmodifiable map of {@code gameId -> Result} completed by {@code child}. Includes results from
   * earlier revisions so earned keepsake stamps are preserved across game updates (callers compare
   * {@code result.revision} with {@code game.revision} before displaying current-revision scores).
   * Returns {@link Map#of()} when {@code child == null} or {@link #resultsReadable()} is false.
   */
  Map<String, Result> completedResults(Child child) {
    if (child == null) return Map.of();
    ResultsSnapshot snapshot = resultsSnapshot();
    if (!snapshot.readable) return Map.of();
    Map<String, Result> games = snapshot.byChild.get(child.id);
    return games == null ? Map.of() : games;
  }

  boolean finishRound(Child child, String gameId, int revision, int count, int score, int maximum) {
    return finishRound(child, gameId, revision, count, score, maximum, 0, 0L);
  }

  boolean finishRound(
      Child child, String gameId, int revision, int count, int score, int maximum, int seconds) {
    return finishRound(child, gameId, revision, count, score, maximum, seconds, 0L);
  }

  /**
   * Saves a finished game. A higher score replaces the best; an equal score replaces it only when
   * this game was timed and was faster (or the best was not timed), so the time shown goes with the
   * best score. Always increments {@code attempts} and prepends to {@code history} for the same
   * revision.
   */
  boolean finishRound(
      Child child,
      String gameId,
      int revision,
      int count,
      int score,
      int maximum,
      int seconds,
      long completedAtMillis) {
    JSONObject results = readResults();
    JSONObject progress = storedProgress();
    if (results == null) return false;
    try {
      JSONObject games = results.optJSONObject(child.id);
      if (games == null) {
        games = new JSONObject();
        results.put(child.id, games);
      }
      JSONObject attempt = new JSONObject();
      attempt.put("score", score);
      attempt.put("maximum", maximum);
      if (seconds > 0) attempt.put("seconds", seconds);
      if (completedAtMillis > 0) attempt.put("completedAt", completedAtMillis);

      JSONObject old = games.optJSONObject(gameId);
      if (old == null || old.getInt("revision") < revision) {
        games.put(
            gameId,
            resultJson(revision, count, score, maximum, seconds, 1, new JSONArray().put(attempt)));
      } else if (old.getInt("revision") == revision) {
        int attempts = old.optInt("attempts", 1) + 1;
        JSONArray history = new JSONArray().put(attempt);
        JSONArray oldHistory = old.optJSONArray("history");
        if (oldHistory != null) {
          for (int i = 0; i < oldHistory.length() && history.length() < MAX_ATTEMPT_HISTORY; i++) {
            history.put(oldHistory.get(i));
          }
        }
        boolean replaceBest =
            !old.has("score")
                || score > old.getInt("score")
                || (score == old.getInt("score")
                    && seconds > 0
                    && (old.optInt("seconds", 0) <= 0 || seconds < old.optInt("seconds", 0)));
        if (replaceBest) {
          games.put(
              gameId, resultJson(revision, count, score, maximum, seconds, attempts, history));
        } else {
          old.put("attempts", attempts);
          old.put("history", history);
        }
      }
      clearProgress(progress, child.id, gameId);
      return commitResultsAndProgress(results, progress);
    } catch (JSONException error) {
      return false;
    }
  }

  private static JSONObject resultJson(
      int revision, int count, int score, int maximum, int seconds, int attempts, JSONArray history)
      throws JSONException {
    JSONObject result = new JSONObject();
    result.put("revision", revision);
    result.put("count", count);
    result.put("score", score);
    result.put("maximum", maximum);
    if (seconds > 0) result.put("seconds", seconds);
    result.put("attempts", attempts);
    result.put("history", history);
    return result;
  }

  boolean resetResults(Child child) {
    JSONObject results = readResults();
    JSONObject progress = storedProgress();
    if (results == null) return false;
    results.remove(child.id);
    progress.remove(child.id);
    return commitResultsAndProgress(results, progress);
  }
}
