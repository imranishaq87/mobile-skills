---
name: kmp-shared-core
description: "Kotlin Multiplatform for mobile: what to share, project and source-set structure, expect/actual and interfaces, shared networking, persistence, state, iOS integration, Compose Multiplatform decision, testing and adoption"
license: "Apache-2.0"
metadata:
  author: "Mobile-Skills Project"
  version: "2.0.0"
  provider: "Mobile-Skills"
  agent_version: "1.0"
---

# Kotlin Multiplatform Shared Core

## Core Principle

Share the code that is identical in behaviour (models, business rules, networking, storage logic, state holders), keep platform-specific code native, and decide on shared UI deliberately.

1. **Share logic first; UI is a separate decision.** Native UI (Compose on Android, SwiftUI on iOS) over a shared Kotlin core is the lowest-risk setup. Compose Multiplatform shares UI too (see `ui-ux`).
2. **Prefer interfaces plus dependency injection** for platform differences. Use `expect/actual` for small, stable platform primitives (a clock, a file path, a database driver factory).
3. **Common code uses only multiplatform libraries.** No `java.*`, Android or Apple APIs in `commonMain`.
4. **Treat the Kotlin-to-Swift boundary as an API:** keep it small, simple and stable.
5. **Pin versions in the Gradle version catalog; never copy numbers from examples.** Kotlin, Gradle, the Android Gradle Plugin (AGP), Compose Multiplatform and Xcode have compatibility tables; check them for your versions.

Other skills: Kotlin language and coroutines -> `kotlin-basics`. Android app side -> `android-fundamentals`. iOS app side -> `ios-fundamentals`. Swift side of interop -> `swift-basics`. Testing, CI, dependency principles -> `fundamentals`.

## Procedure

### 1. Decide What to Share
| Share | Usually keep native |
|---|---|
| Domain models, validation, business rules | Platform UI (unless choosing Compose Multiplatform) |
| API client, DTOs, repositories, caching rules | Permissions, notifications, background scheduling |
| Local database logic, preferences | Biometrics, camera, maps, payments SDKs |
| State holders (ViewModel-like), use cases | OS integration (widgets, share sheets, deep link handling) |
Adopt incrementally: start with one self-contained module (for example networking plus models), keep the app native, and widen only when the team is comfortable. A small team with one platform's expertise may be better served by native apps; sharing has a tooling and onboarding cost.

### 2. Project Structure
- Typical layout: `shared/` (KMP module), `androidApp/`, `iosApp/` (Xcode project). Larger apps split shared code into feature and core modules and keep an umbrella module for iOS.
- Targets for mobile: Android, `iosArm64` (devices), `iosSimulatorArm64` (Apple-silicon simulators), and `iosX64` only if you still need Intel simulators. With the default hierarchy template, `commonMain`, `androidMain`, `iosMain` (shared by all iOS targets), plus `commonTest`, `androidUnitTest`, `iosTest` exist without manual `dependsOn` wiring.
```kotlin
// shared/build.gradle.kts   (versions come from libs.versions.toml; names below are the shape, not pinned values)
plugins {
    alias(libs.plugins.kotlinMultiplatform)
    alias(libs.plugins.kotlinSerialization)
    alias(libs.plugins.androidKotlinMultiplatformLibrary)   // com.android.kotlin.multiplatform.library; see the Android note below
}
kotlin {
    android { namespace = "com.example.shared"; compileSdk = 36; minSdk = 26 }   // AGP 8.12+ DSL; androidLibrary { } is deprecated
    listOf(iosArm64(), iosSimulatorArm64()).forEach {
        it.binaries.framework { baseName = "Shared"; isStatic = true }
    }
    sourceSets {
        commonMain.dependencies {
            implementation(libs.kotlinx.coroutines.core)
            implementation(libs.kotlinx.serialization.json)
            implementation(libs.kotlinx.datetime)
            implementation(libs.ktor.client.core)
            implementation(libs.ktor.client.content.negotiation)
            implementation(libs.ktor.serialization.kotlinx.json)
        }
        androidMain.dependencies { implementation(libs.ktor.client.okhttp) }
        iosMain.dependencies { implementation(libs.ktor.client.darwin) }
        commonTest.dependencies { implementation(libs.kotlin.test); implementation(libs.kotlinx.coroutines.test); implementation(libs.ktor.client.mock) }
    }
}
```
- **Android target setup:** use the Android-KMP library plugin (`com.android.kotlin.multiplatform.library`, DSL `kotlin { android { } }` from AGP 8.12; the earlier `androidLibrary { }` block is deprecated). The older `com.android.library` plus `androidTarget()` combination relies on APIs deprecated in AGP 9 (and Kotlin Gradle plugin 2.5 deprecates `androidTarget` in favour of this plugin), and AGP 9's built-in Kotlin conflicts with `org.jetbrains.kotlin.android` in KMP modules. Facts from the official plugin documentation: there is no KMP *application* plugin (keep the Android app in its own module); the KMP library module has no build types or flavors and no `BuildConfig` (use a generated-constants tool or pass values in); tests use the `androidHostTest` and `androidDeviceTest` source sets, enabled with `withHostTest { }` / `withDeviceTest { }`; Android resources are opt-in. Check the current plugin page for your AGP and Kotlin versions.
- Each platform engine is a separate artifact: OkHttp (or CIO) on Android, Darwin on iOS. Add engines only in the platform source sets.
- Keep the Gradle plugins, Kotlin, and the version catalog in one place; Kotlin's Compose compiler is a Gradle plugin from Kotlin 2.0 on (`android-fundamentals`).

### 3. Platform Differences: Interfaces First, expect/actual Second
```kotlin
// commonMain: an interface with injected implementations (recommended for services)
interface Clock { fun nowMillis(): Long }
class TokenStore(private val storage: KeyValueStorage) { /* shared logic */ }
interface KeyValueStorage { suspend fun get(key: String): String?; suspend fun put(key: String, value: String) }

// commonMain: expect/actual for a small primitive
expect fun platformName(): String

// androidMain
actual fun platformName(): String = "Android ${android.os.Build.VERSION.SDK_INT}"
// iosMain
actual fun platformName(): String = platform.UIKit.UIDevice.currentDevice.systemName
```
- Use `expect/actual` for functions, small classes (with matching signatures) and typealiases. Do not use `expect class` for large services: platform differences leak into every caller and the classes are hard to fake in tests. Implement the interface in `androidMain`/`iosMain` (or in the native app) and inject it.
- Keep each `expect` declaration minimal and next to its documentation; every target must have an `actual`.
- **Order of choice for a platform capability:** an existing multiplatform library; else a platform library used from the native source set; else an interface in common code with implementations wired at the app entry point; and only then a narrow `expect/actual`. Do not duplicate one bridge in `iosX64Main`/`iosArm64Main`/`iosSimulatorArm64Main` (use `iosMain`), keep native or vendor types out of the shared contract, and remember that writing an explicit `dependsOn(...)` turns off the default hierarchy template.

### 4. Networking and Serialization
```kotlin
@Serializable data class UserDto(val id: Long, val name: String)

class UserApi(private val client: HttpClient, private val baseUrl: String) {
    suspend fun user(id: Long): UserDto = client.get("$baseUrl/users/$id").body()
}

fun createClient(engine: HttpClientEngine? = null): HttpClient {
    val config: HttpClientConfig<*>.() -> Unit = {
        install(ContentNegotiation) { json(Json { ignoreUnknownKeys = true }) }
        install(HttpTimeout) { requestTimeoutMillis = 15_000 }
        expectSuccess = true
    }
    return if (engine == null) HttpClient(config) else HttpClient(engine, config)
}
```
- **Recommended:** Ktor client (engine per platform) with `kotlinx.serialization`; apply the `kotlinx-serialization` Gradle plugin. `HttpClient(config)` picks the platform engine from your dependencies; pass a `MockEngine` in tests.
- DTOs (wire models) are `@Serializable`; map to domain models in the data layer. Use `ignoreUnknownKeys` so added server fields do not break older apps. Serializers are generated; do not register them by hand. Do not use Gson or Moshi in common code (they are JVM-only).
- Time: `kotlinx-datetime` (`Instant`, `LocalDate`, `TimeZone`). Do not use `System.currentTimeMillis()` or `java.time` in common code.
- Close or reuse one `HttpClient`; do not create one per request. Never swallow `CancellationException`. Dispatchers: use `Dispatchers.Default` or inject a dispatcher; `Dispatchers.IO` is not declared in common code (only Default, Main and Unconfined are), so inject a dispatcher and provide `Dispatchers.IO` from platform code. Ktor and database libraries are already main-safe.

### 5. Persistence
| Option | Use when |
|---|---|
| **SQLDelight** | SQL-first, mature KMP choice; typed queries generated from `.sq` files; drivers per platform (Android, Native) |
| **Room KMP** (Room 3, `androidx.room3`, per current official docs) | You already use Room on Android and want one DAO model on both platforms; KSP per target, a bundled SQLite driver is recommended; check targets and driver setup in current docs |
| **DataStore** (preferences) | Small settings and flags; KMP supported (Preferences only, no typed DataStore) |
| **multiplatform-settings** | Very simple key-value needs |
- Put the driver or builder behind a factory (`expect/actual` or injected). Test migrations. Keep storage details in the repository; expose `Flow` to state holders. Secrets go in the platform keystore/Keychain via an injected interface, not in settings.

### 6. State and Dependency Injection
- **Shared state holders:** the Jetpack `androidx.lifecycle:lifecycle-viewmodel` is multiplatform in recent releases, so `ViewModel` with `viewModelScope` can live in common code. Expose `StateFlow<UiState>`; actions are functions. This gives Android and Compose Multiplatform the same model as `android-fundamentals`.
- **Dependency injection:** Koin (runtime, simplest in KMP), or kotlin-inject / Metro (compile-time), or manual constructor injection with a small `AppContainer`. Hilt is Android-only and cannot be used in common code. Pick one for the shared module and expose a factory or `startKoin`/container initialiser that each app calls at launch.
- For **Compose Multiplatform** screens, use `collectAsState()` or, where the lifecycle library is available, `collectAsStateWithLifecycle()`; for navigation use a multiplatform navigation library (Navigation Compose for KMP, Voyager, Decompose, Appyx). Choose one and evaluate maturity on iOS.

### 7. iOS Integration
- Kotlin/Native produces a framework (Objective-C header, Swift consumes it). Use `isStatic = true` unless you have a reason; one framework per app (an umbrella module re-exporting feature modules with `export`) avoids duplicate runtimes.
- Xcode builds the framework through Gradle: in the iOS app's Build Phases add a Run Script that runs `./gradlew :shared:embedAndSignAppleFrameworkForXcode` before *Compile Sources*, and set the framework search path from `$(SRCROOT)/../shared/build/xcode-frameworks/$(CONFIGURATION)/$(SDK_NAME)`. Keep Xcode's "User Script Sandboxing" off for that phase. The KMP wizard generates a working project to copy from.
- Distribution as a binary: an XCFramework (`XCFramework()` helper) through SwiftPM binary target or CocoaPods; the Kotlin CocoaPods plugin exists but SPM-based flows are the direction. Check current docs.
- **API shape for Swift:**
  - `suspend` functions become `async throws` functions in Swift; only `CancellationException` and explicitly `@Throws`-annotated exception types propagate as Swift errors, so add `@Throws(CancellationException::class)` or a subclass list, or return a result type instead.
  - `Flow` is not usable from Swift directly: expose a small wrapper (callback with a closing handle) or use a library such as SKIE or KMP-NativeCoroutines, and test the Swift side.
  - Kotlin `enum`, `sealed` and generics are bridged imperfectly: prefer simple data classes, concrete types and `Int`/`Long` carefully (they map to `Int32`/`Int64`).
  - Kotlin/Native has its own memory manager (the modern one is on by default; objects can be shared across threads but still keep UI-state updates on the main thread).
- Kotlin and Swift sides: see `swift-basics` for `async/await`, `@MainActor` and `Sendable`.

### 8. Compose Multiplatform (when UI is shared)
- Choose it when the UI can be near-identical on both platforms and a single team owns it; keep SwiftUI when native feel or deep OS integration matters. See `ui-ux` section 4 for the checklist. iOS support in Compose Multiplatform is stable in recent releases; check the release notes of your version for feature gaps (text input, accessibility, previews, platform widgets).
- Shared resources use the Compose Multiplatform resources library (`Res.string`, `Res.drawable`). Embed in iOS with `ComposeUIViewController` wrapped by `UIViewControllerRepresentable`.
- Use `expect/actual` or interfaces for platform widgets (maps, camera, web views) and embed native views where needed (`AndroidView`, `UIKitView`).

### 9. Testing Shared Code
```kotlin
class UserApiTest {
    @Test fun parsesUser() = runTest {
        val engine = MockEngine { respond("""{"id":1,"name":"Ada","extra":true}""", HttpStatusCode.OK,
            headersOf(HttpHeaders.ContentType, "application/json")) }
        val api = UserApi(createClient(engine), "https://example.test")
        assertEquals("Ada", api.user(1).name)
    }
}
```
- Put logic tests in `commonTest` using `kotlin.test`, `kotlinx-coroutines-test` and Ktor `MockEngine`. They run on every target: `./gradlew :shared:allTests` (JVM/Android unit tests and iOS simulator tests on macOS), or one target, such as `:shared:iosSimulatorArm64Test`. Task names vary with the Android plugin setup: list them with `./gradlew :shared:tasks --all`.
- Platform-specific code gets tests in `androidHostTest` (JVM unit tests under the new Android plugin; `androidUnitTest` under the old one), `androidDeviceTest` and `iosTest`; the native apps keep their own UI tests (see `android-fundamentals`, `ios-fundamentals`). Run iOS tests in CI on macOS runners (see `fundamentals`).

### 10. Adoption, Migration and Pitfalls
1. Start with a leaf module (models plus API client), publish it to both apps, then add persistence and state.
2. Move code into `commonMain` and replace JVM-only APIs (`java.util.*`, Gson, `SimpleDateFormat`, Retrofit) with multiplatform ones.
3. Add CI for both platforms from day one; iOS builds need macOS.
- **Refactor and migration discipline:** change one boundary at a time with a stated scope; do not leave two parallel implementations (remove the old path, or hide it behind a flag with a removal ticket); keep public contracts and callbacks stable and idempotent; phase the work (foundation, adoption, lock-in, cleanup); keep retries bounded; write PR notes with how to roll back.
4. Measure build time and framework size; keep the Gradle configuration cache and build cache enabled.

| Pitfall | Why it hurts | Fix |
|---|---|---|
| JVM-only library in `commonMain` | Fails to compile for iOS | Use a KMP library or move behind an interface |
| Big `expect class` services | Hard to test and evolve | Interface plus injection |
| Exposing `Flow`, generics or exceptions straight to Swift | Poor or unsafe Swift API | Wrapper, SKIE/KMP-NativeCoroutines, `@Throws`, result types |
| Several frameworks each embedding the Kotlin runtime | Large app, type mismatch | One umbrella framework |
| Mismatched Kotlin, AGP, Gradle, Compose and Xcode versions | Confusing build errors | Check compatibility tables when upgrading |
| Sharing UI by default | Non-native feel, hard accessibility | Decide per product (`ui-ux`) |

## Topic Router

- **shared-module architecture / DI** -> `mobile-architecture`; **XCFramework release / CI** -> `mobile-delivery`
- **kotlin**: coroutines, Flow, serialization syntax, null safety -> `kotlin-basics`
- **android**: the Android app, Gradle, Room, WorkManager, Hilt -> `android-fundamentals`
- **ios**: the iOS app, Xcode, SwiftUI, SwiftData -> `ios-fundamentals`
- **swift**: calling Kotlin from Swift, concurrency -> `swift-basics`
- **compose**: Compose Multiplatform UI and state -> `ui-ux`
- **fundamentals**: testing, CI/CD, dependency principles -> `fundamentals`
- **performance**: build time, startup, memory -> `performance`

## References

- Kotlin Multiplatform: https://kotlinlang.org/docs/multiplatform.html
- Project structure and hierarchy: https://kotlinlang.org/docs/multiplatform/multiplatform-hierarchy.html
- expect/actual: https://kotlinlang.org/docs/multiplatform/multiplatform-expect-actual.html
- Swift/Objective-C interop: https://kotlinlang.org/docs/native-objc-interop.html
- Ktor client: https://ktor.io/docs/client-create-multiplatform-application.html
- SQLDelight: https://sqldelight.github.io/sqldelight/
- Compose Multiplatform: https://www.jetbrains.com/compose-multiplatform/
- Compatibility guide: https://kotlinlang.org/docs/multiplatform/multiplatform-compatibility-guide.html
- SKIE: https://skie.touchlab.co/

## Verification Markers
verified-for: ["android", "ios", "compose-multiplatform"]
passes-linter: true
compile-test: partial
reviewed-by: "Mobile-Skills Project"
note: "v2.0.0 replaced v1.0.0, which had invented Gradle tasks, plugin ids and a non-existent serializer registration API. Kotlin snippets in sections 3, 4 and 9 were type-checked on the JVM only (Kotlin 2.1.21 compiler, Ktor 3.6.0, kotlinx.serialization 1.8.1; the ContentNegotiation lines and expect/actual lines were excluded because those artifacts or targets were unavailable); Gradle DSL and Swift/Xcode integration were not run. Library capabilities (Room KMP, lifecycle-viewmodel KMP, Compose iOS status, AGP KMP plugin) come from established guidance and were not re-fetched; confirm against current release notes."

## Token Impact
estimated-tokens: 4587
baseline-without-skill: 2200
