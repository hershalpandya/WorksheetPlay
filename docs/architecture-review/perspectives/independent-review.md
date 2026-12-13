<!-- Raw report of the independent Opus review of these pages, 2026-12-12. Its Must and Should fixes were applied; see plan.html's log. -->

# Independent review of docs/architecture-review/

References to the former worksheet authoring skill describe the workflow before create-game.

Reviewer: independent Opus agent, read-only. Date: 2026-12-12.
Scope: plan.html, findings.html, diagrams.html, possibilities.html, audio-hosting.html and perspectives/*.md, checked against the code, ADRs, skills, GLOSSARY.md and the owner's original request (plan.html, "The original request").

Overall: the review is careful, mostly accurate on code facts, and answers all eleven questions. The weak points are not in the code analysis. They are in what "ready to advertise" means. The review assumes Google Play distribution but does not say that this overturns ADR 0001 and ADR 0010. It also misses two facts that change the ranking: the target-API requirement (already missed, according to the repo's own research) and the fact that agents, not the parent, approved almost every clip already shipped.

---

## 1. Accuracy: spot-checked claims

### Verified correct (24 checks)

| Claim                                                                                                                                     | Evidence                                                                                             |
| ----------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------- |
| Variation cap of 2 at `GameDefinition.java:162` and `:271`                                                                                | `sets.length() > 2`, `entries.length() > 2`                                                          |
| Saved-place cap at `ExerciseProgress.java:171`                                                                                            | `variant < 0 \|\| variant > 2`                                                                       |
| Python cap at `game_format.py:233`                                                                                                        | `1 <= len(variations) <= 2`                                                                          |
| `getPreferences(MODE_PRIVATE)` at `MainActivity.java:142`                                                                                 | exact                                                                                                |
| A new revision replaces the best score, `LocalData.java:414–417`                                                                          | `old.getInt("revision") != revision` forces a replace                                                |
| « Ancienne version terminée » still shown                                                                                                 | `petitsPas/res/values/strings.xml:103`                                                               |
| Card picture tied to game id, `Look.java:60`                                                                                              | `"art/games/" + gameId + ".webp"`                                                                    |
| Clip-key scheme copied in 4 places (`MainActivity.java:1645`, `CatalogueFilter.java:102`, `release_snapshot.py:54`, `game_format.py:210`) | all present. A fifth copy exists: `read_aloud.py:142` validates keys with `[a-z0-9]+(?:-[a-z0-9]+)*` |
| Non-Latin letters stripped, `CatalogueFilter.java:105`                                                                                    | `replaceAll("[^a-z0-9]+", "-")`                                                                      |
| ASCII parent check, `MainActivity.java:675`                                                                                               | compares to `String.valueOf(int)`                                                                    |
| Hard-coded timer units, `PlayTimer.java:41–43`                                                                                            | `" s"`, `" min "`, `" h "`                                                                           |
| Matching board forced LTR, `MainActivity.java:1299`                                                                                       | `LAYOUT_DIRECTION_LTR`                                                                               |
| Filter callers at `MainActivity.java:1029` and `:1041`                                                                                    | exact. The only two callers                                                                          |
| Only `ReadAloudPlayer` touches the asset audio (39–41, 63, 124)                                                                           | exact                                                                                                |
| 29 Petits Pas games, 868 KB; manifest 2.1 MB; audio 73 MB                                                                                 | `du` and `ls` agree                                                                                  |
| 135 duplicated clip texts in Petits Pas                                                                                                   | 135 extra clips over 78 repeated texts                                                               |
| Kleine Stapjes and Little Steps about 866 clips, 26 MB each                                                                               | 864 and 866, 26 MB each                                                                              |
| `allowBackup=false`, every domain excluded for cloud and device transfer                                                                  | `data_extraction_rules.xml`                                                                          |
| 7 local skills + 39 imported in `skills-lock.json`                                                                                        | 46 folders, 39 lock entries                                                                          |
| No CODEOWNERS, no tracked `.claude/settings.json`                                                                                         | confirmed                                                                                            |
| the former worksheet authoring skill line 75 "all four looks"; lines 44–51 three forms                                                    | confirmed                                                                                            |
| `pick-up-github-issue` 34–38 agent review stands in for approval; it merges itself                                                        | confirmed                                                                                            |
| `SECURITY.md` is the GitHub template                                                                                                      | confirmed                                                                                            |
| `MainActivity` about 2,100 lines; `child-selection-privacy-proposal.md` stale ("no child profiles yet")                                   | 2,103 lines; line 3                                                                                  |

### Wrong, outdated or overstated

1. **Must fix: "targetSdk 35 may soon be too old" / "check Play's current target-API deadline"** (findings, recommended order step 1; possibilities). The repo's own `docs/google-play-research.md` (checked on 2 December 2026) says new apps must target API 36 since 31 August 2026. The build targets 35 (`app/build.gradle:146`), and androidx.core 1.17 needs compileSdk 36 (`app/build.gradle:240`). The problem is current, not "soon". It is also a code and test change (new SDK behaviours, a dependency bump), so "mostly not architecture" understates the work before advertising. The same doc names a second step with a long lead time that the review omits: a personal Play account needs a closed test with 12 testers for 14 days.

2. **Should fix: clip count 2,493** (plan log, diagrams.html, audio-hosting.html). The correct count is **2,492** clips. The folder holds 2,492 MP3 files plus `manifest.json`, and the manifest has 2,492 entries. findings.html uses 2,492. Make all pages agree.

3. **Should fix: "No permissions at all in the manifest and a single dependency"** (findings "What makes the app easy to extend", plan log, possibilities "No permissions; no SDKs"). This is true of `app/src/main/AndroidManifest.xml` but not of the shipped app. The merged release manifest (`app/build/intermediates/merged_manifest/petitsPasRelease/.../AndroidManifest.xml:11–15`) declares and uses the signature-level `…DYNAMIC_RECEIVER_NOT_EXPORTED_PERMISSION`. It also adds the `androidx.startup` provider and the ProfileInstaller receiver. androidx.core also brings in the Kotlin standard library and coroutines. ADR 0002 documents all of this. The privacy claim still holds (no INTERNET, no dangerous permission). The proposed "CI test pinning the permission list" must check the **merged** manifest and allow that one permission. Otherwise it is a test of the wrong file.

4. **Should fix: "a new provider would today invalidate all 2,492 Petits Pas approvals"** (findings Q10). `read_aloud.py:148` rejects a clip only when its settings are missing from `voice_settings()`. _Adding_ a provider means extending that list, and old approvals stay valid. Approvals break only when the model constants are _replaced_ or removed. The real point is narrower: the allowed list is code, not data, and approvals are tied to Gemini model names.

5. **Should fix: "gemini-calls … already drift from gemini_limits.py (1 December vs 11 December)"** (findings, per-skill table). `gemini_limits.py:21–22` says the 11 December reading confirmed the same RPMs and that the per-day figures "are still the 1 December reading". The numbers agree. The duplication risk is real, but no drift has happened yet. Reword as "duplicated, so it will drift".

6. **Should fix: "No candidate conflicts with an existing ADR, except … ADR 0007"** (findings, deepening section). Several recommendations contradict or extend ADRs without saying so:
   - **ADR 0001** ("Keep Petits Pas on one family tablet"): advertising to other families is exactly the change it rules out. `docs/google-play-research.md` says so explicitly, and `perspectives/arch-skill.md:136` raised it. The findings never mention it.
   - **ADR 0010** (family-signed APKs on public GitHub Releases, version code = run number + 100): Play Families forms, Play Asset Delivery, "consider Play App Signing" and the 80-game limit all assume Play distribution. The review never states that the distribution channel is a decision to make, nor how family-signed sideloaded installs would move to Play-signed ones.
   - **Device-to-device transfer** (possibilities "Adapt"; findings Q3) reverses the `device-transfer` exclusions in `data_extraction_rules.xml` and touches ADR 0001's untested-transfer clause.
   - **Online audio** reverses the documented stance that the app never calls out (`docs/game-art.md`). The review says it would need an ADR, which is good, but that belongs in the ADR-conflict sentence too.

7. **Must fix: plan.html says the independent review is done** ("a fresh Opus agent reviewed every page and its corrections were applied; its report is kept in perspectives"). It links twice to `perspectives/independent-review.md`, which does not exist. Update the status once this report is in, and add the file or fix the link.

8. **Nit: the Q7 "change at its two callers"**. Only the choice list (`:1041`) should get the narrowed games. The label lookup at `:1029` needs the full list or a guard, or a chosen value that was just narrowed away returns `null`. The review says to drop the stale choice, which covers this, but "both callers" reads as "change both the same way".

9. **Nit: Hindi is grouped with RTL** ("force-RTL screenshots (with hi/ar)" in the testing row and possibilities). Hindi is left-to-right. It needs Devanagari shaping and font checks, not RTL.

---

## 2. Completeness against the brief

- **All of Q1–Q11 get a clear verdict.** The Q10 sub-questions (any major provider? apply its rate, total-call and cost policy?) are answered. **Good.**
- **Perspectives**: app developer, security, tech stack, best practices, the architecture skill (followed by hand because it is `disable-model-invocation: true`), a general analysis, and the skills follow-up. All present. **Nit:** the skill's last step (grilling through the chosen candidate) was not done. Tell the owner they can run `/improve-codebase-architecture` themselves to do it.
- **Must fix: the agent-approval finding is framed as a future risk, but it is current practice.** Per the audio manifests: in Petits Pas, 2,440 of 2,492 clip approvals are by agents ("Claude (transcript check delegated by the parent)", "Codex …"). Only 52 are by the parent. Kleine Stapjes is 862 of 864, and Little Steps is 866 of 866. The review's "keep parent approval for anything a child hears or sees" would reverse established practice and cost thousands of re-approvals. Re-state this as a decision: what exactly the delegated transcript check guarantees, and whether that is enough for public advertising. Do not present it as a guardrail for later.
- **Should fix: accessibility is missing from findings and possibilities.** `perspectives/app-dev.md:331–334` found real gaps: few explicit content descriptions, custom read-aloud drawables without accessible state, possible TalkBack double announcement, and an unmirrored back arrow. The project also does not test with TalkBack. Play Families and a public audience make this relevant before advertising.
- **Should fix: distribution channel and signing identity** (see 1.6). This is the most important missing decision. Once strangers install the family-signed GitHub APKs, moving them to Play needs either uploading the family key to Play App Signing or making them reinstall and lose progress.
- **Should fix: data deletion and retention for the privacy policy.** `deleteChild` deletes atomically (security.md:34), and uninstalling wipes everything. The review asks for a privacy policy but not for these facts, which the policy must state. Play's research doc lists "retention and deletion" as required content.
- **Nit: licensing.** Generated assets are already covered in `docs/third-party-notices.md` (Gemini terms). The review should say so, rather than imply nothing exists ("check each provider's terms"). The question of whether MIT suits the child-facing content and art is open and unmentioned.
- **Nit: testing** is covered (upgrade-from-previous-APK, permission pin, force-RTL). Good.

---

## 3. Curation against the values

The verdicts are consistent with kid-friendly, non-addictive, free, no personal data and offline: suggest rather than lock, drop streaks, crash SDKs, analytics, cloud sync and runtime AI. Points to tighten:

- **Should fix: Play Asset Delivery "no SDKs, no INTERNET permission"**. Install-time packs need no library. Fast-follow and on-demand packs ("when a parent picks that grade") need Google's Play Asset Delivery library, a second and proprietary dependency. That changes the "one dependency" story and also needs a Data safety check. Say which pack mode the recommendation means.
- **Nit: WorkManager for Wi-Fi-only downloads** adds another AndroidX dependency. Plain code would do for a parent-triggered download.
- **Nit: "behind the parent gate".** The app calls it a _parent check_ and its own docs say it is not security. Download consent and an email link both lean on it, so name it correctly and do not imply more than it gives.
- **Nit:** the agent-approval guardrail is the one recommendation that quietly conflicts with how the project works (see section 2).

---

## 4. Consistency between pages

- **Should fix:** 2,492 vs 2,493 (above).
- **Should fix: project name.** Every page says "WorksheetPlay". GLOSSARY.md and AGENTS.md call the repository **AppForKids** (the framework) and name the apps Petits Pas, Kleine Stapjes and Little Steps. Use the glossary terms, or explain the name once.
- **Nit: "progress" covers two glossary terms.** Q3 uses "progress" for both _results_ (best score) and the _saved place_. GLOSSARY.md separates them, and the recommendation (split LocalData into a results store and a saved-place store) depends on the distinction.
- **Nit: before-advertising list.** The plan log says the remaining pre-advertising work is "privacy policy, SECURITY.md and Play forms". The findings add the keystore backup, the target API and the stale proposal. Align the two.
- Skill counts (7 local, 39 imported) and the recommended order are consistent across pages. **Good.**

---

## 5. Judgement on the headline

"Architecture ready to advertise; version stored progress first": **I partly agree.** The code structure is ready. Content is data, AI runs only at authoring time, and there is no network. But versioned progress is not the most urgent item, and the urgency argument is overstated:

- A missing `schemaVersion` can be read as version 0 at any later time. The orphaned-file risk from `getPreferences` can also be migrated later by opening `getSharedPreferences("MainActivity", …)` once. Both are cheap now _and_ cheap later, as long as the change ships before `MainActivity` is split. Keep the change, but call it "do before the MainActivity split", not "expensive once families have data".
- What really becomes irreversible on advertising is **app identity and distribution**: the channel (Play or GitHub), the signing key and Play App Signing, the application ID, and how existing family installs update.

My ranking before advertising:

1. Decide distribution and signing (supersede ADR 0001, amend ADR 0010); back up the keystore.
2. Target API 36 plus its tests; start the Play closed test early if it is a personal account (14 days).
3. Privacy policy (including retention and deletion), SECURITY.md, Data safety, Families and content-rating forms.
4. Decide the delegated-approval policy for public content (it already covers 99% of clips).
5. An accessibility pass with TalkBack on the emulator.
6. Versioned progress and an explicit preferences name, before any MainActivity split.
7. Tolerate one bad game.

Then follow the review's order.

---

## 6. Readability and HTML

- **Must fix:** broken link `perspectives/independent-review.md` (×2 in plan.html).
- **Should fix: jargon for a non-expert owner.** "Seam", "adapter", "port", "deep or shallow module", "hypothetical seam", "content-addressed" and "ledger" appear without definition. Add a five-line "words used here" box to findings.html or diagrams.html.
- **Nit: navigation.** The addenda link only back to plan.html. possibilities.html links nowhere else, and diagrams links only to findings. The plan's question table does not link to the `#q1`…`#q11` anchors, which exist in findings. Code references are plain text, with no links to the ADRs (`../adr/0007-…md`).
- **Nit:** in the recommended order, step 4 ("Tolerate one bad game") lacks the bold lead the other steps have.
- **Nit:** a stray empty `docs/architecture-review/.claude/.cc-writes/` directory exists. git ignores it, but delete it before committing.
- The HTML is well formed (all five pages parse with no unclosed tags), every in-page anchor resolves, and `lang`/`title` are set. **Good.**

---

## Summary of fixes

**Must fix**

1. Target API: already required (API 36 since 31 August 2026, per `docs/google-play-research.md`), not "may soon". Add the 14-day closed-test lead time.
2. The agent-approval finding is current practice (more than 99% of clips are agent-approved). Reframe it as a decision, not a future guardrail.
3. plan.html claims the independent review was done and applied, and links a missing file.

**Should fix** 4. Name the distribution and signing decision; the ADR 0001 and ADR 0010 conflicts (plus the device-transfer rules and the online-audio stance) are unstated. 5. Use 2,492 clips everywhere. 6. "No permissions / one dependency" holds only for the source manifest; pin the _merged_ manifest. 7. "A new provider invalidates all approvals" is overstated. 8. The gemini-calls "drift" is only duplication so far. 9. Add accessibility to findings and possibilities. 10. Privacy-policy content: retention and deletion. 11. Play Asset Delivery fast-follow/on-demand needs a Google library. 12. The project name (WorksheetPlay vs AppForKids) and glossary terms. 13. Explain the jargon for the owner. 14. Re-rank: identity and distribution before versioned progress.
