package be.hershalpandya.appforkids;

import android.content.Context;
import android.graphics.Typeface;
import android.graphics.drawable.Drawable;
import android.text.SpannableStringBuilder;
import android.text.Spanned;
import android.text.style.BackgroundColorSpan;
import android.text.style.ForegroundColorSpan;
import android.text.style.StyleSpan;
import android.util.TypedValue;
import android.view.Gravity;
import android.view.View;
import android.widget.Button;
import android.widget.FrameLayout;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.TextView;
import java.util.ArrayList;
import java.util.List;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/** A game's instructions, its rounds and its end, with the pieces they share. */
final class GameScreens {
  private static final Pattern BLANK_PATTERN = Pattern.compile("_{2,}|…|\\.{3}");

  /** Upper primary starts at P4 (index 3; P1=0, P2=1, P3=2) (#370). */
  private static final int UPPER_PRIMARY_GRADE_INDEX = 3;

  private static final class PendingNudge {
    private final GameRound round;
    private final int questionIndex;
    private final int choiceIndex;

    PendingNudge(GameRound round, int questionIndex, int choiceIndex) {
      this.round = round;
      this.questionIndex = questionIndex;
      this.choiceIndex = choiceIndex;
    }

    GameRound round() {
      return round;
    }

    int questionIndex() {
      return questionIndex;
    }

    int choiceIndex() {
      return choiceIndex;
    }
  }

  private final Context context;
  private final ScreenHost host;
  private final Views views;
  private final Pictures pictures;
  private final Look.Palette c = Look.COLORS;

  /** The current round's trail; each drawing of the round screen makes a new one. */
  private TrailView trail;

  /** Choice just tried wrongly, nudged once on the next fresh render (#370). */
  private PendingNudge pendingNudge;

  /** Shared counting-star state for the current question, preserved across wrong tries (#370). */
  private GameRound starCounterRound;

  private int starCounterQuestion = -1;
  private StarFrame.Counter starCounter;

  /** Child+game key whose worked example toggle state is held, and whether expanded (A4, #370). */
  private String exampleStateKey;

  private boolean exampleExpanded;

  GameScreens(Context context, ScreenHost host, Views views, Pictures pictures) {
    this.context = context;
    this.host = host;
    this.views = views;
    this.pictures = pictures;
  }

  void renderInstructions(LinearLayout content) {
    pendingNudge = null;
    starCounterRound = null;
    starCounterQuestion = -1;
    starCounter = null;
    Views.Panes instructions = views.panes(content, 3, 2);
    boolean roomy = views.size().roomy();
    boolean larger = roomy && shortInstructions();
    GameDefinition game = host.game();
    String childKey = host.selectedChild() == null ? "" : host.selectedChild().id;
    String stateKey = childKey + ":" + game.id;
    boolean collapsible =
        GameDefinition.gradeIndex(game.year) >= UPPER_PRIMARY_GRADE_INDEX
            && host.currentGameAttempts() >= 1;
    if (!collapsible) {
      exampleStateKey = stateKey;
      exampleExpanded = true;
    } else if (!stateKey.equals(exampleStateKey)) {
      exampleStateKey = stateKey;
      exampleExpanded = false;
    }
    host.speakers().add(views.title(instructions.start, game.title, 38), ClipKeys.title(game.id));
    if (game.story != null) storyLine(instructions.start, game.story.intro(), false, larger);
    LinearLayout example = views.card(instructions.start, c.task());
    // The example takes the panel's spare height, so no empty band is left under it.
    views.takeSpareHeight(example);
    TextView task = views.body(example, game.instructions);
    boolean largest = larger && fewWords();
    if (larger) task.setTextSize(largest ? 28 : 26);
    host.speakers().add(task, ClipKeys.instructions(game.id));
    Button toggle =
        collapsible
            ? views.makeButton(
                context.getString(exampleExpanded ? R.string.hide_example : R.string.show_example),
                roomy ? 22 : 18,
                false,
                () -> {})
            : null;
    if (toggle != null) views.add(example, toggle, 14);
    TextView workedExample =
        views.heading(example, game.workedExample, largest ? 48 : larger ? 40 : 28);
    present(workedExample, game.workedExamplePresentation);
    if (game.workedExamplePresentation.clip() == null) {
      host.speakers().add(workedExample, ClipKeys.workedExample(game.id));
    }
    if (toggle != null) {
      workedExample.setVisibility(exampleExpanded ? View.VISIBLE : View.GONE);
      toggle.setOnClickListener(
          v -> {
            exampleExpanded = !exampleExpanded;
            toggle.setText(exampleExpanded ? R.string.hide_example : R.string.show_example);
            workedExample.setVisibility(exampleExpanded ? View.VISIBLE : View.GONE);
            host.speakers().refresh();
          });
      host.speakers()
          .add(
              toggle,
              () ->
                  new ReadAloudPlayer.Clip(
                      exampleExpanded ? ClipKeys.HIDE_EXAMPLE : ClipKeys.SHOW_EXAMPLE,
                      toggle.getText().toString()));
    }
    if (game.picture != null) views.picture(example, game.picture, 220);

    // The invitation to play: the guide, then « Jouer », and the way out apart at the bottom. A
    // game with a story already has the snail beside its story line.
    LinearLayout invitation = instructions.end;
    if (views.size().wide()) views.spacer(invitation);
    if (host.game().story == null) mascot(invitation, false, roomy ? 260 : 150);
    Button play =
        views.button(
            invitation,
            context.getString(R.string.play),
            roomy ? 30 : 26,
            true,
            R.drawable.symbol_play,
            host::startRound);
    views.grow(play, 96);
    host.speakers().add(play, "play");
    if (views.size().wide()) views.spacer(invitation);
    catalogueButton(invitation);
  }

  /** So few words that they would look lost in the panel at the larger size too. */
  private boolean fewWords() {
    return host.game().story == null
        && host.game().instructions.length() + host.game().workedExample.length() <= 90;
  }

  /** Few enough words to be set larger and still all show without scrolling. */
  private boolean shortInstructions() {
    GameDefinition game = host.game();
    int length = game.instructions.length() + game.workedExample.length();
    if (game.story != null) length += game.story.intro().length();
    return game.picture == null && length <= 200;
  }

  void renderRoundScreen(LinearLayout content, boolean fresh) {
    exampleStateKey = null;
    addTrail(content);
    if (host.game().type == GameDefinition.Type.MATCHING) {
      new MatchingBoard(context, host, views, this, content);
    } else if (host.game().type == GameDefinition.Type.SORTING) {
      new SortingBoard(context, host, views, this, content);
    } else if (host.reviewPosition() >= 0) {
      renderReview(content, (GameRound) host.round(), host.reviewPosition());
    } else {
      renderRound(content, fresh);
    }
  }

  private void addTrail(LinearLayout content) {
    trail =
        new TrailView(
            context,
            views,
            pictures.get(Look.mascot(false)),
            pictures.get(Look.emblemFinishFlower()));
    views.add(content, trail, 0);
    ((LinearLayout.LayoutParams) trail.getLayoutParams()).bottomMargin =
        views.dp(views.size().roomy() ? 10 : 6);
    refreshTrail();
  }

  /** Moves the snail to the last question, pair or card done. A board calls it after each move. */
  void refreshTrail() {
    // A board drawn on its own, as its tests draw it, has no trail above it.
    if (trail != null) trail.show(host.round());
  }

  void renderComplete(LinearLayout content) {
    pendingNudge = null;
    exampleStateKey = null;
    starCounterRound = null;
    starCounterQuestion = -1;
    starCounter = null;
    // The path the child just walked, with the snail at its end.
    addTrail(content);
    Views.Panes complete = views.panes(content, 1, 1);
    // Both sides sit in the middle of their panel, so neither leaves all its room underneath.
    if (views.size().wide()) {
      complete.start.setGravity(Gravity.CENTER_VERTICAL);
      complete.end.setGravity(Gravity.CENTER_VERTICAL);
    }
    int actionSize = views.size().cramped() ? 16 : 26;
    host.speakers()
        .add(
            views.title(
                complete.start, context.getString(R.string.game_over), actionSize == 16 ? 26 : 42),
            ClipKeys.GAME_OVER);
    present(
        views.body(complete.start, host.game().completionMessage),
        host.game().completionPresentation);
    TextView score =
        views.body(
            complete.start,
            context.getString(
                R.string.round_score,
                host.round().score(),
                GameRound.maximum(host.round().itemCount())));
    if (views.size().roomy()) {
      score.setTextSize(30);
      score.setTypeface(Typeface.DEFAULT_BOLD);
      views.setSymbol(score, R.drawable.symbol_point);
      score.setGravity(Gravity.CENTER_VERTICAL);
    }
    // The story's ending, told by the snail, takes the place of the standalone snail.
    ImageView cheering =
        host.game().story != null
            ? storyLine(complete.start, host.game().story.ending(), true, views.size().roomy())
            : mascotWithWreath(complete.start, views.size().roomy() ? 320 : 230);
    Cheer.play(cheering, host.cheerEarned());
    Button replay =
        views.button(
            complete.end,
            context.getString(R.string.replay),
            actionSize,
            true,
            R.drawable.symbol_replay,
            host::startRound);
    views.grow(replay, 96);
    host.speakers().add(replay, "replay");
    // Secondary and set apart: playing again is the main thing to do here.
    Button catalogue =
        views.withSymbol(
            views.makeButton(
                context.getString(R.string.back_to_catalogue),
                actionSize,
                false,
                () -> host.show(Screen.CATALOGUE)),
            R.drawable.symbol_back);
    views.add(complete.end, catalogue, 32);
    host.speakers().add(catalogue, "back-to-catalogue");
  }

  private void renderRound(LinearLayout content, boolean announceFeedback) {
    GameRound round = (GameRound) host.round();
    GameDefinition.Question question = round.question();
    int nudgeIndex = -1;
    if (announceFeedback
        && pendingNudge != null
        && pendingNudge.round() == round
        && pendingNudge.questionIndex() == round.questionIndex()
        && !round.isAnswered()) {
      nudgeIndex = pendingNudge.choiceIndex();
    }
    pendingNudge = null;
    if (starCounterRound != round || starCounterQuestion != round.questionIndex()) {
      starCounterRound = round;
      starCounterQuestion = round.questionIndex();
      starCounter = new StarFrame.Counter();
    }
    // Before a try the points line shows what the question is worth, after one what it is worth
    // or won.
    Views.Panes panes =
        questionLayout(
            content,
            round,
            question,
            round.questionIndex(),
            round.pointsLine(),
            round.isAnswered(),
            starCounter);
    LinearLayout task = panes.start;
    LinearLayout answers = panes.end;

    if (!round.isAnswered()) {
      List<Button> buttons = addChoices(answers, question, i -> answerButton(round, question, i));
      if (nudgeIndex >= 0 && nudgeIndex < buttons.size()) {
        Cheer.nudge(buttons.get(nudgeIndex));
      }
    } else if (!views.size().largeText() && !stackedChoices(question)) {
      // Keep single-row answered choices (such as P1 counting tiles) visible and disabled with the
      // right choice marked; omit stacked rows and 200% text so feedback and Suivant fit on screen.
      addChoices(answers, question, i -> reviewedButton(question, i));
    }

    renderFeedback(
        answers,
        round.feedbackMessage(),
        round.isAnswered(),
        question.presentation(feedbackRole(round.isAnswered())),
        announceFeedback);
    if (round.isAnswered()) {
      boolean last = round.isLastQuestion();
      host.speakers()
          .add(
              views.button(
                  answers,
                  context.getString(last ? R.string.finish : R.string.next),
                  26,
                  true,
                  last ? R.drawable.symbol_finish : R.drawable.symbol_next,
                  () -> {
                    if (host.screen() != Screen.ROUND
                        || host.round() != round
                        || !round.isAnswered()) return;
                    if (host.advance()) {
                      host.playFoley(FoleyPlayer.Sound.PAGE);
                      host.show(Screen.ROUND);
                    } else {
                      host.showEnd();
                    }
                  }),
              last ? "finish" : "next");
    }
    navigation(task, round.questionIndex() - 1);
  }

  /**
   * What a question in play and one looked at again share: two panes, how far along the question at
   * {@code position} is, the question itself, and its points over where the answers go.
   */
  private Views.Panes questionLayout(
      LinearLayout content,
      GameRound round,
      GameDefinition.Question question,
      int position,
      PointsLine points,
      boolean completed,
      StarFrame.Counter counter) {
    // The objects to count on one side, the answers on the other, and the way out under the
    // objects, away from the answers.
    Views.Panes panes = views.panes(content, 1, 1);
    views.body(
        panes.start,
        context.getString(R.string.question_progress, position + 1, round.questionCount()));
    promptAndVisuals(panes.start, question, completed, counter);
    new PointsCard(context, views, panes.end).show(points, R.plurals.question_points);
    return panes;
  }

  /** Makes the button of choice {@code index}. */
  private interface ChoiceButton {
    Button make(int index);
  }

  /** The question's choices in order, each made and dressed by {@code choiceButton}. */
  private List<Button> addChoices(
      LinearLayout answers, GameDefinition.Question question, ChoiceButton choiceButton) {
    boolean stacked = stackedChoices(question);
    LinearLayout choices = choiceList(answers, stacked);
    List<Button> buttons = new ArrayList<>();
    for (int i = 0; i < question.choices.size(); i++) {
      Button button = choiceButton.make(i);
      growChoice(button, stacked, question.choices.size());
      addChoice(choices, stacked, i, button);
      present(button, question.choicePresentation(i));
      buttons.add(button);
    }
    // Side by side, a word of four wide letters (« dans ») is wider than its tile.
    if (!stacked) keepWordsWhole(choices, buttons);
    return buttons;
  }

  /** Choice {@code index} of the question in play: a tap tries it. */
  private Button answerButton(GameRound round, GameDefinition.Question question, int index) {
    String choice = question.choices.get(index);
    Button button =
        views.makeButton(
            choice,
            40,
            false,
            () -> {
              if (host.screen() != Screen.ROUND || host.round() != round || round.isAnswered())
                return;
              // A wrong choice tried before costs nothing: the child may have tapped twice.
              if (!host.answer(choice)) return;
              if (!round.isAnswered()) {
                pendingNudge = new PendingNudge(round, round.questionIndex(), index);
              } else {
                host.playFoley(FoleyPlayer.Sound.CHIME);
              }
              host.render(true);
              host.readAnswer(
                  round.isAnswered(),
                  round.sourceIndex(),
                  round.feedbackMessage(),
                  question.presentation(feedbackRole(round.isAnswered())));
            });
    // A wrong choice already tried stays on screen, disabled, so the child sees it was tried.
    if (round.isTried(index)) button.setEnabled(false);
    return button;
  }

  /** Choice {@code index} of an earlier question: disabled, the right one marked. */
  private Button reviewedButton(GameDefinition.Question question, int index) {
    String choice = question.choices.get(index);
    boolean right = choice.equals(question.answer);
    // Words with their own clip keep their text, so their 🔊 still reads them.
    boolean marked = right && question.choicePresentation(index).clip() == null;
    Button button =
        views.makeButton(
            marked ? context.getString(R.string.matched_tile, choice) : choice,
            40,
            false,
            () -> {});
    button.setEnabled(false);
    if (right) views.styleTile(button, Views.Tile.MATCHED);
    if (marked) button.setContentDescription(context.getString(R.string.right_answer, choice));
    return button;
  }

  /**
   * The question and what it shows. Where there is room, one of them holds the panel: the things to
   * look at fill its spare height, or a question of words alone stands in its middle. What follows
   * then sits at the panel's end. In one column the page keeps its plain reading order.
   */
  private void promptAndVisuals(
      LinearLayout task,
      GameDefinition.Question question,
      boolean completed,
      StarFrame.Counter counter) {
    boolean wordsAlone = views.size().roomy() && !showsThings(question);
    if (wordsAlone) views.spacer(task);
    int size = wordsAlone && question.prompt.length() <= 80 ? 42 : 34;
    TextView heading = views.heading(task, question.prompt, size);
    GamePresentation promptPresentation = question.presentation("prompt");
    if (completed) {
      CharSequence filled = completedPrompt(question, c);
      if (!filled.toString().equals(question.prompt)) {
        heading.setText(filled);
        if (promptPresentation.symbol() != 0) views.setSymbol(heading, promptPresentation.symbol());
        if (promptPresentation.clip() != null) {
          // Reuse the approved prompt clip so every filled sentence does not require a new clip.
          host.speakers()
              .add(
                  heading,
                  () -> new ReadAloudPlayer.Clip(promptPresentation.clip(), question.prompt));
        }
        renderQuestionVisuals(task, question, counter);
        if (wordsAlone) views.spacer(task);
        return;
      }
    }
    present(heading, promptPresentation);
    renderQuestionVisuals(task, question, counter);
    if (wordsAlone) views.spacer(task);
  }

  /**
   * Replaces the first blank marker ({@code …}, {@code ___}, {@code ...}) in {@code
   * question.prompt} with the right answer styled in soft-good background and good-ink foreground
   * (#370). Returns {@code question.prompt} unchanged if it has no blank marker.
   */
  static CharSequence completedPrompt(GameDefinition.Question question, Look.Palette c) {
    Matcher matcher = BLANK_PATTERN.matcher(question.prompt);
    if (!matcher.find()) return question.prompt;
    SpannableStringBuilder out = new SpannableStringBuilder(question.prompt);
    int start = matcher.start();
    int end = start + question.answer.length();
    out.replace(start, matcher.end(), question.answer);
    out.setSpan(
        new BackgroundColorSpan(c.goodSoft()), start, end, Spanned.SPAN_EXCLUSIVE_EXCLUSIVE);
    out.setSpan(new ForegroundColorSpan(c.goodInk()), start, end, Spanned.SPAN_EXCLUSIVE_EXCLUSIVE);
    out.setSpan(new StyleSpan(Typeface.BOLD), start, end, Spanned.SPAN_EXCLUSIVE_EXCLUSIVE);
    return out;
  }

  /** Whether there is a picture, a diagram or something to count, beyond words. */
  private boolean showsThings(GameDefinition.Question question) {
    if (question.picture != null || !question.cakeDiagrams.isEmpty()) return true;
    for (String row : question.visualRows) if (!host.language().isVerbCue(row)) return true;
    return false;
  }

  /**
   * Taller answers where there is room; more than three words in a column need the height. They
   * keep their place when a hint appears under them, so a second tap never lands on another answer.
   */
  private void growChoice(Button button, boolean stacked, int count) {
    if (!stacked) {
      views.grow(button, 220);
      if (views.size().roomy()) button.setTextSize(64);
    } else if (count <= 3) {
      // No taller: under three answers, the longest hint still has to fit the first screen.
      views.grow(button, 80);
    }
  }

  /** Words longer than a short number would break mid-word in a row of three (#96). */
  private boolean stackedChoices(GameDefinition.Question question) {
    for (int i = 0; i < question.choices.size(); i++) {
      GamePresentation presentation = question.choicePresentation(i);
      if (question.choices.get(i).length() > 4
          || presentation.symbol() != 0
          || host.readAloud().hasApprovedClip(presentation, question.choices.get(i))) {
        return true;
      }
    }
    return false;
  }

  private LinearLayout choiceList(LinearLayout answers, boolean stacked) {
    LinearLayout choices = new LinearLayout(context);
    choices.setOrientation(stacked ? LinearLayout.VERTICAL : LinearLayout.HORIZONTAL);
    views.add(answers, choices, 14);
    return choices;
  }

  private void addChoice(LinearLayout choices, boolean stacked, int index, Button button) {
    if (stacked) {
      views.add(choices, button, index == 0 ? 0 : 24);
    } else {
      LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(0, -2, 1);
      if (index > 0) params.setMarginStart(views.dp(24));
      choices.addView(button, params);
    }
  }

  /**
   * « Question précédente », when there is one at {@code previous}, and the way out, away from the
   * answers. Beside each other at normal text on a tablet's width, so a picture above them does not
   * push the way out off the screen (#285); enlarged words need the full width each.
   */
  private void navigation(LinearLayout task, int previous) {
    if (previous < 0) {
      catalogueButton(task);
      return;
    }
    Button back =
        views.withSymbol(
            views.makeButton(
                context.getString(R.string.previous_question),
                BoardChrome.navigationSize(views),
                false,
                () -> {
                  if (host.screen() == Screen.ROUND) host.review(previous);
                }),
            R.drawable.symbol_back);
    // Below this width, half a pane is too narrow for the longest word beside its symbol and 🔊.
    if (!views.size().extraWide() || views.size().largeText()) {
      views.add(task, back, 28);
      host.speakers().add(back, "previous-question");
      catalogueButton(task);
      return;
    }
    LinearLayout row = new LinearLayout(context);
    row.setOrientation(LinearLayout.HORIZONTAL);
    row.setGravity(Gravity.CENTER_VERTICAL);
    row.setBaselineAligned(false);
    views.add(task, row, 28);
    LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(0, -2, 1);
    params.setMarginEnd(views.dp(12));
    row.addView(back, params);
    Button catalogue = BoardChrome.catalogueButton(context, host, views);
    row.addView(catalogue, new LinearLayout.LayoutParams(0, -2, 1));
    host.speakers().add(back, "previous-question");
    host.speakers().add(catalogue, "back-to-catalogue");
  }

  /**
   * An earlier question, to look at and nothing more: its prompt, its choices disabled with the
   * right answer marked in words and a tick, and the points it won. No tap here counts as a try or
   * saves anything. Matching and sorting boards need no such screen: their done pairs and items
   * stay on the board.
   */
  private void renderReview(LinearLayout content, GameRound round, int position) {
    GameDefinition.Question question = round.question(position);
    Views.Panes panes =
        questionLayout(
            content, round, question, position, round.reviewedPointsLine(position), false, null);
    LinearLayout task = panes.start;
    LinearLayout answers = panes.end;
    addChoices(answers, question, i -> reviewedButton(question, i));
    views.body(
        feedbackCard(answers, true), context.getString(R.string.right_answer, question.answer));

    boolean backToQuestion = position + 1 == round.questionIndex();
    Button next =
        views.button(
            answers,
            context.getString(backToQuestion ? R.string.back_to_question : R.string.next_question),
            26,
            true,
            R.drawable.symbol_next,
            () -> {
              if (host.screen() != Screen.ROUND) return;
              if (backToQuestion) host.endReview();
              else host.review(position + 1);
            });
    host.speakers().add(next, backToQuestion ? "back-to-question" : "next-question");
    navigation(task, position - 1);
  }

  /**
   * Shrinks every tile together, a step at a time, while a word would break across two lines («
   * commence-r » on a phone). It checks after every layout of the board, so the « ● » on a chosen
   * word is fitted too. The text stays at least 16sp.
   */
  void keepWordsWhole(LinearLayout board, List<Button> tiles) {
    board.addOnLayoutChangeListener(
        (view, left, top, right, bottom, oldLeft, oldTop, oldRight, oldBottom) -> {
          float size =
              tiles.get(0).getTextSize() / context.getResources().getDisplayMetrics().density;
          boolean split = false;
          for (Button tile : tiles) split |= Views.splitsWord(tile);
          if (split && size > 16 * views.size().fontScale()) {
            // After this layout pass: changing the size asks for another one.
            board.post(
                () -> {
                  for (Button tile : tiles) tile.setTextSize(TypedValue.COMPLEX_UNIT_DIP, size - 2);
                });
          }
        });
  }

  private static String feedbackRole(boolean correct) {
    return correct ? "correctFeedback" : "retryFeedback";
  }

  void present(TextView text, GamePresentation presentation) {
    if (presentation.symbol() != 0) views.setSymbol(text, presentation.symbol());
    if (presentation.clip() != null) host.speakers().add(text, presentation.clip());
  }

  void presentTile(Button tile, String label, GamePresentation presentation) {
    if (presentation.symbol() != 0) views.setSymbol(tile, presentation.symbol());
    if (presentation.clip() != null) {
      ReadAloudPlayer.Clip clip = new ReadAloudPlayer.Clip(presentation.clip(), label);
      host.speakers()
          .add(
              tile,
              () -> clip,
              (text, play) -> views.placeSpeaker(text, play, views.size().speakerUnderWord()));
    }
  }

  private void renderFeedback(
      LinearLayout content,
      String message,
      boolean correct,
      GamePresentation presentation,
      boolean announceFeedback) {
    if (message != null) {
      TextView text = views.body(feedbackCard(content, correct), message);
      if (presentation.symbol() != 0) views.setSymbol(text, presentation.symbol());
      if (presentation.clip() != null) {
        host.speakers()
            .addFeedback(
                text,
                () -> new ReadAloudPlayer.Clip(presentation.clip(), text.getText().toString()));
      }
      if (announceFeedback) {
        host.announce(message);
      }
    }
  }

  /** The way out of a game, set well apart from the answers above it (R5). */
  private void catalogueButton(LinearLayout content) {
    BoardChrome.addCatalogueButton(context, host, views, content);
  }

  /**
   * A feedback card: green with the guide cheering for a right answer, warm yellow with the guide
   * waiting for a retry. The words and symbol say which, so colour is never the only cue.
   */
  LinearLayout feedbackCard(LinearLayout parent, boolean correct) {
    FeedbackCard card = feedbackCardWithGuide(parent, correct);
    if (correct) Cheer.play(card.guide(), host.cheerEarned());
    return card.words();
  }

  /** Where a feedback card's words go, and its guide, or null on a narrow screen. */
  static final class FeedbackCard {
    private final LinearLayout words;
    private final ImageView guide;

    FeedbackCard(LinearLayout words, ImageView guide) {
      this.words = words;
      this.guide = guide;
    }

    LinearLayout words() {
      return words;
    }

    ImageView guide() {
      return guide;
    }
  }

  FeedbackCard feedbackCardWithGuide(LinearLayout parent, boolean correct) {
    LinearLayout card = views.card(parent, c.surface());
    card.setBackground(feedbackBackground(correct));
    if (!views.size().wide() || views.size().cramped()) return new FeedbackCard(card, null);
    String guidePath = correct ? Look.mascot(true) : Look.mascotCurious();
    return besideGuide(card, views.picture(guidePath), 76, 12);
  }

  /**
   * A row in {@code card} with the guide, {@code size} dp square, beside a column for the words.
   * Without a guide the column has the whole row.
   */
  private FeedbackCard besideGuide(LinearLayout card, ImageView guide, int size, int gap) {
    LinearLayout row = new LinearLayout(context);
    row.setOrientation(LinearLayout.HORIZONTAL);
    row.setGravity(Gravity.CENTER_VERTICAL);
    row.setBaselineAligned(false);
    card.addView(row, new LinearLayout.LayoutParams(-1, -2));
    // The cheering snail's hop rises into the card's padding rather than being cut off.
    card.setClipToPadding(false);
    card.setClipChildren(false);
    row.setClipChildren(false);
    if (guide != null) {
      LinearLayout.LayoutParams params =
          new LinearLayout.LayoutParams(views.dp(size), views.dp(size));
      params.setMarginEnd(views.dp(gap));
      row.addView(guide, params);
    }
    LinearLayout words = new LinearLayout(context);
    words.setOrientation(LinearLayout.VERTICAL);
    row.addView(words, new LinearLayout.LayoutParams(0, -2, 1));
    return new FeedbackCard(words, guide);
  }

  Drawable feedbackBackground(boolean correct) {
    // Flat: there is nothing to tap on it.
    return correct
        ? views.outlined(c.goodSoft(), c.goodDepth(), Look.RADIUS + 4, 3)
        : views.outlined(Look.ATTENTION, Look.ATTENTION_EDGE, Look.RADIUS + 4, 3);
  }

  private void renderQuestionVisuals(
      LinearLayout task, GameDefinition.Question question, StarFrame.Counter counter) {
    LinearLayout visual = null;
    int longest = 0;
    for (String row : question.visualRows) longest = Math.max(longest, starsIn(row));
    int starSize = starSize(question.visualRows, longest);
    int starRowId = 0;
    for (String row : question.visualRows) {
      // Text cues belong with the prompt. Consecutive rows of counting symbols share a card.
      if (host.language().isVerbCue(row)) {
        views.body(task, row);
        visual = null;
      } else {
        if (visual == null) visual = stage(task);
        visual.addView(countingRow(row, starSize, longest, counter, starRowId++));
      }
    }
    if (question.picture == null && question.cakeDiagrams.isEmpty()) return;
    if (visual == null) visual = stage(task);
    if (question.picture != null) {
      boolean largeText = views.size().largeText();
      ImageView picture = views.picture(visual, question.picture, largeText ? 170 : 230);
      // The picture takes the stage's spare height, and never pushes the way out off the screen.
      if (picture != null) views.takeSpareHeight(picture);
    }
    if (!question.cakeDiagrams.isEmpty()) {
      LinearLayout cakes = new LinearLayout(context);
      cakes.setGravity(Gravity.CENTER);
      // Large like the counting stars; smaller with enlarged words so the answers stay beside them.
      boolean largeText = views.size().largeText();
      int height =
          question.cakeDiagrams.size() == 1 ? (largeText ? 170 : 230) : (largeText ? 120 : 160);
      for (CakeDiagram cake : question.cakeDiagrams) {
        cakes.addView(
            new CakeDiagramView(context, cake),
            new LinearLayout.LayoutParams(0, views.dp(height), 1));
      }
      visual.addView(cakes);
    }
  }

  /** The soft panel for what the question shows, as tall as the space left where there is room. */
  private LinearLayout stage(LinearLayout task) {
    LinearLayout stage = views.card(task, c.task());
    views.takeSpareHeight(stage);
    return stage;
  }

  /**
   * The size of every star in a question, in dp: the same in each of its rows, as big as the
   * longest row and the number of rows allow.
   */
  private int starSize(List<String> rows, int longest) {
    int lines = 0;
    for (String row : rows) if (!host.language().isVerbCue(row)) lines++;
    if (views.size().largeText()) return 56;
    if (views.size().roomy() && lines <= 2) return longest <= 4 ? 100 : 80;
    return longest > 5 ? 56 : 76;
  }

  /** How many stars a row shows: none when it holds anything else. */
  private static int starsIn(String row) {
    String objects = row.replace(" ", "");
    return objects.replace("★", "").isEmpty() ? objects.length() : 0;
  }

  /**
   * One row of things to count. A row of ★ shows the look's star pictures, big enough to point at;
   * its words stay the accessible name. Any other row keeps its own characters, large. {@code
   * longest} is the question's longest row of stars.
   */
  private View countingRow(
      String row, int size, int longest, StarFrame.Counter counter, int rowId) {
    android.graphics.Bitmap star = pictures.get(Look.star());
    int count = starsIn(row);
    if (star == null || count == 0) {
      TextView symbols = views.text(row, 38, c.ink());
      symbols.setGravity(Gravity.CENTER);
      return symbols;
    }
    StarFrame stars =
        new StarFrame(
            context,
            star,
            count,
            longest,
            views.dp(size),
            views.dp(6),
            views.dp(4),
            counter,
            rowId,
            () -> host.playFoley(FoleyPlayer.Sound.TAP));
    stars.setContentDescription(row);
    stars.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_YES);
    return stars;
  }

  /**
   * The guide, on a wide screen only, where it sits beside the task and never in it (C4). Returns
   * it, or null when none is shown.
   */
  private ImageView mascot(LinearLayout parent, boolean cheering, int height) {
    return mascot(parent, Look.mascot(cheering), height);
  }

  private static final float WREATH_SNAIL_SCALE = 0.72f;

  /**
   * The proud snail framed by the calm clay completion wreath on wide screens. Falls back to the
   * plain proud snail when the wreath bitmap is absent.
   */
  private ImageView mascotWithWreath(LinearLayout parent, int height) {
    if (!views.size().wide()) return null;
    ImageView wreath = views.picture(Look.emblemWreath());
    if (wreath == null) return mascot(parent, Look.mascotProud(), height);
    ImageView guide = views.picture(Look.mascotProud());
    if (guide == null) return null;
    FrameLayout stage = new FrameLayout(context);
    stage.setClipChildren(false);
    stage.setClipToPadding(false);
    wreath.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO);
    stage.addView(
        wreath, new FrameLayout.LayoutParams(views.dp(height), views.dp(height), Gravity.CENTER));
    int snailSize = Math.round(height * WREATH_SNAIL_SCALE);
    stage.addView(
        guide,
        new FrameLayout.LayoutParams(views.dp(snailSize), views.dp(snailSize), Gravity.CENTER));
    LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(-1, views.dp(height));
    params.topMargin = views.dp(16);
    parent.addView(stage, params);
    return guide;
  }

  private ImageView mascot(LinearLayout parent, String path, int height) {
    if (!views.size().wide()) return null;
    ImageView guide = views.picture(path);
    if (guide == null) return null;
    LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(-1, views.dp(height));
    params.topMargin = views.dp(16);
    parent.addView(guide, params);
    return guide;
  }

  /**
   * A story line told by the guide: on a wide screen the snail stands beside it, waiting before
   * play and proud after it; on a phone the words stand alone (C4). The line gets a 🔊 only when
   * its own clip, such as {@code game-<id>-story-intro}, is approved. Returns the snail, or null
   * when none is shown.
   */
  private ImageView storyLine(LinearLayout parent, String line, boolean ending, boolean larger) {
    LinearLayout card = views.card(parent, c.surface());
    LinearLayout words = card;
    String path = ending ? Look.mascotProud() : Look.mascot(false);
    ImageView guide = views.size().wide() ? views.picture(path) : null;
    if (guide != null) words = besideGuide(card, guide, ending ? 150 : 110, 16).words();
    TextView told = views.body(words, line);
    if (larger) told.setTextSize(28);
    host.speakers().add(told, ClipKeys.story(host.game().id, ending));
    return guide;
  }
}
