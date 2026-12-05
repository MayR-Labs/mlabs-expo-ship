# MLabs Expo Ship

Builds and ships MayR Labs' Expo apps from GitHub Actions. You pick a **target** and it works out the rest from the app's `eas.json`: which EAS profile to build, and whether the binary goes to the store, to Firebase App Distribution, or stays as a workflow artifact.

Builds run on GitHub's own runners through [ym-actions/expo-local-build](https://github.com/ym-actions/expo-local-build). EAS only supplies credentials and handles `eas submit`.

## Targets

| Target | Android | iOS |
|---|---|---|
| `production` | `production` profile (.aab). Submitted to Google Play when `eas.json` has a `production` submit profile, otherwise kept as an artifact | `production` profile (.ipa). Submitted to App Store Connect when `eas.json` has a `production` (or `testflight`) submit profile that covers iOS |
| `production-apk` | `production-apk` profile (.apk), artifact | not available |
| `preview` | `preview` profile, artifact | `preview` profile (ad hoc), artifact |
| `development` | `development` profile, artifact | `development` profile, artifact |
| `firebase-production` | `production-apk` profile, uploaded to Firebase App Distribution | not available: App Store builds can't be installed from Firebase |
| `firebase-preview` | `preview` profile, uploaded to Firebase App Distribution | `preview` profile, uploaded to Firebase App Distribution |
| `emulator` | `development` profile for x86_64 and arm64 emulators, artifact | `development-simulator` profile, artifact |

The store rule is simple: a target submits only when `eas.json` has a submit profile with the same name as the build profile, so you decide in `eas.json`, not in the workflow. Firebase targets stop before building when no Firebase credentials are configured.

Every binary is also kept as a workflow artifact. Tag runs (`submit: false`) never submit.

## Use it in an app

`.github/workflows/build-android.yml`:

```yaml
name: Build Android

on:
  workflow_dispatch:
    inputs:
      target:
        description: What to build
        type: choice
        options: [production, production-apk, preview, development, firebase-production, firebase-preview]
        default: preview
      play_track:
        description: Google Play track (production only)
        type: choice
        options: [internal, closed, open, production]
        default: internal
  push:
    tags: ['v*', 'dev-*', 'preview-*']

permissions:
  contents: write
  pull-requests: write

jobs:
  build:
    uses: MayR-Labs/mlabs-expo-ship/.github/workflows/build.yml@v1
    with:
      platform: android
      target: ${{ inputs.target || (startsWith(github.ref_name, 'dev-') && 'development') || (startsWith(github.ref_name, 'preview-') && 'preview') || 'production' }}
      submit: ${{ github.event_name == 'push' && 'false' || 'auto' }}
      play-track: ${{ inputs.play_track }}
      firebase-app-id: ${{ vars.FIREBASE_ANDROID_APP_ID || 'auto' }}
    secrets:
      EXPO_TOKEN: ${{ secrets.EXPO_TOKEN }}
      BUILD_ENV: ${{ secrets.BUILD_ENV }}
      SENTRY_AUTH_TOKEN: ${{ secrets.SENTRY_AUTH_TOKEN }}
      PLAY_SERVICE_ACCOUNT: ${{ secrets.PLAY_SERVICE_ACCOUNT }}
      FIREBASE_SERVICE_ACCOUNT: ${{ secrets.FIREBASE_SERVICE_ACCOUNT }}
```

`build-ios.yml` is the same with `platform: ios` and the iOS targets. `build-emulator.yml` calls it with `target: emulator` for each platform. Only list targets whose profiles exist in the app's `eas.json`.

Secrets are passed one by one rather than with `secrets: inherit`, because `inherit` only works for callers in the same organization and some apps live under a personal account.

### Inputs

| Input | Default | |
|---|---|---|
| `platform` | (required) | `android` or `ios` |
| `target` | (required) | See the table above |
| `submit` | `auto` | `false` never submits |
| `github-release` | `auto` | Attach the binary to a GitHub Release (`auto`: tag runs only) |
| `play-track` | `""` | Google Play track for store submits. Empty keeps the submit profile's track |
| `firebase-groups` | `testers` | Firebase tester group aliases |
| `firebase-app-id` | `auto` | Firebase app ID. `auto` reads `google-services.json` / `GoogleService-Info.plist` |
| `architectures` | `""` | Android ABIs. Empty picks by target |
| `github-environment` | `""` | GitHub environment for the build job. `profile` uses the EAS profile name, for per-environment secrets such as Doppler tokens |
| `working-directory` | `.` | Directory of the Expo app |

### Secrets

`EXPO_TOKEN` is required. `BUILD_ENV`, `SENTRY_AUTH_TOKEN`, `DOPPLER_TOKEN`, `PLAY_SERVICE_ACCOUNT` and `FIREBASE_SERVICE_ACCOUNT` are optional and are handed to ym-actions/expo-local-build as they are.

## The plan action on its own

`action.yml` at the root is a small action that only does the planning. It reads `eas.json` and outputs `profile`, `submit`, `submit-profile`, `firebase`, `architectures` and `summary`:

```yaml
- uses: actions/checkout@v4
- id: plan
  uses: MayR-Labs/mlabs-expo-ship@v1
  with:
    platform: android
    target: firebase-preview
- run: echo "${{ steps.plan.outputs.profile }}"
```

You can run the same logic locally: `python3 resolve.py android production path/to/eas.json`.

## Versions

Apps use the moving `v1` tag, so fixes reach every app without touching them. Breaking changes get a new major tag (`v2`). To release:

```bash
git tag -a v1.0.1 -m "v1.0.1" && git tag -f v1 && git push origin v1.0.1 && git push -f origin v1
```

## License

MIT
