"""Area hubs (docs/area_hub_design.md): one narrative on the area template per area, a parent tag and the tags
under it, holding what the area's narratives share: its map, its canonical terms and its reused examples.

A hub declares its area by its first primary tag: the area is that tag and its descendants in tags.yaml. A
narrative is in the area of the hub whose tag is its home tag (lib/readingorder.py) or the nearest ancestor of it;
hubs aren't in any area.

A term row, in a hub's Shared terms or a narrative's Terminology, is `| **name** (alias, alias) | definition |`:
its names are the bold text without the parenthesized part, and each alias in the parentheses, compared
case-insensitively. A definition's canonical part is what comes before its instance, which starts at "; here," or
". Here,"; links to the hub (with their text), citations and markers are left out, other links keep their text,
and spaces, case and the closing punctuation don't count.

  check(root, rel, text)    SHARED_TERM_DRIFT (error): a Terminology row naming a term of its area's hub whose
                            canonical part differs from the hub's definition
  unshared(root)            TERM_NOT_SHARED (warning): a term two or more narratives of an area define in their
                            Terminology that the hub's Shared terms lacks (marker, annotation and abbreviation rows aside)
  sync(root, write)         AREA_LIST_OUTDATED (error): a hub's generated list of its narratives, in reading order,
                            each with its owns line, isn't current; with write, rewritten
"""

import os
import re

from . import annotations, compat, language, layout, manifest, markers, metadata, numbering, prerequisites, readingorder, tagtree
from .compat import mask_code_spans
from .util import read_text, write_text

TEMPLATE = 'area'
TERMS, EXAMPLES, OVERVIEW = 'Shared terms', 'Shared examples', 'Overview'
START = metadata.AREA_START + ': written by sllmwiki finish-narrative and wiki-check from the manifest; edit owns lines with finish-narrative --owns -->'
END = metadata.AREA_END
_CELL = re.compile(r'(?<!\\)\|')
_CITE = re.compile(r'\s*\[\\?\[[0-9]+\\?\]\]\([^)]*\)')
_LINK = re.compile(r'\[([^\]]*)\]\(([^)\s]*)\)')
_MARK = re.compile(r'\s*(?:\[→\]|\[->\]|\[\?\])(?!\()')
_INSTANCE = re.compile(r'[;.]\s*here\s*,', re.I)
_ABBREVIATION = re.compile(r'[A-Z][A-Z0-9&/-]*[A-Z0-9]s?\Z')


def cells(line):
    """A table row's cells, split at the pipes outside code spans and not escaped."""
    cuts = [m.start() for m in _CELL.finditer(mask_code_spans(line))]
    return [line[a + 1:b].strip() for a, b in zip(cuts, cuts[1:])]


def names(cell):
    """(main name, {every name}) of a term cell: the bold text without its parenthesized part, and each alias in it."""
    plain = _LINK.sub(lambda m: m.group(1), cell).replace('**', '').replace('`', '')
    main = ' '.join(re.sub(r'\([^)]*\)', ' ', plain).split())
    aliases = [' '.join(a.split()) for group in re.findall(r'\(([^)]*)\)', plain) for a in re.split(r'[,;]', group)]
    return main, {n.casefold() for n in [main] + aliases if n}


def canonical(definition, hub=None):
    """A definition's canonical part, normalized for comparing: before its instance ("; here," or ". Here,"), without
    links to the hub, citations or markers, other links as their text, spaces collapsed, case and closing punctuation dropped."""
    text = definition
    if hub:
        text = re.sub(r'\(?\s*\[[^\]]*\]\((?:\./)?' + re.escape(hub) + r'\.md(?:#[^)\s]*)?\)\s*\)?', ' ', text)
    text = _MARK.sub('', _CITE.sub('', text))
    text = _LINK.sub(lambda m: m.group(1), text)
    m = _INSTANCE.search(text)
    text = text[:m.start()] if m else text
    text = ' '.join(text.replace('**', '').replace('`', '').split())
    return text.rstrip(' .;:,').casefold()


def rows(text, section):
    """[(line, term cell, definition cell)] of the tables in a section (its subsections included), the header rows,
    markers' and readers' annotations' rows aside."""
    span = numbering.section(text, section)
    if not span:
        return []
    lines = text.split('\n')
    out = []
    for i in range(span[0], span[1]):
        line = lines[i].strip()
        if not line.startswith('|') or re.match(r'\|?[-: |]+\|?\Z', line):
            continue
        if i + 1 < span[1] and re.match(r'\s*\|?[-: |]+\|?\s*\Z', lines[i + 1]) and '-' in lines[i + 1]:
            continue  # a header row: the rule follows it
        row = cells(line if line.endswith('|') else line + '|')
        if len(row) < 2 or row[0].replace('**', '').strip() in markers.MARKERS or row[0] == f'**{annotations.TERM}**':
            continue
        out.append((i, row[0], row[1]))
    return out


def hubs(narratives):
    """{hub slug: its area's tag}: every narrative on the area template, by its first primary tag."""
    out = {}
    for slug, e in narratives.items():
        primary = ((e or {}).get('tags') or {}).get('primary') or []
        if (e or {}).get('template') == TEMPLATE and primary:
            out[slug] = primary[0]
    return out


def members(tree):
    """{hub slug: [the narratives in its area]}: each narrative (hubs aside) goes to the hub of its home tag's nearest area."""
    found = hubs(tree.narratives)
    by_tag = {}
    for hub, tag in sorted(found.items()):
        by_tag.setdefault(tag, hub)
    out = {hub: [] for hub in found}
    for slug, home in readingorder.homes(tree).items():
        if slug in found:
            continue
        hub = next((by_tag[t] for t in [home] + tree.ancestors(home) if t in by_tag), None)
        if hub:
            out[hub].append(slug)
    return out


def hub_of(tree, slug):
    """The hub whose area the narrative is in, or None."""
    return next((hub for hub, slugs in members(tree).items() if slug in slugs), None)


def _tree(root):
    return tagtree.Tree(manifest.load(root, 'tags'), {}, manifest.load(root, 'narratives'))


def _shared(root, hub):
    """{name: (main name, canonical definition)} of a hub's Shared terms, every name of each row."""
    path = os.path.join(root, layout.NARRATIVES, f'{hub}.md')
    text = read_text(path) if os.path.isfile(path) else ''
    out = {}
    for _, term, definition in rows(text, TERMS):
        main, every = names(term)
        for n in every:
            out.setdefault(n, (main, canonical(definition, hub)))
    return out


def check(root, rel, text):
    """[(severity, code, line, message)]: SHARED_TERM_DRIFT for each Terminology row whose canonical part differs from
    the definition its area's hub gives the term."""
    slug = os.path.splitext(os.path.basename(rel))[0]
    tree = _tree(root)
    if slug not in tree.narratives or slug in hubs(tree.narratives):
        return []
    hub = hub_of(tree, slug)
    if not hub:
        return []
    shared = _shared(root, hub)
    out = []
    for i, term, definition in rows(text, 'Terminology'):
        _, every = names(term)
        found = next((shared[n] for n in sorted(every) if n in shared), None)
        if found and canonical(definition, hub) != found[1]:
            out.append(('error', 'SHARED_TERM_DRIFT', i + 1, f'"{found[0]}" is defined in {hub}\'s Shared terms: copy its definition word '
                                                            'for word and link it there, then add this narrative\'s instance after "; here,"'))
    return out


def unshared(root):
    """[(severity, code, file, message)]: TERM_NOT_SHARED for each term two or more narratives of an area define
    that its hub's Shared terms lacks."""
    tree = _tree(root)
    out = []
    for hub, slugs in sorted(members(tree).items()):
        shared = _shared(root, hub)
        seen = {}
        for slug in sorted(slugs):
            path = os.path.join(root, layout.NARRATIVES, f'{slug}.md')
            if not os.path.isfile(path):
                continue
            for _, term, _ in rows(read_text(path), 'Terminology'):
                main, every = names(term)
                if not main or _ABBREVIATION.match(main) or every & set(shared):
                    continue
                entry = seen.setdefault(main.casefold(), (main, []))
                if slug not in entry[1]:
                    entry[1].append(slug)
        for key in sorted(seen):
            main, users = seen[key]
            if len(users) > 1:
                out.append(('warning', 'TERM_NOT_SHARED', f'{layout.NARRATIVES}/{hub}.md',
                            f'"{main}" is defined in {", ".join(users)}: give it one definition in {hub}\'s Shared terms, '
                            'and have each copy it'))
    return out


def _region(tree, hub, slugs, infos, pack):
    """The generated list's lines: the area's narratives in reading order, each with its owns line (or first key takeaway)."""
    homes = readingorder.homes(tree)
    place = {t: i for i, (_, t) in enumerate(tree.walk())}
    needs = prerequisites.graph(tree.narratives)
    found = [s for s in slugs if infos[s]]
    key = lambda s: (place.get(homes.get(s), 0), readingorder.template_rank((tree.narratives[s] or {}).get('template')),  # noqa: E731
                     infos[s].title.casefold(), s)
    lines = []
    for i, s in enumerate(readingorder.topological(found, needs, key), 1):
        info = infos[s]
        line = (tree.narratives[s] or {}).get('owns') or info.takeaway
        about = pack.t(prerequisites.ABOUT).replace('{n}', str(info.minutes))
        lines.append(compat.escape(f'{i}. [{prerequisites._bracketed(info.title)}]({s}.md) ({about})' + (f': {line}' if line else ''))[0])
    return [START, ''] + lines + ['', END]


def render(text, region):
    """text with its generated list at the end of its Overview section (replacing the one there); unchanged without one."""
    lines = text.split('\n')
    start = next((i for i, line in enumerate(lines) if line.startswith(metadata.AREA_START)), None)
    if start is not None:
        end = next((i for i in range(start, len(lines)) if lines[i].strip() == END), start)
        lines = prerequisites._splice(lines, start, end + 1, region)
        return '\n'.join(lines)
    span = numbering.section(text, OVERVIEW)
    if not span:
        return text
    return '\n'.join(prerequisites._splice(lines, span[1], span[1], region))


def sync(root, write=False):
    """(findings, changed paths): each hub whose generated list isn't current; with write, rewritten."""
    from . import config
    tree = _tree(root)
    infos = prerequisites.Infos(root)
    default = config.get(root).settings['language']
    findings, changed, before = [], [], {}
    for hub, slugs in sorted(members(tree).items()):
        rel = f'{layout.NARRATIVES}/{hub}.md'
        if not infos[hub]:
            continue
        text = read_text(os.path.join(root, rel))
        new = render(text, _region(tree, hub, slugs, infos, language.for_narrative(text, default)[1]))
        if new == text:
            continue
        if write:
            before[hub] = text
            write_text(os.path.join(root, rel), new)
            changed.append(rel)
        else:
            findings.append(('error', 'AREA_LIST_OUTDATED', rel, f'{hub}: the list of its area\'s narratives is out of date '
                                                                 '(wiki-check --fix rewrites it)'))
    if before:
        manifest.repin(root, before)
    return findings, changed
