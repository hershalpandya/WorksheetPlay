# Plan

The slices that the `human-replacement` skill works through, in its
[plan format](../.claude/skills/human-replacement/plan-format.md). The parent settled both on
2 January 2027.

## Slices

In the order they must happen.

### Slice 1: No read-aloud clips for new games from P4

- **Status:** designed
- **Request:** [#364](https://github.com/hershalpandya/WorksheetPlay/issues/364)
- **Delivers:** the `create-game` skill, its docs and the checks that expect clips let a new P4, P5
  or P6 game ship without recordings. This covers all its text: title, instructions, questions,
  choices, hints and story.
- **Exception:** an [audio-based game](../GLOSSARY.md#games-and-content), where the child must hear
  something to answer, such as telling sounds apart. It gets only the clips needed to answer. The
  parent confirms the exception when the game's brief is settled, and the game definition records it
  (`"audioBased": true`), so a reviewer approves it with the rest of the game.
- **Existing games from P4:** a new revision keeps the clips it has, and its new text gets none. The
  parent decided on 2 January 2027 that a question's choices go silent together: when a revision
  changes one choice of a form, the other choices of that form lose their 🔊 too, so a missing 🔊
  never hints at the answer. The same goes for all the tiles of a matching game and all the cards of
  a sorting game. Every other unchanged text keeps its clip.
- **Checks:** P1 to P3 keep today's checks. From P4, the checks still fail on a clip that is named but
  not approved or not bundled, and on an unchanged text that lost its clip without that reason.
- **Not included:** removing clips from games that already have them, changing P1 to P3, creating or
  revising any game, or changing the app.
- **Depends on:** none.
- **Done when:** following `create-game` for a P4 game plans no recordings unless the parent confirmed
  an audio-based game, and a P4 game without clips passes the repository's checks.

### Slice 2: Sound download progress on the opening screen

- **Status:** in progress (#390)
- **Request:** [#378](https://github.com/hershalpandya/WorksheetPlay/issues/378)
- **Delivers:** tapping a game opens its opening screen, the instructions, at once. A small
  [sound indicator](../GLOSSARY.md#games-and-content) under « Jouer » shows the sound downloading,
  waiting for Internet, or downloaded. The separate « Le son arrive » page and its « Jouer sans le
  son » button are gone.
- **Playing early:** the normal play button is never blocked and never moves. The game starts silent,
  and its sound works once the download finishes.
- **Other cases:** mobile-data confirmation, not enough space and a failed download are variants of
  the same indicator. These and the wait for Internet each have a short text and a button to allow or
  retry the download. « Waiting for Internet » also covers a download that stopped moving.
- **Before the sound arrives:** each 🔊 that will work is dimmed in its final place, so nothing moves
  when the sound comes. A text that has no clip still has no 🔊. From P3, the 15-second wait counts
  from when the text appeared.
- **When it arrives:** the screen stays as it is and each 🔊 starts to work. On the opening screen,
  « downloaded » stays until the child leaves. Nothing about the download is read aloud
  automatically. A P1 or P2 game reads its instructions then, if the child is still on that screen
  and has not heard them on this visit. On a question, the arrival plays nothing.
- **Resuming:** a saved game opens straight on its questions even when its sound is missing. Today it
  shows the « Le son arrive » page first. The sound downloads in the background, with a small
  indicator beside the snail's trail. In a problem, tapping it allows or retries the download.
- **No indicator:** when the sound was there from the start, as always in the GitHub APK and in
  built-in games.
- **Not included:** changing how Google Play delivers the sound packs
  ([ADR 0016](adr/0016-deliver-audio-with-play-asset-packs.md)) or which games are built in, and new
  recordings. The new short texts have no clip.
- **Depends on:** none. Its changes to the downloaded-sounds suite come after
  [#387](https://github.com/hershalpandya/WorksheetPlay/issues/387) of Slice 1, which changes the same
  suite.
- **Done when:** on the emulator, each state shows on the opening screen, a child can play in every
  one of them, and sound works in the game after the download finishes. Google's local testing only
  shows real downloads from the device itself, so a simulated pack store in the `coverage` build shows the
  other states ([ADR 0013](adr/0013-screen-tests-behind-a-fake-host.md)). A real Google Play download
  stays a check for the parent.

## Known gaps

What is wrong or missing and belongs to no slice yet.

- **Dictation:** a clip says exactly the text on the screen, so no game can play a word without
  showing it. Dictation needs a new mechanic.
- **The first audio-based game from P4:** two things to settle in its brief. From P3, each 🔊 waits 15
  seconds before it can be tapped, unless a parent turns the wait off. And a child can start a game
  before its sound has arrived.
- **Unused recordings after Slice 2:** `sound-coming`, `sound-missing`, `sound-no-space`,
  `play-without-sound` and `play-ready-game` stay in the audio manifest and the shared audio bundle,
  though no screen uses them. Drop them at the next regular bundle push.
