"""lint-context: everything lint reads about its narratives, in one call (design doc §7.3, issue #230).

  sllmwiki lint-context <narrative> ... [--claims-only] [--root <wiki>]

For each narrative (a slug or a path), under its own heading:
  - the sections it cites, once each, with the claims citing them (sllmwiki
    cited-sections; --claims-only leaves the sections' text out);
  - the Abstract and Terminology of each other narrative sharing a primary tag,
    for consistency;
  - narrative-format's findings, then its --stats numbers for grading the aim;
  - its prerequisite candidates and unused prerequisites (sllmwiki
    prerequisites propose).
Then, once for them all: wiki-check's findings, sllmwiki tag-tree review --new
with the narratives' tags, and sllmwiki tag-tree domains with each narrative's
primary tags as a question.

Each part is the named command's own output, so its --help explains it. Lint
then reads one output rather than running each command in turn, since every
call sends the whole conversation again.

Exit code: 0, 1 when a narrative isn't found, 2 on a usage error.
"""

import argparse
import os

from sllmwiki.commands import cited_sections, narrative_format, prerequisites, tag_tree, wiki_check
from sllmwiki.lib import layout, manifest, search
from sllmwiki.lib.layout import Cli
from sllmwiki.lib.util import run_main

cli = Cli('sllmwiki lint-context', 'usage: sllmwiki lint-context <narrative> ... [--claims-only]')


def run(command, argv):
    """What command.main(argv) printed, stdout then stderr; a command that exits (cli.fail) is caught, not passed on."""
    return run_main(command, argv)[1]


def first_sections(text, n=2):
    """The text of the first n ## sections (a narrative's Abstract and Terminology, in any language)."""
    heads = [h for h in search.outline(text) if h['level'] == 2][:n]
    return [search.section(text, h['anchor']).rstrip('\n') for h in heads]


def siblings(root, slug):
    """The other narratives sharing a primary tag with slug, in the manifest's order."""
    recorded = manifest.load(root, 'narratives')
    mine = set((recorded.get(slug) or {}).get('tags', {}).get('primary') or [])
    return [s for s, e in recorded.items() if s != slug and mine & set((e.get('tags') or {}).get('primary') or [])
            and os.path.isfile(os.path.join(root, layout.NARRATIVES, f'{s}.md'))]


def part(title, body):
    print(f'## {title}\n\n{body or "(nothing)"}\n')


def main(argv):
    p = argparse.ArgumentParser(prog='sllmwiki lint-context', description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('narratives', nargs='+')
    p.add_argument('--claims-only', action='store_true')
    p.add_argument('--root')
    args = p.parse_args(argv)
    root = cli.wiki(args.root)
    found = []
    for name in args.narratives:
        rel, _ = search.resolve(root, name)
        if rel is None or not rel.startswith(layout.NARRATIVES + '/'):
            cli.fail(f'no narrative {name}')
        found.append((rel, os.path.splitext(os.path.basename(rel))[0]))
    recorded = manifest.load(root, 'narratives')
    tags, questions = [], []
    for rel, slug in found:
        path = os.path.join(root, rel)
        primary = (recorded.get(slug) or {}).get('tags', {}).get('primary') or []
        tags += [t for t in primary if t not in tags]
        questions += ['--question', ','.join(primary)] if primary else []
        print(f'# lint-context: {slug}\n')
        part('Cited sections (sllmwiki cited-sections)', run(cited_sections, [slug, '--root', root] + (['--claims-only'] * args.claims_only)))
        shared = []
        for other in siblings(root, slug):
            text = search.read_file(root, f'{layout.NARRATIVES}/{other}.md')
            shared.append(f'### {other}\n\n' + '\n\n'.join(first_sections(text)))
        part('Abstract and Terminology of the narratives sharing a primary tag', '\n\n'.join(shared))
        part('Format (sllmwiki narrative-format)', run(narrative_format, [path, '--root', root]))
        part('Numbers for the aim (sllmwiki narrative-format --stats)', run(narrative_format, [path, '--stats', '--root', root]))
        part('Prerequisites (sllmwiki prerequisites propose)', run(prerequisites, ['propose', slug, '--root', root]))
    print('# lint-context: the wiki\n')
    part('Consistency (sllmwiki wiki-check)', run(wiki_check, ['--root', root]))
    part(f'Tags (sllmwiki tag-tree review --new {",".join(tags)})',
         run(tag_tree, ['--root', root, 'review'] + (['--new', ','.join(tags)] if tags else [])))
    part('Areas (sllmwiki tag-tree domains)', run(tag_tree, ['--root', root, 'domains', '--new', ''] + questions))
    return 0
