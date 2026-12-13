# Publisher setup

Use the repository’s neutral builds while developing. For a distribution build,
create a private directory outside the checkout with a publisher configuration
and your own privacy-policy HTML draft. Keep a backup of these two files and
manage the signing key separately. [Publisher configuration decision](adr/0011-private-publisher-configuration.md)

## Local builds

Save a private `config.json` using this shape. Use app IDs from the registry as
keys. All values here are examples.

```json
{
  "publisher": "Example Learning Studio",
  "email": "privacy@example.org",
  "privacy_policy_url": "https://example.org/privacy-policy.html",
  "app_names": {
    "petits-pas": "Jeux du quartier",
    "kleine-stapjes": "Spelletjes in de buurt",
    "little-steps": "Neighbourhood Games"
  }
}
```

Set `APPFORKIDS_PUBLISHER_CONFIG_FILE` to the absolute path when building a
signed APK locally through the [signing walkthrough](customize-your-own-app.md#build-and-install-your-signed-app).
The release and coverage variants use the configured names. Debug variants keep
their preview names. The privacy link is optional for local and test builds.
For your own public app, use an HTTPS policy URL and keep the application ID
and signing key stable after you distribute it.

## GitHub Actions

From your fork, upload both files from the private directory. The redirect
passes the file without putting its contents in the command line.

```bash
gh secret set APPFORKIDS_PUBLISHER_CONFIG < "$publisher_dir/config.json"
gh secret set APPFORKIDS_PRIVACY_POLICY_TEMPLATE < "$publisher_dir/privacy-policy-template.html"
```

The policy draft is your full HTML page. Write your own disclosures and use
optional placeholders for display values. Use `__PRIVACY_PUBLISHER__` and
`__PRIVACY_EMAIL__` in text, `mailto:__PRIVACY_EMAIL_URI__` for the email link,
and app ID placeholders such as `__APP_LITTLE_STEPS__` for names. Add language
anchors such as `en`, `fr` and `nl` if you offer translated sections. The upload
contains rendered, public HTML. Review it before deploying.

Set Pages to **GitHub Actions** and run **Publish privacy policy** on `main`
after changing either secret. For the built-in workflow the URL typically
takes the form
`https://<account>.github.io/<repository>/privacy-policy.html`. If you host
elsewhere, set that exact HTTPS URL in your private configuration. Verify it
opens without signing in.

For signed APK publishing, configure the [release signing environment](../.github/workflows/android-apk.yml)
with your own `RELEASE_KEYSTORE_BASE64` and `RELEASE_STORE_PASSWORD`. Set
`RELEASE_KEY_ALIAS` there if you use a different key alias. Update your fork’s
[public certificate fingerprint](../config/release-certificate.sha256) to match
your release key. Keep passwords and private keys outside Git. Follow the
[keystore walkthrough](customize-your-own-app.md) to create and back up your key.
