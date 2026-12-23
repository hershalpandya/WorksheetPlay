---
name: gemini-calls
description: Pace, budget, and price Gemini API calls. Use before running read_aloud.py generate, batch-submit, batch-collect, transcribe, transcribe-batch-submit, transcribe-batch-collect, language-check, language-check-batch-submit, language-check-batch-collect, game_art.py, or any script or curl of your own that calls Gemini.
---

Conserve Gemini API spend and quota on every run. Walk the cost-conservation ladder from cheapest
to dearest — **Free tier → Paid cheaper modes + models → Paid more expensive modes + models** —
and require an explicit **max USD budget per PR / job** before spending Paid dollars. Full
primary-source research and pricing tables live in
[gemini-cost-research.md](../../../docs/gemini-cost-research.md).

## 1. Require a job budget, verify keys, and use documented RPMs

1. **Get the job's max Paid USD budget first:** Ask the user for `--max-budget-usd <USD>` (or
   confirm a budget already given in the PR/issue/prompt, e.g., `GEMINI_MAX_BUDGET_USD=1.50`).
   `scripts/read_aloud.py` and `scripts/game_art.py` **refuse Paid API calls** without a budget
   (`BudgetRequiredError`). Pass `--max-budget-usd 0` to run Free-tier calls (`$0`) only and stop
   cleanly before spending Paid dollars.
2. **Per-minute rate limits:** Do not ask the user to read AI Studio every week. Use the documented
   per-minute limits at <https://aistudio.google.com/docs/rate-limits#current-rate-limits>
   (refreshed from `https://ai.google.dev/gemini-api/docs/rate-limits.md.txt` when adding new
   models). `scripts/gemini_limits.py` paces at 60% of the active tier's RPM and warns without
   blocking if `LIMITS_READ_ON` is older than 7 days.
3. **Automatic `429` daily RPD/TPD step-down:** When a `429 RESOURCE_EXHAUSTED` response indicates
   daily quota (`PerDay`, `TokensPerDay`, `RequestsPerDay`, `limit: 0`, or wait > 10 min),
   `classify_429` surfaces a clear message, marks `(tier, model)` spent until midnight Pacific, and
   immediately steps down the ladder instead of sleeping.
4. **Confirm credentials:** Free and Paid tiers belong to **separate Google Cloud projects**.
   `scripts/gemini_credentials.py` loads `GEMINI_FREE_API_KEY` (or macOS Keychain
   `GEMINI FREE API KEY`) first, then `GEMINI_API_KEY` (or Keychain `GEMINI API KEY`). If missing
   on macOS, ask the parent to run `scripts/setup-gemini-keys.sh`.
5. **Probe with the script's own endpoint:** `v1beta/interactions` for live TTS, `:generateContent`
   for STT/images, `:batchGenerateContent` for Batch. Batch has its own separate quotas (100
   concurrent jobs, per-model enqueued tokens).

## 2. Walk the ladder (Free → Paid cheaper modes + models → dearer)

Follow this priority order on every job:

1. **Free Tier Standard ($0)** — always first for eligible TTS and STT (`gemini-3.8-flash-lite-tts`
   → `gemini-3.8-flash-tts`; `gemini-3.5-flash-lite` → `gemini-3.8-flash`). Never try Free Tier
   for image generation, Batch API (TTS/images), or Flex inference — Google requires Paid Tier.
   _(Privacy check: Free Tier prompts may be used by Google to improve products; AppForKids scripts
   send only public child-facing worksheet text and English picture prompts, never child names or
   profiles.)_
2. **Paid Tier Batch API (50% off Standard)** — cheapest paid mode for non-urgent bulk work, with
   its own separate quota (24 h target SLO, often ~10 minutes):
   - TTS: `read_aloud.py batch-submit --max-budget-usd <USD>` / `batch-collect` (bare text only).
   - STT: `read_aloud.py transcribe-batch-submit --max-budget-usd <USD>` /
     `transcribe-batch-collect` (1 clip per row, target-language hint).
   - Spoken-language check: `read_aloud.py language-check-batch-submit --max-budget-usd <USD>` /
     `language-check-batch-collect` (1 clip per row, unhinted `{transcript, language}`).
   - Images: `game_art.py batch-submit --max-budget-usd <USD>` / `batch-collect` (always Paid).
3. **Paid Tier Flex Inference (50% off Standard, synchronous)** — default paid fallback for live
   `read_aloud.py generate` (`service_tier: "flex"`, keeping `speech_metadata.style` and
   `speech_config[].language`), live `read_aloud.py transcribe`, and live
   `read_aloud.py language-check` (`serviceTier: "flex"`). Uses live RPM/RPD, 1–15 min latency on
   sheddable compute (`503` retries with backoff, then falls back to Paid Standard). Not supported
   on image models.
4. **Paid Tier Standard (100% price)** — last resort when immediate latency is required and Free
   Tier is spent (pass `--service-tier standard`).

### Current model order (checked 14 December 2026)

- **TTS:** `gemini-3.8-flash-lite-tts` → `gemini-3.8-flash-tts` (Free $0; Paid Batch & Flex: $0.25
  text / $3.00 audio per 1M tokens through 31 Dec 2026, $0.50 / $6.00 from 1 Jan 2027).
- **STT (transcription & language check):** `gemini-3.5-flash-lite` → `gemini-3.8-flash` (Free $0;
  Paid Batch & Flex: $0.15 in / $1.25 out per 1M tokens on `3.5-flash-lite` — up to 10× cheaper
  than `3.8-flash` after 1 Jan 2027). Live `transcribe` packs 8 clips per request; `language-check`
  sends 1 clip per request (with `thinkingLevel: "minimal"` on `3.5-flash-lite`). `gemini-transcribe-1`
  is available as a 1-clip dedicated ASR option (`audioTranscriptionConfig.languageCodes`).
- **Image generation:** `gemini-nano-banana-3` (Paid Tier only; $0.0336 live / **$0.0168 Batch**
  per 1K image, and the **only** model supporting native transparent backgrounds
  `background: TRANSPARENT` for clay sprites, stars, cards, and planets; 2K opaque for backdrops).

## 3. Pace and budget

- Run `read_aloud.py plan` before a live speech run to see Free/Paid remaining requests and
  estimated Paid Flex / Batch USD cost.
- Keep live TTS batches at 600 characters (inner pauses like « … » or worked examples go alone),
  pack 8 clips per live STT request, and never resubmit a pending Batch folder.
- Always run both `transcribe` and `language-check` on every TTS batch before bundling.
- Use Batch for more than about 25 clips: live checks wait on the per-minute limit.
- Never call a clip bad on one hearing. Pass `--second-model` to `language-check` or
  `language-check-batch-collect`, so `gemini-3.8-flash` hears the failures again. With a Paid budget,
  more than five failures are queued as a second Batch job: run the same command again to collect it.
  (Heard live on 23 December 2026, 42 clips took 3 h 48 to save $0.003.)
- Run the apps side by side: every process shares one locked pace file.
- Never pay to hear a recording twice: every speech-to-text answer is saved per clip in
  `app/src/<flavor>/heard-clips.json`, and the commands skip a recording found there. Commit that
  file with the clips, and score its transcripts when a check changes.
- `read_aloud.py audit <new folder>` checks every bundled clip before a release and hears only
  recordings without a saved answer. Hearing all 5,961 cost about $0.31 on 21 December 2026.

## 4. Record

Put the tier(s) used (Free / Paid), submission method (Batch / Flex / Standard), model(s),
per-minute limits source, max budget (`--max-budget-usd`), and estimated/actual USD cost in the
issue or pull request.
