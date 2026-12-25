# Mobile-Skills

Mobile-Skills is an open-source collection of modular AI agent skills for mobile development, intended to help AI coding agents perform mobile engineering tasks more accurately, efficiently, and consistently.

## Purpose

AI agents should be able to tackle mobile engineering tasks — Android, iOS, Kotlin Multiplatform, SwiftUI, architecture, QA, security, performance, and Git — with the same confidence they bring to web or backend work. Mobile-Skills builds and shares modular skills that help agents work accurately in mobile codebases without excessive context loading or repeated reinvention.

## Target audience

- AI coding agents (Claude Code, Codex, Cursor, and compatible agents)
- Mobile developers who want their agents to understand platform conventions
- Teams building Kotlin, Kotlin Multiplatform, Android, Swift, iOS, and UI/UX features

## Core principles

- **Research before implementation** — verify existing tools, skills, and standards before building anything new.
- **Modular skills** — each skill is independently useful and can be adopted on its own.
- **Incremental releases** — ship useful modules as soon as they meet quality requirements; do not wait for the entire ecosystem.
- **Reuse existing tools** — integrate established tools such as REA rather than unnecessarily rebuilding them.
- **Shared domain knowledge** — keep platform knowledge separate from agent-specific adapters so it works across Claude Code, Codex, Cursor, and compatible agents.
- **Human approval for major product decisions** — significant scope or direction changes are reviewed before implementation.

## Modular skill strategy

Skills are versioned modules under `skills/`. Each skill:

- Addresses one well-defined mobile development topic.
- Works standalone and does not require the full Mobile-Skills suite.
- Includes clear usage guidance, source attribution, and license information.
- Is designed to reduce unnecessary context loading and token consumption.

## Incremental release strategy

We release useful modules as soon as they meet quality requirements, not when the entire ecosystem is complete. The current release contains 14 skills (overview and routing: `SKILL_ROOT.md`):

1. `fundamentals`: cross-platform mobile engineering practice
2. `ui-ux`: mobile UI and UX
3. `kotlin-basics`: Kotlin language
4. `kmp-shared-core`: Kotlin Multiplatform
5. `android-fundamentals`: Android
6. `swift-basics`: Swift language
7. `ios-fundamentals`: iOS
8. `performance`: measuring and fixing performance
9. `mobile-architecture`: app structure decisions
10. `design-systems`: design tokens and theming
11. `mobile-delivery`: build, signing and release
12. `ui-pro-max`: polish pass for mobile screens
13. `reverse-engineering`: understanding inherited apps you own or may analyse
14. `mobile-testing`: test layers, fakes, coroutine and UI tests, flaky-test triage, test CI

## Using the skills with coding agents
Canonical skills live in `skills/<id>/SKILL.md`. The skill adapters (`.claude/skills/<id>` and `.agents/skills/<id>`) are links to them, never copies. Run the commands below from the repository root. Agents should load the one skill that matches the task, not all of them (see `AGENTS.md`).


| Agent | Discovery | Files |
|---|---|---|
| Claude Code | native skill listing | `.claude/skills/<id>` (links), `CLAUDE.md` (imports `AGENTS.md`) |
| Codex | native skill listing | `.agents/skills/<id>` (links), `AGENTS.md` |
| Cursor | agent-requested rule (**unverified**, see below) | `.cursor/rules/mobile-skills.mdc`, `AGENTS.md` |

**Claude Code.** Open this repository as your project: Claude Code lists the skills in `.claude/skills/` (description first; the full skill is loaded only when used), and `CLAUDE.md` imports `AGENTS.md`. To use the skills in another project or for all your projects, install them (below) with `--agent claude`; `--dest ~` installs into `~/.claude/skills`.

**Codex.** Open this repository as your project: Codex lists the skills in `.agents/skills/` and reads `AGENTS.md`. To use them elsewhere, install with `--agent codex`; `--dest ~` installs into `~/.agents/skills`.

**Install into your own project** (real copies, generated on demand from the canonical skills):

```
python3 scripts/agent_adapters.py install --agent claude --dest /path/to/your/app   # -> .claude/skills/<id>
python3 scripts/agent_adapters.py install --agent codex  --dest /path/to/your/app   # -> .agents/skills/<id>
```

Use your Python 3 command (`python` or `py` on Windows; Windows was not tested). Add `--force` to refresh existing copies. Use `--dest ~` for personal skills. Copies are generated, so re-run after updating this repo.

**Symlink portability.** Inside this repo the adapters are symlinks. Checked locally: a normal `git clone` and a `git archive` zip extracted on macOS keep them working. With `core.symlinks=false` (the Windows default without developer mode) Git checks each link out as a text file holding its path, and the skills are then not found: use `install` instead. Windows itself and GitHub's "Download ZIP" were not tested.

**Cursor.** Cursor's official documentation could not be reached for verification (its docs pages redirected outside cursor.com). The `.cursor/rules/mobile-skills.mdc` rule follows the commonly documented `.mdc` layout (`description`, `alwaysApply`) but is unverified, as is whether Cursor reads `AGENTS.md` or `SKILL.md` folders. If the rule is not picked up, point Cursor at `AGENTS.md` manually.

## Current project status

Fourteen specialist skills are included. Their effect on agent results has not yet been benchmarked, live discovery in Claude Code, Codex and Cursor has not been tested end to end (the adapters were checked with offline file checks only), and some Compose, Gradle and Android Gradle Plugin snippets in the skills have not been compiled.

## How contributors can participate later

Contributors will be able to:

- Propose new skills in areas such as Kotlin Multiplatform, Android, Swift, iOS, UI/UX, security, performance, QA, and Git.
- Improve research methodology and evaluation criteria for existing skills.
- Expand agent compatibility across Claude Code, Codex, Cursor, and compatible tools.
- Help review skills for license compliance and technical quality.

See `CONTRIBUTING.md` for participation guidelines.

## License

Apache-2.0 (see `LICENSE`), chosen by the project owner. Third-party skill content is not copied into this repository; credits for upstream ideas are in `NOTICE.md`.
