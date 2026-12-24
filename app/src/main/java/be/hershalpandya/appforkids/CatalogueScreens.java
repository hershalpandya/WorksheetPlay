package be.hershalpandya.appforkids;

import android.content.Context;
import android.graphics.Color;
import android.graphics.Typeface;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.widget.Button;
import android.widget.FrameLayout;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.TextView;
import androidx.core.util.Function;
import be.hershalpandya.appforkids.CatalogueFilter.Facet;
import be.hershalpandya.appforkids.CatalogueFilter.Option;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

/** The game list and its filters. */
final class CatalogueScreens {
  private final Context context;
  private final ScreenHost host;
  private final Views views;
  private final Dialogs dialogs;
  private final Look.Palette c = Look.COLORS;
  private CatalogueFilter filter = CatalogueFilter.ALL;
  private String openSeriesId;

  /** The chosen year, subject and topic; the activity keeps them across a rotation. */
  CatalogueFilter filter() {
    return filter;
  }

  void restoreFilter(CatalogueFilter filter) {
    this.filter = filter;
  }

  String openSeriesId() {
    return openSeriesId;
  }

  void restoreOpenSeries(String seriesId) {
    this.openSeriesId = seriesId;
  }

  void clearOpenSeries() {
    this.openSeriesId = null;
  }

  CatalogueScreens(Context context, ScreenHost host, Views views, Dialogs dialogs) {
    this.context = context;
    this.host = host;
    this.views = views;
    this.dialogs = dialogs;
  }

  void renderCatalogue(LinearLayout content) {
    if (host.selectedChild() != null) {
      if (!host.localData().resultsReadable() || !host.localData().progressReadable())
        dialogs.recoveryButton(content, host.localData(), host::render);
    }
    // The active filters show in the button itself (#238), so the first games stay on screen.
    List<String> active = new ArrayList<>();
    for (Facet facet : Facet.values()) {
      String label = filter.chosenLabel(facet, host.games(), AppProfile.GRADES);
      if (label != null) active.add(label);
    }
    String filtersLabel =
        active.isEmpty()
            ? context.getString(R.string.filters)
            : context.getString(R.string.active_filters, String.join(" · ", active));
    List<Option> subjects =
        CatalogueFilter.ALL.options(Facet.SUBJECT, host.games(), AppProfile.GRADES);
    if (views.wideScreen()) {
      LinearLayout titleRow = new LinearLayout(context);
      titleRow.setOrientation(LinearLayout.HORIZONTAL);
      titleRow.setGravity(Gravity.CENTER_VERTICAL);
      titleRow.setBaselineAligned(false);
      TextView heading = views.heading(titleRow, context.getString(R.string.games), 38);
      LinearLayout.LayoutParams headingParams = new LinearLayout.LayoutParams(-2, -2);
      headingParams.setMarginEnd(views.dp(12));
      heading.setLayoutParams(headingParams);
      View spacer = new View(context);
      titleRow.addView(spacer, new LinearLayout.LayoutParams(0, 0, 1f));
      Button filtersButton =
          views.withSymbol(
              views.makeButton(filtersLabel, 18, false, () -> host.show(Screen.FILTERS)),
              R.drawable.symbol_filters);
      filtersButton.setMinHeight(views.dp(48 + Look.DEPTH));
      titleRow.addView(filtersButton, new LinearLayout.LayoutParams(-2, -2));
      views.add(content, titleRow, 6);
      host.speakers().add(heading, "games");
      host.speakers().add(filtersButton, "filters");
    } else {
      host.speakers().add(views.heading(content, context.getString(R.string.games), 38), "games");
      host.speakers()
          .add(
              views.button(
                  content,
                  filtersLabel,
                  20,
                  false,
                  R.drawable.symbol_filters,
                  () -> host.show(Screen.FILTERS)),
              "filters");
    }
    if (subjects.size() >= 2) {
      views.add(content, subjectChips(subjects), 8);
    }
    Map<String, ExerciseProgress> places =
        host.selectedChild() == null
            ? Map.of()
            : host.localData().progressFor(host.selectedChild());
    Map<String, Round> resumable = new HashMap<>();
    // Cards keep the catalogue's order, so they do not move between visits; a game with a saved
    // place keeps its « En cours » line where it is.
    List<GameDefinition> ordered = new ArrayList<>();
    for (GameDefinition entry : host.games()) {
      if (!filter.accepts(entry)) continue;
      Round saved = host.resumeRound(entry, places.get(entry.id));
      if (saved != null) resumable.put(entry.id, saved);
      ordered.add(entry);
    }
    for (GameSeries.CatalogueItem item : GameSeries.group(ordered, host.series())) {
      if (item instanceof GameSeries.SeriesItem group) {
        renderSeriesCard(content, group.series(), group.games(), resumable);
      } else if (item instanceof GameSeries.GameItem single) {
        renderGameCard(content, single.game(), resumable.get(single.game().id));
      }
    }
    if (ordered.isEmpty()) {
      host.speakers()
          .add(views.body(content, context.getString(R.string.no_games_for_filter)), "no-games");
      host.speakers()
          .add(
              views.button(
                  content,
                  context.getString(R.string.clear_filters),
                  20,
                  false,
                  R.drawable.symbol_clear_filters,
                  this::clearFilters),
              "clear-filters");
    }
  }

  void renderSeries(LinearLayout content) {
    GameSeries.Series series = findSeries(openSeriesId);
    if (series == null) {
      openSeriesId = null;
      renderCatalogue(content);
      return;
    }
    Map<String, ExerciseProgress> places =
        host.selectedChild() == null
            ? Map.of()
            : host.localData().progressFor(host.selectedChild());
    Map<String, GameDefinition> byId = new HashMap<>();
    for (GameDefinition game : host.games()) {
      if (filter.accepts(game)) byId.put(game.id, game);
    }
    List<GameDefinition> members = new ArrayList<>();
    Map<String, Round> resumable = new HashMap<>();
    for (String id : series.gameIds()) {
      GameDefinition member = byId.get(id);
      if (member == null) continue;
      members.add(member);
      Round saved = host.resumeRound(member, places.get(member.id));
      if (saved != null) resumable.put(member.id, saved);
    }
    if (members.isEmpty()) {
      openSeriesId = null;
      renderCatalogue(content);
      return;
    }
    views.button(
        content,
        context.getString(R.string.back_to_games),
        20,
        false,
        R.drawable.symbol_back,
        () -> {
          openSeriesId = null;
          host.show(Screen.CATALOGUE);
        });
    views.heading(content, series.title(), 38);
    if (!series.description().isEmpty()) {
      views.body(content, series.description());
    }
    renderSeriesProgress(content, members, resumable);
    for (GameDefinition entry : members) {
      renderGameCard(content, entry, resumable.get(entry.id));
    }
  }

  private GameSeries.Series findSeries(String id) {
    if (id == null) return null;
    for (GameSeries.Series s : host.series()) {
      if (s.id().equals(id)) return s;
    }
    return null;
  }

  private void renderGameCard(LinearLayout content, GameDefinition entry, Round resumed) {
    GameCard card =
        gameCard(
            content,
            entry.title,
            Look.gamePicture(entry.id),
            gamePicture(entry),
            subjectColour(entry),
            () -> host.openGame(entry));
    host.speakers()
        .add(
            views.button(
                card.top(), entry.title, 26, true, gamePicture(entry), () -> host.openGame(entry)),
            ClipKeys.title(entry.id));
    tags(card.details(), entry);
    views.body(card.details(), entry.objective);
    showResult(card.details(), entry, resumed);
  }

  private void renderSeriesCard(
      LinearLayout content,
      GameSeries.Series series,
      List<GameDefinition> members,
      Map<String, Round> resumable) {
    GameDefinition first = members.get(0);
    Runnable open =
        () -> {
          openSeriesId = series.id();
          host.show(Screen.SERIES);
        };
    GameCard card =
        gameCard(
            content,
            series.title(),
            Look.gamePicture(series.pictureGameId()),
            gamePicture(first),
            subjectColour(first),
            open);
    views.button(card.top(), series.title(), 26, true, gamePicture(first), open);
    seriesTags(card.details(), first, members);
    if (!series.description().isEmpty()) {
      views.body(card.details(), series.description());
    }
    renderSeriesProgress(card.details(), members, resumable);
  }

  private void renderSeriesProgress(
      LinearLayout parent, List<GameDefinition> members, Map<String, Round> resumable) {
    if (host.selectedChild() == null) return;
    int done = 0;
    String inProgressTitle = null;
    for (GameDefinition member : members) {
      LocalData.ResultStatus status =
          host.localData().resultStatus(host.selectedChild(), member.id, member.revision);
      if (status == LocalData.ResultStatus.CURRENT) done++;
      if (inProgressTitle == null && resumable.get(member.id) != null) {
        inProgressTitle = member.title;
      }
    }
    int total = members.size();
    if (done == total) {
      views.body(parent, context.getString(R.string.series_all_done));
    } else {
      views.body(
          parent,
          context.getResources().getQuantityString(R.plurals.series_done, total, done, total));
    }
    if (inProgressTitle != null) {
      views.body(parent, context.getString(R.string.series_in_progress, inProgressTitle));
    }
  }

  private void seriesTags(LinearLayout parent, GameDefinition first, List<GameDefinition> members) {
    boolean wide = views.wideScreen();
    LinearLayout row = new LinearLayout(context);
    row.setOrientation(wide ? LinearLayout.HORIZONTAL : LinearLayout.VERTICAL);
    row.setGravity(wide ? Gravity.CENTER_VERTICAL : Gravity.START);
    views.add(parent, row, 10);
    String range = GameSeries.yearRange(members);
    if (!range.isEmpty()) {
      row.addView(views.tag(range, c.ink()), new LinearLayout.LayoutParams(-2, -2));
    }
    if (!first.classifications.isEmpty()) {
      LinearLayout.LayoutParams subjectParams = new LinearLayout.LayoutParams(-2, -2);
      if (wide) subjectParams.setMarginStart(views.dp(10));
      else subjectParams.topMargin = views.dp(6);
      row.addView(
          views.tag(first.classifications.get(0).subjectLabel, subjectColour(first)),
          subjectParams);
    }
    int count = members.size();
    String countLabel =
        context.getResources().getQuantityString(R.plurals.series_game_count, count, count);
    LinearLayout.LayoutParams countParams = new LinearLayout.LayoutParams(-2, -2);
    if (wide) countParams.setMarginStart(views.dp(10));
    else countParams.topMargin = views.dp(6);
    row.addView(views.tag(countLabel, c.selection()), countParams);
  }

  private WrapRow subjectChips(List<Option> subjects) {
    WrapRow row = new WrapRow(context, views.dp(8), views.dp(8));
    boolean allSelected = !filter.isSet(Facet.SUBJECT);
    row.addView(
        chip(
            context.getString(R.string.all_games_chip),
            0,
            allSelected,
            c.selection(),
            () -> {
              filter = filter.with(Facet.SUBJECT, null).with(Facet.TOPIC, null);
              openSeriesId = null;
              host.show(Screen.CATALOGUE);
            }));
    Option chosenSubject = filter.chosen(Facet.SUBJECT);
    for (Option option : subjects) {
      boolean selected = chosenSubject != null && option.id().equals(chosenSubject.id());
      row.addView(
          chip(
              option.label(),
              Symbols.forSubject(option.id()),
              selected,
              c.subject(option.id()),
              () -> {
                filter = selectSubject(filter, option);
                openSeriesId = null;
                host.show(Screen.CATALOGUE);
              }));
    }
    return row;
  }

  private Button chip(String label, int symbol, boolean selected, int activeColor, Runnable tap) {
    Button button = new Button(context);
    button.setText(label);
    button.setTextSize(views.wideScreen() ? 16 : 17);
    button.setAllCaps(false);
    button.setSingleLine(true);
    button.setMinHeight(views.dp(48 + Look.DEPTH));
    button.setTypeface(Typeface.create("sans-serif-medium", Typeface.NORMAL));
    button.setSelected(selected);
    if (selected) {
      views.paint(button, activeColor, c.ink(), Color.WHITE, 3);
    } else {
      views.styleButton(button, false);
    }
    button.setPadding(views.dp(12), views.dp(6), views.dp(12), views.dp(6 + Look.DEPTH));
    if (symbol != 0) {
      views.setSymbol(button, symbol);
    }
    button.setOnClickListener(view -> tap.run());
    return button;
  }

  /** Horizontal flow container that wraps child chips onto a new row instead of clipping them. */
  private static final class WrapRow extends ViewGroup {
    private final int hGap;
    private final int vGap;

    WrapRow(Context context, int hGap, int vGap) {
      super(context);
      this.hGap = hGap;
      this.vGap = vGap;
    }

    @Override
    protected void onMeasure(int widthMeasureSpec, int heightMeasureSpec) {
      int maxWidth = MeasureSpec.getSize(widthMeasureSpec);
      int childWidthSpec = MeasureSpec.makeMeasureSpec(maxWidth, MeasureSpec.AT_MOST);
      int childHeightSpec = MeasureSpec.makeMeasureSpec(0, MeasureSpec.UNSPECIFIED);
      int x = 0;
      int totalHeight = 0;
      int rowHeight = 0;
      for (int i = 0; i < getChildCount(); i++) {
        View child = getChildAt(i);
        if (child.getVisibility() == GONE) continue;
        child.measure(childWidthSpec, childHeightSpec);
        int w = child.getMeasuredWidth();
        int h = child.getMeasuredHeight();
        if (x > 0 && x + w > maxWidth) {
          totalHeight += rowHeight + vGap;
          x = 0;
          rowHeight = 0;
        }
        x += w + hGap;
        rowHeight = Math.max(rowHeight, h);
      }
      totalHeight += rowHeight;
      setMeasuredDimension(maxWidth, totalHeight);
    }

    @Override
    protected void onLayout(boolean changed, int l, int t, int r, int b) {
      int maxWidth = r - l;
      int count = getChildCount();
      int y = 0;
      int rowStart = 0;
      while (rowStart < count) {
        int x = 0;
        int rowHeight = 0;
        int rowEnd = rowStart;
        while (rowEnd < count) {
          View child = getChildAt(rowEnd);
          if (child.getVisibility() == GONE) {
            rowEnd++;
            continue;
          }
          int w = child.getMeasuredWidth();
          if (x > 0 && x + w > maxWidth) break;
          rowHeight = Math.max(rowHeight, child.getMeasuredHeight());
          x += w + hGap;
          rowEnd++;
        }
        x = 0;
        for (int i = rowStart; i < rowEnd; i++) {
          View child = getChildAt(i);
          if (child.getVisibility() == GONE) continue;
          int w = child.getMeasuredWidth();
          int h = child.getMeasuredHeight();
          int top = y + (rowHeight - h) / 2;
          child.layout(x, top, x + w, top + h);
          x += w + hGap;
        }
        y += rowHeight + vGap;
        rowStart = rowEnd;
      }
    }
  }

  private static CatalogueFilter selectSubject(CatalogueFilter current, Option subject) {
    CatalogueFilter next = current.with(Facet.SUBJECT, subject);
    Option topic = current.chosen(Facet.TOPIC);
    if (topic != null && topic.topic() != null && !topic.topic().subject().equals(subject.id())) {
      next = next.with(Facet.TOPIC, null);
    }
    return next;
  }

  private void showResult(LinearLayout card, GameDefinition entry, Round resumed) {
    if (host.selectedChild() == null) return; // Worksheet preview has no profile or progress.
    LocalData.ResultStatus status =
        host.localData().resultStatus(host.selectedChild(), entry.id, entry.revision);
    if (status == LocalData.ResultStatus.UNREADABLE)
      host.speakers()
          .add(
              views.body(card, context.getString(R.string.results_unreadable)),
              "results-unreadable");
    else if (status == LocalData.ResultStatus.CURRENT) {
      host.speakers()
          .add(views.body(card, context.getString(R.string.game_done)), ClipKeys.GAME_DONE);
      LocalData.Result result =
          host.localData().result(host.selectedChild(), entry.id, entry.revision);
      if (result != null && result.scored)
        host.speakers()
            .addSequence(
                views.body(
                    card, context.getString(R.string.best_score, result.score, result.maximum)),
                outOf(ClipKeys.BEST_SCORE, result.score, result.maximum));
    } else if (status == LocalData.ResultStatus.PREVIOUS)
      host.speakers()
          .add(
              views.body(card, context.getString(R.string.previous_version_done)),
              ClipKeys.GAME_PREVIOUS_DONE);

    // Only the count is read aloud: points are hard to follow at six (#92).
    if (resumed != null)
      host.speakers()
          .addSequence(
              views.body(card, views.progressLabel(resumed)),
              outOf(ClipKeys.IN_PROGRESS, resumed.answeredCount(), resumed.itemCount()));
  }

  /** « <label> · <part> · sur · <whole> », from the approved number clips. */
  private List<ReadAloudPlayer.Clip> outOf(String label, int part, int whole) {
    return List.of(
        host.readAloud().approved(label),
        host.readAloud().approved("number-" + part),
        host.readAloud().approved(ClipKeys.OUT_OF),
        host.readAloud().approved("number-" + whole));
  }

  void renderFilters(LinearLayout content) {
    switch (host.screen()) {
      case FILTERS:
        host.speakers()
            .add(views.heading(content, context.getString(R.string.filters), 38), "filters");
        filterButton(
            content,
            Facet.YEAR,
            R.string.year_filter,
            R.string.all_years_short,
            R.drawable.symbol_year,
            Screen.FILTER_YEAR);
        filterButton(
            content,
            Facet.SUBJECT,
            R.string.subject_filter,
            R.string.all_subjects_short,
            R.drawable.symbol_subject,
            Screen.FILTER_SUBJECT);
        filterButton(
            content,
            Facet.TOPIC,
            R.string.topic_filter,
            R.string.all_topics_short,
            R.drawable.symbol_topic,
            Screen.FILTER_TOPIC);
        if (filter.active()) {
          host.speakers()
              .add(
                  views.button(
                      content,
                      context.getString(R.string.clear_filters),
                      20,
                      false,
                      R.drawable.symbol_clear_filters,
                      this::clearFilters),
                  "clear-filters");
        }
        BoardChrome.addCatalogueButton(context, host, views, content);
        break;
      case FILTER_YEAR:
        host.speakers().add(views.heading(content, context.getString(R.string.year), 38), "year");
        filterChoices(
            content,
            Facet.YEAR,
            new FilterChoice(
                context.getString(R.string.all_years), "all-years", R.drawable.symbol_year),
            option -> R.drawable.symbol_year);
        break;
      case FILTER_SUBJECT:
        host.speakers()
            .add(views.heading(content, context.getString(R.string.subject), 38), "subject");
        filterChoices(
            content,
            Facet.SUBJECT,
            new FilterChoice(
                context.getString(R.string.all_subjects),
                "all-subjects",
                R.drawable.symbol_subject),
            option -> Symbols.forSubject(option.id()));
        break;
      case FILTER_TOPIC:
        host.speakers().add(views.heading(content, context.getString(R.string.topic), 38), "topic");
        filterChoices(
            content,
            Facet.TOPIC,
            new FilterChoice(
                context.getString(R.string.all_topics), "all-topics", R.drawable.symbol_topic),
            option -> R.drawable.symbol_topic);
        break;
      default:
        throw new IllegalStateException("Expected a filter screen");
    }
  }

  /** The button that opens a facet's choices, naming the current choice. */
  private void filterButton(
      LinearLayout content, Facet facet, int format, int all, int symbol, Screen choices) {
    String chosen = filter.chosenLabel(facet, host.games(), AppProfile.GRADES);
    String label = chosen == null ? context.getString(all) : chosen;
    host.speakers()
        .add(
            views.button(
                content,
                context.getString(format, label),
                22,
                false,
                symbol,
                () -> host.show(choices)),
            filter.buttonClip(facet));
  }

  /** One button on a filter choice screen: its words, its clip and its symbol. */
  private record FilterChoice(String label, String clip, int symbol) {}

  private void filterChoices(
      LinearLayout content, Facet facet, FilterChoice all, Function<Option, Integer> symbol) {
    choiceButton(content, all, () -> filter = filter.with(facet, null));
    for (Option option : filter.options(facet, host.games(), AppProfile.GRADES)) {
      FilterChoice choice =
          new FilterChoice(
              option.label(), CatalogueFilter.clip(facet, option), symbol.apply(option));
      choiceButton(content, choice, () -> filter = filter.with(facet, option));
    }
    host.speakers()
        .add(
            views.button(
                content,
                context.getString(R.string.back_to_filters),
                20,
                false,
                R.drawable.symbol_back,
                () -> host.show(Screen.FILTERS)),
            "back-to-filters");
  }

  private void choiceButton(LinearLayout content, FilterChoice choice, Runnable select) {
    host.speakers()
        .add(
            views.button(
                content,
                choice.label(),
                22,
                false,
                choice.symbol(),
                () -> {
                  select.run();
                  host.show(Screen.CATALOGUE);
                }),
            choice.clip());
  }

  private void clearFilters() {
    filter = CatalogueFilter.ALL;
    openSeriesId = null;
    host.show(Screen.CATALOGUE);
  }

  /**
   * The picture on a game card (R9): its first subject's symbol, or a puzzle piece for a new
   * subject or an unclassified worksheet draft.
   */
  private static int gamePicture(GameDefinition entry) {
    if (entry.classifications.isEmpty()) return R.drawable.symbol_game;
    return Symbols.forSubject(entry.classifications.get(0).subject);
  }

  /** Where a game card's title button goes, and where its labels and result go. */
  private record GameCard(LinearLayout top, LinearLayout details) {}

  /**
   * A game or series card with its picture on its subject's colour. On a wide screen the picture
   * stands beside everything; on a phone the title comes first, with the picture beside the
   * details.
   */
  private GameCard gameCard(
      LinearLayout parent,
      String cardTitle,
      String picturePath,
      int fallbackSymbol,
      int colour,
      Runnable onArtTap) {
    LinearLayout card = views.card(parent, c.surface());
    boolean wide = views.wideScreen();
    LinearLayout title = card;
    LinearLayout row = card;
    if (wide) {
      card.setOrientation(LinearLayout.HORIZONTAL);
    } else {
      title = new LinearLayout(context);
      title.setOrientation(LinearLayout.VERTICAL);
      card.addView(title, new LinearLayout.LayoutParams(-1, -2));
      row = new LinearLayout(context);
      row.setOrientation(LinearLayout.HORIZONTAL);
      card.addView(row, new LinearLayout.LayoutParams(-1, -2));
    }
    row.setBaselineAligned(false);
    FrameLayout art = new FrameLayout(context);
    art.setBackground(views.rounded(colour, Look.RADIUS));
    int side = wide ? 176 : 96;
    LinearLayout.LayoutParams artParams =
        new LinearLayout.LayoutParams(views.dp(side), views.dp(side));
    artParams.topMargin = views.dp(wide ? 6 : 12);
    artParams.setMarginEnd(views.dp(wide ? 18 : 14));
    row.addView(art, artParams);
    ImageView picture = views.picture(picturePath);
    if (picture == null) {
      picture = new ImageView(context);
      picture.setImageResource(fallbackSymbol);
      picture.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO);
    }
    int inset = views.dp(side / 24);
    FrameLayout.LayoutParams pictureParams = new FrameLayout.LayoutParams(-1, -1);
    pictureParams.setMargins(inset, inset, inset, inset);
    art.addView(picture, pictureParams);
    // The title is the single screen-reader target; the picture shares its tap action.
    art.setOnClickListener(view -> onArtTap.run());
    art.setContentDescription(cardTitle);
    art.setFocusable(false);
    art.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO);
    LinearLayout info = new LinearLayout(context);
    info.setOrientation(LinearLayout.VERTICAL);
    row.addView(info, new LinearLayout.LayoutParams(0, -2, 1));
    return new GameCard(wide ? info : title, info);
  }

  private int subjectColour(GameDefinition entry) {
    return c.subject(entry.classifications.isEmpty() ? "" : entry.classifications.get(0).subject);
  }

  /** A game's year and subject as labels: the same words as before, on the subject's colour. */
  private void tags(LinearLayout parent, GameDefinition entry) {
    // Side by side on a wide screen; stacked on a phone, so a long subject never splits a word.
    boolean wide = views.wideScreen();
    LinearLayout row = new LinearLayout(context);
    row.setOrientation(wide ? LinearLayout.HORIZONTAL : LinearLayout.VERTICAL);
    row.setGravity(wide ? Gravity.CENTER_VERTICAL : Gravity.START);
    views.add(parent, row, 10);
    row.addView(views.tag(entry.year, c.ink()), new LinearLayout.LayoutParams(-2, -2));
    if (entry.classificationLabel == null || entry.classificationLabel.isEmpty()) return;
    LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(-2, -2);
    if (wide) params.setMarginStart(views.dp(10));
    else params.topMargin = views.dp(6);
    row.addView(views.tag(entry.classificationLabel, subjectColour(entry)), params);
  }
}
