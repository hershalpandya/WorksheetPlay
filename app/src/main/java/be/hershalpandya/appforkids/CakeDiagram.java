package be.hershalpandya.appforkids;

import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Set;
import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

final class CakeDiagram {
  private static final Set<String> SHAPES = Set.of("round", "square");
  private static final Set<Integer> PART_COUNTS = Set.of(2, 4, 8);

  private final String shape;
  private final int parts;
  private final int highlighted;
  private final String description;

  CakeDiagram(String shape, int parts, int highlighted, String description) {
    this.shape = shape;
    this.parts = parts;
    this.highlighted = highlighted;
    this.description = description;
  }

  String shape() {
    return shape;
  }

  int parts() {
    return parts;
  }

  int highlighted() {
    return highlighted;
  }

  String description() {
    return description;
  }

  static List<CakeDiagram> load(JSONObject question, boolean supportsDiagrams)
      throws JSONException {
    if (!question.has("cakeDiagrams")) return List.of();
    if (!supportsDiagrams) throw new JSONException("Cake diagrams require schema 2");
    JSONArray diagrams = question.getJSONArray("cakeDiagrams");
    if (diagrams.length() < 1 || diagrams.length() > 3) {
      throw new JSONException("Expected one to three cake diagrams");
    }
    List<CakeDiagram> result = new ArrayList<>();
    for (int i = 0; i < diagrams.length(); i++) {
      JSONObject diagram = diagrams.getJSONObject(i);
      Object shape = diagram.get("shape");
      Object parts = diagram.get("parts");
      Object highlighted = diagram.get("highlighted");
      Object description = diagram.get("description");
      if (diagram.length() != 4
          || !(shape instanceof String outline)
          || !SHAPES.contains(outline)
          || !(parts instanceof Integer count)
          || !PART_COUNTS.contains(count)
          || !(highlighted instanceof Integer selected)
          || selected < 0
          || selected > count
          || !(description instanceof String label)
          || label.trim().isEmpty()) {
        throw new JSONException("Invalid cake diagram");
      }
      result.add(new CakeDiagram(outline, count, selected, label));
    }
    return Collections.unmodifiableList(result);
  }
}
