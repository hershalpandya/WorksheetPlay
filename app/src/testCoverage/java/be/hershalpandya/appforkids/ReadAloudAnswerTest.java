package be.hershalpandya.appforkids;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertTrue;

import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import org.json.JSONException;
import org.junit.After;
import org.junit.Before;
import org.junit.Rule;
import org.junit.Test;
import org.junit.runner.RunWith;
import org.robolectric.RobolectricTestRunner;
import org.robolectric.annotation.Config;
import org.robolectric.annotation.GraphicsMode;
import org.robolectric.shadows.ShadowLog;
import org.robolectric.shadows.ShadowMediaPlayer;

/**
 * What the app reads by itself after an answer, and when the message's own 🔊 can be tapped (#339):
 * shipped games on the real {@link MainActivity}, with their approved recordings.
 */
@RunWith(RobolectricTestRunner.class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(sdk = 35)
public final class ReadAloudAnswerTest {
  private static final Path SHIPPED = Path.of("src", "petitsPas", "assets", "games");
  private static final Path STARTERS = Path.of("..", "tests", "fixtures", "starter-catalogue");
  private static final String P1_CHOICE = "calcul-1-sur-les-doigts";
  private static final String P3_CHOICE = "conjugaison-1-le-present";
  private static final String P3_MATCHING = "le-present-4-qui-va-avec-qui";
  private static final String P3_SORTING = "pluriel-4-s-x-ou-rien";

  @Rule public final TestHooks hooks = new TestHooks();

  private AppScreens app;

  @Before
  public void setUp() {
    ShadowMediaPlayer.setMediaInfoProvider(source -> new ShadowMediaPlayer.MediaInfo(500, 0));
    app = new AppScreens(Device.TABLET_100).launch();
    ShadowLog.clear();
  }

  @After
  public void resetMediaPlayerShadows() {
    ShadowMediaPlayer.resetStaticState();
  }

  @Test
  public void aP3GameReadsBothMessagesButNotItsInstructions() throws Exception {
    open(shipped(P3_CHOICE));
    assertRead();
    start();

    assertBothChoiceMessagesRead();
  }

  @Test
  public void aP1GameReadsItsInstructionsAndBothMessages() throws Exception {
    GameDefinition game = shipped(P1_CHOICE);
    open(game);
    assertRead(ClipKeys.instructions(game.id));
    start();

    assertBothChoiceMessagesRead();
  }

  @Test
  public void automaticAudioOffReadsNothing() throws Exception {
    app.activity().localData().setAutomaticAudioEnabled(false);
    for (String id : List.of(P1_CHOICE, P3_CHOICE)) {
      open(shipped(id));
      start();
      app.tap(wrongChoice()).tap(question().answer);
      assertRead();
    }
  }

  @Test
  public void aRightAnswerWithoutAnApprovedRecordingReadsNothing() throws Exception {
    GameDefinition game = load(STARTERS, "compter-les-etoiles");
    open(game);
    assertRead(ClipKeys.instructions(game.id));
    start();

    int asked = ((GameRound) app.activity().round()).sourceIndex();
    app.tap(wrongChoice());
    assertRead(ClipKeys.retry(game.id, asked + 1));
    app.tap(question().answer);
    assertRead();
  }

  @Test
  public void aMatchingGameReadsBothMessages() throws Exception {
    open(shipped(P3_MATCHING));
    start();
    List<GameDefinition.Pair> pairs = ((BoardRound) app.activity().round()).pairs();
    GameDefinition.Pair pair = pairs.get(0);
    GameDefinition.Pair other =
        pairs.stream().filter(next -> !next.right.equals(pair.right)).findFirst().orElseThrow();

    app.tap(pair.left).tap(other.right);
    assertRead(pair.presentation("retryFeedback").clip());
    assertTrue(app.speaker(pair.retryFeedback).isEnabled());
    app.tap(pair.right);
    assertRead(pair.presentation("correctFeedback").clip());
    assertTrue(app.speaker(pair.correctFeedback).isEnabled());
  }

  @Test
  public void aSortingGameReadsBothMessages() throws Exception {
    GameDefinition game = shipped(P3_SORTING);
    open(game);
    start();
    GameDefinition.Item item = ((BoardRound) app.activity().round()).items().get(0);

    app.tap(item.text).tap(game.baskets.get((item.basket + 1) % game.baskets.size()).label);
    assertRead(item.presentation("retryFeedback").clip());
    assertTrue(app.speaker(item.retryFeedback).isEnabled());
    app.tap(game.baskets.get(item.basket).label);
    assertRead(item.presentation("correctFeedback").clip());
    assertTrue(app.speaker(item.correctFeedback).isEnabled());
  }

  @Test
  public void theMessageSpeakerDoesNotWaitWhileAutomaticAudioIsOn() throws Exception {
    open(shipped(P3_CHOICE));
    start();
    GameDefinition.Question question = question();

    app.tap(wrongChoice());
    assertTrue(app.speaker(question.retryFeedback).isEnabled());
    assertFalse(app.speaker(question.prompt).isEnabled());
    app.tap(question.answer);
    assertTrue(app.speaker(question.correctFeedback).isEnabled());
    assertFalse(app.speaker(question.prompt).isEnabled());
  }

  @Test
  public void theMessageSpeakerWaitsWhileAutomaticAudioIsOff() throws Exception {
    app.activity().localData().setAutomaticAudioEnabled(false);
    open(shipped(P3_CHOICE));
    start();
    GameDefinition.Question question = question();

    app.tap(wrongChoice());
    assertFalse(app.speaker(question.retryFeedback).isEnabled());
    app.tap(question.answer);
    assertFalse(app.speaker(question.correctFeedback).isEnabled());
  }

  private void assertBothChoiceMessagesRead() {
    GameDefinition.Question question = question();
    app.tap(wrongChoice());
    assertRead(question.presentation("retryFeedback").clip());
    app.tap(question.answer);
    assertRead(question.presentation("correctFeedback").clip());
  }

  private GameDefinition.Question question() {
    return ((GameRound) app.activity().round()).question();
  }

  private String wrongChoice() {
    GameDefinition.Question question = question();
    return question.choices.stream()
        .filter(choice -> !choice.equals(question.answer))
        .findFirst()
        .orElseThrow();
  }

  /** Checks which recordings started since the last check, then forgets them. */
  private void assertRead(String... keys) {
    assertEquals(
        List.of(keys),
        ShadowLog.getLogsForTag("ReadAloud").stream()
            .filter(item -> item.msg.startsWith("Naming "))
            .map(item -> item.msg.substring("Naming ".length()))
            .toList());
    ShadowLog.clear();
  }

  private GameDefinition shipped(String id) throws IOException, JSONException {
    return load(SHIPPED, id);
  }

  private GameDefinition load(Path folder, String id) throws IOException, JSONException {
    try (InputStream input = Files.newInputStream(folder.resolve(id + ".json"))) {
      return GameDefinition.load(input, app.activity());
    }
  }

  /** Opens the game on its instructions, in place of the bundled catalogue. */
  private void open(GameDefinition game) {
    app.activity().games().clear();
    app.activity().games().add(game);
    app.activity().openGame(game);
    app.visibleTexts(); // Lets the screen settle, as after a tap.
  }

  private void start() {
    app.activity().startRound();
    app.visibleTexts();
    ShadowLog.clear();
  }
}
