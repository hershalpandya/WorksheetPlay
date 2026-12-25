---
status: accepted
---

# Keep golden screenshots and audio recordings out of git

The repository is about 1.5 GB and grows with every design change. Golden screenshots are 129 MB
now and 1,230 MB in the history; audio is 247 MB now and 265 MB in the history. Neither will be
stored in git any more, and CI must still check both.
[Issue #335](https://github.com/hershalpandya/WorksheetPlay/issues/335)

This amends [ADR 0003](0003-jvm-screenshot-tests.md), which keeps golden images in git. What its
tests cover does not change. It also amends [ADR 0010](0010-publish-signed-apks.md), which retains
only APK releases: the recordings release is kept too.

## Goldens

How they are stored depends on one measurement: whether every golden rendered on macOS and on the
Linux CI runner has identical decoded pixels. ADR 0003's comparison allows a small colour
tolerance; a fingerprint does not.

- **All identical:** git keeps one fingerprint (SHA-256 of the decoded pixels) per screenshot, and
  each render is verified against the fingerprints in the same branch, so `main` never decides
  whether a branch passes. CI keeps the pictures temporarily, to show what changed.
- **Any difference:** keep Roborazzi's image comparison. Each golden set is stored in GitHub
  Releases, and a lock file in the branch names the set it uses.

**Result:** all identical, so git keeps fingerprints. On 25 December 2026 all 177 goldens were recorded
twice on the maintainer's Intel Mac and twice on the `ubuntu-24.04` runner
([run](https://github.com/hershalpandya/WorksheetPlay/actions/runs/51815582566)); every pixel matched. Both
machines are x86-64. An Apple Silicon Mac has not been measured.

## Recordings

The audio masters go in GitHub Releases of this repository: one bundle per game and one for shared
sounds. A bundle's file name contains its fingerprint, and a bundle is never overwritten or
deleted, so older commits still build. The one exception is a recording whose text must be withdrawn
([content provenance](../content-provenance.md#later-rewrites)): the owner decides whether to delete
its bundle, and older commits that name it then no longer build with audio. A lock file in git lists each bundle and its SHA-256; the
text manifest and approval records stay in git too. The release is a pre-release whose tag does not
start with `v`, so versioned releases and release notes ignore it. It is kept alongside the APK
releases of [ADR 0010](0010-publish-signed-apks.md).

## What stays

App images stay in git: 36 MB now, 37 MB over the whole history. The existing git history is not
rewritten, because that changes commit IDs and breaks open branches; it needs its own approval.

## Rejected

- **Git LFS:** the [free allowance](https://docs.github.com/en/billing/reference/product-usage-included)
  is 10 GB of downloads a month and
  [CI counts towards it](https://docs.github.com/billing/managing-billing-for-git-large-file-storage/about-billing-for-git-large-file-storage).
  That is about 25 full copies, and the main workflow ran 753 times in a month.
- **Lossless WebP goldens in git:** half the size with identical pixels in a sample, but the history
  would keep growing.

## Consequences

- A build that needs audio first has to download it, so it needs a network connection whenever
  a bundle is new or changed. Worktrees share one download folder per computer, and CI caches the
  bundles.
- A new game uploads its bundle before its pull request.
- A release holds up to 1,000 files. A second release is added when the first gets close.
- The history stays at its present size until a rewrite is approved.
