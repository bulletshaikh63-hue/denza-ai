# DENZA Android APK Release Hardening

- Added explicit Android SDK setup to the hosted build workflow.
- APK application ID is checked unconditionally; a missing `apkanalyzer` fails the build.
- APK signing verification is mandatory through `apksigner`.
- Added size bounds to catch empty, truncated, or unexpectedly large APK artifacts.
- Uploaded artifact includes `Denza-AI.apk`, SHA-256 checksum, and build metadata (application ID, version, commit, workflow run, artifact name, and byte size).
- This workflow change does not claim an APK has been built. A successful GitHub Actions run is still required.
