package be.hershalpandya.appforkids;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertTrue;

import android.content.Context;
import android.graphics.Rect;
import android.view.View;
import org.junit.Test;
import org.junit.runner.RunWith;
import org.robolectric.RobolectricTestRunner;
import org.robolectric.RuntimeEnvironment;
import org.robolectric.annotation.Config;

/** The heading, chips and filters button never cover each other, however long the button gets. */
@RunWith(RobolectricTestRunner.class)
@Config(sdk = 35)
public final class ControlsRowTest {
  private static final int GAP = 10;
  private final Context context = RuntimeEnvironment.getApplication();
  private final View heading = box(300);
  private final View filters = box(400);
  private final WrapRow chips = new WrapRow(context, GAP, GAP);

  @Test
  public void everythingSharesOneRowWhenItFits() {
    int height = layOut(1000);
    assertEquals(50, height);
    assertEquals(1000, filters.getRight());
  }

  @Test
  public void aLongFiltersButtonTakesItsOwnRow() {
    int height = layOut(500);
    Rect[] places = {place(heading), place(chips), place(filters)};
    for (int i = 0; i < places.length; i++) {
      assertTrue(places[i].toString(), places[i].right <= 500 && places[i].bottom <= height);
      for (int j = i + 1; j < places.length; j++) {
        assertFalse(places[i] + " " + places[j], Rect.intersects(places[i], places[j]));
      }
    }
  }

  private int layOut(int width) {
    chips.addView(box(100));
    ControlsRow row = new ControlsRow(context, heading, chips, filters, GAP);
    row.measure(
        View.MeasureSpec.makeMeasureSpec(width, View.MeasureSpec.EXACTLY),
        View.MeasureSpec.makeMeasureSpec(0, View.MeasureSpec.UNSPECIFIED));
    row.layout(0, 0, width, row.getMeasuredHeight());
    return row.getMeasuredHeight();
  }

  private View box(int width) {
    return new View(context) {
      @Override
      protected void onMeasure(int widthSpec, int heightSpec) {
        setMeasuredDimension(Math.min(width, MeasureSpec.getSize(widthSpec)), 50);
      }
    };
  }

  private static Rect place(View view) {
    return new Rect(view.getLeft(), view.getTop(), view.getRight(), view.getBottom());
  }
}
