package be.hershalpandya.appforkids;

import android.content.res.AssetManager;
import android.graphics.Bitmap;
import android.graphics.BitmapFactory;
import android.graphics.Canvas;
import android.graphics.Color;
import android.graphics.ColorFilter;
import android.graphics.Matrix;
import android.graphics.Paint;
import android.graphics.PixelFormat;
import android.graphics.Rect;
import android.graphics.drawable.Drawable;
import android.util.LruCache;
import java.io.IOException;
import java.io.InputStream;
import java.util.HashSet;
import java.util.Set;

/**
 * The bundled pictures in {@code assets/art}, cached in a bounded LRU bitmap cache. A missing
 * picture is {@code null}: a worksheet draft may have no card picture yet, and the screen then
 * shows its subject colour.
 */
final class Pictures {
  @FunctionalInterface
  interface Opener {
    InputStream open(String path) throws IOException;
  }

  private final Opener opener;
  private final LruCache<String, Bitmap> decoded;
  private final Set<String> missing = new HashSet<>();

  Pictures(AssetManager assets) {
    this(assets::open, defaultMaxCacheKiB());
  }

  Pictures(Opener opener, int maxSizeKiB) {
    this.opener = opener;
    this.decoded =
        new LruCache<>(Math.max(1, maxSizeKiB)) {
          @Override
          protected int sizeOf(String key, Bitmap bitmap) {
            return Math.max(1, (bitmap.getAllocationByteCount() + 1023) / 1024);
          }
        };
  }

  static int defaultMaxCacheKiB() {
    long eighthKiB = Runtime.getRuntime().maxMemory() / 8L / 1024L;
    return (int) Math.max(4 * 1024L, Math.min(32 * 1024L, eighthKiB));
  }

  Bitmap get(String path) {
    if (path == null) return null;
    Bitmap cached = decoded.get(path);
    if (cached != null) return cached;
    if (missing.contains(path)) return null;
    Bitmap bitmap = null;
    try (InputStream in = opener.open(path)) {
      bitmap = BitmapFactory.decodeStream(in);
    } catch (IOException ignored) {
      // Shown without the picture.
    }
    if (bitmap == null) {
      missing.add(path);
    } else {
      decoded.put(path, bitmap);
    }
    return bitmap;
  }

  /**
   * Fills its bounds with the picture, cropping the overflow evenly. As a scroll view's background
   * it stays put while the page scrolls, so the decoration stays at the screen's edges.
   */
  static final class Backdrop extends Drawable {
    /** Static ~18% page-tint scrim alpha applied during active rounds (A5, #370). */
    static final int FOCUS_VEIL_ALPHA = Math.round(0.18f * 255);

    private final Bitmap bitmap;
    private final int fallback;
    private final int veilAlpha;
    private final Paint paint = new Paint(Paint.FILTER_BITMAP_FLAG);
    private final Matrix matrix = new Matrix();

    Backdrop(Bitmap bitmap, int fallback) {
      this(bitmap, fallback, 0);
    }

    Backdrop(Bitmap bitmap, int fallback, int veilAlpha) {
      this.bitmap = bitmap;
      this.fallback = fallback;
      this.veilAlpha = Math.max(0, Math.min(255, veilAlpha));
    }

    int veilAlpha() {
      return veilAlpha;
    }

    @Override
    public void draw(Canvas canvas) {
      Rect bounds = getBounds();
      canvas.drawColor(fallback);
      if (bitmap == null || bounds.isEmpty()) return;
      float scale =
          Math.max(
              bounds.width() / (float) bitmap.getWidth(),
              bounds.height() / (float) bitmap.getHeight());
      matrix.setScale(scale, scale);
      matrix.postTranslate(
          bounds.left + (bounds.width() - bitmap.getWidth() * scale) / 2,
          bounds.top + (bounds.height() - bitmap.getHeight() * scale) / 2);
      canvas.save();
      canvas.clipRect(bounds);
      canvas.drawBitmap(bitmap, matrix, paint);
      if (veilAlpha > 0) {
        canvas.drawColor(
            Color.argb(
                veilAlpha, Color.red(fallback), Color.green(fallback), Color.blue(fallback)));
      }
      canvas.restore();
    }

    @Override
    public void setAlpha(int alpha) {
      paint.setAlpha(alpha);
    }

    @Override
    public void setColorFilter(ColorFilter filter) {
      paint.setColorFilter(filter);
    }

    @Override
    public int getOpacity() {
      return PixelFormat.OPAQUE;
    }
  }
}
