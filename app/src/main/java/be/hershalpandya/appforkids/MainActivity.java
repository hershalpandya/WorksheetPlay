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
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.SystemClock;
import android.util.Log;
import android.view.Gravity;
import android.view.MotionEvent;
import android.widget.Button;
import android.widget.FrameLayout;
import android.widget.ImageButton;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;
import androidx.core.graphics.Insets;
import androidx.core.util.Function;
import androidx.core.view.ViewCompat;
import androidx.core.view.WindowCompat;
import androidx.core.view.WindowInsetsCompat;
import androidx.core.view.WindowInsetsControllerCompat;
import java.io.File;
import java.io.IOException;
import java.io.InputStream;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import org.json.JSONException;
import org.json.JSONObject;

public final class MainActivity extends Activity implements ScreenHost {

  /**
   * From the third school year (P3, Leerjaar 3, Class 3) a game's 🔊 buttons wait a moment, so the
   * child tries reading first. Every app lists its grades from the first year, so this is index 2.
   */
  private static final int FIRST_READ_FIRST_GRADE = 2;

  /** The app's colours ({@link Look}). */
  private final Look.Palette c = Look.COLORS;

  private Pictures pictures;

  private Views views;

  private List<GameDefinition> games;
  private List<GameSeries.Series> series = List.of();
  private String previewMessage;
  private Screen screen = Screen.CATALOGUE;
  private PlaySession session;
  private ScrollView scroll;

  /** The page's top row and the app's name in it, which the game list adds to. */
  private LinearLayout brand;

  private TextView brandName;

  private LocalData localData;
  private ReadAloudPlayer readAloud;
  private ReadAloudSpeakers speakers;

  /**
   * True only while a screen is drawn right after the child's own answer or finish, so the snail
   * cheers then and stays still when the same screen is rebuilt, as after a rotation (#221).
   */
  private boolean cheerEarned;

  /** Replaced by tests to simulate a preferences write failure. */
  static Function<MainActivity, LocalData> localDataFactory = LocalData::open;

  @FunctionalInterface
  interface CatalogueLoader {
    List<GameDefinition> load(Context context) throws IOException, JSONException;
  }

  /** Replaced by tests to simulate an unreadable bundled catalogue. */
  static CatalogueLoader catalogueLoader = GameDefinition::loadCatalogue;

  /** The registered back callback on Android 13 and later; null while Back leaves the app. */
  private Object backCallback;

  private Dialogs dialogs;
  private ProfileScreens profileScreens;
  private CatalogueScreens catalogueScreens;
  private GameScreens gameScreens;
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
    dialogs = new Dialogs(this, views);
    profileScreens = new ProfileScreens(this, this, views, dialogs);
    gameScreens = new GameScreens(this, this, views, pictures);
    catalogueScreens = new CatalogueScreens(this, this, views, dialogs);
    speakers =
        new ReadAloudSpeakers(
            readAloud,
            views.readAloudRing(),
            views.readAloudBand(),
            views::placeSpeaker,
            views.dp(4));
    localData = localDataFactory.apply(this);
    configureSystemBars();
    GameDefinition.Archives archives = GameDefinition.loadArchives(this);
    session =
        new PlaySession(localData, archives, BuildConfig.PREVIEW, SystemClock::elapsedRealtime);
    try {
      games = catalogueLoader.load(this);
      series = GameSeries.load(this);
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
          if (child.id.equals(childId)) session.setChild(child);
        }
        if (!localData.profilesDamaged()
            && (session.child() != null
                || Screen.CHOOSER.name().equals(savedState.getString("screen"))
                || Screen.PARENTS.name().equals(savedState.getString("screen")))) {
          restoreScreen(savedState);
        }
      }
    }
    startSpeakerScreen();
    render();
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

  @Override
  public Round resumeRound(GameDefinition current, ExerciseProgress saved) {
    return session.resumeRound(current, saved);
  }

  @Override
  public Object onRetainNonConfigurationInstance() {
    // A configuration change can resume the round, but a fresh process starts at the chooser.
    return Boolean.TRUE;
  }

  /**
   * Restores a catalogue filter and redraws. Tests use it to reach a filter only a restored state
   * can hold, such as one that matches no game.
   */
  void restoreCatalogueFilter(CatalogueFilter filter) {
    catalogueScreens.restoreFilter(filter);
    render();
  }

  private void restoreScreen(Bundle state) {
    screen = Screen.valueOf(state.getString("screen", Screen.CATALOGUE.name()));
    catalogueScreens.restoreFilter(CatalogueFilter.restore(state::getString));
    catalogueScreens.restoreOpenSeries(state.getString("openSeries"));
    profileScreens.restoreSelectedParentChildId(state.getString("selectedParentChildId"));
    if (!screen.isGame()) return;

    GameDefinition current = currentGame(state.getString("game"));
    if (current == null) {
      screen = Screen.CATALOGUE;
      return;
    }
    if (screen == Screen.INSTRUCTIONS) {
      session.open(current);
      return;
    }

    // The round comes back from the same saved place a child resumes from the catalogue.
    ExerciseProgress saved = savedRound(state.getString("round"));
    if (!session.restoreRound(current, saved, screen == Screen.COMPLETE)) {
      screen = Screen.INSTRUCTIONS;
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
    if (session.child() != null) state.putString("childId", session.child().id);
    for (Map.Entry<String, String> choice : catalogueScreens.filter().saved().entrySet()) {
      state.putString(choice.getKey(), choice.getValue());
    }
    if (catalogueScreens.openSeriesId() != null) {
      state.putString("openSeries", catalogueScreens.openSeriesId());
    }
    if (profileScreens.selectedParentChildId() != null) {
      state.putString("selectedParentChildId", profileScreens.selectedParentChildId());
    }
    if (session.game() != null) state.putString("game", session.game().id);
    if (session.round() != null) {
      try {
        state.putString("round", session.round().progress().toJson().toString());
      } catch (JSONException error) {
        Log.e("AppForKids", "Could not keep the round's place", error);
      }
    }
    if (pendingSaveFailureDialog) state.putBoolean("pendingSaveFailureDialog", true);
  }

  /** Where Back goes from the current screen; null leaves the app. */
  private Screen backTarget() {
    if (games == null) return null;
    // The preview has no children, so its catalogue is the first screen.
    if (BuildConfig.PREVIEW && screen == Screen.CATALOGUE) return null;
    if (screen.isGame() && catalogueScreens.openSeriesId() != null) return Screen.SERIES;
    return screen.back();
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
    speakers.startScreen(readFirst() && localData.speakerWaitEnabled());
  }

  /**
   * P3 and later games ask the child to read first: each 🔊 waits before it can be tapped, unless a
   * parent turned the wait off, and nothing is read by itself (#124, #191).
   */
  private boolean readFirst() {
    return screen.isGame()
        && session.game() != null
        && GameDefinition.gradeIndex(session.game().year) >= FIRST_READ_FIRST_GRADE;
  }

  @Override
  public void show(Screen next) {
    // Leaving a game for the catalogue keeps the seconds played since the last answer.
    boolean leavingRound = screen == Screen.ROUND && next != Screen.ROUND;
    PlaySession.Save left = leavingRound ? session.leave() : PlaySession.Save.OK;
    screen = next;
    if (next == Screen.CATALOGUE) catalogueScreens.clearOpenSeries();
    session.endReview();
    if (next == Screen.ROUND) session.startTimer();
    else session.stopTimer();
    reportSave(left);
    startSpeakerScreen();
    // Only a finished round reaches the end screen through show(), so its snail cheers once.
    render(next == Screen.COMPLETE);
    if (next == Screen.INSTRUCTIONS) {
      playAutomatically(ClipKeys.instructions(session.game().id), session.game().instructions);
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
  @Override
  public void readAnswer(
      boolean correct, int itemIndex, String feedback, GamePresentation presentation) {
    if (correct) return;
    if (readAloud.hasApprovedClip(presentation, feedback)) {
      playAutomatically(presentation.clip(), feedback);
    } else {
      playAutomatically(ClipKeys.retry(session.game().id, itemIndex + 1), feedback);
    }
  }

  @Override
  public void render() {
    render(false);
  }

  /**
   * Draws the current screen. {@code fresh} is true when the child's own answer or finish led here,
   * so the feedback is announced and the snail cheers; a rebuild of the same screen passes false.
   */
  @Override
  public void render(boolean fresh) {
    cheerEarned = fresh;
    try {
      renderScreen(fresh);
    } finally {
      cheerEarned = false;
    }
  }

  private void renderScreen(boolean fresh) {
    updateBackCallback();
    boolean gameList =
        screen == Screen.HOME || screen == Screen.CATALOGUE || screen == Screen.SERIES;
    LinearLayout content =
        page(screen.isGame() ? Width.GAME : gameList ? Width.CATALOGUE : Width.READING);
    // Only on the game list: during a game, a stray tap here would lose the round.
    if (!BuildConfig.PREVIEW && session.child() != null && gameList) {
      childHeader(content, session.child());
    }
    switch (screen) {
      case CHOOSER:
        profileScreens.renderChooser(content);
        break;
      case PARENTS:
        profileScreens.renderParents(content);
        break;
      case AVATAR_PICKER:
        profileScreens.renderAvatarPicker(content);
        break;
      case HOME:

      case CATALOGUE:
        catalogueScreens.renderCatalogue(content);
        break;
      case SERIES:
        catalogueScreens.renderSeries(content);
        break;
      case FILTERS:
      case FILTER_YEAR:
      case FILTER_SUBJECT:
      case FILTER_TOPIC:
        catalogueScreens.renderFilters(content);
        break;
      case INSTRUCTIONS:
        gameScreens.renderInstructions(content);
        break;
      case ROUND:
        gameScreens.renderRoundScreen(content, fresh);
        break;
      case COMPLETE:
        gameScreens.renderComplete(content);
        break;
    }
    speakers.refresh();
  }

  /**
   * Who is playing, beside the app's name: all on one row on a wide screen, so the games start
   * higher. A phone or enlarged text takes a second row rather than squeezing.
   */
  private void childHeader(LinearLayout content, LocalData.Child child) {
    boolean wide = views.wideScreen();
    String playing = getString(R.string.playing_for, child.name);
    TextView who = views.text(playing, 22, c.ink());
    // A very long word in a name takes the second row too, where there is more room.
    int screenDp = Math.min(getResources().getConfiguration().screenWidthDp, wide ? 1200 : 720);
    // A smaller tablet has no room for the name between the app's name and the button.
    boolean oneRow =
        views.extraWideScreen()
            && !views.largeText()
            && Views.longestWord(who) <= views.dp(screenDp - 840);
    // Less the page's sides, the plate's and, beside it, the button.
    int roomDp = screenDp - (oneRow ? 800 : wide ? 560 : 64);
    Views.fitWords(who, views.dp(roomDp));
    ImageButton avatar = new ImageButton(this);
    avatar.setContentDescription(getString(R.string.my_avatar));
    avatar.setScaleType(ImageView.ScaleType.FIT_CENTER);
    avatar.setBackground(views.raised(c.surface(), c.edge(), Look.RADIUS, Look.DEPTH, 2));
    avatar.setPadding(views.dp(6), views.dp(6), views.dp(6), views.dp(6 + Look.DEPTH));
    android.graphics.Bitmap bitmap = pictures.get(Avatars.path(child.avatar));
    if (bitmap != null) avatar.setImageBitmap(bitmap);
    else avatar.setImageResource(R.drawable.symbol_child);
    avatar.setOnClickListener(v -> show(Screen.AVATAR_PICKER));
    LinearLayout.LayoutParams avatarParams =
        new LinearLayout.LayoutParams(views.dp(56), views.dp(56 + Look.DEPTH));
    avatarParams.setMarginStart(views.dp(oneRow ? 32 : 12));
    if (wide) brandName.setLayoutParams(withStartMargin(-2, 0, 12));
    brand.addView(avatar, avatarParams);

    Button change =
        views.withSymbol(
            views.makeButton(getString(R.string.change_child), 20, false, this::changeChild),
            R.drawable.symbol_change_child);
    if (!wide) {
      who.setTextColor(c.onPage());
      views.add(content, who, 4);
      views.add(content, change, 12);
    } else {
      LinearLayout row = brand;
      if (!oneRow) {
        row = new LinearLayout(this);
        row.setOrientation(LinearLayout.HORIZONTAL);
        row.setGravity(Gravity.CENTER_VERTICAL);
        row.setBaselineAligned(false);
        views.add(content, row, 6);
      }
      // The plate hugs the name; the room left over stays before the button.
      LinearLayout room = new LinearLayout(this);
      views.plate(who);
      room.addView(who, new LinearLayout.LayoutParams(-2, -2));
      row.addView(room, withStartMargin(0, 1, oneRow ? 12 : 0));
      row.addView(change, withStartMargin(-2, 0, 12));
    }
    speakers.add(change, "change-child");
  }

  private LinearLayout.LayoutParams withStartMargin(int width, float weight, int marginDp) {
    LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(width, -2, weight);
    params.setMarginStart(views.dp(marginDp));
    return params;
  }

  private void changeChild() {
    catalogueScreens.clearOpenSeries();
    session.setChild(null);
    session.close();
    show(Screen.CHOOSER);
  }

  @Override
  public boolean chooseAvatar(String avatarId) {
    LocalData.Child current = selectedChild();
    if (current == null) return false;
    if (!localData.setChildAvatar(current, avatarId)) return false;
    session.setChild(localData.childById(current.id));
    return true;
  }

  @Override
  public void openPrivacyPolicy() {
    Uri policy =
        Uri.parse(BuildConfig.PRIVACY_POLICY_URL)
            .buildUpon()
            .fragment(Locale.forLanguageTag(AppProfile.LOCALE).getLanguage())
            .build();
    try {
      startActivity(new Intent(Intent.ACTION_VIEW, policy));
    } catch (ActivityNotFoundException exception) {
      dialogs.showDialog(
          new AlertDialog.Builder(this)
              .setTitle(R.string.privacy_policy)
              .setMessage(policy.toString())
              .setPositiveButton(R.string.ok, null));
    }
  }

  @Override
  public void openGame(GameDefinition entry) {
    show(session.openGame(entry) ? Screen.ROUND : Screen.INSTRUCTIONS);
  }

  /** Tells the child when a write failed; while the app is paused, when it comes back. */
  private void reportSave(PlaySession.Save save) {
    if (save == PlaySession.Save.OK) return;
    if (paused) {
      pendingSaveFailureDialog = true;
    } else {
      dialogs.showMessageDialog(
          save == PlaySession.Save.RESULT_FAILED
              ? R.string.result_save_failed
              : R.string.progress_save_failed);
    }
  }

  private void showSaveFailureDialog() {
    dialogs.showMessageDialog(R.string.progress_save_failed);
  }

  @Override
  public boolean answer(String choice) {
    PlaySession.MoveOutcome outcome = session.answer(choice);
    reportSave(outcome.save());
    return outcome.accepted();
  }

  @Override
  public boolean advance() {
    PlaySession.AdvanceOutcome outcome = session.advance();
    reportSave(outcome.save());
    return outcome.moved();
  }

  @Override
  public void selectTile(int tile) {
    reportSave(session.selectTile(tile));
  }

  @Override
  public boolean attemptTarget(int target) {
    PlaySession.MoveOutcome outcome = session.attemptTarget(target);
    reportSave(outcome.save());
    return outcome.accepted();
  }

  @Override
  public void showEnd() {
    if (screen != Screen.ROUND) return;
    PlaySession.Save saved = session.finish();
    if (saved == PlaySession.Save.OK) {
      show(Screen.COMPLETE);
    } else {
      reportSave(saved);
    }
  }

  @Override
  public int reviewPosition() {
    return session.reviewPosition();
  }

  @Override
  public void review(int position) {
    session.review(position);
    render();
  }

  @Override
  public void endReview() {
    session.endReview();
    render();
  }

  private LanguageText language;

  /** The app language's rules for names and worksheet rows, read once from its strings. */
  @Override
  public LanguageText language() {
    if (language == null) language = new LanguageText(getResources());
    return language;
  }

  @Override
  public void startRound() {
    session.start(currentGame(session.game().id));
    show(Screen.ROUND);
  }

  @Override
  public List<GameDefinition> games() {
    return games;
  }

  @Override
  public List<GameSeries.Series> series() {
    return series;
  }

  @Override
  public LocalData localData() {
    return localData;
  }

  @Override
  public ReadAloudPlayer readAloud() {
    return readAloud;
  }

  @Override
  public ReadAloudSpeakers speakers() {
    return speakers;
  }

  @Override
  public LocalData.Child selectedChild() {
    return session.child();
  }

  @Override
  public Screen screen() {
    return screen;
  }

  @Override
  public GameDefinition game() {
    return session.game();
  }

  @Override
  public Round round() {
    return session.round();
  }

  @Override
  public boolean cheerEarned() {
    return cheerEarned;
  }

  @Override
  public void chooseChild(LocalData.Child child) {
    session.setChild(child);
    show(Screen.CATALOGUE);
  }

  @Override
  public void announce(String message) {
    scroll.announceForAccessibility(message);
  }

  /**
   * How wide a page may grow: a readable column, or the full tablet width for the game list and for
   * a game.
   */
  private enum Width {
    READING,
    CATALOGUE,
    GAME
  }

  @Override
  protected void onPause() {
    paused = true;
    readAloud.stop();
    speakers.pause();
    if (screen == Screen.ROUND && session.round() != null) reportSave(session.leave());
    super.onPause();
  }

  @Override
  protected void onDestroy() {
    dialogs.dismissActiveDialog();
    speakers.clear();
    super.onDestroy();
  }

  @Override
  protected void onResume() {
    super.onResume();
    paused = false;
    speakers.resume();
    if (screen == Screen.ROUND) session.startTimer();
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
            allowed != Width.READING && views.wideScreen() ? 1200 : 720);
    // On a wide screen a game page fills the height, so its panels can use all of it.
    int height = allowed == Width.GAME && views.wideScreen() ? -1 : -2;
    frame.addView(
        content, new FrameLayout.LayoutParams(views.dp(width), height, Gravity.CENTER_HORIZONTAL));
    setContentView(scroll);
    views.pageRoot(content);
    // The app's name beside its guide: decoration only, outside every task.
    // A round and its end show the snail's trail in its place.
    brand = new LinearLayout(this);
    brand.setOrientation(LinearLayout.HORIZONTAL);
    brand.setGravity(Gravity.CENTER_VERTICAL);
    if (screen != Screen.ROUND && screen != Screen.COMPLETE)
      content.addView(brand, new LinearLayout.LayoutParams(-1, -2));
    ImageView guide = views.picture(Look.mascot(false));
    if (guide != null)
      brand.addView(guide, new LinearLayout.LayoutParams(views.dp(64), views.dp(64)));
    String appName = getApplicationInfo().loadLabel(getPackageManager()).toString();
    brandName = views.text(appName, 26, c.brand());
    brandName.setTypeface(Typeface.create("sans-serif-black", Typeface.NORMAL));
    brandName.setTag(LOGOTYPE);
    LinearLayout.LayoutParams identityParams = new LinearLayout.LayoutParams(0, -2, 1f);
    identityParams.setMarginStart(views.dp(guide != null ? 12 : 0));
    brand.addView(brandName, identityParams);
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
}
