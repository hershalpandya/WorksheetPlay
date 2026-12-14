package be.hershalpandya.appforkids;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertNull;
import static org.junit.Assert.assertSame;
import static org.junit.Assert.assertTrue;

import android.graphics.Bitmap;
import android.graphics.Color;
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
