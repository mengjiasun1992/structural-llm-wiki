"""Tag overviews (docs/tag_overview_design.md): one narrative on the tag_overview template per parent tag, holding what
the narratives under that tag share: its map, its reused examples and its Glossary of canonical terms.

An overview declares its tag by its first primary tag: it covers that tag and its descendants in tags.yaml. A
narrative is covered by the overview whose tag is its home tag (lib/readingorder.py) or the nearest ancestor of it;
overviews cover no overview.

The Glossary is one table per first letter, under a ### heading for each (### A, ### B, …; 0-9 for terms that don't
start with a letter), in alphabetical order: | Term | Kind | Definition | Link |. A term cell is
`**full name** (ABBR), also: other name, other name`; a narrative's Terminology row has the same first cell. Its names
are the bold text without the parenthesized part, each abbreviation in the parentheses, and each name after "also:",
compared case-insensitively. A definition's canonical part is what comes before its instance, which starts at
"; here," or ". Here,"; links to the overview (with their text), citations and markers are left out, other links keep
their text, and spaces, case and the closing punctuation don't count.

  check(root, rel, text)    SHARED_TERM_DRIFT (error): a Terminology row naming a term of its tag overview's Glossary
                            whose canonical part differs from the Glossary's definition
  check_glossary(text)      GLOSSARY_ORDER (warning): a Glossary row out of alphabetical order, or under another letter
  unshared(root)            TERM_NOT_SHARED (warning): a term two or more narratives under a tag overview define in their
                            Terminology that its Glossary lacks (marker, annotation and abbreviation rows aside)
  sync(root, write)         TAG_OVERVIEW_LIST_OUTDATED (error): an overview's generated list of its narratives, in reading
                            order, each with its owns line, isn't current; with write, rewritten
"""

import os
import re

from . import annotations, compat, language, layout, manifest, markers, metadata, numbering, prerequisites, readingorder, tagtree
from .compat import mask_code_spans
from .util import read_text, write_text

TEMPLATE = 'tag_overview'
GLOSSARY, OVERVIEW = 'Glossary', 'Overview'
OTHER = '0-9'  # the Glossary's heading for terms that don't start with a letter
START = metadata.OVERVIEW_START + ': written by sllmwiki finish-narrative and wiki-check from the manifest; edit owns lines with finish-narrative --owns -->'
END = metadata.OVERVIEW_END
_CELL = re.compile(r'(?<!\\)\|')
_CITE = re.compile(r'\s*\[\\?\[[0-9]+\\?\]\]\([^)]*\)')
_LINK = re.compile(r'\[([^\]]*)\]\(([^)\s]*)\)')
_MARK = re.compile(r'\s*(?:\[→\]|\[->\]|\[\?\])(?!\()')
_INSTANCE = re.compile(r'[;.]\s*here\s*,', re.I)
_ALSO = re.compile(r'[,;]?\s*\balso\s*:', re.I)
_ABBREVIATION = re.compile(r'[A-Z][A-Z0-9&/-]*[A-Z0-9]s?\Z')


def cells(line):
    """A table row's cells, split at the pipes outside code spans and not escaped."""
    cuts = [m.start() for m in _CELL.finditer(mask_code_spans(line))]
    return [line[a + 1:b].strip() for a, b in zip(cuts, cuts[1:])]


def names(cell):
    """(main name, {every name}) of a term cell: the bold text without its parenthesized part, each abbreviation in
    the parentheses, and each name after "also:"."""
    plain = _LINK.sub(lambda m: m.group(1), cell).replace('**', '').replace('`', '')
    m = _ALSO.search(plain)
    head, also = (plain[:m.start()], plain[m.end():]) if m else (plain, '')
    main = ' '.join(re.sub(r'\([^)]*\)', ' ', head).split())
    others = [a for group in re.findall(r'\(([^)]*)\)', head) for a in re.split(r'[,;]', group)] + re.split(r'[,;]', also)
    return main, {' '.join(n.split()).casefold() for n in [main] + others if n.strip()}


def canonical(definition, overview=None):
    """A definition's canonical part, normalized for comparing: before its instance ("; here," or ". Here,"), without
    links to the overview, citations or markers, other links as their text, spaces collapsed, case and closing punctuation dropped."""
    text = definition
    if overview:
        text = re.sub(r'\(?\s*\[[^\]]*\]\((?:\./)?' + re.escape(overview) + r'\.md(?:#[^)\s]*)?\)\s*\)?', ' ', text)
    text = _MARK.sub('', _CITE.sub('', text))
    text = _LINK.sub(lambda m: m.group(1), text)
    m = _INSTANCE.search(text)
    text = text[:m.start()] if m else text
    text = ' '.join(text.replace('**', '').replace('`', '').split())
    return text.rstrip(' .;:,').casefold()


def _span(text, english, level):
    """(start, end) of the first section of level titled english in any language: a narrative's own ## Glossary, not
    the Appendix's ### Glossary."""
    want = {n.lower() for n in language.names(english)}
    heads = numbering.headings(text)
    for h in heads:
        if h.level == level and markers.unmark(h.title).lower() in want:
            return h.line, next((x.line for x in heads if x.line > h.line and x.level <= level), len(text.split('\n')))
    return None


def rows(text, section):
    """[(line, [cells])] of the tables in the ## section so titled (its subsections included), the header rows,
    markers' and readers' annotations' rows aside."""
    span = _span(text, section, 2)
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
        out.append((i, row))
    return out


def letter(name):
    """The Glossary heading a term goes under: its first letter, in capitals, or 0-9."""
    first = name.strip()[:1]
    return first.upper() if first.isalpha() else OTHER


def check_glossary(text):
    """[(severity, code, line, message)]: GLOSSARY_ORDER for each Glossary row out of alphabetical order, or under a
    ### heading that isn't its first letter."""
    span = _span(text, GLOSSARY, 2)
    if not span:
        return []
    heads = [h for h in numbering.headings(text) if h.level == 3 and span[0] < h.line < span[1]]
    out, last = [], None
    for i, row in rows(text, GLOSSARY):
        main = names(row[0])[0]
        under = next((h.title for h in reversed(heads) if h.line < i), None)
        if under != letter(main):  # a misplaced row is reported once, and the order goes on from the row before it
            out.append(('warning', 'GLOSSARY_ORDER', i + 1, f'"{main}" goes under ### {letter(main)}, not '
                                                            + (f'### {under}' if under else 'straight under the Glossary')))
            continue
        if last is not None and main.casefold() < last.casefold():
            out.append(('warning', 'GLOSSARY_ORDER', i + 1, f'"{main}" comes before "{last}": keep the Glossary alphabetical'))
        last = main
    return out


def overviews(narratives):
    """{overview slug: its tag}: every narrative on the tag_overview template, by its first primary tag."""
    out = {}
    for slug, e in narratives.items():
        primary = ((e or {}).get('tags') or {}).get('primary') or []
        if (e or {}).get('template') == TEMPLATE and primary:
            out[slug] = primary[0]
    return out


def members(tree):
    """{overview slug: [the narratives it covers]}: each narrative (overviews aside) goes to the overview of its home
    tag or of the nearest ancestor that has one."""
    found = overviews(tree.narratives)
    by_tag = {}
    for slug, tag in sorted(found.items()):
        by_tag.setdefault(tag, slug)
    out = {slug: [] for slug in found}
    for slug, home in readingorder.homes(tree).items():
        if slug in found:
            continue
        overview = next((by_tag[t] for t in [home] + tree.ancestors(home) if t in by_tag), None)
        if overview:
            out[overview].append(slug)
    return out


def overview_of(tree, slug):
    """The tag overview covering the narrative, or None."""
    return next((o for o, slugs in members(tree).items() if slug in slugs), None)


def _tree(root):
    return tagtree.Tree(manifest.load(root, 'tags'), {}, manifest.load(root, 'narratives'))


def _shared(root, overview):
    """{name: (main name, canonical definition)} of an overview's Glossary (its third column), every name of each row."""
    path = os.path.join(root, layout.NARRATIVES, f'{overview}.md')
    text = read_text(path) if os.path.isfile(path) else ''
    out = {}
    for _, row in rows(text, GLOSSARY):
        main, every = names(row[0])
        definition = row[2] if len(row) > 2 else row[-1]
        for n in every:
            out.setdefault(n, (main, canonical(definition, overview)))
    return out


def check(root, rel, text):
    """[(severity, code, line, message)]: SHARED_TERM_DRIFT for each Terminology row whose canonical part differs from
    the definition its tag overview's Glossary gives the term."""
    slug = os.path.splitext(os.path.basename(rel))[0]
    tree = _tree(root)
    if slug not in tree.narratives or slug in overviews(tree.narratives):
        return []
    overview = overview_of(tree, slug)
    if not overview:
        return []
    shared = _shared(root, overview)
    out = []
    for i, row in rows(text, 'Terminology'):
        _, every = names(row[0])
        found = next((shared[n] for n in sorted(every) if n in shared), None)
        if found and canonical(row[1], overview) != found[1]:
            out.append(('error', 'SHARED_TERM_DRIFT', i + 1, f'"{found[0]}" is defined in the Glossary of the tag overview {overview}: copy '
                                                            'its definition word for word and link it there, then add this narrative\'s '
                                                            'instance after "; here,"'))
    return out


def unshared(root):
    """[(severity, code, file, message)]: TERM_NOT_SHARED for each term two or more narratives under a tag overview define
    that its Glossary lacks."""
    tree = _tree(root)
    out = []
    for overview, slugs in sorted(members(tree).items()):
        shared = _shared(root, overview)
        seen = {}
        for slug in sorted(slugs):
            path = os.path.join(root, layout.NARRATIVES, f'{slug}.md')
            if not os.path.isfile(path):
                continue
            for _, row in rows(read_text(path), 'Terminology'):
                main, every = names(row[0])
                if not main or _ABBREVIATION.match(main) or every & set(shared):
                    continue
                entry = seen.setdefault(main.casefold(), (main, []))
                if slug not in entry[1]:
                    entry[1].append(slug)
        for key in sorted(seen):
            main, users = seen[key]
            if len(users) > 1:
                out.append(('warning', 'TERM_NOT_SHARED', f'{layout.NARRATIVES}/{overview}.md',
                            f'"{main}" is defined in {", ".join(users)}: give it one definition in the Glossary of the tag overview '
                            f'{overview}, and have each copy it'))
    return out


def _region(tree, slugs, infos, pack):
    """The generated list's lines: the narratives in reading order, each with its owns line (or first key takeaway)."""
    homes = readingorder.homes(tree)
    place = {t: i for i, (_, t) in enumerate(tree.walk())}
    needs = prerequisites.graph(tree.narratives)
    found = [s for s in slugs if infos[s]]

    def key(s):
        return (place.get(homes.get(s), 0), readingorder.template_rank((tree.narratives[s] or {}).get('template')), infos[s].title.casefold(), s)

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
    start = next((i for i, line in enumerate(lines) if line.startswith(metadata.OVERVIEW_START)), None)
    if start is not None:
        end = next((i for i in range(start, len(lines)) if lines[i].strip() == END), start)
        return '\n'.join(prerequisites._splice(lines, start, end + 1, region))
    span = numbering.section(text, OVERVIEW)
    if not span:
        return text
    return '\n'.join(prerequisites._splice(lines, span[1], span[1], region))


def sync(root, write=False):
    """(findings, changed paths): each tag overview whose generated list isn't current; with write, rewritten."""
    from . import config
    tree = _tree(root)
    infos = prerequisites.Infos(root)
    default = config.get(root).settings['language']
    findings, changed, before = [], [], {}
    for overview, slugs in sorted(members(tree).items()):
        rel = f'{layout.NARRATIVES}/{overview}.md'
        if not infos[overview]:
            continue
        text = read_text(os.path.join(root, rel))
        new = render(text, _region(tree, slugs, infos, language.for_narrative(text, default)[1]))
        if new == text:
            continue
        if write:
            before[overview] = text
            write_text(os.path.join(root, rel), new)
            changed.append(rel)
        else:
            findings.append(('error', 'TAG_OVERVIEW_LIST_OUTDATED', rel, f'{overview}: the list of the narratives it covers is out of '
                                                                         'date (wiki-check --fix rewrites it)'))
    if before:
        manifest.repin(root, before)
    return findings, changed
