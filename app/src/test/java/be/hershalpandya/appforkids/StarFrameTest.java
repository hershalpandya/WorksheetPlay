package be.hershalpandya.appforkids;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertTrue;

import android.graphics.Bitmap;
import android.view.View.MeasureSpec;
import org.junit.Test;
import org.junit.runner.RunWith;
import org.robolectric.RobolectricTestRunner;
import org.robolectric.RuntimeEnvironment;
import org.robolectric.annotation.Config;

@RunWith(RobolectricTestRunner.class)
@Config(sdk = 35)
public final class StarFrameTest {
  @Test
  public void everyRowOfAQuestionShrinksAlikeOnANarrowCard() {
    int longRow = starSide(4, 4, 300);

    assertTrue("the card must be too narrow for the preferred size", longRow < 100);
    assertEquals(longRow, starSide(2, 4, 300));
  }

  @Test
  public void aWideCardKeepsThePreferredSize() {
    assertEquals(100, starSide(4, 4, 1000));
    assertEquals(100, starSide(2, 4, 1000));
  }

  private static int starSide(int count, int longest, int width) {
    Bitmap star = Bitmap.createBitmap(10, 10, Bitmap.Config.ARGB_8888);
    StarFrame row =
        new StarFrame(RuntimeEnvironment.getApplication(), star, count, longest, 100, 6, 4);
    row.measure(
        MeasureSpec.makeMeasureSpec(width, MeasureSpec.EXACTLY),
        MeasureSpec.makeMeasureSpec(0, MeasureSpec.UNSPECIFIED));
    row.layout(0, 0, row.getMeasuredWidth(), row.getMeasuredHeight());
    return row.starBounds().get(0).width();
  }
}
