"""Tag overviews (docs/tag_overview_design.md): one narrative on the tag_overview template per parent tag, holding what
the narratives under that tag share: its map, its reused examples and its Glossary of canonical terms.

An overview declares its tag by its first primary tag: it covers that tag and its descendants in tags.yaml. A
narrative is covered by the overview whose tag is its home tag (lib/readingorder.py) or the nearest ancestor of it;
overviews cover no overview.

The Glossary is one table per first letter, under a ### heading for each (### A, ### B, …; 0-9 for terms that don't
start with a letter; a letter past SECTION_ROWS rows split into ranges, ### Pa–Pl), in alphabetical order:
| Term | Kind | Definition | Link |, its Kind one of KINDS. A term lives in exactly one Glossary in the wiki. A term cell is
`**full name** (ABBR), also: other name, other name`; a narrative's Terminology row has the same first cell, or writes
the "also:" list in the parentheses (`(also: other name)`, `(ABBR; also: other name)`). Its names
are the bold text without the parenthesized part, each abbreviation in the parentheses, and each name after "also:",
compared case-insensitively. A definition's canonical part is what comes before its instance, which starts at
"; here," or ". Here,"; links to the overview (with their text), citations and markers are left out, other links keep
their text, and spaces, case and the closing punctuation don't count.

  check(root, rel, text)    for a narrative a tag overview covers, and the overview itself, whose Terminology only gives
                            context to Glossary terms: TERM_NOT_IN_GLOSSARY (error), a row whose term no Glossary holds
                            (marker, annotation and abbreviation rows aside); TERMINOLOGY_LINK_MISSING (warning), no
                            line before the table linking a Glossary; SHARED_TERM_DRIFT (error), a row restating the
                            Glossary's definition (it carries a citation, or its canonical part opens with the whole
                            definition, is its first three words or more, or shares its first PREFIX_WORDS). Elsewhere,
                            SHARED_TERM_DRIFT for a row naming a Glossary term that restates its definition otherwise
                            (a link and the instance alone pass). Everywhere, TERM_NOT_PRIMARY: a Terminology row
                            (error) or prose (warning) using an "also:" alias instead of the row's primary name, an
                            alias that is only its abbreviation aside; GLOSSARY_LETTER_LINK (warning), a link to another
                            tag overview's Glossary letter or range section, whose number shifts when a letter is added,
                            instead of its Glossary section
  abbreviations(root, primary, template)
                            the abbreviations a Glossary gives its terms, for a narrative an overview covers:
                            finish-narrative adds no Terminology row for them
  check_glossary(text)      in a tag overview, warnings: GLOSSARY_ORDER, a row out of alphabetical order or under another
                            letter or range; GLOSSARY_SECTION_LONG, a section past SECTION_ROWS rows; GLOSSARY_KIND_UNKNOWN,
                            a Kind not in KINDS; SHARED_EXAMPLE_LONG, a shared example past EXAMPLE_WORDS words
  unshared(root)            TERM_NOT_SHARED (warning): a term two or more narratives under a tag overview define in their
                            Terminology that no Glossary holds (marker, annotation and abbreviation rows aside)
  clashes(root)             TERM_NAME_CLASH (error): one name two Glossary rows define differently (a bare word both list
                            after "also:" aside: each row names it precisely); GLOSSARY_DUPLICATE
                            (warning): a term two Glossaries both hold, which belongs in one
  areas(tree)               a domain overview's areas: the overviews nearest under it
  sync(root, write)         TAG_OVERVIEW_LIST_OUTDATED (error): an overview's generated list, its areas in reading order
                            (lib/domains.py) then its narratives in reading order, each with its owns line, isn't
                            current; with write, rewritten
"""

import os
import re

from . import annotations, compat, language, layout, manifest, markers, metadata, numbering, prerequisites, readingorder, tagtree, xrefs
from .compat import mask_code_spans
from .util import read_text, write_text

TEMPLATE = 'tag_overview'
GLOSSARY, OVERVIEW = 'Glossary', 'Overview'
OTHER = '0-9'  # the Glossary's heading for terms that don't start with a letter
SECTION_ROWS = 15  # past this many rows, a letter's section splits into ranges by the next letters (### Pa–Pl)
PREFIX_WORDS = 5  # a Terminology row opening with the definition's first this many words restates it
EXAMPLE_WORDS = 250  # a shared example's budget: it sets up the situation; one that needs more is its own page
# The Glossary's Kind labels, which the tag_overview guide lists (test_tagoverview keeps them equal): extend both together
KINDS = ('concept', 'algorithm', 'model', 'library', 'framework', 'service', 'API or protocol', 'hardware', 'metric', 'data')
_RANGE = re.compile(r'([A-Za-z]{1,3})\s*[–-]\s*([A-Za-z]{1,3})\Z')
START = metadata.OVERVIEW_START + ': written by sllmwiki finish-narrative and wiki-check from the manifest; edit owns lines with finish-narrative --owns -->'
END = metadata.OVERVIEW_END
_CELL = re.compile(r'(?<!\\)\|')
_CITE = re.compile(r'\s*\[\\?\[[0-9]+\\?\]\]\([^)]*\)')
_LINK = re.compile(r'\[([^\]]*)\]\(([^)\s]*)\)')
_MARK = re.compile(r'\s*(?:\[→\]|\[->\]|\[\?\])(?!\()')
_INSTANCE = re.compile(r'(?:\A|[;.])\s*here\s*,', re.I)
_ALSO = re.compile(r'[,;]?\s*\balso\s*:', re.I)
_PAREN_ALSO = re.compile(r'\(([^()]*?)[,;]?\s*\balso\s*:([^()]*)\)', re.I)
_ABBREVIATION = re.compile(r'[A-Z][A-Z0-9&/-]*[A-Z0-9]s?\Z')


def cells(line):
    """A table row's cells, split at the pipes outside code spans and not escaped."""
    cuts = [m.start() for m in _CELL.finditer(mask_code_spans(line))]
    return [line[a + 1:b].strip() for a, b in zip(cuts, cuts[1:])]


def _plain(cell):
    """A term cell's text: links as their text, no bold or code marks, and an "also:" list written in parentheses
    ("**Verifier** (also: checker)", "**X** (ABBR; also: y)") moved after them, as a Glossary writes it."""
    plain = _LINK.sub(lambda m: m.group(1), cell).replace('**', '').replace('`', '')
    return _PAREN_ALSO.sub(lambda m: (f'({m.group(1).strip()})' if m.group(1).strip() else '') + ', also:' + m.group(2), plain)


def names(cell):
    """(main name, {every name}) of a term cell: the bold text without its parenthesized part, each abbreviation in
    the parentheses, and each name after "also:"."""
    plain = _plain(cell)
    m = _ALSO.search(plain)
    head, also = (plain[:m.start()], plain[m.end():]) if m else (plain, '')
    main = ' '.join(re.sub(r'\([^)]*\)', ' ', head).split())
    others = [a for group in re.findall(r'\(([^)]*)\)', head) for a in re.split(r'[,;]', group)] + re.split(r'[,;]', also)
    return main, {' '.join(n.split()).casefold() for n in [main] + others if n.strip()}


def aliases(cell):
    """The names a term cell lists after "also:", lowercase: what a narrative writes as the primary name instead."""
    plain = _plain(cell)
    m = _ALSO.search(plain)
    return {' '.join(a.split()).casefold() for a in re.split(r'[,;]', plain[m.end():]) if a.strip()} if m else set()


def _initials(alias, main):
    """Whether alias is only main's abbreviation (its words' first letters), which stays allowed."""
    return re.sub(r'[^a-z0-9]', '', alias.casefold()) == ''.join(w[0] for w in re.split(r'[\s-]+', main.casefold()) if w)


def canonical(definition, overview=None):
    """A definition's canonical part, normalized for comparing: before its instance ("here," opening it, or after
    ";" or "."; '' when the row gives only the instance), without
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


def fits(name, heading):
    """Whether a term belongs under a Glossary heading: its letter, 0-9, or a range by the next letters (Pa–Pl)."""
    m = _RANGE.match(heading.strip())
    if m and len(m.group(1)) + len(m.group(2)) > 2:
        lo, hi, key = m.group(1).casefold(), m.group(2).casefold(), name.strip().casefold()
        return lo <= key[:len(lo)] and key[:len(hi)] <= hi
    return heading.strip() == letter(name)


def check_glossary(text):
    """[(severity, code, line, message)] for a tag overview's Glossary and Shared examples (see the module's doc)."""
    from .narrativecheck import words
    out = []
    span = _span(text, 'Shared examples', 2)
    lines = text.split('\n')
    for h in [h for h in numbering.headings(text) if h.level == 3 and span and span[0] < h.line < span[1]]:
        end = next((x.line for x in numbering.headings(text) if x.line > h.line and x.level <= 3), span[1])
        n = words(lines[h.line + 1:min(end, span[1])])
        if n > EXAMPLE_WORDS:
            out.append(('warning', 'SHARED_EXAMPLE_LONG', h.line + 1, f'"{h.title}" has {n} words, over {EXAMPLE_WORDS}: set up only the '
                                                                     'situation, and move the working-through to the narrative that owns it, '
                                                                     'or the example to a page of its own'))
    span = _span(text, GLOSSARY, 2)
    if not span:
        return out
    heads = [h for h in numbering.headings(text) if h.level == 3 and span[0] < h.line < span[1]]
    kinds = {k.casefold() for k in KINDS}
    last, count = None, {}
    for i, row in rows(text, GLOSSARY):
        main = names(row[0])[0]
        head = next((h for h in reversed(heads) if h.line < i), None)
        count[head.line if head else None] = count.get(head.line if head else None, 0) + 1
        if len(row) > 1 and row[1].strip().casefold() not in kinds:
            out.append(('warning', 'GLOSSARY_KIND_UNKNOWN', i + 1, f'"{row[1]}" isn\'t a kind the tag overview\'s guide lists: '
                                                                  f'{", ".join(KINDS)}'))
        if not head or not fits(main, head.title):  # a misplaced row is reported once, and the order goes on from the row before it
            out.append(('warning', 'GLOSSARY_ORDER', i + 1, f'"{main}" goes under ### {letter(main)}, or the range holding it, not '
                                                            + (f'### {head.title}' if head else 'straight under the Glossary')))
            continue
        if last is not None and main.casefold() < last.casefold():
            out.append(('warning', 'GLOSSARY_ORDER', i + 1, f'"{main}" comes before "{last}": keep the Glossary alphabetical'))
        last = main
    for h in heads:
        if count.get(h.line, 0) > SECTION_ROWS:
            out.append(('warning', 'GLOSSARY_SECTION_LONG', h.line + 1, f'### {h.title} has {count[h.line]} rows, over {SECTION_ROWS}: '
                                                                       'split it into ranges by the next letters, such as ### Pa–Pl and ### Pm–Pz'))
    return sorted(out, key=lambda f: f[2])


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


def areas(tree):
    """{overview slug: [the overviews nearest under it]}: a domain overview's areas, each an overview whose tag's nearest
    ancestor with an overview is its tag (docs/tag_overview_domains_design.md)."""
    found = overviews(tree.narratives)
    by_tag = {}
    for slug, tag in sorted(found.items()):
        by_tag.setdefault(tag, slug)
    out = {slug: [] for slug in found}
    for slug, tag in sorted(found.items()):
        if tag not in tree.tags or by_tag.get(tag) != slug:
            continue
        above = next((by_tag[t] for t in tree.ancestors(tag) if t in by_tag), None)
        if above:
            out[above].append(slug)
    return out


def overview_of(tree, slug):
    """The tag overview covering the narrative, or None."""
    return next((o for o, slugs in members(tree).items() if slug in slugs), None)


def _tree(root):
    return tagtree.Tree(manifest.load(root, 'tags'), {}, manifest.load(root, 'narratives'))


def entries(root):
    """[(overview, line, main name, {names}, canonical definition, {aliases})] of every Glossary row in the wiki, by overview."""
    out = []
    for overview in sorted(overviews(manifest.load(root, 'narratives'))):
        path = os.path.join(root, layout.NARRATIVES, f'{overview}.md')
        if not os.path.isfile(path):
            continue
        for i, row in rows(read_text(path), GLOSSARY):
            main, every = names(row[0])
            out.append((overview, i + 1, main, every, canonical(row[2] if len(row) > 2 else row[-1], overview), aliases(row[0])))
    return out


def _index(root):
    """{name: [entries naming it]}."""
    out = {}
    for e in entries(root):
        for n in e[3]:
            out.setdefault(n, []).append(e)
    return out


def _aliases(index):
    """{alias: [primary names]} of every Glossary row's "also:" names, those that are only the primary name's abbreviation
    and those another row takes as its primary name aside; a bare word several precise names share lists them all."""
    primaries = {e[2].casefold() for found in index.values() for e in found}
    out = {}
    for found in index.values():
        for e in found:
            for a in e[5]:
                if a not in primaries and not _initials(a, e[2]) and e[2] not in out.get(a, []):
                    out.setdefault(a, []).append(e[2])
    return out


def restates(context, definition, primary):
    """Whether a covered narrative's Terminology context (canonical, as canonical()) restates the Glossary's definition:
    opening with the whole definition, being its first three words or more, or sharing its first PREFIX_WORDS words;
    the context empty or only the term's name (an abbreviation row) aside. Compared word by word, punctuation aside."""
    if not context or not definition or context == canonical(primary):
        return False
    a, b = re.findall(r"[\w'’-]+", context), re.findall(r"[\w'’-]+", definition)
    return a[:len(b)] == b or (len(a) >= 3 and b[:len(a)] == a) or (min(len(a), len(b)) >= PREFIX_WORDS and a[:PREFIX_WORDS] == b[:PREFIX_WORDS])


def _links_glossary(text, slug, found):
    """Whether a line of the Terminology section before its table links a tag overview (found, its slugs): the Glossary
    its terms come from, or this overview's own by its anchor."""
    span = _span(text, 'Terminology', 2)
    lines = text.split('\n')[span[0] + 1:span[1]]
    before = '\n'.join(lines[:next(i for i, line in enumerate(lines) if line.strip().startswith('|'))])  # rows() found a table
    targets = [m.group(2) for m in _LINK.finditer(before)]
    return any((os.path.splitext(os.path.basename(t.split('#')[0]))[0] in found and '#' in t) or (slug in found and t.startswith('#'))
               for t in targets)


def _letter_links(root, rel, text, found):
    """GLOSSARY_LETTER_LINK findings: links to a letter or range section of a tag overview's (found, its slugs) Glossary."""
    out = []
    for i, m, target in xrefs.links(root, rel, text):
        span = _span(target, GLOSSARY, 2) if target is not None and os.path.splitext(os.path.basename(m.group('file')))[0] in found else None
        heads = numbering.anchors(target) if span else {}
        h = heads.get(m.group('anchor'))
        if h and h.level > 2 and span[0] < h.line < span[1]:
            glossary = next(a for a, x in heads.items() if x.line == span[0])
            out.append(('warning', 'GLOSSARY_LETTER_LINK', i + 1, f'link the Glossary section ({m.group("file")}#{glossary}), not '
                                                                  f'#{m.group("anchor")}: adding a letter renumbers the letters after it'))
    return out


def abbreviations(root, primary, template=None):
    """{abbreviation, lowercase} each Glossary gives a term in parentheses, for a narrative a tag overview covers (by
    its primary tags, as members()) or a tag overview (by its template); otherwise empty, and finish-narrative defines its
    abbreviations as before."""
    tree = _tree(root)
    home = readingorder.home(tree, primary)
    tags = set(overviews(tree.narratives).values())
    if template != TEMPLATE and not (home and any(t in tags for t in [home] + tree.ancestors(home))):
        return set()
    out = set()
    for overview in sorted(overviews(tree.narratives)):
        path = os.path.join(root, layout.NARRATIVES, f'{overview}.md')
        if os.path.isfile(path):
            for _, row in rows(read_text(path), GLOSSARY):
                head = _ALSO.split(_plain(row[0]))[0]
                out |= {' '.join(a.split()).casefold() for g in re.findall(r'\(([^)]*)\)', head) for a in re.split(r'[,;]', g) if a.strip()}
    return out


def check(root, rel, text):
    """[(severity, code, line, message)] for the narrative's Terminology and prose (see the module's doc): under a tag
    overview, TERM_NOT_IN_GLOSSARY, TERMINOLOGY_LINK_MISSING and SHARED_TERM_DRIFT for a row restating its Glossary
    definition; elsewhere SHARED_TERM_DRIFT for a row whose canonical part is neither empty, the term's full name, nor
    the definition a Glossary gives the term; TERM_NOT_PRIMARY for an "also:" alias; GLOSSARY_LETTER_LINK."""
    from . import plain
    slug = os.path.splitext(os.path.basename(rel))[0]
    tree = _tree(root)
    if slug not in tree.narratives:
        return []
    found_overviews = overviews(tree.narratives)
    own = slug if slug in found_overviews else overview_of(tree, slug)
    out = _letter_links(root, rel, text, found_overviews)
    index = _index(root)
    if not index and not own:
        return out
    alias = _aliases(index)
    terms = rows(text, 'Terminology')
    if own and terms and not _links_glossary(text, slug, found_overviews):
        out.append(('warning', 'TERMINOLOGY_LINK_MISSING', _span(text, 'Terminology', 2)[0] + 1,
                    'open Terminology with one line linking the Glossary its terms come from, such as "Definitions: '
                    f'[Glossary]({own}.md#<its Glossary section>)."'))
    for i, row in terms:
        main = names(row[0])[0]
        found = [e for n in sorted(names(row[0])[1]) for e in index.get(n, [])]
        if not found:
            if own and main and not _ABBREVIATION.match(main):
                out.append(('error', 'TERM_NOT_IN_GLOSSARY', i + 1, f'"{main}" is in no Glossary: add it to the Glossary of the tag '
                                                                   f'overview {own} in this run, then list it here with only this '
                                                                   'narrative\'s context'))
            continue
        overview, _, primary, _, definition, _ = next((e for e in found if e[0] == own), found[0])
        if main.casefold() in alias:
            out.append(('error', 'TERM_NOT_PRIMARY', i + 1, f'"{main}" is an alias: write the term as '
                                                           + ' or '.join(f'"{p}"' for p in alias[main.casefold()]) + ', the Glossary\'s name'))
        mine = canonical(row[1], overview)
        if own:
            if _CITE.search(row[1]) or restates(mine, definition, primary):
                out.append(('error', 'SHARED_TERM_DRIFT', i + 1, f'"{primary}" is defined in the Glossary of the tag overview {overview}: '
                                                                'keep only what it is in this narrative, without its definition or a '
                                                                'citation, or leave the cell empty'))
        elif mine and mine != definition and mine != canonical(primary):  # an abbreviation row only spells out the name
            out.append(('error', 'SHARED_TERM_DRIFT', i + 1, f'"{primary}" is defined in the Glossary of the tag overview {overview}: link '
                                                            'it there and give only this narrative\'s instance ("here, …"), or copy the '
                                                            'definition word for word'))
    if alias:
        longest = sorted({e[2] for found in index.values() for e in found}, key=len, reverse=True)
        said = re.compile(r'(?<![\w-])(' + '|'.join(re.escape(a) for a in sorted(alias, key=len, reverse=True)) + r')(?![\w-])', re.I)
        seen = set()
        for i, line, terminology in plain._prose(text.split('\n')):
            if terminology:
                continue
            prose = compat._mask_links(compat.mask_spans(line))
            for name in longest:  # "policy model" isn't the alias "policy"
                prose = re.sub(r'(?<![\w-])' + re.escape(name) + r'(?![\w-])', lambda m: ' ' * len(m.group(0)), prose, flags=re.I)
            for m in said.finditer(prose):
                a = m.group(1).casefold()
                if a not in seen:
                    seen.add(a)
                    out.append(('warning', 'TERM_NOT_PRIMARY', i + 1, f'"{m.group(1)}" is an alias of '
                                                                + ' or '.join(f'"{p}"' for p in alias[a]) + ': use the Glossary\'s name'))
    return out


def clashes(root):
    """[(severity, code, file, message)]: TERM_NAME_CLASH for a name two Glossary rows define differently, and
    GLOSSARY_DUPLICATE for a term two Glossaries both hold alike."""
    out, seen = [], set()
    for name, found in sorted(_index(root).items()):
        for a, b in ((a, b) for k, a in enumerate(found) for b in found[k + 1:]):
            pair = (a[:2], b[:2])
            if pair in seen or (name in a[5] and name in b[5]):  # a bare word both precise names list as an alias
                continue
            seen.add(pair)
            where = f'{a[0]} line {a[1]} and {b[0]} line {b[1]}'
            if a[4] != b[4]:
                out.append(('error', 'TERM_NAME_CLASH', f'{layout.NARRATIVES}/{b[0]}.md',
                            f'"{name}" means different things in {where}: neither keeps the bare word; give each a precise name '
                            '(such as "policy model" and "routing policy"), one row each'))
            elif a[0] != b[0]:
                out.append(('warning', 'GLOSSARY_DUPLICATE', f'{layout.NARRATIVES}/{b[0]}.md',
                            f'"{a[2]}" is in two Glossaries ({where}): keep it in the one for the tag that introduces it, and link '
                            'it from the other'))
    return out


def unshared(root):
    """[(severity, code, file, message)]: TERM_NOT_SHARED for each term two or more narratives under a tag overview define
    that no Glossary holds."""
    tree = _tree(root)
    shared = set(_index(root))
    out = []
    for overview, slugs in sorted(members(tree).items()):
        seen = {}
        for slug in sorted(slugs):
            path = os.path.join(root, layout.NARRATIVES, f'{slug}.md')
            if not os.path.isfile(path):
                continue
            for _, row in rows(read_text(path), 'Terminology'):
                main, every = names(row[0])
                if not main or _ABBREVIATION.match(main) or every & shared:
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


def _region(tree, slugs, infos, pack, first=()):
    """The generated list's lines: first (a domain overview's areas, in their order), then the narratives in reading
    order, each with its owns line (or first key takeaway)."""
    homes = readingorder.homes(tree)
    place = {t: i for i, (_, t) in enumerate(tree.walk())}
    needs = prerequisites.graph(tree.narratives)
    found = [s for s in slugs if infos[s]]

    def key(s):
        return (place.get(homes.get(s), 0), readingorder.template_rank((tree.narratives[s] or {}).get('template')), infos[s].title.casefold(), s)

    lines = []
    listed = [s for s in first if infos[s]] + readingorder.topological(found, needs, key)
    for i, s in enumerate(listed, 1):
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
    from . import domains
    findings, changed, before = [], [], {}
    nested = areas(tree)
    for overview, slugs in sorted(members(tree).items()):
        rel = f'{layout.NARRATIVES}/{overview}.md'
        if not infos[overview]:
            continue
        text = read_text(os.path.join(root, rel))
        first = domains.area_order(root, tree, nested[overview])[0] if nested.get(overview) else []
        new = render(text, _region(tree, slugs, infos, language.for_narrative(text, default)[1], first))
        if new == text:
            continue
        if write:
            before[overview] = text
            write_text(os.path.join(root, rel), new)
            changed.append(rel)
        else:
            findings.append(('error', 'TAG_OVERVIEW_LIST_OUTDATED', rel, f'{overview}: the list of its areas and the narratives it '
                                                                         'covers is out of date (wiki-check --fix rewrites it)'))
    if before:
        manifest.repin(root, before)
    return findings, changed
