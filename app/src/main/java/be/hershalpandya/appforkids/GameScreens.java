package be.hershalpandya.appforkids;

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
  private final MainActivity activity;
  private final Views views;
  private final Pictures pictures;
  private final Look.Palette c = Look.COLORS;

  GameScreens(MainActivity activity, Views views, Pictures pictures) {
    this.activity = activity;
    this.views = views;
    this.pictures = pictures;
  }

  void renderInstructions(LinearLayout content) {
    Views.Panes instructions = views.panes(content, 3, 2);
    activity.speakers.add(
        views.heading(instructions.start, activity.game.title, 38),
        MainActivity.gameClip(activity.game, "title"));
    if (activity.game.story != null)
      storyLine(instructions.start, activity.game.story.intro(), false);
    LinearLayout example = views.card(instructions.start, c.task());
    activity.speakers.add(
        views.body(example, activity.game.instructions),
        MainActivity.gameClip(activity.game, "instructions"));
    TextView workedExample = views.heading(example, activity.game.workedExample, 28);
    present(workedExample, activity.game.workedExamplePresentation);
    if (activity.game.workedExamplePresentation.clip() == null) {
      activity.speakers.add(workedExample, MainActivity.gameClip(activity.game, "worked-example"));
    }
    if (activity.game.picture != null) views.picture(example, activity.game.picture, 220);
    if (activity.game.story == null) mascot(instructions.start, false, 150);
    activity.speakers.add(
        views.button(
            instructions.end,
            activity.getString(R.string.play),
            26,
            true,
            R.drawable.symbol_play,
            activity::startRound),
        "play");
    catalogueButton(instructions.end);
  }

  void renderRoundScreen(LinearLayout content, boolean fresh) {
    if (activity.game.type == GameDefinition.Type.MATCHING) {
      new MatchingBoard(activity, views, this, content);
    } else if (activity.game.type == GameDefinition.Type.SORTING) {
      new SortingBoard(activity, views, this, content);
    } else {
      renderRound(content, fresh);
    }
  }

  void renderComplete(LinearLayout content) {
    Views.Panes complete = views.panes(content, 1, 1);
    int actionSize =
        activity.getResources().getConfiguration().screenWidthDp <= 1000
                && activity.getResources().getConfiguration().fontScale >= 1.5f
            ? 16
            : 26;
    activity.speakers.add(
        views.heading(
            complete.start, activity.getString(R.string.game_over), actionSize == 16 ? 26 : 42),
        "game-over");
    present(
        views.body(complete.start, activity.game.completionMessage),
        activity.game.completionPresentation);
    views.body(
        complete.start,
        activity.getString(
            R.string.round_score,
            activity.round.score(),
            GameRound.maximum(activity.round.itemCount())));
    // The story's ending, told by the snail, takes the place of the standalone snail.
    ImageView cheering =
        activity.game.story != null
            ? storyLine(complete.start, activity.game.story.ending(), true)
            : mascot(complete.start, true, 230);
    Cheer.play(cheering, activity.cheerEarned);
    activity.speakers.add(
        views.button(
            complete.end,
            activity.getString(R.string.replay),
            actionSize,
            true,
            R.drawable.symbol_replay,
            activity::startRound),
        "replay");
    Button catalogue =
        views.button(
            complete.end,
            activity.getString(R.string.back_to_catalogue),
            actionSize,
            true,
            R.drawable.symbol_back,
            () -> activity.show(MainActivity.Screen.CATALOGUE));
    activity.speakers.add(catalogue, "back-to-catalogue");
  }

  private void renderRound(LinearLayout content, boolean announceFeedback) {
    GameRound round = (GameRound) activity.round;
    GameDefinition.Question question = round.question();
    // The objects to count on one side, the answers on the other, and the way out under the
    // objects, away from the answers.
    Views.Panes panes = views.panes(content, 1, 1);
    LinearLayout task = panes.start;
    LinearLayout answers = panes.end;
    views.body(
        task,
        activity.getString(
            R.string.question_progress, round.questionIndex() + 1, round.questionCount()));
    present(views.heading(task, question.prompt, 34), question.presentation("prompt"));
    renderQuestionVisuals(task, question);

    if (round.feedbackMessage() != null) {
      new PointsCard(activity, views, this, answers)
          .show(round.pointsLine(), R.plurals.question_points);
    }

    if (!round.isAnswered()) {
      LinearLayout choices = new LinearLayout(activity);
      boolean stacked = false;
      for (int i = 0; i < question.choices.size(); i++) {
        GamePresentation presentation = question.choicePresentation(i);
        // Words longer than a short number would break mid-word in a row of three (#96).
        if (question.choices.get(i).length() > 4
            || presentation.symbol() != 0
            || hasApprovedClip(presentation, question.choices.get(i))) {
          stacked = true;
          break;
        }
      }
      choices.setOrientation(stacked ? LinearLayout.VERTICAL : LinearLayout.HORIZONTAL);
      views.add(answers, choices, 14);
      for (int i = 0; i < question.choices.size(); i++) {
        String choice = question.choices.get(i);
        Button button =
            views.makeButton(
                choice,
                40,
                false,
                () -> {
                  if (activity.screen != MainActivity.Screen.ROUND
                      || activity.round != round
                      || round.isAnswered()) return;
                  round.answer(choice);
                  activity.saveProgress();
                  activity.render(true);
                  activity.readAnswer(
                      round.isAnswered(),
                      round.sourceIndex(),
                      round.feedbackMessage(),
                      question.presentation(feedbackRole(round.isAnswered())));
                });
        if (stacked) {
          views.add(choices, button, i == 0 ? 0 : 24);
        } else {
          LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(0, -2, 1);
          if (i > 0) params.setMarginStart(views.dp(24));
          choices.addView(button, params);
        }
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
      activity.speakers.add(
          views.button(
              answers,
              activity.getString(last ? R.string.finish : R.string.next),
              26,
              true,
              last ? R.drawable.symbol_finish : R.drawable.symbol_next,
              () -> {
                if (activity.screen != MainActivity.Screen.ROUND
                    || activity.round != round
                    || !round.isAnswered()) return;
                if (round.advanceToNextQuestion()) {
                  activity.saveProgress();
                  activity.show(MainActivity.Screen.ROUND);
                } else activity.finishRound();
              }),
          last ? "finish" : "next");
    }
    catalogueButton(task);
  }

  /**
   * The points card's words (#125), with {@code atStakePlural} naming the question's or pair's
   * value.
   */
  String pointsText(PointsLine line, int atStakePlural) {
    switch (line.kind()) {
      case AT_STAKE:
        return activity
            .getResources()
            .getQuantityString(
                atStakePlural, line.points(), line.points(), line.score(), line.maximum());
      case WON:
        return activity
            .getResources()
            .getQuantityString(
                R.plurals.points_won, line.points(), line.points(), line.score(), line.maximum());
      default:
        return activity.getString(R.string.score_so_far, line.score(), line.maximum());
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
              tiles.get(0).getTextSize() / activity.getResources().getDisplayMetrics().density;
          boolean split = false;
          for (Button tile : tiles) split |= Views.splitsWord(tile);
          if (split && size > 16 * activity.getResources().getConfiguration().fontScale) {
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
        && activity.readAloud.canPlay(List.of(new ReadAloudPlayer.Clip(presentation.clip(), text)));
  }

  void present(TextView text, GamePresentation presentation) {
    if (presentation.symbol() != 0) views.setSymbol(text, presentation.symbol());
    if (presentation.clip() != null) activity.speakers.add(text, presentation.clip());
  }

  void presentTile(Button tile, String label, GamePresentation presentation) {
    if (presentation.symbol() != 0) views.setSymbol(tile, presentation.symbol());
    if (presentation.clip() != null) {
      ReadAloudPlayer.Clip clip = new ReadAloudPlayer.Clip(presentation.clip(), label);
      activity.speakers.add(
          tile,
          () -> clip,
          (text, play) ->
              views.placeSpeaker(
                  text, play, activity.getResources().getConfiguration().screenWidthDp < 900));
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
        activity.scroll.announceForAccessibility(message);
      }
    }
  }

  /** The way out of a game, set well apart from the answers above it (R5). */
  void catalogueButton(LinearLayout content) {
    int size =
        activity.getResources().getConfiguration().screenWidthDp <= 1000
                && activity.getResources().getConfiguration().fontScale >= 1.5f
            ? 16
            : 20;
    Button back =
        views.makeButton(
            activity.getString(R.string.back_to_catalogue),
            size,
            false,
            () -> activity.show(MainActivity.Screen.CATALOGUE));
    views.add(content, views.withSymbol(back, R.drawable.symbol_back), 40);
    activity.speakers.add(back, "back-to-catalogue");
  }

  /**
   * A feedback card: green with the guide cheering for a right answer, warm yellow with the guide
   * waiting for a retry. The words and symbol say which, so colour is never the only cue.
   */
  LinearLayout feedbackCard(LinearLayout parent, boolean correct) {
    FeedbackCard card = feedbackCardWithGuide(parent, correct);
    if (correct) Cheer.play(card.guide(), activity.cheerEarned);
    return card.words();
  }

  /** Where a feedback card's words go, and its guide, or null on a narrow screen. */
  record FeedbackCard(LinearLayout words, ImageView guide) {}

  FeedbackCard feedbackCardWithGuide(LinearLayout parent, boolean correct) {
    LinearLayout card = views.card(parent, c.surface());
    card.setBackground(feedbackBackground(correct));
    if (!views.wideScreen()) return new FeedbackCard(card, null);
    LinearLayout row = new LinearLayout(activity);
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
    LinearLayout words = new LinearLayout(activity);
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
      if (activity.language().isVerbCue(row)) {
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
      boolean largeText = activity.getResources().getConfiguration().fontScale >= 1.3f;
      views.picture(visual, question.picture, largeText ? 170 : 230);
    }
    if (!question.cakeDiagrams.isEmpty()) {
      LinearLayout cakes = new LinearLayout(activity);
      cakes.setGravity(Gravity.CENTER);
      // Large like the counting stars; smaller with enlarged words so the answers stay beside them.
      boolean largeText = activity.getResources().getConfiguration().fontScale >= 1.3f;
      int height =
          question.cakeDiagrams.size() == 1 ? (largeText ? 170 : 230) : (largeText ? 120 : 160);
      for (CakeDiagram cake : question.cakeDiagrams) {
        cakes.addView(
            new CakeDiagramView(activity, cake),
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
    int size = activity.getResources().getConfiguration().fontScale >= 1.3f || count > 5 ? 56 : 76;
    StarFrame stars =
        new StarFrame(activity, star, count, views.dp(size), views.dp(6), views.dp(4));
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
      LinearLayout row = new LinearLayout(activity);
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
      words = new LinearLayout(activity);
      words.setOrientation(LinearLayout.VERTICAL);
      row.addView(words, new LinearLayout.LayoutParams(0, -2, 1));
    }
    activity.speakers.add(
        views.body(words, line),
        MainActivity.gameClip(activity.game, ending ? "story-ending" : "story-intro"));
    return guide;
  }
}
