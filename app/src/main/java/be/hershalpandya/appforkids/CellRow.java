package be.hershalpandya.appforkids;

import android.content.Context;
import android.view.View;
import android.widget.LinearLayout;
import android.widget.Space;

/** A row of equally wide cells, a gap apart. */
final class CellRow {

  static LinearLayout create(Context context) {
    LinearLayout row = new LinearLayout(context);
    row.setOrientation(LinearLayout.HORIZONTAL);
    row.setBaselineAligned(false);
    return row;
  }

  /**
   * Makes {@code cell} the row's next equal cell, {@code gapPx} after the one before it. A cell
   * already in the row, as a grid card is, only takes its size.
   */
  static void place(LinearLayout row, View cell, int height, int gapPx) {
    if (cell.getParent() == null) row.addView(cell);
    LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(0, height, 1);
    if (row.indexOfChild(cell) > 0) params.setMarginStart(gapPx);
    cell.setLayoutParams(params);
  }

  /** Empty cells up to {@code columns}, so a short row's cells are as wide as the others. */
  static void fill(LinearLayout row, int columns, int height, int gapPx) {
    while (row.getChildCount() < columns) {
      place(row, new Space(row.getContext()), height, gapPx);
    }
  }

  private CellRow() {}
}
