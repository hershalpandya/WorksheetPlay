package be.hershalpandya.appforkids;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertNotEquals;
import static org.junit.Assert.assertNull;
import static org.junit.Assert.assertSame;
import static org.junit.Assert.assertTrue;

import android.graphics.Bitmap;
import android.graphics.Canvas;
import android.graphics.Color;
import android.view.View;
import android.view.ViewGroup;
import java.io.IOException;
import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.HashMap;
import java.util.Map;
import org.junit.Before;
import org.junit.Rule;
import org.junit.Test;
import org.junit.rules.TemporaryFolder;
import org.junit.runner.RunWith;
import org.robolectric.RobolectricTestRunner;
import org.robolectric.annotation.Config;

/** Bounded LRU bitmap caching and missing-asset handling in {@link Pictures}. */
@RunWith(RobolectricTestRunner.class)
@Config(sdk = 35)
public final class PicturesTest {
  @Rule public final TemporaryFolder temp = new TemporaryFolder();

  private Path root;
  private Map<String, Integer> openCounts;

  @Before
  public void setUp() throws Exception {
    root = temp.getRoot().toPath();
    openCounts = new HashMap<>();
    writePng("a.png", Color.RED);
    writePng("b.png", Color.GREEN);
    writePng("c.png", Color.BLUE);
  }

  @Test
  public void reusesCachedBitmapWithoutReopeningAsset() {
    Pictures pictures = new Pictures(countingOpener(), 1024);

    Bitmap first = pictures.get("a.png");
    Bitmap second = pictures.get("a.png");

    assertSame(first, second);
    assertEquals(Integer.valueOf(1), openCounts.get("a.png"));
  }

  @Test
  public void evictsLeastRecentlyUsedBitmapWhenBudgetExceeded() {
    // Each 64x64 ARGB_8888 bitmap is 16 KiB; 36 KiB fits two bitmaps, evicting the third.
    Pictures pictures = new Pictures(countingOpener(), 36);

    pictures.get("a.png");
    pictures.get("b.png");
    pictures.get("a.png"); // Refreshes a.png so b.png becomes least recently used.
    pictures.get("c.png"); // Evicts b.png.

    assertEquals(Integer.valueOf(1), openCounts.get("a.png"));
    assertEquals(Integer.valueOf(1), openCounts.get("b.png"));
    assertEquals(Integer.valueOf(1), openCounts.get("c.png"));

    pictures.get("a.png");
    pictures.get("c.png");
    assertEquals(Integer.valueOf(1), openCounts.get("a.png"));
    assertEquals(Integer.valueOf(1), openCounts.get("c.png"));

    pictures.get("b.png");
    assertEquals(Integer.valueOf(2), openCounts.get("b.png"));
  }

  @Test
  public void cachesMissingAssetsAsNullWithoutRepeatedOpens() {
    Pictures pictures = new Pictures(countingOpener(), 1024);

    assertNull(pictures.get("missing.png"));
    assertNull(pictures.get("missing.png"));
    assertNull(pictures.get(null));
    assertEquals(Integer.valueOf(1), openCounts.get("missing.png"));
  }

  @Test
  public void defaultCacheSizeRespectsBounds() {
    int maxKiB = Pictures.defaultMaxCacheKiB();
    assertTrue(maxKiB >= 4 * 1024);
    assertTrue(maxKiB <= 32 * 1024);
  }

  @Test
  @org.robolectric.annotation.GraphicsMode(org.robolectric.annotation.GraphicsMode.Mode.NATIVE)
  public void backdropFocusVeilDrawsPageTintScrimAndDefaultsToZero() {
    Bitmap source = Bitmap.createBitmap(8, 8, Bitmap.Config.ARGB_8888);
    source.eraseColor(Color.rgb(20, 40, 200));
    int pageColor = Color.rgb(250, 245, 235);

    Pictures.Backdrop clear = new Pictures.Backdrop(source, pageColor);
    assertEquals(0, clear.veilAlpha());
    int clearPixel = drawCenterPixel(clear);
    assertEquals(Color.rgb(20, 40, 200), clearPixel);

    Pictures.Backdrop veiled =
        new Pictures.Backdrop(source, pageColor, Pictures.Backdrop.FOCUS_VEIL_ALPHA);
    assertEquals(46, veiled.veilAlpha());
    int veiledPixel = drawCenterPixel(veiled);
    assertNotEquals(clearPixel, veiledPixel);
    assertTrue(Color.red(veiledPixel) > Color.red(clearPixel));

    // Veil alpha clamps to [0, 255] and handles a null bitmap safely.
    assertEquals(0, new Pictures.Backdrop(source, pageColor, -10).veilAlpha());
    assertEquals(255, new Pictures.Backdrop(source, pageColor, 300).veilAlpha());
    Pictures.Backdrop missing =
        new Pictures.Backdrop(null, pageColor, Pictures.Backdrop.FOCUS_VEIL_ALPHA);
    assertEquals(pageColor, drawCenterPixel(missing));
    source.recycle();
  }

  @Test
  public void mainActivityAppliesBackdropVeilOnlyDuringRounds() throws Exception {
    org.robolectric.android.controller.ActivityController<MainActivity> controller =
        org.robolectric.Robolectric.buildActivity(MainActivity.class).setup();
    MainActivity activity = controller.get();
    LocalData.Child child = addChildForVeilTest(activity);
    activity.chooseChild(child);
    assertEquals(0, backdropVeilAlpha(activity));

    activity.openGame(activity.games().get(0));
    assertEquals(Screen.INSTRUCTIONS, activity.screen());
    assertEquals(0, backdropVeilAlpha(activity));

    activity.startRound();
    assertEquals(Screen.ROUND, activity.screen());
    assertEquals(Pictures.Backdrop.FOCUS_VEIL_ALPHA, backdropVeilAlpha(activity));

    activity.show(Screen.COMPLETE);
    assertEquals(0, backdropVeilAlpha(activity));
  }

  private static LocalData.Child addChildForVeilTest(MainActivity activity) {
    assertEquals(LocalData.AddResult.ADDED, activity.localData().addChild("Veil"));
    activity.localData().loadChildren();
    return activity.localData().children().get(0);
  }

  private static int backdropVeilAlpha(MainActivity activity) {
    ViewGroup content = activity.findViewById(android.R.id.content);
    View scroll = content.getChildAt(0);
    assertTrue(scroll.getBackground() instanceof Pictures.Backdrop);
    return ((Pictures.Backdrop) scroll.getBackground()).veilAlpha();
  }

  private static int drawCenterPixel(Pictures.Backdrop backdrop) {
    Bitmap canvasBitmap = Bitmap.createBitmap(8, 8, Bitmap.Config.ARGB_8888);
    Canvas canvas = new Canvas(canvasBitmap);
    backdrop.setBounds(0, 0, 8, 8);
    backdrop.draw(canvas);
    int pixel = canvasBitmap.getPixel(4, 4);
    canvasBitmap.recycle();
    return pixel;
  }

  private Pictures.Opener countingOpener() {
    return path -> {
      openCounts.merge(path, 1, Integer::sum);
      return Files.newInputStream(root.resolve(path));
    };
  }

  private void writePng(String name, int color) throws IOException {
    Bitmap bitmap = Bitmap.createBitmap(64, 64, Bitmap.Config.ARGB_8888);
    bitmap.eraseColor(color);
    try (OutputStream out = Files.newOutputStream(root.resolve(name))) {
      bitmap.compress(Bitmap.CompressFormat.PNG, 100, out);
    } finally {
      bitmap.recycle();
    }
  }
}
