---
status: accepted
---

# Deliver game audio through Google Play asset packs

Petits Pas is going to Google Play for about 200 families. The app is 259 MB because all recorded
audio ships inside it. Families who install from Google Play will get the audio as
[on-demand asset packs](https://developer.android.com/guide/playcore/asset-delivery), one per game,
downloaded when the game is first opened. [Issue #335](https://github.com/hershalpandya/WorksheetPlay/issues/335)

This amends [ADR 0010](0010-publish-signed-apks.md), which publishes only APKs, on GitHub, and the "bundled in the APK" part of
[ADR 0012](0012-speech-language-is-a-parameter.md). ADR 0012's checks on each clip stay.

## Decision

1. **The base app keeps** the interface sounds, all game titles and one **built-in game** for each
   year from P1 to P4, whose audio is always on the device: `compter-les-etoiles`, `genre-1-un-ou-une`,
   `les-mots-de-meme-sens` and `conjugaison-2-le-futur`. The base app is expected to be about 58 MB.
2. **The device keeps about 10 recently played games.** The least recently played are removed,
   never the open game or a built-in game. A game's pack also holds the audio its archived revisions
   need, so a saved place still resumes after the pack is downloaded again.
3. **Google creates and keeps the app signing key,** the default of Play App Signing. We sign only
   uploads, with a separate upload key that Google can replace if it is lost or stolen. The family key
   signs nothing for Google Play. This replaces the first decision, of 25 December 2026, to give Google
   the family key so that installed apps could update. The maintainer installed the app only for their
   own family and doesn't need that ([#206](https://github.com/hershalpandya/WorksheetPlay/issues/206)).
4. **The GitHub APK still holds all the audio,** because asset packs work only for installs from
   Google Play.

Google Play [allows 100 asset packs](https://support.google.com/googleplay/android-developer/answer/9859372),
and Petits Pas has 59 games. The build will warn at 90. Near the limit, group 2 to 5 games of the
same series in a pack. Avoid groups of 10, which would mean downloading about 40 MB to open one
game.

Rejected: our own host (such as Cloudflare). It would also cost about $0 and could download less
than a whole game, but we would have to build and maintain a downloader, and a new company would see
families' IP addresses.

## Consequences

- The app needs two audio sources, inside the app and in downloaded packs, and must cope with a game
  whose sound is not on the device and can't be downloaded.
- The Google Play version can't install over the GitHub APK, or the other way round: the keys differ.
  Changing means uninstalling, which deletes the children's profiles and results. The family's
  devices stay on the GitHub APK; other families are pointed only to Google Play.
- Anyone who can change `main` or push a `v*` tag can use the upload key, as ADR 0010 notes for the
  family key. A person still uploads and releases each version in Play Console, so using that key does
  not by itself reach families.
- Google's asset delivery library (2.3.0) adds five permissions, none of which Android asks the family
  about: `ACCESS_NETWORK_STATE`, `FOREGROUND_SERVICE`, `FOREGROUND_SERVICE_DATA_SYNC`,
  `RECEIVE_BOOT_COMPLETED` and `WAKE_LOCK`. It does not add `INTERNET`: Google Play downloads, not the
  app. The library is compiled only into the Google Play version, so the APK's list is unchanged. CI
  compares both with `config/permissions.json`.
- What Google Play handles during a download is in the
  [privacy text](../child-selection-privacy.md#the-google-play-version).
