package be.hershalpandya.appforkids;

import android.content.Context;
import android.content.res.AssetManager;
import android.content.res.Resources;
import android.text.TextUtils;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Collections;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

final class GameDefinition {
  enum Type {
    TAP_TO_CHOOSE,
    MATCHING,
    SORTING
  }

  final Type type;
  final String id;
  final int revision;

  /** The most other forms a question or a matching game may have, so five forms in all. */
  static final int MAX_VARIATIONS = 4;

  final String year;
  final String classificationLabel;
  final List<Classification> classifications;
  final String title;
  final String objective;
  final String instructions;
  final String workedExample;
  final GamePresentation workedExamplePresentation;
  final String completionMessage;
  final GamePresentation completionPresentation;
  final List<Question> questions;

  /** Whether each new round asks the questions in a random order. */
  final boolean shuffled;

  /** A picture for the instructions screen, such as the solar system, or null. */
  final GamePicture picture;

  /** The snail's optional intro before play and ending line after it, or null. */
  final Story story;

  /**
   * One or two sentences told by the clay snail: {@code intro} on the instructions screen, {@code
   * ending} on the completion screen. It frames the task and never changes per question.
   */
  static final class Story {
    private final String intro;
    private final String ending;

    Story(String intro, String ending) {
      this.intro = intro;
      this.ending = ending;
    }

    String intro() {
      return intro;
    }

    String ending() {
      return ending;
    }

    static Story load(JSONObject owner, boolean schema2) throws JSONException {
      if (!owner.has("story")) return null;
      if (!schema2) throw new JSONException("A story requires schemaVersion 2");
      JSONObject entry = owner.getJSONObject("story");
      if (entry.length() != 2
          || !(entry.opt("intro") instanceof String intro)
          || !(entry.opt("ending") instanceof String ending)
          || intro.trim().isEmpty()
          || ending.trim().isEmpty()) {
        throw new JSONException("Invalid story");
      }
      return new Story(intro, ending);
    }
  }

  /** An approved clay picture from {@code assets/art} with the words TalkBack reads for it. */
  static final class GamePicture {
    private final String art;
    private final String description;

    GamePicture(String art, String description) {
      this.art = art;
      this.description = description;
    }

    String art() {
      return art;
    }

    String description() {
      return description;
    }

    String path() {
      return "art/" + art + ".webp";
    }

    static GamePicture load(JSONObject owner, boolean schema2) throws JSONException {
      if (!owner.has("picture")) return null;
      if (!schema2) throw new JSONException("Pictures require schemaVersion 2");
      JSONObject entry = owner.getJSONObject("picture");
      String art = entry.getString("art");
      String description = entry.getString("description");
      if (entry.length() != 2
          || !art.matches("[a-z0-9]+(?:-[a-z0-9]+)*/[a-z0-9]+(?:-[a-z0-9]+)*")
          || description.trim().isEmpty()) {
        throw new JSONException("Invalid picture " + art);
      }
      return new GamePicture(art, description);
    }
  }

  final List<Pair> pairs;

  /** The pairs followed by each alternative set of pairs; a round plays exactly one of them. */
  final List<List<Pair>> pairForms;

  /** A sorting game's baskets, in the order they show; empty for other mechanics. */
  final List<Basket> baskets;

  /** A sorting game's items, in the order they wait to be sorted; empty for other mechanics. */
  final List<Item> items;

  /** The items followed by each alternative set of items; a round sorts exactly one of them. */
  final List<List<Item>> itemForms;

  @FunctionalInterface
  interface AssetOpener {
    InputStream open(String path) throws IOException;
  }

  /** The bundled catalogue, with defaults and labels in the app's language. */
  static List<GameDefinition> loadCatalogue(Context context) throws IOException, JSONException {
    return loadCatalogue(context.getAssets()::open, context.getResources());
  }

  static List<GameDefinition> loadCatalogue(AssetOpener assets, Resources texts)
      throws IOException, JSONException {
    JSONArray entries;
    try (InputStream input = assets.open("games/catalogue.json")) {
      entries = readJson(input).getJSONArray("games");
    }
    Map<Integer, JSONObject> vocabularies = new HashMap<>();
    List<GameDefinition> games = new ArrayList<>();
    for (int i = 0; i < entries.length(); i++) {
      String name = null;
      try {
        name = entries.getString(i);
        try (InputStream input = assets.open("games/" + name)) {
          games.add(load(input, assets, texts, vocabularies));
        }
      } catch (IOException | JSONException error) {
        android.util.Log.e(
            "AppForKids",
            "Skipping broken game in catalogue: " + (name != null ? name : "#" + i),
            error);
      }
    }
    if (entries.length() > 0 && games.isEmpty()) {
      throw new JSONException("No valid games in catalogue");
    }
    return games;
  }

  /** Definitions retained solely to finish places saved by an earlier release. */
  /**
   * Never fails: a damaged archive costs only the places it would have resumed, not the catalogue.
   */
  static Archives loadArchives(Context context) {
    try {
      return new Archives(context, true);
    } catch (IOException | JSONException | RuntimeException error) {
      android.util.Log.e("AppForKids", "Could not open the archived games", error);
      try {
        return new Archives(context, false);
      } catch (IOException | JSONException impossible) {
        throw new IllegalStateException(impossible);
      }
    }
  }

  /** Loads an archived definition only when a child actually resumes it. */
  static final class Archives {
    private final Context context;
    private final Map<String, Map<Integer, String>> files = new HashMap<>();
    private final Map<String, Map<Integer, GameDefinition>> loaded = new HashMap<>();

    private Archives(Context context, boolean read) throws IOException, JSONException {
      this.context = context;
      if (!read) return;
      AssetManager assets = context.getAssets();
      String[] names = assets.list("game-archives");
      if (names == null || !java.util.Arrays.asList(names).contains("index.json")) return;
      try (InputStream index = assets.open("game-archives/index.json")) {
        JSONArray entries = readJson(index).getJSONArray("games");
        for (int i = 0; i < entries.length(); i++) {
          String name = entries.getString(i);
          int at = name.lastIndexOf('@');
          if (at <= 0 || !name.endsWith(".json") || name.contains("/"))
            throw new JSONException("Invalid archived game filename");
          int revision;
          try {
            revision = Integer.parseInt(name.substring(at + 1, name.length() - 5));
          } catch (NumberFormatException error) {
            throw new JSONException("Invalid archived game revision");
          }
          String id = name.substring(0, at);
          Map<Integer, String> revisions = files.get(id);
          if (revisions == null) {
            revisions = new HashMap<>();
            files.put(id, revisions);
          }
          if (revision < 1 || revisions.put(revision, name) != null)
            throw new JSONException("Duplicate or invalid archived game revision");
        }
      }
    }

    boolean contains(String id, int revision) {
      return files.containsKey(id) && files.get(id).containsKey(revision);
    }

    GameDefinition get(String id, int revision) {
      if (!contains(id, revision)) return null;
      Map<Integer, GameDefinition> versions = loaded.get(id);
      if (versions == null) {
        versions = new HashMap<>();
        loaded.put(id, versions);
      }
      if (versions.containsKey(revision)) return versions.get(revision);
      try (InputStream input =
          context.getAssets().open("game-archives/" + files.get(id).get(revision))) {
        GameDefinition game = load(input, context);
        if (!game.id.equals(id) || game.revision != revision) return null;
        versions.put(revision, game);
        return game;
      } catch (IOException | JSONException error) {
        android.util.Log.e("AppForKids", "Could not open archived game " + id, error);
        return null;
      }
    }
  }

  private GameDefinition(JSONObject data, JSONObject vocabulary, Resources texts)
      throws JSONException {
    id = data.getString("id");
    revision = data.getInt("revision");
    int schemaVersion = data.getInt("schemaVersion");
    if ((schemaVersion != 1 && schemaVersion != 2) || revision < 1) {
      throw new JSONException("Unsupported definition for " + id);
    }
    // Games written before apps had identity carry no "app" and belong to Petits Pas, as in
    // scripts/app_registry.py app_of().
    if (!AppProfile.ID.equals(data.optString("app", "petits-pas"))) {
      throw new JSONException("Game " + id + " belongs to another app");
    }
    String presentationId = schemaVersion == 2 ? id : null;
    Map<String, GamePresentation> gamePresentation =
        GamePresentation.load(data, presentationId, List.of("completionMessage", "workedExample"));
    completionPresentation = GamePresentation.forRole(gamePresentation, "completionMessage");
    workedExamplePresentation = GamePresentation.forRole(gamePresentation, "workedExample");
    List<Classification> resolved = new ArrayList<>();
    classificationLabel =
        classification(data, vocabulary, schemaVersion, id, revision, resolved, texts);
    classifications = Collections.unmodifiableList(resolved);
    year = data.getString("year");
    if (gradeIndex(year) < 0) {
      throw new JSONException("Unsupported year for " + id);
    }
    title = data.getString("title");
    objective = data.getString("objective");
    instructions = data.getString("instructions");
    workedExample = data.getString("workedExample");
    picture = GamePicture.load(data, schemaVersion == 2);
    story = Story.load(data, schemaVersion == 2);
    String order = data.optString("questionOrder", "fixed");
    if (!order.equals("fixed") && !order.equals("shuffled")) {
      throw new JSONException("Unsupported questionOrder for " + id);
    }
    if (order.equals("shuffled") && schemaVersion != 2) {
      throw new JSONException("questionOrder requires schemaVersion 2");
    }
    shuffled = order.equals("shuffled");
    switch (data.getString("type")) {
      case "tap-to-choose":
        type = Type.TAP_TO_CHOOSE;
        completionMessage =
            data.optString("completionMessage", texts.getString(R.string.completion_questions));
        questions = loadQuestions(data.getJSONArray("questions"), presentationId);
        pairs = Collections.emptyList();
        pairForms = Collections.emptyList();
        baskets = Collections.emptyList();
        items = Collections.emptyList();
        itemForms = Collections.emptyList();
        break;
      case "matching":
        type = Type.MATCHING;
        completionMessage =
            data.optString("completionMessage", texts.getString(R.string.completion_pairs));
        questions = Collections.emptyList();
        pairs = loadPairs(data.getJSONArray("pairs"), presentationId);
        pairForms = loadPairForms(data, pairs, presentationId);
        baskets = Collections.emptyList();
        items = Collections.emptyList();
        itemForms = Collections.emptyList();
        break;
      case "sorting":
        if (presentationId == null) throw new JSONException("Sorting requires schemaVersion 2");
        type = Type.SORTING;
        completionMessage =
            data.optString("completionMessage", texts.getString(R.string.completion_sorting));
        questions = Collections.emptyList();
        pairs = Collections.emptyList();
        pairForms = Collections.emptyList();
        baskets = loadBaskets(data.getJSONArray("baskets"), presentationId);
        itemForms = loadItemForms(data, baskets, presentationId);
        items = itemForms.get(0);
        break;
      default:
        throw new JSONException("Unsupported game type for " + id);
    }
    if (shuffled && type != Type.TAP_TO_CHOOSE) {
      throw new JSONException("questionOrder shuffled applies only to tap-to-choose in " + id);
    }
  }

  private static List<Question> loadQuestions(JSONArray entries, String presentationId)
      throws JSONException {
    if (entries.length() == 0) {
      throw new JSONException("At least one question is required");
    }
    List<Question> questions = new ArrayList<>();
    for (int i = 0; i < entries.length(); i++) {
      questions.add(new Question(entries.getJSONObject(i), presentationId));
    }
    return questions;
  }

  private static List<List<Pair>> loadPairForms(
      JSONObject data, List<Pair> base, String presentationId) throws JSONException {
    List<List<Pair>> forms = new ArrayList<>();
    forms.add(base);
    if (data.has("pairVariations")) {
      if (presentationId == null) throw new JSONException("pairVariations require schemaVersion 2");
      JSONArray sets = data.getJSONArray("pairVariations");
      if (sets.length() == 0 || sets.length() > MAX_VARIATIONS) {
        throw new JSONException("A matching game has one to four pair variations");
      }
      for (int i = 0; i < sets.length(); i++) {
        List<Pair> form = loadPairs(sets.getJSONArray(i), presentationId);
        if (form.size() != base.size()) {
          throw new JSONException("Each pair variation needs as many pairs as pairs");
        }
        forms.add(form);
      }
    }
    return Collections.unmodifiableList(forms);
  }

  private static List<Basket> loadBaskets(JSONArray entries, String presentationId)
      throws JSONException {
    if (entries.length() < 2 || entries.length() > 3) {
      throw new JSONException("A sorting game has two or three baskets");
    }
    List<Basket> baskets = new ArrayList<>();
    Set<String> labels = new HashSet<>();
    for (int i = 0; i < entries.length(); i++) {
      Basket basket = new Basket(entries.getJSONObject(i), presentationId);
      if (!labels.add(basket.label)) throw new JSONException("Duplicate basket " + basket.label);
      baskets.add(basket);
    }
    return Collections.unmodifiableList(baskets);
  }

  private static List<List<Item>> loadItemForms(
      JSONObject data, List<Basket> baskets, String presentationId) throws JSONException {
    List<List<Item>> forms = new ArrayList<>();
    forms.add(loadItems(data.getJSONArray("items"), baskets, presentationId));
    if (data.has("itemVariations")) {
      JSONArray sets = data.getJSONArray("itemVariations");
      if (sets.length() == 0 || sets.length() > MAX_VARIATIONS) {
        throw new JSONException("A sorting game has one to four item variations");
      }
      for (int i = 0; i < sets.length(); i++) {
        List<Item> form = loadItems(sets.getJSONArray(i), baskets, presentationId);
        if (form.size() != forms.get(0).size()) {
          throw new JSONException("Each item variation needs as many items as items");
        }
        forms.add(form);
      }
    }
    return Collections.unmodifiableList(forms);
  }

  private static List<Item> loadItems(
      JSONArray entries, List<Basket> baskets, String presentationId) throws JSONException {
    if (entries.length() < 4) throw new JSONException("At least four items to sort are required");
    List<Item> items = new ArrayList<>();
    boolean[] filled = new boolean[baskets.size()];
    for (int i = 0; i < entries.length(); i++) {
      Item item = new Item(entries.getJSONObject(i), baskets, presentationId);
      filled[item.basket] = true;
      items.add(item);
    }
    for (boolean basket : filled) {
      if (!basket) throw new JSONException("Every basket needs at least one item");
    }
    return Collections.unmodifiableList(items);
  }

  /** The items of one form; empty when that form does not exist. */
  List<Item> itemsFor(int variant) {
    return variant >= 0 && variant < itemForms.size() ? itemForms.get(variant) : List.of();
  }

  /** The pairs of one form; empty when that form does not exist. */
  List<Pair> pairsFor(int variant) {
    return variant >= 0 && variant < pairForms.size() ? pairForms.get(variant) : List.of();
  }

  private static List<Pair> loadPairs(JSONArray entries, String presentationId)
      throws JSONException {
    if (entries.length() < 2) {
      throw new JSONException("At least two matching pairs are required");
    }
    List<Pair> pairs = new ArrayList<>();
    for (int i = 0; i < entries.length(); i++) {
      pairs.add(new Pair(entries.getJSONObject(i), presentationId));
    }
    return pairs;
  }

  static final class Classification {
    final String subject;
    final List<String> topics;
    final String subjectLabel;
    final List<String> topicLabels;

    Classification(
        String subject, List<String> topics, String subjectLabel, List<String> topicLabels) {
      this.subject = subject;
      this.topics = Collections.unmodifiableList(topics);
      this.subjectLabel = subjectLabel;
      this.topicLabels = Collections.unmodifiableList(topicLabels);
    }
  }

  static final class Pair {
    final String left;
    final String right;
    final String correctFeedback;
    final String retryFeedback;
    private final Map<String, GamePresentation> presentation;

    private Pair(JSONObject data, String presentationId) throws JSONException {
      left = data.getString("left");
      right = data.getString("right");
      correctFeedback = data.getString("correctFeedback");
      retryFeedback = data.getString("retryFeedback");
      presentation =
          GamePresentation.load(
              data, presentationId, List.of("left", "right", "correctFeedback", "retryFeedback"));
    }

    GamePresentation presentation(String role) {
      return GamePresentation.forRole(presentation, role);
    }
  }

  /** A place items are sorted into, with a short label and an optional symbol or picture. */
  static final class Basket {
    final String label;
    final GamePicture picture;
    private final Map<String, GamePresentation> presentation;

    private Basket(JSONObject data, String presentationId) throws JSONException {
      label = data.getString("label");
      if (label.trim().isEmpty()) throw new JSONException("A basket needs a label");
      picture = GamePicture.load(data, true);
      presentation = GamePresentation.load(data, presentationId, List.of("label"));
    }

    GamePresentation presentation() {
      return GamePresentation.forRole(presentation, "label");
    }
  }

  /** Something to sort, with the index of the basket it belongs in. */
  static final class Item {
    final String text;
    final int basket;
    final String correctFeedback;
    final String retryFeedback;
    private final Map<String, GamePresentation> presentation;

    private Item(JSONObject data, List<Basket> baskets, String presentationId)
        throws JSONException {
      text = data.getString("text");
      String label = data.getString("basket");
      int found = -1;
      for (int i = 0; i < baskets.size(); i++) {
        if (baskets.get(i).label.equals(label)) found = i;
      }
      if (found < 0) throw new JSONException("Unknown basket " + label + " for " + text);
      basket = found;
      correctFeedback = data.getString("correctFeedback");
      retryFeedback = data.getString("retryFeedback");
      presentation =
          GamePresentation.load(
              data, presentationId, List.of("text", "correctFeedback", "retryFeedback"));
    }

    GamePresentation presentation(String role) {
      return GamePresentation.forRole(presentation, role);
    }
  }

  static final class Question {
    final String prompt;
    final List<String> visualRows;
    final List<CakeDiagram> cakeDiagrams;
    final GamePicture picture;
    final List<String> choices;
    final String answer;
    final String correctFeedback;
    final String retryFeedback;
    private final Map<String, GamePresentation> presentation;

    /** Other forms of this question; a round asks one of this and these at random. */
    final List<Question> variations;

    private Question(JSONObject data, String presentationId) throws JSONException {
      this(data, presentationId, true);
    }

    private Question(JSONObject data, String presentationId, boolean allowVariations)
        throws JSONException {
      prompt = data.getString("prompt");
      visualRows = strings(data.getJSONArray("visualRows"));
      cakeDiagrams = CakeDiagram.load(data, presentationId != null);
      picture = GamePicture.load(data, presentationId != null);
      choices = strings(data.getJSONArray("choices"));
      answer = data.getString("answer");
      correctFeedback = data.getString("correctFeedback");
      retryFeedback = data.getString("retryFeedback");
      if (!choices.contains(answer)) {
        throw new JSONException("Answer is missing from choices for " + prompt);
      }
      List<String> roles = new ArrayList<>(List.of("prompt", "correctFeedback", "retryFeedback"));
      for (int i = 0; i < choices.size(); i++) roles.add(choiceRole(i));
      presentation = GamePresentation.load(data, presentationId, roles);
      if (!data.has("variations")) {
        variations = Collections.emptyList();
      } else {
        if (presentationId == null || !allowVariations) {
          throw new JSONException("Variations require schemaVersion 2, on a question only");
        }
        JSONArray entries = data.getJSONArray("variations");
        if (entries.length() == 0 || entries.length() > MAX_VARIATIONS) {
          throw new JSONException("A question has one to four variations");
        }
        List<Question> forms = new ArrayList<>();
        for (int i = 0; i < entries.length(); i++) {
          forms.add(new Question(entries.getJSONObject(i), presentationId, false));
        }
        variations = Collections.unmodifiableList(forms);
      }
    }

    /** This question followed by its variations; a round asks exactly one of them. */
    List<Question> forms() {
      List<Question> forms = new ArrayList<>();
      forms.add(this);
      forms.addAll(variations);
      return forms;
    }

    private static String choiceRole(int index) {
      return "choice-" + (index + 1);
    }

    GamePresentation choicePresentation(int index) {
      return presentation(choiceRole(index));
    }

    GamePresentation presentation(String role) {
      return GamePresentation.forRole(presentation, role);
    }
  }

  /**
   * From the third school year (P3, Leerjaar 3, Class 3) a child is asked to read first. Every app
   * lists its grades from the first year, so this is index 2.
   */
  static final int FIRST_READ_FIRST_GRADE = 2;

  /** The grade's place in the app's school system, in catalogue order, or -1 if unsupported. */
  static int gradeIndex(String grade) {
    return AppProfile.GRADES.indexOf(grade);
  }

  private static List<String> strings(JSONArray entries) throws JSONException {
    List<String> values = new ArrayList<>();
    for (int i = 0; i < entries.length(); i++) {
      values.add(entries.getString(i));
    }
    return values;
  }

  static GameDefinition load(InputStream input, Context context) throws IOException, JSONException {
    return load(input, context.getAssets()::open, context.getResources(), null);
  }

  static GameDefinition load(
      InputStream input, AssetOpener assets, Resources texts, Map<Integer, JSONObject> vocabularies)
      throws IOException, JSONException {
    JSONObject data = readJson(input);
    Object rawVersion = data.getInt("schemaVersion") == 2 ? data.get("vocabularyVersion") : 1;
    if (!(rawVersion instanceof Integer) || !AppProfile.VOCABULARY_VERSIONS.contains(rawVersion)) {
      throw new JSONException("Unsupported vocabularyVersion");
    }
    int version = (Integer) rawVersion;
    JSONObject vocabulary = vocabularies != null ? vocabularies.get(version) : null;
    if (vocabulary == null) {
      try (InputStream stream = assets.open("classification-v" + version + ".json")) {
        vocabulary = readJson(stream);
      }
      if (vocabularies != null) {
        vocabularies.put(version, vocabulary);
      }
    }
    return new GameDefinition(data, vocabulary, texts);
  }

  private static String classification(
      JSONObject data,
      JSONObject vocabulary,
      int schema,
      String id,
      int revision,
      List<Classification> resolved,
      Resources texts)
      throws JSONException {
    JSONArray entries;
    if (schema == 1) {
      entries = vocabulary.getJSONObject("legacy").optJSONArray(id + "@" + revision);
      if (entries == null) return texts.getString(R.string.unclassified);
    } else {
      entries = data.getJSONArray("classification");
      if (entries.length() == 0) throw new JSONException("Classification needs a subject");
    }
    JSONObject subjects = vocabulary.getJSONObject("subjects");
    Set<String> seenSubjects = new HashSet<>();
    List<String> labels = new ArrayList<>();
    for (int i = 0; i < entries.length(); i++) {
      JSONObject entry = entries.getJSONObject(i);
      String subject = entry.getString("subject");
      if (!seenSubjects.add(subject) || !subjects.has(subject)) {
        throw new JSONException("Duplicate or unknown subject: " + subject);
      }
      JSONObject definition = subjects.getJSONObject(subject);
      JSONObject knownTopics = definition.getJSONObject("topics");
      JSONArray topics = entry.getJSONArray("topics");
      if (topics.length() == 0) throw new JSONException("Subject needs a topic: " + subject);
      Set<String> seenTopics = new HashSet<>();
      List<String> topicLabels = new ArrayList<>();
      List<String> topicIds = new ArrayList<>();
      for (int j = 0; j < topics.length(); j++) {
        String topic = topics.getString(j);
        if (!seenTopics.add(topic) || !knownTopics.has(topic)) {
          throw new JSONException("Duplicate or unknown topic: " + topic);
        }
        topicIds.add(topic);
        topicLabels.add(knownTopics.getString(topic));
      }
      resolved.add(
          new Classification(subject, topicIds, definition.getString("label"), topicLabels));
      labels.add(
          texts.getString(
              R.string.subject_topics,
              definition.getString("label"),
              TextUtils.join(texts.getString(R.string.topic_separator), topicLabels)));
    }
    return TextUtils.join(texts.getString(R.string.subject_separator), labels);
  }

  static JSONObject readJson(InputStream input) throws IOException, JSONException {
    ByteArrayOutputStream bytes = new ByteArrayOutputStream();
    byte[] buffer = new byte[4096];
    int count;
    while ((count = input.read(buffer)) != -1) {
      bytes.write(buffer, 0, count);
    }
    return new JSONObject(new String(bytes.toByteArray(), StandardCharsets.UTF_8));
  }
}
