---
name: performance
description: "Measure-first performance practice for Android, iOS and KMP: startup, rendering and jank, memory, battery and network, with the right tool per platform and regression guards in CI"
license: "Apache-2.0"
metadata:
  author: "Mobile-Skills Project"
  version: "2.1.0"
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

## Agent Workflow

Follow the steps in order. Do not start at step 5.

1. **Establish the problem.** Write down the symptom, the user flow, device class, OS, build type and app version. If you cannot reproduce it or run a profiler in this environment, say so: give a labelled hypothesis plus the exact measurement the user should take, and do not present an edit as a confirmed fix.
2. **Measure before changing code.** Record a baseline: 5 to 10 runs for startup and benchmarks, median plus p90/p95 (or the tool's min/median/max). Keep the trace file or numbers.
3. **Find the bottleneck.** On the trace, ask what the critical path is: main thread busy (CPU), main thread waiting (IO, lock, network), or GPU/render. Name one cause with the evidence that shows it.
4. **Pick the profiler** for that cause (section 8). A CPU question needs a CPU profile; a memory question needs a heap or allocation capture.
5. **Make the smallest justified change.** One change per measurement, behaviour unchanged, no drive-by refactors.
6. **Measure again** with the same device, build type and method. Keep the change only if the gain is larger than the run-to-run spread.
7. **Check correctness and side effects:** tests still pass; the cost did not move elsewhere (lazy init becomes first-tap latency, a cache becomes memory growth, background work changes ordering); other device classes.
8. **Report** before and after numbers with method, what is still slow, and what was not measured.

**Claims rule.** Never write "faster", "X% improvement" or "fixes the jank" without before and after numbers you measured yourself. Never invent numbers, traces or profiler output. Without measurements write "expected to reduce X; not measured" and give the command that would verify it.

**Changes that look like optimisations but are unsafe or ineffective:**
| Change | Why it fails |
|---|---|
| Optimising from reading code alone | the hot spot is usually elsewhere; no evidence the change matters |
| Moving work to a background thread without ownership | UI objects touched off the main thread, races on shared state, results arriving out of order, work that outlives the screen |
| `@Stable` / `@Immutable` added to silence the Compose report | a false promise: Compose skips recomposition and the UI goes stale |
| Cache without a size limit and an invalidation rule | trades latency for memory growth and stale data |
| Deferring initialisation | moves the cost to the first use; measure that interaction too, and check nothing needs the value earlier |
| Disabling R8, lint or safety checks, or concluding from a Debug build | the number does not apply to the shipped app |
| Catching `CancellationException`, removing `await`, or ignoring `Task.isCancelled` to "stop errors" | work continues after the owner is gone |
| Removing validation, migrations or analytics to save time | behaviour change; needs the owner's decision |
| Micro-tuning (hoisting a lambda) while a long synchronous read is still on the critical path | the saving is below the noise |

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

**Startup kinds.** Android: *cold* (process is created), *warm* (process alive or partly cached, Activity recreated), *hot* (Activity brought back to the foreground). Cold is the worst case and what `StartupMode.COLD` measures. Android reports time to initial display (TTID, first frame; shown as "Displayed" in Logcat) automatically; time to full display (TTFD) exists only if the app calls `reportFullyDrawn()` (Compose: `ReportDrawnWhen`), so call it when the content the user waits for is shown. iOS: a cold launch follows a state where the app and its frameworks are not in memory; a warm one reuses what the system cached. On recent iOS versions the system may prewarm an app before the user taps, so timestamps taken in `main` or `App.init` can understate the user's wait; prefer the App Launch template, Organizer and MetricKit launch numbers (verify prewarming behaviour for your target iOS version in Apple's launch-time documentation).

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
- **Battery and background:** batch work with WorkManager constraints, avoid wakelocks and exact alarms unless necessary, stop location and sensor updates when not visible. Check with the Power Profiler in Android Studio (power rails; needs a supported device such as a recent Pixel, and is noisy) and Android vitals. For battery or heat complaints, define one pass/fail comparison first (Wi-Fi versus cellular, plugged versus unplugged, same workload), change one variable at a time, and name a cause only when two independent signals agree; a hot device or a single snapshot is not a cause.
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
- Profile each platform with its native tools; shared Kotlin runs inside the Android app (JVM, Android Studio Profiler) and inside the iOS app (Kotlin/Native, Instruments Time Profiler shows Kotlin frames with mangled names). Profile a Release build of the iOS app and framework.
- **Shared code is not automatically faster.** Sharing removes duplicated logic, not CPU cost. The same algorithm can run slower in Kotlin/Native than in native Swift or the platform library, or the reverse; decide per hot path with a measurement on both platforms and do not move code into `commonMain` or out of it on assumption.
- **Boundary costs** (Kotlin/Swift): collections convert element by element to Objective-C objects (return compact types or batches); strings and `ByteArray` to `NSData` are copied; many small calls and `Flow` wrappers add overhead. Keep serialization and database work off the main thread on both sides.
- **Use a platform implementation** (interface or `expect/actual`) where the OS already has a tuned path or the data is large: image decoding and resizing, video and audio, compression, large file IO, anything the UI draws. Keep the shared interface coarse, for example "give me a thumbnail of this file", not per-pixel or per-element calls.
- **Two memory systems on iOS.** Kotlin/Native uses its own tracing garbage collector and Swift uses ARC. A reference cycle that mixes Kotlin and Swift/Objective-C objects cannot be reclaimed by either side (Kotlin documents this); break it with `weak` or `unowned` on the Swift side and confirm with the Memory Graph. Do not assume Kotlin objects are freed when the screen goes away.
- **Startup:** do not build the whole shared object graph (DI container, database driver, HTTP client) before the first frame; create it lazily or after first render, and measure launch with and without it.
- For timing in common code use `kotlin.time` (`TimeSource.Monotonic.markNow()`, `measureTime { }`), not `System.nanoTime()` (JVM-only). Gradle build time: use a build scan, the configuration cache and the build cache (`kmp-shared-core`).

### 5. Network, Images and Data
- Fewer, smaller requests: pagination, field selection, compression (gzip/brotli), HTTP caching (ETag, `Cache-Control`) through OkHttp or `URLCache`; coalesce chatty calls; prefetch only on unmetered networks or when likely.
- Images: request the display size, use a caching loader (Coil, Glide, `AsyncImage` with a cache, Nuke or Kingfisher), modern formats (WebP, AVIF/HEIC where supported).
- Storage: index queried columns, avoid loading entire tables, batch writes in transactions, keep large blobs as files.
- Serialization: reflection-based JSON is slower and needs R8 rules; prefer generated serializers (kotlinx.serialization, Moshi codegen). Decode large payloads off the main thread, paginate instead of decoding one huge response, and do not re-decode the same payload on every state change.
- Queries: look for N+1 patterns (a query per list row) and check slow queries with SQLite `EXPLAIN QUERY PLAN` (Room, SQLDelight, SwiftData's store) before adding an index.
- Repeated work: build expensive objects once (`DateFormatter`, `NumberFormat`, `Regex`, JSON encoders and decoders, HTTP clients) and reuse them; compute derived values once (ViewModel, `remember(keys)`, a cached property) instead of on every recomposition or `body` evaluation.
- Offline-first (local source of truth) removes many loading stalls (`android-fundamentals`, `ios-fundamentals`).

### 6. Memory and Resource Triage
Classify the problem first, because the fixes differ:
- **Leak:** usage keeps growing and does not fall after a garbage collection when you leave and re-enter a flow.
- **Spike:** one large allocation (a decoded image, a whole file read into memory, a huge response).
- **Unbounded cache or collection:** growth that tracks usage and never plateaus.
- **High but stable:** footprint is large yet flat; reduce it only if it hits the limits of your lowest-end device.

Procedure: record a baseline, repeat one flow 5 to 10 times (open the screen, leave it), force a garbage collection, then compare. Android: Android Studio Memory Profiler heap dump, filter "Activity/Fragment leaks", then follow the reference chain to the root; LeakCanary in debug builds. iOS: Instruments Allocations with Mark Generation between repeats (growth in each generation points at what is retained), Memory Graph Debugger for the retaining path.

Typical retainers: a static or singleton holding an Activity, Context or view; a listener or receiver that was never removed; a coroutine scope or `Task` that outlives its screen; a delegate held strongly; a closure that captures `self` and is stored; a block-based observer or timer never invalidated.

Large allocations and copies: a decoded bitmap costs about width x height x 4 bytes whatever the file size (a 4000 x 3000 photo is about 48 MB), so downsample to the displayed size. Stream large files instead of reading all bytes. Long `map`/`filter` chains on big lists allocate intermediate lists; check an allocation profile before switching to sequences. Swift arrays copy their buffer when mutated while another reference exists; a `Data` slice keeps its whole parent alive. Bound every cache by size and release it on low-memory callbacks (`onTrimMemory`, memory warnings).

### 7. Concurrency and Background Work
Language rules are in `kotlin-basics` and `swift-basics`; this section is about finding and fixing cost.
- **Find it:** Perfetto thread states (running versus sleeping, blocked on a lock) and StrictMode on Android; Time Profiler, the Hangs instrument and the Swift Concurrency instrument on iOS. Decide whether the main thread is computing or waiting before changing anything.
- **Kotlin patterns that waste work:** collecting a `Flow` in the UI without lifecycle awareness (keeps working in the background; use `collectAsStateWithLifecycle` or `repeatOnLifecycle`); search-as-you-type without `debounce` and `collectLatest` or `mapLatest`, so stale requests keep running; unbounded `async` fan-out against one server; heavy mapping inside `combine` or `map` without `flowOn(Dispatchers.Default)`; `runBlocking` on the main thread; long loops without `ensureActive()` that cannot be cancelled.
- **Swift patterns that waste work:** a `@MainActor` view model parsing or decoding on the main actor (move that function off it, with `@concurrent` on Swift 6.2 and later or a non-isolated actor); crossing an actor boundary once per item in a tight loop (batch the call); `Task { }` started from a view and never cancelled (use `.task`, which cancels with the view); relying on cancellation alone, when the work may already have finished and a stale result can overwrite a newer one.
- **When moving work off the main thread,** state what owns it, how it is cancelled when the screen goes away, how results come back in order, and how shared state stays safe. If you cannot answer, do not move it.
- Background work that must survive the screen uses WorkManager or `BGTaskScheduler`, not a long-lived coroutine or `Task`.

### 8. Diagnosis Table
| Symptom | First tool | Typical causes |
|---|---|---|
| Slow cold start | Macrobenchmark / App Launch template | heavy initialisers, no Baseline Profile, many dynamic libraries, synchronous IO |
| Scroll jank | System Trace + Layout Inspector / SwiftUI instrument | work in item composition or `body`, large images, unstable keys, overdraw |
| Freeze on tap | Android main-thread sample or Hangs instrument | disk, network or DB on main thread, lock contention, large JSON parse |
| Memory growth | heap dump / Memory Graph, repeat a flow | leaked Activity or closure, unbounded cache, full-size bitmaps |
| Battery drain | Android vitals, Energy Log, Organizer | polling, wakelocks, location, frequent syncs |
| Slow screen load | timestamps at request, response, decode, state, first frame (example 4) | network wait, payload size, decode on a worker, or main-thread work after data arrives |
| Memory spike on image screens | Allocations / heap dump | full-size decoded bitmaps, no downsampling, unbounded image cache |
| Large app | APK Analyzer / App Thinning report | unused libraries, uncompressed assets, multiple ABIs |

### 9. Guarding Regressions
- Run Macrobenchmark startup and scroll tests, and XCTest launch and memory metrics, on a fixed device or managed device pool in CI, nightly or per release candidate; compare against a stored baseline with a tolerance (for example fail on a sustained regression of 10% or more) instead of hard-coded absolute numbers from one machine.
- Watch field metrics after each release (Android vitals, Organizer, MetricKit, crash-free and hang rates) and use staged rollouts (see `fundamentals`).
- Review checklist for pull requests: new work on the main thread, new dependency size, new startup initialiser, new list item complexity, unbounded cache.


### 10. Worked Examples
Commands and menu names are real; record your own numbers, none are given here.

**1. Slow cold start**
1. Baseline, release-like build on a mid-range device: `adb shell am start -S -W -n com.example.app/.MainActivity` (force-stops, then starts; read `TotalTime`, about time to initial display), repeated 10 times, or the Macrobenchmark startup test above. Record the median and the spread.
2. Check whether code compilation is the cost: run the benchmark with `CompilationMode.None()` and again with a Baseline Profile installed (`CompilationMode.Partial()`). A large gap means ship or fix the profile before touching code.
3. Capture a system trace (Android Studio System Trace or Perfetto) of one cold start. On the main thread, read the slices from `bindApplication` to the first `Choreographer#doFrame`; wrap suspect initialisers with `androidx.tracing` `trace("name") { }` so they appear by name.
4. Take the longest main-thread slice (for example one SDK initialised synchronously in `Application.onCreate`). Defer it behind first frame or move it to a background thread if it is thread-safe and nothing reads it earlier.
5. Re-measure with the same command. Then exercise the first use of the deferred feature and confirm it did not just move the delay there.
iOS: record the App Launch template on a Release build on a device; separate time before `main` (dynamic libraries, static initialisers) from time after it (your `didFinishLaunching` and first view); use `OSSignposter` intervals around suspect setup and compare in Instruments.

**2. Unnecessary recomposition or SwiftUI re-render**
1. Symptom: jank while typing or scrolling. Baseline: Macrobenchmark `FrameTimingMetric` (`frameDurationCpuMs`, `frameOverrunMs` percentiles) or the Animation Hitches instrument on iOS.
2. Android: Layout Inspector with recomposition counts; note composables whose count rises on every keystroke though their inputs did not change. Generate Compose compiler reports on a release build (`composeCompiler { reportsDestination = layout.buildDirectory.dir("compose_compiler") }`) and read `*-classes.txt` and `*-composables.txt` for unstable parameters and composables that are restartable but not skippable.
3. Typical fixes, one at a time: read the fast-changing state lower in the tree (pass a lambda), give lists stable keys, make the parameter genuinely immutable (immutable collections or a stable wrapper). Do not add `@Stable` to hide a report line.
4. SwiftUI: `let _ = Self._printChanges()` in `body` shows which property triggered the update; the SwiftUI instrument shows how often bodies run. Narrow observation (`@Observable` reads only what the view uses) or split the view.
5. Verify the counts fell and the frame metrics improved on the same device.

**3. Memory growth**
1. Confirm it: open the suspect screen and leave it 5 to 10 times; watch the memory graph.
2. Android: force a garbage collection, capture a heap dump, filter "Activity/Fragment leaks", open an instance that should be gone and read the reference chain up to the root (often a static, a singleton, a listener or a coroutine scope). iOS: run Allocations, press Mark Generation after each cycle, open a generation that keeps growing; or use Memory Graph and the retaining path.
3. Fix the root of the chain (unregister the listener, cancel the scope, weak delegate, stop capturing `self`), not the symptom (calling `System.gc()` or clearing a cache).
4. Repeat the same cycles: the footprint should flatten. If it only grows slower, there is a second retainer.

**4. Network bottleneck or UI bottleneck**
1. Add timestamps (`Trace.beginSection` or `androidx.tracing`, `OSSignposter`) at request start, response received, decode finished, state published, first frame that shows the data.
2. Read the gaps. Request to response long, main thread idle: network or server (check request count and payload size; OkHttp `EventListener`, Android Studio Network Inspector, the Network instrument and `URLSessionTaskMetrics` for DNS, connect, TLS, first byte, download). Response to decode long, a worker thread busy: serialization (payload too large, reflection). State published to first frame long, main thread busy: UI work (composition, `body`, layout, image decoding).
3. A quick split: repeat with a cached or local response. If the delay stays, it is not the network. If it scales with throttled bandwidth, it is.
4. Fix only the long gap, then re-measure the whole path.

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
- Compose performance and stability reports: https://developer.android.com/develop/ui/compose/performance, https://developer.android.com/develop/ui/compose/performance/stability/diagnose
- App startup (cold, warm, hot; TTID and TTFD): https://developer.android.com/topic/performance/vitals/launch-time
- Android Studio Memory Profiler: https://developer.android.com/studio/profile/memory-profiler
- Macrobenchmark metrics: https://developer.android.com/topic/performance/benchmarking/macrobenchmark-metrics
- Android vitals: https://developer.android.com/topic/performance/vitals
- Instruments: https://developer.apple.com/documentation/xcode/improving-your-app-s-performance
- MetricKit: https://developer.apple.com/documentation/metrickit
- Understanding hangs: https://developer.apple.com/documentation/xcode/understanding-hangs-in-your-app
- Reducing launch time: https://developer.apple.com/documentation/xcode/reducing-your-app-s-launch-time
- URLSessionTaskMetrics: https://developer.apple.com/documentation/foundation/urlsessiontaskmetrics
- Kotlin/Native memory manager and ARC integration: https://kotlinlang.org/docs/native-memory-manager.html, https://kotlinlang.org/docs/native-arc-integration.html
- SwiftUI performance: https://developer.apple.com/documentation/xcode/understanding-and-improving-swiftui-performance

## Verification Markers
verified-for: ["android", "ios", "kmp"]
passes-linter: true
compile-test: partial
reviewed-by: "Mobile-Skills Project"
note: "v2.0.0 replaced v1.0.0, which used fixed numeric targets, a non-compiling KMP profiler and non-existent tools. The Swift signpost snippet was type-checked; the Kotlin snippet was not (Macrobenchmark artifacts unavailable). Tool and version statements (strong skipping default, Energy Profiler replacement, Instruments template names) are from established guidance and were not re-fetched."
note-2-1: "v2.1.0 added the agent workflow with a claims rule, unsafe-change table, startup definitions, memory triage, concurrency, KMP and four worked examples. Checked against the official Android pages (launch time, Memory Profiler, Compose stability diagnosis, Macrobenchmark metrics) and the Kotlin/Native memory-manager pages. Not verified here because the pages did not load: Apple launch-time prewarming wording and URLSessionTaskMetrics fields, and CompilationMode.Partial. No snippet was compiled; the examples contain no benchmark numbers."

## Token Impact
estimated-tokens: 7330
baseline-without-skill: 2100
