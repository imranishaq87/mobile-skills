---
name: mobile-architecture
description: "App structure decisions for Android, native iOS and Kotlin Multiplatform: MVVM vs MVI vs reducers, state and one-off effects, layers, modularisation, dependency injection and scopes, concurrency ownership, offline-first sync, KMP boundaries, feature flags"
license: "Apache-2.0"
metadata:
  author: "Mobile-Skills Project"
  version: "1.0.0"
  provider: "Mobile-Skills"
  agent_version: "1.0"
---

# Mobile Architecture

## Core Principle

Follow the architecture the app already has; change it only for a stated, measurable benefit.

1. **Read first.** Inspect an existing feature (module, state pattern, error model, tests) before proposing structure. Do not introduce a second pattern beside the first (`fundamentals` §2 has the feature recipe).
2. **Two layers are the minimum:** UI (elements plus state holders) and data (repositories). Add a domain layer only for complex or shared logic.
3. **State flows down, actions flow up** (unidirectional data flow). One source of truth per piece of data; the UI never reads a data source directly.
4. **Every type owns its concurrency policy:** whoever does blocking work makes it main-safe; callers need not care.
5. **Choose per feature, not per team slogan.** Record the decision and its trade-off in the PR.

Syntax and API shape live in `android-fundamentals`, `ios-fundamentals`, `kmp-shared-core`, `kotlin-basics`, `swift-basics`. This skill answers *which structure*, not *which function*.

## Procedure

### 1. Choose the Presentation Pattern
| Situation | Default | Move to a reducer (MVI) when |
|---|---|---|
| Android or KMP screen | ViewModel exposing one `StateFlow<UiState>`; actions are functions | you need a deterministic transition log, replay, or reducer-level tests on complex flows |
| iOS (iOS 17+) | `@Observable @MainActor` model owned with `@State`, shared with `.environment` | the team wants exhaustive reducer tests and accepts a third-party dependency (for example TCA) |
| Reusable UI element logic | plain state holder class, not a ViewModel | never |

- MVVM with a single `UiState` and actions as methods already is unidirectional flow. MVI adds typed intents, a pure `(state, intent) -> state` function and effects as separate output. It buys reproducibility and logging and costs boilerplate and action-type growth; it is overkill for simple load/success/error screens. Do not mix both in one feature.
```kotlin
sealed interface Intent { data object Load : Intent; data class Loaded(val items: List<String>) : Intent; data class Failed(val msg: String) : Intent }
sealed interface State { data object Loading : State; data class Content(val items: List<String>) : State; data class Error(val msg: String) : State }
fun reduce(s: State, i: Intent): State = when (i) {
    Intent.Load -> State.Loading
    is Intent.Loaded -> State.Content(i.items)
    is Intent.Failed -> State.Error(i.msg)
}
```
- A ViewModel lives at screen or destination level only. Do not pass it to child composables (pass state and lambdas); a state holder may depend only on holders with equal or shorter lifetime; no `Context` or `AndroidViewModel` in a ViewModel. Do not launch coroutines in `init` (use `stateIn` or an idempotent `initialize()`); requests longer than a few seconds belong in WorkManager, not `viewModelScope`.
- Third-party iOS and KMP frameworks (TCA, swift-dependencies, Orbit, MVIKotlin) are options with their own maturity and upgrade cost: check the project's current README before recommending one.

### 2. State and One-off Effects
- **State is, events happen.** Every action a ViewModel takes should end as a state update. Android's guidance is to not send events from the ViewModel to the UI: reduce them to state and have the UI report consumption.
```kotlin
data class NewsUiState(val items: List<String> = emptyList(), val userMessage: String? = null)

class NewsViewModel(private val refreshOp: suspend () -> Unit) : ViewModel() {
    private val _ui = MutableStateFlow(NewsUiState())
    val ui: StateFlow<NewsUiState> = _ui.asStateFlow()

    fun refresh() = viewModelScope.launch {
        try { refreshOp() }
        catch (e: CancellationException) { throw e }
        catch (e: java.io.IOException) { _ui.update { it.copy(userMessage = "Offline") } }
    }
    fun messageShown() = _ui.update { it.copy(userMessage = null) }     // UI calls this after showing it
}
```
- Navigation: a tap handled in the UI navigates directly. If the ViewModel decides (after validation), expose state (`isSignedIn`) and let the UI navigate once the lifecycle is started, with a local "already navigated" flag if the screen stays on the back stack. Use `dropUnlessResumed` against double taps.
- Test: "if the screen is recreated, should this still show?" If not, it is probably a misplaced effect. `Channel`/`SharedFlow` event streams can lose events when the producer outlives the consumer; use them only when the team accepts that, and say so.
- iOS: derive alerts, sheets and navigation from model state (`@State` path, `.sheet(item:)`) rather than callbacks.
- Choose `StateFlow` with `SharingStarted.WhileSubscribed(5_000)` for streams shown only while visible; `Lazily` if the pipeline must keep running on the back stack. Shape `UiState` as a sealed type when states are exclusive (`ui-ux` §2, `kotlin-basics` `LoadState`).

### 3. Layers and the Domain Layer
- Repositories exist even with one data source. They expose data (as `Flow` for streams, `suspend` for one-shots), centralise changes, resolve conflicts between sources and hold business rules; a data source wraps exactly one source and stays dumb.
- Add use cases only when logic is complex or reused by several ViewModels. Each has one responsibility, no mutable state and no own lifecycle, and is main-safe. Do not route every call through one. Android's "domain layer" is not Clean Architecture's: do not import its full vocabulary.
- Models per layer: map network and database models to UI-facing types at the data boundary in large apps; small apps may share one model.

### 4. Modularisation
- Modularise for a stated benefit (build time, ownership, enforced visibility, reuse, on-demand delivery). Too fine means configuration overhead; too coarse is a mini-monolith. A module has a one-sentence purpose.
| Choice | Use when |
|---|---|
| Single module (packages for layers) | one small team, fast builds |
| By layer (`ui`, `data`, `domain`) | small team, want boundaries cheaply |
| By feature (`feature:x`, `data:y`, `core:z`, `app`) | several teams, slow builds, independent ownership |
- Dependencies point downward: `app` -> `feature` -> `data`/`core`. Features do not depend on each other (talk through navigation or shared contracts). No cycles. Keep `core`/`common` small and cohesive, not a dumping ground. Expose little: `internal`, Gradle `implementation`, minimal `api`; data modules hide their data sources.
- Prefer the lightest module type: a plain Kotlin or KMP library over an Android library when no Android API is needed.
- iOS: local Swift packages per feature with an explicit public contract and `internal` by default are the usual approach; no official Apple guide was verified, so follow the SwiftPM documentation.
- Build wiring (convention plugins, build speed): `mobile-delivery`.

### 5. Dependency Injection
- Constructor injection first; the container only assembles the graph. Do not use the container as a service locator inside business logic. Inject interfaces and dispatchers. One DI approach per module graph.
| Platform | Options | Notes |
|---|---|---|
| Android | Hilt (default for large apps), Koin, Metro, kotlin-inject, manual DI | Hilt is unscoped by default: add `@Singleton`, `@ViewModelScoped` and so on only for shared mutable state, synchronisation, or measured cost; a binding's scope must match its component |
| iOS | initialiser injection of protocols; `.environment` for app-wide models; swift-dependencies (option) | test by passing fakes |
| KMP common code | Koin, kotlin-inject, Metro (Hilt is Android-only) | platform bindings behind interfaces; start the container in the app module; Swift cannot call reified `get<T>()`, so wrap lookups in a Kotlin helper |
- Never leak `Activity` or `Context` into a longer-lived object. Fakes in tests replace bindings; qualify every variant of a type with multiple bindings.

### 6. Concurrency Architecture
- Inject dispatchers; no hard-coded `Dispatchers.*` and no `GlobalScope`. Data and business layers expose `suspend` and `Flow`; the ViewModel starts coroutines.
- Work that must outlive the screen runs in an injected app-level scope and the caller waits for it; deferrable work goes to WorkManager (or BGTaskScheduler on iOS).
```kotlin
class ArticleRepository(
    private val source: suspend (String) -> Unit,
    private val externalScope: CoroutineScope,      // app-level, injected
    private val io: CoroutineDispatcher,
) {
    suspend fun bookmark(id: String) { externalScope.launch(io) { source(id) }.join() }   // survives screen exit
}
```
- Parallel work: `coroutineScope { async }`; `supervisorScope` when children are independent. Cancellation is cooperative: never swallow `CancellationException`; catch specific exceptions.
- Swift mapping: UI models and view models `@MainActor`; repositories and network clients non-isolated `Sendable` types; shared mutable caches as actors; re-check state after every `await`. Details and diagnostics: `swift-basics` §6.
```swift
protocol TaskRepository: Sendable { func load() async throws -> [String] }

@Observable @MainActor
final class TasksModel {
    private(set) var items: [String] = []
    private(set) var message: String?
    private let repo: any TaskRepository
    init(repo: any TaskRepository) { self.repo = repo }
    func load() async { do { items = try await repo.load() } catch { message = "Could not load" } }
}
```

### 7. Offline-first, Sync and Conflicts
- Offline-first means at least one local source is the exclusive source of truth, reads are observable, and UI and domain never touch the network. Network and entity models stay inside the data layer.
| Data type | Write strategy |
|---|---|
| payments and similar | online only, with clear failure |
| analytics, loss tolerable | queued, fire and forget |
| critical user data | write locally first, queue the sync, retry with backoff (WorkManager / BGTaskScheduler) |
- Sync mode: pull (simple, data-hungry), push (needs notifications and versioning, works offline), or hybrid. Decide the conflict policy explicitly; last-write-wins with timestamps needs a server authority. Give queued writes an idempotency key so retries are safe.
- **Retry and error policy** (decide it once, in the data layer, not per screen):

| Failure | Retry automatically? | Notes |
|---|---|---|
| No connectivity, timeout, connection reset | yes, with exponential backoff and jitter, bounded attempts and total time | queue the write; show offline state, not an error dialog. For `POST`/`PATCH`, a timeout or reset may mean the first attempt succeeded: retry only with an idempotency key (below) |
| `503`, `429`, other server overload | yes, honouring `Retry-After` (seconds or an HTTP date) when present | back off for the stated time, not your own schedule; RFC 9110 defines the header for `503` and `3xx`, and servers often send it with `429` as well |
| `408` | yes | |
| Other `4xx` (validation, auth, not found, conflict) | no | retrying cannot change the answer; surface it, or refresh credentials once for `401` |
| `5xx` that is not overload | limited | a stuck server stays stuck; cap attempts |
| Parse or mapping error | no | it is a bug: report it, keep the last good data |

  Scheduling mechanics for queued retries: `android-fundamentals` section 5 and `ios-fundamentals` section 6. Method decides whether a blind retry is safe: per HTTP semantics (RFC 9110, section 9.2.2) `PUT`, `DELETE` and the safe methods (`GET`, `HEAD`, `OPTIONS`) are idempotent, `POST` is not, and `PATCH` is not defined as idempotent; a client should not automatically retry a non-idempotent request unless it can tell the request is safe to repeat or that the first attempt was never applied. A retried `POST` can create a duplicate, because the first request may have succeeded and only the response was lost. For such writes generate one key per user intent when the action is queued, store it with the queued write, and send the same key on every retry. The `Idempotency-Key` header is still an IETF Internet-Draft, not a standard, so use the header or field name and the retention rules your backend defines. Never regenerate the key per attempt.
- In KMP, put the repository contract (observe, refresh, write queue) in common and the platform schedulers behind interfaces. Persistence APIs: `android-fundamentals` §4, `ios-fundamentals` §4, `kmp-shared-core` §5.

### 8. KMP Architecture
- Share domain models, rules, API client, repositories, database logic and state holders; keep platform UI (unless Compose Multiplatform), permissions, notifications, scheduling and OS integration native. Order of choice for a platform capability: library, platform library, interface wired at the entry point, then narrow `expect/actual`.
- AndroidX `ViewModel` supports KMP: keep it in `commonMain` free of platform types such as `Application`, export it from the iOS framework, and give SwiftUI a store-owner object tied to the view's lifetime. Flows need SKIE or a Flow bridge in Swift. Check the current Lifecycle release notes for which artifacts to use. Interop mechanics: `kmp-shared-core` §7.
- App modules (`androidApp`, `iosApp`) own DI start-up and navigation. Common code holds no `Context`. Split a growing monolithic `shared` module by feature or layer.
- Sharing UI with Compose Multiplatform is a product decision, not an architecture default (`ui-ux`).

### 9. Feature Flags
- Read each flag at one seam (an injected `FeatureFlags` interface), never scattered `if`s. Compile in a safe default, cache the last-known remote value, and make the app work when the fetch fails.
```kotlin
interface FeatureFlags { fun isEnabled(flag: Flag): Boolean }
enum class Flag(val default: Boolean) { NewCheckout(false) }
```
- Every flag has an owner and a removal date; test both states; delete after rollout. No long-lived parallel implementations. Flags are visible and tamperable on the device, so never gate protected data on one. Pair the flag-off switch with a staged rollout (`mobile-delivery`).

### 10. Anti-patterns
| Anti-pattern | Fix |
|---|---|
| State or data held in Activity, Fragment or Service | state holder plus repository |
| ViewModel emits events through `Channel`/`SharedFlow` by default | state plus consume callback |
| ViewModel passed into child UI or holding `Context` | state and lambdas |
| UI or ViewModel reads a data source directly | go through a repository |
| Use case for every pass-through call | use cases only for reused or complex logic |
| Everything `@Singleton` | unscoped by default |
| Feature depends on feature; cyclic modules; `common` dumping ground | contracts through `app`/navigation; split core |
| MVVM and MVI mixed in one feature | one pattern per feature |
| Network or entity model reaches the UI | map at the data boundary |
| Hard-coded dispatchers, `GlobalScope` | inject dispatcher or external scope |
| Last-write-wins with no server authority; retried writes without idempotency | explicit conflict policy |
| Android types in KMP common code | interface plus platform module |

## Topic Router

- **Compose/SwiftUI layout, tokens, components** -> `ui-ux` / `design-systems`
- **Room, DataStore, SwiftData, SQLDelight APIs and migrations** -> `android-fundamentals` §4, `ios-fundamentals` §4, `kmp-shared-core` §5
- **Coroutines, Flow, Swift concurrency syntax and diagnostics** -> `kotlin-basics` / `swift-basics`
- **Gradle or Xcode build speed, CI, signing, releases** -> `mobile-delivery`
- **Test strategy, fakes, review checklist** -> `fundamentals`
- **Kotlin/Swift interop mechanics** -> `kmp-shared-core` §7

## References

- Android architecture: https://developer.android.com/topic/architecture, recommendations: https://developer.android.com/topic/architecture/recommendations
- UI events and state production: https://developer.android.com/topic/architecture/ui-layer/events, https://developer.android.com/topic/architecture/ui-layer/state-production
- Domain layer: https://developer.android.com/topic/architecture/domain-layer
- Modularization: https://developer.android.com/topic/modularization
- Offline-first: https://developer.android.com/topic/architecture/data-layer/offline-first
- Hilt: https://developer.android.com/training/dependency-injection/hilt-android
- Coroutines best practices: https://developer.android.com/kotlin/coroutines/coroutines-best-practices
- KMP ViewModel: https://developer.android.com/kotlin/multiplatform/viewmodel
- Sharing code in KMP: https://kotlinlang.org/docs/multiplatform/multiplatform-share-on-platforms.html
- SwiftUI model data: https://developer.apple.com/documentation/swiftui/managing-model-data-in-your-app

## Verification Markers
verified-for: ["android", "ios", "kmp"]
passes-linter: true
compile-test: partial
reviewed-by: "Mobile-Skills Project"
note: "v1.0.0. Android guidance (events as state, layers, DI scopes, coroutines, offline-first, KMP ViewModel) checked against developer.android.com on 2026-12-22. Not verified against official pages: iOS modularisation and offline sync, iOS handling of one-off effects, SwiftData concurrency, feature-flag lifecycle (own judgement plus an Apache-2.0 source), MVI library maturity. Pattern ideas re-derived from Apache-2.0 kotlin-kmp-claude-agent-skills (Mariano Miani); no text copied."
enrichment-note: "enrichment 2026-12 (re-verified): idempotent methods, the non-retry rule and Retry-After read in RFC 9110 sections 9.2.2 and 10.2.3, and 408 in 15.5.9. Idempotency-Key was an active Internet-Draft (revision 09) when checked. The retry table is a recommendation, not a standard."

## Token Impact
estimated-tokens: 4540
baseline-without-skill: 2000
