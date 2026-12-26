#!/usr/bin/env bash
# Create the Google Play upload key and give it to CI, once. Run it yourself: it asks for a new
# password and keeps it out of files and output. Google holds the key that signs what families
# install (docs/adr/0016); this one only proves that an upload comes from us, and Google can
# replace it if it is lost. Run it again with an existing key to store that key's secrets again.
set -euo pipefail

cd "$(dirname "$0")/.."
environment=release-signing
alias=appforkids-upload
certificate=config/upload-certificate.sha256
keystore="${APPFORKIDS_UPLOAD_KEYSTORE:-$HOME/AppForKids-signing/upload.p12}"

command -v gh >/dev/null || { echo 'Install the GitHub CLI (gh) first.' >&2; exit 1; }
keytool="$(command -v keytool || true)"
for candidate in "${JAVA_HOME:-}/bin/keytool" "$HOME"/.local/jdk/*/Contents/Home/bin/keytool; do
  if [[ -x $candidate ]]; then
    keytool="$candidate"
    break
  fi
done
[[ -n $keytool ]] || { echo 'Set JAVA_HOME to JDK 17 first.' >&2; exit 1; }

# scripts/setup-release-signing.sh limits this environment to main and v* tags.
policies="$(gh api "repos/{owner}/{repo}/environments/$environment/deployment-branch-policies" \
  --jq '.branch_policies[] | .type + " " + .name' | sort)" || policies=
if [[ $policies != $'branch main\ntag v*' ]]; then
  echo "The $environment environment must allow only main and v* tags." >&2
  echo 'Run scripts/setup-release-signing.sh first.' >&2
  exit 1
fi

read -rsp 'Upload key password (new, at least 12 characters): ' APPFORKIDS_STORE_PASSWORD
printf '\n'
export APPFORKIDS_STORE_PASSWORD
if [[ ! -f $keystore ]]; then
  read -rsp 'The same password again: ' again
  printf '\n'
  [[ $APPFORKIDS_STORE_PASSWORD == "$again" ]] || { echo 'The passwords differ.' >&2; exit 1; }
  ((${#APPFORKIDS_STORE_PASSWORD} >= 12)) || { echo 'Use at least 12 characters.' >&2; exit 1; }
  mkdir -p -m 700 "$(dirname "$keystore")"
  (umask 077; "$keytool" -genkeypair -storetype PKCS12 -keystore "$keystore" -alias "$alias" \
    -storepass:env APPFORKIDS_STORE_PASSWORD \
    -keyalg RSA -keysize 4096 -validity 10000 -dname 'CN=AppForKids Upload')
fi

fingerprint="$("$keytool" -exportcert -keystore "$keystore" -storetype PKCS12 -alias "$alias" \
  -storepass:env APPFORKIDS_STORE_PASSWORD | shasum -a 256 | cut -d ' ' -f 1)" || {
  echo 'Could not open the key. Check the password and the file.' >&2
  exit 1
}
if [[ $fingerprint == "$(<config/release-certificate.sha256)" ]]; then
  echo 'This is the family key. The upload key must be another one. Nothing was stored.' >&2
  exit 1
fi

base64 <"$keystore" | gh secret set UPLOAD_KEYSTORE_BASE64 --env "$environment"
printf '%s' "$APPFORKIDS_STORE_PASSWORD" | gh secret set UPLOAD_STORE_PASSWORD --env "$environment"
printf '%s\n' "$fingerprint" >"$certificate"

echo "Done. Back up $keystore and its password outside this Mac."
echo "Then commit $certificate: from that commit on, CI signs the Google Play bundle."
