---
status: accepted
---

# Pass speech language as an engine parameter and gate bundles on an unhinted check

Offline read-aloud clips for _Petits Pas_ (`fr-BE`), _Kleine Stapjes_ (`nl-BE`), and
_Little Steps_ (`en-IN`) are synthesized on a maintainer machine and bundled into each app's APK.
In December 2026, the parent played _Conjugaison 1 : le présent_ and heard the lone subject
pronoun « Elles » pronounced like English _else_, and an audit showed 3,109 of 4,185 bundled
French clips had been generated via Gemini Batch rows with bare text and no language hint, while
the French-prompted transcript check accepted English-pronounced clips (« elles » for _else_,
« est » for _east_).

[ADR 0016](0016-deliver-audio-with-play-asset-packs.md) amends the "bundled into each app's APK" part:
in the Google Play version, most game audio is to arrive in asset packs.
[ADR 0018](0018-retire-the-dutch-and-english-apps.md) has since retired _Kleine Stapjes_ and
_Little Steps_; this decision stands for any language.

## Decision

1. **Speech language is a structured parameter, never prompt text.** Every `SpeechLanguage` in
   `scripts/language_packs/` declares an engine-supported BCP-47 `speech_code` (`fr-FR`, `nl-NL`,
   `en-IN`), verified against provider docs and live probes and recorded in
   [Speech engines and language parameters](../speech-engines.md). Every TTS call and
   `gemini-transcribe-1` STT call passes this parameter via the provider API (`gemini-3.5-flash-lite`
   hinted transcription falls back to `transcribe_prompt`, and unhinted `language-check` omits
   language hints); agents never rely on prompt phrasing to keep synthesized speech in the target language.
2. **Spoken-language check gates every bundled clip.** Before a clip can be bundled, it must pass an
   unhinted, verbatim spoken-language check (`read_aloud.py language-check`, 1 clip per request)
   confirming the detected primary language matches `SpeechLanguage.primary_language` and the
   transcript matches none of the pack's cross-language `lookalikes`. `read_aloud.py check`
   refuses clips lacking a passing `approval.languageCheck` or matching `settings.language`.
3. **Provider-neutral `SpeechEngine` seam.** `read_aloud.py` talks to speech providers only through
   `SpeechEngine` and `Heard` (`scripts/speech_engine.py`). Gemini (`GeminiEngine` in
   `scripts/gemini_speech.py`) is the first implementation; a self-hosted model such as Qwen TTS on
   a home server can plug in behind the same interface without changing commands, language packs,
   manifests, or APK checks.
4. **Per-language verification lists live in code and skills.** Homophone sets, cross-language
   look-alikes, and `risky_alone` words live in each language pack (`fr.py`, `nl.py`, `en.py`) and
   are documented in the corresponding language review skill's _Read-aloud verification_ section.

## Consequences

- Short or risky lone words (`risky_alone`, including pronouns and short verbs) are never batched
  across `<long pause>` boundaries in live generation and are always synthesized with `speech_code`;
  stubborn lone words can be anchored with `generate --carrier` (`SpeechLanguage.carrier_prefix`)
  and sliced out without un-anchored fallback.
- For 1–2 word cross-lingual homographs or proper nouns that still return an ambiguous unhinted
  language tag after `--carrier` and pass hinted transcription, `read_aloud.py check` permits
  `languageCheck.status = "ambiguous-short-word"` only with `settings.language == speech_code`
  and a non-empty `note` flagging parent ear verification.
- Existing bundled clips whose audio passes `language-check` keep their MP3 and audio digest and
  only receive `approval.languageCheck`; only clips failing the language check are re-recorded.
- Gemini's `speech_code` (`fr-FR`, `nl-NL`, `en-IN`) and endpoint schemas are documented in
  [Speech engines and language parameters](../speech-engines.md) so future changes remain auditable.
- Clips whose text has a digit or maths symbol (`[0-9×÷=+−/]`, `needs_number_check` in
  `scripts/language_packs/`) also need the spoken-words check (`languageCheck.check =
"spoken-words-v2"`): the unhinted transcript writes numbers and symbols as words and reports each
  one's language, because an English « five plus five » inside French words still tags the whole
  clip `fr` (#285). `read_aloud.py check` refuses such clips with an older record unless they use the
  `ambiguous-short-word` exception; `language-check --needs-number-check` re-checks exactly those.
