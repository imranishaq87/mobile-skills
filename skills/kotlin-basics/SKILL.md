---
name: kotlin-basics
description: "Kotlin language essentials for Android and KMP: null safety, immutability, data/sealed/value classes, functions and scope functions, collections, coroutines and Flow, generics, Java interop, idioms and pitfalls"
license: "Apache-2.0"
metadata:
  author: "Mobile-Skills Project"
  version: "2.0.0"
  provider: "Mobile-Skills"
  agent_version: "1.0"
---

# Kotlin Basics for Mobile Development

## Core Principle

Write Kotlin that makes illegal states unrepresentable and keeps concurrency structured.

1. **Immutable by default:** `val`, read-only collections (`List`, `Map`), `data class` with `val` properties, `copy()` for changes.
2. **Null safety in the type system:** model absence with `T?`; avoid `!!`.
3. **Model state with types:** `sealed interface` for finite cases, `enum class` for fixed sets, `@JvmInline value class` for typed ids.
4. **Structured concurrency:** every coroutine belongs to a scope that is cancelled by its owner; suspend functions are main-safe.
5. **Common code stays portable:** in KMP `commonMain` use only the Kotlin standard library and multiplatform libraries (`kmp-shared-core`).

The compiler is K2 from Kotlin 2.0, so smart casts and type inference are stronger than in older tutorials. Check the Kotlin release notes for your version before relying on a newer language feature. Framework details live in `android-fundamentals`, `kmp-shared-core`, `ui-ux`. Swift counterpart: `swift-basics`.

## Procedure

### 1. Null Safety
```kotlin
fun lengthOrZero(name: String?): Int = name?.length ?: 0          // safe call + elvis

fun describe(input: Any): String = when (input) {                // smart cast after is-check
    is String -> "text of ${input.length}"
    is Int -> "number $input"
    else -> "other"
}

fun parseAge(text: String): Int {
    val value = text.toIntOrNull() ?: return -1                  // early exit on null
    require(value in 0..150) { "age out of range: $value" }      // throws IllegalArgumentException
    return value
}
```
- Prefer `?.`, `?:`, `let`, `takeIf`, and early `return`/`error(...)`/`checkNotNull(x) { "msg" }` over `!!`. `!!` throws `NullPointerException` and is acceptable only where null is truly impossible and obvious.
- `lateinit var` is for values set before first use (DI, test setup); check with `::field.isInitialized` when unsure. Prefer constructor injection or `by lazy`.
- **Platform types:** values from Java (`String!`) are not null-checked. Annotate Java APIs (`@Nullable`) or declare the Kotlin type as `T?` when in doubt.

### 2. Classes for Data and State
```kotlin
data class User(val id: UserId, val name: String, val email: String? = null)

@JvmInline value class UserId(val value: Long)                   // type safety without allocation (in most uses)

sealed interface LoadState<out T> {
    data object Loading : LoadState<Nothing>
    data class Content<T>(val value: T) : LoadState<T>
    data class Failure(val message: String) : LoadState<Nothing>
}

fun <T> LoadState<T>.label(): String = when (this) {             // exhaustive: no else needed
    LoadState.Loading -> "loading"
    is LoadState.Content -> "ready"
    is LoadState.Failure -> "error: $message"
}

enum class Theme { Light, Dark, System }
```
- `data class`: generated `equals`, `hashCode`, `toString`, `copy`, `componentN`. Only primary-constructor properties take part in equality; keep properties `val`, and do not put mutable collections or arrays in them (arrays use identity equality).
- Use `sealed interface` or `sealed class` for UI states, results and events; `when` over it must be exhaustive, so adding a case produces a compile error where it is unhandled. Use `data object` for stateless cases.
- Standard `kotlin.Result<T>` exists but is awkward as a return type in public APIs; a small sealed type (as above) is clearer and works across KMP and Swift.
- Interfaces for contracts, composition and delegation (`class A(b: B) : B by b`) over deep inheritance. Classes and members are `final` by default; mark `open` deliberately. Use `object` for singletons only when they hold no mutable shared state; prefer DI.
- Visibility: `public` default, `internal` for module-private, `private` for file/class. In library and KMP modules default to `internal`.

### 3. Functions, Lambdas and Scope Functions
```kotlin
fun greet(name: String, formal: Boolean = false): String =       // default and named arguments
    if (formal) "Good day, $name." else "Hello, $name!"

inline fun <T> measured(label: String, block: () -> T): T {      // inline removes lambda allocation
    val start = System.nanoTime()
    try { return block() } finally { println("$label took ${(System.nanoTime() - start) / 1_000_000} ms") }
}

fun String.isBlankOrDash(): Boolean = isBlank() || this == "-"   // extension function (resolved statically)

val user = User(UserId(1), "Ada").run { copy(name = name.uppercase()) }
```
| Function | Receiver is | Returns | Typical use |
|---|---|---|---|
| `let` | `it` | lambda result | null handling: `x?.let { use(it) }` |
| `run` | `this` | lambda result | compute from an object |
| `apply` | `this` | the object | configure an object |
| `also` | `it` | the object | side effects (logging) |
| `with(x)` | `this` | lambda result | several calls on one object |
- Use scope functions sparingly; nested ones hurt readability. `use { }` closes `Closeable`/`AutoCloseable` resources.
- Extensions cannot access private members and are not virtual. Use them for helpers, not to hide business logic.
- `System.nanoTime()` is JVM-only: in common code use `kotlin.time` (`measureTime { }`, `TimeSource.Monotonic`).
- Prefer trailing lambdas and function references (`::name`) for readable pipelines.

### 4. Collections and Sequences
```kotlin
val names = users.filter { it.email != null }.map { it.name }.sorted()
val byDomain: Map<String, List<User>> = users.groupBy { it.email?.substringAfter('@').orEmpty() }
val total = orders.sumOf { it.cents }                            // avoids manual reduce
val lazySeq = generateSequence(1) { it + 1 }.map { it * 2 }.take(5).toList()   // [2, 4, 6, 8, 10]
```
- `List`, `Set`, `Map` are read-only views; use `MutableList`/`mutableListOf` locally and expose read-only types. Prefer `buildList { }` for construction.
- Collection operators allocate an intermediate list per step; for large inputs or long chains use `asSequence()` (lazy) and finish with `toList()`.
- `first()` throws on empty; use `firstOrNull()`. `associateBy { it.id }` builds lookup maps. `1..5`, `0 until n`, `n downTo 0`, `step` for ranges; `in` for membership.
- Strings: templates `"$x ${x.y}"`, `buildString { }`, raw strings `"""..."""`. `trimIndent()` for multi-line text.

### 5. Coroutines and Flow
```kotlin
class UserRepository(private val api: Api, private val io: CoroutineDispatcher = Dispatchers.Default) {
    suspend fun load(id: Long): User = withContext(io) { api.fetch(id) }     // main-safe suspend function

    suspend fun loadBoth(a: Long, b: Long): Pair<User, User> = coroutineScope {
        val first = async { load(a) }                                         // parallel, structured
        val second = async { load(b) }
        first.await() to second.await()
    }
}

fun ticker(periodMs: Long): Flow<Int> = flow {                   // cold flow: runs per collector
    var n = 0
    while (true) { emit(n++); delay(periodMs) }
}

class CounterModel(scope: CoroutineScope) {
    private val _state = MutableStateFlow(0)
    val state: StateFlow<Int> = _state.asStateFlow()             // hot, always has a value, conflates
    init { scope.launch { ticker(1000).take(3).collect { n -> _state.update { it + n } } } }
}
```
- **Scopes:** Android `viewModelScope` / `lifecycleScope` (cancelled for you), `coroutineScope { }` for parallel decomposition, an app or injected scope for work that outlives screens. Avoid `GlobalScope`. A scope you create and own must be cancelled.
- **Dispatchers:** `Main` for UI, `Default` for CPU work, `IO` for blocking IO (JVM and Android; not available in `commonMain` on all versions, so inject a dispatcher). Make suspend functions main-safe with `withContext`; callers should not need to know.
- **Cancellation:** cooperative. Long loops must call `ensureActive()` or suspend. Never swallow `CancellationException`: when you catch `Exception` re-throw it (`catch (e: CancellationException) { throw e }`), or catch specific types. `runCatching` catches it too, so avoid it around suspend calls.
- `launch` = fire and forget (exceptions propagate to the scope); `async/await` = a result. Uncaught exceptions in a child cancel the siblings (use `supervisorScope` when children must be independent).
- **Flow:** cold `Flow` (`flow { }`, `map`, `filter`, `catch`, `onEach`, `flowOn(dispatcher)` changes the upstream context); `StateFlow` for UI state (current value, `update { }` is atomic); `SharedFlow` for events that may be dropped (replay 0); use a buffered `Channel` with `receiveAsFlow()` for effects that must not be lost; for UI messages prefer state the UI clears after showing (`mobile-architecture`). Convert with `stateIn(scope, SharingStarted.WhileSubscribed(5_000), initial)`. Collect in UI with lifecycle awareness (`android-fundamentals`). Never use `Flow` transformations to run blocking code on the main thread.
- Prefer a `Flow` from the database (single source of truth) and `suspend` for one-shot calls. Bridging callbacks: `callbackFlow { ... awaitClose { } }` and `suspendCancellableCoroutine`.
- **Testing:** `runTest` from `kotlinx-coroutines-test`, inject dispatchers, Turbine for Flow assertions (`fundamentals`).

### 6. Generics, Delegation and Idioms
- Variance: `out T` for producers (`List<out E>`), `in T` for consumers; `reified` type parameters in `inline` functions (`inline fun <reified T> parse(json: String): T`).
- Property delegates: `by lazy { }` (thread-safe by default), `Delegates.observable`, `by viewModels()` (Android), `by remember` (Compose, `ui-ux`).
- `object` expressions, `companion object` for factories and constants (`const val` for compile-time constants), top-level functions instead of static utility classes.
- Prefer `when` over chains of `if`; expression bodies for short functions; named arguments for booleans; `check`/`require` for preconditions.
- Operators: `==` is structural equality (`equals`), `===` is identity.

### 7. Java and Platform Interop
- Calling Java: nullability of platform types, SAM conversion for Java interfaces, `@Throws` is only needed when exposing to Swift or Java callers that must handle checked exceptions.
- Exposing Kotlin to Java: `@JvmStatic`, `@JvmField`, `@JvmOverloads` (default parameters), `@JvmName` (rename), `const val`.
- Exposing Kotlin to Swift (KMP): keep public APIs simple (data classes, interfaces, `suspend` and wrapped `Flow`), annotate suspend functions that can throw with `@Throws(CancellationException::class)`, and see `kmp-shared-core` section 7 for the Swift API shape.
- Serialization: `kotlinx.serialization` with `@Serializable` (plugin required), not Gson in shared code. Annotation processing: use KSP (`ksp(...)`) instead of kapt for new code (Room, Hilt, Moshi codegen); `android-fundamentals`.

### 8. Common Pitfalls
| Pitfall | Why | Fix |
|---|---|---|
| `!!` everywhere | runtime NPE | `?:`, `requireNotNull`, redesign nullability |
| Mutable state in `data class` or shared lists | unexpected equality and races | `val`, immutable collections, `copy()` |
| Launching in `GlobalScope` or an uncancelled custom scope | leaks, work after the screen is gone | structured scopes |
| Catching `Exception` in a suspend function | swallows cancellation | rethrow `CancellationException` |
| Blocking calls in coroutines (`Thread.sleep`, blocking IO on `Main`) | freezes UI | `delay`, `withContext(Dispatchers.IO)` |
| Chaining many collection operators on huge lists | intermediate allocations | `asSequence()` |
| `lateinit` for values that may never be set | `UninitializedPropertyAccessException` | nullable or constructor param |
| Storing a `Flow` collected without lifecycle in UI | collects in background | `collectAsStateWithLifecycle` / `repeatOnLifecycle` |
| JVM-only API in KMP common code | iOS build fails | multiplatform library or interface |

## Topic Router

- **android**: Android lifecycle, ViewModel, Room, WorkManager -> `android-fundamentals`
- **kmp**: shared code, expect/actual, Kotlin/Native -> `kmp-shared-core`
- **swift**: the Swift side of interop and concurrency -> `swift-basics`
- **ui**: Compose state and UI code -> `ui-ux`
- **performance**: coroutine and allocation costs, profiling -> `performance`
- **fundamentals**: testing, CI, code review -> `fundamentals`

## References

- Kotlin docs: https://kotlinlang.org/docs/home.html
- Null safety: https://kotlinlang.org/docs/null-safety.html
- Sealed classes and interfaces: https://kotlinlang.org/docs/sealed-classes.html
- Coroutines guide: https://kotlinlang.org/docs/coroutines-guide.html
- Flow, StateFlow, SharedFlow: https://kotlinlang.org/docs/flow.html
- Android Kotlin coroutines best practices: https://developer.android.com/kotlin/coroutines/coroutines-best-practices
- Kotlin coding conventions: https://kotlinlang.org/docs/coding-conventions.html

## Verification Markers
verified-for: ["android", "kmp"]
passes-linter: true
compile-test: partial
reviewed-by: "Mobile-Skills Project"
note: "v2.0.0 replaced v1.0.0, which had non-existent APIs (requireNotNull as an extension, coroutineScope(Dispatchers.IO), viewModelScope as a delegate), uncompilable generics and a bogus reference URL. Snippets in sections 1 to 5 were type-checked on the JVM with the Kotlin 2.1.21 compiler and kotlinx-coroutines 1.10.2 (supporting stubs added); not run. Version-dependent statements were not re-fetched."

## Token Impact
estimated-tokens: 3478
baseline-without-skill: 1700
