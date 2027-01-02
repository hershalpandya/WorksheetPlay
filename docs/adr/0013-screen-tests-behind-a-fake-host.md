---
status: accepted
---

# Test each screen class behind a fake ScreenHost

[#162](https://github.com/hershalpandya/WorksheetPlay/issues/162) split `MainActivity` into
screen-sized classes so each screen could be tested on its own. They still read and wrote the
activity's state, so a screen could only be tested by launching the whole app
([#283](https://github.com/hershalpandya/WorksheetPlay/issues/283)). Testing a screen without the
activity needs something in its place, while [quality practices](../quality-practices.md) said
"do not add mocks or fakes" and [ADR 0003](0003-jvm-screenshot-tests.md) says nothing in the app
is faked.

## Decision

1. The screen classes (`ProfileScreens`, `CatalogueScreens`, `GameScreens`, `Dialogs`,
   `MatchingBoard`, `SortingBoard` and `PointsCard`) take an Android `Context` and a
   `ScreenHost`, never `MainActivity`. `MainActivity` implements `ScreenHost`: it keeps the app's
   state, navigation and the `BuildConfig.PREVIEW` start-up and Back rules. The round, its play
   time and its saving belong to `PlaySession` ([ADR 0014](0014-play-session-owns-saving.md)).
2. The JVM tests of a single screen class may replace `MainActivity` with `FakeScreenHost`, and
   only that. It holds the state a test sets and records the moves a screen asks for (show a
   screen, record a move, show the end, review an earlier question). Everything else in those tests is real: `LocalData` on
   Robolectric's preferences, the bundled catalogue, `Views`, `Pictures`, `Dialogs` and the
   read-aloud speakers, built by `ScreenRig` around a plain `Activity`.
3. The screenshot tests of ADR 0003, the installed-app suites and the installed app's coverage runs
   still use the real `MainActivity` and, except for points 4 and 5, no test doubles.
4. Added for the sounds that Google Play downloads ([ADR 0016](0016-deliver-audio-with-play-asset-packs.md)),
   since Google Play does not run on the JVM: `FakePackStore` stands in for it in the tests of
   `PackAudio`, and `FakeGameAudio` puts a download in a chosen state for the screen, flow and
   screenshot tests of the pages about it. Its recordings are the real ones. An emulator with
   Google's library checks a real download, replay, removal and deletion. Network errors and the
   question about mobile data need an internal test on Google Play.
5. Added for [#378](https://github.com/hershalpandya/WorksheetPlay/issues/378), since Google's local
   testing shows no slow or refused download: a simulated pack store in the `coverage` build of the
   Google Play version can hold, refuse or release a download, so the downloaded-sounds suite sees
   every state of the sound indicator. It is only in the `coverage` sources, and an automated check
   fails if a release build contains it. What Google Play itself does still needs the internal test.

## Consequences

- A screen's behaviour, such as a right answer saving progress or a filter narrowing the
  catalogue, is checked in milliseconds without reaching it through the parent check and taps.
- What the activity does with a screen's request (navigation, the save-failure messages, rotation)
  is not covered by these tests. The whole-app tests in `AppScreens` and on the emulator keep
  covering it.
- `FakeScreenHost.resumeRound` resumes from the current revision only; archived revisions stay
  covered by the whole-app tests.
