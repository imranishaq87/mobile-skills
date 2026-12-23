---
name: swift-basics
description: "Swift language essentials for iOS development: values and optionals, structs/classes/enums, protocols and generics, closures, error handling, ARC, async/await, actors and Sendable under Swift 6, Codable, and common pitfalls"
license: "Apache-2.0"
metadata:
  author: "Mobile-Skills Project"
  version: "2.0.0"
  provider: "Mobile-Skills"
  agent_version: "1.0"
---

# Swift Basics for Mobile Development

## Core Principle

Write Swift that leans on the compiler: value types, explicit optionals, protocols for abstraction, and checked concurrency.

1. **Prefer value types.** `struct` and `enum` by default; `class` when you need shared identity, inheritance or an observable reference model.
2. **Absence is `Optional`.** Unwrap safely (`if let`, `guard let`, `??`); avoid `!` and `try!` except where failure is a programmer error.
3. **Model state with enums** and associated values; `switch` must be exhaustive.
4. **Protocols and generics over inheritance** for abstraction and testing.
5. **Structured concurrency with data-race safety.** In the Swift 6 language mode the compiler checks that data crossing concurrency domains is `Sendable` and that UI code runs on `@MainActor`. Swift 6.2 and later make this easier ("approachable concurrency": default main-actor isolation as a project setting, async functions that stay on the caller's actor, `@concurrent` to leave it on purpose). Adopt Swift 6 mode per target when ready, and read the migration guide and release notes for your Xcode version.

Framework use (SwiftUI, SwiftData, background tasks) lives in `ios-fundamentals`. UI in `ui-ux`. The Kotlin counterpart is `kotlin-basics`; Kotlin interop is in `kmp-shared-core`.

## Procedure

### 1. Values, Optionals and Control Flow
```swift
let id = 42                                   // immutable; type inferred (Int)
var title = "Draft"                           // mutable
typealias UserID = Int

func displayName(_ name: String?) -> String { name ?? "Guest" }           // nil-coalescing

func parse(_ text: String) -> Int? { Int(text) }                           // failable conversion

func process(_ raw: String?) {
    guard let raw, let value = parse(raw) else { return }                  // early exit; shorthand unwrap
    print(value)
}

let city = user?.address?.city                                             // optional chaining -> String?
```
- `if let x`, `guard let x` (shorthand since Swift 5.7) bind a non-optional. Use `guard` to exit early and keep the happy path unindented.
- `!` crashes on `nil`; `try!` crashes on error. Use only for invariants. `fatalError`/`precondition` document impossible states.
- `String` is a value type and Unicode-correct: `count` is O(n), index with `String.Index`, not integers. `Array`, `Dictionary`, `Set` are value types with copy-on-write.
- Tuples for small groupings; named structs once they have meaning or cross API boundaries.

### 2. Structs, Classes and Enums
```swift
struct Point: Equatable, Hashable, Codable { var x: Double; var y: Double }   // memberwise init, value semantics

final class Session {                          // reference type: shared identity
    var token: String?
    init(token: String? = nil) { self.token = token }
}

enum LoadState<Value> {
    case idle, loading
    case loaded(Value)
    case failed(Error)
}

enum Theme: String, CaseIterable, Codable { case light, dark, system }

func label(_ state: LoadState<[String]>) -> String {
    switch state {
    case .idle: "idle"
    case .loading: "loading"
    case .loaded(let items): "\(items.count) items"
    case .failed(let error): "failed: \(error.localizedDescription)"
    }
}
```
- A struct is copied on assignment; mutating a copy does not affect the original. Mark methods that change state `mutating`. Let `let` structs be immutable.
- Make classes `final` unless designed for subclassing. Prefer protocol conformance to class inheritance. `open` allows subclassing outside the module, `public` does not.
- Computed properties, `lazy var`, property observers (`willSet`/`didSet`), static members, and `init` rules (all stored properties set before use) are the other building blocks.
- Equality and hashing: synthesize with `Equatable`/`Hashable` (all stored properties must conform).
- Access control: `private` (declaration and same-file extensions), `fileprivate`, `internal` (module, default), `package`, `public`, `open`. Keep types `internal` in app targets; design the public surface of a Swift package deliberately.

### 3. Protocols, Generics and Extensions
```swift
protocol Repository<Item>: Sendable {            // primary associated type enables some Repository<String>
    associatedtype Item: Sendable
    func all() async throws -> [Item]
}

struct InMemoryRepository<Item: Sendable>: Repository {
    let items: [Item]
    func all() async throws -> [Item] { items }
}

extension Collection {
    subscript(safe index: Index) -> Element? { indices.contains(index) ? self[index] : nil }
}

func firstTitles(_ repo: some Repository<String>) async throws -> [String] { try await repo.all() }   // opaque: one concrete type
func describe(_ items: [any CustomStringConvertible]) -> String { items.map(\.description).joined(separator: ",") }   // existential: mixed types
```
- Protocol extensions give default implementations. A method declared only in an extension (not in the protocol) is statically dispatched, which surprises callers through the protocol type: declare requirements in the protocol.
- `some Protocol` (opaque, one concrete type, fast) versus `any Protocol` (existential, runtime boxing, heterogeneous). Prefer `some` or generics; use `any` for mixed collections or dependency injection fields.
- Primary associated types let you write `some Repository<String>`. Use generic constraints (`where`) rather than type erasure when possible.
- Dependency injection: pass protocol-typed or generic dependencies through initialisers; test with fakes (`ios-fundamentals`).

### 4. Functions and Closures
```swift
func greet(_ name: String, greeting: String = "Hello") -> String { "\(greeting), \(name)!" }

let sorted = [3, 1, 2].sorted { $0 < $1 }                         // trailing closure

func fetchLater(_ work: @escaping @Sendable () async -> Void) {    // escaping closures outlive the call
    Task { await work() }
}

final class Loader {
    var onUpdate: (() -> Void)?
    func start() { Task { [weak self] in self?.onUpdate?() } }      // avoid a retain cycle
}
```
- Closures are non-escaping by default; `@escaping` marks those stored or run later. Escaping closures that capture `self` create retain cycles when `self` owns them: use `[weak self]` (or `[unowned self]` only if the lifetime is guaranteed).
- Argument labels are part of the API; use `_` to omit them. `inout` for in-place mutation. Variadic parameters with `...`. Key paths (`\.name`) as functions.

### 5. Errors
```swift
enum APIError: Error { case badStatus(Int), decoding(String) }

struct User: Codable, Sendable { let id: Int; let name: String }

func loadUser(id: Int, session: URLSession = .shared) async throws -> User {
    let url = URL(string: "https://api.example.com/users/\(id)")!
    let (data, response) = try await session.data(from: url)
    if let http = response as? HTTPURLResponse, !(200..<300).contains(http.statusCode) {
        throw APIError.badStatus(http.statusCode)
    }
    return try JSONDecoder().decode(User.self, from: data)
}

func show(_ id: Int) async {
    do { print(try await loadUser(id: id).name) }
    catch APIError.badStatus(let code) { print("status \(code)") }
    catch is CancellationError { /* normal: the task was cancelled */ }
    catch { print("failed: \(error)") }
}
```
- Functions declare `throws`; callers use `try` inside `do`/`catch`, `try?` (to optional) or `try!`. Typed throws (`throws(APIError)`) exist in recent Swift; use them where callers truly need the specific type, otherwise plain `throws` is fine.
- `Result<Success, Failure>` is for callbacks and storing outcomes; with `async` prefer throwing functions.
- Do not treat cancellation as a failure to show to the user.
- `Codable` (`Encodable & Decodable`) synthesizes JSON coding; customise with `CodingKeys`, `JSONDecoder.keyDecodingStrategy` (`.convertFromSnakeCase`) and `dateDecodingStrategy`.

### 6. Concurrency: async/await, Actors, Sendable
```swift
actor UserCache {                                     // isolates its mutable state
    private var users: [Int: User] = [:]
    func store(_ user: User) { users[user.id] = user }
    func user(id: Int) -> User? { users[id] }
}

@MainActor
final class ProfileModel {                            // all members run on the main actor
    private(set) var name = ""
    func refresh(using cache: UserCache) async {
        name = await cache.user(id: 1)?.name ?? ""    // hop to the actor, then back to the main actor
    }
}

func loadAll(ids: [Int]) async throws -> [User] {
    try await withThrowingTaskGroup(of: User.self) { group in   // parallel child tasks, cancelled together
        for id in ids { group.addTask { try await loadUser(id: id) } }
        return try await group.reduce(into: []) { $0.append($1) }
    }
}

func both() async throws -> (User, User) {
    async let a = loadUser(id: 1)                      // concurrent binding, awaited together
    async let b = loadUser(id: 2)
    return try await (a, b)
}
```
- `async` functions can suspend; call with `await`. Start async work from synchronous code with `Task { }` (inherits actor and priority) and keep the handle if you must cancel it. In SwiftUI prefer `.task { }` (cancelled with the view).
- **Actors** protect mutable shared state; access across the actor boundary is `await`ed. **`@MainActor`** isolates UI work (UIKit views, SwiftUI models). Annotate view models with it; the compiler then rejects off-main access.
- **`Sendable`**: value types with `Sendable` members are automatically sendable; classes must be `final` with immutable `Sendable` state (or `@unchecked Sendable` with your own locking, as a last resort). Closures passed across tasks are `@Sendable`.
- Swift 6 mode turns data-race findings into errors; in Swift 5 mode, enable strict concurrency checking to find them early. `nonisolated` opts members out of actor isolation. Prefer `@concurrent` (below) over `Task.detached` for off-actor work.
- Do not block with semaphores or `DispatchQueue.sync` in async code. Older callback APIs: wrap with `withCheckedThrowingContinuation` (resume exactly once). `AsyncSequence`/`AsyncStream` for streams of values (the counterpart of Kotlin `Flow`).
- GCD (`DispatchQueue`) still works and is common in older code; new code should use async/await.
- **Swift 6.2+ model (check your project's settings: Swift language mode, strict concurrency, and the default-isolation setting: SwiftPM `.defaultIsolation(MainActor.self)`, compiler flag `-default-isolation MainActor`, and the matching Xcode build setting, whose name varies by version):**
```swift
@concurrent                                              // runs off the caller's actor: for CPU-heavy work
func decodeItems(_ data: Data) async throws -> [Item] { /* parse */ [] }

@MainActor final class Model { var name = "" }
extension Model: @MainActor CustomStringConvertible {    // isolated conformance: no nonisolated workaround
    var description: String { name }
}
```
  With default main-actor isolation, code is `@MainActor` unless marked otherwise, which suits app targets; keep library or networking targets non-isolated. Plain `async` functions stay on the caller's actor only when the `NonisolatedNonsendingByDefault` upcoming feature is on (SE-0461; Xcode may bundle it into an "Approachable Concurrency" setting, verify in your Xcode); otherwise write `nonisolated(nonsending)` to stay on the caller's actor. `@concurrent` always leaves it, so mark genuinely heavy work `@concurrent`. Swift 6.4 (released 2026-09, per the swift.org release post; not compiled here, the local toolchain is 6.3) adds items such as async calls in `defer`, `withTaskCancellationShield` and finer-grained `@Observable` notifications: read its release notes before relying on them.
- **The compiler prevents data races, not logical races.** After every `await`, state may have changed: a slow request A finishing after a newer request B can overwrite B's results, and cancellation alone does not prevent it (the cancelled work may already have returned). Tag requests and drop stale results:
```swift
@MainActor final class Search {
    private var latest = 0
    var results: [String] = []
    func search(_ q: String, fetch: @escaping @Sendable (String) async throws -> [String]) async {
        latest += 1; let ticket = latest
        guard let found = try? await fetch(q), ticket == latest else { return }   // newer search started: drop
        results = found
    }
}
```
- Treat `@unchecked Sendable` and `nonisolated(unsafe)` as last resorts with a comment explaining the invariant. **Fixing a concurrency diagnostic:** capture the exact message, check the language mode and isolation settings, make the smallest change (isolate, make `Sendable`, or move the work), rebuild and run tests; new warnings are a fresh triage.

### 7. Memory (ARC)
- Classes and closures are reference counted. Value types are not. Cycles leak: a parent owning a child strongly, and the child (or a closure it stores) owning the parent strongly.
- Break cycles with `weak` (optional, becomes `nil`) or `unowned` (non-optional, crashes if used after deallocation); use `[weak self]` in escaping closures stored on `self`, `Task` bodies that outlive the owner, and delegates (`weak var delegate`).
- Find leaks with the Memory Graph debugger and Instruments (`performance`). Large caches should evict (`NSCache`).

### 8. Property Wrappers, Macros and Observation (language side)
```swift
@propertyWrapper
struct Clamped {
    private var value: Double
    let range: ClosedRange<Double>
    var wrappedValue: Double { get { value } set { value = min(max(newValue, range.lowerBound), range.upperBound) } }
    init(wrappedValue: Double, _ range: ClosedRange<Double>) { self.range = range; self.value = min(max(wrappedValue, range.lowerBound), range.upperBound) }
}
struct Volume { @Clamped(0...100) var level = 50 }
```
- A property wrapper packages get/set logic. SwiftUI's `@State`, `@Binding`, `@Environment`, `@AppStorage` are property wrappers; the `@Observable` macro (Observation framework, iOS 17+) and `@Model` (SwiftData) are macros. Their usage is in `ios-fundamentals`. Macros expand at compile time; view expansions in Xcode when debugging.

### 9. Common Pitfalls
| Pitfall | Impact | Fix |
|---|---|---|
| `!` and `try!` | runtime crash | `guard let`, `??`, `do/catch` |
| Escaping closure strongly capturing `self` | leak | `[weak self]` |
| Using a class where a struct would do | shared mutable state, bugs | default to `struct` |
| UI updates off the main actor | purple warnings, crashes | `@MainActor` on UI models |
| Non-`Sendable` data crossing tasks | data race (error in Swift 6 mode) | value types, actors, `Sendable` |
| `Task { }` started and never cancelled | work after the screen is gone | `.task`, keep and cancel the handle |
| Integer indexing into `String` | compile error or wrong results | `String.Index`, `prefix`, `Substring` |
| A struct that holds a mutable reference | copies share state: neither a value nor a reference type | store value types, or make the reference immutable/`Sendable` |
| Stale async result overwrites newer state | wrong UI after a slow response | request ticket or cancel-and-check before assigning |
| Protocol extension method not in the protocol | static dispatch surprise | declare it as a requirement |
| Resuming a continuation twice or never | crash or hang | resume exactly once on every path |
| Treating `CancellationError` as a user-facing error | spurious alerts | catch and ignore it |

## Topic Router

- **ios**: SwiftUI, SwiftData, lifecycle, navigation, background work -> `ios-fundamentals`
- **ui**: UI patterns and accessibility -> `ui-ux`
- **kotlin**: the Kotlin equivalents (null safety, coroutines) -> `kotlin-basics`
- **kmp**: calling Kotlin from Swift, shared code -> `kmp-shared-core`
- **performance**: Instruments, ARC and concurrency costs -> `performance`
- **fundamentals**: testing, CI, code review -> `fundamentals`

## References

- The Swift Programming Language: https://docs.swift.org/swift-book/
- Swift concurrency: https://developer.apple.com/documentation/swift/concurrency
- Migrating to Swift 6: https://www.swift.org/migration/documentation/migrationguide/
- API Design Guidelines: https://www.swift.org/documentation/api-design-guidelines/
- Observation: https://developer.apple.com/documentation/observation
- Swift Testing: https://developer.apple.com/documentation/testing

## Verification Markers
verified-for: ["ios", "macos"]
passes-linter: true
compile-test: partial
reviewed-by: "Mobile-Skills Project"
note: "v2.0.0 replaced v1.0.0. All Swift snippets in sections 1 to 8 type-check with swiftc in Swift 6 language mode against the iOS 17 simulator SDK (Xcode 26.5; stubs for undefined names); not run. Version-dependent statements (typed throws, Swift 6 mode behaviour, `package` access level) are from established guidance and were not re-fetched."

## Token Impact
estimated-tokens: 4365
baseline-without-skill: 1800
