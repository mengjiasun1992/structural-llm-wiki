"""reading-plan: what a narrative reads, and in what order (design doc §7.1).

  sllmwiki reading-plan list --primary a,b [--supporting c]
      The candidates for a question's tags: the narratives filed under them
      (background) and their sources, each with its kind, size, date and
      abstract, for you to grade.
  sllmwiki reading-plan order --primary a,b [--supporting c] --grades GRADES.json
      GRADES.json gives each source its relevance and authority, and each
      existing narrative its relevance (high when this narrative builds on it):
        {"<source>": {"relevance": "high|medium|low", "authority": "A|B|C"},
         "<narrative>": {"relevance": "high|medium|low"}, ...}
      (A: the code, specs and standards, original papers or creators, official
      docs; B: textbooks and references; C: practitioner write-ups and
      encyclopedias.)
      Prints the plan: existing narratives first, as background (ungraded) or
      medium relevance; then the medium-relevance sources; the high-relevance
      ones; and last the narratives this one builds on (high), so their wording
      is the freshest when it is reused. Within the sources, least to most
      authoritative, then oldest to newest by publication date (undated
      first). Low-relevance sources and narratives are read by abstract only;
      links aren't read. Paste the plan into the PR.
      The plan is also kept in GRADES.json.plan.json, so finish-narrative
      records the narratives read then, not ones written since.
      Then the existing narratives closest to the high-relevance sources,
      other runs' unmerged ones included (sllmwiki overlap --branches
      --sources), so an overlap is seen before writing.
      Last, the tag overviews the question's area still needs, written before
      its narratives (sllmwiki tag-tree domains --question <primary>).

Only the given tags' own narratives and sources are candidates: their parents'
and siblings' are noted, never read. Options: --json, --root <wiki>.
Exit code: 0, 1 when grades are missing or invalid, 2 on a usage error.
"""

import argparse
import json

from sllmwiki.commands import overlap
from sllmwiki.lib import domains, readingplan, tagtree
from sllmwiki.lib.layout import Cli
from sllmwiki.lib.util import comma_list, dumps

cli = Cli('sllmwiki reading-plan', 'usage: sllmwiki reading-plan list|order --primary a,b [--supporting c] [--grades FILE]')
def main(argv):
    p = argparse.ArgumentParser(prog='sllmwiki reading-plan', description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('command', choices=['list', 'order'])
    p.add_argument('--primary', required=True, type=comma_list)
    p.add_argument('--supporting', default=[], type=comma_list)
    p.add_argument('--grades')
    p.add_argument('--json', action='store_true')
    p.add_argument('--root')
    args = p.parse_args(argv)
    root = cli.wiki(args.root)
    try:
        found = readingplan.candidates(root, args.primary, args.supporting)
    except ValueError as e:
        cli.fail(str(e))

    if args.command == 'list':
        if args.json:
            print(dumps(found))
            return 0
        for n in found['narratives']:
            print(f'narrative {n["slug"]}: {n["question"]} ({n["path"]})')
        for s in found['sources']:
            size = f'{s["bytes"]:,} bytes' if s['bytes'] is not None else 'no saved copy'
            print(f'source {s["slug"]} [{s["kind"]}, {size}, {s["date"] or "undated"}]{" (draft abstract)" if s["abstract_draft"] else ""}: {s["abstract"]}')
        print(f'noted, not read: {", ".join(found["noted_not_read"]) or "none"}')
        return 0

    if not args.grades:
        cli.usage('order needs --grades GRADES.json')
    try:
        grades = readingplan.load_grades(args.grades)
    except ValueError as e:
        cli.fail(str(e))
    rows, problems = readingplan.order(found, grades)
    if problems:
        cli.fail('grade every saved source first: ' + '; '.join(problems))
    with open(readingplan.plan_path(args.grades), 'w', encoding='utf-8') as f:
        json.dump(rows, f, indent=2)
    high = sorted(s['slug'] for s in found['sources'] if (grades.get(s['slug']) or {}).get('relevance') == 'high')
    near = overlap.closest(root, high) if high else []
    tree = tagtree.load(root)
    areas = domains.findings(root, tree, [args.primary], tagtree.added(root, tree)[0])
    if args.json:
        print(dumps({'plan': rows, 'noted_not_read': found['noted_not_read'], 'closest': near, 'overviews': [f._asdict() for f in areas]}))
        return 0
    print('| Step | Read | Source | Why |\n|---|---|---|---|')
    for r in rows:
        print(f'| {r["step"]} | {r["read"]} | {r["slug"]} | {r["why"]} |')
    print(f'\nNoted, not read: {", ".join(found["noted_not_read"]) or "none"}.')
    print('\nClosest existing narratives, by the high-relevance sources they cite (other runs\' unmerged ones as <slug>@<branch>): '
          + ('none cites one.' if not near else 'does one cover this question from another angle? (steps/narrative.md §1)'))
    for r in near:
        print(f'- {r["narrative"]} ({r["score"]:.2f}; shares {", ".join(r["shared"])})' + (f': {r["owns"]}' if r['owns'] else ''))
    if areas:  # last, where a run that skipped steps/tags.md §4 still sees it
        print(f'\nTag overviews this question\'s area needs, written before its narratives (steps/tags.md §4); '
              f'sllmwiki tag-tree domains --glossary --question {",".join(args.primary)} prints each Glossary to start from:')
        for f in areas:
            print(f'- {f.code} {f.message}')
    return 0
