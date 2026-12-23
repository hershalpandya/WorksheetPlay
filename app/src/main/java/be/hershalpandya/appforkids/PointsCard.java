package be.hershalpandya.appforkids;

import android.content.Context;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.view.Gravity;
import android.view.View;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.TextView;

/**
 * The points card (#125), in its own box apart from the question: two blossoms for what the
 * question or pair is still worth, faded once a try has cost one, « +2 » once it is won, and the
 * score so far. Only numbers show; the words are its accessible description. It has no 🔊: points
 * are hard to follow at six (#92).
 */
final class PointsCard {
  private final Context context;
  private final Views views;
  private final Look.Palette c = Look.COLORS;
  final LinearLayout card;
  private final TextView won;
  private final ImageView[] tokens = new ImageView[2];
  private final TextView score;

  PointsCard(Context context, Views views, LinearLayout parent) {
    this.context = context;
    this.views = views;
    card = views.card(parent, c.surface());
    // It shows on every round screen, so on a short one, such as a zoomed tablet, it is lower to
    // keep the last row of words on the first screen (#285).
    boolean compact = context.getResources().getConfiguration().screenHeightDp < 700;
    int edge = views.dp(compact ? 6 : 10);
    card.setPadding(views.dp(18), edge, views.dp(18), edge);
    // TalkBack announces the new points after each answer (#238).
    card.setAccessibilityLiveRegion(View.ACCESSIBILITY_LIVE_REGION_POLITE);
    LinearLayout row = new LinearLayout(context);
    row.setOrientation(LinearLayout.HORIZONTAL);
    row.setGravity(Gravity.CENTER_VERTICAL);
    card.addView(row, new LinearLayout.LayoutParams(-1, -2));
    won = bold(views.text("", 26, c.goodInk()));
    LinearLayout.LayoutParams wonParams = new LinearLayout.LayoutParams(-2, -2);
    wonParams.setMarginEnd(views.dp(8));
    row.addView(won, wonParams);
    for (int i = 0; i < tokens.length; i++) {
      tokens[i] = token(row, compact ? 40 : 56);
      // A ring keeps a faded blossom readable as a slot: one fewer, not nothing.
      GradientDrawable slot = new GradientDrawable();
      slot.setShape(GradientDrawable.OVAL);
      slot.setStroke(views.dp(2), (c.ink() & 0x00FFFFFF) | 0x40000000);
      tokens[i].setBackground(slot);
      tokens[i].setPadding(views.dp(6), views.dp(6), views.dp(6), views.dp(6));
      ((LinearLayout.LayoutParams) tokens[i].getLayoutParams()).setMarginEnd(views.dp(6));
    }
    row.addView(new View(context), new LinearLayout.LayoutParams(0, 0, 1));
    View divider = new View(context);
    divider.setBackgroundColor(c.edge());
    LinearLayout.LayoutParams dividerParams =
        new LinearLayout.LayoutParams(views.dp(2), views.dp(compact ? 32 : 40));
    dividerParams.setMarginEnd(views.dp(14));
    row.addView(divider, dividerParams);
    token(row, compact ? 36 : 44);
    score = bold(views.text("", 26, c.ink()));
    LinearLayout.LayoutParams scoreParams = new LinearLayout.LayoutParams(-2, -2);
    scoreParams.setMarginStart(views.dp(6));
    row.addView(score, scoreParams);
    for (int i = 0; i < row.getChildCount(); i++)
      row.getChildAt(i).setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO);
  }

  private ImageView token(LinearLayout row, int size) {
    ImageView token = new ImageView(context);
    token.setImageResource(R.drawable.symbol_point);
    row.addView(token, new LinearLayout.LayoutParams(views.dp(size), views.dp(size)));
    return token;
  }

  private TextView bold(TextView view) {
    view.setTypeface(Typeface.DEFAULT_BOLD);
    return view;
  }

  void show(PointsLine line, int atStakePlural) {
    // With no word chosen, the blossoms show what the next pair is worth.
    int whole = line.kind() == PointsLine.Kind.SCORE ? 2 : line.points();
    for (int i = 0; i < tokens.length; i++) tokens[i].setAlpha(i < whole ? 1f : 0.5f);
    boolean answered = line.kind() == PointsLine.Kind.WON;
    won.setVisibility(answered ? View.VISIBLE : View.GONE);
    // A win in green; a zero is plain, since nothing was won.
    won.setTextColor(line.points() > 0 ? c.goodInk() : c.ink());
    won.setText(
        line.points() > 0
            ? context.getString(R.string.points_gain, line.points())
            : context.getString(R.string.points_none));
    score.setText(context.getString(R.string.points_score, line.score(), line.maximum()));
    card.setContentDescription(pointsText(line, atStakePlural));
  }

  /**
   * The points card's words (#125), with {@code atStakePlural} naming the question's or pair's
   * value.
   */
  private String pointsText(PointsLine line, int atStakePlural) {
    switch (line.kind()) {
      case AT_STAKE:
        return context
            .getResources()
            .getQuantityString(
                atStakePlural, line.points(), line.points(), line.score(), line.maximum());
      case WON:
        return context
            .getResources()
            .getQuantityString(
                R.plurals.points_won, line.points(), line.points(), line.score(), line.maximum());
      default:
        return context.getString(R.string.score_so_far, line.score(), line.maximum());
    }
  }
}
