package be.hershalpandya.appforkids;

import android.content.Context;

/** The Google Play version downloads each game's recordings. An APK has its own copy of this. */
final class AudioSource {
  private AudioSource() {}

  static GameAudio open(Context context) {
    return PackAudio.open(context, new GooglePlayPacks(context));
  }
}
