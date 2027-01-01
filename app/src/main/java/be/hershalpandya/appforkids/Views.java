package be.hershalpandya.appforkids;

import android.app.Activity;
import android.content.res.ColorStateList;
import android.graphics.Color;
import android.graphics.Typeface;
import android.graphics.drawable.BitmapDrawable;
import android.graphics.drawable.Drawable;
import android.graphics.drawable.GradientDrawable;
import android.graphics.drawable.LayerDrawable;
import android.graphics.drawable.RippleDrawable;
import android.graphics.drawable.StateListDrawable;
import android.os.Build;
import android.util.TypedValue;
import android.view.Gravity;
import android.view.View;
import android.widget.Button;
import android.widget.ImageButton;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;
import androidx.core.content.res.ResourcesCompat;

/** The shared view toolkit: text, buttons, cards, panes and read-aloud marks in the app's look. */
final class Views {
  /** Names shrink to fit, but never below this; a longer one breaks instead. */
  static final float SMALLEST_NAME_SP = 14;

  private final Activity activity;
  private final Look.Palette c;
  private final Pictures pictures;

  /** The current page's own column: words added straight to it sit on the backdrop. */
  private LinearLayout pageRoot;

  Views(Activity activity, Look.Palette c, Pictures pictures) {
    this.activity = activity;
    this.c = c;
    this.pictures = pictures;
  }

  void pageRoot(LinearLayout pageRoot) {
    this.pageRoot = pageRoot;
  }

  /** An approved clay picture, centred and whole; nothing, and null, if the APK lacks it. */
  ImageView picture(LinearLayout parent, GameDefinition.GamePicture picture, int heightDp) {
    android.graphics.Bitmap bitmap = pictures.get(picture.path());
    if (bitmap == null) return null;
    ImageView view = new ImageView(activity);
    view.setImageBitmap(bitmap);
    view.setScaleType(ImageView.ScaleType.FIT_CENTER);
    view.setContentDescription(picture.description());
    parent.addView(
        view, new LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, dp(heightDp)));
    return view;
  }

  /** Keep long boards scrollable without pushing their destination or selection away. */
  void boundedScroll(LinearLayout parent, View child, int maxHeightDp) {
    // In portrait the panes stack and the page itself scrolls.
    if (!size().landscape()) {
      add(parent, child, 6);
      return;
    }
    ScrollView area = new ScrollView(activity);
    area.setFillViewport(false);
    area.setNestedScrollingEnabled(true);
    area.addView(child, new ScrollView.LayoutParams(-1, -2));
    add(parent, area, 6);
    area.getLayoutParams().height = dp(maxHeightDp);
  }

  static boolean splitsWord(TextView view) {
    android.text.Layout layout = view.getLayout();
    if (layout == null) return false;
    CharSequence text = layout.getText();
    for (int line = 0; line < layout.getLineCount() - 1; line++) {
      int end = layout.getLineEnd(line);
      if (Character.isLetter(text.charAt(end - 1)) && Character.isLetter(text.charAt(end))) {
        return true;
      }
    }
    return false;
  }

  /** The room this screen has. Read each time: the text size may change under a running app. */
  ScreenSize size() {
    return ScreenSize.of(activity);
  }

  /** Makes a button at least {@code heightDp} tall, where there is room to spare. */
  void grow(Button button, int heightDp) {
    if (size().roomy()) button.setMinHeight(dp(heightDp));
  }

  /**
   * Lets a view already in a panel take the height left over, where there is room to spare. A card
   * then centres what it holds.
   */
  void takeSpareHeight(View child) {
    if (!size().roomy()) return;
    ((LinearLayout.LayoutParams) child.getLayoutParams()).weight = 1;
    if (child instanceof LinearLayout box) box.setGravity(Gravity.CENTER_VERTICAL);
  }

  /** Where a game screen puts its views: side by side on a wide screen, else one column. */
  static final class Panes {
    final LinearLayout start;
    final LinearLayout end;

    Panes(LinearLayout start, LinearLayout end) {
      this.start = start;
      this.end = end;
    }
  }

  /**
   * Two columns side by side on a wide screen. Elsewhere both are {@code content}, so views added
   * in reading order stay in that order in one column.
   */
  Panes panes(LinearLayout content, float startWeight, float endWeight) {
    if (!size().wide()) return new Panes(content, content);
    LinearLayout row = new LinearLayout(activity);
    row.setOrientation(LinearLayout.HORIZONTAL);
    row.setBaselineAligned(false);
    add(content, row, 0);
    // A game page is as tall as the screen, so its panels are too; longer ones scroll.
    ((LinearLayout.LayoutParams) row.getLayoutParams()).weight = 1;
    return new Panes(pane(row, startWeight, 28), pane(row, endWeight, 0));
  }

  /** A panel on the backdrop, so its words read on the look's surface rather than the scenery. */
  LinearLayout pane(LinearLayout row, float weight, int endMargin) {
    LinearLayout pane = new LinearLayout(activity);
    pane.setOrientation(LinearLayout.VERTICAL);
    pane.setBackground(outlined(c.surface(), c.edge(), Look.RADIUS + 8, 2));
    pane.setPadding(dp(22), dp(14), dp(22), dp(26));
    LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(0, -1, weight);
    params.setMarginEnd(dp(endMargin));
    row.addView(pane, params);
    return pane;
  }

  /** The ring over the step being read: thicker than the focus ring and in another colour. */
  Drawable readAloudRing() {
    GradientDrawable ring = new GradientDrawable();
    ring.setColor(Color.TRANSPARENT);
    ring.setCornerRadius(dp(18));
    ring.setStroke(dp(6), activity.getColor(R.color.star_ink));
    return ring;
  }

  /**
   * The mark over plain text being read: a light highlighter tint the words stay readable under,
   * and a solid underline in the ring's colour so the mark stands out from the page.
   */
  Drawable readAloudBand() {
    GradientDrawable tint = new GradientDrawable();
    tint.setColor(activity.getColor(R.color.read_aloud_band));
    tint.setCornerRadius(dp(8));
    GradientDrawable underline = new GradientDrawable();
    underline.setColor(activity.getColor(R.color.star_ink));
    underline.setCornerRadius(dp(2));
    LayerDrawable band = new LayerDrawable(new Drawable[] {tint, underline});
    band.setLayerGravity(1, Gravity.BOTTOM | Gravity.FILL_HORIZONTAL);
    band.setLayerHeight(1, dp(4));
    return band;
  }

  /**
   * Puts a 🔊 after {@code text} on its row, outside it, so tapping 🔊 never presses a button
   * (#75). The row takes the text's place and margins.
   */
  View placeSpeaker(TextView text, Runnable play) {
    return placeSpeaker(text, play, false);
  }

  View placeSpeaker(TextView text, Runnable play, boolean stack) {
    LinearLayout parent = (LinearLayout) text.getParent();
    int index = parent.indexOfChild(text);
    LinearLayout.LayoutParams params = (LinearLayout.LayoutParams) text.getLayoutParams();
    // A full-width or weighted button keeps the rest of the row. Plain text keeps its own width,
    // so the 🔊 sits just after the words, and a longer text wraps before the 🔊.
    boolean fullWidth =
        text instanceof Button
            && (params.width == LinearLayout.LayoutParams.MATCH_PARENT
                || (params.width == 0 && params.weight > 0));
    parent.removeViewAt(index);
    LinearLayout row = new LinearLayout(activity);
    row.setOrientation(stack ? LinearLayout.VERTICAL : LinearLayout.HORIZONTAL);
    row.setGravity(stack ? Gravity.CENTER_HORIZONTAL : Gravity.CENTER_VERTICAL);
    row.setBaselineAligned(false);
    if (stack) {
      // Keep the full column for the word and its symbol on narrow matching boards.
      row.addView(text, new LinearLayout.LayoutParams(-1, -2));
    } else {
      row.addView(text, new LinearLayout.LayoutParams(fullWidth ? 0 : -2, -2, 1));
    }
    ImageButton speaker = new ImageButton(activity);
    speaker.setImageResource(R.drawable.symbol_listen);
    // Ink, not the lighter edge colour: the 🔊 needs 3:1 on the clay backdrop too (#210).
    speaker.setImageTintList(ColorStateList.valueOf(c.ink()));
    speaker.setScaleType(ImageView.ScaleType.FIT_CENTER);
    boolean onBackdrop =
        pageRoot != null
            && (parent == pageRoot
                || (parent.getBackground() == null && parent.getParent() == pageRoot));
    Drawable plate = null;
    if (onBackdrop) {
      GradientDrawable disc = new GradientDrawable();
      disc.setShape(GradientDrawable.OVAL);
      disc.setColor(c.surface());
      plate = disc;
    }
    speaker.setBackground(new RippleDrawable(ColorStateList.valueOf(0x22000000), plate, plate));
    speaker.setPadding(dp(10), dp(10), dp(10), dp(10));
    speaker.setOnClickListener(view -> play.run());
    LinearLayout.LayoutParams speakerParams = new LinearLayout.LayoutParams(dp(48), dp(48));
    if (stack) speakerParams.topMargin = dp(4);
    else speakerParams.setMarginStart(dp(8));
    row.addView(speaker, speakerParams);
    LinearLayout.LayoutParams rowParams = new LinearLayout.LayoutParams(params);
    if (!fullWidth) rowParams.width = LinearLayout.LayoutParams.WRAP_CONTENT;
    parent.addView(row, index, rowParams);
    return speaker;
  }

  /**
   * Information, never a control: it lies flat, because only things to tap stand up. On the
   * backdrop it has an outline (R2); inside a panel its colour is enough.
   */
  LinearLayout card(LinearLayout parent, int color) {
    LinearLayout card = new LinearLayout(activity);
    card.setOrientation(LinearLayout.VERTICAL);
    card.setBackground(outlined(color, c.edge(), Look.RADIUS + 4, parent == pageRoot ? 2 : 0));
    card.setPadding(dp(18), dp(12), dp(18), dp(18));
    add(parent, card, 14);
    return card;
  }

  /** A plate behind words on a wide page, where the backdrop's scenery reaches them (#210). */
  void plate(View view) {
    view.setBackground(rounded(c.surface(), 12));
    view.setPadding(dp(12), dp(4), dp(12), dp(4));
  }

  /** A card laid out in a grid on the backdrop, so it keeps the outline a card there has (R2). */
  LinearLayout gridCard(LinearLayout row, int color) {
    LinearLayout card = card(row, color);
    card.setBackground(outlined(color, c.edge(), Look.RADIUS + 4, 2));
    return card;
  }

  /** The width of the longest word, in pixels; a hyphenated name counts as one. */
  static float longestWord(TextView view) {
    float longest = 0;
    for (String word : view.getText().toString().split("\\s+")) {
      longest = Math.max(longest, view.getPaint().measureText(word));
    }
    return longest;
  }

  /** Shrinks words wider than {@code room} pixels, so a long name seldom breaks inside one. */
  static void fitWords(TextView view, float room) {
    float word = longestWord(view);
    if (word <= room) return;
    // A little extra: small text does not narrow exactly in step with its size.
    float smallest =
        TypedValue.applyDimension(
            TypedValue.COMPLEX_UNIT_SP, SMALLEST_NAME_SP, view.getResources().getDisplayMetrics());
    view.setTextSize(
        TypedValue.COMPLEX_UNIT_PX, Math.max(smallest, view.getTextSize() * room / word * 0.95f));
  }

  /** A picture on a white disc, {@code size} dp square, for the top of a tile. */
  Drawable disc(String picturePath, int fallbackSymbol, int size) {
    GradientDrawable disc = new GradientDrawable();
    disc.setShape(GradientDrawable.OVAL);
    disc.setColor(Color.WHITE);
    android.graphics.Bitmap bitmap = picturePath == null ? null : pictures.get(picturePath);
    Drawable picture =
        bitmap == null
            ? activity.getDrawable(fallbackSymbol)
            : new BitmapDrawable(activity.getResources(), bitmap);
    LayerDrawable badge = new LayerDrawable(new Drawable[] {disc, picture});
    int inset = dp(size / 14);
    badge.setLayerInset(1, inset, inset, inset, inset);
    badge.setBounds(0, 0, dp(size), dp(size));
    return badge;
  }

  /** A decorative picture from {@code assets/art}, or null when it is not bundled. */
  ImageView picture(String path) {
    android.graphics.Bitmap bitmap = pictures.get(path);
    if (bitmap == null) return null;
    ImageView view = new ImageView(activity);
    view.setImageBitmap(bitmap);
    view.setScaleType(ImageView.ScaleType.FIT_CENTER);
    view.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO);
    return view;
  }

  /** A child's avatar at {@code path}, or the child symbol when there is none. Decorative. */
  ImageView avatarPicture(String path) {
    ImageView avatar = path == null ? null : picture(path);
    if (avatar != null) return avatar;
    avatar = new ImageView(activity);
    avatar.setImageResource(R.drawable.symbol_child);
    avatar.setScaleType(ImageView.ScaleType.FIT_CENTER);
    avatar.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO);
    return avatar;
  }

  /** A quiet label on a card: information, so it stays behind the title and the picture. */
  TextView tag(String label) {
    TextView tag = text(label, 18, c.ink());
    tag.setTypeface(Typeface.create("sans-serif-medium", Typeface.NORMAL));
    tag.setBackground(rounded(c.task(), 12));
    tag.setPadding(dp(12), dp(4), dp(12), dp(4));
    return tag;
  }

  /**
   * A shape that stands up from the page: a darker rim under the face, {@code depth} dp tall, and a
   * {@code stroke} dp outline in the rim's colour so the edge shows at 3:1 or more (R2).
   */
  Drawable raised(int face, int rim, int radius, int depth, int stroke) {
    GradientDrawable under = rounded(rim, radius);
    GradientDrawable top = rounded(face, radius);
    if (stroke > 0) top.setStroke(dp(stroke), rim);
    LayerDrawable shape = new LayerDrawable(new Drawable[] {under, top});
    shape.setLayerInset(1, 0, 0, 0, dp(depth));
    return shape;
  }

  /** A flat panel, with a {@code stroke} dp outline when it is above 0. */
  GradientDrawable outlined(int face, int edge, int radius, int stroke) {
    GradientDrawable shape = rounded(face, radius);
    if (stroke > 0) shape.setStroke(dp(stroke), edge);
    return shape;
  }

  /** Empty space that takes the height left over, so what follows sits at the panel's end. */
  void spacer(LinearLayout parent) {
    parent.addView(new View(activity), new LinearLayout.LayoutParams(0, 0, 1));
  }

  /** Pressed, or not tappable yet: the face lies flat on the page, its rim hidden. */
  Drawable flat(int face, int rim, int radius, int depth, int stroke) {
    GradientDrawable top = rounded(face, radius);
    if (stroke > 0) top.setStroke(dp(stroke), rim);
    LayerDrawable shape = new LayerDrawable(new Drawable[] {top});
    shape.setLayerInset(0, 0, dp(depth), 0, 0);
    return shape;
  }

  /**
   * A screen's, game's or panel's title, in the rounded display face. Words the child reads as part
   * of a task, such as a question, use {@link #heading} and keep the plain face.
   */
  TextView title(LinearLayout parent, String label, int size) {
    TextView title = heading(parent, label, size);
    title.setTypeface(displayFace());
    return title;
  }

  /** Baloo 2 Bold, or the system's bold if a device cannot load it. */
  Typeface displayFace() {
    try {
      Typeface face = ResourcesCompat.getFont(activity, R.font.baloo2_bold);
      if (face != null) return face;
    } catch (android.content.res.Resources.NotFoundException ignored) {
      // Shown in the system's bold.
    }
    return Typeface.DEFAULT_BOLD;
  }

  TextView heading(LinearLayout parent, String label, int size) {
    TextView heading = text(label, size, onColour(parent));
    heading.setTypeface(Typeface.create("sans-serif-black", Typeface.NORMAL));
    if (Build.VERSION.SDK_INT >= 28) {
      heading.setAccessibilityHeading(true);
    }
    add(parent, heading, 6);
    return heading;
  }

  TextView body(LinearLayout parent, String label) {
    TextView body = text(label, 22, onColour(parent));
    add(parent, body, 4);
    return body;
  }

  /** Words straight on the backdrop take the look's page colour; on a card or panel, its ink. */
  int onColour(LinearLayout parent) {
    return parent == pageRoot ? c.onPage() : c.ink();
  }

  TextView text(String label, int size, int color) {
    TextView view = new TextView(activity);
    view.setText(label);
    view.setTextSize(size);
    view.setTextColor(color);
    return view;
  }

  Button button(LinearLayout parent, String label, int size, boolean main, Runnable action) {
    Button button = makeButton(label, size, main, action);
    add(parent, button, 12);
    return button;
  }

  Button button(
      LinearLayout parent, String label, int size, boolean main, int symbol, Runnable action) {
    Button button = withSymbol(makeButton(label, size, main, action), symbol);
    add(parent, button, 12);
    return button;
  }

  /**
   * Puts an OpenMoji symbol at the start of a control, on a disc in the panels' colour: it stands
   * out on a main button and melts into a secondary one (R6). The symbol is decorative: the French
   * words stay, and they remain the accessible name.
   */
  Button withSymbol(Button button, int symbol) {
    setSymbol(button, symbol);
    return button;
  }

  void setSymbol(TextView text, int symbol) {
    if (symbol == 0) {
      if (text.getCompoundDrawablesRelative()[0] != null) {
        text.setCompoundDrawablesRelative(null, null, null, null);
        text.setCompoundDrawablePadding(0);
      }
      return;
    }
    GradientDrawable disc = new GradientDrawable();
    disc.setShape(GradientDrawable.OVAL);
    disc.setColor(c.surface());
    LayerDrawable badge = new LayerDrawable(new Drawable[] {disc, activity.getDrawable(symbol)});
    badge.setLayerInset(1, dp(2), dp(2), dp(2), dp(2));
    badge.setBounds(0, 0, dp(48), dp(48));
    text.setCompoundDrawablesRelative(badge, null, null, null);
    text.setCompoundDrawablePadding(dp(10));
  }

  /**
   * Puts a clay subject medallion on a soft disc at the start of {@code text}, {@code sizeDp}
   * square. If the bitmap is missing, falls back to {@code fallbackSymbol} (or nothing if 0).
   */
  void setMedallion(TextView text, String path, int fallbackSymbol, int sizeDp) {
    android.graphics.Bitmap bitmap = path == null ? null : pictures.get(path);
    if (bitmap == null) {
      setSymbol(text, fallbackSymbol);
      return;
    }
    GradientDrawable disc = new GradientDrawable();
    disc.setShape(GradientDrawable.OVAL);
    disc.setColor(c.surface());
    Drawable picture = new BitmapDrawable(activity.getResources(), bitmap);
    LayerDrawable badge = new LayerDrawable(new Drawable[] {disc, picture});
    int inset = dp(2);
    badge.setLayerInset(1, inset, inset, inset, inset);
    int size = dp(sizeDp);
    badge.setBounds(0, 0, size, size);
    text.setCompoundDrawablesRelative(badge, null, null, null);
    text.setCompoundDrawablePadding(dp(8));
  }

  Button makeButton(String label, int size, boolean main, Runnable action) {
    Button button = new Button(activity);
    button.setText(label);
    button.setTextSize(size);
    button.setAllCaps(false);
    button.setMinHeight(dp(64 + Look.DEPTH));
    button.setTypeface(Typeface.create("sans-serif-medium", Typeface.NORMAL));
    styleButton(button, main);
    button.setOnClickListener(view -> action.run());
    return button;
  }

  void styleButton(Button button, boolean main) {
    if (main) {
      paint(button, c.primary(), c.primaryDepth(), c.onPrimary(), 0);
    } else {
      paint(button, c.surface(), c.edge(), c.ink(), 2);
    }
  }

  /** A picture that opens something: raised like a button, and it sinks when pressed. */
  void paintPicture(View view, int face) {
    int rim = darker(face);
    StateListDrawable states = new StateListDrawable();
    states.addState(
        new int[] {android.R.attr.state_pressed}, flat(face, rim, Look.RADIUS, Look.DEPTH, 0));
    states.addState(new int[] {}, raised(face, rim, Look.RADIUS, Look.DEPTH, 0));
    view.setBackground(new RippleDrawable(ColorStateList.valueOf(0x44ffffff), states, null));
    Cheer.attachPress(view);
  }

  private static int darker(int color) {
    return Color.rgb(
        Color.red(color) * 2 / 3, Color.green(color) * 2 / 3, Color.blue(color) * 2 / 3);
  }

  /** How a matching or sorting tile looks: waiting, chosen, or matched. */
  enum Tile {
    LEFT,
    RIGHT,
    WAITING,
    CHOSEN,
    MATCHED
  }

  void styleTile(Button tile, Tile state) {
    switch (state) {
      case CHOSEN:
        paint(tile, c.selection(), c.ink(), Color.WHITE, 4);
        break;
      case MATCHED:
        paint(tile, c.goodSoft(), c.goodDepth(), c.goodInk(), 3);
        break;
      case RIGHT:
      case WAITING:
        paint(tile, c.waiting(), c.edge(), c.ink(), 2);
        break;
      default:
        paint(tile, c.surface(), c.edge(), c.ink(), 2);
    }
  }

  /**
   * A chunky control: a face on a darker rim that sinks when pressed. Every enabled control shows
   * its edge at 3:1 or more against the page (R2), and keyboard focus adds a thick ink ring. A
   * control that cannot be tapped yet lies flat in its own colours, never a "locked" grey.
   */
  void paint(Button button, int face, int rim, int words, int stroke) {
    int depth = Look.DEPTH;
    int radius = Look.RADIUS;
    boolean secondary = face == c.surface();
    int disabledFace = secondary ? c.task() : face;
    int disabledWords = secondary ? blendOpaque(words, c.task(), 0.78f) : words;
    button.setTextColor(
        secondary
            ? new ColorStateList(
                new int[][] {new int[] {-android.R.attr.state_enabled}, new int[] {}},
                new int[] {disabledWords, words})
            : ColorStateList.valueOf(words));
    button.setPadding(dp(10), dp(8), dp(10), dp(8 + depth));
    StateListDrawable states = new StateListDrawable();
    states.addState(
        new int[] {-android.R.attr.state_enabled},
        flat(disabledFace, rim, radius, depth, Math.max(2, stroke)));
    states.addState(
        new int[] {android.R.attr.state_pressed}, flat(face, rim, radius, depth, stroke));
    states.addState(
        new int[] {android.R.attr.state_focused}, raised(face, c.ink(), radius, depth, 4));
    states.addState(new int[] {}, raised(face, rim, radius, depth, stroke));
    int ripple = Look.contrast(face, Color.WHITE) > 3 ? 0x44ffffff : 0x22000000;
    button.setBackground(new RippleDrawable(ColorStateList.valueOf(ripple), states, null));
    Cheer.attachPress(button);
  }

  private static int blendOpaque(int foreground, int background, float alpha) {
    float inverse = 1f - alpha;
    int r = Math.round(Color.red(foreground) * alpha + Color.red(background) * inverse);
    int g = Math.round(Color.green(foreground) * alpha + Color.green(background) * inverse);
    int b = Math.round(Color.blue(foreground) * alpha + Color.blue(background) * inverse);
    return Color.rgb(r, g, b);
  }

  GradientDrawable rounded(int color, int radius) {
    GradientDrawable shape = new GradientDrawable();
    shape.setColor(color);
    shape.setCornerRadius(dp(radius));
    return shape;
  }

  void add(LinearLayout parent, View child, int topMargin) {
    LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(-1, -2);
    params.topMargin = dp(topMargin);
    parent.addView(child, params);
  }

  /** « En cours : points/maximum · answered/total éléments ». */
  String progressLabel(Round resumed) {
    int items = resumed.itemCount();
    return activity
        .getResources()
        .getQuantityString(
            R.plurals.in_progress,
            items,
            resumed.score(),
            GameRound.maximum(items),
            resumed.answeredCount(),
            items);
  }

  int dp(int value) {
    return Math.round(value * activity.getResources().getDisplayMetrics().density);
  }
}
