---
name: indian-english-language-review
description: Review every Little Steps worksheet draft or correction before preview and any new or changed Little Steps app text.
---

1. Read the [Indian English level guidance](../../../docs/indian-english-level-guidance.md).
   For a draft, use its Class and the source material. For app strings, use short wording on
   child screens and ordinary adult language in the parents’ area.
2. Read every displayed draft field or changed app string, including accessibility labels,
   feedback and plurals. Use Indian school terms such as _Class 2_ and _maths_, familiar verbs
   such as _tap_ and _choose_, and spellings such as _colour_ and _catalogue_. Use digits 0–9
   and Indian comma grouping when large numbers require it. Keep punctuation next to the word
   and use curly apostrophes and quotation marks. In app strings, preserve numbered placeholders
   and read each resulting sentence with example values.
3. Solve every question and check its alternatives and feedback against the learning goal. A
   retry hint gives a strategy. Correct feedback names the answer or the work done.
4. Record the revision, Class and findings under `## Language review` in the private source
   review. Name the affected field, correction or remaining uncertainty. Fix errors that could
   misteach the child or block play. After saving the revision, compare the generated answer
   key with the game. If the draft uses approved clips, compare each clip with its text and
   record the Indian English pronunciation check in the review evidence before previewing it.
   For app strings, record what was checked in the pull request.

## Read-aloud verification

Before approving Indian English clips (alongside `read_aloud.py transcribe` and `language-check`), apply this checklist. The machine-readable source of truth lives in [`scripts/language_packs/en.py`](../../../scripts/language_packs/en.py) (`ENGLISH_HOMOPHONES`, `ENGLISH_LOOKALIKES`, `ENGLISH_RISKY_ALONE`).

- **Heteronyms when read alone (must listen or verify sense in context):** Words with two distinct pronunciations and meanings (`read` `/riːd/` vs. `/rɛd/`, `live` `/laɪv/` vs. `/lɪv/`, `wind` `/wɪnd/` vs. `/waɪnd/`, `tear` `/tɪər/` vs. `/tɛər/`, `lead` `/liːd/` vs. `/lɛd/`, `close` `/kləʊs/` vs. `/kləʊz/`, `bow`, `row`, `minute`, `present`, `object`, `record`) cannot be distinguished by transcript alone and are listed in `ENGLISH_RISKY_ALONE`. Verify the spoken pronunciation matches the question's intended sense (for example, _wind_ as weather vs. _wind_ a clock).
- **Homophones accepted by sound (do NOT regenerate for spelling alone):** `their / there / they’re`, `to / too / two`, `write / right`, `for / four`, `one / won`, `see / sea`, `son / sun`, `here / hear`, `by / buy / bye`, `no / know`, `pair / pear`, `whole / hole`, `hour / our`, `flower / flour`, `blue / blew`, `new / knew`, `ate / eight`.
- **Other-language drift on short words:** Confirm `language-check` hears `en` for `a`, `the`, `to`, `two`, `no`, `on` (catch French/Hindi/Dutch drift such as `tu` for `to`/`two`, `non` for `no`, `en` for `on`, `da` for `the`, `uh` for `a`).
- **Indian English norms (acceptable):** Judge clips against standard educated Indian English (`en-IN`), never reject them for differing from US or UK accents. Retroflex/unaspirated `t`/`d` clarity, rhotic `r`, syllable-timed rhythm, and Indian English stress patterns are expected and acceptable as long as words are clear to a young child in India.
- **School terms, numbers, and letters:**
  - Expect Indian school vocabulary (_maths_, _Class 2_, _colour_, _catalogue_) and British/Indian number reading (_hundred and twenty_ is fine).
  - Verify Indian comma grouping (`1,23,456` read as _one lakh twenty-three thousand four hundred and fifty-six_) and math signs (`-` as _minus_, `/` as _over_ or fractions like `3/4` as _three quarters_). `indian_english_comparable` handles these equivalences.
  - Single letters (`a`, `i`, `o`, `u`, `b`, `c`, `r`, `t`, `y` in `ENGLISH_RISKY_ALONE`) must match the task: letter-naming exercises expect the letter name (_ay_, _bee_, _see_), while phonics exercises must not pass if a letter name replaces the phoneme or an article (`a` vs. `1`).
- **Stubborn 1–2 word clips:** If a lone word fails `language-check`, regenerate it with `read_aloud.py generate --carrier` (using `INDIAN_ENGLISH.carrier_prefix`). Only after `--carrier` plus hinted transcription may an ambiguous 1–2 word clip carry `status: "ambiguous-short-word"` with a non-empty `note`.
