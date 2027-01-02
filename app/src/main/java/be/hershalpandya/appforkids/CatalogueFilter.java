package be.hershalpandya.appforkids;

import androidx.core.util.Function;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;

/**
 * What the child chose to see in the catalogue: one year, subject and topic, each possibly "all".
 * It says which games pass, which choices the games offer, and the read-aloud clip key of every
 * filter button, which must match the recorded clips.
 */
final class CatalogueFilter {
  /** One thing a child can filter by; its key starts its clip keys. */
  enum Facet {
    YEAR("year"),
    SUBJECT("subject"),
    TOPIC("topic");

    final String key;

    Facet(String key) {
      this.key = key;
    }
  }

  /** A topic within its subject: the same topic id can sit under more than one subject. */
  static final class TopicKey {
    private final String subject;
    private final String topic;

    TopicKey(String subject, String topic) {
      this.subject = subject;
      this.topic = topic;
    }

    String subject() {
      return subject;
    }

    String topic() {
      return topic;
    }

    @Override
    public boolean equals(Object other) {
      return other instanceof TopicKey that
          && Objects.equals(subject, that.subject)
          && Objects.equals(topic, that.topic);
    }

    @Override
    public int hashCode() {
      return Objects.hash(subject, topic);
    }
  }

  /**
   * One choice a facet offers, with its label. A year or subject is its {@code id}; a topic is its
   * {@code topic} key, and its {@code id} is the topic id alone.
   */
  static final class Option {
    private final String id;
    private final TopicKey topic;
    private final String label;

    Option(String id, TopicKey topic, String label) {
      this.id = id;
      this.topic = topic;
      this.label = label;
    }

    String id() {
      return id;
    }

    TopicKey topic() {
      return topic;
    }

    String label() {
      return label;
    }

    /** A year or subject choice by its id alone, as the filter keeps it. */
    static Option of(String id) {
      return new Option(id, null, null);
    }

    /** What makes the option one choice: its topic key, or else its id. */
    Object key() {
      return topic != null ? topic : id;
    }
  }

  static final CatalogueFilter ALL = new CatalogueFilter(null, null, null);

  private final String year;
  private final String subject;
  private final TopicKey topic;

  private CatalogueFilter(String year, String subject, TopicKey topic) {
    this.year = year;
    this.subject = subject;
    this.topic = topic;
  }

  /** The filter with one facet set to a choice from {@link #options}, or to all when null. */
  CatalogueFilter with(Facet facet, Option choice) {
    return switch (facet) {
      case YEAR -> new CatalogueFilter(choice == null ? null : choice.id(), subject, topic);
      case SUBJECT -> new CatalogueFilter(year, choice == null ? null : choice.id(), topic);
      case TOPIC -> new CatalogueFilter(year, subject, choice == null ? null : choice.topic());
    };
  }

  /** Whether a facet has a choice made, rather than all. */
  boolean isSet(Facet facet) {
    return switch (facet) {
      case YEAR -> year != null;
      case SUBJECT -> subject != null;
      case TOPIC -> topic != null;
    };
  }

  /** The label of the choice made for a facet among the games' options, or null for all. */
  String chosenLabel(Facet facet, List<GameDefinition> games, List<String> grades) {
    for (Option option : options(facet, games, grades)) {
      if (isChosen(facet, option)) return option.label();
    }
    return null;
  }

  private boolean isChosen(Facet facet, Option option) {
    return switch (facet) {
      case YEAR -> year != null && year.equals(option.id());
      case SUBJECT -> subject != null && subject.equals(option.id());
      case TOPIC -> topic != null && topic.equals(option.topic());
    };
  }

  /** The choice made for a facet, without its label; null for all. */
  Option chosen(Facet facet) {
    return switch (facet) {
      case YEAR -> year == null ? null : new Option(year, null, null);
      case SUBJECT -> subject == null ? null : new Option(subject, null, null);
      case TOPIC -> topic == null ? null : new Option(topic.topic(), topic, null);
    };
  }

  boolean active() {
    return year != null || subject != null || topic != null;
  }

  boolean accepts(GameDefinition game) {
    if (year != null && !year.equals(game.year)) return false;
    boolean subjectMatch = subject == null;
    boolean topicMatch = topic == null;
    for (GameDefinition.Classification classification : game.classifications) {
      if (classification.subject.equals(subject)) subjectMatch = true;
      for (String item : classification.topics) {
        if (topic != null
            && topic.subject().equals(classification.subject)
            && topic.topic().equals(item)) {
          topicMatch = true;
        }
      }
    }
    return subjectMatch && topicMatch;
  }

  /**
   * A facet's choices, in order, with the label each shows: the app's grades, or the games'. A
   * choice shows only when some game passes this filter with that facet set to it and the other
   * facets as they are, so no choice leads to an empty catalogue; the choice already made stays.
   */
  List<Option> options(Facet facet, List<GameDefinition> games, List<String> grades) {
    // By id or topic key, so a choice shows once even when games label it differently.
    Map<Object, Option> candidates = new LinkedHashMap<>();
    if (facet == Facet.YEAR) {
      for (String grade : grades) {
        Option option = new Option(grade, null, grade);
        addCandidate(candidates, option);
      }
    } else {
      for (GameDefinition game : games) {
        for (GameDefinition.Classification item : game.classifications) {
          if (facet == Facet.SUBJECT) {
            Option option = new Option(item.subject, null, item.subjectLabel);
            addCandidate(candidates, option);
          } else {
            for (int i = 0; i < item.topics.size(); i++) {
              String id = item.topics.get(i);
              Option option =
                  new Option(id, new TopicKey(item.subject, id), item.topicLabels.get(i));
              addCandidate(candidates, option);
            }
          }
        }
      }
    }
    List<Option> options = new ArrayList<>();
    for (Option option : candidates.values()) {
      if (isChosen(facet, option) || anyGameAccepted(with(facet, option), games)) {
        options.add(option);
      }
    }
    return options;
  }

  /** Keeps the first option for its id or topic key (Map.putIfAbsent needs API 24). */
  private static void addCandidate(Map<Object, Option> candidates, Option option) {
    if (!candidates.containsKey(option.key())) candidates.put(option.key(), option);
  }

  private static boolean anyGameAccepted(CatalogueFilter filter, List<GameDefinition> games) {
    for (GameDefinition game : games) {
      if (filter.accepts(game)) return true;
    }
    return false;
  }

  /**
   * The clip key of a choice, such as {@code year-p1} or {@code topic-mathematics-counting}, and
   * {@code year-all} for all; {@code Leerjaar 1} gives {@code year-leerjaar-1}. A worksheet's new
   * value gets a key with no approved clip, and so no 🔊, until it is recorded.
   */
  static String clip(Facet facet, Option choice) {
    // Clip keys are [a-z0-9] words joined by "-": "Leerjaar 1" becomes leerjaar-1.
    String name =
        choice == null
            ? "all"
            : choice.topic() == null ? choice.id() : choice.topic().subject() + "-" + choice.id();
    return facet.key + "-" + name.toLowerCase(Locale.ROOT).replaceAll("[^a-z0-9]+", "-");
  }

  /** The clip key of the button that opens a facet's choices, naming the current choice. */
  String buttonClip(Facet facet) {
    return "filter-" + clip(facet, chosen(facet));
  }

  /** The choices to keep in saved instance state, by key; null for all. */
  Map<String, String> saved() {
    Map<String, String> state = new LinkedHashMap<>();
    state.put("year", year);
    state.put("subject", subject);
    state.put("topicSubject", topic == null ? null : topic.subject());
    state.put("topic", topic == null ? null : topic.topic());
    return state;
  }

  /**
   * The filter whose {@link #saved} choices these are; a topic without its subject counts as all.
   */
  static CatalogueFilter restore(Function<String, String> state) {
    String topicSubject = state.apply("topicSubject");
    String topic = state.apply("topic");
    return new CatalogueFilter(
        state.apply("year"),
        state.apply("subject"),
        topicSubject == null || topic == null ? null : new TopicKey(topicSubject, topic));
  }
}
