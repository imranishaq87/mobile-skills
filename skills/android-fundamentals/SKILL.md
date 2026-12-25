---
name: android-fundamentals
description: "Modern Android engineering basics: platform components, lifecycle, Compose app architecture, ViewModel and state, navigation, Room, WorkManager, permissions, networking, dependency injection, Gradle and testing"
license: "Apache-2.0"
metadata:
  author: "Mobile-Skills Project"
  version: "2.0.0"
  provider: "Mobile-Skills"
  agent_version: "1.0"
---

# Android Fundamentals

## Core Principle

Build Android apps the way current Android guidance recommends, and say when a choice is a preference rather than a rule.

1. **Kotlin + Jetpack Compose + a single-Activity app** for new UI. The View system is an alternative for existing code or when a needed widget has no Compose equivalent.
2. **Layered architecture with unidirectional data flow:** UI (composables + `ViewModel`) -> optional domain (use cases) -> data (repositories over local and remote data sources). State flows down, events flow up.
3. **Single source of truth:** usually the local database; the network refreshes it.
4. **Respect the lifecycle:** the process can be killed, the configuration can change, work must survive both.
5. **Pin versions in one place** (version catalog); never copy version numbers from an example. Take the latest stable from the official release notes.

Other skills: Compose UI, accessibility, adaptive layout -> `ui-ux`. Kotlin language and coroutines -> `kotlin-basics`. Profiling and jank -> `performance`. General testing, debugging, CI/CD and dependency principles -> `fundamentals`. Shared code -> `kmp-shared-core`.

## Procedure

### 1. Platform and Lifecycle
- **Process model:** one process per app by default; the system may kill a background process at any time. Process death restores the Activity with its saved state, not your objects.
- **Activity:** UI host. Lifecycle `onCreate -> onStart -> onResume -> onPause -> onStop -> onDestroy`. Rotation, dark-mode change and window resize recreate it unless handled. Keep UI state in a `ViewModel` (survives configuration change) and in `SavedStateHandle` / `rememberSaveable` (survives process death). Declare `android:exported` on every component with an intent filter.
- **Service:** work without UI. A *foreground service* needs a notification and a declared `foregroundServiceType` (required on Android 14+); start it only for user-visible ongoing work (media, navigation, active transfer). Background execution limits apply: prefer WorkManager.
- **BroadcastReceiver:** short, event-driven; no long work in `onReceive`. Most implicit broadcasts cannot be declared in the manifest; register in code and unregister, passing `RECEIVER_NOT_EXPORTED` unless other apps must send to it (Android 13+).
- **ContentProvider:** shares data across apps. To share a file use `FileProvider`; write a custom provider only when you must expose structured data.
- **Application class:** optional; keep `onCreate` light (startup cost, see `performance`); do not use it as a global bag of singletons, use dependency injection.
- Prefer `Lifecycle`-aware APIs (`repeatOnLifecycle`, `collectAsStateWithLifecycle`, `LifecycleEventObserver`) over overriding callbacks.
- **What survives what** (per the saved-state documentation):

| Where the state lives | Configuration change | Process death | User dismissal (swipe from Recents, force stop, `finish()`) |
|---|---|---|---|
| `remember`, plain fields | lost | lost | lost |
| `ViewModel` fields | kept | lost | lost |
| `SavedStateHandle`, `rememberSaveable` | kept | kept | lost (by design) |
| Room, DataStore, files | kept | kept | kept |

  Decide per item: small, cheap and annoying to lose (selected tab, filter, scroll key, a screen's entity id, draft text) goes in saved state; anything that must never be lost (an order being composed, a long form) is written to local storage as the user changes it. Store ids and primitives, not object graphs or bitmaps: the documentation advises minimal data, and saving runs on the main thread, so big state costs frames. After process death the ViewModel is rebuilt from the saved ids, so reload everything else from the source of truth.
- **Test process death, do not assume it** (bug triage order: `fundamentals` section 4). The platform kills background processes at any time and only a test shows what your app forgets. Common manual routine (not from the pages checked here, verify on your device): enable Developer options "Don't keep activities" for a fast Activity-recreation check; for real process death put the app in the background and run `adb shell am kill <package>`, then reopen it from Recents and walk the main journeys (restored screen, back stack, filters, draft text, an in-flight request). Automated: `ActivityScenario.recreate()` covers configuration change; process death needs a device or emulator script. Typical failures: state kept only in a ViewModel or a singleton, a screen that needs an object passed in memory instead of an id, and `rememberSaveable` of a type that cannot be put in a `Bundle`.

### 2. Architecture, ViewModel and State
```kotlin
data class TasksUiState(val loading: Boolean = true, val tasks: List<Task> = emptyList(), val error: String? = null)

@HiltViewModel
class TasksViewModel @Inject constructor(private val repo: TaskRepository) : ViewModel() {
    val uiState: StateFlow<TasksUiState> = repo.tasks                       // Flow<List<Task>> from Room
        .map { TasksUiState(loading = false, tasks = it) }
        .catch { emit(TasksUiState(loading = false, error = it.message)) }
        .stateIn(viewModelScope, SharingStarted.WhileSubscribed(5_000), TasksUiState())

    fun onToggle(id: Long) { viewModelScope.launch { repo.toggle(id) } }
}

@Composable
fun TasksRoute(vm: TasksViewModel = hiltViewModel()) {
    val state by vm.uiState.collectAsStateWithLifecycle()
    TasksScreen(state, onToggle = vm::onToggle)            // stateless screen, see ui-ux
}
```
- One immutable `UiState` per screen, exposed as `StateFlow`; user actions are functions on the ViewModel. Shape `UiState` around what the screen shows: a `sealed interface` (loading, content, error) when states are exclusive (see `LoadState` in `kotlin-basics`), flags only for combinable facts such as `content` plus `refreshing`; avoid contradictory combinations (`loading` and `error` and content at once).
- **One-off effects** (snackbar, navigation) are actions, not facts. Android's guidance is to not send events from the ViewModel to the UI: handle them in the ViewModel and reduce them to a state update (a nullable `userMessage` in `UiState` that the UI shows, then clears by calling `messageShown()`); navigation decided by the ViewModel is exposed as state the UI acts on once. `Channel`/`SharedFlow` event streams can lose events when the producer outlives the consumer, so use them only when dropping is acceptable. Review rule: a non-boolean `UiState` field that describes an action rather than a fact needs a consume step. Full treatment: `mobile-architecture`.
- `SharingStarted.WhileSubscribed(5_000)` keeps upstream work alive across rotation but stops it in the background. Collect with `collectAsStateWithLifecycle()` (Compose) or `repeatOnLifecycle(STARTED)` (Views); plain `collect` in `lifecycleScope` keeps running in the background.
- ViewModels must not hold `Context`, Views or composable state. Use `AndroidViewModel` only if you need the application context. Pass screen arguments through `SavedStateHandle`.
- `LiveData` is the older alternative; use it only in existing code. Add a domain layer only when logic is reused by several ViewModels or is complex.
- Dispatchers: inject them (`CoroutineDispatcher`) so tests can replace them; Room, Retrofit and DataStore suspend functions are main-safe.

### 3. Navigation and Deep Links
- **Recommended:** Navigation Compose with type-safe routes: `@Serializable` route classes or objects, `composable<Route> { entry -> val args = entry.toRoute<Route>() }`, `navController.navigate(Route(...))`. Needs the Kotlin serialization plugin. **Navigation 3** (`androidx.navigation3`; also runs on Compose Multiplatform through JetBrains' artifacts) is the newer Compose-first library and is stable per the official release page: you own the back stack as a list of typed keys and `NavDisplay` renders it, with scenes for adaptive multi-pane layouts. Prefer it for new Compose projects after reading its current documentation; the Navigation Compose routes above remain valid for existing apps and for KMP code that already uses them.
- **Navigation rules (either library):** one owner of navigation state; screens emit events (`onItemClick(id)`), they are not handed a `NavController`; pass ids, not objects; set `popUpTo`/`saveState`/`restoreState`/`launchSingleTop` explicitly for bottom bars; drive conditional flows (sign-in) from state, not scattered guards; keep destinations testable in isolation.
- One `NavHost` in the single Activity; one back stack per bottom-bar destination (`saveState`/`restoreState` with `launchSingleTop`). Pass ids, not objects, between screens; load data in the destination's ViewModel.
- **Deep links:** declare `<intent-filter>` (`VIEW`, `DEFAULT`, `BROWSABLE`, data scheme and host) on the Activity and `deepLinks = listOf(navDeepLink<Route>(basePath = "https://example.com/item"))` on the destination. Use verified App Links (`android:autoVerify="true"` plus `assetlinks.json`) for https links; custom schemes are unverified and any app can claim them. Treat deep-link arguments as untrusted input.
- **Deep link checklist:** a custom scheme is unverified; a plain web link opens a chooser; a **verified App Link** opens your app directly. Verification needs `assetlinks.json` served over HTTPS on every host (and subdomain) in the intent filters, with no redirects and content type `application/json`, listing your package and signing certificate fingerprints (with Play App Signing, use the app-signing key's fingerprint). Keep manifest filters narrow. Test with `adb shell am start -a android.intent.action.VIEW -d "https://example.com/item/1" <package>` and check verification with `adb shell pm get-app-links <package>`; cover the app-installed and not-installed cases. Android handles verification and dispatch; shared code should only interpret the resulting route.
- Views alternative: Navigation component with `NavHostFragment` and Safe Args.

### 4. Room and Local Persistence
```kotlin
@Entity(tableName = "tasks") data class TaskEntity(@PrimaryKey(autoGenerate = true) val id: Long = 0, val title: String, val done: Boolean)

@Dao interface TaskDao {
    @Query("SELECT * FROM tasks ORDER BY id DESC") fun observeAll(): Flow<List<TaskEntity>>
    @Upsert suspend fun upsert(items: List<TaskEntity>)
    @Query("UPDATE tasks SET done = NOT done WHERE id = :id") suspend fun toggle(id: Long)
}

@Database(entities = [TaskEntity::class], version = 1, exportSchema = true)
abstract class AppDatabase : RoomDatabase() { abstract fun taskDao(): TaskDao }
```
- Room 3 (`androidx.room3`, different artifact and package names) is the version in the current official KMP docs; Room 2.x (`androidx.room`) remains for existing apps: pick one major and follow its docs. Use KSP (`ksp(libs.room.compiler)`), the Room Gradle plugin to export schemas, and commit the schema JSON. Never ship a schema change without a `Migration` or `AutoMigration`; test it with `MigrationTestHelper`. Avoid `fallbackToDestructiveMigration` outside throwaway data.
- Return `Flow` for observable reads, `suspend` for writes. Map entities to domain models in the repository; do not leak entities to the UI. Use `@Transaction` for multi-table consistency and `@Relation` for one-to-many reads. Index columns used in `WHERE`/`JOIN`.
- **DataStore** (Preferences or Proto) replaces `SharedPreferences` for small settings. Files go in `filesDir`/`cacheDir`. Do not keep large blobs in the database.
- SQLDelight is the alternative when the data layer must be shared with iOS (`kmp-shared-core`).

### 5. WorkManager and Background Work
| Need | Use |
|---|---|
| Deferrable, must-eventually-run work (sync, upload, cleanup), survives restart | WorkManager (`CoroutineWorker`) |
| User-visible, ongoing, time-sensitive | Foreground service (with type and notification) |
| Exact time (alarm clock, calendar) | `AlarmManager`; exact alarms need permission on recent versions |
| Work only while the app is on screen | Coroutines in `viewModelScope` |
```kotlin
class SyncWorker(ctx: Context, params: WorkerParameters, private val repo: TaskRepository) : CoroutineWorker(ctx, params) {
    override suspend fun doWork(): Result = try { repo.refresh(); Result.success() }
        catch (e: IOException) { if (runAttemptCount < 3) Result.retry() else Result.failure() }
}
val request = PeriodicWorkRequestBuilder<SyncWorker>(1, TimeUnit.HOURS)
    .setConstraints(Constraints.Builder().setRequiredNetworkType(NetworkType.UNMETERED).build()).build()
WorkManager.getInstance(context).enqueueUniquePeriodicWork("sync", ExistingPeriodicWorkPolicy.KEEP, request)
```
- Always use unique work names. Periodic work has a 15-minute minimum and is not exact. Workers must be idempotent; return `retry()` only for transient errors. With Hilt use `@HiltWorker` with `@AssistedInject`.
- **Retries** (error classes and the retry table: `mobile-architecture` section 7): the default backoff is exponential starting at 30 seconds (minimum 10 seconds); set it with `setBackoffCriteria(BackoffPolicy.EXPONENTIAL, ...)`. Cap attempts (`runAttemptCount`) and turn a permanent failure (4xx other than 408/429, bad data) into `Result.failure()`, because endless `retry()` hides bugs and drains battery.
- **Expedited work** (`setExpedited(OutOfQuotaPolicy.RUN_AS_NON_EXPEDITED_WORK_REQUEST)`) is for short, user-initiated work that should start promptly (sending a message, uploading a photo the user just took); it is quota-limited, so choose the out-of-quota policy deliberately (run later, or drop). Any worker that may run as expedited work must implement `getForegroundInfo()`: before Android 12, WorkManager runs expedited work as a foreground service and uses it for the notification.
- **`setForeground()`** from a worker can throw `IllegalStateException` (`ForegroundServiceStartNotAllowedException` on Android 12 and later) when the app is not allowed to run in the foreground at that moment; catch it and degrade to normal work. If the app targets Android 14 or higher, every long-running worker must specify a foreground service type: in the `ForegroundInfo` you return, and in the manifest as `android:foregroundServiceType` on WorkManager's `SystemForegroundService` entry (merged with `tools:node="merge"`).
- Do not start background work from an Activity just because it is open; ask whether the user needs it to finish after leaving.

### 6. Permissions and Platform Behaviour
- Request at the moment of need, with context; handle denial and "don't ask again" by degrading the feature or pointing to Settings. Compose: `rememberLauncherForActivityResult(ActivityResultContracts.RequestPermission())` (or `RequestMultiplePermissions`).
- Prefer no permission: the system **photo picker** instead of storage permissions, `ACTION_OPEN_DOCUMENT`/`CreateDocument` for files, scoped storage, approximate location when precise is not needed, the share sheet instead of contacts access.
- Version gates to remember: `POST_NOTIFICATIONS` is a runtime permission on Android 13+; foreground location before background location; partial photo access on Android 14; edge-to-edge enforced for apps targeting SDK 35 (see `ui-ux`); `PendingIntent` needs an explicit mutability flag; components with intent filters need `android:exported`.
- Check the *behaviour changes* page for each new API level and gate code with `Build.VERSION.SDK_INT` only when `minSdk` is below the API.
- Security hardening beyond these basics (keystore, pinning, WebView, backup rules): use official platform documentation.

### 7. Networking and Repository Integration
- **Recommended:** Retrofit + OkHttp with kotlinx.serialization (or Moshi), suspend functions. Ktor client when the networking layer is shared through KMP. Cleartext HTTP is blocked by default; use HTTPS.
- DTOs (wire format) are separate from domain models; map in the data layer. A repository owns the policy:
```kotlin
class TaskRepository @Inject constructor(private val dao: TaskDao, private val api: TaskApi) {
    val tasks: Flow<List<Task>> = dao.observeAll().map { rows -> rows.map(TaskEntity::toDomain) }
    suspend fun refresh() = dao.upsert(api.getTasks().map(TaskDto::toEntity))   // network -> database -> UI
    suspend fun toggle(id: Long) = dao.toggle(id)
}
```
- Turn failures into one typed error model (offline, timeout, HTTP 4xx/5xx, parse; a sealed type) so the UI can show a useful message and retry; never swallow `CancellationException`. Set timeouts; cache with OkHttp where responses allow it; paginate with Paging 3 when lists are large.
- Observe connectivity for hints (`ConnectivityManager` callbacks) but treat a failed request as the truth.

### 8. Dependency Injection
- **Recommended for most apps:** Hilt (`@HiltAndroidApp` Application, `@AndroidEntryPoint` Activity, `@HiltViewModel`, `@Module @InstallIn(SingletonComponent::class)` with `@Provides`/`@Binds`). Compile-time checked, integrates with ViewModel, WorkManager and Navigation.
- **Alternatives:** Koin (runtime, simpler setup, works in KMP), kotlin-inject or Metro (compile-time, KMP-friendly), or manual constructor injection through an `AppContainer` for small apps. Pick one; do not mix.
- Inject interfaces for data sources and dispatchers so tests can substitute fakes. Scope singletons deliberately (database, OkHttp client); keep Activity-scoped objects out of singletons.

### 9. Gradle, SDK and Build Configuration
- Kotlin DSL, a **version catalog** (`gradle/libs.versions.toml` with `[versions]`, `[libraries]`, `[plugins]`; use `version.ref`; Compose through the Compose BOM), the Gradle wrapper checked in, and one module per concern as the app grows (`app`, `core:*`, `feature:*`); share build logic with convention plugins in `build-logic`.
```kotlin
android {
    namespace = "com.example.app"                      // replaces the manifest `package` attribute
    compileSdk = 36                                    // newest stable API you build against; check current value
    defaultConfig { applicationId = "com.example.app"; minSdk = 26; targetSdk = 36 }
    buildTypes { release { isMinifyEnabled = true; isShrinkResources = true
        proguardFiles(getDefaultProguardFile("proguard-android-optimize.txt"), "proguard-rules.pro") } }
    buildFeatures { compose = true }
    compileOptions { sourceCompatibility = JavaVersion.VERSION_17; targetCompatibility = JavaVersion.VERSION_17 }
}
plugins { alias(libs.plugins.android.application); alias(libs.plugins.kotlin.compose); alias(libs.plugins.ksp); alias(libs.plugins.hilt) }
```
- The numbers above are placeholders for shape; use the newest stable `compileSdk`/`targetSdk` (Google Play required `targetSdk` 36 (Android 16) for new apps and updates from 2026-08-31; the requirement rises yearly, so check the current policy), `compileSdk` >= `targetSdk`, and a `minSdk` from your audience data (some libraries set floors, for example recent `androidx.webkit` needs 24).
- Kotlin 2.0 and later: Compose uses the `org.jetbrains.kotlin.plugin.compose` plugin (same version as Kotlin). Keep AGP, Gradle, Kotlin and KSP mutually compatible (check the release notes' compatibility tables), and follow the AGP notes. **AGP 9** enables built-in Kotlin by default: `org.jetbrains.kotlin.android` is then incompatible with the new DSL and is removed from app and library modules (it needs Gradle 9.1 or later and Kotlin Gradle plugin 2.2.10 or later per the AGP 9 notes). Temporary opt-outs exist in `gradle.properties` (`android.newDsl=false`, `android.builtInKotlin=false`) but are expected to be removed; use them only as a stopgap. Migrate with the official AGP 9 upgrade notes rather than by trial and error.
- **Build structure:** share build logic with convention plugins in an included build (`build-logic/`, preferred) rather than `buildSrc/` (a `buildSrc` change invalidates caches for the whole build); declare repositories and plugin management once in `settings.gradle.kts`; use `implementation` by default and `api` only when a type is part of the module's public API. Modules: `app` (wiring and navigation), `feature:*` (screens), `core:*` / `data:*` (shared building blocks); depend downward only, and avoid a catch-all `common` module.
- Enable `buildFeatures { buildConfig = true }` if you use `BuildConfig`. Add product flavors only for real product variants (`free`/`paid`, environments), not for one flag.
- R8 shrinks and obfuscates release builds: add keep rules for reflection users and test the release build, not only debug. Never commit keystores or signing passwords; read them from environment or untracked files.
- Leave configuration cache, build cache and parallel execution on (defaults in recent templates).

### 10. Testing Fundamentals (Android specifics; principles in `fundamentals`)
| Level | Where | Tools |
|---|---|---|
| Unit (most tests) | `src/test` JVM | JUnit, `kotlinx-coroutines-test` (`runTest`, a `MainDispatcherRule`), Turbine for `Flow`, hand-written fakes (MockK where a fake is too heavy) |
| Data | `src/androidTest` or JVM with Robolectric | Room with `inMemoryDatabaseBuilder`, `MigrationTestHelper`, `TestListenableWorkerBuilder` for workers |
| UI | `src/androidTest` | `createComposeRule()` or `createAndroidComposeRule<MainActivity>()`, semantics matchers; Espresso for Views |
| End to end | device or Gradle managed device | critical journeys only; keep few |
```kotlin
@Test fun toggle_updates_state() = runTest {
    val vm = TasksViewModel(FakeTaskRepository(listOf(Task(1, "a", false))))
    vm.uiState.test { skipItems(1); vm.onToggle(1); assertTrue(awaitItem().tasks.single().done) }   // Turbine
}
```
- Test ViewModels with fake repositories, repositories with fake DAO and API, composables with hoisted state. Prefer fakes to mocks of types you own; test mappers (DTO to entity to domain) directly, and add screenshot tests (Paparazzi or Roborazzi) for key screens. Run instrumented tests on Gradle managed devices or CI emulators.

## Topic Router

- **architecture / MVI / modularisation / DI scopes / sync** -> `mobile-architecture`; **R8 / signing / Play release / CI** -> `mobile-delivery`
- **compose**: composables, theming, accessibility, adaptive layouts, UI tests -> `ui-ux`
- **kotlin**: coroutines, Flow, null safety, language features -> `kotlin-basics`
- **performance**: startup, jank, memory, Baseline Profiles, profiling -> `performance`
- **fundamentals**: cross-platform lifecycle, testing, debugging, CI/CD, dependency principles -> `fundamentals`; **test recipes** (runTest, Turbine, Compose and Hilt tests, Room migrations, flaky triage) -> `mobile-testing`
- **kmp**: shared data layer, Ktor, SQLDelight, Compose Multiplatform -> `kmp-shared-core`
- **ios**: the iOS counterpart -> `ios-fundamentals`

## References

- App architecture guide: https://developer.android.com/topic/architecture
- Compose state and lifecycle: https://developer.android.com/develop/ui/compose/state, https://developer.android.com/develop/ui/compose/side-effects
- Navigation (type safety, deep links): https://developer.android.com/guide/navigation
- Room: https://developer.android.com/training/data-storage/room
- WorkManager: https://developer.android.com/develop/background-work/background-tasks/persistent
- Permissions and behaviour changes: https://developer.android.com/training/permissions/requesting, https://developer.android.com/about/versions
- Hilt: https://developer.android.com/training/dependency-injection/hilt-android
- Gradle and AGP release notes: https://developer.android.com/build/releases/gradle-plugin
- Testing: https://developer.android.com/training/testing

## Verification Markers
verified-for: ["android", "compose"]
passes-linter: true
compile-test: false
reviewed-by: "Mobile-Skills Project"
note: "v2.0.0 replaced v1.0.0, which had invented plugin and library coordinates and version numbers. Written from established Android guidance; no versions are asserted except where marked as placeholders. Snippets are not run against a project; see the handoff for any compile check performed."
enrichment-note: "enrichment 2026-12 (re-verified): saved-state survival and sizing guidance (Android saved-state pages); ActivityScenario.recreate (reference page); WorkManager backoff, expedited work, getForegroundInfo, setForeground exceptions and foreground-service types (define-work and long-running pages). Not found on the pages checked: the 'Don't keep activities' and `adb shell am kill` routine, which is common practice to verify on your device."

## Token Impact
estimated-tokens: 6254
baseline-without-skill: 1900
