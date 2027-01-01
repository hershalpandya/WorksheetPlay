package be.hershalpandya.appforkids;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertNotNull;
import static org.junit.Assert.assertNull;
import static org.junit.Assert.assertSame;
import static org.junit.Assert.assertTrue;

import android.animation.Animator;
import android.animation.ValueAnimator;
import android.os.SystemClock;
import android.view.MotionEvent;
import android.view.View;
import org.junit.Rule;
import org.junit.Test;
import org.junit.runner.RunWith;
import org.robolectric.RobolectricTestRunner;
import org.robolectric.RuntimeEnvironment;
import org.robolectric.annotation.Config;
import org.robolectric.util.ReflectionHelpers;
import org.robolectric.util.ReflectionHelpers.ClassParameter;

/** Play-feel micro-motion helpers (#370): nudge, slideIn, and tactile spring press. */
@RunWith(RobolectricTestRunner.class)
@Config(sdk = 35)
public final class CheerTest {
  @Rule public final TestHooks hooks = new TestHooks();

  @Test
  public void nudgeAndSlideInAreNoOpsWhenDisabled() {
    Cheer.enabled = false;
    View view = new View(RuntimeEnvironment.getApplication());

    Cheer.nudge(view);
    Cheer.slideIn(view);

    assertNull(view.getTag(R.id.nudge));
    assertNull(view.getTag(R.id.slide));
    assertEquals(0f, view.getTranslationX(), 0.001f);
    assertEquals(0f, view.getTranslationY(), 0.001f);
  }

  @Test
  public void nudgeRunsUnder200msAndResetsTranslationXOnCancel() {
    Cheer.enabled = true;
    View view = new View(RuntimeEnvironment.getApplication());

    Cheer.nudge(view);
    Animator animator = (Animator) view.getTag(R.id.nudge);
    assertNotNull(animator);
    assertTrue("nudge duration must be < 200 ms", animator.getDuration() < 200);
    animator.cancel();
    assertEquals(0f, view.getTranslationX(), 0.001f);
  }

  @Test
  public void slideInStartsOffsetAndResetsTranslationYOnCancel() {
    Cheer.enabled = true;
    View view = new View(RuntimeEnvironment.getApplication());

    Cheer.slideIn(view);
    Animator animator = (Animator) view.getTag(R.id.slide);
    assertNotNull(animator);
    assertTrue("slideIn duration must be < 200 ms", animator.getDuration() < 200);
    animator.cancel();
    assertEquals(0f, view.getTranslationY(), 0.001f);
  }

  @Test
  public void nudgeAndSlideInRespectSystemAnimationsOff() {
    Cheer.enabled = true;
    float previous = ValueAnimator.getDurationScale();
    ReflectionHelpers.callStaticMethod(
        ValueAnimator.class, "setDurationScale", ClassParameter.from(float.class, 0f));
    try {
      View view = new View(RuntimeEnvironment.getApplication());
      Cheer.nudge(view);
      Cheer.slideIn(view);
      assertNull(view.getTag(R.id.nudge));
      assertNull(view.getTag(R.id.slide));
      assertEquals(0f, view.getTranslationX(), 0.001f);
      assertEquals(0f, view.getTranslationY(), 0.001f);
    } finally {
      ReflectionHelpers.callStaticMethod(
          ValueAnimator.class, "setDurationScale", ClassParameter.from(float.class, previous));
    }
  }

  @Test
  public void attachPressIsIdempotentAndDoesNotSwallowTouchEvents() {
    Cheer.enabled = false;
    View view = new View(RuntimeEnvironment.getApplication());

    Cheer.attachPress(view);
    Object first = view.getTag(R.id.press);
    assertNotNull(first);
    Cheer.attachPress(view);
    assertSame(first, view.getTag(R.id.press));

    View.OnTouchListener listener = (View.OnTouchListener) first;
    long now = SystemClock.uptimeMillis();
    MotionEvent down = MotionEvent.obtain(now, now, MotionEvent.ACTION_DOWN, 10, 10, 0);
    MotionEvent up = MotionEvent.obtain(now, now + 20, MotionEvent.ACTION_UP, 10, 10, 0);
    assertFalse(listener.onTouch(view, down));
    assertFalse(listener.onTouch(view, up));
    down.recycle();
    up.recycle();
    assertEquals(0f, view.getTranslationY(), 0.001f);
  }

  @Test
  public void attachPressSinksOnDownSettlesOnUpAndIgnoresDisabledViews() {
    Cheer.enabled = true;
    View enabledView = new View(RuntimeEnvironment.getApplication());
    Cheer.attachPress(enabledView);
    View.OnTouchListener listener = (View.OnTouchListener) enabledView.getTag(R.id.press);
    long now = SystemClock.uptimeMillis();

    MotionEvent down = MotionEvent.obtain(now, now, MotionEvent.ACTION_DOWN, 10, 10, 0);
    assertFalse(listener.onTouch(enabledView, down));
    down.recycle();
    org.robolectric.Shadows.shadowOf(android.os.Looper.getMainLooper())
        .idleFor(java.time.Duration.ofMillis(Cheer.PRESS_MS + 20));
    assertTrue("press down should sink translationY", enabledView.getTranslationY() > 0f);

    MotionEvent up = MotionEvent.obtain(now, now + 40, MotionEvent.ACTION_UP, 10, 10, 0);
    assertFalse(listener.onTouch(enabledView, up));
    up.recycle();
    org.robolectric.Shadows.shadowOf(android.os.Looper.getMainLooper())
        .idleFor(java.time.Duration.ofMillis(Cheer.SETTLE_MS + 20));
    assertEquals(0f, enabledView.getTranslationY(), 0.001f);

    // Disabled view stays at rest on both DOWN and UP/CANCEL (no stray animator).
    View disabled = new View(RuntimeEnvironment.getApplication());
    disabled.setEnabled(false);
    Cheer.attachPress(disabled);
    View.OnTouchListener disabledListener = (View.OnTouchListener) disabled.getTag(R.id.press);
    MotionEvent down2 = MotionEvent.obtain(now, now, MotionEvent.ACTION_DOWN, 10, 10, 0);
    MotionEvent cancel = MotionEvent.obtain(now, now + 10, MotionEvent.ACTION_CANCEL, 10, 10, 0);
    assertFalse(disabledListener.onTouch(disabled, down2));
    assertEquals(0f, disabled.getTranslationY(), 0.001f);
    assertFalse(disabledListener.onTouch(disabled, cancel));
    assertEquals(0f, disabled.getTranslationY(), 0.001f);
    down2.recycle();
    cancel.recycle();
  }
}
