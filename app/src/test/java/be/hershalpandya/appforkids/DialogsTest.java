package be.hershalpandya.appforkids;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertNotNull;
import static org.junit.Assert.assertNull;
import static org.junit.Assert.assertTrue;

import android.app.AlertDialog;
import android.app.Dialog;
import android.view.View;
import android.view.ViewGroup;
import android.widget.EditText;
import android.widget.TextView;
import java.util.Random;
import org.junit.After;
import org.junit.Before;
import org.junit.Test;
import org.junit.runner.RunWith;
import org.robolectric.RobolectricTestRunner;
import org.robolectric.annotation.Config;
import org.robolectric.shadows.ShadowDialog;

/**
 * Checks {@link Dialogs} on its own, without {@code MainActivity}: the parent check turns away a
 * wrong answer and runs its action on the right one, a message dialog shows its message, and a
 * finishing activity opens no dialog (#283).
 */
@RunWith(RobolectricTestRunner.class)
@Config(sdk = 35)
public final class DialogsTest {
  private static final long SEED = 52;

  private final Random savedQuestions = Dialogs.parentQuestions;
  private ScreenRig rig;

  @Before
  public void openRig() throws Exception {
    ShadowDialog.reset();
    Dialogs.parentQuestions = new Random(SEED);
    rig = new ScreenRig();
  }

  @After
  public void restoreQuestions() {
    Dialogs.parentQuestions = savedQuestions;
  }

  @Test
  public void parentCheckRejectsAWrongAnswerAndKeepsTheActionBack() {
    int[] passed = {0};
    rig.dialogs.parentCheck(() -> passed[0]++);
    AlertDialog dialog = openDialog();

    type(dialog, String.valueOf(rightAnswer() + 1));
    dialog.getButton(AlertDialog.BUTTON_POSITIVE).performClick();
    ScreenRig.idle();

    assertEquals(0, passed[0]);
    assertTrue("The check stays open", dialog.isShowing());
    assertTrue(
        shows(dialog.getWindow().getDecorView(), rig.activity.getString(R.string.try_again)));
    assertEquals("The wrong answer is cleared", "", field(dialog).getText().toString());
  }

  @Test
  public void parentCheckRunsTheActionOnTheRightAnswerAndCloses() {
    int[] passed = {0};
    rig.dialogs.parentCheck(() -> passed[0]++);
    AlertDialog dialog = openDialog();

    type(dialog, String.valueOf(rightAnswer()));
    dialog.getButton(AlertDialog.BUTTON_POSITIVE).performClick();
    ScreenRig.idle();

    assertEquals(1, passed[0]);
    assertFalse("The check closes", dialog.isShowing());
  }

  @Test
  public void parentCheckAsksTheSeededQuestion() {
    rig.dialogs.parentCheck(() -> {});
    TextView asked = openDialog().findViewById(android.R.id.message);

    String question =
        ParentQuestion.next(new Random(SEED), null)
            .text(rig.activity.getString(R.string.parent_question));
    assertEquals(question, asked.getText().toString());
  }

  @Test
  public void messageDialogShowsItsMessage() {
    rig.dialogs.showMessageDialog(R.string.save_failed);

    TextView message = openDialog().findViewById(android.R.id.message);
    assertEquals(rig.activity.getString(R.string.save_failed), message.getText().toString());
  }

  @Test
  public void aNewDialogReplacesTheOneOpen() {
    rig.dialogs.showMessageDialog(R.string.save_failed);
    AlertDialog first = openDialog();

    rig.dialogs.showMessageDialog(R.string.delete_failed);

    assertFalse(first.isShowing());
    TextView message = openDialog().findViewById(android.R.id.message);
    assertEquals(rig.activity.getString(R.string.delete_failed), message.getText().toString());
  }

  @Test
  public void aFinishingActivityShowsNoDialog() {
    rig.activity.finish();

    rig.dialogs.showMessageDialog(R.string.save_failed);
    rig.dialogs.parentCheck(() -> {});

    assertNull(ShadowDialog.getLatestDialog());
  }

  private static int rightAnswer() {
    return ParentQuestion.next(new Random(SEED), null).answer();
  }

  private static AlertDialog openDialog() {
    ScreenRig.idle();
    Dialog open = ShadowDialog.getLatestDialog();
    assertNotNull("A dialog should be open", open);
    assertTrue(open.isShowing());
    return (AlertDialog) open;
  }

  private static void type(AlertDialog dialog, String text) {
    field(dialog).setText(text);
  }

  private static EditText field(AlertDialog dialog) {
    EditText found = findField(dialog.getWindow().getDecorView());
    assertNotNull("The check has an answer field", found);
    return found;
  }

  /** Whether a visible text in this view tree reads exactly {@code text}. */
  private static boolean shows(View view, String text) {
    if (view.getVisibility() != View.VISIBLE) return false;
    if (view instanceof TextView && text.equals(((TextView) view).getText().toString())) {
      return true;
    }
    if (view instanceof ViewGroup) {
      ViewGroup group = (ViewGroup) view;
      for (int i = 0; i < group.getChildCount(); i++) {
        if (shows(group.getChildAt(i), text)) return true;
      }
    }
    return false;
  }

  private static EditText findField(View view) {
    if (view instanceof EditText) return (EditText) view;
    if (view instanceof ViewGroup) {
      ViewGroup group = (ViewGroup) view;
      for (int i = 0; i < group.getChildCount(); i++) {
        EditText found = findField(group.getChildAt(i));
        if (found != null) return found;
      }
    }
    return null;
  }
}
