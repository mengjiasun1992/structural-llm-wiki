"""overlap: the existing narratives closest to a planned one, to a narrative, or to each other in a tag, by the
source sections they cite (issue #256), so an overlap is seen before it is written.

  sllmwiki overlap --sources SLUG [SLUG ...] [--tag TAG] [--branches] [--limit N] [--json] [--root <wiki>]
  sllmwiki overlap --slug NARRATIVE [--branches] [--limit N] [--json] [--root <wiki>]
  sllmwiki overlap --tag TAG [--branches] [--limit N] [--json] [--root <wiki>]

--sources, before writing a narrative: the narratives that cite the most of these
sources (spaces or commas between them) (a reading plan's high-relevance ones, or the ones it will rely on most);
--tag keeps those filed under the tag or a tag under it. --slug, before updating
one: the narratives that share the most of its cited sections. --tag alone, for
a tag's lint: the pairs of narratives filed under it that share the most cited
sections. A source or section many narratives cite counts for little, one few
cite for a lot, so a definition everyone cites doesn't make two narratives close.

The narratives compared are the working tree's. --branches adds the ones other
runs have written and not merged yet, so two builds running at once see each
other: it fetches origin (when there is one), then reads each sllmwiki/* branch
but this one, local or origin's, and takes every narrative it adds or changes
from where it left the base branch, unless the text is already the base's or
this tree's. Such an entry is named <slug>@<branch>; one changed on a branch
replaces the base's version. Tag filters read each branch narrative's own
manifest entry.

Each entry has its score, its owns line, and what it shares, rarest first. It's a
ranked list for the agent and the owner to read, not a verdict: two narratives
that share sources may still answer different questions. Tag overviews, which
cite across their tag on purpose, aren't listed. --limit is how many (default 8).

Exit code: 0, 1 when a narrative, tag or source isn't found, 2 on a usage error.
"""

import argparse
import itertools
import math
import os
import re

from sllmwiki.lib import citations, gitrepo, layout, tagoverview, tagtree, wikiyaml
from sllmwiki.lib.layout import Cli
from sllmwiki.lib.util import dumps, read_text

cli = Cli('sllmwiki overlap', 'usage: sllmwiki overlap (--sources SLUG [SLUG ...] [--tag TAG] | --slug NARRATIVE | --tag TAG) '
                              '[--branches] [--limit N] [--json]')
PREFIX = 'sllmwiki/'
_FILE = re.compile(re.escape(layout.NARRATIVES) + r'/(?P<slug>[a-z0-9]+(?:-[a-z0-9]+)*)\.md\Z')


def sections(text):
    """The set of 'source#anchor' a narrative's text cites."""
    out = set()
    for c in citations.cites(text):
        m = citations.SOURCE_TARGET.match(c.target)
        if m:
            out.add(m.group('slug') + '#' + (m.group('anchor') or ''))
    return out


def cited(root, tree):
    """{narrative: set of 'source#anchor' it cites}, tag overviews left out."""
    out = {}
    for slug, entry in tree.narratives.items():
        path = os.path.join(root, layout.NARRATIVES, slug + '.md')
        if (entry or {}).get('template') != tagoverview.TEMPLATE and os.path.isfile(path):
            out[slug] = sections(read_text(path))
    return out


def run_branches(root, fetch=True):
    """{branch: ref} for every sllmwiki/* branch but the checked-out one, local preferred to origin's."""
    if fetch and gitrepo.has_remote(root):
        gitrepo.git(root, 'fetch', '--quiet', '--prune', 'origin')
    here = gitrepo.git(root, 'branch', '--show-current')
    out = {}
    for line in gitrepo.git(root, 'for-each-ref', '--format=%(refname)', 'refs/remotes/origin/' + PREFIX, 'refs/heads/' + PREFIX).split('\n'):
        name = line.split('/', 3)[3] if line.startswith('refs/remotes/') else line[len('refs/heads/'):]
        if line and name != here and (name not in out or line.startswith('refs/heads/')):
            out[name] = line
    return out


def unmerged(root, tree, base):
    """[(slug, branch, sections, entry)] for each narrative a run branch adds or changes since it left base, unless its
    text is already base's or the working tree's; tag overviews left out."""
    out = []
    for name, ref in sorted(run_branches(root).items()):
        fork = gitrepo.git(root, 'merge-base', base, ref)
        if not fork:
            continue
        entries = None
        for path in gitrepo.git(root, 'diff', '--name-only', '--diff-filter=AM', fork, ref, '--', layout.NARRATIVES).split('\n'):
            m = _FILE.match(path)
            text = gitrepo.show(root, ref, path) if m else None
            local = os.path.join(root, path)
            if text is None or text == gitrepo.show(root, base, path) or (os.path.isfile(local) and read_text(local) == text):
                continue
            if entries is None:
                recorded = gitrepo.show(root, ref, layout.NARRATIVES_MANIFEST)
                entries = wikiyaml.parse(recorded) if recorded is not None else {}
            entry = entries.get(m.group('slug')) or tree.narratives.get(m.group('slug')) or {}
            if entry.get('template') != tagoverview.TEMPLATE:
                out.append((m.group('slug'), name, sections(text), entry))
    return out


def weights(sets):
    """{item: weight}: log((N + 1) / how many of the N sets hold it), so an item in every set counts little."""
    count = {}
    for s in sets:
        for x in s:
            count[x] = count.get(x, 0) + 1
    return {x: math.log((len(sets) + 1) / n) for x, n in count.items()}


def similarity(a, b, w):
    """The weighted Jaccard of two sets: the weight they share over the weight of both. fsum, so a tie stays a tie
    whatever order the sets iterate in (Python 3.9's sum depends on it)."""
    union = math.fsum(w[x] for x in a | b)
    return math.fsum(w[x] for x in a & b) / union if union else 0.0


def rarest(items, w):
    return sorted(items, key=lambda x: (-w[x], x))


def by_sources(secs, plan, keep=None):
    """[(score, narrative, shared sources)]: each narrative by the plan's sources it cites, weighted by rarity."""
    srcs = {n: {s.split('#')[0] for s in v} for n, v in secs.items()}
    w = weights(list(srcs.values()))
    out = []
    for n, mine in srcs.items():
        shared = plan & mine
        if shared and (keep is None or n in keep):
            out.append((math.fsum(w[x] for x in shared), n, rarest(shared, w)))
    return sorted(out, key=lambda r: (-r[0], r[1]))


def by_slug(secs, slug):
    """[(score, narrative, shared sections)]: every other narrative by the cited sections it shares with slug."""
    w = weights(list(secs.values()))
    out = [(similarity(secs[slug], v, w), n, rarest(secs[slug] & v, w)) for n, v in secs.items() if n != slug and secs[slug] & v]
    return sorted(out, key=lambda r: (-r[0], r[1]))


def pairs(secs, under):
    """[(score, a, b, shared sections)]: pairs of the narratives in under by the cited sections they share; rarity is
    weighed across the whole wiki."""
    w = weights(list(secs.values()))
    out = [(similarity(secs[a], secs[b], w), a, b, rarest(secs[a] & secs[b], w))
           for a, b in itertools.combinations(sorted(n for n in under if n in secs), 2) if secs[a] & secs[b]]
    return sorted(out, key=lambda r: (-r[0], r[1], r[2]))


def compared(root, tree, branches):
    """cited() for the working tree, plus, with branches, other runs' unmerged narratives (unmerged()), which are
    also added to tree.narratives for their tags and owns lines."""
    secs = cited(root, tree)
    if branches:
        for slug, branch, theirs, entry in unmerged(root, tree, gitrepo.base_ref(root)):
            secs.pop(slug, None)  # a branch's change replaces the base's version
            secs[f'{slug}@{branch}'] = theirs
            tree.narratives[f'{slug}@{branch}'] = entry
    return secs


def closest(root, sources, limit=8):
    """[{narrative, score, owns, shared}]: the narratives, other runs' unmerged ones included, closest to sources;
    what reading-plan order prints after the plan."""
    tree = tagtree.load(root)
    secs = compared(root, tree, branches=True)
    return [{'narrative': n, 'score': round(sc, 2), 'owns': (tree.narratives.get(n) or {}).get('owns') or '', 'shared': sh}
            for sc, n, sh in by_sources(secs, set(sources))[:limit]]


def main(argv):
    p = argparse.ArgumentParser(prog='sllmwiki overlap', description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--sources', nargs='+', metavar='SLUG')
    p.add_argument('--slug', metavar='NARRATIVE')
    p.add_argument('--tag')
    p.add_argument('--branches', action='store_true')
    p.add_argument('--limit', type=int, default=8)
    p.add_argument('--json', action='store_true')
    p.add_argument('--root')
    args = p.parse_args(argv)
    if args.sources and args.slug or not (args.sources or args.slug or args.tag):
        cli.usage('give --sources, --slug or --tag')
    if args.slug and args.tag:
        cli.usage('--tag goes with --sources, or alone')
    if args.limit < 1:
        cli.usage('--limit must be 1 or more')
    root = cli.wiki(args.root)
    tree = tagtree.load(root)
    if args.tag and args.tag not in tree.tags:
        cli.fail(f'no tag {args.tag}')
    secs = compared(root, tree, args.branches)

    def owns(n):
        return (tree.narratives.get(n) or {}).get('owns') or ''

    if args.sources:
        args.sources = [s for arg in args.sources for s in arg.split(',') if s]  # agents write a list either way
        unknown = [s for s in args.sources if s not in tree.sources]
        if unknown:
            cli.fail('no source ' + ', '.join(unknown))
        rows = by_sources(secs, set(args.sources), set(tree.filed_under(args.tag)) if args.tag else None)[:args.limit]
        found = [{'narrative': n, 'score': round(sc, 2), 'owns': owns(n), 'shared': sh} for sc, n, sh in rows]
        head = f'closest to the {len(args.sources)} planned sources'
    elif args.slug:
        if args.slug not in secs:
            cli.fail(f'no narrative {args.slug}' + (' (a tag overview is never compared)' if args.slug in tree.narratives else ''))
        rows = by_slug(secs, args.slug)[:args.limit]
        found = [{'narrative': n, 'score': round(sc, 2), 'owns': owns(n), 'shared': sh} for sc, n, sh in rows]
        head = f'closest to {args.slug}'
    else:
        rows = pairs(secs, tree.filed_under(args.tag))[:args.limit]
        found = [{'narratives': [a, b], 'score': round(sc, 2), 'owns': [owns(a), owns(b)], 'shared': sh} for sc, a, b, sh in rows]
        head = f'closest pairs under {args.tag}'
    if args.json:
        print(dumps({'found': found}))
        return 0
    if not found:
        print(f'{head}: none share a cited source')
        return 0
    print(f'{head} (a ranked list to read, not a verdict):')
    for i, r in enumerate(found, 1):
        names = r.get('narratives') or [r['narrative']]
        print(f'{i}. {r["score"]:.2f}  ' + '  <->  '.join(names))
        for k, line in enumerate(r['owns'] if isinstance(r['owns'], list) else [r['owns']], 1):
            if line:
                print(f'   owns{f" ({k})" if len(names) > 1 else ""}: {line}')
        shown = r['shared'][:6]
        print(f'   shares {len(r["shared"])}: ' + ', '.join(shown) + (', …' if len(r['shared']) > 6 else ''))
    return 0
