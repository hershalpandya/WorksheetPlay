package be.hershalpandya.appforkids;

import android.annotation.SuppressLint;
import android.content.Context;
import android.view.View;
import android.view.ViewGroup;

/** Horizontal flow container that wraps its children onto a new row instead of clipping them. */
@SuppressLint("ViewConstructor") // Only ever built from code.
final class WrapRow extends ViewGroup {
  private final int hGap;
  private final int vGap;

  WrapRow(Context context, int hGap, int vGap) {
    super(context);
    this.hGap = hGap;
    this.vGap = vGap;
  }

  @Override
  protected void onMeasure(int widthMeasureSpec, int heightMeasureSpec) {
    int maxWidth = MeasureSpec.getSize(widthMeasureSpec);
    int childWidthSpec = MeasureSpec.makeMeasureSpec(maxWidth, MeasureSpec.AT_MOST);
    int childHeightSpec = MeasureSpec.makeMeasureSpec(0, MeasureSpec.UNSPECIFIED);
    int x = 0;
    int maxRowWidth = 0;
    int totalHeight = 0;
    int rowHeight = 0;
    for (int i = 0; i < getChildCount(); i++) {
      View child = getChildAt(i);
      if (child.getVisibility() == GONE) continue;
      child.measure(childWidthSpec, childHeightSpec);
      int w = child.getMeasuredWidth();
      int h = child.getMeasuredHeight();
      if (x > 0 && x + w > maxWidth) {
        maxRowWidth = Math.max(maxRowWidth, x - hGap);
        totalHeight += rowHeight + vGap;
        x = 0;
        rowHeight = 0;
      }
      x += w + hGap;
      rowHeight = Math.max(rowHeight, h);
    }
    if (x > 0) maxRowWidth = Math.max(maxRowWidth, x - hGap);
    totalHeight += rowHeight;
    int measuredWidth =
        MeasureSpec.getMode(widthMeasureSpec) == MeasureSpec.EXACTLY
            ? maxWidth
            : Math.min(maxWidth, maxRowWidth);
    setMeasuredDimension(measuredWidth, totalHeight);
  }

  @Override
  protected void onLayout(boolean changed, int l, int t, int r, int b) {
    int maxWidth = r - l;
    int count = getChildCount();
    int y = 0;
    int rowStart = 0;
    while (rowStart < count) {
      int x = 0;
      int rowHeight = 0;
      int rowEnd = rowStart;
      while (rowEnd < count) {
        View child = getChildAt(rowEnd);
        if (child.getVisibility() == GONE) {
          rowEnd++;
          continue;
        }
        int w = child.getMeasuredWidth();
        if (x > 0 && x + w > maxWidth) break;
        rowHeight = Math.max(rowHeight, child.getMeasuredHeight());
        x += w + hGap;
        rowEnd++;
      }
      x = 0;
      for (int i = rowStart; i < rowEnd; i++) {
        View child = getChildAt(i);
        if (child.getVisibility() == GONE) continue;
        int w = child.getMeasuredWidth();
        int h = child.getMeasuredHeight();
        int top = y + (rowHeight - h) / 2;
        child.layout(x, top, x + w, top + h);
        x += w + hGap;
      }
      y += rowHeight + vGap;
      rowStart = rowEnd;
    }
  }

  /** The width of every child on one row, once measured. */
  int naturalWidth() {
    int width = 0;
    for (int i = 0; i < getChildCount(); i++) {
      View child = getChildAt(i);
      if (child.getVisibility() == GONE) continue;
      width += (width == 0 ? 0 : hGap) + child.getMeasuredWidth();
    }
    return width;
  }
}
