---
status: accepted
---

# Keep publisher configuration outside public Git

WorksheetPlay is an open-source framework that different publishers use to build
and sign their own apps. The shared repository provides neutral display names,
stable app and Android application IDs, and the publication tooling. Each
publisher owns the branding and public disclosures for their builds.

## Decision

- Keep the publisher name, privacy contact, app display names, hosted policy URL,
  and complete privacy-policy draft in the publisher’s private local folder.
  Mirror the configuration and policy draft in that repository’s GitHub Actions
  secrets for automated signed APKs and Pages publishing.
- Publish the rendered policy only when the publisher supplies the private
  inputs. The website and its short-lived deployment artifact contain the
  approved public wording. A fork inherits the deployment code but receives
  none of the original repository’s secret values.
- Use neutral names and omit the privacy link when publisher configuration is
  absent. Publisher display names and a policy URL can be supplied for a build
  without changing application IDs. This preserves updates and existing
  profiles when the publisher keeps the same signing key.
- Each publisher provisions their own signing key and passwords. The signing
  key stays in private local storage and the release-signing secrets where CI
  signing is enabled. Verification uses the public certificate fingerprint.
  [ADR 0010](0010-publish-signed-apks.md) describes the release process.
- Keep publisher-specific store descriptions, screenshots that identify real
  people, support details and private distribution decisions in the private
  workspace until their publisher chooses to disclose them. The repository can
  retain historical project references, copyright notices and review
  attribution. Never add child profiles, private worksheets or private
  correspondence to publication inputs.

See [Publisher setup](../publisher-setup.md) for private files, secret names and
the deployment steps.
