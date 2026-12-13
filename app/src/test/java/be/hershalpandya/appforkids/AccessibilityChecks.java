package be.hershalpandya.appforkids;

import android.content.res.ColorStateList;
import android.graphics.Bitmap;
import android.graphics.Canvas;
import android.graphics.Color;
import android.graphics.Rect;
import android.graphics.Typeface;
import android.text.Layout;
import android.view.View;
import android.view.ViewGroup;
import android.widget.ImageButton;
import android.widget.TextView;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

/**
 * Explains, in words, the accessibility faults of one window (#210): a control a screen reader
 * cannot name, a touch target under 48 dp, and words that do not stand out from what is drawn
 * behind them by WCAG AA (4.5:1, or 3:1 for large text).
 */
final class AccessibilityChecks {
  static final int MIN_TARGET_DP = 48;
  static final double TEXT = 4.5;
  static final double LARGE_TEXT = 3.0;
  static final double ICON = 3.0;

  /** Share of the pixels behind a line of words allowed below the ratio: edges and shading. */
  private static final double TOLERATED_SHARE = 0.1;

  private AccessibilityChecks() {}

  /** The text of each view that labels another, by the labelled view's ID ({@code labelFor}). */
  private static final java.util.Map<Integer, String> labels = new java.util.HashMap<>();

  private static void findLabels(View view) {
    if (view instanceof TextView && view.getLabelFor() != View.NO_ID) {
      labels.put(view.getLabelFor(), ((TextView) view).getText().toString().trim());
    }
    if (view instanceof ViewGroup) {
      ViewGroup group = (ViewGroup) view;
      for (int i = 0; i < group.getChildCount(); i++) findLabels(group.getChildAt(i));
    }
  }

  static List<String> problems(View root) {
    List<String> problems = new ArrayList<>();
    float density = root.getResources().getDisplayMetrics().density;
    List<TextView> texts = new ArrayList<>();
    List<ImageButton> icons = new ArrayList<>();
    labels.clear();
    findLabels(root);
    collect(root, density, problems, texts, icons);
    checkContrast(root, density, texts, icons, problems);
    return problems;
  }

  private static void collect(
      View view,
      float density,
      List<String> problems,
      List<TextView> texts,
      List<ImageButton> icons) {
    if (!view.isShown() || view.getWidth() == 0 || view.getHeight() == 0) return;
    if (view.isClickable() && view.isEnabled()) {
      if (accessibleName(view).isEmpty()) {
        problems.add(describe(view) + " has no name a screen reader can announce");
      }
      int widthDp = Math.round(view.getWidth() / density);
      int heightDp = Math.round(view.getHeight() / density);
      if (widthDp < MIN_TARGET_DP || heightDp < MIN_TARGET_DP) {
        problems.add(
            describe(view)
                + " is a "
                + widthDp
                + "×"
                + heightDp
                + " dp touch target, under "
                + MIN_TARGET_DP
                + " dp");
      }
    }
    if (view instanceof TextView
        && ((TextView) view).getText().length() > 0
        && !logotype((TextView) view)) {
      texts.add((TextView) view);
    }
    // WCAG exempts inactive controls, such as a 🔊 dimmed while it waits (#191).
    if (view instanceof ImageButton
        && view.isEnabled()
        && ((ImageButton) view).getDrawable() != null) {
      icons.add((ImageButton) view);
    }
    if (view instanceof ViewGroup) {
      ViewGroup group = (ViewGroup) view;
      for (int i = 0; i < group.getChildCount(); i++) {
        collect(group.getChildAt(i), density, problems, texts, icons);
      }
    }
  }

  /**
   * What TalkBack reads for a control: its description, else its text, else the text that labels
   * it, else a field's hint.
   */
  static String accessibleName(View view) {
    CharSequence described = view.getContentDescription();
    if (described != null && described.toString().trim().length() > 0) {
      return described.toString().trim();
    }
    if (view instanceof TextView) {
      TextView text = (TextView) view;
      if (text.getText().toString().trim().length() > 0) return text.getText().toString().trim();
    }
    String label = view.getId() == View.NO_ID ? null : labels.get(view.getId());
    if (label != null && !label.isEmpty()) return label;
    if (view instanceof TextView && ((TextView) view).getHint() != null) {
      return ((TextView) view).getHint().toString().trim();
    }
    return "";
  }

  /**
   * WCAG exempts logotypes from contrast: the app's name beside the snail is its logo, and the PR
   * for #210 lists its colour for the parent instead.
   */
  private static boolean logotype(TextView text) {
    return text.getText().toString().equals(text.getResources().getString(R.string.app_name));
  }

  /**
   * Draws the window once with every word and 🔊 hidden, then measures each line of words, and each
   * 🔊, against the pixels that were behind it, so pictures, gradients and card colours all count.
   */
  private static void checkContrast(
      View root,
      float density,
      List<TextView> texts,
      List<ImageButton> icons,
      List<String> problems) {
    if (root.getWidth() == 0 || root.getHeight() == 0) return;
    if (texts.isEmpty() && icons.isEmpty()) return;
    Bitmap shown = draw(root);
    List<ColorStateList> colors = new ArrayList<>();
    for (TextView text : texts) {
      colors.add(text.getTextColors());
      text.setTextColor(Color.TRANSPARENT);
    }
    int[] alphas = new int[icons.size()];
    for (int i = 0; i < icons.size(); i++) {
      alphas[i] = icons.get(i).getImageAlpha();
      icons.get(i).setImageAlpha(0);
    }
    Bitmap behind;
    try {
      behind = draw(root);
    } finally {
      for (int i = 0; i < texts.size(); i++) texts.get(i).setTextColor(colors.get(i));
      for (int i = 0; i < icons.size(); i++) icons.get(i).setImageAlpha(alphas[i]);
    }
    int[] rootOrigin = new int[2];
    root.getLocationOnScreen(rootOrigin);
    for (TextView text : texts) {
      String fault = contrastFault(text, behind, rootOrigin, density);
      if (fault != null) problems.add(fault);
    }
    for (ImageButton icon : icons) {
      String fault = iconFault(icon, shown, behind, rootOrigin);
      if (fault != null) problems.add(fault);
    }
    shown.recycle();
    behind.recycle();
  }

  private static Bitmap draw(View root) {
    Bitmap bitmap = Bitmap.createBitmap(root.getWidth(), root.getHeight(), Bitmap.Config.ARGB_8888);
    root.draw(new Canvas(bitmap));
    return bitmap;
  }

  /** The part of {@code view} the user can see, in the coordinates of the window's bitmap. */
  private static Rect visible(View view, int[] rootOrigin) {
    Rect visible = new Rect();
    if (!view.getGlobalVisibleRect(visible)) return null;
    int[] windowOrigin = new int[2];
    view.getRootView().getLocationOnScreen(windowOrigin);
    visible.offset(windowOrigin[0] - rootOrigin[0], windowOrigin[1] - rootOrigin[1]);
    return visible;
  }

  /**
   * The 🔊's drawn pixels against what was behind them: its strongest quarter has to reach 3:1, as
   * the thin strokes' anti-aliased edges never do.
   */
  private static String iconFault(ImageButton icon, Bitmap shown, Bitmap behind, int[] rootOrigin) {
    Rect area = visible(icon, rootOrigin);
    if (area == null) return null;
    List<Double> ratios = new ArrayList<>();
    for (int y = Math.max(0, area.top); y < Math.min(shown.getHeight(), area.bottom); y++) {
      for (int x = Math.max(0, area.left); x < Math.min(shown.getWidth(), area.right); x++) {
        int drawn = shown.getPixel(x, y), back = behind.getPixel(x, y);
        if (drawn == back) continue;
        ratios.add(Look.contrast(drawn | 0xff000000, back | 0xff000000));
      }
    }
    if (ratios.isEmpty()) return null;
    double[] sorted = ratios.stream().mapToDouble(Double::doubleValue).toArray();
    Arrays.sort(sorted);
    double ratio = sorted[(int) Math.floor(sorted.length * 0.75)];
    if (ratio >= ICON) return null;
    return String.format(
        java.util.Locale.ROOT,
        "%s's symbol is at %.2f:1 against what is behind it, needs %.1f:1",
        describe(icon),
        ratio,
        ICON);
  }

  private static String contrastFault(
      TextView text, Bitmap behind, int[] rootOrigin, float density) {
    Layout layout = text.getLayout();
    if (layout == null) return null;
    int color = text.getCurrentTextColor();
    if (Color.alpha(color) < 0xff) return null; // Hint or disabled words; nothing to measure.
    int[] origin = new int[2];
    text.getLocationOnScreen(origin);
    int left = origin[0] - rootOrigin[0] + text.getTotalPaddingLeft() - text.getScrollX();
    int top = origin[1] - rootOrigin[1] + text.getTotalPaddingTop() - text.getScrollY();
    Rect area = visible(text, rootOrigin);
    if (area == null) return null;
    double needed = large(text, density) ? LARGE_TEXT : TEXT;
    List<Double> ratios = new ArrayList<>();
    for (int line = 0; line < layout.getLineCount(); line++) {
      int x0 = left + (int) layout.getLineLeft(line);
      int x1 = left + (int) Math.ceil(layout.getLineRight(line));
      int y0 = top + layout.getLineTop(line);
      int y1 = top + layout.getLineBottom(line);
      int yEnd = Math.min(behind.getHeight(), Math.min(area.bottom, y1));
      int xEnd = Math.min(behind.getWidth(), Math.min(area.right, x1));
      for (int y = Math.max(0, Math.max(area.top, y0)); y < yEnd; y += 2) {
        for (int x = Math.max(0, Math.max(area.left, x0)); x < xEnd; x += 2) {
          int pixel = behind.getPixel(x, y);
          if (Color.alpha(pixel) == 0) continue;
          ratios.add(Look.contrast(color | 0xff000000, pixel | 0xff000000));
        }
      }
    }
    if (ratios.isEmpty()) return null;
    double[] sorted = ratios.stream().mapToDouble(Double::doubleValue).toArray();
    Arrays.sort(sorted);
    double ratio = sorted[(int) Math.floor(sorted.length * TOLERATED_SHARE)];
    if (ratio >= needed) return null;
    return String.format(
        java.util.Locale.ROOT,
        "%s is at %.2f:1 against what is behind it, needs %.1f:1",
        describe(text),
        ratio,
        needed);
  }

  /** WCAG large text: 18 pt, or 14 pt bold, at the size drawn on screen. */
  private static boolean large(TextView text, float density) {
    float dp = text.getTextSize() / density;
    Typeface face = text.getTypeface();
    boolean bold = face != null && face.isBold() || text.getPaint().isFakeBoldText();
    return dp >= 24 || (bold && dp >= 18.66f);
  }

  private static String describe(View view) {
    String kind = view.getClass().getSimpleName();
    String name = accessibleName(view);
    return name.isEmpty() ? kind : kind + " « " + name + " »";
  }
}
