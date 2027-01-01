package be.hershalpandya.appforkids;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertNotNull;
import static org.junit.Assert.assertNull;
import static org.junit.Assert.assertThrows;
import static org.junit.Assert.assertTrue;

import android.view.View;
import android.view.ViewGroup;
import android.widget.Button;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import org.junit.Before;
import org.junit.Rule;
import org.junit.Test;
import org.junit.runner.RunWith;
import org.robolectric.RobolectricTestRunner;
import org.robolectric.annotation.Config;

/** The matching board on its own, without {@code MainActivity} (#283). */
@RunWith(RobolectricTestRunner.class)
@Config(sdk = 35)
public final class MatchingBoardScreenTest {
  @Rule public final TestHooks hooks = new TestHooks();

  private ScreenRig rig;
  private BoardRound round;

  @Before
  public void openBoard() throws Exception {
    rig = new ScreenRig();
    GameDefinition game;
    try (InputStream input =
        Files.newInputStream(Path.of("..", "tests", "fixtures", "les-mots-classifies.json"))) {
      game = GameDefinition.load(input, rig.activity);
    }
    rig.host.game = game;
    rig.host.round = Round.start(game);
    rig.host.screen = Screen.ROUND;
    round = (BoardRound) rig.host.round;
    GameScreens gameScreens = new GameScreens(rig.activity, rig.host, rig.views, rig.pictures);
    new MatchingBoard(rig.activity, rig.host, rig.views, gameScreens, rig.content);
  }

  @Test
  public void aRightPairIsSavedReadAsRightAndCounted() {
    List<GameDefinition.Pair> pairs = round.pairs();
    assertTrue(rig.hasText(rig.activity.getString(R.string.pair_progress, 0, pairs.size())));
    assertFalse(rig.hasText(rig.activity.getString(R.string.finish)));

    rig.tap(pairs.get(0).left);
    assertEquals(1, rig.host.saves);
    rig.tap(pairs.get(0).right);

    assertEquals(2, rig.host.saves);
    assertEquals(List.of(true), rig.host.answersRead);
    assertEquals(List.of(FoleyPlayer.Sound.TAP, FoleyPlayer.Sound.CHIME), rig.host.foleySounds);
    assertTrue(round.isDone(0));
    assertTrue(rig.hasText(rig.activity.getString(R.string.pair_progress, 1, pairs.size())));
  }

  @Test
  public void aWrongPairIsReadAsWrongAndNothingIsMatched() {
    List<GameDefinition.Pair> pairs = round.pairs();
    rig.tap(pairs.get(0).left);
    rig.tap(pairs.get(1).right);

    assertEquals(List.of(false), rig.host.answersRead);
    assertEquals(List.of(FoleyPlayer.Sound.TAP), rig.host.foleySounds);
    assertFalse(round.isDone(0));
    assertFalse(round.isDone(1));
    assertEquals(0, round.answeredCount());
    assertTrue(rig.hasText(round.feedbackMessage()));
  }

  @Test
  public void finishAppearsOnlyWhenEveryPairIsMatchedAndEndsTheRound() {
    String finish = rig.activity.getString(R.string.finish);
    List<GameDefinition.Pair> pairs = round.pairs();
    for (int i = 0; i < pairs.size(); i++) {
      assertFalse(rig.hasText(finish));
      rig.tap(pairs.get(i).left);
      rig.tap(pairs.get(i).right);
    }
    assertEquals(List.of(true, true, true), rig.host.answersRead.subList(0, 3));
    assertTrue(round.isComplete());
    assertEquals(0, rig.host.finishes);

    rig.tap(finish);
    assertEquals(1, rig.host.finishes);
  }

  @Test
  public void theSameWrongWordTwiceCountsOneTryAndIsDisabled() throws Exception {
    List<GameDefinition.Pair> pairs = round.pairs();
    rig.tap(pairs.get(0).left);
    rig.tap(pairs.get(1).right);

    assertThrows(AssertionError.class, () -> rig.tap(pairs.get(1).right));

    assertEquals(1, (int) round.attemptCounts().get(0));
    assertTrue(round.isTried(1));
    // Saved, restored, and cleared again when another word is chosen.
    ExerciseProgress saved = ExerciseProgress.fromJson(round.progress().toJson());
    assertEquals(List.of(1), saved.tried);
    BoardRound restored = (BoardRound) Round.resume(rig.host.game, saved);
    assertNotNull(restored);
    assertTrue(restored.isTried(1));
    assertFalse(restored.attempt(1));
    rig.tap(pairs.get(2).left);
    assertFalse(round.isTried(1));
    rig.tap(pairs.get(1).right);
    assertEquals(1, (int) round.attemptCounts().get(2));
  }

  @Test
  public void triedWordsThatDoNotFitAreRejected() {
    List<GameDefinition.Pair> pairs = round.pairs();
    round.select(0);
    round.attempt(1);
    ExerciseProgress place = round.progress();

    assertNull(Round.resume(rig.host.game, place.withTried(List.of(0))));
    assertNull(Round.resume(rig.host.game, place.withTried(List.of(pairs.size()))));
    assertNull(Round.resume(rig.host.game, place.withTried(List.of(1, 1))));
  }

  @Test
  public void theBoardShowsThePointsBeforeAnyTry() {
    assertTrue(
        rig.activity.getString(R.string.points_score, 0, GameRound.maximum(round.itemCount())),
        rig.hasText(
            rig.activity.getString(
                R.string.points_score, 0, GameRound.maximum(round.itemCount()))));
  }

  @Test
  public void aWrongMatchNudgesTheTappedRightTile() {
    Cheer.enabled = true;
    List<GameDefinition.Pair> pairs = round.pairs();
    rig.tap(pairs.get(0).left);
    Button wrongRight = findButton(rig.content, pairs.get(1).right);
    assertNotNull(wrongRight);
    wrongRight.performClick();

    assertNotNull(wrongRight.getTag(R.id.nudge));
    for (int i = 0; i < pairs.size(); i++) {
      if (i == 1) continue;
      Button other = findButton(rig.content, pairs.get(i).right);
      assertNull("other right tiles must not nudge", other.getTag(R.id.nudge));
    }
  }

  private static Button findButton(ViewGroup group, String label) {
    for (int i = 0; i < group.getChildCount(); i++) {
      View child = group.getChildAt(i);
      if (child instanceof Button button && label.contentEquals(button.getText())) return button;
      if (child instanceof ViewGroup nested) {
        Button found = findButton(nested, label);
        if (found != null) return found;
      }
    }
    return null;
  }
}
