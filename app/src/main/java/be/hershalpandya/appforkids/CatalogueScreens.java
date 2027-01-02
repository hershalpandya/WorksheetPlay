package be.hershalpandya.appforkids;

import android.content.Context;
import android.content.res.ColorStateList;
import android.graphics.Color;
import android.graphics.Typeface;
import android.graphics.drawable.Drawable;
import android.graphics.drawable.RippleDrawable;
import android.graphics.drawable.StateListDrawable;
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

  /** Finds the « ready without Internet » label among a game's tags. */
  private static final String READY_TAG = "ready";

  /** The tag rows of the shown games, when sounds are downloaded. */
  private final Map<WrapRow, GameDefinition> soundRows = new HashMap<>();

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
    soundRows.clear();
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
    WrapRow chips = subjects.size() >= 2 ? subjectChips(subjects) : null;
    boolean hasChild = host.selectedChild() != null;
    if (views.size().wide()) {
      // Each in a row of its own, which its 🔊 joins.
      boolean largeText = views.size().largeText();
      // At 130%-200% font scale, keep the header compact so the first game / « Effacer les
      // filtres » stays on the first screen (LayoutScreenshotTest[tablet-largest]).
      int headingSize = largeText ? 28 : 38;
      int controlTextSize = largeText ? 14 : 18;
      LinearLayout start = new LinearLayout(context);
      TextView heading = views.title(start, context.getString(R.string.games), headingSize);
      heading.setLayoutParams(new LinearLayout.LayoutParams(-2, -2));
      views.plate(start);

      ViewGroup end;
      if (largeText) {
        end = new WrapRow(context, views.dp(12), views.dp(8));
      } else {
        LinearLayout endRow = new LinearLayout(context);
        endRow.setOrientation(LinearLayout.HORIZONTAL);
        endRow.setGravity(Gravity.CENTER_VERTICAL);
        end = endRow;
      }

      Button carnetButton = null;
      if (hasChild) {
        LinearLayout carnetBox = new LinearLayout(context);
        carnetButton =
            views.withSymbol(
                views.makeButton(
                    context.getString(R.string.my_carnet),
                    controlTextSize,
                    false,
                    () -> host.show(Screen.CARNET)),
                R.drawable.symbol_finish);
        carnetButton.setMinHeight(views.dp(48 + Look.DEPTH));
        carnetBox.addView(carnetButton, new LinearLayout.LayoutParams(-2, -2));
        LinearLayout.LayoutParams carnetBoxParams = new LinearLayout.LayoutParams(-2, -2);
        if (!largeText) carnetBoxParams.setMarginEnd(views.dp(12));
        end.addView(carnetBox, carnetBoxParams);
      }

      LinearLayout filtersBox = new LinearLayout(context);
      Button filtersButton =
          views.withSymbol(
              views.makeButton(
                  filtersLabel, controlTextSize, false, () -> host.show(Screen.FILTERS)),
              R.drawable.symbol_filters);
      filtersButton.setMinHeight(views.dp(48 + Look.DEPTH));
      filtersBox.addView(filtersButton, new LinearLayout.LayoutParams(-2, -2));
      end.addView(filtersBox, new LinearLayout.LayoutParams(-2, -2));

      views.add(content, new ControlsRow(context, start, chips, end, views.dp(12)), 6);
      host.speakers().add(heading, "games");
      if (carnetButton != null) host.speakers().add(carnetButton, ClipKeys.MY_CARNET);
      host.speakers().add(filtersButton, "filters");
    } else {
      host.speakers().add(views.title(content, context.getString(R.string.games), 38), "games");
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
      if (hasChild) {
        host.speakers()
            .add(
                views.button(
                    content,
                    context.getString(R.string.my_carnet),
                    20,
                    false,
                    R.drawable.symbol_finish,
                    () -> host.show(Screen.CARNET)),
                ClipKeys.MY_CARNET);
      }
      if (chips != null) views.add(content, chips, 8);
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
    Grid grid = new Grid(content);
    for (GameSeries.CatalogueItem item : GameSeries.group(ordered, host.series())) {
      if (item instanceof GameSeries.SeriesItem group) {
        renderSeriesCard(grid, group.series(), group.games(), resumable);
      } else if (item instanceof GameSeries.GameItem single) {
        renderGameCard(grid, single.game(), resumable.get(single.game().id));
      }
    }
    grid.finish();
    if (ordered.isEmpty()) {
      LinearLayout about = views.size().wide() ? views.card(content, c.surface()) : content;
      host.speakers()
          .add(views.body(about, context.getString(R.string.no_games_for_filter)), "no-games");
      Button clear =
          views.button(
              about,
              context.getString(R.string.clear_filters),
              20,
              false,
              R.drawable.symbol_clear_filters,
              this::clearFilters);
      if (views.size().wide()) clear.getLayoutParams().width = -2;
      host.speakers().add(clear, "clear-filters");
    }
  }

  void renderSeries(LinearLayout content) {
    soundRows.clear();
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
    Button back =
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
    // Across the whole tablet a back button would look like the page's main action.
    if (views.size().wide()) back.getLayoutParams().width = -2;
    // On the wide page the words take a card, off the backdrop's scenery.
    LinearLayout about = views.size().wide() ? views.card(content, c.surface()) : content;
    views.title(about, series.title(), 38);
    if (!series.description().isEmpty()) {
      views.body(about, series.description());
    }
    renderSeriesProgress(about, members, resumable);
    Grid grid = new Grid(content);
    for (GameDefinition entry : members) {
      renderGameCard(grid, entry, resumable.get(entry.id));
    }
    grid.finish();
  }

  private GameSeries.Series findSeries(String id) {
    if (id == null) return null;
    for (GameSeries.Series s : host.series()) {
      if (s.id().equals(id)) return s;
    }
    return null;
  }

  private void renderGameCard(Grid grid, GameDefinition entry, Round resumed) {
    GameCard card =
        gameCard(
            grid,
            entry.title,
            Look.gamePicture(entry.id),
            gamePicture(entry),
            subjectColour(entry),
            () -> host.openGame(entry));
    Button title = titleButton(card.top(), entry.title, () -> host.openGame(entry));
    if (grid.paired) title.setMinLines(2);
    host.speakers().add(title, ClipKeys.title(entry.id));
    tags(card.details(), entry);
    views.body(card.details(), entry.objective);
    showResult(card.details(), entry, resumed);
  }

  private Button titleButton(LinearLayout parent, String title, Runnable open) {
    Button button = views.button(parent, title, 24, true, open);
    button.setTypeface(views.displayFace());
    return button;
  }

  private void renderSeriesCard(
      Grid grid,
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
            grid,
            series.title(),
            Look.gamePicture(series.pictureGameId()),
            gamePicture(first),
            subjectColour(first),
            open);
    Button title = titleButton(card.top(), series.title(), open);
    if (grid.paired) title.setMinLines(2);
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
    WrapRow row = tagRow(parent);
    String range = GameSeries.yearRange(members);
    if (!range.isEmpty()) row.addView(views.tag(range));
    if (!first.classifications.isEmpty()) {
      row.addView(views.tag(first.classifications.get(0).subjectLabel));
    }
    int count = members.size();
    String countLabel =
        context.getResources().getQuantityString(R.plurals.series_game_count, count, count);
    row.addView(views.tag(countLabel));
  }

  /** Labels side by side, wrapping in a narrow card so no word is split. */
  private WrapRow tagRow(LinearLayout parent) {
    WrapRow row = new WrapRow(context, views.dp(10), views.dp(6));
    views.add(parent, row, 10);
    return row;
  }

  private WrapRow subjectChips(List<Option> subjects) {
    WrapRow row = new WrapRow(context, views.dp(8), views.dp(8));
    boolean allSelected = !filter.isSet(Facet.SUBJECT);
    row.addView(
        chip(
            context.getString(R.string.all_games_chip),
            Look.subjectMedallion(null),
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
              Look.subjectMedallion(option.id()),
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

  private Button chip(
      String label,
      String medallionPath,
      int fallbackSymbol,
      boolean selected,
      int activeColor,
      Runnable tap) {
    Button button = new Button(context);
    button.setText(label);
    button.setTextSize(views.size().wide() ? 16 : 17);
    button.setAllCaps(false);
    button.setSingleLine(true);
    int chipDepth = 2;
    button.setMinHeight(views.dp(48 + chipDepth));
    // As narrow as its word, but never under the 48 dp a finger needs.
    button.setMinWidth(views.dp(48));
    button.setMinimumWidth(views.dp(48));
    button.setTypeface(Typeface.create("sans-serif-medium", Typeface.NORMAL));
    button.setSelected(selected);
    if (selected) {
      paintChip(button, activeColor, c.ink(), Color.WHITE, 2, chipDepth);
    } else {
      paintChip(button, c.surface(), c.edge(), c.ink(), 2, chipDepth);
    }
    button.setPadding(views.dp(12), views.dp(6), views.dp(12), views.dp(6 + chipDepth));
    // On a phone the words alone let the subjects share one row, so the games start higher.
    if (views.size().wide()) {
      views.setMedallion(button, medallionPath, fallbackSymbol, 32);
    }
    button.setOnClickListener(view -> tap.run());
    return button;
  }

  /** Flatter depth than game CTA buttons so subject filters stay visually calmer. */
  private void paintChip(Button button, int face, int rim, int words, int stroke, int depth) {
    int radius = Look.RADIUS;
    button.setTextColor(words);
    StateListDrawable states = new StateListDrawable();
    states.addState(
        new int[] {-android.R.attr.state_enabled},
        views.flat(face, rim, radius, depth, Math.max(2, stroke)));
    states.addState(
        new int[] {android.R.attr.state_pressed}, views.flat(face, rim, radius, depth, stroke));
    states.addState(
        new int[] {android.R.attr.state_focused}, views.raised(face, c.ink(), radius, depth, 4));
    states.addState(new int[] {}, views.raised(face, rim, radius, depth, stroke));
    int ripple = Look.contrast(face, Color.WHITE) > 3 ? 0x44ffffff : 0x22000000;
    button.setBackground(new RippleDrawable(ColorStateList.valueOf(ripple), states, null));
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
            .add(views.title(content, context.getString(R.string.filters), 38), "filters");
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
        host.speakers().add(views.title(content, context.getString(R.string.year), 38), "year");
        filterChoices(
            content,
            Facet.YEAR,
            new FilterChoice(
                context.getString(R.string.all_years), "all-years", R.drawable.symbol_year),
            option -> R.drawable.symbol_year);
        break;
      case FILTER_SUBJECT:
        host.speakers()
            .add(views.title(content, context.getString(R.string.subject), 38), "subject");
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
        host.speakers().add(views.title(content, context.getString(R.string.topic), 38), "topic");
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
  private static final class FilterChoice {
    private final String label;
    private final String clip;
    private final int symbol;

    FilterChoice(String label, String clip, int symbol) {
      this.label = label;
      this.clip = clip;
      this.symbol = symbol;
    }

    String label() {
      return label;
    }

    String clip() {
      return clip;
    }

    int symbol() {
      return symbol;
    }
  }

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
  private static final class GameCard {
    private final LinearLayout top;
    private final LinearLayout details;

    GameCard(LinearLayout top, LinearLayout details) {
      this.top = top;
      this.details = details;
    }

    LinearLayout top() {
      return top;
    }

    LinearLayout details() {
      return details;
    }
  }

  /** Game cards, two to a row on a wide screen at normal text, else one. */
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
      // Both cards of a row are as tall as the taller one.
      CellRow.place(row, card, -1, views.dp(16));
      open = second ? null : row;
      return card;
    }

    /** An odd last card keeps its half width. */
    void finish() {
      if (open != null) CellRow.fill(open, 2, -1, views.dp(16));
      open = null;
    }
  }

  /**
   * A game or series card with its picture on its subject's colour. On a wide screen the picture
   * stands beside everything; on a phone it sits between the title and the details, so both keep
   * the card's width.
   */
  private GameCard gameCard(
      Grid grid,
      String cardTitle,
      String picturePath,
      int fallbackSymbol,
      int colour,
      Runnable onArtTap) {
    LinearLayout card = grid.card();
    boolean wide = views.size().wide();
    LinearLayout title = null;
    if (wide) {
      card.setOrientation(LinearLayout.HORIZONTAL);
      card.setBaselineAligned(false);
    } else {
      title = new LinearLayout(context);
      title.setOrientation(LinearLayout.VERTICAL);
      card.addView(title, new LinearLayout.LayoutParams(-1, -2));
    }
    FrameLayout art = new FrameLayout(context);
    views.paintPicture(art, colour);
    int side = wide ? 200 : 120;
    LinearLayout.LayoutParams artParams =
        new LinearLayout.LayoutParams(views.dp(side), wide ? -1 : views.dp(side));
    // Beside the words it is as tall as they are, so no gap is left under it.
    art.setMinimumHeight(views.dp(side));
    artParams.topMargin = views.dp(wide ? 6 : 12);
    if (wide) artParams.setMarginEnd(views.dp(18));
    else artParams.gravity = Gravity.CENTER_HORIZONTAL;
    card.addView(art, artParams);
    ImageView picture = views.picture(picturePath);
    if (picture == null) {
      picture = new ImageView(context);
      picture.setImageResource(fallbackSymbol);
      picture.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO);
    }
    int inset = views.dp(side / 24);
    FrameLayout.LayoutParams pictureParams =
        new FrameLayout.LayoutParams(-1, views.dp(side) - 2 * inset - views.dp(Look.DEPTH));
    pictureParams.gravity = Gravity.CENTER_VERTICAL;
    pictureParams.setMargins(inset, inset, inset, inset + views.dp(Look.DEPTH));
    art.addView(picture, pictureParams);
    // The title is the single screen-reader target; the picture shares its tap action.
    art.setOnClickListener(view -> onArtTap.run());
    art.setContentDescription(cardTitle);
    art.setFocusable(false);
    art.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO);
    LinearLayout info = new LinearLayout(context);
    info.setOrientation(LinearLayout.VERTICAL);
    card.addView(
        info,
        wide ? new LinearLayout.LayoutParams(0, -2, 1) : new LinearLayout.LayoutParams(-1, -2));
    return new GameCard(wide ? info : title, info);
  }

  private int subjectColour(GameDefinition entry) {
    return c.subject(entry.classifications.isEmpty() ? "" : entry.classifications.get(0).subject);
  }

  /** A game's year and subject as labels: quiet, since the picture has its colour. */
  private void tags(LinearLayout parent, GameDefinition entry) {
    WrapRow row = tagRow(parent);
    row.addView(views.tag(entry.year));
    if (entry.classificationLabel != null && !entry.classificationLabel.isEmpty()) {
      row.addView(views.tag(entry.classificationLabel));
    }
    if (host.audio().downloads()) {
      soundRows.put(row, entry);
      showWhetherReady(row, entry);
    }
  }

  /**
   * Tags the shown games whose sound has arrived since they were drawn, and takes the tag from
   * those whose sound was removed to make room. Drawing the page again would scroll it back to the
   * top and stop the read-aloud.
   */
  void soundChanged() {
    soundRows.forEach(this::showWhetherReady);
  }

  private void showWhetherReady(WrapRow row, GameDefinition entry) {
    boolean isReady = host.audio().status(entry.id).state() == GameAudio.State.READY;
    View shown = row.findViewWithTag(READY_TAG);
    if (isReady == (shown != null)) return;
    if (!isReady) {
      row.removeView(shown);
      return;
    }
    TextView ready = views.tag(context.getString(R.string.plays_offline));
    views.setSymbol(ready, R.drawable.symbol_listen);
    // As small as the words, unlike a button's symbol.
    Drawable symbol = ready.getCompoundDrawablesRelative()[0];
    symbol.setBounds(0, 0, views.dp(28), views.dp(28));
    ready.setCompoundDrawablesRelative(symbol, null, null, null);
    ready.setGravity(Gravity.CENTER_VERTICAL);
    ready.setTag(READY_TAG);
    row.addView(ready);
  }
}
