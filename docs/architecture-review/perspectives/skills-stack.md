<!-- Raw subagent report from the 2026-12-12 architecture review (skills follow-up). Kept as evidence; the curated conclusions are in ../findings.html. Claims here were not all re-verified. -->

# Agent skills review: tech-stack and skill-practice perspectives

References to the former worksheet authoring skill describe the workflow before create-game.

Read-only. Values test for every tag: kid-friendly, non-addictive, free forever, no personal data, offline. Skills are authoring-time only, so most touch the values only indirectly (cost, privacy of drafts, quality of what a child reads).

## Facts found

- `skills-lock.json` lists **39** skills (all mattpocock/skills, one pinned commit 6f7f783, `computedHash` per skill, copy mode), not 41. `.claude/skills/` holds 46 skill folders: 39 imported (incl. writing-for-agents) + 7 local. About 36k words of SKILL.md in total.
- Local skills: `gemini-calls` (894 words), `testing` (960), the former worksheet authoring skill (1795, links ~10 docs), `french-language-review` (1210), `flemish-dutch-language-review` (794), `indian-english-language-review` (249), `pick-up-github-issue` (582).
- No skill evals or trigger tests exist (no evals.json, no CI step that touches skills). Only the imported-skill hash is checked, and only by the installer.
- Several imported skills carry an `agents/openai.yaml` (Codex metadata) the project does not use.

## Q1. Is gemini-calls provider-specific enough to block ports, per-provider policy and budget ledger (Q10/Q11)?

Yes in wording, no in structure. It does not block the work, but it would go stale the day a second provider lands.

- Gemini is named in the title, description, every step and the limits table. Step 1 reads `GEMINI_LIMITS` in `scripts/gemini_limits.py`, a per-model RPM/RPD table with a read-on date, and hard-codes `v1beta/interactions`, batch quotas, Tier 1 and the AI Studio URL. Step 2 hard-codes Flash-Lite TTS, 1 Jan 2027 price change and "Kore".
- It already encodes the right policy ideas: 60% of RPM, stop at 90% of RPD, estimate cost before about 100 calls, batch over live, split failed batches, record model+limits+cost in the PR. These are provider-neutral and should survive.
- The gap the review names (no cost cap, no total-call cap, approvals bound to Gemini model names, Findings Q10) has no home in the skill: it describes pacing, not a ledger. The skill says "tell the parent the estimate"; it never says the script refuses over budget.
- Volatile facts (dated prices, "read on 1 December 2026", per-model quotas) sit inside the skill body. These rot fast; they belong in a data file the script owns.
- Tag: **Adapt** (Gemini adapter reference stays; policy moves out). Do it only when the scripts get ports (review step 6), not before.

## Q2. Provider-neutral `ai-calls` skill (plan only; propose only when ports exist)

Trigger from the review's step 6 and Q10/Q11. Do not create it now; ADR first if the owner picks provider ports.

```
.claude/skills/ai-calls/
  SKILL.md              ~40 lines: when to use (before any script that calls a paid AI API), the 4 steps, links
  policy.md             provider-neutral rules: pace at 60% RPM, stop at 90% RPD, dry-run first, ledger refusal,
                        batch over live, estimate before >100 calls, record in PR, separate STT provider from TTS
  providers/gemini.md   today's content: endpoints, model pick order, quota-page URL, TTS quirks (bare text, 600 chars)
  providers/<next>.md   one file per adapter, added with the adapter
```

- Numbers (RPM, RPD, price, monthly cap, read-on date) live in a data file beside the scripts (for example `scripts/providers/<name>.toml`), read by the script and the ledger; the skill says "run `... plan` and read its output", not the figures. This also meets the review's "approvals record provider+model+voice as data".
- Keep `gemini-calls` as a thin pointer or rename it, so existing links in docs/read-aloud.md and the former worksheet authoring skill keep working.
- Stay on the cheapest model per job and the existing keychain rule (no keys in the APK). Values: **Keep** (cost discipline protects "free forever"; no runtime AI protects "no personal data").

## Q3. Language-review skills and hi, ar, es

Today three skills, each written for one language, with a shared shape: 1 list strings, 2 set level, 3 check, 4 fix or flag, 5 report table. French is 1210 words, Flemish 794, Indian English 249 (thin: it delegates to the guidance doc and is the weakest).

- Duplicated across them: string listing, "fixed vs uncertain, for the parent", report table, answer-key checks (one correct choice, one-to-one matching), feedback-wording link, "tu/je" address. Only the language rules differ (spelling norms, typography, regional forms, address).
- **Recommendation: Adapt to one shared skill + per-language data files**, not a fourth to sixth skill.
  - `language-review/SKILL.md`: the shared procedure (steps 1, 2, 4, 5 and the answer checks).
  - `language-review/languages/<code>.md` (fr-BE, nl-BE, en-IN, then es, hi, ar): spelling authority, typography row, regional-form table, address, level-guidance link. Loaded only for the target app (progressive disclosure; the former worksheet authoring skill table already picks by app).
  - Keep the three current skill names as the skill-level entry points until the merge lands, to avoid breaking the former worksheet authoring skill and AGENTS.md references. Merge is a refactor with a checkable result (same findings on a saved draft).
- Per-language needs the review flagged (Q9):
  - **Spanish**: Latin script and elision-free, so it fits the shared model. Needs inverted `¿ ¡`, accents, ñ, tú/usted (use tú), Latin-American vs Spain choice (a decision, not for the skill). Typography checker: add a `--language es` rule. Low effort.
  - **Hindi**: Devanagari. Add: conjuncts and matras (no ASCII-folding of keys), danda `।` not a period, Devanagari vs Western digits choice (set one), gendered verb agreement, तुम/तू/आप address, font rendering check on the real tablet (review: system sans-serif only). Reviewer must read script; agent review is weaker here, so mark more items "uncertain, for the parent".
  - **Arabic**: RTL, MSA vs dialect choice, Arabic-Indic vs Western digits (review: parent check compares ASCII digits), six plural forms (review: Python plural check knows only one/other), tashkeel/diacritics policy for early readers, mixed-direction strings (numbers and Latin inside Arabic), `،` `؟` punctuation. Skill needs a "bidi and digits" section plus a force-RTL screenshot gate in `testing`.
  - Shared record: a per-language capability record (script, direction, plural forms, digit set, font, elision) read by Java and Python (review Q9). The skill file should link to it, not restate it.
- Hi/ar: **Keep as speculative** until the owner plans those apps, same as the review's rating. Spanish is the cheap first proof of the shared design.
- Values: **Keep** every rule that stops a child being mistaught; **Drop** nothing; **Adapt** the structure.

## Q4. the former worksheet authoring skill against Q1, Q2, Q9

- **Variation cap (Q1): encoded and must change.** "Give every question three forms ... two `variations` ... two `pairVariations` sets" bakes in exactly two and ties to issue #126; "done when every question has its three forms". If the cap becomes N (one constant shared by Java and Python), this sentence and the done-test must read the shared limit, and say how a round picks among N (selection policy). Each variation multiplies audio clips: the skill's presentation step should say so. **Adapt**.
- **Clip naming and reuse (Q2): not named in the skill**, which is good. It points to `docs/parent-handoff.md#symbols-and-read-aloud...` and "approved clip keys", and the per-game, per-question key scheme lives in the scripts. If clip addressing becomes a content hash (text + language + voice), the skill needs one sentence ("check existing clips for the same text before generating") but the main edit is in the docs and scripts. The skill's "describe each draft in the source review: exact texts, keys, approval status" fits hash keys. **Keep**, small **Adapt** later.
- **Picture reuse (Q2): the skill pushes the other way.** "Every new game gets its own card picture" and "draw it with `scripts/game_art.py card`". The review says card pictures are tied one-to-one to a game id and the art folder is shared with a manifest. Add a step "search `assets/art/manifest.json` for a matching picture first" for question pictures. For card pictures the one-per-game rule is a product choice (liveliness); **Keep** unless owner changes it. Cost angle: reuse saves Gemini calls, supports "free forever".
- **Language assumptions (Q9): strongly French-shaped in the example text.** Examples are French (« avoir le cœur sur la main », "se noyer → elle se noie"), conjugation and the app table lists three Latin-script apps only. Procedure is mostly general; the table of apps/review skills is the extension point (good). It assumes `intake` routes and the typography checker per language. Needs for hi/ar/es: neutral examples, a row per new app, direction and digit-set in intake `profile`, and an RTL preview check ("check legibility ... touch targets" without direction). **Adapt**.
- Size: 1795 words in one file with about 10 outbound links. The best-practice limit is a body under 500 lines (it is 90 lines but dense) and "a table of contents pointing to detail"; split "Review", "Make it lively" and "Open the preview" into linked files to cut load cost when only a correction is being made. **Adapt**, low priority.
- Two values check items worth keeping: the "wrong answers never named in picture description" rule and the feedback wording rules (praise the work, not the child) are non-addictive design, **Keep**.

## Q5. Does `testing` cover the review's plan?

It covers the gates well (deterministic, emulator, tablet only when needed, CI, silent devices, coverage build, synthetic names). Against the plan:

| Review need                                                                                   | Covered?                                                                                                                                                                  | Action                                                                                                                                                                                                                                                                                                        |
| --------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Progress migration tests (schemaVersion, explicit prefs file name, migrate from today's JSON) | Partly: "saved progress across restarts" via emulator suites; JVM `LocalDataProgressTest` exists but the skill never says to test update-in-place with an old-format file | Add one line in gate 1: when stored data changes, run the migration test with a fixture of the previous release's data; gate 2: install old APK, create progress, `adb install -r` the new one, check it. The skill already lists "in-place updates" under the emulator, so extend rather than add. **Adapt** |
| Force-RTL screenshots                                                                         | No. Screenshot tests mentioned but not RTL; skill lists layout at 1333×800 and font scale only                                                                            | Add `adb shell settings put global debug.force_rtl 1` (or JVM test with RTL locale) plus 200% font to gate 1/2 when a change touches layout and an RTL app exists. Only when hi/ar is planned. **Adapt later**                                                                                                |
| Permission-pinning test (no INTERNET, no permissions)                                         | No explicit item. CI has Grype and release gate with pinned certificate                                                                                                   | Add a gate-1 line: a test that asserts the merged manifest has an empty permission set; essential for "no personal data, offline". **Keep value, add item**                                                                                                                                                   |
| Asset packs (Play Asset Delivery)                                                             | No. Skill says "installation ... bundled audio files"                                                                                                                     | When Q4 picks PAD, add: install through `bundletool` with the pack, verify offline playback in airplane mode, verify APK size budget. Not before the owner picks. **Adapt later**                                                                                                                             |
| Audio source seam                                                                             | Emulator media-state check already works for "bundled", needs second adapter case only if downloads are chosen                                                            | later                                                                                                                                                                                                                                                                                                         |

- Tablet gate list and "silent" rules match the memory notes and the values (offline, silent). **Keep**.
- The skill hard-wires the Petits Pas AVD and `installed_suites.py` for `petits-pas`; the other two flavours and any new language app need a line in the same sentence ("each app the change touches" is already there, good).

## Q6. Are the skills tested or evaluated?

No. Nothing runs a skill against sample inputs, no evals, no trigger tests, no regression for the language reviewers. What exists is indirect: the Python suites test the scripts and checkers the skills call (`check_typography.py`, `worksheet_intake.py`, `scripts/review_regression.py`), and the Aperçu check is the human gate.
Anthropic's guidance says to build evaluations first, with representative cases, measure with and without the skill, and iterate with real usage ([best practices](https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices)); skill-creator adds eval cases (`evals/evals.json`), parallel independent runs, blind comparators and description trigger testing ([Improving skill-creator](https://claude.com/blog/improving-skill-creator-test-measure-and-refine-agent-skills)).
Cheap, valued additions (plan only):

1. **Language-review golden drafts**: for each language, one saved draft with 6-10 seeded errors (missing accent, France-only form, Netherlands-only form, wrong-sense distractor). Eval = review finds all seeds, flags none of the clean strings. Run on a cheap model by hand when a language skill changes, not in CI (cost, non-determinism). This is the best protection for "kids are not mistaught".
2. **Description trigger checks** for the seven local skills (should-trigger and should-not prompts, 5 each); watch for the `gemini-calls` description, which says "any script or curl of your own that calls Gemini" and must fire for the future ai-calls too.
3. A deterministic **lint in CI**: every local SKILL.md has name/description, description under 1024 characters, body under 500 lines, all relative links resolve. The lock hash check below is separate.
   Values: **Adapt**, keep it cheap (haiku/sonnet per the memory note), no recurring paid AI in CI.

## Q7. Are 41 imported skills sensible weight?

- Count: 39 in the lock (the "41" is probably 39 + 2, check). Skills are lazy-loaded: only name+description are in context at start (progressive disclosure, [Anthropic engineering post](https://www.anthropic.com/engineering/equipping-agents-for-the-real-world-with-agent-skills)). 46 descriptions at around 30-60 words is roughly 2-3k words of always-on context, plus description-collision risk (many near-synonyms: grill-me, grill-with-docs, grilling; handoff, claude-handoff; implement, implement-spec; to-spec, to-tickets, triage; teach, wayfinder, wait-what, ask-matt). The skill list in the session shows only 27 as invocable, so some may already be hidden.
- Used by AGENTS.md / local skills: testing, developing docs, issue tracker and triage-label docs, domain docs, tdd, code-review, codebase-design, diagnosing-bugs, domain-modeling, grilling, pr, prototype, research, wizard, writing-for-agents, git-guardrails, improve-codebase-architecture (used this review), setup-pre-commit, migrate-to-shoehorn, scaffold-exercises.
- Likely unused for this repo (Java Android + Python, no TypeScript/Husky-lint-staged skill needed, no courses, no non-GitHub trackers): `migrate-to-shoehorn` (TypeScript), `scaffold-exercises` (course material), `setup-ts-deep-modules`, `setup-matt-pocock-skills` (its bundled `issue-tracker-gitlab.md`, `issue-tracker-local.md`), `software-factory` (with RUNNERS, GIT-HOSTS), `teach`, `chief-of-staff`, `loop-me`, `claude-handoff`/`handoff`, `retro`, `writing-beats/fragments/shape` (content writing, unless the owner writes blog posts), `ask-matt`, `wait-what`, `grill-me`, `grill-with-docs`, `implement`, `implement-spec`, `setup-pre-commit` (the repo already has `.husky/pre-commit`).
- I cannot see usage logs; "unused" must be confirmed from transcripts (for example by grepping session transcripts for Skill-tool names) before dropping. No evidence of use is not proof of nonuse.
- Recommendation per group: **Keep** the engineering core (tdd, code-review, codebase-design, diagnosing-bugs, domain-modeling, pr, research, wizard, prototype, grilling, writing-for-agents, git-guardrails, improve-codebase-architecture, triage, to-spec, to-tickets as the issue flow). **Drop** (delete or move out of `.claude/skills`, keeping lock entry removed) the TypeScript and course skills and the unrelated personal-workflow ones after a usage check. **Adapt**: none of them need editing; imported files should stay unedited so the hash check keeps meaning.
- The `agents/openai.yaml` in each imported skill is dead weight for Claude Code; harmless.

## Q8. Pinning and updating third-party skills

- Current state is good: one pinned commit, per-skill sha256, copy mode (vendored into the repo, reviewable in a PR). That is the practice OWASP asks for: pin to content hashes, not ranges, keep an inventory with version/hash/verified date, and require human approval for updates ([OWASP AST07 Update Drift](https://owasp.org/www-project-agentic-skills-top-10/ast07.html), [AST02 Supply Chain](https://owasp.org/www-project-agentic-skills-top-10/ast02.html), [Cloudsmith](https://cloudsmith.com/blog/agent-skills-are-the-newest-dependency-in-your-software-supply-chain)). I found no official Anthropic lockfile guidance, so this is community/OWASP practice, not a standard.
- Gaps: (a) no CI check that the vendored files still match `computedHash` (a local edit, as the repo has done for writing-for-agents-style customisation, would pass silently); (b) no record of local modifications, `pr/CREDITS.md` aside; (c) skills run with the agent's permissions, and several (`git-guardrails`, `setup-*`, `diagnosing-bugs/scripts`) ship executable scripts that were not reviewed here. Adapt: add a CI step that recomputes the hashes, and a note in `docs/agents/developing.md` on updating: run the installer to a branch, diff, read script files, merge.
- The "reduce" lever for a kids app: fewer installed skills = smaller attack surface, because a skill can instruct the agent to run commands. **Adapt** by pruning (Q7).

## Q9. Best-practice check of the local skills

Against [Skill authoring best practices](https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices):

- Descriptions say what and when, third person: good (all seven). `indian-english-language-review` says only "Review every Little Steps worksheet draft..." (fine). the former worksheet authoring skill lacks the trigger words "correction", "parent correction" (it has them in "revise them after parent corrections").
- Progressive disclosure: references one level deep, good; but the language skills and the former worksheet authoring skill keep long examples inline (fix: move report templates to a linked file, shared across languages).
- Time-sensitive text inside skills: `gemini-calls` has dates ("checked 30 November 2026", prices on 2 December 2026, 1 January 2027 doubling) and `testing` none. The guidance says avoid time-sensitive info. **Adapt** by moving to data (Q2).
- Consistency of terms: "parent", "lead developer", "maintainer" and "the owner" alternate across skills (pick-up-github-issue says "me"). Low-value cleanup.
- Degrees of freedom: high for review, low (exact commands) for device and Gemini steps; sensible.
- Feedback loops: present (checker exit 0 before preview). Good.
- Workflow checklists: the former worksheet authoring skill's flow is long; a numbered checklist at top would help.

## Recommendations table

| #   | Recommendation                                                                                                                                                    | Tag                     | When                                         |
| --- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------- | -------------------------------------------- |
| 1   | Do not rewrite `gemini-calls` now; extract the figures into a data file when ports and ledger are built, then create `ai-calls` (policy.md + providers/gemini.md) | Adapt                   | with review step 6                           |
| 2   | One shared `language-review` skill + per-language files; start with es as the proof                                                                               | Adapt                   | when a new language app is planned           |
| 3   | the former worksheet authoring skill: replace "two variations / three forms" with the shared limit and the selection policy                                       | Adapt                   | with Q1 change                               |
| 4   | the former worksheet authoring skill: search existing art and clips before drawing or speaking                                                                    | Adapt                   | with Q2 module                               |
| 5   | testing: add migration test with old-release data, permission-pinning test, RTL and PAD items                                                                     | Adapt                   | migration and permission now; RTL, PAD later |
| 6   | Golden-draft evals for the language reviewers; trigger checks; skill lint in CI                                                                                   | Adapt                   | small, soon                                  |
| 7   | CI check of lock hashes; document update procedure                                                                                                                | Adapt                   | small                                        |
| 8   | Prune unused imported skills after a transcript usage check                                                                                                       | Drop (candidates in Q7) | any time                                     |
| 9   | Keep feedback-wording, no-answer-in-picture-description, silent-devices, offline-test rules                                                                       | Keep                    | n/a                                          |
| 10  | Keep imported files unedited; keep the pinned copy mode                                                                                                           | Keep                    | n/a                                          |
| 11  | New skills only for: `ai-calls` (review step 6). No new skill for RTL, PAD or migrations; they are items in `testing`                                             | Adapt                   | see above                                    |

## Sources

- [Anthropic engineering: equipping agents with Agent Skills](https://www.anthropic.com/engineering/equipping-agents-for-the-real-world-with-agent-skills)
- [Skill authoring best practices](https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices)
- [Improving skill-creator: test, measure, refine](https://claude.com/blog/improving-skill-creator-test-measure-and-refine-agent-skills)
- [OWASP Agentic Skills Top 10: AST07 Update Drift](https://owasp.org/www-project-agentic-skills-top-10/ast07.html) and [AST02 Supply Chain](https://owasp.org/www-project-agentic-skills-top-10/ast02.html)
- [Cloudsmith: agent skills as a supply-chain dependency](https://cloudsmith.com/blog/agent-skills-are-the-newest-dependency-in-your-software-supply-chain)
- Search snippets only (no page fetched); the 500-line figure came from a mirror of the docs and is unconfirmed on the live page. Counts of skill words and "unused" skills are my estimates, not usage data.
