package be.hershalpandya.appforkids;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertNotNull;
import static org.junit.Assert.assertNull;
import static org.junit.Assert.assertThrows;
import static org.junit.Assert.assertTrue;

import android.graphics.Bitmap;
import android.graphics.drawable.BitmapDrawable;
import android.text.Spanned;
import android.text.style.BackgroundColorSpan;
import android.text.style.ForegroundColorSpan;
import android.view.View;
import android.view.ViewGroup;
import android.widget.Button;
import android.widget.ImageView;
import java.util.List;
import org.json.JSONObject;
import org.junit.Before;
import org.junit.Rule;
import org.junit.Test;
import org.junit.runner.RunWith;
import org.robolectric.RobolectricTestRunner;
import org.robolectric.annotation.Config;

/**
 * The instructions, round and end screens of a game, drawn on their own with a fake host (#283).
 */
@RunWith(RobolectricTestRunner.class)
@Config(sdk = 35)
public final class GameScreensTest {
  @Rule public final TestHooks hooks = new TestHooks();

  private ScreenRig rig;
  private GameScreens screens;
  private GameRound round;

  @Before
  public void openGame() throws Exception {
    rig = new ScreenRig();
    screens = new GameScreens(rig.activity, rig.host, rig.views, rig.pictures);
    rig.host.game = rig.game("Les étoiles à compter");
    round = (GameRound) Round.start(rig.host.game);
    rig.host.round = round;
    rig.host.screen = Screen.ROUND;
  }

  @Test
  public void theInstructionsShowTheTitleAndPlayStartsARound() {
    screens.renderInstructions(rig.content);

    assertTrue(rig.hasText("Les étoiles à compter"));
    assertEquals(0, rig.host.roundsStarted);
    rig.tap("Jouer");
    assertEquals(1, rig.host.roundsStarted);
  }

  @Test
  public void aRightAnswerSavesRendersFreshAndIsRead() {
    screens.renderRoundScreen(rig.content, false);

    rig.tap(round.question().answer);

    assertTrue(round.isAnswered());
    assertEquals(1, rig.host.saves);
    assertEquals(List.of(true), rig.host.renders);
    assertEquals(List.of(true), rig.host.answersRead);
    assertEquals(List.of(FoleyPlayer.Sound.CHIME), rig.host.foleySounds);
  }

  @Test
  public void aWrongAnswerIsReadAsARetryHint() {
    screens.renderRoundScreen(rig.content, false);
    String answer = round.question().answer;
    String wrong = null;
    for (String choice : round.question().choices) if (!choice.equals(answer)) wrong = choice;

    rig.tap(wrong);

    assertFalse(round.isAnswered());
    assertEquals(List.of(false), rig.host.answersRead);
    assertEquals(List.of(true), rig.host.renders);
    assertTrue(rig.host.foleySounds.isEmpty());
  }

  @Test
  public void nextMovesOnAndFinishEndsTheRound() {
    round.answer(round.question().answer);
    screens.renderRoundScreen(rig.content, false);
    rig.tap("Suivant");
    assertEquals(1, round.questionIndex());
    assertEquals(List.of(Screen.ROUND), rig.host.shown);
    assertEquals(List.of(FoleyPlayer.Sound.PAGE), rig.host.foleySounds);
    assertEquals(0, rig.host.finishes);

    while (!round.isLastQuestion()) {
      round.answer(round.question().answer);
      round.advanceToNextQuestion();
    }
    round.answer(round.question().answer);
    rig.page();
    screens.renderRoundScreen(rig.content, false);
    rig.tap("Terminer");

    assertEquals(1, rig.host.finishes);
  }

  @Test
  public void feedbackIsAnnouncedOnAFreshRenderButNotOnARebuild() {
    round.answer(round.question().answer);

    screens.renderRoundScreen(rig.content, false);
    assertTrue(rig.host.announced.isEmpty());

    rig.page();
    screens.renderRoundScreen(rig.content, true);
    assertEquals(List.of(round.feedbackMessage()), rig.host.announced);
  }

  @Test
  public void theEndScreenShowsTheScoreAndLeadsBackToTheCatalogue() {
    while (!round.isComplete()) {
      round.answer(round.question().answer);
      if (!round.isLastQuestion()) round.advanceToNextQuestion();
    }

    screens.renderComplete(rig.content);

    int maximum = GameRound.maximum(round.itemCount());
    assertTrue(rig.hasText("Tes points : " + maximum + "/" + maximum));
    rig.tap("Retour au catalogue");
    assertEquals(List.of(Screen.CATALOGUE), rig.host.shown);
  }

  private String wrongChoice() {
    for (String choice : round.question().choices) {
      if (!choice.equals(round.question().answer)) return choice;
    }
    throw new AssertionError("No wrong choice");
  }

  private String points(int score) {
    return rig.activity.getString(
        R.string.points_score, score, GameRound.maximum(round.questionCount()));
  }

  private void nextQuestion() {
    round.answer(round.question().answer);
    round.advanceToNextQuestion();
  }

  @Test
  public void theSameWrongChoiceTwiceCountsOneTry() {
    screens.renderRoundScreen(rig.content, false);
    String wrong = wrongChoice();

    rig.tap(wrong);
    // The host redraws after a try; a double tap lands on the redrawn, disabled button.
    rig.page();
    screens.renderRoundScreen(rig.content, true);
    assertThrows(AssertionError.class, () -> rig.tap(wrong));

    assertEquals(List.of(1), round.attemptCounts().subList(0, 1));
    assertEquals(1, rig.host.saves);
    assertFalse(round.answer(wrong));
    assertEquals(List.of(1), round.attemptCounts().subList(0, 1));
    // A different wrong choice, or the right one, is still counted.
    assertTrue(round.answer(round.question().answer));
    assertEquals(List.of(2), round.attemptCounts().subList(0, 1));
  }

  @Test
  public void aTriedChoiceIsSavedAndRestored() throws Exception {
    round.answer(wrongChoice());

    ExerciseProgress saved = ExerciseProgress.fromJson(round.progress().toJson());
    GameRound restored = (GameRound) Round.resume(rig.host.game, saved);

    assertNotNull(restored);
    int tried = round.question().choices.indexOf(wrongChoice());
    assertEquals(List.of(tried), saved.tried);
    assertTrue(restored.isTried(tried));
    assertFalse(restored.answer(wrongChoice()));
  }

  @Test
  public void aSavedPlaceWithoutTriedAnswersStillLoads() throws Exception {
    round.answer(wrongChoice());
    round.answer(round.question().answer);
    nextQuestion();
    JSONObject json = round.progress().toJson();
    assertFalse(json.has("tried"));

    GameRound restored = (GameRound) Round.resume(rig.host.game, ExerciseProgress.fromJson(json));

    assertNotNull(restored);
    assertEquals(round.questionIndex(), restored.questionIndex());
  }

  @Test
  public void triedAnswersThatDoNotFitTheQuestionAreRejected() throws Exception {
    round.answer(wrongChoice());
    ExerciseProgress place = round.progress();
    int right = round.question().choices.indexOf(round.question().answer);
    int outside = round.question().choices.size();

    assertNull(Round.resume(rig.host.game, place.withTried(List.of(right))));
    assertNull(Round.resume(rig.host.game, place.withTried(List.of(outside))));
    assertNull(Round.resume(rig.host.game, place.withTried(List.of(-1))));
    assertNull(Round.resume(rig.host.game, place.withTried(List.of(0, 1, 2))));
  }

  @Test
  public void theQuestionScreenShowsThePointsBeforeAnyTry() {
    screens.renderRoundScreen(rig.content, false);

    assertTrue(rig.visibleTexts().toString(), rig.hasText(points(0)));
    assertFalse(round.feedbackMessage() != null);
  }

  @Test
  public void thePreviousQuestionButtonAppearsFromTheSecondQuestion() {
    screens.renderRoundScreen(rig.content, false);
    assertFalse(rig.hasText(rig.activity.getString(R.string.previous_question)));

    nextQuestion();
    rig.page();
    screens.renderRoundScreen(rig.content, false);

    assertTrue(rig.hasText(rig.activity.getString(R.string.previous_question)));
    rig.tap(rig.activity.getString(R.string.previous_question));
    assertEquals(0, rig.host.reviewPosition);
    assertEquals(0, rig.host.saves);
  }

  @Test
  public void aReviewedQuestionShowsItsRightAnswerAndDisablesItsChoices() {
    GameDefinition.Question first = round.question();
    round.answer(wrongChoice());
    round.answer(first.answer);
    round.advanceToNextQuestion();
    ExerciseProgress before = round.progress();
    rig.host.reviewPosition = 0;

    screens.renderRoundScreen(rig.content, false);

    assertTrue(
        rig.hasText(rig.activity.getString(R.string.question_progress, 1, round.questionCount())));
    assertTrue(rig.hasText(first.prompt));
    assertTrue(rig.hasText(rig.activity.getString(R.string.right_answer, first.answer)));
    // The right choice is marked, and no choice can be tapped.
    assertTrue(rig.hasText(rig.activity.getString(R.string.matched_tile, first.answer)));
    for (String choice : first.choices) {
      assertThrows(AssertionError.class, () -> rig.tap(choice));
      assertThrows(
          AssertionError.class,
          () -> rig.tap(rig.activity.getString(R.string.matched_tile, choice)));
    }
    // One try wrong, one right: the question won 1 point.
    assertTrue(rig.hasText(rig.activity.getString(R.string.points_gain, 1)));
    assertTrue(rig.hasText(points(1)));
    assertFalse(rig.hasText(rig.activity.getString(R.string.previous_question)));
    assertEquals(0, rig.host.saves);
    assertEquals(before.attempts, round.progress().attempts);
  }

  @Test
  public void reviewMovesForwardAndBackToTheQuestionInPlay() {
    nextQuestion();
    nextQuestion();
    ExerciseProgress before = round.progress();
    rig.host.reviewPosition = 0;
    screens.renderRoundScreen(rig.content, false);

    rig.tap(rig.activity.getString(R.string.next_question));
    assertEquals(1, rig.host.reviewPosition);

    rig.page();
    screens.renderRoundScreen(rig.content, false);
    assertTrue(rig.hasText(rig.activity.getString(R.string.previous_question)));
    rig.tap(rig.activity.getString(R.string.back_to_question));
    assertEquals(-1, rig.host.reviewPosition);

    assertEquals(0, rig.host.saves);
    assertEquals(before.questionIndex, round.progress().questionIndex);
    assertEquals(before.attempts, round.progress().attempts);
  }

  @Test
  public void completedPromptReplacesBlankWithStyledAnswerInRoundScreen() throws Exception {
    rig.host.game =
        syntheticGame(
            "synthetic-blank",
            "P3",
            "Aujourd’hui, nous … à la piscine.",
            new String[] {"allons", "va", "allez"},
            "allons",
            "Exemple : nous allons");
    GameRound blankRound = (GameRound) Round.start(rig.host.game);
    GameDefinition.Question blank = blankRound.question();
    assertTrue("expected a blank prompt", blank.prompt.contains("…"));
    rig.host.round = blankRound;
    blankRound.answer(blank.answer);

    rig.page();
    screens.renderRoundScreen(rig.content, true);

    String expected = blank.prompt.replaceFirst("…", blank.answer);
    android.widget.TextView heading = findText(rig.content, expected);
    assertNotNull("prompt heading should show completed sentence: " + expected, heading);
    assertTrue(heading.getText() instanceof Spanned);
    Spanned spanned = (Spanned) heading.getText();
    int answerStart = expected.indexOf(blank.answer);
    int answerEnd = answerStart + blank.answer.length();
    BackgroundColorSpan[] bg = spanned.getSpans(0, spanned.length(), BackgroundColorSpan.class);
    ForegroundColorSpan[] fg = spanned.getSpans(0, spanned.length(), ForegroundColorSpan.class);
    android.text.style.StyleSpan[] style =
        spanned.getSpans(0, spanned.length(), android.text.style.StyleSpan.class);
    assertEquals(1, bg.length);
    assertEquals(Look.COLORS.goodSoft(), bg[0].getBackgroundColor());
    assertEquals(answerStart, spanned.getSpanStart(bg[0]));
    assertEquals(answerEnd, spanned.getSpanEnd(bg[0]));
    assertEquals(1, fg.length);
    assertEquals(Look.COLORS.goodInk(), fg[0].getForegroundColor());
    assertEquals(1, style.length);
    assertEquals(android.graphics.Typeface.BOLD, style[0].getStyle());

    // Underscore and three-dot blank markers also fill cleanly.
    GameDefinition underscore =
        syntheticGame(
            "synthetic-underscore",
            "P3",
            "Le chat ___ vite.",
            new String[] {"court", "courent"},
            "court",
            "Exemple");
    assertEquals(
        "Le chat court vite.",
        GameScreens.completedPrompt(underscore.questions.get(0), Look.COLORS).toString());
    GameDefinition dots =
        syntheticGame(
            "synthetic-dots",
            "P3",
            "Nous ... contents.",
            new String[] {"sommes", "êtes"},
            "sommes",
            "Exemple");
    assertEquals(
        "Nous sommes contents.",
        GameScreens.completedPrompt(dots.questions.get(0), Look.COLORS).toString());

    // A prompt without a blank stays unchanged.
    assertEquals(
        round.question().prompt, GameScreens.completedPrompt(round.question(), Look.COLORS));
  }

  private static android.widget.TextView findText(ViewGroup group, String label) {
    for (int i = 0; i < group.getChildCount(); i++) {
      View child = group.getChildAt(i);
      if (child instanceof android.widget.TextView text
          && !(child instanceof Button)
          && label.equals(text.getText().toString())) return text;
      if (child instanceof ViewGroup nested) {
        android.widget.TextView found = findText(nested, label);
        if (found != null) return found;
      }
    }
    return null;
  }

  @Test
  public void aWrongTryNudgesOnlyThatChoiceOnceOnTheFreshRender() {
    Cheer.enabled = true;
    screens.renderRoundScreen(rig.content, false);
    String wrong = wrongChoice();

    rig.tap(wrong);
    rig.page();
    screens.renderRoundScreen(rig.content, true);
    Button wrongButton = findButton(rig.content, wrong);
    assertNotNull(wrongButton);
    assertNotNull("newly tried wrong choice should nudge", wrongButton.getTag(R.id.nudge));
    for (String choice : round.question().choices) {
      if (!choice.equals(wrong)) {
        Button other = findButton(rig.content, choice);
        assertNull("other choices must not nudge", other.getTag(R.id.nudge));
      }
    }

    // A non-fresh rebuild (e.g. rotation) must not nudge again.
    rig.page();
    screens.renderRoundScreen(rig.content, false);
    assertNull(findButton(rig.content, wrong).getTag(R.id.nudge));
  }

  @Test
  public void lowerPrimaryRepeatPlayKeepsWorkedExampleExpanded() {
    LocalData.Child child = addChild("Léo");
    rig.host.selectedChild = child;
    assertTrue(
        rig.host.localData.finishRound(
            child, rig.host.game.id, rig.host.game.revision, 4, 8, 8, 10, 1000L));

    rig.page();
    screens.renderInstructions(rig.content);

    assertFalse(rig.hasText(rig.activity.getString(R.string.show_example)));
    assertTrue(rig.hasText(rig.host.game.workedExample));
  }

  @Test
  public void upperPrimaryFirstPlayKeepsWorkedExampleExpanded() throws Exception {
    LocalData.Child child = addChild("Mia");
    rig.host.selectedChild = child;
    rig.host.game =
        syntheticGame(
            "synthetic-p4-first",
            "P4",
            "Combien font 7 × 8 ?",
            new String[] {"54", "56", "63"},
            "56",
            "Exemple : 7 × 8 = 56");
    assertEquals(0, rig.host.currentGameAttempts());

    rig.page();
    screens.renderInstructions(rig.content);

    assertFalse(rig.hasText(rig.activity.getString(R.string.show_example)));
    assertTrue(rig.hasText(rig.host.game.workedExample));
  }

  @Test
  public void upperPrimaryRepeatPlayCollapsesWorkedExampleAndTogglesAndResetsPerGame()
      throws Exception {
    LocalData.Child child = addChild("Zoé");
    rig.host.selectedChild = child;
    GameDefinition first =
        syntheticGame(
            "synthetic-p4-one",
            "P4",
            "Combien font 7 × 8 ?",
            new String[] {"54", "56", "63"},
            "56",
            "Exemple : 7 × 8 = 56");
    GameDefinition second =
        syntheticGame(
            "synthetic-p4-two",
            "P4",
            "Quel est le pluriel de cheval ?",
            new String[] {"chevals", "chevaux", "chevaus"},
            "chevaux",
            "Exemple : un journal, des journaux");
    assertTrue(rig.host.localData.finishRound(child, first.id, first.revision, 4, 8, 8, 10, 1000L));
    assertTrue(
        rig.host.localData.finishRound(child, second.id, second.revision, 4, 8, 8, 10, 2000L));

    String showLabel = rig.activity.getString(R.string.show_example);
    String hideLabel = rig.activity.getString(R.string.hide_example);

    rig.host.game = first;
    rig.page();
    screens.renderInstructions(rig.content);

    Button toggle = findButton(rig.content, showLabel);
    assertNotNull("repeat play of P4 game should show collapsible toggle", toggle);
    assertFalse("worked example should be collapsed initially", rig.hasText(first.workedExample));

    // Toggle open.
    rig.tap(showLabel);
    assertTrue(rig.hasText(first.workedExample));
    assertTrue(rig.hasText(hideLabel));

    // Toggle closed again.
    rig.tap(hideLabel);
    assertFalse(rig.hasText(first.workedExample));
    assertTrue(rig.hasText(showLabel));

    // Expand again, then switch to another game: it must reset to collapsed.
    rig.tap(showLabel);
    assertTrue(rig.hasText(first.workedExample));
    rig.host.game = second;
    rig.page();
    screens.renderInstructions(rig.content);
    assertTrue(rig.hasText(showLabel));
    assertFalse(rig.hasText(second.workedExample));

    // Switching child on the same game must also start collapsed.
    rig.tap(showLabel);
    assertTrue(rig.hasText(second.workedExample));
    LocalData.Child otherChild = addChild("Noé");
    assertTrue(
        rig.host.localData.finishRound(otherChild, second.id, second.revision, 4, 8, 8, 10, 3000L));
    rig.host.selectedChild = otherChild;
    rig.page();
    screens.renderInstructions(rig.content);
    assertTrue(rig.hasText(showLabel));
    assertFalse(rig.hasText(second.workedExample));

    // P3 (gradeIndex 2) is lower than P4 (gradeIndex 3) and stays expanded even on repeat play.
    GameDefinition p3 =
        syntheticGame(
            "synthetic-p3-repeat",
            "P3",
            "Combien font 3 + 4 ?",
            new String[] {"6", "7", "8"},
            "7",
            "Exemple P3 : 3 + 4 = 7");
    assertTrue(rig.host.localData.finishRound(otherChild, p3.id, p3.revision, 4, 8, 8, 10, 4000L));
    rig.host.game = p3;
    rig.page();
    screens.renderInstructions(rig.content);
    assertFalse(rig.hasText(showLabel));
    assertTrue(rig.hasText(p3.workedExample));
  }

  @Test
  public void multiRowCountingStarsNumberAcrossRowsAndPersistAcrossWrongTry() {
    Cheer.enabled = false;
    // Advance to a multi-row counting question in the P1 starter (Q2 has two rows of stars).
    while (round.question().visualRows.size() < 2 && !round.isLastQuestion()) {
      round.answer(round.question().answer);
      round.advanceToNextQuestion();
    }
    assertTrue("expected a multi-row star question", round.question().visualRows.size() >= 2);

    rig.page();
    screens.renderRoundScreen(rig.content, false);
    List<StarFrame> frames = findStarFrames(rig.content);
    assertTrue(frames.size() >= 2);
    frames.get(0).tapStar(0);
    frames.get(0).tapStar(1);
    frames.get(1).tapStar(0);
    assertEquals(1, frames.get(0).countNumber(0));
    assertEquals(2, frames.get(0).countNumber(1));
    assertEquals(3, frames.get(1).countNumber(0));
    assertEquals(
        List.of(FoleyPlayer.Sound.TAP, FoleyPlayer.Sound.TAP, FoleyPlayer.Sound.TAP),
        rig.host.foleySounds);

    // A wrong answer re-renders the same question and must preserve the child's counted stars.
    round.answer(wrongChoice());
    rig.page();
    screens.renderRoundScreen(rig.content, true);
    List<StarFrame> afterWrong = findStarFrames(rig.content);
    assertEquals(1, afterWrong.get(0).countNumber(0));
    assertEquals(2, afterWrong.get(0).countNumber(1));
    assertEquals(3, afterWrong.get(1).countNumber(0));

    // Advancing to the next question resets the counter.
    round.answer(round.question().answer);
    if (!round.isLastQuestion()) {
      round.advanceToNextQuestion();
      rig.page();
      screens.renderRoundScreen(rig.content, false);
      List<StarFrame> nextFrames = findStarFrames(rig.content);
      if (!nextFrames.isEmpty()) assertEquals(0, nextFrames.get(0).countNumber(0));
    }
  }

  private static List<StarFrame> findStarFrames(ViewGroup group) {
    List<StarFrame> out = new java.util.ArrayList<>();
    for (int i = 0; i < group.getChildCount(); i++) {
      View child = group.getChildAt(i);
      if (child instanceof StarFrame frame) out.add(frame);
      else if (child instanceof ViewGroup nested) out.addAll(findStarFrames(nested));
    }
    return out;
  }

  private LocalData.Child addChild(String name) {
    assertEquals(LocalData.AddResult.ADDED, rig.host.localData.addChild(name));
    rig.host.localData.loadChildren();
    for (LocalData.Child child : rig.host.localData.children()) {
      if (child.name.equals(name)) return child;
    }
    throw new AssertionError("Child not added: " + name);
  }

  private GameDefinition syntheticGame(
      String id, String year, String prompt, String[] choices, String answer, String workedExample)
      throws Exception {
    org.json.JSONArray choiceArray = new org.json.JSONArray();
    for (String choice : choices) choiceArray.put(choice);
    org.json.JSONObject question =
        new org.json.JSONObject()
            .put("prompt", prompt)
            .put("visualRows", new org.json.JSONArray())
            .put("choices", choiceArray)
            .put("answer", answer)
            .put("correctFeedback", "Bravo !")
            .put("retryFeedback", "Essaie encore.");
    org.json.JSONObject json =
        new org.json.JSONObject()
            .put("schemaVersion", 1)
            .put("id", id)
            .put("revision", 1)
            .put("year", year)
            .put("type", "tap-to-choose")
            .put("title", "Jeu de test")
            .put("objective", "Tester.")
            .put("instructions", "Choisis la bonne réponse.")
            .put("workedExample", workedExample)
            .put("completionMessage", "Bravo !")
            .put("questions", new org.json.JSONArray().put(question));
    byte[] bytes = json.toString().getBytes(java.nio.charset.StandardCharsets.UTF_8);
    try (java.io.InputStream input = new java.io.ByteArrayInputStream(bytes)) {
      return GameDefinition.load(input, rig.activity);
    }
  }

  @Test
  @Config(qualifiers = "w1100dp-h800dp-land-hdpi")
  @org.robolectric.annotation.GraphicsMode(org.robolectric.annotation.GraphicsMode.Mode.NATIVE)
  public void retryFeedbackUsesCuriousSnailAndCompletionUsesProudSnail() throws Exception {
    round.answer(wrongChoice());
    screens.renderRoundScreen(rig.content, true);
    Bitmap curious = rig.pictures.get(Look.mascotCurious());
    assertNotNull(curious);
    assertTrue(hasImageBitmap(rig.content, curious));

    rig.page();
    while (!round.isComplete()) {
      round.answer(round.question().answer);
      if (!round.isLastQuestion()) round.advanceToNextQuestion();
    }
    screens.renderComplete(rig.content);
    Bitmap proud = rig.pictures.get(Look.mascotProud());
    assertNotNull(proud);
    assertTrue(hasImageBitmap(rig.content, proud));

    // A non-story game on a wide screen frames the proud snail with the completion wreath.
    rig.host.game =
        syntheticGame(
            "synthetic-wreath",
            "P1",
            "Combien font 1 + 1 ?",
            new String[] {"1", "2", "3"},
            "2",
            "Exemple : 1 + 1 = 2");
    GameRound nonStoryRound = (GameRound) Round.start(rig.host.game);
    nonStoryRound.answer("2");
    rig.host.round = nonStoryRound;
    rig.page();
    screens.renderComplete(rig.content);
    Bitmap wreath = rig.pictures.get(Look.emblemWreath());
    assertNotNull(wreath);
    assertTrue("Expected completion wreath on wide screen", hasImageBitmap(rig.content, wreath));
  }

  @Test
  @Config(qualifiers = "w1100dp-h800dp-land-hdpi")
  @org.robolectric.annotation.GraphicsMode(org.robolectric.annotation.GraphicsMode.Mode.NATIVE)
  public void trailViewDrawsFinishFlowerOnlyBeforeFinalStep() {
    Bitmap snail = Bitmap.createBitmap(16, 16, Bitmap.Config.ARGB_8888);
    snail.eraseColor(0xff2f7f74);
    Bitmap flower = Bitmap.createBitmap(16, 16, Bitmap.Config.ARGB_8888);
    flower.eraseColor(0xffff00ff);

    TrailView trail = new TrailView(rig.activity, rig.views, snail, flower);
    trail.measure(
        View.MeasureSpec.makeMeasureSpec(400, View.MeasureSpec.EXACTLY),
        View.MeasureSpec.makeMeasureSpec(100, View.MeasureSpec.AT_MOST));
    trail.layout(0, 0, trail.getMeasuredWidth(), trail.getMeasuredHeight());

    // In-progress round (done < steps): flower pixels appear on the finish stone.
    trail.show(round);
    Bitmap inProgress =
        Bitmap.createBitmap(trail.getWidth(), trail.getHeight(), Bitmap.Config.ARGB_8888);
    trail.draw(new android.graphics.Canvas(inProgress));
    assertTrue("Expected finish flower pixels when done < steps", hasColor(inProgress, 0xffff00ff));

    // Completed round (done == steps): snail replaces the finish flower.
    while (!round.isComplete()) {
      round.answer(round.question().answer);
      if (!round.isLastQuestion()) round.advanceToNextQuestion();
    }
    trail.show(round);
    Bitmap finished =
        Bitmap.createBitmap(trail.getWidth(), trail.getHeight(), Bitmap.Config.ARGB_8888);
    trail.draw(new android.graphics.Canvas(finished));
    assertFalse("Finish flower must hide when done == steps", hasColor(finished, 0xffff00ff));
  }

  private static boolean hasColor(Bitmap bitmap, int color) {
    for (int y = 0; y < bitmap.getHeight(); y++) {
      for (int x = 0; x < bitmap.getWidth(); x++) {
        if (bitmap.getPixel(x, y) == color) return true;
      }
    }
    return false;
  }

  private static boolean hasImageBitmap(ViewGroup group, Bitmap expected) {
    for (int i = 0; i < group.getChildCount(); i++) {
      View child = group.getChildAt(i);
      if (child instanceof ImageView image
          && image.getDrawable() instanceof BitmapDrawable drawable
          && drawable.getBitmap() == expected) {
        return true;
      }
      if (child instanceof ViewGroup nested && hasImageBitmap(nested, expected)) {
        return true;
      }
    }
    return false;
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
