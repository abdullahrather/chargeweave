#!/usr/bin/env bash
# Tries the app on the connected Android emulator: run.sh <apk> <folder for the pictures>.
# The servers have to be up.
set -euo pipefail
apk="$(realpath "$1")" pictures="$(mkdir -p "$2" && realpath "$2")"
here="$(cd "$(dirname "$0")" && pwd)"
app=com.abdullahrather.chargeweave.field

settings="$(node "$here/setup.ts")"
eval "$settings"
export EMAIL PASSWORD TOKEN TICKET

adb install -r "$apk"
# Maestro keeps the pictures in a hidden folder. Also those of a run that fails are wanted.
trap 'find "$pictures/log" "$HOME/.maestro/tests" -name "*.png" -exec cp {} "$pictures" \; 2>/dev/null || true' EXIT
flow() { maestro test --debug-output "$pictures/log" -e EMAIL="$EMAIL" -e PASSWORD="$PASSWORD" "$here/$1.yaml"; }

cd "$pictures"
adb shell cmd uimode night no
# The emulator's localhost is the computer's for this port, and without that nobody answers there.
adb reverse tcp:8400 tcp:8400
flow sign-in
adb reverse --remove tcp:8400
flow without-a-signal
adb reverse tcp:8400 tcp:8400
adb shell cmd uimode night yes
adb shell cmd locale set-app-locales "$app" --locales de-DE
flow signal-again
node "$here/check.ts"
