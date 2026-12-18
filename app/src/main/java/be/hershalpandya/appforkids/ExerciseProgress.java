package be.hershalpandya.appforkids;

import java.util.ArrayList;
import java.util.List;
import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

/** A child's saved place and first-try scoring data for one game revision. */
final class ExerciseProgress {
  final int revision;
  final GameDefinition.Type type;
  final int questionIndex;
  final GameRound.Feedback questionFeedback;
  final List<Integer> attempts;

  /** A board's done tiles (matched pairs or sorted items), in the order they were done. */
  final List<Integer> boardDone;

  /** A board's chosen tile, or -1. */
  final int boardSelected;

  /** A board's last message: the hint for the chosen tile, or the one for the tile done last. */
  final String boardFeedback;

  /** Seconds played so far; 0 when saved by a build that did not time play. */
  final int seconds;

  /** The question play order; empty means the game's own order. */
  final List<Integer> order;

  /** The form asked for each question; empty means every question as written. */
  final List<Integer> variants;

  private ExerciseProgress(
      int revision,
      GameDefinition.Type type,
      int questionIndex,
      GameRound.Feedback questionFeedback,
      List<Integer> attempts,
      List<Integer> boardDone,
      int boardSelected,
      String boardFeedback,
      List<Integer> order,
      List<Integer> variants,
      int seconds) {
    this.revision = revision;
    this.type = type;
    this.questionIndex = questionIndex;
    this.questionFeedback = questionFeedback;
    this.attempts = List.copyOf(attempts);
    this.boardDone = List.copyOf(boardDone);
    this.boardSelected = boardSelected;
    this.boardFeedback = boardFeedback;
    this.order = List.copyOf(order);
    this.variants = List.copyOf(variants);
    this.seconds = seconds;
  }

  ExerciseProgress withSeconds(int played) {
    return new ExerciseProgress(
        revision,
        type,
        questionIndex,
        questionFeedback,
        attempts,
        boardDone,
        boardSelected,
        boardFeedback,
        order,
        variants,
        Math.max(0, played));
  }

  static ExerciseProgress questions(
      int revision, int questionIndex, GameRound.Feedback feedback, List<Integer> attempts) {
    return questions(revision, questionIndex, feedback, attempts, List.of());
  }

  static ExerciseProgress questions(
      int revision,
      int questionIndex,
      GameRound.Feedback feedback,
      List<Integer> attempts,
      List<Integer> order) {
    return questions(revision, questionIndex, feedback, attempts, order, List.of());
  }

  static ExerciseProgress questions(
      int revision,
      int questionIndex,
      GameRound.Feedback feedback,
      List<Integer> attempts,
      List<Integer> order,
      List<Integer> variants) {
    return new ExerciseProgress(
        revision,
        GameDefinition.Type.TAP_TO_CHOOSE,
        questionIndex,
        feedback,
        attempts,
        List.of(),
        MatchingRound.NO_SELECTION,
        null,
        order,
        variants,
        0);
  }

  static ExerciseProgress matching(
      int revision, List<Integer> matched, List<Integer> attempts, int selected, String feedback) {
    return matching(revision, matched, attempts, selected, feedback, 0);
  }

  static ExerciseProgress matching(
      int revision,
      List<Integer> matched,
      List<Integer> attempts,
      int selected,
      String feedback,
      int variant) {
    return new ExerciseProgress(
        revision,
        GameDefinition.Type.MATCHING,
        0,
        GameRound.Feedback.NONE,
        attempts,
        matched,
        selected,
        feedback,
        List.of(),
        variant == 0 ? List.of() : List.of(variant),
        0);
  }

  /**
   * A sorting round's place. It uses the same board fields as matching: the sorted items in {@code
   * boardDone}, the chosen item in {@code boardSelected} and the hint in {@code boardFeedback}.
   */
  static ExerciseProgress sorting(
      int revision,
      List<Integer> sorted,
      List<Integer> attempts,
      int selected,
      String feedback,
      int variant) {
    return new ExerciseProgress(
        revision,
        GameDefinition.Type.SORTING,
        0,
        GameRound.Feedback.NONE,
        attempts,
        sorted,
        selected,
        feedback,
        List.of(),
        variant == 0 ? List.of() : List.of(variant),
        0);
  }

  /** Whether this place is for a board of tiles, matching or sorting, rather than questions. */
  private static boolean isBoard(GameDefinition.Type type) {
    return type != GameDefinition.Type.TAP_TO_CHOOSE;
  }

  JSONObject toJson() throws JSONException {
    JSONObject value = new JSONObject();
    value.put("revision", revision);
    value.put("type", type.name());
    value.put("questionIndex", questionIndex);
    value.put("questionFeedback", questionFeedback.name());
    value.put("attempts", array(attempts));
    // The board keys keep their historical names (matching's) so children's saved places still
    // load.
    value.put("matchedPairs", array(boardDone));
    value.put("selectedPair", boardSelected);
    if (boardFeedback != null) value.put("matchingFeedback", boardFeedback);
    if (!order.isEmpty()) value.put("order", array(order));
    if (!variants.isEmpty()) value.put("variants", array(variants));
    if (seconds > 0) value.put("seconds", seconds);
    return value;
  }

  static ExerciseProgress fromJson(JSONObject value) throws JSONException {
    int revision = value.getInt("revision");
    GameDefinition.Type type = GameDefinition.Type.valueOf(value.getString("type"));
    GameRound.Feedback feedback = GameRound.Feedback.valueOf(value.getString("questionFeedback"));
    List<Integer> attempts = readArray(value.getJSONArray("attempts"));
    List<Integer> matched = readArray(value.getJSONArray("matchedPairs"));
    int questionIndex = value.getInt("questionIndex");
    int selected = value.getInt("selectedPair");
    String matchingFeedback =
        value.has("matchingFeedback") ? value.getString("matchingFeedback") : null;
    int seconds = value.optInt("seconds", 0);
    if (seconds < 0) throw new JSONException("Invalid play time");
    List<Integer> order = value.has("order") ? readArray(value.getJSONArray("order")) : List.of();
    if (!order.isEmpty()
        && (type != GameDefinition.Type.TAP_TO_CHOOSE
            || order.size() != attempts.size()
            || !isPermutation(order))) {
      throw new JSONException("Invalid question order");
    }
    List<Integer> variants =
        value.has("variants") ? readArray(value.getJSONArray("variants")) : List.of();
    if (!variants.isEmpty()) {
      int expected = isBoard(type) ? 1 : attempts.size();
      if (variants.size() != expected) throw new JSONException("Invalid question variants");
      for (int variant : variants) {
        if (variant < 0 || variant > GameDefinition.MAX_VARIATIONS)
          throw new JSONException("Invalid question variants");
      }
    }
    if (revision < 1 || attempts.isEmpty()) throw new JSONException("Invalid exercise progress");
    for (int count : attempts) {
      if (count < 0) throw new JSONException("Invalid exercise progress");
    }
    if (type == GameDefinition.Type.TAP_TO_CHOOSE
        && (questionIndex < 0
            || questionIndex >= attempts.size()
            || !matched.isEmpty()
            || selected != MatchingRound.NO_SELECTION
            || matchingFeedback != null)) {
      throw new JSONException("Invalid question progress");
    }
    if (isBoard(type)
        && (questionIndex != 0
            || feedback != GameRound.Feedback.NONE
            || selected < MatchingRound.NO_SELECTION
            || selected >= attempts.size())) {
      throw new JSONException("Invalid matching progress");
    }
    if (isBoard(type)) {
      for (int index : matched) {
        if (index < 0
            || index >= attempts.size()
            || matched.indexOf(index) != matched.lastIndexOf(index)) {
          throw new JSONException("Invalid matched pair");
        }
      }
    }
    return new ExerciseProgress(
        revision,
        type,
        questionIndex,
        feedback,
        attempts,
        matched,
        selected,
        matchingFeedback,
        order,
        variants,
        seconds);
  }

  private static boolean isPermutation(List<Integer> order) {
    boolean[] seen = new boolean[order.size()];
    for (int index : order) {
      if (index < 0 || index >= seen.length || seen[index]) return false;
      seen[index] = true;
    }
    return true;
  }

  private static JSONArray array(List<Integer> values) {
    JSONArray array = new JSONArray();
    for (int value : values) array.put(value);
    return array;
  }

  private static List<Integer> readArray(JSONArray array) throws JSONException {
    List<Integer> values = new ArrayList<>();
    for (int i = 0; i < array.length(); i++) values.add(array.getInt(i));
    return values;
  }
}
