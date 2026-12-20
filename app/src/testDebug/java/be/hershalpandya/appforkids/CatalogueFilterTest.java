package be.hershalpandya.appforkids;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertTrue;

import be.hershalpandya.appforkids.CatalogueFilter.Facet;
import be.hershalpandya.appforkids.CatalogueFilter.Option;
import be.hershalpandya.appforkids.CatalogueFilter.TopicKey;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import org.junit.Test;
import org.junit.runner.RunWith;
import org.robolectric.RobolectricTestRunner;
import org.robolectric.RuntimeEnvironment;
import org.robolectric.annotation.Config;

/** The catalogue filter, through its own interface: choices, matches, clip keys and state. */
@RunWith(RobolectricTestRunner.class)
@Config(sdk = 35)
public final class CatalogueFilterTest {
  private static final List<String> GRADES = List.of("P1", "P2", "P3");

  @Test
  public void choicesComeFromTheGradesAndTheGames() throws Exception {
    List<GameDefinition> games = games();
    assertEquals(List.of("P1", "P3"), ids(options(Facet.YEAR, games)));
    assertEquals("Mathématiques", labelOf(options(Facet.SUBJECT, games), "mathematics"));
    assertEquals("Compter", labelOf(options(Facet.TOPIC, games), "counting"));
  }

  @Test
  public void eachFacetNarrowsTheGamesAndAllLetsEveryGameThrough() throws Exception {
    List<GameDefinition> games = games();
    GameDefinition counting = games.get(0);
    GameDefinition synonyms = games.get(1);
    CatalogueFilter all = CatalogueFilter.ALL;
    assertFalse(all.active());
    assertTrue(all.accepts(counting) && all.accepts(synonyms));

    CatalogueFilter p1 = all.with(Facet.YEAR, Option.of("P1"));
    assertTrue(p1.active());
    assertTrue(p1.accepts(counting));
    assertFalse(p1.accepts(synonyms));

    CatalogueFilter mathematics = all.with(Facet.SUBJECT, Option.of("mathematics"));
    assertTrue(mathematics.accepts(counting));
    assertFalse(mathematics.accepts(synonyms));

    CatalogueFilter topic = all.with(Facet.TOPIC, countingTopic());
    assertTrue(topic.accepts(counting));
    assertFalse(topic.accepts(synonyms));
    assertFalse(topic.with(Facet.YEAR, Option.of("P3")).accepts(counting));
    assertTrue(topic.with(Facet.TOPIC, null).with(Facet.YEAR, Option.of("P3")).accepts(synonyms));
  }

  @Test
  public void clipKeysMatchTheRecordedClips() {
    assertEquals("year-p1", CatalogueFilter.clip(Facet.YEAR, Option.of("P1")));
    assertEquals("year-leerjaar-1", CatalogueFilter.clip(Facet.YEAR, Option.of("Leerjaar 1")));
    assertEquals("topic-mathematics-counting", CatalogueFilter.clip(Facet.TOPIC, countingTopic()));
    CatalogueFilter filter = CatalogueFilter.ALL.with(Facet.SUBJECT, Option.of("mathematics"));
    assertEquals("filter-year-all", filter.buttonClip(Facet.YEAR));
    assertEquals("filter-subject-mathematics", filter.buttonClip(Facet.SUBJECT));
  }

  @Test
  public void savedChoicesComeBackAfterTheActivityIsRecreated() {
    CatalogueFilter filter =
        CatalogueFilter.ALL.with(Facet.YEAR, Option.of("P1")).with(Facet.TOPIC, countingTopic());
    Map<String, String> state = filter.saved();
    assertEquals("mathematics", state.get("topicSubject"));
    CatalogueFilter restored = CatalogueFilter.restore(state::get);
    assertEquals("P1", restored.chosen(Facet.YEAR).id());
    assertEquals(new TopicKey("mathematics", "counting"), restored.chosen(Facet.TOPIC).topic());
    assertEquals("counting", state.get("topic"));
    Map<String, String> orphan = new HashMap<>(state);
    orphan.remove("topicSubject");
    assertFalse(CatalogueFilter.restore(orphan::get).isSet(Facet.TOPIC));
    assertFalse(CatalogueFilter.restore(new HashMap<String, String>()::get).active());
  }

  @Test
  public void optionsOnlyOfferChoicesThatLeaveAGame() throws Exception {
    List<GameDefinition> games = games();
    String otherSubject = games.get(1).classifications.get(0).subject;
    CatalogueFilter mathematics = CatalogueFilter.ALL.with(Facet.SUBJECT, Option.of("mathematics"));
    assertEquals(List.of("P1"), ids(mathematics.options(Facet.YEAR, games, GRADES)));
    assertEquals(List.of("counting"), ids(mathematics.options(Facet.TOPIC, games, GRADES)));

    CatalogueFilter p3 = CatalogueFilter.ALL.with(Facet.YEAR, Option.of("P3"));
    assertEquals(List.of(otherSubject), ids(p3.options(Facet.SUBJECT, games, GRADES)));
    assertFalse(ids(p3.options(Facet.TOPIC, games, GRADES)).contains("counting"));

    CatalogueFilter counting = CatalogueFilter.ALL.with(Facet.TOPIC, countingTopic());
    assertEquals(List.of("mathematics"), ids(counting.options(Facet.SUBJECT, games, GRADES)));
    assertEquals(List.of("P1"), ids(counting.options(Facet.YEAR, games, GRADES)));
  }

  @Test
  public void theChosenChoiceStaysEvenWhenItLeavesNoGame() throws Exception {
    List<GameDefinition> games = games();
    CatalogueFilter empty =
        CatalogueFilter.ALL
            .with(Facet.SUBJECT, Option.of("mathematics"))
            .with(Facet.YEAR, Option.of("P3"));
    assertEquals(List.of("P1", "P3"), ids(empty.options(Facet.YEAR, games, GRADES)).subList(0, 2));
    assertTrue(ids(empty.options(Facet.YEAR, games, GRADES)).contains("P3"));
    assertEquals("Mathématiques", empty.chosenLabel(Facet.SUBJECT, games, GRADES));
    assertEquals(null, CatalogueFilter.ALL.chosenLabel(Facet.TOPIC, games, GRADES));
  }

  @Test
  public void everyIdInTheCatalogueIsPlainAscii() throws Exception {
    for (GameDefinition game : games()) {
      assertTrue(game.year, game.year.matches("[A-Za-z0-9]+"));
      for (GameDefinition.Classification item : game.classifications) {
        assertTrue(item.subject, item.subject.matches("[a-z0-9-]+"));
        for (String topic : item.topics) assertTrue(topic, topic.matches("[a-z0-9-]+"));
      }
    }
  }

  private static TopicKey countingKey() {
    return new TopicKey("mathematics", "counting");
  }

  private static Option countingTopic() {
    return new Option("counting", countingKey(), "Compter");
  }

  private static List<Option> options(Facet facet, List<GameDefinition> games) {
    return CatalogueFilter.ALL.options(facet, games, GRADES);
  }

  private static List<String> ids(List<Option> options) {
    return options.stream().map(Option::id).toList();
  }

  private static String labelOf(List<Option> options, String id) {
    return options.stream().filter(o -> o.id().equals(id)).findFirst().get().label();
  }

  private static List<GameDefinition> games() throws Exception {
    return List.of(game("compter-les-etoiles"), game("les-mots-de-meme-sens"));
  }

  private static GameDefinition game(String id) throws Exception {
    Path source = Path.of("..", "tests", "fixtures", "starter-catalogue", id + ".json");
    try (InputStream input = Files.newInputStream(source)) {
      return GameDefinition.load(input, RuntimeEnvironment.getApplication());
    }
  }
}
