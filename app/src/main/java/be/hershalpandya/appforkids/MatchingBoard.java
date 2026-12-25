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
  private final BoardRound boardRound;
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
    boardRound = (BoardRound) host.round();
    leftTiles = new Button[host.game().pairs.size()];
    rightTiles = new Button[host.game().pairs.size()];
    // The words on one side; what the child chose, feedback and the way out on the other.
    Views.Panes panes = views.panes(content, 2, 3);
    LinearLayout status = panes.start;
    views.title(status, host.game().title, 22);
    progress = views.body(status, "");
    selection = views.body(panes.end, "");
    boolean roomy = views.roomy();
    // Read when it shows « Touche un mot à gauche. »; a chosen word has no clip.
    host.speakers().add(selection, "pick-left-word");

    // Beside the progress where there is room, so the words get the height. Otherwise above the
    // words: the left column would push « Terminer » off the first screen at 200% text.
    points = new PointsCard(context, views, roomy ? status : panes.end);
    // The fewer the pairs, the taller their words.
    int tileHeight = Math.max(80, Math.min(112, 440 / leftTiles.length - 8));
    int tileText = roomy && leftTiles.length <= 4 ? 32 : 28;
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
      GameDefinition.Pair leftPair = boardRound.pairs().get(leftIndex);
      leftTiles[leftIndex] =
          views.makeButton(leftPair.left, tileText, false, () -> select(leftIndex));
      views.grow(leftTiles[leftIndex], tileHeight);
      views.add(left, leftTiles[leftIndex], 8);
      gameScreens.presentTile(leftTiles[leftIndex], leftPair.left, leftPair.presentation("left"));

      // Offset the answers so the halves of a pair start on different rows.
      int rightIndex = (i + 1) % rightTiles.length;
      GameDefinition.Pair rightPair = boardRound.pairs().get(rightIndex);
      rightTiles[rightIndex] =
          views.makeButton(rightPair.right, tileText, false, () -> match(rightIndex));
      views.grow(rightTiles[rightIndex], tileHeight);
      views.add(right, rightTiles[rightIndex], 8);
      gameScreens.presentTile(
          rightTiles[rightIndex], rightPair.right, rightPair.presentation("right"));
    }
    List<Button> tiles = new ArrayList<>(List.of(leftTiles));
    tiles.addAll(List.of(rightTiles));
    gameScreens.keepWordsWhole(board, tiles);
    feedbackCard = views.card(status, c.surface());
    feedback = views.body(feedbackCard, "");
    BoardChrome.registerFeedbackSpeaker(host, boardRound, feedback);
    finish = BoardChrome.addFinishButton(context, host, views, status);
    // The way out sits at the panel's end, well away from the words.
    if (views.roomy()) views.spacer(status);
    BoardChrome.addCatalogueButton(context, host, views, status);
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
    host.selectTile(index);
    refresh();
    selection.announceForAccessibility(selection.getText());
  }

  private void match(int index) {
    boolean hadKeyboardFocus = rightTiles[index].hasFocus();
    int selected = boardRound.selected();
    // A wrong word tried before costs nothing again, so a double tap changes nothing.
    if (!host.attemptTarget(index)) return;
    boolean correct = boardRound.isDone(index);
    refresh();
    if (hadKeyboardFocus && correct) {
      BoardChrome.moveKeyboardFocus(boardRound, finish, leftTiles);
    }
    feedback.announceForAccessibility(feedback.getText());
    host.readAnswer(
        correct, selected, boardRound.feedbackMessage(), boardRound.feedbackPresentation());
  }

  private void refresh() {
    gameScreens.refreshTrail();
    int selected = boardRound.selected();
    boolean complete = boardRound.isComplete();
    progress.setText(
        context.getString(R.string.pair_progress, boardRound.answeredCount(), leftTiles.length));
    points.show(boardRound.pointsLine(), R.plurals.pair_points);
    selection.setText(
        selected == BoardRound.NO_SELECTION
            ? context.getString(R.string.pick_left_word)
            : context.getString(R.string.chosen_word, boardRound.pairs().get(selected).left));
    selection.setVisibility(complete ? View.GONE : View.VISIBLE);
    for (int i = 0; i < leftTiles.length; i++) {
      boolean matched = boardRound.isDone(i);
      refreshTile(
          leftTiles[i], boardRound.pairs().get(i).left, matched, i == selected, true, false);
      refreshTile(
          rightTiles[i],
          boardRound.pairs().get(i).right,
          matched,
          false,
          selected != BoardRound.NO_SELECTION && !boardRound.isTried(i),
          true);
    }
    String message = boardRound.feedbackMessage();
    feedback.setText(message);
    views.setSymbol(feedback, boardRound.feedbackPresentation().symbol());
    feedbackCard.setVisibility(message == null ? View.GONE : View.VISIBLE);
    if (message != null) {
      // A retry hint keeps the word chosen; a right pair clears it. A rebuilt screen reads it so.
      boolean correct = selected == BoardRound.NO_SELECTION;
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
    BoardChrome.updateSelectedTile(context, tile, label, selected);
    if (matched && tile.getContentDescription() == null) {
      tile.setText(context.getString(R.string.matched_tile, label));
      tile.setContentDescription(context.getString(R.string.matched_word, label));
    }
  }
}
