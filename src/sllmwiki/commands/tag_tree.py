"""tag-tree: answer questions about the tag tree (design doc §4.1).

  sllmwiki tag-tree tree [--brief]   every tag, indented under its parent, with its
                               description and its tag overview, if it has one
                               (--brief: names, counts and overviews only)
  sllmwiki tag-tree show <tag>       a tag: description, parent, ancestors, children,
                               adjacent tags, SMEs, sources, narratives, and the
                               tag overview covering it (its own or an ancestor's)
  sllmwiki tag-tree review [--new a,b]
                               the tree, then each tag a reader may not expect
                               where it is (exit 1 when there's one). The new
                               tags are those the branch added to tags.yaml,
                               against the default branch (issue #232), or
                               the ones --new names:
      TAG_NO_PRIMARY      a leaf no narrative has as a primary tag
      TAG_OTHER_ROOT      a tag most of whose narratives have their other primary tags
                          under one other root
      TAG_BUILDS_ON_ROOT  a tag most of whose subtree's narratives link to, build on
                          or need narratives under one other root: it may be a kind
                          of that root (reported on the highest such tag)
      TAG_RETAG           for each new tag: each narrative not filed
                          under one that links to, builds on or needs its narratives,
                          or names it: it may need the tag, at least as supporting

  sllmwiki tag-tree domains [--glossary] [--question <tags>]... [--new a,b]
                               at tag resolution, the areas the run's questions land
                               in that need a tag overview (exit 1 when there's
                               one; docs/tag_overview_domains_design.md). Each
                               --question gives one question's primary tags; without
                               any, every area in the wiki (lint). --glossary adds,
                               under each DOMAIN_GROWING, the Glossary its overview
                               starts from (as --glossary <tag> prints it). The new
                               tags are found as for review:
      DOMAIN_OPEN              a new tag, not a root, no overview covers, with 3 or
                               more of the questions under it or with children:
                               write its overview first
      DOMAIN_GROWING           3 or more terms (Terminology, in no Glossary) defined
                               again across 4 or more narratives meet at a tag no
                               overview covers: start its overview
      DOMAIN_WITHOUT_OVERVIEW  a tag, not a root, two or more of whose children
                               have an overview and it none: its domain overview,
                               with its areas in reading order
      DOMAIN_MISSING           10 or more terms meet only at a root: propose a
                               domain tag, with the groups of narratives that share
                               rare terms
  sllmwiki tag-tree domains --glossary <tag>
                               the Glossary an overview of the tag would start from:
                               each term its narratives define, by letter, the
                               definitions that differ listed under each table

Options: --json for machine-readable output; --root <wiki>.
Exit code: 0, or 1 for an unknown tag, a review or domains finding, 2 for a usage error.
"""

import argparse

from sllmwiki.lib import domains, prerequisites, tagoverview, tagtree
from sllmwiki.lib.layout import Cli
from sllmwiki.lib.util import comma_list, dumps

cli = Cli('sllmwiki tag-tree', 'usage: sllmwiki tag-tree tree [--brief] | show <tag> | review | domains')


def own_overviews(tree):
    """{tag: its tag overview's slug}."""
    out = {}
    for slug, tag in sorted(tagoverview.overviews(tree.narratives).items()):
        out.setdefault(tag, slug)
    return out


def describe(tree, tag):
    e = tree.tags[tag]
    own = own_overviews(tree)
    return {'overview': next((own[t] for t in [tag] + tree.ancestors(tag) if t in own), None),'tag': tag, 'description': e.get('description'), 'parent': e.get('parent'), 'ancestors': tree.ancestors(tag),
            'children': tree.children(tag), 'adjacent': tree.adjacent(tag), 'smes': e.get('smes') or [],
            'sources': tree.sources_of(tag), 'narratives': tree.narratives_of(tag)}


def main(argv):
    p = argparse.ArgumentParser(prog='sllmwiki tag-tree', description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--root')
    p.add_argument('--json', action='store_true')
    sub = p.add_subparsers(dest='command', required=True)
    t = sub.add_parser('tree')
    t.add_argument('--brief', action='store_true')
    s = sub.add_parser('show')
    s.add_argument('tag')
    r = sub.add_parser('review')
    r.add_argument('--new', type=comma_list)
    d = sub.add_parser('domains')
    d.add_argument('--question', type=comma_list, action='append')
    d.add_argument('--new', type=comma_list)
    d.add_argument('--glossary', nargs='?', const=True, metavar='TAG')
    args = p.parse_args(argv)
    tree = tagtree.load(cli.wiki(args.root))

    if args.command == 'show':
        if args.tag not in tree.tags:
            cli.fail(f'no tag {args.tag}')
        d = describe(tree, args.tag)
        if args.json:
            print(dumps(d))
            return 0
        print(f'{d["tag"]}: {d["description"]}')
        for label, key in (('ancestors', 'ancestors'), ('children', 'children'), ('adjacent', 'adjacent'), ('sources', 'sources')):
            print(f'  {label}: {", ".join(d[key]) or "none"}')
        for role in ('primary', 'supporting'):
            print(f'  narratives ({role}): {", ".join(d["narratives"][role]) or "none"}')
        if d['overview']:
            print(f'  tag overview: {d["overview"]}')
        for sme in d['smes']:
            print(f'  sme: {sme}')
        return 0

    if args.command == 'domains':
        return run_domains(cli.wiki(args.root), tree, args)

    if args.command == 'review':
        since = None
        if args.new is None:
            args.new, since = tagtree.added(cli.wiki(args.root), tree)
        unknown = [t for t in args.new if t not in tree.tags]
        if unknown:
            cli.usage(f'--new names no tag {", ".join(unknown)}')
        ties = tagtree.narrative_ties(cli.wiki(args.root), tree.narratives)
        findings = [{'code': c, 'tag': t, 'message': m} for c, t, m in tree.review(ties, args.new)]
        if args.json:
            print(dumps({'tree': [{'tag': t, 'depth': d, 'parent': tree.parent(t)} for d, t in tree.walk()], 'new': args.new,
                         'findings': findings}))
            return 1 if findings else 0
        for depth, tag in tree.walk():
            on = tree.narratives_of(tag)
            print(f'{"  " * depth}{tag} ({len(on["primary"])} primary, {len(on["supporting"])} supporting): {tree.tags[tag].get("description")}')
        print()
        if since:
            print(f'new tags, added since {since}: {", ".join(args.new) or "none"}')
        for f in findings:
            print(f'{f["code"]:<16} {f["message"]}')
        print(f'tag-tree review: {len(findings)} finding(s)')
        return 1 if findings else 0

    own = own_overviews(tree)
    rows = [{'tag': tag, 'depth': depth, 'description': tree.tags[tag].get('description'), 'sources': len(tree.sources_of(tag)),
             'narratives': sum(len(v) for v in tree.narratives_of(tag).values()), 'overview': own.get(tag)} for depth, tag in tree.walk()]
    if args.json:
        print(dumps(rows))
        return 0
    for r in rows:
        counts = f'({r["sources"]} sources, {r["narratives"]} narratives' + (f'; tag overview {r["overview"]})' if r['overview'] else ')')
        print(f'{"  " * r["depth"]}{r["tag"]} {counts}' + ('' if args.brief else f': {r["description"]}'))
    return 0


def run_domains(root, tree, args):
    if isinstance(args.glossary, str):
        if args.glossary not in tree.tags:
            cli.fail(f'no tag {args.glossary}')
        return print_glossary(root, tree, args.glossary, args.json)
    if args.new is None:
        args.new = tagtree.added(root, tree)[0]
    unknown = sorted({t for t in args.new + [q for qs in args.question or [] for q in qs] if t not in tree.tags})
    if unknown:
        cli.usage(f'no tag {", ".join(unknown)}')
    found = domains.findings(root, tree, args.question, args.new)
    seed = {f.tag for f in found if args.glossary and f.code == 'DOMAIN_GROWING'}
    if args.json:
        print(dumps([dict(f._asdict(), **({'glossary': glossary_json(root, tree, f.tag)} if f.tag in seed else {})) for f in found]))
        return 1 if found else 0
    for f in found:
        print(f'{f.code:<24} {f.message}')
        if f.code == 'DOMAIN_GROWING':
            for t in f.data['terms']:
                print(f'    {t["term"]}: {", ".join(t["narratives"])}')
            if f.tag in seed:
                print('\n' + '\n'.join(glossary_lines(root, tree, f.tag)) + '\n')
        elif f.code == 'DOMAIN_WITHOUT_OVERVIEW':
            for u in f.data['uses']:
                print(f'    {u["area"]} uses {u["other"]}\'s terms in {u["uses_other"]:.0%} of its narratives, '
                      f'the reverse {u["used_by_other"]:.0%}')
        elif f.code == 'DOMAIN_MISSING':
            for g in f.data['groups']:
                print(f'    {len(g["narratives"])} narratives under {", ".join(g["tags"])}: {", ".join(g["terms"])}')
    print(f'tag-tree domains: {len(found)} finding(s)')
    return 1 if found else 0


def print_glossary(root, tree, tag, as_json):
    print(dumps(glossary_json(root, tree, tag)) if as_json else '\n'.join(glossary_lines(root, tree, tag)))
    return 0


def glossary_json(root, tree, tag):
    return [{'letter': x, 'terms': [{'term': name, 'differ': differ, 'definitions': [{'narrative': s, 'definition': d} for s, d in defs]}
                                    for name, defs, differ in terms]} for x, terms in domains.glossary(root, tree, tag)]


def glossary_lines(root, tree, tag):
    """The Glossary an overview of tag starts from, as markdown tables under a line saying what to fill in."""
    letters = domains.glossary(root, tree, tag)
    infos = prerequisites.Infos(root)
    title = {s: (infos[s].title if infos[s] else s) for _, terms in letters for _, defs, _ in terms for s, _ in defs}
    out = [f'Glossary for a tag overview of {tag}: {sum(len(t) for _, t in letters)} term(s); fill in each Kind, and write one '
           'definition where they differ']
    for x, terms in letters:
        out.append(f'\n### {x}\n\n| Term | Kind | Definition | Link |\n|---|---|---|---|')
        for name, defs, _ in terms:
            s, d = defs[0]
            out.append(f'| **{name}** |  | {d} | [{title[s]}]({s}.md) |')
        differ = [(name, defs) for name, defs, diff in terms if diff]
        if differ:
            out.append('\nDefined differently:')
            for name, defs in differ:
                out.append(f'- {name}:')
                out.extend(f'  - {s}: {d}' for s, d in defs)
    return out
