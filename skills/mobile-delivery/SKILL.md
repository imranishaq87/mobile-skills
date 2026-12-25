---
name: mobile-delivery
description: "Build, sign, shrink and ship mobile apps: Android Gradle speed, signing keys, R8, AAB and Play releases; Xcode archive and export, certificates and provisioning, TestFlight and App Store releases, XCFrameworks; CI/CD pipelines for both platforms"
license: "Apache-2.0"
metadata:
  author: "Mobile-Skills Project"
  version: "1.0.0"
  provider: "Mobile-Skills"
  agent_version: "1.0"
---

# Mobile Delivery

## Core Principle

A release is reproducible from a clean checkout, signed by CI with secrets that never reach the repository or the logs, and reversible by a rule decided before it ships.

1. **Reproducible:** pinned toolchain (Xcode, JDK, Gradle wrapper, AGP), committed lockfiles, one command per artifact.
2. **Secrets stay secrets:** keystores, API keys and passwords come from the CI secret store, are decoded to temporary files, and are never echoed, committed or uploaded as artifacts. Fork pull requests get no secrets.
3. **Test what ships:** run tests on the optimised, signed-like build, not only debug.
4. **Store releases cannot be recalled.** Neither store removes a bad build from installed devices. Plan rollback as: halt the rollout, flag off, ship a fix with a higher build number.
5. **Check the current requirement:** store policies (target SDK, Xcode and SDK versions) change on fixed dates. Verify them on the vendor page before a release; do not trust numbers written in this file.

Build setup (version catalog, convention plugins, AGP 9 migration, SDK values) is in `android-fundamentals` §9; SwiftPM and dependency choices in `ios-fundamentals` §7; CI stages, the release checklist and store-rejection checks in `fundamentals` §7; framework API shape in `kmp-shared-core` §7. This skill adds the delivery mechanics. **Load only the half you need:** Android (A1 to A4) or iOS (I1 to I4); section C is shared.

## Android Delivery

### A1. Gradle Build Speed (do in this order)
1. Keep AGP, Gradle, JDK and Android Studio current; measure with Build Analyzer before tuning.
2. Use KSP instead of kapt wherever a library supports it.
3. Enable `org.gradle.caching=true`, `org.gradle.parallel=true` and the configuration cache; check plugin compatibility in Build Analyzer. Treat `problems=warn` as a stopgap.
4. `org.gradle.jvmargs` replaces the defaults (a small default heap): set heap and `MaxMetaspaceSize` together, and re-measure; bigger is not always faster.
5. Keep debug builds static: constant `versionCode`/`versionName`; compute dynamic versions for release variants only. No `+` dependency versions.
6. Modules: prefer plain Kotlin/JVM modules over Android library modules when no Android API is needed; keep non-transitive R classes; disable Jetifier when no old support libraries remain; restrict debug resources to one locale; filter repositories (`exclusiveContent` for `androidx.*`, `com.android.*`).
7. **CI cache policy:** CI pushes to a remote cache (`isPush = isCiServer`), developers only read. Ephemeral CI runners start without configuration-cache entries, so do not expect them. Custom tasks need `@CacheableTask` with complete inputs and outputs.
8. **Agent hygiene:** run the narrowest task (`:module:testDebugUnitTest`), read a summary or the tail of the log, never paste a full Gradle log, and mask credentials.

### A2. Android Signing
- **Play App Signing:** Google holds the app signing key; you sign uploads with a separate **upload key**. A lost or leaked upload key is reset in Play Console and users are unaffected. The app signing key never changes for the life of the app. Use different keys for the two.
- Debug builds use the auto-generated debug keystore and Play rejects them; `./gradlew signingReport` shows which key signs each variant. Keys must outlive the app: use a long validity (Play requires expiry after 22 Oct 2033 or later).
- **Local:** keep the keystore and passwords in an untracked `keystore.properties`. **CI:** store the keystore as a base64 secret, decode it to a temporary file during the job, delete it afterwards, never upload it as an artifact. One secret per value; register derived values as secrets; rotate on any leak.
```kotlin
android {
    signingConfigs {
        create("release") {
            val path = providers.environmentVariable("UPLOAD_KEYSTORE_PATH").orNull
            if (path != null) {
                storeFile = file(path)
                storePassword = providers.environmentVariable("UPLOAD_STORE_PASSWORD").get()
                keyAlias = providers.environmentVariable("UPLOAD_KEY_ALIAS").get()
                keyPassword = providers.environmentVariable("UPLOAD_KEY_PASSWORD").get()
            }
        }
    }
    buildTypes {
        release { signingConfig = signingConfigs.getByName("release").takeIf { it.storeFile != null } }
    }
}
```
(Not built here; check it against your AGP. With no environment variables the release stays unsigned, which is the right result for fork pull requests.)

### A3. R8 (shrink, obfuscate, optimise)
- Enable for release builds only. R8 full mode has been the default since AGP 8. Legacy DSL: `isMinifyEnabled = true`, `isShrinkResources = true`, `proguard-android-optimize.txt` (AGP 9 no longer supports `proguard-android.txt`). Newer AGP releases document an `optimization { enable = true }` block with keep rules in `src/<variant>/keepRules/*.keep`; use whichever your AGP version's documentation describes.
- A release-only crash with a working debug build is usually reflection: look for `ClassNotFoundException`, `NoSuchMethodError`, `NoSuchFieldException`, `Class.forName`, `kotlin.reflect`. Fix with the narrowest keep rule, never `-keep class ** { *; }`. Inspect the merged rules in `build/outputs/mapping/<variant>/configuration.txt` and use `-whyareyoukeeping` to see why code is kept.
- **Archive `mapping.txt` for every release:** it is overwritten on each build, and without it production stack traces cannot be decoded (`retrace`, Play Console and Crashlytics need it).
- Run instrumented tests and a smoke test against the minified, non-debuggable variant. Play vitals warn when a large app has little optimised code; check the current vitals page.

### A4. App Bundle and Play Release
- Publish an AAB; `versionCode` must be a positive integer greater than any uploaded before (maximum 2100000000); `versionName` is display only. The signing key is fixed once published to an open track.
- **Target API:** Play required new apps and updates to target Android 16 (API 36) from 31 August 2026. The next requirement is announced on the Play policy page: check it before a release.
- Tracks: internal (up to 100 testers), closed, open, production. You cannot start a new release while a staged rollout is outstanding. Personal developer accounts created after 13 November 2023 need a closed test with at least 12 testers for 14 continuous days before applying for production.
- Staged rollout: choose a percentage, watch Android vitals, halt on regression, and ship a higher `versionCode` fix (there is no true rollback). Set your own halt thresholds below Play's bad-behaviour thresholds (user-perceived crash rate 1.09% and ANR rate 0.47% overall, 8% per phone model, over 28 days, per the vitals page).
- The pre-launch report runs a crawler on test devices and flags stability, compatibility and accessibility issues; it cannot test purchases or login-gated areas unless you supply credentials.
- The Play Developer API automates uploads and track changes with a service account; Gradle Play Publisher is a third-party plugin: evaluate it before adopting.

## iOS Delivery

### I1. Xcode Build, Archive and Export
- Pin the Xcode version in CI. App Store uploads have required Xcode 26 or later with the iOS 26 SDK since 28 April 2026; check Apple's "upcoming requirements" page for newer minimums.
- Share the scheme (commit it) so the command line and CI can see it. Use build configurations plus `.xcconfig` files per environment; keep secrets out of committed xcconfig.
- Version: `CFBundleShortVersionString` (marketing, major.minor.patch) and `CFBundleVersion` (build, increasing within a version train). The bundle ID cannot change after the first upload.
- Commands (verified against `xcodebuild -help` for Xcode 26.5; confirm for your version):
```sh
xcodebuild archive -scheme App -configuration Release \
  -destination 'generic/platform=iOS' -archivePath build/App.xcarchive \
  -resultBundlePath build/archive.xcresult
xcodebuild -exportArchive -archivePath build/App.xcarchive \
  -exportOptionsPlist ExportOptions.plist -exportPath build/export
```
```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>method</key><string>app-store-connect</string>
  <key>teamID</key><string>TEAMID_PLACEHOLDER</string>
  <key>signingStyle</key><string>automatic</string>
  <key>uploadSymbols</key><true/>
</dict></plist>
```
- `method` values include `app-store-connect`, `release-testing`, `debugging` (the older `app-store`, `ad-hoc`, `development` are deprecated). `destination` is `export` (default) or `upload`. For CI pass an App Store Connect key with `-allowProvisioningUpdates -authenticationKeyPath ... -authenticationKeyID ... -authenticationKeyIssuerID ...`, and read the values from secrets, not a committed script. Set `testFlightInternalTestingOnly` for pull-request builds that must never reach external testers or the App Store.
- Privacy: `PrivacyInfo.xcprivacy` records collected data and required-reason API use; third-party SDKs on Apple's list need their own manifest (static-framework SDKs ship it as a bundled resource). Missing manifests and reasons fail validation.

### I2. Certificates, Profiles and Signing
- A **certificate** identifies who signs; a **provisioning profile** ties an App ID to certificates (and devices for development and ad hoc builds). Development certificates belong to individuals; distribution certificates belong to the team and are created by an Account Holder or Admin. Keep private keys out of the repository and share them only through a secure channel.
- Choose a mode: **automatic signing** (Xcode creates and updates assets; simplest, needs an account or an API key on CI via `-allowProvisioningUpdates`), or **manual signing** with downloaded profiles (more control, more maintenance). fastlane `match` stores certificates and profiles in an encrypted private repository or cloud bucket; run it `readonly` on CI so CI never creates assets, and keep `MATCH_PASSWORD` a CI secret.
- **App Store Connect API key:** the `.p8` file can be downloaded only once and Apple keeps no copy. Treat it like a password: CI secret, never committed, revoke it if lost. Individual keys cannot use provisioning endpoints; a team key needs an Admin to create.
- `notarytool` is for macOS Developer ID apps only; iOS apps are not notarised.

### I3. TestFlight and App Store Release
- TestFlight: up to 100 internal testers (App Store Connect users) and 10,000 external testers; the first build for an external group goes through Beta App Review; builds expire after 90 days. fastlane `pilot` (`upload_to_testflight`) uploads builds and can distribute to groups.
- Build numbers must increase for each upload within a version; let CI set them (run number), or let Xcode manage them (`manageAppVersionAndBuildNumber`, default yes on upload).
- **Phased release** ramps a version to automatic-update users over seven days (1, 2, 5, 10, 20, 50, 100%) and can be paused for up to 30 days in total; manual downloads always get the latest version. It is not a kill switch: it cannot recall a bad build. Pair it with a feature flag and a fast fix-forward build.
- Before submission use the store-rejection checks in `fundamentals` §7.

### I4. XCFramework and SwiftPM Binary Distribution (KMP)
- Kotlin: create `XCFramework()` and add each Apple target's framework with the same `baseName`; the Gradle plugin registers `assemble<Name>{Debug,Release}XCFramework`. Only `api` dependencies can be exported.
```kotlin
val xcf = XCFramework()
listOf(iosArm64(), iosSimulatorArm64()).forEach { target ->
    target.binaries.framework { baseName = "Shared"; isStatic = true; xcf.add(this) }
}
```
```sh
./gradlew :shared:assembleSharedReleaseXCFramework
(cd shared/build/XCFrameworks/release && zip -r Shared.xcframework.zip Shared.xcframework)
swift package compute-checksum shared/build/XCFrameworks/release/Shared.xcframework.zip
```
(Task and output names follow the Gradle plugin's pattern; confirm them on your project.)
- SwiftPM remote binary: `.binaryTarget(name:url:checksum:)` with a zip that has the `.xcframework` at its root, hosted at a URL the consumer can read; recompute the checksum on the final zip (any change breaks it). A local binary uses `path:` and no checksum. For non-Kotlin libraries: `xcodebuild -create-xcframework -framework <path> ... -output <path>` (a prebuilt framework or library per platform slice).
- Final Apple binaries and cinterop need a macOS host; publish all artifacts from one host.
- Interop API shape and the Xcode embed script: `kmp-shared-core` §7.

## C. Cross-platform CI/CD

### C1. Pipeline Design
- Stages: pull request (build, unit tests, lint, shared-code tests on Linux) -> main (signed artifact to the internal track or TestFlight) -> release (approval gate, staged rollout). Run Apple jobs only for what needs macOS (iOS build, test, archive); UI tests nightly or on a label.
- **GitHub Actions rules:**
  - Cache keys come from lockfiles (`Package.resolved`, Gradle files); caches are immutable, so change the key to change the content; default limit 10 GB per repository with 7-day idle eviction; never cache secrets. Cache SwiftPM's resolved directory, not DerivedData.
  - Set `permissions` explicitly (read by default, raise per job); setting any key sets the others to none. Pin third-party actions to a full commit SHA. Pass untrusted values (`${{ github.event... }}`) through `env`, not inline shell. Protect release jobs with an Environment that requires reviewers.
  - Avoid `pull_request_target` and `workflow_run` with untrusted code; they expose secrets and enable cache poisoning.
  - Use `concurrency` with `cancel-in-progress` for pull-request builds, but never cancel a running release.
  - OIDC gives short-lived cloud credentials without stored keys; the stores themselves use an API key (App Store Connect) or a service account (Play).
  - macOS runners: `macos-latest` is macOS 26 on Apple silicon; labels for specific macOS and Xcode versions change, so select Xcode explicitly and check the runner image documentation; private-repository macOS minutes are billed at a higher rate.
```yaml
name: android
on: { pull_request: {}, push: { branches: [main] } }
concurrency: { group: "android-${{ github.ref }}", cancel-in-progress: true }
permissions: { contents: read }
jobs:
  build:
    runs-on: ubuntu-latest
    timeout-minutes: 30
    steps:
      - uses: actions/checkout@FULL_COMMIT_SHA
      - uses: actions/setup-java@FULL_COMMIT_SHA
        with: { distribution: temurin, java-version: 17 }
      - uses: gradle/actions/setup-gradle@FULL_COMMIT_SHA
      - run: ./gradlew lintDebug testDebugUnitTest assembleDebug
  release:
    if: github.ref == 'refs/heads/main'
    needs: build
    environment: production
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@FULL_COMMIT_SHA
      - name: Decode upload keystore
        env: { KS_B64: "${{ secrets.UPLOAD_KEYSTORE_B64 }}" }
        run: echo "$KS_B64" | base64 --decode > "$RUNNER_TEMP/upload.jks"
      - run: ./gradlew bundleRelease
        env:
          UPLOAD_KEYSTORE_PATH: ${{ runner.temp }}/upload.jks
          UPLOAD_STORE_PASSWORD: ${{ secrets.UPLOAD_STORE_PASSWORD }}
          UPLOAD_KEY_ALIAS: ${{ secrets.UPLOAD_KEY_ALIAS }}
          UPLOAD_KEY_PASSWORD: ${{ secrets.UPLOAD_KEY_PASSWORD }}
      - uses: actions/upload-artifact@FULL_COMMIT_SHA
        with:
          name: release
          path: |
            app/build/outputs/bundle/release/*.aab
            app/build/outputs/mapping/release/mapping.txt
```
(A skeleton: replace the placeholders, then confirm the action versions, paths and the setup-gradle cache behaviour on pull requests.)
- Upload test reports, `.xcresult` bundles, `mapping.txt` and dSYMs as artifacts; fail on a run with zero tests; tag the released commit.

### C2. Versioning and the Release Train
- Android `versionCode` and the iOS build number come from the CI run (monotonic, unique); the marketing version is set when the release branch is cut. Keep a derived `versionCode` within the 2100000000 ceiling.
- Train: cut a branch, soak on the internal track and TestFlight, accept only fixes after the cut, release with a staged rollout and your halt thresholds, flag off first, then hotfix with a higher number.
- **Choosing how to derive `versionCode`** (Play accepts values up to 2100000000 and rejects one already used; each release needs a greater value):

| Scheme | Good | Fails when |
|---|---|---|
| CI run number of one release workflow | simple, monotonic | the workflow is renamed or recreated (counter restarts), or two workflows publish the same app |
| Encoded version, for example `major*1_000_000 + minor*10_000 + patch*100 + build` | readable, orderable, a hotfix on an old line stays below newer lines | a field overflows its digits; check the maximum against the ceiling |
| `git rev-list --count HEAD` | no external state | shallow clones (set full fetch depth), history rewrites, hotfix branches that count fewer commits |
| Unix timestamp in seconds | needs no state | two builds in the same second collide; leaves no room for a readable version; the value passes the 2100000000 ceiling in 2036 |

  Pick one scheme per app, compute it in CI only for release variants, and write the result into the build metadata so a store number maps back to a commit. The marketing version (`versionName`, iOS short version) is a product decision (semantic or calendar based) and is not used for ordering. On iOS, App Store Connect expects each uploaded build number to be unique within its marketing version and to increase (confirm the exact rule in current App Store Connect help); keep it equal to the same CI counter.
- **Release automation that stays trustworthy** (halt thresholds and what to watch after rollout: `fundamentals` section 8): build the artifact once from the tagged commit and promote that same artifact (Play: promote the release from internal to closed to production; iOS: submit the build already tested in TestFlight); rebuilding per track means you ship something you did not test. Keep the tag, version numbers, the `mapping.txt` or dSYMs and the changelog together as release assets. Generate the changelog from merged pull request titles or labels rather than by hand. Make the release job re-runnable: a failed upload must not burn a version number twice without anyone noticing.
- **Build reproducibility (same inputs, same artifact):** pin the toolchain (Gradle wrapper, a JDK toolchain, Xcode version, `Gemfile.lock` for fastlane), remove dynamic versions (`+`, `latest`, `-SNAPSHOT`), and lock resolution with Gradle dependency locking (`dependencyLocking { lockAllConfigurations() }`, write with `--write-locks`, commit `gradle.lockfile`; a mismatch fails the build by default; it covers project configurations, not buildscript ones). Gradle also supports dependency verification (checksums in `gradle/verification-metadata.xml`); its page could not be read for this skill, so follow the Gradle documentation before adopting it. Gradle 9.0 and later builds every archive task (`Jar`, `Zip`, ...) reproducibly by default (deterministic file order, fixed timestamps and permissions); on older Gradle versions set `isReproducibleFileOrder = true` and `isPreserveFileTimestamps = false` on your archive tasks and check that version's documentation. Do not embed timestamps, hostnames or random values in `BuildConfig` or Info.plist. Test it: build twice on clean runners and compare checksums of the unsigned outputs; signing, tool versions and embedded paths are the usual differences, and bit-for-bit equality is not guaranteed for every Android or Xcode output, so treat a mismatch as a lead to investigate, not automatic proof of tampering.

### C3. Failure Triage
| Symptom | Likely cause | First check |
|---|---|---|
| Play: version code already used | duplicate or lower `versionCode` | CI numbering and last upload |
| Play: signed with the wrong key | uploaded with the app signing key or another upload key | `signingReport`, registered upload certificate |
| Release crashes, debug works | R8 removed reflected code | `configuration.txt`, add a narrow keep rule |
| Unreadable production stack trace | `mapping.txt` overwritten or never archived | per-release mapping archive |
| Gradle slow or out of memory | default heap, kapt, cache off | `jvmargs` heap plus metaspace, Build Analyzer |
| Cache never hits on CI | key contains a changing file, or ephemeral runner | key from lockfile hash |
| iOS: no signing certificate or profile mismatch | wrong keychain, `match` readonly missing an asset | match type, keychain on the runner |
| Upload rejected for Xcode or SDK | Xcode below the current requirement | pin the required Xcode |
| Validation: missing privacy manifest or reason | SDK without a manifest | add manifest, update the SDK |
| Duplicate build number on upload | build number not incremented | CI number |
| Swift package checksum error | zip changed after the checksum | recompute on the final zip |
| Kotlin XCFramework name mismatch | different `baseName` across slices | one `baseName` |
| CI green with no tests | empty test run | fail on zero tests |
| Secret appears in a log | derived or encoded value not registered as a secret | rotate it, delete the log |

## Topic Router

- **Version catalog, convention plugins, AGP 9 migration, SDK values** -> `android-fundamentals` §9
- **SwiftPM usage, dependency choices, app lifecycle** -> `ios-fundamentals` §7
- **Module structure, framework API shape, Xcode embed script** -> `kmp-shared-core` §2, §7
- **Release checklist, store-rejection checks, test strategy, flags** -> `fundamentals` §7
- **Startup, size and Baseline Profile measurement** -> `performance`
- **Build modularisation decisions** -> `mobile-architecture`

## References

- Optimize build speed: https://developer.android.com/build/optimize-your-build
- App signing: https://developer.android.com/studio/publish/app-signing
- Shrink code (R8): https://developer.android.com/build/shrink-code
- Troubleshoot R8: https://developer.android.com/topic/performance/app-optimization/troubleshoot-the-optimization
- Play target API requirements: https://support.google.com/googleplay/android-developer/answer/11926878
- Android vitals: https://developer.android.com/topic/performance/vitals
- Gradle build cache and configuration cache: https://docs.gradle.org/current/userguide/build_cache.html, https://docs.gradle.org/current/userguide/configuration_cache.html
- Distributing your app: https://developer.apple.com/documentation/xcode/distributing-your-app-for-beta-testing-and-releases
- Apple upcoming requirements: https://developer.apple.com/news/upcoming-requirements/
- TestFlight overview: https://developer.apple.com/help/app-store-connect/test-a-beta-version/testflight-overview
- Phased release: https://developer.apple.com/help/app-store-connect/update-your-app/release-a-version-update-in-phases
- Binary frameworks as Swift packages: https://developer.apple.com/documentation/xcode/distributing-binary-frameworks-as-swift-packages
- Kotlin native binaries and XCFrameworks: https://kotlinlang.org/docs/multiplatform/multiplatform-build-native-binaries.html
- fastlane: https://docs.fastlane.tools/actions/match/, https://docs.fastlane.tools/actions/build_app/, https://docs.fastlane.tools/actions/upload_to_testflight/
- GitHub Actions dependency caching: https://docs.github.com/en/actions/reference/workflows-and-actions/dependency-caching

## Verification Markers
verified-for: ["android", "ios", "kmp"]
passes-linter: true
compile-test: partial
reviewed-by: "Mobile-Skills Project"
note: "v1.0.0. Android, Play, Gradle, GitHub Actions, fastlane, TestFlight, phased release and XCFramework facts checked against official pages on 2026-12-22; xcodebuild flags and ExportOptions keys checked with the local Xcode 26.5 help output. The workflow YAML and plist were syntax-checked; the Gradle and Kotlin snippets were not built against a real project. Not verified: AGP 9.3 optimization DSL stability, Play halt and resume mechanics, next Play target level, Xcode image contents on GitHub runners, expedited App Review, certificate and profile validity periods, fastlane base64 API-key parameters. The versionCode ceiling and train advice are standard practice, not an official recommendation. Ideas from the Apache-2.0 kotlin-kmp-claude-agent-skills (Mariano Miani) and chrisbanes/skills (log hygiene) were re-derived; no text copied."
enrichment-note: "enrichment 2026-12 (re-verified): Gradle dependency locking and the Gradle 9 reproducible-archive default read on the Gradle pages; the dependency-verification page returned no readable text, so no claim about it is made beyond pointing to its documentation. The versionCode ceiling is from the Android versioning page. The iOS build-number rule and the version-code schemes are recommendations, not checked against App Store Connect documentation."

## Token Impact
estimated-tokens: 6419
baseline-without-skill: 2000
