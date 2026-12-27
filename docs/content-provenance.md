# Content provenance

This note records where the bundled game content comes from. It is for the maintainer and for
anyone who checks the rights before a public release. It is not legal advice. A short review by a
lawyer before the first public release is advised and is still open.

No photograph or scan of a real worksheet is tracked in this repository, and none was ever
committed. The two images in `docs/samples/parent-handoff/` are invented examples. Real worksheet
photos stay in the parent's private folder. In December 2026 every game and archived revision was
compared with the private source pages and source reviews. A form **matches** a source item when it
keeps its wording, sentence pattern, numbers, word list or context; bare verb paradigms do not count.

Pictures are Gemini-generated clay art, code-drawn diagrams, and OpenMoji symbols and counting pictures (CC BY-SA 4.0).
Read-aloud audio is Gemini-generated. Game text was written with Gemini, Codex and Claude Code.
[Third-party notices](third-party-notices.md) give the terms.

Only Petits Pas ships now. Kleine Stapjes and Little Steps are retired
([ADR 0018](adr/0018-retire-the-dutch-and-english-apps.md)): the rows that name them record where
their games came from, and those games remain in git history and in earlier releases.

| Content                                                                                                                                           | Where it comes from                                                                                                                                                   | Status                                                                                                                                                         |
| ------------------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Petits Pas `sens-figure-mots`, `sens-figure-decouvrir`, `sens-figure-expressions-1`, `sens-figure-expressions-2`, `sens-figure-je-me-teste`       | A workbook page plus web lessons (pull request 196). Several sentences and exercise items match the page.                                                             | Rewritten (issue 190); archived revisions removed. The common idioms stay (see below).                                                                         |
| Petits Pas `ecrire-et-decouper-les-fractions`, `partager-et-comparer-les-parts`                                                                   | Photographed worksheet pages (pull request 86). Several questions followed the pages, such as the halving chain.                                                      | Rewritten (issue 190); archived revisions removed. The ports in Kleine Stapjes and Little Steps were removed ([ADR 0015](adr/0015-keep-two-apps-as-stubs.md)). |
| Little Steps `opposite-words`                                                                                                                     | Starter game. Its hints reused example sentences from an NCERT textbook.                                                                                              | Rewritten. Hints rewritten (issue 190); archived revisions removed. Retired.                                                                                   |
| `les-fractions-autour-de-moi`, `l-atelier-des-fractions`, formerly in all three apps                                                              | Photographed worksheet pages (pull request 86). Those pages are no longer on disk, so they cannot be compared. The questions read as original.                        | Kept. Unverifiable.                                                                                                                                            |
| Petits Pas `conjugaison-1-le-present` to `conjugaison-5-hier-aujourd-hui-demain`, `le-present-1-qui-parle` to `le-present-6-prendre-vouloir-voir` | Verb tables from a grammar book, and web research (issue 219). The games share only verb paradigms, which are facts of the language.                                  | Original.                                                                                                                                                      |
| Petits Pas `les-mots-de-meme-sens`                                                                                                                | A synthetic worksheet (issue 5, pull request 12). `docs/p3-synonyms-worksheet.md` is that made-up sheet, despite its "Transcription" wording.                         | Original.                                                                                                                                                      |
| Planet games, formerly in all three apps: `les-planetes`, `les-syllabes-des-planetes`, `qui-suis-je-dans-le-systeme-solaire`                      | Researched topic (issue 96). The Kleine Stapjes and Little Steps games are ports.                                                                                     | Original.                                                                                                                                                      |
| Petits Pas `multiplication-1-des-assiettes` to `multiplication-9-problemes-sans-images`, `les-nombres-a-ranger`, `compter-les-etoiles`            | Researched topics; their source reviews name no worksheet.                                                                                                            | Original.                                                                                                                                                      |
| Petits Pas `heure-1-les-deux-aiguilles` to `heure-8-l-heure-dans-la-journee`                                                                      | Researched topic: the FWB mathematics référentiel and the French cycle 2 programme, plus didactics papers. No worksheet was used. The clocks are code-drawn diagrams. | Original.                                                                                                                                                      |
| Petits Pas `genre-1-un-ou-une` to `genre-5-tout-au-feminin`                                                                                       | Researched topic: the FWB French référentiel, the OQLF's grammar pages and the TLFi dictionary for genders. No worksheet was used.                                    | Original.                                                                                                                                                      |
| Petits Pas `nombres-1-plus-petit-plus-grand` to `nombres-6-les-suites`                                                                            | Researched topic: the FWB mathematics référentiel and French primary-school guidance. No worksheet was used. The pictures are code-drawn diagrams.                    | Original.                                                                                                                                                      |
| Petits Pas `sons-1-le-premier-son` to `sons-5-les-petits-mots`                                                                                    | Researched topic: the FWB French référentiel and French-language reading guidance. No worksheet was used. The word pictures are composed from OpenMoji drawings.      | Original.                                                                                                                                                      |
| Kleine Stapjes `splitsen-en-optellen-tot-10`, `tel-en-koppel`; Little Steps `tens-and-ones`                                                       | Starter games, researched or drawn from an original family worksheet.                                                                                                 | Original. Retired.                                                                                                                                             |

## Idioms

An idiom such as « avoir la tête dans les nuages » is common language, not a page's own text. The
maintainer decided on 22 December 2026 that games may teach the same idioms as a source page. The
sentences around them, the way they are tested and the way they are presented must be original.

## Later rewrites

Rewrite any game found to match a source through the create-game skill (_Rewrite from photos_), and
remove its archived revisions from the app's `game-archives` folder in the same change. A child who
is partway through that game restarts it, and no matching text stays in the APK.

## Open items

- Get a short lawyer review before the first public release.

## Keeping it clean

Publish only original or rewritten content. Keep worksheet photos, scans and transcriptions of real
worksheets in the private folder, never in the repo. The create-game skill and
[private worksheet drafts](worksheet-drafts.md) say the same: keep raw worksheets private and publish
only original or releasable game content.
