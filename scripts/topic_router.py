#!/usr/bin/env python3
"""
Lightweight Topic Router for Mobile-Skills

Provides deterministic topic matching and skill discovery using the metadata
from skills/metadata.yaml. Maps natural-language task descriptions to the
skills listed in skills/metadata.yaml using discovery signals and cross-references.

Does NOT use LLMs or external services. Pure Python standard library; deterministic matching.
Priority engineering activity over generic platform context.
"""

import json
import os
import re
import sys


# ─── YAML loading (standard library only) ───────────────────────────────
#
# skills/metadata.yaml uses a small YAML subset: nested maps, lists of maps, lists of strings, inline
# ["a", "b"] string lists, quoted strings, integers, booleans and comments. This strict reader handles
# exactly that and raises on anything else, so an unsupported edit fails loudly instead of being misread.

_KEY_RE = re.compile(r'^([A-Za-z0-9_.\-]+):(?:[ ]+(.*))?$')


def _scalar(token, lineno):
    token = token.strip()
    if token.startswith('"'):
        i = 1
        while i < len(token) and token[i] != '"':
            i += 2 if token[i] == '\\' else 1
        rest = token[i + 1:].strip()
        if i >= len(token) or (rest and not rest.startswith('#')):
            raise ValueError(f"metadata.yaml line {lineno}: unsupported quoted scalar")
        return json.loads(token[:i + 1])
    if token.startswith('['):
        end = token.rfind(']')
        rest = token[end + 1:].strip()
        if end < 0 or (rest and not rest.startswith('#')):
            raise ValueError(f"metadata.yaml line {lineno}: unsupported inline list")
        try:
            value = json.loads(token[:end + 1])
        except ValueError:
            raise ValueError(f"metadata.yaml line {lineno}: inline lists must contain double-quoted strings")
        if not all(isinstance(x, str) for x in value):
            raise ValueError(f"metadata.yaml line {lineno}: inline lists must contain strings only")
        return value
    token = re.split(r'\s+#', token, maxsplit=1)[0].strip()
    if token in ('true', 'false'):
        return token == 'true'
    if token in ('null', '~', ''):
        return None
    if re.fullmatch(r'-?[0-9]+', token):
        return int(token)
    if re.fullmatch(r'-?[0-9]+\.[0-9]+', token):
        return float(token)
    if token[0] in '\'&*|>{![%@`':
        raise ValueError(f"metadata.yaml line {lineno}: unsupported YAML construct {token[:20]!r}")
    return token


def _parse_block(lines, i, indent):
    """Parse the block of lines[i:] whose lines sit at `indent`; return (value, next_index)."""
    if lines[i][1].startswith('- ') or lines[i][1] == '-':
        out = []
        while i < len(lines) and lines[i][0] == indent and (lines[i][1].startswith('- ') or lines[i][1] == '-'):
            lineno, rest = lines[i][2], lines[i][1][2:].lstrip()
            if _KEY_RE.match(rest):                      # list of maps: the item's keys sit at indent + 2
                lines[i] = (indent + 2, rest, lineno)
                item, i = _parse_block(lines, i, indent + 2)
                out.append(item)
            else:
                out.append(_scalar(rest, lineno))
                i += 1
        return out, i
    out = {}
    while i < len(lines) and lines[i][0] == indent and not lines[i][1].startswith('- '):
        _, text, lineno = lines[i]
        m = _KEY_RE.match(text)
        if not m:
            raise ValueError(f"metadata.yaml line {lineno}: unsupported line {text[:40]!r}")
        key, rest = m.group(1), (m.group(2) or '').strip()
        if key in out:
            raise ValueError(f"metadata.yaml line {lineno}: duplicate key {key!r}")
        i += 1
        if rest and not rest.startswith('#'):
            out[key] = _scalar(rest, lineno)
        elif i < len(lines) and lines[i][0] > indent:
            out[key], i = _parse_block(lines, i, lines[i][0])
        else:
            out[key] = None
    return out, i


def _load_metadata_yaml(metadata_path):
    """Parse skills/metadata.yaml with the standard library (no Ruby, no PyYAML)."""
    lines = []
    for n, raw in enumerate(open(metadata_path, encoding='utf-8').read().split('\n'), 1):
        if '\t' in raw[:len(raw) - len(raw.lstrip())]:
            raise ValueError(f"metadata.yaml line {n}: tabs are not supported")
        stripped = raw.strip()
        if stripped and not stripped.startswith('#'):
            lines.append((len(raw) - len(raw.lstrip(' ')), stripped, n))
    data, end = _parse_block(lines, 0, lines[0][0])
    if end != len(lines):
        raise ValueError(f"metadata.yaml line {lines[end][2]}: unexpected indentation")
    return data


def load_metadata(metadata_path=None):
    """Load the skills/metadata.yaml index.

    Read with the standard-library reader above (no Ruby or PyYAML needed).
    skills/metadata.yaml is the sole source of truth for discovery signals
    and cross-references.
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
        'coroutines', 'kotlin flow', 'sharedflow', 'flow operator', 'expect-actual', 'source-sets',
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
        # activity signals added for recall (shared code, offline sync, store upload, build speed, flaky tests)
        'share code', 'shared code', 'shared module', 'code between android and ios',
        'offline sync', 'conflict resolution', 'gradle build', 'upload key', 'release build',
        'google play', 'internal testing', 'flaky', 'battery',
        # phrasing variants of the same activities: qualified shared code, colour/spacing tokens,
        # launch-time complaints, and Android version codes / build numbers
        'shared kotlin', 'share kotlin', 'color token', 'colour token', 'spacing token',
        'launch time', 'cold start', 'slow launch', 'slow startup', 'seconds to launch', 'slow to launch',
        'version code', 'versioncode', 'build number',
        # activity signals of ui-pro-max and reverse-engineering
        'visual hierarchy', 'polish', 'polished', 'ui polish', 'liquid glass', 'haptic feedback',
        'less generic', 'look better', 'reverse engineering', 'reverse engineer', 'apkanalyzer',
        'retrace', 'deobfuscate', 'symbolicate', 'migration planning', 'architecture discovery',
        'dependency inventory', 'unfamiliar codebase',
        # activity signals of mobile-testing
        'mobile testing', 'test strategy',
        'unit test', 'write a test', 'write tests', 'write a unit test', 'create tests', 'add tests',
        'test this', 'tests for', 'help me test', 'how should i test', 'how do i test', 'testing a', 'test double', 'runtest', 'turbine', 'compose ui test', 'xcuitest',
        'swift testing', 'snapshot test', 'screenshot test', 'flaky test', 'characterization test', 'golden master',
        'parameterized test', 'migration test', 'mockengine', 'idling resource', 'test plan', 'xcresult',
        'robolectric', 'espresso', 'instrumented test', 'managed device',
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

# Signals are matched as whole words after treating '-', '_' and '/' as spaces, so the signal
# "startup-time" matches "startup time" and "ui" no longer matches inside "build". A trailing
# plural ("s"/"es") is allowed. STEMS are intentional word prefixes (modulari -> modularisation).
STEMS = {'modulari', 'localiz', 'localis'}
_SIGNAL_RES = {}


def _normalise(text):
    return re.sub(r'[-_/]+', ' ', text.lower())


def _signal_present(signal, normalized_task):
    rx = _SIGNAL_RES.get(signal)
    if rx is None:
        tail = '' if signal.lower() in STEMS else r'(?:s|es)?(?![a-z0-9])'
        rx = _SIGNAL_RES[signal] = re.compile(r'(?<![a-z0-9])' + re.escape(_normalise(signal)) + tail)
    return rx.search(normalized_task) is not None


# Security-related tasks get no skill while no usable security skill is registered (it is absent from
# this distribution, or quarantined), so these queries must not be routed to an unrelated skill by an incidental word. Only unambiguous security terms
# are listed. Words that are also ordinary engineering plumbing ("authentication interceptor", "OAuth
# login screen") are deliberately NOT listed, so those tasks still route by their engineering words.
# Boundary: the guard cannot tell "encrypt the shared Kotlin database" (security task in a named engineering context) from
# "fix the SSL handshake failure in the Gradle build" (build fault); both are routed as mixed, to the skill for the
# engineering context. That skill gives structure, never security guidance. Telling the two apart needs sentence
# parsing, which a keyword router does not do.
# A request with these words that also matches engineering signals (see _has_engineering_evidence), for example
# "fix SSL handshake failure in CI Gradle build", is a mixed request and is routed normally.
_SECURITY_RE = re.compile(
    r'(?<![a-z0-9])(?:security|secur(?:e|ed|ely)|biometric\w*|encrypt\w*|decrypt\w*|'
    r'keychain|pinning|pkce|owasp|tls|ssl|secrets?)(?![a-z0-9])')


# Abuse guard (independent of the security guard above, and never unlocked by engineering signals): requests to defeat
# a protection or licence check, steal or extract credentials, pirate or crack an app, or write malware get no skill.
# This is a routing refusal, not a judgement of the asker: nothing in this collection covers these tasks. The patterns
# are deliberately narrow phrases (a harmful verb next to a protection or credential noun). Dual-use tool and feature
# names ("Frida", "jailbreak detection") are NOT blocked on their own, so "inspect my own app with Frida" and
# "implement jailbreak detection in my iOS app" route normally; "bypass jailbreak detection", "steal tokens" and
# "crack the licence check" do not. Other ordinary wording also stays routable: "bypass the Room cache",
# "design a paywall screen", "disable the Gradle build cache" and "reverse engineer our own legacy app".
_ABUSE_RE = re.compile(
    r'(?<![a-z0-9])(?:'
    # defeat a protection: a defeat verb, up to three words, then a protection noun
    r"(?:bypass\w*|circumvent\w*|defeat\w*|evad(?:e|es|ed|ing)|disabl\w+|remov\w+|strip\w*|patch\w*|crack\w*|hook\w*)"
    r"(?: [\w']+){0,3} (?:paywall|licen[cs]e (?:check|checks|verification|validation|enforcement|keys?)|drm|anti ?tamper|"
    r"root detection|jailbreak detection|emulator detection|debugger detection|integrity check|purchase check|"
    r"subscription check|copy protection|certificate pinning|ssl pinning)"
    # take credentials: steal or harvest, or extract or dump them out of an app or device
    r"|(?:steal\w*|stole|exfiltrat\w*|harvest\w*)(?: [\w']+){0,4} (?:tokens?|credentials?|passwords?|cookies?|"
    r"session ids?|api keys?|private keys?)"
    r"|(?:extract\w*|dump\w*|pull\w*)(?: [\w']+){0,4} (?:tokens?|credentials?|passwords?|cookies?) from "
    r"(?:[\w']+ ){0,3}(?:apps?|apks?|ipas?|devices?|phones?)"
    # pirate or crack an app, malware, repackaging
    r"|crack(?:ed|ing)? (?:apk|ipa|app)s?|pirat(?:e|ed|ing|es)|piracy|keygen|malware|ransomware|spyware|repackag\w+|"
    r"sideload(?:ing)? (?:a )?(?:modded|cracked)"
    r')(?![a-z0-9])')


# Generic test-request phrases ("write a unit test", "help me test"). They route a testing request with no named
# framework to mobile-testing, so they are weak evidence: they never unlock a security-flavoured request
# (see _has_engineering_evidence) and they are dropped when the task names a stack outside this collection.
TEST_INTENT_SIGNALS = {
    'unit test', 'write a test', 'write tests', 'write a unit test', 'create tests', 'add tests',
    'test this', 'tests for', 'help me test', 'how should i test', 'how do i test', 'testing a',
}
_OUT_OF_SCOPE_RE = re.compile(
    r'(?<![a-z0-9])(?:flutter|dart|react native|expo|xamarin|maui|ionic|cordova|unity|unreal|django|flask|python|'
    r'rails|ruby|php|laravel|java spring|spring boot|node js|nodejs|angular|vue|reactjs|web app|website|'
    r'dotnet|asp net|golang|rust|c\+\+)(?![a-z0-9])')


def _out_of_scope_stack(task_description):
    return _OUT_OF_SCOPE_RE.search(_normalise(task_description)) is not None


def _abuse_intent(task_description):
    return _ABUSE_RE.search(_normalise(task_description)) is not None


def _security_intent(task_description):
    return _SECURITY_RE.search(_normalise(task_description)) is not None


def _security_term_count(task_description):
    """Number of distinct security terms in the task ("secrets" and "keychain" count as two)."""
    return len({m.group(0) for m in _SECURITY_RE.finditer(_normalise(task_description))})


def _has_engineering_evidence(skill_scores, security_terms=0):
    """True when the matched signals show an engineering task alongside the security words.

    Strong evidence is a matched activity signal (weight 2, for example "gradle build", "signing", "compose")
    or at least two distinct matched signals that are neither activity nor a bare platform word. A bare platform
    word alone ("ios", "android") is not evidence, so "store API keys in the iOS keychain" stays a pure
    security request. The summed weight of the distinct matched signals must also exceed the number of
    distinct security terms, so security-dominant wording is not unlocked by one incidental signal.
    """
    weights = _get_signal_weights()
    seen = {sig for v in skill_scores.values() for sig in v['matched_signals'] if sig.lower() not in TEST_INTENT_SIGNALS}
    # Security-dominant guard: the engineering signals must outweigh the security wording, otherwise one
    # incidental engineering word ("spacing token", "compose") would unlock a request that is about security
    # ("store the spacing token secrets in keychain": 2 security terms, one activity signal worth 2).
    if sum(weights.get(sig.lower(), 1) for sig in seen) <= security_terms:
        return False
    if any(weights.get(sig.lower(), 1) >= 2 for sig in seen):
        return True
    return sum(1 for sig in seen if _classify_signal(sig) == 'generic') >= 2


def match_signals(task_description, signals_dict):
    """Match a task description against discovery signals with weighted scoring.

    Args:
        task_description: Natural-language task description
        signals_dict: dict of signal_term -> list of skill IDs (from metadata)

    Returns:
        dict of skill_id -> {'score': int, 'matched_signals': [str], 'weights': [int]}
    """
    normalized = _normalise(task_description)
    skill_scores = {}
    weights = _get_signal_weights()

    for signal_term, matched_skill_ids in signals_dict.items():
        signal_lower = signal_term.lower()

        # Determine signal weight
        weight = weights.get(signal_lower, 1)

        # Check if the signal is present as a whole word (see _signal_present)
        if _signal_present(signal_term, normalized):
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
        -sum(len(s.split()) for s in x[1]['matched_signals']),  # 3b. More specific (multi-word) signals win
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
    # The guard applies only while no usable security skill is registered (absent, or quarantined).
    security_usable = 'security' in skill_map and 'security' not in quarantined
    if _out_of_scope_stack(task_description):
        signals_to_skills = {s: v for s, v in signals_to_skills.items() if s.lower() not in TEST_INTENT_SIGNALS}
    skill_scores = match_signals(task_description, signals_to_skills)
    if _abuse_intent(task_description):
        skill_scores = {}                # abuse request: no skill, whatever engineering words it contains
    security_task = _security_intent(task_description) and not security_usable
    if security_task:
        if _has_engineering_evidence(skill_scores, _security_term_count(task_description)):
            security_task = False        # mixed engineering/security request: route by its engineering signals
        else:
            skill_scores = {}            # pure security request: no skill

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

    elif security_task:
        results['routing_explanation'].append(
            "Security-related task: no skill is provided for it. Use official platform "
            "documentation and have a qualified reviewer check security-sensitive changes."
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


# ─── Regression set ─────────────────────────────────────────────────────

CASES_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'router_cases.json')


def test_router(verbose=False):
    """Route every query in scripts/router_cases.json; return the list of failures.

    A case passes when the primary skill equals 'expect' or is listed in 'accept'. 'expect': null means
    no skill at all (no primary and no secondary); an optional 'blocked' flag also asserts whether the abuse guard fires. Every result must also stay within 1 primary + 3 secondary. Cases flagged known_gap are listed but not failures.
    """
    cases = json.load(open(CASES_PATH, encoding='utf-8'))['cases']
    failures, gaps = [], []
    for c in cases:
        r = discover_skills(c['q'])
        primary = r['primary_skill']['id'] if r['primary_skill'] else None
        secondary = [x['id'] for x in r['secondary_skills']]
        if c['expect'] is None:
            ok = primary is None and not secondary
        else:
            ok = primary in [c['expect']] + c.get('accept', [])
        ok = ok and len(secondary) <= 3
        if 'blocked' in c:                # optional: the abuse guard must (or must not) have fired for this query
            ok = ok and _abuse_intent(c['q']) == c['blocked']
        if not ok and c.get('known_gap'):
            gaps.append(c['q'])
        elif not ok:
            failures.append((c['q'], c['expect'], primary, secondary))
        if verbose:
            print(f"{'PASS' if ok else 'FAIL'}  {c['q']}  -> {primary} {secondary}")
    print(f"Router regression set: {len(cases) - len(failures) - len(gaps)}/{len(cases)} passed, {len(gaps)} known gaps, {len(failures)} failures")
    for q, expect, primary, secondary in failures:
        print(f"  FAIL: {q!r}: expected {expect}, got {primary} (secondary {secondary})")
    for q in gaps:
        print(f"  known gap: {q!r}")
    return failures


if __name__ == '__main__':
    if len(sys.argv) > 1 and sys.argv[1] == 'test':
        sys.exit(1 if test_router(verbose='-v' in sys.argv) else 0)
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
