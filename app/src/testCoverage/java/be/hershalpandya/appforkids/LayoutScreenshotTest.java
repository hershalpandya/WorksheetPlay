package be.hershalpandya.appforkids;

import static be.hershalpandya.appforkids.AppScreens.P1_GAME;
import static be.hershalpandya.appforkids.AppScreens.P3_GAME;
import static be.hershalpandya.appforkids.AppScreens.P3_TILES;
import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;

import java.util.Arrays;
import java.util.List;
import java.util.Map;
import org.junit.After;
import org.junit.Before;
import org.junit.Rule;
import org.junit.Test;
import org.junit.runner.RunWith;
import org.robolectric.ParameterizedRobolectricTestRunner;
import org.robolectric.ParameterizedRobolectricTestRunner.Parameters;
import org.robolectric.RuntimeEnvironment;
import org.robolectric.annotation.Config;
import org.robolectric.annotation.GraphicsMode;

/**
 * Every child and parent screen of the release app, at the family tablet's size with 100%, 130% and
 * 200% text, and on a phone. Profiles use synthetic names.
 */
@RunWith(ParameterizedRobolectricTestRunner.class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(sdk = 35)
public final class LayoutScreenshotTest {
  @Rule public final TestHooks hooks = new TestHooks();

  @Parameters(name = "{0}")
  public static List<Object[]> devices() {
    return Arrays.stream(Device.values())
        .filter(device -> device != Device.TABLET_MAX_ZOOM)
        .map(device -> new Object[] {device})
        .toList();
  }

  private final AppScreens app;

  public LayoutScreenshotTest(Device device) {
    app = new AppScreens(device);
  }

  @Before
  public void open() {
    app.launch();
  }

  @Test
  public void chooserWithOneProfile() {
    app.addChild("Zoe").capture("chooser-one-profile");
  }

  @Test
  public void chooserWithSeveralProfiles() {
    app.addChild("Zoe").addChild("Noah").addChild("Lina").capture("chooser-several-profiles");
  }

  @Test
  public void parentCheck() {
    app.tap("Ajouter un enfant").capture("parent-check");
  }

  @Test
  public void parentCheckWrongAnswer() {
    // No question's answer is under 10, so « 1 » is always wrong.
    app.tap("Ajouter un enfant").type("1").confirmDialog().capture("parent-check-retry");
  }

  @Test
  public void deleteConfirmation() {
    app.addChild("Zoe")
        .tap("Espace parents")
        .passParentCheck()
        .tapStartingWith("Supprimer")
        .capture("delete-confirmation");
  }

  @Test
  public void resetConfirmation() {
    app.addChild("Zoe")
        .tap("Espace parents")
        .passParentCheck()
        .tapStartingWith("Réinitialiser")
        .capture("reset-confirmation");
  }

  @Test
  public void nameEntry() {
    app.tap("Ajouter un enfant").passParentCheck().capture("name-entry");
  }

  @Test
  public void parentsArea() {
    app.addChild("Zoe")
        .addChild("Noah")
        .tap("Espace parents")
        .passParentCheck()
        .textOnFirstScreen("Enfants et résultats")
        .fullyVisible("Zoe")
        .capture("parents-area");
  }

  @Test
  public void catalogueTop() {
    openCatalogue().fullyVisible(P1_GAME).capture("catalogue-top");
  }

  @Test
  public void catalogueEnd() {
    openCatalogue().scrollToEnd().capture("catalogue-end");
  }

  @Test
  public void catalogueFilters() {
    openCatalogue().tapStartingWith("Filtres").capture("catalogue-filters");
  }

  @Test
  public void yearChoices() {
    openCatalogue()
        .tapStartingWith("Filtres")
        .tapStartingWith("Année")
        .capture("catalogue-year-choices");
  }

  @Test
  public void subjectChoices() {
    openCatalogue()
        .tapStartingWith("Filtres")
        .tapStartingWith("Matière")
        .capture("catalogue-subject-choices");
  }

  @Test
  public void topicChoices() {
    openCatalogue()
        .tapStartingWith("Filtres")
        .tapStartingWith("Sujet")
        .capture("catalogue-topic-choices");
  }

  @Test
  public void catalogueWithYearFilter() {
    openCatalogue()
        .tapStartingWith("Filtres")
        .tapStartingWith("Année")
        .tap("P1")
        .capture("catalogue-filter-year");
  }

  @Test
  public void onlyGradesWithGamesAreOffered() {
    AppScreens catalogue = openCatalogue().tapStartingWith("Filtres").tapStartingWith("Année");
    for (String grade : AppProfile.GRADES) {
      boolean hasGames = grade.equals("P1") || grade.equals("P3");
      assertEquals(grade, hasGames, catalogue.hasText(grade));
    }
    for (String grade : List.of("P1", "P3")) {
      catalogue.tap(grade);
      assertFalse(grade, catalogue.hasText("Aucun jeu pour ce choix."));
      catalogue.tapStartingWith("Filtres").tapStartingWith("Année");
    }
  }

  @Test
  public void catalogueWithSubjectFilter() {
    openCatalogue()
        .tapStartingWith("Filtres")
        .tapStartingWith("Matière")
        .tap("Français")
        .fullyVisible(P3_GAME)
        .capture("catalogue-filter-subject");
  }

  @Test
  public void catalogueWithTopicFilter() {
    openCatalogue()
        .tapStartingWith("Filtres")
        .tapStartingWith("Sujet")
        .tap("Compter")
        .fullyVisible(P1_GAME)
        .capture("catalogue-filter-topic");
  }

  @Test
  public void catalogueWithNoMatchingGame() throws Exception {
    // The filter screens never lead to an empty catalogue, so the filter is restored as an
    // activity restored after the catalogue changed would hold it.
    AppScreens catalogue = openCatalogue().restoreFilter(Map.of("year", "P1", "subject", "french"));
    catalogue.fullyVisible("Effacer les filtres").capture("catalogue-empty");
    catalogue.tap("Effacer les filtres").fullyVisible(P1_GAME);
  }

  @Test
  public void instructions() {
    openCatalogue().tap(P1_GAME).onFirstScreen("Jouer").capture("p1-instructions");
  }

  @Test
  public void p3Instructions() {
    openCatalogue().tap(P3_GAME).onFirstScreen("Jouer").capture("p3-instructions");
  }

  @Test
  public void p1Round() {
    openCatalogue().tap(P1_GAME).tap("Jouer").onFirstScreen("3", "4", "5").capture("p1-round");
  }

  @Test
  public void p1RightAnswer() {
    openCatalogue()
        .tap(P1_GAME)
        .tap("Jouer")
        .tap("4")
        .onFirstScreen("Suivant")
        .capture("p1-right-answer");
  }

  @Test
  public void p1TwoRowsWrongAnswer() {
    openCatalogue()
        .tap(P1_GAME)
        .tap("Jouer")
        .tap("4")
        .tap("Suivant")
        .tap("5")
        .onFirstScreen("5", "7", "6")
        .capture("p1-wrong-answer");
  }

  @Test
  public void p3Round() {
    openCatalogue().tap(P3_GAME).tap("Jouer").onFirstScreen(P3_TILES).capture("p3-round");
  }

  @Test
  public void p3SelectedTile() {
    openCatalogue()
        .tap(P3_GAME)
        .tap("Jouer")
        .tap("content")
        .onFirstScreen(P3_TILES)
        .capture("p3-selected-tile");
  }

  @Test
  public void results() {
    openCatalogue()
        .tap(P3_GAME)
        .tap("Jouer")
        .tap("content")
        .tap("heureux")
        .tap("commencer")
        .tap("débuter")
        .tap("joli")
        .tap("beau")
        .onFirstScreen("Terminer")
        .tap("Terminer")
        .onFirstScreen("Rejouer")
        .capture("results");
  }

  @Test
  public void soundComing() {
    withDownloads(new GameAudio.Status(GameAudio.State.DOWNLOADING, 40)).capture("sound-coming");
  }

  @Test
  public void soundMissing() {
    withDownloads(GameAudio.Status.of(GameAudio.State.OFFLINE)).capture("sound-missing");
  }

  @Test
  public void soundOnMobileData() {
    withDownloads(GameAudio.Status.of(GameAudio.State.NEEDS_CONFIRMATION))
        .capture("sound-mobile-data");
  }

  @Test
  public void catalogueWithDownloads() {
    withDownloads(GameAudio.Status.of(GameAudio.State.OFFLINE))
        .tap("Retour au catalogue")
        .capture("catalogue-downloads");
  }

  @Test
  public void parentsAreaWithDownloads() {
    withDownloads(GameAudio.Status.of(GameAudio.State.OFFLINE))
        .tap("Retour au catalogue")
        .tap("Changer d’enfant")
        .tap("Espace parents")
        .passParentCheck()
        .tap("Supprimer les sons téléchargés")
        .capture("sounds-deletion");
  }

  /** The Google Play version, waiting for the sound of the first game. */
  private AppScreens withDownloads(GameAudio.Status status) {
    FakeGameAudio audio = new FakeGameAudio(RuntimeEnvironment.getApplication());
    audio.downloadedGames = 3;
    audio.downloadedBytes = 4_200_000;
    audio.set("compter-les-etoiles", status);
    // Opening the game asks again, with the same outcome.
    audio.answer = status.state();
    MainActivity.audioFactory = context -> audio;
    app.relaunch();
    return openCatalogue().tap(P1_GAME);
  }

  @After
  public void resetTestHooks() {
    MainActivity.audioFactory = AudioSource::open;
  }

  private AppScreens openCatalogue() {
    return app.addChild("Zoe").tap("Zoe");
  }
}
