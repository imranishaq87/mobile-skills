---
name: ui-pro-max
description: "Polish pass for mobile screens beyond baseline UI/UX: visual hierarchy, spacing and type rhythm, Material 3 and Apple HIG conventions (including Liquid Glass), touch feedback, haptics, gestures, motion, adaptive layouts, with screen review checklist and before/after examples for Compose, SwiftUI and Compose Multiplatform"
license: "Apache-2.0"
metadata:
  author: "Mobile-Skills Project"
  version: "1.0.0"
  provider: "Mobile-Skills"
  agent_version: "1.0"
---

# UI Pro Max: Mobile Polish Pass

## Core Principle

`ui-ux` makes a screen correct (states, accessibility plumbing, navigation). This skill is the craft layer applied after a screen works. Load `ui-ux` first if the screen is not yet correct.

1. **One focal point per screen**: the eye lands on one thing first, then follows a clear order.
2. **Space and tone before lines**: group by proximity and surface tone; dividers last.
3. **Few styles, used by role**: vary by type role and weight, not by inventing sizes or colours.
4. **Feedback proportional to meaning**: every touch responds; haptics and motion mark only what changed meaning.
5. **Motion is a token**: springs and durations come from the theme; Reduce Motion is honoured.
6. **Platform material and conventions first**: custom glass, blur or shadows only where the system has none.

## Procedure

### 1. When to Use This and the Polish-Pass Workflow

| Situation | Use |
|---|---|
| Missing states, fails TalkBack or VoiceOver | `ui-ux` first |
| Works but looks generic, flat, cramped or noisy | this skill |
| Tokens, theme objects, component APIs | `design-systems` |
| Jank, heavy recomposition | `performance` |

Workflow, in this order (each step can be skipped if nothing is found):

1. **Inventory**: list every text style, colour, radius, spacing value and animation; more than 4 text styles or 3 radii is a smell (recommendation).
2. **Hierarchy squint test**: blur a screenshot. Can you still tell the primary action, title and groups? If not, fix section 2.
3. **Spacing and type pass**: snap to one scale, group by proximity, assign type roles (section 3).
4. **State and feedback pass**: pressed, focused, selected and disabled look different; add haptics only for discrete meaning (section 5).
5. **Motion pass**: animate what changes meaning, take specs from the theme, handle Reduce Motion (section 6).
6. **Adaptive pass**: wide windows, large text, landscape (section 7).
7. **Accessibility re-check**: polish often breaks contrast, target size and focus order; re-run the `ui-ux` checklist.
8. **Before/after capture**: light and dark, default and largest text; attach to the pull request.

### 2. Visual Hierarchy

Levers, strongest first (recommendation for the ordering; the individual APIs are documented):

| Lever | Compose | SwiftUI | Use for |
|---|---|---|---|
| Size | `MaterialTheme.typography.*` roles | text styles (`.title2`, `.body`) | object title vs content |
| Weight | `FontWeight` on a type role | `.fontWeight`, `.bold()` | emphasis inside one size |
| Colour role | `onSurface` vs `onSurfaceVariant` | `.primary` vs `.secondary` | content vs metadata |
| Space | `Arrangement.spacedBy`, padding | stack `spacing`, `padding` | grouping and separation |
| Position | top and start first | top and leading first | importance order (HIG layout guidance) |
| Elevation / surface | surface containers, `tonalElevation` | materials, grouped backgrounds | layers |

- **One primary action per screen** (recommendation). Tiers: filled `Button` or `ExtendedFloatingActionButton` (highest), `FilledTonalButton` or `OutlinedButton` (medium), `TextButton` (low). SwiftUI: `.borderedProminent` for the primary, `.bordered` or plain for the rest.
- Metadata goes in the quieter colour role, not an invented size.
- Material 3 emphasis comes from colour pairs (`surface` with `onSurfaceVariant`) and weight changes; do not hand-pick greys.

| Symptom | Fix |
|---|---|
| Everything the same size and weight | assign roles: title (`titleMedium` / `.headline`), content (`bodyMedium` / `.body`), metadata (`labelMedium` or `bodySmall` / `.subheadline` + `.secondary`) |
| Two filled buttons side by side | demote one to tonal or outlined |
| Lines between every row | use gaps and surface tone; keep dividers for dense lists |

### 3. Spacing and Type Rhythm

**Spacing (recommendation)**: base 4, step 8; scale 4 / 8 / 12 / 16 / 24 / 32 / 48 in one theme file (token layers: `design-systems`). Roles: icon-to-text 8, row vertical padding 12 to 16, between groups 24. Gap between groups at least 2x the gap inside a group. The HIG layout page states no numeric iOS margins: do not cite "16 pt margins" as Apple's number. Align to one leading edge and keep one horizontal screen margin token.

**Material 3 type roles** (verified): five roles (display, headline, title, body, label) in three sizes, 15 styles: `MaterialTheme.typography.displayLarge` through `labelSmall`. The Android doc lists, for example, `titleMedium` 16/24 (Medium), `bodyLarge` 16/24, `bodyMedium` 14/20, `labelSmall` 11/16; the default font on current versions is not verified. A product usually needs fewer than 15, and `Typography(...)` accepts only the styles you override. Material3 1.5.0 added `Typography` overloads taking `defaultFontFamily`.

**HIG text styles** (verified): Large Title, Title 1, 2, 3, Headline, Body, Callout, Subhead, Footnote, Caption 1, 2; at the default size Body is 17/22 pt, Headline 17 Semibold, Footnote 13/18. System font is SF Pro (variable, dynamic optical sizes: do not embed it). HIG advises avoiding Ultralight, Thin, Light.

| Task | Compose | SwiftUI |
|---|---|---|
| Role styling | `Text(style = MaterialTheme.typography.titleMedium)` | `.font(.title2.weight(.semibold))` |
| Steady digits | `TextStyle` font feature `"tnum"` (known option, not verified in docs) | `.monospacedDigit()` (iOS 15) |
| Counting numbers | `AnimatedContent` on the value | `.contentTransition(.numericText())` (iOS 16) |

**Dynamic Type and font scaling traps**
- HIG: when text grows, not every element should grow (tab titles stay small); stack inline items, reduce columns, keep primary content on top.
- Compose font scaling is non-linear (scalable-content doc); never fix text container heights; at large scale switch `Row` to a stacked layout and give text `Modifier.weight(1f)`.
- SwiftUI: prefer `ViewThatFits` (horizontal layout with a vertical fallback) over `dynamicTypeSize` caps; use `@ScaledMetric` for sizes tied to text; custom fonts need `Font.custom(_, size:, relativeTo:)`.

### 4. Platform Conventions: Material 3 vs HIG

| Area | Material 3 (Compose) | HIG (SwiftUI) | Polish rule |
|---|---|---|---|
| Top-level navigation | `NavigationBar`, rail or drawer; `NavigationSuiteScaffold` picks bar vs rail (artifact `material3-adaptive-navigation-suite`) | `TabView`; `.tabViewStyle(.sidebarAdaptable)` (iOS 18) for sidebar on large screens | do not mirror one platform's bar on the other |
| Secondary content | `ModalBottomSheet` | `.sheet` + `.presentationDetents` | iOS half sheets are inset and become more opaque when expanded (adopting-Liquid-Glass article); remove custom sheet backgrounds |
| Emphasis tiers | filled, tonal, outlined, text buttons | `.borderedProminent`, `.bordered`, plain; `.glass`, `.glassProminent` (iOS 26) | one primary per screen |
| Surfaces | tonal colour overlays plus shadow (`Surface(tonalElevation, shadowElevation)`) | materials (`ultraThin` to `thick`) in the content layer; Liquid Glass for controls and navigation | elevation by tone on Android, by material on iOS |
| Shape | five-step `Shapes` scale plus `RectangleShape`, `CircleShape`; the doc's 4/8/12/16/24 dp are sample values, not library defaults | `ConcentricRectangle` + `containerShape(_:)` (iOS 26) | one corner family per surface level; never three radii in one view |
| Icons | one vector family, tint `onSurfaceVariant` | SF Symbols: `.hierarchical` for icon rows, `.palette` for brand accents, `variableValue` for real quantities (iOS 16) | no emoji icons |

**Liquid Glass (iOS 26, all APIs below shown as 26.0 unless stated)**
- Standard bars, sheets, popovers and controls adopt it automatically with the latest SDK. Remove custom backgrounds in split views, tab bars and toolbars (they fight the scroll edge effect). Test with Reduce Transparency and Reduce Motion.
- HIG: Liquid Glass is the functional layer (controls, navigation), not the content layer. Exception: transient interactive knobs. Use `.clear` only over visually rich media; consider about a 35% dim behind clear glass over bright content.
- Custom controls: `glassEffect(_ glass: Glass = .regular, in:)` (default `Capsule`), applied after other appearance modifiers. Configs: `.regular`, `.clear`, `.identity`, `.tint(_:)`, `.interactive(_:)`. Group neighbours in `GlassEffectContainer(spacing:)`; morph with `glassEffectID(_:in:)` and a namespace. Apple: limit simultaneous effects (performance).
- Glass has no inherent colour: tint only the primary action's background, not several controls.
- Related: `scrollEdgeEffectStyle(_:for:)` (`.soft`, `.hard`), `tabBarMinimizeBehavior(.onScrollDown)` (iPhone only), `backgroundExtensionEffect()`.
- **Fallbacks**: gate with `if #available(iOS 26, *)` and use `.ultraThinMaterial` or a solid surface below (recommendation). `UIDesignRequiresCompatibility` (Info.plist) temporarily opts out; treat it as a migration aid. Custom `glassEffect` under Reduce Transparency: not documented, test it.

**Material 3 Expressive status (read 2026-12-25)**
- `androidx.compose.material3` stable **1.5.0** (Nov 18 2026); alpha **1.6.0-alpha03** (Dec 16 2026).
- 1.5.0 notes say the Expressive theming graduated. Compiled against material3 1.5.0: top-level `expressiveLightColorScheme()` (light only; no dark variant was found) and the composable `MaterialExpressiveTheme(colorScheme, motionScheme, shapes, typography, content)` exist. The release-note names `MaterialTheme.expressiveLightColorScheme` and `MaterialTheme.materialExpressTheme` did not resolve; use the names above and check the current reference.
- In 1.5.0: `MotionScheme`, `ToggleButton` family, `SplitButton`, `ButtonGroup`, wavy progress indicators, `FloatingToolbar`.
- Still experimental in 1.5.0: `LoadingIndicator`, `ContainedLoadingIndicator`, `MaterialShapes`. Re-check before shipping.

### 5. Touch Feedback, Haptics and Gestures

**Touch feedback**
- Compose: `clickable` gives ripple and focus; state comes from `MutableInteractionSource` (`collectIsPressedAsState()`). Expose `interactionSource: MutableInteractionSource? = null` on interactive components. Custom feedback uses `IndicationNodeFactory` returning a `DrawModifierNode`.
- Never change layout size on press. Scale only card-like surfaces (about 0.92 to 0.96, recommendation) inside `graphicsLayer { }`.
- SwiftUI: a custom `ButtonStyle` reads `configuration.isPressed`; animate scale or opacity with `.snappy` (recommendation).
- Targets: keep the `ui-ux` minimums; `minimumInteractiveComponentSize()` reserves the space.

**Haptics: one haptic per meaning**

| Meaning | Compose `HapticFeedbackType` (via `LocalHapticFeedback.current.performHapticFeedback`) | SwiftUI `SensoryFeedback` |
|---|---|---|
| Toggle on / off | `ToggleOn` / `ToggleOff` | `.selection` (recommendation) |
| Picker or discrete slider tick | `SegmentTick`; many choices `SegmentFrequentTick` | `.selection` |
| Gesture threshold (pull to refresh, swipe action) | `GestureThresholdActivate` | `.impact` |
| Long press opens menu | `LongPress` | `.impact` (standard controls already play haptics) |
| Success / failure | `Confirm` / `Reject` | `.success` / `.error`; `.warning` |

- Verified: `LongPress` since 1.0.0; `Confirm`, `ContextClick`, `GestureEnd`, `GestureThresholdActivate`, `Reject`, `SegmentFrequentTick`, `SegmentTick`, `ToggleOff`, `ToggleOn`, `VirtualKey` since 1.8.0; `KeyboardTap` since 1.9.0. Android API-level support per effect is not verified.
- SwiftUI `sensoryFeedback(_:trigger:)` is iOS 17+; it fires when an `Equatable` trigger changes. UIKit generators are iOS 10+.
- HIG: complement visuals, match intensity to the animation, avoid overuse. Never haptic on scroll or every tap, and never as the only signal (recommendation).

**Gestures**

| Need | Compose | SwiftUI |
|---|---|---|
| Swipe to delete or archive | `SwipeToDismissBox` (docs prefer it) | `.swipeActions(edge:allowsFullSwipe:)` |
| Raw drag (one axis, free 2D) | `Modifier.draggable`, `draggable2D` | `DragGesture` |
| Snap between positions | `Modifier.anchoredDraggable` | `interactiveSpring` plus detents |
| Gesture conflicts | nested scroll, anchors | `simultaneousGesture`, `highPriorityGesture` |

- Every gesture needs a visible control or accessibility action alternative (see `ui-ux`).
- Destructive swipe: colour, revealed icon, undo (recommendation). Read `state.requireOffset()` inside `Modifier.offset { }`.

### 6. Motion

**Defaults**
- Compose uses spring by default; springs are interruptible (they carry velocity). `tween` for fades and colour.
- Material3 1.5.0 `MotionScheme`: `MaterialTheme.motionScheme` with `expressive()` (hero and prominent elements) and `standard()` (utilitarian, recurring). Six specs: `defaultSpatialSpec()`, `fastSpatialSpec()`, `slowSpatialSpec()`, `defaultEffectsSpec()`, `fastEffectsSpec()`, `slowEffectsSpec()`. Spatial specs for position and size; effects specs for colour and alpha. Prefer these over literals once on 1.5.0.
- SwiftUI presets: `.smooth` (no bounce), `.snappy` (small bounce), `.bouncy` (more); `smooth(duration:extraBounce:)` defaults 0.5 and 0.0; `interactiveSpring(response:dampingFraction:blendDuration:)` for gesture-driven motion. In the iOS 26 SDK interface the presets carry no `@available` and typechecked for deployment targets 14 to 17 (the `Spring` struct itself is iOS 17); runtime behaviour below iOS 17 was not run.
- Recommendation: `.smooth` for transitions, `.snappy` for toggles and selection, `.bouncy` only for celebration.

| Feel (recommendation) | Duration |
|---|---|
| Micro feedback | 100 to 150 ms |
| Enter / exit | 200 to 300 ms |
| Large layout change | 300 to 400 ms |

**Reduce motion**
- iOS: `@Environment(\.accessibilityReduceMotion)`. HIG: tighten springs, track gestures directly, avoid z-depth animation, replace x/y/z moves with fades, avoid animating blurs. Keep haptics when motion is removed.
- Android: no Compose reduce-motion local was found; check `ANIMATOR_DURATION_SCALE` as in `ui-ux`.

**Avoid recomposition while animating** (verified): pass `() -> T` providers and use lambda modifiers: `Modifier.offset { }` (layout phase), `drawBehind { }` and `graphicsLayer { }` (draw phase). Animate colour with `animateColorAsState` read in `drawBehind`. Animate shadow via `graphicsLayer { shadowElevation }`. Put `animateContentSize()` before size modifiers. Never write state during composition.

**Content transitions**
- Compose: `AnimatedVisibility` removes the node when done (alpha-only hiding leaves it visible to screen readers); `AnimatedContent`, `Crossfade`, `updateTransition`.
- Shared elements: `SharedTransitionLayout`, `Modifier.sharedElement` and `sharedBounds` with `rememberSharedContentState(key)`. Use data-class keys, append the item id in lists, prefer `sharedBounds` for text and container transforms, put non-shared modifiers before. Limits: no `AndroidView` interop (so no `Dialog` or `ModalBottomSheet`). A "stable since" version is not verified.
- SwiftUI zoom (iOS 18): `matchedTransitionSource(id:in:)` on the source and `navigationTransition(.zoom(sourceID:in:))` on the destination; keep ids stable and unique. `matchedGeometryEffect` (iOS 14) is the older tool. Reduce Motion fallback for zoom: not verified.
- SF Symbols: `symbolEffect(.bounce, value:)` (iOS 17) for one-shot confirmation; `.wiggle`, `.breathe`, `.rotate` need iOS 18. No looping effects on reading screens (recommendation). Draw On/Off: not verified, check docs.

### 7. Adaptive and Responsive Polish

| Content | Compose canonical layout | Notes (verified) |
|---|---|---|
| List plus detail | `ListDetailPaneScaffold`, `NavigableListDetailPaneScaffold` with `rememberListDetailPaneScaffoldNavigator<T>()`, `AnimatedPane` | keep detail visible when narrowing, selected item marked on widening |
| Equivalent items | feed: `LazyVerticalGrid(GridCells.Adaptive(minSize = 180.dp))` | headers via `maxLineSpan`; larger items for emphasis |
| Main plus helper content | `SupportingPaneScaffold`, `NavigableSupportingPaneScaffold` | compact: below or in sheet; medium 50/50; expanded 70/30 |
| Top-level nav | `NavigationSuiteScaffold` | bar when width or height is compact; rail otherwise; `layoutType` to override |

- Artifacts: `androidx.compose.material3.adaptive:adaptive`, `:adaptive-layout`, `:adaptive-navigation` (stable 1.3.0). Whether `@OptIn(ExperimentalMaterial3AdaptiveApi::class)` is still needed is not verified: let the compiler tell you.
- Max content width (recommendation): about 600 to 720 dp for text-heavy content via centred `Modifier.widthIn(max = ...)`; iPad: `frame(maxWidth:)` or `containerRelativeFrame`.
- SwiftUI: `NavigationSplitView` (iOS 16, two or three columns), `ViewThatFits` (iOS 16), size classes describe space not device; keep functionality the same across classes.
- Edge-to-edge: give lazy lists `contentPadding = innerPadding` (not outer `padding`) so content scrolls behind bars without clipping.

### 8. Compose Multiplatform Realities

- CMP 1.13.0 (22 December 2026) notes cover iOS credential autofill prompts (partial in 1.13.0, full support expected in 1.13.1) and interop preferred-size reporting (`PreferredSizeReportingStrategy`).
- `HapticFeedbackType` and `LocalHapticFeedback` are in the common source set, but whether each constant produces feedback on iOS is **not verified**. Put haptics behind an interface or `expect/actual` and call `sensoryFeedback` or UIKit generators natively where feel matters (see `kmp-shared-core`).
- Not verified on iOS under CMP: safe-area and inset APIs, back gesture, native-feeling scroll physics, accessibility parity, Liquid Glass look. Material components will not become Liquid Glass; do not expect it.
- Decision: if polish depends on platform material (glass, sheets, zoom), keep the screen native SwiftUI; share Compose for near-identical, content-driven screens.

### 9. Before/After Examples (typechecked, see Verification Markers)

**9.1 Compose: hierarchy and roles**
```kotlin
// BEFORE: one size, hard-coded colours
Row(Modifier.clickable { onOpen() }.padding(10.dp)) {
    Text(order.title, fontSize = 18.sp, color = Color.Black)
    Text(order.date, fontSize = 18.sp, color = Color.Gray)
}
// AFTER: roles, metadata in onSurfaceVariant, labelled click, 72 dp row
Row(
    modifier.fillMaxWidth()
        .clickable(onClickLabel = stringResource(R.string.open_order), onClick = onOpen)
        .heightIn(min = 72.dp).padding(horizontal = 16.dp, vertical = 12.dp),
    verticalAlignment = Alignment.CenterVertically,
    horizontalArrangement = Arrangement.spacedBy(16.dp),
) {
    Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(4.dp)) {
        Text(order.title, style = MaterialTheme.typography.titleMedium)
        Text(order.date, style = MaterialTheme.typography.bodyMedium,
            color = MaterialTheme.colorScheme.onSurfaceVariant)
    }
}
```

**9.2 Compose: elevation by tone**
```kotlin
// BEFORE: grey literal plus shadow, wrong in dark theme
Box(Modifier.shadow(8.dp, RoundedCornerShape(12.dp)).background(Color(0xFFF2F2F2)).padding(16.dp)) { content() }
// AFTER: surface role, shape token, tonal elevation
Surface(shape = MaterialTheme.shapes.large, tonalElevation = 1.dp,
    color = MaterialTheme.colorScheme.surfaceContainerLow) {
    Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) { content() }
}
```

**9.3 SwiftUI: styles, steady digits, pressed state, haptic**
```swift
// BEFORE: fixed sizes, no pressed state
Text("$\(amount)").font(.system(size: 34, weight: .bold))
Button("Save") { save() }.padding().background(Color.blue).foregroundColor(.white).cornerRadius(12)

// AFTER
Text(amount, format: .currency(code: "USD"))
    .font(.largeTitle.bold()).monospacedDigit()
    .contentTransition(.numericText())
    .animation(.smooth, value: amount)

struct PressableStyle: ButtonStyle {
    func makeBody(configuration: Configuration) -> some View {
        configuration.label
            .padding(.horizontal, 20).padding(.vertical, 12)
            .background(.tint, in: .rect(cornerRadius: 12))
            .foregroundStyle(.white)
            .scaleEffect(configuration.isPressed ? 0.96 : 1)
            .animation(.snappy, value: configuration.isPressed)
    }
}
Button("Save") { saved.toggle() }
    .buttonStyle(PressableStyle())
    .sensoryFeedback(.success, trigger: saved)
```

**9.4 SwiftUI: glass with fallback, zoom transition**
```swift
@ViewBuilder var toolRow: some View {
    if #available(iOS 26, *) {
        GlassEffectContainer(spacing: 12) {
            HStack(spacing: 12) {
                ForEach(tools) { Image(systemName: $0.icon).frame(width: 44, height: 44)
                    .glassEffect(.regular.interactive(), in: .circle) }
            }
        }
    } else {
        HStack(spacing: 12) {
            ForEach(tools) { Image(systemName: $0.icon).frame(width: 44, height: 44)
                .background(.ultraThinMaterial, in: Circle()) }
        }
    }
}
// Needs deployment target iOS 18+ (typecheck fails at 17), or wrap in `if #available(iOS 18, *)`
NavigationLink(value: item) { Thumbnail(item) }.matchedTransitionSource(id: item.id, in: ns)
.navigationDestination(for: Item.self) { DetailView(item: $0).navigationTransition(.zoom(sourceID: $0.id, in: ns)) }
```

### 10. Screen Review Checklist (score 0 or 1; polish-specific, see `ui-ux` section 9 for correctness)

| # | Check | Score |
|---|---|---|
| 1 | Squint test: primary action and title identifiable; one primary action | |
| 2 | At most 4 text styles, no hard-coded sizes or colours | |
| 3 | One spacing scale; gaps between groups at least 2x gaps inside | |
| 4 | Metadata in quiet colour role; at most 2 corner radii per view | |
| 5 | Pressed, focused, selected, disabled visibly different, no layout shift | |
| 6 | Haptics only on discrete meaning, each with a visual twin | |
| 7 | Motion uses theme specs, one focal animation, Reduce Motion path exists | |
| 8 | Animated values read in lambdas; no recomposition per frame | |
| 9 | Wide window: content width capped or a canonical layout used | |
| 10 | iOS 26 glass only on custom floating controls, fallback present | |
| 11 | Dark theme separation comes from tone, not shadow only | |
| 12 | Re-run of `ui-ux` accessibility checks after polish | |

Scoring (recommendation): 11 to 12 ship; 8 to 10 fix the misses; below 8 return to section 2.

### 11. Common Mistakes

| Mistake | Why it hurts | Fix |
|---|---|---|
| Glass behind body content | HIG: content layer is not glass | system materials in content |
| Tinting every glass control | colour competes | tint the primary action only |
| Haptic on every tap | habituation, noise | one haptic per meaning |
| Looping `symbolEffect` | distracts, ignores Reduce Motion | `value:` one-shots |
| `Modifier.offset(y = dp)` fed by animated state | recomposes per frame | lambda `offset { }` |

## Topic Router

- **accessibility plumbing / states / navigation / forms / checklist** -> `ui-ux`
- **design tokens / theming / component APIs** -> `design-systems`
- **android**: Compose, Material 3 setup -> `android-fundamentals`
- **ios**: SwiftUI, project setup -> `ios-fundamentals`
- **kmp**: shared UI, expect/actual -> `kmp-shared-core`
- **performance**: jank, recomposition -> `performance`
- **architecture**: UiState, effects, modules -> `mobile-architecture`

## References

- Material 3 in Compose: https://developer.android.com/develop/ui/compose/designsystems/material3
- Compose shared elements: https://developer.android.com/develop/ui/compose/animation/shared-elements
- HapticFeedbackType: https://developer.android.com/reference/kotlin/androidx/compose/ui/hapticfeedback/HapticFeedbackType
- Material3 releases: https://developer.android.com/jetpack/androidx/releases/compose-material3
- Apple HIG: https://developer.apple.com/design/human-interface-guidelines
- Adopting Liquid Glass: https://developer.apple.com/documentation/technologyoverviews/adopting-liquid-glass
- Compose Multiplatform 1.13.0: https://kotlinlang.org/docs/multiplatform/whats-new-compose-113.html

## Verification Markers
verified-for: ["android", "ios", "compose-multiplatform"]
passes-linter: true
compile-test: false
reviewed-by: "Mobile-Skills Project"
note: "v1.0.0 drafted from sources read 2026-12-25: developer.android.com pages via fetch summaries and release-note text greps, Apple pages via their DocC JSON. Review pass 2026-12-25: the two Compose snippets in section 9 and about 60 named Compose and Material 3 APIs compiled in a scratch project (AGP 9.4.0, Compose BOM 2026.12.00, material3 1.5.0, adaptive 1.3.0; existence only, not the since-version claims), and the two SwiftUI snippets typechecked with Xcode 26.5 against stubs (the zoom transition needs iOS 18). Nothing was run on a device, emulator or simulator. Unverified: m3.material.io token values, official Android haptics guide, haptics and insets on iOS under Compose Multiplatform, adaptive OptIn requirement, shared-element stable version, Compose reduce-motion API, sensoryFeedback with system haptics off, Draw On/Off symbol effects, runtime behaviour of spring presets below iOS 17, haptic since-versions. Check API names against current docs before relying on them."

## Token Impact
estimated-tokens: 6464
baseline-without-skill: 2000
