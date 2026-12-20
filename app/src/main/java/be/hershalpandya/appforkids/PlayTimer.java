package be.hershalpandya.appforkids;

import android.content.Context;

/**
 * Counts the seconds a child spends on one exercise. It runs only while the exercise is on screen,
 * so the catalogue, a closed app and a night away from the tablet add nothing (#107).
 */
final class PlayTimer {
  /** Caps a stuck clock or a tablet left open on a question, so one value cannot look absurd. */
  static final long MAX_SECONDS = 24L * 60 * 60;

  private long carriedMillis;
  private long startedAt = -1;

  /** Begins a new count, or resumes a saved one. */
  void reset(int savedSeconds) {
    carriedMillis = Math.max(0, savedSeconds) * 1000L;
    startedAt = -1;
  }

  void start(long nowMillis) {
    if (startedAt < 0) startedAt = nowMillis;
  }

  void stop(long nowMillis) {
    if (startedAt >= 0) carriedMillis += Math.max(0, nowMillis - startedAt);
    startedAt = -1;
  }

  boolean running() {
    return startedAt >= 0;
  }

  int seconds(long nowMillis) {
    long total = carriedMillis;
    if (startedAt >= 0) total += Math.max(0, nowMillis - startedAt);
    return (int) Math.min(MAX_SECONDS, total / 1000);
  }

  /** « · 2 min 05 s », or nothing for a game that was not timed. */
  static String suffix(Context context, int seconds) {
    return seconds > 0 ? " · " + format(context, seconds) : "";
  }

  /** « 45 s », « 2 min 05 s » or « 1 h 03 min ». */
  static String format(Context context, int seconds) {
    if (seconds < 60) return context.getString(R.string.play_time_seconds, seconds);
    if (seconds < 3600) {
      return context.getString(R.string.play_time_minutes, seconds / 60, twoDigits(seconds % 60));
    }
    return context.getString(
        R.string.play_time_hours, seconds / 3600, twoDigits(seconds % 3600 / 60));
  }

  private static String twoDigits(int value) {
    return (value < 10 ? "0" : "") + value;
  }
}
