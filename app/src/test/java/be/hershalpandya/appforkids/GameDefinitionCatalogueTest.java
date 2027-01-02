package be.hershalpandya.appforkids;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertThrows;

import android.content.Context;
import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;
import org.junit.Before;
import org.junit.Rule;
import org.junit.Test;
import org.junit.rules.TemporaryFolder;
import org.junit.runner.RunWith;
import org.robolectric.RobolectricTestRunner;
import org.robolectric.RuntimeEnvironment;
import org.robolectric.annotation.Config;

/** Catalogue loading resilience and per-version vocabulary caching. */
@RunWith(RobolectricTestRunner.class)
@Config(sdk = 35)
public final class GameDefinitionCatalogueTest {
  @Rule public final TemporaryFolder temp = new TemporaryFolder();

  private Context context;
  private Path root;
  private Map<String, Integer> openCounts;

  @Before
  public void setUp() throws Exception {
    context = RuntimeEnvironment.getApplication();
    root = temp.getRoot().toPath();
    Files.createDirectories(root.resolve("games"));
    openCounts = new HashMap<>();
    writeVocabulary(1);
    writeVocabulary(2);
  }

  @Test
  public void skipsCorruptAndMissingGamesWhileLoadingValidOnes() throws Exception {
    writeGame("valid-1.json", "valid-1", 1);
    writeRaw("games/corrupt-syntax.json", "{not valid json");
    writeRaw(
        "games/invalid-schema.json",
        validGameJson("invalid-schema", 1).put("questions", new JSONArray()).toString());
    writeGame("valid-2.json", "valid-2", 2);
    writeCatalogue(
        "valid-1.json",
        "corrupt-syntax.json",
        "invalid-schema.json",
        "missing.json",
        "valid-2.json");

    List<GameDefinition> games =
        GameDefinition.loadCatalogue(countingOpener(), context.getResources());

    assertEquals(2, games.size());
    assertEquals("valid-1", games.get(0).id);
    assertEquals("valid-2", games.get(1).id);
  }

  @Test
  public void cachesVocabularyByVersionAcrossCatalogue() throws Exception {
    writeGame("v1-a.json", "v1-a", 1);
    writeGame("v1-b.json", "v1-b", 1);
    writeGame("v1-c.json", "v1-c", 1);
    writeGame("v2-a.json", "v2-a", 2);
    writeGame("v2-b.json", "v2-b", 2);
    writeCatalogue("v1-a.json", "v1-b.json", "v1-c.json", "v2-a.json", "v2-b.json");

    List<GameDefinition> games =
        GameDefinition.loadCatalogue(countingOpener(), context.getResources());

    assertEquals(5, games.size());
    assertEquals(Integer.valueOf(1), openCounts.get("classification-v1.json"));
    assertEquals(Integer.valueOf(1), openCounts.get("classification-v2.json"));
  }

  @Test
  public void throwsWhenEveryCatalogueEntryFails() throws Exception {
    writeRaw("games/corrupt.json", "{");
    writeCatalogue("corrupt.json", "missing.json");

    assertThrows(
        JSONException.class,
        () -> GameDefinition.loadCatalogue(countingOpener(), context.getResources()));
  }

  @Test
  public void throwsWhenCatalogueIndexIsCorrupt() throws Exception {
    writeRaw("games/catalogue.json", "{not valid json");

    assertThrows(
        JSONException.class,
        () -> GameDefinition.loadCatalogue(countingOpener(), context.getResources()));
  }

  @Test
  public void singleGameLoadRemainsStrict() {
    ByteArrayInputStream invalid =
        new ByteArrayInputStream("{not valid json".getBytes(StandardCharsets.UTF_8));
    assertThrows(JSONException.class, () -> GameDefinition.load(invalid, context));
  }

  @Test
  public void rejectsGameOfAnotherApp() throws Exception {
    JSONObject game = validGameJson("other-app", 1).put("app", AppProfile.ID + "-other");
    assertRejected(game);
    load(validGameJson("own-app", 1).put("app", AppProfile.ID));
  }

  @Test
  public void rejectsUnapprovedVocabularyVersion() throws Exception {
    int unapproved =
        AppProfile.VOCABULARY_VERSIONS.get(AppProfile.VOCABULARY_VERSIONS.size() - 1) + 1;
    writeVocabulary(unapproved);
    assertRejected(validGameJson("unapproved", unapproved));
    assertRejected(validGameJson("zero", 0));
  }

  @Test
  public void rejectsShuffledQuestionOrderOnMatchingAndSorting() throws Exception {
    load(validGameJson("shuffled-choice", 1).put("questionOrder", "shuffled"));
    JSONObject matching =
        validGameJson("shuffled-matching", 1)
            .put("type", "matching")
            .put("questions", new JSONArray())
            .put(
                "pairs",
                new JSONArray()
                    .put(new JSONObject().put("left", "a").put("right", "b"))
                    .put(new JSONObject().put("left", "c").put("right", "d")))
            .put("questionOrder", "shuffled");
    assertRejected(matching);
    JSONObject sorting =
        validGameJson("shuffled-sorting", 1)
            .put("type", "sorting")
            .put("questions", new JSONArray())
            .put("questionOrder", "shuffled");
    assertRejected(sorting);
  }

  @Test
  public void ignoresTheAudioBasedMark() throws Exception {
    String fourthGrade = AppProfile.GRADES.get(3);
    GameDefinition plain = load(validGameJson("heard", 1).put("year", fourthGrade));
    GameDefinition marked =
        load(validGameJson("heard", 1).put("year", fourthGrade).put("audioBased", true));

    assertEquals(plain.type, marked.type);
    assertEquals(plain.year, marked.year);
    assertEquals(plain.instructions, marked.instructions);
    assertEquals(plain.completionMessage, marked.completionMessage);
    GameRound plainRound = new GameRound(plain);
    GameRound markedRound = new GameRound(marked);
    assertEquals(plainRound.questionCount(), markedRound.questionCount());
    assertEquals(plainRound.question().prompt, markedRound.question().prompt);
    assertEquals(plainRound.question().choices, markedRound.question().choices);
    assertEquals(plainRound.question().answer, markedRound.question().answer);
  }

  private void assertRejected(JSONObject game) {
    assertThrows(JSONException.class, () -> load(game));
  }

  private GameDefinition load(JSONObject game) throws Exception {
    ByteArrayInputStream input =
        new ByteArrayInputStream(game.toString().getBytes(StandardCharsets.UTF_8));
    return GameDefinition.load(input, countingOpener(), context.getResources(), null);
  }

  private GameDefinition.AssetOpener countingOpener() {
    return path -> {
      openCounts.merge(path, 1, Integer::sum);
      return Files.newInputStream(root.resolve(path));
    };
  }

  private void writeCatalogue(String... files) throws Exception {
    JSONArray games = new JSONArray();
    for (String file : files) games.put(file);
    writeRaw("games/catalogue.json", new JSONObject().put("games", games).toString());
  }

  private void writeGame(String fileName, String id, int vocabularyVersion) throws Exception {
    writeRaw("games/" + fileName, validGameJson(id, vocabularyVersion).toString());
  }

  private JSONObject validGameJson(String id, int vocabularyVersion) throws Exception {
    JSONObject question =
        new JSONObject()
            .put("prompt", "1 + 1 = ?")
            .put("visualRows", new JSONArray())
            .put("choices", new JSONArray().put("1").put("2"))
            .put("answer", "2")
            .put("correctFeedback", "Yes")
            .put("retryFeedback", "Try again");
    JSONObject classification =
        new JSONObject()
            .put("subject", "mathematics")
            .put("topics", new JSONArray().put("counting"));
    return new JSONObject()
        .put("schemaVersion", 2)
        .put("app", AppProfile.ID)
        .put("id", id)
        .put("revision", 1)
        .put("year", AppProfile.GRADES.get(0))
        .put("type", "tap-to-choose")
        .put("title", "Title " + id)
        .put("objective", "Objective")
        .put("instructions", "Instructions")
        .put("workedExample", "Example")
        .put("questions", new JSONArray().put(question))
        .put("vocabularyVersion", vocabularyVersion)
        .put("classification", new JSONArray().put(classification));
  }

  private void writeVocabulary(int version) throws Exception {
    JSONObject topics = new JSONObject().put("counting", "Counting");
    JSONObject math = new JSONObject().put("label", "Mathematics").put("topics", topics);
    JSONObject subjects = new JSONObject().put("mathematics", math);
    JSONObject vocabulary = new JSONObject().put("version", version).put("subjects", subjects);
    writeRaw("classification-v" + version + ".json", vocabulary.toString());
  }

  private void writeRaw(String relativePath, String contents) throws IOException {
    Files.write(root.resolve(relativePath), contents.getBytes(StandardCharsets.UTF_8));
  }
}
