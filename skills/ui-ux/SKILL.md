---
name: ui-ux
description: "Mobile UI and UX for Compose, SwiftUI and Compose Multiplatform: layout and adaptive windows, navigation, forms and states, accessibility (TalkBack, VoiceOver, Dynamic Type), touch targets, motion, localisation and UI testing"
license: "Apache-2.0"
metadata:
  author: "Mobile-Skills Project"
  version: "1.1.0"
  provider: "Mobile-Skills"
  agent_version: "1.0"
---

# UI/UX Engineering

## Core Principle

Follow each platform's conventions first, then add cross-platform consistency where it helps users.

1. **Native feel**: use the platform design system (Material 3 on Android, Human Interface Guidelines on iOS).
2. **Every state is designed**: loading, empty, error, offline and success, not just the happy path.
3. **Immediate feedback**: every action gets a visible, accessible response.
4. **Accessibility is part of the component**, not a later pass: labels, roles, text scaling, contrast, target size, motion.
5. **Prevent errors, then make recovery easy**: validate early, confirm destructive actions, offer undo.
6. **Adapt to the window**: phones, tablets, foldables, landscape, split screen, large text, RTL.

## Procedure

### 1. Platform Patterns

**Android (Jetpack Compose + Material 3)**
- Theme: `MaterialTheme(colorScheme, typography, shapes)`. Dynamic color on Android 12+ (API 31): `dynamicLightColorScheme(context)` / `dynamicDarkColorScheme(context)`, with a static fallback scheme below API 31.
- Navigation: `NavigationBar` + `NavigationBarItem` for 3 to 5 top-level destinations on compact width; `NavigationRail` (or a drawer) on medium and expanded widths. Use Navigation Compose with one back stack per top-level destination; do not rebuild the back stack by hand. (`BottomNavigationView` is the View-system widget.)
- Components: `Scaffold` (top bar, snackbar host, FAB), `Snackbar` for transient feedback and undo, `AlertDialog` for confirmations, `ModalBottomSheet` for secondary content.
- Edge-to-edge: apps targeting SDK 35 are drawn edge-to-edge by default. Call `enableEdgeToEdge()` and handle `WindowInsets` (`Scaffold` content padding, `Modifier.windowInsetsPadding`), including the keyboard (`imePadding()`).

**iOS (SwiftUI + HIG)**
- Navigation: `NavigationStack` with `navigationDestination(for:)` and a path for programmatic navigation; `TabView` for top-level sections; `NavigationSplitView` on iPad and large screens. Keep the system back gesture (on Android use predictive back: set `android:enableOnBackInvokedCallback="true"` (the system animations are on by default for apps targeting API 36 on Android 16+), and use `BackHandler`/`PredictiveBackHandler` or `NavigationBackHandler` (androidx.navigationevent) only where you must intercept; prefer your navigation library's built-in back handling): do not hide the back button and replace it with a custom one without keeping swipe-back working.
- Presentation: `.sheet` with `.presentationDetents` for secondary tasks, `.alert` for short messages, `.confirmationDialog` for choosing among actions (including destructive ones), `.swipeActions` on list rows.
- Color: semantic colors (`.primary`, `.secondary`, `Color(.systemBackground)`) and Asset Catalog colors with light, dark and increased-contrast variants. Never hard-code black or white for text or surfaces.
- Layout: respect safe areas; use `ViewThatFits` or `.dynamicTypeSize` limits only where a layout truly cannot adapt.

**Size classes (both)**: Android window size classes are compact (<600dp), medium (600 to 839dp), expanded (840 to 1199dp), large (1200 to 1599dp) and extra-large (>=1600dp); read them with `currentWindowAdaptiveInfo()` from the Material 3 adaptive library (large and extra-large need `supportLargeAndXLargeWidth = true`). A window size class is about the app window, not "is a tablet". iOS uses `horizontalSizeClass` and `verticalSizeClass`. Design the list-detail and navigation changes from these, not from device names.

### 2. Compose State and Structure (Android and Compose Multiplatform)
- Model screen state as one immutable `UiState` (a sealed interface for loading, content, error) exposed by a `ViewModel` as `StateFlow`; collect with `collectAsStateWithLifecycle()` on Android.
- Hoist state: stateless composables take values and callbacks; the caller owns state. `rememberSaveable` for state that must survive rotation and process death; `remember` for cheap derived objects.
- One-off effects (snackbar, navigation) go through `LaunchedEffect(key)` or an event flow consumed once; do not start work in the composable body.
- **Choosing a side-effect API** (official side-effects guide):

| Need | Use | Watch for |
|---|---|---|
| Suspend work tied to the composition (load, collect, show a snackbar) | `LaunchedEffect(keys)`: restarts when a key changes, cancelled on leaving | every variable the block reads is a key or goes through `rememberUpdatedState`; `LaunchedEffect(true)` is a smell |
| Launch from a callback (a click) | `rememberCoroutineScope()` | cancelled when the composable leaves composition |
| Use the latest lambda or value in a long-running effect without restarting it | `rememberUpdatedState(value)` | restarting an effect because a callback changed |
| Register and unregister (listeners, observers) | `DisposableEffect(keys)` | `onDispose { }` must be last and must undo everything |
| Publish Compose state to non-Compose code | `SideEffect` | runs after every successful recomposition |
| Turn an external source into state | `produceState`, or `collectAsStateWithLifecycle()` for a `Flow` | |
| Turn state reads into a `Flow` | `snapshotFlow { state }` | |
| A value derived from state that changes more often than the UI needs | `derivedStateOf` | not for merely combining two states: it adds cost |
- Lazy lists: `LazyColumn { items(list, key = { it.id }) { ... } }`. Stable keys avoid lost state and extra recomposition. `derivedStateOf` for values computed from fast-changing state.
- `Modifier` order matters (`padding` then `background` differs from the reverse). Pass a `modifier: Modifier = Modifier` parameter as the first optional parameter of every reusable composable.

### 3. SwiftUI State and Structure
- `@State` for view-local state, `@Binding` to pass it down, `@Observable` classes (iOS 17+) or `ObservableObject` for shared models, `@Environment` for system values. Own a model with `@State` (iOS 17+) or `@StateObject`; do not create it in `body`.
- Load with `.task { ... }`; it cancels when the view disappears. Use `.task(id:)` to reload on change.
- `List` and `LazyVStack` for long content; give rows stable `Identifiable` ids.
- Avoid heavy work in `body`; extract subviews so only changed parts re-evaluate.

### 4. Cross-Platform UI with Compose Multiplatform
- Shared Compose UI is viable when design can be near-identical; keep screens native (SwiftUI) when platform feel, deep OS integration or an existing iOS UI matters. This is a product decision, not a default.
- Share: theme tokens, state holders, string resources (`Res.string` / `stringResource`), components. Keep behind `expect/actual` or an interface: haptics, share sheets, permissions, file pickers, system insets quirks, and anything that must look native.
- Do not assume Material components match iOS conventions (back gesture, sheets, pickers). Check each shared screen on iOS.
- Check the Compose Multiplatform release notes for your version before relying on a specific API; support differs by target.
- Mapping: `Scaffold` + `NavigationBar` <-> `NavigationStack` + `TabView`; `AlertDialog` <-> `.alert`; `ModalBottomSheet` <-> `.sheet` with detents; `LazyColumn` <-> `List`/`LazyVStack`; `Snackbar` has no native iOS equivalent (use a banner or inline message).

### 5. Accessibility
| Concern | Android (Compose) | iOS (SwiftUI) |
|---|---|---|
| Name | `Image(contentDescription = "...")`; `null` for decorative images; `Modifier.semantics { contentDescription = "..." }` | `.accessibilityLabel("...")`; `.accessibilityHidden(true)` for decoration |
| Group | `Modifier.semantics(mergeDescendants = true)` for a row read as one item | `.accessibilityElement(children: .combine)` |
| Role and state | `Modifier.semantics { role = Role.Button; stateDescription = "..." }`, or use `clickable(role=...)`, `toggleable` | `.accessibilityAddTraits(.isButton)`, `.accessibilityValue("...")`, `.accessibilityHint` only when the label is not enough |
| Text size | `sp` for text; test at 200% font scale; allow wrapping, no fixed heights | text styles (`.font(.body)`); custom fonts with `Font.custom(_, size:, relativeTo:)`; `@ScaledMetric` for sizes tied to text |
| Touch target | at least 48dp (use `minimumInteractiveComponentSize`), about 8dp between targets | 44 x 44 pt default (HIG minimum is 28 pt; keep 44 where space allows) |
| Motion | check `Settings.Global.ANIMATOR_DURATION_SCALE` (0 = animations off) and shorten or skip decorative motion | `@Environment(\.accessibilityReduceMotion)` (UIKit: `UIAccessibility.isReduceMotionEnabled`) |
| Screen readers | TalkBack | VoiceOver |
- Contrast (WCAG 2.x): text 4.5:1 (AA), large text 3:1 (large = 18pt, or 14pt bold), icons and control boundaries 3:1; AAA is 7:1 for text. Do not use color as the only signal (add icon, text or shape).
- Every swipe, drag or reorder gesture needs a visible control or an accessibility action as an alternative (Compose `customActions` in semantics, SwiftUI `.accessibilityAction`); this also satisfies WCAG 2.2 "Dragging Movements".
- Focus order follows reading order; after a dialog closes or an error appears, move accessibility focus to the relevant element.
- Announce changes only when needed (live regions: Compose `liveRegion`, SwiftUI `AccessibilityNotification.Announcement`).
- Verify: Android Accessibility Scanner and TalkBack; Xcode Accessibility Inspector and VoiceOver; test at largest text size, dark mode and increased contrast.

### 6. Forms, Errors and Recovery
- Validate on the client for speed and on the server for truth; show the error next to the field, with a plain-language fix. Do not clear user input on error.
- Right keyboard for the field (`KeyboardOptions` / `.keyboardType`), content type for autofill (`ContentType` / `.textContentType`), and move focus with the IME action. Let password managers, passkeys and paste work, offer a show/hide password toggle, and do not make users re-enter data you already have (WCAG 2.2 accessible authentication and redundant entry).
- Destructive actions: confirm with a clearly named destructive button, or perform then offer undo (Snackbar action on Android, in-app undo on iOS). Prefer undo for frequent actions. Returning to a tab restores scroll and form state; every sheet has a visible close, and a sheet with unsaved edits asks before discarding; do not use a modal for primary navigation.
- Loading: show progress when work exceeds roughly one second; keep content visible while refreshing; skeletons or placeholders for first load. Offline: show cached content with a clear stale/offline indicator and a retry.
- Empty state: say why it is empty and what to do next.

### 7. Adaptive, Localised and Themed UI
- Use start/end (Compose) and leading/trailing (SwiftUI), not left/right; test an RTL locale. Allow roughly 30 to 40% longer text; never concatenate translated fragments.
- Support dark theme and large text from the first screen; keep spacing on a small scale (for example 4, 8, 16, 24 dp or pt) in one theme file.
- Landscape, tablets, foldables and multi-window: avoid locking orientation unless the product needs it (for apps targeting API 36, Android 16 ignores manifest orientation, resizability and aspect-ratio limits on displays with smallest width of 600dp or more; games are exempt; the temporary opt-out is gone when targeting API 37); make lists and forms constrain their max width on wide screens.

### 8. UI Performance and Testing
- Frame budget: about 16.7 ms at 60 Hz, 8.3 ms at 120 Hz. Profile before optimising (`performance` skill): Layout Inspector and Compose recomposition counts on Android, SwiftUI template and Instruments on iOS.
- Images: `Coil` (`AsyncImage`) on Android and Compose Multiplatform; `AsyncImage` or a library such as Nuke or Kingfisher on iOS; request a size close to the displayed size.
- Test behaviour through semantics: Compose `createComposeRule()` with `onNodeWithText` / `onNodeWithContentDescription`; XCUITest with accessibility identifiers. Add screenshot tests for key screens (for example Paparazzi or Roborazzi on Android, snapshot tests on iOS). Accessibility checks can run in tests (Compose accessibility checks, XCUITest accessibility audit); automated checks catch only some issues, so also use a screen reader by hand.

### 9. Pre-delivery Checklist (final pass for any screen)
- Small phone, large tablet or window, landscape and split screen: nothing clipped, content width constrained on wide screens, safe areas and keyboard insets handled.
- Largest text size (200% on Android, accessibility sizes on iOS) and a long-string or RTL locale: text wraps, nothing overlaps or is cut off.
- Light and dark checked separately: contrast in both (text 4.5:1, borders and icons 3:1), colours from theme tokens, dark theme is a tonal re-mapping, not inverted colours; scrims and dividers visible in both.
- Every state exists: loading, empty, error, offline, success; pressed and focus feedback do not change layout size; disabled controls use real disabled semantics, not only lower opacity.
- Screen reader pass (TalkBack, VoiceOver): names, roles, order, focus after dialogs; reduced-motion respected; motion uses shared theme tokens, a new transition cancels the old one, and correctness never depends on an animation ending.
- Icons are vector icons from one family at token sizes (no emoji as icons); decorative icons are hidden from screen readers.

## Topic Router

- **design tokens / theming / component APIs / Figma-to-code** -> `design-systems`
- **polish pass after the screen works: visual hierarchy, spacing and type rhythm, haptics, motion, Liquid Glass** -> `ui-pro-max`
- **android**: Compose, Material 3, manifest and project setup -> `android-fundamentals`
- **ios**: SwiftUI, navigation, project setup -> `ios-fundamentals`
- **kmp**: shared UI, source sets, expect/actual -> `kmp-shared-core`
- **kotlin**: coroutines, Flow, state in the language -> `kotlin-basics`
- **swift**: concurrency, property wrappers -> `swift-basics`
- **performance**: jank, recomposition, memory, profiling -> `performance`

## References

- Material Design 3: https://m3.material.io/
- Android Compose accessibility: https://developer.android.com/develop/ui/compose/accessibility
- Android adaptive layouts and window size classes: https://developer.android.com/develop/ui/compose/layouts/adaptive
- Apple Human Interface Guidelines: https://developer.apple.com/design/human-interface-guidelines
- SwiftUI accessibility: https://developer.apple.com/documentation/swiftui/accessibility
- WCAG 2.x quick reference: https://www.w3.org/WAI/WCAG22/quickref/
- Compose Multiplatform: https://www.jetbrains.com/compose-multiplatform/

## Verification Markers
verified-for: ["android", "ios", "compose-multiplatform"]
passes-linter: true
compile-test: false
reviewed-by: "Mobile-Skills Project"
note: "v1.1.0 rewrote v1.0.0 to correct API names from memory of stable platform docs; no code in this file is compiled or run and no sources were re-fetched in this revision. Check API names against current docs before relying on them."
enrichment-note: "enrichment 2026-12: side-effect table checked against the Compose side-effects guide."

## Token Impact
estimated-tokens: 3926
baseline-without-skill: 2000
