---
name: reverse-engineering
description: "Understand unfamiliar or inherited mobile apps you own or are authorised to analyse: authorization and boundaries, architecture and dependency discovery, Android and iOS binary and runtime inspection, API behaviour of your own builds, symbolication, interoperability and migration planning"
license: "Apache-2.0"
metadata:
  author: "Mobile-Skills Project"
  version: "1.0.0"
  provider: "Mobile-Skills"
  agent_version: "1.0"
---

# Reverse Engineering for Understanding and Migration

## Core Principle

Understand what you own or are allowed to analyse, with the least intrusive method that answers the question.

1. **Authorization first**: no analysis starts until ownership or written permission is recorded (section 1).
2. **Source before binary, binary before runtime, runtime before proxy**: each step is more intrusive and more sensitive than the last.
3. **Own builds only for behaviour**: dev or staging builds, test accounts, your own or staging backends.
4. **Questions drive inspection**: keep a question log; do not dump everything a tool can print.
5. **Findings become documents and tests** before any change (section 8).
6. **Treat artifacts as confidential**: decompiled output, traces, captures and archives stay out of commits, public issues and prompts to outside services.

Tags used below: unmarked commands were checked against the platform documentation or run locally (see Verification Markers); "(recommendation)" means this skill's advice, not documented behaviour; "(not verified, check docs)" means do not rely on it without reading the current docs.

## Procedure

### 1. Authorization and Safe Boundaries (pass this gate first)

This is engineering guidance, not legal advice. Laws, licences and contracts differ by jurisdiction, and "no reverse engineering" clauses in licences or terms may be enforceable (ask a lawyer when unsure).

| Gate question | Pass condition | If it fails |
|---|---|---|
| Ownership | You or your employer own the code, or you hold written client or employer authorization, or the artifact is open source or licence-permitted | Stop and ask the owner |
| Provenance | You know where the artifact came from: your CI archive, a build you uploaded, a dev build, a handover package | If the answer is "downloaded from a store", ask for source or a CI artifact instead |
| Scope | Written down: package IDs or bundle IDs, environments (own dev or staging backend only), who authorised it, the questions to answer | Write it before starting |
| Contract | EULA, NDA or client contract does not forbid analysis | Stop and ask |
| Data | Test devices or simulators, test accounts, no production user data | Create test data |
| Environment | Debug or staging build against your own or staging servers | Build one; never probe production or third-party servers |

Handling rules:
- Read-only first. Ask before commands that clear data (`pm clear`), uninstall, or change settings on a shared device.
- Never log, commit or paste secrets (keystores, `keystore.properties`, tokens, certificates). Do not put signing passwords in commands that reach shell history or CI logs.
- Redact tokens, cookies and personal data in captures; delete them when the question is answered.

Stop conditions: owner unclear, scope grows past what was authorised, a step needs production data or someone else's account, the artifact is a third party's app, or a licence forbids analysis. Stop, record why, ask the owner.

Not covered, do not ask this skill; stop and ask the owner: protection or detection evasion (anti-tamper, root, jailbreak, emulator or debugger detection, certificate pinning), licence, DRM, paywall or purchase bypass, extracting credentials, tokens, keys or user data, unauthorised access to apps, accounts, devices or backends, malware analysis or creation, and repackaging, re-signing or redistributing others' apps.

### 2. Orientation from Source (preferred whenever source exists)

Do this before touching any binary. Keep a **question log** (a plain file: question, how you will answer it, answer, evidence). Also see `fundamentals` section 10 for orienting in an existing project.

| Step | Android | iOS |
|---|---|---|
| Module and target graph | `./gradlew projects` | `xcodebuild -list -json` (add `-project` or `-workspace`) |
| Build configuration | `build.gradle(.kts)` per module; `minSdk` in Gradle overrides the manifest value | `xcodebuild -showBuildSettings -json -scheme <S> -configuration Release` (deployment target, bundle ID, Swift version, entitlements file, `DEBUG_INFORMATION_FORMAT`); `-json` output was only checked against a Swift package (it returned `[]`), so check it on a real project (not verified) |
| Dependency inventory | `gradle/libs.versions.toml` (`[versions]`, `[libraries]`, `[bundles]`, `[plugins]`) | `Package.resolved`, `Podfile.lock`, `Cartfile.resolved` |
| Resolved dependency tree | `./gradlew :app:dependencies --configuration <name>` (names are project-specific; list first) | `xcodebuild -resolvePackageDependencies -clonedSourcePackagesDirPath <scratch dir>`; Swift packages: `swift package show-dependencies --format json` |
| Why a version won | `./gradlew :<module>:dependencyInsight --dependency <x> --configuration <name>` (unqualified, it fails on a multi-project root) | `Package.resolved` commit and checksum entries |
| Components and entry points | Merged Manifest tab, or `<module>/build/outputs/logs/manifest-merger-<variant>-report.txt` | `Info.plist` URL types, entitlements, scene and app delegate |
| Blind spots | Libraries that add exported components or intent filters through manifest merging | Vendored `.xcframework` or `.framework` files with no lockfile entry |

Then map, in this order (recommendation):
1. **Entry points**: Android application class, launcher activity, services, receivers, providers; iOS `@main` app, app and scene delegates, URL and universal link handlers.
2. **DI graph**: where objects are constructed and scoped (Hilt, Koin, manual containers, SwiftUI environment and init injection). Draw scopes, not every binding.
3. **Navigation graph**: routes, arguments, deep links, back stack ownership.
4. **Data flow**: UI state holder to repository to network and storage; mark the source of truth.
5. **Build files**: convention plugins (`build-logic/`), flavors, signing configs (`./gradlew signingReport` prints signing info per variant; do not paste its output into tickets).

The manifest merger adds every library `<intent-filter>` to the merged result, so a library can add exported entry points. An activity with `android:exported="true"` is launchable by any app.

Do not migrate or upgrade while orienting; record follow-ups.

### 3. Android Inspection

Use a binary only when source is missing or the shipped output is the question (size, merged manifest, what R8 kept). `apkanalyzer` ships in the SDK command-line tools (`cmdline-tools/<version>/bin`); `aapt2` is in `build-tools/<version>`.

| Tool | Question it answers | Command |
|---|---|---|
| `apkanalyzer` | Which app ID and version is this? | `apkanalyzer apk summary app.apk` |
| `apkanalyzer` | What is in the APK? | `apkanalyzer files list app.apk` |
| `apkanalyzer` | What does the merged manifest declare? | `apkanalyzer manifest print app.apk` |
| `apkanalyzer` | Permissions, SDK levels, debuggable flag | `apkanalyzer manifest permissions app.apk`; also `min-sdk`, `target-sdk`, `debuggable` |
| `apkanalyzer` | Package structure, and how many methods per DEX | `apkanalyzer dex packages --defined-only app.apk`; `apkanalyzer dex references app.apk` |
| `apkanalyzer` | What did R8 keep or remove? | `apkanalyzer dex packages --proguard-mappings mapping.txt --proguard-usages usage.txt --proguard-seeds seeds.txt --show-removed app.apk` (files from the same build) |
| `apkanalyzer` | One class's behaviour, only when a question needs it | `apkanalyzer dex code --class <fqcn> app.apk` (prints smali) |
| `apkanalyzer` | Size and release-to-release change | `apkanalyzer apk file-size app.apk`; `apkanalyzer apk compare --different-only old.apk new.apk` |
| `aapt2` | Manifest-derived info, permissions, resources | `aapt2 dump badging app.apk`; `aapt2 dump permissions app.apk`; `aapt2 dump xmltree --file <path> app.apk` |
| Studio APK Analyzer | Same, with a DEX viewer, referenced vs defined methods, Load ProGuard mappings | Build > Analyze APK, or drag the file into the editor |
| `bundletool` | Single APK from an AAB for inspection; split output for a device | `bundletool build-apks --bundle=app.aab --output=app.apks --mode=universal`; `bundletool get-size total --apks=app.apks` |
| `adb` | Is this build installed, and where is its APK? | `adb shell pm list packages -3`; `adb shell pm path <package>`; `adb pull <remote> <local>` |
| `adb` | App Links verification state | `adb shell pm get-app-links <package>` |

Notes:
- `apkanalyzer` CLI is documented for APK files (AAB support: not verified, check docs); convert with `bundletool` first. `bundletool build-apks --mode=universal`, `get-size total` and `dump manifest` ran against a sample AAB (bundletool 1.18.3); other `dump` targets: not verified.
- Play App Signing re-builds and re-signs uploaded AABs, so store APKs differ in signature from local builds; compare certificate fingerprints from the Play Console signing page, not from a local build.
- `mapping.txt` is overwritten on every build (`<module>/build/outputs/mapping/<variant>/`); keep one per release. `configuration.txt` in the same folder holds all merged keep rules; the `-whyareyoukeeping` R8 option explains why a class is kept.
- Compose apps: the Layout Inspector needs the `META-INF/androidx.compose.*.version` files, so do not strip them. Detecting Flutter, React Native or KMP from APK layout: not verified, check docs; read the project's own config instead (section 6).

### 4. iOS Inspection

Prefer your own `.xcarchive` from CI (it holds binaries and dSYMs). Run the tools on the app's main binary and on each embedded framework. The exact layout inside `.xcarchive` and `.ipa` is not verified from Apple docs; list your own archive with `find` instead of assuming paths.

| Tool | Question it answers | Command |
|---|---|---|
| `plutil` | Bundle ID, minimum OS, URL schemes, ATS exceptions, usage strings | `plutil -p <App>.app/Info.plist` |
| `lipo` | Which architectures? | `lipo -info <binary>` (also `-archs`, `-detailed_info`) |
| `vtool` | Platform, minimum OS, SDK it was built with | `vtool -show-build <binary>` |
| `dwarfdump` | Build UUID (to match a dSYM) | `dwarfdump --uuid <binary-or-dSYM>` |
| `otool` | Which frameworks and system libraries are linked (the real SDK inventory) | `otool -L <binary>` (also `-l` load commands, `-h` header) |
| `nm` + `swift-demangle` | Which modules and types exist in a binary | `nm -U <binary> \| xcrun swift-demangle` (a bare `swift-demangle` is not on PATH, use `xcrun`) |
| `codesign` | Entitlements built into the app | `codesign -d --entitlements - --xml <App>.app` |
| `security cms` + `xmllint` | Entitlements in a provisioning profile | `security cms -D -i <profile>.mobileprovision \| xmllint --xpath "/plist/dict/key[text()='Entitlements']/following-sibling::dict[position()=1]" -` |
| `xcodebuild` | App Thinning size per device variant | `xcodebuild -exportArchive -archivePath <x>.xcarchive -exportPath <dir> -exportOptionsPlist <plist>` with `thinning` set to `<thin-for-all-variants>`; read `App Thinning Size Report.txt` |
| `.swiftinterface` | Public API of your own XCFramework without sources | Produced with library evolution (`BUILD_LIBRARY_FOR_DISTRIBUTION`); the binary `.swiftmodule` is not stable across compilers |

Notes:
- The Instruments Network template flags (fault pin) contact with domains on the OS tracking-domain list: use it to audit inherited SDKs against the privacy manifest.
- Decrypting store binaries is not covered (section 1).

### 5. Runtime Behaviour of Your Own Debug Build

Order of intrusiveness: UI inspectors, logs and metrics, storage inspectors, then (only if needed) an inspecting proxy.

| Question | Android | iOS |
|---|---|---|
| Which screen is this view or composable? | Running Devices window, Toggle Layout Inspector (debuggable foreground process; Compose, Views or hybrid; snapshot export) | Debug View Hierarchy button while paused or just after presentation; Environment Overrides for appearance and Dynamic Type |
| Which composables or views recompute? | Layout Inspector component tree: composition and skip counts (API 29+, Compose 1.2.0+); Reset to clear | Instruments SwiftUI template: Long View Body Updates (orange above 500 µs, red above 1000 µs), Hitches |
| Who owns this object, is it leaking? | `adb shell dumpsys meminfo <package>` (counts Views, Activities, AppContexts) | Debug Memory Graph; enable Malloc Stack in the scheme's Diagnostics; Allocations "Mark Generation" per feature |
| What does it log? | Studio Logcat: `package:mine level:INFO`; CLI: `adb logcat ActivityManager:I MyApp:D *:S`, `-b crash` for the crash buffer | Xcode console; Console app; `log` command; breakpoint actions (Log Message, `po`) instead of `print` |
| What endpoints and timings? | Network Inspector (App Inspection): timeline, headers, bodies, call stack; covers `HttpsURLConnection` and OkHttp (so Retrofit); other stacks may not appear | Instruments Network template (headers, bodies, timing; sessions named via `URLSession.sessionDescription`); `URLSessionTaskMetrics` |
| What is stored? | Database Inspector (API 26+; system SQLite, not a bundled SQLite library; live updates make tables read-only; Room DAO queries) | Read your own SwiftData or Core Data model and the file locations in code (inspector tooling not verified here) |
| Why slow to start or janky? | Perfetto or Studio profiler; `adb shell dumpsys gfxinfo <package> framestats` | Time Profiler and Hangs (hangs reported above 250 ms by most Apple tools) |
| How is it launched? | `adb shell am start -W -n <package>/<activity>` (`-W` is documented; `-n` and other intent flags: not verified, re-read the adb intent spec) | Simulator with a Debug scheme; `xcrun simctl list devices available` |

Rules:
- Instruments traces store HTTP traffic unencrypted (Apple's warning): keep `.trace` files out of the repo. Network Inspector rules and Database Inspector edits change responses and data: test data only.
- The simulator does not report memory pressure, so judge memory on a device in a release-like build (`performance`).
- `adb logcat --pid`, `dumpsys activity` and `pm dump` sub-features: not verified, check docs.

**Own-traffic proxy inspection (only when the steps above are not enough)** (recommendation):
1. Scope: your dev build, a simulator or a test device you own, your own or staging backend, test accounts.
2. Use a proxy such as mitmproxy, Proxyman or Charles. Each needs its own CA installed and trusted on the device (iOS: install the profile, then enable full trust under Certificate Trust Settings). Use your own dev CA, never a shared or production one.
3. If your app pins certificates, handle it in your own source with a documented debug-only switch that is compiled out of Release. Do not patch shipped binaries.
4. Remove the CA and clear the proxy settings when finished.
5. Never point a proxy at real users' accounts, third-party backends, or builds you do not own.

**Document the API contract** as you go: host, path, method, auth scheme (type only, no tokens), headers that matter, payload shapes (redacted samples), status and error codes, retry and timeout behaviour, pagination, idempotency. Compare with backend docs or the backend repo; log disagreements as findings, not as fixes.

**Deep link audit** (own app): list custom schemes (`CFBundleURLTypes`, manifest intent filters), iOS associated-domains entitlements, and fetch `https://<domain>/.well-known/apple-app-site-association` (HTTPS, no redirects, one file per subdomain, `appIDs` are `<TeamID>.<BundleID>`; Apple's CDN caches it, `?mode=` bypasses the CDN for private dev servers). Android: `adb shell pm get-app-links <package>`. Compare with routes the app really handles.

### 6. Cross-Platform and KMP Interoperability

What you can say with confidence:

| Stack | Safe statement | Do not assume |
|---|---|---|
| KMP to iOS | The generated Objective-C header is the real Swift-facing contract: KDoc becomes header comments; `swift_name` attributes show Swift names; same-named classes in different packages are renamed by an algorithm the Kotlin docs call not stable yet; `@ObjCName`, `@HiddenFromObjC` and `@ShouldRefineInSwift` control names (refined members get a `__` prefix) | Header location and Gradle link task names: not verified. Find them with `./gradlew tasks --all` and `find build -name "*.h"` |
| KMP binaries | Binary names are `<prefix><buildType><kind>` (for example `debugFramework`); tasks `assembleXCFramework` and `assemble<Name>ReleaseXCFramework` exist | Pin the Kotlin version in migration plans, since generated names can change between releases |
| Flutter | `flutter build ipa` writes an `.xcarchive` under `build/ios/archive/` and an `.ipa` under `build/ios/ipa`; `--build-name` maps to `CFBundleShortVersionString`, `--build-number` to `CFBundleVersion` | Framework names inside the bundle: not verified, check docs |
| React Native | Release JS is compiled to Hermes bytecode (`.hbc`); `global.HermesInternal` is a runtime check, but it can be present without the optimised `.hbc` | Bundle and framework file names: not verified, check docs |
| Any | Read the project's own config (`pubspec.yaml`, `package.json`, `Podfile`, `settings.gradle(.kts)`) | Guessing the stack from binary layout (unverified) |

Compose apps show `androidx.compose.*` packages in `apkanalyzer dex packages` (recommendation, inference from naming). See `kmp-shared-core` and `kotlin-basics`.

### 7. Symbolication and Deobfuscation of Your Own Crash Traces

| Platform | Need | Steps |
|---|---|---|
| Android | `mapping.txt` from the exact release build | `$ANDROID_HOME/cmdline-tools/latest/bin/retrace mapping.txt trace.txt`; with no trace file it reads stdin (Ctrl+D ends it). Options: `--verbose`, `--info`, `--quiet`, `--regex <regexp>` |
| iOS | The dSYM with the same build UUID | Match: `dwarfdump --uuid <dSYM>`; find: `mdfind "com_apple_xcode_dsym_uuids == <UUID>"` (convert the 32 hex characters in a crash report to 8-4-4-4-12 uppercase; Spotlight must index the folder, no `.noindex` in the path) |
| iOS | Address to symbol | `atos -arch arm64 -o <dSYM>/Contents/Resources/DWARF/<binary> -l <load address> -inlineFrames <address>`; `-dedup` reveals merged functions |
| iOS | Whole report | Xcode Crashes organizer; `python3 CrashSymbolicator.py <report> -d <dSYM>` (inside `CoreSymbolicationDT.framework/Resources` in Xcode); `symbolicatecrash` exists in the Xcode bundle but `xcrun --find` fails and Apple's current page omits it, so prefer the documented tools |

Each binary (app, frameworks, extensions) has its own dSYM; keep the `.xcarchive` and the mapping file for every shipped build (shipping side: `mobile-delivery`). Treat crash logs and symbolicated output as internal data.

### 8. Documenting Findings

Produce four artifacts and keep them separate from recommendations to change code.

**Architecture map**: one page with modules or targets, layers, entry points, DI scopes, navigation, data sources, and the source of truth for each data type. Diagram plus a few sentences each.

**Dependency inventory** (one row per item):

| Name | Version (pinned) | Source (catalog, lockfile, vendored) | Purpose | Used by | Network or data access | Licence | Decision |
|---|---|---|---|---|---|---|---|
| example-sdk | 4.2.1 | libs.versions.toml | analytics | `:app` | sends events | to check | keep / port / drop |

**Risk register**: id, risk, evidence (command or screen), likelihood, impact, owner, mitigation. Typical rows: exported components added by libraries, vendored binaries, missing crash symbols, untested payment or auth paths, unused entitlements, abandoned SDKs.

**Characterization tests before change** (recommendation): pin what the code does today, even if it looks wrong. Record real inputs and outputs of the pure logic (mappers, reducers, validators, parsers), add contract tests for each documented endpoint, snapshot key screens, and only then refactor. A failing characterization test after a change is a behaviour change to review, not noise (`fundamentals` sections 4 and 10 for the debug and test loop).

### 9. Migration and Interoperability Planning

| Situation | Approach | Choose when | Watch for |
|---|---|---|---|
| Large legacy app that must keep shipping | Strangler: route one feature at a time to new code behind a seam | Behaviour is poorly understood but users depend on it | Two stacks in one binary, duplicated navigation and state |
| Small, well understood, low-risk app | Rewrite | Inventory is complete and tests exist or are cheap | Losing undocumented behaviour; schedule risk |
| Module with a stable interface but old internals | Wrap behind an adapter or protocol | You need new callers now, replacement later | Wrapper leaks old types; keep it thin |
| Same business logic duplicated on two platforms | Extract to KMP incrementally, starting with pure domain, network models or validation | Logic is identical and covered by characterization tests | Generated Swift API names, binary size, team skills |
| Third-party SDK to replace | Hide behind your own interface, then swap | SDK touches many screens | Privacy answers and data-safety forms need updating |

Steps: finish the section 8 documents, pick the seam, add characterization tests, migrate one slice, compare behaviour and metrics (size, startup, crashes) against the baseline, then continue. Do not combine a migration with toolchain or dependency upgrades. Architecture choices: `mobile-architecture`; what to share and how iOS consumes it: `kmp-shared-core`; size and startup baselines: `performance`.

### 10. Common Mistakes

- Starting analysis without recorded ownership or scope, or continuing after a stop condition.
- Reaching for a disassembler when source, a lockfile or the merged manifest already answers the question.
- Comparing store and local builds by signature (Play re-signs), or using a `mapping.txt` or dSYM from another build.
- Leaving a proxy CA trusted or the device proxy set after testing; committing `.trace`, `.har`, or archives.
- Trusting a flag or path from memory: read the current docs first.

## Topic Router

- **orienting in a repo / debugging loop / test commands** -> `fundamentals`
- **android**: manifest, Gradle, Room, WorkManager, Compose app structure -> `android-fundamentals`
- **ios**: project layout, entitlements, SwiftUI, background work -> `ios-fundamentals`
- **kmp**: what to share, generated iOS API, source sets -> `kmp-shared-core`
- **migration seams / layering / DI scopes** -> `mobile-architecture`
- **startup, jank, memory, profiling depth** -> `performance`
- **R8 and mapping upload, dSYM export, archives, signing** -> `mobile-delivery`
- **tokens and component APIs found in inherited UI** -> `design-systems`

## References

- apkanalyzer: https://developer.android.com/tools/apkanalyzer
- APK Analyzer in Android Studio: https://developer.android.com/studio/debug/apk-analyzer
- retrace: https://developer.android.com/tools/retrace
- Diagnosing appearance issues (View Hierarchy): https://developer.apple.com/documentation/xcode/diagnosing-issues-in-the-appearance-of-your-running-app
- Analyzing HTTP traffic with Instruments: https://developer.apple.com/documentation/foundation/analyzing-http-traffic-with-instruments
- Locating a missing dSYM: https://developer.apple.com/documentation/xcode/locating-a-missing-debug-symbol-file
- Kotlin/Native Objective-C interop: https://kotlinlang.org/docs/native-objc-interop.html
- EFF reverse engineering FAQ (US-focused, not legal advice): https://www.eff.org/issues/coders/reverse-engineering-faq

## Verification Markers
verified-for: ["android", "ios", "kmp"]
passes-linter: true
compile-test: false
reviewed-by: "Mobile-Skills Project"
note: "v1.0.0. Sources read 2026-12-25 through web fetch summaries (flag text is as returned by the fetch); Apple pages were read from their DocC JSON. Review pass 2026-12-25: the iOS commands in section 4 (xcodebuild -list and -resolvePackageDependencies, swift package show-dependencies, otool, lipo, vtool, dwarfdump, nm with xcrun swift-demangle, plutil, atos, codesign flag form) were run on Xcode 26.5 against a sample binary and package built for the purpose; the Android forms (apkanalyzer, aapt2 dump, retrace, Gradle projects, dependencies and the manifest-merger report path, bundletool 1.18.3 build-apks, get-size and dump manifest) were run against a sample app, an R8 release APK with mapping files and an AAB built for the purpose. Could not run: adb pm, dumpsys, am, logcat and pull (no device or emulator), security cms, the mdfind dSYM lookup, exportArchive thinning, symbolicatecrash and CrashSymbolicator, xcodebuild -project and -workspace forms. NOT verified: other bundletool dump targets, adb am start flags other than -W, adb logcat --pid, dumpsys activity, pm dump, apkanalyzer on AABs, xcodebuild -showBuildSettings -json on a real project, debuggable requirements of Network and Database Inspector, Flutter, React Native and Unity bundle layouts, xcarchive and ipa layout, Kotlin framework output paths, Time Profiler steps, Network Link Conditioner, Charles per-host SSL proxying, the AGP version for Logcat retracing, Play policies beyond Device and Network Abuse, and all legal questions (no statute, case or licence text was read; this is not legal advice)."

## Token Impact
estimated-tokens: 6470
baseline-without-skill: 2000
