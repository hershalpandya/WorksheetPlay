<!-- Raw subagent report from the 2026-12-12 architecture review. Kept as evidence; the curated conclusions are in ../findings.html. Claims here were not all re-verified. -->

# Best practices from major and respected kids-app makers, as context for the WorksheetPlay architecture review

Researched 2026-12-12. This is context for the owner's questions Q1-Q11, not a design. Repo read for context only; existing docs (`docs/kids-app-design-research.md`, `google-play-research.md`, `quality-practices.md`) already cover touch targets, rewards/no-dark-patterns (R7), Families basics, target-API and CI, so those are only cross-referenced.

Evidence grading used below:

- **[P]** read directly from a primary source in this session.
- **[S]** vendor/secondary summary or search snippet only.
- **[I]** my inference, no source states it.

Applies / Adapt / N/A is judged against the app's values: kid-friendly, non-addictive, free forever, no personal data, offline-first, with online audio as the sole network use.

---

## 0. Honest limits of this research

- **Khan Academy Kids, Duolingo ABC, Sesame Workshop, PBS Kids, Lingokids do not publish architecture.** What exists is help-centre pages, store listings and blog posts. Where I describe "how they do it" it is product behaviour, not engineering. I found nothing on Sesame Workshop's app design principles in this session.
- **GCompris** (the only fully open-source peer) has an open repo, but I could only confirm its high-level shape (one shell, 100+ self-contained activities, ~44 language entries, translation and voice-recording how-tos on the dev wiki, no AI-generated code accepted). I did not read its level-data format. Reading `invent.kde.org/education/gcompris` directly is the best follow-up.
- **No good evidence exists on locking vs open choice for 6-12-year-olds specifically.** The search turned up general mastery-learning and affect papers only (see 3.2). Treat Q8 as a judgement call informed by principles, not by a study.
- Android pages quoted here are current developer.android.com pages (Room is shown as "room3" in the migration page; verify against the version the app actually uses).

---

## 1. Architecture and data (Android primary guidance)

### 1.1 Layering and single source of truth

- The official guide recommends at least a UI layer and a data layer, separation of concerns, driving the UI from (preferably persistent) data models, a single source of truth (SSOT) per data type that exposes immutable data, and unidirectional data flow. It warns against putting data or logic in Activities. [P] https://developer.android.com/topic/architecture
- It also says: "Reduce dependencies on Android classes", "Expose as little as possible from each module", and make each part testable in isolation. [P] same URL.
- **Verdict: Applies (principles), Adapt (heavy machinery).** The principles (content model separate from UI; progress has one owner) fit directly. Hilt, ViewModel/Flow, domain-layer use cases are optional ("domain layer is optional ... use it only when needed") and may be overkill for a Java app of this size. [I] The repo's own docs note most app code is the activity UI, which is exactly the anti-pattern the guide names; that is a legitimate finding for the review, but the fix can be "extract a small progress store and a content loader", not "adopt the full stack".

### 1.2 Offline-first

- Definition: works without network for core function; local data source is the canonical source of truth; the UI/domain never talks to the network directly, a repository does; model local, network and external types separately so changes in one don't leak. Read strategies: pull (fetch on navigation) vs push (replica kept in sync). Write strategies: online-only, queued, lazy. [P] https://developer.android.com/topic/data-layer/offline-first (canonical page: https://developer.android.com/topic/architecture/data-layer/offline-first)
- Hybrid sync is normal: pull-based for volatile data, push-based for stable data. Conflict resolution needs versioning; "last write wins" is the common mobile default. [P] same page.
- **Verdict: Applies strongly.** The only network use (audio) maps to the guide's "pull-based, on demand, local cache is truth" case. Because there is no user account and no server-side state, the write/conflict half of the guide is **N/A** (nothing to sync; do not build a sync layer). Cited for Q4, Q5.

### 1.3 Modularisation

- Benefits: reuse, strict visibility, scalability, ownership, encapsulation, testability, build time, customisable delivery (Play Feature Delivery). Pitfalls: too fine-grained (overhead), too coarse (monolith), too complex ("if you don't expect your project to grow beyond a certain threshold, the scalability and build time gains won't apply"). [P] https://developer.android.com/topic/modularization
- **Verdict: Adapt.** Repo has already chosen "one flavor per app" (ADR 0008). The relevant, cheap form is a split between a content/engine module and per-app flavours (same engine, different games and language), not a many-module graph. Worth doing only if the review concludes the engine and the content must evolve at different speeds. [I]

### 1.4 Progress storage and migrations

- Room: export schemas to VCS, use `@AutoMigration` or manual `Migration`, test every migration with `MigrationTestHelper`, and avoid `fallbackToDestructiveMigration()` because it "permanently deletes all data". [P] https://developer.android.com/training/data-storage/room/migrating-db-versions
- Auto Backup: on by default for apps targeting API 23+, includes shared preferences and files; for API 31+ use `android:dataExtractionRules`, and also supply `android:fullBackupContent` for API 30 and below. [P/S] https://developer.android.com/identity/data/autobackup
- Anki separates content from progress: a _note_ holds content in fields; _card types_ (templates) generate cards; scheduling state lives on cards, and suspending/burying/deleting acts on the note or card. [P] https://docs.ankiweb.net/templates/intro.html, https://docs.ankiweb.net/studying.html. (The pages did not describe the storage schema, so "scheduling kept apart from content" is partly [I].)
- **Verdict: Applies.** Direct mapping to Q3: key progress by a **stable content ID and a content version**, never by position or by the text; store a schema version with the progress; never silently reset on version change; test upgrade from every shipped version. ADR 0007 (score first tries, keep the best) already exists, so the open question is only what happens to a stored best when a game's questions change. Auto Backup is a free, no-account way to keep progress across a tablet swap, but it is a data-safety/privacy declaration question, so decide explicitly (allow with rules, or `allowBackup=false`) rather than by default. [I]

---

## 2. Content as data, question variation, many exercises

### 2.1 What respected makers do

- **Anki: content-as-data with templates.** One entry, many generated cards; presentation separated (HTML/CSS template) from content. [P] links above.
- **GCompris:** a shell plus many self-contained activities, each with its own data/levels, shared status bar and scoring components, and a JSON parser/validator component in the codebase. [S, partial] https://invent.kde.org/education/gcompris/-/raw/master/README.md and the 2015 Akademy deck; level data format **not verified**.
- **Lingokids "Lessons":** a lesson = a knowledge check to find a starting point, 8-10 activity units, a revision unit and a final assessment; linear, guided. [S] https://help.lingokids.com/hc/en-us/articles/18982608761106-Lessons
- **Khan Academy Kids:** a personalised "Learning Path" that cycles through subjects and adds scaffolding when a child struggles, plus a free-choice Library; parents can adjust the level. [S] https://khankids.zendesk.com/hc/en-us/articles/360041615571
- **Duolingo:** says content is human-authored with AI assisting, including audio generation, and that gen-AI was used to create and validate ~150 courses in about a year. [S] https://blog.duolingo.com/how-duolingo-experts-work-with-ai and press coverage; there was public criticism about quality and cultural nuance. No primary description of its review checkpoints was found.

### 2.2 Question variation (Q1) and "many exercises" (Q6)

- Research found (not exhaustive): varied problem presentation can aid transfer (ASSISTments randomised trial of single- vs multiple-template practice [S]); adaptive item selection from a bank is standard in CAT/Elo-based practice systems (Klinkenberg et al., primary-school arithmetic [S]); LLM-generated items were "usable" at a lower rate than human items and much less often "summative-ready" in one 2026 work-in-progress study [S]. https://aclanthology.org/2026.aimecon-wip.47.pdf
- **Best practice distilled:** separate three things that the word "variation" mixes: (a) a **template** (what skill, how it is asked), (b) a **parameterised or pooled set of instances** (numbers, words), (c) **selection policy** (how the next instance is drawn: shuffle without repeating, avoid immediate repeats, weight toward items missed). Store (a) and (b) as data; keep (c) in code and test it with a seeded RNG.
- **Verdict (Q1): Applies / Adapt.** Variation by pooled instances and shuffled order applies. Procedural generation applies where the answer can be verified by code (arithmetic, conjugation tables, number sentences). It is **risky for language items** (grammar, sense) unless generated from reviewed lists. Authoring cost grows linearly with hand-written variants, so prefer templates plus reviewed word/number lists over hand-writing every question. [I]
- **Verdict (Q6): Adapt.** Many exercises need an index (a catalogue with IDs, topic, grade, skills tags), not bigger hand-maintained files; and a size budget (APK + Play Asset Delivery, see 5). The existing "parts 1-5 of ~12" owner practice is a sound unit: a part has a stable ID, is independently versionable, and is the natural unit for progress.

### 2.3 Item/asset reuse (Q2)

- Anki's model implies **reference by ID, not copy**: one image per concept, many cards point at it. Android's offline-first guide similarly keeps internal data models separate from external presentation. [P/I]
- **Verdict: Applies.** An image/audio **asset registry** (stable ID -> file, licence, provenance, language-neutral flag, alt text) lets many questions and games reuse one picture, prevents regenerating images (cost), and lets the Aperçu check approve an image once. Mark images as _language-neutral_ (a picture of 3 stars) vs _contains text_ (must be localised or avoided). This also helps Q9. [I]

---

## 3. Progression, levels and locking (Q7, Q8)

### 3.1 What the peers do

| App                  | Observed behaviour                                                                                                     | Source                                                                        |
| -------------------- | ---------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------- |
| Khan Academy Kids    | Adaptive path **and** free-choice Library; no mention of locking; parents can set level                                | [S] zendesk page above                                                        |
| Duolingo ABC         | Fixed linear path starting at the beginning; children cannot pick a start point (reviewer observation)                 | [S] https://www.commonsensemedia.org/app-reviews/duolingo-abc-learn-to-read   |
| Duolingo (languages) | Moved from a tree to a linear path in 2022 (Wikipedia claim)                                                           | [S] low confidence                                                            |
| Lingokids            | Guided linear lessons with entry knowledge check (paid tier)                                                           | [S]                                                                           |
| GCompris             | Flat menu of activities by category; each activity has internal levels, shows no curriculum claim                      | [S] https://gcompris.net/index-en.html                                        |
| PBS Kids Games       | Open grid of games, no ads, no IAP, offline play advertised (one user says an update removed offline play; unverified) | [S] store listing, https://pixalate.com/blog/app-review-series-pbs-kids-games |

### 3.2 Pedagogy: mastery vs gating

- Mastery learning (do not move on until proficient) has support for outcomes in the literature and is meant to prevent advancing too early; but frustration is only harmful when intense, prolonged and unsupported, and effects depend on implementation. [S] Search results: https://escholarship.org/content/qt4rd5s8r1/qt4rd5s8r1.pdf, https://myweb.fsu.edu/vshute/pdf/Emo.pdf. I did **not** find child-specific evidence that hard locks beat soft guidance.
- Repo doc already advises "avoid unlockables" and informational feedback only (DEC99 meta-analysis of rewards; R7). A hard lock is not a reward, but a locked item the child _wants_ is a pressure device and a frustration source, and it conflicts with one tablet shared by siblings and with a worksheet-driven use (a child brings a specific worksheet and wants that game). [I]

### 3.3 Distilled practice

1. **Recommend, don't lock.** Show a suggested next step (highlight, "next" ordering, a star on completion) but keep every game playable. This is Khan Kids' pattern (path + Library). **Verdict (Q8): Adapt**, soft ordering Applies, hard locking does **not** fit the values (non-addictive, no pressure, worksheet-driven). [I]
2. **If any gating is ever used, give the parent the key:** a parent-gated "unlock all / pick level" setting (Khan Kids exposes level to the parent). Keep it optional and off by default. [S/I]
3. **Mastery as information, not gate:** record "completed / best score" and show it plainly; use it to order suggestions. Consistent with ADR 0007.
4. **No streaks, timers, currencies.** Already adopted in the repo (R7). Also supported by EU DSA guidelines, below.

### 3.4 Filters narrowing each other (Q7)

No peer source discusses filter UX for a kids' catalogue. Best practice here is general UI/state: model filters as **independent facets with counts**, compute the visible set from the full catalogue each time (never filter the already-filtered list), always show a one-tap "show all", and never show a dead-end empty state (disable or grey facet values that would yield zero). For ages 6-12 prefer few, large, icon-labelled choices over combinable dropdowns. [I, no source]. **Verdict: Adapt.** Also see existing repo guidance on touch targets and pre-readers in `docs/kids-app-design-research.md` section 1-2.

---

## 4. Privacy, safety and non-addictive design (regulatory baseline)

| Practice                                                                                                                                                                                                                                 | Source                                                                                                                                                                                         | Verdict                                                                                                                                                                                                                                |
| ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Child-only apps must not transmit AAID, IMEI, MAC, SSID etc.; no location permission; only SDKs approved for child-directed use; Play Console answers (Target Audience, Data safety, IARC) must stay accurate                            | Google Play Families policy [P] https://support.google.com/googleplay/android-developer/answer/9893335                                                                                         | **Applies.** Online audio fetch must be to a host you control or a plain static host, with no SDK, no identifiers, no analytics; list it in Data safety.                                                                               |
| Kids Category: no third-party analytics or ads (narrow exceptions), no personal/device info to third parties, parental gate before outside links                                                                                         | Apple App Review 1.3 and 5.1.4 [P, partly] https://developer.apple.com/app-store/review/guidelines/                                                                                            | **Applies in spirit** (Android-only for now, but it is the strictest published bar and matches the values).                                                                                                                            |
| ICO Children's Code: minimum data; no nudge techniques that steer children to give more data or drop privacy protections; nudges that support well-being (break prompts) are supported                                                   | UK ICO [P] https://ico.org.uk/.../13-nudge-techniques/ ; summary of standard 8 [S]                                                                                                             | **Applies.** Data minimisation is already satisfied by "no personal data"; keep it that way, including crash/analytics (none).                                                                                                         |
| EU DSA Art. 28 guidelines (14 July 2025): switch off by default features that fuel excessive use (streaks, autoplay, push alerts), no engagement-driven persuasive design, privacy-by-default                                            | European Commission [P/S] https://digital-strategy.ec.europa.eu/en/library/commission-publishes-guidelines-protection-minors                                                                   | **Applies** (and the guidelines are for online platforms; the app is not one, so this is a benchmark, not a legal duty. [I]).                                                                                                          |
| Teacher Approved: editorial program for apps already compliant with Families; scores design, appeal, enrichment, age appropriateness; language-learning apps and apps needing an adult are not supported; a download threshold is needed | Google [S] https://support.google.com/googleplay/android-developer/answer/10075896                                                                                                             | **Not applicable now** (non-profit, new, small); worth a later checkbox since cost is zero.                                                                                                                                            |
| UNICEF Guidance on AI and Children 3.0: 10 requirements incl. safety, data/privacy, fairness, transparency, children's best interests                                                                                                    | UNICEF [P] https://www.unicef.org/innocenti/reports/policy-guidance-ai-children ; 5Rights Children & AI Design Code (2025) https://5rightsfoundation.com/resource/children-ai-design-code/ [S] | **Adapt.** Written for AI systems that run for/with children; WorksheetPlay uses AI at authoring time with human review, so the relevant slice is safety, non-discrimination, transparency and human oversight of content (section 7). |
| GDPR/COPPA compliance of the app and all APIs                                                                                                                                                                                            | Families policy [P]                                                                                                                                                                            | **Applies**; existing `google-play-research.md` covers the checklist.                                                                                                                                                                  |

---

## 5. On-demand content and audio (Q4, Q5)

### 5.1 Play Asset Delivery (PAD)

- Three modes: `install-time` (counts toward app size, usable at launch, can't be deleted by the user), `fast-follow` (downloaded right after install, not counted in the Store size), `on-demand` (downloaded while running). `fast-follow` and `on-demand` packs may be deleted by the user or moved, so the app "can't assume the existence of these files". Free, Play-hosted, delta patching, no code in packs. PAD collects device metadata and app version on Google's side. After an app update the previous packs are invalidated and re-applied locally, so the UI must handle "update in progress". [P] https://developer.android.com/guide/playcore/asset-delivery
- **Verdict:** Applies if the audio is **bundled**: ship the verified recordings as `install-time` for the active language and `fast-follow`/`on-demand` for other languages and large image sets. This keeps "offline-first with verified recordings bundled in the APK" (owner memory) and removes the server entirely. If the APK grows past comfort, PAD is Google's free CDN, which fits "free forever" and "no server to run". Note that it makes updates depend on Play (the family-signed tablet APK path in ADR 0001/0010 needs a separate decision), and Play Console would show Play-delivered packs in Data safety only as Google-side processing. [I]

### 5.2 Online audio (Q4) and caching (Q5)

- The offline-first guide's pattern for the one network dependency: repository owns it, the local copy is the only thing the UI reads, fetch under good conditions (Wi-Fi, charging), retry with exponential backoff, treat failure as normal. [P] offline-first page.
- Media3: for a pre-downloadable set use `SimpleCache` with `NoOpCacheEvictor` (a download cache must not evict); for opportunistic caching use an LRU evictor with a byte cap; `SimpleCache` owns its directory, allows one instance per directory and must be deleted with `SimpleCache.delete`. [P] https://developer.android.com/media/media3/exoplayer/downloading-media
- For short spoken prompts a plain file cache keyed by `(contentId, language, voiceId, text-hash)` is simpler than Media3 and is enough. [I]
- **Best practices distilled:**
  1. Audio is **content-addressed**: key = hash of (normalised text, language, voice, provider/model). Same key never fetched or generated twice. This answers Q5 and also gives the Q10/Q11 provider-swap story (a new provider produces a new key; old audio still plays).
  2. Resolve in this order: bundled > cached > (optional) network > **graceful silence** (text is still readable). Never block play on audio.
  3. Pre-fetch a whole part on Wi-Fi when the child opens it, not word-by-word during play; give the parent a visible cache size and a "clear" button. Cap cache with LRU.
  4. Every online fetch must carry no identifier, no cookie, no query containing the child's progress or name; same host for all; HTTPS; no third-party SDK. Disclose in the privacy policy and Data safety. [P/I]
  5. Strongest option for the values: remove the exception entirely by bundling reviewed recordings (PAD or APK) and keep online only as an _update_ channel for new parts. **Verdict (Q4): Adapt** (keep online as optional, aim for bundled-first). **Verdict (Q5): Applies.**
- If TTS output is from a hosted provider, check provider terms on disclosure and redistribution. OpenAI's TTS guide says its usage policies require telling end users the voice is AI-generated; provider terms differ and change. [S] https://developers.openai.com/api/docs/guides/text-to-speech . Record, per audio asset, provider, model, date, licence/terms link. [I]

---

## 6. Localisation (Q9) including RTL and Indic scripts

From the Android localisation docs [P] https://developer.android.com/training/basics/supporting-devices/languages and https://developer.android.com/guide/topics/resources/string-resource :

- Keep all culture-specific resources out of code, in `values-b+xx` resource folders; `res/values` is the fallback.
- **RTL:** set `android:supportsRtl="true"`; use `start/end` not `left/right`; `-ldrtl` resources; `autoMirrored` only for simple drawables; test with "Force RTL layout direction"; ask real RTL users. Some elements (digits, embedded Latin) stay LTR inside RTL text.
- **Bidi:** wrap inserted text with `BidiFormatter.unicodeWrap()` whenever text of unknown direction goes into a localised message (e.g., a French word inside an Arabic prompt, or a worksheet answer inside an instruction).
- **Digits:** format numbers with format strings (locale digits); for machine-readable use (SQL, JSON, IDs) use `Locale.US`/`ROOT`. Hindi and Arabic locales can render different digit sets, so a maths game must decide on purpose whether to show 7 or ७ or ٧ (it is a pedagogical decision, not just a technical one: Indian curricula and Arabic-speaking schools differ, and Belgium/India curricula use Latin digits in practice [I]); parse answers in either digit set. Android ICU `NumberingSystem` and `NumberFormat` exist for this. [S] https://developer.android.com/reference/android/icu/text/NumberingSystem
- **Plurals:** use `<plurals>` with CLDR categories (`zero/one/two/few/many/other`); give `one` and `other` as a developer and let translators add the rest; always include the number in the string; for sentences with several variables use positional args (`%1$s`) so translators can reorder; on API 24+ ICU `MessageFormat` is more powerful. Do not use plurals for "Inbox (12)"-style toggles.
- **Per-app language:** Android 13+ per-app language (`localeConfig`, `LocaleManager`/AppCompat) lets a child or parent pick the app language independent of the system language. Directly relevant to a family tablet where the system language is not the child's.
- **Fonts:** Noto is Android's standard typeface for scripts Roboto lacks; Devanagari and Arabic have dedicated Noto fonts and "UI" variants for tight vertical space. [S] https://fonts.google.com/noto/use . Don't rely on the device having a child-friendly or complete font: test real devices, and consider bundling one for each shipped non-Latin script (size cost small).
- **Content is not UI strings.** Two layers exist: (1) app chrome (buttons, messages) in Android resources; (2) game content (questions, answers, audio) as data per language. Keeping them separate is what lets worksheets be added without a code release. GCompris puts translation and voice-recording as contributor how-tos, i.e., both layers are first-class. [S]

**Verdicts:**

- **Q9 (language agnostic): Applies/Adapt.** Make the _engine_ language-neutral (no French strings, no plural logic, no left/right, no ASCII-digit assumptions in Java) and the _content_ language-owned (each language has its own game files, because a fr-BE worksheet is not a translation of an en-IN worksheet, as the existing games per language show). Don't translate content by key unless the game is truly the same across languages (counting, shapes). Define a small per-language capability record (script, direction, digit set, accepted-answer normalisation, plural categories, TTS voice). [I]
- **Answer normalisation is a Q9 hotspot** and no source covers it: case, accents (é vs e), apostrophes, Dutch IJ, Arabic diacritics (tashkeel), Devanagari conjuncts and zero-width joiners. Use Unicode normalisation (NFC/NFKC) and per-language rules in data, test with native speakers. [I]

---

## 7. AI in the pipeline (Q10, Q11) and AI-generated content review

### 7.1 What the sources say

- **Play AI-Generated Content policy:** generative AI apps must not produce offensive content; must include in-app reporting for flagging; Google advises testing with adversarial prompts. [P/S] https://support.google.com/googleplay/android-developer/answer/14094294 and https://android-developers.googleblog.com/2024/06/enabling-safe-ai-experiences.html. It does **not** address children's apps specifically (the Families page does not mention AI). It excludes apps that only host AI content.
- WorksheetPlay uses AI at **authoring time** (build-time), with a human check (Aperçu) and language-review skills, and ships static output. That likely places it **outside** the policy's "generative AI app" definition (no AI feature runs on the device). [I - confirm with Play Console answers]. Nonetheless the spirit (human review, a way to report errors) applies.
- **UNICEF 3.0:** safety, privacy, fairness, transparency, accountability, children's best interests. [P] **5Rights AI code:** lifecycle risk process. [S]
- **Duolingo's public line:** humans write, AI assists, humans review; scale gains were real but drew public quality criticism. [S]
- **GCompris refuses AI-generated code contributions.** [S] A reminder that some open-source communities will not accept AI output; relevant to licence and provenance if the repo is ever opened to contributors.

### 7.2 Distilled practices for AI-generated educational content

1. **Provenance record per asset and per game:** generator (provider, model/version), prompt/template version, date, reviewer, review date, language reviewed by. Needed for Q10/Q11 (switching provider), for audits, and for transparency. [I]
2. **Two-stage review, different reviewers:** a deterministic check (schema, answer key verified by code, reading-level, forbidden words, image has no text artefacts) then a human check in the real UI (the existing Aperçu tablet check) by a fluent speaker. Per-language skills already exist in the repo; keep them mandatory for each language added (hi, ar, es need a fluent reviewer, not the author). [I]
3. **Ground truth outside the model:** answers for maths/conjugation computed or looked up from a reviewed table, not accepted from the model.
4. **Never generate at runtime for children** (no on-device or online generation): keeps no-personal-data, offline, deterministic and out of the Play AI policy. [I]
5. **Fail closed:** a game with no recorded review does not ship (CI gate on the provenance file). Fits repo's CI culture.
6. **Disclosure:** state in the store listing/about screen that content is AI-assisted and human-reviewed (UNICEF transparency; some TTS provider terms require disclosing a synthetic voice).
7. **Report-an-error route for parents** that needs no account (mailto/issue link behind the parent gate). Mirrors Play's reporting expectation without collecting data. [I]

### 7.3 Provider independence and cost (Q10) and separate providers (Q11)

No primary source gives a best practice for "provider independence" in a non-profit kids' app; what exists is general: Android's offline-first guide's repository/data-source separation (swap the network source without touching the UI) [P], and Play's/provider's terms vary. My distillation [I]:

- **Put each capability behind a thin interface in the _authoring tool_, not in the app:** `TextGenerator`, `Image`, `Speech` (TTS), `Transcribe` (STT), with provider-specific adapters; the app only ever sees finished files and a manifest. The app has **zero** AI SDKs, so a provider change never needs an app release. This is the cleanest answer to both Q10 and Q11.
- **Different providers per capability is normal** (best TTS for fr-BE/nl-BE is not necessarily the best image model). The cost is one adapter and one provenance field each. Choose by (quality in that language) > (licence/redistribution terms) > (price). Bundle-time pricing matters less than quality because output is generated once per asset and cached forever (content-addressed, section 5.2).
- **Cost policy:** generate once and cache by content hash; use batch/async endpoints where the provider offers a discount; set a per-month spend cap and a dry-run mode that prints expected calls before any paid call (the repo already has a `gemini-calls` skill; a provider-neutral version is the generalisation); never regenerate to "improve" an approved asset without a changed input.
- **Pin and record model versions;** model deprecations are routine, so a manifest that records `model` and `date` lets you reproduce or deliberately replace.
- **Licence/ToS check at selection time,** especially for voices (disclosure requirement above), for image output (rights to ship in a free app, no real-person likeness), and for transcripts of children's speech (STT on children's voices would be personal data: **do not** do STT on children's recordings; use STT only on adult-recorded or synthetic material in the authoring tool). [I]
- **Fallback chain for authoring:** if a provider is down or expensive, a second provider can fill in, but only after the same human review; do not mix voices within one game. [I]

**Verdicts:** Q10 **Applies** (authoring-side interfaces, caching, spend caps, provenance). Q11 **Applies** (separate adapters per modality). Runtime AI in the app: **Not applicable** and should stay so.

---

## 8. Master list of best practices with fit verdicts

Legend: **A** = Applies, **Ad** = Adapt, **N/A** = Not applicable. Owner questions in brackets.

| #   | Practice                                                                                                                       | Source                                      | Fit                                                        | Q          |
| --- | ------------------------------------------------------------------------------------------------------------------------------ | ------------------------------------------- | ---------------------------------------------------------- | ---------- |
| 1   | Separate UI from data; one source of truth per data type; avoid logic in Activities                                            | Android architecture [P]                    | A (principle), Ad (no need for Hilt/Flow)                  | Q3, Q6     |
| 2   | Local data is the canonical source; the UI never reads the network                                                             | Android offline-first [P]                   | A                                                          | Q4, Q5     |
| 3   | Distinct models for stored, transported and presented data; mappers at the boundary                                            | offline-first [P]                           | A                                                          | Q3, Q9     |
| 4   | Sync, write queues, conflict resolution                                                                                        | offline-first [P]                           | N/A (no accounts, no server state)                         | -          |
| 5   | Version stored progress; migrate, don't reset; test each upgrade path; avoid destructive fallback                              | Room migrations [P]                         | A                                                          | Q3         |
| 6   | Stable content IDs; progress keyed by ID + content version                                                                     | Anki note/card model [P/I]                  | A                                                          | Q1, Q3, Q6 |
| 7   | Decide on Auto Backup explicitly (rules file); it is the only no-account cross-device path                                     | Android Auto Backup [P/S]                   | Ad                                                         | Q3         |
| 8   | Content as data with templates generating instances; presentation separate                                                     | Anki [P]                                    | A                                                          | Q1, Q6     |
| 9   | Varied presentation aids transfer; selection policy separate from item bank                                                    | ASSISTments RCT, adaptive-practice work [S] | Ad                                                         | Q1         |
| 10  | Generated items need verification; LLM items reached "usable" far more often than "ready"                                      | AIME-con 2026 WIP [S]                       | A (verify with code and human)                             | Q1, Q10    |
| 11  | Asset registry; reuse by reference; flag language-neutral images                                                               | Anki/offline-first [I]                      | A                                                          | Q2, Q9     |
| 12  | Recommend, don't lock; keep a free-choice library beside any suggested path                                                    | Khan Academy Kids [S]                       | A                                                          | Q8         |
| 13  | Linear locked path (Duolingo ABC, Lingokids Lessons)                                                                           | Common Sense / Lingokids [S]                | N/A (conflicts with non-pressure and worksheet-driven use) | Q8         |
| 14  | Mastery shown as information, not as a gate; parent-set level optional                                                         | Khan Kids, DEC99 in repo doc [S]            | A                                                          | Q8         |
| 15  | No streaks, timers, currencies, push alerts, autoplay                                                                          | EC DSA guidelines, ICO, repo R7 [P]         | A (already adopted)                                        | Q8         |
| 16  | Filters: independent facets, recomputed from the full set, "show all", no dead ends                                            | general UI [I]                              | Ad                                                         | Q7         |
| 17  | Play Families: no identifiers, approved SDKs only, truthful Data safety                                                        | Google [P]                                  | A                                                          | Q4         |
| 18  | Apple Kids rules (no 3rd-party analytics/ads; parental gate for external links) as the benchmark                               | Apple [P]                                   | A (in spirit)                                              | Q4         |
| 19  | Minimum data, no nudges toward less privacy                                                                                    | ICO [P]                                     | A                                                          | Q4         |
| 20  | Teacher Approved                                                                                                               | Google [S]                                  | N/A for now                                                | -          |
| 21  | Bundle first; PAD `install-time`/`fast-follow`/`on-demand` for size; handle missing/invalidated packs                          | Android PAD [P]                             | Ad                                                         | Q4, Q6     |
| 22  | Online fetch on Wi-Fi under good conditions, retry with backoff, play never blocked                                            | offline-first [P]                           | A                                                          | Q4         |
| 23  | Content-addressed audio cache (text+language+voice+model); LRU cap for opportunistic cache; no-evict cache for downloaded sets | Media3 [P] / [I]                            | A                                                          | Q5         |
| 24  | Audio fallback ladder: bundled > cached > network > silent text                                                                | [I]                                         | A                                                          | Q4, Q5     |
| 25  | Per-language capability record; engine has no hard-coded language                                                              | Android localisation [P] / [I]              | A                                                          | Q9         |
| 26  | Resources in `values-b+xx`; content per language as data                                                                       | Android [P]                                 | A                                                          | Q9         |
| 27  | `supportsRtl`, `start/end`, `BidiFormatter.unicodeWrap`, force-RTL test, native RTL tester                                     | Android [P]                                 | A when `ar` is added                                       | Q9         |
| 28  | Plurals by CLDR category, numbers in strings, positional placeholders                                                          | Android [P]                                 | A                                                          | Q9         |
| 29  | Locale digits for display, `Locale.US` for machine strings; accept either digit set as input                                   | Android [P] / [I]                           | A                                                          | Q9         |
| 30  | Per-app language setting (Android 13+)                                                                                         | Android [P]                                 | A (family tablet)                                          | Q9         |
| 31  | Bundle/verify fonts for Devanagari and Arabic (Noto + UI variants)                                                             | Google Fonts [S]                            | Ad                                                         | Q9         |
| 32  | Per-language answer normalisation rules in data (Unicode, diacritics)                                                          | [I]                                         | A                                                          | Q9         |
| 33  | Provenance per generated asset (provider, model, prompt version, reviewer)                                                     | [I], UNICEF transparency [P]                | A                                                          | Q10, Q11   |
| 34  | AI only at authoring time; app has no AI SDK, no runtime generation                                                            | [I], Play AI policy scope [P]               | A                                                          | Q10, Q11   |
| 35  | Provider adapters per modality (text, image, TTS, STT) behind interfaces in the tool                                           | Repository/data-source separation [P] / [I] | A                                                          | Q10, Q11   |
| 36  | Generate once, cache by hash, spend caps, dry-run, batch pricing, pinned model versions                                        | [I]                                         | A                                                          | Q10        |
| 37  | Check provider terms: TTS disclosure, image rights; no STT on children's voices                                                | OpenAI TTS guide [S] / [I]                  | A                                                          | Q11        |
| 38  | Human review in the real UI by a fluent speaker; deterministic answer checks outside the model; fail-closed CI gate            | Duolingo human-in-loop [S] / [I]            | A                                                          | Q10        |
| 39  | Parent report-an-error route without an account                                                                                | Play AI policy spirit [S] / [I]             | Ad                                                         | Q10        |
| 40  | Modularise only as far as visibility and delivery need; avoid too-fine granularity                                             | Android modularisation [P]                  | Ad                                                         | Q6, Q9     |
| 41  | Real-device tests for Indic and Arabic text rendering; screenshot tests per locale                                             | Android [P] / repo ADR 0003                 | A                                                          | Q9         |

---

## 9. Mapping to the owner's questions

- **Q1 Variations per question:** Rows 8, 9, 10. Use templates plus reviewed pools; computed answers for maths/conjugation; seeded, no-immediate-repeat selection; avoid free generation for language meaning. Keep the number of variants a data property.
- **Q2 Image reuse:** Rows 11, 33. Asset registry with IDs, language-neutral flag, provenance; images referenced, never copied; avoid text inside images.
- **Q3 Scores across versions:** Rows 5, 6, 7. Stable IDs, content version, schema version, migration tests, explicit backup rules. Policy for a changed game: keep old best under the old content version and show it as "earlier version", or invalidate only if the questions' difficulty changed; do not silently reset (a parent-visible choice, not a source-backed rule [I]).
- **Q4 Online audio:** Rows 2, 17-19, 21, 22, 24. Bundled-first; if online, one static host, no identifiers, on Wi-Fi, never blocking play; list in Data safety.
- **Q5 Audio caching:** Row 23. Content-addressed file cache; no-evict for a downloaded set, capped LRU otherwise; parent can see size and clear.
- **Q6 Many exercises:** Rows 1, 6, 8, 21, 40. Catalogue index with IDs and tags; part-sized units; PAD for size; resist many Gradle modules.
- **Q7 Filters narrowing each other:** Row 16 (no external source).
- **Q8 Locking levels:** Rows 12-15. Suggest, don't lock; keep a free library; any gating is parent-set and off by default.
- **Q9 Language agnostic:** Rows 25-32, 41. Engine neutral, content per language, capability record, RTL and digit rules, per-app language, normalisation.
- **Q10 AI provider independence and cost policy:** Rows 10, 33-39. Authoring-side adapters, provenance, hash cache, caps, pinned versions, human gate.
- **Q11 Separate TTS/STT/image providers:** Rows 34, 35, 37. One adapter per modality; select by language quality and terms; never mix voices in a game; no STT on children.

---

## 10. Source list (all accessed 2026-12-12)

Primary (read directly in this session):

- Android app architecture: https://developer.android.com/topic/architecture
- Offline-first: https://developer.android.com/topic/architecture/data-layer/offline-first
- Modularisation: https://developer.android.com/topic/modularization
- Play Asset Delivery: https://developer.android.com/guide/playcore/asset-delivery
- Room migrations: https://developer.android.com/training/data-storage/room/migrating-db-versions
- Localisation and RTL: https://developer.android.com/training/basics/supporting-devices/languages
- String resources and plurals: https://developer.android.com/guide/topics/resources/string-resource
- Media3 downloading/caching (via search result text): https://developer.android.com/media/media3/exoplayer/downloading-media
- Auto Backup (search result text): https://developer.android.com/identity/data/autobackup
- Google Play Families policy: https://support.google.com/googleplay/android-developer/answer/9893335
- Google Play AI-Generated Content policy: https://support.google.com/googleplay/android-developer/answer/14094294 and https://android-developers.googleblog.com/2024/06/enabling-safe-ai-experiences.html
- Apple App Review Guidelines (read first 100k of 114k chars): https://developer.apple.com/app-store/review/guidelines/
- ICO nudge techniques: https://ico.org.uk/for-organisations/uk-gdpr-guidance-and-resources/childrens-information/childrens-code-guidance-and-resources/age-appropriate-design-a-code-of-practice-for-online-services/13-nudge-techniques/
- European Commission DSA minors guidelines: https://digital-strategy.ec.europa.eu/en/library/commission-publishes-guidelines-protection-minors
- UNICEF Guidance on AI and Children: https://www.unicef.org/innocenti/reports/policy-guidance-ai-children
- Anki manual: https://docs.ankiweb.net/templates/intro.html , https://docs.ankiweb.net/studying.html
- GCompris: https://invent.kde.org/education/gcompris/-/raw/master/README.md , https://gcompris.net/index-en.html

Secondary / search-snippet only:

- Khan Academy Kids Learning Path: https://khankids.zendesk.com/hc/en-us/articles/360041615571
- Lingokids Lessons: https://help.lingokids.com/hc/en-us/articles/18982608761106-Lessons
- Common Sense Media on Duolingo ABC: https://www.commonsensemedia.org/app-reviews/duolingo-abc-learn-to-read
- Duolingo on AI and experts: https://blog.duolingo.com/how-duolingo-experts-work-with-ai
- PBS Kids Games listing/review: https://apps.apple.com/us/app/id1050773989 , https://pixalate.com/blog/app-review-series-pbs-kids-games
- Teacher Approved: https://support.google.com/googleplay/android-developer/answer/10075896
- 5Rights Children & AI Design Code: https://5rightsfoundation.com/resource/children-ai-design-code/
- OpenAI TTS guide: https://developers.openai.com/api/docs/guides/text-to-speech
- Mastery/affect papers: https://escholarship.org/content/qt4rd5s8r1/qt4rd5s8r1.pdf , https://myweb.fsu.edu/vshute/pdf/Emo.pdf
- LLM item quality: https://aclanthology.org/2026.aimecon-wip.47.pdf
- Noto fonts: https://fonts.google.com/noto/use
- Android ICU numbering: https://developer.android.com/reference/android/icu/text/NumberingSystem

Suggested follow-ups if the review needs firmer evidence: read GCompris's activity data format directly; read the EC guidelines PDF text for paragraph references; look for peer-reviewed work on autonomy vs gated progression in children's educational games (SDT); read Android's Auto Backup page for DataStore coverage; check each chosen TTS/image provider's current terms before use.
