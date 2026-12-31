package be.hershalpandya.appforkids;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertTrue;

import android.graphics.Bitmap;
import android.graphics.Rect;
import android.os.SystemClock;
import android.view.MotionEvent;
import android.view.View.MeasureSpec;
import java.util.List;
import org.junit.Rule;
import org.junit.Test;
import org.junit.runner.RunWith;
import org.robolectric.RobolectricTestRunner;
import org.robolectric.RuntimeEnvironment;
import org.robolectric.annotation.Config;

@RunWith(RobolectricTestRunner.class)
@Config(sdk = 35)
public final class StarFrameTest {
  @Rule public final TestHooks hooks = new TestHooks();

  @Test
  public void everyRowOfAQuestionShrinksAlikeOnANarrowCard() {
    int longRow = starSide(4, 4, 300);

    assertTrue("the card must be too narrow for the preferred size", longRow < 100);
    assertEquals(longRow, starSide(2, 4, 300));
  }

  @Test
  public void aWideCardKeepsThePreferredSize() {
    assertEquals(100, starSide(4, 4, 1000));
    assertEquals(100, starSide(2, 4, 1000));
  }

  @Test
  public void tappingStarsMarksThemInOrderAndRenumberingClearsMiddle() {
    Cheer.enabled = false;
    StarFrame frame = laidOut(4, 4, 1000);
    List<Rect> before = frame.starBounds();

    frame.tapStar(2);
    frame.tapStar(0);
    frame.tapStar(3);
    assertEquals(List.of(2, 0, 3), frame.countedOrder());
    assertEquals(1, frame.countNumber(2));
    assertEquals(2, frame.countNumber(0));
    assertEquals(3, frame.countNumber(3));
    assertEquals(0, frame.countNumber(1));

    // Un-tapping the middle star clears it and re-numbers the rest cleanly to 1..2.
    frame.tapStar(0);
    assertEquals(List.of(2, 3), frame.countedOrder());
    assertEquals(1, frame.countNumber(2));
    assertEquals(2, frame.countNumber(3));
    assertEquals(0, frame.countNumber(0));

    // Bounds must never shift.
    assertEquals(before, frame.starBounds());

    frame.resetCounted();
    assertTrue(frame.countedOrder().isEmpty());
    assertEquals(0, frame.countNumber(2));
    assertEquals(0, frame.countNumber(3));
  }

  @Test
  public void touchDownAndUpInsideStarCellTogglesItButCancelDoesNot() {
    Cheer.enabled = false;
    StarFrame frame = laidOut(3, 3, 1000);
    Rect second = frame.starBounds().get(1);
    long now = SystemClock.uptimeMillis();

    MotionEvent down =
        MotionEvent.obtain(
            now, now, MotionEvent.ACTION_DOWN, second.exactCenterX(), second.exactCenterY(), 0);
    MotionEvent cancel =
        MotionEvent.obtain(
            now,
            now + 10,
            MotionEvent.ACTION_CANCEL,
            second.exactCenterX(),
            second.exactCenterY(),
            0);
    assertTrue(frame.onTouchEvent(down));
    frame.onTouchEvent(cancel);
    down.recycle();
    cancel.recycle();
    assertEquals(0, frame.countNumber(1));

    MotionEvent down2 =
        MotionEvent.obtain(
            now + 20,
            now + 20,
            MotionEvent.ACTION_DOWN,
            second.exactCenterX(),
            second.exactCenterY(),
            0);
    MotionEvent up2 =
        MotionEvent.obtain(
            now + 20,
            now + 30,
            MotionEvent.ACTION_UP,
            second.exactCenterX(),
            second.exactCenterY(),
            0);
    assertTrue(frame.onTouchEvent(down2));
    assertTrue(frame.onTouchEvent(up2));
    down2.recycle();
    up2.recycle();
    assertEquals(1, frame.countNumber(1));
  }

  private static StarFrame laidOut(int count, int longest, int width) {
    Bitmap star = Bitmap.createBitmap(10, 10, Bitmap.Config.ARGB_8888);
    StarFrame row =
        new StarFrame(RuntimeEnvironment.getApplication(), star, count, longest, 100, 6, 4);
    row.measure(
        MeasureSpec.makeMeasureSpec(width, MeasureSpec.EXACTLY),
        MeasureSpec.makeMeasureSpec(0, MeasureSpec.UNSPECIFIED));
    row.layout(0, 0, row.getMeasuredWidth(), row.getMeasuredHeight());
    return row;
  }

  private static int starSide(int count, int longest, int width) {
    return laidOut(count, longest, width).starBounds().get(0).width();
  }
}
