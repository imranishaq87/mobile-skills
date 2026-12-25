---
name: fundamentals
description: "Cross-platform mobile engineering principles: lifecycle and constraints, architecture, testing, debugging, code review, dependency management, CI/CD and release, observability, documentation"
license: "Apache-2.0"
metadata:
  author: "Mobile-Skills Project"
  version: "2.0.0"
  provider: "Mobile-Skills"
  agent_version: "1.0"
---

# Mobile Development Fundamentals

## Core Principle

Mobile apps run on devices that are slow, battery-limited, intermittently connected, and interrupted at any time, and they ship through stores that you cannot hot-fix. Engineering practice must account for that.

1. **The OS owns the process.** Apps are paused, killed and restored; configuration, locale, permissions and network change underneath you.
2. **Budgets:** battery, memory, startup time, binary size, data use, frame time.
3. **Platform conventions beat custom behaviour** (navigation, permissions, notifications, back/swipe-back).
4. **Releases are slow and irreversible:** test before shipping, ship gradually, keep a kill switch.
5. **Automate the boring checks:** tests, lint, build and dependency scanning run on every change.

This skill holds the platform-neutral practice. Platform detail lives in `android-fundamentals`, `ios-fundamentals`, `kmp-shared-core`. UI and accessibility in `ui-ux`. Profiling in `performance`.

## Procedure

### 1. Lifecycle and Constraints
- Never assume continuous execution. Persist user input and draft state as it changes, restore on relaunch, and make operations resumable and idempotent.
- Android: Activity/process lifecycle, `ViewModel` plus saved state. iOS: `scenePhase`, scene restoration. Details in the platform skills.
- Background execution is restricted on both platforms: use the system schedulers (WorkManager on Android; `BGTaskScheduler` and background `URLSession` on iOS) for deferrable work, and do not rely on exact timing.

| Resource | Rule |
|---|---|
| Battery | Batch network and sensor use; avoid polling (use push or scheduled work); stop location and sensors when not needed |
| Memory | Bound caches; release on memory warnings; test on low-end devices; watch image sizes |
| Network | Assume slow, offline and metered; timeouts and retry with backoff and jitter; cache; make writes retry-safe |
| Storage | Separate durable data from disposable caches; migrate schemas; do not store large blobs in databases |
| Startup | Defer non-essential initialisation; measure cold start (see `performance`) |

### 2. Architecture That Travels
Structure decisions (MVVM vs MVI, modularisation, DI scopes, offline-first sync, feature flags): `mobile-architecture`.
- Layers: UI -> state holder (ViewModel or observable model) -> repository -> data sources (database, network). One source of truth, usually local storage; network refreshes it. Unidirectional data flow: state down, events up.
- Keep business rules out of views; inject dependencies through constructors so they can be replaced in tests. Prefer small modules with clear boundaries once a team or app grows.
- Share code across platforms only where it pays: networking, models, rules and storage logic through KMP (`kmp-shared-core`), with native UI unless a shared UI is a deliberate decision (`ui-ux`).
- Make error, loading, empty and offline states part of every data type, not an afterthought.
- **Adding a feature:** first read an existing similar feature (module and source-set placement, state pattern, error model, tests) and follow it rather than inventing a parallel pattern; write a short plan (files, source of truth, tests); build the smallest vertical slice; self-check for layer leaks (DTOs in UI), contradictory state, hard-coded strings, missing cancellation and double submission.

### 3. Testing Strategy
- **Pyramid:** many fast unit tests (logic, state holders, repositories with fakes), fewer integration tests (database, serialization, workers/background tasks), few end-to-end UI tests for critical journeys (sign in, purchase, core flow).
- Prefer fakes you write over mocks of your own types; make time, randomness, dispatchers and network injectable; no real network or sleeping in tests.
- Test behaviour through the public surface. Cover: error and empty paths, process restoration, permission denied, offline, large text and dark theme for key screens.
- Deterministic async: Android `runTest` and Turbine (`android-fundamentals`); Swift Testing/XCTest `async` tests (`ios-fundamentals`); shared code via `kotlin.test` (`kmp-shared-core`).
- Flaky tests: fix or delete, never retry-until-green silently. Quarantine with a ticket and a deadline. Typical causes: real clocks, network or animations, shared state between tests, unseeded data, ordering. If the test runner retries failures, report retried passes as flaky, not as green.
- UI and end-to-end tests: use deterministic data (launch arguments or a test backend, fixed locale, time zone and device size), wait on explicit conditions, never sleeps. Native tools (Compose test rules or Espresso, XCUITest) for app-owned flows; a black-box tool such as Maestro when flows cross apps or you need one script for both platforms. Snapshot tests: pin device, locale and font scale, and review diffs rather than re-recording blindly. Build test data with builders, not copied fixtures.
- Add a regression test with every bug fix, and see it fail before the fix; take expected values from independent facts, not from the code under test. Track coverage of changed code rather than chasing a global percentage.
- Device coverage: a few real devices (a low-end one, a small screen, a tablet or foldable if supported, oldest supported OS) plus emulators or simulators in CI.
- Accessibility checks are part of testing (scanner tools, screen reader pass); see `ui-ux`.
- Recipes and gotchas behind these points (runTest and Turbine, Swift Testing, Compose and XCUITest, Room and WorkManager, flaky triage, CI test tiers, characterization tests): `mobile-testing`.

### 4. Debugging Workflow
1. **Reproduce** with exact device, OS version, app version, build type, data and network. Add logging only if you cannot reproduce.
2. **Isolate:** is it logic, state, timing, lifecycle, environment, or data? Bisect (git bisect, disable features, older build).
3. **Observe:** debugger and breakpoints; Android Studio Logcat, Layout Inspector, App Inspection (database, network); Xcode debugger, View Debugger, Memory Graph, Instruments; network proxy (Charles, Proxyman, mitmproxy) for HTTP issues.
4. **Common mobile causes:** lifecycle and process death (state lost), main-thread work (hangs), retained references (leaks), race on rotation or scene change, stale cache, time zone and locale, permission state, release-only failures from code shrinking (R8) or optimisation.
5. **Fix at the cause** (the producer of the bad value, not the symptom), search for sibling occurrences of the same bug, add a regression test that fails first, and note the lesson in the PR.
- Bug type, first thing to check: UI wrong (state shown vs state held, recomposition/`body` inputs); state lost (process death, `SavedStateHandle`/`rememberSaveable`); wrong data (mapper at a model boundary, serialization defaults); stale data (cache, source of truth); coroutine or Flow (scope, cancellation, dispatcher, collection lifecycle); intermittent (race, ordering, unsynchronised state); navigation (back stack, arguments, deep link); platform-specific (OS version, permission state, OEM). Diagnose battery and heat problems with a controlled comparison and two independent signals (`performance`).
- Crashes in production: symbolicate (Android mapping file upload, iOS dSYMs), group by signature, look at breadcrumbs and device/OS spread before guessing.
- Understanding a build or third-party SDK (your own app, or an SDK you ship, for debugging, size or compliance): inspect size with APK Analyzer or `apkanalyzer` and Xcode's App Thinning report; read merged manifests and entitlements; list what an SDK does by reading its documentation and privacy manifest, then compare with what your debug build sends through a proxy you control and with your Play data-safety and App Store privacy answers. Decompiling or bypassing protections in apps you do not own is out of scope for this skill set.

### 5. Code Review Checklist
- **Correctness:** edge cases, cancellation, null/empty, lifecycle and configuration changes, thread/actor confinement, error handling that does not swallow cancellation.
- **State and architecture:** one source of truth, no logic in views, no context or view leaks into long-lived objects, dependencies injected.
- **UI:** accessibility labels and touch targets, text scaling, dark mode, RTL, all states handled (`ui-ux`).
- **Data and migrations:** schema changes have migrations and tests; serialization is backward compatible; network DTOs separate from domain models.
- **Performance:** no heavy work on the main thread, lists keyed and lazy, no unbounded growth (`performance`).
- **Dependencies and permissions:** new libraries justified (size, maintenance, licence); new permissions and manifest or Info.plist changes minimised and explained.
- **Tests and docs:** behaviour covered; public APIs and non-obvious decisions documented.
- **Security and privacy:** no secrets or tokens in code or logs; user data not logged; new data collection reflected in store privacy disclosures. For deeper guidance use official platform documentation.
- **Depth by risk:** classify the change (low, medium, high: money, auth, data migration, background work, public API). For every changed constant (timeout, retry count, TTL, limit) write old value, new value and unit, and check it is plausible (seconds versus milliseconds). Rate findings high, medium or low, and escalate to an architecture review when module boundaries, source sets, the source of truth or the exported API surface change. The approver states exactly what was verified (ran it, read it, tested it), and asks "how would we notice this breaking?" and "how do we undo it?" (flag, staged rollout, revert). When an agent wrote the change, review it with fresh context from the diff and intent only.
- Keep reviews small (a few hundred changed lines), review within a working day, and separate refactors from behaviour changes.

### 6. Dependency Management
- Add a dependency only when the platform or standard library does not solve it and its cost is lower than writing it: check maintenance activity, licence compatibility, binary size, transitive dependencies, privacy and data collection (iOS privacy manifests; Play data safety).
- Pin versions in one place: Android version catalog (`libs.versions.toml`) with the Gradle wrapper; iOS Swift Package Manager with committed `Package.resolved`; KMP through the Gradle catalog. Commit lockfiles.
- Upgrade on a schedule (for example monthly) in small batches, with an automated update tool (Renovate or Dependabot) opening pull requests that CI verifies. Read changelogs for breaking and behaviour changes; upgrade the toolchain (Gradle, AGP, Kotlin, Xcode, Swift) deliberately, checking compatibility tables.
- Scan for known vulnerabilities and licence issues in CI. Remove unused dependencies. Wrap third-party SDKs (analytics, crash, ads) behind your own interface so they can be replaced and disabled.

### 7. CI/CD and Release
Build, signing, R8, Play and App Store mechanics and pipeline templates: `mobile-delivery`.
- **On every pull request:** build, unit tests, lint/static analysis (Android Lint, detekt, ktlint; SwiftLint/SwiftFormat), dependency checks, and optionally UI tests on an emulator or simulator. Cache Gradle and SPM; fail fast; keep the pipeline under about 15 minutes.
- **On merge to main:** build signed artefacts (Android AAB; iOS archive), upload to an internal track (Play internal testing, TestFlight). Version codes and build numbers come from CI and only increase.
- **Release:** staged rollout (Play staged rollout; App Store phased release), watch crash-free rate, ANR/hang rate and key metrics, halt on regression. Use feature flags or remote config for risky features and as a kill switch, because a store review delays hot fixes.
- **Signing:** store keystores, certificates and API keys in the CI secret store, never in the repository; use Play App Signing and App Store Connect API keys. Separate debug, staging and release configurations.
- Tools: GitHub Actions, GitLab CI, Bitrise, Codemagic, Xcode Cloud; fastlane for scripted upload. iOS builds need macOS runners.
- Keep a release checklist: changelog, version bump, store metadata and privacy answers, tested upgrade from the previous version, minimum OS supported, rollback plan.
- **Store rejection checks before submitting** (verify against the current App Review Guidelines and Play policies): iOS usage-description strings for every protected API, privacy manifest with required-reason APIs declared, Restore Purchases and subscription terms for in-app purchases, in-app account deletion if users can create an account, no placeholder text or test data, no `localhost` or `http://` endpoints, no unnecessary App Transport Security exceptions, no tokens or personal data in logs; Play data-safety form and target SDK level match the build.
- A CI job that can pass while running zero tests (or with a missing report) is a defect: fail on empty test runs.

### 8. Observability and Analytics
- **Logging:** structured, levelled, no personal data; Android `Log` or Timber, iOS `Logger` (`os.Logger`); shared code through a small logging interface. Strip or lower verbose logs in release.
- **Crash and error reporting:** Crashlytics, Sentry or similar; include app version, OS, device, breadcrumbs; upload mapping files and dSYMs.
- **Performance and health:** Android vitals and Firebase Performance; MetricKit and Xcode Organizer metrics (`performance`).
- **Production diagnostics: pick the signal, then the first action.** A crash reporter alone misses whole classes of termination.

| What users see | Signal and source | First action |
|---|---|---|
| Java/Kotlin crash, native crash | crash reporter; Android vitals; iOS Xcode Organizer Crashes and TestFlight crash reports | symbolicate with the matching `mapping.txt` or dSYM, group by signature, check version, OS and device spread |
| Android ANR | Android vitals; `ApplicationExitInfo` (API 30+, reason `REASON_ANR`) with `getTraceInputStream()` for the main-thread trace (may be unavailable) | read the main-thread stack in the trace: blocked on a lock, IO or binder call, or busy |
| App "disappears" with no crash | Android: exit reasons `LOW_MEMORY` (not reported on every device; otherwise `SIGNALED` with SIGKILL), `EXCESSIVE_RESOURCE_USAGE`; iOS: jetsam event report (memory termination, no backtraces) | treat as memory pressure, compare footprint at termination with the device class (`performance`) |
| `USER_REQUESTED` exit on Android | user swiped away or force-stopped | not a defect; exclude from crash counts |
| iOS hang, CPU or disk-write exception, slow launch | MetricKit diagnostic payloads (iOS 14+, delivered promptly from iOS 15), Organizer metrics | open the call stack tree in the diagnostic, reproduce with the Hangs instrument |
| Slower than before, no error | Android vitals, Organizer and MetricKit metrics (daily, aggregated) | compare per version and device class; launch metrics stop at the first frame, so add signposts for later work |

  Facts to rely on: Android vitals counts the share of daily active users who had at least one user-perceived crash or ANR. Google Play's bad-behaviour thresholds are 1.09% (crash) and 0.47% (ANR) of daily active users across all device models, and 8% of daily users on any single phone model (4% crash and 5% ANR per watch model); exceeding the overall threshold can make the app less discoverable on Google Play. Check the current Android vitals page, because thresholds can change. A user-perceived crash happens while the user is engaged with the app, and a user-perceived ANR is currently only an input-dispatch timeout (5 seconds). On iOS the Crashes organizer does not include watchdog terminations, invalid code-signature crashes, thermal events or jetsam events; those come from the device. Crash reports need the `.ips` or `.crash` extension and the dSYM whose UUID matches the binary to symbolicate. In the newest SDKs Apple marks `MXMetricManager` and the other `MX*` types deprecated ("Use `MetricManager` instead") and delivers `MetricReport` and `DiagnosticReport` values through asynchronous sequences from iOS 27 and macOS 27; below that, keep using the `MX*` subscriber API and check your deployment target.
- **Release health gates.** Before a staged rollout starts, write the halt rule: crash-free and ANR or hang rate for the new version against the previous version's same-age cohort, per device class, with a minimum number of sessions before the comparison counts. Alert on a new top crash signature, not only on the aggregate rate. After a regression: stop the rollout, flag the feature off if a flag exists, ship the fix as a new higher build, add the regression test, and record the signature so a recurrence is recognised.
- **Analytics:** define events and properties in a tracking plan, minimise collection, honour consent and platform rules (App Tracking Transparency on iOS, data safety and consent rules on Android, GDPR/CCPA).

### 9. Documentation and Team Practice
- Keep a short README (setup, build, test, release), an architecture overview with a module diagram, and decision records (ADRs) for choices that are hard to reverse (database, DI, navigation, shared-UI decision).
- Document public module APIs (KDoc, DocC) and non-obvious behaviour in code comments that explain why.
- Record the supported OS range, device matrix and tool versions in one place; update it when minimums change.
- Write pull request descriptions with what, why, how tested, screenshots for UI changes. State measurements with device, OS, build and date, and show the denominator (for example "p95 of 20 cold starts on a mid-range device"), never a bare number.

### 10. Working in an Existing Project
Most tasks change an app that already exists: orient first, match what is there, then prove the change works.

**Orient before editing**
- Identify the stack from markers: `settings.gradle(.kts)` with `gradle/libs.versions.toml` (Android or KMP; `build-logic/` holds convention plugins); `*.xcworkspace`, `*.xcodeproj` or `Package.swift` (iOS; schemes via `xcodebuild -list`); a `commonMain` source set (KMP).
- Read the repo's own guidance first (README, CONTRIBUTING, AGENTS.md, lint config), then copy the nearest similar feature: UI toolkit, state holder, DI, navigation, persistence and test style.
- Do not migrate (XML to Compose, `LiveData` to `Flow`, `ObservableObject` to `@Observable`, CocoaPods to SPM, kapt to KSP) or bump toolchain and dependency versions unless asked; name them as follow-ups. Check `minSdk` or the deployment target before using a newer API.

**Verify, narrowest first** (replace `<placeholders>`; use `./gradlew` when the repo has the wrapper)

| Goal | Android (Gradle) | iOS / Swift |
|---|---|---|
| Tests for one module or scheme | `./gradlew :<module>:test<Variant>UnitTest`; one class: `--tests '<ClassName>'` | `xcodebuild -scheme <scheme> -destination 'platform=iOS Simulator,name=<device>' test`. Swift package: `swift test --filter <regex>` |
| Static checks | `./gradlew :<module>:lint<Variant>` | the project's SwiftLint or SwiftFormat config, if present |
| On a device | `./gradlew :<module>:connected<Variant>AndroidTest` (needs `adb devices` to list one) | a UI test target through the same `xcodebuild` command |

- Android reports: `<module>/build/reports/tests/` (HTML) and `build/test-results/` (XML); lint prints its report path.
- Find an iOS destination with `xcrun simctl list devices available` or `xcodebuild -scheme <scheme> -showdestinations`.
- Shared KMP code: `kmp-shared-core` section 9.

**When it fails**
- Read the first error (Gradle "What went wrong", the first `error:` line in Xcode output), not the last line. Rerun only the failing target; add `--stacktrace` or `--info` (Gradle) for detail, and `--continue` to see every failing task.
- Decide the cause with evidence: your change, an already-failing test (compare with unmodified code in a clean checkout), or the environment (SDK, JDK, simulator, signing, network). Do not bump versions blindly (compatibility: `android-fundamentals` section 9).
- Never delete, skip or loosen a test, raise a threshold or run with `-x test` to get green. If behaviour changed on purpose, update the test and say why.
- Report exactly which commands ran and their results. If you could not run something (no device, simulator or SDK), say so and give the command for the user; never claim a test passed that was not run.

For a large inherited or unfamiliar app, `reverse-engineering` covers the authorization gate, dependency inventory, inspection of your own builds and characterization tests before change.

Related: testing principles in section 3 above; `android-fundamentals` section 10; `ios-fundamentals` section 8; `mobile-delivery` for CI and release.

## Topic Router

- **architecture / modularisation / DI / offline-first** -> `mobile-architecture`; **signing / release / CI pipelines** -> `mobile-delivery`
- **android**: Android components, Compose architecture, Room, WorkManager, Gradle -> `android-fundamentals`
- **ios**: SwiftUI, SwiftData, background tasks, SPM, Xcode -> `ios-fundamentals`
- **kmp**: shared modules, expect/actual, shared tests -> `kmp-shared-core`
- **kotlin / swift**: language details -> `kotlin-basics` / `swift-basics`
- **ui**: UI patterns, accessibility, adaptive layout -> `ui-ux`; **polish and visual craft** -> `ui-pro-max`
- **understanding an inherited or unfamiliar app** (yours or authorised): architecture and dependency discovery, binary and runtime inspection of your own builds, migration planning -> `reverse-engineering`
- **writing, fixing or organising tests** (Turbine, Swift Testing, Compose and XCUITest, flaky triage, test CI) -> `mobile-testing`
- **performance**: profiling, startup, memory, jank -> `performance`

## References

- Android app quality and testing: https://developer.android.com/quality, https://developer.android.com/training/testing
- Apple testing and distribution: https://developer.apple.com/documentation/xcode/testing, https://developer.apple.com/testflight/
- Play Console release management and staged rollouts: https://support.google.com/googleplay/android-developer
- App Store Connect phased release: https://developer.apple.com/help/app-store-connect/
- fastlane: https://docs.fastlane.tools/
- Gradle version catalogs: https://docs.gradle.org/current/userguide/platforms.html
- Swift Package Manager: https://www.swift.org/package-manager/

## Verification Markers
verified-for: ["android", "ios", "kmp"]
passes-linter: true
compile-test: false
reviewed-by: "Mobile-Skills Project"
note: "v2.0.0 replaced v1.0.0. Process guidance only; no code to compile. Tool names reflect established practice and were not re-fetched; confirm current status of third-party tools before adopting. Section 10 commands were checked on 2026-12-23 against local xcodebuild, simctl, swift and Gradle help output and the official Android and Gradle command-line pages; they were not run against a project."
enrichment-note: "enrichment 2026-12 (re-verified): Android vitals thresholds and definitions (vitals, ANR and crash pages), ANR timings and ApplicationExitInfo reasons; Apple crash-report, symbolication, jetsam and MetricKit pages read in a browser, including the MXMetricManager deprecation and the MetricManager replacement. Thresholds and the MetricKit transition change over time: re-check."

## Token Impact
estimated-tokens: 5990
baseline-without-skill: 1800
