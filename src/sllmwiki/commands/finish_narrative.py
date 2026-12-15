"""finish-narrative: everything mechanical after a narrative is written or edited,
in one command (design doc §7.5).

  sllmwiki finish-narrative <slug> [--primary a,b] [--supporting c] [--read s1,s2]
                      [--grades GRADES.json] [--model NAME]
                      [--prerequisite SLUG ... | --no-prerequisites] [--owns LINE]
                      [--bump minor|major --note TEXT] [--json] [--root <wiki>]

In order: writes the Appendix's Before you read and Where to go next from the
prerequisites, and the Read first pointer under the title (lib/prerequisites.py);
numbers the headings and figure captions; numbers the citations by first use
and rebuilds the Citations list to match; repairs links to a renumbered
section, in another narrative or in this one; moves references and markers inside their
sentence, before its closing punctuation; writes the renderer escapes; converts old markers
and adds a Terminology row for each marker the narrative uses (when markers are on), and for each abbreviation
its English prose spells out ("continuous integration (CI)") that the table lacks, but none for one a tag
overview's Glossary gives the term it covers (lib/tagoverview.py); defines
readers' annotations in Terminology when a narrative has some (when reader_annotations is on); sets the
Metadata's dates and, for a new narrative, version 1.0 and its first history
entry, or with --bump, the next version and --note as its history entry (not again when
the newest entry already has that note, so a rerun after fixing errors bumps once);
records the narrative with its template, tags, the current pins of the sources
it read, the reading plan's grades (--grades, the file given to sllmwiki reading-plan
order, which must have run on it since it last changed)
and the model that wrote a new version (this session's, or --model), and its
prerequisites, pinned: the narratives whose concepts it uses without explaining
them, its direct ones only (--prerequisite, repeated; refused when one is no
narrative or makes a cycle; --no-prerequisites clears them), and its owns line
(--owns: what it covers, in one line, shown beside it on its tag pages and in its tag
overview's list; kept when not given); writes the
model, the reading plan and the words into the Metadata, and the minutes into the
reading-time line under the title when the narrative has one (*About 5 min read.*); regenerates the index and tag
pages, the Before you read and Where to go next of the narratives its prerequisites changed, and the list of
narratives in each tag overview's Overview (lib/tagoverview.py); then checks it with narrative-format,
renders its mermaid diagrams (as narrative-format --render-mermaid, each only once until it changes), and prints what's left.
When the narrative records no prerequisites and none are given (nor --no-prerequisites), it also lists the candidates (sllmwiki
prerequisites propose): record the direct ones by running it again with --prerequisite (issue #236).

A new narrative needs --primary (its core tags) and --read (the saved sources it
read in full); later runs reuse what was recorded unless given again. A new one,
not a tag overview, is refused while its primary tags land in an area that needs
its tag overview first (sllmwiki tag-tree domains: DOMAIN_OPEN, DOMAIN_GROWING,
DOMAIN_WITHOUT_OVERVIEW), so it uses that overview's Glossary from its first draft.

Exit code: 0 finished with no errors, 1 when errors remain or it was refused,
2 on a usage error.
"""

import argparse
import os

from sllmwiki.commands import prerequisites as propose_cmd
from sllmwiki.lib import (annotations, citations, compat, domains, figures, language, layout, manifest, markers, mermaid, metadata, numbering, plain,
                          prerequisites, readingplan, runstats, tagoverview, tagtree, templates, wikiindex, xrefs)
from sllmwiki.lib.narrativecheck import check as check_narrative
from sllmwiki.lib.layout import Cli
from sllmwiki.lib.util import comma_list, dumps, read_text, today, write_text

cli = Cli('sllmwiki finish-narrative', 'usage: sllmwiki finish-narrative <slug> [--primary a,b] [--supporting c] [--read s1,s2] [--grades FILE] [--model NAME] '
          '[--prerequisite SLUG ... | --no-prerequisites] [--owns LINE] [--bump minor|major --note TEXT]')


def _latest_note(meta):
    """The newest history entry's note, or None."""
    entries = sorted(meta['history'], key=lambda e: tuple(int(p) for p in e[0].split('.')), reverse=True)
    return entries[0][2].strip() if entries else None


FIRST = ('DOMAIN_OPEN', 'DOMAIN_GROWING', 'DOMAIN_WITHOUT_OVERVIEW')  # the overviews a run writes before its narratives


def overview_first(root, slug, primary, template):
    """Why a new narrative waits for its area's tag overview (steps/tags.md §4), or None."""
    if template == tagoverview.TEMPLATE:
        return None
    tree = tagtree.load(root)
    found = [f for f in domains.findings(root, tree, [primary], tagtree.added(root, tree)[0]) if f.code in FIRST]
    if not found:
        return None
    return (f'{slug} is new, and its area needs a tag overview first, so it uses that Glossary from its first draft: '
            + '; '.join(f'{f.code} {f.message}' for f in found)
            + f'. Write the overview with the {tagoverview.TEMPLATE} template, its Glossary from sllmwiki tag-tree domains --glossary '
            f'--question {",".join(primary)}, finish it, bring this narrative in line, then finish it again')


def main(argv):
    p = argparse.ArgumentParser(prog='sllmwiki finish-narrative', description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('slug')
    p.add_argument('--primary', type=comma_list)
    p.add_argument('--supporting', type=comma_list)
    p.add_argument('--read', type=comma_list)
    p.add_argument('--grades')
    p.add_argument('--model')
    p.add_argument('--prerequisite', action='append', metavar='SLUG')
    p.add_argument('--no-prerequisites', action='store_true')
    p.add_argument('--owns', metavar='LINE')
    p.add_argument('--bump', choices=['minor', 'major'])
    p.add_argument('--note')
    p.add_argument('--json', action='store_true')
    p.add_argument('--root')
    args = p.parse_args(argv)
    if args.bump and not args.note:
        cli.usage('--bump needs --note, the history entry')
    if args.prerequisite and args.no_prerequisites:
        cli.usage('--prerequisite and --no-prerequisites exclude each other')
    if args.owns is not None and not args.owns.strip():
        cli.usage('--owns needs a line: what the narrative covers')
    root = cli.wiki(args.root)
    settings = cli.config(root).settings
    rel = f'{layout.NARRATIVES}/{args.slug}.md'
    path = os.path.join(root, rel)
    if not os.path.isfile(path):
        cli.fail(f'no narrative {rel}')
    recorded = manifest.load(root, 'narratives').get(args.slug)
    primary = args.primary if args.primary is not None else (recorded or {}).get('tags', {}).get('primary')
    supporting = args.supporting if args.supporting is not None else (recorded or {}).get('tags', {}).get('supporting', [])
    read = args.read if args.read is not None else list((recorded or {}).get('read', {}))
    if not primary:
        cli.fail(f'{args.slug} is new: pass --primary (its core tags) and --read (the saved sources it read)')
    if recorded is None:
        refused = overview_first(root, args.slug, primary, metadata.read(read_text(path))['template'])
        if refused:
            cli.fail(refused)
    firsts = [] if args.no_prerequisites else list(dict.fromkeys(args.prerequisite)) if args.prerequisite else None
    g = prerequisites.graph(manifest.load(root, 'narratives'))
    g[args.slug] = list((recorded or {}).get('prerequisites') or {}) if firsts is None else firsts
    missing = [s for s in g[args.slug] if not os.path.isfile(os.path.join(root, layout.NARRATIVES, f'{s}.md'))]
    if missing:
        cli.fail(f'a prerequisite is another narrative; there\'s no {", ".join(f"{layout.NARRATIVES}/{s}.md" for s in missing)}')
    if args.slug in prerequisites.reach(g, args.slug):
        loop = next(c for c in prerequisites.cycles(g) if args.slug in c)
        cli.fail(f'{args.slug} would be its own prerequisite, through {", ".join(c for c in loop if c != args.slug) or "itself"}: '
                 'a prerequisite explains what this narrative uses; leave out one that only relates to it')

    plan, grades, built_on = None, None, None
    if args.grades:
        try:
            found = readingplan.candidates(root, primary, supporting)
            given = readingplan.load_grades(args.grades)
        except ValueError as e:
            cli.fail(str(e))
        read_then = readingplan.narratives_read(args.grades)  # the narratives the plan had read, not ones written since
        found['narratives'] = [n for n in found['narratives'] if n['slug'] != args.slug and (read_then is None or n['slug'] in read_then)]
        rows, problems = readingplan.order(found, given)
        if problems:
            cli.fail('grade every saved source first: ' + '; '.join(problems))
        saved = readingplan.plan_path(args.grades)
        if not os.path.isfile(saved):
            cli.fail(f'no reading plan for {args.grades}: run sllmwiki reading-plan order --grades {args.grades} first; its plan '
                     'is the order the narrative is read in, and its table goes in the summary')
        if os.path.getmtime(args.grades) > os.path.getmtime(saved):
            cli.fail(f'{args.grades} changed after its reading plan: run sllmwiki reading-plan order --grades {args.grades} again')
        plan = readingplan.metadata_lines(rows)
        grades = {s['slug']: {k: given[s['slug']][k] for k in ('relevance', 'authority')} for s in found['sources'] if s['kind'] != 'link'}
        built_on = [n['slug'] for n in found['narratives'] if (given.get(n['slug']) or {}).get('relevance') == 'high']

    text = read_text(path)
    done = []
    text = prerequisites.regenerate(root, args.slug, text, g, prerequisites.Infos(root), settings['language'])
    text, n = numbering.renumber(text)
    done += [f'numbered {n} heading(s)'] if n else []
    text, n = figures.renumber(text)
    done += [f'numbered {n} figure caption(s)'] if n else []
    text, n, dropped = citations.renumber(text)
    done += [f'renumbered {n} citation(s)' + (f', dropped {dropped} no longer cited' if dropped else '')] if n or dropped else []
    text, n = xrefs.repair(root, rel, text)
    done += [f'repaired {n} link(s) to a renumbered section of another narrative'] if n else []
    if settings['markers']:
        text, n = markers.arrows(text)
        done += [f'wrote {n} [->] as [→]'] if n else []
    text, n = citations.place(text)
    done += [f'moved {n} reference(s) inside their sentence'] if n else []
    text, n = compat.escape(text)
    done += [f'wrote {n} renderer escape(s)'] if n else []
    if settings['markers']:
        text, n = markers.add_rows(text, language.for_narrative(text, settings['language'])[1])
        done += [f'defined {n} marker(s) in Terminology'] if n else []
    tag, pack = language.for_narrative(text, settings['language'])
    text, n = plain.add_rows(text, tag, pack, tagoverview.abbreviations(root, primary, metadata.read(text)['template']))
    done += [f'defined {n} abbreviation(s) in Terminology, from where the text spells them out'] if n else []
    if settings['reader_annotations']:
        text, n = annotations.add_row(text, language.for_narrative(text, settings['language'])[1])
        done += ['defined readers\' annotations in Terminology'] if n else []
    meta = metadata.read(text)
    name = meta['template']
    offered = templates.available(root)[0]  # once: it reads and checks every template folder
    if name not in offered:
        cli.fail(f'Metadata names no template this wiki offers: no template {name or ""}; there are {", ".join(sorted(offered))}')
    fields = {'last_modified': today(), 'created': meta['created'] or today(), 'language': meta['language'] or settings['language']}
    history = None
    if not meta['version']:
        fields['version'], history = '1.0', ('1.0', today(), 'First version.')
    elif args.bump and _latest_note(meta) == args.note.strip():
        done.append(f'version {meta["version"]} already has this note: not bumped again')  # a rerun after fixing errors
    elif args.bump:
        fields['version'] = metadata.bump(meta['version'], args.bump)
        history = (fields['version'], today(), args.note)
    if not meta['history'] and not history:
        history = (meta['version'], meta['created'] or today(), 'First version.')
    model = args.model or (runstats.model(runstats.transcript()) if history else None)
    version = fields.get('version') or meta['version']
    if model:
        fields['model'] = model
    text = metadata.with_reading_line(text)  # the reading-time line isn't counted either
    fields['words'] = metadata.reading_label(text)  # Metadata isn't counted, so writing it doesn't change it
    text = metadata.write(text, fields, history, plan)  # the template was read from the Metadata section, so there is one
    write_text(path, text)
    try:
        manifest.put_narrative(root, args.slug, name, primary, supporting, read, grades, (version, model) if model else None, built_on, firsts,
                               args.owns)
    except manifest.ManifestError as e:
        cli.fail(f'recording {args.slug}: {e}')
    done.append(f'recorded {args.slug} (version {metadata.read(text)["version"]}, pins: {", ".join(read) or "none"})')
    changed = prerequisites.sync(root, write=True)[1]
    if changed:
        done.append(f'rewrote Before you read and Where to go next in {len(changed)} narrative(s): {", ".join(changed)}')
        xrefs.check_all(root, fix=True)  # a new Appendix renumbers the sections after it
        text = read_text(path)
    changed = tagoverview.sync(root, write=True)[1]
    if changed:
        done.append(f'rewrote the list of narratives in {len(changed)} tag overview(s): {", ".join(changed)}')
        text = read_text(path)
    changed = wikiindex.sync(root, write=True)[1]
    done += [f'regenerated {len(changed)} page(s): {", ".join(changed)}'] if changed else []

    check = check_narrative(root, rel, text, settings, offered)
    check += [('warning', 'PREREQUISITE_INDIRECT', 1, f'{p} is already a prerequisite of {q}: leave it out of --prerequisite')
              for s, p, q in prerequisites.indirect(g) if s == args.slug]
    check += mermaid.render(text)
    errors = [f for f in check if f[0] == 'error']
    candidates = prerequisites.propose(root, [args.slug]) if not g[args.slug] and not args.no_prerequisites else {}
    candidates = candidates if candidates and candidates[args.slug]['candidates'] else {}
    if args.json:
        print(dumps({'slug': args.slug, 'done': done, 'findings': [dict(zip(('severity', 'code', 'line', 'message'), f)) for f in check]}
                    | ({'prerequisite_candidates': candidates[args.slug]} if candidates else {})))
    else:
        for line in done:
            print(line)
        for sev, code, line, msg in check:
            print(f'{sev:<8} {code:<20} {rel}:{line}: {msg}')
        if candidates:
            print('prerequisite candidates: record the direct ones with --prerequisite <slug> (none: --no-prerequisites)')
            propose_cmd.show(candidates)
        print(f'finish-narrative: {len(errors)} error(s) left' if errors else 'finish-narrative: done, no errors')
    return 1 if errors else 0
