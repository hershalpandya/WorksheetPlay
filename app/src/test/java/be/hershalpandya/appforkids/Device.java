package be.hershalpandya.appforkids;

/** A screen size and text size that every layout screenshot is recorded at. */
enum Device {
  // The family Galaxy Tab A7 in landscape: 2000×1200 px at 240 dpi. Qualifiers take whole dp, so
  // Robolectric renders 1999×1200 px.
  TABLET_100("tablet-100", "fr-w1333dp-h800dp-land-hdpi", 1.0f),
  TABLET_130("tablet-130", "fr-w1333dp-h800dp-land-hdpi", 1.3f),
  TABLET_200("tablet-200", "fr-w1333dp-h800dp-land-hdpi", 2.0f),
  // The largest display size and text together (#210): 320 dpi instead of 240 shrinks the tablet to
  // 1000×600 dp, a larger zoom than Android's « Largest » display size (about 1.3 times) gives.
  TABLET_LARGEST("tablet-largest", "fr-w1000dp-h600dp-land-xhdpi", 2.0f),
  // The Samsung tablet's measured maximum Screen zoom (#238): 360 dpi and 200% font. Games may
  // scroll here, but the selected card or word and the destinations stay in view.
  TABLET_MAX_ZOOM("tablet-max-zoom", "fr-w889dp-h533dp-land-360dpi", 2.0f),
  // A common phone in portrait, because the app installs on any API 23+ device.
  PHONE_100("phone-100", "fr-w360dp-h800dp-port-xxhdpi", 1.0f);

  /** Measured on the family tablet: a 24 dp status bar and a 48 dp three-button navigation bar. */
  static final int STATUS_BAR_DP = 24;

  static final int NAVIGATION_BAR_DP = 48;

  final String folder;
  final String qualifiers;
  final float fontScale;

  Device(String folder, String qualifiers, float fontScale) {
    this.folder = folder;
    this.qualifiers = qualifiers;
    this.fontScale = fontScale;
  }

  boolean landscape() {
    return qualifiers.contains("-land-");
  }

  @Override
  public String toString() {
    return folder;
  }
}
