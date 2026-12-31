#!/usr/bin/env bash
# Creates the key that signs the Android apps of Chargeweave's releases and stores it as GitHub
# secrets, so that the release workflow can sign them. Run it once, with gh signed in:
#
#   scripts/create-signing-key.sh [folder]      (default folder: ~/chargeweave-signing)
#
# The folder keeps the key and its password. Back it up somewhere safe, away from this computer:
# Android accepts an update only when it's signed with the same key, so if the key is lost, people
# must uninstall the apps to get a new version. Nothing secret is printed.
set -euo pipefail

folder="${1:-$HOME/chargeweave-signing}"
repo="abdullahrather/chargeweave"

for tool in openssl gh; do
  command -v "$tool" >/dev/null || { echo "$tool is missing." >&2; exit 1; }
done
gh auth status >/dev/null 2>&1 || { echo "gh isn't signed in. Run: gh auth login" >&2; exit 1; }
if [ -e "$folder" ]; then
  echo "$folder already exists. The key is made once; to replace it, move that folder away first." >&2
  exit 1
fi

mkdir -m 700 "$folder"
umask 077
SIGNING_PASSWORD="$(openssl rand -hex 24)"
export SIGNING_PASSWORD
printf '%s\n' "$SIGNING_PASSWORD" > "$folder/password.txt"

# Valid for about 27 years. The release workflow checks the name and uses the alias.
openssl req -x509 -newkey rsa:4096 -sha256 -days 10000 -subj "/CN=Chargeweave" \
  -keyout "$folder/key.pem" -out "$folder/certificate.pem" -passout env:SIGNING_PASSWORD 2>/dev/null
openssl pkcs12 -export -name chargeweave -inkey "$folder/key.pem" -in "$folder/certificate.pem" \
  -out "$folder/android.p12" -passin env:SIGNING_PASSWORD -passout env:SIGNING_PASSWORD
rm "$folder/key.pem" "$folder/certificate.pem"

base64 -w0 "$folder/android.p12" | gh secret set ANDROID_KEYSTORE -R "$repo"
printf '%s' "$SIGNING_PASSWORD" | gh secret set SIGNING_PASSWORD -R "$repo"

echo "Done. The secrets ANDROID_KEYSTORE and SIGNING_PASSWORD are set on $repo."
echo "Back up $folder now, and keep it private."
