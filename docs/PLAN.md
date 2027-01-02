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
- **Exception:** an audio-based game, where the child must hear something to answer, such as
  dictation or telling sounds apart. It gets only the clips needed to answer. The parent confirms the
  exception when the game's brief is settled.
- **Not included:** removing clips from games that already have them, changing P1 to P3, or creating
  or revising any game. A new revision of a P4 or later game keeps the clips it has, and its new text
  gets none.
- **Depends on:** none.
- **Done when:** following `create-game` for a P4 game plans no recordings unless the parent confirmed
  an audio-based game, and a P4 game without clips passes the repository's checks.

### Slice 2: Sound download progress on the opening screen

- **Status:** designed
- **Request:** [#378](https://github.com/hershalpandya/WorksheetPlay/issues/378)
- **Delivers:** tapping a game opens its instructions screen at once, and a small animated indicator
  there shows its sound downloading, no internet, or downloaded. The separate « Le son arrive » page
  and its « Jouer sans le son » button are gone.
- **Playing early:** the normal play button is never blocked. The game starts silent, and its sound
  works once the download finishes.
- **Other cases:** mobile-data confirmation, not enough space and a failed download are variants of
  the same indicator, each with a short text and a button to allow or retry the download. Nothing
  about the download is read aloud automatically.
- **Resuming:** a saved game still opens straight on its questions. Missing sound downloads in the
  background, with a small indicator in the game.
- **Not included:** changing how Google Play delivers the sound packs
  ([ADR 0016](adr/0016-deliver-audio-with-play-asset-packs.md)) or which games are built in.
- **Depends on:** none.
- **Done when:** with simulated downloads on the emulator, each state shows on the opening screen, a
  child can play in every one of them, and sound works in the game after the download finishes. A real
  Google Play download stays a check for the parent.
