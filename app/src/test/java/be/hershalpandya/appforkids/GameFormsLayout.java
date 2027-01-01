package be.hershalpandya.appforkids;

import static org.robolectric.Shadows.shadowOf;

import android.graphics.Bitmap;
import android.graphics.Canvas;
import android.graphics.Rect;
import android.os.Looper;
import android.text.Layout;
import android.view.View;
import android.view.ViewGroup;
import android.widget.TextView;
import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Deque;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Random;
import java.util.Set;
import java.util.function.Predicate;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

/**
 * Plays every form of every question of games through the real {@link MainActivity}, at the family
 * tablet's size with its system bars, and lists in words what does not fit.
 *
 * <p>A round shows one form of each question, drawn at random, so the emulator sees only some. Here
 * the draw is scripted: one round per form letter ({@code a} is the question itself, {@code b} its
 * first variation, and so on), each answering every question the way a child would, once wrongly
 * (the hint shows) and then rightly. A matching or sorting game plays each of its sets of pairs or
 * items the same way. Each state is checked for {@link LayoutChecks} faults and for the prompt,
 * every choice and the hint being whole on the first screen, above the navigation bar (a board may
 * scroll, as the app allows; its hint may not hide).
 *
 * <p>The 🔊 narrow the choices, so they must show. {@link #withClips} gives every text of a game a
 * clip key when it has none, and {@link ShadowSpeakersAlwaysReady} makes each key playable, as it
 * will be after recording. Only choices that a recorded question leaves silent on purpose stay so.
 */
final class GameFormsLayout {
  /** A time such as « 7 h 30 », « 7h30 » or « 7:30 », with any kind of space around the h. */
  private static final Pattern TIME =
      Pattern.compile("\\d{1,2}(?::|[ \u00A0\u202F]?[hH][ \u00A0\u202F]?)\\d{2}");

  /** One thing wrong in one state of one form of one question. */
  record Fault(String game, int number, String form, String state, String text) {
    /** What a line of known-layout-faults.txt starts with. */
    String key() {
      return game + " " + number + " " + form + " " + state;
    }

    @Override
    public String toString() {
      return key() + ": " + text;
    }
  }

  /** The system property naming a folder to save a screenshot of each fault in. */
  static final String SHOTS = "appforkids.layoutShots";

  /** The role of a choice that has no 🔊 on purpose. */
  private static final String SILENT_CHOICE = "silent choice";

  /** A text that must be whole on the first screen, and what it is called in a fault. */
  private record Req(String role, String text, boolean unitRule, String speakerText) {
    Req(String role, String text, boolean unitRule) {
      this(role, text, unitRule, text);
    }
  }

  /** Everything seen of one form: how many states, which choices wrap and how many faults. */
  private static final class FormRecord {
    final String game;
    final int number;
    final String form;
    int states;
    int faults;
    final Set<String> wraps = new LinkedHashSet<>();

    FormRecord(String game, int number, String form) {
      this.game = game;
      this.number = number;
      this.form = form;
    }
  }

  /** The games a run loaded, and what was wrong with the files that did not load. */
  record Loaded(List<GameDefinition> games, List<Fault> failures) {}

  /**
   * Answers each {@code nextInt} with the next scripted value, so a round asks the forms wanted.
   */
  private static final class Scripted extends Random {
    private final Deque<Integer> draws;

    Scripted(List<Integer> draws) {
      super(0);
      this.draws = new ArrayDeque<>(draws);
    }

    @Override
    public int nextInt(int bound) {
      if (draws.isEmpty()) return 0;
      int draw = draws.removeFirst();
      if (draw >= bound) throw new AssertionError("Scripted draw " + draw + " outside " + bound);
      return draw;
    }
  }

  private final MainActivity activity;
  private final List<Fault> faults = new ArrayList<>();
  private final Set<String> seen = new LinkedHashSet<>();
  private final Map<String, FormRecord> forms = new LinkedHashMap<>();
  private final List<String> notes = new ArrayList<>();
  private int games;
  private int states;
  private int speakersSeen;
  private int textsWithoutSpeaker;

  GameFormsLayout(MainActivity activity) {
    this.activity = activity;
  }

  List<Fault> faults() {
    return faults;
  }

  List<String> notes() {
    return notes;
  }

  int gamesChecked() {
    return games;
  }

  int formsChecked() {
    return forms.size();
  }

  int statesChecked() {
    return states;
  }

  /** How many of the texts asked for had their 🔊 beside them, and how many had none. */
  int speakersSeen() {
    return speakersSeen;
  }

  int textsWithoutSpeaker() {
    return textsWithoutSpeaker;
  }

  // Loading the games.

  /** The bundled catalogue, every text given a clip key. */
  static Loaded loadCatalogue(MainActivity activity) {
    List<GameDefinition> loaded = new ArrayList<>();
    List<Fault> failures = new ArrayList<>();
    try (InputStream input = activity.getAssets().open("games/catalogue.json")) {
      JSONArray names = GameDefinition.readJson(input).getJSONArray("games");
      for (int i = 0; i < names.length(); i++) {
        String name = names.getString(i);
        try (InputStream file = activity.getAssets().open("games/" + name)) {
          loaded.add(load(activity, file));
        } catch (IOException | JSONException error) {
          failures.add(loadFailure(name, error));
        }
      }
    } catch (IOException | JSONException error) {
      failures.add(loadFailure("games/catalogue.json", error));
    }
    return new Loaded(loaded, failures);
  }

  /** The definition files at these absolute paths, every text given a clip key. */
  static Loaded loadFiles(MainActivity activity, List<String> paths) {
    List<GameDefinition> loaded = new ArrayList<>();
    List<Fault> failures = new ArrayList<>();
    for (String path : paths) {
      Path file = Path.of(path);
      if (!file.isAbsolute()) {
        failures.add(loadFailure(path, new IOException("the path must be absolute")));
      } else if (!Files.isRegularFile(file)) {
        failures.add(loadFailure(path, new IOException("no such file")));
      } else {
        try (InputStream input = Files.newInputStream(file)) {
          loaded.add(load(activity, input));
        } catch (IOException | JSONException error) {
          failures.add(loadFailure(path, error));
        }
      }
    }
    return new Loaded(loaded, failures);
  }

  private static Fault loadFailure(String name, Exception error) {
    return new Fault(name, 0, "a", "load", "cannot load: " + error.getMessage());
  }

  /** Games of the first schema seen by {@link #load}: they cannot have clips, so no 🔊. */
  private static final Set<String> FIRST_SCHEMA = new LinkedHashSet<>();

  static GameDefinition load(MainActivity activity, InputStream input)
      throws IOException, JSONException {
    JSONObject json = withClips(GameDefinition.readJson(input));
    if (json.optInt("schemaVersion") != 2) FIRST_SCHEMA.add(json.optString("id"));
    byte[] bytes = json.toString().getBytes(StandardCharsets.UTF_8);
    return GameDefinition.load(new ByteArrayInputStream(bytes), activity);
  }

  /**
   * Gives every text of a game that has no clip key one, as recording will. A game of the first
   * schema cannot have clips, so its speakers cannot be shown.
   */
  static JSONObject withClips(JSONObject game) throws JSONException {
    if (game.optInt("schemaVersion") != 2) return game;
    String id = game.getString("id");
    force(game, id, "game", "completionMessage", "workedExample");
    switch (game.getString("type")) {
      case "tap-to-choose":
        JSONArray questions = game.getJSONArray("questions");
        for (int i = 0; i < questions.length(); i++) {
          forceQuestion(questions.getJSONObject(i), id, "q" + (i + 1));
        }
        break;
      case "matching":
        forcePairs(game.getJSONArray("pairs"), id, "p");
        JSONArray pairSets = game.optJSONArray("pairVariations");
        for (int k = 0; pairSets != null && k < pairSets.length(); k++) {
          forcePairs(pairSets.getJSONArray(k), id, "pv" + (k + 1) + "-");
        }
        break;
      case "sorting":
        JSONArray baskets = game.getJSONArray("baskets");
        for (int i = 0; i < baskets.length(); i++) {
          force(baskets.getJSONObject(i), id, "b" + (i + 1), "label");
        }
        forceItems(game.getJSONArray("items"), id, "i");
        JSONArray itemSets = game.optJSONArray("itemVariations");
        for (int k = 0; itemSets != null && k < itemSets.length(); k++) {
          forceItems(itemSets.getJSONArray(k), id, "iv" + (k + 1) + "-");
        }
        break;
      default:
        break;
    }
    return game;
  }

  private static void forceQuestion(JSONObject question, String id, String tag)
      throws JSONException {
    List<String> roles = new ArrayList<>(List.of("prompt", "correctFeedback", "retryFeedback"));
    int choices = question.getJSONArray("choices").length();
    if (!silentChoices(question, choices)) {
      for (int i = 1; i <= choices; i++) roles.add("choice-" + i);
    }
    force(question, id, tag, roles.toArray(new String[0]));
    JSONArray variations = question.optJSONArray("variations");
    for (int k = 0; variations != null && k < variations.length(); k++) {
      forceQuestion(variations.getJSONObject(k), id, tag + "v" + (k + 1));
    }
  }

  /**
   * Whether the choices of a recorded question are silent on purpose: its prompt has a clip and
   * none of them does. They then stand side by side in narrow tiles, not in a column with their 🔊.
   */
  private static boolean silentChoices(JSONObject question, int choices) throws JSONException {
    JSONObject presentation = question.optJSONObject("presentation");
    if (presentation == null || !hasClip(presentation, "prompt")) return false;
    for (int i = 1; i <= choices; i++) if (hasClip(presentation, "choice-" + i)) return false;
    return true;
  }

  private static boolean hasClip(JSONObject presentation, String role) {
    JSONObject entry = presentation.optJSONObject(role);
    return entry != null && entry.has("clip");
  }

  private static void forcePairs(JSONArray pairs, String id, String tag) throws JSONException {
    for (int i = 0; i < pairs.length(); i++) {
      force(
          pairs.getJSONObject(i),
          id,
          tag + (i + 1),
          "left",
          "right",
          "correctFeedback",
          "retryFeedback");
    }
  }

  private static void forceItems(JSONArray items, String id, String tag) throws JSONException {
    for (int i = 0; i < items.length(); i++) {
      force(items.getJSONObject(i), id, tag + (i + 1), "text", "correctFeedback", "retryFeedback");
    }
  }

  private static void force(JSONObject owner, String id, String tag, String... roles)
      throws JSONException {
    JSONObject presentation =
        owner.has("presentation") ? owner.getJSONObject("presentation") : new JSONObject();
    for (String role : roles) {
      JSONObject entry =
          presentation.has(role) ? presentation.getJSONObject(role) : new JSONObject();
      if (!entry.has("clip")) {
        entry.put("clip", "game-" + id + "-forced-" + tag + "-" + role.toLowerCase());
      }
      presentation.put(role, entry);
    }
    owner.put("presentation", presentation);
  }

  // Playing the forms.

  /** Plays and checks every form of every question of {@code game}. */
  void check(GameDefinition game) {
    games++;
    if (FIRST_SCHEMA.contains(game.id)) {
      notes.add(
          game.id
              + ": first schema, so no clip key and no 🔊 can be given; its texts are checked"
              + " without the buttons that would narrow the choices");
    }
    checkPicturesAreBundled(game);
    activity.openGame(game);
    String where = "instructions";
    try {
      List<Req> instructions = new ArrayList<>();
      instructions.add(new Req("title", game.title, false));
      instructions.add(new Req("instructions", game.instructions, false));
      instructions.add(new Req("worked example", game.workedExample, false));
      if (game.story != null) instructions.add(new Req("story", game.story.intro(), false));
      instructions.add(new Req("button", activity.getString(R.string.play), false));
      verify(game, 0, 0, "instructions", instructions);
      where = "round";
      switch (game.type) {
        case MATCHING:
          for (int f = 0; f < game.pairForms.size(); f++) playMatching(game, f);
          break;
        case SORTING:
          for (int f = 0; f < game.itemForms.size(); f++) playSorting(game, f);
          break;
        default:
          int rounds = 1;
          for (GameDefinition.Question q : game.questions) {
            rounds = Math.max(rounds, q.forms().size());
          }
          for (int f = 0; f < rounds; f++) playQuestions(game, f);
          break;
      }
    } catch (RuntimeException | AssertionError error) {
      fault(
          record(game.id, 0, 0),
          where,
          "the check could not go on: " + error.getClass().getSimpleName() + ": " + error);
    } finally {
      activity.show(Screen.CATALOGUE);
    }
  }

  private void playQuestions(GameDefinition game, int f) {
    List<Integer> script = new ArrayList<>();
    if (game.shuffled) {
      for (int i = game.questions.size() - 1; i > 0; i--) script.add(0);
    }
    for (GameDefinition.Question q : game.questions) {
      int count = q.forms().size();
      if (count > 1) script.add(f < count ? f : 0);
    }
    GameRound.shuffler = new Scripted(script);
    activity.startRound();
    GameRound round = (GameRound) activity.round();
    boolean displayed = true;
    for (; ; ) {
      int slot = round.sourceIndex();
      int variant = round.variants().get(slot);
      GameDefinition.Question question = round.question();
      if (variant != f) {
        // This question has no such form: answer it in the model and draw nothing.
        round.answer(question.answer);
        if (round.isLastQuestion()) return;
        round.advanceToNextQuestion();
        displayed = false;
        continue;
      }
      if (!displayed) activity.show(Screen.ROUND);
      displayed = true;
      int number = slot + 1;
      List<Req> asked = new ArrayList<>();
      asked.add(new Req("prompt", question.prompt, false));
      for (int i = 0; i < question.choices.size(); i++) {
        boolean silent = question.choicePresentation(i).clip() == null;
        asked.add(new Req(silent ? SILENT_CHOICE : "choice", question.choices.get(i), true));
      }
      verify(game, number, f, "question", asked);
      String wrong = null;
      for (String choice : question.choices) {
        if (!choice.equals(question.answer)) {
          wrong = choice;
          break;
        }
      }
      if (wrong != null) {
        tap(wrong);
        List<Req> hinted = new ArrayList<>(asked);
        hinted.add(new Req("hint", question.retryFeedback, false));
        verify(game, number, f, "wrong", hinted);
      }
      tap(question.answer);
      boolean last = round.isLastQuestion();
      List<Req> right = new ArrayList<>();
      right.add(new Req("prompt", expectedCompletedPrompt(question), false, question.prompt));
      right.add(new Req("hint", question.correctFeedback, false));
      String onward = activity.getString(last ? R.string.finish : R.string.next);
      right.add(new Req("button", onward, false));
      verify(game, number, f, "right", right);
      if (last) {
        if (f == 0) {
          tap(onward);
          verifyEnd(game);
        }
        return;
      }
      tap(onward);
    }
  }

  /** Independently fills the first blank marker in {@code question.prompt} for layout checks. */
  private static String expectedCompletedPrompt(GameDefinition.Question question) {
    java.util.regex.Matcher matcher =
        java.util.regex.Pattern.compile("_{2,}|…|\\.{3}").matcher(question.prompt);
    if (!matcher.find()) return question.prompt;
    return question.prompt.substring(0, matcher.start())
        + question.answer
        + question.prompt.substring(matcher.end());
  }

  private void playMatching(GameDefinition game, int f) {
    GameRound.shuffler = new Scripted(game.pairForms.size() > 1 ? List.of(f) : List.of());
    activity.startRound();
    BoardRound round = (BoardRound) activity.round();
    if (round.variant() != f) throw new AssertionError("Round asked set " + round.variant());
    List<GameDefinition.Pair> pairs = round.pairs();
    // Every pair's hint, each with a wrong word chosen, before anything is matched.
    for (int i = 0; i < pairs.size(); i++) {
      GameDefinition.Pair pair = pairs.get(i);
      tap(pair.left, false);
      verify(game, i + 1, f, "chosen", List.of());
      String wrong = null;
      for (int j = 0; j < pairs.size() && wrong == null; j++) {
        if (j != i && !pairs.get(j).right.equals(pair.right)) wrong = pairs.get(j).right;
      }
      if (wrong == null) continue;
      tap(wrong, true);
      verify(game, i + 1, f, "wrong", List.of(new Req("hint", pair.retryFeedback, false)));
    }
    for (int i = 0; i < pairs.size(); i++) {
      GameDefinition.Pair pair = pairs.get(i);
      tap(pair.left, false);
      tap(pair.right, true);
      verify(game, i + 1, f, "right", List.of(new Req("hint", pair.correctFeedback, false)));
    }
    String finish = activity.getString(R.string.finish);
    verify(game, pairs.size(), f, "done", List.of(new Req("button", finish, false)));
    if (f == 0) {
      tap(finish);
      verifyEnd(game);
    }
  }

  private void playSorting(GameDefinition game, int f) {
    GameRound.shuffler = new Scripted(game.itemForms.size() > 1 ? List.of(f) : List.of());
    activity.startRound();
    BoardRound round = (BoardRound) activity.round();
    if (round.variant() != f) throw new AssertionError("Round asked set " + round.variant());
    List<GameDefinition.Item> items = round.items();
    for (int i = 0; i < items.size(); i++) {
      GameDefinition.Item item = items.get(i);
      tap(item.text, false);
      verify(game, i + 1, f, "chosen", List.of());
      int other = item.basket == 0 ? 1 : 0;
      tap(game.baskets.get(other).label, false);
      verify(game, i + 1, f, "wrong", List.of(new Req("hint", item.retryFeedback, false)));
    }
    for (int i = 0; i < items.size(); i++) {
      GameDefinition.Item item = items.get(i);
      tap(item.text, false);
      tap(game.baskets.get(item.basket).label, false);
      verify(game, i + 1, f, "right", List.of(new Req("hint", item.correctFeedback, false)));
    }
    String finish = activity.getString(R.string.finish);
    verify(game, items.size(), f, "done", List.of(new Req("button", finish, false)));
    if (f == 0) {
      tap(finish);
      verifyEnd(game);
    }
  }

  private void verifyEnd(GameDefinition game) {
    List<Req> end = new ArrayList<>();
    end.add(new Req("completion message", game.completionMessage, false));
    if (game.story != null) end.add(new Req("story", game.story.ending(), false));
    end.add(new Req("button", activity.getString(R.string.replay), false));
    end.add(new Req("button", activity.getString(R.string.back_to_catalogue), false));
    verify(game, 0, 0, "end", end);
  }

  // Looking at a screen.

  private void verify(
      GameDefinition game, int number, int variant, String state, List<Req> required) {
    idle();
    hidePreviewNote();
    states++;
    FormRecord record = record(game.id, number, variant);
    record.states++;
    View screen = activity.getWindow().getDecorView();
    for (String problem : LayoutChecks.problems(screen, screen)) fault(record, state, problem);
    Rect firstScreen = firstScreen();
    for (Req req : required) {
      TextView view = textView(screen, req.text);
      String name = req.role + " « " + req.text + " »";
      if (view == null) {
        fault(record, state, name + " is not on screen");
        continue;
      }
      Rect visible = new Rect();
      if (!view.getGlobalVisibleRect(visible)) {
        fault(record, state, name + " is not visible without scrolling");
      } else if (visible.width() < view.getWidth()
          || visible.height() < view.getHeight()
          || !firstScreen.contains(visible)) {
        fault(
            record,
            state,
            name
                + " is not fully visible above the navigation bar: visible "
                + visible
                + ", first screen "
                + firstScreen);
      }
      if (hasSpeaker(screen, req.speakerText)) {
        speakersSeen++;
      } else if (req.role.equals(SILENT_CHOICE)) {
        textsWithoutSpeaker++;
      } else if (FIRST_SCHEMA.contains(game.id)) {
        // A first-schema game cannot carry clip keys, so no 🔊 can be forced for it.
        textsWithoutSpeaker++;
      } else {
        textsWithoutSpeaker++;
        fault(record, state, name + " has no 🔊, so the choices it narrows are not checked");
      }
      examineLines(record, state, req, view);
    }
  }

  /**
   * The debug build shows « Aperçu du brouillon » above every screen; the family's app does not.
   * Hides it, so the room left for the game is the installed app's, whichever build runs.
   */
  private void hidePreviewNote() {
    if (!BuildConfig.PREVIEW) return;
    List<View> notes = new ArrayList<>();
    String preview = activity.getString(R.string.preview_draft);
    collect(
        activity.getWindow().getDecorView(),
        view -> view instanceof TextView text && preview.equals(text.getText().toString()),
        notes);
    for (View note : notes) note.setVisibility(View.GONE);
    idle();
  }

  private boolean hasSpeaker(View screen, String text) {
    String name = activity.getString(R.string.listen_to, text);
    List<View> found = new ArrayList<>();
    collect(
        screen,
        view ->
            view.isClickable()
                && view.getContentDescription() != null
                && name.equals(view.getContentDescription().toString()),
        found);
    return !found.isEmpty();
  }

  private void examineLines(FormRecord record, String state, Req req, TextView view) {
    Layout layout = view.getLayout();
    if (layout == null || layout.getLineCount() < 2) return;
    String text = layout.getText().toString();
    List<String> lines = new ArrayList<>();
    for (int i = 0; i < layout.getLineCount(); i++) {
      lines.add(text.substring(layout.getLineStart(i), layout.getLineEnd(i)).trim());
    }
    if (req.role.endsWith("choice")) {
      record.wraps.add("choice « " + req.text + " » on " + lines.size() + " lines: " + lines);
    } else {
      record.wraps.add(req.role + " on " + lines.size() + " lines");
    }
    int[] ends = new int[layout.getLineCount()];
    for (int i = 0; i < ends.length; i++) ends[i] = layout.getLineEnd(i);
    for (String broken : lineBreakFaults(text, ends, req.unitRule)) {
      fault(record, state, req.role + " " + broken + ": " + lines);
    }
  }

  /**
   * What is wrong with where a text's lines break: a break inside a time such as « 7 h 30 » or «
   * 7:30 », and with {@code unitRule} a break at an ordinary space between a digit and the word
   * after it. {@code lineEnds} are the offsets where each line ends, the last one the text's
   * length. Spaces that do not break, such as a no-break space, never fire.
   */
  static List<String> lineBreakFaults(String text, int[] lineEnds, boolean unitRule) {
    List<String> found = new ArrayList<>();
    for (int i = 0; i < lineEnds.length - 1; i++) {
      int at = lineEnds[i];
      if (at <= 0 || at >= text.length()) continue;
      Matcher time = TIME.matcher(text);
      while (time.find()) {
        if (time.start() < at && at < time.end()) {
          found.add("breaks a line inside the time « " + time.group() + " »");
        }
      }
      if (unitRule && text.charAt(at - 1) == ' ') {
        int end = at - 1;
        while (end > 0 && text.charAt(end - 1) == ' ') end--;
        if (end > 0
            && Character.isDigit(text.charAt(end - 1))
            && Character.isLetter(text.charAt(at))) {
          found.add("splits a number from its unit across two lines");
        }
      }
    }
    return found;
  }

  /** The screen's visible area clear of the system bars, which a child sees without scrolling. */
  private Rect firstScreen() {
    ViewGroup content = activity.findViewById(android.R.id.content);
    View scroll = content.getChildAt(0);
    Rect area = new Rect();
    scroll.getGlobalVisibleRect(area);
    area.top += scroll.getPaddingTop();
    area.bottom -= scroll.getPaddingBottom();
    area.left += scroll.getPaddingLeft();
    area.right -= scroll.getPaddingRight();
    return area;
  }

  private FormRecord record(String game, int number, int variant) {
    String form = String.valueOf((char) ('a' + variant));
    return forms.computeIfAbsent(
        game + " " + number + " " + form, key -> new FormRecord(game, number, form));
  }

  private void fault(FormRecord record, String state, String text) {
    Fault fault = new Fault(record.game, record.number, record.form, state, text);
    if (seen.add(fault.toString())) {
      faults.add(fault);
      record.faults++;
      photograph(fault);
    }
  }

  /** With {@value #SHOTS} set to a folder, saves what the screen shows at each fault there. */
  private void photograph(Fault fault) {
    String folder = System.getProperty(SHOTS, "");
    if (folder.isEmpty()) return;
    View screen = activity.getWindow().getDecorView();
    Bitmap picture =
        Bitmap.createBitmap(screen.getWidth(), screen.getHeight(), Bitmap.Config.ARGB_8888);
    screen.draw(new Canvas(picture));
    Path file =
        Path.of(
            folder,
            fault.game() + "-" + fault.number() + fault.form() + "-" + fault.state() + ".png");
    try {
      Files.createDirectories(file.getParent());
      try (OutputStream out = Files.newOutputStream(file)) {
        picture.compress(Bitmap.CompressFormat.PNG, 100, out);
      }
    } catch (IOException error) {
      notes.add("Could not save " + file + ": " + error.getMessage());
    }
  }

  private void fault(String game, String state, String text) {
    fault(record(game, 0, 0), state, text);
  }

  private void checkPicturesAreBundled(GameDefinition game) {
    List<GameDefinition.GamePicture> pictures = new ArrayList<>();
    pictures.add(game.picture);
    for (GameDefinition.Question q : game.questions) {
      for (GameDefinition.Question form : q.forms()) pictures.add(form.picture);
    }
    for (GameDefinition.Basket basket : game.baskets) pictures.add(basket.picture);
    Set<String> missing = new LinkedHashSet<>();
    for (GameDefinition.GamePicture picture : pictures) {
      if (picture == null) continue;
      try (InputStream ignored = activity.getAssets().open(picture.path())) {
        // Present.
      } catch (IOException error) {
        missing.add(picture.path());
      }
    }
    for (String path : missing) {
      fault(
          record(game.id, 0, 0),
          "load",
          "picture " + path + " is not bundled, so the space it takes is not checked");
    }
  }

  // Driving the screen.

  private void tap(String label) {
    tap(label, false);
  }

  /** Taps the first, or with {@code last} the last, enabled control labelled {@code label}. */
  private void tap(String label, boolean last) {
    idle();
    List<View> found = new ArrayList<>();
    collect(
        activity.getWindow().getDecorView(),
        view ->
            view instanceof TextView
                && view.isClickable()
                && view.isEnabled()
                && label.equals(((TextView) view).getText().toString()),
        found);
    if (found.isEmpty()) {
      throw new AssertionError("No control « " + label + " » to tap on screen");
    }
    (last ? found.get(found.size() - 1) : found.get(0)).performClick();
    idle();
  }

  private static TextView textView(View root, String text) {
    List<View> found = new ArrayList<>();
    collect(
        root,
        view -> view instanceof TextView && text.equals(((TextView) view).getText().toString()),
        found);
    return found.isEmpty() ? null : (TextView) found.get(0);
  }

  private static void collect(View view, Predicate<View> match, List<View> found) {
    if (!view.isShown()) return;
    if (match.test(view)) found.add(view);
    if (view instanceof ViewGroup group) {
      for (int i = 0; i < group.getChildCount(); i++) collect(group.getChildAt(i), match, found);
    }
  }

  private static void idle() {
    shadowOf(Looper.getMainLooper()).idle();
  }

  // The report.

  /** One line for each form checked, then the faults and notes. */
  String report(String title) {
    StringBuilder out = new StringBuilder(title).append('\n');
    out.append(games)
        .append(" games, ")
        .append(forms.size())
        .append(" forms, ")
        .append(states)
        .append(" states checked (")
        .append(speakersSeen)
        .append(" texts with their 🔊, ")
        .append(textsWithoutSpeaker)
        .append(" without), ")
        .append(faults.size())
        .append(" faults\n\n");
    for (FormRecord record : forms.values()) {
      out.append(record.game)
          .append(' ')
          .append(record.number)
          .append(' ')
          .append(record.form)
          .append(": ")
          .append(record.states)
          .append(" states, ")
          .append(record.faults)
          .append(" faults\n");
      for (String wrap : record.wraps) out.append("    wraps: ").append(wrap).append('\n');
    }
    out.append("\nFaults\n");
    for (Fault fault : faults) out.append(fault).append('\n');
    out.append("\nNotes\n");
    for (String note : notes) out.append(note).append('\n');
    return out.toString();
  }
}
