package be.hershalpandya.appforkids;

import android.content.Context;
import android.content.res.Configuration;

/**
 * How much room a screen has, for its size and its text size. Every layout choice asks here, so
 * each limit is written once. The limits come from the family tablet at its normal and largest
 * display sizes, and from phones ({@code docs/proposed-visual-direction.md}).
 */
final class ScreenSize {
  /** A page of words stays this narrow; the game list and games use the tablet's width. */
  private static final int READING_WIDTH = 720;

  private static final int FULL_WIDTH = 1200;

  private final int widthDp;
  private final int heightDp;
  private final float fontScale;
  private final boolean landscape;

  ScreenSize(int widthDp, int heightDp, float fontScale, boolean landscape) {
    this.widthDp = widthDp;
    this.heightDp = heightDp;
    this.fontScale = fontScale;
    this.landscape = landscape;
  }

  int widthDp() {
    return widthDp;
  }

  int heightDp() {
    return heightDp;
  }

  float fontScale() {
    return fontScale;
  }

  boolean landscape() {
    return landscape;
  }

  static ScreenSize of(Context context) {
    Configuration screen = context.getResources().getConfiguration();
    return new ScreenSize(
        screen.screenWidthDp,
        screen.screenHeightDp,
        screen.fontScale,
        screen.orientation == Configuration.ORIENTATION_LANDSCAPE);
  }

  /**
   * A landscape tablet is wide but short, so game screens there use the width: the task and the
   * answers stand side by side instead of under each other.
   */
  boolean wide() {
    return widthDp >= 840;
  }

  /**
   * Wide enough for the game list's header on one row and two cards beside each other, and for two
   * ways out under a question; on a smaller tablet their words would break.
   */
  boolean extraWide() {
    return widthDp >= 1100;
  }

  /** Too low to spare any height, such as a phone on its side or a zoomed tablet. */
  boolean low() {
    return heightDp < 700;
  }

  /**
   * A wide, tall screen at normal text, so there is height to spare for bigger things to tap. A
   * phone, a zoomed tablet or enlarged text needs every dp to keep the answers on the first screen.
   */
  boolean roomy() {
    return wide() && !low() && !largeText();
  }

  /** From this text size, words need more room, so pictures shrink and rows stack. */
  boolean largeText() {
    return fontScale >= 1.3f;
  }

  /** A zoomed tablet with doubled text, where a button's words must shrink to stay whole. */
  boolean cramped() {
    return widthDp <= 1000 && fontScale >= 1.5f;
  }

  /** The words of a matching board scroll in their own area. */
  boolean matchingWordsScroll() {
    return widthDp < 1000;
  }

  /** Only a row or so of a sorting board's cards shows at once. */
  boolean sortingCardsScroll() {
    return widthDp <= 1000;
  }

  /** A matching word's 🔊 goes under it, to leave the word its column's width. */
  boolean speakerUnderWord() {
    return widthDp < 900;
  }

  /** Whether {@code names} children's names fit beside each other as tabs. */
  boolean fitsTabs(int names) {
    return names <= 3 && !largeText() && (names == 2 || widthDp >= 480);
  }

  /** How wide a page of words may grow, in dp. */
  int readingWidth() {
    return Math.min(widthDp, READING_WIDTH);
  }

  /** How wide the game list or a game may grow, in dp. */
  int fullWidth() {
    return Math.min(widthDp, wide() ? FULL_WIDTH : READING_WIDTH);
  }
}
