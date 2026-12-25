---
name: mobile-testing
description: "Write, fix and organise tests for mobile apps: choosing the test layer, fakes and seams, coroutine and Flow tests (runTest, Turbine), Swift Testing and XCTest, Compose and XCUITest UI tests, Room, SwiftData, WorkManager and network tests, KMP commonTest, screenshot tests, flaky-test triage, CI test tiers and reports, characterization tests for legacy code"
license: "Apache-2.0"
metadata:
  author: "Mobile-Skills Project"
  version: "1.0.0"
  provider: "Mobile-Skills"
  agent_version: "1.0"
---

# Mobile Testing

## Core Principle

Test at the lowest layer that can give the feedback you need, make every source of nondeterminism (time, threads, network, randomness, ids, animations, shared state) an injected seam, and treat a flaky or vacuous test as a defect, not noise. A test that cannot fail when the behaviour breaks is worse than no test: prove each new test fails first.

Scope: depth behind `fundamentals` section 3 (principles) and the basics in `android-fundamentals` section 10, `ios-fundamentals` section 8, `kmp-shared-core` section 9. Here: recipes, gotchas, triage, CI.

## Procedure

### 1. Choose the Layer and the Tool

| What you are checking | Layer | Android | iOS | KMP |
|---|---|---|---|---|
| Pure logic, mappers, reducers, validators | Unit, host machine | JUnit + `kotlin.test` | Swift Testing | `commonTest` |
| ViewModel / presenter state and effects | Unit with fakes | `runTest` + Turbine | Swift Testing, `@MainActor` | `commonTest` + Turbine |
| Repository + real database | Integration | Room in-memory or JVM driver | SwiftData in-memory | SQLDelight JVM driver |
| Request building, parsing, error mapping | Integration, no network | Ktor MockEngine / OkHttp MockWebServer | `URLProtocol` stub | Ktor MockEngine |
| One screen's behaviour | Component UI | Compose rule (Robolectric or device) | XCUITest with stubbed backend | `runComposeUiTest` (experimental) |
| Critical user journey, real OS behaviour | End to end | Instrumented, few | XCUITest, few | per platform |
| Pixels, theming, dark mode, font scale | Screenshot | Compose Preview Screenshot Testing or third-party | third-party snapshot lib | no official tooling |

Android's strategy page gives no pyramid percentages ("many small tests, relatively few big ones"): do not quote 70/20/10 as Android guidance. Unit-test feedback takes minutes, an end-to-end failure days.

Order of work: failing test at the chosen layer (failing for the right reason), fix, run the surrounding suite, report exactly which commands ran.

### 2. Seams and Test Doubles

- Prefer **fakes** (small working implementations: an in-memory repository) over mocks of types you own. Android calls fakes preferred and spies usually avoided; mocks pin call sequences, so refactors break them.
- Inject, with defaults at the composition root: `CoroutineDispatcher`s, a clock, an id generator, a `Random` with a seed, the HTTP engine or `URLSession`, file locations. Never call `Clock.System`, `Date()`, `UUID()`, `Random` or `Dispatchers.*` from business logic.
- Keep `Context` out of ViewModels so a plain JVM test can construct them.
- **Contract tests** keep fakes honest: write the behavioural tests once in an abstract class (`abstract fun create(): UserStore`), run them against the fake and the real implementation (in-memory database). If the fake drifts, the contract fails (unverified, engineering guidance).

```kotlin
// commonMain: time and ids injected (kotlin.time.Clock needed @OptIn(ExperimentalTime::class) on Kotlin 2.3.21; version-dependent)
class OrderFactory(private val clock: Clock = Clock.System, private val newId: () -> String = { Uuid.random().toString() }) {
    fun create() = Order(id = newId(), createdAt = clock.now())
}
class FixedClock(private val at: Instant) : Clock { override fun now() = at }   // verified on jvm
```

### 3. Coroutines and Flow Tests (Kotlin: Android and KMP)

Verified rules (kotlinx-coroutines-test docs, `runTest` API page):

- `runTest` skips `delay` using virtual time. `withContext(Dispatchers.Default)` is **not** virtual: delays there are real. Inject the dispatcher and pass `StandardTestDispatcher(testScheduler)`.
- Default timeout 60 s. Never nest `runBlocking`. In common code `= runTest { }` must be the whole expression body (return the `TestResult`).
- One `TestCoroutineScheduler` per test. After `Dispatchers.setMain(d)`, test dispatchers created **afterwards** share its scheduler. Dispatchers created as class properties exist before `setMain`: pass the rule's dispatcher explicitly.
- `StandardTestDispatcher` queues launched coroutines until you yield: `advanceUntilIdle()`, `advanceTimeBy`, `runCurrent`. `UnconfinedTestDispatcher` starts coroutines eagerly (a `delay` still suspends).
- Never-ending collectors belong in `backgroundScope`, cancelled at test end.
- Replace Main only in local tests, never instrumented; call `resetMain()` afterwards.

```kotlin
class MainDispatcherRule(val testDispatcher: TestDispatcher = UnconfinedTestDispatcher()) : TestWatcher() {
    override fun starting(description: Description) { Dispatchers.setMain(testDispatcher) }
    override fun finished(description: Description) { Dispatchers.resetMain() }
}
```

**Turbine** (third-party, `app.cash.turbine:turbine`, README states 1.2.1 as latest at research time): `flow.test { awaitItem(); expectNoEvents(); cancelAndIgnoreRemainingEvents() }`. `test {}` ends with `ensureAllEventsConsumed()`, so unconsumed events fail the test; other README-documented calls (not run): `awaitComplete`, `awaitError`, `expectMostRecentItem`, `skipItems`, and `testIn(backgroundScope)` inside `turbineScope { }`. Its timeout (default 3 s) is wall-clock and ignores virtual time: a slow CI machine can trip it even though virtual time is instant.

**StateFlow gotchas (ran locally on JVM, coroutines-test 1.11.0, Turbine 1.2.1):**

1. `stateIn(scope, WhileSubscribed(...), initial)` produces nothing until something collects. Collect in the test, even an empty collector: `backgroundScope.launch(UnconfinedTestDispatcher(testScheduler)) { vm.state.collect {} }`.
2. With an Unconfined Main, the initial `Loading` value is conflated away: the first `awaitItem()` is already the loaded state. A test that expects `Loading` then `Loaded` fails. Assert `state.value` after the work (Android's Flow guidance), or use a Standard Main to observe the initial state.

### 4. Swift Testing and XCTest (native iOS)

Verified on Xcode 26.5, Swift 6.3.2 (compiled and run with `swift test` and `xcodebuild test` on an iPhone 17 Pro simulator):

```swift
import Testing
extension Tag { @Tag static var parsing: Self }              // the macro is @Tag, not @Test.Tag

@Suite("Parsing", .tags(.parsing))
struct ParsingTests {                                         // struct suite: new instance per test; init = setUp
    @Test("valid ages", arguments: [("0", 0), ("42", 42)])    // each argument is its own test case
    func valid(input: String, expected: Int) throws { #expect(try parseAge(input) == expected) }
    @Test(arguments: ["-1", "x", ""])
    func invalid(input: String) { #expect(throws: ParseError.self) { try parseAge(input) } }
    @Test func require() throws { let n = try #require(Int("7")); #expect(n == 7) }   // stops the test if nil
    @Test func known() { withKnownIssue("bug 123") { #expect(1 == 2) } }
    @Test func fires() async { await confirmation("fired", expectedCount: 2) { fired in fired(); fired() } }
}
```

- `#expect` records and continues; `#require` throws and stops. Swift Testing has no `continueAfterFailure`; use `try #require` for preconditions.
- **Parallel by default.** Tests sharing static state (a `URLProtocol` handler, a singleton) need `@Suite(.serialized)`. `.serialized` applies to suites and parameterized tests, not a lone test function, and is recursive.
- `.timeLimit` accepts only `.minutes(n)`; `.seconds(5)` is a compile error (verified).
- `confirmation` does not wait: confirm before the closure returns. It replaces `XCTestExpectation` for callbacks.
- **Interop:** on toolchains older than 6.4 the XCTest-interop mode defaults to `none`, so an `XCTAssert` inside a `@Test` is silently ignored unless `SWIFT_TESTING_XCTEST_INTEROP_MODE` is `limited`, `complete` or `strict` (docs; not exercised). Do not mix assertion families in one test.
- Keep UI automation (`XCUIApplication`) and `measure(metrics:)` performance tests in XCTest; Apple's migration guide does not map them (my reading).
- Async and actors: mark UI-model tests `@MainActor`. Inject `any Clock<Duration>`; the standard library has `ContinuousClock` and `SuspendingClock` but no test clock. A `Clock` whose `sleep(until:tolerance:)` returns at once (about 12 lines: an `InstantProtocol` wrapping a `Duration` offset) ran an `@MainActor @Observable` countdown deterministically. Point-Free's `swift-clocks` offers `TestClock` (third-party, not built here).

### 5. Compose UI Tests (Android)

Setup (docs): `androidTestImplementation("androidx.compose.ui:ui-test-junit4")` and `debugImplementation("androidx.compose.ui:ui-test-manifest")`. The manifest artifact is needed for `createComposeRule()`, not for `createAndroidComposeRule<Activity>()`. Use the Activity variant when you need resources or a Hilt activity. Reference docs also list the factories under `androidx.compose.ui.test.junit4.v2`; its changes were not verified: read your Compose release notes.

- Find by what users and accessibility see first (`onNodeWithText`, `onNodeWithContentDescription`), then `onNodeWithTag`. The Android pages read did not give testTag guidance; "tag only when no stable semantic exists" is engineering practice.
- Clickable parents **merge** child semantics. Pass `useUnmergedTree = true` to a finder and debug with `onRoot().printToLog("TAG")` and `onRoot(useUnmergedTree = true).printToLog("TAG")`.
- Synchronization is automatic before each action and assertion, using a virtual clock. For your own async work (a fake repository on a real dispatcher) use `waitUntil { }` or `waitUntilAtLeastOneExists(...)`, or register an idling resource. Never `Thread.sleep`. With `mainClock.autoAdvance = false`, step with `advanceTimeByFrame()` / `advanceTimeBy(ms)`.
- `runWithoutImplicitWait` and main-thread synchronization changes were alpha at research time (ui-test 1.12/1.13 alphas): not a default.

```kotlin
@get:Rule val rule = createComposeRule()

@Test fun showsTaskAndAdds() {
    rule.setContent { AppTheme { TasksScreen(state = fakeState, onAdd = { added = true }) } }
    rule.waitUntilAtLeastOneExists(hasText("Buy milk"), timeoutMillis = 3_000)
    rule.onNodeWithText("Buy milk").assertIsDisplayed()
    rule.onNodeWithContentDescription("Add task").performClick()
}
```

**Hilt:** `@HiltAndroidTest`; `@get:Rule(order = 0) HiltAndroidRule(this)` before the compose rule (`order = 1`, `createAndroidComposeRule<HiltTestActivity>()` with an empty `@AndroidEntryPoint` activity in `androidTest`); `hiltRule.inject()` in `@Before`; a custom runner returning `HiltTestApplication`. Prefer `@TestInstallIn(replaces = [...])`; `@UninstallModules` builds new components per class, slows builds and cannot remove `@TestInstallIn` modules. Unit tests need no Hilt: construct the class with fakes.

**Robolectric**: for isolated UI-behaviour tests on the JVM (Compose tests run unchanged from `src/test` with `isIncludeAndroidResources = true`). Android's page calls it a last resort for plain unit tests and unsuited to system UI or WebView; the Room docs advise JVM tests with the bundled driver instead of Robolectric.

### 6. XCUITest (iOS UI tests)

- Launch with state, not taps: `launchArguments` and `launchEnvironment` select a stubbed backend and a seeded account; signing in through the UI in every test is slow and flaky.
- Use `accessibilityIdentifier` where no stable label exists; never query by localised text.
- Wait on conditions: `element.waitForExistence(timeout:)` or `XCTNSPredicateExpectation` with `XCTWaiter`. Never `sleep()`.
- Swift 6: make the class `@MainActor final class ... : XCTestCase` and use `override func setUp() async throws`; a `@MainActor override func setUpWithError()` is a compile error (type-checked against the iOS 17 SDK, UI tests not run here).

```swift
@MainActor final class CheckoutUITests: XCTestCase {
    override func setUp() async throws {
        continueAfterFailure = false
        let app = XCUIApplication()
        app.launchArguments += ["-UITests"]; app.launchEnvironment["API_BASE_URL"] = "http://localhost:8080"
        app.launch()
    }
    func testAddToCart() throws {
        let add = XCUIApplication().buttons["addToCart"]
        XCTAssertTrue(add.waitForExistence(timeout: 5)); add.tap()
        try XCUIApplication().performAccessibilityAudit()   // iOS 17+
    }
}
```

Performance tests stay in XCTest (`measure(metrics:options:)`, `XCTMeasureOptions.iterationCount`).

### 7. Persistence, Background Work and Network

- **Room.** Export and commit schemas (Room Gradle plugin, or the `room.schemaLocation` KSP argument plus the schema directory in `androidTest` assets); `exportSchema = false` breaks auto-migrations. Migration test with `MigrationTestHelper`: create version N with SQL inserts (not DAOs), migrate, assert the data; also open the latest database through **all** migrations. Never use destructive fallback to pass. **The API depends on the Room major version**: current docs show `androidx.room3` (`room3-testing`, driver-based helper), Room 2.x (from memory) uses `androidx.room:room-testing` and `runMigrationsAndValidate(name, version, validate, migrations)`; read the project's catalog first. In-memory: `Room.inMemoryDatabaseBuilder<Db>(context).setDriver(BundledSQLiteDriver()).build()`, closed in `@After`.
- **WorkManager.** `TestListenableWorkerBuilder<MyWorker>(context).build()` then `worker.doWork()` for unit-level checks; the docs recommend it for `CoroutineWorker`. For scheduling, constraints and delays use `WorkManagerTestInitHelper.initializeTestWorkManager(context, Configuration.Builder().setExecutor(SynchronousExecutor()).build())` and `getTestDriver(context)` with `setAllConstraintsMet`, `setInitialDelayMet`, `setPeriodDelayMet`.
- **SwiftData.** `ModelContainer(for: Note.self, configurations: ModelConfiguration(isStoredInMemoryOnly: true))` in a `@MainActor` test (ran, macOS and iOS simulator).
- **Network.** Android/KMP: inject the Ktor engine and use `MockEngine { request -> respond(content, status, headers) }` (`ktor-client-mock`; `engine.requestHistory` for request assertions; ran in `commonTest` on JVM). iOS: an ephemeral `URLSessionConfiguration` with `protocolClasses = [StubProtocol.self]`, session injected into the client:

```swift
final class StubProtocol: URLProtocol, @unchecked Sendable {
    nonisolated(unsafe) static var handler: (@Sendable (URLRequest) throws -> (HTTPURLResponse, Data))?  // Swift 6
    override class func canInit(with r: URLRequest) -> Bool { true }; override class func canonicalRequest(for r: URLRequest) -> URLRequest { r }
    override func startLoading() { /* call handler; client?.urlProtocol(self, didReceive:/didLoad:/didFailWithError:), then urlProtocolDidFinishLoading */ }
    override func stopLoading() {}
}
```
Suites that set `handler` must be `.serialized`. Test the failure paths (timeout, 4xx, 5xx, malformed body, offline), not only the 200.

### 8. Kotlin Multiplatform and Compose Multiplatform

```kotlin
kotlin {
    jvm()   // plus androidTarget / iosSimulatorArm64 as the project needs
    sourceSets { commonTest.dependencies {
        implementation(kotlin("test"))
        implementation("org.jetbrains.kotlinx:kotlinx-coroutines-test:<version>")
        implementation("app.cash.turbine:turbine:<version>")
        implementation("io.ktor:ktor-client-mock:<version>")
    } }
}
```
This block compiled and ran on the JVM target only (Gradle 9.6, Kotlin 2.3.21, coroutines-test 1.10.2, Turbine 1.2.1, ktor-client-mock 3.6.3); iOS and Android targets were not run. Pin versions from the project's catalog.

- Run per target: `allTests`, `iosSimulatorArm64Test`, `jvmTest`, `testAndroidHostTest` (new Android KMP plugin) or the older `testDebugUnitTest` (plugin-dependent); filter with `--tests "pkg.Class"`. HTML reports: `<module>/build/reports/tests/<task>/index.html`; JUnit XML: `build/test-results/<task>`.
- `commonTest` runs once per target and can pass on JVM yet fail on Kotlin/Native (threading, formatting, time zones; engineering experience, not exercised here): run the iOS target in CI on macOS.
- Test shared logic against a fake of the interface in `commonTest`; test each `actual` in its platform source set.
- **SQLDelight**: docs show `JdbcSqliteDriver(JdbcSqliteDriver.IN_MEMORY)` with `Schema.create(driver)` for JVM, `AndroidSqliteDriver` and `NativeSqliteDriver` for the others. In-memory options on Android and native were not confirmed: run database tests on JVM and add a few on the real target.
- **Compose Multiplatform UI tests** (experimental): `runComposeUiTest { setContent { }; onNodeWithTag("x").performClick() }` in `commonTest` with `org.jetbrains.compose.ui:ui-test`, no `TestRule`. Run via `connectedAndroidTest`, `testAndroidHostTest` (with Robolectric), `iosSimulatorArm64Test`, `jvmTest` (desktop), `wasmJsTest` or `jsTest`. From Compose Multiplatform 1.11 the import is `androidx.compose.ui.test.v2.runComposeUiTest`, which uses a `StandardTestDispatcher`: call `waitForIdle()` or advance the clock before asserting, and break the behaviour once to confirm a migrated test can still fail. Not run here.

### 9. Screenshot Tests

- Android: the standalone `com.android.compose.screenshot` plugin is marked no longer maintained; the recommended flow is AGP test suites (AGP 9.5.0-alpha03+), labelled **Experimental** (`@PreviewTest` with `@Preview`). Paparazzi and Roborazzi are third-party alternatives (not read in this research).
- iOS: `pointfreeco/swift-snapshot-testing` is third-party (not built here).
- Rules for any tool: record on one pinned environment (device, OS, density, fonts, locale, theme) and compare only there; fixed data, no animation or live clock; review image diffs like code, never bulk-regenerate to get green; cover loading, empty, error, long-text and large-font states.

### 10. Flaky-Test Triage

Reproduce first: Android `--rerun` or repeat the single class many times; iOS `xcodebuild test ... -run-tests-until-failure -test-iterations 50`. The flags exist in Xcode 26.5 (`xcodebuild -help`); the repetition behaviour itself was not exercised here. Then classify:

| Cause | Symptom | Remedy |
|---|---|---|
| Async race | passes alone, fails under load | wait on a condition (`waitUntil`, `waitForExistence`, Turbine) never a sleep; inject dispatchers |
| Real time | fails near midnight, DST, slow CI | injected clock; virtual time |
| Shared state | order-dependent, fails in parallel | fresh instance or database per test; `.serialized` only as a last step |
| Network | intermittent timeouts | MockEngine, `URLProtocol`, hermetic fakes |
| Animation | tap lands early | disable or idle animations in test builds; wait for the element |
| Unseeded data | rare, value-specific | seeded `Random`, injected ids, builders |
| Environment | one device or image only | pin emulator image and simulator model |
| Test leakage | cascade after a crash | Android Test Orchestrator with `clearPackageData` (costs run time) |

Policy (engineering guidance): a retry may protect the pipeline, but report a retried pass as a flake; quarantine = ticket, owner, deadline, test still running in a non-blocking job; deleting a flaky test without a replacement is a coverage decision to state.

### 11. CI: Tiers, Parallelism and Reports

- Tiers (engineering guidance; Android's five-layer strategy page uses a different cadence): every commit, unit and component tests of affected modules; pre-merge, feature tests plus a thin end-to-end set; nightly, the full device and OS matrix, screenshots and benchmarks; release candidate, the application-level suite.
- Android devices: Gradle Managed Devices (`testOptions.managedDevices.localDevices`, API 27+, `aosp-atd` image for headless CI), shards via `android.experimental.androidTest.numManagedDeviceShards` or `adb shell am instrument -w -e numShards N -e shardIndex I`; verify the DSL against the project's AGP version.
- iOS: `xcodebuild test -scheme App -destination 'platform=iOS Simulator,name=iPhone 17 Pro' -enableCodeCoverage YES -resultBundlePath out.xcresult` (exit code 65 on failure). Swift Testing identifiers for `-only-testing` and `-skip-testing` need the parentheses: `'AppTests/failingForDemo()'` skipped, `AppTests/failingForDemo` did not (ran). Then `xcrun xcresulttool get test-results summary --path out.xcresult --compact` and `xcrun xccov view --report --only-targets out.xcresult` (the test target itself appears in the report: exclude it from the number you quote). `-retry-tests-on-failure` and `-test-iterations` exist; test-plan keys (repetition mode, random ordering) should be checked in the Xcode test-plan editor.
- Gradle parallelism within a module is `maxParallelForks` (tests must be isolated); shard in CI by module or class list.
- Always publish reports (JUnit XML, `.xcresult`, HTML) as CI artifacts, and fail the job when no tests ran.

### 12. Testing Legacy and Inherited Code

Add **characterization tests** before changing code you did not write: run the real code on representative inputs and assert what it does today, quirks included. Use recorded input and output pairs for pure logic and a golden file beside the test for larger output, regenerated only by an explicit, reviewed step. A failure after your change is a behaviour change to review. Never refactor and change behaviour in one step.

### 13. Common Mistakes

- Asserting that a mock was called instead of the observable outcome; testing the framework instead of your query or mapping.
- Making a test green by loosening or deleting it; reporting a test as passing without running it.

## Topic Router

- **testing principles, pyramid, debug loop** -> `fundamentals`
- **android**: Room, WorkManager, ViewModel and Gradle basics -> `android-fundamentals`
- **ios** / **kmp**: SwiftData, SwiftUI state / source sets, expect/actual -> `ios-fundamentals` / `kmp-shared-core`
- **coroutine, Flow, Swift concurrency language details** -> `kotlin-basics` / `swift-basics`
- **seams, DI and layering that make code testable** -> `mobile-architecture`
- **benchmarks, startup and jank budgets** -> `performance`
- **CI pipelines, signing, release gates** -> `mobile-delivery`
- **UI correctness checklist and accessibility** -> `ui-ux`
- **characterization of an unfamiliar app** -> `reverse-engineering`

## References

- Android testing: https://developer.android.com/training/testing/fundamentals/strategies, https://developer.android.com/training/testing/fundamentals/test-doubles
- Coroutines and Flow tests: https://developer.android.com/kotlin/coroutines/test, https://developer.android.com/kotlin/flow/test, https://kotlinlang.org/api/kotlinx.coroutines/kotlinx-coroutines-test/kotlinx.coroutines.test/run-test.html
- Turbine: https://github.com/cashapp/turbine
- Compose testing: https://developer.android.com/develop/ui/compose/testing
- Hilt, Room, WorkManager testing: https://developer.android.com/training/dependency-injection/hilt-testing, https://developer.android.com/training/data-storage/room/testing-db, https://developer.android.com/develop/background-work/background-tasks/testing/persistent/worker-impl
- Gradle Managed Devices: https://developer.android.com/studio/test/gradle-managed-devices
- Screenshot test suites: https://developer.android.com/studio/preview/compose-screenshot-testing-with-testsuites
- KMP tests and Compose Multiplatform UI tests: https://kotlinlang.org/docs/multiplatform/multiplatform-run-tests.html, https://kotlinlang.org/docs/multiplatform/compose-test.html
- Ktor client testing: https://ktor.io/docs/client-testing.html
- Swift Testing and XCTest migration: https://developer.apple.com/documentation/testing, https://developer.apple.com/documentation/testing/migratingfromxctest

## Verification Markers
verified-for: ["android", "ios", "kmp"]
passes-linter: true
compile-test: false
reviewed-by: "Mobile-Skills Project"
note: "v1.0.0. Sources read 2026-12-25. RAN (toolchain versions in sections 3, 4 and 8): section 4 Swift Testing examples, the injected clock, in-memory SwiftData and the URLProtocol stub (swift test on macOS, xcodebuild test on a simulator), the xcodebuild skip-testing identifier form, xcresulttool summary and xccov; a JVM-only Kotlin project for section 3; a KMP commonTest on the jvm target for sections 2 and 8. TYPE-CHECKED only: the XCUITest snippet (iOS 17 simulator SDK). READ in official docs, NOT compiled or run: all Compose, Hilt, Room, WorkManager, Robolectric, Gradle Managed Devices and screenshot-testing items; Compose Multiplatform UI tests, SQLDelight drivers, iOS and Android KMP targets, test-plan JSON keys, xcodebuild repetition behaviour (flags exist per xcodebuild -help), Swift Testing XCTest-interop modes. VERSION-DEPENDENT: Room 2 vs 3 APIs, compose ui-test v2 and alpha flags, CMP 1.11 import, AGP 9.5 screenshot suites, library versions, interop defaults (6.4+). README-only (not run): Turbine skipItems, awaitError, testIn. Third-party and not built: Turbine on iOS targets, swift-snapshot-testing, swift-clocks, Paparazzi, Roborazzi. Engineering guidance, not from docs: contract tests, quarantine and retry policy, CI tiers, the commonTest-fails-on-Native caution, golden-file recipe, the flake table."

## Token Impact
estimated-tokens: 6445
baseline-without-skill: 2200
