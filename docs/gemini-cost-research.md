# Gemini API Cost Conservation: Process and Primary-Source Reference

This document captures the **repeatable cost-conservation process** built into AppForKids' media
scripts (`scripts/gemini_credentials.py`, `scripts/gemini_limits.py`, `scripts/read_aloud.py`,
`scripts/game_art.py`) and `.agents/skills/gemini-calls/SKILL.md`, together with the verified
primary-source tables checked on **14 December 2026**.

## 1. Repeatable Process (Encoded in Code & Skill)

Prices, models, and rate limits change over time (for example, Gemini 3.8 prices double on
1 January 2027). Rather than relying on stale memory, every agent and script follows this process:

1. **Use documented per-minute limits and refresh primary-source docs when needed:**
   Do not require manual weekly AI Studio lookups. Per-minute rates come from
   <https://aistudio.google.com/docs/rate-limits#current-rate-limits>; stale `LIMITS_READ_ON`
   dates warn without blocking. Google serves raw Markdown for every Gemini API doc page at
   `.md.txt` (and REST specs at `aistudio.google.com/api-reference/...md`):
   - Pricing: `https://ai.google.dev/gemini-api/docs/pricing.md.txt`
   - Rate limits: `https://ai.google.dev/gemini-api/docs/rate-limits.md.txt` (and
     <https://aistudio.google.com/docs/rate-limits#current-rate-limits>)
   - Batch API: `https://ai.google.dev/gemini-api/docs/batch-api.md.txt`
   - Flex inference: `https://ai.google.dev/gemini-api/docs/flex-inference.md.txt`
   - Speech / Image / Transcribe guides: `speech-generation.md.txt`, `image-generation.md.txt`,
     `transcribe.md.txt`
2. **Require an explicit max USD budget per PR / job:**
   `BudgetTracker` in `scripts/gemini_limits.py` requires `--max-budget-usd <USD>` (or
   `GEMINI_MAX_BUDGET_USD`) before any Paid Gemini API call (`BudgetRequiredError`), and refuses
   calls whose projected cost exceeds the cap (`BudgetExceededError`). Free-tier calls (`$0`) run
   with no Paid budget or `--max-budget-usd 0` and stop cleanly before spending Paid dollars.
3. **Walk the full ladder: Free → Paid cheaper modes + models → Paid more expensive:**
   - Gemini API tiers are per **Google Cloud project**, not per request
     ([Billing](https://ai.google.dev/gemini-api/docs/billing)). A Free-first workflow therefore
     uses **two separate keys**: an unbilled Free-tier project (`GEMINI FREE API KEY`) and a linked
     Paid Tier 1 project (`GEMINI API KEY`). Run `scripts/setup-gemini-keys.sh` on macOS to store
     both in the login keychain with `-T /usr/bin/security`.
   - `scripts/gemini_credentials.py` loads Free first, then Paid (and collapses identical keys to
     Paid with a warning).
   - `scripts/gemini_limits.py` tracks `(tier, model)` pacing and daily budgets independently
     (midnight Pacific reset, `America/Los_Angeles`). Models unsupported on Free Tier (all Nano
     Banana image models) skip Free automatically.
   - When Gemini returns `429 RESOURCE_EXHAUSTED`, `classify_429` parses `error.message`,
     `QuotaFailure.violations[].quotaId`, `RetryInfo.retryDelay`, and `Retry-After` to distinguish
     daily RPD/TPD exhaustion from per-minute limits, surfaces a clear message, marks that
     `(tier, model)` spent, and immediately steps down the ladder (`Free → Paid cheaper modes +
models → dearer`) instead of sleeping.
   - **Data-use note:** On Free Tier, Google may use prompts and outputs to improve products
     (`Used to improve our products: Yes`); Paid Tier does not (`No`). AppForKids media scripts only
     ever send public child-facing worksheet text and English picture descriptions — never child
     names, profiles, or private family data.
4. **Choose the cheapest submission method for the tier:**
   1. **Free Tier Standard (`$0`)** — always first for eligible live TTS and STT.
   2. **Paid Tier Batch API (`50%` off Standard)** — cheapest paid method for bulk TTS
      (`read_aloud.py batch-submit`), bulk STT (`read_aloud.py transcribe-batch-submit`), and all
      non-urgent images (`game_art.py batch-submit`). Runs asynchronously (24 h target SLO) with its
      own separate batch quota.
   3. **Paid Tier Flex Inference (`50%` off Standard, synchronous)** — `service_tier: "flex"` on
      `v1beta/interactions` (TTS, preserving `speech_metadata.style`) and `serviceTier: "flex"` on
      `:generateContent` (STT). Variable 1–15 min latency on sheddable compute (`503` retries with
      backoff and fallback to Standard). Not supported on image models or Free Tier.
   4. **Paid Tier Standard (`100%` price)** — last resort when immediate interactive latency is
      needed and Free Tier is spent (or Flex is congested).
5. **Pick the cheapest model that meets the quality and feature requirement:**
   - **TTS:** `gemini-3.8-flash-lite-tts` first, `gemini-3.8-flash-tts` only after Flash-Lite's
     daily quota is spent or for clips Flash-Lite garbles.
   - **STT (transcription & language check):** `gemini-3.5-flash-lite` first, stepping down to
     `gemini-3.8-flash` on daily exhaustion (`thinkingLevel: "minimal"` on `3.5-flash-lite` —
     note `3.5-flash-lite` rejects `thinkingBudget: 0` with HTTP 400; 8 clips/req for `transcribe`,
     **1 clip/req** for `language-check` because 8 mixed-length clips shift indices on
     `3.5-flash-lite`). `gemini-transcribe-1` is supported 1 clip/req with `audioTranscriptionConfig.languageCodes`.
   - **Image generation:** `gemini-nano-banana-3` at `1K` with native alpha transparency
     (`imageConfig.background = "TRANSPARENT"`) for sprites/cards/planets/stars, and `2K` opaque
     for backdrops.

---

## 2. Verified Primary-Source Findings (14 December 2026)

### Submission Methods Comparison

Sources: [Pricing](https://ai.google.dev/gemini-api/docs/pricing),
[Batch API](https://ai.google.dev/gemini-api/docs/batch-api),
[Flex Inference](https://ai.google.dev/gemini-api/docs/flex-inference).

| Method                  | Tier required  | Price vs Standard | Latency                       | Quota                                | Supported modalities in repo               |
| :---------------------- | :------------- | :---------------- | :---------------------------- | :----------------------------------- | :----------------------------------------- |
| **Free Standard**       | Free project   | $0                | Seconds                       | Free RPM/TPM/RPD                     | TTS, STT (**no ImageGen**)                 |
| **Paid Batch API**      | Paid (Tier 1+) | **50% off**       | Target ≤ 24 h (often ~10 min) | Separate (100 jobs, enqueued tokens) | TTS, STT, **ImageGen**                     |
| **Paid Flex** (preview) | Paid (Tier 1+) | **50% off**       | 1–15 min (sheddable `503`)    | Counts against live RPM/RPD          | TTS (keeps `style`), STT (**no ImageGen**) |
| **Paid Standard**       | Paid (Tier 1+) | 100%              | Seconds                       | Live RPM/TPM/RPD                     | TTS, STT, ImageGen                         |

### TTS Models (Audio Output = 25 tokens/sec)

Sources: [Pricing](https://ai.google.dev/gemini-api/docs/pricing),
[Speech Generation](https://ai.google.dev/gemini-api/docs/speech-generation),
[Gemini 3.8 Flash-Lite TTS](https://ai.google.dev/gemini-api/docs/models/gemini-3.8-flash-lite-tts).

| Model                                     | Free Tier       | Paid Standard (≤ 31 Dec 2026)          | Paid Standard (≥ 1 Jan 2027) | Paid Batch & Flex (50% off) | Notes                                                                  |
| :---------------------------------------- | :-------------- | :------------------------------------- | :--------------------------- | :-------------------------- | :--------------------------------------------------------------------- |
| **`gemini-3.8-flash-lite-tts`** (default) | Free (Standard) | $0.50 text / $6.00 audio ($0.0015/10s) | $1.00 / $12.00 ($0.003/10s)  | $0.25/$3.00 → $0.50/$6.00   | Supports Batch & Flex; default WAV output                              |
| `gemini-3.8-flash-tts` (fallback)         | Free (Standard) | $0.50 / $9.00 ($0.00225/10s)           | $1.00 / $18.00 ($0.0045/10s) | $0.25/$4.50 → $0.50/$9.00   | Higher fidelity; fallback for garbled clips                            |
| `gemini-2.5-flash-preview-tts`            | Free (Standard) | $0.50 / $10.00                         | $0.50 / $10.00 (no doubling) | Batch only: $0.25 / $5.00   | Legacy preview; raw PCM, no `speech_metadata`, unproven on Kore/French |
| `gemini-3.1-flash-tts-preview`            | Free (Standard) | $1.00 / $20.00                         | $1.00 / $20.00               | Batch only: $0.50 / $10.00  | Dearer; replaced by 3.8 Flash-Lite TTS                                 |
| `gemini-2.5-pro-preview-tts`              | Not available   | $1.00 / $20.00                         | $1.00 / $20.00               | Batch only: $0.50 / $10.00  | Dearer, no Free tier                                                   |

### STT / Audio Transcription Models (Multimodal = 32 tokens/sec; Transcribe 1 = 25 tokens/sec)

Sources: [Pricing](https://ai.google.dev/gemini-api/docs/pricing),
[Audio](https://ai.google.dev/gemini-api/docs/audio),
[Transcribe](https://ai.google.dev/gemini-api/docs/transcribe),
[Gemini 3.5 Flash-Lite](https://ai.google.dev/gemini-api/docs/models/gemini-3.5-flash-lite),
[Gemini 2.5 Flash-Lite](https://ai.google.dev/gemini-api/docs/models/gemini-2.5-flash-lite).

| Model                                     | Free Tier                      | Paid Standard (per 1M tokens)                  | Paid Batch & Flex (50% off)          | Notes                                                                           |
| :---------------------------------------- | :----------------------------- | :--------------------------------------------- | :----------------------------------- | :------------------------------------------------------------------------------ |
| **`gemini-3.5-flash-lite`** (new default) | Free (Standard & Batch)        | $0.30 in (audio/text) / $2.50 out              | $0.15 in / $1.25 out                 | Up to 10× cheaper than `3.8-flash` after 1 Jan 2027; supports 8-clip JSON array |
| `gemini-2.5-flash-lite`                   | Free (Standard)                | $0.10 text, $0.30 audio / $0.40 out            | $0.05 text, $0.15 audio / $0.20 out  | Cheapest output, but restricted to projects with prior 2.5 usage                |
| `gemini-3.1-flash-lite`                   | Free (Standard & Batch & Flex) | $0.25 text, $0.50 audio / $1.50 out            | $0.125 text, $0.25 audio / $0.75 out | Audio input pricier than 3.5 Flash-Lite                                         |
| `gemini-transcribe-1`                     | Free (`30 RPM / 300 RPD`)      | $1.25 audio / $7.50 out (~$0.0032/min)         | Not supported                        | Dedicated ASR; single file per call; pricier on Paid Tier                       |
| `gemini-3.8-flash` (previous default)     | Free (Standard)                | $0.75 / $3.75 → **$1.50 / $7.50 (1 Jan 2027)** | $0.375/$1.875 → $0.75/$3.75          | Overkill for clip verification                                                  |

### Image Generation Models (Imagen is Shut Down)

Sources: [Pricing](https://ai.google.dev/gemini-api/docs/pricing),
[Nano Banana Image Generation](https://ai.google.dev/gemini-api/docs/image-generation),
[Nano Banana 3](https://ai.google.dev/gemini-api/docs/models/gemini-nano-banana-3),
[Gemini 3.1 Flash Lite Image](https://ai.google.dev/gemini-api/docs/models/gemini-3.1-flash-lite-image).

| Model                                              | Free Tier         | Native Transparency                 | Paid Standard (1K)                | Paid Batch (1K, 50% off)    | Notes                                                                              |
| :------------------------------------------------- | :---------------- | :---------------------------------- | :-------------------------------- | :-------------------------- | :--------------------------------------------------------------------------------- |
| **`gemini-nano-banana-3`** (new default)           | **Not available** | **Yes** (`background: TRANSPARENT`) | $0.0336 ($30/1M img; $1.50/1M in) | **$0.0168** ($0.0252 at 2K) | **75% cheaper** via Batch than old default; supports 1K/2K/4K/8K & native RGBA PNG |
| `gemini-3.1-flash-lite-image` (Nano Banana 2 Lite) | **Not available** | **No**                              | $0.0336 ($30/1M img; $0.25/1M in) | **$0.0168** (1K only)       | Slightly lower prompt/thinking cost, but no native alpha and no 2K backdrops       |
| `gemini-nano-banana-2.1`                           | **Not available** | No                                  | $0.0336                           | $0.0168                     | Superseded by Nano Banana 3                                                        |
| `gemini-3.1-flash-image` (previous default)        | **Not available** | No                                  | $0.067 ($0.045 at 0.5K)           | Not listed in pricing       | 2×–4× dearer than Nano Banana 3                                                    |
| `gemini-2.5-flash-image`                           | **Not available** | No                                  | $0.039                            | $0.0195                     | **Deprecated — shuts down 15 March 2027**                                          |
| `gemini-3-pro-image`                               | **Not available** | No                                  | $0.134 (1K/2K)                    | Not listed                  | Premium reasoning; unnecessary for clay stickers                                   |

### Rate Limits Summary (RPM / TPM / RPD & Batch)

Source: [Rate Limits](https://ai.google.dev/gemini-api/docs/rate-limits) (14 December 2026) and
AI Studio readings in `scripts/gemini_limits.py`.

- **Per-project enforcement:** RPM, TPM (input), and RPD apply per Google Cloud project, not per
  API key. RPD resets at midnight Pacific time (`America/Los_Angeles`).
- **Dynamic dashboard:** Google no longer publishes static RPM/TPM/RPD tables for most Gemini 3.x
  models; read your active Free and Tier 1 rows at `https://aistudio.google.com/rate-limit` and
  record them in `scripts/gemini_limits.py`.
- **Published static interactive limits:**
  - `gemini-nano-banana-3`: Free = Not supported; Tier 1 = `100 RPM / 500,000 TPM / 1,000 RPD`.
  - `gemini-transcribe-1`: Free = `30 RPM / 100,000 TPM / 300 RPD`; Tier 1 = `150 RPM / 1,000,000 TPM / 1,500 RPD`.
- **Paid Tier 1 spend guard:** $10 rolling 10-minute cap; $250 monthly billing tier cap.
- **Batch API limits (separate from live quotas):**
  - Up to **100** concurrent batch jobs, **2 GB** max input file, **20 GB** total file storage.
  - Tier 1 enqueued tokens: `gemini-3.5-flash-lite` = `10,000,000`; `gemini-3.8-flash` =
    `3,000,000`; `gemini-nano-banana-3` = `2,000,000`; `gemini-3.1-flash-lite-image` = `2,000,000`;
    `gemini-3.1-flash-image-preview` = `1,000,000`; `gemini-2.5-flash-tts` = `100,000`.

## 3. Probe Findings: Speech Language Parameters & STT (14 December 2026)

Verified against live Gemini endpoints (`Free` tier) for [#264](https://github.com/hershalpandya/WorksheetPlay/issues/264); full endpoint table lives in [Speech engines](speech-engines.md):

- **TTS `generateContent` `speechConfig.languageCode`:** `fr-FR` produced French `"elle"`, whereas `fr-BE` (omitted from Google's 30-code list) mispronounced `"Elles"` as `"ells"` (`ca`); `nl-NL` produced Dutch `"want"` on `gemini-3.8-flash-tts`.
- **TTS `v1beta/interactions` `speech_config[].language`:** Accepted `"fr-FR"` (HTTP 200) and produced French `"elle"`.
- **Voices API (`GET /v1beta/voices`):** Returns `fr-FR` (50+), `fr-CA` (50+), `nl-NL` (33), `en-IN` (50+); `fr-BE` and `nl-BE` return `0` voices.
- **`gemini-3.5-flash-lite` STT:** Rejects `thinkingBudget: 0` (`400 INVALID_ARGUMENT`), accepts `thinkingLevel: "minimal"` (`200 OK`), and shifts clip indices when 8 short/mixed-length clips are sent together (`language-check` therefore sends **1 clip per request** live or via Paid Batch at ~$0.00005/clip).
- **`gemini-transcribe-1`:** `audioTranscriptionConfig.languageCodes: []` in `VERBATIM` mode reports `audioTranscription.languageCode`, catching English-spoken `"Elles"` as `"L's"` (`ru`) and `"est"` as `"east"` (`en`).
