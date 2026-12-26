package be.hershalpandya.appforkids;

import android.content.Context;

/** An APK holds every recording. The Google Play version has its own copy of this class. */
final class AudioSource {
  private AudioSource() {}

  static GameAudio open(Context context) {
    return new InAppAudio(context.getAssets());
  }
}
