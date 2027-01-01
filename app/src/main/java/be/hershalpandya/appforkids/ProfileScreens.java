package be.hershalpandya.appforkids;

import android.app.AlertDialog;
import android.content.Context;
import android.graphics.Typeface;
import android.os.Build;
import android.text.format.Formatter;
import android.view.Gravity;
import android.view.View;
import android.widget.Button;
import android.widget.CompoundButton;
import android.widget.EditText;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.Switch;
import android.widget.TextView;
import java.text.DateFormat;
import java.util.ArrayList;
import java.util.Date;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;

/** The profile chooser and the parents' area behind the parent check. */
final class ProfileScreens {
  private final Context context;
  private final ScreenHost host;
  private final Views views;
  private final Dialogs dialogs;
  private final Look.Palette c = Look.COLORS;
  private String selectedParentChildId;
  private final Set<String> expandedGames = new HashSet<>();

  ProfileScreens(Context context, ScreenHost host, Views views, Dialogs dialogs) {
    this.context = context;
    this.host = host;
    this.views = views;
    this.dialogs = dialogs;
  }

  String selectedParentChildId() {
    return selectedParentChildId;
  }

  void restoreSelectedParentChildId(String id) {
    selectedParentChildId = id;
  }

  void renderChooser(LinearLayout content) {
    host.speakers()
        .add(views.title(content, context.getString(R.string.who_plays), 42), "who-plays");
    if (host.localData().profilesDamaged()) {
      views.body(content, context.getString(R.string.profiles_unreadable));
      views.button(
          content,
          context.getString(R.string.erase_damaged_profiles),
          20,
          false,
          () ->
              dialogs.parentCheck(
                  () ->
                      dialogs.showDialog(
                          new AlertDialog.Builder(context)
                              .setTitle(context.getString(R.string.erase_all_profiles_title))
                              .setMessage(context.getString(R.string.erase_all_profiles_message))
                              .setNegativeButton(R.string.cancel, null)
                              .setPositiveButton(
                                  R.string.erase,
                                  (d, w) -> {
                                    if (host.localData().eraseDamagedProfiles()) host.render();
                                  }))));
      return;
    }
    if (!host.localData().resultsReadable() || !host.localData().progressReadable())
      dialogs.recoveryButton(content, host.localData(), host::render);
    if (host.localData().children().isEmpty())
      host.speakers()
          .add(
              views.body(content, context.getString(R.string.ask_parent_to_add_child)),
              "ask-parent-to-add-child");
    childTiles(content, host.localData().children());
    host.speakers()
        .add(
            views.button(
                content,
                context.getString(R.string.add_child),
                24,
                false,
                () -> dialogs.parentCheck(this::addChild)),
            "add-child");
    host.speakers().add(parentsButton(content), "parents-area");
  }

  /** The children as large avatar tiles, so a child finds theirs by the picture. */
  private void childTiles(LinearLayout content, List<LocalData.Child> children) {
    if (children.isEmpty()) return;
    boolean wide = views.size().wide();
    boolean large = views.size().largeText();
    // One row of children leaves height for bigger faces.
    int picture = views.size().roomy() && children.size() <= 3 ? 172 : wide ? 140 : 96;
    int gap = views.dp(16);
    List<Button> tiles = new ArrayList<>();
    for (int i = 0; i < children.size(); i++) {
      LocalData.Child child = children.get(i);
      String avatarPath = defaultAvatarPath(child, i);
      Button tile = views.makeButton(child.name, 26, true, () -> host.chooseChild(child));
      tile.setTypeface(views.displayFace());
      tile.setCompoundDrawablesRelative(
          null, views.disc(avatarPath, R.drawable.symbol_child, picture), null, null);
      tile.setCompoundDrawablePadding(views.dp(8));
      tile.setPadding(views.dp(10), views.dp(16), views.dp(10), views.dp(12 + Look.DEPTH));
      tiles.add(tile);
    }
    // Fewer columns, then smaller words, until no name has to break inside a word.
    int available = views.dp(views.size().readingWidth() - 40);
    int columns = wide && !large ? 3 : !wide && large ? 1 : 2;
    float longest = 0;
    for (Button tile : tiles) longest = Math.max(longest, Views.longestWord(tile));
    while (columns > 1 && longest > textWidth(available, columns, gap)) columns--;
    for (Button tile : tiles) Views.fitWords(tile, textWidth(available, columns, gap));
    LinearLayout row = null;
    for (int i = 0; i < tiles.size(); i++) {
      if (i % columns == 0) {
        row = CellRow.create(context);
        views.add(content, row, 14);
      }
      CellRow.place(row, tiles.get(i), -1, gap);
    }
    // A short last row keeps its tiles the same width as the others.
    CellRow.fill(row, columns, -1, gap);
  }

  private float textWidth(int available, int columns, int gap) {
    // Less the tile's side padding and a little for rounding.
    return (available - gap * (columns - 1)) / (float) columns - views.dp(24);
  }

  private static String defaultAvatarPath(LocalData.Child child, int index) {
    if (child.avatar != null) return Avatars.path(child.avatar);
    return Avatars.ALL.get(index % Avatars.ALL.size()).path();
  }

  private static String defaultAvatarPath(LocalData.Child child, List<LocalData.Child> children) {
    if (child.avatar != null) return Avatars.path(child.avatar);
    int index = 0;
    for (int i = 0; i < children.size(); i++) {
      if (children.get(i).id.equals(child.id)) {
        index = i;
        break;
      }
    }
    return Avatars.ALL.get(index % Avatars.ALL.size()).path();
  }

  void renderParents(LinearLayout content) {
    Button back =
        views.withSymbol(
            views.makeButton(
                context.getString(R.string.back), 20, false, () -> host.show(Screen.CHOOSER)),
            R.drawable.symbol_back);
    if (views.size().wide()) {
      LinearLayout header = new LinearLayout(context);
      header.setOrientation(LinearLayout.HORIZONTAL);
      header.setGravity(Gravity.CENTER_VERTICAL);
      TextView heading = views.title(header, context.getString(R.string.parents_area), 38);
      heading.setLayoutParams(new LinearLayout.LayoutParams(0, -2, 1f));
      LinearLayout.LayoutParams backParams = new LinearLayout.LayoutParams(-2, -2);
      backParams.setMarginStart(views.dp(16));
      header.addView(back, backParams);
      views.add(content, header, 0);
    } else {
      views.title(content, context.getString(R.string.parents_area), 38);
      LinearLayout.LayoutParams backParams = new LinearLayout.LayoutParams(-2, -2);
      backParams.topMargin = views.dp(8);
      content.addView(back, backParams);
    }
    if (!host.localData().resultsReadable() || !host.localData().progressReadable()) {
      LinearLayout recoveryCard = views.card(content, c.surface());
      dialogs.recoveryButton(recoveryCard, host.localData(), host::render);
    }

    views.title(content, context.getString(R.string.parents_children_section), 28);
    List<LocalData.Child> children = host.localData().children();
    if (children.isEmpty()) {
      LinearLayout emptyCard = views.card(content, c.surface());
      views.body(emptyCard, context.getString(R.string.no_child_profiles));
    } else {
      LocalData.Child selected = resolveSelectedParentChild(children);
      if (children.size() > 1) {
        renderChildSelector(content, children, selected);
      }
      LinearLayout card = views.card(content, c.surface());
      renderChildHeader(card, selected, children);
      addProgressSummary(card, selected);
      TextView manageHeading = views.heading(card, context.getString(R.string.manage_profile), 22);
      ((LinearLayout.LayoutParams) manageHeading.getLayoutParams()).topMargin = views.dp(16);
      views.button(
          card,
          context.getString(R.string.reset_child, host.language().of(selected.name)),
          20,
          false,
          () -> confirmReset(selected));
      Button deleteButton =
          views.button(
              card,
              context.getString(R.string.delete_child, selected.name),
              20,
              false,
              () -> confirmDeletion(selected));
      ((LinearLayout.LayoutParams) deleteButton.getLayoutParams()).topMargin = views.dp(20);
      views.paint(deleteButton, Look.ATTENTION, Look.ATTENTION_EDGE, Look.ATTENTION_EDGE, 2);
    }

    LinearLayout settingsCard = views.card(content, c.surface());
    views.title(settingsCard, context.getString(R.string.parents_settings_section), 28);
    addSwitch(
        settingsCard,
        R.string.automatic_audio,
        host.localData().automaticAudioEnabled(),
        (button, enabled) -> host.localData().setAutomaticAudioEnabled(enabled));
    addSwitch(
        settingsCard,
        R.string.speaker_wait,
        host.localData().speakerWaitEnabled(),
        (button, enabled) -> host.localData().setSpeakerWaitEnabled(enabled));
    Switch softSounds =
        addSwitch(
            settingsCard,
            R.string.soft_sounds,
            host.localData().softSoundsEnabled(),
            (button, enabled) -> host.localData().setSoftSoundsEnabled(enabled));
    host.speakers().add(softSounds, ClipKeys.SOFT_SOUNDS);

    if (host.audio().downloads()) renderSounds(views.card(content, c.surface()));

    LinearLayout aboutCard = views.card(content, c.surface());
    views.title(aboutCard, context.getString(R.string.parents_about_section), 28);
    if (!BuildConfig.PRIVACY_POLICY_URL.isEmpty()) {
      views.button(
          aboutCard,
          context.getString(R.string.privacy_policy),
          20,
          false,
          host::openPrivacyPolicy);
    }
    views.body(aboutCard, context.getString(R.string.profiles_on_device));
    views.body(aboutCard, context.getString(R.string.symbols_credit));
  }

  /** The space the downloaded sounds take, and a way to get it back. */
  private void renderSounds(LinearLayout card) {
    views.title(card, context.getString(R.string.parents_sounds_section), 28);
    views.body(card, context.getString(R.string.sounds_explained, PackAudio.KEPT_GAMES));
    int games = host.audio().downloadedGames();
    if (games == 0) {
      views.body(card, context.getString(R.string.sounds_none));
      return;
    }
    String size = Formatter.formatShortFileSize(context, host.audio().downloadedBytes());
    views.body(
        card, context.getResources().getQuantityString(R.plurals.sounds_used, games, games, size));
    views.button(
        card, context.getString(R.string.delete_sounds), 20, false, this::confirmSoundDeletion);
  }

  private void confirmSoundDeletion() {
    dialogs.showDialog(
        new AlertDialog.Builder(context)
            .setTitle(R.string.delete_sounds_title)
            .setMessage(R.string.delete_sounds_message)
            .setNegativeButton(R.string.cancel, null)
            .setPositiveButton(
                R.string.delete,
                (dialog, which) -> {
                  host.audio().deleteDownloads();
                  host.render();
                }));
  }

  private LocalData.Child resolveSelectedParentChild(List<LocalData.Child> children) {
    if (selectedParentChildId != null) {
      for (LocalData.Child child : children) {
        if (child.id.equals(selectedParentChildId)) return child;
      }
    }
    LocalData.Child first = children.get(0);
    selectedParentChildId = first.id;
    return first;
  }

  private void renderChildSelector(
      LinearLayout content, List<LocalData.Child> children, LocalData.Child selected) {
    if (views.size().fitsTabs(children.size())) {
      LinearLayout row = CellRow.create(context);
      for (int i = 0; i < children.size(); i++) {
        LocalData.Child child = children.get(i);
        boolean active = child.id.equals(selected.id);
        Button tab =
            views.makeButton(
                child.name,
                20,
                active,
                () -> {
                  selectedParentChildId = child.id;
                  host.render();
                });
        CellRow.place(row, tab, -2, views.dp(8));
      }
      views.add(content, row, 12);
    } else {
      for (LocalData.Child child : children) {
        boolean active = child.id.equals(selected.id);
        views.button(
            content,
            child.name,
            20,
            active,
            () -> {
              selectedParentChildId = child.id;
              host.render();
            });
      }
    }
  }

  private void renderChildHeader(
      LinearLayout card, LocalData.Child child, List<LocalData.Child> children) {
    ImageView avatar = views.avatarPicture(defaultAvatarPath(child, children));
    LinearLayout header = new LinearLayout(context);
    header.setOrientation(LinearLayout.HORIZONTAL);
    header.setGravity(Gravity.CENTER_VERTICAL);
    LinearLayout.LayoutParams avatarParams =
        new LinearLayout.LayoutParams(views.dp(56), views.dp(56));
    avatarParams.setMarginEnd(views.dp(12));
    header.addView(avatar, avatarParams);
    TextView name = views.text(child.name, 24, c.ink());
    name.setTypeface(Typeface.create("sans-serif-black", Typeface.NORMAL));
    if (Build.VERSION.SDK_INT >= 28) {
      name.setAccessibilityHeading(true);
    }
    header.addView(name, new LinearLayout.LayoutParams(0, -2, 1f));
    views.add(card, header, 6);
  }

  private Switch addSwitch(
      LinearLayout content,
      int text,
      boolean checked,
      CompoundButton.OnCheckedChangeListener save) {
    Switch setting = new Switch(context);
    setting.setText(text);
    setting.setTextSize(20);
    setting.setMinHeight(views.dp(48));
    setting.setSwitchPadding(views.dp(12));
    setting.setChecked(checked);
    setting.setOnCheckedChangeListener(save);
    views.add(content, setting, 12);
    return setting;
  }

  void renderAvatarPicker(LinearLayout content) {
    views.title(content, context.getString(R.string.choose_avatar), 38);
    LocalData.Child current = host.selectedChild();
    int columns = views.size().wide() ? 4 : 3;
    int gap = views.dp(12);
    LinearLayout row = null;
    for (int i = 0; i < Avatars.ALL.size(); i++) {
      if (i % columns == 0) {
        row = CellRow.create(context);
        views.add(content, row, 12);
      }
      Avatars.Avatar avatar = Avatars.ALL.get(i);
      boolean selected = current != null && avatar.id().equals(current.avatar);
      String label = context.getString(avatar.labelRes());
      LinearLayout tile = new LinearLayout(context);
      tile.setOrientation(LinearLayout.VERTICAL);
      tile.setGravity(Gravity.CENTER);
      tile.setMinimumHeight(views.dp(96));
      tile.setPadding(views.dp(10), views.dp(12), views.dp(10), views.dp(12 + Look.DEPTH));
      tile.setBackground(
          selected
              ? views.raised(c.selection(), c.ink(), Look.RADIUS, Look.DEPTH, 4)
              : views.raised(c.surface(), c.edge(), Look.RADIUS, Look.DEPTH, 2));
      tile.setClickable(true);
      tile.setFocusable(true);
      tile.setSelected(selected);
      tile.setContentDescription(label);
      tile.setOnClickListener(
          v -> {
            if (host.chooseAvatar(avatar.id())) {
              host.show(Screen.CATALOGUE);
            } else {
              dialogs.showMessageDialog(R.string.save_failed);
            }
          });
      ImageView picture = views.picture(avatar.path());
      if (picture != null) {
        LinearLayout.LayoutParams imgParams =
            new LinearLayout.LayoutParams(views.dp(72), views.dp(72));
        imgParams.bottomMargin = views.dp(6);
        tile.addView(picture, imgParams);
      }
      TextView caption = views.text(label, 18, selected ? android.graphics.Color.WHITE : c.ink());
      caption.setGravity(Gravity.CENTER);
      caption.setTypeface(Typeface.create("sans-serif-medium", Typeface.NORMAL));
      tile.addView(caption, new LinearLayout.LayoutParams(-1, -2));
      CellRow.place(row, tile, -1, gap);
    }
    views.button(
        content, context.getString(R.string.back), 20, false, () -> host.show(Screen.CATALOGUE));
  }

  /**
   * A smaller control at the end of the chooser, set apart from the name buttons so a child does
   * not open it by mistake.
   */
  private Button parentsButton(LinearLayout content) {
    Button parents =
        views.makeButton(
            context.getString(R.string.parents_area),
            18,
            false,
            () -> dialogs.parentCheck(this::openParents));
    LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(-2, -2);
    params.topMargin = views.dp(56);
    params.gravity = Gravity.END;
    content.addView(parents, params);
    return parents;
  }

  private void openParents() {
    host.show(Screen.PARENTS);
  }

  private void addChild() {
    EditText name = new EditText(context);
    name.setSingleLine(true);
    name.setHint(R.string.child_name_hint);
    TextView error = views.text("", 18, c.ink());
    AlertDialog dialog =
        new AlertDialog.Builder(context)
            .setTitle(R.string.add_child)
            .setMessage(R.string.add_child_message)
            .setView(dialogs.dialogInput(name, error))
            .setNegativeButton(R.string.cancel, null)
            .setPositiveButton(R.string.add, null)
            .create();
    name.setId(View.generateViewId());
    dialog.setOnShowListener(
        ignored -> {
          // The prompt names the field, so TalkBack reads it rather than « Champ de texte ».
          TextView asked = dialog.findViewById(android.R.id.message);
          if (asked != null) asked.setLabelFor(name.getId());
          dialog
              .getButton(AlertDialog.BUTTON_POSITIVE)
              .setOnClickListener(
                  v -> {
                    LocalData.AddResult result =
                        host.localData().addChild(name.getText().toString());
                    if (result == LocalData.AddResult.INVALID) {
                      dialogs.showDialogError(
                          error, context.getString(R.string.child_name_invalid));
                      return;
                    }
                    if (result == LocalData.AddResult.DUPLICATE) {
                      dialogs.showDialogError(
                          error, context.getString(R.string.child_name_duplicate));
                      return;
                    }
                    if (result == LocalData.AddResult.FAILED) {
                      dialogs.showDialogError(error, context.getString(R.string.save_failed));
                      return;
                    }
                    dialog.dismiss();
                    host.render();
                  });
        });
    dialogs.showForInput(dialog, name);
  }

  private void confirmDeletion(LocalData.Child child) {
    dialogs.showDialog(
        new AlertDialog.Builder(context)
            .setTitle(context.getString(R.string.delete_child_title, child.name))
            .setMessage(R.string.delete_child_message)
            .setNegativeButton(R.string.cancel, null)
            .setPositiveButton(
                R.string.delete,
                (dialog, which) -> {
                  LocalData.DeleteResult result = host.localData().deleteChild(child);
                  if (result == LocalData.DeleteResult.UNREADABLE) {
                    dialogs.showMessageDialog(R.string.results_progress_unreadable);
                    return;
                  }
                  if (result == LocalData.DeleteResult.FAILED) {
                    dialogs.showMessageDialog(R.string.delete_failed);
                    return;
                  }
                  host.render();
                }));
  }

  private static final class InProgressGame {
    final GameDefinition entry;
    final Round resumed;
    final int seconds;

    InProgressGame(GameDefinition entry, Round resumed, int seconds) {
      this.entry = entry;
      this.resumed = resumed;
      this.seconds = seconds;
    }
  }

  private static final class CompletedGame {
    final GameDefinition entry;
    final LocalData.ResultStatus status;
    final LocalData.Result result;

    CompletedGame(GameDefinition entry, LocalData.ResultStatus status, LocalData.Result result) {
      this.entry = entry;
      this.status = status;
      this.result = result;
    }
  }

  private void addProgressSummary(LinearLayout card, LocalData.Child child) {
    boolean resultsReadable = host.localData().resultsReadable();
    if (!resultsReadable) {
      views.body(card, context.getString(R.string.results_unreadable));
    }
    List<InProgressGame> inProgress = new ArrayList<>();
    List<CompletedGame> completed = new ArrayList<>();
    int totalAttempts = 0;
    Map<String, ExerciseProgress> places = host.localData().progressFor(child);
    for (GameDefinition entry : host.games()) {
      if (resultsReadable) {
        LocalData.ResultStatus status =
            host.localData().resultStatus(child, entry.id, entry.revision);
        if (status == LocalData.ResultStatus.CURRENT) {
          LocalData.Result result = host.localData().result(child, entry.id, entry.revision);
          if (result != null) {
            completed.add(new CompletedGame(entry, status, result));
            totalAttempts += result.attempts;
          }
        } else if (status == LocalData.ResultStatus.PREVIOUS) {
          completed.add(new CompletedGame(entry, status, null));
        }
      }
      ExerciseProgress saved = places.get(entry.id);
      Round resumed = host.resumeRound(entry, saved);
      if (resumed != null) {
        inProgress.add(new InProgressGame(entry, resumed, saved.seconds));
      }
    }
    if (inProgress.isEmpty() && completed.isEmpty()) {
      if (resultsReadable) views.body(card, context.getString(R.string.no_games_started));
      return;
    }

    List<String> summaryParts = new ArrayList<>();
    if (!completed.isEmpty()) {
      summaryParts.add(
          context
              .getResources()
              .getQuantityString(
                  R.plurals.child_summary_completed, completed.size(), completed.size()));
    }
    if (!inProgress.isEmpty()) {
      summaryParts.add(
          context
              .getResources()
              .getQuantityString(
                  R.plurals.child_summary_in_progress, inProgress.size(), inProgress.size()));
    }
    if (totalAttempts > 0) {
      summaryParts.add(attemptCount(totalAttempts));
    }
    if (!summaryParts.isEmpty()) {
      TextView summary = views.text(String.join(" · ", summaryParts), 18, c.ink());
      views.add(card, summary, 8);
    }

    if (!inProgress.isEmpty()) {
      TextView heading = views.heading(card, context.getString(R.string.in_progress_games), 22);
      ((LinearLayout.LayoutParams) heading.getLayoutParams()).topMargin = views.dp(12);
      for (InProgressGame item : inProgress) {
        TextView title = views.text(item.entry.title, 19, c.ink());
        title.setTypeface(Typeface.create("sans-serif-medium", Typeface.BOLD));
        views.add(card, title, 8);
        TextView status =
            views.text(
                views.progressLabel(item.resumed) + PlayTimer.suffix(context, item.seconds),
                18,
                c.ink());
        views.add(card, status, 2);
      }
    }

    if (!completed.isEmpty()) {
      TextView heading = views.heading(card, context.getString(R.string.completed_games), 22);
      ((LinearLayout.LayoutParams) heading.getLayoutParams()).topMargin = views.dp(14);
      Map<String, List<CompletedGame>> bySubject = new LinkedHashMap<>();
      for (CompletedGame item : completed) {
        String subject =
            item.entry.classifications.isEmpty()
                ? context.getString(R.string.unclassified)
                : item.entry.classifications.get(0).subjectLabel;
        List<CompletedGame> bucket = bySubject.get(subject);
        if (bucket == null) {
          bucket = new ArrayList<>();
          bySubject.put(subject, bucket);
        }
        bucket.add(item);
      }
      for (Map.Entry<String, List<CompletedGame>> group : bySubject.entrySet()) {
        TextView subjectHeading = views.text(group.getKey(), 20, c.ink());
        subjectHeading.setTypeface(Typeface.create("sans-serif-black", Typeface.NORMAL));
        views.add(card, subjectHeading, 12);
        for (CompletedGame item : group.getValue()) {
          renderCompletedGame(card, child, item);
        }
      }
    }
  }

  private void renderCompletedGame(LinearLayout card, LocalData.Child child, CompletedGame item) {
    TextView title = views.text(item.entry.title, 19, c.ink());
    title.setTypeface(Typeface.create("sans-serif-medium", Typeface.BOLD));
    views.add(card, title, 10);
    if (item.status == LocalData.ResultStatus.PREVIOUS) {
      views.add(
          card, views.text(context.getString(R.string.previous_version_done), 18, c.ink()), 2);
      return;
    }
    LocalData.Result result = item.result;
    if (result.scored) {
      String bestLine =
          context.getString(
              R.string.parents_best_score,
              result.score,
              result.maximum,
              PlayTimer.suffix(context, result.seconds),
              attemptCount(result.attempts));
      views.add(card, views.text(bestLine, 18, c.ink()), 2);
    } else {
      String unscoredLine =
          context.getString(R.string.parents_unscored, attemptCount(result.attempts));
      views.add(card, views.text(unscoredLine, 18, c.ink()), 2);
    }
    if (result.scored && result.attempts > 1 && !result.history.isEmpty()) {
      LocalData.Attempt latest = result.history.get(0);
      String latestLine =
          context.getString(
              R.string.parents_latest_attempt, latest.score, latest.maximum, attemptSuffix(latest));
      views.add(card, views.text(latestLine, 17, c.ink()), 2);
    }
    if (!result.history.isEmpty()) {
      String key = child.id + ":" + item.entry.id;
      boolean expanded = expandedGames.contains(key);
      String toggleLabel =
          expanded
              ? context.getString(R.string.hide_attempts)
              : context.getString(R.string.show_attempts, result.history.size());
      views.button(
          card,
          toggleLabel,
          18,
          false,
          () -> {
            if (!expandedGames.add(key)) expandedGames.remove(key);
            host.render();
          });
      if (expanded) {
        for (int i = 0; i < result.history.size(); i++) {
          LocalData.Attempt attempt = result.history.get(i);
          String rowText =
              context.getString(
                  R.string.parents_attempt_item,
                  result.attempts - i,
                  attempt.score,
                  attempt.maximum,
                  attemptSuffix(attempt));
          TextView row = views.text(rowText, 17, c.ink());
          row.setPadding(views.dp(12), 0, 0, 0);
          views.add(card, row, 4);
        }
      }
    }
  }

  private String attemptCount(int attempts) {
    return context.getResources().getQuantityString(R.plurals.attempt_count, attempts, attempts);
  }

  private String attemptSuffix(LocalData.Attempt attempt) {
    StringBuilder suffix = new StringBuilder(PlayTimer.suffix(context, attempt.seconds));
    if (attempt.completedAtMillis > 0) {
      String date =
          DateFormat.getDateInstance(DateFormat.SHORT, Locale.forLanguageTag(AppProfile.LOCALE))
              .format(new Date(attempt.completedAtMillis));
      suffix.append(" · ").append(date);
    }
    return suffix.toString();
  }

  private void confirmReset(LocalData.Child child) {
    dialogs.showDialog(
        new AlertDialog.Builder(context)
            .setTitle(context.getString(R.string.reset_child_title, host.language().of(child.name)))
            .setMessage(R.string.reset_child_message)
            .setNegativeButton(R.string.cancel, null)
            .setPositiveButton(
                R.string.reset,
                (dialog, which) -> {
                  if (host.localData().resetResults(child)) {
                    host.render();
                    return;
                  }
                  dialogs.showMessageDialog(R.string.reset_failed);
                }));
  }
}
