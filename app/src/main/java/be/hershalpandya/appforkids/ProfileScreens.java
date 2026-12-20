package be.hershalpandya.appforkids;

import android.app.AlertDialog;
import android.content.Context;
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
  private final Context context;
  private final ScreenHost host;
  private final Views views;
  private final Dialogs dialogs;
  private final Look.Palette c = Look.COLORS;

  ProfileScreens(Context context, ScreenHost host, Views views, Dialogs dialogs) {
    this.context = context;
    this.host = host;
    this.views = views;
    this.dialogs = dialogs;
  }

  void renderChooser(LinearLayout content) {
    host.speakers()
        .add(views.heading(content, context.getString(R.string.who_plays), 42), "who-plays");
    views.body(content, context.getString(R.string.profiles_on_device));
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
      recoveryButton(content);
    if (host.localData().children().isEmpty())
      host.speakers()
          .add(
              views.body(content, context.getString(R.string.ask_parent_to_add_child)),
              "ask-parent-to-add-child");
    for (LocalData.Child child : host.localData().children()) {
      views.button(
          content,
          child.name,
          30,
          true,
          R.drawable.symbol_child,
          () -> {
            host.chooseChild(child);
            host.show(Screen.CATALOGUE);
          });
    }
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

  void renderParents(LinearLayout content) {
    views.heading(content, context.getString(R.string.parents_area), 38);
    if (!BuildConfig.PRIVACY_POLICY_URL.isEmpty())
      views.button(
          content, context.getString(R.string.privacy_policy), 20, false, host::openPrivacyPolicy);
    Switch automaticAudio = new Switch(context);
    automaticAudio.setText(R.string.automatic_audio);
    automaticAudio.setTextSize(20);
    automaticAudio.setMinHeight(views.dp(48));
    automaticAudio.setSwitchPadding(views.dp(12));
    automaticAudio.setChecked(host.localData().automaticAudioEnabled());
    automaticAudio.setOnCheckedChangeListener(
        (button, enabled) -> host.localData().setAutomaticAudioEnabled(enabled));
    views.add(content, automaticAudio, 12);
    if (!host.localData().resultsReadable() || !host.localData().progressReadable())
      recoveryButton(content);
    if (host.localData().children().isEmpty())
      views.body(content, context.getString(R.string.no_child_profiles));
    for (LocalData.Child child : host.localData().children()) {
      LinearLayout card = views.card(content, c.surface());
      views.heading(card, child.name, 28);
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

  void recoveryButton(LinearLayout content) {
    views.button(
        content,
        context.getString(R.string.repair_damaged_data),
        20,
        false,
        () -> dialogs.parentCheck(this::confirmResultsRecovery));
  }

  private void confirmResultsRecovery() {
    LocalData.Recovery recovery = host.localData().prepareRecovery();
    String message =
        recovery.unreadable || recovery.progressUnreadable
            ? context.getString(R.string.repair_loses_unreadable)
            : context.getString(R.string.repair_keeps_readable);
    dialogs.showDialog(
        new AlertDialog.Builder(context)
            .setTitle(R.string.repair_title)
            .setMessage(message)
            .setNegativeButton(R.string.cancel, null)
            .setPositiveButton(
                R.string.repair,
                (dialog, which) -> {
                  if (host.localData().recoverResults(recovery)) {
                    host.render();
                  } else {
                    dialogs.showMessageDialog(R.string.repair_failed);
                  }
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
