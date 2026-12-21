package be.hershalpandya.appforkids;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertNull;
import static org.junit.Assert.assertThrows;
import static org.junit.Assert.assertTrue;

import java.io.ByteArrayInputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.HashSet;
import java.util.List;
import java.util.Random;
import java.util.Set;
import org.json.JSONException;
import org.json.JSONObject;
import org.junit.Before;
import org.junit.Rule;
import org.junit.Test;
import org.junit.runner.RunWith;
import org.robolectric.RobolectricTestRunner;
import org.robolectric.RuntimeEnvironment;
import org.robolectric.annotation.Config;

/** A sorting round: pick an item, then its basket; 2/1/0 points, saved and resumed. */
@RunWith(RobolectricTestRunner.class)
@Config(sdk = 35)
public final class SortingRoundTest {
  @Rule public final TestHooks hooks = new TestHooks();

  private GameDefinition numbers;
  private GameDefinition syllables;

  @Before
  public void loadExamples() throws Exception {
    GameRound.shuffler = new Random(11);
    numbers = load(fixture("les-nombres-a-ranger"));
    syllables = load(fixture("les-syllabes-a-ranger"));
  }

  @Test
  public void loadsBasketsAndItemsWithTheirBaskets() {
    assertEquals(GameDefinition.Type.SORTING, numbers.type);
    assertEquals(List.of("moins de 5", "5 ou plus"), labels(numbers.baskets));
    assertEquals(4, numbers.items.size());
    assertEquals(1, numbers.items.get(1).basket);
    assertEquals(2, syllables.itemForms.size());
    assertEquals("Bravo, tu as rangé tous les nombres !", numbers.completionMessage);
  }

  @Test
  public void refusesAnItemForAnUnknownBasketOrAnEmptyBasket() throws Exception {
    JSONObject unknown = fixture("les-nombres-a-ranger");
    unknown.getJSONArray("items").getJSONObject(0).put("basket", "ailleurs");
    assertThrows(JSONException.class, () -> load(unknown));
    JSONObject empty = fixture("les-nombres-a-ranger");
    for (int i = 0; i < 4; i++) {
      empty.getJSONArray("items").getJSONObject(i).put("basket", "moins de 5");
    }
    assertThrows(JSONException.class, () -> load(empty));
  }

  @Test
  public void scoresTwoForAFirstTryOneForASecondAndNothingAfter() {
    SortingRound round = (SortingRound) Round.start(numbers);
    assertEquals(8, GameRound.maximum(round.itemCount()));

    round.select(0);
    assertTrue(round.sort(0));
    assertTrue(round.isSorted(0));
    assertEquals(numbers.items.get(0).correctFeedback, round.feedbackMessage());
    assertEquals(SortingRound.NO_SELECTION, round.selected());

    round.select(1);
    assertTrue(round.sort(0));
    assertFalse(round.isSorted(1));
    assertEquals(1, round.selected());
    assertEquals(numbers.items.get(1).retryFeedback, round.feedbackMessage());
    round.sort(1);

    round.select(2);
    round.sort(1);
    // The same wrong basket again costs nothing: with two baskets the second try is the last.
    assertFalse(round.sort(1));
    round.sort(0);

    round.select(3);
    round.sort(1);

    assertTrue(round.isComplete());
    assertEquals(2 + 1 + 1 + 2, round.score());
    assertFalse("a sorted item cannot be chosen again", round.sort(0));
  }

  @Test
  public void choosingAnotherItemMovesTheSelectionAndClearsTheHint() {
    SortingRound round = (SortingRound) Round.start(numbers);
    assertFalse("a basket needs a chosen item", round.sort(0));
    round.select(1);
    round.sort(0);
    round.select(2);
    assertEquals(2, round.selected());
    assertNull(round.feedbackMessage());
    round.select(1);
    assertEquals("the try is remembered", 1, round.pointsLine().points());
  }

  @Test
  public void resumesWithItsSortedItemsSelectionAndHint() throws Exception {
    SortingRound round = (SortingRound) Round.start(numbers);
    round.select(0);
    round.sort(0);
    round.select(1);
    round.sort(0);

    SortingRound resumed = (SortingRound) Round.resume(numbers, saved(round));

    assertTrue(resumed.isSorted(0));
    assertEquals(1, resumed.selected());
    assertEquals(round.feedbackMessage(), resumed.feedbackMessage());
    assertEquals(2, resumed.score());
    assertEquals(1, resumed.answeredCount());
    assertNull("another mechanic starts again", Round.resume(syllables, saved(round)));
  }

  @Test
  public void aPlaceThatDoesNotFitIsNotResumed() {
    ExerciseProgress untried =
        ExerciseProgress.sorting(
            numbers.revision, List.of(0), List.of(0, 0, 0, 0), SortingRound.NO_SELECTION, null, 0);
    assertNull("a sorted item needs a try", Round.resume(numbers, untried));
    ExerciseProgress wrongHint =
        ExerciseProgress.sorting(
            numbers.revision, List.of(), List.of(0, 1, 0, 0), 1, "Autre chose", 0);
    assertNull(Round.resume(numbers, wrongHint));
    ExerciseProgress noSuchSet =
        ExerciseProgress.sorting(
            numbers.revision, List.of(), List.of(0, 0, 0, 0), SortingRound.NO_SELECTION, null, 1);
    assertNull(Round.resume(numbers, noSuchSet));
  }

  @Test
  public void roundsDrawOneSetOfItemsAndKeepItWhenResumed() throws Exception {
    Set<String> firsts = new HashSet<>();
    for (int i = 0; i < 30; i++) {
      firsts.add(((SortingRound) Round.start(syllables)).items().get(0).text);
    }
    assertEquals(Set.of("chat", "lit"), firsts);

    SortingRound round = null;
    do round = (SortingRound) Round.start(syllables);
    while (round.variant() != 1);
    SortingRound resumed = (SortingRound) Round.resume(syllables, saved(round));
    assertEquals("lit", resumed.items().get(0).text);
  }

  @Test
  public void replayStartsWithNothingSorted() {
    SortingRound round = (SortingRound) Round.start(numbers);
    round.select(0);
    round.sort(0);
    SortingRound replay = (SortingRound) Round.start(numbers);
    assertEquals(0, replay.answeredCount());
    assertEquals(SortingRound.NO_SELECTION, replay.selected());
    assertNull(replay.feedbackMessage());
  }

  private static List<String> labels(List<GameDefinition.Basket> baskets) {
    return baskets.stream().map(basket -> basket.label).toList();
  }

  private static ExerciseProgress saved(Round round) throws Exception {
    return ExerciseProgress.fromJson(new JSONObject(round.progress().toJson().toString()));
  }

  private static GameDefinition load(JSONObject draft) throws Exception {
    return GameDefinition.load(
        new ByteArrayInputStream(draft.toString().getBytes(StandardCharsets.UTF_8)),
        RuntimeEnvironment.getApplication());
  }

  static JSONObject fixture(String id) throws Exception {
    Path source = Path.of("..", "tests", "fixtures", id + ".json");
    return new JSONObject(new String(Files.readAllBytes(source), StandardCharsets.UTF_8));
  }
}
