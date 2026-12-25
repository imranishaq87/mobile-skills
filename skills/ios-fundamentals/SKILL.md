---
name: ios-fundamentals
description: "Modern iOS engineering basics: project setup, app and scene lifecycle, SwiftUI app architecture, state and observation, navigation and deep links, SwiftData and persistence, networking, background work, permissions, dependencies, testing and distribution"
license: "Apache-2.0"
metadata:
  author: "Mobile-Skills Project"
  version: "2.0.0"
  provider: "Mobile-Skills"
  agent_version: "1.0"
---

# iOS Fundamentals

## Core Principle

Build iOS apps with Swift, SwiftUI and Xcode the way current Apple guidance recommends, and say when a choice is a preference or depends on the minimum iOS version.

1. **SwiftUI first** for new UI; UIKit when you need a missing capability or maintain existing code (bridge with `UIViewRepresentable` / `UIHostingController`).
2. **Layered, one-way data flow:** View -> observable model (view model) -> repository/service -> storage or network. State flows down, actions flow up.
3. **Minimum iOS version drives API choice.** `@Observable`, SwiftData and `NavigationStack` path APIs differ by version (see the table in section 2). Decide the deployment target first.
4. **Use structured concurrency** (`async/await`, `Task`, actors); keep UI work on `@MainActor`.
5. **Never copy version numbers from examples.** Read current ones from Xcode and the package's own releases.

Other skills: Swift language -> `swift-basics`. UI patterns, accessibility, adaptive layout -> `ui-ux`. Profiling -> `performance`. Cross-platform testing, debugging, CI/CD, dependency principles -> `fundamentals`. Shared Kotlin code -> `kmp-shared-core`. Android counterpart -> `android-fundamentals`.

## Procedure

### 1. Project Setup
- Xcode: File > New > Project > App; Interface SwiftUI, Language Swift. Set **Bundle Identifier**, **Deployment Target**, signing team, and add capabilities (Push, Background Modes, Sign in with Apple, Associated Domains) under *Signing & Capabilities*.
- Current templates have no `AppDelegate`/`SceneDelegate` and no storyboard: the `@main App` struct is the entry point. `Info.plist` is often generated from build settings; version is `MARKETING_VERSION` (user-visible, CFBundleShortVersionString) and `CURRENT_PROJECT_VERSION` (build number, must increase per upload).
- `Info.plist` keys you will actually add: usage descriptions (`NSCameraUsageDescription`, `NSLocationWhenInUseUsageDescription`, `NSPhotoLibraryAddUsageDescription`, and so on; the app terminates if it requests a protected resource without one), URL types, `UIBackgroundModes`. Leave App Transport Security at its default (HTTPS only); add exceptions per domain only if unavoidable.
- `project.pbxproj` is text but machine-generated; avoid hand edits and merge conflicts by keeping targets few. For larger apps use **local Swift packages** to split features and core code, or a project generator if the team prefers one.
- Use **xcconfig** files or build settings for per-environment values (API base URL), with `Debug`/`Release` configurations and one scheme per environment when needed; no secrets in the repository.

### 2. App Lifecycle, State and Observation
```swift
import SwiftUI
import SwiftData

@main
struct MyApp: App {
    @Environment(\.scenePhase) private var scenePhase
    var body: some Scene {
        WindowGroup { RootView() }
            .modelContainer(for: TaskItem.self)           // iOS 17+
            .onChange(of: scenePhase) { _, phase in if phase == .background { /* save, flush */ } }
    }
}
```
- Lifecycle: `scenePhase` is `.active`, `.inactive`, `.background`. Save state when entering background; the system can terminate a suspended app without notice. Use `@UIApplicationDelegateAdaptor` only for things SwiftUI lacks (push token registration callbacks, some SDK initialisation, background URLSession events).
- Property wrappers by role:

| Need | iOS 17+ (recommended) | iOS 16 and earlier |
|---|---|---|
| View-local value | `@State` | `@State` |
| Model owned by the view | `@State var model = Model()` with `@Observable` class | `@StateObject` with `ObservableObject` |
| Model passed in | plain property (tracked automatically) or `@Bindable` for `$` bindings | `@ObservedObject` |
| Shared app-wide model | `@Environment(Model.self)` + `.environment(model)` | `@EnvironmentObject` |

```swift
@Observable @MainActor
final class TasksModel {
    var items: [TaskDTO] = []
    var error: String?
    private let repo: TaskRepository
    init(repo: TaskRepository) { self.repo = repo }
    func load() async { do { items = try await repo.fetch() } catch { self.error = error.localizedDescription } }
}
struct TasksView: View {
    @State private var model: TasksModel
    init(repo: TaskRepository) { _model = State(initialValue: TasksModel(repo: repo)) }
    var body: some View {
        List(model.items) { Text($0.title) }.task { await model.load() }
    }
}
```
- Do not create models in `body`. `.task { }` starts when the view appears and is cancelled on disappear; `.task(id:)` reloads when the id changes. `ObservableObject` + `@Published` still works and is the choice when you must support iOS 16 or earlier.
- **Update scope:** SwiftUI re-evaluates a view's `body` when state it read changes. Keep `body` cheap, pass child views only what they need (not the whole model), avoid redundant writes of equal values, split large views, and with `@Observable` split large models because a view tracks only the properties it reads. To find why a view updates, use the SwiftUI Instruments template; `Self._printChanges()` is an underscored debug-only aid, not stable API.
- **State initialisation rules** (SwiftUI documentation): a `@State` property evaluates its default value every time SwiftUI creates the view struct, while the stored value persists for the view's identity; so keep the initialiser expression cheap and side-effect free, and start loading in `.task` (which runs when the view appears and is cancelled when it goes away; `.task(id:)` cancels and restarts when the id changes). `@Environment(Model.self)` for an `@Observable` object assumes an ancestor set it: if it is missing SwiftUI throws an exception, so declare the property optional (`@Environment(Model.self) var model: Model?`, which yields `nil`) when it may be absent. Use `@Bindable` to get `$` bindings into an `@Observable` object passed in as a plain property.
- **SwiftUI review checklist:** `@State` is private and used for state the view owns; `@Binding` only when the child changes the value; `ForEach` and `List` use stable ids, not positions or `.indices` when the data changes; `.animation(_:value:)` always names its `value`; tappable things are `Button`; previews use self-contained sample data. Prefer current APIs: `foregroundStyle` over `foregroundColor`, `tint` over `accentColor`, two-parameter `onChange(of:)` (iOS 17+), `NavigationStack` over `NavigationView`, `clipShape` over `cornerRadius`; these are preferences, so do not migrate unrelated code while fixing something else.
- **iOS 26 design (Liquid Glass):** building with the Xcode 26 SDK gives standard controls the new appearance. Use system components first; for custom surfaces use `glassEffect()` behind `#available(iOS 26, *)` with a material fallback:
```swift
struct GlassIfAvailable: ViewModifier {
    func body(content: Content) -> some View {
        if #available(iOS 26, *) { content.glassEffect() } else { content.background(.ultraThinMaterial, in: .capsule) }
    }
}
```
- Layout, components, accessibility and adaptive design: `ui-ux`. System frameworks not covered here (App Intents, WidgetKit, StoreKit, push notifications, TipKit, Swift Charts, MetricKit): use Apple's documentation for that framework.

### 3. Navigation and Deep Links
```swift
enum Route: Hashable { case detail(id: Int), settings }

struct RootView: View {
    @State private var path = NavigationPath()
    var body: some View {
        NavigationStack(path: $path) {
            List(0..<5, id: \.self) { i in NavigationLink("Item \(i)", value: Route.detail(id: i)) }
                .navigationDestination(for: Route.self) { route in
                    switch route { case .detail(let id): Text("Detail \(id)"); case .settings: Text("Settings") }
                }
        }
        .onOpenURL { url in if let id = Int(url.lastPathComponent) { path.append(Route.detail(id: id)) } }
    }
}
```
- Use `NavigationStack` (iOS 16+; `NavigationView` is deprecated), a typed `Hashable` route enum, and one `NavigationPath` (or `[Route]` array) per stack. Hold the path in state or a model so you can navigate programmatically and restore it. `TabView` for top-level sections (one stack per tab); `NavigationSplitView` for iPad and Mac.
- **Deep links:** prefer **Universal Links** (Associated Domains capability, `applinks:example.com`, and an `apple-app-site-association` file served over HTTPS); custom URL schemes are unverified, so any app can claim them. Handle both with `.onOpenURL`; treat every URL parameter as untrusted input. Push notification taps and `NSUserActivity` (Spotlight, Handoff) arrive through delegates/modifiers; route them into the same path.
- Views alternative: `UINavigationController` / coordinators.

### 4. Persistence
- **SwiftData (iOS 17+, recommended for new apps):** `@Model` classes, `.modelContainer(for:)`, `@Query` for reads, `@Environment(\.modelContext)` for inserts and deletes. Plan versioned schemas with `VersionedSchema` and a `SchemaMigrationPlan` before the first release that changes the model.
```swift
@Model final class TaskItem { var title: String; var done = false; init(title: String) { self.title = title } }
struct TaskList: View {
    @Query(sort: \TaskItem.title) private var items: [TaskItem]
    @Environment(\.modelContext) private var context
    var body: some View {
        List(items) { Text($0.title) }
            .toolbar { Button("Add") { context.insert(TaskItem(title: "New")) } }
    }
}
```
- **Core Data** is the alternative for iOS 16 and earlier, or mature apps that already use it (`NSPersistentContainer`, `@FetchRequest`). **GRDB / SQLite** when you need SQL control or a database shared with Android (SQLDelight, see `kmp-shared-core`).
- Small settings: `UserDefaults` / `@AppStorage`. Secrets and tokens: Keychain, not defaults (see the security note in section 7). Files: `FileManager` in Application Support (persistent), Caches (disposable) or Documents (user-visible). iCloud sync only if the product needs it (SwiftData supports CloudKit with constraints: optional or defaulted properties, no unique constraints).
- Keep the UI off storage details: a repository returns domain values; do not pass `@Model` objects across actors.

### 5. Networking, Images and Localisation
```swift
struct TaskDTO: Decodable, Identifiable { let id: Int; let title: String }

protocol TaskRepository: Sendable { func fetch() async throws -> [TaskDTO] }

struct RemoteTaskRepository: TaskRepository {
    let session: URLSession; let baseURL: URL
    func fetch() async throws -> [TaskDTO] {
        let (data, response) = try await session.data(from: baseURL.appending(path: "tasks"))
        guard let http = response as? HTTPURLResponse, (200..<300).contains(http.statusCode) else { throw URLError(.badServerResponse) }
        return try JSONDecoder().decode([TaskDTO].self, from: data)
    }
}
```
- **Recommended:** `URLSession` with `async/await` and `Codable`; no third-party networking library is needed for most apps. Alamofire or similar only if the team already depends on its features.
- Separate wire models (DTOs) from domain and storage models; map in the data layer. Inject the `URLSession` and base URL so tests can use a `URLProtocol` stub. Offline-first: write network results to storage and let the UI read storage (same pattern as `android-fundamentals`).
- Handle failures as typed errors (offline, timeout, status code, decoding); cancellation is normal, so do not report `CancellationError`/`URLError.cancelled`. Set timeouts; use `URLCache` and HTTP caching headers.
- **Images:** `AsyncImage` has no cache control and decodes at full size. For lists and large images downsample with ImageIO (`CGImageSourceCreateThumbnailAtIndex` with `kCGImageSourceThumbnailMaxPixelSize`) or use an image library with a cache (Nuke, Kingfisher).
- **Localisation:** use a String Catalog (`.xcstrings`; Xcode collects strings and manages plural variations). SwiftUI string literals (`Text("Welcome")`) are localised automatically; elsewhere use `String(localized: "\(count) photos", comment: "Photo count caption")` or `LocalizedStringResource`. Use interpolation, never concatenation, so word order can change; format numbers and dates with `FormatStyle` (`0.256.formatted(.percent)`, `Date.now.formatted(date: .abbreviated, time: .shortened)`); give translators comments; test an RTL language and long strings (see `ui-ux` section 7).

### 6. Background Work, Permissions and Platform Behaviour
- Suspended apps do not run. Options: `BGAppRefreshTask` / `BGProcessingTask` through `BGTaskScheduler` (the system chooses when; register in `application(_:didFinishLaunching…)` or `.backgroundTask` scene modifier; add the identifier to `BGTaskSchedulerPermittedIdentifiers` and the mode to `UIBackgroundModes`); **background `URLSession`** for uploads/downloads that must finish after exit; push notifications with `content-available` for silent updates (not guaranteed); a few modes for continuous work (audio, location, VoIP). Request `beginBackgroundTask` for short cleanup only. Never rely on a precise schedule.
- Permissions: ask at the moment of need, after your own explanation screen if the system prompt is a one-time chance. Handle denied and restricted states and link to Settings (`UIApplication.openSettingsURLString`). Prefer **no permission** APIs: `PhotosPicker` instead of full photo library access, share sheet, document picker, "Sign in with Apple". Notifications: `UNUserNotificationCenter.requestAuthorization`, then register for remote notifications. App Tracking Transparency only if you track across apps.
- Review Apple's "what's new" and deprecation notes each release; gate newer APIs with `if #available(iOS 18, *)` only when the deployment target is lower.
- Security hardening beyond basics (Keychain access control, certificate pinning, ATS exceptions): use official Apple documentation.

### 7. Dependencies and Build
- **Swift Package Manager** is the default: Xcode > File > Add Package Dependencies, pick a version rule (up to next major), commit `Package.resolved`. Local packages for your own modules. Review each dependency's maintenance, licence and privacy manifest (`PrivacyInfo.xcprivacy`); Apple requires privacy manifests and declared "required reason" API usage for apps and certain SDKs.
- CocoaPods and Carthage are legacy: keep them only when a needed dependency has no SPM support. CocoaPods trunk is moving toward read-only, so check its current status before choosing it for a new project.
- Keep Swift language mode and strict concurrency settings deliberate; adopt Swift 6 language mode per target when ready (`swift-basics`).
- Reproducible CI builds: `xcodebuild -scheme App -destination 'platform=iOS Simulator,name=<device>' test`; fastlane or Xcode Cloud for archive and upload (principles in `fundamentals`).

### 8. Testing Fundamentals (iOS specifics; principles in `fundamentals`)
| Level | Tool | Notes |
|---|---|---|
| Unit | **Swift Testing** (`import Testing`, `@Test`, `#expect`) for new tests; XCTest still supported | Test models and repositories with fakes; `async` tests are supported directly |
| UI | XCUITest (`XCUIApplication`), accessibility identifiers | Few, critical journeys; launch arguments to select fake data |
| Previews | `#Preview { ... }` macro | Fast visual check, not an assertion; use sample data |
| Performance | `XCTMetric` measure blocks, Instruments (`performance` skill) | |
```swift
import Testing
@Test func decodesTask() throws {
    let task = try JSONDecoder().decode(TaskDTO.self, from: Data(#"{"id":1,"title":"a"}"#.utf8))
    #expect(task.title == "a")
}
```
- UI tests (XCUITest) and performance metrics still use XCTest. Run on CI simulators; do not depend on network in tests (stub `URLSession` through `URLProtocol`). Add `accessibilityIdentifier` to elements tests must find, and run `try app.performAccessibilityAudit()` in a UI test for a first automated accessibility check (iOS 17+; it does not replace VoiceOver testing) (see `ui-ux` for labels).

### 9. Build and Distribution
- Archive: Product > Archive (or `xcodebuild archive`), then Organizer > Distribute to App Store Connect. TestFlight: internal testers need no review; external testers need beta review. Use automatic signing for development; for CI use App Store Connect API keys, with signing assets stored outside the repository.
- Before submitting: increment the build number, run on a real device in Release configuration, confirm usage descriptions and the privacy manifest, check App Store Review Guidelines and privacy "nutrition label" answers.

## Topic Router

- **architecture / DI / sync** -> `mobile-architecture`; **archive / signing / TestFlight / App Store release / CI** -> `mobile-delivery`
- **swift**: language, concurrency, protocols, error handling -> `swift-basics`
- **ui**: SwiftUI components, layout, accessibility, adaptive design -> `ui-ux`
- **performance**: Instruments, launch time, memory, hangs -> `performance`
- **fundamentals**: cross-platform lifecycle, testing, debugging, CI/CD -> `fundamentals`; **test recipes** (Swift Testing, XCUITest, test plans, xcresult, flaky triage) -> `mobile-testing`
- **kmp**: Swift and Kotlin interop, shared logic -> `kmp-shared-core`
- **android**: the Android counterpart -> `android-fundamentals`

## References

- SwiftUI: https://developer.apple.com/documentation/swiftui
- Managing model data (Observation): https://developer.apple.com/documentation/swiftui/managing-model-data-in-your-app
- SwiftData: https://developer.apple.com/documentation/swiftdata
- Navigation: https://developer.apple.com/documentation/swiftui/navigation
- Universal Links: https://developer.apple.com/documentation/xcode/supporting-universal-links-in-your-app
- Background tasks: https://developer.apple.com/documentation/backgroundtasks
- Swift Testing: https://developer.apple.com/documentation/testing
- Swift Package Manager: https://www.swift.org/package-manager/
- Human Interface Guidelines: https://developer.apple.com/design/human-interface-guidelines

## Verification Markers
verified-for: ["ios"]
passes-linter: true
compile-test: partial
reviewed-by: "Mobile-Skills Project"
note: "v2.0.0 replaced v1.0.0. Swift snippets in sections 2 to 5 and 8 were type-checked (swiftc, Swift 6 mode, iOS 17 simulator SDK from Xcode 26.5); not run, not tested on a device. API availability statements come from established Apple guidance and were not re-fetched."
enrichment-note: "enrichment 2026-12 (re-verified): @State default-value rule and @Environment(Type.self) missing-object behaviour read on Apple's State, Environment and model-data pages. The EnvironmentObject page only says to set the object on an ancestor; its missing-object behaviour is not stated there. The newer .task start-timing text was not adopted."

## Token Impact
estimated-tokens: 4842
baseline-without-skill: 2000
