#!/usr/bin/env bash
# Tries the app on the connected Android emulator: run.sh <apk> <folder for the pictures>.
# The servers and the website have to be up, and station.ts has to run.
set -euo pipefail
apk="$(realpath "$1")" pictures="$(mkdir -p "$2" && realpath "$2")"
here="$(cd "$(dirname "$0")" && pwd)"
app=com.abdullahrather.chargeweave

# The emulator's localhost is the computer's for these.
for port in 3000 8400 8402; do adb reverse "tcp:$port" "tcp:$port"; done
# Chrome would greet a new user before it shows the page to pay on.
adb shell "echo 'chrome --disable-fre --no-first-run --no-default-browser-check' > /data/local/tmp/chrome-command-line"
adb shell am set-debug-app --persistent com.android.chrome
adb install -r "$apk"

# Maestro keeps the pictures in a hidden folder. Also those of a run that fails are wanted.
trap 'find "$pictures/log" "$HOME/.maestro/tests" -name "*.png" -exec cp {} "$pictures" \; 2>/dev/null || true' EXIT

cd "$pictures"
adb shell cmd uimode night no
maestro test --debug-output "$pictures/log" "$here/visit.yaml"
adb shell cmd uimode night yes
adb shell cmd locale set-app-locales "$app" --locales de-DE
maestro test --debug-output "$pictures/log" "$here/look.yaml"
