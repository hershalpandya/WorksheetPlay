package be.hershalpandya.appforkids;

import android.app.AlertDialog;
import android.content.Context;
import android.graphics.Typeface;
import android.os.Build;
import android.view.Gravity;
import android.view.View;
import android.widget.Button;
import android.widget.CompoundButton;
import android.widget.EditText;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.Space;
import android.widget.Switch;
import android.widget.TextView;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;

/** The profile chooser and the parents' area behind the parent check. */
final class ProfileScreens {
  private final Context context;
  private final ScreenHost host;
  private final Views views;
  private final Dialogs dialogs;
  private final Look.Palette c = Look.COLORS;

  /** Off the chooser, on its way to the parents' area; named here so its words are kept. */
  static final int PROFILES_NOTE = R.string.profiles_on_device;

  ProfileScreens(Context context, ScreenHost host, Views views, Dialogs dialogs) {
    this.context = context;
    this.host = host;
    this.views = views;
    this.dialogs = dialogs;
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
    boolean wide = views.wideScreen();
    boolean large = views.largeText();
    int picture = wide ? 140 : 96;
    int gap = views.dp(16);
    List<Button> tiles = new ArrayList<>();
    for (LocalData.Child child : children) {
      Button tile = views.makeButton(child.name, 26, true, () -> host.chooseChild(child));
      tile.setTypeface(views.displayFace());
      tile.setCompoundDrawablesRelative(
          null,
          views.disc(Avatars.path(child.avatar), R.drawable.symbol_child, picture),
          null,
          null);
      tile.setCompoundDrawablePadding(views.dp(8));
      tile.setPadding(views.dp(10), views.dp(16), views.dp(10), views.dp(12 + Look.DEPTH));
      tiles.add(tile);
    }
    // Fewer columns, then smaller words, until no name has to break inside a word.
    int screen = context.getResources().getConfiguration().screenWidthDp;
    int available = views.dp(Math.min(screen, 720) - 40);
    int columns = wide && !large ? 3 : !wide && large ? 1 : 2;
    float longest = 0;
    for (Button tile : tiles) longest = Math.max(longest, Views.longestWord(tile));
    while (columns > 1 && longest > textWidth(available, columns, gap)) columns--;
    for (Button tile : tiles) Views.fitWords(tile, textWidth(available, columns, gap));
    LinearLayout row = null;
    for (int i = 0; i < tiles.size(); i++) {
      if (i % columns == 0) {
        row = new LinearLayout(context);
        row.setOrientation(LinearLayout.HORIZONTAL);
        row.setBaselineAligned(false);
        views.add(content, row, 14);
      }
      LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(0, -1, 1);
      if (i % columns > 0) params.setMarginStart(gap);
      row.addView(tiles.get(i), params);
    }
    // A short last row keeps its tiles the same width as the others.
    for (int i = tiles.size(); i % columns != 0; i++) {
      LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(0, -1, 1);
      params.setMarginStart(gap);
      row.addView(new Space(context), params);
    }
  }

  private float textWidth(int available, int columns, int gap) {
    // Less the tile's side padding and a little for rounding.
    return (available - gap * (columns - 1)) / (float) columns - views.dp(24);
  }

  void renderParents(LinearLayout content) {
    views.heading(content, context.getString(R.string.parents_area), 38);
    if (!BuildConfig.PRIVACY_POLICY_URL.isEmpty())
      views.button(
          content, context.getString(R.string.privacy_policy), 20, false, host::openPrivacyPolicy);
    addSwitch(
        content,
        R.string.automatic_audio,
        host.localData().automaticAudioEnabled(),
        (button, enabled) -> host.localData().setAutomaticAudioEnabled(enabled));
    addSwitch(
        content,
        R.string.speaker_wait,
        host.localData().speakerWaitEnabled(),
        (button, enabled) -> host.localData().setSpeakerWaitEnabled(enabled));
    if (!host.localData().resultsReadable() || !host.localData().progressReadable())
      dialogs.recoveryButton(content, host.localData(), host::render);
    if (host.localData().children().isEmpty())
      views.body(content, context.getString(R.string.no_child_profiles));
    for (LocalData.Child child : host.localData().children()) {
      LinearLayout card = views.card(content, c.surface());
      ImageView avatar = child.avatar == null ? null : views.picture(Avatars.path(child.avatar));
      if (avatar == null) {
        avatar = new ImageView(context);
        avatar.setImageResource(R.drawable.symbol_child);
        avatar.setScaleType(ImageView.ScaleType.FIT_CENTER);
        avatar.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO);
      }
      LinearLayout header = new LinearLayout(context);
      header.setOrientation(LinearLayout.HORIZONTAL);
      header.setGravity(Gravity.CENTER_VERTICAL);
      LinearLayout.LayoutParams avatarParams =
          new LinearLayout.LayoutParams(views.dp(56), views.dp(56));
      avatarParams.setMarginEnd(views.dp(12));
      header.addView(avatar, avatarParams);
      TextView name = views.text(child.name, 28, c.ink());
      name.setTypeface(Typeface.create("sans-serif-black", Typeface.NORMAL));
      if (Build.VERSION.SDK_INT >= 28) {
        name.setAccessibilityHeading(true);
      }
      header.addView(name, new LinearLayout.LayoutParams(0, -2, 1f));
      views.add(card, header, 6);
      addProgressSummary(card, child);
      views.button(
          card,
          context.getString(R.string.delete_child, child.name),
          20,
          false,
          () -> confirmDeletion(child));
      views.button(
          card,
          context.getString(R.string.reset_child, host.language().of(child.name)),
          20,
          false,
          () -> confirmReset(child));
    }
    views.body(content, context.getString(R.string.symbols_credit));
    views.button(
        content, context.getString(R.string.back), 20, false, () -> host.show(Screen.CHOOSER));
  }

  private void addSwitch(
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
  }

  void renderAvatarPicker(LinearLayout content) {
    views.title(content, context.getString(R.string.choose_avatar), 38);
    LocalData.Child current = host.selectedChild();
    int columns = views.wideScreen() ? 4 : 3;
    int gap = views.dp(12);
    LinearLayout row = null;
    for (int i = 0; i < Avatars.ALL.size(); i++) {
      if (i % columns == 0) {
        row = new LinearLayout(context);
        row.setOrientation(LinearLayout.HORIZONTAL);
        row.setBaselineAligned(false);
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
      LinearLayout.LayoutParams tileParams = new LinearLayout.LayoutParams(0, -1, 1f);
      if (i % columns != columns - 1) tileParams.setMarginEnd(gap);
      row.addView(tile, tileParams);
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
    dialog.setOnShowListener(
        ignored ->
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
                    }));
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

  private void addProgressSummary(LinearLayout card, LocalData.Child child) {
    boolean resultsReadable = host.localData().resultsReadable();
    if (!resultsReadable) {
      views.body(card, context.getString(R.string.results_unreadable));
    }
    List<String> summaries = new ArrayList<>();
    Map<String, ExerciseProgress> places = host.localData().progressFor(child);
    for (GameDefinition entry : host.games()) {
      if (resultsReadable) {
        LocalData.ResultStatus status =
            host.localData().resultStatus(child, entry.id, entry.revision);
        if (status == LocalData.ResultStatus.CURRENT) {
          LocalData.Result result = host.localData().result(child, entry.id, entry.revision);
          if (result != null && result.scored) {
            summaries.add(
                context.getString(
                    R.string.summary_best_score,
                    entry.title,
                    result.score,
                    result.maximum,
                    PlayTimer.suffix(context, result.seconds)));
          } else if (result != null) {
            summaries.add(context.getString(R.string.summary_unscored, entry.title));
          }
        } else if (status == LocalData.ResultStatus.PREVIOUS) {
          summaries.add(
              context.getString(
                  R.string.summary_in_progress,
                  entry.title,
                  context.getString(R.string.previous_version_done),
                  ""));
        }
      }
      ExerciseProgress saved = places.get(entry.id);
      Round resumed = host.resumeRound(entry, saved);
      if (resumed != null) {
        summaries.add(
            context.getString(
                R.string.summary_in_progress,
                entry.title,
                views.progressLabel(resumed),
                PlayTimer.suffix(context, saved.seconds)));
      }
    }
    if (summaries.isEmpty()) {
      if (resultsReadable) views.body(card, context.getString(R.string.no_games_started));
    } else {
      views.heading(card, context.getString(R.string.results_and_progress), 22);
      for (String summary : summaries) views.body(card, summary);
    }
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
