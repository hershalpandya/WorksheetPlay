<!-- Raw subagent report from the 2026-12-12 architecture review (skills follow-up). Kept as evidence; the curated conclusions are in ../findings.html. Claims here were not all re-verified. -->

# Local agent skills vs the architecture review (planning only)

References to the former worksheet authoring skill describe the workflow before create-game.

Skills live in `.agents/skills/<name>/` and are symlinked from `.claude/skills/`. Line numbers below are in each skill's `SKILL.md` unless stated. Read-only review; no repo file was edited.

Reading key: **Stale today** = already wrong. **Stale if** = goes wrong when a named recommendation or ADR lands. **Add** = what a future plan must put in the skill.

## 0. Cross-cutting findings

1. **The review's biggest ripple on skills is clip addressing.** the former worksheet authoring skill tells the agent to "record … exact texts, keys and approval status" (l.71) and to "reuse an approved clip where the text matches" (`docs/game-mechanics.md:30`). Both are hand-run policies over `game-<id>-prompt-1` style keys (`docs/read-aloud.md:198`). Content-addressed audio (text, language, voice) turns this into a lookup the tooling does. After that the skill should say less, not more.
2. **One thing is stale today: "all four looks" (the former worksheet authoring skill l.75).** ADR 0009 retired selectable looks. The same line promises "each look shows its own star picture". `diagram-review.md:23` ("Pâte à modeler pictures") is fine. Fix the l.75 wording regardless of the review.
3. **Data duplicated into skills.** the former worksheet authoring skill l.30-34 is a table of app, review skill, level guidance and curriculum. `config/apps.json` routes already carry `reviewRequirements` (e.g. `"french-language-review"`, `config/apps.json:52`), and `scripts/worksheet_intake.py:137` returns them. `docs/add-an-app.md:67-68` also requires adding a row to the table by hand. That is a third copy of the same fact.
4. **Policy enforced only in prose.** the former worksheet authoring skill l.46-51 requires "three forms" per question ("the draft is done when…"). `scripts/game_format.py:233` only caps at 2 and does not enforce a minimum. The skill is the only enforcement, which is fragile (see §1).
5. **Missing skill:** none is clearly called for yet. See §9.

## 1. the former worksheet authoring skill (SKILL.md, diagram-review.md, agents/openai.yaml)

It assumes today's code in these places.

| Skill line        | Relies on                                                                                                                                                                                            |
| ----------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 15-26             | `scripts/worksheet_intake.py` JSON contract (`ok`, `profile`, `grade`, `route`, `reviewRequirements`); `config/apps.json` routes                                                                     |
| 30-34             | Three hard-coded apps, three review skills, three guidance docs                                                                                                                                      |
| 44                | `worksheet_drafts.py create/revise`, generated answer key, schema 2, `## Grade guidance` required by the draft command                                                                               |
| 46-51             | "Two `variations`", "two `pairVariations`", "three forms", `questionOrder:"shuffled"`. Cap of 2 is in `GameDefinition.java:162,271`, `ExerciseProgress.java:171`, `game_format.py:233` (findings Q1) |
| 57                | Release validation refuses "answer always the same position"; `scripts/diagram.py verify`; `scripts/game_art.py`                                                                                     |
| 71                | Clip keys and approvals recorded per prompt/choice/feedback (`docs/parent-handoff.md:42`)                                                                                                            |
| 75                | `scripts/game_art.py card`, "all four looks" (stale today)                                                                                                                                           |
| 79-88             | `test-devices.sh locked`, `preview-worksheet.sh --review --snapshot --build`, in-app catalogue filter checks, "no-match recovery", resume at the instructions screen, correction = new revision      |
| diagram-review.md | `scripts/diagram.py verify`, `ASKS`/`YEAR`/`ANSWER`, 230 dp, digits-or-symbols labels                                                                                                                |

### What goes stale, and the change

- **Variation cap from one constant (rec. Q1).**
  - _Stale if:_ the cap becomes N, or is read from the schema version. l.48-51 and `game-mechanics.md:30` hard-code "two", "three forms" and the "3× target".
  - _Add:_ replace the literals with "the game format's variation limit (see `scripts/game_format.py`)". Better, give `worksheet_drafts.py` a `--require-forms` or a "forms per question" check so "draft is done when every question has its three forms" is verified by the tool, not by the agent.
  - Also add one line on the cost: each extra variation multiplies audio clips, so it feeds Gemini spend (`gemini-calls`). This is the review's own warning in Q1.
- **Clip addressing and content-addressed audio (rec. Q2/Q4/Q5/Q9).**
  - _Stale if:_ keys become hashes, or one module maps text to key.
  - l.71 should say "run the clip lookup, which lists texts already recorded for this language and voice; record only new texts". It should no longer say "record exact texts, keys".
  - The approval record (provider, model, voice as data) changes what "approved clip" means in `parent-handoff.md`. The skill needs only a pointer.
  - Any hand-listing of key forms in the skill must stay out. None is there today; keep it that way.
- **Catalogue module with narrowing filters (rec. Q7).**
  - _Stale if:_ narrowing filters land. l.86 says "exercise applicable year, subject and topic filters, clear filters and check no-match recovery". Under "never show a zero-game combination, always offer All", a no-match state should be unreachable.
  - _Add:_ "pick a facet; every other facet's options are narrowed; the draft's own year/subject/topic appears; All is always present". Keep the "same-ID draft replaces the bundled game" check.
- **Suggest, don't lock (rec. Q8).**
  - _Stale if:_ game JSON gains a prerequisites or suggested-order field. The skill's intake has no step for it.
  - _Add:_ one intake question, "does this worksheet belong to a series?", with default "no suggested order". The skill must not invent a lock. Per the review, a lock is an off-by-default parent setting, so the draft must never depend on one.
- **Versioned progress store (rec. Q3) and ADR 0007.**
  - _Stale if:_ ADR 0007 is revisited ("keep old best visible"). l.59-60 says a correction increments the revision. Today that silently replaces the child's best score (`LocalData.java:414-417`, "Ancienne version terminée"), and the skill never warns the parent.
  - _Add now, independent of the review:_ "tell the parent a revision resets that game's best score" at the correction handoff (l.88). Revise if ADR 0007 changes.
  - A schema version in saved progress means preview checks (l.86 "reopen at its instructions screen", resume with saved variation choices, `game-mechanics.md:30`) should also be run on an upgraded install. That belongs in `testing`, not here.
- **Split MainActivity / play session.** The skill drives the app only through UI and `preview-worksheet.sh`, so it is insulated. No change. This is a good locality sign.
- **Provider ports (rec. Q10/Q11).**
  - _Stale if:_ scripts gain `--provider`. l.75 and l.57 name `scripts/game_art.py`; the Gemini model strings sit in `gemini-calls`, not here, which is correct.
  - _Add:_ nothing until a second provider exists. Then a half-line "image provider per the app's provider policy". Do not copy provider names into this skill.
- **Per-language capability record (rec. Q9) and Hindi/Arabic.**
  - Intake routes are keyed by source language fr/nl/en. A Hindi or Arabic app needs a new route, a review skill and guidance (`add-an-app.md:67`).
  - _Stale if:_ hi/ar lands. Code-drawn diagrams (l.57) use digit labels and left-to-right layout; the diagram review (`diagram-review.md:11-21`) has no direction or digit-set check.
  - _Add:_ a "script, direction, digits" line to the diagram review only when an RTL app is planned.
- **The app/skill table (§0.3).**
  - Deletion test: delete l.30-34's skill-name and guidance-path columns and have intake print them. The skill then says "use the review skills and guidance intake returned".
  - Keep the curriculum column, since it is human judgement about sources. Move it to the per-language capability record or `docs/*-level-guidance.md`, one place.
  - This removes the manual third copy that `add-an-app.md:67-68` demands.
- **l.57 "release validation refuses a game whose answer is always the same choice".** This repeats a validator's behaviour. Keep only "vary the answer position; the validator will refuse otherwise". It is cheap duplication, low priority.

Overall the skill is the largest in the repo (90 lines). Most of its value is a workflow order (intake, review, language review, presentation, emulator, approval) that does not live in code. Keep it, but it should shrink as validators take over rules (forms count, answer position, clip reuse).

## 2. `testing`

Assumes:

- Gate 1 commands from `.husky/pre-commit`: `npm run lint:python`, `lint:java`, `typecheck`, `test`, `lint:android` (l.14).
- l.30 Petits Pas only: `:app:assemblePetitsPasCoverage`, APK path `app/build/outputs/apk/petitsPas/coverage/app-petitsPas-coverage.apk`, `APPFORKIDS_APP=petits-pas`, `installed_suites.py --seed 11` (l.35).
- l.38 "saved progress across restarts"; l.58 trust list; l.60 "layout … alongside the JVM screenshots"; l.62 "audio starting, stopping and choosing the right clip, through media state".
- ADR 0003 (JVM screenshots, Petits Pas only; `add-an-app.md` "Testing and preview limits": JVM tests drive Petits Pas in French, one golden set).

What goes stale:

- **Versioned progress store.**
  - _Add:_ a gate-2 step "migration check". Install the previous release APK (`--previous-apk` is already in `developing.md`), create synthetic profile and results, install the new build in place with `adb install -r`, and confirm results, saved place and chosen variations survive. Today l.58 and l.64 only say "saved progress across restarts" and "in-place updates". That does not cover a format change.
  - Pair it with a JVM migration test for the stored JSON. This is the review's "tested migration from today's format".
  - Add "Android backup / device transfer" as a tablet-only or never-tested item per ADR 0001 and issue #32 (still true; ADR 0001 stands).
- **Split MainActivity and the explicit prefs file.**
  - Tests that read `MainActivity.xml` by name (check `scripts/*suite*.py`, `review_regression.py`) would break.
  - _Add:_ a line that the prefs file name is part of the contract (`adb shell run-as … ls shared_prefs`), asserted by one test. The skill itself needs no code names.
- **Play Asset Delivery (rec. Q4/Q6).**
  - _Stale if:_ audio moves to asset packs. l.30 builds a plain coverage APK; l.62 and l.58 assume bundled audio and "bundled catalogue, art, looks and audio files".
  - _Add:_ emulator step for a bundle/pack install (`bundletool` install-multiple or an internal-test-track-style local install), the silent-fallback check (pack missing means a game still plays and text stays), and an airplane-mode first-run check.
  - Also list on-demand pack delivery as an extra gate-2 item and "Play-delivered install" as a tablet or parent-only check beside the family-signed APK line (l.74).
- **Online audio (the one accepted exception).** If INTERNET is ever added, the skill's offline checks ("offline behaviour, airplane mode on", l.58 and l.10) must also assert the manifest permission list. The review's "CI test pinning the permission list" is a new deterministic check for gate 1, not a skill rule.
- **Language/RTL and non-Petits-Pas apps.**
  - l.30 and l.35 hard-code Petits Pas. The skill says "build the coverage build of each app the change touches" but the sample command is French only. Second-app testing is a known gap (`add-an-app.md` table, "Screenshot tests and goldens for every app").
  - _Add when recommended:_ a per-app invocation in one table, or better a `scripts/test-devices.sh app <id>` command that prints it, which deletes the duplication from the skill.
  - Force-RTL screenshot test goes in gate 1 beside l.14's "screenshot tests", only when an RTL app exists.
- **Catalogue module, play-session module, split of `LocalData`.** These produce JVM-testable units, so gate 1 gains weight and gate 2 should shrink. The skill should say "prefer a JVM unit test of the module; use the emulator only for wiring". That is a deliberate nudge toward the review's "Play session out of MainActivity: testable without an Activity".
- **Provider ports and budget ledger (Python).** The `test` step covers Python suites; add a dry-run mode (review: "dry-run mode") so tests never call a provider. No skill change until the ledger exists.

Deletion test: the skill is mostly workflow and device-lore (trust list, tablet-only list). That knowledge does not live in code, so it stays. The Petits-Pas-specific command line (l.35) belongs in a script (`test-devices.sh`) and should be deleted from the skill once the script exists.

## 3. `gemini-calls`

Assumes:

- `GEMINI_LIMITS` and `LIMITS_READ_ON` in `scripts/gemini_limits.py` (l.12); 60% of RPM and 90% of RPD defaults; `gemini_limits.seed_usage`; the Tier 1 limits and prices in prose (l.16, l.24: "about $1.00 and $1.50 per 1,000 clips, doubling on 1 January 2027"); `read_aloud.py generate | batch-submit | batch-collect | transcribe plan`; the `v1beta/interactions` endpoint (l.14); the 600-character batch rule (l.38).

What goes stale:

- **Provider ports and a per-provider policy record with budget ledger (rec. Q10/Q11).**
  - _Stale if:_ `gemini_limits.py` becomes a provider-neutral policy record with rpm, rpd, total-call budget, unit cost and monthly cap.
  - Today the skill duplicates data that belongs in code: dated prices (l.16, l.24), batch size findings (l.38, "1,468 characters failed"), and the step "update the table and its date" (l.12).
  - Deletion test: prices and observed limits go stale quickly (the skill says "doubling on 1 January 2027" and "read on 1 December" while `gemini_limits.py:20` says "11 December"). The code is the fresher source.
  - _Change:_ keep only the procedure (find limits, choose by price, batch vs live, pace, record). Move numbers into the policy record, and have the script print "limits read on D, budget left X, estimated cost Y". A ledger that refuses over-budget calls makes l.28 ("tell the parent … estimated cost") and l.37 enforced rather than advised.
  - Rename or generalise. The name `gemini-calls` is provider-specific. With ports it should become `ai-provider-calls` (or stay as one provider's section). Not yet, only when a second adapter exists (review: "when a second provider is actually wanted").
- **Approvals record provider + model + voice.** l.24's model-ordering ("Flash-Lite TTS first, then Flash TTS") duplicates logic in `read_aloud.py` ("does this by default"). Delete the ordering from the skill; keep "the script picks, you read the plan".
- **Local Whisper for transcription (Q11 pairing).** l.32 and l.25 assume Gemini transcribes ("transcribe every batch… 8 clips per request"). _Add_ when adopted: a free local check has no RPM/cost, so the skill's pacing steps do not apply to it.
- **Per-provider keys and Keychain.** The skill says nothing on credentials; `developing.md` and `gemini_credentials.py` do. Per the review the key is shared with another project today. _Add_ (now, cheap): one line "use a project-specific key; see `gemini_credentials.py`", or just leave it in code. Not stale, merely thin.
- **Content-addressed audio.** Fewer unique texts means fewer calls: 135 of 2,492 Petits Pas clips repeat. l.6 "make fewer calls" gains a concrete instruction: run the dedupe/plan step first.

## 4. `pick-up-github-issue`

Assumes: the repo workflow in AGENTS.md and `docs/agents/*.md`; skill names `$code-review`, `$pr`, `$tdd`, `$diagnosing-bugs`, `the former worksheet authoring skill`, `$improve-codebase-architecture`, `$handoff`, `$testing` (l.46-62); fresh-context reviewer subagents as approvers (l.34-38); Gemini as "the one checkpoint" (l.40-42).

What goes stale:

- **Provider ports and ledger.** l.40 "Gemini calls are the one checkpoint". Generalise to "AI provider calls", and point at the ledger's estimate so the user's "yes" is for a displayed budget. Not stale until a second provider exists.
- **Skill names.** `$improve-codebase-architecture` (l.53) exists. Add `$codebase-design` for module design work (it exists in the available skills list). This is where the deep-module vocabulary (seams, locality, deletion test) is meant to live. For the recommended work (clip addressing, catalogue module, progress store), the pick-up skill should say "if the issue is a deepening candidate from `docs/architecture-review/`, use `$codebase-design` before writing code".
- **ADR conflicts.** l.10 says to read "linked decisions". The review's one ADR conflict (keep old best score across revisions vs ADR 0007) is a good case. _Add:_ "If the work would contradict an ADR, stop and ask before Go; do not edit the ADR yourself". `docs/agents/domain.md` has the same rule but pick-up skill does not enforce it. A line costs nothing.
- **Migration issues.** Progress-format issues are "can't undo once families have data". _Add:_ any issue that changes stored data requires the migration test and the previous-APK upgrade check (see `testing`) as acceptance items before merge. Put it in `testing`, not duplicated here.
- **Approval by agent (l.34-38).** The parent-approval replacement stays valid for clips and card pictures. The signing key and "security/privacy" items (privacy policy, Data safety forms, `SECURITY.md` contact) are explicitly not agent-approvable; the review lists them as non-code owner steps. _Add:_ "an agent review cannot approve: signing, Play forms, adding the INTERNET permission, or an ADR change". That is the one hard guard the review's online-audio decision needs.
- **Issue labels and skill triage labels** are in `docs/agents/*.md`, so the skill rightly defers. No change.

Deletion test: the skill is almost entirely workflow and policy; nothing here belongs in code. Keep.

## 5. `french-language-review`

Assumes:

- l.11: `app/src/main/java/be/hershalpandya/appforkids/*.java` as a place for user-visible literals. ADR 0008 says `app/src/main` holds "no text a child or parent reads". Strings are in `res/values/strings.xml`. The Java-literals scope is stale or defensive; confirm and remove if no literal text remains.
- l.11: `app/src/petitsPas/res/values/strings.xml`, `app/src/petitsPas/assets/classification-v1.json`.
- l.17-19: `docs/french-level-guidance.md`; l.33-40 typography escapes by file kind; l.42-48 `scripts/check_typography.py --language fr`; l.57 `docs/feedback-wording.md`; l.67 `docs/conjugation-games.md`; l.94 "search `scripts/*.py` … installed-app tests match on-screen text exactly".

What goes stale:

- **Per-language capability record (Q9).** The typography table (l.35-40) and elision rules (l.29) restate what `scripts/language_packs/fr.py` and `LanguageText` encode ("elision (d'Alice)"). If the capability record becomes shared data read by Java and Python, `check_typography.py` already checks the escapes. Deletion test: the four-row escape table (Java/XML/Python/JSON) is what the checker should enforce for each file kind. Keep one line, "the checker covers game JSON; run it on strings.xml too".
- **Clip keys and content-addressed audio.** l.94's rule "installed-app tests match on-screen text exactly and must use the new text" is a drift risk the review names (hand copies in `scripts/*.py`). If on-screen text is looked up by resource name in tests, the skill rule disappears. Add: nothing. This is a candidate for deletion once tests use `strings.xml` keys.
- **Split `MainActivity`.** l.11 file-glob `*.java` stays correct, but names a specific package path that will change if the activity is split into packages. Prefer "every Java source under `app/src/main/java`" or drop it per the ADR 0008 point above.
- **ADR 0008 flavor structure.** The skill is Petits-Pas-specific (a skill per language). If more French apps appear (Spanish "would work like French", Q9), a new language means a copy of 94 lines. The three review skills share section structure (list strings, set level, check, fix or flag, report) but differ in language rules. A shared skeleton plus per-language rule files is a possible deepening, but only when a fourth language is added ("not yet").
- **Hindi/Arabic (not French, but the same shape).** Whatever a future review skill does for RTL must be authored then; no change to the French skill.
- **Report block (l.81-90).** The `## Language review` table's format is parsed by `preview_review.py` or `worksheet_drafts.py`? If the tooling parses it, the format should live in code or docs; if only humans read it, the skill is the right home. Verify before moving.

## 6. `flemish-dutch-language-review`

Assumes: `app/src/kleineStapjes/res/values/strings.xml`, `app/src/kleineStapjesDebug/res/values/strings.xml`, `classification-v*.json` (l.11); `docs/flemish-level-guidance.md`; `check_typography.py --language nl`; `docs/feedback-wording.md`. Same structure as the French skill; the report is copied into the answer key by "the private draft command" (l.63).

What goes stale (same as §5): per-language record, shared skeleton. Specifics:

- l.11 lists flavor folder paths by hand. ADR 0008 and `scripts/app_registry.py` already give app, flavor and folder, so "read the folder from `app_registry.py get <app> flavor`". Today the skill duplicates a registry fact in two skills.
- **Dutch/Flemish plural forms (CLDR) and the `app_strings.py` checker.** Not an issue (nl has one/other).
- Report l.63 says "the private draft command copies it into the answer key"; the French skill says "add this section to both". Inconsistent. If the command copies, the French skill is stale; if not, the Flemish one is. Check `worksheet_drafts.py` and align (a small bug in skill text, not caused by the review).

## 7. `indian-english-language-review`

22 lines, the thinnest. Assumes `docs/indian-english-level-guidance.md`; "private source review"; "approved clips" with an "Indian English pronunciation check" (l.19-21); numbered placeholders in app strings (l.13).

What goes stale:

- **Per-language capability record and Q9.** This skill carries the digit rule ("Use digits 0–9 and Indian comma grouping", l.12) in prose; a capability record with a digit set and a number-grouping rule is the proper home. A Hindi app (digit set choice, Devanagari font) would need its own skill: not this one. Do not extend it to "Little Steps Hindi"; the title "Little Steps" binds it to one app (`description:` and `name:`).
- **Content-addressed audio (l.19-21).** "compare each clip with its text and record the pronunciation check" assumes one clip per key. With a hash of (text, language, voice) the pronunciation check applies once per hash. _Add:_ "a clip already approved for this text and voice needs no recheck".
- **Fewer duplicated rules.** This skill does not repeat a typography table. It relies on the guidance doc. It is the right shape: the other two should look like this after the typography table moves into the checker and the capability record.
- No `check_typography.py --language en` step exists here, unlike fr/nl. If a checker for `en` exists (`scripts/language_packs/`), add it for parity; if not, the gap is already in `add-an-app.md` ("Drafts for an app without a typography check skip that check", #152).

## 8. Deletion test summary (what duplicates knowledge from code, validators or docs)

| Skill content                                                               | Verdict                                                                         | Move to                                                                       |
| --------------------------------------------------------------------------- | ------------------------------------------------------------------------------- | ----------------------------------------------------------------------------- |
| the former worksheet authoring skill l.30-34 app/skill/guidance table       | Duplicate of `config/apps.json` + intake output + `add-an-app.md`               | Print from `worksheet_intake.py`; keep the curriculum column in guidance docs |
| the former worksheet authoring skill l.48-51 "two variations / three forms" | Duplicate of `game_format.py` and `game-mechanics.md:30`; minimum is unenforced | Shared constant; add a `--require-forms` check; skill keeps "do it" only      |
| the former worksheet authoring skill l.57 answer position                   | Duplicates a release-validation rule                                            | Pointer only                                                                  |
| the former worksheet authoring skill l.75 "all four looks"                  | Stale vs ADR 0009                                                               | Fix now                                                                       |
| `gemini-calls` l.16, l.24 dated limits and prices                           | Dated facts that rot (skill says 1 Dec; code says 11 Dec)                       | Policy record in `gemini_limits.py` and printed by the script                 |
| `gemini-calls` l.24 model order                                             | Duplicates `read_aloud.py` default                                              | Delete                                                                        |
| `gemini-calls` l.38 batch-size experience                                   | Evidence worth keeping, but belongs next to the code constant                   | Comment in `read_aloud.py` plus one skill line                                |
| `testing` l.30-35 Petits Pas command lines                                  | Duplicates build/test wiring                                                    | `scripts/test-devices.sh` subcommand per app                                  |
| `testing` trust list (l.54-75)                                              | Device-lore, not in code                                                        | Keep                                                                          |
| French/Flemish typography tables and escape rules                           | Duplicate `check_typography.py`, `typography.py`, language packs                | Checker (extend to `strings.xml`); keep one pointer line                      |
| French/Flemish l.11 file paths                                              | Duplicates registry/ADR 0008                                                    | Registry lookup                                                               |
| `pick-up-github-issue`                                                      | Pure policy                                                                     | Keep                                                                          |
| `diagram-review.md`                                                         | Reviewer rubric; facts live in `docs/diagrams.md` and `diagram.py verify`       | Keep; add RTL line only with an RTL app                                       |

## 9. Missing skills

The review's plan does not clearly call for any new skill yet.

- **Add a new language/app:** _not yet._ `docs/add-an-app.md` plus `docs/customize-your-own-app.md` already walk it, and ADR 0008 states the one-flavor rule. The skill-shaped gap is the "language review skill and level guidance" step (`add-an-app.md:67-68`). If a fourth language lands (Spanish, Hindi, Arabic), consider a **review-skill skeleton** (shared sections, per-language rule file) instead of copy-paste. Trigger: second new language, not the first.
- **Migrate stored progress:** _not yet as a skill; yes as an ADR plus tests._ The need is a design decision (schema version, migration policy "migrate, never reset", prefs file name). Record it in an ADR when the work starts (the `domain-modeling` skill covers recording ADRs), and put the check in `testing` gate 2 (§2). A skill earns its place only if migrations become recurrent; they will after the first one, so revisit then.
- **Package asset packs / Play Asset Delivery:** _not yet._ The review says only "when size demands" (about 80 games; Petits Pas is at 29). When it starts, an ADR first, then a section in `testing` and in `docs/parent-handoff.md` (Play-signed install differs from family-signed APK, ADR 0010). A skill only if the pack build becomes a repeated agent task.
- **Provider ports / budget ledger:** _not yet._ Wait for the second provider. At that point rename or split `gemini-calls`; do not add a parallel skill.
- **Architecture refactors (clip module, catalogue module, split MainActivity):** covered by existing `codebase-design`, `improve-codebase-architecture` and `tdd`. Add them to `pick-up-github-issue`'s required-skills list (§4), nothing new.
- One cheap addition worth naming: a pointer in `AGENTS.md` for "Architecture decisions: read `docs/architecture-review/`" only if the owner adopts the review. Not a skill.

## 10. Suggested order if the plan is adopted

1. Fix now, independent of the review: "all four looks" (the former worksheet authoring skill l.75); the Flemish vs French answer-key wording mismatch (§6); warn the parent that a correction resets that game's best score (§1, ADR 0007); drop `app/src/main/.../*.java` literals scope in the French skill if confirmed empty (§5).
2. With "versioned progress": `testing` gate-2 upgrade-in-place check and prefs-file-name assertion.
3. With "variation cap from one constant": remove literals in the former worksheet authoring skill l.48-51 and `game-mechanics.md:30`, add the forms-per-question check.
4. With "clip addressing": slim l.71 and the audio lines in the former worksheet authoring skill, add the clip-reuse lookup; adjust the Indian English clip-recheck line.
5. With "narrowing filters": update l.86 preview checks.
6. With "provider ports and ledger": slim `gemini-calls`; generalise the one-checkpoint line in `pick-up-github-issue`.
7. With "language capability record": print the app/skill/guidance table from intake; shrink typography tables in the language skills.
8. Only with hi/ar, PAD, or online audio: RTL/digit lines in diagram review and `testing`; pack and offline checks; the agent-cannot-approve line for INTERNET permission.
