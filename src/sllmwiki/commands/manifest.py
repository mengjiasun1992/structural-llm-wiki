"""manifest: write tags.yaml and the manifests, one checked entry at a time,
so they're never edited by hand (design doc §4.2-§4.4).

  sllmwiki manifest add-tag <tag> --description TEXT [--parent TAG]
  sllmwiki manifest put-tag <tag> [--description TEXT] [--smes "@a: why" "@b: why" | --no-smes]
  sllmwiki manifest move-tag <tag> (--parent TAG | --no-parent)
      Moves a tag, with its children, under another parent or to the roots.
  sllmwiki manifest order-tags <tag> <tag> ...
      Orders siblings (the roots, or one parent's children) as listed, in the
      index, the tag pages and tag-tree; the ones not listed follow.
  sllmwiki manifest put-source <slug> [--kind link [--drop-copy]] [--url URL] [--published DATE] [--license ID]
                         [--license-url URL] [--tags a,b] [--abstract TEXT]
      Records a link, or changes the fields of an existing source; saved copies
      come from sllmwiki fetch-source. --kind link --drop-copy turns a saved copy into
      a link in place, deleting its file: for a copy the wiki may not keep.
  sllmwiki manifest set-abstract (<slug> --abstract TEXT | --file ABSTRACTS.json)
      The agent's abstract for a source, replacing a draft; --file sets many at once
      from {"<slug>": "<abstract>", ...}, all or none (issue #234).
  sllmwiki manifest put-narrative <slug> --template NAME --primary a,b [--supporting c] [--read s1,s2]
      Usually through sllmwiki finish-narrative, which also pins the sources read.
  sllmwiki manifest remove <tags|sources|narratives> <key>
  sllmwiki manifest remove narratives <key> --replaced-by <slug>
      Merges a narrative into the one that absorbed it: deletes its file, its entry
      and its figures, points every link to it in the other narratives at <slug>
      (keeping an anchor only when <slug> has that section), moves the prerequisites
      and built_on that named it to <slug>, and rewrites the reading-order parts.

Every command takes --root <wiki> (default: the repository around the working
directory), and rewrites the index and tag pages after it writes. Exit code: 0 done, 1 refused (the reason is printed), 2 usage error.
"""

import argparse
import json

from sllmwiki.lib import manifest, prerequisites, tagoverview, wikiindex
from sllmwiki.lib.layout import Cli
from sllmwiki.lib.util import comma_list, today

cli = Cli('sllmwiki manifest', 'usage: sllmwiki manifest <command> ...; see --help')


def parser():
    p = argparse.ArgumentParser(prog='sllmwiki manifest', description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--root')
    sub = p.add_subparsers(dest='command', required=True)
    a = sub.add_parser('add-tag')
    a.add_argument('tag')
    a.add_argument('--description', required=True)
    a.add_argument('--parent')
    t = sub.add_parser('put-tag')
    t.add_argument('tag')
    t.add_argument('--description')
    g = t.add_mutually_exclusive_group()
    g.add_argument('--smes', nargs='+')
    g.add_argument('--no-smes', action='store_true')
    m = sub.add_parser('move-tag')
    m.add_argument('tag')
    where = m.add_mutually_exclusive_group(required=True)
    where.add_argument('--parent')
    where.add_argument('--no-parent', action='store_true')
    o = sub.add_parser('order-tags')
    o.add_argument('tags', nargs='+')
    s = sub.add_parser('put-source')
    s.add_argument('slug')
    s.add_argument('--kind', choices=['link'])
    s.add_argument('--drop-copy', action='store_true')
    for opt in ('--url', '--published', '--license', '--license-url', '--abstract'):
        s.add_argument(opt)
    s.add_argument('--tags', type=comma_list)
    b = sub.add_parser('set-abstract')
    b.add_argument('slug', nargs='?')
    b.add_argument('--abstract')
    b.add_argument('--file')
    n = sub.add_parser('put-narrative')
    n.add_argument('slug')
    n.add_argument('--template', required=True)
    n.add_argument('--primary', type=comma_list, required=True)
    n.add_argument('--supporting', type=comma_list, default=[])
    n.add_argument('--read', type=comma_list, default=[])
    r = sub.add_parser('remove')
    r.add_argument('kind', choices=['tags', 'sources', 'narratives'])
    r.add_argument('key')
    r.add_argument('--replaced-by', metavar='SLUG')
    return p


def abstracts(args):
    """{slug: abstract} from <slug> --abstract or from --file; a usage error otherwise."""
    if args.file and (args.slug or args.abstract) or not args.file and not (args.slug and args.abstract):
        cli.usage('set-abstract takes <slug> --abstract TEXT, or --file ABSTRACTS.json')
    if not args.file:
        return {args.slug: args.abstract}
    try:
        with open(args.file, encoding='utf-8') as f:
            given = json.load(f)
    except (OSError, ValueError) as e:
        cli.usage(f'--file {args.file}: {e}')
    if not isinstance(given, dict) or not given or not all(isinstance(k, str) and isinstance(v, str) and v.strip() for k, v in given.items()):
        cli.usage('--file holds {"<slug>": "<abstract>", ...}, each abstract written')
    return given


def main(argv):
    args = parser().parse_args(argv)
    root = cli.wiki(args.root)
    cli.config(root)
    try:
        if args.command == 'add-tag':
            manifest.add_tag(root, args.tag, args.description, args.parent)
            print(f'added tag {args.tag}')
        elif args.command == 'put-tag':
            manifest.put_tag(root, args.tag, args.description, [] if args.no_smes else args.smes)
            print(f'updated tag {args.tag}')
        elif args.command == 'move-tag':
            manifest.move_tag(root, args.tag, None if args.no_parent else args.parent)
            print(f'moved tag {args.tag} ' + ('to the roots' if args.no_parent else f'under {args.parent}'))
        elif args.command == 'order-tags':
            manifest.order_tags(root, args.tags)
            print(f'ordered tags {", ".join(args.tags)}')
        elif args.command == 'put-source':
            new = args.slug not in manifest.load(root, 'sources')
            manifest.put_source(root, args.slug, drop_copy=args.drop_copy, kind=args.kind, url=args.url, published=args.published, license=args.license,
                                license_url=args.license_url, tags=args.tags, abstract=args.abstract,
                                ingested=today() if new else None)
            print(f'{"recorded" if new else "made a link of" if args.drop_copy else "updated"} source {args.slug}')
        elif args.command == 'set-abstract':
            given = abstracts(args)
            unknown = [s for s in given if s not in manifest.load(root, 'sources')]
            if unknown:
                cli.fail(f'no source {", ".join(unknown)}: nothing set')
            for slug, text in given.items():
                manifest.set_abstract(root, slug, text)
            print(f'set the abstract of {", ".join(given)}')
        elif args.command == 'put-narrative':
            manifest.put_narrative(root, args.slug, args.template, args.primary, args.supporting, args.read)
            print(f'recorded narrative {args.slug}')
        elif args.replaced_by:
            if args.kind != 'narratives':
                cli.usage('--replaced-by merges narratives: remove narratives <key> --replaced-by <slug>')
            changed = manifest.replace_narrative(root, args.key, args.replaced_by)
            prerequisites.sync(root, write=True)
            tagoverview.sync(root, write=True)
            print(f'removed narrative {args.key}, replaced by {args.replaced_by}; '
                  + (f'pointed {sum(n for _, n in changed)} link(s) at it in {", ".join(s for s, _ in changed)}' if changed else 'no links pointed at it'))
        else:
            manifest.remove(root, args.kind, args.key)
            print(f'removed {args.key} from {args.kind}')
    except manifest.ManifestError as e:
        cli.fail(str(e))
    wikiindex.sync(root, write=True)  # the index and tag pages show what changed
    return 0
