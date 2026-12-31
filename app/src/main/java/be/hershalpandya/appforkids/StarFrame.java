package be.hershalpandya.appforkids;

import android.animation.ValueAnimator;
import android.annotation.SuppressLint;
import android.content.Context;
import android.graphics.Bitmap;
import android.graphics.Canvas;
import android.graphics.Color;
import android.graphics.Paint;
import android.graphics.Rect;
import android.graphics.Typeface;
import android.view.MotionEvent;
import android.view.View;
import android.view.animation.DecelerateInterpolator;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

/**
 * A row of stars to count, drawn whole: more than five go in lines of five, like a five-frame, and
 * a card too narrow for the preferred size shrinks every star of the question alike. A child counts
 * only whole stars, so none is ever cut off by its card.
 *
 * <p>Children can tap individual stars to mark them counted (1, 2, 3…) visually with a mint ring, a
 * high-contrast numbered badge and a calm 180 ms 6% scale-pop (#370). Tapping a counted star again
 * clears it and re-numbers the rest. No spoken numbers.
 */
// Created from validated worksheet data in Java, never inflated from XML.
@SuppressLint("ViewConstructor")
final class StarFrame extends View {
  static final int PER_LINE = 5;
  static final long POP_DURATION_MS = Cheer.MICRO_MS;
  static final float POP_SCALE = 1.06f;

  private final Bitmap star;
  private final int count;
  private final int longest;
  private final int preferredSide;
  private final int across;
  private final int above;
  private final Paint paint = new Paint(Paint.ANTI_ALIAS_FLAG | Paint.FILTER_BITMAP_FLAG);
  private final Paint ringPaint = new Paint(Paint.ANTI_ALIAS_FLAG);
  private final Paint badgePaint = new Paint(Paint.ANTI_ALIAS_FLAG);
  private final Paint badgeBorderPaint = new Paint(Paint.ANTI_ALIAS_FLAG);
  private final Paint numberPaint = new Paint(Paint.ANTI_ALIAS_FLAG);
  private final Rect[] cells;
  private final Rect drawn = new Rect();
  private final List<Integer> counted = new ArrayList<>();
  private final float[] scales;
  private final ValueAnimator[] popAnimators;
  private int side;
  private int downIndex = -1;

  /**
   * {@code longest} is the most stars in any row of the question, so a short row's stars shrink as
   * much as a long one's; {@code preferredSide} is each star's size when the card is wide enough;
   * {@code across} and {@code above} are the space beside and above each star, in pixels.
   */
  StarFrame(
      Context context,
      Bitmap star,
      int count,
      int longest,
      int preferredSide,
      int across,
      int above) {
    super(context);
    this.star = star;
    this.count = count;
    this.longest = longest;
    this.preferredSide = preferredSide;
    this.across = across;
    this.above = above;
    this.side = preferredSide;
    cells = new Rect[count];
    scales = new float[count];
    popAnimators = new ValueAnimator[count];
    for (int i = 0; i < count; i++) {
      cells[i] = new Rect();
      scales[i] = 1f;
    }
    float density = context.getResources().getDisplayMetrics().density;
    Look.Palette c = Look.COLORS;
    ringPaint.setStyle(Paint.Style.STROKE);
    ringPaint.setStrokeWidth(Math.max(2f, 3f * density));
    ringPaint.setColor(c.goodDepth());
    badgePaint.setStyle(Paint.Style.FILL);
    badgePaint.setColor(c.goodDepth());
    badgeBorderPaint.setStyle(Paint.Style.STROKE);
    badgeBorderPaint.setStrokeWidth(Math.max(1f, 1.5f * density));
    badgeBorderPaint.setColor(Color.WHITE);
    numberPaint.setColor(Color.WHITE);
    numberPaint.setTextAlign(Paint.Align.CENTER);
    numberPaint.setTypeface(Typeface.create(Typeface.DEFAULT, Typeface.BOLD));
  }

  /** Indices of the counted stars, in the order the child tapped them. */
  List<Integer> countedOrder() {
    return Collections.unmodifiableList(new ArrayList<>(counted));
  }

  /** The 1-based badge number on star {@code index}, or 0 if not counted. */
  int countNumber(int index) {
    return counted.indexOf(index) + 1;
  }

  /** Toggles star {@code index} counted/uncounted, re-numbering remaining stars cleanly to 1..k. */
  void tapStar(int index) {
    if (index < 0 || index >= count) return;
    if (counted.remove(Integer.valueOf(index))) {
      stopPop(index);
      scales[index] = 1f;
      invalidate();
      return;
    }
    counted.add(index);
    startPop(index);
    invalidate();
  }

  /** Clears all counted stars and stops any running pop animations. */
  void resetCounted() {
    counted.clear();
    for (int i = 0; i < count; i++) {
      stopPop(i);
      scales[i] = 1f;
    }
    invalidate();
  }

  private void startPop(int index) {
    stopPop(index);
    if (!Cheer.enabled || !Cheer.animationsOn(getContext())) {
      scales[index] = 1f;
      return;
    }
    ValueAnimator pop = ValueAnimator.ofFloat(1f, POP_SCALE, 1f);
    pop.setDuration(POP_DURATION_MS);
    pop.setInterpolator(new DecelerateInterpolator());
    pop.addUpdateListener(
        animation -> {
          scales[index] = (float) animation.getAnimatedValue();
          invalidate();
        });
    popAnimators[index] = pop;
    pop.start();
  }

  private void stopPop(int index) {
    if (popAnimators[index] != null) {
      popAnimators[index].cancel();
      popAnimators[index] = null;
    }
  }

  @Override
  protected void onDetachedFromWindow() {
    super.onDetachedFromWindow();
    for (int i = 0; i < count; i++) {
      stopPop(i);
      scales[i] = 1f;
    }
  }

  private int starAt(float x, float y) {
    int best = -1;
    float bestDist = Float.MAX_VALUE;
    for (int i = 0; i < count; i++) {
      Rect cell = cells[i];
      if (x >= cell.left - across
          && x <= cell.right + across
          && y >= cell.top - above
          && y <= cell.bottom + above) {
        float dx = x - cell.exactCenterX();
        float dy = y - cell.exactCenterY();
        float dist = dx * dx + dy * dy;
        if (dist < bestDist) {
          bestDist = dist;
          best = i;
        }
      }
    }
    return best;
  }

  @Override
  public boolean onTouchEvent(MotionEvent event) {
    int action = event.getActionMasked();
    if (action == MotionEvent.ACTION_DOWN) {
      downIndex = starAt(event.getX(), event.getY());
      return downIndex >= 0 || super.onTouchEvent(event);
    }
    if (action == MotionEvent.ACTION_CANCEL) {
      downIndex = -1;
      return false;
    }
    if (action == MotionEvent.ACTION_UP) {
      int hit = starAt(event.getX(), event.getY());
      int tapped = downIndex;
      downIndex = -1;
      if (tapped >= 0 && hit == tapped) {
        tapStar(tapped);
        performClick();
        return true;
      }
    }
    return super.onTouchEvent(event);
  }

  @Override
  public boolean performClick() {
    return super.performClick();
  }

  @Override
  protected void onMeasure(int widthSpec, int heightSpec) {
    int perLine = Math.min(count, PER_LINE);
    int wanted = perLine * (preferredSide + 2 * across);
    int width = MeasureSpec.getMode(widthSpec) == MeasureSpec.UNSPECIFIED ? wanted : 0;
    if (width == 0) width = MeasureSpec.getSize(widthSpec);
    side = Math.max(1, Math.min(preferredSide, width / Math.min(longest, PER_LINE) - 2 * across));
    int lines = (count + PER_LINE - 1) / PER_LINE;
    int contentWidth = perLine * (side + 2 * across);
    int measuredWidth =
        MeasureSpec.getMode(widthSpec) == MeasureSpec.EXACTLY
            ? width
            : Math.min(width, contentWidth);
    setMeasuredDimension(measuredWidth, lines * (side + 2 * above));
  }

  @Override
  protected void onLayout(boolean changed, int left, int top, int right, int bottom) {
    int perLine = Math.min(count, PER_LINE);
    int cell = side + 2 * across;
    int start = (getWidth() - perLine * cell) / 2;
    for (int i = 0; i < count; i++) {
      int x = start + (i % PER_LINE) * cell + across;
      int y = (i / PER_LINE) * (side + 2 * above) + above;
      cells[i].set(x, y, x + side, y + side);
    }
  }

  /** Where each star is drawn, in this view's coordinates, line by line. */
  List<Rect> starBounds() {
    List<Rect> bounds = new ArrayList<>();
    for (Rect cell : cells) bounds.add(new Rect(cell));
    return bounds;
  }

  @Override
  protected void onDraw(Canvas canvas) {
    float scale = Math.min((float) side / star.getWidth(), (float) side / star.getHeight());
    int width = Math.round(star.getWidth() * scale);
    int height = Math.round(star.getHeight() * scale);
    float badgeRadius = Math.max(8f, side * 0.22f);
    numberPaint.setTextSize(badgeRadius * 1.25f);
    float textBaselineOffset = -(numberPaint.descent() + numberPaint.ascent()) / 2f;
    for (int i = 0; i < count; i++) {
      Rect cell = cells[i];
      int x = cell.left + (side - width) / 2;
      int y = cell.top + (side - height) / 2;
      drawn.set(x, y, x + width, y + height);
      int number = countNumber(i);
      float pop = scales[i];
      int save = -1;
      if (pop != 1f) {
        save = canvas.save();
        canvas.scale(pop, pop, cell.exactCenterX(), cell.exactCenterY());
      }
      if (number > 0) {
        float ringRadius = Math.max(1f, side / 2f - ringPaint.getStrokeWidth() / 2f);
        canvas.drawCircle(cell.exactCenterX(), cell.exactCenterY(), ringRadius, ringPaint);
      }
      canvas.drawBitmap(star, null, drawn, paint);
      if (number > 0) {
        float bx = Math.min(cell.right - badgeRadius * 0.7f, getWidth() - badgeRadius - 1f);
        float by = Math.max(cell.top + badgeRadius * 0.7f, badgeRadius + 1f);
        canvas.drawCircle(bx, by, badgeRadius, badgePaint);
        canvas.drawCircle(bx, by, badgeRadius, badgeBorderPaint);
        canvas.drawText(String.valueOf(number), bx, by + textBaselineOffset, numberPaint);
      }
      if (save != -1) canvas.restoreToCount(save);
    }
  }
}
