---
status: accepted
---

# Retire the Dutch and English apps and keep the engine ready for any language

Kleine Stapjes and Little Steps are abandoned for now. Their app folders are removed and they
are no longer published, but the code stays modular, so an app in any language can be added
later. [Issue #335](https://github.com/hershalpandya/WorksheetPlay/issues/335)

This supersedes [ADR 0015](0015-keep-two-apps-as-stubs.md), which kept both as stubs.
[ADR 0008](0008-one-flavor-per-app.md), one flavor per app, stays.

## Decision

- Step 2 of issue #335 removes the app folders, and takes both apps out of the build, CI,
  publishing and the rolling `latest` release. Versioned releases keep their APKs.
- The last commit that contains both apps is
  `b479140e00b8691498579c2907ce720b87ce1187`. To restore one, check out its folders from that commit
  (`git checkout b479140e00b8691498579c2907ce720b87ce1187 -- app/src/kleineStapjes app/src/kleineStapjesDebug`,
  or the `littleSteps` pair), add back its registry entry and route in `config/apps.json`, and add its
  ID to `shippedApps` in `app/build.gradle`. Shared code has moved on since, so expect to fix what
  the checks report.
- The app registry, the language packs, the language review skills and
  [Add an app](../add-an-app.md) stay.
- A very small test app in another language, used only by tests and never published, proves in CI
  that another language builds, starts and needs no Java change.

Rejected: keeping the stubs, which means shared changes still have to work in both apps and every
new on-screen string still needs Dutch and English text.

## Consequences

- Shared changes no longer need English text. A new on-screen string still needs Dutch text, for
  the test app.
- The test app `proef-app` (Flemish Dutch, `testOnly` in the registry), not two shipped apps, is what
  shows the engine is not tied to French.
