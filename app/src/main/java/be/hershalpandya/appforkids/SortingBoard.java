package be.hershalpandya.appforkids;

import android.content.Context;
import android.content.res.ColorStateList;
import android.graphics.Color;
import android.graphics.drawable.Drawable;
import android.graphics.drawable.GradientDrawable;
import android.graphics.drawable.LayerDrawable;
import android.graphics.drawable.RippleDrawable;
import android.graphics.drawable.StateListDrawable;
import android.view.Gravity;
import android.view.View;
import android.widget.Button;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.TextView;
import java.util.ArrayList;
import java.util.List;

/**
 * A sorting board (#223): the cards waiting to be sorted, then two or three baskets. The child taps
 * a card, then its basket. A sorted card leaves the cards to sort and shows under its basket; a
 * wrong basket keeps the card chosen and shows its hint.
 */
final class SortingBoard {
  private final Context context;
  private final ScreenHost host;
  private final Views views;
  private final GameScreens gameScreens;
  private final Look.Palette c = Look.COLORS;
  private final BoardRound sorting;
  private final List<GameDefinition.Basket> baskets;
  private final TextView progress;
  private final PointsCard points;
  private final TextView selection;
  private final LinearLayout goodCard;
  private final TextView goodFeedback;
  private final ImageView goodGuide;
  private final LinearLayout retryCard;
  private final TextView retryFeedback;
  private final Button finish;
  private final Button[] itemTiles;
  private final Button[] basketTiles;
  private final LinearLayout[] basketContents;

  SortingBoard(
      Context context,
      ScreenHost host,
      Views views,
      GameScreens gameScreens,
      LinearLayout content) {
    this.context = context;
    this.host = host;
    this.views = views;
    this.gameScreens = gameScreens;
    sorting = (BoardRound) host.round();
    baskets = host.game().baskets;
    // The cards and baskets on one side; the chosen card, feedback and the way out on the other.
    Views.Panes panes = views.panes(content, 2, 3);
    LinearLayout status = panes.start;
    views.title(status, host.game().title, 22);
    progress = views.body(status, "");
    selection = views.body(panes.end, "");

    points = new PointsCard(context, views, status);
    views.title(panes.end, context.getString(R.string.items_to_sort), 20);
    List<GameDefinition.Item> items = sorting.items();
    itemTiles = new Button[items.size()];
    int perRow = views.size().wide() ? 3 : 2;
    LinearLayout row = null;
    List<Button> words = new ArrayList<>();
    LinearLayout waiting = new LinearLayout(context);
    waiting.setOrientation(LinearLayout.VERTICAL);
    int rows = (items.size() + perRow - 1) / perRow;
    // A third row of cards already fills the panel, so only shorter boards grow.
    boolean grow = rows <= 2;
    views.boundedScroll(panes.end, waiting, waitingHeightDp(rows));
    for (int i = 0; i < items.size(); i++) {
      if (i % perRow == 0) row = tileRow(waiting);
      int index = i;
      GameDefinition.Item item = items.get(i);
      itemTiles[i] = views.makeButton(item.text, 28, false, () -> select(index));
      if (grow) views.grow(itemTiles[i], 80);
      cell(row, itemTiles[i], i % perRow < perRow - 1);
      gameScreens.presentTile(itemTiles[i], item.text, item.presentation("text"));
      words.add(itemTiles[i]);
    }
    // Fill the last row, so every card keeps the same width. A plain View at WRAP_CONTENT takes
    // all the height on offer on a device and pushed the baskets off the board, so it has none.
    for (int i = items.size(); i % perRow != 0; i++) {
      View gap = new View(context);
      cell(row, gap, i % perRow < perRow - 1);
      gap.getLayoutParams().height = 0;
    }

    // In portrait the panes have no card behind them: one keeps the heading's contrast there.
    LinearLayout basketArea =
        views.size().landscape() ? panes.end : views.card(panes.end, c.surface());
    views.title(basketArea, context.getString(R.string.baskets), 20);
    LinearLayout basketRow = tileRow(basketArea);
    basketTiles = new Button[baskets.size()];
    basketContents = new LinearLayout[baskets.size()];
    for (int b = 0; b < baskets.size(); b++) {
      int index = b;
      GameDefinition.Basket basket = baskets.get(b);
      LinearLayout column = new LinearLayout(context);
      column.setOrientation(LinearLayout.VERTICAL);
      cell(basketRow, column, b < baskets.size() - 1);
      if (basket.picture != null) views.picture(column, basket.picture, 90);
      basketTiles[b] = views.makeButton(basket.label, 26, false, () -> sort(index));
      basketTiles[b].setBackground(basketBackground());
      basketTiles[b].setTextColor(c.ink());
      basketTiles[b].setPadding(
          views.dp(14), views.dp(14), views.dp(14), views.dp(10 + Look.DEPTH));
      if (grow) views.grow(basketTiles[b], 80);
      views.add(column, basketTiles[b], 0);
      gameScreens.presentTile(basketTiles[b], basket.label, basket.presentation());
      words.add(basketTiles[b]);
      basketContents[b] = new LinearLayout(context);
      basketContents[b].setOrientation(LinearLayout.VERTICAL);
      basketContents[b].setPadding(views.dp(6), views.dp(6), views.dp(6), views.dp(6));
      // Room for two one-line cards: their padding and margins, then their text, which grows with
      // the text size. More cards scroll (#285).
      int cards = Math.round(68 + 60 * views.size().fontScale());
      views.boundedScroll(column, basketContents[b], cards);
      // Keep the sorted-chip tray snug beneath its basket so the chips read as inside it.
      LinearLayout.LayoutParams trayParams =
          (LinearLayout.LayoutParams)
              column.getChildAt(column.getChildCount() - 1).getLayoutParams();
      trayParams.topMargin = views.dp(2);
    }
    gameScreens.keepWordsWhole(panes.end, words);

    // Green with the cheering guide for a sorted card, yellow with the waiting guide for a hint.
    goodCard = holder(status);
    GameScreens.FeedbackCard good = gameScreens.feedbackCardWithGuide(goodCard, true);
    goodFeedback = views.body(good.words(), "");
    goodGuide = good.guide();
    retryCard = holder(status);
    retryFeedback = views.body(gameScreens.feedbackCard(retryCard, false), "");
    for (TextView feedback : List.of(goodFeedback, retryFeedback)) {
      BoardChrome.registerFeedbackSpeaker(host, sorting, feedback);
    }
    finish = BoardChrome.addStatusEnd(context, host, views, status);
    refresh();
  }

  /** On the tablet every row of up to nine cards shows, even with words on two lines. */
  private int waitingHeightDp(int rows) {
    if (views.size().sortingCardsScroll()) return 110;
    // The taller cards of a short board need a little more.
    if (rows <= 2) return views.size().roomy() ? 204 : 180;
    return 304;
  }

  private LinearLayout tileRow(LinearLayout parent) {
    LinearLayout row = new LinearLayout(context);
    row.setOrientation(LinearLayout.HORIZONTAL);
    row.setBaselineAligned(false);
    views.add(parent, row, 8);
    return row;
  }

  private void cell(LinearLayout row, View view, boolean gapAfter) {
    LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(0, -2, 1);
    if (gapAfter) params.setMarginEnd(views.dp(8));
    row.addView(view, params);
  }

  private LinearLayout holder(LinearLayout parent) {
    LinearLayout holder = new LinearLayout(context);
    holder.setOrientation(LinearLayout.VERTICAL);
    views.add(parent, holder, 0);
    return holder;
  }

  private void select(int index) {
    BoardChrome.select(host, index, this::refresh, selection);
  }

  private void sort(int basket) {
    boolean hadKeyboardFocus = basketTiles[basket].hasFocus();
    int item = sorting.selected();
    // A wrong basket tried before costs nothing again, so a double tap changes nothing.
    if (!host.attemptTarget(basket)) return;
    boolean correct = sorting.isDone(item);
    refresh();
    // The card shows and hides in place, so the cheer starts here, after the child's sort.
    if (correct) Cheer.play(goodGuide, true);
    if (hadKeyboardFocus && correct) BoardChrome.moveKeyboardFocus(sorting, finish, itemTiles);
    String message = sorting.feedbackMessage();
    selection.announceForAccessibility(correct ? sortedLabel(item) + ". " + message : message);
    host.readAnswer(correct, item, message, sorting.feedbackPresentation());
  }

  private String sortedLabel(int item) {
    GameDefinition.Item sorted = sorting.items().get(item);
    return context.getString(R.string.sorted_item, sorted.text, baskets.get(sorted.basket).label);
  }

  /**
   * Tactile basket states matching {@link Views#paint}: raised default, pressed sink, thick ink
   * focus ring, and a flattened, muted disabled state when no card is chosen or the basket was
   * already tried.
   */
  private Drawable basketBackground() {
    StateListDrawable states = new StateListDrawable();
    states.addState(new int[] {-android.R.attr.state_enabled}, basketDisabled());
    states.addState(new int[] {android.R.attr.state_pressed}, basketShifted(Look.DEPTH, 0));
    states.addState(new int[] {android.R.attr.state_focused}, basketFocused());
    states.addState(new int[] {}, basketShifted(0, Look.DEPTH));
    return new RippleDrawable(ColorStateList.valueOf(0x22000000), states, null);
  }

  private Drawable basketShifted(int topDp, int bottomDp) {
    Drawable basket = context.getDrawable(R.drawable.sorting_basket);
    LayerDrawable layer = new LayerDrawable(new Drawable[] {basket});
    layer.setLayerInset(0, 0, views.dp(topDp), 0, views.dp(bottomDp));
    return layer;
  }

  private Drawable basketDisabled() {
    Drawable basket = context.getDrawable(R.drawable.sorting_basket);
    if (basket == null) return null;
    basket = basket.mutate();
    basket.setAlpha(200);
    LayerDrawable layer = new LayerDrawable(new Drawable[] {basket});
    layer.setLayerInset(0, 0, views.dp(Look.DEPTH), 0, 0);
    return layer;
  }

  private Drawable basketFocused() {
    Drawable basket = context.getDrawable(R.drawable.sorting_basket);
    Drawable ring = views.outlined(Color.TRANSPARENT, c.ink(), Look.RADIUS, 4);
    LayerDrawable layer = new LayerDrawable(new Drawable[] {basket, ring});
    layer.setLayerInset(0, 0, 0, 0, views.dp(Look.DEPTH));
    layer.setLayerInset(1, 0, 0, 0, views.dp(Look.DEPTH));
    return layer;
  }

  /** Warm basket interior tray with matching border framing sorted chips underneath the basket. */
  private Drawable basketTray() {
    GradientDrawable tray = new GradientDrawable();
    tray.setColor(c.task());
    float top = views.dp(10);
    float bottom = views.dp(Look.RADIUS);
    tray.setCornerRadii(new float[] {top, top, top, top, bottom, bottom, bottom, bottom});
    tray.setStroke(views.dp(2), Look.ATTENTION_EDGE);
    return tray;
  }

  private void refresh() {
    gameScreens.refreshTrail();
    int selected = sorting.selected();
    boolean complete = sorting.isComplete();
    List<GameDefinition.Item> items = sorting.items();
    progress.setText(
        context.getString(R.string.sort_progress, sorting.answeredCount(), sorting.itemCount()));
    points.show(sorting.pointsLine(), R.plurals.item_points);
    selection.setText(
        selected == BoardRound.NO_SELECTION
            ? context.getString(R.string.pick_item)
            : context.getString(R.string.chosen_item, items.get(selected).text));
    selection.setVisibility(complete ? View.GONE : View.VISIBLE);
    for (int i = 0; i < itemTiles.length; i++) {
      Button tile = itemTiles[i];
      // A sorted card keeps its place in the grid, so the other cards do not move.
      tile.setVisibility(sorting.isDone(i) ? View.INVISIBLE : View.VISIBLE);
      views.styleTile(tile, i == selected ? Views.Tile.CHOSEN : Views.Tile.LEFT);
      BoardChrome.updateSelectedTile(context, tile, items.get(i).text, i == selected);
    }
    for (int b = 0; b < basketTiles.length; b++) {
      boolean available = selected != BoardRound.NO_SELECTION && !sorting.isTried(b);
      basketTiles[b].setEnabled(available);
      basketTiles[b].setFocusable(available);
      basketContents[b].removeAllViews();
      basketContents[b].setBackground(null);
    }
    for (int i = 0; i < items.size(); i++) {
      if (!sorting.isDone(i)) continue;
      GameDefinition.Item item = items.get(i);
      TextView chip =
          views.text(context.getString(R.string.matched_tile, item.text), 22, c.goodInk());
      // Flat: a sorted card can no longer be tapped.
      chip.setBackground(views.outlined(c.goodSoft(), c.goodDepth(), Look.RADIUS, 2));
      chip.setPadding(views.dp(12), views.dp(6), views.dp(12), views.dp(6));
      chip.setGravity(Gravity.CENTER);
      chip.setContentDescription(sortedLabel(i));
      // An empty basket shows no tray, only the room for its cards.
      if (basketContents[item.basket].getBackground() == null) {
        basketContents[item.basket].setBackground(basketTray());
      }
      views.add(basketContents[item.basket], chip, 6);
    }
    String message = sorting.feedbackMessage();
    boolean hint = sorting.verdict() == BoardRound.Verdict.RETRY;
    boolean cheer = sorting.verdict() == BoardRound.Verdict.RIGHT;
    goodFeedback.setText(cheer ? message : null);
    retryFeedback.setText(hint ? message : null);
    int symbol = sorting.feedbackPresentation().symbol();
    views.setSymbol(goodFeedback, cheer ? symbol : 0);
    views.setSymbol(retryFeedback, hint ? symbol : 0);
    goodCard.setVisibility(cheer ? View.VISIBLE : View.GONE);
    retryCard.setVisibility(hint ? View.VISIBLE : View.GONE);
    BoardChrome.refreshFinish(host, sorting, finish);
  }
}
