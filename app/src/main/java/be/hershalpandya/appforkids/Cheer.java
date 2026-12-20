package be.hershalpandya.appforkids;

import android.animation.Animator;
import android.animation.AnimatorListenerAdapter;
import android.animation.Keyframe;
import android.animation.ObjectAnimator;
import android.animation.PropertyValuesHolder;
import android.animation.ValueAnimator;
import android.content.Context;
import android.os.Build;
import android.provider.Settings;
import android.view.View;

/**
 * The clay snail's cheer (#221): one small hop with a wiggle, under a second, after a right answer
 * and at the end of a game. It moves the picture only, never its colours or brightness, so nothing
 * flashes, and it makes no sound. It starts and ends at rest, plays once and never loops.
 */
final class Cheer {
  /** Long enough to see, well under the one second the family allowed. */
  static final long DURATION_MS = 700;

  /** Small enough to stay inside the feedback card's padding. */
  static final float HOP_DP = 10;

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
