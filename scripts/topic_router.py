#!/usr/bin/env python3
"""
Lightweight Topic Router for Mobile-Skills

Provides deterministic topic matching and skill discovery using the metadata
from skills/metadata.yaml. Maps natural-language task descriptions to the
nine existing skills using discovery signals and cross-references.

Does NOT use LLMs or external services. Pure Python deterministic matching
with Ruby YAML parsing via subprocess (PyYAML not available in this environment).
Priority engineering activity over generic platform context.
"""

import json
import os
import subprocess
import sys


# ─── YAML Loading via Ruby Psych ────────────────────────────────────────

def _load_metadata_yaml(metadata_path):
    """Load metadata.yaml using Ruby Psych + JSON; return parsed dict or raise."""
    try:
        ruby_cmd = [
            'ruby', '-e',
            'require "yaml"; require "json"; puts JSON.generate(YAML.load_file(ARGV[0]))',
            metadata_path
        ]
        result = subprocess.run(
            ruby_cmd,
            capture_output=True,
            text=True,
            timeout=30,
        )
        if result.returncode != 0:
            raise RuntimeError(
                f"Ruby YAML loading failed (rc={result.returncode}): {result.stderr}"
            )
        data = json.loads(result.stdout)
        return data
    except Exception as e:
        raise RuntimeError(
            f"Failed to load metadata YAML via Ruby Psych: {e}. "
            "Ensure Ruby 2+ with Psych is available and the file exists."
        )


def load_metadata(metadata_path=None):
    """Load the skills/metadata.yaml index.

    Uses Ruby Psych via subprocess since PyYAML is not available in this
    environment. skills/metadata.yaml is the sole source of truth for
    discovery signals and cross-references.
    """
    if metadata_path is None:
        metadata_path = os.path.join(
            os.path.dirname(os.path.abspath(__file__)),
            '..', 'skills', 'metadata.yaml'
        )
    if not os.path.isfile(metadata_path):
        raise FileNotFoundError(f"metadata.yaml not found: {metadata_path}")
    return _load_metadata_yaml(metadata_path)


# ─── Signal Weights — Declarative metadata-driven approach ───────────────

# These weights are derived from skills/metadata.yaml discovery_signals.
# Activity-specific signals rank higher than platform context.
# We compute these from the metadata rather than hardcoding.

def _classify_signal(signal_term):
    """Classify a signal as activity, platform, or generic.

    Returns:
        'activity' if the signal denotes a technical activity or concern,
        'platform' if the signal denotes a specific platform/framework,
        'generic' otherwise.
    """
    activity_keywords = {
        'profiling', 'benchmark', 'bottleneck', 'memory-leak',
        'startup-time', 'macrobenchmark', 'instruments', 'profiler',
        'coroutines', 'flow', 'expect-actual', 'source-sets',
        'security', 'authentication', 'encryption', 'secrets',
        'keychain', 'keystore', 'certificate-pinning',
        'accessibility', 'ux', 'compose', 'material',
        'design-system', 'human-interface',
        'testing', 'verification', 'validation',
        'expect-actual', 'source-sets', 'platform-boundaries',
        'commonMain', 'androidMain', 'iosMain', 'multiplatform',
        # activity signals of mobile-architecture, design-systems
        'architecture', 'mvvm', 'mvi', 'reducer', 'dependency injection', 'offline-first',
        'design token', 'design system', 'theming', 'typography', 'figma', 'dtcg',
        'style dictionary', 'design-to-code',
        # activity signals of mobile-delivery
        'signing', 'r8', 'proguard', 'xcodebuild', 'provisioning', 'fastlane', 'xcframework',
        'github actions', 'staged rollout', 'release train',
    }
    platform_keywords = {
        'android', 'ios', 'swift', 'kotlin',
        'kmp',  # KMP is the architecture, not just a platform
    }
    sl = signal_term.lower()
    if sl in activity_keywords:
        return 'activity'
    if sl in platform_keywords:
        return 'platform'
    return 'generic'


def _compute_signal_weights(metadata_path):
    """Compute signal weights from metadata.yaml.

    Activity signals worth 2x, platform signals worth 1x,
    generic signals worth 1x. Returns dict of signal_term -> weight.
    """
    data = _load_metadata_yaml(metadata_path)
    skills = data['skills']

    weights = {}
    for skill in skills:
        for sig in skill.get('discovery_signals', []):
            if sig not in weights:
                weights[sig] = 1  # default
            # Upweight if classified as activity by any skill that has it
            cls = _classify_signal(sig)
            if cls == 'activity':
                weights[sig] = max(weights[sig], 2)
            elif cls == 'platform':
                weights[sig] = max(weights[sig], 1)

    # Ensure critical activity signals are always weighted 2
    critical_activities = {
        'performance', 'profiling', 'benchmark', 'coroutines', 'security',
        'kmp', 'multiplatform', 'expect-actual', 'source-sets', 'platform-boundaries',
        'commonMain', 'androidMain', 'iosMain',
    }
    for sig in critical_activities:
        if sig in weights:
            weights[sig] = max(weights[sig], 2)

    return weights


# Load weights lazily (after _load_metadata_yaml is defined)
_SIGNAL_WEIGHTS = None


def _get_signal_weights():
    """Get or compute signal weights."""
    global _SIGNAL_WEIGHTS
    if _SIGNAL_WEIGHTS is None:
        metadata_path = os.path.join(
            os.path.dirname(os.path.abspath(__file__)),
            '..', 'skills', 'metadata.yaml'
        )
        _SIGNAL_WEIGHTS = _compute_signal_weights(metadata_path)
    return _SIGNAL_WEIGHTS


# ─── Signal Matching with Weighted Scoring ───────────────────────────────

def match_signals(task_description, signals_dict):
    """Match a task description against discovery signals with weighted scoring.

    Args:
        task_description: Natural-language task description
        signals_dict: dict of signal_term -> list of skill IDs (from metadata)

    Returns:
        dict of skill_id -> {'score': int, 'matched_signals': [str], 'weights': [int]}
    """
    normalized = task_description.lower()
    skill_scores = {}
    weights = _get_signal_weights()

    for signal_term, matched_skill_ids in signals_dict.items():
        signal_lower = signal_term.lower()

        # Determine signal weight
        weight = weights.get(signal_lower, 1)

        # Check if signal is present in task description (substring match)
        if signal_lower in normalized:
            score = weight  # Use weight instead of always 1
            matched = [signal_term]
        else:
            score = 0
            matched = []

        if score > 0:
            for skill_id in matched_skill_ids:
                if skill_id not in skill_scores:
                    skill_scores[skill_id] = {
                        'score': 0,
                        'matched_signals': [],
                        'weights': []
                    }
                skill_scores[skill_id]['score'] += score
                skill_scores[skill_id]['matched_signals'].extend(matched)
                skill_scores[skill_id]['weights'].append(weight)

    # Deduplicate matched signals per skill, keeping best weight
    for skill_id in skill_scores:
        signals = skill_scores[skill_id]['matched_signals']
        weights_list = skill_scores[skill_id]['weights']
        # Deduplicate while preserving the weight structure
        unique_signals = []
        seen = set()
        for s, w in zip(signals, weights_list):
            if s not in seen:
                unique_signals.append(s)
                seen.add(s)
        # Compute effective weight per skill (max weight among its signals)
        max_weight = max(weights_list) if weights_list else 1
        skill_scores[skill_id]['matched_signals'] = unique_signals
        skill_scores[skill_id]['effective_weight'] = max_weight

    return skill_scores


# ─── Skill Ranking with Activity Priority ──────────────────────────────────

def rank_skills(skill_scores, top_n=3):
    """Rank skills by activity-weighted score, then by signal quality.

    Priority order (deterministic):
    1. Total weighted score (higher wins)
    2. Number of activity signals matched (more wins)
    3. Fewer platform-only signals (fewer wins)
    4. skill_id lexicographic (last resort for true ties)
    """
    for skill_id, data in skill_scores.items():
        # Count activity signals (those with weight 2)
        activity_count = sum(1 for w in data.get('weights', []) if w >= 2)
        platform_count = sum(1 for w in data.get('weights', []) if w == 1)
        data['_activity_count'] = activity_count
        data['_platform_count'] = platform_count

    ranked = sorted(skill_scores.items(), key=lambda x: (
        -x[1]['score'],           # 1. Higher total weight wins
        -x[1]['_activity_count'], # 2. More activity signals wins
        x[1]['_platform_count'],  # 3. Fewer platform signals wins
        x[0]                      # 4. Lexicographic tiebreaker
    ))
    return ranked[:top_n]


# ─── Cross-Reference Resolution ─────────────────────────────────────────

def resolve_cross_references(primary_skill_id, all_matched_signals, categories):
    """Return secondary skill IDs from cross-references that share matched signals.

    This respects platform distinctions and does not automatically expand
    all cross-references — only those with signal overlap.
    """
    secondary = set()

    for cat_id, cat_data in categories.items():
        if cat_id == primary_skill_id:
            continue
        cross_refs = cat_data.get('cross_references', [])
        for cr in cross_refs:
            if cr in all_matched_signals and cr != primary_skill_id:
                secondary.add(cr)

    return sorted(secondary)


# ─── Skill Discovery ────────────────────────────────────────────────────

def discover_skills(task_description, metadata_path=None, top_n=3):
    """Discover relevant skills for a task description.

    Uses skills/metadata.yaml as the sole source of truth for discovery
    signals, cross-references, and skill metadata.

    Returns a dict with primary/secondary skills, routing explanation, and
    evidence of matched signals — without loading all nine skills by default.
    Priority engineering activity over generic platform context.
    """
    # 1. Load metadata (sole source of truth)
    data = load_metadata(metadata_path)
    skills = data['skills']

    # 2. Build lookup dicts
    skill_map = {s['id']: s for s in skills}

    # 3. Build signal -> skill_ids mapping from metadata
    #    Each skill has discovery_signals; we invert this.
    #    Skills with status "quarantined" are kept OUT of routing: their
    #    signals are matched separately so a warning can be shown, but they
    #    can never become primary, secondary, or cross-reference results.
    quarantined = _quarantined_ids(skills)
    signals_to_skills = {}
    quarantined_signals = {}
    for skill in skills:
        sid = skill['id']
        target = quarantined_signals if sid in quarantined else signals_to_skills
        for sig in skill.get('discovery_signals', []):
            target.setdefault(sig, []).append(sid)

    # 4. Match task description against weighted signals
    skill_scores = match_signals(task_description, signals_to_skills)

    # 5. Rank top skills with activity priority
    ranked = rank_skills(skill_scores, top_n=top_n)

    # 6. Build results
    results = {
        'task': task_description,
        'primary_skill': None,
        'secondary_skills': [],
        'all_matched': [],
        'routing_explanation': [],
        'quarantined_skills': []
    }

    if ranked and ranked[0][1]['score'] > 0:
        # Primary skill
        primary_id, primary_data = ranked[0]
        primary_skill = skill_map.get(primary_id, {})

        results['primary_skill'] = {
            'id': primary_id,
            'name': primary_skill.get('name', primary_id),
            'path': primary_skill.get('skill_path', f'skills/{primary_id}/SKILL.md'),
            'score': primary_data['score'],
            'matched_signals': primary_data['matched_signals'],
            'effective_weight': primary_data.get('effective_weight', 1)
        }

        # Collect all matched signals across all ranked skills
        all_matched = set()
        for skill_id, score_data in ranked:
            all_matched.update(score_data['matched_signals'])
        results['all_matched'] = sorted(all_matched)

        # Secondary skills (next top_n-1)
        for skill_id, score_data in ranked[1:top_n]:
            skill = skill_map.get(skill_id, {})
            results['secondary_skills'].append({
                'id': skill_id,
                'name': skill.get('name', skill_id),
                'path': skill.get('skill_path', f'skills/{skill_id}/SKILL.md'),
                'score': score_data['score'],
                'matched_signals': score_data['matched_signals'],
                'effective_weight': score_data.get('effective_weight', 1)
            })

        # Cross-reference resolution for primary skill
        # Only include cross-refs that share matched signals
        cross_refs = [
            cr for cr in resolve_cross_references(
                primary_id, results['all_matched'], {s['id']: s for s in skills}
            ) if cr not in quarantined
        ]
        if cross_refs:
            # Insert cross-references after secondary skills
            xr_skills = [
                {
                    'id': cr,
                    'name': skill_map.get(cr, {}).get('name', cr),
                    'path': skill_map.get(cr, {}).get('skill_path', f'skills/{cr}/SKILL.md'),
                    'score': 0,
                    'matched_signals': [],
                    'effective_weight': 0
                }
                for cr in cross_refs
            ]
            results['secondary_skills'].extend(xr_skills)

        # Build routing explanation
        # Filter matched signals to only those in the primary skill's discovery_signals
        primary_matches = [
            s for s in primary_data['matched_signals']
            if s in primary_skill.get('discovery_signals', [])
        ]
        results['routing_explanation'].append(
            f"Primary: {primary_skill.get('name', primary_id)} "
            f"matched signals: {', '.join(primary_matches)} "
            f"(total score: {primary_data['score']}, "
            f"activity signals: {primary_data.get('_activity_count', 0)}, "
            f"platform signals: {primary_data.get('_platform_count', 0)})"
        )

        for i, (skill_id, score_data) in enumerate(ranked[1:top_n], 1):
            sec_skill = skill_map.get(skill_id, {})
            matches = [
                s for s in score_data['matched_signals']
                if s in sec_skill.get('discovery_signals', [])
            ]
            results['routing_explanation'].append(
                f"Secondary {i}: {sec_skill.get('name', skill_id)} "
                f"matched signals: {', '.join(matches)} "
                f"(total score: {score_data['score']}, "
                f"activity signals: {score_data.get('_activity_count', 0)}, "
                f"platform signals: {score_data.get('_platform_count', 0)})"
            )

        # Cross-reference note
        if cross_refs:
            cr_names = ', '.join(cross_refs)
            results['routing_explanation'].append(
                f"Topic router cross-references (signal-overlap): {cr_names}"
            )

    else:
        results['routing_explanation'].append(
            "No skills matched the task description. "
            "This task may be outside available skill coverage. "
            "Consider broadening the task description or checking "
            "available skill discovery signals."
        )

    # 7. Quarantine notice: the task touches a quarantined skill's signals.
    #    Informational only; never loaded or ranked as guidance.
    if quarantined_signals:
        for qid, qdata in match_signals(task_description, quarantined_signals).items():
            qskill = skill_map.get(qid, {})
            warning = _quarantine_warning(qskill)
            results['quarantined_skills'].append({
                'id': qid,
                'name': qskill.get('name', qid),
                'status': 'quarantined',
                'matched_signals': qdata['matched_signals'],
                'warning': warning,
            })
            results['routing_explanation'].append(f"QUARANTINED: {warning}")

    return results


def _quarantined_ids(skills):
    """IDs of skills whose metadata status is 'quarantined'."""
    return {s['id'] for s in skills if s.get('status') == 'quarantined'}


def _quarantine_warning(skill):
    """Warning shown instead of routing a quarantined skill."""
    return (
        f"Skill '{skill.get('id')}' is QUARANTINED and was NOT loaded. Its content "
        "is unreviewed and contains known-unsafe guidance "
        f"({skill.get('quarantine_reason', 'see skills/metadata.yaml')}). "
        "Do not apply it. Use official platform documentation and have a qualified "
        "reviewer check any security-sensitive change."
    )


# ─── Skill Retrieval by Signal ──────────────────────────────────────────

def get_skill_by_signal(signal, metadata_path=None):
    """Get all skills that match a given discovery signal."""
    data = load_metadata(metadata_path)
    skills = data['skills']

    matching = []
    for skill in skills:
        if skill.get('status') == 'quarantined':
            continue
        if signal.lower() in [s.lower() for s in skill.get('discovery_signals', [])]:
            matching.append(skill['id'])

    return matching


# ─── Routing Explanation ────────────────────────────────────────────────

def explain_routing(task_description, metadata_path=None):
    """Provide human-readable explanation of routing decisions."""
    results = discover_skills(task_description, metadata_path)

    lines = [
        f"Task: {results['task']}",
        "",
        f"Primary skill: {results['primary_skill']['name'] if results['primary_skill'] else 'None'} "
        f"({results['primary_skill']['id'] if results['primary_skill'] else 'None'})",
        f"Matched signals: {', '.join(results['primary_skill']['matched_signals']) if results['primary_skill'] else 'None'}",
        "",
        "Routing explanation:",
    ]

    for line in results['routing_explanation']:
        lines.append(f"  {line}")

    lines.append("")
    lines.append(f"All matched discovery signals: {', '.join(results['all_matched']) if results['all_matched'] else 'None'}")

    return "\n".join(lines)


# ─── Test Scenarios ─────────────────────────────────────────────────────

TEST_SCENARIOS = [
    {
        'description': 'Configure Gradle for Android module with Kotlin DSL',
        'expected_primary': 'android-fundamentals',
        'description_key': 'Android Gradle configuration'
    },
    {
        'description': 'Implement SwiftUI navigation with NavigationStack',
        'expected_primary': 'ios-fundamentals',
        'description_key': 'SwiftUI navigation'
    },
    {
        'description': 'Set up KMP module with expect/actual for shared business logic',
        'expected_primary': 'kmp-shared-core',
        'description_key': 'KMP expect/actual'
    },
    {
        'description': 'Write Kotlin coroutines for async network operations',
        'expected_primary': 'kotlin-basics',
        'description_key': 'Kotlin coroutines'
    },
    {
        'description': 'Design accessible UI using Material Design 3 components',
        'expected_primary': 'ui-ux',
        'description_key': 'Accessible UI design'
    },
    {
        'description': 'Store API keys securely using Keychain/iOS Keystore',
        'expected_primary': None,  # security skill quarantined (Stage 3A)
        'description_key': 'Secure key storage'
    },
    {
        'description': 'Investigate Android UI jank and measure performance',
        'expected_primary': 'performance',
        'description_key': 'UI jank investigation'
    },
    {
        'description': 'Combine KMP architecture with iOS SwiftUI integration',
        'expected_primary': 'kmp-shared-core',
        'description_key': 'KMP + iOS integration'
    },
    {
        'description': 'Unrelated task: baking a cake',
        'expected_primary': None,
        'description_key': 'Unrelated task'
    }
]


def test_router():
    """Test the topic router with defined scenarios and report results."""
    print("=" * 70)
    print("TOPIC ROUTER TEST SCENARIOS")
    print("=" * 70)

    results = []

    for i, scenario in enumerate(TEST_SCENARIOS, 1):
        print(f"\n--- Test {i}: {scenario['description_key']} ---")
        print(f"Task: {scenario['description']}")

        result = discover_skills(scenario['description'])
        results.append(result)

        primary = result['primary_skill']
        print(f"Primary: {primary['name'] if primary else 'None'} ({primary['id'] if primary else 'None'})")

        if result['secondary_skills']:
            secondary_names = [s['name'] for s in result['secondary_skills']]
            print(f"Secondary: {', '.join(secondary_names)}")

        print(f"Matched signals: {', '.join(result['all_matched'])}")

        for line in result['routing_explanation']:
            print(f"  > {line}")

    # Summary
    print("\n" + "=" * 70)
    print("SUMMARY")
    print("=" * 70)

    correct = 0
    for i, result in enumerate(results):
        primary_id = result['primary_skill']['id'] if result['primary_skill'] else None
        expected = TEST_SCENARIOS[i - 1]['expected_primary']
        status = "PASS" if primary_id == expected else "FAIL"
        if primary_id == expected:
            correct += 1
        print(f"Test {i+1}: {status} (expected {expected}, got {primary_id})")

    print(f"\nAccuracy: {correct}/{len(results)} ({100 * correct / len(results):.0f}%)")
    print("=" * 70)

    return results


if __name__ == '__main__':
    if len(sys.argv) > 1 and sys.argv[1] == 'test':
        test_router()
    elif len(sys.argv) > 1 and sys.argv[1] == 'status':
        # Pre-load check: exit 2 + warning if the skill is quarantined, 1 if unknown.
        wanted = sys.argv[2] if len(sys.argv) > 2 else ''
        found = {s_['id']: s_ for s_ in load_metadata()['skills']}.get(wanted)
        if found is None:
            print(f"Unknown skill id: {wanted!r}")
            sys.exit(1)
        if found.get('status') == 'quarantined':
            print(f"QUARANTINED: {_quarantine_warning(found)}")
            sys.exit(2)
        print(f"{wanted}: {found.get('status')}")
    else:
        if len(sys.argv) > 1:
            task_desc = ' '.join(sys.argv[1:])
        else:
            if not sys.stdin.isatty():
                task_desc = sys.stdin.read().strip()
            else:
                print("Usage: python topic_router.py [task_description] | python topic_router.py test")
                sys.exit(1)

        result = discover_skills(task_desc)

        print(f"\nTask: {result['task']}")
        print("=" * 60)

        if result['primary_skill']:
            ps = result['primary_skill']
            print(f"Primary: {ps['name']} ({ps['id']})")
            print(f"  Matched signals: {', '.join(ps['matched_signals'])}")
            print(f"  Path: {ps['path']}")
        else:
            print("No skills matched the task description.")

        if result['secondary_skills']:
            print("\nSecondary skills:")
            for i, skill in enumerate(result['secondary_skills'], 1):
                print(f"  {i}. {skill['name']} ({skill['id']})")
                print(f"     Matched: {', '.join(skill['matched_signals'])}")
                print(f"     Path: {skill['path']}")

        for q in result['quarantined_skills']:
            print(f"\nWARNING (quarantined skill, not loaded): {q['warning']}")

        print(f"\nAll matched signals: {', '.join(result['all_matched'])}")
        print("\nRouting decisions:")
        for line in result['routing_explanation']:
            print(f"  > {line}")
