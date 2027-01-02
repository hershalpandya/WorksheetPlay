package be.hershalpandya.appforkids;

import java.util.List;

/** The 12 clay avatars children can pick for their profile. */
final class Avatars {
  /** Fallback accent colours when an avatar ID is missing or unknown. */
  static final int DEFAULT_ACCENT = 0xff8a7680;

  static final int DEFAULT_TINT = 0xfffff9f3;

  /**
   * An avatar option with a warm clay accent colour (edge/detail, ≥3:1 against {@code accentTint}
   * and {@link Look.Palette#surface()}) and soft tint background (≥4.5:1 for {@link
   * Look.Palette#ink()}).
   */
  static final class Avatar {
    private final String id;
    private final int labelRes;
    private final int accentColor;
    private final int accentTint;

    Avatar(String id, int labelRes, int accentColor, int accentTint) {
      this.id = id;
      this.labelRes = labelRes;
      this.accentColor = accentColor;
      this.accentTint = accentTint;
    }

    String id() {
      return id;
    }

    int labelRes() {
      return labelRes;
    }

    int accentColor() {
      return accentColor;
    }

    int accentTint() {
      return accentTint;
    }

    String path() {
      return "art/avatars/" + id + ".webp";
    }
  }

  static final List<Avatar> ALL =
      List.of(
          new Avatar("fox", R.string.avatar_fox, 0xffb84a1b, 0xffffefe6),
          new Avatar("owl", R.string.avatar_owl, 0xff6c4fa3, 0xfff3effa),
          new Avatar("cat", R.string.avatar_cat, 0xffa65214, 0xfffff2e4),
          new Avatar("panda", R.string.avatar_panda, 0xff556470, 0xfff0f4f5),
          new Avatar("frog", R.string.avatar_frog, 0xff2e7a52, 0xffe6f4ec),
          new Avatar("bunny", R.string.avatar_bunny, 0xffa8436a, 0xfffceef4),
          new Avatar("penguin", R.string.avatar_penguin, 0xff2e6288, 0xffebf3f9),
          new Avatar("lion", R.string.avatar_lion, 0xff996300, 0xfffff4dc),
          new Avatar("dino", R.string.avatar_dino, 0xff26736c, 0xffe5f4f2),
          new Avatar("unicorn", R.string.avatar_unicorn, 0xff8b4a94, 0xfff7eef9),
          new Avatar("rocket", R.string.avatar_rocket, 0xffb33f3f, 0xfffceeed),
          new Avatar("starfish", R.string.avatar_starfish, 0xffa64d36, 0xfffdf0ea));

  static Avatar byId(String id) {
    if (id == null || id.isEmpty()) return null;
    for (Avatar avatar : ALL) {
      if (avatar.id.equals(id)) return avatar;
    }
    return null;
  }

  static String path(String id) {
    Avatar avatar = byId(id);
    return avatar == null ? null : avatar.path();
  }

  static int accentColor(String id) {
    Avatar avatar = byId(id);
    return avatar == null ? DEFAULT_ACCENT : avatar.accentColor();
  }

  static int accentTint(String id) {
    Avatar avatar = byId(id);
    return avatar == null ? DEFAULT_TINT : avatar.accentTint();
  }

  private Avatars() {}
}
