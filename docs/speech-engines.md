# Speech engines and language parameters

AppForKids generates offline read-aloud MP3s on a developer machine via the `SpeechEngine`
protocol in [`scripts/speech_engine.py`](../scripts/speech_engine.py), never inside the Android
APK. Target language is **always passed as a structured API parameter** from each app's
[`SpeechLanguage`](../scripts/language_packs/__init__.py) pack, never left to agent prompt wording
([ADR 0012](adr/0012-speech-language-is-a-parameter.md)).

## Registered app language mapping

Verified against Google's Gemini API documentation and live probes on **14 December 2026**.

| App ID           | App locale | `SpeechLanguage.speech_code` | Primary subtag | Why this code                                                                                                                                                                                                                                                  |
| ---------------- | ---------- | ---------------------------- | -------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `petits-pas`     | `fr-BE`    | `fr-FR`                      | `fr`           | `fr-BE` is omitted from Gemini TTS's 30-code list and mispronounced « Elles » as Catalan/English (`"ells"`) in the live probe; `fr-FR` produced French `"elle"`. Matches [read-aloud](read-aloud.md): good French pronunciation matters, not a Belgian accent. |
| `kleine-stapjes` | `nl-BE`    | `nl-NL`                      | `nl`           | `nl-BE` is omitted from Gemini TTS's 30-code list and has 0 voices in the Extended Voice Library; `nl-NL` is supported across TTS, Voices, and STT and produced Dutch `"want"` in the live probe.                                                              |
| `little-steps`   | `en-IN`    | `en-IN`                      | `en`           | `en-IN` is natively supported in Gemini TTS, Extended Voice Library, and STT.                                                                                                                                                                                  |

## Gemini engine endpoints and parameters

Implemented in [`scripts/gemini_speech.py`](../scripts/gemini_speech.py) as `GeminiEngine` (`engine: "gemini"`).

| Operation                  | Model(s)                                            | Endpoint                                        | Language parameter                                                                                                                                                                                                                                        | Notes (verified 14 Dec 2026)                                                                                                                                                                                                                                                                                                                                   |
| -------------------------- | --------------------------------------------------- | ----------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **TTS (Batch)**            | `gemini-3.8-flash-lite-tts`, `gemini-3.8-flash-tts` | `:batchGenerateContent` (`generateContent` row) | `generationConfig.speechConfig.languageCode`                                                                                                                                                                                                              | Accepts 30 BCP-47 codes: `ar-XA`, `bn-IN`, `cmn-CN`, `de-DE`, `en-AU`, `en-GB`, `en-IN`, `en-US`, `es-ES`, `es-US`, `fr-CA`, `fr-FR`, `gu-IN`, `hi-IN`, `id-ID`, `it-IT`, `ja-JP`, `kn-IN`, `ko-KR`, `ml-IN`, `mr-IN`, `nl-NL`, `pl-PL`, `pt-BR`, `ru-RU`, `ta-IN`, `te-IN`, `th-TH`, `tr-TR`, `vi-VN`. Bare text only (no style line or `systemInstruction`). |
| **TTS (Live)**             | `gemini-3.8-flash-lite-tts`, `gemini-3.8-flash-tts` | `POST /v1beta/interactions`                     | `generation_config.speech_config[0].language`                                                                                                                                                                                                             | Documented on `SpeechConfig` alongside `voice` (`"Kore"`); confirmed HTTP 200 and French `"elle"` in the live probe. Keeps `speech_metadata.style`.                                                                                                                                                                                                            |
| **STT (Transcript check)** | `gemini-3.5-flash-lite` → `gemini-3.8-flash`        | `:generateContent`                              | Target-language prompt (`SpeechLanguage.transcribe_prompt`) + JSON `ARRAY[STRING]`                                                                                                                                                                        | `gemini-3.5-flash-lite` rejects `thinkingBudget: 0` with HTTP 400 (`INVALID_ARGUMENT`) and requires `thinkingConfig: {"thinkingLevel": "minimal"}`.                                                                                                                                                                                                            |
| **STT (Dedicated ASR)**    | `gemini-transcribe-1`                               | `:generateContent` / `v1beta/interactions`      | `audioTranscriptionConfig.languageCodes` (`[speech_code]` or `[]` for auto-detect)                                                                                                                                                                        | Supports 93 BCP-47 codes including `fr-FR`, `nl-NL`, `en-IN`; accepts 1 file per call; `VERBATIM` mode returns `audioTranscription.languageCode`.                                                                                                                                                                                                              |
| **Spoken-language check**  | `gemini-3.5-flash-lite` (1 clip/req live or Batch)  | `:generateContent` / `:batchGenerateContent`    | **None** (unhinted neutral prompt) + JSON `{transcript, language, numbers[{spoken, language}]}` (numbers and symbols written as spoken words; `gemini-transcribe-1` cannot report number languages, so it cannot pass clips with digits or maths symbols) | Probe showed 8 mixed-length clips per call can shift indices on `3.5-flash-lite`; `language-check` sends **1 clip per request** so boundaries never drift.                                                                                                                                                                                                     |

- **Carrier anchoring (`--carrier`):** For stubborn 1–2 word clips that fail `language-check`,
  `read_aloud.py generate --carrier` anchors each word behind `SpeechLanguage.carrier_prefix`
  (`"Bonjour, les amis."`, `"Goedendag allemaal."`, `"Hello everyone."`) in one call and slices out
  the target clip (`allow_split=False`, never falling back to un-anchored synthesis).
- **Guarded `ambiguous-short-word` exception:** If a 1–2 word proper noun or cross-lingual
  homograph (such as Latin planet names or `16`/`seize`) still triggers a non-target tag on unhinted
  `language-check` even after `--carrier` + hinted `transcribe`, `read_aloud.py check` allows
  `languageCheck.status = "ambiguous-short-word"` **only** when `len(words) <= 2`,
  `settings.language == speech_code`, and a non-empty `note` explains the verification and flags it
  for a parent ear check.

## Extended Voice Library and regional / city accents

Gemini's documentation states that permanent accents should not be forced via `speech_metadata.style`
and instead come from `GET /v1beta/voices` (`language_code`, `region_code`, `accent`) or custom
Voice Design (`POST /v1beta/voices`). A live `GET /v1beta/voices` query on 14 December 2026 found:

- `fr-FR`: 50+ prebuilt voices (`accent="Paris French"`, e.g. `fr-fr-advisor-*`)
- `fr-CA`: 50+ prebuilt voices (`accent="Montreal French"`, e.g. `fr-ca-advisor-*`)
- `nl-NL`: 33 prebuilt voices (`accent="Dutch"`, from The Netherlands)
- `en-IN`: 50+ prebuilt voices (`accent="Indian English"`, from India)
- `fr-BE` and `nl-BE`: **0** prebuilt voices

AppForKids keeps the prebuilt **`Kore`** studio voice chosen by the family on 29 November 2026
([#70](https://github.com/hershalpandya/AppForKids/issues/70)) across all apps so bundled clips stay
consistent, using `speech_code` (`fr-FR`, `nl-NL`, `en-IN`) to anchor pronunciation.

## Adding a self-hosted engine (such as Qwen TTS)

To plug in a local or home-server speech engine later without changing commands, language packs,
manifests, or APK validation:

1. Implement `SpeechEngine` in a new module under `scripts/`:
   - `name`, `default_tts_model`, `tts_models`, `default_stt_model`, `default_language_check_model`
   - `live_settings(language, model)` and `batch_settings(language, model)` returning settings dicts with `"engine"` and `"language": language.speech_code`
   - `accepted_settings(language)` returning valid manifest settings dicts for `read_aloud.py check`
   - `synthesize_group(group, language, model, ...)` returning `[(wav_bytes, model_used), ...]` and reading `language.speech_code` (or mapping it to the model's language parameter)
   - `transcribe_group(clips, language, model, ...)` returning `[Heard(text=..., language=...), ...]`, where `language=None` means unhinted detection reporting `Heard.language`
2. Register the factory with `speech_engine.register_engine("<name>", MyEngine)` and import it in `read_aloud.py`.
3. Pass `--engine <name>` to `read_aloud.py` commands.
