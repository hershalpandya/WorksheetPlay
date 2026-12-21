package be.hershalpandya.appforkids;

import android.content.Context;
import android.graphics.drawable.Drawable;
import android.util.TypedValue;
import android.view.Gravity;
import android.view.View;
import android.widget.Button;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.TextView;
import java.util.List;

/** A game's instructions, its rounds and its end, with the pieces they share. */
final class GameScreens {
  private final Context context;
  private final ScreenHost host;
  private final Views views;
  private final Pictures pictures;
  private final Look.Palette c = Look.COLORS;

  GameScreens(Context context, ScreenHost host, Views views, Pictures pictures) {
    this.context = context;
    this.host = host;
    this.views = views;
    this.pictures = pictures;
  }

  void renderInstructions(LinearLayout content) {
    Views.Panes instructions = views.panes(content, 3, 2);
    host.speakers()
        .add(
            views.heading(instructions.start, host.game().title, 38),
            ClipKeys.title(host.game().id));
    if (host.game().story != null) storyLine(instructions.start, host.game().story.intro(), false);
    LinearLayout example = views.card(instructions.start, c.task());
    host.speakers()
        .add(views.body(example, host.game().instructions), ClipKeys.instructions(host.game().id));
    TextView workedExample = views.heading(example, host.game().workedExample, 28);
    present(workedExample, host.game().workedExamplePresentation);
    if (host.game().workedExamplePresentation.clip() == null) {
      host.speakers().add(workedExample, ClipKeys.workedExample(host.game().id));
    }
    if (host.game().picture != null) views.picture(example, host.game().picture, 220);
    if (host.game().story == null) mascot(instructions.start, false, 150);
    host.speakers()
        .add(
            views.button(
                instructions.end,
                context.getString(R.string.play),
                26,
                true,
                R.drawable.symbol_play,
                host::startRound),
            "play");
    catalogueButton(instructions.end);
  }

  void renderRoundScreen(LinearLayout content, boolean fresh) {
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

  void renderComplete(LinearLayout content) {
    Views.Panes complete = views.panes(content, 1, 1);
    int actionSize =
        context.getResources().getConfiguration().screenWidthDp <= 1000
                && context.getResources().getConfiguration().fontScale >= 1.5f
            ? 16
            : 26;
    host.speakers()
        .add(
            views.heading(
                complete.start, context.getString(R.string.game_over), actionSize == 16 ? 26 : 42),
            ClipKeys.GAME_OVER);
    present(
        views.body(complete.start, host.game().completionMessage),
        host.game().completionPresentation);
    views.body(
        complete.start,
        context.getString(
            R.string.round_score,
            host.round().score(),
            GameRound.maximum(host.round().itemCount())));
    // The story's ending, told by the snail, takes the place of the standalone snail.
    ImageView cheering =
        host.game().story != null
            ? storyLine(complete.start, host.game().story.ending(), true)
            : mascot(complete.start, true, 230);
    Cheer.play(cheering, host.cheerEarned());
    host.speakers()
        .add(
            views.button(
                complete.end,
                context.getString(R.string.replay),
                actionSize,
                true,
                R.drawable.symbol_replay,
                host::startRound),
            "replay");
    Button catalogue =
        views.button(
            complete.end,
            context.getString(R.string.back_to_catalogue),
            actionSize,
            true,
            R.drawable.symbol_back,
            () -> host.show(Screen.CATALOGUE));
    host.speakers().add(catalogue, "back-to-catalogue");
  }

  private void renderRound(LinearLayout content, boolean announceFeedback) {
    GameRound round = (GameRound) host.round();
    GameDefinition.Question question = round.question();
    // The objects to count on one side, the answers on the other, and the way out under the
    // objects, away from the answers.
    Views.Panes panes = views.panes(content, 1, 1);
    LinearLayout task = panes.start;
    LinearLayout answers = panes.end;
    views.body(
        task,
        context.getString(
            R.string.question_progress, round.questionIndex() + 1, round.questionCount()));
    present(views.heading(task, question.prompt, 34), question.presentation("prompt"));
    renderQuestionVisuals(task, question);

    // Before a try it shows what the question is worth, after one what it is worth or won.
    new PointsCard(context, views, this, answers)
        .show(round.pointsLine(), R.plurals.question_points);

    if (!round.isAnswered()) {
      boolean stacked = stackedChoices(question);
      LinearLayout choices = choiceList(answers, stacked);
      for (int i = 0; i < question.choices.size(); i++) {
        String choice = question.choices.get(i);
        Button button =
            views.makeButton(
                choice,
                40,
                false,
                () -> {
                  if (host.screen() != Screen.ROUND || host.round() != round || round.isAnswered())
                    return;
                  // A wrong choice tried before costs nothing: the child may have tapped twice.
                  if (!round.answer(choice)) return;
                  host.recordMove();
                  host.render(true);
                  host.readAnswer(
                      round.isAnswered(),
                      round.sourceIndex(),
                      round.feedbackMessage(),
                      question.presentation(feedbackRole(round.isAnswered())));
                });
        // A wrong choice already tried stays on screen, disabled, so the child sees it was tried.
        if (round.isTried(i)) button.setEnabled(false);
        addChoice(choices, stacked, i, button);
        present(button, question.choicePresentation(i));
      }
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
                    if (round.advanceToNextQuestion()) {
                      host.recordMove();
                      host.show(Screen.ROUND);
                    } else host.showEnd();
                  }),
              last ? "finish" : "next");
    }
    navigation(task, round.questionIndex() - 1);
  }

  /** Words longer than a short number would break mid-word in a row of three (#96). */
  private boolean stackedChoices(GameDefinition.Question question) {
    for (int i = 0; i < question.choices.size(); i++) {
      GamePresentation presentation = question.choicePresentation(i);
      if (question.choices.get(i).length() > 4
          || presentation.symbol() != 0
          || hasApprovedClip(presentation, question.choices.get(i))) {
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
                navigationSize(),
                false,
                () -> {
                  if (host.screen() == Screen.ROUND) host.review(previous);
                }),
            R.drawable.symbol_back);
    // Below this width, half a pane is too narrow for the longest word beside its symbol and 🔊.
    if (context.getResources().getConfiguration().screenWidthDp < 1100
        || context.getResources().getConfiguration().fontScale >= Views.LARGE_TEXT) {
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
    Button catalogue = catalogue();
    row.addView(catalogue, new LinearLayout.LayoutParams(0, -2, 1));
    host.speakers().add(back, "previous-question");
    host.speakers().add(catalogue, "back-to-catalogue");
  }

  private int navigationSize() {
    return context.getResources().getConfiguration().screenWidthDp <= 1000
            && context.getResources().getConfiguration().fontScale >= 1.5f
        ? 16
        : 20;
  }

  /**
   * An earlier question, to look at and nothing more: its prompt, its choices disabled with the
   * right answer marked in words and a tick, and the points it won. No tap here counts as a try or
   * saves anything. Matching and sorting boards need no such screen: their done pairs and items
   * stay on the board.
   */
  private void renderReview(LinearLayout content, GameRound round, int position) {
    GameDefinition.Question question = round.question(position);
    Views.Panes panes = views.panes(content, 1, 1);
    LinearLayout task = panes.start;
    LinearLayout answers = panes.end;
    views.body(
        task, context.getString(R.string.question_progress, position + 1, round.questionCount()));
    present(views.heading(task, question.prompt, 34), question.presentation("prompt"));
    renderQuestionVisuals(task, question);

    new PointsCard(context, views, this, answers)
        .show(round.reviewedPointsLine(position), R.plurals.question_points);
    boolean stacked = stackedChoices(question);
    LinearLayout choices = choiceList(answers, stacked);
    for (int i = 0; i < question.choices.size(); i++) {
      String choice = question.choices.get(i);
      boolean right = choice.equals(question.answer);
      GamePresentation presentation = question.choicePresentation(i);
      // Words with their own clip keep their text, so their 🔊 still reads them.
      boolean marked = right && presentation.clip() == null;
      Button button =
          views.makeButton(
              marked ? context.getString(R.string.matched_tile, choice) : choice,
              40,
              false,
              () -> {});
      button.setEnabled(false);
      if (right) views.styleTile(button, Views.Tile.MATCHED);
      if (marked) button.setContentDescription(context.getString(R.string.right_answer, choice));
      addChoice(choices, stacked, i, button);
      present(button, presentation);
    }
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
   * The points card's words (#125), with {@code atStakePlural} naming the question's or pair's
   * value.
   */
  String pointsText(PointsLine line, int atStakePlural) {
    switch (line.kind()) {
      case AT_STAKE:
        return context
            .getResources()
            .getQuantityString(
                atStakePlural, line.points(), line.points(), line.score(), line.maximum());
      case WON:
        return context
            .getResources()
            .getQuantityString(
                R.plurals.points_won, line.points(), line.points(), line.score(), line.maximum());
      default:
        return context.getString(R.string.score_so_far, line.score(), line.maximum());
    }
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
          if (split && size > 16 * context.getResources().getConfiguration().fontScale) {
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

  boolean hasApprovedClip(GamePresentation presentation, String text) {
    return presentation.clip() != null
        && host.readAloud().canPlay(List.of(new ReadAloudPlayer.Clip(presentation.clip(), text)));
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
              (text, play) ->
                  views.placeSpeaker(
                      text, play, context.getResources().getConfiguration().screenWidthDp < 900));
    }
  }

  private void renderFeedback(
      LinearLayout content,
      String message,
      boolean correct,
      GamePresentation presentation,
      boolean announceFeedback) {
    if (message != null) {
      present(views.body(feedbackCard(content, correct), message), presentation);
      if (announceFeedback) {
        host.announce(message);
      }
    }
  }

  /** The way out of a game, set well apart from the answers above it (R5). */
  void catalogueButton(LinearLayout content) {
    Button back = catalogue();
    views.add(content, back, 40);
    host.speakers().add(back, "back-to-catalogue");
  }

  private Button catalogue() {
    return views.withSymbol(
        views.makeButton(
            context.getString(R.string.back_to_catalogue),
            navigationSize(),
            false,
            () -> host.show(Screen.CATALOGUE)),
        R.drawable.symbol_back);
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
  record FeedbackCard(LinearLayout words, ImageView guide) {}

  FeedbackCard feedbackCardWithGuide(LinearLayout parent, boolean correct) {
    LinearLayout card = views.card(parent, c.surface());
    card.setBackground(feedbackBackground(correct));
    if (!views.wideScreen()) return new FeedbackCard(card, null);
    LinearLayout row = new LinearLayout(context);
    row.setOrientation(LinearLayout.HORIZONTAL);
    row.setGravity(Gravity.CENTER_VERTICAL);
    row.setBaselineAligned(false);
    card.addView(row, new LinearLayout.LayoutParams(-1, -2));
    // The cheering snail's hop rises into the card's padding rather than being cut off.
    card.setClipToPadding(false);
    card.setClipChildren(false);
    row.setClipChildren(false);
    ImageView guide = views.picture(Look.mascot(correct));
    if (guide != null) {
      LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(views.dp(76), views.dp(76));
      params.setMarginEnd(views.dp(12));
      row.addView(guide, params);
    }
    LinearLayout words = new LinearLayout(context);
    words.setOrientation(LinearLayout.VERTICAL);
    row.addView(words, new LinearLayout.LayoutParams(0, -2, 1));
    return new FeedbackCard(words, guide);
  }

  Drawable feedbackBackground(boolean correct) {
    return correct
        ? views.raised(c.goodSoft(), c.goodDepth(), Look.RADIUS + 4, 4, 3)
        : views.raised(Look.ATTENTION, Look.ATTENTION_EDGE, Look.RADIUS + 4, 4, 3);
  }

  private void renderQuestionVisuals(LinearLayout task, GameDefinition.Question question) {
    LinearLayout visual = null;
    for (String row : question.visualRows) {
      // Text cues belong with the prompt. Consecutive rows of counting symbols share a card.
      if (host.language().isVerbCue(row)) {
        views.body(task, row);
        visual = null;
      } else {
        if (visual == null) visual = views.card(task, c.task());
        visual.addView(countingRow(row));
      }
    }
    if (question.picture == null && question.cakeDiagrams.isEmpty()) return;
    if (visual == null) visual = views.card(task, c.task());
    if (question.picture != null) {
      boolean largeText = context.getResources().getConfiguration().fontScale >= Views.LARGE_TEXT;
      views.picture(visual, question.picture, largeText ? 170 : 230);
    }
    if (!question.cakeDiagrams.isEmpty()) {
      LinearLayout cakes = new LinearLayout(context);
      cakes.setGravity(Gravity.CENTER);
      // Large like the counting stars; smaller with enlarged words so the answers stay beside them.
      boolean largeText = context.getResources().getConfiguration().fontScale >= Views.LARGE_TEXT;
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

  /**
   * One row of things to count. A row of ★ shows the look's star pictures, big enough to point at;
   * its words stay the accessible name. Any other row keeps its own characters, large.
   */
  private View countingRow(String row) {
    android.graphics.Bitmap star = pictures.get(Look.star());
    String objects = row.replace(" ", "");
    if (star == null || objects.isEmpty() || !objects.replace("★", "").isEmpty()) {
      TextView symbols = views.text(row, 38, c.ink());
      symbols.setGravity(Gravity.CENTER);
      return symbols;
    }
    int count = objects.length();
    // Smaller when the words are enlarged, so the task still fits beside its answers.
    int size =
        context.getResources().getConfiguration().fontScale >= Views.LARGE_TEXT || count > 5
            ? 56
            : 76;
    StarFrame stars = new StarFrame(context, star, count, views.dp(size), views.dp(6), views.dp(4));
    stars.setContentDescription(row);
    stars.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_YES);
    return stars;
  }

  /**
   * The guide, on a wide screen only, where it sits beside the task and never in it (C4). Returns
   * it, or null when none is shown.
   */
  private ImageView mascot(LinearLayout parent, boolean cheering, int height) {
    if (!views.wideScreen()) return null;
    ImageView guide = views.picture(Look.mascot(cheering));
    if (guide == null) return null;
    LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(-1, views.dp(height));
    params.topMargin = views.dp(16);
    parent.addView(guide, params);
    return guide;
  }

  /**
   * A story line told by the guide: on a wide screen the snail stands beside it, waiting before
   * play and cheering after it; on a phone the words stand alone (C4). The line gets a 🔊 only when
   * its own clip, such as {@code game-<id>-story-intro}, is approved. Returns the snail, or null
   * when none is shown.
   */
  private ImageView storyLine(LinearLayout parent, String line, boolean ending) {
    LinearLayout card = views.card(parent, c.surface());
    LinearLayout words = card;
    ImageView guide = views.wideScreen() ? views.picture(Look.mascot(ending)) : null;
    if (guide != null) {
      LinearLayout row = new LinearLayout(context);
      row.setOrientation(LinearLayout.HORIZONTAL);
      row.setGravity(Gravity.CENTER_VERTICAL);
      row.setBaselineAligned(false);
      card.addView(row, new LinearLayout.LayoutParams(-1, -2));
      // The cheering snail's hop rises into the card's padding rather than being cut off.
      card.setClipToPadding(false);
      card.setClipChildren(false);
      row.setClipChildren(false);
      int size = ending ? 150 : 110;
      LinearLayout.LayoutParams params =
          new LinearLayout.LayoutParams(views.dp(size), views.dp(size));
      params.setMarginEnd(views.dp(16));
      row.addView(guide, params);
      words = new LinearLayout(context);
      words.setOrientation(LinearLayout.VERTICAL);
      row.addView(words, new LinearLayout.LayoutParams(0, -2, 1));
    }
    host.speakers().add(views.body(words, line), ClipKeys.story(host.game().id, ending));
    return guide;
  }
}
