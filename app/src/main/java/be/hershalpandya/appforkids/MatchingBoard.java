package be.hershalpandya.appforkids;

import android.content.Context;
import android.view.View;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.TextView;
import java.util.ArrayList;
import java.util.List;

final class MatchingBoard {
  private final Context context;
  private final ScreenHost host;
  private final Views views;
  private final GameScreens gameScreens;
  private final Look.Palette c = Look.COLORS;
  private final MatchingRound matchingRound;
  private final TextView progress;
  private final PointsCard points;
  private final TextView selection;
  private final LinearLayout feedbackCard;
  private final TextView feedback;
  private final Button finish;
  private final Button[] leftTiles;
  private final Button[] rightTiles;

  MatchingBoard(
      Context context,
      ScreenHost host,
      Views views,
      GameScreens gameScreens,
      LinearLayout content) {
    this.context = context;
    this.host = host;
    this.views = views;
    this.gameScreens = gameScreens;
    matchingRound = (MatchingRound) host.round();
    leftTiles = new Button[host.game().pairs.size()];
    rightTiles = new Button[host.game().pairs.size()];
    // The words on one side; what the child chose, feedback and the way out on the other.
    Views.Panes panes = views.panes(content, 2, 3);
    LinearLayout status = panes.start;
    views.heading(status, host.game().title, 22);
    progress = views.body(status, "");
    selection = views.body(panes.end, "");
    // Read when it shows « Touche un mot à gauche. »; a chosen word has no clip.
    host.speakers().add(selection, "pick-left-word");

    // Above the words, apart from the instructions: the left column would push « Terminer » off
    // the first screen at 200% text.
    points = new PointsCard(context, views, gameScreens, panes.end);
    LinearLayout board = new LinearLayout(context);
    board.setOrientation(LinearLayout.HORIZONTAL);
    // The French instructions refer to the physical left and right columns.
    board.setLayoutDirection(View.LAYOUT_DIRECTION_LTR);
    // At the tablet sizes all three rows fit without scrolling, including at 200% text. At the
    // tablet's maximum zoom (#238) the board scrolls, keeping the chosen word above it in view.
    if (context.getResources().getConfiguration().screenWidthDp < 1000) {
      views.boundedScroll(panes.end, board, 240);
    } else {
      views.add(panes.end, board, 6);
    }
    LinearLayout left = column(board, context.getString(R.string.left_column), 8);
    LinearLayout right = column(board, context.getString(R.string.right_column), 0);
    for (int i = 0; i < leftTiles.length; i++) {
      int leftIndex = i;
      GameDefinition.Pair leftPair = matchingRound.pairs().get(leftIndex);
      leftTiles[leftIndex] = views.makeButton(leftPair.left, 28, false, () -> select(leftIndex));
      views.add(left, leftTiles[leftIndex], 8);
      gameScreens.presentTile(leftTiles[leftIndex], leftPair.left, leftPair.presentation("left"));

      // Offset the answers so the halves of a pair start on different rows.
      int rightIndex = (i + 1) % rightTiles.length;
      GameDefinition.Pair rightPair = matchingRound.pairs().get(rightIndex);
      rightTiles[rightIndex] =
          views.makeButton(rightPair.right, 28, false, () -> match(rightIndex));
      views.add(right, rightTiles[rightIndex], 8);
      gameScreens.presentTile(
          rightTiles[rightIndex], rightPair.right, rightPair.presentation("right"));
    }
    List<Button> tiles = new ArrayList<>(List.of(leftTiles));
    tiles.addAll(List.of(rightTiles));
    gameScreens.keepWordsWhole(board, tiles);
    feedbackCard = views.card(status, c.surface());
    feedback = views.body(feedbackCard, "");
    host.speakers()
        .add(
            feedback,
            () -> {
              String clip = matchingRound.feedbackPresentation().clip();
              return clip == null
                  ? null
                  : new ReadAloudPlayer.Clip(clip, feedback.getText().toString());
            });
    finish =
        views.withSymbol(
            views.makeButton(context.getString(R.string.finish), 26, true, host::showEnd),
            R.drawable.symbol_finish);
    views.add(status, finish, 12);
    host.speakers().add(finish, "finish");
    gameScreens.catalogueButton(status);
    refresh();
  }

  private LinearLayout column(LinearLayout board, String label, int endMargin) {
    LinearLayout column = new LinearLayout(context);
    column.setOrientation(LinearLayout.VERTICAL);
    LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(0, -2, 1);
    params.setMarginEnd(views.dp(endMargin));
    board.addView(column, params);
    views.heading(column, label, 20);
    return column;
  }

  private void select(int index) {
    matchingRound.select(index);
    host.recordMove();
    refresh();
    selection.announceForAccessibility(selection.getText());
  }

  private void match(int index) {
    boolean hadKeyboardFocus = rightTiles[index].hasFocus();
    int selected = matchingRound.selected();
    // A wrong word tried before costs nothing again, so a double tap changes nothing.
    if (!matchingRound.match(index)) return;
    host.recordMove();
    boolean correct = matchingRound.isMatched(index);
    refresh();
    if (hadKeyboardFocus && correct) {
      moveKeyboardFocus();
    }
    feedback.announceForAccessibility(feedback.getText());
    host.readAnswer(
        correct, selected, matchingRound.feedbackMessage(), matchingRound.feedbackPresentation());
  }

  private void moveKeyboardFocus() {
    if (matchingRound.isComplete()) {
      finish.requestFocus();
      return;
    }
    for (Button tile : leftTiles) {
      if (tile.isEnabled() && tile.requestFocus()) {
        return;
      }
    }
  }

  private void refresh() {
    int selected = matchingRound.selected();
    boolean complete = matchingRound.isComplete();
    progress.setText(
        context.getString(R.string.pair_progress, matchingRound.matchedCount(), leftTiles.length));
    points.show(matchingRound.pointsLine(), R.plurals.pair_points);
    selection.setText(
        selected == MatchingRound.NO_SELECTION
            ? context.getString(R.string.pick_left_word)
            : context.getString(R.string.chosen_word, matchingRound.pairs().get(selected).left));
    selection.setVisibility(complete ? View.GONE : View.VISIBLE);
    for (int i = 0; i < leftTiles.length; i++) {
      boolean matched = matchingRound.isMatched(i);
      refreshTile(
          leftTiles[i], matchingRound.pairs().get(i).left, matched, i == selected, true, false);
      refreshTile(
          rightTiles[i],
          matchingRound.pairs().get(i).right,
          matched,
          false,
          selected != MatchingRound.NO_SELECTION && !matchingRound.isTried(i),
          true);
    }
    String message = matchingRound.feedbackMessage();
    feedback.setText(message);
    views.setSymbol(feedback, matchingRound.feedbackPresentation().symbol());
    feedbackCard.setVisibility(message == null ? View.GONE : View.VISIBLE);
    if (message != null) {
      // A retry hint keeps the word chosen; a right pair clears it. A rebuilt screen reads it so.
      boolean correct = selected == MatchingRound.NO_SELECTION;
      feedbackCard.setBackground(gameScreens.feedbackBackground(correct));
    }
    finish.setVisibility(complete ? View.VISIBLE : View.GONE);
    host.speakers().refresh();
  }

  private void refreshTile(
      Button tile,
      String label,
      boolean matched,
      boolean selected,
      boolean available,
      boolean right) {
    tile.setEnabled(available && !matched);
    tile.setFocusable(available && !matched);
    views.styleTile(
        tile,
        matched
            ? Views.Tile.MATCHED
            : selected ? Views.Tile.CHOSEN : right ? Views.Tile.RIGHT : Views.Tile.LEFT);
    if (tile.isSelected() != selected) {
      tile.setSelected(selected);
      // A shape as well as the colour shows the chosen word. Its accessible name stays the word,
      // and the selected state carries the choice.
      tile.setText(selected ? context.getString(R.string.selected_tile, label) : label);
      tile.setContentDescription(selected ? label : null);
    }
    if (matched && tile.getContentDescription() == null) {
      tile.setText(context.getString(R.string.matched_tile, label));
      tile.setContentDescription(context.getString(R.string.matched_word, label));
    }
  }
}
