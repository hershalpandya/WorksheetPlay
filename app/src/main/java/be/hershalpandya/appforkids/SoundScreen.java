package be.hershalpandya.appforkids;

import android.app.Activity;
import android.content.res.ColorStateList;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.ProgressBar;
import android.widget.TextView;
import be.hershalpandya.appforkids.GameAudio.State;

/**
 * Between tapping a game and playing it, while its sound is not on the device: the download's
 * progress, or why there is no sound and what the child can do instead.
 */
final class SoundScreen {
  private final Activity activity;
  private final ScreenHost host;
  private final Views views;
  private final Look.Palette c = Look.COLORS;

  /** What the page shows, so progress moves the bar without drawing the page again. */
  private State shown;

  private ProgressBar bar;

  SoundScreen(Activity activity, ScreenHost host, Views views) {
    this.activity = activity;
    this.host = host;
    this.views = views;
  }

  /** The words for a state, and the clip that says them. */
  ReadAloudPlayer.Clip message(State state) {
    return switch (state) {
      case READY, DOWNLOADING -> clip("sound-coming", R.string.sound_coming);
      case NEEDS_CONFIRMATION -> clip("sound-mobile-data", R.string.sound_mobile_data);
      case NO_SPACE -> clip("sound-no-space", R.string.sound_no_space);
      case ABSENT, OFFLINE, FAILED -> clip("sound-missing", R.string.sound_missing);
    };
  }

  private ReadAloudPlayer.Clip clip(String key, int text) {
    return new ReadAloudPlayer.Clip(key, activity.getString(text));
  }

  void render(LinearLayout content, GameDefinition game) {
    GameAudio.Status status = host.audio().status(game.id);
    shown = status.state();
    bar = null;
    LinearLayout card = views.card(content, c.surface());
    host.speakers().add(views.title(card, game.title, 38), ClipKeys.title(game.id));
    ReadAloudPlayer.Clip message = message(shown);
    TextView words = views.body(card, message.text());
    words.setTextSize(24);
    host.speakers().add(words, message.key());

    if (shown == State.READY || shown == State.DOWNLOADING) {
      addBar(card, status.percent());
    } else {
      boolean asks = shown == State.NEEDS_CONFIRMATION;
      Button download =
          views.button(
              card,
              activity.getString(asks ? R.string.download_sound : R.string.retry_sound),
              22,
              false,
              () -> {
                if (asks) host.audio().askToDownload(activity);
                else host.fetchSound(game);
              });
      host.speakers().add(download, asks ? "download-sound" : "retry-sound");
    }
    // While it downloads too: a slow connection never keeps anyone from the game.
    addWithoutSound(content, game);
    BoardChrome.addCatalogueButton(activity, host, views, content);
  }

  /** Follows a download. Returns false when the page has to be drawn again. */
  boolean refresh(GameDefinition game) {
    GameAudio.Status status = host.audio().status(game.id);
    if (status.state() != shown) return false;
    if (bar != null) bar.setProgress(status.percent());
    return true;
  }

  private void addBar(LinearLayout card, int percent) {
    bar = new ProgressBar(activity, null, android.R.attr.progressBarStyleHorizontal);
    bar.setMax(100);
    bar.setProgress(percent);
    bar.setProgressTintList(ColorStateList.valueOf(c.primary()));
    bar.setContentDescription(activity.getString(R.string.sound_coming));
    views.add(card, bar, 20);
    bar.getLayoutParams().height = views.dp(24);
  }

  /** Starts the game immediately without sound, in every school year. */
  private void addWithoutSound(LinearLayout content, GameDefinition game) {
    Button button =
        views.button(
            content,
            activity.getString(R.string.play_without_sound),
            24,
            true,
            R.drawable.symbol_play,
            () -> host.playWithoutSound(game));
    host.speakers().add(button, "play-without-sound");
  }
}
