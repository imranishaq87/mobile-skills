# Mobile Engineering Skills

Specialist skills for mobile engineering (Android, iOS, Kotlin, Swift, Kotlin Multiplatform, UI/UX, architecture,
design systems, performance, build and release). Canonical files: `skills/<id>/SKILL.md`.

## How to use them
1. Load **one** skill that matches the task, then follow its "Topic Router" section only if you need another.
   Do not load all skills. Agents that list skills (Claude Code, Codex) pick by name and description.
2. If your agent does not list skills, route first: `python3 scripts/topic_router.py "<the task in one sentence>"`
   (always pass the task as an argument) and read the returned `skills/<id>/SKILL.md`. `SKILL_ROOT.md` is the overview.
3. Adapter folders (`.claude/skills`, `.agents/skills`) hold links to the canonical skills, never copies.
   Regenerate with `python3 scripts/agent_adapters.py build`; verify with `python3 scripts/agent_adapters.py check`.

## Skills
| Skill | Use for |
|---|---|
| `fundamentals` | Cross-platform mobile engineering principles |
| `ui-ux` | Mobile UI and UX for Compose, SwiftUI and Compose Multiplatform |
| `kotlin-basics` | Kotlin language essentials for Android and KMP |
| `kmp-shared-core` | Kotlin Multiplatform for mobile |
| `android-fundamentals` | Modern Android engineering basics |
| `swift-basics` | Swift language essentials for iOS development |
| `ios-fundamentals` | Modern iOS engineering basics |
| `performance` | Measure-first performance practice for Android, iOS and KMP |
| `mobile-architecture` | App structure decisions for Android, native iOS and Kotlin Multiplatform |
| `design-systems` | Design tokens, theming, typography and component APIs |
| `mobile-delivery` | Build, sign, shrink and ship mobile apps |
| `ui-pro-max` | Polish pass for mobile screens beyond baseline UI/UX |
| `reverse-engineering` | Understand unfamiliar or inherited mobile apps you own or are authorised to analyse |
| `mobile-testing` | Write, fix and organise tests for mobile apps |
