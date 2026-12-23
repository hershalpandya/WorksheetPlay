package be.hershalpandya.appforkids;

import android.content.Context;
import android.view.View;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.TextView;

/**
 * Shared chrome and interaction wiring for {@link MatchingBoard} and {@link SortingBoard}: feedback
 * speaker registration, finish button, keyboard focus movement, selected-tile toggling, and the
 * back-to-catalogue button.
 */
final class BoardChrome {
  private BoardChrome() {}

  static int navigationSize(Context context) {
    return context.getResources().getConfiguration().screenWidthDp <= 1000
            && context.getResources().getConfiguration().fontScale >= 1.5f
        ? 16
        : 20;
  }

  static Button catalogueButton(Context context, ScreenHost host, Views views) {
    return views.withSymbol(
        views.makeButton(
            context.getString(R.string.back_to_catalogue),
            navigationSize(context),
            false,
            () -> host.show(Screen.CATALOGUE)),
        R.drawable.symbol_back);
  }

  static void addCatalogueButton(
      Context context, ScreenHost host, Views views, LinearLayout content) {
    Button back = catalogueButton(context, host, views);
    views.add(content, back, 40);
    host.speakers().add(back, "back-to-catalogue");
  }

  static Button addFinishButton(
      Context context, ScreenHost host, Views views, LinearLayout status) {
    Button finish =
        views.withSymbol(
            views.makeButton(context.getString(R.string.finish), 26, true, host::showEnd),
            R.drawable.symbol_finish);
    views.add(status, finish, 12);
    host.speakers().add(finish, "finish");
    return finish;
  }

  static void registerFeedbackSpeaker(ScreenHost host, BoardRound round, TextView feedback) {
    host.speakers()
        .add(
            feedback,
            () -> {
              String clip = round.feedbackPresentation().clip();
              return clip == null
                  ? null
                  : new ReadAloudPlayer.Clip(clip, feedback.getText().toString());
            });
  }

  static void updateSelectedTile(Context context, Button tile, String label, boolean selected) {
    if (tile.isSelected() != selected) {
      tile.setSelected(selected);
      // A shape as well as the colour shows the chosen tile. Its accessible name stays its label,
      // and the selected state carries the choice.
      tile.setText(selected ? context.getString(R.string.selected_tile, label) : label);
      tile.setContentDescription(selected ? label : null);
    }
  }

  static void moveKeyboardFocus(BoardRound round, Button finish, Button[] tiles) {
    if (round.isComplete()) {
      finish.requestFocus();
      return;
    }
    for (Button tile : tiles) {
      if (tile.isEnabled() && tile.getVisibility() == View.VISIBLE && tile.requestFocus()) return;
    }
  }
}
