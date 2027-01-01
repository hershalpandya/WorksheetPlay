package be.hershalpandya.appforkids;

import android.app.Activity;
import android.app.AlertDialog;
import android.graphics.drawable.StateListDrawable;
import android.text.InputType;
import android.view.Gravity;
import android.view.View;
import android.view.WindowManager;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.TextView;
import java.util.Random;

/** The dialog lifecycle and the parent check that guards the parents' area. */
final class Dialogs {
  /** A test hook: tests replace it so the parent check asks a known question, and restore it. */
  static Random parentQuestions = new Random();

  private final Activity activity;
  private final Views views;
  private final Look.Palette c = Look.COLORS;

  private ParentQuestion parentQuestion;
  private AlertDialog activeDialog;

  Dialogs(Activity activity, Views views) {
    this.activity = activity;
    this.views = views;
  }

  LinearLayout dialogInput(EditText input, TextView error) {
    LinearLayout content = new LinearLayout(activity);
    content.setOrientation(LinearLayout.VERTICAL);
    content.setPadding(views.dp(24), views.dp(12), views.dp(24), 0);
    // A 48 dp touch target and rounded clay outline, like every other control (#210, #368).
    input.setMinHeight(views.dp(48));
    input.setTextSize(20);
    input.setTextColor(c.ink());
    input.setPadding(views.dp(12), views.dp(10), views.dp(12), views.dp(10));
    StateListDrawable field = new StateListDrawable();
    field.addState(
        new int[] {android.R.attr.state_focused}, views.outlined(c.surface(), c.ink(), 12, 4));
    field.addState(new int[] {}, views.outlined(c.surface(), c.edge(), 12, 2));
    input.setBackground(field);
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
    LinearLayout.LayoutParams errorParams = new LinearLayout.LayoutParams(-1, -2);
    errorParams.topMargin = views.dp(8);
    content.addView(error, errorParams);
    return content;
  }

  void showDialogError(TextView error, String message) {
    error.setText(message);
    error.setVisibility(View.VISIBLE);
    error.announceForAccessibility(message);
  }

  void showDialog(AlertDialog.Builder builder) {
    showDialog(builder.create());
  }

  void showMessageDialog(int messageRes) {
    showDialog(
        new AlertDialog.Builder(activity)
            .setMessage(messageRes)
            .setPositiveButton(R.string.ok, null));
  }

  void showDialog(AlertDialog dialog) {
    if (activity.isFinishing() || activity.isDestroyed()) return;
    dismissActiveDialog();
    activeDialog = dialog;
    dialog.setOnDismissListener(
        ignored -> {
          if (activeDialog == dialog) activeDialog = null;
        });
    dialog.show();
  }

  void dismissActiveDialog() {
    if (activeDialog != null) {
      activeDialog.dismiss();
      activeDialog = null;
    }
  }

  /**
   * Opens a one-field dialog ready to type: field focused and keyboard up, near the top of the
   * screen so a docked or floating keyboard lower down cannot cover the field.
   */
  void showForInput(AlertDialog dialog, EditText input) {
    if (activity.isFinishing() || activity.isDestroyed()) return;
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

  void recoveryButton(LinearLayout content, LocalData localData, Runnable onRecovered) {
    views.button(
        content,
        activity.getString(R.string.repair_damaged_data),
        20,
        false,
        () -> parentCheck(() -> confirmResultsRecovery(localData, onRecovered)));
  }

  private void confirmResultsRecovery(LocalData localData, Runnable onRecovered) {
    LocalData.Recovery recovery = localData.prepareRecovery();
    String message =
        recovery.unreadable || recovery.progressUnreadable
            ? activity.getString(R.string.repair_loses_unreadable)
            : activity.getString(R.string.repair_keeps_readable);
    showDialog(
        new AlertDialog.Builder(activity)
            .setTitle(R.string.repair_title)
            .setMessage(message)
            .setNegativeButton(R.string.cancel, null)
            .setPositiveButton(
                R.string.repair,
                (dialog, which) -> {
                  if (localData.recoverResults(recovery)) {
                    onRecovered.run();
                  } else {
                    showMessageDialog(R.string.repair_failed);
                  }
                }));
  }

  void parentCheck(Runnable passed) {
    ParentQuestion question = ParentQuestion.next(parentQuestions, parentQuestion);
    parentQuestion = question;
    EditText answer = new EditText(activity);
    answer.setInputType(InputType.TYPE_CLASS_NUMBER);
    TextView error = views.text("", 18, c.ink());
    AlertDialog dialog =
        new AlertDialog.Builder(activity)
            .setTitle(R.string.parent_check_title)
            .setMessage(question.text(activity.getString(R.string.parent_question)))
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
                      showDialogError(error, activity.getString(R.string.try_again));
                      return;
                    }
                    dialog.dismiss();
                    passed.run();
                  });
        });
    showForInput(dialog, answer);
  }
}
