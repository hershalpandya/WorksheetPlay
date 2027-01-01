# Child selection and privacy

Status: **describes shipped behaviour**, checked against the code on 31 December 2026. It replaces the planning proposal of 27 November 2026; the [original proposal](https://github.com/hershalpandya/WorksheetPlay/blob/a869f0b/docs/child-selection-privacy-proposal.md) stays in the history. It describes what the family app (Petits Pas) does with child data. It is not a compliance determination or legal advice. The backup and transfer evidence is in [Child selection and local data](https://github.com/hershalpandya/WorksheetPlay/blob/54d0e0e9/docs/wiki/child-selection.md).

Family decisions of 27 November 2026, now implemented: save each child's best result/score and game completion locally on the tablet or phone, without an account or network, and require a simple arithmetic parent check to add or delete a child. Related: [#24](https://github.com/hershalpandya/AppForKids/issues/24), [#32](https://github.com/hershalpandya/AppForKids/issues/32), [#52](https://github.com/hershalpandya/AppForKids/issues/52), parent [#22](https://github.com/hershalpandya/AppForKids/issues/22).

## The family journey

Labels are quoted from Petits Pas; an app in another language shows the same screens with its own strings.

1. Every fresh launch opens « Qui va jouer ? », showing each child as a large tile with their avatar and name. **Espace parents** states that profiles stay on the device. With no children it asks the child to ask a parent to add one. The app restores the selected child only after a configuration change such as rotation; after any other restart the chooser opens again.
2. **Ajouter un enfant** opens the parent check. After it passes, the parent types a first name or nickname. The app trims surrounding spaces and rejects an empty name, a name longer than 40 UTF-16 characters, a name with control characters, and a name that matches an existing one ignoring case; each rejection keeps the dialog open with a message.
3. Choosing a name opens the game catalogue, which shows « Pour _name_ » and **Changer d'enfant**. That button appears only on the catalogue, never during a game.
4. **Changer d'enfant** returns to the chooser and deletes nothing. A game left part-way keeps its saved place for that child only.
5. **Espace parents**, a smaller button at the end of the chooser, opens the parent check, then a page with the switches for automatic audio, for the wait before listening and for soft sounds and, for the chosen child, their results and recent attempts, a **Supprimer** _name_ button and a **Réinitialiser les résultats et la progression** button. Each asks for confirmation and Cancel changes nothing.

The parent check asks an adult-level sum of two two-digit numbers, such as 38 + 47, or a times-table product such as 7 × 8. Every answer has at least two digits, and the question differs from the previous one. A wrong answer clears the field, shows « Essaie encore. » and allows another try. It keeps young children from routinely adding, deleting or resetting; it is not identity verification or a security boundary, and on a shared device any child can select any name.

## What is stored

Everything is in one app-private SharedPreferences file of the app's main screen. The APK keeps no database, no other file and no server. [The Google Play version](#the-google-play-version) also keeps downloaded sounds and what goes with them.

| Data                  | Contents                                                                                                                                                                                                          | Lifecycle                                                                                                                                                                                                                                                                                                                                            |
| --------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Child profile         | A random UUID made on the device, the display name and, once the child picks one, the ID of one of the 12 built-in avatars. No birth date, photo, contact, school or account.                                     | Until the child is deleted, app data is cleared or the app is uninstalled.                                                                                                                                                                                                                                                                           |
| Result per game       | For each child and game: the game revision, the number of items, the best score and its maximum, and the best time in seconds when the game was timed.                                                            | A replay replaces it only with a higher score, or the same score in less time ([ADR 0007](adr/0007-score-first-tries-keep-the-best.md)). After a game's revision changes, the old result shows as « ★ Ancienne version terminée » until the new revision is finished, which replaces it. Kept until the child is deleted or their results are reset. |
| Attempts per game     | For each child and game: how many times the current revision was finished, and up to 20 of the latest attempts, each with its score, its maximum, the date and time it was finished and, when timed, its seconds. | Beyond 20, the newest attempt replaces the oldest. Finishing a new revision starts the count and the list again. Kept until the child is deleted or their results are reset.                                                                                                                                                                         |
| Saved place per game  | For a game left part-way: the game revision, the current question, tries per question, matched pairs, the selected tile, the question order and forms, the last feedback, and seconds played.                     | Cleared when the game is finished. Dropped at launch when the game's revision changed or the game left the catalogue. Deleted with the child or a results reset.                                                                                                                                                                                     |
| Automatic audio       | One on/off switch for the whole app, not per child.                                                                                                                                                               | Until app data is cleared.                                                                                                                                                                                                                                                                                                                           |
| Wait before listening | One on/off switch for the whole app: whether the 🔊 buttons of P3 and later games wait 15 seconds.                                                                                                                | Until app data is cleared.                                                                                                                                                                                                                                                                                                                           |
| Soft sounds           | One on/off switch for the whole app (« Sons doux »), not per child.                                                                                                                                               | Until app data is cleared.                                                                                                                                                                                                                                                                                                                           |

The Google Play version also keeps a list of game IDs in the order they were last played, in a second app-private preferences file, to choose which downloaded sounds to remove. It names no child and has no dates. It stays until app data is cleared.

The answers a child gives in a finished game are not stored. The only dates are the finishing times of the attempts above. While the app runs, Android's saved instance state also holds the selected child's ID, the open game, the catalogue filters and the round's place. The app reads it back only after a configuration change.

## Deletion and damaged data

- **Supprimer** _name_ removes the child's profile, avatar, results, attempts and saved places in one storage commit. Other children and the games remain. Adding the same name later creates a new ID with no old results.
- **Réinitialiser les résultats et la progression** removes one child's results, attempts and saved places and keeps the profile.
- If the profile list cannot be read, the app does not overwrite it. After the parent check and a warning, a parent can erase all profiles, results and saved places.
- If results or saved places cannot be read, a parent can repair them after the parent check: readable entries are kept, unreadable ones are lost. Deletion waits until results are readable, so it never leaves orphaned results.
- Uninstalling the app or clearing its data removes everything.

## Storage, backup and network boundary

- **Nothing leaves the device.** This is about the APK; [the Google Play version](#the-google-play-version) downloads sounds. The release APK asks for no Android permission other than the signature-level one that AndroidX Core declares for the app itself; it has no `INTERNET` permission, so it cannot open a network connection. It has no analytics, ads, crash reporting, accounts, cloud sync or export. Its only declared library is AndroidX Core, with the AndroidX libraries it depends on.
- **Backup and transfer are excluded.** The manifest sets `allowBackup="false"`, and the Android 12+ data extraction rules exclude every domain from both cloud backup and device transfer. A new device or a reinstall starts with no profiles. The checks on the family tablet (Android 12) and on emulators from Android 6 to 15 found no profile restored; real device-to-device transfer, such as Samsung Smart Switch, is untested ([ADR 0001](adr/0001-single-family-tablet.md)).
- **Logs carry no names.** The app's log messages cover catalogue loading, saving a round's place and read-aloud clips, and none includes a child's name or ID.
- App-private storage separates the data from ordinary other apps, not from someone holding the unlocked device or using privileged tools.
- Worksheet previews are a separate debug build (`.preview`) with no profiles, results or saved places. The `.coverage` build used for installed-app tests is never given to the family.

### The Google Play version

A family that installs from Google Play gets most games' sounds as a download, one game at a time, when the game is first opened ([ADR 0016](adr/0016-deliver-audio-with-play-asset-packs.md)).

- **Google Play does the download.** The app has no `INTERNET` permission and opens no connection. It asks the Google Play app on the device for a pack by name, such as `game_heure_1_les_heures_justes`. So Google can see which game's sound a device or Google account downloads, and when, as it sees which apps are installed. It handles that under [its own privacy policy](https://policies.google.com/privacy). We receive none of it, and names, results and saved places are not part of the request.
- **Permissions.** Google's library adds five that Android grants without asking: `ACCESS_NETWORK_STATE`, `FOREGROUND_SERVICE`, `FOREGROUND_SERVICE_DATA_SYNC`, `RECEIVE_BOOT_COMPLETED` and `WAKE_LOCK`. The app uses the first to say at once that there is no connection. The library uses the others to finish unpacking a download. CI fails when the list changes (`config/permissions.json`).
- **On the device.** The sounds of the 10 most recently played games stay in the app's private storage. A parent can delete them in Espace parents. Google's library also keeps its own record of downloads there. Clearing the app's data or uninstalling it removes them.

Data safety answers to revisit in Play Console ([#209](https://github.com/hershalpandya/WorksheetPlay/issues/209)):

- **Does the app collect or share user data?** The app itself still sends nothing. Check whether Google expects the pack requests to be declared, since a Google library makes them.
- **Is data encrypted in transit?** Only asked if something is declared. Google Play does the transfer.
- **Can users ask for their data to be deleted?** Unchanged: it is deleted on the device.
- **Foreground service permissions.** Play Console asks what `FOREGROUND_SERVICE_DATA_SYNC` is for: Google's library unpacks a downloaded sound pack.
- **Families policy.** Check that the library may be used in an app for children.

## Open questions before a possible Google Play release

These are open questions, not conclusions. Recheck the current Google policies and the actual build at release time, and obtain legal advice.

- Which age groups are targeted, and what do the Target Audience, Families and IARC answers need to be? [Target audience guidance](https://support.google.com/googleplay/android-developer/answer/9867159) and [Families policies](https://support.google.com/googleplay/android-developer/answer/9893335).
- Google's Data safety form counts data transmitted off the device; data processed only on the device is not declared as collected. Confirm the final build still transmits nothing. [Data safety guidance](https://support.google.com/googleplay/android-developer/answer/10787469).
- The store listing and the app need a privacy policy. [One is published](https://hershalpandya.github.io/WorksheetPlay/privacy-policy.html); update it whenever the table above changes. [Prepare for review](https://support.google.com/googleplay/android-developer/answer/9859455) and [User Data policy](https://support.google.com/googleplay/android-developer/answer/10144311).
- Do local child profiles count as accounts under Google's account-deletion rules, and which consent and local-law requirements apply to the actual audience?
