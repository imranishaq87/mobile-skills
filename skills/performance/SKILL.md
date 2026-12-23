---
name: performance
description: "Measure-first performance practice for Android, iOS and KMP: startup, rendering and jank, memory, battery and network, with the right tool per platform and regression guards in CI"
license: "Apache-2.0"
metadata:
  author: "Mobile-Skills Project"
  version: "2.0.0"
  provider: "Mobile-Skills"
  agent_version: "1.0"
---

# Mobile Performance

## Core Principle

Measure on real devices, change one thing, measure again.

1. **Define the user-visible problem first** (slow cold start, janky scroll, hang on tap, battery drain, crash from memory), then pick the tool.
2. **Profile Release-like builds on real, mid-range or low-end devices.** Debug builds, emulators and flagship phones mislead (Android: debuggable, no R8 or Baseline Profile; iOS: Debug configuration, simulator CPU).
3. **Use percentiles, not single runs.** Repeat runs; compare p50 and p95 or use the benchmark tool's statistics.
4. **Fix the biggest measured cost**, not what looks slow in code. Keep the optimisation only if the measurement improved.
5. **Guard it:** add a benchmark or metric alert so the regression cannot return silently.

Platform setup, architecture and Compose/SwiftUI specifics live in `android-fundamentals`, `ios-fundamentals`, `ui-ux`. This skill says how to find and fix performance problems.

## Procedure

### 1. Pick the Metric and Budget
| Area | Metric | Notes |
|---|---|---|
| Startup | time to initial display and to fully drawn (cold, warm, hot) | Android: `reportFullyDrawn()` and Macrobenchmark `StartupTimingMetric`; iOS: App Launch template, MetricKit launch time |
| Rendering | frame time percentiles, janky and frozen frames | 16.7 ms budget at 60 Hz, 8.3 ms at 120 Hz |
| Responsiveness | main-thread block length | Android ANR (input not handled within about 5 s); iOS hangs (main thread unresponsive more than about 250 ms) |
| Memory | steady-state footprint, growth over a session, peak | OOM kills and jetsam kills; leaks show as growth after repeating a flow |
| Battery | wakeups, CPU time, radio use, location | background cost matters most |
| Network | requests per screen, payload size, cache hit rate | also user data cost |
| Size | download and install size | affects install conversion |
- Set budgets relative to your own baseline and the platform's published quality thresholds (Play Console Android vitals, Xcode Organizer and MetricKit), not universal numbers: devices and apps differ. Record device, OS, build type and app version with every measurement and say how many runs.

### 2. Android
**Tools:** Android Studio Profiler (CPU, memory heap dumps, network), Perfetto / System Trace (frame and thread timelines), Layout Inspector (Compose recomposition counts), **Macrobenchmark** (startup, scroll, animation on a real device or managed device), **Baseline Profiles** (generate with the Macrobenchmark module; ship in release), **JankStats** (frame metrics in the field), **StrictMode** (debug builds: disk or network on main thread), LeakCanary (debug builds only), Android vitals in Play Console.

- **Startup:** do the minimum in `Application.onCreate` and the first Activity; defer SDK initialisation (App Startup library, lazy init, background thread where safe); use the SplashScreen API rather than a custom splash Activity; ship a Baseline Profile; keep R8 full shrinking on for release.
- **Main thread:** no disk, database, network or heavy JSON/bitmap work on it (StrictMode finds these). Use coroutines with `Dispatchers.Default` for CPU work; Room, Retrofit and DataStore suspend functions are already main-safe.
- **Compose rendering:**
  - Find the cause with recomposition counts (Layout Inspector) and the Compose compiler reports before changing code.
  - Pass stable, immutable parameters; with Kotlin 2.0.20 and later "strong skipping" is on by default, which skips more recompositions, but changing object instances still recompose, so avoid recreating large objects each pass.
  - Read state as late as possible (pass lambdas, `Modifier.graphicsLayer { }`, `drawBehind`) so scrolling or animation does not recompose the whole tree; use `derivedStateOf` for values derived from fast-changing state.
  - Lazy lists: `key =` and `contentType =`, no nested scrolling of the same direction, no heavy work in item composables. Do not do sorting or filtering inside composition; do it in the ViewModel and `remember` only cheap results.
  - Details of Compose structure: `ui-ux` section 2.
- **Views (legacy UI):** flatten hierarchies, avoid `requestLayout` in loops, use `RecyclerView` with `DiffUtil` and stable ids, avoid overdraw.
- **Memory:** size images to the displayed size (Coil/Glide do this when given the target size), avoid holding `Context`/Activity in long-lived objects, unregister listeners and receivers, cancel coroutines with the owning scope. Take a heap dump before and after repeating a flow to find growth.
- **Battery and background:** batch work with WorkManager constraints, avoid wakelocks and exact alarms unless necessary, stop location and sensor updates when not visible. Check with the Power Profiler in Android Studio (system-trace power rails, limited to supported devices such as recent Pixels, noisy) and Android vitals; Android Studio's Power Profiler needs a supported device (Pixel 6 or newer). For battery or heat complaints, define one pass/fail comparison first (Wi-Fi versus cellular, plugged versus unplugged, same workload), change one variable at a time, and name a cause only when two independent signals agree; a hot device or a single snapshot is not a cause.
- **Build output:** R8 with resource shrinking, App Bundle, remove unused resources and libraries; check with the APK Analyzer.

```kotlin
// Macrobenchmark (separate benchmark module; run on a real device, release-like build type)
@get:Rule val rule = MacrobenchmarkRule()
@Test fun startupCold() = rule.measureRepeated(
    packageName = "com.example.app", metrics = listOf(StartupTimingMetric()),
    iterations = 10, startupMode = StartupMode.COLD
) { pressHome(); startActivityAndWait() }
```

### 3. iOS
**Tools:** Instruments (Time Profiler, Allocations, Leaks, **Hangs**, **SwiftUI**, App Launch, Energy Log, Network, File Activity), Xcode Organizer (field metrics: launch, hangs, memory, battery), **MetricKit** (on-device metrics and diagnostics sent to your server), Xcode Memory Graph Debugger, `os_signpost` / `OSSignposter` intervals, XCTest metrics.

- **Always profile a Release build on a device** (Product > Profile builds Release by default). The simulator uses your Mac's CPU and memory.
- **Launch:** keep work before the first frame small; fewer dynamic frameworks (prefer static linking or fewer modules); defer SDK setup after first render; do not block `App.init` or `application(_:didFinishLaunching…)` with network or disk. Use the App Launch template and MetricKit launch histograms.
- **Hangs:** never block the main actor; move parsing, image decoding and database work off it (`Task.detached`, background actors, a `ModelActor` for SwiftData); Instruments Hangs shows main-thread blocks.
- **SwiftUI:** keep `body` cheap and pure; split big views so fewer parts re-evaluate; observe models narrowly (`@Observable` tracks the properties each view reads; with `ObservableObject` every `@Published` change refreshes all observers); stable `Identifiable` ids in `ForEach`/`List`; `LazyVStack`/`List` for long content; avoid `AnyView` in hot paths; downsample images (`ImageRenderer`/`CGImageSource` thumbnails, or a cache library) rather than scaling huge bitmaps; use the SwiftUI Instruments template to see body evaluation and updates. `let _ = Self._printChanges()` inside `body` is a debug-only aid.
- **Memory:** break retain cycles (`[weak self]` or `[unowned self]` in escaping closures that outlive the owner; capture lists in `Task` closures that store `self`), use the Memory Graph to find leaks, release large caches on memory warnings (`NSCache` evicts automatically).
- **Battery:** background tasks through `BGTaskScheduler`, coalesce network with background `URLSession`, lower location accuracy, stop updates when not needed; verify with the Energy Log and Organizer.
```swift
import os
let signposter = OSSignposter(subsystem: "com.example.app", category: "perf")
func loadFeed() async {
    let state = signposter.beginInterval("loadFeed")
    defer { signposter.endInterval("loadFeed", state) }
    await Task.yield()   // replace with the work to measure; it appears as an interval in Instruments
}
```
- Automated: XCTest `measure(metrics: [XCTClockMetric(), XCTMemoryMetric(), XCTApplicationLaunchMetric()])` in a UI test target, with a baseline; results are stored per device.

### 4. Kotlin Multiplatform
- Profile each platform with its native tools; shared Kotlin runs inside the Android app (JVM, Android Studio Profiler) and inside the iOS app (Kotlin/Native, Instruments Time Profiler shows Kotlin frames with mangled names).
- Costs specific to KMP: crossing the Kotlin/Swift boundary with large collections (each element converts to an Objective-C object; return compact types or batches), frequent small calls through `Flow` wrappers, and large framework size. Keep serialization and database work off the main thread on both sides.
- For timing in common code use `kotlin.time` (`TimeSource.Monotonic.markNow()`, `measureTime { }`), not `System.nanoTime()` (JVM-only). Gradle build time: use a build scan, the configuration cache and the build cache (`kmp-shared-core`).

### 5. Network, Images and Data
- Fewer, smaller requests: pagination, field selection, compression (gzip/brotli), HTTP caching (ETag, `Cache-Control`) through OkHttp or `URLCache`; coalesce chatty calls; prefetch only on unmetered networks or when likely.
- Images: request the display size, use a caching loader (Coil, Glide, `AsyncImage` with a cache, Nuke or Kingfisher), modern formats (WebP, AVIF/HEIC where supported).
- Storage: index queried columns, avoid loading entire tables, batch writes in transactions, keep large blobs as files.
- Offline-first (local source of truth) removes many loading stalls (`android-fundamentals`, `ios-fundamentals`).

### 6. Diagnosis Table
| Symptom | First tool | Typical causes |
|---|---|---|
| Slow cold start | Macrobenchmark / App Launch template | heavy initialisers, no Baseline Profile, many dynamic libraries, synchronous IO |
| Scroll jank | System Trace + Layout Inspector / SwiftUI instrument | work in item composition or `body`, large images, unstable keys, overdraw |
| Freeze on tap | Android main-thread sample or Hangs instrument | disk, network or DB on main thread, lock contention, large JSON parse |
| Memory growth | heap dump / Memory Graph, repeat a flow | leaked Activity or closure, unbounded cache, full-size bitmaps |
| Battery drain | Android vitals, Energy Log, Organizer | polling, wakelocks, location, frequent syncs |
| Large app | APK Analyzer / App Thinning report | unused libraries, uncompressed assets, multiple ABIs |

### 7. Guarding Regressions
- Run Macrobenchmark startup and scroll tests, and XCTest launch and memory metrics, on a fixed device or managed device pool in CI, nightly or per release candidate; compare against a stored baseline with a tolerance (for example fail on a sustained regression of 10% or more) instead of hard-coded absolute numbers from one machine.
- Watch field metrics after each release (Android vitals, Organizer, MetricKit, crash-free and hang rates) and use staged rollouts (see `fundamentals`).
- Review checklist for pull requests: new work on the main thread, new dependency size, new startup initialiser, new list item complexity, unbounded cache.

## Topic Router

- **android**: Compose, Gradle, WorkManager, Room -> `android-fundamentals`
- **ios**: SwiftUI, Xcode, background tasks -> `ios-fundamentals`
- **ui**: Compose and SwiftUI structure and accessibility -> `ui-ux`
- **kmp**: shared code and iOS framework cost -> `kmp-shared-core`
- **kotlin / swift**: language-level costs and concurrency -> `kotlin-basics` / `swift-basics`
- **fundamentals**: CI/CD, release monitoring, observability -> `fundamentals`

## References

- Android performance: https://developer.android.com/topic/performance
- Macrobenchmark and Baseline Profiles: https://developer.android.com/topic/performance/benchmarking/macrobenchmark-overview, https://developer.android.com/topic/performance/baselineprofiles/overview
- Compose performance: https://developer.android.com/develop/ui/compose/performance
- Android vitals: https://developer.android.com/topic/performance/vitals
- Instruments: https://developer.apple.com/documentation/xcode/improving-your-app-s-performance
- MetricKit: https://developer.apple.com/documentation/metrickit
- Understanding hangs: https://developer.apple.com/documentation/xcode/understanding-hangs-in-your-app
- SwiftUI performance: https://developer.apple.com/documentation/xcode/understanding-and-improving-swiftui-performance

## Verification Markers
verified-for: ["android", "ios", "kmp"]
passes-linter: true
compile-test: partial
reviewed-by: "Mobile-Skills Project"
note: "v2.0.0 replaced v1.0.0, which used fixed numeric targets, a non-compiling KMP profiler and non-existent tools. The Swift signpost snippet was type-checked; the Kotlin snippet was not (Macrobenchmark artifacts unavailable). Tool and version statements (strong skipping default, Energy Profiler replacement, Instruments template names) are from established guidance and were not re-fetched."

## Token Impact
estimated-tokens: 3404
baseline-without-skill: 2100
