package be.hershalpandya.appforkids;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertNotNull;
import static org.junit.Assert.assertTrue;

import android.util.TypedValue;
import android.view.View;
import android.widget.TextView;
import java.util.ArrayList;
import java.util.List;
import org.junit.Rule;
import org.junit.Test;
import org.junit.runner.RunWith;
import org.robolectric.RobolectricTestRunner;
import org.robolectric.RuntimeEnvironment;
import org.robolectric.annotation.Config;
import org.robolectric.annotation.GraphicsMode;

/** The child's name above the games stays readable on tablets smaller than the family's (#327). */
@RunWith(RobolectricTestRunner.class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(sdk = 35)
public final class ChildHeaderTest {
  @Rule public final TestHooks hooks = new TestHooks();

  @Test
  public void aNameKeepsItsSizeOnTheNarrowestWideScreen() {
    TextView name = nameAt(840, "Christophe");
    assertEquals(sp(name, 22), name.getTextSize(), 0.5f);
  }

  @Test
  public void aNameKeepsItsSizeOnTheNarrowestOneRowHeader() {
    TextView name = nameAt(1100, "Christophe");
    assertEquals(sp(name, 22), name.getTextSize(), 0.5f);
  }

  @Test
  public void aVeryLongNameNeverShrinksBelowReadableSize() {
    TextView name = nameAt(840, "W".repeat(40));
    assertTrue("" + name.getTextSize(), name.getTextSize() >= sp(name, Views.SMALLEST_NAME_SP));
  }

  private static TextView nameAt(int width, String child) {
    AppScreens app = new AppScreens(Device.TABLET_100);
    app.launch();
    app.addChild(child);
    RuntimeEnvironment.setQualifiers("fr-w" + width + "dp-h600dp-land-hdpi");
    app.relaunch().tap(child);
    ArrayList<View> found = new ArrayList<>();
    View root = app.activity().getWindow().getDecorView();
    root.findViewsWithText(found, "Pour " + child, View.FIND_VIEWS_WITH_TEXT);
    assertEquals(1, found.size());
    assertNotNull(app.control("Changer d’enfant"));
    if (child.length() < 20) {
      assertEquals(List.of(), LayoutChecks.problems(root, root));
    }
    return (TextView) found.get(0);
  }

  private static float sp(View view, float size) {
    return TypedValue.applyDimension(
        TypedValue.COMPLEX_UNIT_SP, size, view.getResources().getDisplayMetrics());
  }
}
