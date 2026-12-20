package be.hershalpandya.appforkids;

import android.content.Context;
import android.view.Gravity;
import android.view.View;
import android.widget.FrameLayout;
import android.widget.ImageView;
import android.widget.LinearLayout;
import androidx.core.util.Function;
import be.hershalpandya.appforkids.CatalogueFilter.Facet;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

/** The game list and its filters. */
final class CatalogueScreens {
  private final Context context;
  private final ScreenHost host;
  private final Views views;
  private final ProfileScreens profileScreens;
  private final GameScreens gameScreens;
  private final Look.Palette c = Look.COLORS;
  private CatalogueFilter filter = CatalogueFilter.ALL;

  /** The chosen year, subject and topic; the activity keeps them across a rotation. */
  CatalogueFilter filter() {
    return filter;
  }

  void restoreFilter(CatalogueFilter filter) {
    this.filter = filter;
  }

  CatalogueScreens(
      Context context,
      ScreenHost host,
      Views views,
      ProfileScreens profileScreens,
      GameScreens gameScreens) {
    this.context = context;
    this.host = host;
    this.views = views;
    this.profileScreens = profileScreens;
    this.gameScreens = gameScreens;
  }

  void renderCatalogue(LinearLayout content) {
    host.speakers().add(views.heading(content, context.getString(R.string.games), 38), "games");
    if (host.selectedChild() != null) {
      if (!host.localData().resultsReadable() || !host.localData().progressReadable())
        profileScreens.recoveryButton(content);
    }
    // The active filters show in the button itself (#238), so the first games stay on screen.
    List<String> active = new ArrayList<>();
    for (Facet facet : Facet.values()) {
      String chosen = filter.chosen(facet);
      if (chosen != null) {
        String label = CatalogueFilter.options(facet, host.games(), AppProfile.GRADES).get(chosen);
        if (label != null) active.add(label);
      }
    }
    host.speakers()
        .add(
            views.button(
                content,
                active.isEmpty()
                    ? context.getString(R.string.filters)
                    : context.getString(R.string.active_filters, String.join(" · ", active)),
                20,
                false,
                R.drawable.symbol_filters,
                () -> host.show(Screen.FILTERS)),
            "filters");
    Map<String, ExerciseProgress> places =
        host.selectedChild() == null
            ? Map.of()
            : host.localData().progressFor(host.selectedChild());
    Map<String, Round> resumable = new HashMap<>();
    List<GameDefinition> ordered = new ArrayList<>();
    List<GameDefinition> otherGames = new ArrayList<>();
    for (GameDefinition entry : host.games()) {
      if (!filter.accepts(entry)) continue;
      Round saved = host.resumeRound(entry, places.get(entry.id));
      if (saved == null) {
        otherGames.add(entry);
      } else {
        resumable.put(entry.id, saved);
        ordered.add(entry);
      }
    }
    ordered.addAll(otherGames);
    for (GameDefinition entry : ordered) {
      GameCard card = gameCard(content, entry);
      host.speakers()
          .add(
              views.button(
                  card.top(),
                  entry.title,
                  26,
                  true,
                  gamePicture(entry),
                  () -> host.openGame(entry)),
              entry.clip("title"));
      tags(card.details(), entry);
      views.body(card.details(), entry.objective);
      showResult(card.details(), entry, resumable.get(entry.id));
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
      host.speakers().add(views.body(card, context.getString(R.string.game_done)), "game-done");
      LocalData.Result result =
          host.localData().result(host.selectedChild(), entry.id, entry.revision);
      if (result != null && result.scored)
        host.speakers()
            .addSequence(
                views.body(
                    card, context.getString(R.string.best_score, result.score, result.maximum)),
                outOf("best-score", result.score, result.maximum));
    } else if (status == LocalData.ResultStatus.PREVIOUS)
      host.speakers()
          .add(
              views.body(card, context.getString(R.string.previous_version_done)),
              "game-previous-done");

    // Only the count is read aloud: points are hard to follow at six (#92).
    if (resumed != null)
      host.speakers()
          .addSequence(
              views.body(card, views.progressLabel(resumed)),
              outOf("in-progress", resumed.answeredCount(), resumed.itemCount()));
  }

  /** « <label> · <part> · sur · <whole> », from the approved number clips. */
  private List<ReadAloudPlayer.Clip> outOf(String label, int part, int whole) {
    return List.of(
        host.readAloud().approved(label),
        host.readAloud().approved("number-" + part),
        host.readAloud().approved("out-of"),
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
        gameScreens.catalogueButton(content);
        break;
      case FILTER_YEAR:
        host.speakers().add(views.heading(content, context.getString(R.string.year), 38), "year");
        filterChoices(
            content,
            Facet.YEAR,
            new FilterChoice(
                context.getString(R.string.all_years), "all-years", R.drawable.symbol_year),
            value -> R.drawable.symbol_year);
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
            Symbols::forSubject);
        break;
      case FILTER_TOPIC:
        host.speakers().add(views.heading(content, context.getString(R.string.topic), 38), "topic");
        filterChoices(
            content,
            Facet.TOPIC,
            new FilterChoice(
                context.getString(R.string.all_topics), "all-topics", R.drawable.symbol_topic),
            value -> R.drawable.symbol_topic);
        break;
      default:
        throw new IllegalStateException("Expected a filter screen");
    }
  }

  /** The button that opens a facet's choices, naming the current choice. */
  private void filterButton(
      LinearLayout content, Facet facet, int format, int all, int symbol, Screen choices) {
    String chosen = filter.chosen(facet);
    String label =
        chosen == null
            ? context.getString(all)
            : CatalogueFilter.options(facet, host.games(), AppProfile.GRADES).get(chosen);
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
      LinearLayout content, Facet facet, FilterChoice all, Function<String, Integer> symbol) {
    choiceButton(content, all, () -> filter = filter.with(facet, null));
    Map<String, String> options = CatalogueFilter.options(facet, host.games(), AppProfile.GRADES);
    for (Map.Entry<String, String> option : options.entrySet()) {
      FilterChoice choice =
          new FilterChoice(
              option.getValue(),
              CatalogueFilter.clip(facet, option.getKey()),
              symbol.apply(option.getKey()));
      choiceButton(content, choice, () -> filter = filter.with(facet, option.getKey()));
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
   * A game card with its picture on its subject's colour. On a wide screen the picture stands
   * beside everything; on a phone the title comes first, with the picture beside the details.
   */
  private GameCard gameCard(LinearLayout parent, GameDefinition entry) {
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
    art.setBackground(views.rounded(subjectColour(entry), Look.RADIUS));
    int side = wide ? 176 : 96;
    LinearLayout.LayoutParams artParams =
        new LinearLayout.LayoutParams(views.dp(side), views.dp(side));
    artParams.topMargin = views.dp(wide ? 6 : 12);
    artParams.setMarginEnd(views.dp(wide ? 18 : 14));
    row.addView(art, artParams);
    ImageView picture = views.picture(Look.gamePicture(entry.id));
    if (picture == null) {
      picture = new ImageView(context);
      picture.setImageResource(gamePicture(entry));
      picture.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO);
    }
    int inset = views.dp(side / 24);
    FrameLayout.LayoutParams pictureParams = new FrameLayout.LayoutParams(-1, -1);
    pictureParams.setMargins(inset, inset, inset, inset);
    art.addView(picture, pictureParams);
    // The title is the single screen-reader target; the picture shares its tap action.
    art.setOnClickListener(view -> host.openGame(entry));
    art.setContentDescription(entry.title);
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
