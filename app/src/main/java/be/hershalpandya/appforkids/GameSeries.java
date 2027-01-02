package be.hershalpandya.appforkids;

import android.content.Context;
import android.util.Log;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

/** Optional series metadata grouping related games into folder cards in the catalogue. */
final class GameSeries {
  static final class Series {
    private final String id;
    private final String title;
    private final String description;
    private final String pictureGameId;
    private final List<String> gameIds;

    Series(
        String id, String title, String description, String pictureGameId, List<String> gameIds) {
      this.id = id;
      this.title = title;
      this.description = description;
      this.pictureGameId = pictureGameId;
      this.gameIds = gameIds;
    }

    String id() {
      return id;
    }

    String title() {
      return title;
    }

    String description() {
      return description;
    }

    String pictureGameId() {
      return pictureGameId;
    }

    List<String> gameIds() {
      return gameIds;
    }
  }

  sealed interface CatalogueItem permits GameItem, SeriesItem {}

  static final class GameItem implements CatalogueItem {
    private final GameDefinition game;

    GameItem(GameDefinition game) {
      this.game = game;
    }

    GameDefinition game() {
      return game;
    }
  }

  static final class SeriesItem implements CatalogueItem {
    private final Series series;
    private final List<GameDefinition> games;

    SeriesItem(Series series, List<GameDefinition> games) {
      this.series = series;
      this.games = games;
    }

    Series series() {
      return series;
    }

    List<GameDefinition> games() {
      return games;
    }
  }

  static List<Series> load(Context context) {
    return load(context.getAssets()::open);
  }

  static List<Series> load(GameDefinition.AssetOpener assets) {
    JSONObject root;
    try (InputStream input = assets.open("series.json")) {
      ByteArrayOutputStream out = new ByteArrayOutputStream();
      byte[] buffer = new byte[4096];
      int read;
      while ((read = input.read(buffer)) != -1) out.write(buffer, 0, read);
      root = new JSONObject(new String(out.toByteArray(), StandardCharsets.UTF_8));
    } catch (IOException ignored) {
      return List.of();
    } catch (JSONException error) {
      Log.e("AppForKids", "Could not parse series.json", error);
      return List.of();
    }
    JSONArray list = root.optJSONArray("series");
    if (list == null) return List.of();
    List<Series> result = new ArrayList<>();
    Set<String> seenIds = new HashSet<>();
    Set<String> seenGames = new HashSet<>();
    for (int i = 0; i < list.length(); i++) {
      try {
        JSONObject item = list.getJSONObject(i);
        String id = item.getString("id").trim();
        String title = item.getString("title").trim();
        String description = item.getString("description").trim();
        String picture = item.getString("picture").trim();
        JSONArray games = item.getJSONArray("games");
        if (id.isEmpty() || title.isEmpty() || seenIds.contains(id)) continue;
        List<String> gameIds = new ArrayList<>();
        for (int j = 0; j < games.length(); j++) {
          String gameId = games.getString(j).trim();
          if (!gameId.isEmpty() && seenGames.add(gameId)) {
            gameIds.add(gameId);
          }
        }
        if (gameIds.isEmpty()) continue;
        seenIds.add(id);
        result.add(new Series(id, title, description, picture, List.copyOf(gameIds)));
      } catch (JSONException error) {
        Log.e("AppForKids", "Skipping invalid series entry #" + i, error);
      }
    }
    return List.copyOf(result);
  }

  /**
   * Groups {@code filteredGames} using {@code definitions}. A series with at least two matching
   * games becomes one {@link SeriesItem} (with games ordered by {@code series.gameIds()}); a series
   * with only one matching game stays a direct {@link GameItem}.
   */
  static List<CatalogueItem> group(List<GameDefinition> filteredGames, List<Series> definitions) {
    if (definitions.isEmpty()) {
      List<CatalogueItem> items = new ArrayList<>(filteredGames.size());
      for (GameDefinition game : filteredGames) items.add(new GameItem(game));
      return items;
    }
    Map<String, Series> seriesByGame = new HashMap<>();
    for (Series series : definitions) {
      for (String gameId : series.gameIds()) {
        seriesByGame.put(gameId, series);
      }
    }
    Map<String, GameDefinition> gameById = new HashMap<>();
    Map<String, Integer> countBySeries = new HashMap<>();
    for (GameDefinition game : filteredGames) {
      gameById.put(game.id, game);
      Series series = seriesByGame.get(game.id);
      if (series != null) {
        Integer previous = countBySeries.get(series.id());
        countBySeries.put(series.id(), previous == null ? 1 : previous + 1);
      }
    }
    List<CatalogueItem> items = new ArrayList<>();
    Set<String> emittedSeries = new HashSet<>();
    for (GameDefinition game : filteredGames) {
      Series series = seriesByGame.get(game.id);
      Integer count = series == null ? null : countBySeries.get(series.id());
      if (series != null && count != null && count >= 2) {
        if (emittedSeries.add(series.id())) {
          List<GameDefinition> ordered = new ArrayList<>();
          for (String id : series.gameIds()) {
            GameDefinition member = gameById.get(id);
            if (member != null) ordered.add(member);
          }
          items.add(new SeriesItem(series, List.copyOf(ordered)));
        }
      } else {
        items.add(new GameItem(game));
      }
    }
    return items;
  }

  /** Returns a single grade (e.g. {@code "P3"}) or range (e.g. {@code "P1 – P4"}). */
  static String yearRange(List<GameDefinition> games) {
    if (games.isEmpty()) return "";
    GameDefinition first = games.get(0);
    int minIdx = GameDefinition.gradeIndex(first.year);
    int maxIdx = minIdx;
    String minYear = first.year;
    String maxYear = first.year;
    for (int i = 1; i < games.size(); i++) {
      GameDefinition game = games.get(i);
      int idx = GameDefinition.gradeIndex(game.year);
      if (idx < minIdx) {
        minIdx = idx;
        minYear = game.year;
      }
      if (idx > maxIdx) {
        maxIdx = idx;
        maxYear = game.year;
      }
    }
    return minYear.equals(maxYear) ? minYear : minYear + " – " + maxYear;
  }

  private GameSeries() {}
}
