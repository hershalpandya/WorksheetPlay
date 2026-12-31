---
name: improve-app-ui-design
description: Audit and improve Petits Pas app UI design by dispatching parallel subagents with Anthropic, Google Gemini, and OpenAI design skills, synthesizing one coherent report, then handing off to pickup-issue and waiting for Go. Use when asked to review, critique, polish, or improve the app's UI, layout, visual hierarchy, or UX.
---

# Improve app UI design

Combine independent UI critiques from the three pinned major-lab skills in `skills-lock.json` into one coherent design report for Petits Pas, then implement the approved changes through [`pickup-issue`](../pickup-issue/SKILL.md) after **Go**.

**Subagents are required.** If you cannot start them, stop and say so: running all three lenses in one context loses independence.

**Read-only until Go.** Capture visual evidence and produce the composite report first; change no app code, assets, or screenshots until `pickup-issue` receives **Go**.

## 1. Gather evidence

Identify the target screen(s) or flow (default: the main Petits Pas screens: profiles, catalogue, game round, sound/settings, and parent space).

Capture fresh visual evidence of the current UI:

- Run the JVM screenshot suite (`uv run --locked python scripts/screenshots.py verify`) and collect the rendered images from `app/build/outputs/screenshots/` (shrink copies with `sips -Z 1000` into a scratch folder before viewing).
- When the target flow is not covered by JVM screenshots, capture silent emulator screenshots as in [`testing`](../testing/SKILL.md#2-the-emulator).

Note the relevant UI source files under `app/src/main/java/be/hershalpandya/appforkids/` (such as `Look.java`, `Views.java`, `BoardChrome.java`, `CatalogueScreens.java`, `GameScreens.java`, `ProfileScreens.java`, `SoundScreen.java`) and `app/src/main/res/`.

_Done when_ every target screen or step has a fresh, inspected screenshot and its backing Java/resource files are listed.

## 2. Dispatch lab reviews in parallel

Spawn one fresh **Medium**-tier subagent per row in parallel (see [`orchestrate`](../orchestrate/SKILL.md#3-delegate) for exact model selection). Give each subagent: the target scope, the screenshot paths, the backing source file list, the Petits Pas context below, and the exact skill file to read (subagents cannot invoke every skill directly).

| ID  | Lab           | Skill file                                                                                                    | Focus                                                                                                                                    |
| --- | ------------- | ------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------- |
| A   | Anthropic     | [`frontend-design`](../frontend-design/SKILL.md)                                                              | Subject-grounded aesthetic direction for young children, typography, visual hierarchy, motion restraint, and removing templated defaults |
| G   | Google Gemini | [`gemini-frontend-design`](../gemini-frontend-design/SKILL.md)                                                | Color and contrast discipline (WCAG AA 4.5:1), typography scale, proportion, clay-art integration, and visual craft                      |
| O   | OpenAI        | [`audit`](../audit/SKILL.md) and [`design-audit-framework.md`](../audit/references/design-audit-framework.md) | Step-by-step screenshot-first UX, layout, and accessibility audit with explicit evidence limits                                          |

Include this **Petits Pas context** in every subagent brief:

- **Stack:** native Android app in Java using programmatic Android Views (`androidx.core:core`, custom Canvas views, `res/values/`, `dp`/`sp` units). Translate any web/CSS token or layout guidance into Android Views, `Look.java`, `Views.java`, and resources.
- **Audience & form factor:** Belgian French primary-school children (P1–P6, ages 6–12) on a landscape tablet (2000×1200 at 240 dpi, 1333×800 dp).
- **Invariants:** offline-only; shared clay art aesthetic (`app/src/main/assets/art/`); bundled read-aloud clips with `🔊` beside text and buttons (outside the button); no children's private data.
- **Constraints:** read-only, no network calls, no Figma boards, no external image generation. In `audit`, use the supplied Petits Pas screenshots instead of browser capture and skip Codex plugin-router links (`$index`, `$user-context`, `$critical-overrides`).
- **Output format:** findings tagged `<ID>-1`, `<ID>-2`, … with severity (`P0`/`P1`/`P2`), screen/screenshot name, `file:line`, concrete problem observed, smallest Petits Pas change, and evidence limits.

_Done when_ all three reports are returned. Name any missing review in the composite report rather than assuming it clean.

## 3. Synthesize one coherent report

Treat subagent findings as leads, not facts. Verify each finding against the screenshots and code yourself:

1. **Merge & deduplicate** findings that share a root cause, keeping every source ID (for example `A-2, G-1, O-3`).
2. **Resolve conflicts** explicitly in favor of child usability, WCAG AA legibility, and Petits Pas's clay-art and read-aloud invariants.
3. **Filter** out suggestions that assume web CSS, Jetpack Compose, Figma, or paid image generation, listing dropped items briefly with the reason.
4. **Structure the composite report** with:
   - **Overall verdict** (2–3 sentences) and the screenshots inspected.
   - **Proposed changes** ranked by child impact, each with merged IDs, screen, `file:line`, problem, and concrete Android View change.
   - **Decisions for the parent** (any change to agreed visual identity, ADRs, or copy) with options and a recommended default.
   - **Dropped / out of scope** items and **evidence limits** (what screenshots alone cannot check, such as real touch, Samsung floating keyboard, and Android 12 200% font scale).

_Done when_ every finding ID from all three subagent reports appears once (either in Proposed changes, Decisions, or Dropped) and the report reads as one unified design plan.

## 4. Hand off to `pickup-issue` and wait for Go

Present the composite report to the user and immediately invoke [`pickup-issue`](../pickup-issue/SKILL.md) (which follows [`orchestrate`](../orchestrate/SKILL.md) Kickoff) with the report as the implementation request:

1. Follow `pickup-issue` **Kickoff**: surface any open design decisions with recommended defaults, ask whether to link or create a GitHub issue if none was provided, and show the delegation plan (tasks, tiers, parallel work, and stops).
2. **Wait for Go.** Change nothing in the repository until the user replies **Go** (or gives explicit instructions on which changes to apply).
3. After **Go**, complete implementation, screenshot updates (`scripts/screenshots.py verify` / `record`), [`testing`](../testing/SKILL.md) gates, `code-review`, PR, CI, merge, and cleanup through `pickup-issue`.

_Done when_ the composite report and `pickup-issue` kickoff plan are presented and waiting for **Go** (or, after Go, the `pickup-issue` run finishes).
