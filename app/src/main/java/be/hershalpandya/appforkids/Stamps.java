package be.hershalpandya.appforkids;

import java.util.List;

/**
 * Deterministic mapping from a game's classification to one of the 16 clay keepsake stamps in
 * {@code assets/art/argile}.
 */
final class Stamps {
  static final List<String> ALL =
      List.of(
          "counting",
          "numbers",
          "addition",
          "multiplication",
          "fractions",
          "time",
          "mathematics",
          "sounds-letters",
          "syllables",
          "synonyms",
          "conjugation",
          "singular-plural",
          "masculine-feminine",
          "language",
          "solar-system",
          "discovery");

  private Stamps() {}

  static String stampName(GameDefinition game) {
    return game == null ? "discovery" : stampName(game.classifications);
  }

  static String stampName(List<GameDefinition.Classification> classifications) {
    if (classifications == null || classifications.isEmpty()) {
      return "discovery";
    }
    for (GameDefinition.Classification classification : classifications) {
      if (classification == null || classification.topics == null) continue;
      for (String topic : classification.topics) {
        String mapped = fromTopic(topic);
        if (mapped != null) return mapped;
      }
    }
    for (GameDefinition.Classification classification : classifications) {
      if (classification == null || classification.subject == null) continue;
      String kind = Symbols.kind(classification.subject);
      if ("mathematics".equals(kind)) return "mathematics";
      if ("language".equals(kind)) return "language";
      if ("science".equals(kind) || "discovery".equals(kind)) return "discovery";
    }
    return "discovery";
  }

  static String path(GameDefinition game) {
    return "art/argile/stamp-" + stampName(game) + ".webp";
  }

  private static String fromTopic(String topic) {
    if (topic == null) return null;
    return switch (topic) {
      case "counting" -> "counting";
      case "numbers", "splitting" -> "numbers";
      case "addition-subtraction", "sums" -> "addition";
      case "multiplication" -> "multiplication";
      case "fractions" -> "fractions";
      case "time" -> "time";
      case "sounds-letters", "reading" -> "sounds-letters";
      case "syllables" -> "syllables";
      case "synonyms" -> "synonyms";
      case "conjugation" -> "conjugation";
      case "singular-plural" -> "singular-plural";
      case "masculine-feminine" -> "masculine-feminine";
      case "figurative-meaning" -> "language";
      case "solar-system" -> "solar-system";
      default -> null;
    };
  }
}
