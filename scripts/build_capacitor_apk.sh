#!/usr/bin/env bash
set -euo pipefail

# Build the SkillForge AI Capacitor Android APK (UI client configurable for local/LAN/cloud servers).
# Usage:
#   ./scripts/build_capacitor_apk.sh            # builds debug APK
#   ./scripts/build_capacitor_apk.sh --release  # builds unsigned release APK
#   VITE_API_URL=http://10.0.2.2:8000 ./scripts/build_capacitor_apk.sh

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
FRONTEND_DIR="${ROOT_DIR}/Website/frontend"
OUT_DIR="${ROOT_DIR}/release"
BUILD_TYPE="debug"

if [[ "${1:-}" == "--release" ]]; then
  BUILD_TYPE="release"
fi

echo "==> [1/4] Installing frontend dependencies & building React bundle..."
cd "${FRONTEND_DIR}"
if [[ ! -d node_modules ]]; then
  npm ci
fi
npm run build

echo "==> [2/4] Syncing Capacitor Android project..."
if [[ ! -d android ]]; then
  npx cap add android
fi
npx cap sync android

# Ensure AndroidManifest permits cleartext HTTP for local/LAN FastAPI servers (10.0.2.2 / 192.168.x.x / 127.0.0.1)
MANIFEST="${FRONTEND_DIR}/android/app/src/main/AndroidManifest.xml"
if [[ -f "${MANIFEST}" ]] && ! grep -q 'android:usesCleartextTraffic' "${MANIFEST}"; then
  sed -i 's/<application/<application android:usesCleartextTraffic="true"/' "${MANIFEST}"
fi

echo "==> [3/4] Checking Android SDK & Gradle toolchain..."
if [[ -z "${ANDROID_HOME:-}" && -z "${ANDROID_SDK_ROOT:-}" ]]; then
  for candidate in "${HOME}/Android/Sdk" "/usr/lib/android-sdk" "/opt/android-sdk"; do
    if [[ -d "${candidate}" ]]; then
      export ANDROID_HOME="${candidate}"
      export ANDROID_SDK_ROOT="${candidate}"
      break
    fi
  done
fi

if [[ -z "${ANDROID_HOME:-}" && -z "${ANDROID_SDK_ROOT:-}" ]]; then
  echo "ERROR: Android SDK (ANDROID_HOME / ANDROID_SDK_ROOT) not found on this machine."
  echo "Install Android SDK Platform 34+ & Build-Tools (or run the GitHub Actions Release workflow)."
  exit 1
fi

echo "==> [4/4] Building Android ${BUILD_TYPE} APK..."
cd "${FRONTEND_DIR}/android"
chmod +x ./gradlew
mkdir -p "${OUT_DIR}"

if [[ "${BUILD_TYPE}" == "release" ]]; then
  ./gradlew assembleRelease
  APK_SRC="${FRONTEND_DIR}/android/app/build/outputs/apk/release/app-release-unsigned.apk"
  APK_DEST="${OUT_DIR}/SkillForge-AI-UI-release-unsigned.apk"
else
  ./gradlew assembleDebug
  APK_SRC="${FRONTEND_DIR}/android/app/build/outputs/apk/debug/app-debug.apk"
  APK_DEST="${OUT_DIR}/SkillForge-AI-UI-debug.apk"
fi

cp -f "${APK_SRC}" "${APK_DEST}"
echo "SUCCESS: APK exported to ${APK_DEST}"
