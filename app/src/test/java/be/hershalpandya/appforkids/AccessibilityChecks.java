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
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;

/**
 * Explains, in words, the accessibility faults of one window (#210): a control a screen reader
 * cannot name, a touch target under 48 dp, words that do not stand out from what is drawn behind
 * them by WCAG AA (4.5:1, or 3:1 for large text), and an enabled 🔊 under 3:1.
 */
final class AccessibilityChecks {
  static final int MIN_TARGET_DP = 48;
  static final double TEXT_RATIO = 4.5;
  static final double LARGE_TEXT_RATIO = 3.0;
  static final double ICON_RATIO = 3.0;

  /**
   * Share of the pixels behind a line of words, sampled with the words hidden, allowed below the
   * ratio: card edges and shading inside the line's box. The words' own strokes are never sampled.
   */
  private static final double TOLERATED_BACKGROUND_SHARE = 0.1;

  /** Share of a 🔊's drawn pixels allowed below 3:1: its strokes' anti-aliased edges. */
  private static final double TOLERATED_ICON_EDGE_SHARE = 0.75;

  private final View root;
  private final float density;
  private final int[] rootOrigin = new int[2];
  private final List<String> problems = new ArrayList<>();
  private final List<TextView> texts = new ArrayList<>();
  private final List<ImageButton> icons = new ArrayList<>();

  /** The text of each view that labels another ({@code labelFor}), by the labelled view's ID. */
  private final Map<Integer, String> labels = new HashMap<>();

  private AccessibilityChecks(View root) {
    this.root = root;
    density = root.getResources().getDisplayMetrics().density;
    root.getLocationOnScreen(rootOrigin);
  }

  /** Returns one line per fault in the window that {@code root} belongs to. */
  static List<String> problems(View root) {
    AccessibilityChecks checks = new AccessibilityChecks(root);
    checks.findLabels(root);
    checks.collect(root);
    checks.checkContrast();
    return checks.problems;
  }

  private void findLabels(View view) {
    if (view instanceof TextView && view.getLabelFor() != View.NO_ID) {
      labels.put(view.getLabelFor(), ((TextView) view).getText().toString().trim());
    }
    if (view instanceof ViewGroup) {
      ViewGroup group = (ViewGroup) view;
      for (int i = 0; i < group.getChildCount(); i++) findLabels(group.getChildAt(i));
    }
  }

  private void collect(View view) {
    if (!view.isShown() || view.getWidth() == 0 || view.getHeight() == 0) return;
    if (view.isClickable() && view.isEnabled()) {
      if (accessibleName(view).isEmpty()) {
        problems.add(describe(view) + " has no name a screen reader can announce");
      }
      int widthDp = Math.round(view.getWidth() / density);
      int heightDp = Math.round(view.getHeight() / density);
      if (widthDp < MIN_TARGET_DP || heightDp < MIN_TARGET_DP) {
        problems.add(
            String.format(
                Locale.ROOT,
                "%s is a %d×%d dp touch target, under %d dp",
                describe(view),
                widthDp,
                heightDp,
                MIN_TARGET_DP));
      }
    }
    // WCAG exempts logotypes: the app's name beside the snail.
    if (view instanceof TextView
        && ((TextView) view).getText().length() > 0
        && !MainActivity.LOGOTYPE.equals(view.getTag())) {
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
      for (int i = 0; i < group.getChildCount(); i++) collect(group.getChildAt(i));
    }
  }

  /**
   * What TalkBack reads for a control: its description, else its text, else the text that labels
   * it, else a field's hint.
   */
  private String accessibleName(View view) {
    CharSequence described = view.getContentDescription();
    if (described != null && described.toString().trim().length() > 0) {
      return described.toString().trim();
    }
    if (view instanceof TextView) {
      String text = ((TextView) view).getText().toString().trim();
      if (!text.isEmpty()) return text;
    }
    String label = view.getId() == View.NO_ID ? null : labels.get(view.getId());
    if (label != null && !label.isEmpty()) return label;
    if (view instanceof TextView && ((TextView) view).getHint() != null) {
      return ((TextView) view).getHint().toString().trim();
    }
    return "";
  }

  /**
   * Draws the window once as shown and once with every word and enabled 🔊 hidden, then measures
   * each line of words, and each 🔊, against the pixels that were behind it, so pictures, gradients
   * and card colours all count. Every colour and alpha is restored before the screenshot.
   */
  private void checkContrast() {
    if (root.getWidth() == 0 || root.getHeight() == 0) return;
    if (texts.isEmpty() && icons.isEmpty()) return;
    Bitmap shown = draw();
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
      behind = draw();
    } finally {
      for (int i = 0; i < texts.size(); i++) texts.get(i).setTextColor(colors.get(i));
      for (int i = 0; i < icons.size(); i++) icons.get(i).setImageAlpha(alphas[i]);
    }
    for (TextView text : texts) textContrast(text, behind);
    for (ImageButton icon : icons) iconContrast(icon, shown, behind);
    shown.recycle();
    behind.recycle();
  }

  private Bitmap draw() {
    Bitmap bitmap = Bitmap.createBitmap(root.getWidth(), root.getHeight(), Bitmap.Config.ARGB_8888);
    root.draw(new Canvas(bitmap));
    return bitmap;
  }

  /** The part of {@code view} the user can see, clipped to the window's bitmap. */
  private Rect visible(View view, Bitmap bitmap) {
    Rect visible = new Rect();
    if (!view.getGlobalVisibleRect(visible)) return null;
    int[] windowOrigin = new int[2];
    view.getRootView().getLocationOnScreen(windowOrigin);
    visible.offset(windowOrigin[0] - rootOrigin[0], windowOrigin[1] - rootOrigin[1]);
    return visible.intersect(0, 0, bitmap.getWidth(), bitmap.getHeight()) ? visible : null;
  }

  private void iconContrast(ImageButton icon, Bitmap shown, Bitmap behind) {
    Rect area = visible(icon, shown);
    if (area == null) return;
    List<Double> ratios = new ArrayList<>();
    for (int y = area.top; y < area.bottom; y++) {
      for (int x = area.left; x < area.right; x++) {
        int drawn = shown.getPixel(x, y), back = behind.getPixel(x, y);
        if (drawn != back) ratios.add(contrast(drawn, back));
      }
    }
    report(icon, "'s symbol", ratios, TOLERATED_ICON_EDGE_SHARE, ICON_RATIO);
  }

  /** Words in a colour with any transparency (hints, disabled words) are not measured. */
  private void textContrast(TextView text, Bitmap behind) {
    Layout layout = text.getLayout();
    int color = text.getCurrentTextColor();
    Rect area = visible(text, behind);
    if (layout == null || Color.alpha(color) < 0xff || area == null) return;
    int[] origin = new int[2];
    text.getLocationOnScreen(origin);
    int left = origin[0] - rootOrigin[0] + text.getTotalPaddingLeft() - text.getScrollX();
    int top = origin[1] - rootOrigin[1] + text.getTotalPaddingTop() - text.getScrollY();
    List<Double> ratios = new ArrayList<>();
    for (int line = 0; line < layout.getLineCount(); line++) {
      Rect box =
          new Rect(
              left + (int) layout.getLineLeft(line),
              top + layout.getLineTop(line),
              left + (int) Math.ceil(layout.getLineRight(line)),
              top + layout.getLineBottom(line));
      if (!box.intersect(area)) continue;
      for (int y = box.top; y < box.bottom; y += 2) {
        for (int x = box.left; x < box.right; x += 2) {
          int pixel = behind.getPixel(x, y);
          if (Color.alpha(pixel) != 0) ratios.add(contrast(color, pixel));
        }
      }
    }
    double needed = large(text) ? LARGE_TEXT_RATIO : TEXT_RATIO;
    report(text, "", ratios, TOLERATED_BACKGROUND_SHARE, needed);
  }

  private void report(View view, String part, List<Double> ratios, double share, double needed) {
    if (ratios.isEmpty()) return;
    double ratio = percentile(ratios, share);
    if (ratio < needed) {
      problems.add(
          String.format(
              Locale.ROOT,
              "%s%s is at %.2f:1 against what is behind it, needs %.1f:1",
              describe(view),
              part,
              ratio,
              needed));
    }
  }

  private static double percentile(List<Double> values, double share) {
    double[] sorted = new double[values.size()];
    for (int i = 0; i < sorted.length; i++) sorted[i] = values.get(i);
    Arrays.sort(sorted);
    return sorted[(int) Math.floor(sorted.length * share)];
  }

  private static double contrast(int first, int second) {
    return Look.contrast(first | 0xff000000, second | 0xff000000);
  }

  /** WCAG large text: 18 pt, or 14 pt bold, at the size drawn on screen. */
  private boolean large(TextView text) {
    float dp = text.getTextSize() / density;
    Typeface face = text.getTypeface();
    boolean bold = face != null && face.isBold() || text.getPaint().isFakeBoldText();
    return dp >= 24 || (bold && dp >= 18.66f);
  }

  private String describe(View view) {
    String kind = view.getClass().getSimpleName();
    String name = accessibleName(view);
    return name.isEmpty() ? kind : kind + " « " + name + " »";
  }
}
