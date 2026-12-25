package be.hershalpandya.appforkids;

import android.annotation.SuppressLint;
import android.content.Context;
import android.graphics.Bitmap;
import android.graphics.Canvas;
import android.graphics.Paint;
import android.graphics.RectF;
import android.view.View;

/**
 * The snail's path through a round: a stone for the start, then one for each question, pair or
 * card. The snail stands on the last one done. It is drawn above the task and never in it, and it
 * does not animate (C4). The progress words beside the task say the same, so screen readers skip
 * it.
 */
@SuppressLint("ViewConstructor") // Made in code only, never from XML.
final class TrailView extends View {
  private static final int HEIGHT_DP = 64;

  private final Views views;
  private final Bitmap snail;
  private final Look.Palette c = Look.COLORS;
  private final Paint paint = new Paint(Paint.ANTI_ALIAS_FLAG | Paint.FILTER_BITMAP_FLAG);
  private final RectF place = new RectF();
  private int done;
  private int steps = 1;

  TrailView(Context context, Views views, Bitmap snail) {
    super(context);
    this.views = views;
    this.snail = snail;
    setBackground(views.outlined(c.surface(), c.edge(), HEIGHT_DP / 2, 2));
    setImportantForAccessibility(IMPORTANT_FOR_ACCESSIBILITY_NO);
  }

  /** Stones walked so far, and in all. */
  int done() {
    return done;
  }

  int steps() {
    return steps;
  }

  void show(Round round) {
    done = round.answeredCount();
    steps = Math.max(1, round.itemCount());
    invalidate();
  }

  @Override
  protected void onMeasure(int widthMeasureSpec, int heightMeasureSpec) {
    setMeasuredDimension(MeasureSpec.getSize(widthMeasureSpec), views.dp(HEIGHT_DP));
  }

  @Override
  protected void onDraw(Canvas canvas) {
    float middle = getHeight() / 2f;
    float size = views.dp(52);
    float first = views.dp(12) + size / 2;
    float gap = (getWidth() - 2 * first) / steps;
    // Stones shrink in a long round, so they never touch.
    float radius = Math.min(views.dp(9), gap * 0.3f);

    paint.setStyle(Paint.Style.STROKE);
    paint.setStrokeCap(Paint.Cap.ROUND);
    paint.setStrokeWidth(views.dp(4));
    paint.setColor(c.edge());
    canvas.drawLine(first, middle, first + steps * gap, middle, paint);
    paint.setColor(c.primary());
    if (done > 0) canvas.drawLine(first, middle, first + done * gap, middle, paint);

    for (int i = 0; i <= steps; i++) {
      float x = first + i * gap;
      paint.setStyle(Paint.Style.FILL);
      paint.setColor(i <= done ? c.primary() : c.surface());
      canvas.drawCircle(x, middle, radius, paint);
      if (i <= done) continue;
      paint.setStyle(Paint.Style.STROKE);
      paint.setStrokeWidth(views.dp(2));
      paint.setColor(c.edge());
      canvas.drawCircle(x, middle, radius, paint);
    }

    float x = first + done * gap;
    if (snail == null) {
      paint.setStyle(Paint.Style.FILL);
      paint.setColor(c.primaryDepth());
      canvas.drawCircle(x, middle, views.dp(14), paint);
      return;
    }
    float tall = size * snail.getHeight() / snail.getWidth();
    place.set(x - size / 2, middle - tall / 2, x + size / 2, middle + tall / 2);
    canvas.drawBitmap(snail, null, place, paint);
  }
}
