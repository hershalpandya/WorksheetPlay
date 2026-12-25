package be.hershalpandya.appforkids;

import android.annotation.SuppressLint;
import android.content.Context;
import android.view.View;
import android.view.ViewGroup;

/**
 * The catalogue's heading, subject chips and filters button on one row when they fit, so the games
 * start higher; else the chips take the next row, and a button too long to stand beside the heading
 * takes the last one. Children are added in that reading order.
 */
@SuppressLint("ViewConstructor") // Only ever built from code.
final class ControlsRow extends ViewGroup {
  private final View start;
  private final WrapRow middle;
  private final View end;
  private final int gap;
  private boolean oneRow;
  private boolean endBelow;

  /** {@code middle} may be null. */
  ControlsRow(Context context, View start, WrapRow middle, View end, int gap) {
    super(context);
    this.start = start;
    this.middle = middle;
    this.end = end;
    this.gap = gap;
    addView(start);
    if (middle != null) addView(middle);
    addView(end);
  }

  @Override
  protected void onMeasure(int widthMeasureSpec, int heightMeasureSpec) {
    int width = MeasureSpec.getSize(widthMeasureSpec);
    int childWidth = MeasureSpec.makeMeasureSpec(width, MeasureSpec.AT_MOST);
    int childHeight = MeasureSpec.makeMeasureSpec(0, MeasureSpec.UNSPECIFIED);
    for (int i = 0; i < getChildCount(); i++) getChildAt(i).measure(childWidth, childHeight);
    int ends = start.getMeasuredWidth() + gap + end.getMeasuredWidth();
    endBelow = ends > width;
    int height = start.getMeasuredHeight();
    if (!endBelow) height = Math.max(height, end.getMeasuredHeight());
    oneRow = !endBelow && (middle == null || ends + gap + middle.naturalWidth() <= width);
    if (middle != null) {
      if (oneRow) {
        middle.measure(
            MeasureSpec.makeMeasureSpec(middle.naturalWidth(), MeasureSpec.EXACTLY), childHeight);
        height = Math.max(height, middle.getMeasuredHeight());
      } else {
        height += gap + middle.getMeasuredHeight();
      }
    }
    if (endBelow) height += gap + end.getMeasuredHeight();
    setMeasuredDimension(width, height);
  }

  @Override
  protected void onLayout(boolean changed, int l, int t, int r, int b) {
    int width = r - l;
    int first = start.getMeasuredHeight();
    if (!endBelow) first = Math.max(first, end.getMeasuredHeight());
    if (middle != null && oneRow) first = Math.max(first, middle.getMeasuredHeight());
    place(start, 0, 0, first);
    if (endBelow) place(end, 0, b - t - end.getMeasuredHeight(), end.getMeasuredHeight());
    else place(end, width - end.getMeasuredWidth(), 0, first);
    if (middle == null) return;
    if (oneRow) place(middle, start.getMeasuredWidth() + gap, 0, first);
    else place(middle, 0, first + gap, middle.getMeasuredHeight());
  }

  private static void place(View child, int left, int top, int rowHeight) {
    int y = top + (rowHeight - child.getMeasuredHeight()) / 2;
    child.layout(left, y, left + child.getMeasuredWidth(), y + child.getMeasuredHeight());
  }
}
