"""Areas and domains: where a tag overview should start (docs/tag_overview_domains_design.md, issue #282).

A narrative's vocabulary is the main names of its Terminology rows, abbreviations and terms a Glossary already holds
aside (the rows tagoverview.unshared reads). A term two or more narratives define "meets" at the lowest tag their home
tags share (lib/readingorder.py), or at None when they are under different roots. An overview covers its tag and the
tags under it (tagoverview.members); a root never gets one.

  findings(root, tree, questions, new)
      [Finding] for the areas a run's questions land in (every area without questions):
        DOMAIN_OPEN              a new tag, not a root and covered by no overview, that MIN_QUESTIONS or more of the
                                 questions have as primary (it or a tag under it), or that has children: write its
                                 overview first (only with questions)
        DOMAIN_GROWING           a tag, not a root and covered by no overview, where MIN_TERMS or more terms meet,
                                 defined across MIN_NARRATIVES or more narratives: start its overview
        DOMAIN_WITHOUT_OVERVIEW  a tag, not a root and with no overview of its own, two or more of whose children have
                                 one: its domain overview, with its areas in reading order
        DOMAIN_MISSING           a root where MIN_ROOT_TERMS or more terms meet: a domain tag may be missing; with the
                                 groups of narratives under it that share rare terms (pair weight GROUP_WEIGHT or more)
      A question lands in a tag that is its primary tag or an ancestor of one.
  unconsolidated(root)
      wiki-check's AREA_WITHOUT_OVERVIEW (warning): each DOMAIN_GROWING area in the wiki, on tags.yaml
  area_order(root, tree, overviews)
      the area overviews in reading order: one whose narratives use another's Glossary terms more (by share of its
      narratives) comes after it; ties in tag order
  glossary(root, tree, tag)
      the Glossary an overview of tag would start from: each term its narratives' Terminology defines, by letter, with
      every narrative's definition, and whether they differ
"""

import math
import os
from collections import namedtuple

from . import layout, readingorder, tagoverview
from .util import read_text

MIN_QUESTIONS = 3  # a new tag with this many of the run's questions opens an area
MIN_TERMS = 3  # an area grows when this many shared terms meet at its tag …
MIN_NARRATIVES = 4  # … across this many narratives
MIN_ROOT_TERMS = 10  # this many terms meeting only at a root: a domain tag may be missing
GROUP_WEIGHT = 12.0  # two narratives join a group when the rare terms they share weigh this much (log((N + 1) / n) each)

Finding = namedtuple('Finding', 'code tag message data')


def _terminology(root, slug):
    path = os.path.join(root, layout.NARRATIVES, f'{slug}.md')
    return tagoverview.rows(read_text(path), 'Terminology') if os.path.isfile(path) else []


def _narratives(tree):
    """The narratives that aren't overviews, with a home tag, sorted."""
    found = tagoverview.overviews(tree.narratives)
    return sorted(s for s in readingorder.homes(tree) if s not in found)


def vocabulary(root, tree):
    """{slug: {term key: main name}}: each narrative's Terminology terms no Glossary holds, abbreviations aside."""
    shared = set(tagoverview._index(root))
    out = {}
    for slug in _narratives(tree):
        terms = {}
        for _, row in _terminology(root, slug):
            main, every = tagoverview.names(row[0])
            if main and not tagoverview._ABBREVIATION.match(main) and not every & shared:
                terms.setdefault(main.casefold(), main)
        out[slug] = terms
    return out


def lowest_common(tree, tags):
    """The lowest tag every one of tags is or is under, or None when they're under different roots."""
    paths = [list(reversed(tree.ancestors(t))) + [t] for t in tags]
    common = None
    for step in zip(*paths):
        if len(set(step)) > 1:
            break
        common = step[0]
    return common


def meetings(tree, vocab):
    """{tag or None: [(main name, [slugs])]}: each term two or more narratives define, at the tag where it meets."""
    homes = readingorder.homes(tree)
    users, names = {}, {}
    for slug, terms in vocab.items():
        for key, main in terms.items():
            users.setdefault(key, []).append(slug)
            names.setdefault(key, main)
    out = {}
    for key in sorted(users):
        slugs = sorted(users[key])
        if len(slugs) > 1:
            out.setdefault(lowest_common(tree, [homes[s] for s in slugs]), []).append((names[key], slugs))
    return out


def covered(tree):
    """The tags an overview covers: each overview's tag and the tags under it."""
    out = set()
    for tag in tagoverview.overviews(tree.narratives).values():
        if tag in tree.tags:
            out.update(tree.subtree(tag))
    return out


def _weights(vocab):
    count = {}
    for terms in vocab.values():
        for key in terms:
            count[key] = count.get(key, 0) + 1
    return {key: math.log((len(vocab) + 1) / n) for key, n in count.items()}


def groups(vocab, slugs):
    """[(slugs, top terms)]: the narratives among slugs joined, pair by pair, when the terms they share weigh
    GROUP_WEIGHT or more, largest group first. A group can chain two areas through one pair: it's a hint."""
    w = _weights(vocab)
    slugs = sorted(slugs)
    near = {s: set() for s in slugs}
    for i, a in enumerate(slugs):
        for b in slugs[i + 1:]:
            if math.fsum(w[k] for k in vocab[a].keys() & vocab[b].keys()) >= GROUP_WEIGHT:
                near[a].add(b)
                near[b].add(a)
    seen, out = set(), []
    for s in slugs:
        if s in seen or not near[s]:
            continue
        group, todo = set(), [s]
        while todo:
            x = todo.pop()
            if x not in group:
                group.add(x)
                todo.extend(near[x])
        seen |= group
        count = {}
        for x in group:
            for key in vocab[x]:
                count[key] = count.get(key, 0) + 1
        top = [next(vocab[x][k] for x in sorted(group) if k in vocab[x])
               for k in sorted((k for k, n in count.items() if n > 1), key=lambda k: (-count[k], k))[:6]]
        out.append((sorted(group), top))
    return sorted(out, key=lambda g: (-len(g[0]), g[0]))


def _glossary_terms(root, slug):
    path = os.path.join(root, layout.NARRATIVES, f'{slug}.md')
    if not os.path.isfile(path):
        return set()
    return {key for _, row in tagoverview.rows(read_text(path), tagoverview.GLOSSARY) for key in tagoverview.names(row[0])[1]}


def _uses(root, members, terms):
    """The share of members whose Terminology names one of terms."""
    if not members:
        return 0.0
    hit = sum(1 for s in members if any(tagoverview.names(row[0])[1] & terms for _, row in _terminology(root, s)))
    return hit / len(members)


def area_order(root, tree, overviews):
    """(overviews in reading order, {(a, b): (share of a's narratives using b's terms, share of b's using a's)})."""
    members = tagoverview.members(tree)
    tags = tagoverview.overviews(tree.narratives)
    terms = {o: _glossary_terms(root, o) for o in overviews}
    place = {t: i for i, (_, t) in enumerate(tree.walk())}
    use, before = {}, {o: set() for o in overviews}
    for i, a in enumerate(overviews):
        for b in overviews[i + 1:]:
            ab, ba = _uses(root, members.get(a, []), terms[b]), _uses(root, members.get(b, []), terms[a])
            use[(a, b)] = (ab, ba)
            if ab > ba:
                before[a].add(b)
            elif ba > ab:
                before[b].add(a)
    order = readingorder.topological(overviews, before, lambda o: (place.get(tags.get(o), 0), o))
    return order, use


def areas(tree):
    """{tag: [overviews of its children]} for each tag, not a root, two or more of whose children have an overview."""
    by_tag = {}
    for slug, tag in sorted(tagoverview.overviews(tree.narratives).items()):
        by_tag.setdefault(tag, slug)
    out = {}
    for tag in tree.tags:
        if not tree.parent(tag) or tree.parent(tag) not in tree.tags:
            continue
        under = [by_tag[c] for c in tree.children(tag) if c in by_tag]
        if len(under) > 1:
            out[tag] = under
    return out


def _lands(tree, tag, questions):
    return questions is None or any(tag == q or tag in tree.ancestors(q) for qs in questions for q in qs if q in tree.tags)


def findings(root, tree, questions=None, new=()):
    """[Finding] for the areas the questions (lists of primary tags) land in; every area when questions is None."""
    vocab = vocabulary(root, tree)
    met = meetings(tree, vocab)
    cover = covered(tree)
    own = set(tagoverview.overviews(tree.narratives).values())
    roots = set(tree.roots())
    out = []
    for tag in sorted(set(new or ()) & set(tree.tags)):
        if questions is None or tag in roots or tag in cover:
            continue
        under = set(tree.subtree(tag))
        asked = sum(1 for qs in questions if under & set(qs))
        children = tree.children(tag)
        if asked >= MIN_QUESTIONS or children:
            out.append(Finding('DOMAIN_OPEN', tag, f'{tag} is new, with {asked} of the questions under it'
                               + (f' and children ({", ".join(children)})' if children else '')
                               + ': write its tag overview first, and the narratives use it',
                               {'questions': asked, 'children': children}))
    for tag, terms in sorted(((t, x) for t, x in met.items() if t), key=lambda kv: kv[0]):
        if tag in roots or tag in cover or not _lands(tree, tag, questions):
            continue
        slugs = sorted({s for _, users in terms for s in users})
        if len(terms) >= MIN_TERMS and len(slugs) >= MIN_NARRATIVES:
            out.append(Finding('DOMAIN_GROWING', tag, f'{len(terms)} terms are defined again across {len(slugs)} narratives under '
                               f'{tag}, which no tag overview covers: start one, and bring them in line',
                               {'terms': [{'term': t, 'narratives': u} for t, u in terms], 'narratives': slugs}))
    for tag, under in sorted(areas(tree).items()):
        if tag in own or not _lands(tree, tag, questions):
            continue
        order, use = area_order(root, tree, under)
        out.append(Finding('DOMAIN_WITHOUT_OVERVIEW', tag, f'{tag} groups {len(under)} areas with their own tag overviews and has '
                           f'none: write its domain overview, its areas in this order: {", ".join(order)}',
                           {'areas': order, 'uses': [{'area': a, 'other': b, 'uses_other': ab, 'used_by_other': ba}
                                                     for (a, b), (ab, ba) in sorted(use.items())]}))
    homes = readingorder.homes(tree)
    for tag in sorted(t for t in met if t in roots):
        terms = met[tag]
        if len(terms) < MIN_ROOT_TERMS or not _lands(tree, tag, questions):
            continue
        under = set(tree.subtree(tag))
        found = groups(vocab, [s for s in vocab if homes.get(s) in under])
        out.append(Finding('DOMAIN_MISSING', tag, f'{len(terms)} terms meet only at the root {tag}: a domain tag may be missing. '
                           'Propose it, its areas and their overviews as a decision; move no tag',
                           {'terms': [{'term': t, 'narratives': u} for t, u in terms],
                            'groups': [{'narratives': g, 'tags': sorted({homes[s] for s in g}), 'terms': top} for g, top in found]}))
    return out


def scope(tree, tag):
    """The narratives an overview of tag would cover: those whose home is tag or under it, and no nearer overview's."""
    by_tag = {t for t in tagoverview.overviews(tree.narratives).values() if t != tag}
    homes = readingorder.homes(tree)
    found = set(tagoverview.overviews(tree.narratives))
    out = []
    for slug in sorted(homes):
        h = homes[slug]
        if slug in found or (h != tag and tag not in tree.ancestors(h)):
            continue
        chain = [h] + tree.ancestors(h)
        if not any(t in by_tag for t in chain[:chain.index(tag)]):
            out.append(slug)
    return out


def general(definition):
    """A Terminology definition without its instance, the part from "here," on: what a Glossary row keeps."""
    m = tagoverview._INSTANCE.search(definition)
    return (definition[:m.start()] + ('.' if m.group(0).lstrip()[:1] in '.;' else '')).strip() if m else definition.strip()


def glossary(root, tree, tag):
    """[(letter, [(main name, [(slug, definition)], differ)])]: every term the narratives an overview of tag would cover
    define, by letter and A to Z, each definition without its instance; differ when their canonical parts aren't all the
    same. Abbreviations and terms a Glossary already holds are left out: they're linked, not defined again."""
    shared = set(tagoverview._index(root))
    terms, names = {}, {}
    for slug in scope(tree, tag):
        for _, row in _terminology(root, slug):
            main, every = tagoverview.names(row[0])
            if not main or tagoverview._ABBREVIATION.match(main) or every & shared:
                continue
            key = main.casefold()
            names.setdefault(key, main)
            terms.setdefault(key, []).append((slug, general(row[-1])))
    letters = {}
    for key in sorted(terms):
        defs = terms[key]
        differ = len({tagoverview.canonical(d) for _, d in defs}) > 1
        letters.setdefault(tagoverview.letter(names[key]), []).append((names[key], defs, differ))
    order = sorted(letters, key=lambda x: (x == tagoverview.OTHER, x))
    return [(x, letters[x]) for x in order]


def unconsolidated(root):
    """[(severity, code, file, message)]: AREA_WITHOUT_OVERVIEW for each area in the wiki that's growing without one."""
    from . import tagtree
    return [('warning', 'AREA_WITHOUT_OVERVIEW', layout.TAGS, f.message + ' (sllmwiki tag-tree domains lists the terms)')
            for f in findings(root, tagtree.load(root)) if f.code == 'DOMAIN_GROWING']
