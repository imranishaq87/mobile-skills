---
name: design-systems
description: "Design tokens, theming, typography and component APIs for Compose, SwiftUI and Compose Multiplatform, plus design-to-code workflows with Figma and token pipelines; accessibility and responsive rules expressed as tokens"
license: "Apache-2.0"
metadata:
  author: "Mobile-Skills Project"
  version: "1.0.0"
  provider: "Mobile-Skills"
  agent_version: "1.0"
---

# Design Systems for Mobile

## Core Principle

Screens read semantic tokens; only the theme layer knows raw values.

1. **Reuse before inventing.** List the existing theme, tokens and components in the repo before adding any. A new token or component needs a reason the existing ones cannot serve.
2. **Three layers:** primitive (raw palette and scales), semantic (roles: `surface`, `onSurface`, `error`), component (only where a component truly diverges). App code reads semantic or component tokens, never primitives or literals.
3. **Name by role, not value** (`onSurfaceVariant`, not `grey600`), so a rebrand changes the mapping, not the screens.
4. **Accessibility is a property of the token pair**, tested automatically, not a screen-by-screen review.
5. **Generated design-tool code is a draft.** Map it to your tokens and components and compare it with the design before keeping it.

General UI rules (state, navigation, forms, size classes, the accessibility API table, the pre-delivery checklist) are in `ui-ux`. This skill is about the system underneath: tokens, themes, component contracts and the design-to-code loop. A five-screen app needs a hand-written theme file, not a token pipeline.

## Procedure

### 1. Token Layers and Naming
- Material 3 colour is built from key colours expanded into tonal palettes; roles come in pairs (`primary` / `onPrimary`, `primaryContainer` / `onPrimaryContainer`). Always use a role with its `on` partner; mixing containers (a tertiary container on a primary one) breaks contrast.
- Component tokens only when a component diverges from semantic defaults; Material exposes `XxxDefaults` objects (for example `ButtonDefaults.buttonColors(...)`) for this. Otherwise they multiply without value.
- Typography, shape, spacing, elevation and motion are token families too: a scale (a small fixed set), named by role, defined once. Most products need a reduced version of the 15-style Material type scale.

### 2. Token Source and Pipeline
- **Hand-written** theme code is enough for one app and a small team. **Generate** code from a token file when design and code must stay in sync across platforms (Android, iOS, web) or tokens change often.
- The Design Tokens Community Group (DTCG) JSON format is the interchange format: a W3C Community Group specification, not a W3C Standard; check which version your tooling supports before relying on it. A token is an object with `$value` and optionally `$type`, `$description`, `$deprecated`; names may not start with `$` or contain `{`, `}` or `.`; groups can inherit `$type`; aliases reference another token with `{group.token}`; circular references are errors. Colour values are objects (`colorSpace`, `components`, optional `hex`), not bare strings.
```json
{
  "color": {
    "$type": "color",
    "palette": { "green-600": { "$value": { "colorSpace": "srgb", "components": [0.106, 0.42, 0.227], "hex": "#1B6B3A" } } },
    "success": { "$value": "{color.palette.green-600}", "$description": "Positive status fill" }
  }
}
```
- Generation tools (for example Style Dictionary) need custom transforms for platform units: DTCG dimensions are `px` or `rem`, so `dp`, `sp` and `pt` come from the generator. Check the tool's current DTCG support instead of assuming it; do not pin versions here.
- **CI checks on the token file:** every alias resolves, no cycles, alias and target types match, no duplicate names, generated files are never hand-edited (fail if regeneration changes them).

### 3. Compose Theming (three official routes)
1. **Extend Material (usual choice):** keep `MaterialTheme` and add your own values. Values constant across themes can be extension properties on `ColorScheme`; values that differ per theme go in an `@Immutable` class provided through a `CompositionLocal` with a safe default (`Color.Unspecified`), read through a theme object.
2. **Replace one subsystem** (colours, typography or shapes) with your own class: Material components still read the stock values, so wrap them.
3. **Fully custom (no `MaterialTheme`):** you must also provide text selection colours and ripple (`LocalIndication`), and stock Material components show Material values unless wrapped.
```kotlin
@Immutable
data class AppColors(val success: Color, val onSuccess: Color)

val LocalAppColors = staticCompositionLocalOf { AppColors(Color.Unspecified, Color.Unspecified) }

object AppTheme { val colors: AppColors @Composable get() = LocalAppColors.current }

@Composable
fun AppThemeProvider(darkTheme: Boolean = isSystemInDarkTheme(), content: @Composable () -> Unit) {
    val app = if (darkTheme) AppColors(Color(0xFF7ED492), Color(0xFF00391A)) else AppColors(Color(0xFF1B6B3A), Color.White)
    CompositionLocalProvider(LocalAppColors provides app) {
        MaterialTheme(colorScheme = if (darkTheme) darkColorScheme() else lightColorScheme(), content = content)
    }
}
```
(Not compiled here: Compose libraries were unavailable. `staticCompositionLocalOf` recomposes the whole subtree when the value changes, so use it for values that rarely change.)
- Dynamic colour (`dynamicLightColorScheme`) is Android 12+ only; choose it behind a version check and fall back to a static scheme, and in shared KMP code provide the scheme from platform code.
- Material Theme Builder can generate `Color.kt` and `Theme.kt`; treat its output as a starting point.
- Material 3 Expressive: check which of its APIs are stable in your Material version before using them.

### 4. SwiftUI Theming
- **Colours** that need light, dark and increased-contrast variants belong in the asset catalog (colour sets with the High Contrast option); spacing, radius and motion tokens live in a Swift struct or enum.
- App-wide tokens: add an environment value with `@Entry` and read it with `@Environment`. Scale metrics that must follow text size with `@ScaledMetric(relativeTo:)`; keep spacing that must stay constant out of it.
```swift
import SwiftUI

struct Spacing: Sendable { var sm: CGFloat = 8; var md: CGFloat = 16 }

extension EnvironmentValues {
    @Entry var spacing = Spacing()
}

struct Badge: View {
    @Environment(\.spacing) private var spacing
    @ScaledMetric(relativeTo: .body) private var icon: CGFloat = 20
    var body: some View {
        HStack(spacing: spacing.sm) {
            Image(systemName: "star.fill").frame(width: icon, height: icon)
            Text("New")
        }
        .padding(spacing.md)
    }
}
```
- Typography uses system text styles (Large Title to Caption 2) so Dynamic Type works; a custom font needs `Font.custom(_, size:, relativeTo:)` and must still honour Dynamic Type and Bold Text.
- Component variants: `ButtonStyle`/`LabelStyle` types and `ViewModifier`s; slots are `@ViewBuilder` closures. (Design guidance; not checked against Apple pages.)

### 5. Compose Multiplatform and KMP
- Shared tokens and the theme composable live in the shared module; resources go in `composeResources/` (`drawable`, `font`, `values`) and are read through the generated `Res` class; fonts are loaded with `Font(Res.font.name, FontWeight.Normal)` inside a composable.
- Native iOS UI cannot read Kotlin tokens unless exported: generate Swift from the same token file rather than duplicating values by hand.
- Dark mode in Compose Multiplatform uses `isSystemInDarkTheme()`, with an in-app override API documented by JetBrains; check its current page for non-Android targets.

### 6. Component API Contract
- Compose: `modifier: Modifier = Modifier` as the first optional parameter, applied to the root; slots (`@Composable` lambdas) instead of flag matrices; a nullable slot when absence must remove its space, an empty default when it must not; repeated defaults grouped in a `XxxDefaults` object; wrap Material components rather than forking them.
```kotlin
@Immutable
class InfoRowColors(val container: Color, val content: Color)

object InfoRowDefaults {
    @Composable fun colors() = InfoRowColors(MaterialTheme.colorScheme.surface, MaterialTheme.colorScheme.onSurface)
}
```
- Variants are enums or sealed types (or separate composables), following Material's emphasis tiers (for example filled, tonal, outlined, text). Define enabled, pressed, focused and disabled looks once; pressed and focus feedback must not change layout size.
- Semantics are part of the contract: use `clickable`, `toggleable` or `selectable` so role and state are set; an icon-only button takes a required label parameter with no default; decorative images use a null description.

### 7. Accessibility in the System
- **Pair test:** for every foreground/background semantic pair, in light, dark and (where supported) high-contrast, compute the WCAG ratio and fail below 4.5:1 for text or 3:1 for icons and component boundaries. This is a unit test over token data, not a screenshot test.
```kotlin
fun channel(c: Int): Double { val s = c / 255.0; return if (s <= 0.03928) s / 12.92 else Math.pow((s + 0.055) / 1.055, 2.4) }
fun luminance(rgb: Int): Double =
    0.2126 * channel((rgb shr 16) and 0xFF) + 0.7152 * channel((rgb shr 8) and 0xFF) + 0.0722 * channel(rgb and 0xFF)
fun contrast(a: Int, b: Int): Double {
    val l1 = luminance(a) + 0.05; val l2 = luminance(b) + 0.05
    return maxOf(l1, l2) / minOf(l1, l2)
}
// assertTrue(contrast(0xFF1B6B3A.toInt(), 0xFFFFFFFF.toInt()) >= 4.5)
```
- Targets: Android 48dp, iOS 44 x 44 pt as the default (Apple's stated minimum is 28 x 28 pt, so keep 44 where space allows); the WCAG 2.2 minimum of 24 CSS px is a web criterion. Make the target the component default so callers cannot forget it.
- Never convey state by colour alone; text must scale to at least 200%; Apple's contrast table: 4.5:1 for text up to 17 pt, 3:1 from 18 pt or bold. API names and the rest of the checklist: `ui-ux` §5 and §9.

### 8. Responsive Tokens
- Window size classes and their ranges are in `ui-ux`. Here they select token values: horizontal margin, gutter, maximum content width and column count per class, read from the adaptive info (Compose) or size classes (SwiftUI). Constrain readable width with a token, not per-screen numbers. Avoid device-name switches.

### 9. Design-to-Code Workflow
1. Inventory the repo's tokens and components first.
2. Read the design for one frame: variables, layout, a screenshot. Figma exposes this through its MCP server and Dev Mode; list the server's tools first because tool names change (for example `get_design_context`, `get_variable_defs`, `get_screenshot`, `get_metadata` for very large frames).
3. Map every value to an existing semantic token. If none fits, propose a token; do not inline the value.
4. Implement with existing components and theme tokens; Code Connect (where available) maps Figma components to code components so the tool can reuse them.
5. Compare a preview or screenshot against the design; run the pair test and the hard-coded value audit; fix the differences.
- **Do not trust generated code on:** the framework (Figma's design-context output defaults to React and Tailwind and ignores your components unless Code Connect or a component folder is configured), hard-coded colours and sizes, duplicate components, `px` where `sp`/`dp` or Dynamic Type is needed, absolute positioning and fixed heights, missing labels, missing dark, disabled and pressed states, fonts not in the project. Very large frames overflow the context: fetch the outline first, then one section at a time.
- **Hard-coded value audit (migration):** search for literals (`Color(0x`, `#RRGGBB`, `Color(red:`, numeric `.dp`/`.sp`/`padding(`), classify each as an exact, near or no match to a token, replace in bounded waves while keeping visuals, and turn "no match" into a token proposal reviewed by the system owner.

### 10. Governance
- A token rename is a breaking change: keep the old name as an alias for one release, mark it `$deprecated` with the replacement, then remove it. Version the design-system module and keep a changelog. One owner reviews new tokens and rejects new primitives when a semantic token exists. Regressions are caught by the pair test and screenshot diffs.

### 11. Anti-patterns
| Anti-pattern | Fix |
|---|---|
| Hex and dp literals in screens | semantic token |
| Names by value (`grey600`) | role names |
| Component reads primitive tokens | read semantic or component tokens |
| Container on the wrong `on` pair | matching `onX` role |
| Custom theme with unwrapped stock Material components | wrap with theme values |
| Replacing `MaterialTheme` without ripple and selection colours | provide `LocalIndication` and text selection colours |
| Dark theme as inverted colours | tonal re-mapping per role |
| Fixed-size text or frames | `sp`, Dynamic Type, `@ScaledMetric` |
| Hand-translated web output from the design tool | map to tokens, check the screenshot |
| Pinned tool versions in the skill or repo notes | check the current tool documentation |
| A token pipeline for a tiny app | hand-written theme file |

## Topic Router

- **Layouts, state, navigation, forms, size classes, accessibility API table, checklist** -> `ui-ux`
- **Compose and SwiftUI mechanics** -> `android-fundamentals` / `ios-fundamentals`
- **Shared module structure, resources setup** -> `kmp-shared-core`
- **Theme recomposition cost** -> `performance`
- **Screenshot-test tooling, CI** -> `mobile-delivery` / `fundamentals`

## References

- Material 3 in Compose: https://developer.android.com/develop/ui/compose/designsystems/material3
- Custom design systems in Compose: https://developer.android.com/develop/ui/compose/designsystems/custom
- Compose accessibility: https://developer.android.com/guide/topics/ui/accessibility/principles
- Compose Multiplatform resources: https://kotlinlang.org/docs/multiplatform/compose-multiplatform-resources-usage.html
- Design Tokens Community Group: https://www.designtokens.org/
- Style Dictionary DTCG support: https://styledictionary.com/info/dtcg/
- SwiftUI `Entry()`, `ScaledMetric`: https://developer.apple.com/documentation/swiftui/entry(), https://developer.apple.com/documentation/swiftui/scaledmetric
- Apple HIG typography and accessibility: https://developer.apple.com/design/human-interface-guidelines/typography
- Figma MCP server: https://developers.figma.com/docs/figma-mcp-server/
- WCAG 2.2: https://www.w3.org/TR/WCAG22/

## Verification Markers
verified-for: ["android", "ios", "compose-multiplatform"]
passes-linter: true
compile-test: partial
reviewed-by: "Mobile-Skills Project"
note: "v1.0.0. API and guidance checked against official pages on 2026-12-22 (Compose design-system pages, DTCG draft, Style Dictionary, SwiftUI entry/ScaledMetric, HIG typography and accessibility, Figma MCP, WCAG 2.2). The Swift, JSON and contrast snippets were type-checked or run locally; the Compose snippets were not compiled. Not verified: DTCG stable permalink and dimension value shape, Material 3 Expressive stability, high-contrast schemes in Compose, asset-catalog generated colour symbols, Code Connect commands, SwiftUI custom style guidance. Token-layer idea re-derived from the MIT-licensed ui-ux-pro-max design-system skill (Next Level Builder) and a CC BY design-token validation skill; no text copied."

## Token Impact
estimated-tokens: 3905
baseline-without-skill: 1800
