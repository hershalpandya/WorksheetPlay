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

    // Dragging from star 0 to star 2 must not count either star.
    Rect first = frame.starBounds().get(0);
    Rect third = frame.starBounds().get(2);
    MotionEvent dragDown =
        MotionEvent.obtain(
            now + 40,
            now + 40,
            MotionEvent.ACTION_DOWN,
            first.exactCenterX(),
            first.exactCenterY(),
            0);
    MotionEvent dragUp =
        MotionEvent.obtain(
            now + 40,
            now + 50,
            MotionEvent.ACTION_UP,
            third.exactCenterX(),
            third.exactCenterY(),
            0);
    assertTrue(frame.onTouchEvent(dragDown));
    frame.onTouchEvent(dragUp);
    dragDown.recycle();
    dragUp.recycle();
    assertEquals(0, frame.countNumber(0));
    assertEquals(0, frame.countNumber(2));

    // Out-of-bounds indices and taps outside all stars are ignored safely.
    frame.tapStar(-1);
    frame.tapStar(99);
    assertEquals(0, frame.countNumber(-1));
    assertEquals(0, frame.countNumber(99));
  }

  @Test
  public void onTapRunsOnlyForValidStarIndices() {
    Cheer.enabled = false;
    int[] taps = {0};
    Bitmap star = Bitmap.createBitmap(10, 10, Bitmap.Config.ARGB_8888);
    StarFrame frame =
        new StarFrame(
            RuntimeEnvironment.getApplication(),
            star,
            2,
            2,
            100,
            6,
            4,
            new StarFrame.Counter(),
            0,
            () -> taps[0]++);

    frame.tapStar(-1);
    frame.tapStar(2);
    assertEquals(0, taps[0]);

    frame.tapStar(0);
    frame.tapStar(1);
    frame.tapStar(0);
    assertEquals(3, taps[0]);
  }

  @Test
  public void sharedCounterNumbersContinuouslyAcrossMultipleRows() {
    Cheer.enabled = false;
    Bitmap star = Bitmap.createBitmap(10, 10, Bitmap.Config.ARGB_8888);
    StarFrame.Counter counter = new StarFrame.Counter();
    StarFrame row1 =
        new StarFrame(RuntimeEnvironment.getApplication(), star, 3, 3, 100, 6, 4, counter, 0);
    StarFrame row2 =
        new StarFrame(RuntimeEnvironment.getApplication(), star, 3, 3, 100, 6, 4, counter, 1);

    row1.tapStar(0);
    row1.tapStar(1);
    row1.tapStar(2);
    row2.tapStar(0);
    row2.tapStar(1);

    assertEquals(1, row1.countNumber(0));
    assertEquals(2, row1.countNumber(1));
    assertEquals(3, row1.countNumber(2));
    assertEquals(4, row2.countNumber(0));
    assertEquals(5, row2.countNumber(1));

    // Untapping star 1 in row 1 re-numbers row 2 cleanly to 3, 4.
    row1.tapStar(1);
    assertEquals(0, row1.countNumber(1));
    assertEquals(2, row1.countNumber(2));
    assertEquals(3, row2.countNumber(0));
    assertEquals(4, row2.countNumber(1));
  }

  @Test
  public void popAnimatorStaysUnder200msAndStopsWhenAnimationsOff() {
    Cheer.enabled = true;
    StarFrame frame = laidOut(2, 2, 1000);
    frame.tapStar(0);
    android.animation.ValueAnimator pop = frame.popAnimator(0);
    org.junit.Assert.assertNotNull(pop);
    assertTrue("pop duration must be < 200 ms", pop.getDuration() < 200);

    float previous = android.animation.ValueAnimator.getDurationScale();
    org.robolectric.util.ReflectionHelpers.callStaticMethod(
        android.animation.ValueAnimator.class,
        "setDurationScale",
        org.robolectric.util.ReflectionHelpers.ClassParameter.from(float.class, 0f));
    try {
      frame.tapStar(1);
      org.junit.Assert.assertNull(frame.popAnimator(1));
    } finally {
      org.robolectric.util.ReflectionHelpers.callStaticMethod(
          android.animation.ValueAnimator.class,
          "setDurationScale",
          org.robolectric.util.ReflectionHelpers.ClassParameter.from(float.class, previous));
    }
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
