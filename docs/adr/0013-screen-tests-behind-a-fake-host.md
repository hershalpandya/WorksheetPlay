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
3. Nothing else changes. The screenshot tests of ADR 0003, the installed-app suites and the
   coverage runs still use the real `MainActivity` and no test doubles.

## Consequences

- A screen's behaviour, such as a right answer saving progress or a filter narrowing the
  catalogue, is checked in milliseconds without reaching it through the parent check and taps.
- What the activity does with a screen's request (navigation, the save-failure messages, rotation)
  is not covered by these tests. The whole-app tests in `AppScreens` and on the emulator keep
  covering it.
- `FakeScreenHost.resumeRound` resumes from the current revision only; archived revisions stay
  covered by the whole-app tests.
