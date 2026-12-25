#!/usr/bin/env python3
"""Generate and verify the agent adapters (stdlib only, offline, no model calls).

  python3 scripts/agent_adapters.py build   # (re)create adapter links and instruction files
  python3 scripts/agent_adapters.py check   # verify front matter, links, exclusion, no duplicates
  python3 scripts/agent_adapters.py install --agent claude|codex --dest <project-or-home> [--force]
      # copy-install the non-quarantined skills into another project (or ~) as real files; use this on Windows
      # clones without symlink support or when the repo is not at a stable path. Copies are generated, never edited.

Canonical skills stay in skills/<id>/SKILL.md. Adapters contain only symlinks to them (Claude Code, Codex)
and short instruction files (AGENTS.md, CLAUDE.md, .cursor/rules/mobile-skills.mdc). The set of exposed skills is
every skill in skills/metadata.yaml whose status is not "quarantined"; quarantined skills get no link and are
never named in adapter files.
"""
import os, re, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
LINK_DIRS = ['.claude/skills', '.agents/skills']          # Claude Code, Codex
TEXT_FILES = ['AGENTS.md', 'CLAUDE.md', '.cursor/rules/mobile-skills.mdc']
NAME_RE = re.compile(r'^[a-z0-9]+(-[a-z0-9]+)*$')


def p(*a): return os.path.join(ROOT, *a)


def skills_meta():
    """[(id, status)] in metadata order."""
    text = open(p('skills', 'metadata.yaml'), encoding='utf-8').read()
    out = []
    for m in re.finditer(r'(?m)^  - id: "([^"]+)"\n((?:    .*\n|\n)+)', text):
        st = re.search(r'(?m)^    status: "([^"]+)"', m.group(2))
        out.append((m.group(1), st.group(1) if st else 'implemented'))
    return out


def front_matter(path):
    """Parse the simple front matter we use (flat keys + one-level metadata map). Returns dict or None."""
    t = open(path, encoding='utf-8').read()
    m = re.match(r'---\n(.*?)\n---\n', t, re.S)
    if not m:
        return None
    d, cur = {}, None
    for line in m.group(1).split('\n'):
        if re.match(r'^\S', line):
            k, _, v = line.partition(':')
            v = v.strip()
            if v == '':
                d[k], cur = {}, k
            else:
                d[k], cur = v.strip('"'), None
        elif cur is not None and line.strip():
            k, _, v = line.strip().partition(':')
            d[cur][k] = v.strip().strip('"')
    return d


def exposed():
    return [i for i, s in skills_meta() if s != 'quarantined']


def blocked():
    return [i for i, s in skills_meta() if s == 'quarantined']


def purpose(i):
    fm = front_matter(p('skills', i, 'SKILL.md'))
    text = re.split(r':|;| plus ', fm['description'])[0].strip()
    if len(text) > 100:
        text = text.split(' for ')[0]
    return text


def agents_md():
    rows = '\n'.join(f'| `{i}` | {purpose(i)} |' for i in exposed())
    return f"""# Mobile Engineering Skills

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
{rows}
"""


def claude_md():
    return """# Mobile Engineering Skills (Claude Code)

@AGENTS.md

Claude Code lists the skills above natively from `.claude/skills/` (links to `skills/<id>/SKILL.md`);
invoke the one that matches the task instead of reading several.
"""


def cursor_mdc():
    rows = '\n'.join(f'- `skills/{i}/SKILL.md`: {purpose(i)}' for i in exposed())
    return f"""---
description: Mobile engineering skills for Android, iOS, Kotlin, Swift, KMP, UI/UX, architecture, design systems, performance, build and release. Use when working on mobile app code, builds or releases.
alwaysApply: false
---

Open the one skill file that matches the task and follow its Topic Router for anything else; do not open all of them.
To route automatically run `python3 scripts/topic_router.py "<task in one sentence>"` and open the returned file.

{rows}
"""


def write(rel, text):
    path = p(rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    open(path, 'w', encoding='utf-8').write(text)


def build():
    ids = exposed()
    for d in LINK_DIRS:
        base = p(d)
        os.makedirs(base, exist_ok=True)
        for name in os.listdir(base):                      # remove stale links (never real files)
            full = os.path.join(base, name)
            if os.path.islink(full) and name not in ids:
                os.unlink(full)
        for i in ids:
            full = os.path.join(base, i)
            target = os.path.relpath(p('skills', i), base)
            if os.path.islink(full) and os.readlink(full) == target:
                continue
            if os.path.lexists(full):
                raise SystemExit(f'refusing to overwrite non-link {full}')
            os.symlink(target, full)
    write('AGENTS.md', agents_md())
    write('CLAUDE.md', claude_md())
    write('.cursor/rules/mobile-skills.mdc', cursor_mdc())
    print(f'built adapters for {len(ids)} skills; excluded: {len(blocked())} quarantined')


def check():
    bad, ok = [], []

    def ck(name, cond, detail=''):
        (ok if cond else bad).append(f'{name}' + (f' ({detail})' if detail and not cond else ''))

    meta = skills_meta()
    ids, blk = exposed(), blocked()
    dirs = sorted(d for d in os.listdir(p('skills')) if os.path.isdir(p('skills', d)))
    # quarantined skills may be absent from a public distribution; every other id must match a directory exactly
    ck('usable metadata ids == non-quarantined skill directories', sorted(ids) == [d for d in dirs if d not in blk], f'{sorted(set(ids) ^ {d for d in dirs if d not in blk})}')
    ck('13 usable skills exposed', len(ids) == 13, len(ids))
    for i in ids:
        path = p('skills', i, 'SKILL.md')
        fm = front_matter(path)
        ck(f'{i}: starts with --- front matter', fm is not None)
        if fm is None:
            continue
        ck(f'{i}: name == directory and valid', fm.get('name') == i and NAME_RE.match(i) is not None and len(i) <= 64, fm.get('name'))
        ck(f'{i}: description present, <= 1024 chars', 0 < len(fm.get('description', '')) <= 1024, len(fm.get('description', '')))
        ck(f'{i}: license + metadata map present', bool(fm.get('license')) and isinstance(fm.get('metadata'), dict) and 'version' in fm['metadata'])
        ck(f'{i}: only allowed keys', set(fm) <= {'name', 'description', 'license', 'metadata', 'compatibility', 'allowed-tools'}, sorted(fm))
        ck(f'{i}: no unverified tested_models claim', 'tested_models' not in fm.get('metadata', {}) and 'tested_models' not in open(path, encoding='utf-8').read()[:900])
        ck(f'{i}: no legacy "## YAML Frontmatter" block', '## YAML Frontmatter' not in open(path, encoding='utf-8').read())
    for d in LINK_DIRS:
        base = p(d)
        names = sorted(os.listdir(base)) if os.path.isdir(base) else []
        ck(f'{d}: exactly the exposed skills', names == sorted(ids), sorted(set(names) ^ set(ids)))
        for n in names:
            full = os.path.join(base, n)
            ck(f'{d}/{n}: is a symlink (no copy)', os.path.islink(full))
            real = os.path.realpath(full)
            ck(f'{d}/{n}: resolves to canonical skills/{n} with SKILL.md', real == os.path.realpath(p('skills', n)) and os.path.isfile(os.path.join(real, 'SKILL.md')))
        regular = [os.path.join(dp, f) for dp, _, fs in os.walk(base, followlinks=False) for f in fs]
        ck(f'{d}: contains no regular files', not regular, regular[:3])
        for b in blk:
            ck(f'{d}: no entry for quarantined {b}', not os.path.lexists(os.path.join(base, b)))
    for rel in TEXT_FILES:
        path = p(rel)
        ck(f'{rel}: exists', os.path.isfile(path))
        if not os.path.isfile(path):
            continue
        txt = open(path, encoding='utf-8').read()
        ck(f'{rel}: under 32 KiB (Codex default cap)', len(txt.encode()) < 32 * 1024, len(txt.encode()))
        for b in blk:
            ck(f'{rel}: does not name quarantined skill', not re.search(r'(?<![a-z-])' + re.escape(b) + r'(?![a-z-])', txt, re.I))
        for ref in set(re.findall(r'`((?:skills|scripts)/[^`<>\s"]+)`', txt)):
            ck(f'{rel}: path {ref} resolves', os.path.exists(p(ref)))
        for i in ids:
            if rel != 'CLAUDE.md':
                ck(f'{rel}: lists {i}', i in txt)
    ck('CLAUDE.md imports AGENTS.md', '@AGENTS.md' in open(p('CLAUDE.md'), encoding='utf-8').read())
    mdc = open(p('.cursor/rules/mobile-skills.mdc'), encoding='utf-8').read()
    ck('cursor rule has front matter with description and alwaysApply: false', re.match(r'---\ndescription: .+\nalwaysApply: false\n---\n', mdc) is not None)
    cur = [f for dp, _, fs in os.walk(p('.cursor')) for f in fs]
    ck('.cursor contains only the one rule file', cur == ['mobile-skills.mdc'], cur)
    print(f'{len(ok)} checks pass, {len(bad)} fail')
    for b in bad:
        print('FAIL', b)
    return 0 if not bad else 1


def install(argv):
    import shutil
    args = dict(zip(argv[::2], argv[1::2])) if '--force' not in argv else dict(zip([a for a in argv if a != '--force'][::2], [a for a in argv if a != '--force'][1::2]))
    force = '--force' in argv
    sub = {'claude': '.claude/skills', 'codex': '.agents/skills'}.get(args.get('--agent'))
    if not sub or not args.get('--dest'):
        raise SystemExit('usage: install --agent claude|codex --dest <dir> [--force]')
    base = os.path.join(os.path.abspath(os.path.expanduser(args['--dest'])), sub)
    os.makedirs(base, exist_ok=True)
    for i in exposed():
        dst = os.path.join(base, i)
        if os.path.lexists(dst):
            if not force:
                print(f'skip {dst} (exists; use --force to replace)')
                continue
            shutil.rmtree(dst) if os.path.isdir(dst) and not os.path.islink(dst) else os.unlink(dst)
        shutil.copytree(p('skills', i), dst)
        print(f'installed {i}')
    print(f'done: {base}')


if __name__ == '__main__':
    cmd = sys.argv[1] if len(sys.argv) > 1 else ''
    if cmd == 'build':
        build()
    elif cmd == 'install':
        install(sys.argv[2:])
    elif cmd == 'check':
        sys.exit(check())
    else:
        print(__doc__)
        sys.exit(2)
