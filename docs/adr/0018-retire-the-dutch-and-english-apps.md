---
status: accepted
---

# Retire the Dutch and English apps and keep the engine ready for any language

Kleine Stapjes and Little Steps are abandoned for now. Their app folders will be removed and they
will no longer be published, but the code stays modular, so an app in any language can be added
later. [Issue #335](https://github.com/hershalpandya/WorksheetPlay/issues/335)

This supersedes [ADR 0015](0015-keep-two-apps-as-stubs.md), which kept both as stubs.
[ADR 0008](0008-one-flavor-per-app.md), one flavor per app, stays.

## Decision

- Step 2 of issue #335 removes the app folders, and takes both apps out of the build, CI,
  publishing and the rolling `latest` release. Versioned releases keep their APKs.
- Step 2 writes the last commit that contains both apps here, so they are easy to restore.
- The app registry, the language packs, the language review skills and
  [Add an app](../add-an-app.md) stay.
- A very small test app in another language, used only by tests and never published, proves in CI
  that another language builds, starts and needs no Java change.

Rejected: keeping the stubs, which means shared changes still have to work in both apps and every
new on-screen string still needs Dutch and English text.

## Consequences

- Until the folders are removed, the freeze in ADR 0015 still holds: make no new games, ports,
  rewrites, pictures or recordings for either app.
- Once removed, shared changes no longer need Dutch or English text.
- The test app, not two shipped apps, is what shows the engine is not tied to French.
