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

Measure on real devices, change one thing, measure again. The Agent Workflow below is the procedure; these rules always apply:

1. **Define the user-visible problem first** (slow cold start, janky scroll, hang on tap, battery drain, crash from memory), then pick the tool.
2. **Profile Release-like builds on real, mid-range or low-end devices.** Debug builds, emulators and flagship phones mislead (Android: debuggable, no R8 or Baseline Profile; iOS: Debug configuration, simulator CPU).
3. **Use percentiles, not single runs,** and fix the biggest measured cost, not what looks slow in code.
4. **Guard it:** add a benchmark or metric alert so the regression cannot return silently.

Platform setup, architecture and Compose/SwiftUI specifics live in `android-fundamentals`, `ios-fundamentals`, `ui-ux`. This skill says how to find and fix performance problems.

## Agent Workflow

Follow the steps in order. Do not start at step 5.

1. **Establish the problem.** Write down the symptom, the user flow, device class, OS, build type and app version. If you cannot reproduce it or run a profiler here, say so: give a labelled hypothesis and the exact measurement the user should take, not an edit presented as a confirmed fix.
2. **Measure before changing code.** Record a baseline: 5 to 10 runs for startup and benchmarks, median plus p90/p95 (or the tool's min/median/max). Keep the trace file or numbers.
3. **Find the bottleneck.** Is the critical path main-thread CPU, main-thread waiting (IO, lock, network) or GPU/render? Name one cause and the evidence for it.
4. **Pick the profiler** for that cause (section 8).
5. **Make the smallest justified change.** One change per measurement, behaviour unchanged, no drive-by refactors.
6. **Measure again** with the same device, build type and method. Keep the change only if the gain is larger than the run-to-run spread.
7. **Check correctness and side effects:** tests still pass; the cost did not move elsewhere (lazy init becomes first-tap latency, a cache becomes memory growth, background work changes ordering); other device classes.
8. **Report** before and after numbers with method, what is still slow, and what was not measured.

**Claims rule.** Never write "faster", "X% improvement" or "fixes the jank" without before and after numbers you measured yourself. Never invent numbers, traces or profiler output. Without measurements write "expected to reduce X; not measured" and give the command that would verify it.

**Changes that look like optimisations but are unsafe or ineffective:**
| Change | Why it fails |
|---|---|
| Optimising from reading code alone | the hot spot is usually elsewhere |
| Moving work off the main thread without an owner | UI touched off-main, races, out-of-order results, work that outlives the screen |
| `@Stable` / `@Immutable` added to silence the Compose report | a false promise: Compose skips recomposition and the UI goes stale |
| A cache with no size limit or invalidation rule | latency traded for memory growth and stale data |
| Deferring initialisation | the cost moves to first use; measure that too and check nothing needs it earlier |
| Disabling R8, lint or checks, or concluding from a Debug build | the number does not apply to the shipped app |
| Catching `CancellationException`, dropping `await` or ignoring `Task.isCancelled` | work continues after its owner is gone |
| Removing validation, migrations or analytics | behaviour change; the owner decides |
| Micro-tuning while a long synchronous read is on the critical path | the saving is below the noise |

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

**Startup kinds.** Android: *cold* (process created), *warm* (process alive or partly cached, Activity recreated), *hot* (Activity brought to the foreground). Cold is the worst case and what `StartupMode.COLD` measures. Time to initial display (TTID, "Displayed" in Logcat) is automatic; time to full display (TTFD) exists only if the app calls `reportFullyDrawn()` (Compose: `ReportDrawnWhen`) when the content the user waits for is shown. iOS: Apple separates a *launch* (a process must start) from a *resume* (the process is alive, even if suspended). A cold launch is one where the app was evicted from memory (after a memory-heavy app ran, or right after boot); Apple treats warm and cold as a spectrum, so test under varied conditions. Organizer and MetricKit measure from the tap to the first frame drawn: work after the first frame is not counted, though users still feel it, so wrap that work in `os_signpost` intervals (Apple suggests the `pointsOfInterest` category) to see it in Instruments.

### 2. Android
**Tools:** Android Studio Profiler (CPU, memory heap dumps, network), Perfetto / System Trace (frame and thread timelines), Layout Inspector (Compose recomposition counts), **Macrobenchmark** (startup, scroll, animation on a real device or managed device), **Baseline Profiles** (generate with the Macrobenchmark module; ship in release), **JankStats** (frame metrics in the field), **StrictMode** (debug builds: disk or network on main thread), LeakCanary (debug builds only), Android vitals in Play Console.

- **Startup:** do the minimum in `Application.onCreate` and the first Activity; defer SDK initialisation (App Startup library, lazy init, background thread where safe); use the SplashScreen API rather than a custom splash Activity; ship a Baseline Profile; keep R8 full shrinking on for release.
- **Main thread:** no disk, database, network or heavy JSON/bitmap work on it (StrictMode finds these); Room, Retrofit and DataStore suspend functions are already main-safe. See section 7.
- **Compose rendering:**
  - Diagnose with recomposition counts and the compiler reports first (example 2).
  - Pass stable, immutable parameters; with Kotlin 2.0.20 and later "strong skipping" is on by default, but changing instances still recompose, so do not recreate large objects each pass.
  - Read state as late as possible (lambdas, `Modifier.graphicsLayer { }`, `drawBehind`); `derivedStateOf` for values derived from fast-changing state.
  - Lazy lists: `key =` and `contentType =`, no same-direction nested scrolling, no heavy item work; sort and filter in the ViewModel, not in composition. Structure: `ui-ux` section 2.
- **Views (legacy UI):** flatten hierarchies, avoid `requestLayout` in loops, use `RecyclerView` with `DiffUtil` and stable ids, avoid overdraw.
- **Memory:** see section 6. Size images to the displayed size (Coil and Glide do this when given the target size).
- **Battery and background:** batch work with WorkManager constraints, avoid wakelocks and exact alarms, stop location and sensor updates when not visible. Check with the Power Profiler in Android Studio (needs a supported device such as a recent Pixel; noisy) and Android vitals. For battery or heat complaints define one pass/fail comparison first (Wi-Fi versus cellular, plugged versus unplugged, same workload), change one variable at a time, and name a cause only when two independent signals agree; a hot device or one snapshot is not a cause.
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
- **Launch:** keep work before the first frame small; fewer dynamic frameworks (static linking or fewer modules); defer SDK setup past first render; no network or disk in `App.init` or `application(_:didFinishLaunching…)`.
- **Hangs:** never block the main actor; move parsing, image decoding and database work off it (section 7; a `ModelActor` for SwiftData); Instruments Hangs shows the blocks.
- **SwiftUI:** keep `body` cheap and pure; split big views so fewer parts re-evaluate; observe models narrowly (`@Observable` tracks the properties each view reads; with `ObservableObject` every `@Published` change refreshes all observers); stable `Identifiable` ids in `ForEach`/`List`; `LazyVStack`/`List` for long content; avoid `AnyView` in hot paths; downsample images (`ImageRenderer`/`CGImageSource` thumbnails, or a cache library) rather than scaling huge bitmaps; diagnose with example 2.
- **Memory:** see section 6. Break retain cycles (`[weak self]` or `[unowned self]` in escaping closures that outlive the owner); `NSCache` evicts automatically.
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
- **Shared code is not automatically faster.** Sharing removes duplicated logic, not CPU cost; the same algorithm can be slower or faster in Kotlin/Native than in Swift or a platform library. Decide per hot path by measuring on both platforms.
- **Boundary costs** (Kotlin/Swift): collections convert element by element to Objective-C objects (return compact types or batches); strings and `ByteArray` to `NSData` are copied; many small calls and `Flow` wrappers add overhead.
- **Use a platform implementation** (interface or `expect/actual`) where the OS has a tuned path or the data is large: image decoding and resizing, audio and video, compression, large file IO. Keep the shared interface coarse ("give me a thumbnail of this file"), not per-pixel or per-element.
- **Two memory systems on iOS.** Kotlin/Native has its own tracing garbage collector; Swift uses ARC. A cycle mixing Kotlin and Swift/Objective-C objects cannot be reclaimed by either side (Kotlin documents this); break it with `weak` or `unowned` on the Swift side and confirm with the Memory Graph.
- **Startup:** do not build the whole shared object graph (DI, database driver, HTTP client) before first frame; create it lazily and measure launch with and without it.
- Time common code with `kotlin.time` (`measureTime { }`), not JVM-only `System.nanoTime()`. Gradle build time: build scan, configuration and build cache (`kmp-shared-core`).

### 5. Network, Images and Data
- Fewer, smaller requests: pagination, field selection, compression, HTTP caching (ETag, `Cache-Control`) through OkHttp or `URLCache`; coalesce chatty calls; prefetch only when likely or unmetered.
- Images: request the display size, use a caching loader, modern formats (WebP, AVIF/HEIC where supported); see `ui-ux` and `ios-fundamentals`.
- Storage and queries: index queried columns, batch writes in transactions, keep large blobs as files, avoid loading whole tables, and look for N+1 patterns (a query per list row). Check slow queries with SQLite `EXPLAIN QUERY PLAN` (Room, SQLDelight) before adding an index.
- Serialization: reflection-based JSON is slower and needs R8 rules; prefer generated serializers (kotlinx.serialization, Moshi codegen). Decode large payloads off the main thread, paginate, and do not re-decode the same payload on every state change.
- Repeated work: build expensive objects once (`DateFormatter`, `NumberFormat`, `Regex`, JSON encoders and decoders, HTTP clients) and reuse them; compute derived values once (ViewModel, `remember(keys)`, a cached property) instead of on every recomposition or `body` evaluation.
- Offline-first (local source of truth) removes many loading stalls (`android-fundamentals`, `ios-fundamentals`).

### 6. Memory and Resource Triage
Classify the problem first, because the fixes differ:
- **Leak:** usage keeps growing and does not fall after a garbage collection when you leave and re-enter a flow.
- **Spike:** one large allocation (a decoded image, a whole file read into memory, a huge response).
- **Unbounded cache or collection:** growth that tracks usage and never plateaus.
- **High but stable:** large yet flat; reduce it only if it hits your lowest-end device's limits.

Procedure (example 3): baseline, repeat one flow 5 to 10 times, force a garbage collection, compare. Tools: Android Studio Memory Profiler heap dump (filter "Activity/Fragment leaks") and LeakCanary in debug builds; iOS Instruments Allocations with Mark Generation and the Memory Graph Debugger.

Typical retainers: a static or singleton holding an Activity, Context or view; a listener or receiver never removed; a coroutine scope or `Task` that outlives its screen; a strong delegate; a stored closure capturing `self`; a block-based observer or timer never invalidated.

Large allocations and copies: a decoded bitmap costs about width x height x 4 bytes whatever the file size (4000 x 3000 is about 48 MB), so downsample to the displayed size. Stream large files. Long `map`/`filter` chains allocate intermediate lists; check an allocation profile before switching to sequences. A Swift array copies its buffer when mutated while another reference exists; a `Data` slice keeps its whole parent alive. Bound every cache and release it on `onTrimMemory` or memory warnings.

### 7. Concurrency and Background Work
Language rules are in `kotlin-basics` and `swift-basics`; this section is about finding and fixing cost.
- **Find it:** Perfetto thread states (running versus sleeping, blocked on a lock) and StrictMode on Android; Time Profiler, the Hangs instrument and the Swift Concurrency instrument on iOS. Decide whether the main thread is computing or waiting before changing anything.
- **Kotlin:** UI `Flow` collection without lifecycle awareness keeps working in the background (`collectAsStateWithLifecycle`, `repeatOnLifecycle`); search-as-you-type without `debounce` and `collectLatest`/`mapLatest` leaves stale requests running; unbounded `async` fan-out hits one server; heavy mapping in `combine`/`map` needs `flowOn(Dispatchers.Default)`; `runBlocking` on the main thread; loops without `ensureActive()` cannot be cancelled.
- **Swift:** a `@MainActor` model that parses or decodes on the main actor (move the function off it: `@concurrent` on Swift 6.2 and later, or a non-isolated actor); one actor hop per item in a tight loop (batch it); `Task { }` from a view never cancelled (use `.task`); cancellation alone does not stop a stale result overwriting a newer one if the work already finished.
- **Before moving work off the main thread,** state what owns it, how it is cancelled with the screen, how results return in order and how shared state stays safe; if you cannot, do not move it. Work that must outlive the screen uses WorkManager or `BGTaskScheduler`.

### 8. Diagnosis Table
| Symptom | First tool | Typical causes |
|---|---|---|
| Slow cold start | Macrobenchmark / App Launch template | heavy initialisers, no Baseline Profile, many dynamic libraries, synchronous IO |
| Scroll jank | System Trace + Layout Inspector / SwiftUI instrument | work in item composition or `body`, large images, unstable keys, overdraw |
| Freeze on tap | Android main-thread sample or Hangs instrument | disk, network or DB on main thread, lock contention, large JSON parse |
| Memory growth or spike | heap dump / Allocations / Memory Graph, repeat a flow | leaked Activity or closure, unbounded cache, full-size bitmaps |
| Battery drain | Android vitals, Energy Log, Organizer | polling, wakelocks, location, frequent syncs |
| Slow screen load | timestamps per stage (example 4) | network wait, payload size, decode, main-thread work after data arrives |
| Large app | APK Analyzer / App Thinning report | unused libraries, uncompressed assets, multiple ABIs |

### 9. Guarding Regressions
- Run Macrobenchmark startup and scroll tests and XCTest launch and memory metrics on a fixed device or managed pool, nightly or per release candidate; compare to a stored baseline with a tolerance (for example fail on a sustained regression of 10% or more), not absolute numbers from one machine.
- Watch field metrics after each release (Android vitals, Organizer, MetricKit, crash and hang rates) with staged rollouts (`fundamentals`).
- PR checklist: new main-thread work, new dependency size, new startup initialiser, heavier list items, unbounded cache.

### 10. Worked Examples
Commands and menu names are real; record your own numbers, none are given here.

**1. Slow cold start**
1. Baseline on a release-like build, mid-range device: `adb shell am start -S -W -n com.example.app/.MainActivity` (force-stops, then starts; `TotalTime` approximates time to initial display) 10 times, or the Macrobenchmark test above. Record median and spread.
2. Is compilation the cost? Benchmark with `CompilationMode.None()` and with a Baseline Profile installed (`CompilationMode.Partial()`; not re-checked against the docs here). A large gap means fix the profile first.
3. Capture one cold start in System Trace or Perfetto. On the main thread read the slices from `bindApplication` to the first `Choreographer#doFrame`; wrap suspect initialisers in `androidx.tracing` `trace("name") { }` to name them.
4. Defer the longest slice (say an SDK initialised in `Application.onCreate`) past first frame, or off the main thread if it is thread-safe and nothing reads it earlier.
5. Re-measure the same way, then use the deferred feature and confirm the delay did not move there.
iOS: App Launch template on a Release build on a device; split time before `main` (dynamic libraries, static initialisers) from time after it; wrap suspect setup in `OSSignposter` intervals.

**2. Unnecessary recomposition or SwiftUI re-render**
1. Baseline the jank: Macrobenchmark `FrameTimingMetric` (`frameDurationCpuMs`, `frameOverrunMs` percentiles) or the Animation Hitches instrument.
2. Android: Layout Inspector recomposition counts; find composables whose count rises per keystroke though their inputs did not change. On a release build generate compiler reports (`composeCompiler { reportsDestination = layout.buildDirectory.dir("compose_compiler") }`) and read `*-classes.txt` and `*-composables.txt` for unstable parameters and restartable but non-skippable composables.
3. Fix one thing at a time: read the changing state lower (pass a lambda), add stable list keys, make the parameter genuinely immutable. Do not add `@Stable` to hide a report line.
4. SwiftUI: `let _ = Self._printChanges()` in `body` (debug only) names the property that triggered the update; the SwiftUI instrument shows body frequency. Narrow observation or split the view.
5. Verify the counts and frame metrics improved on the same device.

**3. Memory growth**
1. Repeat the flow 5 to 10 times, force a garbage collection, watch the memory graph.
2. Android: heap dump, "Activity/Fragment leaks", open an instance that should be gone and follow its reference chain to the root. iOS: Mark Generation after each cycle, open a generation that keeps growing, or follow the Memory Graph retaining path.
3. Fix the root of the chain (unregister, cancel the scope, weak delegate, stop capturing `self`), not the symptom (`System.gc()`, clearing a cache). Repeat the cycles: footprint should flatten; slower growth means a second retainer.

**4. Network bottleneck or UI bottleneck**
1. Timestamp request start, response received, decode finished, state published and first frame showing the data (`androidx.tracing` sections, `OSSignposter`).
2. Read the gaps. Request to response long with the main thread idle: network or server (check request count and payload size; OkHttp `EventListener`, Android Studio Network Inspector, the Network instrument; `URLSessionTaskMetrics`, whose transaction metrics give per-phase dates: domain lookup, connect, secure connection, request, response; a phase that did not complete has no end date). Response to decode long with a worker busy: serialization. State published to first frame long with the main thread busy: UI work.
3. Quick split: repeat with a cached or local response. If the delay stays it is not the network; if it scales with throttled bandwidth it is.
4. Fix only the long gap, then re-measure the whole path.

## Topic Router

- **android**: Compose, Gradle, WorkManager, Room -> `android-fundamentals`
- **ios**: SwiftUI, Xcode, background tasks -> `ios-fundamentals`
- **ui**: Compose and SwiftUI structure and accessibility -> `ui-ux`
- **kmp**: shared code and iOS framework cost -> `kmp-shared-core`
- **kotlin / swift**: language-level costs and concurrency -> `kotlin-basics` / `swift-basics`
- **fundamentals**: CI/CD, release monitoring, observability -> `fundamentals`

## References

- Macrobenchmark and Baseline Profiles: https://developer.android.com/topic/performance/benchmarking/macrobenchmark-overview, https://developer.android.com/topic/performance/baselineprofiles/overview
- Compose performance and stability reports: https://developer.android.com/develop/ui/compose/performance/stability/diagnose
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
note: "v2.0.0 replaced v1.0.0 (fixed numeric targets, a non-compiling KMP profiler, non-existent tools); the Swift signpost snippet was type-checked, the Kotlin one was not. v2.1.0 added the agent workflow, unsafe-change table, startup definitions, memory triage, concurrency, KMP guidance and four examples, checked against the official Android pages (launch time, Memory Profiler, Compose stability diagnosis, Macrobenchmark metrics) and the Kotlin/Native memory-manager pages. Apple's launch-time page was read directly and does not mention prewarming, so no prewarming claim is made; the URLSessionTaskMetrics fields were read on Apple's page. Not re-checked against the docs: CompilationMode.Partial. Other tool and version statements are from established guidance and were not re-fetched. No snippet was compiled; the examples contain no benchmark numbers."

## Token Impact
estimated-tokens: 6504
baseline-without-skill: 2100
