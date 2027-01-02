package be.hershalpandya.appforkids;

/**
 * The app's one look, Pâte à modeler (ADR 0009): its colours, corner shape and the clay pictures in
 * {@code assets/art/argile}. It keeps the design rules ({@code docs/proposed-visual-direction.md}):
 * text at 4.5:1 or more, large button text and control edges at 3:1 or more, checked by {@code
 * LookTest}. The pictures are drawn with {@code scripts/game_art.py}.
 */
final class Look {
  /** A retry hint's card: warm yellow, never red (red reads as « bad » to children). */
  static final int ATTENTION = 0xfffff4d6;

  static final int ATTENTION_EDGE = 0xffa35a00;

  /** The look's colours. */
  static final Palette COLORS =
      new Palette(
          0xffffe9d9,
          0xfffff9f3,
          // Information inside a panel: a soft tint rather than an outline, so it never looks
          // tappable.
          0xfffcefdc,
          0xff46323f,
          0xff46323f,
          // Mint like the snail, not red-orange (parent, 29 November).
          0xff2f7f74,
          0xffffffff,
          0xff1d5750,
          0xff8a7680,
          0xfffff3df,
          0xff2e8a56,
          0xff1e6640,
          0xffe3f5ea,
          0xff185234,
          0xffa8436a,
          0xffc2410c,
          0xff6a57a8,
          0xffb8432a);

  /** Corner radius of buttons and tiles, in dp; cards and panels add a little. */
  static final int RADIUS = 30;

  /** How far a button stands up from the page, in dp: the darker edge under its face. */
  static final int DEPTH = 5;

  private Look() {}

  static String backdrop() {
    return "art/argile/backdrop.webp";
  }

  static String backdropStudio() {
    return "art/argile/backdrop-studio.webp";
  }

  static String backdropCarnet() {
    return "art/argile/backdrop-carnet.webp";
  }

  static String emblemFinishFlower() {
    return "art/argile/emblem-finish-flower.webp";
  }

  static String emblemWreath() {
    return "art/argile/emblem-wreath.webp";
  }

  static String emblemRibbon() {
    return "art/argile/emblem-ribbon.webp";
  }

  /** First grade index (0-based in {@link AppProfile#GRADES}) treated as upper primary (P4+). */
  static final int UPPER_PRIMARY_START_INDEX = 3;

  /**
   * Whether {@code year} belongs to upper primary (P4–P6 / Leerjaar 4–6, index {@code >=} {@link
   * #UPPER_PRIMARY_START_INDEX} in {@link AppProfile#GRADES}). Returns false for earlier years or
   * unknown values.
   */
  static boolean isUpperPrimary(String year) {
    return GameDefinition.gradeIndex(year) >= UPPER_PRIMARY_START_INDEX;
  }

  private static final String[] BASKETS = {
    "art/argile/basket-wicker.webp",
    "art/argile/basket-terracotta.webp",
    "art/argile/basket-mint.webp"
  };

  static String mascot(boolean cheering) {
    return "art/argile" + (cheering ? "/mascot-cheer.webp" : "/mascot.webp");
  }

  static String mascotCurious() {
    return "art/argile/mascot-curious.webp";
  }

  static String mascotProud() {
    return "art/argile/mascot-proud.webp";
  }

  /** A 3D clay sorting basket picture, cycling across wicker, terracotta and mint. */
  static String basket(int index) {
    return BASKETS[Math.floorMod(index, BASKETS.length)];
  }

  /** A clay subject medallion picture for the catalogue's subject filter pills. */
  static String subjectMedallion(String subject) {
    if (subject == null || subject.isEmpty()) return "art/argile/medallion-all.webp";
    switch (Symbols.kind(subject)) {
      case "mathematics":
        return "art/argile/medallion-mathematics.webp";
      case "language":
        return "art/argile/medallion-language.webp";
      default:
        return "art/argile/medallion-discovery.webp";
    }
  }

  static String star() {
    return "art/argile/star.webp";
  }

  /** A game's card picture. */
  static String gamePicture(String gameId) {
    return "art/games/" + gameId + ".webp";
  }

  /**
   * The look's colours. {@code onPage} is for words drawn straight on the backdrop; everything else
   * sits on {@code surface} or {@code task}.
   */
  static final class Palette {
    private final int page;
    private final int surface;
    private final int task;
    private final int ink;
    private final int onPage;
    private final int primary;
    private final int onPrimary;
    private final int primaryDepth;
    private final int edge;
    private final int waiting;
    private final int good;
    private final int goodDepth;
    private final int goodSoft;
    private final int goodInk;
    private final int selection;
    private final int mathematics;
    private final int language;
    private final int brand;

    Palette(
        int page,
        int surface,
        int task,
        int ink,
        int onPage,
        int primary,
        int onPrimary,
        int primaryDepth,
        int edge,
        int waiting,
        int good,
        int goodDepth,
        int goodSoft,
        int goodInk,
        int selection,
        int mathematics,
        int language,
        int brand) {
      this.page = page;
      this.surface = surface;
      this.task = task;
      this.ink = ink;
      this.onPage = onPage;
      this.primary = primary;
      this.onPrimary = onPrimary;
      this.primaryDepth = primaryDepth;
      this.edge = edge;
      this.waiting = waiting;
      this.good = good;
      this.goodDepth = goodDepth;
      this.goodSoft = goodSoft;
      this.goodInk = goodInk;
      this.selection = selection;
      this.mathematics = mathematics;
      this.language = language;
      this.brand = brand;
    }

    int page() {
      return page;
    }

    int surface() {
      return surface;
    }

    int task() {
      return task;
    }

    int ink() {
      return ink;
    }

    int onPage() {
      return onPage;
    }

    int primary() {
      return primary;
    }

    int onPrimary() {
      return onPrimary;
    }

    int primaryDepth() {
      return primaryDepth;
    }

    int edge() {
      return edge;
    }

    int waiting() {
      return waiting;
    }

    int good() {
      return good;
    }

    int goodDepth() {
      return goodDepth;
    }

    int goodSoft() {
      return goodSoft;
    }

    int goodInk() {
      return goodInk;
    }

    int selection() {
      return selection;
    }

    int mathematics() {
      return mathematics;
    }

    int language() {
      return language;
    }

    int brand() {
      return brand;
    }

    /** A subject's colour, behind white words and its game pictures. */
    int subject(String subject) {
      switch (Symbols.kind(subject)) {
        case "mathematics":
          return mathematics;
        case "language":
          return language;
        default:
          return selection;
      }
    }
  }

  /** WCAG contrast ratio between two opaque colours. */
  static double contrast(int first, int second) {
    double a = luminance(first);
    double b = luminance(second);
    return (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05);
  }

  private static double luminance(int color) {
    return 0.2126 * channel(color >> 16) + 0.7152 * channel(color >> 8) + 0.0722 * channel(color);
  }

  private static double channel(int value) {
    double c = (value & 0xff) / 255.0;
    return c <= 0.03928 ? c / 12.92 : Math.pow((c + 0.055) / 1.055, 2.4);
  }
}
