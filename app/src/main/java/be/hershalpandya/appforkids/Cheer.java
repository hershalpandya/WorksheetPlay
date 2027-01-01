package be.hershalpandya.appforkids;

import android.animation.Animator;
import android.animation.AnimatorListenerAdapter;
import android.animation.Keyframe;
import android.animation.ObjectAnimator;
import android.animation.PropertyValuesHolder;
import android.animation.ValueAnimator;
import android.annotation.SuppressLint;
import android.content.Context;
import android.os.Build;
import android.provider.Settings;
import android.view.MotionEvent;
import android.view.View;
import android.view.animation.DecelerateInterpolator;

/**
 * Child-initiated motion helpers: the clay snail's cheer (#221) and calm micro-motions (R11, #370:
 * tactile press, wrong-try horizontal nudge, and sorted-chip slide-in). Every animation moves views
 * via translation/rotation only, never flashes, never loops, makes no sound, and is a no-op when
 * system animations are off or {@link #enabled} is false.
 */
final class Cheer {
  /** Long enough to see, well under the one second the family allowed. */
  static final long DURATION_MS = 700;

  /** Child-initiated micro-motion duration (R11): strictly under 200 ms. */
  static final long MICRO_MS = 180;

  /** Tactile press-down duration (#370). */
  static final long PRESS_MS = 80;

  /** Tactile release settle duration (#370). */
  static final long SETTLE_MS = 160;

  /** Small enough to stay inside the feedback card's padding. */
  static final float HOP_DP = 10;

  /** Montessori wrong-try horizontal nudge amplitude (#370). */
  static final float NUDGE_DP = 6;

  /** Physical downward press offset for raised controls (#370). */
  static final float PRESS_DP = 2.5f;

  /** Vertical slide-in offset for a newly sorted chip (#370). */
  static final float SLIDE_DP = 12;

  private static final float WIGGLE_DEGREES = 6;

  /**
   * Off only in the JVM screen tests: Robolectric plays an animation by moving its clock, which
   * would change the play time and read-aloud rings their screenshots record. A test hook, restored
   * by {@code TestHooks}.
   */
  static boolean enabled = true;

  private Cheer() {}

  /**
   * Plays the cheer on {@code snail}, if one is shown, when the child's own action has just earned
   * it. A rebuild of the same screen, such as after a rotation, shows the still picture, and so
   * does a system with animations off.
   */
  static void play(View snail, boolean earnedNow) {
    if (snail == null || !earnedNow || !enabled || !animationsOn(snail.getContext())) return;
    float hop = -HOP_DP * snail.getResources().getDisplayMetrics().density;
    ObjectAnimator cheer =
        ObjectAnimator.ofPropertyValuesHolder(
            snail,
            PropertyValuesHolder.ofKeyframe(
                View.TRANSLATION_Y,
                Keyframe.ofFloat(0f, 0f),
                Keyframe.ofFloat(0.3f, hop),
                Keyframe.ofFloat(0.6f, 0f),
                Keyframe.ofFloat(0.8f, hop / 3),
                Keyframe.ofFloat(1f, 0f)),
            PropertyValuesHolder.ofKeyframe(
                View.ROTATION,
                Keyframe.ofFloat(0f, 0f),
                Keyframe.ofFloat(0.2f, -WIGGLE_DEGREES),
                Keyframe.ofFloat(0.45f, WIGGLE_DEGREES),
                Keyframe.ofFloat(0.7f, -WIGGLE_DEGREES / 2),
                Keyframe.ofFloat(1f, 0f)));
    cheer.setDuration(DURATION_MS);
    // A screen rebuilt mid-cheer drops the old picture; stop moving it.
    View.OnAttachStateChangeListener stopWhenDropped =
        new View.OnAttachStateChangeListener() {
          @Override
          public void onViewAttachedToWindow(View view) {}

          @Override
          public void onViewDetachedFromWindow(View view) {
            cheer.cancel();
          }
        };
    snail.addOnAttachStateChangeListener(stopWhenDropped);
    cheer.addListener(
        new AnimatorListenerAdapter() {
          @Override
          public void onAnimationEnd(Animator animation) {
            snail.removeOnAttachStateChangeListener(stopWhenDropped);
          }
        });
    snail.setTag(R.id.cheer, cheer);
    cheer.start();
  }

  /**
   * Montessori wrong-try nudge (#370): calm 180 ms horizontal micro-shake (±6dp) on a wrong tile.
   * No red flash, no buzzer, no looping; resets {@code translationX} to 0 on end, cancel or detach.
   */
  static void nudge(View view) {
    if (view == null || !enabled || !animationsOn(view.getContext())) return;
    cancelTag(view, R.id.nudge);
    float d = NUDGE_DP * view.getResources().getDisplayMetrics().density;
    ObjectAnimator shake =
        ObjectAnimator.ofPropertyValuesHolder(
            view,
            PropertyValuesHolder.ofKeyframe(
                View.TRANSLATION_X,
                Keyframe.ofFloat(0f, 0f),
                Keyframe.ofFloat(0.2f, -d),
                Keyframe.ofFloat(0.4f, d),
                Keyframe.ofFloat(0.6f, -d / 2f),
                Keyframe.ofFloat(0.8f, d / 2f),
                Keyframe.ofFloat(1f, 0f)));
    shake.setDuration(MICRO_MS);
    runResetting(view, R.id.nudge, shake, () -> view.setTranslationX(0f));
  }

  /**
   * Slides a newly landed sorting chip into its basket over 180 ms ({@code translationY} from -12dp
   * to 0). Never loops and never shifts sibling views.
   */
  static void slideIn(View view) {
    if (view == null || !enabled || !animationsOn(view.getContext())) return;
    cancelTag(view, R.id.slide);
    float startY = -SLIDE_DP * view.getResources().getDisplayMetrics().density;
    view.setTranslationY(startY);
    ObjectAnimator slide = ObjectAnimator.ofFloat(view, View.TRANSLATION_Y, startY, 0f);
    slide.setDuration(MICRO_MS);
    slide.setInterpolator(new DecelerateInterpolator());
    runResetting(view, R.id.slide, slide, () -> view.setTranslationY(0f));
  }

  /**
   * Tactile spring press (#370) for raised buttons and tiles: sinks {@code +2.5dp} on {@code
   * ACTION_DOWN} and settles back to {@code 0f} in 160 ms on release/cancel. Owns the view's {@link
   * View.OnTouchListener} (returns {@code false} on every event so clicks and ripples keep working)
   * and never changes layout bounds.
   */
  // Returns false on every event so View.onTouchEvent and performClick run unchanged.
  @SuppressLint("ClickableViewAccessibility")
  static void attachPress(View view) {
    if (view == null || view.getTag(R.id.press) != null) return;
    final ObjectAnimator[] current = new ObjectAnimator[1];
    View.OnAttachStateChangeListener stopWhenDropped =
        new View.OnAttachStateChangeListener() {
          @Override
          public void onViewAttachedToWindow(View v) {}

          @Override
          public void onViewDetachedFromWindow(View v) {
            if (current[0] != null) current[0].cancel();
            v.setTranslationY(0f);
          }
        };
    view.addOnAttachStateChangeListener(stopWhenDropped);
    View.OnTouchListener listener =
        (v, event) -> {
          int action = event.getActionMasked();
          if (action == MotionEvent.ACTION_DOWN) {
            if (!v.isEnabled() || !enabled || !animationsOn(v.getContext())) return false;
            if (current[0] != null) current[0].cancel();
            float downY = PRESS_DP * v.getResources().getDisplayMetrics().density;
            ObjectAnimator press =
                ObjectAnimator.ofFloat(v, View.TRANSLATION_Y, v.getTranslationY(), downY);
            press.setDuration(PRESS_MS);
            press.setInterpolator(new DecelerateInterpolator());
            current[0] = press;
            press.start();
          } else if (action == MotionEvent.ACTION_UP || action == MotionEvent.ACTION_CANCEL) {
            if (current[0] == null && v.getTranslationY() == 0f) return false;
            if (current[0] != null) current[0].cancel();
            if (!enabled || !animationsOn(v.getContext())) {
              current[0] = null;
              v.setTranslationY(0f);
              return false;
            }
            ObjectAnimator settle =
                ObjectAnimator.ofFloat(v, View.TRANSLATION_Y, v.getTranslationY(), 0f);
            settle.setDuration(SETTLE_MS);
            settle.setInterpolator(new DecelerateInterpolator());
            settle.addListener(
                new AnimatorListenerAdapter() {
                  @Override
                  public void onAnimationEnd(Animator animation) {
                    if (current[0] == settle) current[0] = null;
                    v.setTranslationY(0f);
                  }
                });
            current[0] = settle;
            settle.start();
          }
          return false;
        };
    view.setTag(R.id.press, listener);
    view.setOnTouchListener(listener);
  }

  private static void cancelTag(View view, int tagId) {
    Object existing = view.getTag(tagId);
    if (existing instanceof Animator animator) animator.cancel();
  }

  private static void runResetting(View view, int tagId, ObjectAnimator animator, Runnable reset) {
    View.OnAttachStateChangeListener stopWhenDropped =
        new View.OnAttachStateChangeListener() {
          @Override
          public void onViewAttachedToWindow(View v) {}

          @Override
          public void onViewDetachedFromWindow(View v) {
            animator.cancel();
          }
        };
    view.addOnAttachStateChangeListener(stopWhenDropped);
    animator.addListener(
        new AnimatorListenerAdapter() {
          @Override
          public void onAnimationCancel(Animator animation) {
            reset.run();
          }

          @Override
          public void onAnimationEnd(Animator animation) {
            view.removeOnAttachStateChangeListener(stopWhenDropped);
            if (view.getTag(tagId) == animator) view.setTag(tagId, null);
            reset.run();
          }
        });
    view.setTag(tagId, animator);
    animator.start();
  }

  /**
   * False when the system turns animations off: « Remove animations », or the animator duration
   * scale set to 0.
   */
  static boolean animationsOn(Context context) {
    if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) return ValueAnimator.areAnimatorsEnabled();
    return Settings.Global.getFloat(
            context.getContentResolver(), Settings.Global.ANIMATOR_DURATION_SCALE, 1f)
        != 0f;
  }
}
