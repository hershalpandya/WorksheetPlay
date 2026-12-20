package be.hershalpandya.appforkids;

import android.app.AlertDialog;
import android.view.Gravity;
import android.widget.Button;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.Switch;
import android.widget.TextView;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;

/** The profile chooser and the parents' area behind the parent check. */
final class ProfileScreens {
  private final MainActivity activity;
  private final Views views;
  private final Dialogs dialogs;
  private final Look.Palette c = Look.COLORS;

  ProfileScreens(MainActivity activity, Views views, Dialogs dialogs) {
    this.activity = activity;
    this.views = views;
    this.dialogs = dialogs;
  }

  void renderChooser(LinearLayout content) {
    activity.speakers.add(
        views.heading(content, activity.getString(R.string.who_plays), 42), "who-plays");
    views.body(content, activity.getString(R.string.profiles_on_device));
    if (activity.localData.profilesDamaged()) {
      views.body(content, activity.getString(R.string.profiles_unreadable));
      views.button(
          content,
          activity.getString(R.string.erase_damaged_profiles),
          20,
          false,
          () ->
              dialogs.parentCheck(
                  () ->
                      dialogs.showDialog(
                          new AlertDialog.Builder(activity)
                              .setTitle(activity.getString(R.string.erase_all_profiles_title))
                              .setMessage(activity.getString(R.string.erase_all_profiles_message))
                              .setNegativeButton(R.string.cancel, null)
                              .setPositiveButton(
                                  R.string.erase,
                                  (d, w) -> {
                                    if (activity.localData.eraseDamagedProfiles())
                                      activity.render();
                                  }))));
      return;
    }
    if (!activity.localData.resultsReadable() || !activity.localData.progressReadable())
      recoveryButton(content);
    if (activity.localData.children().isEmpty())
      activity.speakers.add(
          views.body(content, activity.getString(R.string.ask_parent_to_add_child)),
          "ask-parent-to-add-child");
    for (LocalData.Child child : activity.localData.children()) {
      views.button(
          content,
          child.name,
          30,
          true,
          R.drawable.symbol_child,
          () -> {
            activity.selectedChild = child;
            activity.show(MainActivity.Screen.CATALOGUE);
          });
    }
    activity.speakers.add(
        views.button(
            content,
            activity.getString(R.string.add_child),
            24,
            false,
            () -> dialogs.parentCheck(this::addChild)),
        "add-child");
    activity.speakers.add(parentsButton(content), "parents-area");
  }

  void renderParents(LinearLayout content) {
    views.heading(content, activity.getString(R.string.parents_area), 38);
    if (!BuildConfig.PRIVACY_POLICY_URL.isEmpty())
      views.button(
          content,
          activity.getString(R.string.privacy_policy),
          20,
          false,
          activity::openPrivacyPolicy);
    Switch automaticAudio = new Switch(activity);
    automaticAudio.setText(R.string.automatic_audio);
    automaticAudio.setTextSize(20);
    automaticAudio.setMinHeight(views.dp(48));
    automaticAudio.setSwitchPadding(views.dp(12));
    automaticAudio.setChecked(activity.localData.automaticAudioEnabled());
    automaticAudio.setOnCheckedChangeListener(
        (button, enabled) -> activity.localData.setAutomaticAudioEnabled(enabled));
    views.add(content, automaticAudio, 12);
    if (!activity.localData.resultsReadable() || !activity.localData.progressReadable())
      recoveryButton(content);
    if (activity.localData.children().isEmpty())
      views.body(content, activity.getString(R.string.no_child_profiles));
    for (LocalData.Child child : activity.localData.children()) {
      LinearLayout card = views.card(content, c.surface());
      views.heading(card, child.name, 28);
      addProgressSummary(card, child);
      views.button(
          card,
          activity.getString(R.string.delete_child, child.name),
          20,
          false,
          () -> confirmDeletion(child));
      views.button(
          card,
          activity.getString(R.string.reset_child, activity.of(child.name)),
          20,
          false,
          () -> confirmReset(child));
    }
    views.body(content, activity.getString(R.string.symbols_credit));
    views.button(
        content,
        activity.getString(R.string.back),
        20,
        false,
        () -> activity.show(MainActivity.Screen.CHOOSER));
  }

  /**
   * A smaller control at the end of the chooser, set apart from the name buttons so a child does
   * not open it by mistake.
   */
  private Button parentsButton(LinearLayout content) {
    Button parents =
        views.makeButton(
            activity.getString(R.string.parents_area),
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
    activity.show(MainActivity.Screen.PARENTS);
  }

  private void addChild() {
    EditText name = new EditText(activity);
    name.setSingleLine(true);
    name.setHint(R.string.child_name_hint);
    TextView error = views.text("", 18, c.ink());
    AlertDialog dialog =
        new AlertDialog.Builder(activity)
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
                          activity.localData.addChild(name.getText().toString());
                      if (result == LocalData.AddResult.INVALID) {
                        dialogs.showDialogError(
                            error, activity.getString(R.string.child_name_invalid));
                        return;
                      }
                      if (result == LocalData.AddResult.DUPLICATE) {
                        dialogs.showDialogError(
                            error, activity.getString(R.string.child_name_duplicate));
                        return;
                      }
                      if (result == LocalData.AddResult.FAILED) {
                        dialogs.showDialogError(error, activity.getString(R.string.save_failed));
                        return;
                      }
                      dialog.dismiss();
                      activity.render();
                    }));
    dialogs.showForInput(dialog, name);
  }

  private void confirmDeletion(LocalData.Child child) {
    dialogs.showDialog(
        new AlertDialog.Builder(activity)
            .setTitle(activity.getString(R.string.delete_child_title, child.name))
            .setMessage(R.string.delete_child_message)
            .setNegativeButton(R.string.cancel, null)
            .setPositiveButton(
                R.string.delete,
                (dialog, which) -> {
                  LocalData.DeleteResult result = activity.localData.deleteChild(child);
                  if (result == LocalData.DeleteResult.UNREADABLE) {
                    dialogs.showMessageDialog(R.string.results_progress_unreadable);
                    return;
                  }
                  if (result == LocalData.DeleteResult.FAILED) {
                    dialogs.showMessageDialog(R.string.delete_failed);
                    return;
                  }
                  activity.render();
                }));
  }

  void recoveryButton(LinearLayout content) {
    views.button(
        content,
        activity.getString(R.string.repair_damaged_data),
        20,
        false,
        () -> dialogs.parentCheck(this::confirmResultsRecovery));
  }

  private void confirmResultsRecovery() {
    LocalData.Recovery recovery = activity.localData.prepareRecovery();
    String message =
        recovery.unreadable || recovery.progressUnreadable
            ? activity.getString(R.string.repair_loses_unreadable)
            : activity.getString(R.string.repair_keeps_readable);
    dialogs.showDialog(
        new AlertDialog.Builder(activity)
            .setTitle(R.string.repair_title)
            .setMessage(message)
            .setNegativeButton(R.string.cancel, null)
            .setPositiveButton(
                R.string.repair,
                (dialog, which) -> {
                  if (activity.localData.recoverResults(recovery)) {
                    activity.render();
                  } else {
                    dialogs.showMessageDialog(R.string.repair_failed);
                  }
                }));
  }

  private void addProgressSummary(LinearLayout card, LocalData.Child child) {
    boolean resultsReadable = activity.localData.resultsReadable();
    if (!resultsReadable) {
      views.body(card, activity.getString(R.string.results_unreadable));
    }
    List<String> summaries = new ArrayList<>();
    Map<String, ExerciseProgress> places = activity.localData.progressFor(child);
    for (GameDefinition entry : activity.games) {
      if (resultsReadable) {
        LocalData.ResultStatus status =
            activity.localData.resultStatus(child, entry.id, entry.revision);
        if (status == LocalData.ResultStatus.CURRENT) {
          LocalData.Result result = activity.localData.result(child, entry.id, entry.revision);
          if (result != null && result.scored) {
            summaries.add(
                activity.getString(
                    R.string.summary_best_score,
                    entry.title,
                    result.score,
                    result.maximum,
                    MainActivity.timeSuffix(result)));
          } else if (result != null) {
            summaries.add(activity.getString(R.string.summary_unscored, entry.title));
          }
        } else if (status == LocalData.ResultStatus.PREVIOUS) {
          summaries.add(
              activity.getString(
                  R.string.summary_in_progress,
                  entry.title,
                  activity.getString(R.string.previous_version_done),
                  ""));
        }
      }
      ExerciseProgress saved = places.get(entry.id);
      Round resumed = activity.resumeRound(entry, saved);
      if (resumed != null) {
        summaries.add(
            activity.getString(
                R.string.summary_in_progress,
                entry.title,
                activity.progressLabel(resumed),
                MainActivity.timeSuffix(saved.seconds)));
      }
    }
    if (summaries.isEmpty()) {
      if (resultsReadable) views.body(card, activity.getString(R.string.no_games_started));
    } else {
      views.heading(card, activity.getString(R.string.results_and_progress), 22);
      for (String summary : summaries) views.body(card, summary);
    }
  }

  private void confirmReset(LocalData.Child child) {
    dialogs.showDialog(
        new AlertDialog.Builder(activity)
            .setTitle(activity.getString(R.string.reset_child_title, activity.of(child.name)))
            .setMessage(R.string.reset_child_message)
            .setNegativeButton(R.string.cancel, null)
            .setPositiveButton(
                R.string.reset,
                (dialog, which) -> {
                  if (activity.localData.resetResults(child)) {
                    activity.render();
                    return;
                  }
                  dialogs.showMessageDialog(R.string.reset_failed);
                }));
  }
}
