package be.hershalpandya.appforkids;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertNotNull;
import static org.junit.Assert.assertTrue;

import android.graphics.Bitmap;
import android.graphics.drawable.BitmapDrawable;
import android.graphics.drawable.Drawable;
import android.graphics.drawable.GradientDrawable;
import android.graphics.drawable.LayerDrawable;
import android.view.View;
import android.view.ViewGroup;
import android.widget.Button;
import android.widget.TextView;
import be.hershalpandya.appforkids.CatalogueFilter.Facet;
import be.hershalpandya.appforkids.CatalogueFilter.Option;
import java.util.ArrayList;
import java.util.List;
import org.junit.Rule;
import org.junit.Test;
import org.junit.runner.RunWith;
import org.robolectric.RobolectricTestRunner;
import org.robolectric.RuntimeEnvironment;
import org.robolectric.annotation.Config;

/**
 * The catalogue and its filter screens, built without {@link MainActivity}: game cards open games,
 * the filter narrows the list and clears, survives a restore and a card shows saved progress
 * (#283).
 */
@RunWith(RobolectricTestRunner.class)
@Config(sdk = 35)
public final class CatalogueScreensTest {

  @Rule public final TestHooks hooks = new TestHooks();

  private static CatalogueScreens screens(ScreenRig rig) {
    return new CatalogueScreens(rig.activity, rig.host, rig.views, rig.dialogs);
  }

  @Test
  public void tappingAGamesTitleOpensThatGame() throws Exception {
    ScreenRig rig = new ScreenRig();
    CatalogueScreens catalogue = screens(rig);
    catalogue.renderCatalogue(rig.content);

    assertTrue(rig.hasText(AppScreens.P1_GAME));
    assertTrue(rig.hasText(AppScreens.P3_GAME));
    rig.tap(AppScreens.P3_GAME);

    assertEquals(List.of(rig.game(AppScreens.P3_GAME)), rig.host.opened);
  }

  @Test
  public void choosingAYearNarrowsTheCatalogueAndClearingBringsEveryGameBack() throws Exception {
    ScreenRig rig = new ScreenRig();
    CatalogueScreens catalogue = screens(rig);
    GameDefinition stars = rig.game(AppScreens.P1_GAME);
    GameDefinition words = rig.game(AppScreens.P3_GAME);
    assertFalse("The two games must differ in year", stars.year.equals(words.year));

    rig.host.screen = Screen.FILTER_YEAR;
    catalogue.renderFilters(rig.content);
    rig.tap(stars.year);

    assertEquals(stars.year, catalogue.filter().chosen(Facet.YEAR).id());
    assertEquals(Screen.CATALOGUE, rig.host.screen);
    rig.page();
    catalogue.renderCatalogue(rig.content);
    assertTrue(rig.hasText(AppScreens.P1_GAME));
    assertFalse(rig.hasText(AppScreens.P3_GAME));

    rig.host.screen = Screen.FILTERS;
    rig.page();
    catalogue.renderFilters(rig.content);
    rig.tap(rig.activity.getString(R.string.clear_filters));

    assertEquals(CatalogueFilter.ALL, catalogue.filter());
    assertEquals(Screen.CATALOGUE, rig.host.shown.get(rig.host.shown.size() - 1));
    rig.page();
    catalogue.renderCatalogue(rig.content);
    assertTrue(rig.hasText(AppScreens.P1_GAME));
    assertTrue(rig.hasText(AppScreens.P3_GAME));
  }

  @Test
  public void aSubjectChoiceHidesGamesOutsideItAndAnEmptyResultOffersToClear() throws Exception {
    ScreenRig rig = new ScreenRig();
    CatalogueScreens catalogue = screens(rig);
    GameDefinition stars = rig.game(AppScreens.P1_GAME);
    GameDefinition words = rig.game(AppScreens.P3_GAME);
    String subject = stars.classifications.get(0).subject;
    String label = stars.classifications.get(0).subjectLabel;
    assertFalse("The two games must differ in subject", words.classificationLabel.contains(label));

    rig.host.screen = Screen.FILTER_SUBJECT;
    catalogue.renderFilters(rig.content);
    rig.tap(label);

    assertEquals(subject, catalogue.filter().chosen(Facet.SUBJECT).id());
    rig.page();
    catalogue.renderCatalogue(rig.content);
    assertTrue(rig.hasText(AppScreens.P1_GAME));
    assertFalse(rig.hasText(AppScreens.P3_GAME));

    // A year with no game among the chosen subject's games shows the empty list and its way out;
    // the filter's own choices never lead there, so the filter is restored in that state.
    String emptyYear = null;
    for (String grade : AppProfile.GRADES) {
      CatalogueFilter candidate =
          CatalogueFilter.ALL
              .with(Facet.SUBJECT, Option.of(subject))
              .with(Facet.YEAR, Option.of(grade));
      if (rig.host.games().stream().noneMatch(candidate::accepts)) emptyYear = grade;
    }
    assertNotNull("Some grade has no game in the subject", emptyYear);
    catalogue.restoreFilter(
        CatalogueFilter.ALL
            .with(Facet.SUBJECT, Option.of(subject))
            .with(Facet.YEAR, Option.of(emptyYear)));
    rig.page();
    catalogue.renderCatalogue(rig.content);
    assertTrue(rig.hasText(rig.activity.getString(R.string.no_games_for_filter)));
    rig.tap(rig.activity.getString(R.string.clear_filters));
    assertEquals(CatalogueFilter.ALL, catalogue.filter());
    assertEquals(Screen.CATALOGUE, rig.host.screen);
  }

  @Test
  public void aRestoredFilterStillNarrowsTheCatalogue() throws Exception {
    ScreenRig rig = new ScreenRig();
    CatalogueScreens catalogue = screens(rig);
    GameDefinition words = rig.game(AppScreens.P3_GAME);
    CatalogueFilter chosen = CatalogueFilter.ALL.with(Facet.YEAR, Option.of(words.year));

    catalogue.restoreFilter(chosen);
    catalogue.renderCatalogue(rig.content);

    assertEquals(chosen, catalogue.filter());
    assertTrue(rig.hasText(AppScreens.P3_GAME));
    assertFalse(rig.hasText(AppScreens.P1_GAME));
    // The filters button names the active choice.
    assertTrue(rig.hasText(rig.activity.getString(R.string.active_filters, words.year)));
  }

  @Test
  public void aGameCardShowsTheSelectedChildsSavedProgress() throws Exception {
    ScreenRig rig = new ScreenRig();
    CatalogueScreens catalogue = screens(rig);
    GameDefinition stars = rig.game(AppScreens.P1_GAME);
    assertEquals(LocalData.AddResult.ADDED, rig.host.localData.addChild("Léa"));
    rig.host.selectedChild = rig.host.localData.children().get(0);
    List<Integer> attempts = new ArrayList<>();
    List<Integer> order = new ArrayList<>();
    for (int i = 0; i < stars.questions.size(); i++) {
      attempts.add(i == 0 ? 1 : 0);
      order.add(i);
    }
    ExerciseProgress saved =
        ExerciseProgress.questions(stars.revision, 1, GameRound.Feedback.NONE, attempts, order);
    assertTrue(rig.host.localData.saveProgress(rig.host.selectedChild, stars.id, saved));
    Round resumed = Round.resume(stars, saved);
    assertNotNull(resumed);
    String line = rig.views.progressLabel(resumed);

    catalogue.renderCatalogue(rig.content);

    // Only the game with a saved place shows an in-progress line.
    assertTrue(rig.visibleTexts().toString(), rig.hasText(line));
    int shown = 0;
    for (String text : rig.visibleTexts()) if (text.equals(line)) shown++;
    assertEquals(1, shown);
  }

  @Test
  public void aSavedPlaceOnALaterGameKeepsTheCardsInCatalogueOrder() throws Exception {
    ScreenRig rig = new ScreenRig();
    CatalogueScreens catalogue = screens(rig);
    assertEquals(LocalData.AddResult.ADDED, rig.host.localData.addChild("Léa"));
    rig.host.selectedChild = rig.host.localData.children().get(0);
    GameDefinition first = rig.host.games.get(0);
    GameDefinition last = rig.host.games.get(rig.host.games.size() - 1);
    Round place = Round.start(last);
    assertTrue(rig.host.localData.saveProgress(rig.host.selectedChild, last.id, place.progress()));

    catalogue.renderCatalogue(rig.content);

    List<String> texts = rig.visibleTexts();
    assertTrue(texts.indexOf(first.title) >= 0);
    assertTrue(texts.indexOf(first.title) < texts.indexOf(last.title));
    // The card with a saved place still shows its « En cours » line.
    assertTrue(texts.toString(), texts.contains(rig.views.progressLabel(place)));
  }

  @Test
  public void quickSubjectChipsFilterAndResetTheCatalogue() throws Exception {
    ScreenRig rig = new ScreenRig();
    CatalogueScreens catalogue = screens(rig);
    GameDefinition stars = rig.game(AppScreens.P1_GAME);
    GameDefinition words = rig.game(AppScreens.P3_GAME);
    String mathLabel = stars.classifications.get(0).subjectLabel;
    String frenchLabel = words.classifications.get(0).subjectLabel;
    assertFalse("The two games must differ in subject", mathLabel.equals(frenchLabel));

    catalogue.renderCatalogue(rig.content);
    assertTrue(rig.hasText(rig.activity.getString(R.string.all_games_chip)));
    assertTrue(rig.hasText(mathLabel));
    assertTrue(rig.hasText(frenchLabel));

    rig.tap(frenchLabel);
    assertEquals(
        words.classifications.get(0).subject, catalogue.filter().chosen(Facet.SUBJECT).id());
    rig.page();
    catalogue.renderCatalogue(rig.content);
    assertTrue(rig.hasText(AppScreens.P3_GAME));
    assertFalse(rig.hasText(AppScreens.P1_GAME));

    rig.tap(rig.activity.getString(R.string.all_games_chip));
    assertFalse(catalogue.filter().isSet(Facet.SUBJECT));
    rig.page();
    catalogue.renderCatalogue(rig.content);
    assertTrue(rig.hasText(AppScreens.P1_GAME));
    assertTrue(rig.hasText(AppScreens.P3_GAME));
  }

  @Test
  @Config(qualifiers = "w1100dp-h800dp-land-hdpi")
  @org.robolectric.annotation.GraphicsMode(org.robolectric.annotation.GraphicsMode.Mode.NATIVE)
  public void subjectChipsShowClayMedallionsOnTablet() throws Exception {
    ScreenRig rig = new ScreenRig();
    CatalogueScreens catalogue = screens(rig);
    GameDefinition stars = rig.game(AppScreens.P1_GAME);
    GameDefinition words = rig.game(AppScreens.P3_GAME);
    String mathId = stars.classifications.get(0).subject;
    String mathLabel = stars.classifications.get(0).subjectLabel;
    String frenchId = words.classifications.get(0).subject;
    String frenchLabel = words.classifications.get(0).subjectLabel;

    catalogue.renderCatalogue(rig.content);

    assertChipMedallion(
        rig.content,
        rig.activity.getString(R.string.all_games_chip),
        rig.pictures.get(Look.subjectMedallion(null)));
    assertChipMedallion(rig.content, mathLabel, rig.pictures.get(Look.subjectMedallion(mathId)));
    assertChipMedallion(
        rig.content, frenchLabel, rig.pictures.get(Look.subjectMedallion(frenchId)));
  }

  @Test
  @Config(qualifiers = "w360dp-h640dp-port-hdpi")
  public void subjectChipsOmitMedallionsOnPhone() throws Exception {
    ScreenRig rig = new ScreenRig();
    CatalogueScreens catalogue = screens(rig);
    catalogue.renderCatalogue(rig.content);

    Button allChip = findButton(rig.content, rig.activity.getString(R.string.all_games_chip));
    assertNotNull(allChip);
    org.junit.Assert.assertNull(
        "phone filter chips stay words-only", allChip.getCompoundDrawablesRelative()[0]);
  }

  private static void assertChipMedallion(ViewGroup root, String label, Bitmap expected) {
    assertNotNull(expected);
    Button chip = findButton(root, label);
    assertNotNull("Expected chip " + label, chip);
    Drawable start = chip.getCompoundDrawablesRelative()[0];
    assertTrue("Expected LayerDrawable medallion on " + label, start instanceof LayerDrawable);
    LayerDrawable badge = (LayerDrawable) start;
    assertTrue(badge.getDrawable(1) instanceof BitmapDrawable);
    assertTrue(
        "Medallion bitmap pixels mismatch on " + label,
        expected.sameAs(((BitmapDrawable) badge.getDrawable(1)).getBitmap()));
  }

  private static Button findButton(ViewGroup group, String label) {
    for (int i = 0; i < group.getChildCount(); i++) {
      View child = group.getChildAt(i);
      if (child instanceof Button button && label.contentEquals(button.getText())) return button;
      if (child instanceof ViewGroup nested) {
        Button found = findButton(nested, label);
        if (found != null) return found;
      }
    }
    return null;
  }

  @Test
  public void seriesFolderCardShowsProgressAndOpensSeriesScreen() throws Exception {
    ScreenRig rig = new ScreenRig();
    CatalogueScreens catalogue = screens(rig);
    assertEquals(LocalData.AddResult.ADDED, rig.host.localData.addChild("Léa"));
    rig.host.selectedChild = rig.host.localData.children().get(0);
    GameDefinition stars = rig.game(AppScreens.P1_GAME);
    GameDefinition words = rig.game(AppScreens.P3_GAME);
    rig.host.series =
        List.of(
            new GameSeries.Series(
                "duo", "Ma série", "Deux jeux sympas", stars.id, List.of(words.id, stars.id)));
    assertTrue(
        rig.host.localData.finishRound(
            rig.host.selectedChild, stars.id, stars.revision, stars.questions.size(), 6, 6));

    catalogue.renderCatalogue(rig.content);
    assertTrue(rig.hasText("Ma série"));
    assertTrue(
        rig.hasText(rig.activity.getResources().getQuantityString(R.plurals.series_done, 2, 1, 2)));
    assertFalse(rig.hasText(stars.title));
    assertFalse(rig.hasText(words.title));

    rig.tap("Ma série");
    assertEquals(Screen.SERIES, rig.host.screen);
    assertEquals("duo", catalogue.openSeriesId());

    rig.page();
    catalogue.renderSeries(rig.content);
    List<String> texts = rig.visibleTexts();
    assertTrue(texts.indexOf(words.title) >= 0);
    assertTrue(texts.indexOf(words.title) < texts.indexOf(stars.title));

    rig.tap(rig.activity.getString(R.string.back_to_games));
    assertEquals(Screen.CATALOGUE, rig.host.screen);
    assertEquals(null, catalogue.openSeriesId());
  }

  @Test
  public void myCarnetButtonIsAlwaysVisibleInCatalogueAndOpensCarnet() throws Exception {
    ScreenRig rig = new ScreenRig();
    CatalogueScreens catalogue = screens(rig);
    String carnetLabel = rig.activity.getString(R.string.my_carnet);

    // Preview mode (no selected child) hides « Mon carnet ».
    catalogue.renderCatalogue(rig.content);
    assertFalse("Preview mode without child must hide « Mon carnet »", rig.hasText(carnetLabel));

    // With a selected child, « Mon carnet » is visible on wide layout and opens Carnet.
    assertEquals(LocalData.AddResult.ADDED, rig.host.localData.addChild("Léa"));
    rig.host.selectedChild = rig.host.localData.children().get(0);
    rig.page();
    catalogue.renderCatalogue(rig.content);
    assertTrue("Expected « Mon carnet » button in catalogue header", rig.hasText(carnetLabel));
    rig.tap(carnetLabel);
    assertEquals(Screen.CARNET, rig.host.screen);

    // Also visible when active filters match zero games.
    rig.host.screen = Screen.CATALOGUE;
    catalogue.restoreFilter(CatalogueFilter.ALL.with(Facet.YEAR, new Option("P6", null, "P6")));
    rig.host.games = List.of(rig.game(AppScreens.P1_GAME));
    rig.page();
    catalogue.renderCatalogue(rig.content);
    assertTrue(
        "Expected « Mon carnet » even when filters match zero games", rig.hasText(carnetLabel));

    // And visible on narrow (phone) layout.
    RuntimeEnvironment.setQualifiers(Device.PHONE_100.qualifiers);
    ScreenRig narrowRig = new ScreenRig();
    narrowRig.host.selectedChild = narrowRig.host.localData.children().get(0);
    CatalogueScreens narrowCatalogue = screens(narrowRig);
    narrowCatalogue.renderCatalogue(narrowRig.content);
    assertTrue(
        "Expected « Mon carnet » button on narrow catalogue layout",
        narrowRig.hasText(narrowRig.activity.getString(R.string.my_carnet)));
  }

  @Test
  public void pageHeaderTintsChildBadgeWithSelectedAvatarsAccent() throws Exception {
    ScreenRig rig = new ScreenRig();
    Avatars.Avatar first = Avatars.ALL.get(0);
    Avatars.Avatar second = Avatars.ALL.get(1);
    LocalData.Child childOne = new LocalData.Child("c1", "Léa", first.id());
    LocalData.Child childTwo = new LocalData.Child("c2", "Noé", second.id());

    PageHeader headerOne =
        new PageHeader(
            rig.activity,
            rig.views,
            rig.pictures,
            rig.host.speakers,
            "Petits Pas",
            () -> {},
            () -> {});
    headerOne.addNameRow(rig.content);
    headerOne.addChild(rig.content, childOne);
    TextView badgeOne =
        findTextView(rig.content, rig.activity.getString(R.string.playing_for, childOne.name));
    assertNotNull("Expected child badge in PageHeader", badgeOne);
    assertEquals(Look.COLORS.ink(), badgeOne.getCurrentTextColor());
    GradientDrawable bgOne = (GradientDrawable) badgeOne.getBackground();
    assertEquals(first.accentTint(), bgOne.getColor().getDefaultColor());

    rig.page();
    PageHeader headerTwo =
        new PageHeader(
            rig.activity,
            rig.views,
            rig.pictures,
            rig.host.speakers,
            "Petits Pas",
            () -> {},
            () -> {});
    headerTwo.addNameRow(rig.content);
    headerTwo.addChild(rig.content, childTwo);
    TextView badgeTwo =
        findTextView(rig.content, rig.activity.getString(R.string.playing_for, childTwo.name));
    assertNotNull("Expected updated child badge in PageHeader", badgeTwo);
    GradientDrawable bgTwo = (GradientDrawable) badgeTwo.getBackground();
    assertEquals(second.accentTint(), bgTwo.getColor().getDefaultColor());
  }

  private static TextView findTextView(ViewGroup root, String text) {
    for (int i = 0; i < root.getChildCount(); i++) {
      View child = root.getChildAt(i);
      if (child instanceof TextView tv && text.equals(tv.getText().toString())) return tv;
      if (child instanceof ViewGroup nested) {
        TextView found = findTextView(nested, text);
        if (found != null) return found;
      }
    }
    return null;
  }
}
