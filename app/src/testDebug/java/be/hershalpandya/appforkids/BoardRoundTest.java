package be.hershalpandya.appforkids;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertNotNull;
import static org.junit.Assert.assertNull;

import java.io.ByteArrayInputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Arrays;
import java.util.List;
import java.util.Random;
import org.json.JSONArray;
import org.json.JSONObject;
import org.junit.Before;
import org.junit.Rule;
import org.junit.Test;
import org.junit.runner.RunWith;
import org.robolectric.RobolectricTestRunner;
import org.robolectric.RuntimeEnvironment;
import org.robolectric.annotation.Config;

/** The board rules a matching round and a sorting round both keep when a saved place is resumed. */
@RunWith(RobolectricTestRunner.class)
@Config(sdk = 35)
public final class BoardRoundTest {
  @Rule public final TestHooks hooks = new TestHooks();

  private Kind matching;
  private Kind sorting;

  /** One board kind seen through the same few operations. */
  private abstract static class Kind {
    final GameDefinition game;
    final int size;

    Kind(GameDefinition game, int size) {
      this.game = game;
      this.size = size;
    }

    abstract ExerciseProgress place(
        List<Integer> done, List<Integer> attempts, int selected, String feedback);

    abstract String retry(int index);

    abstract String correct(int index);

    abstract Round resume(ExerciseProgress place);

    abstract Round play();

    /** Plays the index-th tile to the right answer. */
    abstract void answerRight(Round round, int index);

    abstract void answerWrong(Round round, int index);

    abstract GamePresentation presentation(Round round);

    abstract PointsLine points(Round round);

    abstract String feedback(Round round);

    abstract int selected(Round round);

    List<Integer> attempts(Integer... counts) {
      return Arrays.asList(counts);
    }

    List<Integer> zeros() {
      return Arrays.asList(new Integer[size]).stream().map(x -> 0).toList();
    }

    List<Integer> withTries(int index, int tries) {
      Integer[] counts = new Integer[size];
      Arrays.fill(counts, 0);
      counts[index] = tries;
      return Arrays.asList(counts);
    }
  }

  @Before
  public void load() throws Exception {
    GameRound.shuffler = new Random(11);
    GameDefinition pairs = load(starter("les-mots-de-meme-sens"));
    GameDefinition items = load(SortingRoundTest.fixture("les-nombres-a-ranger"));
    matching =
        new Kind(pairs, pairs.pairs.size()) {
          ExerciseProgress place(List<Integer> d, List<Integer> a, int s, String f) {
            return ExerciseProgress.matching(game.revision, d, a, s, f);
          }

          String retry(int i) {
            return game.pairs.get(i).retryFeedback;
          }

          String correct(int i) {
            return game.pairs.get(i).correctFeedback;
          }

          Round resume(ExerciseProgress p) {
            return Round.resume(game, p);
          }

          Round play() {
            return Round.start(game);
          }

          void answerRight(Round r, int i) {
            ((BoardRound) r).select(i);
            ((BoardRound) r).attempt(i);
          }

          void answerWrong(Round r, int i) {
            ((BoardRound) r).select(i);
            ((BoardRound) r).attempt((i + 1) % size);
          }

          GamePresentation presentation(Round r) {
            return ((BoardRound) r).feedbackPresentation();
          }

          PointsLine points(Round r) {
            return ((BoardRound) r).pointsLine();
          }

          String feedback(Round r) {
            return ((BoardRound) r).feedbackMessage();
          }

          int selected(Round r) {
            return ((BoardRound) r).selected();
          }
        };
    sorting =
        new Kind(items, items.items.size()) {
          ExerciseProgress place(List<Integer> d, List<Integer> a, int s, String f) {
            return ExerciseProgress.sorting(game.revision, d, a, s, f, 0);
          }

          String retry(int i) {
            return game.items.get(i).retryFeedback;
          }

          String correct(int i) {
            return game.items.get(i).correctFeedback;
          }

          Round resume(ExerciseProgress p) {
            return Round.resume(game, p);
          }

          Round play() {
            return Round.start(game);
          }

          void answerRight(Round r, int i) {
            ((BoardRound) r).select(i);
            ((BoardRound) r).attempt(game.items.get(i).basket);
          }

          void answerWrong(Round r, int i) {
            ((BoardRound) r).select(i);
            ((BoardRound) r).attempt(1 - game.items.get(i).basket);
          }

          GamePresentation presentation(Round r) {
            return ((BoardRound) r).feedbackPresentation();
          }

          PointsLine points(Round r) {
            return ((BoardRound) r).pointsLine();
          }

          String feedback(Round r) {
            return ((BoardRound) r).feedbackMessage();
          }

          int selected(Round r) {
            return ((BoardRound) r).selected();
          }
        };
  }

  private List<Kind> kinds() {
    return List.of(matching, sorting);
  }

  @Test
  public void aGoodPlaceIsResumedByBothBoards() {
    for (Kind kind : kinds()) {
      assertNotNull(kind.resume(kind.place(List.of(0), kind.withTries(0, 1), -1, kind.correct(0))));
      assertNotNull(kind.resume(kind.place(List.of(), kind.zeros(), -1, null)));
    }
  }

  @Test
  public void aNegativeAttemptCountIsNotResumed() {
    for (Kind kind : kinds()) {
      assertNull(
          kind.getClass().getName(),
          kind.resume(kind.place(List.of(), kind.withTries(1, -1), -1, null)));
    }
  }

  @Test
  public void aDoneItemListedTwiceIsNotResumed() {
    for (Kind kind : kinds()) {
      assertNull(kind.resume(kind.place(List.of(0, 0), kind.withTries(0, 1), -1, kind.correct(0))));
    }
  }

  @Test
  public void aDoneItemWithoutATryIsNotResumed() {
    for (Kind kind : kinds()) {
      assertNull(kind.resume(kind.place(List.of(0), kind.zeros(), -1, null)));
    }
  }

  @Test
  public void aSelectedItemThatIsAlsoDoneIsNotResumed() {
    for (Kind kind : kinds()) {
      assertNull(kind.resume(kind.place(List.of(0), kind.withTries(0, 1), 0, null)));
    }
  }

  @Test
  public void aSelectionOutOfRangeIsNotResumed() {
    for (Kind kind : kinds()) {
      assertNull(kind.resume(kind.place(List.of(), kind.zeros(), kind.size, null)));
      assertNull(kind.resume(kind.place(List.of(), kind.zeros(), -2, null)));
    }
  }

  @Test
  public void aDoneItemOutOfRangeIsNotResumed() {
    for (Kind kind : kinds()) {
      assertNull(kind.resume(kind.place(List.of(kind.size), kind.zeros(), -1, null)));
      assertNull(kind.resume(kind.place(List.of(-1), kind.zeros(), -1, null)));
    }
  }

  @Test
  public void feedbackThatIsNotTheExpectedMessageIsNotResumed() {
    for (Kind kind : kinds()) {
      assertNull(kind.resume(kind.place(List.of(), kind.withTries(1, 1), 1, "Autre chose")));
      assertNull(
          "the retry hint is for a chosen item only",
          kind.resume(kind.place(List.of(0), kind.withTries(0, 1), -1, kind.retry(0))));
      assertNull(
          "a hint with nothing done and nothing chosen",
          kind.resume(kind.place(List.of(), kind.zeros(), -1, kind.correct(0))));
    }
  }

  @Test
  public void aRetryHintOnAnItemWithoutATryIsNotResumed() {
    for (Kind kind : kinds()) {
      assertNull(kind.resume(kind.place(List.of(), kind.zeros(), 1, kind.retry(1))));
    }
  }

  @Test
  public void aSavedPlaceKeepsScorePointsLineAndPresentation() throws Exception {
    for (Kind kind : kinds()) {
      Round round = kind.play();
      kind.answerRight(round, 0);
      kind.answerWrong(round, 1);
      Round resumed = kind.resume(saved(round));
      assertNotNull(resumed);
      assertEquals(round.score(), resumed.score());
      assertEquals(round.answeredCount(), resumed.answeredCount());
      assertEquals(kind.points(round), kind.points(resumed));
      assertEquals(kind.feedback(round), kind.feedback(resumed));
      assertEquals(kind.selected(round), kind.selected(resumed));
      assertEquals(kind.presentation(round), kind.presentation(resumed));
    }
  }

  @Test
  public void aSortingPlaceStillWritesTheKeysSavedPlacesAlreadyUse() throws Exception {
    Round round = sorting.play();
    sorting.answerRight(round, 0);
    sorting.answerWrong(round, 1);
    JSONObject json = round.progress().toJson();
    assertEquals(
        new JSONArray(List.of(0)).toString(), json.getJSONArray("matchedPairs").toString());
    assertEquals(1, json.getInt("selectedPair"));
    assertEquals(sorting.retry(1), json.getString("matchingFeedback"));

    ExerciseProgress read = ExerciseProgress.fromJson(new JSONObject(json.toString()));
    assertEquals(round.progress().toJson().toString(), read.toJson().toString());
    assertNotNull(sorting.resume(read));
  }

  @Test
  public void theVerdictFollowsTheLastTry() throws Exception {
    for (Kind kind : kinds()) {
      Round round = kind.play();
      assertVerdict(BoardRound.Verdict.NONE, kind, round);
      ((BoardRound) round).select(0);
      assertVerdict(BoardRound.Verdict.NONE, kind, round);
      kind.answerWrong(round, 0);
      assertVerdict(BoardRound.Verdict.RETRY, kind, round);
      kind.answerRight(round, 0);
      assertVerdict(BoardRound.Verdict.RIGHT, kind, round);
    }
  }

  @Test
  public void choosingATileClearsTheVerdictUnlessTheTileIsDone() throws Exception {
    for (Kind kind : kinds()) {
      Round round = kind.play();
      BoardRound board = (BoardRound) round;
      kind.answerWrong(round, 0);
      board.select(0);
      assertVerdict(BoardRound.Verdict.NONE, kind, round);

      kind.answerWrong(round, 1);
      assertVerdict(BoardRound.Verdict.RETRY, kind, round);
      board.select(0);
      assertVerdict(BoardRound.Verdict.NONE, kind, round);

      kind.answerRight(round, 0);
      board.select(0);
      assertVerdict(BoardRound.Verdict.RIGHT, kind, round);
      board.select(1);
      assertVerdict(BoardRound.Verdict.NONE, kind, round);
    }
  }

  private static void assertVerdict(BoardRound.Verdict expected, Kind kind, Round round)
      throws Exception {
    assertEquals(expected, ((BoardRound) round).verdict());
    assertEquals(expected, ((BoardRound) kind.resume(saved(round))).verdict());
  }

  private static ExerciseProgress saved(Round round) throws Exception {
    return ExerciseProgress.fromJson(new JSONObject(round.progress().toJson().toString()));
  }

  private static GameDefinition load(JSONObject draft) throws Exception {
    return GameDefinition.load(
        new ByteArrayInputStream(draft.toString().getBytes(StandardCharsets.UTF_8)),
        RuntimeEnvironment.getApplication());
  }

  private static JSONObject starter(String id) throws Exception {
    Path source = Path.of("..", "tests", "fixtures", "starter-catalogue", id + ".json");
    return new JSONObject(new String(Files.readAllBytes(source), StandardCharsets.UTF_8))
        .put("schemaVersion", 2)
        .put("revision", 2)
        .put("vocabularyVersion", 1)
        .put(
            "classification",
            new JSONArray()
                .put(
                    new JSONObject()
                        .put("subject", "french")
                        .put("topics", new JSONArray().put("synonyms"))));
  }
}
