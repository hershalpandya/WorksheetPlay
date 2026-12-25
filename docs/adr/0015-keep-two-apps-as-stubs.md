---
status: superseded by ADR-0018
---

# Keep Kleine Stapjes and Little Steps as stubs

[ADR 0018](0018-retire-the-dutch-and-english-apps.md) supersedes this. Their folders are now removed;
ADR 0018 names the last commit that contains them.

Each new or rewritten game multiplies into three languages, and every version needs its own text,
reviews, pictures and recordings. The family's effort goes into Petits Pas. Kleine Stapjes and
Little Steps stay in the repository as **stubs**: they keep building, passing their tests and being
published with the games they have, and they show that one engine serves several apps
([ADR 0008](0008-one-flavor-per-app.md)).

Until this ADR is changed, make no new games, ports, rewrites, pictures or recordings for either
app. When a bundled game may not be published, because its text matches a third-party source for
example, remove it from the stub instead of rewriting it. Rejected: porting every Petits Pas change,
which costs the most and serves no child today, and deleting both apps, which would lose the proof
that the engine is not tied to French.

## Consequences

- A rewrite in Petits Pas does not reach the stubs. Their games with the same ID may differ from it.
- `ecrire-et-decouper-les-fractions` and `partager-et-comparer-les-parts` were removed from both
  stubs, with their archived revisions and recordings
  ([content provenance](../content-provenance.md)). A saved place or score in them no longer shows.
- Shared engine changes still have to work in both apps. A new on-screen string still needs its Dutch
  and English text, because a missing one fails the tests. It gets no recording.
