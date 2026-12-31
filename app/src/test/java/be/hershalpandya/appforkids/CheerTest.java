package be.hershalpandya.appforkids;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertNotNull;
import static org.junit.Assert.assertNull;
import static org.junit.Assert.assertSame;

import android.animation.Animator;
import android.os.SystemClock;
import android.view.MotionEvent;
import android.view.View;
import org.junit.Rule;
import org.junit.Test;
import org.junit.runner.RunWith;
import org.robolectric.RobolectricTestRunner;
import org.robolectric.RuntimeEnvironment;
import org.robolectric.annotation.Config;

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
    assertEquals(Cheer.MICRO_MS, animator.getDuration());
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
    assertEquals(Cheer.MICRO_MS, animator.getDuration());
    animator.cancel();
    assertEquals(0f, view.getTranslationY(), 0.001f);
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
}
