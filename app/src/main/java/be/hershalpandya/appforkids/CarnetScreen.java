package be.hershalpandya.appforkids;

import android.content.Context;
import android.view.Gravity;
import android.view.View;
import android.widget.Button;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.TextView;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Map;

/**
 * The child's retrospective « Carnet de découvertes »: shows only games already completed by the
 * selected child, with their clay keepsake stamp, best result, and play count.
 */
final class CarnetScreen {
  private final Context context;
  private final ScreenHost host;
  private final Views views;
  private final Look.Palette c = Look.COLORS;

  private static final class Entry {
    private final GameDefinition game;
    private final LocalData.Result result;
    private final long latestTimestamp;
    private final int catalogueIndex;

    Entry(GameDefinition game, LocalData.Result result, long latestTimestamp, int catalogueIndex) {
      this.game = game;
      this.result = result;
      this.latestTimestamp = latestTimestamp;
      this.catalogueIndex = catalogueIndex;
    }

    GameDefinition game() {
      return game;
    }

    LocalData.Result result() {
      return result;
    }

    long latestTimestamp() {
      return latestTimestamp;
    }

    int catalogueIndex() {
      return catalogueIndex;
    }
  }

  CarnetScreen(Context context, ScreenHost host, Views views) {
    this.context = context;
    this.host = host;
    this.views = views;
  }

  void render(LinearLayout content) {
    Button back =
        views.button(
            content,
            context.getString(R.string.back_to_games),
            20,
            false,
            R.drawable.symbol_back,
            () -> host.show(Screen.CATALOGUE));
    if (views.size().wide()) back.getLayoutParams().width = -2;

    LocalData.Child child = host.selectedChild();
    renderCover(content, child);

    if (!host.localData().resultsReadable()) {
      renderUnreadable(content);
      return;
    }

    List<Entry> entries = completedEntries(child);
    if (entries.isEmpty()) {
      renderEmpty(content);
      return;
    }

    entries.sort(
        Comparator.comparingLong(Entry::latestTimestamp)
            .reversed()
            .thenComparingInt(Entry::catalogueIndex));

    Grid grid = new Grid(content);
    for (Entry entry : entries) {
      renderEntryCard(grid, entry);
    }
    grid.finish();
  }

  private void renderCover(LinearLayout content, LocalData.Child child) {
    String avatarId = child == null ? null : child.avatar;
    LinearLayout cover = views.card(content, Avatars.accentTint(avatarId));
    cover.setBackground(
        views.outlined(
            Avatars.accentTint(avatarId), Avatars.accentColor(avatarId), Look.RADIUS + 4, 2));

    LinearLayout header = new LinearLayout(context);
    header.setOrientation(LinearLayout.HORIZONTAL);
    header.setGravity(Gravity.CENTER_VERTICAL);
    header.setBaselineAligned(false);
    views.add(cover, header, 4);

    ImageView ribbon = views.picture(Look.emblemRibbon());
    if (ribbon != null) {
      ribbon.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO);
      LinearLayout.LayoutParams ribbonParams =
          new LinearLayout.LayoutParams(views.dp(56), views.dp(56));
      ribbonParams.setMarginEnd(views.dp(12));
      header.addView(ribbon, ribbonParams);
    }

    LinearLayout headingBox = new LinearLayout(context);
    headingBox.setOrientation(LinearLayout.VERTICAL);
    header.addView(headingBox, new LinearLayout.LayoutParams(0, -2, 1));
    TextView title = views.title(headingBox, context.getString(R.string.carnet_title), 38);
    host.speakers().add(title, ClipKeys.CARNET_TITLE);

    if (child != null) {
      views.body(cover, context.getString(R.string.carnet_cover, host.language().of(child.name)));
    }
  }

  private void renderUnreadable(LinearLayout content) {
    LinearLayout card = views.card(content, c.surface());
    TextView message = views.body(card, context.getString(R.string.results_unreadable));
    host.speakers().add(message, "results-unreadable");
  }

  private void renderEmpty(LinearLayout content) {
    LinearLayout card = views.card(content, c.surface());
    card.setGravity(Gravity.CENTER_HORIZONTAL);
    ImageView snail = views.picture(Look.mascot(false));
    if (snail != null) {
      snail.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO);
      LinearLayout.LayoutParams params =
          new LinearLayout.LayoutParams(views.dp(140), views.dp(140));
      params.gravity = Gravity.CENTER_HORIZONTAL;
      params.bottomMargin = views.dp(12);
      card.addView(snail, params);
    }
    TextView message = views.body(card, context.getString(R.string.carnet_empty));
    message.setGravity(Gravity.CENTER_HORIZONTAL);
    host.speakers().add(message, ClipKeys.CARNET_EMPTY);
  }

  private void renderEntryCard(Grid grid, Entry entry) {
    LinearLayout card = grid.card();
    boolean wide = views.size().wide();
    if (wide) {
      card.setOrientation(LinearLayout.HORIZONTAL);
      card.setGravity(Gravity.CENTER_VERTICAL);
      card.setBaselineAligned(false);
    }

    int stampSide = wide ? 96 : 80;
    ImageView stamp = views.picture(Stamps.path(entry.game));
    if (stamp == null) {
      stamp = new ImageView(context);
      stamp.setImageResource(fallbackSymbol(entry.game));
      stamp.setScaleType(ImageView.ScaleType.FIT_CENTER);
    }
    stamp.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO);
    LinearLayout.LayoutParams stampParams =
        new LinearLayout.LayoutParams(views.dp(stampSide), views.dp(stampSide));
    if (wide) {
      stampParams.setMarginEnd(views.dp(16));
    } else {
      stampParams.gravity = Gravity.CENTER_HORIZONTAL;
      stampParams.bottomMargin = views.dp(8);
    }
    card.addView(stamp, stampParams);

    LinearLayout details = new LinearLayout(context);
    details.setOrientation(LinearLayout.VERTICAL);
    card.addView(
        details,
        wide ? new LinearLayout.LayoutParams(0, -2, 1) : new LinearLayout.LayoutParams(-1, -2));

    Button title =
        views.button(details, entry.game.title, 22, true, () -> host.openGame(entry.game));
    title.setTypeface(views.displayFace());
    if (grid.paired) title.setMinLines(2);
    host.speakers().add(title, ClipKeys.title(entry.game.id));

    if (entry.result.revision == entry.game.revision) {
      views.body(details, context.getString(R.string.game_done));
      if (entry.result.scored) {
        views.body(
            details,
            context.getString(R.string.best_score, entry.result.score, entry.result.maximum));
      }
    } else {
      views.body(details, context.getString(R.string.previous_version_done));
    }

    String playCountLine =
        context
            .getResources()
            .getQuantityString(
                R.plurals.carnet_play_count, entry.result.attempts, entry.result.attempts);
    views.body(details, playCountLine);
  }

  private List<Entry> completedEntries(LocalData.Child child) {
    Map<String, LocalData.Result> results = host.localData().completedResults(child);
    if (results.isEmpty()) return List.of();
    List<Entry> entries = new ArrayList<>();
    List<GameDefinition> games = host.games();
    for (int i = 0; i < games.size(); i++) {
      GameDefinition game = games.get(i);
      LocalData.Result result = results.get(game.id);
      if (result == null) continue;
      entries.add(new Entry(game, result, latestTimestamp(result), i));
    }
    return entries;
  }

  private static long latestTimestamp(LocalData.Result result) {
    long latest = 0L;
    for (LocalData.Attempt attempt : result.history) {
      if (attempt.completedAtMillis > latest) latest = attempt.completedAtMillis;
    }
    return latest;
  }

  private static int fallbackSymbol(GameDefinition game) {
    if (game.classifications.isEmpty()) return R.drawable.symbol_game;
    return Symbols.forSubject(game.classifications.get(0).subject);
  }

  /** Completed-game cards, two to a row on a wide screen at normal text, else one. */
  private final class Grid {
    private final LinearLayout content;
    private final boolean paired = views.size().extraWide() && !views.size().largeText();
    private LinearLayout open;

    Grid(LinearLayout content) {
      this.content = content;
    }

    LinearLayout card() {
      if (!paired) return views.card(content, c.surface());
      boolean second = open != null;
      LinearLayout row = open;
      if (!second) {
        row = CellRow.create(context);
        views.add(content, row, 14);
      }
      LinearLayout card = views.gridCard(row, c.surface());
      CellRow.place(row, card, -1, views.dp(16));
      open = second ? null : row;
      return card;
    }

    void finish() {
      if (open != null) CellRow.fill(open, 2, -1, views.dp(16));
      open = null;
    }
  }
}
