# Content provenance

This note records where the bundled game content comes from. It is for the maintainer and for
anyone who checks the rights before a public release. It is not legal advice. A short review by a
lawyer before the first public release is advised and is still open.

No photograph or scan of a real worksheet is tracked in this repository, and none was ever
committed. The two images in `docs/samples/parent-handoff/` are invented examples. Real worksheet
photos stay in the parent's private folder. The links below come from pull request text, docs and
the game files, because the private source reviews are not in the repo.

Pictures are Gemini-generated clay art, code-drawn diagrams and OpenMoji symbols (CC BY-SA 4.0).
Read-aloud audio is Gemini-generated. Game text was written with Gemini, Codex and Claude Code.
[Third-party notices](third-party-notices.md) give the terms.

| Content                                                                                                                                                                                       | Where it comes from                                                                                                                           | Status                                                                      |
| --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------- |
| Petits Pas fractions: `les-fractions-autour-de-moi`, `ecrire-et-decouper-les-fractions`, `partager-et-comparer-les-parts`, `l-atelier-des-fractions`                                          | Built from five photographed worksheet pages (pull request 86).                                                                               | **Open.** To be rewritten with new questions through the create-game skill. |
| Kleine Stapjes and Little Steps fractions (same four ids)                                                                                                                                     | Ports of the Petits Pas games (pull request 192).                                                                                             | **Open.** Rewritten together with the Petits Pas games.                     |
| Petits Pas conjugation: `conjugaison-1-le-present`, `conjugaison-2-le-futur`, `conjugaison-3-le-passe-compose`, `conjugaison-4-retrouve-l-infinitif`, `conjugaison-5-hier-aujourd-hui-demain` | Drafted from the family's conjugation tables. Verb tables are facts of the language, not creative expression.                                 | Low risk. Kept, not rewritten.                                              |
| Petits Pas `le-present-1-qui-parle` to `le-present-6-prendre-vouloir-voir`                                                                                                                    | Invented, using web research (issue 219).                                                                                                     | Original.                                                                   |
| Petits Pas `sens-figure-mots`, `sens-figure-decouvrir`, `sens-figure-expressions-1`, `sens-figure-expressions-2`, `sens-figure-je-me-teste`                                                   | Rewritten from a workbook page, with web references (pull request 196: "rewritten, not copied").                                              | Rewritten. Archived revisions are an open item.                             |
| Petits Pas `les-mots-de-meme-sens`                                                                                                                                                            | A synthetic worksheet (issue 5, pull request 12). `docs/p3-synonyms-worksheet.md` is that made-up sheet, despite its "Transcription" wording. | Original.                                                                   |
| Planet games in all three apps: `les-planetes`, `les-syllabes-des-planetes`, `qui-suis-je-dans-le-systeme-solaire`                                                                            | Researched topic. There is no worksheet (issue 96). The Kleine Stapjes and Little Steps games are ports.                                      | Original.                                                                   |
| Petits Pas `multiplication-1-des-assiettes` to `multiplication-9-problemes-sans-images`, `les-nombres-a-ranger`, `compter-les-etoiles`                                                        | No source is recorded. We believe they are invented.                                                                                          | Unverified. Believed original.                                              |
| Kleine Stapjes `splitsen-en-optellen-tot-10`, `tel-en-koppel`; Little Steps `tens-and-ones`, `opposite-words`                                                                                 | Starter games. No source is recorded. We believe they are invented.                                                                           | Unverified. Believed original.                                              |

## Open items

- Rewrite the four fractions games in all three apps. When the rewrite lands, remove the archived
  fractions revisions from the `game-archives` folder of each app. A child who is partway through a
  fractions game restarts it. No derived text then stays in the APK.
- During that rewrite, check whether the archived `sens-figure-*` revisions copy the workbook. They
  predate pull request 196. If they do, remove them under the same rule.
- Confirm the sources of the multiplication, sorting and starter games, or say they are invented.
- Get a short lawyer review before the first public release.

## Keeping it clean

Publish only original or rewritten content. Keep worksheet photos, scans and transcriptions of real
worksheets in the private folder, never in the repo. The create-game skill and
[private worksheet drafts](worksheet-drafts.md) say the same: keep raw worksheets private and publish
only original or releasable game content.
