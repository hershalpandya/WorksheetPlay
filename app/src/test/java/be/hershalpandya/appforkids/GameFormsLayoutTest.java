package be.hershalpandya.appforkids;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertTrue;
import static org.junit.Assert.fail;

import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Set;
import org.json.JSONArray;
import org.json.JSONObject;
import org.junit.Rule;
import org.junit.Test;
import org.junit.runner.RunWith;
import org.robolectric.RobolectricTestRunner;
import org.robolectric.annotation.Config;
import org.robolectric.annotation.GraphicsMode;

/**
 * Every form of every question of every bundled game, at the family tablet's size and with its
 * system bars, on Android 12 (the tablet's version), without the emulator.
 *
 * <p>The emulator draws one form of each question at random, so hints cut off the screen were found
 * only after recordings were made. This plays each form through the real screens and fails, listing
 * every fault at once, with the game, question number, form letter (a is the question itself),
 * state and fault: {@code heure-4-et-demie 3 b wrong: hint « … » is not fully visible …}.
 *
 * <p>To check private drafts before they are recorded, pass their definition files: {@code
 * ./gradlew :app:testPetitsPasDebugUnitTest --tests '*GameFormsLayoutTest'
 * -PappforkidsLayoutGames=/abs/a.json,/abs/b.json}. Those files are checked instead of the
 * catalogue, and {@code known-layout-faults.txt} does not apply to them. Every text gets a clip key
 * and a 🔊 (see {@link GameFormsLayout#withClips} and {@link ShadowSpeakersAlwaysReady}), as it
 * will after recording. A report of every form checked, with the choices that wrap, is written to
 * {@code build/reports/game-forms/}.
 */
@RunWith(RobolectricTestRunner.class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(sdk = 31, shadows = ShadowSpeakersAlwaysReady.class)
public final class GameFormsLayoutTest {
  private static final String DRAFTS = "appforkids.layoutGames";
  private static final String ONLY = "appforkids.layoutOnly";
  private static final Path KNOWN = Path.of("src", "test", "resources", "known-layout-faults.txt");

  @Rule public final TestHooks hooks = new TestHooks();

  private AppScreens launch() {
    AppScreens app = new AppScreens(Device.TABLET_100);
    app.launch();
    return app;
  }

  @Test
  public void everyFormOfEveryQuestionFitsTheTablet() throws IOException {
    long started = System.nanoTime();
    MainActivity activity = launch().activity();
    String property = System.getProperty(DRAFTS, "").trim();
    boolean drafts = !property.isEmpty();
    GameFormsLayout.Loaded loaded =
        drafts
            ? GameFormsLayout.loadFiles(activity, List.of(property.split("\\s*,\\s*")))
            : GameFormsLayout.loadCatalogue(activity);
    // The activity plays the games it holds; the games to check take the place of its catalogue.
    activity.games().clear();
    activity.games().addAll(loaded.games());
    GameFormsLayout layout = new GameFormsLayout(activity);
    Set<String> only =
        new LinkedHashSet<>(List.of(System.getProperty(ONLY, "").split("\\s*,\\s*")));
    only.remove("");
    Set<String> played = new LinkedHashSet<>();
    for (GameDefinition game : loaded.games()) {
      if (!only.isEmpty() && !only.contains(game.id)) continue;
      layout.check(game);
      played.add(game.id);
    }
    // A mistyped ID or an empty catalogue must not pass by checking nothing.
    if (!played.containsAll(only)) fail("Asked for " + only + ", but only found " + played);
    if (played.isEmpty() && loaded.failures().isEmpty()) fail("No game was checked");

    List<GameFormsLayout.Fault> faults = new ArrayList<>(loaded.failures());
    faults.addAll(layout.faults());
    Set<String> known = drafts ? Set.of() : knownFaults();
    Set<String> failing = new LinkedHashSet<>();
    List<String> unexpected = new ArrayList<>();
    for (GameFormsLayout.Fault fault : faults) {
      failing.add(fault.key());
      if (!known.contains(fault.key())) unexpected.add(fault.toString());
    }
    List<String> fixed = new ArrayList<>();
    // A known fault of a game that was not played here, such as one that only the full catalogue
    // bundles, cannot be told from a fixed one.
    for (String key : known) {
      if (played.contains(key.split(" ")[0]) && !failing.contains(key)) fixed.add(key);
    }

    String title =
        (drafts ? "Drafts " + property : "Bundled catalogue of " + AppProfile.ID)
            + " at the family tablet size";
    String seconds = ((System.nanoTime() - started) / 1_000_000_000) + " s";
    Path report = reportFile(drafts ? "drafts.txt" : "catalogue-" + AppProfile.ID + ".txt");
    StringBuilder text = new StringBuilder(layout.report(title));
    text.append("\nKnown faults still failing: ").append(failing.size() - unexpected.size());
    text.append("\nRun took ").append(seconds).append('\n');
    for (GameFormsLayout.Fault fault : loaded.failures()) text.append(fault).append('\n');
    Files.createDirectories(report.getParent());
    Files.write(report, text.toString().getBytes(StandardCharsets.UTF_8));
    System.out.println(
        "Game forms: "
            + layout.gamesChecked()
            + " games, "
            + layout.formsChecked()
            + " forms, "
            + layout.statesChecked()
            + " states, "
            + faults.size()
            + " faults ("
            + (faults.size() - unexpected.size())
            + " known) in "
            + seconds
            + ". Report: "
            + report.toAbsolutePath());
    for (String note : layout.notes()) System.out.println("Note: " + note);

    if (!unexpected.isEmpty() || !fixed.isEmpty()) {
      StringBuilder message = new StringBuilder();
      if (!unexpected.isEmpty()) {
        message
            .append(unexpected.size())
            .append(" layout faults (game, question, form, state: fault):\n  ")
            .append(String.join("\n  ", unexpected))
            .append('\n');
      }
      if (!fixed.isEmpty()) {
        message
            .append("These known faults no longer fail; remove them from ")
            .append(KNOWN)
            .append(":\n  ")
            .append(String.join("\n  ", fixed))
            .append('\n');
      }
      message.append("Report: ").append(report.toAbsolutePath());
      fail(message.toString());
    }
  }

  @Test
  public void tooLongChoicesAndAHintAreReportedByName() throws Exception {
    MainActivity activity = launch().activity();
    JSONObject game = starGame(activity);
    JSONObject question = game.getJSONArray("questions").getJSONObject(0);
    String longWords = "une réponse bien trop longue pour tenir sur la tablette de l’enfant ";
    JSONArray choices = new JSONArray();
    for (String start : new String[] {"Alpha", "Bravo", "Charlie"}) {
      choices.put(start + " : " + longWords.repeat(4));
    }
    question.put("choices", choices);
    question.put("answer", choices.getString(1));
    question.put("retryFeedback", "Un indice interminable. ".repeat(80));

    List<GameFormsLayout.Fault> faults = faultsOf(activity, game);

    List<String> lines = new ArrayList<>();
    for (GameFormsLayout.Fault fault : faults) lines.add(fault.toString());
    String all = String.join("\n", lines);
    assertTrue(
        all, containsLine(lines, "synthetic-long 1 a wrong: hint « Un indice interminable."));
    assertTrue(all, containsLine(lines, "synthetic-long 1 a question: choice « Alpha"));
    assertTrue(all, all.contains("is not fully visible above the navigation bar"));
  }

  @Test
  public void aShortGamePasses() throws Exception {
    MainActivity activity = launch().activity();
    JSONObject game = starGame(activity);
    game.put("id", "synthetic-short");

    GameFormsLayout layout = checked(activity, game);
    List<GameFormsLayout.Fault> faults = layout.faults();

    assertEquals(faults.toString(), 0, faults.size());
    // The checks above looked at a screen with its 🔊, not at one without.
    assertTrue(layout.speakersSeen() > 0);
    assertEquals(0, layout.textsWithoutSpeaker());
  }

  @Test
  public void aBrokenTimeAndASplitUnitAreReportedButNotAColonInASum() {
    // « Il est 7 h 30 du soir », broken between « h » and « 30 ».
    String time = "Il est 7 h 30 du soir";
    List<String> broken =
        GameFormsLayout.lineBreakFaults(time, new int[] {11, time.length()}, false);
    assertEquals(broken.toString(), 1, broken.size());
    assertTrue(broken.get(0), broken.get(0).contains("inside the time « 7 h 30 »"));
    // « 7:30 » broken after its colon.
    String colon = "Rendez-vous à 7:30 demain";
    List<String> colonBroken =
        GameFormsLayout.lineBreakFaults(colon, new int[] {16, colon.length()}, false);
    assertEquals(colonBroken.toString(), 1, colonBroken.size());
    // « 30 » apart from « minutes » at an ordinary space, in a choice.
    String unit = "30 minutes";
    List<String> split = GameFormsLayout.lineBreakFaults(unit, new int[] {3, unit.length()}, true);
    assertEquals(split.toString(), 1, split.size());
    assertTrue(split.get(0), split.get(0).contains("number from its unit"));
    assertEquals(
        0, GameFormsLayout.lineBreakFaults(unit, new int[] {3, unit.length()}, false).size());
    // « 5 : 10 » in a sum is not a time, and a no-break space never breaks.
    String sum = "Oui, le double de 5, c’est 2 fois 5 : 10.";
    int colonAt = sum.indexOf(":") + 2;
    assertEquals(
        0, GameFormsLayout.lineBreakFaults(sum, new int[] {colonAt, sum.length()}, true).size());
    String tight = "30\u00A0minutes";
    assertEquals(
        0, GameFormsLayout.lineBreakFaults(tight, new int[] {tight.length()}, true).size());
  }

  @Test
  public void silentWordsSideBySideKeepTheirLettersTogether() throws Exception {
    MainActivity activity = launch().activity();
    JSONObject game = starGame(activity);
    game.put("id", "synthetic-silent");
    JSONObject question = game.getJSONArray("questions").getJSONObject(0);
    question.put("choices", new JSONArray().put("dans").put("mais").put("sous"));
    question.put("answer", "mais");
    question.put(
        "presentation",
        new JSONObject()
            .put("prompt", new JSONObject().put("clip", "game-synthetic-silent-q1-prompt")));

    GameFormsLayout layout = checked(activity, game);

    assertEquals(layout.faults().toString(), 0, layout.faults().size());
    // The words were checked without their 🔊, as a child sees them.
    assertTrue(layout.textsWithoutSpeaker() > 0);
  }

  @Test
  public void aPictureThatIsNotBundledIsAFaultNamingItsPath() throws Exception {
    MainActivity activity = launch().activity();
    JSONObject game = starGame(activity);
    game.put("id", "synthetic-picture");
    game.getJSONArray("questions")
        .getJSONObject(0)
        .put(
            "picture",
            new JSONObject().put("art", "diagrams/not-drawn-yet").put("description", "à venir"));

    List<GameFormsLayout.Fault> faults = faultsOf(activity, game);

    List<String> lines = new ArrayList<>();
    for (GameFormsLayout.Fault fault : faults) lines.add(fault.toString());
    assertTrue(
        lines.toString(),
        containsLine(
            lines, "synthetic-picture 0 a load: picture art/diagrams/not-drawn-yet.webp is not"));
  }

  private static boolean containsLine(List<String> lines, String start) {
    for (String line : lines) if (line.startsWith(start)) return true;
    return false;
  }

  private static List<GameFormsLayout.Fault> faultsOf(MainActivity activity, JSONObject json)
      throws Exception {
    return checked(activity, json).faults();
  }

  private static GameFormsLayout checked(MainActivity activity, JSONObject json) throws Exception {
    GameDefinition game =
        GameFormsLayout.load(
            activity, new ByteArrayInputStream(json.toString().getBytes(StandardCharsets.UTF_8)));
    activity.games().clear();
    activity.games().add(game);
    GameFormsLayout layout = new GameFormsLayout(activity);
    layout.check(game);
    return layout;
  }

  /** The first bundled game of the second schema, which names its own subject and vocabulary. */
  private static JSONObject firstBundledGame(MainActivity activity) throws Exception {
    try (InputStream catalogue = activity.getAssets().open("games/catalogue.json")) {
      JSONArray names = GameDefinition.readJson(catalogue).getJSONArray("games");
      for (int i = 0; i < names.length(); i++) {
        try (InputStream file = activity.getAssets().open("games/" + names.getString(i))) {
          JSONObject game = GameDefinition.readJson(file);
          if (game.optInt("schemaVersion") == 2) return game;
        }
      }
    }
    // The starter fixtures are of the first schema: use Petits Pas's own counting topic.
    return new JSONObject()
        .put("vocabularyVersion", 1)
        .put(
            "classification",
            new JSONArray()
                .put(
                    new JSONObject()
                        .put("subject", "mathematics")
                        .put("topics", new JSONArray().put("counting"))));
  }

  /** A one-question counting game with a story, short enough to fit with room to spare. */
  private static JSONObject starGame(MainActivity activity) throws Exception {
    JSONObject game = new JSONObject();
    game.put("schemaVersion", 2);
    game.put("app", AppProfile.ID);
    game.put("id", "synthetic-long");
    game.put("revision", 1);
    game.put("year", AppProfile.GRADES.get(0));
    game.put("type", "tap-to-choose");
    game.put("title", "Les étoiles");
    game.put("objective", "Compter.");
    game.put("instructions", "Compte les étoiles. Touche le bon nombre.");
    game.put("workedExample", "Exemple : 3");
    game.put("completionMessage", "Bravo !");
    // The subject and topics, and the vocabulary that names them, are the app's own.
    JSONObject bundled = firstBundledGame(activity);
    game.put("vocabularyVersion", bundled.getInt("vocabularyVersion"));
    game.put("classification", bundled.getJSONArray("classification"));
    game.put(
        "story",
        new JSONObject().put("intro", "Comptons les étoiles.").put("ending", "Nous avons compté."));
    JSONObject question = new JSONObject();
    question.put("prompt", "Combien d’étoiles ?");
    question.put("visualRows", new JSONArray().put("★ ★ ★ ★"));
    question.put("choices", new JSONArray().put("3").put("4").put("5"));
    question.put("answer", "4");
    question.put("correctFeedback", "Bravo, il y a 4 étoiles !");
    question.put("retryFeedback", "Compte chaque étoile une fois, puis réessaie.");
    game.put("questions", new JSONArray().put(question));
    return game;
  }

  private static Set<String> knownFaults() throws IOException {
    Set<String> known = new LinkedHashSet<>();
    for (String line : Files.readAllLines(KNOWN, StandardCharsets.UTF_8)) {
      String entry = line.trim();
      if (entry.isEmpty() || entry.startsWith("#")) continue;
      String[] words = entry.split("\\s+");
      if (words.length < 4) throw new IOException("Not « game question form state »: " + line);
      known.add(String.join(" ", words[0], words[1], words[2], words[3]));
    }
    return known;
  }

  private static Path reportFile(String name) {
    return Path.of(System.getProperty("appforkids.reportDir", "build/reports/game-forms"), name);
  }
}
