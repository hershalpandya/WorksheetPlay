package be.hershalpandya.appforkids;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertNotNull;
import static org.junit.Assert.assertTrue;

import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.List;
import org.junit.Test;
import org.junit.runner.RunWith;
import org.robolectric.RobolectricTestRunner;
import org.robolectric.RuntimeEnvironment;
import org.robolectric.annotation.Config;

/** Loading, grouping, and year-range formatting for {@link GameSeries}. */
@RunWith(RobolectricTestRunner.class)
@Config(sdk = 35)
public final class GameSeriesTest {

  @Test
  public void missingSeriesFileReturnsEmptyList() {
    List<GameSeries.Series> loaded =
        GameSeries.load(
            path -> {
              throw new IOException("not found");
            });
    assertTrue(loaded.isEmpty());
  }

  @Test
  public void loadsSeriesAndSkipsDuplicateGames() {
    String json =
        """
        {
          "series": [
            {
              "id": "s1",
              "title": "Série 1",
              "description": "Desc",
              "picture": "g1",
              "games": ["g1", "g2", "g1"]
            }
          ]
        }
        """;
    List<GameSeries.Series> loaded =
        GameSeries.load(path -> new ByteArrayInputStream(json.getBytes(StandardCharsets.UTF_8)));
    assertEquals(1, loaded.size());
    assertEquals("s1", loaded.get(0).id());
    assertEquals(List.of("g1", "g2"), loaded.get(0).gameIds());
  }

  @Test
  public void groupsSeriesWithTwoOrMoreMatchesAndFlattensSingletons() throws Exception {
    List<GameDefinition> catalogue =
        GameDefinition.loadCatalogue(RuntimeEnvironment.getApplication());
    GameDefinition first = catalogue.get(0);
    GameDefinition second = catalogue.get(1);
    GameSeries.Series series =
        new GameSeries.Series(
            "pair", "Ma série", "Deux jeux", first.id, List.of(second.id, first.id));

    List<GameSeries.CatalogueItem> grouped =
        GameSeries.group(List.of(first, second), List.of(series));
    assertEquals(1, grouped.size());
    GameSeries.SeriesItem item = (GameSeries.SeriesItem) grouped.get(0);
    // Ordered by series.gameIds(), not catalogue order.
    assertEquals(List.of(second.id, first.id), item.games().stream().map(g -> g.id).toList());

    List<GameSeries.CatalogueItem> singleton = GameSeries.group(List.of(first), List.of(series));
    assertEquals(1, singleton.size());
    assertTrue(singleton.get(0) instanceof GameSeries.GameItem);
  }

  @Test
  public void yearRangeFormatsSingleGradeOrSpan() throws Exception {
    List<GameDefinition> catalogue =
        GameDefinition.loadCatalogue(RuntimeEnvironment.getApplication());
    GameDefinition first = catalogue.get(0);
    assertEquals(first.year, GameSeries.yearRange(List.of(first)));
    GameDefinition differentYear =
        catalogue.stream().filter(g -> !g.year.equals(first.year)).findFirst().orElse(null);
    assertNotNull("Expected catalogue to span at least two grades", differentYear);
    String earlier =
        GameDefinition.gradeIndex(first.year) <= GameDefinition.gradeIndex(differentYear.year)
            ? first.year
            : differentYear.year;
    String later = earlier.equals(first.year) ? differentYear.year : first.year;
    assertEquals(earlier + " – " + later, GameSeries.yearRange(List.of(differentYear, first)));
  }
}
