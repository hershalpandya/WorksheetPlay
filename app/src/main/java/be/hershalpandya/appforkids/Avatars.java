package be.hershalpandya.appforkids;

import java.util.List;

/** The 12 clay avatars children can pick for their profile. */
final class Avatars {
  record Avatar(String id, int labelRes) {
    String path() {
      return "art/avatars/" + id + ".webp";
    }
  }

  static final List<Avatar> ALL =
      List.of(
          new Avatar("fox", R.string.avatar_fox),
          new Avatar("owl", R.string.avatar_owl),
          new Avatar("cat", R.string.avatar_cat),
          new Avatar("panda", R.string.avatar_panda),
          new Avatar("frog", R.string.avatar_frog),
          new Avatar("bunny", R.string.avatar_bunny),
          new Avatar("penguin", R.string.avatar_penguin),
          new Avatar("lion", R.string.avatar_lion),
          new Avatar("dino", R.string.avatar_dino),
          new Avatar("unicorn", R.string.avatar_unicorn),
          new Avatar("rocket", R.string.avatar_rocket),
          new Avatar("starfish", R.string.avatar_starfish));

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

  private Avatars() {}
}
