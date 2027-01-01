package be.hershalpandya.appforkids;

import android.content.Context;
import android.graphics.Typeface;
import android.view.Gravity;
import android.widget.Button;
import android.widget.ImageButton;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.TextView;

/** The top of one page: the app's name row and, on the game list, who is playing. */
final class PageHeader {
  /**
   * Tags the app's name beside the snail: a logotype, which WCAG exempts from contrast (#210). The
   * accessibility checks skip it.
   */
  static final String LOGOTYPE = "logotype";

  /**
   * The screen width, in dp, that the one-row header needs besides the name's longest word: {@link
   * #ONE_ROW_TAKEN_DP} and some to spare.
   */
  private static final int ONE_ROW_SPARE_DP = 840;

  /** Room for the page's sides, the app's name row, the plate and the button beside the name. */
  private static final int ONE_ROW_TAKEN_DP = 800;

  /** Room for the page's sides, the plate and the button beside the name, on its own row. */
  private static final int SECOND_ROW_TAKEN_DP = 560;

  /** Room for the page's sides and the plate's, where the name has a row to itself. */
  private static final int PHONE_TAKEN_DP = 64;

  private final Context context;
  private final Views views;
  private final Pictures pictures;
  private final ReadAloudSpeakers speakers;
  private final Runnable changeAvatar;
  private final Runnable changeChild;
  private final Look.Palette c = Look.COLORS;
  private final LinearLayout nameRow;
  private final TextView name;

  PageHeader(
      Context context,
      Views views,
      Pictures pictures,
      ReadAloudSpeakers speakers,
      String appName,
      Runnable changeAvatar,
      Runnable changeChild) {
    this.context = context;
    this.views = views;
    this.pictures = pictures;
    this.speakers = speakers;
    this.changeAvatar = changeAvatar;
    this.changeChild = changeChild;
    nameRow = new LinearLayout(context);
    name = views.text(appName, 26, c.brand());
  }

  /** Adds the app's name beside its guide: decoration only, outside every task. */
  void addNameRow(LinearLayout content) {
    nameRow.setOrientation(LinearLayout.HORIZONTAL);
    nameRow.setGravity(Gravity.CENTER_VERTICAL);
    content.addView(nameRow, new LinearLayout.LayoutParams(-1, -2));
    ImageView guide = views.picture(Look.mascot(false));
    if (guide != null)
      nameRow.addView(guide, new LinearLayout.LayoutParams(views.dp(64), views.dp(64)));
    name.setTypeface(Typeface.create("sans-serif-black", Typeface.NORMAL));
    name.setTag(LOGOTYPE);
    LinearLayout.LayoutParams identityParams = new LinearLayout.LayoutParams(0, -2, 1f);
    identityParams.setMarginStart(views.dp(guide != null ? 12 : 0));
    nameRow.addView(name, identityParams);
  }

  /**
   * Who is playing, beside the app's name: all on one row on a wide screen, so the games start
   * higher. A phone or enlarged text takes a second row rather than squeezing. Nothing is added
   * when no child is playing.
   */
  void addChild(LinearLayout content, LocalData.Child child) {
    if (child == null) return;
    boolean wide = views.size().wide();
    String playing = context.getString(R.string.playing_for, child.name);
    TextView who = views.text(playing, 22, c.ink());
    // A very long word in a name takes the second row too, where there is more room.
    int screenDp = views.size().fullWidth();
    // A smaller tablet has no room for the name between the app's name and the button.
    boolean oneRow =
        views.size().extraWide()
            && !views.size().largeText()
            && Views.longestWord(who) <= views.dp(screenDp - ONE_ROW_SPARE_DP);
    int takenDp = oneRow ? ONE_ROW_TAKEN_DP : wide ? SECOND_ROW_TAKEN_DP : PHONE_TAKEN_DP;
    Views.fitWords(who, views.dp(screenDp - takenDp));
    ImageButton avatar = new ImageButton(context);
    avatar.setContentDescription(context.getString(R.string.my_avatar));
    avatar.setScaleType(ImageView.ScaleType.FIT_CENTER);
    avatar.setBackground(views.raised(c.surface(), c.edge(), Look.RADIUS, Look.DEPTH, 2));
    avatar.setPadding(views.dp(6), views.dp(6), views.dp(6), views.dp(6 + Look.DEPTH));
    android.graphics.Bitmap bitmap = pictures.get(Avatars.path(child.avatar));
    if (bitmap != null) avatar.setImageBitmap(bitmap);
    else avatar.setImageResource(R.drawable.symbol_child);
    avatar.setOnClickListener(v -> changeAvatar.run());
    LinearLayout.LayoutParams avatarParams =
        new LinearLayout.LayoutParams(views.dp(56), views.dp(56 + Look.DEPTH));
    if (wide) name.setLayoutParams(withStartMargin(-2, 0, 12));

    Button change =
        views.withSymbol(
            views.makeButton(context.getString(R.string.change_child), 20, false, changeChild),
            R.drawable.symbol_change_child);
    if (!wide) {
      styleChildBadge(who, child.avatar);
      LinearLayout whoRow = new LinearLayout(context);
      whoRow.setOrientation(LinearLayout.HORIZONTAL);
      whoRow.setGravity(Gravity.CENTER_VERTICAL);
      whoRow.addView(avatar, avatarParams);
      whoRow.addView(who, withStartMargin(0, 1, 12));
      views.add(content, whoRow, 6);
      views.add(content, change, 12);
    } else {
      LinearLayout row = nameRow;
      if (oneRow) {
        avatarParams.setMarginStart(views.dp(32));
        nameRow.addView(avatar, avatarParams);
      } else {
        row = new LinearLayout(context);
        row.setOrientation(LinearLayout.HORIZONTAL);
        row.setGravity(Gravity.CENTER_VERTICAL);
        row.setBaselineAligned(false);
        row.addView(avatar, avatarParams);
        views.add(content, row, 6);
      }
      // The plate hugs the name; the room left over stays before the button.
      LinearLayout room = new LinearLayout(context);
      styleChildBadge(who, child.avatar);
      room.addView(who, new LinearLayout.LayoutParams(-2, -2));
      row.addView(room, withStartMargin(0, 1, 12));
      row.addView(change, withStartMargin(-2, 0, 12));
    }
    speakers.add(change, "change-child");
  }

  /** Subtly tints the child's header badge with the avatar's warm accent tint and 2dp outline. */
  private void styleChildBadge(TextView badge, String avatarId) {
    badge.setTextColor(c.ink());
    badge.setBackground(
        views.outlined(Avatars.accentTint(avatarId), Avatars.accentColor(avatarId), 14, 2));
    badge.setPadding(views.dp(12), views.dp(4), views.dp(12), views.dp(4));
  }

  private LinearLayout.LayoutParams withStartMargin(int width, float weight, int marginDp) {
    LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(width, -2, weight);
    params.setMarginStart(views.dp(marginDp));
    return params;
  }
}
