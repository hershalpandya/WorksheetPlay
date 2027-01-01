# Shared pâte-à-modeler pictures

Every app has one look, **Pâte à modeler**
([ADR 0009](adr/0009-retire-selectable-looks.md)): its colours, button shape and modelling-clay
pictures — the backdrop, snail in four moods, counting star, three sorting baskets, four subject
medallions, and each game's card picture. This keeps the app's picture style consistent across the
catalogue and games.

The shared pictures live in `app/src/main/assets/art/argile`; game-card pictures live in
`app/src/main/assets/art/games`. They are drawn with Gemini by `scripts/game_art.py`, reviewed and
bundled in the APK as WebP files. The app never calls Gemini and works offline. The script sends
only a short English description of each picture, never names, worksheets or profiles.

## Where pictures appear

| Picture                                                                                                          | Where                                                                   | Rule                                                                                                                                                                                                                                                                                       |
| ---------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| `argile/backdrop.webp`                                                                                           | Behind every screen, fixed while the page scrolls                       | Calm centre; decoration only at the edges and bottom; softly veiled during rounds (A5)                                                                                                                                                                                                     |
| `argile/backdrop-studio.webp`                                                                                    | Behind upper-primary games (P4–P6 / Leerjaar 4–6)                       | Calmer, grown-up clay desk aesthetic for older children; decoration only at the edges                                                                                                                                                                                                      |
| `argile/backdrop-carnet.webp`                                                                                    | Behind the `Carnet de découvertes` screen                               | Warm notebook page texture; decoration only at the edges and corners                                                                                                                                                                                                                       |
| `argile/emblem-finish-flower.webp`                                                                               | On the final stone of the snail's trail before the round ends           | Decorative, non-animated; replaced by the snail when `done == steps`                                                                                                                                                                                                                       |
| `argile/emblem-wreath.webp`                                                                                      | Behind the proud snail on the completion screen (wide screens)          | Calm clay laurel wreath; decorative, non-flashing                                                                                                                                                                                                                                          |
| `argile/emblem-ribbon.webp`                                                                                      | On completed keepsake badges / carnet accents                           | Decorative clay ribbon; never announces unearnt rewards or unlock ratios                                                                                                                                                                                                                   |
| `argile/stamp-*.webp` (16 stamps)                                                                                | In the `Carnet de découvertes` for already-completed games              | One stamp per topic/subject mapping in `Stamps.java` (`counting`, `numbers`, `addition`, `multiplication`, `fractions`, `time`, `mathematics`, `sounds-letters`, `syllables`, `synonyms`, `conjugation`, `singular-plural`, `masculine-feminine`, `language`, `solar-system`, `discovery`) |
| `argile/mascot.webp`                                                                                             | Beside the app name, instructions and trail                             | Decorative and hidden from TalkBack                                                                                                                                                                                                                                                        |
| `argile/mascot-cheer.webp`                                                                                       | With a right answer                                                     | One silent hop and wiggle under 1 s, drawn in code; still when animations are off; no prize announcement                                                                                                                                                                                   |
| `argile/mascot-curious.webp`                                                                                     | On retry hint cards                                                     | Calm, curious pose; hidden on cramped screens                                                                                                                                                                                                                                              |
| `argile/mascot-proud.webp`                                                                                       | On game completion and story endings                                    | Warm celebratory pose; one silent hop on fresh finish                                                                                                                                                                                                                                      |
| `argile/star.webp`                                                                                               | In place of each `★` in a counting row                                  | Simple, no face; the row keeps its accessible name                                                                                                                                                                                                                                         |
| `argile/basket-wicker.webp`, `basket-terracotta.webp`, `basket-mint.webp`                                        | Above sorting board basket tiles (when no custom basket picture is set) | Cycles by basket index; decorative                                                                                                                                                                                                                                                         |
| `argile/medallion-all.webp`, `medallion-mathematics.webp`, `medallion-language.webp`, `medallion-discovery.webp` | On tablet catalogue subject filter pills                                | 32 dp medallion on a soft disc; omitted on phones so filter pills fit one row                                                                                                                                                                                                              |
| `games/<game id>.webp`                                                                                           | On the game's card, on its subject's colour                             | Shows the activity, never an answer                                                                                                                                                                                                                                                        |

A `visualRows` entry that starts with `Verbe :` appears as plain text below the prompt.
A row made only of `★` and spaces shows the shared clay stars. Other rows show their characters
as large text for counting objects. A question with no rows, pictures or diagrams has no visual card.
A game without a card picture shows its subject's symbol until its picture is approved.

## Draw and approve pictures

Set up your [Gemini API key](customize-your-own-app.md#set-up-a-gemini-api-key). Image generation
uses `gemini-nano-banana-3` on the **Paid tier** (Google does not offer Nano Banana models on the
Free tier), requesting native transparent backgrounds (`background: TRANSPARENT`) at `1K` for
sprites, stars, cards and planets (`2K` opaque for backdrops), and requires `--max-budget-usd` (or
`GEMINI_MAX_BUDGET_USD`).

For non-urgent sets, prefer the **Batch API** (50% off Standard — $0.0168 per 1K image):

```sh
uv run --locked scripts/game_art.py batch-submit --cards --max-budget-usd "$budget" --out "$review"
uv run --locked scripts/game_art.py batch-collect "$review"
```

Pass `--planets`, `--look argile`, `--clay-sprites`, `--keepsake-assets`, or `--spec <pictures.json>`
to `batch-submit` for other sets. To draw individual shared clay sprites or keepsake assets
sequentially, run
`uv run --locked scripts/game_art.py clay-sprites --only <name> --out "$review" --max-budget-usd "$budget"`
or
`uv run --locked scripts/game_art.py keepsake-assets --only <name> --out "$review" --max-budget-usd "$budget"`.
For immediate previews, draw sequentially with live calls paced from
<https://aistudio.google.com/docs/rate-limits#current-rate-limits>:

```sh
uv run --locked scripts/game_art.py cards --max-budget-usd "$budget" --out "$review"
```

The review folder stays outside the checkout. Open each WebP and check that it reads clearly at the
card's 176 dp tablet size, has no writing or answer, and uses the clay palette. Approve the reviewed
set into the APK with:

```sh
uv run --locked scripts/game_art.py approve "$review"
```

This copies the pictures and records their exact prompts, model and SHA-256 in
`assets/art/manifest.json`. To redraw a shared picture, run `game_art.py look argile --asset <name>`;
the approved output goes in the `argile` directory.

## Solar-system pictures

`game_art.py planets --rpm "$rpm" --out "$review"` draws the Sun, the eight planets and a solar-system diagram
into `planets/`. Unlike the pastel cards, they keep each body's true colours, because the games ask
children to recognise Mars by its red and Neptune by its deep blue. Uranus is drawn without rings so
it cannot be mistaken for Saturn. The diagram shows the order from the Sun and the relative sizes.

## Code-drawn diagrams

Pictures a question measures or counts from, such as equal parts, a clock, a ruler, blocks to
count or the planets in order, are drawn by a short program run by `scripts/diagram.py` instead of
Gemini. `game_art.py approve` bundles them into `diagrams/` and commits each program to
`app/src/main/diagrams/`. See [code-drawn diagrams](diagrams.md).

## Checks

`scripts/game_art.py check` runs in every Android build. It fails if a bundled picture is missing
from the manifest, differs from its approved bytes, or if any shared picture is missing, and if a
code-drawn picture's program is missing or differs from its approved hash. Release and
coverage builds bundle only checked pictures.
