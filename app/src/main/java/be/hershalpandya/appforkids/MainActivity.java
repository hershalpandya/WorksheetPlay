package be.hershalpandya.appforkids;

import android.annotation.SuppressLint;
import android.app.Activity;
import android.app.AlertDialog;
import android.content.ActivityNotFoundException;
import android.content.Context;
import android.content.Intent;
import android.content.res.Configuration;
import android.graphics.Color;
import android.graphics.Typeface;
import android.graphics.drawable.Drawable;
import android.graphics.drawable.GradientDrawable;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.SystemClock;
import android.text.InputType;
import android.util.Log;
import android.util.TypedValue;
import android.view.Gravity;
import android.view.MotionEvent;
import android.view.View;
import android.view.WindowManager;
import android.widget.Button;
import android.widget.EditText;
import android.widget.FrameLayout;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.Switch;
import android.widget.TextView;
import androidx.core.graphics.Insets;
import androidx.core.util.Function;
import androidx.core.view.ViewCompat;
import androidx.core.view.WindowCompat;
import androidx.core.view.WindowInsetsCompat;
import androidx.core.view.WindowInsetsControllerCompat;
import be.hershalpandya.appforkids.CatalogueFilter.Facet;
import java.io.File;
import java.io.IOException;
import java.io.InputStream;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Random;
import org.json.JSONException;
import org.json.JSONObject;

public final class MainActivity extends Activity {

  /**
   * From the third school year (P3, Leerjaar 3, Class 3) a game's 🔊 buttons wait a moment, so the
   * child tries reading first. Every app lists its grades from the first year, so this is index 2.
   */
  private static final int FIRST_READ_FIRST_GRADE = 2;

  /** The app's colours ({@link Look}). */
  private final Look.Palette c = Look.COLORS;

  private Pictures pictures;

  private Views views;

  private enum Screen {
    CHOOSER,
    PARENTS,
    HOME,
    CATALOGUE,
    FILTERS,
    FILTER_YEAR,
    FILTER_SUBJECT,
    FILTER_TOPIC,
    INSTRUCTIONS,
    ROUND,
    COMPLETE;

    /** A screen of one game, from its instructions to its end. */
    boolean isGame() {
      return this == INSTRUCTIONS || this == ROUND || this == COMPLETE;
    }

    /** Where Back goes from here; null leaves the app. The chooser also lets go of the child. */
    Screen back() {
      switch (this) {
        case CHOOSER:
          return null;
        case PARENTS:
        case HOME:
        case CATALOGUE:
          return CHOOSER;
        case FILTER_YEAR:
        case FILTER_SUBJECT:
        case FILTER_TOPIC:
          return FILTERS;
        default:
          return CATALOGUE;
      }
    }
  }

  private List<GameDefinition> games;
  private GameDefinition.Archives archives;
  private String previewMessage;
  private Screen screen = Screen.CATALOGUE;
  private CatalogueFilter filter = CatalogueFilter.ALL;
  private GameDefinition game;
  private Round round;
  private final PlayTimer timer = new PlayTimer();
  private ScrollView scroll;
  private LocalData localData;
  private ReadAloudPlayer readAloud;
  private ReadAloudSpeakers speakers;
  private LocalData.Child selectedChild;

  /**
   * True only while a screen is drawn right after the child's own answer or finish, so the snail
   * cheers then and stays still when the same screen is rebuilt, as after a rotation (#221).
   */
  private boolean cheerEarned;

  /** Replaced by screenshot tests so the parent check asks a known question. */
  static Random parentQuestions = new Random();

  /** Replaced by tests to simulate a preferences write failure. */
  static Function<MainActivity, LocalData> localDataFactory = LocalData::open;

  private ParentQuestion parentQuestion;

  /** The registered back callback on Android 13 and later; null while Back leaves the app. */
  private Object backCallback;

  private AlertDialog activeDialog;
  private boolean paused;
  private boolean pendingSaveFailureDialog;

  @Override
  // Language splitting is disabled in the bundle: the profile's locale is always installed.
  @SuppressLint("AppBundleLocaleChanges")
  protected void attachBaseContext(Context base) {
    Locale locale = Locale.forLanguageTag(AppProfile.LOCALE);
    Configuration configuration = new Configuration(base.getResources().getConfiguration());
    configuration.setLocale(locale);
    super.attachBaseContext(base.createConfigurationContext(configuration));
  }

  @Override
  protected void onCreate(Bundle savedState) {
    super.onCreate(savedState);
    readAloud = new ReadAloudPlayer(this);
    pictures = new Pictures(getAssets());
    views = new Views(this, c, pictures);
    speakers =
        new ReadAloudSpeakers(
            readAloud,
            views.readAloudRing(),
            views.readAloudBand(),
            views::placeSpeaker,
            views.dp(4));
    localData = localDataFactory.apply(this);
    configureSystemBars();
    try {
      games = GameDefinition.loadCatalogue(this);
      archives = GameDefinition.loadArchives(this);
    } catch (IOException | JSONException error) {
      Log.e("AppForKids", "Could not open the bundled catalogue", error);
      views.heading(page(Width.READING), getString(R.string.games_unavailable), 28);
      return;
    }

    loadWorksheetPreview();
    if (!BuildConfig.PREVIEW) {
      localData.loadChildren();
      localData.dropStaleProgress(currentRevisions(), archives);
      screen = Screen.CHOOSER;
    }
    if (savedState != null) {
      pendingSaveFailureDialog = savedState.getBoolean("pendingSaveFailureDialog", false);
      if (BuildConfig.PREVIEW) {
        restoreScreen(savedState);
      } else if (getLastNonConfigurationInstance() != null) {
        String childId = savedState.getString("childId");
        for (LocalData.Child child : localData.children()) {
          if (child.id.equals(childId)) selectedChild = child;
        }
        if (!localData.profilesDamaged()
            && (selectedChild != null
                || Screen.CHOOSER.name().equals(savedState.getString("screen"))
                || Screen.PARENTS.name().equals(savedState.getString("screen")))) {
          restoreScreen(savedState);
        }
      }
    }
    resumeTimer();
    startSpeakerScreen();
    render();
  }

  /** After a rotation the round comes back from its saved place, so the time does too. */
  private void resumeTimer() {
    ExerciseProgress saved =
        selectedChild != null && game != null ? localData.progress(selectedChild, game.id) : null;
    timer.reset(saved != null && saved.revision == game.revision ? saved.seconds : 0);
  }

  private Map<String, Integer> currentRevisions() {
    Map<String, Integer> revisions = new HashMap<>();
    for (GameDefinition entry : games) revisions.put(entry.id, entry.revision);
    return revisions;
  }

  private GameDefinition currentGame(String id) {
    for (GameDefinition entry : games) if (entry.id.equals(id)) return entry;
    return null;
  }

  private GameDefinition roundDefinition(GameDefinition current, ExerciseProgress saved) {
    if (saved == null || saved.revision == current.revision || BuildConfig.PREVIEW) return current;
    return archives.get(current.id, saved.revision);
  }

  private Round resumeRound(GameDefinition current, ExerciseProgress saved) {
    GameDefinition definition = roundDefinition(current, saved);
    return definition == null ? null : Round.resume(definition, saved);
  }

  @Override
  public Object onRetainNonConfigurationInstance() {
    // A configuration change can resume the round, but a fresh process starts at the chooser.
    return Boolean.TRUE;
  }

  private void restoreScreen(Bundle state) {
    screen = Screen.valueOf(state.getString("screen", Screen.CATALOGUE.name()));
    filter = CatalogueFilter.restore(state::getString);
    if (!screen.isGame()) return;

    game = currentGame(state.getString("game"));
    if (game == null) {
      screen = Screen.CATALOGUE;
      return;
    }
    if (screen == Screen.INSTRUCTIONS) return;

    // The round comes back from the same saved place a child resumes from the catalogue.
    ExerciseProgress saved = savedRound(state.getString("round"));
    GameDefinition definition = roundDefinition(game, saved);
    round = definition == null ? null : Round.resume(definition, saved);
    if (round == null || (screen == Screen.COMPLETE && !round.isComplete())) {
      screen = Screen.INSTRUCTIONS;
    } else {
      game = definition;
    }
  }

  private static ExerciseProgress savedRound(String saved) {
    if (saved == null) return null;
    try {
      return ExerciseProgress.fromJson(new JSONObject(saved));
    } catch (JSONException error) {
      return null;
    }
  }

  @Override
  protected void onSaveInstanceState(Bundle state) {
    super.onSaveInstanceState(state);
    state.putString("screen", screen.name());
    if (selectedChild != null) state.putString("childId", selectedChild.id);
    for (Map.Entry<String, String> choice : filter.saved().entrySet()) {
      state.putString(choice.getKey(), choice.getValue());
    }
    if (game != null) state.putString("game", game.id);
    if (round != null) {
      try {
        state.putString("round", round.progress().toJson().toString());
      } catch (JSONException error) {
        Log.e("AppForKids", "Could not keep the round's place", error);
      }
    }
    if (pendingSaveFailureDialog) state.putBoolean("pendingSaveFailureDialog", true);
  }

  /** Where Back goes from the current screen; null leaves the app. */
  private Screen backTarget() {
    // The preview has no children, so its catalogue is the first screen.
    return BuildConfig.PREVIEW && screen == Screen.CATALOGUE ? null : screen.back();
  }

  private void goBack() {
    Screen back = backTarget();
    if (back == Screen.CHOOSER) changeChild();
    else if (back != null) show(back);
  }

  /**
   * Android 13 and later deliver Back to a registered callback, and from Android 16 no longer call
   * {@link #onBackPressed()} for it. The app holds the callback only while Back stays inside it, so
   * at the first screen the system leaves the app with its own animation (#205).
   */
  private void updateBackCallback() {
    if (Build.VERSION.SDK_INT < 33) return;
    boolean wanted = backTarget() != null;
    if (wanted == (backCallback != null)) return;
    if (wanted) backCallback = SystemBack.register(this, this::goBack);
    else {
      SystemBack.unregister(this, backCallback);
      backCallback = null;
    }
  }

  /** Back before Android 13, which has no back callbacks. */
  @Override
  @SuppressWarnings("deprecation")
  // Android 13 and later take Back through updateBackCallback() instead.
  @SuppressLint("GestureBackNavigation")
  public void onBackPressed() {
    if (backTarget() == null) super.onBackPressed();
    else goBack();
  }

  private void loadWorksheetPreview() {
    if (!BuildConfig.PREVIEW) {
      return;
    }

    previewMessage = getString(R.string.preview_draft);
    String token = getIntent().getStringExtra("worksheetPreviewToken");
    if (token != null && !token.matches("[a-zA-Z0-9]{6,32}")) {
      previewMessage = getString(R.string.preview_draft_failed);
      return;
    }
    String filename = token == null ? "worksheet-draft.json" : "worksheet-draft-" + token + ".json";
    File draft = getFileStreamPath(filename);
    if (!draft.exists()) {
      return;
    }

    try (InputStream input = openFileInput(draft.getName())) {
      GameDefinition candidate = GameDefinition.load(input, this);
      if (token != null) {
        try (java.io.FileOutputStream acknowledgment =
            openFileOutput("worksheet-loaded-" + token, MODE_PRIVATE)) {
          acknowledgment.write(1);
        }
      }
      for (int index = 0; index < games.size(); index++) {
        if (games.get(index).id.equals(candidate.id)) {
          games.set(index, candidate);
          return;
        }
      }
      games.add(candidate);
    } catch (IOException | JSONException error) {
      previewMessage = getString(R.string.preview_draft_failed);
    }
  }

  /**
   * Draws behind the system bars on every supported Android version, as Android 15 requires, so
   * each screen gets the same insets from {@link #page(Width)}.
   */
  private void configureSystemBars() {
    android.view.Window window = getWindow();
    WindowCompat.setDecorFitsSystemWindows(window, false);
    window.setStatusBarColor(Color.TRANSPARENT);
    // Dark navigation icons need Android 8 (API 26); before that, keep a dark bar for white icons.
    window.setNavigationBarColor(Build.VERSION.SDK_INT >= 26 ? Color.TRANSPARENT : c.ink());
    WindowInsetsControllerCompat bars =
        WindowCompat.getInsetsController(window, window.getDecorView());
    // Dark icons on a light backdrop, light icons on the night sky.
    boolean lightBackdrop =
        Look.contrast(c.page(), Color.BLACK) > Look.contrast(c.page(), Color.WHITE);
    bars.setAppearanceLightStatusBars(lightBackdrop);
    bars.setAppearanceLightNavigationBars(lightBackdrop);
  }

  private void startSpeakerScreen() {
    speakers.startScreen(readFirst());
  }

  /**
   * P3 and later games ask the child to read first: each 🔊 waits before it can be tapped, and
   * nothing is read by itself (#124, #191).
   */
  private boolean readFirst() {
    return screen.isGame()
        && game != null
        && GameDefinition.gradeIndex(game.year) >= FIRST_READ_FIRST_GRADE;
  }

  private void show(Screen next) {
    // Leaving a game for the catalogue keeps the seconds played since the last answer.
    boolean leavingRound =
        screen == Screen.ROUND && next != Screen.ROUND && timer.running() && round != null;
    screen = next;
    if (next == Screen.ROUND) timer.start(SystemClock.elapsedRealtime());
    else timer.stop(SystemClock.elapsedRealtime());
    if (leavingRound) saveProgress();
    startSpeakerScreen();
    // Only a finished round reaches the end screen through show(), so its snail cheers once.
    render(next == Screen.COMPLETE);
    if (next == Screen.INSTRUCTIONS) {
      playAutomatically(gameClip(game, "instructions"), game.instructions);
    }
  }

  private void playAutomatically(String key, String text) {
    if (localData.automaticAudioEnabled() && !readFirst()) {
      readAloud.play(new ReadAloudPlayer.Clip(key, text));
    }
  }

  /**
   * Reads a retry hint aloud by itself, so a child who is stuck hears what to try. A right answer
   * stays quiet (the parent, 29 November 2026): its words are on screen and its \uD83D\uDD0A still
   * reads them.
   */
  private void readAnswer(
      boolean correct, int itemIndex, String feedback, GamePresentation presentation) {
    if (correct) return;
    if (hasApprovedClip(presentation, feedback)) {
      playAutomatically(presentation.clip(), feedback);
    } else {
      playAutomatically(gameClip(game, "retry-" + (itemIndex + 1)), feedback);
    }
  }

  private void render() {
    render(false);
  }

  /**
   * Draws the current screen. {@code fresh} is true when the child's own answer or finish led here,
   * so the feedback is announced and the snail cheers; a rebuild of the same screen passes false.
   */
  private void render(boolean fresh) {
    cheerEarned = fresh;
    try {
      renderScreen(fresh);
    } finally {
      cheerEarned = false;
    }
  }

  private void renderScreen(boolean fresh) {
    updateBackCallback();
    LinearLayout content = screen.isGame() ? page(Width.GAME) : page(Width.READING);
    // Only on the game list: during a game, a stray tap here would lose the round.
    if (!BuildConfig.PREVIEW
        && selectedChild != null
        && (screen == Screen.HOME || screen == Screen.CATALOGUE)) {
      views.body(content, getString(R.string.playing_for, selectedChild.name));
      speakers.add(
          views.button(
              content,
              getString(R.string.change_child),
              20,
              false,
              R.drawable.symbol_change_child,
              this::changeChild),
          "change-child");
    }
    switch (screen) {
      case CHOOSER:
        speakers.add(views.heading(content, getString(R.string.who_plays), 42), "who-plays");
        views.body(content, getString(R.string.profiles_on_device));
        if (localData.profilesDamaged()) {
          views.body(content, getString(R.string.profiles_unreadable));
          views.button(
              content,
              getString(R.string.erase_damaged_profiles),
              20,
              false,
              () ->
                  parentCheck(
                      () ->
                          showDialog(
                              new AlertDialog.Builder(this)
                                  .setTitle(getString(R.string.erase_all_profiles_title))
                                  .setMessage(getString(R.string.erase_all_profiles_message))
                                  .setNegativeButton(R.string.cancel, null)
                                  .setPositiveButton(
                                      R.string.erase,
                                      (d, w) -> {
                                        if (localData.eraseDamagedProfiles()) render();
                                      }))));
          break;
        }
        if (!localData.resultsReadable() || !localData.progressReadable()) recoveryButton(content);
        if (localData.children().isEmpty())
          speakers.add(
              views.body(content, getString(R.string.ask_parent_to_add_child)),
              "ask-parent-to-add-child");
        for (LocalData.Child child : localData.children()) {
          views.button(
              content,
              child.name,
              30,
              true,
              R.drawable.symbol_child,
              () -> {
                selectedChild = child;
                show(Screen.CATALOGUE);
              });
        }
        speakers.add(
            views.button(
                content,
                getString(R.string.add_child),
                24,
                false,
                () -> parentCheck(this::addChild)),
            "add-child");
        speakers.add(parentsButton(content), "parents-area");
        break;
      case PARENTS:
        views.heading(content, getString(R.string.parents_area), 38);
        if (!BuildConfig.PRIVACY_POLICY_URL.isEmpty())
          views.button(
              content, getString(R.string.privacy_policy), 20, false, this::openPrivacyPolicy);
        Switch automaticAudio = new Switch(this);
        automaticAudio.setText(R.string.automatic_audio);
        automaticAudio.setTextSize(20);
        automaticAudio.setMinHeight(views.dp(48));
        automaticAudio.setSwitchPadding(views.dp(12));
        automaticAudio.setChecked(localData.automaticAudioEnabled());
        automaticAudio.setOnCheckedChangeListener(
            (button, enabled) -> localData.setAutomaticAudioEnabled(enabled));
        views.add(content, automaticAudio, 12);
        if (!localData.resultsReadable() || !localData.progressReadable()) recoveryButton(content);
        if (localData.children().isEmpty())
          views.body(content, getString(R.string.no_child_profiles));
        for (LocalData.Child child : localData.children()) {
          LinearLayout card = views.card(content, c.surface());
          views.heading(card, child.name, 28);
          addProgressSummary(card, child);
          views.button(
              card,
              getString(R.string.delete_child, child.name),
              20,
              false,
              () -> confirmDeletion(child));
          views.button(
              card,
              getString(R.string.reset_child, of(child.name)),
              20,
              false,
              () -> confirmReset(child));
        }
        views.body(content, getString(R.string.symbols_credit));
        views.button(content, getString(R.string.back), 20, false, () -> show(Screen.CHOOSER));
        break;
      case HOME:

      case CATALOGUE:
        speakers.add(views.heading(content, getString(R.string.games), 38), "games");
        if (selectedChild != null) {
          if (!localData.resultsReadable() || !localData.progressReadable())
            recoveryButton(content);
        }
        // The active filters show in the button itself (#238), so the first games stay on screen.
        List<String> active = new ArrayList<>();
        for (Facet facet : Facet.values()) {
          String chosen = filter.chosen(facet);
          if (chosen != null) {
            String label = CatalogueFilter.options(facet, games, AppProfile.GRADES).get(chosen);
            if (label != null) active.add(label);
          }
        }
        speakers.add(
            views.button(
                content,
                active.isEmpty()
                    ? getString(R.string.filters)
                    : getString(R.string.active_filters, String.join(" · ", active)),
                20,
                false,
                R.drawable.symbol_filters,
                () -> show(Screen.FILTERS)),
            "filters");
        Map<String, ExerciseProgress> places =
            selectedChild == null ? Map.of() : localData.progressFor(selectedChild);
        Map<String, Round> resumable = new HashMap<>();
        List<GameDefinition> ordered = new ArrayList<>();
        List<GameDefinition> otherGames = new ArrayList<>();
        for (GameDefinition entry : games) {
          if (!filter.accepts(entry)) continue;
          Round saved = resumeRound(entry, places.get(entry.id));
          if (saved == null) {
            otherGames.add(entry);
          } else {
            resumable.put(entry.id, saved);
            ordered.add(entry);
          }
        }
        ordered.addAll(otherGames);
        for (GameDefinition entry : ordered) {
          GameCard card = gameCard(content, entry);
          speakers.add(
              views.button(
                  card.top(), entry.title, 26, true, gamePicture(entry), () -> openGame(entry)),
              gameClip(entry, "title"));
          tags(card.details(), entry);
          views.body(card.details(), entry.objective);
          showResult(card.details(), entry, resumable.get(entry.id));
        }
        if (ordered.isEmpty()) {
          speakers.add(views.body(content, getString(R.string.no_games_for_filter)), "no-games");
          speakers.add(
              views.button(
                  content,
                  getString(R.string.clear_filters),
                  20,
                  false,
                  R.drawable.symbol_clear_filters,
                  this::clearFilters),
              "clear-filters");
        }
        break;
      case FILTERS:
      case FILTER_YEAR:
      case FILTER_SUBJECT:
      case FILTER_TOPIC:
        renderFilters(content);
        break;
      case INSTRUCTIONS:
        Views.Panes instructions = views.panes(content, 3, 2);
        speakers.add(views.heading(instructions.start, game.title, 38), gameClip(game, "title"));
        if (game.story != null) storyLine(instructions.start, game.story.intro(), false);
        LinearLayout example = views.card(instructions.start, c.task());
        speakers.add(views.body(example, game.instructions), gameClip(game, "instructions"));
        TextView workedExample = views.heading(example, game.workedExample, 28);
        present(workedExample, game.workedExamplePresentation);
        if (game.workedExamplePresentation.clip() == null) {
          speakers.add(workedExample, gameClip(game, "worked-example"));
        }
        if (game.picture != null) views.picture(example, game.picture, 220);
        if (game.story == null) mascot(instructions.start, false, 150);
        speakers.add(
            views.button(
                instructions.end,
                getString(R.string.play),
                26,
                true,
                R.drawable.symbol_play,
                this::startRound),
            "play");
        catalogueButton(instructions.end);
        break;
      case ROUND:
        if (game.type == GameDefinition.Type.MATCHING) {
          new MatchingBoard(content);
        } else if (game.type == GameDefinition.Type.SORTING) {
          new SortingBoard(content);
        } else {
          renderRound(content, fresh);
        }
        break;
      case COMPLETE:
        Views.Panes complete = views.panes(content, 1, 1);
        int actionSize =
            getResources().getConfiguration().screenWidthDp <= 1000
                    && getResources().getConfiguration().fontScale >= 1.5f
                ? 16
                : 26;
        speakers.add(
            views.heading(
                complete.start, getString(R.string.game_over), actionSize == 16 ? 26 : 42),
            "game-over");
        present(views.body(complete.start, game.completionMessage), game.completionPresentation);
        views.body(
            complete.start,
            getString(R.string.round_score, round.score(), GameRound.maximum(round.itemCount())));
        // The story's ending, told by the snail, takes the place of the standalone snail.
        ImageView cheering =
            game.story != null
                ? storyLine(complete.start, game.story.ending(), true)
                : mascot(complete.start, true, 230);
        Cheer.play(cheering, cheerEarned);
        speakers.add(
            views.button(
                complete.end,
                getString(R.string.replay),
                actionSize,
                true,
                R.drawable.symbol_replay,
                this::startRound),
            "replay");
        Button catalogue =
            views.button(
                complete.end,
                getString(R.string.back_to_catalogue),
                actionSize,
                true,
                R.drawable.symbol_back,
                () -> show(Screen.CATALOGUE));
        speakers.add(catalogue, "back-to-catalogue");
        break;
    }
    speakers.refresh();
  }

  private void changeChild() {
    selectedChild = null;
    game = null;
    round = null;
    show(Screen.CHOOSER);
  }

  /**
   * A smaller control at the end of the chooser, set apart from the name buttons so a child does
   * not open it by mistake.
   */
  private Button parentsButton(LinearLayout content) {
    Button parents =
        views.makeButton(
            getString(R.string.parents_area), 18, false, () -> parentCheck(this::openParents));
    LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(-2, -2);
    params.topMargin = views.dp(56);
    params.gravity = Gravity.END;
    content.addView(parents, params);
    return parents;
  }

  private void openParents() {
    show(Screen.PARENTS);
  }

  private void openPrivacyPolicy() {
    Uri policy =
        Uri.parse(BuildConfig.PRIVACY_POLICY_URL)
            .buildUpon()
            .fragment(Locale.forLanguageTag(AppProfile.LOCALE).getLanguage())
            .build();
    try {
      startActivity(new Intent(Intent.ACTION_VIEW, policy));
    } catch (ActivityNotFoundException exception) {
      showDialog(
          new AlertDialog.Builder(this)
              .setTitle(R.string.privacy_policy)
              .setMessage(policy.toString())
              .setPositiveButton(R.string.ok, null));
    }
  }

  private LinearLayout dialogInput(EditText input, TextView error) {
    LinearLayout content = new LinearLayout(this);
    content.setOrientation(LinearLayout.VERTICAL);
    content.setPadding(views.dp(24), 0, views.dp(24), 0);
    // A 48 dp touch target, like every other control (#210).
    input.setMinHeight(views.dp(48));
    content.addView(input, new LinearLayout.LayoutParams(-1, -2));
    error.setVisibility(View.GONE);
    input.addTextChangedListener(
        new android.text.TextWatcher() {
          @Override
          public void beforeTextChanged(CharSequence text, int start, int count, int after) {}

          @Override
          public void onTextChanged(CharSequence text, int start, int before, int count) {
            error.setVisibility(View.GONE);
          }

          @Override
          public void afterTextChanged(android.text.Editable text) {}
        });
    content.addView(error, new LinearLayout.LayoutParams(-1, -2));
    return content;
  }

  private void showDialogError(TextView error, String message) {
    error.setText(message);
    error.setVisibility(View.VISIBLE);
    error.announceForAccessibility(message);
  }

  private void showDialog(AlertDialog.Builder builder) {
    showDialog(builder.create());
  }

  private void showMessageDialog(int messageRes) {
    showDialog(
        new AlertDialog.Builder(this).setMessage(messageRes).setPositiveButton(R.string.ok, null));
  }

  private void showDialog(AlertDialog dialog) {
    if (isFinishing() || isDestroyed()) return;
    dismissActiveDialog();
    activeDialog = dialog;
    dialog.setOnDismissListener(
        ignored -> {
          if (activeDialog == dialog) activeDialog = null;
        });
    dialog.show();
  }

  private void dismissActiveDialog() {
    if (activeDialog != null) {
      activeDialog.dismiss();
      activeDialog = null;
    }
  }

  /**
   * Opens a one-field dialog ready to type: field focused and keyboard up, near the top of the
   * screen so a docked or floating keyboard lower down cannot cover the field.
   */
  private void showForInput(AlertDialog dialog, EditText input) {
    if (isFinishing() || isDestroyed()) return;
    android.view.Window window = dialog.getWindow();
    if (window != null) {
      window.setSoftInputMode(WindowManager.LayoutParams.SOFT_INPUT_STATE_ALWAYS_VISIBLE);
      window.setGravity(Gravity.TOP | Gravity.CENTER_HORIZONTAL);
      WindowManager.LayoutParams position = window.getAttributes();
      position.y = views.dp(24);
      window.setAttributes(position);
    }
    input.requestFocus();
    showDialog(dialog);
  }

  private void parentCheck(Runnable passed) {
    ParentQuestion question = ParentQuestion.next(parentQuestions, parentQuestion);
    parentQuestion = question;
    EditText answer = new EditText(this);
    answer.setInputType(InputType.TYPE_CLASS_NUMBER);
    TextView error = views.text("", 18, c.ink());
    AlertDialog dialog =
        new AlertDialog.Builder(this)
            .setTitle(R.string.parent_check_title)
            .setMessage(question.text(getString(R.string.parent_question)))
            .setView(dialogInput(answer, error))
            .setNegativeButton(R.string.cancel, null)
            .setPositiveButton(R.string.check, null)
            .create();
    answer.setId(View.generateViewId());
    dialog.setOnShowListener(
        ignored -> {
          // The question names the field, so TalkBack reads it rather than « Champ de texte ».
          TextView asked = dialog.findViewById(android.R.id.message);
          if (asked != null) asked.setLabelFor(answer.getId());
          dialog
              .getButton(AlertDialog.BUTTON_POSITIVE)
              .setOnClickListener(
                  v -> {
                    if (!answer.getText().toString().equals(String.valueOf(question.answer()))) {
                      // Clear first: editing the field hides the error message.
                      answer.setText("");
                      showDialogError(error, getString(R.string.try_again));
                      return;
                    }
                    dialog.dismiss();
                    passed.run();
                  });
        });
    showForInput(dialog, answer);
  }

  private void addChild() {
    EditText name = new EditText(this);
    name.setSingleLine(true);
    name.setHint(R.string.child_name_hint);
    TextView error = views.text("", 18, c.ink());
    AlertDialog dialog =
        new AlertDialog.Builder(this)
            .setTitle(R.string.add_child)
            .setMessage(R.string.add_child_message)
            .setView(dialogInput(name, error))
            .setNegativeButton(R.string.cancel, null)
            .setPositiveButton(R.string.add, null)
            .create();
    dialog.setOnShowListener(
        ignored ->
            dialog
                .getButton(AlertDialog.BUTTON_POSITIVE)
                .setOnClickListener(
                    v -> {
                      LocalData.AddResult result = localData.addChild(name.getText().toString());
                      if (result == LocalData.AddResult.INVALID) {
                        showDialogError(error, getString(R.string.child_name_invalid));
                        return;
                      }
                      if (result == LocalData.AddResult.DUPLICATE) {
                        showDialogError(error, getString(R.string.child_name_duplicate));
                        return;
                      }
                      if (result == LocalData.AddResult.FAILED) {
                        showDialogError(error, getString(R.string.save_failed));
                        return;
                      }
                      dialog.dismiss();
                      render();
                    }));
    showForInput(dialog, name);
  }

  private void confirmDeletion(LocalData.Child child) {
    showDialog(
        new AlertDialog.Builder(this)
            .setTitle(getString(R.string.delete_child_title, child.name))
            .setMessage(R.string.delete_child_message)
            .setNegativeButton(R.string.cancel, null)
            .setPositiveButton(
                R.string.delete,
                (dialog, which) -> {
                  LocalData.DeleteResult result = localData.deleteChild(child);
                  if (result == LocalData.DeleteResult.UNREADABLE) {
                    showMessageDialog(R.string.results_progress_unreadable);
                    return;
                  }
                  if (result == LocalData.DeleteResult.FAILED) {
                    showMessageDialog(R.string.delete_failed);
                    return;
                  }
                  render();
                }));
  }

  private void recoveryButton(LinearLayout content) {
    views.button(
        content,
        getString(R.string.repair_damaged_data),
        20,
        false,
        () -> parentCheck(this::confirmResultsRecovery));
  }

  private void confirmResultsRecovery() {
    LocalData.Recovery recovery = localData.prepareRecovery();
    String message =
        recovery.unreadable || recovery.progressUnreadable
            ? getString(R.string.repair_loses_unreadable)
            : getString(R.string.repair_keeps_readable);
    showDialog(
        new AlertDialog.Builder(this)
            .setTitle(R.string.repair_title)
            .setMessage(message)
            .setNegativeButton(R.string.cancel, null)
            .setPositiveButton(
                R.string.repair,
                (dialog, which) -> {
                  if (localData.recoverResults(recovery)) {
                    render();
                  } else {
                    showMessageDialog(R.string.repair_failed);
                  }
                }));
  }

  private void showResult(LinearLayout card, GameDefinition entry, Round resumed) {
    if (selectedChild == null) return; // Worksheet preview has no profile or progress.
    LocalData.ResultStatus status = localData.resultStatus(selectedChild, entry.id, entry.revision);
    if (status == LocalData.ResultStatus.UNREADABLE)
      speakers.add(views.body(card, getString(R.string.results_unreadable)), "results-unreadable");
    else if (status == LocalData.ResultStatus.CURRENT) {
      speakers.add(views.body(card, getString(R.string.game_done)), "game-done");
      LocalData.Result result = localData.result(selectedChild, entry.id, entry.revision);
      if (result != null && result.scored)
        speakers.addSequence(
            views.body(card, getString(R.string.best_score, result.score, result.maximum)),
            outOf("best-score", result.score, result.maximum));
    } else if (status == LocalData.ResultStatus.PREVIOUS)
      speakers.add(
          views.body(card, getString(R.string.previous_version_done)), "game-previous-done");

    // Only the count is read aloud: points are hard to follow at six (#92).
    if (resumed != null)
      speakers.addSequence(
          views.body(card, progressLabel(resumed)),
          outOf("in-progress", resumed.answeredCount(), resumed.itemCount()));
  }

  private static String timeSuffix(LocalData.Result result) {
    return timeSuffix(result.seconds);
  }

  /** « · 2 min 05 s », or nothing for a game that was not timed. */
  private static String timeSuffix(int seconds) {
    return seconds > 0 ? " · " + PlayTimer.format(seconds) : "";
  }

  /** « <label> · <part> · sur · <whole> », from the approved number clips. */
  private List<ReadAloudPlayer.Clip> outOf(String label, int part, int whole) {
    return List.of(
        readAloud.approved(label),
        readAloud.approved("number-" + part),
        readAloud.approved("out-of"),
        readAloud.approved("number-" + whole));
  }

  /** « En cours : points/maximum · answered/total éléments ». */
  private String progressLabel(Round resumed) {
    int items = resumed.itemCount();
    return getResources()
        .getQuantityString(
            R.plurals.in_progress,
            items,
            resumed.score(),
            GameRound.maximum(items),
            resumed.answeredCount(),
            items);
  }

  private void addProgressSummary(LinearLayout card, LocalData.Child child) {
    boolean resultsReadable = localData.resultsReadable();
    if (!resultsReadable) {
      views.body(card, getString(R.string.results_unreadable));
    }
    List<String> summaries = new ArrayList<>();
    Map<String, ExerciseProgress> places = localData.progressFor(child);
    for (GameDefinition entry : games) {
      if (resultsReadable) {
        LocalData.ResultStatus status = localData.resultStatus(child, entry.id, entry.revision);
        if (status == LocalData.ResultStatus.CURRENT) {
          LocalData.Result result = localData.result(child, entry.id, entry.revision);
          if (result != null && result.scored) {
            summaries.add(
                getString(
                    R.string.summary_best_score,
                    entry.title,
                    result.score,
                    result.maximum,
                    timeSuffix(result)));
          } else if (result != null) {
            summaries.add(getString(R.string.summary_unscored, entry.title));
          }
        } else if (status == LocalData.ResultStatus.PREVIOUS) {
          summaries.add(
              getString(
                  R.string.summary_in_progress,
                  entry.title,
                  getString(R.string.previous_version_done),
                  ""));
        }
      }
      ExerciseProgress saved = places.get(entry.id);
      Round resumed = resumeRound(entry, saved);
      if (resumed != null) {
        summaries.add(
            getString(
                R.string.summary_in_progress,
                entry.title,
                progressLabel(resumed),
                timeSuffix(saved.seconds)));
      }
    }
    if (summaries.isEmpty()) {
      if (resultsReadable) views.body(card, getString(R.string.no_games_started));
    } else {
      views.heading(card, getString(R.string.results_and_progress), 22);
      for (String summary : summaries) views.body(card, summary);
    }
  }

  private void openGame(GameDefinition entry) {
    game = entry;
    round = null;
    if (selectedChild != null) {
      ExerciseProgress saved = localData.progress(selectedChild, game.id);
      GameDefinition definition = roundDefinition(entry, saved);
      round = definition == null ? null : Round.resume(definition, saved);
      if (round != null) {
        game = definition;
        timer.reset(saved.seconds);
        show(Screen.ROUND);
        return;
      }
    }
    show(Screen.INSTRUCTIONS);
  }

  private void saveProgress() {
    if (selectedChild == null) return;
    ExerciseProgress saved = round.progress();
    saved = saved.withSeconds(timer.seconds(SystemClock.elapsedRealtime()));
    if (!localData.saveProgress(selectedChild, game.id, saved)) {
      if (paused) {
        pendingSaveFailureDialog = true;
      } else {
        showSaveFailureDialog();
      }
    }
  }

  private void showSaveFailureDialog() {
    showMessageDialog(R.string.progress_save_failed);
  }

  private void finishRound() {
    if (screen != Screen.ROUND) return;
    if (selectedChild == null) {
      show(Screen.COMPLETE);
      return;
    }
    int count = round.itemCount();
    int score = round.score();
    timer.stop(SystemClock.elapsedRealtime());
    int seconds = timer.seconds(SystemClock.elapsedRealtime());
    if (localData.finishRound(
        selectedChild, game.id, game.revision, count, score, GameRound.maximum(count), seconds)) {
      show(Screen.COMPLETE);
      return;
    }
    showMessageDialog(R.string.result_save_failed);
  }

  private void confirmReset(LocalData.Child child) {
    showDialog(
        new AlertDialog.Builder(this)
            .setTitle(getString(R.string.reset_child_title, of(child.name)))
            .setMessage(R.string.reset_child_message)
            .setNegativeButton(R.string.cancel, null)
            .setPositiveButton(
                R.string.reset,
                (dialog, which) -> {
                  if (localData.resetResults(child)) {
                    render();
                    return;
                  }
                  showMessageDialog(R.string.reset_failed);
                }));
  }

  private LanguageText language;

  /** The app language's rules for names and worksheet rows, read once from its strings. */
  private LanguageText language() {
    if (language == null) language = new LanguageText(getResources());
    return language;
  }

  private String of(String name) {
    return language().of(name);
  }

  private void renderFilters(LinearLayout content) {
    switch (screen) {
      case FILTERS:
        speakers.add(views.heading(content, getString(R.string.filters), 38), "filters");
        filterButton(
            content,
            Facet.YEAR,
            R.string.year_filter,
            R.string.all_years_short,
            R.drawable.symbol_year,
            Screen.FILTER_YEAR);
        filterButton(
            content,
            Facet.SUBJECT,
            R.string.subject_filter,
            R.string.all_subjects_short,
            R.drawable.symbol_subject,
            Screen.FILTER_SUBJECT);
        filterButton(
            content,
            Facet.TOPIC,
            R.string.topic_filter,
            R.string.all_topics_short,
            R.drawable.symbol_topic,
            Screen.FILTER_TOPIC);
        if (filter.active()) {
          speakers.add(
              views.button(
                  content,
                  getString(R.string.clear_filters),
                  20,
                  false,
                  R.drawable.symbol_clear_filters,
                  this::clearFilters),
              "clear-filters");
        }
        catalogueButton(content);
        break;
      case FILTER_YEAR:
        speakers.add(views.heading(content, getString(R.string.year), 38), "year");
        filterChoices(
            content,
            Facet.YEAR,
            new FilterChoice(getString(R.string.all_years), "all-years", R.drawable.symbol_year),
            value -> R.drawable.symbol_year);
        break;
      case FILTER_SUBJECT:
        speakers.add(views.heading(content, getString(R.string.subject), 38), "subject");
        filterChoices(
            content,
            Facet.SUBJECT,
            new FilterChoice(
                getString(R.string.all_subjects), "all-subjects", R.drawable.symbol_subject),
            Symbols::forSubject);
        break;
      case FILTER_TOPIC:
        speakers.add(views.heading(content, getString(R.string.topic), 38), "topic");
        filterChoices(
            content,
            Facet.TOPIC,
            new FilterChoice(getString(R.string.all_topics), "all-topics", R.drawable.symbol_topic),
            value -> R.drawable.symbol_topic);
        break;
      default:
        throw new IllegalStateException("Expected a filter screen");
    }
  }

  /** The button that opens a facet's choices, naming the current choice. */
  private void filterButton(
      LinearLayout content, Facet facet, int format, int all, int symbol, Screen choices) {
    String chosen = filter.chosen(facet);
    String label =
        chosen == null
            ? getString(all)
            : CatalogueFilter.options(facet, games, AppProfile.GRADES).get(chosen);
    speakers.add(
        views.button(content, getString(format, label), 22, false, symbol, () -> show(choices)),
        filter.buttonClip(facet));
  }

  /** One button on a filter choice screen: its words, its clip and its symbol. */
  private record FilterChoice(String label, String clip, int symbol) {}

  private void filterChoices(
      LinearLayout content, Facet facet, FilterChoice all, Function<String, Integer> symbol) {
    choiceButton(content, all, () -> filter = filter.with(facet, null));
    Map<String, String> options = CatalogueFilter.options(facet, games, AppProfile.GRADES);
    for (Map.Entry<String, String> option : options.entrySet()) {
      FilterChoice choice =
          new FilterChoice(
              option.getValue(),
              CatalogueFilter.clip(facet, option.getKey()),
              symbol.apply(option.getKey()));
      choiceButton(content, choice, () -> filter = filter.with(facet, option.getKey()));
    }
    speakers.add(
        views.button(
            content,
            getString(R.string.back_to_filters),
            20,
            false,
            R.drawable.symbol_back,
            () -> show(Screen.FILTERS)),
        "back-to-filters");
  }

  private void choiceButton(LinearLayout content, FilterChoice choice, Runnable select) {
    speakers.add(
        views.button(
            content,
            choice.label(),
            22,
            false,
            choice.symbol(),
            () -> {
              select.run();
              show(Screen.CATALOGUE);
            }),
        choice.clip());
  }

  private void clearFilters() {
    filter = CatalogueFilter.ALL;
    show(Screen.CATALOGUE);
  }

  private void startRound() {
    game = currentGame(game.id);
    timer.reset(0);
    round = Round.start(game);
    saveProgress();
    show(Screen.ROUND);
  }

  private void renderRound(LinearLayout content, boolean announceFeedback) {
    GameRound round = (GameRound) this.round;
    GameDefinition.Question question = round.question();
    // The objects to count on one side, the answers on the other, and the way out under the
    // objects, away from the answers.
    Views.Panes panes = views.panes(content, 1, 1);
    LinearLayout task = panes.start;
    LinearLayout answers = panes.end;
    views.body(
        task,
        getString(R.string.question_progress, round.questionIndex() + 1, round.questionCount()));
    present(views.heading(task, question.prompt, 34), question.presentation("prompt"));
    renderQuestionVisuals(task, question);

    if (round.feedbackMessage() != null) {
      new PointsCard(answers).show(round.pointsLine(), R.plurals.question_points);
    }

    if (!round.isAnswered()) {
      LinearLayout choices = new LinearLayout(this);
      boolean stacked = false;
      for (int i = 0; i < question.choices.size(); i++) {
        GamePresentation presentation = question.choicePresentation(i);
        // Words longer than a short number would break mid-word in a row of three (#96).
        if (question.choices.get(i).length() > 4
            || presentation.symbol() != 0
            || hasApprovedClip(presentation, question.choices.get(i))) {
          stacked = true;
          break;
        }
      }
      choices.setOrientation(stacked ? LinearLayout.VERTICAL : LinearLayout.HORIZONTAL);
      views.add(answers, choices, 14);
      for (int i = 0; i < question.choices.size(); i++) {
        String choice = question.choices.get(i);
        Button button =
            views.makeButton(
                choice,
                40,
                false,
                () -> {
                  if (screen != Screen.ROUND || this.round != round || round.isAnswered()) return;
                  round.answer(choice);
                  saveProgress();
                  render(true);
                  readAnswer(
                      round.isAnswered(),
                      round.sourceIndex(),
                      round.feedbackMessage(),
                      question.presentation(feedbackRole(round.isAnswered())));
                });
        if (stacked) {
          views.add(choices, button, i == 0 ? 0 : 24);
        } else {
          LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(0, -2, 1);
          if (i > 0) params.setMarginStart(views.dp(24));
          choices.addView(button, params);
        }
        present(button, question.choicePresentation(i));
      }
    }

    renderFeedback(
        answers,
        round.feedbackMessage(),
        round.isAnswered(),
        question.presentation(feedbackRole(round.isAnswered())),
        announceFeedback);
    if (round.isAnswered()) {
      boolean last = round.isLastQuestion();
      speakers.add(
          views.button(
              answers,
              getString(last ? R.string.finish : R.string.next),
              26,
              true,
              last ? R.drawable.symbol_finish : R.drawable.symbol_next,
              () -> {
                if (screen != Screen.ROUND || this.round != round || !round.isAnswered()) return;
                if (round.advanceToNextQuestion()) {
                  saveProgress();
                  show(Screen.ROUND);
                } else finishRound();
              }),
          last ? "finish" : "next");
    }
    catalogueButton(task);
  }

  /**
   * The points card (#125), in its own box apart from the question: two blossoms for what the
   * question or pair is still worth, faded once a try has cost one, « +2 » once it is won, and the
   * score so far. Only numbers show; the words are its accessible description. It has no 🔊: points
   * are hard to follow at six (#92).
   */
  private final class PointsCard {
    private final LinearLayout card;
    private final TextView won;
    private final ImageView[] tokens = new ImageView[2];
    private final TextView score;

    PointsCard(LinearLayout parent) {
      card = views.card(parent, c.surface());
      card.setPadding(views.dp(18), views.dp(10), views.dp(18), views.dp(10));
      // It appears with feedback, so TalkBack announces the new points (#238).
      card.setAccessibilityLiveRegion(View.ACCESSIBILITY_LIVE_REGION_POLITE);
      LinearLayout row = new LinearLayout(MainActivity.this);
      row.setOrientation(LinearLayout.HORIZONTAL);
      row.setGravity(Gravity.CENTER_VERTICAL);
      card.addView(row, new LinearLayout.LayoutParams(-1, -2));
      won = bold(views.text("", 26, c.goodInk()));
      LinearLayout.LayoutParams wonParams = new LinearLayout.LayoutParams(-2, -2);
      wonParams.setMarginEnd(views.dp(8));
      row.addView(won, wonParams);
      for (int i = 0; i < tokens.length; i++) {
        tokens[i] = token(row, 56);
        // A ring keeps a faded blossom readable as a slot: one fewer, not nothing.
        GradientDrawable slot = new GradientDrawable();
        slot.setShape(GradientDrawable.OVAL);
        slot.setStroke(views.dp(2), (c.ink() & 0x00FFFFFF) | 0x40000000);
        tokens[i].setBackground(slot);
        tokens[i].setPadding(views.dp(6), views.dp(6), views.dp(6), views.dp(6));
        ((LinearLayout.LayoutParams) tokens[i].getLayoutParams()).setMarginEnd(views.dp(6));
      }
      row.addView(new View(MainActivity.this), new LinearLayout.LayoutParams(0, 0, 1));
      View divider = new View(MainActivity.this);
      divider.setBackgroundColor(c.edge());
      LinearLayout.LayoutParams dividerParams =
          new LinearLayout.LayoutParams(views.dp(2), views.dp(40));
      dividerParams.setMarginEnd(views.dp(14));
      row.addView(divider, dividerParams);
      token(row, 44);
      score = bold(views.text("", 26, c.ink()));
      LinearLayout.LayoutParams scoreParams = new LinearLayout.LayoutParams(-2, -2);
      scoreParams.setMarginStart(views.dp(6));
      row.addView(score, scoreParams);
      for (int i = 0; i < row.getChildCount(); i++)
        row.getChildAt(i).setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO);
    }

    private ImageView token(LinearLayout row, int size) {
      ImageView token = new ImageView(MainActivity.this);
      token.setImageResource(R.drawable.symbol_point);
      row.addView(token, new LinearLayout.LayoutParams(views.dp(size), views.dp(size)));
      return token;
    }

    private TextView bold(TextView view) {
      view.setTypeface(Typeface.DEFAULT_BOLD);
      return view;
    }

    void show(PointsLine line, int atStakePlural) {
      // With no word chosen, the blossoms show what the next pair is worth.
      int whole = line.kind() == PointsLine.Kind.SCORE ? 2 : line.points();
      for (int i = 0; i < tokens.length; i++) tokens[i].setAlpha(i < whole ? 1f : 0.5f);
      boolean answered = line.kind() == PointsLine.Kind.WON;
      won.setVisibility(answered ? View.VISIBLE : View.GONE);
      // A win in green; a zero is plain, since nothing was won.
      won.setTextColor(line.points() > 0 ? c.goodInk() : c.ink());
      won.setText(
          line.points() > 0
              ? getString(R.string.points_gain, line.points())
              : getString(R.string.points_none));
      score.setText(getString(R.string.points_score, line.score(), line.maximum()));
      card.setContentDescription(pointsText(line, atStakePlural));
    }
  }

  /**
   * The points card's words (#125), with {@code atStakePlural} naming the question's or pair's
   * value.
   */
  private String pointsText(PointsLine line, int atStakePlural) {
    switch (line.kind()) {
      case AT_STAKE:
        return getResources()
            .getQuantityString(
                atStakePlural, line.points(), line.points(), line.score(), line.maximum());
      case WON:
        return getResources()
            .getQuantityString(
                R.plurals.points_won, line.points(), line.points(), line.score(), line.maximum());
      default:
        return getString(R.string.score_so_far, line.score(), line.maximum());
    }
  }

  private final class MatchingBoard {
    private final MatchingRound matchingRound = (MatchingRound) round;
    private final TextView progress;
    private final PointsCard points;
    private final TextView selection;
    private final LinearLayout feedbackCard;
    private final TextView feedback;
    private final Button finish;
    private final Button[] leftTiles = new Button[game.pairs.size()];
    private final Button[] rightTiles = new Button[game.pairs.size()];

    MatchingBoard(LinearLayout content) {
      // The words on one side; what the child chose, feedback and the way out on the other.
      Views.Panes panes = views.panes(content, 2, 3);
      LinearLayout status = panes.start;
      views.heading(status, game.title, 22);
      progress = views.body(status, "");
      selection = views.body(panes.end, "");
      // Read when it shows « Touche un mot à gauche. »; a chosen word has no clip.
      speakers.add(selection, "pick-left-word");

      // Above the words, apart from the instructions: the left column would push « Terminer » off
      // the first screen at 200% text.
      points = new PointsCard(panes.end);
      LinearLayout board = new LinearLayout(MainActivity.this);
      board.setOrientation(LinearLayout.HORIZONTAL);
      // The French instructions refer to the physical left and right columns.
      board.setLayoutDirection(View.LAYOUT_DIRECTION_LTR);
      // At the tablet sizes all three rows fit without scrolling, including at 200% text. At the
      // tablet's maximum zoom (#238) the board scrolls, keeping the chosen word above it in view.
      if (getResources().getConfiguration().screenWidthDp < 1000) {
        views.boundedScroll(panes.end, board, 240);
      } else {
        views.add(panes.end, board, 6);
      }
      LinearLayout left = column(board, getString(R.string.left_column), 8);
      LinearLayout right = column(board, getString(R.string.right_column), 0);
      for (int i = 0; i < leftTiles.length; i++) {
        int leftIndex = i;
        GameDefinition.Pair leftPair = matchingRound.pairs().get(leftIndex);
        leftTiles[leftIndex] = views.makeButton(leftPair.left, 28, false, () -> select(leftIndex));
        views.add(left, leftTiles[leftIndex], 8);
        presentTile(leftTiles[leftIndex], leftPair.left, leftPair.presentation("left"));

        // Offset the answers so the halves of a pair start on different rows.
        int rightIndex = (i + 1) % rightTiles.length;
        GameDefinition.Pair rightPair = matchingRound.pairs().get(rightIndex);
        rightTiles[rightIndex] =
            views.makeButton(rightPair.right, 28, false, () -> match(rightIndex));
        views.add(right, rightTiles[rightIndex], 8);
        presentTile(rightTiles[rightIndex], rightPair.right, rightPair.presentation("right"));
      }
      List<Button> tiles = new ArrayList<>(List.of(leftTiles));
      tiles.addAll(List.of(rightTiles));
      keepWordsWhole(board, tiles);
      feedbackCard = views.card(status, c.surface());
      feedback = views.body(feedbackCard, "");
      speakers.add(
          feedback,
          () -> {
            String clip = matchingRound.feedbackPresentation().clip();
            return clip == null
                ? null
                : new ReadAloudPlayer.Clip(clip, feedback.getText().toString());
          });
      finish =
          views.withSymbol(
              views.makeButton(
                  getString(R.string.finish), 26, true, MainActivity.this::finishRound),
              R.drawable.symbol_finish);
      views.add(status, finish, 12);
      speakers.add(finish, "finish");
      catalogueButton(status);
      refresh();
    }

    private LinearLayout column(LinearLayout board, String label, int endMargin) {
      LinearLayout column = new LinearLayout(MainActivity.this);
      column.setOrientation(LinearLayout.VERTICAL);
      LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(0, -2, 1);
      params.setMarginEnd(views.dp(endMargin));
      board.addView(column, params);
      views.heading(column, label, 20);
      return column;
    }

    private void select(int index) {
      matchingRound.select(index);
      saveProgress();
      refresh();
      selection.announceForAccessibility(selection.getText());
    }

    private void match(int index) {
      boolean hadKeyboardFocus = rightTiles[index].hasFocus();
      int selected = matchingRound.selected();
      if (!matchingRound.match(index)) return;
      saveProgress();
      boolean correct = matchingRound.isMatched(index);
      refresh();
      if (hadKeyboardFocus && correct) {
        moveKeyboardFocus();
      }
      feedback.announceForAccessibility(feedback.getText());
      readAnswer(
          correct, selected, matchingRound.feedbackMessage(), matchingRound.feedbackPresentation());
    }

    private void moveKeyboardFocus() {
      if (matchingRound.isComplete()) {
        finish.requestFocus();
        return;
      }
      for (Button tile : leftTiles) {
        if (tile.isEnabled() && tile.requestFocus()) {
          return;
        }
      }
    }

    private void refresh() {
      int selected = matchingRound.selected();
      boolean complete = matchingRound.isComplete();
      progress.setText(
          getString(R.string.pair_progress, matchingRound.matchedCount(), leftTiles.length));
      points.show(matchingRound.pointsLine(), R.plurals.pair_points);
      points.card.setVisibility(matchingRound.feedbackMessage() == null ? View.GONE : View.VISIBLE);
      selection.setText(
          selected == MatchingRound.NO_SELECTION
              ? getString(R.string.pick_left_word)
              : getString(R.string.chosen_word, matchingRound.pairs().get(selected).left));
      selection.setVisibility(complete ? View.GONE : View.VISIBLE);
      for (int i = 0; i < leftTiles.length; i++) {
        boolean matched = matchingRound.isMatched(i);
        refreshTile(
            leftTiles[i], matchingRound.pairs().get(i).left, matched, i == selected, true, false);
        refreshTile(
            rightTiles[i],
            matchingRound.pairs().get(i).right,
            matched,
            false,
            selected != MatchingRound.NO_SELECTION,
            true);
      }
      String message = matchingRound.feedbackMessage();
      feedback.setText(message);
      views.setSymbol(feedback, matchingRound.feedbackPresentation().symbol());
      feedbackCard.setVisibility(message == null ? View.GONE : View.VISIBLE);
      if (message != null) {
        // A retry hint keeps the word chosen; a right pair clears it. A rebuilt screen reads it so.
        boolean correct = selected == MatchingRound.NO_SELECTION;
        feedbackCard.setBackground(feedbackBackground(correct));
      }
      finish.setVisibility(complete ? View.VISIBLE : View.GONE);
      speakers.refresh();
    }

    private void refreshTile(
        Button tile,
        String label,
        boolean matched,
        boolean selected,
        boolean available,
        boolean right) {
      tile.setEnabled(available && !matched);
      tile.setFocusable(available && !matched);
      views.styleTile(
          tile,
          matched
              ? Views.Tile.MATCHED
              : selected ? Views.Tile.CHOSEN : right ? Views.Tile.RIGHT : Views.Tile.LEFT);
      if (tile.isSelected() != selected) {
        tile.setSelected(selected);
        // A shape as well as the colour shows the chosen word. Its accessible name stays the word,
        // and the selected state carries the choice.
        tile.setText(selected ? "● " + label : label);
        tile.setContentDescription(selected ? label : null);
      }
      if (matched && tile.getContentDescription() == null) {
        tile.setText("✓ " + label);
        tile.setContentDescription(getString(R.string.matched_word, label));
      }
    }
  }

  /**
   * Shrinks every tile together, a step at a time, while a word would break across two lines («
   * commence-r » on a phone). It checks after every layout of the board, so the « ● » on a chosen
   * word is fitted too. The text stays at least 16sp.
   */
  private void keepWordsWhole(LinearLayout board, List<Button> tiles) {
    board.addOnLayoutChangeListener(
        (view, left, top, right, bottom, oldLeft, oldTop, oldRight, oldBottom) -> {
          float size = tiles.get(0).getTextSize() / getResources().getDisplayMetrics().density;
          boolean split = false;
          for (Button tile : tiles) split |= Views.splitsWord(tile);
          if (split && size > 16 * getResources().getConfiguration().fontScale) {
            // After this layout pass: changing the size asks for another one.
            board.post(
                () -> {
                  for (Button tile : tiles) tile.setTextSize(TypedValue.COMPLEX_UNIT_DIP, size - 2);
                });
          }
        });
  }

  /**
   * A sorting board (#223): the cards waiting to be sorted, then two or three baskets. The child
   * taps a card, then its basket. A sorted card leaves the cards to sort and shows under its
   * basket; a wrong basket keeps the card chosen and shows its hint.
   */
  private final class SortingBoard {
    private final SortingRound sorting = (SortingRound) round;
    private final List<GameDefinition.Basket> baskets = game.baskets;
    private final TextView progress;
    private final PointsCard points;
    private final TextView selection;
    private final LinearLayout goodCard;
    private final TextView goodFeedback;
    private final ImageView goodGuide;
    private final LinearLayout retryCard;
    private final TextView retryFeedback;
    private final Button finish;
    private final Button[] itemTiles;
    private final Button[] basketTiles;
    private final LinearLayout[] basketContents;

    SortingBoard(LinearLayout content) {
      // The cards and baskets on one side; the chosen card, feedback and the way out on the other.
      Views.Panes panes = views.panes(content, 2, 3);
      LinearLayout status = panes.start;
      views.heading(status, game.title, 22);
      progress = views.body(status, "");
      views.body(panes.end, getString(R.string.sort_steps));
      selection = views.body(panes.end, "");

      points = new PointsCard(status);
      views.heading(panes.end, getString(R.string.items_to_sort), 20);
      List<GameDefinition.Item> items = sorting.items();
      itemTiles = new Button[items.size()];
      int perRow = views.wideScreen() ? 3 : 2;
      LinearLayout row = null;
      List<Button> words = new ArrayList<>();
      LinearLayout waiting = new LinearLayout(MainActivity.this);
      waiting.setOrientation(LinearLayout.VERTICAL);
      views.boundedScroll(
          panes.end, waiting, getResources().getConfiguration().screenWidthDp <= 1000 ? 110 : 180);
      for (int i = 0; i < items.size(); i++) {
        if (i % perRow == 0) row = tileRow(waiting);
        int index = i;
        GameDefinition.Item item = items.get(i);
        itemTiles[i] = views.makeButton(item.text, 28, false, () -> select(index));
        cell(row, itemTiles[i], i % perRow < perRow - 1);
        presentTile(itemTiles[i], item.text, item.presentation("text"));
        words.add(itemTiles[i]);
      }
      // Fill the last row, so every card keeps the same width. A plain View at WRAP_CONTENT takes
      // all the height on offer on a device and pushed the baskets off the board, so it has none.
      for (int i = items.size(); i % perRow != 0; i++) {
        View gap = new View(MainActivity.this);
        cell(row, gap, i % perRow < perRow - 1);
        gap.getLayoutParams().height = 0;
      }

      // In portrait the panes have no card behind them: one keeps the heading's contrast there.
      LinearLayout basketArea =
          getResources().getConfiguration().orientation == Configuration.ORIENTATION_LANDSCAPE
              ? panes.end
              : views.card(panes.end, c.surface());
      views.heading(basketArea, getString(R.string.baskets), 20);
      LinearLayout basketRow = tileRow(basketArea);
      basketTiles = new Button[baskets.size()];
      basketContents = new LinearLayout[baskets.size()];
      for (int b = 0; b < baskets.size(); b++) {
        int index = b;
        GameDefinition.Basket basket = baskets.get(b);
        LinearLayout column = new LinearLayout(MainActivity.this);
        column.setOrientation(LinearLayout.VERTICAL);
        cell(basketRow, column, b < baskets.size() - 1);
        if (basket.picture != null) views.picture(column, basket.picture, 90);
        basketTiles[b] = views.makeButton(basket.label, 26, false, () -> sort(index));
        views.add(column, basketTiles[b], 0);
        presentTile(basketTiles[b], basket.label, basket.presentation());
        words.add(basketTiles[b]);
        basketContents[b] = new LinearLayout(MainActivity.this);
        basketContents[b].setOrientation(LinearLayout.VERTICAL);
        basketContents[b].setBackground(views.rounded(c.task(), Look.RADIUS));
        basketContents[b].setPadding(views.dp(6), views.dp(6), views.dp(6), views.dp(6));
        views.boundedScroll(column, basketContents[b], 100);
      }
      keepWordsWhole(panes.end, words);

      // Green with the cheering guide for a sorted card, yellow with the waiting guide for a hint.
      goodCard = holder(status);
      FeedbackCard good = feedbackCardWithGuide(goodCard, true);
      goodFeedback = views.body(good.words(), "");
      goodGuide = good.guide();
      retryCard = holder(status);
      retryFeedback = views.body(feedbackCard(retryCard, false), "");
      for (TextView feedback : List.of(goodFeedback, retryFeedback)) {
        speakers.add(
            feedback,
            () -> {
              String clip = sorting.feedbackPresentation().clip();
              return clip == null
                  ? null
                  : new ReadAloudPlayer.Clip(clip, feedback.getText().toString());
            });
      }
      finish =
          views.withSymbol(
              views.makeButton(
                  getString(R.string.finish), 26, true, MainActivity.this::finishRound),
              R.drawable.symbol_finish);
      views.add(status, finish, 12);
      speakers.add(finish, "finish");
      catalogueButton(status);
      refresh();
    }

    private LinearLayout tileRow(LinearLayout parent) {
      LinearLayout row = new LinearLayout(MainActivity.this);
      row.setOrientation(LinearLayout.HORIZONTAL);
      row.setBaselineAligned(false);
      views.add(parent, row, 8);
      return row;
    }

    private void cell(LinearLayout row, View view, boolean gapAfter) {
      LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(0, -2, 1);
      if (gapAfter) params.setMarginEnd(views.dp(8));
      row.addView(view, params);
    }

    private LinearLayout holder(LinearLayout parent) {
      LinearLayout holder = new LinearLayout(MainActivity.this);
      holder.setOrientation(LinearLayout.VERTICAL);
      views.add(parent, holder, 0);
      return holder;
    }

    private void select(int index) {
      sorting.select(index);
      saveProgress();
      refresh();
      selection.announceForAccessibility(selection.getText());
    }

    private void sort(int basket) {
      boolean hadKeyboardFocus = basketTiles[basket].hasFocus();
      int item = sorting.selected();
      if (!sorting.sort(basket)) return;
      saveProgress();
      boolean correct = sorting.isSorted(item);
      refresh();
      // The card shows and hides in place, so the cheer starts here, after the child's sort.
      if (correct) Cheer.play(goodGuide, true);
      if (hadKeyboardFocus && correct) moveKeyboardFocus();
      String message = sorting.feedbackMessage();
      selection.announceForAccessibility(correct ? sortedLabel(item) + ". " + message : message);
      readAnswer(correct, item, message, sorting.feedbackPresentation());
    }

    private String sortedLabel(int item) {
      GameDefinition.Item sorted = sorting.items().get(item);
      return getString(R.string.sorted_item, sorted.text, baskets.get(sorted.basket).label);
    }

    private void moveKeyboardFocus() {
      if (sorting.isComplete()) {
        finish.requestFocus();
        return;
      }
      for (Button tile : itemTiles) {
        if (tile.getVisibility() == View.VISIBLE && tile.requestFocus()) return;
      }
    }

    private void refresh() {
      int selected = sorting.selected();
      boolean complete = sorting.isComplete();
      List<GameDefinition.Item> items = sorting.items();
      progress.setText(
          getString(R.string.sort_progress, sorting.answeredCount(), sorting.itemCount()));
      points.show(sorting.pointsLine(), R.plurals.item_points);
      points.card.setVisibility(sorting.feedbackMessage() == null ? View.GONE : View.VISIBLE);
      selection.setText(
          selected == SortingRound.NO_SELECTION
              ? getString(R.string.pick_item)
              : getString(R.string.chosen_item, items.get(selected).text));
      selection.setVisibility(complete ? View.GONE : View.VISIBLE);
      for (int i = 0; i < itemTiles.length; i++) {
        Button tile = itemTiles[i];
        // A sorted card keeps its place in the grid, so the other cards do not move.
        tile.setVisibility(sorting.isSorted(i) ? View.INVISIBLE : View.VISIBLE);
        views.styleTile(tile, i == selected ? Views.Tile.CHOSEN : Views.Tile.LEFT);
        if (tile.isSelected() != (i == selected)) {
          tile.setSelected(i == selected);
          // A shape as well as the colour shows the chosen card; its name stays the card's text.
          tile.setText(i == selected ? "● " + items.get(i).text : items.get(i).text);
          tile.setContentDescription(i == selected ? items.get(i).text : null);
        }
      }
      for (int b = 0; b < basketTiles.length; b++) {
        boolean available = selected != SortingRound.NO_SELECTION;
        basketTiles[b].setEnabled(available);
        basketTiles[b].setFocusable(available);
        basketTiles[b].setBackgroundResource(R.drawable.sorting_basket);
        basketContents[b].removeAllViews();
      }
      for (int i = 0; i < items.size(); i++) {
        if (!sorting.isSorted(i)) continue;
        GameDefinition.Item item = items.get(i);
        TextView chip = views.text("✓ " + item.text, 22, c.goodInk());
        chip.setBackground(views.raised(c.goodSoft(), c.goodDepth(), Look.RADIUS, 2, 2));
        chip.setPadding(views.dp(12), views.dp(6), views.dp(12), views.dp(6));
        chip.setGravity(Gravity.CENTER);
        chip.setContentDescription(sortedLabel(i));
        views.add(basketContents[item.basket], chip, 6);
      }
      String message = sorting.feedbackMessage();
      boolean hint = message != null && selected != SortingRound.NO_SELECTION;
      boolean cheer = message != null && !hint;
      goodFeedback.setText(cheer ? message : null);
      retryFeedback.setText(hint ? message : null);
      int symbol = sorting.feedbackPresentation().symbol();
      views.setSymbol(goodFeedback, cheer ? symbol : 0);
      views.setSymbol(retryFeedback, hint ? symbol : 0);
      goodCard.setVisibility(cheer ? View.VISIBLE : View.GONE);
      retryCard.setVisibility(hint ? View.VISIBLE : View.GONE);
      finish.setVisibility(complete ? View.VISIBLE : View.GONE);
      speakers.refresh();
    }
  }

  private static String feedbackRole(boolean correct) {
    return correct ? "correctFeedback" : "retryFeedback";
  }

  private boolean hasApprovedClip(GamePresentation presentation, String text) {
    return presentation.clip() != null
        && readAloud.canPlay(List.of(new ReadAloudPlayer.Clip(presentation.clip(), text)));
  }

  private void present(TextView text, GamePresentation presentation) {
    if (presentation.symbol() != 0) views.setSymbol(text, presentation.symbol());
    if (presentation.clip() != null) speakers.add(text, presentation.clip());
  }

  private void presentTile(Button tile, String label, GamePresentation presentation) {
    if (presentation.symbol() != 0) views.setSymbol(tile, presentation.symbol());
    if (presentation.clip() != null) {
      ReadAloudPlayer.Clip clip = new ReadAloudPlayer.Clip(presentation.clip(), label);
      speakers.add(
          tile,
          () -> clip,
          (text, play) ->
              views.placeSpeaker(
                  text, play, getResources().getConfiguration().screenWidthDp < 900));
    }
  }

  private void renderFeedback(
      LinearLayout content,
      String message,
      boolean correct,
      GamePresentation presentation,
      boolean announceFeedback) {
    if (message != null) {
      present(views.body(feedbackCard(content, correct), message), presentation);
      if (announceFeedback) {
        scroll.announceForAccessibility(message);
      }
    }
  }

  /** The way out of a game, set well apart from the answers above it (R5). */
  private void catalogueButton(LinearLayout content) {
    int size =
        getResources().getConfiguration().screenWidthDp <= 1000
                && getResources().getConfiguration().fontScale >= 1.5f
            ? 16
            : 20;
    Button back =
        views.makeButton(
            getString(R.string.back_to_catalogue), size, false, () -> show(Screen.CATALOGUE));
    views.add(content, views.withSymbol(back, R.drawable.symbol_back), 40);
    speakers.add(back, "back-to-catalogue");
  }

  /**
   * The picture on a game card (R9): its first subject's symbol, or a puzzle piece for a new
   * subject or an unclassified worksheet draft.
   */
  private static int gamePicture(GameDefinition entry) {
    if (entry.classifications.isEmpty()) return R.drawable.symbol_game;
    return Symbols.forSubject(entry.classifications.get(0).subject);
  }

  /** How wide a page may grow: a readable column, or the full tablet width for a game. */
  private enum Width {
    READING,
    GAME
  }

  @Override
  protected void onPause() {
    paused = true;
    readAloud.stop();
    speakers.pause();
    if (screen == Screen.ROUND && timer.running() && round != null) {
      timer.stop(SystemClock.elapsedRealtime());
      saveProgress();
    }
    super.onPause();
  }

  @Override
  protected void onDestroy() {
    dismissActiveDialog();
    speakers.clear();
    super.onDestroy();
  }

  @Override
  protected void onResume() {
    super.onResume();
    paused = false;
    speakers.resume();
    if (screen == Screen.ROUND) timer.start(SystemClock.elapsedRealtime());
    if (pendingSaveFailureDialog) {
      pendingSaveFailureDialog = false;
      showSaveFailureDialog();
    }
  }

  /**
   * Any tap stops the read-aloud, so a control's action never overlaps the audio. A 🔊 then starts
   * its own clip when the tap ends.
   */
  @Override
  public boolean dispatchTouchEvent(MotionEvent event) {
    if (event.getActionMasked() == MotionEvent.ACTION_DOWN) readAloud.stop();
    return super.dispatchTouchEvent(event);
  }

  /** A game's own clip key, such as {@code game-compter-les-etoiles-title}. */
  private static String gameClip(GameDefinition entry, String part) {
    return "game-" + entry.id + "-" + part;
  }

  private LinearLayout page(Width allowed) {
    speakers.clear();
    scroll = new ScrollView(this);
    scroll.setBackground(new Pictures.Backdrop(pictures.get(Look.backdrop()), c.page()));
    scroll.setFillViewport(true);
    ViewCompat.setOnApplyWindowInsetsListener(
        scroll,
        (view, insets) -> {
          Insets safeArea =
              insets.getInsets(
                  WindowInsetsCompat.Type.systemBars() | WindowInsetsCompat.Type.displayCutout());
          view.setPadding(safeArea.left, safeArea.top, safeArea.right, safeArea.bottom);
          return insets;
        });

    FrameLayout frame = new FrameLayout(this);
    scroll.addView(frame, new ScrollView.LayoutParams(-1, -2));
    LinearLayout content = new LinearLayout(this);
    content.setOrientation(LinearLayout.VERTICAL);
    content.setPadding(views.dp(20), views.dp(24), views.dp(20), views.dp(24));
    int width =
        Math.min(
            getResources().getConfiguration().screenWidthDp,
            allowed == Width.GAME && views.wideScreen() ? 1200 : 720);
    frame.addView(
        content, new FrameLayout.LayoutParams(views.dp(width), -2, Gravity.CENTER_HORIZONTAL));
    setContentView(scroll);
    views.pageRoot(content);
    // The app's name beside its guide: decoration only, outside every task.
    LinearLayout brand = new LinearLayout(this);
    brand.setOrientation(LinearLayout.HORIZONTAL);
    brand.setGravity(Gravity.CENTER_VERTICAL);
    content.addView(brand, new LinearLayout.LayoutParams(-1, -2));
    ImageView guide = views.picture(Look.mascot(false));
    if (guide != null)
      brand.addView(guide, new LinearLayout.LayoutParams(views.dp(64), views.dp(64)));
    String appName = getApplicationInfo().loadLabel(getPackageManager()).toString();
    TextView identity = views.text(appName, 26, c.brand());
    identity.setTypeface(Typeface.create("sans-serif-black", Typeface.NORMAL));
    identity.setTag(LOGOTYPE);
    LinearLayout.LayoutParams identityParams = new LinearLayout.LayoutParams(-2, -2);
    identityParams.setMarginStart(views.dp(guide != null ? 12 : 0));
    brand.addView(identity, identityParams);
    if (BuildConfig.PREVIEW) {
      // On a plate like the panes, so it reads on every part of the clay backdrop (#210).
      TextView note = views.body(content, previewMessage);
      note.setBackground(views.rounded(c.surface(), 12));
      note.setPadding(views.dp(12), views.dp(4), views.dp(12), views.dp(4));
      note.getLayoutParams().width = LinearLayout.LayoutParams.WRAP_CONTENT;
    }
    return content;
  }

  /**
   * Tags the app's name beside the snail: a logotype, which WCAG exempts from contrast (#210). The
   * accessibility checks skip it.
   */
  static final String LOGOTYPE = "logotype";

  /**
   * A feedback card: green with the guide cheering for a right answer, warm yellow with the guide
   * waiting for a retry. The words and symbol say which, so colour is never the only cue.
   */
  private LinearLayout feedbackCard(LinearLayout parent, boolean correct) {
    FeedbackCard card = feedbackCardWithGuide(parent, correct);
    if (correct) Cheer.play(card.guide(), cheerEarned);
    return card.words();
  }

  /** Where a feedback card's words go, and its guide, or null on a narrow screen. */
  private record FeedbackCard(LinearLayout words, ImageView guide) {}

  private FeedbackCard feedbackCardWithGuide(LinearLayout parent, boolean correct) {
    LinearLayout card = views.card(parent, c.surface());
    card.setBackground(feedbackBackground(correct));
    if (!views.wideScreen()) return new FeedbackCard(card, null);
    LinearLayout row = new LinearLayout(this);
    row.setOrientation(LinearLayout.HORIZONTAL);
    row.setGravity(Gravity.CENTER_VERTICAL);
    row.setBaselineAligned(false);
    card.addView(row, new LinearLayout.LayoutParams(-1, -2));
    // The cheering snail's hop rises into the card's padding rather than being cut off.
    card.setClipToPadding(false);
    card.setClipChildren(false);
    row.setClipChildren(false);
    ImageView guide = views.picture(Look.mascot(correct));
    if (guide != null) {
      LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(views.dp(76), views.dp(76));
      params.setMarginEnd(views.dp(12));
      row.addView(guide, params);
    }
    LinearLayout words = new LinearLayout(this);
    words.setOrientation(LinearLayout.VERTICAL);
    row.addView(words, new LinearLayout.LayoutParams(0, -2, 1));
    return new FeedbackCard(words, guide);
  }

  private Drawable feedbackBackground(boolean correct) {
    return correct
        ? views.raised(c.goodSoft(), c.goodDepth(), Look.RADIUS + 4, 4, 3)
        : views.raised(Look.ATTENTION, Look.ATTENTION_EDGE, Look.RADIUS + 4, 4, 3);
  }

  private void renderQuestionVisuals(LinearLayout task, GameDefinition.Question question) {
    LinearLayout visual = null;
    for (String row : question.visualRows) {
      // Text cues belong with the prompt. Consecutive rows of counting symbols share a card.
      if (language().isVerbCue(row)) {
        views.body(task, row);
        visual = null;
      } else {
        if (visual == null) visual = views.card(task, c.task());
        visual.addView(countingRow(row));
      }
    }
    if (question.picture == null && question.cakeDiagrams.isEmpty()) return;
    if (visual == null) visual = views.card(task, c.task());
    if (question.picture != null) {
      boolean largeText = getResources().getConfiguration().fontScale >= 1.3f;
      views.picture(visual, question.picture, largeText ? 170 : 230);
    }
    if (!question.cakeDiagrams.isEmpty()) {
      LinearLayout cakes = new LinearLayout(this);
      cakes.setGravity(Gravity.CENTER);
      // Large like the counting stars; smaller with enlarged words so the answers stay beside them.
      boolean largeText = getResources().getConfiguration().fontScale >= 1.3f;
      int height =
          question.cakeDiagrams.size() == 1 ? (largeText ? 170 : 230) : (largeText ? 120 : 160);
      for (CakeDiagram cake : question.cakeDiagrams) {
        cakes.addView(
            new CakeDiagramView(this, cake), new LinearLayout.LayoutParams(0, views.dp(height), 1));
      }
      visual.addView(cakes);
    }
  }

  /**
   * One row of things to count. A row of ★ shows the look's star pictures, big enough to point at;
   * its words stay the accessible name. Any other row keeps its own characters, large.
   */
  private View countingRow(String row) {
    android.graphics.Bitmap star = pictures.get(Look.star());
    String objects = row.replace(" ", "");
    if (star == null || objects.isEmpty() || !objects.replace("★", "").isEmpty()) {
      TextView symbols = views.text(row, 38, c.ink());
      symbols.setGravity(Gravity.CENTER);
      return symbols;
    }
    int count = objects.length();
    // Smaller when the words are enlarged, so the task still fits beside its answers.
    int size = getResources().getConfiguration().fontScale >= 1.3f || count > 5 ? 56 : 76;
    StarFrame stars = new StarFrame(this, star, count, views.dp(size), views.dp(6), views.dp(4));
    stars.setContentDescription(row);
    stars.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_YES);
    return stars;
  }

  /**
   * The guide, on a wide screen only, where it sits beside the task and never in it (C4). Returns
   * it, or null when none is shown.
   */
  private ImageView mascot(LinearLayout parent, boolean cheering, int height) {
    if (!views.wideScreen()) return null;
    ImageView guide = views.picture(Look.mascot(cheering));
    if (guide == null) return null;
    LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(-1, views.dp(height));
    params.topMargin = views.dp(16);
    parent.addView(guide, params);
    return guide;
  }

  /**
   * A story line told by the guide: on a wide screen the snail stands beside it, waiting before
   * play and cheering after it; on a phone the words stand alone (C4). The line gets a 🔊 only when
   * its own clip, such as {@code game-<id>-story-intro}, is approved. Returns the snail, or null
   * when none is shown.
   */
  private ImageView storyLine(LinearLayout parent, String line, boolean ending) {
    LinearLayout card = views.card(parent, c.surface());
    LinearLayout words = card;
    ImageView guide = views.wideScreen() ? views.picture(Look.mascot(ending)) : null;
    if (guide != null) {
      LinearLayout row = new LinearLayout(this);
      row.setOrientation(LinearLayout.HORIZONTAL);
      row.setGravity(Gravity.CENTER_VERTICAL);
      row.setBaselineAligned(false);
      card.addView(row, new LinearLayout.LayoutParams(-1, -2));
      // The cheering snail's hop rises into the card's padding rather than being cut off.
      card.setClipToPadding(false);
      card.setClipChildren(false);
      row.setClipChildren(false);
      int size = ending ? 150 : 110;
      LinearLayout.LayoutParams params =
          new LinearLayout.LayoutParams(views.dp(size), views.dp(size));
      params.setMarginEnd(views.dp(16));
      row.addView(guide, params);
      words = new LinearLayout(this);
      words.setOrientation(LinearLayout.VERTICAL);
      row.addView(words, new LinearLayout.LayoutParams(0, -2, 1));
    }
    speakers.add(views.body(words, line), gameClip(game, ending ? "story-ending" : "story-intro"));
    return guide;
  }

  /** Where a game card's title button goes, and where its labels and result go. */
  private record GameCard(LinearLayout top, LinearLayout details) {}

  /**
   * A game card with its picture on its subject's colour. On a wide screen the picture stands
   * beside everything; on a phone the title comes first, with the picture beside the details.
   */
  private GameCard gameCard(LinearLayout parent, GameDefinition entry) {
    LinearLayout card = views.card(parent, c.surface());
    boolean wide = views.wideScreen();
    LinearLayout title = card;
    LinearLayout row = card;
    if (wide) {
      card.setOrientation(LinearLayout.HORIZONTAL);
    } else {
      title = new LinearLayout(this);
      title.setOrientation(LinearLayout.VERTICAL);
      card.addView(title, new LinearLayout.LayoutParams(-1, -2));
      row = new LinearLayout(this);
      row.setOrientation(LinearLayout.HORIZONTAL);
      card.addView(row, new LinearLayout.LayoutParams(-1, -2));
    }
    row.setBaselineAligned(false);
    FrameLayout art = new FrameLayout(this);
    art.setBackground(views.rounded(subjectColour(entry), Look.RADIUS));
    int side = wide ? 176 : 96;
    LinearLayout.LayoutParams artParams =
        new LinearLayout.LayoutParams(views.dp(side), views.dp(side));
    artParams.topMargin = views.dp(wide ? 6 : 12);
    artParams.setMarginEnd(views.dp(wide ? 18 : 14));
    row.addView(art, artParams);
    ImageView picture = views.picture(Look.gamePicture(entry.id));
    if (picture == null) {
      picture = new ImageView(this);
      picture.setImageResource(gamePicture(entry));
      picture.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO);
    }
    int inset = views.dp(side / 24);
    FrameLayout.LayoutParams pictureParams = new FrameLayout.LayoutParams(-1, -1);
    pictureParams.setMargins(inset, inset, inset, inset);
    art.addView(picture, pictureParams);
    // The title is the single screen-reader target; the picture shares its tap action.
    art.setOnClickListener(view -> openGame(entry));
    art.setContentDescription(entry.title);
    art.setFocusable(false);
    art.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO);
    LinearLayout info = new LinearLayout(this);
    info.setOrientation(LinearLayout.VERTICAL);
    row.addView(info, new LinearLayout.LayoutParams(0, -2, 1));
    return new GameCard(wide ? info : title, info);
  }

  private int subjectColour(GameDefinition entry) {
    return c.subject(entry.classifications.isEmpty() ? "" : entry.classifications.get(0).subject);
  }

  /** A game's year and subject as labels: the same words as before, on the subject's colour. */
  private void tags(LinearLayout parent, GameDefinition entry) {
    // Side by side on a wide screen; stacked on a phone, so a long subject never splits a word.
    boolean wide = views.wideScreen();
    LinearLayout row = new LinearLayout(this);
    row.setOrientation(wide ? LinearLayout.HORIZONTAL : LinearLayout.VERTICAL);
    row.setGravity(wide ? Gravity.CENTER_VERTICAL : Gravity.START);
    views.add(parent, row, 10);
    row.addView(views.tag(entry.year, c.ink()), new LinearLayout.LayoutParams(-2, -2));
    if (entry.classificationLabel == null || entry.classificationLabel.isEmpty()) return;
    LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(-2, -2);
    if (wide) params.setMarginStart(views.dp(10));
    else params.topMargin = views.dp(6);
    row.addView(views.tag(entry.classificationLabel, subjectColour(entry)), params);
  }
}
