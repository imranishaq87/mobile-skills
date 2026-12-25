# Mobile-Skills

## What This Is

Mobile-Skills is a curated, modular collection of specialist skills for AI coding agents working on mobile development — Android, iOS, Kotlin Multiplatform (KMP), SwiftUI, and cross-platform engineering. Each skill teaches a concrete, reusable pattern or procedure with verifiable outcomes.

## What This Is Not

- A monolithic prompt or single-file context dump
- A replacement for platform documentation
- A framework that forces architectural opinions onto your project
- A set of skills that must all be loaded together

## Five Mandatory Product Pillars

1. **Specialist Knowledge** — Modular, independently useful skills covering mobile development fundamentals, UI/UX, Kotlin/KMP, Android, Swift/iOS, and performance
2. **Hierarchical Knowledge Navigation & Progressive Loading** — Single entry point → category index → skill → references on demand; never load everything by default
3. **AI Efficiency & Smart Model Router** — Task classification → capability requirements → model selection → cheapest sufficient model (planned, not yet implemented)
4. **Engineering Workflows** — Measurable quality gates, independent review, token measurement, release process
5. **Agent Integration** — Portable SKILL.md format with Codex (AGENTS.md), Claude Code (CLAUDE.md), and Cursor (.cursor/rules/) adapters

## Fourteen Skills

| # | Skill | Path | Core Focus |
|---|-------|------|------------|
| 1 | Mobile Development Fundamentals | `skills/fundamentals/SKILL.md` | Cross-platform practice: lifecycle and constraints, architecture, testing, debugging, code review, dependencies, CI/CD and release, observability |
| 2 | UI/UX Engineering | `skills/ui-ux/SKILL.md` | Material 3 and HIG patterns, Compose and SwiftUI state, Compose Multiplatform decision, accessibility, forms and recovery, adaptive layouts, UI testing |
| 3 | Kotlin Basics for Mobile | `skills/kotlin-basics/SKILL.md` | Null safety, data/sealed/value classes, collections, coroutines and Flow, generics, Java and Swift interop |
| 4 | Kotlin Multiplatform Shared Core | `skills/kmp-shared-core/SKILL.md` | What to share, source sets and Gradle, interfaces vs expect/actual, Ktor, SQLDelight/Room, shared state, iOS framework integration |
| 5 | Android Fundamentals | `skills/android-fundamentals/SKILL.md` | Components and lifecycle, Compose app architecture, ViewModel and state, Navigation, Room, WorkManager, permissions, Hilt, Gradle, testing |
| 6 | Swift Basics for Mobile | `skills/swift-basics/SKILL.md` | Optionals, structs/classes/enums, protocols and generics, errors and Codable, async/await, actors and Sendable (Swift 6), ARC |
| 7 | iOS Fundamentals | `skills/ios-fundamentals/SKILL.md` | Xcode setup, app lifecycle, SwiftUI state and Observation, NavigationStack, SwiftData, URLSession, background tasks, SPM, Swift Testing, distribution |
| 8 | Performance Profiling Basics | `skills/performance/SKILL.md` | Measure-first practice: startup, jank, hangs, memory, battery; Macrobenchmark, Instruments, MetricKit, regression guards |
| 9 | Mobile Architecture | `skills/mobile-architecture/SKILL.md` | MVVM vs MVI, state and one-off effects, layers, modularisation, dependency injection, concurrency ownership, offline-first sync, KMP boundaries, feature flags |
| 10 | Design Systems for Mobile | `skills/design-systems/SKILL.md` | Design tokens, theming, typography, component APIs, token pipelines (DTCG), design-to-code with Figma |
| 11 | Mobile Delivery | `skills/mobile-delivery/SKILL.md` | Gradle speed, signing, R8, Play releases; Xcode archive/export, certificates, TestFlight, App Store, XCFrameworks; CI/CD |
| 12 | UI Pro Max | `skills/ui-pro-max/SKILL.md` | Polish pass after a screen works: visual hierarchy, spacing and type rhythm, Material 3 and HIG conventions, haptics, gestures, motion, adaptive layouts, review checklist |
| 13 | Reverse Engineering | `skills/reverse-engineering/SKILL.md` | Authorised analysis of inherited or unfamiliar apps: scope and boundaries, architecture and dependency discovery, Android and iOS inspection, symbolication, migration planning |
| 14 | Mobile Testing | `skills/mobile-testing/SKILL.md` | Test layer choice, fakes and seams, runTest and Turbine, Swift Testing and XCTest, Compose and XCUITest, Room/WorkManager/SwiftData/network tests, KMP commonTest, screenshot tests, flaky-test triage, CI test tiers, characterization tests |

## How to Discover Relevant Knowledge

### 1. Start Here
Read this file (`SKILL_ROOT.md`). It is the single entry point.

### 2. Classify Your Task
Match your task to a category using the **Topic Router** signals below:

| Signal | Category | Primary Skill |
|--------|----------|---------------|
| `android` | Android platform | `android-fundamentals` |
| `ios` / `swift` / `swiftui` | iOS platform | `ios-fundamentals` / `swift-basics` |
| `kmp` / `multiplatform` / `expect/actual` | Kotlin Multiplatform | `kmp-shared-core` |
| `kotlin` / `coroutines` / `flow` | Kotlin language | `kotlin-basics` |
| `ui` / `compose` / `material` / `accessibility` | UI/UX | `ui-ux` |
| `performance` / `profiling` / `bottleneck` / `benchmark` | Performance | `performance` |
| `lifecycle` / `build` / `distribution` / `observability` | Mobile fundamentals | `fundamentals` |
| `architecture` / `mvvm` / `mvi` / `modularization` / `dependency injection` / `offline-first` | App structure | `mobile-architecture` |
| `design token` / `design system` / `theming` / `typography` / `figma` | Design systems | `design-systems` |
| `visual hierarchy` / `polish` / `liquid glass` / `haptic feedback` | UI polish | `ui-pro-max` |
| `reverse engineering` / `unfamiliar app` / `inherited app` / `apkanalyzer` / `retrace` | Understanding existing apps (own or authorised) | `reverse-engineering` |
| `unit test` / `help me test` / `turbine` / `runtest` / `swift testing` / `xcuitest` / `compose ui test` / `flaky test` / `snapshot test` / `characterization test` | Writing and fixing tests, test CI | `mobile-testing` |
| `signing` / `r8` / `xcodebuild` / `fastlane` / `provisioning` / `github actions` / `staged rollout` | Build, signing, release, CI/CD | `mobile-delivery` |

### 3. Load the Primary Skill Only

Load **only the skill file** matching your primary signal:
```
skills/<category>/SKILL.md
```

### 4. Follow the Skill's Topic Router
Each skill contains a **Topic Router** section that maps sub-signals to other skills. Load those **only if your task requires them**.

### 5. Load References on Demand
Each skill has a **References** section with authoritative links. Load these only when you need deeper detail.

## Progressive Loading — Default Behavior

```
SKILL_ROOT.md (this file, ~2,634 tokens)
    ↓
Category skill (e.g., fundamentals/SKILL.md, ~4,252 tokens; range 3,404 to 5,433)
    ↓
Sub-skill via Topic Router (only if needed, same range)
    ↓
References (only if needed, external links)
```

**Do not load all skills by default.** Load one, follow its router, stop when your task is solved.

## Cross-Skill Dependencies

Some skills reference others. The Topic Router in each skill documents these explicitly:

- `fundamentals` → `android-fundamentals`, `ios-fundamentals`, `kmp-shared-core`, `kotlin-basics`, `swift-basics`, `ui-ux`, `performance`
- `ui-ux` → `android-fundamentals`, `ios-fundamentals`, `kmp-shared-core`, `kotlin-basics`, `swift-basics`, `performance`
- `kotlin-basics` → `android-fundamentals`, `kmp-shared-core`, `swift-basics`, `ui-ux`, `performance`, `fundamentals`
- `swift-basics` → `ios-fundamentals`, `kmp-shared-core`, `kotlin-basics`, `ui-ux`, `performance`, `fundamentals`
- `android-fundamentals` / `ios-fundamentals` → each other's counterpart, language skill, `ui-ux`, `performance`, `fundamentals`, `kmp-shared-core`
- `kmp-shared-core` → `kotlin-basics`, `swift-basics`, `android-fundamentals`, `ios-fundamentals`, `ui-ux`, `fundamentals`
- `performance` → `android-fundamentals`, `ios-fundamentals`, `ui-ux`, `kmp-shared-core`, `fundamentals`
- `mobile-architecture` → `fundamentals`, `android-fundamentals`, `ios-fundamentals`, `kmp-shared-core`, `kotlin-basics`, `swift-basics`, `ui-ux`
- `design-systems` → `ui-ux`, `android-fundamentals`, `ios-fundamentals`, `kmp-shared-core`, `performance`
- `mobile-delivery` → `fundamentals`, `android-fundamentals`, `ios-fundamentals`, `kmp-shared-core`, `performance`, `mobile-architecture`

## When Relevant Knowledge Is Missing

If no skill covers your task:

1. Check if a **Reference** in the nearest skill links to authoritative documentation
2. Consult platform docs directly (Android Developer Guide, iOS Developer Library, Kotlin Multiplatform docs)
3. Document the gap — this informs future skill development

## Evidence Levels — Distinguish Clearly

| Level | Meaning |
|-------|---------|
| **Documented** | Design, specification, or plan exists |
| **Implemented** | Code/file exists in repository |
| **Inspected** | Content has been read and verified by a human or agent |
| **Executed** | Skill-assisted task has been run |
| **Passed** | Quality gates passed (linter, compile, tests) |
| **Device-validated** | Verified on physical device or simulator |

**Only claim levels supported by evidence.** This project distinguishes estimates from measurements.

## Smart Model Router (Planned)

A provider-neutral model selection system is **planned as a core capability** (Pillar 3). It is **not yet implemented**.

When implemented, it will:
- Classify tasks by complexity and capability requirements
- Map to verified model capabilities and current pricing
- Select the cheapest sufficient model for each task
- Respect user provider subscriptions, quotas, and preferences
- Explain its recommendation with uncertainty handling

**Do not assume this capability exists.** Use your current model and provider.

## Token Efficiency

| Approach | Estimated Tokens |
|----------|-----------------|
| Load all 14 usable skills + root | ~79,141 |
| Load root + 1 primary skill | ~6,886 |
| Load root + primary + 1 sub-skill | ~11,138 |
| Load root + primary + references | same as root + primary (references are external links) |

All figures are bytes/4 estimates, not tokenizer measurements.

**Default: root + one primary skill.** This is about 86% less than loading everything.

## Portability

All skills use the portable `SKILL.md` format (YAML frontmatter + Markdown sections) described in `README.md`. Agent adapters for Codex, Claude Code, and Cursor are generated by `scripts/agent_adapters.py` (see `AGENTS.md`).

## License

Apache-2.0 — see `LICENSE`. Third-party credits and open items: `NOTICE.md`.

## Source

This project: `https://github.com/Mobile-Skills/mobile-skills` (planned public repository)

---

*Mobile-Skills — Modular mobile development knowledge for AI coding agents*
