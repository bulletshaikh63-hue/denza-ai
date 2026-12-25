# Denza AI Android APK build

## What is prepared

- Capacitor 7 wrapper configuration (`capacitor.config.json`).
- Static dashboard configured as the app web directory (`docs/`).
- GitHub Actions workflow that installs Java 21, Node 22 and Android SDK, creates/syncs the native Android project, builds a debug APK, verifies the APK exists, and uploads it as `Denza-AI-debug-apk`.
- Workflow uses least-privilege read-only repository permissions and a Gradle cache.

## Build the APK on GitHub

1. Upload/commit the complete project to the repository's default branch, preserving the `.github/workflows/android-apk.yml` path.
2. Open the repository's **Actions** tab.
3. Select **Build Denza Android APK** and choose **Run workflow** (or push a change under one of its watched paths).
4. Wait for the run to finish. A successful run has a green check and an artifact named **Denza-AI-debug-apk**.
5. Open the run, download the artifact ZIP, and extract `app-debug.apk` on the Android device.

## Important distinction

This workflow produces a **debug APK for testing**, not a signed Play Store release. A release APK/AAB requires a signing key and secure signing secrets configured in GitHub; never commit keystores or passwords.

The Android wrapper packages the `docs/` dashboard. It does not run the Python automation backend as an Android background service. Backend hosting and provider credentials (LLM, media, Telegram, publishing) remain separate deployment requirements. Keep publishing in approval mode until integrations are configured and tested.

## Build prerequisites when building locally

- Node.js 22 and npm
- Java JDK 21
- Android SDK with a compatible platform/build-tools installation
- Android project generated with `npx cap add android`

Commands from the project root:

```bash
npm install
npx cap add android   # only the first time
npx cap sync android
cd android
./gradlew assembleDebug
```

Expected output: `android/app/build/outputs/apk/debug/app-debug.apk`.
