package be.hershalpandya.appforkids;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertNotNull;
import static org.junit.Assert.assertTrue;

import be.hershalpandya.appforkids.CatalogueFilter.Facet;
import be.hershalpandya.appforkids.CatalogueFilter.Option;
import java.util.ArrayList;
import java.util.List;
import org.junit.Rule;
import org.junit.Test;
import org.junit.runner.RunWith;
import org.robolectric.RobolectricTestRunner;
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
    ProfileScreens profile = new ProfileScreens(rig.activity, rig.host, rig.views, rig.dialogs);
    GameScreens game = new GameScreens(rig.activity, rig.host, rig.views, rig.pictures);
    return new CatalogueScreens(rig.activity, rig.host, rig.views, profile, game);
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
}
