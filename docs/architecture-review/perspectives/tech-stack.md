<!-- Raw subagent report from the 2026-12-12 architecture review. Kept as evidence; the curated conclusions are in ../findings.html. Claims here were not all re-verified. -->

# WorksheetPlay tech-stack review (research as of 12 Dec 2026)

Legend: [V] = verified from a source I fetched via search this session; [U] = unverified / from background knowledge, confirm before relying.
Repo facts observed (read-only): Java app, 40 Java files, plain Views, one Gradle flavor per app (petitsPas, littleSteps, kleineStapjes); audio is MP3 bundled in the APK assets (about 30 KB per clip: petitsPas 2,493 clips = 75 MB, littleSteps 867 = 26 MB, kleineStapjes 865 = 26 MB); `allowBackup="false"` with a `dataExtractionRules` file; scores in `LocalData.java` via SharedPreferences (profiles as a JSON string); Python scripts run on the maintainer's Mac only; the app never calls Gemini.

## Headline

The app is offline-first and the clips are small, so the cheapest sensible "server" is no server: keep clips in the APK now, and when the APK gets too big use Play Asset Delivery. If a server is ever wanted (clips updated without an app release), use Cloudflare R2 (free egress). Keep the Java/Views stack; switch only on the triggers in section 5.

---

## 1. Serving audio clips

### Workload model

2,000 clips x ~30 KB = about 60 MB per full download (the repo's real average is ~30 KB). 1,000 devices x 1 full download per release = about 60 GB egress, about 2 million GETs if each clip is fetched individually (1 if packed as one zip per game, which is better).

| Option                                                  | Free tier / key price                                                                                                                                                                                                                                   | Cost for the workload                                                           | Notes                                                                                                                                                                                                                                                                                    |
| ------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Play Asset Delivery (on-demand / fast-follow packs)** | No separate charge; Google serves it [V: 2020 launch post, nothing found contradicting]. Limits per Play Console help: 1.5 GB per pack, 4 GB cumulative for on-demand + fast-follow, 100 packs [V, but older docs say 512 MB/2 GB/50, so confirm live]. | $0                                                                              | No server, no IP logs of yours, offline after install, app-bundle only (AAB, which Play requires anyway). Needs distribution via Google Play: sideloaded APKs from `publish_apks.py` do not get packs (install-time packs are bundled in the APK only via bundletool). Ties you to Play. |
| **Play Feature Delivery**                               | Same infrastructure                                                                                                                                                                                                                                     | $0                                                                              | For code modules; overkill for audio. Use PAD instead.                                                                                                                                                                                                                                   |
| **Cloudflare R2**                                       | 10 GB-month storage, 1M Class A, 10M Class B free; egress $0 on every class; paid $0.015/GB-mo, $4.50/M A, $0.36/M B [V]                                                                                                                                | $0 (60 MB stored; 2M Class B reads under the 10M free)                          | Best server option. Public bucket via r2.dev (rate limited, dev only) or custom domain through Cloudflare. S3-compatible, so boto3 upload from the scripts.                                                                                                                              |
| **Backblaze B2**                                        | $6.95/TB-month; free egress up to 3x average stored data, then $0.01/GB; free via Cloudflare/Bandwidth Alliance partners [V; one page conflicts on whether the partner route is capped, confirm]                                                        | Direct: 60 GB far exceeds 3x of 0.06 GB, so about $0.60. Through Cloudflare: $0 | Needs a Cloudflare-proxied domain in front. More moving parts than R2 for the same result.                                                                                                                                                                                               |
| **AWS S3 + CloudFront**                                 | CloudFront always-free 1 TB/month and 10M requests; S3 to CloudFront transfer free [V]                                                                                                                                                                  | $0 within the free tier (S3 storage cents)                                      | Works, but AWS billing surprises and IAM complexity. CloudFront access logs are optional and off by default [U].                                                                                                                                                                         |
| **Google Cloud Storage**                                | Internet egress is roughly $0.08-0.12/GB after a small free allowance [U, not checked]                                                                                                                                                                  | about $5-7 per release [U]                                                      | Costlier than the above.                                                                                                                                                                                                                                                                 |
| **Firebase Storage**                                    | Needs the Blaze plan beyond limits; pages I saw conflict (about 1 GB/day download free then $0.12/GB; storage price $0.026 or $0.10) [V, conflicting]                                                                                                   | 60 GB in a day exceeds free; roughly $7                                         | Avoid: SDK, Google account coupling, and the price is worst of the list.                                                                                                                                                                                                                 |
| **GitHub Pages**                                        | 100 GB/month soft bandwidth, 1 GB site, rate limits possible; GitHub may ask you to use a CDN [V]                                                                                                                                                       | $0 but 60 GB is 60% of the soft cap for one release                             | Fragile if the app grows. Public repo only for free.                                                                                                                                                                                                                                     |
| **GitHub Releases assets**                              | No documented bandwidth cap that I found [U]; it is not an advertised CDN                                                                                                                                                                               | $0                                                                              | Convenient since `publish_apks.py` already publishes there; acceptable for a hash-pinned zip per game, but treat as best-effort. Unauthenticated API rate limits apply to the API, not to the asset download URLs [U].                                                                   |
| **jsDelivr over a GitHub repo/release**                 | Free open-source CDN [U]; file-size limit about 20 MB per file for GitHub fetches [U, my search did not confirm]                                                                                                                                        | $0                                                                              | OK for small packs, but a third-party CDN with no SLA.                                                                                                                                                                                                                                   |
| **Bunny CDN**                                           | $0.01/GB EU/NA, $0.03 Asia, $0.045 S. America, $0.06 Middle East/Africa, $1 monthly minimum [V]; cheaper Volume network [U]                                                                                                                             | about $0.60-1/month (EU/NA), up to $3.60 in Middle East/Africa                  | Simple and cheap, but the only paid one that is not free at this scale.                                                                                                                                                                                                                  |

### Logging and privacy

- PAD: Google handles the download as part of Play install; you get aggregate Play Console stats only. No IP logs at your end.
- R2/CloudFront/B2/GCS: edge or access logs contain client IPs. R2 has no per-request access logs by default [U]; Cloudflare analytics are aggregate. Do not enable CloudFront standard logging or GCS usage logs. A static manifest plus audio with no cookies, no query strings and no identifiers keeps it clean. Cloudflare's own CDN still processes IPs transiently; say so in the privacy note.
- In-app: use a plain `HttpURLConnection` with no custom headers and no analytics, so only IP and User-Agent leave the device; state this in SECURITY.md.

### Non-profit programs

- Cloudflare Project Galileo: free Business-level plan (DDoS, WAF, caching) for organisations in arts, human rights, journalism, democracy; 3,400+ sites in 120 countries [V]. A kids learning app probably does not qualify and R2 does not need it. [U: eligibility]
- Google for Nonprofits: needs a registered charity in an eligible country and Goodstack verification; Cloud credits are discretionary at Google's discretion; a $2,000 figure appears only in a third-party aggregator [V partly]. Fiscally sponsored organisations may not qualify [V, from the Indian FAQ page]. Not required for this design.
- AWS nonprofit credits (via TechSoup / Imagine Grants): my search returned nothing, so unverified. Not required.

### Audio format

Bundled clips are MP3 at about 30 KB each. Android decodes MP3, AAC, Ogg Vorbis and Opus natively (Opus in Ogg since Android 5, in MP4/Matroska/WebM per platform docs [U]); minSdk 23 is fine for all.

- Speech at 24 kHz mono: Opus at 24 kbps is transparent for speech; about 3 KB/s, so a 3 s clip is roughly 9-10 KB (vs MP3 at 48 kbps about 18 KB, AAC-LC 32-48 kbps about 12-18 KB) [U, my arithmetic].
- Recommendation: keep MP3 while bundled (zero risk, tested by the transcription checks). If you start downloading, re-encode to Opus (libopus via ffmpeg, 24-32 kbps, mono) for roughly 40-60% size saving; 2,000 clips drop from about 60 MB to about 25 MB. Caveat: the project verifies recordings by transcription, so re-encode only after approval and re-transcribe a sample. Gemini TTS returns raw PCM 24 kHz, so re-encoding from the PCM master is best; keep masters outside the repo.
- The `scripts/audio_clip.py` header parsing is MP3-specific and would need an Ogg/Opus path [from the repo].

### Recommendation (part 1)

1. Now: keep clips in the APK. Consider PAD only when the AAB passes about 150 MB base (Play's base size limit is 200 MB for the base module [U]; all three apps are far below it: 75 MB max).
2. If clips must update independently of releases: R2 bucket with a custom domain, one `manifest.json` + one zip (or Opus clips) per game, SHA-256 per file, immutable names (`clip-<hash>.opus`). Zero cost at this scale.
3. Do not use Firebase, GCS, or CloudFront logging for this.

---

## 2. Local caching on Android

| Approach                                           | Pros                                                                                                                                                                                                                                               | Cons                                                                                                                                                                                                       |
| -------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Media3 `SimpleCache` + `CacheDataSource`**       | Handles range requests, partial download, eviction (LRU or `NoOpCacheEvictor`), `DownloadManager`/`DownloadService` with a persistent index and network-constraint requirements [V: Android docs]                                                  | Pulls in Media3 (several hundred KB of dependencies), `StandaloneDatabaseProvider`, opaque on-disk format, no content-hash verification by default. Overkill for 30 KB files that are always played whole. |
| **Download to `filesDir` with manifest of hashes** | Simple, testable (the repo's test style), exact offline guarantee: "a game is playable iff every file in its manifest entry exists and its SHA-256 matches"; atomic via temp file + rename; works with the existing `MediaPlayer`/`SoundPool` path | You write about 150 lines (manifest parse, HTTP GET, verify, resume per file).                                                                                                                             |

Recommendation: files dir + manifest. Details:

- Manifest per game: `{game, version, files:[{name, size, sha256}]}`, itself served under a versioned name and pinned by a hash baked into the app (so a compromised bucket cannot swap audio).
- Prefetch when a game is opened on Wi-Fi (or a "Download this game" button), via `WorkManager` with `NetworkType.UNMETERED` and `setRequiresStorageNotLow`.
- Offline guarantee: bundle the starter set (the first game(s) per app) in the APK so first run needs no network; every other game shows "not downloaded" rather than failing midway; never block gameplay on a fetch (fall back to silent/text, as the app does today).
- Store under `getFilesDir()` (not cache dir, which the OS may purge); verify sizes at startup cheaply and hashes on download only.

---

## 3. Score persistence across versions

| Option                          | Fit                                                                                                                                                                                                               |
| ------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **SharedPreferences (current)** | Fine for a small JSON blob of profiles; synchronous, no schema, no error signalling; Google recommends DataStore instead [V]. Risk: your own JSON format versions.                                                |
| **DataStore**                   | Built-in `SharedPreferencesMigration`; async/Flow; Preferences DataStore has no schema, Proto DataStore has one [V]. Kotlin/coroutines-oriented; usable from Java via `RxJava`/`Guava` wrappers, which is clumsy. |
| **Room / SQLite**               | Right when you need queries (per-skill history, streaks), partial updates, integrity [V]; Room has versioned schemas with auto-migrations and exported schema JSON for migration tests [U]. Java supported.       |

Recommendation: stay on SharedPreferences for now but add an explicit `schemaVersion` integer and a tested migrate-on-load function (the existing `LocalDataProgressTest` is the right place). Move to Room when you need per-attempt history or per-question statistics (trigger: first feature that queries scores by skill/date). Skip DataStore: it adds Kotlin-flavoured APIs without the benefits of a real schema.

Backup / transfer: the manifest sets `allowBackup="false"` and has `dataExtractionRules`. Decide deliberately [facts about the mechanism are U]:

- Android 12+ `dataExtractionRules` separately configures cloud backup and device-to-device transfer. For a no-personal-data kids app, allow only `device-transfer` (family tablet replacement) and exclude cloud backup, or include the scores file in both if the family wants it; names are local profiles, which are personal data of a child, so keep cloud backup off by default and document it.
- If Room is adopted, include the DB (not the `-wal` files unless checkpointed; set `include` for `databases/` and exclude nothing else) and ensure the schema version in a restored DB may be older: Room migrations handle that, and a restore onto an older app version must not crash (use `fallbackToDestructiveMigrationOnDowngrade` deliberately or refuse).

---

## 4. AI provider independence

### Pattern

The scripts are already offline tooling, so the right abstraction is a ports/adapters layer inside `scripts/`:

- Ports: `SpeechSynthesizer.synthesize(text, language, voice) -> PCM`, `Transcriber.transcribe(audio, language) -> text`, `ImageGenerator.generate(prompt, size) -> PNG`.
- Adapters: `GeminiSpeech`, `OpenAISpeech`, `AzureSpeech`, `PiperSpeech`, etc. Provider differences (the repo notes that Flash-Lite TTS reads a style line aloud and rejects `systemInstruction`) belong inside the adapter, with per-adapter capability flags (`supports_style_prompt`, `supports_batch`, `max_chars`).
- Keep approvals provider-neutral: store `provider`, `model`, `voice`, `settings hash` with each approved clip (already done for Gemini); a clip is reusable regardless of provider once approved by ear and transcription.
- Policy objects wrap any adapter: `RateLimiter` (token bucket per provider per minute and per day), `QuotaLedger` (persistent JSON in the review folder: calls used, characters, cost; refuse before exceeding), `BudgetGuard` (max EUR per run, default dry-run print of estimated cost). The existing `gemini_limits.py` and `gemini_batch.py` are the seed; generalise with a `provider_limits.toml`.
- Prefer each provider's batch API when available (the repo reports Gemini Batch at half price, about 10 minutes for about 450 clips).

### Libraries

- LiteLLM (unified chat/embedding/image/audio calls, budgets and rate limits in its proxy) and OpenRouter (routing for text and image models) are good for LLM text. Their coverage of TTS and especially of native-audio Gemini TTS modalities is uneven [U, not checked this session]. For a maintainer-run script on a Mac, a 100-line adapter layer is lower risk than adding a gateway dependency; revisit LiteLLM if you add 3+ LLM text providers.

### TTS

| Provider                                            | Languages of interest                                                                                                                                                               | Notes                                                                                                                                              |
| --------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Gemini 3.8 Flash TTS / Flash-Lite TTS** (current) | Flash: 130 languages, Flash-Lite: 101, auto language detection [V from the model page]; Workspace post says Arabic, Hindi, Dutch added to 3.1 Flash TTS, French/Spanish already [V] | Batch half price (repo). Whether en-IN accent and Flemish are respected is by-ear only. Official per-language table not confirmed.                 |
| Google Cloud TTS (Chirp 3 HD / Neural2)             | fr-FR, fr-BE?, nl-BE, nl-NL, en-IN, hi-IN, ar, es-ES: broad [U]                                                                                                                     | Distinct voices for nl-BE and en-IN exist [U]; the best fit if you need a true Flemish voice. Free monthly character tier for standard voices [U]. |
| Azure Neural TTS                                    | fr-BE, nl-BE (voices Arnaud, Dena), en-IN, hi-IN, ar-_, es-_ [U]                                                                                                                    | Strong locale coverage including fr-BE and nl-BE; per-character pricing around $16/1M chars neural [U]; 0.5M chars free per month on F0 [U].       |
| ElevenLabs                                          | Multilingual v2/v3: fr, nl, hi, ar, es, en [U]                                                                                                                                      | Expressive but subscription priced; commercial-use terms and nonprofit discounts not verified.                                                     |
| OpenAI gpt-4o-mini-tts                              | Multilingual, no per-locale control [U]; about $0.015/min, $0.60 per 1M input tokens and $12 per 1M output audio tokens [V, aggregators conflict]                                   | Voices are English-tuned; accent weak for Flemish/en-IN.                                                                                           |
| Amazon Polly                                        | fr, nl (nl-BE Lisa?), hi, arb, es, en-IN [U]                                                                                                                                        | Cheap neural, basic expressiveness.                                                                                                                |
| Piper (offline, MIT)                                | Voices for fr, nl (incl. nl_BE), es, hi?, ar_JO [partly V from a listing; Hindi unverified]                                                                                         | Runs locally, no API cost, lower quality; good fallback and proof of independence.                                                                 |
| Kokoro (offline, Apache-2.0)                        | en, fr, es, hi, ja, zh, it, pt-BR; no Dutch or Arabic found [V, vendor sites only]; non-English may need an external phonemizer step [V, conflicting]                               | Quality good for 82M parameters but no nl/ar.                                                                                                      |
| Coqui XTTS                                          | Multilingual incl. fr, nl, es, ar, hi [U]; project is unmaintained and its licence is non-commercial (CPML) [U]                                                                     | Avoid.                                                                                                                                             |

Language fit for fr, nl(-BE), en-IN, hi, ar, es: Gemini, Azure, Google Cloud TTS all cover all six; Azure and Google Cloud are the likeliest to offer regional voices (fr-BE, nl-BE, en-IN). Piper covers most offline.

### STT (used here only for the transcription check)

Whisper (local via whisper.cpp / faster-whisper, large-v3 or turbo) covers all six languages well and costs nothing [U]; Google STT and Azure Speech are strong for en-IN and hi; Deepgram supports fr, nl, hi, es, en-IN, but Arabic is weaker [U]. For this QA use, local Whisper is the best independent verifier (different vendor from the generator, so it catches Gemini's own mistakes).

### Images

Gemini image / Imagen, OpenAI gpt-image, Stability, and local SDXL/Flux: all work behind an `ImageGenerator` port. Local Flux/SDXL on a Mac is slow but free. Image style consistency (`clay.py`, `game_art.py`) matters more than the provider; store the style prompt and seed with each approved image.

### Quotas and budgets

- Token bucket per (provider, model) for RPM/TPM; daily and total-call counters in a ledger file committed to the review folder, not the repo.
- Estimate cost before a run from characters x price; require `--max-cost` for any call over a threshold; abort when the ledger would exceed it.
- Prefer batch for bulk; exponential backoff on 429 with jitter; idempotent keys (hash of text+settings) so reruns skip finished clips. The repo already de-duplicates identical texts.

---

## 5. Long-term stack: keep or change?

Observations: a 40-file Java app with plain Views, offline, content bundled, one codebase producing three apps through Gradle flavors, JVM tests. The expensive part of the project is content generation and review, which is Python; the Android side is thin.

| Alternative                     | Verdict                                                                                                                                                                                                                                           |
| ------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Kotlin (keep Views)**         | Reasonable incremental step: Kotlin and Java interoperate in one module; new files in Kotlin. Wins: null safety, coroutines (needed for DataStore/Flow), Google's samples and libraries are Kotlin-first (Compose, DataStore, Room KSP). No rush. |
| **Jetpack Compose**             | Better for rich, animated, accessible custom UI, but adds Kotlin, a compiler plugin and bigger APK/dex; Views are fully supported. Not needed for worksheet-style games unless UI iteration speed becomes the bottleneck.                         |
| **Flutter**                     | Only worth it if iOS is wanted soon; audio and accessibility behaviours differ; a rewrite of everything with no user-visible gain.                                                                                                                |
| **KMP / Compose Multiplatform** | Same: only for iOS. Shared game logic in KMP could be attractive later.                                                                                                                                                                           |

Recommendation: keep Java + Views + Gradle flavors + Python scripts. Make these small moves: allow Kotlin in the module (no conversion), add a `schemaVersion` to stored scores, add the provider ports in `scripts/`.

Triggers to change:

- iOS (or desktop/web) is requested by families: evaluate KMP for logic first; Flutter/Compose Multiplatform for UI only if more than one extra platform.
- You need Room/DataStore/Compose or a library dropping Java support: move new code to Kotlin.
- UI needs rich animation, drag-and-drop or accessibility semantics that the Views code makes costly (judge by a spike).
- More than about 100 Java files or a second maintainer who prefers Kotlin: migrate module by module.
- Play requires a newer compile/target SDK that a pinned library (the build file notes `androidx.core` 1.16.0 pinned because 1.17 needs compileSdk 36) blocks: handle by bumping SDK, not by switching stack.

---

## Unverified items to double-check before decisions

Play Asset Delivery current limits (conflicting sources); Backblaze partner-CDN cap; GCS egress rates; Firebase storage rates; AWS nonprofit credits; Google Nonprofits Cloud credit amount; per-locale voice availability in each TTS provider (fr-BE, nl-BE, en-IN); Piper Hindi; LiteLLM TTS coverage; Auto Backup details; Opus size estimates (my arithmetic).

## Sources

- https://developers.cloudflare.com/r2/pricing
- https://www.backblaze.com/pricing.md and https://www.backblaze.com/blog/backblaze-and-cloudflare-partner-to-provide-free-data-transfer/
- https://developer.android.com/guide/playcore/asset-delivery and https://support.google.com/googleplay/android-developer/answer/9859372
- https://blog.cloudflare.com/celebrating-12-years-of-project-galileo/
- https://docs.github.com/en/pages/getting-started-with-github-pages/github-pages-limits
- https://ai.google.dev/gemini-api/docs/models/gemini-3.8-flash-tts and https://workspaceupdates.googleblog.com/2026/04/new-more-expressive-ai-voiceovers-in-Google-Vids-and-16-additional-languages-powered-by-Gemini-3.1-Flash-TTS.html
- https://docs.bunny.net/cdn/pricing
- https://firebase.google.com/pricing
- https://aws.amazon.com/cloudfront/pricing and https://aws.amazon.com/blogs/aws/aws-free-tier-data-transfer-expansion-100-gb-from-regions-and-1-tb-from-amazon-cloudfront-per-month/
- https://support.google.com/nonprofits/answer/3215869
- https://android-developers.googleblog.com/2020/09/prefer-storing-data-with-jetpack.html
- https://developer.android.com/media/media3/exoplayer/downloading-media
- https://developers.openai.com/api/docs/models/gpt-4o-mini-tts
- https://offlinetts.com/blog/browser-tts-showdown-kokoro-piper-kitten/ (vendor site, weak source)
