# Delivery settings

The shared skills `orchestrate`, `pickup-issue`, `harden` and `human-replacement` read these settings.

## Checks

Call the `testing` skill before you test any change. It covers the deterministic checks, the emulator, the family tablet and CI. Commit through the pre-commit hook, as [developing](developing.md#branches-and-commits) describes.

## Approvals

After Go, an independent agent review may approve whatever a skill or doc asks the parent or lead developer to approve, such as clips, a card picture, a game fingerprint or starter sign-off.

## Stops

- Any use of the family tablet beyond what the `testing` skill allows.
- Anything that needs the signing password, which only the parent types.

## Paid calls

Before any Gemini call, follow the `gemini-calls` skill. For a `create-game` run, Go authorizes Gemini calls within that skill's cap. For other work, ask in chat with the model, call count and estimated cost, and wait for a yes.

## Private material

This repository is public. Keep children's names and profiles, worksheet photos, drafts and review evidence in the private workspace, and out of issues, PRs, commits and logs.

## Skills for the work

- `create-game` to create, improve, port or move games. Use the target app's language review.
- `testing` for every change, whatever started the task.
- The app's language review skill when its buttons or messages change.

## Labels and releases

- In progress: `in-progress`.
- PRs: the matching release-notes label from `.github/release.yml`, per the [release policy](../release-policy.md).
- Never push `v*` tags or cut a versioned release unless explicitly asked.

## Cost log

Lead with the percent used of the 5-hour limit, then the weekly limit and this session's context window. Add Gemini spend by kind (pictures, recordings, checks).

## Cleanup

Follow **Cleaning up** in [AGENTS.md](../../AGENTS.md). Leave the shared emulator running and muted.

## Harden

- **Severity:** by harm to a child or family: private data exposed or a saved profile lost, then a wrong answer taught, then a game that cannot be finished, then everything else.
- **Safety checks:** profile and saved-place storage, the parent check, offline and permission limits, media and catalogue hashes, release approvals, signing, and Gemini budget caps.
- **Stand-ins:** Robolectric and the emulator stand in for the tablet, and simulated answers for Gemini. The `testing` skill lists what only the tablet shows.
- **Change list:** `docs/audits/`. Handle a vulnerability as [SECURITY.md](../../SECURITY.md) says.

## Human replacement

- **Sources of truth:** `docs/release-policy.md`, `docs/quality-practices.md`, `docs/child-selection-privacy.md` and `docs/classification-contract.md`.
- **Invariants:** the app works offline, children's data stays on the device, shipped game revisions stay playable, and Petits Pas is the only app that gets games.
- **Out of scope:** creating, improving, porting or moving games. That is `create-game`, run with the parent.
- **Human-only:** the family tablet, signing, the Play Console, and paid calls without an approved budget.
